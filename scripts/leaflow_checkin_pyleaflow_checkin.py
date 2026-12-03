#!/usr/bin/env python3
# name: Leaflow 签到
# cron: 34 18 * * *
# SPDX-License-Identifier: MIT
"""使用本人和目标站点分别匹配的现有登录会话签到与查询。"""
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
        if error.code in {403, 429, 503}:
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

    print(f"START application=leaflow mode={'dry-run' if dry_run else 'live'} accounts={len(accounts)}")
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
        sign = outcomes[1]
        sign_status = "success" if dry_run and status != "failed" else sign["status"]
        print(f"ACCOUNT index={number} status={sign_status} message={sign['detail']}")
        try:
            _, (_, _, dashboard_cookie) = checkin_credentials(credential.value)
        except CheckinError:
            dashboard_cookie = ""
        if dashboard_cookie:
            balance = outcomes[2]
            print(f"BALANCE index={number} status={balance['status']} message={balance['detail']}")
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
import html
from html.parser import HTMLParser
import random
import sys
from urllib.parse import urlencode,urljoin,urlsplit


CHECKIN_BASE="https://checkin.leaflow.net"
DASHBOARD="https://leaflow.net/dashboard"
TITLE="Leaflow 每日签到（维护版）"
CATALOG_ID="12e44eccee922041"
REWARD=re.compile(r"(?:签到成功|本次|今日|今天).{0,24}?(?:获得|奖励).*?([0-9]+(?:\.[0-9]+)?)\s*(?:元|CNY)",re.I)
BALANCE=re.compile(r"(?:当前总余额|总余额|total balance)\s*[:：]?\s*(?:[¥￥]\s*)?(-?[0-9][0-9,]*(?:\.[0-9]{1,4})?)",re.I)
STOP=re.compile(r"challenge-platform|cf-chl-|turnstile|\brecaptcha\b|\bseccode\b",re.I)


def header(value, label):
    if not isinstance(value,str) or any(ord(char)<32 or ord(char)>255 or ord(char)==127 for char in value):
        raise CheckinError(f"{label} 含有不可用的请求头字符")
    return value.strip()


def cookie_key(value):
    fields = [part.strip().partition("=") for part in value.split(";") if part.strip()]
    if any(not has_separator or not re.fullmatch(r"[!#$%&'*+.^_\x60|~A-Za-z0-9-]+",name.strip())
           for name,has_separator,_ in fields):
        raise CheckinError("浏览器 Cookie 的字段格式无效")
    normalized=tuple((name.strip(), text.strip()) for name,_,text in fields)
    if len({name for name,_ in normalized})==len(normalized):
        return tuple(sorted(normalized))
    return normalized


def checkin_credentials(row):
    if not row.lstrip().startswith("{"):
        account={"cookie":row}
    else:
        try:
            account=json.loads(row)
        except json.JSONDecodeError:
            raise CheckinError("账号 JSON 配置无法读取") from None
    if not isinstance(account,dict):
        raise CheckinError("账号 JSON 必须为对象")
    dashboard=header(account.get("dashboard_cookie",""),"主站 Cookie")
    item=account.get("token_data",account)
    if not isinstance(item,dict):
        raise CheckinError("旧版 token_data 必须为对象")
    primary=header(item.get("cookie",""),"签到站 Cookie")
    fields=item.get("cookies")
    if fields is not None:
        if primary or not isinstance(fields,dict) or not fields:
            raise CheckinError("账号只填写一种签到 Cookie 格式")
        clauses=[]
        for key,value in fields.items():
            value=header(value,"签到 Cookie")
            if not isinstance(key,str) or not key or any(char in key for char in "=;\r\n") or ";" in value:
                raise CheckinError("浏览器 Cookie 对象有无效字段")
            clauses.append(f"{key}={value}")
        primary="; ".join(clauses)
    headers=item.get("headers",{})
    if not isinstance(headers,dict) or any(key.casefold()!="authorization" for key in headers):
        raise CheckinError("旧请求头只支持 Authorization")
    auth=header(item.get("authorization", ""), "签到站 Authorization")
    if len(headers)>1 or (headers and auth):
        raise CheckinError("账号只填写一个 Authorization 请求头")
    if headers:
        auth=header(next(iter(headers.values())),"签到站 Authorization")
    if not (primary or auth):
        raise CheckinError("需要本人签到站 Cookie 或 Authorization")
    checkin_key=cookie_key(primary)
    dashboard_key=cookie_key(dashboard)
    return (checkin_key,auth,dashboard_key),(primary,auth,dashboard)


