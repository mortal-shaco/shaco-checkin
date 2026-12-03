#!/usr/bin/env python3
# name: Kakou AI 每日签到
# cron: 16 11 * * *
# SPDX-License-Identifier: MIT
# 原作：L0NE-6/Kakou-Daily，https://github.com/L0NE-6/Kakou-Daily
"""使用 Kakou 网页登录 JWT 签到，并通过服务端余额回读核验奖励。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = 'Kakou AI 每日签到'
_QL_LOG_MODE_VARS = ('KAKOU_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('',), ('accounts', 'configured_accounts'))

# qinglong-human-log: begin
import datetime as _ql_log_datetime
import atexit as _ql_log_atexit
import json as _ql_log_json
import os as _ql_log_os
import re as _ql_log_re
import sys as _ql_log_sys
import time as _ql_log_time


class _QLHumanLog:
    """Render an existing script's human messages and verified structured summary."""

    _STAMP = _ql_log_re.compile(r"^\[(?:\d{4}-\d\d-\d\d[T ])?\d\d:\d\d:\d\d[^\]]*\]\s*")
    _ACCOUNT_TOTAL = _ql_log_re.compile(
        r"(?:计划账号|账号数量|账号总数|账号数|账号配置)\s*[:：=·]?\s*(?:配置\s*\d+[,，]\s*本次\s*)?(\d+)"
        r"|(?:共|读取到|已解析)\s*(\d+)\s*(?:个账号|条账号)")
    _ACCOUNT_EVENT = _ql_log_re.compile(
        r"^(?:[=═—─\s]|[👤📍▶️])*账号\s*(\d+)(?:\s*/\s*(\d+))?[\s：:·|（(\[]*(开始(?:处理|执行)?|启动|完成|结束)(?!时间)")
    _ACCOUNT_REF = _ql_log_re.compile(
        r"^(?:[=═—─\-\s\[╭╰【]|[👤📍▶️✅☑⏭❌🔹📊⏳])*"
        r"(?:开始处理|正在处理)?(?:账号|账户)\s*[\[【]?(\d+)(?:\s*/\s*(\d+))?(?!\d)")
    _STAGE = _ql_log_re.compile(
        r"^(?:(?P<icon>✅|☑️|⏭️|❌|📌|🔹|⏳)\s*)?"
        r"(?:(?:\[)?账号\s*[\[【]?\d+(?:\s*/\s*\d+)?[\]】]?(?:（[^）]{1,100}）)?[·|｜/：:\s]*)?"
        r"(?:阶段\s*(?P<n1>\d+)(?:\s*/\s*(?P<total>\d+))?|第\s*(?P<n2>\d+)\s*阶段)"
        r"[\s：:·|｜]+(?P<body>.+)")
    _PROGRESS = _ql_log_re.compile(
        r"^(?:📊\s*)?(.{0,24}?进度)\s*[:：=]?\s*(\d+)\s*/\s*(\d+)(?:\s*[（(]\s*\d+(?:\.\d+)?%\s*[）)])?\s*$")
    _SEPARATOR = _ql_log_re.compile(r"^[=═—─-]{4,}$")
    _SUMMARY_HEAD = _ql_log_re.compile(r"^(?:[=═—─\-\s]|📊)*(?:全任务统计汇总|汇总统计|任务统计|账号统计|子任务统计)(?:[=═—─\-\s]|📊)*$")
    _ACCOUNT_STATS = _ql_log_re.compile(
        r"^(?:[📊📋\[\s])*账号\s*\[?(\d+)\]?(?:\s*/\s*\d+)?(?:[\]】（(][^）)]*[）)])?[\s·｜|：:]*(?:本轮)?(?:任务统计|统计|总任务|处理结束)\b")
    _START_META = _ql_log_re.compile(
        r"^(?:[🚀🕐🕒⏰\s])*开始时间(?:（北京时间）)?[\s：:·]*"
        r"\d{4}-\d{2}-\d{2}[T ]\d\d:\d\d:\d\d(?:[.,]\d+)?(?:\s*(?:Z|[+-]\d\d:?\d\d|\w{3}))?(?:（北京时间）)?$")
    _MODE_META = _ql_log_re.compile(
        r"^(?:[🎯\s])*(?:(?:运行)?模式[\s：:·]*)?(?:断网预演|离线预演|正式执行|正式运行|正式|离线|dry-run)$", _ql_log_re.IGNORECASE)
    _ROLLUP_ONLY = _ql_log_re.compile(
        r"^(?:[📋📊👥✅☑️⏭❌🏁\s])*"
        r"(?:(?P<scope>子任务统计|任务统计|子任务总计|总任务统计|账号统计|账号总数|账号数|任务总数)[\s：:·=]*)?"
        r"(?P<body>(?:(?:总任务|总阶段|子任务|任务数|预演通过|配置检查通过|预演|总数|总计|成功数|成功|失败数|失败|已完成|跳过)"
        r"[\s：:=]*(?:共\s*)?\d+\s*(?:项|个)?[\s·、，,；;│|]*)+)$")
    _ROLLUP_HEAD = _ql_log_re.compile(
        r"^(?:[📋📊👥🏁⏱️🕐📢✅☑️⏭❌\s])*"
        r"(?:全任务统计|汇总统计|任务统计|总任务统计|子任务统计|子任务总计|账号统计|账号总数|"
        r"最终统计|最终状态|开始结束时间|完成时间|结束时间|业务耗时|总耗时|通知状态|执行状态)\b")
    _ROLLUP_COUNT = _ql_log_re.compile(
        r"(总任务|总阶段|子任务|任务数|预演通过|配置检查通过|预演|总数|总计|成功数|成功|失败数|失败|已完成|跳过)[\s：:=]*(?:共\s*)?(\d+)")
    _COUNT_FIELDS = (
        ("✅ 成功", ("success", "succeeded", "passed", "successful", "successCount", "successfulAccounts", "succeededAccounts", "successAccounts", "accountsSuccess", "accountsSucceeded", "accounts_success", "successful_accounts")),
        ("☑️ 已完成", ("alreadyComplete", "alreadyCompleted", "already_complete", "already", "done", "alreadyCompleteCount")),
        ("⏭️ 跳过", ("skipped", "skippedAccounts", "skippedCount", "account_skipped")),
        ("❌ 失败", ("failed", "failure", "fail", "failedCount", "failureCount", "failedAccounts", "accountsFailed", "accounts_failed", "failed_accounts")),
        ("🧪 预演", ("dryRunPassed", "dryRunChecks", "dryRunPassedCount", "dryRunCount", "dryRunAccounts", "dry_run_accounts", "dry-run")),
    )
    _TOTAL_FIELDS = ("total", "accounts", "accountCount", "accountsTotal", "account_count", "accounts_total", "tasks", "taskCount", "totalTasks")
    _STATUSES = {
        "success": "成功", "ok": "成功", "passed": "成功", "failure": "失败", "failed": "失败",
        "error": "失败", "partial-failure": "部分失败", "partial-success": "部分成功", "partial": "部分失败",
        "configuration-error": "配置错误", "config-error": "配置错误", "invalid": "配置错误",
        "skipped": "跳过", "already": "已完成", "already-complete": "已完成", "already-signed": "已签到",
        "dry-run": "断网预演", "preview": "断网预演",
    }

    def __init__(self):
        self.started = None
        self.total = None
        self.current = None
        self.completed = set()
        self.mode = None
        self.pending = []
        self.account_activity = False

    @staticmethod
    def _line(message, stamp=None):
        if stamp is None:
            stamp = _ql_log_datetime.datetime.now().strftime("%H:%M:%S")
        print(f"[{stamp}] {message}", flush=True)

    def _start(self):
        if self.started is not None:
            return
        self.started = _ql_log_time.monotonic()
        self._line(f"==== {_QL_LOG_TITLE} 开始 ====")
        self._line(f"🕐 开始时间：{_ql_log_datetime.datetime.now():%Y-%m-%d %H:%M:%S}")

    def _register(self, text):
        if self.mode is None:
            if "断网预演" in text or "离线预演" in text or "断网预检" in text or any(
                _ql_log_os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}
                for name in _QL_LOG_MODE_VARS
            ):
                self.mode = "断网预演"
            elif _ql_log_re.search(r"(?:运行模式|模式)\s*[:：]?\s*(?:实跑|真实|正式|在线|正常|只读|实际)", text):
                self.mode = "正式执行"
            if self.mode:
                self._line(f"🎯 运行模式：{self.mode}")
        if self.total is None and (match := self._ACCOUNT_TOTAL.search(text)):
            self.total = int(match[1] or match[2])
            self._line(f"📝 账号数量：{self.total}")

    def _progress(self):
        total = self.total
        completed = len(self.completed)
        if total is not None and 0 < completed <= total and (completed == total or completed % 10 == 0):
            self._line(f"📊 账号进度：{completed}/{total} ({100 * completed / total:.1f}%)")

    def _account_end(self):
        if self.current is None:
            return
        index = self.current
        self.current = None
        self.completed.add(index)
        self._line(f"==== 账号 {index}/{self.total} 完成 ====")
        self._progress()

    def account_plan(self, accounts):
        if self.total is None and type(accounts) in {list, tuple}:
            self._start()
            self.total = len(accounts)
            self._line(f"📝 账号数量：{self.total}")

    def human(self, text):
        self._start()
        for original in text.splitlines():
            timestamp = self._STAMP.match(original)
            stamp = _ql_log_re.search(r"\b\d\d:\d\d:\d\d", timestamp[0]) if timestamp else None
            text = (original[timestamp.end():] if timestamp else original).strip()
            if not text:
                continue
            self._register(text)
            if self._SEPARATOR.fullmatch(text) or self._SUMMARY_HEAD.fullmatch(text):
                continue
            if text.strip(" =═─—-") == _QL_LOG_TITLE:
                continue
            if self.total is not None and self._ACCOUNT_TOTAL.fullmatch(text):
                continue
            pieces = _ql_log_re.split(r"\s*[；;·]\s*", text)
            filtered = [piece for piece in pieces if not (
                self._START_META.fullmatch(piece) or self.mode and self._MODE_META.fullmatch(piece)
                or self.total is not None and self._ACCOUNT_TOTAL.fullmatch(piece)
                or piece.strip(" =═─—-") == _QL_LOG_TITLE
            )]
            if len(filtered) != len(pieces):
                text = " · ".join(filtered)
                if not text:
                    continue
            if match := self._ACCOUNT_EVENT.search(text):
                index = int(match[1])
                if self.total is None and match[2]:
                    self.total = int(match[2])
                    self._line(f"📝 账号数量：{self.total}")
                if self.total:
                    if match[3] in {"完成", "结束"} and self.current == index:
                        self._account_end()
                    elif match[3] not in {"完成", "结束"} and self.current != index:
                        self.current = index
                        self.account_activity = True
                        self._line(f"==== 账号 {index}/{self.total} 开始 ====")
                    # Never drop identity or any additional business text from the source event.
                    tail = text[match.end():].strip(" =═—─·:：")
                    if tail:
                        self._line(tail, stamp[0] if stamp else None)
                    continue
            if account := self._ACCOUNT_REF.match(text):
                index = int(account[1])
                if self.total is None and account[2]:
                    self.total = int(account[2])
                    self._line(f"📝 账号数量：{self.total}")
                if self.total and index not in self.completed and index != self.current:
                    self.current = index
                    self.account_activity = True
                    self._line(f"==== 账号 {index}/{self.total} 开始 ====")
                if self.total and not text[account.end():].strip(" =═─—-"):
                    continue
            if (match := self._ACCOUNT_STATS.search(text)) and self.current == int(match[1]) and "耗时" in text:
                self._line(f"📊 === 账号 {self.current}/{self.total} 任务统计 ===", stamp[0] if stamp else None)
                self._line(text, stamp[0] if stamp else None)
                self._account_end()
                continue
            if match := self._PROGRESS.fullmatch(text):
                completed, total = int(match[2]), int(match[3])
                if 0 <= completed <= total and total > 0:
                    self._line(f"📊 {match[1]}：{completed}/{total} ({100 * completed / total:.1f}%)", stamp[0] if stamp else None)
                    continue
            if match := self._STAGE.match(text):
                index = match["n1"] or match["n2"]
                order = f"{index}/{match['total']}" if match["total"] else index
                text = f"{match['icon'] or '📌'} [{order}] {match['body']}"
            if (self._ROLLUP_ONLY.fullmatch(text) or self._ROLLUP_HEAD.match(text)
                    or self.account_activity and "账号总数" in text and "状态" in text):
                self.pending.append((text, stamp[0] if stamp else None))
                continue
            self._line(text, stamp[0] if stamp else None)

    @staticmethod
    def _select(data, sources):
        for key in sources:
            value = data if key == "" else data.get(key)
            if isinstance(value, dict):
                return value
        return {}

    @staticmethod
    def _first_int(data, keys):
        return next((data[key] for key in keys if type(data.get(key)) is int and data[key] >= 0), None)

    def _counts(self, data, title, total=None, *, sum_counts=False, dry=False):
        if total is None:
            total = self._first_int(data, self._TOTAL_FIELDS)
        values = [(label, self._first_int(data, names)) for label, names in self._COUNT_FIELDS]
        if total is None and sum_counts and all(value is not None for _, value in values[:4]):
            total = sum(value for _, value in values[:4])
        if total is None:
            self._line(f"{title} · 总数：未返回")
        else:
            self._line(f"{title} · 总数：{total}")
        for label, value in values:
            if value is not None:
                display = "🧪 预演通过" if dry and label == "✅ 成功" and values[-1][1] is None else label
                self._line(f"{display}：{value}")

    def flush_unconfirmed(self, tasks=None, accounts=None):
        for text, stamp in self.pending:
            match = self._ROLLUP_ONLY.fullmatch(text)
            if tasks is not None and accounts is not None and match and match["scope"]:
                data = tasks if "任务" in match["scope"] else accounts
                count_names = dict(self._COUNT_FIELDS)
                aliases = {
                    "总数": self._TOTAL_FIELDS, "总计": self._TOTAL_FIELDS, "总任务": self._TOTAL_FIELDS,
                    "总阶段": self._TOTAL_FIELDS, "子任务": self._TOTAL_FIELDS, "任务数": self._TOTAL_FIELDS,
                    "成功": count_names["✅ 成功"], "成功数": count_names["✅ 成功"],
                    "失败": count_names["❌ 失败"], "失败数": count_names["❌ 失败"],
                    "已完成": count_names["☑️ 已完成"], "跳过": count_names["⏭️ 跳过"],
                    "预演": count_names["🧪 预演"], "预演通过": count_names["🧪 预演"],
                    "配置检查通过": count_names["🧪 预演"],
                }
                counts = [(aliases[label], int(value)) for label, value in self._ROLLUP_COUNT.findall(match["body"])]
                if counts and all(self._first_int(data, names) == value for names, value in counts):
                    continue
            self._line(text, stamp)
        self.pending.clear()

    def summary(self, data):
        self._start()
        status = data.get("status", data.get("state", ""))
        status = str(status).strip().lower().replace("_", "-")
        mode = str(data.get("mode", "")).strip().lower().replace("_", "-")
        dry = (
            self.mode == "断网预演" or mode in {"dry-run", "preview", "offline"}
            or data.get("dryRun") is True or data.get("dry_run") is True
        )
        if self.mode is None:
            self._line(f"🎯 运行模式：{'断网预演' if dry else '正式执行'}")
        task_sources, account_sources, account_totals = _QL_LOG_SCHEMA
        task_stats = self._select(data, task_sources)
        if not task_stats and isinstance(data.get("task_details"), dict):
            details = list(data["task_details"].values())
            if details and all(isinstance(value, dict) for value in details):
                task_stats = {}
                for _, aliases in self._COUNT_FIELDS:
                    counts = [self._first_int(value, aliases) for value in details]
                    if all(count is not None for count in counts):
                        task_stats[aliases[0]] = sum(counts)
        account_stats = self._select(data, account_sources)
        total = self._first_int(account_stats, self._TOTAL_FIELDS)
        if total is None:
            total = self._first_int(data, account_totals)
        if self.total is None and total is not None:
            self.total = total
            self._line(f"📝 账号数量：{total}")
        if self.current is not None:
            for field in ("results", "accountResults", "account_results", "account_details", "accounts"):
                results = data.get(field)
                if isinstance(results, list) and any(
                    isinstance(result, dict) and self._first_int(result, ("account", "index")) == self.current
                    for result in results
                ):
                    self._account_end()
                    break
        self._line("=" * 60)
        self._line("📊 === 汇总统计 ===")
        self._counts(task_stats, "📋 任务统计", sum_counts=True)
        self._counts(account_stats, "👥 账号统计", total if total is not None else self.total, dry=dry)
        self.flush_unconfirmed(task_stats, account_stats)
        notify = next((data.get(key) for key in ("notification", "notificationStatus", "notifyStatus")
                       if isinstance(data.get(key), str)), None)
        if notify in {"disabled", "sent", "dry-run", "skipped", "failed", "unavailable", "off"}:
            labels = {"disabled": "已关闭", "sent": "已发送", "dry-run": "断网预演", "skipped": "跳过",
                      "failed": "失败", "unavailable": "不可用", "off": "已关闭"}
            self._line(f"📢 通知状态：{labels[notify]}")
        self._line(f"⏱️ 总耗时：{_ql_log_time.monotonic() - self.started:.1f} 秒")
        self._line(f"🕐 完成时间：{_ql_log_datetime.datetime.now():%Y-%m-%d %H:%M:%S}")
        final = "断网预演" if dry and status not in {"configuration-error", "config-error", "failure", "error", "failed"} else self._STATUSES.get(status, status or "原始任务未提供状态")
        if not (_ql_log_re.fullmatch(r"[a-z0-9-]{1,40}", final) or final in set(self._STATUSES.values()) | {"原始任务未提供状态"}):
            final = "参见任务输出"
        self._line(f"🎉 最终状态：{final}")
        self._line(f"==== {_QL_LOG_TITLE} 完成 ====")
        self.__init__()


