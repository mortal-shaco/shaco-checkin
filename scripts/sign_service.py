#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 对分易课堂签到监听
# cron: */5 7-22 * * 1-5
# qinglong-notification-tasks: 登录校验,进入课程,监听签到
# SPDX-License-Identifier: MIT
#
# 来源：Mafeixxn/duifene-sign windows/sign_service.py（及相关 windows/api_client.py）
# 仓库：https://github.com/Mafeixxn/duifene-sign.git
# 分支：main
# 提交：ac4e92c4ee7ed819640ac8076728aa1122e16b58
#
# MIT License
#
# Copyright (c) 2025 Mafeixxn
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
"""对分易（duifene.com）课堂签到监听 — 青龙独立维护版。

功能盘点（主源 sign_service.py + 相关 api_client.py / app.py）：
- 账号密码或微信 OAuth 链接登录；校验登录态
- 进入指定课程页，按班级 ID 轮询签到活动
- 支持签到码、二维码、定位三类签到；倒计时降至阈值后提交
- 移除桌面 Tkinter 常驻、本地 duifenyi.ini Cookie 落盘与 plyer 通知
- 增加多账号环境变量、DUIFENE_DRY_RUN 断网预演、超时、青龙通知与 TASK_SUMMARY

DUIFENE_ACCOUNTS（必填）：每个非空行一个账号。
  格式：凭据|CourseID|TClassID[|课程名][|提前秒数]
  凭据为「用户名#密码」或包含 code= 的微信 OAuth 链接；仅在首个 | 处拆分凭据与后续字段。
DUIFENE_MONITOR_SECONDS（可选）：单账号监听窗口秒数，默认 90，范围 15..600。
DUIFENE_COUNTDOWN（可选）：全局默认提前签到秒数，默认 10；账号行末字段可覆盖。
DUIFENE_ENABLE_LOCATION（可选）：1 时允许定位签到（默认开启，与上游一致）；0 跳过定位类活动。
DUIFENE_TIMEOUT（可选）：单次 HTTPS 超时秒数，默认 15，范围 5..60。
DUIFENE_DRY_RUN=1：完全断网预演，只校验配置。
"""

from __future__ import annotations

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
import http.client
import http.cookiejar
import importlib
import importlib.util
import inspect
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlencode, urlparse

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


TITLE = "对分易课堂签到监听"
CATALOG_ID = "337afb2884f5f0ae"
TASKS = ("登录校验", "进入课程", "监听签到")
HOST = "https://www.duifene.com"
UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 "
    "MicroMessenger/8.0.40(0x1800282a) NetType/WIFI Language/zh_CN"
)
DEFAULT_TIMEOUT = 15
DEFAULT_MONITOR = 90
DEFAULT_COUNTDOWN = 10
MAX_BYTES = 1024 * 1024
POLL_INTERVAL = 1.0
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off", ""}
STATUS = {
    "success": ("✅", "成功"),
    "already_complete": ("☑️", "已完成"),
    "skipped": ("⏭️", "跳过"),
    "failed": ("❌", "失败"),
}
TYPE_NAMES = {"1": "签到码", "2": "二维码", "3": "定位"}
WECHAT_CODE_RE = re.compile(r"^[A-Za-z0-9_-]{32}$")
HIDDEN_VALUE_RE = re.compile(
    r"""(?:id\s*=\s*["'](?P<id1>[^"']+)["'][^>]*?\bvalue\s*=\s*["'](?P<val1>[^"']*)["']"""
    r"""|value\s*=\s*["'](?P<val2>[^"']*)["'][^>]*?\bid\s*=\s*["'](?P<id2>[^"']+)["'])""",
    re.I | re.S,
)
DIV_OK_RE = re.compile(
    r"""id\s*=\s*["']DivOK["'][^>]*>(?P<body>.*?)</div>""",
    re.I | re.S,
)


class SafeError(Exception):
    """脱敏业务错误。"""


