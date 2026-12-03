#!/usr/bin/env python3
# name: 139云盘云朵任务
# cron: 11 0 * * *
# SPDX-License-Identifier: MIT
"""沿用本人云盘 SSO，验证并领取普通签到，展示真实任务与兑换目录。"""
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
import binascii
import contextlib
from datetime import timedelta,timezone
from decimal import Decimal
import sys
from urllib.parse import quote,urlencode


TITLE="139云盘云朵任务"
CATALOG="117317c83fa5c3cc"
BEIJING=timezone(timedelta(hours=8))
ORIGIN="https://yun.139.com"
AUTH=ORIGIN+"/orchestration/auth-rebuild/token/v1.0/querySpecToken"
SSO="https://caiyun.feixin.10086.cn/portal/auth/tyrzLogin.action"
MOBILE="https://m.mcloud.139.com"
H5=MOBILE+"/ycloud"
ACTIVITY="sign_in_3"
BALANCE="/signin/page/getCloudNum"
CALENDAR="/signin/page/infoV3"
SIGN="/signin/page/startSignIn"
TASKLIST="/signin/task/taskListV3"
EXCHANGE="/signin/page/exchangeList"


def credential(row):
    phone,sep,authorization=row.partition("|")
    phone=phone.strip()
    raw=authorization.strip().strip("'\"")
    if not sep or not re.fullmatch(r"1[0-9]{10}",phone) or not raw or any(not 32<=ord(x)<127 for x in raw):
        raise CheckinError("使用手机号|本人云盘 Authorization")
    has_prefix=raw.casefold().startswith("basic ")
    encoded=raw[6:].strip() if has_prefix else raw
    try:
        decoded=base64.b64decode(encoded+"="*(-len(encoded)%4),validate=True).decode()
    except (binascii.Error,UnicodeError,ValueError):
        decoded=""
    if decoded.startswith("pc:"):
        parts=decoded.split(":",2)
        if len(parts)!=3 or parts[1]!=phone or not parts[2]:
            raise AuthorizationStop("账号手机号与本人原登录会话不匹配")
        return phone,"Basic "+encoded
    if has_prefix:
        raise AuthorizationStop("官网 Basic 会话不符合原账号格式")
    value=f"pc:{phone}:{encoded}".encode()
    return phone,"Basic "+base64.b64encode(value).decode()


def positive_amount(value, label):
    if isinstance(value,bool) or not re.fullmatch(r"\d{1,16}(?:\.\d{1,4})?",str(value)):
        raise CheckinError(f"官方未确认 {label} 数值")
    return str(value)


def checked(reply,allow_accept_flag=False):
    for name in ("message","msg","detail"):
        value=reply.get(name)
        if isinstance(value,str):
            check_service_message(value)
            if re.search(r"未登录|令牌.*过期|身份失效|请重新登录|unauthorized",value,re.I):
                raise AuthorizationStop("官网登录会话已失效，请重新登录")
    if str(reply.get("code")) in ("403","429"):
        raise ServiceStop("官网限制操作，请在云盘官方入口处理")
    code=reply.get("code")
    if (type(code) not in (int,str) or code not in (0,"0")) and not (allow_accept_flag and reply.get("success") is True):
        raise CheckinError("服务未返回明确成功回执")
    return reply


