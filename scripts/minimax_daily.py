#!/usr/bin/env python3
# name: MiniMax Code 每日签到
# cron: 45 10 * * *
# SPDX-License-Identifier: MIT
# 原作：L0NE-6，MiniMax-Daily v1.0.0
# Copyright (c) L0NE-6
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

从已登录的 MiniMax Code 客户端手动取得仍在有效期内的 accessToken，并将
MINIMAX_SITE 设为对应站点。每行也可写为 用户ID|访问令牌。请使用青龙的敏感
环境变量保管凭据，过期后重新登录并更新该变量。支持旧版 JWT，使用相同变量。
MINIMAX_DRY_RUN=1 只验证配置和展示步骤。
"""
# qinglong-notification-policy: begin
import fnmatch as _ql_notify_fnmatch
import os as _ql_notify_os
import re as _ql_notify_re
_ql_notify_raw = _ql_notify_os.environ.get("QINGLONG_NOTIFY")
if _ql_notify_raw is None or str(_ql_notify_raw).strip().lower() in {"", "auto"}:
    _ql_notify_selection = _ql_notify_os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if _ql_notify_selection is None:
        _ql_notify_enabled = False
    else:
        _ql_notify_selectors = [item.lower() for item in _ql_notify_re.split(r"[,;\s]+", _ql_notify_selection.strip()) if item]
        _ql_notify_identities = ('9edd1c7fd0a8f1fa', 'scripts/minimax_daily.py', 'minimax_daily.py', 'minimax_daily')
        _ql_notify_enabled = any(
            _ql_notify_fnmatch.fnmatch(identity, selector)
            for selector in _ql_notify_selectors
            for identity in _ql_notify_identities
        )
    _ql_notify_os.environ["QINGLONG_NOTIFY"] = "1" if _ql_notify_enabled else "0"
# qinglong-notification-policy: end

import fnmatch
import hashlib
import http.client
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


TITLE = "MiniMax Code 每日签到"
CATALOG_ID = "9edd1c7fd0a8f1fa"
CREDENTIAL_ENV = "MINIMAX_ACCESS_TOKEN"
UID_ENV = "MINIMAX_REAL_USER_ID"
SWITCH_ON = {"1", "true", "yes", "on"}
SWITCH_OFF = {"0", "false", "no", "off"}
STATUS_PATH = "/minimax-cloud/api/v1/signin/status"
CLAIM_PATH = "/minimax-cloud/api/v1/signin/claim"
IDENTITY_PATH = "/v1/api/user/info"
TIMEOUT = 20
MAX_RESPONSE_BYTES = 512 * 1024
ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌", "warning": "⚠️"}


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


def signed_request(base_url, desktop_version, path, token, uid, method="GET", body=""):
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
    request = urllib.request.Request(
        base_url + target, data=body.encode() if method == "POST" else None,
        headers=headers, method=method,
    )
    # 请求目标固定，拒绝重定向，且不将携带凭据的请求交给环境代理。
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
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

    if code != 200:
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


def business_data(response, require_code=True):
    base = response.get("base_resp")
    if base is not None or require_code:
        code = base.get("status_code") if isinstance(base, dict) else None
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


def public_identity(user, credentials):
    private_fields = (
        "token", "accessToken", "refreshToken", "session", "phone", "mobile",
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
        if re.search(r"mmoat_|mmort_|eyJ[A-Za-z0-9_-]+\.", value, re.IGNORECASE):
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


def display_number(data, key):
    value = data.get(key)
    return value if type(value) is int and 0 <= value <= 1000000000 else None


def read_status(request, uid):
    data = business_data(request(STATUS_PATH, uid))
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
    state = day.get("status")
    if type(state) is not int or state not in (0, 1, 2, 3):
        raise TaskError("ERROR", "今日签到状态无法识别")
    streak = display_number(day, "day_no")
    points = display_number(day, "points")
    streak_text = f"连签第 {streak} 天" if streak else "7 天周期"
    if state == 3:
        report = f"今日已签到（{streak_text}）"
        return "already", report, {
            "result": "ALREADY", "report": report, "day_no": streak, "points": points,
        }
    if state == 2:
        reward = f"{points} 积分" if points is not None else "积分"
        report = f"今日可领取{reward}（{streak_text}）"
        return "success", report, {"result": "PENDING", "report": report}
    report = f"今日不可领取（{streak_text}）"
    return "success", report, {"result": "INACTIVE", "report": report}


def claim_reward(request, uid):
    data = business_data(request(CLAIM_PATH, uid, method="POST", body="{}"))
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
        report += f"（连签第 {day} 天）"
    return status, report, {"result": result, "report": report, "points": points, "day_no": day}


class AccountLog:
    def __init__(self, number):
        self.number = number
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
            self.record(label, "failed", str(exc), start)
            raise
        self.record(label, status, report, start)
        return value

    def record(self, label, status, report, start):
        bucket = "skipped" if status == "warning" else status
        self.counts[bucket] += 1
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


def validate_account(line, default_uid):
    return "success", "凭据格式有效", parse_account(line, default_uid)


def run_account(line, default_uid, credentials, base_url, version, action, dry_run, timeline):
    uid, token = timeline.step("校验账号配置", lambda: validate_account(line, default_uid))
    if dry_run:
        timeline.skip("查询账号资料", "断网预演")
        timeline.skip("查询签到状态", "断网预演")
        timeline.skip("领取签到积分", "仅查询模式" if action == "status" else "断网预演")
        return {"result": "DRY_RUN", "report": "断网预演通过，账号配置有效"}

    def request(path, user_id, **kwargs):
        return signed_request(base_url, version, path, token, user_id, **kwargs)

    uid = timeline.step("查询账号资料", lambda: lookup_identity(request, uid, credentials))
    outcome = timeline.step("查询签到状态", lambda: read_status(request, uid))
    if action == "auto" and outcome["result"] == "PENDING":
        return timeline.step("领取签到积分", lambda: claim_reward(request, uid))
    timeline.skip("领取签到积分", "仅查询模式" if action == "status" else outcome["report"])
    return outcome


# 独立进程隔离通知超时、退出和输出。预演时仅允许无网络的 Python 通知。
PYTHON_NOTIFY = r"""
import importlib.util
import json
from pathlib import Path
import sys

