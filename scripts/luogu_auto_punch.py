#!/usr/bin/env python3
# name: 洛谷每日打卡
# cron: 27 11 * * *
# qinglong-notification-tasks: 洛谷每日打卡
# SPDX-License-Identifier: GPL-3.0-only
# 合并来源：kierankihn/auto-checkin（GPL-3.0）
# 上游仓库：https://github.com/kierankihn/auto-checkin
# 上游路径：main.py
# 上游提交：03a84c7abf61d75d85e81e32d1002a72ff9a78a8
# 原作者：Kieran Kihn
#
# 以下保留传入版本的版权和许可告知。
# Copyright (C) Kieran Kihn and contributors
# Copyright (C) maintained Qinglong derivative authors
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
#
# 以下为两份 MIT 上游代码的来源和许可声明。
# 上游：Vectg/Luogu-Sign，luogu-auto-punch.py
# https://github.com/Vectg/Luogu-Sign/tree/817c7eace818b9b9ff3409b5e4bb4de86016775c
# 上游：ZBRprogrammer/Luogu-Punch，https://github.com/ZBRprogrammer/Luogu-Punch
# 源提交：feea9b61d86196844ca22a3b93efb31e33b1b0f9
# 合并来源：Luogu-Plugins/Luogu-Auto-Check-in，Luogu Auto Check-in/main.py
# https://github.com/Luogu-Plugins/Luogu-Auto-Check-in/tree/fa465365763977dbf3b10b05d84f9bc71df99b2e
# Copyright (c) 2026 a-small-OIer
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
"""在青龙设置 LUOGU_COOKIE，每行粘贴一个已登录洛谷账号的完整 Cookie。

登录 www.luogu.com.cn 后，在开发者工具的网络面板刷新首页，复制该站请求的
Cookie 请求头值。LUOGU_DRY_RUN=1 仅检查配置，按账号预演并生成脱敏通知摘要。
兼容旧变量 COOKIE_0、COOKIE_1 等、COOKIE，以及同一账号的 LUOGU_CLIENT_ID、
LUOGU_UID、LUOGU_C3VK 三项配置。默认先读取首页再提交 POST 打卡。设为
LUOGU_PUNCH_METHOD=GET 可使用旧版直连方式，每账号的 Cookie 须包含
__client_id、_uid 和 _C3VK。

上述凭据均未提供时，兼容 LUOGU_ACCOUNTS。每个非空行填写同一账号的
__client_id|_uid，或填写含两字段的 Cookie 请求头值。两项都从上述登录请求
的 Cookie 中取得，以 # 开头的行会跳过。该变量默认沿用两字段 GET。
显式设置 LUOGU_PUNCH_METHOD=POST 时用这两项初始化会话。需要完整
Cookie 的 POST 会话请使用 LUOGU_COOKIE。
LUOGU_TIMEOUT 可设置 5 至 60 秒，留空时原维护配置为 20 秒，
LUOGU_ACCOUNTS 为 15 秒。青龙默认每天 11:27 执行一次，迁移原 10:00
排程时可在同一任务中改为 0 10 * * *。
从 luogu_auto_check_in.py 迁移时设置 LUOGU_PUNCH_METHOD=GET_FULL，继续使用
LUOGU_COOKIE 的完整请求头，允许带 Cookie: 前缀。保留可选的随机时间窗口和常规
同源请求头，沿用原 07:32 时段时请将唯一的青龙作业改在该时刻触发。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
import fnmatch
import http.client
import importlib
import importlib.util
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import time
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from html.parser import HTMLParser
from http.cookiejar import Cookie, CookieJar
from pathlib import Path
import random
from urllib.error import HTTPError, URLError
from urllib.request import (
    HTTPCookieProcessor, HTTPRedirectHandler, ProxyHandler, Request, build_opener,
)


NAME = "洛谷每日打卡"
CATALOG_IDS = {"8defabeea1bc6845", "2e26e44a3ee2644c", "198bae30a009b250", "5ca27bc67826bfe2"}
SCRIPT_NAMES = {"luogu_auto_punch.py", "punch_luogu.py", "luogu_checkin.py",
                "task_198bae30.py", "luogu_auto_check_in.py"}
FULL_GET = "GET_FULL"
PAIR_ACCOUNTS = "LUOGU_ACCOUNTS"
HOST = "www.luogu.com.cn"
HOME = f"https://{HOST}"
PUNCH = HOME + "/index/ajax_punch"
DEFAULT_TIMEOUT = 20
PAIR_TIMEOUT = 15
FULL_GET_TIMEOUT = 10
FULL_GET_HEADERS = {
    "Accept": "application/json",
    "Referer": HOME + "/",
    "User-Agent": "Qinglong-Luogu-task/1.0",
    "X-Requested-With": "XMLHttpRequest",
}
FULL_GET_ALLOWED = {
    header.lower(): header
    for header in ("Accept", "Accept-Language", "Origin", "Referer", "X-Requested-With")
}
IGNORED_BROWSER_HEADERS = {
    "user-agent", "sec-ch-ua", "sec-ch-ua-mobile", "sec-ch-ua-platform",
    "sec-fetch-dest", "sec-fetch-mode", "sec-fetch-site",
}
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
NUMBERED_COOKIE = re.compile(r"COOKIE_([0-9]+)\Z")
COOKIE_NAME = re.compile(r"[!#$%&'*+\-.^_`|~0-9A-Za-z]+")
COOKIE_OCTETS = r"[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]*"
COOKIE_VALUE = re.compile(rf'(?:{COOKIE_OCTETS}|"{COOKIE_OCTETS}")')
LEGACY_COOKIE = {
    "__client_id": "LUOGU_CLIENT_ID", "_uid": "LUOGU_UID", "_C3VK": "LUOGU_C3VK",
}
QINGLONG_ROOTS = (Path("/ql/data/scripts"), Path("/ql/scripts"))
LOGIN_MESSAGES = ("会话超时", "请先登录", "未登录", "请登录", "会话已过期")
ALREADY_MESSAGES = ("今天已经打卡", "今日已打卡", "已经打卡", "已经签到", "今日已签到")
LEGACY_ALREADY = {
    "今天已经打过卡了", "您今天已经打过卡了", "你今天已经打过卡了",
    "今日已打卡", "今天已打卡", "已经打卡", "已打卡", "您已经打过卡了", "你已经打过卡了",
    "今天已经签到过了", "您今天已经签到过了", "你今天已经签到过了",
    "今日已签到", "今天已签到", "已经签到", "已签到",
}
LEGACY_PUNCHED = {"打卡成功", "签到成功", "今日打卡成功", "今日签到成功", "您已成功打卡", "你已成功打卡"}
OUTCOMES = {
    "success": ("✅", "成功"),
    "already_complete": ("☑️", "已完成"),
    "skipped": ("⏭️", "跳过"),
    "failed": ("❌", "失败"),
}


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


class TaskError(Exception):
    def __init__(self, code, message, exit_code=1):
        super().__init__(message)
        self.code = code
        self.exit_code = exit_code


class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HomePage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.csrf = None
        self.context = []
        self.read_context = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("name") == "csrf-token":
            self.csrf = attrs.get("content")
        if tag == "script" and attrs.get("id") == "lentille-context":
            self.read_context = True

    def handle_data(self, data):
        if self.read_context:
            self.context.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.read_context = False


def log(message):
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def elapsed(start):
    return time.monotonic() - start


def collect_accounts():
    canonical = os.getenv("LUOGU_COOKIE", "")
    lines = [line.strip() for line in canonical.splitlines() if line.strip()]
    if lines:
        return list(enumerate(lines, 1)), False

    numbered = {}
    for key, value in os.environ.items():
        match = NUMBERED_COOKIE.fullmatch(key)
        if match and value.strip():
            numbered[int(match[1])] = value.strip()
    if numbered:
        return sorted(numbered.items()), False

    legacy = os.getenv("COOKIE", "")
    lines = [line.strip() for line in legacy.splitlines() if line.strip()]
    if lines:
        return list(enumerate(lines, 1)), False

    fields = {field: os.getenv(variable, "").strip() for field, variable in LEGACY_COOKIE.items()}
    if any(fields.values()):
        if not all(value and re.fullmatch(COOKIE_OCTETS, value) for value in fields.values()):
            return [(1, "")], False
        return [(1, "; ".join(f"{key}={value}" for key, value in fields.items()))], False

    lines = [line.strip() for line in os.getenv(PAIR_ACCOUNTS, "").splitlines()]
    return list(enumerate((line for line in lines if line and not line.startswith("#")), 1)), True


def parse_pair_account(raw):
    if "__client_id=" in raw and "_uid=" in raw:
        fields = {}
        for field in raw.split(";"):
            name, delimiter, value = field.partition("=")
            name = name.strip()
            if delimiter and name in ("__client_id", "_uid"):
                if name in fields:
                    raise TaskError("INVALID_PAIR", "配套 Cookie 字段重复，请重新复制请求头值", 2)
                fields[name] = value.strip()
        client_id, uid = fields.get("__client_id", ""), fields.get("_uid", "")
    else:
        client_id, delimiter, uid = raw.partition("|")
        if not delimiter:
            raise TaskError("INVALID_PAIR", "账号须填写 __client_id|_uid 或含两字段的 Cookie", 2)
        client_id, uid = client_id.strip(), uid.strip()
        if len(client_id) < 8:
            raise TaskError("INVALID_PAIR", "__client_id 长度过短，请重新复制字段值", 2)
    if not client_id or not re.fullmatch(COOKIE_OCTETS, client_id) or not re.fullmatch(r"[0-9]+", uid):
        raise TaskError("INVALID_PAIR", "需要有效的 __client_id 和纯数字 _uid，请重新复制字段值", 2)
    return {"__client_id": client_id, "_uid": uid}


def request_timeout(pair_accounts, method=None):
    raw = os.getenv("LUOGU_TIMEOUT", "").strip()
    if not raw:
        if method == FULL_GET:
            return FULL_GET_TIMEOUT
        return PAIR_TIMEOUT if pair_accounts else DEFAULT_TIMEOUT
    try:
        seconds = float(raw)
    except ValueError:
        raise TaskError("INVALID_TIMEOUT", "LUOGU_TIMEOUT 须为 5 到 60 秒之间的数字", 2) from None
    if not 5 <= seconds <= 60:
        raise TaskError("INVALID_TIMEOUT", "LUOGU_TIMEOUT 须为 5 到 60 秒之间的数字", 2)
    return seconds


def full_get_settings():
    raw = os.getenv("LUOGU_HEADERS_JSON", "").strip()
    err = "LUOGU_HEADERS_JSON 须填写受支持的同源请求头（登录值留在 LUOGU_COOKIE）"
    headers = FULL_GET_HEADERS.copy()
    try:
        supplied = json.loads(raw, object_pairs_hook=unique_fields) if raw else {}
    except (ValueError, RecursionError):
        raise TaskError("INVALID_GET_HEADERS", err, 2) from None
    if not isinstance(supplied, dict):
        raise TaskError("INVALID_GET_HEADERS", err, 2)
    known = set()
    for key, value in supplied.items():
        alias = key.lower()
        if (alias in known or not isinstance(value, str)
                or not value.isascii() or not value.isprintable()):
            raise TaskError("INVALID_GET_HEADERS", err, 2)
        known.add(alias)
        if alias in IGNORED_BROWSER_HEADERS:
            continue
        header = FULL_GET_ALLOWED.get(alias)
        if (not header or (header == "Origin" and value != HOME)
                or (header == "Referer" and not value.startswith(HOME + "/"))):
            raise TaskError("INVALID_GET_HEADERS", err, 2)
        headers[header] = value
    jitter = os.getenv("LUOGU_JITTER_MINUTES", "30").strip()
    if not re.fullmatch(r"[0-9]{1,3}", jitter) or int(jitter) > 719:
        raise TaskError("INVALID_JITTER", "LUOGU_JITTER_MINUTES 须为 0 到 719 的整数", 2)
    return headers, int(jitter)


def parse_cookies(raw, method):
    if not raw:
        raise TaskError("INVALID_LEGACY_COOKIE", "请同时设置同一洛谷账号的三项有效旧版凭据", 2)
    if raw[:7].lower() == "cookie:":
        raw = raw[7:].lstrip()
    cookies = {}
    for field in raw.split(";"):
        field = field.strip(" \t")
        if not field:
            continue
        name, delimiter, value = field.partition("=")
        name, value = name.strip(" \t"), value.strip(" \t")
        if not delimiter or not COOKIE_NAME.fullmatch(name) or not COOKIE_VALUE.fullmatch(value):
            raise TaskError("INVALID_COOKIE", "Cookie 格式无效，请复制洛谷请求的完整 Cookie 请求头值", 2)
        if method in {"GET", FULL_GET} and name in LEGACY_COOKIE and name in cookies:
            raise TaskError("INVALID_COOKIE", "打卡凭据字段重复，请重新复制请求头值", 2)
        cookies[name] = value
    if not any(value.strip('"') for value in cookies.values()):
        raise TaskError("INVALID_COOKIE", "Cookie 缺少有效值", 2)
    if method == "GET" and not all(
        value and re.fullmatch(COOKIE_OCTETS, value)
        for value in (cookies.get(name, "") for name in LEGACY_COOKIE)
    ):
        raise TaskError("INVALID_COOKIE", "GET 打卡需要 __client_id、_uid 和 _C3VK 三个有效 Cookie 字段", 2)
    return cookies


def make_opener(cookies):
    jar = CookieJar()
    for name, value in cookies.items():
        jar.set_cookie(Cookie(
            version=0, name=name, value=value, port=None, port_specified=False,
            domain=HOST, domain_specified=False, domain_initial_dot=False,
            path="/", path_specified=True, secure=True, expires=None,
            discard=True, comment=None, comment_url=None, rest={}, rfc2109=False,
        ))
    return build_opener(ProxyHandler({}), RejectRedirect(), HTTPCookieProcessor(jar)), jar


def is_challenge(body):
    managed = (b"Just a moment", b"challenge-platform", b"__cf_chl_")
    lightweight = (b"C3VK", b"window.open", b"cookie=")
    return any(marker in body for marker in managed) or all(marker in body for marker in lightweight)


def request(opener, url, method, headers, max_bytes, timeout, allowed_statuses=()):
    req = Request(url, method=method, headers={"Accept-Language": "zh-CN,zh;q=0.9", **headers})
    try:
        response = opener.open(req, timeout=timeout)
    except HTTPError as error:
        response = error
    with response:
        if response.headers.get("cf-mitigated", "").lower() == "challenge":
            raise TaskError("CDN_CHALLENGE", "洛谷返回网页人机校验，本次账号任务中止")
        status = response.getcode()
        if status == 429:
            raise TaskError("RATE_LIMIT", "洛谷限制请求频率，本轮停止")
        body = response.read(max_bytes + 1)
    if not body.lstrip().startswith((b"{", b"[")) and is_challenge(body):
        raise TaskError("CDN_CHALLENGE", "洛谷返回网页人机校验，本次账号任务中止")
    if status == 401:
        raise TaskError("LOGIN_REQUIRED", "登录会话无效，请重新获取 Cookie", 3)
    if 300 <= status < 400:
        raise TaskError("UNEXPECTED_REDIRECT", f"洛谷返回意外重定向（HTTP {status}）")
    if not 200 <= status < 300 and status not in allowed_statuses:
        raise TaskError("HTTP_ERROR", f"洛谷请求失败（HTTP {status}）")
    if len(body) > max_bytes:
        raise TaskError("RESPONSE_TOO_LARGE", "洛谷响应超出读取上限")
    return status, body


def fetch_home(opener, label, timeout):
    for attempt in range(1, 4):
        try:
            _, body = request(opener, HOME + "/", "GET", {"Accept": "text/html"}, 4 * 1024 * 1024, timeout)
            return body
        except (URLError, OSError, http.client.HTTPException):
            if attempt == 3:
                raise TaskError("NETWORK_ERROR", "读取洛谷首页失败，已达到重试上限") from None
            log(f"{label} ⚠️ 首页第 {attempt} 次请求遇到网络错误，等待后重试")
            time.sleep(2 * attempt)


def decode_home(body):
    page = HomePage()
    try:
        page.feed(body.decode("utf-8-sig", errors="replace"))
        page.close()
    except (AssertionError, ValueError):
        raise TaskError("INVALID_HOME", "无法解析洛谷首页") from None
    if not page.csrf or not re.fullmatch(r"[!-~]{1,512}", page.csrf):
        raise TaskError("NO_CSRF_TOKEN", "首页缺少可用于打卡的会话校验字段")
    try:
        context = json.loads("".join(page.context))
    except (ValueError, RecursionError):
        context = None
    return page.csrf, context


def public_identity(payload, secrets):
    if not isinstance(payload, dict):
        return None
    data = payload.get("data")
    more = payload.get("more")
    containers = [payload, data, more]
    for container in (payload, data, more):
        if isinstance(container, dict):
            containers.extend(container.get(key) for key in ("currentUser", "user"))
    names = ("nickname", "username", "userName", "displayName", "display_name")
    for index, container in enumerate(containers):
        if not isinstance(container, dict):
            continue
        fields = (*names, "publicUid", "public_uid", "uid") if index < 3 else (*names, "name", "publicUid", "uid", "id")
        for key in fields:
            value = container.get(key)
            if type(value) not in (str, int):
                continue
            value = str(value)
            if not 0 < len(value) <= 120 or not value.strip() or not value.isprintable():
                continue
            if re.search(r"(?<!\d)(?:\+?86[ -]?)?1[3-9](?:[ -]?\d){9}(?!\d)", value):
                continue
            if re.search(r"(?:cookie|token|session|__client_id|_c3vk|_uid|device[_-]?id)\s*[:=]", value, re.I):
                continue
            if value in secrets or any(len(secret) >= 8 and secret in value for secret in secrets):
                continue
            return value
    return None


def unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("duplicate key")
        fields[key] = value
    return fields


def decode_punch(body):
    try:
        payload = json.loads(body, object_pairs_hook=unique_fields)
    except (ValueError, RecursionError):
        raise TaskError("INVALID_JSON", "打卡接口未返回有效 JSON，无法确认结果") from None
    if not isinstance(payload, dict):
        raise TaskError("INVALID_RESPONSE", "打卡接口响应结构无效")
    return payload


def check_in(opener, csrf, timeout):
    try:
        _, body = request(opener, PUNCH, "POST", {
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "Origin": HOME,
            "Referer": HOME + "/",
            "X-CSRF-Token": csrf,
            "X-Requested-With": "XMLHttpRequest",
        }, 128 * 1024, timeout)
    except (URLError, OSError, http.client.HTTPException):
        raise TaskError("POST_UNCONFIRMED", "打卡请求遇到网络错误，无法确认结果，未重复提交") from None

    payload = decode_punch(body)
    return classify_post(payload), payload


def classify_post(payload):
    message = payload.get("message")
    if not isinstance(message, str):
        message = payload.get("data")
    message = message if isinstance(message, str) else ""
    code = payload.get("code")
    if code is None:
        code = payload.get("status")
    if code in (401, "401") or any(word in message for word in LOGIN_MESSAGES):
        raise TaskError("LOGIN_REQUIRED", "登录会话无效，请重新获取 Cookie", 3)
    if not (type(code) is int and code == 200) or payload.get("success") is False:
        raise TaskError("BUSINESS_NOT_CONFIRMED", "洛谷未返回已知的打卡成功业务码")
    already_done = any(word in message for word in ALREADY_MESSAGES) or bool(
        response_messages(payload) & LEGACY_ALREADY
    )
    return "already_complete" if already_done else "success"


def response_messages(payload):
    data = payload.get("data")
    parts = (payload, data) if isinstance(data, dict) else (payload,)
    messages = {
        part[key].strip().rstrip("。！!.")
        for part in parts for key in ("message", "msg", "errorMessage", "result")
        if isinstance(part.get(key), str)
    }
    if isinstance(data, str):
        messages.add(data.strip().rstrip("。！!."))
    return messages


def classify_legacy(payload, status):
    if status not in (200, 400, 409):
        raise TaskError("BUSINESS_NOT_CONFIRMED", "洛谷未返回可确认的打卡结果")
    messages = response_messages(payload)
    codes = [payload[key] for key in ("code", "status") if key in payload]
    if any(code in (401, 403, "401", "403") for code in codes) or any(
        word in message for message in messages for word in LOGIN_MESSAGES
    ):
        raise TaskError("LOGIN_REQUIRED", "登录会话无效，请重新获取 Cookie", 3)

    already_done = bool(messages & LEGACY_ALREADY)
    punched = bool(messages & LEGACY_PUNCHED)
    data = payload.get("data")
    parts = (payload, data) if isinstance(data, dict) else (payload,)
    contradictory_error = any(
        part.get("error") or (
            part.get("errorMessage") and (
                not isinstance(part["errorMessage"], str)
                or part["errorMessage"].strip().rstrip("。！!.") not in LEGACY_ALREADY
            )
        )
        for part in parts
    )
    if already_done and not punched and not contradictory_error and all(
        type(code) is int and code in (200, 400, 409) for code in codes
    ):
        return "already_complete"

    denied = any(
        part.get("success") is False or part.get("result") is False
        or part.get("error") or part.get("errorMessage") or part.get("errorType")
        for part in parts
    )
    if status == 200 and punched and not already_done and not denied and all(
        type(code) is int and code == 200 for code in codes
    ):
        return "success"
    raise TaskError("BUSINESS_NOT_CONFIRMED", "洛谷未返回可确认的打卡结果")


def request_direct_punch(headers, max_bytes, timeout, allowed_statuses):
    opener = build_opener(ProxyHandler({}), RejectRedirect())
    try:
        status, body = request(opener, PUNCH, "GET", headers, max_bytes, timeout, allowed_statuses)
    except (URLError, OSError, http.client.HTTPException):
        raise TaskError("GET_UNCONFIRMED", "打卡请求遇到网络错误，无法确认结果，未重复提交") from None
    if status == 403:
        raise TaskError("LOGIN_REQUIRED", "登录会话无效，请重新获取 Cookie", 3)
    return status, body


def legacy_check_in(cookies, timeout):
    status, body = request_direct_punch({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv: 73.0) Gecko/20100101 Firefox/73.0",
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh;q=0.8,zh-TW;q=0.7,zh-HK;q=0.5,en-US;q=0.3,en;q=0.2",
        "Referer": HOME + "/",
        "Cache-Control": "no-cache",
        "Cookie": "".join(f"{name}={cookies[name]};" for name in LEGACY_COOKIE),
    }, 64 * 1024, timeout, allowed_statuses=(400, 403, 409))
    payload = decode_punch(body)
    return classify_legacy(payload, status), payload


def pair_check_in(cookies, timeout):
    status, body = request_direct_punch({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Referer": HOME + "/",
        "Cookie": f"__client_id={cookies['__client_id']}; _uid={cookies['_uid']};",
    }, 1024 * 1024, timeout, allowed_statuses=(403,))
    if status != 200:
        raise TaskError("BUSINESS_NOT_CONFIRMED", "洛谷未返回可确认的两字段打卡结果")

    payload = decode_punch(body)
    code = payload.get("code")
    messages = response_messages(payload)
    if code in (401, 403, "401", "403") or any(
        word in message for message in messages for word in LOGIN_MESSAGES
    ):
        raise TaskError("LOGIN_REQUIRED", "登录会话无效，请重新获取 Cookie", 3)
    if type(code) is int and code == 201:
        return "already_complete", payload
    if type(code) is int and code == 200 and payload.get("success") is not False and not (
        payload.get("error") or payload.get("errorType") or payload.get("errorMessage")
    ):
        return "success", payload
    raise TaskError("BUSINESS_NOT_CONFIRMED", "洛谷未返回已知的两字段打卡业务码")


def full_cookie_check_in(cookies, timeout, headers):
    provided = "; ".join(f"{key}={value}" for key, value in cookies.items())
    status, body = request_direct_punch({**headers, "Cookie": provided},
                                        64 * 1024, timeout, allowed_statuses=(403,))
    if status != 200:
        raise TaskError("BUSINESS_NOT_CONFIRMED", "洛谷未返回可确认的打卡结果")
    payload = decode_punch(body)
    code = payload.get("code")
    if code in (429, "429"):
        raise TaskError("RATE_LIMIT", "洛谷限制请求频率，本轮停止")
    if code in (401, 403, "401", "403") or any(
        word in message for message in response_messages(payload) for word in LOGIN_MESSAGES
    ):
        raise TaskError("LOGIN_REQUIRED", "登录会话无效，请重新获取 Cookie", 3)
    data = payload.get("data")
    records = (payload, data) if isinstance(data, dict) else (payload,)
    denied = any(record.get("success") is False or record.get("result") is False
                 or any(record.get(key) for key in ("error", "errorType", "errorMessage"))
                 for record in records)
    if type(code) is not int or code not in (200, 201) or denied:
        raise TaskError("BUSINESS_NOT_CONFIRMED", "洛谷未返回已知的完整 Cookie 打卡业务码")
    return ("already_complete" if code == 201 else "success"), payload


def statistics(counts):
    return " · ".join(f"{label} {counts[state]}" for state, (_, label) in OUTCOMES.items())


def run_account(number, raw_cookie, dry_run, method, pair_accounts, timeout,
                seen, rate_limited, headers):
    label = f"账号 {number}"
    started = time.monotonic()
    stages = (
        ("validate_cookie", "检查凭据"), ("fetch_homepage", "读取洛谷首页"),
        ("extract_csrf", "提取会话校验字段"), ("punch", "提交并核验打卡"),
    )

    def step(index, action, success_text):
        nonlocal current_stage
        current_stage, title = stages[index - 1]
        prefix = f"{label} 阶段 {index}/4 {title}"
        begin = time.monotonic()
        log(f"{prefix} · 开始")
        try:
            result = action()
        except TaskError as error:
            log(f"{prefix} · ❌ {error} · 耗时 {elapsed(begin):.2f} 秒")
            raise
        except Exception:
            error = TaskError("INTERNAL_ERROR", "本地处理失败")
            log(f"{prefix} · ❌ {error} · 耗时 {elapsed(begin):.2f} 秒")
            raise error from None
        log(f"{prefix} · ✅ {success_text} · 耗时 {elapsed(begin):.2f} 秒")
        return result

    def skip_steps(indices, reason):
        for index in indices:
            _, title = stages[index - 1]
            log(f"{label} 阶段 {index}/4 {title} · ⏭️ {reason} · 耗时 0.00 秒")

    log(f"---------- {label} ----------")
    current_stage = "validate_cookie"
    exit_code = 0
    error_code = ""
    try:
        parse_credentials = parse_pair_account if pair_accounts else lambda raw: parse_cookies(raw, method)
        cookies = step(1, lambda: parse_credentials(raw_cookie), "凭据格式有效")
        declared_uid = cookies.get("_uid", "").strip('"')
        if re.fullmatch(r"[0-9]+", declared_uid):
            key = declared_uid.lstrip("0") or "0"
        else:
            key = tuple(sorted(cookies.items()))
        if rate_limited or key in seen:
            detail = "本轮遇到限流，后续账号停止" if rate_limited else "同一账号本轮已有任务，跳过重复提交"
            skip_steps(range(2, 5), detail)
            state = "skipped"
            machine = {"ok": not rate_limited,
                       "stage": "stopped" if rate_limited else "duplicate", "skipped": True}
        elif dry_run:
            skip_steps(range(2, 5), "离线预演跳过")
            state = "skipped"
            detail = "离线预演通过，打卡已跳过"
            machine = {"ok": True, "stage": "dry_run", "skipped": True}
            log(f"{label} RESULT: 预演通过")
        else:
            seen.add(key)
            secrets = {value.strip('"') for name, value in cookies.items() if name != "_uid"}
            home_identity = None
            if method == FULL_GET:
                skip_steps((2, 3), "完整 Cookie GET 模式跳过")
                state, payload = step(4, lambda: full_cookie_check_in(cookies, timeout, headers), "已核验完整 Cookie 打卡")
                response_summary = {"state": state}
            elif method == "GET":
                skip_steps((2, 3), "GET 兼容模式跳过")
                punch = pair_check_in if pair_accounts else legacy_check_in
                state, payload = step(4, lambda: punch(cookies, timeout), "已核验 GET 打卡结果")
                response_summary = {"state": state}
            else:
                opener, jar = make_opener(cookies)
                html = step(2, lambda: fetch_home(opener, label, timeout), "已读取首页")
                csrf, context = step(3, lambda: decode_home(html), "会话校验字段有效")
                secrets.add(csrf)
                secrets.update(cookie.value.strip('"') for cookie in jar if cookie.value and cookie.name != "_uid")
                home_identity = public_identity(context, secrets)
                if home_identity is not None:
                    log(f"{label} · 洛谷身份 {home_identity}")
                state, payload = step(4, lambda: check_in(opener, csrf, timeout), "已核验业务成功码")
                secrets.update(cookie.value.strip('"') for cookie in jar if cookie.value and cookie.name != "_uid")
                response_summary = {"code": 200}
            identity = public_identity(payload, secrets)
            if identity is not None and identity != home_identity:
                log(f"{label} · 打卡响应身份 {identity}")
            machine = {"ok": True, "stage": "punch", "response": response_summary}
            detail = "今日已打卡" if state == "already_complete" else "打卡成功"
            log(f"{label} {OUTCOMES[state][0]} RESULT: {detail}")
    except TaskError as error:
        exit_code = error.exit_code
        error_code = error.code
        state = "failed"
        detail = str(error)
        machine = {"ok": False, "stage": current_stage, "error": f"{error.code}: {error}"}
        log(f"{label} ❌ PUNCH FAILED: {error.code}")
    print(json.dumps(machine, ensure_ascii=False), flush=True)
    counts = {outcome: int(state == outcome) for outcome in OUTCOMES}
    log(f"{label} 统计 · 总任务 1 · {statistics(counts)} · 耗时 {elapsed(started):.2f} 秒")
    result = {"index": number, "status": state, "detail": detail}
    if error_code:
        result["errorCode"] = error_code
    return result, exit_code


def selected_for_notification():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower() or "auto"
    if switch not in ENABLED | {"auto"}:
        return False
    selected = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selected is None:
        # 沿用已发布任务的通知名单默认值。打包开关或显式名单可以关闭。
        return True
    path = Path(__file__).absolute()
    names = SCRIPT_NAMES | {path.name}
    paths = {f"scripts/{name}" for name in SCRIPT_NAMES}
    paths.update(path.relative_to(root).as_posix() for root in (*QINGLONG_ROOTS, Path.cwd()) if root in path.parents)
    for entry in re.split(r"[,;\s]+", selected.strip()):
        selector = entry[2:] if entry.startswith("./") else entry
        if selector in CATALOG_IDS | paths | {"luogu_checkin"} or any(
            fnmatch.fnmatchcase(name, selector) for name in names
        ):
            return True
    return False


def api_sender(api):
    for owner in (api, getattr(api, "QLAPI", None)):
        send = getattr(owner, "systemNotify", None)
        if callable(send):
            return send
    return None


def injected_sender():
    return api_sender(globals().get("QLAPI", getattr(builtins, "QLAPI", None)))


def notification_folders():
    custom_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    return (Path(custom_dir).expanduser(), *QINGLONG_ROOTS) if custom_dir else QINGLONG_ROOTS


def find_notifier():
    send = injected_sender()
    if send:
        return send, True
    try:
        send = api_sender(importlib.import_module("QLAPI"))
        if send:
            return send, True
    except Exception:
        pass
    try:
        send = getattr(importlib.import_module("notify"), "send", None)
        if callable(send):
            return send, False
    except Exception:
        pass

    for folder in notification_folders():
        path = folder / "notify.py"
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("qinglong_notify_local", path)
            module = importlib.util.module_from_spec(spec)
            sys.path.insert(0, str(folder))
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            if callable(send):
                return send, False
        except Exception:
            continue
    return None, False


def send_notification(send, body, is_api):
    arguments = (NAME, body)
    if is_api:
        payload = {"title": NAME, "content": body}
        try:
            signature = inspect.signature(send)
        except (TypeError, ValueError):
            arguments = (payload,)
        else:
            try:
                signature.bind(payload)
            except TypeError:
                pass
            else:
                arguments = (payload,)
    result = send(*arguments)
    if inspect.isawaitable(result):
        result = asyncio.run(result)
    return int(result is False or (isinstance(result, dict) and result.get("success") is False))


JS_NOTIFICATION = """
const fs = require('fs');
const payload = JSON.parse(fs.readFileSync(0, 'utf8'));
let adapter;
try {
    adapter = require(process.argv[1]);
} catch {
    process.exit(2);
}
if (typeof adapter?.sendNotify !== 'function') process.exit(2);
Promise.resolve()
    .then(() => adapter.sendNotify(payload.title, payload.body))
    .then(result => process.exit(result === false || result?.success === false ? 1 : 0))
    .catch(() => process.exit(1));
