#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 豆包工作每日奖励
# cron: 7 11 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 工作签到查询,工作每日签到,天天领额度签到
# 上游：L0NE-6/DoubaoWork-Daily，doubaowork_daily.py
# 上游版本：4617498e4d06f0eda7f0c687db1530ff27ee3d8f
# 本次核对的上游版本：14e058f930c04824d9e3d525077924350fbfa32a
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
"""
豆包每日奖励。默认查询，使用 --claim 或 DOUBAOWORK_MODE=claim 才提交工作模式签到。

协议依据：Agent2API Agent2Providers v3.4.2 的 doubaowork provider。
本脚本是独立的 clean-room 实现，不依赖 3.3 插件进程，也不复制其源码。

在浏览器登录豆包工作，从开发者工具的网络面板复制豆包官方请求的完整
Cookie 请求头值。本地填写 DOUBAOWORK_COOKIES，每个非空行填一个账号，
支持“备注|Cookie”，Cookie 至少需包含 sessionid 或 sessionid_ss。
不要共享配置或凭据。单账号也可沿用 DOUBAOWORK_COOKIE。
DOUBAOWORK_DRY_RUN=1 仅检查本地配置并展示计划，真实执行需 requests。

旧天天领额度任务把原命令改为 python3 scripts/doubaowork_daily.py --legacy-daily，
保留原 23 9 * * *；工作模式仍使用原命令和 7 11 * * *。旧任务保留
DOUBAO_COOKIE、COOKIE、DOUBAO_DRY_RUN 和其独立模式选项。迁移旧任务时
继续按原账号组运行，未设置旧账号组时会使用 DOUBAOWORK_COOKIES。

签到先记录待确认状态，再提交一次，最后读取官方详情确认当天签到。
提交结果不明确时保留记录，再次运行只回查同一任务。
DOUBAOWORK_SEND_AGW_PARAM=1 可为工作模式的新签到附加活动通用参数。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import errno
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple, Union
from urllib.error import HTTPError
from urllib.parse import unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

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

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE_URL = os.getenv("DOUBAOWORK_BASE_URL", "").strip().rstrip("/") or "https://www.doubao.com"
TASK_NAME = "豆包工作每日奖励"
CATALOG_ID = "1c1e358994056868"
NOTIFICATION_TASKS = ("工作签到查询", "工作每日签到", "天天领额度签到")
TRUTHY = frozenset(("1", "true", "yes", "on"))
FALSY = frozenset(("0", "false", "no", "off"))
ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌"}
OUTCOME_LABELS = {"success": "成功", "already": "已完成", "skipped": "跳过", "failed": "失败"}
OFFICIAL_HOSTS = frozenset(("doubao.com", "www.doubao.com"))
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/147.0.0.0 Safari/537.36"
)
DEFAULT_CLIENT_VERSION = "2.33.5"
RUNTIME_VERSION = "3.42.2"
V3_GROUP = "pc_incentive_task_mvp_v3"
LEGACY_CLAIM_PATH = "/alice/ug/campaign/item/reward/claim/"
CLAIM_PATH = "/alice/ug/campaign/landing/checkin"
CLAIM_ENDPOINT_ITEM_REWARD = "item_reward"
CLAIM_ENDPOINT_LANDING_CHECKIN = "landing_checkin"
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.getenv("DOUBAOWORK_STATE_FILE", "").strip() or os.path.join(
    SCRIPT_DIR, "doubaowork_state.json"
)
__version__ = "1.4.0"
STATE_VERSION = 1
CONFIRM_BUDGET_SECONDS = 18.0
CONFIRM_POLL_DELAYS = (0.0, 2.0, 4.0)
RETRY_GAP_MS = 10 * 60 * 1000
CONFIRM_WINDOW_MS = 30 * 60 * 1000
MAX_ROUNDS = 4
DIRECT_REJECT_STATUSES = frozenset((401, 403, 429))
CONDITIONAL_REJECT_STATUSES = frozenset((400, 404, 405, 422))
AUTH_BUSINESS_CODES = frozenset((710012001,))
RATE_LIMIT_BUSINESS_CODES = frozenset((710022004,))
EXPLICIT_REJECT_BUSINESS_CODES = AUTH_BUSINESS_CODES | RATE_LIMIT_BUSINESS_CODES
OFFICIAL_SYSTEM_ERROR_CODE = 710010702
CONFIRMING_MARKERS = ("领取结果确认中", "确认中", "稍后重试")
BEIJING_TZ = timezone(timedelta(hours=8))


class DoubaoError(RuntimeError):
    def __init__(
        self,
        message: str,
        status: int = 0,
        code: Any = None,
        diagnostic: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message)
        self.status = int(status or 0)
        self.code = code
        self.diagnostic = dict(diagnostic or {})


class DoubaoAuthError(DoubaoError):
    pass


class DoubaoRateLimitError(DoubaoError):
    pass


class DoubaoRiskError(DoubaoError):
    pass


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


_SENSITIVE_ASSIGNMENT = re.compile(
    r"(?i)\b(sessionid(?:_ss)?|sid_guard|uid_tt(?:_ss)?|passport_csrf_token|"
    r"cookie(?:header)?|authorization|access_token|refresh_token|id_token|token|"
    r"device_id|web_id|s_v_web_id|fp|fingerprint|signature|sign|sid|phone|mobile)\s*[:=]\s*[\"']?([^\"'\s;,}&]+)"
)
_BEARER_TOKEN = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{8,}")
_JWT_TOKEN = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_PHONE_NUMBER = re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)")


def _configured_secret_values() -> List[str]:
    names = (
        "DOUBAOWORK_DEVICE_ID",
        "DOUBAOWORK_WEB_ID",
        "DOUBAOWORK_FINGERPRINT",
        "DOUBAOWORK_PROXY",
    )
    return [value for value in (os.getenv(name, "").strip() for name in names) if value]


def redact_sensitive_text(
    value: Any, secrets: Iterable[str] = (), max_length: Optional[int] = 500,
) -> str:
    """Remove credential-shaped values before a log or notification leaves the process."""
    text = str(value or "")
    explicit_values = {str(item) for item in secrets if str(item)}
    for secret in sorted(explicit_values, key=len, reverse=True):
        text = text.replace(secret, "[REDACTED]")
    configured_values = {str(item) for item in _configured_secret_values() if len(str(item)) >= 6}
    for secret in sorted(configured_values, key=len, reverse=True):
        text = text.replace(secret, "[REDACTED]")
    text = _SENSITIVE_ASSIGNMENT.sub(
        lambda match: match.group(1) + "=[REDACTED]",
        text,
    )
    text = _BEARER_TOKEN.sub("Bearer [REDACTED]", text)
    text = _JWT_TOKEN.sub("[REDACTED_TOKEN]", text)
    text = _PHONE_NUMBER.sub("[REDACTED_PHONE]", text)
    text = re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", lambda match: ascii(match[0])[1:-1], text)
    return text[:max_length]


def account_secret_values(account: Optional["Account"]) -> List[str]:
    if account is None:
        return []
    values = [account.cookie, *account.cookie_pairs.values()]
    for value in (
        account.device_id,
        account.web_id,
        account.fingerprint,
        account.proxy,
    ):
        if value:
            values.append(value)
    if account.proxy:
        try:
            parsed = urlsplit(
                account.proxy if "://" in account.proxy else "http://" + account.proxy
            )
            for value in (parsed.username, parsed.password):
                if value:
                    values.extend((value, unquote(value)))
        except ValueError:
            pass
    return [value for value in values if value]


def _session_cookie_shape(account: Optional["Account"]) -> str:
    if account is None:
        return "unknown"
    session_id = account.cookie_pairs.get("sessionid", "")
    session_id_ss = account.cookie_pairs.get("sessionid_ss", "")
    if session_id and session_id_ss:
        return "both_equal" if session_id == session_id_ss else "both_distinct"
    if session_id:
        return "sessionid_only"
    if session_id_ss:
        return "sessionid_ss_only"
    return "missing"


def _device_context_shape(account: Optional["Account"]) -> str:
    if account is None:
        return "unknown"
    if account.device_id:
        return "device_id"
    if account.fingerprint:
        return "fingerprint"
    return "none"


def build_diagnostic(
    account: Optional["Account"],
    action: str,
    client: Any,
    pending: str,
    result: Optional[Dict[str, Any]] = None,
    error: Optional[BaseException] = None,
) -> Dict[str, Any]:
    client_last = getattr(client, "last_diagnostic", {}) if client is not None else {}
    client_last = client_last if isinstance(client_last, dict) else {}
    error_last = getattr(error, "diagnostic", {}) if error is not None else {}
    error_last = error_last if isinstance(error_last, dict) and error_last else {}
    last = error_last or client_last
    secrets = account_secret_values(account)
    if error is not None:
        message = str(error)
        business_code = getattr(error, "code", None)
    elif isinstance(result, dict):
        message = str(result.get("message", ""))
        business_code = result.get("business_code")
    else:
        message = str(last.get("message", ""))
        business_code = last.get("business_code")
    if business_code is None:
        business_code = last.get("business_code")

    checked_in_today: Optional[bool] = None
    if isinstance(result, dict) and "checked_in_today" in result:
        checked_value = result.get("checked_in_today")
        checked_in_today = checked_value if isinstance(checked_value, bool) else None
    elif isinstance(last.get("checked_in_today"), bool):
        checked_in_today = last["checked_in_today"]
    elif isinstance(client_last.get("checked_in_today"), bool):
        checked_in_today = client_last["checked_in_today"]

    payload = {
        "action": action,
        "account": redact_sensitive_text(account.name if account else "", secrets),
        "request_path": last.get("request_path"),
        "http_status": last.get("http_status"),
        "business_code": business_code,
        "message": redact_sensitive_text(message, secrets),
        "upstream_message": redact_sensitive_text(last.get("message", ""), secrets),
        "checked_in_today": checked_in_today,
        "pending": pending,
        "session_cookie_shape": _session_cookie_shape(account),
        "device_context": _device_context_shape(account),
        "has_device_id": bool(account and account.device_id),
        "has_web_id": bool(account and account.web_id),
        "has_fp": bool(account and account.fingerprint),
    }
    for key in ("launch_shape", "launch_group_missing", "detail_probe"):
        if isinstance(result, dict) and key in result:
            value = result[key]
            if key == "detail_probe":
                value = {
                    key: redact_sensitive_text(item, secrets) if isinstance(item, str) else item
                    for key, item in value.items()
                }
            payload[key] = value
    return payload


def log_diagnostic(
    account: Optional["Account"],
    action: str,
    client: Any,
    pending: str,
    result: Optional[Dict[str, Any]] = None,
    error: Optional[BaseException] = None,
) -> None:
    payload = build_diagnostic(account, action, client, pending, result, error)
    print("   🩺 诊断: " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")), flush=True)


def first_text(value: Any, keys: Iterable[str]) -> str:
    if not isinstance(value, dict):
        return ""
    for key in keys:
        item = value.get(key)
        if isinstance(item, str) and item.strip():
            return item.strip()
        if isinstance(item, (int, float)):
            return str(item)
    return ""


def number(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            parsed = float(value)
        except OverflowError:
            return None
        return parsed if math.isfinite(parsed) else None
    if isinstance(value, str):
        try:
            parsed = float(value.strip())
        except (TypeError, ValueError):
            return None
        return parsed if math.isfinite(parsed) else None
    return None


def integer(value: Any) -> Optional[int]:
    parsed = number(value)
    if parsed is None:
        return None
    return int(parsed)


def exact_integer(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if math.isfinite(value) and value.is_integer() else None
    if isinstance(value, str):
        text = value.strip()
        if re.fullmatch(r"[+-]?[0-9]+", text):
            try:
                return int(text)
            except ValueError:
                return None
    return None


def now_ms() -> int:
    return int(time.time() * 1000)


def beijing_date_key(timestamp_ms: int) -> str:
    return datetime.fromtimestamp(timestamp_ms / 1000, BEIJING_TZ).strftime("%Y-%m-%d")


def _valid_date_key(value: str) -> bool:
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%Y-%m-%d") == value
    except (TypeError, ValueError):
        return False


def _cookie_pairs_from_json(value: Any) -> List[Tuple[str, str]]:
    result: List[Tuple[str, str]] = []
    if isinstance(value, dict):
        for name, item in value.items():
            if isinstance(item, str):
                result.append((str(name), item))
        return result
    if isinstance(value, list):
        for item in value:
            if not isinstance(item, dict):
                continue
            domain = str(item.get("domain") or "")
            path = str(item.get("path") or "/")
            if domain and domain not in (
                "doubao.com",
                ".doubao.com",
                "www.doubao.com",
                ".www.doubao.com",
            ):
                continue
            if path not in ("", "/"):
                continue
            name = str(item.get("name") or "")
            value = item.get("value")
            if name and isinstance(value, str):
                result.append((name, value))
    return result


def parse_cookie(raw: str) -> Dict[str, str]:
    text = str(raw or "").strip()
    if not text:
        raise DoubaoError("Cookie 为空")
    pairs: List[Tuple[str, str]] = []
    if text.startswith("{") or text.startswith("["):
        try:
            pairs = _cookie_pairs_from_json(json.loads(text))
        except (ValueError, RecursionError):
            raise DoubaoError("Cookie JSON 格式无效") from None
    else:
        for part in text.split(";"):
            part = part.strip()
            if not part or "=" not in part:
                continue
            name, value = part.split("=", 1)
            pairs.append((name.strip(), value.strip().strip('"')))

    result: Dict[str, str] = {}
    name_re = re.compile(r"^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$")
    for name, value in pairs:
        if not name or not name_re.fullmatch(name):
            continue
        if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in value):
            raise DoubaoError("Cookie 含非法控制字符")
        if value:
            result[name] = value
    if not any(result.get(name) for name in ("sessionid", "sessionid_ss")):
        raise DoubaoAuthError(
            "Cookie 缺少 sessionid / sessionid_ss，请重新登录豆包工作后复制完整 Cookie"
        )
    size = sum(len(name) + len(value) + 3 for name, value in result.items())
    if size > 128 * 1024:
        raise DoubaoError("Cookie 过长")
    return result


def cookie_header(pairs: Dict[str, str]) -> str:
    return "; ".join("%s=%s" % (name, value) for name, value in pairs.items())


@dataclass
class Account:
    name: str
    cookie: str
    cookie_pairs: Dict[str, str]
    user_agent: str = DEFAULT_USER_AGENT
    client_version: str = DEFAULT_CLIENT_VERSION
    device_id: str = ""
    web_id: str = ""
    fingerprint: str = ""
    proxy: str = ""


def account_ledger_key(account: Account) -> str:
    identity = account.cookie_pairs.get("sessionid") or account.cookie_pairs.get("sessionid_ss")
    if not identity:
        raise DoubaoError("账号缺少可用于签到台账的身份 Cookie")
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


@dataclass
class PendingAttempt:
    group: str
    item: str
    submitted_at: int
    rounds: int
    points: Optional[float]
    endpoint: str = CLAIM_ENDPOINT_ITEM_REWARD
    upstream_failure: Optional[int] = None

    @classmethod
    def from_dict(cls, value: Any) -> "PendingAttempt":
        if not isinstance(value, dict):
            raise _invalid_ledger()
        group = value.get("group")
        item = value.get("item")
        submitted_at = value.get("submitted_at")
        rounds = value.get("rounds")
        points = value.get("points")
        endpoint = value.get("endpoint")
        if endpoint in (None, "", LEGACY_CLAIM_PATH, CLAIM_ENDPOINT_ITEM_REWARD):
            endpoint = CLAIM_ENDPOINT_ITEM_REWARD
        elif endpoint in (CLAIM_PATH, CLAIM_ENDPOINT_LANDING_CHECKIN):
            endpoint = CLAIM_ENDPOINT_LANDING_CHECKIN
        else:
            raise _invalid_ledger()
        upstream_failure = value.get("upstream_failure")
        if not isinstance(group, str) or not group.strip():
            raise _invalid_ledger()
        if not isinstance(item, str) or not item.strip():
            raise _invalid_ledger()
        if not isinstance(submitted_at, int) or isinstance(submitted_at, bool) or submitted_at <= 0:
            raise _invalid_ledger()
        if not isinstance(rounds, int) or isinstance(rounds, bool) or rounds < 1:
            raise _invalid_ledger()
        if points is not None:
            parsed_points = number(points)
            if parsed_points is None or parsed_points < 0:
                raise _invalid_ledger()
            points = parsed_points
        if upstream_failure is not None:
            parsed_failure = exact_integer(upstream_failure)
            if parsed_failure is None or parsed_failure <= 0:
                raise _invalid_ledger()
            upstream_failure = parsed_failure
        return cls(
            group.strip(),
            item.strip(),
            submitted_at,
            rounds,
            points,
            endpoint,
            upstream_failure,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "group": self.group,
            "item": self.item,
            "submitted_at": self.submitted_at,
            "rounds": self.rounds,
            "points": self.points,
            "endpoint": self.endpoint,
            "upstream_failure": self.upstream_failure,
        }

    def retry_at(self, at_ms: int) -> Optional[int]:
        next_at = at_ms + RETRY_GAP_MS
        in_window = next_at <= self.submitted_at + CONFIRM_WINDOW_MS
        same_day = beijing_date_key(next_at) == beijing_date_key(at_ms)
        return next_at if self.rounds < MAX_ROUNDS and in_window and same_day else None


@dataclass
class LedgerEntry:
    day: str
    pending: Optional[PendingAttempt]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "day": self.day,
            "pending": self.pending.to_dict() if self.pending else None,
        }


def _invalid_ledger() -> DoubaoError:
    return DoubaoError(
        "豆包工作签到记录无效，已停止提交领取以避免重复操作",
        500,
    )


_LEDGER_THREAD_LOCK = threading.Lock()


def ledger_lock_path(state_path: str) -> str:
    custom = os.getenv("DOUBAOWORK_LOCK_FILE", "").strip()
    return os.path.abspath(custom or state_path + ".lock")


@contextmanager
def _ledger_lock(lock_path: str):
    """Serialize ledger access across threads and processes with one fixed file."""
    directory = os.path.dirname(os.path.abspath(lock_path))
    os.makedirs(directory, exist_ok=True)
    with _LEDGER_THREAD_LOCK:
        descriptor = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            if os.name == "nt":
                import msvcrt

                while True:
                    try:
                        os.lseek(descriptor, 0, os.SEEK_SET)
                        msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
                        break
                    except OSError as error:
                        if error.errno not in (
                            errno.EACCES,
                            errno.EAGAIN,
                            errno.EDEADLK,
                        ):
                            raise
                        time.sleep(0.05)
            else:
                import fcntl

                fcntl.flock(descriptor, fcntl.LOCK_EX)
            try:
                yield
            finally:
                if os.name == "nt":
                    os.lseek(descriptor, 0, os.SEEK_SET)
                    msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(descriptor, fcntl.LOCK_UN)
        finally:
            os.close(descriptor)


def _atomic_write_json(path: str, value: Dict[str, Any]) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    descriptor, temp_path = tempfile.mkstemp(
        prefix=os.path.basename(path) + ".",
        suffix=".tmp",
        dir=directory,
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, path)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


class CheckinLedgerStore:
    def __init__(
        self,
        path: str,
        account_key: str,
        now_ms_fn: Callable[[], int] = now_ms,
    ):
        if not account_key:
            raise DoubaoError("豆包工作签到台账缺少账号标识", 500)
        self.path = os.path.abspath(path)
        self.account_key = account_key
        self.now_ms_fn = now_ms_fn
        self.document = self._load_document()

    def _load_document(self) -> Dict[str, Any]:
        if not os.path.exists(self.path):
            return {"version": STATE_VERSION, "accounts": {}}
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                value = json.load(handle)
        except json.JSONDecodeError as error:
            raise _invalid_ledger() from error
        if not isinstance(value, dict):
            raise _invalid_ledger()
        accounts = value.get("accounts")
        if value.get("version") != STATE_VERSION or not isinstance(accounts, dict):
            raise _invalid_ledger()
        return value

    def load(self) -> LedgerEntry:
        today = beijing_date_key(self.now_ms_fn())
        stored = self.document["accounts"].get(self.account_key)
        if stored is None:
            return LedgerEntry(today, None)
        if not isinstance(stored, dict):
            raise _invalid_ledger()
        day = stored.get("day")
        if not isinstance(day, str) or not _valid_date_key(day):
            raise _invalid_ledger()
        if day > today:
            raise DoubaoError("系统日期早于豆包工作签到记录，请先校准时间", 500)
        if day < today:
            return LedgerEntry(today, None)
        pending_value = stored.get("pending")
        pending = None
        if pending_value is not None:
            pending = PendingAttempt.from_dict(pending_value)
            if beijing_date_key(pending.submitted_at) != day:
                raise _invalid_ledger()
        return LedgerEntry(day, pending)

    def save(self, entry: LedgerEntry) -> None:
        self.document["accounts"][self.account_key] = entry.to_dict()
        _atomic_write_json(self.path, self.document)


def ledger_pending_state(
    account_key: str,
    state_path: Optional[str] = None,
    now_ms_fn: Callable[[], int] = now_ms,
) -> str:
    try:
        entry = CheckinLedgerStore(state_path or STATE_FILE, account_key, now_ms_fn).load()
    except (DoubaoError, OSError, TypeError, ValueError, OverflowError, RecursionError):
        return "unreadable"
    if entry.pending is None:
        return "none"
    if entry.pending.upstream_failure == OFFICIAL_SYSTEM_ERROR_CODE:
        return "pending_sdk_required"
    if entry.pending.endpoint == CLAIM_ENDPOINT_LANDING_CHECKIN:
        return "pending_landing_checkin"
    return "pending_item_reward"


def _account_from_cookie(name: str, cookie: str) -> Account:
    pairs = parse_cookie(cookie)
    return Account(
        name=name or "豆包工作",
        cookie=cookie_header(pairs),
        cookie_pairs=pairs,
        user_agent=os.getenv("DOUBAOWORK_USER_AGENT", "").strip() or DEFAULT_USER_AGENT,
        client_version=os.getenv("DOUBAOWORK_CLIENT_VERSION", "").strip() or DEFAULT_CLIENT_VERSION,
        device_id=os.getenv("DOUBAOWORK_DEVICE_ID", "").strip() or pairs.get("device_id", ""),
        web_id=os.getenv("DOUBAOWORK_WEB_ID", "").strip() or pairs.get("web_id", ""),
        fingerprint=(
            os.getenv("DOUBAOWORK_FINGERPRINT", "").strip()
            or pairs.get("s_v_web_id", "")
            or pairs.get("fp", "")
        ),
        proxy=os.getenv("DOUBAOWORK_PROXY", "").strip(),
    )


def load_accounts(legacy_daily: bool = False, custom_cookie: bool = False) -> List[Union[Account, DoubaoError]]:
    accounts: List[Union[Account, DoubaoError]] = []
    legacy = os.getenv("DOUBAO_COOKIE", "")
    if legacy_daily and not legacy.strip():
        # The old generic COOKIE name is only meaningful in the explicitly migrated job.
        legacy = os.getenv("COOKIE", "")
    file_path = os.getenv("DOUBAOWORK_ACCOUNTS_FILE", "").strip()
    if legacy_daily and (custom_cookie or legacy.strip()):
        file_path = ""
    if file_path:
        try:
            with open(file_path, encoding="utf-8") as handle:
                data = json.load(handle)
            rows = data.get("accounts") if isinstance(data, dict) else data
            if not isinstance(rows, list) or not rows:
                raise ValueError("账号列表为空或格式无效")
        except (OSError, ValueError, RecursionError):
            accounts.append(DoubaoError("无法读取 DOUBAOWORK_ACCOUNTS_FILE 中的账号列表"))
        else:
            for index, row in enumerate(rows, 1):
                cookie = first_text(row, ("cookie", "cookieHeader", "cookie_header"))
                name = first_text(row, ("name", "备注")) or "账号%d" % index
                try:
                    account = _account_from_cookie(name, cookie)
                except DoubaoError as error:
                    accounts.append(error)
                    continue
                for field, aliases in (
                    ("user_agent", ("user_agent", "userAgent")),
                    ("client_version", ("client_version", "clientVersion")),
                    ("device_id", ("device_id", "deviceId")),
                    ("web_id", ("web_id", "webId")),
                    ("fingerprint", ("fingerprint",)),
                    ("proxy", ("proxy",)),
                ):
                    value = first_text(row, aliases)
                    if value:
                        setattr(account, field, value)
                accounts.append(account)

    canonical = os.getenv("DOUBAOWORK_COOKIES", "")
    # Avoid moving accounts from the Work schedule into an existing daily write job.
    rows = [legacy] if legacy_daily and legacy.strip() else [canonical]
    for line in "\n".join(rows).splitlines():
        line = line.strip()
        if not line:
            continue
        prefix, separator, rest = line.partition("|")
        if separator and "=" not in prefix and not line.startswith(("{", "[")):
            name, cookie = prefix.strip(), rest.strip()
        else:
            name, cookie = "账号%d" % (len(accounts) + 1), line
        try:
            if custom_cookie and not cookie.startswith(("{", "[")):
                if not any(part.partition("=")[2].strip() for part in cookie.split(";")):
                    raise DoubaoError("Cookie 至少需要一个非空的名称与值")
                pairs = {}
                for field in cookie.split(";"):
                    key, separator, value = field.strip().partition("=")
                    if separator and key and value:
                        pairs[key.strip()] = value.strip()
                accounts.append(Account(name, cookie, pairs))
            else:
                accounts.append(_account_from_cookie(name, cookie))
        except DoubaoError as error:
            accounts.append(error)

    single = os.getenv("DOUBAOWORK_COOKIE", "").strip()
    if single and (not legacy_daily or (not legacy.strip() and not custom_cookie)):
        try:
            accounts.append(_account_from_cookie("单账号", single))
        except DoubaoError as error:
            accounts.append(error)
    return accounts


def deduplicate_accounts(entries: List[Tuple[int, Union[Account, DoubaoError]]]) -> Tuple[
    List[Tuple[int, Union[Account, DoubaoError]]], List[int]
]:
    """Keep the first configuration for an exact session, including either Cookie alias."""
    seen = set()
    selected = []
    duplicates = []
    for index, account in entries:
        if isinstance(account, Account):
            identity = {
                account.cookie_pairs[name] for name in ("sessionid", "sessionid_ss") if account.cookie_pairs.get(name)
            }
            if not identity:
                identity = {tuple(sorted(account.cookie_pairs.items()))}
            duplicate = bool(seen.intersection(identity))
            seen.update(identity)
            if duplicate:
                duplicates.append(index)
                continue
        selected.append((index, account))
    return selected, duplicates


def daily_setting(name: str, fallback: str = "") -> str:
    return os.getenv(name, "").strip() or fallback


def agw_param_enabled() -> bool:
    return daily_setting("DOUBAOWORK_SEND_AGW_PARAM").lower() in TRUTHY


def agw_aid() -> int:
    value = exact_integer(daily_setting("DOUBAOWORK_AID", "497858"))
    if value is None or value <= 0:
        raise DoubaoError("DOUBAOWORK_AID 须为正整数")
    return value


def build_agw_common_param(account: Account) -> Dict[str, Any]:
    """Build the optional plain JSON activity parameters using this account's context."""
    aid = agw_aid()
    device_id = account.device_id or daily_setting("DOUBAOWORK_DEVICE_ID")
    web_id = account.web_id or daily_setting("DOUBAOWORK_WEB_ID")
    pc_version = account.client_version or daily_setting("DOUBAOWORK_CLIENT_VERSION")
    region = daily_setting("DOUBAOWORK_REGION", "cn")
    platform = daily_setting("DOUBAOWORK_DEVICE_PLATFORM", "web")
    params = {
        "aid": aid,
        "real_aid": aid,
        "version_code": daily_setting("DOUBAOWORK_VERSION_CODE", "0"),
        "language": daily_setting("DOUBAOWORK_LANGUAGE", "zh"),
        "device_platform": platform,
        "doubao_device_platform": platform,
        "os": daily_setting("DOUBAOWORK_OS", "windows"),
        "pkg_type": daily_setting("DOUBAOWORK_PKG_TYPE", "web"),
        "device_id": device_id,
        "pc_version": pc_version,
        "doubao_pc_version": pc_version,
        "web_id": web_id,
        "tea_uuid": web_id or device_id,
        "region": region,
        "sys_region": region,
        "samantha_web": 1,
        "web_platform": platform,
        "use-olympus-account": 1,
    }
    return {key: value for key, value in params.items() if value}