offline = sys.argv[1] == "1"
blocked = []
if offline:
    def guard(event, args):
        if event.startswith(("socket.", "subprocess.", "os.exec", "os.spawn",
                             "os.posix_spawn", "os.system", "ctypes.")):
            blocked.append(True)
            raise RuntimeError("offline")
    sys.addaudithook(guard)

sys.path.insert(0, sys.argv[2])
try:
    from notify import send
except Exception:
    send = None
if not callable(send):
    for filename in sys.argv[3:]:
        try:
            path = Path(filename).resolve()
            if not path.is_file():
                continue
            sys.path.insert(0, str(path.parent))
            spec = importlib.util.spec_from_file_location("_qinglong_notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
        except Exception:
            continue
        if callable(send):
            break

if not callable(send):
    sys.exit(5 if blocked else 3)
title, body = json.load(sys.stdin)
try:
    result = send(title, body)
except Exception:
    sys.exit(5 if blocked else 4)
sys.exit(5 if blocked else 4 if result is False else 0)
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
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in SWITCH_ON
    path = Path(__file__).resolve()
    selectors = {CATALOG_ID, path.name}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        if root in path.parents:
            selectors.add(path.relative_to(root).as_posix())
    if "scripts" in path.parts:
        index = len(path.parts) - 1 - path.parts[::-1].index("scripts")
        selectors.add(Path(*path.parts[index + 1:]).as_posix())
    patterns = re.split(r"[,;\s]+", selection.strip())
    return any(fnmatch.fnmatchcase(value, pattern) for pattern in patterns for value in selectors)


def notify(summary, dry_run, status_label):
    if not notification_enabled():
        return "已关闭或当前脚本未列入通知范围"
    body = (
        f"{status_label}\n账号总数 {summary['accounts']}，成功 {summary['success']}，"
        f"失败 {summary['failed']}。\n子任务 {format_counts(summary['steps'])}。"
    )
    options = dict(
        input=json.dumps([TITLE, body], ensure_ascii=False).encode(),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20,
        env={key: value for key, value in os.environ.items() if key not in (CREDENTIAL_ENV, UID_ENV)},
    )
    roots = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    override = os.environ.get("QINGLONG_NOTIFY_DIR")
    if override:
        roots.insert(0, Path(override))
    paths = [str(root / "notify.py") for root in roots]
    try:
        code = subprocess.run(
            [sys.executable, "-B", "-c", PYTHON_NOTIFY, "1" if dry_run else "0",
             str(Path(__file__).resolve().parent), *paths],
            **options,
        ).returncode
        if code == 3 and not dry_run:
            for root in roots:
                path = root / "sendNotify.js"
                if path.is_file():
                    code = subprocess.run(["node", "-e", JS_NOTIFY, str(path.resolve())], **options).returncode
                    if code != 3:
                        break
    except (OSError, subprocess.SubprocessError, ValueError):
        return "通知失败或不可用"
    return {
        0: "已交给青龙通知组件",
        3: "预演未找到可用的离线通知组件" if dry_run else "青龙通知组件不可用",
        5: "预演禁止通知联网",
    }.get(code, "通知失败")


def account_configuration(args):
    dry_run = os.environ.get("MINIMAX_DRY_RUN", "").strip().lower()
    if dry_run and dry_run not in SWITCH_ON | SWITCH_OFF:
        raise TaskError("ERROR", "MINIMAX_DRY_RUN 开关无效")
    action = args[0] if args else "auto"
    if len(args) > 1 or action not in {"status", "auto"}:
        raise TaskError("ERROR", "命令无效，可用命令为 auto 和 status")
    site = os.environ.get("MINIMAX_SITE", "").strip().lower() or "cn"
    if site in {"global", "intl", "international", "en", "io"}:
        host = "https://agent.minimax.io"
    elif site == "cn":
        host = "https://agent.minimax.cn"
    else:
        raise TaskError("ERROR", "站点配置无效，请选择 cn 或 global")
    version = os.environ.get("MINIMAX_DESKTOP_VERSION", "3.1.6").strip()
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", version) or len(version) > 24:
        raise TaskError("ERROR", "桌面版本格式无效")
    return action, host, version


def main(args):
    started = time.monotonic()
    start_time = timestamp("%Y-%m-%d %H:%M:%S %z")
    dry_run_switch = os.environ.get("MINIMAX_DRY_RUN", "").strip().lower()
    dry_run = dry_run_switch in SWITCH_ON
    lines = [line.strip() for line in os.environ.get(CREDENTIAL_ENV, "").splitlines() if line.strip()]
    default_uid = os.environ.get(UID_ENV, "").strip()
    steps = dict(success=0, already=0, skipped=0, failed=0)
    success = failed = config_failed = 0
    config_error = False
    log(f"========== {TITLE} ==========")
    log(f"开始时间 {start_time}")
    mode = "断网预演" if dry_run else "正式运行"
    action_label = "仅查询" if args == ["status"] else "自动签到"
    log(f"运行模式 {mode} · {action_label} · 账号总数 {len(lines)}")
    log("阶段 0 检查运行配置")
    config_started = time.monotonic()
    try:
        action, host, version = account_configuration(args)
        if not lines:
            raise TaskError("NO_AUTH", f"请配置 {CREDENTIAL_ENV}，每行一个账号")
    except TaskError as exc:
        config_error = True
        failed = len(lines)
        log(f"阶段 0 ❌ {exc} · {time.monotonic() - config_started:.2f} 秒")
        emit({"result": exc.result, "report": str(exc)})
    else:
        log(f"阶段 0 ✅ 运行配置有效 · {time.monotonic() - config_started:.2f} 秒")
        if default_uid and len(lines) > 1:
            log(f"阶段 0 ⚠️ 多账号仅使用逐行配置或接口返回的用户 ID")
            default_uid = ""
        credentials = {line.partition("|")[2].strip() or line for line in lines}
        for index, line in enumerate(lines, start=1):
            timeline = AccountLog(index)
            try:
                result = run_account(
                    line, default_uid, credentials, host, version, action, dry_run, timeline,
                )
            except TaskError as exc:
                failed += 1
                config_failed += exc.result == "NO_AUTH"
                result = {"result": exc.result, "report": str(exc)}
            except Exception:
                failed += 1
                if not timeline.counts["failed"]:
                    timeline.counts["failed"] += 1
                report = "账号执行遇到未预期错误"
                log(f"账号 {index} · 阶段 {timeline.stage} ❌ {report}")
                result = {"result": "ERROR", "report": report}
            else:
                success += 1
            if result["result"] in {"NO_AUTH", "ERROR", "NO_SESSION", "NETWORK"}:
                names = ("校验账号配置", "查询账号资料", "查询签到状态", "领取签到积分")
                for name in names[timeline.stage:]:
                    timeline.skip(name, "前序阶段失败")
            for key in steps:
                steps[key] += timeline.counts[key]
            timeline.finish()
            if len(lines) > 1:
                result["account"] = index
            emit(result)

    if config_error or (failed and config_failed == failed and not success):
        status, status_label, code = "configuration-error", "配置错误", 2
    elif failed:
        status, status_label, code = (
            ("partial-failure", "部分账号失败", 1) if success else ("failure", "任务失败", 1)
        )
    elif dry_run:
        status, status_label, code = "dry-run", "断网预演通过", 0
    else:
        status, status_label, code = "success", "任务成功", 0

    summary = {
        "status": status, "mode": "dry-run" if dry_run else "live", "accounts": len(lines),
        "success": success, "failed": failed, "steps": steps, "exitCode": code,
    }
    try:
        offline = dry_run_switch not in SWITCH_OFF | {""}
        notification = notify(summary, offline, status_label)
    except Exception:
        notification = "通知失败"
    finish_time = timestamp("%Y-%m-%d %H:%M:%S %z")
    elapsed = round(time.monotonic() - started, 2)
    summary.update(
        notification=notification, startTime=start_time, finishTime=finish_time, durationSeconds=elapsed,
    )
    log("----------------------------------------")
    log(f"任务统计 · 账号总数 {len(lines)}，成功 {success}，失败 {failed}")
    log(f"子任务统计 · {format_counts(steps)}")
    log(f"结束时间 {finish_time} · 总耗时 {elapsed:.2f} 秒 · 通知 {notification}")
    log(f"最终状态 · {status_label}（退出码 {code}）")
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
