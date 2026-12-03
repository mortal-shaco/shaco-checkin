# name: 西电晨午晚检
# cron: 1,11,41 6,12,18 * * *
# qinglong-notification-tasks: 登录,健康填报
# author: ZhaoKun
# contact: 1161678627@qq.com
# datetime: 2021-02-26 20:56
# software: PyCharm
# 上游: https://github.com/duckzhao/xduchenwujian
# SPDX-License-Identifier: MIT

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
from http.client import HTTPException
from http.cookiejar import CookieJar
import importlib.util
import inspect
import io
import json
import os
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener


TITLE = "西电晨午晚检"
CATALOG_ID = "907a784c4da2bb9b"
BEIJING = timezone(timedelta(hours=8))
SLOTS = {"06:01", "12:11", "18:41"}
BASE_URL = "https://xxcapp.xidian.edu.cn"
LOGIN_PATH = "/uc/wap/login/check"
REPORT_PATH = "/xisuncov/wap/open-report/save"
HEADERS = {
    "Origin": BASE_URL,
    "Referer": (
        BASE_URL + "/uc/wap/login?redirect=https%3A%2F%2Fxxcapp.xidian.edu.cn"
        "%2Fsite%2Fncov%2Fxidiandailyup"
    ),
    "sec-ch-ua": '"GoogleChrome";v="87","Not;ABrand";v="99","Chromium";v="87"',
    "sec-ch-ua-mobile": "?0",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
    "User-Agent": (
        "Mozilla/5.0(WindowsNT10.0;Win64;x64)AppleWebKit/537.36"
        "(KHTML,likeGecko)Chrome/87.0.4280.141Safari/537.36"
    ),
    "X-Requested-With": "XMLHttpRequest",
    "Content-Type": "application/x-www-form-urlencoded",
}
FORM_FIELDS = {
    "sfzx", "tw", "address", "geo_api_info", "area", "province", "city",
    "sfcyglq", "sfyzz", "qtqk", "ymtys",
}
TASKS = ("登录", "健康填报")
OUTCOMES = ("success", "already_complete", "skipped", "failed")
OUTCOME_TEXT = {
    "success": "成功", "already_complete": "已完成", "skipped": "跳过", "failed": "失败",
}
ICONS = {"success": "✅", "already_complete": "☑️", "skipped": "⏭️", "failed": "❌"}
ON = {"1", "true", "yes", "on"}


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


def now():
    return datetime.now(BEIJING)


def log(message):
    print(f"[{now():%H:%M:%S}] {message}", flush=True)


def elapsed(start):
    return f"{time.monotonic() - start:.2f} 秒"


def env_lines(name):
    return [line[:-1] if line.endswith("\r") else line
            for line in os.getenv(name, "").split("\n") if line.strip()]


def load_accounts():
    accounts = []
    for line in env_lines("XDU_CHENWUJIAN_ACCOUNTS"):
        username, separator, password = line.partition("|")
        username = username.strip()
        if separator and username and password.strip():
            accounts.append((username, password))
        else:
            accounts.append(None)
    return accounts


def valid_form(form):
    if not isinstance(form, dict) or form.keys() != FORM_FIELDS:
        return False
    for key, value in form.items():
        if not isinstance(value, str) or (key != "qtqk" and not value.strip()):
            return False
    try:
        return isinstance(json.loads(form["geo_api_info"]), dict)
    except (ValueError, RecursionError):
        return False


def load_reports(usernames):
    reports = {}
    errors = 0
    for line in env_lines("XDU_CHENWUJIAN_REPORTS"):
        try:
            report = json.loads(line)
        except (ValueError, RecursionError):
            errors += 1
            continue
        username = report.get("username") if isinstance(report, dict) else None
        if not isinstance(username, str) or username not in usernames:
            errors += 1
        elif username in reports:
            reports[username] = None
        elif (
            isinstance(report.get("slot"), str)
            and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2} (?:06:01|12:11|18:41)", report["slot"])
            and valid_form(report.get("form"))
        ):
            reports[username] = report
        else:
            reports[username] = None
    return reports, errors


class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class RequestFailed(Exception):
    pass


def post(opener, path, form):
    try:
        request = Request(BASE_URL + path, data=urlencode(form).encode(), headers=HEADERS, method="POST")
        with opener.open(request, timeout=12) as response:
            raw = response.read(65537)
    except UnicodeError:
        raise RequestFailed("请求表单无法编码") from None
    except HTTPError as exc:
        exc.close()
        raise RequestFailed(f"HTTP {exc.code}") from None
    except (TimeoutError, URLError, OSError, HTTPException):
        raise RequestFailed("HTTPS 请求失败或超时") from None
    if len(raw) > 65536:
        raise RequestFailed("响应超过长度限制")
    try:
        result = json.loads(raw)
    except (ValueError, RecursionError):
        raise RequestFailed("响应不是可识别的 JSON") from None
    if not isinstance(result, dict):
        raise RequestFailed("响应格式无法确认")
    messages = [result[key] for key in ("m", "message", "msg") if key in result]
    if (
        not messages
        or any(message != "操作成功" for message in messages)
        or ("e" in result and (type(result["e"]) is not int or result["e"] != 0))
        or ("code" in result and (
            type(result["code"]) not in (int, str) or result["code"] not in (0, 200, "0", "200")
        ))
        or result.get("success") is False
    ):
        raise RequestFailed("服务端未明确确认操作成功")
    return result