def daily_headers(*, campaign: bool = False) -> Dict[str, str]:
    try:
        extra = json.loads(daily_setting("DOUBAO_EXTRA_HEADERS", "{}"))
        if not isinstance(extra, dict):
            raise ValueError
        headers = {str(name): str(value) for name, value in extra.items()}
    except (ValueError, RecursionError):
        raise DoubaoError("DOUBAO_EXTRA_HEADERS 需填写请求头名与值的 JSON 对象") from None
    if campaign and any(name.lower() == "host" for name in headers):
        raise DoubaoError("活动模式固定使用豆包官方主机，不能设置 Host")
    defaults = {
        "User-Agent": daily_setting("DOUBAO_USER_AGENT", DEFAULT_USER_AGENT),
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Accept-Encoding": "identity",
    }
    for key, value in defaults.items():
        if not any(name.lower() == key.lower() for name in headers):
            headers[key] = value
    if any(not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name)
           or not re.fullmatch(r"[\t\x20-\x7e\x80-\xff]*", value) for name, value in headers.items()):
        raise DoubaoError("请求头或浏览器标识包含无效字符")
    return {key: value for key, value in headers.items() if key.lower() != "cookie"}


def daily_timeout() -> float:
    try:
        value = float(daily_setting("DOUBAO_TIMEOUT", "20"))
        if 3 <= value <= 120:
            return value
    except ValueError:
        pass
    raise DoubaoError("DOUBAO_TIMEOUT 须为 3 至 120 秒")


