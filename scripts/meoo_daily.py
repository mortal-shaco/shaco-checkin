#!/usr/bin/env python3
# name: Meoo（秒悟）每日登录积分
# cron: 9 11 * * *
# SPDX-License-Identifier: MIT
# Copyright (c) the Meoo-Daily contributors (L0NE-6/Meoo-Daily).
# 上游 https://github.com/L0NE-6/Meoo-Daily/tree/f429b90f1cdea95438e3cc372c872ebc01e854d5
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
"""领取 Meoo 每日登录积分，或在离线模式检查账号配置。

在 meoo.com 登录后，用浏览器开发者工具的「网络」面板查看发往 meoo.com
的请求，复制请求头 Cookie 的完整值。在青龙设置 MEOO_COOKIES，每个非空行
填写「备注|Cookie」。旧变量 MEOO_COOKIE 可保存单账号的完整 Cookie。
MEOO_DRY_RUN=1、--status 和位置参数 status 均为离线预演。
默认执行的积分初始化 GET 会尝试领取积分。
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import fnmatch
import json
import math
import os
import re
import subprocess
import sys
from datetime import datetime
from http.client import HTTPException
from pathlib import Path
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


TITLE = "Meoo（秒悟）每日登录积分"
CATALOG_ID = "1c4d5a1a1eabafaa"
API_URL = "https://meoo.com/api/mc/entitlement/init"
HEADERS = {
    "Accept": "application/json",
    "Referer": "https://meoo.com/",
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/147.0.0.0 Safari/537.36"
    ),
}
TIMEOUT = 20
MAX_RESPONSE = 256 * 1024
ALREADY_GRANTED = "ALREADY_GRANTED_TODAY"
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
IDENTITY_FIELDS = ("nickname", "nickName", "username", "userName",
                   "displayName", "display_name", "publicUid", "public_uid", "uid")
PHONE_PATTERN = r"\+?\d[\d ()-]{8,}\d"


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


class ConfigError(ValueError):
    def __init__(self, message, account_count=0):
        super().__init__(message)
        self.account_count = account_count


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigError("命令行参数无效，可使用 --help 查看帮助")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http_json(url, headers, body=None):
    if body is not None:
        body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = {**headers, "Content-Type": "application/json"}
    request = Request(url, data=body, headers=headers)
    opener = build_opener(ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            status = response.status
            raw = response.read(MAX_RESPONSE + 1)
    except HTTPError as exc:
        with exc:
            return exc.code, None
    if len(raw) > MAX_RESPONSE:
        return status, None
    try:
        return status, json.loads(raw)
    except (ValueError, RecursionError):
        return status, None


def load_accounts(env):
    multi = env.get("MEOO_COOKIES", "").strip()
    lines = [line.strip() for line in multi.split("\n") if line.strip()]
    if multi:
        accounts = []
        for index, line in enumerate(lines, 1):
            note, delimiter, cookie = (part.strip() for part in line.partition("|"))
            if not delimiter or not note or not cookie:
                raise ConfigError(
                    f"MEOO_COOKIES 第 {index} 个非空行须填写「备注|Cookie」",
                    len(lines),
                )
            accounts.append((note, cookie))
    else:
        single = env.get("MEOO_COOKIE", "").strip()
        if not single:
            raise ConfigError("未配置 MEOO_COOKIES 或 MEOO_COOKIE")
        accounts = [("默认账号", single)]
    for index, (_, cookie) in enumerate(accounts, 1):
        if re.search(r"[\x00-\x1f\x7f]", cookie) or any(
            ord(char) > 255 for char in cookie
        ):
            raise ConfigError(f"账号 {index} 的 Cookie 含无效请求头字符", len(accounts))
    return accounts


def credential_values(env, accounts):
    cookies = [cookie for _, cookie in accounts]
    cookies.append(env.get("MEOO_COOKIE", "").strip())
    values = [*cookies, env.get("PUSHPLUS_TOKEN", "").strip(),
              env.get("QYWX_WEBHOOK", "").strip()]
    for cookie in cookies:
        for item in cookie.split(";"):
            value = item.partition("=")[2].strip()
            values.extend((value, value.strip('"')))
    values.append(parse_wecom_key(env.get("QYWX_WEBHOOK", "").strip()))
    return {value for value in values if value}


def visible(value, secrets):
    if not value or any(not char.isprintable() for char in value):
        return False
    return not any(
        secret == value or (len(secret) >= 6 and secret in value)
        for secret in secrets
    )


def account_identity(payload, data, secrets):
    for container in (data.get("user"), data.get("profile"), data, payload.get("user"), payload):
        if not isinstance(container, dict):
            continue
        for field in IDENTITY_FIELDS:
            value = container.get(field)
            if field in {"publicUid", "public_uid", "uid"} and type(value) is int:
                value = str(value) if 0 <= value < 10**32 else ""
            if isinstance(value, str) and visible(value, secrets):
                if field not in {"publicUid", "public_uid", "uid"} and re.fullmatch(
                    PHONE_PATTERN, value
                ):
                    continue
                return value
    return None


def optional_number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    if not math.isfinite(number):
        return None
    return int(number) if number.is_integer() else number


def result(note, mode, code, message, status=None, **details):
    record = {
        "account": note,
        "mode": mode,
        "result": code,
        "ok": code in {"GRANTED", "ALREADY_GRANTED", "DRY_RUN"},
        "message": message,
        "http_status": status,
        "granted": code == "GRANTED",
        "amount": None,
        "balance_after": None,
        "skip_reason": "",
    }
    record.update(details)
    return record


def check_response(note, mode, status, payload, secrets):
    if status in (401, 403):
        return result(note, mode, "AUTH_EXPIRED", f"Cookie 可能已失效（HTTP {status}）", status)
    if 300 <= status < 400:
        return result(note, mode, "REDIRECT", f"接口发生重定向（HTTP {status}）", status)
    if not 200 <= status < 300:
        return result(note, mode, "HTTP_ERROR", f"接口请求失败（HTTP {status}）", status)
    if payload is None:
        return result(note, mode, "INVALID_JSON", "接口响应不是有效的限长 JSON", status)
    if not isinstance(payload, dict):
        return result(note, mode, "INVALID_RESPONSE", "接口 JSON 顶层不是对象", status)
    if "success" in payload and payload["success"] is not True:
        return result(note, mode, "BUSINESS_ERROR", "接口返回业务失败", status)
    data = payload.get("data")
    if not isinstance(data, dict):
        return result(note, mode, "INVALID_RESPONSE", "接口响应缺少 data 对象", status)

    identity = account_identity(payload, data, secrets)
    balance = optional_number(data.get("dailyLoginBalanceAfter"))
    amount = optional_number(data.get("dailyLoginGrantAmount"))
    granted = data.get("dailyLoginGranted") is True
    skip = data.get("dailyLoginSkipReason")
    already = isinstance(skip, str) and skip.strip() == ALREADY_GRANTED
    balance_text = f"，余额 {balance}" if balance is not None else ""
    if granted:
        amount_text = f"，获得 {amount} 积分" if amount is not None else ""
        record = result(note, mode, "GRANTED", f"每日登录积分领取成功{amount_text}{balance_text}",
                        status, amount=amount, balance_after=balance)
    elif already:
        record = result(note, mode, "ALREADY_GRANTED", f"今日积分已领取{balance_text}",
                        status, balance_after=balance)
    else:
        record = result(note, mode, "NOT_GRANTED", "接口未确认领取或今日已领",
                        status, amount=amount, balance_after=balance)
    if already:
        record["skip_reason"] = ALREADY_GRANTED
    if identity is not None:
        record["identity"] = identity
    return record


def run_account(note, cookie, mode, dry_run, secrets):
    if dry_run:
        return result(note, mode, "DRY_RUN", "账号格式校验通过，已跳过领取请求")
    try:
        status, payload = http_json(API_URL, {**HEADERS, "Cookie": cookie})
    except (URLError, OSError, ValueError, HTTPException):
        return result(note, mode, "NETWORK_ERROR", "接口连接或读取失败")
    return check_response(note, mode, status, payload, secrets)


def parse_wecom_key(value):
    if not value:
        return ""
    try:
        if not value.startswith("https://"):
            return value if re.fullmatch(r"[A-Za-z0-9_-]+", value) else ""
        parts = urlsplit(value)
        if (parts.netloc != "qyapi.weixin.qq.com"
                or parts.path != "/cgi-bin/webhook/send" or parts.fragment):
            return ""
        query = parse_qs(parts.query, strict_parsing=True)
        if query.keys() == {"key"} and len(query["key"]) == 1:
            key = query["key"][0]
            return key if re.fullmatch(r"[A-Za-z0-9_-]+", key) else ""
    except ValueError:
        pass
    return ""


def notification_match(selectors):
    path = Path(__file__).resolve()
    names = {CATALOG_ID, path.name}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            names.add(path.relative_to(root).as_posix())
        except ValueError:
            pass
    return any(
        fnmatch.fnmatchcase(name, selector)
        for selector in re.split(r"[,;\s]+", selectors) if selector
        for name in names
    )


# 在独立进程中运行青龙通知，限制耗时且不转发通知模块的输出。
NOTIFY_RUNNER = """
import importlib.util
import sys
from pathlib import Path