_ql_human_log = _QLHumanLog()
_ql_log_atexit.register(_ql_human_log.flush_unconfirmed)


def _ql_log_print(*values, sep=" ", end="\n", file=None, flush=False):
    if end != "\n" or (file is not None and file is not _ql_log_sys.stdout) or not all(isinstance(value, str) for value in values):
        return print(*values, sep=sep, end=end, file=file, flush=flush)
    text = (" " if sep is None else sep).join(values)
    if text.startswith("TASK_SUMMARY="):
        try:
            data = _ql_log_json.loads(text.removeprefix("TASK_SUMMARY="))
        except (ValueError, TypeError):
            data = None
        if isinstance(data, dict):
            _ql_human_log.summary(data)
        return print(*values, sep=sep, end=end, file=file, flush=flush)
    _ql_human_log.human(text)
# qinglong-human-log: end

def _ql_log_machine_emit(payload, *, prefix=''):
    if prefix == 'TASK_SUMMARY=' and isinstance(payload, dict):
        _ql_human_log.summary(payload)
    return emit(payload, prefix=prefix)


import argparse
import fnmatch
import http.client
import json
import math
import os
import re
import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


TITLE = "Kakou AI 每日签到"
PROVIDER = "kakou"
CATALOG_ID = "6bc6c3dd8e22609e"
API_BASE = "https://api.kakouai.com/api/v1"
PROFILE_PATH = "/user/profile"
CHECKIN_PATH = "/client/checkin"
DEFAULT_WAIT_SECONDS = 1.5
TIMEOUT = 20
MAX_RESPONSE_BYTES = 131072
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
OK_STATUSES = {"CLAIMED", "ALREADY", "QUERY", "INACTIVE", "DRY_RUN"}
ALREADY_CODES = {"CHECKIN_USER_ALREADY_CLAIMED", "CHECKIN_CLIENT_ALREADY_CLAIMED"}
SUCCESS_CODES = {"", "0", "SUCCESS"}
PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)")
JWT_PATTERN = re.compile(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")
SENSITIVE_LABEL = re.compile(
    r"\b(?:bearer\s+|(?:cookie|token|session(?:_?id)?|sign(?:ature)?|device_?id)\s*[:=])",
    re.IGNORECASE,
)
NOTIFY_DIRECTORIES = ("/ql/data/scripts", "/ql/scripts")


class ConfigError(Exception):
    pass


class APIError(Exception):
    def __init__(self, message: str, status: int = 0, code: str = "API_ERROR"):
        super().__init__(message)
        self.status = status
        self.code = code


@dataclass(frozen=True)
class Account:
    name: str
    token: str
    error: str = ""


@dataclass(frozen=True)
class Profile:
    balance: Decimal
    username: str


@dataclass
class RunResult:
    index: int
    label: str
    status: str
    message: str
    http_status: int = 0
    balance_before: Decimal | None = None
    balance_after: Decimal | None = None
    balance_delta: Decimal | None = None
    amount: Decimal | None = None
    next_checkin_at: str = ""
    username: str = ""
    detail_lines: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.status in OK_STATUSES

    def as_dict(self) -> dict:
        return {
            "type": "account",
            "provider": PROVIDER,
            "index": self.index,
            "label": self.label,
            "status": self.status,
            "ok": self.ok,
            "message": self.message,
            "http_status": self.http_status,
            "balance_before": format_decimal(self.balance_before),
            "balance_after": format_decimal(self.balance_after),
            "balance_delta": format_decimal(self.balance_delta),
            "amount": format_decimal(self.amount),
            "next_checkin_at": self.next_checkin_at,
            "username": self.username,
            "details": self.detail_lines,
        }


def env(name: str) -> str:
    return os.environ.get(name, "").strip()


def timestamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def log(message: str) -> None:
    _ql_log_print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def emit(payload: dict, prefix: str = "") -> None:
    print(prefix + json.dumps(payload, ensure_ascii=False, sort_keys=True), flush=True)


def safe_identity(value: object, secrets: tuple[str, ...]) -> str:
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str) or not value.strip() or len(value) > 256:
        return ""
    if any(not char.isprintable() for char in value):
        return ""
    if PHONE_PATTERN.search(value) or JWT_PATTERN.search(value) or SENSITIVE_LABEL.search(value):
        return ""
    if any(secret == value or (len(secret) >= 6 and secret in value) for secret in secrets):
        return ""
    return value


