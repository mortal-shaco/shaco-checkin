#!/usr/bin/env python3
# name: 我在校园日检日报
# cron: 32 8,12,20 * * *
# qinglong-notification-tasks: 查询日报时段,提交日检日报
# SPDX-License-Identifier: Apache-2.0
# 改编自 IraCyoee/Actions-WoZaiXiaoYuanPuncher 的 wzxy-dailyreport.py。
# https://github.com/IraCyoee/Actions-WoZaiXiaoYuanPuncher/blob/0ab6bce1bc5f47a1080e7a9e746faf6500b7052a/wzxy-dailyreport.py

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import asyncio
import builtins
import fnmatch
import hashlib
import importlib
import importlib.util
import inspect
import json
import os
import re
import time
import unicodedata
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


TITLE = "我在校园日检日报"
CATALOG_ID = "9a595861337799b9"
QUERY = "查询日报时段"
SUBMIT = "提交日检日报"
TASKS = (QUERY, SUBMIT)
STATUS_LABELS = {
    "success": "✅ 成功",
    "already_complete": "☑️ 已完成",
    "skipped": "⏭️ 跳过",
    "failed": "❌ 失败",
}
ON = {"1", "true", "yes", "on"}
OFF = {"0", "false", "no", "off"}

LOGIN_URL = "https://gw.wozaixiaoyuan.com/basicinfo/mobile/login/username"
LIST_URL = "https://student.wozaixiaoyuan.com/heat/getTodayHeatList.json"
SAVE_URL = "https://student.wozaixiaoyuan.com/heat/save.json"
JSON_TYPE = "application/json;charset=UTF-8"
USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 "
    "MicroMessenger/8.0.13(0x18000d32) NetType/WIFI Language/zh_CN miniProgram"
)
REPORT_FIELDS = {
    "answers": "WZXY_ANSWERS",
    "temperature": "WZXY_TEMPERATURE",
    "latitude": "WZXY_LATITUDE",
    "longitude": "WZXY_LONGITUDE",
    "country": "WZXY_COUNTRY",
    "city": "WZXY_CITY",
    "district": "WZXY_DISTRICT",
    "province": "WZXY_PROVINCE",
    "township": "WZXY_TOWNSHIP",
    "street": "WZXY_STREET",
    "areacode": "WZXY_AREACODE",
    "citycode": "WZXY_CITYCODE",
}


class TaskError(Exception):
    """可安全写入日志的中文错误。"""


class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


@contextmanager
def stage(index, number, name):
    start = time.monotonic()
    log(f"账号 {index} · 阶段 {number} · {name}")
    try:
        yield
    finally:
        log(f"账号 {index} · 阶段 {number} 耗时 {time.monotonic() - start:.2f} 秒")


def read_accounts():
    configured = os.environ.get("WZXY_ACCOUNTS", "")
    lines = [line for line in configured.replace("\r\n", "\n").split("\n") if line.strip()]
    if lines:
        return [(username, password) for username, _, password in
                (line.partition("|") for line in lines)]
    username = os.environ.get("WZXY_USERNAME", "")
    password = os.environ.get("WZXY_PASSWORD", "")
    return [(username, password)] if username or password else []


def validate_credentials(credentials):
    if not all(value.strip() for value in credentials):
        raise TaskError("缺少账号或密码，请检查账号行是否使用竖线分隔。")
    if any(any(ord(char) < 32 or ord(char) == 127 for char in value) for value in credentials):
        raise TaskError("账号行含控制字符，请检查配置。")


def decimal_field(value, name):
    if not re.fullmatch(r"[+-]?[0-9]{1,16}(?:\.[0-9]{1,16})?", value):
        raise TaskError(f"{name} 需要填写实际测得的单个十进制数值。")
    return Decimal(value)


