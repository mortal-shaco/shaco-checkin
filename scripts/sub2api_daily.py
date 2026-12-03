#!/usr/bin/env python3
# name: Sub2API 每日签到
# cron: 14 11 * * *
# SPDX-License-Identifier: MIT
# 上游来源及署名：L0NE-6/Sub2API-Daily
# https://github.com/L0NE-6/Sub2API-Daily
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
"""Sub2API daily check-in runner with strict server-side readback."""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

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
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlencode, urlparse
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


_QL_LOG_TITLE = 'Sub2API 每日签到'
_QL_LOG_MODE_VARS = ('SUB2API_DRY_RUN',)
_QL_LOG_SCHEMA = (('subtasks',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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
    if text.startswith(('{', '[')):
        try:
            event = _ql_log_json.loads(text)
        except ValueError:
            event = None
        if isinstance(event, (dict, list)):
            return print(*values, sep=sep, end=end, file=file, flush=flush)
    _ql_human_log.human(text)
# qinglong-human-log: end

def _ql_log_account_entry(values, index):
    if type(values) not in {list, tuple, set, range} or not values:
        return
    _ql_human_log._start()
    if _ql_human_log.total is None:
        _ql_human_log.total = len(values)
        _ql_human_log._line(f'📝 账号数量：{len(values)}')
    if index is None:
        index = (len(_ql_human_log.completed) + (1 if _ql_human_log.current is not None else 0)) + 1
    if type(index) is not int or index < 1 or index == _ql_human_log.current or index in _ql_human_log.completed:
        return
    if _ql_human_log.current is not None:
        _ql_human_log._account_end()
    _ql_human_log.current = index
    _ql_human_log._line(f'==== 账号 {index}/{_ql_human_log.total} 开始 ====')




VERSION = "1.1.0"
PROVIDER = "sub2api"
TITLE = "Sub2API 每日签到"
CATALOG_ID = "c7d3bb13dbe4efb2"
DRY_RUN_ENV = "SUB2API_DRY_RUN"
QUERY_ENV = "SUB2API_QUERY_ONLY"
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}

LOGIN_PATH = "/api/v1/auth/login"
REFRESH_PATH = "/api/v1/auth/refresh"
CHECKIN_STATUS_PATH = "/api/v1/redeem/checkin/status"
CHECKIN_PATH = "/api/v1/redeem/checkin"

ACCOUNTS_ENV = "SUB2API_ACCOUNTS"
SESSIONS_ENV = "SUB2API_SESSIONS"
ACCOUNT_FILE_ENV = "SUB2API_ACCOUNT_FILE"
SITE_ENV = "SUB2API_SITE"
EMAIL_ENV = "SUB2API_EMAIL"
PASSWORD_ENV = "SUB2API_PASSWORD"
ACCESS_TOKEN_ENV = "SUB2API_ACCESS_TOKEN"
USER_ID_ENV = "SUB2API_USER_ID"
PROXY_ENV = "SUB2API_PROXY"
WAIT_ENV = "SUB2API_WAIT_SECONDS"
DEFAULT_TIMEOUT = 20.0
DEFAULT_WAIT_SECONDS = 0.5
MAX_RESPONSE_BYTES = 1024 * 1024
SUCCESS_STATUSES = {"CLAIMED", "ALREADY", "QUERY", "INACTIVE", "DRY_RUN"}
PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+?86[- ]?)?(1[3-9]\d{9})(?!\d)")
INTERNATIONAL_PHONE_PATTERN = re.compile(r"(?<!\w)\+\d(?:[ -]?\d){7,14}(?!\d)")
EMAIL_PATTERN = re.compile(
    r"(?<![A-Za-z0-9._%+-])([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})(?![A-Za-z0-9.-])"
)
RFC3339_PATTERN = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)


class Sub2APIError(Exception):
    """Base class for controlled Sub2API errors."""


class ConfigError(Sub2APIError):
    """Account or command configuration is invalid."""


class SessionExpired(Sub2APIError):
    """The Sub2API session is no longer accepted."""


