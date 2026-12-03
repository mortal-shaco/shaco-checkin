#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: NSSCTF 签到
# cron: 8 8 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 登录,签到,查询硬币
#
# 来源：wenject/nssctf_checkin nssctf_checkin.py（MIT）
# https://github.com/wenject/nssctf_checkin
# 提交：71a7b7d5b6ccf1d9902e70d6308ded3e0bbc93d8
# 硬币查询与表单登录来源：Marven11/NSSCTFAutoLogin main.py（MIT）
# https://github.com/Marven11/NSSCTFAutoLogin
# 提交：80809b70095b2d4ada61a74d2919ad81bf372dd0
#
# MIT License
#
# Copyright (c) wenject / nssctf_checkin contributors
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
"""每天登录 NSSCTF、签到并查询硬币余额。仅依赖 Python 3 标准库。

在 https://www.nssctf.cn/ 注册或登录后，把账号与密码写入青龙变量
NSSCTF_ACCOUNTS。每个非空非注释行一个账号，格式为 邮箱或用户名|密码。
仅在第一个竖线分割，密码可含竖线。未设置账号列表时可用单账号别名
NSSCTF_USER/NSSCTF_PASS，其次为 NSSCTF_USERNAME/NSSCTF_PASSWORD。
NSSCTF_TIMEOUT 默认为 15 秒，可设置为 5 到 60 秒。
NSSCTF_DRY_RUN=1 只检查本地配置，不访问接口或通知适配器。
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
import http.cookiejar
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

TITLE = "NSSCTF 签到"
CATALOG_ID = "c604755589e5c490"
SOURCE_CATALOG_ID = "13284d0dbe0aac03"
HOST = "www.nssctf.cn"
ORIGIN = f"https://{HOST}"
LOGIN_URL = f"{ORIGIN}/api/user/login/"
CLOCKIN_URL = f"{ORIGIN}/api/user/clockin/"
BALANCE_URL = f"{ORIGIN}/api/user/info/opt/setting/"
DEFAULT_TIMEOUT = 15
MAX_BYTES = 1024 * 1024
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ACCOUNT_ENV = "NSSCTF_ACCOUNTS"
LEGACY_ACCOUNTS = (
    ("NSSCTF_USER", "NSSCTF_PASS"),
    ("NSSCTF_USERNAME", "NSSCTF_PASSWORD"),
)
TASK_NAMES = ("登录", "签到", "查询硬币")
STAGE_NAMES = ("参数检查", "登录", "执行签到", "查询硬币")
STATE_LABELS = {
    "success": ("✅", "成功"),
    "already_complete": ("☑️", "已完成"),
    "skipped": ("⏭️", "跳过"),
    "failed": ("❌", "失败"),
}
LEGACY_STATES = {
    "success": "success",
    "already_complete": "alreadyComplete",
    "skipped": "skipped",
    "failed": "failure",
}
ALREADY_HINTS = (
    "已签到", "重复签到", "已经签到", "今日已签", "签过到",
    "already checked in", "already signed",
)
IDENTITY_KEYS = (
    "username", "userName", "nickname", "nickName", "nick", "display_name",
    "displayName", "name", "id", "uid", "userId", "user_id",
)
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
MOBILE_UA = (
    "Mozilla/5.0 (Linux; Android 10; Pixel 3) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/87.0.4280.141 Mobile Safari/537.36"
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
    """错误内容仅使用固定说明或 HTTP 状态码。"""


def clock() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def log(text: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {text}", flush=True)


def resolve_timeout() -> float:
    raw = os.getenv("NSSCTF_TIMEOUT", "").strip()
    try:
        value = float(raw) if raw else float(DEFAULT_TIMEOUT)
    except ValueError:
        raise SafeError("NSSCTF_TIMEOUT 须为数字秒数") from None
    if not 5 <= value <= 60:
        raise SafeError("NSSCTF_TIMEOUT 须在 5 到 60 秒之间")
    return value


def account_rows():
    raw = os.getenv(ACCOUNT_ENV, "")
    if raw.strip():
        return [line for line in raw.split("\n")
                if line.strip() and not line.lstrip().startswith("#")]
    for user_key, pass_key in LEGACY_ACCOUNTS:
        user = os.getenv(user_key, "").strip()
        password = os.getenv(pass_key, "")
        if user or password:
            return [(user, password)]
    return []


def parse_account_line(line) -> tuple[str, str]:
    if isinstance(line, tuple):
        username, password = line
        separator = "|"
    else:
        if line.endswith("\r"):
            line = line[:-1]
        username, separator, password = line.partition("|")
    username = username.strip()
    if not separator or not username or not password.strip():
        raise SafeError("需要填写邮箱或用户名与密码，格式为 邮箱或用户名|密码")
    if any(ord(character) < 32 for character in username + password):
        raise SafeError("账号行含控制字符")
    return username, password


def is_already_signed(payload) -> bool:
    if not isinstance(payload, dict):
        return False
    for key in ("message", "msg", "error", "detail", "Message", "data"):
        message = payload.get(key)
        if isinstance(message, str) and any(hint in message.lower() for hint in ALREADY_HINTS):
            return True
    return False


def private_value(text, protected) -> bool:
    return (text in protected
            or any(len(secret) >= 6 and secret in text for secret in protected))


def response_identities(payload, protected) -> list[str]:
    if not isinstance(payload, dict):
        return []
    data = payload.get("data")
    mappings = []
    if isinstance(data, dict):
        mappings.append(data)
        mappings.extend(data.get(key) for key in ("user", "userInfo", "profile", "account"))
    mappings.append(payload)
    identities = []
    for mapping in mappings:
        if not isinstance(mapping, dict):
            continue
        for key in IDENTITY_KEYS:
            value = mapping.get(key)
            if type(value) not in (str, int, float):
                continue
            identity = str(value)
            if not identity.strip() or private_value(identity, protected):
                continue
            if re.search(r"(?<!\d)1[3-9]\d(?:[ -]?\d){8}(?!\d)", identity) or re.search(
                r"(?<!\w)\+\d(?:[ ().-]*\d){6,14}(?!\d)", identity
            ):
                continue
            identity = re.sub(
                r"[\x00-\x1f\x7f-\x9f\ud800-\udfff\u2028\u2029]",
                lambda match: f"\\u{ord(match[0]):04x}",
                identity,
            )
            if identity not in identities:
                identities.append(identity)
    return identities


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class NssctfClient:
    def __init__(self, timeout: float) -> None:
        self.timeout = timeout
        self.jar = http.cookiejar.CookieJar()
        self.form_login = False
        self.protected = set()
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPCookieProcessor(self.jar),
            NoRedirect(),
        )

    def request_json(self, url: str, method: str, body=None):
        headers = {
            "User-Agent": MOBILE_UA if self.form_login else UA,
            "Accept": "application/json, text/plain, */*",
            "Referer": f"{ORIGIN}/user/login",
            "Origin": ORIGIN,
        }
        if not self.form_login:
            headers["Content-Type"] = "application/json"
        elif body is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            try:
                response = self.opener.open(request, timeout=self.timeout)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                status = response.code
                if 300 <= status < 400:
                    raise SafeError(f"拒绝接口重定向（HTTP {status}）")
                if status in (401, 403) or (status == 415 and url == LOGIN_URL):
                    return status, None
                raw = response.read(MAX_BYTES + 1)
        except (OSError, urllib.error.URLError):
            raise SafeError("网络连接失败或请求超时") from None
        if len(raw) > MAX_BYTES:
            raise SafeError("响应超过大小限制")
        if not raw:
            return status, None
        try:
            return status, json.loads(raw)
        except (ValueError, RecursionError):
            if status != 200:
                raise SafeError(f"请求失败（HTTP {status}，响应不是合法 JSON）") from None
            raise SafeError("响应不是合法 JSON") from None

    def session_cookies(self) -> dict[str, str]:
        request = urllib.request.Request(CLOCKIN_URL)
        self.jar.add_cookie_header(request)
        cookies = {}
        for field in request.get_header("Cookie", "").split(";"):
            name, _, value = field.strip().partition("=")
            if value and not name.startswith("$"):
                cookies[name] = value
        return cookies

    def set_token(self, token: str) -> None:
        self.jar.set_cookie(http.cookiejar.Cookie(
            version=0, name="token", value=token, port=None, port_specified=False,
            domain=HOST, domain_specified=False, domain_initial_dot=False,
            path="/api/user/", path_specified=True, secure=True,
            expires=None, discard=True, comment=None, comment_url=None, rest={},
        ))

    def identities(self, payload) -> list[str]:
        return response_identities(payload, self.protected_values())

    def protected_values(self):
        return self.protected | {cookie.value for cookie in self.jar if cookie.value}

    def login(self, username: str, password: str):
        self.protected.add(password)
        credentials = {"username": username, "password": password}
        body = json.dumps({**credentials, "remember": "1"}, ensure_ascii=False).encode("utf-8")
        status, payload = self.request_json(LOGIN_URL, "POST", body)
        if status == 415:
            # 明确拒绝 JSON 请求格式时才尝试上游表单，避免重复提交登录。
            self.form_login = True
            self.jar.clear()
            body = urllib.parse.urlencode(credentials).encode("utf-8")
            status, payload = self.request_json(LOGIN_URL, "POST", body)
        if status in (401, 403):
            raise SafeError("登录凭据无效")
        self.require_success(status, payload, "登录")
        data = payload.get("data")
        token = data.get("token") if isinstance(data, dict) else None
        if isinstance(token, str) and token:
            self.protected.add(token)
            valid_token = re.fullmatch(r"[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]+", token)
            if valid_token and "token" not in self.session_cookies():
                self.set_token(token)
        if not self.session_cookies():
            raise SafeError("登录未返回可用会话")
        return "success", "登录成功（业务 code=200）", payload

    def clockin(self):
        status, payload = self.request_json(CLOCKIN_URL, "POST", None if self.form_login else b"{}")
        if status in (401, 403):
            raise SafeError("签到凭据无效或会话已过期")
        if status == 200 and isinstance(payload, dict) and payload.get("code") == 200:
            detail = "签到成功（业务 code=200）"
            days = payload.get("data")
            if type(days) is int and days >= 0 or isinstance(days, str) and re.fullmatch(r"\d+", days):
                if not private_value(str(days), self.protected_values()):
                    detail += f"，连续签到 {days} 天"
            return "success", detail, payload
        if status == 404 or is_already_signed(payload):
            return "already_complete", "今日已签到，无需重复签到", payload
        self.require_success(status, payload, "签到")

    def balance(self):
        status, payload = self.request_json(BALANCE_URL, "GET")
        self.require_success(status, payload, "硬币查询")
        data = payload.get("data")
        coin = data.get("coin") if isinstance(data, dict) else None
        if not (type(coin) is int or isinstance(coin, str) and re.fullmatch(r"\d+", coin)):
            raise SafeError("硬币查询未返回有效 coin")
        if private_value(str(coin), self.protected_values()):
            return "success", "硬币余额已验证，数值因匹配敏感信息省略", payload
        return "success", f"硬币余额：{coin}", payload, coin

    @staticmethod
    def require_success(status, payload, action):
        if status != 200:
            raise SafeError(f"{action}请求失败（HTTP {status}）")
        if not isinstance(payload, dict) or payload.get("code") != 200:
            raise SafeError(f"{action}业务未确认成功（要求 code=200）")


class AccountRunner:
    def __init__(self, number: int) -> None:
        self.number = number
        self.started = time.monotonic()
        self.stages = []
        self.tasks = {}
        self.status = "failure"
        self.client = None

    def stage(self, index, operation):
        started = time.monotonic()
        name = STAGE_NAMES[index]
        log(f"账号 {self.number} · 阶段 {index + 1} {name}：开始")
        identities = []
        coin = None
        try:
            state, detail, payload, *values = operation()
            if self.client is not None and isinstance(payload, dict):
                identities = self.client.identities(payload)
            if values:
                coin = values[0]
        except SafeError as error:
            state, detail = "failed", str(error)
        except Exception:
            state, detail = "failed", "内部处理失败，已隐藏异常详情"
        self.stages.append(state)
        if index:
            result = {"state": state, "detail": detail}
            if coin is not None:
                result["coin"] = coin
            self.tasks[TASK_NAMES[index - 1]] = result
        icon, _ = STATE_LABELS[state]
        log(f"账号 {self.number} · 阶段 {index + 1} {name}：{icon} {detail}"
            f"（{time.monotonic() - started:.2f}秒）")
        for identity in identities:
            log(f"账号 {self.number} · 公开身份：{identity}")
        if coin is not None:
            print(coin, flush=True)  # 保留上游的独立数字输出。
        return state

    def skip(self, index, reason):
        self.stage(index, lambda: ("skipped", reason, None))

    def run(self, line, timeout, dry_run):
        credentials = None

        def check_parameters():
            nonlocal credentials
            credentials = parse_account_line(line)
            return "success", "账号密码本地格式检查通过", None

        self.stage(0, check_parameters)
        if credentials is None:
            for index in range(1, 4):
                self.skip(index, "账号格式错误")
        elif dry_run:
            for index in range(1, 4):
                self.skip(index, "断网预演：不请求接口")
            self.status = "dry-run"
            log(f"账号 {self.number}：断网预演通过")
        else:
            def login():
                self.client = NssctfClient(timeout)
                return self.client.login(*credentials)

            logged_in = self.stage(1, login) == "success"
            if logged_in:
                signin_state = self.stage(2, self.client.clockin)
                balance_state = self.stage(3, self.client.balance)
                if signin_state != "failed" and balance_state == "success":
                    self.status = "alreadyComplete" if signin_state == "already_complete" else "success"
            else:
                self.skip(2, "登录失败")
                self.skip(3, "登录失败")
        counts = {state: self.stages.count(state) for state in STATE_LABELS}
        log(f"账号 {self.number} 统计：总任务 {len(self.stages)}，{counts_text(counts)}，"
            f"耗时 {time.monotonic() - self.started:.2f}秒，状态 {self.status}")


def counts_text(counts):
    return "，".join(f"{label} {counts[state]}" for state, (_, label) in STATE_LABELS.items())


def notification_enabled() -> bool:
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower() or "auto"
    if switch in FALSE_VALUES:
        return False
    if switch not in TRUE_VALUES | {"auto"}:
        log("通知：⚠️ QINGLONG_NOTIFY 配置无效")
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in TRUE_VALUES
    script = Path(__file__).resolve()
    identities = {
        CATALOG_ID, SOURCE_CATALOG_ID, script.name, "nssctf_checkin.py",
        "candidate.py", "scripts/nssctf_checkin.py", "nssctf_checkin",
        "scripts/task_13284d0d.py", "task_13284d0d.py",
    }
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            identities.add(script.relative_to(root).as_posix())
        except ValueError:
            continue
    selectors = re.split(r"[,;\s]+", selection.lower())
    return any(fnmatch.fnmatchcase(identity.lower(), selector)
               for selector in selectors if selector for identity in identities)


PY_NOTIFY_RUNNER = r"""
import asyncio
import importlib
import importlib.util
import inspect
import json
import sys