@dataclass
class DailyCustomRequest:
    url: str
    method: str
    body: Optional[bytes]
    timeout: float
    attempts: int
    delay: float
    headers: Dict[str, str]
    keywords: Dict[str, Tuple[str, ...]]
    criteria: Tuple[str, ...]

    def uses_campaign_endpoint(self) -> bool:
        address = urlsplit(self.url)
        if (
            address.scheme != "https" or address.hostname not in {"doubao.com", "www.doubao.com"}
            or address.port not in (None, 443) or address.path.rstrip("/") != CLAIM_PATH
            or self.method != "POST"
        ):
            return False
        body = json.loads(self.body) if self.body else None
        return isinstance(body, dict) and body.get("scene") == V3_GROUP

    @classmethod
    def load(cls) -> "DailyCustomRequest":
        url = daily_setting("DOUBAO_CHECKIN_URL", daily_setting("CHECKIN_URL"))
        try:
            request_url = urlsplit(url)
            if (request_url.scheme != "https" or request_url.hostname not in OFFICIAL_HOSTS
                    or request_url.port not in (None, 443) or request_url.username is not None):
                raise ValueError
            if re.search(r"[\x00-\x20\x7f]", url):
                raise ValueError
        except ValueError:
            raise DoubaoError("DOUBAO_CHECKIN_URL（兼容 CHECKIN_URL）须为豆包官方 HTTPS 地址") from None
        method = daily_setting("DOUBAO_CHECKIN_METHOD", "POST").upper()
        if method not in {"GET", "POST", "PUT"}:
            raise DoubaoError("DOUBAO_CHECKIN_METHOD 仅接受 GET、POST 或 PUT")
        body = daily_setting("DOUBAO_CHECKIN_BODY")
        try:
            if body:
                json.loads(body)
        except (ValueError, RecursionError):
            raise DoubaoError("DOUBAO_CHECKIN_BODY 需填写有效 JSON") from None
        timeout = daily_timeout()
        try:
            attempts = max(1, int(daily_setting("DOUBAO_RETRY", "3")))
            delay = float(daily_setting("DOUBAO_RETRY_BACKOFF", "3"))
            if not 0 <= delay <= 60:
                raise ValueError
        except ValueError:
            raise DoubaoError("重试次数须为整数，重试间隔须为 0 至 60 秒") from None
        headers = daily_headers()
        allowed_hosts = {request_url.hostname, f"{request_url.hostname}:443"}
        if any(name.lower() == "host" and value.lower() not in allowed_hosts for name, value in headers.items()):
            raise DoubaoError("自定义请求的 Host 须与豆包官方请求地址一致")
        terms = {
            "SUCCESS": daily_setting("DOUBAO_SUCCESS_KEYWORDS", "签到成功,领取成功,签到完成,success"),
            "ALREADY": daily_setting("DOUBAO_ALREADY_KEYWORDS", "已签到,已经签到,今日已领,重复签到,already"),
            "AUTH": daily_setting("DOUBAO_AUTH_KEYWORDS", "未登录,登录已过期,not login,unauthorized,401,403"),
            "RISK": daily_setting("DOUBAO_RISK_KEYWORDS", "风控,验证,captcha,risk,verify,verification,challenge,频繁"),
        }
        keywords = {
            key: tuple(term.strip().casefold() for term in value.replace("，", ",").split(",") if term.strip())
            for key, value in terms.items()
        }
        criteria = tuple(rule.strip() for rule in daily_setting("DOUBAO_SUCCESS_JSON_PATH").replace("，", ",").split(",") if rule.strip())
        return cls(url, method, body.encode("utf-8") if body else None, timeout, attempts, delay, headers, keywords, criteria)


