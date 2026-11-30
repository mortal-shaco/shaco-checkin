#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 百度搭子每日签到
# cron: 24 9 * * *
# qinglong-notification-tasks: 查询签到状态,领取登录积分
#
# 来源：wang448721577/agent-auto-signin scripts/dumate_signin.py（MIT）
# https://github.com/wang448721577/agent-auto-signin
# 分支：main
# 提交：99c5ad9a3e6a8e20659892ca8c4c6d645fe8a18c
# 原路径：scripts/dumate_signin.py
# SPDX-License-Identifier: MIT
#
# Copyright (c) wang448721577 / agent-auto-signin contributors
# 本维护版沿用上游 MIT 许可，保留原作者版权与归属声明。
#
# 合入来源：Minatoxiaohu/agent-auto-signin scripts/dumate_signin.py（MIT）
# https://github.com/Minatoxiaohu/agent-auto-signin
# 分支：main
# 提交：38bc8a2ece49585340b462629a76d54e87ac4152
"""百度搭子每日登录积分签到。

登录百度智能云控制台后，在浏览器开发者工具的网络面板中复制发往
console.bce.baidu.com 的完整 Cookie，写入 DUMATE_COOKIE，每个非空行一个账号。
建议包含 bce-user-info，用于正式请求的 csrftoken。可用原有两个环境变量别名。

命令默认为 auto，查询后仅在当日未发放时领取。claim 同样先核验当日状态。
status 仅查询。DUMATE_DRY_RUN=1 可完全离线验证配置与所选命令。
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from datetime import datetime
from fnmatch import fnmatchcase
from importlib import import_module, util
import inspect
import json
import os
import re
import sys
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

SCRIPT_NAME = "百度搭子每日签到"
CATALOG_ID = "6a8f3b3e39d831f5"
SCRIPT_FILENAME = "candidate.py"
API_BASE = "https://console.bce.baidu.com"
STATUS_PATH = "/api/dumate/points/loginBonusInfo"
CLAIM_PATH = "/api/dumate/points/loginBonus"
CSRF_COOKIE = "bce-user-info"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)
HTTP_TIMEOUT = 20
MAX_RESPONSE_BYTES = 256 * 1024
CRED_ENV = "DUMATE_COOKIE"
CRED_ALIASES = ("COOKIE_DUMATE", "BAIDU_DUMATE_COOKIE")
DRY_RUN_ENV = "DUMATE_DRY_RUN"
TIMEOUT_ENV = "DUMATE_TIMEOUT"
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}

QUERY_TASK = "查询签到状态"
CLAIM_TASK = "领取登录积分"
TASKS = (QUERY_TASK, CLAIM_TASK)
OUTCOMES = {
    "success": ("✅", "成功"),
    "already_complete": ("☑️", "已完成"),
    "skipped": ("⏭️", "跳过"),
    "failed": ("❌", "失败"),
}
UNSAFE_CHAR = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")
PHONE_NUMBER = re.compile(r"(?<!\d)(?:\+?86[ -]?)?1[3-9]\d(?:[ -]?\d{4}){2}(?!\d)")
SIGN_IN_DATE = re.compile(r"(?:(?:[0-9]{4}[-/])?[0-9]{1,2}[-/][0-9]{1,2}|[0-9]{8})")
PUBLIC_UID_FIELDS = ("publicUid", "publicUID", "public_uid", "uid", "UID")
IDENTITY_FIELDS = (
    "nickname", "nickName", "nick_name", "username", "userName", "user_name", "displayName",
    "display_name", *PUBLIC_UID_FIELDS,
)


class SafeError(Exception):
    """携带已脱敏的本地说明。"""


class NoRedirect(HTTPRedirectHandler):
    """禁止携带账号 Cookie 跟随重定向。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass
class TaskResult:
    outcome: str
    message: str


@dataclass
class AccountResult:
    index: int
    outcome: str
    tasks: dict[str, TaskResult]


@dataclass
class SignInStatus:
    issued: bool
    total_points: int | None
    days: list | None
    identity: str | None

    def statistics(self) -> str:
        parts = []
        if self.total_points is not None:
            parts.append(f"累计 {self.total_points} 积分")
        if self.days is not None:
            parts.append(f"已签 {len(self.days)} 天")
        return f"（{'，'.join(parts)}）" if parts else ""


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def elapsed_ms(start: float) -> int:
    return int((monotonic() - start) * 1000)


def emit_machine(record: dict) -> None:
    print(json.dumps(record, ensure_ascii=False), flush=True)