class TemporaryNetwork(CheckinError):
    pass


class CheckinForm(HTMLParser):
    def __init__(self, origin):
        super().__init__(convert_charrefs=True)
        self.origin=origin
        self.fields=None
        self.button=False
        self.selected=None

    def handle_starttag(self, tag, attrs):
        values={name:value or "" for name,value in attrs}
        if tag=="form":
            action=values.get("action","")
            if values.get("method","").lower()=="post" and action in ("","/","index.php","/index.php",self.origin+"/index.php"):
                self.fields={}
                self.button=False
            else:
                self.fields=None
        if self.fields is None:
            return
        name=values.get("name","")
        if tag in ("button","input") and name=="checkin":
            self.button=True
        if tag=="input" and values.get("type","").lower()=="hidden" and name:
            self.fields[name]=values.get("value","")

    def handle_endtag(self, tag):
        if tag=="form" and self.fields is not None:
            if self.button:
                self.selected={**self.fields,"checkin":""}
            self.fields=None


def visible_current(document):
    flattened=re.sub(r"<(script|style)\b[^>]*>.*?</\1>"," ",document,flags=re.S|re.I)
    flattened=html.unescape(re.sub(r"<[^<>]+>"," ",flattened))
    return " ".join(flattened.split()).split("签到历史",1)[0]


def checkin_result(document):
    text=visible_current(document)
    if re.search(r"(?:请|尚未)登录|登录失效|session expired|^https?://[^ ]+/auth/(?:start|login)",text,re.I):
        raise AuthorizationStop("签到站需要重新登录，请在官网更新本人会话")
    if re.search(r"签到失败|操作错误|请求失败",text):
        raise CheckinError("签到站返回明确失败")
    reward=REWARD.search(text)
    amount=float(reward[1]) if reward and float(reward[1])<=10 else 0.0
    values={"reward":amount}
    if re.search(r"今日已签到|今天已签到|明天再来|already checked in",text,re.I):
        return Result("already","官网确认今日已签到",values=values)
    if re.search(r"签到成功|check-?in success",text,re.I):
        return Result("success",f"官网确认签到成功 · 本次奖励 {amount:g} 元",values=values)
    return None


def int_option(name, default, minimum,maximum):
    try:
        value=int(os.getenv(name,str(default)))
    except ValueError:
        raise CheckinError(f"{name} 必须为整数") from None
    if not minimum<=value<=maximum:
        raise CheckinError(f"{name} 应在 {minimum} 至 {maximum} 范围内")
    return value


