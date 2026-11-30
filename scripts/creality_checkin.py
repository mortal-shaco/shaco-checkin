#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 创想云签到
# cron: 33 11 * * *
# qinglong-notification-tasks: 查询签到状态,签到
# SPDX-License-Identifier: MIT
# 上游：miaomiao-r1/creality-cloud-automation，creality_checkin.py
# https://github.com/miaomiao-r1/creality-cloud-automation/blob/d4b4349eb03aa137429a00815c0749d6dff74235/creality_checkin.py
"""创想云每日签到。使用 --check 或 CREALITY_CHECK_ONLY=1 仅查询。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
import fnmatch
import http.client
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
import urllib.request
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path


TITLE = "创想云签到"
CATALOG_ID = "be14b63644299b26"
HOST = "https://www.crealitycloud.cn"
CHECK = "/api/cxy/v2/task/getLastCheckin"
SIGN = "/api/cxy/v2/task/checkinV2"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36")
CHINA_TZ = timezone(timedelta(hours=8), "北京时间")
MAX_RESPONSE_BYTES = 1024 * 1024
TASK_NAMES = ("查询签到状态", "签到")
STATUS_LABELS = {
    "success": "✅ 成功",
    "already_complete": "☑️ 已完成",
    "skipped": "⏭️ 跳过",
    "failed": "❌ 失败",
}
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
PLACEHOLDER = re.compile(r"YOUR_[A-Z0-9_]+_HERE", re.IGNORECASE)
IDENTITY_FIELDS = (
    ("昵称", ("nickname", "nickName")),
    ("用户名", ("username", "userName")),
    ("显示名称", ("displayName", "display_name")),
    ("公开 UID", ("publicUid", "publicUID", "public_uid")),
)


@dataclass(frozen=True, repr=False)
class Account:
    uid: str
    token: str
    device_id: str


@dataclass(frozen=True)
class Step:
    status: str
    detail: str


class ApiError(Exception):
    def __init__(self, message, exit_code=3):
        super().__init__(message)
        self.exit_code = exit_code


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def log(message):
    print(f"[{datetime.now(CHINA_TZ):%H:%M:%S}] {message}", flush=True)


def env_lines(name):
    return [line.strip() for line in os.getenv(name, "").split("\n") if line.strip()]


def env_flag(name):
    value = os.getenv(name, "").strip().lower()
    if not value or value in DISABLED:
        return False
    if value in ENABLED:
        return True
    raise ValueError(f"{name} 必须填写 1 或 0")


def env_int(name, default, minimum):
    raw = os.getenv(name, "").strip()
    try:
        return max(minimum, int(raw) if raw else default)
    except ValueError:
        raise ValueError(f"{name} 必须填写整数") from None


def valid_header_value(value, dry_run):
    return (
        bool(value) and value.isascii() and value.isprintable()
        and not any(char in value for char in (' ', '"', ',', ';', '\\'))
        and (dry_run or not PLACEHOLDER.fullmatch(value))
    )


def parse_account(line, device_id, dry_run):
    uid, separator, token = line.partition("|")
    uid, token = uid.strip(), token.strip()
    if not separator or not all(valid_header_value(value, dry_run) for value in (uid, token)):
        raise ValueError("账号格式无效，请填写 model_user_id|model_token 并检查凭据")
    if device_id and not valid_header_value(device_id, dry_run):
        raise ValueError("所配对的 CREALITY_DEVICE_IDS 值无效")
    return Account(uid, token, device_id or str(uuid.uuid4()))


def build_headers(account):
    return {
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Content-Type": "application/json",
        "Origin": HOST,
        "Referer": HOST + "/",
        "User-Agent": UA,
        "Cookie": f"model_token={account.token}; model_user_id={account.uid}",
        "__CXY_APP_ID_": "cxy-gen2",
        "__CXY_APP_VER_": "7.3.28",
        "__CXY_BRAND_": "creality",
        "__CXY_PLATFORM_": "2",
        "__CXY_OS_VER_": "not set",
        "__CXY_OS_LANG_": "0",
        "__CXY_APP_CH_": "nuxt_proxy_pc",
        "__CXY_DUID_": account.device_id,
        "__CXY_TIMEZONE_": "28800",
        "__CXY_REQUESTID_": str(uuid.uuid4()),
        "__CXY_TOKEN_": account.token,
        "__CXY_UID_": account.uid,
    }


def call_api(opener, account, path):
    request = urllib.request.Request(
        HOST + path, data=b"{}", headers=build_headers(account), method="POST",
    )
    try:
        with opener.open(request, timeout=20) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as error:
        error.close()
        raise ApiError(f"HTTP {error.code}") from None
    except (OSError, http.client.HTTPException):
        raise ApiError("网络请求失败或超时") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ApiError("应答超过大小上限")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        raise ApiError("服务应答无法解析") from None
    code = payload.get("code") if isinstance(payload, dict) else None
    if type(code) is not int:
        raise ApiError("服务应答缺少有效业务码")
    if code == 4:
        raise ApiError("登录凭据已失效（业务码 4），请重新登录后更新账号变量", exit_code=2)
    if code != 0:
        raise ApiError("服务器拒绝该操作，业务未成功")
    return payload


def checkin_state(payload):
    result = payload.get("result")
    if isinstance(result, dict):
        flag = result.get("hasDid")
        if flag is True:
            return True
        last = result.get("lastCheckin")
        day = last.get("checkinDay") if isinstance(last, dict) else None
        today = datetime.now(CHINA_TZ).replace(hour=0, minute=0, second=0, microsecond=0)
        if type(day) in (int, float) and 0 <= day < (today + timedelta(days=1)).timestamp():
            return day >= today.timestamp()
        if flag is False and day is None:
            return False
    raise ApiError("服务应答无法确认今日签到状态")


def log_identity(payload, secret_values):
    result = payload.get("result")
    scopes = [payload]
    if isinstance(result, dict):
        scopes.insert(0, result)
        scopes.extend(
            result[key] for key in ("user", "userInfo", "account")
            if isinstance(result.get(key), dict)
        )
    for label, keys in IDENTITY_FIELDS:
        for scope in scopes:
            for key in keys:
                value = scope.get(key)
                if label == "公开 UID" and type(value) is int:
                    value = str(value)
                if (
                    isinstance(value, str) and 0 < len(value) <= 128
                    and value.isprintable() and value.strip()
                    and not re.search(r"(?<![0-9])1[3-9][0-9][ -]?[0-9]{4}[ -]?[0-9]{4}(?![0-9])"
                                      r"|\+[1-9](?:[ -]?[0-9]){8,14}", value)
                    and not any(secret == value or (len(secret) >= 6 and secret in value)
                                for secret in secret_values)
                ):
                    log(f"{label}：{value}")
                    return


def start_stage(number, attempt=None):
    suffix = f"（第 {attempt} 次尝试）" if attempt is not None else ""
    log(f"[{number}/{len(TASK_NAMES)}] {TASK_NAMES[number - 1]}{suffix}")
    return time.monotonic()


def finish_stage(result, started):
    log(f"{STATUS_LABELS[result.status]} · {result.detail} · 耗时 {time.monotonic() - started:.2f} 秒")
    return result


def skip_stage(number, detail):
    started = start_stage(number)
    return finish_stage(Step("skipped", detail), started)


def reject_account(detail):
    started = start_stage(1)
    query = finish_stage(Step("failed", detail), started)
    return (query, skip_stage(2, "账号配置无效")), 1


def preview_account(check_only):
    query = skip_stage(1, "离线预演：已核验账号格式")
    action = "仅查询模式" if check_only else "正式运行仅在确认今日未签到后执行"
    return (query, skip_stage(2, f"离线预演：{action}")), 0


def run_account(opener, account, secret_values, check_only, attempts, delay):
    last_sign_failure = None
    for attempt in range(1, attempts + 1):
        started = start_stage(1, attempt)
        try:
            payload = call_api(opener, account, CHECK)
            signed = checkin_state(payload)
            log_identity(payload, secret_values)
        except ApiError as error:
            query = finish_stage(Step("failed", str(error)), started)
            if error.exit_code == 2 or attempt == attempts:
                sign = last_sign_failure or skip_stage(2, "查询未成功")
                return (query, sign), error.exit_code
        else:
            query = finish_stage(Step("success", "今日已签到" if signed else "今日未签到"), started)
            if check_only:
                return (query, skip_stage(2, "仅查询模式")), 0
            began_sign = start_stage(2, attempt)
            if signed:
                detail = "复查确认今日已签到" if last_sign_failure else "今日已签到"
                return (query, finish_stage(Step("already_complete", detail), began_sign)), 0
            if last_sign_failure:
                log("⚠️ 上次签到结果未确认，本轮只复查状态")
                sign = finish_stage(last_sign_failure, began_sign)
                if attempt == attempts:
                    return (query, sign), 3
            else:
                try:
                    payload = call_api(opener, account, SIGN)
                    log_identity(payload, secret_values)
                except ApiError as error:
                    last_sign_failure = finish_stage(Step("failed", str(error)), began_sign)
                    if error.exit_code == 2 or attempt == attempts:
                        return (query, last_sign_failure), error.exit_code
                else:
                    return (query, finish_stage(Step("success", "签到成功"), began_sign)), 0
        log(f"⚠️ {delay} 秒后复查签到状态（{attempt}/{attempts}）")
        time.sleep(delay)


def notification_enabled():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch not in ENABLED | {"auto", ""}:
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in ENABLED  # 打包后的入口可以直接传入名单判定结果。
    script = Path(__file__).absolute()
    aliases = {script.name, CATALOG_ID}
    for parent in script.parents:
        if parent.name == "scripts":
            path = script.relative_to(parent).as_posix()
            aliases.update((path, f"scripts/{path}"))
    for selector in re.split(r"[,;\s]+", selection):
        if selector and any(fnmatch.fnmatchcase(alias, selector) for alias in aliases):
            return True
    return False


def notification_sender():
    api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    if api is None:
        try:
            api = importlib.import_module("QLAPI")
        except (Exception, SystemExit):
            api = None
    sender = getattr(api, "systemNotify", None)
    if callable(sender):
        return sender
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
        if callable(sender):
            return sender
    except (Exception, SystemExit):
        pass
    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    custom_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if custom_dir:
        directories.insert(0, Path(custom_dir))
    for directory in directories:
        try:
            path = directory / "notify.py"
            if path.is_file():
                spec = importlib.util.spec_from_file_location("_qinglong_creality_notify", path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                sender = getattr(module, "send", None)
                if callable(sender):
                    return sender
        except (Exception, SystemExit):
            continue
    return None


def notify(body, dry_run):
    if dry_run:
        return "跳过（离线预演）"
    try:
        if not notification_enabled():
            return "未启用或脚本未入选"
        sender = notification_sender()
        if sender is None:
            return "⚠️ 未找到通知接口"
        result = sender(TITLE, body)
        if inspect.iscoroutine(result):
            result = asyncio.run(result)
        if result is False:
            return "⚠️ 通知调用失败"
    except (Exception, SystemExit):
        return "⚠️ 通知调用失败"
    return "已调用"


def count_text(counts):
    return "、".join(f"{label.split(' ', 1)[1]} {counts[status]}" for status, label in STATUS_LABELS.items())


def main():
    started = time.monotonic()
    print(f"========== {TITLE} ==========", flush=True)
    log(f"开始时间：{datetime.now(CHINA_TZ):%Y-%m-%d %H:%M:%S}（北京时间）")
    account_lines = env_lines("CREALITY_ACCOUNTS")
    device_ids = env_lines("CREALITY_DEVICE_IDS")
    dry_run, check_only = False, "--check" in sys.argv[1:]
    config_error = None
    try:
        dry_run = env_flag("CREALITY_DRY_RUN")
        check_only = env_flag("CREALITY_CHECK_ONLY") or check_only
        if set(sys.argv[1:]) - {"--check"}:
            raise ValueError("不支持的命令行参数，仅支持 --check")
        if not account_lines:
            raise ValueError("缺少 CREALITY_ACCOUNTS，请每行填写一个账号")
        if device_ids and len(device_ids) != len(account_lines):
            raise ValueError("CREALITY_DEVICE_IDS 的非空行数须与账号数相同")
        jitter = env_int("CREALITY_RANDOM_DELAY_MINUTES", 15, 0)
        attempts = env_int("CREALITY_RETRY_ATTEMPTS", 6, 1)
        delay = env_int("CREALITY_RETRY_DELAY", 60, 10)
    except ValueError as error:
        config_error = str(error)

    mode = "离线预演" if dry_run else "正式运行"
    log(f"运行模式：{mode} · {'仅查询' if check_only else '查询并签到'}")
    log(f"账号数量：{len(account_lines)}")
    if config_error:
        log(f"❌ 配置错误 · {config_error}")

    accounts = []
    for index, line in enumerate(account_lines):
        if config_error:
            accounts.append((None, config_error))
            continue
        try:
            account = parse_account(line, device_ids[index] if device_ids else "", dry_run)
        except ValueError as error:
            accounts.append((None, str(error)))
        else:
            accounts.append((account, None))

    opener = None
    if not dry_run and any(account is not None for account, _ in accounts):
        opener = urllib.request.build_opener(NoRedirect())
        if not check_only and jitter:
            seconds = random.randint(0, jitter * 60)
            log(f"计划延迟 {seconds} 秒")
            time.sleep(seconds)

    secret_values = {
        value for account, _ in accounts if account is not None
        for value in (account.uid, account.token, account.device_id)
    }
    task_details = {name: dict.fromkeys(STATUS_LABELS, 0) for name in TASK_NAMES}
    account_counts = {"success": 0, "skipped": 0, "failed": 0}
    exit_code = 1 if config_error else 0
    summaries = []
    for index, (account, issue) in enumerate(accounts, 1):
        account_start = time.monotonic()
        log(f"------ 账号 {index}/{len(accounts)} ------")
        if issue:
            steps, code = reject_account(issue)
        elif dry_run:
            steps, code = preview_account(check_only)
        else:
            steps, code = run_account(opener, account, secret_values, check_only, attempts, delay)
        exit_code = max(exit_code, code)
        account_counts["failed" if code else "skipped" if dry_run else "success"] += 1
        counts = dict.fromkeys(STATUS_LABELS, 0)
        for name, step in zip(TASK_NAMES, steps):
            task_details[name][step.status] += 1
            counts[step.status] += 1
        log(f"账号 {index} · 总任务 {len(steps)} · {count_text(counts)} · "
            f"耗时 {time.monotonic() - account_start:.2f} 秒")
        summaries.append(f"账号 {index} · " + "、".join(
            f"{name}：{step.detail}" for name, step in zip(TASK_NAMES, steps)
        ))

    body = [
        f"账号总数 {len(accounts)}，成功 {account_counts['success']}，"
        f"跳过 {account_counts['skipped']}，失败 {account_counts['failed']}",
        *(f"{name} · {count_text(counts)}" for name, counts in task_details.items()),
    ]
    if config_error:
        body.append(f"配置错误 · {config_error}")
    body.extend(summaries)
    log("---------- 任务统计 ----------")
    for line in body:
        log(line)
    log(f"总耗时：{time.monotonic() - started:.2f} 秒")
    message = "\n".join(body)
    log(f"通知状态：{notify(message, dry_run)}")
    log(f"完成时间：{datetime.now(CHINA_TZ):%Y-%m-%d %H:%M:%S}（北京时间）")
    if exit_code == 1 and not account_counts["success"]:
        status, label = "configuration-error", "账号或运行配置无效"
    elif exit_code:
        status = "partial-failure" if account_counts["success"] else "failure"
        label = "部分账号失败" if status == "partial-failure" else "业务失败"
    elif dry_run:
        status, label = "dry-run", "离线预演通过"
    else:
        status, label = "success", "全部账号业务成功"
    log(f"最终状态：{label}")
    summary = {
        "status": status,
        "dry_run": dry_run,
        "exit_code": exit_code,
        "accounts_total": len(accounts),
        **{f"accounts_{name}": count for name, count in account_counts.items()},
        "task_details": task_details,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
