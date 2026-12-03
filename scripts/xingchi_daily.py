#!/usr/bin/env python3
# name: 星驰每日签到
# cron: 18 11 * * *
# SPDX-License-Identifier: MIT
# 上游来源：L0NE-6/Xingchi-Daily，xingchi_daily.py
# 参考同仓库 tests/test_xingchi_daily.py 中的接口与回读用例。
"""星驰青龙任务。把控制面板请求中的 Bearer 令牌填入 XINGCHI_TOKENS，每行一个账号。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import fnmatch
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from http.client import HTTPException
from pathlib import Path
from threading import TIMEOUT_MAX
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


TITLE = "星驰每日签到"
PROVIDER = "xingchi"
CATALOG_ID = "337a9ccffcb09923"
API_BASE = "https://api.xingchiapi.com"
CHECKIN_PATH = "/api/v1/user/checkin"
ACCOUNT_VARIABLES = ("XINGCHI_TOKENS", "XINGCHI_TOKEN", "XINGCHI_ACCOUNT_FILE")
DEFAULT_WAIT = 0.5
HTTP_TIMEOUT = 20
RESPONSE_LIMIT = 65536
ENABLED_VALUES = {"1", "true", "yes", "on"}
DISABLED_VALUES = {"0", "false", "no", "off"}
AUTH_CODES = {"INVALID_TOKEN", "UNAUTHORIZED", "TOKEN_EXPIRED", "AUTH_EXPIRED"}
SUCCESS_CODES = {"0", "SUCCESS"}
SUCCESS_STATUSES = {"CLAIMED", "ALREADY", "QUERY", "INACTIVE", "DRY_RUN"}
STEP_NAMES = ("查询签到状态", "发送签到请求", "回读签到结果")
ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌"}
PHONE = re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:[T ][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})?)?")
NOTIFY_DIRS = (Path("/ql/data/scripts"), Path("/ql/scripts"))


class ConfigError(Exception):
    pass


class RequestError(Exception):
    def __init__(self, status, message, http_status=0):
        super().__init__(message)
        self.status = status
        self.http_status = http_status


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigError("命令行参数无效，请使用 --help 查看用法")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


@dataclass(frozen=True)
class CheckinStatus:
    enabled: bool
    claimed_today: bool
    amount: str | None
    total_count: str | None
    total_amount: str | None
    next_claim_at: str
    identity: str


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def emit(payload, prefix=""):
    print(prefix + json.dumps(payload, ensure_ascii=False, sort_keys=True), flush=True)


def env_text(name, default=""):
    return os.environ.get(name, default).strip()


def normalize_token(value):
    if not isinstance(value, str):
        return ""
    token = value.strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    return token if token and all(33 <= ord(char) <= 126 for char in token) else ""


def parse_accounts(raw):
    raw = raw.strip()
    if raw.startswith(("[", "{")):
        try:
            items = json.loads(raw)
        except (ValueError, RecursionError):
            raise ConfigError("账号 JSON 无法解析") from None
        if isinstance(items, dict):
            items = items.get("accounts")
        if not isinstance(items, list):
            raise ConfigError("账号 JSON 应为数组或包含 accounts 数组的对象")
        values = [
            next((item[key] for key in ("token", "panelToken", "access", "key")
                  if item.get(key)), "") if isinstance(item, dict) else ""
            for item in items
        ]
    else:
        values = [line.split("|", 1)[-1] for line in raw.splitlines()
                  if line.strip() and not line.lstrip().startswith("#")]
    accounts = []
    seen = set()
    for value in values:
        token = normalize_token(value)
        if not token or token not in seen:
            accounts.append(token)
        if token:
            seen.add(token)
    return accounts


def load_accounts(account_file):
    primary, legacy, file_variable = ACCOUNT_VARIABLES
    raw = env_text(primary) or env_text(legacy)
    if not raw:
        path = account_file or env_text(file_variable)
        if not path and Path("xingchi_accounts.txt").is_file():
            path = "xingchi_accounts.txt"
        if path:
            try:
                raw = Path(path).read_text(encoding="utf-8")
            except (OSError, ValueError):
                raise ConfigError("无法读取星驰账号文件") from None
    accounts = parse_accounts(raw)
    if not accounts:
        raise ConfigError("请配置 XINGCHI_TOKENS，或使用兼容的账号配置入口")
    return accounts


def parse_only(value, total):
    if not value.strip():
        return set(range(1, total + 1))
    selected = set()
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            start, separator, end = part.partition("-")
            low, high = sorted((int(start), int(end if separator else start)))
        except ValueError:
            raise ConfigError("账号筛选参数无效") from None
        if not 1 <= low <= high <= total:
            raise ConfigError("账号筛选序号超出范围")
        selected.update(range(low, high + 1))
    if not selected:
        raise ConfigError("账号筛选未选中任何账号")
    return selected


def validate_url(url, schemes, message, *, allow_credentials=False):
    try:
        parsed = urlsplit(url)
        if (not url.isascii() or any(char.isspace() or ord(char) < 32 for char in url)
                or parsed.scheme not in schemes or not parsed.hostname
                or parsed.query or parsed.fragment or parsed.port == 0
                or (not allow_credentials and "@" in parsed.netloc)):
            raise ValueError
    except ValueError:
        raise ConfigError(message) from None


def decimal_text(value, credentials):
    if isinstance(value, bool) or not isinstance(value, (int, str, Decimal)):
        return None
    text = str(value)
    if len(text) > 48:
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    if not number.is_finite() or abs(number.adjusted()) > 24:
        return None
    text = format(number, "f") if number else "0"
    text = text.rstrip("0").rstrip(".") if "." in text else text
    return None if any(token in text for token in credentials) else text


def response_objects(payload):
    data = payload.get("data")
    return (payload, data) if isinstance(data, dict) else (payload,)


def business_codes(payload):
    codes = set()
    preferred = ""
    for obj in response_objects(payload):
        for key in ("code", "reason", "error"):
            value = obj.get(key)
            if isinstance(value, dict):
                value = value.get("code") or value.get("type") or "ERROR"
            if value is not None and (value is not False or key == "code"):
                code = str(value).strip().upper()
                if code:
                    preferred = preferred or code
                    codes.add(code)
    return preferred, codes


def business_failed(payload, preferred_code):
    return preferred_code not in SUCCESS_CODES | {""} or any(
        obj.get("success") is False for obj in response_objects(payload)
    )


def safe_identity(payload, credentials):
    objects = list(response_objects(payload))
    for obj in tuple(objects):
        objects.extend(obj[key] for key in ("user", "profile", "account")
                       if isinstance(obj.get(key), dict))
    for key in ("nickname", "username", "display_name", "displayName", "public_uid", "publicUid", "uid"):
        for obj in objects:
            value = obj.get(key)
            if key in {"public_uid", "publicUid", "uid"} and type(value) is int:
                value = str(value)
            if (isinstance(value, str) and value.strip() and len(value) <= 128
                    and value.isprintable() and not PHONE.search(value)
                    and not any(token in value for token in credentials)
                    and not value.lower().startswith("bearer ")):
                return value
    return ""


def amount_from_claim(payload, credentials):
    data = response_objects(payload)[-1]
    amount = decimal_text(data.get("amount"), credentials)
    nested = data.get("status")
    if amount is None and isinstance(nested, dict):
        amount = decimal_text(nested.get("amount"), credentials)
    return amount


class XingchiClient:
    def __init__(self, base_url, proxy, credentials):
        self.url = base_url.rstrip("/") + CHECKIN_PATH
        self.credentials = credentials
        self.opener = build_opener(
            ProxyHandler({"https": proxy} if proxy else {}), NoRedirect()
        )

    def request(self, token, method):
        request = Request(
            self.url,
            method=method,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
                "User-Agent": "Xingchi-Daily/1.0",
            },
        )
        http_status = 0
        try:
            try:
                response = self.opener.open(request, timeout=HTTP_TIMEOUT)
            except HTTPError as error:
                response = error
            with response:
                http_status = response.getcode()
                if http_status in (401, 403):
                    raise RequestError("AUTH_EXPIRED", "控制面板登录已失效", http_status)
                if 300 <= http_status < 400:
                    raise RequestError("API_ERROR", "服务器返回重定向，请核对接口地址", http_status)
                raw = response.read(RESPONSE_LIMIT + 1)
        except (URLError, OSError, ValueError, HTTPException) as error:
            raise RequestError("UNCONFIRMED", "请求失败或超时", http_status) from error
        if len(raw) > RESPONSE_LIMIT:
            raise RequestError("UNCONFIRMED", "接口返回超过大小限制", http_status)
        try:
            payload = json.loads(raw, parse_float=Decimal)
        except (ValueError, RecursionError):
            payload = None
        if not isinstance(payload, dict):
            if http_status == 409 and method == "POST":
                payload = {}
            else:
                status = "UNCONFIRMED" if 200 <= http_status < 300 else "API_ERROR"
                raise RequestError(status, "接口未返回有效的 JSON 对象", http_status)
        preferred, codes = business_codes(payload)
        if codes & AUTH_CODES:
            raise RequestError("AUTH_EXPIRED", "控制面板登录已失效", http_status)
        return http_status, payload, preferred, codes

    def status(self, token):
        status, payload, preferred, _ = self.request(token, "GET")
        if not 200 <= status < 300 or business_failed(payload, preferred):
            raise RequestError("API_ERROR", "服务端拒绝查询签到状态", status)
        data = response_objects(payload)[-1]
        enabled, claimed = data.get("enabled"), data.get("claimed_today")
        if type(enabled) is not bool or type(claimed) is not bool:
            raise RequestError("UNCONFIRMED", "返回缺少有效的 enabled 或 claimed_today 状态", status)
        next_at = data.get("next_claim_at")
        return status, CheckinStatus(
            enabled, claimed, decimal_text(data.get("amount"), self.credentials),
            decimal_text(data.get("total_count"), self.credentials),
            decimal_text(data.get("total_amount"), self.credentials),
            next_at if isinstance(next_at, str) and DATE.fullmatch(next_at)
            and not any(token in next_at for token in self.credentials) else "",
            safe_identity(payload, self.credentials),
        )

    def claim(self, token):
        status, payload, preferred, codes = self.request(token, "POST")
        duplicate_code = "CHECKIN_ALREADY_CLAIMED"
        already = status == 409 or (
            200 <= status < 300 and duplicate_code in codes
            and preferred in SUCCESS_CODES | {duplicate_code, "409"}
        )
        if not already and (not 200 <= status < 300 or business_failed(payload, preferred)):
            raise RequestError("API_ERROR", "服务端拒绝签到请求", status)
        return status, already, amount_from_claim(payload, self.credentials)


class AccountRun:
    def __init__(self, index):
        self.index = index
        self.started = time.monotonic()
        self.stage_started = self.started
        self.steps = dict.fromkeys(ICONS, 0)
        self.completed_steps = 0
        self.payload = {
            "type": "account", "provider": PROVIDER, "index": index,
            "label": f"账号 {index}", "http_status": 0, "amount": None,
            "total_count": None, "total_amount": None, "next_claim_at": "", "details": [],
        }

    def start(self):
        self.stage_started = time.monotonic()
        log(f"账号 {self.index} · 阶段 {self.completed_steps + 1}/{len(STEP_NAMES)} "
            f"{STEP_NAMES[self.completed_steps]}")

    def step(self, state, message, http_status=0):
        self.steps[state] += 1
        name = STEP_NAMES[self.completed_steps]
        self.completed_steps += 1
        elapsed = time.monotonic() - self.stage_started
        http = f"（HTTP {http_status}）" if http_status else ""
        log(f"{ICONS[state]} 账号 {self.index} · 阶段 {self.completed_steps} "
            f"{name} · {message}{http} · {elapsed:.2f} 秒")

    def update(self, status, data):
        self.payload.update(
            http_status=status, amount=data.amount, total_count=data.total_count,
            total_amount=data.total_amount, next_claim_at=data.next_claim_at,
        )
        if data.identity:
            self.payload["label"] = data.identity
            log(f"账号 {self.index} · 服务端身份 {data.identity}")

    def finish(self, status, message):
        while self.completed_steps < len(STEP_NAMES):
            self.start()
            self.step("skipped", "无需执行")
        self.payload.update(status=status, ok=status in SUCCESS_STATUSES, message=message)
        result = {"ALREADY": "already", "INACTIVE": "skipped", "DRY_RUN": "skipped"}.get(
            status, "success" if self.payload["ok"] else "failed"
        )
        log(f"{ICONS[result]} 账号 {self.index} · {message} · "
            f"总任务 {len(STEP_NAMES)}，成功 {self.steps['success']}，"
            f"已完成 {self.steps['already']}，跳过 {self.steps['skipped']}，"
            f"失败 {self.steps['failed']} · {time.monotonic() - self.started:.2f} 秒")
        emit(self.payload)
        return self.payload


def run_account(run, token, client, query, dry_run, wait):
    run.start()
    if not token:
        run.step("failed", "令牌格式无效")
        return run.finish("CONFIG_ERROR", "账号配置无效")
    if dry_run:
        run.step("skipped", "预演已检查凭据格式，未发送请求")
        run.start()
        run.step("skipped", "只读查询不签到" if query else "预演不发送签到请求")
        return run.finish("DRY_RUN", "断网预演通过")

    try:
        status, before = client.status(token)
        run.update(status, before)
        claimed = "是" if before.claimed_today else "否"
        award = before.amount if before.amount is not None else "未返回"
        detail = f"活动{'已开启' if before.enabled else '未开启'}，今日已签 {claimed}，奖励 {award}"
        run.step("success", detail, status)
        if not before.enabled:
            return run.finish("INACTIVE", "服务端确认活动未开启")
        if query:
            run.payload["details"] = [f"今日已签：{claimed}", f"今日奖励：{award}"]
            return run.finish("QUERY", "服务端查询成功")
        run.start()
        if before.claimed_today:
            run.step("already", "服务端已确认今日签到，跳过领取")
            return run.finish("ALREADY", "今日已签到（服务端状态确认）")

        status, already, amount = client.claim(token)
        run.step("already" if already else "success",
                 "服务端返回重复签到状态，等待回读" if already else "签到请求已受理，等待回读",
                 status)
        run.start()
        if wait:
            time.sleep(wait)
        status, after = client.status(token)
        run.update(status, after)
        if amount is not None:
            run.payload["amount"] = amount
        if not after.claimed_today:
            raise RequestError("UNCONFIRMED", "回读显示 claimed_today 为 false", status)
        run.step("already" if already else "success", "服务端确认今日已签到", status)
        return run.finish("ALREADY" if already else "CLAIMED",
                          "今日已签到（服务端回读确认）" if already else "签到成功，服务端已确认今日签到")
    except RequestError as error:
        readback = run.completed_steps == 2
        run.step("failed", str(error), error.http_status)
        run.payload["http_status"] = error.http_status or run.payload["http_status"]
        if readback:
            status = "AUTH_EXPIRED" if error.status == "AUTH_EXPIRED" else "UNCONFIRMED"
            return run.finish(status, f"签到请求已发出，结果未确认：{error}")
        return run.finish(error.status, str(error))


PY_NOTIFY = """
import importlib.util
import pathlib
import runpy
import sys

