#!/usr/bin/env python3
# name: 星辰超级智能体 TeleAgent 每日任务
# cron: 12,53 10 * * *
# SPDX-License-Identifier: MIT
# Upstream: L0NE-6/TeleAgent-Daily, teleagent_daily.py and its tests.
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
"""星辰超级智能体的旧控制台与登录奖励，独立授权、原时点分流。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
from collections import Counter
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from fnmatch import fnmatchcase
from http.client import HTTPException
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


NAME = "星辰超级智能体 TeleAgent 每日任务"
PROVIDER = "teleagent"
CATALOG_ID = "5db8e35e0c0f374a"
DEFAULT_BASE_URL = "https://agent.teleai.com.cn/meter/super-agent/user/portal"
BASE_URL_ENV = "TELEAGENT_BASE_URL"
ACCOUNTS_ENV = "TELEAGENT_ACCOUNTS"
USER_ID_ENV = "TELEAGENT_USER_ID"
OPERATION_TOKEN_ENV = "TELEAGENT_OPERATION_TOKEN"
OPER_TOKEN_ENV = "TELEAGENT_OPER_TOKEN"
DRY_RUN_ENV = "TELEAGENT_DRY_RUN"
CLAIM_ENV = "TELEAGENT_CLAIM"
STATUS_PATH = "/companyStore/v2/checkDayTask"
CLAIM_PATH = "/companyStore/checkTask?type=daily_login"
POINTS_PATH = "/points/detail"
TIMEOUT = 20
MAX_RESPONSE = 1024 * 1024
ON = {"1", "true", "yes", "on"}
OFF = {"0", "false", "no", "off"}
ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️",
         "warning": "⚠️", "failed": "❌"}
UNSAFE_TEXT = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069]")
PHONE = re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)")
SENSITIVE_LABEL = re.compile(
    r"cookie|token|bearer|session|device.?id|authorization|signature|"
    r"[A-Fa-f0-9]{8}(?:-[A-Fa-f0-9]{4}){3}-[A-Fa-f0-9]{12}|[A-Za-z0-9_-]{24,}",
    re.IGNORECASE,
)
CREDENTIAL_TEXT = re.compile(
    r"\b(?:cookie|token|session|device.?id|authorization|signature)\s*[:=]|"
    r"\bBearer\s+|\beyJ[\w-]+\.[\w-]+\.[\w-]+",
    re.IGNORECASE,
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


class ConfigError(ValueError):
    pass


class APIError(RuntimeError):
    def __init__(self, result, message, http_status=None):
        super().__init__(message)
        self.result = result
        self.http_status = http_status


@dataclass(frozen=True)
class Account:
    note: str
    user_id: str = field(repr=False, default="")
    operation_token: str = field(repr=False, default="")
    oper_token: str = field(repr=False, default="")


def emit(payload):
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True), flush=True)


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def switch(env, name):
    value = env.get(name, "").strip().lower()
    if value and value not in ON | OFF:
        raise ConfigError(f"{name} 请填写 1 或 0")
    return value in ON


def contains_secret(text, secrets):
    return any(secret and secret in text for secret in secrets)


def account_label(raw, index, secrets):
    default = f"account_{index}"
    text = " ".join(UNSAFE_TEXT.sub(" ", raw).split())
    if (not text or "@" in text or PHONE.search(text) or SENSITIVE_LABEL.search(text)
            or contains_secret(text, secrets)):
        return default
    return text[:64]


def parse_row(line):
    label, delimiter, credentials = line.partition("|")
    if not delimiter:
        raise ConfigError("账号行缺少备注与凭据之间的竖线")
    if credentials.lstrip().startswith("{"):
        try:
            fields = json.loads(credentials)
        except (ValueError, RecursionError):
            raise ConfigError("账号凭据 JSON 格式无效") from None
        if not isinstance(fields, dict):
            raise ConfigError("账号凭据必须为 JSON 对象")
        values = [fields.get(key, "") for key in ("userId", "operationToken", "operToken")]
    else:
        values = credentials.split("|", 2)
        if len(values) < 2:
            raise ConfigError("账号行缺少 userId 或 operationToken")
        if len(values) == 2:
            values.append("")
        values = [value.strip() for value in values]
    return label, values


def account_rows(env):
    """每行独立解析，保留原有账号序号以供 --only 使用。"""
    raw = env.get(ACCOUNTS_ENV, "")
    lines = [line for line in re.split(r"\r\n|\r|\n", raw) if line.strip()]
    if lines:
        rows = []
        for line in lines:
            try:
                label, values = parse_row(line)
                rows.append((label, values, ""))
            except ConfigError as exc:
                rows.append(("", [], str(exc)))
    else:
        values = [env.get(name, "").strip() for name in
                  (USER_ID_ENV, OPERATION_TOKEN_ENV, OPER_TOKEN_ENV)]
        if not any(values):
            raise ConfigError("请配置 TELEAGENT_ACCOUNTS 或兼容的单账号凭据")
        rows = [("", values, "")]
    secrets = tuple(value for _, values, _ in rows for value in values
                    if isinstance(value, str) and value)
    parsed = []
    for index, (label, values, error) in enumerate(rows, 1):
        if not error and any(not isinstance(value, str) for value in values):
            error = "凭据字段必须为字符串"
        if not error and not all(values[:2]):
            error = "userId 和 operationToken 均不能为空"
        if not error and any(value and not re.fullmatch(r"[!-~]+", value) for value in values):
            error = "凭据字段包含空格、控制字符或非 ASCII 字符"
        if not error and any(";" in token for token in values[1:]):
            error = "请填写 Cookie 字段值，勿填写整段 Cookie"
        if error:
            parsed.append((index, Account(f"account_{index}"), error))
        else:
            parsed.append((index, Account(account_label(label, index, secrets), *values), ""))
    return parsed, secrets


def load_accounts(env=None):
    rows, _ = account_rows(os.environ if env is None else env)
    for index, _, error in rows:
        if error:
            raise ConfigError(f"账号 {index} {error}")
    return [account for _, account, _ in rows]


def resolve_base_url(env=None):
    env = os.environ if env is None else env
    url = env.get(BASE_URL_ENV, DEFAULT_BASE_URL).strip().rstrip("/")
    try:
        parts = urlsplit(url)
        valid = (parts.scheme == "https" and parts.hostname and not parts.username
                 and "@" not in parts.netloc and not parts.password
                 and not re.search(r"[\s?#\\]", url) and not UNSAFE_TEXT.search(url)
                 and (parts.port is None or 0 < parts.port < 65536))
    except ValueError:
        valid = False
    if not valid:
        raise ConfigError("TELEAGENT_BASE_URL 必须是无凭据、查询串和片段的 HTTPS 地址")
    return url


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class Response:
    status_code: int
    text: str

    def json(self):
        return json.loads(self.text)


class HttpSession:
    def __init__(self):
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def request(self, method, url, *, headers, timeout, allow_redirects=False, data=None):
        request = Request(url, headers=headers, method=method, data=data)
        try:
            with self.opener.open(request, timeout=timeout) as response:
                if response.headers.get_content_type() == "text/html":
                    return Response(response.status, "<html>")
                body = response.read(MAX_RESPONSE + 1)
                if len(body) > MAX_RESPONSE:
                    raise APIError("INVALID_RESPONSE", "接口响应超过大小上限", response.status)
                return Response(response.status, body.decode("utf-8-sig", errors="replace"))
        except HTTPError as exc:
            exc.close()
            return Response(exc.code, "")
        except (URLError, OSError, ValueError, HTTPException):
            raise APIError("NETWORK_ERROR", "HTTPS 请求失败或超时") from None


def headers_for(account):
    cookies = [f"operationToken={account.operation_token}"]
    if account.oper_token:
        cookies.insert(0, f"operToken={account.oper_token}")
    return {
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 TeleAgent",
        "Referer": "https://agent.teleai.com.cn/teleagent-space",
        "X-Token": account.operation_token,
        "userId": account.user_id,
        "Cookie": "; ".join(cookies),
    }


def request_json(session, base, path, account):
    response = session.request("GET", base + path, headers=headers_for(account),
                               timeout=TIMEOUT, allow_redirects=False)
    status = response.status_code
    if status == 401:
        raise APIError("AUTH_EXPIRED", "登录凭据无效或过期（HTTP 401）", status)
    if status == 403 or 300 <= status < 400:
        raise APIError("SERVICE_VERIFICATION", f"官方要求验证（HTTP {status}）", status)
    if status == 429:
        raise APIError("RATE_LIMITED", "请求频率受限（HTTP 429）", status)
    if not 200 <= status < 300:
        raise APIError("HTTP_ERROR", f"接口请求失败（HTTP {status}）", status)
    if re.search(r"<!doctype\s+html|<html\b", response.text[:500], re.IGNORECASE):
        raise APIError("SERVICE_VERIFICATION", "官方返回验证或登录界面", status)
    try:
        payload = response.json()
    except (ValueError, RecursionError):
        raise APIError("INVALID_JSON", "接口响应无法解析为 JSON", status) from None
    if not isinstance(payload, Mapping):
        raise APIError("INVALID_RESPONSE", "接口响应缺少 JSON 对象", status)
    if contains_service_verification(payload):
        raise APIError("SERVICE_VERIFICATION", "官方要求验证或提示频率限制，本轮停止", status)
    code = payload.get("code")
    code_ok = type(code) in (int, float, str) and str(code).strip() in {"0", "0.0"}
    success = payload.get("success")
    has_error = payload.get("error") not in (None, "", False, {}, [])
    if success is False or has_error or (code is not None and not code_ok):
        containers = (payload, payload.get("data"))
        messages = " ".join(value[:500] for container in containers
                            if isinstance(container, Mapping)
                            for key in ("message", "msg", "error", "detail", "errorMessage")
                            if isinstance(value := container.get(key), str))
        if re.search(r"login|token|登录|过期|unauthorized", messages, re.IGNORECASE):
            raise APIError("AUTH_EXPIRED", "服务端拒绝登录凭据，请更新后重试", status)
        raise APIError("BUSINESS_ERROR", "服务端拒绝请求 [REDACTED]", status)
    if path == CLAIM_PATH and (
        not (code_ok or success is True) or payload.get("data") is False
    ):
        raise APIError("BUSINESS_ERROR", "领取接口未明确确认成功", status)
    return payload, status


def number(value):
    if type(value) not in (int, float, str):
        return None
    try:
        result = float(value)
    except (ValueError, OverflowError):
        return None
    if not math.isfinite(result):
        return None
    return int(result) if result.is_integer() else result


def parse_status(payload):
    data = payload.get("data")
    task = data.get("daily_task") if isinstance(data, Mapping) else None
    if not isinstance(task, Mapping) or not isinstance(task.get("claimed_today"), bool):
        raise APIError("STATUS_UNRECOGNIZED", "接口未返回有效的当日领取状态")
    return {
        "visible": task.get("visible") is True,
        "claimable_points": number(task.get("daily_claimable_points")),
        "claimed_today": task["claimed_today"],
        "total_days": number(task.get("total_claim_days")),
        "total_points": number(task.get("total_claimed_points")),
    }


def parse_points(payload):
    data = payload.get("data")
    return number(data.get("pointsBalance")) if isinstance(data, Mapping) else None


def identity_from(payload, secrets):
    data = payload.get("data")
    containers = [payload]
    if isinstance(data, Mapping):
        containers.extend((data, data.get("userInfo"), data.get("user")))
    for item in containers:
        if not isinstance(item, Mapping):
            continue
        for key in ("nickname", "nickName", "nick_name", "username", "userName",
                    "user_name", "displayName", "display_name", "publicUid",
                    "publicUID", "public_uid"):
            value = item.get(key)
            if key.startswith("public") and type(value) is int:
                value = str(value)
            if (isinstance(value, str) and value.strip() and not UNSAFE_TEXT.search(value)
                    and not PHONE.search(value) and not CREDENTIAL_TEXT.search(value)
                    and not contains_secret(value, secrets)):
                return value
    return None


@dataclass
class Stage:
    outcome: str = "success"
    detail: str = ""


class AccountLog:
    def __init__(self, index, secrets):
        self.index = index
        self.secrets = secrets
        self.counts = Counter()
        self.number = 0
        self.identity = None
        self.started = time.monotonic()
        log(f"账号 {index} 开始")

    @contextmanager
    def stage(self, name):
        self.number += 1
        prefix = f"账号 {self.index} · 阶段 {self.number} {name}"
        log(prefix)
        started = time.monotonic()
        stage = Stage()
        try:
            yield stage
        except APIError as exc:
            stage.outcome, stage.detail = "failed", str(exc)
            raise
        except Exception:
            stage.outcome, stage.detail = "failed", "内部处理失败"
            raise
        finally:
            self.counts[stage.outcome] += 1
            log(f"{prefix} {ICONS[stage.outcome]} {stage.detail} · "
                f"{time.monotonic() - started:.2f} 秒")

    def observe(self, payload):
        if self.identity is None:
            self.identity = identity_from(payload, self.secrets)
            if self.identity is not None:
                log(f"账号 {self.index} 官方身份 {self.identity}")

    def finish(self, result):
        state = {"DRY_RUN": "skipped", "ALREADY_CLAIMED": "already"}.get(
            result["result"], "success" if result["ok"] else "failed"
        )
        log(f"账号 {self.index} {ICONS[state]} {result['message']} · "
            f"{count_text(self.counts)} · {time.monotonic() - self.started:.2f} 秒")


def count_text(counts):
    return (f"子任务 {sum(counts.values())}，成功 {counts['success']}，"
            f"已完成 {counts['already']}，跳过 {counts['skipped']}，"
            f"警告 {counts['warning']}，失败 {counts['failed']}")


def result_for(account, result, ok, message, *, http_status=None, before=None, after=None,
               points_before=None, points_after=None, credit=None, points_error=None):
    before, after = before or {}, after or {}
    task = after or before
    result_data = {
        "account": account.note,
        "provider": PROVIDER,
        "result": result,
        "ok": ok,
        "message": message,
        "http_status": http_status,
        "claimed": result in {"CLAIMED", "ALREADY_CLAIMED"},
        "before_claimed_today": before.get("claimed_today"),
        "after_claimed_today": after.get("claimed_today"),
        "claimable_points": task.get("claimable_points"),
        "total_days": task.get("total_days"),
        "total_points": task.get("total_points"),
        "points_balance_before": points_before,
        "points_balance_after": points_after,
        "credit": credit,
    }
    if points_error:
        result_data["points_error"] = points_error
    return result_data


def read_points(session, base, account, timeline, name, *, required=False):
    with timeline.stage(name) as stage:
        try:
            payload, status = request_json(session, base, POINTS_PATH, account)
            timeline.observe(payload)
            balance = parse_points(payload)
            if balance is None:
                raise APIError("POINTS_UNRECOGNIZED", "积分接口未返回有效余额", status)
        except APIError as exc:
            if required or exc.result in STOP_CODES:
                raise
            stage.outcome, stage.detail = "warning", str(exc)
            return None, str(exc)
        stage.detail = f"当前积分 {balance}（HTTP {status}）"
        return balance, None


def check_account(account, *, mode="query", base_url=None, session_factory=HttpSession,
                  timeline=None):
    if timeline is None:
        timeline = AccountLog(1, (account.user_id, account.operation_token, account.oper_token))
    session = None
    before = after = points_before = points_after = points_error = None
    try:
        with timeline.stage("查询奖励状态") as stage:
            base = resolve_base_url({BASE_URL_ENV: base_url} if base_url else None)
            session = session_factory()
            payload, status = request_json(session, base, STATUS_PATH, account)
            timeline.observe(payload)
            before = parse_status(payload)
            if before["claimed_today"]:
                stage.outcome, stage.detail = "already", "今日奖励已领取"
            elif before["visible"]:
                offered = before["claimable_points"]
                stage.detail = f"任务可见，待领取积分 {offered if offered is not None else '未知'}"
            else:
                stage.detail = "当前账号未开放每日奖励"
                stage.outcome = "failed"
        claim_pending = mode == "claim" and before["visible"] and not before["claimed_today"]
        expected = before["claimable_points"]
        points_before, points_error = read_points(
            session, base, account, timeline, "查询积分余额",
            required=claim_pending and expected is not None and expected > 0,
        )
        if before["claimed_today"]:
            return result_for(account, "ALREADY_CLAIMED", True, "今日奖励已领取",
                              http_status=status, before=before, after=before,
                              points_before=points_before, points_after=points_before,
                              points_error=points_error)
        if not before["visible"]:
            return result_for(account, "INACTIVE", False, "当前账号未开放每日奖励",
                              http_status=status, before=before, after=before,
                              points_before=points_before, points_after=points_before,
                              points_error=points_error)
        if mode != "claim":
            return result_for(account, "AVAILABLE", True, "已确认今日奖励可领取",
                              http_status=status, before=before, after=before,
                              points_before=points_before, points_after=points_before,
                              points_error=points_error)

        with timeline.stage("领取每日奖励") as stage:
            if expected is None or expected < 0:
                raise APIError("STATUS_UNRECOGNIZED", "待领取积分数无效，取消领取")
            payload, status = request_json(session, base, CLAIM_PATH, account)
            timeline.observe(payload)
            stage.detail = f"接口已受理（HTTP {status}），开始回读"

        with timeline.stage("回读领取状态") as stage:
            payload, status = request_json(session, base, STATUS_PATH, account)
            timeline.observe(payload)
            after = parse_status(payload)
            if after["claimed_today"]:
                stage.detail = "服务端状态已更新为已领取"
            else:
                stage.outcome, stage.detail = "warning", "服务端状态仍为未领取"

        points_after, after_error = read_points(
            session, base, account, timeline, "回读积分余额"
        )
        points_error = after_error or points_error
        delta = (points_after - points_before
                 if points_after is not None and points_before is not None else None)
        with timeline.stage("校验到账结果") as stage:
            if not after["claimed_today"]:
                raise APIError("CLAIM_NOT_APPLIED", "服务端状态仍为未领取", status)
            if expected > 0 and (delta is None or delta <= 0):
                raise APIError("CREDIT_UNCONFIRMED", "已领取，但未能确认积分余额增加", status)
            stage.detail = f"已确认领取状态，积分变化 {delta}" if delta is not None else "已确认领取状态"
        return result_for(account, "CLAIMED", True, "领取结果已核验", http_status=status,
                          before=before, after=after, points_before=points_before,
                          points_after=points_after, credit=delta, points_error=points_error)
    except APIError as exc:
        return result_for(account, exc.result, False, str(exc), http_status=exc.http_status,
                          before=before, after=after, points_before=points_before,
                          points_after=points_after, points_error=points_error)
    except ConfigError as exc:
        return result_for(account, "CONFIG_ERROR", False, str(exc))
    except Exception:
        return result_for(account, "UNEXPECTED_ERROR", False, "账号处理发生内部错误")
    finally:
        close = getattr(session, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                log("⚠️ 请求会话清理失败")


def build_summary(results):
    success = sum(result["ok"] for result in results)
    return {
        "provider": PROVIDER,
        "accounts": len(results),
        "success": success,
        "failed": len(results) - success,
        "claimed_now": sum(result["result"] == "CLAIMED" for result in results),
        "already_claimed": sum(result["result"] == "ALREADY_CLAIMED" for result in results),
        "results": results,
    }


def notify_selected(env):
    mode = env.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode in OFF:
        return False
    selection = env.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return mode in ON
    path = Path(__file__).resolve()
    names = {CATALOG_ID, path.name, "teleagent_daily.py"}
    for parent in path.parents:
        if parent.name == "scripts":
            names.add(path.relative_to(parent).as_posix())
    selectors = re.split(r"[,;\s]+", selection)
    return any(fnmatchcase(name, selector) for selector in selectors for name in names)


PYTHON_NOTIFY = """
import importlib.util
import json
import os
from pathlib import Path
import sys

