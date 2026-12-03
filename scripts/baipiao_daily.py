#!/usr/bin/env python3
# name: Baipiao 每日签到
# cron: 11 11 * * *
# SPDX-License-Identifier: MIT
# 原作 L0NE-6/Baipiao-Daily (https://github.com/L0NE-6/Baipiao-Daily)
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
"""Baipiao 每日签到，使用服务端状态复核签到结果。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from fnmatch import fnmatchcase
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic
from typing import Any, Callable, Mapping, Optional, Sequence
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


TITLE = "Baipiao 每日签到"
PROVIDER = "baipiao"
CATALOG_ID = "f932a7be695f7e67"
DEFAULT_BASE_URL = "https://ai.baipiao.co"
BASE_URL_ENV = "BAIPIAO_BASE_URL"
ACCOUNTS_ENV = "BAIPIAO_ACCOUNTS"
SESSION_ENV = "BAIPIAO_SESSION"
DRY_RUN_ENV = "BAIPIAO_DRY_RUN"
OVERVIEW_PATH = "/api/overview"
CHECKIN_PATH = "/api/checkin"
REQUEST_TIMEOUT = 20
MAX_RESPONSE_BYTES = 1024 * 1024
USER_AGENT = "Mozilla/5.0 Baipiao-Daily/1.0"
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}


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


class ConfigError(ValueError):
    """配置错误，消息可公开。"""


class APIError(RuntimeError):
    """接口错误，消息可公开。"""

    def __init__(self, result: str, message: str, *, http_status=None) -> None:
        super().__init__(message)
        self.result = result
        self.http_status = http_status


@dataclass(frozen=True)
class Account:
    note: str
    session_token: str = field(repr=False)


def emit(payload: Mapping[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True), flush=True)


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def _safe_label(raw: str, index: int) -> str:
    text = re.sub(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]", " ", raw)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return f"account_{index}"
    if re.fullmatch(r"1\d{10}", text):
        return text[:3] + "****" + text[-4:]
    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text):
        local, domain = text.split("@", 1)
        return f"{local[:1]}***@{domain}"
    return text[:64]


def normalize_session(raw: str) -> str:
    if "\n" in raw.strip() or "\r" in raw.strip():
        return ""
    text = re.sub(r"^bearer\s+", "", raw.strip(), flags=re.IGNORECASE)
    is_cookie = bool(re.match(r"^cookie:", text, flags=re.IGNORECASE))
    text = re.sub(r"^cookie:\s*", "", text, flags=re.IGNORECASE)
    if is_cookie or ";" in text or re.match(r"^bitapi_session\s*=", text):
        for part in text.split(";"):
            name, separator, value = part.partition("=")
            if separator and name.strip() == "bitapi_session":
                text = value.strip()
                break
        else:
            return ""
    return text if re.fullmatch(r"[!-~]+", text) else ""


def _account_entries(values: Mapping[str, str]):
    raw = values.get(ACCOUNTS_ENV, "").strip()
    if not raw:
        token = normalize_session(values.get(SESSION_ENV, ""))
        if not token:
            raise ConfigError("请配置有效的 BAIPIAO_ACCOUNTS 或 BAIPIAO_SESSION")
        return [(1, Account("account_1", token), None)]

    entries = []
    for index, line in enumerate((line for line in raw.splitlines() if line.strip()), 1):
        label, separator, pasted = line.partition("|")
        token = normalize_session(pasted) if separator else ""
        if not token:
            entries.append((index, None, f"第 {index} 行须填写 备注|bitapi_session"))
            continue
        entries.append((index, Account(_safe_label(label, index), token), None))
    return entries


def load_accounts(env: Optional[Mapping[str, str]] = None) -> list[Account]:
    accounts = []
    for _, account, error in _account_entries(os.environ if env is None else env):
        if error:
            raise ConfigError(error)
        accounts.append(account)
    return accounts


def resolve_base_url(env: Optional[Mapping[str, str]] = None) -> str:
    values = os.environ if env is None else env
    text = (values.get(BASE_URL_ENV, "").strip() or DEFAULT_BASE_URL).rstrip("/")
    try:
        parts = urlsplit(text)
        port = parts.port
        if (
            parts.scheme == "https"
            and parts.hostname
            and parts.username is None
            and not re.search(r"[\s\x00-\x1f\x7f\\?#]", text)
            and (port is None or port > 0)
        ):
            return text
    except ValueError:
        pass
    raise ConfigError("BAIPIAO_BASE_URL 须为无账号信息、查询串或片段的 HTTPS 地址")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass
class HTTPResponse:
    status_code: int
    text: str

    def json(self):
        return json.loads(self.text)


class HTTPSession:
    def __init__(self):
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def request(self, method, url, *, headers, timeout, allow_redirects):
        if allow_redirects:
            raise ValueError("凭据请求禁止重定向")
        request = Request(url, headers=headers, method=method)
        try:
            response = self.opener.open(request, timeout=timeout)
        except HTTPError as exc:
            response = exc
        with response:
            if response.code in (401, 403, 429) or 300 <= response.code < 400:
                return HTTPResponse(response.code, "")
            body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                if not 200 <= response.code < 300:
                    return HTTPResponse(response.code, "")
                raise APIError("INVALID_RESPONSE", "接口响应超出大小限制")
            return HTTPResponse(response.code, body.decode("utf-8-sig", errors="replace"))

    def close(self):
        pass


def make_session() -> HTTPSession:
    return HTTPSession()


def _request_json(session, method, url, account):
    try:
        response = session.request(
            method,
            url,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
                "Authorization": "Bearer " + account.session_token,
            },
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
        )
    except (OSError, http.client.HTTPException):
        raise APIError("NETWORK_ERROR", "请求失败或超时") from None

    status = response.status_code
    if status in (401, 403) or 300 <= status < 400:
        raise APIError("AUTH_EXPIRED", "会话失效或服务器要求跳转登录", http_status=status)
    if status == 429:
        raise APIError("RATE_LIMITED", "请求被限流", http_status=status)
    if not 200 <= status < 300:
        try:
            error_payload = response.json()
        except (ValueError, RecursionError):
            error_payload = None
        if isinstance(error_payload, Mapping) and any(
            error_payload.get(key) for key in ("detail", "message", "msg", "error")
        ):
            raise APIError("BUSINESS_ERROR", "业务请求失败 [REDACTED]", http_status=status)
        raise APIError("HTTP_ERROR", "服务器返回异常状态", http_status=status)
    if re.search(r"<html|<!doctype", response.text[:500], flags=re.IGNORECASE):
        raise APIError("BLOCKED", "服务器返回网页，无法确认接口状态", http_status=status)
    try:
        payload = response.json()
    except (ValueError, RecursionError):
        raise APIError("INVALID_JSON", "接口响应无法解析为 JSON", http_status=status) from None
    if not isinstance(payload, Mapping):
        raise APIError("INVALID_RESPONSE", "接口响应须为 JSON 对象", http_status=status)
    if (
        payload.get("ok") is False
        or payload.get("success") is False
        or payload.get("error") not in (None, "", False, {}, [])
    ):
        raise APIError("BUSINESS_ERROR", "业务请求失败 [REDACTED]", http_status=status)
    return payload, status


def _number(value: Any):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not -float("inf") < number < float("inf"):
        return None
    return int(number) if number.is_integer() else number


def parse_overview(payload: Mapping[str, Any]) -> dict[str, Any]:
    checkin = payload.get("checkin")
    if not isinstance(checkin, Mapping) or not isinstance(checkin.get("checked_in"), bool):
        raise APIError("STATUS_UNRECOGNIZED", "总览缺少布尔型签到状态")
    return {
        "checked_in": checkin["checked_in"],
        "date": checkin.get("date"),
        "balance": _number(payload.get("balance")),
    }


def parse_checkin(payload: Mapping[str, Any]) -> dict[str, Any]:
    claimed = payload.get("claimed")
    checked_in = payload.get("checked_in")
    if not isinstance(claimed, bool) or not isinstance(checked_in, bool):
        raise APIError("INVALID_RESPONSE", "签到响应缺少布尔型领取或签到状态")
    return {
        "claimed": claimed,
        "checked_in": checked_in,
        "reward": _number(payload.get("reward")),
        "date": payload.get("date"),
        "balance": _number(payload.get("balance")),
    }


def _public_identity(payload: Mapping[str, Any], secrets: Sequence[str]) -> Optional[str]:
    for fields in (payload.get("user"), payload.get("account"), payload):
        if not isinstance(fields, Mapping):
            continue
        for key in ("nickname", "username", "display_name", "displayName", "public_uid", "publicUid", "uid"):
            value = fields.get(key)
            if type(value) is int and key in {"public_uid", "publicUid", "uid"}:
                value = str(value)
            if (
                isinstance(value, str)
                and 0 < len(value) <= 256
                and value.strip()
                and not re.search(r"[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069]", value)
                and not re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)|^\+\d[\d ().-]{7,}\d$", value)
                and not re.search(r"(?i)\b(?:bearer\s|cookie\s*[:=]|(?:token|session|device_id)\s*=)", value)
                and not any(secret and secret in value for secret in secrets)
            ):
                return value
    return None


STAGES = {1: "查询签到状态", 2: "提交签到", 3: "复核签到状态"}


class AccountTimeline:
    def __init__(self, index: int, secrets: Sequence[str]):
        self.prefix = f"账号 {index}"
        self.secrets = secrets
        self.identity = None
        self.steps = set()

    @contextmanager
    def stage(self, number: int):
        self.steps.add(number)
        label = f"{self.prefix} 阶段 {number} {STAGES[number]}"
        started = monotonic()
        log(f"{label} · 开始")
        try:
            yield
        except APIError as exc:
            log(f"❌ {label} · {exc.result} · {monotonic() - started:.2f} 秒")
            raise
        except Exception:
            log(f"❌ {label} · 执行异常 · {monotonic() - started:.2f} 秒")
            raise
        else:
            log(f"✅ {label} · {monotonic() - started:.2f} 秒")

    def response(self, payload, status, state):
        identity = _public_identity(payload, self.secrets)
        if identity is not None and identity != self.identity:
            self.identity = identity
            log(f"{self.prefix} 服务端身份 · {identity}")
        checked_in = "是" if state["checked_in"] else "否"
        claimed = ""
        if "claimed" in state:
            claimed = " · 已领取 " + ("是" if state["claimed"] else "否")
        log(f"{self.prefix} 接口结果 · HTTP {status} · 已签到 {checked_in}{claimed}")

    def skip_remaining(self):
        for number, title in STAGES.items():
            if number not in self.steps:
                log(f"⏭️ {self.prefix} 阶段 {number} {title} · 未执行 · 0.00 秒")


def _read_state(session, base_url, account, number, timeline):
    method, path, parse = (
        ("POST", CHECKIN_PATH, parse_checkin)
        if number == 2 else ("GET", OVERVIEW_PATH, parse_overview)
    )
    with timeline.stage(number):
        payload, status = _request_json(session, method, base_url + path, account)
        try:
            state = parse(payload)
        except APIError as exc:
            exc.http_status = status
            raise
        timeline.response(payload, status, state)
        return state, status


def _safe_date(value, secrets):
    if (
        isinstance(value, str)
        and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)
        and not any(secret and secret in value for secret in secrets)
    ):
        return value
    return None


def _result(
    account, result, ok, message, *, http_status=None, claimed=False,
    checked_in=None, reward=None, date=None, before=None, after=None,
    response_balance=None,
):
    before = before or {}
    after = after or {}
    balance_before = before.get("balance")
    balance_after = after.get("balance")
    delta = None
    if balance_before is not None and balance_after is not None:
        try:
            delta = _number(round(balance_after - balance_before, 10))
        except OverflowError:
            pass
    secrets = (account.session_token,)
    return {
        "account": account.note,
        "provider": PROVIDER,
        "result": result,
        "ok": ok,
        "message": message,
        "http_status": http_status,
        "claimed": claimed,
        "checked_in": checked_in,
        "reward": reward,
        "date": _safe_date(date, secrets),
        "before_checked_in": before.get("checked_in"),
        "after_checked_in": after.get("checked_in"),
        "before_date": _safe_date(before.get("date"), secrets),
        "after_date": _safe_date(after.get("date"), secrets),
        "balance_before": balance_before,
        "balance_after": balance_after,
        "balance_delta": delta,
        "response_balance": response_balance,
    }


def check_account(
    account: Account, *, mode="claim", base_url=None, session_factory=make_session,
    timeline=None,
) -> dict[str, Any]:
    timeline = timeline or AccountTimeline(1, (account.session_token,))
    session = None
    try:
        resolved_url = resolve_base_url({BASE_URL_ENV: base_url} if base_url else None)
        session = session_factory()
        before, status = _read_state(session, resolved_url, account, 1, timeline)
        if before["checked_in"]:
            return _result(
                account, "ALREADY_CLAIMED", True, "总览显示今日已签到",
                http_status=status, claimed=True, checked_in=True, before=before, after=before,
            )
        if mode == "query":
            return _result(
                account, "AVAILABLE", True, "总览显示今日尚未签到",
                http_status=status, before=before, after=before,
            )

        response, status = _read_state(session, resolved_url, account, 2, timeline)
        claimed = response["claimed"]
        checked_in = response["checked_in"]
        reward = response["reward"]
        date = response["date"]
        if not checked_in:
            if claimed:
                raise APIError("INVALID_RESPONSE", "领取状态与签到状态矛盾", http_status=status)
            return _result(
                account, "INACTIVE", False, "服务端显示签到未生效或未开放",
                http_status=status, before=before,
            )
        claim_details = {
            "reward": reward, "date": date, "before": before,
            "response_balance": response["balance"],
        }
        if claimed and reward is None:
            raise APIError("INVALID_RESPONSE", "服务端未返回有效奖励数值", http_status=status)
        if claimed and reward <= 0:
            return _result(
                account, "CREDIT_UNCONFIRMED", False, "服务端未确认正数奖励",
                http_status=status, checked_in=True, **claim_details,
            )
        after, status = _read_state(session, resolved_url, account, 3, timeline)
        if not after["checked_in"]:
            if not claimed:
                return _result(
                    account, "STATE_CONFLICT", False, "签到响应与总览状态矛盾",
                    http_status=status, before=before, after=after,
                )
            return _result(
                account, "CLAIM_NOT_APPLIED", False, "总览未确认本次签到",
                http_status=status, after=after, **claim_details,
            )
        if not claimed:
            return _result(
                account, "ALREADY_CLAIMED", True, "总览确认今日已签到",
                http_status=status, claimed=True, checked_in=True, after=after, **claim_details,
            )
        overview_date = after["date"]
        if date not in (None, "") and overview_date not in (None, "") and str(date) != str(overview_date):
            return _result(
                account, "STATE_CONFLICT", False, "签到日期与总览日期不一致",
                http_status=status, after=after, **claim_details,
            )
        return _result(
            account, "CLAIMED", True, "已确认签到和正数奖励",
            http_status=status, claimed=True, checked_in=True, after=after, **claim_details,
        )
    except APIError as exc:
        return _result(account, exc.result, False, str(exc), http_status=exc.http_status)
    except ConfigError as exc:
        return _result(account, "CONFIG_ERROR", False, str(exc))
    except Exception:
        return _result(account, "UNEXPECTED_ERROR", False, "账号处理异常")
    finally:
        timeline.skip_remaining()
        close = getattr(session, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                log("⚠️ 当前账号的请求会话关闭失败")


def run_accounts(accounts, *, mode="claim", base_url=None, session_factory=make_session, output=emit):
    results = []
    for account in accounts:
        result = check_account(account, mode=mode, base_url=base_url, session_factory=session_factory)
        results.append(result)
        output(result)
    return results


def build_summary(results: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    success = sum(result["ok"] is True for result in results)
    return {
        "provider": PROVIDER,
        "accounts": len(results),
        "success": success,
        "failed": len(results) - success,
        "claimed_now": sum(result["result"] == "CLAIMED" for result in results),
        "already_claimed": sum(result["result"] == "ALREADY_CLAIMED" for result in results),
        "results": list(results),
    }


def notification_enabled(values: Mapping[str, str]) -> bool:
    switch = values.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in DISABLED:
        return False
    selectors = values.get("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is None:
        return switch in ENABLED
    script = Path(__file__).resolve()
    names = {script.name, CATALOG_ID}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            names.add(script.relative_to(root).as_posix())
        except ValueError:
            continue
    return any(
        selector in names or selector == "*" or fnmatchcase(script.name, selector)
        for selector in re.split(r"[,;\s]+", selectors.strip())
        if selector
    )


# Run optional Qinglong integrations outside the task process. The child never
# receives this task's credential variables and its output is suppressed.
PYTHON_NOTIFY = """
import importlib
import runpy
import sys

