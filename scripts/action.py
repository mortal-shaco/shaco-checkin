#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: CordCloud 每日签到
# cron: 38 8 * * *
# qinglong-notification-tasks: 参数检查,选择站点并登录,提交每日签到,读取流量信息
#
# 来源：yanglbme/cordcloud-action app/action.py（MIT）
# https://github.com/yanglbme/cordcloud-action
# 提交：16b0b61483ac99124b6ea1ced39b4b16d7139a8d
# 合并入口行为参考同仓库 main.py（登录、签到、流量、多站点回退、可选 TOTP）
# 会话兼容来源：hankchn/checkin-cordcloud scripts/checkin.js（MIT）
# https://github.com/hankchn/checkin-cordcloud
# 提交：77749ac19de6413dbd80a9b65ab23eb5e232de8c
# 该输入未附版权声明，以下 MIT 许可证同样适用于合并内容。
#
# The MIT License (MIT)
# Copyright © 2020 <copyright Yang Libin>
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
"""CordCloud 每日签到 - 青龙维护版。

功能清点（相对上游 action.py + main.py）：
- 邮箱与密码登录 CordCloud SSPanel 站点（POST /auth/login）
- 可选两步验证 TOTP 密钥，生成登录验证码
- 多站点主机名依次尝试，网络异常时回退下一站点；账号/密码错误立即停止
- POST /user/checkin 完成每日签到，识别「您似乎已经签到过」为已完成
- 从签到响应 trafficInfo 或用户页 HTML 读取今日已用 / 过去已用 / 剩余流量
- 统一多账号为 CORDCLOUD_ACCOUNTS 每行 邮箱|密码，可选 ||TOTP密钥
- 移除 verify=False、requests 依赖、GitHub Actions toolkit 与凭据/原始响应打印
- 增加 CORDCLOUD_DRY_RUN 断网预演、时间轴日志、青龙通知与 TASK_SUMMARY

新来源使用网页登录或邮箱验证码取得会话，复用会话后执行同一每日签到。
待合并版本的发布计划为每天 10:57，与已发布任务没有不同的活动窗口。
保留网页验证后的 Cookie、同账号密码续登和站点配置。会话仅在内存使用，省去
浏览器资料、验证码抓取、截图、凭据文件和本地签到锁。以平台业务结果确认签到。

CORDCLOUD_ACCOUNTS：每个非空行一个账号，格式 邮箱|密码；启用两步验证时为 邮箱|密码||TOTP密钥。
仅在首个 | 分割邮箱与后续字段；密码中后续单个 | 保留。TOTP 使用 || 引入。
未设置本变量时兼容 CORDCLOUD_EMAIL + CORDCLOUD_PASSWD（可选 CORDCLOUD_SECRET）。
CORDCLOUD_HOST：逗号分隔的官方主机名列表，默认 cordcloud.us,cordcloud.one,cordcloud.biz,c-cloud.xyz。
CORDCLOUD_TIMEOUT：单次 HTTPS 请求超时秒数，默认 15，范围 5..60。
CORDCLOUD_DRY_RUN=1：完全断网预演，只校验配置，不发起网络请求。
每行也可填 JSON 对象，使用本人官网完成验证后的 /user 请求头 Cookie（cookie 字段），
或填写 email 和 password，允许两者同时填写。可选 Base32 密钥 secret 必须与邮箱密码配套。
JSON 账号默认使用 https://cordc.net，允许填写本人账号所属官网根地址 baseUrl 和
站内登录路径 loginPath。需要邮件验证或页面验证时，在官网完成后更新 Cookie。
沿用已发布任务调度 38 8 * * *。不打印密码、Cookie、TOTP 或原始响应。
"""
from __future__ import annotations

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import base64
import asyncio
import builtins
import fnmatch
import hashlib
import hmac
import http.cookiejar
import importlib.util
import inspect
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TITLE = "CordCloud 每日签到"
CATALOG_ID = "acd4b880b9d34d61"
DEFAULT_HOSTS = "cordcloud.us,cordcloud.one,cordcloud.biz,c-cloud.xyz"
DEFAULT_ORIGIN = "https://cordc.net"
DEFAULT_TIMEOUT = 15
MAX_BYTES = 1024 * 1024
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
STATES = ("success", "alreadyComplete", "skipped", "failure")
TASK_NAMES = ("参数检查", "选择站点并登录", "提交每日签到", "读取流量信息")
SUMMARY_STATES = dict(zip(STATES, ("success", "already_complete", "skipped", "failed")))
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
ALREADY_MESSAGE = re.compile(
    r"(?:(?:您|你)?(?:似乎)?(?:今日|今天)?(?:已经签到(?:过)?|已签到(?:过)?|签到过|重复签到)(?:了)?"
    r"(?:[，,]\s*(?:请)?明天再来)?|already\s+(?:checked(?:\s+in)?|signed\s+in)(?:\s+today)?)"
    r"[。.!！]?", re.I,
)
CREDENTIAL_HINTS = (
    "密码错误",
    "邮箱不存在",
    "邮箱或密码",
    "用户不存在",
    "账号不存在",
    "帐号不存在",
    "登录失败",
    "凭证",
    "验证码错误",
    "两步验证",
    "二次验证",
    "2fa",
    "totp",
)
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/145.0.0.0 Safari/537.36"
)
HOST_RE = re.compile(
    r"(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?"
)
COOKIE_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")
LOGIN_FORM = re.compile(r"<input\b[^>]*\btype\s*=\s*(?:[\"']password[\"']|password\b)", re.I)
WEB_CHALLENGE = re.compile(
    r"cf-chl-|challenge-platform|<title>\s*(?:Just a moment|Attention Required|Access Denied)", re.I
)
TRAFFIC_VALUE = re.compile(
    r"[0-9]+(?:\.[0-9]+)?(?:\s*(?:[KMGTPEZY]i?B|[KMGTPEZY]|B|字节))?", re.I
)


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