input_data = json.load(sys.stdin)
sys.path.insert(0, input_data["directory"])
try:
    if input_data["path"] is None:
        module = importlib.import_module("notify")
    else:
        spec = importlib.util.spec_from_file_location("qinglong_notify_adapter", input_data["path"])
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    sender = getattr(module, "send", None)
except BaseException:
    sys.exit(3)
if not callable(sender):
    sys.exit(3)

async def wait_result(result):
    return await asyncio.wait_for(result, timeout=12)

try:
    result = sender(input_data["title"], input_data["body"])
    if inspect.isawaitable(result):
        result = asyncio.run(wait_result(result))
except BaseException:
    sys.exit(1)
sys.exit(1 if result is False else 0)
"""

JS_NOTIFY_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let adapter;
try { adapter = require(input.path); } catch { process.exit(3); }
if (typeof adapter.sendNotify !== 'function') process.exit(3);
Promise.resolve().then(() => adapter.sendNotify(input.title, input.body))
  .then(result => process.exit(result === false ? 1 : 0))
  .catch(() => process.exit(1));
"""


async def wait_notification(result):
    return await asyncio.wait_for(result, timeout=15)


def send_qlapi(sender, body):
    message = {"title": TITLE, "content": body}
    args = (message,)
    try:
        inspect.signature(sender).bind(TITLE, body)
    except (TypeError, ValueError):
        pass
    else:
        args = (TITLE, body)
    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        result = sender(*args)
        if inspect.isawaitable(result):
            result = asyncio.run(wait_notification(result))
    return result is not False


