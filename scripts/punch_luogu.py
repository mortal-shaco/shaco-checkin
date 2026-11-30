#!/usr/bin/env python3
# name: 洛谷签到
# cron: 32 11 * * *
# qinglong-notification-tasks: 洛谷签到
# SPDX-License-Identifier: MIT
# 上游: ZBRprogrammer/Luogu-Punch, https://github.com/ZBRprogrammer/Luogu-Punch
# 源提交: feea9b61d86196844ca22a3b93efb31e33b1b0f9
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

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import fnmatch
import importlib
import importlib.util
import json
import os
import re
import time
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


TASK = "洛谷签到"
CATALOG_ID = "2e26e44a3ee2644c"
URL = "https://www.luogu.com.cn/index/ajax_punch"
TIMEOUT = 15
MAX_RESPONSE = 64 * 1024
COOKIE_FIELDS = ("__client_id", "_uid", "_C3VK")
LEGACY_VARS = ("LUOGU_CLIENT_ID", "LUOGU_UID", "LUOGU_C3VK")
COOKIE_VALUE = re.compile(r"[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]+")
ENABLED = {"1", "true", "yes", "on"}
OUTCOMES = ("success", "already_complete", "skipped", "failed")
OUTCOME_LABELS = dict(zip(OUTCOMES, ("成功", "已完成", "跳过", "失败")))
ICONS = dict(zip(OUTCOMES, ("✅", "☑️", "⏭️", "❌")))
ALREADY_DONE = {
    "今天已经打过卡了", "您今天已经打过卡了", "你今天已经打过卡了",
    "今日已打卡", "今天已打卡", "已经打卡", "已打卡", "您已经打过卡了", "你已经打过卡了",
    "今天已经签到过了", "您今天已经签到过了", "你今天已经签到过了",
    "今日已签到", "今天已签到", "已经签到", "已签到",
}
PUNCHED = {"打卡成功", "签到成功", "今日打卡成功", "今日签到成功", "您已成功打卡", "你已成功打卡"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def log(message):
    print(f"[{time.strftime('%H:%M:%S')}] {message}")


def account_settings():
    lines = [line.strip() for line in os.getenv("LUOGU_COOKIE", "").split("\n") if line.strip()]
    if lines:
        return [parse_cookie(line) for line in lines]

    values = [os.getenv(name, "").strip() for name in LEGACY_VARS]
    return [checked_cookie(dict(zip(COOKIE_FIELDS, values)))] if any(values) else []


def parse_cookie(line):
    fields = {}
    for item in line.split(";"):
        name, separator, value = item.strip().partition("=")
        name = name.strip()
        if name not in COOKIE_FIELDS:
            continue
        if not separator or name in fields:
            return None
        fields[name] = value.strip()
    return checked_cookie(fields)


def checked_cookie(fields):
    if all(COOKIE_VALUE.fullmatch(fields.get(name, "")) for name in COOKIE_FIELDS):
        return fields
    return None


def public_identity(payload, data, credentials):
    for container in (data, payload):
        for user in (container.get("user"), container.get("currentUser"), container):
            if not isinstance(user, dict):
                continue
            for key in ("nickname", "username", "displayName", "uid"):
                value = user.get(key)
                if key == "uid" and type(value) is int:
                    value = str(value)
                if not isinstance(value, str) or not value.strip() or not value.isprintable():
                    continue
                if re.search(r"(?<!\d)(?:\+?86[ -]?)?1[3-9](?:[ -]?\d){9}(?!\d)", value):
                    continue
                if any(credentials[name] in value for name in ("__client_id", "_C3VK")):
                    continue
                if re.search(r"(?:cookie|token|session|__client_id|_c3vk|_uid|device[_-]?id)\s*[:=]", value, re.I):
                    continue
                if len(value) <= 100:
                    return value
    return ""


def classify_response(payload, http_status, credentials):
    if http_status not in (200, 400, 409) or not isinstance(payload, dict):
        return "failed", "签到响应结构无法识别", ""

    data = payload.get("data")
    data = data if isinstance(data, dict) else {}
    messages = set()
    for part in (data, payload):
        for key in ("message", "msg", "errorMessage", "result"):
            value = part.get(key)
            if isinstance(value, str):
                messages.add(value.strip().rstrip("。！!."))
    codes = [payload[key] for key in ("code", "status") if key in payload]
    if any(type(code) is int and code in (401, 403) for code in codes):
        return "failed", "洛谷拒绝认证，请更新登录凭据", ""

    identity = public_identity(payload, data, credentials)
    already_done = bool(messages & ALREADY_DONE)
    punched = bool(messages & PUNCHED)
    if already_done and not punched and all(type(code) is int and code in (200, 400, 409) for code in codes):
        return "already_complete", "今日已签到", identity

    code_ok = all(type(code) is int and code == 200 for code in codes)
    explicitly_denied = any(
        part.get("success") is False or part.get("result") is False
        or part.get("error") or part.get("errorMessage") or part.get("errorType")
        for part in (payload, data)
    )
    if http_status == 200 and code_ok and not explicitly_denied and punched and not already_done:
        return "success", "签到成功", identity
    return "failed", "洛谷未返回可确认的签到结果", identity


def unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("duplicate key")
        fields[key] = value
    return fields


def punch(credentials):
    cookie = "".join(f"{name}={credentials[name]};" for name in COOKIE_FIELDS)
    request = Request(URL, method="GET", headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv: 73.0) Gecko/20100101 Firefox/73.0",
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh;q=0.8,zh-TW;q=0.7,zh-HK;q=0.5,en-US;q=0.3,en;q=0.2",
        "Referer": "https://www.luogu.com.cn/",
        "Cache-Control": "no-cache",
        "Cookie": cookie,
    })
    try:
        try:
            response = build_opener(NoRedirect()).open(request, timeout=TIMEOUT)
        except HTTPError as error:
            if error.code not in (400, 409):
                error.close()
                if error.code in (401, 403):
                    return "failed", "洛谷拒绝认证，请检查登录凭据", ""
                return "failed", f"签到请求返回 HTTP {error.code}", ""
            response = error

        with response:
            http_status = response.getcode()
            raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            return "failed", "签到响应超过大小上限", ""
        payload = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_fields)
    except (UnicodeError, ValueError, RecursionError):
        return "failed", "签到响应不是可解析的 JSON", ""
    except TimeoutError:
        return "failed", "签到请求超时", ""
    except URLError as error:
        detail = "签到请求超时" if isinstance(error.reason, TimeoutError) else "签到连接失败"
        return "failed", detail, ""
    except (OSError, HTTPException):
        return "failed", "签到连接中断或响应读取失败", ""
    return classify_response(payload, http_status, credentials)


