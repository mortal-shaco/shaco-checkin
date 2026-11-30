# -*- coding: utf-8 -*-
# name: 我在校园日检日报
# cron: 3 8,12,18 * * *
# qinglong-notification-tasks: 日检状态查询,日检日报,健康打卡
# SPDX-License-Identifier: Apache-2.0
# 修改自 HotoCocoaco/WoZaiXiaoYuanPuncher-Actions
# https://github.com/HotoCocoaco/WoZaiXiaoYuanPuncher-Actions
# 上游文件 wzxy-dailyreport.py、wzxy-healthcheck.py，许可 Apache-2.0。
"""我在校园日检状态查询与显式启用的填报任务。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
import contextlib
import fnmatch
import importlib
import importlib.util
import inspect
import io
import json
import os
import re
import signal
import time
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

TITLE = "我在校园日检日报"
CATALOG_ID = "5b4c5ad87a2bc75f"
TASKS = ("日检状态查询", "日检日报", "健康打卡")
OUTCOME_LABELS = {
    "success": "成功",
    "already_complete": "已完成",
    "skipped": "跳过",
    "failed": "失败",
}
ICONS = {"success": "✅", "already_complete": "☑️", "skipped": "⏭️", "failed": "❌"}
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
LOGIN_URL = "https://gw.wozaixiaoyuan.com/basicinfo/mobile/login/username"
STUDENT_URL = "https://student.wozaixiaoyuan.com"
USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 "
    "MicroMessenger/8.0.13(0x18000d32) NetType/WIFI Language/zh_CN miniProgram"
)
TIMEOUT = 15
MAX_RESPONSE_BYTES = 1024 * 1024


class TaskError(Exception):
    """只携带可以展示的固定错误信息。"""


class NotificationTimeout(BaseException):
    """中断通知模块内没有自行设置超时的同步调用。"""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class Outcome:
    status: str
    detail: str


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}")


def post(opener, url, *, session=None, form=None):
    headers = {
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-us,en",
        "User-Agent": USER_AGENT,
    }
    if session is not None:
        headers["JWSESSION"] = session
    if form is None:
        body = b"{}"
        headers["Content-Type"] = "application/json;charset=UTF-8"
    else:
        body = urlencode(form).encode("ascii")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    request = Request(url, data=body, headers=headers, method="POST")
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            if not 200 <= response.status < 300:
                raise TaskError("服务端返回非成功 HTTP 状态")
            data = response.read(MAX_RESPONSE_BYTES + 1)
            response_session = response.headers.get("JWSESSION")
    except HTTPError as exc:
        status = exc.code
        exc.close()
        raise TaskError(f"服务端拒绝请求（HTTP {status}）") from None
    except (URLError, OSError, ValueError):
        raise TaskError("请求未取得响应或已超时") from None
    if len(data) > MAX_RESPONSE_BYTES:
        raise TaskError("响应超过大小限制")
    try:
        payload = json.loads(data)
    except (ValueError, RecursionError):
        raise TaskError("服务响应无法解析") from None
    if not isinstance(payload, dict) or type(payload.get("code")) is not int:
        raise TaskError("服务响应缺少有效业务状态")
    return payload, response_session


def public_identity(payload, password, session):
    phone = re.compile(r"(?<![0-9])(?:\+?86[ -]?)?1[3-9](?:[ -]?[0-9]){9}(?![0-9])")
    fields = ("nickname", "nickName", "nick_name", "displayName", "display_name", "username", "userName")
    public_uid_fields = ("publicUid", "publicUID", "public_uid")
    subjects = (payload.get("data"), payload)
    for subject in subjects:
        if not isinstance(subject, dict):
            continue
        for key in (*fields, *public_uid_fields):
            value = subject.get(key)
            if key in public_uid_fields and type(value) is int:
                value = str(value)
            if not isinstance(value, str) or not value.strip() or not value.isprintable():
                continue
            if phone.search(value) or any(secret and secret in value for secret in (password, session)):
                continue
            if len(value) <= 120:
                return value
    return None


def parse_number(value):
    if type(value) is int:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,12}", value):
        return int(value)
    raise TaskError("日检列表中的时段字段无效")


class CampusClient:
    def __init__(self, username, password):
        self.username = username
        self.password = password
        self.session = None
        self.refreshed = False
        self.windows = {}
        self.identity_logged = False
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def show_identity(self, payload):
        if not self.identity_logged:
            identity = public_identity(payload, self.password, self.session)
            if identity is not None:
                log(f"官方账号身份 {identity}")
                self.identity_logged = True

    def login(self):
        query = urlencode({"username": self.username, "password": self.password})
        payload, session = post(self.opener, f"{LOGIN_URL}?{query}")
        if payload["code"] != 0:
            raise TaskError("官方接口未确认登录成功，请核对账号和密码")
        if not session or not session.strip() or not session.isascii() or not session.isprintable():
            raise TaskError("登录响应未提供有效会话")
        self.session = session
        self.show_identity(payload)
        return Outcome("success", "登录成功，会话仅在本次运行内使用")

    def request(self, route, form=None):
        payload, _ = post(self.opener, STUDENT_URL + route, session=self.session, form=form)
        if payload["code"] == -10 and not self.refreshed:
            self.refreshed = True
            log("⚠️ 官方接口拒绝当前会话，重新登录一次")
            self.login()
            # 只有明确拒绝会话时才重试，超时或未知结果不重发。
            payload, _ = post(self.opener, STUDENT_URL + route, session=self.session, form=form)
        if payload["code"] == -10:
            raise TaskError("官方接口未接受当前会话")
        if payload["code"] == 0:
            self.show_identity(payload)
        return payload

    def query(self):
        payload = self.request("/heat/getTodayHeatList.json")
        if payload["code"] != 0:
            raise TaskError("官方接口未确认日检查询成功")
        rows = payload.get("data")
        if not isinstance(rows, list):
            raise TaskError("日检列表格式无效")
        windows = {}
        for row in rows:
            if not isinstance(row, dict):
                raise TaskError("日检列表格式无效")
            if parse_number(row.get("state")) != 1:
                continue
            sequence = parse_number(row.get("seq"))
            state = parse_number(row.get("type"))
            if sequence < 1 or state not in {0, 1} or windows.get(sequence, state) != state:
                raise TaskError("有效日检时段的状态异常或互相冲突")
            windows[sequence] = state
        self.windows = windows
        completed = sum(windows.values())
        return Outcome("success", f"有效时段 {len(windows)}，已填报 {completed}，待填报 {len(windows) - completed}")

    def daily(self, form):
        if not self.windows:
            raise TaskError("当前没有有效日检填报时段")
        submitted = 0
        already = 0
        failed = 0
        for index, (sequence, state) in enumerate(self.windows.items(), 1):
            label = {1: "早间", 2: "午间", 3: "晚间"}.get(sequence, "其他时段")
            if state == 1:
                already += 1
                log(f"☑️ 时段 {index}（{label}）已填报")
                continue
            try:
                payload = self.request("/heat/save.json", {**form, "seq": str(sequence)})
                if payload["code"] != 0:
                    raise TaskError("官方接口未确认填报成功")
            except TaskError as exc:
                failed += 1
                log(f"❌ 时段 {index}（{label}）{exc}")
            else:
                submitted += 1
                log(f"✅ 时段 {index}（{label}）已填报")
        detail = f"新填报 {submitted}，此前已填报 {already}，失败 {failed}"
        if failed:
            return Outcome("failed", detail)
        return Outcome("success" if submitted else "already_complete", detail)

    def health(self, form):
        payload = self.request("/health/save.json", form)
        if payload["code"] == 1:
            raise TaskError("官方接口返回今日健康打卡已结束")
        if payload["code"] != 0:
            raise TaskError("官方接口未确认健康打卡成功")
        return Outcome("success", "官方接口确认健康打卡成功")


def account_lines():
    combined = os.getenv("WZXY_ACCOUNTS")
    if combined is not None:
        return [line for line in combined.replace("\r\n", "\n").split("\n") if line.strip()]
    username = os.getenv("WZXY_USERNAME", "")
    password = os.getenv("WZXY_PASSWORD", "")
    return [(username, password)] if username or password else []


def credentials(account):
    if isinstance(account, str):
        username, separator, password = account.partition("|")
        if not separator:
            raise TaskError("账号行需要使用竖线分隔账号和密码")
    else:
        username, password = account
    username = username.strip()
    if not username or not password.strip() or not username.isprintable() or not password.isprintable():
        raise TaskError("账号行中的账号或密码无效")
    return username, password


def report_settings():
    return {
        "WZXY_LATITUDE": os.getenv("WZXY_LATITUDE"),
        "WZXY_LONGITUDE": os.getenv("WZXY_LONGITUDE"),
        "WZXY_COUNTRY": os.getenv("WZXY_COUNTRY"),
        "WZXY_CITY": os.getenv("WZXY_CITY"),
        "WZXY_DISTRICT": os.getenv("WZXY_DISTRICT"),
        "WZXY_PROVINCE": os.getenv("WZXY_PROVINCE"),
        "WZXY_TOWNSHIP": os.getenv("WZXY_TOWNSHIP"),
        "WZXY_STREET": os.getenv("WZXY_STREET"),
        "WZXY_TEMPERATURE": os.getenv("WZXY_TEMPERATURE"),
        "WZXY_DAILY_ANSWERS": os.getenv("WZXY_DAILY_ANSWERS"),
        "WZXY_HEALTH_ANSWERS": os.getenv("WZXY_HEALTH_ANSWERS"),
    }


def account_setting(settings, name, index, total, *, allow_empty=False):
    raw = settings[name]
    if raw is None:
        raise TaskError(f"缺少 {name}")
    values = raw.replace("\r\n", "\n").split("\n")
    if len(values) == total + 1 and not values[-1]:
        values.pop()
    if len(values) != total:
        raise TaskError(f"{name} 的行数与账号数不一致")
    value = values[index - 1].strip()
    if (not allow_empty and not value) or (value and not value.isprintable()):
        raise TaskError(f"{name} 的账号对应行无效")
    return value


def decimal_setting(value, name, bounds=None):
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", value):
        raise TaskError(f"{name} 需要实际测量的十进制数值")
    try:
        number = Decimal(value)
    except InvalidOperation:
        raise TaskError(f"{name} 数值无效") from None
    if bounds is not None and not bounds[0] <= number <= bounds[1]:
        raise TaskError(f"{name} 超出允许的数值范围")
    return value


def report_form(task, settings, index, total):
    def value(name, *, allow_empty=False):
        return account_setting(settings, name, index, total, allow_empty=allow_empty)

    latitude = decimal_setting(value("WZXY_LATITUDE"), "WZXY_LATITUDE", (-90, 90))
    longitude = decimal_setting(value("WZXY_LONGITUDE"), "WZXY_LONGITUDE", (-180, 180))
    form = {
        "latitude": latitude,
        "longitude": longitude,
        "country": value("WZXY_COUNTRY"),
        "city": value("WZXY_CITY"),
        "district": value("WZXY_DISTRICT"),
        "province": value("WZXY_PROVINCE"),
        "township": value("WZXY_TOWNSHIP", allow_empty=True),
        "street": value("WZXY_STREET", allow_empty=True),
    }
    if task == "daily":
        name, length = "WZXY_DAILY_ANSWERS", 1
        form.update(
            temperature=decimal_setting(value("WZXY_TEMPERATURE"), "WZXY_TEMPERATURE"),
            myArea="",
            areacode="",
            userId="",
        )
    else:
        name, length = "WZXY_HEALTH_ANSWERS", 3
    raw = value(name)
    try:
        answers = json.loads(raw)
    except (ValueError, RecursionError):
        raise TaskError(f"{name} 需要填写由官方选项编码组成的 JSON 数组") from None
    if not isinstance(answers, list) or len(answers) != length or any(
        not isinstance(answer, str) or not re.fullmatch(r"[0-9]+", answer) for answer in answers
    ):
        raise TaskError(f"{name} 需要恰好 {length} 个字符串选项编码")
    form["answers"] = json.dumps(answers, separators=(",", ":"))
    return form


def stage(index, name, action=None, *, preset=None):
    started = time.monotonic()
    log(f"阶段 {index}/4 {name}")
    try:
        result = preset if preset is not None else action()
    except TaskError as exc:
        result = Outcome("failed", str(exc))
    except Exception:
        result = Outcome("failed", "阶段执行异常，未确认业务结果")
    log(f"{ICONS[result.status]} {name} {result.detail}（{time.monotonic() - started:.2f} 秒）")
    return result


def tally(outcomes):
    totals = dict.fromkeys(OUTCOME_LABELS, 0)
    for outcome in outcomes:
        totals[outcome.status] += 1
    return totals


def counter_text(totals):
    return "，".join(f"{label} {totals[key]}" for key, label in OUTCOME_LABELS.items())


def run_account(index, total, raw, enabled, dry_run, settings):
    began = time.monotonic()
    log(f"账号 {index}/{total}")
    forms, form_errors = {}, {}
    for key in ("daily", "health"):
        if key in enabled:
            try:
                forms[key] = report_form(key, settings, index, total)
            except TaskError as exc:
                form_errors[key] = str(exc)

    client, login_error = None, None
    try:
        username, password = credentials(raw)
    except TaskError as exc:
        login_error = str(exc)

    def connect():
        nonlocal client
        client = CampusClient(username, password)
        return client.login()

    if login_error:
        login = stage(1, "登录", preset=Outcome("failed", login_error))
    elif dry_run or (enabled == {"health"} and "health" in form_errors):
        detail = "账号参数校验通过，预演未联网" if dry_run else "填报配置无效"
        login = stage(1, "登录", preset=Outcome("skipped", detail))
    else:
        login = stage(1, "登录", connect)

    details = {}

    def run_task(number, name, selected, action, validation_error=None, query=None):
        preset = None
        if not selected:
            preset = Outcome("skipped", "未启用")
        elif validation_error:
            preset = Outcome("failed", validation_error)
        elif login_error:
            preset = Outcome("failed", login_error)
        elif dry_run:
            preset = Outcome("skipped", "配置校验通过，预演未发起请求")
        elif login.status != "success":
            preset = Outcome("failed", f"登录阶段未成功，{login.detail}")
        elif query is not None and query.status != "success":
            preset = Outcome("failed", "日检状态未核验，未发送填报")
        details[name] = stage(number, name, action, preset=preset)

    run_task(2, TASKS[0], bool({"query", "daily"} & enabled), lambda: client.query())
    run_task(3, TASKS[1], "daily" in enabled, lambda: client.daily(forms["daily"]),
             form_errors.get("daily"), details[TASKS[0]])
    run_task(4, TASKS[2], "health" in enabled, lambda: client.health(forms["health"]),
             form_errors.get("health"))

    totals = tally(details.values())
    if totals["failed"]:
        status = "failed"
    elif dry_run:
        status = "skipped"
    else:
        business = [details[name].status for name in TASKS[1:] if details[name].status != "skipped"]
        status = "already_complete" if business and all(item == "already_complete" for item in business) else "success"
    log(f"账号 {index} 共 {len(TASKS)} 项，{counter_text(totals)}，耗时 {time.monotonic() - began:.2f} 秒")
    return status, details, bool(login_error or form_errors)


def panel_notify_function():
    panel = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    if panel is None:
        for module_name in ("QLAPI", "qlapi"):
            try:
                module = importlib.import_module(module_name)
            except (Exception, SystemExit):
                continue
            panel = getattr(module, "QLAPI", module)
            if callable(getattr(panel, "systemNotify", None)):
                break
    return getattr(panel, "systemNotify", None)


def fallback_notify_function():
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
        if callable(sender):
            return sender
    except (Exception, SystemExit):
        pass
    locations = [Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")]
    configured = os.getenv("QINGLONG_NOTIFY_DIR")
    if configured:
        locations.insert(0, Path(configured) / "notify.py")
    for path in locations:
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("_qinglong_notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                return sender
        except (Exception, SystemExit):
            continue
    return None


@contextlib.contextmanager
def notification_deadline():
    if not hasattr(signal, "SIGALRM"):
        yield
        return

    def expired(*_):
        raise NotificationTimeout()

    previous_handler = signal.signal(signal.SIGALRM, expired)
    previous_timer = signal.setitimer(signal.ITIMER_REAL, TIMEOUT)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_handler)
        if previous_timer[0]:
            signal.setitimer(signal.ITIMER_REAL, *previous_timer)


def notification_state(dry_run, valid_mode, body):
    if dry_run:
        return "预演未发送"
    if not valid_mode:
        return "运行模式无效，未发送"
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in FALSE_VALUES:
        return "全局开关已关闭"
    if switch != "auto" and switch not in TRUE_VALUES:
        return "全局开关取值无效"
    selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is not None:
        path = Path(__file__).resolve()
        names = {CATALOG_ID, path.name, "wzxy-dailyreport.py"}
        for base in path.parents:
            if base.name == "scripts":
                relative = path.relative_to(base).as_posix()
                names.update({relative, f"scripts/{relative}"})
        if not any(
            fnmatch.fnmatchcase(name, selector)
            for selector in re.split(r"[,;\s]+", selectors) if selector
            for name in names
        ):
            return "未被通知清单选中"
    try:
        with contextlib.ExitStack() as stack:
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
            stack.enter_context(notification_deadline())
            sender = panel_notify_function()
            if not callable(sender):
                sender = fallback_notify_function()
            if sender is None:
                return "通知接口不可用"
            result = sender(TITLE, body)
            if inspect.isawaitable(result):
                async def resolve(awaitable):
                    return await asyncio.wait_for(awaitable, TIMEOUT)
                result = asyncio.run(resolve(result))
            if result is False or isinstance(result, dict) and (
                result.get("success") is False or result.get("code") not in {None, 0, 200, "0", "200"}
            ):
                return "通知发送失败"
    except (NotificationTimeout, asyncio.TimeoutError):
        return "通知发送超时"
    except (Exception, SystemExit):
        return "通知发送失败"
    return "已调用通知接口"


def main():
    started = time.monotonic()
    log(f"========== {TITLE} ==========")
    log(f"开始时间 {datetime.now():%Y-%m-%d %H:%M:%S}")
    flag = os.getenv("WZXY_DRY_RUN", "0").strip().lower()
    dry_run = flag in TRUE_VALUES
    log(f"运行模式 {'断网预演' if dry_run else '正式执行' if flag in FALSE_VALUES else '配置无效'}")
    accounts = account_lines()
    log(f"账号数量 {len(accounts)}")
    status_labels = {
        "success": "执行成功",
        "partial-failure": "部分失败",
        "failure": "执行失败",
        "configuration-error": "配置错误",
        "dry-run": "预演通过",
    }
    selected = os.getenv("WZXY_TASKS", "query").strip()
    enabled = {
        "query": {"query"}, "daily": {"daily"}, "health": {"health"},
        "daily,health": {"daily", "health"}, "health,daily": {"daily", "health"},
    }.get(selected)

    errors = []
    if flag not in TRUE_VALUES | FALSE_VALUES:
        errors.append("WZXY_DRY_RUN 取值无效")
    if enabled is None:
        errors.append("WZXY_TASKS 取值无效")
    if not accounts:
        errors.append("未配置账号，请设置 WZXY_ACCOUNTS")

    account_results = []
    if errors:
        for error in errors:
            log(f"⚠️ {error}")
        for index in range(1, len(accounts) + 1):
            began = time.monotonic()
            log(f"账号 {index}/{len(accounts)}")
            skipped = Outcome("skipped", "全局配置无效")
            stage(1, "登录", preset=skipped)
            task_results = {
                name: stage(number, name, preset=skipped)
                for number, name in enumerate(TASKS, 2)
            }
            log(f"账号 {index} 共 {len(TASKS)} 项，{counter_text(tally(task_results.values()))}，"
                f"耗时 {time.monotonic() - began:.2f} 秒")
            account_results.append(("failed", task_results, True))
    else:
        settings = report_settings()
        for index, raw in enumerate(accounts, 1):
            account_results.append(run_account(index, len(accounts), raw, enabled, dry_run, settings))

    account_counts = tally(Outcome(result, "") for result, _, _ in account_results)
    details = {name: tally(tasks[name] for _, tasks, _ in account_results) for name in TASKS}
    if errors or account_counts["failed"] == len(accounts) and all(item[2] for item in account_results):
        status = "configuration-error"
    elif account_counts["failed"]:
        status = "partial-failure" if account_counts["failed"] < len(accounts) else "failure"
    else:
        status = "dry-run" if dry_run else "success"

    lines = [f"账号共 {len(accounts)}，{counter_text(account_counts)}"]
    for name, counts in details.items():
        lines.append(f"{name} {counter_text(counts)}")
        for index, (_, tasks, _) in enumerate(account_results, 1):
            outcome = tasks[name]
            if outcome.status != "skipped":
                lines.append(f"  账号 {index} {OUTCOME_LABELS[outcome.status]}，{outcome.detail}")
    lines.extend(f"配置错误 {error}" for error in errors)
    lines.append(f"任务状态 {status_labels[status]}")
    body = "\n".join(lines)
    # 即使不投递通知也先产生同一份汇总。
    print("----------------------------------------")
    print(body)
    notice = notification_state(dry_run, flag in FALSE_VALUES, body)
    log(f"通知状态 {notice}")
    log(f"完成时间 {datetime.now():%Y-%m-%d %H:%M:%S}，总耗时 {time.monotonic() - started:.2f} 秒")
    log(f"任务状态 {status_labels[status]}")
    summary = {
        "status": status,
        "mode": "dry-run" if dry_run else "live" if flag in FALSE_VALUES else "invalid",
        "accounts": {"total": len(accounts), **account_counts},
        "task_details": details,
        "notification": notice,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    return 0 if status in {"success", "dry-run"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