def send_adapter(body):
    paths = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    directory = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if directory:
        paths.insert(0, Path(directory).expanduser().resolve())
    paths = list(dict.fromkeys(paths))
    python = [sys.executable, "-c", PY_NOTIFY_RUNNER]
    adapters = [(python, None)]
    adapters.extend((python, path / "notify.py") for path in paths if (path / "notify.py").is_file())
    node = shutil.which("node")
    if node:
        javascript = [node, "-e", JS_NOTIFY_RUNNER]
        adapters.extend((javascript, path / "sendNotify.js")
                        for path in paths if (path / "sendNotify.js").is_file())
    adapter_env = os.environ.copy()
    adapter_env.pop(ACCOUNT_ENV, None)
    for pair in LEGACY_ACCOUNTS:
        for name in pair:
            adapter_env.pop(name, None)
    specification = {
        "title": TITLE,
        "body": body,
        "directory": str(Path(__file__).resolve().parent),
    }
    for command, path in adapters:
        specification["path"] = str(path) if path else None
        try:
            result = subprocess.run(
                command, input=json.dumps(specification, ensure_ascii=False), text=True,
                encoding="utf-8", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=15, check=False, env=adapter_env,
            )
        except OSError:
            continue
        if result.returncode != 3:
            # 已调用过一个适配器，收到失败时也不再发送第二次。
            return result.returncode == 0
    return False


