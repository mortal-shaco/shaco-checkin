#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: Buddy 加油站积分助手
# cron: 21 8,12,16,20 * * *
# SPDX-License-Identifier: MIT
# 上游项目：wh930303/buddy-credits，scripts/buddy_credits.py
# 上游许可：MIT，https://github.com/wh930303/buddy-credits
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
"""在青龙维护 WorkBuddy 加油站的签到、旅行和成长计划。

在自己的 WorkBuddy 客户端登录后，从当前会话导出 account.uid 与
auth.accessToken，在青龙设置 BUDDY_CREDITS_ACCOUNTS，每行 uid|accessToken，
或粘贴每行一个包含 account、auth 的紧凑 JSON 对象。企业账号用 JSON 保留
account.enterpriseId。凭据过期后更新该值。直接运行等同于 run。

设 BUDDY_CREDITS_DRY_RUN=1 或传 --dry-run，可离线核对账号格式、行动和通知计划。
新旅行派遣和自动接受新任务默认关闭，可分别用 --depart 和 --accept-tasks 开启。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import fnmatch
import http.client
import importlib
import importlib.util
import json
import os
import random
import re
import signal
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path

DISPLAY_NAME = "Buddy 加油站积分助手"
SKILL_NAME = "buddy-credits"
VERSION = "1.1.0"
CATALOG_ID = "b9568e36a63bbfb0"
APPLICATION_KEY = "wh930303/buddy-credits::buddy"

ENDPOINTS = ("https://copilot.tencent.com", "https://www.codebuddy.cn")
API_CHECKIN_STATUS = "/v2/billing/meter/checkin-activity-status"
API_CHECKIN_CLAIM = "/v2/billing/meter/daily-checkin"
API_TRAVEL_CONFIG = "/v2/activity/growth/buddy/travel/config"
API_TRAVEL_STATUS = "/v2/activity/growth/buddy/travel/status"
API_TRAVEL_DEPART = "/v2/activity/growth/buddy/travel/depart"
API_TRAVEL_CLAIM = "/v2/activity/growth/buddy/travel/claim"
API_BUDDY_INFO = "/v2/activity/growth/buddy/info"
API_TASKS = "/v2/activity/growth/tasks"
API_TASK_ACCEPT = "/v2/activity/growth/tasks/accept"
API_TASK_CLAIM = "/v2/activity/growth/tasks/{task_code}/claim"
READ_PATHS = {API_CHECKIN_STATUS, API_TRAVEL_CONFIG, API_TRAVEL_STATUS, API_BUDDY_INFO, API_TASKS}

REQUEST_TIMEOUT = 20
MAX_RESPONSE_BYTES = 1024 * 1024
CST = timezone(timedelta(hours=8))
ON = {"1", "true", "yes", "on"}
OFF = {"0", "false", "no", "off"}
STATUS_ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "warning": "⚠️", "failure": "❌"}
MODULES = {"checkin": "每日签到", "travel": "Buddy 旅行", "buddy": "搭档信息", "tasks": "成长计划"}
MODULE_ALIASES = {"signin": "checkin", "签到": "checkin", "旅行": "travel", "task": "tasks", "任务": "tasks"}
ACCOUNT_ENV = "BUDDY_CREDITS_ACCOUNTS"
_SECRET_VALUES = ()
_LOGIN_UID = ""
_PHONE = re.compile(r"(?<!\d)(?:\+?86[ -]?)?1[3-9]\d(?:[ -]?\d){8}(?!\d)")
_UUID = re.compile(r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", re.I)
_LABELED_SECRET = re.compile(
    r"\b(?:bearer\s+\S+|(?:cookie|(?:access|refresh)[_-]?token|token|session|signature|"
    r"device[_-]?id|phone|mobile)\s*[:=]\s*\S+)", re.I
)


def now_cst():
    return datetime.now(CST)


def public_text(value):
    """只处理调用方选定的可展示字段。"""
    if not isinstance(value, str):
        return ""
    for secret in _SECRET_VALUES:
        value = value.replace(secret, "[已隐藏]")
    if _LOGIN_UID:
        value = re.sub(r"(?<!\w)" + re.escape(_LOGIN_UID) + r"(?!\w)", "[已隐藏]", value)
    value = _PHONE.sub("[已隐藏]", value)
    value = _UUID.sub("[已隐藏]", value)
    value = _LABELED_SECRET.sub("[已隐藏]", value)
    value = re.sub(r"https?://\S+", "[链接已隐藏]", value, flags=re.I)
    return "".join(character if character.isprintable() else repr(character)[1:-1] for character in value)


def identity_text(value, public_uid=False):
    if public_uid and type(value) is int:
        value = str(value)
    if not isinstance(value, str) or not value.strip():
        return ""
    if _PHONE.search(value) or _LABELED_SECRET.search(value) or any(secret in value for secret in _SECRET_VALUES):
        return ""
    if not public_uid and (_UUID.search(value) or (_LOGIN_UID and value == _LOGIN_UID)):
        return ""
    if value.isprintable():
        return value
    return json.dumps(value, ensure_ascii=False)[1:-1]


class ConfigError(Exception):
    pass


class ApiError(Exception):
    def __init__(self, message, code=None, exit_code=1):
        super().__init__(message)
        self.code = code
        self.exit_code = exit_code


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self, session, emit, verbose=False):
        self.emit = emit
        self.verbose = verbose
        self.last_call = 0.0
        self.nickname = ""
        self.public_uid = ""
        proxy_configured = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
        proxy_handler = urllib.request.ProxyHandler() if proxy_configured else urllib.request.ProxyHandler({})
        self.opener = urllib.request.build_opener(proxy_handler, NoRedirect())
        self.headers = {
            "Authorization": "Bearer " + session["token"],
            "X-User-Id": session["uid"],
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": f"{SKILL_NAME}/{VERSION}",
        }
        if session["enterprise"]:
            self.headers["X-Enterprise-Id"] = session["enterprise"]
            self.headers["X-Tenant-Id"] = session["enterprise"]

    def capture_identity(self, payload):
        if not isinstance(payload, dict):
            return
        account = payload.get("account")
        sources = (account, payload) if isinstance(account, dict) else (payload,)
        for source in sources:
            fields = ("nickname", "display_name", "displayName", "username", "userName")
            if source is account:
                fields += ("name",)
            for key in fields:
                name = identity_text(source.get(key))
                if name and not self.nickname:
                    self.nickname = name
                    self.emit(f"账号名称 {name}")
            for key in ("public_uid", "publicUid", "publicUID"):
                uid = identity_text(source.get(key), public_uid=True)
                if uid and not self.public_uid:
                    self.public_uid = uid
                    self.emit(f"公开 UID {uid}")

    def request(self, path, method="GET", body=None):
        read_only = path in READ_PATHS
        data = json.dumps({} if body is None else body).encode("utf-8")
        last_error = ApiError("服务暂时不可达", exit_code=3)
        for server_number, endpoint in enumerate(ENDPOINTS, 1):
            for attempt in range(3 if read_only else 1):
                time.sleep(max(0, 0.5 - (time.monotonic() - self.last_call)))
                self.last_call = time.monotonic()
                if self.verbose:
                    self.emit(f"{method} 请求，服务 {server_number}，第 {attempt + 1} 次尝试")
                request = urllib.request.Request(endpoint + path, data=data, method=method, headers=self.headers)
                try:
                    with self.opener.open(request, timeout=REQUEST_TIMEOUT) as response:
                        if not 200 <= response.status < 300:
                            raise ApiError("服务返回异常 HTTP 状态")
                        raw = response.read(MAX_RESPONSE_BYTES + 1)
                except urllib.error.HTTPError as exc:
                    status = exc.code
                    exc.close()
                    if status in (401, 403):
                        raise ApiError("服务拒绝登录或账号权限不足", code=status, exit_code=2) from None
                    last_error = ApiError(f"服务返回 HTTP {status}", code=status, exit_code=3 if status >= 500 else 1)
                    if read_only and status == 404:
                        break
                    if not read_only or (status not in (408, 429) and status < 500):
                        raise last_error from None
                except (OSError, http.client.HTTPException):
                    last_error = ApiError(
                        "服务暂时不可达" if read_only else "请求中断，变更结果未确认",
                        exit_code=3,
                    )
                    if not read_only:
                        raise last_error from None
                else:
                    if len(raw) > MAX_RESPONSE_BYTES:
                        raise ApiError("服务响应超出大小限制")
                    try:
                        payload = json.loads(raw)
                    except (UnicodeError, ValueError):
                        raise ApiError("服务响应不是有效 JSON") from None
                    if not isinstance(payload, dict) or type(payload.get("code")) is not int:
                        raise ApiError("服务响应缺少可验证的业务状态码")
                    code = payload["code"]
                    if code != 0:
                        raise ApiError("服务拒绝本次操作", code=code, exit_code=2 if code == 401 else 1)
                    result = payload.get("data")
                    if result is not None and not isinstance(result, dict):
                        raise ApiError("服务返回了无法识别的数据结构")
                    self.capture_identity(payload)
                    self.capture_identity(result)
                    return result
                if attempt < 2:
                    time.sleep(2 ** attempt)
        raise last_error


def header_value(value):
    if type(value) is int:
        value = str(value)
    if not isinstance(value, str) or not value or any(not 33 <= ord(character) <= 126 for character in value):
        raise ConfigError("账号凭据格式无效")
    return value


def session_from_json(document):
    account = document.get("account") if isinstance(document, dict) else None
    auth = document.get("auth") if isinstance(document, dict) else None
    if not isinstance(account, dict) or not isinstance(auth, dict):
        raise ConfigError("会话 JSON 必须包含 account 和 auth")
    expiry = auth.get("expiresAt") or 0
    if type(expiry) is not int or expiry < 0:
        raise ConfigError("会话过期时间必须是毫秒时间戳")
    enterprise = account.get("enterpriseId")
    return {
        "uid": header_value(account.get("uid")),
        "token": header_value(auth.get("accessToken")),
        "enterprise": "" if enterprise in (None, "") else header_value(enterprise),
        "expiry": expiry,
    }


def parse_account(line):
    if line.startswith("{"):
        try:
            return session_from_json(json.loads(line))
        except ValueError:
            raise ConfigError("会话 JSON 格式无效") from None
    uid, separator, token = line.partition("|")
    if not separator:
        raise ConfigError("账号行必须采用 uid|accessToken 或会话 JSON")
    return {"uid": header_value(uid.strip()), "token": header_value(token), "enterprise": "", "expiry": 0}


def account_inputs(dry_run):
    lines = [line.strip() for line in os.environ.get(ACCOUNT_ENV, "").splitlines() if line.strip()]
    if lines:
        return [(line, False) for line in lines]
    auth_file = os.environ.get("BUDDY_CREDITS_AUTH_FILE")
    if auth_file:
        if dry_run:
            raise ConfigError(f"离线预演请用 {ACCOUNT_ENV} 提供占位账号")
        return [(auth_file, True)]
    raise ConfigError(f"缺少 {ACCOUNT_ENV}")


def load_account(value, from_file):
    if not from_file:
        return parse_account(value)
    try:
        with open(value, encoding="utf-8") as handle:
            return session_from_json(json.load(handle))
    except (ValueError, OSError, UnicodeError):
        raise ConfigError("无法读取指定的会话文件") from None


def _object(value, label):
    if not isinstance(value, dict):
        raise ApiError(f"{label}响应格式异常")
    return value


def _integer(data, key, default=None):
    value = data.get(key)
    if value is None:
        return default
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 18:
        value = int(value)
    if type(value) is not int or not 0 <= value <= 10**18:
        raise ApiError("接口返回的计数或积分格式异常")
    return value


def _number(data, key, default=None):
    value = data.get(key)
    if value is None:
        return default
    if type(value) not in (int, float) or not 0 <= value <= 10**18:
        raise ApiError("接口返回的旅行时间格式异常")
    return value


def _boolean(data, key, default=None):
    value = data.get(key)
    if value is None:
        return default
    if type(value) is bool or (type(value) is int and value in (0, 1)):
        return bool(value)
    raise ApiError("接口返回的状态标记格式异常")


def _reward(data, *keys):
    for key in keys:
        value = _integer(data, key)
        if value is not None:
            return value
    raise ApiError("接口未返回可核对的领取积分")


def _result(result, outcome, message, error=None, exit_code=1):
    result.update(outcome=outcome, message=message)
    if error is not None:
        result.update(error=error, exit_code=exit_code)
    return result


def read_checkin(client, emit):
    data = _object(client.request(API_CHECKIN_STATUS, "POST", {}), "签到状态")
    active = _boolean(data, "active")
    checked = _boolean(data, "today_checked_in", False if active is False else None)
    if active is None or checked is None:
        raise ApiError("签到状态缺少活动或今日签到标记")
    result = {
        "module": "checkin",
        "active": active,
        "already_checked": checked,
        "theme_name": public_text(data.get("theme_name")),
        "season": public_text(data.get("season")) if isinstance(data.get("season"), str) else _integer(data, "season"),
        "credits_gained": 0,
        "action": "skipped",
    }
    for key in ("streak_days", "daily_credit", "today_credit", "total_credits", "week_checkin_days", "streak_bonus_credit"):
        result[key] = _integer(data, key, 0)
    emit(f"签到状态查询成功 · 连签 {result['streak_days']} 天 · 累计 {result['total_credits']} 积分")
    return result


def mod_checkin(client, args, emit):
    result = read_checkin(client, emit)
    if result["already_checked"]:
        return _result(result, "already", f"今日已签到，连签 {result['streak_days']} 天")
    if not result["active"]:
        return _result(result, "skipped", "签到活动未开启")
    try:
        data = _object(client.request(API_CHECKIN_CLAIM, "POST", {}), "签到领取")
        if _boolean(data, "today_checked_in") is False:
            raise ApiError("签到响应未确认今日签到")
        credit = _reward(data, "credit", "credits", "reward_credit")
        streak = _integer(data, "streak_days", result["streak_days"] + 1)
        total = _integer(data, "total_credits", result["total_credits"])
    except ApiError as error:
        emit("签到领取结果待确认，查询今日签到状态", "warning")
        try:
            checked = read_checkin(client, emit)
        except ApiError as status_error:
            return _result(result, "failure", "签到结果未能确认", str(error), max(error.exit_code, status_error.exit_code))
        if checked["already_checked"]:
            return _result(checked, "already", f"回读确认今日已签到，连签 {checked['streak_days']} 天")
        return _result(checked, "failure", "签到失败，回读显示今日未签到", str(error), error.exit_code)
    result.update(action="claimed", already_checked=True, credits_gained=credit, streak_days=streak, total_credits=total)
    return _result(result, "success", f"签到成功，获得 {credit} 积分，连签 {streak} 天")


def _travel_state(data):
    data = _object(data, "旅行状态")
    if data.get("state") not in ("idle", "traveling", "arrived"):
        raise ApiError("旅行接口未返回已知状态")
    _boolean(data, "daily_limit_reached")
    _number(data, "arrive_at")
    _number(data, "server_now")
    return data


def read_travel(client, emit):
    data = _travel_state(client.request(API_TRAVEL_STATUS, "GET"))
    labels = {"idle": "空闲", "traveling": "旅行中", "arrived": "已到达"}
    emit(f"旅行状态查询成功 · {labels[data['state']]}")
    return data


def _travel_locations(client, emit):
    data = _object(client.request(API_TRAVEL_CONFIG, "GET"), "旅行配置")
    if not isinstance(data.get("locations"), list):
        raise ApiError("旅行配置未返回地点列表")
    locations = []
    for location in data["locations"]:
        location = _object(location, "旅行地点")
        identifier = _integer(location, "id")
        if not identifier:
            raise ApiError("旅行地点缺少有效编号")
        locations.append({
            "id": identifier,
            "name": public_text(location.get("name")),
            "code": public_text(location.get("code")),
            "reward_credit_max": _integer(location, "reward_credit_max", 0),
            "duration_hours_min": _number(location, "duration_hours_min", 0),
        })
    emit(f"旅行配置查询成功 · {len(locations)} 个地点")
    return locations


def _pick_location(locations, strategy):
    if not locations:
        raise ApiError("旅行配置暂无可选地点")
    if strategy.startswith("fixed:"):
        identifier = int(strategy.split(":", 1)[1])
        for location in locations:
            if location["id"] == identifier:
                return location
        raise ApiError("固定旅行地点不在可选列表中")
    if strategy == "random":
        return random.choice(locations)
    return max(locations, key=lambda location: (location["reward_credit_max"], -location["duration_hours_min"]))


def _location_name(data):
    location = data.get("location")
    return public_text(location.get("name")) if isinstance(location, dict) else ""


def _travel_waiting(data, name):
    arrive_at = _number(data, "arrive_at")
    server_now = _number(data, "server_now") or time.time()
    return {"remain_seconds": max(0, int(arrive_at - server_now)) if arrive_at else None, "location": name}


def _travel_claim(client, data, result, emit):
    claim = _object(client.request(API_TRAVEL_CLAIM, "POST", {}), "旅行领取")
    credit = _reward(claim, "reward_credit")
    name = _location_name(data)
    result["credits_gained"] += credit
    result["rounds"].append({"action": "claim", "credit": credit, "location": name})
    result["waiting_for"] = None
    emit(f"领取旅行奖励成功 · {name or '旅行地点'} · +{credit} 积分")
    letter = claim.get("letter")
    if isinstance(letter, dict):
        postcard = {"location": name, "text": public_text(letter.get("text")), "guide_text": public_text(letter.get("guide_text"))}
        if postcard["text"] or postcard["guide_text"]:
            result["letters"].append(postcard)
            excerpt = (postcard["text"] or postcard["guide_text"])[:80]
            emit(f"明信片 · {name or '旅行地点'} · {excerpt}")
    if claim.get("state") in ("idle", "traveling", "arrived"):
        result["state"] = claim["state"]


def _travel_depart(client, location, emit):
    try:
        data = _travel_state(client.request(API_TRAVEL_DEPART, "POST", {"location_id": location["id"]}))
        if data["state"] not in ("traveling", "arrived"):
            raise ApiError("出发响应未确认启程")
        _number(data, "duration_hours")
        return data, False
    except ApiError as error:
        emit("出发结果待确认，查询当前旅行状态", "warning")
        try:
            data = read_travel(client, emit)
        except ApiError as status_error:
            raise ApiError(str(error), exit_code=max(error.exit_code, status_error.exit_code)) from None
        if data["state"] in ("traveling", "arrived") or _boolean(data, "daily_limit_reached", False):
            return data, True
        raise error


def mod_travel(client, args, emit):
    result = {"module": "travel", "rounds": [], "credits_gained": 0, "letters": [], "state": "", "waiting_for": None, "locations": []}
    deadline = time.monotonic() + 6 * 3600
    wait_deadline = None
    polls = 0
    departures_blocked = False
    locations = []
    config_error = None
    name = ""
    outcome = "skipped"
    message = "旅行操作达到本轮上限"
    try:
        data = read_travel(client, emit)
        try:
            locations = _travel_locations(client, emit)
            result["locations"] = [{key: location[key] for key in ("id", "name", "code")} for location in locations]
        except ApiError as error:
            config_error = error
            emit(f"旅行地点配置查询失败 · {error}", "warning")
        while len(result["rounds"]) < 8 and time.monotonic() < deadline:
            state = result["state"] = data["state"]
            if state == "arrived":
                _travel_claim(client, data, result, emit)
                outcome = "success"
                if not args.depart or departures_blocked:
                    message = f"旅行奖励已领取，共获得 {result['credits_gained']} 积分"
                    break
                if len(result["rounds"]) >= 8:
                    break
                data = read_travel(client, emit)
                result["state"] = data["state"]
                if data["state"] == "arrived":
                    message = "已领取旅行奖励，状态仍显示已到达，本轮停止后续旅行操作"
                    emit(message, "warning")
                    break
                wait_deadline, polls = None, 0
                continue
            if state == "traveling":
                name = _location_name(data) or name or "途中"
                result["waiting_for"] = _travel_waiting(data, name)
                remain = result["waiting_for"]["remain_seconds"]
                if remain is None:
                    if args.wait:
                        raise ApiError("旅行状态未提供有效到达时间，无法安排等待")
                    message = f"Buddy 正在「{name}」旅行，接口未返回到达时间"
                    break
                hours, minutes = divmod(remain // 60, 60)
                message = f"Buddy 正在「{name}」旅行，预计 {hours} 小时 {minutes} 分钟后到达"
                if not args.wait:
                    break
                if wait_deadline is None:
                    wait_deadline = min(deadline, time.monotonic() + 4 * 3600)
                delay = remain + 3
                if delay > wait_deadline - time.monotonic() or polls >= 3:
                    message += "，达到本轮等待限制"
                    break
                emit(f"等待旅行到达 · {delay} 秒", "warning")
                time.sleep(delay)
                data = read_travel(client, emit)
                polls += 1
                continue
            result["waiting_for"] = None
            if _boolean(data, "daily_limit_reached", False):
                if outcome == "skipped":
                    outcome = "already"
                message = "今日旅行次数已达上限"
                break
            if not args.depart or departures_blocked:
                message = "旅行空闲，未启用新的出发操作"
                break
            if config_error is not None:
                raise config_error
            location = _pick_location(locations, args.location or "max_reward")
            data, recovered = _travel_depart(client, location, emit)
            result["state"] = data["state"]
            name = _location_name(data)
            if recovered:
                departures_blocked = True
                if outcome == "skipped":
                    outcome = "already"
                emit("回读确认旅行已开始、已到达或今日次数已耗尽", "already")
                continue
            name = name or location["name"] or "指定地点"
            result["rounds"].append({"action": "depart", "location": name, "duration_hours": _number(data, "duration_hours")})
            outcome = "success"
            emit(f"已派 Buddy 前往「{name}」")
        return _result(result, outcome, message)
    except ApiError as error:
        return _result(result, "failure", f"旅行处理失败 · {error}", str(error), error.exit_code)


def read_buddy(client, emit):
    data = _object(client.request(API_BUDDY_INFO, "GET"), "Buddy 信息")
    buddy = _object(data.get("buddy"), "Buddy 资料")
    result = {key: public_text(buddy.get(key)) for key in ("name", "personality", "rarity", "soul_desc")}
    if not any(isinstance(buddy.get(key), str) and buddy[key].strip() for key in result):
        raise ApiError("Buddy 接口未返回可核对的资料")
    result.update(module="buddy", ok=True, soul_desc=result["soul_desc"][:80])
    return result


def mod_buddy(client, args, emit):
    result = read_buddy(client, emit)
    profile = " · ".join(value for value in (result["name"], result["rarity"], result["personality"]) if value)
    message = f"Buddy 资料查询成功 · {profile}" if profile else "Buddy 资料查询成功"
    return _result(result, "success", message)


def read_tasks(client, emit):
    data = _object(client.request(API_TASKS, "GET"), "任务列表")
    tasks = data.get("tasks")
    if not isinstance(tasks, list):
        raise ApiError("接口未返回任务列表")
    emit(f"任务列表查询成功 · {len(tasks)} 个任务")
    return tasks


def _task_code(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 128 or value in (".", ".."):
        raise ApiError("接口返回的任务编号格式异常")
    if not value.isascii() or any(not (char.isalnum() or char in "_.-") for char in value):
        raise ApiError("接口返回的任务编号格式异常")
    return value


def _accept_status(task):
    status = task.get("accept_status")
    if not isinstance(status, str) or not status:
        raise ApiError("接口未返回任务状态")
    return status


def _accepted_codes(client, codes, emit):
    confirmed = set()
    requested = set(codes)
    accepted_statuses = {"accepted", "completed", "claimed"}
    failure = None
    try:
        response = _object(client.request(API_TASK_ACCEPT, "POST", {"task_codes": codes}), "接受任务")
        results = response.get("results")
        if not isinstance(results, list):
            raise ApiError("接口未返回逐项接受结果")
        seen = set()
        for item in results:
            if not isinstance(item, dict) or not isinstance(item.get("task_code"), str):
                continue
            code = item["task_code"]
            if code not in requested:
                continue
            if code in seen:
                confirmed.discard(code)
                continue
            seen.add(code)
            status = item.get("accept_status")
            ok = item.get("ok", item.get("success"))
            business_code = item.get("code")
            code_ok = (type(business_code) is int and business_code == 0) or business_code == "0"
            accepted = isinstance(status, str) and status in accepted_statuses
            if (ok is not None and ok is not True) or (business_code is not None and not code_ok):
                continue
            if (status is None or accepted) and (ok is True or code_ok or accepted):
                confirmed.add(code)
    except ApiError as error:
        failure = error
    if len(confirmed) != len(codes):
        emit("接受结果待确认，查询任务当前状态", "warning")
        try:
            for item in read_tasks(client, emit):
                if not isinstance(item, dict):
                    continue
                code = item.get("task_code")
                status = item.get("accept_status")
                if isinstance(code, str) and code in requested and isinstance(status, str) and status in accepted_statuses:
                    confirmed.add(code)
        except ApiError as error:
            failure = error if failure is None or error.exit_code > failure.exit_code else failure
    return confirmed, failure


def mod_tasks(client, args, emit):
    tasks = read_tasks(client, emit)
    result = {
        "module": "tasks", "total": len(tasks), "claimed": [], "pending_accept": [], "in_progress": [],
        "claimable_credits": 0, "credits_gained": 0, "accepted": [], "errors": [],
    }
    exit_code = 1
    by_code = {}
    to_accept = []
    to_claim = []
    previously_claimed = 0
    changed = 0

    def record_failure(message, code="", failure_exit=1):
        nonlocal exit_code
        exit_code = max(exit_code, failure_exit)
        result["errors"].append({"task_code": public_text(code), "msg": message})
        emit(message, "failure")

    for index, task in enumerate(tasks, 1):
        try:
            task = _object(task, "任务")
            code = _task_code(task.get("task_code"))
        except ApiError as error:
            record_failure(f"任务 {index} 的记录异常 · {error}")
            continue
        if code in by_code:
            by_code[code] = None
            record_failure(f"任务 {index} 的编号重复，已跳过该编号", code)
        else:
            by_code[code] = (index, task)

    for code, entry in by_code.items():
        if entry is None:
            continue
        index, task = entry
        try:
            status = _accept_status(task)
            credit = _integer(task, "reward_credit", 0)
            item = {"task_code": public_text(code), "title": public_text(task.get("title")), "credit": credit}
            if status == "claimed":
                result["claimed"].append(item)
                previously_claimed += 1
                continue
            if status == "not_accepted":
                if not _boolean(task, "locked", False):
                    to_accept.append(code)
                result["pending_accept"].append(item)
                continue
            done = status == "completed"
            if not done:
                progress = task.get("progress")
                progress = {} if progress is None else _object(progress, "任务进度")
                current = _integer(progress, "current", 0)
                target = _integer(progress, "target", 0)
                done = target > 0 and current >= target
                item["progress"] = f"{current}/{target}"
            if done:
                item.pop("progress", None)
                to_claim.append((code, item))
                result["claimable_credits"] += credit
            else:
                result["in_progress"].append(item)
        except ApiError as error:
            record_failure(f"任务 {index} 的记录异常 · {error}", code)

    if args.accept_tasks and to_accept:
        confirmed, error = _accepted_codes(client, to_accept, emit)
        result["accepted"] = [public_text(code) for code in to_accept if code in confirmed]
        if confirmed:
            changed += len(confirmed)
            emit(f"确认接受 {len(confirmed)} 个新任务")
        if len(confirmed) != len(to_accept):
            detail = f"{len(to_accept) - len(confirmed)} 个任务的接受结果未能确认"
            record_failure(f"{detail} · {error}" if error else detail, failure_exit=error.exit_code if error else 1)
    elif to_accept:
        emit(f"{len(to_accept)} 个任务可接受，未启用接受任务选项", "skipped")

    for code, item in to_claim:
        label = item["title"] or item["task_code"] or "成长任务"
        try:
            path = API_TASK_CLAIM.format(task_code=urllib.parse.quote(code, safe=""))
            data = _object(client.request(path, "POST", {}), "任务领取")
            credit = _reward(data, "credit", "reward_credit", "credits")
        except ApiError as error:
            record_failure(f"领取「{label}」失败 · {error}", code, error.exit_code)
            continue
        changed += 1
        result["credits_gained"] += credit
        result["claimed"].append(dict(item, credit=credit))
        emit(f"领取「{label}」成功 · +{credit} 积分")

    if result["errors"]:
        message = f"{len(result['errors'])} 项任务操作或记录异常，已确认获得 {result['credits_gained']} 积分"
        return _result(result, "failure", message, "成长任务部分处理失败", exit_code)
    if changed:
        message = f"任务处理完成，获得 {result['credits_gained']} 积分，确认接受 {len(result['accepted'])} 个任务"
        return _result(result, "success", message)
    if previously_claimed:
        message = f"无待领奖励，{previously_claimed} 个任务已领奖，{len(result['in_progress'])} 个任务进行中"
        return _result(result, "already", message)
    return _result(result, "skipped", f"无待领奖励，{len(result['in_progress'])} 个任务进行中")


def timeline(message, stream):
    print(f"[{now_cst():%H:%M:%S}] {message}", file=stream, flush=True)


def step_counts(results):
    return {
        "total": len(results),
        **{status: sum(item["outcome"] == status for item in results)
           for status in ("success", "already", "skipped", "failure")},
    }


def describe_counts(counts):
    return (f"总任务 {counts['total']}，成功 {counts['success']}，已完成 {counts['already']}，"
            f"跳过 {counts['skipped']}，失败 {counts['failure']}")


def legacy_report(number, client, results, elapsed, dry_run):
    data = {item["module"]: item for item in results}
    checkin = data.get("checkin", {})
    travel = data.get("travel", {})
    tasks = data.get("tasks", {})
    errors = [item.get("error", item.get("message", "子任务失败"))
              for item in results if item["outcome"] == "failure"]
    todos = [f"{item['title']}（{item['progress']}） +{item['credit']}"
             for item in tasks.get("in_progress", [])]
    todos.extend(f"{item['title']} 未接受 +{item['credit']}" for item in tasks.get("pending_accept", [])[:3])
    current_time = now_cst()
    return {
        "skill": SKILL_NAME,
        "version": VERSION,
        "date": f"{current_time:%Y-%m-%d}",
        "generated_at": f"{current_time:%Y-%m-%d %H:%M:%S}",
        "duration_seconds": elapsed,
        "dry_run": dry_run,
        "account": {"uid": client.public_uid if client else "", "nickname": client.nickname if client else ""},
        "account_number": number,
        "checkin": checkin,
        "travel": travel,
        "tasks": tasks,
        "buddy": data.get("buddy", {}),
        "summary": {
            "credits_gained_today": sum(item.get("credits_gained", 0) for item in results),
            "total_checkin_credits": checkin.get("total_credits", 0),
            "streak_days": checkin.get("streak_days", 0),
            "errors": errors,
            "todos": todos,
        },
    }


def render_markdown(report):
    lines = [f"## Buddy 加油站日报 · {report['date']} · 账号 {report['account_number']}", ""]
    if report["dry_run"]:
        lines.append("离线预演")
    for name, label in MODULES.items():
        result = report[name]
        if result:
            lines.append(f"- {label} · {result.get('message', '')} · +{result.get('credits_gained', 0)} 积分")
    lines.append(f"- 本次获得 {report['summary']['credits_gained_today']} 积分")
    lines.extend(f"- 待办 · {item}" for item in report["summary"]["todos"][:8])
    return "\n".join(lines)


def doctor_probe(client, module, emit):
    readers = {"checkin": read_checkin, "travel": read_travel, "buddy": read_buddy, "tasks": read_tasks}
    readers[module](client, emit)
    return {"module": module, "message": "只读自检通过", "outcome": "success"}


def run_account(number, value, from_file, args, stream):
    global _LOGIN_UID, _SECRET_VALUES
    started = time.monotonic()
    client = None
    results = []
    exit_code = 0
    timeline(f"账号 {number} · 第 1 阶段 · 凭据校验开始", stream)
    try:
        try:
            session = load_account(value, from_file)
            _LOGIN_UID = session["uid"]
            _SECRET_VALUES = tuple(secret for secret in (session["token"], session["enterprise"]) if secret)
            if not args.dry_run and session["expiry"] and session["expiry"] <= time.time() * 1000:
                raise ConfigError("登录凭据已过期，请重新登录后更新")
        except ConfigError as exc:
            timeline(f"❌ 账号 {number} · 第 1 阶段 · {exc}，耗时 {time.monotonic() - started:.2f} 秒", stream)
            results.append({"module": "configuration", "outcome": "failure", "error": str(exc)})
            exit_code = 2
        else:
            timeline(f"✅ 账号 {number} · 第 1 阶段 · 凭据格式校验通过，耗时 {time.monotonic() - started:.2f} 秒", stream)
            for stage, name in enumerate(args.modules, 2):
                label = MODULES[name]
                stage_start = time.monotonic()

                def emit(message, status="success"):
                    timeline(f"{STATUS_ICONS[status]} 账号 {number} · 第 {stage} 阶段 · {label} · {message}", stream)

                timeline(f"账号 {number} · 第 {stage} 阶段 · {label}开始", stream)
                try:
                    if args.dry_run:
                        detail = {
                            "checkin": "查询签到状态，未签到时领取",
                            "travel": "查询旅行情况，抵达时领取",
                            "buddy": "读取搭档信息",
                            "tasks": "读取任务进度，领取已完成奖励",
                        }[name]
                        if name == "travel":
                            if args.depart:
                                detail += "，空闲且有次数时派遣"
                            if args.wait:
                                detail += "，可等待在途旅行"
                        if name == "tasks" and args.accept_tasks:
                            detail += "，接受可接受的新任务"
                        message = "离线预演：" + ("只读自检" if args.command == "doctor" else detail)
                        result = {"module": name, "outcome": "skipped", "message": message, "dry_run": True}
                    else:
                        if client is None:
                            client = Client(session, emit, args.verbose)
                        client.emit = emit
                        operations = {"checkin": mod_checkin, "travel": mod_travel, "buddy": mod_buddy, "tasks": mod_tasks}
                        result = (doctor_probe(client, name, emit) if args.command == "doctor"
                                  else operations[name](client, args, emit))
                except ApiError as exc:
                    result = {"module": name, "outcome": "failure", "message": str(exc),
                              "error": str(exc), "exit_code": exc.exit_code}
                except Exception:
                    message = "处理服务数据时发生异常"
                    result = {"module": name, "outcome": "failure", "message": message, "error": message}
                results.append(result)
                if result["outcome"] == "failure":
                    exit_code = max(exit_code, result.get("exit_code", 1))
                emit(f"{result.get('message') or '阶段结束'}，耗时 {time.monotonic() - stage_start:.2f} 秒", result["outcome"])
    finally:
        _LOGIN_UID = ""
        _SECRET_VALUES = ()
    elapsed = round(time.monotonic() - started, 2)
    count = step_counts(results)
    report = legacy_report(number, client, results, elapsed, args.dry_run)
    timeline(f"账号 {number} · {describe_counts(count)}，本次获得 {report['summary']['credits_gained_today']} 积分，"
             f"耗时 {elapsed:.2f} 秒", stream)
    return report, count, exit_code, client is None and bool(exit_code)


def notification_enabled():
    setting = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower() or "auto"
    if setting in OFF:
        return False
    if setting not in ON and setting != "auto":
        raise ConfigError("QINGLONG_NOTIFY 取值无效")
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return setting in ON
    path = Path(__file__).resolve()
    relative_path = path.name
    if "scripts" in path.parts[:-1]:
        index = len(path.parts) - 1 - path.parts[::-1].index("scripts")
        relative_path = "/".join(path.parts[index + 1:])
    return any(
        selector in (CATALOG_ID, relative_path, "scripts/" + relative_path, path.name)
        or fnmatch.fnmatchcase(path.name, selector)
        for selector in re.split(r"[,;\s]+", selection.strip()) if selector
    )


def resolve_notifier():
    callback = getattr(globals().get("QLAPI"), "systemNotify", None)
    if callable(callback):
        return callback
    try:
        callback = getattr(importlib.import_module("notify"), "send", None)
    except TimeoutError:
        raise
    except Exception:
        callback = None
    if callable(callback):
        return callback
    configured = os.environ.get("QINGLONG_NOTIFY_DIR")
    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if configured:
        directories.insert(0, Path(configured))
    for directory in directories:
        try:
            path = directory / "notify.py"
            if not path.is_file():
                continue
            spec = importlib.util.spec_from_file_location("_qinglong_local_notify", str(path))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            callback = getattr(module, "send", None)
            if callable(callback):
                return callback
        except TimeoutError:
            raise
        except Exception:
            continue
    return None


def notify_summary(summary, dry_run):
    body = (f"账号总数 {summary['accounts_total']}，成功 {summary['accounts_success']}，"
            f"失败 {summary['accounts_failed']}。{summary['status_text']}。")
    try:
        if not notification_enabled():
            return "已关闭或未选中"
    except ConfigError:
        return "通知开关无效"
    if dry_run:
        return f"离线预演 · {body}"

    def timed_out(signum, frame):
        raise TimeoutError

    previous_handler = None
    try:
        if hasattr(signal, "SIGALRM"):
            previous_handler = signal.signal(signal.SIGALRM, timed_out)
            signal.alarm(20)
        with open(os.devnull, "w", encoding="utf-8") as sink, redirect_stdout(sink), redirect_stderr(sink):
            callback = resolve_notifier()
            if callback is None:
                return "青龙通知组件不可用"
            response = callback(DISPLAY_NAME, body)
        return "发送失败" if response is False else "已调用通知组件"
    except (Exception, SystemExit):
        return "通知调用失败"
    finally:
        if previous_handler is not None:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous_handler)


def save_summary(directory, summary, reports):
    path = Path(directory)
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path, delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(summary, handle, ensure_ascii=False)
        os.replace(temporary, path / "last-report.json")
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    with open(path / "ledger.jsonl", "a", encoding="utf-8",
              opener=lambda file, flags: os.open(file, flags, 0o600)) as handle:
        for report in reports:
            line = json.dumps({
                "date": report["date"],
                "at": report["generated_at"],
                "gained": report["summary"]["credits_gained_today"],
                **{name: report[name].get("credits_gained", 0) for name in ("checkin", "travel", "tasks")},
                "dry_run": False,
            }, ensure_ascii=False)
            handle.write(line + "\n")


def read_saved_counts(directory):
    if not directory:
        raise ConfigError("请设置 BUDDY_CREDITS_STATE_DIR 并先运行任务保存摘要")
    try:
        with open(Path(directory) / "last-report.json", encoding="utf-8") as handle:
            stored = json.load(handle)
        counts = {key: stored[key] for key in ("accounts_total", "accounts_success", "accounts_failed")}
        if (any(type(value) is not int or value < 0 for value in counts.values())
                or counts["accounts_total"] != counts["accounts_success"] + counts["accounts_failed"]):
            raise ValueError
        counts["status_text"] = {
            "success": "成功", "partial-failure": "部分失败", "failure": "失败",
            "configuration-error": "配置错误",
        }[stored["status"]]
    except (OSError, KeyError, TypeError, ValueError):
        raise ConfigError("没有可重发的有效账号摘要") from None
    return counts


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigError("命令行参数无效，请使用 --help 查看用法")


def parse_switch(name):
    setting = os.environ.get(name, "0").strip().lower()
    if setting not in ON | OFF:
        raise ConfigError(f"{name} 取值无效")
    return setting in ON


def parse_arguments():
    parser = SafeParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("run", "doctor", "notify"), nargs="?", default="run")
    parser.add_argument("--version", action="version", version=f"{SKILL_NAME} {VERSION}")
    parser.add_argument("--dry-run", action="store_true", help="只做离线预演")
    parser.add_argument("--only", help="只运行 checkin、travel、buddy 或 tasks")
    parser.add_argument("--location", help="旅行地点策略 max_reward、random 或 fixed:地点编号")
    parser.add_argument("--depart", action="store_true", default=None, help="允许派遣新的旅行")
    parser.add_argument("--wait", action="store_true", default=None, help="在时限内等待在途旅行")
    parser.add_argument("--accept-tasks", action="store_true", default=None, help="自动接受可接受的新任务")
    parser.add_argument("--no-accept-tasks", dest="accept_tasks", action="store_false", help="关闭自动接受")
    parser.add_argument("--notify", action="store_true", help="兼容开关，通知由青龙全局配置决定")
    formatter = parser.add_mutually_exclusive_group()
    formatter.add_argument("--json", action="store_true", help="输出各账号 JSON 日报")
    formatter.add_argument("--markdown", action="store_true", help="输出各账号 Markdown 日报")
    parser.add_argument("--verbose", "-v", action="store_true", help="显示脱敏请求进度")
    return parser.parse_args()


def configure(args):
    args.dry_run = args.dry_run or parse_switch("BUDDY_CREDITS_DRY_RUN")
    if args.command == "notify":
        return
    if args.command == "doctor":
        args.modules = tuple(MODULES)
        return
    only = (args.only if args.only is not None else os.environ.get("BUDDY_CREDITS_ONLY", "")).strip().lower()
    only = MODULE_ALIASES.get(only, only)
    if only and only not in MODULES:
        raise ConfigError("BUDDY_CREDITS_ONLY 或 --only 指定了未知模块")
    args.modules = (only,) if only else tuple(MODULES)
    args.location = args.location if args.location is not None else os.environ.get("BUDDY_CREDITS_LOCATION", "max_reward")
    if args.location not in ("max_reward", "random") and not re.fullmatch(r"fixed:[1-9][0-9]{0,11}", args.location):
        raise ConfigError("BUDDY_CREDITS_LOCATION 或 --location 格式无效")
    for attr, env in (("depart", "BUDDY_CREDITS_DEPART"), ("wait", "BUDDY_CREDITS_WAIT"),
                      ("accept_tasks", "BUDDY_CREDITS_ACCEPT_TASKS")):
        if getattr(args, attr) is None:
            setattr(args, attr, parse_switch(env))


def main():
    start = now_cst()
    clock = time.monotonic()
    args = None
    reports = []
    totals = step_counts([])
    account_count = successful = failed = 0
    codes = []
    configured_errors = 0
    global_error = None
    replay_status = None
    state_directory = os.environ.get("BUDDY_CREDITS_STATE_DIR")
    try:
        args = parse_arguments()
        configure(args)
    except ConfigError as exc:
        global_error = str(exc)
    stream = sys.stderr if args and (args.json or args.markdown) else sys.stdout
    dry_run = ("--dry-run" in sys.argv[1:]) or bool(args and args.dry_run) or (
        os.environ.get("BUDDY_CREDITS_DRY_RUN", "").strip().lower() in ON
    )
    command = args.command if args else "run"
    timeline(f"========== {DISPLAY_NAME} ==========", stream)
    timeline(f"开始时间 {start:%Y-%m-%d %H:%M:%S}（北京时间）", stream)
    mode = "离线预演" if dry_run else {"run": "正式执行", "doctor": "只读自检", "notify": "重发摘要"}[command]
    timeline(f"运行模式 {mode}", stream)

    if global_error is None:
        try:
            if command == "notify":
                if not dry_run:
                    saved = read_saved_counts(state_directory)
                    account_count = saved["accounts_total"]
                    successful = saved["accounts_success"]
                    failed = saved["accounts_failed"]
                    replay_status = saved["status_text"]
            else:
                inputs = account_inputs(dry_run)
                account_count = len(inputs)
        except ConfigError as exc:
            global_error = str(exc)
    timeline(f"账号总数 {account_count}", stream)
    if global_error:
        timeline(f"❌ 第 1 阶段 · 配置校验 · {global_error}，耗时 {time.monotonic() - clock:.2f} 秒", stream)
    elif command != "notify":
        for number, (value, from_file) in enumerate(inputs, 1):
            report, counts, code, configuration_error = run_account(number, value, from_file, args, stream)
            reports.append(report)
            for key in totals:
                totals[key] += counts[key]
            if code:
                failed += 1
                codes.append(code)
                configured_errors += configuration_error
            else:
                successful += 1

    if global_error or (configured_errors and configured_errors == account_count):
        status, status_text, exit_code = "configuration-error", "配置错误", 2
    elif failed and command != "notify":
        status, status_text = ("partial-failure", "部分失败") if successful else ("failure", "失败")
        exit_code = 1 if successful else max(codes)
    elif dry_run:
        status, status_text, exit_code = "dry-run", "预演完成", 0
    else:
        status, status_text, exit_code = "success", "成功", 0

    if args and args.json and reports:
        print(json.dumps(reports[0] if len(reports) == 1 else reports, ensure_ascii=False, indent=2))
    elif args and args.markdown and reports:
        print("\n\n".join(render_markdown(report) for report in reports))
    elif args and args.command == "run":
        for report in reports:
            for line in report["summary"]["todos"][:5]:
                timeline(f"账号 {report['account_number']} · 待办 · {line}", stream)

    summary = {
        "application_key": APPLICATION_KEY,
        "status": status,
        "status_text": status_text,
        "dry_run": dry_run,
        "accounts_total": account_count,
        "accounts_success": successful,
        "accounts_failed": failed,
        "tasks": totals,
        "credits_gained": sum(report["summary"]["credits_gained_today"] for report in reports),
        "exit_code": exit_code,
    }
    if reports and command == "run" and state_directory and not dry_run:
        try:
            save_summary(state_directory, summary, reports)
        except (OSError, ValueError):
            timeline("⚠️ 摘要或积分账本保存失败", stream)
    notify_payload = dict(summary, status_text=replay_status) if replay_status else summary
    summary["notification"] = notify_summary(notify_payload, dry_run)
    finish = now_cst()
    summary.update({
        "duration_seconds": round(time.monotonic() - clock, 2),
        "finished_at": finish.isoformat(timespec="seconds"),
    })
    print("----------------------------------------", file=stream)
    timeline(f"账号结果 · 成功 {successful}／{account_count}，失败 {failed}", stream)
    timeline(f"任务统计 · {describe_counts(totals)}，本次获得 {summary['credits_gained']} 积分", stream)
    timeline(f"通知状态 · {summary['notification']}", stream)
    timeline(f"完成时间 {finish:%Y-%m-%d %H:%M:%S}（北京时间），共耗时 {summary['duration_seconds']:.2f} 秒", stream)
    timeline(f"最终状态 {status_text}", stream)
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), file=stream, flush=True)
    return exit_code


if __name__ == "__main__":
    for output in (sys.stdout, sys.stderr):
        if hasattr(output, "reconfigure"):
            output.reconfigure(encoding="utf-8", errors="replace")
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n已中断", file=sys.stderr)
        sys.exit(130)