def account_identity(result, secrets):
    data = result.get("d", result.get("data"))
    objects = [result, data] if isinstance(data, dict) else [result]
    private_fields = {
        "password", "phone", "phonenumber", "mobile", "cookie", "token", "accesstoken",
        "refreshtoken", "session", "sessionid", "sign", "signature", "deviceid",
    }
    for obj in objects:
        secrets.extend(str(value) for key, value in obj.items()
                       if key.lower().replace("_", "").replace("-", "") in private_fields
                       and type(value) in (str, int))
    for key in ("nickname", "displayName", "display_name", "username", "publicUid", "public_uid"):
        for obj in objects:
            value = obj.get(key)
            if key in {"publicUid", "public_uid"} and type(value) is int:
                value = str(value)
            if (
                isinstance(value, str) and 0 < len(value) <= 100 and value.isprintable()
                and value.strip() and not re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", value)
                and not any(secret and secret in value for secret in secrets)
            ):
                return value
    return None


def record_stage(index, results, status, detail, stage_start):
    task = TASKS[len(results)]
    results[task] = {"status": status, "detail": detail}
    log(f"账号 {index} · 阶段 {len(results)}/{len(TASKS)} {task} · "
        f"{ICONS[status]} {detail} · {elapsed(stage_start)}")


def run_account(index, account, report, problem, dry_run, off_slot, slot):
    started = time.monotonic()
    results = {}
    log(f"──── 账号 {index} ────")
    log(f"账号 {index} · 阶段 1/{len(TASKS)} {TASKS[0]}")
    if off_slot or problem or dry_run:
        detail = "非预定填报时段" if off_slot else problem or "账号格式通过，预演跳过请求"
        record_stage(index, results, "skipped", detail, started)
        stage_start = time.monotonic()
        log(f"账号 {index} · 阶段 2/{len(TASKS)} {TASKS[1]}")
        detail = "预演跳过提交" if dry_run and not problem else "未发起提交"
        record_stage(index, results, "skipped", detail, stage_start)
        status = "failed" if problem and not off_slot else "skipped"
    else:
        username, password = account
        cookies = CookieJar()
        opener = build_opener(RejectRedirect(), HTTPCookieProcessor(cookies))
        try:
            response = post(opener, LOGIN_PATH, {"username": username, "password": password})
        except RequestFailed as exc:
            record_stage(index, results, "failed", str(exc), started)
        else:
            identity = account_identity(response, [username, password] + [cookie.value for cookie in cookies])
            if identity is not None:
                log(f"账号 {index} · 官方账号身份 {identity}")
            record_stage(index, results, "success", "服务端确认登录成功", started)
        stage_start = time.monotonic()
        log(f"账号 {index} · 阶段 2/{len(TASKS)} {TASKS[1]}")
        if results[TASKS[0]]["status"] == "failed":
            record_stage(index, results, "skipped", "登录未成功", stage_start)
        else:
            try:
                response = post(opener, REPORT_PATH, report["form"])
            except RequestFailed as exc:
                record_stage(index, results, "failed", f"填报未确认，{exc}", stage_start)
            else:
                if identity is None:
                    identity = account_identity(response, [username, password] + [cookie.value for cookie in cookies])
                    if identity is not None:
                        log(f"账号 {index} · 官方账号身份 {identity}")
                record_stage(index, results, "success", f"服务端确认 {slot[-5:]} 健康填报成功", stage_start)
        status = "success" if results[TASKS[1]]["status"] == "success" else "failed"
    counts = Counter(result["status"] for result in results.values())
    log(f"账号 {index} · 共 {len(results)} 项，{format_counts(counts)} · {elapsed(started)}")
    return {"index": index, "status": status, "tasks": results}


def format_counts(counts):
    return "，".join(f"{OUTCOME_TEXT[key]} {counts[key]}" for key in OUTCOMES)


def notification_allowed():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch not in ON and switch != "auto":
        return False
    selectors = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is None:
        return True
    script = Path(__file__).absolute()
    names = {CATALOG_ID, script.name}
    if "scripts" in script.parts:
        names.add(Path(*script.parts[script.parts.index("scripts") + 1:]).as_posix())
    return any(fnmatchcase(name, pattern) for pattern in re.split(r"[,;\s]+", selectors)
               if pattern for name in names)