def notify(body, dry_run, valid_mode):
    if dry_run:
        log("通知：⏭️ 断网预演")
        return "dry-run"
    if not valid_mode or not notification_enabled():
        log("通知：⏭️ 未启用")
        return "disabled"
    api = globals().get("QLAPI", getattr(builtins, "QLAPI", None))
    sender = getattr(api, "systemNotify", None)
    if callable(sender):
        sent = send_qlapi(sender, body)
    else:
        sent = send_adapter(body)
    if sent:
        log("通知：✅ 脱敏总结已提交")
        return "sent"
    log("通知：⚠️ 青龙通知不可用或投递失败，保留业务退出码")
    return "unavailable-or-failed"


def main() -> int:
    started = time.monotonic()
    started_at = clock()
    dry_setting = os.getenv("NSSCTF_DRY_RUN", "0").strip().lower()
    dry_run = dry_setting in TRUE_VALUES
    valid_mode = dry_setting in TRUE_VALUES | FALSE_VALUES | {""}
    rows = account_rows()
    mode = "断网预演" if dry_run else "真实执行" if valid_mode else "配置无效"
    log(f"========== {TITLE} ==========")
    log(f"开始时间：{started_at}，运行模式：{mode}，账号数：{len(rows)}")
    accounts = []
    config_error = None

    config_started = time.monotonic()
    try:
        if not valid_mode:
            raise SafeError("NSSCTF_DRY_RUN 配置无效，停止执行")
        timeout = resolve_timeout()
        if not rows:
            raise SafeError("未配置有效账号，请填写 NSSCTF_ACCOUNTS 或一组完整的兼容别名")
        log(f"阶段 0 参数配置：✅ 已读取账号行，请求超时 {timeout:g} 秒"
            f"（{time.monotonic() - config_started:.2f}秒）")
    except SafeError as error:
        config_error = str(error)
        log(f"阶段 0 参数配置：❌ {config_error}（{time.monotonic() - config_started:.2f}秒）")

    if config_error is None:
        for number, row in enumerate(rows, 1):
            runner = AccountRunner(number)
            runner.run(row, timeout, dry_run)
            accounts.append(runner)
            if not dry_run and number < len(rows):
                time.sleep(1)

    counts = {state: sum(account.status == state for account in accounts)
              for state in ("success", "alreadyComplete", "failure", "dry-run")}
    succeeded = counts["success"] + counts["alreadyComplete"]
    failed = len(rows) if config_error else counts["failure"]
    exit_code = int(bool(config_error or failed))
    if config_error:
        status = "configuration-error"
    elif failed:
        status = "partial-failure" if succeeded or counts["dry-run"] else "failure"
    else:
        status = "dry-run" if dry_run else "success"

    tasks = {key: sum(account.stages.count(state) for account in accounts)
             for state, key in LEGACY_STATES.items()}
    task_details = {name: dict.fromkeys(STATE_LABELS, 0) for name in TASK_NAMES}
    for account in accounts:
        for name, result in account.tasks.items():
            task_details[name][result["state"]] += 1

    body_lines = [
        f"账号总数 {len(rows)}，成功 {succeeded}（含已完成 {counts['alreadyComplete']}），"
        f"失败 {failed}，预演 {counts['dry-run']}，状态 {status}",
    ]
    if config_error:
        body_lines.append(f"配置错误：{config_error}")
    for name, detail in task_details.items():
        body_lines.append(f"{name}：{counts_text(detail)}")
        for account in accounts:
            result = account.tasks[name]
            _, label = STATE_LABELS[result["state"]]
            body_lines.append(f"  账号 {account.number}：{label}，{result['detail']}")

    log("--------------------------------------------------------")
    log("任务统计：" + body_lines[0])
    log(f"子任务统计：总数 {sum(tasks.values())}，成功 {tasks['success']}，"
        f"已完成 {tasks['alreadyComplete']}，跳过 {tasks['skipped']}，失败 {tasks['failure']}")
    for line in body_lines[1:]:
        log(line)
    notification_started = time.monotonic()
    log("阶段 5 通知：开始")
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        notification = notify(("\n".join(body_lines) + "\n" + _ql_run_footer), dry_run, valid_mode)
    except Exception:
        notification = "unavailable-or-failed"
        log("通知：⚠️ 青龙通知失败，保留业务退出码")
    log(f"阶段 5 通知：结束（{time.monotonic() - notification_started:.2f}秒）")
    finished_at = clock()
    elapsed = round(time.monotonic() - started, 2)
    log(f"完成时间：{finished_at}，总耗时 {elapsed:.2f}秒，通知状态 {notification}，最终状态 {status}")

    if dry_run and exit_code == 0:
        print("DRY_RUN_OK", flush=True)
    print("TASK_SUMMARY=" + json.dumps({
        "task": TITLE,
        "mode": "dry-run" if dry_run else "live",
        "status": status,
        "accounts": len(rows),
        "success": succeeded,
        "alreadyComplete": counts["alreadyComplete"],
        "failure": failed,
        "dryRun": counts["dry-run"],
        "configurationError": bool(config_error),
        "tasks": tasks,
        "task_details": task_details,
        "account_results": [{"account": account.number, "tasks": account.tasks} for account in accounts],
        "notification": notification,
        "startTime": started_at,
        "finishTime": finished_at,
        "durationSeconds": elapsed,
        "exitCode": exit_code,
    }, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