class SafeError(Exception):
    """只允许固定的脱敏说明进入日志。"""


class CredentialError(SafeError):
    """账号或密码类错误，不应再尝试其他站点。"""


def clock() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def log(text: str) -> None:
    print("[{}] {}".format(time.strftime("%H:%M:%S"), text), flush=True)


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def compact(value: Any, limit: int = 160) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:limit]


def resolve_timeout() -> float:
    raw = env("CORDCLOUD_TIMEOUT")
    if not raw:
        return float(DEFAULT_TIMEOUT)
    try:
        value = float(raw)
    except ValueError as exc:
        raise SafeError("CORDCLOUD_TIMEOUT 须为数字秒数") from exc
    if not math.isfinite(value) or not 5 <= value <= 60:
        raise SafeError("CORDCLOUD_TIMEOUT 须在 5 到 60 秒之间")
    return value


def normalize_host(raw: str) -> str:
    host = raw.strip()
    host = re.sub(r"^https?://", "", host, flags=re.I)
    host = host.split("/", 1)[0].strip().lower()
    if not host or not HOST_RE.fullmatch(host) or "." not in host:
        raise SafeError("CORDCLOUD_HOST 含无效主机名，仅允许官方 HTTPS 域名")
    return host


def resolve_hosts() -> List[str]:
    raw = env("CORDCLOUD_HOST") or DEFAULT_HOSTS
    hosts: List[str] = []
    for part in raw.split(","):
        text = part.strip()
        if not text:
            continue
        hosts.append(normalize_host(text))
    if not hosts:
        raise SafeError("CORDCLOUD_HOST 未提供有效站点")
    # 保序去重
    unique: List[str] = []
    seen = set()
    for item in hosts:
        if item not in seen:
            unique.append(item)
            seen.add(item)
    return unique


def totp_now(secret: str) -> str:
    cleaned = re.sub(r"\s+", "", secret or "").upper()
    if not cleaned:
        raise SafeError("TOTP 密钥为空")
    padding = "=" * ((8 - len(cleaned) % 8) % 8)
    try:
        key = base64.b32decode(cleaned + padding, casefold=True)
    except Exception as exc:
        raise SafeError("TOTP 密钥不是合法 Base32") from exc
    if not key:
        raise SafeError("TOTP 密钥解码后为空")
    counter = int(time.time()) // 30
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (
        ((digest[offset] & 0x7F) << 24)
        | ((digest[offset + 1] & 0xFF) << 16)
        | ((digest[offset + 2] & 0xFF) << 8)
        | (digest[offset + 3] & 0xFF)
    )
    return str(code % 1000000).zfill(6)


def validate_account(email: str, password: str, secret: str = "") -> Dict[str, str]:
    email = email.strip()
    password = password.strip()
    secret = secret.strip()
    if not email or not password:
        raise SafeError("邮箱或密码为空")
    if any(ord(ch) < 32 for ch in email + password + secret):
        raise SafeError("账号行含控制字符")
    if "@" not in email:
        raise SafeError("邮箱格式无效：缺少 @")
    return {"email": email, "password": password, "secret": secret}


def parse_account_line(text: str) -> Dict[str, str]:
    if text.startswith("{"):
        return parse_json_account(text)
    # 仅在首个 | 分割邮箱；可选 TOTP 通过 || 引入，避免密码中的单个 | 被切开。
    if "|" not in text:
        raise SafeError("账号行缺少分隔符；格式为 邮箱|密码 或 邮箱|密码||TOTP密钥")
    email, rest = text.split("|", 1)
    if "||" in rest:
        password, secret = rest.split("||", 1)
        if "||" in secret or "|" in secret:
            raise SafeError("TOTP 密钥不得包含 |；请检查账号行格式")
        return validate_account(email, password, secret)
    return validate_account(email, rest, "")


def https_origin(url: str) -> str:
    if re.search(r"[\s\\]", url) or CONTROL.search(url) or "?" in url or "#" in url:
        raise SafeError("baseUrl 必须为不带路径、查询和凭据的 HTTPS 站点根地址")
    try:
        parts = urllib.parse.urlsplit(url)
        port = parts.port
        hostname = parts.hostname
        if (
            parts.scheme != "https" or not hostname or "@" in parts.netloc
            or parts.path not in ("", "/") or port == 0
        ):
            raise ValueError
        host = "[{}]".format(hostname) if ":" in hostname else hostname.encode("idna").decode("ascii")
        if not host.startswith("[") and not HOST_RE.fullmatch(host):
            raise ValueError
    except (ValueError, UnicodeError):
        raise SafeError("baseUrl 必须为不带路径、查询和凭据的 HTTPS 站点根地址") from None
    return "https://{}{}".format(host, ":{}".format(port) if port not in (None, 443) else "")


def parse_cookie_header(header: str) -> Dict[str, str]:
    cookies: Dict[str, str] = {}
    if CONTROL.search(header):
        raise SafeError("Cookie 含有非法控制字符")
    for item in header.split(";"):
        name, separator, value = item.partition("=")
        name, value = name.strip(), value.strip()
        if not separator or not name:
            continue
        if not COOKIE_NAME.fullmatch(name) or re.search(r"[^\x21-\x7e]", value):
            raise SafeError("Cookie 格式错误")
        cookies[name] = value
    if header.strip() and not cookies:
        raise SafeError("Cookie 格式错误")
    return cookies