"""


def send_with_javascript(body):
    node = shutil.which("node")
    if not node:
        return 2
    for folder in notification_folders():
        adapter = folder / "sendNotify.js"
        if not adapter.is_file():
            continue
        result = subprocess.run(
            [node, "-e", JS_NOTIFICATION, str(adapter.resolve())],
            input=json.dumps({"title": NAME, "body": body}, ensure_ascii=False),
            encoding="utf-8", timeout=15, check=False,
        )
        if result.returncode != 2:
            return result.returncode
    return 2


def notification_worker():
    dry_flag = os.getenv("LUOGU_DRY_RUN", "").strip().lower()
    if dry_flag not in DISABLED | {""} or not selected_for_notification():
        return 2
    try:
        send, is_api = find_notifier()
        body = sys.stdin.read()
        if send is None:
            return send_with_javascript(body)
        return send_notification(send, body, is_api)
    except (Exception, SystemExit):
        return 1


def notify_summary(body, mode):
    if not selected_for_notification():
        return "disabled", "已停用或未匹配通知名单"
    if mode == "dry-run":
        for line in body.splitlines():
            log(f"通知预演 · {line}")
        return "preview", "已生成离线通知预演"
    if mode != "live":
        return "disabled", "预演开关无效，已停用通知"

    send = injected_sender()
    if send:
        try:
            with open(os.devnull, "w") as quiet, redirect_stdout(quiet), redirect_stderr(quiet):
                if send_notification(send, body, True) == 0:
                    return "dispatched", "已调用青龙通知入口"
        except (Exception, SystemExit):
            pass
        return "failed", "青龙通知入口执行失败"

    credential_names = {"LUOGU_COOKIE", "COOKIE", PAIR_ACCOUNTS, *LEGACY_COOKIE.values()}
    env = {key: value for key, value in os.environ.items()
           if key not in credential_names and not NUMBERED_COOKIE.fullmatch(key)}
    try:
        result = subprocess.run(
            [sys.executable, "-B", str(Path(__file__).resolve()), "--qinglong-notify"],
            input=body, encoding="utf-8", env=env, timeout=30,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "failed", "通知进程启动失败或超时"
    if result.returncode == 0:
        return "dispatched", "已调用青龙通知入口"
    if result.returncode == 2:
        return "unavailable", "未找到可用的青龙通知入口"
    return "failed", "青龙通知入口执行失败"


def main():
    started = time.monotonic()
    started_at = datetime.now().astimezone()
    accounts, pair_accounts = collect_accounts()
    dry_flag = os.getenv("LUOGU_DRY_RUN", "").strip().lower()
    bad_flag = bool(dry_flag and dry_flag not in ENABLED | DISABLED)
    dry_run = dry_flag in ENABLED
    default_method = "GET" if pair_accounts else "POST"
    method = os.getenv("LUOGU_PUNCH_METHOD", "").strip().upper() or default_method
    mode = "invalid" if bad_flag else "dry-run" if dry_run else "live"
    mode_text = {"invalid": "配置错误", "dry-run": "离线预演", "live": "正式运行"}
    log(f"========== {NAME} ==========")
    log(f"开始时间 {started_at:%Y-%m-%d %H:%M:%S %z} · 模式 {mode_text[mode]} · 账号数 {len(accounts)}")
    log("阶段 0 配置检查 · 开始")

    results = []
    configuration_error = None
    if bad_flag:
        configuration_error = "LUOGU_DRY_RUN 取值无效，请使用 1 或 0"
    elif method not in {"POST", "GET", FULL_GET}:
        configuration_error = "LUOGU_PUNCH_METHOD 取值无效，请使用 POST、GET 或 GET_FULL"
    elif not accounts:
        configuration_error = "请设置 LUOGU_COOKIE 或兼容变量 LUOGU_ACCOUNTS，每行配置一个账号"
    elif method == FULL_GET and pair_accounts:
        configuration_error = "GET_FULL 需要 LUOGU_COOKIE 的完整请求头，请使用网页已登录会话"
    timeout = None
    headers, jitter = None, 0
    if configuration_error is None:
        try:
            timeout = request_timeout(pair_accounts, method)
            if method == FULL_GET:
                headers, jitter = full_get_settings()
        except TaskError as error:
            configuration_error = str(error)

    exit_code = 0
    if configuration_error:
        log(f"阶段 0 配置检查 · ❌ {configuration_error} · 耗时 {elapsed(started):.2f} 秒")
        for number, _ in accounts:
            log(f"账号 {number} · ⏭️ 配置错误，未开始任务 · 耗时 0.00 秒")
            counts = {state: int(state == "skipped") for state in OUTCOMES}
            log(f"账号 {number} 统计 · 总任务 1 · {statistics(counts)} · 耗时 0.00 秒")
            results.append({"index": number, "status": "skipped", "detail": "配置错误，未开始打卡"})
        exit_code = 2
        status, status_text = "configuration-error", "配置错误"
    else:
        method_text = "GET（两字段兼容）" if method == "GET" and pair_accounts else method
        log(f"阶段 0 配置检查 · ✅ 已读取账号配置 · 打卡方式 {method_text} · 请求超时 {timeout:g} 秒"
            f" · 耗时 {elapsed(started):.2f} 秒")
        seen = set()
        rate_limited = False
        if jitter and not dry_run:
            delay = random.randint(0, 2 * jitter) * 60
            log(f"定时窗口 · {delay} 秒后开始")
            time.sleep(delay)
        for index, (number, cookie) in enumerate(accounts, 1):
            result, account_code = run_account(number, cookie, dry_run, method, pair_accounts, timeout,
                                               seen, rate_limited, headers)
            results.append(result)
            exit_code = max(exit_code, account_code)
            rate_limited = rate_limited or result.get("errorCode") == "RATE_LIMIT"
            if pair_accounts and not dry_run and not rate_limited and index < len(accounts):
                time.sleep(1)
        if exit_code:
            if all(result["status"] == "failed" for result in results) or (
                rate_limited and not any(result["status"] in {"success", "already_complete"} for result in results)
            ):
                status, status_text = "failure", "全部账号失败"
            else:
                status, status_text = "partial-failure", "部分账号失败"
        elif dry_run:
            status, status_text = "dry-run", "预演通过"
        else:
            status, status_text = "success", "打卡已核验"

    totals = {state: sum(result["status"] == state for result in results) for state in OUTCOMES}
    account_line = f"账号总数 {len(accounts)} · {statistics(totals)}"
    task_line = f"{NAME} · 总任务 {sum(totals.values())} · {statistics(totals)}"
    body_lines = [account_line, task_line, f"结果 {status_text}"]
    if configuration_error:
        body_lines.append(configuration_error)
    for result in results:
        state_label = OUTCOMES[result["status"]][1]
        body_lines.append(f"账号 {result['index']} · {state_label} · {result['detail']}")
    body = "\n".join(body_lines)
    log("阶段 5 Qinglong 通知 · 开始")
    notify_start = time.monotonic()
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        notice, notice_text = notify_summary((body + "\n" + _ql_run_footer), mode)
    except (Exception, SystemExit):
        notice, notice_text = "failed", "青龙通知入口执行失败"
    notice_icon = {"dispatched": "✅", "preview": "⏭️", "disabled": "⏭️"}.get(notice, "⚠️")
    log(f"阶段 5 Qinglong 通知 · {notice_icon} {notice_text} · 耗时 {elapsed(notify_start):.2f} 秒")
    finished_at = datetime.now().astimezone()
    duration = round(elapsed(started), 2)
    log("----------------------------------------")
    log(f"任务统计 · {account_line}")
    log(f"子任务统计 · {task_line}")
    log(f"完成时间 {finished_at:%Y-%m-%d %H:%M:%S %z} · 总耗时 {duration:.2f} 秒 · 通知 {notice_text}")
    final_icon = "❌" if exit_code else OUTCOMES["skipped" if dry_run else "success"][0]
    log(f"{final_icon} 最终状态 {status_text} · 退出码 {exit_code}")
    summary = {
        "task": NAME, "mode": mode, "status": status, "exitCode": exit_code,
        "exit_code": exit_code, "dry_run": dry_run,
        "accounts": {"total": len(accounts), **totals},
        "tasks": {
            "total": sum(totals.values()), "success": totals["success"],
            "alreadyComplete": totals["already_complete"], "skipped": totals["skipped"], "failed": totals["failed"],
        },
        "task_details": {NAME: totals}, "account_results": results,
        "startedAt": started_at.isoformat(timespec="seconds"),
        "finishedAt": finished_at.isoformat(timespec="seconds"),
        "durationSeconds": duration, "notification": notice,
    }
    if configuration_error:
        summary["configuration_error"] = configuration_error
    if dry_run and exit_code == 0:
        print("DRY_RUN_OK", flush=True)
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(notification_worker() if sys.argv[1:] == ["--qinglong-notify"] else main())
