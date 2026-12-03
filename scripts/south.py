#!/usr/bin/env python3
# name: SouthPlus签到
# cron: 25 10 * * *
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
    body = (b"" if post_data is None else json.dumps(post_data, ensure_ascii=False).encode("utf-8")) if method == "POST" else None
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

from urllib.parse import urlencode


def shared_counts(data):
    totals = data['accountStatistics']
    summary = data['taskStatistics']
    return (totals['success']+totals['already']+(totals['skipped'] if data['dryRun'] else 0),
            totals['failed'],{'total':summary['tasks'],'success':summary['success'],'already':summary['already'],
                             'skipped':summary['skipped'],'failed':summary['failed']})

from html import unescape
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPCookieProcessor


class AuthForm(HTMLParser):
    def __init__(self, markup):
        super().__init__(convert_charrefs=True)
        self.forms=[]
        self.current=None
        self.feed(markup)

    def handle_starttag(self,tag,attrs):
        entry=dict(attrs)
        if tag=='form':
            self.current={'method':(entry.get('method') or 'get').lower(),'action':entry.get('action',''),'fields':{}}
            self.forms.append(self.current)
        elif tag in ('input','select') and self.current is not None and entry.get('name'):
            self.current['fields'][entry['name']]=entry.get('value','')

    def handle_endtag(self,tag):
        if tag=='form':
            self.current=None


class SiteClient:
    def __init__(self,base,agent,timeout,cookie=''):
        self.base=base
        self.agent=agent
        self.timeout=timeout
        self.cookie=cookie
        self.opener=build_opener(RejectRedirects(),HTTPCookieProcessor(CookieJar()))
        self.codec='utf-8'
        self.site=urlsplit(base).netloc
        self.credential_hint=cookie

    def request(self,target,form=None,*,ajax=False,login=False,referer=''):
        url=urljoin(self.base+'/',target)
        dest=urlsplit(url)
        if dest.scheme!='https' or dest.netloc!=self.site or dest.fragment or dest.username or dest.password:
            raise AuthorizationStop('网站返回了非原站 HTTPS 地址')
        headers={'User-Agent':self.agent,'Accept':'text/html, application/json, */*','Referer':self.base+(referer or '/')}
        if self.cookie:
            headers['Cookie']=self.cookie
        if ajax:
            headers['X-Requested-With']='XMLHttpRequest'
        body=None
        if form is not None:
            body=urlencode(form,encoding=self.codec).encode('ascii')
            headers.update({'Origin':self.base,'Content-Type':'application/x-www-form-urlencoded'})
        try:
            with self.opener.open(Request(url,data=body,headers=headers),timeout=self.timeout) as response:
                blob=response.read(2_097_153)
                charset=response.headers.get_content_charset()
        except HTTPError as error:
            with error:
                if error.code in (403,412,429,503):
                    raise ServiceStop(f'官方要求验证或限制访问（HTTP {error.code}）') from None
                if login and error.code in (302,303):
                    location=urlsplit(urljoin(url,error.headers.get('Location','')))
                    if location.scheme=='https' and location.netloc==self.site:
                        return ''
                if 300<=error.code<400 or error.code==401:
                    raise AuthorizationStop('登录未确认，请先在官方站点完成浏览器登录') from None
                raise CheckinError(f'服务返回 HTTP {error.code}') from None
        except (URLError,TimeoutError,OSError,ValueError):
            raise CheckinError('网络失败或超时，未自动重复提交') from None
        if len(blob)>2_097_152:
            raise CheckinError('网站响应超过 2 MiB')
        if not charset:
            tag=re.search(br'charset\s*=\s*[\x22\x27]?([\w-]+)',blob[:8192],re.I)
            charset=tag[1].decode('ascii') if tag else 'utf-8'
        try:
            markup=blob.decode(charset)
            self.codec=charset
        except (LookupError,UnicodeError):
            raise CheckinError('官方页面编码无法核对') from None
        if re.search(r'cf-turnstile-response|cf-challenge|Performing security verification|<title[^>]*>\s*(?:Just a moment|安全验证|人机验证)',markup,re.I):
            raise ServiceStop('请在官方站点完成浏览器安全验证')
        return markup

    def login(self,target,user,password,userfield,passfield,identity_target):
        markup=self.request(target)
        if re.search(r'\bseccode_\w+|\b(?:seccodeverify|captcha|verifycode|gdcode|geetest|turnstile)\b',markup,re.I):
            raise AuthorizationStop('官方登录要求人工验证，请登录站点后配置本人 Cookie')
        forms=AuthForm(markup).forms
        matching=[form for form in forms if userfield in form['fields'] and passfield in form['fields']]
        if len(matching)!=1 or matching[0]['method']!='post' or not matching[0]['action']:
            raise AuthorizationStop('请在官网完成登录，复制本人会话 Cookie')
        chosen=matching[0]
        if any(re.search(r'(?:seccode|captcha|verifycode|gdcode|question|answer)',key,re.I) for key in chosen['fields']):
            raise AuthorizationStop('登录表单要求人工验证，请先在官方站点完成')
        inputs={**chosen['fields'],userfield:user,passfield:password}
        target=urljoin(self.base+target,chosen['action'])
        result=self.request(target,inputs,login=True,ajax=True,referer=identity_target)
        plain=' '.join(unescape(re.sub(r'<[^>]*>',' ',result)).split())
        check_service_message(plain)
        if re.search(r'账号|密码',plain) and re.search(r'错误|不存在|拒绝|无效',plain):
            raise AuthorizationStop('官方未确认账号密码登录，请核对或使用 Cookie')


