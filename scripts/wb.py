#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 微博超话关注批量签到
# cron: 20 8 * * *
# publish-path: scripts/wb.py
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 登录态校验,关注超话列表,超话签到
"""微博超话关注批量签到（青龙维护版）。

作者: emper0r
仓库: https://github.com/imhuimie/WeiBo
原路径: wb.py
协议: MIT
维护版有效许可证: MIT（依据导入任务 effectiveLicense）

合并来源: deus，Deuscx/WB_SIGN_EXT，dist/index.user.js，2.0.3
仓库: https://github.com/Deuscx/WB_SIGN_EXT
支持: https://github.com/Deuscx/WB_SIGN_EXT/issues

合并来源: Hellager/weibo_supertopic_sign，supertopicsign.py，MIT
仓库: https://github.com/Hellager/weibo_supertopic_sign
原始文件无单独版权声明。

保留上游网页版契约：
  超话列表 GET https://weibo.com/ajax/profile/topicContent
  超话签到 GET https://weibo.com/p/aj/general/button
             （api=http://i.huati.weibo.com/aj/super/checkin）
  登录体检 GET https://weibo.com/ajax/setting/getPrivacy
  账号身份 GET https://weibo.com/ajax/profile/info

国际版使用 api.weibo.cn 的关注卡片接口校验登录态和读取身份，通过关注卡片的签到按钮签到。
保留 scripts/wb.py 每天 08:20 的订阅计划，替代 index_user.js 的 11:05
及原 scripts/supertopicsign.py 的 01:41 计划。若需要保留国际版 01:41，
可为同一文件另设 41 1 * * *，命令分别指定 WEIBO_ACCOUNT_GROUP=APP 和 WEB。

环境变量：
  登录 weibo.com，在浏览器开发者工具的网络面板复制本人同站请求的 Cookie 值。
  WEIBO_COOKIE   每个非空行一个账号，可选「备注|Cookie」，仅拆首个字段分隔符。
  WEIBO_COOKIES 是 WEIBO_COOKIE 的备用别名。WB_COOKIE 是独立的旧入口账号组。
  完全相同的有效 Cookie 只运行一次，优先沿用维护版账号的处理方式。
  WB_AUTO_SIGN=0 只读取旧入口账号的关注列表。WB_INTERVAL_MS 仅设置这组账号的签到间隔。
  WEIBO_FOLLOW_DRY_RUN=1 或 WEIBO_DRY_RUN=1 让整次运行断网预演。
  WB_DRY_RUN=1 只对旧入口账号预演。
  在已登录的微博国际版打开关注超话页，通过自己设备上已授权的 HTTPS 抓包工具
  复制 api.weibo.cn/2/cardlist 的完整 HTTPS URL 或查询字符串，保留全部字段。
  WEIBO_SUPERTOPIC_ACCOUNTS 每个非空行一份，兼容 ROW_URL，旧分号换行。
  IS_SORT=NONE/INCREASE/DECREASE 设置国际版签到顺序，默认保持接口顺序。
  SIGN_ONCE_COUNT 默认 0（不限），仅限制国际版各账号本次签到请求数。
  WEIBO_SUPERTOPIC_AUTO_SIGN=0 只读取国际版关注列表及已签到状态。
  WEIBO_SUPERTOPIC_DRY_RUN=1 只对国际版账号断网预演。
  WEIBO_ACCOUNT_GROUP=ALL/WEB/APP 选择账号组，默认 ALL。

MIT License

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import asyncio
import builtins
import contextlib
import fnmatch
import http.client
import http.cookiejar
import importlib
import importlib.util
import inspect
import json
import os
import random
import re
import shutil
import signal
import ssl
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

# ---------------------------------------------------------------------------
# constants
# ---------------------------------------------------------------------------

CATALOG_ID = "74a9aa8b41b5634c"
TASK_NAME = "微博超话关注批量签到"
# Feeeenng/weibo_auto_sign, weibo_sign.py, ab80aefbb5db436a7fb19586360226cb23ac777f
# @author: FenG, 2018/7/7. Copyright (c) 2018 Feng. MIT (license text above).
LOGIN_TASK, TOPIC_TASK, SIGN_TASK = "登录态校验", "关注超话列表", "超话签到"
TASKS = (LOGIN_TASK, TOPIC_TASK, SIGN_TASK)
SCRIPT_IDENTITIES = (
    CATALOG_ID,
    "candidate.py",
    "output/candidate.py",
    "wb.py",
    "scripts/wb.py",
    "weibo_follow_checkin.py",
    "scripts/weibo_follow_checkin.py",
    "3e7e9390a09ade1f",
    "index_user.js",
    "scripts/index_user.js",
    "index_user",
    "index.user.js",
    "dist/index.user.js",
    "a5e811acce266569",
    "supertopicsign.py",
    "scripts/supertopicsign.py",
    "4e0d6792d68f2033",
    "weibo_sign.py",
    "scripts/weibo_sign.py",
    "weibo_sign",
)

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
TOPIC_LIST_URL = "https://weibo.com/ajax/profile/topicContent"
CHECKIN_URL = "https://weibo.com/p/aj/general/button"
CHECKIN_API = "http://i.huati.weibo.com/aj/super/checkin"
PRIVACY_URL = "https://weibo.com/ajax/setting/getPrivacy"
PROFILE_INFO_URL = "https://weibo.com/ajax/profile/info"
APP_ORIGIN = "https://api.weibo.cn"
APP_LIST_PATH = "/2/cardlist"
APP_SIGN_PATH = re.compile(
    r"/2/(?:page/button|(?:(?:page|cardlist|statuses|super|supertopic)/)?"
    r"(?:checkin|check_in|sign|signin|sign_in))(?:\.json)?"
)
APP_SIGN_TARGET = re.compile(
    r"(?:^|/)(?:checkin|check_in|sign|signin|sign_in)(?:\.json)?$", re.IGNORECASE
)
APP_AUTH_FIELDS = ("gsid", "s", "containerid")
APP_PUBLIC_PARAMS = {"uid", "id", "idstr", "page", "v_f", "v_p"}
APP_MAX_PAGES = 100
APP_TIMEOUT = 20.0
WEB, LEGACY, APP, PASSWORD = "web", "legacy", "app", "password"
ACCOUNT_GROUPS = {
    "ALL": {WEB, LEGACY, APP}, "WEB": {WEB, LEGACY}, "APP": {APP},
    "LOGIN": {PASSWORD}, "ALL_WITH_LOGIN": {WEB, LEGACY, APP, PASSWORD},
}
LOGIN_ACCOUNTS = "WEIBO_ACCOUNTS"
PASSWORD_LOGIN_URL = "https://passport.weibo.cn/sso/login"
PASSWORD_LOGIN_REFERER = "https://passport.weibo.cn/signin/login?entry=mweibo&r=https%3A%2F%2Fm.weibo.cn"
PASSWORD_TOPICS_URL = "https://m.weibo.cn/api/container/getIndex"
PASSWORD_SYNC_HOSTS = {"weibo.com", "weibo.cn", "m.weibo.cn", "passport.weibo.cn", "passport.weibo.com", "login.sina.com.cn"}
PASSWORD_SYNC_PATH = re.compile(r"/(?:sso|wbsso)/(?:crossdomain|login|ssosetlogin|sync)(?:\.php)?/?")

MAX_RESPONSE_BYTES = 1_048_576
MAX_TOPIC_PAGES = 1000
HTTP_TIMEOUT_DEFAULT = 15.0
SIGN_INTERVAL_DEFAULT = 1.5
ACCOUNT_INTERVAL_DEFAULT = 10.0

SUCCESS_CODES = {"100000", "382004", "382010"}
ALREADY_CODE = "382004"

TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
DRY_RUN_NAMES = ("WEIBO_FOLLOW_DRY_RUN", "WEIBO_DRY_RUN")
COOKIE_NAMES = ("WEIBO_COOKIE", "WEIBO_COOKIES", "WB_COOKIE")
APP_ACCOUNT_NAMES = ("WEIBO_SUPERTOPIC_ACCOUNTS", "ROW_URL")
IDENTITY_FIELDS = (
    "screen_name", "name", "nickname", "username", "display_name", "idstr", "id", "uid",
)
UNSAFE_PUBLIC_TEXT = re.compile(
    r"[\x00-\x1f\x7f-\x9f\u2028\u2029]|(?<!\d)1[3-9]\d{9}(?!\d)|"
    r"(?:cookie|token|session|gsid|signature|device_?id|imei|phone|手机号|设备标识|签名)\s*[:=：]",
    re.IGNORECASE,
)


class TaskError(Exception):
    """Error with a fixed message suitable for logs and notifications."""


class AccessRestricted(TaskError):
    """The account owner must handle verification in an official client."""


ACCESS_HINT = "请在微博官网或官方客户端完成验证或处理访问限制后再运行"
ACCESS_MARKERS = re.compile(
    r"验证码|人机验证|安全验证|访问受限|访问限制|访问频繁|频率限制|请求过于频繁|"
    r"captcha|verifycode|too many requests|rate.limit|access.denied|security verification|risk.control",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# logging helpers
# ---------------------------------------------------------------------------


def now_text() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


def clock_text() -> str:
    return datetime.now().astimezone().strftime("%H:%M:%S")


def log(message: str) -> None:
    print(f"[{clock_text()}] {message}", flush=True)


def full_dry_run_requested() -> bool:
    return any(os.getenv(name, "").strip().lower() in TRUE_VALUES for name in DRY_RUN_NAMES)


def boolean_setting(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value not in TRUE_VALUES | FALSE_VALUES:
        raise ValueError(f"{name} 必须是布尔开关")
    return value in TRUE_VALUES


def bounded_float(name: str, default: float, minimum: float, maximum: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} 必须是数字") from exc
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} 必须在 {minimum:g} 到 {maximum:g} 之间")
    return value


def cookie_values(cookie: str) -> tuple[str, ...]:
    return tuple(
        value.strip()
        for part in cookie.split(";")
        for _, _, value in [part.partition("=")]
        if value.strip()
    )


def safe_public_text(value: Any, cookie: str) -> Optional[str]:
    return public_text(value, (cookie, *cookie_values(cookie)))


def public_text(value: Any, secrets: tuple[str, ...]) -> Optional[str]:
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return None
    text = str(value)
    if not text.strip() or UNSAFE_PUBLIC_TEXT.search(text):
        return None
    if any(
        text == secret or (len(secret) >= 3 and secret in text)
        for secret in secrets if secret
    ):
        return None
    return text


def profile_identity(user: Any, cookie: str) -> Optional[str]:
    return public_identity(user, (cookie, *cookie_values(cookie)))


def public_identity(user: Any, secrets: tuple[str, ...]) -> Optional[str]:
    if isinstance(user, dict):
        for key in IDENTITY_FIELDS:
            identity = public_text(user.get(key), secrets)
            if identity is not None:
                return identity
    return None


# ---------------------------------------------------------------------------
# config / accounts
# ---------------------------------------------------------------------------


@dataclass
class Account:
    index: int
    label: str
    cookie: str
    group: str
    configuration_error: str = ""
    app_params: dict[str, str] = field(default_factory=dict)
    login_pair: Optional[tuple[str, str]] = field(default=None, repr=False)
    verified_uid: str = field(default="", repr=False)


@dataclass
class Settings:
    dry_run: bool
    timeout: float
    sign_interval: float
    account_interval: float
    auto_sign: bool
    interval_ms: Optional[int]
    sort: str = "NONE"
    sign_limit: int = 0


def cookie_field(cookie: str, name: str) -> str:
    for part in cookie.split(";"):
        key, _, value = part.strip().partition("=")
        if key == name:
            return value
    return ""


def parse_account_line(index: int, line: str, *, group: str) -> Account:
    if group == PASSWORD:
        username, separator, password = line.partition("|")
        if (not separator or not username.strip() or not password.strip()
                or re.search(r"[\x00-\x1f\x7f]", username + password)):
            raise ValueError("WEIBO_ACCOUNTS 每个非空行须使用 登录账号|登录密码")
        return Account(index, "", "", group, login_pair=(username, password))
    if group == APP:
        return Account(index, "", "", group, app_params=parse_app_line(line.strip()))
    prefix, delimiter, tail = line.partition("|")
    if delimiter and "=" not in prefix:
        label = prefix.strip()
        cookie = tail.strip(" ")
    else:
        label = ""
        cookie = line.strip(" ")
    if not cookie.isascii() or re.search(r"[\x00-\x1f\x7f]", cookie):
        raise ValueError("Cookie 必须为浏览器提供的 ASCII 请求头值，且不含控制字符")
    pairs = cookie.rstrip(";").split(";")
    if not all(re.fullmatch(r"\s*[^=;\s]+=[^;]*", part) for part in pairs):
        raise ValueError("Cookie 格式无效，请复制浏览器请求头中完整的键值对")
    return Account(index, label, cookie, group)


def parse_app_line(line: str) -> dict[str, str]:
    try:
        if re.search(r"[\x00-\x1f\x7f]|%(?![0-9A-Fa-f]{2})", line):
            raise ValueError
        if line.startswith(("http://", "https://")):
            url = urllib.parse.urlsplit(line)
            if (
                url.scheme != "https" or url.netloc.lower() != "api.weibo.cn"
                or url.path != APP_LIST_PATH or url.fragment
            ):
                raise ValueError
            line = url.query
        pairs = urllib.parse.parse_qsl(
            line[1:] if line.startswith("?") else line,
            keep_blank_values=True, strict_parsing=True, errors="strict",
        )
    except ValueError as exc:
        raise ValueError("国际版需要官方 HTTPS /2/cardlist 请求或其完整查询参数") from exc
    params = dict(pairs)
    if len(params) != len(pairs) or "" in params:
        raise ValueError("国际版抓包参数含重复或空字段，请复制完整请求")
    if not all(params.get(key, "").strip() for key in APP_AUTH_FIELDS):
        raise ValueError("国际版缺少 gsid、s 或 containerid，请重新获取关注超话请求")
    return params


def load_accounts(selected_groups: set[str]) -> list[Account]:
    canonical = os.getenv("WEIBO_COOKIE", "")
    if not canonical.strip():
        canonical = os.getenv("WEIBO_COOKIES", "")
    app = os.getenv(APP_ACCOUNT_NAMES[0], "")
    if not app.strip():
        app = os.getenv(APP_ACCOUNT_NAMES[1], "")
    groups = ((WEB, canonical), (LEGACY, os.getenv("WB_COOKIE", "")), (APP, app),
              (PASSWORD, os.getenv(LOGIN_ACCOUNTS, "")))
    accounts = []
    seen_sessions: set[tuple] = set()
    for group, raw in groups:
        if group not in selected_groups:
            continue
        for line in raw.split("\n"):
            if not line.strip():
                continue
            index = len(accounts) + 1
            try:
                account = parse_account_line(index, line.rstrip("\r"), group=group)
            except ValueError as exc:
                accounts.append(Account(index, "", "", group, str(exc)))
                continue
            if group == APP:
                session = (APP, tuple(sorted((key, value) for key, value in account.app_params.items()
                                             if key not in ("v_f", "since_id"))))
            elif group == PASSWORD:
                session = (PASSWORD, account.login_pair)
            else:
                session = (WEB, account.cookie)
            if session not in seen_sessions:
                seen_sessions.add(session)
                accounts.append(account)
    return accounts


def group_dry_run(group: str) -> bool:
    if group == APP:
        return os.getenv("WEIBO_SUPERTOPIC_DRY_RUN", "0").lower() not in FALSE_VALUES
    return group == LEGACY and os.getenv("WB_DRY_RUN", "").strip().lower() in TRUE_VALUES


def load_settings(*, group: str, full_dry_run: bool) -> Settings:
    if group == PASSWORD:
        return Settings(full_dry_run, 15.0, 1.5, 0.0, True, None)
    if group == APP:
        sort = os.getenv("IS_SORT", "NONE").strip().upper()
        if sort not in {"NONE", "INCREASE", "DECREASE"}:
            raise ValueError("IS_SORT 必须是 NONE、INCREASE 或 DECREASE")
        try:
            limit = int(os.getenv("SIGN_ONCE_COUNT", "0"))
        except ValueError as exc:
            raise ValueError("SIGN_ONCE_COUNT 必须是非负整数") from exc
        if limit < 0:
            raise ValueError("SIGN_ONCE_COUNT 必须是非负整数")
        return Settings(
            dry_run=full_dry_run or group_dry_run(APP),
            timeout=APP_TIMEOUT,
            sign_interval=0.0,
            account_interval=0.0,
            auto_sign=boolean_setting("WEIBO_SUPERTOPIC_AUTO_SIGN", True),
            interval_ms=None,
            sort=sort,
            sign_limit=limit,
        )
    if group == LEGACY:
        raw_ms = os.getenv("WB_INTERVAL_MS", "500").strip()
        if not re.fullmatch(r"[0-9]{1,5}", raw_ms) or not 500 <= int(raw_ms) <= 60000:
            raise ValueError("WB_INTERVAL_MS 必须是 500 至 60000 的整数")
        legacy_dry_run = boolean_setting("WB_DRY_RUN")
        return Settings(
            dry_run=full_dry_run or legacy_dry_run,
            timeout=5.0,
            sign_interval=0.0,
            account_interval=0.0,
            auto_sign=boolean_setting("WB_AUTO_SIGN", True),
            interval_ms=int(raw_ms),
        )
    return Settings(
        dry_run=full_dry_run,
        timeout=bounded_float("WEIBO_TIMEOUT", HTTP_TIMEOUT_DEFAULT, 5.0, 60.0),
        sign_interval=bounded_float("WEIBO_SIGN_INTERVAL", SIGN_INTERVAL_DEFAULT, 0.0, 60.0),
        account_interval=bounded_float(
            "WEIBO_ACCOUNT_INTERVAL", ACCOUNT_INTERVAL_DEFAULT, 0.0, 300.0,
        ),
        auto_sign=True,
        interval_ms=None,
    )


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------


def read_limited(response: Any, limit: int) -> bytes:
    payload = response.read(limit + 1)
    if len(payload) > limit:
        raise TaskError("响应体超过安全大小限制")
    return payload


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http_get(
    url: str,
    *,
    cookie: str,
    params: Optional[dict[str, Any]] = None,
    referer: str = "https://weibo.com/",
    timeout: float,
) -> tuple[int, str]:
    if full_dry_run_requested():
        raise TaskError("预演禁止网络请求")
    if url not in (TOPIC_LIST_URL, CHECKIN_URL, PRIVACY_URL, PROFILE_INFO_URL):
        raise TaskError("拒绝未识别的微博请求地址")
    if params:
        query = urllib.parse.urlencode(params)
        url = f"{url}{'&' if '?' in url else '?'}{query}"
    xsrf = cookie_field(cookie, "XSRF-TOKEN")
    headers = {
        "User-Agent": UA,
        "Cookie": cookie,
        "Referer": referer,
        "X-Requested-With": "XMLHttpRequest",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Connection": "keep-alive",
    }
    if xsrf:
        headers["X-XSRF-TOKEN"] = xsrf
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        opener = urllib.request.build_opener(
            NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context())
        )
        with opener.open(req, timeout=timeout) as resp:
            raw = read_limited(resp, MAX_RESPONSE_BYTES)
            return resp.status, raw.decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        exc.close()
        return exc.code, ""
    except (OSError, http.client.HTTPException) as exc:
        raise TaskError("微博网络请求失败或超时") from exc


def parse_json_body(body: str) -> dict[str, Any]:
    try:
        data = json.loads(body)
    except ValueError as exc:
        if ACCESS_MARKERS.search(body):
            raise AccessRestricted(ACCESS_HINT) from None
        raise TaskError("响应不是合法 JSON") from exc
    if not isinstance(data, dict):
        raise TaskError("响应 JSON 根节点不是对象")
    return data


def check_access(status: int, data: Optional[dict[str, Any]] = None) -> None:
    if 300 <= status < 400 or status in {401, 403, 418, 429, 451}:
        raise AccessRestricted(f"HTTP {status}｜{ACCESS_HINT}")
    if data and any(
        isinstance(data.get(key), str) and ACCESS_MARKERS.search(data[key])
        for key in ("msg", "message", "errmsg", "error", "error_description")
    ):
        raise AccessRestricted(ACCESS_HINT)


# ---------------------------------------------------------------------------
# Weibo API
# ---------------------------------------------------------------------------


def verified_owner_uid(*objects: Any) -> str:
    values = {
        str(value) for obj in objects if isinstance(obj, dict)
        for key in ("uid", "idstr", "id") if (value := obj.get(key)) is not None
        and type(value) in (int, str) and re.fullmatch(r"[1-9][0-9]{3,19}", str(value))
    }
    return next(iter(values)) if len(values) == 1 else ""


def reserve_owner(result, account: Account, seen_owners: Optional[set[str]]) -> bool:
    uid = account.verified_uid
    if not uid or seen_owners is None:
        return True
    if uid in seen_owners:
        result.count("skipped")
        log(f"账号 {account.index}｜☑️ 本轮已处理官方确认的同一账号，跳过重复签到")
        return False
    seen_owners.add(uid)
    return True


def password_sync_url(url: Any) -> bool:
    if not isinstance(url, str) or not url.isascii() or re.search(r"[\x00-\x20\x7f]", url):
        return False
    try:
        parsed = urllib.parse.urlsplit(url)
        return (parsed.scheme == "https" and parsed.netloc.lower() in PASSWORD_SYNC_HOSTS
                and not parsed.fragment and PASSWORD_SYNC_PATH.fullmatch(parsed.path) is not None)
    except ValueError:
        return False


class PasswordRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if req.get_method() != "GET" or not password_sync_url(req.full_url) or not password_sync_url(newurl):
            raise AccessRestricted(ACCESS_HINT)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class PasswordSession:
    def __init__(self, timeout: float):
        self.timeout = timeout
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), PasswordRedirect(),
        )

    def request(self, url: str, form: Optional[dict[str, str]] = None, *, sync=False) -> dict[str, Any]:
        if sync:
            if form is not None or not password_sync_url(url):
                raise AccessRestricted(ACCESS_HINT)
        elif form is not None:
            if url != PASSWORD_LOGIN_URL:
                raise AccessRestricted(ACCESS_HINT)
        elif url.split("?", 1)[0] not in (PASSWORD_TOPICS_URL, CHECKIN_URL):
            raise AccessRestricted(ACCESS_HINT)
        headers = {"User-Agent": UA, "Accept": "application/json"}
        payload = None
        if form is not None:
            payload = urllib.parse.urlencode(form).encode("ascii")
            headers.update({"Content-Type": "application/x-www-form-urlencoded", "Referer": PASSWORD_LOGIN_REFERER})
        request = urllib.request.Request(url, data=payload)
        for name, value in headers.items():
            request.add_header(name, value)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                check_access(response.status)
                if response.status != 200:
                    raise TaskError("官方接口未返回可确认的状态")
                body = read_limited(response, MAX_RESPONSE_BYTES).decode("utf-8")
        except urllib.error.HTTPError as exc:
            with contextlib.closing(exc):
                check_access(exc.code)
            raise TaskError("官方接口请求失败") from None
        except (urllib.error.URLError, OSError, UnicodeError, http.client.HTTPException):
            raise TaskError("官方请求未确认且本轮不会重试") from None
        if sync:
            if ACCESS_MARKERS.search(body):
                raise AccessRestricted(ACCESS_HINT)
            return {}
        decoded = parse_json_body(body)
        check_access(200, decoded)
        return decoded

    def login(self, pair: tuple[str, str]) -> dict[str, Any]:
        result = self.request(PASSWORD_LOGIN_URL, {"username": pair[0], "password": pair[1]})
        data = result.get("data")
        if str(result.get("retcode")) != "20000000" or not isinstance(data, dict):
            raise AccessRestricted("官方未确认登录，请在微博官网或官方客户端核对登录状态")
        check_access(200, data)
        if any(data.get(key) for key in ("captcha", "captcha_url", "need_verify", "need_captcha", "verify_url")):
            raise AccessRestricted(ACCESS_HINT)
        sources = data.get("crossdomainlist", {})
        urls = list(sources.values()) if isinstance(sources, dict) else sources
        if not isinstance(urls, list) or len(urls) > 8 or not all(map(password_sync_url, urls)):
            raise AccessRestricted("官方会话同步地址不在支持范围，请在官方客户端完成登录")
        for url in urls:
            self.request(url, sync=True)
        return data

    def topics(self, secrets: tuple[str, ...]) -> list[dict[str, str]]:
        query = {"containerid": "100803_-_page_my_follow_super"}
        topics, cursors = {}, set()
        for _ in range(100):
            result = self.request(PASSWORD_TOPICS_URL + "?" + urllib.parse.urlencode(query))
            body = result.get("data")
            if type(result.get("ok")) not in (int, str) or str(result["ok"]) != "1" or not isinstance(body, dict):
                raise TaskError("官方未确认关注超话列表")
            cards = body.get("cards")
            if not isinstance(cards, list):
                raise TaskError("关注超话列表结构无法确认")
            found = self.topic_cards(cards, secrets)
            if cards and not found and not topics:
                raise TaskError("关注列表有卡片但没有可核验的超话")
            for topic in found:
                topics.setdefault(topic["id"], topic)
            page = body.get("pageInfo", {})
            if not isinstance(page, dict):
                raise TaskError("关注超话分页结构无法确认")
            cursor = page.get("since_id")
            if cursor in (None, ""):
                return list(topics.values())
            if type(cursor) not in (int, str) or len(str(cursor)) > 1024 or str(cursor) in cursors:
                raise TaskError("关注超话分页游标无效或重复")
            query["since_id"] = str(cursor)
            cursors.add(str(cursor))
        raise TaskError("超话列表超过分页安全上限")

    @staticmethod
    def topic_cards(cards: list, secrets: tuple[str, ...], depth=0) -> list[dict[str, str]]:
        if depth > 12:
            raise TaskError("关注超话卡片层级异常")
        topics = []
        for card in cards:
            if not isinstance(card, dict):
                raise TaskError("关注超话卡片结构无效")
            if isinstance(card.get("card_group"), list):
                topics.extend(PasswordSession.topic_cards(card["card_group"], secrets, depth + 1))
            if not card.get("title_sub") or not card.get("scheme"):
                continue
            try:
                scheme = urllib.parse.urlsplit(card["scheme"])
                ids = urllib.parse.parse_qs(scheme.query).get("containerid", [])
            except (ValueError, TypeError, AttributeError):
                raise TaskError("关注超话卡片标识无效") from None
            if len(ids) != 1 or not re.fullmatch(r"100808[A-Za-z0-9_-]{1,88}", ids[0]):
                raise TaskError("关注超话卡片标识未获确认")
            topics.append({
                "id": ids[0], "name": public_text(card["title_sub"], secrets) or "",
                "level": public_text(card.get("desc1"), secrets) or "",
            })
        return topics

    def sign(self, topic_id: str) -> str:
        checked = self.request(CHECKIN_URL + "?" + urllib.parse.urlencode({"api": CHECKIN_API, "id": topic_id}))
        code = checked.get("code")
        if checked.get("success") is False or checked.get("error"):
            raise TaskError("超话签到回执未确认成功")
        if str(code) == ALREADY_CODE:
            return "already_complete"
        if str(code) == "100000":
            return "success"
        raise TaskError("超话签到回执未确认成功")


def check_login(cookie: str, timeout: float) -> bool:
    status, body = http_get(PRIVACY_URL, cookie=cookie, timeout=timeout)
    check_access(status)
    try:
        data = parse_json_body(body)
    except AccessRestricted:
        raise
    except TaskError:
        return False
    check_access(status, data)
    privacy = data.get("data")
    return (
        status == 200
        and str(data.get("ok")) != "-100"
        and isinstance(privacy, dict)
        and privacy.get("privacy") is not None
    )


def fetch_profile_identity(cookie: str, timeout: float, account: Optional[Account] = None) -> Optional[str]:
    status, body = http_get(PROFILE_INFO_URL, cookie=cookie, timeout=timeout)
    check_access(status)
    if status != 200:
        return None
    try:
        data = parse_json_body(body)
    except AccessRestricted:
        raise
    except TaskError:
        return None
    check_access(status, data)
    nested = data.get("data")
    user = nested.get("user") if isinstance(nested, dict) else None
    if account is not None and str(data.get("ok")) == "1":
        account.verified_uid = verified_owner_uid(user, data.get("user"))
    return profile_identity(user, cookie) or profile_identity(data.get("user"), cookie)


def fetch_chaohua_page(
    cookie: str, page: int, timeout: float
) -> tuple[list[dict[str, str]], int, Optional[str]]:
    status, body = http_get(
        TOPIC_LIST_URL,
        cookie=cookie,
        params={"tabid": "231093_-_chaohua", "page": page},
        timeout=timeout,
    )
    check_access(status)
    if status != 200:
        raise TaskError(f"超话列表 HTTP {status}")
    data = parse_json_body(body)
    check_access(status, data)
    if type(data.get("ok")) is not int or data["ok"] != 1:
        raise TaskError("关注超话列表业务校验失败，请检查登录状态或接口变化")
    api_data = data.get("data")
    if not isinstance(api_data, dict):
        raise TaskError("超话列表 data 字段无效")
    items = api_data.get("list")
    if not isinstance(items, list):
        raise TaskError("超话列表 list 字段无效")
    raw_max = api_data.get("max_page")
    if not (
        type(raw_max) is int
        or (isinstance(raw_max, str) and re.fullmatch(r"[0-9]{1,4}", raw_max))
    ):
        raise TaskError("超话列表分页字段无效")
    max_page = int(raw_max)
    if not 0 <= max_page <= MAX_TOPIC_PAGES:
        raise TaskError("超话列表分页超出安全范围")
    collected: list[dict[str, str]] = []
    for item in items:
        oid = item.get("oid") if isinstance(item, dict) else None
        if not isinstance(oid, str) or ":" not in oid:
            raise TaskError("超话列表项目的标识无效")
        if not oid.startswith("1022:"):
            continue
        chaohua_id = oid[5:]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", chaohua_id):
            raise TaskError("超话标识格式异常")
        label = safe_public_text(item.get("topic_name"), cookie)
        collected.append({"id": chaohua_id, "name": label or ""})
    identity = profile_identity(data.get("user"), cookie) or profile_identity(
        api_data.get("user"), cookie
    )
    return collected, max(1, max_page), identity


def fetch_all_chaohua(
    cookie: str, timeout: float, account_index: int, identity: Optional[str]
) -> list[dict[str, str]]:
    collected: list[dict[str, str]] = []
    seen: set[str] = set()
    max_page = 1
    page = 1
    while page <= max_page:
        batch, reported_max, page_identity = fetch_chaohua_page(cookie, page, timeout)
        if page == 1:
            max_page = reported_max
            if not identity and page_identity:
                log(f"账号 {account_index}｜官方账号身份：{page_identity}")
        elif reported_max != max_page:
            raise TaskError("关注超话分页总数变化，请稍后重试")
        log(f"账号 {account_index}｜阶段 3/4 第 {page}/{max_page} 页已校验｜超话 {len(batch)} 项")
        for item in batch:
            if item["id"] in seen:
                continue
            seen.add(item["id"])
            collected.append(item)
        if page >= max_page:
            break
        page += 1
        time.sleep(0.8)
    return collected


def safe_reward(data: dict[str, Any], cookie: str) -> Optional[int]:
    nested = data.get("data")
    alert_title = nested.get("alert_title") if isinstance(nested, dict) else None
    for value in (alert_title, data.get("msg")):
        value = safe_public_text(value, cookie)
        if value:
            match = re.search(r"(?:获得|增加)\s*([0-9]{1,5})\s*(?:点)?(?:经验值|经验)", value)
            if match:
                return int(match[1])
    return None


def sign_chaohua(
    cookie: str, chaohua_id: str, timeout: float
) -> tuple[str, str, Optional[int]]:
    params = {
        "api": CHECKIN_API,
        "id": chaohua_id,
        "location": "page_100808_super_index",
        "__rnd": int(time.time() * 1000),
    }
    status, body = http_get(
        CHECKIN_URL,
        cookie=cookie,
        params=params,
        referer=f"https://weibo.com/p/{chaohua_id}/super_index",
        timeout=timeout,
    )
    check_access(status)
    if status != 200:
        return "failed", f"签到 HTTP 错误 {status}", None
    try:
        data = parse_json_body(body)
    except AccessRestricted:
        raise
    except TaskError:
        return "failed", "签到响应非 JSON", None
    check_access(status, data)
    code = str(data.get("code", ""))
    if code == ALREADY_CODE:
        return "already_complete", "今日已签到", None
    if code in SUCCESS_CODES:
        return "success", f"签到成功（业务码 {code}）", safe_reward(data, cookie)
    if re.fullmatch(r"[0-9]{6}", code) and safe_public_text(code, cookie):
        return "failed", f"签到业务校验失败（业务码 {code}）", None
    return "failed", "签到业务校验失败，未确认签到", None


# ---------------------------------------------------------------------------
# Weibo international app API
# ---------------------------------------------------------------------------


class AppCredentialError(TaskError):
    """The app API has rejected the current authorization."""


def app_sign_url(action: str) -> str:
    # Consider only the explicit sign button returned by the official follow API.
    # A general-purpose update endpoint must never receive captured credentials.
    error = "拒绝非官方签到动作，请在微博国际版手动签到"
    if re.search(r"[\x00-\x20\x7f\\]", action):
        raise TaskError(error)
    try:
        parsed = urllib.parse.urlsplit(action)
    except ValueError:
        raise TaskError(error) from None
    if (
        parsed.scheme or parsed.netloc or parsed.fragment
        or not APP_SIGN_PATH.fullmatch(parsed.path) or "//" in parsed.path
    ):
        raise TaskError(error)
    for key, target in urllib.parse.parse_qsl(parsed.query, keep_blank_values=True):
        if key.lower() not in {"api", "action", "request_url"} or not target:
            continue
        try:
            route = urllib.parse.urlsplit(target)
        except ValueError:
            raise TaskError(error) from None
        host = route.hostname
        official_host = host and (host == "weibo.com" or host.endswith((".weibo.com", ".weibo.cn")))
        if (
            not APP_SIGN_TARGET.search(route.path)
            or route.netloc and (not official_host or route.username is not None)
            or route.scheme and (route.scheme not in {"http", "https"} or not official_host)
        ):
            raise TaskError(error)
    return APP_ORIGIN + action


def app_request(
    path: str, params: dict[str, str], timeout: float, *, method: str = "GET",
) -> dict[str, Any]:
    if full_dry_run_requested() or group_dry_run(APP):
        raise TaskError("预演禁止网络请求")
    if method == "GET" and path == APP_LIST_PATH:
        url = APP_ORIGIN + path + "?" + urllib.parse.urlencode(params)
        body = None
    elif method == "POST":
        url = app_sign_url(path)
        body = urllib.parse.urlencode(params).encode("utf-8")
    else:
        raise TaskError("拒绝未识别的国际版请求")
    headers = {
        "Accept": "*/*",
        "Accept-Language": "zh-Hans-CN;q=1, en-CN;q=0.9",
        "User-Agent": "WeiboOverseas/4.4.1 (iPhone; iOS 14.7.1; Scale/3.00)",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        opener = urllib.request.build_opener(
            NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context())
        )
        with opener.open(request, timeout=timeout) as response:
            check_access(response.status)
            if response.status != 200:
                raise TaskError(f"国际版接口 HTTP {response.status}")
            raw = read_limited(response, 2 * MAX_RESPONSE_BYTES)
    except urllib.error.HTTPError as exc:
        exc.close()
        check_access(exc.code)
        raise TaskError(f"国际版接口 HTTP {exc.code}") from None
    except (OSError, http.client.HTTPException):
        raise TaskError("国际版网络请求失败或超时") from None

    try:
        data = parse_json_body(raw.decode("utf-8-sig"))
    except UnicodeError:
        raise TaskError("国际版接口响应编码无效") from None
    check_access(200, data)
    for key in ("errno", "error_code"):
        code = data.get(key)
        if str(code) == "-100":
            raise AppCredentialError("国际版登录保护或凭据失效，请在官方客户端处理后重新获取参数")
        if str(code) == "-200":
            raise AppCredentialError("国际版缺少校验参数，请重新获取完整关注超话请求")
        if key in data and not (code is None or (type(code) is int and code == 0) or code == "0"):
            raise TaskError("国际版业务校验失败，请检查登录状态和接口参数")
    return data


def app_secrets(params: dict[str, str]) -> tuple[str, ...]:
    return tuple(
        secret
        for key, value in params.items() if key.lower() not in APP_PUBLIC_PARAMS and value
        for secret in (value, urllib.parse.quote(value, safe=""), urllib.parse.quote_plus(value))
    )


@dataclass
class AppTopic:
    name: str
    status: str
    level: int
    action: str = ""
    page: str = ""
    cursor: str = ""


def app_cards(cards: Any):
    if not isinstance(cards, list):
        raise TaskError("国际版超话列表 cards 结构错误")
    for card in cards:
        if not isinstance(card, dict):
            raise TaskError("国际版超话卡片结构错误")
        if str(card.get("card_type")) == "8":
            yield card
        if "card_group" in card:
            yield from app_cards(card["card_group"])


def app_topic(card: dict[str, Any], page: str, cursor: str, secrets: tuple[str, ...]):
    buttons = card.get("buttons")
    if not isinstance(buttons, list) or not buttons or not isinstance(buttons[0], dict):
        raise TaskError("国际版超话签到按钮缺失")
    button = buttons[0]
    status = button.get("name")
    if status not in ("签到", "已签", "已签到"):
        raise TaskError("国际版超话签到状态未知，无法确认列表")
    fields = button.get("params")
    action = fields.get("action", "") if isinstance(fields, dict) else ""
    if status == "签到" and (not isinstance(action, str) or not action):
        raise TaskError("国际版超话签到动作缺失")
    key = card.get("itemid") or action or card.get("title_sub")
    if not isinstance(key, (str, int)) or not key:
        raise TaskError("国际版超话标识缺失")
    level = re.search(r"LV\.?\s*([0-9]{1,6})", str(card.get("desc1", "")), re.IGNORECASE)
    item_page = re.search(r"super_follow_(\d+)", str(card.get("itemid", "")))
    topic = AppTopic(
        name=public_text(card.get("title_sub"), secrets) or "",
        status=status,
        level=int(level[1]) if level else 0,
        action=action if isinstance(action, str) else "",
        page=item_page[1] if item_page else page,
        cursor=cursor,
    )
    return key, topic


def fetch_app_topics(account: Account, timeout: float) -> list[AppTopic]:
    params = account.app_params
    secrets = app_secrets(params)
    topics = []
    seen_topics = set()
    seen_cursors = set()
    page, cursor, identity = "1", "", None
    for _ in range(APP_MAX_PAGES):
        data = app_request(APP_LIST_PATH, dict(params, v_f=page, since_id=cursor), timeout)
        info = data.get("cardlistInfo")
        if "cards" not in data or not isinstance(info, dict) or "since_id" not in info:
            raise TaskError("国际版缺少列表或分页字段，无法确认关注列表完整性")
        next_cursor = info["since_id"]
        if type(next_cursor) not in (str, int):
            raise TaskError("国际版分页游标格式错误")
        next_cursor = str(next_cursor)
        if len(seen_cursors) == 0:
            confirmed_self = [
                value for value in (data.get("userInfo"), data.get("user"))
                if isinstance(value, dict) and (value.get("is_self") is True or value.get("is_login_user") is True)
            ]
            account.verified_uid = verified_owner_uid(data.get("current_user"), *confirmed_self)
        if not identity:
            identity = public_identity(data.get("userInfo"), secrets) or public_identity(
                data.get("user"), secrets
            )
            if identity:
                log(f"账号 {account.index}｜官方账号身份：{identity}")
        for card in app_cards(data["cards"]):
            key, topic = app_topic(card, page, next_cursor, secrets)
            if key not in seen_topics:
                topics.append(topic)
                seen_topics.add(key)
        # Response-derived cursors and page values must never reach the log.
        log(f"账号 {account.index}｜阶段 3/4 第 {len(seen_cursors) + 1} 页已校验｜累计超话 {len(topics)} 项")
        if not next_cursor:
            return topics
        if next_cursor in seen_cursors:
            raise TaskError("国际版分页游标重复，未确认列表完整性")
        seen_cursors.add(next_cursor)
        cursor = next_cursor
        try:
            next_page = int(json.loads(cursor)["page"])
        except (ValueError, TypeError, KeyError, OverflowError):
            next_page = int(page) + 1
        page = str(next_page)
        if len(seen_cursors) < APP_MAX_PAGES:
            time.sleep(random.randint(5, 10))
    raise TaskError("国际版列表超过 100 页，未确认列表完整性")


# ---------------------------------------------------------------------------
# account runner
# ---------------------------------------------------------------------------


OUTCOMES = ("success", "already_complete", "skipped", "failed")
ICONS = ("✅", "☑️", "⏭️", "❌")


def empty_counts() -> dict[str, int]:
    return dict.fromkeys(OUTCOMES, 0)


@dataclass
class AccountResult:
    index: int
    dry_run: bool = False
    task_details: dict[str, dict[str, int]] = field(
        default_factory=lambda: {name: empty_counts() for name in TASKS}
    )
    failures: list[str] = field(default_factory=list)
    active_task: str = LOGIN_TASK
    configuration_error: bool = False
    followed_topics: Optional[int] = None
    reward: Optional[int] = None
    incomplete: Optional[str] = None
    duration: float = 0.0

    def count(self, outcome: str, detail: str = "") -> None:
        self.task_details[self.active_task][outcome] += 1
        if outcome == "failed" and detail and detail not in self.failures:
            if len(self.failures) < 3:
                self.failures.append(detail)

    def finish(self, started: float) -> None:
        for counts in self.task_details.values():
            if not any(counts.values()):
                counts["skipped"] = 1
        self.duration = time.monotonic() - started
        counts = {
            outcome: sum(task[outcome] for task in self.task_details.values())
            for outcome in OUTCOMES
        }
        log(
            f"账号 {self.index} 统计｜总任务 {sum(counts.values())}｜"
            f"{format_counts(counts)}｜耗时 {self.duration:.2f} 秒"
        )

    @property
    def failed(self) -> bool:
        return self.incomplete is not None or any(
            counts["failed"] for counts in self.task_details.values()
        )

    def public_results(self) -> list[str]:
        facts = []
        if self.followed_topics is not None:
            facts.append(f"关注超话 {self.followed_topics} 个")
        if self.reward is not None:
            facts.append(f"已确认签到经验 {self.reward} 点")
        if self.incomplete:
            facts.append(self.incomplete)
        facts.extend(self.failures)
        return facts


def format_counts(counts: dict[str, int]) -> str:
    return (
        f"成功 {counts['success']}｜已完成 {counts['already_complete']}｜"
        f"跳过 {counts['skipped']}｜失败 {counts['failed']}"
    )


@contextlib.contextmanager
def stage(account: int, number: int, name: str):
    started = time.monotonic()
    log(f"账号 {account}｜阶段 {number}/4：{name}")
    try:
        yield
    finally:
        log(f"账号 {account}｜阶段 {number}/4 耗时 {time.monotonic() - started:.2f} 秒")


def run_account(result: AccountResult, account: Account, settings: Settings, seen_owners: Optional[set[str]] = None) -> None:
    index = result.index
    with stage(index, 1, "校验 Cookie 参数"):
        if account.configuration_error:
            result.configuration_error = True
            result.count("failed", account.configuration_error)
            log(f"账号 {index}｜❌ {account.configuration_error}")
            return
        cookie = account.cookie
        label = safe_public_text(account.label, cookie)
        if label:
            log(f"账号 {index}｜备注：{label}")
        if cookie_field(cookie, "SUB") or cookie_field(cookie, "XSRF-TOKEN"):
            log(f"账号 {index}｜✅ Cookie 格式检查通过")
        else:
            log(f"账号 {index}｜⚠️ Cookie 中未检出 SUB/XSRF-TOKEN，继续校验登录态")

    identity = None
    with stage(index, 2, "登录态校验"):
        if settings.dry_run:
            result.count("skipped")
            log(f"账号 {index}｜⏭️ dry-run 跳过真实登录与身份请求")
        else:
            if not check_login(cookie, settings.timeout):
                detail = "Cookie 登录态无效，请重新获取"
                result.count("failed", detail)
                log(f"账号 {index}｜❌ {detail}")
                return
            result.count("success")
            log(f"账号 {index}｜✅ 登录态有效")
            try:
                identity = fetch_profile_identity(cookie, settings.timeout, account)
            except AccessRestricted:
                raise
            except TaskError:
                log(f"账号 {index}｜⚠️ 官方资料暂不可用，尝试从关注列表读取身份")
            if identity:
                log(f"账号 {index}｜官方账号身份：{identity}")

    result.active_task = TOPIC_TASK
    with stage(index, 3, "拉取关注超话列表"):
        if settings.dry_run:
            topics = [{"id": "dry-run-topic", "name": "预演超话"}]
            result.count("skipped")
            log(f"账号 {index}｜⏭️ dry-run 模拟关注超话 1 个")
        else:
            topics = fetch_all_chaohua(cookie, settings.timeout, index, identity)
            result.followed_topics = len(topics)
            result.count("success")
            log(f"账号 {index}｜✅ 已获取 {len(topics)} 个关注超话")

    result.active_task = SIGN_TASK
    with stage(index, 4, "超话签到"):
        if not topics:
            result.count("skipped")
            log(f"账号 {index}｜⏭️ 当前账号无关注超话，跳过签到")
            return
        if not settings.auto_sign or settings.dry_run:
            result.task_details[SIGN_TASK]["skipped"] += len(topics)
            if settings.auto_sign:
                log(f"账号 {index}｜⏭️ dry-run 模拟签到 {len(topics)} 项")
            else:
                log(f"账号 {index}｜⏭️ 只读模式，跳过签到 {len(topics)} 项")
            return
        if not reserve_owner(result, account, seen_owners):
            return
        for number, topic in enumerate(topics, 1):
            if number > 1:
                delay = (
                    settings.interval_ms / 1000
                    if settings.interval_ms is not None
                    else settings.sign_interval + random.uniform(0.5, 1.0)
                )
                time.sleep(delay)
            try:
                outcome, detail, reward = sign_chaohua(cookie, topic["id"], settings.timeout)
            except AccessRestricted:
                raise
            except TaskError as exc:
                outcome, detail, reward = "failed", str(exc), None
            except Exception:
                outcome, detail, reward = "failed", "签到请求发生意外错误", None
            result.count(outcome, detail)
            if reward is not None:
                result.reward = (result.reward or 0) + reward
                detail += f"｜获得 {reward} 点经验"
            name = f"「{topic['name']}」" if topic["name"] else ""
            icon = ICONS[OUTCOMES.index(outcome)]
            log(f"账号 {index}｜{icon} ({number}/{len(topics)}) {name} {detail}")


def run_password_account(result: AccountResult, account: Account, settings: Settings, seen_owners: set[str]) -> None:
    index = account.index
    with stage(index, 1, "校验微博账号密码参数"):
        if account.configuration_error or account.login_pair is None:
            result.configuration_error = True
            result.count("failed", account.configuration_error or "缺少此组登录配置")
            return
        log(f"账号 {index}｜✅ 账号参数格式通过")
    with stage(index, 2, "微博官网登录"):
        if settings.dry_run:
            result.count("skipped")
            result.active_task = TOPIC_TASK
            result.count("skipped")
            result.active_task = SIGN_TASK
            result.count("skipped")
            log(f"账号 {index}｜⏭️ dry-run 跳过密码登录、查询和超话签到")
            return
        client = PasswordSession(settings.timeout)
        identity = client.login(account.login_pair)
        account.verified_uid = verified_owner_uid(identity, identity.get("user"))
        secrets = account.login_pair
        name = public_identity(identity, secrets)
        if name:
            log(f"账号 {index}｜官方账号身份：{name}")
        result.count("success")
    result.active_task = TOPIC_TASK
    with stage(index, 3, "分页读取密码登录账号的关注超话"):
        if account.verified_uid and account.verified_uid in seen_owners:
            result.count("skipped")
            result.active_task = SIGN_TASK
            reserve_owner(result, account, seen_owners)
            return
        topics = client.topics(secrets)
        result.followed_topics = len(topics)
        result.count("success")
    result.active_task = SIGN_TASK
    with stage(index, 4, "关注超话签到"):
        if not topics:
            result.count("skipped")
            return
        if not reserve_owner(result, account, seen_owners):
            return
        for number, topic in enumerate(topics, 1):
            if number > 1:
                time.sleep(settings.sign_interval)
            outcome = client.sign(topic["id"])
            detail = "今日已签到" if outcome == "already_complete" else "签到成功"
            result.count(outcome, detail)
            label = "｜".join(part for part in (topic["name"], topic["level"]) if part)
            log(f"账号 {index}｜超话 {number}/{len(topics)}｜{label}｜{detail}")


def run_app_account(result: AccountResult, account: Account, settings: Settings, seen_owners: Optional[set[str]] = None) -> None:
    index = account.index
    with stage(index, 1, "校验微博国际版抓包参数"):
        if account.configuration_error:
            result.configuration_error = True
            result.count("failed", account.configuration_error)
            log(f"账号 {index}｜❌ {account.configuration_error}")
            return
        log(f"账号 {index}｜✅ 国际版参数格式通过")
    with stage(index, 2, "准备国际版登录态校验"):
        log(f"账号 {index}｜通过关注列表验证登录态与读取身份")
    with stage(index, 3, "分页读取国际版关注超话"):
        if settings.dry_run:
            topics = [AppTopic("预演超话甲", "已签", 2), AppTopic("预演超话乙", "签到", 1)]
            result.count("skipped")
            result.active_task = TOPIC_TASK
            result.count("skipped")
            log(f"账号 {index}｜⏭️ dry-run 模拟关注超话 {len(topics)} 个")
        else:
            result.active_task = TOPIC_TASK
            try:
                topics = fetch_app_topics(account, settings.timeout)
            except (AccessRestricted, AppCredentialError):
                result.active_task = LOGIN_TASK
                raise
            result.active_task = LOGIN_TASK
            result.count("success")
            result.active_task = TOPIC_TASK
            result.count("success")
            result.followed_topics = len(topics)
            log(f"账号 {index}｜✅ 国际版登录态有效，关注超话 {len(topics)} 项")
        if settings.sort != "NONE":
            topics.sort(key=lambda topic: topic.level, reverse=settings.sort == "DECREASE")
        log(f"账号 {index}｜国际版签到排序 {settings.sort}｜单账号请求上限 {settings.sign_limit or '不限'}")
    result.active_task = SIGN_TASK
    with stage(index, 4, "国际版超话签到"):
        if (topics and settings.auto_sign and not settings.dry_run
                and not reserve_owner(result, account, seen_owners)):
            return
        process_app_signs(result, account, settings, topics)


def process_app_signs(
    result: AccountResult, account: Account, settings: Settings, topics: list[AppTopic],
) -> None:
    index = account.index
    if not topics:
        result.count("skipped")
        log(f"账号 {index}｜⏭️ 当前账号无关注超话，跳过签到")
        return
    attempted = 0
    account_blocked = False
    for number, topic in enumerate(topics, 1):
        label = f"「{topic.name}」" if topic.name else "超话"
        prefix = f"账号 {index}｜({number}/{len(topics)}) {label}｜等级 {topic.level}"
        if topic.status != "签到":
            outcome = "skipped" if settings.dry_run else "already_complete"
            detail = "dry-run 模拟已签到" if settings.dry_run else "关注列表显示今日已签到"
        elif not settings.auto_sign:
            outcome, detail = "skipped", "只读模式，关注列表显示待签到"
        elif account_blocked:
            outcome, detail = "skipped", "账号认证或访问受限，待官方客户端处理"
        elif settings.sign_limit and attempted >= settings.sign_limit:
            outcome, detail = "skipped", "达到签到请求上限，尚有待签到超话"
            result.incomplete = detail
        elif settings.dry_run:
            attempted += 1
            outcome, detail = "skipped", "dry-run 模拟待签到"
        else:
            try:
                app_sign_url(topic.action)
                time.sleep(random.randint(15, 30))
                attempted += 1
                data = app_request(
                    topic.action, dict(account.app_params, v_f=topic.page, since_id=topic.cursor),
                    settings.timeout, method="POST",
                )
                if data.get("msg") != "已签到":
                    raise TaskError("未返回已签到确认，签到结果未验证")
                outcome, detail = "success", "签到成功，已收到官方确认"
            except (AccessRestricted, AppCredentialError) as exc:
                account_blocked = True
                outcome, detail = "failed", str(exc)
            except TaskError as exc:
                outcome, detail = "failed", str(exc)
            except Exception:
                outcome, detail = "failed", "国际版签到请求发生意外错误"
        result.count(outcome, detail)
        log(f"{prefix}｜{ICONS[OUTCOMES.index(outcome)]} {detail}")


# ---------------------------------------------------------------------------
# notification
# ---------------------------------------------------------------------------


def notification_selected() -> tuple[bool, str]:
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower() or "auto"
    if switch in FALSE_VALUES:
        return False, "QINGLONG_NOTIFY 已关闭"
    if switch in TRUE_VALUES:
        return True, "QINGLONG_NOTIFY 已开启"
    if switch != "auto":
        return False, "QINGLONG_NOTIFY 值无效"
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return False, "未配置脚本选择器"
    if not selection.strip():
        return False, "脚本选择列表为空"
    path = Path(__file__).resolve()
    identities = {*SCRIPT_IDENTITIES, path.name}
    ql_dir = os.getenv("QL_DIR")
    roots = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if ql_dir:
        roots.extend((Path(ql_dir) / "scripts", Path(ql_dir) / "data" / "scripts"))
    for root in roots:
        try:
            relative = path.relative_to(root.resolve()).as_posix()
        except ValueError:
            continue
        identities.update((relative, f"scripts/{relative}"))
    selected = any(
        fnmatch.fnmatchcase(identity.lower(), pattern)
        for pattern in re.split(r"[,;\s]+", selection.lower())
        if pattern
        for identity in identities
    )
    return selected, "当前脚本未被选择"


def load_qlapi_sender() -> Optional[Callable[..., Any]]:
    for api in (globals().get("QLAPI"), getattr(builtins, "QLAPI", None)):
        sender = getattr(api, "systemNotify", None)
        if callable(sender):
            return sender
    for module_name in ("qinglong", "QLAPI"):
        try:
            module = importlib.import_module(module_name)
        except Exception:
            continue
        sender = getattr(getattr(module, "QLAPI", module), "systemNotify", None)
        if callable(sender):
            return sender
    return None


def notification_dirs() -> list[Path]:
    paths = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    ql_dir = os.getenv("QL_DIR", "").strip()
    if ql_dir:
        paths.extend((Path(ql_dir) / "scripts", Path(ql_dir) / "data" / "scripts"))
    notify_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if notify_dir:
        paths.insert(0, Path(notify_dir))
    return paths


def load_notify_sender() -> Optional[Callable[[str, str], Any]]:
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
        if callable(sender):
            return sender
    except Exception:
        pass
    for directory in notification_dirs():
        path = directory / "notify.py"
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("qinglong_local_notify", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                return sender
        except Exception:
            continue
    return None


def send_legacy_notification(body: str) -> Optional[bool]:
    node = shutil.which("node")
    if not node:
        return None
    for directory in notification_dirs():
        helper = directory / "sendNotify.js"
        if not helper.is_file():
            continue
        command = (
            "Promise.resolve().then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3]))"
            ".then(value => { if (value === false) process.exitCode = 1; }, () => { process.exitCode = 1; });"
        )
        environment = {
            name: value for name, value in os.environ.items()
            if name not in COOKIE_NAMES + APP_ACCOUNT_NAMES + (LOGIN_ACCOUNTS,)
        }
        result = subprocess.run(
            [node, "-e", command, str(helper.resolve()), TASK_NAME, body],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=environment, timeout=15,
        )
        return result.returncode == 0
    return None


def call_qlapi(sender: Callable[..., Any], body: str) -> Any:
    payload = {"title": TASK_NAME, "content": body}
    try:
        signature = inspect.signature(sender)
    except (TypeError, ValueError):
        return sender(payload)
    mapping_call = (((payload,), {}),)
    named_calls = (((), payload), ((TASK_NAME, body), {}))
    parameters = signature.parameters
    options = named_calls + mapping_call if "title" in parameters else mapping_call + named_calls
    for args, kwargs in options:
        try:
            signature.bind(*args, **kwargs)
        except TypeError:
            continue
        return sender(*args, **kwargs)
    raise TypeError("不支持的通知参数格式")


async def wait_for_notification(delivery):
    return await asyncio.wait_for(delivery, timeout=15)


class NotificationTimeout(BaseException):
    """Interrupt a synchronous Qinglong notification without affecting task status."""


def interrupt_notification(signum, frame):
    raise NotificationTimeout


@contextlib.contextmanager
def notification_timeout():
    if not hasattr(signal, "setitimer"):
        yield
        return
    previous_handler = signal.signal(signal.SIGALRM, interrupt_notification)
    previous_timer = signal.setitimer(signal.ITIMER_REAL, 15)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_handler)
        if previous_timer[0]:
            signal.setitimer(signal.ITIMER_REAL, *previous_timer)


def send_notification(body: str, *, dry_run: bool) -> str:
    login_credentials = None
    try:
        selected, reason = notification_selected()
        if not selected:
            log(f"通知｜⏭️ {reason}")
            return "skipped"
        if dry_run:
            log("通知｜⏭️ dry-run 仅生成摘要，未调用通知接口")
            return "dry-run-simulated"
        login_credentials = os.environ.pop(LOGIN_ACCOUNTS, None)
        with open(os.devnull, "w", encoding="utf-8") as quiet, notification_timeout():
            with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
                sender = load_qlapi_sender()
                if sender is not None:
                    delivery = call_qlapi(sender, body)
                else:
                    sender = load_notify_sender()
                    delivery = sender(TASK_NAME, body) if sender is not None else send_legacy_notification(body)
                    if sender is None and delivery is None:
                        return "unavailable"
                if inspect.isawaitable(delivery):
                    delivery = asyncio.run(wait_for_notification(delivery))
                if delivery is False or (
                    isinstance(delivery, dict)
                    and ("code" in delivery and str(delivery["code"]) not in {"0", "200"})
                ):
                    raise TaskError("通知接口返回失败")
        log("通知｜✅ 已发送脱敏任务总结")
        return "sent"
    except NotificationTimeout:
        log("通知｜⚠️ 投递超过 15 秒，保留业务退出码")
        return "failed"
    except (Exception, SystemExit, KeyboardInterrupt):
        log("通知｜⚠️ 投递失败，保留业务退出码")
        return "failed"
    finally:
        if login_credentials is not None:
            os.environ[LOGIN_ACCOUNTS] = login_credentials


# ---------------------------------------------------------------------------
# Final reporting and entry point
# ---------------------------------------------------------------------------


def emit_final(
    started_wall: str,
    started_mono: float,
    mode: str,
    account_count: int,
    results: list[AccountResult],
    configuration_error: Optional[str] = None,
    interrupted: bool = False,
) -> int:
    failed = sum(item.failed for item in results)
    success = sum(not item.failed and not item.dry_run for item in results)
    skipped = account_count - success - failed
    details = {name: empty_counts() for name in TASKS}
    legacy = empty_counts()
    for item in results:
        for name in TASKS:
            for outcome in OUTCOMES:
                details[name][outcome] += item.task_details[name][outcome]
        upstream_failures = (
            item.task_details[LOGIN_TASK]["failed"] + item.task_details[TOPIC_TASK]["failed"]
        )
        if upstream_failures:
            legacy["failed"] += upstream_failures
        else:
            for outcome in OUTCOMES:
                legacy[outcome] += item.task_details[SIGN_TASK][outcome]

    if interrupted:
        business_exit, final_status = 130, "interrupted"
    elif configuration_error or (results and all(item.configuration_error for item in results)):
        business_exit, final_status = 2, "configuration-error"
    elif failed:
        business_exit = 1
        final_status = "partial-failure" if failed < account_count else "failure"
    else:
        business_exit = 0
        final_status = "dry-run" if mode == "dry-run" else "success"

    account_line = f"账号总数 {account_count}｜成功 {success}｜跳过 {skipped}｜失败 {failed}"
    mode_label = "断网预演" if mode == "dry-run" else "正式执行"
    status_label = {
        "success": "已核验成功",
        "dry-run": "预演完成",
        "configuration-error": "配置错误",
        "partial-failure": "部分账号失败",
        "failure": "账号任务失败",
        "interrupted": "任务已中断",
    }[final_status]
    summary_lines = [account_line, f"模式：{mode_label}｜最终状态：{status_label}"]
    summary_lines.extend(f"{name}｜{format_counts(details[name])}" for name in TASKS)
    account_details = []
    if configuration_error:
        summary_lines.append(f"配置错误：{configuration_error}")
    for item in results:
        facts = item.public_results()
        if facts:
            summary_lines.append(f"账号 {item.index}｜" + "｜".join(facts))
        record = {"account": item.index, "mode": "dry-run" if item.dry_run else "live",
                  "task_details": item.task_details}
        if item.followed_topics is not None:
            record["followedTopics"] = item.followed_topics
        if item.reward is not None:
            record["confirmedExperience"] = item.reward
        if item.failures:
            record["failureReasons"] = item.failures
        if item.incomplete:
            record["incompleteReason"] = item.incomplete
        account_details.append(record)

    notify_status = (
        "skipped" if interrupted else send_notification("\n".join(summary_lines), dry_run=mode == "dry-run")
    )
    if notify_status == "unavailable":
        log("通知｜⚠️ 青龙通知接口、notify.py 与 sendNotify.js 均不可用，保留业务退出码")
    finished = now_text()
    duration = time.monotonic() - started_mono

    print("=" * 56)
    log(f"任务统计｜{account_line}")
    for name in TASKS:
        log(f"{name}｜{format_counts(details[name])}")
    log(f"总耗时｜{duration:.2f} 秒")
    log(f"开始时间｜{started_wall}")
    log(f"完成时间｜{finished}")
    log(f"通知状态｜{notify_status}")
    icon = "❌" if business_exit else "⏭️" if mode == "dry-run" else "✅"
    log(f"最终状态｜{icon} {status_label}（{final_status}）")
    print("=" * 56)
    if business_exit == 0 and mode == "dry-run":
        print("DRY_RUN_OK", flush=True)
    summary = {
        "task": CATALOG_ID,
        "name": TASK_NAME,
        "mode": mode,
        "accounts": {
            "total": account_count, "success": success, "failed": failed, "skipped": skipped,
        },
        "tasks": {
            "total": sum(legacy.values()),
            "success": legacy["success"],
            "alreadyComplete": legacy["already_complete"],
            "skipped": legacy["skipped"],
            "failed": legacy["failed"],
        },
        "task_details": details,
        "account_details": account_details,
        "status": final_status,
        "notification": notify_status,
        "startedAt": started_wall,
        "finishedAt": finished,
        "durationSeconds": round(duration, 3),
        "exitCode": business_exit,
    }
    if configuration_error:
        summary["configurationError"] = configuration_error
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    return business_exit


def resolve_account_group(command_group: Optional[str]) -> str:
    configured = os.getenv("WEIBO_ACCOUNT_GROUP")
    if configured is not None:
        return configured.strip().upper()
    if command_group is not None:
        return command_group
    if any(os.getenv(name, "").strip() for name in COOKIE_NAMES + APP_ACCOUNT_NAMES):
        return "ALL"
    lines = [line.rstrip("\r") for line in os.getenv(LOGIN_ACCOUNTS, "").split("\n") if line.strip()]
    if lines:
        try:
            for index, line in enumerate(lines, 1):
                parse_account_line(index, line, group=PASSWORD)
        except ValueError:
            return "ALL"
        return "LOGIN"
    return "ALL"


def main() -> int:
    started_mono = time.monotonic()
    started_wall = now_text()
    print("=" * 56)
    print(f"{TASK_NAME}｜维护版", flush=True)
    print("=" * 56)
    log(f"开始时间｜{started_wall}")
    full_dry_run = full_dry_run_requested()
    parser = argparse.ArgumentParser(description=TASK_NAME)
    parser.add_argument("--account-group", type=str.upper, choices=tuple(ACCOUNT_GROUPS),
                        help="选择账号组。LOGIN 是密码登录，ALL_WITH_LOGIN 是显式混合运行。")
    args = parser.parse_args()
    selection = resolve_account_group(args.account_group)
    selected_groups = ACCOUNT_GROUPS.get(selection, set())
    accounts = load_accounts(selected_groups)
    if accounts:
        local_dry_run = all(group_dry_run(account.group) for account in accounts)
    else:
        local_dry_run = any(group_dry_run(group) for group in selected_groups or {APP, LEGACY})
    mode = "dry-run" if full_dry_run or local_dry_run else "live"
    log(f"运行模式｜{mode}")
    log(f"账号数量｜{len(accounts)}")
    try:
        for name in DRY_RUN_NAMES:
            boolean_setting(name)
        if not selected_groups:
            raise ValueError("WEIBO_ACCOUNT_GROUP 必须是 ALL、WEB、APP、LOGIN 或 ALL_WITH_LOGIN")
        if not accounts:
            raise ValueError(
                "当前账号组未配置凭据。可设置 WEIBO_COOKIE、WEIBO_SUPERTOPIC_ACCOUNTS，"
                "或者在选定密码组后填写 WEIBO_ACCOUNTS，每行一个账号"
            )
    except ValueError as exc:
        log(f"❌ 配置错误：{exc}")
        return emit_final(started_wall, started_mono, mode, len(accounts), [], str(exc))

    group_settings = {}
    for group in dict.fromkeys(account.group for account in accounts):
        try:
            group_settings[group] = load_settings(group=group, full_dry_run=full_dry_run)
        except ValueError as exc:
            group_settings[group] = exc

    results: list[AccountResult] = []
    seen_owners: set[str] = set()
    access_restricted = False
    try:
        for position, account in enumerate(accounts):
            print("-" * 56)
            started = time.monotonic()
            settings = group_settings[account.group]
            result = AccountResult(account.index, dry_run=full_dry_run or group_dry_run(account.group))
            group_label = {WEB: "网页", LEGACY: "旧网页入口", APP: "国际版", PASSWORD: "账号密码登录"}[account.group]
            log(f"账号 {account.index}｜{group_label}｜{'断网预演' if result.dry_run else '正式执行'}")
            try:
                if isinstance(settings, ValueError):
                    with stage(account.index, 1, "校验账号组设置"):
                        result.configuration_error = True
                        result.count("failed", str(settings))
                        log(f"账号 {account.index}｜❌ 配置错误：{settings}")
                else:
                    runner = {APP: run_app_account, PASSWORD: run_password_account}.get(account.group, run_account)
                    if account.group == PASSWORD and access_restricted and not result.dry_run:
                        result.count("skipped")
                        log(f"账号 {account.index}｜⏭️ 本轮已出现访问受限，停止后续密码登录")
                    else:
                        runner(result, account, settings, seen_owners)
            except TaskError as exc:
                if isinstance(exc, AccessRestricted):
                    access_restricted = True
                detail = f"{result.active_task}失败：{exc}"
                result.count("failed", detail)
                log(f"账号 {account.index}｜❌ {detail}")
            except Exception:
                detail = f"{result.active_task}发生意外错误"
                result.count("failed", detail)
                log(f"账号 {account.index}｜❌ {detail}")
            except KeyboardInterrupt:
                result.count("failed", "任务已中断")
                raise
            finally:
                result.finish(started)
                results.append(result)
            if (isinstance(settings, Settings) and not settings.dry_run and settings.account_interval
                    and position + 1 < len(accounts) and accounts[position + 1].group == account.group):
                log(f"⏱️ 等待 {settings.account_interval:g} 秒后处理下一账号")
                time.sleep(settings.account_interval)
    except KeyboardInterrupt:
        return emit_final(started_wall, started_mono, mode, len(accounts), results, interrupted=True)
    return emit_final(started_wall, started_mono, mode, len(accounts), results)


if __name__ == "__main__":
    raise SystemExit(main())
