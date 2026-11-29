#!/usr/bin/env python3
# name: WorkBuddy 与 Trae 每日签到
# cron: 22 11 * * *
# SPDX-License-Identifier: MIT
# 上游：pangshiqi00/- 的 checkin.py（18a1f67971fb9b3ffc1392b603691d301dc464aa）。
# 上游 Trae 设备标识格式参考：baokun-l/trae-work-checkin。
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
import fnmatch as _ql_notify_fnmatch
import os as _ql_notify_os
import re as _ql_notify_re
_ql_notify_raw = _ql_notify_os.environ.get("QINGLONG_NOTIFY")
if _ql_notify_raw is None or str(_ql_notify_raw).strip().lower() in {"", "auto"}:
    _ql_notify_selection = _ql_notify_os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if _ql_notify_selection is None:
        _ql_notify_enabled = False
    else:
        _ql_notify_selectors = [item.lower() for item in _ql_notify_re.split(r"[,;\s]+", _ql_notify_selection.strip()) if item]
        _ql_notify_identities = ('0120c7e102d3266a', 'scripts/task_0120c7e1.py', 'task_0120c7e1.py', 'task_0120c7e1')
        _ql_notify_enabled = any(
            _ql_notify_fnmatch.fnmatch(identity, selector)
            for selector in _ql_notify_selectors
            for identity in _ql_notify_identities
        )
    _ql_notify_os.environ["QINGLONG_NOTIFY"] = "1" if _ql_notify_enabled else "0"
# qinglong-notification-policy: end

import argparse
import base64
from contextlib import ExitStack, contextmanager
from fnmatch import fnmatchcase
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request


TITLE = "WorkBuddy 与 Trae 每日签到"
CATALOG_ID = "0120c7e102d3266a"
ACCOUNTS_ENV = "CHECKIN_ACCOUNTS"
DRY_RUN_ENV = "CHECKIN_DRY_RUN"
REFRESH_DIR_ENV = "CHECKIN_REFRESH_DIR"
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
PRODUCTS = {"workbuddy": "WorkBuddy", "trae": "Trae"}
STAGES = ("读取账号", "检查会话", "查询签到状态", "签到或领取", "查询积分")
ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌"}
LABELS = {"success": "成功", "already": "已完成", "skipped": "跳过", "failed": "失败"}
IDENTITY_FIELDS = (
    "nickname", "nickName", "username", "userName", "displayName", "display_name",
    "screenName", "screen_name", "publicUid", "publicUID", "public_uid", "uid",
)
MAX_RESPONSE_BYTES = 1024 * 1024
REFRESH_MARGIN = 24 * 3600
DEBUG = False


class StepError(Exception):
    def __init__(self, message, *, auth=False, limited=False):
        super().__init__(message)
        self.auth = auth
        self.limited = limited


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
    if entry.get("refreshToken") not in (None, "") and not credential(entry["refreshToken"]):
        raise StepError("refreshToken 格式无效")
    if product == "trae":
        device = entry.get("deviceId")
        if not isinstance(device, str) or not re.fullmatch(r"[0-9]{16}", device):
            raise StepError("Trae 需要同一账号客户端的 16 位数字 deviceId")
        uid = entry.get("userId")
        if uid not in (None, "") and (type(uid) not in (int, str) or not credential(str(uid))):
            raise StepError("Trae 的 userId 格式无效")
    entry["expiresAt"] = timestamp(entry.get("expiresAt", 0))
    return product, entry


def http_json(label, url, headers, body=None):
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
        error.close()
        raise StepError(f"{label}返回 HTTP {error.code}",
                        auth=error.code in (401, 403)) from None
    except (OSError, ValueError):
        raise StepError(f"{label}网络请求失败或超时") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise StepError(f"{label}响应超过大小限制")
    try:
        result = json.loads(raw)
    except (ValueError, RecursionError):
        raise StepError(f"{label}响应无法解析") from None
    if not isinstance(result, dict):
        raise StepError(f"{label}响应结构不符")
    return result


