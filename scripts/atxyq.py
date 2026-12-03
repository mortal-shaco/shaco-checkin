#!/usr/bin/env python3
# name: 艾特校园圈
# cron: 21 10,23 * * *
# SPDX-License-Identifier: MIT

# qinglong-http-checkin: begin
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
from dataclasses import dataclass
from datetime import datetime
from importlib import import_module, util
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import re
import subprocess
import time
from typing import Callable, Optional
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


class CheckinError(Exception):
    """A fixed diagnostic that is safe to show in logs."""


class ServiceStop(CheckinError):
    """The service sent a verification, throttling, or risk-control response."""


class AuthorizationStop(CheckinError):
    """The current account needs a fresh authorized login."""


class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, new_url):
        return None


@dataclass(frozen=True)
class Result:
    status: str
    detail: str
    identity: str = ""
    values: dict = None


@dataclass(frozen=True)
class Checkin:
    title: str
    catalog_id: str
    credential_name: str
    dry_run_name: str
    phases: tuple
    timeout: float = 15
    timeout_name: str = ""
    maximum_timeout: int = 60
    credential_alias: str = ""
    cookie: bool = False
    fail_invalid_configuration: bool = False
    account_labels_name: str = ""
    normalize_account: Optional[Callable] = None
    continue_after_failure: bool = False


@dataclass(frozen=True)
class Credential:
    value: str
    label: str = ""
    error: str = ""


ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌"}
STATUS_LABELS = {"success": "成功", "already": "已完成", "skipped": "跳过", "failed": "失败"}
ENABLED = {"1", "true", "on", "yes"}
DISABLED = {"", "0", "false", "off", "no"}
BLOCKED = re.compile(r"验证码|人机验证|安全验证|风险控制|操作频繁|请求频繁|请求过多|稍后再试|captcha|too many requests", re.I)


def safe_text(value, credential):
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        return ""
    value = str(value)
    secrets = {credential}
    secrets.update(part.partition("=")[2].strip() for part in credential.split(";") if "=" in part)
    for secret in sorted(secrets - {""}, key=len, reverse=True):
        value = value.replace(secret, "[凭据已隐藏]")
    value = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", "[联系方式已隐藏]", value)
    value = re.sub(r"(?:cookie|token|password|authorization|session|deviceid)\s*[:=]\s*\S+", "[凭据已隐藏]", value, flags=re.I)
    return " ".join("".join(ch if ch.isprintable() else " " for ch in value).split())[:100]


def check_service_message(message):
    if BLOCKED.search(message):
        raise ServiceStop("服务要求验证、限流或限制操作，已停止，请在浏览器检查账号状态")


def read_reply(url, timeout, *, headers, method="GET", max_bytes=65_536, post_data=None):
    body = post_data if isinstance(post_data, bytes) else (b"" if method == "POST" else None)
    request = Request(url, data=body, headers=headers, method=method)
    try:
        with build_opener(RejectRedirects()).open(request, timeout=timeout) as reply:
            raw = reply.read(max_bytes + 1)
            encoding = reply.headers.get_content_charset() or "utf-8"
    except HTTPError as error:
        if error.code in {403, 429, 503}:
            raise ServiceStop(f"服务拒绝访问或要求稍后重试（HTTP {error.code}）") from None
        if 300 <= error.code < 400 or error.code == 401:
            raise AuthorizationStop("会话未获授权，请在浏览器重新登录") from None
        raise CheckinError(f"请求失败（HTTP {error.code}）") from None
    except (URLError, TimeoutError, OSError, ValueError):
        raise CheckinError("网络请求失败或超时") from None
    if len(raw) > max_bytes:
        raise CheckinError("响应过大，已停止读取")
    try:
        return raw.decode(encoding).strip()
    except (LookupError, UnicodeError):
        raise CheckinError("响应编码无法识别") from None


def json_reply(url, timeout, **request):
    raw = read_reply(url, timeout, **request)
    try:
        payload = json.loads(raw.lstrip("\ufeff"))
    except ValueError:
        check_service_message(raw)
        raise CheckinError("服务未返回预期的 JSON，请检查会话状态") from None
    if not isinstance(payload, dict):
        raise CheckinError("服务返回了未知响应结构")
    return payload


