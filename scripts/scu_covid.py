# -*- coding: utf-8 -*-
# name: 四川大学健康每日报
# cron: 1 0 * * *
# qinglong-notification-tasks: 核验填报页面,提交健康日报
# SPDX-License-Identifier: MIT
# 来源：Cyrusyyh/scu-covid-auto-checkin，26019d3df0938cb0a9a3831e8d53592f17bf9892
# 参考：hx-w/scu-covid-auto-checkin 的同一健康日报入口（MIT）
# MIT License
#
# Copyright (c) 2021 CarOL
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
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from fnmatch import fnmatchcase
from hashlib import sha256
from http.cookiejar import Cookie, CookieJar
from http.client import HTTPException
import importlib
import importlib.util
import inspect
import json
import os
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl
from urllib.request import (
    HTTPRedirectHandler,
    HTTPCookieProcessor,
    ProxyHandler,
    Request,
    build_opener,
)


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


TITLE = "四川大学健康每日报"
CATALOG_ID = "b8732d550ad284dd"
HOST = "wfw.scu.edu.cn"
INDEX_URL = f"https://{HOST}/ncov/wap/default/index"
SAVE_URL = f"https://{HOST}/ncov/wap/default/save"
CHINA_TZ = timezone(timedelta(hours=8))
TASKS = ("核验填报页面", "提交健康日报")
ICONS = {"success": "✅", "already_complete": "☑️", "skipped": "⏭️", "failed": "❌"}
LABELS = {"success": "成功", "already_complete": "已完成", "skipped": "跳过", "failed": "失败"}
ON = {"1", "true", "yes", "on"}
OFF = {"0", "false", "no", "off", ""}
COOKIE_VALUE = re.compile(r"[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]+")
ACCOUNT_FIELDS = ("nickname", "username", "displayName", "publicUid")


class TaskError(Exception):
    """可安全记录的配置或业务错误。"""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def account_cookie(name, value):
    return Cookie(
        version=0, name=name, value=value, port=None, port_specified=False,
        domain=HOST, domain_specified=False, domain_initial_dot=False,
        path="/ncov/wap/default/", path_specified=True, secure=True, expires=None,
        discard=True, comment=None, comment_url=None, rest={},
    )


def make_session(account):
    jar = CookieJar()
    for name, value in zip(("eai-sess", "UUkey"), account):
        jar.set_cookie(account_cookie(name, value))
    return build_opener(ProxyHandler({}), NoRedirect(), HTTPCookieProcessor(jar))


def read_response(session, url, body=None):
    headers = {"Accept": "text/html" if body is None else "application/json"}
    if body is not None:
        headers.update({
            "Content-Type": "application/x-www-form-urlencoded",
            "Origin": f"https://{HOST}",
            "Referer": INDEX_URL,
        })
    request = Request(url, data=body, headers=headers)
    try:
        with session.open(request, timeout=12) as response:
            if response.status != 200:
                raise TaskError("学校接口未返回 HTTP 200")
            raw = response.read(2_097_153)
    except HTTPError as exc:
        exc.close()
        if body is None:
            raise TaskError("学校页面未返回 HTTP 200，请核对会话或入口状态") from exc
        raise TaskError("学校提交接口未返回 HTTP 200，请在官方页面核对结果") from exc
    except (URLError, OSError, HTTPException, ValueError) as exc:
        if body is None:
            raise TaskError("学校页面请求失败，请核对会话或入口状态") from exc
        raise TaskError("未收到有效提交回执，请在学校页面核对结果") from exc
    if len(raw) > 2_097_152:
        raise TaskError("学校接口响应超出大小限制")
    try:
        return raw.decode("utf-8")
    except UnicodeError as exc:
        raise TaskError("学校接口响应编码异常") from exc


def page_form(html):
    match = re.search(r"\bvar\s+def\s*=\s*", html)
    if match:
        try:
            form, end = json.JSONDecoder().raw_decode(html, match.end())
            if isinstance(form, dict) and form and html[end:].lstrip().startswith(";"):
                return form
        except (ValueError, RecursionError):
            pass
    raise TaskError("未识别到学校填报表单，请确认会话有效并核对页面")