def trae_uid(token):
    # JWT 内的用户 ID 只用于刷新请求，不用作展示身份。
    try:
        payload = token.split(".")[1]
        decoded = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        envelope = as_object(json.loads(decoded))
        data = as_object(envelope.get("data"))
        value = data.get("id") or data.get("UserID") or envelope.get("UserID") or envelope.get("userId")
        return str(value) if type(value) in (str, int) and credential(str(value)) else ""
    except (IndexError, ValueError, RecursionError):
        return ""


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


def safe_identity(response, secrets):
    data = as_object(response.get("data") or response.get("Result"))
    sources = [response, data]
    for root in (response, data):
        sources.extend(as_object(root.get(key)) for key in ("user", "user_info", "userInfo", "profile"))
    for field in IDENTITY_FIELDS:
        for source in sources:
            value = source.get(field)
            if type(value) not in (str, int):
                continue
            text = str(value)
            if not text.strip() or len(text) > 160 or len(text.splitlines()) != 1:
                continue
            if any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in text):
                continue
            if any(secret and secret in text for secret in secrets):
                continue
            if re.search(r"(?:\+?86[ -]?)?1[3-9](?:[ -]?\d){9}(?!\d)|eyJ[\w-]+\.[\w-]+\.", text):
                continue
            return text
    return None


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
    def __init__(self, product, entry, save):
        self.product = product
        self.entry = entry
        self.save = save
        self.refreshed = False
        self.refresh_attempted = False
        self.identity = None
        self.secrets = [entry.get(key) for key in ("accessToken", "refreshToken", "deviceId")]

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
        if self.product == "workbuddy":
            response = http_json("刷新会话", "https://www.workbuddy.cn/v2/plugin/auth/token/refresh",
                                 {"User-Agent": "CLI/2.63.2 CodeBuddy/2.63.2",
                                  "X-Refresh-Token": refresh_token, "X-Auth-Refresh-Source": "plugin"},
                                 {"refreshToken": refresh_token})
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
        if error or not credential(access) or not credential(new_refresh):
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
            return http_json(label, "https://www.workbuddy.cn/v2/billing/meter/" + path[action],
                             {"Authorization": "Bearer " + self.entry["accessToken"],
                              "User-Agent": "CLI/2.63.2 CodeBuddy/2.63.2"})
        path = {"status": "ug/checkin_credits/status", "claim": "ug/checkin_credits/claim",
                "points": "pay/ide_user_ent_usage"}
        return http_json(label, "https://api.trae.cn/trae/api/v2/" + path[action],
                         {"Authorization": "Cloud-IDE-JWT " + self.entry["accessToken"],
                          "x-device-id": self.entry["deviceId"], "X-User-Region": "CN",
                          "User-Agent": "Trae/0.1.43"})

    def status(self):
        for attempt in range(2):
            try:
                response = self.request("status")
                error = response_error(response, self.product)
                if error:
                    raise error
                data = as_object(response.get("data")) if self.product == "workbuddy" else response
                fields = ("today_checked_in", "checked_in") if self.product == "workbuddy" else ("checked_in",)
                flags = [data[field] for field in fields if field in data]
                if not flags or any(type(flag) is not bool for flag in flags):
                    raise StepError("状态响应缺少明确的今日签到标记")
                self.observe(response)
                return any(flags)
            except StepError as error:
                if not error.auth or attempt or self.save is None or self.refresh_attempted:
                    raise
                self.refresh()

    def claim(self, checked):
        if checked:
            return "already", "今日已签到或领取，已跳过写入"
        for attempt in range(1, 4):
            try:
                response = self.request("claim")
            except StepError as error:
                failure = error
                response = {}
            else:
                failure = response_error(response, self.product)

            if failure is None:
                if explicit_success(response, self.product):
                    self.observe(response)
                    data = as_object(response.get("data"))
                    award = points_from(data, ("credit",))
                    streak = points_from(data, ("streak_days",))
                    detail = "签到成功" if self.product == "workbuddy" else "领取成功"
                    if award is not None:
                        detail += f"，获得 {award} 积分"
                    if streak:
                        detail += f"，连续 {streak} 天"
                    return "success", detail
                if self.status():
                    return "already", "再次查询确认今日已完成"
                raise StepError("领取响应未确认业务成功")

            if attempt < 3 and failure.auth and self.save is not None and not self.refresh_attempted:
                self.refresh()
            elif attempt < 3 and failure.limited:
                wait = 20 * attempt
                log(f"  ⚠️ Trae 业务码 9074，等待 {wait} 秒后复查状态")
                time.sleep(wait)
            else:
                if not failure.auth and not failure.limited and self.already_hint(response) and self.status():
                    return "already", "状态接口确认今日已完成"
                raise failure
            if self.status():
                return "already", "重试前确认今日已完成"
        raise StepError("未确认领取成功")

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
    for line in os.environ.get(ACCOUNTS_ENV, "").split("\n"):
        if not line.strip():
            continue
        try:
            product, entry = parse_account(line)
        except StepError as error:
            rows.append(("", {}, str(error)))
            continue
        uid = entry.get("uid") if product == "workbuddy" else entry.get("userId")
        if type(uid) in (str, int) and uid:
            key = (product, "uid", str(uid))
        else:
            key = (product, "token", entry["accessToken"])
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