def parse_decimal(value: object) -> Decimal | None:
    if not isinstance(value, (str, int, Decimal)) or isinstance(value, bool):
        return None
    text = str(value).strip()
    if len(text) > 80:
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    if not number.is_finite() or abs(number.adjusted()) > 32:
        return None
    return number


def format_decimal(value: Decimal | None) -> str | None:
    if value is None:
        return None
    if value.is_zero():
        return "0"
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def parse_account(name: object, value: object, index: int) -> Account:
    token = value.strip() if isinstance(value, str) else ""
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    if not token or not all(33 <= ord(char) <= 126 for char in token):
        return Account("", "", f"第 {index} 项缺少有效的网页登录 JWT")
    return Account(name.strip() if isinstance(name, str) else "", token)


def parse_accounts(raw: str) -> list[Account]:
    text = raw.strip()
    if not text:
        return []
    accounts = []
    if text[0] in "[{":
        try:
            data = json.loads(text)
        except (ValueError, RecursionError):
            raise ConfigError("账号 JSON 格式无效") from None
        items = data.get("accounts") if isinstance(data, dict) else data
        if not isinstance(items, list):
            raise ConfigError("账号 JSON 必须为数组或含 accounts 数组的对象")
        for index, item in enumerate(items, 1):
            if not isinstance(item, dict):
                accounts.append(parse_account("", "", index))
                continue
            name = item.get("name") or item.get("label") or item.get("note")
            token = item.get("token") or item.get("access") or item.get("key")
            accounts.append(parse_account(name, token, index))
    else:
        for index, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            name, separator, token = line.partition("|")
            accounts.append(parse_account(name if separator else "", token if separator else name, index))

    # 重复凭据只处理一次，避免重复发送签到请求。
    seen = set()
    unique = []
    for account in accounts:
        if account.token and account.token in seen:
            continue
        unique.append(account)
        if account.token:
            seen.add(account.token)
    return unique