class Outcome:
    __slots__ = ("state", "detail")

    def __init__(self, state: str, detail: str) -> None:
        self.state = state
        self.detail = detail

    def as_dict(self) -> Dict[str, str]:
        return {"state": self.state, "detail": self.detail}


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def env_flag(name: str, default: str = "0") -> bool:
    return env(name, default).lower() in TRUE_VALUES


def clock_full() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def clock_hms() -> str:
    return datetime.now().strftime("%H:%M:%S")


def log(message: str) -> None:
    print(f"[{clock_hms()}] {message}", flush=True)


def stage(number: int, state: str, detail: str, started: float) -> None:
    icon, _label = STATUS.get(state, STATUS["failed"])
    log(f"阶段{number} {icon} {detail}（{time.monotonic() - started:.2f}秒）")


def compact(value: Any, limit: int = 120) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:limit]


def resolve_int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = env(name)
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise SafeError(f"{name} 须为整数") from exc
    if value < minimum or value > maximum:
        raise SafeError(f"{name} 须在 {minimum} 到 {maximum} 之间")
    return value


def hidden_value(html: str, element_id: str) -> str:
    for match in HIDDEN_VALUE_RE.finditer(html or ""):
        found_id = match.group("id1") or match.group("id2") or ""
        if found_id == element_id:
            return (match.group("val1") or match.group("val2") or "").strip()
    return ""


def extract_wechat_code(link: str) -> str:
    try:
        values = parse_qs(urlparse(link).query).get("code", [])
    except Exception:
        return ""
    if len(values) != 1:
        return ""
    code = values[0].strip()
    return code if WECHAT_CODE_RE.fullmatch(code) else ""


def parse_credential(raw: str) -> Dict[str, str]:
    text = raw.strip()
    if not text:
        raise SafeError("账号凭据为空")
    if "code=" in text.lower() or "open.weixin.qq.com" in text.lower() or text.lower().startswith("http"):
        if not extract_wechat_code(text):
            raise SafeError("微信链接无效或缺少 32 位 code 参数")
        return {"kind": "wechat", "link": text, "username": "", "password": ""}
    if "#" not in text:
        raise SafeError("凭据须为 用户名#密码 或含 code= 的微信 OAuth 链接")
    username, password = text.split("#", 1)
    username = username.strip()
    password = password.strip()
    if not username or not password:
        raise SafeError("用户名或密码为空")
    return {"kind": "password", "link": "", "username": username, "password": password}


def parse_account_line(line: str, default_countdown: int) -> Dict[str, Any]:
    text = line.strip()
    if "|" not in text:
        raise SafeError("账号行须为 凭据|CourseID|TClassID[|课程名][|提前秒数]")
    credential_raw, rest = text.split("|", 1)
    parts = [part.strip() for part in rest.split("|")]
    if len(parts) < 2:
        raise SafeError("账号行缺少 CourseID 或 TClassID")
    course_id = parts[0]
    class_id = parts[1]
    if not course_id or not class_id:
        raise SafeError("CourseID 与 TClassID 均不能为空")
    class_name = ""
    countdown = default_countdown
    extras = parts[2:]
    if extras:
        if len(extras) == 1:
            if extras[0].isdigit():
                countdown = int(extras[0])
            else:
                class_name = extras[0]
        else:
            class_name = extras[0]
            if extras[1].isdigit():
                countdown = int(extras[1])
            else:
                raise SafeError("提前秒数须为非负整数")
    if countdown < 0:
        raise SafeError("提前秒数须为非负整数")
    credential = parse_credential(credential_raw)
    return {
        **credential,
        "course_id": course_id,
        "class_id": class_id,
        "class_name": class_name or f"课程{course_id}",
        "countdown": countdown,
    }


def load_accounts(default_countdown: int) -> List[Dict[str, Any]]:
    raw = env("DUIFENE_ACCOUNTS")
    if not raw:
        raise SafeError("未配置 DUIFENE_ACCOUNTS；请按每行 凭据|CourseID|TClassID 填写")
    accounts: List[Dict[str, Any]] = []
    for line in raw.splitlines():
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        accounts.append(parse_account_line(text, default_countdown))
    if not accounts:
        raise SafeError("DUIFENE_ACCOUNTS 没有有效账号行")
    return accounts