def notify_checkin(title, body, dry_run):
    if dry_run:
        return "dry-run"
    if os.getenv("QINGLONG_NOTIFY", "0").strip().lower() not in ENABLED:
        return "disabled"
    roots = []
    if directory := os.getenv("QINGLONG_NOTIFY_DIR"):
        roots.append(Path(directory))
    roots.extend(Path(path) for path in ("/ql/data/scripts", "/ql/scripts", "/ql/data/config"))
    installed = False
    for root in roots:
        path = root / "notify.py"
        if not path.is_file():
            continue
        installed = True
        try:
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                spec = util.spec_from_file_location("_checkin_local_notify", path)
                notifier = util.module_from_spec(spec)
                spec.loader.exec_module(notifier)
                if notifier.send(title, body) is not False:
                    return "sent"
        except Exception:
            continue
    try:
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            notifier = import_module("notify")
            installed = True
            if notifier.send(title, body) is not False:
                return "sent"
    except ModuleNotFoundError:
        pass
    except Exception:
        installed = True
    for root in roots:
        path = root / "sendNotify.js"
        if not path.is_file():
            continue
        installed = True
        code = "async function send() { const [module, title, body] = process.argv.slice(1); return await require(module).sendNotify(title, body); } send().then(x => { if (x === false) process.exitCode = 1; }).catch(() => { process.exitCode = 1; });"
        try:
            result = subprocess.run(["node", "-e", code, str(path.resolve()), title, body], timeout=30,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            if result.returncode == 0:
                return "sent"
        except (OSError, subprocess.TimeoutExpired):
            continue
    return "failed" if installed else "unavailable"


def stamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def log(message):
    clock = datetime.now().strftime("%H:%M:%S")
    for line in message.splitlines():
        print(f"[{clock}] {line}", flush=True)


def counts(results):
    return {status: sum(item["status"] == status for item in results) for status in ICONS}


def describe(statistics):
    return "\n".join(f"{ICONS[status]} {label}：{statistics[status]}" for status, label in STATUS_LABELS.items())


def log_account_progress(completed, total):
    log(f"📊 账号进度：{completed}/{total} ({completed / total:.1%})")


def credentials(task):
    primary = [line.strip() for line in os.getenv(task.credential_name, "").splitlines() if line.strip()]
    alias = []
    if task.credential_alias:
        alias = [line.strip() for line in os.getenv(task.credential_alias, "").splitlines() if line.strip()]
    labels = os.getenv(task.account_labels_name, "").splitlines() if task.account_labels_name else []
    values = {}
    for index, raw in enumerate(primary + alias):
        key = raw
        label = safe_text(labels[index], raw) if index < len(labels) else ""
        problem = ""
        try:
            if task.normalize_account:
                key, raw = task.normalize_account(raw)
            elif task.cookie:
                raw = re.sub(r"^cookie\s*:\s*", "", raw, flags=re.I)
                pairs = [part.strip().partition("=") for part in raw.split(";") if part.strip()]
                if not pairs or any(not re.fullmatch(r"[!#$%&'*+.^_`|~a-zA-Z0-9-]+", name.strip()) or not sep
                                    for name, sep, _ in pairs):
                    raise CheckinError(f"{task.credential_name} 需要每行一个完整 Cookie")
                names = [name.strip() for name, _, _ in pairs]
                normalized = tuple((name.strip(), value.strip()) for name, _, value in pairs)
                key = tuple(sorted(normalized)) if len(names) == len(set(names)) else normalized
            if any(ord(char) < 32 or ord(char) == 127 or (task.cookie and ord(char) > 255) for char in raw):
                raise CheckinError(f"{task.credential_name} 含有无效字符")
        except CheckinError as error:
            if task.fail_invalid_configuration:
                raise
            problem = str(error)
        values.setdefault(key, Credential(raw, label, problem))
    if not values:
        raise CheckinError(f"缺少 {task.credential_name}，每个非空行填写一个账号")
    return list(values.values())


def run_checkin(task, legacy_summary, *, send_notice=None, prepare=None, stagger=None, configuration_exit=1):
    start_time, started = stamp(), time.monotonic()
    dry_run_value = os.getenv(task.dry_run_name, "0").strip().lower()
    dry_run = dry_run_value not in DISABLED
    log(f"==== {task.title} 开始 ====")
    log(f"🕐 开始时间：{datetime.fromisoformat(start_time):%Y-%m-%d %H:%M:%S}")
    log(f"🎯 运行模式：{'断网预演' if dry_run else '正式执行'}")
    config_error = ""
    planned_accounts = 0
    phase_start = time.monotonic()
    try:
        if dry_run_value not in ENABLED | DISABLED:
            raise CheckinError(f"{task.dry_run_name} 须填写 1 或 0")
        accounts = credentials(task)
        planned_accounts = len(accounts)
        if prepare:
            prepare()
        timeout = task.timeout
        if task.timeout_name and (raw_timeout := os.getenv(task.timeout_name)):
            try:
                timeout = float(raw_timeout)
            except ValueError:
                raise CheckinError(f"{task.timeout_name} 须填写秒数") from None
            if not 5 <= timeout <= task.maximum_timeout:
                raise CheckinError(f"{task.timeout_name} 须在 5 至 {task.maximum_timeout} 秒之间")
        log(f"✅ [1/1] 检查账号配置 · 账号数量：{len(accounts)} · {time.monotonic() - phase_start:.2f} 秒")
    except CheckinError as error:
        accounts, config_error = [], str(error)
        log(f"❌ [1/1] 检查账号配置 · {config_error} · {time.monotonic() - phase_start:.2f} 秒")

    schedule = [(0, index, credential) for index, credential in enumerate(accounts, 1)]
    if stagger and not dry_run:
        schedule = sorted(((stagger(), index, credential) for _, index, credential in schedule), key=lambda row: row[0])
    history = []
    service_stopped = False
    phase_total = len(task.phases)
    for delay, number, credential in schedule:
        alias = f" · {credential.label}" if credential.label else ""
        log(f"==== 账号 {number}/{len(accounts)} 开始{alias} ====")
        account_start = time.monotonic()
        outcomes = []
        blocked = "服务已停止后续请求" if service_stopped else ""
        identity = credential.label or f"账号{number}"
        waiting = delay - (time.monotonic() - started)
        if not blocked and waiting > 0:
            log(f"⏳ 账号 {number} 按错峰配置等待约 {waiting:.1f} 秒")
            time.sleep(waiting)
        for phase, (label, action) in enumerate(task.phases, 1):
            phase_start = time.monotonic()
            try:
                if blocked:
                    result = Result("skipped", blocked)
                elif credential.error:
                    raise CheckinError(credential.error)
                elif dry_run:
                    result = Result("skipped", "DRY_RUN_OK 断网预演，未发出请求")
                else:
                    result = action(credential.value, timeout)
            except CheckinError as error:
                result = Result("failed", str(error))
                service_stopped |= isinstance(error, ServiceStop)
                if credential.error or service_stopped or isinstance(error, AuthorizationStop) or not task.continue_after_failure:
                    blocked = "服务已停止后续请求" if service_stopped else "前置阶段未完成"
            except Exception:
                result = Result("failed", "执行异常，详情已隐藏")
                blocked = "前置阶段未完成"
            if result.identity:
                identity = result.identity
            elapsed = round(time.monotonic() - phase_start, 3)
            phase_data = {"task": label, "status": result.status, "detail": result.detail, "elapsedSeconds": elapsed}
            if result.values is not None:
                phase_data["values"] = result.values
            outcomes.append(phase_data)
            log(f"{ICONS[result.status]} [{phase}/{phase_total}] {label} · {result.detail} · {elapsed:.3f} 秒")
        statistics = counts(outcomes)
        if statistics["failed"]:
            status = "failed"
        elif statistics["skipped"] == len(outcomes):
            status = "skipped"
        elif any(outcome["status"] == "already" for outcome in outcomes):
            status = "already"
        else:
            status = "success"
        elapsed = round(time.monotonic() - account_start, 3)
        history.append({"account": number, "identity": identity, "status": status, "subtasks": outcomes,
                        "elapsedSeconds": elapsed})
        log(f"📊 === 账号 {number}/{len(accounts)} 任务统计 ===")
        log(f"📋 总数：{len(outcomes)}")
        log(describe(statistics))
        log(f"{ICONS[status]} {identity} · {STATUS_LABELS[status]} · 耗时 {elapsed:.3f} 秒")
        log(f"==== 账号 {number}/{len(accounts)} 完成 ====")
        log_account_progress(len(history), len(accounts))

    task_counts = counts([outcome for row in history for outcome in row["subtasks"]])
    account_counts = counts(history)
    failed = account_counts["failed"]
    passed = account_counts["success"] + account_counts["already"] + (account_counts["skipped"] if dry_run else 0)
    status = ("configuration-error" if config_error else "partial-failure" if failed and passed
              else "failure" if failed else "dry-run" if dry_run else "success")
    exit_code = configuration_exit if config_error else int(bool(failed))
    elapsed = round(time.monotonic() - started, 3)
    finished = stamp()
    details = "\n".join(f"{ICONS[row['status']]} {row['identity']} {STATUS_LABELS[row['status']]}\n" + "\n".join(
        f"  {ICONS[item['status']]} {item['task']} {item['detail']}" for item in row["subtasks"]) for row in history)
    totals = (f"📋 任务统计 · 总数：{sum(task_counts.values())}\n{describe(task_counts)}\n"
              f"👥 账号统计 · 总数：{len(history)}\n{describe(account_counts)}")
    footer, _ = random_text(dry_run=dry_run or bool(config_error) or service_stopped, timeout=3.0)
    sender = send_notice or notify_checkin
    notice = sender(task.title, "\n".join(filter(None, [config_error, details, totals, footer])), dry_run)
    display_status = {"success": "成功", "failure": "失败", "partial-failure": "部分失败",
                      "configuration-error": "配置错误", "dry-run": "断网预演", "skipped": "跳过"}[status]
    log("=" * 60)
    log("📊 === 汇总统计 ===")
    log(totals)
    log(f"📢 通知状态：{notice}")
    log(f"⏱️ 总耗时：{elapsed:.3f} 秒")
    log(f"🕐 完成时间：{datetime.fromisoformat(finished):%Y-%m-%d %H:%M:%S}")
    log(f"🎉 最终状态：{display_status}")
    log(f"==== {task.title} 完成 ====")
    data = {"catalogId": task.catalog_id, "status": status, "dryRun": dry_run, "exitCode": exit_code,
            "configurationError": bool(config_error), "accountStatistics": account_counts,
            "taskStatistics": {"tasks": sum(task_counts.values()), **task_counts}, "notification": notice,
            "startTime": start_time, "finishTime": finished, "elapsedSeconds": elapsed,
            "accountsPlanned": planned_accounts, "accounts": history}
    data.update(legacy_summary(data))
    print("TASK_SUMMARY=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code
# qinglong-http-checkin: end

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

from contextlib import contextmanager
import sys
from urllib.parse import urlencode


TITLE = "艾特校园圈"
CATALOG = "6b6ae91490051bce"
API = "https://api.atxz.cool/api/"
MINI = "wx8f5901dc7878cbb8"
HOME = f"https://servicewechat.com/{MINI}/374/page-frame.html"


def credential(row):
    token, sep, uid = row.partition("#")
    token, uid = token.strip(), uid.strip()
    if not sep or not re.fullmatch(r"[ -~]{1,8192}",token) or not digits(uid):
        raise CheckinError("使用本人 Authorization#数字 Uid，每行一组")
    return token,uid


def digits(value):
    return str(value) if type(value) in (str,int) and re.fullmatch(r"[0-9]{1,24}",str(value)) else ""


def points(value):
    if type(value) in (int,float,str) and re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,4})?",str(value)):
        return float(value)
    raise CheckinError("官方没有返回有效积分数字")


