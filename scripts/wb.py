#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 微博超话关注批量签到
# cron: 20 8 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 登录态校验,关注超话列表,超话签到
"""微博超话关注批量签到（青龙维护版）。

作者: emper0r
仓库: https://github.com/imhuimie/WeiBo
原路径: wb.py
协议: MIT
维护版有效许可证: MIT（依据导入任务 effectiveLicense）

合并来源: deus，Deuscx/WB_SIGN_EXT，dist/index.user.js，2.0.3
仓库: https://github.com/Deuscx/WB_SIGN_EXT
支持: https://github.com/Deuscx/WB_SIGN_EXT/issues

保留上游网页版契约：
  超话列表 GET https://weibo.com/ajax/profile/topicContent
  超话签到 GET https://weibo.com/p/aj/general/button
             （api=http://i.huati.weibo.com/aj/super/checkin）
  登录体检 GET https://weibo.com/ajax/setting/getPrivacy
  账号身份 GET https://weibo.com/ajax/profile/info

与已发布「微博超话签到」(api.weibo.cn / gsid) 凭据模型不同；
与「微博超话网页签到评论」同为网页 Cookie，但本脚本自动分页拉取全部
关注超话并签到，无需预先填写超话名称，也不默认开启评论。

环境变量：
  登录 weibo.com，在浏览器开发者工具的网络面板复制本人同站请求的 Cookie 值。
  WEIBO_COOKIE   每个非空行一个账号，可选「备注|Cookie」，仅拆首个字段分隔符。
  WEIBO_COOKIES 是 WEIBO_COOKIE 的备用别名。WB_COOKIE 是独立的旧入口账号组。
  完全相同的有效 Cookie 只运行一次，优先沿用维护版账号的处理方式。
  WB_AUTO_SIGN=0 只读取旧入口账号的关注列表。WB_INTERVAL_MS 仅设置这组账号的签到间隔。
  WEIBO_FOLLOW_DRY_RUN=1 或 WEIBO_DRY_RUN=1 让整次运行断网预演。
  WB_DRY_RUN=1 只对旧入口账号预演。

MIT License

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

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
import contextlib
import fnmatch
import http.client
import importlib
import importlib.util
import inspect
import json
import os
import random
import re
import shutil
import ssl
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

# ---------------------------------------------------------------------------
# constants
# ---------------------------------------------------------------------------

CATALOG_ID = "74a9aa8b41b5634c"
TASK_NAME = "微博超话关注批量签到"
LOGIN_TASK, TOPIC_TASK, SIGN_TASK = "登录态校验", "关注超话列表", "超话签到"
TASKS = (LOGIN_TASK, TOPIC_TASK, SIGN_TASK)
SCRIPT_IDENTITIES = (
    CATALOG_ID,
    "candidate.py",
    "output/candidate.py",
    "wb.py",
    "scripts/wb.py",
    "weibo_follow_checkin.py",
    "scripts/weibo_follow_checkin.py",
    "3e7e9390a09ade1f",
    "index_user.js",
    "scripts/index_user.js",
)

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
TOPIC_LIST_URL = "https://weibo.com/ajax/profile/topicContent"
CHECKIN_URL = "https://weibo.com/p/aj/general/button"
CHECKIN_API = "http://i.huati.weibo.com/aj/super/checkin"
PRIVACY_URL = "https://weibo.com/ajax/setting/getPrivacy"
PROFILE_INFO_URL = "https://weibo.com/ajax/profile/info"

MAX_RESPONSE_BYTES = 1_048_576
MAX_TOPIC_PAGES = 1000
HTTP_TIMEOUT_DEFAULT = 15.0
SIGN_INTERVAL_DEFAULT = 1.5
ACCOUNT_INTERVAL_DEFAULT = 10.0

SUCCESS_CODES = {"100000", "382004", "382010"}
ALREADY_CODE = "382004"

TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
DRY_RUN_NAMES = ("WEIBO_FOLLOW_DRY_RUN", "WEIBO_DRY_RUN")
COOKIE_NAMES = ("WEIBO_COOKIE", "WEIBO_COOKIES", "WB_COOKIE")
IDENTITY_FIELDS = (
    "screen_name", "name", "nickname", "username", "display_name", "idstr", "id", "uid",
)
UNSAFE_PUBLIC_TEXT = re.compile(
    r"[\x00-\x1f\x7f-\x9f\u2028\u2029]|(?<!\d)1[3-9]\d{9}(?!\d)|"
    r"(?:cookie|token|session|device_?id|imei|phone)\s*[:=]",
    re.IGNORECASE,
)


class TaskError(Exception):
    """Error with a fixed message suitable for logs and notifications."""


# ---------------------------------------------------------------------------
# logging helpers
# ---------------------------------------------------------------------------


def now_text() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


def clock_text() -> str:
    return datetime.now().astimezone().strftime("%H:%M:%S")


def log(message: str) -> None:
    print(f"[{clock_text()}] {message}", flush=True)


def full_dry_run_requested() -> bool:
    return any(os.getenv(name, "").strip().lower() in TRUE_VALUES for name in DRY_RUN_NAMES)


def boolean_setting(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value not in TRUE_VALUES | FALSE_VALUES:
        raise ValueError(f"{name} 必须是布尔开关")
    return value in TRUE_VALUES


def bounded_float(name: str, default: float, minimum: float, maximum: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} 必须是数字") from exc
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} 必须在 {minimum:g} 到 {maximum:g} 之间")
    return value


def cookie_values(cookie: str) -> tuple[str, ...]:
    return tuple(
        value.strip()
        for part in cookie.split(";")
        for _, _, value in [part.partition("=")]
        if value.strip()
    )


def safe_public_text(value: Any, cookie: str) -> Optional[str]:
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return None
    text = str(value)
    if not text.strip() or UNSAFE_PUBLIC_TEXT.search(text):
        return None
    if cookie in text or any(
        text == secret or (len(secret) >= 3 and secret in text)
        for secret in cookie_values(cookie)
    ):
        return None
    return text


def profile_identity(user: Any, cookie: str) -> Optional[str]:
    if isinstance(user, dict):
        for key in IDENTITY_FIELDS:
            identity = safe_public_text(user.get(key), cookie)
            if identity is not None:
                return identity
    return None


# ---------------------------------------------------------------------------
# config / accounts
# ---------------------------------------------------------------------------


@dataclass
class Account:
    index: int
    label: str
    cookie: str
    legacy: bool
    configuration_error: str = ""


@dataclass
class Settings:
    dry_run: bool
    timeout: float
    sign_interval: float
    account_interval: float
    auto_sign: bool
    interval_ms: Optional[int]


def cookie_field(cookie: str, name: str) -> str:
    for part in cookie.split(";"):
        key, _, value = part.strip().partition("=")
        if key == name:
            return value
    return ""


def parse_account_line(index: int, line: str, *, legacy: bool) -> Account:
    prefix, delimiter, tail = line.partition("|")
    if delimiter and "=" not in prefix:
        label = prefix.strip()
        cookie = tail.strip(" ")
    else:
        label = ""
        cookie = line.strip(" ")
    if not cookie.isascii() or re.search(r"[\x00-\x1f\x7f]", cookie):
        raise ValueError("Cookie 必须为浏览器提供的 ASCII 请求头值，且不含控制字符")
    pairs = cookie.rstrip(";").split(";")
    if not all(re.fullmatch(r"\s*[^=;\s]+=[^;]*", part) for part in pairs):
        raise ValueError("Cookie 格式无效，请复制浏览器请求头中完整的键值对")
    return Account(index, label, cookie, legacy)


def load_accounts() -> list[Account]:
    canonical = os.getenv("WEIBO_COOKIE", "")
    if not canonical.strip():
        canonical = os.getenv("WEIBO_COOKIES", "")
    groups = ((False, canonical), (True, os.getenv("WB_COOKIE", "")))
    accounts = []
    seen = set()
    for legacy, raw in groups:
        for line in raw.split("\n"):
            if not line.strip():
                continue
            index = len(accounts) + 1
            try:
                account = parse_account_line(index, line.rstrip("\r"), legacy=legacy)
            except ValueError as exc:
                accounts.append(Account(index, "", "", legacy, str(exc)))
                continue
            # The same valid full header in both inputs already runs in the
            # canonical group. Similar labels or different headers prove nothing.
            if account.cookie not in seen:
                accounts.append(account)
                seen.add(account.cookie)
    return accounts


def load_settings(*, legacy: bool, full_dry_run: bool) -> Settings:
    if legacy:
        raw_ms = os.getenv("WB_INTERVAL_MS", "500").strip()
        if not re.fullmatch(r"[0-9]{1,5}", raw_ms) or not 500 <= int(raw_ms) <= 60000:
            raise ValueError("WB_INTERVAL_MS 必须是 500 至 60000 的整数")
        legacy_dry_run = boolean_setting("WB_DRY_RUN")
        return Settings(
            dry_run=full_dry_run or legacy_dry_run,
            timeout=5.0,
            sign_interval=0.0,
            account_interval=0.0,
            auto_sign=boolean_setting("WB_AUTO_SIGN", True),
            interval_ms=int(raw_ms),
        )
    return Settings(
        dry_run=full_dry_run,
        timeout=bounded_float("WEIBO_TIMEOUT", HTTP_TIMEOUT_DEFAULT, 5.0, 60.0),
        sign_interval=bounded_float("WEIBO_SIGN_INTERVAL", SIGN_INTERVAL_DEFAULT, 0.0, 60.0),
        account_interval=bounded_float(
            "WEIBO_ACCOUNT_INTERVAL", ACCOUNT_INTERVAL_DEFAULT, 0.0, 300.0,
        ),
        auto_sign=True,
        interval_ms=None,
    )


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------


def read_limited(response: Any, limit: int) -> bytes:
    payload = response.read(limit + 1)
    if len(payload) > limit:
        raise TaskError("响应体超过安全大小限制")
    return payload


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http_get(
    url: str,
    *,
    cookie: str,
    params: Optional[dict[str, Any]] = None,
    referer: str = "https://weibo.com/",
    timeout: float,
) -> tuple[int, str]:
    if full_dry_run_requested():
        raise TaskError("预演禁止网络请求")
    if url not in (TOPIC_LIST_URL, CHECKIN_URL, PRIVACY_URL, PROFILE_INFO_URL):
        raise TaskError("拒绝未识别的微博请求地址")
    if params:
        query = urllib.parse.urlencode(params)
        url = f"{url}{'&' if '?' in url else '?'}{query}"
    xsrf = cookie_field(cookie, "XSRF-TOKEN")
    headers = {
        "User-Agent": UA,
        "Cookie": cookie,
        "Referer": referer,
        "X-Requested-With": "XMLHttpRequest",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Connection": "keep-alive",
    }
    if xsrf:
        headers["X-XSRF-TOKEN"] = xsrf
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        opener = urllib.request.build_opener(
            NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context())
        )
        with opener.open(req, timeout=timeout) as resp:
            raw = read_limited(resp, MAX_RESPONSE_BYTES)
            return resp.status, raw.decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        exc.close()
        return exc.code, ""
    except (OSError, http.client.HTTPException) as exc:
        raise TaskError("微博网络请求失败或超时") from exc


def parse_json_body(body: str) -> dict[str, Any]:
    try:
        data = json.loads(body)
    except ValueError as exc:
        raise TaskError("响应不是合法 JSON") from exc
    if not isinstance(data, dict):
        raise TaskError("响应 JSON 根节点不是对象")
    return data


# ---------------------------------------------------------------------------
# Weibo API
# ---------------------------------------------------------------------------


def check_login(cookie: str, timeout: float) -> bool:
    status, body = http_get(PRIVACY_URL, cookie=cookie, timeout=timeout)
    try:
        data = parse_json_body(body)
    except TaskError:
        return False
    privacy = data.get("data")
    return (
        status == 200
        and str(data.get("ok")) != "-100"
        and isinstance(privacy, dict)
        and privacy.get("privacy") is not None
    )


def fetch_profile_identity(cookie: str, timeout: float) -> Optional[str]:
    status, body = http_get(PROFILE_INFO_URL, cookie=cookie, timeout=timeout)
    if status != 200:
        return None
    try:
        data = parse_json_body(body)
    except TaskError:
        return None
    nested = data.get("data")
    user = nested.get("user") if isinstance(nested, dict) else None
    return profile_identity(user, cookie) or profile_identity(data.get("user"), cookie)


def fetch_chaohua_page(
    cookie: str, page: int, timeout: float
) -> tuple[list[dict[str, str]], int, Optional[str]]:
    status, body = http_get(
        TOPIC_LIST_URL,
        cookie=cookie,
        params={"tabid": "231093_-_chaohua", "page": page},
        timeout=timeout,
    )
    if status != 200:
        raise TaskError(f"超话列表 HTTP {status}")
    data = parse_json_body(body)
    if type(data.get("ok")) is not int or data["ok"] != 1:
        raise TaskError("关注超话列表业务校验失败，请检查登录状态或接口变化")
    api_data = data.get("data")
    if not isinstance(api_data, dict):
        raise TaskError("超话列表 data 字段无效")
    items = api_data.get("list")
    if not isinstance(items, list):
        raise TaskError("超话列表 list 字段无效")
    raw_max = api_data.get("max_page")
    if not (
        type(raw_max) is int
        or (isinstance(raw_max, str) and re.fullmatch(r"[0-9]{1,4}", raw_max))
    ):
        raise TaskError("超话列表分页字段无效")
    max_page = int(raw_max)
    if not 0 <= max_page <= MAX_TOPIC_PAGES:
        raise TaskError("超话列表分页超出安全范围")
    collected: list[dict[str, str]] = []
    for item in items:
        oid = item.get("oid") if isinstance(item, dict) else None
        if not isinstance(oid, str) or ":" not in oid:
            raise TaskError("超话列表项目的标识无效")
        if not oid.startswith("1022:"):
            continue
        chaohua_id = oid[5:]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", chaohua_id):
            raise TaskError("超话标识格式异常")
        label = safe_public_text(item.get("topic_name"), cookie)
        collected.append({"id": chaohua_id, "name": label or ""})
    identity = profile_identity(data.get("user"), cookie) or profile_identity(
        api_data.get("user"), cookie
    )
    return collected, max(1, max_page), identity


def fetch_all_chaohua(
    cookie: str, timeout: float, account_index: int, identity: Optional[str]
) -> list[dict[str, str]]:
    collected: list[dict[str, str]] = []
    seen: set[str] = set()
    max_page = 1
    page = 1
    while page <= max_page:
        batch, reported_max, page_identity = fetch_chaohua_page(cookie, page, timeout)
        if page == 1:
            max_page = reported_max
            if not identity and page_identity:
                log(f"账号 {account_index}｜官方账号身份：{page_identity}")
        elif reported_max != max_page:
            raise TaskError("关注超话分页总数变化，请稍后重试")
        log(f"账号 {account_index}｜阶段 3/4 第 {page}/{max_page} 页已校验｜超话 {len(batch)} 项")
        for item in batch:
            if item["id"] in seen:
                continue
            seen.add(item["id"])
            collected.append(item)
        if page >= max_page:
            break
        page += 1
        time.sleep(0.8)
    return collected


def safe_reward(data: dict[str, Any], cookie: str) -> Optional[int]:
    nested = data.get("data")
    alert_title = nested.get("alert_title") if isinstance(nested, dict) else None
    for value in (alert_title, data.get("msg")):
        value = safe_public_text(value, cookie)
        if value:
            match = re.search(r"(?:获得|增加)\s*([0-9]{1,5})\s*(?:点)?(?:经验值|经验)", value)
            if match:
                return int(match[1])
    return None


def sign_chaohua(
    cookie: str, chaohua_id: str, timeout: float
) -> tuple[str, str, Optional[int]]:
    params = {
        "api": CHECKIN_API,
        "id": chaohua_id,
        "location": "page_100808_super_index",
        "__rnd": int(time.time() * 1000),
    }
    status, body = http_get(
        CHECKIN_URL,
        cookie=cookie,
        params=params,
        referer=f"https://weibo.com/p/{chaohua_id}/super_index",
        timeout=timeout,
    )
    if status != 200:
        return "failed", f"签到 HTTP 错误 {status}", None
    try:
        data = parse_json_body(body)
    except TaskError:
        return "failed", "签到响应非 JSON", None
    code = str(data.get("code", ""))
    if code == ALREADY_CODE:
        return "already_complete", "今日已签到", None
    if code in SUCCESS_CODES:
        return "success", f"签到成功（业务码 {code}）", safe_reward(data, cookie)
    if re.fullmatch(r"[0-9]{6}", code) and safe_public_text(code, cookie):
        return "failed", f"签到业务校验失败（业务码 {code}）", None
    return "failed", "签到业务校验失败，未确认签到", None


# ---------------------------------------------------------------------------
# account runner
# ---------------------------------------------------------------------------


OUTCOMES = ("success", "already_complete", "skipped", "failed")
ICONS = ("✅", "☑️", "⏭️", "❌")


def empty_counts() -> dict[str, int]:
    return dict.fromkeys(OUTCOMES, 0)


@dataclass
class AccountResult:
    index: int
    dry_run: bool = False
    task_details: dict[str, dict[str, int]] = field(
        default_factory=lambda: {name: empty_counts() for name in TASKS}
    )
    failures: list[str] = field(default_factory=list)
    active_task: str = LOGIN_TASK
    configuration_error: bool = False
    followed_topics: Optional[int] = None
    reward: Optional[int] = None
    duration: float = 0.0

    def count(self, outcome: str, detail: str = "") -> None:
        self.task_details[self.active_task][outcome] += 1
        if outcome == "failed" and detail and detail not in self.failures:
            if len(self.failures) < 3:
                self.failures.append(detail)

    def finish(self, started: float) -> None:
        for counts in self.task_details.values():
            if not any(counts.values()):
                counts["skipped"] = 1
        self.duration = time.monotonic() - started
        counts = {
            outcome: sum(task[outcome] for task in self.task_details.values())
            for outcome in OUTCOMES
        }
        log(
            f"账号 {self.index} 统计｜总任务 {sum(counts.values())}｜"
            f"{format_counts(counts)}｜耗时 {self.duration:.2f} 秒"
        )

    @property
    def failed(self) -> bool:
        return any(counts["failed"] for counts in self.task_details.values())

    def public_results(self) -> list[str]:
        facts = []
        if self.followed_topics is not None:
            facts.append(f"关注超话 {self.followed_topics} 个")
        if self.reward is not None:
            facts.append(f"已确认签到经验 {self.reward} 点")
        facts.extend(self.failures)
        return facts


def format_counts(counts: dict[str, int]) -> str:
    return (
        f"成功 {counts['success']}｜已完成 {counts['already_complete']}｜"
        f"跳过 {counts['skipped']}｜失败 {counts['failed']}"
    )


@contextlib.contextmanager
def stage(account: int, number: int, name: str):
    started = time.monotonic()
    log(f"账号 {account}｜阶段 {number}/4：{name}")
    try:
        yield
    finally:
        log(f"账号 {account}｜阶段 {number}/4 耗时 {time.monotonic() - started:.2f} 秒")


def run_account(result: AccountResult, account: Account, settings: Settings) -> None:
    index = result.index
    with stage(index, 1, "校验 Cookie 参数"):
        if account.configuration_error:
            result.configuration_error = True
            result.count("failed", account.configuration_error)
            log(f"账号 {index}｜❌ {account.configuration_error}")
            return
        cookie = account.cookie
        label = safe_public_text(account.label, cookie)
        if label:
            log(f"账号 {index}｜备注：{label}")
        if cookie_field(cookie, "SUB") or cookie_field(cookie, "XSRF-TOKEN"):
            log(f"账号 {index}｜✅ Cookie 格式检查通过")
        else:
            log(f"账号 {index}｜⚠️ Cookie 中未检出 SUB/XSRF-TOKEN，继续校验登录态")

    identity = None
    with stage(index, 2, "登录态校验"):
        if settings.dry_run:
            result.count("skipped")
            log(f"账号 {index}｜⏭️ dry-run 跳过真实登录与身份请求")
        else:
            if not check_login(cookie, settings.timeout):
                detail = "Cookie 登录态无效，请重新获取"
                result.count("failed", detail)
                log(f"账号 {index}｜❌ {detail}")
                return
            result.count("success")
            log(f"账号 {index}｜✅ 登录态有效")
            try:
                identity = fetch_profile_identity(cookie, settings.timeout)
            except TaskError:
                log(f"账号 {index}｜⚠️ 官方资料暂不可用，尝试从关注列表读取身份")
            if identity:
                log(f"账号 {index}｜官方账号身份：{identity}")

    result.active_task = TOPIC_TASK
    with stage(index, 3, "拉取关注超话列表"):
        if settings.dry_run:
            topics = [{"id": "dry-run-topic", "name": "预演超话"}]
            result.count("skipped")
            log(f"账号 {index}｜⏭️ dry-run 模拟关注超话 1 个")
        else:
            topics = fetch_all_chaohua(cookie, settings.timeout, index, identity)
            result.followed_topics = len(topics)
            result.count("success")
            log(f"账号 {index}｜✅ 已获取 {len(topics)} 个关注超话")

    result.active_task = SIGN_TASK
    with stage(index, 4, "超话签到"):
        if not topics:
            result.count("skipped")
            log(f"账号 {index}｜⏭️ 当前账号无关注超话，跳过签到")
            return
        if not settings.auto_sign or settings.dry_run:
            result.task_details[SIGN_TASK]["skipped"] += len(topics)
            if settings.auto_sign:
                log(f"账号 {index}｜⏭️ dry-run 模拟签到 {len(topics)} 项")
            else:
                log(f"账号 {index}｜⏭️ 只读模式，跳过签到 {len(topics)} 项")
            return
        for number, topic in enumerate(topics, 1):
            if number > 1:
                delay = (
                    settings.interval_ms / 1000
                    if settings.interval_ms is not None
                    else settings.sign_interval + random.uniform(0.5, 1.0)
                )
                time.sleep(delay)
            try:
                outcome, detail, reward = sign_chaohua(cookie, topic["id"], settings.timeout)
            except TaskError as exc:
                outcome, detail, reward = "failed", str(exc), None
            except Exception:
                outcome, detail, reward = "failed", "签到请求发生意外错误", None
            result.count(outcome, detail)
            if reward is not None:
                result.reward = (result.reward or 0) + reward
                detail += f"｜获得 {reward} 点经验"
            name = f"「{topic['name']}」" if topic["name"] else ""
            icon = ICONS[OUTCOMES.index(outcome)]
            log(f"账号 {index}｜{icon} ({number}/{len(topics)}) {name} {detail}")


# ---------------------------------------------------------------------------
# notification
# ---------------------------------------------------------------------------


def notification_selected() -> tuple[bool, str]:
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower() or "auto"
    if switch in FALSE_VALUES:
        return False, "QINGLONG_NOTIFY 已关闭"
    if switch in TRUE_VALUES:
        return True, "QINGLONG_NOTIFY 已开启"
    if switch != "auto":
        return False, "QINGLONG_NOTIFY 值无效"
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return False, "未配置脚本选择器"
    if not selection.strip():
        return False, "脚本选择列表为空"
    path = Path(__file__).resolve()
    identities = {*SCRIPT_IDENTITIES, path.name}
    ql_dir = os.getenv("QL_DIR")
    roots = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if ql_dir:
        roots.extend((Path(ql_dir) / "scripts", Path(ql_dir) / "data" / "scripts"))
    for root in roots:
        try:
            relative = path.relative_to(root.resolve()).as_posix()
        except ValueError:
            continue
        identities.update((relative, f"scripts/{relative}"))
    selected = any(
        fnmatch.fnmatchcase(identity.lower(), pattern)
        for pattern in re.split(r"[,;\s]+", selection.lower())
        if pattern
        for identity in identities
    )
    return selected, "当前脚本未被选择"


def load_qlapi_sender() -> Optional[Callable[..., Any]]:
    for api in (globals().get("QLAPI"), getattr(builtins, "QLAPI", None)):
        sender = getattr(api, "systemNotify", None)
        if callable(sender):
            return sender
    for module_name in ("qinglong", "QLAPI"):
        try:
            module = importlib.import_module(module_name)
        except Exception:
            continue
        sender = getattr(getattr(module, "QLAPI", module), "systemNotify", None)
        if callable(sender):
            return sender
    return None


def notification_dirs() -> list[Path]:
    paths = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    ql_dir = os.getenv("QL_DIR", "").strip()
    if ql_dir:
        paths.extend((Path(ql_dir) / "scripts", Path(ql_dir) / "data" / "scripts"))
    notify_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if notify_dir:
        paths.insert(0, Path(notify_dir))
    return paths


def load_notify_sender() -> Optional[Callable[[str, str], Any]]:
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
        if callable(sender):
            return sender
    except Exception:
        pass
    for directory in notification_dirs():
        path = directory / "notify.py"
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("qinglong_local_notify", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                return sender
        except Exception:
            continue
    return None


def send_legacy_notification(body: str) -> Optional[bool]:
    node = shutil.which("node")
    if not node:
        return None
    for directory in notification_dirs():
        helper = directory / "sendNotify.js"
        if not helper.is_file():
            continue
        command = (
            "Promise.resolve().then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3]))"
            ".then(value => { if (value === false) process.exitCode = 1; }, () => { process.exitCode = 1; });"
        )
        environment = {name: value for name, value in os.environ.items() if name not in COOKIE_NAMES}
        result = subprocess.run(
            [node, "-e", command, str(helper.resolve()), TASK_NAME, body],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=environment, timeout=15,
        )
        return result.returncode == 0
    return None


def call_qlapi(sender: Callable[..., Any], body: str) -> Any:
    payload = {"title": TASK_NAME, "content": body}
    try:
        signature = inspect.signature(sender)
    except (TypeError, ValueError):
        return sender(payload)
    mapping_call = (((payload,), {}),)
    named_calls = (((), payload), ((TASK_NAME, body), {}))
    parameters = signature.parameters
    options = named_calls + mapping_call if "title" in parameters else mapping_call + named_calls
    for args, kwargs in options:
        try:
            signature.bind(*args, **kwargs)
        except TypeError:
            continue
        return sender(*args, **kwargs)
    raise TypeError("不支持的通知参数格式")


async def wait_for_notification(delivery):
    return await asyncio.wait_for(delivery, timeout=15)


def send_notification(body: str, *, dry_run: bool) -> str:
    try:
        selected, reason = notification_selected()
        if not selected:
            log(f"通知｜⏭️ {reason}")
            return "skipped"
        if dry_run:
            log("通知｜⏭️ dry-run 仅生成摘要，未调用通知接口")
            return "dry-run-simulated"
        with open(os.devnull, "w", encoding="utf-8") as quiet:
            with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
                sender = load_qlapi_sender()
                if sender is not None:
                    delivery = call_qlapi(sender, body)
                else:
                    sender = load_notify_sender()
                    delivery = sender(TASK_NAME, body) if sender is not None else send_legacy_notification(body)
                    if sender is None and delivery is None:
                        return "unavailable"
                if inspect.isawaitable(delivery):
                    delivery = asyncio.run(wait_for_notification(delivery))
                if delivery is False or (
                    isinstance(delivery, dict)
                    and ("code" in delivery and str(delivery["code"]) not in {"0", "200"})
                ):
                    raise TaskError("通知接口返回失败")
        log("通知｜✅ 已发送脱敏任务总结")
        return "sent"
    except (Exception, SystemExit, KeyboardInterrupt):
        log("通知｜⚠️ 投递失败，保留业务退出码")
        return "failed"


# ---------------------------------------------------------------------------
# Final reporting and entry point
# ---------------------------------------------------------------------------


def emit_final(
    started_wall: str,
    started_mono: float,
    mode: str,
    account_count: int,
    results: list[AccountResult],
    configuration_error: Optional[str] = None,
    interrupted: bool = False,
) -> int:
    failed = sum(item.failed for item in results)
    success = sum(not item.failed and not item.dry_run for item in results)
    skipped = account_count - success - failed
    details = {name: empty_counts() for name in TASKS}
    legacy = empty_counts()
    for item in results:
        for name in TASKS:
            for outcome in OUTCOMES:
                details[name][outcome] += item.task_details[name][outcome]
        upstream_failures = (
            item.task_details[LOGIN_TASK]["failed"] + item.task_details[TOPIC_TASK]["failed"]
        )
        if upstream_failures:
            legacy["failed"] += upstream_failures
        else:
            for outcome in OUTCOMES:
                legacy[outcome] += item.task_details[SIGN_TASK][outcome]

    if interrupted:
        business_exit, final_status = 130, "interrupted"
    elif configuration_error or (results and all(item.configuration_error for item in results)):
        business_exit, final_status = 2, "configuration-error"
    elif failed:
        business_exit = 1
        final_status = "partial-failure" if failed < account_count else "failure"
    else:
        business_exit = 0
        final_status = "dry-run" if mode == "dry-run" else "success"

    account_line = f"账号总数 {account_count}｜成功 {success}｜跳过 {skipped}｜失败 {failed}"
    mode_label = "断网预演" if mode == "dry-run" else "正式执行"
    status_label = {
        "success": "已核验成功",
        "dry-run": "预演完成",
        "configuration-error": "配置错误",
        "partial-failure": "部分账号失败",
        "failure": "账号任务失败",
        "interrupted": "任务已中断",
    }[final_status]
    summary_lines = [account_line, f"模式：{mode_label}｜最终状态：{status_label}"]
    summary_lines.extend(f"{name}｜{format_counts(details[name])}" for name in TASKS)
    account_details = []
    if configuration_error:
        summary_lines.append(f"配置错误：{configuration_error}")
    for item in results:
        facts = item.public_results()
        if facts:
            summary_lines.append(f"账号 {item.index}｜" + "｜".join(facts))
        record = {"account": item.index, "mode": "dry-run" if item.dry_run else "live",
                  "task_details": item.task_details}
        if item.followed_topics is not None:
            record["followedTopics"] = item.followed_topics
        if item.reward is not None:
            record["confirmedExperience"] = item.reward
        if item.failures:
            record["failureReasons"] = item.failures
        account_details.append(record)

    notify_status = (
        "skipped" if interrupted else send_notification("\n".join(summary_lines), dry_run=mode == "dry-run")
    )
    if notify_status == "unavailable":
        log("通知｜⚠️ 青龙通知接口、notify.py 与 sendNotify.js 均不可用，保留业务退出码")
    finished = now_text()
    duration = time.monotonic() - started_mono

    print("=" * 56)
    log(f"任务统计｜{account_line}")
    for name in TASKS:
        log(f"{name}｜{format_counts(details[name])}")
    log(f"总耗时｜{duration:.2f} 秒")
    log(f"开始时间｜{started_wall}")
    log(f"完成时间｜{finished}")
    log(f"通知状态｜{notify_status}")
    icon = "❌" if business_exit else "⏭️" if mode == "dry-run" else "✅"
    log(f"最终状态｜{icon} {status_label}（{final_status}）")
    print("=" * 56)
    if business_exit == 0 and mode == "dry-run":
        print("DRY_RUN_OK", flush=True)
    summary = {
        "task": CATALOG_ID,
        "name": TASK_NAME,
        "mode": mode,
        "accounts": {
            "total": account_count, "success": success, "failed": failed, "skipped": skipped,
        },
        "tasks": {
            "total": sum(legacy.values()),
            "success": legacy["success"],
            "alreadyComplete": legacy["already_complete"],
            "skipped": legacy["skipped"],
            "failed": legacy["failed"],
        },
        "task_details": details,
        "account_details": account_details,
        "status": final_status,
        "notification": notify_status,
        "startedAt": started_wall,
        "finishedAt": finished,
        "durationSeconds": round(duration, 3),
        "exitCode": business_exit,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    return business_exit


def main() -> int:
    started_mono = time.monotonic()
    started_wall = now_text()
    print("=" * 56)
    print(f"{TASK_NAME}｜维护版", flush=True)
    print("=" * 56)
    log(f"开始时间｜{started_wall}")
    accounts = load_accounts()
    full_dry_run = full_dry_run_requested()
    legacy_dry_run = os.getenv("WB_DRY_RUN", "").strip().lower() in TRUE_VALUES
    only_legacy_accounts = bool(accounts) and all(account.legacy for account in accounts)
    mode = "dry-run" if full_dry_run or (only_legacy_accounts and legacy_dry_run) else "live"
    log(f"运行模式｜{mode}")
    log(f"账号数量｜{len(accounts)}")
    try:
        for name in DRY_RUN_NAMES:
            boolean_setting(name)
        if not accounts:
            raise ValueError("未配置 WEIBO_COOKIE（兼容 WEIBO_COOKIES、WB_COOKIE），每行应填写一个账号")
    except ValueError as exc:
        log(f"❌ 配置错误：{exc}")
        return emit_final(started_wall, started_mono, mode, len(accounts), [], str(exc))

    group_settings = {}
    for legacy in dict.fromkeys(account.legacy for account in accounts):
        try:
            group_settings[legacy] = load_settings(legacy=legacy, full_dry_run=full_dry_run)
        except ValueError as exc:
            group_settings[legacy] = exc

    results: list[AccountResult] = []
    try:
        for position, account in enumerate(accounts):
            print("-" * 56)
            started = time.monotonic()
            settings = group_settings[account.legacy]
            result = AccountResult(account.index)
            try:
                if isinstance(settings, ValueError):
                    result.configuration_error = True
                    result.count("failed", str(settings))
                    log(f"账号 {account.index}｜❌ 配置错误：{settings}")
                else:
                    result.dry_run = settings.dry_run
                    run_account(result, account, settings)
            except TaskError as exc:
                detail = f"{result.active_task}失败：{exc}"
                result.count("failed", detail)
                log(f"账号 {account.index}｜❌ {detail}")
            except Exception:
                detail = f"{result.active_task}发生意外错误"
                result.count("failed", detail)
                log(f"账号 {account.index}｜❌ {detail}")
            except KeyboardInterrupt:
                result.count("failed", "任务已中断")
                raise
            finally:
                result.finish(started)
                results.append(result)
            if (isinstance(settings, Settings) and not settings.dry_run and settings.account_interval
                    and position + 1 < len(accounts) and accounts[position + 1].legacy == account.legacy):
                log(f"⏱️ 等待 {settings.account_interval:g} 秒后处理下一账号")
                time.sleep(settings.account_interval)
    except KeyboardInterrupt:
        return emit_final(started_wall, started_mono, mode, len(accounts), results, interrupted=True)
    return emit_final(started_wall, started_mono, mode, len(accounts), results)


if __name__ == "__main__":
    raise SystemExit(main())
