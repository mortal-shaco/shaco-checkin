#!/usr/bin/env python3
# name: 网易云音乐每日签到
# cron: 41 8 * * *
# qinglong-notification-tasks: 登录,每日签到
# SPDX-License-Identifier: Apache-2.0
# 改编自 FForeverand/wyy-action 的 checkin.py，保留原上游许可。
# https://gitlab.com/FForeverand/wyy-action/-/blob/77d645cc64bca643d5aea77e0777b99ed2f598a7/checkin.py
# https://www.apache.org/licenses/LICENSE-2.0

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import asyncio
import base64
import builtins
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
import hashlib
from http.client import HTTPException
from http.cookiejar import CookieJar
import importlib.util
import inspect
import io
import json
import os
from pathlib import Path
import re
from time import monotonic
from typing import NamedTuple, Optional
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener


NAME = "网易云音乐每日签到"
TASKS = ("登录", "每日签到")
STATES = ("success", "already_complete", "skipped", "failed")
STATE_LABELS = dict(zip(STATES, ("成功", "已完成", "跳过", "失败")))
ICONS = dict(zip(STATES, ("✅", "☑️", "⏭️", "❌")))
ENABLED = {"1", "true", "yes", "on"}
PHONE = re.compile(r"1[0-9]{10}")
BASE_URL = "https://music.163.com"
TIMEOUT = 10
MAX_RESPONSE_BYTES = 256 * 1024
IV = b"0102030405060708"
# 上游 WEAPI 协议常量，encSecKey 与第二轮 AES 密钥配套。
ENC_SEC_KEY = (
    "84ca47bca10bad09a6b04c5c927ef077d9b9f1e37098aa3eac6ea70eb59df0aa28"
    "b691b7e75e4f1f9831754919ea784c8f74fbfadf2898b0be17849fd656060162857"
    "830e241aba44991601f137624094c114ea8d17bce815b0cd4e5b8e2fbaba978c6d1"
    "d14dc3d1faf852bdd28818031ccdaaa13a6018e1024e2aae98844210"
)


class TaskError(Exception):
    """可写入日志和通知的固定业务错误。"""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Outcome(NamedTuple):
    state: str
    message: str
    points: Optional[int] = None


def flag(name):
    return os.getenv(name, "").strip().lower() in ENABLED


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def prepare_request(aes, path, data, login=False):
    def encrypt(key, payload):
        padding = aes.block_size - len(payload) % aes.block_size
        cipher = aes.new(key, aes.MODE_CBC, IV)
        return base64.b64encode(cipher.encrypt(payload + bytes([padding]) * padding))

    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    params = encrypt(b"TA3YiYCfY2dDJQgg", encrypt(b"0CoJUm6Qyw8W8jud", payload))
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/84.0.4147.89 Safari/537.36",
        "Referer": BASE_URL + "/",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    if login:
        headers["Cookie"] = (
            "os=pc; osver=Microsoft-Windows-10-Professional-build-10586-64bit; "
            "appver=2.0.3.131777; channel=netease; __remember_me=true;"
        )
    form = urlencode({"params": params, "encSecKey": ENC_SEC_KEY}).encode("ascii")
    return Request(BASE_URL + path, data=form, headers=headers, method="POST")


def read_response(opener, request):
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            if response.status != 200:
                raise TaskError(f"服务返回 HTTP {response.status}")
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as error:
        error.close()
        raise TaskError(f"服务返回 HTTP {error.code}") from None
    except (OSError, HTTPException):
        raise TaskError("网络请求失败或超时") from None

    if len(raw) > MAX_RESPONSE_BYTES:
        raise TaskError("服务响应超过允许的大小")
    try:
        data = json.loads(raw)
    except ValueError:
        raise TaskError("服务响应无法解析为 JSON") from None
    if not isinstance(data, dict) or type(data.get("code")) is not int:
        raise TaskError("服务响应缺少有效业务状态码")
    return data


def reject(code):
    suffix = f"（状态码 {code}）" if -9999 <= code <= 9999 else ""
    raise TaskError("服务未确认任务成功" + suffix)