def parse_json_account(text: str) -> Dict[str, str]:
    try:
        data = json.loads(text)
    except ValueError:
        raise SafeError("账号行必须为有效 JSON 对象") from None
    fields = ("email", "password", "secret", "cookie", "baseUrl", "loginPath")
    if not isinstance(data, dict) or any(not isinstance(data.get(key, ""), str) for key in fields):
        raise SafeError("账号字段必须为字符串")
    account = {key: data.get(key, "") for key in fields}
    account["email"] = account["email"].strip()
    if not account["cookie"].strip() and not (account["email"] and account["password"]):
        raise SafeError("需要 Cookie 或完整的邮箱和密码")
    if account["secret"] and not (account["email"] and account["password"]):
        raise SafeError("TOTP 密钥必须与邮箱和密码配套")
    origin = https_origin(account["baseUrl"] or DEFAULT_ORIGIN)
    login_path = account["loginPath"] or "/auth/login"
    if not login_path.startswith("/") or login_path.startswith("//") or re.search(r"[?#\\\s]", login_path):
        raise SafeError("loginPath 必须为同站点绝对路径")
    if CONTROL.search(login_path):
        raise SafeError("loginPath 含有非法控制字符")
    account.update(origin=origin, loginPath=urllib.parse.quote(login_path, safe="/%:@!$&'()*+,;="))
    return account


def load_accounts() -> List[Any]:
    raw = env("CORDCLOUD_ACCOUNTS")
    if raw:
        lines = [line.strip() for line in raw.split("\n") if line.strip() and not line.lstrip().startswith("#")]
        if not lines:
            raise SafeError("CORDCLOUD_ACCOUNTS 中没有有效账号行")
        log("凭据来源：CORDCLOUD_ACCOUNTS")
        return lines

    email = env("CORDCLOUD_EMAIL") or env("CC_EMAIL")
    password = env("CORDCLOUD_PASSWD") or env("CC_PASSWD")
    secret = env("CORDCLOUD_SECRET") or env("CC_SECRET")
    if email or password or secret:
        log("凭据来源：CORDCLOUD_EMAIL/CORDCLOUD_PASSWD（兼容模式）")
        return [(email, password, secret)]

    raise SafeError(
        "未配置凭据：请设置 CORDCLOUD_ACCOUNTS（每行邮箱密码或包含 Cookie 的 JSON 对象）；"
        "兼容 CORDCLOUD_EMAIL + CORDCLOUD_PASSWD（可选 CORDCLOUD_SECRET）"
    )


