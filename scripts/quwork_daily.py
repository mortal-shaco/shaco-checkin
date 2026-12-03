#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: QuWork 每日奖励
# cron: 13 11 * * *
# SPDX-License-Identifier: MIT
# 上游及原作者：L0NE-6/QuWork-Daily (quwork_daily.py)
# https://github.com/L0NE-6/QuWork-Daily/tree/507a249294dd694291fa3d300e782ff3aa36cc89
"""在青龙查询并领取 QuWork 每日奖励，支持断网预演。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import base64
import fcntl
import fnmatch
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import unquote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


TITLE = "QuWork 每日奖励"
CATALOG_ID = "10eace6dbc68fc46"
BASE = "https://llm.rrzu.com"
STATUS_PATH = "/api/user/daily-reward/status"
CLAIM_PATH = "/api/user/daily-reward/claim"
REFRESH_PATH = "/api/user/refresh"
CLIENT_VERSION = "1.6.0"
MAX_RESPONSE_BYTES = 262144
SWITCH_ON = {"1", "true", "yes", "on"}
SWITCH_OFF = {"0", "false", "no", "off"}
COUNTERS = ("success", "alreadyComplete", "skipped", "failure")
SCRIPT_PATH = Path(__file__).resolve()
NOTIFY_ROOTS = (Path("/ql/data/scripts"), Path("/ql/scripts"))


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


class TaskError(RuntimeError):
    """可安全输出的固定任务错误。"""


def now_ms():
    return time.time_ns() // 1_000_000


def enabled(name):
    return os.getenv(name, "").strip().lower() in SWITCH_ON


def api_true(value):
    return value is True or type(value) in (int, float) and value == 1 or (
        isinstance(value, str) and value.strip().lower() in {"1", "true", "yes", "ok", "success"}
    )


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        result = float(value)
    except (ValueError, OverflowError):
        return None
    return result if math.isfinite(result) and result >= 0 else None


def timestamp_ms(value):
    result = number(value)
    if not result:
        return None
    converted = result if result >= 100_000_000_000 else result * 1000
    return int(converted) if converted >= 1 else None


def jwt_claims(token):
    try:
        part = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        return claims if isinstance(claims, dict) else {}
    except (IndexError, ValueError, RecursionError):
        return {}


def nested_objects(value, depth=0):
    if depth > 6 or not isinstance(value, dict):
        return
    yield value
    for key in ("secret", "session", "data", "auth", "user"):
        yield from nested_objects(value.get(key), depth + 1)


def first_value(rows, keys):
    for row in rows:
        for key in keys:
            value = row.get(key)
            if type(value) in (str, int) and str(value).strip():
                return str(value).strip()
    return ""


def parse_token(value):
    if not isinstance(value, str):
        return ""
    value = value.strip()
    if value.lower().startswith("bearer "):
        value = value[7:].strip()
    if not value or any(not 33 <= ord(char) <= 126 for char in value):
        return ""
    return value


def credential_rows(raw):
    if raw.startswith(("[", "{")):
        # 优先接受旧版数组、会话对象及 accounts 导出对象。
        try:
            value = json.loads(raw)
        except (ValueError, RecursionError):
            if "\n" not in raw:
                return [None]
        else:
            if isinstance(value, dict):
                value = value.get("accounts", [value])
            return value if isinstance(value, list) else [None]
    rows = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("{"):
            try:
                row = json.loads(line)
            except (ValueError, RecursionError):
                row = None
        elif line.startswith("["):
            row = None
        else:
            row = line
        rows.append(row)
    return rows


def parse_accounts():
    raw = os.getenv("QUWORK_ACCOUNTS", "").strip()
    rows = credential_rows(raw) if raw else os.getenv("QUWORK_ACCESS_TOKEN", "").splitlines()
    accounts = []
    keys = set()
    tokens = set()
    for row in rows:
        if isinstance(row, str) and not row.strip():
            continue
        obj = row if isinstance(row, dict) else {}
        raw_token = row if isinstance(row, str) else next(
            (obj[key] for obj in nested_objects(obj)
             for key in ("accessToken", "access_token", "token")
             if isinstance(obj.get(key), str) and obj[key].strip()), ""
        )
        token = parse_token(raw_token)
        if not token:
            accounts.append(None)
            continue
        claims = jwt_claims(token)
        uid = first_value([obj], ("uid",)) or first_value([claims], ("sub", "uid", "user_id"))
        uid = uid or first_value(
            [claims[key] for key in ("data", "user") if isinstance(claims.get(key), dict)],
            ("id", "uid"),
        )
        if uid:
            key = "quwork:" + uid
        else:
            label = first_value(
                nested_objects(obj), ("name", "nickname", "displayName", "username", "phone", "uid")
            )
            # 保留旧配置的状态键。裸凭据的键与账号顺序无关。
            label = label or ("账号%d" % (len(accounts) + 1) if obj else "账号1")
            digest = hashlib.sha256((label + "\0" + token).encode(errors="surrogatepass")).hexdigest()[:24]
            key = "quwork:key:" + digest
        if key in keys or token in tokens:
            continue
        keys.add(key)
        tokens.add(token)
        proxy = obj.get("proxy") or os.getenv("QUWORK_PROXY", "")
        accounts.append((token, key, proxy))
    return accounts


def state_path():
    directory = os.getenv("QUWORK_STATE_DIR", "").strip()
    return (Path(directory).expanduser() if directory else SCRIPT_PATH.parent) / ".quwork_state.json"


@contextmanager
def state_lock(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(
        path.with_suffix(".lock"), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600
    )
    with os.fdopen(fd, "rb"):
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise TaskError("另一进程正在使用同一状态目录，本账号未发起请求") from None
        yield


def load_state(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return {"version": 1, "accounts": {}, "claims": {}}
    with os.fdopen(fd, encoding="utf-8") as handle:
        if os.fstat(fd).st_mode & 0o077:
            raise TaskError("本地状态文件权限过宽，请设为仅当前用户可读写")
        try:
            state = json.load(handle)
        except (ValueError, RecursionError):
            raise TaskError("本地状态文件损坏，已停止请求以避免重复领取") from None
    if (
        not isinstance(state, dict)
        or state.get("version") != 1
        or not isinstance(state.get("accounts"), dict)
        or not isinstance(state.get("claims"), dict)
    ):
        raise TaskError("本地状态格式不兼容，已停止请求以避免重复领取")
    return state


def save_state(path, state):
    fd, temporary = tempfile.mkstemp(prefix=".quwork_state.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


class AccountLog:
    def __init__(self, index):
        self.label = f"账号{index}"
        self.start = time.monotonic()
        self.counts = Counter()
        self.stage = 0

    @contextmanager
    def step(self, title, success="success"):
        self.stage += 1
        label = f"{self.label} 阶段 {self.stage:02d} {title}"
        log(label)
        start = time.monotonic()
        try:
            yield
        except Exception:
            self.counts["failure"] += 1
            log(f"❌ {label} · 失败 · {time.monotonic() - start:.2f} 秒")
            raise
        else:
            self.counts[success] += 1
            icon, detail = {
                "success": ("✅", "完成"),
                "alreadyComplete": ("☑️", "已领取"),
                "skipped": ("⏭️", "跳过"),
                "failure": ("❌", "失败"),
            }[success]
            log(f"{icon} {label} · {detail} · {time.monotonic() - start:.2f} 秒")

    def finish(self):
        log(f"{self.label} · {format_counts(self.counts)} · {time.monotonic() - self.start:.2f} 秒")


def format_counts(counts):
    return (
        f"总任务 {sum(counts.values())}，成功 {counts['success']}，"
        f"已完成 {counts['alreadyComplete']}，跳过 {counts['skipped']}，失败 {counts['failure']}"
    )


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_json(response):
    raw = response.read(MAX_RESPONSE_BYTES + 1)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise TaskError("接口响应超过大小限制")
    try:
        payload = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    return payload if isinstance(payload, dict) else None


def data_if_success(code, payload, title):
    if not 200 <= code < 300:
        raise TaskError(f"{title}失败，HTTP {code}")
    if payload is None or not api_true(payload.get("success")):
        raise TaskError(f"{title}未通过业务成功检查")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise TaskError(f"{title}的响应数据格式异常")
    return data


class QuWorkClient:
    def __init__(self, account, path, state, trace):
        self.original_token, self.key, proxy = account
        self.path = path
        self.state = state
        self.trace = trace
        self.token = self.original_token
        self.identity_shown = False
        self.secrets = {self.original_token}
        if isinstance(proxy, str) and proxy:
            self.secrets.add(proxy)
            parsed_proxy = urlsplit(proxy)
            if parsed_proxy.password:
                self.secrets.add(unquote(parsed_proxy.password))
        cached = state["accounts"].get(self.key)
        if isinstance(cached, dict):
            cached_token = parse_token(cached.get("accessToken"))
            if cached_token:
                self.secrets.add(cached_token)
                self.token = cached_token
        if proxy and not isinstance(proxy, str):
            raise TaskError("账号代理配置格式异常")
        proxy_handler = ProxyHandler({"https": proxy.strip()}) if proxy else ProxyHandler()
        self.http = build_opener(proxy_handler, NoRedirect())

    def request(self, method, path):
        headers = {
            "Accept": "application/json",
            "Authorization": "Bearer " + self.token,
            "Cache-Control": "no-cache",
            "Content-Type": "application/json",
            "User-Agent": "QuWork/" + CLIENT_VERSION,
            "X-QurWork-Env": "prod",
            "X-QurWork-Version": CLIENT_VERSION,
        }
        try:
            request = Request(BASE + path, headers=headers, method=method)
            try:
                response = self.http.open(request, timeout=25)
            except HTTPError as error:
                response = error
            with response:
                code = response.getcode()
                if code == 401:
                    return code, None
                return code, read_json(response)
        except TaskError:
            raise
        except Exception:
            raise TaskError("网络请求失败或超时") from None

    def refresh(self):
        with self.trace.step("登录凭据续期"):
            code, payload = self.request("GET", REFRESH_PATH)
            data = data_if_success(code, payload, "登录续期")
            token = parse_token(data.get("token"))
            expiry = timestamp_ms(data.get("expire")) or timestamp_ms(jwt_claims(token).get("exp"))
            if not token or (expiry is not None and expiry <= now_ms()):
                raise TaskError("登录续期未返回有效凭据")
            self.state["accounts"][self.key] = {
                "accessToken": token, "expiresAt": expiry, "updatedAt": now_ms(),
            }
            save_state(self.path, self.state)
            self.token = token
            self.secrets.add(token)
            self.show_identity(data)

    def show_identity(self, data):
        if self.identity_shown:
            return
        rows = [data.get("user"), data]
        uid_keys = ("publicUid", "public_uid", "uid")
        identity_keys = ("nickname", "username", "displayName", "display_name", "name", *uid_keys)
        for row in rows:
            if not isinstance(row, dict):
                continue
            for field in (
                "phone", "mobile", "phoneNumber", "phone_number", "deviceId", "device_id", "device",
                "accessToken", "access_token", "token", "refreshToken", "refresh_token",
                "session", "cookie", "Cookie", "llmToken", "apiKey", "signature",
            ):
                value = row.get(field)
                if type(value) in (str, int) and str(value).strip():
                    self.secrets.add(str(value).strip())
        for field in identity_keys:
            for row in rows:
                value = row.get(field) if isinstance(row, dict) else None
                if type(value) not in (str, int):
                    continue
                identity = str(value)
                resembles_phone = (
                    field not in uid_keys
                    and re.fullmatch(r"\+?[\d ()-]+", identity)
                    and 10 <= sum(map(str.isdigit, identity)) <= 15
                )
                if (
                    not identity.strip() or len(identity) > 200 or not identity.isprintable()
                    or any(secret in identity for secret in self.secrets)
                    or resembles_phone
                    or re.search(r"(?i)bearer\s|cookie\s*=|token\s*=|session\s*=|eyJ[\w-]+\.", identity)
                ):
                    continue
                log(f"{self.trace.label} · 官方身份 {identity}")
                self.identity_shown = True
                return

    def status(self, title):
        with self.trace.step(title):
            code, payload = self.request("GET", STATUS_PATH)
            if code == 401 or (
                payload and not api_true(payload.get("success"))
                and (payload.get("message") in ("未登录", "用户未登录")
                     or (isinstance(payload.get("error"), dict)
                         and payload["error"].get("message") in ("未登录", "用户未登录"))
                     or payload.get("msg") in ("未登录", "用户未登录"))
            ):
                self.refresh()
                code, payload = self.request("GET", STATUS_PATH)
            data = data_if_success(code, payload, title)
            claimed = data.get("claimed")
            available = data.get("can_claim")
            points = number(data.get("points"))
            streak = number(data.get("consecutive_days"))
            reset = timestamp_ms(data.get("next_refresh_at"))
            if (
                not isinstance(claimed, bool) or not isinstance(available, bool)
                or points is None or streak is None or not streak.is_integer() or reset is None
            ):
                raise TaskError("每日奖励状态格式异常")
            self.show_identity(data)
            log(
                f"{self.trace.label} · 已领取 {'是' if claimed else '否'}，"
                f"可领取 {'是' if available else '否'}，积分 {points:g}，连续 {int(streak)} 天"
            )
            return claimed, available, reset, points

    def mark_claim(self, reset, outcome):
        self.state["claims"][self.key] = {"resetAt": reset, "state": outcome, "at": now_ms()}
        save_state(self.path, self.state)

    def checkin(self, query_only):
        claimed, available, reset, points = self.status("查询每日奖励状态")
        if query_only:
            return "query"
        saved = self.state["claims"].get(self.key)
        if claimed:
            with self.trace.step("确认今日奖励", "alreadyComplete"):
                if not isinstance(saved, dict) or saved.get("state") != "claimed" or saved.get("resetAt") != reset:
                    self.mark_claim(reset, "claimed")
            return "done"

        if saved is not None and (
            not isinstance(saved, dict)
            or type(saved.get("resetAt")) is not int
            or saved.get("state") not in {"confirming", "claimed", "rejected"}
        ):
            raise TaskError("领取记录格式异常，已停止以避免重复提交")
        if saved and saved["resetAt"] == reset and saved["state"] in {"confirming", "claimed"}:
            log(f"⚠️ {self.trace.label} · 同一周期已有提交记录，当前回查尚未确认")
            return "pending"
        if not available or reset <= now_ms():
            with self.trace.step("当前没有可领取的奖励", "skipped"):
                pass
            return "inactive"

        with self.trace.step("写入防重记录"):
            self.mark_claim(reset, "confirming")
        code, payload = None, None
        try:
            with self.trace.step("提交每日奖励领取"):
                code, payload = self.request("POST", CLAIM_PATH)
                data = data_if_success(code, payload, "领取请求")
                if not api_true(data.get("granted")):
                    raise TaskError("领取接口未确认发放")
                log(f"{self.trace.label} · 领取接口确认发放，等待状态回查")
        except TaskError as error:
            log(f"⚠️ {self.trace.label} · {error}，以状态回查为准")
        try:
            confirmed, _, after_reset, after_points = self.status("回查每日奖励状态")
        except TaskError as error:
            log(f"⚠️ {self.trace.label} · {error}，已保留同周期防重记录")
            return "pending"
        if confirmed and after_reset == reset:
            with self.trace.step("保存领取确认"):
                self.mark_claim(reset, "claimed")
                data = payload.get("data") if payload else None
                credit = number(data.get("points")) if isinstance(data, dict) else None
                if credit is None:
                    credit = max(0, after_points - points)
                log(f"{self.trace.label} · 领取成功，新增积分 {credit:g}")
            return "claimed"
        if after_reset == reset and code in (400, 403, 422) and payload and payload.get("success") is False:
            # 明确拒绝且同周期回查未领取，允许人工修正配置后再次执行。
            with self.trace.step("保存明确拒绝结果"):
                self.mark_claim(reset, "rejected")
            return "failed"
        log(f"⚠️ {self.trace.label} · 尚无同周期领取确认，已保留防重记录")
        return "pending"


def wants_notification():
    mode = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode in SWITCH_OFF:
        return False
    if mode in SWITCH_ON:
        return True
    raw_selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if raw_selectors is None:
        return False  # 此脚本没有列入通知默认名单。
    names = {CATALOG_ID, SCRIPT_PATH.name}
    for root in NOTIFY_ROOTS:
        try:
            names.add(SCRIPT_PATH.relative_to(root).as_posix())
        except ValueError:
            continue
    selectors = re.split(r"[,;\s]+", raw_selectors)
    return any(fnmatch.fnmatchcase(name, selector) for name in names for selector in selectors)


# 将通知工具的输出与任务日志隔离，避免工具打印外部响应或额外的任务汇总。
PY_NOTIFY = """
import importlib.util
import sys
path, title, body = sys.argv[1:]
if path:
    from pathlib import Path
    sys.path.insert(0, str(Path(path).parent))
    spec = importlib.util.spec_from_file_location("notify", path)
