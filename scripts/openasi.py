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
import time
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


class OpenASIError(Exception):
    """当前步骤失败，可以安全输出公开错误描述。"""


class OpenASIStop(OpenASIError):
    """The server requests verification or is limiting access."""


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
        if error.code in {403, 412, 418, 423, 429, 451, 503}:
            raise OpenASIStop(f"服务要求验证或限制请求（HTTP {error.code}）") from None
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
    message = error.get("message") if isinstance(error, dict) else error or payload.get("message")
    if (str(payload.get("code")) in {"403", "412", "418", "423", "429", "451", "503"}
            or isinstance(message, str) and _ql_text_re.search(
                r"验证|风控|限流|请求频繁|请求过多|captcha|verification|rate.limit|too many requests",
                message, _ql_text_re.I)):
        raise OpenASIStop("服务要求验证或限制请求")
    if error or payload.get("code") or payload.get("message"):
        raise OpenASIError("服务未确认该操作")
    data = payload.get("data")
    if not isinstance(data, dict) or not valid_token(renewed_token):
        raise OpenASIError("响应格式异常")
    return data, renewed_token


def run_account(opener, token, index, dry_run, service_stopped):
    icons = {"success": "✅", "already_complete": "☑️", "skipped": "⏭️", "failed": "❌"}
    results = []
    ready = False
    checked_in = None
    for number, name in enumerate(TASKS, 1):
        started = time.monotonic()
        print(f"🔄 账号 {index} · 阶段 {number}/{len(TASKS)} {name}", flush=True)
        try:
            if service_stopped:
                outcome, detail = "skipped", "服务已停止后续请求"
            elif not valid_token(token):
                outcome, detail = ("failed", "令牌格式无效") if number == 1 else ("skipped", "未发起请求")
            elif dry_run:
                outcome, detail = "skipped", "断网预演，未发起请求"
            elif number == 1:
                current, token = post(opener, "getCheckinStatus", token)
                checked_in = current.get("checkedInToday")
                if type(checked_in) is not bool:
                    raise OpenASIError("缺少有效签到状态")
                outcome, detail = "success", "今天已签到" if checked_in else "今天待签到"
                ready = True
            elif not ready:
                outcome, detail = "skipped", "签到状态未确认"
            elif checked_in:
                outcome, detail = "already_complete", "官网确认今天已签到"
            else:
                response, token = post(opener, "checkin", token)
                amount = response.get("amount")
                if type(amount) is int and 0 <= amount <= 10**9:
                    outcome, detail = "success", f"签到获 {amount} 积分"
                else:
                    status, _ = post(opener, "getCheckinStatus", token)
                    if status.get("checkedInToday") is not True:
                        raise OpenASIError("未获得明确签到回执，请在官网核对")
                    outcome, detail = "success", "已通过官方签到状态确认"
        except OpenASIError as error:
            service_stopped |= isinstance(error, OpenASIStop)
            outcome, detail = "failed", str(error)
        elapsed = round(time.monotonic() - started, 3)
        print(f"{icons[outcome]} 账号 {index} · 阶段 {number} · {LABELS[outcome]} · {detail} · 耗时 {elapsed:.3f} 秒",
              flush=True)
        results.append({"task": name, "status": outcome, "detail": detail, "elapsedSeconds": elapsed})
    return results, service_stopped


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
    started = time.monotonic()
    start = datetime.now().astimezone()
    dry_run = os.getenv("OPENASI_DRY_RUN", "0").strip().lower() in {"1", "true", "yes", "on"}
    tokens = list(dict.fromkeys(line.strip() for line in os.getenv("OPENASI_TOKEN", "").splitlines() if line.strip()))
    mode = "dry-run" if dry_run else "live"
    print(f"🚀 {TITLE} | 开始时间 {start:%Y-%m-%d %H:%M:%S %z} | 模式 {mode} | {len(tokens)} 个账号")
    details = {task: dict.fromkeys(OUTCOMES, 0) for task in TASKS}
    messages, accounts = [], []
    failed = success = already_complete = skipped = 0
    service_stopped = False
    opener = build_opener(NoRedirect()) if tokens and not dry_run else None
    for index, token in enumerate(tokens, 1):
        tick = time.monotonic()
        rows, service_stopped = run_account(opener, token, index, dry_run, service_stopped)
        previous, last = rows[0]["status"], rows[-1]["status"]
        outcome = "failed" if "failed" in (previous,last) else last
        success += outcome == "success"
        failed += outcome == "failed"
        already_complete += outcome == "already_complete"
        skipped += outcome == "skipped"
        for row in rows:
            details[row["task"]][row["status"]] += 1
            messages.append(f"账号 {index} · {row['task']} · {LABELS[row['status']]} · {row['detail']}")
        elapsed = round(time.monotonic() - tick, 3)
        accounts.append({"account":index,"status":outcome,"stages":rows,"elapsedSeconds":elapsed})
        print(f"📊 账号 {index} 统计 · {LABELS[outcome]} · {len(rows)} 项 · 耗时 {elapsed:.3f} 秒")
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
    _ql_run_footer, _ = random_text(dry_run=dry_run or service_stopped, timeout=3.0)
    if tokens and not dry_run:
        notify(("\n".join([account_summary, *messages]) + "\n" + _ql_run_footer))
    end = datetime.now().astimezone()
    print(account_summary)
    print("📊 任务统计 · " + " · ".join(f"{LABELS[key]} {totals[key]}" for key in OUTCOMES))
    print(f"🏁 完成时间 {end:%Y-%m-%d %H:%M:%S %z} | 总耗时 {time.monotonic() - started:.3f} 秒 | 状态 {status}")
    print("TASK_SUMMARY=" + json.dumps({
        "task": TITLE, "catalogId": CATALOG_ID, "mode": mode, "status": status,
        "accounts": len(tokens), "success": success, "alreadyComplete": already_complete,
        "failed": failed, "failure": failed, "dryRun": skipped if dry_run else 0, "task_details": details,
        "accountsSkipped": skipped, "accountResults": accounts,
        "tasks": {"success": totals["success"], "alreadyComplete": totals["already_complete"],
                  "skipped": totals["skipped"], "failure": totals["failed"]},
    }, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return 0 if status in {"success", "dry-run"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
