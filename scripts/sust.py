#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 陕科大易班健康打卡
# cron: 21 7 * * *
# qinglong-notification-tasks: 校验配置,获取会话,晨检,午检,日检
# SPDX-License-Identifier: MIT
#
# 改编自 refloor/SUST_autocheck_public 的 SUST.py
# https://github.com/refloor/SUST_autocheck_public
# 上游许可：MIT License
#
# Copyright © 2021 N0I0C0K nick131410@gmail.com
# Copyright (C) 2026 Qinglong maintenance adapters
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
"""陕西科技大学易班健康打卡（晨检 / 午检 / 日检）。

上游功能盘点（refloor/SUST_autocheck_public SUST.py / Simple_autoCheck.py）：
- 用信息上报页「复制链接」取得的 URL 换取 PHPSESSID；
- 按表单编号提交晨检(24)、午检(25)、日检(13)；
- 体温随机 36.1–36.5，健康相关选项按上游固定值填写；
- 支持自定义定位字符串，未填写时上游默认校园附近地址；
- 多账号存放于 data.json；可选邮箱通知；可选百度逆地理；
- Simple_autoCheck 在约 07:12 晨检、12:17 午检循环调度。

维护覆盖：maintainedFeatureCoverage 为空，无已发布同应用脚本，新建独立维护版。
本版改为青龙环境变量、标准库 HTTP、断网预演、脱敏通知与规范日志；
移除 data.json / EmailSender、硬编码百度密钥与默认校园定位副作用；
定位须由用户显式配置；晨检/午检/日检用任务开关按计划分别启用。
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
import importlib
import importlib.util
import inspect
import io
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from http.cookiejar import CookieJar
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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


TITLE = "陕科大易班健康打卡"
CATALOG_ID = "b52945e977794f59"
SCRIPT_NAMES = ("candidate.py", "SUST.py", "sust_autocheck.py")
TASKS = ("校验配置", "获取会话", "晨检", "午检", "日检")
ACCOUNTS_ENV = "SUST_ACCOUNTS"
URL_ENV = "SUST_URL"
DRY_RUN_ENV = "SUST_DRY_RUN"
TASK_ENV = "SUST_TASK"
LOCATION_ENV = "SUST_LOCATION"
TIMEOUT = 15
MAX_RESPONSE_BYTES = 1024 * 1024
HOST_PREFIX = "http://yiban.sust.edu.cn/v4/public/index.php"
USER_AGENT = (
    "Mozilla/5.0 (Linux; Android 12; Mobile) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
)
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ICONS = {
    "success": "✅",
    "already_complete": "☑️",
    "skipped": "⏭️",
    "failed": "❌",
}
STATUS_LABELS = {
    "success": "成功",
    "already_complete": "已完成",
    "skipped": "跳过",
    "failed": "失败",
}
TASK_ALIASES = {
    "morning": "晨检",
    "晨检": "晨检",
    "24": "晨检",
    "noon": "午检",
    "午检": "午检",
    "25": "午检",
    "day": "日检",
    "日检": "日检",
    "13": "日检",
}
TASK_CODES = {
    "晨检": 24,
    "午检": 25,
    "日检": 13,
}


class TaskError(Exception):
    """可安全展示的业务错误。"""


@dataclass
class Outcome:
    status: str
    detail: str


@dataclass
class Account:
    url: str
    name: str = ""
    location: str = ""


@dataclass
class AccountResult:
    outcomes: Dict[str, Outcome] = field(default_factory=dict)
    display_name: str = ""
    config_error: bool = False


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def stamp() -> str:
    return datetime.now().strftime("%H:%M:%S")


def log(message: str) -> None:
    print(f"[{stamp()}] {message}", flush=True)


def env_flag(name: str, default: str = "0") -> Tuple[bool, bool]:
    raw = os.getenv(name, default)
    value = (raw or "").strip().lower()
    if value in TRUE_VALUES:
        return True, False
    if value in FALSE_VALUES or value == "":
        return False, False
    return True, True


def empty_counts() -> Dict[str, int]:
    return {key: 0 for key in STATUS_LABELS}


def tally(statuses: List[str]) -> Dict[str, int]:
    counts = empty_counts()
    for status in statuses:
        counts[status] = counts.get(status, 0) + 1
    return counts


def statistics_text(counts: Dict[str, int]) -> str:
    parts = []
    for key, label in STATUS_LABELS.items():
        parts.append(f"{ICONS[key]} {label}：{counts.get(key, 0)}")
    return " · ".join(parts)


def stage(index: int, total: int, name: str, outcome: Outcome, started: float) -> None:
    elapsed = time.monotonic() - started
    print(
        f"[{stamp()}] [{index}/{total}] {ICONS[outcome.status]} {name} · "
        f"{outcome.detail} · {elapsed:.2f} 秒",
        flush=True,
    )


def normalize_location(value: str) -> str:
    text = (value or "").strip()
    if not text:
        return ""
    # 上游表单使用「省+市+区+…+&」；允许用户填写普通地址并补全结尾。
    if "+" not in text and "省" in text:
        text = text.replace(" ", "+")
    if not text.endswith("&"):
        text = text + "+&" if not text.endswith("+") else text + "&"
    return text


def validate_url(url: str) -> str:
    text = (url or "").strip()
    if not text:
        raise TaskError("缺少信息上报链接")
    if not text.startswith(HOST_PREFIX):
        raise TaskError("链接须来自陕科大易班信息上报页复制链接")
    if len(text) < 80:
        raise TaskError("信息上报链接过短，请重新复制完整链接")
    if not text.isprintable():
        raise TaskError("信息上报链接包含不可打印字符")
    return text


def parse_selected_tasks(raw: Optional[str]) -> List[str]:
    text = (raw or "morning").strip()
    if not text:
        text = "morning"
    selected: List[str] = []
    for part in re.split(r"[,，;\s]+", text):
        if not part:
            continue
        key = part.strip().lower() if part.strip().isdigit() else part.strip()
        mapped = TASK_ALIASES.get(key) or TASK_ALIASES.get(part.strip())
        if mapped is None:
            raise TaskError(f"{TASK_ENV} 无法识别：{part}")
        if mapped not in selected:
            selected.append(mapped)
    if not selected:
        raise TaskError(f"请配置有效的 {TASK_ENV}")
    return selected


def account_from_mapping(data: Dict[str, Any], default_location: str) -> Account:
    url = str(data.get("url") or data.get("link") or "").strip()
    name = str(data.get("name") or data.get("nickname") or "").strip()
    location = str(data.get("location") or data.get("address") or "").strip() or default_location
    account = Account(url=validate_url(url), name=name, location=normalize_location(location))
    if not account.location:
        raise TaskError("须提供本人真实定位字符串（账号行/JSON 的 location 或 SUST_LOCATION）")
    return account


def parse_account_line(line: str, default_location: str) -> Account:
    text = line.strip()
    if not text:
        raise TaskError("账号行为空")
    if text.startswith("{"):
        try:
            payload = json.loads(text)
        except (ValueError, RecursionError) as exc:
            raise TaskError("账号 JSON 无法解析") from exc
        if not isinstance(payload, dict):
            raise TaskError("账号 JSON 须为对象")
        return account_from_mapping(payload, default_location)

    match = re.search(r"https?://\S+", text)
    if match:
        url = match.group(0).rstrip("，,;")
        prefix = text[: match.start()].strip().strip("|#,;")
        name = ""
        location = default_location
        if prefix:
            # 仅按第一个分隔符切开显示名，其余视为定位，避免破坏凭据 URL。
            for sep in ("|", "#", ","):
                if sep in prefix:
                    name, _, rest = prefix.partition(sep)
                    name = name.strip()
                    if rest.strip():
                        location = rest.strip()
                    break
            else:
                name = prefix
        account = Account(
            url=validate_url(url),
            name=name,
            location=normalize_location(location),
        )
        if not account.location:
            raise TaskError("须提供本人真实定位字符串（账号行/JSON 的 location 或 SUST_LOCATION）")
        return account

    raise TaskError("账号行须包含陕科大易班信息上报完整链接，或使用 JSON")


def load_accounts() -> List[Account]:
    default_location = normalize_location(os.getenv(LOCATION_ENV) or "")
    accounts: List[Account] = []
    raw = os.getenv(ACCOUNTS_ENV)
    if raw is not None and raw.strip():
        for line in raw.replace("\r\n", "\n").split("\n"):
            if not line.strip():
                continue
            accounts.append(parse_account_line(line, default_location))
        return accounts

    url = (os.getenv(URL_ENV) or "").strip()
    if url:
        accounts.append(
            account_from_mapping(
                {
                    "url": url,
                    "name": (os.getenv("SUST_NAME") or "").strip(),
                    "location": default_location,
                },
                default_location,
            )
        )
    return accounts


def build_form_fields(code: int, location: str) -> List[Tuple[str, str]]:
    temperature = f"36.{random.randint(1, 5)}"
    if code == 24:
        return [
            ("24[0][0][name]", "form[24][field_1588749561_2922][]"),
            ("24[0][0][value]", temperature),
            ("24[0][1][name]", "form[24][field_1588749738_1026][]"),
            ("24[0][1][value]", location),
            ("24[0][2][name]", "form[24][field_1588749759_6865][]"),
            ("24[0][2][value]", "是"),
            ("24[0][3][name]", "form[24][field_1588749842_2715][]"),
            ("24[0][3][value]", "否"),
            ("24[0][4][name]", "form[24][field_1588749886_2103][]"),
            ("24[0][4][value]", "1"),
        ]
    if code == 25:
        return [
            ("25[0][0][name]", "form[25][field_1588750276_2934][]"),
            ("25[0][0][value]", temperature),
            ("25[0][1][name]", "form[25][field_1588750304_5363][]"),
            ("25[0][1][value]", location),
            ("25[0][2][name]", "form[25][field_1588750323_2500][]"),
            ("25[0][2][value]", "是"),
            ("25[0][3][name]", "form[25][field_1588750343_3510][]"),
            ("25[0][3][value]", "否"),
            ("25[0][4][name]", "form[25][field_1588750363_5268][]"),
            ("25[0][4][value]", "1"),
        ]
    if code == 13:
        return [
            ("13[0][0][name]", "form[13][field_1587635120_1722][]"),
            ("13[0][0][value]", temperature),
            ("13[0][1][name]", "form[13][field_1587635142_8919][]"),
            ("13[0][1][value]", "正常"),
            ("13[0][2][name]", "form[13][field_1587635252_7450][]"),
            ("13[0][2][value]", location),
            ("13[0][3][name]", "form[13][field_1587635509_7740][]"),
            ("13[0][3][value]", "否"),
            ("13[0][4][name]", "form[13][field_1587998920_6988][]"),
            ("13[0][4][value]", "0"),
            ("13[0][5][name]", "form[13][field_1587998777_8524][]"),
            ("13[0][5][value]", "否"),
            ("13[0][6][name]", "form[13][field_1587635441_3730][]"),
            ("13[0][6][value]", "0"),
        ]
    raise TaskError(f"不支持的表单编号 {code}")


def submit_url_for(code: int) -> str:
    if code == 13:
        return "http://yiban.sust.edu.cn/v4/public/index.php/Index/formflow/add.html?desgin_id=13&list_id=9"
    return (
        "http://yiban.sust.edu.cn/v4/public/index.php/Index/formflow/add.html"
        f"?desgin_id={code}&list_id=12"
    )


def extract_display_name(html: str) -> str:
    text = html or ""
    patterns = (
        r"姓名[：:]\s*([^\s<>\"']{1,32})",
        r"同学[：:]\s*([^\s<>\"']{1,32})",
        r"用户[：:]\s*([^\s<>\"']{1,32})",
    )
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            name = match.group(1).strip()
            if name and name.isprintable() and "http" not in name.lower():
                return name
    # 兼容上游 addurl 的截取思路，但不输出原始页面。
    marker = text.rfind("：")
    if marker >= 0 and len(text) - marker > 30:
        candidate = text[marker + 1 : len(text) - 29].strip()
        candidate = re.sub(r"<[^>]+>", "", candidate).strip()
        if 1 <= len(candidate) <= 32 and candidate.isprintable() and "http" not in candidate.lower():
            return candidate
    return ""


class SustClient:
    def __init__(self, account: Account):
        self.account = account
        self.cookie_jar = CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookie_jar),
            urllib.request.ProxyHandler({}),
        )
        self.display_name = account.name.strip()
        self.session_id = ""

    def _open(
        self,
        url: str,
        *,
        data: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None,
        method: Optional[str] = None,
    ) -> Tuple[bytes, Dict[str, str]]:
        req_headers = {
            "User-Agent": USER_AGENT,
            "Accept": "*/*",
            "Connection": "keep-alive",
        }
        if headers:
            req_headers.update(headers)
        request = urllib.request.Request(url=url, data=data, headers=req_headers, method=method)
        try:
            with self.opener.open(request, timeout=TIMEOUT) as response:
                payload = response.read(MAX_RESPONSE_BYTES + 1)
                response_headers = {k.lower(): v for k, v in response.headers.items()}
        except urllib.error.HTTPError as exc:
            code = exc.code
            if exc.fp is not None:
                exc.close()
            raise TaskError(f"服务端拒绝请求（HTTP {code}）") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise TaskError("请求未取得响应或已超时") from None
        if len(payload) > MAX_RESPONSE_BYTES:
            raise TaskError("响应超过大小限制")
        return payload, response_headers

    def _php_session(self) -> str:
        for cookie in self.cookie_jar:
            if cookie.name == "PHPSESSID" and cookie.value:
                return cookie.value
        return self.session_id

    def fetch_session(self) -> Outcome:
        last_error = "未能获取会话"
        for attempt in range(1, 4):
            try:
                body, headers = self._open(self.account.url, method="GET")
            except TaskError as exc:
                last_error = str(exc)
                log(f"获取会话第 {attempt}/3 次失败")
                continue
            set_cookie = headers.get("set-cookie") or headers.get("Set-Cookie") or ""
            session = ""
            match = re.search(r"PHPSESSID=([^;,\s]+)", set_cookie)
            if match:
                session = match.group(1).strip()
            if not session:
                session = self._php_session()
            if not session:
                last_error = "响应未包含有效会话"
                continue
            self.session_id = session
            html = body.decode("utf-8", errors="replace")
            extracted = extract_display_name(html)
            if extracted:
                self.display_name = extracted
                log(f"官方账号身份 {extracted}")
            elif self.display_name:
                log(f"使用配置显示名 {self.display_name}")
            return Outcome("success", "已获取上报会话")
        raise TaskError(last_error)

    def submit_check(self, task_name: str) -> Outcome:
        code = TASK_CODES[task_name]
        session = self._php_session()
        if not session:
            raise TaskError("缺少有效会话，无法提交")
        fields = build_form_fields(code, self.account.location)
        body = urllib.parse.urlencode(fields, doseq=True).encode("utf-8")
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Requested-With": "XMLHttpRequest",
            "Cookie": f"PHPSESSID={session}; client=android",
        }
        last_error = "打卡提交失败"
        for attempt in range(1, 4):
            try:
                raw, _ = self._open(
                    submit_url_for(code),
                    data=body,
                    headers=headers,
                    method="POST",
                )
            except TaskError as exc:
                last_error = str(exc)
                log(f"{task_name}第 {attempt}/3 次请求失败")
                continue
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError, RecursionError):
                last_error = "打卡响应无法解析"
                continue
            if not isinstance(payload, dict) or "code" not in payload:
                last_error = "打卡响应缺少业务码"
                continue
            business = payload.get("code")
            message = str(payload.get("msg") or payload.get("message") or "").strip()
            safe_message = message if message and len(message) <= 80 and "http" not in message.lower() else ""
            if business in (0, 1, "0", "1"):
                detail = f"{task_name}成功"
                if safe_message:
                    detail = f"{detail}，{safe_message}"
                if business in (0, "0") and any(
                    token in (safe_message or "") for token in ("已", "重复", "已经")
                ):
                    return Outcome("already_complete", safe_message or f"{task_name}已完成")
                return Outcome("success", detail)
            last_error = safe_message or f"{task_name}业务码未通过"
        raise TaskError(last_error)


def run_account(account: Account, dry_run: bool, selected: List[str]) -> AccountResult:
    result = AccountResult(display_name=account.name)
    client = SustClient(account)
    total_stages = len(TASKS)

    started = time.monotonic()
    if dry_run:
        config = Outcome("skipped", f"断网预演，参数校验通过，计划任务：{'/'.join(selected)}")
    else:
        config = Outcome("success", f"定位已配置，计划任务：{'/'.join(selected)}")
    stage(1, total_stages, TASKS[0], config, started)
    result.outcomes[TASKS[0]] = config

    started = time.monotonic()
    if dry_run:
        session = Outcome("skipped", "断网预演，未请求会话")
    else:
        try:
            session = client.fetch_session()
        except TaskError as exc:
            session = Outcome("failed", str(exc))
        except Exception:
            session = Outcome("failed", "获取会话异常")
    stage(2, total_stages, TASKS[1], session, started)
    result.outcomes[TASKS[1]] = session
    if client.display_name:
        result.display_name = client.display_name

    for task_name in ("晨检", "午检", "日检"):
        started = time.monotonic()
        if task_name not in selected:
            outcome = Outcome("skipped", f"未启用{task_name}")
        elif dry_run:
            outcome = Outcome("skipped", f"断网预演，未提交{task_name}")
        elif session.status != "success":
            outcome = Outcome("failed", "会话未就绪，未提交")
        else:
            try:
                outcome = client.submit_check(task_name)
            except TaskError as exc:
                outcome = Outcome("failed", str(exc))
            except Exception:
                outcome = Outcome("failed", f"{task_name}提交异常")
        stage(TASKS.index(task_name) + 1, total_stages, task_name, outcome, started)
        result.outcomes[task_name] = outcome

    if client.display_name:
        result.display_name = client.display_name
    return result


def notify_targets() -> List[str]:
    path = Path(__file__).resolve()
    names = {CATALOG_ID, path.name, *SCRIPT_NAMES}
    for parent in path.parents:
        if parent.name == "scripts":
            relative = path.relative_to(parent).as_posix()
            names.update({relative, f"scripts/{relative}"})
            break
    return list(names)


def notify_allowed() -> bool:
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in FALSE_VALUES:
        return False
    if switch != "auto" and switch not in TRUE_VALUES:
        return False
    selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is None:
        return switch in TRUE_VALUES
    if not selectors.strip():
        return False
    names = notify_targets()
    for selector in re.split(r"[,;\s]+", selectors):
        if not selector:
            continue
        if selector == "*" or any(fnmatch.fnmatchcase(name, selector) for name in names):
            return True
    return False


def panel_notify():
    panel = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    if panel is None:
        for module_name in ("QLAPI", "qlapi"):
            try:
                module = importlib.import_module(module_name)
            except (Exception, SystemExit):
                continue
            panel = getattr(module, "QLAPI", module)
            if callable(getattr(panel, "systemNotify", None)):
                break
    return getattr(panel, "systemNotify", None) if panel is not None else None


def fallback_notify():
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
        if callable(sender):
            return sender
    except (Exception, SystemExit):
        pass
    locations = [Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")]
    configured = os.getenv("QINGLONG_NOTIFY_DIR")
    if configured:
        locations.insert(0, Path(configured) / "notify.py")
    for path in locations:
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("_qinglong_notify", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                return sender
        except (Exception, SystemExit):
            continue
    return None


def send_notification(title: str, body: str) -> str:
    sender = panel_notify()
    if not callable(sender):
        sender = fallback_notify()
    if not callable(sender):
        return "通知接口不可用"
    result = sender(title, body)
    if inspect.isawaitable(result):
        result = asyncio.run(asyncio.wait_for(result, TIMEOUT))
    if result is False or (
        isinstance(result, dict)
        and (result.get("success") is False or result.get("code") not in {None, 0, 200, "0", "200"})
    ):
        return "通知发送失败"
    return "已调用通知接口"


def notification_status(body: str, dry_run: bool) -> str:
    if dry_run:
        return "断网预演，未发送"
    if not notify_allowed():
        return "未启用或未列入通知名单"
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return send_notification(TITLE, body)
    except (Exception, SystemExit):
        return "通知发送失败"


def account_status(result: AccountResult) -> str:
    statuses = [result.outcomes[name].status for name in TASKS]
    if "failed" in statuses:
        return "failed"
    if all(status == "skipped" for status in statuses):
        return "skipped"
    if all(status in {"success", "already_complete", "skipped"} for status in statuses):
        if any(status == "success" for status in statuses):
            return "success"
        if any(status == "already_complete" for status in statuses):
            return "already_complete"
        return "skipped"
    return "failed"


def main() -> int:
    started = time.monotonic()
    print(f"==== {TITLE} 开始 ====", flush=True)
    print(f"开始时间：{now_text()}", flush=True)
    dry_run, invalid_dry = env_flag(DRY_RUN_ENV, "0")
    print(f"运行模式：{'断网预演' if dry_run else '正式运行'}", flush=True)

    config_error = ""
    accounts: List[Account] = []
    selected: List[str] = ["晨检"]
    try:
        if invalid_dry:
            raise TaskError(f"{DRY_RUN_ENV} 开关值无效")
        selected = parse_selected_tasks(os.getenv(TASK_ENV))
        accounts = load_accounts()
        if not accounts:
            raise TaskError(f"请配置 {ACCOUNTS_ENV}，每行一个账号")
    except TaskError as exc:
        config_error = str(exc)
        log(f"{ICONS['failed']} {config_error}")

    print(f"账号数量：{len(accounts)}", flush=True)
    results: List[AccountResult] = []

    if not accounts:
        log(f"{ICONS['failed']} 无账号可执行")
        task_details = {name: empty_counts() for name in TASKS}
        for name in TASKS:
            task_details[name]["failed"] = 1 if config_error else 0
    else:
        total = len(accounts)
        for index, account in enumerate(accounts, 1):
            account_started = time.monotonic()
            print(f"==== 账号 {index}/{total} 开始 ====", flush=True)
            if config_error:
                result = AccountResult(config_error=True)
                for name in TASKS:
                    outcome = Outcome("failed", config_error)
                    stage(TASKS.index(name) + 1, len(TASKS), name, outcome, account_started)
                    result.outcomes[name] = outcome
            else:
                try:
                    result = run_account(account, dry_run, selected)
                except TaskError as exc:
                    result = AccountResult(config_error=True)
                    for name in TASKS:
                        outcome = Outcome("failed", str(exc))
                        stage(TASKS.index(name) + 1, len(TASKS), name, outcome, account_started)
                        result.outcomes[name] = outcome
            counts = tally([result.outcomes[name].status for name in TASKS])
            identity = result.display_name or f"账号{index}"
            print(
                f"账号 {index}（{identity}）统计 · 总任务：{len(TASKS)} · {statistics_text(counts)}"
                f" · 耗时 {time.monotonic() - account_started:.2f} 秒",
                flush=True,
            )
            print(f"==== 账号 {index}/{total} 完成 ====", flush=True)
            results.append(result)
            if index % 10 == 0 or index == total:
                print(
                    f"[{stamp()}] 账号进度：{index}/{total}（{index / total:.0%}）",
                    flush=True,
                )
        task_details = {
            name: tally([result.outcomes[name].status for result in results]) for name in TASKS
        }

    task_total = sum(sum(counts.values()) for counts in task_details.values())
    account_counts = tally([account_status(result) for result in results]) if results else empty_counts()
    if not results and config_error:
        account_counts = empty_counts()
        account_counts["failed"] = 0
    account_total = len(accounts)
    failed_accounts = account_counts["failed"]
    if config_error or account_total == 0:
        final_status = "配置错误"
        summary_status = "configuration-error"
    elif failed_accounts:
        final_status = "部分失败" if failed_accounts < account_total else "失败"
        summary_status = "partial-failure" if failed_accounts < account_total else "failure"
    elif dry_run:
        final_status = "断网预演"
        summary_status = "dry-run"
    else:
        final_status = "成功"
        summary_status = "success"

    body_lines = [
        f"账号统计 · 总数：{account_total} · {statistics_text(account_counts)}",
        f"任务统计 · 总数：{task_total}",
        f"启用任务：{'/'.join(selected)}",
    ]
    for name in TASKS:
        counts = task_details[name]
        body_lines.append(f"{name} · {statistics_text(counts)}")
        for index, result in enumerate(results, 1):
            outcome = result.outcomes[name]
            if outcome.status == "skipped" and dry_run:
                continue
            if outcome.status == "skipped" and name in {"晨检", "午检", "日检"} and name not in selected:
                continue
            body_lines.append(f"账号 {index} {STATUS_LABELS[outcome.status]}，{outcome.detail}")
    if config_error:
        body_lines.append(f"配置错误：{config_error}")
    body_lines.append(f"最终状态：{final_status}")
    footer, _ = random_text(dry_run=dry_run)
    notify_body = "\n".join(body_lines + [footer])
    notice = notification_status(notify_body, dry_run=dry_run)

    print("📊 === 汇总统计 ===", flush=True)
    print(f"任务统计 · 总数：{task_total}", flush=True)
    for name in TASKS:
        print(f"  {name} · {statistics_text(task_details[name])}", flush=True)
    print(f"账号统计 · 总数：{account_total}", flush=True)
    print(f"  {statistics_text(account_counts)}", flush=True)
    print(f"总耗时：{time.monotonic() - started:.2f} 秒", flush=True)
    print(f"完成时间：{now_text()}", flush=True)
    print(f"最终状态：{final_status}", flush=True)
    print(f"通知状态：{notice}", flush=True)

    summary = {
        "status": summary_status,
        "dry_run": dry_run,
        "accounts": {
            "total": account_total,
            "success": account_counts["success"],
            "already_complete": account_counts["already_complete"],
            "skipped": account_counts["skipped"],
            "failed": account_counts["failed"],
        },
        "task_details": task_details,
        "notification": notice,
    }
    if config_error:
        summary["configuration_error"] = config_error
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)

    if summary_status in {"success", "dry-run"}:
        return 0
    return 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