def notification_sender():
    api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    if api is None:
        try:
            from qinglong import QLAPI as api
        except ImportError:
            pass
    system_notify = getattr(api, "systemNotify", None)
    if callable(system_notify):
        return lambda title, body: system_notify({"title": title, "content": body})
    try:
        from notify import send
    except ImportError:
        send = None
    if callable(send):
        return send
    configured = os.environ.get("QINGLONG_NOTIFY_DIR")
    directories = [configured, "/ql/data/scripts", "/ql/scripts"]
    for directory in directories:
        if not directory:
            continue
        path = Path(directory) / "notify.py"
        if path.is_file():
            spec = importlib.util.spec_from_file_location("qinglong_task_notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            if callable(send):
                return send
    return None


def deliver_notification(body, real_run):
    try:
        if not real_run or not notification_allowed():
            return "已跳过"
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            sender = notification_sender()
            if sender is None:
                return "⚠️ 未找到可用通知接口"
            result = sender(TITLE, body)
            if inspect.isawaitable(result):
                result = asyncio.run(result)
        if result is False:
            return "⚠️ 发送失败"
        if isinstance(result, dict) and (
            result.get("success") is False or str(result.get("code", ""))[:1] in {"4", "5"}
        ):
            return "⚠️ 发送失败"
    except (Exception, SystemExit):
        return "⚠️ 发送失败"
    return "已发送"


def main():
    started = time.monotonic()
    start_time = now()
    dry_run = os.getenv("XDU_CHENWUJIAN_DRY_RUN", "").strip().lower() in ON
    off_slot = not dry_run and start_time.strftime("%H:%M") not in SLOTS
    slot = start_time.strftime("%Y-%m-%d %H:%M")
    submit = os.getenv("XDU_CHENWUJIAN_SUBMIT", "").strip().lower() in ON
    accounts = load_accounts()
    usernames = Counter(account[0] for account in accounts if account)
    reports, report_errors = ({}, 0) if off_slot else load_reports(usernames)

    log(f"════════ {TITLE} ════════")
    log(f"🚀 开始时间 {start_time:%Y-%m-%d %H:%M:%S}（北京时间）")
    log(f"运行模式 {'断网预演' if dry_run else '实际执行'} · 账号数 {len(accounts)}")
    issues = []
    if not off_slot:
        if not accounts:
            issues.append("缺少账号配置")
        if report_errors:
            issues.append(f"有 {report_errors} 行表单无法读取或无法关联账号")
    results = []
    config_failures = 0
    for index, account in enumerate(accounts, start=1):
        report = reports.get(account[0]) if account else None
        problem = None
        if not off_slot:
            if account is None:
                problem = "账号格式不正确"
            elif usernames[account[0]] > 1:
                problem = "账号重复配置"
            elif not dry_run and not submit:
                problem = "未启用实际填报"
            elif account[0] in reports and report is None:
                problem = "表单格式不正确或重复配置"
            elif not dry_run and (report is None or report["slot"] != slot):
                problem = "缺少当前时段的本人表单"
        config_failures += int(problem is not None)
        results.append(run_account(index, account, report, problem, dry_run, off_slot, slot))

    counts = Counter(account["status"] for account in results)
    task_details = {}
    for task in TASKS:
        task_counts = Counter(account["tasks"][task]["status"] for account in results)
        task_details[task] = {key: task_counts[key] for key in OUTCOMES}

    if off_slot:
        status, final_status, exit_code = "skipped", "非预定填报时段，已跳过", 2
    elif counts["success"] and (counts["failed"] or issues):
        status, final_status, exit_code = "partial-failure", "部分失败", 1
    elif issues or (config_failures and config_failures == counts["failed"]):
        status, final_status, exit_code = "configuration-error", "配置错误", 1
    elif counts["failed"]:
        status, final_status, exit_code = "failure", "失败", 1
    elif dry_run:
        status, final_status, exit_code = "dry-run", "预演通过", 0
    else:
        status, final_status, exit_code = "success", "成功", 0

    account_line = f"账号共 {len(accounts)} 个，{format_counts(counts)}"
    lines = [account_line]
    for task in TASKS:
        lines.append(f"{task} · {format_counts(task_details[task])}")
        for account in results:
            result = account["tasks"][task]
            lines.append(f"  账号 {account['index']} · {OUTCOME_TEXT[result['status']]} · {result['detail']}")
    lines.extend(issues)
    lines.append(f"最终状态：{final_status}")
    log("──────── 任务统计 ────────")
    for line in lines[:-1]:
        log(line)
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification_status = deliver_notification(("\n".join(lines) + "\n" + _ql_run_footer), not dry_run and not off_slot)
    log(f"通知 {notification_status}")
    log(f"总耗时 {elapsed(started)}")
    log(f"完成时间 {now():%Y-%m-%d %H:%M:%S}（北京时间）")
    log(lines[-1])
    summary = {
        "status": status,
        "total": len(accounts),
        **{key: counts[key] for key in OUTCOMES},
        "task_details": task_details,
        "accounts": results,
        "configuration_issues": issues,
        "notification": notification_status,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
