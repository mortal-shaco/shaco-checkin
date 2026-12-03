#!/usr/bin/env python3
# name: Trustoken 每日签到与奖励
# cron: 10 11 * * *
# SPDX-License-Identifier: MIT
# 改编自 L0NE-6/Trustoken-Daily 的 trustoken_daily.py
# https://github.com/L0NE-6/Trustoken-Daily/tree/24cb94b02b0765afac8fc7ffcf585a16cee112fd
"""在青龙中运行 Trustoken 每日签到和奖励领取。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
from collections import Counter
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from fnmatch import fnmatchcase
from http.cookiejar import CookieJar
import http.client
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import (
    HTTPCookieProcessor, HTTPRedirectHandler, ProxyHandler, Request, build_opener,
)


TITLE = "Trustoken 每日签到与奖励"
VERSION = "1.0.0"
CATALOG_ID = "fb56d919f60646af"
BASE = "https://www.trustoken.cn"
SELF_PATH = "/api/user/self"
CHECKIN_STATUS_PATH = "/api/user/checkin/status"
CHECKIN_PATH = "/api/user/checkin"
DAILY_TASKS_PATH = "/api/user/daily_tasks/status"
DAILY_CLAIM_PATH = "/api/user/daily_tasks/claim"
TIMEOUT = 20
MAX_RESPONSE = 1024 * 1024
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}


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


class TrustokenError(Exception):
    """只使用脚本定义的脱敏诊断信息。"""


class ApiError(TrustokenError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class Account:
    label: str
    token: str = ""
    uid: str = ""
    error: str = ""


@dataclass
class Counts:
    success: int = 0
    alreadyComplete: int = 0
    skipped: int = 0
    failed: int = 0

    def add(self, other):
        for key, value in asdict(other).items():
            setattr(self, key, getattr(self, key) + value)

    def record(self):
        values = asdict(self)
        return {"total": sum(values.values()), **values}


@dataclass
class AccountResult:
    account: Account
    ok: bool
    outcome: str
    message: str
    credit: float = 0
    detail: dict = field(default_factory=dict)
    counts: Counts = field(default_factory=Counts)
    configuration_error: bool = False


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


@contextmanager
def stage(label, number, name):
    start = time.monotonic()
    log(f"{label} · 阶段 {number} · {name}")
    try:
        yield
    finally:
        log(f"{label} · 阶段 {number}结束 · {time.monotonic() - start:.2f} 秒")


def env(name):
    return os.getenv(name, "").strip()


def parse_accounts(raw, default_uid=""):
    accounts = []
    for line in raw.split("\n"):
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        label = f"TRUSTOKEN-{len(accounts) + 1}"
        uid, token = default_uid, entry
        prefix, colon, remaining = entry.partition(":")
        if colon and (not prefix.strip() or re.fullmatch(r"[0-9]+", prefix.strip())):
            uid, token = prefix.strip() or default_uid, remaining
        elif "|" in entry:
            _, _, token = entry.partition("|")
            legacy_token, separator, suffix = token.rpartition("|")
            if separator and re.fullmatch(r"[0-9]*", suffix.strip()):
                token, uid = legacy_token, suffix.strip() or default_uid
        token = token.strip()
        if token[:7].lower() == "bearer ":
            token = token[7:].strip()
        if not re.fullmatch(r"[ -~]{1,4096}", token):
            accounts.append(Account(label, error="访问令牌为空、过长或含无效字符"))
        elif uid and not re.fullmatch(r"[0-9]{1,64}", uid):
            accounts.append(Account(label, error="用户编号必须为数字"))
        else:
            accounts.append(Account(label, token, uid))
    return accounts


class Session:
    def __init__(self, account):
        self.opener = build_opener(ProxyHandler({}), NoRedirect(), HTTPCookieProcessor(CookieJar()))
        self.headers = {
            "Authorization": f"Bearer {account.token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "AiPy/2.1.1",
        }
        if account.uid:
            self.headers["New-Api-User"] = account.uid

    def request(self, method, path, *, body=None, soft=False):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        request = Request(BASE + path, data=data, headers=self.headers, method=method)
        try:
            with self.opener.open(request, timeout=TIMEOUT) as response:
                content = response.read(MAX_RESPONSE + 1)
        except HTTPError as exc:
            with exc:
                raise ApiError(f"接口返回 HTTP {exc.code}") from None
        except (URLError, OSError, http.client.HTTPException):
            raise TrustokenError("网络请求失败或超时") from None
        if len(content) > MAX_RESPONSE:
            raise TrustokenError("接口响应超过大小限制")
        try:
            payload = json.loads(content)
        except (ValueError, RecursionError):
            raise TrustokenError("接口返回无效 JSON") from None
        if not isinstance(payload, dict):
            raise TrustokenError("接口响应不是 JSON 对象")
        if not soft and payload.get("success", True) is not True:
            raise ApiError("接口未确认业务成功")
        return payload


def response_data(payload):
    return payload.get("data", payload)


def looks_like_phone(value):
    if re.search(r"(?<!\d)(?:\+?86[ -]?)?1[3-9]\d{9}(?!\d)", value):
        return True
    compact = re.sub(r"[ ()-]", "", value)
    return bool(re.fullmatch(r"\+[0-9]{7,15}|(?:86)?1[3-9][0-9]{9}", compact))


def account_profile(session, account, tokens):
    try:
        data = response_data(session.request("GET", SELF_PATH))
        if not isinstance(data, dict):
            raise TrustokenError("账号资料缺少有效对象")
    except TrustokenError:
        if account.uid:
            log("⚠️ 暂未取得账号资料，使用已配置的用户编号查询业务状态")
            return
        raise
    value = data.get("id") or data.get("user_id")
    uid = str(value) if isinstance(value, (str, int)) and not isinstance(value, bool) else ""
    if not re.fullmatch(r"[0-9]{1,64}", uid):
        if not account.uid:
            raise TrustokenError("账号资料缺少有效用户编号")
    elif account.uid and int(uid) != int(account.uid):
        raise ApiError("账号资料中的用户编号与配置不一致")
    elif not account.uid:
        session.headers["New-Api-User"] = uid

    log("✅ 账号资料查询成功")
    for key in ("display_name", "nickname", "username", "public_uid"):
        identity = data.get(key)
        if key == "public_uid" and type(identity) is int:
            identity = str(identity)
        if (
            isinstance(identity, str) and identity.strip() and identity.isprintable()
            and not any(token in identity for token in tokens)
            and not looks_like_phone(identity)
        ):
            log(f"账号身份 · {identity}")
            break


def checked_in(session):
    data = response_data(session.request("GET", CHECKIN_STATUS_PATH))
    if not isinstance(data, dict) or not isinstance(data.get("checked_in_today"), bool):
        raise TrustokenError("签到状态缺少布尔字段 checked_in_today")
    return data["checked_in_today"]


def reward(payload):
    data = response_data(payload)
    if isinstance(data, dict):
        for key in ("total_reward", "reward", "reward_amount"):
            try:
                amount = float(data.get(key) or 0)
            except (TypeError, ValueError, OverflowError):
                continue
            if math.isfinite(amount) and amount > 0:
                return amount
    return 0.0


def run_checkin(session, result):
    if checked_in(session):
        result.counts.alreadyComplete += 1
        result.detail["checkin"] = {"outcome": "done", "checked_in_today": True}
        log("☑️ 签到状态确认今日已签到")
        return
    log("查询确认今日未签到，提交一次签到")
    response = {}
    try:
        response = session.request("POST", CHECKIN_PATH, soft=True)
        if response.get("success") is not True:
            log("⚠️ 签到提交未明确确认成功，查询最终状态")
    except TrustokenError as exc:
        log(f"⚠️ 签到提交结果未确认 · {exc}，查询最终状态")
    if not checked_in(session):
        raise ApiError("签到回读仍显示今日未签到")
    amount = reward(response)
    result.credit += amount
    result.counts.success += 1
    result.detail["checkin"] = {"outcome": "claimed", "checked_in_today": True, "reward": amount}
    log(f"✅ 签到回读确认完成 · 本次报告奖励 {amount:g}")


def daily_tasks(session):
    data = response_data(session.request("GET", DAILY_TASKS_PATH))
    rows = data.get("tasks") if isinstance(data, dict) else None
    if not isinstance(rows, list) or any(
        not isinstance(row, dict) or not isinstance(row.get("status"), str)
        or not row["status"].strip() for row in rows
    ):
        raise TrustokenError("每日任务清单缺少有效任务状态")
    return rows


def task_done(task):
    status = task["status"].lower()
    if status in {"claimed", "completed", "complete", "done"}:
        return True
    if status in {"claimable", "in_progress", "locked"}:
        return False
    try:
        progress, target = float(task["progress"]), float(task["target"])
        return math.isfinite(progress) and math.isfinite(target) and 0 < target <= progress
    except (KeyError, TypeError, ValueError, OverflowError):
        return False


def task_key(task):
    value = task.get("task_type")
    return str(value).strip() if type(value) in (str, int) else ""


def task_view(tasks):
    safe_states = {"claimed", "completed", "complete", "done", "claimable", "in_progress", "locked"}
    rows = []
    for task in tasks:
        state = task["status"].lower()
        row = {"status": state if state in safe_states else None}
        for key in ("progress", "target"):
            value = task.get(key)
            row[key] = value if type(value) is int or (type(value) is float and math.isfinite(value)) else None
        rows.append(row)
    return rows


def run_daily_tasks(session, result):
    tasks = daily_tasks(session)
    log(f"每日任务状态查询成功 · {len(tasks)} 项")
    result.detail["daily_tasks"] = task_view(tasks)
    confirmed = []
    key_counts = Counter(task_key(task) for task in tasks)
    for index, task in enumerate(tasks, 1):
        state = task["status"].lower()
        if state != "claimable":
            if task_done(task):
                result.counts.alreadyComplete += 1
                log(f"☑️ 每日任务 {index} 已完成")
            else:
                result.counts.skipped += 1
                log(f"⏭️ 每日任务 {index} 当前不可领取")
            continue
        key = task_key(task)
        if not key or key_counts[key] != 1:
            result.counts.failed += 1
            log(f"❌ 每日任务 {index} 缺少有效且唯一的任务类型")
            continue
        try:
            payload = session.request("POST", DAILY_CLAIM_PATH, body={"task_type": key})
            if payload.get("success") is not True:
                raise ApiError("领取接口缺少业务成功确认")
        except TrustokenError as exc:
            result.counts.failed += 1
            log(f"❌ 每日任务 {index} 领取失败 · {exc}")
            continue
        confirmed.append((index, key, reward(payload)))
        log(f"✅ 每日任务 {index} 的领取请求已受理，等待回读")

    result.detail["claimed_tasks"] = []
    if not confirmed:
        return
    try:
        rows_after = daily_tasks(session)
    except TrustokenError as exc:
        result.counts.failed += len(confirmed)
        log(f"❌ {len(confirmed)} 项领取结果无法核对 · {exc}")
        return
    tasks_after = {}
    duplicate_keys = set()
    for row in rows_after:
        key = task_key(row)
        if key in tasks_after:
            duplicate_keys.add(key)
        tasks_after[key] = row
    result.detail["daily_tasks_before"] = result.detail["daily_tasks"]
    result.detail["daily_tasks_after"] = result.detail["daily_tasks"] = task_view(rows_after)
    for index, key, amount in confirmed:
        if key in duplicate_keys or key not in tasks_after or not task_done(tasks_after[key]):
            result.counts.failed += 1
            log(f"❌ 每日任务 {index} 领取后回读未确认完成")
            continue
        result.counts.success += 1
        result.credit += amount
        result.detail["claimed_tasks"].append({"index": index, "reward": amount})
        log(f"✅ 每日任务 {index} 回读确认完成 · 本次报告奖励 {amount:g}")


def run_account(account, dry_run, tokens):
    result = AccountResult(account, False, "failed", "账号任务执行失败")
    label = account.label
    with stage(label, 1, "校验账号配置"):
        if account.error:
            result.counts.failed += 1
            result.configuration_error = True
            result.message = account.error
            log(f"❌ {account.error}")
            return result
        log("✅ 账号配置格式有效")
    actions = ("读取账号资料", "查询与执行签到", "查询与领取每日奖励")
    if dry_run:
        for number, name in enumerate(actions, 2):
            with stage(label, number, name):
                log("⏭️ 断网预演跳过远程查询及提交")
                result.counts.skipped += 1
        result.ok, result.outcome, result.message = True, "dry-run", "断网预演通过"
        return result
    session = Session(account)
    with stage(label, 2, actions[0]):
        try:
            account_profile(session, account, tokens)
        except TrustokenError as exc:
            result.counts.failed += 1
            result.counts.skipped += 2
            log(f"❌ {exc}")
            return result
    with stage(label, 3, actions[1]):
        try:
            run_checkin(session, result)
        except TrustokenError as exc:
            result.counts.failed += 1
            result.counts.skipped += 1
            log(f"❌ {exc} · 跳过每日奖励领取")
            return result
    with stage(label, 4, actions[2]):
        try:
            run_daily_tasks(session, result)
        except TrustokenError as exc:
            result.counts.failed += 1
            log(f"❌ {exc}")
    if not result.counts.failed:
        result.ok = True
        result.outcome = "claimed" if result.counts.success else "done"
        result.message = "签到状态和可领取奖励均已核对"
    return result


def append_jsonl(path, result):
    record = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "provider": "trustoken",
        "label": result.account.label,
        "outcome": result.outcome,
        "ok": result.ok,
        "credit": result.credit,
        "message": result.message,
        "detail": result.detail,
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, allow_nan=False, sort_keys=True) + "\n")


def notification_enabled(args, status):
    mode = env("QINGLONG_NOTIFY").lower()
    legacy = env("TRUSTOKEN_NOTIFY").lower()
    if args.no_notify or mode in DISABLED or legacy in DISABLED | {"none"}:
        return False
    if legacy in {"fail", "failure", "failed"} and status not in {
        "failure", "partial-failure", "configuration-error",
    }:
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return mode in ENABLED
    path = Path(__file__).resolve()
    names = {CATALOG_ID, path.name, "trustoken_daily.py"}
    for directory in path.parents:
        if directory.name == "scripts":
            names.add(path.relative_to(directory).as_posix())
    return any(
        fnmatchcase(name, pattern)
        for pattern in re.split(r"[,;\s]+", selection.strip())
        if pattern
        for name in names
    )


# 在子进程中隔离青龙通知模块的输出和退出码，并限制通知耗时。
PYTHON_NOTIFY = r"""
import importlib
import importlib.util
import json
import os
import sys