if sys.argv[1] == "offline":
    def guard(event, args):
        if event.startswith(("socket.", "subprocess.", "ctypes.", "os.exec",
                             "os.spawn", "os.posix_spawn", "os.fork", "urllib.")) or event == "os.system":
            raise PermissionError("offline dry-run")
    sys.addaudithook(guard)
import site
site.main()
sys.path.insert(0, sys.argv[2])
title, body = json.load(sys.stdin)
spec = importlib.util.find_spec("notify")
candidates = []
if spec:
    candidates.append(spec)
directories = [os.environ.get("QINGLONG_NOTIFY_DIR"), "/ql/data/scripts", "/ql/scripts"]
for directory in filter(None, directories):
    path = Path(directory) / "notify.py"
    if path.is_file() and (spec is None or str(path.resolve()) != spec.origin):
        candidates.append(importlib.util.spec_from_file_location("notify", path))
for candidate in candidates:
    try:
        if candidate.origin:
            sys.path.insert(0, str(Path(candidate.origin).parent))
        module = importlib.util.module_from_spec(candidate)
        sys.modules["notify"] = module
        candidate.loader.exec_module(module)
        send = getattr(module, "send", None)
    except Exception:
        continue
    if callable(send):
        sys.exit(1 if send(title, body) is False else 0)