def run_account(index, row, selected, dry_run):
    start = time.monotonic()
    product, entry, config_error = row
    counts = empty_stats()
    log(f"账号 {index} · {PRODUCTS.get(product, '待校验')}")

    def stage(number, operation):
        phase_start = time.monotonic()
        log(f"  阶段 {number}/{len(STAGES)} · {STAGES[number - 1]}")
        try:
            result, detail = operation()
        except StepError as error:
            result, detail = "failed", str(error)
        except Exception:
            result, detail = "failed", "任务遇到未预期的本地或接口错误"
        counts[result] += 1
        log(f"  {ICONS[result]} {detail}（{elapsed(phase_start)}）")
        return result != "failed"

    def check_config():
        if config_error:
            raise StepError(config_error)
        if not selected:
            return "skipped", "重复账号，保留有效期较晚的配置"
        return "success", "账号配置有效"

    def skip(detail):
        while sum(counts.values()) < len(STAGES):
            stage(sum(counts.values()) + 1, lambda: ("skipped", detail))

    if not stage(1, check_config):
        skip("账号配置无效")
        outcome = "failed"
    elif not selected:
        skip("重复账号")
        outcome = "skipped"
    elif dry_run:
        skip("断网预演，仅校验本地账号配置")
        outcome = "success"
    else:
        with ExitStack() as stack:
            account = None
            checked = False

            def prepare():
                nonlocal account
                directory = os.environ.get(REFRESH_DIR_ENV, "")
                saved, save = entry, None
                if directory and entry.get("refreshToken"):
                    saved, save = stack.enter_context(refresh_cache(directory, product, entry))
                account = Account(product, saved, save)
                account.secrets.extend(entry.get(key) for key in ("accessToken", "refreshToken"))
                return account.prepare()

            def query_status():
                nonlocal checked
                checked = account.status()
                return "success", "已确认今日完成" if checked else "已确认今日尚未完成"

            if stage(2, prepare) and stage(3, query_status) and stage(4, lambda: account.claim(checked)):
                stage(5, account.points)
            else:
                skip("前置阶段未成功")
        outcome = "failed" if counts["failed"] else "success"

    log(f"账号 {index} · {ICONS[outcome]}{LABELS[outcome]} · {show_stats(counts)} · 耗时 {elapsed(start)}")
    return outcome, counts