def statistics(counts):
    return "，".join(f"{OUTCOME_LABELS[key]} {counts[key]}" for key in OUTCOMES)


def run_account(index, credentials, dry_run):
    start = time.monotonic()
    log(f"账号 {index} ──")
    log("01/02 校验凭据")
    validation = "✅ 凭据格式有效" if credentials else "❌ 缺少所需凭据或格式无效"
    log(f"{validation}，耗时 {time.monotonic() - start:.2f} 秒")

    stage_start = time.monotonic()
    log(f"02/02 {TASK}")
    if not credentials:
        status, detail, identity = "failed", "凭据校验失败，未执行签到", ""
    elif dry_run:
        status, detail, identity = "skipped", "离线预演通过，跳过实际签到", ""
    else:
        status, detail, identity = punch(credentials)
    log(f"{ICONS[status]} {detail}，耗时 {time.monotonic() - stage_start:.2f} 秒")
    if identity:
        log(f"洛谷账号 {identity}")
    counts = {key: int(key == status) for key in OUTCOMES}
    log(f"账号 {index} 统计，总任务 1，{statistics(counts)}，耗时 {time.monotonic() - start:.2f} 秒")
    return {"index": index, "status": status, "detail": detail}


def notification_enabled():
    mode = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode != "auto" and mode not in ENABLED:
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS", "")

    script = Path(__file__).resolve()
    paths = {script.name, "punch_luogu.py", CATALOG_ID}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts"), Path.cwd()):
        if root in script.parents:
            paths.add(script.relative_to(root).as_posix())
    return any(
        selector in paths or fnmatch.fnmatchcase(script.name, selector)
        for selector in re.split(r"[,;\s]+", selection.strip()) if selector
    )