class ManualRequired(Sub2APIError):
    """The site requires a captcha or another manual login step."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind


class APIError(Sub2APIError):
    """The service returned an HTTP, JSON, or business error."""

    def __init__(self, message: str, *, status: int = 0, code: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.code = code


@dataclass
class Account:
    name: str
    site: str
    email: str = ""
    password: str = ""
    access_token: str = ""
    refresh_token: str = ""
    user_id: str = ""
    identity: str = ""

    @property
    def label(self) -> str:
        value = self.name or self.email or self.user_id or self.site
        return redact_identifier(value)

    @property
    def fingerprint(self) -> Tuple[str, str]:
        return (self.site, self.email or self.user_id or self.access_token)


@dataclass
class CheckinStatus:
    source: str
    enabled: bool
    checked_in_today: bool
    reward_amount: Optional[Decimal] = None
    reward_min: Optional[Decimal] = None
    reward_max: Optional[Decimal] = None


@dataclass
class RunResult:
    index: int
    label: str
    status: str
    message: str
    http_status: int = 0
    reward_amount: Optional[Decimal] = None
    new_balance: Optional[Decimal] = None
    checked_in_at: str = ""
    source: str = ""
    detail_lines: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.status in SUCCESS_STATUSES

    def as_dict(self) -> Dict[str, Any]:
        return {
            "type": "account",
            "provider": PROVIDER,
            "index": self.index,
            "label": self.label,
            "status": self.status,
            "ok": self.ok,
            "message": self.message,
            "http_status": self.http_status,
            "reward_amount": format_decimal(self.reward_amount),
            "new_balance": format_decimal(self.new_balance),
            "checked_in_at": self.checked_in_at,
            "source": self.source,
            "details": list(self.detail_lines),
        }


def emit(payload: Dict[str, Any]) -> None:
    print(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str),
        flush=True,
    )


def env_text(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def redact_phone(text: str) -> str:
    def replace(match: re.Match[str]) -> str:
        phone = match.group(1)
        return "%s****%s" % (phone[:3], phone[-4:])

    return PHONE_PATTERN.sub(replace, str(text or ""))


def redact_email(text: str) -> str:
    def replace(match: re.Match[str]) -> str:
        local, domain = match.group(1), match.group(2)
        visible = local[:1] if local else "*"
        return "%s***@%s" % (visible, domain)

    return EMAIL_PATTERN.sub(replace, str(text or ""))


def redact_identifier(value: Any) -> str:
    text = redact_phone(redact_email(str(value or "").strip()))
    return text[:120] or "Sub2API"


def sanitize_message(message: Any) -> str:
    text = str(message or "").replace("\r", " ").replace("\n", " ").strip()
    return redact_phone(redact_email(text))[:800]


def remember_identity(account: Account, data: Any, *, user_id: bool = False) -> None:
    if not isinstance(data, dict):
        return
    user = data.get("user")
    fields = ("display_name", "displayName", "nickname", "username", "public_uid", "publicUid", "uid")
    candidates = []
    if isinstance(user, dict):
        candidates.extend(user.get(key) for key in fields + ("id",))
    candidates.extend(data.get(key) for key in fields)
    if user_id:
        candidates.extend((data.get("user_id"), data.get("userId")))
    secrets = [
        account.email, account.password, account.access_token, account.refresh_token,
    ]
    for source in (data, user):
        if isinstance(source, dict):
            for key, value in source.items():
                field = key.lower().replace("_", "")
                if type(value) in (str, int) and field in {
                    "email", "password", "phone", "phonenumber", "mobile", "mobilenumber",
                    "cookie", "authorization", "token", "accesstoken", "refreshtoken",
                    "session", "sessionid", "signature", "deviceid", "deviceidentifier",
                }:
                    secrets.append(str(value))
    for candidate in candidates:
        if type(candidate) not in (str, int):
            continue
        value = str(candidate)
        if (
            value.strip() and len(value) <= 160 and value.isprintable()
            and not PHONE_PATTERN.search(value) and not EMAIL_PATTERN.search(value)
            and not INTERNATIONAL_PHONE_PATTERN.search(value)
            and not any(secret and secret in value for secret in secrets)
        ):
            if not account.identity or not value.isdecimal() or account.identity.isdecimal():
                account.identity = value
            return


def parse_decimal(value: Any) -> Optional[Decimal]:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    if not number.is_finite() or abs(number.adjusted()) > 100 or len(number.as_tuple().digits) > 100:
        return None
    return number


def format_decimal(value: Optional[Decimal]) -> Optional[str]:
    if value is None:
        return None
    rendered = format(value, "f")
    return rendered.rstrip("0").rstrip(".") if "." in rendered else rendered


def normalize_token(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    token = value.strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    if not token or any(char.isspace() for char in token):
        return ""
    if any(not 33 <= ord(char) <= 126 for char in token):
        return ""
    return token


def is_loopback(hostname: str) -> bool:
    host = str(hostname or "").lower()
    return host in {"localhost", "127.0.0.1", "::1", "[::1]"}


def normalize_site(value: Any) -> str:
    raw = str(value or "").strip()
    if not raw or len(raw) > 2048:
        raise ConfigError("站点地址为空或过长")
    if any(char.isspace() or ord(char) < 32 for char in raw) or "\\" in raw:
        raise ConfigError("站点地址含无效字符")
    try:
        parsed = urlparse(raw)
        port = parsed.port
    except ValueError:
        raise ConfigError("站点地址或端口无效") from None
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ConfigError("站点地址必须为完整的 HTTP 或 HTTPS 地址")
    if not parsed.hostname or port == 0 or "@" in parsed.netloc or "?" in raw or "#" in raw:
        raise ConfigError("站点地址含无效主机、端口、凭据、查询参数或片段")
    if parsed.scheme == "http" and not is_loopback(parsed.hostname or ""):
        raise ConfigError("请使用 HTTPS 站点地址，HTTP 仅用于本地回环测试")
    path = (parsed.path or "").rstrip("/")
    if re.search(r"(?:^|/)(?:api/)?v1$", path, re.IGNORECASE):
        raise ConfigError("请填写站点首页或部署前缀，去掉 API 版本路径")
    if any(unquote(segment) in {".", ".."} for segment in path.split("/")):
        raise ConfigError("站点地址含路径跳转")
    return "%s://%s%s" % (parsed.scheme, parsed.netloc.lower(), path)


def account_from_object(item: Any) -> Account:
    if not isinstance(item, dict):
        raise ConfigError("账号必须是 JSON 对象")
    account = Account(
        name=str(item.get("name") or item.get("label") or item.get("note") or "").strip(),
        site=normalize_site(item.get("site") or item.get("baseURL") or item.get("base")),
        email=str(item.get("email") or item.get("loginEmail") or "").strip(),
        password=str(item.get("password") or ""),
        access_token=normalize_token(item.get("accessToken") or item.get("access_token") or item.get("token")),
        refresh_token=normalize_token(item.get("refreshToken") or item.get("refresh_token")),
        user_id=str(item.get("userId") or item.get("user_id") or item.get("uid") or "").strip(),
    )
    if not account.access_token and not (account.email and account.password):
        raise ConfigError("需要会话令牌，或同时提供登录邮箱和密码")
    return account


def account_from_line(line: str, *, sessions: bool) -> Account:
    if line.lstrip().startswith("{"):
        try:
            return account_from_object(json.loads(line))
        except (ValueError, RecursionError):
            raise ConfigError("账号行含无效 JSON") from None
    parts = line.split("|", 3)
    if len(parts) != 4:
        raise ConfigError("账号行需要四个字段，或使用单行 JSON 对象")
    name, site, third, fourth = parts
    if sessions:
        return account_from_object(
            {"name": name, "site": site, "accessToken": third, "userId": fourth}
        )
    return account_from_object({"name": name, "site": site, "email": third, "password": fourth})


def parse_account_rows(raw: str, *, sessions: bool = False) -> list[Account | ConfigError]:
    text = raw.strip()
    if not text:
        return []
    if text[0] in "[{":
        try:
            decoded = json.loads(text)
        except (ValueError, RecursionError):
            if text.startswith("["):
                return [ConfigError("账号 JSON 数组无效")]
        else:
            items = decoded.get("accounts", [decoded]) if isinstance(decoded, dict) else decoded
            if not isinstance(items, list):
                return [ConfigError("账号 JSON 的 accounts 字段必须是数组")]
            rows = []
            for item in items:
                try:
                    rows.append(account_from_object(item))
                except ConfigError as error:
                    rows.append(error)
            return rows

    rows = []
    for line in raw.split("\n"):
        line = line.removesuffix("\r")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            rows.append(account_from_line(line, sessions=sessions))
        except ConfigError as error:
            rows.append(error)
    return rows


def parse_accounts(raw: str, *, sessions: bool = False) -> List[Account]:
    accounts = []
    for row in parse_account_rows(raw, sessions=sessions):
        if isinstance(row, ConfigError):
            raise row
        accounts.append(row)
    return accounts


def load_accounts(account_file: Optional[str] = None) -> list[Account | ConfigError]:
    rows = parse_account_rows(os.environ.get(ACCOUNTS_ENV, ""))
    rows.extend(parse_account_rows(os.environ.get(SESSIONS_ENV, ""), sessions=True))
    if not rows:
        path = account_file or env_text(ACCOUNT_FILE_ENV)
        if path:
            try:
                raw = Path(path).read_text(encoding="utf-8")
            except (OSError, ValueError):
                raise ConfigError("无法读取指定的账号文件，请检查路径、权限和 UTF-8 编码") from None
            rows = parse_account_rows(raw)
    if not rows:
        site = env_text(SITE_ENV)
        email = env_text(EMAIL_ENV)
        password = env_text(PASSWORD_ENV)
        access = env_text(ACCESS_TOKEN_ENV)
        user_id = env_text(USER_ID_ENV)
        if site or email or password or access or user_id:
            rows = [account_from_object(
                {"site": site, "email": email, "password": password, "accessToken": access, "userId": user_id}
            )]
    deduped = []
    seen = set()
    for row in rows:
        if isinstance(row, ConfigError):
            deduped.append(row)
        elif row.fingerprint not in seen:
            seen.add(row.fingerprint)
            deduped.append(row)
    if not deduped:
        raise ConfigError("请配置 SUB2API_ACCOUNTS 或兼容账号输入")
    return deduped


def parse_only(value: str, total: int) -> set[int]:
    if not value.strip():
        return set(range(1, total + 1))
    selected: set[int] = set()
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_text, end_text = part.split("-", 1)
            try:
                start, end = int(start_text), int(end_text)
            except ValueError as error:
                raise ConfigError("--only 的账号范围格式无效") from error
            if start > end:
                start, end = end, start
            if start < 1 or end > total:
                raise ConfigError("--only 包含越界账号序号")
            selected.update(range(start, end + 1))
        else:
            try:
                selected.add(int(part))
            except ValueError as error:
                raise ConfigError("--only 的账号序号格式无效") from error
    if not selected or min(selected) < 1 or max(selected) > total:
        raise ConfigError("--only contains an account outside 1..%d" % total)
    return selected


def response_data(payload: Any) -> Any:
    if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        return payload["data"]
    return payload


def response_code(payload: Any) -> str:
    if not isinstance(payload, dict):
        return ""
    for source in (payload, payload.get("data")):
        if isinstance(source, dict):
            for key in ("reason", "error", "code"):
                value = source.get(key)
                if isinstance(value, dict):
                    value = value.get("code") or value.get("reason")
                if value is not None and str(value).strip():
                    return str(value).strip()
    return ""


def response_message(payload: Any) -> str:
    if not isinstance(payload, dict):
        return ""
    for source in (payload, payload.get("data")):
        if isinstance(source, dict):
            for key in ("message", "msg", "detail", "reason"):
                value = source.get(key)
                if value is not None and str(value).strip():
                    return str(value).strip()
    return ""


def business_ok(payload: Dict[str, Any]) -> bool:
    return all(
        source.get("success") is not False
        and all(
            source.get(key) is None or str(source[key]).strip() in {"", "0", "SUCCESS"}
            for key in ("code", "reason", "error")
        )
        for source in (payload, payload.get("data"))
        if isinstance(source, dict)
    )


def is_challenge_text(text: str) -> bool:
    lower = str(text or "").lower()
    return any(
        marker in lower
        for marker in (
            "captcha",
            "turnstile",
            "cf-challenge",
            "__cf_chl_",
            "just a moment",
            "attention required",
            "checking your browser",
            "验证码",
            "人机验证",
            "需要验证",
            "请完成验证",
            "安全验证",
            "驗證碼",
            "人機驗證",
            "需要驗證",
            "請完成驗證",
            "安全驗證",
        )
    )


def is_inactive_response(payload: Any) -> bool:
    code = response_code(payload).upper()
    if code in {
        "DAILY_CHECKIN_DISABLED",
        "CHECKIN_DISABLED",
    }:
        return True
    lower = response_message(payload).lower()
    has_context = any(
        marker in lower
        for marker in ("check-in", "checkin", "check in", "签到", "簽到")
    )
    has_inactive_marker = any(
        marker in lower
        for marker in (
            "not enabled",
            "disabled",
            "not available",
            "未开启",
            "未啟用",
            "未启用",
            "不可用",
        )
    )
    return has_context and has_inactive_marker


def is_checkin_forbidden_response(payload: Any) -> bool:
    return response_code(payload).upper() == "DAILY_CHECKIN_ROLE_FORBIDDEN"


def valid_rfc3339(value: str) -> bool:
    if not RFC3339_PATTERN.match(value):
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Sub2APIClient:
    """HTTP client with an injectable session factory for offline tests."""

    def __init__(
        self,
        timeout: float = DEFAULT_TIMEOUT,
        wait_seconds: float = DEFAULT_WAIT_SECONDS,
        proxy: str = "",
        session_factory: Any = None,
        sleeper: Any = time.sleep,
    ) -> None:
        self.timeout = max(1.0, float(timeout))
        self.wait_seconds = max(0.0, float(wait_seconds))
        self.proxy = str(proxy or "").strip()
        self.session_factory = session_factory
        self.sleeper = sleeper
        self.report_request = None
        proxies = {"http": self.proxy, "https": self.proxy} if self.proxy else {}
        self.opener = build_opener(ProxyHandler(proxies), NoRedirect())

    def _new_session(self) -> Any:
        session = self.session_factory()
        session.headers.update(
            {
                "Accept": "application/json",
                "User-Agent": "Sub2API-Daily/1.0",
            }
        )
        if self.proxy:
            session.proxies.update({"http": self.proxy, "https": self.proxy})
        return session

    def _read_http(self, method, url, headers, body, query):
        if query:
            url += "?" + urlencode(query)
        request = Request(
            url,
            data=json.dumps(body).encode() if body is not None else None,
            headers={**headers, "User-Agent": "Sub2API-Daily/1.0"},
            method=method,
        )
        try:
            response = self.opener.open(request, timeout=self.timeout)
        except HTTPError as error:
            response = error
        with response:
            status = response.code
            if 300 <= status < 400:
                return status, b""
            payload = response.read(MAX_RESPONSE_BYTES + 1)
        if len(payload) > MAX_RESPONSE_BYTES:
            raise APIError("服务端响应超过大小上限", status=status, code="INVALID_RESPONSE")
        return status, payload

    def _request(
        self,
        account: Account,
        method: str,
        path: str,
        *,
        token: str = "",
        body: Optional[Dict[str, Any]] = None,
        query: Optional[Dict[str, Any]] = None,
    ) -> Tuple[int, Any]:
        started = time.monotonic()
        request_name = {
            LOGIN_PATH: "登录", REFRESH_PATH: "刷新会话",
            CHECKIN_STATUS_PATH: "查询状态", CHECKIN_PATH: "签到接口",
        }[path]
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = "Bearer %s" % token
        if body is not None:
            headers["Content-Type"] = "application/json"
        request_kwargs: Dict[str, Any] = {
            "headers": headers,
            "params": query,
            "timeout": self.timeout,
            "allow_redirects": False,
        }
        if body is not None:
            request_kwargs["json"] = body
        try:
            if self.session_factory is None:
                status, text = self._read_http(method, account.site + path, headers, body, query)
            else:
                session = self._new_session()
                try:
                    response = session.request(method, account.site + path, **request_kwargs)
                    status, text = response.status_code, response.text
                finally:
                    session.close()
        except (OSError, URLError, http.client.HTTPException, ValueError):
            if self.report_request:
                self.report_request(f"❌ {request_name} {method} 请求失败 · {time.monotonic() - started:.2f} 秒")
            raise APIError("网络请求失败，请检查站点、代理、证书或请求超时") from None
        except APIError as error:
            if self.report_request:
                self.report_request(
                    f"❌ {request_name} {method} · HTTP {error.status} · {time.monotonic() - started:.2f} 秒"
                )
            raise
        if self.report_request:
            self.report_request(f"{request_name} {method} · HTTP {status} · {time.monotonic() - started:.2f} 秒")
        if 300 <= status < 400:
            raise APIError(
                "站点返回重定向，已停止该请求（HTTP %d）" % status,
                status=status,
                code="REDIRECT",
            )
        try:
            payload = json.loads(text, parse_float=Decimal, parse_int=int)
        except (ValueError, TypeError, RecursionError) as error:
            preview = text.decode("utf-8", errors="replace") if isinstance(text, bytes) else text
            if is_challenge_text(preview):
                raise ManualRequired("CAPTCHA", "Sub2API requires a browser challenge") from error
            if status in (401, 403, 404, 405, 409):
                return status, {}
            raise APIError(
                "站点响应无法解析为 JSON（HTTP %d）" % status,
                status=status,
                code="INVALID_JSON",
            ) from error
        if not isinstance(payload, dict):
            raise APIError(
                "站点 JSON 响应的根节点应为对象（HTTP %d）" % status,
                status=status,
                code="INVALID_RESPONSE",
            )
        if (
            payload.get("requires_captcha") is True
            or payload.get("captcha_required") is True
            or is_challenge_text(response_message(payload))
            or is_challenge_text(response_code(payload))
        ):
            raise ManualRequired("CAPTCHA", "Sub2API requires a browser challenge")
        return status, payload

    def login(self, account: Account) -> str:
        if not account.email or not account.password:
            raise ConfigError("Sub2API account has no email/password for login")
        status, payload = self._request(
            account,
            "POST",
            LOGIN_PATH,
            body={"email": account.email, "password": account.password},
        )
        if status in (401, 403):
            raise SessionExpired("Sub2API login was rejected")
        data = response_data(payload)
        if not isinstance(data, dict):
            raise APIError(
                "Sub2API login data is not an object",
                status=status,
                code="INVALID_RESPONSE",
            )
        if data.get("requires_2fa") or data.get("requires_totp") or data.get("two_factor_required"):
            raise ManualRequired("TWO_FACTOR", "Sub2API login requires 2FA")
        if data.get("requires_captcha") or data.get("captcha_required"):
            raise ManualRequired("CAPTCHA", "Sub2API login requires a captcha")
        if not 200 <= status < 300 or not business_ok(payload):
            raise APIError(
                "登录未通过服务端校验",
                status=status,
            )
        token = normalize_token(data.get("access_token") or data.get("accessToken"))
        if not token:
            raise APIError(
                "Sub2API login returned no access_token",
                status=status,
                code="INVALID_RESPONSE",
            )
        remember_identity(account, data, user_id=True)
        account.access_token = token
        refresh = normalize_token(data.get("refresh_token") or data.get("refreshToken"))
        if refresh:
            account.refresh_token = refresh
        user = data.get("user") if isinstance(data.get("user"), dict) else {}
        if not account.user_id and user.get("id") is not None:
            account.user_id = str(user["id"])
        return token

    def refresh(self, account: Account) -> str:
        if not account.refresh_token:
            raise SessionExpired("Sub2API has no refresh_token")
        status, payload = self._request(
            account,
            "POST",
            REFRESH_PATH,
            body={"refresh_token": account.refresh_token},
        )
        data = response_data(payload)
        if not 200 <= status < 300 or not business_ok(payload):
            raise SessionExpired("Sub2API refresh was rejected")
        if data.get("requires_captcha") or data.get("captcha_required"):
            raise ManualRequired("CAPTCHA", "Sub2API refresh requires a captcha")
        token = normalize_token(data.get("access_token") or data.get("accessToken"))
        if not token:
            raise SessionExpired("Sub2API refresh returned no access_token")
        remember_identity(account, data, user_id=True)
        account.access_token = token
        refresh = normalize_token(data.get("refresh_token") or data.get("refreshToken"))
        if refresh:
            account.refresh_token = refresh
        return token

    def recover(self, account: Account) -> str:
        if account.refresh_token:
            try:
                return self.refresh(account)
            except (SessionExpired, APIError):
                pass
        if account.email and account.password:
            return self.login(account)
        raise SessionExpired(
            "Sub2API session expired and the account has no refresh token or password"
        )

    def status(self, account: Account, token: str) -> Tuple[CheckinStatus, int]:
        status, payload = self._request(account, "GET", CHECKIN_STATUS_PATH, token=token)
        source = "status"
        if status in (404, 405):
            status, payload = self._request(account, "GET", CHECKIN_PATH, token=token)
            source = "legacy"
        if is_checkin_forbidden_response(payload):
            raise APIError(
                "Sub2API check-in is not available for this account",
                status=status,
                code=response_code(payload),
            )
        if (200 <= status < 300 or status in (400, 403)) and is_inactive_response(payload):
            return (
                CheckinStatus(
                    source=source,
                    enabled=False,
                    checked_in_today=False,
                ),
                status,
            )
        if status in (401, 403):
            raise SessionExpired("Sub2API session expired")
        if not 200 <= status < 300:
            raise APIError(
                "签到状态查询失败（HTTP %d）" % status,
                status=status,
                code=response_code(payload),
            )
        if not business_ok(payload):
            raise APIError(
                "签到状态未通过服务端业务校验",
                status=status,
                code=response_code(payload),
            )
        data = response_data(payload)
        if not isinstance(data, dict):
            raise APIError(
                "Sub2API check-in status data is not an object",
                status=status,
                code="INVALID_RESPONSE",
            )
        if isinstance(data.get("enabled"), bool) and isinstance(data.get("checked_in_today"), bool):
            remember_identity(account, data, user_id=True)
            return (
                CheckinStatus(
                    source=source,
                    enabled=data["enabled"],
                    checked_in_today=data["checked_in_today"],
                    reward_amount=parse_decimal(data.get("reward_amount")),
                    reward_min=parse_decimal(data.get("reward_min")),
                    reward_max=parse_decimal(data.get("reward_max")),
                ),
                status,
            )
        if isinstance(data.get("checked_in"), bool) and parse_decimal(data.get("reward")) is not None:
            remember_identity(account, data, user_id=True)
            reward = parse_decimal(data.get("reward"))
            return (
                CheckinStatus(
                    source="legacy",
                    enabled=bool(reward and reward > 0),
                    checked_in_today=data["checked_in"],
                    reward_amount=reward if data["checked_in"] else None,
                ),
                status,
            )
        raise APIError(
            "Sub2API status lacks enabled/checked_in_today or legacy checked_in/reward",
            status=status,
            code="INVALID_RESPONSE",
        )

    def claim(self, account: Account, token: str) -> Tuple[int, Any]:
        return self._request(account, "POST", CHECKIN_PATH, token=token)


STAGES = ("准备会话", "查询今日状态", "领取签到奖励", "回读服务端状态")
STATUS_ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌"}


def log(message: str) -> None:
    _ql_log_print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


class AccountTimeline:
    def __init__(self, index: int, *, visible: bool = True) -> None:
        self.index = index
        self.visible = visible
        self.started = time.monotonic()
        self.outcomes: dict[int, str] = {}

    def print(self, message: str) -> None:
        if self.visible:
            log(f"账号 {self.index} · {message}")

    @contextmanager
    def stage(self, number: int):
        name = STAGES[number - 1]
        started = time.monotonic()
        self.print(f"阶段 {number}/{len(STAGES)} {name} · 开始")
        result = ["success", "完成"]
        try:
            yield result
        except Exception:
            result[:] = ["failed", "阶段异常，请查看账号结果"]
            raise
        finally:
            outcome, detail = result
            self.outcomes[number] = outcome
            self.print(
                f"阶段 {number}/{len(STAGES)} {name} · "
                f"{STATUS_ICONS[outcome]} {detail} · {time.monotonic() - started:.2f} 秒"
            )

    def finish(self, result: RunResult) -> dict[str, int]:
        for number, name in enumerate(STAGES, 1):
            if number not in self.outcomes:
                self.outcomes[number] = "skipped"
                self.print(f"阶段 {number}/{len(STAGES)} {name} · ⏭️ 跳过 · 0.00 秒")
        counts = {outcome: sum(value == outcome for value in self.outcomes.values()) for outcome in STATUS_ICONS}
        outcome = {
            "ALREADY": "already", "DRY_RUN": "skipped", "INACTIVE": "skipped",
        }.get(result.status, "success" if result.ok else "failed")
        self.print(f"{STATUS_ICONS[outcome]} {result.label} · {result.message}")
        self.print(
            f"子任务 {len(STAGES)} · 成功 {counts['success']} · 已完成 {counts['already']} · "
            f"跳过 {counts['skipped']} · 失败 {counts['failed']} · "
            f"耗时 {time.monotonic() - self.started:.2f} 秒"
        )
        return counts


def run_account(
    index: int,
    account: Account,
    client: Sub2APIClient,
    query_only: bool = False,
    timeline: Optional[AccountTimeline] = None,
) -> RunResult:
    trace = timeline if timeline is not None else AccountTimeline(index, visible=False)

    def result(status: str, message: str, **fields) -> RunResult:
        return RunResult(index, account.identity or f"账号 {index}", status, message, **fields)

    def read_status(token: str):
        try:
            state, http_status = client.status(account, token)
        except SessionExpired:
            trace.print("会话失效，尝试刷新或重新登录后再查询")
            token = client.recover(account)
            state, http_status = client.status(account, token)
        return token, state, http_status

    try:
        with trace.stage(1) as step:
            token = account.access_token
            if token:
                step[1] = "已读取会话配置，将由状态接口核验"
            else:
                token = client.login(account)
                step[1] = "邮箱登录成功"

        with trace.stage(2) as step:
            token, before, before_status = read_status(token)
            fields = {"http_status": before_status, "reward_amount": before.reward_amount, "source": before.source}
            step[1] = f"已核验服务端状态（HTTP {before_status}，{'旧接口' if before.source == 'legacy' else '状态接口'}）"
            if not before.enabled:
                return result("INACTIVE", "站点当前没有开启每日签到活动", **fields)
            if query_only:
                return result("QUERY", "查询完成，未发送签到请求", **fields)
            if before.checked_in_today:
                step[:] = ["already", "服务端确认今日已签到"]
                return result("ALREADY", "今日已签到（服务端状态确认）", **fields)

        with trace.stage(3) as step:
            claim_status, payload = client.claim(account, token)
            if claim_status == 401:
                trace.print("签到请求会话失效，恢复会话并检查今日状态")
                token = client.recover(account)
                current, current_http = client.status(account, token)
                if current.checked_in_today:
                    step[:] = ["already", "恢复会话后确认今日已签到"]
                    return result(
                        "ALREADY", "今日已签到（会话恢复后确认）", http_status=current_http,
                        reward_amount=current.reward_amount, source=current.source,
                    )
                if not current.enabled:
                    step[:] = ["skipped", "恢复会话后确认签到活动已关闭"]
                    return result("INACTIVE", "站点当前没有开启每日签到活动", http_status=current_http, source=current.source)
                claim_status, payload = client.claim(account, token)
            fields = {"http_status": claim_status, "source": before.source}
            duplicate = (
                claim_status == 409
                or response_code(payload).upper() == "DAILY_CHECKIN_ALREADY_DONE"
            )
            if duplicate:
                step[:] = ["already", "服务端报告重复领取，继续核验今日状态"]
            else:
                if not 200 <= claim_status < 300 or not business_ok(payload):
                    step[:] = ["failed", f"签到请求未通过校验（HTTP {claim_status}）"]
                    return result("API_ERROR", step[1], **fields)
                data = response_data(payload)
                reward = parse_decimal(data.get("reward_amount"))
                balance = parse_decimal(data.get("new_balance"))
                checked_at = data.get("checked_in_at")
                if reward is None or reward < 0:
                    step[:] = ["failed", "领取响应缺少有效的 reward_amount"]
                elif balance is None:
                    step[:] = ["failed", "领取响应缺少有效的 new_balance"]
                    fields["reward_amount"] = reward
                elif not isinstance(checked_at, str) or not valid_rfc3339(checked_at):
                    step[:] = ["failed", "领取响应缺少有效的 checked_in_at"]
                    fields.update(reward_amount=reward, new_balance=balance)
                else:
                    fields.update(reward_amount=reward, new_balance=balance, checked_in_at=checked_at)
                    remember_identity(account, data, user_id=True)
                    step[1] = f"已核验奖励、余额和签到时间（HTTP {claim_status}）"
                if step[0] == "failed":
                    return result("UNCONFIRMED", step[1], **fields)

        with trace.stage(4) as step:
            if not duplicate and client.wait_seconds:
                client.sleeper(client.wait_seconds)
            try:
                _, after, after_http = read_status(token)
            except Sub2APIError:
                step[:] = ["failed", "无法回读服务端状态"]
                return result("UNCONFIRMED", step[1], **fields)
            fields.update(http_status=after_http, source=after.source)
            if not after.checked_in_today:
                step[:] = ["failed", "服务端状态未确认今日已签到"]
                return result("UNCONFIRMED", step[1], **fields)
            if duplicate:
                step[:] = ["already", "重复领取后已回读确认"]
                fields["reward_amount"] = after.reward_amount
                return result("ALREADY", "今日已签到（重复领取回读确认）", **fields)
            step[1] = "服务端确认今日已签到"
            return result("CLAIMED", "签到成功，服务端已回读今日状态和奖励字段", **fields)
    except ManualRequired as error:
        action = "双重验证" if error.kind == "TWO_FACTOR" else "验证码或浏览器安全验证"
        return result("MANUAL_REQUIRED", f"请在站点手动完成{action}")
    except SessionExpired:
        return result("AUTH_EXPIRED", "会话无效或已过期，请检查凭据或手动登录")
    except ConfigError:
        return result("CONFIG_ERROR", "账号凭据配置无效")
    except APIError as error:
        status = "UNCONFIRMED" if error.code in {"INVALID_RESPONSE", "INVALID_JSON"} else "API_ERROR"
        return result(status, str(error), http_status=error.status)


def build_summary(results: Sequence[RunResult]) -> Dict[str, Any]:
    counts: Dict[str, int] = {}
    for result in results:
        counts[result.status] = counts.get(result.status, 0) + 1
    return {
        "type": "SUMMARY",
        "provider": PROVIDER,
        "ok": bool(results) and all(result.ok for result in results),
        "accounts": len(results),
        "claimed": counts.get("CLAIMED", 0),
        "already": counts.get("ALREADY", 0),
        "query": counts.get("QUERY", 0),
        "inactive": counts.get("INACTIVE", 0),
        "manual_required": counts.get("MANUAL_REQUIRED", 0),
        "failed": sum(1 for result in results if not result.ok),
        "status_counts": counts,
    }


NOTIFY_WORKER = """
import importlib
import importlib.util
import os
import sys
from pathlib import Path

