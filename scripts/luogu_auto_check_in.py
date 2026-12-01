#!/usr/bin/env python3
# name: 洛谷每日打卡
# cron: 32 7 * * *
# qinglong-notification-tasks: 每日打卡
# SPDX-License-Identifier: MIT
# 上游：Luogu-Plugins/Luogu-Auto-Check-in（fa465365763977dbf3b10b05d84f9bc71df99b2e）
# https://github.com/Luogu-Plugins/Luogu-Auto-Check-in

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import asyncio
import builtins
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
import fnmatch
from http.client import HTTPException
import importlib
import importlib.util
import inspect
import io
import json
import os
from pathlib import Path
import random
import re
import time
from typing import NamedTuple
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


NAME = "洛谷每日打卡"
TASK = "每日打卡"
CATALOG_ID = "5ca27bc67826bfe2"
ORIGIN = "https://www.luogu.com.cn"
URL = ORIGIN + "/index/ajax_punch"
TIMEOUT = 10
RESPONSE_LIMIT = 65536
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
DEFAULT_HEADERS = {
    "Accept": "application/json",
    "Referer": ORIGIN + "/",
    "User-Agent": "Mozilla/5.0",
    "X-Requested-With": "XMLHttpRequest",
}
OPTIONAL_HEADERS = {
    name.lower(): name
    for name in (
        *DEFAULT_HEADERS,
        "Accept-Language", "Origin", "Sec-Ch-Ua", "Sec-Ch-Ua-Mobile",
        "Sec-Ch-Ua-Platform", "Sec-Fetch-Dest", "Sec-Fetch-Mode", "Sec-Fetch-Site",
    )
}
COOKIE_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
PHONE = re.compile(r"(?<!\d)1[3-9](?:[ -]*\d){9}(?!\d)")
OUTCOMES = {
    "success": ("✅", "成功"),
    "already_complete": ("☑️", "已完成"),
    "skipped": ("⏭️", "跳过"),
    "failed": ("❌", "失败"),
}


class Outcome(NamedTuple):
    status: str
    message: str
    identity: str = ""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def parse_cookie(line):
    cookie = line.strip(" \t")
    if cookie[:7].lower() == "cookie:":
        cookie = cookie[7:].strip(" \t")
    if not cookie or not cookie.isascii() or not cookie.isprintable():
        return None
    for part in (cookie[:-1] if cookie.endswith(";") else cookie).split(";"):
        key, separator, _ = part.strip().partition("=")
        if not separator or not COOKIE_NAME.fullmatch(key):
            return None
    return cookie


def request_headers():
    value = os.getenv("LUOGU_HEADERS_JSON", "").strip()
    headers = DEFAULT_HEADERS.copy()
    if not value:
        return headers
    try:
        supplied = json.loads(value)
    except (ValueError, RecursionError):
        return None
    if not isinstance(supplied, dict):
        return None
    for name, header_value in supplied.items():
        name = OPTIONAL_HEADERS.get(name.lower())
        if not name or not isinstance(header_value, str) or not (
            header_value.isascii() and header_value.isprintable()
        ):
            return None
        if name == "Origin" and header_value != ORIGIN:
            return None
        if name == "Referer" and not header_value.startswith(ORIGIN + "/"):
            return None
        headers[name] = header_value
    return headers


def jitter_minutes():
    value = os.getenv("LUOGU_JITTER_MINUTES", "30").strip()
    if value.isascii() and value.isdecimal() and len(value) <= 3:
        minutes = int(value)
        if minutes < 720:
            return minutes
    return None


def official_identity(payload, cookie):
    more = payload.get("more")
    profiles = [payload]
    if isinstance(more, dict):
        profiles.append(more)
    profiles.extend(profile["user"] for profile in profiles[:] if isinstance(profile.get("user"), dict))
    names = ("nickname", "username", "displayName", "display_name")
    uid_fields = ("publicUid", "public_uid", "uid")
    cookie_pairs = [part.strip().partition("=") for part in cookie.split(";")]
    for field in (*names, *uid_fields):
        is_uid = field in uid_fields
        for profile in profiles:
            value = profile.get(field)
            if is_uid and type(value) is int and value > 0:
                value = str(value)
            if not isinstance(value, str) or not value.strip() or len(value) > 120:
                continue
            if not value.isprintable() or PHONE.search(value) or value == cookie:
                continue
            if is_uid and not re.fullmatch(r"[1-9][0-9]{0,9}", value):
                continue
            # 接口明确返回的公开 UID 可以与 Cookie 中的 _uid 相同。
            if any(
                value == secret or (len(secret) >= 4 and secret in value)
                for key, _, secret in cookie_pairs
                if not (is_uid and key in {"_uid", "uid"})
            ):
                continue
            return value
    return ""


