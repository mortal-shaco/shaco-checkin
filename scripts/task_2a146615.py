#!/usr/bin/env python3
# name: eteams 考勤
# cron: 7 9,18 * * 1-5
# SPDX-License-Identifier: MIT
# Upstream: https://github.com/dongxuecheng/eteams_auto_check
# Copyright (c) the dongxuecheng/eteams_auto_check contributors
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

"""青龙环境变量 ETEAMS_ACCOUNTS 每行填一个 eteams 登录账号|密码。
默认只查询。需要提交时设置 ETEAMS_ATTEND_ACTION，并填写实际考勤地址及坐标。
ETEAMS_DRY_RUN=1 仅检查配置，青龙面板可按实际需要调整任务时间。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import builtins
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from decimal import Decimal
from fnmatch import fnmatchcase
import importlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import sys
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import NAMESPACE_URL, uuid5

TASK_NAME = "eteams 考勤"
CATALOG_ID = "2a146615fa4255c0"
LOGIN_URL = "https://passport.eteams.cn/papi/passport/login/appLogin"
STATUS_URL = "https://weapp.eteams.cn/api/app/attend/web/sign/getAttendStatus"
SIGNATURE_URL = "https://weapp.eteams.cn/papi/app/eb/open/wxcard"
ATTEND_URL = "https://weapp.eteams.cn/api/app/attend/web/sign/sign"
HEADERS = {
    "Content-Type": "application/json;charset=UTF-8",
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 15_1_1 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) weapp/4.3.9/public//1.0/"
    ),
}
SIGN_NAMES = {"CHECKIN": "签到", "CHECKOUT": "签退"}
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
STEP_ICONS = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️", "failed": "❌"}
COOKIE_VALUE = re.compile(r"[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]+")
COORDINATE = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)")
MOBILE_NUMBER = re.compile(r"(?<![0-9])1[ -]?[3-9](?:[ -]?[0-9]){9}(?![0-9])")
PHONE_ONLY = re.compile(r"(?:\+[0-9][0-9() .-]{6,}|\(?0[0-9]{2,3}\)?[- .][0-9-]{7,})")
TIMEOUT_SECONDS = 15
MAX_RESPONSE_BYTES = 256 * 1024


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


class TaskError(Exception):
    """A user-visible error with no account data."""


class SafeArgumentParser(argparse.ArgumentParser):
    def error(self, _message):
        raise TaskError("命令行参数无效，请使用 --help 查看可用参数")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def clock_time():
    return datetime.now().strftime("%H:%M:%S")


def log(message):
    print(f"[{clock_time()}] {message}", flush=True)


def elapsed(start):
    return round(monotonic() - start, 3)


def request_json(url, method, *, params=None, cookie=None, payload=None):
    headers = HEADERS.copy()
    if cookie is not None:
        headers["Cookie"] = cookie
    if params is not None:
        url = f"{url}?{urlencode(params)}"
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    # Keep credentials and session cookies on the HTTPS origin used by each API.
    client = build_opener(ProxyHandler({}), NoRedirect())
    request = Request(url, data=body, headers=headers, method=method)
    try:
        with client.open(request, timeout=TIMEOUT_SECONDS) as response:
            if not 200 <= response.status < 300:
                raise TaskError(f"接口请求失败（HTTP {response.status}）")
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as error:
        error.close()
        raise TaskError(f"接口请求失败（HTTP {error.code}）") from None
    except (TimeoutError, URLError, OSError):
        raise TaskError("接口连接或读取失败") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise TaskError("接口响应超出大小限制")
    try:
        result = json.loads(raw)
    except (ValueError, RecursionError):
        raise TaskError("接口响应无法解析为 JSON") from None
    if not isinstance(result, dict):
        raise TaskError("接口响应结构异常")
    return result


def require_response_data(result):
    if "status" in result and result["status"] is not True:
        raise TaskError("接口返回业务失败")
    data = result.get("data")
    if not isinstance(data, dict):
        raise TaskError("接口缺少业务数据")
    return data


def official_identity(result, secrets):
    nested = result.get("data")
    fields = (result, nested) if isinstance(nested, dict) else (result,)
    for key in ("nickname", "displayName", "username", "publicUid", "publicUID"):
        for record in fields:
            identity = record.get(key)
            if key in {"publicUid", "publicUID"} and type(identity) is int:
                identity = str(identity)
            if not isinstance(identity, str) or not identity.strip() or not identity.isprintable():
                continue
            if key not in {"publicUid", "publicUID"} and (
                MOBILE_NUMBER.search(identity)
                or PHONE_ONLY.fullmatch(identity)
            ):
                continue
            if any(secret and (identity == secret or (len(secret) >= 6 and secret in identity))
                   for secret in secrets):
                continue
            return identity
    return ""


def read_parameters():
    parser = SafeArgumentParser(description=TASK_NAME, allow_abbrev=False)
    parser.add_argument("--username", help="兼容旧版单账号配置，请优先使用 ETEAMS_ACCOUNTS")
    parser.add_argument("--password", help="兼容旧版单账号配置，请优先使用 ETEAMS_ACCOUNTS")
    parser.add_argument("--check_address", help="兼容旧版考勤地址配置")
    parser.add_argument("--latitude", help="兼容旧版考勤纬度配置")
    parser.add_argument("--longitude", help="兼容旧版考勤经度配置")
    parser.add_argument("--iyuu_token", help=argparse.SUPPRESS)
    parser.add_argument("--telegram_token", help=argparse.SUPPRESS)
    parser.add_argument("--telegram_chat_id", help=argparse.SUPPRESS)
    return parser.parse_args()


def configured_accounts(parameters):
    raw = os.environ.get("ETEAMS_ACCOUNTS", "")
    if raw.strip():
        accounts = []
        for line in raw.split("\n"):
            if line.strip():
                if line.endswith("\r"):
                    line = line[:-1]
                username, _, password = line.partition("|")
                accounts.append((username, password))
        return accounts
    if parameters.username is not None or parameters.password is not None:
        return [(parameters.username or "", parameters.password or "")]
    return []


def attendance_location(action, parameters):
    if action == "status":
        return None
    address = os.environ.get("ETEAMS_CHECK_ADDRESS", parameters.check_address or "").strip()
    latitude = os.environ.get("ETEAMS_LATITUDE", parameters.latitude or "").strip()
    longitude = os.environ.get("ETEAMS_LONGITUDE", parameters.longitude or "").strip()
    if not address or not address.isprintable():
        raise TaskError("提交考勤需要填写有效的 ETEAMS_CHECK_ADDRESS")
    if not COORDINATE.fullmatch(latitude) or not -90 <= Decimal(latitude) <= 90:
        raise TaskError("ETEAMS_LATITUDE 必须是介于 -90 和 90 之间的十进制纬度")
    if not COORDINATE.fullmatch(longitude) or not -180 <= Decimal(longitude) <= 180:
        raise TaskError("ETEAMS_LONGITUDE 必须是介于 -180 和 180 之间的十进制经度")
    return {"checkAddress": address, "latitude": latitude, "longitude": longitude}


class AccountRun:
    def __init__(self, index, account, action, location, dry_run):
        self.label = f"账号 {index}"
        self.account = account
        self.action = action
        self.location = location
        self.dry_run = dry_run
        self.username = ""
        self.password = ""
        self.session_secrets = ()
        self.identity = ""
        self.steps = Counter({key: 0 for key in STEP_ICONS})
        self.number = 0

    def step(self, name, operation, *, requires_network=False):
        self.number += 1
        started = monotonic()
        stage = f"{self.label} 阶段 {self.number} {name}"
        log(f"{stage} ｜ 开始")
        if self.steps["failed"]:
            outcome, detail = "skipped", "前置步骤失败"
        elif requires_network and self.dry_run:
            outcome, detail = "skipped", "预演不访问接口"
        else:
            try:
                detail = operation()
                outcome = "success"
            except TaskError as error:
                outcome, detail = "failed", str(error)
            except Exception:
                outcome, detail = "failed", "步骤执行异常"
        self.steps[outcome] += 1
        log(f"{stage} ｜ {STEP_ICONS[outcome]} {detail} ｜ 耗时 {elapsed(started):.3f} 秒")

    def validate(self):
        username, password = self.account
        self.username = username.strip()
        self.password = password
        if not self.username or not password.strip():
            raise TaskError("ETEAMS_ACCOUNTS 每行须填写账号|密码")
        return "账号参数有效"

    def report_identity(self, result):
        identity = official_identity(result, (self.password, *self.session_secrets))
        if identity and identity != self.identity:
            self.identity = identity
            log(f"{self.label} 官方身份：{identity}")

    def login(self):
        # Use a distinct, stable client identifier for each account.
        device_id = str(uuid5(NAMESPACE_URL, f"https://eteams.cn/{self.username}")).upper()
        result = request_json(LOGIN_URL, "POST", params={
            "username": self.username,
            "password": self.password,
            "loginTyp": "app_account",
            "imei": device_id,
            "version": "15.1.1",
            "secondImei": "",
            "adviceInfo": "iPhone",
        })
        session_id, eteams_id = result.get("jsessionid"), result.get("ETEAMSID")
        tenant_key, uid = result.get("tenantkey"), result.get("uid")
        if (
            ("status" in result and result["status"] is not True)
            or not all(isinstance(value, str) and COOKIE_VALUE.fullmatch(value)
                       for value in (session_id, eteams_id))
            or not all(type(value) in (str, int) and str(value).strip()
                       for value in (tenant_key, uid))
        ):
            raise TaskError("登录未返回有效的会话和账号字段")
        self.cookie = f"ETEAMSID={eteams_id}; JSESSIONID={session_id}"
        self.uid = uid
        self.session_secrets = (session_id, eteams_id, str(tenant_key), device_id)
        self.report_identity(result)
        return "已核验登录会话"

    def check_status(self):
        result = request_json(STATUS_URL, "GET", cookie=self.cookie)
        sign_status = require_response_data(result).get("signStatus")
        if not isinstance(sign_status, str) or sign_status not in SIGN_NAMES:
            raise TaskError("接口未返回可识别的签到或签退状态")
        self.sign_status = sign_status
        self.report_identity(result)
        return f"服务端当前提示{SIGN_NAMES[sign_status]}"

    def get_signature(self):
        if self.action != "auto" and self.sign_status != self.action.upper():
            raise TaskError("服务端考勤状态与配置操作不符，未提交考勤")
        result = request_json(SIGNATURE_URL, "GET", cookie=self.cookie, params={
            "clientVersion": "4.0.216",
            "clientTag": "public",
            "clientPackage": "com.weaver.teams",
            "devType": "1",
        })
        signature = require_response_data(result).get("signature")
        if not isinstance(signature, str) or not signature.strip():
            raise TaskError("接口未返回有效考勤签名")
        self.signature = signature
        self.session_secrets += (signature,)
        self.report_identity(result)
        return "已获取考勤签名"

    def submit(self):
        try:
            result = request_json(ATTEND_URL, "POST", cookie=self.cookie, params={
                "device": "Mobile",
                "engine": "WebKit",
                "browser": "Weapp",
                "os": "iOS",
                "osVersion": "15.1.1",
                "version": "4.3.9",
                "language": "zh_CN",
            }, payload={
                **self.location,
                "type": self.sign_status,
                "sign": self.signature,
                "userId": self.uid,
            })
        except TaskError as error:
            raise TaskError(f"{error}，考勤结果未获确认") from None
        if result.get("status") is not True:
            raise TaskError("服务端未明确确认考勤提交成功")
        self.report_identity(result)
        return f"{SIGN_NAMES[self.sign_status]}成功"

    def run(self):
        started = monotonic()
        log(f"------ {self.label} ------")
        self.step("检查账号参数", self.validate)
        self.step("登录", self.login, requires_network=True)
        self.step("查询考勤状态", self.check_status, requires_network=True)
        if self.action != "status":
            self.step("获取考勤签名", self.get_signature, requires_network=True)
            self.step("提交考勤", self.submit, requires_network=True)
        icon = STEP_ICONS["failed"] if self.steps["failed"] else STEP_ICONS["success"]
        label = f"{self.label}（{self.identity}）" if self.identity else self.label
        log(f"{label} {icon} ｜ {step_statistics(self.steps)} ｜ 耗时 {elapsed(started):.3f} 秒")
        return self.steps


def step_statistics(steps):
    return (
        f"总任务 {sum(steps.values())} ｜ 成功 {steps['success']} ｜ "
        f"已完成 {steps['alreadyComplete']} ｜ 跳过 {steps['skipped']} ｜ 失败 {steps['failed']}"
    )


def selected_for_notification():
    switch = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in FALSE_VALUES:
        return False
    selected = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selected is None:
        return True
    path = Path(__file__).absolute()
    identifiers = {CATALOG_ID, path.name}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts"), Path.cwd()):
        try:
            identifiers.add(path.relative_to(root).as_posix())
        except ValueError:
            continue
    selectors = re.split(r"[,;\s]+", selected)
    return any(fnmatchcase(identifier, selector) for selector in selectors for identifier in identifiers)


def notification_sender():
    api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    sender = getattr(api, "systemNotify", None)
    if callable(sender):
        return sender
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
    except Exception:
        sender = None
    if callable(sender):
        return sender
    directory = os.environ.get("QINGLONG_NOTIFY_DIR")
    roots = [Path(directory)] if directory else []
    roots.extend((Path("/ql/data/scripts"), Path("/ql/scripts")))
    for root in roots:
        try:
            path = root / "notify.py"
            if not path.is_file():
                continue
            spec = importlib.util.spec_from_file_location("_eteams_ql_notify", path)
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


def notify_summary(body, dry_run):
    try:
        if not selected_for_notification():
            return "已关闭或未列入通知范围"
        if dry_run:
            return "预演已生成通知摘要，离线未发送"
        # Third-party notifier output may include URLs, response bodies or secrets.
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            sender = notification_sender()
            if sender is None:
                return "青龙通知接口不可用"
            if sender(TASK_NAME, body) is False:
                return "青龙通知调用失败"
    except (Exception, SystemExit):
        return "青龙通知调用失败"
    return "已调用青龙通知"


def main():
    started = monotonic()
    started_at = datetime.now().astimezone().isoformat(timespec="seconds")
    dry_run = os.environ.get("ETEAMS_DRY_RUN", "").strip().lower() in TRUE_VALUES
    mode = "dry-run" if dry_run else "live"
    steps = Counter({key: 0 for key in STEP_ICONS})
    action = os.environ.get("ETEAMS_ATTEND_ACTION", "status").strip().lower()
    action_labels = {"status": "查询", "checkin": "签到", "checkout": "签退", "auto": "按状态提交"}
    success = failed = total = 0
    print(f"========== {TASK_NAME} ==========", flush=True)
    log(f"开始时间：{started_at}")
    log(f"运行模式：{'离线预演' if dry_run else '正式运行'} ｜ 操作：{action_labels.get(action, '无效配置')}")
    config_at = monotonic()
    log("阶段 1 检查任务配置 ｜ 开始")
    configuration_error = ""
    try:
        parameters = read_parameters()
        accounts = configured_accounts(parameters)
        total = len(accounts)
        if not accounts:
            raise TaskError("缺少 ETEAMS_ACCOUNTS，请填写每行一个账号|密码")
        if action not in action_labels:
            raise TaskError("ETEAMS_ATTEND_ACTION 请选择 status、checkin、checkout 或 auto")
        location = attendance_location(action, parameters)
    except TaskError as error:
        configuration_error = str(error)
    log(f"账号总数：{total}")
    if configuration_error:
        log(f"阶段 1 检查任务配置 ｜ ❌ {configuration_error} ｜ 耗时 {elapsed(config_at):.3f} 秒")
        failed = total
        status, final_label, exit_code = "configuration-error", "配置错误", 2
    else:
        log(f"阶段 1 检查任务配置 ｜ ✅ 参数已载入 ｜ 耗时 {elapsed(config_at):.3f} 秒")
        if any(value is not None for value in (
            parameters.iyuu_token, parameters.telegram_token, parameters.telegram_chat_id
        )):
            log("⚠️ 旧推送参数已迁移，请在青龙中配置推送渠道")
        for index, account in enumerate(accounts, 1):
            account_steps = AccountRun(index, account, action, location, dry_run).run()
            steps.update(account_steps)
            if account_steps["failed"]:
                failed += 1
            else:
                success += 1
        if failed:
            status = "partial-failure" if success else "failure"
            final_label, exit_code = ("部分账号失败" if success else "任务失败"), 1
        else:
            status, final_label, exit_code = ("dry-run", "预演成功", 0) if dry_run else ("success", "任务成功", 0)
    counts = f"账号总数 {total} ｜ 成功 {success} ｜ 失败 {failed}"
    log("阶段 2 处理任务通知 ｜ 开始")
    notify_at = monotonic()
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification = notify_summary((f"{final_label} ｜ {counts}\n{step_statistics(steps)}" + "\n" + _ql_run_footer), dry_run)
    log(f"阶段 2 处理任务通知 ｜ {notification} ｜ 耗时 {elapsed(notify_at):.3f} 秒")
    finished_at = datetime.now().astimezone().isoformat(timespec="seconds")
    duration = elapsed(started)
    print("----------------------------------------", flush=True)
    log(f"任务统计 ｜ {counts}")
    log(f"子任务统计 ｜ {step_statistics(steps)}")
    log(f"总耗时 {duration:.3f} 秒 ｜ 完成时间：{finished_at} ｜ 通知状态：{notification}")
    log(f"最终状态：{final_label}")
    summary = {
        "status": status,
        "mode": mode,
        "accounts": {"total": total, "success": success, "failed": failed},
        "steps": {"total": sum(steps.values()), **steps},
        "elapsedSeconds": duration,
        "finishedAt": finished_at,
        "notification": notification,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
