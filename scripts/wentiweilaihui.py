#!/usr/bin/env python3
# name: 华润通文体未来荟场馆签到
# cron: 31 1 1 1 1
"""华润通文体未来荟两个登录时代的签到与积分查询。

默认用于场馆 Wechat 会话，沿用其线上调度。
原文体未来荟万象星调度改用 --legacy-wtmp，沿用其旧 Token 和 09:47。
同一账号若同时完成过两路官方登录，只给场馆模式配置签到，将旧模式设为只读。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

# qinglong-http-checkin: begin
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
    body = (b"" if post_data is None else json.dumps(post_data, ensure_ascii=False).encode("utf-8")) if method == "POST" else None
    request = Request(url, data=body, headers=headers, method=method)
    try:
        with build_opener(RejectRedirects()).open(request, timeout=timeout) as reply:
            raw = reply.read(max_bytes + 1)
            encoding = reply.headers.get_content_charset() or "utf-8"
    except HTTPError as error:
        if error.code in {403, 409, 412, 418, 423, 429, 451, 503}:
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
    text = raw.lstrip("\ufeff").lstrip()
    if text.startswith("<"):
        raise ServiceStop("服务返回页面而非业务回执，请在官方小程序核对")
    try:
        payload = json.loads(text)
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


def credentials(task, entries=None):
    if entries is None:
        primary = [line.strip() for line in os.getenv(task.credential_name, "").splitlines() if line.strip()]
        alias = []
        if task.credential_alias:
            alias = [line.strip() for line in os.getenv(task.credential_alias, "").splitlines() if line.strip()]
        entries = primary + alias
    labels = os.getenv(task.account_labels_name, "").splitlines() if task.account_labels_name else []
    values = {}
    for index, raw in enumerate(entries):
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


def run_checkin(task, legacy_summary, *, send_notice=None, prepare=None, stagger=None, configuration_exit=1,
                entries=None):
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
        accounts = credentials(task, entries)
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

from argparse import ArgumentParser
from base64 import urlsafe_b64decode
from dataclasses import replace
from fnmatch import fnmatchcase
from functools import partial
from math import isfinite
from uuid import uuid4

TITLE = '华润通文体未来荟场馆签到'
ORIGIN = 'https://wlhmobile.crland.com.cn'
APP_ID = 'wx020209beec4251e0'
PROJECT = '3a59e62a07f811f1bec0aeefcf2e061a'
RECORD = '/marketing/client/task/sign-in/record'
WRITE = '/marketing/client/task/daily/sign-in'
MEMBER = '/member/client/detail'
CREDENTIAL = 'WENTIWEILAIHUI_ACCOUNTS'
OLD_ACCOUNT = 'WTWLH_ACCOUNTS'
OLD_DRY_RUN = 'WTWLH_DRY_RUN'
DEFAULT_UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) '
              'Chrome/132.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781(0x6700143B) NetType/WIFI '
              'MiniProgramEnv/Mac MacWechat/WMPF MacWechat/3.8.7(0x13080712) '
              'UnifiedPCMacWechat(0xf264171e) XWEB/18788')


def member_openid(token):
    items = token.split('.')
    if len(items)!=3 or not all(re.fullmatch(r'[a-zA-Z0-9_-]+',part) for part in items):
        raise CheckinError('账号需填写本人场馆小程序授权 JWT')
    try:
        body = items[1]
        data = json.loads(urlsafe_b64decode(body+'='*(-len(body)%4)))
    except (UnicodeError,ValueError):
        raise CheckinError('授权凭据载荷格式无效') from None
    value = data.get('openid') if isinstance(data,dict) else None
    if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9_-]{3,128}',value):
        raise CheckinError('授权凭据缺少本人场馆 OpenID')
    return value


def normalize_wlh(line):
    try:
        item = json.loads(line) if line.startswith('{') else {'token':line}
        if item.get('mode','venue') != 'venue':
            raise ValueError()
        token = re.sub(r'^Wechat\s+','',item['token'].strip(),flags=re.I)
        ua = item.get('user_agent') or DEFAULT_UA
        if not isinstance(ua,str) or any(ord(char)<32 or ord(char)==127 or ord(char)>255 for char in ua):
            raise ValueError()
    except (AttributeError,KeyError,TypeError,ValueError):
        raise CheckinError('场馆授权凭据或可选 User-Agent 格式无效') from None
    openid = member_openid(token)
    return openid,json.dumps({'token':token,'user_agent':ua,'openid':openid})


def wlh_call(account, path, timeout, **fields):
    headers = {'User-Agent':account['user_agent'],'Content-Type':'application/json',
               'Authorization':'Wechat '+account['token'],'appId':APP_ID,'projectUuid':PROJECT,
               'xweb_xhr':'1','Sec-Fetch-Site':'cross-site','Sec-Fetch-Mode':'cors','Sec-Fetch-Dest':'empty',
               'Accept':'*/*','Accept-Language':'zh-CN,zh;q=0.9',
               'Referer':f'https://servicewechat.com/{APP_ID}/64/page-frame.html'}
    response = json_reply(ORIGIN+path,timeout,headers=headers,method='POST',
                          post_data={'projectUuid':PROJECT,**fields},max_bytes=1_048_576)
    check_service_message(str(response.get('message') or response.get('msg') or ''))
    code = response.get('code')
    if str(code) in {'403','409','412','418','423','429','451','503'}:
        raise ServiceStop('场馆服务要求验证或限制请求')
    if str(code)=='401':
        raise AuthorizationStop('场馆会话失效，请在本人小程序正常登录后更新凭据')
    if type(code) is not int or code!=200:
        raise CheckinError('场馆服务未明确确认业务成功')
    return response.get('result')


def account_identity(data, account):
    if isinstance(data,dict):
        for key in ('nickname','nickName','username','displayName','uid'):
            value = data.get(key)
            if type(value) not in (str,int):
                continue
            if not any(secret in str(value) for secret in (account['openid'],account['token'])):
                if identity := safe_text(value,account['token']):
                    return identity
    return ''


def wlh_sign(credential, timeout):
    account = json.loads(credential)
    before = wlh_call(account,RECORD,timeout)
    if not isinstance(before,dict) or type(before.get('isSignedToday')) is not bool:
        raise CheckinError('签到记录缺少明确的今日状态')
    identity = account_identity(before,account)
    if before['isSignedToday']:
        return Result('already','本人场馆今日已签到',identity)
    write = wlh_call(account,WRITE,timeout)
    after = wlh_call(account,RECORD,timeout)
    if not isinstance(after,dict) or after.get('isSignedToday') is not True:
        raise CheckinError('场馆已接收请求，今日签到状态尚未核验')
    return Result('success','场馆签到成功并核对今日完成状态',account_identity(after,account) or account_identity(write,account) or identity)


def wlh_points(credential, timeout):
    account = json.loads(credential)
    member = wlh_call(account,MEMBER,timeout,openId=account['openid'])
    if not isinstance(member,dict):
        raise CheckinError('场馆会员资料格式无效')
    points = member.get('points')
    if type(points) not in (int,float,str) or not re.fullmatch(r'[0-9]{1,16}(?:\.[0-9]{1,8})?',str(points)):
        raise CheckinError('场馆会员资料缺少有效积分')
    return Result('success',f'当前场馆会员积分 {points}',account_identity(member,account),{'points':points})


def wlh_notice(title,body,dry,*,legacy=False):
    selection = os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    if not dry and selection is not None:
        aliases = ('34d1495efaa008cc','scripts/comeonbabyy1_qiandao_jiaob_wentiweilaihui.py',
                   'comeonbabyy1_qiandao_jiaob_wentiweilaihui.py') if legacy else (
                   'afa2f50b7baa69db','scripts/wentiweilaihui.py','wentiweilaihui.py')
        patterns = re.split(r'[,;\s]+',selection.strip().lower())
        if not any(fnmatchcase(alias,pattern) for alias in aliases for pattern in patterns if pattern):
            return 'disabled'
    names = (CREDENTIAL, OLD_ACCOUNT)
    credentials = {name:os.environ.pop(name) for name in names if name in os.environ}
    try:
        return notify_checkin(title,body,dry)
    finally:
        os.environ.update(credentials)


def wlh_summary(data):
    accounts = data['accountStatistics']
    tasks = data['taskStatistics']
    return {'task':TITLE,'status':data['status'],'mode':'dry-run' if data['dryRun'] else 'live',
            'accounts':len(data['accounts']),'success':accounts['success']+accounts['already'],
            'failed':accounts['failed'],'results':data['accounts'],'tasks':{'total':tasks['tasks'],
                'success':tasks['success'],'alreadyComplete':tasks['already'],'skipped':tasks['skipped'],'failed':tasks['failed']}}


LEGACY_SITE = 'https://wtmp.crland.com.cn'
LEGACY_APP = 'wx3c35b1f0737c23ce'
LEGACY_TITLE = '文体未来荟 · 旧万象星任务'
LEGACY_UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
             'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 '
             'Safari/537.36 MicroMessenger/7.0.20.1781(0x6700143B) NetType/WIFI '
             'MiniProgramEnv/Mac MacWechat/WMPF MacWechat/3.8.7(0x13080712) '
             'UnifiedPCMacWechat(0xf26405f0) XWEB/13910')


def normalize_wtwlh(line):
    try:
        if line.startswith('{'):
            raw = json.loads(line)
        else:
            mobile, token = line.split('|', 1)
            raw = {'mobile':mobile, 'token':token}
        mobile, token = raw['mobile'].strip(), raw['token'].strip()
        ua = raw.get('user_agent') or os.getenv('WTWLH_USER_AGENT') or LEGACY_UA
        if not re.fullmatch(r'1[0-9]{10}',mobile) or not token:
            raise ValueError()
        if any(not isinstance(value,str) or any(ord(ch)<32 or ord(ch)==127 or ord(ch)>255 for ch in value)
               for value in (ua,token)):
            raise ValueError()
    except (AttributeError,KeyError,TypeError,ValueError):
        raise CheckinError('旧万象星账号格式无效，需要本人手机号及旧小程序 Token') from None
    return mobile,json.dumps({'mobile':mobile,'token':token,'user_agent':ua})


def wtwlh_post(endpoint,account,timeout,payload):
    headers = {'User-Agent':account['user_agent'],'Content-Type':'application/json','xweb_xhr':'1',
               'x-hrt-mid-appid':'API_AUTH_MINI','token':account['token'],'Sec-Fetch-Site':'cross-site',
               'Sec-Fetch-Mode':'cors','Sec-Fetch-Dest':'empty','priority':'u=1, i',
               'Referer':f'https://servicewechat.com/{LEGACY_APP}/11/page-frame.html',
               'Accept-Language':'zh-CN,zh;q=0.9'}
    reply = json_reply(LEGACY_SITE+endpoint,timeout,headers=headers,method='POST',post_data=payload,max_bytes=1_048_576)
    message = str(reply.get('message') or reply.get('msg') or '')
    check_service_message(message)
    code = str(reply.get('code'))
    if code in {'403','409','412','418','423','429','451','503'}:
        raise ServiceStop('旧万象星服务要求验证或限制请求')
    if code == '401':
        raise AuthorizationStop('旧万象星会话失效，请在本人旧小程序正常登录后更新')
    return reply


def legacy_identity(reply,account):
    for obj in (reply,reply.get('data')):
        if isinstance(obj,dict):
            for key in ('nickname','nickName','username','displayName','publicUid'):
                if identity := safe_text(obj.get(key),account['token']):
                    if account['mobile'] not in identity:
                        return identity
    return ''


def legacy_sign(credential,timeout,venue_mobiles):
    account = json.loads(credential)
    if account['mobile'] in venue_mobiles:
        return Result('skipped','同一手机号已关联场馆签到，旧模式仅查询万象星积分')
    data = {'outOrderNo':str(uuid4()),'mobile':account['mobile'],'timestamp':int(time.time()*1000),
            'projectCode':'df2d2333f94f4c508073e0646610c021','deviceChannel':'WECHAT',
            'businessChannel':'miniprogram','channelCode':'wechat'}
    reply = wtwlh_post('/promotion/app/sign/signin',account,timeout,{'data':data})
    message = str(reply.get('message') or reply.get('msg') or '').strip()
    identity = legacy_identity(reply,account)
    if re.fullmatch(r'(?:您)?(?:今日|今天)?已签到[。！!]?',message):
        return Result('already','旧万象星回执显示今日已签到',identity)
    if reply.get('success') is not True or re.search(r'未签到|签到失败|不能签到',message):
        raise CheckinError('旧万象星服务未明确确认签到成功')
    return Result('success','旧万象星收到业务成功回执',identity)


def legacy_points(credential,timeout):
    account = json.loads(credential)
    reply = wtwlh_post('/pointsAccount/app/queryAccount',account,timeout,{})
    if reply.get('success') is not True:
        raise CheckinError('旧万象星服务未明确确认积分查询成功')
    data = reply.get('data')
    if not isinstance(data,dict):
        raise CheckinError('旧万象星积分缺少数据对象')
    totals = {}
    for field in ('points','availablePoints','holdPoints'):
        raw = data.get(field)
        try:
            amount = float(raw) if not isinstance(raw,bool) else -1
        except (TypeError,ValueError,OverflowError):
            amount = -1
        if not isfinite(amount) or amount<0:
            raise CheckinError('旧万象星积分字段无有效数值')
        totals[field] = int(amount) if amount.is_integer() else amount
    detail = '总积分 {points}，可用积分 {availablePoints}，冻结积分 {holdPoints}'.format(**totals)
    return Result('success',detail,legacy_identity(reply,account),totals)


def legacy_wlh_summary(data):
    accounts = data['accountStatistics']
    tasks = data['taskStatistics']
    results = []
    invalid = 0
    for row in data['accounts']:
        breakdown = counts(row['subtasks'])
        totals = row['subtasks'][-1].get('values',{})
        invalid_credential = row['subtasks'][0]['detail'].startswith('旧万象星账号格式无效')
        invalid += int(invalid_credential)
        results.append({**row,'success':row['status']=='success','configurationError':invalid_credential,
                        'statistics':{'total':len(row['subtasks']),'alreadyComplete':breakdown.pop('already'),**breakdown},
                        **{new:totals[old] for old,new in (('points','points'),('availablePoints','available_points'),
                                                          ('holdPoints','hold_points')) if old in totals}})
    statistics = {'total':tasks['tasks'],'alreadyComplete':tasks['already'],
                  **{key:tasks[key] for key in ('success','failed','skipped')}}
    if data['status']=='success':
        log('TASK_SUCCESS：旧万象星任务均已核验成功')
    return {'task':LEGACY_TITLE,'mode':'dry-run' if data['dryRun'] else 'live',
            'accounts':len(results),'failed':accounts['failed'],'success':accounts['success'],
            'status':'configuration-error' if invalid else data['status'],
            'configurationErrors':invalid+int(data['configurationError']),'statistics':statistics,'tasks':statistics,
            'startedAt':data['startTime'],'finishedAt':data['finishTime'],'durationSeconds':data['elapsedSeconds'],
            'results':results}


def configured_entries():
    venue = []
    legacy = []
    venue_mobiles = set()
    for line in os.getenv(CREDENTIAL,'').splitlines():
        entry = line.strip()
        if not entry or entry.startswith('#'):
            continue
        try:
            raw = json.loads(entry) if entry.startswith('{') else None
        except ValueError:
            raw = None
        if isinstance(raw,dict) and raw.get('mode')=='legacy':
            legacy.append(entry)
            continue
        if isinstance(raw,dict) and re.fullmatch(r'1[0-9]{10}',str(raw.get('mobile',''))):
            try:
                normalize_wlh(entry)
            except CheckinError:
                pass
            else:
                venue_mobiles.add(str(raw['mobile']))
        venue.append(entry)
    legacy.extend(line.strip() for line in os.getenv(OLD_ACCOUNT,'').splitlines()
                  if line.strip() and not line.lstrip().startswith('#'))
    return venue,legacy,venue_mobiles


TASK = Checkin(TITLE,'afa2f50b7baa69db',CREDENTIAL,'WENTIWEILAIHUI_DRY_RUN',
               (('签到记录与每日签到',wlh_sign),('场馆会员积分',wlh_points)),
               timeout=10,normalize_account=normalize_wlh,continue_after_failure=True)


def main(argv=None):
    parser = ArgumentParser(description='保留场馆签到和旧万象星独立调度')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--legacy-wtmp',action='store_true',help='旧万象星签到及积分')
    mode.add_argument('--legacy-points',action='store_true',help='只核对旧万象星三类积分')
    args = parser.parse_args(argv)
    venue,legacy,venue_mobiles = configured_entries()
    if not (args.legacy_wtmp or args.legacy_points):
        return run_checkin(TASK,wlh_summary,send_notice=wlh_notice,entries=venue)
    points = ('查询万象星积分',legacy_points)
    if args.legacy_points:
        phases = (points,)
    else:
        phases = (('每日签到',lambda value,wait:legacy_sign(value,wait,venue_mobiles)),points)
    dry_name = OLD_DRY_RUN if OLD_DRY_RUN in os.environ else TASK.dry_run_name
    legacy_task = replace(TASK,title=LEGACY_TITLE,dry_run_name=dry_name,phases=phases,
                          timeout=15,normalize_account=normalize_wtwlh)
    return run_checkin(legacy_task,legacy_wlh_summary,send_notice=partial(wlh_notice,legacy=True),entries=legacy)


if __name__=='__main__':
    raise SystemExit(main())