def business_message(payload: Any) -> str:
    if not isinstance(payload, dict):
        return ""
    for key in ("msg", "message", "error", "errorMessage", "detail"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return compact(value)
    return ""


def looks_like_credential_error(message: str) -> bool:
    lowered = message.lower()
    return any(hint.lower() in lowered for hint in CREDENTIAL_HINTS)


def classify_checkin(payload: Any) -> Tuple[str, str]:
    if not isinstance(payload, dict):
        return "failure", "签到响应不是可解析的业务对象"
    message = business_message(payload)
    ret = payload.get("ret")
    if ALREADY_MESSAGE.fullmatch(message) and (ret is None or type(ret) in (int, float) and ret in (0, 1)):
        return "alreadyComplete", "今日已签到"
    if type(ret) in (int, float) and ret == 1:
        reward = re.search(
            r"获得\s*(?:了\s*)?([0-9]+(?:\.[0-9]+)?\s*(?:[KMGTPEZY]i?B|B|字节))\s*(?:流量)?",
            message, re.I,
        )
        return "success", "签到成功 · 获得流量 {}".format(reward.group(1)) if reward else "签到成功"
    if message:
        return "failure", "签到业务失败"
    return "failure", "签到业务失败（缺少可核实成功字段）"


def parse_traffic_from_html(html: str) -> Optional[Dict[str, str]]:
    today = re.search(
        r'<span class="traffic-info">今日已用</span>.*?'
        r'<code class="card-tag tag-red">(.*?)</code>',
        html,
        re.S,
    )
    total = re.search(
        r'<span class="traffic-info">过去已用</span>.*?'
        r'<code class="card-tag tag-orange">(.*?)</code>',
        html,
        re.S,
    )
    rest = re.search(
        r'<span class="traffic-info">剩余流量</span>.*?'
        r'<code class="card-tag tag-green"[^>]*>(.*?)</code>',
        html,
        re.S,
    )
    if today and total and rest:
        return safe_traffic(today.group(1), total.group(1), rest.group(1))
    return None


def traffic_from_payload(payload: Any) -> Optional[Dict[str, str]]:
    if not isinstance(payload, dict):
        return None
    info = payload.get("trafficInfo")
    if not isinstance(info, dict):
        return None
    today = info.get("todayUsedTraffic")
    last = info.get("lastUsedTraffic")
    unused = info.get("unUsedTraffic")
    return safe_traffic(today, last, unused)


def safe_traffic(today: Any, last: Any, unused: Any) -> Optional[Dict[str, str]]:
    values = []
    for value in (today, last, unused):
        if type(value) not in (str, int, float):
            return None
        display = re.sub(r"\s+", " ", str(value)).strip()
        if len(display) > 40 or not TRAFFIC_VALUE.fullmatch(display):
            return None
        values.append(display)
    return dict(zip(("todayUsedTraffic", "lastUsedTraffic", "unUsedTraffic"), values))


def format_traffic(info: Dict[str, str]) -> str:
    return "今日已用 {}，过去已用 {}，剩余流量 {}".format(
        info["todayUsedTraffic"],
        info["lastUsedTraffic"],
        info["unUsedTraffic"],
    )


class AccountRunner:
    def __init__(self, number: int) -> None:
        self.number = number
        self.started = time.monotonic()
        self.stats = dict.fromkeys(STATES, 0)
        self.status = "failure"
        self.identities = set()
        self.results: Dict[str, Tuple[str, str]] = {}
        self.duration = 0.0

    def display(self) -> str:
        return str(self.number)

    def show_identity(self, payload: Any, account: Dict[str, str], client: CordClient) -> None:
        if not isinstance(payload, dict):
            return
        nodes = [payload]
        for key in ("data", "user", "account"):
            if isinstance(payload.get(key), dict):
                nodes.append(payload[key])
        if isinstance(payload.get("data"), dict) and isinstance(payload["data"].get("user"), dict):
            nodes.append(payload["data"]["user"])
        sensitive = [account.get(key, "") for key in ("email", "password", "secret", "cookie")]
        sensitive.extend(parse_cookie_header(account.get("cookie", "")).values())
        sensitive.extend(cookie.value for cookie in client.jar)
        for node in nodes:
            sensitive.extend(
                value for key, value in node.items()
                if isinstance(value, str)
                and re.search(r"cookie|token|session|phone|mobile|device|password|passwd|secret|sign(?:ature)?$|email", key, re.I)
            )
        for node in nodes:
            for key in ("nickname", "username", "displayName", "display_name", "publicUid", "public_uid", "uid"):
                value = node.get(key)
                if type(value) not in (str, int):
                    continue
                identity = str(value)
                if not identity.strip() or len(identity) > 160 or CONTROL.search(identity):
                    continue
                if re.search(r"[^\s@]+@[^\s@]+\.[^\s@]+", identity):
                    continue
                if re.search(r"(?<!\d)1[3-9](?:[ -]?\d){9}(?!\d)|^\+[\d ()-]{9,}$", identity):
                    continue
                if any(secret and (identity == secret or (len(secret) >= 4 and secret in identity)) for secret in sensitive):
                    continue
                if identity not in self.identities:
                    log("账号 {} 官方账号身份：{}".format(self.number, identity))
                    self.identities.add(identity)
                return

    def stage(self, number: int, name: str, operation):
        started = time.monotonic()
        log("账号 {} · 阶段 {} {}：开始".format(self.display(), number, name))
        state, detail = "failure", "操作未完成"
        try:
            state, detail, result = operation()
            return result
        except SafeError as error:
            detail = str(error)
            raise
        except Exception:
            detail = "内部处理失败，已抑制异常详情"
            raise SafeError(detail) from None
        finally:
            self.stats[state] += 1
            self.results[name] = state, detail
            log(
                "账号 {} · 阶段 {} {}：{} {}（{:.2f}秒）".format(
                    self.display(),
                    number,
                    name,
                    ICONS.get(state, ICONS["failure"]),
                    detail,
                    time.monotonic() - started,
                )
            )

    def skip(self, number: int, name: str, reason: str) -> None:
        self.stage(number, name, lambda: ("skipped", reason, None))

    def finish(self) -> None:
        self.duration = time.monotonic() - self.started
        log(
            "账号 {} 统计：总任务 {}，成功 {}，已完成 {}，跳过 {}，失败 {}，耗时 {:.2f}秒；状态 {}".format(
                self.display(),
                sum(self.stats.values()),
                self.stats["success"],
                self.stats["alreadyComplete"],
                self.stats["skipped"],
                self.stats["failure"],
                self.duration,
                self.status,
            )
        )


class SameOriginRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, origin: str, json_api: bool) -> None:
        self.origin = origin
        self.json_api = json_api
        if json_api:
            self.max_redirections = 3

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parts = urllib.parse.urlsplit(newurl)
        target_origin = https_origin("{}://{}".format(parts.scheme, parts.netloc))
        if target_origin != self.origin:
            raise SafeError("拒绝跨站点重定向")
        if self.json_api and req.get_method() != "GET":
            raise SafeError("写请求发生重定向，请在网页检查登录或验证状态")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class CordClient:
    def __init__(self, origin: str, timeout: float, *, json_api=False, cookie_header="") -> None:
        self.origin = origin
        self.timeout = timeout
        self.json_api = json_api
        self.jar = http.cookiejar.CookieJar()
        _host, cookie_domain = http.cookiejar.eff_request_host(urllib.request.Request(origin))
        for name, value in parse_cookie_header(cookie_header).items():
            self.jar.set_cookie(http.cookiejar.Cookie(
                version=0, name=name, value=value, port=None, port_specified=False,
                domain=cookie_domain, domain_specified=False, domain_initial_dot=False,
                path="/", path_specified=True, secure=True, expires=None, discard=True,
                comment=None, comment_url=None, rest={},
            ))
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar),
            urllib.request.ProxyHandler({}),
            SameOriginRedirect(origin, json_api),
        )

    def url(self, path: str) -> str:
        return "{}/{}".format(self.origin, path.lstrip("/"))

    def _headers(self, referer: str, ajax: bool = False) -> Dict[str, str]:
        headers = {
            "User-Agent": UA,
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Origin": self.origin,
            "Referer": referer,
        }
        if self.json_api:
            headers.update({
                "User-Agent": "CordCloud-Qinglong/1.0",
                "Accept": "application/json, text/html",
                "Accept-Encoding": "identity",
                "X-Requested-With": "XMLHttpRequest",
            })
            if ajax:
                headers["Content-Type"] = "application/json"
            return headers
        if ajax:
            headers["Accept"] = "application/json, text/javascript, */*; q=0.01"
            headers["X-Requested-With"] = "XMLHttpRequest"
            headers["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
        else:
            headers["Accept"] = (
                "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
            )
        return headers

    def request(
        self,
        path: str,
        *,
        method: str = "GET",
        form: Optional[Dict[str, str]] = None,
        ajax: bool = False,
        referer: Optional[str] = None,
    ) -> Tuple[int, bytes, str]:
        body = None
        if form is not None:
            if self.json_api:
                body = json.dumps(form, ensure_ascii=True).encode("utf-8")
            else:
                body = urllib.parse.urlencode(form).encode("utf-8")
        request = urllib.request.Request(
            self.url(path),
            data=body,
            headers=self._headers(
                referer or self.url("user"),
                ajax=ajax or form is not None,
            ),
            method=method.upper(),
        )
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                status = getattr(response, "status", 200)
                raw = response.read(MAX_BYTES + 1)
                final_url = response.geturl()
        except urllib.error.HTTPError as error:
            status = error.code
            final_url = error.geturl()
            try:
                raw = error.read(MAX_BYTES + 1)
            except Exception:
                raw = b""
            finally:
                error.close()
        except SafeError:
            raise
        except Exception as exc:
            raise SafeError("网络、超时或连接失败") from exc
        if len(raw) > MAX_BYTES:
            raise SafeError("响应超过大小限制")
        return status, raw, final_url

    def request_json(
        self,
        path: str,
        *,
        method: str = "POST",
        form: Optional[Dict[str, str]] = None,
        referer: Optional[str] = None,
    ) -> Tuple[int, Any]:
        status, raw, _url = self.request(
            path, method=method, form=form if self.json_api else (form or {}), ajax=True, referer=referer
        )
        if not raw or not 200 <= status < 300:
            return status, None
        try:
            return status, json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeError) as exc:
            raise SafeError("响应不是合法 JSON") from exc


