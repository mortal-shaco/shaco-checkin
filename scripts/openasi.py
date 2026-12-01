#!/usr/bin/env python3
# name: OpenASI 每日签到
# cron: 52 9 * * *
# qinglong-notification-tasks: 查询签到状态,每日签到
# SPDX-License-Identifier: MIT
# 来源 https://github.com/photopai67/openasi-auto-checkin
# 提交 fc14ca9e36d5c19d43b039d03a9af81afbadf38c
# 原路径 src/openasi_checkin/api.py
#
# MIT License
#
# Copyright (c) 2026 OpenASI Checkin Contributors
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""使用本人有效令牌查询 OpenASI 当日签到状态，必要时签到。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import json
import os
import subprocess
import sys
from datetime import datetime
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

TITLE = "OpenASI 每日签到"
CATALOG_ID = "2209eb63ba0ac304"
BASE_URL = "https://api.openasi.bitmiracle.cn/api/"
TASKS = ("查询签到状态", "每日签到")
OUTCOMES = ("success", "already_complete", "skipped", "failed")
LABELS = dict(zip(OUTCOMES, ("成功", "已完成", "跳过", "失败")))
RESPONSE_LIMIT = 65536
TIMEOUT = 15


class OpenASIError(Exception):
    """当前步骤失败，可以安全输出公开错误描述。"""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def valid_token(token):
    return bool(token) and all(33 <= ord(character) <= 126 for character in token)


def post(opener, action, token):
    request = Request(
        BASE_URL + action,
        data=b'{"data":{}}',
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "openasi-checkin/1.0",
            "Authorization": f"Bearer {token}",
        },
        method="POST",
    )
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            body = response.read(RESPONSE_LIMIT + 1)
            renewed_token = response.headers.get("set-auth-token") or token
    except HTTPError as error:
        raise OpenASIError(f"HTTP {error.code}") from None
    except (URLError, OSError, HTTPException):
        raise OpenASIError("网络请求失败") from None

    if len(body) > RESPONSE_LIMIT:
        raise OpenASIError("响应超过大小限制")
    try:
        payload = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        raise OpenASIError("响应无法解析") from None
    if not isinstance(payload, dict):
        raise OpenASIError("响应格式异常")
    error = payload.get("error")
    if isinstance(error, dict) or error or payload.get("code") or payload.get("message"):
        raise OpenASIError("服务未确认该操作")
    data = payload.get("data")
    if not isinstance(data, dict) or not valid_token(renewed_token):
        raise OpenASIError("响应格式异常")
    return data, renewed_token


def run_account(opener, token):
    try:
        status, token = post(opener, "getCheckinStatus", token)
        checked_in = status.get("checkedInToday")
        if checked_in is True:
            return (("success", "今天已签到"), ("already_complete", "今天已签到"))
        if checked_in is not False:
            raise OpenASIError("缺少有效签到状态")
    except OpenASIError as error:
        return (("failed", str(error)), ("skipped", "签到状态未确认"))

    try:
        result, _ = post(opener, "checkin", token)
    except OpenASIError as error:
        return (("success", "今日尚未签到"), ("failed", str(error)))
    amount = result.get("amount")
    detail = f"获得 {amount} 积分" if type(amount) is int and 0 <= amount <= 10**9 else "服务已确认签到"
    return (("success", "今日尚未签到"), ("success", detail))


NOTIFY_PROGRAM = """
import asyncio
import importlib
import inspect
import runpy
import sys

title, body, *paths = sys.argv[1:]
try:
    sender = getattr(importlib.import_module("QLAPI"), "systemNotify", None)
except (Exception, SystemExit):
    sender = None
if not callable(sender):
    for path in paths:
        try:
            sender = runpy.run_path(path).get("send")
        except (Exception, SystemExit):
            continue
        if callable(sender):
            break
if not callable(sender):
    sys.exit(2)
try:
    result = sender(title, body)
    if inspect.isawaitable(result):
        result = asyncio.run(result)
except (Exception, SystemExit):
    sys.exit(1)
sys.exit(1 if result is False else 0)
"""


