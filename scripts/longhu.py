#!/usr/bin/env python3
# name: 龙湖天街签到
# cron: 5 8 * * *
# SPDX-License-Identifier: MIT
"""沿用 08:05 与旧 01:39 龙湖天街任务表，使用本人官方会员会话。"""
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
        if error.code in {403, 412, 418, 429, 451, 503} or 300 <= error.code < 400:
            raise ServiceStop(f"服务拒绝访问或要求稍后重试（HTTP {error.code}）") from None
        if error.code == 401:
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
            if not 3 <= timeout <= task.maximum_timeout:
                raise CheckinError(f"{task.timeout_name} 须在 3 至 {task.maximum_timeout} 秒之间")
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


from datetime import timedelta, timezone
from decimal import Decimal, InvalidOperation
import sys


BASE = "https://gw2c-hw-open.longfor.com"
MEMBER = "/supera/member/api/bff/pages/v2_6_0/v1/user-info"
BALANCE = "/supera/member/api/bff/pages/v2_6_0/v2/user-lz-balance"
RIYUEHU_MEMBER = "/riyuehu-miniapp-prod/service/ryh/user/info"
RIYUEHU_PROJECT = "B379F9F1-C176-4925-B6F6-92555AC62E61"
MARKETING = "/lmarketing-task-api-mvc-prod/openapi/task/v1/"
MINI = "11111111111686241863606037740000"
APP_ACTIVITY = "11111111111736501868255956070000"
LOTTERY = "11111111111725156856102879310000"
BEIJING = timezone(timedelta(hours=8))
RISKS = {"801810", "801811", "801812", "8040012", "8040016"}


def normalize_account(raw):
    token = raw.partition("|")[0].strip()
    if not token or re.search(r"[^!-~]|[&|]",token):
        raise CheckinError("需要本人官网会话，每行一个会员 Token")
    return token, token


def as_counter(value):
    text = str(value)
    if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,4})?",text):
        return None
    try:
        return str(Decimal(text))
    except InvalidOperation:
        return None