def clean_cookie(raw):
    if raw.startswith('['):
        try:
            rows=json.loads(raw)
        except (ValueError,RecursionError):
            raise CheckinError('浏览器 Cookie JSON 无效') from None
        if not isinstance(rows,list) or not all(isinstance(item,dict) and isinstance(item.get('name'),str) and
                isinstance(item.get('value'),str) and not re.search(r'[;\x00-\x1f\x7f]',item['value']) for item in rows):
            raise CheckinError('浏览器 Cookie JSON 需包含 name 和 value')
        raw='; '.join(f"{entry['name']}={entry['value']}" for entry in rows)
    raw=re.sub(r'^cookie\s*:\s*','',raw,flags=re.I)
    fields=[part.strip().partition('=') for part in raw.split(';') if part.strip()]
    if not fields or any(not eq or not re.fullmatch(r"[a-zA-Z0-9!#$%&'*+.^_`|~-]+",key) or not value.isascii() or
                         re.search(r'[\x00-\x1f\x7f]',value) for key,eq,value in fields):
        raise CheckinError('本人 Cookie 请求头格式无效')
    key=tuple(sorted((name,value) for name,_,value in fields))
    return key,'; '.join(f'{name}={value}' for name,_,value in fields)


def credentials_for(cookie_names,combined,username,password,*,hash_legacy=False):
    rows=[]
    for name in cookie_names:
        rows.extend('cookie '+line.strip() for line in os.getenv(name,'').splitlines() if line.strip())
    rows.extend('password '+line for line in os.getenv(combined,'').splitlines() if line.strip())
    user,pwd=os.getenv(username,''),os.getenv(password,'')
    if user or pwd:
        left=user.splitlines() if '\n' in user else user.split('#') if hash_legacy else [user]
        right=pwd.splitlines() if '\n' in pwd else pwd.split('#') if hash_legacy else [pwd]
        if len(left)!=len(right):
            raise CheckinError('旧账号和密码行数不一致')
        rows.extend('password '+u+'|'+p for u,p in zip(left,right))
    if not rows:
        raise CheckinError('请配置本人浏览器 Cookie 或兼容网页登录凭据')
    return '\n'.join(rows)