def read_settings(args: list[str]) -> tuple[str, int, list[str]]:
    if len(args) > 1 or (args and args[0] not in {"auto", "status", "claim"}):
        raise SafeError("命令须为 auto、status 或 claim")
    action = args[0] if args else "auto"
    timeout_raw = os.getenv(TIMEOUT_ENV, "").strip()
    try:
        timeout = int(timeout_raw) if timeout_raw else HTTP_TIMEOUT
    except ValueError:
        raise SafeError(f"{TIMEOUT_ENV} 须为整数秒") from None
    if not 5 <= timeout <= 90:
        raise SafeError(f"{TIMEOUT_ENV} 须在 5 到 90 秒之间")

    for name in (CRED_ENV, *CRED_ALIASES):
        raw = os.getenv(name, "")
        if raw.strip():
            log(f"凭据来源 {name}（内容已脱敏）")
            lines = (line.strip() for line in raw.split("\n"))
            return action, timeout, [line for line in lines if line and not line.startswith("#")]
    return action, timeout, []


def extract_csrf(cookie: str) -> str | None:
    for part in cookie.split(";"):
        name, separator, value = part.partition("=")
        if separator and name.strip() == CSRF_COOKIE:
            return value.strip().strip("\"'") or None
    return None


def api_request(
    path: str, cookie: str, csrf: str | None, timeout: int, method: str = "GET"
) -> tuple[int, dict]:
    headers = {
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json",
        "X-Requested-With": "XMLHttpRequest",
        "Origin": API_BASE,
        "Referer": API_BASE + "/",
        "User-Agent": UA,
        "Cookie": cookie,
        "Connection": "close",
    }
    if csrf:
        headers["csrftoken"] = csrf
    request = Request(
        API_BASE + path, data=b"{}" if method == "POST" else None, headers=headers, method=method
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=timeout) as response:
            code = response.status
            if code != 200:
                return code, {}
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            charset = response.headers.get_content_charset() or "utf-8"
    except HTTPError as exc:
        exc.close()
        return exc.code, {}
    except TimeoutError:
        raise SafeError("请求超时") from None
    except URLError as exc:
        message = "请求超时" if isinstance(exc.reason, TimeoutError) else "网络连接失败"
        raise SafeError(message) from None
    except (OSError, ValueError):
        raise SafeError("HTTP 请求失败") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise SafeError("接口响应超过大小限制")
    try:
        payload = json.loads(raw.decode(charset))
    except (UnicodeError, LookupError, ValueError, RecursionError):
        raise SafeError("接口响应无法解析为 JSON") from None
    if not isinstance(payload, dict):
        raise SafeError("接口响应结构异常")
    return code, payload


def number(value) -> int | None:
    return value if type(value) is int else None


def business_success(code: int, payload: dict) -> bool:
    return code == 200 and (payload.get("success") is True or number(payload.get("success")) == 1)


def check_login(code: int, payload: dict) -> None:
    if code in (401, 403) or payload.get("code") == "Unauthorized":
        raise SafeError("登录态已失效，请重新获取 Cookie")


def identity_from(payload: dict, cookie: str) -> str | None:
    # 仅识别账号身份字段。通知继续只使用匿名账号序号。
    result = payload.get("result")
    containers = [result, payload] if isinstance(result, dict) else [payload]
    for container in list(containers):
        for key in ("userInfo", "user"):
            if isinstance(container.get(key), dict):
                containers.append(container[key])

    secrets = {cookie}
    for part in cookie.split(";"):
        _, sep, value = part.partition("=")
        value = value.strip().strip("\"'")
        if sep and value:
            secrets.add(value)

    for container in containers:
        for key in IDENTITY_FIELDS:
            value = container.get(key)
            if number(value) is not None and key in PUBLIC_UID_FIELDS:
                value = str(value)
            if not isinstance(value, str) or not value.strip():
                continue
            if UNSAFE_CHAR.search(value) or PHONE_NUMBER.search(value):
                continue
            if any(value.strip() == secret or (len(secret) >= 8 and secret in value) for secret in secrets):
                continue
            return value
    return None


def parse_status(code: int, payload: dict, cookie: str) -> SignInStatus:
    check_login(code, payload)
    if not business_success(code, payload):
        raise SafeError(f"状态接口未确认成功（HTTP {code}）")
    result = payload.get("result")
    if not isinstance(result, dict):
        raise SafeError("状态接口未返回签到信息")
    issued = result.get("hasIssued")
    if type(issued) is not bool and number(issued) not in (0, 1):
        raise SafeError("状态接口未返回可核验的当日发放状态")
    days = result.get("signInDays")
    if not isinstance(days, list):
        days = None
    return SignInStatus(bool(issued), number(result.get("totalPoints")), days, identity_from(payload, cookie))


