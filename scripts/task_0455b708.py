#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 江西校园防疫健康签到
# cron: 40 0,9,18 * * *
# qinglong-notification-tasks: 登录核验,签到状态,健康签到
# SPDX-License-Identifier: GPL-3.0-only
#
# 改编自 XYZliang/AutoZFBXiaoYuanFangYiSign 的 sign.py
# https://github.com/XYZliang/AutoZFBXiaoYuanFangYiSign
# 上游许可：GNU General Public License v3.0
#
# Copyright (C) 2021-2022 XYZliang
# Copyright (C) 2026 Qinglong maintenance adapters
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""江西高校支付宝校园防疫健康签到。

上游功能盘点（XYZliang/AutoZFBXiaoYuanFangYiSign sign.py）：
- 用学号与高校代码免密登录 fxgl.jx.edu.cn，校验“学生签到”页；
- 查询当日是否已签，读取历史定位与姓名；
- 按历史定位或手动经纬度提交健康签到（含随机轻微偏移）；
- 通过百度逆地理接口补全省市区；多学号共用配置文件；
- Server酱 / PushDeer 推送；本地 cookie 与日志落盘；云函数入口。

维护覆盖：maintainedFeatureCoverage 为空，无已发布同功能脚本，新建独立维护版。
本版改为青龙环境变量、内存 Cookie、标准库 HTTP、断网预演、脱敏通知与规范日志；
移除配置文件、硬编码百度密钥、关闭 SSL 校验、外网对时/IP 探测、Server酱/PushDeer
以及本地 cookie/日志落盘。正式签到写入仍需本人真实位置信息。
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
import http.cookiejar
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


TITLE = "江西校园防疫健康签到"
CATALOG_ID = "0455b7082ca95f73"
SCRIPT_NAMES = ("candidate.py", "sign.py", "jxfy_sign.py")
TASKS = ("登录核验", "签到状态", "健康签到")
ACCOUNTS_ENV = "JXFY_ACCOUNTS"
DRY_RUN_ENV = "JXFY_DRY_RUN"
TIMEOUT = 15
MAX_RESPONSE_BYTES = 1024 * 1024
BASE_HOST = "https://fxgl.jx.edu.cn"
USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 "
    "MicroMessenger/8.0.13 NetType/WIFI Language/zh_CN"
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


class TaskError(Exception):
    """可安全展示的业务错误。"""


@dataclass
class Outcome:
    status: str
    detail: str


@dataclass
class Account:
    student_id: str
    school_id: str
    identity: int = 0
    sfby: int = 1
    sign_type: int = 0
    lng: Optional[float] = None
    lat: Optional[float] = None
    address: str = ""
    province: str = ""
    city: str = ""
    district: str = ""
    baidu_ak: str = ""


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


def parse_bool_int(value: Any, default: int, name: str) -> int:
    if value is None or value == "":
        return default
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise TaskError(f"{name} 须为整数") from exc
    if number not in (0, 1):
        raise TaskError(f"{name} 仅支持 0 或 1")
    return number


def parse_float(value: Any, name: str) -> float:
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise TaskError(f"{name} 须为有效数字") from exc
    return number


def parse_region_from_address(address: str) -> Tuple[str, str, str, str]:
    text = address.strip()
    if not text:
        return "", "", "", ""
    province = ""
    city = ""
    district = ""
    rest = text
    province_match = re.match(
        r"^(.*??(?:省|自治区|特别行政区)|(?:北京|天津|上海|重庆)市)",
        rest,
    )
    if province_match:
        province = province_match.group(1)
        rest = rest[len(province) :]
    city_match = re.match(r"^(.*?市|.*?自治州|.*?地区|.*?盟)", rest)
    if city_match:
        city = city_match.group(1)
        rest = rest[len(city) :]
    district_match = re.match(r"^(.*?[区县市旗])", rest)
    if district_match:
        district = district_match.group(1)
        rest = rest[len(district) :]
    return province, city, district, rest.strip() or text