def read_report(index, account_count, allow_empty=False):
    fields = {}
    for field, name in REPORT_FIELDS.items():
        raw = os.environ.get(name)
        if raw is None:
            continue
        values = raw.replace("\r\n", "\n").split("\n")
        if len(values) == account_count + 1 and values[-1] == "":
            values.pop()
        if len(values) != account_count:
            raise TaskError(f"{name} 的行数必须与账号数一致。")
        fields[field] = values[index - 1].strip()
    if allow_empty and not any(fields.values()):
        return None

    required_values = {"answers", "temperature", "latitude", "longitude", "country", "province", "city"}
    missing = [
        name for field, name in REPORT_FIELDS.items()
        if field not in fields or (field in required_values and not fields[field])
    ]
    if missing:
        raise TaskError("缺少本次真实填报资料，请检查 " + "、".join(missing) + "。")
    try:
        answers = json.loads(fields["answers"])
    except (ValueError, RecursionError):
        raise TaskError("WZXY_ANSWERS 需要填写真实选项编码组成的 JSON 字符串数组。") from None
    if not isinstance(answers, list) or not answers or not all(
        isinstance(answer, str) and answer.strip() for answer in answers
    ):
        raise TaskError("WZXY_ANSWERS 需要填写真实选项编码组成的非空 JSON 字符串数组。")
    if decimal_field(fields["temperature"], "WZXY_TEMPERATURE") <= 0:
        raise TaskError("WZXY_TEMPERATURE 需要填写实际测得的摄氏体温。")
    for field, limit in (("latitude", 90), ("longitude", 180)):
        if abs(decimal_field(fields[field], REPORT_FIELDS[field])) > limit:
            raise TaskError(f"{REPORT_FIELDS[field]} 超出经纬度范围。")
    fields["answers"] = json.dumps(answers, ensure_ascii=False, separators=(",", ":"))
    try:
        urlencode(fields)
    except UnicodeError:
        raise TaskError("填报资料含无法编码的字符，请检查配置。") from None
    return fields


def response_code(response):
    code = response.get("code")
    if type(code) is not int or not -999999 <= code <= 999999:
        raise TaskError("接口缺少有效的业务码。")
    return code


def report_body(fields, sequence):
    timestamp = round(time.time() * 1000)
    signature = hashlib.sha256(f"{fields['province']}_{timestamp}_{fields['city']}".encode()).hexdigest()
    return urlencode({
        **fields,
        "seq": str(sequence),
        "myArea": "",
        "userId": "",
        "timestampHeader": timestamp,
        "signatureHeader": signature,
    }).encode("ascii")


def active_slots(response):
    records = response.get("data")
    if not isinstance(records, list):
        raise TaskError("接口缺少有效的时段列表。")

    def slot_number(record, field):
        value = record.get(field)
        if type(value) is int and 0 <= value <= 999999:
            return value
        if isinstance(value, str) and re.fullmatch(r"[0-9]{1,6}", value):
            return int(value)
        raise TaskError("接口返回了无法识别的时段字段。")

    slots = {}
    for record in records:
        if not isinstance(record, dict):
            raise TaskError("接口返回了无法识别的时段记录。")
        if slot_number(record, "state") != 1:
            continue
        sequence, status = slot_number(record, "seq"), slot_number(record, "type")
        if sequence in slots or status not in (0, 1):
            raise TaskError("接口返回了重复时段或未知的提交状态。")
        slots[sequence] = status
    return slots