def safe_sign_in_days(days: list | None) -> list:
    # 保留机器输出中的日期，并排除响应列表中的任意文本或嵌套对象。
    return [
        day for day in days or []
        if type(day) in (str, int)
        and (SIGN_IN_DATE.fullmatch(str(day)) or (type(day) is int and 1 <= day <= 31))
    ]


def claim_points(
    cookie: str, csrf: str | None, timeout: int, status: SignInStatus
) -> tuple[TaskResult, dict, str | None]:
    if status.issued:
        message = f"今日已签过{status.statistics()}"
        return TaskResult("already_complete", message), {
            "result": "ALREADY", "report": message, "total_points": status.total_points,
            "sign_in_days": safe_sign_in_days(status.days),
        }, None

    code, payload = api_request(CLAIM_PATH, cookie, csrf, timeout, method="POST")
    check_login(code, payload)
    if business_success(code, payload) and payload.get("result") is not False:
        reward = number(payload.get("result"))
        message = "签到成功" if reward is None else f"成功领取 {reward} 积分"
        if status.total_points is not None:
            message += f"（查询时累计 {status.total_points} 积分）"
        return TaskResult("success", message), {
            "result": "CLAIMED", "report": message, "total_points": status.total_points,
        }, identity_from(payload, cookie)

    log(f"  ⚠️ 领取接口未确认成功（HTTP {code}），重新查询发放状态")
    check_code, check_payload = api_request(STATUS_PATH, cookie, csrf, timeout)
    checked = parse_status(check_code, check_payload, cookie)
    if not checked.issued:
        raise SafeError(f"领取未获业务确认且今日仍未发放（HTTP {code}）")
    message = f"复查确认今日已签过{checked.statistics()}"
    return TaskResult("already_complete", message), {
        "result": "ALREADY", "report": message, "total_points": checked.total_points,
    }, checked.identity


def log_task(result: TaskResult, start: float) -> None:
    icon, _ = OUTCOMES[result.outcome]
    log(f"  {icon} {result.message}（耗时 {elapsed_ms(start)}ms）")


def count_outcomes(outcomes) -> dict[str, int]:
    counts = dict.fromkeys(OUTCOMES, 0)
    for outcome in outcomes:
        counts[outcome] += 1
    return counts


def format_counts(counts: dict[str, int]) -> str:
    return " ".join(f"{label}={counts[outcome]}" for outcome, (_, label) in OUTCOMES.items())