def classify_response(payload, cookie):
    if not isinstance(payload, dict) or type(payload.get("code")) is not int:
        return Outcome("failed", "接口缺少可识别的业务状态")
    if payload["code"] == 200:
        return Outcome("success", "打卡成功", official_identity(payload, cookie))
    if payload["code"] == 201:
        return Outcome("already_complete", "今日已打卡", official_identity(payload, cookie))
    return Outcome("failed", "接口未确认打卡，请检查登录状态及服务可用性")


def check_in(cookie, headers):
    request = Request(URL, headers={**headers, "Cookie": cookie}, method="GET")
    try:
        with build_opener(NoRedirect()).open(request, timeout=TIMEOUT) as response:
            if response.status != 200:
                return Outcome("failed", f"HTTP {response.status}，打卡未获确认")
            body = response.read(RESPONSE_LIMIT + 1)
    except HTTPError as error:
        error.close()
        if 300 <= error.code < 400:
            return Outcome("failed", "接口返回跳转，请检查登录状态")
        return Outcome("failed", f"HTTP {error.code}，打卡未获确认")
    except (URLError, OSError, HTTPException):
        return Outcome("failed", "洛谷请求失败或超时，打卡未获确认")
    if len(body) > RESPONSE_LIMIT:
        return Outcome("failed", "接口响应超出大小限制")
    try:
        payload = json.loads(body)
    except (ValueError, RecursionError):
        return Outcome("failed", "接口未返回有效的 JSON")
    return classify_response(payload, cookie)


def notification_selected():
    mode = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode != "auto" and mode not in TRUE_VALUES:
        return False
    selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is None:
        return True
    script = Path(__file__).absolute()
    names = [CATALOG_ID, script.name]
    if "scripts" in script.parts:
        scripts_index = len(script.parts) - 1 - script.parts[::-1].index("scripts")
        relative = Path(*script.parts[scripts_index + 1:]).as_posix()
        names.extend((relative, f"scripts/{relative}"))
    patterns = re.split(r"[,;\s]+", selectors.strip())
    return any(fnmatch.fnmatchcase(name, pattern) for pattern in patterns for name in names)


