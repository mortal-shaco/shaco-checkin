#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 老王FIP签到
# cron: 7 10 * * *
# qinglong-notification-tasks: 验证会话与登录,每日签到与结果核验,读取签到统计
# SPDX-License-Identifier: MIT
# 上游 zephyr-xiao/qinglong-script，作者 zephyr_xiao，MIT 许可。
"""老王 FIP 论坛会话状态、免验证签到和统计。"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass, field
from datetime import datetime
import fnmatch
import hashlib
from html import unescape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import random
import re
import stat
import subprocess
import sys
import tempfile
import time
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit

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

TITLE = "老王FIP签到"
CATALOG = "91d3322eb735e2d2"
DEFAULT_BASE_URL = "https://laowangfip372.vip"
LOGIN_PATH = "/member.php?mod=logging&action=login"
FORUM_PATH = "/forum.php"
SIGN_PATH = "/plugin.php?id=k_misign:sign"
CACHE_DIR = Path(__file__).resolve().parent
PROXY_KEYS = ("LWFIP_PROXY", "HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy")
STEPS = ("验证会话与登录", "每日签到与结果核验", "读取签到统计")
ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌"}
VERIFICATION = re.compile(
    r"v2_captcha_form|cf-chl-|challenge-platform|cf-turnstile|"
    r"verify you are human|too many requests|rate[ _-]?limit|access denied|"
    r"(?:請|请)(?:先)?(?:完成|通過|通过|輸入|输入)(?:人機|人机|滑塊|滑块|安全|登入|登录)?(?:驗證|验证)|"
    r"(?:驗證碼|验证码)(?:必填|錯誤|错误|不正確|不正确)|"
    r"操作(?:過於|过于)[頻频]繁|请求过于频繁|請求過於頻繁|訪問受限|访问受限|風控|风控|限流|"
    r"(?:登[錄录]|訪問|访问).{0,6}[頻频]繁|暫時鎖定|暂时锁定|安全[提詢询][問问].{0,10}(?:错误|錯誤|必填)", re.I)
PLAIN_SIGN = re.compile(r"(?:免(?:验证|驗證|验证码|驗證碼)(?:签到|簽到)|"
                        r"(?:签到|簽到)(?:无需|無需)(?:验证|驗證|验证码|驗證碼)|"
                        r"(?:无需|無需)(?:验证码|驗證碼|验证|驗證)(?:即可|可)(?:签到|簽到))")
VERIFICATION_FIELD = re.compile(r"captcha|seccode|seccheck|verification|fingerprint|tn[_-]?code", re.I)
VERIFICATION_MARKERS = {"seccodeverify", "v2_captcha_form", "clicaptcha-submit-info", "tncode"}
NAME = re.compile(r"[A-Za-z0-9_.!#$%&'*+^`|~-]+")
COOKIE_START = re.compile(r"(?:^|;)\s*(?:[A-Za-z0-9_]+_)?(?:auth|saltkey)\s*=", re.I)
INTERRUPT_HTTP = {401, 403, 418, 423, 429, 503}
REDIRECTS = {301, 302, 303, 307, 308}


class SafeError(Exception):
    """Clean error whose message never includes secrets or complete replies."""


class StopService(SafeError):
    pass


class NeedsLogin(SafeError):
    pass


@dataclass
class Account:
    username: str = field(default="", repr=False)
    password: str = field(default="", repr=False)
    cookies: dict = field(default_factory=dict, repr=False)
    error: str = ""

    @property
    def credential_keys(self):
        if self.cookies:
            return cookie_ids(self.cookies)
        digest = hashlib.sha256(self.password.encode("utf-8")).digest()
        return {("login", self.username.casefold(), digest)}


def log(message):
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def enabled(key, default=False):
    value = os.getenv(key, "").strip().lower()
    return default if not value else value in {"1", "true", "yes", "y", "on"}


def integer(key, default, minimum):
    try:
        result = int(os.getenv(key) or default)
    except ValueError:
        raise SafeError(f"{key} 须为整数") from None
    if result < minimum:
        raise SafeError(f"{key} 超出有效范围")
    return result


def config():
    base = (os.getenv("LWFIP_BASE_URL") or DEFAULT_BASE_URL).strip().rstrip("/")
    try:
        parsed = urlsplit(base)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None or parsed.password is not None
                or parsed.query or parsed.fragment or parsed.path or "\\" in base or not all(c.isprintable() for c in base)):
            raise ValueError
        if parsed.port is not None and not 1 <= parsed.port <= 65535:
            raise ValueError
    except ValueError:
        raise SafeError("LWFIP_BASE_URL 须为无凭据、无路径的本人核对过的官方 HTTPS 源站") from None
    proxy = next(((os.environ[key].strip(), key) for key in PROXY_KEYS if os.environ.get(key, "").strip()), ("", ""))
    if enabled("LWFIP_PROXY_REQUIRED") and not proxy[0]:
        raise SafeError("要求代理时须提供 LWFIP_PROXY 或原有青龙全局代理变量")
    return (base, proxy, integer("LWFIP_TIMEOUT", 30, 1), integer("LWFIP_MAX_RETRY", 5, 1),
            integer("LWFIP_RETRY_INTERVAL", 60, 0), enabled("LWFIP_COOKIE_CACHE"))


def valid_pair(name, value):
    return (isinstance(name, str) and NAME.fullmatch(name) and isinstance(value, str)
            and 0 < len(value) <= 32768 and value.isascii() and value.isprintable()
            and ";" not in value and not value.startswith((" ", "\t")))


def parse_cookie(raw):
    label, sep, tail = raw.partition("|")
    if sep and COOKIE_START.search(tail) and not COOKIE_START.search(label):
        raw = tail.strip()
    if raw.lower().startswith("cookie:"):
        raw = raw[7:].strip()
    cookies = {}
    for part in raw.strip(" ;").split(";"):
        name, sep, value = part.strip().partition("=")
        if not sep or name in cookies or not valid_pair(name, value):
            raise SafeError("Cookie 字段格式无效")
        cookies[name] = value
    if not COOKIE_START.search(";".join(f"{name}=" for name in cookies)):
        raise SafeError("Cookie 需要本人论坛 auth 或 saltkey 字段")
    return cookies


def read_accounts():
    accounts = []
    for key in ("LWFIP_ACCOUNTS", "LWFIP_COOKIE"):
        for raw in os.getenv(key, "").replace("\r\n", "\n").split("\n"):
            if not raw.strip():
                continue
            try:
                value = raw.strip()
                username, sep, password = raw.partition("#")
                password_line = (key == "LWFIP_ACCOUNTS" and sep and not any(mark in username for mark in "=;|")
                                 and not value.lower().startswith("cookie:"))
                if not password_line and (key == "LWFIP_COOKIE" or value.lower().startswith("cookie:")
                       or COOKIE_START.search(value) or "|" in value and COOKIE_START.search(value.partition("|")[2])):
                    accounts.append(Account(cookies=parse_cookie(value)))
                else:
                    if not (sep and username.strip() and password and username.isprintable() and password.isprintable()):
                        raise SafeError("账号行需要 用户名#密码 或本人论坛 Cookie")
                    accounts.append(Account(username.strip(), password))
            except SafeError as error:
                accounts.append(Account(error=str(error)))
    return accounts


def cookie_ids(fields):
    found = set()
    if fields:
        payload = json.dumps(sorted(fields.items()), separators=(",", ":")).encode()
        found.add(("cookie", hashlib.sha256(payload).digest()))
    for key, value in fields.items():
        if key.lower() == "auth" or key.lower().endswith("_auth"):
            found.add(("session", hashlib.sha256(value.encode()).digest()))
    return found


def cache_path(base, username):
    digest = hashlib.sha256((base + "\0" + username).encode("utf-8")).hexdigest()[:24]
    return CACHE_DIR / f"cookie_{digest}.json"


def cache_rows(rows, host):
    if not isinstance(rows, list) or not rows or len(rows) > 160:
        return []
    for row in rows:
        if not isinstance(row, dict) or not valid_pair(row.get("name"), row.get("value")):
            return []
        domain, path = row.get("domain") or host, row.get("path") or "/"
        if (not isinstance(domain, str) or domain.lower().lstrip(".") != host.lower()
                or not isinstance(path, str) or not path.startswith("/") or not path.isascii()
                or not path.isprintable() or path.startswith("//")):
            return []
    return rows


def read_cache_file(path, host):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as handle:
            meta = os.fstat(handle.fileno())
            if (not stat.S_ISREG(meta.st_mode) or meta.st_uid != os.geteuid()
                    or meta.st_mode & 0o077):
                raise SafeError("旧会话缓存须为本人所有的私有普通文件，权限 0600")
            raw = handle.read(524289)
        if len(raw) > 524288:
            raise SafeError("旧会话缓存超过安全读取大小")
        rows = cache_rows(json.loads(raw), host)
        if not rows:
            raise SafeError("旧会话缓存字段或源站校验未通过")
        return rows
    except FileNotFoundError:
        return []
    except (OSError, ValueError, UnicodeError, RecursionError):
        raise SafeError("无法安全读取旧会话缓存，请在官网正常登录后更新会话") from None


def read_cache(base, username):
    host = urlsplit(base).hostname
    rows = read_cache_file(cache_path(base, username), host)
    if rows:
        return rows
    legacy = hashlib.sha1(f"{username}|{base}".encode("utf-8")).hexdigest()[:12]
    rows = read_cache_file(CACHE_DIR / f"cookie_{legacy}.json", host)
    # 原上游会自行写入年龄确认标志。迁移会话时不复用该标志。
    return [row for row in rows if row["name"].lower() != "is_agree"]


def save_cache(base, username, cookies):
    rows = [{"name": item.name, "value": item.value, "domain": item.domain, "path": item.path} for item in cookies]
    if not cache_rows(rows, urlsplit(base).hostname):
        return False
    target = cache_path(base, username)
    temp = None
    try:
        if target.is_symlink():
            return False
        fd, temp = tempfile.mkstemp(prefix=".cookie_", dir=target.parent)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(rows, stream, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, target)
        return True
    except OSError:
        return False
    finally:
        if temp and os.path.exists(temp):
            os.unlink(temp)


class ForumPage(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.hidden = 0
        self.signed = False
        self.logout = False
        self.identity = []
        self.identity_active = False
        self.current = None
        self.controls = []
        self.text = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        fields = {key: value or "" for key, value in attrs}
        if tag in ("script", "style", "template"):
            self.hidden += 1
        if self.hidden:
            return
        if tag in ("span", "a", "button") and "btnvisted" in fields.get("class", "").split():
            self.signed = True
        if tag == "a" and "action=logout" in fields.get("href", ""):
            self.logout = True
        if tag == "strong" and "vwmy" in fields.get("class", "").split():
            self.identity_active = True
        if tag == "form" or tag == "a" and self.current is None:
            target = fields.get("action") if tag == "form" else fields.get("href")
            self.current = {"tag": tag, "action": target or "", "method": fields.get("method", "GET").upper(),
                            "inputs": {}, "text": [], "requires_verification": False}
        if self.current is not None:
            if (fields.get("id", "").lower() in VERIFICATION_MARKERS
                    or VERIFICATION_MARKERS.intersection(fields.get("class", "").lower().split())
                    or any(VERIFICATION_FIELD.search(value) for key, value in fields.items() if key.startswith("on"))):
                self.current["requires_verification"] = True
            if tag == "input" and (name := fields.get("name")):
                self.current["inputs"][name] = (fields.get("value", ""), fields.get("type", "text").lower())

    def handle_endtag(self, tag):
        if tag in ("script", "style", "template"):
            self.hidden = max(0, self.hidden - 1)
        if tag == "strong":
            self.identity_active = False
        if self.current and tag == self.current["tag"]:
            self.controls.append(self.current)
            self.current = None

    def handle_data(self, value):
        if not self.hidden:
            self.text.append(value)
            if self.current:
                self.current["text"].append(value)
            if self.identity_active:
                self.identity.append(value)


def reject_verification(html, *, form=False):
    if "is_agree" in html and "agree()" in html:
        raise StopService("论坛要求确认访问条件，请到官方页面手动处理")
    if VERIFICATION.search(html) or "Just a moment..." in html or "window._cf_chl_opt" in html:
        raise StopService("论坛要求验证或限制访问，请到官方页面手动处理")
    if form and re.search(
            r'''(?:<[^>]*\s(?:name|id)\s*=\s*["'](?:seccodeverify|v2_captcha_form)["']|'''
            r'''<[^>]*(?:required|aria-required=["']true["'])[^>]*(?:seccode|captcha)|'''
            r'''\bupdateseccode\s*\(\s*["']|<[^>]*\bdata-sitekey=["'])''', html, re.I):
        raise StopService("论坛表单要求验证，请到官方页面手动处理")


def validate_target(base, url):
    origin, requested = urlsplit(base), urlsplit(url)
    if ((requested.scheme, requested.netloc.lower()) != (origin.scheme, origin.netloc.lower())
            or requested.fragment or requested.path not in ("/", "/index.php", "/member.php", "/forum.php", "/plugin.php")):
        raise StopService("论坛请求或重定向超出同源范围")
    return requested


def login_location(parts):
    args = parse_qs(parts.query)
    return parts.path == "/member.php" and args.get("mod") == ["logging"] and args.get("action") == ["login"]


class Site:
    def __init__(self, requests, base, proxy, timeout, maximum, interval):
        self.lib = requests
        self.base = base
        self.host = urlsplit(base).hostname
        self.timeout = timeout
        self.retries = maximum - 1
        self.interval = interval
        self.debug = enabled("LWFIP_DEBUG")
        self.request_count = 0
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.headers.update({"User-Agent": "Mozilla/5.0 (Qinglong FIP task)",
            "Accept-Language": "zh-CN,zh;q=0.9", "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"})
        if proxy:
            self.session.proxies.update({"http": proxy, "https": proxy})

    def set_cookies(self, rows):
        for item in rows:
            self.session.cookies.set(item["name"], item["value"],
                domain=item.get("domain") or self.host, path=item.get("path") or "/", secure=True)

    def get_cookie_ids(self):
        return cookie_ids({c.name: c.value for c in self.session.cookies})

    def request(self, url, *, method="GET", data=None, headers=None, mutation=False, form=False):
        requested = validate_target(self.base, url)
        while True:
            try:
                return self._request_once(url, requested, method, data, headers, mutation, form)
            except (self.lib.exceptions.ConnectionError, self.lib.exceptions.Timeout) as error:
                if isinstance(error, self.lib.exceptions.SSLError):
                    raise SafeError("论坛 TLS 校验失败，请核对官网域名和证书") from None
                if mutation or method != "GET" or not self.retries:
                    raise SafeError("论坛连接错误或超时，写入结果请到官网核对") from None
                self.retries -= 1
                log(f"⚠️ 只读请求暂时失败，等待 {self.interval} 秒后重试")
                time.sleep(self.interval)
            except self.lib.exceptions.RequestException:
                raise SafeError("论坛 HTTPS 请求失败") from None

    def _request_once(self, url, requested, method, data, headers, mutation, form):
        if self.debug:
            self.request_count += 1
            started = time.monotonic()
            label = f"[请求 {self.request_count}]"
            log(f"🔎 {label} 官网接口 {method} {requested.path} · {'写入' if mutation else '读取'}")
        with self.session.request(method, url, data=data, headers=headers, timeout=self.timeout,
                                  verify=True, allow_redirects=False, stream=True) as response:
            code = response.status_code
            if self.debug:
                log(f"🔎 {label} 官网返回 HTTP {code} · 耗时 {time.monotonic() - started:.3f} 秒")
            if code in INTERRUPT_HTTP:
                raise StopService(f"论坛返回 HTTP {code}，请在官网核对验证或访问限制")
            if code in REDIRECTS:
                location = response.headers.get("Location")
                if not location:
                    raise SafeError("论坛重定向缺少目标")
                target = validate_target(self.base, urljoin(url, location))
                if login_location(target):
                    if login_location(requested):
                        raise StopService("论坛继续要求登录验证，请到官网处理")
                    raise NeedsLogin("论坛会话已失效，请到官网登录后更新 Cookie")
                if mutation and code in (301, 302, 303) and target.path in ("/", "/forum.php", "/index.php", "/plugin.php"):
                    return ""
                raise SafeError("论坛返回重定向，已停止该请求")
            result = bytearray()
            began = time.monotonic()
            for piece in response.iter_content(8192):
                result.extend(piece)
                if len(result) > 2 * 1024 * 1024 or time.monotonic() - began > self.timeout:
                    raise SafeError("论坛响应过大或读取超时")
            try:
                body = result.decode(response.encoding or "utf-8", errors="replace")
            except LookupError:
                body = result.decode("utf-8", errors="replace")
            reject_verification(body, form=form)
            if code in (502, 504):
                raise self.lib.exceptions.ConnectionError()
            if not 200 <= code < 300:
                raise SafeError(f"论坛业务返回 HTTP {code}")
            return body


def check_session(site, secrets):
    body = site.request(site.base + FORUM_PATH)
    secrets = secrets | {item.value for item in site.session.cookies if item.value}
    view = ForumPage(body)
    match = re.search(r"""\bdiscuz_uid\s*=\s*["']([1-9]\d{0,15})["']""", body)
    if not match and not view.logout:
        raise NeedsLogin("未核验到论坛登录态，请在官网登录")
    name = "".join(view.identity).strip()
    phone = any(len(re.findall(r"\d", item)) >= 7
                for item in re.findall(r"(?<!\w)\+?\d[\d(). -]{5,20}\d(?!\w)", name))
    if (name and name.isprintable() and not phone
            and not re.search(r"\b(?:cookie|token|session|deviceid|手机号)\s*[:=：]|[\w.+-]+@[\w.-]+\.[\w-]+", name, re.I)
            and not any(value == name or len(value) >= 4 and value in name for value in secrets)):
        log("👤 官方账号 " + name)
    if match:
        uid = match[1]
        if uid not in secrets:
            log("👤 官方 UID " + uid)
        return {("uid", match[1])}
    return {("username", name.casefold())} if name else set()


def ordinary_login(site, account):
    body = site.request(site.base + LOGIN_PATH, form=True)
    view = ForumPage(body)
    for control in view.controls:
        fields = control["inputs"]
        if not (control["tag"] == "form" and control["method"] == "POST" and
                fields.get("password", ("", ""))[1] == "password" and "username" in fields):
            continue
        route = validate_target(site.base, urljoin(site.base + LOGIN_PATH, control["action"]))
        if not login_location(route):
            continue
        args = parse_qs(route.query)
        loginhash = args.get("loginhash", [""])[0]
        formhash = fields.get("formhash", ("", ""))[0]
        if not (re.fullmatch(r"[A-Za-z0-9]{1,32}", loginhash) and re.fullmatch(r"[a-fA-F0-9]{4,32}", formhash)
                and not control["requires_verification"] and not any(VERIFICATION_FIELD.search(field) for field in fields)):
            continue
        url = site.base + LOGIN_PATH + "&" + urlencode({"loginsubmit": "yes", "loginhash": loginhash, "inajax": 1})
        params = {"formhash": formhash, "referer": site.base + "/./", "username": account.username,
                  "password": account.password, "cookietime": "2592000", "loginfield": "username", "answer": ""}
        headers = {"Referer": site.base + LOGIN_PATH, "X-Requested-With": "XMLHttpRequest"}
        reply = site.request(url, method="POST", data=params, headers=headers, mutation=True, form=True)
        if re.search(r"密码错误|密码不正确|密碼錯誤|用户名不存在|用戶名不存在|用户不存在", reply):
            raise SafeError("论坛未接受本人用户名或密码，请在官网核对")
        return
    raise StopService("论坛未提供可确认无需验证的普通登录表单，请手动登录并更新 Cookie")


def signed(view, *, after_write=False):
    visible = " ".join(view.text)
    if any(text in visible for text in ("签到失败", "未签到成功", "未完成签到", "签到未完成", "签到错误",
                                        "簽到失敗", "未簽到成功", "未完成簽到", "簽到未完成", "簽到錯誤")):
        return False
    hints = ("您今日已签到", "今日已经签到", "今天已经签到", "今日已签到", "今日已簽到", "今日已經簽到", "今天已經簽到")
    if after_write:
        hints += ("签到成功", "签到完成", "簽到成功", "簽到完成")
    return view.signed or any(text in visible for text in hints)


def ordinary_sign_route(site, page):
    for control in page.controls:
        if not PLAIN_SIGN.fullmatch("".join("".join(control["text"]).split())):
            continue
        target = urljoin(site.base + SIGN_PATH, control["action"])
        parts = validate_target(site.base, target)
        args = parse_qs(parts.query, keep_blank_values=True)
        fields = control["inputs"]
        if (parts.path != "/plugin.php" or args.get("id") != ["k_misign:sign"]
                or args.get("operation") != ["qiandao"] or control["method"] not in ("GET", "POST")
                or control["requires_verification"] or any(VERIFICATION_FIELD.search(name) for name in fields)):
            continue
        hashes = args.get("formhash", [fields.get("formhash", ("", ""))[0]])
        if len(hashes) != 1:
            continue
        formhash = hashes[0]
        if not re.fullmatch(r"[a-fA-F0-9]{4,32}", formhash):
            continue
        if set(args) - {"id", "operation", "formhash", "inajax", "ajaxtarget", "handlekey", "format"}:
            continue
        if control["method"] == "GET" and "formhash" not in args:
            target += "&" + urlencode({"formhash": formhash})
        return target, control["method"], ({"formhash": formhash} if control["method"] == "POST" else None)
    raise StopService("论坛未确认当前签到可免验证，请在官方签到页面完成")


def sign_account(site):
    body = site.request(site.base + SIGN_PATH, form=True)
    view = ForumPage(body)
    if signed(view):
        return "already", "今日已签到", body
    url, method, data = ordinary_sign_route(site, view)
    site.request(url, method=method, data=data, mutation=True, form=True)
    receipt = site.request(site.base + SIGN_PATH, form=True)
    if not signed(ForumPage(receipt), after_write=True):
        raise SafeError("论坛未回读确认签到，写入结果请在官网核对")
    return "success", "签到成功", receipt


def sign_stats(html):
    names = {"连续签到": "天", "签到等级": "级", "积分奖励": "分", "总天数": "天"}
    block = re.search(r'''<ul\b[^>]*\sclass=["'](?:[^"']*\s)?countqian[^"']*["'][^>]*>(.*?)</ul>''', html, re.S)
    if not block:
        return ""
    fields = {}
    for row in re.findall(r"<li\b[^>]*>(.*?)</li>", block[1], re.S):
        heading = re.search(r"<h4\b[^>]*>(.*?)</h4>", row, re.S)
        item = "".join(unescape(re.sub(r"<[^>]*>", "", heading[1])).split()) if heading else ""
        if item not in names:
            continue
        tag = re.search(r"<input\b[^>]*hidnum[^>]*>", row)
        value = re.search(r'''\svalue=["']\s*(\d{1,10}(?:\.\d{1,4})?)\s*["']''', tag[0]) if tag else None
        if value:
            fields[item] = value[1]
    return "，".join(f"{item} {fields[item]} {unit}" for item, unit in names.items() if item in fields)


def authenticate(site, account, cache, secrets):
    if account.cookies:
        site.set_cookies([{"name": name, "value": value} for name, value in account.cookies.items()])
        return check_session(site, secrets), "本人 Cookie 会话已核验"
    if cache:
        try:
            cached = read_cache(site.base, account.username)
        except SafeError as error:
            log("⚠️ " + str(error))
            cached = []
        if cached:
            site.set_cookies(cached)
            try:
                identity = check_session(site, secrets | {row["value"] for row in cached})
                return identity, "私有同源缓存会话已核验"
            except NeedsLogin:
                log("⚠️ 私有会话已失效，检查普通登录表单")
                site.session.cookies.clear()
    ordinary_login(site, account)
    identity = check_session(site, secrets)
    if cache:
        stored = save_cache(site.base, account.username, site.session.cookies)
        log("🍪 本次官网会话已保存至私有缓存" if stored else "⚠️ 会话缓存写入未完成")
    return identity, "普通登录已验证"


def account_run(index, total, account, dry, options, seen, restricted, secrets, site_factory=Site):
    start = time.monotonic()
    base, proxy, timeout, maximum, interval, cache = options
    keys = account.credential_keys if not account.error else set()
    username_keys = {("username", account.username.casefold())} if account.username else set()
    duplicate = bool((keys | username_keys) & seen)
    unavailable = restricted or duplicate
    reason = "前序账号遇服务要求验证或限制访问" if restricted else "同一账号已覆盖" if duplicate else ""
    mode = "Cookie 会话" if account.cookies else "普通登录与已授权缓存" if cache else "普通登录"
    print(f"==== 账号 {index}/{total} 开始 ====", flush=True)
    log(f"👤 会话方式：{mode}")
    site, receipt, stopped = None, "", False
    steps = {}
    details = []
    try:
        for step, title in enumerate(STEPS, 1):
            tick = time.monotonic()
            tag = f"[{step}/{len(STEPS)}] {title}"
            log(f"⏳ {tag} 开始")
            status, message = "skipped", reason
            try:
                if unavailable:
                    pass
                elif step == 1 and account.error:
                    raise SafeError(account.error)
                elif dry:
                    if step == 1:
                        seen.update(keys)
                    message = "断网预演通过，未发送请求或访问缓存"
                elif step == 1:
                    try:
                        import requests
                    except ImportError:
                        raise SafeError("缺少 Python requests 依赖") from None
                    site = site_factory(requests, base, proxy[0], timeout, maximum, interval)
                    more, message = authenticate(site, account, cache, secrets)
                    identities = keys | username_keys | more | site.get_cookie_ids()
                    if identities & seen:
                        duplicate = unavailable = True
                        reason = message = "已确认同一账号，跳过重复签到"
                    else:
                        status = "success"
                    seen.update(identities)
                elif step == 2:
                    status, message, receipt = sign_account(site)
                else:
                    info = sign_stats(receipt)
                    status, message = ("success", info) if info else ("skipped", "已核验签到，当前页面未提供统计")
            except StopService as error:
                status, message, reason = "failed", str(error), str(error)
                unavailable = stopped = True
            except SafeError as error:
                status, message = "failed", str(error)
                unavailable, reason = True, "前序阶段失败"
                seen.update(keys)
            except Exception:
                status, message = "failed", "请求或回执处理异常"
                unavailable, reason = True, "前序阶段失败"
                seen.update(keys)
            if status != "skipped" or dry and step == 1 and not unavailable:
                details.append(message)
            elapsed = round(time.monotonic() - tick, 3)
            steps[title] = {"status": status, "message": message, "seconds": elapsed}
            log(f"{ICONS[status]} {tag} {message} · {elapsed:.3f} 秒")
    finally:
        if site is not None:
            site.session.close()
    counts = {key: sum(row["status"] == key for row in steps.values()) for key in ICONS}
    status = ("failure" if counts["failed"] else "skipped" if duplicate or restricted else
              "dry-run" if dry else "already" if counts["already"] else "success")
    elapsed = round(time.monotonic() - start, 3)
    log(f"📊 账号 {index} 总任务 {len(STEPS)} · ✅ 成功 {counts['success']} · ☑️ 已完成 {counts['already']} "
        f"· ⏭️ 跳过 {counts['skipped']} · ❌ 失败 {counts['failed']} · 耗时 {elapsed:.3f} 秒")
    print(f"==== 账号 {index}/{total} 完成 ====", flush=True)
    return {"account": index, "status": status, "steps": steps, "stats": counts,
            "detail": "；".join(details) or reason, "restricted": stopped, "elapsedSeconds": elapsed}


def notify_selected(status):
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in ("0", "false", "no", "off"):
        return False
    if switch in ("1", "true", "yes", "on"):
        return True
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is not None:
        selectors = re.split(r"[,;\s]+", selection.strip())
        names = (CATALOG, Path(__file__).name, "laowangfip_checkin.py",
                 "scripts/laowangfip_checkin.py", "laowangfip_checkin/laowangfip_checkin.py")
        return any(fnmatch.fnmatchcase(name, rule) for rule in selectors for name in names if rule)
    return enabled("LWFIP_NOTIFY", True) and (
        not enabled("LWFIP_NOTIFY_ONLY_FAIL") or status not in ("success", "dry-run"))


def send_summary(status, body, dry):
    if dry:
        return "断网预演，未发送" if notify_selected(status) else "已关闭"
    if not notify_selected(status):
        return "已关闭"
    try:
        api = QLAPI
    except NameError:
        api = None
    if callable(sender := getattr(api, "systemNotify", None)):
        with open(os.devnull, "w") as muted, redirect_stdout(muted), redirect_stderr(muted):
            return "失败" if sender(TITLE, body) is False else "已发送"

    # 隔离执行通知，吞掉插件输出与异常，避免插件泄漏配置，限制最长耗时。
    python_code = '''import importlib, importlib.util, json, sys
p = json.loads(sys.stdin.read())
try:
    api = importlib.import_module("QLAPI")
except (Exception, SystemExit):
    api = None
sender = getattr(api, "systemNotify", None)
if not callable(sender):
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
    except (Exception, SystemExit):
        sender = None
for path in p["files"]:
    if callable(sender):
        break
    try:
        sys.path.insert(0, path.rsplit("/", 1)[0])
        spec = importlib.util.spec_from_file_location("_ql_notify", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sender = getattr(module, "send", None)
    except (Exception, SystemExit):
        pass
if not callable(sender):
    sys.exit(3)
try:
    sent = sender(p["title"], p["body"]) is not False
except (Exception, SystemExit):
    sent = False
sys.exit(0 if sent else 1)
'''
    directories = [Path(value) for value in (os.getenv("QINGLONG_NOTIFY_DIR"), "/ql/data/scripts", "/ql/scripts") if value]
    files = [str(path.resolve()) for folder in directories if (path := folder / "notify.py").is_file()]
    env = os.environ.copy()
    for key in ("LWFIP_ACCOUNTS", "LWFIP_COOKIE", "LWFIP_PROXY"):
        env.pop(key, None)
    payload = {"title": TITLE, "body": body, "files": files}
    try:
        result = subprocess.run([sys.executable, "-c", python_code], input=json.dumps(payload), text=True,
                                env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                timeout=30, check=False)
        if result.returncode != 3:
            return "已发送" if result.returncode == 0 else "失败"
        path = next((str(path.resolve()) for folder in directories
                     if (path := folder / "sendNotify.js").is_file()), "")
        if not path:
            return "不可用"
        javascript = """const fs = require('node:fs');
const p = JSON.parse(fs.readFileSync(0, 'utf8'));
Promise.resolve().then(() => require(p.path).sendNotify(p.title, p.body))
  .then(sent => { if (sent === false) process.exitCode = 1; })
  .catch(() => { process.exitCode = 1; });
"""
        result = subprocess.run(["node", "-e", javascript], input=json.dumps(dict(payload, path=path)),
                                text=True, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                timeout=30, check=False)
        return "已发送" if result.returncode == 0 else "失败"
    except (OSError, subprocess.TimeoutExpired):
        return "不可用或失败"


def progress(processed, total):
    percentage = 100 * processed / total if total else 0
    log(f"📊 账号进度：{processed}/{total} ({percentage:.1f}%)")


def statistics_lines(title, total, counts):
    return [f"{title} · 总数：{total}", f"✅ 成功：{counts['success']}",
            f"☑️ 已完成：{counts['already_complete']}", f"⏭️ 跳过：{counts['skipped']}",
            f"❌ 失败：{counts['failed']}"]


def main(*, site_factory=Site):
    start, started_at = time.monotonic(), datetime.now().astimezone()
    dry = enabled("LWFIP_DRY_RUN")
    print(f"==== {TITLE} 开始 ====", flush=True)
    print(f"开始时间：{started_at:%Y-%m-%d %H:%M:%S}", flush=True)
    print(f"运行模式：{'断网预演' if dry else '正式执行'}", flush=True)
    config_started = time.monotonic()
    results, restricted, error = [], False, ""
    plan, reported = [], -1
    try:
        plan = read_accounts()
    except Exception:
        error = "无法读取账号配置"
    print(f"账号数量：{len(plan)}", flush=True)
    log("⏳ [配置] 开始检查")
    try:
        if error or not plan:
            raise SafeError(error or "请设置 LWFIP_ACCOUNTS 或 LWFIP_COOKIE")
        options = config()
        proxy = options[1]
        route = '代理来源 ' + proxy[1] if proxy[0] else '直连'
        log(f"✅ [配置] 检查通过 · {route} · 耗时 {time.monotonic() - config_started:.3f} 秒")
        secrets = {value for account in plan for value in (account.password, *account.cookies.values()) if value}
        seen = set()
        for index, account in enumerate(plan, 1):
            detail = account_run(index, len(plan), account, dry, options, seen, restricted, secrets, site_factory)
            results.append(detail)
            restricted = restricted or detail["restricted"]
            if index % 10 == 0:
                progress(index, len(plan))
                reported = index
            if index < len(plan) and not dry and not restricted:
                time.sleep(random.uniform(3, 8))
    except SafeError as failure:
        error = str(failure)
        log(f"❌ [配置] {error} · 耗时 {time.monotonic() - config_started:.3f} 秒")
    except KeyboardInterrupt:
        error = "任务已中断"
        log("❌ " + error)
    except Exception:
        error = "配置或运行初始化异常"
        log("❌ " + error)

    if reported != len(results):
        progress(len(results), len(plan))
    accounts = {kind: sum(row["status"] == kind for row in results)
                for kind in ("success", "already", "failure", "skipped", "dry-run")}
    complete, failed = accounts["success"] + accounts["already"], accounts["failure"]
    counts = {key: sum(row["stats"][key] for row in results) for key in ICONS}
    task_outcomes = {"success": "success", "already_complete": "already", "skipped": "skipped", "failed": "failed"}
    tasks = {step: {key: sum(row["steps"][step]["status"] == outcome for row in results)
                    for key, outcome in task_outcomes.items()} for step in STEPS}
    status = ("configuration-error" if error else "partial-failure" if failed and complete
              else "failure" if failed else "dry-run" if dry else "success")
    code = int(bool(error or failed))
    labels = {"configuration-error": "配置错误", "partial-failure": "部分失败",
              "failure": "失败", "dry-run": "断网预演", "success": "成功"}
    account_totals = dict(success=accounts["success"], already_complete=accounts["already"],
                          skipped=accounts["skipped"], failed=failed)
    account_lines = statistics_lines("👥 账号统计", len(results), account_totals)
    if dry:
        account_lines.append(f"🧪 预演通过：{accounts['dry-run']}")
    lines = [*account_lines, f"最终状态：{labels[status]}"]
    lines.extend(f"{step} · 成功 {values['success']} · 已完成 {values['already_complete']} "
                 f"· 跳过 {values['skipped']} · 失败 {values['failed']}"
                 for step, values in tasks.items())
    lines.extend(f"账号 {record['account']} · {record['detail']}" for record in results)
    if error:
        lines.append(error)
    try:
        footer, _ = random_text(dry_run=dry)
    except Exception:
        footer, _ = random_text(dry_run=True)
    try:
        delivery = send_summary(status, "\n".join([*lines, footer]), dry)
    except (Exception, SystemExit):
        delivery = "失败"
    elapsed = round(time.monotonic() - start, 3)
    finished = datetime.now().astimezone()
    if status == "dry-run":
        log("🔒 DRY_RUN_OK 无网络预演通过")
    print("📊 === 汇总统计 ===", flush=True)
    for line in statistics_lines("📋 任务统计", sum(counts.values()),
                                 {key: counts[outcome] for key, outcome in task_outcomes.items()}):
        print(line, flush=True)
    for line in account_lines:
        print(line, flush=True)
    print(f"📢 通知状态：{delivery}", flush=True)
    print(f"⏱️ 总耗时：{elapsed:.3f} 秒", flush=True)
    print(f"完成时间：{finished:%Y-%m-%d %H:%M:%S}", flush=True)
    print(f"最终状态：{labels[status]}", flush=True)
    print(f"==== {TITLE} 完成 ====", flush=True)
    summary = {"status": status, "accounts": len(results), "success": complete, "failed": failed,
               "dryRunAccounts": accounts["dry-run"], "tasks": sum(counts.values()), "passed": counts["success"],
               "already": counts["already"], "skipped": counts["skipped"], "taskFailures": counts["failed"],
               "accountStatistics": accounts, "task_details": tasks, "results": results, "notification": delivery,
               "startedAt": started_at.isoformat(timespec="seconds"), "finishedAt": finished.isoformat(timespec="seconds"),
               "elapsedSeconds": elapsed, "exitCode": code,
               "configurationError": error}
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