def account_from_mapping(data: Dict[str, Any], defaults: Dict[str, Any]) -> Account:
    student_id = str(
        data.get("studentId")
        or data.get("student_id")
        or data.get("yourID")
        or data.get("id")
        or ""
    ).strip()
    school_id = str(
        data.get("schoolId") or data.get("school_id") or data.get("schoolID") or ""
    ).strip()
    if not student_id or not school_id:
        raise TaskError("账号 JSON 须包含 studentId 与 schoolId")
    if not student_id.isprintable() or not school_id.isprintable():
        raise TaskError("学号或高校代码包含不可打印字符")
    identity = parse_bool_int(data.get("identity", defaults["identity"]), defaults["identity"], "identity")
    sfby = parse_bool_int(data.get("sfby", defaults["sfby"]), defaults["sfby"], "sfby")
    sign_type = parse_bool_int(
        data.get("signType", data.get("sign_type", defaults["sign_type"])),
        defaults["sign_type"],
        "signType",
    )
    account = Account(
        student_id=student_id,
        school_id=school_id,
        identity=identity,
        sfby=sfby,
        sign_type=sign_type,
        baidu_ak=str(data.get("baiduAk") or data.get("baidu_ak") or defaults["baidu_ak"] or "").strip(),
    )
    if sign_type == 1:
        lng = data.get("lng", defaults.get("lng"))
        lat = data.get("lat", defaults.get("lat"))
        address = str(data.get("address") or data.get("zddlwz") or defaults.get("address") or "").strip()
        province = str(data.get("province") or defaults.get("province") or "").strip()
        city = str(data.get("city") or defaults.get("city") or "").strip()
        district = str(data.get("district") or defaults.get("district") or "").strip()
        if lng is None or lat is None or not address:
            raise TaskError("手动定位模式须提供 lng、lat 与 address")
        account.lng = parse_float(lng, "lng")
        account.lat = parse_float(lat, "lat")
        if account.lng == 0 or account.lat == 0:
            raise TaskError("手动定位经纬度无效")
        account.address = address
        if not (province and city and district):
            p, c, d, _ = parse_region_from_address(address)
            province = province or p
            city = city or c
            district = district or d
        if not (province and city and district) and not account.baidu_ak:
            raise TaskError("手动定位须提供省市区，或配置百度地图 AK")
        account.province = province
        account.city = city
        account.district = district
    return account


def parse_account_line(line: str, defaults: Dict[str, Any]) -> Account:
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
        return account_from_mapping(payload, defaults)

    # 仅在第一个 # 处切开学号，其余字段再按 # 解析，避免把地址中的特殊字符当作账号分隔。
    student_id, sep, rest = text.partition("#")
    if not sep:
        raise TaskError("账号行须使用 # 分隔学号与高校代码，或填写 JSON")
    student_id = student_id.strip()
    parts = [part.strip() for part in rest.split("#")]
    if not parts or not parts[0]:
        raise TaskError("缺少高校代码")
    school_id = parts[0]
    if not student_id or not school_id:
        raise TaskError("学号与高校代码不能为空")
    if not student_id.isprintable() or not school_id.isprintable():
        raise TaskError("学号或高校代码包含不可打印字符")
    mapping: Dict[str, Any] = {
        "studentId": student_id,
        "schoolId": school_id,
        "identity": parts[1] if len(parts) > 1 and parts[1] != "" else defaults["identity"],
        "sfby": parts[2] if len(parts) > 2 and parts[2] != "" else defaults["sfby"],
        "signType": parts[3] if len(parts) > 3 and parts[3] != "" else defaults["sign_type"],
    }
    if len(parts) > 4 and parts[4] != "":
        mapping["lng"] = parts[4]
    if len(parts) > 5 and parts[5] != "":
        mapping["lat"] = parts[5]
    if len(parts) > 6 and parts[6] != "":
        mapping["address"] = parts[6]
    if len(parts) > 7 and parts[7] != "":
        mapping["province"] = parts[7]
    if len(parts) > 8 and parts[8] != "":
        mapping["city"] = parts[8]
    if len(parts) > 9 and parts[9] != "":
        mapping["district"] = parts[9]
    return account_from_mapping(mapping, defaults)


