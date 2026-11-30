#!/usr/bin/env python3
# name: MiniMax Code 每日签到
# cron: 45 10 * * *
# qinglong-notification-tasks: 查询账号资料,查询签到状态,领取签到积分
# SPDX-License-Identifier: MIT
# 原作：L0NE-6，MiniMax-Daily v1.0.0
# Copyright (c) L0NE-6
# 合并参考：jk-uzi/minimax-proxy，src/signin.ts
# Copyright (c) 2026 LaoDing (dingminhua/dsh-connect-trae)
# Copyright (c) 2026 weixiaokuan123 (trae-proxy standalone adaptation)
# Copyright (c) jk-uzi / minimax-proxy contributors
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
脚本不读取或修改桌面端授权文件，不刷新令牌。MINIMAX_DRY_RUN=1 只做断网配置检查。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
import contextlib
import fnmatch
import hashlib
import http.client
import inspect
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import namedtuple
try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:
    ZoneInfo = None


TITLE = "MiniMax Code 每日签到"
CATALOG_ID = "9edd1c7fd0a8f1fa"
INCOMING_CATALOG_ID = "7b47bad620ba7931"
CREDENTIAL_ALIASES = ("MINIMAX_CODE_TOKEN", "MINIMAX_MCODE_TOKEN")
CREDENTIAL_ENV = "MINIMAX_ACCESS_TOKEN"
UID_ENV = "MINIMAX_REAL_USER_ID"
SWITCH_ON = {"1", "true", "yes", "on"}
SWITCH_OFF = {"0", "false", "no", "off"}
STATUS_PATH = "/minimax-cloud/api/v1/signin/status"
CLAIM_PATH = "/minimax-cloud/api/v1/signin/claim"
IDENTITY_PATH = "/v1/api/user/info"
TIMEOUT = 20
ACCOUNT_GAP = 1.2
MAX_RESPONSE_BYTES = 512 * 1024
ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌", "warning": "⚠️"}
HOSTS = {"cn": "https://agent.minimax.cn", "en": "https://agent.minimax.io"}
STAGES = ("校验账号配置", "查询账号资料", "查询签到状态", "领取签到积分")
TASK_NAMES = STAGES[1:]
Configuration = namedtuple("Configuration", "action region bearer_region timezone version bearer_timeout signed_error")
Account = namedtuple("Account", "uid token region timezone label bearer")


class TaskError(Exception):
    def __init__(self, result, report):
        super().__init__(report)
        self.result = result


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
    signature = hashlib.md5(f"{sec}I*7Cf%WZ#S&%1RlZJ&C2{body}".encode()).hexdigest()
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


def request_json(url, headers, method, body, timeout, accept_any_2xx=False):
    request = urllib.request.Request(
        url, data=body.encode() if method == "POST" else None, headers=headers, method=method,
    )
    # 请求目标固定，拒绝重定向，且不将携带凭据的请求交给环境代理。
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            code = response.status
            payload = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        code = exc.code
        exc.close()
        if code in (401, 403):
            raise TaskError("NO_SESSION", "登录态已失效，请更新访问令牌") from None
        raise TaskError("ERROR", f"服务返回 HTTP {code}") from None
    except (OSError, http.client.HTTPException):
        raise TaskError("NETWORK", "请求中断、超时或网络不可达") from None

    if code != 200 and not (accept_any_2xx and 200 <= code < 300):
        raise TaskError("ERROR", f"服务返回 HTTP {code}")
    if len(payload) > MAX_RESPONSE_BYTES:
        raise TaskError("ERROR", "接口响应超过大小限制")
    try:
        response = json.loads(payload)
    except (ValueError, RecursionError):
        raise TaskError("ERROR", "接口响应不是有效的 JSON") from None
    if not isinstance(response, dict):
        raise TaskError("ERROR", "接口响应结构异常")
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
        "phoneNumber", "phone_number", "deviceID", "deviceId", "device_id",
    )
    private_values = {
        str(user[key]) for key in private_fields
        if type(user.get(key)) in (str, int) and user[key]
    }
    for field in (
        "nickname", "nickName", "nick_name", "username", "userName", "user_name",
        "displayName", "display_name", "publicUID", "publicUid", "public_uid",
    ):
        value = user.get(field)
        if type(value) is int:
            value = str(value)
        if not isinstance(value, str) or not value.strip() or len(value) > 128:
            continue
        if any(unicodedata.category(char).startswith("C") for char in value):
            continue
        if value in private_values or any(secret in value for secret in credentials):
            continue
        if re.search(
            r"mmoat_|mmort_|eyJ[A-Za-z0-9_-]+\.|Bearer\s|(?:Cookie|Token|session)\s*[:=]",
            value, re.IGNORECASE,
        ):
            continue
        digits = re.sub(r"[\s()+.-]", "", value)
        if re.fullmatch(r"(?:86)?1[3-9][0-9]{9}", digits):
            continue
        if value.lstrip().startswith(("+", "(")) and re.fullmatch(r"[0-9]{7,15}", digits):
            continue
        return value
    return ""