def load_accounts(account_file: str = "") -> list[Account]:
    raw = env("KAKOU_TOKENS") or env("KAKOU_TOKEN")
    if not raw:
        path = account_file or env("KAKOU_ACCOUNT_FILE")
        if not path and Path("kakou_accounts.txt").is_file():
            path = "kakou_accounts.txt"
        if path:
            try:
                raw = Path(path).read_text(encoding="utf-8")
            except (OSError, ValueError):
                raise ConfigError("无法读取账号文件，请核对路径、权限和 UTF-8 编码") from None
    accounts = parse_accounts(raw)
    if not accounts:
        raise ConfigError("请设置 KAKOU_TOKENS 或兼容账号输入")
    return accounts


def parse_only(value: str, total: int) -> set[int]:
    if not value.strip():
        return set(range(1, total + 1))
    selection = set()
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        first, separator, last = part.partition("-")
        try:
            start = int(first)
            end = int(last) if separator else start
        except ValueError:
            raise ConfigError("账号筛选使用序号或序号范围，例如 1,3-4") from None
        start, end = sorted((start, end))
        if start < 1 or end > total:
            raise ConfigError(f"账号筛选超出 1 到 {total} 的范围")
        selection.update(range(start, end + 1))
    if not selection:
        raise ConfigError("账号筛选结果为空")
    return selection


