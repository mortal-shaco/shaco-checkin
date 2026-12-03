# -*- coding: utf-8 -*-
# name: 郑州大学健康状况上报
# cron: 31 11 * * *
# qinglong-notification-tasks: 配置校验,登录,查询今日填报,本人填报提醒
# SPDX-License-Identifier: MIT
# 上游来源 https://github.com/codeM78/zzu_jksb-daily
# 源文件 daka.py、const.py、main.py、utils.py 的版权归原作者及贡献者所有。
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

"""通过本人正常登录查询郑州大学健康填报状态。实际申报由本人在官方校方入口完成。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from fnmatch import fnmatchcase
from html import unescape
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from importlib import import_module
from importlib.util import module_from_spec, spec_from_file_location
import inspect
import io
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin
from urllib.request import (
    HTTPRedirectHandler,
    HTTPCookieProcessor,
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

TITLE = "郑州大学健康状况上报"
CATALOG_ID = "ed7dfab6d4f8d741"
TASKS = ("配置校验", "登录", "查询今日填报", "本人填报提醒")
COUNTS = ("success", "already_complete", "skipped", "failed")
LABELS = dict(zip(COUNTS, ("成功", "已完成", "跳过", "失败")))
ICONS = dict(zip(COUNTS, ("✅", "☑️", "⏭️", "❌")))
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ORIGIN = "https://jksb.v.zzu.edu.cn"
BASE = ORIGIN + "/vls6sss/zzujksb.dll/"
LOGIN = BASE + "login"
LOGIN_FORM = BASE + "first0?fun2=a"
REPORT = BASE + "jksb"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/104.0.5112.81 Safari/537.36 Edg/104.0.1293.54"
)
SESSION_FIELD = re.compile(r"[A-Za-z0-9_]{1,256}\Z")
SESSION_LINK = re.compile(
    r"(?<![\w])ptopid=([A-Za-z0-9_]{1,256})&sid=([A-Za-z0-9_]{1,256})(?=[&\"'<>\s]|$)"
)
ALREADY_TEXT = "今日您已经填报过了"
APPROVED_TEXT = "你今日的健康状态上报信息已通过审核，今日不能再修改"
BEIJING = timezone(timedelta(hours=8))
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}


class TaskError(Exception):
    """只用脚本内定义的脱敏消息创建此异常。"""


class ServiceStop(TaskError):
    pass


def service_control(code, message=""):
    if str(code) in {"401", "403", "429"} or re.search(
        r"请.*验证码|验证码.*(?:不正确|错误)|安全验证|人机验证|(?:操作|请求|访问)(?:过于)?频繁|风控|限流|captcha|challenge|rate[ _-]?limit|too many requests",
        message, re.I,
    ):
        raise ServiceStop("平台要求重新登录、验证或暂停访问，请从郑州大学官方页面办理")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ServiceStop("平台要求跳转，请从郑州大学官方页面正常登录")


class LoginForm(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.in_login = False
        self.found = 0
        self.controls = {}
        self.challenge = False
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "form":
            action = urljoin(LOGIN_FORM, fields.get("action") or "")
            self.in_login = fields.get("method", "").lower() == "post" and action == LOGIN
            self.found += int(self.in_login)
        if not self.in_login or tag != "input":
            return
        name = fields.get("name", "")
        kind = fields.get("type", "").lower()
        if re.search(r"captcha|ver6|validatecode|verifycode", name, re.I):
            self.challenge = True
        if name:
            self.controls.setdefault(name, []).append((kind, fields.get("value") or ""))

    def handle_endtag(self, tag):
        if tag == "form":
            self.in_login = False

    def login(self, uid, password):
        if self.challenge:
            raise ServiceStop("官方登录页要求验证，请由本人在学校网页完成")
        if self.found != 1 or any(len(values) != 1 for values in self.controls.values()):
            raise TaskError("未确认唯一郑州大学官方登录表单")
        if self.controls.get("uid", [("", "")])[0][0] != "text" or self.controls.get("upw", [("", "")])[0][0] != "password":
            raise TaskError("校方登录表单字段已变化，请在官方页面核对")
        body = {name: values[0][1] for name, values in self.controls.items()
                if values[0][0] in ("hidden", "submit") and values[0][1]}
        body.update(uid=uid, upw=password)
        return body


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.source = source
        self.stack = []
        self.status_text = []
        self.status_rows = 0
        self.inputs = {}
        self.has_challenge = False
        self.visible_text = []
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        name = attrs.get("name")
        if tag in {"input", "select", "textarea"} and name and "disabled" not in attrs:
            if tag == "input":
                self.inputs.setdefault(name, set()).add(attrs.get("value") or "")
                if name == "myvs_94c" and (attrs.get("type") or "").lower() != "hidden":
                    self.has_challenge = True
        if tag not in VOID_TAGS:
            parent_role = self.stack[-1][1] if self.stack else None
            role = None
            if attrs.get("id") == "bak_0":
                role = "status-root"
            elif parent_role == "status-root" and tag == "div":
                self.status_rows += 1
                if self.status_rows == 5:
                    role = "status-row"
            elif parent_role == "status-row" and tag == "span" and not self.status_text:
                role = "status-span"
                self.status_text.append([])
            self.stack.append((tag, role))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        if any(tag in {"script", "style", "template"} for tag, _ in self.stack):
            return
        self.visible_text.append(data)
        if any(role == "status-span" for _, role in self.stack):
            self.status_text[0].append(data)

    def reports_complete(self):
        # 对应上游使用的 bak_0 下第 5 个 div 的第一个 span。
        return bool(self.status_text) and "".join(self.status_text[0]).strip(
            " \t\r\n。！"
        ) in {ALREADY_TEXT, APPROVED_TEXT}

    def linked_session(self):
        pairs = set(SESSION_LINK.findall(unescape(self.source)))
        if len(pairs) != 1:
            raise TaskError("未能确认平台会话，请在官方页面检查凭据、验证码或接口状态")
        return next(iter(pairs))

    def input_value(self, name, pattern):
        values = self.inputs.get(name, set())
        if len(values) == 1:
            value = next(iter(values))
            if pattern.fullmatch(value):
                return value
        raise TaskError("平台表单缺少有效的会话或校验字段")

def request_page(opener, url, referer, form=None):
    headers = {"User-Agent": USER_AGENT, "Referer": referer}
    data = None
    if form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        if url == REPORT:
            headers["Origin"] = ORIGIN
        data = urlencode(form).encode("ascii")
    try:
        with opener.open(Request(url, data=data, headers=headers), timeout=15) as response:
            service_control(response.status)
            if response.status != 200:
                raise TaskError("平台未返回 HTTP 200")
            payload = response.read(1_048_577)
            charset = response.headers.get_content_charset()
    except HTTPError as exc:
        exc.close()
        service_control(exc.code)
        raise TaskError(f"平台请求失败（HTTP {exc.code}）") from None
    except (URLError, OSError):
        raise TaskError("平台连接失败、超时或证书校验未通过") from None
    if len(payload) > 1_048_576:
        raise TaskError("平台响应超出大小限制")
    if charset in {"iso-8859-1", "latin-1", "windows-1252"}:
        charset = None
    for encoding in dict.fromkeys(("utf-8-sig", charset, "gb18030")):
        if encoding:
            try:
                page = Page(payload.decode(encoding))
                service_control(None, " ".join(page.visible_text))
                if page.has_challenge:
                    raise ServiceStop("平台要求验证，请从郑州大学官方页面办理")
                return page
            except (UnicodeError, LookupError):
                continue
    raise TaskError("无法解码平台响应")


def report_url(session):
    return REPORT + "?" + urlencode({"ptopid": session[0], "sid": session[1], "fun2": ""})


def switch(name):
    value = os.environ.get(name, "0").strip().lower()
    if value not in TRUE_VALUES | FALSE_VALUES:
        raise TaskError(f"{name} 开关格式无效")
    return value in TRUE_VALUES


def account_lines():
    raw = os.environ.get("ZZU_JKSB_ACCOUNTS")
    if raw is None:
        uid, pwd = os.environ.get("id"), os.environ.get("pwd")
        if uid is None and pwd is None:
            return []
        return [(uid or "", pwd or "")]
    accounts = []
    for line in raw.split("\n"):
        if line.endswith("\r"):
            line = line[:-1]
        if line.strip():
            uid, _, password = line.partition("|")
            accounts.append((uid, password))
    return accounts


def note(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}")


def counts_text(counts):
    return "，".join(f"{LABELS[key]} {counts[key]}" for key in COUNTS)


def stage_result(results, index, state, message, started):
    results[index] = state, message
    note(f"{ICONS[state]} 第 {index + 1} 阶段 {TASKS[index]}｜{message}｜耗时 {time.monotonic() - started:.2f} 秒")


def run_account(uid, password, dry, submit, config_error):
    results = {}
    started = time.monotonic()
    stage = 0
    stopped = manual = False

    def next_stage(index):
        note(f"🔹 第 {index + 1} 阶段 {TASKS[index]}｜开始")
        return time.monotonic()

    try:
        timer = next_stage(stage)
        if config_error:
            raise TaskError(config_error)
        if not uid or not password or any(char.isspace() for char in uid) or any(ord(char) < 32 for char in uid + password):
            raise TaskError("账号格式无效，请按每行一个账号填写本人学号和密码")
        stage_result(results, stage, "success", "本人账号配置校验通过", timer)
        if dry:
            for stage in range(1, len(TASKS)):
                stage_result(results, stage, "skipped", "离线预演，未发起请求", next_stage(stage))
            return results, time.monotonic() - started, stopped, manual

        stage = 1
        timer = next_stage(stage)
        opener = build_opener(HTTPCookieProcessor(CookieJar()), NoRedirect())
        login_page = request_page(opener, LOGIN_FORM, ORIGIN)
        form = LoginForm(login_page.source).login(uid, password)
        session = request_page(opener, LOGIN, LOGIN_FORM, form).linked_session()
        stage_result(results, stage, "success", "已取得本人校方会话", timer)

        stage = 2
        timer = next_stage(stage)
        page = request_page(opener, report_url(session), LOGIN)
        complete = page.reports_complete()
        if not complete:
            page.input_value("fun218", re.compile(r"[0-9]{1,64}"))
        stage_result(results, stage, "success", "已读取本人今日填报状态", timer)

        stage = 3
        timer = next_stage(stage)
        if complete:
            stage_result(results, stage, "already_complete", "校方已确认今日填报完成", timer)
        else:
            manual = submit
            stage_result(results, stage, "skipped",
                "页面未显示今日完成；请了解学校当前要求，并在本人官方页面如实处理", timer)
    except TaskError as error:
        stopped = isinstance(error, ServiceStop)
        stage_result(results, stage, "failed", str(error), timer)
        for pending in range(stage + 1, len(TASKS)):
            stage_result(results, pending, "skipped", "前置阶段未确认", next_stage(pending))
    return results, time.monotonic() - started, stopped, manual


def notification_gate():
    mode = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode not in TRUE_VALUES | {"auto", ""}:
        return False
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return True
    path = Path(__file__).resolve()
    relative_path = ""
    for parent in path.parents:
        if parent.name == "scripts":
            relative_path = path.relative_to(parent).as_posix()
            break
    for selector in re.split(r"[,;\s]+", selection):
        if selector.startswith("./"):
            selector = selector[2:]
        if selector and (
            selector == CATALOG_ID or selector == relative_path
            or fnmatchcase(path.name, selector) or fnmatchcase(Path(__file__).name, selector)
        ):
            return True
    return False


def optional_module(name):
    try:
        return import_module(name)
    except Exception:
        return None


def notification_sender():
    api = globals().get("QLAPI", getattr(builtins, "QLAPI", None))
    if api is None:
        module = optional_module("QLAPI")
        api = getattr(module, "QLAPI", module)
    sender = getattr(api, "systemNotify", None)
    if callable(sender):
        return sender
    helper = optional_module("notify")
    sender = getattr(helper, "send", None)
    if callable(sender):
        return sender
    folders = ["/ql/data/scripts", "/ql/scripts"]
    if os.environ.get("QINGLONG_NOTIFY_DIR"):
        folders.insert(0, os.environ["QINGLONG_NOTIFY_DIR"])
    for folder in folders:
        path = Path(folder) / "notify.py"
        if not path.is_file():
            continue
        try:
            spec = spec_from_file_location("_qinglong_notify", path)
            if spec is None or spec.loader is None:
                continue
            helper = module_from_spec(spec)
            spec.loader.exec_module(helper)
        except Exception:
            continue
        sender = getattr(helper, "send", None)
        if callable(sender):
            return sender
    return None


def deliver(body, dry):
    if dry:
        return "离线预演，未发送"
    try:
        if not notification_gate():
            return "通知未启用"
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            sender = notification_sender()
            if sender is None:
                return "通知渠道不可用"
            delivery = sender(TITLE, body)
            if inspect.isawaitable(delivery):
                delivery = asyncio.run(delivery)
            if delivery is False:
                return "通知渠道返回失败"
        return "已调用通知渠道"
    except (Exception, SystemExit):
        return "通知调用失败"


def main():
    started = time.monotonic()
    note(f"========== {TITLE} ==========")
    note(f"开始时间 {datetime.now(BEIJING):%Y-%m-%d %H:%M:%S}")

    dry, submit = False, False
    config_error = ""
    try:
        dry = switch("ZZU_JKSB_DRY_RUN")
    except TaskError as exc:
        dry, config_error = True, str(exc)
    try:
        submit = switch("ZZU_JKSB_SUBMIT")
    except TaskError as exc:
        config_error = config_error or str(exc)
    if dry:
        mode = "离线预演"
    else:
        mode = "仅查询"
    note(f"运行模式 {mode}")

    accounts = []
    seen = set()
    for uid, password in account_lines():
        if uid and uid in seen:
            continue
        if uid:
            seen.add(uid)
        accounts.append((uid, password))
    note(f"账号数量 {len(accounts)}")
    if not accounts:
        config_error = config_error or "未配置 ZZU_JKSB_ACCOUNTS"
    if config_error:
        note(f"❌ 配置错误｜{config_error}")

    task_details = {name: dict.fromkeys(COUNTS, 0) for name in TASKS}
    account_lines_for_summary = []
    success_count = failed_count = manual_count = dry_passed = unrun = 0
    stopped = False
    for index, (uid, password) in enumerate(accounts, start=1):
        note(f"👤 账号 {index} 开始")
        if stopped:
            unrun += 1
            note(f"⏭️ 账号 {index} 平台验证或限流后停止")
            continue
        results, elapsed, stopped, manual = run_account(uid, password, dry, submit, config_error)
        counts = dict.fromkeys(COUNTS, 0)
        reasons = []
        for stage, (state, message) in results.items():
            task_details[TASKS[stage]][state] += 1
            counts[state] += 1
            if state == "failed" or (stage >= 2 and state != "skipped"):
                reasons.append(f"{TASKS[stage]} {message}")
            elif stage == 3 and not dry and counts["failed"] == 0:
                reasons.append(f"{TASKS[stage]} {message}")
        if counts["failed"]:
            failed_count += 1
        elif dry:
            dry_passed += 1
        elif manual:
            manual_count += 1
        else:
            success_count += 1
        note(f"账号 {index} 统计｜任务 {len(TASKS)}，{counts_text(counts)}｜耗时 {elapsed:.2f} 秒")
        if reasons:
            account_lines_for_summary.append(f"账号 {index}｜" + "｜".join(reasons))

    if config_error:
        status = "configuration-error"
    elif failed_count:
        status = "partial-failure" if success_count else "failure"
    elif dry:
        status = "dry-run"
    elif manual_count:
        status = "manual-action-required"
    else:
        status = "success"

    totals = {key: sum(counts[key] for counts in task_details.values()) for key in COUNTS}
    account_stats = (f"账号总数 {len(accounts)}，成功 {success_count}，失败 {failed_count}，"
                     f"预演 {dry_passed}，跳过 {unrun}，需本人处理 {manual_count}")
    task_stats = [f"{name}｜{counts_text(task_details[name])}" for name in TASKS]
    summary_lines = ["脱敏通知摘要", account_stats, *task_stats, *account_lines_for_summary]
    if config_error:
        summary_lines.append(f"配置错误｜{config_error}")
    footer, _ = random_text(dry_run=dry or stopped)
    notification = "\n".join([*summary_lines, footer])
    delivery_status = deliver(notification, dry)

    note("----------------------------------------")
    note(f"账号统计｜{account_stats}")
    for entry in task_stats:
        note(entry)
    note(f"任务统计｜总数 {sum(totals.values())}，{counts_text(totals)}")
    note(f"通知状态｜{delivery_status}")
    note(f"完成时间 {datetime.now(BEIJING):%Y-%m-%d %H:%M:%S}｜总耗时 {time.monotonic() - started:.2f} 秒")
    status_text = {
        "success": "预演通过" if dry else "成功", "partial-failure": "部分失败",
        "failure": "失败", "configuration-error": "配置错误",
        "dry-run": "预演通过", "manual-action-required": "需从官方入口办理",
    }[status]
    note(f"最终状态｜{status_text}")
    summary = {
        "status": status,
        "dryRun": dry,
        "accountCount": len(accounts),
        "successCount": success_count,
        "failedCount": failed_count,
        "dryRunPassed": dry_passed,
        "skippedAccounts": unrun,
        "manualAccounts": manual_count,
        "task_details": task_details,
        "notification": notification,
        "notificationStatus": delivery_status,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(footer, flush=True)
    return 0 if status in ("success", "dry-run") else 1


if __name__ == "__main__":
    sys.exit(main())
