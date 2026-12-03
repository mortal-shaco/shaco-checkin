#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: AnyRouter 每日签到
# cron: 6,42 9 * * *
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
#
# 来源：FallingMY/anyrouter-signin anyrouter_signin.py（MIT）
# https://github.com/FallingMY/anyrouter-signin
# 提交：7aef47ae689834e10940a73fdd39f52deb463031
# 合并来源：TerrySiu98/anyrouter-signin signin.py（MIT）
# https://github.com/TerrySiu98/anyrouter-signin
# 提交：8ddb707cc960cf5f18ff1e3b44f0d5430dbb6c1c
#
# MIT License
#
# Copyright (c) 2026 Falling_MY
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
"""AnyRouter（https://anyrouter.top）每日签到 - 青龙维护版。

功能与兼容性清点：
- 原始 signin.py：COOKIES 会话签到，BASE_URL 中转，可选 Telegram；未声明 cron。
- 相关源码：密码登录、WAF、会话缓存、网络重试；原建议每日 09:00。
- 现有维护版：密码登录、WAF、官方身份、多账号、日志、通知、断网预演。
- 本次将缺少的 Cookie 方式合入同一个维护脚本，不建立并行产品任务。
- 保留现有维护版全部能力、默认官方地址和 09:00 元数据；既有青龙 09:06 任务无需改动。
- 原始第三方默认中转会泄露 Cookie，移除该默认地址；BASE_URL 仅接受官方 HTTPS 地址。
- 会话仅在内存，不读写 config.json、缓存或用户目录；不下载或调用外部应用完成业务。

参数与获取：
ANYROUTER_ACCOUNTS：每个非空行一个账号；用户名|密码（仅分割首个竖线），
或一行 JSON 对象 {"cookie":"完整 Cookie 或 session 值","uid":"可选公开用户编号"}。
密码在 https://anyrouter.top 注册时设置；Cookie 在本人登录后浏览器开发者工具的
网络面板中，从官方 /api/user/sign_in 请求头 Cookie 获取；若请求含 new-api-user，
将该公开编号填入 uid。同一行不得混用两种认证方式。Cookie 会过期，切勿分享。
COOKIES：旧版 Cookie 变量兼容入口，仅当规范变量未设置时使用；也必须每行一个账号，
不再支持 ||| 分隔账号。不要用 & 或 @ 分隔账号。
ANYROUTER_TIMEOUT：HTTPS 请求超时秒数，默认 20，范围 5..60。
ANYROUTER_DRY_RUN=1：完全断网预演，不验证凭据或真实业务，不调用 Telegram。
QINGLONG_NOTIFY / QINGLONG_NOTIFY_SCRIPTS / QINGLONG_NOTIFY_DIR：青龙通知策略。
TG_BOT_TOKEN / TG_CHAT_ID：旧版可选 Telegram 通知；从 BotFather 与本人聊天获取；
仅显式配置两项且青龙全局通知允许时附加发送，断网预演不投递远程通知。
副作用仅为登录会话、每日签到领奖及启用的通知；无公开发帖或自动安装。
"""


import fnmatch
import http.cookiejar
import json
import math
import os
import re
import shutil
import subprocess
import ssl
import smtplib
from email.mime.text import MIMEText
from datetime import datetime
import sys
import time
import urllib.error
import urllib.request
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TITLE = "AnyRouter 每日签到"
CATALOG_ID = "71b8e4efd81a4495"
BASE_URL = "https://anyrouter.top"
LOGIN_PATH = "/api/user/login"
SIGN_PATH = "/api/user/sign_in"
DEFAULT_TIMEOUT = 20
MAX_BYTES = 65536
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
STATES = ("success", "alreadyComplete", "skipped", "failure")
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
ALREADY_MARKERS = (
    "已签到",
    "已经签到",
    "重复签到",
    "今日已签",
    "签到过",
    "already checked in",
    "already signed in",
    "already signed",
)
IDENTITY_KEYS = (
    "nickname",
    "nickName",
    "display_name",
    "displayName",
    "username",
    "userName",
    "name",
    "nick",
    "uid",
    "userId",
    "user_id",
    "id",
)

