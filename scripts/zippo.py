#!/usr/bin/env python3
# name: Zippo会员中心
# cron: 56 0 * * *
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
              else "failure" if failed else "dry-run" if dry_run else "skipped" if not passed else "success")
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

import contextlib
import sys
from urllib.parse import urlencode


TITLE = "Zippo会员中心"
CATALOG = "60f9d3538e9f8470"
BASE = "https://wx-center.zippo.com.cn/api"
APP = "wxaa75ffd8c2d75da7"
TASK_ORDER = ("points","sign","goods","favorite","unfavorite","share","comment","invite")
TASKS = {"points":"会员积分","sign":"每日签到","goods":"商品目录","favorite":"收藏选定商品",
         "unfavorite":"取消本轮新增收藏","share":"分享任务状态","comment":"评价选定商品","invite":"绑定显式推荐人"}


def number(value):
    return type(value) is int and 0 <= value <= 10**12


def item_id(value):
    return str(value) if type(value) in (str,int) and re.fullmatch(r"[A-Za-z0-9_-]{1,80}",str(value)) else ""


def normalize(raw):
    raw = raw.strip()
    if not re.fullmatch(r"[ -~]{1,8192}",raw) or "#" in raw:
        raise CheckinError("使用本人小程序 Authorization，每行一份")
    if raw.casefold().startswith("bearer "):
        token=raw[7:].strip()
        if not token or " " in token:
            raise CheckinError("Authorization 格式无效")
        raw="Bearer "+token
    return raw,raw


class Member:
    def __init__(self, actions):
        self.actions=actions
        self.star=0
        self.tag=""
        self.target=""
        self.review_target=""
        self.introducer=""
        self.items={}
        self.added={}

    def prepare(self):
        if not self.actions or set(self.actions)-set(TASK_ORDER):
            raise CheckinError("ZIPPO_TASKS 含未知任务或为空")
        if "unfavorite" in self.actions and "favorite" not in self.actions:
            raise CheckinError("取消本轮收藏需要启用收藏")
        self.target=os.getenv("ZIPPO_FAVORITE_SKU_ID","").strip()
        self.review_target=os.getenv("ZIPPO_REVIEW_SKU_ID","").strip()
        if (self.target and not item_id(self.target)) or (self.review_target and not item_id(self.review_target)):
            raise CheckinError("商品 SKU ID 的格式不符合会员中心要求")
        if "comment" in self.actions:
            level=os.getenv("ZIPPO_COMMENT_STAR","")
            self.tag=os.getenv("ZIPPO_COMMENT_TAG","").strip()
            if level not in {"1","2","3","4","5"} or not self.tag or len(self.tag)>50 or not self.tag.isprintable():
                raise CheckinError("评价须明确配置有效星级和官方标签")
            self.star=int(level)
        self.introducer=os.getenv("ZIPPO_INTRODUCER","").strip()
        if "invite" in self.actions and not item_id(self.introducer):
            raise CheckinError("绑定推荐人需显式配置本人选定的有效推荐人编号")

    def call(self,credential,timeout,path,*,data=None,query=None,marketing=True):
        url=BASE+path+("?" + urlencode(query) if query else "")
        headers={"Authorization":credential,"Content-Type":"application/json;charset=UTF-8",
                 "x-app-id":"zippo","x-environment":"x-environment" if marketing else "",
                 "x-platform":"wxmp","x-platform-env":"release","x-platform-id":APP}
        result=json_reply(url,timeout,headers=headers,method="GET" if data is None else "POST",
                          max_bytes=262_144,post_data=data)
        messages=[result.get(key) for key in ("message","msg","error")]
        for detail in messages:
            if isinstance(detail,str):
                check_service_message(detail)
                if re.search(r"未登录|请重新登录|授权失效|invalid token",detail,re.I):
                    raise AuthorizationStop("会员会话失效，请在官方小程序重新登录")
        if str(result.get("code")) in {"403","412","418","429"}:
            raise ServiceStop("会员中心限制请求，请在官方小程序完成验证")
        if path=="/daily-signin" and any(
            isinstance(message,str) and re.fullmatch(r"(?:今天|今日|当天)已签到[。！!]?",message.strip())
            for message in messages
        ):
            return {"already":True}
        if "code" in result or result.get("success") is False or result.get("error"):
            raise CheckinError("会员中心未确认结果")
        return result

    def points(self,credential,timeout):
        receipt=self.call(credential,timeout,"/users/points",marketing=False)
        balance=receipt.get("balance")
        if not number(balance):
            raise CheckinError("本人积分没有有效回执")
        return Result("success",f"本人会员积分 {balance}",values={"balance":balance})

    def sign(self,credential,timeout):
        receipt=self.call(credential,timeout,"/daily-signin",data={},marketing=False)
        if receipt.get("already") is True:
            return Result("already","会员中心确认今天已签到")
        rewards=receipt.get("rewards")
        if not isinstance(rewards,list) or not rewards or not all(isinstance(x,dict) and number(x.get("count")) for x in rewards):
            raise CheckinError("签到未获得明确奖励回执，请在官方小程序核对")
        reward=sum(item["count"] for item in rewards)
        return Result("success",f"签到奖励 {reward} 分",values={"points":reward})

    def catalog(self,credential,timeout):
        items={}
        for page in (1,2):
            reply=self.call(credential,timeout,"/goods/search",data={"page":page,"perPage":20,
                "catalogIds":[7],"q":"","sort":"","properties":"","priceRange":[]})
            if not isinstance(reply.get("list"),list) or not number(reply.get("total")):
                raise CheckinError("会员中心未返回有效商品目录")
            for row in reply["list"]:
                if not isinstance(row,dict) or not isinstance(row.get("skus"),list) or not item_id(row.get("id")):
                    continue
                for sku in row["skus"]:
                    if isinstance(sku,dict) and item_id(sku.get("id")):
                        items.setdefault(item_id(sku["id"]),(row["id"],sku["id"],sku.get("favorited")))
            if page*20>=reply["total"]:
                break
        self.items[credential]=items
        return items

    def goods(self,credential,timeout):
        items=self.catalog(credential,timeout)
        return Result("success",f"已读取会员目录中的 {len(items)} 个可识别 SKU",values={"count":len(items)})

    def chosen(self,credential,timeout,target):
        items=self.items.get(credential)
        if items is None:
            items=self.catalog(credential,timeout)
        if target not in items:
            raise CheckinError("该 SKU 未在当前会员商品目录中确认")
        return items[target]

    def reward(self,credential,timeout,mission):
        receipt=self.call(credential,timeout,f"/missions/{mission}/rewards",data={"id":mission})
        if not number(receipt.get("rewardValue")) or "points" not in receipt:
            raise CheckinError("动作已获回执，奖励未确认，请在官方小程序核对")
        return receipt["rewardValue"]

    def favorite(self,credential,timeout):
        if not self.target:
            return Result("skipped","收藏需要本人选定商品，见 ZIPPO_FAVORITE_SKU_ID")
        _,sku,prior=self.chosen(credential,timeout,self.target)
        if prior is True:
            return Result("already","本人已收藏此 SKU")
        receipt=self.call(credential,timeout,"/favorites",data={"targetType":"sku","targetId":sku,"favorited":True})
        if receipt.get("favorited") is not True:
            raise CheckinError("收藏未获得确切回执，请在官方小程序核对")
        if prior is False:
            self.added[credential]=sku
        points=self.reward(credential,timeout,5)
        return Result("success",f"已收藏本人选择的商品，确认奖励 {points} 分",values={"points":points})

    def unfavorite(self,credential,timeout):
        if credential not in self.added:
            return Result("skipped","仅取消能明确确认由本次任务新建的收藏")
        sku=self.added[credential]
        receipt=self.call(credential,timeout,"/favorites",data={"targetType":"sku","targetId":sku,"favorited":False})
        if receipt.get("favorited") is not False:
            raise CheckinError("取消本次收藏未获得确切回执")
        del self.added[credential]
        return Result("success","本轮新增收藏已取消")

    def share(self,credential,timeout):
        return Result("skipped","需由本人在官方小程序完成真实分享并核领奖励")

    def comment(self,credential,timeout):
        if not self.review_target:
            return Result("skipped","评价需要本人选择实际商品，见 ZIPPO_REVIEW_SKU_ID")
        item,sku,_=self.chosen(credential,timeout,self.review_target)
        selected={"itemId":item,"skuId":sku}
        profile=self.call(credential,timeout,"/item-rating/info",query=selected)
        if not isinstance(profile.get("chooseTags"),list) or not isinstance(profile.get("cfg"),dict):
            raise CheckinError("评价资格无法确认")
        if profile["chooseTags"]:
            return Result("already","官方确认本人已评价这件商品")
        tags=profile["cfg"].get("tags")
        if not isinstance(tags,list) or self.tag not in tags:
            raise CheckinError("所填标签不在官方候选里")
        receipt=self.call(credential,timeout,"/item-rating/submit",
                          data={**selected,"star":self.star,"chooseTags":[self.tag]})
        if receipt.get("chooseTags")!=[self.tag]:
            raise CheckinError("评价未获得确切回执，请在小程序核对")
        points=self.reward(credential,timeout,4)
        return Result("success",f"已提交本人星级和标签，确认奖励 {points} 分",values={"points":points})

    def invite(self,credential,timeout):
        receipt=self.call(credential,timeout,"/users/trace",data={"introducer":self.introducer})
        if receipt.get("introducer")!=self.introducer:
            raise CheckinError("推荐人绑定结果未确认，请在官方小程序核对")
        return Result("success","已成功绑定本人配置的推荐人")