class Cloud:
    def __init__(self):
        self.sessions={}
        self.balances={}
        self.device=""
        self.listed={}

    def configure(self):
        self.device=os.getenv("YDYP_DEVICE_ID","").strip()
        if self.device and not re.fullmatch(r"[!-~]{1,240}",self.device):
            raise CheckinError("本人 H5 Device ID 请求头字符无效")
        for key in ("YDYP_UPLOAD","YDYP_DELETE_AFTER","YDYP_TRY_ALL"):
            if os.getenv(key,"0").strip().lower() not in ENABLED|DISABLED:
                raise CheckinError(f"{key} 需填写原布尔开关格式")
        value=os.getenv("YDYP_INTERACT_LIMIT","30")
        if not re.fullmatch(r"(?:[1-9][0-9]?|100)",value):
            raise CheckinError("YDYP_INTERACT_LIMIT 需填写 1 至 100")

    def normalize(self,row):
        phone,_=credential(row)
        return phone,row

    def authorize(self,row,timeout):
        phone,basic=credential(row)
        account={"account":phone,"accountType":1}
        auth_header={"Authorization":basic,"Origin":ORIGIN,"Content-Type":"application/json","Referer":ORIGIN+"/w/"}
        reply=checked(json_reply(AUTH,timeout,headers=auth_header,method="POST",
                     post_data={"toSourceId":"001005","account":phone,"commonAccountInfo":account}),allow_accept_flag=True)
        body=reply.get("data")
        sso=body.get("token") if isinstance(body,dict) else None
        if not isinstance(sso,str) or not sso:
            raise AuthorizationStop("没有取得本人云盘 SSO 会话")
        reply=checked(json_reply(SSO+"?"+urlencode({"ssoToken":sso}),timeout,
                                 headers={"Authorization":basic,"Referer":ORIGIN+"/w/"}))
        body=reply.get("result")
        jwt=body.get("token") if isinstance(body,dict) else None
        if not isinstance(jwt,str) or not re.fullmatch(r"[!-~]{1,8192}",jwt):
            raise AuthorizationStop("没有取得本人云朵中心 JWT")
        self.sessions[row]=jwt
        return Result("success","本人云盘授权已确认",phone[:3]+"****"+phone[-4:])

    def home(self,row,timeout,endpoint,body=None):
        headers={"jwttoken":self.sessions[row],"activityid":ACTIVITY,"Origin":MOBILE,
                 "Referer":MOBILE+"/","Content-Type":"application/json"}
        if self.device:
            headers["deviceid"]=self.device
        value=checked(json_reply(H5+endpoint,timeout,headers=headers,method="GET" if body is None else "POST",
                                 post_data=body))
        return value.get("result")

    def balance(self,row,timeout):
        points=positive_amount(self.home(row,timeout,BALANCE),"AI 豆余额")
        self.balances[row]=points
        return Result("success",f"签到前 AI 豆余额 {points}",values={"balance":points})

    def today(self,result):
        if not isinstance(result,dict) or not isinstance(result.get("cal"),list):
            return None
        now=datetime.now(BEIJING).day
        found=[day.get("s") for day in result["cal"] if isinstance(day,dict)
               and str(day.get("d"))==str(now) and day.get("currentMonth") in (1,"1")]
        if len(found)!=1:
            return None
        return True if found[0] in (1,"1",True) else False if found[0] in (0,"0",False) else None

    def sign(self,row,timeout):
        status=self.today(self.home(row,timeout,CALENDAR))
        if status is True:
            return Result("already","官网确认今日已签到")
        if status is None:
            raise CheckinError("无法核实当日状态，未提交签到")
        receipt=self.home(row,timeout,SIGN)
        if not isinstance(receipt,dict) or receipt.get("todaySignIn") not in (True,1,"1"):
            raise CheckinError("本次签到未获清晰回执，请在官网核对")
        award=receipt.get("signInPoints")
        if type(award) is int and 0<=award<=100000:
            return Result("success",f"官网确认今日签到，奖励 {award} AI 豆",values={"awarded":award})
        return Result("success","官网返回今日签到成功")

    def tasks(self,row,timeout):
        reply=self.home(row,timeout,TASKLIST,{"marketname":ACTIVITY,"clientVersion":""})
        if isinstance(reply,dict):
            rows=[]
            for value in reply.values():
                rows.extend(value if isinstance(value,list) else [value] if isinstance(value,dict) else [])
        elif isinstance(reply,list):
            rows=reply
        else:
            raise CheckinError("云朵任务列表结构未确认")
        if not all(isinstance(item,dict) and str(item.get("id","")).isascii()
                   and str(item.get("id","")).isdigit() and isinstance(item.get("state"),str)
                   for item in rows):
            raise CheckinError("云朵任务字段未获确认")
        self.listed[row]=rows
        done=sum(item["state"]=="FINISH" for item in rows)
        return Result("success",f"读取本人云朵任务 {len(rows)} 项 · 完成 {done} 项",values={"total":len(rows),"complete":done})

    def manual(self,row,timeout):
        pending=[item for item in self.listed.get(row,[]) if item["state"]!="FINISH" and item.get("enable") not in (0,"0",False)]
        if pending:
            return Result("skipped",f"{len(pending)} 项仍需本人完成真实操作，请在云盘官方任务页办理")
        return Result("skipped","没有已知需要本人办理的云朵任务")

    def exchange(self,row,timeout):
        points=positive_amount(self.home(row,timeout,BALANCE),"最新 AI 豆余额")
        result=self.home(row,timeout,EXCHANGE)
        if not isinstance(result,dict):
            raise CheckinError("云朵兑换目录未获确认")
        available=[]
        for group in result.values():
            if not isinstance(group,list):
                continue
            for item in group:
                if not isinstance(item,dict) or item.get("onLine",1) in (0,"0",False):
                    continue
                price=str(item.get("POrder",""))
                if re.fullmatch(r"[0-9]{1,10}",price) and 0<int(price)<=Decimal(points):
                    available.append((int(price),item.get("prizeName"),item.get("dailyRemainderCount")))
        for price,name,remainder in sorted(available,key=lambda prize:prize[0]):
            if not isinstance(name,str):
                continue
            plain=re.sub(r"<[^>]*>","",name)
            phone,basic=credential(row)
            for sensitive in (row.partition("|")[2].strip(),basic,basic[6:],self.sessions[row],phone):
                plain=plain.replace(sensitive,"[凭据已隐藏]")
            label=safe_text(plain,row)[:80]
            if label:
                remaining=f" · 今日剩余 {remainder}" if type(remainder) is int and 0<=remainder<=1000000 else ""
                log(f"🎁 可兑换 {label} · {price} AI 豆{remaining}")
        count=len(available)
        return Result("success",f"最新 AI 豆余额 {points} · 可兑换 {count} 项（仅查询）",
                      values={"balance":points,"affordable":count})