def do_login(client: CordClient, account: Dict[str, str]) -> Dict[str, Any]:
    secret = account["secret"]
    code = totp_now(secret) if secret else ""
    path = account.get("loginPath", "/auth/login")
    form = {"email": account["email"], "passwd": account["password"]}
    if client.json_api:
        form["remember_me"] = "on"
        if code:
            form["code"] = code
    else:
        form["code"] = code
    status, result = client.request_json(
        path, form=form, referer=client.url("user" if client.json_api else path),
    )
    if status in (401, 403):
        raise CredentialError("登录凭据无效或没有访问权限")
    if not (200 <= status < 300 if client.json_api else status == 200):
        raise SafeError("登录请求失败（HTTP {}）".format(status))
    if not isinstance(result, dict):
        raise SafeError("登录响应无法解析")
    message = business_message(result)
    ret = result.get("ret")
    if type(ret) in (int, float) and ret == 1:
        return result
    if looks_like_credential_error(message) or ret == 0:
        raise CredentialError("登录业务失败（账号、密码或两步验证可能无效）")
    raise SafeError("登录业务失败")


def do_checkin(client: CordClient) -> Tuple[str, str, Dict[str, Any]]:
    status, result = client.request_json(
        "user/checkin",
        method="POST",
        referer=client.url("user"),
    )
    if status in (401, 403):
        raise CredentialError("签到凭据无效或会话已过期")
    if not (200 <= status < 300 if client.json_api else status == 200):
        raise SafeError("签到请求失败（HTTP {}）".format(status))
    if client.json_api:
        code = result.get("ret") if isinstance(result, dict) else None
        if type(code) not in (int, float) or code not in (0, 1):
            raise SafeError("签到响应缺少可核实的业务码")
    state, detail = classify_checkin(result)
    if state == "failure":
        raise SafeError(detail)
    return state, detail, result


def do_traffic_page(client: CordClient) -> Dict[str, str]:
    status, raw, _url = client.request("user", method="GET", referer=client.url("user"))
    if status in (401, 403):
        raise CredentialError("用户页凭据无效或会话已过期")
    if status != 200:
        raise SafeError("用户页请求失败（HTTP {}）".format(status))
    try:
        html = raw.decode("utf-8", errors="replace")
    except Exception as exc:
        raise SafeError("用户页解码失败") from exc
    info = parse_traffic_from_html(html)
    if not info:
        raise SafeError("用户页未解析到流量信息")
    return info


def inspect_session(client: CordClient) -> Tuple[bool, Any, Optional[Dict[str, str]]]:
    status, raw, url = client.request("user")
    path = urllib.parse.urlsplit(url).path
    text = raw.decode("utf-8", errors="replace").strip()
    if text.startswith("<") and WEB_CHALLENGE.search(text):
        raise SafeError("用户页要求网页验证，请完成验证后更新 Cookie")
    if status in (401, 403) or path == "/auth" or path.startswith("/auth/"):
        return False, None, None
    if not 200 <= status < 300:
        raise SafeError("用户页请求失败（HTTP {}）".format(status))
    if not re.match(r"^/user(?:/|$)", path):
        return False, None, None
    if LOGIN_FORM.search(text):
        return False, None, None
    if text.startswith("{"):
        try:
            payload = json.loads(text)
        except ValueError:
            raise SafeError("用户页响应格式异常") from None
        if not isinstance(payload, dict):
            raise SafeError("用户页响应格式异常")
        ret = payload.get("ret")
        if ret in (0, 401, 403):
            return False, None, None
        traffic = traffic_from_payload(payload)
        if (type(ret) in (int, float) and ret == 1) or traffic:
            return True, payload, traffic
        if ret is None and any(
            type(node.get(key)) in (str, int)
            for node in (payload, payload.get("data"), payload.get("user")) if isinstance(node, dict)
            for key in ("nickname", "username", "displayName", "display_name", "publicUid", "public_uid", "uid")
        ):
            return True, payload, traffic
        raise SafeError("用户页缺少已登录的业务状态，请在官网核实会话")
    if not text.startswith("<"):
        raise SafeError("无法核实用户页，若需要网页验证请更新 Cookie")
    traffic = parse_traffic_from_html(text)
    if not traffic and not re.search(r"\bcheckin-btn\b|/user/checkin\b|/user/logout\b|/auth/logout\b", text, re.I):
        raise SafeError("用户页缺少已登录的业务状态，请在官网核实会话")
    return True, None, traffic


