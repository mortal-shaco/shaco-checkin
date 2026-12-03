#!/usr/bin/env python3
# coding: utf-8
# name: 雨云签到与安全续费
# cron: 47 0 * * *
# qinglong-notification-tasks: 登录,每日签到,查询积分,检查并续费服务器,退出登录
# SPDX-License-Identifier: GPL-3.0-only
# 上游: LMTXQ/Rainyun-QingLong main.py
# 上游提交: c589e71cebb4c15fc6b0e3087a2bff4aaf032be1
# 原项目基于 SerendipityR-2022/Rainyun-Qiandao 与 fatekey/Rainyun-Qiandao
# 兼容来源: cloudcranes/some_scripts rainyun.py 与 FalseHappiness/RainyunCheckIn app.py
# 合并来源: Zhouyi2013/Rainyun-Qiandao rainyun.py（MIT）
# 重试配置参考: acmsz/Rainyun-Qiandao-Docker rainyun.py（GPL-3.0）
# 参考提交: be7da455252164643e3260b659af5a3d65fe9753
# 签到状态查询来源: claaudy/rainyun-auto-sign rainyun_signin.py（MIT）
# 上游提交: bb132ba4f2e9f2864e75c580031dbf7ba81b27ae
# 接口参考: 同产品资料 test_signin.py（MIT，daf88171a6d7d887）
# 签到历史记录来源: xiaoxiang66/scripts 1/rainyun.py
#    Author:        tianluanchen
#    date:          2021/10/3
#    description:   Automatically sign in to receive points on rainyun
# 仅失败时通知的配置来源: chizw/Rainyun-Qiandao rainyun.py（GPL-3.0）
# 上游提交: af4f3a9c87a24c88893288c0f2e6bbc765df7eb6
# 账号停用和签到前后积分变化来源: yesesdk/rainyun-auto-checkin src/ui_checkin.py（MIT）
# 上游提交: ae93742dead220c5584aa12e9443765f82e345ed
# 错峰等待和超时兼容来源: CMSZ001/Rainyun-Qiandao-Docker rainyun.py（GPL-3.0）
# 上游提交: 8e51ff6503c6a0401bc89e2acf3c960c803847dd
"""雨云每日签到与可选服务器积分续费。

使用 RAINYUN_ACCOUNT（兼容旧变量 rainyun_ck），每个非空行代表一个账号。推荐每行填写一个
JSON 对象：{"username":"用户名","password":"密码","autoRenew":false,
"apiKey":"可选 API Key"}。仅签到时也兼容“用户名#密码”，只在第一个 #
处分隔，密码内后续的 # 会保留；还兼容上游的 JSON 二维数组。

用户名和密码从雨云官网注册账号取得；续费 API Key 从雨云控制台 API 设置创建。
兼容 RAINYUN_USER 与 RAINYUN_PASS 两组逐行配对的旧变量，只在前两种变量均为空时使用。
新配置推荐 RAINYUN_ACCOUNT，以同一行绑定同一账号凭据。保留密码内后续 # 字符。
从 claaudy 版账号文件迁移时，可将 field 或 username 及 password 放入同一行 JSON 对象。
从网页管理器迁移时，保留显式的 "enabled":false 可停用该行，不需要填写停用账号的凭据。
积分按原脚本 2000 积分约合 1 元展示，仅用于估算。
规范定时为每日 00:47，迁移时可保留原青龙任务定时并改用本脚本命令。

autoRenew 默认关闭。只有同一账号行明确设置为 true 且提供 apiKey 时，才会按
RAINYUN_CONFIG 的到期阈值、续费天数和最低积分保留值执行续费。
如果已提交的续费请求无法确认结果，则标记失败并停止该账号剩余的续费。
RAINYUN_CONFIG 的 read_retries 设置只读查询的额外尝试次数（0 至 5，默认 0）。
未设置该字段时兼容 CHECKIN_MAX_RETRIES。登录、签到、续费和退出均只发起一次。
RAINYUN_CONFIG 的 account_stagger_seconds 设置相邻启用账号间的随机等待上限
（0 至 300 秒，默认不等待）。使用旧版 RAINYUN_USER 和 RAINYUN_PASS 登录时，
未配置对应 JSON 选项才读取旧变量 TIMEOUT（毫秒）及 MAX_DELAY（秒）。
TIMEOUT 转为 5 至 60 秒的 HTTP 超时，MAX_DELAY 正值迁移到 5 至 300 秒范围。
改用 RAINYUN_ACCOUNT 时，请把需要保留的时间设置写入 RAINYUN_CONFIG。断网预演不等待。
可在 RAINYUN_CONFIG 中设置 "verify_daily_status":true，签到前查询官方任务状态，
已完成时直接记录，待领取时只提交一次并复查。状态无法确认时按失败处理。默认关闭。
设置 "report_checkin_points_delta":true 后，可用签到前后的余额查询报告积分变化。
默认关闭；仅在签到成功且前后余额可用时展示差值，期间其他积分变动也会影响差值。
如雨云要求浏览器验证，请在雨云官网完成，脚本会保留脱敏的失败结果。
RAINYUN_DRY_RUN=1 启用完全断网预演；QINGLONG_NOTIFY=0 可关闭通知。
NOTIFY_ONLY_FAILURE=true 可仅在整轮运行出现业务失败或配置错误时发送通知。
该开关默认关闭，通知仍遵循青龙全局开关与脚本选择器。
按需设置 RAINYUN_LOG_PATH，将本轮签到状态追加到本地 CSV。
默认关闭；仅正式运行时写入，字段为时间、匿名账号序号和签到状态。

MIT License

Copyright (c) LMTXQ/Rainyun-QingLong contributors
Copyright (c) SerendipityR-2022/Rainyun-Qiandao contributors
Copyright (c) fatekey/Rainyun-Qiandao contributors
Copyright (c) cloudcranes/some_scripts contributors
Copyright (c) FalseHappiness/RainyunCheckIn contributors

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
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
from contextlib import redirect_stderr, redirect_stdout
import csv
import fnmatch
import http.client
import http.cookiejar
import inspect
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime


TITLE = "雨云签到与安全续费"
CATALOG_ID = "3aae8a254cd15cdd"
APPLICATION_KEY = "rainyun"
LEGACY_APPLICATION_KEY = "lmtxq/rainyun-qinglong::main"
BASE_URL = "https://api.v2.rainyun.com"
ORIGIN = "https://api.rainyun.com"
APP_ORIGIN = "https://app.rainyun.com"
DAILY_TASK_PATH = "/user/reward/tasks"
MAX_RESPONSE_BYTES = 256 * 1024
DEFAULT_TIMEOUT = 20
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
TASK_NAMES = ("登录", "每日签到", "查询积分", "检查并续费服务器", "退出登录")
OUTCOME_LABELS = {
    "success": "成功",
    "already_complete": "已完成",
    "skipped": "跳过",
    "failed": "失败",
}
try:
    PANEL_API = QLAPI
except NameError:
    PANEL_API = None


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
    """可以安全展示且不含响应正文、URL 参数或凭据的错误。"""


class TransientRequestError(TaskError):
    """可安全重试的临时请求错误，只有只读查询使用。"""


@dataclass(frozen=True)
class Account:
    username: str
    password: str
    auto_renew: bool = False
    api_key: str = ""
    position: int = 0
    enabled: bool = True


@dataclass(frozen=True)
class Settings:
    timeout: int = DEFAULT_TIMEOUT
    renew_days: int = 7
    renew_threshold_days: int = 3
    min_points_reserve: int = 5000
    read_retries: int = 0
    verify_daily_status: bool = False
    report_checkin_points_delta: bool = False
    account_stagger_seconds: int = 0


def stamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def env_enabled(name, default="0"):
    value = os.environ.get(name, default).strip().lower()
    return value in TRUE_VALUES


def parse_bool(value, default=False):
    if isinstance(value, bool):
        return value
    if valid_number(value):
        return value != 0
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in TRUE_VALUES:
            return True
        if normalized in FALSE_VALUES | {""}:
            return False
    return default


def bounded_int(value, name, minimum, maximum):
    if isinstance(value, bool):
        raise TaskError(f"RAINYUN_CONFIG 的 {name} 必须是整数")
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        raise TaskError(f"RAINYUN_CONFIG 的 {name} 必须是整数") from None
    if not minimum <= number <= maximum:
        raise TaskError(
            f"RAINYUN_CONFIG 的 {name} 必须在 {minimum} 到 {maximum} 之间"
        )
    return number


def load_settings(legacy_docker_account=False):
    raw = os.environ.get("RAINYUN_CONFIG", "").strip()
    try:
        data = json.loads(raw) if raw else {}
    except (ValueError, RecursionError):
        raise TaskError("RAINYUN_CONFIG 必须是有效 JSON 对象") from None
    if not isinstance(data, dict):
        raise TaskError("RAINYUN_CONFIG 必须是 JSON 对象")
    verify_daily_status = data.get("verify_daily_status", False)
    if not isinstance(verify_daily_status, bool):
        raise TaskError("RAINYUN_CONFIG 的 verify_daily_status 必须是 JSON 布尔值")
    report_checkin_points_delta = data.get("report_checkin_points_delta", False)
    if not isinstance(report_checkin_points_delta, bool):
        raise TaskError("RAINYUN_CONFIG 的 report_checkin_points_delta 必须是 JSON 布尔值")

    timeout = data.get("api_request_timeout", data.get("timeout", DEFAULT_TIMEOUT))
    stagger = data.get("account_stagger_seconds", 0)
    if legacy_docker_account:
        legacy_timeout = os.environ.get("TIMEOUT", "").strip()
        legacy_delay = os.environ.get("MAX_DELAY", "").strip()
        try:
            if "api_request_timeout" not in data and "timeout" not in data and legacy_timeout:
                milliseconds = int(legacy_timeout)
                if milliseconds <= 0:
                    raise ValueError
                timeout = min(60, max(5, milliseconds // 1000))
        except ValueError:
            raise TaskError("旧版 TIMEOUT 必须是正整数毫秒数") from None
        try:
            if "account_stagger_seconds" not in data and legacy_delay:
                seconds = int(legacy_delay)
                stagger = min(300, max(5, seconds)) if seconds > 0 else 0
        except ValueError:
            raise TaskError("旧版 MAX_DELAY 必须是整数秒数") from None

    # 仅接受原上游中与独立 HTTP 版本相关且不会改变请求目的地的安全配置。
    return Settings(
        timeout=bounded_int(timeout, "api_request_timeout", 5, 60),
        renew_days=bounded_int(data.get("renew_days", 7), "renew_days", 1, 365),
        renew_threshold_days=bounded_int(
            data.get("renew_threshold_days", 3),
            "renew_threshold_days",
            0,
            365,
        ),
        min_points_reserve=bounded_int(
            data.get("min_points_reserve", 5000),
            "min_points_reserve",
            0,
            1000000000,
        ),
        read_retries=bounded_int(
            data.get("read_retries", os.environ.get("CHECKIN_MAX_RETRIES", "").strip() or 0),
            "read_retries",
            0,
            5,
        ),
        verify_daily_status=verify_daily_status,
        report_checkin_points_delta=report_checkin_points_delta,
        account_stagger_seconds=bounded_int(stagger, "account_stagger_seconds", 0, 300),
    )


def account_from_sequence(item, position=0):
    if not isinstance(item, list) or len(item) < 2:
        raise TaskError("旧版账号项必须至少包含用户名和密码")
    username = item[0]
    password = item[1]
    auto_renew = parse_bool(item[2]) if len(item) >= 3 else False
    api_key = item[3] if len(item) >= 4 else ""
    return make_account(username, password, auto_renew, api_key, position)


def account_from_mapping(item, position=0):
    enabled = item.get("enabled", True)
    if not isinstance(enabled, bool):
        raise TaskError("enabled 必须是 JSON 布尔值")
    if not enabled:
        return Account("", "", position=position, enabled=False)
    username = item.get("username", item.get("user", item.get("field", "")))
    password = item.get("password", item.get("passwd", ""))
    auto_renew = parse_bool(item.get("autoRenew", item.get("auto_renew", False)))
    api_key = item.get("apiKey", item.get("api_key", ""))
    return make_account(username, password, auto_renew, api_key, position)


def make_account(username, password, auto_renew=False, api_key="", position=0):
    if not isinstance(username, str) or not isinstance(password, str):
        raise TaskError("用户名和密码必须是字符串")
    if not isinstance(api_key, str):
        raise TaskError("API Key 必须是字符串")
    username = username.strip()
    api_key = api_key.strip()
    if not username or not password:
        raise TaskError("用户名和密码不能为空")
    if auto_renew and not api_key:
        raise TaskError("启用自动续费时，同一账号行必须提供 apiKey")
    return Account(username, password, bool(auto_renew), api_key, position)


def parse_accounts(raw):
    if not raw.strip():
        return [], ["缺少账号配置 RAINYUN_ACCOUNT（兼容 rainyun_ck 或配对的 RAINYUN_USER/RAINYUN_PASS）"]

    accounts = []
    errors = []
    stripped = raw.strip()

    # 兼容上游的完整 JSON 二维数组；新配置仍推荐一行一个 JSON 对象。
    if stripped.startswith("["):
        try:
            parsed = json.loads(stripped)
            for index, item in enumerate(parsed, 1):
                try:
                    if isinstance(item, dict):
                        accounts.append(account_from_mapping(item, index))
                    else:
                        accounts.append(account_from_sequence(item, index))
                except TaskError as exc:
                    errors.append(f"账号 {index}：{exc}")
            return accounts, errors
        except (ValueError, RecursionError):
            return [], ["RAINYUN_ACCOUNT 的旧版 JSON 数组格式无效"]

    for index, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        try:
            if line.lstrip().startswith("{"):
                item = json.loads(line)
                if not isinstance(item, dict):
                    raise TaskError("每行 JSON 必须是对象")
                accounts.append(account_from_mapping(item, index))
            else:
                username, delimiter, password = line.partition("#")
                if not delimiter:
                    raise TaskError("简写格式必须为 用户名#密码")
                accounts.append(make_account(username, password, position=index))
        except (ValueError, RecursionError):
            errors.append(f"账号 {index}：JSON 格式无效")
        except TaskError as exc:
            errors.append(f"账号 {index}：{exc}")
    return accounts, errors


def account_input():
    """Prefer the maintained setting, while keeping the old rainyun_ck task usable."""
    canonical = os.environ.get("RAINYUN_ACCOUNT", "")
    if canonical.strip():
        return canonical, False
    legacy = os.environ.get("rainyun_ck", "")
    if legacy.strip():
        return legacy, False
    users = [line.strip() for line in os.environ.get("RAINYUN_USER", "").splitlines() if line.strip()]
    passwords = [line.strip() for line in os.environ.get("RAINYUN_PASS", "").splitlines() if line.strip()]
    if not users and not passwords:
        return "", False
    if len(users) != len(passwords):
        # 不猜测配对关系，避免将密码用于错误的账号。
        return json.dumps([{} for _ in range(max(len(users), len(passwords)))]), True
    return json.dumps([
        {"username": username, "password": password}
        for username, password in zip(users, passwords)
    ]), True


class RejectRedirect(urllib.request.HTTPRedirectHandler):
    """拒绝把 Cookie、密码或 API Key 转发到重定向目的地。"""

    def redirect_request(self, request, fp, code, message, headers, newurl):
        return None


class RainyunHTTP:
    """单账号独立 Cookie 会话；仅连接固定的雨云 HTTPS API。"""

    def __init__(self, account, timeout, read_retries=0):
        self.account = account
        self.timeout = timeout
        self.read_retries = read_retries
        self.cookies = http.cookiejar.CookieJar()
        self.csrf_token = ""
        self.opener = urllib.request.build_opener(
            RejectRedirect(), urllib.request.HTTPCookieProcessor(self.cookies)
        )

    def request(self, path, payload=None, api_key=False, *, origin=ORIGIN):
        retries = self.read_retries if payload is None else 0
        for attempt in range(retries + 1):
            try:
                return self.send_request(path, payload, api_key, origin)
            except TransientRequestError as exc:
                if attempt == retries:
                    raise
                delay = min(2 ** attempt, 8)
                log(
                    f"⚠️ 账号 {self.account.position} 只读查询：{exc}，"
                    f"{delay} 秒后重试（{attempt + 1}/{retries}）"
                )
                time.sleep(delay)

    def send_request(self, path, payload, api_key, origin):
        if not path.startswith("/"):
            raise TaskError("内部接口路径无效")
        url = BASE_URL + path
        headers = {
            "Accept": "application/json",
            "Origin": origin,
            "Referer": origin + "/",
            "User-Agent": "Mozilla/5.0 Qinglong-Rainyun-Maintained/1.0",
        }
        csrf = ""
        if api_key:
            headers["x-api-key"] = self.account.api_key
        else:
            csrf = self.csrf_cookie()
            if csrf or self.csrf_token:
                headers["X-CSRF-Token"] = csrf or self.csrf_token

        body = None
        method = "GET"
        if payload is not None:
            try:
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            except UnicodeError:
                raise TaskError("请求参数编码无效") from None
            headers["Content-Type"] = "application/json"
            method = "POST"
        request = urllib.request.Request(
            url, data=body, headers=headers, method=method
        )
        try:
            if not api_key and not csrf and self.csrf_token:
                # 兼容令牌只在 JSON 中提供的响应，并保留 CookieJar 中的登录会话。
                self.cookies.add_cookie_header(request)
                cookies = request.get_header("Cookie")
                csrf_cookie = "X-CSRF-Token=" + urllib.parse.quote(self.csrf_token, safe="")
                request.add_unredirected_header(
                    "Cookie", f"{cookies}; {csrf_cookie}" if cookies else csrf_cookie
                )
            with self.opener.open(request, timeout=self.timeout) as response:
                if response.geturl() != url:
                    raise TaskError("接口重定向，已拒绝转发凭据")
                if response.status != 200:
                    raise TaskError(f"HTTP 状态异常：{response.status}")
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except TaskError:
            raise
        except urllib.error.HTTPError as exc:
            code = exc.code
            exc.close()
            if 300 <= code < 400:
                raise TaskError("接口重定向，已拒绝转发凭据") from None
            if code in (408, 500, 502, 503, 504):
                raise TransientRequestError(f"HTTP 错误：{code}") from None
            raise TaskError(f"HTTP 错误：{code}") from None
        except (OSError, http.client.HTTPException):
            raise TransientRequestError("网络连接失败或请求超时") from None
        except ValueError:
            raise TaskError("请求参数或请求头格式无效") from None
        if len(raw) > MAX_RESPONSE_BYTES:
            raise TaskError("接口响应超过安全大小限制")
        try:
            result = json.loads(raw)
        except (ValueError, RecursionError):
            raise TaskError("接口响应不是有效 JSON") from None
        if not isinstance(result, dict):
            raise TaskError("接口响应结构无效")
        code = result.get("code")
        if isinstance(code, bool) or code not in (200, "200"):
            raise TaskError("接口业务码未确认成功")
        return result

    def login(self):
        return self.request(
            "/user/login",
            {"field": self.account.username.lower(), "password": self.account.password},
        )

    def signin(self):
        return self.request(
            DAILY_TASK_PATH, {"task_name": "每日签到", "verifyCode": ""}
        )

    def csrf_cookie(self):
        for cookie in self.cookies:
            if cookie.name.lower() == "x-csrf-token" and not cookie.is_expired():
                return cookie.value
        return ""

    def daily_status(self):
        if not self.csrf_token and not self.csrf_cookie():
            result = self.request("/user/csrf", origin=APP_ORIGIN)
            if not self.csrf_cookie():
                token = result.get("data")
                if not isinstance(token, str) or not re.fullmatch(r"[!-~]{1,2048}", token):
                    raise TaskError("雨云未返回可用的签到状态查询令牌")
                self.csrf_token = token

        result = self.request(DAILY_TASK_PATH, origin=APP_ORIGIN)
        tasks = result.get("data")
        if not isinstance(tasks, list):
            raise TaskError("每日签到任务列表结构无效")
        daily = [item for item in tasks if isinstance(item, dict) and item.get("Name") == "每日签到"]
        if len(daily) != 1:
            raise TaskError("无法在任务列表中唯一确认每日签到")
        status = daily[0].get("Status")
        if type(status) in (str, int) and status in (1, "1", 2, "2"):
            return int(status)
        raise TaskError("每日签到状态无法确认")

    def query_user(self):
        result = self.request("/user/")
        data = result.get("data")
        if not isinstance(data, dict):
            raise TaskError("用户信息结构无效")
        points = first_value(data, "points", "Points")
        if not valid_number(points):
            raise TaskError("积分字段缺失或格式无效")
        return result, points

    def logout(self):
        return self.request("/user/logout", {})

    def api_request(self, path, payload=None):
        return self.request(path, payload, api_key=True)


def first_value(mapping, *names):
    if not isinstance(mapping, dict):
        return None
    for name in names:
        if name in mapping:
            return mapping[name]
    return None


def valid_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def public_identity(result, client):
    data = result.get("data") if isinstance(result, dict) else None
    if not isinstance(data, dict):
        return None
    secrets = (
        client.account.password,
        client.account.api_key,
        client.csrf_token,
        urllib.parse.quote(client.csrf_token, safe=""),
        *(cookie.value for cookie in client.cookies),
    )
    for key in (
        "nickname",
        "Nickname",
        "username",
        "Username",
        "display_name",
        "displayName",
        "uid",
        "UID",
    ):
        value = data.get(key)
        if isinstance(value, bool) or not isinstance(value, (str, int)):
            continue
        value = str(value)
        if not value.strip() or any(secret and secret in value for secret in secrets):
            continue
        if re.fullmatch(r"(?:\+?86)?1[3-9]\d{9}", re.sub(r"[\s()-]", "", value)):
            continue
        return re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]",
                      lambda match: ascii(match[0])[1:-1], value)
    return None


def parse_expiry(value):
    if isinstance(value, bool):
        raise TaskError("服务器到期时间格式无效")
    if valid_number(value):
        timestamp = value / 1000 if value > 10000000000 else value
        try:
            return datetime.fromtimestamp(timestamp)
        except (OSError, OverflowError, ValueError):
            raise TaskError("服务器到期时间格式无效") from None
    if isinstance(value, str):
        text = value.strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(text, fmt)
            except ValueError:
                continue
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
            if parsed.tzinfo:
                return parsed.astimezone().replace(tzinfo=None)
            return parsed
        except (OSError, OverflowError, ValueError):
            pass
    raise TaskError("服务器到期时间格式无效")


def run_auto_renew(client, settings):
    user_result = client.api_request("/user/")
    user_data = user_result.get("data")
    points = first_value(user_data, "points", "Points")
    if not valid_number(points):
        raise TaskError("API Key 用户积分字段缺失或格式无效")
    current_points = points

    query = urllib.parse.urlencode({"product_type": "rgs"})
    list_result = client.api_request("/product/id_list?" + query)
    list_data = list_result.get("data")
    server_ids = first_value(list_data, "rgs", "Rgs")
    if not isinstance(server_ids, list):
        raise TaskError("服务器列表结构无效")
    if not server_ids:
        return {"total": 0, "renewed": 0, "skipped": 0, "failed": 0}

    counts = {"total": len(server_ids), "renewed": 0, "skipped": 0, "failed": 0}
    for index, server_id in enumerate(server_ids, 1):
        if isinstance(server_id, bool) or not isinstance(server_id, (str, int)):
            counts["failed"] += 1
            continue
        try:
            quoted_id = urllib.parse.quote(str(server_id), safe="")
            detail_result = client.api_request(f"/product/rgs/{quoted_id}/")
            detail = detail_result.get("data")
            if not isinstance(detail, dict):
                raise TaskError("服务器详情结构无效")
            server_data = first_value(detail, "Data", "data")
            prices = first_value(detail, "RenewPointPrice", "renewPointPrice")
            if not isinstance(server_data, dict) or not isinstance(prices, dict):
                raise TaskError("服务器续费信息结构无效")
            expiry = parse_expiry(first_value(server_data, "ExpDate", "expDate"))
            days_left = math.floor((expiry - datetime.now()).total_seconds() / 86400)
            if days_left > settings.renew_threshold_days:
                counts["skipped"] += 1
                continue
            cost = prices.get(str(settings.renew_days))
            if not valid_number(cost) or cost < 0:
                raise TaskError("续费积分价格缺失或格式无效")
            if current_points - cost < settings.min_points_reserve:
                counts["skipped"] += 1
                continue
        except (TaskError, UnicodeError):
            counts["failed"] += 1
            continue
        try:
            client.api_request(
                "/product/point_renew",
                {
                    "duration_day": settings.renew_days,
                    "product_id": server_id,
                    "product_type": "rgs",
                },
            )
        except TaskError:
            # 请求可能已扣除积分，不能再使用上次确认的余额继续续费。
            counts["failed"] += 1
            counts["skipped"] += len(server_ids) - index
            counts["stoppedAfterUnconfirmedRenewal"] = True
            break
        current_points -= cost
        counts["renewed"] += 1
    return counts


def notification_selected(status):
    switch = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in FALSE_VALUES or switch == "":
        return False, "QINGLONG_NOTIFY 已关闭"
    if switch not in TRUE_VALUES | {"auto"}:
        log("⚠️ QINGLONG_NOTIFY 值无法识别，按 auto 处理")

    if status == "success" and os.environ.get("NOTIFY_ONLY_FAILURE", "").strip().lower() == "true":
        return False, "本轮全部账号成功，NOTIFY_ONLY_FAILURE 已启用"

    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return True, "默认通知范围"
    raw = os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "")
    selectors = [item for item in re.split(r"[,;\s]+", raw) if item]
    if not selectors:
        return False, "QINGLONG_NOTIFY_SCRIPTS 为空"
    candidates = (
        CATALOG_ID,
        "scripts/task_3aae8a25.py",
        "task_3aae8a25.py",
        "task_3aae8a25",
        "candidate.py",
        "main.py",
        APPLICATION_KEY,
        LEGACY_APPLICATION_KEY,
        "2a3132b87208e955",
        "89f2e9b460331a75",
        "scripts/rainyun.py",
        "rainyun.py",
        "rainyun",
    )
    for selector in selectors:
        if selector == "*" or any(
            fnmatch.fnmatchcase(candidate, selector) for candidate in candidates
        ):
            return True, "已匹配通知选择器"
    return False, "未被 QINGLONG_NOTIFY_SCRIPTS 选中"


def notifier_paths(filename):
    paths = []
    notify_dir = os.environ.get("QINGLONG_NOTIFY_DIR")
    if notify_dir:
        paths.append(Path(notify_dir) / filename)
    paths.extend(
        (Path("/ql/data/scripts") / filename, Path("/ql/scripts") / filename)
    )
    seen = set()
    for path in paths:
        try:
            resolved = path.resolve()
            exists = resolved.is_file()
        except (OSError, RuntimeError, ValueError):
            continue
        if resolved not in seen and exists:
            seen.add(resolved)
            yield str(resolved)


def notification_body(summary):
    dry_run = summary["mode"] == "dry-run"
    mode = "断网预演" if dry_run else "正式运行"
    success_label = "预演通过" if dry_run else "成功"
    lines = [
        f"{mode}；账号总数 {summary['accounts']}，"
        f"{success_label} {summary['success']}，失败 {summary['failed']}，"
        f"停用跳过 {summary['skipped']}，配置错误 {summary['configurationErrors']}",
    ]
    for name, counts in summary["task_details"].items():
        outcomes = "，".join(f"{label} {counts[key]}" for key, label in OUTCOME_LABELS.items())
        lines.append(f"{name}：{outcomes}")
    for item in summary["accountResults"]:
        details = [f"签到{OUTCOME_LABELS[item['taskStates']['每日签到']]}"]
        if item.get("dailyStatusConfirmed"):
            details.append("官方签到状态已完成")
        if "points" in item:
            details.append(f"积分 {item['points']}，约 {item['approximateCny']} 元")
        if "checkinPointsDelta" in item:
            details.append(f"签到前后积分变化 {item['checkinPointsDelta']}")
        if "renewal" in item:
            counts = item["renewal"]
            details.append(
                f"续费服务器 {counts['renewed']} 台，安全跳过 {counts['skipped']} 台，"
                f"失败 {counts['failed']} 台"
            )
        details.extend(f"{name}失败（{detail}）" for name, detail in item["taskFailures"].items())
        lines.append(f"账号 {item['account']}：{'；'.join(details)}")
    lines.extend(f"配置错误：{error}" for error in summary["configurationMessages"])
    return "\n".join(lines)


def notify_via_panel(body):
    message = {"title": TITLE, "content": body}
    try:
        with open(os.devnull, "w") as sink, redirect_stdout(sink), redirect_stderr(sink):
            sender = getattr(PANEL_API, "systemNotify", None)
            if not callable(sender):
                return "unavailable"
            try:
                inspect.signature(sender).bind(**message)
            except (TypeError, ValueError):
                result = sender(message)
            else:
                result = sender(**message)
            if inspect.isawaitable(result):
                async def await_delivery():
                    return await asyncio.wait_for(result, timeout=30)

                result = asyncio.run(await_delivery())
            return "failed" if result is False else "sent"
    except BaseException:
        return "failed"


def send_notification(summary, dry_run, *, _ql_footer=""):
    body = (notification_body(summary) + ("\n" + _ql_footer if _ql_footer else ""))
    selected, reason = notification_selected(summary["status"])
    if not selected:
        log(f"⏭️ 通知已跳过：{reason}")
        return "disabled"
    if dry_run:
        log("⏭️ 断网预演：已生成脱敏通知摘要，未调用可能联网的通知渠道")
        return "dry-run-skipped"
    panel_status = notify_via_panel(body)
    if panel_status != "unavailable":
        log_notification_result(panel_status, "QLAPI.systemNotify")
        return panel_status

    # 只有通知入口不可用时才尝试下一个；一旦调用过发送器，不重复发送。
    python_wrapper = """