title, body, directory, *files = sys.argv[1:]
sys.path.insert(0, directory)
if importlib.util.find_spec('notify') is not None:
    import notify
    send = getattr(notify, 'send', None)
    if callable(send):
        send(title, body)
        sys.exit(0)

for file in map(pathlib.Path, files):
    if file.is_file():
        sys.path.insert(0, str(file.parent))
        send = runpy.run_path(str(file)).get('send')
        if callable(send):
            send(title, body)
            sys.exit(0)
sys.exit(3)
"""

JS_NOTIFY = """
const [file, title, body] = process.argv.slice(1);
Promise.resolve()
  .then(() => require(file).sendNotify(title, body))
  .catch(() => { process.exitCode = 1; });
"""


def notification_enabled(disabled, script):
    switch = env_text("QINGLONG_NOTIFY", "auto").lower()
    if disabled or switch in DISABLED_VALUES:
        return False
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in ENABLED_VALUES
    names = {CATALOG_ID, script.name}
    for directory in NOTIFY_DIRS:
        if script.is_relative_to(directory):
            names.add(script.relative_to(directory).as_posix())
    return any(selector in names or fnmatch.fnmatchcase(script.name, selector)
               for selector in re.split(r"[,;\s]+", selection) if selector)


def send_notification(disabled, dry_run, body):
    script = Path(__file__).absolute()
    if not notification_enabled(disabled, script):
        return "已跳过"
    if dry_run:
        return "断网预演，已生成通知摘要"
    custom_dir = env_text("QINGLONG_NOTIFY_DIR")
    directories = (Path(custom_dir), *NOTIFY_DIRS) if custom_dir else NOTIFY_DIRS
    helper_env = {name: value for name, value in os.environ.items()
                  if not name.startswith("XINGCHI_")}
    options = dict(env=helper_env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=15, check=False)
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-c", PY_NOTIFY, TITLE, body, str(script.parent),
             *(str(directory / "notify.py") for directory in directories)], **options,
        )
        if result.returncode != 3:
            return "已调用青龙通知" if result.returncode == 0 else "青龙通知调用失败"
        node = shutil.which("node")
        if node:
            for directory in directories:
                helper = directory / "sendNotify.js"
                if helper.is_file():
                    result = subprocess.run(
                        [node, "-e", JS_NOTIFY, str(helper.resolve()), TITLE, body], **options,
                    )
                    return "已调用青龙通知" if result.returncode == 0 else "青龙通知调用失败"
    except (OSError, ValueError, subprocess.SubprocessError):
        return "青龙通知调用失败"
    return "未找到青龙通知组件"


def build_parser():
    parser = Parser(description=TITLE)
    parser.add_argument("--query", "--status", dest="query", action="store_true", help="只读查询签到状态")
    parser.add_argument("--only", default="", help="只处理指定账号序号，支持逗号和区间")
    parser.add_argument("--accounts-file", default="", help="指定兼容账号文件")
    parser.add_argument("--api-base", default="", help="指定受信任的 HTTPS 接口基址")
    parser.add_argument("--wait-seconds", type=float, help="签到和回读之间等待的秒数")
    parser.add_argument("--no-notify", action="store_true", help="关闭本次通知")
    parser.add_argument("--version", action="version", version="1.0.0")
    return parser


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


def main(argv=None):
    started = time.monotonic()
    started_at = datetime.now().astimezone().isoformat(timespec="seconds")
    dry_run = env_text("XINGCHI_DRY_RUN").lower() in ENABLED_VALUES
    log(f"========== {TITLE} ==========")
    log(f"🚀 开始时间 {started_at}")
    log("任务阶段 1/3 读取账号与运行配置")
    args = None
    accounts = []
    results = []
    steps = dict.fromkeys(ICONS, 0)
    config_error = ""
    mode = "断网预演" if dry_run else "正式签到"
    try:
        args = build_parser().parse_args(argv)
        if args.query:
            mode = "断网预演（只读查询）" if dry_run else "只读查询"
        accounts = load_accounts(args.accounts_file)
        selected = parse_only(args.only, len(accounts))
        base = args.api_base or env_text("XINGCHI_API_BASE") or API_BASE
        validate_url(base, {"https"}, "星驰接口基址必须是受信任的 HTTPS 地址")
        proxy = env_text("XINGCHI_PROXY")
        if proxy:
            validate_url(proxy, {"http"}, "代理需使用 HTTP CONNECT 地址", allow_credentials=True)
        try:
            wait = args.wait_seconds if args.wait_seconds is not None else float(
                env_text("XINGCHI_WAIT_SECONDS") or DEFAULT_WAIT
            )
        except ValueError:
            wait = DEFAULT_WAIT
        if not math.isfinite(wait) or wait >= TIMEOUT_MAX:
            raise ConfigError("回读等待秒数超出运行时支持范围")
    except ConfigError as error:
        config_error = str(error)
        selected = set()
    log(f"运行模式 {mode} · 已读取账号 {len(accounts)} · 本次执行 {len(selected)} · "
        f"耗时 {time.monotonic() - started:.2f} 秒")
    run_started = time.monotonic()
    log("任务阶段 2/3 执行账号任务")
    if config_error:
        log(f"❌ 配置错误 · {config_error}")
    else:
        credentials = tuple(token for token in accounts if token)
        client = None if dry_run else XingchiClient(base, proxy, credentials)
        for index in sorted(selected):
            run = AccountRun(index)
            results.append(run_account(run, accounts[index - 1], client, args.query, dry_run, max(0, wait)))
            for state, count in run.steps.items():
                steps[state] += count
    log(f"任务阶段 2/3 执行结束 · 耗时 {time.monotonic() - run_started:.2f} 秒")

    summary_started = time.monotonic()
    log("任务阶段 3/3 汇总结果与处理通知")
    counts = {}
    for result in results:
        status = result["status"]
        counts[status] = counts.get(status, 0) + 1
    failed = sum(1 for result in results if not result["ok"])
    succeeded = len(results) - failed
    summary = {
        "type": "SUMMARY", "provider": PROVIDER, "ok": bool(results) and not failed,
        "accounts": len(results), "claimed": counts.get("CLAIMED", 0),
        "already": counts.get("ALREADY", 0), "query": counts.get("QUERY", 0),
        "inactive": counts.get("INACTIVE", 0), "failed": failed, "status_counts": counts,
    }
    if config_error:
        summary["error"] = config_error
    emit(summary)

    if config_error or (failed and counts.get("CONFIG_ERROR") == len(results)):
        status, exit_code, label = "configuration-error", 2, "配置错误"
    elif failed:
        status, exit_code, label = ("partial-failure", 1, "部分失败") if succeeded else ("failure", 1, "失败")
    elif dry_run:
        status, exit_code, label = "dry-run", 0, "断网预演通过"
    else:
        status, exit_code, label = "success", 0, "成功"
    body = (f"任务状态 {label}\n账号总数 {len(results)}，成功 {succeeded}，失败 {failed}\n"
            f"签到领取 {summary['claimed']}，今日已签 {summary['already']}，"
            f"只读查询 {summary['query']}，活动未开启 {summary['inactive']}")
    if config_error:
        body += f"\n配置错误详情：{config_error}"
    footer, _ = random_text(dry_run=dry_run or status == "configuration-error", timeout=3.0)
    notification = send_notification(bool(args and args.no_notify), dry_run, body + "\n" + footer)
    finished_at = datetime.now().astimezone().isoformat(timespec="seconds")
    elapsed = round(time.monotonic() - started, 2)
    log(f"任务阶段 3/3 汇总结束 · 耗时 {time.monotonic() - summary_started:.2f} 秒")
    print("----------------------------------------")
    log(f"账号统计 · 总数 {len(results)} · 成功 {succeeded} · 失败 {failed}")
    log(f"子任务统计 · 总数 {sum(steps.values())} · 成功 {steps['success']} · "
        f"已完成 {steps['already']} · 跳过 {steps['skipped']} · 失败 {steps['failed']}")
    log(f"通知状态 {notification} · 总耗时 {elapsed:.2f} 秒")
    log(f"结束时间 {finished_at} · 最终状态 {label}")
    emit(dict(summary, status=status, mode=mode, succeeded=succeeded, steps=steps,
              started_at=started_at, finished_at=finished_at, elapsed_seconds=elapsed,
              notification=notification, exit_code=exit_code), "TASK_SUMMARY=")
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