def lookup_identity(request, uid, credentials):
    try:
        data = business_data(request(IDENTITY_PATH, uid or "0"), require_code=False)
        user = data.get("userInfo") or data.get("user_info")
        if not isinstance(user, dict):
            raise TaskError("ERROR", "接口未返回账号资料")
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


def summarize_panel(data, bearer):
    days = data.get("days")
    if not isinstance(days, list) or any(not isinstance(day, dict) for day in days):
        raise TaskError("ERROR", "签到接口缺少有效的签到日列表")
    markers = [day.get("is_today", False) for day in days]
    if any(type(marker) not in (int, bool) or marker not in (0, 1) for marker in markers):
        raise TaskError("ERROR", "签到日期标记无效")
    today = [day for day, is_today in zip(days, markers) if is_today]
    if len(today) > 1:
        raise TaskError("ERROR", "签到面板存在多条今日记录")
    if not today:
        report = "签到面板无今日项"
        return "success", report, {"result": "INACTIVE", "report": report}

    day = today[0]
    state = display_number(day, "status", bearer)
    known_states = (0, 1, 2, 3, 4) if bearer else (0, 1, 2, 3)
    if state not in known_states:
        raise TaskError("ERROR", "今日签到状态无法识别")
    day_no = display_number(day, "day_no", bearer)
    points = display_number(day, "points", bearer)
    streak = panel_streak(days, day, state, bearer)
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
        report = f"今日不可领取（{details}）"
    return status, report, {
        "result": result, "report": report, "day_no": day_no, "points": points, "streak": streak,
    }


def read_status(request, uid, bearer, credentials):
    data = business_data(request(STATUS_PATH, uid), require_code=not bearer, allow_missing_code=bearer)
    status, report, result = summarize_panel(data, bearer)
    user = data.get("userInfo") or data.get("user_info")
    identity = public_identity(user if isinstance(user, dict) else data, credentials)
    if identity:
        # 账号身份只用于运行日志，不进入匿名任务汇总。
        log(f"签到面板返回账号身份 {identity}")
    return status, report, result


def claim_reward(request, uid, bearer, before, credentials):
    data = business_data(
        request(CLAIM_PATH, uid, method="POST", body="{}"),
        require_code=not bearer, allow_missing_code=bearer,
    )
    outcome = data.get("claim_result")
    if type(outcome) is not int or outcome not in (1, 2):
        raise TaskError("ERROR", "领取接口未确认积分到账或已领取")
    points = display_number(data, "points")
    day = display_number(data, "day_no")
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
            _, _, after = summarize_panel(panel, bearer)
        except TaskError:
            log("⚠️ 领取回执中的签到面板无法核对，尝试只读查询")
    if outcome == 1 and after.get("result") != "ALREADY":
        try:
            _, _, after = read_status(request, uid, bearer, credentials)
        except TaskError:
            log("⚠️ 未能查询更新后的签到面板，保留已确认的领取结果")
    streak = after.get("streak") if after.get("result") == "ALREADY" else None
    if streak is not None:
        report += f"，已连签 {streak} 天"
    if points is None:
        if after.get("result") == "ALREADY" and after.get("points") is not None:
            report += f"，签到面板显示 {after['points']} 积分"
        elif before.get("points") is not None:
            report += f"，领取前面板显示可领 {before['points']} 积分"
    return status, report, {
        "result": result, "report": report, "points": points, "day_no": day, "streak": streak,
    }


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
    region = "国内版" if account.region == "cn" else "国际版"
    return "success", f"凭据格式有效 · {region}", account