BROWSER_HEADERS = {
    "accept": "application/json",
    "accept-language": "zh-CN,zh;q=0.9,en;q=0.8",
    "cache-control": "no-store",
    "user-agent": "AnyRouter-Qinglong/1.0",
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


class SafeError(Exception):
    """只允许固定的脱敏说明进入日志。"""


class ServiceStop(SafeError):
    pass


def clock() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def log(text: str) -> None:
    print("[{}] {}".format(time.strftime("%H:%M:%S"), text), flush=True)


def _ql_log_task_counts(stats):
    log(f"✅ 成功：{stats['success']}")
    log(f"☑️ 已完成：{stats['alreadyComplete']}")
    log(f"⏭️ 跳过：{stats['skipped']}")
    log(f"❌ 失败：{stats['failure']}")


def _ql_log_status(status):
    return {
        "success": "成功", "alreadyComplete": "已完成", "skipped": "已跳过",
        "partial-failure": "部分失败", "failure": "失败", "dry-run": "断网预演",
        "configuration-error": "配置错误",
    }.get(status, status)



def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def resolve_timeout() -> float:
    raw = env("ANYROUTER_TIMEOUT")
    if not raw:
        return float(DEFAULT_TIMEOUT)
    try:
        value = float(raw)
    except ValueError as exc:
        raise SafeError("ANYROUTER_TIMEOUT 须为数字秒数") from exc
    if not math.isfinite(value) or value < 5 or value > 60:
        raise SafeError("ANYROUTER_TIMEOUT 须在 5 到 60 秒之间")
    return value


def compact(value: Any, limit: int = 160) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:limit]