class DuifeneClient:
    def __init__(self, timeout: float) -> None:
        self.timeout = timeout
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar),
            urllib.request.ProxyHandler({}),
        )

    def request(
        self,
        url: str,
        method: str = "GET",
        data: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, str]:
        base = {
            "User-Agent": UA,
            "Accept": "*/*",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Connection": "keep-alive",
        }
        if headers:
            base.update(headers)
        req = urllib.request.Request(url, data=data, headers=base, method=method)
        try:
            with self.opener.open(req, timeout=self.timeout) as response:
                status = getattr(response, "status", 200) or 200
                raw = response.read(MAX_BYTES + 1)
        except urllib.error.HTTPError as error:
            status = error.code
            try:
                raw = error.read(MAX_BYTES + 1)
            except Exception:
                raw = b""
            finally:
                error.close()
        except Exception as exc:
            raise SafeError("网络、超时或连接失败") from exc
        if len(raw) > MAX_BYTES:
            raise SafeError("响应超过大小限制")
        return status, raw.decode("utf-8", errors="replace")

    def _post(self, url: str, form: Dict[str, Any], extra: Optional[Dict[str, str]] = None) -> Tuple[int, str]:
        headers = {
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        }
        if extra:
            headers.update(extra)
        body = urlencode({key: "" if value is None else str(value) for key, value in form.items()}).encode("utf-8")
        return self.request(url, "POST", body, headers)

    def _get(self, url: str, extra: Optional[Dict[str, str]] = None) -> Tuple[int, str]:
        return self.request(url, "GET", None, extra)

    @staticmethod
    def _safe_json(text: str) -> Any:
        try:
            return json.loads(text)
        except Exception:
            return {}

    def login_by_password(self, username: str, password: str) -> str:
        self.jar.clear()
        self._get(HOST)
        status, text = self._post(
            f"{HOST}/AppCode/LoginInfo.ashx",
            {"action": "loginmb", "loginname": username, "password": password},
            {"Referer": f"{HOST}/AppGate.aspx"},
        )
        if status != 200:
            raise SafeError(f"登录请求失败（HTTP {status}）")
        payload = self._safe_json(text)
        msg = compact(payload.get("msgbox", "未知错误"), 80) if isinstance(payload, dict) else "未知错误"
        if msg != "登录成功":
            raise SafeError(f"登录失败：{msg}")
        return msg

    def login_by_wechat_link(self, link: str) -> str:
        code = extract_wechat_code(link)
        if not code:
            raise SafeError("微信链接无效，未找到授权码")
        self.jar.clear()
        query = urlencode({"authtype": "1", "code": code, "state": "1"})
        status, _text = self._get(f"{HOST}/P.aspx?{query}")
        if status != 200:
            raise SafeError(f"微信登录请求失败（HTTP {status}）")
        if not self.check_login():
            raise SafeError("微信链接登录失败，请确认链接未过期")
        return "微信链接登录成功"

    def check_login(self) -> bool:
        status, text = self._post(
            f"{HOST}/AppCode/LoginInfo.ashx",
            {"Action": "checklogin"},
            {
                "Referer": f"{HOST}/_UserCenter/PC/CenterStudent.aspx",
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            },
        )
        payload = self._safe_json(text)
        return status == 200 and isinstance(payload, dict) and str(payload.get("msg")) == "1"

    def get_student_id(self) -> str:
        status, text = self._get(f"{HOST}/_UserCenter/MB/index.aspx")
        if status != 200:
            return ""
        return hidden_value(text, "hidUID")

    def enter_course(self, course_id: str) -> bool:
        headers = {"Referer": f"{HOST}/_UserCenter/MB/index.aspx"}
        status, text = self._get(
            f"{HOST}/_UserCenter/MB/Module.aspx?{urlencode({'data': course_id})}",
            headers,
        )
        return status == 200 and course_id in text

    def check_sign_activity(self, class_id: str) -> Optional[Dict[str, Any]]:
        query = urlencode(
            {
                "classid": class_id,
                "temps": "0",
                "checktype": "1",
                "isrefresh": "0",
                "timeinterval": "0",
                "roomid": "0",
                "match": "",
            }
        )
        status, text = self._get(f"{HOST}/_CheckIn/MB/TeachCheckIn.aspx?{query}")
        if status != 200 or "HFChecktype" not in text:
            return None
        raw_ids = hidden_value(text, "HFClassID")
        class_ids = [item.strip() for item in raw_ids.split(",") if item.strip()] if raw_ids else []
        activity = {
            "type": hidden_value(text, "HFChecktype"),
            "checkin_id": hidden_value(text, "HFCheckInID"),
            "class_ids": class_ids,
            "seconds": hidden_value(text, "HFSeconds"),
            "code": hidden_value(text, "HFCheckCodeKey"),
            "longitude": hidden_value(text, "HFRoomLongitude"),
            "latitude": hidden_value(text, "HFRoomLatitude"),
        }
        return activity if activity["type"] else None

    def do_code_signin(self, checkin_code: str) -> str:
        sid = self.get_student_id()
        if not sid:
            raise SafeError("未能读取学生公开 UID")
        status, text = self._post(
            f"{HOST}/_CheckIn/CheckIn.ashx",
            {"action": "studentcheckin", "studentid": sid, "checkincode": checkin_code},
            {"Referer": f"{HOST}/_CheckIn/MB/CheckInStudent.aspx?moduleid=16&pasd="},
        )
        if status != 200:
            return f"签到码签到失败，状态码: {status}"
        payload = self._safe_json(text)
        return compact(payload.get("msgbox", "未知响应"), 80) if isinstance(payload, dict) else "未知响应"

    def do_qrcode_signin(self, state: str) -> str:
        status, text = self._get(f"{HOST}/_CheckIn/MB/QrCodeCheckOK.aspx?{urlencode({'state': state})}")
        if status != 200:
            return f"二维码签到失败，状态码: {status}"
        match = DIV_OK_RE.search(text or "")
        if not match:
            return "非微信链接登录，二维码无法签到"
        body = compact(re.sub(r"<[^>]+>", "", match.group("body")), 80)
        if "签到成功" in body:
            return "签到成功！"
        return body or "二维码签到结果未知"

    def do_location_signin(self, longitude: str, latitude: str) -> str:
        lng = round(float(longitude) + random.uniform(-0.000089, 0.000089), 8)
        lat = round(float(latitude) + random.uniform(-0.000089, 0.000089), 8)
        sid = self.get_student_id()
        if not sid:
            raise SafeError("未能读取学生公开 UID")
        status, text = self._post(
            f"{HOST}/_CheckIn/CheckInRoomHandler.ashx",
            {"action": "signin", "sid": sid, "longitude": lng, "latitude": lat},
            {"Referer": f"{HOST}/_CheckIn/MB/CheckInStudent.aspx?moduleid=16&pasd="},
        )
        if status != 200:
            return f"定位签到失败，状态码: {status}"
        payload = self._safe_json(text)
        return compact(payload.get("msgbox", "未知响应"), 80) if isinstance(payload, dict) else "未知响应"