offline, directory, title, body = sys.argv[1:]
if offline == "1":
    def block_external_io(event, args):
        if (
            event.startswith(("socket.", "subprocess.", "ctypes."))
            or event in {"os.system", "os.exec", "os.posix_spawn", "os.fork", "os.forkpty", "os.begin_spawn"}
        ):
            raise PermissionError("Dry-run notification blocks network and external commands")
    sys.addaudithook(block_external_io)
    import site
    sys.path.extend(site.getsitepackages())

sys.path[:0] = [directory, os.getcwd()]
try:
    try:
        module = importlib.import_module("notify")
    except ModuleNotFoundError as error:
        if error.name != "notify":
            raise
        module = None
    sender = getattr(module, "send", None)
    if not callable(sender):
        override = os.environ.get("QINGLONG_NOTIFY_DIR")
        roots = ([override] if override else []) + ["/ql/data/scripts", "/ql/scripts"]
        for root in roots:
            path = Path(root) / "notify.py"
            if not path.is_file():
                continue
            sys.path.insert(0, str(path.parent))
            spec = importlib.util.spec_from_file_location("notify", path)
            module = importlib.util.module_from_spec(spec)
            sys.modules["notify"] = module
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                break
    if not callable(sender):
        sys.exit(3)
    if sender(title, body) is False:
        sys.exit(4)