class DailySameOriginRedirect(HTTPRedirectHandler):
    @staticmethod
    def origin(url: str) -> tuple:
        parts = urlsplit(url)
        return parts.scheme, parts.hostname, parts.port or (443 if parts.scheme == "https" else 80)

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if self.origin(req.full_url) != self.origin(newurl) or urlsplit(newurl).username is not None:
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def daily_custom_status(status: int, reply: str, request: DailyCustomRequest) -> Tuple[str, str]:
    try:
        data = json.loads(reply)
    except (ValueError, RecursionError):
        data = None
    text = json.dumps(data, ensure_ascii=False).casefold() if data is not None else reply.casefold()
    status_text = first_text(data, ("message", "msg", "error", "detail")).casefold() if isinstance(data, dict) else text
    for key, description in (
        ("RISK", "请求触发验证或风控，请从正常登录方式处理"),
        ("AUTH", "登录凭据已失效，请重新登录"),
    ):
        if (status == 429 or (status in (401, 403) and key == "AUTH")
                or any(word in status_text for word in request.keywords[key])):
            return "stop", description
    if not 200 <= status < 300:
        message = f"请求失败，HTTP {status}"
        return ("retry" if status == 408 or status >= 500 else "failed"), message
    for key, outcome, description in (("ALREADY", "already", "已签到"), ("SUCCESS", "success", "已核对签到成功")):
        if key == "SUCCESS" and isinstance(data, dict) and data.get("success") is False:
            continue
        field = key.casefold()
        if field in request.keywords[key] and isinstance(data, dict) and data.get(field) is True:
            return outcome, description
        if any(word != field and word in text for word in request.keywords[key]):
            return outcome, description
        prose = re.sub(f'"{field}"\\s*:', "", text)
        if field in request.keywords[key] and re.search(rf"\b{field}\b", prose):
            return outcome, description
    if not isinstance(data, dict) or data.get("success") is not False:
        for rule in request.criteria:
            path, separator, literal = rule.partition("=")
            if not separator:
                continue
            value = data
            try:
                for key in path.strip().split("."):
                    value = value[int(key)] if isinstance(value, list) else value[key]
            except (ValueError, IndexError, KeyError, TypeError):
                continue
            if value is not None and str(value).strip().casefold() == literal.strip().casefold():
                return "success", "签到结果匹配配置规则"
    return "retry", "响应缺少可确认的签到结果"


def daily_custom_sign(account: Account, config: DailyCustomRequest, timeline: "Timeline") -> dict:
    request = Request(config.url, data=config.body, method=config.method,
                      headers={**config.headers, "Cookie": account.cookie})
    opener = build_opener(DailySameOriginRedirect())
    amount = None
    for attempt in range(1, config.attempts + 1):
        started = time.monotonic()
        try:
            try:
                response = opener.open(request, timeout=config.timeout)
            except HTTPError as error:
                response = error
            with response:
                status = response.getcode()
                raw = response.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                raise DoubaoError("签到响应过大，停止处理")
            reply = raw.decode("utf-8", errors="replace")
            result, message = daily_custom_status(status, reply, config)
            detail = f"HTTP {status} · {message}"
        except (OSError, ValueError):
            result, message = "retry", "签到请求网络异常或超时"
            detail = message
        except DoubaoError as error:
            timeline.report(f"自定义签到请求 {attempt}/{config.attempts}", ICONS["failed"], started, str(error))
            raise
        timeline.report(f"自定义签到请求 {attempt}/{config.attempts}", ICONS.get(result, ICONS["failed"]), started, detail)
        if result in ("success", "already"):
            amount = log_daily_custom_result(reply, account)
        if result != "retry":
            break
        if attempt < config.attempts:
            time.sleep(config.delay * attempt)
    return {
        "status": result, "message": message, "checked_in_today": result in ("success", "already"), "points": amount,
    }


def log_daily_custom_result(reply: str, account: Account) -> Optional[int]:
    try:
        payload = json.loads(reply)
    except (ValueError, RecursionError):
        payload = None
    if isinstance(payload, dict):
        identity = official_identity(payload) or official_identity({"data": payload})
        if identity:
            log(f"   👤 官方账号：{safe_identity(identity, account)}")
    amount = re.search(r'(?:[+＋]|获得|领取|赠送)\s*(\d{1,12})\s*(?:活动)?额度|"(?:amount|credit|quota|reward)"\s*:\s*(\d{1,12})', reply)
    if amount:
        value = amount.group(1) or amount.group(2)
        if value not in account_secret_values(account) and not _PHONE_NUMBER.fullmatch(value):
            return int(value)
    return None


def doubao_origin(base_url: str) -> str:
    origin = base_url.rstrip("/")
    if origin not in ("https://www.doubao.com", "https://doubao.com"):
        raise DoubaoError("DOUBAOWORK_BASE_URL 仅接受豆包官方 HTTPS 根地址")
    return origin


def official_identity(payload: Dict[str, Any]) -> str:
    data = payload.get("data")
    if not isinstance(data, dict):
        return ""
    profiles = [data.get(key) for key in ("user", "user_info", "profile", "user_profile")]
    profiles.append(data)
    for keys in (
        ("nickname", "nick_name", "nickName", "display_name", "displayName", "username", "user_name", "userName"),
        ("public_uid", "publicUid"),
    ):
        for profile in profiles:
            if not isinstance(profile, dict):
                continue
            for key in keys:
                value = profile.get(key)
                if isinstance(value, str) and value.strip():
                    return value
                if isinstance(value, int) and not isinstance(value, bool):
                    return str(value)
    return ""


class DoubaoClient:
    def __init__(
        self, account: Account, session: Any = None, base_url: str = BASE_URL,
        timeline: Optional["Timeline"] = None,
    ):
        self.account = account
        self.base_url = doubao_origin(base_url)
        if session is None:
            try:
                import requests
            except ImportError:
                raise DoubaoError("缺少 Python 依赖 requests，请在青龙依赖管理中添加") from None
            session = requests.Session()
        self.session = session
        self.timeline = timeline
        self.identity = ""
        self.last_diagnostic: Dict[str, Any] = {}
        self.session.trust_env = False
        if account.proxy:
            self.session.proxies.update({"http": account.proxy, "https": account.proxy})

    def query_params(self) -> List[Tuple[str, str]]:
        params = [
            ("aid", "1044603"),
            ("real_aid", "1044603"),
            ("device_platform", "web"),
            ("version_code", "20800"),
            ("samantha_web", "1"),
            ("web_platform", "desktop"),
            ("doubao_device_platform", "desktop"),
            ("client_platform", "pc_client"),
            ("pkg_type", "release_version"),
            ("runtime", "web"),
            ("runtime_version", RUNTIME_VERSION),
            ("pc_version", self.account.client_version),
            ("doubao_pc_version", self.account.client_version),
            ("use-olympus-account", "1"),
            ("language", "zh"),
            ("region", "CN"),
            ("sys_region", "CN"),
        ]
        if self.account.device_id:
            params.append(("device_id", self.account.device_id))
        if self.account.web_id:
            params.append(("web_id", self.account.web_id))
        if self.account.device_id:
            params.append(("fp", "verify_" + self.account.device_id))
        elif self.account.fingerprint:
            params.append(("fp", self.account.fingerprint))
        return params

    def _headers(self) -> Dict[str, str]:
        return {
            "Cookie": self.account.cookie,
            "Origin": self.base_url,
            "Referer": self.base_url + "/chat/",
            "User-Agent": self.account.user_agent,
            "Agw-Js-Conv": "str",
            "Content-Type": "application/json",
            "Accept": "application/json, text/plain, */*",
        }

    def _transport(self, path: str, body: Any, timeout: float):
        return self.session.post(
            self.base_url + path, params=self.query_params(), headers=self._headers(),
            json=body, timeout=timeout, verify=True, allow_redirects=False,
        )

    def _attach_diagnostic(self, error: DoubaoError) -> DoubaoError:
        error.diagnostic = dict(self.last_diagnostic)
        return error

    def set_checked_in_today(self, checked: Optional[bool]) -> None:
        self.last_diagnostic["checked_in_today"] = checked

    def post(self, path: str, body: Any, timeout: float = 30.0) -> Dict[str, Any]:
        if self.timeline is None:
            return self._post(path, body, timeout)
        stage_name = {
            "/alice/user/launch": "读取登录和活动状态",
            "/alice/ug/campaign/v3/detail/": "回读活动详情",
            "/alice/ug/campaign/list/": "读取活动列表",
            CLAIM_PATH: "提交每日签到",
        }[path]
        with self.timeline.stage(stage_name) as details:
            try:
                payload = self._post(path, body, timeout)
            finally:
                details.append("%s，HTTP %s，业务码 %s" % (
                    path, self.last_diagnostic["http_status"], self.last_diagnostic["business_code"],
                ))
            identity = official_identity(payload)
            if identity and not self.identity:
                self.identity = identity
                log("   官方账号：%s" % safe_identity(identity, self.account))
            return payload

    def _post(self, path: str, body: Any, timeout: float) -> Dict[str, Any]:
        self.last_diagnostic = {
            "request_path": path,
            "http_status": None,
            "business_code": None,
            "message": "",
            "checked_in_today": None,
        }
        try:
            response = self._transport(path, body, timeout)
        except Exception:
            message = "豆包工作请求失败，请检查网络、代理或 TLS 证书"
            self.last_diagnostic["message"] = message
            raise self._attach_diagnostic(DoubaoError(message)) from None

        self.last_diagnostic["http_status"] = response.status_code
        try:
            payload = response.json()
        except ValueError:
            payload = None
        if not isinstance(payload, dict):
            message = "豆包工作未返回有效的 JSON 对象"
            self.last_diagnostic["message"] = message
            raise self._attach_diagnostic(DoubaoError(message, response.status_code))

        code = exact_integer(payload.get("code"))
        self.last_diagnostic["business_code"] = code
        detail = payload.get("error_detail") or payload.get("error") or payload
        upstream_message = first_text(detail, ("message", "msg", "error_msg", "error_message", "detail"))
        upstream_message = upstream_message or first_text(payload, ("msg", "message"))
        risk = re.search(r"风控|人机验证|captcha|verification required|challenge required", upstream_message, re.I)
        ok_code = code == 0 or (code == 200 and path.startswith("/alice/ug/"))
        if response.status_code == 401 or code in AUTH_BUSINESS_CODES or "not logged in" in upstream_message.lower():
            error = DoubaoAuthError("豆包工作登录态已失效，请重新登录", response.status_code, code)
        elif response.status_code == 429 or code in RATE_LIMIT_BUSINESS_CODES:
            error = DoubaoRateLimitError("豆包工作触发限流，请稍后重试", response.status_code, code)
        elif risk:
            error = DoubaoRiskError("豆包要求人机验证或触发风控，请前往官方客户端处理", response.status_code, code)
        elif 200 <= response.status_code < 300 and ok_code:
            return payload
        elif any(marker in upstream_message for marker in CONFIRMING_MARKERS):
            error = DoubaoError("豆包工作领取结果确认中", response.status_code, code)
        else:
            error = DoubaoError("豆包工作接口拒绝请求或返回无效的业务码", response.status_code, code)
        self.last_diagnostic["message"] = str(error)
        raise self._attach_diagnostic(error)


