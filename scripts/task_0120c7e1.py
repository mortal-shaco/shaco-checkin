#!/usr/bin/env python3
# name: WorkBuddy 与 Trae 每日签到
# cron: 22 11 * * *
# qinglong-notification-tasks: 读取账号,检查会话,查询签到状态,签到或领取,查询积分,凭据到期提醒,活动到期提醒,积分到期台账
# SPDX-License-Identifier: MIT
# 上游：pangshiqi00/- 的 checkin.py（18a1f67971fb9b3ffc1392b603691d301dc464aa）。
# 上游 Trae 设备标识格式参考：baokun-l/trae-work-checkin。
# 到期台账与提醒参考：SIMON-WORLD/workbuddy-daily-credit 的 wb_daily_credit.py
# （b3b49dbf86aeda775cafbb1bce7573e92f7fb79e，MIT）。
# 加油站状态、积分字段与业务码参考：ccccplus/workbuddy-daily-checkin
# 的 scripts/workbuddy_daily_checkin.py（de6fde099bbfde677d1a6eb1a85bb192bda59f89，MIT）。
# WorkBuddy 已签到回执参考：yudaily-18/workbuddy-multi-signin 的 signin.py
# （6db4c8996d95ab4a9baefc6122484ec48ad1c52c，MIT）。原作者：88lin。
# 原仓库：https://github.com/88lin/workbuddy-auto-signin
# WorkBuddy 旧凭据格式、请求头和凭据到期提醒参考：sjtonghero-collab/workbuddy_checkin
# 的 workbuddy_checkin.py（872814117811182ab17d005be8ee62689918169a，MIT）。
# 上游署名仓库：https://github.com/yu-echo/workbuddy_checkin
# 签到日历与 WBIPC_RESULT 格式参考：cmh277/workbuddy-checkin-calendar
# 的 workbuddy-checkin/scripts/checkin-via-wbipc.js（431e24ac3c337638e664861a1a569822221a916b，MIT）。
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
"""青龙每日签到。账号配置每行一条，凭据和设备标识始终保留在本地配置中。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import asyncio
import base64
import builtins
from contextlib import ExitStack, contextmanager
from datetime import datetime, timedelta, timezone
from fnmatch import fnmatchcase
import hashlib
import importlib
import importlib.util
import inspect
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request


TITLE = "WorkBuddy 与 Trae 每日签到"
CATALOG_ID = "0120c7e102d3266a"
ACCOUNTS_ENV = "CHECKIN_ACCOUNTS"
LEGACY_ACCOUNTS_ENV = "WORKBUDDY_REFRESH_TOKEN"
DRY_RUN_ENV = "CHECKIN_DRY_RUN"
REFRESH_DIR_ENV = "CHECKIN_REFRESH_DIR"
STATE_DIR_ENV = "WORKBUDDY_STATE_DIR"
TRUE_VALUES = {"1", "true", "yes", "on"}
PRODUCTS = {"workbuddy": "WorkBuddy", "trae": "Trae"}
STAGES = ("读取账号", "检查会话", "查询签到状态", "签到或领取", "查询积分")
CREDENTIAL_STAGE = "凭据到期提醒"
CAMPAIGN_STAGE = "活动到期提醒"
LEDGER_STAGE = "积分到期台账"
NOTIFICATION_TASKS = (*STAGES, CREDENTIAL_STAGE, CAMPAIGN_STAGE, LEDGER_STAGE)
ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌"}
LABELS = {"success": "成功", "already": "已完成", "skipped": "跳过", "failed": "失败"}
IDENTITY_FIELDS = (
    "nickname", "nickName", "username", "userName", "displayName", "display_name",
    "screenName", "screen_name", "publicUid", "publicUID", "public_uid", "uid",
)
MAX_RESPONSE_BYTES = 1024 * 1024
MAX_LEDGER_BYTES = 256 * 1024
BEIJING = timezone(timedelta(hours=8))
REFRESH_MARGIN = 24 * 3600
CREDENTIAL_WARNING_DAYS = 7
WORKBUDDY_DOMAIN = "www.workbuddy.cn"
WORKBUDDY_ORIGIN = f"https://{WORKBUDDY_DOMAIN}"
WORKBUDDY_INACTIVE = "官方确认加油站活动未开放"
WORKBUDDY_ALREADY_CODES = {"10001", "409"}
WORKBUDDY_ACCOUNT_HEADERS = {
    "userId": "X-User-Id", "enterpriseId": "X-Enterprise-Id", "tenantId": "X-Tenant-Id",
}
WORKBUDDY_CLAIM_SKIPS = {
    "1002": "官方返回此账号无活动参与资格",
    "1003": "官方返回加油站活动已结束",
}
DEBUG = False


class StepError(Exception):
    def __init__(self, message, *, auth=False, limited=False, http_status=None):
        super().__init__(message)
        self.auth = auth
        self.limited = limited
        self.http_status = http_status


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def clock():
    return time.strftime("%H:%M:%S")


def log(message):
    print(f"[{clock()}] {message}", flush=True)


def is_dry_run():
    return os.environ.get(DRY_RUN_ENV, "").strip().lower() in TRUE_VALUES


def full_time():
    return time.strftime("%Y-%m-%d %H:%M:%S %z")


def as_object(value):
    return value if isinstance(value, dict) else {}


def credential(value):
    return (isinstance(value, str) and bool(value) and value.isascii()
            and all("!" <= char <= "~" for char in value))


def number(value):
    if type(value) in (int, float) and 0 <= value <= 1e15:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,15}(?:\.[0-9]{1,8})?", value):
        return float(value) if "." in value else int(value)
    return None


def timestamp(value):
    result = number(value)
    if result is None:
        raise StepError("expiresAt 必须为非负的秒或毫秒时间戳")
    return result / 1000 if result > 1e12 else result


def parse_account(line):
    product, separator, payload = line.partition("|")
    product = product.strip().lower()
    if not separator or product not in PRODUCTS:
        raise StepError("每行须使用 workbuddy|或 trae|开头，后接凭据 JSON")
    try:
        entry = json.loads(payload)
    except (ValueError, RecursionError):
        raise StepError("凭据 JSON 无法解析") from None
    if not isinstance(entry, dict) or not credential(entry.get("accessToken")):
        raise StepError("缺少格式有效的 accessToken")
    entry.pop("_legacyPhone", None)
    if entry.get("refreshToken") not in (None, "") and not credential(entry["refreshToken"]):
        raise StepError("refreshToken 格式无效")
    if product == "trae":
        device = entry.get("deviceId")
        if not isinstance(device, str) or not re.fullmatch(r"[0-9]{16}", device):
            raise StepError("Trae 需要同一账号客户端的 16 位数字 deviceId")
        uid = entry.get("userId")
        if uid not in (None, "") and (type(uid) not in (int, str) or not credential(str(uid))):
            raise StepError("Trae 的 userId 格式无效")
    else:
        for field in WORKBUDDY_ACCOUNT_HEADERS:
            value = entry.get(field)
            if value not in (None, "") and (type(value) not in (int, str) or not credential(str(value))):
                raise StepError(f"WorkBuddy 的 {field} 格式无效")
    entry["expiresAt"] = timestamp(entry.get("expiresAt", 0))
    return product, entry


def jwt_claims(token):
    # 本地标记仅用于构造兼容请求和提醒，服务端负责验证凭据。
    try:
        payload = token.split(".", 2)[1]
        decoded = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        return as_object(json.loads(decoded))
    except (IndexError, ValueError, RecursionError):
        return {}


def parse_legacy_account(line):
    phone, separator, pair = line.strip().partition(":")
    if separator:
        access, has_refresh_field, refresh = pair.partition(":")
        phone, access, refresh = phone.strip(), access.strip(), refresh.strip()
        if not has_refresh_field:
            raise StepError("旧凭据须使用 accessToken 或 手机号:accessToken:refreshToken 格式")
    else:
        phone, access, refresh = "", phone, ""
    if not credential(access) or (refresh and not credential(refresh)):
        raise StepError("旧凭据中的 accessToken 或 refreshToken 格式无效")
    return "workbuddy", {
        "accessToken": access, "refreshToken": refresh, "expiresAt": 0, "_legacyPhone": phone,
    }


def jwt_datetime(claims, key):
    seconds = number(claims.get(key))
    if seconds is not None:
        try:
            return datetime.fromtimestamp(seconds, BEIJING)
        except (OverflowError, OSError, ValueError):
            pass
    return None


def credential_reminder(entry):
    refresh = jwt_claims(entry["refreshToken"])
    expires_at = jwt_datetime(refresh, "exp")
    authenticated_at = jwt_datetime(refresh, "auth_time")
    if authenticated_at is None:
        authenticated_at = jwt_datetime(jwt_claims(entry["accessToken"]), "auth_time")
    if expires_at is None and authenticated_at is None:
        return "skipped", "本地凭据没有可读取的认证日期或到期时间"
    details = []
    if authenticated_at is not None:
        details.append(f"凭据认证日期 {authenticated_at.date().isoformat()}")
    if expires_at is not None:
        remaining = expires_at - datetime.now(BEIJING)
        expires_on = expires_at.date().isoformat()
        if remaining <= timedelta(0):
            details.append(f"⚠️ 刷新凭据已过期（{expires_on}），请更新账号配置")
        elif remaining < timedelta(days=CREDENTIAL_WARNING_DAYS):
            left = f"剩 {remaining.days} 天" if remaining.days else "剩不足 1 天"
            details.append(f"⚠️ 刷新凭据即将到期（{expires_on}，{left}），请更新账号配置")
        else:
            details.append(f"刷新凭据有效期至 {expires_on}（剩 {remaining.days} 天）")
    return "success", "本地凭据标记：" + "，".join(details)


def legacy_workbuddy_headers(token):
    headers = {"Accept": "application/json", "X-Domain": WORKBUDDY_DOMAIN}
    uid = jwt_claims(token).get("sub")
    if type(uid) in (str, int) and credential(str(uid)):
        headers["X-User-Id"] = str(uid)
    return headers


def http_json(label, url, headers, body=None, *, workbuddy_claim=False):
    request = urllib.request.Request(
        url, method="POST", data=json.dumps({} if body is None else body).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
    )
    opener = urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(request, timeout=15) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if DEBUG:
                log(f"{label} · HTTP {response.status}")
    except urllib.error.HTTPError as error:
        with error:
            if workbuddy_claim and error.code in (400, 409):
                # 已签到业务码仍需由调用方回查今日状态。
                try:
                    raw = error.read(MAX_RESPONSE_BYTES + 1)
                    receipt = json.loads(raw) if len(raw) <= MAX_RESPONSE_BYTES else None
                except (OSError, ValueError, RecursionError):
                    receipt = None
                code = as_object(receipt).get("code")
                if type(code) in (int, str) and str(code) in WORKBUDDY_ALREADY_CODES:
                    return {"code": code}
        raise StepError(f"{label}返回 HTTP {error.code}",
                        auth=error.code in (401, 403), http_status=error.code) from None
    except (OSError, ValueError):
        raise StepError(f"{label}网络请求失败或超时") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise StepError(f"{label}响应超过大小限制")
    try:
        result = json.loads(raw)
    except (ValueError, RecursionError):
        raise StepError(f"{label}响应无法解析") from None
    if result is None and workbuddy_claim:
        return None
    if not isinstance(result, dict):
        raise StepError(f"{label}响应结构不符")
    return result


def trae_uid(token):
    # JWT 内的用户 ID 只用于刷新请求，不用作展示身份。
    envelope = jwt_claims(token)
    data = as_object(envelope.get("data"))
    value = data.get("id") or data.get("UserID") or envelope.get("UserID") or envelope.get("userId")
    return str(value) if type(value) in (str, int) and credential(str(value)) else ""


def response_error(response, product):
    code = response.get("code")
    metadata = as_object(response.get("ResponseMetadata"))
    if product == "trae" and str(code) == "9074":
        return StepError("Trae 返回业务码 9074，暂时无法领取", limited=True)
    message = response.get("message") or response.get("msg")
    if str(code) in {"1001", "12153"} or (
        isinstance(message, str) and "Offline user session not found" in message
    ):
        return StepError("会话认证失败，请更新账号凭据", auth=True)
    if ("code" in response and (type(code) not in (int, str) or str(code) not in {"0", "200"})) or (
        response.get("success") is False or response.get("error") or metadata.get("Error")
        or as_object(as_object(response.get("data")).get("Response")).get("Error")
    ):
        return StepError("接口拒绝操作，未验证业务成功")
    return None


def explicit_success(response, product):
    if response_error(response, product) is not None:
        return False
    data = as_object(response.get("data") or response.get("Result"))
    return str(response.get("code")) in {"0", "200"} or response.get("success") is True or (
        product == "trae" and data.get("success") is True
    )


def points_from(data, fields):
    for field in fields:
        value = number(data.get(field))
        if value is not None:
            return value
    return None


def workbuddy_status_detail(data, secrets):
    fields = (
        ("today_credit", "今日积分"),
        ("daily_credit", "每日额度"),
        ("total_credits", "累计签到积分"),
        ("streak_days", "连续签到天数"),
    )
    details = []
    for field in ("theme_name", "activity_name"):
        value = data.get(field)
        name = safe_display_text(value, secrets) if isinstance(value, str) else None
        if name is not None:
            details.append(f"活动 {name}")
            break
    for field, label in fields:
        value = number(data.get(field))
        if value is not None:
            details.append(f"{label} {value}")
    return details


def safe_display_text(value, secrets):
    if type(value) not in (str, int):
        return None
    text = str(value)
    if not text.strip() or len(text) > 160 or len(text.splitlines()) != 1:
        return None
    if any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in text):
        return None
    if any(isinstance(secret, str) and secret and secret in text for secret in secrets):
        return None
    if re.search(r"(?:\+?86[ -]?)?1[3-9](?:[ -]?\d){9}(?!\d)|eyJ[\w-]+\.[\w-]+\.", text):
        return None
    return text


def safe_identity(response, secrets):
    data = as_object(response.get("data") or response.get("Result"))
    sources = [response, data]
    for root in (response, data):
        sources.extend(as_object(root.get(key)) for key in ("user", "user_info", "userInfo", "profile"))
    for field in IDENTITY_FIELDS:
        for source in sources:
            text = safe_display_text(source.get(field), secrets)
            if text is not None:
                return text
    return None


def expiry_date(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})?)?", value
    ):
        return None
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(value)
        return parsed.astimezone(BEIJING).date() if parsed.tzinfo else parsed.date()
    except (OverflowError, ValueError):
        return None


def ledger_root():
    directory = os.environ.get(STATE_DIR_ENV)
    if not directory:
        raise StepError(f"请为台账显式配置 {STATE_DIR_ENV}")
    root = Path(directory).expanduser()
    try:
        info = root.lstat()
    except OSError:
        raise StepError("台账目录不存在或无法访问") from None
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise StepError("台账目录须为当前用户拥有且权限为 0700 的实际目录")
    return root


@contextmanager
def open_ledger_file(path, flags):
    descriptor = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    with os.fdopen(descriptor, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise StepError("台账或锁文件权限不安全")
        yield stream


def read_ledger(path):
    try:
        with open_ledger_file(path, os.O_RDONLY) as stream:
            raw = stream.read(MAX_LEDGER_BYTES + 1)
    except FileNotFoundError:
        return []
    if len(raw) > MAX_LEDGER_BYTES:
        raise StepError("台账超过大小限制")
    try:
        entries = json.loads(raw)
    except (ValueError, RecursionError):
        raise StepError("台账无法解析") from None
    if not isinstance(entries, list):
        raise StepError("台账格式无效")
    ids = set()
    for entry in entries:
        if (not isinstance(entry, dict) or type(entry.get("id")) is not int
                or not 0 < entry["id"] < 10**15 or entry["id"] in ids
                or type(entry.get("amount")) is not int or not 0 <= entry["amount"] < 10**15
                or expiry_date(entry.get("expire_date")) is None):
            raise StepError("台账条目格式无效或编号重复")
        ids.add(entry["id"])
    return entries


def save_ledger(path, entries):
    payload = json.dumps(entries, ensure_ascii=True, indent=2).encode("utf-8")
    if len(payload) > MAX_LEDGER_BYTES:
        raise StepError("台账超过大小限制")
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".credits-")
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def beijing_today():
    return datetime.now(BEIJING).date()


def due_detail(entries):
    today = beijing_today()
    due = [entry for entry in entries if 0 <= (expiry_date(entry["expire_date"]) - today).days <= 7]
    detail = f"近 7 天内到期 {len(due)} 笔，合计 {sum(entry['amount'] for entry in due)} 积分"
    if due:
        due.sort(key=lambda entry: expiry_date(entry["expire_date"]))
        details = [f"#{entry['id']} {entry['amount']} 积分于 {expiry_date(entry['expire_date'])} 到期"
                   for entry in due[:5]]
        detail += "（" + "，".join(details) + ("，其余见台账" if len(due) > 5 else "") + "）"
    return detail


def public_ledger_text(text, secrets):
    if (not isinstance(text, str) or len(text) > 80
            or not re.fullmatch(r"[\w .·（）()\-]*", text)
            or re.search(r"[A-Za-z0-9_-]{20,}|(?:\d[ -]?){8,}|eyJ|token|cookie|session|bearer|device", text, re.I)
            or any(secret and secret in text for secret in secrets)):
        return ""
    return text


def ledger_listing(entries, as_json):
    rows, _ = account_rows()
    secrets = [entry.get(key) for _, entry, _ in rows
               for key in ("accessToken", "refreshToken", "deviceId", "_legacyPhone")]
    safe = []
    for entry in entries:
        item = {key: entry[key] for key in ("id", "amount", "expire_date")}
        item["type"] = public_ledger_text(entry.get("type"), secrets)
        item["source"] = public_ledger_text(entry.get("source"), secrets)
        created = expiry_date(entry.get("created"))
        if created:
            item["created"] = created.isoformat()
        safe.append(item)
    if as_json:
        print(json.dumps(safe, ensure_ascii=False, separators=(",", ":")))
    else:
        today = beijing_today()
        for item in safe:
            remaining = (expiry_date(item["expire_date"]) - today).days
            suffix = f"，{remaining} 天后到期" if remaining >= 0 else "，已到期"
            log(f"  #{item['id']} {item['type']} {item['amount']} 积分，{item['expire_date']}{suffix}")


def run_ledger(args, dry_run):
    if not os.environ.get(STATE_DIR_ENV):
        raise StepError(f"请为台账显式配置 {STATE_DIR_ENV}")
    if dry_run:
        return "skipped", "断网预演，台账命令参数已校验，未读取或写入文件"
    path = ledger_root() / "credits_expiry.json"
    if args.credits == "list":
        entries = read_ledger(path)
        ledger_listing(entries, args.json)
        return "success", f"已查询 {len(entries)} 条手工记录，{due_detail(entries)}"
    import fcntl

    with open_ledger_file(path.parent / "credits_expiry.lock", os.O_CREAT | os.O_RDWR) as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise StepError("台账正在由另一进程修改") from None
        entries = read_ledger(path)
        if args.credits == "add":
            entry_id = max((entry["id"] for entry in entries), default=0) + 1
            if entry_id >= 10**15:
                raise StepError("台账编号已达上限")
            entry = {"id": entry_id, "type": args.type, "amount": args.amount,
                     "expire_date": args.expire, "source": args.source or "", "created": beijing_today().isoformat()}
            entries.append(entry)
            detail = f"已添加编号 {entry_id}，{args.amount} 积分于 {args.expire} 到期"
        else:
            remaining = [entry for entry in entries if entry["id"] != args.id]
            if len(remaining) == len(entries):
                raise StepError("未找到指定台账条目")
            entries = remaining
            detail = f"已删除编号 {args.id}"
        save_ledger(path, entries)
    if args.json and args.credits == "add":
        ledger_listing([entry], True)
    return "success", detail


def campaign_reminder(account):
    if not account or account.campaign_end is None:
        return "skipped", "本次查询未取得明确的活动截止日期"
    remaining = (account.campaign_end - beijing_today()).days
    detail = f"加油站活动截止日期 {account.campaign_end.isoformat()}"
    if 0 <= remaining <= 3:
        detail += f"，还剩 {remaining} 天"
        return "success", detail
    return "skipped", detail + "，未到 3 天提醒窗口"


@contextmanager
def refresh_cache(directory, product, entry):
    """锁定账号缓存。目录必须由操作者显式选择且对其他用户不可访问。"""
    try:
        import fcntl
        root = Path(directory).expanduser()
        info = root.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise StepError("刷新缓存目录须为当前用户拥有且权限为 0700 的实际目录")
        seed = json.dumps([product, entry["accessToken"], entry["refreshToken"], entry.get("deviceId")])
        key = hashlib.sha256(seed.encode("utf-8")).hexdigest()
        cache = root / f"{key}.json"
        fd = os.open(root / f"{key}.lock", os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
        with os.fdopen(fd, "rb") as lock:
            info = os.fstat(lock.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise StepError("刷新锁文件权限不安全")
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise StepError("此账号已在另一进程中运行") from None

            try:
                fd = os.open(cache, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            except FileNotFoundError:
                saved = {}
            else:
                with os.fdopen(fd, "rb") as stream:
                    info = os.fstat(stream.fileno())
                    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                        raise StepError("刷新缓存文件权限不安全")
                    saved = json.loads(stream.read(32769))
                if (not isinstance(saved, dict) or not credential(saved.get("accessToken"))
                        or not credential(saved.get("refreshToken"))):
                    raise StepError("刷新缓存损坏，请更新账号配置")
                saved.pop("_legacyPhone", None)
                saved["expiresAt"] = timestamp(saved.get("expiresAt"))

            def save(data):
                fd, temporary = tempfile.mkstemp(dir=root, prefix=".checkin-")
                try:
                    with os.fdopen(fd, "w", encoding="utf-8") as stream:
                        json.dump(data, stream)
                        stream.flush()
                        os.fsync(stream.fileno())
                    os.replace(temporary, cache)
                    directory_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
                    try:
                        os.fsync(directory_fd)
                    finally:
                        os.close(directory_fd)
                finally:
                    Path(temporary).unlink(missing_ok=True)

            yield {**entry, **saved}, save
    except (ImportError, OSError, ValueError, RecursionError):
        raise StepError("无法安全读取或保存刷新缓存，请检查目录或更新凭据") from None


class Account:
    def __init__(self, product, entry, save, remind=False):
        self.product = product
        self.entry = entry
        self.save = save
        self.refreshed = False
        self.refresh_attempted = False
        self.identity = None
        self.remind = remind
        self.campaign_end = None
        self.checkin_status = {}
        self.checkin_receipt = {}
        self.secrets = [entry.get(key) for key in ("accessToken", "refreshToken", "deviceId")]
        self.secrets.append(entry.get("_legacyPhone"))
        if product == "workbuddy":
            self.secrets.extend(str(entry[key]) for key in ("enterpriseId", "tenantId")
                                if entry.get(key) not in (None, ""))

    def observe(self, response):
        if self.identity is None:
            self.identity = safe_identity(response, self.secrets)
            if self.identity is not None:
                log(f"  官方账号身份：{self.identity}")

    def refresh(self):
        if self.save is None or self.refresh_attempted:
            raise StepError("会话已失效或刷新不可用，请更新该账号的凭据", auth=True)
        self.refresh_attempted = True
        refresh_token = self.entry["refreshToken"]
        legacy = "_legacyPhone" in self.entry
        if self.product == "workbuddy":
            headers = {"User-Agent": "CLI/2.63.2 CodeBuddy/2.63.2",
                       "X-Refresh-Token": refresh_token, "X-Auth-Refresh-Source": "plugin"}
            body = {"refreshToken": refresh_token}
            if legacy:
                headers.update(legacy_workbuddy_headers(refresh_token))
                body = {}
            response = http_json("刷新会话", f"{WORKBUDDY_ORIGIN}/v2/plugin/auth/token/refresh", headers, body)
            data = as_object(response.get("data"))
            access = data.get("accessToken") or data.get("access_token")
            new_refresh = data.get("refreshToken") or data.get("refresh_token") or refresh_token
            lifetime = number(data.get("expiresIn") or data.get("expires_in")) or 7 * 24 * 3600
            expires_at = time.time() + lifetime
        else:
            uid = str(self.entry.get("userId") or trae_uid(self.entry["accessToken"]))
            response = http_json("刷新会话", "https://api.trae.com.cn/cloudide/api/v3/trae/oauth/ExchangeToken",
                                 {}, {"ClientID": "en1oxy7wnw8j9n", "ClientSecret": "-",
                                      "RefreshToken": refresh_token, "UserID": uid})
            data = as_object(response.get("Result") or response.get("data"))
            access = data.get("Token") or data.get("AccessToken") or data.get("access_token")
            new_refresh = data.get("RefreshToken") or data.get("refresh_token") or refresh_token
            expiry = data.get("TokenExpireAt") or data.get("expiresAt")
            expires_at = timestamp(expiry) if expiry else time.time() + 3600
        error = response_error(response, self.product)
        if (error or (legacy and str(response.get("code")) != "0")
                or not credential(access) or not credential(new_refresh)):
            raise StepError("刷新会话未返回有效凭据，请更新该账号的凭据", auth=True)
        updated = {"accessToken": access, "refreshToken": new_refresh, "expiresAt": expires_at}
        self.save(updated)
        self.entry.update(updated)
        self.secrets.extend((access, new_refresh))
        self.refreshed = True
        log("  已刷新会话并保存缓存")

    def prepare(self):
        expires_at = self.entry["expiresAt"]
        if self.save is not None and expires_at < time.time() + REFRESH_MARGIN:
            try:
                self.refresh()
            except StepError:
                if expires_at and expires_at <= time.time():
                    raise
                log("  ⚠️ 刷新未确认，尝试使用现有访问凭据")
        if not self.refreshed and expires_at and expires_at <= time.time():
            raise StepError("访问凭据已过期，请更新该账号的凭据")
        return "success", "会话参数已就绪"

    def request(self, action):
        label = {"status": "查询状态", "claim": "签到或领取", "points": "查询积分"}[action]
        if self.product == "workbuddy":
            path = {"status": "checkin-activity-status", "claim": "daily-checkin", "points": "get-user-resource"}
            access = self.entry["accessToken"]
            headers = {"Authorization": "Bearer " + access, "User-Agent": "CLI/2.63.2 CodeBuddy/2.63.2"}
            if "_legacyPhone" in self.entry:
                headers.update(legacy_workbuddy_headers(access))
            for field, header in WORKBUDDY_ACCOUNT_HEADERS.items():
                value = self.entry.get(field)
                if value not in (None, ""):
                    headers[header] = str(value)
            endpoint = f"/billing/meter/{path[action]}"
            try:
                return http_json(label, f"{WORKBUDDY_ORIGIN}/v2{endpoint}",
                                 headers, workbuddy_claim=action == "claim")
            except StepError as error:
                if action != "status" or error.http_status != 404:
                    raise
                log("  查询状态 · HTTP 404，切换到官方兼容查询路径")
                return http_json(label, f"{WORKBUDDY_ORIGIN}{endpoint}", headers)
        path = {"status": "ug/checkin_credits/status", "claim": "ug/checkin_credits/claim",
                "points": "pay/ide_user_ent_usage"}
        return http_json(label, "https://api.trae.cn/trae/api/v2/" + path[action],
                         {"Authorization": "Cloud-IDE-JWT " + self.entry["accessToken"],
                          "x-device-id": self.entry["deviceId"], "X-User-Region": "CN",
                          "User-Agent": "Trae/0.1.43"})

    def status(self, *, allow_refresh=True):
        for attempt in range(2):
            try:
                response = self.request("status")
                error = response_error(response, self.product)
                if error:
                    raise error
                data = as_object(response.get("data")) if self.product == "workbuddy" else response
                fields = ("today_checked_in", "checked_in") if self.product == "workbuddy" else ("checked_in",)
                flags = [data[field] for field in fields if field in data]
                valid_flags = bool(flags) and all(type(flag) is bool for flag in flags)
                inactive = self.product == "workbuddy" and data.get("active") is False
                if not valid_flags and not (inactive and explicit_success(response, self.product)):
                    raise StepError("状态响应缺少明确的今日签到标记")
                if valid_flags and any(flags):
                    state, detail = "already", "已确认今日完成"
                    if inactive:
                        detail += f"，{WORKBUDDY_INACTIVE}"
                elif inactive:
                    state, detail = "inactive", WORKBUDDY_INACTIVE
                else:
                    state, detail = "pending", "已确认今日尚未完成"
                if self.product == "workbuddy" and self.remind:
                    if inactive:
                        self.campaign_end = None
                    else:
                        self.campaign_end = expiry_date(data.get("end_time")) or self.campaign_end
                if self.product == "workbuddy":
                    self.checkin_status = data
                    detail = "，".join([detail, *workbuddy_status_detail(data, self.secrets)])
                self.observe(response)
                return state, detail
            except StepError as error:
                if not allow_refresh or not error.auth or attempt or self.save is None or self.refresh_attempted:
                    raise
                self.refresh()

    def claim(self, state):
        if state == "inactive":
            return "skipped", WORKBUDDY_INACTIVE
        if state == "already":
            return "already", "今日已签到或领取，已跳过写入"
        if state != "pending":
            raise StepError("未确认今日可签到或领取")
        workbuddy = self.product == "workbuddy"
        for attempt in range(1, 4):
            try:
                response = self.request("claim")
            except StepError as error:
                failure = error
                response = {}
            else:
                if response is None:
                    if self.status()[0] == "already":
                        return "already", "领取回执为空，状态接口确认今日已完成"
                    raise StepError("领取回执为空，状态接口未确认今日已完成")
                failure = response_error(response, self.product)

            code = str(response.get("code"))
            if workbuddy and failure and not failure.auth and code in WORKBUDDY_CLAIM_SKIPS:
                return "skipped", WORKBUDDY_CLAIM_SKIPS[code]
            if failure is None:
                if explicit_success(response, self.product):
                    self.observe(response)
                    data = as_object(response.get("data"))
                    if workbuddy and not data:
                        data = response
                    award = points_from(data, ("credit", "today_credit") if workbuddy else ("credit",))
                    streak = points_from(data, ("streak_days",))
                    detail = "签到成功" if workbuddy else "领取成功"
                    if award is not None:
                        detail += f"，获得 {award} 积分"
                    if streak is not None and (workbuddy or streak > 0):
                        detail += f"，连续 {streak} 天"
                    if workbuddy:
                        total = points_from(data, ("total_credits",))
                        if total is not None:
                            detail += f"，累计签到积分 {total}"
                    if workbuddy and data.get("is_streak_day") is True:
                        detail += "，触发连签奖励"
                    if workbuddy:
                        self.checkin_receipt = data
                    return "success", detail
                if self.status()[0] == "already":
                    return "already", "再次查询确认今日已完成"
                raise StepError("领取响应未确认业务成功")

            if attempt < 3 and failure.auth and self.save is not None and not self.refresh_attempted:
                self.refresh()
            elif attempt < 3 and failure.limited:
                wait = 20 * attempt
                log(f"  ⚠️ Trae 业务码 9074，等待 {wait} 秒后复查状态")
                time.sleep(wait)
            else:
                already_response = (workbuddy and code in WORKBUDDY_ALREADY_CODES) or self.already_hint(response)
                if not failure.auth and not failure.limited and already_response:
                    if self.status()[0] == "already":
                        return "already", "状态接口确认今日已完成"
                raise failure
            current, _ = self.status()
            if current == "inactive":
                return "skipped", WORKBUDDY_INACTIVE
            if current == "already":
                return "already", "重试前确认今日已完成"
        raise StepError("未确认领取成功")

    def read_checkin_calendar(self):
        # 兼容输出使用领取后的日历。读取失败时保留服务端成功回执。
        self.checkin_status = {}
        try:
            state, detail = self.status(allow_refresh=False)
        except StepError as error:
            log(f"  ⚠️ 回查签到日历未完成，使用领取回执（{error}）")
            return
        if state != "already":
            raise StepError("领取回执与回查状态不一致，未确认今日已签到")
        log(f"  ☑️ 回查 · {detail}")

    def checkin_result(self, state):
        result = {"state": state}
        if state not in {"success", "already", "pending", "inactive"}:
            return result
        status, receipt = self.checkin_status, self.checkin_receipt
        if state != "inactive" or status.get("today_checked_in") is False or status.get("checked_in") is False:
            result["today_checked_in"] = state in {"success", "already"}
        for field in ("streak_days", "total_credits"):
            value = points_from(status, (field,))
            if value is None:
                value = points_from(receipt, (field,))
            if value is not None:
                result[field] = value
        if state in {"success", "already"}:
            credit = points_from(receipt, ("credit", "today_credit"))
            if credit is None:
                credit = points_from(status, ("today_credit",))
            if credit is not None:
                result["credit"] = credit
        if state == "success":
            result["is_streak_day"] = receipt.get("is_streak_day") is True
        dates = status.get("checkin_dates")
        if isinstance(dates, list):
            result["checkin_dates"] = [
                value for value in dates if isinstance(value, str) and len(value) == 10
                and expiry_date(value) is not None and safe_display_text(value, self.secrets)
            ]
        return result

    @staticmethod
    def already_hint(response):
        response = as_object(response)
        message = response.get("message") or response.get("msg") or response.get("Message")
        return isinstance(message, str) and any(
            marker in message.lower() for marker in ("已签到", "已领取", "明日再来", "already checked", "already claimed")
        )

    def points(self):
        response = self.request("points")
        error = response_error(response, self.product)
        if error:
            raise error
        data = as_object(response.get("data") or response.get("Result"))
        detail = ""
        if self.product == "workbuddy":
            resource = as_object(as_object(data.get("Response")).get("Data"))
            total = points_from(resource, ("TotalDosage",))
            if total is None:
                total = points_from(data, ("credits", "totalCredits", "balance", "TotalCount"))
        else:
            packs = response.get("user_entitlement_pack_list")
            total = points_from(data, ("credits", "balance", "totalCredits", "workCredits"))
            if isinstance(packs, list) and packs:
                limits = []
                for index, value in enumerate(packs, 1):
                    pack = as_object(value)
                    quota = as_object(as_object(pack.get("entitlement_base_info")).get("quota") or pack.get("quota"))
                    limit = points_from(quota, ("credits_limit",))
                    if limit is not None:
                        limits.append((index, limit))
                if limits:
                    total = sum(limit for _, limit in limits)
                    detail = "（" + "，".join(f"权益包 {index}={limit}" for index, limit in limits[:3]) + "）"
        if total is None:
            raise StepError("响应未提供可验证的积分数值")
        self.observe(response)
        return "success", f"当前积分：{total}{detail}"


def account_rows():
    rows = []
    selected = {}
    source = os.environ.get(ACCOUNTS_ENV, "")
    parse = parse_account
    if not source.strip():
        source = os.environ.get(LEGACY_ACCOUNTS_ENV, "")
        parse = parse_legacy_account
    for line in source.split("\n"):
        if not line.strip():
            continue
        try:
            product, entry = parse(line)
        except StepError as error:
            rows.append(("", {}, str(error)))
            continue
        uid = entry.get("uid") if product == "workbuddy" else entry.get("userId")
        scope = ()
        if product == "workbuddy":
            scope = tuple(str(entry[field]) if entry.get(field) is not None else ""
                          for field in ("enterpriseId", "tenantId"))
        if type(uid) in (str, int) and uid:
            key = (product, scope, "uid", str(uid))
        else:
            key = (product, scope, "token", entry["accessToken"])
        index = len(rows)
        rows.append((product, entry, None))
        previous = selected.get(key)
        if previous is None or entry["expiresAt"] > rows[previous][1]["expiresAt"]:
            selected[key] = index
    return rows, set(selected.values())


def empty_stats():
    return {key: 0 for key in LABELS}


def elapsed(start):
    return f"{time.monotonic() - start:.2f} 秒"


def show_stats(counts):
    return f"总计 {sum(counts.values())}，" + "，".join(f"{LABELS[key]} {count}" for key, count in counts.items())


def record_task(results, name, operation, index=None):
    start = time.monotonic()
    try:
        result, detail = operation()
    except StepError as error:
        result, detail = "failed", str(error)
    except Exception:
        result, detail = "failed", "任务遇到未预期的本地或接口错误"
    results[name].append((index, result, detail))
    log(f"  {ICONS[result]} {detail}（{elapsed(start)}）")
    return result


def run_account(index, row, selected, dry_run, results, args):
    start = time.monotonic()
    product, entry, config_error = row
    counts = empty_stats()
    check_credential = product == "workbuddy" and bool(entry.get("refreshToken"))
    check_campaign = args.remind and product == "workbuddy"
    report_checkin = args.json and product == "workbuddy"
    report_state = "failed"
    account = None
    phases = list(STAGES)
    if check_credential:
        phases.append(CREDENTIAL_STAGE)
    if check_campaign:
        phases.append(CAMPAIGN_STAGE)
    log(f"账号 {index} · {PRODUCTS.get(product, '待校验')}")

    def stage(number, operation):
        name = phases[number - 1]
        log(f"  阶段 {number}/{len(phases)} · {name}")
        result = record_task(results, name, operation, index)
        counts[result] += 1
        return result != "failed"

    def check_config():
        if config_error:
            raise StepError(config_error)
        if not selected:
            return "skipped", "重复账号，保留有效期较晚的配置"
        return "success", "账号配置有效"

    def skip(detail, through=len(phases)):
        while sum(counts.values()) < through:
            stage(sum(counts.values()) + 1, lambda: ("skipped", detail))

    def check_credential_expiry(effective_entry):
        stage(len(STAGES) + 1, lambda: credential_reminder(effective_entry))

    if not stage(1, check_config):
        skip("账号配置无效")
        outcome = "failed"
    elif not selected:
        skip("重复账号")
        outcome = "skipped"
        report_state = "skipped"
    elif dry_run:
        if check_credential:
            skip("断网预演，仅校验本地账号配置", len(STAGES))
            check_credential_expiry(entry)
        skip("断网预演，仅校验本地账号配置")
        outcome = "success"
        report_state = "dry-run"
    else:
        with ExitStack() as stack:
            checkin_state = None

            def prepare():
                nonlocal account
                directory = os.environ.get(REFRESH_DIR_ENV, "")
                saved, save = entry, None
                if directory and entry.get("refreshToken") and not args.status:
                    saved, save = stack.enter_context(refresh_cache(directory, product, entry))
                account = Account(product, saved, save, args.remind)
                account.secrets.extend(entry.get(key) for key in ("accessToken", "refreshToken"))
                return account.prepare()

            def query_status():
                nonlocal checkin_state
                checkin_state, detail = account.status()
                return "success", detail

            def claim():
                nonlocal report_state
                outcome, detail = account.claim(checkin_state)
                if report_checkin and outcome == "success":
                    account.read_checkin_calendar()
                report_state = "inactive" if checkin_state == "inactive" else outcome
                return outcome, detail

            if not stage(2, prepare) or not stage(3, query_status):
                skip("前置阶段未成功", len(STAGES))
            elif args.status:
                report_state = checkin_state
                skip("仅查询签到状态", len(STAGES))
            elif stage(4, claim):
                stage(5, account.points)
            else:
                skip("前置阶段未成功", len(STAGES))
            if check_credential:
                check_credential_expiry(account.entry if account is not None else entry)
            if check_campaign:
                stage(len(phases), lambda: campaign_reminder(account))
        outcome = "failed" if counts["failed"] else "success"

    if report_checkin:
        record = account.checkin_result(report_state) if account else {"state": report_state}
        record["account"] = index
        print("WBIPC_RESULT:" + json.dumps(record, ensure_ascii=False, separators=(",", ":")), flush=True)
    log(f"账号 {index} · {ICONS[outcome]}{LABELS[outcome]} · {show_stats(counts)} · 耗时 {elapsed(start)}")
    return outcome


def notification_selected():
    value = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if value != "auto" and value not in TRUE_VALUES:
        return False
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return value in TRUE_VALUES
    path = Path(__file__).resolve().as_posix()
    filename = Path(path).name
    relative = path.split("/scripts/", 1)[-1] if "/scripts/" in path else filename
    return any(selector in {CATALOG_ID, relative, filename}
               or fnmatchcase(filename, selector)
               for selector in re.split(r"[,;\s]+", selection) if selector)


def panel_notifier(api):
    method = getattr(api, "systemNotify", None)
    return method if callable(method) else None


def send_summary(sender, body):
    try:
        result = sender(TITLE, body)
        if inspect.isawaitable(result):
            async def wait_for_result():
                return await result

            result = asyncio.run(wait_for_result())
        return result is not False
    except (Exception, SystemExit):
        return False


def notify_helper():
    if is_dry_run():
        return 0
    if not notification_selected():
        return 3
    body = sys.stdin.read(4096)
    sender = None
    try:
        sender = panel_notifier(importlib.import_module("QLAPI"))
    except (Exception, SystemExit):
        pass
    if sender is not None:
        return 0 if send_summary(sender, body) else 4
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
    except (Exception, SystemExit):
        pass
    if not callable(sender):
        custom_dir = os.environ.get("QINGLONG_NOTIFY_DIR")
        directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
        if custom_dir:
            directories.insert(0, Path(custom_dir))
        for directory in directories:
            path = directory / "notify.py"
            if not path.is_file():
                continue
            try:
                spec = importlib.util.spec_from_file_location("qinglong_notify", path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                sender = getattr(module, "send", None)
            except (Exception, SystemExit):
                continue
            if callable(sender):
                break
    if not callable(sender):
        return 3
    return 0 if send_summary(sender, body) else 4


def notify(summary, dry_run):
    if dry_run:
        return "预演已生成脱敏总结，未连接通知渠道"
    try:
        if not notification_selected():
            return "未启用"
        sender = panel_notifier(globals().get("QLAPI") or getattr(builtins, "QLAPI", None))
        if sender is not None:
            sent = []
            worker = threading.Thread(target=lambda: sent.append(send_summary(sender, summary)), daemon=True)
            worker.start()
            worker.join(timeout=20)
            if worker.is_alive():
                return "⚠️ 青龙接口通知超时"
            return "通知调用成功" if sent == [True] else "⚠️ 青龙接口通知失败"
        env = os.environ.copy()
        env.pop(ACCOUNTS_ENV, None)
        env.pop(LEGACY_ACCOUNTS_ENV, None)
        env.pop(REFRESH_DIR_ENV, None)
        env.pop(STATE_DIR_ENV, None)
        env["PYTHONIOENCODING"] = "utf-8"
        result = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--internal-notify"],
            input=summary, encoding="utf-8", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=env, timeout=20, check=False,
        )
    except (Exception, SystemExit):
        return "⚠️ 通知执行失败或超时"
    return {0: "通知调用成功", 3: "⚠️ 未找到青龙通知渠道"}.get(result.returncode, "⚠️ 通知发送失败")


def parse_args():
    parser = argparse.ArgumentParser(description=TITLE, allow_abbrev=False, exit_on_error=False)
    parser.add_argument("--debug", action="store_true", help="额外显示脱敏 HTTP 状态")
    parser.add_argument("--status", action="store_true", help="仅查询签到状态，跳过刷新、领取和积分查询")
    remind = parser.add_mutually_exclusive_group()
    remind.add_argument("--remind", action="store_true", help="检查 WorkBuddy 活动和手工积分台账的到期日")
    remind.add_argument("--no-remind", action="store_false", dest="remind", help="不检查到期提醒（默认）")
    parser.set_defaults(remind=False)
    parser.add_argument("--credits", choices=("list", "add", "remove"), help="查询、添加或删除本地积分台账条目")
    parser.add_argument("--type", help="台账积分类型")
    parser.add_argument("--amount", type=int, help="台账积分数")
    parser.add_argument("--expire", help="台账到期日期，格式为 YYYY-MM-DD")
    parser.add_argument("--source", help="台账来源备注")
    parser.add_argument("--id", type=int, help="要删除的台账编号")
    parser.add_argument("--json", action="store_true", help="输出 WorkBuddy 签到结果或手工台账的脱敏 JSON")
    try:
        args, unknown = parser.parse_known_args()
    except argparse.ArgumentError:
        return None
    add_values = (args.type, args.amount, args.expire, args.source)
    if unknown or (args.credits and (args.remind or args.status)):
        return None
    if args.credits == "add":
        if (args.id is not None or not args.type or args.amount is None or not 0 <= args.amount < 10**15
                or args.expire is None or len(args.expire) != 10 or expiry_date(args.expire) is None
                or any(text is not None and (len(text) > 80 or not text.isprintable())
                       for text in (args.type, args.source) if text != "")):
            return None
    elif any(value is not None for value in add_values):
        return None
    if args.credits == "remove":
        if args.id is None or not 0 < args.id < 10**15:
            return None
    elif args.id is not None:
        return None
    return args


def check_ledger(dry_run):
    if not os.environ.get(STATE_DIR_ENV):
        return "skipped", "未配置手工台账目录"
    if dry_run:
        return "skipped", "断网预演，未读取台账"
    return "success", due_detail(read_ledger(ledger_root() / "credits_expiry.json"))


def summarize_tasks(results):
    totals = empty_stats()
    details = {}
    for name, records in results.items():
        counts = empty_stats()
        for _, result, _ in records:
            counts[result] += 1
        if name in STAGES:
            for key, count in counts.items():
                totals[key] += count
        details[name] = {"success": counts["success"], "already_complete": counts["already"],
                         "skipped": counts["skipped"], "failed": counts["failed"]}
    return totals, details


def build_notification(counts, label, configuration_note, task_details, results):
    lines = [counts, f"最终状态：{label}"]
    if configuration_note:
        lines.append(configuration_note)
    for name, detail in task_details.items():
        lines.append(f"{name}：成功 {detail['success']}，已完成 {detail['already_complete']}，"
                     f"跳过 {detail['skipped']}，失败 {detail['failed']}")
    size = sum(len(line) + 1 for line in lines)
    for name, records in results.items():
        for index, result, detail in records:
            claim_skip = name == STAGES[3] and (
                detail == WORKBUDDY_INACTIVE or detail in WORKBUDDY_CLAIM_SKIPS.values()
            )
            if (result == "skipped" and not claim_skip) or (name in STAGES[:2] and result == "success"):
                continue
            prefix = f"账号 {index} · " if index is not None else ""
            line = f"{prefix}{name}：{detail}"
            size += len(line) + 1
            if size > 4000:
                lines.append("其余结果见任务日志。")
                return "\n".join(lines)
            lines.append(line)
    return "\n".join(lines)


def main():
    global DEBUG
    args = parse_args()
    DEBUG = bool(args and args.debug)
    start = time.monotonic()
    dry_run = is_dry_run()
    local = bool(args and args.credits)
    rows, selected = account_rows() if args and not local else ([], set())
    print(f"=== {TITLE} ===")
    log(f"开始时间：{full_time()}")
    operation_mode = " · 本地台账" if local else " · 只读状态" if args and args.status else ""
    log(f"运行模式：{'断网预演' if dry_run else '正式运行'}{operation_mode}")
    log(f"账号总数：{len(rows)}")
    accounts = {"success": 0, "failed": 0, "skipped": 0}
    results = {name: [] for name in NOTIFICATION_TASKS}
    for i, row in enumerate(rows):
        outcome = run_account(i + 1, row, i in selected, dry_run, results, args)
        accounts[outcome] += 1
    ledger_failed = False
    if local or (args and args.remind and any(rows[i][0] == "workbuddy" for i in selected)):
        log(f"阶段 1/1 · {LEDGER_STAGE}")
        operation = (lambda: run_ledger(args, dry_run)) if local else (lambda: check_ledger(dry_run))
        ledger_failed = record_task(results, LEDGER_STAGE, operation) == "failed"
    configuration_note = ""
    if args is None:
        configuration_note = "命令行选项无效，可用 --help 查看用法"
    elif not local and not rows:
        configuration_note = f"未配置 {ACCOUNTS_ENV} 或兼容变量 {LEGACY_ACCOUNTS_ENV}"
    if configuration_note:
        log(f"❌ {configuration_note}")
    if not local and not selected:
        status, exit_code, label = "configuration-error", 1, "配置错误"
    elif accounts["failed"] or ledger_failed:
        partial = bool(accounts["success"])
        status = "partial-failure" if partial else "failure"
        exit_code, label = 2, "任务失败"
        if partial:
            label = "部分账号失败" if accounts["failed"] else "部分任务失败"
    else:
        status = "dry-run" if dry_run else "success"
        exit_code, label = 0, "断网预演成功" if dry_run else "任务成功"
    totals = {"total": len(rows), **accounts}
    counts = f"账号总数 {len(rows)}，成功 {accounts['success']}，失败 {accounts['failed']}，跳过 {accounts['skipped']}"
    stages, details = summarize_tasks(results)
    body = build_notification(counts, label, configuration_note, details, results)
    delivery = notify(body, dry_run)
    print("----------------------------------------")
    log(f"任务统计：{counts}")
    log(f"子任务统计：{show_stats(stages)}")
    for name in (CREDENTIAL_STAGE, CAMPAIGN_STAGE, LEDGER_STAGE):
        if results[name]:
            detail = details[name]
            log(f"{name}：成功 {detail['success']}，已完成 {detail['already_complete']}，"
                f"跳过 {detail['skipped']}，失败 {detail['failed']}")
    log(f"总耗时：{elapsed(start)}")
    log(f"完成时间：{full_time()}")
    log(f"通知状态：{delivery}")
    log(f"最终状态：{label}")
    summary = {"status": status, "mode": "dry-run" if dry_run else "live", "exitCode": exit_code,
               "accounts": totals, "tasks": {"total": sum(stages.values()), **stages}, "task_details": details}
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    return exit_code


if __name__ == "__main__":
    sys.exit(notify_helper() if sys.argv[1:] == ["--internal-notify"] else main())
