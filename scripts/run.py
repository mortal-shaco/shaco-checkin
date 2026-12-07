#!/usr/bin/env python3
# name: 长佩文学签到
# cron: 3 0 * * *
# qinglong-notification-tasks: 签到状态查询,每日签到
# SPDX-License-Identifier: MIT
# 改编自 erximou-cmyk/changpei-auto-sign 的 run.py
#
# MIT License
#
# Copyright (c) 2026 erximou-cmyk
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

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import asyncio
import builtins
import http.client
import importlib
import importlib.util
import inspect
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from fnmatch import fnmatchcase
from pathlib import Path
from typing import NamedTuple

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


TITLE = "长佩文学签到"
CATALOG_ID = "e2859042f88db442"
TASKS = ("签到状态查询", "每日签到")
BASE_URL = "https://www.gongzicp.com"
QUERY_PATH = "/webapi/user/getSignDate"
SIGN_PATH = "/webapi/user/signHandle"
BEIJING_TZ = timezone(timedelta(hours=8))
TIMEOUT = 20
MAX_RESPONSE_BYTES = 128 * 1024
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off", ""}
LEGACY_ENV = ("CP_AUTHORIZATION", "CP_TOKEN", "CP_COOKIE")
STATUS = {
    "success": ("✅", "成功"),
    "already_complete": ("☑️", "已完成"),
    "skipped": ("⏭️", "跳过"),
    "failed": ("❌", "失败"),
}
IDENTITY_FIELDS = ("nickname", "nickName", "username", "userName", "displayName", "publicUid", "publicUID")


class TaskError(Exception):
    """固定、可公开的错误说明。"""


class Account(NamedTuple):
    authorization: str
    token: str
    cookie: str


class Outcome(NamedTuple):
    state: str
    detail: str


def valid_credential(value):
    return (isinstance(value, str) and bool(value) and not value[0].isspace()
            and all(0x20 <= ord(char) <= 0xFF and ord(char) != 0x7F for char in value))


def unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("JSON 包含重复字段")
        fields[key] = value
    return fields


def load_accounts():
    accounts = []
    for line in os.getenv("CP_ACCOUNTS", "").split("\n"):
        if not line.strip():
            continue
        try:
            fields = json.loads(line, object_pairs_hook=unique_fields)
            if not isinstance(fields, dict) or set(fields) != set(Account._fields):
                raise ValueError
            account = Account(*(fields[key] for key in Account._fields))
            if not all(valid_credential(value) for value in account):
                raise ValueError
            accounts.append(account)
        except (ValueError, RecursionError):
            accounts.append("CP_ACCOUNTS 该行需要三个有效的凭据字段")
    legacy = Account(*(os.getenv(key, "") for key in LEGACY_ENV))
    if any(legacy):
        if all(valid_credential(value) for value in legacy):
            accounts.append(legacy)
        else:
            accounts.append("旧变量须同时配置三个有效的单行请求头")
    seen = set()
    unique_accounts = []
    for account in accounts:
        if isinstance(account, Account):
            if account in seen:
                continue
            seen.add(account)
        unique_accounts.append(account)
    return unique_accounts


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_api(opener, account, method, path):
    headers = {
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json",
        "Authorization": account.authorization,
        "Token": account.token,
        "Cookie": account.cookie,
        "Client": "h5",
        "Origin": BASE_URL,
        "Referer": BASE_URL + "/user/sign",
        "User-Agent": "Mozilla/5.0",
    }
    request = urllib.request.Request(
        BASE_URL + path, data=b"{}" if method == "POST" else None, headers=headers, method=method,
    )
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            if response.status != 200:
                raise TaskError(f"接口 HTTP 状态码 {response.status}")
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as error:
        error.close()
        raise TaskError(f"接口 HTTP 状态码 {error.code}") from None
    except (OSError, http.client.HTTPException):
        raise TaskError("接口连接失败或超时") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise TaskError("接口响应超出大小限制")
    try:
        result = json.loads(raw, object_pairs_hook=unique_fields)
    except (ValueError, RecursionError):
        raise TaskError("接口未返回有效 JSON") from None
    code = result.get("code") if isinstance(result, dict) else None
    if type(code) is not int or code != 200:
        if type(code) is int and code == 9996:
            raise TaskError("登录会话需要刷新，请重新获取三个请求头")
        # 业务码由远端提供，避免将任意文本或数字原样写入日志。
        raise TaskError("接口未确认业务成功")
    return result.get("data")