else:
    spec = importlib.util.find_spec("notify")
if spec is None:
    sys.exit(4)
try:
    notify = importlib.util.module_from_spec(spec)
    sys.modules["notify"] = notify
    spec.loader.exec_module(notify)
except Exception:
    sys.exit(4)
if not callable(getattr(notify, "send", None)):
    sys.exit(4)
try:
    if notify.send(title, body) is False:
        sys.exit(5)
except Exception:
    sys.exit(5)
"""
JS_NOTIFY = """
const [file, title, body] = process.argv.slice(1);
Promise.resolve().then(async () => {
  const imported = require(file);
  const send = imported.sendNotify || imported.send || imported.default || imported;
  if (typeof send !== 'function' || await send(title, body) === false) process.exitCode = 1;
}).catch(() => { process.exitCode = 1; });
"""


def notify(body, dry_run):
    if not wants_notification():
        return "已关闭"
    if dry_run:
        log(f"⏭️ 断网预演通知摘要 · {body}")
        return "仅预览"
    configured_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    roots = ([Path(configured_dir).expanduser()] if configured_dir else []) + list(NOTIFY_ROOTS)
    python_cmd = [sys.executable, "-c", PY_NOTIFY]
    search_path = [str(SCRIPT_PATH.parent)]
    if os.getenv("PYTHONPATH"):
        search_path.append(os.environ["PYTHONPATH"])
    env = {key: value for key, value in os.environ.items() if not key.startswith("QUWORK_")}
    env["PYTHONPATH"] = os.pathsep.join(search_path)
    commands = [python_cmd + ["", TITLE, body]]
    commands.extend(
        python_cmd + [str(path.resolve()), TITLE, body]
        for root in roots if (path := root / "notify.py").is_file()
    )
    commands.extend(
        ["node", "-e", JS_NOTIFY, str(path.resolve()), TITLE, body]
        for root in roots if (path := root / "sendNotify.js").is_file()
    )
    for command in commands:
        try:
            result = subprocess.run(
                command, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL, timeout=15, check=False,
            )
        except FileNotFoundError:
            continue
        except (OSError, subprocess.SubprocessError):
            return "发送失败"
        if result.returncode == 0:
            return "已发送"
        if result.returncode != 4:
            return "发送失败"
    return "工具不可用"


def run_account(index, account, dry_run, query_only):
    trace = AccountLog(index)
    try:
        with trace.step("检查账号凭据"):
            if account is None:
                raise TaskError("缺少有效的 QuWork 访问凭据")
        if dry_run:
            plan = "查询奖励状态" if query_only else "查询状态、按条件领取并回查"
            with trace.step(f"预演 {plan}", "skipped"):
                log(f"{trace.label} · 预演通过，未发起请求或写入状态")
            outcome = "dry-run"
        else:
            path = state_path()
            with state_lock(path):
                with trace.step("读取本地状态"):
                    state = load_state(path)
                outcome = QuWorkClient(account, path, state, trace).checkin(query_only)
    except Exception as error:
        outcome = "failed"
        detail = str(error) if isinstance(error, TaskError) else "本地状态或运行环境异常"
        log(f"❌ {trace.label} · {detail}")
    if outcome in {"failed", "pending"} and not trace.counts["failure"]:
        with trace.step("核对账号结果", "failure"):
            pass
    log(f"{trace.label} · 结果 [{outcome}]")
    trace.finish()
    return outcome, trace.counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", action="store_true", help="只查询每日奖励状态")
    parser.epilog = (
        "设置 QUWORK_ACCOUNTS，每行一条访问凭据，兼容旧版账号 JSON。"
        "设置 QUWORK_DRY_RUN=1 可进行断网预演。"
    )
    args = parser.parse_args()
    started = datetime.now().astimezone()
    start = time.monotonic()
    dry_setting = os.getenv("QUWORK_DRY_RUN", "").strip().lower()
    invalid_dry_setting = dry_setting and dry_setting not in SWITCH_ON | SWITCH_OFF
    dry_run = bool(invalid_dry_setting or dry_setting in SWITCH_ON)
    query_only = args.query or enabled("QUWORK_QUERY_ONLY")
    accounts = parse_accounts()
    mode = "dry-run" if dry_run else ("query" if query_only else "checkin")
    mode_label = "断网预演" if dry_run else ("只查询" if query_only else "查询并领取")
    log(f"========== {TITLE} ==========")
    log(f"开始时间 {started.isoformat(timespec='seconds')} · 模式 {mode_label} · 账号数 {len(accounts)}")
    counts = Counter()
    outcomes = Counter()
    if invalid_dry_setting:
        log("❌ 阶段 01 检查运行配置 · QUWORK_DRY_RUN 开关无效 · 0.00 秒")
    elif not accounts:
        log("❌ 阶段 01 检查账号配置 · 未找到 QUWORK_ACCOUNTS 或 QUWORK_ACCESS_TOKEN · 0.00 秒")
    else:
        for index, account in enumerate(accounts, 1):
            outcome, steps = run_account(index, account, dry_run, query_only)
            outcomes[outcome] += 1
            counts.update(steps)

    failed = len(accounts) if invalid_dry_setting else outcomes["failed"] + outcomes["pending"]
    successful = len(accounts) - failed
    if invalid_dry_setting or not accounts or all(account is None for account in accounts):
        status = "configuration-error"
    elif failed:
        status = "partial-failure" if successful else "failure"
    else:
        status = "dry-run" if dry_run else "success"
    summary = (
        f"QuWork：claimed={outcomes['claimed']}, done={outcomes['done']}, "
        f"inactive={outcomes['inactive']}, pending={outcomes['pending']}, failed={outcomes['failed']}"
    )
    labels = {
        "configuration-error": "配置错误", "partial-failure": "部分账号失败",
        "failure": "执行失败", "dry-run": "预演通过", "success": "执行成功",
    }
    stats = (
        f"{labels[status]}，账号总数 {len(accounts)}，成功 {successful}，"
        f"失败 {failed}，待确认 {outcomes['pending']}"
    )
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        notification = notify((stats + "\n" + _ql_run_footer), dry_run)
    except Exception:
        notification = "发送失败"
    finished = datetime.now().astimezone()
    duration = round(time.monotonic() - start, 2)
    print(summary)
    print("----------------------------------------")
    log(f"账号统计 · {stats}")
    log(f"子任务统计 · {format_counts(counts)}")
    log(f"完成时间 {finished.isoformat(timespec='seconds')} · 耗时 {duration:.2f} 秒 · 通知 {notification}")
    log(f"最终状态 {labels[status]}")
    print("TASK_SUMMARY=" + json.dumps(
        {
            "status": status, "mode": mode, "total": len(accounts), "success": successful,
            "failed": failed, "outcomes": dict(outcomes),
            "steps": {"total": sum(counts.values()), **{key: counts[key] for key in COUNTERS}},
            "startTime": started.isoformat(timespec="seconds"),
            "finishTime": finished.isoformat(timespec="seconds"),
            "durationSeconds": duration, "notification": notification,
        },
        separators=(",", ":"), ensure_ascii=False,
    ))
    print(_ql_run_footer, flush=True)
    return 0 if status in {"dry-run", "success"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