class CampusClient:
    def __init__(self, index, credentials):
        self.index = index
        self.username, self.password = credentials
        self.session = None
        self.identity = None
        self.opener = build_opener(ProxyHandler({}), RejectRedirects())

    def post(self, url, body=b"{}", content_type=JSON_TYPE, use_session=False):
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-us,en",
            "Accept-Encoding": "identity",
            "Content-Type": content_type,
        }
        if use_session:
            headers["JWSESSION"] = self.session
        try:
            request = Request(url, data=body, headers=headers, method="POST")
            with self.opener.open(request, timeout=12) as response:
                response_headers = response.headers
                body = response.read(1048577)
        except HTTPError as error:
            error.close()
            raise TaskError(f"HTTP 请求失败（状态 {error.code}）。") from None
        except (TimeoutError, URLError, OSError):
            raise TaskError("网络请求失败或超时。") from None
        except (UnicodeError, ValueError):
            raise TaskError("请求配置或响应编码无效。") from None
        if len(body) > 1048576:
            raise TaskError("响应超过大小限制。")
        try:
            payload = json.loads(body)
        except (ValueError, RecursionError):
            raise TaskError("接口返回的内容无法解析。") from None
        if not isinstance(payload, dict):
            raise TaskError("接口响应结构无效。")
        return payload, response_headers

    def show_identity(self, payload):
        if self.identity is not None:
            return
        for record in (payload.get("data"), payload):
            if not isinstance(record, dict):
                continue
            for key in ("nickname", "nickName", "displayName", "display_name",
                        "username", "userName", "publicUid", "publicUID", "public_uid"):
                value = record.get(key)
                if type(value) is int and key.startswith("public"):
                    value = str(value)
                if not isinstance(value, str) or not value.strip() or len(value) > 128:
                    continue
                if any(unicodedata.category(char) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for char in value):
                    continue
                if re.search(r"(?<!\d)(?:\+?86[ -]?)?1[3-9](?:[ -]?\d){9}(?!\d)", value):
                    continue
                if value.casefold() == self.username.casefold():
                    continue
                secret_values = (self.password, self.session)
                if any(secret and (secret == value or (len(secret) >= 6 and secret in value))
                       for secret in secret_values):
                    continue
                self.identity = value
                log(f"账号 {self.index} · 官方身份 {value}")
                return

    def login(self):
        query = urlencode({"username": self.username, "password": self.password})
        payload, headers = self.post(f"{LOGIN_URL}?{query}")
        code = response_code(payload)
        if code != 0:
            raise TaskError(f"登录被拒绝（业务码 {code}），请检查账号配置。")
        session = headers.get("JWSESSION")
        if not session or not re.fullmatch(r"[!-~]+", session):
            raise TaskError("登录响应缺少有效会话。")
        self.session = session
        log(f"账号 {self.index} · ✅ 登录成功，已取得会话。")
        self.show_identity(payload)

    def list_slots(self):
        payload, _ = self.post(LIST_URL, use_session=True)
        code = response_code(payload)
        if code == -10:
            log(f"账号 {self.index} · ⚠️ 会话已失效，重新登录后再查询一次。")
            self.login()
            payload, _ = self.post(LIST_URL, use_session=True)
            code = response_code(payload)
        if code != 0:
            raise TaskError(f"查询被拒绝（业务码 {code}）。")
        self.show_identity(payload)
        return active_slots(payload)

    def submit(self, fields, sequence):
        payload, _ = self.post(
            SAVE_URL, report_body(fields, sequence),
            content_type="application/x-www-form-urlencoded", use_session=True,
        )
        code = response_code(payload)
        if code != 0:
            raise TaskError(f"服务端未确认提交（业务码 {code}）。")
        self.show_identity(payload)


def record(results, index, task, status, message):
    results[task].append({"status": status, "result": message})
    log(f"账号 {index} · {task} · {STATUS_LABELS[status]} · {message}")