@contextlib.contextmanager
def default_notification():
    prior=os.environ.get("QINGLONG_NOTIFY")
    if prior is None:
        os.environ["QINGLONG_NOTIFY"]="1"
    try:
        yield
    finally:
        if prior is None:
            os.environ.pop("QINGLONG_NOTIFY",None)


def compatible(data):
    rows=data["accounts"]
    accounts=data["accountStatistics"]
    summary={"mode":"dry-run" if data["dryRun"] else "live",
             "accounts":data["accountsPlanned"],"accountRecords":rows,
             "succeeded":accounts["success"]+accounts["already"]+(accounts["skipped"] if data["dryRun"] else 0),
             "failed":accounts["failed"],"seconds":data["elapsedSeconds"],"finishedAt":data["finishTime"],
             "accountResults":[]}
    for row in rows:
        states=counts(row["subtasks"])
        summary["accountResults"].append({"index":row["account"],"total":len(row["subtasks"]),
            "success":states["success"],"alreadyComplete":states["already"],"skipped":states["skipped"],
            "failure":states["failed"],"seconds":row["elapsedSeconds"]})
    return summary


def main():
    actions={value.strip() for value in os.getenv("ZIPPO_TASKS","points,sign").split(",") if value.strip()}
    member=Member(actions)
    phases=tuple((TASKS[key],getattr(member,key)) for key in TASK_ORDER if key in actions)
    task=Checkin(TITLE,CATALOG,"ZIPPO_ACCOUNTS","ZIPPO_DRY_RUN",phases,credential_alias="zippoCookie",
                 normalize_account=normalize)
    with default_notification():
        return run_checkin(task,compatible,prepare=member.prepare)


if __name__=="__main__":
    sys.exit(main())