def normalize_cookie(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SafeError("Cookie 为空或类型错误")
    value = value.strip()
    if any(ord(ch) < 32 or ord(ch) > 126 for ch in value):
        raise SafeError("Cookie 含不支持的字符")
    value = value if "=" in value else "session=" + value
    # 完整请求 Cookie；不接受 Set-Cookie 属性或跨账号分隔符。
    if "|||" in value:
        raise SafeError("Cookie 账号必须使用换行分隔")
    for pair in value.split(";"):
        if not pair.strip():
            continue
        if "=" not in pair or not pair.split("=", 1)[0].strip():
            raise SafeError("Cookie 格式错误")
    return value


def parse_accounts(raw: str, cookie_alias: bool = False) -> List[Dict[str, str]]:
    accounts: List[Dict[str, str]] = []
    for line in raw.splitlines():
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        try:
            if cookie_alias or text.startswith("{"):
                if cookie_alias:
                    item = {"cookie": text}
                else:
                    try:
                        item = json.loads(text)
                    except ValueError:
                        raise SafeError("账号 JSON 格式错误") from None
                    if not isinstance(item, dict) or set(item) - {"cookie", "uid"}:
                        raise SafeError("Cookie 账号仅接受 cookie 与可选 uid 字段")
                cookie = normalize_cookie(item.get("cookie", ""))
                uid = item.get("uid", "")
                if isinstance(uid, bool) or not isinstance(uid, (str, int)):
                    raise SafeError("uid 应为公开用户编号")
                uid = str(uid).strip()
                if uid and not re.fullmatch(r"[0-9]{1,20}", uid):
                    raise SafeError("uid 应为十进制公开用户编号")
                accounts.append({"cookie": cookie, "uid": uid})
            else:
                if "|" not in text:
                    raise SafeError("账号行缺少分隔符；格式为 用户名|密码")
                username, password = text.split("|", 1)
                username, password = username.strip(), password.strip()
                if not username or not password:
                    raise SafeError("用户名或密码为空")
                if any(ord(ch) < 32 for ch in username + password):
                    raise SafeError("账号行含控制字符")
                accounts.append({"username": username, "password": password})
        except SafeError as error:
            accounts.append({"error": str(error)})
    return accounts


def business_message(payload: Any) -> str:
    if not isinstance(payload, dict):
        return ""
    for key in ("message", "msg", "errorMsg", "error_msg", "tip", "desc"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return compact(value)
    data = payload.get("data")
    if isinstance(data, dict):
        for key in ("message", "msg", "tip", "desc"):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                return compact(value)
    if isinstance(data, str):
        return compact(data)
    return ""


def classify_sign(payload: Any) -> Tuple[str, str]:
    if not isinstance(payload, dict):
        return "failure", "响应不是可解析的业务对象"
    message = business_message(payload)
    lowered = message.lower()
    if any(marker.lower() in lowered for marker in ALREADY_MARKERS):
        return "alreadyComplete", "今日已签到（业务提示）"
    if payload.get("success") is True:
        detail = "签到成功（业务字段已核实）"
        return "success", detail
    if message:
        return "failure", "签到业务失败"
    return "failure", "签到业务失败（缺少可核实成功字段）"


class AccountRunner:
    def __init__(self, number: int) -> None:
        self.number = number
        self.started = time.monotonic()
        self.stats = dict.fromkeys(STATES, 0)
        self.status = "failure"

    def display(self) -> str:
        return str(self.number)

    def stage(self, number: int, name: str, operation):
        started = time.monotonic()
        phase_total = getattr(self, "_ql_log_phase_count", None)
        position = f"[{number}/{phase_total}]" if phase_total else f"阶段 {number}"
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
            log(
                f"{ICONS.get(state, ICONS['failure'])} {position} {name} · {detail} · "
                f"{time.monotonic() - started:.2f} 秒"
            )

    def skip(self, number: int, name: str, reason: str) -> None:
        self.stage(number, name, lambda: ("skipped", reason, None))

    def finish(self) -> None:
        counter = getattr(self, "_ql_log_account_count", None)
        account_marker = f"{self.number}/{counter}" if counter else str(self.number)
        log(f"📊 === 账号 {account_marker} 任务统计 ===")
        identity = self.display()
        if identity and identity not in {str(self.number), f"账号{self.number}"}:
            log(f"👤 账号标识：{identity}")
        log(f"📋 总数：{sum(self.stats.values())}")
        _ql_log_task_counts(self.stats)
        log(f"⏱️ 账号耗时：{time.monotonic() - self.started:.2f} 秒")
        log(f"🎉 账号状态：{_ql_log_status(self.status)}")


class OfficialRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ServiceStop("官方 API 返回跳转，停止本轮后续请求，请在官网核对登录状态")


class AnyRouterClient:
    def __init__(self, timeout: float, base_url: str = BASE_URL) -> None:
        self.timeout = timeout
        self.base_url = base_url
        self.hostname = urllib.parse.urlsplit(base_url).hostname
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookies),
            urllib.request.ProxyHandler({}),
            OfficialRedirectHandler(),
        )

    def _set_cookie(self, name: str, value: str) -> None:
        cookie = http.cookiejar.Cookie(
            version=0,
            name=name,
            value=value,
            port=None,
            port_specified=False,
            domain=self.hostname,
            domain_specified=False,
            domain_initial_dot=False,
            path="/",
            path_specified=True,
            secure=True,
            expires=None,
            discard=True,
            comment=None,
            comment_url=None,
            rest={},
            rfc2109=False,
        )
        self.cookies.set_cookie(cookie)

    def _request_once(
        self,
        url: str,
        *,
        method: str,
        headers: Dict[str, str],
        body: Optional[bytes],
    ) -> Tuple[int, str, bytes]:
        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                status = getattr(response, "status", 200)
                content_type = response.headers.get("content-type", "")
                raw = response.read(MAX_BYTES + 1)
        except urllib.error.HTTPError as error:
            status = error.code
            content_type = error.headers.get("content-type", "") if error.headers else ""
            try:
                raw = error.read(MAX_BYTES + 1)
            except Exception:
                raw = b""
            finally:
                error.close()
        except ServiceStop:
            raise
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, ssl.SSLError):
                raise ServiceStop("官方 HTTPS 握手未通过，停止本轮后续请求") from None
            raise SafeError("网络、超时或连接失败") from None
        except (OSError, ValueError):
            raise SafeError("网络、超时或连接失败") from None
        if len(raw) > MAX_BYTES:
            raise SafeError("响应超过大小限制")
        return status, content_type, raw

    def request_json(
        self,
        path: str,
        *,
        method: str = "POST",
        headers: Optional[Dict[str, str]] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Tuple[int, Any]:
        url = self.base_url + path
        request_headers = dict(BROWSER_HEADERS)
        request_headers['origin'] = self.base_url
        if headers:
            request_headers.update(headers)
        body = None
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            request_headers.setdefault("content-type", "application/json")
        status, content_type, raw = self._request_once(
            url, method=method, headers=request_headers, body=body
        )
        if status in {403, 429} or 300 <= status < 400:
            raise ServiceStop(f"服务要求验证或限制访问（HTTP {status}），停止后续请求")
        if "text/html" in content_type.lower() or raw.lstrip()[:15].lower().startswith((b"<html", b"<!doctype")):
            raise ServiceStop("服务返回登录或验证页面，请在官网办理，停止后续请求")
        if not raw:
            return status, None
        if "application/json" not in content_type.lower() and not raw.lstrip().startswith(
            (b"{", b"[")
        ):
            raise SafeError("响应不是可解析的业务 JSON")
        try:
            result = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeError) as exc:
            raise SafeError("响应不是合法 JSON") from exc
        if re.search(r"验证码|安全验证|需要验证|验证身份|访问限制|操作频繁|风控|captcha|verification required|too many requests",
                     business_message(result), re.IGNORECASE):
            raise ServiceStop("服务要求验证或限流，请在官网办理，停止后续请求")
        return status, result