except Exception:
    sys.exit(4)
"""


def notification_enabled() -> bool:
    switch = env_text("QINGLONG_NOTIFY", "auto").lower()
    if switch in FALSE_VALUES:
        return False
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in TRUE_VALUES
    path = Path(__file__).resolve()
    names = {CATALOG_ID, path.name, "sub2api_daily.py"}
    for scripts_root in (Path("/ql/data/scripts"), Path("/ql/scripts"), Path.cwd()):
        if path.is_relative_to(scripts_root):
            names.add(path.relative_to(scripts_root).as_posix())
    selectors = set(re.split(r"[,;\s]+", selection)) - {""}
    return any(fnmatch.fnmatchcase(name, selector) for selector in selectors for name in names)


def notify_summary(
    summary: Dict[str, Any], status: str, *, dry_run: bool, disabled: bool, footer: str = "",
) -> str:
    if disabled or not notification_enabled():
        return "已关闭或未列入通知名单"
    body = (
        f"{status}\n账号总数 {summary['accounts']}，成功 {summary['accounts'] - summary['failed']}，"
        f"失败 {summary['failed']}。" + ("\n" + footer if footer else "")
    )
    env = {key: value for key, value in os.environ.items() if not key.startswith("SUB2API_")}
    try:
        completed = subprocess.run(
            [
                sys.executable, "-I", "-B", *(["-S"] if dry_run else []),
                "-c", NOTIFY_WORKER, "1" if dry_run else "0",
                str(Path(__file__).resolve().parent), TITLE, body,
            ],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "预演通知失败，保持断网" if dry_run else "通知执行失败或超时"
    if completed.returncode == 3:
        return "未找到青龙 notify.send"
    if dry_run:
        return "通知预演完成" if completed.returncode == 0 else "通知预演未完成，保持断网"
    return "通知接口已调用" if completed.returncode == 0 else "通知执行失败"


class TaskArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ConfigError("命令参数无效，请使用 --help 查看用法")


def build_parser() -> argparse.ArgumentParser:
    parser = TaskArgumentParser(description=TITLE)
    parser.add_argument("--query", "--status", action="store_true", dest="query", help="只查询今日签到状态")
    parser.add_argument("--only", default="", help="选择账号序号，例如 1,3-4")
    parser.add_argument("--accounts-file", default="", help="读取指定的 UTF-8 账号文件")
    parser.add_argument("--wait-seconds", type=float, default=None, help="领取后回读前的等待秒数")
    parser.add_argument("--no-notify", action="store_true", help="关闭本次青龙通知")
    parser.add_argument("--version", action="version", version=VERSION)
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


def main(argv: Optional[Sequence[str]] = None) -> int:
    started_at = datetime.now().astimezone()
    started = time.monotonic()
    args = None
    results: list[RunResult] = []
    tasks = dict.fromkeys(STATUS_ICONS, 0)
    configuration_error = ""
    dry_run_setting = env_text(DRY_RUN_ENV).lower()
    dry_run = bool(dry_run_setting and dry_run_setting not in FALSE_VALUES)
    query = env_text(QUERY_ENV).lower() in TRUE_VALUES
    log(f"──────── {TITLE} ────────")
    log(f"🕒 开始时间 {started_at.isoformat(timespec='seconds')}")
    try:
        args = build_parser().parse_args(argv)
        if dry_run_setting and dry_run_setting not in TRUE_VALUES | FALSE_VALUES:
            raise ConfigError("SUB2API_DRY_RUN 设置无效，请使用 1 或 0")
        query = query or args.query
        accounts = load_accounts(args.accounts_file or None)
        selected = parse_only(args.only, len(accounts))
        wait = args.wait_seconds
        if wait is None:
            try:
                wait = float(env_text(WAIT_ENV, str(DEFAULT_WAIT_SECONDS)))
            except ValueError:
                wait = DEFAULT_WAIT_SECONDS
        if not math.isfinite(wait):
            raise ConfigError("回读等待必须是有限秒数")
    except ConfigError as error:
        configuration_error = str(error)
        accounts, selected = [], set()

    mode = "断网预演" if dry_run else "只查状态" if query else "每日签到"
    log(f"运行模式 {mode} · 账号总数 {len(selected)} · 已配置 {len(accounts)}")
    if configuration_error:
        log(f"配置校验 · ❌ {configuration_error}")
    else:
        client = None if dry_run else Sub2APIClient(wait_seconds=wait, proxy=env_text(PROXY_ENV))
        for index in sorted(selected):
            timeline = AccountTimeline(index)
            timeline.print("开始处理")
            account = accounts[index - 1]
            if isinstance(account, ConfigError):
                with timeline.stage(1) as step:
                    step[:] = ["failed", str(account)]
                result = RunResult(index, f"账号 {index}", "CONFIG_ERROR", str(account))
            elif dry_run:
                with timeline.stage(1) as step:
                    step[1] = "账号格式校验通过"
                action = "查询状态" if query else "查询状态，按需签到并回读"
                result = RunResult(index, f"账号 {index}", "DRY_RUN", f"预演通过，计划{action}")
            else:
                try:
                    client.report_request = timeline.print
                    result = run_account(index, account, client, query, timeline)
                except Exception:
                    result = RunResult(index, f"账号 {index}", "API_ERROR", "账号处理遇到异常")
            counts = timeline.finish(result)
            for outcome, count in counts.items():
                tasks[outcome] += count
            results.append(result)
            emit(result.as_dict())

    summary = build_summary(results)
    if configuration_error:
        legacy_summary = {
            "type": "SUMMARY", "provider": PROVIDER, "ok": False, "accounts": 0,
            "error": configuration_error,
        }
        exit_code, status = 2, "配置错误"
    else:
        legacy_summary = summary
        if results and all(result.status == "CONFIG_ERROR" for result in results):
            exit_code, status = 2, "配置错误"
        elif summary["failed"]:
            exit_code = 1
            status = "部分失败" if summary["failed"] < len(results) else "失败"
        else:
            exit_code, status = 0, "预演通过" if dry_run else "成功"
    emit(legacy_summary)
    footer, _ = random_text(dry_run=dry_run or bool(configuration_error), timeout=3.0)
    notify = notify_summary(summary, status, dry_run=dry_run, disabled=bool(args and args.no_notify), footer=footer)
    finished_at = datetime.now().astimezone()
    elapsed = round(time.monotonic() - started, 2)
    log("------------------------------------------------------------")
    log(
        f"账号总数 {summary['accounts']} · 成功 {summary['accounts'] - summary['failed']} · "
        f"失败 {summary['failed']} · 已签到 {summary['already']} · 活动关闭 {summary['inactive']}"
    )
    log(
        f"子任务 {sum(tasks.values())} · 成功 {tasks['success']} · 已完成 {tasks['already']} · "
        f"跳过 {tasks['skipped']} · 失败 {tasks['failed']}"
    )
    log(f"完成时间 {finished_at.isoformat(timespec='seconds')} · 总耗时 {elapsed:.2f} 秒")
    log(f"通知 {notify} · 最终状态 {status}")
    machine_summary = {
        **summary,
        "ok": exit_code == 0,
        "status": status,
        "mode": mode,
        "dry_run": dry_run,
        "succeeded": summary["accounts"] - summary["failed"],
        "subtasks": {"total": sum(tasks.values()), **tasks},
        "started_at": started_at.isoformat(timespec="seconds"),
        "finished_at": finished_at.isoformat(timespec="seconds"),
        "elapsed_seconds": elapsed,
        "notification": notify,
        "exit_code": exit_code,
    }
    if configuration_error:
        machine_summary["error"] = configuration_error
    _ql_log_print("TASK_SUMMARY=" + json.dumps(machine_summary, ensure_ascii=False), flush=True)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
