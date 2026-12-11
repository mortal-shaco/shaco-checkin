#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 电子发烧友论坛签到
# cron: 35 8 * * *
# qinglong-notification-tasks: 登录核验,每日签到,积分查询
#
# SPDX-License-Identifier: MIT
# Source: Martianfan/auto-sign-elecfans-web elecfans_sign.py
# Upstream commit: 8be4da9aa118556799cfa7853597c9d34b80874f
# Catalog ID: 251e424022af0e07
#
# MIT License
#
# Copyright (c) 2026 Martianfan
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the Software), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED AS IS, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""电子发烧友论坛（bbs.elecfans.com）Discuz! dsu_paulsign 每日签到。

上游功能盘点（Martianfan/auto-sign-elecfans-web elecfans_sign.py）：
- 使用已登录 Cookie 访问签到页，解析 formhash 与表单参数；
- POST 提交 dsu_paulsign 签到，识别成功 / 已签到 / 未登录 / 失败；
- 可选查询总积分；本地 config.json、sign.log、积分结果文件与 GitHub Actions 衔接。

维护覆盖：maintainedFeatureCoverage 为空，无已发布同站点脚本，新建独立维护版。
本版改为青龙环境变量多账号、标准库 HTTP、断网预演、脱敏通知与规范日志；
移除本地配置/日志/积分文件落盘，不再打印 formhash 或原始响应。
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
import contextlib
import fnmatch
import html
import importlib
import importlib.util
import inspect
import io
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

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


TITLE = "电子发烧友论坛签到"
CATALOG_ID = "251e424022af0e07"
SCRIPT_NAMES = ("candidate.py", "elecfans_sign.py")
TASKS = ("登录核验", "每日签到", "积分查询")
COOKIE_ENV = "ELECFANS_COOKIE"
DRY_RUN_ENV = "ELECFANS_DRY_RUN"
TIMEOUT = 20
MAX_RESPONSE_BYTES = 1024 * 1024

BASE = "https://bbs.elecfans.com"
SIGN_PAGE = BASE + "/plugin.php?id=dsu_paulsign:sign"
SIGN_API = BASE + "/plugin.php?id=dsu_paulsign:sign&operation=qiandao&infloat=1&inajax=1"
CREDIT_API = (
    BASE
    + "/home.php?mod=spacecp&ac=credit&showcredit=1"
    + "&inajax=1&ajaxtarget=extcreditmenu_menu"
)
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

OK_WORDS = ("签到成功", "恭喜", "获得", "积分", "奖励", "连续签到")
ALREADY_WORDS = (
    "今日已签到",
    "已经签到",
    "您今天已经",
    "今天已经签",
    "明天再来",
    "已签到",
    "签过到",
    "请勿重复",
)
LOGIN_WORDS = ("请登录", "登录后", "没有登录", "未登录", "请先登录")
FAIL_WORDS = ("非法字符", "formhash", "请求无效", "验证失败", "操作失败", "拒绝")

TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ICONS = {
    "success": "✅",
    "already_complete": "☑️",
    "skipped": "⏭️",
    "failed": "❌",
}
STATUS_LABELS = {
    "success": "成功",
    "already_complete": "已完成",
    "skipped": "跳过",
    "failed": "失败",
}


class TaskError(Exception):
    """可安全展示的业务错误。"""


@dataclass
class Outcome:
    status: str
    detail: str


@dataclass
class Account:
    cookie: str
    qdxq: str = "kx"
    todaysay: str = ""


@dataclass
class AccountResult:
    outcomes: Dict[str, Outcome] = field(default_factory=dict)
    display_name: str = ""
    credit: str = ""
    config_error: bool = False


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def stamp() -> str:
    return datetime.now().strftime("%H:%M:%S")


def log(message: str) -> None:
    print(f"[{stamp()}] {message}", flush=True)