def public_identity(form, account):
    for key in ACCOUNT_FIELDS:
        value = form.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and key == "publicUid":
            value = str(value)
        if (
            isinstance(value, str) and 1 <= len(value) <= 128
            and value.isprintable()
            and not re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", value)
            and not any(secret in value for secret in account)
        ):
            return value
    return ""


def account_configs():
    """保持规范名与旧变量的独立账号，完全相同的凭据只执行一次。"""
    accounts = []
    seen = set()
    for line in os.environ.get("SCU_COVID_ACCOUNTS", "").splitlines():
        if not line.strip():
            continue
        first, delimiter, second = line.strip().partition("|")
        account = (first.strip(), second.strip())
        if not delimiter or not all(COOKIE_VALUE.fullmatch(value) for value in account):
            accounts.append(None)
        elif account not in seen:
            accounts.append(account)
            seen.add(account)

    legacy = (os.environ.get("EAI_SESS", "").strip(), os.environ.get("UUKEY", "").strip())
    if any(legacy):
        if not all(COOKIE_VALUE.fullmatch(value) for value in legacy):
            accounts.append(None)
        elif legacy not in seen:
            accounts.append(legacy)
    return accounts


def account_key(account):
    pair = json.dumps(account, separators=(",", ":"))
    return sha256(pair.encode("ascii")).hexdigest()


def report_configs(accounts):
    """仅接受绑定到本次账号的官方表单请求体。"""
    serialized = os.environ.get("SCU_COVID_REPORTS", "").strip()
    if not serialized:
        return {}
    try:
        reports = json.loads(serialized)
    except (ValueError, RecursionError) as exc:
        raise TaskError("SCU_COVID_REPORTS 必须是账号摘要到表单请求体的 JSON 对象") from exc
    keys = {account_key(account) for account in accounts if account is not None}
    if not isinstance(reports, dict) or any(
        key not in keys or not isinstance(body, str) for key, body in reports.items()
    ):
        raise TaskError("SCU_COVID_REPORTS 存在未匹配的账号摘要或无效请求体")
    return reports


def checked_report(body):
    """保留官方页面编码的表单原文，并拒绝过期或缺字段的数据。"""
    try:
        if not body.isascii() or not 0 < len(body) <= 131_072 or re.search(r"%(?![a-fA-F0-9]{2})", body):
            raise ValueError
        pairs = parse_qsl(body, keep_blank_values=True, strict_parsing=True,
                          encoding="utf-8", errors="strict", max_num_fields=512)
        required = ("date", "created", "geo_api_info", "ismoved", "province", "city", "area", "address")
        values = {}
        for key, value in pairs:
            if key in required:
                if key in values:
                    raise ValueError
                values[key] = value
        if any(not values.get(key, "").strip() for key in required):
            raise ValueError
        location = json.loads(values["geo_api_info"])
        if not isinstance(location, dict) or not location.get("formattedAddress"):
            raise ValueError
        created = int(values["created"])
    except (ValueError, RecursionError) as exc:
        raise TaskError("官方表单请求体不完整或格式无效") from exc
    now = datetime.now(CHINA_TZ)
    if values["date"] != now.strftime("%Y%m%d") or not -60 <= now.timestamp() - created <= 900:
        raise TaskError("表单须为北京时间当日确认且生成不超过 15 分钟")
    return body.encode("ascii")


def submit_report(session, body):
    response = read_response(session, SAVE_URL, body)
    try:
        result = json.loads(response)
    except (ValueError, RecursionError) as exc:
        raise TaskError("学校接口未返回可核验的提交回执") from exc
    if not isinstance(result, dict):
        raise TaskError("学校接口未返回可核验的提交回执")
    code = result.get("e")
    message = result.get("m")
    if type(code) in (int, str) and str(code) == "0" and isinstance(message, str) and message.strip():
        return "success", "学校已确认健康日报提交成功"
    if type(code) in (int, str) and str(code) == "1" and isinstance(message, str) and re.fullmatch(
        r"(?:您)?(?:今日|今天)?(?:已经|已)(?:成功|完成)?(?:打卡|签到|填报|提交)(?:过了?|今日健康日报)?[。！! ]*",
        message.strip(),
    ):
        return "already_complete", "学校已确认健康日报已经填报"
    raise TaskError("学校未确认填报成功，请在官方页面核对")