def run_account(
    runner: AccountRunner,
    entry: Any,
    hosts: List[str],
    timeout: float,
    dry_run: bool,
) -> None:
    def parameter_check():
        if isinstance(entry, str):
            account = parse_account_line(entry)
        else:
            email, password, secret = entry
            if not email or not password:
                raise SafeError("兼容凭据不完整，请同时配置登录邮箱和密码")
            if "|" in email:
                raise SafeError("兼容凭据的邮箱不应包含字段分隔符")
            account = validate_account(email, password, secret)
        if account["secret"]:
            totp_now(account["secret"])
        parse_cookie_header(account.get("cookie", ""))
        return "success", "凭据本地格式检查通过，内容不输出", account

    account = runner.stage(1, TASK_NAMES[0], parameter_check)
    if dry_run:
        for number, name in enumerate(TASK_NAMES[1:], 2):
            runner.skip(number, name, "断网预演，未发送请求")
        runner.status = "dry-run"
        log("账号 {}：断网预演通过，未验证真实凭据或业务结果".format(runner.display()))
        return

    structured = "origin" in account

    def login_and_prepare():
        if structured:
            origin = account["origin"]
            cookie = account["cookie"]
            client = CordClient(origin, timeout, json_api=True, cookie_header=cookie)
            valid, payload, traffic = inspect_session(client)
            if valid:
                runner.show_identity(payload, account, client)
                return "success", "用户页已核实登录会话", (client, traffic)
            if not (account["email"] and account["password"]):
                raise CredentialError("会话失效，请在官网完成验证后更新 Cookie")
            log("账号 {}：会话失效，尝试同账号邮箱密码登录".format(runner.display()))
            if cookie.strip():
                client = CordClient(origin, timeout, json_api=True)
            login_payload = do_login(client, account)
            valid, payload, traffic = inspect_session(client)
            if not valid:
                raise CredentialError("登录后会话验证失败，请在官网完成验证后更新 Cookie")
            runner.show_identity(login_payload, account, client)
            runner.show_identity(payload, account, client)
            return "success", "邮箱密码登录成功，用户页已核实会话", (client, traffic)

        last_error = "全部站点均失败"
        for host in hosts:
            log("账号 {}：尝试站点 {}".format(runner.display(), host))
            client = CordClient("https://" + host, timeout)
            try:
                payload = do_login(client, account)
                runner.show_identity(payload, account, client)
                return "success", "登录成功（{}）".format(host), (client, None)
            except CredentialError as error:
                raise CredentialError("{}（站点 {}）".format(error, host)) from error
            except SafeError as error:
                last_error = "{}（站点 {}）".format(error, host)
                log("账号 {}：{}，尝试下一站点".format(runner.display(), last_error))
        raise SafeError(last_error)

    client, session_traffic = runner.stage(2, TASK_NAMES[1], login_and_prepare)

    def checkin_stage():
        state, detail, payload = do_checkin(client)
        runner.show_identity(payload, account, client)
        return state, detail, (state, traffic_from_payload(payload))

    checkin_state, checkin_traffic = runner.stage(3, TASK_NAMES[2], checkin_stage)

    def traffic_stage():
        try:
            if checkin_traffic:
                info = checkin_traffic
            elif structured:
                valid, payload, current_traffic = inspect_session(client)
                if not valid:
                    raise SafeError("流量查询的会话已失效")
                runner.show_identity(payload, account, client)
                info = current_traffic
            else:
                info = do_traffic_page(client)
        except SafeError as error:
            if not structured:
                return "failure", "流量信息查询失败（{}）".format(error), None
            info = None
        if info:
            return "success", format_traffic(info), None
        if session_traffic:
            return "success", "签到前用户页记录 · " + format_traffic(session_traffic), None
        return "skipped", "签到已确认，未取得可核实的流量数据", None

    runner.stage(4, TASK_NAMES[3], traffic_stage)
    if not runner.stats["failure"]:
        runner.status = checkin_state


def notification_enabled() -> Tuple[bool, str]:
    switch = env("QINGLONG_NOTIFY", "auto").lower() or "auto"
    if switch in FALSE_VALUES:
        return False, "全局通知已关闭"
    if switch not in TRUE_VALUES | {"auto"}:
        return False, "通知开关无效，仅允许 auto 或布尔值"
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return (True, "全局通知已启用") if switch in TRUE_VALUES else (False, "未设置通知名单")
    selectors = re.split(r"[,;\s]+", env("QINGLONG_NOTIFY_SCRIPTS").lower())
    script = Path(__file__).resolve()
    identities = {
        CATALOG_ID, "1007059beed08b37", script.name.lower(), "candidate.py",
        "scripts/action.py", "action.py", "scripts/cordcloud_checkin.py", "cordcloud_checkin.py",
        "cordcloud_checkin", "scripts/checkin.js", "checkin.js", "scripts/task_1007059b.js", "task_1007059b.js",
    }
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            relative = script.relative_to(root).as_posix().lower()
            identities.update((relative, "scripts/" + relative))
        except ValueError:
            pass
    enabled = any(
        selector
        and any(fnmatch.fnmatchcase(identity, selector) for identity in identities)
        for selector in selectors
    )
    return enabled, "已匹配通知选择列表" if enabled else "默认仅通知名单内脚本，本任务未被选择"