def notification_sender():
    api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    sender = getattr(api, "systemNotify", None)
    if callable(sender):
        return sender
    try:
        sender = getattr(importlib.import_module("QLAPI"), "systemNotify", None)
    except Exception:
        sender = None
    if callable(sender):
        return sender

    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
    except Exception:
        sender = None
    if callable(sender):
        return sender

    directories = [os.getenv("QINGLONG_NOTIFY_DIR"), "/ql/data/scripts", "/ql/scripts"]
    for directory in filter(None, directories):
        path = Path(directory) / "notify.py"
        try:
            if not path.is_file():
                continue
            spec = importlib.util.spec_from_file_location("notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
        except Exception:
            continue
        if callable(sender):
            return sender
    return None


def deliver_notification(body, dry_run):
    if dry_run or not notification_selected():
        return "未启用"
    try:
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            sender = notification_sender()
            if sender is None:
                return "⚠️ 无可用的青龙通知渠道"
            delivered = sender(NAME, body)
            if inspect.isawaitable(delivered):
                delivered = asyncio.run(delivered)
    except (Exception, SystemExit):
        return "⚠️ 青龙通知发送失败"
    return "⚠️ 青龙通知发送失败" if delivered is False else "已发送"


def statistics(results):
    return {status: sum(result.status == status for result in results) for status in OUTCOMES}


def format_counts(counts):
    return "，".join(f"{label} {counts[status]}" for status, (_, label) in OUTCOMES.items())


def account_result(index, outcome, elapsed):
    icon, _ = OUTCOMES[outcome.status]
    identity = f" ｜ 官方账号 {outcome.identity}" if outcome.identity else ""
    log(f"账号 {index} ｜ {icon} {outcome.message}{identity} ｜ 阶段耗时 {elapsed:.2f} 秒")
    log(f"账号 {index} ｜ 共 1 项，{format_counts(statistics([outcome]))} ｜ 耗时 {elapsed:.2f} 秒")


def main():
    started = time.monotonic()
    mode = os.getenv("LUOGU_DRY_RUN", "").strip().lower()
    dry_run = mode in TRUE_VALUES
    invalid_mode = mode not in {"", *TRUE_VALUES, *FALSE_VALUES}
    lines = os.getenv("LUOGU_COOKIE", "").replace("\r\n", "\n").split("\n")
    accounts = [parse_cookie(line) for line in lines if line.strip(" \t\r")]
    headers = request_headers()
    jitter = jitter_minutes()

    print(f"========== {NAME} ==========")
    log(f"开始时间 {datetime.now().astimezone():%Y-%m-%d %H:%M:%S %z}")
    log(f"运行模式 {'配置核验' if invalid_mode else '离线预演' if dry_run else '正式运行'} ｜ 账号数 {len(accounts)}")

    configuration_error = ""
    if invalid_mode:
        configuration_error = "LUOGU_DRY_RUN 开关值无效"
    elif not accounts:
        configuration_error = "缺少 LUOGU_COOKIE，请按每行一个账号配置"
    elif not any(accounts):
        configuration_error = "LUOGU_COOKIE 没有格式有效的账号"
    elif headers is None:
        configuration_error = "LUOGU_HEADERS_JSON 无效，请检查请求头名称和值"
    elif jitter is None:
        configuration_error = "LUOGU_JITTER_MINUTES 应为 0 到 719 的整数"
    if configuration_error:
        log(f"❌ 配置检查失败 ｜ {configuration_error}")

    results = []
    interrupted = False
    try:
        if not (dry_run or configuration_error) and jitter:
            delay = random.randint(0, 2 * jitter) * 60
            log(f"定时窗口 ｜ {delay} 秒后开始打卡")
            time.sleep(delay)
        for index, cookie in enumerate(accounts, 1):
            stage_started = time.monotonic()
            log(f"账号 {index} ｜ 阶段 1/1 {TASK}")
            if configuration_error:
                outcome = Outcome("failed", configuration_error)
            elif cookie is None:
                outcome = Outcome("failed", "Cookie 格式无效")
            elif dry_run:
                outcome = Outcome("skipped", "账号格式已核验，离线预演跳过请求")
            else:
                outcome = check_in(cookie, headers)
            results.append(outcome)
            account_result(index, outcome, time.monotonic() - stage_started)
    except KeyboardInterrupt:
        interrupted = True
        log("⚠️ 运行已中断，未完成的账号停止处理")
        for index in range(len(results) + 1, len(accounts) + 1):
            outcome = Outcome("skipped", "中断后未确认打卡结果")
            results.append(outcome)
            account_result(index, outcome, 0)

    counts = statistics(results)
    summary_lines = [
        f"账号共 {len(accounts)} 个，{format_counts(counts)}",
        f"{TASK} ｜ {format_counts(counts)}",
    ]
    if configuration_error and not results:
        summary_lines.append(configuration_error)
    summary_lines.extend(f"账号 {index} ｜ {entry.message}" for index, entry in enumerate(results, 1))

    if interrupted:
        status, status_text, exit_code = "failure", "运行中断", 130
    elif configuration_error:
        status, status_text, exit_code = "configuration-error", "配置失败", 1
    elif counts["failed"]:
        partial = counts["success"] or counts["already_complete"]
        status = "partial-failure" if partial else "failure"
        status_text, exit_code = ("部分账号失败" if partial else "运行失败"), 1
    elif dry_run:
        status, status_text, exit_code = "dry-run", "离线预演完成", 0
    else:
        status, status_text, exit_code = "success", "运行完成", 0

    print("----------------------------------------")
    for line in summary_lines[:2]:
        log(line)
    notification = deliver_notification("\n".join(summary_lines), dry_run or invalid_mode)
    log(f"通知状态 ｜ {notification}")
    log(f"完成时间 {datetime.now().astimezone():%Y-%m-%d %H:%M:%S %z} ｜ 总耗时 {time.monotonic() - started:.2f} 秒")
    log(f"最终状态 ｜ {status_text}")
    summary = {
        "status": status,
        "dry_run": dry_run,
        "accounts": {"total": len(accounts), **counts},
        "task_details": {TASK: counts},
        "account_details": [
            {"account": index, "status": entry.status, "result": entry.message}
            for index, entry in enumerate(results, 1)
        ],
        "notification": notification,
    }
    if configuration_error:
        summary["configuration_error"] = configuration_error
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