def imported_sender(module_name, attribute):
    try:
        module = importlib.import_module(module_name)
        sender = getattr(module, attribute, None)
        if not callable(sender) and module_name == "QLAPI":
            sender = getattr(getattr(module, module_name, None), attribute, None)
        return sender if callable(sender) else None
    except Exception:
        return None


def fallback_sender():
    sender = imported_sender("notify", "send")
    if sender:
        return sender
    paths = [Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")]
    directory = os.getenv("QINGLONG_NOTIFY_DIR")
    if directory:
        paths.insert(0, Path(directory) / "notify.py")
    for path in paths:
        try:
            if not path.is_file():
                continue
            spec = importlib.util.spec_from_file_location("_luogu_panel_notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            if callable(getattr(module, "send", None)):
                return module.send
        except Exception:
            continue
    return None


def notify_once(body, dry_run):
    if dry_run:
        return "未启用"
    try:
        if not notification_enabled():
            return "未启用"
        with open(os.devnull, "w") as quiet, redirect_stdout(quiet), redirect_stderr(quiet):
            sender = imported_sender("QLAPI", "systemNotify")
            if sender:
                result = sender({"title": TASK, "content": body})
            else:
                sender = fallback_sender()
                if not sender:
                    return "渠道不可用"
                result = sender(TASK, body)
        if result is False or (isinstance(result, dict) and result.get("success") is False):
            return "发送失败"
        return "已提交"
    except (Exception, SystemExit):
        return "发送失败"


def main():
    start = time.monotonic()
    dry_run = os.getenv("LUOGU_DRY_RUN", "").strip().lower() in ENABLED
    print(f"========== {TASK} ==========")
    log(f"开始时间 {datetime.now().astimezone().isoformat(timespec='seconds')}")
    log("运行模式 " + ("离线预演" if dry_run else "正式签到"))
    accounts = account_settings()
    log(f"账号数量 {len(accounts)}")
    if not accounts:
        log("01/02 校验凭据")
        log("❌ 未配置 LUOGU_COOKIE 或原版三项凭据，耗时 0.00 秒")

    results = [run_account(index, credentials, dry_run) for index, credentials in enumerate(accounts, 1)]
    counts = {key: sum(result["status"] == key for result in results) for key in OUTCOMES}
    if not any(accounts):
        status, final_status = "configuration-error", "配置错误"
    elif counts["failed"]:
        if counts["failed"] < len(accounts):
            status, final_status = "partial-failure", "部分失败"
        else:
            status, final_status = "failure", "失败"
    elif dry_run:
        status, final_status = "dry-run", "离线预演完成"
    else:
        status, final_status = "success", "完成"
    exit_code = int(status not in {"success", "dry-run"})

    account_line = f"账号总计 {len(accounts)}，{statistics(counts)}"
    task_line = f"{TASK}，{statistics(counts)}"
    reasons = [f"账号 {result['index']}，{result['detail']}" for result in results]
    if not accounts:
        reasons.append("未配置签到凭据")
    body = "\n".join([account_line, task_line, *reasons])
    print("------------------------------")
    log(account_line)
    log(task_line)
    notification = notify_once(body, dry_run)
    log(f"通知状态 {notification}")
    log(f"完成时间 {datetime.now().astimezone().isoformat(timespec='seconds')}，总耗时 {time.monotonic() - start:.2f} 秒")
    log(f"最终状态 {final_status}")
    summary = {
        "status": status,
        "exit_code": exit_code,
        "dry_run": dry_run,
        "accounts": {"total": len(accounts), **counts},
        "task_details": {TASK: counts},
        "account_results": results,
        "notification": notification,
    }
    if not accounts:
        summary["configuration_error"] = "未配置签到凭据"
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