def try_sign(
    client: DuifeneClient,
    activity: Dict[str, Any],
    class_id: str,
    countdown: int,
    enable_location: bool,
) -> Optional[Tuple[str, str]]:
    checkin_id = str(activity.get("checkin_id") or "").strip()
    class_ids = [str(value).strip() for value in activity.get("class_ids", [])]
    if not checkin_id:
        return None
    if str(class_id).strip() not in class_ids:
        return None
    try:
        seconds = int(activity.get("seconds", ""))
    except (TypeError, ValueError):
        return None
    if seconds > countdown:
        return None
    check_type = str(activity.get("type") or "")
    if check_type == "1":
        code = str(activity.get("code") or "").strip()
        if not code:
            raise SafeError("签到码活动缺少签到码")
        msg = client.do_code_signin(code)
    elif check_type == "2":
        msg = client.do_qrcode_signin(checkin_id)
    elif check_type == "3":
        if not enable_location:
            return ("skipped", "检测到定位签到，但 DUIFENE_ENABLE_LOCATION 已关闭")
        lng = activity.get("longitude", "")
        lat = activity.get("latitude", "")
        try:
            float(lng)
            float(lat)
        except (TypeError, ValueError) as exc:
            raise SafeError("定位签到缺少有效经纬度") from exc
        msg = client.do_location_signin(str(lng), str(lat))
    else:
        return None
    type_name = TYPE_NAMES.get(check_type, "未知")
    if "成功" in msg:
        return ("success", f"{type_name}签到成功：{msg}")
    if "已签" in msg or "重复" in msg:
        return ("already_complete", f"{type_name}签到已完成：{msg}")
    raise SafeError(f"{type_name}签到失败：{msg}")