def run_account(account, credentials, config, dry_run, timeline, results):
    account = timeline.step(STAGES[0], lambda: validate_account(account))
    if isinstance(account.label, str):
        label = public_identity({"displayName": account.label}, credentials)
        if label:
            log(f"账号 {timeline.number} · 本地备注 {label}")
    if dry_run:
        timeline.skip(STAGES[1], "断网预演")
        timeline.skip(STAGES[2], "断网预演")
        timeline.skip(STAGES[3], "仅查询模式" if config.action == "status" else "断网预演")
        return {"result": "DRY_RUN", "report": "断网预演通过，账号配置有效"}

    def request(path, user_id, **kwargs):
        host = HOSTS[account.region]
        if account.bearer:
            return bearer_request(host, path, account.token, account.timezone, timeout=config.bearer_timeout, **kwargs)
        return signed_request(host, config.version, path, account.token, user_id, **kwargs)

    uid = account.uid
    if account.bearer:
        timeline.skip(STAGES[1], "使用 Bearer 接口，必要时由签到面板提供账号身份")
    else:
        uid = timeline.step(STAGES[1], lambda: lookup_identity(request, uid, credentials))
    outcome = timeline.step(STAGES[2], lambda: read_status(request, uid, account.bearer, credentials))
    results.append(outcome["report"])
    if config.action == "auto":
        if outcome["result"] == "PENDING":
            result = timeline.step(STAGES[3], lambda: claim_reward(request, uid, account.bearer, outcome, credentials))
            results.append(result["report"])
            return result
        if account.bearer and outcome["result"] == "INACTIVE":
            def unavailable():
                raise TaskError("ERROR", "今日未到可领取状态")
            timeline.step(STAGES[3], unavailable)
    timeline.skip(STAGES[3], "仅查询模式" if config.action == "status" else outcome["report"])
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
    if switch in SWITCH_OFF:
        return False
    if switch in SWITCH_ON:
        return True
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return False
    path = Path(__file__).resolve()
    selectors = {
        CATALOG_ID, INCOMING_CATALOG_ID, path.name, "minimax_daily.py", "scripts/minimax_daily.py",
        "task_7b47bad6.js", "scripts/task_7b47bad6.js", "minimax_code_signin.js",
        "scripts/minimax_code_signin.js", "signin.ts", "signin", "candidate.js",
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
        f"账号总数 {summary['accounts']}，成功 {summary['success']}，失败 {summary['failed']}，"
        f"预演通过 {summary['dryRunPassed']}。",
        f"运行状态 {status_label}",
    ]
    for name, counts in summary["task_details"].items():
        lines.append(
            f"{name} · 成功 {counts['success']}，已完成 {counts['already_complete']}，"
            f"跳过 {counts['skipped']}，失败 {counts['failed']}"
        )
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

    credential_vars = {CREDENTIAL_ENV, UID_ENV, *CREDENTIAL_ALIASES}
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


def account_configuration(args, rows, transport, dry_values):
    if any(value not in SWITCH_ON | SWITCH_OFF | {""} for value in dry_values):
        raise TaskError("ERROR", "断网预演开关无效，请填写 1 或 0")
    if transport not in {"auto", "signed", "bearer"}:
        raise TaskError("ERROR", "接口模式无效，请选择 auto、signed 或 bearer")
    action = args[0] if args else "auto"
    if len(args) > 1 or action not in {"status", "auto"}:
        raise TaskError("ERROR", "命令无效，可用命令为 auto 和 status")
    if not rows:
        raise TaskError("NO_AUTH", f"请配置 {CREDENTIAL_ENV}，每行一个账号")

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