def env_flag(name: str, default: str = "0") -> Tuple[bool, bool]:
    raw = os.getenv(name, default)
    value = (raw or "").strip().lower()
    if value in TRUE_VALUES:
        return True, False
    if value in FALSE_VALUES or value == "":
        return False, False
    return True, True


def empty_counts() -> Dict[str, int]:
    return {key: 0 for key in STATUS_LABELS}


def tally(statuses: List[str]) -> Dict[str, int]:
    counts = empty_counts()
    for status in statuses:
        counts[status] = counts.get(status, 0) + 1
    return counts


def statistics_text(counts: Dict[str, int]) -> str:
    parts = []
    for key, label in STATUS_LABELS.items():
        parts.append(f"{ICONS[key]} {label}：{counts.get(key, 0)}")
    return " · ".join(parts)


def stage(index: int, total: int, name: str, outcome: Outcome, started: float) -> None:
    elapsed = time.monotonic() - started
    print(
        f"[{stamp()}] [{index}/{total}] {ICONS[outcome.status]} {name} · "
        f"{outcome.detail} · {elapsed:.2f} 秒",
        flush=True,
    )


def validate_cookie(raw: str) -> str:
    cookie = raw.strip()
    if not cookie:
        raise TaskError("Cookie 为空")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cookie):
        raise TaskError("Cookie 含有非法控制字符")
    try:
        cookie.encode("latin-1")
    except UnicodeEncodeError as exc:
        raise TaskError("Cookie 编码无效") from exc
    if "=" not in cookie:
        raise TaskError("Cookie 缺少键值对")
    return cookie


def load_accounts() -> List[Account]:
    raw = os.getenv(COOKIE_ENV, "")
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    if not lines:
        raise TaskError(
            f"请配置 {COOKIE_ENV}，每个非空行一个已登录账号的完整 Cookie"
        )
    default_qdxq = (os.getenv("ELECFANS_QDXQ") or "kx").strip() or "kx"
    default_say = (os.getenv("ELECFANS_TODAYSAY") or "").strip()
    accounts: List[Account] = []
    for line in lines:
        accounts.append(
            Account(cookie=validate_cookie(line), qdxq=default_qdxq, todaysay=default_say)
        )
    return accounts


def http_request(url: str, cookie: str, data: Optional[Dict[str, str]] = None) -> str:
    headers = {
        "User-Agent": UA,
        "Cookie": cookie,
        "Referer": SIGN_PAGE,
        "Accept": "text/html,application/xhtml+xml,application/xml,*/*",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }
    body = None
    method = "GET"
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
        headers["X-Requested-With"] = "XMLHttpRequest"
        body = urllib.parse.urlencode(data).encode("utf-8")
        method = "POST"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=ctx) as resp:
            raw = resp.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as error:
        code = error.code
        if error.fp is not None:
            error.close()
        raise TaskError(f"HTTP {code}") from error
    except TimeoutError as exc:
        raise TaskError("请求超时") from exc
    except OSError as exc:
        raise TaskError("网络请求失败") from exc
    if len(raw) > MAX_RESPONSE_BYTES:
        raise TaskError("响应过大")
    return raw.decode("utf-8", errors="replace")