def notification_enabled():
    mode = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode not in ON and mode not in {"", "auto"}:
        return False
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        # 已上架成品先由发布流程注入开关，未上架成品会被强制设为 0。
        return mode in ON
    path = Path(__file__).absolute()
    identities = {CATALOG_ID, path.name}
    for root in path.parents:
        if root.name == "scripts":
            relative = path.relative_to(root).as_posix()
            identities.update((relative, f"scripts/{relative}"))
            break
    selectors = re.split(r"[,;\s]+", selection.lower())
    return any(fnmatchcase(identity.lower(), pattern) for pattern in selectors for identity in identities)


def notification_sender():
    for api in (globals().get("QLAPI"), getattr(builtins, "QLAPI", None)):
        sender = getattr(api, "systemNotify", None)
        if callable(sender):
            return sender

    try:
        api = importlib.import_module("QLAPI")
    except ImportError:
        api = None
    sender = getattr(api, "systemNotify", None)
    if not callable(sender):
        sender = getattr(getattr(api, "QLAPI", None), "systemNotify", None)
    if callable(sender):
        return sender

    try:
        module = importlib.import_module("notify")
    except ImportError:
        module = None
    sender = getattr(module, "send", None)
    if callable(sender):
        return sender

    directories = ["/ql/data/scripts", "/ql/scripts"]
    custom = os.environ.get("QINGLONG_NOTIFY_DIR", "").strip()
    if custom:
        directories.insert(0, custom)
    for directory in directories:
        path = Path(directory) / "notify.py"
        if not path.is_file():
            continue
        spec = importlib.util.spec_from_file_location("_scu_ql_notify", path)
        if spec is not None and spec.loader is not None:
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                return sender
    return None


def send_notification(body, dry_run):
    if dry_run or not notification_enabled():
        return "未发送"
    try:
        with open(os.devnull, "w", encoding="utf-8") as sink, redirect_stdout(sink), redirect_stderr(sink):
            sender = notification_sender()
            if sender is None:
                return "渠道不可用"
            result = sender(TITLE, body)
            if inspect.isawaitable(result):
                result = asyncio.run(result)
    except (Exception, SystemExit):
        return "发送失败"
    return "发送失败" if result is False else "已发送"


def status_counts(statuses):
    counts = Counter(statuses)
    return {key: counts[key] for key in LABELS}


def format_counts(counts):
    return "，".join(f"{ICONS[key]} {LABELS[key]} {counts[key]}" for key in LABELS)


def account_run(account, reports, dry_run, configuration_error):
    account_started = time.monotonic()
    steps = []

    def record(status, message, started, identity=""):
        stage = len(steps)
        steps.append((status, message))
        stamp = datetime.now().strftime("%H:%M:%S")
        displayed = f"{message}，官方账号 {identity}" if identity else message
        print(f"[{stamp}] [{stage + 1}/{len(TASKS)}] {ICONS[status]} {TASKS[stage]} · "
              f"{displayed} · {time.monotonic() - started:.2f} 秒")

    session = None
    first = time.monotonic()
    try:
        if account is None:
            raise TaskError("须提供同一账号有效格式的 eai-sess 和 UUkey")
        if configuration_error:
            raise TaskError(configuration_error)
        if dry_run:
            record("skipped", "断网预演，凭据格式已核验，未请求学校页面", first)
        else:
            session = make_session(account)
            form = page_form(read_response(session, INDEX_URL))
            record("success", "已识别学校填报表单", first, public_identity(form, account))
    except TaskError as exc:
        record("failed", str(exc), first)

    second = time.monotonic()
    try:
        if steps[0][0] == "failed":
            record("skipped", "页面核验未通过", second)
        elif account_key(account) not in reports:
            record("skipped", "未配置当日确认表单", second)
        else:
            body = checked_report(reports[account_key(account)])
            if dry_run:
                record("skipped", "断网预演，已检查确认表单，未提交", second)
            else:
                status, message = submit_report(session, body)
                record(status, message, second)
    except TaskError as exc:
        record("failed", str(exc), second)

    counts = status_counts(status for status, _ in steps)
    print(f"账号结果 · 总任务 {len(steps)}，{format_counts(counts)} · {time.monotonic() - account_started:.2f} 秒")
    if counts["failed"]:
        status = "failed"
    elif counts["already_complete"]:
        status = "already_complete"
    elif counts["success"]:
        status = "success"
    else:
        status = "skipped"
    return status, steps