def do_login(client: AnyRouterClient, username: str, password: str) -> str:
    headers = {
        "content-type": "application/json",
        "new-api-user": "-1",
        "referer": client.base_url + "/login",
    }
    status, result = client.request_json(
        LOGIN_PATH,
        method="POST",
        headers=headers,
        payload={"username": username, "password": password},
    )
    if status in (401, 403):
        raise SafeError("登录凭据无效或没有访问权限")
    if status != 200:
        raise SafeError("登录请求失败（HTTP {}）".format(status))
    if not isinstance(result, dict):
        raise SafeError("登录响应无法解析")
    if result.get("success") is not True:
        message = business_message(result)
        if any(word in message for word in ("密码", "账号", "用户", "凭证", "登录")):
            raise SafeError("登录业务失败（账号或密码可能无效）")
        raise SafeError("登录业务失败")
    data = result.get("data") if isinstance(result.get("data"), dict) else {}
    user_id = data.get("id") if isinstance(data, dict) else None
    if user_id is None or (isinstance(user_id, bool) or not str(user_id).strip()):
        raise SafeError("登录成功但未返回可公开用户标识")
    return str(user_id)


def do_sign(client: AnyRouterClient, user_id: str = "") -> Tuple[str, str]:
    headers = {
        "referer": client.base_url + "/console",
        "content-type": "application/json",
    }
    if user_id:
        headers["new-api-user"] = str(user_id)
    status, result = client.request_json(
        SIGN_PATH, method="POST", headers=headers, payload=None
    )
    if status in (401, 403):
        raise SafeError("签到凭据无效或会话已过期")
    if status != 200:
        raise SafeError("签到请求失败（HTTP {}）".format(status))
    state, detail = classify_sign(result)
    if state == "failure":
        raise SafeError(detail)
    return state, detail


def run_account(runner: AccountRunner, item: Dict[str, str], timeout: float,
                dry_run: bool, seen_users: set, base_url: str = BASE_URL) -> None:
    def parameter_check():
        if "error" in item:
            raise SafeError(item["error"])
        return "success", "凭据本地格式检查通过，内容不输出", None

    runner.stage(1, "参数检查", parameter_check)
    if dry_run:
        runner.skip(2, "登录获取会话", "断网预演：不请求登录接口或发送 Cookie")
        runner.skip(3, "公开身份", "断网预演：无官方身份返回")
        runner.skip(4, "提交每日签到", "断网预演：不请求签到接口")
        runner.status = "dry-run"
        log("账号 {}：断网预演通过；未验证真实凭据或业务结果".format(runner.display()))
        return

    client = AnyRouterClient(timeout, base_url)
    user_box: Dict[str, str] = {}
    if "cookie" in item:
        for pair in item["cookie"].split(";"):
            if pair.strip():
                name, value = pair.strip().split("=", 1)
                client._set_cookie(name.strip(), value.strip())
        user_box["user_id"] = item["uid"]
        runner.skip(2, "登录获取会话", "使用显式提供的 Cookie，不请求密码登录")
        runner.skip(3, "公开身份", "等待签到响应中的官方公开身份")
    else:
        def login_stage():
            user_id = do_login(client, item["username"], item["password"])
            user_box["user_id"] = user_id
            return "success", "官方已确认本人会话", user_id
        runner.stage(2, "登录获取会话", login_stage)
        runner.stage(3, "核对账号状态", lambda: ("success", "官方返回有效账号标识", None))

    user_id = user_box["user_id"]
    if user_id and user_id in seen_users:
        runner.skip(4, "提交每日签到", "规范变量和旧配置中的同一账户已处理")
        runner.status = "skipped"
        return
    if user_id:
        seen_users.add(user_id)

    def sign_stage():
        state, detail = do_sign(client, user_id)
        return state, detail, None
    runner.stage(4, "提交每日签到", sign_stage)
    runner.status = "alreadyComplete" if runner.stats["alreadyComplete"] else "success"


PY_NOTIFY_RUNNER = r'''
import importlib, importlib.util, json, os, socket, subprocess, sys
specification = json.loads(sys.stdin.read())
if specification["dry_run"]:
    def denied(*args, **kwargs):
        raise RuntimeError("dry-run forbids network and external processes")
    class OfflineSocket(socket.socket):
        connect = denied
        connect_ex = denied
        sendto = denied
        sendmsg = denied
    socket.socket = OfflineSocket
    socket.create_connection = denied
    socket.getaddrinfo = denied
    subprocess.Popen = denied
    os.system = denied
    os.popen = denied
    for name in dir(os):
        if name.startswith(("exec", "spawn")) or name in ("fork", "forkpty", "posix_spawn", "posix_spawnp"):
            setattr(os, name, denied)
sys.path.insert(0, specification["directory"])
module = None
if specification["path"] is None:
    try:
        module = importlib.import_module("notify")
    except ModuleNotFoundError as error:
        sys.exit(3 if error.name == "notify" else 1)
else:
    spec = importlib.util.spec_from_file_location("qinglong_notify_adapter", specification["path"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
sender = getattr(module, "send", None)
if not callable(sender):
    sys.exit(3)
result = sender(specification["title"], specification["body"])
sys.exit(1 if result is False else 0)
'''