def run_account(index: int, total: int, cookie: str, action: str, dry: bool, timeout: int) -> AccountResult:
    start = monotonic()
    log(f"—— 账号{index}/{total} 开始 ——")
    stage_start = monotonic()
    log("阶段1 校验 Cookie")
    try:
        cookie.encode("latin-1")
        cookie_valid = not UNSAFE_CHAR.search(cookie)
    except UnicodeEncodeError:
        cookie_valid = False
    if cookie_valid:
        csrf = extract_csrf(cookie)
        note = f"已检测到 {CSRF_COOKIE}" if csrf else f"⚠️ 未检测到 {CSRF_COOKIE}，正式请求可能被拒绝"
        log(f"  已读取凭据，{note}（耗时 {elapsed_ms(stage_start)}ms）")
    else:
        csrf = None
        log(f"  ❌ Cookie 含不支持的字符（耗时 {elapsed_ms(stage_start)}ms）")

    status = None
    machine = {}
    stage_start = monotonic()
    log(f"阶段2 {QUERY_TASK}")
    if not cookie_valid:
        query = TaskResult("skipped", "Cookie 含不支持的字符，未查询")
    elif dry:
        query = TaskResult("skipped", f"断网预演：将 GET {API_BASE}{STATUS_PATH}")
    else:
        try:
            code, payload = api_request(STATUS_PATH, cookie, csrf, timeout)
            status = parse_status(code, payload, cookie)
            if status.identity is not None:
                log(f"  官方账号身份 {status.identity}")
            today = "是" if status.issued else "否"
            query = TaskResult("success", f"状态已取得{status.statistics()}，今日已发放={today}")
        except SafeError as exc:
            query = TaskResult("failed", str(exc))
        except Exception:
            query = TaskResult("failed", "查询时发生未处理的运行异常")
    log_task(query, stage_start)

    stage_start = monotonic()
    log(f"阶段3 {CLAIM_TASK}")
    if action == "status":
        claim = TaskResult("skipped", "只读模式，未提交领取请求")
        if status is not None:
            code = "ALREADY" if status.issued else "PENDING"
            message = "今日已签过" if status.issued else "今日未签到"
            machine = {
                "result": code, "report": message + status.statistics(),
                "total_points": status.total_points,
            }
            if status.issued:
                machine["sign_in_days"] = safe_sign_in_days(status.days)
    elif dry and cookie_valid:
        claim = TaskResult("skipped", f"断网预演：仅当今日未发放才会 POST {API_BASE}{CLAIM_PATH}")
    elif status is None:
        claim = TaskResult("skipped", "未核验当日发放状态，未提交领取请求")
    else:
        try:
            claim, machine, identity = claim_points(cookie, csrf, timeout, status)
            if identity is not None and identity != status.identity:
                log(f"  官方账号身份 {identity}")
        except SafeError as exc:
            claim = TaskResult("failed", str(exc))
        except Exception:
            claim = TaskResult("failed", "领取时发生未处理的运行异常")
    log_task(claim, stage_start)

    tasks = {QUERY_TASK: query, CLAIM_TASK: claim}
    failed = not cookie_valid or any(result.outcome == "failed" for result in tasks.values())
    if failed:
        reason = next((result.message for result in tasks.values() if result.outcome == "failed"), query.message)
        machine = {"result": "ERROR", "report": reason}
        outcome = "failed"
    elif dry:
        machine = {"result": "DRY_RUN", "report": "预演通过", "dry_run": True}
        outcome = "skipped"
    else:
        outcome = "success"
    machine["account"] = index
    emit_machine(machine)
    counts = count_outcomes(result.outcome for result in tasks.values())
    log(f"账号{index} 统计  总任务={len(tasks)} {format_counts(counts)} 耗时={elapsed_ms(start)}ms")
    return AccountResult(index, outcome, tasks)


def notifications_enabled() -> bool:
    mode = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode in DISABLED:
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return mode in ENABLED
    identities = (
        CATALOG_ID, SCRIPT_FILENAME, f"scripts/{SCRIPT_FILENAME}", "scripts/dumate_signin.py",
        "dumate_signin.py", "dumate", SCRIPT_NAME,
    )
    selectors = re.split(r"[,;\s]+", selection.strip().lower())
    return any(
        fnmatchcase(identity.lower(), pattern)
        for pattern in selectors if pattern
        for identity in identities
    )


def load_panel_notify():
    sender = getattr(globals().get("QLAPI"), "systemNotify", None)
    if callable(sender):
        return sender
    try:
        module = import_module("QLAPI")
    except (Exception, SystemExit):
        return None
    for source in (module, getattr(module, "QLAPI", None)):
        sender = getattr(source, "systemNotify", None)
        if callable(sender):
            return sender
    return None


def load_notify_send():
    try:
        send = getattr(import_module("notify"), "send", None)
        if callable(send):
            return send
    except (Exception, SystemExit):
        pass
    directories = (os.getenv("QINGLONG_NOTIFY_DIR", "").strip(), "/ql/data/scripts", "/ql/scripts")
    for directory in directories:
        if not directory:
            continue
        path = os.path.join(directory, "notify.py")
        if not os.path.isfile(path):
            continue
        try:
            spec = util.spec_from_file_location("ql_notify", path)
            if spec is None or spec.loader is None:
                continue
            module = util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            if callable(send):
                return send
        except (Exception, SystemExit):
            continue
    return None


def call_panel_notify(send, message: str):
    arguments = {"title": SCRIPT_NAME, "content": message}
    try:
        signature = inspect.signature(send)
    except (TypeError, ValueError):
        return send(arguments)
    try:
        signature.bind(SCRIPT_NAME, message)
    except TypeError:
        try:
            signature.bind(**arguments)
        except TypeError:
            return send(arguments)
        return send(**arguments)
    return send(SCRIPT_NAME, message)


async def await_notification(result):
    return await result