title, body, offline, script_dir, paths = json.load(sys.stdin)
if offline:
    blocked = (
        "socket.", "subprocess.", "ctypes.", "os.exec", "os.spawn",
        "os.posix_spawn", "os.fork", "os.system", "os.startfile", "os.openpty",
        "os.popen",
    )
    denied = False

    def guard(event, args):
        global denied
        if event.startswith(blocked):
            denied = True
            raise PermissionError("offline notification")

    sys.addaudithook(guard)
    import site
    site.main()

def load(path):
    spec = importlib.util.spec_from_file_location("notify", path)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(path))
    spec.loader.exec_module(module)
    return module

sys.path.insert(0, script_dir)
try:
    module = importlib.import_module("notify")
except Exception:
    module = None
send = getattr(module, "send", None)
if not callable(send):
    for path in paths:
        if not os.path.isfile(path):
            continue
        try:
            send = getattr(load(path), "send", None)
        except Exception:
            continue
        if callable(send):
            break
if not callable(send):
    sys.exit(3)
try:
    outcome = send(title, body)
except Exception:
    sys.exit(4)
sys.exit(4 if outcome is False or (offline and denied) else 0)
"""

NODE_NOTIFY = r"""
const fs = require('fs');
const [title, body] = JSON.parse(fs.readFileSync(0, 'utf8'));
Promise.resolve().then(() => require(process.argv[1]).sendNotify(title, body))
  .then(result => { if (result === false) process.exitCode = 4; })
  .catch(() => { process.exitCode = 4; });
