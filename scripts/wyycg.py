#!/usr/bin/env python3
# name: 网易云游戏自动签到
# cron: 42 1 * * *
# SPDX-License-Identifier: MIT
"""使用本人云游戏官网会话，对照设置并签到。维护旧排期、通知和变量。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end


# qinglong-http-checkin: begin
from dataclasses import dataclass
from datetime import datetime
from importlib import import_module, util
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import re
import subprocess
import time
from typing import Callable, Optional
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


class CheckinError(Exception):
    """A fixed diagnostic that is safe to show in logs."""


class ServiceStop(CheckinError):
    """The service sent a verification, throttling, or risk-control response."""


class AuthorizationStop(CheckinError):
    """The current account needs a fresh authorized login."""


class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, new_url):
        return None


@dataclass(frozen=True)
class Result:
    status: str
    detail: str
    identity: str = ""
    values: dict = None


@dataclass(frozen=True)
class Checkin:
    title: str
    catalog_id: str
    credential_name: str
    dry_run_name: str
    phases: tuple
    timeout: float = 15
    timeout_name: str = ""
    maximum_timeout: int = 60
    credential_alias: str = ""
    cookie: bool = False
    fail_invalid_configuration: bool = False
    account_labels_name: str = ""
    normalize_account: Optional[Callable] = None
    continue_after_failure: bool = False


@dataclass(frozen=True)
class Credential:
    value: str
    label: str = ""
    error: str = ""


ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌"}
STATUS_LABELS = {"success": "成功", "already": "已完成", "skipped": "跳过", "failed": "失败"}
ENABLED = {"1", "true", "on", "yes"}
DISABLED = {"", "0", "false", "off", "no"}
BLOCKED = re.compile(r"验证码|人机验证|安全验证|风险控制|操作频繁|请求频繁|请求过多|稍后再试|captcha|too many requests", re.I)


def safe_text(value, credential):
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        return ""
    value = str(value)
    secrets = {credential}
    secrets.update(part.partition("=")[2].strip() for part in credential.split(";") if "=" in part)
    for secret in sorted(secrets - {""}, key=len, reverse=True):
        value = value.replace(secret, "[凭据已隐藏]")
    value = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", "[联系方式已隐藏]", value)
    value = re.sub(r"(?:cookie|token|password|authorization|session|deviceid)\s*[:=]\s*\S+", "[凭据已隐藏]", value, flags=re.I)
    return " ".join("".join(ch if ch.isprintable() else " " for ch in value).split())[:100]


def check_service_message(message):
    if BLOCKED.search(message):
        raise ServiceStop("服务要求验证、限流或限制操作，已停止，请在浏览器检查账号状态")


def read_reply(url, timeout, *, headers, method="GET", max_bytes=65_536, post_data=None):
    body = (b"" if post_data is None else json.dumps(post_data, ensure_ascii=False).encode("utf-8")) if method == "POST" else None
    request = Request(url, data=body, headers=headers, method=method)
    try:
        with build_opener(RejectRedirects()).open(request, timeout=timeout) as reply:
            raw = reply.read(max_bytes + 1)
            encoding = reply.headers.get_content_charset() or "utf-8"
    except HTTPError as error:
        if error.code in {403,412,418,429,451,503}:
            raise ServiceStop(f"服务拒绝访问或要求稍后重试（HTTP {error.code}）") from None
        if 300 <= error.code < 400 or error.code == 401:
            raise AuthorizationStop("会话未获授权，请在浏览器重新登录") from None
        raise CheckinError(f"请求失败（HTTP {error.code}）") from None
    except (URLError, TimeoutError, OSError, ValueError):
        raise CheckinError("网络请求失败或超时") from None
    if len(raw) > max_bytes:
        raise CheckinError("响应过大，已停止读取")
    try:
        return raw.decode(encoding).strip()
    except (LookupError, UnicodeError):
        raise CheckinError("响应编码无法识别") from None


def json_reply(url, timeout, **request):
    raw = read_reply(url, timeout, **request)
    try:
        payload = json.loads(raw.lstrip("\ufeff"))
    except ValueError:
        check_service_message(raw)
        raise CheckinError("服务未返回预期的 JSON，请检查会话状态") from None
    if not isinstance(payload, dict):
        raise CheckinError("服务返回了未知响应结构")
    return payload


def notify_checkin(title, body, dry_run):
    if dry_run:
        return "dry-run"
    if os.getenv("QINGLONG_NOTIFY", "0").strip().lower() not in ENABLED:
        return "disabled"
    roots = []
    if directory := os.getenv("QINGLONG_NOTIFY_DIR"):
        roots.append(Path(directory))
    roots.extend(Path(path) for path in ("/ql/data/scripts", "/ql/scripts", "/ql/data/config"))
    installed = False
    for root in roots:
        path = root / "notify.py"
        if not path.is_file():
            continue
        installed = True
        try:
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                spec = util.spec_from_file_location("_checkin_local_notify", path)
                notifier = util.module_from_spec(spec)
                spec.loader.exec_module(notifier)
                if notifier.send(title, body) is not False:
                    return "sent"
        except Exception:
            continue
    try:
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            notifier = import_module("notify")
            installed = True
            if notifier.send(title, body) is not False:
                return "sent"
    except ModuleNotFoundError:
        pass
    except Exception:
        installed = True
    for root in roots:
        path = root / "sendNotify.js"
        if not path.is_file():
            continue
        installed = True
        code = "async function send() { const [module, title, body] = process.argv.slice(1); return await require(module).sendNotify(title, body); } send().then(x => { if (x === false) process.exitCode = 1; }).catch(() => { process.exitCode = 1; });"
        try:
            result = subprocess.run(["node", "-e", code, str(path.resolve()), title, body], timeout=30,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            if result.returncode == 0:
                return "sent"
        except (OSError, subprocess.TimeoutExpired):
            continue
    return "failed" if installed else "unavailable"


def stamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def log(message):
    clock = datetime.now().strftime("%H:%M:%S")
    for line in message.splitlines():
        print(f"[{clock}] {line}", flush=True)


def counts(results):
    return {status: sum(item["status"] == status for item in results) for status in ICONS}


def describe(statistics):
    return "\n".join(f"{ICONS[status]} {label}：{statistics[status]}" for status, label in STATUS_LABELS.items())


def log_account_progress(completed, total):
    log(f"📊 账号进度：{completed}/{total} ({completed / total:.1%})")


def credentials(task):
    primary = [line.strip() for line in os.getenv(task.credential_name, "").splitlines() if line.strip()]
    alias = []
    if task.credential_alias:
        alias = [line.strip() for line in os.getenv(task.credential_alias, "").splitlines() if line.strip()]
    labels = os.getenv(task.account_labels_name, "").splitlines() if task.account_labels_name else []
    values = {}
    for index, raw in enumerate(primary + alias):
        key = raw
        label = safe_text(labels[index], raw) if index < len(labels) else ""
        problem = ""
        try:
            if task.normalize_account:
                key, raw = task.normalize_account(raw)
            elif task.cookie:
                raw = re.sub(r"^cookie\s*:\s*", "", raw, flags=re.I)
                pairs = [part.strip().partition("=") for part in raw.split(";") if part.strip()]
                if not pairs or any(not re.fullmatch(r"[!#$%&'*+.^_`|~a-zA-Z0-9-]+", name.strip()) or not sep
                                    for name, sep, _ in pairs):
                    raise CheckinError(f"{task.credential_name} 需要每行一个完整 Cookie")
                names = [name.strip() for name, _, _ in pairs]
                normalized = tuple((name.strip(), value.strip()) for name, _, value in pairs)
                key = tuple(sorted(normalized)) if len(names) == len(set(names)) else normalized
            if any(ord(char) < 32 or ord(char) == 127 or (task.cookie and ord(char) > 255) for char in raw):
                raise CheckinError(f"{task.credential_name} 含有无效字符")
        except CheckinError as error:
            if task.fail_invalid_configuration:
                raise
            problem = str(error)
        values.setdefault(key, Credential(raw, label, problem))
    if not values:
        raise CheckinError(f"缺少 {task.credential_name}，每个非空行填写一个账号")
    return list(values.values())


def run_checkin(task, legacy_summary, *, send_notice=None, prepare=None, stagger=None, configuration_exit=1):
    start_time, started = stamp(), time.monotonic()
    dry_run_value = os.getenv(task.dry_run_name, "0").strip().lower()
    dry_run = dry_run_value not in DISABLED
    log(f"==== {task.title} 开始 ====")
    log(f"🕐 开始时间：{datetime.fromisoformat(start_time):%Y-%m-%d %H:%M:%S}")
    log(f"🎯 运行模式：{'断网预演' if dry_run else '正式执行'}")
    config_error = ""
    planned_accounts = 0
    phase_start = time.monotonic()
    try:
        if dry_run_value not in ENABLED | DISABLED:
            raise CheckinError(f"{task.dry_run_name} 须填写 1 或 0")
        accounts = credentials(task)
        planned_accounts = len(accounts)
        if prepare:
            prepare()
        timeout = task.timeout
        if task.timeout_name and (raw_timeout := os.getenv(task.timeout_name)):
            try:
                timeout = float(raw_timeout)
            except ValueError:
                raise CheckinError(f"{task.timeout_name} 须填写秒数") from None
            if not 5 <= timeout <= task.maximum_timeout:
                raise CheckinError(f"{task.timeout_name} 须在 5 至 {task.maximum_timeout} 秒之间")
        log(f"✅ [1/1] 检查账号配置 · 账号数量：{len(accounts)} · {time.monotonic() - phase_start:.2f} 秒")
    except CheckinError as error:
        accounts, config_error = [], str(error)
        log(f"❌ [1/1] 检查账号配置 · {config_error} · {time.monotonic() - phase_start:.2f} 秒")

    schedule = [(0, index, credential) for index, credential in enumerate(accounts, 1)]
    if stagger and not dry_run:
        schedule = sorted(((stagger(), index, credential) for _, index, credential in schedule), key=lambda row: row[0])
    history = []
    service_stopped = False
    phase_total = len(task.phases)
    for delay, number, credential in schedule:
        alias = f" · {credential.label}" if credential.label else ""
        log(f"==== 账号 {number}/{len(accounts)} 开始{alias} ====")
        account_start = time.monotonic()
        outcomes = []
        blocked = "服务已停止后续请求" if service_stopped else ""
        identity = credential.label or f"账号{number}"
        waiting = delay - (time.monotonic() - started)
        if not blocked and waiting > 0:
            log(f"⏳ 账号 {number} 按错峰配置等待约 {waiting:.1f} 秒")
            time.sleep(waiting)
        for phase, (label, action) in enumerate(task.phases, 1):
            phase_start = time.monotonic()
            try:
                if blocked:
                    result = Result("skipped", blocked)
                elif credential.error:
                    raise CheckinError(credential.error)
                elif dry_run:
                    result = Result("skipped", "DRY_RUN_OK 断网预演，未发出请求")
                else:
                    result = action(credential.value, timeout)
            except CheckinError as error:
                result = Result("failed", str(error))
                service_stopped |= isinstance(error, ServiceStop)
                if credential.error or service_stopped or isinstance(error, AuthorizationStop) or not task.continue_after_failure:
                    blocked = "服务已停止后续请求" if service_stopped else "前置阶段未完成"
            except Exception:
                result = Result("failed", "执行异常，详情已隐藏")
                blocked = "前置阶段未完成"
            if result.identity:
                identity = result.identity
            elapsed = round(time.monotonic() - phase_start, 3)
            phase_data = {"task": label, "status": result.status, "detail": result.detail, "elapsedSeconds": elapsed}
            if result.values is not None:
                phase_data["values"] = result.values
            outcomes.append(phase_data)
            log(f"{ICONS[result.status]} [{phase}/{phase_total}] {label} · {result.detail} · {elapsed:.3f} 秒")
        statistics = counts(outcomes)
        if statistics["failed"]:
            status = "failed"
        elif statistics["skipped"] == len(outcomes):
            status = "skipped"
        elif any(outcome["status"] == "already" for outcome in outcomes):
            status = "already"
        else:
            status = "success"
        elapsed = round(time.monotonic() - account_start, 3)
        history.append({"account": number, "identity": identity, "status": status, "subtasks": outcomes,
                        "elapsedSeconds": elapsed})
        log(f"📊 === 账号 {number}/{len(accounts)} 任务统计 ===")
        log(f"📋 总数：{len(outcomes)}")
        log(describe(statistics))
        log(f"{ICONS[status]} {identity} · {STATUS_LABELS[status]} · 耗时 {elapsed:.3f} 秒")
        log(f"==== 账号 {number}/{len(accounts)} 完成 ====")
        log_account_progress(len(history), len(accounts))

    task_counts = counts([outcome for row in history for outcome in row["subtasks"]])
    account_counts = counts(history)
    failed = account_counts["failed"]
    passed = account_counts["success"] + account_counts["already"] + (account_counts["skipped"] if dry_run else 0)
    status = ("configuration-error" if config_error else "partial-failure" if failed and passed
              else "failure" if failed else "dry-run" if dry_run else "success")
    exit_code = configuration_exit if config_error else int(bool(failed))
    elapsed = round(time.monotonic() - started, 3)
    finished = stamp()
    details = "\n".join(f"{ICONS[row['status']]} {row['identity']} {STATUS_LABELS[row['status']]}\n" + "\n".join(
        f"  {ICONS[item['status']]} {item['task']} {item['detail']}" for item in row["subtasks"]) for row in history)
    totals = (f"📋 任务统计 · 总数：{sum(task_counts.values())}\n{describe(task_counts)}\n"
              f"👥 账号统计 · 总数：{len(history)}\n{describe(account_counts)}")
    footer, _ = random_text(dry_run=dry_run or bool(config_error) or service_stopped, timeout=3.0)
    sender = send_notice or notify_checkin
    notice = sender(task.title, "\n".join(filter(None, [config_error, details, totals, footer])), dry_run)
    display_status = {"success": "成功", "failure": "失败", "partial-failure": "部分失败",
                      "configuration-error": "配置错误", "dry-run": "断网预演", "skipped": "跳过"}[status]
    log("=" * 60)
    log("📊 === 汇总统计 ===")
    log(totals)
    log(f"📢 通知状态：{notice}")
    log(f"⏱️ 总耗时：{elapsed:.3f} 秒")
    log(f"🕐 完成时间：{datetime.fromisoformat(finished):%Y-%m-%d %H:%M:%S}")
    log(f"🎉 最终状态：{display_status}")
    log(f"==== {task.title} 完成 ====")
    data = {"catalogId": task.catalog_id, "status": status, "dryRun": dry_run, "exitCode": exit_code,
            "configurationError": bool(config_error), "accountStatistics": account_counts,
            "taskStatistics": {"tasks": sum(task_counts.values()), **task_counts}, "notification": notice,
            "startTime": start_time, "finishTime": finished, "elapsedSeconds": elapsed,
            "accountsPlanned": planned_accounts, "accounts": history}
    data.update(legacy_summary(data))
    print("TASK_SUMMARY=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code
# qinglong-http-checkin: end


# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request

_QL_RANDOM_TEXT_URL = "https://v1.hitokoto.cn/?encode=json"
_QL_RANDOM_TEXT_FALLBACKS = (
    "保持热爱，奔赴山海。",
    "一路向前，沿途都是风景。",
    "今天也是元气满满的一天。",
    "心中有方向，脚下有力量。",
    "享受旅程，也享受抵达。",
)


def _ql_text_one_line(value):
    if not isinstance(value, str):
        return ""
    return _ql_text_re.sub(r"[\s\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]+", " ", value).strip()


def fetch_random_text(timeout=8.0, max_length=280):
    """Read a public sentence without sending account headers or parameters."""
    req = _ql_text_request.Request(
        _QL_RANDOM_TEXT_URL,
        method="GET",
        headers={"Accept": "application/json", "User-Agent": "qinglong-random-text/1.0"},
    )
    try:
        with _ql_text_request.urlopen(req, timeout=timeout) as response:
            raw = response.read(16_385)
            if len(raw) > 16_384:
                return None, "文案接口响应超过 16 KiB"
            charset = response.headers.get_content_charset() or "utf-8"
            payload = _ql_text_json.loads(raw.decode(charset))
    except _ql_text_error.HTTPError as error:
        code = error.code
        if error.fp is not None:
            error.close()
        return None, f"HTTP {code}"
    except TimeoutError:
        return None, "文案请求超时"
    except OSError:
        return None, "文案网络请求失败"
    except (ValueError, LookupError, RecursionError):
        return None, "文案接口未返回有效 JSON"

    if not isinstance(payload, dict):
        return None, "文案响应格式无效"
    text = _ql_text_one_line(payload.get("hitokoto"))
    if not text or text.startswith("TASK_SUMMARY="):
        return None, "接口未返回有效文案"
    source = _ql_text_one_line(payload.get("from"))
    author = _ql_text_one_line(payload.get("from_who"))
    if source and author:
        text = f"{text} —— {author}《{source}》"
    elif source:
        text = f"{text} ——《{source}》"
    elif author:
        text = f"{text} —— {author}"
    if len(text) > max_length:
        return None, f"接口文案超过 {max_length} 字"
    return text, None


def random_text(fallbacks=(), *, dry_run=False, timeout=8.0, max_length=280):
    """Return one line and an optional reason for using a local fallback."""
    if dry_run:
        error = "断网预演"
    else:
        text, error = fetch_random_text(timeout=timeout, max_length=max_length)
        if text:
            return text, None
    options = [_ql_text_one_line(value) for value in fallbacks]
    local = [value for value in options if value and len(value) <= max_length and not value.startswith("TASK_SUMMARY=")]
    if not local:
        local = [value[:max_length] for value in _QL_RANDOM_TEXT_FALLBACKS]
    return _ql_text_random.choice(local), error
# qinglong-random-text: end


import contextlib
import fnmatch
import sys
from urllib.parse import quote, urlencode


HOST = "https://n.cg.163.com/api/v2/"
WEB = "https://cg.163.com"
NAMES = (
    ("WYYCG_ACCOUNTS","standard"), ("CG163_ACCOUNTS","cg163"),
    ("GAME163_AUTHORIZATION","game163"), ("GAME163","game163"), ("wyycg_cookies","shared"),
)
ALIASES = ("wyycg","wyycg.py","scripts/wyycg.py","a414f4add19cb6a5",
           "scripts/cg163_autocheckin.py","cg163_autocheckin.py","cg163_autocheckin","97b71fc6fc5c5c72",
           "scripts/ck_game163.py","ck_game163.py","ck_game163","86bf0d1d9f07edf8")
CONFIRMED = {"签到成功","今日签到成功","今日已签到","今天已签到","已签到","今日已签过"}
ALREADY = {"今日已签到","今天已签到","已签到","今日已签过"}
BAD_SIGN = re.compile(r"失败|错误|未登录|失效|拒绝|failed|failure|error|invalid|denied",re.I)
PUSH_KEYS = ("WYYCG_TELEGRAM_ID","WYYCG_TELEGRAM_TOKEN","WYYCG_SERVERCHAN_KEY","WYYCG_QQ_KEY","WYYCG_PUSHPLUS_TOKEN")


def rows_from_config(args):
    selected = []
    for variable, contract in NAMES:
        raw = os.getenv(variable,"").strip()
        if not raw:
            continue
        if variable=="GAME163" and raw.startswith("["):
            try:
                rows = json.loads(raw)
            except json.JSONDecodeError:
                rows = []
            if not isinstance(rows,list) or not rows:
                selected.append(("",contract))
            else:
                selected.extend(((entry.get("authorization") if isinstance(entry,dict) else None),contract) for entry in rows)
        else:
            selected.extend((line.strip(),contract) for line in raw.splitlines() if line.strip())
    if not selected and args:
        selected.extend((line.strip(),"standard") for line in args[0].splitlines() if line.strip())
    return selected


def normalized_key(credential):
    if not isinstance(credential,str) or not credential.strip() or not re.fullmatch(r"[ -~]{1,16384}",credential):
        raise CheckinError("账号配置需要本人网页登录所得的 Authorization 请求头值")
    scheme,sep,token = credential.strip().partition(" ")
    return f"Bearer {token.strip()}" if sep and scheme.casefold()=="bearer" else credential.strip()


def codes_ok(fields, names):
    return all(key not in fields or (not isinstance(fields[key],bool) and fields[key] in (0,200,"0","200")) for key in names)


def inspect_payload(value, contract):
    if value is True and contract=="standard":
        return Result("success","网易云游戏确认签到")
    if isinstance(value,str):
        check_service_message(value)
        if contract=="game163" and value.rstrip("。！!.") in CONFIRMED:
            return Result("already" if value.rstrip("。！!.") in ALREADY else "success","网易云游戏确认今日签到状态")
        raise CheckinError("签到响应未获业务确认")
    if not isinstance(value,dict):
        raise CheckinError("签到响应未获业务确认")
    message = " ".join(str(value.get(key) or "") for key in ("message","msg","detail","error"))
    check_service_message(message)
    if (value.get("success") is False or value.get("ok") is False
            or value.get("error") not in (None,"",0,False) or BAD_SIGN.search(message)):
        raise CheckinError("网易云游戏未确认签到")
    if not codes_ok(value,("code","retcode","statusCode")):
        raise CheckinError("签到返回业务错误码")
    message = next((value[key].strip().rstrip("。！!.") for key in ("message","msg","detail") if isinstance(value.get(key),str)),"")
    raw_state = value.get("status")
    if raw_state is False or (isinstance(raw_state,(str,int,float)) and
       (str(raw_state).strip().lower() in {"error","failed","failure"}
        or (isinstance(raw_state,(int,float)) or str(raw_state).lstrip("-").isdigit())
        and raw_state not in {0,200,"0","200"})):
        raise CheckinError("签到返回业务错误状态")
    valid = (message in CONFIRMED or value.get("success") is True or value.get("ok") is True
             or contract in ("cg163","shared") and any(key in value for key in ("code","statusCode")))
    if not valid:
        raise CheckinError("网易云游戏未返回有效签到回执")
    return Result("already" if message in ALREADY else "success","网易云游戏确认今日签到状态")


class CloudGameBatch:
    def __init__(self):
        self.uid_by_credential = {}
        self.checked = set()

    def normalize(self, row):
        credential,contract = json.loads(row)
        return normalized_key(credential), row

    def call(self, credential, timeout, endpoint, method):
        response = read_reply(HOST+endpoint,timeout,headers={"Authorization":normalized_key(credential),
            "Origin":WEB,"Referer":WEB+"/","Accept":"application/json,text/plain", "X-Platform":"0"},
            method=method,max_bytes=262_144)
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            check_service_message(response)
            return response

    def settings(self, row, timeout):
        credential,contract = json.loads(row)
        if contract=="game163":
            return Result("skipped","旧独立签到授权入口沿用单步签到")
        payload = self.call(credential,timeout,"client-settings/@current","GET")
        if not isinstance(payload,dict) or not payload:
            raise CheckinError("未确认本人云游戏会话")
        check_service_message(str(payload.get("message") or payload.get("msg") or ""))
        if (payload.get("error") or payload.get("success") is False or payload.get("ok") is False
                or not codes_ok(payload,("code","statusCode"))):
            raise CheckinError("账户设置接口未确认有效会话")
        if contract=="cg163" and not (payload.get("success") is True or "code" in payload or "statusCode" in payload):
            raise CheckinError("旧 CG163 设置检查未返回有效回执")
        data = payload.get("data") if isinstance(payload.get("data"),dict) else payload
        user = data.get("user") if isinstance(data.get("user"),dict) else data
        identity = user.get("publicUid") or user.get("uid")
        if not isinstance(identity,bool) and isinstance(identity,(str,int)) and str(identity).strip():
            self.uid_by_credential[normalized_key(credential)] = str(identity)
        nickname = safe_text(user.get("nickname") or user.get("displayName"),credential)
        if re.fullmatch(r"[A-Za-z\u3400-\u9fff][A-Za-z0-9 _\u3400-\u9fff]{1,30}",nickname):
            return Result("success","本人云游戏会话已确认",nickname[:1]+"***")
        return Result("success","本人云游戏会话已确认")

    def sign(self, row, timeout):
        credential,contract = json.loads(row)
        uid = self.uid_by_credential.get(normalized_key(credential))
        if uid and uid in self.checked:
            return Result("skipped","同一云游戏账号已执行")
        if uid:
            self.checked.add(uid)
        reply = self.call(credential,timeout,"sign-today","POST")
        return inspect_payload(reply,contract)


def notification_allowed():
    val = os.getenv("QINGLONG_NOTIFY","auto").strip().lower()
    if val in DISABLED and val:
        return False
    if val in ENABLED:
        return True
    selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    return selectors is None or any(fnmatch.fnmatchcase(alias,term.casefold()) for alias in ALIASES
                                    for term in re.split(r"[,;\s]+",selectors.strip()) if term)


def push_posts(args, title, body):
    settings = [os.getenv(name) or (args[index+1] if len(args)>index+1 else "") for index,name in enumerate(PUSH_KEYS)]
    receiver,telegram,serverchan,qq,pushplus = settings
    old = os.getenv("PPKEY","").strip()
    posts=[]
    if receiver and telegram:
        posts.append(("Telegram","https://api.telegram.org/bot"+quote(telegram,safe="")+"/sendMessage",{"chat_id":receiver,"text":body},False))
    if serverchan:
        posts.append(("ServerChan","https://sctapi.ftqq.com/"+quote(serverchan,safe="")+".send",{"title":title,"desp":body},False))
    if qq:
        posts.append(("QQ","https://push.xuthus.cc/send/"+quote(qq,safe=""),{"c":title+"\n"+body},False))
    if pushplus:
        posts.append(("PushPlus","https://pushplus.hxtrip.com/send",{"token":pushplus,"title":title,"content":body,"template":"txt"},False))
    if old and old != pushplus:
        posts.append(("PushPlus 兼容","https://www.pushplus.plus/send",{"token":old,"title":title,"content":body,"template":"txt"},True))
    for label,url,form,as_json in posts:
        content_type = "application/json" if as_json else "application/x-www-form-urlencoded"
        data = json.dumps(form,ensure_ascii=False).encode() if as_json else urlencode(form).encode()
        try:
            with build_opener(RejectRedirects()).open(Request(url,data=data,headers={"Content-Type":content_type},method="POST"),timeout=12) as reply:
                receipt=json.loads(reply.read(65_537))
                success=isinstance(receipt,dict) and (receipt.get("ok") is True or
                    receipt.get("success") is not False and receipt.get("code") in (0,200))
            log(f"{label}通知{'已确认' if success else '结果未知'}")
        except (OSError,ValueError):
            log(f"⚠️ {label} 通知暂不可用")


def notifier(args, title, body, dry):
    if not notification_allowed():
        return "已关闭"
    if dry:
        return "断网预演：模拟发送脱敏通知"
    status = notify_checkin(title,body,dry)
    push_posts(args,title,body)
    return status


def backwards(data):
    steps=data["taskStatistics"]
    count=data["accountStatistics"]
    accounts=data["accounts"]
    return {
        "task":"网易云游戏自动签到","mode":"dry-run" if data["dryRun"] else "live",
        "accountCount":len(accounts),"successCount":count["success"]+count["already"],"failureCount":count["failed"],
        "stages":{"total":steps["tasks"],"success":steps["success"],"alreadyComplete":steps["already"],
                  "skipped":steps["skipped"],"failed":steps["failed"]},
    }


@contextlib.contextmanager
def merged_configuration(args):
    names=("WYYCG_ACCOUNTS","WYYCG_DRY_RUN")
    original={name:os.environ.get(name) for name in names}
    settings = [os.getenv(name,"").strip().lower() for name in ("WYYCG_DRY_RUN","CG163_DRY_RUN","GAME163_DRY_RUN")]
    os.environ["WYYCG_ACCOUNTS"] = "\n".join(json.dumps(row) for row in rows_from_config(args))
    os.environ["WYYCG_DRY_RUN"] = next((value for value in settings if value not in DISABLED),"0")
    try:
        yield
    finally:
        for name,value in original.items():
            if value is None:
                os.environ.pop(name,None)
            else:
                os.environ[name] = value


def main(args=None):
    args=sys.argv[1:] if args is None else args
    batch=CloudGameBatch()
    task=Checkin("网易云游戏自动签到","a414f4add19cb6a5","WYYCG_ACCOUNTS","WYYCG_DRY_RUN",
                 (("本人会话与设置",batch.settings),("每日签到",batch.sign)),
                 normalize_account=batch.normalize)
    with merged_configuration(args):
        return run_checkin(task,backwards,send_notice=lambda title,body,dry:notifier(args,title,body,dry))


if __name__ == "__main__":
    sys.exit(main())