def deliver_notification(sender, adapter: str, body: str) -> str:
    outcome: List[bool] = []

    async def await_delivery(value):
        return await value

    def deliver() -> None:
        try:
            value = sender(TITLE, body)
            if inspect.isawaitable(value):
                value = asyncio.run(await_delivery(value))
            outcome.append(value is not False)
        except Exception:
            outcome.append(False)

    worker = threading.Thread(target=deliver, daemon=True)
    worker.start()
    worker.join(20)
    if outcome and outcome[0]:
        log("通知：✅ 脱敏总结已交给青龙 " + adapter)
        return "sent"
    log("通知：⚠️ 投递失败或超时，保留业务退出码")
    return "unavailable-or-failed"


def notify(body: str, no_network: bool) -> str:
    enabled, reason = notification_enabled()
    if not enabled:
        log("通知：⏭️ " + reason)
        return "disabled"
    if no_network:
        log("通知：⏭️ 断网预演禁止执行可能联网的通知模块；摘要已生成")
        return "dry-run-skipped"
    api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    if api is None:
        try:
            api = importlib.import_module("QLAPI")
        except ImportError:
            pass
    api_send = getattr(api, "systemNotify", None)
    if callable(api_send):
        return deliver_notification(api_send, "QLAPI.systemNotify", body)
    paths: List[Path] = []
    directory = env("QINGLONG_NOTIFY_DIR")
    if directory:
        paths.append(Path(directory).expanduser() / "notify.py")
    paths.extend(
        [
            Path("/ql/data/scripts/notify.py"),
            Path("/ql/scripts/notify.py"),
        ]
    )
    try:
        sender = None
        try:
            import notify as imported  # type: ignore

            sender = getattr(imported, "send", None)
        except Exception:
            pass
        if not callable(sender):
            for path in paths:
                if path.is_file():
                    spec = importlib.util.spec_from_file_location(
                        "qinglong_notify", path
                    )
                    if spec is None or spec.loader is None:
                        continue
                    candidate = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(candidate)
                    sender = getattr(candidate, "send", None)
                    if callable(sender):
                        break
        if callable(sender):
            return deliver_notification(sender, "notify.py", body)
        node = shutil.which("node")
        if node:
            for path in paths:
                js_path = path.with_name("sendNotify.js")
                if not js_path.is_file():
                    continue
                result = subprocess.run(
                    [
                        node,
                        "-e",
                        "Promise.resolve(require(process.argv[1]).sendNotify("
                        "process.argv[2],process.argv[3])).catch(()=>process.exit(1))",
                        str(js_path),
                        TITLE,
                        body,
                    ],
                    timeout=20,
                    capture_output=True,
                    check=False,
                )
                if result.returncode == 0:
                    log("通知：✅ 脱敏总结已交给青龙 sendNotify.js")
                    return "sent"
                log("通知：⚠️ 投递失败，保留业务退出码")
                return "unavailable-or-failed"
        log("通知：⚠️ 青龙适配器不可用；保留业务退出码")
        return "unavailable-or-failed"
    except Exception:
        log("通知：⚠️ 适配器发现或调用失败；保留业务退出码")
        return "unavailable-or-failed"