def monitor_and_sign(
    client: DuifeneClient,
    account: Dict[str, Any],
    monitor_seconds: int,
    enable_location: bool,
) -> Outcome:
    class_id = account["class_id"]
    course_id = account["course_id"]
    countdown = int(account["countdown"])
    deadline = time.monotonic() + monitor_seconds
    checked: set[str] = set()
    last_refresh = time.monotonic()
    polls = 0
    while time.monotonic() < deadline:
        polls += 1
        if time.monotonic() - last_refresh >= 600:
            if client.enter_course(course_id):
                checked.clear()
                last_refresh = time.monotonic()
                log("监听会话已自动刷新")
            else:
                last_refresh = time.monotonic()
                log("⚠️ 自动刷新进入课程失败，继续使用当前会话")
        if not client.check_login():
            raise SafeError("登录状态已失效，请重新登录")
        activity = client.check_sign_activity(class_id)
        if activity is None:
            if polls % 30 == 0:
                log(f"监控中…未检测到签到活动（已轮询 {polls} 次）")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(POLL_INTERVAL, remaining))
            continue
        checkin_id = str(activity.get("checkin_id") or "").strip()
        if checkin_id and checkin_id in checked:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(POLL_INTERVAL, remaining))
            continue
        result = try_sign(client, activity, class_id, countdown, enable_location)
        if result is None:
            try:
                seconds = int(activity.get("seconds", "0"))
            except (TypeError, ValueError):
                seconds = -1
            if seconds > countdown:
                type_name = TYPE_NAMES.get(str(activity.get("type") or ""), "未知")
                log(f"{type_name}签到倒计时 {seconds} 秒，等待阈值 {countdown} 秒")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(POLL_INTERVAL, remaining))
            continue
        state, detail = result
        if checkin_id:
            checked.add(checkin_id)
        return Outcome(state, detail)
    return Outcome(
        "skipped",
        f"监听窗口 {monitor_seconds} 秒结束，未提交签到（轮询 {polls} 次）",
    )