def option(name):
    raw=os.getenv(name,"0").strip().lower()
    if raw not in ENABLED|DISABLED:
        raise CheckinError(f"{name} 须填写 1 或 0")
    return raw in ENABLED


class Campus:
    def __init__(self):
        self.schools={}
        self.tasks={}
        self.positions={}
        self.opts={}
        self.assist=None
        self.text=""
        self.img=("","")

    def prepare(self):
        for name in ("ATXYQ_POST","ATXYQ_LIKE","ATXYQ_HELP_LIKE","ATXYQ_INVITE"):
            self.opts[name]=option(name)
        remove=os.getenv("atxyqDel","0").strip()
        if not re.fullmatch(r"[+-]?[0-9]{1,8}",remove):
            raise CheckinError("atxyqDel 需填写原整数开关")
        self.opts["remove"]=int(remove)!=0
        self.img=tuple(os.getenv(name,"").strip() for name in ("ATXYQ_IMAGE_NAME","ATXYQ_IMAGE_DIR"))
        if bool(self.img[0])!=bool(self.img[1]) or any(len(value)>350 for value in self.img):
            raise CheckinError("图片文件名和目录必须提供合法的原本属本人配置")
        self.text=os.getenv("ATXYQ_LOCAL_TEXT","")
        if self.text and (not self.text.strip() or len(self.text)>280 or any(ord(x)<32 and x not in "\n\t" for x in self.text)):
            raise CheckinError("本人正文须为 1 至 280 字")
        if self.opts["ATXYQ_HELP_LIKE"] or self.opts["ATXYQ_INVITE"] or self.opts["ATXYQ_LIKE"]:
            raw=os.getenv("ATXYQ_ASSIST","")
            if not raw and self.opts["ATXYQ_LIKE"] and not (self.opts["ATXYQ_HELP_LIKE"] or self.opts["ATXYQ_INVITE"]):
                return
            try:
                target=json.loads(raw)
            except ValueError:
                raise CheckinError("需要本人选定的 ATXYQ_ASSIST 目标配置") from None
            if (not isinstance(target,dict) or not all(digits(target.get(key)) for key in ("topicId","userId","schoolId"))
                    or not isinstance(target.get("text"),str) or not target["text"]):
                raise CheckinError("需要完整的 ATXYQ_ASSIST 目标配置")
            self.assist=target

    def normalize(self,row):
        _,uid=credential(row)
        return uid,row

    def api(self,row,timeout,endpoint,*,query=None,data=None,method="GET",form=False):
        token,uid=credential(row)
        headers={"Uid":uid,"Authorization":token,"Business":"at_xyq","Packagename":MINI,"Referer":HOME,
                 "Accept":"application/json"}
        if data is not None:
            headers["Content-Type"]="application/x-www-form-urlencoded" if form else "application/json"
        url=API+endpoint+("?" + urlencode(query) if query else "")
        if data is not None:
            data=urlencode(data).encode() if form else json.dumps(data,ensure_ascii=False).encode()
        raw=read_reply(url,timeout,headers=headers,method=method,post_data=data,max_bytes=350_000)
        try:
            response=json.loads(raw)
        except ValueError:
            check_service_message(raw)
            raise CheckinError("校园圈未返回有效回执") from None
        if isinstance(response,dict):
            for key in ("message","msg","error"):
                message=response.get(key)
                if isinstance(message,str):
                    check_service_message(message)
            if str(response.get("status",response.get("code"))) in {"403","412","418","429","503"}:
                raise ServiceStop("校园圈要求验证或限制访问")
        return response

    def profile(self,row,timeout):
        _,uid=credential(row)
        response=self.api(row,timeout,"atUserInfoDetails/getUserInfo",query={"userId":uid})
        if not isinstance(response,dict) or not isinstance(response.get("userInfo"),dict) or not isinstance(response.get("nickName"),str):
            raise CheckinError("校园圈未返回可核对的账号资料")
        identity=response["userInfo"]
        official=digits(identity.get("id") or identity.get("userId"))
        if official and official!=uid:
            raise AuthorizationStop("本人会话与配置 Uid 不匹配，已暂停当前账号")
        self.positions[row]=official==uid and (response.get("isSelf") is True or identity.get("isSelf") is True)
        display=uid[:2]+"***"+uid[-2:] if len(uid)>=6 else "校园账号"
        return Result("success","已读取脱敏账号资料",display)

    def school(self,row,timeout):
        items=self.api(row,timeout,"integralSignSch/self")
        found=next((item for item in items if isinstance(item,dict) and item.get("enabled") in (True, 1, "1")
                    and digits(item.get("schId"))),None) if isinstance(items,list) else None
        if found is None:
            raise CheckinError("未确认本人学校的可用活动")
        self.schools[row]=found["schId"]
        _,uid=credential(row)
        if digits(found.get("userId") or found.get("uid"))==uid:
            self.positions[row]=True
        return Result("success","已核实本人学校签到活动")

    def task_status(self,row,timeout):
        entries=self.api(row,timeout,"integralTask/self",query={"schoolId":self.schools[row],"sort":"sort"})
        if not isinstance(entries,list):
            raise CheckinError("校园圈未提供有效任务列表")
        self.tasks[row]=[item for item in entries if isinstance(item,dict) and isinstance(item.get("integralTask"),dict)]
        return Result("success",f"读取学校活动 {len(self.tasks[row])} 项",values={"tasks":len(self.tasks[row])})

    def sign(self,row,timeout):
        receipt=self.api(row,timeout,"integralSignUser/sign")
        if not isinstance(receipt,dict) or receipt.get("message"):
            raise CheckinError("校园圈没有确认签到回执")
        running, bonus=points(receipt.get("running")),points(receipt.get("points"))
        return Result("success",f"连续签到 {running:g} 天 · 获得 {bonus:g} 分",values={"points":bonus,"days":running})

    def balance(self,row,timeout):
        return points(self.api(row,timeout,"points/self"))

    def rewards(self,row,timeout):
        confirmed=[item["integralTask"] for item in self.tasks[row] if item.get("canReceive") is True
                  and digits(item["integralTask"].get("id"))
                  and item["integralTask"].get("name") not in {"新用户奖励","发布任务","邀请有奖","集赞有奖"}]
        if not confirmed:
            return Result("skipped","没有可明确认领的已完成任务，请在小程序核对")
        done=0
        for task in confirmed:
            before=self.balance(row,timeout)
            if points(task.get("value"))<=0:
                continue
            self.api(row,timeout,"integralTask/receiveReward",method="POST",data={"taskId":task["id"]},form=True)
            after=self.balance(row,timeout)
            if after-before<points(task["value"]):
                raise CheckinError(f"已确认 {done} 项奖励，后续一个领取缺少积分增加回执")
            done+=1
        return Result("success",f"已确认 {done} 项可领任务奖励",values={"confirmed":done})

    def post(self,row,timeout):
        if not self.opts["ATXYQ_POST"]:
            return Result("skipped","未开启发布动态")
        if not self.positions.get(row):
            return Result("skipped","校园圈未明确确认本人 Uid，未提交动态")
        images=[]
        if self.img[0]:
            _,uid=credential(row)
            item=self.api(row,timeout,"ossImg/add",query={"url":self.img[0],"dir":self.img[1],"userId":uid})
            if not isinstance(item,dict) or not all(isinstance(item.get(key),str) and item[key] for key in ("url","dir")):
                raise CheckinError("已有图片未取得官方登记回执")
            images=[{"url":item["url"],"dir":item["dir"]}]
        body=self.text or random_text(timeout=3.0)[0]
        response=self.api(row,timeout,"atReleaseInfo",method="POST",data={"releaseType":1,"text":body,
            "tab":"珍惜校园时光","releaseInfoImgs":images,"schoolId":self.schools[row],"luck":False,
            "luckDrawInfo":None,"anonymous":False})
        if not isinstance(response,dict) or type(response.get("status")) is not int or response["status"]!=1 or response.get("text")!=body:
            raise CheckinError("动态发布没有明确的正文和状态回执，请在小程序核对")
        return Result("success","已发布本人选择的动态，官方回执与正文一致")

    def own_posts(self,row,timeout):
        _,uid=credential(row)
        response=self.api(row,timeout,"atReleaseInfo/userPage",query={"createBy":uid,"size":"10","page":"0","releaseType":"1"})
        if not isinstance(response,dict) or not isinstance(response.get("content"),list):
            raise CheckinError("本人帖子列表未获确认")
        return response["content"]

    def delete(self,row,timeout):
        if not self.opts["remove"]:
            return Result("skipped","未开启本人旧帖清理")
        if not self.positions.get(row):
            return Result("skipped","校园圈未明确确认本人 Uid，未删除帖子")
        _,uid=credential(row)
        count=0
        for item in self.own_posts(row,timeout)[:10]:
            author=item.get("user") if isinstance(item,dict) else None
            if not isinstance(author,dict) or digits(author.get("id"))!=uid or not digits(item.get("id")) or not isinstance(item.get("text"),str):
                continue
            self.api(row,timeout,"atReleaseTaskRider/delete",method="DELETE",data={"id":item["id"],"text":item["text"]})
            if any(isinstance(new,dict) and digits(new.get("id"))==digits(item["id"])
                   for new in self.own_posts(row,timeout)):
                raise CheckinError(f"已确认删除 {count} 篇，后续删除回执不足")
            count+=1
        return Result("success",f"已通过本人列表复核清理 {count} 篇")

    def like(self,row,timeout):
        active=self.opts["ATXYQ_LIKE"] or self.opts["ATXYQ_HELP_LIKE"]
        if not active or not self.assist:
            return Result("skipped","点赞须开启并配置本人指定的实际帖子，跳过批量往返")
        if not self.positions.get(row):
            return Result("skipped","校园圈未明确确认本人 Uid，未提交互动")
        _,uid=credential(row)
        feed=self.api(row,timeout,"atReleaseInfo/queryMiniIndex",query={
            "schoolId":self.schools[row],"sort":"createTime,desc","size":"10","page":"1","releaseType":"0","status":"0"})
        rows=feed.get("content") if isinstance(feed,dict) else None
        item=next((article for article in rows if isinstance(article,dict)
                   and digits(article.get("id"))==digits(self.assist["topicId"])),None) if isinstance(rows,list) else None
        if not item:
            return Result("skipped","在真实学校列表中未确认本人指定帖子")
        author=item.get("user")
        if not isinstance(author,dict) or digits(author.get("id"))!=digits(self.assist["userId"]) or item.get("text")!=self.assist["text"]:
            return Result("skipped","帖子作者或正文与明确目标不一致")
        state=item.get("isLike", item.get("liked"))
        if state is True:
            return Result("already","官方确认本人已给该帖点赞")
        if state is not False:
            return Result("skipped","官方未确认现有状态，已暂停切换")
        answer=self.api(row,timeout,"atReleaseInfoLike",method="POST",data={"releaseId":item["id"],
                        "user":{"id":uid},"text":item["text"],"toUser":author["id"]})
        if answer is not True:
            raise CheckinError("本次显式互动未获点赞回执，请在小程序核对")
        return Result("success","本人显式指定的互动获确认")

    def invite(self,row,timeout):
        if not self.opts["ATXYQ_INVITE"] or not self.assist:
            return Result("skipped","未开启本人邀请绑定")
        _,uid=credential(row)
        if (not self.positions.get(row) or str(self.assist["schoolId"])!=str(self.schools[row])
                or str(self.assist["userId"])==uid):
            return Result("skipped","本人或学校关系未获核对，未提交邀请绑定")
        receipt=self.api(row,timeout,"atWebInviteRecord/createInvitation",
                         query={key:self.assist[key] for key in ("schoolId","userId")})
        if not (receipt is True or isinstance(receipt,dict) and receipt.get("success") is True):
            raise CheckinError("没有获得明确邀请绑定回执")
        return Result("success","本人指定的邀请绑定已获确认")

    def final(self,row,timeout):
        value=self.balance(row,timeout)
        return Result("success",f"最新积分 {value:g}",values={"balance":value})