def main():
    started = time.monotonic()
    print(f"==== {TITLE} 开始 ====")
    print(f"开始时间：{datetime.now().astimezone():%Y-%m-%d %H:%M:%S %z}")
    mode = os.environ.get("SCU_COVID_DRY_RUN", "").strip().lower()
    dry_run = mode not in OFF
    configuration_error = ""
    if mode not in ON | OFF:
        configuration_error = "SCU_COVID_DRY_RUN 开关值无效"
    accounts = account_configs()
    reports = {}
    try:
        if not accounts:
            raise TaskError("请配置 SCU_COVID_ACCOUNTS 或配套的 EAI_SESS 和 UUKEY")
        reports = report_configs(accounts)
    except TaskError as exc:
        configuration_error = configuration_error or str(exc)

    print(f"运行模式：{'断网预演' if dry_run else '正式运行'}")
    print(f"账号数量：{len(accounts)}")
    if configuration_error:
        print(f"[{datetime.now():%H:%M:%S}] [0/{len(TASKS)}] ❌ {configuration_error}")
    results = []
    for index, account in enumerate(accounts, 1):
        print(f"==== 账号 {index}/{len(accounts)} 开始 ====")
        results.append(account_run(account, reports, dry_run, configuration_error))
        print(f"==== 账号 {index}/{len(accounts)} 完成 ====")
        if index % 10 == 0 or index == len(accounts):
            print(f"账号进度：{index}/{len(accounts)}（{index / len(accounts):.0%}）")

    account_counts = status_counts(status for status, _ in results)
    task_details = {
        name: status_counts(steps[index][0] for _, steps in results)
        for index, name in enumerate(TASKS)
    }
    task_counts = {key: sum(counts[key] for counts in task_details.values()) for key in LABELS}
    failed = bool(configuration_error or account_counts["failed"])
    final = "失败" if failed else ("断网预演完成" if dry_run else "业务核验完成")
    try:
        footer, _ = random_text(dry_run=dry_run)
    except HTTPException:
        footer, _ = random_text(dry_run=True)
    body = [f"账号总数 {len(accounts)}，{format_counts(account_counts)}"]
    if configuration_error:
        body.append(configuration_error)
    for index, name in enumerate(TASKS):
        body.append(f"{name} · {format_counts(task_details[name])}")
        body.extend(
            f"账号 {number}：{steps[index][1]}"
            for number, (_, steps) in enumerate(results, 1)
        )
    body.append(footer)
    notification = send_notification("\n".join(body), dry_run)

    print("📊 === 汇总统计 ===")
    print(f"任务统计 · 总数：{sum(task_counts.values())}")
    for key, count in task_counts.items():
        print(f"{ICONS[key]} 任务{LABELS[key]}：{count}")
    print(f"账号统计 · 总数：{len(accounts)}")
    for key, count in account_counts.items():
        print(f"{ICONS[key]} 账号{LABELS[key]}：{count}")
    print(f"总耗时：{time.monotonic() - started:.2f} 秒")
    print(f"完成时间：{datetime.now().astimezone():%Y-%m-%d %H:%M:%S %z}")
    print(f"最终状态：{final}")
    print(f"通知状态：{notification}")
    summary = {
        "dry_run": dry_run,
        "accounts": {"total": len(accounts), **account_counts},
        "tasks": {"total": sum(task_counts.values()), **task_counts},
        "task_details": task_details,
        "configuration_error": bool(configuration_error),
        "notification": notification,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(footer)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
