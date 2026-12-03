#!/usr/bin/env python3
# name: 杰士邦安心福利社
# cron: 21 2 * * *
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
        if error.code in {403,412,418,429,451,503}:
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


TITLE='杰士邦安心福利社'
CATALOG='dff518c351ef674e'
PRIMARY='JSB_ACCESS_TOKEN'
ALIAS='jsbaxfls'
DRY='JSB_DRY_RUN'
TENANT='10009'
CLIENT_APP='wx9a2dc52c95994011/81'
DRAW_APP='wx9a2dc52c95994011/81'
DRAW_ENV='JSB_LOTTERY'
ACTIVITY_ENV='JSB_LOTTERY_ACTIVITY'
ACTIVITY_DEFAULT='351193591081728'
COUNT_ENV='JSB_LOTTERY_COUNT'
SHARE_ENV=''

from math import isfinite
from urllib.parse import urlencode
import sys


BASE = "https://vip.ixiliu.cn"
PROFILE = "/mp/user/info"
SIGN = "/mp/sign/applyV2"
DRAW = "/mp/activity.lottery/draw"
ALREADY = re.compile(r"(?:今日|今天)?(?:已签到|已经签到|签到次数已用完)|重复签到")
EXHAUSTED = "今日抽奖次数已用完"


def parse_token(raw):
    if not isinstance(raw,str) or not re.fullmatch(r"[!-~]{1,16384}",raw):
        raise CheckinError("需要本人小程序正常登录后的 Access-Token")
    return raw,raw


def enabled_option(name):
    value = os.getenv(name,"0").strip().lower()
    if value not in ENABLED | DISABLED:
        raise CheckinError(f"{name} 需要开启或关闭值")
    return value in ENABLED


class Membership:
    def __init__(self):
        self.draw_enabled=False
        self.activity=""
        self.attempts=10 if COUNT_ENV else 1
        self.end=set()
        self.share_enabled=False
        self.ids={}
        self.signed=set()
        self.duplicates=set()

    def configure(self):
        self.draw_enabled=enabled_option(DRAW_ENV)
        self.activity=os.getenv(ACTIVITY_ENV,ACTIVITY_DEFAULT).strip()
        if self.draw_enabled and not re.fullmatch(r"[0-9]{1,30}",self.activity):
            raise CheckinError(f"{ACTIVITY_ENV} 需要当前有效的本人活动编号")
        if SHARE_ENV:
            self.share_enabled=enabled_option(SHARE_ENV)
            if self.share_enabled and not re.fullmatch(r"[0-9]{1,30}",os.getenv("DUREX_SHARE_ACT_ID","343766308960192")):
                raise CheckinError("DUREX_SHARE_ACT_ID 需要活动编号")
        if COUNT_ENV and self.draw_enabled:
            value=os.getenv(COUNT_ENV,"10").strip()
            if not re.fullmatch(r"(?:[1-9]|10)", value):
                raise CheckinError(f"{COUNT_ENV} 只支持 1 至 10")
            self.attempts=int(value)

    def response(self, token, route, timeout, params=None, lottery=False):
        url=BASE+route+("?"+urlencode(params) if params else "")
        referer_app = DRAW_APP if lottery else CLIENT_APP
        headers={"Accept":"application/json","Access-Token":token,"Platform":"MP-WEIXIN","Sid":TENANT,
                 "Referer":"https://servicewechat.com/"+referer_app+"/page-frame.html"}
        reply=json_reply(url,timeout,headers=headers,max_bytes=262_144)
        message=reply.get("msg") or reply.get("message") or ""
        check_service_message(str(message))
        status=reply.get("status")
        if status in (403,429,"403","429"):
            raise ServiceStop("小程序要求验证或限制请求，请在官网处理")
        if status in (401,"401"):
            raise AuthorizationStop("会员会话已失效，请在对应小程序重新登录")
        return reply,str(message)

    def member(self, token, timeout):
        response,_=self.response(token,PROFILE,timeout)
        account=response.get("data")
        user=account.get("userInfo") if isinstance(account,dict) else None
        if response.get("status")!=200 or not isinstance(user,dict):
            raise CheckinError("会员资料未确认，请更新本小程序会话")
        points=user.get("points")
        if not isinstance(points,(int,float)) or isinstance(points,bool) or not isfinite(points):
            raise CheckinError("会员积分回执格式异常")
        member_id=user.get("member_id") or user.get("uid") or user.get("id")
        if isinstance(member_id,(str,int)) and not isinstance(member_id,bool) and str(member_id):
            self.ids[token]=str(member_id)
        name=safe_text(user.get("nick_name"),token)
        identity=name[:1]+"***" if re.fullmatch(r"[A-Za-z\u3400-\u9fff][A-Za-z0-9 _\u3400-\u9fff]{1,25}",name) else ""
        return Result("success",f"本人会员已核验 · 当前积分 {points:g}",identity)

    def sign(self, token, timeout):
        person=self.ids.get(token)
        if person and person in self.signed:
            self.duplicates.add(token)
            return Result("skipped","同一会员本轮已处理，合并重复配置")
        if person:
            self.signed.add(person)
        result,message=self.response(token,SIGN,timeout)
        if message and ALREADY.fullmatch(message.strip().rstrip("。！!")):
            return Result("already","官网确认今日已签到")
        if result.get("status")!=200 or re.search(r"失败|无效|未登录|禁止|错误",message):
            raise CheckinError("官方未确认签到，请在小程序核对")
        return Result("success","会员签到取得官方成功回执")

    def share(self, token, timeout):
        if SHARE_ENV and not self.share_enabled:
            return Result("skipped","未启用旧分享选项")
        return Result("skipped","未取得真实分享回执，请在官方页面完成分享活动")

    def draw(self, token, timeout, number):
        if not self.draw_enabled or number>self.attempts or token in self.end or token in self.duplicates:
            return Result("skipped","未启用或已结束本轮抽奖")
        result,message=self.response(token,DRAW,timeout,{"snId":self.activity,"channelSn":"0"},lottery=True)
        if message.strip().rstrip("。！!")==EXHAUSTED:
            self.end.add(token)
            return Result("already","官方提示今日抽奖次数已用完")
        data=result.get("data")
        prize=data.get("prize") if isinstance(data,dict) else None
        if result.get("status")!=200 or not isinstance(prize,dict) or not isinstance(prize.get("prize_name"),str) or not prize["prize_name"]:
            raise CheckinError("奖品领取未获明确回执，请到官方页面核对")
        return Result("success","已取得官方抽奖结果")