@contextmanager
def compatibility_env():
    previous={key:os.environ.get(key) for key in ("ATXYQ_ACCOUNTS","QINGLONG_NOTIFY")}
    old=os.getenv("atxyqs","").splitlines()
    current=(previous["ATXYQ_ACCOUNTS"] or "").splitlines()
    os.environ["ATXYQ_ACCOUNTS"]="\n".join(current+old)
    os.environ["QINGLONG_NOTIFY"]="0" if (previous["QINGLONG_NOTIFY"] or "1").strip().lower() in DISABLED else "1"
    try:
        yield
    finally:
        for key,value in previous.items():
            if value is None:
                os.environ.pop(key,None)
            else:
                os.environ[key]=value


def compatible(data):
    snapshots=[]
    for account in data["accounts"]:
        states=counts(account["subtasks"])
        snapshots.append({"account":account["account"],"total":len(account["subtasks"]),
                          "success":states["success"],"alreadyComplete":states["already"],
                          "skipped":states["skipped"],"failed":states["failed"],"seconds":account["elapsedSeconds"]})
    tallies=data["accountStatistics"]
    return {"task":TITLE,"mode":"dry-run" if data["dryRun"] else "live","accounts":data["accountsPlanned"],
            "accountRecords":data["accounts"],"results":snapshots,"success":tallies["success"]+tallies["already"],
            "failed":tallies["failed"],"durationSeconds":data["elapsedSeconds"]}


def main():
    campus=Campus()
    task=Checkin(TITLE,CATALOG,"ATXYQ_ACCOUNTS","ATXYQ_DRY_RUN",(
        ("读取本人资料",campus.profile),("核验学校活动",campus.school),("读取任务状态",campus.task_status),
        ("每日签到",campus.sign),("核验并领取明确已完成的任务",campus.rewards),
        ("清理本人旧帖",campus.delete),("发布本人动态",campus.post),("处理本人选定点赞",campus.like),
        ("办理本人邀请",campus.invite),("最新积分",campus.final)),normalize_account=campus.normalize)
    with compatibility_env():
        return run_checkin(task,compatible,prepare=campus.prepare)


if __name__=="__main__":
    sys.exit(main())