title, body, configured_dir = sys.argv[1:]
try:
    from notify import send
except (ImportError, AttributeError):
    directories = [configured_dir, "/ql/data/scripts", "/ql/scripts"]
    for directory in filter(None, directories):
        path = Path(directory) / "notify.py"
        if path.is_file():
            sys.path.insert(0, str(path.parent))
            spec = importlib.util.spec_from_file_location("notify", path)
            module = importlib.util.module_from_spec(spec)
            sys.modules["notify"] = module
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            if callable(send):
                break
    else:
        sys.exit(3)
if not callable(send):
    sys.exit(3)
if send(title, body) is False:
    sys.exit(1)
"""


def qinglong_notify(body, env):
    child_env = {key: value for key, value in env.items()
                 if key not in {"MEOO_COOKIES", "MEOO_COOKIE"}}
    try:
        process = subprocess.run(
            [sys.executable, "-c", NOTIFY_RUNNER, TITLE, body,
             env.get("QINGLONG_NOTIFY_DIR", "")],
            cwd=Path(__file__).resolve().parent, env=child_env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=TIMEOUT, check=False,
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        return "失败"
    return {0: "成功", 3: "不可用"}.get(process.returncode, "失败")


def legacy_notify(channel, body, credential):
    headers = {"Accept": "application/json"}
    if channel == "pushplus":
        url = "https://www.pushplus.plus/send"
        request = {"token": credential, "title": TITLE, "content": body, "template": "txt"}
    else:
        key = parse_wecom_key(credential)
        if not key:
            return "配置无效"
        url = "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?" + urlencode({"key": key})
        request = {"msgtype": "text", "text": {"content": f"{TITLE}\n{body}"}}
    try:
        status, response = http_json(url, headers, request)
    except (URLError, OSError, ValueError, HTTPException):
        return "失败"
    if not 200 <= status < 300 or not isinstance(response, dict):
        return "失败"
    if channel == "pushplus":
        ok = str(response.get("code")) == "200"
    else:
        ok = type(response.get("errcode")) is int and response["errcode"] == 0
    return "成功" if ok else "失败"


def notifications(body, env, dry_run):
    switch = env.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in DISABLED:
        return "已关闭", []
    selectors = env.get("QINGLONG_NOTIFY_SCRIPTS")
    selected = notification_match(selectors) if selectors is not None else switch in ENABLED
    legacy = []
    if selectors is None or selected:
        for channel, key in (("pushplus", "PUSHPLUS_TOKEN"), ("qywx", "QYWX_WEBHOOK")):
            credential = env.get(key, "").strip()
            if credential:
                legacy.append((channel, credential))
    if dry_run:
        return "离线预演，未发送", []
    if not selected and not legacy:
        return "未选中通知渠道", []

    channels = []
    if selected:
        state = qinglong_notify(body, env)
        channels.append({"channel": "qinglong", "ok": state == "成功", "message": state})
    for channel, credential in legacy:
        state = legacy_notify(channel, body, credential)
        channels.append({"channel": channel, "ok": state == "成功", "message": state})
    state = "，".join(f"{item['channel']} {item['message']}" for item in channels)
    return state, channels


def now():
    return datetime.now().astimezone()


def timeline(message):
    print(f"[{now():%H:%M:%S}] {message}", flush=True)


def as_json(record):
    return json.dumps(record, ensure_ascii=False, sort_keys=True)


def emit(record):
    print(as_json(record), flush=True)


def main(argv=None, *, env=None):
    env = os.environ if env is None else env
    start = now()
    started = monotonic()
    dry_run = env.get("MEOO_DRY_RUN", "").strip().lower() in ENABLED
    mode = "checkin"
    accounts = []
    records = []
    total = 0
    error = None
    parser = Parser(description="领取 Meoo 每日登录积分。状态模式仅离线校验配置。")
    parser.add_argument("--status", action="store_true", help="离线校验配置")
    parser.add_argument("action", nargs="?", choices=("status",), help=argparse.SUPPRESS)
    try:
        args = parser.parse_args(argv)
        if args.status or args.action == "status":
            mode = "status"
            dry_run = True
        accounts = load_accounts(env)
        total = len(accounts)
    except ConfigError as exc:
        error = str(exc)
        total = exc.account_count

    print(f"======== {TITLE} ========", flush=True)
    print(f"开始时间 {start.isoformat(timespec='seconds')}", flush=True)
    print(f"运行模式 {'离线预演' if dry_run else '每日领取'}，账号总数 {total}", flush=True)
    timeline(f"阶段 1 参数检查（{monotonic() - started:.2f} 秒）")
    action = "校验账号配置" if dry_run else "每日积分领取"
    if error is not None:
        timeline(f"❌ {error}")
        emit({"mode": mode, "result": "CONFIG_ERROR", "ok": False, "message": error})
    else:
        timeline("✅ 参数检查通过")
        secrets = credential_values(env, accounts)
        for index, (note, cookie) in enumerate(accounts, 1):
            if not visible(note, secrets) or re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", note):
                note = f"账号 {index}"
            stage_start = monotonic()
            timeline(f"账号 {index}/{total}（{note}） 阶段 2 {action}开始")
            record = run_account(note, cookie, mode, dry_run, secrets)
            records.append(record)
            code = record["result"]
            counts = (int(code == "GRANTED"), int(code == "ALREADY_GRANTED"),
                      int(code == "DRY_RUN"), int(not record["ok"]))
            icon = {"GRANTED": "✅", "ALREADY_GRANTED": "☑️", "DRY_RUN": "⏭️"}.get(code, "❌")
            identity = f" · 官方身份 {record['identity']}" if "identity" in record else ""
            timeline(f"{icon} 账号 {index} 阶段 2 {record['message']}{identity}"
                     f"（{monotonic() - stage_start:.2f} 秒）")
            timeline(f"账号 {index} 统计 · 总任务 1，成功 {counts[0]}，已完成 {counts[1]}，"
                     f"跳过 {counts[2]}，失败 {counts[3]}，耗时 {monotonic() - stage_start:.2f} 秒")
            emit(record)

    granted = sum(item["result"] == "GRANTED" for item in records)
    already = sum(item["result"] == "ALREADY_GRANTED" for item in records)
    skipped = sum(item["result"] == "DRY_RUN" for item in records)
    task_failed = sum(not item["ok"] for item in records)
    successful = granted + already + skipped
    failed = total - successful
    exit_code = 2 if error is not None else int(failed > 0)
    if error is not None:
        state, label = "configuration-error", "配置错误"
    elif failed:
        state, label = ("partial-failure", "部分失败") if successful else ("failure", "失败")
    elif dry_run:
        state, label = "dry-run", "离线预演通过"
    else:
        state, label = "success", "成功"

    notification_body = (
        f"状态 {label}\n账号总数 {total}，成功 {successful}，失败 {failed}\n"
        f"领取 {granted}，已领 {already}，预演跳过 {skipped}"
    )
    notify_start = monotonic()
    timeline("阶段 3 处理任务通知")
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification_state, channels = notifications((notification_body + "\n" + _ql_run_footer), env, dry_run)
    timeline(f"通知状态 {notification_state}（{monotonic() - notify_start:.2f} 秒）")

    finish = now()
    elapsed = round(monotonic() - started, 2)
    print("----------------------------------------", flush=True)
    print(f"账号结果 · 总数 {total}，成功 {successful}，失败 {failed}", flush=True)
    print(f"子任务结果 · 总数 {len(records)}，成功 {granted}，已完成 {already}，"
          f"跳过 {skipped}，失败 {task_failed}", flush=True)
    print(f"完成时间 {finish.isoformat(timespec='seconds')}，耗时 {elapsed:.2f} 秒", flush=True)
    print(f"最终状态 {label}，通知 {notification_state}", flush=True)

    if error is None:
        legacy_summary = {"mode": mode, "result": "SUMMARY", "ok": exit_code == 0,
                          "total": total, "granted": granted, "already_granted": already,
                          "failed": failed}
        if dry_run:
            legacy_summary["dry_run"] = skipped
        if channels:
            legacy_summary["notifications"] = channels
        emit(legacy_summary)

    if exit_code == 0:
        print("MEOO_DRY_RUN_OK" if dry_run else "MEOO_CHECKIN_OK", flush=True)
    summary = {"status": state, "mode": mode, "dry_run": dry_run, "ok": exit_code == 0,
               "exit_code": exit_code, "total": total, "success": successful, "failed": failed,
               "tasks": {"total": len(records), "success": granted, "already_complete": already,
                         "skipped": skipped, "failed": task_failed},
               "elapsed_seconds": elapsed, "finished_at": finish.isoformat(timespec="seconds"),
               "notification": notification_state}
    print("TASK_SUMMARY=" + as_json(summary), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