def compatible(data):
    accounts=data["accountStatistics"]
    stats=data["taskStatistics"]
    legacy = {"task":TITLE,"mode":"dry-run" if data["dryRun"] else "live",
              "succeeded":accounts["success"]+accounts["already"]+(accounts["skipped"] if data["dryRun"] else 0),
              "failed":accounts["failed"],"steps_success":stats["success"],"steps_failed":stats["failed"],
              "steps_skipped":stats["skipped"],"steps_already_complete":stats["already"],
              "account_results":data["accounts"],"exit_code":data["exitCode"]}
    if SHARE_ENV:
        legacy.update(accounts=len(data["accounts"]),start_time=data["startTime"],finish_time=data["finishTime"],
                      elapsed_seconds=data["elapsedSeconds"],steps_simulated=stats["skipped"] if data["dryRun"] else 0)
    else:
        legacy.update(accountCount=len(data["accounts"]),failure=accounts["failed"],startedAt=data["startTime"],
                      finishedAt=data["finishTime"],dryRunAccounts=accounts["skipped"] if data["dryRun"] else 0,
                      stages={**stats,"failure":stats["failed"],"alreadyComplete":stats["already"]})
    return legacy


def main():
    adapter=Membership()
    limit=os.getenv(COUNT_ENV,"10") if COUNT_ENV else "1"
    count=int(limit) if re.fullmatch(r"(?:[1-9]|10)",limit) else 1
    if os.getenv(DRAW_ENV,"0").strip().lower() not in ENABLED:
        count=1
    phases=(("会员身份和积分",adapter.member),("每日签到",adapter.sign),("核对分享活动",adapter.share))
    phases+=tuple((f"抽奖 {number}",lambda token,timeout,number=number:adapter.draw(token,timeout,number))
                  for number in range(1,count+1))
    spec=Checkin(TITLE,CATALOG,PRIMARY,DRY,phases,credential_alias=ALIAS,normalize_account=parse_token)
    return run_checkin(spec,compatible,prepare=adapter.configure)


if __name__=="__main__":
    sys.exit(main())