def notify(body):
    if os.getenv("QINGLONG_NOTIFY", "0").lower().strip() not in {"1", "true", "yes", "on"}:
        return
    script_dir = Path(__file__).resolve().parent
    configured_dir = os.getenv("QINGLONG_NOTIFY_DIR")
    directories = [script_dir, script_dir.parent, Path("/ql/data/scripts"), Path("/ql/scripts")]
    if configured_dir:
        directories.insert(0, Path(configured_dir))
    paths = [str(directory / "notify.py") for directory in directories if (directory / "notify.py").is_file()]
    environment = os.environ.copy()
    environment.pop("OPENASI_TOKEN", None)
    try:
        delivery = subprocess.run(
            [sys.executable, "-c", NOTIFY_PROGRAM, TITLE, body, *paths],
            cwd=script_dir, env=environment, timeout=TIMEOUT, check=False,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        if delivery.returncode != 0:
            print("青龙通知未送达")
    except (OSError, subprocess.TimeoutExpired):
        print("青龙通知未送达")


def main():
    start = datetime.now().astimezone()
    dry_run = os.getenv("OPENASI_DRY_RUN", "0").strip().lower() in {"1", "true", "yes", "on"}
    tokens = list(dict.fromkeys(line.strip() for line in os.getenv("OPENASI_TOKEN", "").splitlines() if line.strip()))
    mode = "dry-run" if dry_run else "live"
    print(f"{TITLE} | 开始 {start:%Y-%m-%d %H:%M:%S %z} | 模式 {mode} | {len(tokens)} 个账号")
    details = {task: dict.fromkeys(OUTCOMES, 0) for task in TASKS}
    messages = []
    failed = success = already_complete = skipped = 0
    opener = build_opener(NoRedirect()) if tokens and not dry_run else None
    for index, token in enumerate(tokens, 1):
        if not valid_token(token):
            result = (("failed", "令牌格式无效"), ("skipped", "未发起网络请求"))
            failed += 1
        elif dry_run:
            result = (("skipped", "断网预演"), ("skipped", "断网预演"))
            skipped += 1
        else:
            result = run_account(opener, token)
            outcome = result[-1][0]
            failed += any(item[0] == "failed" for item in result)
            success += outcome == "success"
            already_complete += outcome == "already_complete"
        for step, (task, (outcome, message)) in enumerate(zip(TASKS, result), 1):
            details[task][outcome] += 1
            messages.append(f"账号 {index} · {step}. {task} · {LABELS[outcome]} · {message}")
            print(messages[-1])
    if not tokens:
        status = "configuration-error"
        print("请在 OPENASI_TOKEN 填入本人有效的会话令牌")
    elif failed:
        status = "partial-failure" if success or already_complete else "failure"
    elif dry_run:
        status = "dry-run"
        print("DRY_RUN_OK")
    else:
        status = "success"
    totals = {key: sum(counts[key] for counts in details.values()) for key in OUTCOMES}
    account_summary = f"账号汇总 {len(tokens)} 个，成功 {success}，已完成 {already_complete}，跳过 {skipped}，失败 {failed}"
    if tokens and not dry_run:
        notify("\n".join([account_summary, *messages]))
    end = datetime.now().astimezone()
    print(account_summary)
    print(f"结束 {end:%Y-%m-%d %H:%M:%S %z} | 状态 {status}")
    print("TASK_SUMMARY=" + json.dumps({
        "task": TITLE, "catalogId": CATALOG_ID, "mode": mode, "status": status,
        "accounts": len(tokens), "success": success, "alreadyComplete": already_complete,
        "failed": failed, "failure": failed, "dryRun": skipped, "task_details": details,
        "tasks": {"success": totals["success"], "alreadyComplete": totals["already_complete"],
                  "skipped": totals["skipped"], "failure": totals["failed"]},
    }, ensure_ascii=False, separators=(",", ":")))
    return 0 if status in {"success", "dry-run"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