def login_account(aes, opener, line):
    phone, delimiter, password = line.partition("|")
    phone = phone.strip()
    if not delimiter or not PHONE.fullmatch(phone) or not password.strip():
        raise TaskError("账号格式错误，请填写中国大陆手机号和密码，中间使用竖线")
    if aes is None:
        raise TaskError("缺少 PyCryptodome 依赖，请通过青龙的 Python 依赖管理安装")
    try:
        request = prepare_request(aes, "/weapi/login/cellphone", {
            "phone": phone,
            "countrycode": "86",
            "password": hashlib.md5(password.encode("utf-8")).hexdigest(),
            "rememberLogin": "true",
        }, login=True)
    except ValueError:
        raise TaskError("无法生成登录请求，请检查凭据编码和运行环境") from None
    if opener is None:
        return Outcome("skipped", "已验证凭据格式并生成登录请求，离线预演未发送")

    data = read_response(opener, request)
    if data["code"] != 200:
        reject(data["code"])
    profile = data.get("profile")
    if isinstance(profile, dict):
        nickname = profile.get("nickname")
        uid = profile.get("userId")
        if isinstance(nickname, str) and nickname.isprintable() and not (
            PHONE.search(nickname) or password in nickname
        ):
            log(f"账号昵称 {nickname}")
        elif type(uid) is int and uid > 0 and str(uid) not in {phone, password}:
            log(f"账号公开 UID {uid}")
    return Outcome("success", "登录成功")


def check_in(aes, opener):
    request = prepare_request(aes, "/weapi/point/dailyTask", {"type": 0})
    if opener is None:
        return Outcome("skipped", "已生成签到请求，离线预演未发送")

    data = read_response(opener, request)
    if data["code"] == -2:
        return Outcome("already_complete", "今日已签到")
    if data["code"] != 200:
        reject(data["code"])
    if data.get("error") or any(
        isinstance(message, str) and re.search(
            r"不支持|未登录|请(?:重新)?登录|(?:登录|会话)(?:已)?(?:过期|失效)|失败|异常|错误"
            r"|\b(?:unsupported|not supported|not logged in|login required|failed|error)\b",
            message,
            re.IGNORECASE,
        )
        for message in (data.get("msg"), data.get("message"))
    ):
        raise TaskError("服务返回签到拒绝信息")
    # 上游从成功响应的顶层 point 读取本次签到经验。
    points = data.get("point")
    if type(points) is not int or not 0 <= points <= 100000:
        raise TaskError("服务未返回有效签到经验")
    return Outcome("success", f"签到成功，经验 +{points}", points)


def run_stage(number, name, action):
    start = monotonic()
    log(f"阶段 {number}/{len(TASKS)} {name}开始")
    try:
        outcome = action() if action else Outcome("skipped", "登录阶段失败")
    except TaskError as error:
        outcome = Outcome("failed", str(error))
    log(f"{ICONS[outcome.state]} 阶段 {number}/{len(TASKS)} {name} · {outcome.message}（{monotonic() - start:.2f} 秒）")
    return outcome


def counts_text(counts):
    return "，".join(f"{label} {counts[state]}" for state, label in STATE_LABELS.items())


def run_account(index, line, aes, dry_run):
    start = monotonic()
    log(f"账号 {index} 开始")
    opener = None if dry_run else build_opener(NoRedirect(), HTTPCookieProcessor(CookieJar()))
    login = run_stage(1, TASKS[0], lambda: login_account(aes, opener, line))
    sign_in_action = None if login.state == "failed" else lambda: check_in(aes, opener)
    sign_in = run_stage(2, TASKS[1], sign_in_action)
    outcomes = (login, sign_in)
    counts = {state: sum(item.state == state for item in outcomes) for state in STATES}
    log(f"账号 {index} · 共 {len(TASKS)} 项，{counts_text(counts)}，耗时 {monotonic() - start:.2f} 秒")
    return dict(zip(TASKS, outcomes))