def load_defaults() -> Dict[str, Any]:
    identity = parse_bool_int(os.getenv("JXFY_IDENTITY", "0"), 0, "JXFY_IDENTITY")
    sfby = parse_bool_int(os.getenv("JXFY_SFBY", "1"), 1, "JXFY_SFBY")
    sign_type = parse_bool_int(os.getenv("JXFY_SIGN_TYPE", "0"), 0, "JXFY_SIGN_TYPE")
    defaults: Dict[str, Any] = {
        "identity": identity,
        "sfby": sfby,
        "sign_type": sign_type,
        "baidu_ak": (os.getenv("JXFY_BAIDU_AK") or "").strip(),
        "lng": os.getenv("JXFY_LNG"),
        "lat": os.getenv("JXFY_LAT"),
        "address": (os.getenv("JXFY_ADDRESS") or "").strip(),
        "province": (os.getenv("JXFY_PROVINCE") or "").strip(),
        "city": (os.getenv("JXFY_CITY") or "").strip(),
        "district": (os.getenv("JXFY_DISTRICT") or "").strip(),
    }
    return defaults


def load_accounts() -> List[Account]:
    defaults = load_defaults()
    raw = os.getenv(ACCOUNTS_ENV)
    accounts: List[Account] = []
    if raw is not None and raw.strip():
        for line in raw.replace("\r\n", "\n").split("\n"):
            if not line.strip():
                continue
            accounts.append(parse_account_line(line, defaults))
        return accounts

    student = (os.getenv("JXFY_STUDENT_ID") or os.getenv("JXFY_YOUR_ID") or "").strip()
    school = (os.getenv("JXFY_SCHOOL_ID") or "").strip()
    if student or school:
        if not student or not school:
            raise TaskError("旧变量须同时提供 JXFY_STUDENT_ID 与 JXFY_SCHOOL_ID")
        accounts.append(
            account_from_mapping(
                {"studentId": student, "schoolId": school},
                defaults,
            )
        )
    return accounts