JS_NOTIFY_RUNNER = r'''
const fs = require('fs');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
if (input.dry_run) {
  const denied = () => { throw new Error('dry-run forbids network and external processes'); };
  require('net').Socket.prototype.connect = denied;
  require('dgram').createSocket = denied;
  for (const name of ['http', 'https']) {
    require(name).request = denied;
    require(name).get = denied;
  }
  require('tls').connect = denied;
  require('http2').connect = denied;
  const dns = require('dns');
  for (const key of Object.keys(dns)) if (typeof dns[key] === 'function') dns[key] = denied;
  for (const key of Object.keys(dns.promises)) if (typeof dns.promises[key] === 'function') dns.promises[key] = denied;
  const cp = require('child_process');
  for (const key of ['spawn', 'spawnSync', 'exec', 'execSync', 'execFile', 'execFileSync', 'fork']) cp[key] = denied;
  require('worker_threads').Worker = denied;
  globalThis.fetch = denied;
}
Promise.resolve().then(() => require(input.path).sendNotify(input.title, input.body))
  .then(result => process.exit(result === false ? 1 : 0))
  .catch(() => process.exit(1));
'''


def notification_enabled() -> Tuple[bool, str]:
    switch = env("QINGLONG_NOTIFY", "auto").lower() or "auto"
    if switch in FALSE_VALUES:
        return False, "全局通知已关闭"
    if switch in TRUE_VALUES:
        return True, "全局通知已启用"
    if switch != "auto":
        return False, "通知开关无效，仅允许 auto 或布尔值"
    selectors = re.split(r"[,;\s]+", env("QINGLONG_NOTIFY_SCRIPTS"))
    script = Path(__file__).resolve()
    identities = {
        CATALOG_ID,
        script.name,
        "anyrouter_signin.py",
        "candidate.py",
        "scripts/anyrouter_signin.py",
    }
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            identities.add(script.relative_to(root).as_posix())
        except ValueError:
            pass
    enabled = any(
        selector
        and any(fnmatch.fnmatchcase(identity, selector) for identity in identities)
        for selector in selectors
    )
    return enabled, "已匹配通知选择列表" if enabled else "默认仅通知名单内脚本，本任务未被选择"


def notify(body: str, dry_run: bool) -> str:
    enabled, reason = notification_enabled()
    if not enabled:
        log("通知：⏭️ " + reason)
        return "disabled"
    specification = {
        "title": TITLE,
        "body": body,
        "dry_run": dry_run,
        "directory": str(Path(__file__).resolve().parent),
        "path": None,
    }
    paths = []
    directory = env("QINGLONG_NOTIFY_DIR")
    if directory:
        paths.append(Path(directory).expanduser())
    paths.extend((Path("/ql/data/scripts"), Path("/ql/scripts")))
    adapters = [("python", None)]
    adapters.extend(
        ("python", directory / "notify.py")
        for directory in paths
        if (directory / "notify.py").is_file()
    )
    node = shutil.which("node")
    if node:
        adapters.extend(
            ("javascript", directory / "sendNotify.js")
            for directory in paths
            if (directory / "sendNotify.js").is_file()
        )
    for kind, path in adapters:
        specification["path"] = str(path.resolve()) if path is not None else None
        command = (
            [sys.executable, "-c", PY_NOTIFY_RUNNER]
            if kind == "python"
            else [node, "-e", JS_NOTIFY_RUNNER]
        )
        try:
            result = subprocess.run(
                command,
                input=json.dumps(specification, ensure_ascii=False),
                text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
                check=False,
            )
            if result.returncode == 0:
                log(
                    "通知：✅ 脱敏总结已交给青龙适配器"
                    + ("（断网保护启用）" if dry_run else "")
                )
                return "sent"
        except Exception:
            pass
    log("通知：⚠️ 青龙适配器不可用、投递失败或被断网保护阻止；保留业务退出码")
    return "unavailable-or-failed"