def query_sign_data(opener, account):
    data = request_api(opener, account, "GET", QUERY_PATH)
    sign_data = data.get("signData") if isinstance(data, dict) else None
    days = sign_data.get("list") if isinstance(sign_data, dict) else None
    if not isinstance(days, list) or any(type(day) is not int or not 1 <= day <= 31 for day in days):
        raise TaskError("签到日期列表缺失或格式无效")
    return data, sign_data


def safe_identity(data, account):
    private_values = set(account)
    private_values.add(account.authorization.rsplit(maxsplit=1)[-1])
    private_values.update(
        value.strip().strip('"') for part in account.cookie.split(";")
        for _, separator, value in [part.partition("=")] if separator and value.strip()
    )
    for fields in (data, data.get("userInfo"), data.get("user"), data.get("signData")):
        if not isinstance(fields, dict):
            continue
        for field in IDENTITY_FIELDS:
            value = fields.get(field)
            if field.startswith("public") and type(value) is int:
                value = str(value)
            if (isinstance(value, str) and 0 < len(value) <= 128 and value.strip()
                    and not any(unicodedata.category(char).startswith("C") for char in value)
                    and not re.search(r"(?:\+?86[ -]?)?1[3-9](?:[ -]?\d){9}|\b\d{3}[- .]\d{3}[- .]\d{4}\b", value)
                    and not any(secret and (value == secret or len(secret) >= 4 and secret in value)
                                for secret in private_values)):
                return value
    return ""


def sign_statistics(sign_data):
    parts = []
    for field, label in (("continuous", "连续签到"), ("total", "累计签到"), ("thisMonth", "本月签到")):
        value = sign_data.get(field)
        parts.append(f"{label} {value} 天" if type(value) is int and 0 <= value <= 100_000 else f"{label}数据未提供")
    days = "、".join(str(day) for day in sign_data["list"]) or "无"
    return "，".join([*parts, f"本月签到日期 {days}"])


def current_beijing_date():
    return datetime.now(BEIJING_TZ).date()


def stage(number, state, detail, started):
    clock = datetime.now().strftime("%H:%M:%S")
    seconds = time.monotonic() - started
    print(f"[{clock}] [{number:02d}] {STATUS[state][0]} {detail} · 耗时 {seconds:.2f} 秒")


def stop_before_sign(state, detail, started):
    stage(1, state, detail, started)
    sign_detail = "断网预演" if state == "skipped" else "签到状态未知"
    stage(2, "skipped", f"每日签到跳过，{sign_detail}", time.monotonic())
    return Outcome(state, detail), Outcome("skipped", sign_detail)


def run_account(account, dry_run, sign_enabled):
    started = time.monotonic()
    if isinstance(account, str):
        return stop_before_sign("failed", account, started)
    if dry_run:
        return stop_before_sign("skipped", "断网预演，凭据格式校验通过", started)

    # 账号请求独立，不复用其他账号的会话，不使用环境代理。
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        date = current_beijing_date()
        data, sign_data = query_sign_data(opener, account)
        if current_beijing_date() != date:
            raise TaskError("查询期间北京时间日期变更")
    except TaskError as error:
        return stop_before_sign("failed", f"签到状态查询失败，{error}", started)
    identity = safe_identity(data, account)
    if identity:
        print(f"账号身份：{identity}")
    signed = date.day in sign_data["list"]
    today = "今日已签到" if signed else "今日尚未签到"
    detail = f"签到状态查询成功，{today}，{sign_statistics(sign_data)}"
    stage(1, "success", detail, started)
    query = Outcome("success", detail)

    started = time.monotonic()
    if signed:
        detail = "今日已经签到，无需重复签到"
        stage(2, "already_complete", detail, started)
        return query, Outcome("already_complete", detail)
    if not sign_enabled:
        detail = "当前为只读模式"
        stage(2, "skipped", f"每日签到跳过，{detail}", started)
        return query, Outcome("skipped", detail)

    write_accepted = False
    try:
        if current_beijing_date() != date:
            raise TaskError("北京时间已跨日，已停止写入")
        request_api(opener, account, "POST", SIGN_PATH)
        write_accepted = True
        stage(2, "success", "签到请求已受理，开始复查", started)
        started = time.monotonic()
        verified_data, verified_sign = query_sign_data(opener, account)
        if current_beijing_date() != date or date.day not in verified_sign["list"]:
            raise TaskError("签到记录复查未确认今日签到")
    except TaskError as error:
        detail = f"每日签到失败，{error}"
        stage(3 if write_accepted else 2, "failed", detail, started)
        return query, Outcome("failed", detail)
    if not identity:
        identity = safe_identity(verified_data, account)
        if identity:
            print(f"账号身份：{identity}")
    detail = f"今日签到成功，复查已确认，{sign_statistics(verified_sign)}"
    stage(3, "success", detail, started)
    return query, Outcome("success", detail)


