#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 星驰自动签到抽奖
# cron: 7,37 * * * *
# qinglong-notification-tasks: 签到,抽奖与盲盒
# 上游：originalFactor/magpie-xingchi-autosign（MIT）
# 面板接口与任务语义参考 magpie-plugin-xingchi（MIT，Copyright © 2026 postdare）。
#
# MIT License
#
# Copyright (c) originalFactor/magpie-xingchi-autosign contributors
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

"""星驰面板每日签到、转盘抽奖与盲盒开盒。凭据与获取方式见发布契约。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import base64
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from http.client import HTTPException
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

TITLE = "星驰自动签到抽奖"
CATALOG_ID = "649d9c42276862b3"
PANEL_ORIGIN = "https://api.xingchiapi.com"
API_PREFIX = f"{PANEL_ORIGIN}/api/v1"
HTTP_TIMEOUT = 10.0
RESPONSE_LIMIT = 65_536
ACTION_GAP_MS = 3 * 60_000
IDLE_GAP_MS = 30 * 60_000
ENABLED_VALUES = frozenset({"1", "true", "yes", "on"})
DISABLED_VALUES = frozenset({"0", "false", "no", "off"})
NOTIFY_DIRS = (Path("/ql/data/scripts"), Path("/ql/scripts"))
ROUTES = frozenset({
    "GET /auth/me", "POST /auth/refresh",
    "GET /user/checkin", "POST /user/checkin",
    "GET /lottery", "POST /lottery/draw",
    "GET /lottery/blind-box", "POST /lottery/blind-box/open",
})
TASK_NAMES = ("签到", "抽奖与盲盒")
PHONE = re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)")


class ConfigError(Exception):
    pass


class PanelError(Exception):
    def __init__(self, message: str, *, expired: bool = False):
        super().__init__(message)
        self.expired = expired


def env_text(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def is_object(value: Any) -> bool:
    return value is not None and isinstance(value, dict) and not isinstance(value, list)


def parse_credentials(raw: str) -> tuple[str, str]:
    text = str(raw or "").strip()
    if not text:
        raise ConfigError("账号行不能为空")
    if "|" in text:
        _, text = text.split("|", 1)
        text = text.strip()
    if text.startswith("{"):
        try:
            value = json.loads(text)
        except (ValueError, RecursionError) as error:
            raise ConfigError("凭据 JSON 格式无效") from error
        if not is_object(value):
            raise ConfigError("请粘贴会话令牌或凭据 JSON")
    else:
        value = {"access_token": text}
    access = str(
        value.get("access_token")
        or value.get("auth_token")
        or value.get("accessToken")
        or value.get("token")
        or ""
    ).strip().replace("Bearer ", "").replace("bearer ", "")
    refresh = str(value.get("refresh_token") or value.get("refreshToken") or "").strip()
    if not access or access.startswith("sk-"):
        raise ConfigError("请导入网页 auth_token，而不是 API Key")
    if not all(33 <= ord(char) <= 126 for char in access):
        raise ConfigError("access_token 含有非法字符")
    if refresh and not all(33 <= ord(char) <= 126 for char in refresh):
        raise ConfigError("refresh_token 含有非法字符")
    return access, refresh


def parse_accounts() -> list[tuple[str, str]]:
    primary = env_text("XINGCHI_AUTOSIGN_ACCOUNTS")
    if not primary:
        raise ConfigError("请配置 XINGCHI_AUTOSIGN_ACCOUNTS，每行一个账号凭据")
    accounts: list[tuple[str, str]] = []
    seen: set[str] = set()
    for line in primary.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        access, refresh = parse_credentials(line)
        if access in seen:
            continue
        seen.add(access)
        accounts.append((access, refresh))
    if not accounts:
        raise ConfigError("XINGCHI_AUTOSIGN_ACCOUNTS 未解析到有效账号")
    return accounts


def tasks_enabled() -> set[str]:
    raw = env_text("XINGCHI_AUTOSIGN_TASKS", "checkin,lottery").lower()
    selected = {part.strip() for part in re.split(r"[,;\s]+", raw) if part.strip()}
    if not selected:
        selected = {"checkin", "lottery"}
    mapping = {"checkin": "签到", "lottery": "抽奖与盲盒", "draw": "抽奖与盲盒", "box": "抽奖与盲盒"}
    names: set[str] = set()
    for key in selected:
        if key in mapping:
            names.add(mapping[key])
        elif key in TASK_NAMES:
            names.add(key)
    if not names:
        raise ConfigError("XINGCHI_AUTOSIGN_TASKS 未包含可识别的任务")
    return names


def truthy(name: str, default: bool = True) -> bool:
    value = env_text(name)
    if not value:
        return default
    lowered = value.lower()
    if lowered in ENABLED_VALUES:
        return True
    if lowered in DISABLED_VALUES:
        return False
    raise ConfigError(f"{name} 取值无效，请使用 1/0 或 true/false")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        return None


def panel_error(operation: str, status: int, reason: str = "") -> PanelError:
    suffix = f"，{reason}" if re.fullmatch(r"[A-Z0-9_]{1,64}", reason or "") else ""
    expired = status == 401 or reason in {"INVALID_TOKEN", "TOKEN_EXPIRED"}
    return PanelError(f"{operation}失败（HTTP {status}{suffix}）", expired=expired)


def token_expiry(access: str) -> int:
    try:
        payload = access.split(".")[1]
        padding = "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(payload + padding))
        exp = data.get("exp")
        if isinstance(exp, (int, float)) and exp > 0:
            return int(exp * 1000)
    except (ValueError, KeyError, json.JSONDecodeError, IndexError):
        pass
    return 0


def safe_identity(data: dict[str, Any], secrets: tuple[str, ...]) -> str:
    email = data.get("email")
    if isinstance(email, str) and email.strip() and "@" in email and not any(s in email for s in secrets):
        return email.strip()[:128]
    user_id = data.get("id")
    if isinstance(user_id, (str, int)) and str(user_id).strip():
        text = str(user_id).strip()
        if len(text) <= 64 and not PHONE.search(text) and not any(s in text for s in secrets):
            return f"user:{text}"
    return ""


def count_value(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if value < 0 or value != int(value):
        return None
    return int(value)


def amount_value(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not (-1e12 < value < 1e12):
        return None
    return float(value)


@dataclass
class PanelClient:
    access: str
    refresh: str
    dry_run: bool
    secrets: tuple[str, ...]
    proxy: str = ""
    renewed: bool = False

    def __post_init__(self) -> None:
        handlers = [NoRedirect()]
        if self.proxy:
            handlers.insert(0, ProxyHandler({"https": self.proxy}))
        self.opener = build_opener(*handlers)

    def request(self, path: str, method: str = "GET", body: dict[str, Any] | None = None) -> dict[str, Any]:
        key = f"{method} {path}"
        if key not in ROUTES:
            raise PanelError("不允许访问非任务接口")
        if self.dry_run:
            raise PanelError("断网预演不发送面板请求")
        url = f"{API_PREFIX}{path}"
        payload = None if body is None else json.dumps(body).encode("utf-8")
        headers = {
            "Accept": "application/json",
            "Authorization": f"Bearer {self.access}",
        }
        if payload is not None:
            headers["Content-Type"] = "application/json"
        request = Request(url, data=payload, headers=headers, method=method)
        try:
            try:
                response = self.opener.open(request, timeout=HTTP_TIMEOUT)
            except HTTPError as error:
                response = error
            with response:
                status = response.getcode()
                raw = response.read(RESPONSE_LIMIT + 1)
        except (URLError, OSError, ValueError, HTTPException, TimeoutError) as error:
            raise PanelError("无法连接星驰面板（网络错误或超时）") from error
        if len(raw) > RESPONSE_LIMIT:
            raise PanelError("面板响应超过大小限制")
        try:
            parsed = json.loads(raw)
        except (ValueError, RecursionError):
            parsed = None
        data = parsed.get("data") if is_object(parsed) and "data" in parsed else parsed
        reason = parsed.get("reason") if is_object(parsed) else ""
        ok = (
            200 <= status < 300
            and is_object(parsed)
            and (parsed.get("code") in (None, 0))
            and is_object(data)
        )
        return {
            "status": status,
            "ok": ok,
            "data": data if is_object(data) else {},
            "reason": str(reason or ""),
        }

    def renew(self) -> None:
        if not self.refresh:
            raise PanelError("会话已过期且没有 refresh_token，请重新导入凭据", expired=True)
        result = self.request("/auth/refresh", "POST", {"refresh_token": self.refresh})
        if not result["ok"]:
            raise panel_error("刷新会话", int(result["status"]), result["reason"])
        access = result["data"].get("access_token")
        refresh = result["data"].get("refresh_token") or self.refresh
        if not isinstance(access, str) or not access.strip() or not isinstance(refresh, str) or not refresh.strip():
            raise PanelError("刷新接口未返回有效的会话凭据")
        self.access = access.strip()
        self.refresh = refresh.strip()
        self.renewed = True

    def authorized_request(self, path: str, method: str = "GET", body: dict[str, Any] | None = None) -> dict[str, Any]:
        result = self.request(path, method, body)
        if result["status"] in {401} or result["reason"] in {"INVALID_TOKEN", "TOKEN_EXPIRED"}:
            self.renew()
            result = self.request(path, method, body)
        if not result["ok"]:
            raise panel_error(
                path.rsplit("/", 1)[-1],
                int(result["status"]),
                result["reason"],
            )
        return result

    def verify_identity(self) -> str:
        result = self.authorized_request("/auth/me")
        return safe_identity(result["data"], self.secrets)


@dataclass
class TaskTally:
    success: int = 0
    already_complete: int = 0
    skipped: int = 0
    failed: int = 0

    def record(self, outcome: str) -> None:
        if outcome == "success":
            self.success += 1
        elif outcome == "already_complete":
            self.already_complete += 1
        elif outcome == "skipped":
            self.skipped += 1
        else:
            self.failed += 1

    def as_dict(self) -> dict[str, int]:
        return {
            "success": self.success,
            "already_complete": self.already_complete,
            "skipped": self.skipped,
            "failed": self.failed,
        }


@dataclass
class StateStore:
    directory: Path
    account_id: str

    @property
    def path(self) -> Path:
        digest = hashlib.sha256(
            json.dumps(["", "xingchi-autosign", PANEL_ORIGIN, self.account_id], separators=(",", ":")).encode()
        ).hexdigest()
        folder = self.directory / "xingchi-autosign-state"
        folder.mkdir(parents=True, exist_ok=True)
        return folder / f"{digest}.json"

    def read(self) -> dict[str, Any]:
        try:
            state = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {"version": 1, "nextRunAt": 0}
        except (OSError, ValueError, json.JSONDecodeError) as error:
            raise PanelError("无法读取任务状态文件，自动抽奖已暂停") from error
        if (
            not is_object(state)
            or state.get("version") != 1
            or not isinstance(state.get("nextRunAt"), (int, float))
            or state["nextRunAt"] < 0
            or (state.get("summary") is not None and not is_object(state["summary"]))
        ):
            raise PanelError("任务状态文件格式无效，自动抽奖已暂停")
        return state

    def write(self, state: dict[str, Any]) -> None:
        temp = self.path.with_suffix(f".{os.getpid()}.tmp")
        try:
            temp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
            temp.replace(self.path)
            self.path.chmod(0o600)
        except OSError as error:
            raise PanelError("保存任务状态失败，自动任务已暂停") from error


def perform_checkin(client: PanelClient) -> tuple[str, str]:
    state = client.authorized_request("/user/checkin")
    status = state["data"]
    if status.get("enabled") is False:
        return "skipped", "站点未开启签到活动"
    if status.get("claimed_today") is True:
        streak = count_value(status.get("total_count"))
        detail = f"今天已经签到{f'，连续 {streak} 天' if streak is not None else ''}"
        return "already_complete", detail
    if status.get("enabled") is not True or status.get("claimed_today") is not False:
        raise PanelError("签到状态格式无效，未执行领取")
    claim = client.authorized_request("/user/checkin", "POST")
    if claim["reason"] == "CHECKIN_ALREADY_CLAIMED":
        return "already_complete", "今天已经签到"
    data = claim["data"]
    claimed = is_object(data.get("status")) and data["status"].get("claimed_today") is True
    amount = amount_value(data.get("amount"))
    if not claimed or amount is None:
        raise PanelError("签到响应缺少有效领取凭证，请稍后查看签到状态")
    streak = count_value(data.get("status", {}).get("total_count"))
    detail = f"签到成功，获得 {amount:g} 额度"
    if streak is not None:
        detail += f"，连续 {streak} 天"
    return "success", detail


def tick_lottery(
    client: PanelClient,
    store: StateStore,
    *,
    auto_lottery: bool,
    auto_blind_box: bool,
    now_ms: int | None = None,
) -> tuple[str, str]:
    timestamp = int(time.time() * 1000 if now_ms is None else now_ms)
    state = store.read()
    if timestamp < int(state.get("nextRunAt", 0)):
        summary = state.get("summary") if is_object(state.get("summary")) else {}
        tickets = summary.get("tickets", "?")
        boxes = summary.get("boxes", "?")
        return "skipped", f"冷却中，可抽 {tickets} 次 · 待开盲盒 {boxes} 个"

    next_state = dict(state)
    next_state["nextRunAt"] = timestamp + ACTION_GAP_MS
    store.write(next_state)

    result = client.authorized_request("/lottery")
    data = result["data"]
    if data.get("enabled") is False:
        next_state["summary"] = {"enabled": False, "tickets": 0, "boxes": 0}
        next_state["nextRunAt"] = timestamp + IDLE_GAP_MS
        store.write(next_state)
        return "skipped", "抽奖活动未开启"

    tickets = count_value(data.get("available_tickets"))
    boxes = count_value(data.get("available_blind_boxes"))
    if data.get("enabled") is not True or tickets is None or boxes is None:
        raise PanelError("抽奖状态格式无效，未执行抽奖或开盒")

    daily_limit = int(data.get("daily_limit") or 0)
    draws_today = int(data.get("draws_today") or 0)
    daily_limited = daily_limit > 0 and draws_today >= daily_limit
    summary = {"enabled": True, "tickets": tickets, "boxes": boxes, "dailyLimited": daily_limited}
    next_state["summary"] = summary
    store.write(next_state)

    response = None
    action = ""
    if auto_blind_box and boxes > 0:
        info = client.authorized_request("/lottery/blind-box")
        available = count_value(info["data"].get("available"))
        if info["data"].get("enabled") is True and available and available > 0:
            action = "box"
            response = client.authorized_request("/lottery/blind-box/open", "POST")
        elif available is not None:
            summary["boxes"] = available

    if not action and auto_lottery and tickets > 0 and not daily_limited:
        action = "draw"
        response = client.authorized_request("/lottery/draw", "POST")

    message = f"可抽 {tickets} 次 · 待开盲盒 {boxes} 个"
    outcome = "skipped"
    if response:
        reason = response.get("reason", "")
        if reason == "BLIND_BOX_NO_CHANCE":
            summary["boxes"] = 0
        elif reason == "LOTTERY_NO_TICKET":
            summary["tickets"] = 0
        elif reason == "LOTTERY_DAILY_LIMIT":
            summary["dailyLimited"] = True
        elif not response.get("ok"):
            raise panel_error("开盲盒" if action == "box" else "抽奖", int(response["status"]), reason)
        else:
            prize_kind = response["data"].get("prize_kind")
            if not isinstance(prize_kind, str):
                raise PanelError("奖励响应格式无效，请稍后查看站点记录")
            prize = amount_value(response["data"].get("prize_amount"))
            if prize_kind == "blind_box":
                reward = "盲盒次数 +1"
            elif prize_kind == "dedicated":
                reward = f"{prize:g} 专属额度" if prize is not None else "专属额度"
            else:
                reward = f"{prize:g} 额度" if prize is not None else "奖励已领取"
            verb = "开盲盒" if action == "box" else "抽奖"
            message = f"{verb}：{reward}"
            outcome = "success"
            if action == "box":
                summary["boxes"] = count_value(response["data"].get("available")) or max(0, boxes - 1)
            else:
                summary["tickets"] = count_value(response["data"].get("available_tickets")) or max(0, tickets - 1)
                new_boxes = count_value(response["data"].get("available_blind_boxes"))
                if new_boxes is not None:
                    summary["boxes"] = new_boxes
                elif prize_kind == "blind_box":
                    summary["boxes"] = boxes + 1

    pending = (auto_blind_box and summary.get("boxes", 0) > 0) or (
        auto_lottery and summary.get("tickets", 0) > 0 and not summary.get("dailyLimited")
    )
    next_state["summary"] = summary
    next_state["nextRunAt"] = timestamp + (ACTION_GAP_MS if pending else IDLE_GAP_MS)
    store.write(next_state)
    if outcome == "skipped" and daily_limited and tickets > 0:
        message += " · 今日抽奖已达上限"
    return outcome, message


def run_stage(index: int, stage: int, total: int, icon: str, body: str, started: float) -> None:
    elapsed = time.monotonic() - started
    log(f"{icon} 账号 {index} · 阶段 {stage}/{total} · {body} · {elapsed:.2f} 秒")


PY_NOTIFY = """
import importlib.util
import pathlib
import runpy
import sys
title, body, directory, *files = sys.argv[1:]
sys.path.insert(0, directory)
if importlib.util.find_spec('notify') is not None:
    import notify
    send = getattr(notify, 'send', None)
    if callable(send):
        send(title, body)
        sys.exit(0)