class DailyCampaignClient(DoubaoClient):
    """Transport fields used by the older Doubao daily campaign entry."""

    def __init__(self, account: Account, *, timeline: Optional["Timeline"] = None,
                 custom: Optional[DailyCustomRequest] = None):
        super().__init__(account, timeline=timeline, base_url="https://www.doubao.com")
        self.custom = custom
        self.pc_version = daily_setting("DOUBAO_PC_VERSION", "2.36.10")
        if not re.fullmatch(r"[0-9]{1,4}\.[0-9]{1,2}\.[0-9]{1,2}", self.pc_version):
            raise DoubaoError("DOUBAO_PC_VERSION 须为三段数字")
        major, minor, patch = map(int, self.pc_version.split("."))
        self.version_codes = tuple(dict.fromkeys((str(major * 10000 + minor * 100 + patch), "23610", "20800")))
        self.version_code = self.version_codes[0]
        self.daily_timeout = daily_timeout()
        self.extra_headers = daily_headers(campaign=True)
        self.reported: Dict[str, Union[str, int, float]] = {}

    def query_params(self) -> List[Tuple[str, str]]:
        return list({
            "aid": "497858", "real_aid": "497858", "language": "zh", "device_platform": "web",
            "doubao_device_platform": "web", "pkg_type": "release_version",
            "pc_version": self.pc_version, "version_code": self.version_code, "doubao_pc_version": "5.72.66",
            "samantha_web": "1", "web_platform": "desktop", "use-olympus-account": "1", "web_tab_id": "0",
            "device_id": "", "region": "", "sys_region": "",
        }.items())

    def _post(self, path: str, body: Any, timeout: float) -> Dict[str, Any]:
        phase_timeout = min(timeout, self.daily_timeout)
        if path != _detail_path(V3_GROUP):
            response = super()._post(path, body, phase_timeout)
            data = response.get("data")
            if isinstance(data, dict):
                date_label = str(data.get("checkin_date") or "")
                if re.fullmatch(r"[0-9]{4}(-?)[0-9]{2}\1[0-9]{2}", date_label):
                    self.reported["签到日期"] = date_label
            return response
        # Version probing is read-only. An auth/rate/risk outcome stops the request chain.
        attempts = (self.version_code, *(code for code in self.version_codes if code != self.version_code))
        for version in attempts:
            self.version_code = version
            try:
                response = super()._post(path, body, phase_timeout)
                data = response.get("data")
                progress = data.get("progress") if isinstance(data, dict) else None
                total = number(progress.get("total_amount")) if isinstance(progress, dict) else None
                if total is not None:
                    self.reported["查询时总额度"] = total
                return response
            except DoubaoError as error:
                if (isinstance(error, (DoubaoAuthError, DoubaoRateLimitError, DoubaoRiskError)) or error.status in (401, 403, 429)
                        or error.code != OFFICIAL_SYSTEM_ERROR_CODE or version == attempts[-1]):
                    raise

    def _headers(self) -> Dict[str, str]:
        headers = super()._headers()
        for key, value in self.extra_headers.items():
            existing = next((name for name in headers if name.lower() == key.lower()), key)
            headers[existing] = value
        return headers

    def _transport(self, path: str, body: Any, timeout: float):
        if self.custom is None or path != CLAIM_PATH:
            return super()._transport(path, body, timeout)
        return self.session.post(
            self.custom.url, headers={**self.custom.headers, "Cookie": self.account.cookie},
            data=self.custom.body, timeout=min(timeout, self.custom.timeout), verify=True, allow_redirects=False,
        )


def _walk_tasks(value: Any, group: str, output: List[Dict[str, Any]], depth: int = 0) -> None:
    if depth > 8 or not isinstance(value, dict):
        return
    current_group = first_text(value, ("campaign_group_code", "campaign_code")) or group
    for key in ("tasks", "campaigns", "milestones"):
        rows = value.get(key)
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            item = first_text(row, ("campaign_code", "task_code", "code"))
            if not item:
                continue
            row_group = first_text(row, ("campaign_group_code",)) or current_group
            daily_info = row.get("daily_checkin")
            daily = isinstance(daily_info, dict) and isinstance(
                daily_info.get("checked_in_today"), bool
            )
            checked = bool(
                isinstance(daily_info, dict) and daily_info.get("checked_in_today") is True
            )
            state = integer(row.get("task_status")) or 0
            direct = integer(row.get("reward_mode")) == 2 or key == "milestones"
            body = None
            if state == 2 or (daily and direct and state in (1, 4)):
                if direct:
                    body = {
                        "task_id": "",
                        "campaign_group_code": row_group,
                        "campaign_item_code": item,
                    }
                else:
                    task_id = first_text(row, ("task_id",))
                    if task_id:
                        body = {"task_id": task_id}
            points = None
            if isinstance(daily_info, dict):
                reward = daily_info.get("reward")
                if isinstance(reward, dict):
                    points = number(reward.get("reward_amount"))
            if points is None:
                summaries = row.get("reward_summaries")
                if isinstance(summaries, list) and summaries and isinstance(summaries[0], dict):
                    points = number(summaries[0].get("reward_amount"))
            task = {
                "key": item,
                "title": first_text(row, ("title", "name")) or item,
                "group": row_group,
                "state": state,
                "daily": daily,
                "checked": checked,
                "body": body,
                "points": points,
                "streak": integer(daily_info.get("continuous_days"))
                if isinstance(daily_info, dict)
                else None,
            }
            if not any(
                old["key"] == task["key"] and old["group"] == task["group"] for old in output
            ):
                output.append(task)
    child = value.get("campaign_group")
    if isinstance(child, dict):
        _walk_tasks(child, current_group, output, depth + 1)
    children = value.get("campaign_groups")
    if isinstance(children, list):
        for child in children:
            _walk_tasks(child, current_group, output, depth + 1)


def collect_tasks(payload: Dict[str, Any], group: str) -> List[Dict[str, Any]]:
    root = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    output: List[Dict[str, Any]] = []
    _walk_tasks(root, group, output)
    return output


def _activity_group(payload: Dict[str, Any]) -> str:
    data = payload.get("data")
    if not isinstance(data, dict):
        return ""
    info = data.get("ug_campaign_info")
    if not isinstance(info, dict):
        return ""
    return first_text(info, ("campaign_group_code",))


def _configured_campaign_group() -> str:
    return os.getenv("DOUBAOWORK_CAMPAIGN_GROUP", V3_GROUP).strip()


def _launch_shape(payload: Dict[str, Any]) -> Dict[str, Any]:
    data = payload.get("data") if isinstance(payload, dict) else None
    info = data.get("ug_campaign_info") if isinstance(data, dict) else None
    group = first_text(info, ("campaign_group_code",)) if isinstance(info, dict) else ""
    return {
        "data_is_object": isinstance(data, dict),
        "has_ug_campaign_info": isinstance(info, dict),
        "campaign_group_code": "present" if group else "missing",
    }


def _detail_path(group: str) -> str:
    return "/alice/ug/campaign/v3/detail/" if group == V3_GROUP else "/alice/ug/campaign/list/"


def _campaign_detail(client: DoubaoClient, group: str, timeout: float = 30.0) -> Dict[str, Any]:
    value = client.post(
        _detail_path(group),
        {"campaign_group_code": group},
        timeout=timeout,
    )
    data = value.get("data")
    if isinstance(data, dict):
        campaign_code = first_text(data, ("campaign_code",))
        if group == V3_GROUP and campaign_code and campaign_code != group:
            raise DoubaoError("豆包工作返回了不匹配的活动组", 502)
    daily_tasks = [row for row in collect_tasks(value, group) if row["daily"] and row["group"] == group]
    client.set_checked_in_today(daily_tasks[0]["checked"] if len(daily_tasks) == 1 else None)
    return value


