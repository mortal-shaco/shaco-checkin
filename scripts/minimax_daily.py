#!/usr/bin/env python3
# name: MiniMax Code 每日签到
# cron: 45 10 * * *
# qinglong-notification-tasks: 续期凭据,查询账号资料,查询签到状态,领取签到积分
# SPDX-License-Identifier: MIT
# 原作：L0NE-6，MiniMax-Daily v1.0.0
# Copyright (c) L0NE-6
# 合并参考：jk-uzi/minimax-proxy，src/signin.ts
# Copyright (c) 2026 LaoDing (dingminhua/dsh-connect-trae)
# Copyright (c) 2026 weixiaokuan123 (trae-proxy standalone adaptation)
# Copyright (c) jk-uzi / minimax-proxy contributors
# 合并参考：smryyyyy/minimaxday，signin.py，773b2d72ef8caa6706fcd37f7d8ca815c5ebdb37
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
"""默认 auto 查询并领取，status 仅查询。配置 MINIMAX_ACCESS_TOKEN，每行一个账号。

登录 MiniMax Code 桌面端，从 ~/.minimax/auth/<构建环境>/<地区>/mcode-public/auth.json
中的 records 手动复制自己账号的 accessToken。构建环境通常为 prod，地区为 cn 或 en。
使用青龙敏感环境变量保管凭据，过期后重新登录并更新。

MINIMAX_ACCESS_TOKEN 的裸令牌和 用户ID|访问令牌 使用已维护的签名接口，支持 OAuth
和旧版 JWT。设置 MINIMAX_SITE 选择同一批签名账号使用的站点。
兼容 MINIMAX_CODE_TOKEN、MINIMAX_MCODE_TOKEN 的 Bearer 账号。该模式支持裸令牌、
地区|访问令牌或一行 JSON（region、accessToken、timezone、label）。后两种格式也适用于
MINIMAX_ACCESS_TOKEN。可设置 MINIMAX_SIGNIN_TRANSPORT 强制指定该变量的接口模式。
MINIMAX_ACCOUNTS 兼容国内网页账号，每行一个原始 token，可在竖线前加 realUserID
或含 user_id、uuid、device_id 的 JSON 对象。网页端网络面板中检查国内站的
/v1/api/user/info 或签到请求，从请求头取 token，需要时从同账号响应取 realUserID，
从查询参数取设备字段。未填写账号行时可显式指定 MINIMAX_TOKEN_FILE。
仅旧账号读取 MINIMAX_CONFIG_FILE 和续期、仅查询、随机时段开关。仅在明确启用
MINIMAX_RENEW_TOKEN 且使用单账号凭据文件时续期并写回。MINIMAX_DRY_RUN=1 只做断网检查。

规范定时为 45 10 * * *，默认处理两类账号。命令 status 对选中的账号只查询。
需保留旧任务 1 2 * * * 时，可在青龙以 --legacy-only 调用本脚本，规范定时加
--canonical-only。启用 MINIMAX_RANDOM_WINDOW 后，可把旧账号定时设在窗口起点
（默认北京时间 00:30 至 02:00），窗口外启动立即执行。
同地区和同令牌只执行一次，配置兼容时优先规范账号；不兼容的重复配置整组停留。
两个定时若配置了同一国内账号，请将该账号只留在其中一个调度组。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import base64
import builtins
import contextlib
import fnmatch
import hashlib
import http.client
import inspect
import json
import os
from pathlib import Path
import random
import re
import stat
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import namedtuple
from datetime import datetime, timedelta, timezone
try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:
    ZoneInfo = None


TITLE = "MiniMax Code 每日签到"
CATALOG_ID = "9edd1c7fd0a8f1fa"
INCOMING_CATALOG_ID = "7b47bad620ba7931"
LEGACY_CATALOG_ID = "8282652af9942871"
CREDENTIAL_ALIASES = ("MINIMAX_CODE_TOKEN", "MINIMAX_MCODE_TOKEN")
CREDENTIAL_ENV = "MINIMAX_ACCESS_TOKEN"
UID_ENV = "MINIMAX_REAL_USER_ID"
LEGACY_ENV = "MINIMAX_ACCOUNTS"
LEGACY_TOKEN_FILE = "MINIMAX_TOKEN_FILE"
LEGACY_CONFIG_FILE = "MINIMAX_CONFIG_FILE"
SWITCH_ON = {"1", "true", "yes", "on"}
SWITCH_OFF = {"0", "false", "no", "off"}
STATUS_PATH = "/minimax-cloud/api/v1/signin/status"
CLAIM_PATH = "/minimax-cloud/api/v1/signin/claim"
IDENTITY_PATH = "/v1/api/user/info"
RENEW_PATH = "/v1/api/user/renewal"
SIGN_SALT = "I*7Cf%WZ#S&%1RlZJ&C2"
TIMEOUT = 20
ACCOUNT_GAP = 1.2
MAX_RESPONSE_BYTES = 512 * 1024
ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌", "warning": "⚠️"}
HOSTS = {"cn": "https://agent.minimax.cn", "en": "https://agent.minimax.io"}
STAGES = ("校验账号配置", "续期凭据", "查询账号资料", "查询签到状态", "领取签到积分")
TASK_NAMES = STAGES[1:]
CONFIG_STAGE, RENEW_STAGE, IDENTITY_STAGE, STATUS_STAGE, CLAIM_STAGE = STAGES
Configuration = namedtuple("Configuration", "action region bearer_region timezone version bearer_timeout signed_error")
Account = namedtuple("Account", "uid token region timezone label bearer")
WebAccount = namedtuple("WebAccount", "uid token uuid device_id")
WebOptions = namedtuple("WebOptions", "status_only renew random_window offset settings token_file")
WEB_PARAMS = {
    "device_platform": "web", "biz_id": "3", "app_id": "3001", "version_code": "22201",
    "sys_language": "zh", "lang": "zh", "os_name": "macOS", "browser_name": "Chrome",
    "device_memory": "16", "cpu_core_num": "8", "browser_language": "zh-CN",
    "browser_platform": "MacIntel", "screen_width": "1366", "screen_height": "768",
    "client": "web",
}


class TaskError(Exception):
    def __init__(self, result, report):
        super().__init__(report)
        self.result = result


class ChallengeError(TaskError):
    def __init__(self):
        super().__init__("ERROR", "服务拦截、重定向或要求额外验证")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def timestamp(pattern="%H:%M:%S"):
    return time.strftime(pattern)


def log(message):
    print(f"[{timestamp()}] {message}", file=sys.stderr, flush=True)


def emit(data):
    print(json.dumps(data, ensure_ascii=False, separators=(",", ":")), flush=True)


def signed_request(base_url, desktop_version, path, token, uid, method="GET", body="", timeout=TIMEOUT):
    ms = int(time.time() * 1000)
    sec = ms // 1000
    params = [
        ("device_platform", "web"), ("biz_id", "3"), ("app_id", "3001"),
        ("version_code", "22201"), ("unix", str(ms)), ("timezone_offset", "28800"),
        ("timezone_id", "Asia/Shanghai"),
        ("is_desktop", "1"), ("desktop_version", desktop_version),
        ("sys_language", "zh"), ("lang", "zh"),
        ("uuid", "null"), ("device_id", "48372915"), ("os_name", "macOS"),
        ("browser_name", "Chrome"), ("browser_language", "zh-CN"),
        ("browser_platform", "MacIntel"), ("user_id", uid),
        ("op_ticket", "undefined"), ("screen_width", "1512"), ("screen_height", "982"),
        ("client", "desktop"), ("unix", str(ms)), ("token", token),
    ]
    target = f"{path}?{urllib.parse.urlencode(params)}"
    timestamp_hash = hashlib.md5(str(ms).encode()).hexdigest()
    signature = hashlib.md5(f"{sec}{SIGN_SALT}{body}".encode()).hexdigest()
    yy = hashlib.md5(
        f"{urllib.parse.quote(target)}_{body}{timestamp_hash}ooui".encode()
    ).hexdigest()
    headers = {
        "Content-Type": "application/json",
        "x-timestamp": str(sec), "x-signature": signature, "yy": yy,
        "Origin": base_url, "Referer": base_url + "/",
        "Accept": "application/json, text/plain, */*",
        "User-Agent": (
            "MiniMaxAgent Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            f"AppleWebKit/537.36 (KHTML, like Gecko) MiniMax/{desktop_version} "
            "Chrome/148.0.7778.280 Safari/537.36"
        ),
    }
    if token.startswith("eyJ"):
        headers["token"] = token
    else:
        headers["Authorization"] = f"Bearer {token}"
    return request_json(base_url + target, headers, method, body, timeout)


def bearer_request(base_url, path, token, timezone, method="GET", body="", timeout=TIMEOUT):
    query = urllib.parse.urlencode({"timezone_id": timezone})
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "qinglong-minimax-code-signin/1.0",
    }
    return request_json(f"{base_url}{path}?{query}", headers, method, body, timeout, accept_any_2xx=True)


def web_request(path, account, offset, token, uid, method="GET", body=""):
    origin = HOSTS["cn"]
    now = time.time()
    stamp = str(int(now))
    params = {
        **WEB_PARAMS, "timezone_offset": offset, "unix": str(int(now * 1000)),
        "uuid": account.uuid, "device_id": account.device_id, "user_id": uid, "token": token,
    }
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Origin": origin, "Referer": origin + "/", "token": token,
        "x-timestamp": stamp,
        "x-signature": hashlib.md5(f"{stamp}{SIGN_SALT}{body}".encode()).hexdigest(),
    }
    if body:
        headers["Content-Type"] = "application/json"
    elif method == "POST":
        headers["Content-Length"] = "0"
    return request_json(f"{origin}{path}?{urllib.parse.urlencode(params)}",
                        headers, method, body, 15, max_bytes=1024 * 1024)


def request_json(url, headers, method, body, timeout, accept_any_2xx=False, max_bytes=MAX_RESPONSE_BYTES):
    request = urllib.request.Request(
        url, data=body.encode() if method == "POST" and (body or "Content-Length" not in headers) else None,
        headers=headers, method=method,
    )
    # 请求目标固定，拒绝重定向，且不将携带凭据的请求交给环境代理。
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            code = response.status
            if response.headers.get("cf-mitigated", "").lower() == "challenge":
                raise ChallengeError()
            payload = response.read(max_bytes + 1)
    except urllib.error.HTTPError as exc:
        code = exc.code
        challenged = (exc.headers or {}).get("cf-mitigated", "").lower() == "challenge"
        exc.close()
        if challenged or code in {403, 412, 418, 429, 451} or 300 <= code < 400:
            raise ChallengeError() from None
        if code == 401:
            raise TaskError("NO_SESSION", "登录态已失效，请更新访问令牌") from None
        raise TaskError("ERROR", f"服务返回 HTTP {code}") from None
    except (OSError, http.client.HTTPException):
        raise TaskError("NETWORK", "请求中断、超时或网络不可达") from None

    if code != 200 and not (accept_any_2xx and 200 <= code < 300):
        raise TaskError("ERROR", f"服务返回 HTTP {code}")
    if payload.lstrip().startswith(b"<"):
        raise ChallengeError()
    if len(payload) > max_bytes:
        raise TaskError("ERROR", "接口响应超过大小限制")
    try:
        response = json.loads(payload)
    except (ValueError, RecursionError):
        raise TaskError("ERROR", "接口响应不是有效的 JSON") from None
    if not isinstance(response, dict):
        raise TaskError("ERROR", "接口响应结构异常")
    for entry in (response, response.get("data"), response.get("base_resp"), response.get("statusInfo")):
        if isinstance(entry, dict) and any(
            entry.get(key) in (True, 1, "true", "1")
            for key in ("captcha_required", "challenge_required", "need_captcha")
        ):
            raise ChallengeError()
    return response


def business_data(response, require_code=True, *, allow_missing_code=False):
    base = response.get("base_resp")
    code_present = isinstance(base, dict) and "status_code" in base
    if require_code or (base is not None and (not allow_missing_code or code_present)):
        code = base.get("status_code") if code_present else None
        if code == 1022100011:
            raise TaskError("NO_SESSION", "登录态已失效，请更新访问令牌")
        if type(code) is not int or code != 0:
            diagnostics = f"（业务码 {code}）" if type(code) is int and 0 <= code <= 9999999999 else ""
            raise TaskError("ERROR", f"接口未确认业务成功{diagnostics}")
    data = response.get("data")
    if not isinstance(data, dict):
        raise TaskError("ERROR", "接口缺少业务数据")
    return data


def parse_account(line, default_uid):
    uid, delimiter, token = line.partition("|")
    if not delimiter:
        uid, token = default_uid, uid
    uid, token = uid.strip(), token.strip()
    jwt = re.fullmatch(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", token)
    oauth = token.startswith("mmoat_") and len(token) > len("mmoat_")
    if not re.fullmatch(r"[!-~]{1,8192}", token) or not (jwt or oauth):
        raise TaskError("NO_AUTH", "访问令牌格式无效，请检查账号变量")
    if uid and not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", uid):
        raise TaskError("NO_AUTH", "用户 ID 格式无效")
    return uid, token


def parse_timezone(value):
    if (not isinstance(value, str) or len(value) > 128
            or not re.fullmatch(r"[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)*", value)):
        raise TaskError("NO_AUTH", "时区格式无效，请填写 IANA 时区")
    if ZoneInfo is not None:
        try:
            ZoneInfo(value)
            return value
        except (ZoneInfoNotFoundError, ValueError, OSError):
            pass
    if value in {"Asia/Shanghai", "UTC"} or (Path("/usr/share/zoneinfo") / value).is_file():
        return value
    raise TaskError("NO_AUTH", "未识别该 IANA 时区")


def local_timezone():
    zones = [os.environ.get("TZ")]
    try:
        zones.append(str(Path("/etc/localtime").resolve()).partition("/zoneinfo/")[2])
    except (OSError, RuntimeError):
        pass
    for value in zones:
        if value:
            try:
                return parse_timezone(value.lstrip(":"))
            except TaskError:
                continue
    return "Asia/Shanghai"


def parse_bearer_account(line, config):
    region, timezone, label = config.bearer_region, config.timezone, ""
    if line.startswith("{"):
        try:
            data = json.loads(line)
        except (ValueError, RecursionError):
            raise TaskError("NO_AUTH", "账号行 JSON 无效") from None
        region = data.get("region") or data.get("Region") or region
        token = data.get("accessToken") or data.get("access_token") or data.get("token") or data.get("Token")
        timezone = data.get("timezone") or timezone
        label = data.get("label") or data.get("name") or ""
    else:
        prefix, separator, suffix = line.partition("|")
        if separator and prefix.strip().lower() in HOSTS:
            region, token = prefix, suffix
        else:
            token = line
    if not isinstance(region, str) or region.strip().lower() not in HOSTS:
        raise TaskError("NO_AUTH", "账号地区无效，请选择 cn 或 en")
    if not isinstance(token, str) or not re.fullmatch(r"[!-~]{20,8192}", token.strip()):
        raise TaskError("NO_AUTH", "访问令牌格式无效，请检查账号变量")
    if re.search(r"^mmort_|请替换|your[_-]?token|changeme|xxxxxxxx|placeholder", token, re.IGNORECASE):
        raise TaskError("NO_AUTH", "请填写有效的 accessToken")
    if isinstance(timezone, str):
        timezone = timezone.strip()
    return Account("", token.strip(), region.strip().lower(), parse_timezone(timezone), label, True)


def public_identity(user, credentials):
    private_fields = (
        "token", "Token", "accessToken", "access_token", "refreshToken", "refresh_token",
        "cookie", "Cookie", "session", "sessionId", "session_id", "phone", "mobile",
        "phoneNumber", "phone_number", "mobileNumber", "mobile_number",
        "deviceID", "deviceId", "device_id", "uuid", "signature",
    )
    private_values = {
        str(user[key]) for key in private_fields
        if type(user.get(key)) in (str, int) and user[key]
    }
    for field in (
        "nickname", "nickName", "nick_name", "username", "userName", "user_name",
        "displayName", "display_name", "publicUID", "publicUid", "public_uid", "name",
    ):
        value = user.get(field)
        if type(value) is int:
            value = str(value)
        if not isinstance(value, str) or not value.strip() or len(value) > 128:
            continue
        if any(unicodedata.category(char).startswith("C") for char in value):
            continue
        if value in private_values or any(
            value == secret or (len(secret) >= 8 and secret in value) for secret in credentials if secret
        ):
            continue
        if re.search(
            r"mmoat_|mmort_|eyJ[A-Za-z0-9_-]+\.|Bearer\s|(?:Cookie|Token|session|device_id|uuid)\s*[:=]",
            value, re.IGNORECASE,
        ):
            continue
        digits = re.sub(r"[\s()+.-]", "", value)
        if re.fullmatch(r"(?:86)?1[3-9][0-9]{9}", digits):
            continue
        if value.lstrip().startswith(("+", "(")) and re.fullmatch(r"[0-9]{7,15}", digits):
            continue
        if field not in {"publicUID", "publicUid", "public_uid"} and re.fullmatch(r"[0-9]{10,15}", digits):
            continue
        return value
    return ""


def lookup_identity(request, uid, credentials):
    try:
        data = business_data(request(IDENTITY_PATH, uid or "0"), require_code=False)
        user = data.get("userInfo") or data.get("user_info")
        if not isinstance(user, dict):
            raise TaskError("ERROR", "接口未返回账号资料")
    except ChallengeError:
        raise
    except TaskError as exc:
        return "warning", f"{exc}，继续查询签到状态", uid or "0"
    identity = public_identity(user, credentials)
    returned_uid = user.get("realUserID") or user.get("real_user_id")
    if type(returned_uid) is int:
        returned_uid = str(returned_uid)
    if not isinstance(returned_uid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", returned_uid):
        returned_uid = "0"
    report = f"账号身份 {identity}" if identity else "账号资料已查询，使用账号序号展示"
    return "success", report, uid or returned_uid


def display_number(data, key, allow_string=False):
    value = data.get(key)
    if allow_string and isinstance(value, str) and re.fullmatch(r"[0-9]{1,10}", value):
        value = int(value)
    return value if type(value) is int and 0 <= value <= 1000000000 else None


def panel_streak(days, today, state, bearer):
    if state not in (2, 3):
        return 0
    current = display_number(today, "day_no", bearer)
    if current is None:
        return None
    by_number = {display_number(day, "day_no", bearer): day for day in days}
    if len(by_number) != len(days) or None in by_number:
        return None
    if state == 2:
        current -= 1
    streak = 0
    while current in by_number and display_number(by_number[current], "status", bearer) == 3:
        streak += 1
        current -= 1
    return streak


def panel_today(data):
    days = data.get("days")
    if not isinstance(days, list) or any(not isinstance(day, dict) for day in days):
        raise TaskError("ERROR", "签到接口缺少有效的签到日列表")
    markers = [day.get("is_today", False) for day in days]
    if any(type(marker) not in (int, bool) or marker not in (0, 1) for marker in markers):
        raise TaskError("ERROR", "签到日期标记无效")
    today = [day for day, is_today in zip(days, markers) if is_today]
    if len(today) > 1:
        raise TaskError("ERROR", "签到面板存在多条今日记录")
    return days, today[0] if today else None


def web_streak(day, fallback=0):
    day = day or {}
    day_no = display_number(day, "day_no", True) or fallback
    return max(0, day_no - (display_number(day, "status", True) != 3))


def summarize_panel(data, bearer, web=False):
    days, day = panel_today(data)
    if day is None:
        if web:
            raise TaskError("ERROR", "面板缺少今天的有效签到状态")
        report = "签到面板无今日项"
        return "success", report, {"result": "INACTIVE", "report": report}

    numeric_strings = bearer or web
    state = display_number(day, "status", numeric_strings)
    known_states = (1, 2, 3, 4) if web else (0, 1, 2, 3, 4) if bearer else (0, 1, 2, 3)
    if state not in known_states:
        raise TaskError("ERROR", "今日签到状态无法识别")
    day_no = display_number(day, "day_no", numeric_strings)
    points = display_number(day, "points", numeric_strings)
    streak = web_streak(day) if web else panel_streak(days, day, state, bearer)
    details = f"周期第 {day_no} 天" if day_no else "7 天周期"
    if streak is not None:
        details += f"，已连签 {streak} 天"
    if state == 3:
        status, result = "already", "ALREADY"
        reward = f"，面板显示 {points} 积分" if points is not None else ""
        report = f"今日已签到（{details}{reward}）"
    elif state == 2:
        status, result = "success", "PENDING"
        reward = f"{points} 积分" if points is not None else "积分"
        report = f"今日可领取{reward}（{details}）"
    else:
        status, result = "success", "INACTIVE"
        reason = {1: "未到签到时间", 4: "不符合签到条件"}.get(state) if web else None
        report = f"{reason or '今日不可领取'}（{details}）"
    return status, report, {
        "result": result, "report": report, "day_no": day_no, "points": points, "streak": streak,
    }


def response_identity(data, credentials, label):
    user = data.get("userInfo") or data.get("user_info")
    identity = public_identity(user if isinstance(user, dict) else data, credentials)
    if identity:
        # 账号身份只用于运行日志，汇总使用匿名账号序号。
        log(f"{label}返回账号身份 {identity}")


def read_status(request, uid, bearer, credentials, web=False):
    data = business_data(request(STATUS_PATH, uid), require_code=not bearer, allow_missing_code=bearer)
    status, report, result = summarize_panel(data, bearer, web)
    response_identity(data, credentials, "签到面板")
    return status, report, result


def claim_reward(request, uid, bearer, before, credentials, web=False):
    data = business_data(
        request(CLAIM_PATH, uid, method="POST", body="{}"),
        require_code=not bearer, allow_missing_code=bearer,
    )
    outcome = data.get("claim_result")
    if type(outcome) is not int or outcome not in (1, 2):
        raise TaskError("ERROR", "领取接口未确认积分到账或已领取")
    response_identity(data, credentials, "领取回执")
    points = display_number(data, "points", web)
    day = display_number(data, "day_no", web)
    result, status, report = (
        ("CLAIMED", "success", "成功领取") if outcome == 1
        else ("ALREADY", "already", "今日已领取")
    )
    if points is not None:
        report += f" {points} 积分"
    if day:
        report += f"（周期第 {day} 天）"

    panel = data.get("panel")
    after = {}
    if isinstance(panel, dict):
        try:
            _, _, after = summarize_panel(panel, bearer, web)
        except TaskError:
            log("⚠️ 领取回执中的签到面板无法核对")
    if not web and outcome == 1 and after.get("result") != "ALREADY":
        try:
            _, _, after = read_status(request, uid, bearer, credentials)
        except ChallengeError:
            log(f"领取回执已确认 · {report}")
            raise
        except TaskError:
            log("⚠️ 未能查询更新后的签到面板，保留已确认的领取结果")
    streak = after.get("streak") if after.get("result") == "ALREADY" else None
    if web and streak is None:
        streak = max(0, day - 1) if day else before.get("streak")
    if streak is not None:
        report += f"，已连签 {streak} 天"
    if points is None:
        if after.get("result") == "ALREADY" and after.get("points") is not None:
            report += f"，签到面板显示 {after['points']} 积分"
        elif before.get("points") is not None:
            report += f"，领取前面板显示可领 {before['points']} 积分"
    receipt = {
        "result": result, "report": report, "points": points, "day_no": day, "streak": streak,
    }
    if web:
        expires = data.get("expire_at_ms")
        if isinstance(expires, str) and re.fullmatch(r"[0-9]{1,16}", expires):
            expires = int(expires)
        receipt["expire_at_ms"] = expires if type(expires) is int and 0 < expires < 10**16 else None
    return status, report, receipt


class AccountLog:
    def __init__(self, number, task_details):
        self.number = number
        self.task_details = task_details
        self.stage = 0
        self.start = time.monotonic()
        self.counts = dict(success=0, already=0, skipped=0, failed=0)

    def step(self, name, run):
        self.stage += 1
        label = f"账号 {self.number} · 阶段 {self.stage} {name}"
        log(label)
        start = time.monotonic()
        try:
            status, report, value = run()
        except TaskError as exc:
            self.record(name, label, "failed", str(exc), start)
            raise
        except Exception:
            self.record(name, label, "failed", "账号执行遇到未预期错误", start)
            raise
        self.record(name, label, status, report, start)
        return value

    def record(self, name, label, status, report, start):
        bucket = "skipped" if status == "warning" else status
        self.counts[bucket] += 1
        if name in self.task_details:
            self.task_details[name]["already_complete" if bucket == "already" else bucket] += 1
        log(f"{label} {ICONS[status]} {report} · {time.monotonic() - start:.2f} 秒")

    def skip(self, name, report):
        self.step(name, lambda: ("skipped", report, None))

    def finish(self):
        log(f"账号 {self.number} · {format_counts(self.counts)} · 耗时 {time.monotonic() - self.start:.2f} 秒")


def format_counts(counts):
    return (
        f"总任务 {sum(counts.values())}，成功 {counts['success']}，"
        f"已完成 {counts['already']}，跳过 {counts['skipped']}，失败 {counts['failed']}"
    )


def web_option(name):
    value = os.environ.get(name, "0").strip().lower()
    if value not in SWITCH_ON | SWITCH_OFF:
        raise TaskError("NO_AUTH", f"{name} 需要填写布尔开关")
    return value in SWITCH_ON


def configured_path(name):
    value = os.environ.get(name)
    return Path(value).expanduser().absolute() if value else None


def read_local_file(path, limit, error_message):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                raise ValueError
            raw = handle.read(limit + 1)
        if len(raw) > limit:
            raise ValueError
        return raw.decode("utf-8")
    except (OSError, ValueError):
        raise TaskError("NO_AUTH", error_message) from None


@contextlib.contextmanager
def token_file_lock(path, enabled):
    if not enabled:
        yield
        return
    import fcntl

    try:
        fd = os.open(path.with_name(path.name + ".lock"),
                     os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    except OSError:
        raise TaskError("NO_AUTH", "无法打开凭据文件锁") from None
    with os.fdopen(fd, "r+b") as handle:
        try:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                raise OSError
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise TaskError("NO_AUTH", "凭据正在续期或无法加锁") from None
        yield


def write_token(path, token):
    fd, temporary = tempfile.mkstemp(prefix=".minimax-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(token + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def web_configuration(action, raw_accounts, dry_run, stack):
    config_file = configured_path(LEGACY_CONFIG_FILE)
    token_file = configured_path(LEGACY_TOKEN_FILE) if not raw_accounts.strip() else None
    settings = {}
    if config_file is not None:
        config_text = read_local_file(config_file, 256 * 1024, "无法读取指定的旧版配置文件")
        try:
            settings = json.loads(config_text)
        except (ValueError, RecursionError):
            raise TaskError("NO_AUTH", "旧版配置文件须为 JSON 对象") from None
        if not isinstance(settings, dict):
            raise TaskError("NO_AUTH", "旧版配置文件须为 JSON 对象")
        if settings.get("host") not in (None, "", "agent.minimax.cn"):
            raise TaskError("NO_AUTH", "旧版配置只能使用 MiniMax 国内站域名")
    renew = web_option("MINIMAX_RENEW_TOKEN")
    legacy_status = web_option("MINIMAX_STATUS_ONLY")
    status_only = action == "status" or legacy_status
    random_window = web_option("MINIMAX_RANDOM_WINDOW")
    if renew and not status_only and token_file is None:
        raise TaskError("NO_AUTH", "凭据续期需要显式旧版凭据文件")
    if renew and legacy_status and action != "status":
        raise TaskError("NO_AUTH", "凭据续期不能与旧版仅查询开关同时启用")
    renew = renew and not status_only
    if renew and (token_file.is_symlink() or not token_file.is_file()):
        raise TaskError("NO_AUTH", "续期需要常规凭据文件")
    if renew and config_file and token_file.samefile(config_file):
        raise TaskError("NO_AUTH", "凭据文件与配置文件须使用不同文件")
    offset = settings.get("timezone_offset")
    offset = "28800" if offset is None else str(offset)
    if not re.fullmatch(r"-?[0-9]{1,16}", offset):
        raise TaskError("NO_AUTH", "旧版时区偏移须为整数秒数")
    stack.enter_context(token_file_lock(token_file, renew and not dry_run))
    if token_file is not None:
        raw_accounts = read_local_file(token_file, 16 * 1024, "无法读取指定的旧版凭据文件")
    rows = [line.strip() for line in raw_accounts.splitlines() if line.strip()]
    if token_file is not None and len(rows) != 1:
        raise TaskError("NO_AUTH", "旧版凭据文件须只包含一个账号的原始凭据")
    return WebOptions(status_only, renew, random_window, offset, settings, token_file), rows


def parse_web_account(line, settings, from_file):
    details = {}
    prefix, separator, suffix = line.partition("|")
    if separator and not from_file:
        token = suffix.strip()
        if prefix.lstrip().startswith("{"):
            try:
                details = json.loads(prefix)
            except (ValueError, RecursionError):
                raise TaskError("NO_AUTH", "账号附加信息须为 JSON 对象") from None
            if not isinstance(details, dict) or details.keys() - {"user_id", "uuid", "device_id"}:
                raise TaskError("NO_AUTH", "账号附加信息仅接受 user_id、uuid、device_id")
        else:
            details = {"user_id": prefix}
    else:
        token = line
    if not re.fullmatch(r"[!-~]{1,8192}", token):
        raise TaskError("NO_AUTH", "缺少网页凭据或凭据格式错误")
    fields = []
    for key in ("user_id", "uuid", "device_id"):
        value = details.get(key, settings.get(key))
        if value is None:
            value = ""
        if type(value) not in (str, int):
            raise TaskError("NO_AUTH", "账号附加字段须为字符串或整数")
        fields.append(str(value).strip())
    return WebAccount(fields[0], token, fields[1], fields[2])


def wait_for_web_window(settings):
    zone = timezone(timedelta(hours=8))
    zone_name = settings.get("timezone")
    if ZoneInfo is not None and isinstance(zone_name, str) and zone_name:
        try:
            zone = ZoneInfo(zone_name)
        except (ValueError, ZoneInfoNotFoundError, OSError):
            pass

    def clock(key, default):
        try:
            return datetime.strptime(settings.get(key) or default, "%H:%M").time()
        except (TypeError, ValueError):
            return datetime.strptime(default, "%H:%M").time()

    start = clock("sign_window_start", "00:30")
    end = clock("sign_window_end", "02:00")
    if start == end:
        start, end = clock("", "00:30"), clock("", "02:00")
    now = datetime.now(zone)
    for day in (now.date(), now.date() - timedelta(days=1)):
        lower = datetime.combine(day, start, zone)
        upper = datetime.combine(day, end, zone)
        if upper < lower:
            upper += timedelta(days=1)
        if lower <= now <= upper:
            target = lower + timedelta(seconds=random.randint(0, int((upper - lower).total_seconds())))
            seconds = max(0, (target - now).total_seconds())
            log(f"旧版账号调度 · 计划于 {max(now, target):%H:%M:%S %z} 执行")
            if seconds:
                time.sleep(seconds)
            return
    log("旧版账号调度 · 当前在随机时段外，立即执行")


def jwt_expiry(token):
    parts = token.split(".")
    if len(parts) == 3:
        try:
            payload = parts[1]
            claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
            value = claims.get("exp") if isinstance(claims, dict) else None
            if isinstance(value, str) and re.fullmatch(r"[0-9]{1,16}", value):
                value = int(value)
            if type(value) is int and 0 < value < 10**16:
                return value
        except (ValueError, RecursionError):
            pass
    return None


def legacy_result():
    return {
        "ok": False, "result": "error", "message": "", "points": 0, "day_no": 0,
        "streak": 0, "expire_at_ms": None, "token_exp": None, "token_renewed": False,
        "user_id": None, "user_id_source": "none", "user_id_changed": False,
    }


def prepare_account(line, bearer, config, default_uid):
    try:
        if bearer:
            return parse_bearer_account(line, config)
        if config.signed_error:
            raise TaskError("NO_AUTH", config.signed_error)
        uid, token = parse_account(line, default_uid)
        return Account(uid, token, config.region, "Asia/Shanghai", "", False)
    except TaskError as exc:
        return exc


def validate_account(account):
    if isinstance(account, TaskError):
        raise account
    if isinstance(account, WebAccount):
        return "success", "凭据格式有效 · 国内版网页接口", account
    region = "国内版" if account.region == "cn" else "国际版"
    return "success", f"凭据格式有效 · {region}", account


def run_account(account, credentials, config, dry_run, timeline, results):
    account = timeline.step(CONFIG_STAGE, lambda: validate_account(account))
    timeline.skip(RENEW_STAGE, "规范账号未启用旧版续期")
    if isinstance(account.label, str):
        label = public_identity({"displayName": account.label}, credentials)
        if label:
            log(f"账号 {timeline.number} · 本地备注 {label}")
    if dry_run:
        timeline.skip(IDENTITY_STAGE, "断网预演")
        timeline.skip(STATUS_STAGE, "断网预演")
        timeline.skip(CLAIM_STAGE, "仅查询模式" if config.action == "status" else "断网预演")
        return {"result": "DRY_RUN", "report": "断网预演通过，账号配置有效"}

    def request(path, user_id, **kwargs):
        host = HOSTS[account.region]
        if account.bearer:
            return bearer_request(host, path, account.token, account.timezone, timeout=config.bearer_timeout, **kwargs)
        return signed_request(host, config.version, path, account.token, user_id, **kwargs)

    uid = account.uid
    if account.bearer:
        timeline.skip(IDENTITY_STAGE, "使用 Bearer 接口，必要时由签到面板提供账号身份")
    else:
        uid = timeline.step(IDENTITY_STAGE, lambda: lookup_identity(request, uid, credentials))
    outcome = timeline.step(STATUS_STAGE, lambda: read_status(request, uid, account.bearer, credentials))
    results.append(outcome["report"])
    if config.action == "auto":
        if outcome["result"] == "PENDING":
            result = timeline.step(CLAIM_STAGE, lambda: claim_reward(request, uid, account.bearer, outcome, credentials))
            results.append(result["report"])
            return result
        if account.bearer and outcome["result"] == "INACTIVE":
            def unavailable():
                raise TaskError("ERROR", "今日未到可领取状态")
            timeline.step(CLAIM_STAGE, unavailable)
    timeline.skip(CLAIM_STAGE, "仅查询模式" if config.action == "status" else outcome["report"])
    return outcome


def run_web_account(account, credentials, options, dry_run, timeline, results, legacy, business):
    account = timeline.step(CONFIG_STAGE, lambda: validate_account(account))
    if dry_run:
        timeline.skip(RENEW_STAGE, "断网预演" if options.renew else "凭据续期未开启")
        timeline.skip(IDENTITY_STAGE, "断网预演")
        timeline.skip(STATUS_STAGE, "断网预演")
        timeline.skip(CLAIM_STAGE, "仅查询模式" if options.status_only else "断网预演")
        return {"result": "DRY_RUN", "report": "断网预演通过，旧版账号配置有效"}

    token = account.token
    uid = account.uid
    legacy["token_exp"] = jwt_expiry(token)

    def request(path, user_id, **kwargs):
        return web_request(path, account, options.offset, token, user_id, **kwargs)

    def renew_token():
        nonlocal token
        response = request(RENEW_PATH, uid, method="POST")
        info = response.get("statusInfo")
        code = info.get("code") if isinstance(info, dict) else None
        data = response.get("data")
        fresh = data.get("token") if isinstance(data, dict) else None
        if type(code) is not int or code != 0 or not isinstance(fresh, str) or not re.fullmatch(r"[!-~]{1,8192}", fresh):
            raise TaskError("ERROR", "续期响应未确认新凭据，继续使用现有凭据")
        token = fresh
        legacy.update(token_renewed=True, token_exp=jwt_expiry(token))
        try:
            write_token(options.token_file, token)
        except OSError:
            raise TaskError("ERROR", "续期已确认，写回失败，本次继续使用续期凭据") from None
        return "success", "已续期并写回指定凭据文件", None

    def identify():
        try:
            response = request(IDENTITY_PATH, "")
            status = response.get("statusInfo")
            code = status.get("code") if isinstance(status, dict) else None
            if code is not None and (type(code) is not int or code != 0):
                raise TaskError("ERROR", "服务拒绝读取账号信息")
            data = business_data(response, require_code=False)
            user = data.get("userInfo")
            found = user.get("realUserID") if isinstance(user, dict) else None
            if type(found) not in (str, int) or not str(found).strip() or found in (0, "0"):
                raise TaskError("ERROR", "响应缺少有效账号标识")
        except ChallengeError:
            raise
        except TaskError as exc:
            if not uid:
                raise
            legacy["user_id_source"] = "config"
            return "warning", f"{exc}，使用本账号配置的备用标识查询签到", uid
        legacy.update(user_id_source="auto", user_id_changed=str(found) != uid)
        identity = public_identity(user, credentials | {token, str(found)})
        return "success", f"账号身份 {identity}" if identity else "已从服务识别账号", str(found)

    renewal_error = None
    if options.renew:
        try:
            timeline.step(RENEW_STAGE, renew_token)
        except ChallengeError:
            raise
        except TaskError as exc:
            renewal_error = exc
            results.append(str(exc))
        else:
            results.append("已续期并写回指定凭据文件")
    else:
        timeline.skip(RENEW_STAGE, "凭据续期未开启")
    uid = timeline.step(IDENTITY_STAGE, identify)
    secrets = credentials | {token, uid}
    outcome = timeline.step(STATUS_STAGE, lambda: read_status(request, uid, False, secrets, web=True))
    results.append(outcome["report"])
    legacy.update(day_no=outcome.get("day_no") or 0, streak=outcome.get("streak") or 0)
    business.update(state=outcome["report"], streak=legacy["streak"])
    if outcome.get("points") is not None:
        business["panel_points"] = outcome["points"]
    if options.status_only:
        timeline.skip(CLAIM_STAGE, "仅查询模式")
        legacy["result"] = "queried"
    elif outcome["result"] == "PENDING":
        outcome = timeline.step(CLAIM_STAGE, lambda: claim_reward(request, uid, False, outcome, secrets, web=True))
        results.append(outcome["report"])
        legacy.update(
            result="claimed" if outcome["result"] == "CLAIMED" else "already",
            points=outcome["points"] or 0, day_no=outcome["day_no"] or legacy["day_no"],
            streak=outcome["streak"] if outcome["streak"] is not None else legacy["streak"],
            expire_at_ms=outcome["expire_at_ms"],
        )
        business.update(state=outcome["report"], streak=legacy["streak"])
        if legacy["expire_at_ms"] is not None:
            business["expire_at_ms"] = legacy["expire_at_ms"]
    elif outcome["result"] == "ALREADY":
        timeline.step(CLAIM_STAGE, lambda: ("already", outcome["report"], None))
        legacy.update(result="already", points=outcome["points"] or 0)
    else:
        def unavailable():
            raise TaskError("ERROR", outcome["report"])
        timeline.step(CLAIM_STAGE, unavailable)

    legacy["message"] = outcome["report"]
    if renewal_error:
        raise renewal_error
    legacy["ok"] = True
    return outcome


def send_with(sender, title, body, system_api=False):
    if system_api:
        payload = {"title": title, "content": body}
        try:
            signature = inspect.signature(sender)
        except (TypeError, ValueError):
            result = sender(payload)
        else:
            positional = (((payload,), {}), ((title, body), {}))
            if next(iter(signature.parameters), None) in {"title", "subject"}:
                positional = positional[::-1]
            forms = (((), payload), *positional)
            for args, kwargs in forms:
                try:
                    signature.bind(*args, **kwargs)
                except TypeError:
                    continue
                result = sender(*args, **kwargs)
                break
            else:
                return False
    else:
        result = sender(title, body)
    if inspect.isawaitable(result):
        async def wait_for_result():
            return await result
        result = asyncio.run(wait_for_result())
    return result is not False


# 通知组件在独立进程中运行，统一限制耗时和输出。
PYTHON_NOTIFY = r"""
import importlib
import importlib.util
import json
from pathlib import Path
import runpy
import sys

script = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(script.parent))
send_with = runpy.run_path(str(script))["send_with"]
title, body = json.load(sys.stdin)

try:
    api = importlib.import_module("QLAPI")
except Exception:
    api = None
send = getattr(api, "systemNotify", None)
system_api = callable(send)
if not system_api:
    try:
        from notify import send
    except Exception:
        send = None
    if not callable(send):
        for filename in sys.argv[2:]:
            try:
                path = Path(filename).resolve()
                if not path.is_file():
                    continue
                sys.path.insert(0, str(path.parent))
                spec = importlib.util.spec_from_file_location("_qinglong_notify", path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                send = getattr(module, "send", None) or getattr(module, "notify", None)
            except Exception:
                continue
            if callable(send):
                break

if not callable(send):
    sys.exit(3)
try:
    delivered = send_with(send, title, body, system_api)
except BaseException:
    sys.exit(4)
sys.exit(0 if delivered else 4)
"""

JS_NOTIFY = r"""
const fs = require('fs');
const path = process.argv[1];
let helper;
try {
    helper = require(path);
} catch (_) {
    process.exit(3);
}
const send = typeof helper === 'function' ? helper : helper.sendNotify;
if (typeof send !== 'function') process.exit(3);
const [title, body] = JSON.parse(fs.readFileSync(0, 'utf8'));
Promise.resolve().then(() => send(title, body)).then(
    result => process.exitCode = result === false ? 4 : 0,
    () => process.exitCode = 4
);
"""


def notification_enabled():
    switch = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch not in SWITCH_ON | {"auto"}:
        return False
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in SWITCH_ON
    path = Path(__file__).resolve()
    selectors = {
        CATALOG_ID, INCOMING_CATALOG_ID, LEGACY_CATALOG_ID, path.name,
        "minimax_daily.py", "scripts/minimax_daily.py",
        "task_7b47bad6.js", "scripts/task_7b47bad6.js", "minimax_code_signin.js",
        "scripts/minimax_code_signin.js", "signin.ts", "signin", "candidate.js",
        "task_8282652a.py", "scripts/task_8282652a.py", "task_8282652a",
    }
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        if root in path.parents:
            selectors.add(path.relative_to(root).as_posix())
    if "scripts" in path.parts:
        index = len(path.parts) - 1 - path.parts[::-1].index("scripts")
        selectors.add(Path(*path.parts[index + 1:]).as_posix())
    patterns = re.split(r"[,;\s]+", selection.strip())
    return any(fnmatch.fnmatchcase(value.lower(), pattern.lower()) for pattern in patterns for value in selectors)


def notification_body(summary, status_label):
    lines = [
        f"账号总数 {summary['accounts']}，成功 {summary['accounts_success']}，"
        f"已完成 {summary['accounts_already_complete']}，失败 {summary['failed']}，"
        f"预演通过 {summary['dryRunPassed']}。",
        f"运行状态 {status_label}",
    ]
    for name, counts in summary["task_details"].items():
        lines.append(
            f"{name} · 成功 {counts['success']}，已完成 {counts['already_complete']}，"
            f"跳过 {counts['skipped']}，失败 {counts['failed']}"
        )
    lines.append(f"本次确认领取 {summary['awarded_points']} 积分")
    for account in summary["account_details"]:
        reports = "；".join(account["results"])
        lines.append(f"账号 {account['account']} · {reports}")
    if "configuration_error" in summary:
        lines.append(summary["configuration_error"])
    return "\n".join(lines)


def deliver_notification(body, offline):
    if offline:
        return "断网预演未投递"
    if not notification_enabled():
        return "已关闭或当前脚本未列入通知范围"

    api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    sender = getattr(api, "systemNotify", None)
    if callable(sender):
        with open(os.devnull, "w") as quiet, contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
            try:
                delivered = send_with(sender, TITLE, body, system_api=True)
            except BaseException:
                delivered = False
        return "已交给青龙通知组件" if delivered else "通知失败"

    credential_vars = {CREDENTIAL_ENV, UID_ENV, *CREDENTIAL_ALIASES, LEGACY_ENV, LEGACY_TOKEN_FILE, LEGACY_CONFIG_FILE}
    options = dict(
        input=json.dumps([TITLE, body], ensure_ascii=False).encode(),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20,
        env={key: value for key, value in os.environ.items() if key not in credential_vars},
    )
    roots = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    override = os.environ.get("QINGLONG_NOTIFY_DIR")
    if override:
        roots.insert(0, Path(override))
    paths = [str(root / "notify.py") for root in roots]
    try:
        code = subprocess.run(
            [sys.executable, "-B", "-c", PYTHON_NOTIFY, str(Path(__file__).resolve()), *paths],
            **options,
        ).returncode
        if code == 3:
            for root in roots:
                path = root / "sendNotify.js"
                if path.is_file():
                    code = subprocess.run(["node", "-e", JS_NOTIFY, str(path.resolve())], **options).returncode
                    if code != 3:
                        break
    except (OSError, subprocess.SubprocessError, ValueError):
        return "通知失败或不可用"
    return {0: "已交给青龙通知组件", 3: "青龙通知组件不可用"}.get(code, "通知失败")


def credential_rows(transport):
    alias = next((os.environ[name] for name in CREDENTIAL_ALIASES if os.environ.get(name, "").strip()), "")
    rows = [(line.strip(), True) for line in alias.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    for raw in os.environ.get(CREDENTIAL_ENV, "").splitlines():
        line = raw.strip()
        if not line or (transport == "bearer" and line.startswith("#")):
            continue
        prefix, delimiter, _ = line.partition("|")
        bearer = transport == "bearer" or (
            transport == "auto" and (line.startswith("{") or (delimiter and prefix.strip().lower() in HOSTS))
        )
        rows.append((line, bool(bearer)))
    return rows


def invocation(args, dry_values):
    if any(value not in SWITCH_ON | SWITCH_OFF | {""} for value in dry_values):
        raise TaskError("ERROR", "断网预演开关无效，请填写 1 或 0")
    scopes = [arg for arg in args if arg in {"--canonical-only", "--legacy-only"}]
    commands = [arg for arg in args if arg not in scopes]
    action = commands[0] if commands else "auto"
    if len(scopes) > 1 or len(commands) > 1 or action not in {"status", "auto"}:
        raise TaskError("ERROR", "可用命令为 auto 和 status，可任选一个账号范围开关")
    return action, scopes[0] if scopes else ""


def account_configuration(action, rows, transport):
    if transport not in {"auto", "signed", "bearer"}:
        raise TaskError("ERROR", "接口模式无效，请选择 auto、signed 或 bearer")

    region = os.environ.get("MINIMAX_SITE", "").strip().lower() or "cn"
    if region in {"global", "intl", "international", "en", "io"}:
        region = "en"
    version = os.environ.get("MINIMAX_DESKTOP_VERSION", "3.1.6").strip()
    signed_error = ""
    if region not in HOSTS:
        signed_error = "站点配置无效，请选择 cn 或 global"
    elif not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", version) or len(version) > 24:
        signed_error = "桌面版本格式无效"
    if signed_error and all(not bearer for _, bearer in rows):
        raise TaskError("ERROR", signed_error)

    bearer_region = os.environ.get("MINIMAX_CODE_REGION", "").strip().lower() or "cn"
    timezone = os.environ.get("MINIMAX_CODE_TIMEZONE", "").strip() or local_timezone()
    raw_timeout = os.environ.get("MINIMAX_CODE_TIMEOUT_MS", "").strip()
    timeout_ms = int(raw_timeout) if re.fullmatch(r"[0-9]{1,6}", raw_timeout) else 0
    bearer_timeout = timeout_ms / 1000 if 1000 <= timeout_ms <= 120000 else TIMEOUT
    return Configuration(action, region, bearer_region, timezone, version, bearer_timeout, signed_error)


def duplicate_conflict(first, current, action, web_options):
    if first.uid and current.uid and first.uid != current.uid:
        return True
    if isinstance(first, Account) and isinstance(current, Account):
        return (first.bearer, first.timezone) != (current.bearer, current.timezone)
    if isinstance(first, WebAccount) and isinstance(current, WebAccount):
        return (first.uuid, first.device_id) != (current.uuid, current.device_id)
    return action != "status" and (web_options.status_only or web_options.renew or web_options.random_window)


def unique_accounts(entries, action, web_options):
    result = []
    seen = {}
    conflicts = set()
    duplicates = 0
    for account, is_web in entries:
        if not isinstance(account, (Account, WebAccount)):
            result.append((account, is_web))
            continue
        site = "cn" if is_web else account.region
        key = (site, account.token)
        pos = seen.get(key)
        if pos is None:
            seen[key] = len(result)
            result.append((account, is_web))
            continue
        duplicates += 1
        if key in conflicts:
            continue
        first, first_is_web = result[pos]
        if duplicate_conflict(first, account, action, web_options):
            conflicts.add(key)
            result[pos] = (TaskError("NO_AUTH", "同地区同会话的账号设置或动作冲突，"
                                     "请保留一个配置或仅运行所需账号组"), first_is_web)
        elif type(first) is type(account) and not first.uid and account.uid:
            result[pos] = (account, is_web)
    return result, duplicates


def collect_accounts(action, scope, transport, dry_run, stack):
    entries = []
    issues = []
    config = web_options = None
    rows = credential_rows(transport) if scope != "--legacy-only" else []
    if rows:
        try:
            config = account_configuration(action, rows, transport)
        except TaskError as exc:
            issues.append(str(exc))
            entries.extend((exc, False) for _ in rows)
        else:
            default_uid = os.environ.get(UID_ENV, "").strip()
            if default_uid and len(rows) > 1:
                log("阶段 0 ⚠️ 规范多账号仅使用逐行配置或接口返回的用户 ID")
                default_uid = ""
            for line, bearer in rows:
                account = prepare_account(line, bearer, config, default_uid)
                entries.append((account, False))

    raw = os.environ.get(LEGACY_ENV, "")
    if scope != "--canonical-only" and (raw.strip() or os.environ.get(LEGACY_TOKEN_FILE)):
        try:
            web_options, web_rows = web_configuration(action, raw, dry_run, stack)
        except (OSError, ValueError, RuntimeError, ImportError):
            problem = TaskError("NO_AUTH", "无法准备旧版账号配置")
        except TaskError as exc:
            problem = exc
        else:
            problem = None
            settings = web_options.settings if len(web_rows) == 1 else {}
            for line in web_rows:
                try:
                    account = parse_web_account(line, settings, web_options.token_file is not None)
                except TaskError as exc:
                    account = exc
                entries.append((account, True))
        if problem is not None:
            issues.append(str(problem))
            configured_count = sum(bool(line.strip()) for line in raw.splitlines())
            entries.extend((problem, True) for _ in range(max(1, configured_count)))
    entries, duplicates = unique_accounts(entries, action, web_options)
    return entries, config, web_options, issues, duplicates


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


def main(args):
    started = time.monotonic()
    start_time = timestamp("%Y-%m-%d %H:%M:%S %z")
    dry_values = [os.environ.get(name, "").strip().lower() for name in ("MINIMAX_DRY_RUN", "MINIMAX_CODE_DRY_RUN")]
    dry_run = any(value in SWITCH_ON for value in dry_values)
    offline = any(value not in SWITCH_OFF | {""} for value in dry_values)
    transport = os.environ.get("MINIMAX_SIGNIN_TRANSPORT", "").strip().lower() or "auto"
    total = 0
    steps = dict(success=0, already=0, skipped=0, failed=0)
    task_details = {
        name: dict(success=0, already_complete=0, skipped=0, failed=0)
        for name in TASK_NAMES
    }
    account_details = []
    success = failed = config_failed = dry_passed = already = awarded = 0
    config_error = ""
    scope = ""
    service_stopped = False
    service_skipped = 0
    log(f"========== {TITLE} ==========")
    log(f"开始时间 {start_time}")
    mode = "断网预演" if dry_run else "正式运行"
    action_label = "仅查询" if "status" in args else "自动签到"
    log(f"运行模式 {mode} · {action_label}")
    log("阶段 0 检查运行配置")
    config_started = time.monotonic()
    business_results = []
    with contextlib.ExitStack() as stack:
        try:
            action, scope = invocation(args, dry_values)
            entries, config, web_options, issues, duplicates = collect_accounts(
                action, scope, transport, dry_run, stack,
            )
            if not entries:
                name = LEGACY_ENV if scope == "--legacy-only" else CREDENTIAL_ENV
                raise TaskError("NO_AUTH", f"请配置 {name} 或兼容凭据，每行一个账号")
        except Exception as exc:
            config_error = str(exc) if isinstance(exc, TaskError) else "读取运行配置时遇到错误"
            result_code = exc.result if isinstance(exc, TaskError) else "ERROR"
            log(f"阶段 0 ❌ {config_error} · 账号总数 0 · {time.monotonic() - config_started:.2f} 秒")
            emit({"result": result_code, "report": config_error})
            if scope == "--legacy-only":
                print("结果: " + json.dumps({**legacy_result(), "message": config_error}, ensure_ascii=False), flush=True)
            entries = []
        else:
            config_error = "；".join(issues)
            total = len(entries)
            legacy_total = sum(is_web for _, is_web in entries)
            log(f"阶段 0 {'⚠️' if issues else '✅'} 账号总数 {total} · 规范 {total - legacy_total} · "
                f"旧版 {legacy_total} · 重复配置 {duplicates} · {time.monotonic() - config_started:.2f} 秒")
        credentials = set()
        for account, _ in entries:
            if isinstance(account, Account):
                credentials.add(account.token)
            elif isinstance(account, WebAccount):
                credentials.update((account.token, account.uid, account.uuid, account.device_id))
        window_pending = bool(entries and web_options and web_options.random_window and not dry_run)
        for index, (account, is_web) in enumerate(entries, start=1):
            timeline = AccountLog(index, task_details)
            results = []
            legacy = legacy_result() if is_web else None
            business = {"account": index}
            account_status = "failed"
            if service_stopped:
                service_skipped += 1
                for stage_name in STAGES:
                    timeline.skip(stage_name,"服务要求验证或限制请求，停止后续尝试")
                for bucket in steps:
                    steps[bucket] += timeline.counts[bucket]
                timeline.finish()
                account_details.append({"account":index,"results":["服务已停止后续请求"]})
                business_results.append({**business,"status":"skipped","result":"SERVICE_STOPPED","awarded_points":0})
                continue
            try:
                if is_web:
                    if window_pending and isinstance(account, WebAccount):
                        wait_for_web_window(web_options.settings)
                        window_pending = False
                    result = run_web_account(account, credentials, web_options, dry_run, timeline, results, legacy, business)
                else:
                    result = run_account(account, credentials, config, dry_run, timeline, results)
            except TaskError as exc:
                service_stopped |= isinstance(exc, ChallengeError)
                failed += 1
                config_failed += exc.result == "NO_AUTH"
                result = {"result": exc.result, "report": str(exc)}
            except Exception:
                failed += 1
                result = {"result": "ERROR", "report": "账号执行遇到未预期错误"}
            else:
                if dry_run:
                    dry_passed += 1
                    account_status = "skipped"
                else:
                    success += 1
                    status_only = web_options.status_only if is_web else config.action == "status"
                    already_complete = result["result"] == "ALREADY" and not status_only
                    already += already_complete
                    account_status = "already_complete" if already_complete else "success"
            if result["result"] in {"NO_AUTH", "ERROR", "NO_SESSION", "NETWORK"}:
                for name in STAGES[timeline.stage:]:
                    timeline.skip(name, "前序阶段失败")
            if result["report"] not in results:
                results.append(result["report"])
            account_details.append({"account": index, "results": results})
            for key in steps:
                steps[key] += timeline.counts[key]
            timeline.finish()
            if is_web:
                earned = legacy["points"] if legacy["result"] == "claimed" else 0
            else:
                earned = (result["points"] or 0) if result["result"] == "CLAIMED" else 0
            awarded += earned
            business.update(status=account_status, result=result["result"], awarded_points=earned)
            for key in ("points", "day_no", "streak", "expire_at_ms"):
                value = result.get(key)
                if value is not None:
                    business[key] = value
            business_results.append(business)
            if is_web:
                if result["result"] == "NO_AUTH":
                    legacy["result"] = "no_token"
                legacy["message"] = result["report"]
                print("结果: " + json.dumps(legacy, ensure_ascii=False), flush=True)
            else:
                if total > 1:
                    result["account"] = index
                emit(result)
            if not dry_run and isinstance(account, Account) and account.bearer and index < total:
                time.sleep(ACCOUNT_GAP)

    if (config_error or (failed and config_failed == failed)) and not success and not dry_passed:
        status, status_label, code = "configuration-error", "配置错误", 2
    elif failed:
        status, status_label, code = (
            ("partial-failure", "部分账号失败", 1) if success or dry_passed else ("failure", "任务失败", 1)
        )
    elif dry_run:
        status, status_label, code = "dry-run", "断网预演通过", 0
    else:
        status, status_label, code = "success", "任务成功", 0

    summary = {
        "status": status, "mode": "dry-run" if dry_run else "live", "accounts": total,
        "success": success, "failed": failed, "steps": steps, "exitCode": code,
        "dryRunPassed": dry_passed, "task_details": task_details, "account_details": account_details,
        "dry_run": dry_run, "accounts_total": total, "accounts_success": success - already,
        "accounts_already_complete": already, "accounts_skipped": dry_passed + service_skipped, "accounts_failed": failed,
        "business_results": business_results, "awarded_points": awarded, "exit_code": code,
    }
    if config_error:
        summary["configuration_error"] = config_error
    body = notification_body(summary, status_label)
    footer, _ = random_text(dry_run=offline or status == "configuration-error" or service_stopped, timeout=3.0)
    try:
        notification = deliver_notification(body + "\n" + footer, offline)
    except Exception:
        notification = "通知失败"
    finish_time = timestamp("%Y-%m-%d %H:%M:%S %z")
    elapsed = round(time.monotonic() - started, 2)
    summary.update(
        notification=notification, startTime=start_time, finishTime=finish_time, durationSeconds=elapsed,
    )
    log("----------------------------------------")
    log("任务统计")
    for line in body.splitlines():
        log(line)
    log(f"子任务统计 · {format_counts(steps)}")
    log(f"结束时间 {finish_time} · 总耗时 {elapsed:.2f} 秒 · 通知 {notification}")
    log(f"最终状态 · {status_label}（退出码 {code}）")
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