for file in map(pathlib.Path, files):
    if file.is_file():
        sys.path.insert(0, str(file.parent))
        send = runpy.run_path(str(file)).get('send')
        if callable(send):
            send(title, body)
            sys.exit(0)
sys.exit(3)
"""

JS_NOTIFY = """
const [file, title, body] = process.argv.slice(1);
Promise.resolve()
  .then(() => require(file).sendNotify(title, body))
  .catch(() => { process.exitCode = 1; });
"""


def notification_enabled() -> bool:
    switch = env_text("QINGLONG_NOTIFY", "auto").lower()
    if switch in DISABLED_VALUES:
        return False
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in ENABLED_VALUES
    script = Path(__file__).resolve()
    names = {CATALOG_ID, script.name}
    for directory in NOTIFY_DIRS:
        try:
            names.add(script.relative_to(directory).as_posix())
        except ValueError:
            pass
    for selector in re.split(r"[,;\s]+", selection):
        if not selector:
            continue
        if selector == "*":
            return True
        if selector in names or fnmatch.fnmatchcase(script.name, selector):
            return True
    if selection.strip() == "":
        return False
    return False


def send_notification(body: str, dry_run: bool) -> str:
    if not notification_enabled():
        return "已跳过（未列入通知名单或未启用）"
    if dry_run:
        return "断网预演，已生成通知摘要"
    script = Path(__file__).resolve()
    custom_dir = env_text("QINGLONG_NOTIFY_DIR")
    directories = (Path(custom_dir), *NOTIFY_DIRS) if custom_dir else NOTIFY_DIRS
    helper_env = {name: value for name, value in os.environ.items() if "TOKEN" not in name and "ACCOUNTS" not in name}
    options = dict(env=helper_env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, check=False)
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-c", PY_NOTIFY, TITLE, body, str(script.parent), *(str(d / "notify.py") for d in directories)],
            **options,
        )
        if result.returncode != 3:
            return "已发送" if result.returncode == 0 else "通知发送失败"
        node = shutil.which("node")
        if node:
            for directory in directories:
                helper = directory / "sendNotify.js"
                if helper.is_file():
                    result = subprocess.run([node, "-e", JS_NOTIFY, str(helper.resolve()), TITLE, body], **options)
                    return "已发送" if result.returncode == 0 else "通知发送失败"
    except (OSError, subprocess.SubprocessError):
        return "通知发送失败"
    return "未找到青龙通知组件"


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


def main() -> int:
    started_mono = time.monotonic()
    started_at = datetime.now()
    dry_run = env_text("XINGCHI_AUTOSIGN_DRY_RUN").lower() in ENABLED_VALUES
    mode = "断网预演" if dry_run else "正式执行"

    log(f"==== {TITLE} 开始 ====")
    log(f"开始时间：{started_at:%Y-%m-%d %H:%M:%S}")
    log(f"运行模式：{mode}")

    task_details = {name: TaskTally() for name in TASK_NAMES}
    account_rows: list[dict[str, Any]] = []
    config_error = ""
    accounts: list[tuple[str, str]] = []
    selected_tasks: set[str] = set()
    auto_lottery = True
    auto_blind_box = True
    state_dir = Path(env_text("XINGCHI_AUTOSIGN_STATE_DIR") or Path(__file__).resolve().parent)

    try:
        accounts = parse_accounts()
        selected_tasks = tasks_enabled()
        auto_lottery = truthy("XINGCHI_AUTOSIGN_AUTO_LOTTERY", True)
        auto_blind_box = truthy("XINGCHI_AUTOSIGN_AUTO_BLIND_BOX", True)
        proxy = env_text("XINGCHI_AUTOSIGN_PROXY")
        if proxy:
            parsed = urlsplit(proxy)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                raise ConfigError("代理地址无效")
    except ConfigError as error:
        config_error = str(error)

    total_accounts = len(accounts)
    log(f"账号数量：{total_accounts}")

    account_failed = 0
    if config_error:
        account_failed = 1
    else:
        for index, (access, refresh) in enumerate(accounts, start=1):
            log(f"==== 账号 {index}/{total_accounts} 开始 ====")
            secrets = (access, refresh)
            client = PanelClient(access, refresh, dry_run, secrets, proxy=env_text("XINGCHI_AUTOSIGN_PROXY"))
            identity = f"账号 {index}"
            stages = [name for name in TASK_NAMES if name in selected_tasks]
            stage_total = len(stages) if stages else 1
            stage_no = 0
            account_ok = True

            if dry_run:
                stage_no += 1
                run_stage(index, stage_no, stage_total, "⏭️", "断网预演已检查凭据格式", time.monotonic())
                for name in stages:
                    task_details[name].record("skipped")
                log(f"==== 账号 {index}/{total_accounts} 完成 ====")
                account_rows.append({"index": index, "identity": identity, "ok": True})
                continue

            try:
                identity = client.verify_identity() or identity
                if identity != f"账号 {index}":
                    log(f"账号 {index} · 身份 {identity}")
            except PanelError as error:
                account_ok = False
                stage_no += 1
                run_stage(index, stage_no, stage_total, "❌", str(error), time.monotonic())
                for name in stages:
                    task_details[name].record("failed")
                account_failed += 1
                log(f"==== 账号 {index}/{total_accounts} 完成 ====")
                account_rows.append({"index": index, "identity": identity, "ok": False, "error": str(error)})
                continue

            store = StateStore(state_dir, identity)

            if "签到" in selected_tasks:
                stage_no += 1
                stage_started = time.monotonic()
                try:
                    outcome, detail = perform_checkin(client)
                    icon = {"success": "✅", "already_complete": "☑️", "skipped": "⏭️"}[outcome]
                    run_stage(index, stage_no, stage_total, icon, detail, stage_started)
                    task_details["签到"].record(outcome)
                except PanelError as error:
                    account_ok = False
                    run_stage(index, stage_no, stage_total, "❌", str(error), stage_started)
                    task_details["签到"].record("failed")

            if "抽奖与盲盒" in selected_tasks:
                stage_no += 1
                stage_started = time.monotonic()
                try:
                    outcome, detail = tick_lottery(
                        client,
                        store,
                        auto_lottery=auto_lottery,
                        auto_blind_box=auto_blind_box,
                    )
                    icon = {"success": "✅", "skipped": "⏭️"}[outcome]
                    run_stage(index, stage_no, stage_total, icon, detail, stage_started)
                    task_details["抽奖与盲盒"].record(outcome)
                except PanelError as error:
                    account_ok = False
                    run_stage(index, stage_no, stage_total, "❌", str(error), stage_started)
                    task_details["抽奖与盲盒"].record("failed")

            if not account_ok:
                account_failed += 1
            log(f"==== 账号 {index}/{total_accounts} 完成 ====")
            account_rows.append({"index": index, "identity": identity, "ok": account_ok})

    finished_at = datetime.now()
    task_total = sum(sum(t.as_dict().values()) for t in task_details.values())
    success_tasks = sum(t.success + t.already_complete for t in task_details.values())
    failed_tasks = sum(t.failed for t in task_details.values())

    if config_error:
        status = "configuration-error"
        exit_code = 2
        final_label = "配置错误"
    elif account_failed:
        status = "partial-failure" if account_failed < max(total_accounts, 1) else "failure"
        exit_code = 1
        final_label = "部分失败" if status == "partial-failure" else "失败"
    elif dry_run:
        status = "dry-run"
        exit_code = 0
        final_label = "断网预演"
    else:
        status = "success"
        exit_code = 0
        final_label = "成功"

    notify_lines = [
        f"任务状态：{final_label}",
        f"账号总数：{total_accounts}，失败：{account_failed}",
    ]
    for name in TASK_NAMES:
        tally = task_details[name]
        notify_lines.append(
            f"{name}：成功 {tally.success}，已完成 {tally.already_complete}，跳过 {tally.skipped}，失败 {tally.failed}"
        )
    if config_error:
        notify_lines.append(f"配置错误：{config_error}")

    footer, _ = random_text(dry_run=dry_run or bool(config_error))
    notify_body = "\n".join(notify_lines) + "\n" + footer
    notify_status = send_notification(notify_body, dry_run)

    log("📊 === 汇总统计 ===")
    log(f"任务统计 · 总数：{task_total} · ✅ 成功：{sum(t.success for t in task_details.values())} · "
        f"☑️ 已完成：{sum(t.already_complete for t in task_details.values())} · "
        f"⏭️ 跳过：{sum(t.skipped for t in task_details.values())} · "
        f"❌ 失败：{failed_tasks}")
    log(f"账号统计 · 总数：{total_accounts} · ❌ 失败：{account_failed}")
    log(f"完成时间：{finished_at:%Y-%m-%d %H:%M:%S}")
    log(f"最终状态：{final_label}")
    log(f"通知状态：{notify_status}")

    summary = {
        "status": status,
        "mode": mode,
        "accounts": total_accounts,
        "accounts_failed": account_failed,
        "task_details": {name: task_details[name].as_dict() for name in TASK_NAMES},
        "tasks_total": task_total,
        "tasks_succeeded": success_tasks,
        "tasks_failed": failed_tasks,
        "notification": notify_status,
        "config_error": config_error or None,
        "elapsed_seconds": round(time.monotonic() - started_mono, 2),
        "exit_code": exit_code,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())