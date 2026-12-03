#!/usr/bin/env python3
# name: MonkeyCode 每日签到
# cron: 12 11 * * *
# SPDX-License-Identifier: MIT
# 上游：L0NE-6/MonkeyCode-Daily（64a4ac025860280e435b322cc808f98eb7d361d7）
# https://github.com/L0NE-6/MonkeyCode-Daily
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

"""在固定的 MonkeyCode 站点执行每日签到，并回读服务端确认结果。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import fnmatch
import hashlib
import http.client
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence
from urllib.parse import urlsplit

NAME = "MonkeyCode 每日签到"
VERSION = "1.1.0"
CATALOG_ID = "b3d8cfb5eb973a1d"
DEFAULT_TIMEOUT = 20
MAX_RESPONSE_BYTES = 256 * 1024
MAX_HASHES = 8_000_000
MAX_CHALLENGE_MS = 600_000
MAX_SESSION_LENGTH = 8192

ORIGINS = {
    "cn": "https://monkeycode-ai.com",
    "intl": "https://monkeycode-ai.net",
}
PROVIDER_LABELS = {
    "cn": "MonkeyCode 国内版",
    "intl": "MonkeyCode 国际版",
}
CHECKIN_PATH = "/api/v1/users/wallet/checkin"
CHALLENGE_PATH = "/api/v1/public/captcha/challenge"
REDEEM_PATH = "/api/v1/public/captcha/redeem"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
NOTIFY_DIRS = (Path("/ql/data/scripts"), Path("/ql/scripts"))
ICONS = {
    "claimed": "✅",
    "done": "☑️",
    "skipped": "⏭️",
    "failed": "❌",
}
IDENTITY_FIELDS = ("nickname", "username", "display_name", "displayName", "public_uid", "publicUid", "uid")
SECRET_MARKER = re.compile(r"(?i)(?:cookie|token|session|authorization|sign|device[_ -]?id)\s*[:=]")
PHONE = re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)")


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


class MonkeyError(Exception):
    """单个账号的已脱敏错误。"""


class NetworkError(MonkeyError):
    """HTTP 连接或超时错误。"""


class ProtocolError(MonkeyError):
    """服务端返回的结构与接口约定不同。"""


class ApiError(MonkeyError):
    """服务端拒绝请求。"""


@dataclass(frozen=True)
class Account:
    provider: str
    label: str
    cookie: str = field(repr=False)
    origin: str
    configuration_error: str = ""


@dataclass
class AccountResult:
    account: Account
    ok: bool
    outcome: str
    message: str
    detail: Dict[str, Any] = field(default_factory=dict)


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def _normalize_cookie(secret: str) -> str:
    value = secret.strip()
    explicit_header = value.lower().startswith("cookie:")
    if explicit_header:
        value = value[7:].strip()
    if not value:
        raise ValueError("会话值为空")
    if len(value) > MAX_SESSION_LENGTH:
        raise ValueError("会话值过长")
    if any(not 32 <= ord(char) <= 126 for char in value):
        raise ValueError("会话值必须是无控制字符的 HTTP 请求头文本")
    if not explicit_header and ";" not in value and not value.startswith("monkeycode_ai_session="):
        return "monkeycode_ai_session=" + value
    for part in value.split(";"):
        key, _, token = part.strip().partition("=")
        if key.rstrip() == "monkeycode_ai_session":
            if not token.strip():
                raise ValueError("Cookie 中的会话值为空")
            return value
    raise ValueError("Cookie 缺少 monkeycode_ai_session")


def parse_accounts(raw: str, provider: str, default_label: str) -> List[Account]:
    accounts = []
    for line in re.split(r"\r\n|\n|\r", raw):
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        label = f"{default_label}-{len(accounts) + 1}"
        secret = entry
        custom_label, delimiter, suffix = entry.partition("|")
        full_cookie = entry.lower().startswith(("cookie:", "monkeycode_ai_session=")) or (
            "=" in custom_label
            and any(part.strip().startswith("monkeycode_ai_session=") for part in entry.split(";")[1:])
        )
        if delimiter and not full_cookie:
            secret = suffix
            label = custom_label.strip() or label
        try:
            cookie = _normalize_cookie(secret)
        except ValueError as exc:
            accounts.append(Account(provider, label, "", ORIGINS[provider], str(exc)))
        else:
            accounts.append(Account(provider, label, cookie, ORIGINS[provider]))
    return accounts


def load_accounts() -> List[Account]:
    cn = _env("MONKEYCODE_CN_TOKENS") or _env("MONKEYCODE_CN_TOKEN")
    intl = _env("MONKEYCODE_INTL_TOKENS") or _env("MONKEYCODE_INTL_TOKEN")
    return parse_accounts(cn, "cn", "CN") + parse_accounts(intl, "intl", "INTL")


@dataclass(frozen=True)
class HttpResponse:
    status_code: int
    body: bytes

    def json(self) -> Any:
        return json.loads(self.body)


class HttpSession:
    """HTTPS 直连所属站点，不跟随跳转。"""

    def __init__(self, account: Account) -> None:
        self.origin = account.origin
        self.headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Origin": account.origin,
            "Referer": account.origin + "/console/",
            "Cookie": account.cookie,
        }

    def request(self, method: str, url: str, *, json: Optional[Dict[str, Any]], timeout: int) -> HttpResponse:
        if "Cookie" not in self.headers:
            raise ProtocolError("账号 HTTP 会话已关闭")
        target = urlsplit(url)
        if f"{target.scheme}://{target.netloc}" != self.origin or self.origin not in ORIGINS.values():
            raise ProtocolError("请求目标与账号所属站点不一致")
        connection = http.client.HTTPSConnection(target.hostname, timeout=timeout)
        try:
            body = None if json is None else _json_bytes(json)
            connection.request(method, target.path, body=body, headers=self.headers)
            with connection.getresponse() as response:
                if not 200 <= response.status < 300:
                    return HttpResponse(response.status, b"")
                data = response.read(MAX_RESPONSE_BYTES + 1)
                if len(data) > MAX_RESPONSE_BYTES:
                    raise ProtocolError("服务端响应超过大小限制")
                return HttpResponse(response.status, data)
        except (OSError, http.client.HTTPException):
            raise NetworkError("HTTPS 请求失败或超时") from None
        finally:
            connection.close()

    def close(self) -> None:
        self.headers.pop("Cookie", None)


def _json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def make_session(account: Account) -> HttpSession:
    return HttpSession(account)


def request_json(
    session: HttpSession,
    method: str,
    url: str,
    *,
    body: Optional[Dict[str, Any]] = None,
    envelope: bool = False,
    timeout: int = DEFAULT_TIMEOUT,
) -> Any:
    response = session.request(method, url, json=body, timeout=timeout)
    if not 200 <= response.status_code < 300:
        raise ApiError(f"服务端拒绝请求（HTTP {response.status_code}）")
    try:
        payload = response.json()
    except (ValueError, RecursionError):
        raise ProtocolError("服务端未返回有效 JSON") from None
    if not envelope:
        return payload
    if not isinstance(payload, dict):
        raise ProtocolError("服务端业务响应不是对象")
    code = _as_int(payload.get("code"))
    if code != 0:
        hint = f"（代码 {code}）" if code is not None and abs(code) <= 99_999_999 else ""
        raise ApiError(f"服务端未确认业务成功{hint}")
    if "data" not in payload:
        raise ProtocolError("服务端业务响应缺少 data")
    return payload["data"]


def _as_int(value: Any) -> Optional[int]:
    if type(value) is int:
        return value
    if isinstance(value, str) and re.fullmatch(r"[+-]?[0-9]{1,18}", value.strip()):
        return int(value)
    return None


def _required_int(value: Any, name: str, low: int, high: int) -> int:
    number = _as_int(value)
    if number is None or number < low or number > high:
        raise ProtocolError(f"验证字段 {name} 无效")
    return number


def _prng(seed: str, size: int) -> str:
    """Match the 32-bit FNV-1a + xorshift generator used by the Cap host."""

    state = 2_166_136_261
    for byte in seed.encode("utf-8"):
        state = ((state ^ byte) * 16_777_619) & 0xFFFFFFFF
    output: List[str] = []
    while sum(len(part) for part in output) < size:
        state = (state ^ (state << 13)) & 0xFFFFFFFF
        state ^= state >> 17
        state = (state ^ (state << 5)) & 0xFFFFFFFF
        output.append(f"{state:08x}")
    return "".join(output)[:size]


def _target_nibbles(target: str) -> List[int]:
    try:
        return [int(char, 16) for char in target]
    except ValueError as exc:
        raise ProtocolError("Cap target 不是十六进制") from exc


def solve_cap(
    challenge: Any,
    *,
    now: Optional[float] = None,
    max_hashes: int = MAX_HASHES,
) -> List[int]:
    """Solve the challenge without sending anything to the server."""

    if not isinstance(challenge, dict):
        raise ProtocolError("Cap challenge 不是对象")
    inner = challenge.get("challenge")
    if not isinstance(inner, dict):
        raise ProtocolError("Cap challenge 缺少 challenge 字段")

    count = _required_int(inner.get("c"), "c", 1, 100)
    size = _required_int(inner.get("s"), "s", 1, 64)
    difficulty = _required_int(inner.get("d"), "d", 1, 4)

    token = challenge.get("token")
    if not isinstance(token, str) or not token or len(token) > 256:
        raise ProtocolError("Cap token 无效")
    if any(char not in "0123456789abcdefABCDEF" for char in token):
        raise ProtocolError("Cap token 不是十六进制")

    expires = _as_int(challenge.get("expires"))
    if expires is None:
        raise ProtocolError("Cap expires 无效")
    now_seconds = time.time() if now is None else now
    expires_ms = expires
    if expires_ms < 100_000_000_000:
        expires_ms *= 1000
    lifetime_ms = expires_ms - int(now_seconds * 1000)
    if lifetime_ms <= 0 or lifetime_ms > MAX_CHALLENGE_MS:
        raise ProtocolError("Cap challenge 已过期或有效期异常")

    deadline = time.monotonic() + min(lifetime_ms, 60_000) / 1000.0
    total_hashes = 0
    solutions: List[int] = []
    for index in range(1, count + 1):
        seed = f"{token}{index}"
        salt = _prng(seed, size)
        target = _target_nibbles(_prng(seed + "d", difficulty))
        solution: Optional[int] = None
        for nonce in range(4_000_000):
            total_hashes += 1
            if total_hashes > max_hashes:
                raise ProtocolError("Cap 计算超过本次预算")
            if total_hashes % 4096 == 1 and time.monotonic() >= deadline:
                raise ProtocolError("Cap 计算超时")
            digest = hashlib.sha256((salt + str(nonce)).encode("utf-8")).digest()
            if all(
                (
                    (digest[position // 2] >> 4)
                    if position % 2 == 0
                    else (digest[position // 2] & 0x0F)
                )
                == expected
                for position, expected in enumerate(target)
            ):
                solution = nonce
                break
        if solution is None:
            raise ProtocolError("Cap 未找到有效解")
        solutions.append(solution)
    return solutions


def get_status(session: HttpSession, account: Account) -> Dict[str, Any]:
    data = request_json(
        session,
        "GET",
        account.origin + CHECKIN_PATH,
        envelope=True,
    )
    if not isinstance(data, dict) or not isinstance(data.get("checked_in"), bool):
        raise ProtocolError("签到状态缺少布尔字段 checked_in")
    return data


def get_challenge(session: HttpSession, account: Account) -> Dict[str, Any]:
    data = request_json(
        session,
        "POST",
        account.origin + CHALLENGE_PATH,
        body={},
        envelope=False,
    )
    if not isinstance(data, dict):
        raise ProtocolError("Cap challenge 不是对象")
    return data


def redeem_challenge(
    session: HttpSession,
    account: Account,
    token: str,
    solutions: Sequence[int],
) -> str:
    data = request_json(
        session,
        "POST",
        account.origin + REDEEM_PATH,
        body={"token": token, "solutions": list(solutions)},
        envelope=False,
    )
    if not isinstance(data, dict) or data.get("success") is not True:
        raise ProtocolError("Cap redeem 未返回 success=true")
    redeemed_token = data.get("token")
    if not isinstance(redeemed_token, str) or not redeemed_token:
        raise ProtocolError("Cap redeem 未返回有效 token")
    if len(redeemed_token) > 256:
        raise ProtocolError("Cap redeem token 过长")
    return redeemed_token


def submit_checkin(
    session: HttpSession,
    account: Account,
    captcha_token: str,
) -> Any:
    return request_json(
        session,
        "POST",
        account.origin + CHECKIN_PATH,
        body={"captcha_token": captcha_token},
        envelope=True,
    )


def _credential_values(account: Account) -> List[str]:
    values = [account.cookie]
    for part in account.cookie.split(";"):
        _, separator, value = part.strip().partition("=")
        if separator and value:
            values.append(value.strip().strip('"'))
    return [value for value in values if value]


def _safe_public_text(value: Any, secrets: Sequence[str]) -> Optional[str]:
    if type(value) is int:
        if value < 0 or value > 10**32:
            return None
        value = str(value)
    if not isinstance(value, str) or not value.strip() or len(value) > 200:
        return None
    if not value.isprintable() or SECRET_MARKER.search(value) or PHONE.search(value):
        return None
    if any(value == secret or (len(secret) >= 6 and secret in value) for secret in secrets):
        return None
    return value


def _account_identity(status: Dict[str, Any], secrets: Sequence[str]) -> Optional[str]:
    for record in (status, status.get("user"), status.get("account")):
        if isinstance(record, dict):
            for field_name in IDENTITY_FIELDS:
                identity = _safe_public_text(record.get(field_name), secrets)
                if identity is not None:
                    return identity
    return None


def _status_view(status: Dict[str, Any], secrets: Sequence[str]) -> Dict[str, Any]:
    view = {"checked_in": status["checked_in"]}
    for key in ("streak", "continuous_days", "reward", "points"):
        value = status.get(key)
        if type(value) not in (int, float, str) or len(str(value)) > 24:
            continue
        if re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", str(value)) and _safe_public_text(str(value), secrets):
            view[key] = value
    return view


def _now() -> datetime:
    return datetime.now().astimezone()


def _log(message: str) -> None:
    print(f"[{_now():%H:%M:%S}] {message}")


def _run_stage(index: int, number: int, title: str, operation: Callable[[], Any]) -> Any:
    started = time.monotonic()
    prefix = f"账号 {index} · 阶段 {number:02d} {title}"
    _log(prefix)
    try:
        result = operation()
    except MonkeyError as exc:
        _log(f"{prefix} ❌ {exc}（{time.monotonic() - started:.2f} 秒）")
        raise
    except Exception:
        _log(f"{prefix} ❌ 执行异常（{time.monotonic() - started:.2f} 秒）")
        raise
    _log(f"{prefix} ✅ 完成（{time.monotonic() - started:.2f} 秒）")
    return result


def _log_status(
    index: int, status: Dict[str, Any], secrets: Sequence[str], previous_identity: Optional[str] = None
) -> Optional[str]:
    identity = _account_identity(status, secrets)
    if identity and identity != previous_identity:
        _log(f"账号 {index} · 官方账号 {identity}")
    state = "已签到" if status["checked_in"] else "未签到"
    _log(f"账号 {index} · 服务端签到状态 {state}")
    return identity


def run_account(
    account: Account,
    *,
    session: Optional[HttpSession] = None,
    now: Optional[float] = None,
    index: int = 1,
) -> AccountResult:
    if session is not None:
        return _run_checkin(account, session, now, index)
    session = make_session(account)
    try:
        return _run_checkin(account, session, now, index)
    finally:
        session.close()


def _run_checkin(account: Account, session: HttpSession, now: Optional[float], index: int) -> AccountResult:
    secrets = _credential_values(account)
    before = _run_stage(index, 1, "读取签到状态", lambda: get_status(session, account))
    identity = _log_status(index, before, secrets)
    if before["checked_in"]:
        return AccountResult(
            account, True, "done", "服务端确认今天已经签到，未重复提交",
            {"before": _status_view(before, secrets)},
        )

    challenge = _run_stage(index, 2, "领取 Cap 工作量验证挑战", lambda: get_challenge(session, account))
    solutions = _run_stage(index, 3, "计算 Cap 工作量验证", lambda: solve_cap(challenge, now=now))
    _log(f"账号 {index} · 已完成 {len(solutions)} 项计算")
    redeemed_token = _run_stage(
        index, 4, "兑换签到验证凭据",
        lambda: redeem_challenge(session, account, challenge["token"], solutions),
    )

    submit_error = None
    try:
        _run_stage(index, 5, "提交每日签到", lambda: submit_checkin(session, account, redeemed_token))
    except MonkeyError as exc:
        submit_error = exc
        _log(f"账号 {index} · ⚠️ 提交回执异常，继续回读签到状态")

    after = _run_stage(index, 6, "回读签到状态", lambda: get_status(session, account))
    secrets.extend((challenge["token"], redeemed_token))
    _log_status(index, after, secrets, identity)
    detail = {
        "before": _status_view(before, secrets),
        "after": _status_view(after, secrets),
        "challenge_count": len(solutions),
    }
    if after["checked_in"]:
        note = "服务端已确认签到"
        if submit_error:
            note += "（提交回执异常，但回读确认成功）"
        return AccountResult(account, True, "claimed", note, detail)
    if submit_error:
        raise submit_error
    return AccountResult(account, False, "failed", "签到提交已返回，但服务端回读仍为未签到", detail)


def format_summary(results: Sequence[AccountResult], dry_run: bool = False) -> str:
    lines = [f"🐒 MonkeyCode Daily v{VERSION}", f"账号数: {len(results)}"]
    for result in results:
        icon = ICONS[result.outcome]
        region = PROVIDER_LABELS[result.account.provider]
        lines.append(f"{icon} {region} · {result.outcome} · {result.message}")
        status = result.detail.get("after") or result.detail.get("before")
        if status:
            lines.append("   " + json.dumps(status, ensure_ascii=False, sort_keys=True))
    count = f"{sum(result.ok for result in results)}/{len(results)}"
    lines.append(f"配置校验: {count} 通过" if dry_run else f"结果: {count} 成功")
    return "\n".join(lines)


def _notification_selected() -> bool:
    configured = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if configured is None:
        return False  # 此候选尚未上架，默认列表不包含本脚本。
    path = Path(__file__).absolute()
    selectors = {CATALOG_ID, path.name}
    for root in (*NOTIFY_DIRS, Path.cwd()):
        try:
            selectors.add(path.relative_to(root).as_posix())
        except ValueError:
            continue
    for pattern in re.split(r"[,;\s]+", configured.strip()):
        if pattern == "*" or pattern in selectors or fnmatch.fnmatchcase(path.name, pattern):
            return True
    return False


# 通知模块可能有第三方依赖或输出。使用有超时的独立进程隔离这些影响。
_NOTIFY_PROGRAM = r"""
import importlib
import importlib.util
import json
import os
import sys
from pathlib import Path