class LeaflowRun:
    def __init__(self):
        self.origin=CHECKIN_BASE
        self.timeout=20
        self.retries=3
        self.pause=3
        self.delay=0
        self.prepared={}
        self.receipts={}
        self.matched=set()
        self.duplicate_rows=set()

    def configure(self):
        origin=os.getenv("LEAFLOW_BASE",os.getenv("LEAFFLOW_BASE",CHECKIN_BASE)).strip().rstrip("/")
        try:
            parts=urlsplit(origin)
            if (parts.scheme!="https" or not parts.hostname or parts.username or parts.password
                    or not (parts.port is None or 0<parts.port<=65535) or parts.path or parts.query or parts.fragment):
                raise ValueError
        except ValueError:
            raise CheckinError("LEAFLOW_BASE 需要本人授权的 HTTPS 站点地址") from None
        self.origin=origin
        self.timeout=int_option("LEAFLOW_TIMEOUT",20,1,120)
        self.retries=int_option("LEAFLOW_RETRIES",3,1,5)
        self.pause=int_option("LEAFLOW_RETRY_DELAY",3,0,60)
        if "LEAFLOW_MAX_DELAY" in os.environ:
            self.delay=int_option("LEAFLOW_MAX_DELAY",0,0,3600)
        elif os.getenv("RANDOM_SIGNIN","").casefold()=="true":
            self.delay=int_option("MAX_RANDOM_DELAY",3600,0,3600)

    def get_delay(self):
        return random.SystemRandom().randint(0,self.delay)

    def normalize(self,row):
        key,_=checkin_credentials(row)
        return key,row

    def request(self, url, cookie, authorization="", form=None):
        parsed=urlsplit(url)
        if url!=DASHBOARD and url not in (self.origin+"/",self.origin+"/index.php"):
            raise CheckinError("目标超出已配置签到站")
        if url==DASHBOARD and authorization:
            raise CheckinError("主站余额只使用其本人 Cookie")
        headers={"Accept":"text/html","User-Agent":"Qinglong/Leaflow"}
        if cookie:
            headers["Cookie"]=cookie
        if authorization:
            headers["Authorization"]=authorization
        data=None
        if form is not None:
            data=urlencode(form).encode()
            headers.update({"Origin":f"{parsed.scheme}://{parsed.netloc}","Referer":self.origin+"/",
                            "Content-Type":"application/x-www-form-urlencoded"})
        count=self.retries if form is None else 1
        for attempt in range(count):
            try:
                opener=build_opener(RejectRedirects())
                with opener.open(Request(url,headers=headers,data=data),timeout=self.timeout) as response:
                    if response.headers.get("cf-mitigated","").casefold()=="challenge":
                        raise ServiceStop("站点需要人工验证，请在官网处理")
                    raw=response.read(2_097_153)
                    encoding=response.headers.get_content_charset() or "utf-8"
                if len(raw)>2_097_152:
                    raise CheckinError("页面超出安全读取大小")
                page=raw.decode(encoding)
                if STOP.search(page):
                    raise ServiceStop("站点要求额外验证，请在官网处理")
                check_service_message(visible_current(page))
                return page
            except HTTPError as error:
                status=error.code
                if status in (403,412,418,429,451,503):
                    raise ServiceStop(f"站点限制请求（HTTP {status}），请在官网处理") from None
                target=urljoin(url,(error.headers or {}).get("Location",""))
                if form is not None and status in (302,303) and target in (self.origin+"/",self.origin+"/index.php"):
                    return ""
                if status==401 or 300<=status<400:
                    raise AuthorizationStop("站点登录会话未获确认，请在官网更新对应凭据") from None
                if status not in (408,500,502,504):
                    raise CheckinError(f"站点请求失败（HTTP {status}）") from None
            except (URLError,TimeoutError,OSError):
                pass
            except (LookupError,UnicodeError):
                raise CheckinError("页面内容无法读取") from None
            if attempt+1<count:
                time.sleep(self.pause)
        raise TemporaryNetwork("站点未返回可确认的网络响应")

    def home(self, row, _timeout):
        key,(cookie,auth,_) = checkin_credentials(row)
        pair=key[:2]
        if pair in self.matched:
            self.duplicate_rows.add(row)
            self.prepared[row]=None
            return Result("skipped","签到站会话已在本轮处理")
        self.matched.add(pair)
        document=self.request(self.origin+"/",cookie,auth)
        result=checkin_result(document)
        if result:
            self.receipts[pair]=result
            self.prepared[row]=None
            return Result("success","已读取本人当日签到状态")
        parser=CheckinForm(self.origin)
        parser.feed(document)
        if not parser.selected:
            raise CheckinError("官网未明确提供普通签到表单，请在官网核对状态")
        self.prepared[row]=parser.selected
        return Result("success","官网普通签到表单已确认")

    def sign(self, row, _timeout):
        key,(cookie,auth,_) = checkin_credentials(row)
        pair=key[:2]
        if row in self.duplicate_rows:
            return Result("skipped","重复登录会话不再执行签到")
        form=self.prepared.get(row)
        if form is None:
            if pair in self.receipts:
                return self.receipts[pair]
            return Result("skipped","重复签到会话未再次执行")
        try:
            received=self.request(self.origin+"/index.php",cookie,auth,form=form)
        except TemporaryNetwork:
            raise CheckinError("签到提交结果未知，请在官网核对") from None
        current=checkin_result(received)
        if current is None:
            current=checkin_result(self.request(self.origin+"/",cookie,auth))
        if current is None:
            raise CheckinError("官网未确认签到结果")
        self.receipts[pair]=current
        return current

    def dashboard(self, row, _timeout):
        key,(_,_,dashboard)=checkin_credentials(row)
        if not dashboard:
            return Result("skipped","未配置本人主站余额查询")
        if key[:2] not in self.receipts:
            return Result("skipped","签到未经确认，跳过主站余额请求")
        page=self.request(DASHBOARD,dashboard)
        text=visible_current(page)
        if re.search(r"未登录|请登录|session expired",text,re.I):
            raise AuthorizationStop("主站会话已失效，请在官网重新登录")
        amounts={value.replace(",","") for value in BALANCE.findall(text)}
        if len(amounts)!=1:
            raise CheckinError("主站总余额未获确认")
        value=next(iter(amounts))
        return Result("success",f"主站当前总余额 {value} 元",values={"balance":value})


