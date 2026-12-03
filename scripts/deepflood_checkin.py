#!/usr/bin/env python3
# name: DeepFlood 签到
# cron: 0 0 * * *
# SPDX-License-Identifier: MIT
# 依据公开接口事实独立实现。

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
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

# qinglong-forum-attendance: begin
from datetime import timedelta, timezone
import math
import random
from urllib.parse import urlencode


@dataclass(frozen=True)
class ForumCheckin:
    title: str
    catalog_id: str
    origin: str
    credential_name: str
    dry_name: str
    mode_name: str
    days_name: str
    timeout_name: str = ""
    strict_records: bool = False


def configured_integer(name, default, lower, upper):
    try:
        value = int(os.getenv(name, str(default)).strip())
    except ValueError:
        raise CheckinError(f"{name} 须填写整数") from None
    if not lower <= value <= upper:
        raise CheckinError(f"{name} 须在 {lower} 至 {upper} 之间")
    return value


def configured_flag(name, default="false"):
    value = os.getenv(name, default).strip().lower()
    if value not in ENABLED | DISABLED:
        raise CheckinError(f"{name} 须填写布尔值")
    return value in ENABLED


def choose_forum_identity(reply, credential):
    public_names = ("nickname", "username", "displayName", "display_name", "public_uid", "uid")
    public_profiles = [reply, *(reply.get(key) for key in ("data", "user", "account"))]
    for profile in public_profiles:
        if isinstance(profile, dict):
            for name in public_names:
                if label := safe_text(profile.get(name), credential):
                    return label
    return ""


def forum_request(config, credential, endpoint, timeout, *, method="GET"):
    headers = {"Cookie": credential, "Origin": config.origin, "Referer": f"{config.origin}/board",
               "Accept": "application/json", "User-Agent": "Mozilla/5.0"}
    if method == "POST":
        headers["Content-Type"] = "application/json"
    reply = json_reply(config.origin + endpoint, timeout, headers=headers, method=method, max_bytes=2 * 1024 * 1024)
    check_service_message(str(reply.get("message") or ""))
    if str(reply.get("status")) in {"403", "429", "503"}:
        raise ServiceStop("论坛要求人工验证或限制操作，已停止")
    return reply


def attend(config, credential, timeout, mode):
    reply = forum_request(config, credential, f"/api/attendance?{urlencode({'random': mode})}", timeout, method="POST")
    identity = choose_forum_identity(reply, credential)
    message = str(reply.get("message") or "")
    if re.search(r"已完成签到|今日已签到|已经签到|今天已签到|重复签到", message):
        return Result("already", "今日已签到", identity)
    if not re.search(r"(?:无法|没有|未|不)签到成功|签到失败", message) and (
        reply.get("success") is True or ("签到成功" in message and "鸡腿" in message)
    ):
        reward = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(?:个|枚)?\s*鸡腿", message)
        detail = f"签到成功，获得 {reward[1]} 个鸡腿" if reward else "签到成功"
        return Result("success", detail, identity)
    raise CheckinError("论坛未确认签到成功，请检查登录状态")


def eligible_record(record, strict, cutoff):
    try:
        if not isinstance(record, list) or len(record) < 4 or not isinstance(record[3], str):
            raise ValueError
        raw_stamp = record[3]
        stamp = datetime.fromisoformat(raw_stamp[:-1] + "+00:00" if raw_stamp.endswith("Z") else raw_stamp)
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        if stamp < cutoff:
            return stamp, None
        description = record[2] if isinstance(record[2], str) else ""
        if "签到收益" not in description or "鸡腿" not in description:
            return stamp, None
        amount = record[0]
        if not isinstance(amount, (int, float)) or isinstance(amount, bool) or not math.isfinite(amount):
            raise ValueError
        return stamp, amount
    except (ValueError, OverflowError):
        if strict:
            raise CheckinError("收益记录中的时间或奖励格式无效") from None
        return None, None