class CampusClient:
    def __init__(self, account: Account):
        self.account = account
        self.cookie = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookie),
            urllib.request.ProxyHandler({}),
        )
        self.display_name = ""

    def _url(self, path: str) -> str:
        return f"{BASE_HOST}/{self.account.school_id}{path}"

    def _open(self, url: str, data: Optional[bytes] = None, method: Optional[str] = None) -> bytes:
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "*/*",
        }
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        request = urllib.request.Request(url=url, data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=TIMEOUT) as response:
                payload = response.read(MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as exc:
            code = exc.code
            if exc.fp is not None:
                exc.close()
            raise TaskError(f"服务端拒绝请求（HTTP {code}）") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise TaskError("请求未取得响应或已超时") from None
        if len(payload) > MAX_RESPONSE_BYTES:
            raise TaskError("响应超过大小限制")
        return payload

    def login(self) -> Outcome:
        query = urllib.parse.urlencode(
            {
                "loginName": self.account.student_id,
                "loginType": str(self.account.identity),
            }
        )
        url = self._url(f"/public/homeQd?{query}")
        try:
            self._open(url, method="GET")
        except TaskError as exc:
            if "HTTP" in str(exc):
                raise TaskError("登录失败，请核对学号与高校代码") from None
            raise
        return self.verify()

    def verify(self) -> Outcome:
        raw = self._open(self._url("/public/xslby"), data=b"", method="POST")
        try:
            html = raw.decode("utf-8", errors="replace")
        except LookupError as exc:
            raise TaskError("登录页编码无效") from exc
        if "学生签到" not in html:
            raise TaskError("登录核验失败，未进入学生签到页")
        name = self.fetch_name_from_history(required=False)
        if name:
            self.display_name = name
            log(f"官方账号身份 {name}")
            return Outcome("success", f"登录核验成功，姓名 {name}")
        return Outcome("success", "登录核验成功")

    def fetch_history_row(self) -> Optional[Dict[str, Any]]:
        raw = self._open(self._url("/studentQd/pageStudentQdInfoByXh"), data=b"", method="POST")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, RecursionError):
            return None
        if not isinstance(payload, dict):
            return None
        data = payload.get("data")
        if not isinstance(data, dict):
            return None
        rows = data.get("list")
        if not isinstance(rows, list) or not rows:
            return None
        first = rows[0]
        return first if isinstance(first, dict) else None

    def fetch_name_from_history(self, *, required: bool) -> str:
        row = self.fetch_history_row()
        if row is None:
            if required:
                raise TaskError("无历史签到记录，请先手动签到一次或改用手动定位")
            return ""
        name = row.get("xm")
        if isinstance(name, str) and name.strip() and name.isprintable():
            return name.strip()
        return ""

    def is_signed(self) -> Outcome:
        raw = self._open(self._url("/studentQd/studentIsQd"), data=b"", method="POST")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, RecursionError) as exc:
            raise TaskError("签到状态响应无法解析") from exc
        if not isinstance(payload, dict):
            raise TaskError("签到状态响应格式无效")
        data = payload.get("data")
        if data == 1:
            return Outcome("already_complete", "今日已签到")
        if data == 0:
            return Outcome("success", "今日尚未签到")
        raise TaskError("签到状态业务码无法识别")

    def reverse_geocode(self, lng: float, lat: float) -> Tuple[str, str, str]:
        ak = self.account.baidu_ak
        if not ak:
            raise TaskError("缺少省市区且未配置 JXFY_BAIDU_AK，无法逆地理编码")
        query = urllib.parse.urlencode(
            {
                "ak": ak,
                "output": "json",
                "coordtype": "wgs84ll",
                "location": f"{lat},{lng}",
            }
        )
        url = f"https://api.map.baidu.com/reverse_geocoding/v3/?{query}"
        request = urllib.request.Request(
            url,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as exc:
            code = exc.code
            if exc.fp is not None:
                exc.close()
            raise TaskError(f"百度地图接口拒绝请求（HTTP {code}）") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise TaskError("百度地图逆地理请求失败或超时") from None
        if len(raw) > MAX_RESPONSE_BYTES:
            raise TaskError("百度地图响应过大")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, RecursionError) as exc:
            raise TaskError("百度地图响应无法解析") from exc
        result = payload.get("result") if isinstance(payload, dict) else None
        component = result.get("addressComponent") if isinstance(result, dict) else None
        if not isinstance(component, dict):
            raise TaskError("百度地图未返回行政区划")
        province = str(component.get("province") or "").strip()
        city = str(component.get("city") or "").strip()
        district = str(component.get("district") or "").strip()
        if not (province and city and district):
            raise TaskError("百度地图返回的省市区不完整")
        return province, city, district

    def build_sign_body(self) -> bytes:
        account = self.account
        if account.sign_type == 1:
            lng = round(float(account.lng) + random.uniform(-0.000100, 0.000100), 6)
            lat = round(float(account.lat) + random.uniform(-0.000100, 0.000100), 6)
            address = account.address
            province = account.province
            city = account.city
            district = account.district
        else:
            row = self.fetch_history_row()
            if row is None:
                raise TaskError("无历史签到记录，请先手动签到一次或改用手动定位")
            name = row.get("xm")
            if isinstance(name, str) and name.strip() and name.isprintable():
                self.display_name = name.strip()
                log(f"官方账号身份 {self.display_name}")
            try:
                base_lng = float(row.get("lng"))
                base_lat = float(row.get("lat"))
            except (TypeError, ValueError) as exc:
                raise TaskError("历史签到缺少有效经纬度") from exc
            address = str(row.get("zddlwz") or "").strip()
            if not address:
                raise TaskError("历史签到缺少地址")
            lng = round(base_lng + random.uniform(-0.000010, 0.000010), 6)
            lat = round(base_lat + random.uniform(-0.000010, 0.000010), 6)
            province, city, district, _ = parse_region_from_address(address)
            if not (province and city and district):
                province, city, district = self.reverse_geocode(lng, lat)

        if not (province and city and district):
            province, city, district = self.reverse_geocode(lng, lat)

        street = address
        for prefix in (district, city, province):
            if prefix and prefix in address:
                matched = re.search(re.escape(prefix) + r"(.+)$", address)
                if matched and matched.group(1).strip():
                    street = matched.group(1).strip()
                    break

        form = {
            "province": province,
            "city": city,
            "district": district,
            "street": street,
            "xszt": "0",
            "jkzk": "0",
            "jkzkxq": "",
            "sfgl": "1",
            "gldd": "",
            "mqtw": "0",
            "mqtwxq": "",
            "zddlwz": address,
            "sddlwz": "",
            "bprovince": province,
            "bcity": city,
            "bdistrict": district,
            "bstreet": street,
            "sprovince": province,
            "scity": city,
            "sdistrict": district,
            "lng": str(lng),
            "lat": str(lat),
            "sfby": str(account.sfby),
        }
        return urllib.parse.urlencode(form).encode("utf-8")

    def sign(self) -> Outcome:
        body = self.build_sign_body()
        raw = self._open(self._url("/studentQd/saveStu"), data=body, method="POST")
        text = raw.decode("utf-8", errors="replace")
        if "1001" in text:
            return Outcome("success", "签到成功")
        if "1002" in text:
            return Outcome("already_complete", "今日已经签到")
        raise TaskError("签到未确认成功")


