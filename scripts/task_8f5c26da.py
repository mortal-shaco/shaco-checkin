# -*- coding: utf-8 -*-
# name: 校趣多健康打卡
# cron: 1 6 * * *
# SPDX-License-Identifier: MIT
# 上游项目：zengchen233/xiaoquduo（自动打卡.py）
# https://github.com/zengchen233/xiaoquduo/tree/0f8e9befa11a2ed9758113033e07266530bb56be

"""MIT License

Copyright (c) 2022 曾晨

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import builtins
import importlib.util
import json
import os
import re
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime, timedelta, timezone
from fnmatch import fnmatchcase
from http.client import HTTPException
from http.cookiejar import CookieJar
from pathlib import Path
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, HTTPCookieProcessor, Request, build_opener


NAME = "校趣多健康打卡"
CATALOG_ID = "8f5c26da1f0d46ed"
ACCOUNTS_ENV = "XIAOQUDUO_ACCOUNTS"
DRY_RUN_ENV = "XIAOQUDUO_DRY_RUN"
SUBMIT_ENV = "XIAOQUDUO_SUBMIT"
BEIJING = timezone(timedelta(hours=8))
ENDPOINT = "https://mps.zocedu.com/corona/submitHealthCheck"
TIMEOUT = 10
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/53.0.2785.143 Safari/537.36 MicroMessenger/7.0.9.501 "
    "NetType/WIFI MiniProgramEnv/Windows WindowsWechat"
)
HEALTH_FIELDS = ("temperature", "healthStatus", "isCohabitFever", "isLeavePalce", "isContactNcov")
LOCATION_FIELDS = (
    "checkPlace", "contactMethod", "livingPlace", "livingPlaceDetail", "checkPlaceProvince",
    "checkPlaceCity", "checkPlaceArea",
)
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
SCRIPTS_ROOTS = (Path("/ql/data/scripts"), Path("/ql/scripts"))


class TaskError(Exception):
    """任务可记录的固定错误信息。"""


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def now():
    return datetime.now(BEIJING)


def log(message):
    print(f"[{now():%H:%M:%S}] {message}", flush=True)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise TaskError("表单配置存在重复字段")
        result[key] = value
    return result


def parse_account(line, dry_run, seen):
    open_id, delimiter, form_json = line.partition("|")
    open_id = open_id.strip()
    if not delimiter or not open_id or any(char.isspace() or not char.isprintable() for char in open_id):
        raise TaskError("账号行应按 openId|表单配置 填写")
    try:
        record = json.loads(form_json, object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        raise TaskError("表单配置解析失败，请填写单行 JSON") from None
    if not isinstance(record, dict) or not isinstance(record.get("data"), dict):
        raise TaskError("表单配置必须包含 data 对象")

    date_text = record.get("date")
    if not isinstance(date_text, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", date_text):
        raise TaskError("请按 YYYY-MM-DD 填写表单确认日期")
    try:
        form_date = date.fromisoformat(date_text)
    except ValueError:
        raise TaskError("表单确认日期无效") from None

    payload = record["data"]
    if any(not key.strip() or not isinstance(value, str) for key, value in payload.items()):
        raise TaskError("表单字段名须非空，所有字段值须为字符串")
    if any(not payload.get(key, "").strip() for key in HEALTH_FIELDS):
        raise TaskError("表单缺少当日体温、健康状态、同住人发热、离开所在地或接触情况")
    if any(not payload.get(key, "").strip() for key in LOCATION_FIELDS):
        raise TaskError("表单缺少必填的打卡地点、联系方式或居住地点")
    try:
        encoded_payload = urlencode(payload).encode("ascii")
    except UnicodeError:
        raise TaskError("表单包含无法编码的字符") from None
    if not dry_run and form_date != now().date():
        raise TaskError("表单确认日期必须与当前北京时间的日期一致")
    if open_id in seen:
        raise TaskError("账号凭据重复，每个账号每轮仅处理一次")
    seen.add(open_id)
    return open_id, form_date, encoded_payload


def request(opener, req, check_response):
    try:
        with opener.open(req, timeout=TIMEOUT) as response:
            if response.status != 200:
                raise TaskError(f"HTTP 状态 {response.status}，无法确认请求成功")
            return check_response(response)
    except HTTPError as error:
        error.close()
        raise TaskError(f"HTTP 状态 {error.code}，无法确认请求成功") from None
    except TimeoutError:
        raise TaskError("请求超时，无法确认完成") from None
    except URLError as error:
        if isinstance(error.reason, TimeoutError):
            raise TaskError("请求超时，无法确认完成") from None
        raise TaskError("网络连接失败，无法确认完成") from None
    except (HTTPException, OSError, ValueError):
        raise TaskError("HTTP 请求未正常完成") from None


def get_session(open_id):
    query = urlencode({"openId": open_id, "latitude": "", "longitude": ""})
    jar = CookieJar()
    opener = build_opener(NoRedirects(), HTTPCookieProcessor(jar))
    request(opener, Request(f"{ENDPOINT}?{query}"), lambda response: None)
    sessions = {cookie.value for cookie in jar if cookie.name == "JSESSIONID" and cookie.value}
    if len(sessions) != 1:
        raise TaskError("会话响应缺少唯一有效的会话标识，请核对账号配置")
    return sessions.pop()


def check_submission(response):
    # 定长响应必须实际为空，声明非零长度的连接中断无法确认结果。
    if (response.length is not None and response.length > 0) or response.read(1):
        raise TaskError("提交响应未满足上游成功条件，请在官方页面核对打卡结果")
    return True


def submit(session, form_date, encoded_payload):
    if form_date != now().date():
        raise TaskError("表单确认日期已过期，请核对当天信息")
    req = Request(
        f"{ENDPOINT}/submit",
        data=encoded_payload,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": USER_AGENT,
            "Cookie": f"JSESSIONID={session}",
        },
        method="POST",
    )
    # 上游以空响应表示打卡完成，同时要求 HTTP 200 并拒绝跳转。
    return request(build_opener(NoRedirects()), req, check_submission)


def empty_counts():
    return {"success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0}


def describe_counts(counts):
    return (
        f"阶段总数 {sum(counts.values())}，成功 {counts['success']}，"
        f"已完成 {counts['alreadyComplete']}，跳过 {counts['skipped']}，失败 {counts['failed']}"
    )


def stage(counts, number, label, action=None, skip_reason=""):
    started = monotonic()
    log(f"  [{number}/3] {label} · 开始")
    status, message, value = "skipped", f"⏭️ {skip_reason}", None
    if action is not None:
        try:
            value = action()
            status, message = "success", "✅ 通过"
        except TaskError as error:
            status, message = "failed", f"❌ {error}"
    counts[status] += 1
    log(f"  [{number}/3] {label} · {message} · 耗时 {monotonic() - started:.2f} 秒")
    return value


def run_account(number, line, dry_run, seen):
    started = monotonic()
    counts = empty_counts()
    log(f"──────── 账号 {number} ────────")
    label = "核对表单格式（预演）" if dry_run else "核对当日表单"
    account = stage(counts, 1, label, lambda: parse_account(line, dry_run, seen))
    session_action = None
    if account is not None and not dry_run:
        session_action = lambda: get_session(account[0])
    session = stage(
        counts, 2, "获取校趣多会话", session_action,
        "账号配置无效" if account is None else "离线预演",
    )
    submit_action = None
    if session is not None:
        submit_action = lambda: submit(session, account[1], account[2])
    done = stage(
        counts, 3, "提交健康打卡", submit_action,
        "离线预演" if dry_run and account is not None else "未通过前置阶段",
    )
    success = account is not None and (dry_run or done is True)
    icon = "✅" if success else "❌"
    log(f"账号 {number} {icon} · {describe_counts(counts)}，耗时 {monotonic() - started:.2f} 秒")
    return success, account is None, counts


def notification_selected():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in DISABLED:
        return False
    if switch != "auto" and switch not in ENABLED:
        raise TaskError("全局通知开关无效")
    raw_selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if raw_selectors is None:
        return True
    script = Path(__file__).resolve()
    names = {CATALOG_ID, script.name}
    for root in SCRIPTS_ROOTS:
        try:
            names.add(script.relative_to(root.resolve()).as_posix())
        except ValueError:
            continue
    selectors = re.split(r"[,;\s]+", raw_selectors.strip())
    return any(selector in names or fnmatchcase(script.name, selector) for selector in selectors)


def find_notifier():
    api = globals().get("QLAPI", getattr(builtins, "QLAPI", None))
    system_notify = getattr(api, "systemNotify", None)
    if callable(system_notify):
        return lambda title, body: system_notify({"title": title, "content": body})

    try:
        from notify import send
    except ImportError:
        send = None
    if callable(send):
        return send

    roots = list(SCRIPTS_ROOTS)
    custom_root = os.getenv("QINGLONG_NOTIFY_DIR")
    if custom_root:
        roots.insert(0, Path(custom_root))
    for root in roots:
        path = root / "notify.py"
        if not path.is_file():
            continue
        spec = importlib.util.spec_from_file_location("_qinglong_notification", path)
        if spec is None or spec.loader is None:
            continue
        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
        except ImportError:
            continue
        send = getattr(module, "send", None)
        if callable(send):
            return send
    return None


def notify_result(body, dry_run):
    try:
        if not notification_selected():
            return "⏭️ 已关闭或未匹配通知清单"
        if dry_run:
            return "⏭️ 已生成脱敏通知摘要，离线预演未调用通知渠道"
        # 青龙通知模块有自己的日志，任务只打印固定的通知状态。
        with open(os.devnull, "w", encoding="utf-8") as sink:
            with redirect_stdout(sink), redirect_stderr(sink):
                send = find_notifier()
                if send is None:
                    return "⚠️ 青龙通知渠道不可用"
                if send(NAME, body) is False:
                    return "⚠️ 青龙通知调用失败"
        return "✅ 已调用青龙通知渠道"
    except TaskError as error:
        return f"⚠️ {error}"
    except (Exception, SystemExit):
        return "⚠️ 青龙通知调用失败"


def main():
    started = monotonic()
    start_time = now()
    dry_setting = os.getenv(DRY_RUN_ENV, "0").strip().lower()
    dry_run = dry_setting in ENABLED
    valid_mode = dry_run or dry_setting in DISABLED
    mode = "dry-run" if dry_run else "live" if valid_mode else "invalid"
    lines = [line for line in os.getenv(ACCOUNTS_ENV, "").split("\n") if line.strip()]
    submit_enabled = os.getenv(SUBMIT_ENV, "0").strip().lower() in ENABLED
    mode_text = {"dry-run": "离线预演", "live": "正式打卡", "invalid": "配置无效"}[mode]

    log(f"════════ {NAME} ════════")
    log(f"开始时间 {start_time.isoformat(timespec='seconds')}（北京时间）")
    log(f"运行模式 {mode_text}，账号总数 {len(lines)}")
    success_count = config_failures = 0
    counts = empty_counts()
    seen = set()
    config_error = None
    if not valid_mode:
        config_error = f"{DRY_RUN_ENV} 的开关值无效，已停止处理"
    elif not lines:
        config_error = f"未配置 {ACCOUNTS_ENV}，请每行填写一个账号"
    elif not dry_run and not submit_enabled:
        config_error = f"健康表单提交默认关闭，核对当日表单后请设置 {SUBMIT_ENV}=1"

    if config_error:
        log(f"❌ {config_error}")
    else:
        for number, line in enumerate(lines, start=1):
            success, invalid_config, account_counts = run_account(number, line, dry_run, seen)
            success_count += int(success)
            config_failures += int(invalid_config)
            for key in counts:
                counts[key] += account_counts[key]

    failures = len(lines) - success_count
    if config_error or config_failures == len(lines):
        status, status_text, code = "configuration-error", "配置错误", 2
    elif failures and success_count:
        status, status_text, code = "partial-failure", "部分账号失败", 1
    elif failures:
        status, status_text, code = "failure", "全部账号失败", 1
    else:
        status, status_text, code = "success", "离线预演通过" if dry_run else "全部账号打卡成功", 0

    account_summary = f"账号总数 {len(lines)}，成功 {success_count}，失败 {failures}"
    notice = notify_result(f"{status_text}。{account_summary}。", mode != "live")
    finish_time = now()
    elapsed = round(monotonic() - started, 2)
    log("──────── 全部任务统计 ────────")
    log(account_summary)
    log(describe_counts(counts))
    log(f"通知状态：{notice}")
    log(f"结束时间 {finish_time.isoformat(timespec='seconds')}（北京时间），总耗时 {elapsed:.2f} 秒")
    log(f"最终状态：{status_text}")
    summary = {
        "mode": mode, "status": status, "total": len(lines), "success": success_count,
        "failed": failures, "stages": {"total": sum(counts.values()), **counts},
        "startedAt": start_time.isoformat(timespec="seconds"),
        "finishedAt": finish_time.isoformat(timespec="seconds"),
        "elapsedSeconds": elapsed, "notification": notice,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