def notify_telegram(body: str, dry_run: bool) -> None:
    token, chat = env("TG_BOT_TOKEN"), env("TG_CHAT_ID")
    if not token and not chat:
        return
    if not notification_enabled()[0]:
        log("Telegram 通知：⏭️ 全局通知策略未启用")
        return
    if dry_run:
        log("Telegram 通知：⏭️ 断网预演，未发送网络请求")
        return
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token) or not chat:
        log("Telegram 通知：⚠️ 参数不完整或格式错误；保留业务退出码")
        return
    payload = json.dumps({"chat_id": chat, "text": TITLE + "\n" + body}).encode("utf-8")
    request = urllib.request.Request("https://api.telegram.org/bot" + token + "/sendMessage",
        data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), OfficialRedirectHandler())
        with opener.open(request, timeout=15) as response:
            raw = response.read(MAX_BYTES + 1)
            ok = len(raw) <= MAX_BYTES and json.loads(raw).get("ok") is True
        log("Telegram 通知：" + ("✅ 已投递脱敏总结" if ok else "⚠️ 投递失败；保留业务退出码"))
    except Exception:
        log("Telegram 通知：⚠️ 投递失败；保留业务退出码")


def legacy_config():
    explicit = env('ANYROUTER_CONFIG')
    path = Path(explicit).expanduser() if explicit else Path(__file__).with_name('config.json')
    if not explicit and not path.is_file():
        return {}
    try:
        with path.open(encoding='utf-8') as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError
        return data
    except (OSError, ValueError, RecursionError):
        raise SafeError('旧账号配置文件不可读或格式无效') from None


def legacy_base(data):
    value = env('ANYROUTER_BASE_URL') if 'ANYROUTER_BASE_URL' in os.environ else data.get('base_url')
    if not isinstance(value, str):
        raise SafeError('旧任务须填写本人可信 HTTPS 站点根地址')
    address = value.strip().rstrip('/')
    try:
        shape = urllib.parse.urlsplit(address)
        valid = (shape.scheme == 'https' and shape.hostname and not shape.username and not shape.password
                 and not shape.path and not shape.query and not shape.fragment and not re.search(r'[\s\\]', address))
        _ = shape.port
    except ValueError:
        valid = False
    if not valid:
        raise SafeError('旧任务地址须为无账号、路径、查询或片段的 HTTPS 根地址')
    return address


def legacy_accounts(data):
    if 'ANYROUTER_COOKIES' in os.environ:
        return parse_accounts(env('ANYROUTER_COOKIES'), cookie_alias=True)
    accounts = data.get('accounts', [])
    if not isinstance(accounts, list):
        raise SafeError('旧账号配置应填写 accounts 数组')
    valid = []
    for account in accounts:
        try:
            if not isinstance(account, dict) or not isinstance(account.get('cookie'), str):
                raise SafeError('旧账号项须填写完整 Cookie')
            cookie = account['cookie'].strip()
            if '=' not in cookie or cookie.lower().startswith('cookie:'):
                raise SafeError('旧账号项须填写完整 Cookie，省略 Cookie: 前缀')
            valid.append({'cookie': normalize_cookie(cookie), 'uid': ''})
        except SafeError as error:
            valid.append({'error': str(error)})
    return valid


def send_legacy_email(data, body, dry):
    config = data.get('email', {})
    if not notification_enabled()[0] or not isinstance(config, dict) or config.get('enabled') is not True:
        return '邮件未启用'
    if dry:
        return '预演跳过邮件'
    keys = ('smtp_user', 'smtp_pass', 'recipient')
    if not all(isinstance(config.get(key), str) and config[key].strip() for key in keys):
        return '邮件配置不完整'
    try:
        message = MIMEText(body, 'plain', 'utf-8')
        message['Subject'] = TITLE + '报告'
        message['From'] = config['smtp_user']
        message['To'] = config['recipient']
        with smtplib.SMTP_SSL(config.get('smtp_server', 'smtp.qq.com'), int(config.get('smtp_port', 465)),
                              timeout=15, context=ssl.create_default_context()) as server:
            server.login(config['smtp_user'], config['smtp_pass'])
            server.send_message(message, from_addr=config['smtp_user'], to_addrs=[config['recipient']])
        return '邮件发送完成'
    except Exception:
        return '邮件发送失败，保留业务退出码'


def official_accounts():
    canonical = env('ANYROUTER_ACCOUNTS')
    legacy = env('COOKIES')
    accounts = parse_accounts(canonical) if canonical else []
    if legacy:
        accounts.extend(parse_accounts(legacy, cookie_alias=True))
    return accounts


