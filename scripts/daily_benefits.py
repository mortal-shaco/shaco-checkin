#!/usr/bin/env python3
# name: WPS天天领福利（可选任务中心）
# cron: 47 1 1 1 1
# SPDX-License-Identifier: MIT
"""普通 WPS 会员会话和当前官网活动，保留旧打卡信息的只读模式。"""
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


import base64
import contextlib
from datetime import timedelta,timezone
import secrets
import sys
from urllib.parse import parse_qsl,urlencode,urlsplit


CATALOG="35a9f7fe38bde305"
TITLE="WPS 天天领福利"
BEIJING=timezone(timedelta(hours=8))
ACT="https://personal-act.wps.cn"
BUS="https://personal-bus.wps.cn"
IDENTITY="https://account.wps.cn/p/auth/check"
MARKET="https://tiance.wps.cn/dce/exec/api/market/activity"
PAGE=ACT+"/activity-rubik/activity/page_info"
ACTION=ACT+"/activity-rubik/activity/component_action"
CLOCK=BUS+"/activity/clock_in/v1/info"
CENTER_PORTAL=ACT+"/rubik2/portal/HD2025031821201822/YM2025041617143388"
CHANNELS=(
    {"channel_code":"AUTOPCHYZXYYHD3737","platform":8,"version":"0.0.0.0"},
    {"channel_code":"HYGW5004,GWHD5002","platform":8,"version":"","device":1,"hdid":"","filter_info":{}},
)
TASKS={"checkin","reward","trial","lottery","task_center","task_center_lottery"}


def objects(value):
    if isinstance(value,dict):
        yield value
        for item in value.values():
            yield from objects(item)
    elif isinstance(value,list):
        for item in value:
            yield from objects(item)


def integer(value, label):
    if isinstance(value,bool) or not re.fullmatch(r"\d{1,16}",str(value)):
        raise CheckinError(f"{label} 未获官方确认")
    return int(value)


def exact_field(value,field):
    result=value.get(field)
    if not isinstance(result,(str,int)) or isinstance(result,bool) or not re.fullmatch(r"[A-Za-z0-9_\-.:]{1,160}",str(result)):
        raise CheckinError(f"活动 {field} 缺失或无效")
    return result


@dataclass(frozen=True)
class Account:
    cookie: str
    fields: dict
    uid: str
    agent: str
    draw_limit: int
    center_url: str


@dataclass(frozen=True)
class Portal:
    activity: str
    page: str
    url: str
    params: dict

    @classmethod
    def from_url(cls,value):
        if not isinstance(value,str) or len(value)>2048:
            raise CheckinError("WPS 活动地址格式无效")
        parts=urlsplit(value)
        matched=re.fullmatch(r"/rubik2/portal/([A-Za-z0-9_-]+)/([A-Za-z0-9_-]+)/?",parts.path)
        if parts.scheme!="https" or parts.netloc!="personal-act.wps.cn" or not matched or parts.fragment:
            raise CheckinError("活动地址必须是 WPS 官网的活动页面")
        return cls(*matched.groups(),value,dict(parse_qsl(parts.query,keep_blank_values=True)))


