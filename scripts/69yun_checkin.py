#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 69云签到
# cron: 20 0 * * *
# qinglong-notification-tasks: 登录,签到,用户信息
# SPDX-License-Identifier: MIT
# Upstream: wq26888/wq268-ql-scripts 69yun/69yun_checkin.py at be9e3926e9ce7d14c911fcbe837b75cb12cc2b7b.
"""
69yun_multi_checkin.py

这是很早以前保存下来的通用机场签到脚本，原出处已经找不到了。
后来为了放进自己的青龙，改了网络请求、代理、重试、多账号和通知。

维护版保留 Cookie 会话、只读查询重试、代理、多机场、多账号、用户信息查询和通知，
并增加逐行 JSON 账号配置、断网预演、严格业务成功判断及结构化汇总。

推荐变量 AIRPORT_ACCOUNTS：每个非空行是一个 JSON 对象，例如字段为
url、user、password。password 字段由 JSON 解析，内容中的分隔符不会被拆分。
仍兼容 AIRPORT1_URL、AIRPORT1_USER1、AIRPORT1_PASS1 等旧变量，其通用写法为
AIRPORT{n}_URL、AIRPORT{n}_USER{m}、AIRPORT{n}_PASS{m}。
原 ck_airport.py 用户继续填写 url、email、password 或旧 AIRPORT JSON 数组。
含 user 和含 email 的旧配置分别保留原 JSON 登录和 SSPanel 表单登录。不交叉重试。
任一预演开关启用时整个任务完全离线。请只配置本人核实可授权登录的 HTTPS 站点。
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import fnmatch
import http.cookiejar
import importlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from html import unescape
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple


TASK_NAME = "69云签到"
CATALOG_ID = "1e0938cba7889cb3"
ACCOUNT_ENV = "AIRPORT_ACCOUNTS"
DRY_RUN_ENV = "AIRPORT_CHECKIN_DRY_RUN"
LEGACY_DRY_RUN_ENV = "AIRPORT_DRY_RUN"
MIGRATED_CATALOG_ID = "d763137ff5e4fad6"
TASK_PHASES = ("登录", "签到", "用户信息")
CONNECT_TIMEOUT_SECONDS = 20
MAX_RESPONSE_BYTES = 1024 * 1024
MAX_RETRIES = 3
RETRY_STATUS = {500, 502, 503, 504}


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


class AccessError(RuntimeError):
    pass


class RateLimit(AccessError):
    pass


def now_text() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


def clock_text() -> str:
    return datetime.now().astimezone().strftime("%H:%M:%S")


def env_enabled(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized not in {"", "1", "true", "yes", "on", "0", "false", "no", "off"}:
        raise ValueError(f"{name} 必须为布尔开关")
    return normalized in {"1", "true", "yes", "on"}


def log(message: str) -> None:
    print(f"[{clock_text()}] {message}", flush=True)


def elapsed_text(started: float) -> str:
    return f"{time.monotonic() - started:.2f} 秒"


def safe_message(value: Any, fallback: str = "未提供说明", secrets: Tuple[str, ...] = ()) -> str:
    """压缩服务端业务说明；不记录原始响应或明显凭据。"""
    if not isinstance(value, str):
        return fallback
    text = re.sub(r"\s+", " ", value).strip()
    if not text:
        return fallback
    text = re.sub(r"(?i)(cookie|token|session|passwd|password|authorization)\s*[:=]\s*\S+", r"\1=[已隐藏]", text)
    text = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[邮箱已隐藏]", text)
    text = re.sub(r"(?<!\d)1\d{10}(?!\d)", "[手机号已隐藏]", text)
    for secret in sorted((item for item in secrets if item), key=len, reverse=True):
        text = text.replace(secret, "[敏感值已隐藏]")
    return text[:240]


def normalize_base_url(raw: Any) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("url 必须是非空字符串")
    value = raw.strip().rstrip("/")
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme.lower() != "https" or not parsed.hostname or re.search(r"[\s\\]", value):
        raise ValueError("url 必须是有效的 HTTPS 地址")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("url 不得包含用户名或密码")
    if parsed.query or parsed.fragment:
        raise ValueError("url 不得包含查询参数或片段")
    _ = parsed.port  # Also reject a syntactically invalid explicit port.
    return urllib.parse.urlunsplit(("https", parsed.netloc.lower(), parsed.path, "", ""))


@dataclass
class Account:
    url: str
    user: str = field(repr=False)
    password: str = field(repr=False)
    form_mode: bool = False
    configuration_error: str = ""


@dataclass
class AccountStats:
    index: int
    total: int = 0
    succeeded: int = 0
    already_complete: int = 0
    skipped: int = 0
    failed: int = 0
    identity: str = ""
    detail: str = ""
    duration: float = 0.0
    warnings: List[str] = field(default_factory=list)
    steps: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    stopped: bool = False
    rate_limited: bool = False
    preview: bool = False

    @property
    def ok(self) -> bool:
        return self.failed == 0 and not self.stopped


def configured_rows(raw: str, name: str) -> List[Account]:
    def read_row(line):
        try:
            return json.loads(line)
        except (ValueError, RecursionError):
            return None

    try:
        source = json.loads(raw) if raw.lstrip().startswith("[") else [
            read_row(line) for line in raw.splitlines() if line.strip()
        ]
    except (ValueError, RecursionError):
        raise ValueError(f"{name} 不是有效的逐行 JSON 或账号数组") from None
    if not isinstance(source, list) or not source:
        raise ValueError(f"{name} 缺少账号")
    has_old_accounts = name == "AIRPORT" or any(
        isinstance(item, dict) and "email" in item and "user" not in item for item in source
    )
    rows = []
    for index, item in enumerate(source, 1):
        try:
            if not isinstance(item, dict):
                raise ValueError("账号须为 JSON 对象")
            user = item.get("user", item.get("email"))
            password = item.get("password")
            if ("user" in item and "email" in item and item["email"] != user
                    or not isinstance(user, str) or not user.strip()
                    or not isinstance(password, str) or not password.strip()):
                raise ValueError("用户名或密码无效")
            rows.append(Account(normalize_base_url(item.get("url")), user.strip(), password, "user" not in item))
        except ValueError as error:
            message = f"{name} 第 {index} 个账号配置无效"
            if not has_old_accounts:
                raise ValueError(message) from error
            rows.append(Account("", "", "", form_mode=True, configuration_error=message))
    return rows


def unique_accounts(accounts: List[Account]) -> List[Account]:
    selected = {}
    ordered = []
    for account in accounts:
        if account.configuration_error:
            ordered.append(account)
            continue
        key = (account.url, account.user)
        previous = selected.get(key)
        if previous and previous.password != account.password:
            raise ValueError("同一站点账号提供了不同密码，请核对配置")
        if previous is None:
            selected[key] = account
            ordered.append(account)
    return ordered


def parse_accounts() -> Tuple[List[Account], str]:
    raw = os.getenv(ACCOUNT_ENV, "")
    accounts: List[Account] = []
    if raw.strip():
        return unique_accounts(configured_rows(raw, ACCOUNT_ENV)), ACCOUNT_ENV

    airport_index = 1
    while True:
        url_value = os.getenv(f"AIRPORT{airport_index}_URL", "").strip()
        if not url_value:
            break
        url = normalize_base_url(url_value)
        account_index = 1
        found_for_airport = False
        while True:
            user = os.getenv(f"AIRPORT{airport_index}_USER{account_index}")
            password = os.getenv(f"AIRPORT{airport_index}_PASS{account_index}")
            if not user and not password:
                break
            if not user or not password:
                raise ValueError(
                    f"旧格式机场 {airport_index} 的账号 {account_index} 必须同时设置 USER 与 PASS"
                )
            accounts.append(Account(url=url, user=user.strip(), password=password))
            found_for_airport = True
            account_index += 1
        if not found_for_airport:
            raise ValueError(f"旧格式机场 {airport_index} 未配置任何完整账号")
        airport_index += 1

    legacy = os.getenv("AIRPORT", "")
    if legacy.strip():
        accounts.extend(configured_rows(legacy, "AIRPORT"))
    if not accounts:
        raise ValueError(
            f"缺少必填变量 {ACCOUNT_ENV}；请按每行一个 JSON 对象配置 url、user、password"
        )
    return unique_accounts(accounts), "旧账号配置"


class SameOriginReadRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, allow_post_to_get=False):
        self.allow_post_to_get = allow_post_to_get

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, target = map(urllib.parse.urlsplit, (req.full_url, newurl))
        safe_method = req.get_method() == "GET" or (
            self.allow_post_to_get and req.get_method() == "POST" and code in (301, 302, 303)
        )
        if (not safe_method or old.scheme != target.scheme or old.netloc != target.netloc
                or target.username is not None or target.password is not None):
            raise AccessError("接口要求跳转，已停止并保留原站点会话")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class HttpSession:
    def __init__(self, allow_proxy=True, form_mode=False) -> None:
        handlers: List[Any] = [urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
                               SameOriginReadRedirect(allow_post_to_get=form_mode)]
        proxy = os.getenv("PROXY_URL", "").strip() if allow_proxy else ""
        if proxy:
            parsed = urllib.parse.urlsplit(proxy)
            if parsed.scheme.lower() not in {"http", "https", "socks5"} or not parsed.netloc:
                raise ValueError("PROXY_URL 必须是有效的 http、https 或 socks5 代理地址")
            if parsed.scheme.lower() == "socks5":
                raise ValueError("标准库运行模式不支持 socks5 代理，请使用 http 或 https 代理")
            handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
        else:
            handlers.append(urllib.request.ProxyHandler({}))
        self.opener = urllib.request.build_opener(*handlers)

    def request_json(
        self,
        method: str,
        url: str,
        payload: Optional[Dict[str, Any]] = None,
        accept_json: bool = True,
        form_mode: bool = False,
    ) -> Tuple[int, Any]:
        body = None
        headers = {
            "User-Agent": "Qinglong-SSPanel-checkin/1.0",
            "Accept": "application/json" if accept_json else "text/html,application/xhtml+xml",
        }
        if payload is not None:
            if form_mode:
                body = urllib.parse.urlencode(payload).encode("utf-8")
                headers["Content-Type"] = "application/x-www-form-urlencoded"
            else:
                body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                headers["Content-Type"] = "application/json"
        if accept_json and form_mode:
            headers["X-Requested-With"] = "XMLHttpRequest"

        last_error: Optional[BaseException] = None
        limit = MAX_RETRIES if method == "GET" else 1
        for attempt in range(1, limit + 1):
            request = urllib.request.Request(url, data=body, headers=headers, method=method)
            try:
                with self.opener.open(request, timeout=CONNECT_TIMEOUT_SECONDS) as response:
                    status = int(response.getcode())
                    if response.headers.get("cf-mitigated", "").lower() == "challenge":
                        raise AccessError("站点要求人工安全验证")
                    raw = response.read(MAX_RESPONSE_BYTES + 1)
                    if len(raw) > MAX_RESPONSE_BYTES:
                        raise RuntimeError("响应超过安全大小限制")
                    charset = response.headers.get_content_charset() or "utf-8"
                    text = raw.decode(charset, errors="replace")
                    if re.search(r"challenge-platform|captcha-container|cf-turnstile", text, re.I):
                        raise AccessError("站点要求人工安全验证")
                    if accept_json:
                        try:
                            return status, json.loads(text)
                        except json.JSONDecodeError:
                            raise RuntimeError(f"接口返回非 JSON（HTTP {status}）") from None
                    return status, text
            except urllib.error.HTTPError as exc:
                status = exc.code
                exc.close()
                if status == 429:
                    raise RateLimit("站点限流，暂停本轮后续请求") from None
                if status in (401, 403) or 300 <= status < 400:
                    raise AccessError("登录、授权或验证未通过，请到本人站点处理") from None
                last_error = RuntimeError(f"HTTP {status}")
                if status not in RETRY_STATUS or attempt == limit:
                    break
            except AccessError:
                raise
            except (urllib.error.URLError, TimeoutError, OSError, RuntimeError):
                last_error = RuntimeError("网络或响应异常，结果未确认")
                if attempt == limit:
                    break
            time.sleep(float(2 ** (attempt - 1)))
        raise RuntimeError(safe_message(str(last_error), "网络请求失败"))


def check_access(data):
    codes = {str(data.get(key)) for key in ("code", "status", "ret")}
    messages = " ".join(data[key] for key in ("msg", "message", "detail") if isinstance(data.get(key), str))
    if "429" in codes or re.search(r"请求过于频繁|频率过高|too many requests", messages, re.I):
        raise RateLimit("站点限流，暂停本轮后续请求")
    if codes.intersection({"401", "403"}) or re.search(r"验证码|安全验证|请先登录|登录失效|captcha", messages, re.I):
        raise AccessError("需要本人在站点处理登录或安全验证")


def business_success(data: Dict[str, Any], form_mode=False) -> bool:
    if data.get("success") is False:
        return False
    if form_mode:
        value = data.get("ret")
        return type(value) in (int, str) and value in (1, "1")
    for key in ("ret", "code", "success", "status"):
        if key not in data:
            continue
        value = data[key]
        if value is True or value == 1:
            return True
        if isinstance(value, str) and value.strip().lower() in {"1", "true", "success", "ok", "200"}:
            return True
        if key == "code" and value == 200:
            return True
    return False


def response_message(data: Dict[str, Any], secrets: Tuple[str, ...] = ()) -> str:
    for key in ("msg", "message", "detail"):
        if key in data:
            return safe_message(data[key], secrets=secrets)
    return "服务端未提供业务说明"


def already_complete(message: str) -> bool:
    return bool(re.fullmatch(r"\s*(?:(?:您|你)?(?:今天|今日)?(?:已经|已|重复)签到(?:过)?(?:了)?|"
                             r"(?:you have )?already (?:checked|signed) in(?: today)?)[。.!！]?\s*", message, re.I))


def find_identity(value: Any, forbidden: Tuple[str, ...] = ()) -> str:
    """仅提取官方结构中的非秘密身份字段，邮箱和手机号不输出。"""
    wanted = {"nickname", "nick_name", "display_name", "displayname", "username", "uid", "user_id"}
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).lower() in wanted and isinstance(item, (str, int)):
                candidate = re.sub(r"\s+", " ", str(item)).strip()
                if (
                    not candidate
                    or candidate in forbidden
                    or "@" in candidate
                    or re.fullmatch(r"1\d{10}", candidate)
                ):
                    continue
                return candidate[:80]
        for item in value.values():
            found = find_identity(item, forbidden)
            if found:
                return found
    elif isinstance(value, list):
        for item in value:
            found = find_identity(item, forbidden)
            if found:
                return found
    return ""


def extract_user_info(html: str, secrets=()) -> Dict[str, str]:
    result = {}
    for label, key in (("会员等级", "Class|Class_Level|Class_Name"),
                       ("到期时间", "Class_Expire"), ("剩余流量", "Unused_Traffic")):
        match = re.search(
            r"['\"](?:" + key + r")['\"]\s*[:,]\s*(['\"])([^'\"]*)\1",
            html, flags=re.IGNORECASE,
        )
        if match:
            result[label] = safe_message(unescape(match.group(2)), "未知", secrets)[:100]
    return result


def run_account(account: Account, index: int, dry_run: bool, account_count: int, stopped=False) -> AccountStats:
    started = time.monotonic()
    stats = AccountStats(index=index, total=len(TASK_PHASES), stopped=stopped, preview=dry_run)
    log(f"账号 {index}/{account_count} 开始（凭据已隐藏）")
    session = None
    denied = False
    secrets = (account.user, account.password)
    for stage, name in enumerate(TASK_PHASES, 1):
        tick = time.monotonic()
        log(f"账号 {index}/{account_count} · 阶段 {stage}/{len(TASK_PHASES)} {name} · 开始")
        state, detail = "skipped", ""
        try:
            if stopped or denied:
                detail = "权限受限，已停止后续请求"
            elif account.configuration_error:
                raise AccessError(account.configuration_error)
            elif dry_run:
                detail = "断网预演已跳过网络请求"
            elif stage == 1:
                session = HttpSession(allow_proxy=not account.form_mode, form_mode=account.form_mode)
                login_fields = {"email": account.user, "passwd": account.password}
                if account.form_mode:
                    opened = time.monotonic()
                    session.request_json("GET", account.url, accept_json=False)
                    log(f"账号 {index}/{account_count} · 站点会话已初始化 · 耗时 {elapsed_text(opened)}")
                    login_fields["code"] = ""
                else:
                    login_fields["remember_me"] = "on"
                _, data = session.request_json(
                    "POST", f"{account.url}/auth/login", login_fields,
                    form_mode=account.form_mode,
                )
                if not isinstance(data, dict):
                    raise AccessError("登录缺少有效回执")
                check_access(data)
                if not business_success(data, account.form_mode):
                    raise AccessError("登录业务未确认，检查账号或站点")
                state, detail = "success", "登录会话已确认"
                who = find_identity(data, secrets)
                if who:
                    stats.identity = who
                    log(f"账号 {index}/{account_count} · 官方身份 {who}")
            elif stage == 2:
                _, data = session.request_json("POST", f"{account.url}/user/checkin",
                                               {} if account.form_mode else None, form_mode=account.form_mode)
                if not isinstance(data, dict):
                    raise RuntimeError("签到缺少明确业务回执")
                check_access(data)
                message = response_message(data, secrets)
                if business_success(data, account.form_mode):
                    state, detail = "success", message
                elif already_complete(message):
                    state, detail = "already_complete", "官方明确返回今日已签到"
                else:
                    raise RuntimeError("签到未获得明确业务成功结果")
            else:
                _, html = session.request_json("GET", f"{account.url}/user", accept_json=False)
                if not isinstance(html, str):
                    raise RuntimeError("资料页未取得可读内容")
                fields = extract_user_info(html, secrets)
                if fields and (not account.form_mode or len(fields) == 3):
                    state, detail = "success", "；".join(f"{key} {value}" for key, value in fields.items())
                elif fields:
                    detail = "；".join(f"{key} {value}" for key, value in fields.items())
                    detail += "；当前主题缺少其余资料字段"
                else:
                    detail = "该主题未提供可识别的会员资料字段"
        except AccessError as error:
            state, detail, denied = "failed", str(error), True
            stats.rate_limited = isinstance(error, RateLimit)
        except Exception:
            state, detail = "failed", "网络或业务回执未确认"
            denied = stage == 1
        stats.steps[name] = {"status": state, "result": detail, "durationSeconds": round(time.monotonic() - tick, 3)}
        counter = {"success": "succeeded", "already_complete": "already_complete", "skipped": "skipped", "failed": "failed"}
        setattr(stats, counter[state], getattr(stats, counter[state]) + 1)
        icon = {"success": "✅", "already_complete": "☑️", "skipped": "⏭️", "failed": "❌"}[state]
        log(f"账号 {index}/{account_count} · 阶段 {stage}/{len(TASK_PHASES)} {name} · {icon} {detail} · 耗时 {elapsed_text(tick)}")
        log(f"📊 账号 {index}/{account_count} 任务进度 {stage}/{len(TASK_PHASES)} ({100 * stage / len(TASK_PHASES):.1f}%)")
    stats.duration = time.monotonic() - started
    print("=" * 60)
    log(f"📊 账号 {index}/{account_count} 统计汇总")
    log(f"📋 总任务 {stats.total}")
    log(f"✅ 成功 {stats.succeeded}")
    log(f"☑️ 已完成 {stats.already_complete}")
    log(f"⏭️ 跳过 {stats.skipped}")
    log(f"❌ 失败 {stats.failed}")
    log(f"⏱️ 耗时 {stats.duration:.2f} 秒")
    print("=" * 60)
    return stats


def notification_selected() -> Tuple[bool, str]:
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in {"0", "false", "no", "off"}:
        return False, "全局开关已关闭"
    if switch not in {"", "auto", "1", "true", "yes", "on"}:
        return False, "QINGLONG_NOTIFY 值无效，按安全策略关闭"

    if switch in {"1", "true", "yes", "on"}:
        return True, "全局开关已开启"
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return True, "默认启用"
    raw = os.getenv("QINGLONG_NOTIFY_SCRIPTS", "")
    if not raw.strip():
        return False, "脚本选择列表为空"
    selectors = [item for item in re.split(r"[,;\s]+", raw.strip()) if item]
    filename = Path(__file__).name
    candidates = {CATALOG_ID, MIGRATED_CATALOG_ID, filename, "69yun_checkin.py", "scripts/69yun_checkin.py",
                  f"checkin/{filename}", "checkin/69yun_checkin.py", "ck_airport.py", "scripts/ck_airport.py"}
    if any(selector == "*" or any(fnmatch.fnmatch(value, selector) for value in candidates) for selector in selectors):
        return True, "已被脚本选择列表选中"
    return False, "未被脚本选择列表选中"


def load_notify_send() -> Tuple[Optional[Callable[[str, str], Any]], str]:
    try:
        module = importlib.import_module("notify")
        sender = getattr(module, "send", None)
        if callable(sender):
            return sender, "Python 模块 notify"
    except Exception:
        pass

    candidates: List[Path] = []
    custom_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if custom_dir:
        candidates.append(Path(custom_dir) / "notify.py")
    candidates.extend((Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")))
    for path in candidates:
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("qinglong_notify_runtime", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                return sender, str(path)
        except Exception:
            continue
    return None, "未找到可用 notify.py"


def send_notification(body: str, dry_run: bool = False) -> str:
    # 断网预演不得因通知模块而产生任何外部请求；仍生成并记录脱敏通知摘要。
    if dry_run:
        log("⏭️ 通知预演：\n" + body)
        return "dry-run-skipped"
    enabled, reason = notification_selected()
    if not enabled:
        log(f"⏭️ 通知未发送：{reason}")
        return "disabled"
    try:
        notification_env = {
            key: value for key, value in os.environ.items()
            if key not in {ACCOUNT_ENV, "AIRPORT", "PROXY_URL"}
            and not re.fullmatch(r"AIRPORT[0-9]+_(?:URL|USER[0-9]+|PASS[0-9]+)", key)
        }
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--notify-worker"],
                                input=body, text=True, capture_output=True, timeout=25, check=False, env=notification_env)
        if result.returncode == 2:
            return "unavailable"
        if result.returncode != 0:
            return "failed"
        return "sent"
    except Exception:
        log("⚠️ 通知发送失败，业务退出码保持不变")
        return "failed"


def notify_worker() -> int:
    sender, _ = load_notify_send()
    if sender is None:
        return 2
    return 1 if sender(TASK_NAME, sys.stdin.read()) is False else 0


def make_summary(
    status: str,
    dry_run: bool,
    results: List[AccountStats],
    started_at: str,
    finished_at: str,
    duration: float,
    notification: str,
    configuration_error: str = "",
) -> Dict[str, Any]:
    account_success = sum(1 for item in results if item.ok)
    account_failed = sum(1 for item in results if not item.ok)
    return {
        "task": TASK_NAME,
        "catalogId": CATALOG_ID,
        "status": status,
        "dryRun": dry_run,
        "verifiedBusinessSuccess": bool(results and not account_failed and not configuration_error
                                        and not any(item.preview for item in results)),
        "accounts": {"total": len(results), "success": account_success, "failed": account_failed},
        "subtasks": {
            "total": sum(item.total for item in results),
            "success": sum(item.succeeded for item in results),
            "alreadyComplete": sum(item.already_complete for item in results),
            "skipped": sum(item.skipped for item in results),
            "failed": sum(item.failed for item in results),
        },
        "configurationError": bool(configuration_error),
        "notification": notification,
        "startedAt": started_at,
        "finishedAt": finished_at,
        "durationSeconds": round(duration, 3),
    }


def main() -> int:
    monotonic_start = time.monotonic()
    started_at = now_text()
    dry_run = True
    print("=" * 60)
    print(f"{TASK_NAME}｜独立维护版")
    print("=" * 60)
    log(f"开始时间：{started_at}")

    configuration_error = ""
    try:
        global_dry = env_enabled(DRY_RUN_ENV)
        legacy_dry = env_enabled(LEGACY_DRY_RUN_ENV)
        accounts, source = parse_accounts()
        dry_run = global_dry or (legacy_dry and all(account.form_mode for account in accounts))
        log(f"运行模式：{'断网预演' if dry_run else '正式运行'}")
        log(f"账号数量：{len(accounts)}；配置来源：{source}")
        if source == ACCOUNT_ENV and os.getenv("AIRPORT1_URL", "").strip():
            log("⚠️ 同时检测到新旧配置；为避免重复签到，本次仅使用 AIRPORT_ACCOUNTS")
    except Exception as exc:
        accounts = []
        configuration_error = safe_message(str(exc), "账号配置无效")
        log("账号数量：0")
        log(f"❌ 配置错误：{configuration_error}")

    results: List[AccountStats] = []
    if not configuration_error:
        stopped = False
        for index, account in enumerate(accounts, 1):
            result = run_account(account, index, dry_run or (legacy_dry and account.form_mode), len(accounts), stopped)
            results.append(result)
            stopped = stopped or result.rate_limited
            if not (dry_run or stopped) and index < len(accounts):
                delay = 2 + (index % 4)
                log(f"账号间隔：等待 {delay} 秒后继续")
                time.sleep(delay)

    business_exit = 2 if configuration_error else (1 if any(not item.ok for item in results) else 0)
    if configuration_error:
        final_status = "configuration-error"
    elif dry_run and business_exit == 0:
        final_status = "dry-run"
    elif business_exit == 0:
        final_status = "success"
    elif any(item.ok for item in results):
        final_status = "partial-failure"
    else:
        final_status = "failure"

    success_count = sum(1 for item in results if item.ok)
    preview_count = sum(1 for item in results if item.ok and item.preview)
    failed_count = sum(1 for item in results if not item.ok)
    notification_body = (
        f"状态：{final_status}\n账号总数：{len(results)}\n成功账号：{success_count - preview_count}\n"
        f"预演通过账号：{preview_count}\n失败账号：{failed_count}\n模式：{'断网预演' if dry_run else '正式运行'}"
    )
    if configuration_error:
        notification_body += "\n配置：无效（详情请查看任务日志）"
    for item in results:
        notification_body += f"\n账号 {item.index}：成功 {item.succeeded}，已完成 {item.already_complete}，跳过 {item.skipped}，失败 {item.failed}，耗时 {item.duration:.2f} 秒"
        for phase, result in item.steps.items():
            notification_body += f"\n  {phase}：{result['result']}（{result['durationSeconds']:.2f} 秒）"
    notify_started = time.monotonic()
    log("通知阶段 · 开始")
    _ql_run_footer, _ = random_text(dry_run=dry_run or bool(configuration_error), timeout=3.0)
    notification = send_notification((notification_body + "\n" + _ql_run_footer), dry_run=dry_run or bool(configuration_error))
    log(f"通知阶段 · {notification} · 耗时 {elapsed_text(notify_started)}")

    finished_at = now_text()
    duration = time.monotonic() - monotonic_start
    print("=" * 60)
    log("📊 === 全任务统计汇总 ===")
    log(f"📋 账号总数 {len(results)}，正式成功 {success_count - preview_count}，预演通过 {preview_count}，失败 {failed_count}")
    for icon, label, field in (("📋", "子任务总数", "total"), ("✅", "成功", "succeeded"),
                               ("☑️", "已完成", "already_complete"), ("⏭️", "跳过", "skipped"), ("❌", "失败", "failed")):
        log(f"{icon} {label} {sum(getattr(item, field) for item in results)}")
    log(f"总耗时：{duration:.2f} 秒；完成时间：{finished_at}；通知状态：{notification}")
    log(f"最终状态：{final_status}")
    summary = make_summary(
        final_status,
        dry_run,
        results,
        started_at,
        finished_at,
        duration,
        notification,
        configuration_error,
    )
    summary["account_results"] = [
        {"account": item.index, "durationSeconds": round(item.duration, 3), "preview": item.preview, "steps": item.steps}
        for item in results
    ]
    summary["task_details"] = {
        phase: {state: sum(row.steps.get(phase, {}).get("status") == state for row in results)
                for state in ("success", "already_complete", "skipped", "failed")}
        for phase in TASK_PHASES
    }
    summary["exitCode"] = business_exit
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return business_exit


if __name__ == "__main__":
    raise SystemExit(notify_worker() if sys.argv[1:] == ["--notify-worker"] else main())