def account_key(item):
    if 'username' in item:
        return 'password', item['username'].casefold()
    if 'cookie' in item:
        pairs = tuple(sorted(stripped for part in item['cookie'].split(';') if (stripped := part.strip())))
        return 'cookie', pairs
    return None


def select_workflow(argv, when, dry):
    if argv in (('--official',), ('--legacy',)):
        return argv[0][2:]
    if argv:
        raise SafeError('参数可用 --official 或 --legacy')
    legacy_ready = bool(env('ANYROUTER_COOKIES') or env('ANYROUTER_CONFIG') or Path(__file__).with_name('config.json').is_file())
    if when is None:
        return 'official'
    time_of_day = (when.hour, when.minute)
    if time_of_day == (9, 6):
        return 'official' if official_accounts() else 'skip'
    if time_of_day == (9, 42):
        return 'legacy' if legacy_ready else 'skip'
    if dry:
        return 'legacy' if legacy_ready and not official_accounts() else 'official'
    return 'skip'


def skip_schedule(dry, started):
    elapsed = time.monotonic() - started
    log("📝 账号数量：0")
    log("⏭️ [1/1] 调度校验 · 当前时点无对应账号或任务，可手工指定 --official / --legacy")
    log("=" * 60)
    log("📊 === 汇总统计 ===")
    log("📋 任务统计 · 总数：0")
    _ql_log_task_counts(dict.fromkeys(STATES, 0))
    log("👥 账号统计 · 总数：0")
    log("📢 通知状态：已跳过")
    log(f"⏱️ 总耗时：{elapsed:.2f} 秒")
    log(f"🕐 完成时间：{clock()}")
    log("🎉 最终状态：已跳过")
    log(f"==== {TITLE} 完成 ====")
    footer, _ = random_text(dry_run=True)
    result = {'task': TITLE, 'status': 'schedule-skip', 'mode': 'dry-run' if dry else 'schedule-skip',
              'accounts': 0, 'tasks': dict.fromkeys(STATES, 0), 'durationSeconds': elapsed, 'notification': 'skipped'}
    print('TASK_SUMMARY=' + json.dumps(result, ensure_ascii=False, separators=(',', ':')), flush=True)
    print(footer, flush=True)
    return 0