def main(args):
    started = time.monotonic()
    start_time = timestamp("%Y-%m-%d %H:%M:%S %z")
    dry_values = [os.environ.get(name, "").strip().lower() for name in ("MINIMAX_DRY_RUN", "MINIMAX_CODE_DRY_RUN")]
    dry_run = any(value in SWITCH_ON for value in dry_values)
    offline = any(value not in SWITCH_OFF | {""} for value in dry_values)
    transport = os.environ.get("MINIMAX_SIGNIN_TRANSPORT", "").strip().lower() or "auto"
    rows = credential_rows(transport)
    total = len(rows)
    steps = dict(success=0, already=0, skipped=0, failed=0)
    task_details = {
        name: dict(success=0, already_complete=0, skipped=0, failed=0)
        for name in TASK_NAMES
    }
    account_details = []
    success = failed = config_failed = dry_passed = 0
    config_error = ""
    log(f"========== {TITLE} ==========")
    log(f"开始时间 {start_time}")
    mode = "断网预演" if dry_run else "正式运行"
    action_label = "仅查询" if args == ["status"] else "自动签到"
    log(f"运行模式 {mode} · {action_label} · 读取账号行 {total}")
    log("阶段 0 检查运行配置")
    config_started = time.monotonic()
    try:
        config = account_configuration(args, rows, transport, dry_values)
    except TaskError as exc:
        config_error = str(exc)
        failed = total
        log(f"阶段 0 ❌ {exc} · {time.monotonic() - config_started:.2f} 秒")
        for counts in task_details.values():
            counts["skipped"] = total
        emit({"result": exc.result, "report": config_error})
    else:
        default_uid = os.environ.get(UID_ENV, "").strip()
        if default_uid and total > 1:
            log("阶段 0 ⚠️ 多账号仅使用逐行配置或接口返回的用户 ID")
            default_uid = ""
        accounts = []
        seen = set()
        for line, bearer in rows:
            account = prepare_account(line, bearer, config, default_uid)
            if not isinstance(account, TaskError):
                key = account.region, account.token
                if key in seen:
                    continue
                seen.add(key)
            accounts.append(account)
        credentials = {token for _, token in seen}
        total = len(accounts)
        log(f"阶段 0 ✅ 运行配置已读取 · 账号总数 {total} · 重复账号 {len(rows) - total} · "
            f"{time.monotonic() - config_started:.2f} 秒")
        for index, account in enumerate(accounts, start=1):
            timeline = AccountLog(index, task_details)
            results = []
            try:
                result = run_account(account, credentials, config, dry_run, timeline, results)
            except TaskError as exc:
                failed += 1
                config_failed += exc.result == "NO_AUTH"
                result = {"result": exc.result, "report": str(exc)}
            except Exception:
                failed += 1
                result = {"result": "ERROR", "report": "账号执行遇到未预期错误"}
            else:
                if dry_run:
                    dry_passed += 1
                else:
                    success += 1
            if result["result"] in {"NO_AUTH", "ERROR", "NO_SESSION", "NETWORK"}:
                for name in STAGES[timeline.stage:]:
                    timeline.skip(name, "前序阶段失败")
            if not results or results[-1] != result["report"]:
                results.append(result["report"])
            account_details.append({"account": index, "results": results})
            for key in steps:
                steps[key] += timeline.counts[key]
            timeline.finish()
            if total > 1:
                result["account"] = index
            emit(result)
            if not dry_run and isinstance(account, Account) and account.bearer and index < total:
                time.sleep(ACCOUNT_GAP)

    if config_error or (failed and config_failed == failed and not success and not dry_passed):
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
        "success": success + dry_passed, "failed": failed, "steps": steps, "exitCode": code,
        "dryRunPassed": dry_passed, "task_details": task_details, "account_details": account_details,
    }
    if config_error:
        summary["configuration_error"] = config_error
    body = notification_body({**summary, "success": success}, status_label)
    try:
        notification = deliver_notification(body, offline)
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
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