def notification(title,body,dry):
    state=notify_checkin(title,body,dry)
    if dry or state in {"disabled","sent"}:
        return state
    token=os.getenv("PUSHPLUS_TOKEN","").strip()
    if token:
        try:
            response=json_reply("https://www.pushplus.plus/send",6,
                headers={"Content-Type":"application/json"},method="POST",
                post_data={"token":token,"title":title,"content":body})
            if response.get("code")==200:
                return "PushPlus"
        except CheckinError:
            pass
    key=os.getenv("SENDKEY","").strip()
    if key:
        url="https://sctapi.ftqq.com/"+quote(key,safe="")+".send"
        request=Request(url,method="POST",headers={"Content-Type":"application/x-www-form-urlencoded"},
                        data=urlencode({"title":title,"desp":body}).encode())
        try:
            with build_opener(RejectRedirects()).open(request,timeout=6) as response:
                receipt=json.loads(response.read(8193))
            if isinstance(receipt,dict) and receipt.get("code")==0:
                return "Server酱"
        except (OSError,ValueError):
            pass
    return state

@contextlib.contextmanager
def merged():
    original=os.environ.get("YDYP_ACCOUNTS")
    old_notify=os.environ.get("QINGLONG_NOTIFY")
    notify_enabled=(old_notify if old_notify is not None else "1").strip().lower() not in DISABLED
    active=[row for row in (original or "").splitlines() if row.strip() and not row.lstrip().startswith("#")]
    phone=os.getenv("YDYP_PHONE","").strip()
    auth=os.getenv("YDYP_AUTH","").strip()
    if phone or auth:
        active.append(f"{phone}|{auth}")
    os.environ["YDYP_ACCOUNTS"]="\n".join(active)
    os.environ["QINGLONG_NOTIFY"]="1" if notify_enabled else "0"
    try:
        yield
    finally:
        if old_notify is None:
            os.environ.pop("QINGLONG_NOTIFY",None)
        else:
            os.environ["QINGLONG_NOTIFY"]=old_notify
        if original is None:
            os.environ.pop("YDYP_ACCOUNTS",None)
        else:
            os.environ["YDYP_ACCOUNTS"]=original


def compatible(data):
    accounts=data["accountStatistics"]
    phases=data["taskStatistics"]
    return {"successCount":accounts["success"]+accounts["already"]+(accounts["skipped"] if data["dryRun"] else 0),
            "failureCount":accounts["failed"],"accountCount":data["accountsPlanned"],
            "stages":{"success":phases["success"],"alreadyComplete":phases["already"],
                      "skipped":phases["skipped"],"failure":phases["failed"]}}

def main():
    app=Cloud()
    task=Checkin(TITLE,CATALOG,"YDYP_ACCOUNTS","YDYP_DRY_RUN",
         (("本人官网认证",app.authorize),("AI 豆余额",app.balance),("每日签到",app.sign),
          ("云朵任务列表",app.tasks),("查阅待本人完成的任务",app.manual),("最新余额与只读兑换清单",app.exchange)),
          normalize_account=app.normalize)
    with merged():
        return run_checkin(task,compatible,prepare=app.configure,send_notice=notification)


if __name__=="__main__":
    sys.exit(main())