def run_account(
    number: int,
    total: int,
    account: Dict[str, Any],
    timeout: float,
    monitor_seconds: int,
    enable_location: bool,
    dry_run: bool,
) -> List[Outcome]:
    print(f"==== 账号 {number}/{total} 开始 ====")
    account_started = time.monotonic()
    outcomes: List[Outcome] = []
    identity = account["username"] or account["class_name"]

    started = time.monotonic()
    if dry_run:
        detail = (
            f"断网预演：凭据类型={account['kind']}；"
            f"课程={account['class_name']}；CourseID/TClassID 已配置；"
            f"提前 {account['countdown']} 秒；监听 {monitor_seconds} 秒"
        )
        stage(1, "skipped", "登录校验跳过，" + detail, started)
        outcomes.append(Outcome("skipped", detail))
        started = time.monotonic()
        stage(2, "skipped", "进入课程跳过，断网预演", started)
        outcomes.append(Outcome("skipped", "断网预演：不请求进入课程"))
        started = time.monotonic()
        stage(3, "skipped", "监听签到跳过，断网预演", started)
        outcomes.append(Outcome("skipped", "断网预演：不轮询签到活动"))
        print(
            f"账号 {number} 统计 · 总任务：{len(TASKS)} · "
            f"{statistics(count_states(item.state for item in outcomes))} · "
            f"耗时 {time.monotonic() - account_started:.2f} 秒"
        )
        print(f"==== 账号 {number}/{total} 完成 ====")
        return outcomes

    client = DuifeneClient(timeout)
    try:
        if account["kind"] == "wechat":
            msg = client.login_by_wechat_link(account["link"])
        else:
            msg = client.login_by_password(account["username"], account["password"])
        sid = client.get_student_id()
        if sid:
            identity = sid
            print(f"账号身份：公开 UID {sid}")
        detail = f"{msg}；公开身份：{identity}"
        stage(1, "success", detail, started)
        outcomes.append(Outcome("success", detail))
    except SafeError as error:
        detail = f"登录校验失败，{error}"
        stage(1, "failed", detail, started)
        outcomes.append(Outcome("failed", detail))
        for task in TASKS[1:]:
            outcomes.append(Outcome("skipped", f"{task}跳过，因登录失败"))
            log(f"⏭️ {task}跳过，因登录失败")
        print(
            f"账号 {number} 统计 · 总任务：{len(TASKS)} · "
            f"{statistics(count_states(item.state for item in outcomes))} · "
            f"耗时 {time.monotonic() - account_started:.2f} 秒"
        )
        print(f"==== 账号 {number}/{total} 完成 ====")
        return outcomes

    started = time.monotonic()
    try:
        if not client.enter_course(account["course_id"]):
            raise SafeError("进入课程页面失败，请重新登录或核对 CourseID")
        detail = f"已进入【{account['class_name']}】（TClassID:{account['class_id']}）"
        stage(2, "success", detail, started)
        outcomes.append(Outcome("success", detail))
    except SafeError as error:
        detail = f"进入课程失败，{error}"
        stage(2, "failed", detail, started)
        outcomes.append(Outcome("failed", detail))
        outcomes.append(Outcome("skipped", "监听签到跳过，因进入课程失败"))
        log("⏭️ 监听签到跳过，因进入课程失败")
        print(
            f"账号 {number} 统计 · 总任务：{len(TASKS)} · "
            f"{statistics(count_states(item.state for item in outcomes))} · "
            f"耗时 {time.monotonic() - account_started:.2f} 秒"
        )
        print(f"==== 账号 {number}/{total} 完成 ====")
        return outcomes

    started = time.monotonic()
    try:
        result = monitor_and_sign(client, account, monitor_seconds, enable_location)
        stage(3, result.state, result.detail, started)
        outcomes.append(result)
    except SafeError as error:
        detail = f"监听签到失败，{error}"
        stage(3, "failed", detail, started)
        outcomes.append(Outcome("failed", detail))

    print(
        f"账号 {number} 统计 · 总任务：{len(TASKS)} · "
        f"{statistics(count_states(item.state for item in outcomes))} · "
        f"耗时 {time.monotonic() - account_started:.2f} 秒"
    )
    print(f"==== 账号 {number}/{total} 完成 ====")
    return outcomes


def notification_enabled() -> bool:
    switch = env("QINGLONG_NOTIFY", "auto").lower() or "auto"
    if switch in TRUE_VALUES:
        return True
    if switch in FALSE_VALUES or switch != "auto":
        return False
    path = Path(__file__).resolve()
    identities = {
        CATALOG_ID,
        path.name,
        "duifene_sign.py",
        "candidate.py",
        "scripts/duifene_sign.py",
    }
    for directory in path.parents:
        if directory.name == "scripts":
            identities.add(path.relative_to(directory.parent).as_posix())
            break
    filters = re.split(r"[,;\s]+", env("QINGLONG_NOTIFY_SCRIPTS").lower())
    return any(
        fnmatchcase(value.lower(), selector[2:] if selector.startswith("./") else selector)
        for selector in filters
        if selector
        for value in identities
    )