def main() -> int:
    started = time.monotonic()
    started_at = clock()
    dry_setting = env("CORDCLOUD_DRY_RUN", "0").lower()
    dry_run = dry_setting in TRUE_VALUES
    valid_dry_setting = dry_setting in TRUE_VALUES | FALSE_VALUES | {""}
    accounts_data: List[Any] = []
    timeout = float(DEFAULT_TIMEOUT)
    hosts = [normalize_host(item) for item in DEFAULT_HOSTS.split(",") if item.strip()]
    config_error: Optional[str] = None

    log("========== {} ==========".format(TITLE))
    log(
        "开始时间：{}；运行模式：{}；账号数：待解析".format(
            started_at, "断网预演" if dry_run else "真实执行"
        )
    )

    try:
        if not valid_dry_setting:
            raise SafeError("CORDCLOUD_DRY_RUN 配置无效，停止执行")
        if "--init" in sys.argv[1:]:
            raise SafeError("请在官网完成登录验证，并配置账号变量")
        accounts_data = load_accounts()
        timeout = resolve_timeout()
        hosts = resolve_hosts()
        log(
            "运行模式：{}；账号数：{}；请求超时：{}秒；站点：{}".format(
                "断网预演" if dry_run else "真实执行",
                len(accounts_data),
                int(timeout) if timeout.is_integer() else timeout,
                ",".join(hosts),
            )
        )
    except SafeError as error:
        config_error = str(error)
        log("阶段 0 参数配置：❌ {}；账号数 {}；耗时 {:.2f}秒".format(
            config_error, len(accounts_data), time.monotonic() - started,
        ))

    accounts: List[AccountRunner] = []
    if config_error is None:
        for number, item in enumerate(accounts_data, 1):
            runner = AccountRunner(number)
            accounts.append(runner)
            try:
                run_account(
                    runner,
                    item,
                    hosts,
                    timeout,
                    dry_run,
                )
            except SafeError:
                runner.status = "failure"
            except Exception:
                runner.status = "failure"
                log("账号 {}：❌ 未预期的本地错误，详情已抑制".format(number))
            finally:
                for stage_number, name in enumerate(TASK_NAMES, 1):
                    if name not in runner.results:
                        runner.skip(stage_number, name, "前置阶段未通过")
                runner.finish()
            if not dry_run and number != len(accounts_data):
                time.sleep(1)

    account_total = len(accounts_data)
    counts = {
        "success": sum(1 for item in accounts if item.status == "success"),
        "alreadyComplete": sum(
            1 for item in accounts if item.status == "alreadyComplete"
        ),
        "failure": sum(1 for item in accounts if item.status == "failure"),
        "dry-run": sum(1 for item in accounts if item.status == "dry-run"),
    }
    succeeded = counts["success"] + counts["alreadyComplete"]
    failed = account_total if config_error else counts["failure"]
    exit_code = 1 if config_error or failed else 0
    invalid_accounts = sum(item.results[TASK_NAMES[0]][0] == "failure" for item in accounts)
    has_config_error = bool(config_error or invalid_accounts)
    if config_error or (account_total > 0 and invalid_accounts == account_total):
        status = "configuration-error"
    elif failed and (succeeded or counts["dry-run"]):
        status = "partial-failure"
    elif failed:
        status = "failure"
    elif dry_run:
        status = "dry-run"
    else:
        status = "success"
    tasks = {key: sum(item.stats[key] for item in accounts) for key in STATES}
    task_details = {
        name: {label: sum(item.results[name][0] == state for item in accounts)
               for state, label in SUMMARY_STATES.items()}
        for name in TASK_NAMES
    }
    body_lines = ["账号 {}，成功 {}（已完成 {}），失败 {}，预演 {}。".format(
        account_total, succeeded, counts["alreadyComplete"], failed, counts["dry-run"],
    )]
    if config_error:
        body_lines.append("配置错误 · " + config_error)
    for name, details in task_details.items():
        body_lines.append("{} · 成功 {}，已完成 {}，跳过 {}，失败 {}".format(name, *details.values()))
    for item in accounts:
        safe_results = [description for name, (state, description) in item.results.items()
                        if state == "failure" or (name in TASK_NAMES[2:] and state != "skipped")]
        if safe_results:
            body_lines.append("账号 {} · {}".format(item.number, "；".join(safe_results)))
    body = "\n".join(body_lines)
    log("阶段 5 通知：开始")
    notification_started = time.monotonic()
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        notification = notify((body + "\n" + _ql_run_footer), dry_run or not valid_dry_setting)
    except Exception:
        notification = "unavailable-or-failed"
        log("通知：⚠️ 适配器发现或调用失败；保留业务退出码")
    log("阶段 5 通知：结束（{:.2f}秒）".format(time.monotonic() - notification_started))
    finished_at = clock()
    elapsed = round(time.monotonic() - started, 2)
    log("--------------------------------------------------------")
    log(
        "任务统计：账号 {}，成功 {}（含已完成 {}），失败 {}，预演 {}".format(
            account_total,
            succeeded,
            counts["alreadyComplete"],
            failed,
            counts["dry-run"],
        )
    )
    log(
        "子任务统计：总数 {}，成功 {}，已完成 {}，跳过 {}，失败 {}".format(
            sum(tasks.values()),
            tasks["success"],
            tasks["alreadyComplete"],
            tasks["skipped"],
            tasks["failure"],
        )
    )
    for summary_line in body_lines[1:]:
        log(summary_line)
    log(
        "完成时间：{}；总耗时 {:.2f}秒；通知状态 {}；最终状态 {}".format(
            finished_at, elapsed, notification, status
        )
    )
    final_label = {
        "success": "SUCCESS",
        "partial-failure": "PARTIAL_FAILURE",
        "failure": "FAILURE",
        "configuration-error": "CONFIG_ERROR",
        "dry-run": "DRY-RUN",
    }.get(status, status.upper())
    log("最终状态：{}".format(final_label))
    if dry_run and exit_code == 0:
        print("DRY_RUN_OK", flush=True)
    print(
        "TASK_SUMMARY="
        + json.dumps(
            {
                "task": TITLE,
                "catalogId": CATALOG_ID,
                "mode": "dry-run" if dry_run else "live",
                "status": status,
                "accounts": account_total,
                "success": succeeded,
                "alreadyComplete": counts["alreadyComplete"],
                "failure": failed,
                "dryRun": counts["dry-run"],
                "configurationError": has_config_error,
                "tasks": tasks,
                "task_details": task_details,
                "failed": failed,
                "taskCounts": {
                    "tasks": sum(tasks.values()), "success": tasks["success"],
                    "alreadyComplete": tasks["alreadyComplete"], "skipped": tasks["skipped"],
                    "failed": tasks["failure"],
                },
                "results": [
                    {"account": item.number, "tasks": sum(item.stats.values()),
                     "success": item.stats["success"], "alreadyComplete": item.stats["alreadyComplete"],
                     "skipped": item.stats["skipped"], "failed": item.stats["failure"],
                     "durationMs": round(item.duration * 1000), "status": item.status}
                    for item in accounts
                ],
                "notification": notification,
                "startTime": started_at,
                "finishTime": finished_at,
                "durationSeconds": elapsed,
                "durationMs": round(elapsed * 1000),
                "exitCode": exit_code,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        flush=True,
    )
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
