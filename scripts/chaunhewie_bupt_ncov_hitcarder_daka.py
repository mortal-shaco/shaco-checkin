#!/usr/bin/env python3
# name: 北邮健康打卡
# cron: 6 0 * * *
# qinglong-notification-tasks: 统一认证, 查询填报记录, 提交健康打卡
# SPDX-License-Identifier: MIT
# 来源：https://github.com/Chaunhewie/BUPT-nCov-Hitcarder/blob/32b90f6424efcf6623c9f6abfdeac70ed3a162af/daka.py
#
# MIT License
#
# Copyright (c) 2020 chaunhewie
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
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from http.client import HTTPException
from http.cookiejar import CookieJar
import importlib
import importlib.util
import inspect
import json
import os
from pathlib import Path
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener


TITLE = "北邮健康打卡"
TASKS = ("统一认证", "查询填报记录", "提交健康打卡")
OUTCOMES = {
    "success": ("✅", "成功"),
    "already_complete": ("☑️", "已完成"),
    "skipped": ("⏭️", "跳过"),
    "failed": ("❌", "失败"),
}
CHINA_TIME = timezone(timedelta(hours=8))
HOME_URL = "https://app.bupt.edu.cn/ncov/wap/default/index"
LOGIN_URL = "https://app.bupt.edu.cn/uc/wap/login?" + urlencode({"redirect": HOME_URL})
AUTH_URL = "https://auth.bupt.edu.cn/authserver/login"
SAVE_URL = "https://app.bupt.edu.cn/ncov/wap/default/save"
OFFICIAL_HOSTS = {"app.bupt.edu.cn", "auth.bupt.edu.cn"}
SERVER_FIELDS = {"name", "number", "date", "created"}
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"", "0", "false", "no", "off"}
REQUEST_TIMEOUT = 15
MAX_RESPONSE_BYTES = 2 * 1024 * 1024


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
    """消息仅包含可记录的诊断信息。"""


class OfficialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        if (
            req.full_url == SAVE_URL
            or target.scheme != "https"
            or target.netloc.lower() not in OFFICIAL_HOSTS
        ):
            raise TaskError("校方接口返回了不允许的重定向")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class LoginFields(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.in_form = False
        self.hidden_inputs = {}
        self.hidden_groups = []
        self.div_stack = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.in_form = attrs.get("id") == "loginForm"
            self.div_stack.clear()
        if not self.in_form:
            return
        if tag == "div":
            style = re.sub(r"\s+", "", attrs.get("style") or "").lower()
            group = None
            if "display:none" in style.split(";"):
                group = {}
                self.hidden_groups.append(group)
            self.div_stack.append(group)
        if tag == "input" and attrs.get("name") and attrs.get("value") is not None:
            name, value = attrs["name"], attrs["value"]
            if (attrs.get("type") or "").lower() == "hidden":
                self.hidden_inputs[name] = value
            for group in self.div_stack:
                if group is not None:
                    group[name] = value

    def handle_endtag(self, tag):
        if tag == "form":
            self.in_form = False
            self.div_stack.clear()
        if tag == "div" and self.div_stack:
            self.div_stack.pop()

    def fields(self):
        fields = self.hidden_inputs.copy()
        if self.hidden_groups:
            fields.update(self.hidden_groups[-1])
        return fields


def page_property(html, name):
    match = re.search(r"(?<![\w$])" + name + r"\s*:\s*", html)
    return match.end() if match else None


def parse_history(html):
    start = page_property(html, "oldInfo")
    if start is None:
        raise TaskError("填报页面缺少历史记录字段")
    try:
        history, end = json.JSONDecoder().raw_decode(html, start)
    except ValueError:
        raise TaskError("历史填报记录格式无法识别") from None
    if html[end:].lstrip()[:1] not in {",", "}", ";"}:
        raise TaskError("历史填报记录格式无法识别")
    if history is not None and not isinstance(history, dict):
        raise TaskError("历史填报记录格式无法识别")
    name, number = "", ""
    name_start = page_property(html, "realname")
    if name_start is not None:
        try:
            value, _ = json.JSONDecoder().raw_decode(html, name_start)
            if isinstance(value, str):
                name = value
        except ValueError:
            pass
    number_start = page_property(html, "number")
    if number_start is not None:
        match = re.match(r"""(['"])([^'"\\\r\n]+)\1""", html[number_start:])
        if match:
            number = match[2]
    return history, name, number


class BUPTClient:
    def __init__(self):
        self.opener = build_opener(OfficialRedirect(), HTTPCookieProcessor(CookieJar()))

    def request(self, url, form=None):
        data = urlencode(form).encode("ascii") if form is not None else None
        try:
            with self.opener.open(Request(url, data=data), timeout=REQUEST_TIMEOUT) as response:
                if response.status != 200:
                    raise TaskError(f"校方接口返回 HTTP {response.status}")
                body = response.read(MAX_RESPONSE_BYTES + 1)
                if len(body) > MAX_RESPONSE_BYTES:
                    raise TaskError("校方接口响应超过大小限制")
                return response.geturl(), body.decode("utf-8")
        except HTTPError as error:
            error.close()
            raise TaskError(f"校方接口返回 HTTP {error.code}") from None
        except (OSError, ValueError, HTTPException):
            raise TaskError("校方接口连接失败、超时或响应无法解码") from None

    def login(self, username, password):
        _, html = self.request(LOGIN_URL)
        fields = LoginFields(html).fields()
        if not fields:
            raise TaskError("统一认证页面缺少登录表单参数")
        fields.update(username=username, password=password, submit="登录")
        url, _ = self.request(AUTH_URL, fields)
        if urlsplit(url)._replace(query="", fragment="").geturl() != HOME_URL:
            raise TaskError("统一认证未进入健康打卡页面")

    def history(self):
        url, html = self.request(HOME_URL)
        if urlsplit(url)._replace(query="", fragment="").geturl() != HOME_URL:
            raise TaskError("填报页面未确认会话有效")
        return parse_history(html)

    def submit(self, form):
        _, body = self.request(SAVE_URL, form)
        try:
            result = json.loads(body)
        except ValueError:
            raise TaskError("提交结果无法确认，请在校方页面核对") from None
        code = result.get("e") if isinstance(result, dict) else None
        if type(code) is not int or code != 0:
            raise TaskError("校方未确认提交成功，请在校方页面核对")


def parse_account(line):
    username, delimiter, password = line.partition("|")
    if not delimiter or not username.strip() or not password.strip():
        raise TaskError("账号须填写用户名和密码，并以竖线分隔")
    return username.strip(), password


def strict_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("重复的 JSON 字段")
    return result


def reject_constant(_value):
    raise ValueError("无效的 JSON 数值")


def load_reports(accounts):
    switch = os.getenv("BUPT_NCOV_SUBMIT", "").strip().lower()
    if switch in FALSE_VALUES:
        return {}
    if switch not in TRUE_VALUES:
        raise TaskError("BUPT_NCOV_SUBMIT 开关格式无效")
    try:
        reports = json.loads(
            os.getenv("BUPT_NCOV_REPORTS", ""), object_pairs_hook=strict_object,
            parse_constant=reject_constant,
        )
    except (ValueError, RecursionError):
        raise TaskError("BUPT_NCOV_REPORTS 须填写有效的账号表单 JSON") from None
    if not isinstance(reports, dict) or not reports or reports.keys() - accounts:
        raise TaskError("BUPT_NCOV_REPORTS 须按已配置的账号提供填报数据")
    return reports


def confirmed_form(report, now):
    if (
        not isinstance(report, dict)
        or report.get("confirmed") is not True
        or report.get("date") != now.date().isoformat()
    ):
        raise TaskError("提交须提供已人工核对的北京时间当天填报")
    form = report.get("form")
    if (
        not isinstance(form, dict)
        or not form
        or SERVER_FIELDS.intersection(form)
        or any(not key.strip() or type(value) not in {str, int} for key, value in form.items())
    ):
        raise TaskError("当天填报须提供完整表单字段，值须为字符串或整数")
    return form


def history_date(history):
    value = str(history.get("date", "")) if history else ""
    if re.fullmatch(r"[0-9]{8}", value):
        try:
            return datetime.strptime(value, "%Y%m%d").date()
        except ValueError:
            pass
    return None


def timestamp():
    return datetime.now(CHINA_TIME).strftime("%H:%M:%S")


def counts(results):
    totals = dict.fromkeys(OUTCOMES, 0)
    for status, _ in results:
        totals[status] += 1
    return totals


def count_text(statistics):
    return "，".join(f"{label}{statistics[key]}" for key, (_, label) in OUTCOMES.items())


def run_account(index, account, configuration_error, reports, dry_run):
    started = time.monotonic()
    print(f"[{timestamp()}] ── 账号 {index} ──")
    client = None
    history, name, number = None, "", ""
    last_date = None

    def login():
        nonlocal client
        if isinstance(account, TaskError):
            raise account
        if configuration_error:
            raise TaskError(configuration_error)
        if dry_run:
            return "skipped", "账号格式已核对，断网预演未连接统一认证"
        client = BUPTClient()
        client.login(*account)
        return "success", "统一认证已进入校方健康打卡页面"

    def query():
        nonlocal history, name, number, last_date
        if dry_run:
            return "skipped", "断网预演未查询校方记录"
        history, name, number = client.history()
        last_date = history_date(history)
        if last_date:
            return "success", f"历史填报日期 {last_date.isoformat()}"
        if history:
            return "success", "存在历史填报记录，页面未提供可识别日期"
        return "success", "校方页面无历史填报记录"

    def submit():
        username, _ = account
        if username not in reports:
            return "skipped", "未配置本账号当天填报，保持只查询"
        now = datetime.now(CHINA_TIME)
        form = confirmed_form(reports[username], now)
        if dry_run:
            return "skipped", "当天填报配置格式已核对，断网预演未提交"
        if last_date == now.date():
            return "skipped", "历史记录已显示当天日期，跳过重复提交"
        if (
            not last_date or last_date > now.date() or not name or not number
            or form.keys() != history.keys() - SERVER_FIELDS
        ):
            raise TaskError("无法核对当天填报与校方表单的完整字段，请在校方页面填写")
        payload = dict(form, name=name, number=number, date=now.strftime("%Y%m%d"),
                       created=round(now.timestamp()))
        client.submit(payload)
        return "success", "校方已确认健康打卡提交成功"

    results = []
    for stage, (task, action) in enumerate(zip(TASKS, (login, query, submit)), 1):
        stage_started = time.monotonic()
        print(f"[{timestamp()}] 阶段 {stage}/{len(TASKS)} · {task}")
        if any(status == "failed" for status, _ in results):
            status, detail = "skipped", "前置阶段失败"
        else:
            try:
                status, detail = action()
            except TaskError as error:
                status, detail = "failed", str(error)
            except Exception:
                status, detail = "failed", "处理接口或数据时发生异常"
        results.append((status, detail))
        icon, label = OUTCOMES[status]
        print(f"[{timestamp()}] {icon} {label} · {detail} · 耗时 {time.monotonic() - stage_started:.2f} 秒")
    print(f"[{timestamp()}] 账号 {index} · 总任务 {len(TASKS)}，{count_text(counts(results))}"
          f" · 耗时 {time.monotonic() - started:.2f} 秒")
    return results


def call_system_notify(send, title, body):
    payload = {"title": title, "content": body}
    try:
        signature = inspect.signature(send)
    except (ValueError, TypeError):
        return send(payload)
    for args, kwargs in (((payload,), {}), ((title, body), {}), ((), payload)):
        try:
            signature.bind(*args, **kwargs)
        except TypeError:
            continue
        return send(*args, **kwargs)
    return False


def system_notify():
    api = globals().get("QLAPI", getattr(builtins, "QLAPI", None))
    send = getattr(api, "systemNotify", None)
    if callable(send):
        return send
    for name in ("QLAPI", "ql"):
        try:
            module = importlib.import_module(name)
        except ImportError:
            continue
        send = getattr(getattr(module, "QLAPI", module), "systemNotify", None)
        if callable(send):
            return send
    return None


def notification_sender():
    panel_sender = system_notify()
    if panel_sender:
        return lambda title, body: call_system_notify(panel_sender, title, body)
    try:
        module = importlib.import_module("notify")
    except ModuleNotFoundError as error:
        if error.name != "notify":
            raise
    else:
        if callable(getattr(module, "send", None)):
            return module.send

    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    configured = os.getenv("QINGLONG_NOTIFY_DIR")
    if configured:
        directories.insert(0, Path(configured))
    for directory in directories:
        path = directory / "notify.py"
        if path.is_file():
            spec = importlib.util.spec_from_file_location("_bupt_ql_notify", path)
            if spec is not None and spec.loader is not None:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                if callable(getattr(module, "send", None)):
                    return module.send
    return None


async def resolve_notification(result):
    return await asyncio.wait_for(result, timeout=REQUEST_TIMEOUT)


def notify_summary(dry_run, body):
    if dry_run:
        return "断网预演，未投递"
    # 上架打包逻辑先处理名单，再将 QINGLONG_NOTIFY 设为明确的开关值。
    if os.getenv("QINGLONG_NOTIFY", "").strip().lower() not in TRUE_VALUES:
        return "未启用"
    try:
        with open(os.devnull, "w", encoding="utf-8") as quiet:
            with redirect_stdout(quiet), redirect_stderr(quiet):
                sender = notification_sender()
                if sender is None:
                    return "通知组件不可用"
                result = sender(TITLE, body)
                if inspect.isawaitable(result):
                    result = asyncio.run(resolve_notification(result))
                if result is False or (
                    isinstance(result, dict) and result.get("code", 200) not in (0, 200)
                ):
                    return "通知发送失败"
    except (Exception, SystemExit):
        return "通知发送失败"
    return "已调用青龙通知"


def main():
    started = time.monotonic()
    dry_run_switch = os.getenv("BUPT_NCOV_DRY_RUN", "").strip().lower()
    dry_run = dry_run_switch not in FALSE_VALUES
    accounts = []
    names = set()
    for line in os.getenv("BUPT_NCOV_ACCOUNTS", "").split("\n"):
        if not line.strip():
            continue
        try:
            account = parse_account(line[:-1] if line.endswith("\r") else line)
            if account[0] in names:
                raise TaskError("账号重复，已跳过重复执行")
            names.add(account[0])
        except TaskError as error:
            account = error
        accounts.append(account)

    configuration_error = ""
    reports = {}
    try:
        if dry_run and dry_run_switch not in TRUE_VALUES:
            raise TaskError("BUPT_NCOV_DRY_RUN 开关格式无效")
        if not accounts:
            raise TaskError("请配置 BUPT_NCOV_ACCOUNTS")
        reports = load_reports(names)
    except TaskError as error:
        configuration_error = str(error)

    print(f"========== {TITLE} ==========")
    print(f"🚀 开始时间（北京时间）：{datetime.now(CHINA_TIME):%Y-%m-%d %H:%M:%S}")
    print(f"运行模式：{'断网预演' if dry_run else '正式运行'}")
    print(f"账号数量：{len(accounts)}")
    if configuration_error:
        print(f"[{timestamp()}] ❌ {configuration_error}")

    results = [run_account(i, account, configuration_error, reports, dry_run)
               for i, account in enumerate(accounts, 1)]
    failed = sum(any(status == "failed" for status, _ in row) for row in results)
    total = len(accounts)
    passed = total - failed
    details = {task: counts(row[i] for row in results) for i, task in enumerate(TASKS)}
    if configuration_error:
        status, final_label = "configuration-error", "配置错误"
    elif failed:
        status = "partial-failure" if passed else "failure"
        final_label = "部分失败" if passed else "运行失败"
    elif dry_run:
        status, final_label = "dry-run", "断网预演通过"
    else:
        status, final_label = "success", "业务校验通过"

    account_label = "通过预演配置检查" if dry_run else "已验证且无失败"
    lines = [f"账号总数 {total}，{account_label} {passed}，有失败 {failed}"]
    if configuration_error:
        lines.append(configuration_error)
    for task_index, task in enumerate(TASKS):
        lines.append(f"{task_index + 1}. {task} · {count_text(details[task])}")
        for index, row in enumerate(results, 1):
            outcome, detail = row[task_index]
            lines.append(f"  账号 {index} · {OUTCOMES[outcome][1]} · {detail}")
    lines.append(f"最终状态：{final_label}")
    body = "\n".join(lines)

    print("---------- 任务汇总 ----------")
    print(body)
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification = notify_summary(dry_run, (body + "\n" + _ql_run_footer))
    print(f"总耗时：{time.monotonic() - started:.2f} 秒")
    print(f"完成时间（北京时间）：{datetime.now(CHINA_TIME):%Y-%m-%d %H:%M:%S}")
    print(f"通知状态：{notification}")
    summary = {
        "status": status,
        "mode": "dry-run" if dry_run else "live",
        "accounts": {
            "total": total,
            "success": 0 if dry_run else passed,
            "failed": failed,
            "skipped": passed if dry_run else 0,
        },
        "task_details": details,
        "notification": notification,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return int(bool(configuration_error or failed))


if __name__ == "__main__":
    raise SystemExit(main())
