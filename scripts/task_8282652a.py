#!/usr/bin/env python3
# name: MiniMax Code 每日签到
# cron: 1 2 * * *
# qinglong-notification-tasks: 续期凭据,识别账号,查询签到,领取积分
# SPDX-License-Identifier: MIT
# 上游来源：smryyyyy/minimaxday，signin.py，773b2d72ef8caa6706fcd37f7d8ca815c5ebdb37
#
# Permission is hereby granted, free of charge, to any person obtaining a
# copy of this software and associated documentation files (the "Software"),
# to deal in the Software without restriction, including without limitation
# the rights to use, copy, modify, merge, publish, distribute, sublicense,
# and/or sell copies of the Software, and to permit persons to whom the
# Software is furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL
# THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
# FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
# DEALINGS IN THE SOFTWARE.
"""MiniMax Code 每日签到。凭据与运行选项见同包导入契约。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import base64
import builtins
import fnmatch
import hashlib
import importlib
import importlib.util
import inspect
import json
import os
import random
import re
import sys
import tempfile
import time
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib import error, parse, request
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


TITLE = "MiniMax Code 每日签到"
CATALOG_ID = "8282652af9942871"
ORIGIN = "https://agent.minimax.cn"
SIGN_SALT = "I*7Cf%WZ#S&%1RlZJ&C2"
FIXED_PARAMS = {
    "device_platform": "web", "biz_id": "3", "app_id": "3001", "version_code": "22201",
    "timezone_offset": "28800", "sys_language": "zh", "lang": "zh", "os_name": "macOS",
    "browser_name": "Chrome", "device_memory": "16", "cpu_core_num": "8",
    "browser_language": "zh-CN", "browser_platform": "MacIntel", "screen_width": "1366",
    "screen_height": "768", "client": "web",
}
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)
TASKS = ("续期凭据", "识别账号", "查询签到", "领取积分")
OUTCOMES = {
    "success": ("✅", "成功"),
    "already_complete": ("☑️", "已完成"),
    "skipped": ("⏭️", "跳过"),
    "failed": ("❌", "失败"),
}
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
SHANGHAI = timezone(timedelta(hours=8))
MAX_RESPONSE = 1024 * 1024


class TaskError(Exception):
    """仅携带本脚本定义的安全错误说明。"""


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self, account, offset):
        self.account = account
        self.offset = offset
        self.http = request.build_opener(request.ProxyHandler({}), NoRedirect())

    def call(self, path, method, body, token, user_id):
        now = time.time()
        stamp = str(int(now))
        params = {
            **FIXED_PARAMS,
            "timezone_offset": self.offset,
            "unix": str(int(now * 1000)),
            "uuid": self.account["uuid"],
            "device_id": self.account["device_id"],
            "user_id": user_id,
            "token": token,
        }
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/plain, */*",
            "Origin": ORIGIN,
            "Referer": ORIGIN + "/",
            "token": token,
            "x-timestamp": stamp,
            "x-signature": hashlib.md5((stamp + SIGN_SALT + body).encode()).hexdigest(),
        }
        if body:
            headers["Content-Type"] = "application/json"
        elif method == "POST":
            headers["Content-Length"] = "0"
        url = ORIGIN + path + "?" + parse.urlencode(params)
        req = request.Request(url, body.encode() if body else None, headers, method=method)
        try:
            with self.http.open(req, timeout=15) as response:
                if response.status != 200:
                    raise TaskError(f"服务返回 HTTP {response.status}")
                data = response.read(MAX_RESPONSE + 1)
        except error.HTTPError as exc:
            exc.close()
            if exc.code == 401:
                raise TaskError("服务返回 HTTP 401，请重新获取本账号凭据") from None
            raise TaskError(f"服务返回 HTTP {exc.code}") from None
        except (OSError, ValueError):
            raise TaskError("网络请求失败或超时") from None
        if len(data) > MAX_RESPONSE:
            raise TaskError("响应超过大小限制")
        try:
            result = json.loads(data)
        except (ValueError, UnicodeError, RecursionError):
            raise TaskError("响应格式异常") from None
        if not isinstance(result, dict):
            raise TaskError("响应缺少业务对象")
        return result


def obj(value):
    return value if isinstance(value, dict) else {}


def integer(value, default=0):
    if isinstance(value, bool):
        return default
    if type(value) is int:
        return value
    if isinstance(value, str) and re.fullmatch(r"-?[0-9]{1,16}", value):
        return int(value)
    return default


def verified_payload(result, status_field, code_field):
    code = obj(result.get(status_field)).get(code_field)
    if type(code) is not int or code != 0:
        raise TaskError("业务响应未确认成功")
    return obj(result.get("data"))


def today_cell(days):
    if isinstance(days, list):
        for day in days:
            if isinstance(day, dict) and day.get("is_today") in (True, 1):
                return day
    return None


def streak_value(today, day_no):
    day = obj(today)
    effective = integer(day.get("day_no"))
    if effective <= 0:
        effective = day_no
    return max(0, effective - (integer(day.get("status")) != 3))


def token_exp(token):
    try:
        payload = token.split(".")[1]
        if token.count(".") == 2:
            claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
            return integer(obj(claims).get("exp"), None)
    except (IndexError, ValueError, RecursionError):
        pass
    return None


def valid_token(token):
    return bool(token) and token.isascii() and all(33 <= ord(char) <= 126 for char in token)


def option(name):
    value = os.environ.get(name, "0").strip().lower()
    if value not in ENABLED | DISABLED:
        raise TaskError(f"{name} 需要填写布尔开关")
    return value in ENABLED


def read_config(path):
    if path is None:
        return {}
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        raise TaskError("无法读取指定的旧版配置文件") from None
    if not isinstance(config, dict):
        raise TaskError("旧版配置文件须为 JSON 对象")
    if config.get("host") not in (None, "", "agent.minimax.cn"):
        raise TaskError("旧版配置只能使用 MiniMax 国内站域名")
    return config


def account_from_line(line, legacy_fields):
    details = {}
    if "|" in line:
        prefix, token = line.split("|", 1)
        prefix = prefix.strip()
        if prefix.startswith("{"):
            try:
                details = json.loads(prefix)
            except (ValueError, RecursionError):
                raise TaskError("账号附加信息须为 JSON 对象") from None
            if not isinstance(details, dict) or details.keys() - {"user_id", "uuid", "device_id"}:
                raise TaskError("账号附加信息仅接受 user_id、uuid、device_id")
        else:
            details = {"user_id": prefix}
    else:
        token = line
    token = token.strip()
    if not valid_token(token):
        raise TaskError("缺少凭据或凭据格式错误")
    account = {"token": token}
    for key in ("user_id", "uuid", "device_id"):
        value = details.get(key, legacy_fields.get(key))
        if value is None:
            value = ""
        if type(value) not in (str, int):
            raise TaskError("账号附加字段须为字符串或整数")
        account[key] = str(value).strip()
    return account


def configured_path(name):
    value = os.environ.get(name)
    return Path(value).expanduser().absolute() if value else None


@contextmanager
def token_file_access(path, renew):
    """显式续期时用同目录锁串行化凭据的读取、续期与写回。"""
    if not renew:
        yield
        return

    import fcntl

    if path.is_symlink() or not path.is_file():
        raise TaskError("续期需要常规凭据文件")
    lock = path.with_name(path.name + ".lock")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    except OSError:
        raise TaskError("无法打开凭据文件锁") from None
    with os.fdopen(fd, "r+b") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise TaskError("凭据正在续期或无法加锁") from None
        yield


def atomic_write(path, content):
    fd, temp = tempfile.mkstemp(prefix=".minimax-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def event(message):
    print(f"[{datetime.now(SHANGHAI):%H:%M:%S}] {message}", flush=True)


def safe_name(info, account, current_token):
    public_keys = ("publicUID", "publicUid", "public_uid")
    display_keys = ("name", "nickname", "username", "displayName", "display_name")
    phone_keys = ("phone", "mobile", "phoneNumber", "mobileNumber", "phone_number", "mobile_number")
    phones = {str(info[key]) for key in phone_keys if info.get(key)}
    secrets = (account["token"], current_token, account["uuid"], account["device_id"], *phones)
    for key in display_keys + public_keys:
        value = info.get(key)
        if key in public_keys and type(value) is int:
            value = str(value)
        if not isinstance(value, str) or not value.strip():
            continue
        if any(secret and (value == secret or (len(secret) >= 8 and secret in value)) for secret in secrets):
            continue
        if key in display_keys:
            digits = re.sub(r"[\s()+-]", "", value)
            if re.fullmatch(r"[0-9]{10,15}", digits) or re.search(r"(?<!\w)1[3-9][0-9]{9}(?!\w)", value):
                continue
        if re.search(r"(?:cookie|token|session|device_id)\s*[:=]|eyJ[\w-]+\.[\w-]+\.[\w-]+", value, re.I):
            continue
        if value.isprintable():
            return value
        return json.dumps(value, ensure_ascii=True)[1:-1]
    return None


def legacy_result(result="error", message=""):
    return {
        "ok": False, "result": result, "message": message, "points": 0, "day_no": 0,
        "streak": 0, "expire_at_ms": None, "token_exp": None, "token_renewed": False,
        "user_id": None, "user_id_source": "none", "user_id_changed": False,
    }


def run_account(account, index, options, token_path, problem=None):
    started = time.monotonic()
    results = {}
    legacy = legacy_result()
    business = {"account": index}
    event(f"──── 账号 {index} ────")

    def stage(name, action=None, *, skip=None):
        number = TASKS.index(name) + 1
        begin = time.monotonic()
        event(f"账号 {index} · {number}/{len(TASKS)} {name}")
        if skip is not None:
            outcome, detail = "skipped", skip
        else:
            try:
                outcome, detail = action()
            except TaskError as exc:
                outcome, detail = "failed", str(exc)
            except Exception:
                outcome, detail = "failed", "处理阶段响应或本地文件时出错"
        icon, label = OUTCOMES[outcome]
        results[name] = {"outcome": outcome, "detail": detail}
        event(f"{icon} {label} · {detail}（{time.monotonic() - begin:.2f} 秒）")
        if outcome == "failed":
            legacy["message"] = detail
        return outcome

    if problem or options["dry"]:
        reason = "断网预演，未执行请求" if not problem else "账号输入无效"
        if problem:
            legacy["result"] = "no_token"
        for name in TASKS:
            if problem and name == TASKS[1]:
                stage(name, lambda: ("failed", problem))
            else:
                stage(name, skip=reason)
    else:
        token = account["token"]
        user_id = account["user_id"]
        today = None
        client = Client(account, options["offset"])
        legacy["token_exp"] = token_exp(token)

        def renew():
            nonlocal token
            response = client.call("/v1/api/user/renewal", "POST", "", token, user_id)
            fresh = verified_payload(response, "statusInfo", "code").get("token")
            if not isinstance(fresh, str) or not valid_token(fresh):
                raise TaskError("续期响应缺少可用凭据，继续使用现有凭据")
            token = fresh
            legacy["token_renewed"] = True
            legacy["token_exp"] = token_exp(token)
            try:
                atomic_write(token_path, fresh + "\n")
            except OSError:
                raise TaskError("续期已确认，写回失败，本次继续使用续期凭据") from None
            return "success", "已续期并安全写回指定凭据文件"

        def identify():
            nonlocal user_id
            try:
                response = client.call("/v1/api/user/info", "GET", "", token, "")
                code = obj(response.get("statusInfo")).get("code")
                if code is not None and (type(code) is not int or code != 0):
                    raise TaskError("服务拒绝读取账号信息")
                info = obj(obj(response.get("data")).get("userInfo"))
                found = info.get("realUserID")
                if type(found) not in (str, int) or not str(found).strip() or found == 0:
                    raise TaskError("响应缺少有效账号标识")
            except TaskError as exc:
                if not user_id:
                    raise
                legacy["user_id_source"] = "config"
                return "skipped", f"{exc}，使用本账号配置的备用标识查询签到"
            name = safe_name(info, account, token)
            if name is not None:
                event(f"账号 {index} · 官方账号名称或公开标识：{name}")
            legacy["user_id_source"] = "auto"
            legacy["user_id_changed"] = str(found) != user_id
            user_id = str(found)
            return "success", "已从服务识别账号"

        def query():
            nonlocal today
            response = client.call("/minimax-cloud/api/v1/signin/status", "GET", "", token, user_id)
            panel = verified_payload(response, "base_resp", "status_code")
            today = today_cell(panel.get("days"))
            state = integer(obj(today).get("status"))
            states = {1: "未到签到时间", 2: "今日可领取", 3: "今日已领取", 4: "不符合签到条件"}
            if state not in states:
                raise TaskError("面板缺少今天的有效签到状态")
            legacy["day_no"] = integer(today.get("day_no"))
            legacy["streak"] = streak_value(today, legacy["day_no"])
            business.update(state=states[state], streak=legacy["streak"])
            points = integer(today.get("points"), None)
            detail = f"{states[state]}，已连签 {legacy['streak']} 天"
            if points is not None:
                business["panel_points"] = points
                detail += f"，面板积分 {points}"
            return "success", detail

        def claim():
            state = integer(today.get("status"))
            if state == 3:
                legacy["points"] = integer(today.get("points"))
                legacy["result"] = "already"
                return "already_complete", "今日已领取，服务端确认"
            if state != 2:
                raise TaskError(business["state"])
            response = client.call("/minimax-cloud/api/v1/signin/claim", "POST", "{}", token, user_id)
            payload = verified_payload(response, "base_resp", "status_code")
            result = payload.get("claim_result")
            if type(result) is not int or result not in (1, 2):
                raise TaskError("服务端未确认领取")
            points = integer(payload.get("points"), None)
            legacy["points"] = points if points is not None else 0
            legacy["expire_at_ms"] = integer(payload.get("expire_at_ms")) or None
            day_no = integer(payload.get("day_no"))
            if day_no > 0:
                claim_today = today_cell(obj(payload.get("panel")).get("days"))
                legacy["day_no"] = day_no
                legacy["streak"] = streak_value(claim_today, day_no)
            business["streak"] = legacy["streak"]
            if legacy["expire_at_ms"] is not None:
                business["expire_at_ms"] = legacy["expire_at_ms"]
            if result == 2:
                legacy["result"] = "already"
                business["state"] = "今日已领取"
                return "already_complete", "今日已领取，服务端确认"
            legacy["result"] = "claimed"
            business["state"] = "今日领取成功"
            detail = f"服务端已确认领取，已连签 {legacy['streak']} 天"
            if points is not None:
                business["awarded_points"] = points
                detail += f"，本次获得 {points} 积分"
            return "success", detail

        stage(TASKS[0], renew, skip=None if options["renew"] else "凭据续期未开启")
        identified = stage(TASKS[1], identify)
        queried = stage(TASKS[2], query, skip="缺少有效账号标识" if identified == "failed" else None)
        if queried == "failed" or queried == "skipped":
            stage(TASKS[3], skip="缺少有效签到状态")
        elif options["status_only"]:
            stage(TASKS[3], skip="仅查询模式")
            legacy["result"] = "queried"
        else:
            stage(TASKS[3], claim)

    counts = Counter(item["outcome"] for item in results.values())
    if counts["failed"]:
        account_status = "failed"
    elif options["dry"]:
        account_status = "skipped"
        legacy["message"] = "断网预演，账号输入已通过检查"
    else:
        account_status = "already_complete" if legacy["result"] == "already" else "success"
        legacy["ok"] = True
        legacy["message"] = results[TASKS[2] if options["status_only"] else TASKS[3]]["detail"]
    business["status"] = account_status
    event(f"账号 {index} · 总任务 {len(TASKS)} · {count_text(counts)} · 耗时 {time.monotonic() - started:.2f} 秒")
    print("结果: " + json.dumps(legacy, ensure_ascii=False), flush=True)
    return {"status": account_status, "stages": results, "business": business}


def count_text(counts):
    return " · ".join(f"{label} {counts.get(key, 0)}" for key, (_, label) in OUTCOMES.items())


def notification_enabled():
    gate = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if gate not in ENABLED | {"auto"}:
        return False
    selectors = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is None:
        return gate in ENABLED
    script = Path(__file__).resolve()
    names = [CATALOG_ID, script.name]
    for parent in script.parents:
        if parent.name == "scripts":
            names.append(script.relative_to(parent).as_posix())
    return any(
        fnmatch.fnmatchcase(name, selector)
        for selector in re.split(r"[,;\s]+", selectors.strip()) if selector
        for name in names
    )


def notification_sender():
    api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    if api is None:
        try:
            api = importlib.import_module("QLAPI")
        except Exception:
            pass
    sender = getattr(api, "systemNotify", None)
    if callable(sender):
        return sender

    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
        if callable(sender):
            return sender
    except Exception:
        pass
    roots = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    configured = os.environ.get("QINGLONG_NOTIFY_DIR")
    if configured:
        roots.insert(0, Path(configured))
    for root in roots:
        location = root / "notify.py"
        if location.is_file():
            try:
                spec = importlib.util.spec_from_file_location("_qinglong_panel_notify", location)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                sender = getattr(module, "send", None)
                if callable(sender):
                    return sender
            except Exception:
                continue
    return None


def notify_once(summary_text, dry):
    try:
        if dry or not notification_enabled():
            return "未启用"
        sender = notification_sender()
        if sender is None:
            return "渠道不可用"
        delivery = sender(TITLE, summary_text)
        if inspect.isawaitable(delivery):
            async def wait_delivery():
                return await delivery
            delivery = asyncio.run(wait_delivery())
        return "发送失败" if delivery is False else "已提交"
    except Exception:
        return "发送失败"


def schedule_wait(config):
    try:
        zone = ZoneInfo(config.get("timezone") or "Asia/Shanghai")
    except (TypeError, ValueError, ZoneInfoNotFoundError):
        zone = SHANGHAI

    def hm(key, default):
        try:
            return datetime.strptime(config.get(key) or default, "%H:%M").time()
        except (TypeError, ValueError):
            return datetime.strptime(default, "%H:%M").time()

    start = hm("sign_window_start", "00:30")
    end = hm("sign_window_end", "02:00")
    if start == end:
        start = hm("", "00:30")
        end = hm("", "02:00")
    now = datetime.now(zone)
    for day in (now.date(), now.date() - timedelta(days=1)):
        lower = datetime.combine(day, start, zone)
        upper = datetime.combine(day, end, zone)
        if upper < lower:
            upper += timedelta(days=1)
        if lower <= now <= upper:
            target = lower + timedelta(seconds=random.randint(0, int((upper - lower).total_seconds())))
            seconds = max(0, (target - now).total_seconds())
            event(f"调度 · 计划于 {max(now, target):%H:%M:%S} 执行")
            if seconds:
                time.sleep(seconds)
            return


def run_summary(accounts, configuration_error, dry, started):
    totals = Counter(account["status"] for account in accounts)
    task_details = {name: dict.fromkeys(OUTCOMES, 0) for name in TASKS}
    points = 0
    for account in accounts:
        for task, item in account["stages"].items():
            task_details[task][item["outcome"]] += 1
        points += account["business"].get("awarded_points", 0)
    lines = [f"账号总计 {len(accounts)} · {count_text(totals)}"]
    if configuration_error:
        lines.append(f"配置错误：{configuration_error}")
        if not accounts:
            print("结果: " + json.dumps(legacy_result(message=configuration_error), ensure_ascii=False), flush=True)
    lines.extend(f"{name} · {count_text(counts)}" for name, counts in task_details.items())
    lines.append(f"已确认的本次奖励合计 {points} 积分")
    for index, account in enumerate(accounts, start=1):
        details = " · ".join(f"{name} {item['detail']}" for name, item in account["stages"].items())
        lines.append(f"账号 {index} · {details}")
    exit_code = int(bool(configuration_error or totals["failed"] or not accounts))
    if configuration_error:
        status = "configuration-error"
    elif exit_code:
        status = "partial-failure" if totals["success"] or totals["already_complete"] else "failure"
    else:
        status = "dry-run" if dry else "success"
    notification = notify_once("\n".join(lines), dry)
    event("──────────────── 任务统计 ────────────────")
    for line in lines:
        event(line)
    event(f"通知状态：{notification} · 总耗时 {time.monotonic() - started:.2f} 秒")
    event(f"完成时间：{datetime.now(SHANGHAI):%Y-%m-%d %H:%M:%S %z}")
    if exit_code:
        event("任务结束｜存在失败，请查看阶段结果")
    elif dry:
        event("预演完成（未发起网络请求）")
    else:
        event("任务结束｜业务已验证")
    summary = {
        "status": status,
        "dry_run": dry,
        "accounts_total": len(accounts),
        "accounts_success": totals["success"],
        "accounts_already_complete": totals["already_complete"],
        "accounts_skipped": totals["skipped"],
        "accounts_failed": totals["failed"],
        "task_details": task_details,
        "business_results": [account["business"] for account in accounts],
        "awarded_points": points,
        "configuration_error": configuration_error,
        "notification": notification,
        "exit_code": exit_code,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    return exit_code


def main():
    started = time.monotonic()
    raw_dry = os.environ.get("MINIMAX_DRY_RUN", "0").strip().lower()
    # 无法辨别预演开关时按断网运行处理，禁止请求和通知。
    dry = raw_dry not in DISABLED
    event(f"════════ {TITLE} ════════")
    event(f"开始时间：{datetime.now(SHANGHAI):%Y-%m-%d %H:%M:%S %z}")
    event("运行模式：断网预演" if dry else "运行模式：真实运行")
    accounts = []
    configuration_error = None
    account_count_logged = False
    try:
        option("MINIMAX_DRY_RUN")
        config_path = configured_path("MINIMAX_CONFIG_FILE")
        config = read_config(config_path)
        renew = option("MINIMAX_RENEW_TOKEN")
        only_status = option("MINIMAX_STATUS_ONLY")
        random_window = option("MINIMAX_RANDOM_WINDOW")
        raw_accounts = os.environ.get("MINIMAX_ACCOUNTS", "")
        token_path = configured_path("MINIMAX_TOKEN_FILE") if not raw_accounts.strip() else None
        if renew and (token_path is None or only_status):
            raise TaskError("凭据续期需要显式旧版凭据文件，且不能与仅查询同时启用")
        if renew and config_path and token_path.resolve() == config_path.resolve():
            raise TaskError("凭据文件与配置文件须使用不同路径")
        offset = config.get("timezone_offset", 28800)
        if offset is None:
            offset = 28800
        offset = integer(offset, None)
        if offset is None:
            raise TaskError("旧版时区偏移须为秒数")
        options = {"dry": dry, "renew": renew, "offset": str(offset), "status_only": only_status}
        with token_file_access(token_path, renew and not dry):
            if token_path is not None:
                try:
                    raw_accounts = token_path.read_text(encoding="utf-8")
                except (OSError, ValueError):
                    raise TaskError("无法读取指定的旧版凭据文件") from None
            rows = [line.strip() for line in raw_accounts.split("\n") if line.strip()]
            event(f"账号数量：{len(rows)}")
            account_count_logged = True
            if not rows:
                raise TaskError("请在 MINIMAX_ACCOUNTS 中每行填写一个账号凭据")
            if token_path is not None and (len(rows) != 1 or "|" in rows[0]):
                raise TaskError("旧版凭据文件须只包含一个账号的原始凭据")
            legacy_fields = config if len(rows) == 1 else {}
            if random_window and not dry:
                schedule_wait(config)
            for index, row in enumerate(rows, start=1):
                account, problem = None, None
                try:
                    account = account_from_line(row, legacy_fields)
                except TaskError as exc:
                    problem = str(exc)
                accounts.append(run_account(account, index, options, token_path, problem))
    except TaskError as exc:
        configuration_error = str(exc)
    except Exception:
        configuration_error = "读取运行配置或准备账号任务失败"
    if not account_count_logged:
        event("账号数量：0")
    return run_summary(accounts, configuration_error, dry, started)


if __name__ == "__main__":
    sys.exit(main())