def api_sender(api: Any):
    for owner in (api, getattr(api, "QLAPI", None)):
        sender = getattr(owner, "systemNotify", None)
        if callable(sender):
            return sender
    return None


def find_notifier():
    sender = api_sender(globals().get("QLAPI", getattr(builtins, "QLAPI", None)))
    if sender:
        return sender
    for module_name in ("QLAPI", "notify"):
        try:
            module = importlib.import_module(module_name)
            sender = api_sender(module) if module_name == "QLAPI" else getattr(module, "send", None)
        except (Exception, SystemExit):
            continue
        if callable(sender):
            return sender
    folders = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    custom_dir = env("QINGLONG_NOTIFY_DIR")
    if custom_dir:
        folders.insert(0, Path(custom_dir).expanduser())
    for directory in folders:
        path = directory / "notify.py"
        if not path.is_file():
            continue
        sys.path.insert(0, str(directory))
        try:
            spec = importlib.util.spec_from_file_location("_duifene_panel_notify", path)
            module = importlib.util.module_from_spec(spec)
            assert spec and spec.loader
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
        except (Exception, SystemExit):
            continue
        finally:
            sys.path.pop(0)
        if callable(sender):
            return sender
    return None


async def wait_notification(result):
    return await asyncio.wait_for(result, timeout=20)


def notify_summary(body: str, dry_run: bool) -> str:
    if dry_run:
        return "断网预演，未发送"
    if not notification_enabled():
        return "未启用"
    try:
        with open(os.devnull, "w", encoding="utf-8") as quiet:
            with redirect_stdout(quiet), redirect_stderr(quiet):
                sender = find_notifier()
                if sender is None:
                    return "入口不可用"
                result = sender(TITLE, body)
                if inspect.isawaitable(result):
                    result = asyncio.run(wait_notification(result))
                if result is False or isinstance(result, dict) and result.get("success") is False:
                    return "发送失败"
    except (Exception, SystemExit):
        return "发送失败"
    return "已调用青龙通知入口"


def count_states(states) -> Dict[str, int]:
    counts = dict.fromkeys(STATUS, 0)
    for state in states:
        if state in counts:
            counts[state] += 1
    return counts


def account_state(outcomes: List[Outcome]) -> str:
    states = {item.state for item in outcomes}
    for state in ("failed", "already_complete", "success", "skipped"):
        if state in states:
            return state
    return "failed"


def statistics(counts: Dict[str, int]) -> str:
    return " · ".join(f"{icon} {label}：{counts[state]}" for state, (icon, label) in STATUS.items())