def _validate_receipt(payload: Dict[str, Any]) -> bool:
    data = payload.get("data")
    if not isinstance(data, dict):
        raise DoubaoError("豆包工作未返回奖励领取回执")
    biz = data.get("biz_error")
    if biz is not None:
        if not isinstance(biz, dict):
            raise DoubaoError("豆包工作奖励领取回执的 biz_error 格式无效")
        code = exact_integer(biz.get("code"))
        if code != 0:
            raise DoubaoError(
                "豆包工作签到回执返回业务错误",
                code=code,
            )
    checked = data.get("checked_in")
    if checked is True:
        return True
    if checked is False:
        raise DoubaoError("豆包工作未完成签到，稍后查询官方状态", 502)
    raise DoubaoError("豆包工作签到回执缺少 checked_in，稍后查询官方状态", 502)


def _daily_task(payload: Dict[str, Any], group: str) -> Tuple[Optional[Dict[str, Any]], str]:
    rows = [row for row in collect_tasks(payload, group) if row["daily"] and row["group"] == group]
    if not rows:
        return None, "当前没有豆包工作每日签到任务"
    if len(rows) != 1:
        return None, "当前活动未提供可确认的唯一每日签到任务"
    return rows[0], ""


def _pending_task(payload: Dict[str, Any], attempt: PendingAttempt) -> Dict[str, Any]:
    for row in collect_tasks(payload, attempt.group):
        if row["daily"] and row["key"] == attempt.item and row["group"] == attempt.group:
            return row
    raise DoubaoError(
        "豆包工作回查未返回原签到任务，尚未确认到账；再次执行只查询结果",
        502,
    )


def _is_explicit_reject_error(error: DoubaoError) -> bool:
    business_code = exact_integer(error.code)
    return (
        error.code == "reward_rejected"
        or isinstance(error, (DoubaoAuthError, DoubaoRateLimitError, DoubaoRiskError))
        or error.status in DIRECT_REJECT_STATUSES
        or business_code in EXPLICIT_REJECT_BUSINESS_CODES
    )


def _is_confirming_error(error: DoubaoError) -> bool:
    if _is_explicit_reject_error(error):
        return False
    message = str(error).strip()
    prefix = "豆包工作："
    if message.startswith(prefix):
        message = message[len(prefix) :]
    return any(marker in message for marker in CONFIRMING_MARKERS)


def _is_rejected_error(error: DoubaoError) -> bool:
    if _is_explicit_reject_error(error):
        return True
    return error.status in CONDITIONAL_REJECT_STATUSES and not _is_confirming_error(error)


def _ensure_ledger_day(entry: LedgerEntry, now_ms_fn: Callable[[], int]) -> None:
    if beijing_date_key(now_ms_fn()) != entry.day:
        raise DoubaoError(
            "签到确认已跨过北京时间零点，未将昨日结果计为今日签到，请重新查询今日活动",
            409,
        )


def _clear_pending(store: CheckinLedgerStore, entry: LedgerEntry) -> None:
    previous = entry.pending
    entry.pending = None
    try:
        store.save(entry)
    except (DoubaoError, OSError):
        entry.pending = previous
        log("⚠️ 清除豆包工作待确认签到记录失败")


def _completed_result(
    task: Dict[str, Any],
    submitted_now: bool,
    points: Optional[float],
) -> Dict[str, Any]:
    if submitted_now:
        return {
            "status": "claimed",
            "message": "豆包工作签到奖励已领取，已回查确认",
            "points": task["points"] if points is None else points,
            "streak": task["streak"],
            "completed": True,
            "query_only": False,
            "retry_at": None,
            "checked_in_today": True,
        }
    return {
        "status": "done",
        "message": "今日已领取豆包工作签到奖励，已由官方确认",
        "points": None,
        "streak": task["streak"],
        "completed": True,
        "query_only": False,
        "retry_at": None,
        "checked_in_today": True,
    }