def account_fields(row, clock, requirements):
    raw=row.strip()
    if raw.startswith("{"):
        try:
            data=json.loads(raw)
        except json.JSONDecodeError:
            raise CheckinError("WPS 账号 JSON 格式无效") from None
        if not isinstance(data,dict):
            raise CheckinError("WPS 账号 JSON 须为对象")
    elif "|" in raw:
        uid,_,cookie=raw.partition("|")
        data={"user_id":uid,"cookies":cookie}
    else:
        data={"cookies":raw}
    cookie=data.get("cookies") or data.get("cookie")
    if not isinstance(cookie,str) or not cookie.strip() or any(ord(char)<32 or ord(char)>255 for char in cookie):
        raise CheckinError("账号配置缺少本人 WPS 完整 Cookie")
    if clock and "=" not in cookie:
        cookie="wps_sid="+cookie
    parts=[part.strip().partition("=") for part in cookie.split(";") if part.strip()]
    if not parts or any(not sep or not re.fullmatch(r"[A-Za-z0-9_.-]+",name.strip()) or not value.strip()
                        for name,sep,value in parts):
        raise CheckinError("WPS Cookie 字段格式异常")
    fields={name.strip():value.strip() for name,_,value in parts}
    uid=str(data.get("user_id") or "")
    if "task_center" in requirements and not re.fullmatch(r"\d{1,24}",uid):
        raise CheckinError("任务中心需要本人同会话用户数字 ID")
    agent=data.get("user_agent") or os.getenv("WPS_USER_AGENT","Qinglong/WPS")
    if not isinstance(agent,str) or any(ord(char)<32 or ord(char)>255 for char in agent):
        raise CheckinError("WPS User-Agent 格式无效")
    max_draw=integer(data.get("max_lottery_limit",5),"任务中心抽奖限制")
    center=data.get("task_center_url","")
    if center:
        center=Portal.from_url(center).url
    return Account(cookie,fields,uid,agent,max_draw,center)


def check_payload(payload):
    if not isinstance(payload,dict):
        raise CheckinError("WPS 响应结构异常")
    for key in ("msg","message","error","ext_msg"):
        text=str(payload.get(key) or "")
        check_service_message(text)
        if re.search(r"未登录|重新登录|Token已过期|userNotLogin|ErrNotLogin",text,re.I):
            raise AuthorizationStop("WPS 会员会话已失效，请在官网重新登录")
    if payload.get("code") in (401,2000000):
        raise AuthorizationStop("WPS 登录会话未确认")
    if payload.get("code") in (403,429):
        raise ServiceStop("WPS 限制请求，请在官网处理")
    return payload