def get_api_base(value: str) -> str:
    base = (value or API_BASE).rstrip("/")
    try:
        url = urlsplit(base)
        port = url.port
    except ValueError:
        raise ConfigError("Kakou 接口地址格式无效") from None
    if (
        url.scheme != "https" or not url.hostname or url.username is not None
        or url.password is not None or url.query or url.fragment
        or (port is not None and not 1 <= port <= 65535)
        or any(char.isspace() or not char.isprintable() for char in base)
    ):
        raise ConfigError("Kakou 接口地址须为可信 HTTPS 地址，且不含凭据、查询参数或片段")
    return base


def get_proxy(value: str) -> dict[str, str]:
    if not value:
        return {}
    try:
        url = urlsplit(value)
        port = url.port
    except ValueError:
        raise ConfigError("KAKOU_PROXY 格式无效") from None
    # urllib 的 CONNECT 代理使用普通 HTTP，目标 Kakou 连接仍校验 TLS。
    if (
        url.scheme != "http" or not url.hostname
        or url.path not in ("", "/") or url.query or url.fragment
        or (port is not None and not 1 <= port <= 65535)
        or any(not 33 <= ord(char) <= 126 for char in value)
    ):
        raise ConfigError("KAKOU_PROXY 须为可连接 HTTPS 目标的 HTTP 代理地址")
    return {"https": value}


def get_wait(value: float | None) -> float:
    if value is None:
        raw = env("KAKOU_WAIT_SECONDS")
        if not raw:
            return DEFAULT_WAIT_SECONDS
        try:
            value = float(raw)
        except ValueError:
            raise ConfigError("KAKOU_WAIT_SECONDS 须为有限数字") from None
    if not math.isfinite(value) or value > 3600:
        raise ConfigError("余额回读等待时间须为有限数字且不超过 3600 秒")
    return max(0.0, value)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


def sources(payload: dict) -> tuple[dict, ...]:
    data = payload.get("data")
    return (payload, data) if isinstance(data, dict) else (payload,)


def codes(payload: dict) -> list[str]:
    values = []
    for source in sources(payload):
        for key in ("code", "reason", "error"):
            value = source.get(key)
            if isinstance(value, dict):
                value = value.get("code") or value.get("type") or "INVALID_RESPONSE"
            if value is not None and value is not False and str(value).strip():
                values.append(str(value).strip())
                break
    return values


def rejected(payload: dict) -> bool:
    return any(
        part.get("flag") is False or part.get("success") is False for part in sources(payload)
    )


def field_value(payload: dict, key: str) -> object:
    for part in reversed(sources(payload)):
        if part.get(key) is not None:
            return part[key]
    return None


def next_checkin(payload: dict) -> str:
    value = field_value(payload, "next_checkin_at")
    if not isinstance(value, str) or len(value) > 35:
        return ""
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return ""
    return value