def run_account(account: Account, dry_run: bool) -> AccountResult:
    result = AccountResult()
    client = CampusClient(account)

    started = time.monotonic()
    if dry_run:
        login = Outcome("skipped", "断网预演，账号参数校验通过")
    else:
        try:
            login = client.login()
        except TaskError as exc:
            login = Outcome("failed", str(exc))
        except Exception:
            login = Outcome("failed", "登录阶段异常")
    stage(1, 3, TASKS[0], login, started)
    result.outcomes[TASKS[0]] = login
    result.display_name = client.display_name

    started = time.monotonic()
    if dry_run:
        status = Outcome("skipped", "断网预演，未查询签到状态")
    elif login.status != "success":
        status = Outcome("failed", "登录未成功，跳过状态查询")
    else:
        try:
            status = client.is_signed()
        except TaskError as exc:
            status = Outcome("failed", str(exc))
        except Exception:
            status = Outcome("failed", "签到状态查询异常")
    stage(2, 3, TASKS[1], status, started)
    result.outcomes[TASKS[1]] = status

    started = time.monotonic()
    if dry_run:
        sign = Outcome("skipped", "断网预演，未提交签到")
    elif login.status != "success":
        sign = Outcome("failed", "登录未成功，未提交签到")
    elif status.status == "already_complete":
        sign = Outcome("already_complete", "今日已签到，无需重复提交")
    elif status.status != "success":
        sign = Outcome("failed", "签到状态未核验，未提交签到")
    else:
        try:
            sign = client.sign()
        except TaskError as exc:
            sign = Outcome("failed", str(exc))
        except Exception:
            sign = Outcome("failed", "签到提交异常")
    stage(3, 3, TASKS[2], sign, started)
    result.outcomes[TASKS[2]] = sign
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
    try:
        if invalid_dry:
            raise TaskError(f"{DRY_RUN_ENV} 开关值无效")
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
                    stage(TASKS.index(name) + 1, 3, name, outcome, account_started)
                    result.outcomes[name] = outcome
            else:
                try:
                    if dry_run and account.sign_type == 1 and (
                        account.lng is None or account.lat is None or not account.address
                    ):
                        raise TaskError("手动定位参数不完整")
                    result = run_account(account, dry_run)
                except TaskError as exc:
                    result = AccountResult(config_error=True)
                    for name in TASKS:
                        outcome = Outcome("failed", str(exc))
                        stage(TASKS.index(name) + 1, 3, name, outcome, account_started)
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
    account_counts = tally([account_status(result) for result in results])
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
    ]
    for name in TASKS:
        counts = task_details[name]
        body_lines.append(f"{name} · {statistics_text(counts)}")
        for index, result in enumerate(results, 1):
            outcome = result.outcomes[name]
            if outcome.status == "skipped" and dry_run:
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