def send_notification(body: str, dry: bool) -> str:
    if dry:
        return "skipped"
    try:
        if not notifications_enabled():
            return "skipped"
        with open(os.devnull, "w", encoding="utf-8") as quiet, redirect_stdout(quiet), redirect_stderr(quiet):
            panel_send = load_panel_notify()
            if panel_send is not None:
                result = call_panel_notify(panel_send, body)
            else:
                send = load_notify_send()
                if send is None:
                    return "unavailable"
                result = send(SCRIPT_NAME, body)
            if inspect.isawaitable(result):
                result = asyncio.run(await_notification(result))
        if result is False or (
            isinstance(result, dict)
            and (result.get("success") is False or result.get("code") not in (None, 0, 200, "0", "200"))
        ):
            return "failed"
    except (Exception, SystemExit):
        return "failed"
    return "sent"


def main(args: list[str] | None = None) -> int:
    started_at = datetime.now()
    started = monotonic()
    dry = os.getenv(DRY_RUN_ENV, "").strip().lower() in ENABLED
    mode = "dry-run" if dry else "live"
    print(f"{'=' * 56}\n  {SCRIPT_NAME}\n{'=' * 56}", flush=True)
    log(f"开始时间 {started_at:%Y-%m-%d %H:%M:%S}")
    log(f"运行模式 {mode}")
    log(f"目录 ID {CATALOG_ID}")

    reports = []
    config_error = None
    try:
        action, timeout, accounts = read_settings(sys.argv[1:] if args is None else args)
    except SafeError as exc:
        config_error = str(exc)
        accounts = []
        emit_machine({"result": "ERROR", "report": config_error})
    else:
        log(f"执行命令 {action}")
        if not accounts:
            config_error = (
                f"请配置 {CRED_ENV}。在百度智能云控制台的浏览器开发者工具中复制"
                "发往 console.bce.baidu.com 的完整 Cookie，每个非空行一个账号"
            )
            emit_machine({"result": "NO_AUTH", "report": config_error})
    log(f"账号数量 {len(accounts)}")
    if config_error:
        log(f"❌ {config_error}")
    else:
        reports = [
            run_account(index, len(accounts), cookie, action, dry, timeout)
            for index, cookie in enumerate(accounts, 1)
        ]

    account_counts = count_outcomes(report.outcome for report in reports)
    succeeded = account_counts["success"]
    failed = account_counts["failed"]
    skipped = account_counts["skipped"]
    if config_error:
        status, exit_code = "configuration-error", 2
    elif failed:
        status, exit_code = ("partial-failure" if succeeded or skipped else "failure"), 1
    else:
        status, exit_code = ("dry-run-success" if dry else "success"), 0

    task_details = {
        task: count_outcomes(report.tasks[task].outcome for report in reports)
        for task in TASKS
    }
    account_line = f"账号结果 总数={len(reports)} 成功={succeeded} 跳过={skipped} 失败={failed}"
    summary_lines = [account_line]
    for task, counts in task_details.items():
        summary_lines.append(f"{task} {format_counts(counts)}")
        for report in reports:
            result = report.tasks[task]
            summary_lines.append(f"  账号{report.index} {OUTCOMES[result.outcome][1]}，{result.message}")
    if config_error:
        summary_lines.append(f"配置错误，{config_error}")

    print("-" * 56, flush=True)
    log("任务统计")
    for line in summary_lines:
        log(line)
    notify_status = send_notification("\n".join(summary_lines), dry)
    notify_label = {"sent": "已发送", "skipped": "已跳过", "unavailable": "通知组件不可用", "failed": "发送失败"}
    log(f"通知状态 {notify_label[notify_status]}")
    finished_at = datetime.now()
    duration = elapsed_ms(started)
    log(f"总耗时 {duration}ms")
    log(f"完成时间 {finished_at:%Y-%m-%d %H:%M:%S}")
    status_label = {
        "success": "✅ 成功", "dry-run-success": "✅ 预演通过", "partial-failure": "❌ 部分账号失败",
        "failure": "❌ 失败", "configuration-error": "❌ 配置错误",
    }
    log(f"最终状态: {status_label[status]}")
    if dry and exit_code == 0:
        print("DRY_RUN_OK", flush=True)
    summary = {
        "catalogId": CATALOG_ID,
        "script": SCRIPT_FILENAME,
        "task": SCRIPT_NAME,
        "mode": mode,
        "status": status,
        "exitCode": exit_code,
        "accountsTotal": len(reports),
        "accountsSucceeded": succeeded,
        "accountsFailed": failed,
        "accountsSkipped": skipped,
        "elapsedMs": duration,
        "notifyStatus": notify_status,
        "finishedAt": finished_at.strftime("%Y-%m-%d %H:%M:%S"),
        "task_details": task_details,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