def notification_selected():
    value = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if value in FALSE_VALUES:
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


def notify_helper():
    if is_dry_run():
        return 0
    enabled = None
    try:
        enabled = getattr(importlib.import_module("notify"), "send", None)
    except (Exception, SystemExit):
        pass
    if not callable(enabled):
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
                enabled = getattr(module, "send", None)
            except (Exception, SystemExit):
                continue
            if callable(enabled):
                break
    if not callable(enabled):
        return 3
    try:
        body = sys.stdin.read(4096)
        return 4 if enabled(TITLE, body) is False else 0
    except (Exception, SystemExit):
        return 4


def notify(summary, dry_run):
    if dry_run:
        return "预演已生成脱敏总结，未连接通知渠道"
    try:
        if not notification_selected():
            return "未启用"
        env = os.environ.copy()
        env.pop(ACCOUNTS_ENV, None)
        env.pop(REFRESH_DIR_ENV, None)
        env["PYTHONIOENCODING"] = "utf-8"
        result = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--internal-notify"],
            input=summary, encoding="utf-8", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=env, timeout=20, check=False,
        )
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
        return "⚠️ 通知执行失败或超时"
    return {0: "通知调用成功", 3: "⚠️ 未找到 Qinglong notify.py"}.get(result.returncode, "⚠️ 通知发送失败")


def main():
    global DEBUG
    parser = argparse.ArgumentParser(description=TITLE, allow_abbrev=False, exit_on_error=False)
    parser.add_argument("--debug", action="store_true", help="额外显示脱敏 HTTP 状态")
    invalid_args = False
    try:
        args, unknown = parser.parse_known_args()
        DEBUG = args.debug
        invalid_args = bool(unknown)
    except argparse.ArgumentError:
        invalid_args = True
    start = time.monotonic()
    dry_run = is_dry_run()
    rows, selected = ([], set()) if invalid_args else account_rows()
    print(f"=== {TITLE} ===")
    log(f"开始时间：{full_time()}")
    log(f"运行模式：{'断网预演' if dry_run else '正式运行'}")
    log(f"账号总数：{len(rows)}")
    accounts = {"success": 0, "failed": 0, "skipped": 0}
    stages = empty_stats()
    for i, row in enumerate(rows):
        outcome, counts = run_account(i + 1, row, i in selected, dry_run)
        accounts[outcome] += 1
        for key in stages:
            stages[key] += counts[key]
    if invalid_args:
        log("❌ 命令行选项无效")
    elif not rows:
        log(f"❌ 未配置 {ACCOUNTS_ENV}")
    if not selected:
        status, exit_code, label = "configuration-error", 1, "配置错误"
    elif accounts["failed"]:
        partial = bool(accounts["success"])
        status = "partial-failure" if partial else "failure"
        exit_code, label = 2, "部分账号失败" if partial else "任务失败"
    else:
        status = "dry-run" if dry_run else "success"
        exit_code, label = 0, "断网预演成功" if dry_run else "任务成功"
    totals = {"total": len(rows), **accounts}
    counts = f"账号总数 {len(rows)}，成功 {accounts['success']}，失败 {accounts['failed']}，跳过 {accounts['skipped']}"
    delivery = notify(f"{label}\n{counts}\n子任务：{show_stats(stages)}", dry_run)
    print("----------------------------------------")
    log(f"任务统计：{counts}")
    log(f"子任务统计：{show_stats(stages)}")
    log(f"总耗时：{elapsed(start)}")
    log(f"完成时间：{full_time()}")
    log(f"通知状态：{delivery}")
    log(f"最终状态：{label}")
    summary = {"status": status, "mode": "dry-run" if dry_run else "live", "exitCode": exit_code,
               "accounts": totals, "tasks": {"total": sum(stages.values()), **stages}}
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    return exit_code


if __name__ == "__main__":
    sys.exit(notify_helper() if sys.argv[1:] == ["--internal-notify"] else main())