def credential_key(raw):
    mode,_,value=raw.partition(' ')
    if mode=='cookie':
        key,cookie=clean_cookie(value)
        return ('cookie',key),'cookie '+cookie
    name,sep,secret=value.partition('|')
    if not sep or not name.strip() or not secret or re.search(r'[\x00-\x1f\x7f]',name+secret):
        raise CheckinError('账号输入须使用 登录名|密码')
    return ('password',name.strip().lower()),'password '+name.strip()+'|'+secret


def site_client(raw,base,agent,timeout,login_page,fields,identity_page):
    mode,_,credential=raw.partition(' ')
    client=SiteClient(base,agent,timeout,credential if mode=='cookie' else '')
    if mode=='password':
        user,_,password=credential.partition('|')
        client.login(login_page,user,password,*fields,identity_page)
    return client

import random

TITLE='SouthPlus签到'
DEFAULT='https://www.south-plus.net'
TASKS='/plugin.php?H_name-tasks.html'
ACTIVE='/plugin.php?H_name-tasks-actions-newtasks.html'
ENDED='/plugin.php?H_name-tasks-actions-endtasks.html'


def authorized(connection,markup):
    if re.search(r'您还没有登录|请先登录|还不是论坛会员',markup) or not re.search(r'退出|用户中心|个人首页|我的主题',markup):
        raise AuthorizationStop('论坛未确认当前账号已登录，请在原站更新 Cookie')
    candidates=re.search(r'\bverifyhash\s*=\s*[\x22\x27]([A-Za-z0-9_-]{1,128})[\x22\x27]',markup)
    if candidates:
        connection.form_nonce=candidates[1]
    identity=re.search(r'(?:\?|&)uid(?:=|-)([0-9]{2,24})',unescape(markup))
    return f'账号尾号 {identity[1][-4:]}' if identity else ''


def mission(connection,cid,action):
    values={'H_name':'tasks','action':'ajax','actions':action,'cid':cid,'nowtime':int(time.time()*1000)}
    if getattr(connection,'form_nonce',''):
        values['verify']=connection.form_nonce
    outcome=connection.request('/plugin.php?'+urlencode(values),ajax=True,referer=TASKS)
    cdata=re.search(r'<!\[CDATA\[(.*?)\]\]>',outcome,re.S)
    text=unescape(cdata[1] if cdata else outcome).strip()
    check_service_message(text)
    if re.search(r'未登录|请先登录|账号|Cookie',text,re.I) and re.search(r'失效|请|无效|失败|拒绝',text):
        raise AuthorizationStop('站点要求本人重新登录')
    if re.search(r'任务不存在|未申请任务|没有可领取|失败|错误|非法',text):
        raise CheckinError('官方未确认任务条件或拒绝操作')
    if action=='job':
        if re.search(r'还没超过\s*[0-9]+\s*小时',text):
            return 'already'
        if re.search(r'已(?:经)?申请|您已经申请过|已(?:经)?领取',text):
            return 'success'
    if re.search(r'领取完成',text):
        return 'success'
    if re.search(r'已(?:经)?完成|完成[了!！]',text):
        return 'already'
    if re.fullmatch(r'success(?:\s+[^<>]*)?',text,re.I):
        return 'success'
    raise CheckinError('未找到明确业务回执')