@contextlib.contextmanager
def merged_environment():
    saved=os.environ.get("LEAFLOW_COOKIE")
    os.environ["LEAFLOW_COOKIE"]="\n".join(os.getenv(name,"") for name in ("LEAFLOW_COOKIE","LEAFLOW_ACCOUNTS","LEAFLOW_COOKIES"))
    try:
        yield
    finally:
        if saved is None:
            os.environ.pop("LEAFLOW_COOKIE",None)
        else:
            os.environ["LEAFLOW_COOKIE"]=saved


def notice(title, body, dry_run):
    if os.getenv("NOTIFY_ON_ALREADY","true").casefold()!="true":
        lines=[]
        skip=False
        for line in body.splitlines():
            if not line.startswith("  "):
                skip=line.startswith("☑️ ") and line.endswith(" 已完成")
            if not skip:
                lines.append(line)
        body="\n".join(lines)
    return notify_checkin(title,body,dry_run)


def compatible_summary(data):
    counts=data["accountStatistics"]
    rows=data["accounts"]
    stages=[part for row in rows for part in row["subtasks"]]
    reward=sum((part.get("values") or {}).get("reward",0) for part in stages if part["task"]=="每日签到")
    sign=counts["success"]+counts["already"]+(counts["skipped"] if data["dryRun"] else 0)
    balance={state:sum(part["task"]=="读取主站总余额" and part["status"]==state for part in stages)
             for state in ("success","skipped","failed")}
    print(f"SUMMARY total={len(rows)} succeeded={sign} failed={counts['failed']} reward_cny={reward:g} dry_run={'true' if data['dryRun'] else 'false'}")
    return {"application":"leaflow","mode":"dry-run" if data["dryRun"] else "live",
            "total":len(rows),"succeeded":sign,"failed":counts["failed"],"already":counts["already"],
            "skipped":counts["skipped"],"reward_cny":reward,"balance":balance,
            "elapsed_seconds":data["elapsedSeconds"],"exit_code":data["exitCode"]}


def main():
    check=LeaflowRun()
    task=Checkin(TITLE,CATALOG_ID,"LEAFLOW_COOKIE","LEAFLOW_DRY_RUN",
                (("读取已登录签到页",check.home),("每日签到",check.sign),("读取主站总余额",check.dashboard)),
                normalize_account=check.normalize)
    with merged_environment():
        return run_checkin(task,compatible_summary,send_notice=notice,prepare=check.configure,
                           stagger=check.get_delay,configuration_exit=2)


if __name__=="__main__":
    sys.exit(main())
