# -*- coding: utf-8 -*-
# name: 郑州大学健康状况上报
# cron: 31 11 * * *
# qinglong-notification-tasks: 配置校验,登录,查询今日填报,提交健康填报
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

"""青龙账号变量 ZZU_JKSB_ACCOUNTS 每行填写学号|密码。
默认查询今日状态。提交须启用 ZZU_JKSB_SUBMIT 并提供真实的当日表单值。
ZZU_JKSB_DRY_RUN=1 仅验证本地配置。
"""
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
from urllib.parse import urlencode
from urllib.request import (
    HTTPRedirectHandler,
    HTTPCookieProcessor,
    Request,
    build_opener,
)


TITLE = "郑州大学健康状况上报"
CATALOG_ID = "ed7dfab6d4f8d741"
TASKS = ("配置校验", "登录", "查询今日填报", "提交健康填报")
COUNTS = ("success", "already_complete", "skipped", "failed")
LABELS = dict(zip(COUNTS, ("成功", "已完成", "跳过", "失败")))
ICONS = dict(zip(COUNTS, ("✅", "☑️", "⏭️", "❌")))
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ORIGIN = "https://jksb.v.zzu.edu.cn"
BASE = ORIGIN + "/vls6sss/zzujksb.dll/"
LOGIN = BASE + "login"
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
YES_NO_FIELDS = (
    "myvs_1", "myvs_2", "myvs_3", "myvs_4", "myvs_5", "myvs_7",
    "myvs_8", "myvs_11", "myvs_12", "myvs_13", "myvs_15", "myvs_24",
)
ANSWER_FIELDS = set(YES_NO_FIELDS) | {"myvs_13a", "myvs_13b", "myvs_13c", "myvs_26"}
OPTIONAL_ANSWERS = {"memo22"}
BEIJING = timezone(timedelta(hours=8))
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}


class TaskError(Exception):
    """只用脚本内定义的脱敏消息创建此异常。"""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.source = source
        self.stack = []
        self.status_text = []
        self.status_rows = 0
        self.inputs = {}
        self.controls = set()
        self.has_image = False
        self.has_challenge = False
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        name = attrs.get("name")
        if tag in {"input", "select", "textarea"} and name and "disabled" not in attrs:
            self.controls.add(name)
            if tag == "input":
                self.inputs.setdefault(name, set()).add(attrs.get("value") or "")
                if name == "myvs_94c" and (attrs.get("type") or "").lower() != "hidden":
                    self.has_challenge = True
        if tag == "img":
            self.has_image = True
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
        if any(role == "status-span" for _, role in self.stack) and not any(
            tag in {"script", "style", "template"} for tag, _ in self.stack
        ):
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

    def form_session(self):
        return self.input_value("ptopid", SESSION_FIELD), self.input_value("sid", SESSION_FIELD)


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
            if response.status != 200:
                raise TaskError("平台未返回 HTTP 200")
            payload = response.read(1_048_577)
            charset = response.headers.get_content_charset()
    except HTTPError as exc:
        exc.close()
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
                return Page(payload.decode(encoding))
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


def unique_json_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("duplicate")
        result[name] = value
    return result


def load_reports():
    try:
        reports = json.loads(
            os.environ.get("ZZU_JKSB_REPORTS", "{}"), object_pairs_hook=unique_json_object,
        )
        if not isinstance(reports, dict):
            raise ValueError("object expected")
    except (ValueError, RecursionError):
        raise TaskError("ZZU_JKSB_REPORTS 必须是键不重复的 JSON 对象") from None
    return reports


def report_answers(report):
    if (
        not isinstance(report, dict)
        or set(report) != {"date", "answers"}
        or report["date"] != datetime.now(BEIJING).date().isoformat()
    ):
        raise TaskError("缺少该账号本人确认的当日表单，日期须为北京时间当天")
    answers = report["answers"]
    if not isinstance(answers, dict) or not ANSWER_FIELDS <= answers.keys():
        raise TaskError("缺少该账号本人确认的完整当日表单")
    if answers.keys() - ANSWER_FIELDS - OPTIONAL_ANSWERS or any(
        not isinstance(value, str) or not value.strip() or value != value.strip()
        or len(value) > 120 or any(ord(char) < 32 for char in value)
        for value in answers.values()
    ):
        raise TaskError("当日表单的字段名或值格式无效")
    if any(answers[field] not in {"是", "否"} for field in YES_NO_FIELDS):
        raise TaskError("当日表单的是非项取值无效")
    province, city = answers["myvs_13a"], answers["myvs_13b"]
    if not (
        re.fullmatch(r"[0-9]{2}", province)
        and re.fullmatch(r"[0-9]{4}", city)
        and city.startswith(province)
        and answers["myvs_26"] in {"1", "2", "3", "4", "5"}
    ):
        raise TaskError("当日表单的地区编码或接种选项无效")
    return answers