def notification_enabled():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in ENABLED:
        return True
    if switch not in {"", "auto"}:
        return False
    # 打包时由发布器注入上架任务的默认开关。未打包时仅允许显式命中的任务。
    path = Path(__file__).absolute()
    identities = {CATALOG_ID, path.name, f"scripts/{path.name}"}
    for directory in path.parents:
        if directory.name == "scripts":
            identities.add(path.relative_to(directory.parent).as_posix())
            break
    filters = re.split(r"[,;\s]+", os.getenv("QINGLONG_NOTIFY_SCRIPTS", "").lower())
    return any(fnmatchcase(value.lower(), selector[2:] if selector.startswith("./") else selector)
               for selector in filters if selector for value in identities)


def api_sender(api):
    for owner in (api, getattr(api, "QLAPI", None)):
        sender = getattr(owner, "systemNotify", None)
        if callable(sender):
            return sender
    return None


def find_notifier():
    sender = api_sender(globals().get("QLAPI", getattr(builtins, "QLAPI", None)))
    if sender:
        return sender
    for module_name in ("QLAPI", "notify"):
        try:
            module = importlib.import_module(module_name)
            sender = api_sender(module) if module_name == "QLAPI" else getattr(module, "send", None)
        except (Exception, SystemExit):
            continue
        if callable(sender):
            return sender

    folders = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    custom_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if custom_dir:
        folders.insert(0, Path(custom_dir).expanduser())
    for directory in folders:
        path = directory / "notify.py"
        if not path.is_file():
            continue
        sys.path.insert(0, str(directory))
        try:
            spec = importlib.util.spec_from_file_location("_changpei_panel_notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
        except (Exception, SystemExit):
            continue
        finally:
            sys.path.pop(0)
        if callable(sender):
            return sender
    return None


async def wait_notification(result):
    return await asyncio.wait_for(result, timeout=20)


def notify_summary(body, dry_run):
    if dry_run:
        return "断网预演，未发送"
    if not notification_enabled():
        return "未启用"
    try:
        # 通知模块可能自行记录配送请求，避免将其输出混入任务日志。
        with open(os.devnull, "w", encoding="utf-8") as quiet:
            with redirect_stdout(quiet), redirect_stderr(quiet):
                sender = find_notifier()
                if sender is None:
                    return "入口不可用"
                result = sender(TITLE, body)
                if inspect.isawaitable(result):
                    result = asyncio.run(wait_notification(result))
                if result is False or isinstance(result, dict) and result.get("success") is False:
                    return "发送失败"
    except (Exception, SystemExit):
        return "发送失败"
    return "已调用青龙通知入口"


def count_states(states):
    counts = dict.fromkeys(STATUS, 0)
    for state in states:
        counts[state] += 1
    return counts


def account_state(outcomes):
    states = {outcome.state for outcome in outcomes}
    for state in ("failed", "already_complete", "success", "skipped"):
        if state in states:
            return state


def statistics(counts):
    return " · ".join(f"{icon} {label}：{counts[state]}" for state, (icon, label) in STATUS.items())


def report(started, mode, dry_run, rows, config_error):
    task_details = {task: count_states(outcomes[index].state for outcomes in rows)
                    for index, task in enumerate(TASKS)}
    task_counts = {state: sum(counts[state] for counts in task_details.values()) for state in STATUS}
    account_counts = count_states(account_state(outcomes) for outcomes in rows)
    failed = bool(config_error or account_counts["failed"])
    if config_error:
        final_status = "配置错误"
    elif failed:
        final_status = "部分失败" if account_counts["failed"] < len(rows) else "失败"
    elif dry_run:
        final_status = "断网预演"
    else:
        final_status = "成功"

    account_line = f"账号统计 · 总数：{len(rows)}"
    task_line = f"任务统计 · 总数：{sum(task_counts.values())}"
    body = [f"{account_line} · {statistics(account_counts)}"]
    for index, (task, counts) in enumerate(task_details.items()):
        body.append(f"{task} · {statistics(counts)}")
        body.extend(f"账号 {number} {outcomes[index].detail}" for number, outcomes in enumerate(rows, 1))
    if config_error:
        body.append(config_error)
    body.append(f"最终状态：{final_status}")
    try:
        footer, _ = random_text(dry_run=dry_run)
    except http.client.HTTPException:
        footer, _ = random_text(dry_run=True)
    body.append(footer)
    notification = notify_summary("\n".join(body), dry_run)

    print("📊 === 汇总统计 ===")
    for title, counts in ((task_line, task_counts), (account_line, account_counts)):
        print(title)
        for state, (icon, label) in STATUS.items():
            print(f"  {icon} {label}：{counts[state]}")
    print(f"总耗时：{time.monotonic() - started:.2f} 秒")
    print(f"完成时间：{datetime.now():%Y-%m-%d %H:%M:%S}")
    print(f"最终状态：{final_status}")
    print(f"通知状态：{notification}")
    summary = {
        "mode": mode, "status": final_status, "account_total": len(rows), **account_counts,
        "task_details": task_details,
        "account_results": [
            {"index": number, "status": account_state(outcomes),
             "tasks": {task: outcome._asdict() for task, outcome in zip(TASKS, outcomes)}}
            for number, outcomes in enumerate(rows, 1)
        ],
    }
    if config_error:
        summary["configuration_error"] = config_error
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(footer)
    return int(failed)


def main():
    started = time.monotonic()
    print(f"==== {TITLE} 开始 ====")
    print(f"开始时间：{datetime.now():%Y-%m-%d %H:%M:%S}")
    dry_value = os.getenv("CP_DRY_RUN", "").strip().lower()
    invalid_dry_run = dry_value not in ENABLED | DISABLED
    # 无效的预演值保持断网，避免误执行真实请求。
    dry_run = invalid_dry_run or dry_value in ENABLED
    sign_value = os.getenv("CP_ENABLE_SIGN", "").strip().lower()
    arguments = sys.argv[1:]
    sign_enabled = sign_value in ENABLED and "--check-only" not in arguments
    mode = "dry-run" if dry_run else ("sign" if sign_enabled else "check-only")
    mode_label = {"dry-run": "断网预演", "sign": "签到并复查", "check-only": "只读查询"}[mode]
    print(f"运行模式：{mode_label}")

    accounts = load_accounts()
    print(f"账号数量：{len(accounts)}")
    config_error = ""
    if invalid_dry_run:
        config_error = "CP_DRY_RUN 开关值无效"
    elif sign_value not in ENABLED | DISABLED:
        config_error = "CP_ENABLE_SIGN 开关值无效"
    elif any(argument != "--check-only" for argument in arguments):
        config_error = "仅支持 --check-only 命令行参数"
    elif not accounts:
        config_error = "请配置 CP_ACCOUNTS 或一组完整的旧凭据变量"
    if config_error:
        stage(0, "failed", config_error, started)

    rows = []
    for number, account in enumerate(accounts, 1):
        account_started = time.monotonic()
        print(f"==== 账号 {number}/{len(accounts)} 开始 ====")
        outcomes = (stop_before_sign("failed", config_error, account_started) if config_error
                    else run_account(account, dry_run, sign_enabled))
        rows.append(outcomes)
        counts = count_states(outcome.state for outcome in outcomes)
        print(f"账号 {number} 统计 · 总任务：{len(TASKS)} · {statistics(counts)}"
              f" · 耗时 {time.monotonic() - account_started:.2f} 秒")
        print(f"==== 账号 {number}/{len(accounts)} 完成 ====")
        if number % 10 == 0 or number == len(accounts):
            print(f"[{datetime.now():%H:%M:%S}] 账号进度：{number}/{len(accounts)}"
                  f"（{number / len(accounts):.0%}）")
    return report(started, mode, dry_run, rows, config_error)


if __name__ == "__main__":
    raise SystemExit(main())