def run_account(index, credentials, account_count, dry_run):
    started = time.monotonic()
    results = {task: [] for task in TASKS}
    client = None
    validation_error = None
    with stage(index, 1, "校验账号与登录"):
        try:
            validate_credentials(credentials)
            if dry_run:
                fields = read_report(index, account_count, allow_empty=True)
                if fields is not None:
                    report_body(fields, 1)
                log(f"账号 {index} · ✅ 账号格式与已配置的填报资料通过本地校验。")
            else:
                client = CampusClient(index, credentials)
                client.login()
        except TaskError as error:
            validation_error = str(error)
        except Exception:
            validation_error = "执行账号校验或登录时发生异常。"
        if validation_error:
            log(f"账号 {index} · ❌ {validation_error}")

    slots = {}
    with stage(index, 2, QUERY):
        if validation_error:
            record(results, index, QUERY, "failed", validation_error)
        elif dry_run:
            record(results, index, QUERY, "skipped", "离线预演跳过联网查询。")
        else:
            try:
                slots = client.list_slots()
            except TaskError as error:
                record(results, index, QUERY, "failed", str(error))
            except Exception:
                record(results, index, QUERY, "failed", "执行查询时发生异常。")
            else:
                complete = sum(slots.values())
                record(results, index, QUERY, "success",
                       f"开放时段 {len(slots)} 个，已提交 {complete} 个，待提交 {len(slots) - complete} 个。")

    with stage(index, 3, SUBMIT):
        if results[QUERY][0]["status"] == "failed":
            record(results, index, SUBMIT, "skipped", "查询前置条件未通过。")
        elif dry_run:
            record(results, index, SUBMIT, "skipped", "离线预演跳过实际提交。")
        elif not slots:
            record(results, index, SUBMIT, "skipped", "当前没有开放时段。")
        else:
            submit_slots(index, results, client, slots, account_count)

    counts = count_status(event["status"] for events in results.values() for event in events)
    if counts["failed"]:
        status = "failed"
    elif any(event["status"] == "success" for event in results[SUBMIT]):
        status = "success"
    elif counts["already_complete"]:
        status = "already_complete"
    else:
        status = "skipped"
    event_total = sum(counts.values())
    log(f"账号 {index} · 结果 {STATUS_LABELS[status]} · 子任务 {event_total} 项 · "
        f"{format_counts(counts)} · 耗时 {time.monotonic() - started:.2f} 秒")
    return {"account": index, "status": status, "tasks": results}


def submit_slots(index, results, client, slots, account_count):
    fields = None
    report_error = None
    if 0 in slots.values():
        try:
            fields = read_report(index, account_count)
        except TaskError as error:
            report_error = str(error)
        except Exception:
            report_error = "读取填报资料时发生异常。"

    for sequence, state in slots.items():
        name = {1: "早间", 2: "午间", 3: "晚间"}.get(sequence, f"时段 {sequence}")
        if state == 1:
            record(results, index, SUBMIT, "already_complete", f"{name}已提交。")
        elif report_error:
            record(results, index, SUBMIT, "failed", f"{name}未提交。{report_error}")
        else:
            try:
                client.submit(fields, sequence)
            except TaskError as error:
                record(results, index, SUBMIT, "failed", f"{name} · {error}")
            except Exception:
                record(results, index, SUBMIT, "failed", f"{name}提交结果无法确认。")
            else:
                record(results, index, SUBMIT, "success", f"{name}提交获服务端确认。")


def count_status(statuses):
    counts = dict.fromkeys(STATUS_LABELS, 0)
    for status in statuses:
        counts[status] += 1
    return counts


def format_counts(counts):
    return (f"成功 {counts['success']}，已完成 {counts['already_complete']}，"
            f"跳过 {counts['skipped']}，失败 {counts['failed']}")


def notify_enabled():
    mode = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode != "auto" and mode not in ON:
        return False
    selectors = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is None:
        return mode in ON
    path = Path(__file__).resolve()
    names = {CATALOG_ID, path.name}
    for offset, part in enumerate(path.parts):
        if part == "scripts" and offset + 1 < len(path.parts):
            names.add(Path(*path.parts[offset + 1:]).as_posix())
    return any(
        fnmatch.fnmatchcase(name, selector)
        for selector in re.split(r"[,;\s]+", selectors.strip())
        for name in names
        if selector
    )


def panel_api_sender():
    for api in (globals().get("QLAPI"), getattr(builtins, "QLAPI", None)):
        sender = getattr(api, "systemNotify", None)
        if callable(sender):
            return sender
    try:
        api = importlib.import_module("QLAPI")
    except ImportError:
        return None
    sender = getattr(api, "systemNotify", None)
    return sender if callable(sender) else None


def panel_file_sender():
    try:
        module = importlib.import_module("notify")
    except ImportError:
        pass
    else:
        sender = getattr(module, "send", None)
        if callable(sender):
            return sender

    custom = os.environ.get("QINGLONG_NOTIFY_DIR")
    directories = [custom] if custom else []
    directories.extend(("/ql/data/scripts", "/ql/scripts"))
    for directory in directories:
        path = Path(directory) / "notify.py"
        if path.is_file() and path.resolve() != Path(__file__).resolve():
            spec = importlib.util.spec_from_file_location("qinglong_panel_notify", path)
            module = importlib.util.module_from_spec(spec)
            try:
                spec.loader.exec_module(module)
            except ImportError:
                continue
            sender = getattr(module, "send", None)
            if callable(sender):
                return sender
    return None