class KakouClient:
    def __init__(
        self,
        api_base: str = API_BASE,
        wait_seconds: float = DEFAULT_WAIT_SECONDS,
        proxy: str = "",
        secrets: tuple[str, ...] = (),
    ):
        self.api_base = get_api_base(api_base)
        self.wait_seconds = wait_seconds
        self.opener = build_opener(ProxyHandler(get_proxy(proxy)), NoRedirect())
        self.secrets = secrets

    def request(self, account: Account, method: str, path: str) -> tuple[int, dict]:
        headers = {
            "Authorization": f"Bearer {account.token}",
            "Accept": "application/json",
            "User-Agent": "Kakou-Daily/1.0",
        }
        if method == "POST":
            headers["Content-Type"] = "application/json"
        request = Request(self.api_base + path, method=method, headers=headers)
        status = 0
        try:
            try:
                response = self.opener.open(request, timeout=TIMEOUT)
            except HTTPError as error:
                response = error
            with response:
                status = response.getcode()
                if status in (401, 403):
                    raise APIError("Kakou 登录态无效，请重新获取网页 JWT", status, "AUTH_EXPIRED")
                if 300 <= status < 400:
                    raise APIError("Kakou 返回重定向，已停止当前请求", status)
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except (URLError, OSError, ValueError, http.client.HTTPException):
            raise APIError("Kakou 网络请求或响应读取失败", status) from None
        if len(raw) > MAX_RESPONSE_BYTES:
            raise APIError("Kakou 响应超出大小限制", status, "INVALID_RESPONSE")
        try:
            payload = json.loads(raw, parse_float=Decimal)
        except (ValueError, InvalidOperation, RecursionError):
            raise APIError("Kakou 响应不是有效 JSON", status, "INVALID_JSON") from None
        if not isinstance(payload, dict):
            raise APIError("Kakou 响应格式无效", status, "INVALID_RESPONSE")
        if any(code.upper() in {"INVALID_TOKEN", "UNAUTHORIZED", "TOKEN_EXPIRED", "AUTH_EXPIRED"} for code in codes(payload)):
            raise APIError("Kakou 登录态无效，请重新获取网页 JWT", status, "AUTH_EXPIRED")
        return status, payload

    def profile(self, account: Account) -> Profile:
        status, payload = self.request(account, "GET", PROFILE_PATH)
        if not 200 <= status < 300 or rejected(payload) or any(code.upper() not in SUCCESS_CODES for code in codes(payload)):
            raise APIError("Kakou 资料查询未通过服务端业务校验", status)
        data = sources(payload)[-1]
        balance = parse_decimal(data.get("balance"))
        if balance is None:
            raise APIError("Kakou 资料缺少可读取的余额", status, "INVALID_RESPONSE")
        identity = ""
        for key in ("username", "nickname", "display_name", "displayName", "name", "public_uid", "publicUid", "uid"):
            identity = safe_identity(data.get(key), self.secrets + (account.token,))
            if identity:
                break
        return Profile(balance, identity)

    def checkin(self, account: Account) -> tuple[int, dict]:
        return self.request(account, "POST", CHECKIN_PATH)


class Timeline:
    def __init__(self, index: int):
        self.index = index
        self.number = 0

    def stage(self, name: str, function, describe):
        self.number += 1
        label = f"账号 {self.index} · 阶段 {self.number} {name}"
        started = time.monotonic()
        log(label)
        try:
            result = function()
        except APIError as error:
            status = f"（HTTP {error.status}）" if error.status else ""
            log(f"❌ {label} · {error}{status} · {time.monotonic() - started:.2f} 秒")
            raise
        log(f"{label} · {describe(result)} · {time.monotonic() - started:.2f} 秒")
        return result


def describe_profile(profile: Profile) -> str:
    identity = f"，身份 {profile.username}" if profile.username else ""
    return f"✅ 余额 {format_decimal(profile.balance)}{identity}"


def checkin_outcome(status: int, payload: dict) -> str:
    business_codes = set(codes(payload)) - SUCCESS_CODES
    if "CHECKIN_RATE_LIMITED" in business_codes or status == 429:
        return "RATE_LIMITED"
    if business_codes and business_codes <= ALREADY_CODES and 200 <= status < 500:
        return "ALREADY"
    if business_codes == {"claimed_success"} and 200 <= status < 300 and not rejected(payload):
        return "RECEIPT"
    return "INVALID_RESPONSE"


def describe_checkin(reply: tuple[int, dict]) -> str:
    status, payload = reply
    description = {
        "ALREADY": "☑️ 服务端确认今日已签到",
        "RATE_LIMITED": "⚠️ 服务端限制签到请求",
        "RECEIPT": "✅ 已收到领取回执，等待余额回读",
        "INVALID_RESPONSE": "❌ 服务端未确认签到",
    }
    return f"HTTP {status}，{description[checkin_outcome(status, payload)]}"