def main(argv=(), scheduled_at=None) -> int:
    started = time.monotonic()
    started_at = clock()
    dry_setting = env("ANYROUTER_DRY_RUN", "0").lower()
    dry_run = dry_setting in TRUE_VALUES
    accounts_data: List[Dict[str, str]] = []
    timeout = float(DEFAULT_TIMEOUT)
    config_error: Optional[str] = None
    base_url = BASE_URL
    mode = 'configuration'
    mail_config = {}
    disabled_keys = set()

    log(f"==== {TITLE} 开始 ====")
    log(f"🕐 开始时间：{started_at}")
    log(f"🎯 运行模式：{'断网预演' if dry_run else '正式执行'}")

    try:
        if dry_setting not in TRUE_VALUES | FALSE_VALUES | {""}:
            raise SafeError("ANYROUTER_DRY_RUN 配置无效，停止执行")
        timeout = resolve_timeout()
        mode = select_workflow(tuple(argv), scheduled_at, dry_run)
        if mode == 'skip':
            return skip_schedule(dry_run, started)
        if mode == 'legacy':
            mail_config = legacy_config()
            base_url = legacy_base(mail_config)
            accounts_data = legacy_accounts(mail_config)
            parsed = urllib.parse.urlsplit(base_url)
            if parsed.hostname == 'anyrouter.top' and parsed.port in (None, 443):
                disabled_keys = {account_key(row) for row in official_accounts() if 'cookie' in row}
        else:
            if env("BASE_URL", BASE_URL).rstrip("/") != BASE_URL:
                raise SafeError("BASE_URL 仅允许 https://anyrouter.top；停止向第三方发送凭据")
            accounts_data = official_accounts()
        if not accounts_data:
            raise SafeError("ANYROUTER_ACCOUNTS 没有有效账号行")
        log('🧩 模式详情：{}；请求超时：{}秒'.format('旧配置模式' if mode == 'legacy' else '官方账号模式', int(timeout) if timeout.is_integer() else timeout))
    except SafeError as error:
        config_error = str(error)
        log("阶段 0 参数配置：❌ " + config_error)

    log(f"📝 账号数量：{len(accounts_data)}")
    accounts: List[AccountRunner] = []
    seen_users, seen_config = set(), set()
    stopped = False
    if config_error is None:
        for number, item in enumerate(accounts_data, 1):
            log(f"==== 账号 {number}/{len(accounts_data)} 开始 ====")
            runner = AccountRunner(number)
            runner._ql_log_account_count = len(accounts_data)
            runner._ql_log_phase_count = 4
            accounts.append(runner)
            key = account_key(item)
            try:
                if stopped or key and (key in seen_config or key in disabled_keys):
                    reason = "服务要求验证或限制访问" if stopped else "同账号已有规范配置，跳过重复任务"
                    runner.skip(1, "检查是否继续", reason)
                    runner.status = "skipped"
                else:
                    if key:
                        seen_config.add(key)
                    run_account(runner, item, timeout, dry_run, seen_users, base_url)
            except ServiceStop:
                stopped = True
                runner.status = "failure"
            except SafeError:
                runner.status = "failure"
            except Exception:
                runner.status = "failure"
                log("账号 {}：❌ 未预期的本地错误，详情已抑制".format(number))
            finally:
                runner.finish()
                log(f"==== 账号 {number}/{len(accounts_data)} 完成 ====")
                log(f"📊 账号进度：{number}/{len(accounts_data)} ({number / len(accounts_data):.1%})")
            if not stopped and not dry_run and number != len(accounts_data):
                time.sleep(1)

    account_total = len(accounts_data)
    counts = {
        state: sum(a.status == state for a in accounts)
        for state in ("success", "alreadyComplete", "failure", "dry-run", "skipped")
    }
    succeeded = counts["success"] + counts["alreadyComplete"]
    failed = account_total if config_error else counts["failure"]
    exit_code = 1 if config_error or failed else 0
    if config_error:
        status = "configuration-error"
    elif failed and (succeeded or counts["dry-run"]):
        status = "partial-failure"
    elif failed:
        status = "failure"
    elif dry_run:
        status = "dry-run"
    elif counts['skipped'] and not succeeded:
        status = "skipped"
    else:
        status = "success"
    tasks = {key: sum(account.stats[key] for account in accounts) for key in STATES}
    body = (
        "状态：{}；账号总数：{}；成功数：{}；失败数：{}；预演数：{}；跳过：{}；配置错误：{}。".format(
            status,
            account_total,
            succeeded,
            failed,
            counts["dry-run"],
            counts["skipped"],
            "是" if config_error else "否",
        )
    )
    log("阶段 通知：开始")
    notification_started = time.monotonic()
    _ql_run_footer, _ = random_text(dry_run=dry_run or stopped or bool(config_error), timeout=3.0)
    try:
        notification_body = body + "\n" + _ql_run_footer
        notification = notify(notification_body, dry_run)
        if mode == 'legacy':
            log('通知：'+send_legacy_email(mail_config, notification_body, dry_run))
        else:
            notify_telegram(notification_body, dry_run)
    except Exception:
        notification = "unavailable-or-failed"
        log("通知：⚠️ 适配器发现或调用失败；保留业务退出码")
    log("阶段 通知：结束（{:.2f}秒）".format(time.monotonic() - notification_started))
    finished_at = clock()
    elapsed = round(time.monotonic() - started, 2)
    log("=" * 60)
    log("📊 === 汇总统计 ===")
    log(f"📋 任务统计 · 总数：{sum(tasks.values())}")
    _ql_log_task_counts(tasks)
    log(f"👥 账号统计 · 总数：{account_total}")
    log(f"✅ 成功：{counts['success']}")
    log(f"☑️ 已完成：{counts['alreadyComplete']}")
    log(f"⏭️ 跳过：{counts.get('skipped', 0)}")
    log(f"❌ 失败：{failed}")
    log(f"🧪 预演：{counts['dry-run']}")
    log(f"📢 通知状态：{notification}")
    log(f"⏱️ 总耗时：{elapsed:.2f} 秒")
    log(f"🕐 完成时间：{finished_at}")
    log(f"🎉 最终状态：{_ql_log_status(status)}")
    log(f"==== {TITLE} 完成 ====")
    if dry_run and exit_code == 0:
        print("DRY_RUN_OK", flush=True)
    print(
        "TASK_SUMMARY="
        + json.dumps(
            {
                "task": TITLE,
                "mode": "dry-run" if dry_run else "live",
                "status": status,
                "workflow": mode,
                "accounts": account_total,
                "success": succeeded,
                "alreadyComplete": counts["alreadyComplete"],
                "failure": failed,
                "dryRun": counts["dry-run"],
                "skippedAccounts": counts["skipped"],
                "configurationError": bool(config_error),
                "tasks": tasks,
                "notification": notification,
                "startTime": started_at,
                "finishTime": finished_at,
                "durationSeconds": elapsed,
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
    sys.exit(main(sys.argv[1:], datetime.now().astimezone()))