def main():
    runtimes={}
    runtime_env='SOUTHPLUS_CHECKIN_INPUT'
    original=os.environ.get(runtime_env)
    preference={}
    error_text=''

    def prepare():
        if error_text:
            raise CheckinError(error_text)
        site=os.getenv('SOUTHPLUS_SITE',DEFAULT).strip().rstrip('/')
        try:
            raw=urlsplit(site)
            _=raw.port
        except ValueError:
            raise CheckinError('SOUTHPLUS_SITE 须为 HTTPS 网站根地址') from None
        if raw.scheme!='https' or not raw.hostname or raw.path or raw.query or raw.fragment or raw.username or raw.password:
            raise CheckinError('SOUTHPLUS_SITE 须为 HTTPS 网站根地址')
        agent=os.getenv('SOUTHPLUS_USER_AGENT','Mozilla/5.0').strip()
        if not agent or len(agent)>1024 or not agent.isascii() or re.search(r'[\x00-\x1f\x7f]',agent):
            raise CheckinError('SOUTHPLUS_USER_AGENT 格式无效')
        flag=os.getenv('RANDOM_SIGNIN','true').strip().lower()
        try:
            wait=int(os.getenv('MAX_RANDOM_DELAY','3600'))
            timeout=int(os.getenv('SOUTHPLUS_TIMEOUT','20'))
        except ValueError:
            raise CheckinError('请求超时和错峰秒数须使用整数') from None
        if flag not in ENABLED|DISABLED or not 1<=timeout<=120 or not 0<=wait<=86400:
            raise CheckinError('请求超时、错峰开关或错峰范围无效')
        dry=os.getenv('SOUTHPLUS_DRY_RUN','').strip().lower() in ENABLED
        preference.update(site=site,agent=agent,timeout=timeout,duration=wait if flag in ENABLED and not dry else 0)
        if preference['duration']:
            delay=random.randint(0,preference['duration'])
            log(f'⏳ 账号任务错峰等待 {delay} 秒')
            time.sleep(delay)

    def profile(login,_):
        connection=site_client(login,preference['site'],preference['agent'],preference['timeout'],
                               '/login.php',('pwuser','pwpwd'),TASKS)
        nickname=authorized(connection,connection.request(TASKS))
        runtimes[login]=[connection,{}]
        return Result('success','站点任务页已确认官方身份',nickname)

    def apply(login,_,task):
        connection,statuses=runtimes[login]
        statuses[task]=mission(connection,task,'job')
        if statuses[task]=='already':
            return Result('already','处于任务冷却时间，跳过重复申请与结算')
        return Result('success','官方确认任务已申请')

    def complete(login,_,task):
        connection,statuses=runtimes[login]
        if statuses.get(task)=='already':
            return Result('skipped','冷却时间未结束，未重复提交')
        if statuses.get(task)!='success':
            return Result('skipped','申请未确认，未提交结算')
        authorized(connection,connection.request(ACTIVE))
        result=mission(connection,task,'job2')
        authorized(connection,connection.request(ENDED))
        return Result(result,'官方确认任务结算并复核已结束列表')

    def pack(data):
        passed,failed,tasks=shared_counts(data)
        return {'task':TITLE,'accounts':data['accountsPlanned'],'success':passed,'failed':failed,'subtasks':tasks,'accountResults':data['accounts']}

    phases=[('读取本人任务页面',profile)]
    for task,label in (('15','日常'),('14','周常')):
        phases.extend([(f'{label}任务申请',lambda raw,timeout,cid=task:apply(raw,timeout,cid)),
                       (f'{label}任务完成与结算',lambda raw,timeout,cid=task:complete(raw,timeout,cid))])
    try:
        try:
            os.environ[runtime_env]=credentials_for(('SOUTHPLUS_COOKIE','COOKIE'),'SOUTHPLUS_ACCOUNTS','SOUTHPLUS_USERNAME','SOUTHPLUS_PASSWORD')
        except CheckinError as error:
            error_text=str(error)
            os.environ[runtime_env]='password fixture|invalid'
        config=Checkin(TITLE,'c346af04eb70ab9b',runtime_env,'SOUTHPLUS_DRY_RUN',tuple(phases),normalize_account=credential_key)
        return run_checkin(config,pack,prepare=prepare)
    finally:
        if original is not None:
            os.environ[runtime_env]=original
        else:
            os.environ.pop(runtime_env,None)


if __name__=='__main__':
    raise SystemExit(main())