script_dir, path, title, body = sys.argv[1:]
sys.path.insert(0, script_dir)
if path:
    from pathlib import Path
    sys.path.insert(0, str(Path(path).parent))
    module = runpy.run_path(path)
    send = module.get('send')
else:
    try:
        module = importlib.import_module('notify')
    except ModuleNotFoundError as exc:
        if exc.name == 'notify':
            sys.exit(3)
        raise
    send = getattr(module, 'send', None)
if not callable(send):
    sys.exit(3)
if send(title, body) is False:
    sys.exit(1)
"""

JS_NOTIFY = """
const [path, title, body] = process.argv.slice(1);
Promise.resolve().then(() => {
  const { sendNotify } = require(path);
  return sendNotify(title, body);
}).then(result => {
  if (result === false) process.exitCode = 1;
}).catch(() => { process.exitCode = 1; });
"""


def notify_summary(values, dry_run, body):
    if not notification_enabled(values):
        return "disabled"
    if dry_run:
        return "offline"

    script_dir = str(Path(__file__).resolve().parent)
    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    custom_dir = values.get("QINGLONG_NOTIFY_DIR", "").strip()
    if custom_dir:
        directories.insert(0, Path(custom_dir).expanduser().resolve())

    commands = [[sys.executable, "-c", PYTHON_NOTIFY, script_dir, "", TITLE, body]]
    for directory in directories:
        path = directory / "notify.py"
        if path.is_file():
            commands.append([sys.executable, "-c", PYTHON_NOTIFY, script_dir, str(path), TITLE, body])
    for directory in directories:
        path = directory / "sendNotify.js"
        if path.is_file():
            commands.append(["node", "-e", JS_NOTIFY, str(path), TITLE, body])

    child_env = dict(values)
    for name in (ACCOUNTS_ENV, SESSION_ENV, BASE_URL_ENV):
        child_env.pop(name, None)
    for command in commands:
        try:
            result = subprocess.run(
                command, env=child_env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=20, check=False,
            )
        except FileNotFoundError:
            continue
        except (OSError, subprocess.TimeoutExpired):
            return "failed"
        if result.returncode == 0:
            return "sent"
        if result.returncode != 3:
            return "failed"
    return "unavailable"


class TaskParser(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigError("命令行参数无效，请通过 --help 查看支持的选项")


def build_parser() -> argparse.ArgumentParser:
    parser = TaskParser(description=TITLE)
    parser.add_argument("--query", "--status", action="store_true", dest="query", help="仅查询")
    parser.add_argument("--only", type=int, default=0, help="仅处理指定账号，序号从 1 开始")
    return parser


STATUS_LABELS = {
    "success": "成功", "partial-failure": "部分失败", "failure": "失败",
    "configuration-error": "配置错误", "dry-run": "预演完成",
}
NOTIFY_LABELS = {
    "sent": "已发送", "disabled": "未启用", "offline": "断网预演，已跳过发送",
    "unavailable": "⚠️ 未发现青龙通知组件", "failed": "⚠️ 发送失败",
}


def main(
    argv: Optional[Sequence[str]] = None, *, env: Optional[Mapping[str, str]] = None,
    session_factory: Callable[[], HTTPSession] = make_session, output=emit,
) -> int:
    values = os.environ if env is None else env
    dry_run = values.get(DRY_RUN_ENV, "").strip().lower() in ENABLED
    started = monotonic()
    start_time = datetime.now().astimezone()
    print(f"========== {TITLE} ==========", flush=True)
    log(f"开始时间 · {start_time:%Y-%m-%d %H:%M:%S %z}")
    results = []
    config_result = None
    mode = "claim"
    entries = []
    secrets = ()
    try:
        args = build_parser().parse_args(argv)
        mode = "query" if args.query else "claim"
        entries = _account_entries(values)
        secrets = tuple(account.session_token for _, account, _ in entries if account is not None)
        if args.only:
            if not 1 <= args.only <= len(entries):
                raise ConfigError("--only 超出已配置的账号范围")
            entries = [entries[args.only - 1]]
        base_url = resolve_base_url(values)
    except ConfigError as exc:
        entries = []
        config_result = _result(Account("config", ""), "CONFIG_ERROR", False, str(exc))

    mode_text = "仅查询" if mode == "query" else "签到"
    mode_text = "断网预演（" + mode_text + "）" if dry_run else mode_text
    log(f"运行模式 · {mode_text}")
    log(f"账号数量 · {len(entries)}")
    if config_result:
        log(f"❌ 阶段 1 配置检查 · {config_result['message']} · {monotonic() - started:.2f} 秒")
        output(config_result)
    steps = {"success": 0, "already_complete": 0, "skipped": 0, "failed": 0}
    for index, account, error in entries:
        account_start = monotonic()
        public_account = Account(f"account_{index}", account.session_token if account else "")
        log(f"---------- 账号 {index} ----------")
        if error:
            result = _result(public_account, "CONFIG_ERROR", False, error)
            log(f"❌ 账号 {index} 阶段 1 配置检查 · {error} · 0.00 秒")
        elif dry_run:
            result = _result(public_account, "DRY_RUN", True, "配置检查通过，未访问服务端")
            log(f"✅ 账号 {index} 阶段 1 配置检查 · 通过 · {monotonic() - account_start:.2f} 秒")
            log(f"⏭️ 账号 {index} 阶段 2 接口操作 · 断网预演 · 0.00 秒")
        else:
            result = check_account(
                public_account, base_url=base_url, mode=mode, session_factory=session_factory,
                timeline=AccountTimeline(index, secrets),
            )

        if not result["ok"]:
            category, icon = "failed", "❌"
        elif result["result"] == "ALREADY_CLAIMED":
            category, icon = "already_complete", "☑️"
        elif result["result"] == "DRY_RUN":
            category, icon = "skipped", "⏭️"
        else:
            category, icon = "success", "✅"
        steps[category] += 1
        log(f"{icon} 账号 {index} 结果 · {result['result']} · {result['message']}")
        log(
            f"账号 {index} 统计 · 总任务 1 · 成功 {int(category == 'success')} · "
            f"已完成 {int(category == 'already_complete')} · 跳过 {int(category == 'skipped')} · "
            f"失败 {int(category == 'failed')} · 耗时 {monotonic() - account_start:.2f} 秒"
        )
        results.append(result)
        output(result)

    summary = build_summary(results)
    if config_result or all(result["result"] == "CONFIG_ERROR" for result in results):
        code, status = 2, "configuration-error"
    elif summary["failed"]:
        code, status = 1, "partial-failure" if summary["success"] else "failure"
    else:
        code, status = 0, "dry-run" if dry_run else "success"

    counts = f"账号总数 {summary['accounts']}，成功 {summary['success']}，失败 {summary['failed']}"
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        notification = notify_summary(values, dry_run, (f"{STATUS_LABELS[status]}。{counts}。" + "\n" + _ql_run_footer))
    except Exception:
        notification = "failed"
    finished = datetime.now().astimezone()
    elapsed = round(monotonic() - started, 2)
    print("-" * 48, flush=True)
    log(f"任务统计 · {counts}")
    log(
        f"子任务统计 · 总任务 {len(results)} · 成功 {steps['success']} · "
        f"已完成 {steps['already_complete']} · 跳过 {steps['skipped']} · 失败 {steps['failed']}"
    )
    log(f"通知状态 · {NOTIFY_LABELS[notification]}")
    log(f"完成时间 · {finished:%Y-%m-%d %H:%M:%S %z} · 总耗时 {elapsed:.2f} 秒")
    log(f"最终状态 · {STATUS_LABELS[status]} · 退出码 {code}")

    output(build_summary([config_result]) if config_result else summary)
    print("TASK_SUMMARY=" + json.dumps({
        "provider": PROVIDER,
        "status": status,
        "mode": mode,
        "dry_run": dry_run,
        "accounts": summary["accounts"],
        "success": summary["success"],
        "failed": summary["failed"],
        "claimed_now": summary["claimed_now"],
        "already_claimed": summary["already_claimed"],
        "tasks": {"total": len(results), **steps},
        "notification": notification,
        "started_at": start_time.isoformat(timespec="seconds"),
        "finished_at": finished.isoformat(timespec="seconds"),
        "elapsed_seconds": elapsed,
        "exit_code": code,
    }, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return code


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