sys.exit(3)
"""

JAVASCRIPT_NOTIFY = """
const [title, body] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const { sendNotify } = require(process.argv[1]);
Promise.resolve(sendNotify(title, body)).then(
  (result) => process.exit(result === false ? 1 : 0),
  () => process.exit(1)
);
"""


def notify(env, body, dry_run):
    if not notify_selected(env):
        return "未启用"
    child_env = {name: value for name, value in env.items()
                 if not name.startswith("TELEAGENT_")}
    options = {
        "input": json.dumps([NAME, body], ensure_ascii=False),
        "encoding": "utf-8",
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "timeout": 15,
        "env": child_env,
        "check": False,
    }
    try:
        mode = "offline" if dry_run else "live"
        done = subprocess.run(
            [sys.executable, "-S", "-c", PYTHON_NOTIFY, mode,
             str(Path(__file__).resolve().parent)],
            **options,
        )
        if done.returncode == 0:
            return "离线通知入口已执行" if dry_run else "通知入口已执行"
        if done.returncode != 3:
            return "预演中通知失败或被离线保护拦截" if dry_run else "发送失败"
        if dry_run:
            return "预演中未发现可离线调用的 notify.py"
        dirs = (env.get("QINGLONG_NOTIFY_DIR"), "/ql/data/scripts", "/ql/scripts")
        for directory in filter(None, dirs):
            helper = (Path(directory) / "sendNotify.js").resolve()
            if helper.is_file():
                done = subprocess.run(["node", "-e", JAVASCRIPT_NOTIFY, str(helper)], **options)
                return "通知入口已执行" if done.returncode == 0 else "发送失败"
        return "未发现青龙通知入口"
    except (OSError, ValueError, subprocess.SubprocessError):
        return "通知执行失败或超时"


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigError("命令行参数无效，请使用 --help 查看用法")


def build_parser():
    parser = Parser(description=NAME)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--query", "--status", action="store_true", help="只读查询奖励和积分")
    mode.add_argument("--claim", action="store_true", help="允许领取当日奖励并回读核验")
    mode.add_argument("--console", action="store_true", help="运行旧控制台的显式路径任务")
    mode.add_argument("--reward", action="store_true", help="运行登录奖励，遵循原 TELEAGENT_CLAIM 开关")
    parser.add_argument("--only", type=int, default=0, help="按原始配置序号选择账号，从 1 开始")
    return parser


def dry_run_account(account, mode, timeline):
    stages = ["查询奖励状态", "查询积分余额"]
    if mode == "claim":
        stages.extend(("领取每日奖励", "回读领取状态", "回读积分余额", "校验到账结果"))
    for name in stages:
        with timeline.stage(name) as stage:
            stage.outcome, stage.detail = "skipped", "离线预演，跳过真实请求与业务校验"
    return result_for(account, "DRY_RUN", True, "离线预演通过")


def contains_service_verification(payload):
    nodes = (payload, payload.get('data'))
    return any(re.search(r'验证码|身份验证|安全验证|操作频繁|风控|请求频率|captcha|verification required|too many requests',
                         value[:500], re.IGNORECASE)
               for node in nodes if isinstance(node, Mapping)
               for field in ('message', 'msg', 'error', 'detail', 'errorMessage')
               if isinstance(value := node.get(field), str))


CONSOLE_BASE = 'https://agent.teleai.com.cn'
CONSOLE_SUMMARY = '/console/api/user/resource/summary'
CONSOLE_CAMPAIGNS = '/console/api/notifications/campaigns'
STOP_CODES = {'RATE_LIMITED', 'SERVICE_VERIFICATION'}


def unique_console_settings(env, only):
    base = env.get('TELEAGENT_API_BASE', CONSOLE_BASE).strip().rstrip('/')
    if base != CONSOLE_BASE:
        raise ConfigError('控制台凭据仅支持星辰官方 HTTPS 域名')
    tokens = [value.strip() for value in env.get('TELEAGENT_TOKEN', '').splitlines() if value.strip()]
    if not tokens or not 0 <= only <= len(tokens):
        raise ConfigError('请用 TELEAGENT_TOKEN 按行填写控制台会话，并核对 --only 的账号序号')
    if any(re.fullmatch(r'[\x21-\x7e]+', token) is None for token in tokens):
        raise ConfigError('控制台令牌必须为 HTTP 请求头允许的字符')
    paths = list(dict.fromkeys(path.strip() for path in env.get('TELEAGENT_CLAIM_PATHS', '').split(',') if path.strip()))
    if not paths or any(re.fullmatch(r'/console/api/[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*', path) is None
                        or path in {CONSOLE_SUMMARY, CONSOLE_CAMPAIGNS} for path in paths):
        raise ConfigError('领取路径须填写本人官方控制台确认的 /console/api/ 领取路径')
    selected = list(enumerate(tokens, 1))
    return selected[only - 1:only] if only else selected, paths


def console_request(session, method, path, token):
    headers = {'Accept': 'application/json', 'User-Agent': 'Mozilla/5.0 TeleAgent',
               'Origin': CONSOLE_BASE, 'Referer': CONSOLE_BASE + '/',
               'Authorization': 'Bearer ' + token, 'Auth-Token': 'Bearer ' + token}
    body = b'{}' if method == 'POST' else None
    if body is not None:
        headers['Content-Type'] = 'application/json'
    response = session.request(method, CONSOLE_BASE + path, headers=headers, timeout=TIMEOUT,
                               allow_redirects=False, data=body)
    status = response.status_code
    if status == 429:
        raise APIError('RATE_LIMITED', '官方请求限流，本轮停止', status)
    if status == 403 or 300 <= status < 400 or '<html' in response.text[:500].casefold():
        raise APIError('SERVICE_VERIFICATION', '官方要求验证，本轮停止', status)
    if status in {404, 405}:
        raise APIError('ROUTE_UNAVAILABLE', '已配置的官方路径暂不可用', status)
    if not 200 <= status < 300:
        raise APIError('HTTP_ERROR', f'控制台请求未确认（HTTP {status}）', status)
    try:
        payload = response.json()
    except (ValueError, RecursionError):
        raise APIError('INVALID_JSON', '控制台回执无法解析', status) from None
    if not isinstance(payload, Mapping):
        raise APIError('INVALID_RESPONSE', '控制台回执结构不明', status)
    if contains_service_verification(payload):
        raise APIError('SERVICE_VERIFICATION', '官方要求验证或提示频率限制，本轮停止', status)
    code = payload.get('code')
    valid_code = type(code) in {str, int} and str(code) in {'0', '200'}
    if (code is not None and not valid_code) or payload.get('success') is False:
        raise APIError('BUSINESS_ERROR', '控制台未确认业务通过', status)
    if not valid_code and payload.get('success') is not True:
        raise APIError('BUSINESS_ERROR', '控制台缺少明确业务成功标志', status)
    return payload.get('data')


def console_balance(data):
    fields = ('points', 'point', 'balance', 'credits', 'credit', 'totalPoints', 'availablePoints', 'remainingPoints')
    if not isinstance(data, Mapping):
        return '资源查询已回读，无可展示数值'
    amount = []
    for item in [data, *(data.get(key) for key in ('resource', 'resources', 'summary', 'points', 'credits'))]:
        if isinstance(item, Mapping):
            for key in fields:
                if (value := number(item.get(key))) is not None:
                    amount.append(f'{key} {value}')
    return '；'.join(dict.fromkeys(amount)) or '资源查询已回读，无可展示数值'


def claim_console(session, token, paths):
    for offset, path in enumerate(paths, 1):
        try:
            data = console_request(session, 'POST', path, token)
            if data is False:
                raise APIError('BUSINESS_ERROR', '领取结果未确认')
            return f'领取路径 #{offset} 已确认受理'
        except APIError as error:
            if error.result != 'ROUTE_UNAVAILABLE':
                raise
            log(f'⏭️ 领取路径 #{offset} 已不可用')
    raise APIError('ROUTE_UNAVAILABLE', '全部显式路径均不可用')


def console_account(index, token, paths, dry, skip_reason, session_factory):
    session = None
    timeline = AccountLog(index, (token,))
    outcome = 'skipped' if skip_reason else 'dry-run' if dry else 'success'
    stopped = False
    stages = ('查询本人控制台资源', '读取活动配置', '执行显式领取', '回读本人控制台资源')
    detail = skip_reason or ('断网预演未发出请求' if dry else '完成')
    try:
        for position, name in enumerate(stages):
            try:
                with timeline.stage(name) as phase:
                    if dry or outcome in {'failure', 'skipped'}:
                        phase.outcome, phase.detail = 'skipped', detail
                        continue
                    if session is None:
                        session = session_factory()
                    if position in {0, 3}:
                        phase.detail = console_balance(console_request(session, 'GET', CONSOLE_SUMMARY, token))
                    elif position == 1:
                        campaign = console_request(session, 'POST', CONSOLE_CAMPAIGNS, token)
                        phase.detail = f'活动配置已核对，共 {len(campaign)} 项' if isinstance(campaign, (list, dict)) else '活动配置已核对'
                    else:
                        phase.detail = claim_console(session, token, paths)
            except APIError as error:
                outcome = 'failure'
                stopped = error.result in STOP_CODES
                detail = '官方要求安全停止' if stopped else '前置阶段失败，停止后续请求'
            except Exception:
                outcome = 'failure'
                detail = '前置阶段未确认，停止后续请求'
    finally:
        close = getattr(session, 'close', None)
        if callable(close):
            try:
                close()
            except Exception:
                log('⚠️ 请求会话清理失败')
    display_outcome = 'DRY_RUN' if dry or skip_reason else outcome
    timeline.finish({'result': display_outcome, 'ok': outcome == 'success', 'message': detail})
    return outcome, timeline.counts, stopped


def run_console(args, env, dry, started, session_factory):
    statistics = Counter({key: 0 for key in ICONS})
    outcomes = Counter()
    stopped = False
    try:
        inputs, paths = unique_console_settings(env, args.only)
    except ConfigError as error:
        log(f'❌ 阶段 1 按控制台规则校验配置，{error}')
        inputs, paths = [], []
        outcomes['configuration-error'] += 1
    seen = set()
    log(f'运行模式 {"断网预演" if dry else "控制台"} · 账号 {len(inputs)}')
    for index, token in inputs:
        skip_reason = '官方已要求停止后续请求' if stopped else '同一控制台会话重复配置' if token in seen else ''
        outcome, counts, halted = console_account(index, token, paths, dry, skip_reason, session_factory)
        outcomes[outcome] += 1
        statistics.update(counts)
        stopped = stopped or halted
        seen.add(token)
    status = ('configuration-error' if outcomes['configuration-error'] else
              'partial-failure' if outcomes['failure'] and outcomes['success'] else
              'failure' if outcomes['failure'] else 'dry-run' if dry else 'success')
    account_stats = (f'账号统计：总数 {len(inputs)}，成功 {outcomes["success"]}，失败 {outcomes["failure"]}，'
                     f'跳过 {outcomes["skipped"]}，预演通过 {outcomes["dry-run"]}')
    body = '\n'.join((f'状态 {status}', account_stats, count_text(statistics)))
    footer, _ = random_text(dry_run=dry or stopped or not inputs, timeout=3)
    try:
        notification = notify(env, body + '\n' + footer, dry)
    except Exception:
        notification = '通知处理失败'
    elapsed = round(time.monotonic() - started, 2)
    log(account_stats)
    log('任务统计：' + count_text(statistics))
    log(f'最终状态 {status}，完成时间 {datetime.now().astimezone():%Y-%m-%d %H:%M:%S %z}，耗时 {elapsed}秒；通知 {notification}')
    exit_code = 2 if not inputs else 1 if outcomes['failure'] else 0
    summary = {'status': status, 'mode': 'dry-run' if dry else 'live', 'workflow': 'console', 'accounts': len(inputs),
               'success': outcomes['success'], 'failure': outcomes['failure'], 'skipped': outcomes['skipped'],
               'dryRunPassed': outcomes['dry-run'], 'tasks': {'total': sum(statistics.values()), **statistics},
               'seconds': elapsed, 'notification': notification, 'exitCode': exit_code}
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')), flush=True)
    print(footer, flush=True)
    return exit_code


def scheduled_workflow(args, env, now, dry):
    if args.console:
        return 'console'
    if args.query or args.claim or args.reward or args.only or now is None:
        return 'reward'
    console_ready = bool(env.get('TELEAGENT_TOKEN', '').strip())
    reward_ready = bool(env.get(ACCOUNTS_ENV, '').strip() or env.get(OPERATION_TOKEN_ENV, '').strip())
    clock = (now.hour, now.minute)
    if clock == (10, 12):
        return 'console' if console_ready else 'skip'
    if clock == (10, 53):
        return 'reward' if reward_ready else 'skip'
    if dry:
        return 'console' if console_ready and not reward_ready else 'reward'
    return 'skip'


def schedule_skip(started, dry):
    footer, _ = random_text(dry_run=True)
    elapsed = round(time.monotonic() - started, 2)
    log('阶段 1 调度校验：仅在原 10:12、10:53 运行对应已配置任务，其他时点请显式选择模式')
    log('账号统计：0；任务统计：0；结果：已跳过')
    log(f'完成时间 {datetime.now().astimezone():%Y-%m-%d %H:%M:%S %z}，耗时 {elapsed:.2f} 秒')
    summary = {'status': 'schedule-skip', 'mode': 'dry-run' if dry else 'schedule-skip', 'accounts': 0,
               'tasks': {'total': 0}, 'seconds': elapsed, 'notification': 'skipped', 'exitCode': 0}
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')), flush=True)
    print(footer, flush=True)
    return 0


def main(argv=None, *, env=None, session_factory=HttpSession, output=emit, scheduled_now=None):
    env = os.environ if env is None else env
    started = time.monotonic()
    results = []
    total_steps = Counter()
    selected_count = 0
    global_config_error = False
    dry_run = env.get(DRY_RUN_ENV, "").strip().lower() in ON
    mode = "query"
    log(f"========== {NAME} ==========")
    log(f"🚀 开始时间 {datetime.now().astimezone():%Y-%m-%d %H:%M:%S %z}")
    log("阶段 1 校验配置")
    validation_started = time.monotonic()
    try:
        args = build_parser().parse_args(argv)
        dry_run = switch(env, DRY_RUN_ENV)
        workflow = scheduled_workflow(args, env, scheduled_now, dry_run)
        if workflow == 'console':
            return run_console(args, env, dry_run, started, session_factory)
        if workflow == 'skip':
            return schedule_skip(started, dry_run)
        if args.claim or (not args.query and switch(env, CLAIM_ENV)):
            mode = "claim"
        rows, secrets = account_rows(env)
        if not 0 <= args.only <= len(rows):
            raise ConfigError("--only 超出已配置的账号范围")
        if args.only:
            rows = [rows[args.only - 1]]
        selected_count = len(rows)
        base_url = resolve_base_url(env)
    except ConfigError as exc:
        global_config_error = True
        log(f"阶段 1 校验配置 ❌ {exc} · {time.monotonic() - validation_started:.2f} 秒")
        results.append(result_for(Account("config"), "CONFIG_ERROR", False, str(exc)))
        output(results[-1])
        status, exit_code = "configuration-error", 2
        total_steps["failed"] += 1
    else:
        log(f"阶段 1 校验配置 ✅ {time.monotonic() - validation_started:.2f} 秒")
        status, exit_code = "success", 0

    mode_label = "领取并校验" if mode == "claim" else "只读查询"
    log(f"运行模式 {'离线预演 · ' if dry_run else ''}{mode_label}")
    log(f"账号总数 {selected_count}")
    stopped = False
    skipped = 0
    seen_ids, seen_tokens = set(), set()
    if exit_code == 0:
        for index, account, error in rows:
            timeline = AccountLog(index, secrets)
            if stopped or not error and (account.user_id in seen_ids or account.operation_token in seen_tokens):
                detail = "官方已要求停止后续请求" if stopped else "同一凭据或用户重复配置"
                with timeline.stage("检查是否继续处理") as stage:
                    stage.outcome, stage.detail = "skipped", detail
                total_steps.update(timeline.counts)
                skipped += 1
                continue
            if error:
                with timeline.stage("校验账号凭据") as stage:
                    stage.outcome, stage.detail = "failed", error
                result = result_for(account, "CONFIG_ERROR", False, error)
            elif dry_run:
                result = dry_run_account(account, mode, timeline)
            else:
                result = check_account(account, mode=mode, base_url=base_url,
                                       session_factory=session_factory, timeline=timeline)
            if not error:
                seen_ids.add(account.user_id)
                seen_tokens.add(account.operation_token)
            stopped = stopped or result['result'] in STOP_CODES
            results.append(result)
            timeline.finish(result)
            total_steps.update(timeline.counts)
            output(result)
        failed = sum(not result["ok"] for result in results)
        if failed:
            if all(result["result"] == "CONFIG_ERROR" for result in results):
                status, exit_code = "configuration-error", 2
            else:
                status = "failure" if failed == selected_count else "partial-failure"
                exit_code = 1
        elif dry_run:
            status = "dry-run"

    summary = build_summary(results)
    output(summary)
    successes = summary["success"]
    failures = selected_count if global_config_error else summary["failed"]
    status_label = {
        "success": "成功", "dry-run": "离线预演通过", "failure": "失败",
        "partial-failure": "部分失败", "configuration-error": "配置错误",
    }[status]
    account_stats = (f"账号统计：总数 {selected_count}，成功 {0 if dry_run else successes}，失败 {failures}，"
                     f"跳过 {skipped}，预演通过 {successes if dry_run else 0}")
    body = f"状态 {status_label}\n{account_stats}\n{count_text(total_steps)}"
    log("阶段 2 处理青龙通知")
    notify_started = time.monotonic()
    _ql_run_footer, _ = random_text(dry_run=dry_run or stopped or global_config_error, timeout=3.0)
    try:
        notification = notify(env, (body + "\n" + _ql_run_footer), dry_run)
    except Exception:
        notification = "通知处理失败"
    log(f"阶段 2 处理青龙通知 · {notification} · {time.monotonic() - notify_started:.2f} 秒")
    elapsed = round(time.monotonic() - started, 2)
    finished = datetime.now().astimezone()
    log("----------------------------------------")
    log(f"任务统计 · {account_stats} · {count_text(total_steps)}")
    log(f"完成时间 {finished:%Y-%m-%d %H:%M:%S %z} · 总耗时 {elapsed:.2f} 秒")
    log(f"最终状态 {status_label} · 通知 {notification}")
    machine = {
        "provider": PROVIDER, "status": status, "mode": mode, "dry_run": dry_run,
        "accounts": selected_count, "success": successes, "failed": failures, "skipped": skipped,
        "configuration_error": global_config_error or status == "configuration-error",
        "claimed_now": summary["claimed_now"], "already_claimed": summary["already_claimed"],
        "steps": {key: total_steps[key] for key in ICONS}, "notification": notification,
        "elapsed_seconds": elapsed, "finished_at": finished.isoformat(timespec="seconds"),
        "exit_code": exit_code,
    }
    print("TASK_SUMMARY=" + json.dumps(machine, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(scheduled_now=datetime.now().astimezone()))
