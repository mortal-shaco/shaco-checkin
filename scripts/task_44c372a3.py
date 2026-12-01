#!/usr/bin/env python3
# name: 职校家园实习签到
# cron: 39 10 * * *
# SPDX-License-Identifier: GPL-3.0-only
# qinglong-notification-tasks: 参数校验,获取签名令牌,账号登录,实习签到
"""
github：rialll
原项目：https://github.com/rialll/fuckZXJY
采集来源：kido112/fuckZXJY，72063bc098ef6bb3afee4c3c34cf0ff5dc3cd649
青龙维护版（2026-12-01）：将账号配置迁移到环境变量，仅以 HTTPS 访问业务接口。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
import gzip
import hashlib
import hmac
import http.client
import importlib
import importlib.util
import inspect
import io
import json
import math
import os
from pathlib import Path
import re
import time
import unicodedata
import zlib


TITLE = "职校家园实习签到"
ACCOUNT_ENV = "ZXJY_ACCOUNTS"
HOST = "sxbaapp.vae.ha.cn"
# 上游客户端公开的协议常量，由服务端令牌参与每次签名。
CLIENT_SIGNING_KEY = b"Anything_2023"
TIMEOUT_SECONDS = 12
MAX_RESPONSE_BYTES = 256 * 1024
ON = {"1", "true", "yes", "on"}
OFF = {"", "0", "false", "no", "off"}
STAGES = ("参数校验", "获取签名令牌", "账号登录", "实习签到")
COUNTS = ("success", "already_complete", "skipped", "failed")
ICONS = dict(zip(COUNTS, ("✅", "☑️", "⏭️", "❌")))


class TaskError(Exception):
    """可以公开的业务或配置错误。"""


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError()
    return fields


def parse_account(line):
    try:
        account = json.loads(line, object_pairs_hook=unique_fields)
    except (ValueError, RecursionError):
        raise TaskError("账号行必须是字段唯一的 JSON 对象") from None
    if not isinstance(account, dict):
        raise TaskError("账号行必须是 JSON 对象")
    enabled = account.get("enabled", True)
    if type(enabled) is not bool:
        raise TaskError("enabled 必须是 JSON 布尔值")
    if not enabled:
        return None

    required = ("phone_number", "password", "address", "phonetype")
    optional = {"dToken", "enabled", "longitude", "latitude", "pushtoken", "modify_coordinates"}
    if account.keys() - (set(required) | optional):
        raise TaskError("账号对象包含未支持的字段")
    for key in required:
        if not isinstance(account.get(key), str) or not account[key].strip():
            raise TaskError(f"缺少有效的 {key} 字符串")
    if not re.fullmatch(r"\+?[0-9]{7,15}", account["phone_number"]):
        raise TaskError("phone_number 格式无效")
    if not re.fullmatch(r"[\x20-\x7e\xa0-\xff]+", account["phonetype"]):
        raise TaskError("phonetype 必须符合原客户端 HTTP 请求头格式")
    if not isinstance(account.setdefault("dToken", ""), str):
        raise TaskError("dToken 必须是字符串")
    try:
        account["password"].encode("utf-8")
    except UnicodeError:
        raise TaskError("password 包含无效 Unicode 字符") from None

    for key, bound in (("longitude", 180), ("latitude", 90)):
        raw = account.get(key)
        try:
            value = float(raw) if type(raw) in (str, float, int) else math.nan
        except (ValueError, OverflowError):
            value = math.nan
        if not math.isfinite(value) or not -bound <= value <= bound:
            raise TaskError(f"{key} 必须是实习地点范围内的有效经纬度数值")
        account[key] = value
    if account["longitude"] == account["latitude"] == 0:
        raise TaskError("请填写实际实习地点的经纬度，不能使用默认原点")
    return account


def post(endpoint, payload=None, token="", phone=""):
    headers = {"content-type": "application/json;charset=UTF-8"}
    body = None
    if payload is not None:
        # 使用和上游一致的 JSON 字符串，同时作为签名输入与请求正文。
        body = json.dumps(payload).encode("utf-8")
        signature = hmac.new(CLIENT_SIGNING_KEY, body + token.encode("utf-8"), hashlib.sha256)
        headers.update({
            "os": "android", "phone": phone, "appversion": "56",
            "sign": signature.hexdigest(), "accept-encoding": "gzip",
            "user-agent": "okhttp/3.14.9",
        })
    connection = http.client.HTTPSConnection(HOST, timeout=TIMEOUT_SECONDS)
    try:
        connection.request("POST", "/interface/" + endpoint, body=body, headers=headers)
        with connection.getresponse() as response:
            if not 200 <= response.status < 300:
                raise TaskError(f"HTTPS 请求失败（HTTP {response.status}）")
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise TaskError("响应超过大小限制")
            if response.getheader("Content-Encoding", "").strip().lower() == "gzip":
                with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
                    raw = stream.read(MAX_RESPONSE_BYTES + 1)
                if len(raw) > MAX_RESPONSE_BYTES:
                    raise TaskError("解压后的响应超过大小限制")
        result = json.loads(raw)
    except TimeoutError:
        raise TaskError("HTTPS 请求超时") from None
    except (OSError, http.client.HTTPException):
        raise TaskError("HTTPS 请求或响应读取失败") from None
    except (ValueError, RecursionError, EOFError, zlib.error):
        raise TaskError("服务响应无法解析") from None
    finally:
        connection.close()
    if not isinstance(result, dict):
        raise TaskError("服务响应缺少业务状态")
    code = result.get("code")
    if type(code) is not int or code != 1001:
        display = f"（业务码 {code}）" if type(code) is int and 100 <= code <= 9999 else ""
        raise TaskError("服务未确认成功" + display)
    return result.get("data")


def get_token():
    data = post("token.ashx")
    token = data.get("token") if isinstance(data, dict) else None
    if not isinstance(token, str) or not token.strip():
        raise TaskError("服务未返回有效签名令牌")
    try:
        token.encode("utf-8")
    except UnicodeError:
        raise TaskError("服务返回的签名令牌格式无效") from None
    return token


def login(account, token):
    phone = account["phone_number"]
    payload = {
        "phone": phone,
        "password": hashlib.md5(account["password"].encode("utf-8")).hexdigest(),
        "dtype": 6,
        "dToken": account["dToken"],
    }
    data = post("relog.ashx", payload, token, phone)
    uid = data.get("uid") if isinstance(data, dict) else None
    if type(uid) is not int and (not isinstance(uid, str) or not uid.strip()):
        raise TaskError("服务未返回有效账号标识")
    return data


def check_in(account, token, uid):
    time.sleep(1)
    payload = {
        "dtype": 1,
        "uid": uid,
        "address": account["address"],
        "phonetype": account["phonetype"],
        "probability": 2,
        "longitude": account["longitude"],
        "latitude": account["latitude"],
    }
    post("clockindaily20220827.ashx", payload, token, account["phonetype"])


def log_identity(data, account, token):
    # 签到接口使用 uid 指定写入对象，因此只展示明确可公开的身份字段。
    private_values = (
        account["phone_number"], account["password"], account["dToken"], token,
        hashlib.md5(account["password"].encode("utf-8")).hexdigest(),
        account["address"], account["phonetype"],
    )
    for field in ("nickname", "username", "displayName", "display_name", "publicUid", "publicUID", "public_uid"):
        value = data.get(field)
        if type(value) is int and field.startswith("public"):
            value = str(value)
        if not isinstance(value, str) or not value.strip() or len(value) > 160:
            continue
        if any(unicodedata.category(char).startswith("C") or char in "\u2028\u2029" for char in value):
            continue
        if re.search(r"(?<![0-9])[0-9]{7,15}(?![0-9])", value) and (
            not field.startswith("public") or re.search(r"(?<![0-9])1[3-9][0-9]{9}(?![0-9])", value)
        ):
            continue
        if any(secret and (value == secret or (len(secret) >= 4 and secret in value)) for secret in private_values):
            continue
        print(f"{clock()}  官方账号身份 {value}")
        return


def clock():
    return datetime.now().strftime("%H:%M:%S")


def counts_text(counts):
    return (
        f"成功 {counts['success']}｜已完成 {counts['already_complete']}｜"
        f"跳过 {counts['skipped']}｜失败 {counts['failed']}"
    )


def stage_log(index, state, message, elapsed):
    print(f"{clock()}  {index + 1}. {STAGES[index]} {ICONS[state]} {message}（{elapsed:.2f} 秒）")


def run_account(index, line, dry_run, checkin_enabled, totals, configuration_valid):
    print(f"{clock()}  ── 账号 {index} ──")
    account_started = started = time.monotonic()
    results = []

    def report(state, message):
        stage = len(results)
        stage_log(stage, state, message, time.monotonic() - started)
        totals[STAGES[stage]][state] += 1
        results.append(state)

    status = "skipped"
    reason = "账号已停用" if configuration_valid else "运行配置无效"
    try:
        account = parse_account(line) if configuration_valid else None
        if account is None:
            report("skipped", reason)
        else:
            report("success", "账号配置通过")
            if account.get("pushtoken") or account.get("modify_coordinates"):
                print(f"{clock()}  ⚠️ 已忽略旧推送配置或坐标扰动选项")
            if dry_run:
                reason = "离线预演，已校验配置"
                status = "validated"
            elif not checkin_enabled:
                reason = "尚未显式开启实习签到"
            else:
                started = time.monotonic()
                token = get_token()
                report("success", "签名令牌已取得")
                started = time.monotonic()
                data = login(account, token)
                report("success", "服务已确认登录")
                log_identity(data, account, token)
                started = time.monotonic()
                check_in(account, token, data["uid"])
                reason = "签到成功"
                report("success", reason)
                status = "success"
    except TaskError as error:
        status = "failed"
        reason = f"{STAGES[len(results)]}失败，{error}"
        report("failed", str(error))

    while len(results) < len(STAGES):
        started = time.monotonic()
        report("skipped", "前序阶段失败" if status == "failed" else reason)
    counts = {state: results.count(state) for state in COUNTS}
    print(f"{clock()}  账号 {index} 总任务 {len(STAGES)}｜{counts_text(counts)}｜"
          f"耗时 {time.monotonic() - account_started:.2f} 秒")
    return {"account": index, "status": status, "reason": reason}


def notification_sender():
    api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    if api is None:
        for module_name in ("qinglong", "QLAPI"):
            try:
                module = importlib.import_module(module_name)
            except ImportError:
                continue
            api = getattr(module, "QLAPI", module)
            if callable(getattr(api, "systemNotify", None)):
                break
    system_notify = getattr(api, "systemNotify", None)
    if callable(system_notify):
        return lambda title, body: system_notify({"title": title, "content": body})
    try:
        notify = importlib.import_module("notify")
    except ImportError:
        notify = None
    if callable(getattr(notify, "send", None)):
        return notify.send
    for directory in (os.getenv("QINGLONG_NOTIFY_DIR"), "/ql/data/scripts", "/ql/scripts"):
        if not directory:
            continue
        path = Path(directory) / "notify.py"
        if path.is_file():
            spec = importlib.util.spec_from_file_location("qinglong_zxjy_notify", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            if callable(getattr(module, "send", None)):
                return module.send
    return None


async def await_notification(result):
    return await result


def send_summary(body, dry_run, status):
    if dry_run:
        return "预演不发送"
    # 发布时青龙会先根据上架状态与 QINGLONG_NOTIFY_SCRIPTS 解析此开关。
    if os.getenv("QINGLONG_NOTIFY", "").strip().lower() not in ON:
        return "未启用"
    if status not in {"success", "partial_failure", "failure", "configuration_error"}:
        return "无须发送"
    try:
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            sender = notification_sender()
            if sender is None:
                return "未找到通知组件"
            result = sender(TITLE, body)
            if inspect.isawaitable(result):
                result = asyncio.run(await_notification(result))
    except (Exception, SystemExit):
        return "通知失败"
    if result is True:
        return "已发送"
    if isinstance(result, dict):
        if result.get("success") is False:
            return "通知失败"
        if result.get("code") in (200, "200") or result.get("success") is True:
            return "已发送"
        return "通知组件未确认成功"
    return "通知失败" if result is False else "已调用通知组件"


def main():
    started = time.monotonic()
    dry_value = os.getenv("ZXJY_DRY_RUN", "").strip().lower()
    dry_run = dry_value not in OFF
    checkin_enabled = os.getenv("ZXJY_CHECKIN_ENABLED", "").strip().lower() in ON
    lines = [line for line in os.getenv(ACCOUNT_ENV, "").split("\n") if line.strip()]
    mode = "dry-run" if dry_run else "live"
    print(TITLE)
    print(f"开始时间 {datetime.now().isoformat(sep=' ', timespec='seconds')}")
    print(f"运行模式 {'断网预演' if dry_run else '正式运行'}｜账号数量 {len(lines)}")
    print("─" * 49)

    task_details = {stage: dict.fromkeys(COUNTS, 0) for stage in STAGES}
    issues = []
    accounts = []
    if dry_value not in ON | OFF:
        issues.append("ZXJY_DRY_RUN 开关格式无效，已禁止正式运行")
    if not lines:
        issues.append(f"缺少 {ACCOUNT_ENV} 账号配置")
    for issue in issues:
        print(f"{clock()}  ❌ {issue}")
    for index, line in enumerate(lines, start=1):
        accounts.append(run_account(index, line, dry_run, checkin_enabled, task_details, not issues))

    counts = {state: sum(account["status"] == state for account in accounts)
              for state in ("success", "failed", "skipped", "validated")}
    if issues or (counts["failed"] and task_details["参数校验"]["success"] == 0):
        status, label, exit_code = "configuration_error", "配置错误", 2
    elif counts["failed"]:
        status, label, exit_code = ("partial_failure", "部分账号失败", 1) if (
            counts["success"] or counts["validated"]
        ) else ("failure", "运行失败", 1)
    elif dry_run and counts["validated"]:
        status, label, exit_code = "dry_run", "断网预演通过", 0
    elif counts["success"]:
        status, label, exit_code = "success", "签到成功", 0
    else:
        status, label, exit_code = "skipped", "无账号执行签到", 3

    total_line = (f"账号 {len(lines)}｜成功 {counts['success']}｜预演通过 {counts['validated']}｜"
                  f"跳过 {counts['skipped']}｜失败 {counts['failed']}")
    task_lines = [f"{name}｜{counts_text(detail)}" for name, detail in task_details.items()]
    account_lines = [f"账号 {item['account']} {item['reason']}" for item in accounts]
    summary_lines = [total_line, *task_lines, *issues, *account_lines, f"最终状态 {label}"]
    notification = send_summary("\n".join(summary_lines), dry_run, status)
    elapsed = round(time.monotonic() - started, 2)
    print("─" * 49)
    for line in summary_lines:
        print(line)
    print(f"总耗时 {elapsed:.2f} 秒｜通知状态 {notification}")
    print(f"完成时间 {datetime.now().isoformat(sep=' ', timespec='seconds')}")
    summary = {
        "status": status, "mode": mode, "accounts_total": len(lines),
        **{f"accounts_{key}": value for key, value in counts.items()},
        "task_details": task_details, "account_details": accounts,
        "configuration_errors": issues, "elapsed_seconds": elapsed,
        "notification": notification,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