def strip_tags(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()


def is_logged_in(page: str) -> bool:
    match = re.search(r"discuz_uid\s*=\s*['\"](\d+)['\"]", page)
    if match:
        return match.group(1) != "0"
    return not any(word in page for word in LOGIN_WORDS)


def looks_signed(page: str) -> Optional[str]:
    for word in ALREADY_WORDS:
        if word in page:
            return word
    return None


def extract_identity(page: str) -> str:
    uid_match = re.search(r"discuz_uid\s*=\s*['\"]([1-9]\d*)['\"]", page)
    uid = uid_match.group(1) if uid_match else ""
    name = ""
    patterns = [
        r'class=["\']vwmy["\'][^>]*>\s*<a[^>]*>([^<]{1,32})</a>',
        r'title=["\']访问我的空间["\'][^>]*>([^<]{1,32})</a>',
        r'<strong[^>]*class=["\'][^"\']*vwmy[^"\']*["\'][^>]*>\s*<a[^>]*>([^<]{1,32})</a>',
    ]
    for pattern in patterns:
        match = re.search(pattern, page, re.I)
        if match:
            candidate = strip_tags(html.unescape(match.group(1)))
            if candidate and candidate.lower() not in {"guest", "游客"}:
                name = candidate
                break
    if name and uid:
        return f"{name}（UID {uid}）"
    if name:
        return name
    if uid:
        return f"UID {uid}"
    return ""


def extract_formhash(page: str) -> Optional[str]:
    patterns = [
        r'name=["\']formhash["\'][^>]*value=["\']([0-9a-zA-Z]{6,})["\']',
        r'value=["\']([0-9a-zA-Z]{6,})["\'][^>]*name=["\']formhash["\']',
        r'formhash\s*[=:]\s*["\']?([0-9a-fA-F]{6,})',
        r"formhash=([0-9a-zA-Z]{6,})",
    ]
    for pattern in patterns:
        match = re.search(pattern, page, re.I)
        if match:
            return match.group(1)
    return None


def extract_sign_params(page: str, formhash: str, account: Account) -> Dict[str, str]:
    params: Dict[str, str] = {"formhash": formhash}
    form_block = None
    for match in re.finditer(r"<form\b[^>]*>.*?</form>", page, re.S | re.I):
        if "formhash" in match.group(0):
            form_block = match.group(0)
            break
    if form_block:
        for input_match in re.finditer(r"<input\b[^>]*>", form_block, re.I):
            tag = input_match.group(0)
            name_match = re.search(r'name=["\']([^"\']+)["\']', tag)
            if not name_match:
                continue
            name = name_match.group(1)
            type_match = re.search(r'type=["\']([^"\']+)["\']', tag)
            typ = (type_match.group(1) if type_match else "").lower()
            value_match = re.search(r'value=["\']([^"\']*)["\']', tag)
            value = html.unescape(value_match.group(1)) if value_match else ""
            if typ in ("radio", "checkbox") and "checked" not in tag.lower():
                continue
            if typ == "submit":
                params.setdefault(name, value or "1")
                continue
            if name not in params:
                params[name] = value
        for text_match in re.finditer(
            r"<textarea\b[^>]*name=[\"']([^\"']+)[\"'][^>]*>(.*?)</textarea>",
            form_block,
            re.S | re.I,
        ):
            params.setdefault(text_match.group(1), "")
    params.setdefault("submit", "1")
    params.setdefault("targerurl", "")
    params.setdefault("todaysay", account.todaysay)
    params.setdefault("qdxq", account.qdxq)
    if account.todaysay:
        params["todaysay"] = account.todaysay
    if account.qdxq:
        params["qdxq"] = account.qdxq
    return params


def parse_result(body: str) -> Tuple[str, str]:
    text = strip_tags(body)
    cdata = re.search(r"<!\[CDATA\[(.*?)\]\]>", body, re.S)
    if cdata:
        text = strip_tags(cdata.group(1)) or text
    safe = text[:120]
    if any(word in text for word in ALREADY_WORDS):
        return "already", safe
    if any(word in text for word in LOGIN_WORDS):
        return "need_login", safe
    if any(word in text for word in FAIL_WORDS):
        return "fail", safe
    if any(word in text for word in OK_WORDS):
        return "ok", safe
    return "unknown", safe


def extract_total_credit(cookie: str) -> Optional[str]:
    body = http_request(CREDIT_API, cookie)
    text = strip_tags(body)
    for pattern in [
        r"(?:总积分|当前积分|我的积分|积分)\s*[:：]?\s*([0-9][0-9,]*)",
        r"([0-9][0-9,]*)\s*(?:分|点)\s*(?:积分)",
    ]:
        match = re.search(pattern, text)
        if match:
            return match.group(1).replace(",", "")
    for pattern in [
        r"(?:extcredit|credit)[_\"'\s]*3[^0-9]{0,30}([0-9][0-9,]*)",
        r"(?:extcredits3|credit3)[\"']?\s*[:=]\s*[\"']?([0-9][0-9,]*)",
    ]:
        match = re.search(pattern, body, re.I)
        if match:
            return match.group(1).replace(",", "")
    try:
        parsed = json.loads(text)
        for key in ("credit", "total", "credit3", "extcredits"):
            if key in parsed:
                value = parsed[key]
                if isinstance(value, dict):
                    value = value.get("3") or value.get(3)
                if str(value).isdigit():
                    return str(value)
    except (ValueError, TypeError):
        pass
    return None


def run_account(account: Account, dry_run: bool) -> AccountResult:
    result = AccountResult()
    if dry_run:
        for index, name in enumerate(TASKS, 1):
            started = time.monotonic()
            outcome = Outcome("skipped", "断网预演，未发起业务请求")
            stage(index, len(TASKS), name, outcome, started)
            result.outcomes[name] = outcome
        return result

    started = time.monotonic()
    try:
        page = http_request(SIGN_PAGE, account.cookie)
        if not is_logged_in(page):
            login = Outcome("failed", "Cookie 失效或未登录")
        else:
            identity = extract_identity(page)
            if identity:
                result.display_name = identity
                login = Outcome("success", f"已登录 · {identity}")
            else:
                login = Outcome("success", "已登录")
    except TaskError as exc:
        login = Outcome("failed", str(exc))
        page = ""
    stage(1, len(TASKS), TASKS[0], login, started)
    result.outcomes[TASKS[0]] = login

    started = time.monotonic()
    sign_body = ""
    if login.status != "success":
        sign = Outcome("failed", "登录未成功，未提交签到")
    else:
        already = looks_signed(page)
        if already:
            sign = Outcome("already_complete", f"今日已签到（{already}）")
        else:
            formhash = extract_formhash(page)
            if not formhash:
                sign = Outcome("failed", "未能提取签到表单校验字段，页面可能已改版")
            else:
                params = extract_sign_params(page, formhash, account)
                try:
                    sign_body = http_request(SIGN_API, account.cookie, params)
                    status, message = parse_result(sign_body)
                    if status == "ok":
                        sign = Outcome("success", f"签到成功 · {message}")
                    elif status == "already":
                        sign = Outcome("already_complete", f"今日已签到 · {message}")
                    elif status == "need_login":
                        sign = Outcome("failed", "提交后要求登录，Cookie 可能失效")
                    elif status == "fail":
                        sign = Outcome("failed", f"签到被拒绝 · {message}")
                    else:
                        sign = Outcome("failed", "签到结果未确认")
                except TaskError as exc:
                    sign = Outcome("failed", str(exc))
    stage(2, len(TASKS), TASKS[1], sign, started)
    result.outcomes[TASKS[1]] = sign

    started = time.monotonic()
    if login.status != "success":
        credit = Outcome("skipped", "登录未成功，跳过积分查询")
    elif sign.status not in {"success", "already_complete"}:
        credit = Outcome("skipped", "签到未确认，跳过积分查询")
    else:
        try:
            value = extract_total_credit(account.cookie)
            if value is None:
                credit = Outcome("skipped", "未获取到积分")
            else:
                result.credit = value
                credit = Outcome("success", f"当前积分 {value}")
        except TaskError as exc:
            credit = Outcome("skipped", f"积分查询跳过 · {exc}")
    stage(3, len(TASKS), TASKS[2], credit, started)
    result.outcomes[TASKS[2]] = credit
    return result


def notify_targets() -> List[str]:
    path = Path(__file__).resolve()
    names = {CATALOG_ID, path.name, *SCRIPT_NAMES}
    for parent in path.parents:
        if parent.name == "scripts":
            relative = path.relative_to(parent).as_posix()
            names.update({relative, f"scripts/{relative}"})
            break
    return list(names)


def notify_allowed() -> bool:
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in FALSE_VALUES:
        return False
    if switch != "auto" and switch not in TRUE_VALUES:
        return False
    selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is None:
        return switch in TRUE_VALUES
    if not selectors.strip():
        return False
    names = notify_targets()
    for selector in re.split(r"[,;\s]+", selectors):
        if not selector:
            continue
        if selector == "*" or any(fnmatch.fnmatchcase(name, selector) for name in names):
            return True
    return False


def panel_notify():
    panel = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    if panel is None:
        for module_name in ("QLAPI", "qlapi"):
            try:
                module = importlib.import_module(module_name)
            except (Exception, SystemExit):
                continue
            panel = getattr(module, "QLAPI", module)
            if callable(getattr(panel, "systemNotify", None)):
                break
    return getattr(panel, "systemNotify", None) if panel is not None else None


def fallback_notify():
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
        if callable(sender):
            return sender
    except (Exception, SystemExit):
        pass
    locations = [Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")]
    configured = os.getenv("QINGLONG_NOTIFY_DIR")
    if configured:
        locations.insert(0, Path(configured) / "notify.py")
    for path in locations:
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("_qinglong_notify", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                return sender
        except (Exception, SystemExit):
            continue
    return None


def send_notification(title: str, body: str) -> str:
    sender = panel_notify()
    if not callable(sender):
        sender = fallback_notify()
    if not callable(sender):
        return "通知接口不可用"
    result = sender(title, body)
    if inspect.isawaitable(result):
        result = asyncio.run(asyncio.wait_for(result, TIMEOUT))
    if result is False or (
        isinstance(result, dict)
        and (
            result.get("success") is False
            or result.get("code") not in {None, 0, 200, "0", "200"}
        )
    ):
        return "通知发送失败"
    return "已调用通知接口"


def notification_status(body: str, dry_run: bool) -> str:
    if dry_run:
        return "断网预演，未发送"
    if not notify_allowed():
        return "未启用或未列入通知名单"
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return send_notification(TITLE, body)
    except (Exception, SystemExit):
        return "通知发送失败"


def account_status(result: AccountResult) -> str:
    statuses = [result.outcomes[name].status for name in TASKS]
    critical = [result.outcomes[TASKS[0]].status, result.outcomes[TASKS[1]].status]
    if "failed" in critical:
        return "failed"
    if all(status == "skipped" for status in statuses):
        return "skipped"
    if critical[1] == "already_complete":
        return "already_complete"
    if critical[1] == "success":
        return "success"
    if all(status in {"success", "already_complete", "skipped"} for status in statuses):
        return "success"
    return "failed"


def main() -> int:
    started = time.monotonic()
    print(f"==== {TITLE} 开始 ====", flush=True)
    print(f"开始时间：{now_text()}", flush=True)
    dry_run, invalid_dry = env_flag(DRY_RUN_ENV, "0")
    print(f"运行模式：{'断网预演' if dry_run else '正式运行'}", flush=True)

    config_error = ""
    accounts: List[Account] = []
    try:
        if invalid_dry:
            raise TaskError(f"{DRY_RUN_ENV} 开关值无效")
        accounts = load_accounts()
    except TaskError as exc:
        config_error = str(exc)
        log(f"{ICONS['failed']} {config_error}")

    print(f"账号数量：{len(accounts)}", flush=True)
    results: List[AccountResult] = []

    if not accounts:
        log(f"{ICONS['failed']} 无账号可执行")
        task_details = {name: empty_counts() for name in TASKS}
        for name in TASKS:
            task_details[name]["failed"] = 1 if config_error else 0
    else:
        total = len(accounts)
        for index, account in enumerate(accounts, 1):
            account_started = time.monotonic()
            print(f"==== 账号 {index}/{total} 开始 ====", flush=True)
            try:
                result = run_account(account, dry_run)
            except TaskError as exc:
                result = AccountResult(config_error=True)
                for task_index, name in enumerate(TASKS, 1):
                    outcome = Outcome("failed", str(exc))
                    stage(task_index, len(TASKS), name, outcome, account_started)
                    result.outcomes[name] = outcome
            counts = tally([result.outcomes[name].status for name in TASKS])
            identity = result.display_name or f"账号{index}"
            credit_note = f" · 积分 {result.credit}" if result.credit else ""
            print(
                f"账号 {index}（{identity}）统计 · 总任务：{len(TASKS)} · "
                f"{statistics_text(counts)}{credit_note}"
                f" · 耗时 {time.monotonic() - account_started:.2f} 秒",
                flush=True,
            )
            print(f"==== 账号 {index}/{total} 完成 ====", flush=True)
            results.append(result)
            if index % 10 == 0 or index == total:
                print(
                    f"[{stamp()}] 账号进度：{index}/{total}（{index / total:.0%}）",
                    flush=True,
                )
        task_details = {
            name: tally([result.outcomes[name].status for result in results])
            for name in TASKS
        }

    task_total = sum(sum(counts.values()) for counts in task_details.values())
    account_counts = tally([account_status(result) for result in results])
    account_total = len(accounts)
    failed_accounts = account_counts["failed"]
    if config_error or account_total == 0:
        final_status = "配置错误"
        summary_status = "configuration-error"
    elif failed_accounts:
        final_status = "部分失败" if failed_accounts < account_total else "失败"
        summary_status = "partial-failure" if failed_accounts < account_total else "failure"
    elif dry_run:
        final_status = "断网预演"
        summary_status = "dry-run"
    else:
        final_status = "成功"
        summary_status = "success"

    body_lines = [
        f"账号统计 · 总数：{account_total} · {statistics_text(account_counts)}",
        f"任务统计 · 总数：{task_total}",
    ]
    for name in TASKS:
        counts = task_details[name]
        body_lines.append(f"{name} · {statistics_text(counts)}")
        for index, result in enumerate(results, 1):
            outcome = result.outcomes[name]
            if outcome.status == "skipped" and dry_run:
                continue
            identity = result.display_name or f"账号{index}"
            body_lines.append(
                f"账号 {index}（{identity}） {STATUS_LABELS[outcome.status]}，{outcome.detail}"
            )
    credit_parts = [
        f"账号{index}:{result.credit}"
        for index, result in enumerate(results, 1)
        if result.credit
    ]
    if credit_parts:
        body_lines.append("积分汇总 · " + "，".join(credit_parts))
    if config_error:
        body_lines.append(f"配置错误：{config_error}")
    body_lines.append(f"最终状态：{final_status}")
    footer, _ = random_text(dry_run=dry_run)
    notify_body = "\n".join(body_lines + [footer])
    notice = notification_status(notify_body, dry_run=dry_run)

    print("📊 === 汇总统计 ===", flush=True)
    print(f"任务统计 · 总数：{task_total}", flush=True)
    for name in TASKS:
        print(f"  {name} · {statistics_text(task_details[name])}", flush=True)
    print(f"账号统计 · 总数：{account_total}", flush=True)
    print(f"  {statistics_text(account_counts)}", flush=True)
    print(f"总耗时：{time.monotonic() - started:.2f} 秒", flush=True)
    print(f"完成时间：{now_text()}", flush=True)
    print(f"最终状态：{final_status}", flush=True)
    print(f"通知状态：{notice}", flush=True)

    summary = {
        "status": summary_status,
        "dry_run": dry_run,
        "accounts": {
            "total": account_total,
            "success": account_counts["success"],
            "already_complete": account_counts["already_complete"],
            "skipped": account_counts["skipped"],
            "failed": account_counts["failed"],
        },
        "task_details": task_details,
        "notification": notice,
    }
    if config_error:
        summary["configuration_error"] = config_error
    print(
        "TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )
    print(footer, flush=True)

    if summary_status in {"success", "dry-run"}:
        return 0
    return 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