def report(
    started: float,
    dry_run: bool,
    rows: List[List[Outcome]],
    config_error: str,
) -> int:
    task_details = {
        task: count_states(outcomes[index].state for outcomes in rows if len(outcomes) > index)
        for index, task in enumerate(TASKS)
    }
    task_counts = {state: sum(counts[state] for counts in task_details.values()) for state in STATUS}
    account_counts = count_states(account_state(outcomes) for outcomes in rows) if rows else dict.fromkeys(STATUS, 0)
    failed = bool(config_error or account_counts["failed"])
    if config_error:
        final_status = "配置错误"
    elif failed:
        final_status = "部分失败" if rows and account_counts["failed"] < len(rows) else "失败"
    elif dry_run:
        final_status = "断网预演"
    else:
        final_status = "成功"

    account_line = f"账号统计 · 总数：{len(rows)}"
    task_line = f"任务统计 · 总数：{sum(task_counts.values())}"
    body = [f"{account_line} · {statistics(account_counts)}"]
    for index, (task, counts) in enumerate(task_details.items()):
        body.append(f"{task} · {statistics(counts)}")
        for number, outcomes in enumerate(rows, 1):
            if index < len(outcomes):
                body.append(f"账号 {number} {outcomes[index].detail}")
    if config_error:
        body.append(config_error)
    body.append(f"最终状态：{final_status}")
    try:
        footer, _ = random_text(dry_run=dry_run)
    except http.client.HTTPException:
        footer, _ = random_text(dry_run=True)
    body.append(footer)
    notification = notify_summary("\n".join(body), dry_run)

    print("📊 === 汇总统计 ===")
    print(task_line)
    for state, (icon, label) in STATUS.items():
        print(f"  {icon} {label}：{task_counts[state]}")
    print(account_line)
    for state, (icon, label) in STATUS.items():
        print(f"  {icon} {label}：{account_counts[state]}")
    print(f"总耗时：{time.monotonic() - started:.2f} 秒")
    print(f"完成时间：{clock_full()}")
    print(f"最终状态：{final_status}")
    print(f"通知状态：{notification}")
    summary = {
        "task": TITLE,
        "mode": "dry-run" if dry_run else "live",
        "status": final_status,
        "account_total": len(rows),
        "success": account_counts["success"],
        "already_complete": account_counts["already_complete"],
        "skipped": account_counts["skipped"],
        "failed": account_counts["failed"] + (1 if config_error and not rows else 0),
        "task_details": task_details,
        "notification": notification,
        "exitCode": int(failed or bool(config_error)),
    }
    if config_error:
        summary["configuration_error"] = config_error
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(footer)
    return int(failed or bool(config_error))


def main() -> int:
    started = time.monotonic()
    print(f"==== {TITLE} 开始 ====")
    print(f"开始时间：{clock_full()}")
    dry_value = env("DUIFENE_DRY_RUN", "0").lower()
    invalid_dry = dry_value not in TRUE_VALUES | FALSE_VALUES
    dry_run = invalid_dry or dry_value in TRUE_VALUES
    print(f"运行模式：{'断网预演' if dry_run else '真实执行'}")

    config_error = ""
    accounts: List[Dict[str, Any]] = []
    timeout = float(DEFAULT_TIMEOUT)
    monitor_seconds = DEFAULT_MONITOR
    enable_location = True
    try:
        if invalid_dry:
            raise SafeError("DUIFENE_DRY_RUN 开关值无效")
        timeout = float(resolve_int("DUIFENE_TIMEOUT", DEFAULT_TIMEOUT, 5, 60))
        monitor_seconds = resolve_int("DUIFENE_MONITOR_SECONDS", DEFAULT_MONITOR, 15, 600)
        default_countdown = resolve_int("DUIFENE_COUNTDOWN", DEFAULT_COUNTDOWN, 0, 600)
        location_raw = env("DUIFENE_ENABLE_LOCATION", "1").lower()
        if location_raw not in TRUE_VALUES | FALSE_VALUES:
            raise SafeError("DUIFENE_ENABLE_LOCATION 开关值无效")
        enable_location = location_raw in TRUE_VALUES
        accounts = load_accounts(default_countdown)
    except SafeError as error:
        config_error = str(error)
        log(f"阶段0 ❌ {config_error}")

    print(f"账号数量：{len(accounts)}")
    rows: List[List[Outcome]] = []
    if config_error:
        return report(started, dry_run, rows, config_error)

    for number, account in enumerate(accounts, 1):
        rows.append(
            run_account(
                number,
                len(accounts),
                account,
                timeout,
                monitor_seconds,
                enable_location,
                dry_run,
            )
        )
        if number % 10 == 0 or number == len(accounts):
            print(
                f"[{clock_hms()}] 账号进度：{number}/{len(accounts)}"
                f"（{number / len(accounts):.0%}）"
            )
        if not dry_run and number != len(accounts):
            time.sleep(1)
    return report(started, dry_run, rows, config_error)


if __name__ == "__main__":
    raise SystemExit(main())