class LongforMember:
    def __init__(self, legacy):
        self.legacy = legacy
        self.app_mode = "auto"
        self.activity = MINI
        self.lottery = LOTTERY
        self.draw = False
        self.identities = {}
        self.duplicates = set()
        self.keys = {}
        self.headers = {}

    def configure(self):
        self.app_mode = os.getenv("LONGHU_APP_CHECKIN", "auto").strip().lower()
        if self.app_mode not in ("auto","manual","off"):
            raise CheckinError("LONGHU_APP_CHECKIN 需要 auto、manual 或 off")
        self.activity = os.getenv("LONG_FOR_SIGN_ACTIVITY",MINI) if self.legacy else MINI
        self.lottery = os.getenv("LONG_FOR_LOTTERY_ACTIVITY",LOTTERY)
        if self.legacy and any(not re.fullmatch(r"\d{1,60}",value) for value in (self.activity,self.lottery)):
            raise CheckinError("旧任务活动编号应填写数字")
        draw = os.getenv("LONG_FOR_ENABLE_LOTTERY","0").strip().lower()
        if self.legacy and draw not in ENABLED | DISABLED:
            raise CheckinError("LONG_FOR_ENABLE_LOTTERY 需要开启或关闭")
        self.draw = self.legacy and draw in ENABLED
        self.headers = {
            "X-LF-Bu-Code": os.getenv("LONGHU_BU_CODE","C20400"),
            "X-LF-Channel": os.getenv("LONGHU_CHANNEL","C2"),
            "User-Agent": os.getenv("LONGHU_UA","Qinglong/Longfor"),
        }
        self.keys = {role:os.getenv(f"LONGHU_{role.upper()}_CLIENT_KEY","").strip()
                     for role in ("member","task")}
        if any(re.search(r"[^ -~]", value) for value in (*self.keys.values(),*self.headers.values())):
            raise CheckinError("官网会话字段含有不可用字符")

    def reply(self, token, path, timeout, body=None):
        mode = "member" if path in (MEMBER,BALANCE) else "task"
        headers = {"Accept":"application/json",**self.headers}
        if self.keys[mode]:
            headers["X-Gaia-Api-Key"] = self.keys[mode]
        if mode == "member":
            headers.update(lmToken=token)
        else:
            headers.update({"X-LF-UserToken":token,"Content-Type":"application/json"})
        payload = json_reply(BASE+path,timeout,headers=headers,method="GET" if body is None else "POST",
                             post_data=body)
        code = str(payload.get("code",""))
        check_service_message(str(payload.get("message") or ""))
        if code in RISKS:
            raise ServiceStop("站点要求设备或账号验证，请在官方入口处理")
        if code == "801001":
            raise AuthorizationStop("龙湖会员会话已过期，请在官方入口登录更新")
        detail = payload.get("data")
        if code != "0000" or not isinstance(detail,dict):
            raise CheckinError("龙湖接口未提供有效业务回执")
        return detail

    def profile(self, token, timeout):
        data = self.reply(token,MEMBER,timeout)
        identity = data.get("memberId") or data.get("userId")
        if isinstance(identity,(str,int)) and identity:
            owner = self.identities.setdefault(str(identity),token)
            if owner != token:
                self.duplicates.add(token)
                return Result("skipped","与本轮已处理账号的会员一致")
        nickname = safe_text(data.get("nickName") or data.get("nickname"),token)
        identity_label = nickname[:1]+"***" if re.fullmatch(r"[A-Za-z\u3400-\u9fff][A-Za-z0-9 _\u3400-\u9fff]{1,30}",nickname) else ""
        level = safe_text(data.get("levelName"),token)
        details = "会员身份已核验"
        if level:
            details += f" · 等级 {level}"
        counters = {}
        if (growth := as_counter(data.get("growthValue"))) is not None:
            counters["growthValue"] = growth
            details += f" · 成长值 {growth}"
        try:
            balance = self.reply(token,BALANCE,timeout)
        except (AuthorizationStop,ServiceStop):
            raise
        except CheckinError:
            details += " · 珑珠余额暂不可用"
        else:
            if (current := as_counter(balance.get("balance"))) is not None:
                counters["balance"] = current
                details += f" · 珑珠余额 {current}"
            if (expires := as_counter(balance.get("expiringLz"))) is not None:
                counters["expiring"] = expires
                details += f" · 待过期 {expires}"
        return Result("success",details,identity_label,counters)

    def calendar(self, token, timeout, activity):
        fields = self.reply(token,MARKETING+"signature/page-info",timeout,{"activity_no":activity})
        now = datetime.now(BEIJING)
        try:
            now = datetime.fromtimestamp(int(fields["current_date_time"])/1000,BEIJING)
        except (TypeError,ValueError,OverflowError,OSError,KeyError):
            pass
        entries = fields.get("seven_days_signs")
        if not isinstance(entries,list):
            raise CheckinError("活动日历未确认")
        for entry in entries:
            if not isinstance(entry,dict):
                continue
            try:
                date = tuple(int(entry[name]) for name in ("sign_year","sign_month","sign_day"))
                state = int(entry["sign_status"])
            except (ValueError,TypeError,KeyError):
                continue
            if date == (now.year,now.month,now.day):
                return state == 20
        raise CheckinError("活动日历没有已确认的今日状态")

    def sign(self, token, timeout, activity, write):
        if token in self.duplicates:
            return Result("skipped","合并同一会员")
        if self.calendar(token,timeout,activity):
            return Result("already","日历确认今日已签到")
        if not write:
            return Result("skipped","日历显示未签到，请在龙湖 App 完成")
        try:
            signed = self.reply(token,MARKETING+"signature/clock",timeout,{"activity_no":activity})
        except (AuthorizationStop,ServiceStop):
            raise
        except CheckinError:
            raise CheckinError("签到写入结果未知，请到官方入口核对") from None
        if signed.get("is_popup") == 1:
            return Result("success","正常签到已取得业务回执")
        if self.calendar(token,timeout,activity):
            return Result("success","活动日历已确认签到")
        raise CheckinError("签到未获确认，请到官方入口核对")

    def mini(self, token, timeout):
        return self.sign(token,timeout,self.activity,write=True)

    def app(self, token, timeout):
        if self.app_mode == "off":
            return Result("skipped","APP 独立签到已关闭")
        return self.sign(token,timeout,APP_ACTIVITY,write=self.app_mode=="auto")

    def draw_once(self, token, timeout):
        if not self.draw or token in self.duplicates:
            return Result("skipped","未启用此会员的旧抽奖流程")
        request = {"activity_no":self.lottery,"task_id":""}
        receipt = self.reply(token,MARKETING+"lottery/sign",timeout,request)
        tickets = receipt.get("ticket_times")
        if not re.fullmatch(r"\d{1,9}",str(tickets)):
            raise CheckinError("抽奖次数未经确认")
        if int(tickets) == 0:
            return Result("skipped","官网没有未用免费抽奖机会")
        reward = self.reply(token,MARKETING+"lottery/luck",timeout,request)
        if not reward.get("desc"):
            raise CheckinError("抽奖结果未知，请到官方入口核对")
        return Result("success","一次免费抽奖取得业务回执")