def aggregate_rewards(config, credential, timeout, days):
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    values = []
    for page in range(1, 11):
        reply = forum_request(config, credential, f"/api/account/credit/page-{page}", timeout)
        rows = reply.get("data")
        if reply.get("success") is not True or not isinstance(rows, list):
            raise CheckinError("论坛未确认收益查询成功")
        if not rows:
            break
        reached_cutoff = False
        for record in rows:
            stamp, amount = eligible_record(record, config.strict_records, cutoff)
            if stamp is None:
                continue
            if stamp < cutoff:
                reached_cutoff = True
            elif amount is not None:
                values.append(amount)
        if reached_cutoff:
            break
        if page < 10:
            time.sleep(0.2)
    count = len(values)
    total = round(sum(values), 2)
    average = round(sum(values) / count, 2) if count else 0
    period = "今天" if days == 1 and config.strict_records else f"近{days}天"
    return Result("success", f"{period}签到记录 {count} 条，鸡腿共 {total} 个，平均 {average} 个",
                  values={"period": period, "days_count": count, "total_amount": total, "average": average})


def run_forum(config):
    timeout = 15
    days = 30
    delay_max = 0
    reward_mode = "true"

    def prepare():
        nonlocal timeout, days, delay_max, reward_mode
        days = configured_integer(config.days_name, 30, 1, 365)
        if config.timeout_name:
            timeout = configured_integer(config.timeout_name, 15, 1, 120)
        largest = configured_integer("MAX_RANDOM_DELAY", 3600, 0, 86_400)
        if configured_flag("RANDOM_SIGNIN"):
            delay_max = largest
        if config.strict_records:
            reward_mode = os.getenv(config.mode_name, "true").strip() or "true"
        else:
            reward_mode = "true" if configured_flag(config.mode_name, "true") else "false"

    def sign(credential, _):
        return attend(config, credential, timeout, reward_mode)

    def rewards(credential, _):
        return aggregate_rewards(config, credential, timeout, days)

    def schedule():
        return random.randint(0, delay_max) if delay_max else 0

    def compatibility(data):
        accounts = data["accountStatistics"]
        passed = accounts["success"] + accounts["already"] + (accounts["skipped"] if data["dryRun"] else 0)
        failed = data["accountsPlanned"] if data["configurationError"] else accounts["failed"]
        totals = data["taskStatistics"]
        if config.strict_records:
            old = {"event": "deepflood_summary", "dry_run": data["dryRun"], "total": data["accountsPlanned"],
                   "succeeded": passed, "failed": failed,
                   "ok": data["exitCode"] == 0}
            print("SUMMARY_JSON=" + json.dumps(old, ensure_ascii=False, separators=(",", ":")), flush=True)
            return {**old, "tasks": {"total": totals["tasks"], **{key: totals[key] for key in ICONS}},
                    "duration": data["elapsedSeconds"], "exit_code": data["exitCode"]}
        status = data["status"]
        if data["configurationError"] and not failed:
            failed = 1
        if not data["configurationError"]:
            state = {"dry-run": "DRY-RUN", "success": "成功", "partial-failure": "部分失败", "failure": "失败"}[status]
            print(f"状态: {state} | 账号总数: {len(data['accounts'])} | 成功: {passed} | 失败: {failed}", flush=True)
        return {"mode": "dry-run" if data["dryRun"] else "live", "results": data["accounts"],
                "accounts": {"total": data["accountsPlanned"], "success": passed, "failed": failed},
                "tasks": {"total": totals["tasks"], "success": totals["success"], "alreadyComplete": totals["already"],
                          "skipped": totals["skipped"], "failed": totals["failed"]},
                "startedAt": data["startTime"], "finishedAt": data["finishTime"]}

    task = Checkin(config.title, config.catalog_id, config.credential_name, config.dry_name,
                   (("每日签到", sign), ("签到收益统计", rewards)), cookie=True)
    return run_checkin(task, compatibility, prepare=prepare, stagger=schedule, configuration_exit=2)
# qinglong-forum-attendance: end

FORUM = ForumCheckin("DeepFlood 签到", "01d51606a735260a", "https://www.deepflood.com", "DEEPFLOOD_COOKIE", "DEEPFLOOD_DRY_RUN", "DF_RANDOM", "DEEPFLOOD_STATS_DAYS", "DEEPFLOOD_TIMEOUT", strict_records=True)

if __name__ == "__main__":
    raise SystemExit(run_forum(FORUM))
