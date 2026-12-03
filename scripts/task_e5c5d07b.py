#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: hao4k每日签到
# cron: 55 8 * * *
#
# 来源（合并）：
# 1) zhoushanbao1994/hao4k_auto_chech_in signin.py
#    https://github.com/zhoushanbao1994/hao4k_auto_chech_in
#    提交：009d83bf00a9439f977a537a9b6690ff030c65ea
# 2) cy920820/hao4k-signin-action signin.py（已发布维护基线）
#    https://github.com/cy920820/hao4k-signin-action
#    提交：687e628f799d53f8db8d8e6e225013e1904c0f25
#
# SPDX-License-Identifier: MIT
#
# MIT License
#
# Copyright (c) 2021 Zlzzzupup
# Copyright (c) contributors of zhoushanbao1994/hao4k_auto_chech_in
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
#
# qinglong-notification-tasks: 账号配置校验,登录,签到,签到统计,积分查询
"""在 hao4k.cn 注册论坛账号并确认可以登录，再在青龙设置 HAO4K_ACCOUNT。
每个非空行填写「用户名&密码」，仅在首个 & 处拆分。也兼容旧版单账号变量。
设置 HAO4K_DRY_RUN=1 可断网校验配置，真实运行才登录、签到和查询积分。
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
import fnmatch
import importlib
import importlib.util
import inspect
import io
import json
import os
import re
import sys
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from html import unescape
from http.cookiejar import CookieJar
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlencode, urljoin, urlsplit
from urllib.request import (
    HTTPCookieProcessor,
    HTTPRedirectHandler,
    Request,
    build_opener,
)

SCRIPT_NAME = "hao4k每日签到"
CATALOG_ID = "e5c5d07b8910c44e"
INCOMING_ID = "7a56bf211c074a00"
BASE_URL = "https://www.hao4k.cn/"
LOGIN_PAGE = BASE_URL + "member.php?mod=logging&action=login"
SIGN_PAGE = BASE_URL + "k_misign-sign.html"
SIGN_URL_TMPL = BASE_URL + (
    "plugin.php?id=k_misign:sign&operation=qiandao&formhash={formhash}&format=empty"
)
CREDIT_URL = BASE_URL + "home.php?mod=spacecp&ac=credit"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/91.0.4472.106 Safari/537.36"
)
HTTP_TIMEOUT = 20
CRED_ENV = "HAO4K_ACCOUNT"
LEGACY_USER_ENV = "HAO4K_USERNAME"
LEGACY_PASS_ENV = "HAO4K_PASSWORD"
DRY_RUN_ENV = "HAO4K_DRY_RUN"
ON_VALUES = {"1", "true", "yes", "on"}
OFF_VALUES = {"0", "false", "no", "off"}
TASKS = ("账号配置校验", "登录", "签到", "签到统计", "积分查询")
OUTCOMES = {
    "success": ("✅", "成功"),
    "already_complete": ("☑️", "已完成"),
    "skipped": ("⏭️", "跳过"),
    "failed": ("❌", "失败"),
}
STAT_KEYS = (
    "signin_ranking",
    "consecutive_days",
    "signin_level",
    "points_reward",
    "total_days",
    "today_signin",
)
CREDIT_KEYS = ("h_currency", "k_currency")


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


class TaskError(RuntimeError):
    """仅使用固定脱敏文案描述业务或请求错误。"""


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def elapsed_ms(start: float) -> int:
    return int((monotonic() - start) * 1000)


def http_timeout() -> int:
    try:
        value = int(os.getenv("HAO4K_TIMEOUT", ""))
    except ValueError:
        return HTTP_TIMEOUT
    return max(5, min(90, value))


def read_accounts() -> tuple[list[tuple[str, str, str]], str]:
    raw = os.getenv(CRED_ENV, "")
    source = CRED_ENV
    if not raw.strip():
        username = os.getenv(LEGACY_USER_ENV, "").strip()
        password = os.getenv(LEGACY_PASS_ENV, "")
        if not username or not password.strip():
            return [], ""
        return [(username, password.strip(), "")], f"{LEGACY_USER_ENV}+{LEGACY_PASS_ENV}"

    accounts = []
    for line_number, line in enumerate(raw.splitlines(), 1):
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        username, separator, password = text.partition("&")
        if not separator:
            accounts.append(("", "", f"第 {line_number} 行缺少用户名与密码之间的 &"))
        elif not username.strip() or not password.strip():
            accounts.append(("", "", f"第 {line_number} 行的用户名或密码为空"))
        else:
            accounts.append((username.strip(), password.strip(), ""))
    return accounts, source


def should_notify() -> bool:
    mode = os.getenv("QINGLONG_NOTIFY", "").strip().lower()
    if mode in OFF_VALUES:
        return False
    if mode in ON_VALUES:
        return True
    names = {
        "candidate.py",
        os.path.basename(__file__).lower(),
        "hao4k_signin.py",
        "task_e5c5d07b.py",
        "task_7a56bf21.py",
    }
    identities = names | {f"scripts/{name}" for name in names}
    identities.update({CATALOG_ID, INCOMING_ID, "hao4k_signin", SCRIPT_NAME})
    selectors = re.split(r"[,;\s]+", os.getenv("QINGLONG_NOTIFY_SCRIPTS", "").lower())
    return any(
        fnmatch.fnmatchcase(identity, selector)
        for selector in selectors if selector
        for identity in identities
    )


def load_system_notify():
    api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    if api is None:
        try:
            api = importlib.import_module("QLAPI")
        except (Exception, SystemExit):
            return None
    sender = getattr(api, "systemNotify", None)
    return sender if callable(sender) else None


def load_notify_send():
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
        if callable(sender):
            return sender
    except (Exception, SystemExit):
        pass
    for directory in (
        os.getenv("QINGLONG_NOTIFY_DIR", "").strip(),
        "/ql/data/scripts",
        "/ql/scripts",
    ):
        if not directory:
            continue
        path = os.path.join(directory, "notify.py")
        if not os.path.isfile(path):
            continue
        try:
            spec = importlib.util.spec_from_file_location("ql_notify", path)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                sender = getattr(module, "send", None)
                if callable(sender):
                    return sender
        except (Exception, SystemExit):
            continue
    return None


def call_system_notify(sender, title: str, body: str):
    payload = {"title": title, "content": body}
    try:
        signature = inspect.signature(sender)
    except (TypeError, ValueError):
        return sender(payload)
    for args, kwargs in (((payload,), {}), ((title, body), {}), ((), payload)):
        try:
            signature.bind(*args, **kwargs)
        except TypeError:
            continue
        return sender(*args, **kwargs)
    raise TaskError("青龙通知接口参数不兼容")


async def await_notification(result):
    return await result


def send_notification(body: str, dry: bool) -> str:
    if dry:
        log("⏭️ 通知已跳过（断网预演）")
        return "skipped"
    if not should_notify():
        log("⏭️ 通知已跳过（全局开关或脚本选择未启用）")
        return "skipped"
    try:
        sender = None
        # 面板组件可能自行打印环境信息或外部响应，业务日志只保留脱敏状态。
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            system_sender = load_system_notify()
            if system_sender is not None:
                result = call_system_notify(system_sender, SCRIPT_NAME, body)
            else:
                sender = load_notify_send()
                result = sender(SCRIPT_NAME, body) if sender is not None else None
            if inspect.isawaitable(result):
                result = asyncio.run(await_notification(result))
        if system_sender is None and sender is None:
            log("⚠️ 通知组件不可用")
            return "unavailable"
        if result is False or (isinstance(result, dict) and result.get("success") is False):
            log("⚠️ 通知组件报告发送失败")
            return "failed"
        log("✅ 通知已发送")
        return "sent"
    except (Exception, SystemExit):
        log("⚠️ 通知发送失败")
        return "failed"


def is_forum_url(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme == "https" and parts.netloc.lower() in {
        "www.hao4k.cn", "www.hao4k.cn:443",
    }


class ForumRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not is_forum_url(newurl):
            raise TaskError("论坛返回了非本站 HTTPS 跳转")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def extract_login_action(html: str) -> str:
    for match in re.finditer(r"""\baction\s*=\s*(["'])(.*?)\1""", html, re.I):
        action = urlsplit(urljoin(BASE_URL, unescape(match.group(2))))
        parameters = parse_qs(action.query)
        if "loginhash" not in parameters:
            continue
        if not is_forum_url(action.geturl()):
            raise TaskError("登录表单目标不是本站 HTTPS 地址")
        if "inajax" not in parameters:
            action = action._replace(query=f"{action.query}&inajax=1")
        return action.geturl()
    raise TaskError("未能从登录页解析登录表单")


def extract_formhash(html: str) -> str:
    for pattern in (
        r'name="formhash"\s+value="([^"]+)"',
        r"formhash=([0-9a-fA-F]+)",
        r"""formhash=([^"'&>\s]+)""",
    ):
        match = re.search(pattern, html)
        if match:
            return match.group(1)
    raise TaskError("未能解析论坛表单校验值")


def safe_forum_text(value: str, private_values: set[str]) -> str:
    text = unescape(value).strip()
    if not text or re.search(r"<[^>]*>", value):
        return ""
    if re.search(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", text):
        return ""
    if re.search(r"(?<!\d)(?:\+?86[ -]?)?1[3-9](?:[ -]?\d){9}(?!\d)", text):
        return ""
    if re.search(
        r"\b(?:cookie|token|session(?:id)?|device[_-]?id|password|formhash|loginhash)"
        r"\s*[:=：]",
        text,
        re.I,
    ):
        return ""
    if any(
        text == private or (len(private) >= 4 and private in text)
        for private in private_values if private
    ):
        return ""
    return text


def extract_display_name(html: str, private_values: set[str]) -> str:
    for pattern in (
        r"欢迎您回来[，,]\s*(.+?)[，,]",
        r'title="访问我的空间">([^<]+)</a>',
        r'id="um"[^>]*>[\s\S]*?<strong>([^<]+)</strong>',
    ):
        match = re.search(pattern, html)
        if match:
            name = safe_forum_text(match.group(1), private_values)
            if name:
                return name
    return ""


def input_value(html: str, element_id: str) -> str:
    for pattern in (
        rf'id="{element_id}"[^>]*value="([^"]*)"',
        rf'value="([^"]*)"[^>]*id="{element_id}"',
    ):
        match = re.search(pattern, html, re.I)
        if match:
            return match.group(1).strip()
    return ""


def parse_sign_stats(html: str) -> dict[str, str]:
    stats = {}
    rank = re.search(r"您的签到排名：\s*(\d+)", html)
    if rank:
        stats["signin_ranking"] = f"签到排名：{rank.group(1)}"
    today = re.search(r"(\d+)\s*<span>\s*人\s*</span>", html)
    if not today:
        today = re.search(r"今日签到[^\d]*(\d+)\s*人", html)
    if today:
        stats["today_signin"] = f"今日签到人数：{today.group(1)}"
    for key, element_id, label, suffix in (
        ("consecutive_days", "lxdays", "连续天数", "天"),
        ("signin_level", "lxlevel", "签到等级", ""),
        ("points_reward", "lxreward", "积分奖励", ""),
        ("total_days", "lxtdays", "总天数", "天"),
    ):
        value = input_value(html, element_id)
        if value:
            stats[key] = f"{label}：{value}{suffix}"
    return stats


def parse_credit_summary(html: str) -> dict[str, str]:
    credits = {}
    for key, label in (("h_currency", "H币"), ("k_currency", "K币")):
        balance = re.search(rf"<em>\s*{label}\s*:\s*</em>\s*(\d+)", html, re.I)
        if not balance:
            balance = re.search(rf"{label}\s*[:：]\s*(\d+)", html)
        if balance:
            credits[key] = f"{label}: {balance.group(1)}"
    return credits


class ForumClient:
    def __init__(self, username: str, password: str, timeout: int):
        self.username = username
        self.password = password
        self.timeout = timeout
        self.cookies = CookieJar()
        self.opener = build_opener(HTTPCookieProcessor(self.cookies), ForumRedirectHandler())
        self.private_values = {password}
        self.sign_page = ""
        self.login_response = ""

    def request(self, url: str, data: dict[str, str] | None = None) -> str:
        if not is_forum_url(url):
            raise TaskError("请求目标不是本站 HTTPS 地址")
        headers = {"User-Agent": UA, "Referer": BASE_URL, "Connection": "close"}
        body = None
        if data is not None:
            body = urlencode(data).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        request = Request(url, data=body, headers=headers)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                self.private_values.update(cookie.value for cookie in self.cookies)
                charset = response.headers.get_content_charset() or "utf-8"
                return response.read().decode(charset, errors="replace")
        except HTTPError as exc:
            raise TaskError(f"论坛返回 HTTP {exc.code}") from None
        except (URLError, OSError):
            raise TaskError("论坛网络请求失败或超时") from None
        except LookupError:
            raise TaskError("论坛响应字符编码无效") from None

    def login(self) -> None:
        page = self.request(LOGIN_PAGE)
        action = extract_login_action(page)
        formhash = extract_formhash(page)
        self.private_values.add(formhash)
        self.private_values.update(parse_qs(urlsplit(action).query).get("loginhash", []))
        self.login_response = self.request(action, {
            "formhash": formhash,
            "referer": BASE_URL,
            "username": self.username,
            "password": self.password,
            "questionid": "0",
            "answer": "",
        })
        self.sign_page = self.request(SIGN_PAGE)
        if "退出" in self.sign_page:
            return
        rejected = ("密码错误", "登录失败", "用户名不存在")
        if any(marker in self.login_response for marker in rejected):
            raise TaskError("登录失败：账号或密码未通过论坛验证")
        if self.username not in self.sign_page:
            raise TaskError("登录失败：签到页未检测到已登录会话")

    def display_name(self) -> str:
        return (
            extract_display_name(self.sign_page, self.private_values)
            or extract_display_name(self.login_response, self.private_values)
        )

    def sign(self) -> tuple[str, str]:
        if "您的签到排名" in self.sign_page:
            return "already_complete", "今日已签到（检测到签到排名）"
        formhash = extract_formhash(self.sign_page)
        self.private_values.add(formhash)
        self.request(SIGN_URL_TMPL.format(formhash=quote(formhash, safe="")))
        self.sign_page = self.request(SIGN_PAGE)
        if "您的签到排名" not in self.sign_page:
            raise TaskError("签到失败：回读页未出现签到排名")
        return "success", "签到成功（回读确认出现签到排名）"

    def format_stats(self, stats: dict[str, str], keys: tuple[str, ...]) -> str:
        values = []
        for key in keys:
            if key in stats:
                value = safe_forum_text(stats[key], self.private_values | {self.username})
                if value:
                    values.append(value)
        return "，".join(values)


def outcome_counts(outcomes) -> dict[str, int]:
    counts = dict.fromkeys(OUTCOMES, 0)
    for outcome in outcomes:
        counts[outcome] += 1
    return counts


def format_counts(counts: dict[str, int]) -> str:
    return " ".join(f"{label}={counts[status]}" for status, (_, label) in OUTCOMES.items())


def run_account(index: int, total: int, account, timeout: int, dry: bool) -> dict:
    username, password, config_error = account
    started = monotonic()
    tasks = {}
    client = None
    identity = ""
    log(f"—— 账号{index}/{total} 开始{'（预演）' if dry else ''} ——")

    def step(operation):
        task = TASKS[len(tasks)]
        stage_start = monotonic()
        log(f"阶段{len(tasks) + 1} {task}")
        try:
            status, message = operation()
        except TaskError as exc:
            status, message = "failed", str(exc)
        except Exception:
            status, message = "failed", "执行异常，请核对论坛页面和网络状态"
        tasks[task] = {"status": status, "result": message}
        icon, _ = OUTCOMES[status]
        log(f"  {icon} {message}（耗时 {elapsed_ms(stage_start)}ms）")
        return status in {"success", "already_complete"}

    def check_config():
        if config_error:
            raise TaskError(config_error)
        return "success", "账号参数就绪"

    def login():
        nonlocal client, identity
        client = ForumClient(username, password, timeout)
        client.login()
        identity = client.display_name()
        if identity:
            log(f"  论坛返回的账号身份：{identity}")
        return "success", "登录成功（签到页确认会话）"

    def sign():
        outcome = client.sign()
        if not identity:
            confirmed_identity = client.display_name()
            if confirmed_identity:
                log(f"  论坛返回的账号身份：{confirmed_identity}")
        return outcome

    def sign_stats():
        stats = client.format_stats(parse_sign_stats(client.sign_page), STAT_KEYS)
        if stats:
            return "success", stats
        return "skipped", "论坛未返回可展示的签到统计"

    def credit():
        credit_page = client.request(CREDIT_URL)
        balances = client.format_stats(parse_credit_summary(credit_page), CREDIT_KEYS)
        if balances:
            return "success", balances
        return "skipped", "积分页未返回可展示的 H币、K币余额"

    configured = step(check_config)

    def skip():
        return "skipped", "断网预演：跳过真实请求" if dry and configured else "前置阶段未通过"

    logged_in = step(login if configured and not dry else skip)
    signed = step(sign if logged_in else skip)
    step(sign_stats if signed else skip)
    step(credit if signed else skip)

    counts = outcome_counts(task["status"] for task in tasks.values())
    log(f"账号{index}统计  总任务={len(tasks)} {format_counts(counts)} 耗时={elapsed_ms(started)}ms")
    ok = configured and (dry or signed)
    return {"index": index, "ok": ok, "tasks": tasks}


def main() -> int:
    started_at = datetime.now()
    started = monotonic()
    dry = os.getenv(DRY_RUN_ENV, "").strip().lower() in ON_VALUES
    mode = "dry-run" if dry else "live"

    print("=" * 56)
    print(f"  {SCRIPT_NAME}")
    print("=" * 56)
    log(f"开始时间: {started_at:%Y-%m-%d %H:%M:%S}")
    log(f"运行模式: {mode}")
    log(f"目录 ID: {CATALOG_ID}")

    accounts, source = read_accounts()
    config_message = ""
    if source:
        log(f"凭据来源: {source}（内容已脱敏）")
    if not accounts:
        config_message = f"未配置有效账号。请在青龙设置 {CRED_ENV}，每行填写用户名&密码"
        log(f"❌ {config_message}")
    log(f"账号数量: {len(accounts)}")
    timeout = http_timeout()
    results = [
        run_account(index, len(accounts), account, timeout, dry)
        for index, account in enumerate(accounts, 1)
    ]
    ok_count = sum(account["ok"] for account in results)
    failure_count = len(results) - ok_count
    if not accounts or all(account[2] for account in accounts):
        status, exit_code = "configuration-error", 2
    elif failure_count:
        status, exit_code = ("partial-failure" if ok_count else "failure"), 1
    else:
        status, exit_code = ("dry-run" if dry else "success"), 0

    details = {
        name: outcome_counts(account["tasks"][name]["status"] for account in results)
        for name in TASKS
    }
    success_label = "校验通过" if dry else "成功"
    account_header = f"账号总数={len(results)} {success_label}={ok_count} 失败={failure_count}"
    body_lines = [account_header, f"运行状态 {status}"]
    print("-" * 56)
    log("任务统计")
    log(f"  {account_header}")
    for name, counts in details.items():
        text = f"{name}  {format_counts(counts)}"
        log(f"  {text}")
        body_lines.append(text)
    log("  子任务总计  " + format_counts({
        status: sum(counts[status] for counts in details.values())
        for status in OUTCOMES
    }))
    for account in results:
        notes = []
        for name in TASKS[1:]:
            task = account["tasks"][name]
            if task["status"] == "failed" or name in TASKS[2:]:
                notes.append(f"{name} {task['result']}")
        if account["tasks"][TASKS[0]]["status"] == "failed":
            notes = [account["tasks"][TASKS[0]]["result"]]
        if notes:
            body_lines.append(f"账号{account['index']}  " + "。".join(notes))
    if config_message:
        body_lines.append(config_message)
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    notify_status = send_notification(("\n".join(body_lines) + "\n" + _ql_run_footer), dry)
    elapsed = elapsed_ms(started)
    log(f"  总耗时: {elapsed}ms")
    log(f"  完成时间: {datetime.now():%Y-%m-%d %H:%M:%S}")
    log(f"通知状态: {notify_status}")
    log(f"最终状态：{status}")
    if dry and exit_code == 0:
        print("DRY_RUN_OK")
    summary = {
        "script": SCRIPT_NAME,
        "catalogId": CATALOG_ID,
        "mode": mode,
        "status": status,
        "accountsTotal": len(results),
        "accountsSuccess": ok_count,
        "accountsFailed": failure_count,
        "elapsedMs": elapsed,
        "notify": notify_status,
        "dryRun": dry,
        "exitCode": exit_code,
        "task_details": details,
    }
    print(f"TASK_SUMMARY={json.dumps(summary, ensure_ascii=False)}")
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