"""


def call_notifier(command, payload):
    child_env = {
        key: value for key, value in os.environ.items()
        if key not in {"TRUSTOKEN_TOKENS", "TRUSTOKEN_TOKEN", "TRUSTOKEN_UID"}
    }
    try:
        result = subprocess.run(
            command, input=json.dumps(payload), text=True, encoding="utf-8",
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=child_env, timeout=20, check=False,
        )
        return result.returncode
    except (OSError, ValueError, subprocess.SubprocessError):
        return 4


def notify(args, dry_run, status, accounts, *, _ql_footer=""):
    if not notification_enabled(args, status):
        return "disabled", "⏭️ 按通知配置跳过发送"
    body = (
        (f"状态 {STATUS_LABELS[status]}\n"
        f"账号总数 {accounts['total']}，成功 {accounts['success']}，失败 {accounts['failed']}" + ("\n" + _ql_footer if _ql_footer else ""))
    )
    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if env("QINGLONG_NOTIFY_DIR"):
        directories.insert(0, Path(env("QINGLONG_NOTIFY_DIR")).resolve())
    paths = [str(directory / "notify.py") for directory in directories]
    python_flags = ["-I", "-S", "-B"] if dry_run else ["-B"]
    code = call_notifier(
        [sys.executable, *python_flags, "-c", PYTHON_NOTIFY],
        [TITLE, body, dry_run, str(Path(__file__).resolve().parent), paths],
    )
    if dry_run:
        if code == 0:
            return "offline", "⏭️ 已将预演摘要交给本地通知模块，保持断网"
        return "offline", "⏭️ 已生成预演通知摘要，离线通知模块不可用或需要联网"
    if code == 0:
        return "submitted", "✅ 已将摘要交给青龙通知模块"
    # 仅在 Python 通知模块不可用时改用 JS，防止部分发送后重新推送。
    if code == 3:
        for directory in directories:
            path = directory / "sendNotify.js"
            if path.is_file() and shutil.which("node"):
                if call_notifier(["node", "-e", NODE_NOTIFY, str(path)], [TITLE, body]) == 0:
                    return "submitted", "✅ 已将摘要交给青龙通知模块"
                break
        else:
            return "unavailable", "⚠️ 青龙通知模块不可用"
    return "failed", "⚠️ 青龙通知调用失败"


STATUS_LABELS = {
    "success": "业务核验成功",
    "partial-failure": "部分账号失败",
    "failure": "账号任务失败",
    "configuration-error": "配置错误",
    "dry-run": "断网预演通过",
}


class ArgumentError(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ArgumentError("命令行参数无效，请查阅 --help")


def build_parser():
    parser = Parser(description=TITLE)
    parser.add_argument("--only", type=int, help="仅处理指定的账号序号，从 1 开始")
    parser.add_argument("--no-notify", action="store_true", help="关闭本次青龙通知")
    parser.add_argument("--jsonl", default=env("TRUSTOKEN_JSONL"), help="追加脱敏账号结果的文件路径")
    parser.add_argument("--version", action="version", version=VERSION)
    return parser


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    started = datetime.now().astimezone()
    clock = time.monotonic()
    dry_mode = env("TRUSTOKEN_DRY_RUN").lower()
    dry_run = dry_mode not in DISABLED | {""}
    try:
        args = build_parser().parse_args(argv)
        error = ""
    except ArgumentError as exc:
        args = argparse.Namespace(only=None, no_notify=False, jsonl="")
        error = str(exc)
    if dry_run and dry_mode not in ENABLED and not error:
        error = "TRUSTOKEN_DRY_RUN 开关值无效"
    accounts = parse_accounts(env("TRUSTOKEN_TOKENS") or env("TRUSTOKEN_TOKEN"), env("TRUSTOKEN_UID"))
    tokens = tuple(account.token for account in accounts if account.token)
    if not error and args.only is not None and args.only != 0:
        if 1 <= args.only <= len(accounts):
            accounts = [accounts[args.only - 1]]
        else:
            error = "--only 超出已配置的账号范围"
    if not accounts and not error:
        error = "请配置 TRUSTOKEN_TOKENS，每个非空行填写一个账号"

    print(f"========== {TITLE} ==========", flush=True)
    log(f"开始时间 · {started:%Y-%m-%d %H:%M:%S %Z}")
    log(f"运行模式 · {'断网预演' if dry_run else '正式任务'}")
    log(f"账号数 · {0 if error else len(accounts)}")
    totals = Counts()
    results = []
    if error:
        accounts = []
        with stage("任务", 1, "校验运行配置"):
            log(f"❌ {error}")

    for account in accounts:
        start = time.monotonic()
        log(f"---------- {account.label} ----------")
        try:
            result = run_account(account, dry_run, tokens)
        except Exception:
            result = AccountResult(account, False, "failed", "账号执行发生未预期错误", counts=Counts(failed=1))
            log(f"❌ {result.message}")
        results.append(result)
        totals.add(result.counts)
        statistics = result.counts.record()
        log(
            f"{'✅' if result.ok else '❌'} {account.label} · {result.message} · 奖励 {result.credit:g}"
            f" · 总任务 {statistics['total']}，成功 {statistics['success']}，"
            f"已完成 {statistics['alreadyComplete']}，跳过 {statistics['skipped']}，失败 {statistics['failed']}"
            f" · 耗时 {time.monotonic() - start:.2f} 秒"
        )
        if args.jsonl and not dry_run:
            try:
                append_jsonl(args.jsonl, result)
            except (OSError, ValueError):
                log("⚠️ 无法写入已配置的 JSONL 结果")

    successes = sum(result.ok for result in results)
    failures = len(results) - successes
    if error or (results and all(result.configuration_error for result in results)):
        status, exit_code = "configuration-error", 2
    elif failures:
        status, exit_code = ("partial-failure" if successes else "failure"), 1
    else:
        status, exit_code = ("dry-run" if dry_run else "success"), 0
    account_counts = {"total": len(results), "success": successes, "failed": failures}
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        notification, notice = notify(args, dry_run, status, account_counts, _ql_footer=_ql_run_footer)
    except Exception:
        notification, notice = "failed", "⚠️ 青龙通知调用失败"
    finished = datetime.now().astimezone()
    elapsed = round(time.monotonic() - clock, 2)
    statistics = totals.record()
    print("----------------------------------------", flush=True)
    log(f"账号统计 · 总数 {len(results)}，成功 {successes}，失败 {failures}")
    log(
        f"子任务统计 · 总数 {statistics['total']}，成功 {statistics['success']}，"
        f"已完成 {statistics['alreadyComplete']}，跳过 {statistics['skipped']}，失败 {statistics['failed']}"
    )
    log(f"通知状态 · {notice}")
    log(f"完成时间 · {finished:%Y-%m-%d %H:%M:%S %Z} · 总耗时 {elapsed:.2f} 秒")
    log(f"最终状态 · {STATUS_LABELS[status]}")
    summary = {
        "applicationKey": "trustoken", "mode": "dry-run" if dry_run else "live",
        "status": status, "exitCode": exit_code, "accounts": account_counts,
        "tasks": statistics, "startedAt": started.isoformat(), "finishedAt": finished.isoformat(),
        "durationSeconds": elapsed, "notification": notification,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