def _reconcile_pending(
    client: DoubaoClient,
    store: CheckinLedgerStore,
    entry: LedgerEntry,
    submitted_now: bool,
    now_ms_fn: Callable[[], int],
    monotonic_fn: Callable[[], float],
    sleep_fn: Callable[[float], None],
    upstream_diagnostic: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    attempt = entry.pending
    if attempt is None:
        raise DoubaoError("豆包工作缺少待确认任务，未提交领取", 500)
    if attempt.upstream_failure == OFFICIAL_SYSTEM_ERROR_CODE:
        _ensure_ledger_day(entry, now_ms_fn)
        payload = _campaign_detail(client, attempt.group)
        _ensure_ledger_day(entry, now_ms_fn)
        task = _pending_task(payload, attempt)
        if task["checked"] is True:
            result = _completed_result(task, False, attempt.points)
            _clear_pending(store, entry)
            return result
        failure = DoubaoError(
            "710010702：当前 landing/checkin 需要官方活动页 SDK 生成的 "
            "biz_params/AgwCommonParam，纯 HTTP 无法可靠完成。"
            "请在官方客户端点击“立即签到”，然后再次运行脚本；"
            "pending 已保留，后续只会回读状态，不会重复提交。",
            502,
            OFFICIAL_SYSTEM_ERROR_CODE,
        )
        failure.diagnostic = dict(upstream_diagnostic or {})
        if not failure.diagnostic:
            current = getattr(client, "last_diagnostic", {})
            failure.diagnostic = dict(current) if isinstance(current, dict) else {}
        failure.diagnostic["checked_in_today"] = False
        raise failure
    deadline = monotonic_fn() + CONFIRM_BUDGET_SECONDS
    queried = False
    for delay in CONFIRM_POLL_DELAYS:
        if delay > 0:
            sleep_fn(delay)
        remaining = deadline - monotonic_fn()
        if remaining <= 0:
            raise DoubaoError(
                "豆包工作签到结果查询超时；领取记录已保留，再次执行只查询结果",
                504,
            )
        _ensure_ledger_day(entry, now_ms_fn)
        payload = _campaign_detail(client, attempt.group, timeout=max(0.1, remaining))
        if monotonic_fn() > deadline:
            raise DoubaoError(
                "豆包工作签到结果查询超时；领取记录已保留，再次执行只查询结果",
                504,
            )
        _ensure_ledger_day(entry, now_ms_fn)
        task = _pending_task(payload, attempt)
        queried = True
        if task["checked"] is True:
            result = _completed_result(task, submitted_now, attempt.points)
            _clear_pending(store, entry)
            return result
        if attempt.retry_at(now_ms_fn()) is None:
            break
    retry_at = attempt.retry_at(now_ms_fn())
    message = (
        "豆包工作领取结果待确认，稍后只查询结果，不会重复提交领取"
        if retry_at is not None
        else "豆包工作今日领取仍未确认，请前往官方客户端查看；再次执行仅查询结果，不会重复领取"
    )
    return {
        "status": "confirming",
        "message": message,
        "points": None,
        "streak": None,
        "completed": False,
        "query_only": True,
        "retry_at": retry_at if queried else None,
        "checked_in_today": False if queried else None,
    }


def claim_daily(
    client: DoubaoClient,
    state_path: Optional[str] = None,
    lock_path: Optional[str] = None,
    account_key: Optional[str] = None,
    now_ms_fn: Callable[[], int] = now_ms,
    monotonic_fn: Callable[[], float] = time.monotonic,
    sleep_fn: Callable[[float], None] = time.sleep,
    campaign_group: Optional[str] = None,
) -> Dict[str, Any]:
    key = account_key or account_ledger_key(client.account)
    ledger_path = state_path or STATE_FILE
    with _ledger_lock(lock_path or ledger_lock_path(ledger_path)):
        store = CheckinLedgerStore(ledger_path, key, now_ms_fn)
        entry = store.load()
        return _claim_daily_locked(
            client,
            store,
            entry,
            now_ms_fn,
            monotonic_fn,
            sleep_fn,
            campaign_group,
        )


def _claim_daily_locked(
    client: DoubaoClient,
    store: CheckinLedgerStore,
    entry: LedgerEntry,
    now_ms_fn: Callable[[], int],
    monotonic_fn: Callable[[], float],
    sleep_fn: Callable[[float], None],
    campaign_group: Optional[str] = None,
) -> Dict[str, Any]:
    if entry.pending is not None:
        entry.pending.rounds = min(MAX_ROUNDS, entry.pending.rounds + 1)
        if entry.pending.endpoint == CLAIM_ENDPOINT_ITEM_REWARD:
            _ensure_ledger_day(entry, now_ms_fn)
            payload = _campaign_detail(client, entry.pending.group)
            _ensure_ledger_day(entry, now_ms_fn)
            task = _pending_task(payload, entry.pending)
            if task["checked"] is True:
                result = _completed_result(task, False, entry.pending.points)
                _clear_pending(store, entry)
                return result
            # 旧版只提交过任务领奖，不能证明每日签到已生效；官方详情仍未勾选时
            # 清除旧 pending，再走 landing/checkin。
            _clear_pending(store, entry)
        else:
            store.save(entry)
            return _reconcile_pending(
                client,
                store,
                entry,
                False,
                now_ms_fn,
                monotonic_fn,
                sleep_fn,
            )

    group = campaign_group or _activity_group(client.post("/alice/user/launch", {}))
    if not group:
        return {
            "status": "inactive",
            "message": "当前没有豆包工作签到活动",
            "points": None,
            "streak": None,
            "completed": False,
            "query_only": False,
            "retry_at": None,
            "checked_in_today": None,
        }
    detail = _campaign_detail(client, group)
    daily_tasks = [row for row in collect_tasks(detail, group) if row["daily"] and row["group"] == group]
    if len(daily_tasks) > 1:
        raise DoubaoError(
            "豆包工作返回了多个每日签到任务，无法确定领取对象，未提交领取",
            502,
        )
    if not daily_tasks:
        return {
            "status": "inactive",
            "message": "当前活动未提供每日签到任务",
            "points": None,
            "streak": None,
            "completed": False,
            "query_only": False,
            "retry_at": None,
            "checked_in_today": None,
        }
    task = daily_tasks[0]
    _ensure_ledger_day(entry, now_ms_fn)
    if task["checked"] is True:
        return {
            "status": "already",
            "message": "今日已领取豆包工作签到奖励",
            "points": task["points"],
            "streak": task["streak"],
            "completed": True,
            "query_only": False,
            "retry_at": None,
            "checked_in_today": True,
        }
    claim_body = {"scene": task["group"]}
    if campaign_group is None and agw_param_enabled():
        claim_body["AgwCommonParam"] = json.dumps(
            build_agw_common_param(client.account), ensure_ascii=False, separators=(",", ":")
        )
    entry.pending = PendingAttempt(
        group=task["group"],
        item=task["key"],
        submitted_at=now_ms_fn(),
        rounds=1,
        points=task["points"],
        endpoint=CLAIM_ENDPOINT_LANDING_CHECKIN,
    )
    store.save(entry)
    _ensure_ledger_day(entry, now_ms_fn)

    try:
        response = client.post(CLAIM_PATH, claim_body)
    except DoubaoError as error:
        if exact_integer(error.code) == OFFICIAL_SYSTEM_ERROR_CODE:
            if entry.pending is not None:
                entry.pending.upstream_failure = OFFICIAL_SYSTEM_ERROR_CODE
                store.save(entry)
            return _reconcile_pending(
                client,
                store,
                entry,
                False,
                now_ms_fn,
                monotonic_fn,
                sleep_fn,
                dict(error.diagnostic),
            )
        if not _is_confirming_error(error):
            if _is_rejected_error(error):
                _clear_pending(store, entry)
            raise
        response = None
    try:
        if response is not None:
            _validate_receipt(response)
    except DoubaoError as error:
        if exact_integer(error.code) == OFFICIAL_SYSTEM_ERROR_CODE:
            if entry.pending is not None:
                entry.pending.upstream_failure = OFFICIAL_SYSTEM_ERROR_CODE
                store.save(entry)
            return _reconcile_pending(
                client,
                store,
                entry,
                False,
                now_ms_fn,
                monotonic_fn,
                sleep_fn,
                dict(client.last_diagnostic),
            )
        if _is_rejected_error(error):
            _clear_pending(store, entry)
        raise
    if response is not None:
        reward = response.get("data")
        received_points = number(reward.get("reward_amount")) if isinstance(reward, dict) else None
        if received_points is not None and entry.pending is not None:
            entry.pending.points = received_points
            store.save(entry)
    return _reconcile_pending(
        client,
        store,
        entry,
        True,
        now_ms_fn,
        monotonic_fn,
        sleep_fn,
    )


def query_daily(client: DoubaoClient) -> Dict[str, Any]:
    launch = client.post("/alice/user/launch", {})
    launch_shape = _launch_shape(launch)
    group = _activity_group(launch)
    if not group:
        configured_group = _configured_campaign_group()
        base = {
            "status": "inactive",
            "message": "当前没有豆包工作签到活动",
            "checked_in_today": None,
            "launch_shape": launch_shape,
            "launch_group_missing": True,
        }
        if not configured_group:
            return base
        try:
            detail = _campaign_detail(client, configured_group)
        except Exception as error:
            base.update(
                {
                    "message": (
                        "launch 缺少活动组，显式活动组详情探测失败；"
                        "可能是当前出口 IP 未获得活动下发"
                    ),
                    "detail_probe": {
                        "group": configured_group,
                        "ok": False,
                        "http_status": getattr(error, "status", None),
                        "business_code": getattr(error, "code", None),
                        "message": str(error) if isinstance(error, DoubaoError) else "详情探测失败",
                    },
                }
            )
            return base
        task, error = _daily_task(detail, configured_group)
        if error:
            base.update(
                {
                    "message": error,
                    "detail_probe": {
                        "group": configured_group,
                        "ok": True,
                        "daily_task": "missing",
                    },
                }
            )
            return base
        checked = task["checked"] is True
        return {
            "status": "done" if checked else "available",
            "message": (
                "今日已领取（launch 缺组，已通过详情确认）"
                if checked
                else "今日尚未确认领取（launch 缺组，已通过详情确认）"
            ),
            "points": task["points"],
            "streak": task["streak"],
            "title": task["title"],
            "completed": checked,
            "query_only": True,
            "retry_at": None,
            "checked_in_today": checked,
            "launch_shape": launch_shape,
            "launch_group_missing": True,
            "detail_probe": {
                "group": configured_group,
                "ok": True,
                "daily_task": "found",
            },
        }
    detail = _campaign_detail(client, group)
    task, error = _daily_task(detail, group)
    if error:
        return {
            "status": "inactive",
            "message": error,
            "checked_in_today": None,
        }
    checked = task["checked"] is True
    return {
        "status": "done" if checked else "available",
        "message": "今日已领取" if checked else "今日尚未确认领取",
        "points": task["points"],
        "streak": task["streak"],
        "title": task["title"],
        "completed": checked,
        "query_only": True,
        "retry_at": None,
        "checked_in_today": checked,
        "launch_shape": launch_shape,
        "launch_group_missing": False,
    }


def safe_identity(identity: str, account: Account) -> str:
    # A short credential can coincide with part of a nickname.
    secrets = [
        secret for secret in account_secret_values(account)
        if len(secret) >= 6 or secret == identity
    ]
    return redact_sensitive_text(identity, secrets, max_length=None)


class Timeline:
    def __init__(self) -> None:
        self.number = 0

    def report(self, title: str, icon: str, started: float, detail: str = "") -> None:
        self.number += 1
        suffix = f" · {detail}" if detail else ""
        log(f"{icon} [{self.number:02d}] {title}{suffix} · 耗时 {time.monotonic() - started:.2f} 秒")

    @contextmanager
    def stage(self, title: str):
        started = time.monotonic()
        details: List[str] = []
        try:
            yield details
        except Exception:
            self.report(title, ICONS["failed"], started, " · ".join(details))
            raise
        else:
            self.report(title, ICONS["success"], started, " · ".join(details))


def notify_selected(disabled: bool, legacy_daily: bool = False) -> bool:
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if disabled or switch in FALSY:
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in TRUTHY
    script = Path(__file__).resolve()
    exact = {CATALOG_ID, script.name, "doubaowork_daily.py", "scripts/doubaowork_daily.py"}
    if legacy_daily:
        exact.update({"4ac225148a2befcd", "doubao_daily.py", "scripts/doubao_daily.py"})
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        if script.is_relative_to(root):
            relative = script.relative_to(root).as_posix()
            exact.update({relative, f"scripts/{relative}"})
    filenames = {Path(item).name for item in exact}
    return any(
        item in exact or any(fnmatchcase(filename, item) for filename in filenames)
        for item in re.split(r"[,;\s]+", selection.strip()) if item
    )


_PYTHON_NOTIFY = """
import asyncio
import builtins
import importlib
import importlib.util
import inspect
import os
import sys

mode, script_dir, title, body, *files = sys.argv[1:]
sys.path.insert(0, script_dir)
if mode == "system":
    api = getattr(builtins, "QLAPI", None)
    if api is None and importlib.util.find_spec("QLAPI") is not None:
        api = importlib.import_module("QLAPI")
    send = getattr(api, "systemNotify", None)
else:
    spec = importlib.util.find_spec("notify")
    if spec is None:
        for path in files:
            spec = importlib.util.spec_from_file_location("notify", path)
            if spec is not None:
                break
    if spec is None or spec.loader is None:
        sys.exit(3)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(spec.origin))
    sys.modules["notify"] = module
    spec.loader.exec_module(module)
    send = getattr(module, "send", None)
if not callable(send):
    sys.exit(3)
if mode == "system":
    try:
        signature = inspect.signature(send)
    except (TypeError, ValueError):
        signature = None
    if signature is not None:
        try:
            signature.bind(title, body)
        except TypeError:
            result = send({"title": title, "content": body})
        else:
            result = send(title, body)
    else:
        result = send({"title": title, "content": body})
else:
    result = send(title, body)
if inspect.isawaitable(result):
    async def complete():
        return await result
    result = asyncio.run(complete())
sys.exit(1 if result is False else 0)
"""

_JAVASCRIPT_NOTIFY = """
(async () => {
    const [mode, title, body, path] = process.argv.slice(1);
    const api = globalThis.QLAPI;
    let send;
    if (mode === 'system') {
        send = typeof api?.systemNotify === 'function' ? api.systemNotify.bind(api) : null;
    } else {
        const helper = require(path);
        send = typeof helper === 'function' ? helper : helper?.sendNotify;
    }
    if (typeof send !== 'function') process.exit(3);
    const result = mode === 'system' && send.length < 2
        ? await send({title, content: body})
        : await send(title, body);
    if (result === false) process.exit(1);
})().catch(() => process.exit(1));
"""


def notify_summary(body: str, dry_run: bool, disabled: bool, legacy_daily: bool = False) -> str:
    if not notify_selected(disabled, legacy_daily):
        return "未启用"
    if dry_run:
        return "断网预演，跳过发送"
    roots = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    extra = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if extra:
        roots.insert(0, Path(extra).absolute())
    env = {name: value for name, value in os.environ.items()
           if not name.startswith(("DOUBAOWORK_", "DOUBAO_")) and name not in {"COOKIE", "CHECKIN_URL"}}
    title = "豆包天天领额度签到" if legacy_daily else TASK_NAME

    def commands():
        python = [sys.executable, "-B", "-c", _PYTHON_NOTIFY]
        yield [*python, "system", SCRIPT_DIR, title, body]
        node = shutil.which("node")
        if node:
            javascript = [node, "-e", _JAVASCRIPT_NOTIFY]
            yield [*javascript, "system", title, body]
        helpers = [str(root / "notify.py") for root in roots if (root / "notify.py").is_file()]
        yield [*python, "helper", SCRIPT_DIR, title, body, *helpers]
        if node:
            for root in roots:
                helper = root / "sendNotify.js"
                if helper.is_file():
                    yield [*javascript, "helper", title, body, str(helper)]

    try:
        for command in commands():
            code = subprocess.run(
                command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                env=env, timeout=20, check=False,
            ).returncode
            if code != 3:
                return "已调用青龙通知" if code == 0 else "青龙通知失败"
    except (OSError, ValueError, subprocess.SubprocessError):
        return "青龙通知失败"
    return "未找到青龙通知组件"


def validate_account(account: Account) -> None:
    for value in (account.cookie, account.user_agent):
        if any(ord(char) < 32 or ord(char) == 127 or ord(char) > 255 for char in value):
            raise DoubaoError("Cookie 或浏览器标识含 HTTP 请求头不支持的字符")
    if account.proxy:
        try:
            proxy = urlsplit(account.proxy if "://" in account.proxy else "http://" + account.proxy)
            if not proxy.hostname or proxy.port == 0 or proxy.scheme not in (
                "http", "https", "socks4", "socks4a", "socks5", "socks5h",
            ):
                raise ValueError
        except ValueError:
            raise DoubaoError("代理格式无效，请检查协议、主机和端口") from None


def run_account(
    entry: Union[Account, DoubaoError], action: str, dry_run: bool,
    custom: Optional[DailyCustomRequest] = None,
) -> Tuple[str, bool, str]:
    timeline = Timeline()
    client: Optional[DoubaoClient] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[DoubaoError] = None
    account = entry if isinstance(entry, Account) else None
    secrets = account_secret_values(account)
    details = []

    outcome = "failed"
    configured = False
    try:
        with timeline.stage("检查账号配置"):
            if isinstance(entry, DoubaoError):
                raise entry
            validate_account(entry)
            campaign_endpoint = custom is not None and custom.uses_campaign_endpoint()
            if campaign_endpoint:
                parse_cookie(entry.cookie)
        configured = True
        if dry_run:
            planned = {
                "query": "活动查询", "claim": "签到与回查", "campaign": "天天领额度签到", "custom": "自定义签到",
            }[action]
            timeline.report("执行计划", ICONS["skipped"], time.monotonic(), f"配置校验通过，预演{planned}")
            outcome = "skipped"
            details.append(f"配置校验通过，预演{planned}")
        else:
            if custom is not None and not campaign_endpoint:
                result = daily_custom_sign(entry, custom, timeline)
            elif action in ("campaign", "custom"):
                client = DailyCampaignClient(entry, timeline=timeline, custom=custom)
                result = claim_daily(client, campaign_group=V3_GROUP)
            else:
                client = DoubaoClient(entry, timeline=timeline)
                result = query_daily(client) if action == "query" else claim_daily(client)
            status = result["status"]
            checked = result.get("checked_in_today")
            if action == "query" and isinstance(checked, bool) and status in ("done", "available"):
                outcome = "already" if checked else "success"
            elif action in ("campaign", "claim", "custom") and checked is True:
                if status in ("claimed", "success"):
                    outcome = "success"
                elif status in ("done", "already"):
                    outcome = "already"
            verified_at = time.monotonic()
            details.append(redact_sensitive_text(result["message"], secrets))
            if checked is True or (action == "query" and checked is False):
                details.append(f"今日签到 {'已完成' if checked else '未完成'}")
            for key, label, unit in (("points", "奖励额度", ""), ("streak", "连续签到", " 天")):
                value = result.get(key)
                if value is not None and str(value) not in secrets:
                    details.append(f"{label} {value}{unit}")
            if result.get("retry_at") is not None:
                retry = datetime.fromtimestamp(result["retry_at"] / 1000, BEIJING_TZ)
                details.append(f"建议从北京时间 {retry:%H:%M:%S} 起回查")
            if isinstance(client, DailyCampaignClient):
                for name, value in client.reported.items():
                    if str(value) not in secrets:
                        details.append(f"{name} {value}")
            timeline.report("核对签到状态与奖励", ICONS[outcome], verified_at, status)
    except DoubaoError as failure:
        error = failure
    except (OSError, ValueError, TypeError):
        error = DoubaoError("本地配置、签到台账或服务数据异常")
    except Exception:
        error = DoubaoError("运行发生意外错误")
    finally:
        if client is not None:
            try:
                client.session.close()
            except Exception:
                log("   ⚠️ 关闭请求会话失败")

    if error is not None:
        outcome = "failed"
        details.insert(0, redact_sensitive_text(error, secrets))
    if not dry_run and configured and account is not None and client is not None:
        pending = ledger_pending_state(account_ledger_key(account), STATE_FILE)
        log_diagnostic(account, action, client, pending, result, error)
    return outcome, configured, " · ".join(details)


class TaskParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise DoubaoError("命令行参数无效，请用 --help 查看用法")


def main() -> int:
    started = time.monotonic()
    start_time = datetime.now().astimezone()
    dry_run = os.getenv("DOUBAOWORK_DRY_RUN", "").strip().lower() in TRUTHY
    if "--legacy-daily" in sys.argv[1:]:
        dry_run = dry_run or daily_setting("DOUBAO_DRY_RUN").lower() in TRUTHY
    parser = TaskParser(description=TASK_NAME, allow_abbrev=False)
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--query", dest="action", action="store_const", const="query", help="只查询活动")
    modes.add_argument("--claim", dest="action", action="store_const", const="claim", help="提交每日签到并回查")
    modes.add_argument("--legacy-daily", dest="action", action="store_const", const="daily", help="运行旧豆包天天领额度定时任务")
    parser.add_argument("--only", type=int, help="只运行指定序号的账号，序号从一开始")
    parser.add_argument("--no-notify", action="store_true", help="关闭本次通知")

    action = "query"
    disabled = os.getenv("DOUBAOWORK_NO_NOTIFY", "").strip() == "1"
    selected: List[Tuple[int, Union[Account, DoubaoError]]] = []
    duplicates: List[int] = []
    config_error = None
    legacy_daily = False
    custom = None
    try:
        args = parser.parse_args()
        disabled = disabled or args.no_notify
        action = args.action or os.getenv("DOUBAOWORK_MODE", "").strip().lower() or "query"
        legacy_daily = args.action == "daily"
        if legacy_daily:
            action = daily_setting("DOUBAO_CHECKIN_MODE", "custom").lower()
            if action == "custom":
                custom = DailyCustomRequest.load()
            elif action == "campaign":
                version = daily_setting("DOUBAO_PC_VERSION")
                if version and not re.fullmatch(r"[0-9]{1,4}\.[0-9]{1,2}\.[0-9]{1,2}", version):
                    raise DoubaoError("DOUBAO_PC_VERSION 须为三段数字")
                daily_timeout()
                daily_headers(campaign=True)
            else:
                raise DoubaoError("DOUBAO_CHECKIN_MODE 仅接受 custom 或 campaign")
        elif action not in ("query", "claim"):
            action = "query"
            raise DoubaoError("DOUBAOWORK_MODE 仅接受 query 或 claim")
        if not legacy_daily:
            doubao_origin(BASE_URL)
            if action == "claim" and agw_param_enabled():
                agw_aid()
        selected = list(enumerate(load_accounts(legacy_daily, custom is not None), 1))
        if not selected:
            raise DoubaoError("请设置 DOUBAOWORK_COOKIES，格式为每行一个 Cookie，可加备注和竖线")
        if args.only is not None:
            if args.only < 1 or args.only > len(selected):
                selected = []
                raise DoubaoError("--only 超出已配置账号范围")
            selected = [selected[args.only - 1]]
        selected, duplicates = deduplicate_accounts(selected)
    except DoubaoError as error:
        config_error = str(error)

    title = "豆包天天领额度签到" if legacy_daily else TASK_NAME
    account_total = len(selected)
    print(f"==== {title} 开始 ====")
    print(f"开始时间：{start_time:%Y-%m-%d %H:%M:%S}")
    print(f"运行模式：{'断网预演' if dry_run else '正式执行'}")
    print(f"账号数量：{account_total}")
    timeline = Timeline()
    try:
        with timeline.stage("核对运行配置") as details:
            if config_error is not None:
                details.append(config_error)
                raise DoubaoError(config_error)
    except DoubaoError:
        pass

    counts = dict.fromkeys(OUTCOME_LABELS, 0)
    configuration_failures = 0
    account_details = []
    if duplicates:
        log(f"⏭️ 合并重复账号配置 {len(duplicates)} 条")
    for ordinal, (index, entry) in enumerate(selected, 1):
        print(f"==== 账号 {ordinal}/{account_total} 开始 ====")
        account_start = time.monotonic()
        outcome, configured, reason = run_account(entry, action, dry_run, custom)
        counts[outcome] += 1
        detail = f"{ICONS[outcome]} 账号 {ordinal} · {OUTCOME_LABELS[outcome]}"
        if reason:
            detail += f" · {reason}"
        account_details.append(detail)
        config_index = f" · 配置序号 {index}" if index != ordinal else ""
        log(f"{detail}{config_index} · 耗时 {time.monotonic() - account_start:.2f} 秒")
        log("账号任务统计 · 总数：1" + "".join(
            f" · {label} {int(key == outcome)}" for key, label in OUTCOME_LABELS.items()
        ))
        print(f"==== 账号 {ordinal}/{account_total} 完成 ====")
        if ordinal % 10 == 0 or ordinal == account_total:
            log(f"📊 账号进度：{ordinal}/{account_total} ({ordinal * 100 / account_total:.1f}%)")
        if not configured:
            configuration_failures += 1

    verified = counts["success"] + counts["already"]
    if config_error is not None or (account_total and configuration_failures == account_total):
        status, status_text = "configuration-error", "配置错误"
    elif counts["failed"]:
        status, status_text = ("partial-failure", "部分账号失败") if verified or counts["skipped"] else ("failure", "失败")
    elif dry_run:
        status, status_text = "dry-run", "断网预演"
    else:
        status, status_text = "success", "成功"
    exit_code = 0 if status in ("dry-run", "success") else 1

    active_task = NOTIFICATION_TASKS[2 if legacy_daily else int(action == "claim")]
    task_details = {
        name: {
            "success": counts["success"] if name == active_task else 0,
            "already_complete": counts["already"] if name == active_task else 0,
            "skipped": counts["skipped"] if name == active_task else 0,
            "failed": counts["failed"] if name == active_task else 0,
        }
        for name in NOTIFICATION_TASKS
    }
    footer, _ = random_text(dry_run=dry_run)
    account_counts = [f"{ICONS[key]} {label}：{counts[key]}" for key, label in OUTCOME_LABELS.items()]
    notice = [f"账号统计 · 总数：{account_total}", *account_counts, f"最终状态：{status_text}"]
    if config_error:
        notice.append(config_error)
    for name, detail in task_details.items():
        notice.append(
            f"{name} · 成功 {detail['success']}，已完成 {detail['already_complete']}，"
            f"跳过 {detail['skipped']}，失败 {detail['failed']}"
        )
    notice.extend(account_details)
    notice.append(footer)
    try:
        notification = notify_summary("\n".join(notice), dry_run, disabled, legacy_daily)
    except Exception:
        notification = "青龙通知失败"

    finish = datetime.now().astimezone()
    elapsed = round(time.monotonic() - started, 3)
    print("📊 === 汇总统计 ===")
    print(f"任务统计 · 总数：{account_total}")
    for line in account_counts:
        print(line)
    print(f"账号统计 · 总数：{account_total}")
    for line in account_counts:
        print(line)
    print(f"通知状态：{notification}")
    print(f"总耗时：{elapsed:.2f} 秒")
    print(f"完成时间：{finish:%Y-%m-%d %H:%M:%S}")
    print(f"最终状态：{status_text}")
    summary = {
        "status": status, "action": action, "dry_run": dry_run, "exit_code": exit_code,
        "accounts": {"total": account_total, "succeeded": verified, **counts},
        "tasks": {"total": account_total, **counts}, "task_details": task_details,
        "notification": notification, "started_at": start_time.isoformat(timespec="seconds"),
        "finished_at": finish.isoformat(timespec="seconds"), "duration_seconds": elapsed,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