class Benefits:
    def __init__(self, clock):
        self.clock=clock
        self.tasks=set()
        self.restart=False
        self.portal={}
        self.pages={}
        self.claimed=set()

    def configure(self):
        raw=os.getenv("WPS_TASKS","checkin,reward")
        self.tasks={name.strip() for name in raw.split(",") if name.strip()}
        if not self.clock and (not self.tasks or self.tasks-TASKS):
            raise CheckinError("WPS_TASKS 需填写原活动中的任务名称")
        restart=os.getenv("WPS_RESTART_SERIES","0").strip().lower()
        if not self.clock and restart not in DISABLED | ENABLED:
            raise CheckinError("WPS_RESTART_SERIES 需填写 1 或 0")
        self.restart=restart in ENABLED

    def normalize(self,row):
        tasks={item.strip() for item in os.getenv("WPS_TASKS","checkin,reward").split(",")}
        account=account_fields(row,self.clock,() if self.clock else tasks)
        sid=account.fields.get("wps_sid")
        return ("session",sid) if sid else ("cookie",tuple(sorted(account.fields.items()))),row

    def request(self, account, endpoint, timeout, *, method="GET", params=None, body=None, headers=None):
        host=urlsplit(endpoint).netloc
        if not endpoint.startswith("https://") or host not in ("account.wps.cn","tiance.wps.cn","personal-act.wps.cn","personal-bus.wps.cn"):
            raise CheckinError("请求超出 WPS 官网会话范围")
        csrf=account.fields.get("act_csrf_token") or account.fields.get("csrf")
        common={"Cookie":account.cookie,"User-Agent":account.agent,"Accept":"application/json",
                "Content-Type":"application/json","Origin":ACT,"Referer":ACT+"/"}
        if csrf:
            common.update({"X-Act-Csrf-Token":csrf,"X-CSRFToken":csrf})
        if params:
            endpoint+="?"+urlencode(params)
        return check_payload(json_reply(endpoint,timeout,headers={**common,**(headers or {})},
                            method=method,post_data=body,max_bytes=2_097_152))

    def proven(self, reply):
        if not (reply.get("result")=="ok" or type(reply.get("code")) is int and reply["code"]==0):
            raise CheckinError("WPS 未返回明确的正常业务状态")
        return reply

    def identity(self,row,timeout,require_uid=False):
        account=account_fields(row,self.clock,self.tasks)
        result=self.proven(self.request(account,IDENTITY,timeout,method="POST"))
        user=result.get("data") if isinstance(result.get("data"),dict) else result
        name=safe_text(user.get("nickname") or user.get("user_name"),account.cookie)
        if self.clock and not name:
            raise CheckinError("WPS 账号身份响应缺少可靠记录")
        safe_name=name[:1]+"***" if re.fullmatch(r"[A-Za-z\u3400-\u9fff][A-Za-z0-9 _\u3400-\u9fff]{1,30}",name) else ""
        observed=user.get("userid") or user.get("user_id") or user.get("uid")
        if account.uid and observed is not None and str(observed)!=account.uid:
            raise AuthorizationStop("本人用户 ID 与官网会话不一致")
        if require_uid and (not account.uid or str(observed)!=account.uid):
            raise AuthorizationStop("官网当前会话未明确证实任务中心用户 ID")
        return Result("success","WPS 会员会话已确认",safe_name)

    def clock_info(self,row,timeout):
        account=account_fields(row,True,[])
        reply=self.proven(self.request(account,CLOCK,timeout,
                    params={"client_type":1,"page_index":0,"page_size":2}))
        data=reply.get("data")
        if not isinstance(data,dict):
            raise CheckinError("WPS 打卡活动结构异常")
        days=integer(data.get("continuous_days"),"连续打卡天数")
        rewards=data.get("reward_list")
        rewards=rewards.get("list") if isinstance(rewards,dict) else None
        if not isinstance(rewards,list):
            raise CheckinError("WPS 打卡活动奖励字段缺失")
        details=f"当前连续打卡 {days} 天"
        if rewards:
            first=rewards[0]
            if not isinstance(first,dict) or not (name:=safe_text(first.get("sku_name") or first.get("mb_name"),account.cookie)):
                raise CheckinError("奖励名称未获确认")
            details+=f" · 奖励 {name}"
        return Result("success",details+" · 仅查询活动信息")

    def discover(self,row,timeout):
        if not self.tasks & {"checkin","reward","trial","lottery"}:
            return Result("skipped","当前只配置任务中心")
        account=account_fields(row,False,self.tasks)
        candidates=[]
        for channel_index,channel in enumerate(CHANNELS):
            try:
                result=self.proven(self.request(account,MARKET,timeout,method="POST",body=channel))
            except (AuthorizationStop,ServiceStop):
                raise
            except CheckinError:
                continue
            for item in objects(result):
                link=item.get("link")
                if not isinstance(link,str) or not link.startswith(ACT+"/rubik2/portal/"):
                    continue
                try:
                    portal=Portal.from_url(link)
                except CheckinError:
                    continue
                position=portal.params.get("position","")
                title=item.get("title")
                if position=="pc_nvc_activity_fuli":
                    priority=0
                elif "fuli" in position:
                    priority=1
                elif title in ("福利中心","天天领福利"):
                    priority=2
                else:
                    continue
                candidates.append((priority,channel_index,portal))
        if not candidates:
            raise CheckinError("官网未确认当前福利中心入口")
        portal=min(candidates,key=lambda item:item[:2])[2]
        self.portal[row]=portal
        self.pages[row]=self.page(account,portal,timeout)
        return Result("success","从官方渠道确认福利中心与活动状态")

    def page(self,account,portal,timeout):
        query={"activity_number":portal.activity,"page_number":portal.page,
               "filter_params":json.dumps(portal.params,ensure_ascii=False,separators=(",",":"))}
        reply=self.proven(self.request(account,PAGE,timeout,params=query,headers={"Referer":portal.url}))
        components=reply.get("data")
        if not isinstance(components,list):
            raise CheckinError("福利页面未提供活动结构")
        return [item for item in components if isinstance(item,dict)]

    def component(self,row,name):
        found=next((item for item in self.pages.get(row,[]) if isinstance(item.get(name),dict)),None)
        if found is None:
            raise CheckinError(f"官网缺少 {name} 当前活动组件")
        return found

    def submit(self,account,portal,timeout,component,module,code,action,data,*,allow_rejection=False):
        csrf=account.fields.get("act_csrf_token") or account.fields.get("csrf")
        if not csrf:
            raise AuthorizationStop("操作需要本人 WPS 会话随附的 CSRF 字段")
        body={"component_uniq_number":{"activity_number":portal.activity,"page_number":portal.page,
                   "component_number":exact_field(component,"number"),"component_node_id":exact_field(component,"component_node_id"),
                   "filter_params":portal.params},
              "component_type":code,"component_action":module+"."+action,module:data}
        response=self.request(account,ACTION,timeout,method="POST",body=body,headers={"Referer":portal.url})
        message=str(response.get("msg") or response.get("message") or "")
        if allow_rejection and response.get("result")!="ok" and re.search(r"not in series|series records|已领取|already received",message,re.I):
            return {"success":False,"reason":message}
        result=self.proven(response)
        states=result.get("data")
        state=states.get(module) if isinstance(states,dict) else None
        if state is None and action=="receive" and isinstance(states,dict):
            state=states.get("lottery_v2")
        if not isinstance(state,dict):
            raise CheckinError("活动操作未返回业务回执")
        check_payload(state)
        if state.get("success") is not True and not allow_rejection:
            raise CheckinError("活动未确认成功，请在官网核对")
        return state

    def calendar(self,row):
        component=self.component(row,"fragment_collect")
        module=component["fragment_collect"]
        rows=module.get("sign_records")
        if not isinstance(rows,list):
            raise CheckinError("未取得签到日历")
        raw=component.get("server_time")
        if raw is not None:
            stamp=integer(raw,"活动服务时间")
            if stamp>10**12:
                stamp/=1000
            try:
                day=datetime.fromtimestamp(stamp,BEIJING).date().isoformat()
            except (ValueError,OverflowError,OSError):
                raise CheckinError("活动服务时间无效") from None
        else:
            day=datetime.now(BEIJING).date().isoformat()
        records=[item for item in rows if isinstance(item,dict)]
        today=next((item for item in records if item.get("sign_date")==day),None)
        days=sum(item.get("sign_status")=="signed" for item in records)
        return component,module,day,today,days

    def check_in(self,row,timeout):
        if "checkin" not in self.tasks:
            return Result("skipped","签到未启用")
        account=account_fields(row,False,self.tasks)
        portal=self.portal[row]
        component,state,day,record,days=self.calendar(row)
        if record and record.get("sign_status")=="signed":
            return Result("already",f"官网确认今日已签到 · 连续 {days} 天")
        if record is None:
            raise CheckinError("官网未提供今天可核对的签到状态")
        series=state.get("sign_series_id") or ""
        details={"sign_date":day,"series_id":series,"is_new_sign_series":not series}
        result=self.submit(account,portal,timeout,component,"fragment_collect",42,"sign_in",details,allow_rejection=True)
        if result.get("success") is not True:
            reason=str(result.get("reason") or "")
            check_service_message(reason)
            if not self.restart or not re.search(r"not in series|series records",reason,re.I):
                raise CheckinError("签到未获确认或系列已失效，请在官网核对")
            self.submit(account,portal,timeout,component,"fragment_collect",42,"sign_in",
                        {**details,"sign_date":"","is_new_sign_series":True})
        self.pages[row]=self.page(account,portal,timeout)
        _,_,_,refreshed,days=self.calendar(row)
        if not refreshed or refreshed.get("sign_status")!="signed":
            raise CheckinError("签到日历尚未确认本次提交")
        return Result("success",f"官网日历确认签到 · 连续 {days} 天")

    def reward(self,row,timeout):
        if "reward" not in self.tasks:
            return Result("skipped","七天奖励未启用")
        account=account_fields(row,False,self.tasks)
        portal=self.portal[row]
        component,state,_,_,days=self.calendar(row)
        if days<7:
            return Result("skipped","尚未达到七天签到")
        series=exact_field(state,"sign_series_id")
        key=(account.fields.get("wps_sid",account.cookie),portal.activity,series)
        if key in self.claimed or any(state.get(k) is True for k in ("received","has_received","reward_received")):
            return Result("already","当前签到系列的奖励已处理")
        data=self.submit(account,portal,timeout,component,"fragment_collect",42,"receive",
                         {"series_id":series},allow_rejection=True)
        msg=str(data.get("reason") or data.get("send_msg") or "")
        if data.get("success") is True:
            self.claimed.add(key)
            return Result("success","WPS 确认七天奖励领取")
        if re.search(r"已领取|already received",msg,re.I):
            self.claimed.add(key)
            return Result("already","WPS 确认当前奖励已领取")
        raise CheckinError("七天奖励未获确认")

    def trial(self,row,timeout):
        if "trial" not in self.tasks:
            return Result("skipped","未启用会员试用")
        account=account_fields(row,False,self.tasks)
        portal=self.portal[row]
        component=self.component(row,"divide_prize")
        state=component["divide_prize"]
        remaining=integer(state.get("remain_times"),"可用试用次数")
        if not remaining or state.get("join_reach_limit"):
            return Result("skipped","官网没有可用会员试用机会")
        offers=state.get("divide_prize_details")
        if not isinstance(offers,list):
            raise CheckinError("会员试用场次未获确认")
        eligible=[item for item in offers if isinstance(item,dict) and item.get("has_join") is False
                  and "会员" in str(item.get("title") or "")]
        for item in eligible[:remaining]:
            self.submit(account,portal,timeout,component,"divide_prize",32,"sign_up",
                        {key:exact_field(item,key) for key in ("cycle_id","session_id")})
        if not eligible:
            return Result("skipped","没有明确未参加的试用活动")
        return Result("success",f"官网确认试用申请 {min(len(eligible),remaining)} 项")

    def lottery(self,account,portal,timeout,components,limit=None):
        for component in components:
            state=component.get("lottery_v2")
            sessions=state.get("lottery_list") if isinstance(state,dict) else None
            if not isinstance(sessions,list):
                continue
            for session in sessions:
                if not isinstance(session,dict) or session.get("session_status")!="IN_PROGRESS":
                    continue
                if session.get("stock_status") not in ("IN_STOCK","",None):
                    continue
                chances=integer(session.get("times"),"当前抽奖次数")
                if limit is not None:
                    chances=min(chances,limit)
                if not chances:
                    continue
                for _draw in range(chances):
                    self.submit(account,portal,timeout,component,"lottery_v2",45,"exec",
                                {"session_id":exact_field(session,"session_id")})
                return Result("success",f"官网确认 {chances} 次活动抽奖")
        return Result("skipped","没有明确有效并有名额的抽奖机会")

    def daily_draw(self,row,timeout):
        if "lottery" not in self.tasks:
            return Result("skipped","未启用天天抽奖")
        return self.lottery(account_fields(row,False,self.tasks),self.portal[row],timeout,self.pages[row])

    def center(self,row,timeout):
        if not self.tasks & {"task_center","task_center_lottery"}:
            return Result("skipped","任务中心未启用")
        account=account_fields(row,False,self.tasks)
        portal=Portal.from_url(account.center_url or CENTER_PORTAL)
        parts=self.page(account,portal,timeout)
        member=next((item.get("task_center_user_info") for item in parts if item.get("type")==36),None)
        if not isinstance(member,dict):
            raise CheckinError("未确认任务中心账户积分")
        points=integer(member.get("integral"),"任务中心积分")
        expiring=integer(member.get("advent_integral"),"即将过期积分")
        self.pages[(row,"center")]=(portal,parts)
        return Result("success",f"任务中心积分 {points} · 即将过期 {expiring}",values={"points":points,"expiring":expiring})

    def center_sign(self,row,timeout):
        if "task_center" not in self.tasks:
            return Result("skipped","任务中心签到未启用")
        account=account_fields(row,False,self.tasks)
        self.identity(row,timeout,require_uid=True)
        try:
            from Crypto.Cipher import AES,PKCS1_v1_5
            from Crypto.PublicKey import RSA
            from Crypto.Util.Padding import pad
        except ImportError:
            raise CheckinError("任务中心正常加密需要 pycryptodome") from None
        result=self.proven(self.request(account,BUS+"/sign_in/v1/encrypt/key",timeout))
        key=result.get("data")
        if not isinstance(key,str) or len(key)>8192:
            raise CheckinError("未取得 WPS 官网提供的 public key")
        try:
            public=RSA.import_key(base64.b64decode(key,validate=True)).public_key()
            chars="abcdefghijklmnopqrstuvwxyz0123456789"
            session_key=("".join(secrets.choice(chars) for _ in range(22))+str(int(time.time()))).encode()
            content=json.dumps({"user_id":int(account.uid),"platform":64},separators=(",",":")).encode()
            extra=base64.b64encode(AES.new(session_key,AES.MODE_CBC,session_key[:16]).encrypt(pad(content,16))).decode()
            token=base64.b64encode(PKCS1_v1_5.new(public).encrypt(session_key)).decode()
        except (TypeError,ValueError):
            raise CheckinError("WPS 官方加密回执无法校验") from None
        receipt=self.proven(self.request(account,BUS+"/sign_in/v1/sign_in",timeout,method="POST",
                           body={"encrypt":True,"extra":extra,"pay_origin":"pc_ucs_rwzx_sign"},headers={"token":token}))
        refreshed=self.center(row,timeout)
        return Result("already" if receipt.get("already_signed") is True else "success",
                      "取得 WPS 任务中心签到回执，已刷新积分",values=refreshed.values)

    def center_draw(self,row,timeout):
        if "task_center_lottery" not in self.tasks:
            return Result("skipped","任务中心抽奖未启用")
        account=account_fields(row,False,self.tasks)
        portal,components=self.pages[(row,"center")]
        if not account.center_url:
            return Result("skipped","任务中心抽奖需配置本人官网当前活动链接")
        status=self.lottery(account,portal,timeout,components,account.draw_limit)
        if status.status=="success":
            self.center(row,timeout)
        return status