script_dir, *default_dirs = sys.argv[1:]
sys.path.insert(0, script_dir)
title, body = json.loads(sys.stdin.buffer.read())
send = None
try:
    send = getattr(importlib.import_module("notify"), "send", None)
except Exception:
    pass

if not callable(send):
    custom_dir = os.environ.get("QINGLONG_NOTIFY_DIR", "").strip()
    directories = ([custom_dir] if custom_dir else []) + default_dirs
    for directory in directories:
        path = Path(directory) / "notify.py"
        if not path.is_file():
            continue
        sys.path.insert(0, str(path.parent))
        try:
            spec = importlib.util.spec_from_file_location("notify", path)
            module = importlib.util.module_from_spec(spec)
            sys.modules["notify"] = module
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
        except Exception:
            send = None
        if callable(send):
            break
        sys.path.pop(0)

if not callable(send):
    raise SystemExit(3)
if send(title, body) is False:
    raise SystemExit(1)
"""


def send_notification(body: str, status: str, dry_run: bool, disabled: bool) -> str:
    global_mode = _env("QINGLONG_NOTIFY").lower()
    local_mode = _env("MONKEYCODE_NOTIFY").lower()
    if disabled or global_mode in DISABLED or local_mode in (DISABLED | {"none"}):
        return "已关闭"
    if local_mode in {"fail", "failure", "failed"} and status in {"success", "dry-run"}:
        return "仅失败时发送"
    if global_mode not in ENABLED and not _notification_selected():
        return "当前脚本未列入通知范围"
    if dry_run:
        return "预演跳过实际发送"
    try:
        notification = subprocess.run(
            [
                sys.executable, "-B", "-c", _NOTIFY_PROGRAM,
                str(Path(__file__).absolute().parent), *(str(path) for path in NOTIFY_DIRS),
            ],
            input=_json_bytes([NAME, body]),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=25,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "发送失败或超时"
    return {0: "已调用青龙通知", 3: "青龙通知模块不可用"}.get(notification.returncode, "发送失败")


class ConfigurationError(Exception):
    """运行参数无效。"""


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ConfigurationError("命令行参数无效，请查看 --help")


def build_parser() -> argparse.ArgumentParser:
    parser = ArgumentParser(description=NAME)
    parser.add_argument("--only", type=int, default=0, help="仅运行指定的账号序号（从 1 开始）")
    parser.add_argument("--no-notify", action="store_true", help="本次关闭通知")
    parser.add_argument("--version", action="version", version=VERSION)
    return parser


def _statistics(results: Sequence[AccountResult]) -> Dict[str, int]:
    return {
        "total": len(results),
        "success": sum(result.outcome == "claimed" for result in results),
        "alreadyComplete": sum(result.outcome == "done" for result in results),
        "skipped": sum(result.outcome == "skipped" for result in results),
        "failed": sum(result.outcome == "failed" for result in results),
    }


def _process_account(account: Account, index: int, dry_run: bool) -> AccountResult:
    started = time.monotonic()
    label = _safe_public_text(account.label, _credential_values(account)) if not account.configuration_error else None
    region = PROVIDER_LABELS[account.provider]
    _log(f"账号 {index} · {region}" + (f" · {label}" if label else ""))
    if account.configuration_error:
        result = AccountResult(account, False, "failed", account.configuration_error)
        _log(f"账号 {index} · 阶段 01 校验配置 ❌ {result.message}（{time.monotonic() - started:.2f} 秒）")
    elif dry_run:
        result = AccountResult(account, True, "skipped", "配置校验通过，跳过全部 HTTP 请求")
        _log(f"账号 {index} · 阶段 01 校验配置 ⏭️ {result.message}（{time.monotonic() - started:.2f} 秒）")
    else:
        try:
            result = run_account(account, index=index)
        except MonkeyError as exc:
            result = AccountResult(account, False, "failed", str(exc))
        except Exception:
            result = AccountResult(account, False, "failed", "账号执行异常")
    stats = _statistics([result])
    _log(f"账号 {index} · {ICONS[result.outcome]} {result.message}")
    _log(
        f"账号 {index} 统计 · 总任务 {stats['total']} · 成功 {stats['success']} · "
        f"已完成 {stats['alreadyComplete']} · 跳过 {stats['skipped']} · 失败 {stats['failed']} · "
        f"耗时 {time.monotonic() - started:.2f} 秒"
    )
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    started = time.monotonic()
    start_time = _now()
    dry_run_setting = _env("MONKEYCODE_DRY_RUN").lower()
    dry_run = bool(dry_run_setting) and dry_run_setting not in DISABLED
    print(f"========== {NAME} ==========")
    _log(f"开始时间 {start_time:%Y-%m-%d %H:%M:%S %Z}")
    _log("运行模式 " + ("离线预演" if dry_run else "正式运行"))

    selected = []
    no_notify = False
    configuration_error = None
    try:
        args = build_parser().parse_args(argv)
        no_notify = args.no_notify
        if dry_run and dry_run_setting not in ENABLED:
            raise ConfigurationError("MONKEYCODE_DRY_RUN 取值无效")
        selected = list(enumerate(load_accounts(), 1))
        if not selected:
            raise ConfigurationError("请配置 MONKEYCODE_CN_TOKENS 或 MONKEYCODE_INTL_TOKENS")
        if args.only:
            if not 1 <= args.only <= len(selected):
                selected = []
                raise ConfigurationError("--only 超出账号范围")
            selected = [selected[args.only - 1]]
    except ConfigurationError as exc:
        configuration_error = str(exc)

    _log(f"账号数 {len(selected)}")
    if configuration_error:
        _log(f"阶段 01 校验配置 ❌ {configuration_error}（{time.monotonic() - started:.2f} 秒）")
    results = [_process_account(account, index, dry_run) for index, account in selected]
    tasks = _statistics(results)
    ok_count = sum(result.ok for result in results)
    failed_count = len(results) - ok_count
    if configuration_error or all(account.configuration_error for _, account in selected):
        status, exit_code, final = "configuration-error", 2, "配置错误"
    elif failed_count:
        status = "partial-failure" if ok_count else "failure"
        exit_code, final = 1, "部分失败" if ok_count else "失败"
    elif dry_run:
        status, exit_code, final = "dry-run", 0, "预演成功"
    else:
        status, exit_code, final = "success", 0, "签到已确认"

    print("\n" + format_summary(results, dry_run=dry_run))
    skipped = tasks["skipped"]
    notification_body = (
        f"{final}。账号总数 {len(results)}，成功 {ok_count - skipped}，失败 {failed_count}，"
        f"预演通过 {skipped}。"
    )
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        notification = send_notification((notification_body + "\n" + _ql_run_footer), status, dry_run, no_notify)
    except Exception:
        notification = "通知处理异常"
    if notification in {"发送失败或超时", "发送失败", "通知处理异常", "青龙通知模块不可用"}:
        _log(f"⚠️ 通知 {notification}")

    finish_time = _now()
    duration = round(time.monotonic() - started, 3)
    accounts = {"total": len(results), "success": ok_count - skipped, "failed": failed_count, "skipped": skipped}
    print("------------------------------------------------------------")
    _log(f"账号统计 · 总数 {len(results)} · 成功 {accounts['success']} · 跳过 {skipped} · 失败 {failed_count}")
    _log(
        f"子任务统计 · 总数 {tasks['total']} · 成功 {tasks['success']} · "
        f"已完成 {tasks['alreadyComplete']} · 跳过 {skipped} · 失败 {tasks['failed']}"
    )
    _log(f"总耗时 {duration:.2f} 秒 · 通知 {notification}")
    _log(f"完成时间 {finish_time:%Y-%m-%d %H:%M:%S %Z}")
    _log(f"最终状态 {final}")
    payload = {
        "status": status,
        "mode": "dry-run" if dry_run else "live",
        "exitCode": exit_code,
        "accounts": accounts,
        "tasks": tasks,
        "startedAt": start_time.isoformat(timespec="seconds"),
        "finishedAt": finish_time.isoformat(timespec="seconds"),
        "durationSeconds": duration,
        "notification": notification,
    }
    print("TASK_SUMMARY=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