def run_account(
    index: int, account: Account, client: KakouClient, query_only: bool = False,
    timeline: Timeline | None = None,
) -> RunResult:
    label = safe_identity(account.name, client.secrets + (account.token,)) or f"账号 {index}"
    result = RunResult(index, label, "API_ERROR", "Kakou 操作失败")
    trace = timeline or Timeline(index)
    receipt = False
    try:
        before = trace.stage("查询签到前余额", lambda: client.profile(account), describe_profile)
        result.balance_before = before.balance
        result.username = before.username
        if query_only:
            result.status = "QUERY"
            result.message = "余额查询成功"
            result.detail_lines = [f"余额：{format_decimal(before.balance)}"]
            return result

        status, payload = trace.stage("提交每日签到", lambda: client.checkin(account), describe_checkin)
        result.http_status = status
        outcome = checkin_outcome(status, payload)
        result.amount = parse_decimal(field_value(payload, "amount"))
        if result.amount is None:
            result.amount = parse_decimal(field_value(payload, "credit"))
        result.next_checkin_at = next_checkin(payload)
        if outcome == "ALREADY":
            result.status = "ALREADY"
            result.message = "今日已签到（服务端确认已领取）"
            try:
                after = trace.stage("回读当前余额", lambda: client.profile(account), describe_profile)
            except APIError:
                result.detail_lines.append("服务端已确认签到，当前余额暂未回读")
            else:
                result.balance_after = after.balance
                result.username = after.username or result.username
            return result
        if outcome == "RATE_LIMITED":
            result.status = "RATE_LIMITED"
            result.message = "签到请求被限流"
            retry = parse_decimal(field_value(payload, "retry_after_seconds"))
            if retry is not None and retry >= 0:
                result.message += f"，服务端建议 {format_decimal(retry)} 秒后重试"
            return result
        if outcome != "RECEIPT":
            result.status = "INVALID_RESPONSE"
            result.message = "Kakou 未返回可确认的签到结果"
            return result

        receipt = True

        def read_balance() -> Profile:
            if client.wait_seconds:
                time.sleep(client.wait_seconds)
            return client.profile(account)

        after = trace.stage("回读余额核验奖励", read_balance, describe_profile)
        result.balance_after = after.balance
        result.username = after.username or result.username
        with localcontext() as context:
            context.prec = 150
            delta = after.balance - before.balance
        result.balance_delta = delta
        if delta > 0:
            result.status = "CLAIMED"
            result.message = f"签到成功，服务端余额已增加 {format_decimal(delta)}"
        else:
            result.status = "UNCONFIRMED"
            result.message = "服务端余额未增加，奖励到账尚未确认"
        return result
    except APIError as error:
        result.status = error.code
        result.http_status = error.status or result.http_status
        result.message = str(error)
        if receipt:
            result.status = "AUTH_EXPIRED" if error.code == "AUTH_EXPIRED" else "UNCONFIRMED"
            result.message = f"已收到领取回执，余额回读未通过核验。{error}"
        elif error.code in {"INVALID_JSON", "INVALID_RESPONSE"}:
            result.status = "UNCONFIRMED"
        return result


def build_summary(results: list[RunResult]) -> dict:
    counts = Counter(result.status for result in results)
    return {
        "type": "SUMMARY",
        "provider": PROVIDER,
        "ok": bool(results) and all(result.ok for result in results),
        "accounts": len(results),
        "claimed": counts["CLAIMED"],
        "already": counts["ALREADY"],
        "query": counts["QUERY"],
        "inactive": counts["INACTIVE"],
        "failed": sum(not result.ok for result in results),
        "status_counts": dict(counts),
    }


def statistics(results: list[RunResult]) -> dict:
    counts = Counter(result.status for result in results)
    return {
        "total": len(results),
        "success": counts["CLAIMED"] + counts["QUERY"],
        "already": counts["ALREADY"],
        "skipped": counts["DRY_RUN"] + counts["INACTIVE"],
        "failed": sum(not result.ok for result in results),
    }


def statistics_text(stats: dict) -> str:
    return (
        f"总任务 {stats['total']}，成功 {stats['success']}，已完成 {stats['already']}，"
        f"跳过 {stats['skipped']}，失败 {stats['failed']}"
    )


def notification_selected() -> bool:
    switch = env("QINGLONG_NOTIFY").lower()
    if switch in DISABLED:
        return False
    configured = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if configured is None:
        # 当前任务未列入平台默认清单。显式全局启用仍可发送。
        return switch in ENABLED

    path = Path(__file__).resolve()
    script_names = {CATALOG_ID, path.name}
    for root in NOTIFY_DIRECTORIES:
        try:
            script_names.add(path.relative_to(root).as_posix())
        except ValueError:
            continue
    return any(
        fnmatch.fnmatchcase(name, selector)
        for selector in re.split(r"[,;\s]+", configured.strip()) if selector
        for name in script_names
    )


# 独立进程限制通知耗时，并屏蔽通知插件可能打印的凭据或原始响应。
NOTIFY_HELPER = """
import importlib
import importlib.util
import json
import sys
from pathlib import Path

directory, title, body = json.load(sys.stdin)
try:
    spec = importlib.util.find_spec("notify")
except Exception:
    spec = None
if spec is not None:
    try:
        send = getattr(importlib.import_module("notify"), "send", None)
    except Exception:
        send = None
    if callable(send):
        sys.exit(4 if send(title, body) is False else 0)

paths = [Path(directory) / "notify.py"] if directory else []
paths.extend(Path(root) / "notify.py" for root in ("/ql/data/scripts", "/ql/scripts"))
for path in paths:
    if not path.is_file():
        continue
    try:
        spec = importlib.util.spec_from_file_location("notify", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["notify"] = module
        sys.path.insert(0, str(path.parent))
        spec.loader.exec_module(module)
        send = getattr(module, "send", None)
    except Exception:
        continue
    if callable(send):
        sys.exit(4 if send(title, body) is False else 0)
sys.exit(3)
"""