def send_notification(dry_run, body):
    if dry_run:
        return "离线预演，未发送"
    try:
        if not notify_enabled():
            return "未启用"
        with open(os.devnull, "w", encoding="utf-8") as muted, redirect_stdout(muted), redirect_stderr(muted):
            sender = panel_api_sender() or panel_file_sender()
            if sender is None:
                return "⚠️ 面板通知接口不可用"
            result = sender(TITLE, body)
            if inspect.isawaitable(result):
                result = asyncio.run(result)
            if result is False:
                return "⚠️ 面板通知发送失败"
    except (Exception, SystemExit):
        return "⚠️ 面板通知发送失败"
    return "已调用面板通知"


def main():
    started = time.monotonic()
    start_time = datetime.now().astimezone()
    mode = os.environ.get("WZXY_DRY_RUN", "0").strip().lower()
    dry_run = mode in ON
    accounts = read_accounts()
    print(f"================ {TITLE} ================")
    log(f"开始时间 {start_time.isoformat(timespec='seconds')} · "
        f"运行模式 {'离线预演' if dry_run else '正式运行' if mode in OFF else '配置无效'} · 账号 {len(accounts)} 个")

    config_error = None
    if mode not in ON | OFF:
        config_error = "WZXY_DRY_RUN 的开关值无效，本次运行已停止。"
    elif not accounts:
        config_error = "缺少 WZXY_ACCOUNTS 或旧版账号密码配置。"

    if config_error:
        log(f"❌ {config_error}")
        results = [
            {
                "account": index,
                "status": "skipped",
                "tasks": {task: [{"status": "skipped", "result": "运行配置无效，未执行。"}]
                          for task in TASKS},
            }
            for index in range(1, len(accounts) + 1)
        ]
    else:
        results = [run_account(index, credentials, len(accounts), dry_run)
                   for index, credentials in enumerate(accounts, 1)]

    counts = count_status(account["status"] for account in results)
    task_details = {
        task: count_status(event["status"] for account in results for event in account["tasks"][task])
        for task in TASKS
    }
    verified = counts["success"] + counts["already_complete"]
    if config_error:
        status, final_text, exit_code = "configuration-error", "配置错误", 1
    elif dry_run and not counts["failed"]:
        status, final_text, exit_code = "dry-run", "断网预演通过", 0
    elif verified == len(accounts):
        status, final_text, exit_code = "success", "业务验证通过", 0
    elif verified:
        status, final_text, exit_code = "partial-failure", "部分账号业务未通过", 1
    else:
        status, final_text, exit_code = "failure", "业务未通过", 1

    lines = [f"账号总数 {len(accounts)}，{format_counts(counts)}"]
    for task, detail in task_details.items():
        lines.append(f"{task} · {format_counts(detail)}")
        for account in results:
            for event in account["tasks"][task]:
                lines.append(f"  账号 {account['account']} · {event['result']}")
    if config_error:
        lines.append(config_error)
    lines.append(f"最终状态 · {final_text}")
    body = "\n".join(lines)
    delivery = send_notification(dry_run or mode not in ON | OFF, body)
    finished_at = datetime.now().astimezone().isoformat(timespec="seconds")
    duration = round(time.monotonic() - started, 2)
    print("---------------- 任务统计 ----------------")
    print(body)
    log(f"总耗时 {duration:.2f} 秒 · 完成时间 {finished_at} · 通知 {delivery}")
    summary = {
        "status": status,
        "dry_run": dry_run,
        "total": len(accounts),
        **counts,
        "task_details": task_details,
        "account_results": results,
        "configuration_error": config_error,
        "notification_status": delivery,
        "finished_at": finished_at,
        "duration_seconds": duration,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