import importlib
import importlib.util
import sys

search_path, path, title, body = sys.argv[1:]
sys.path.insert(0, search_path)
try:
    if path:
        spec = importlib.util.spec_from_file_location("qinglong_notify", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    else:
        module = importlib.import_module("notify")
    sender = getattr(module, "send", None)
except Exception:
    raise SystemExit(2) from None
if not callable(sender):
    raise SystemExit(2)
try:
    if sender(title, body) is False:
        raise SystemExit(3)
except BaseException:
    raise SystemExit(3) from None
"""
    for path in ("", *notifier_paths("notify.py")):
        command = [sys.executable, "-B", "-c", python_wrapper, sys.path[0], path, TITLE, body]
        status = run_notifier(command)
        if status != "unavailable":
            log_notification_result(status, "Python")
            return status

    node = shutil.which("node")
    if node:
        wrapper = (
            "let m;try{m=require(process.argv[1]);}catch{process.exit(2);}"
            "const f=typeof m==='function'?m:(m.sendNotify||m.send);"
            "if(typeof f!=='function')process.exit(2);"
            "Promise.resolve().then(()=>f(process.argv[2],process.argv[3]))"
            ".then(result=>process.exit(result===false?3:0)).catch(()=>process.exit(3));"
        )
        for path in notifier_paths("sendNotify.js"):
            status = run_notifier([node, "-e", wrapper, path, TITLE, body])
            if status != "unavailable":
                log_notification_result(status, "JavaScript")
                return status
    log("⚠️ 通知不可用；业务退出码保持不变")
    return "unavailable"


def log_notification_result(status, channel):
    if status == "sent":
        log(f"✅ {channel} 通知调用完成")
    else:
        log(f"⚠️ {channel} 通知调用失败；业务退出码保持不变")


def run_notifier(command):
    env = os.environ.copy()
    for name in ("RAINYUN_ACCOUNT", "rainyun_ck", "RAINYUN_USER", "RAINYUN_PASS"):
        env.pop(name, None)
    try:
        result = subprocess.run(
            command,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
            check=False,
        )
        if result.returncode == 0:
            return "sent"
        return "unavailable" if result.returncode == 2 else "failed"
    except (OSError, ValueError):
        return "unavailable"
    except subprocess.SubprocessError:
        return "failed"


def record_csv_history(results, dry_run):
    path = os.environ.get("RAINYUN_LOG_PATH")
    if not path or not path.strip():
        return "disabled"
    if dry_run:
        log("⏭️ 断网预演：跳过本地签到历史写入")
        return "dry-run-skipped"
    if not results:
        log("⏭️ 本轮没有账号签到阶段可写入历史")
        return "skipped"

    header = ("date", "account", "status")
    try:
        import fcntl

        flags = os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_NONBLOCK | os.O_NOFOLLOW
        with open(path, "a+", encoding="utf-8", newline="",
                  opener=lambda name, _: os.open(name, flags, 0o600)) as output:
            if not stat.S_ISREG(os.fstat(output.fileno()).st_mode):
                raise ValueError("not a regular file")
            fcntl.flock(output, fcntl.LOCK_EX | fcntl.LOCK_NB)
            output.seek(0)
            first_line = output.readline(128)
            if first_line and first_line not in (",".join(header) + "\n", ",".join(header) + "\r\n"):
                raise ValueError("unexpected CSV header")
            writer = csv.writer(output)
            if not first_line:
                writer.writerow(header)
            else:
                size = os.fstat(output.fileno()).st_size
                if os.pread(output.fileno(), 1, size - 1) != b"\n":
                    output.write("\r\n")
            now = stamp()
            writer.writerows(
                (now, item["account"], item["taskStates"]["每日签到"]) for item in results
            )
    except (ImportError, OSError, ValueError):
        log("⚠️ 签到历史写入失败，请检查配置的文件路径、权限和表头；业务退出码保持不变")
        return "failed"
    log(f"✅ 本地签到历史已追加 {len(results)} 条")
    return "written"


def empty_stats(total):
    return {
        "total": total,
        "success": 0,
        "alreadyComplete": 0,
        "skipped": 0,
        "failed": 0,
    }


def record_step(stats, account_index, number, total, name, state, detail, started):
    stats[state] += 1
    icon = {
        "success": "✅",
        "alreadyComplete": "☑️",
        "skipped": "⏭️",
        "failed": "❌",
    }[state]
    elapsed = time.monotonic() - started
    log(
        f"{icon} 账号 {account_index} 阶段 {number}/{total} {name}："
        f"{detail}；耗时 {elapsed:.2f} 秒"
    )


def run_account(index, account, settings, dry_run):
    account_started = time.monotonic()
    actions = TASK_NAMES
    if account.enabled and not account.auto_renew:
        actions = TASK_NAMES[:3] + TASK_NAMES[4:]
    stats = empty_stats(len(actions))
    task_states = dict.fromkeys(TASK_NAMES, "skipped")
    task_failures = {}
    client = None if dry_run or not account.enabled else RainyunHTTP(
        account, settings.timeout, settings.read_retries
    )
    logged_in = False
    daily_status_confirmed = False
    points_before_checkin = None
    checkin_points_delta = None
    points_result = None
    renewal_result = None
    workflow_ok = True
    log(f"--- 账号 {index} ---")

    for number, action in enumerate(actions, 1):
        step_started = time.monotonic()
        state = "skipped"
        detail = "前置阶段失败，跳过"
        if not account.enabled:
            detail = "账号已停用，未执行"
        elif dry_run:
            detail = "DRY_RUN_OK：参数与执行计划已验证，未发起网络请求"
            if action == "每日签到":
                if settings.verify_daily_status:
                    detail += "，正式执行时会在签到前查询状态并在提交后复核"
                if settings.report_checkin_points_delta:
                    detail += "，提交前读取余额以报告签到前后积分变化"
            elif action == "查询积分":
                detail += f"，只读临时错误最多重试 {settings.read_retries} 次"
        elif action == "登录":
            try:
                result = client.login()
                logged_in = True
                state, detail = "success", "业务码确认成功"
                identity = public_identity(result, client)
                if identity:
                    log(f"账号 {index} 官方身份：{identity}")
            except TaskError as exc:
                state, detail = "failed", str(exc)
                workflow_ok = False
        elif action == "退出登录":
            if not logged_in:
                detail = "未创建登录会话，跳过"
            else:
                try:
                    client.logout()
                    state, detail = "success", "业务码确认成功，登录会话已退出"
                except TaskError as exc:
                    state, detail = "failed", str(exc)
                    workflow_ok = False
        elif not workflow_ok:
            pass
        elif action == "每日签到":
            try:
                if settings.verify_daily_status and client.daily_status() == 2:
                    daily_status_confirmed = True
                    state, detail = "alreadyComplete", "官方状态确认今日任务已完成"
                else:
                    if settings.report_checkin_points_delta:
                        try:
                            _, points_before_checkin = client.query_user()
                        except TaskError as exc:
                            log(f"⚠️ 账号 {index} 签到前余额获取失败，继续签到：{exc}")
                    result = client.signin()
                    if settings.verify_daily_status:
                        if client.daily_status() != 2:
                            raise TaskError("签到提交后，官方状态仍为待领取")
                        daily_status_confirmed = True
                    message = result.get("message", "")
                    if settings.verify_daily_status and not message:
                        message = result.get("msg", "")
                    already = isinstance(message, str) and any(
                        word in message for word in ("已签到", "已完成", "重复")
                    )
                    if already:
                        state, detail = "alreadyComplete", "今日任务已完成"
                    else:
                        state, detail = "success", "成功签到并领取积分"
                    if daily_status_confirmed:
                        detail += "，官方状态已复核"
            except TaskError as exc:
                state, detail = "failed", str(exc)
                workflow_ok = False
        elif action == "查询积分":
            try:
                result, points = client.query_user()
                points_result = points
                state, detail = "success", f"积分查询成功：{points}，约 {points / 2000:.2f} 元"
                if points_before_checkin is not None and task_states["每日签到"] == "success":
                    delta = points - points_before_checkin
                    if valid_number(delta):
                        checkin_points_delta = delta
                        detail += f"，签到前后积分变化 {checkin_points_delta}"
                identity = public_identity(result, client)
                if identity:
                    log(f"账号 {index} 官方身份：{identity}")
            except TaskError as exc:
                state, detail = "failed", str(exc)
                workflow_ok = False
        elif action == "检查并续费服务器":
            try:
                counts = run_auto_renew(client, settings)
                renewal_result = counts
                if counts["failed"]:
                    state = "failed"
                    workflow_ok = False
                elif counts["renewed"]:
                    state = "success"
                elif counts["total"] == 0:
                    state = "alreadyComplete"
                else:
                    state = "skipped"
                detail = (
                    f"服务器总数 {counts['total']}，已续费 {counts['renewed']}，"
                    f"安全跳过 {counts['skipped']}，失败 {counts['failed']}"
                )
                if counts.get("stoppedAfterUnconfirmedRenewal"):
                    detail += "，续费结果无法确认，已停止该账号剩余续费"
            except TaskError as exc:
                state, detail = "failed", str(exc)
                workflow_ok = False
        record_step(
            stats, index, number, len(actions), action, state, detail, step_started
        )
        task_states[action] = "already_complete" if state == "alreadyComplete" else state
        if state == "failed":
            task_failures[action] = detail

    ok = stats["failed"] == 0
    if not account.enabled:
        status = "skipped"
    else:
        status = "dry-run" if dry_run and ok else "success" if ok else "failure"
    result = {
        "account": index,
        "status": status,
        "autoRenew": account.auto_renew,
        "steps": stats,
        "taskStates": task_states,
        "taskFailures": task_failures,
        "durationSeconds": round(time.monotonic() - account_started, 3),
    }
    if daily_status_confirmed:
        result["dailyStatusConfirmed"] = True
    if points_result is not None:
        result["points"] = points_result
        result["approximateCny"] = f"{points_result / 2000:.2f}"
    if checkin_points_delta is not None:
        result["checkinPointsDelta"] = checkin_points_delta
    if renewal_result is not None:
        result["renewal"] = renewal_result
    log(
        f"账号 {index} 统计：总任务 {stats['total']}，成功 {stats['success']}，"
        f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，"
        f"失败 {stats['failed']}；耗时 {result['durationSeconds']} 秒"
    )
    return result, ok


def main():
    started = time.monotonic()
    dry_run = env_enabled("RAINYUN_DRY_RUN")
    raw_accounts, legacy_docker_account = account_input()
    accounts, account_errors = parse_accounts(raw_accounts)
    settings_error = None
    try:
        settings = load_settings(legacy_docker_account)
    except TaskError as exc:
        settings = Settings()
        settings_error = str(exc)

    has_account_value = bool(raw_accounts.strip())
    invalid_account_count = len(account_errors) if has_account_value else 0
    enabled_account_count = sum(account.enabled for account in accounts)
    if not accounts and not account_errors:
        account_errors.append("旧版账号数组不能为空")
    elif accounts and not enabled_account_count:
        account_errors.append("没有启用的账号")
    configured_account_count = len(accounts) + invalid_account_count
    summary = {
        "task": TITLE,
        "applicationKey": APPLICATION_KEY,
        "mode": "dry-run" if dry_run else "live",
        "startedAt": stamp(),
        "accounts": configured_account_count,
        "success": 0,
        "failed": invalid_account_count,
        "skipped": len(accounts) - enabled_account_count,
        "configurationErrors": len(account_errors) + (1 if settings_error else 0),
        "configurationMessages": account_errors + ([settings_error] if settings_error else []),
        "steps": empty_stats(0),
        "task_details": {name: dict.fromkeys(OUTCOME_LABELS, 0) for name in TASK_NAMES},
        "accountResults": [],
    }
    log(f"===== {TITLE} =====")
    log(f"🚀 开始时间：{summary['startedAt']}")
    log(f"运行模式：{'断网预演' if dry_run else '正式执行'}")
    log(f"账号数量：{configured_account_count}")
    for error in account_errors:
        log(f"❌ 配置错误：{error}")
    if settings_error:
        log(f"❌ 配置错误：{settings_error}")

    if not settings_error:
        log(
            f"请求超时：{settings.timeout} 秒；"
            f"账号间随机等待上限：{settings.account_stagger_seconds} 秒"
        )
        previous_enabled_account = False
        for fallback_index, account in enumerate(accounts, 1):
            index = account.position or fallback_index
            if (
                account.enabled and not dry_run and previous_enabled_account
                and settings.account_stagger_seconds
            ):
                upper = settings.account_stagger_seconds
                delay = random.randint(min(5, upper), upper)
                log(f"⏳ 账号 {index}：随机等待 {delay} 秒后开始")
                time.sleep(delay)
            result, ok = run_account(index, account, settings, dry_run)
            if account.enabled:
                previous_enabled_account = True
                summary["success" if ok else "failed"] += 1
            summary["accountResults"].append(result)
            for key in summary["steps"]:
                summary["steps"][key] += result["steps"][key]
            for name, state in result["taskStates"].items():
                summary["task_details"][name][state] += 1
    elif accounts:
        summary["failed"] += enabled_account_count

    csv_results = [item for item in summary["accountResults"] if item["status"] != "skipped"]
    summary["csvLog"] = record_csv_history(csv_results, dry_run)
    failed = bool(summary["failed"] or summary["configurationErrors"])
    if summary["configurationErrors"]:
        summary["status"] = "configuration-error"
    elif failed and summary["success"]:
        summary["status"] = "partial-failure"
    elif failed:
        summary["status"] = "failure"
    elif dry_run:
        summary["status"] = "dry-run"
    else:
        summary["status"] = "success"

    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    summary["notification"] = send_notification(summary, dry_run, _ql_footer=_ql_run_footer)
    summary["finishedAt"] = stamp()
    summary["durationSeconds"] = round(time.monotonic() - started, 3)
    log("----------------------------------------")
    success_label = "预演通过" if dry_run else "成功"
    log(
        f"任务统计：账号总数 {summary['accounts']}，{success_label} {summary['success']}，"
        f"失败 {summary['failed']}，停用跳过 {summary['skipped']}，"
        f"配置错误 {summary['configurationErrors']}；"
        f"子任务 {summary['steps']}"
    )
    for name, counts in summary["task_details"].items():
        outcomes = "，".join(f"{label} {counts[key]}" for key, label in OUTCOME_LABELS.items())
        log(f"{name}：{outcomes}")
    log(
        f"完成时间：{summary['finishedAt']}；总耗时 {summary['durationSeconds']} 秒；"
        f"通知：{summary['notification']}；最终状态：{summary['status']}"
    )
    print(
        "TASK_SUMMARY="
        + json.dumps(summary, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )
    print(_ql_run_footer, flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