def notify_summary(body: str, dry_run: bool, disabled: bool) -> str:
    if disabled or not notification_selected():
        return "已关闭或当前脚本未入选"
    if dry_run:
        return "预演已生成通知摘要，未调用通知组件"
    try:
        process = subprocess.run(
            [sys.executable, "-c", NOTIFY_HELPER],
            input=json.dumps([env("QINGLONG_NOTIFY_DIR"), TITLE, body], ensure_ascii=True),
            text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            cwd=Path(__file__).resolve().parent, timeout=15, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "⚠️ 通知发送失败"
    return {0: "✅ 已交给青龙通知组件", 3: "⚠️ 青龙 notify.py 不可用"}.get(
        process.returncode, "⚠️ 通知发送失败"
    )


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigError("命令行参数无效，请使用 --help 查看用法")


def build_parser() -> argparse.ArgumentParser:
    parser = ArgumentParser(description=TITLE)
    parser.add_argument("--query", "--status", action="store_true", dest="query", help="只查询账号资料和余额")
    parser.add_argument("--only", default="", help="选择账号序号，例如 1,3-4")
    parser.add_argument("--accounts-file", default="", help="兼容 UTF-8 账号文件")
    parser.add_argument("--api-base", default="", help="覆盖 Kakou HTTPS 接口地址")
    parser.add_argument("--wait-seconds", type=float, help="领取后等待余额回读的秒数")
    parser.add_argument("--no-notify", action="store_true", help="关闭本次青龙通知")
    parser.add_argument("--version", action="version", version="1.1.0")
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


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv in (["--help"], ["-h"], ["--version"]):
        build_parser().parse_args(argv)
    started = time.monotonic()
    start_time = timestamp()
    dry_run_value = env("KAKOU_DRY_RUN").lower()
    invalid_dry_run = bool(dry_run_value and dry_run_value not in ENABLED | DISABLED)
    dry_run = invalid_dry_run or dry_run_value in ENABLED
    args = None
    accounts = []
    results = []
    config_error = "KAKOU_DRY_RUN 须设为 1 或 0" if invalid_dry_run else ""
    print(f"========== {TITLE} ==========", flush=True)
    log(f"🚀 开始时间 {start_time}")
    try:
        args = build_parser().parse_args(argv)
    except ConfigError as error:
        config_error = str(error)

    mode = "dry-run" if dry_run else ("query" if args and args.query else "check-in")
    mode_label = {"dry-run": "断网预演", "query": "只读查询", "check-in": "每日签到"}[mode]
    if dry_run and args and args.query:
        mode_label += "（只读查询）"
    log(f"运行模式 {mode_label}")

    if args is not None and not config_error:
        try:
            accounts = load_accounts(args.accounts_file)
            selected = parse_only(args.only, len(accounts))
            base = get_api_base(args.api_base or env("KAKOU_API_BASE"))
            proxy = env("KAKOU_PROXY")
            get_proxy(proxy)
            wait = get_wait(args.wait_seconds)
        except ConfigError as error:
            config_error = str(error)

    if config_error:
        log(f"账号数 {len(accounts)}，待处理 0")
        log(f"❌ 阶段 1 配置校验 · {config_error} · {time.monotonic() - started:.2f} 秒")
    else:
        log(f"账号数 {len(accounts)}，待处理 {len(selected)}，未选 {len(accounts) - len(selected)}")
        secrets = tuple(account.token for account in accounts if account.token)
        if proxy:
            secrets += (proxy,)
        client = None if dry_run else KakouClient(base, wait, proxy, secrets)
        for index in sorted(selected):
            account = accounts[index - 1]
            account_started = time.monotonic()
            trace = Timeline(index)
            log(f"---------- 账号 {index} ----------")
            label = safe_identity(account.name, secrets) or f"账号 {index}"
            if account.error:
                trace.stage("校验账号参数", lambda: None, lambda _: f"❌ {account.error}")
                result = RunResult(index, label, "CONFIG_ERROR", account.error)
            elif dry_run:
                def describe_plan(_) -> str:
                    if args.query:
                        return "⏭️ 已校验本地参数，将查询余额"
                    return "⏭️ 已校验本地参数，将查询余额、提交签到并回读核验"

                trace.stage("检查断网预演计划", lambda: None, describe_plan)
                result = RunResult(index, label, "DRY_RUN", "断网预演通过")
            else:
                result = run_account(index, account, client, query_only=args.query, timeline=trace)
            results.append(result)
            icon = {"ALREADY": "☑️", "DRY_RUN": "⏭️"}.get(result.status, "✅" if result.ok else "❌")
            log(f"{icon} 账号 {index} · {result.username or result.label} · {result.message}")
            log(f"账号 {index} 统计 · {statistics_text(statistics([result]))} · {time.monotonic() - account_started:.2f} 秒")
            emit(result.as_dict())

    summary = build_summary(results)
    if config_error:
        summary["error"] = config_error
    emit(summary)

    account_count = summary["accounts"]
    failed = summary["failed"]
    dry_count = summary["status_counts"].get("DRY_RUN", 0)
    successful = account_count - failed - dry_count
    exit_code = 2 if config_error else (0 if summary["ok"] else 1)
    if config_error or (results and all(result.status == "CONFIG_ERROR" for result in results)):
        status, state = "configuration-error", "配置错误"
    elif failed:
        status, state = ("partial-failure", "部分失败") if failed < account_count else ("failure", "失败")
    elif dry_run:
        status, state = "dry-run", "断网预演通过"
    else:
        status, state = "success", "成功"
    stats = statistics(results)
    body = f"{mode_label} · {state}\n账号总数 {account_count}，成功 {successful}，失败 {failed}，预演 {dry_count}"
    footer, _ = random_text(dry_run=dry_run or bool(config_error), timeout=3.0)
    notification = notify_summary(f"{body}\n{footer}", dry_run, "--no-notify" in argv)
    finished = timestamp()
    elapsed = round(time.monotonic() - started, 3)
    _ql_log_print("---------- 任务统计 ----------", flush=True)
    log(f"账号总数 {account_count}，成功 {successful}，失败 {failed}，预演 {dry_count}")
    log(statistics_text(stats))
    log(f"总耗时 {elapsed:.2f} 秒，完成时间 {finished}")
    log(f"通知状态 · {notification}")
    log(f"最终状态 · {state}")
    _ql_log_machine_emit({
        **summary, "type": "TASK_SUMMARY", "status": status, "mode": mode,
        "dry_run": dry_run, "exit_code": exit_code, "configured_accounts": len(accounts),
        "successful": successful, "dry_run_accounts": dry_count, "tasks": stats,
        "started_at": start_time, "finished_at": finished, "elapsed_seconds": elapsed,
        "notification": notification,
    }, prefix="TASK_SUMMARY=")
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