@contextlib.contextmanager
def combined(clock):
    old=os.environ.get("WPS_ACCOUNTS")
    value=os.getenv("wps_ck","")
    if clock and value:
        os.environ["WPS_ACCOUNTS"]="\n".join([old or "",value])
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("WPS_ACCOUNTS",None)
        else:
            os.environ["WPS_ACCOUNTS"]=old


def compatible(data):
    totals=data["accountStatistics"]
    return {"succeeded":totals["success"]+totals["already"]+(totals["skipped"] if data["dryRun"] else 0),
            "failed":totals["failed"],"accountCount":data["accountsPlanned"],"results":data["accounts"]}


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    clock="--clock-info" in argv
    adapter=Benefits(clock)
    if clock:
        phases=(("本人 WPS 身份检查",adapter.identity),("只读打卡活动",adapter.clock_info))
    else:
        phases=(("确认官网福利入口",adapter.discover),("签到前七天领奖",adapter.reward),("免费会员签到",adapter.check_in),
                ("会员试用",adapter.trial),("天天抽奖",adapter.daily_draw),("签到后七天领奖",adapter.reward),
                ("任务中心积分查询",adapter.center),("任务中心签到",adapter.center_sign),("任务中心抽奖",adapter.center_draw))
    config=Checkin("WPS 打卡活动信息" if clock else TITLE,CATALOG,"WPS_ACCOUNTS","WPS_DRY_RUN",
                   phases,timeout=30,normalize_account=adapter.normalize)
    with combined(clock):
        return run_checkin(config,compatible,prepare=adapter.configure)


if __name__=="__main__":
    sys.exit(main())