def note(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}")


def counts_text(counts):
    return "，".join(f"{LABELS[key]} {counts[key]}" for key in COUNTS)


def stage_result(results, index, state, message, started):
    results[index] = state, message
    note(f"{ICONS[state]} 第 {index + 1} 阶段 {TASKS[index]}｜{message}｜耗时 {time.monotonic() - started:.2f} 秒")


def run_account(uid, password, dry, submit, reports, config_error):
    results = {}
    started = time.monotonic()
    stage = 0
    sent = False

    def next_stage(index):
        note(f"第 {index + 1} 阶段 {TASKS[index]}｜开始")
        return time.monotonic()

    try:
        timer = next_stage(stage)
        if config_error:
            raise TaskError(config_error)
        if (
            not uid or not password or any(char.isspace() for char in uid)
            or any(ord(char) < 32 for char in uid + password)
        ):
            raise TaskError("账号格式无效，请按每行一个账号填写学号和密码")
        # 真实运行先查询校验是否已经填报，只有需要提交时才读取该账号的表单。
        if dry and submit:
            report_answers(reports.get(uid))
        stage_result(results, stage, "success", "离线配置校验通过" if dry else "账号配置校验通过", timer)
        if dry:
            for stage in range(1, len(TASKS)):
                stage_result(results, stage, "skipped", "离线预演，未发起请求", time.monotonic())
            return results, time.monotonic() - started

        stage = 1
        timer = next_stage(stage)
        opener = build_opener(HTTPCookieProcessor(CookieJar()), NoRedirect())
        page = request_page(opener, LOGIN, BASE + "first0?fun2=a", {
            "uid": uid, "upw": password, "ver6": "", "smbtn": "进入健康状况上报平台", "hh28": "969",
        })
        session = page.linked_session()
        stage_result(results, stage, "success", "已取得平台会话", timer)

        stage = 2
        timer = next_stage(stage)
        page = request_page(opener, report_url(session), LOGIN)
        complete = page.reports_complete()
        if complete:
            stage_result(results, stage, "success", ALREADY_TEXT, timer)
        else:
            fun218 = page.input_value("fun218", re.compile(r"[0-9]{1,64}"))
            continuation = page.linked_session()
            stage_result(results, stage, "success", "平台提供填报入口，尚未确认今日已填报", timer)

        stage = 3
        timer = next_stage(stage)
        if complete:
            stage_result(results, stage, "already_complete", ALREADY_TEXT, timer)
        elif not submit:
            stage_result(results, stage, "skipped", "当前仅查询，未启用健康填报", timer)
        else:
            answers = report_answers(reports.get(uid))
            note("第 4 阶段 提交健康填报｜本人提供的当天表单校验通过")
            entry_url = report_url(continuation)
            page = request_page(opener, entry_url, LOGIN)
            if page.reports_complete():
                stage_result(results, stage, "already_complete", ALREADY_TEXT, timer)
                return results, time.monotonic() - started
            ptopid, sid = page.form_session()
            note("第 4 阶段 提交健康填报｜已核对平台填报入口")
            page = request_page(opener, REPORT, entry_url, {
                "day6": "b", "did": "1", "door": "", "fun218": fun218, "men6": "a",
                "ptopid": ptopid, "sid": sid,
            })
            if page.reports_complete():
                stage_result(results, stage, "already_complete", ALREADY_TEXT, timer)
                return results, time.monotonic() - started
            if page.has_image or page.has_challenge:
                raise TaskError("平台表单包含图片或要求验证码，请在官方页面人工核对并填报")
            if answers.keys() - page.controls:
                raise TaskError("当前页面与已知健康表单不一致，请在官方页面核对")
            ptopid, sid = page.form_session()
            form = {
                **report_answers(reports.get(uid)),
                "myvs_94c": "", "did": "2", "door": "", "day6": "", "men6": "a",
                "sheng6": "", "shi6": "", "fun218": fun218, "fun3": "", "ptopid": ptopid, "sid": sid,
            }
            note("第 4 阶段 提交健康填报｜当前表单核对通过，准备提交并复查")
            sent = True
            submitted = request_page(opener, REPORT, REPORT, form)
            if not submitted.reports_complete():
                note("第 4 阶段 提交健康填报｜通过状态页复查提交结果")
                verified = request_page(opener, report_url((ptopid, sid)), LOGIN)
                if not verified.reports_complete():
                    raise TaskError("平台未明确确认今日已填报")
            stage_result(results, stage, "success", "平台已确认今日填报完成", timer)
    except Exception as exc:
        message = str(exc) if isinstance(exc, TaskError) else "处理失败，请检查平台和脚本运行环境"
        if sent:
            message += "，提交结果待人工核对"
        stage_result(results, stage, "failed", message, timer)
        for pending in range(stage + 1, len(TASKS)):
            stage_result(results, pending, "skipped", "前置阶段失败", time.monotonic())

    return results, time.monotonic() - started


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
    note(f"开始时间 {datetime.now():%Y-%m-%d %H:%M:%S}")

    dry, submit, reports = False, False, {}
    config_error = ""
    try:
        dry = switch("ZZU_JKSB_DRY_RUN")
    except TaskError as exc:
        dry, config_error = True, str(exc)
    try:
        submit = switch("ZZU_JKSB_SUBMIT")
        if submit:
            reports = load_reports()
    except TaskError as exc:
        config_error = config_error or str(exc)
    if dry:
        mode = "离线预演"
    else:
        mode = "核验后提交" if submit else "仅查询"
    note(f"运行模式 {mode}")

    accounts = account_lines()
    note(f"账号数量 {len(accounts)}")
    if not accounts:
        config_error = config_error or "未配置 ZZU_JKSB_ACCOUNTS"
    if config_error:
        note(f"❌ 配置错误｜{config_error}")

    task_details = {name: dict.fromkeys(COUNTS, 0) for name in TASKS}
    account_lines_for_summary = []
    success_count = failed_count = 0
    account_ids = Counter(uid for uid, _ in accounts if uid)
    for index, (uid, password) in enumerate(accounts, start=1):
        note(f"---------- 账号 {index} ----------")
        account_error = config_error
        if not account_error and submit and account_ids[uid] > 1:
            account_error = "提交模式下同一学号只能配置一行"
        results, elapsed = run_account(uid, password, dry, submit, reports, account_error)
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
        else:
            success_count += 1
        note(f"账号 {index} 统计｜任务 {len(TASKS)}，{counts_text(counts)}｜耗时 {elapsed:.2f} 秒")
        if reasons:
            account_lines_for_summary.append(f"账号 {index}｜" + "｜".join(reasons))

    if config_error:
        status = "configuration-error"
    elif failed_count:
        status = "partial-failure" if success_count else "failure"
    else:
        status = "success"

    totals = {key: sum(counts[key] for counts in task_details.values()) for key in COUNTS}
    account_stats = f"账号总数 {len(accounts)}，成功 {success_count}，失败 {failed_count}"
    task_stats = [f"{name}｜{counts_text(task_details[name])}" for name in TASKS]
    summary_lines = ["脱敏通知摘要", account_stats, *task_stats, *account_lines_for_summary]
    if config_error:
        summary_lines.append(f"配置错误｜{config_error}")
    notification = "\n".join(summary_lines)
    delivery_status = deliver(notification, dry)

    note("----------------------------------------")
    note(f"账号统计｜{account_stats}")
    for entry in task_stats:
        note(entry)
    note(f"任务统计｜总数 {sum(totals.values())}，{counts_text(totals)}")
    note(f"通知状态｜{delivery_status}")
    note(f"完成时间 {datetime.now():%Y-%m-%d %H:%M:%S}｜总耗时 {time.monotonic() - started:.2f} 秒")
    status_text = {
        "success": "预演通过" if dry else "成功", "partial-failure": "部分失败",
        "failure": "失败", "configuration-error": "配置错误",
    }[status]
    note(f"最终状态｜{status_text}")
    summary = {
        "status": status,
        "dryRun": dry,
        "accountCount": len(accounts),
        "successCount": success_count,
        "failedCount": failed_count,
        "task_details": task_details,
        "notification": notification,
        "notificationStatus": delivery_status,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False))
    return 0 if status == "success" else 1


if __name__ == "__main__":
    sys.exit(main())