def legacy_summary(data):
    rows = data["accounts"]
    accounts = data["accountStatistics"]
    stages = data["taskStatistics"]
    return {"accounts":len(rows), "results":rows,"success":accounts["success"]+accounts["already"],
            "failed":accounts["failed"],"alreadyComplete":stages["already"],"skipped":stages["skipped"],
            "elapsedSec":data["elapsedSeconds"],"notify":data["notification"],"startedAt":data["startTime"],
            "finishedAt":data["finishTime"]}


def riyuehu_auth_check(send_notice):
    client_key = os.getenv("LONGHU_RYH_CLIENT_KEY", "").strip()

    def prepare():
        if re.search(r"[^!-~]", client_key):
            raise CheckinError("日月湖官网客户端凭据含有不可用字符")

    def profile(token, timeout):
        headers = {"Accept": "application/json", "Content-Type": "application/json", "token": token}
        if client_key:
            headers["X-Gaia-Api-Key"] = client_key
        reply = json_reply(BASE + RIYUEHU_MEMBER, timeout, headers=headers, method="POST",
                           post_data={"data": {"projectId": RIYUEHU_PROJECT}})
        check_service_message(str(reply.get("message") or reply.get("msg") or ""))
        code = str(reply.get("code", ""))
        if code in RISKS | {"403", "412", "429"}:
            raise ServiceStop("日月湖要求人工验证或暂缓请求，请在官方入口处理")
        if code in {"401", "801001"}:
            raise AuthorizationStop("日月湖会话已过期，请在官方入口登录更新")
        data = reply.get("data")
        if code != "10000" or not isinstance(data, dict):
            raise CheckinError("服务未确认日月湖本人会话")
        nickname = data.get("nickName")
        mobile = data.get("mobile")
        if not (isinstance(nickname, str) and nickname.strip() or
                isinstance(mobile, str) and re.fullmatch(r"(?:\+86)?1[\d*]{10}", mobile)):
            raise CheckinError("日月湖本人资料字段未获确认")
        return Result("success", "日月湖本人会话已确认")

    def auth_summary(data):
        summary = legacy_summary(data)
        for row in summary["results"]:
            row["ok"] = row["status"] == "success"
        return {**summary, "mode": "dry-run" if data["dryRun"] else "live"}

    task = Checkin("龙湖日月湖 · 只读登录检查", "b4130175dc0a855e", "LONGHU_RYH_TOKEN", "LONGHU_DRY_RUN",
                   (("查询日月湖本人会员资料", profile),), timeout=20, timeout_name="LONGHU_TIMEOUT",
                   maximum_timeout=120, credential_alias="LONG_FOR_TOKEN", fail_invalid_configuration=True,
                   normalize_account=normalize_account)
    return run_checkin(task, auth_summary, prepare=prepare, configuration_exit=2, send_notice=send_notice)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    switches = [os.getenv(key,"0").strip().lower() for key in ("LONGHU_DRY_RUN","LONG_FOR_DRY_RUN")]
    os.environ["LONGHU_DRY_RUN"] = next((value for value in switches if value not in DISABLED), "0")
    send_notice = (lambda *args:"disabled") if "--no-notify" in argv else None
    if "--legacy-auth-check" in argv or "--auth-check" in argv:
        return riyuehu_auth_check(send_notice)
    legacy = "--legacy-lottery" in argv
    member = LongforMember(legacy)
    task = Checkin("龙湖天街签到"+(" · 旧 01:39 调度" if legacy else ""), "b4130175dc0a855e",
                   "LONGHU_ACCOUNTS", "LONGHU_DRY_RUN",
                   (("会员资料及珑珠余额",member.profile),("小程序日日签",member.mini),
                    ("旧抽奖",member.draw_once) if legacy else ("APP 专属签到",member.app)),
                   timeout=20,timeout_name="LONGHU_TIMEOUT",maximum_timeout=120,
                   credential_alias="LONG_FOR_TOKEN",fail_invalid_configuration=True,
                   normalize_account=normalize_account)
    return run_checkin(task,legacy_summary,prepare=member.configure,configuration_exit=2,
                       send_notice=send_notice)


if __name__ == "__main__":
    sys.exit(main())