def notify_sender():
    api = globals().get("QLAPI", getattr(builtins, "QLAPI", None))
    send = getattr(api, "systemNotify", None)
    if callable(send):
        return send
    try:
        from notify import send
    except ImportError:
        pass
    else:
        if callable(send):
            return send

    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    custom_dir = os.getenv("QINGLONG_NOTIFY_DIR")
    if custom_dir:
        directories.insert(0, Path(custom_dir))
    for directory in directories:
        path = directory / "notify.py"
        if not path.is_file():
            continue
        spec = importlib.util.spec_from_file_location("_qinglong_notify", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if callable(getattr(module, "send", None)):
            return module.send
    return None


def send_notification(body, dry_run):
    if dry_run:
        return "离线预演已关闭"
    # 上架包装器将 auto 和 QINGLONG_NOTIFY_SCRIPTS 的选择转换为总开关。
    if not flag("QINGLONG_NOTIFY"):
        return "已关闭"
    try:
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            send = notify_sender()
            if send is None:
                return "⚠️ 通知接口不可用"
            delivered = send(NAME, body)
            if inspect.iscoroutine(delivered):
                delivered = asyncio.run(delivered)
        if delivered is False:
            return "⚠️ 通知发送失败"
        return "已调用配置的通知渠道"
    except (Exception, SystemExit):
        return "⚠️ 通知发送失败"


def main():
    started = datetime.now()
    start = monotonic()
    dry_run = flag("WYY_DRY_RUN")
    mode = "dry-run" if dry_run else "live"
    # 只按换行分账，避免截断密码中合法的竖线和其他字符。
    lines = [line.removesuffix("\r") for line in os.getenv("WYY_ACCOUNTS", "").split("\n") if line.strip()]
    print(f"──────── {NAME} ────────", flush=True)
    log(f"开始时间 {started:%Y-%m-%d %H:%M:%S} · 模式 {'离线预演' if dry_run else '实际执行'} · 账号数 {len(lines)}")

    configuration_error = ""
    if not lines:
        configuration_error = "请在青龙环境变量 WYY_ACCOUNTS 中配置至少一个账号"
    try:
        from Crypto.Cipher import AES
    except (ImportError, OSError):
        AES = None
        if lines:
            configuration_error = "缺少 PyCryptodome 依赖，请通过青龙的 Python 依赖管理安装"
    if configuration_error:
        log(f"❌ 配置阶段 · {configuration_error}")

    results = [run_account(index, line, AES, dry_run) for index, line in enumerate(lines, 1)]
    task_details = {
        name: {state: sum(result[name].state == state for result in results) for state in STATES}
        for name in TASKS
    }
    failed = sum(any(outcome.state == "failed" for outcome in result.values()) for result in results)
    skipped = len(results) - failed if dry_run else 0
    succeeded = len(results) - failed - skipped
    points = [result[TASKS[1]].points for result in results if result[TASKS[1]].points is not None]

    if configuration_error:
        status, label, exit_code = "configuration-error", "配置错误", 2
    elif failed:
        status, label, exit_code = ("partial-failure", "部分失败", 1) if succeeded else ("failure", "失败", 1)
    elif dry_run:
        status, label, exit_code = "dry-run", "离线预演完成", 0
    else:
        status, label, exit_code = "success", "成功", 0

    account_totals = {"total": len(results), "success": succeeded, "skipped": skipped, "failed": failed}
    totals = [f"账号共 {len(results)} 个，成功 {succeeded}，跳过 {skipped}，失败 {failed}"]
    totals.extend(f"{name} · {counts_text(counts)}" for name, counts in task_details.items())
    if points:
        totals.append(f"本次签到共获得经验 {sum(points)}")
    if configuration_error:
        totals.append(configuration_error)
    account_messages = [
        f"账号 {index} · " + "，".join(f"{name} {item.message}" for name, item in result.items())
        for index, result in enumerate(results, 1)
    ]
    notification_status = send_notification("\n".join(totals + account_messages), dry_run)

    print("----------------------------------------", flush=True)
    for line in totals:
        log(line)
    log(f"通知状态 {notification_status} · 总耗时 {monotonic() - start:.2f} 秒 · 完成时间 {datetime.now():%Y-%m-%d %H:%M:%S}")
    log(f"最终状态：{label}")
    summary = {
        "mode": mode,
        "status": status,
        "accounts": account_totals,
        "task_details": task_details,
        "checkin_points": sum(points) if points else None,
        "notification": notification_status,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
