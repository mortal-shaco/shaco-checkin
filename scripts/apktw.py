#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: apk.tw每日签到
# cron: 19 9 * * *
# qinglong-notification-tasks: 建立会话,校验登录态,每日签到,读取积分摘要
#
# 来源：ychsieh95/auto-check-in apktw/apktw.py（MIT）
# https://github.com/ychsieh95/auto-check-in
# 提交：48f49aefc706f91f4b884cf95b21f90d5d5626b8
# SPDX-License-Identifier: MIT
#
# MIT License
#
# Copyright (c) 2026 ychsieh95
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
"""APK.TW 每日签到。配置本人登录 Cookie，或使用无附加验证的普通登录。"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

from dataclasses import dataclass, field
from datetime import datetime
import fnmatch
import hashlib
from html import unescape
from html.parser import HTMLParser
import http.cookiejar
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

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

SCRIPT_NAME = "apk.tw每日签到"
CATALOG_ID = "22d5d26fa295b1ea"
BASE_URL = "https://apk.tw"
LOGIN_URL = BASE_URL + "/member.php?mod=logging&action=login"
LOGIN_POST_URL = LOGIN_URL + "&loginsubmit=yes"
SESSION_URL = BASE_URL + "/home.php?mod=spacecp"
FORUM_URL = BASE_URL + "/forum.php"
PROFILE_URL = BASE_URL + "/home.php?mod=space&do=profile"
CREDITS_URL = BASE_URL + "/home.php?mod=spacecp&ac=credit&showcredit=1&inajax=1&ajaxtarget=extcreditmenu_menu"
HOSTS = {"apk.tw", "www.apk.tw"}
REDIRECTS = {301, 302, 303, 307, 308}
RESTRICTED_HTTP = {401, 403, 418, 423, 429, 503}
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
YES = {"1", "true", "yes", "on"}
NO = {"0", "false", "no", "off"}
ICONS = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️", "failed": "❌"}
STEPS = ("建立会话", "校验登录态", "每日签到", "读取积分摘要")
CREDIT_NAMES = {"1": "鑽石", "2": "碎鑽", "3": "經驗", "8": "金豆"}
FIELD_NAME = re.compile(r"[A-Za-z0-9_!#$%&'*+.^`|~-]+")
COOKIE_MARKER = re.compile(r"(?:^|;)\s*(?:[A-Za-z0-9_]+_)?(?:auth|saltkey)\s*=", re.I)
FORUM_CHALLENGE = re.compile(
    r"cf-chl-|challenge-platform|<[^<>]*class=[\"'][^\"']*\bcf-turnstile\b|"
    r"<[^<>]*name=[\"'](?:cf-turnstile-response|g-recaptcha-response)[\"']|"
    r"verify you are human|checking your browser|too many requests", re.I)
LOGIN_VERIFICATION = re.compile(
    r"\bupdateseccode\s*\(\s*[\"']|\bupdateseccheck\s*\(\s*[\"']|"
    r"<(?:input|div)[^<>]*\b(?:name|id)=[\"'](?:seccodeverify|seccheckverify)[\"']|"
    r"<(?:div|iframe)[^<>]*\bdata-sitekey=[\"']|"
    r"(?:請|请)(?:先)?(?:輸入|输入|完成)(?:圖形|图形|安全|人機|人机)?(?:驗證|验证)|"
    r"(?:安全提問|安全提问|二次驗證|二次验证|雙重認證|双重认证).{0,20}(?:必須|必须|需要|錯誤|错误)|"
    r"(?:驗證碼|验证码)(?:不正確|不正确|錯誤|错误|必填|為空|为空)|"
    r"密碼錯誤次數過多|密码错误次数过多|請稍後再嘗試登錄|请稍后再尝试登录|"
    r"操作過於頻繁|操作过于频繁|訪問過於頻繁|访问过于频繁|請求過於頻繁|请求过于频繁|"
    r"您的請求已被限制|您的请求已被限制|暫時封鎖|暂时封锁|已達到訪問上限|已达到访问上限", re.I)


class SafeError(Exception):
    """Message contains no secrets or remote response content."""


class StopService(SafeError):
    """A verification or rate restriction stops the remaining APK.TW requests."""


@dataclass
class Account:
    index: int
    nickname: str = field(default="", repr=False)
    username: str = field(default="", repr=False)
    password: str = field(default="", repr=False)
    cookie: dict[str, str] = field(default_factory=dict, repr=False)

    @property
    def mode(self):
        return "Cookie 会话" if self.cookie else "普通密码登录"

    @property
    def keys(self):
        return cookie_keys(self.cookie) if self.cookie else {("username", self.username.casefold())}

    @property
    def secrets(self):
        return (self.password, self.username, *self.cookie.values())


def timestamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def log(message):
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def plain_text(value):
    return " ".join(unescape(re.sub(r"<[^>]+>", "", str(value))).split())


def public_label(value, secrets):
    if not isinstance(value, str):
        return ""
    value = value.strip()
    if (not value or len(value) > 48 or not value.isprintable()
            or re.search(r"@|https?://|(?:\+?\d[ -]?){7,}|bearer|token|session|cookie|password", value, re.I)
            or any(secret and secret in value for secret in secrets)):
        return ""
    return value


def normalized_cookie(text, line):
    result = {}
    for part in text.strip(" ;").split(";"):
        name, separator, value = part.strip().partition("=")
        if (not separator or not FIELD_NAME.fullmatch(name) or not value
                or not value.isascii() or not value.isprintable() or name in result):
            raise SafeError(f"第 {line} 行 Cookie 字段格式无效")
        result[name] = value
    if not COOKIE_MARKER.search(";".join(f"{name}=" for name in result)):
        raise SafeError(f"第 {line} 行 Cookie 须含论坛 auth 或 saltkey 字段")
    return result


def cookie_keys(fields):
    keys = set()
    if fields:
        ordered = json.dumps(sorted(fields.items()), separators=(",", ":")).encode()
        keys.add(("cookie", hashlib.sha256(ordered).digest()))
    for key, value in fields.items():
        if key.lower() == "auth" or key.lower().endswith("_auth"):
            keys.add(("session", hashlib.sha256(value.encode()).digest()))
    return keys


def parse_account_line(line, text, *, cookie_only=False):
    label, separator, tail = text.partition("|")
    if COOKIE_MARKER.search(label) or not separator and COOKIE_MARKER.search(text):
        return Account(line, cookie=normalized_cookie(text, line))
    if separator and COOKIE_MARKER.search(tail):
        return Account(line, nickname=label.strip(), cookie=normalized_cookie(tail, line))
    if cookie_only:
        raise SafeError(f"第 {line} 行旧 Cookie 变量须填写本人论坛会话")
    columns = [item.strip() for item in text.split("|")]
    # Old rows may end in a fixed-format retired credential. Discard it locally.
    if len(columns) >= 3 and re.fullmatch(r"[A-Fa-f0-9]{32}", columns[-1]):
        columns.pop()
    nickname, username, password = "", "", ""
    if len(columns) == 2:
        username, password = columns
    elif len(columns) > 2:
        nickname, username, *remaining = columns
        password = "|".join(remaining)
    if (not username or not password or not username.isprintable() or not password.isprintable()
            or len(username) > 128 or len(password) > 4096):
        raise SafeError(f"第 {line} 行需填写有效的 用户名|密码 或本人完整 Cookie")
    return Account(line, nickname, username, password)


def load_accounts():
    accounts = []
    for key in ("APKTW_ACCOUNT", "APKTW_COOKIE"):
        for line, raw in enumerate(os.getenv(key, "").splitlines(), 1):
            value = raw.strip()
            if value and not value.startswith("#"):
                account = parse_account_line(line, value, cookie_only=key == "APKTW_COOKIE")
                account.index = len(accounts) + 1
                accounts.append(account)
    if not accounts:
        raise SafeError("请设置 APKTW_ACCOUNT 或兼容的 APKTW_COOKIE")
    return accounts


def settings():
    raw = os.getenv("APKTW_DRY_RUN", "").strip().lower()
    if raw not in YES | NO | {""}:
        raise SafeError("APKTW_DRY_RUN 须为 1、0 或对应的真假值")
    try:
        timeout = float(os.getenv("APKTW_TIMEOUT", "").strip() or "20")
    except ValueError:
        raise SafeError("APKTW_TIMEOUT 须为 5 至 60 秒") from None
    if not math.isfinite(timeout) or not 5 <= timeout <= 60:
        raise SafeError("APKTW_TIMEOUT 须为 5 至 60 秒")
    return raw in YES, timeout


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def approved_url(url):
    parts = urllib.parse.urlsplit(url)
    if (parts.scheme != "https" or parts.netloc.lower() not in HOSTS
            or parts.fragment or parts.path not in ("/", "/forum.php", "/index.php", "/member.php", "/home.php", "/plugin.php")):
        raise StopService("请求地址或跳转脱离本站核定范围")
    return parts


def is_login(parts):
    args = urllib.parse.parse_qs(parts.query)
    return parts.path == "/member.php" and args.get("mod") == ["logging"] and args.get("action") == ["login"]


def read_page(response, timeout):
    pieces = []
    remaining = MAX_RESPONSE_BYTES + 1
    started = time.monotonic()
    while remaining:
        chunk = response.read(min(8192, remaining))
        if not chunk:
            break
        pieces.append(chunk)
        remaining -= len(chunk)
        if remaining <= 0 or time.monotonic() - started > timeout:
            raise SafeError("论坛响应过大或读取超时")
    body = b"".join(pieces)
    encoding = response.headers.get_content_charset() or "utf-8"
    try:
        return body.decode(encoding, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


def stop_on_response(status, body, *, account_login=False, ajax=False):
    if status in RESTRICTED_HTTP:
        raise StopService(f"论坛返回 HTTP {status}，请在官网核对登录验证或访问限制")
    if FORUM_CHALLENGE.search(body):
        raise StopService("论坛要求网页验证，请在官网手动完成")
    if (account_login or ajax or len(body) < 4096) and LOGIN_VERIFICATION.search(body):
        raise StopService("论坛要求登录验证或已限制访问，请在官网处理")


class HttpClient:
    def __init__(self, timeout, cookie=None):
        self.timeout = timeout
        self.jar = http.cookiejar.CookieJar()
        for name, value in (cookie or {}).items():
            self.jar.set_cookie(http.cookiejar.Cookie(0, name, value, None, False, "apk.tw",
                False, False, "/", True, True, None, True, None, None, {}, False))
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar), NoRedirect())

    def request(self, url, *, data=None, mutation=False, ajax=False):
        path = approved_url(url)
        login = is_login(path)
        headers = {
            "User-Agent": "Mozilla/5.0 (Qinglong APK.TW task)",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
            "Referer": BASE_URL + "/",
        }
        if ajax:
            headers["X-Requested-With"] = "XMLHttpRequest"
        body = urllib.parse.urlencode(data).encode() if data is not None else None
        if body is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        request = urllib.request.Request(url, data=body, headers=headers, method="POST" if body is not None else "GET")
        try:
            try:
                response = self.opener.open(request, timeout=self.timeout)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                code = response.code
                stop_on_response(code, "")
                if code in REDIRECTS:
                    location = response.headers.get("Location")
                    if not location:
                        raise SafeError("论坛重定向回执缺少目标")
                    moved = urllib.parse.urljoin(url, location)
                    redirected = approved_url(moved)
                    if is_login(redirected):
                        if not login:
                            raise SafeError("本站会话已失效，请手动登录后更新 Cookie")
                        raise StopService("论坛继续要求登录验证，请在官网处理")
                    if code in (307, 308) and (data is not None or mutation):
                        raise SafeError("论坛要求重复提交，本次写入状态待核对")
                    if (data is not None or mutation) and redirected.path in ("/", "/forum.php", "/index.php", "/home.php"):
                        # The caller verifies the result via the fixed account/status route.
                        return "", moved
                    raise SafeError("论坛接口返回重定向，请在官网核对当前地址")
                page = read_page(response, self.timeout)
                stop_on_response(code, page, account_login=login, ajax=ajax)
                if not 200 <= code < 300:
                    raise SafeError(f"论坛返回 HTTP {code}，请核对服务状态")
                if not login and re.search(r"您需要先登[錄录]", page):
                    raise SafeError("论坛登录态无效，请手动登录后更新本人 Cookie")
                final_url = response.geturl()
                approved_url(final_url)
                return page, final_url
        except (urllib.error.URLError, OSError, TimeoutError):
            raise SafeError("网络错误或请求超时，写入结果请在官网核对") from None

    def cookie_keys(self):
        return cookie_keys({cookie.name: cookie.value for cookie in self.jar})


class LoginForm(HTMLParser):
    def __init__(self):
        super().__init__()
        self.token = ""

    def handle_starttag(self, tag, attrs):
        if tag == "input":
            fields = dict(attrs)
            value = fields.get("value", "")
            if fields.get("name") == "formhash" and isinstance(value, str) and re.fullmatch(r"[a-fA-F0-9]{4,32}", value):
                self.token = value


def extract_form_hash(html):
    parser = LoginForm()
    parser.feed(html)
    if parser.token:
        return parser.token
    token = re.search(r"\bformhash=([a-f0-9]{4,32})\b", html, re.I)
    if token:
        return token[1]
    raise SafeError("普通登录表单令牌不可用，请在官网核对页面")


def login_with_password(account, client):
    html, _ = client.request(LOGIN_URL)
    stop_on_response(200, html, account_login=True)
    form = {
        "formhash": extract_form_hash(html), "referer": BASE_URL, "loginfield": "username",
        "username": account.username, "password": account.password, "questionid": "0",
        "answer": "", "cookietime": "2592000",
    }
    receipt, final_url = client.request(LOGIN_POST_URL, data=form, mutation=True)
    stop_on_response(200, receipt, account_login=True)
    if re.search(r"密码错误|密碼錯誤|login_invalid|用户名不存在|用戶名不存在", receipt):
        raise SafeError("用户名或密码未获论坛确认，请在官网核对")
    if (not is_login(approved_url(final_url))
            or any(key in receipt for key in ("欢迎您回来", "歡迎您回來", "succeedhandle_login", "main_succeed"))
            or any(kind == "session" for kind, _ in client.cookie_keys())):
        return
    raise SafeError("论坛登录回执不明确，请手动登录后更新会话")


def verified_identity(html):
    patterns = (
        r'title=["\']訪問我的空間["\']>([^<]+)</a>',
        r'title=["\']访问我的空间["\']>([^<]+)</a>',
        r'id=["\']um["\'][\s\S]{0,400}?>([^<]{1,64})</strong>',
        r'class=["\'][^"\']*vwmy[^"\']*["\'][^>]*>([^<]+)<',
        r'(?:歡迎您回來|欢迎您回来)[，,]\s*([^，,<\s]+)',
    )
    for pattern in patterns:
        match = re.search(pattern, html, re.I)
        if match:
            value = plain_text(match[1])
            if value and len(value) <= 64 and value.isprintable() and "http" not in value.lower():
                return value
    return ""


def verify_login(client):
    page, url = client.request(SESSION_URL)
    if (is_login(approved_url(url)) or "您需要先登錄" in page or "您需要先登录" in page
            or "action=logout" not in page):
        raise SafeError("论坛登录态无效，请手动登录后更新本人 Cookie")
    return verified_identity(page)


def checkin_receipt(html):
    total = re.search(r"累[計计][簽签]到[：:](?:</strong>)?\s*(\d{1,8})\s*次", html)
    streak = re.search(r"[連连][續续][簽签]到[：:](?:</strong>)?\s*(\d{1,8})\s*次", html)
    last = re.search(r"您上次[簽签]到[時时][間间][為为]</strong>\s*[:：]?\s*(\d{4}-\d{1,2}-\d{1,2})", html)
    today = re.search(r"GMT\+8,\s*(\d{4}-\d{1,2}-\d{1,2})", html)
    positive = bool(re.search(r"/source/plugin/dsu_amupper/images/wb\.gif", html))
    if today and last:
        positive = positive or tuple(map(int, today[1].split("-"))) == tuple(map(int, last[1].split("-")))
    return positive, (int(total[1]) if total else None), (int(streak[1]) if streak else None)


def perform_checkin(client):
    page, _ = client.request(FORUM_URL)
    confirmed, total, streak = checkin_receipt(page)
    if confirmed:
        return "alreadyComplete", total, streak
    available = re.search(r'''id=["']my_amupper["'][^>]*\bformhash=([a-f0-9]{4,32})''', page, re.I)
    if not available:
        raise SafeError("未发现可用签到入口或明确已签到回执")
    params = urllib.parse.urlencode({"id": "dsu_amupper:pper", "ajax": 1, "formhash": available[1],
                                    "zjtesttimes": int(time.time() * 1000)}, safe=":")
    client.request(BASE_URL + "/plugin.php?" + params, mutation=True, ajax=True)
    page, _ = client.request(FORUM_URL)
    confirmed, total, streak = checkin_receipt(page)
    if not confirmed:
        raise SafeError("论坛未回读确认今日签到，写入结果请在官网核对")
    return "success", total, streak


def fetch_user_info(client, secrets):
    entries = []
    page, _ = client.request(PROFILE_URL)
    group = re.search(r"用[戶户][組组].*?<a[^>]*ac=usergroup[^>]*>(.*?)</a>", page, re.S)
    if group:
        title = public_label(plain_text(group[1]), secrets)
        if title:
            entries.append("用户组 " + title)
    balance, _ = client.request(CREDITS_URL, ajax=True)
    for cid, label in CREDIT_NAMES.items():
        match = re.search(rf'''id=["']hcredit_{cid}["']>([^<]*)</span>''', balance)
        if match:
            value = plain_text(match[1])
            if re.fullmatch(r"-?\d[\d,]{0,14}(?:\.\d{1,4})?", value):
                entries.append(label + " " + value)
    return "，".join(entries)


def run_account(account, total, timeout, dry, seen, privacy, service_stopped=False):
    begin = time.monotonic()
    label = f"账号 {account.index}/{total}"
    nickname = public_label(account.nickname, privacy)
    if nickname:
        label += " · " + nickname
    log(f"👤 {label} · 凭据模式 {account.mode}")
    outcomes = {}
    known_keys = account.keys
    duplicate = bool(known_keys & seen)
    blocked = duplicate or service_stopped
    restriction = False
    details = []
    client = None
    reason = "同账号配置已覆盖" if duplicate else "前序账号触发服务验证或限流" if service_stopped else ""
    for number, name in enumerate(STEPS, 1):
        tick = time.monotonic()
        tag = f"阶段 {number}/{len(STEPS)} {name}"
        log(f"⏳ {tag} 开始")
        status, message = "skipped", reason
        try:
            if blocked:
                pass
            elif dry:
                message = ("参数与请求计划通过，未发送请求" if number == 1 else "断网预演，未发送请求")
                if number == 1:
                    seen.update(known_keys)
            elif number == 1:
                client = HttpClient(timeout, account.cookie)
                if not account.cookie:
                    login_with_password(account, client)
                status, message = "success", "普通登录回执已校验" if not account.cookie else "已载入本人会话"
            elif number == 2:
                official_id = verify_login(client)
                keys = known_keys | client.cookie_keys()
                if official_id:
                    keys.add(("username", official_id.casefold()))
                if keys & seen:
                    duplicate, blocked, reason = True, True, "确认同一账号，跳过重复签到"
                    message = reason
                else:
                    safe_id = public_label(official_id, privacy)
                    message = f"会话已核验 · 官方账号 {safe_id}" if safe_id else "论坛登录态有效"
                    status = "success"
                seen.update(keys)
            elif number == 3:
                status, days, streak = perform_checkin(client)
                message = "签到成功" if status == "success" else "今日已签到"
                if days is not None:
                    message += f" · 累计 {days} 次"
                if streak is not None:
                    message += f" · 连续 {streak} 次"
            else:
                info = fetch_user_info(client, privacy)
                if info:
                    status, message = "success", info
                else:
                    message = "论坛未返回可解析积分摘要"
        except StopService as error:
            status, message, reason = "failed", str(error), str(error)
            blocked = restriction = True
        except SafeError as error:
            status, message = "failed", str(error)
            blocked, reason = True, "前序阶段失败"
            seen.update(known_keys)
        except Exception:
            status, message = "failed", "请求或回执处理异常"
            blocked, reason = True, "前序阶段失败"
            seen.update(known_keys)
        if status != "skipped" or dry and number == 1 and not blocked:
            details.append(message)
        elapsed = round(time.monotonic() - tick, 3)
        outcomes[name] = {"status": status, "message": message, "seconds": elapsed}
        log(f"{ICONS[status]} {tag} {message} · {elapsed:.3f} 秒")
    counts = {key: sum(value["status"] == key for value in outcomes.values()) for key in ICONS}
    status = ("failure" if counts["failed"] else "skipped" if duplicate or service_stopped else "dry-run" if dry
              else "alreadyComplete" if counts["alreadyComplete"] else "success")
    elapsed = round(time.monotonic() - begin, 3)
    log(f"📊 {label} 总任务 {len(STEPS)} | 成功 {counts['success']} | 已完成 {counts['alreadyComplete']} "
        f"| 跳过 {counts['skipped']} | 失败 {counts['failed']} · {elapsed:.3f} 秒")
    return {"account": account.index, "label": label, "status": status, "steps": outcomes, "stats": counts,
            "elapsedSeconds": elapsed, "serviceRestricted": restriction, "detail": "；".join(details) or reason}


def notify_should_send():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower() or "auto"
    if switch in NO or switch not in YES | {"auto"}:
        return False
    if switch in YES:
        return True
    names = {CATALOG_ID, SCRIPT_NAME, "scripts/apktw.py", "apktw.py", Path(__file__).name,
             "scripts/apktw_checkin.py", "apktw_checkin.py", "candidate.py"}
    selected = re.split(r"[,;\s]+", os.getenv("QINGLONG_NOTIFY_SCRIPTS", "").lower())
    return any(fnmatch.fnmatchcase(name.lower(), selector) for selector in selected for name in names if selector)


def send_notification(title, body):
    if not notify_should_send():
        return "skipped"
    extra = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    try:
        try:
            from notify import send as notify_send
        except ImportError:
            notify_send = None
        if callable(notify_send):
            return "failed" if notify_send(title, body) is False else "sent"
        folders = ([extra] if extra else []) + ["/ql/data/scripts", "/ql/scripts"]
        for folder in folders:
            path = Path(folder) / "notify.py"
            if not path.is_file():
                continue
            spec = importlib.util.spec_from_file_location("ql_notify", path)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                if callable(getattr(module, "send", None)):
                    return "failed" if module.send(title, body) is False else "sent"
    except Exception:
        return "failed"
    return "unavailable"


def main():
    started, started_at = time.monotonic(), timestamp()
    dry = os.getenv("APKTW_DRY_RUN", "").strip().lower() in YES
    mode = "dry-run" if dry else "live"
    log(f"🚀 {SCRIPT_NAME} · 开始时间 {started_at}")
    log(f"🧭 运行模式 {'断网预演' if dry else '实跑'}")
    log("⏳ 配置检查开始")
    tick = time.monotonic()
    results, error, restricted = [], "", False
    try:
        dry, timeout = settings()
        accounts = load_accounts()
        log(f"✅ 配置检查 {len(accounts)} 个账号 · {time.monotonic() - tick:.3f} 秒")
        seen = set()
        privacy = {value for account in accounts for value in account.secrets if value}
        for account in accounts:
            result = run_account(account, len(accounts), timeout, dry, seen, privacy, restricted)
            results.append(result)
            restricted = restricted or result["serviceRestricted"]
    except SafeError as failure:
        error = str(failure)
        log(f"❌ 配置失败 {error} · {time.monotonic() - tick:.3f} 秒")
    except Exception:
        error = "配置或执行初始化异常"
        log(f"❌ {error} · {time.monotonic() - tick:.3f} 秒")
    accounts = {key: sum(result["status"] == key for result in results)
                for key in ("success", "alreadyComplete", "failure", "skipped", "dry-run")}
    complete = accounts["success"] + accounts["alreadyComplete"]
    failed = accounts["failure"]
    status = ("configuration-error" if error else "partial-failure" if failed and complete
              else "failure" if failed else "dry-run" if dry else "success")
    code = 2 if error else 1 if failed else 0
    counts = {key: sum(result["stats"][key] for result in results) for key in ICONS}
    task_details = {name: {key: sum(result["steps"][name]["status"] == key for result in results) for key in ICONS}
                    for name in STEPS}
    body = [f"模式 {mode} · 最终状态 {status}",
            f"账号 {len(results)} · 成功 {accounts['success']} · 已完成 {accounts['alreadyComplete']} "
            f"· 跳过 {accounts['skipped']} · 失败 {failed} · 断网预演 {accounts['dry-run']}"]
    body.extend(f"{name} · 成功 {tally['success']} · 已完成 {tally['alreadyComplete']} "
                f"· 跳过 {tally['skipped']} · 失败 {tally['failed']}" for name, tally in task_details.items())
    body.extend(f"账号 {result['account']} · {result['detail']}" for result in results)
    if error:
        body.append(error)
    footer, _ = random_text(dry_run=dry or bool(error) or restricted, timeout=3)
    tick = time.monotonic()
    log("⏳ 通知汇总开始")
    if dry:
        delivery = "simulated"
    elif error:
        delivery = "skipped"
    else:
        delivery = send_notification(SCRIPT_NAME, "\n".join([*body, footer]))
    log(f"📨 通知 {delivery} · {time.monotonic() - tick:.3f} 秒")
    elapsed = round(time.monotonic() - started, 3)
    finished_at = timestamp()
    log("📊 " + body[1])
    log(f"📊 任务总数 {sum(counts.values())} · 成功 {counts['success']} · 已完成 {counts['alreadyComplete']} "
        f"· 跳过 {counts['skipped']} · 失败 {counts['failed']}")
    log(f"🏁 完成时间 {finished_at} · 总耗时 {elapsed:.3f} 秒")
    label = {"configuration-error": "配置错误", "partial-failure": "部分失败", "failure": "失败",
             "dry-run": "预演完成", "success": "成功"}[status]
    log(f"最终状态：{label}")
    if status == "dry-run":
        log("🔒 DRY_RUN_OK 无网络预演通过")
    summary = {"script": SCRIPT_NAME, "catalogId": CATALOG_ID, "mode": mode, "status": status,
               "accountsTotal": len(results), "accountsSuccess": complete, "accountsFailed": failed,
               "accountStatistics": accounts, "statistics": counts, "task_details": task_details, "results": results,
               "startedAt": started_at, "finishedAt": finished_at, "elapsedMs": round(elapsed * 1000),
               "notify": delivery, "dryRun": dry, "exitCode": code, "configurationError": error}
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
