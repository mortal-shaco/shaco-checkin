#!/usr/bin/env python3
# name: 科搭每日签到
# cron: 17 11 * * *
# SPDX-License-Identifier: MIT
# 来源：L0NE-6/Codar-Daily，codar_daily.py（d7da64d644ee5824b60f0fbe517140364107d1d1）
#
# Permission is hereby granted, free of charge, to any person obtaining a
# copy of this software and associated documentation files (the "Software"),
# to deal in the Software without restriction, including without limitation
# the rights to use, copy, modify, merge, publish, distribute, sublicense,
# and/or sell copies of the Software, and to permit persons to whom the
# Software is furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included
# in all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS
# OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""Codar daily check-in runner with strict server-side readback.

The account API is intentionally small:

    POST https://api.kuaipaper.com/v1/daily-sign/status
    POST https://api.kuaipaper.com/v1/daily-sign

Both calls use an access-token JWT in ``Authorization: Bearer <token>`` and
send ``{"username": "<account>"}``.  A successful claim is only reported when
a fresh status request confirms a boolean signed field.  A claim receipt by
itself is never treated as success.
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = '科搭每日签到'
_QL_LOG_MODE_VARS = ('CODAR_DRY_RUN',)
_QL_LOG_SCHEMA = (('stages',), ('',), ('accounts',))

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
        print(f"[{stamp}] {message}", file=_ql_log_sys.stderr, flush=True)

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


import argparse
import base64
import fnmatch
import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Optional, Sequence
from urllib.parse import unquote, urlsplit


PROVIDER = "codar"
VERSION = "1.0.0"
TASK_NAME = "科搭每日签到"
CATALOG_ID = "19236dfbb2b7bda1"
DEFAULT_BASE_URL = "https://api.kuaipaper.com"
STATUS_PATH = "/v1/daily-sign/status"
CLAIM_PATH = "/v1/daily-sign"
USER_AGENT = "node"

TOKENS_ENV = "CODAR_TOKENS"
TOKEN_ENV = "CODAR_TOKEN"
COOKIES_ENV = "CODAR_COOKIES"
COOKIE_ENV = "CODAR_COOKIE"
USERNAME_ENV = "CODAR_USERNAME"
READBACK_ATTEMPTS_ENV = "CODAR_READBACK_ATTEMPTS"
READBACK_DELAY_ENV = "CODAR_READBACK_DELAY"
DRY_RUN_ENV = "CODAR_DRY_RUN"

DEFAULT_READBACK_ATTEMPTS = 3
DEFAULT_READBACK_DELAY = 1.0
REQUEST_TIMEOUT = (10, 20)
MAX_RESPONSE_BYTES = 256 * 1024
MAX_RETRY_AFTER = 7 * 24 * 60 * 60
MAX_TOKEN_LENGTH = 8192

SIGNED_FIELDS = ("isSigned", "signed", "hasSigned", "has_signed")
SUCCESS_WORDS = re.compile(r"(?:success|succeeded|成功|领取成功|签到成功)", re.I)
FAILURE_WORDS = re.compile(
    r"(?:failed|failure|error|busy|try\s+again|稍后|失败|繁忙|风控|频繁|维护)",
    re.I,
)
ALREADY_WORDS = re.compile(
    r"(?:"
    r"24\s*小时(?:内)?[^。；;]{0,12}?(?:仅|只能|才)[^。；;]{0,8}?(?:领取|签到)"
    r"|(?:仅|只能)[^。；;]{0,4}(?:领取|签到)?[^。；;]{0,4}(?:一次|1\s*次)"
    r"|once\s+(?:every|in|per)\s+(?:a\s+)?(?:24\s*(?:hours?|h)|day)"
    r"|already\s+(?:claimed|signed|checked\s+in)"
    r"|(?:今日|今天|本次)\s*已经?\s*(?:签到|领取|签过|领过)"
    r"|已经?\s*(?:签到|领取|签过|领过)过?"
    r")",
    re.I,
)
JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")
IDENTITY_FIELDS = ("nickname", "nickName", "displayName", "display_name",
                   "username", "userName", "publicUid", "public_uid", "uid")


class ConfigError(ValueError):
    """An account or runner configuration cannot be used."""


class APIError(RuntimeError):
    """A request failed before a server state could be interpreted."""

    def __init__(
        self,
        kind: str,
        message: str,
        *,
        http_status: Optional[int] = None,
        payload: Any = None,
        retry_after: Optional[int] = None,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.http_status = http_status
        self.payload = payload
        self.retry_after = retry_after


@dataclass
class ApiReply:
    status_code: int
    payload: Any
    headers: Mapping[str, str]


@dataclass
class StatusSnapshot:
    state: str
    retry_after: Optional[int] = None
    http_status: Optional[int] = None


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


def log(message: str) -> None:
    _ql_human_log.human(message)


ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌"}
STATE_LABELS = {"signed": "已签到", "unsigned": "未签到", "unknown": "状态未识别"}


class AccountTimeline:
    stages = ("检查凭据", "查询签到状态", "提交签到", "回读签到状态")

    def __init__(self, logger: Optional[Callable[[str], None]] = None):
        self.logger = logger
        self.stats = dict.fromkeys(ICONS, 0)
        self.index = 0
        self.started = time.monotonic()
        self.stage_started = self.started
        self.pending = False
        self.last_identity = None

    def start(self) -> None:
        self.stage_started = time.monotonic()
        self.index += 1
        self.pending = True
        if self.logger:
            self.logger(f"  {self.index}. {self.stages[self.index - 1]}")

    def finish(self, status: str, detail: str) -> None:
        self.stats[status] += 1
        self.pending = False
        if self.logger:
            elapsed = time.monotonic() - self.stage_started
            self.logger(f"     {ICONS[status]} {detail}（{elapsed:.2f} 秒）")

    def request(self, attempt: int, state: str, http: Optional[int], retry: Optional[int]) -> None:
        if self.logger:
            detail = f"     第 {attempt} 次请求结果 {STATE_LABELS.get(state, state)}"
            if http is not None:
                detail += f"，HTTP {http}"
            if retry is not None:
                detail += f"，服务端建议等待 {retry} 秒"
            self.logger(detail)

    def identity(self, value: Optional[str]) -> None:
        if self.logger and value is not None and value != self.last_identity:
            self.logger(f"     服务端账号 {value}")
            self.last_identity = value

    def finish_account(self, result: Mapping[str, Any]) -> None:
        if self.pending:
            self.finish("success" if result["ok"] else "failed", result["message"])
        while self.index < len(self.stages):
            self.start()
            self.finish("skipped", "本次无需执行")
        if self.logger:
            status = {"DRY_RUN": "skipped", "ALREADY_CLAIMED": "already"}.get(
                result["result"], "success" if result["ok"] else "failed"
            )
            elapsed = time.monotonic() - self.started
            self.logger(f"  {ICONS[status]} {result['result']} · {result['message']}")
            self.logger(f"  账号统计 {_stats_text(self.stats)}，耗时 {elapsed:.2f} 秒")


def _stats_text(stats: Mapping[str, int]) -> str:
    return (f"共 {sum(stats.values())} 项，成功 {stats['success']}，已完成 {stats['already']}，"
            f"跳过 {stats['skipped']}，失败 {stats['failed']}")


def emit(payload: Mapping[str, Any], stream: Any = None) -> None:
    """Write one compact JSON object to stdout."""
    target = sys.stdout if stream is None else stream
    print(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), file=target)


def _unique(values: Iterable[Any]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        text = str(value or "")
        if text and text not in seen:
            seen.add(text)
            result.append(text)
    return result


def _response_identity(payload: Any, secrets: Sequence[str]) -> Optional[str]:
    if not isinstance(payload, Mapping):
        return None
    data = payload.get("data")
    containers = [payload]
    if isinstance(data, Mapping):
        containers.append(data)
    for node in tuple(containers):
        containers.extend(
            node[key] for key in ("user", "account", "profile")
            if isinstance(node.get(key), Mapping)
        )
    for key in IDENTITY_FIELDS:
        for node in containers:
            value = node.get(key)
            if key in ("publicUid", "public_uid", "uid") and type(value) is int:
                value = str(value)
            if not isinstance(value, str) or not value.strip() or len(value) > 160:
                continue
            if not value.isprintable() or JWT_RE.search(value):
                continue
            if re.search(r"(?i)\b(?:bearer\s|(?:cookie|token|session|device[_ -]?id)\s*[:=])", value):
                continue
            if re.search(r"(?<!\d)(?:\+?86[ -]?)?1[3-9](?:[ -]?\d){9}(?!\d)", value):
                continue
            if re.fullmatch(r"\+?\d(?:[ ().-]*\d){6,14}", value) and "uid" not in key.lower():
                continue
            if any(value == secret or (len(secret) >= 6 and secret in value) for secret in secrets):
                continue
            return value
    return None


def _message(payload: Any) -> str:
    if not isinstance(payload, Mapping):
        return ""
    for key in ("message", "msg", "error", "detail"):
        value = payload.get(key)
        if isinstance(value, Mapping):
            nested = _message(value)
            if nested:
                return nested
        elif value not in (None, "", False):
            return str(value)
    data = payload.get("data")
    if isinstance(data, Mapping):
        return _message(data)
    return ""


def _as_number(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            number = float(value)
        except OverflowError:
            return None
    elif isinstance(value, str) and value.strip():
        try:
            number = float(value.strip())
        except ValueError:
            return None
    else:
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _business_codes(payload: Any) -> list[Any]:
    if not isinstance(payload, Mapping):
        return []
    codes: list[Any] = []
    for key in ("code",):
        if key in payload:
            codes.append(payload.get(key))
    for parent in ("data", "detail", "error"):
        nested = payload.get(parent)
        if isinstance(nested, Mapping):
            if "code" in nested:
                codes.append(nested.get("code"))
            deeper = nested.get("error")
            if isinstance(deeper, Mapping) and "code" in deeper:
                codes.append(deeper.get("code"))
    return codes


def _numeric_business_code(payload: Any) -> Optional[int]:
    for raw in _business_codes(payload):
        number = _as_number(raw)
        if number is not None and number.is_integer():
            return int(number)
    return None


def _business_failure(payload: Any) -> bool:
    if not isinstance(payload, Mapping):
        return False
    if payload.get("success") is False:
        return True
    data = payload.get("data")
    if isinstance(data, Mapping) and data.get("success") is False:
        return True
    return any(_as_number(raw) != 200 for raw in _business_codes(payload))


def _is_auth_error(payload: Any) -> bool:
    if isinstance(payload, Mapping):
        for raw in _business_codes(payload):
            number = _as_number(raw)
            if number is not None and int(number) in (401, 403):
                return True
        words = _message(payload).lower()
        if re.search(r"(?:invalid|expired).*(?:token|credential)|登录.*(?:过期|失效)", words):
            return True
    return False


def _is_account_restricted(payload: Any) -> bool:
    if isinstance(payload, Mapping):
        text = json.dumps(payload, ensure_ascii=False, default=str).lower()
        return "account_restricted" in text
    return False


def _header_value(headers: Mapping[str, str], name: str) -> str:
    for key, value in headers.items():
        if str(key).lower() == name.lower():
            return str(value)
    return ""


def _retry_after_from_payload(payload: Any) -> Optional[int]:
    if isinstance(payload, Mapping):
        for key in ("retry_after", "retryAfter"):
            number = _as_number(payload.get(key))
            if number is not None and 0 < number <= MAX_RETRY_AFTER:
                return int(number)
        data = payload.get("data")
        if isinstance(data, Mapping):
            nested = _retry_after_from_payload(data)
            if nested is not None:
                return nested
    return None


def _retry_after(headers: Mapping[str, str], payload: Any) -> Optional[int]:
    stated = _retry_after_from_payload(payload)
    if stated is not None:
        return stated
    raw = _header_value(headers, "Retry-After").strip()
    if re.fullmatch(r"[0-9]{1,9}", raw):
        number = int(raw)
        if 0 < number <= MAX_RETRY_AFTER:
            return number
    return None


def _extract_signed(payload: Any) -> Optional[bool]:
    """Accept only an unambiguous Boolean state across the status envelope."""
    node = payload
    observed = None
    for _ in range(8):
        if isinstance(node, bool):
            return node if observed is None or node is observed else None
        if not isinstance(node, Mapping):
            return observed
        for key in SIGNED_FIELDS:
            if key not in node:
                continue
            value = node[key]
            if not isinstance(value, bool) or (observed is not None and value is not observed):
                return None
            observed = value
        if "data" not in node:
            return observed
        node = node["data"]
    return None


def _b64url_json(segment: str) -> Mapping[str, Any]:
    padded = segment + "=" * (-len(segment) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
        value = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError) as exc:
        raise ConfigError("访问令牌的载荷不是有效的 JSON") from exc
    if not isinstance(value, Mapping):
        raise ConfigError("访问令牌的载荷必须是 JSON 对象")
    return value


def _token_from_text(raw: Any, *, cookie: bool = False) -> str:
    text = str(raw or "").strip().strip("\"'")
    lowered = text.lower()
    if lowered.startswith("authorization:"):
        text = text.split(":", 1)[1].strip()
        lowered = text.lower()
    if lowered.startswith("bearer "):
        text = text[7:].strip()
    if cookie and text.lower().startswith("cookie:"):
        text = text.split(":", 1)[1].strip()
    if not text or len(text) > MAX_TOKEN_LENGTH:
        raise ConfigError("访问令牌缺失或过长")
    if not re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){2}", text):
        raise ConfigError("请填写完整的 JWT 访问令牌")
    _b64url_json(text.split(".")[1])
    return text


def _claims(token: str) -> Mapping[str, Any]:
    return _b64url_json(token.split(".", 1)[1].split(".", 1)[0])


def _username_from_claims(claims: Mapping[str, Any]) -> str:
    value = claims.get("username")
    if not isinstance(value, str):
        return ""
    value = value.strip()
    if not value or len(value) > 128 or any(ord(char) < 32 for char in value):
        return ""
    return value


def _expiry_from_claims(claims: Mapping[str, Any]) -> Optional[int]:
    number = _as_number(claims.get("exp"))
    if number is None:
        return None
    return int(number)


def _cookie_pairs(cookie: str) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for part in cookie.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        key, value = part.split("=", 1)
        pairs.append((key.strip(), unquote(value.strip().strip("\"'"))))
    return pairs


def _token_from_cookie(cookie: str) -> str:
    pairs = _cookie_pairs(cookie)
    preferred = (
        "token",
        "access_token",
        "accesstoken",
        "authorization",
        "jwt",
        "codar_token",
    )
    ordered = sorted(
        pairs,
        key=lambda item: preferred.index(item[0].lower())
        if item[0].lower() in preferred
        else len(preferred),
    )
    for _, value in ordered:
        try:
            return _token_from_text(value, cookie=True)
        except ConfigError:
            continue
    return ""


def _username_from_cookie(cookie: str) -> str:
    for key, value in _cookie_pairs(cookie):
        if key.lower() in ("username", "user_name", "login", "account"):
            if value and len(value) <= 128:
                return value
    return ""


def _prepare_account(account: Mapping[str, Any]) -> dict[str, Any]:
    kind = str(account.get("kind", "")).strip().lower()
    value = str(account.get("value", "") or "").strip()
    if kind not in ("token", "cookie") or not value:
        raise ConfigError("凭据缺失或类型未知")

    cookie = ""
    if kind == "cookie":
        cookie = value
        if cookie.lower().startswith("cookie:"):
            cookie = cookie.split(":", 1)[1].strip()
        if not re.fullmatch(r"[\x20-\x7e]+", cookie):
            raise ConfigError("Cookie 必须为单行可打印 ASCII 请求头")
        token = _token_from_cookie(cookie)
        if not token:
            raise ConfigError("Cookie 中缺少科搭 JWT 访问令牌")
    else:
        token = _token_from_text(value)

    claims = _claims(token)
    jwt_username = _username_from_claims(claims)
    supplied = str(account.get("username", "") or "").strip()
    if not supplied and kind == "cookie":
        supplied = _username_from_cookie(cookie)
    username = supplied or jwt_username
    if not username:
        raise ConfigError("访问令牌中缺少用户名，请补充同一账号的用户名")
    if len(username) > 128 or not username.isprintable():
        raise ConfigError("账号用户名格式无效")
    if jwt_username and supplied and supplied != jwt_username:
        raise ConfigError("提供的用户名与访问令牌中的用户名不一致")

    expires = _expiry_from_claims(claims)
    prepared = {
        "account_index": account.get("account_index"),
        "kind": kind,
        "token": token,
        "cookie": cookie,
        "username": username,
        "expires": expires,
        "expired": expires is not None and expires <= int(time.time()),
    }
    prepared["secrets"] = _unique(
        [
            value,
            token,
            "Bearer " + token,
            cookie,
            *[part for key, part in _cookie_pairs(cookie)
              if key.lower() not in ("username", "user_name", "login", "account")],
        ]
    )
    return prepared


def _split_records(raw: str) -> list[str]:
    return [line for part in raw.split("\n")
            if (line := part.strip()) and not line.startswith("#")]


def _parse_record(line: str, index: int, kind: str, username: str = "") -> dict[str, str]:
    note = "account_%d" % index
    value = line.strip()
    first, delimiter, rest = value.partition("|")
    if first.startswith("username=") and delimiter:
        username, value = first.removeprefix("username="), rest
    elif delimiter and "=" not in first and not first.lower().startswith("cookie:"):
        note, value = first, rest
        legacy_username, legacy_delimiter, credential = rest.partition("|")
        if (legacy_delimiter and "=" not in legacy_username
                and not legacy_username.lower().startswith("cookie:")):
            username, value = legacy_username, credential
    value = value.strip()
    if value.lower().startswith("cookie:"):
        kind = "cookie"
    return {
        "note": note,
        "username": username.strip(),
        "kind": kind,
        "value": value,
    }


def load_accounts(env: Optional[Mapping[str, str]] = None) -> list[dict[str, str]]:
    """Parse multi-account and single-account credentials without logging them."""
    values = os.environ if env is None else env
    token_records = _split_records(str(values.get(TOKENS_ENV, "") or ""))
    cookie_records = _split_records(str(values.get(COOKIES_ENV, "") or ""))
    accounts: list[dict[str, str]] = []

    if token_records or cookie_records:
        for index, line in enumerate(token_records, 1):
            accounts.append(_parse_record(line, index, "token"))
        for index, line in enumerate(cookie_records, 1):
            accounts.append(_parse_record(line, index, "cookie"))
    else:
        token = str(values.get(TOKEN_ENV, "") or "").strip()
        cookie = str(values.get(COOKIE_ENV, "") or "").strip()
        username = str(values.get(USERNAME_ENV, "") or "").strip()
        if token:
            accounts.append(
                {"note": "account_1", "username": username, "kind": "token", "value": token}
            )
        if cookie:
            accounts.append(
                {
                    "note": "account_%d" % (len(accounts) + 1),
                    "username": username,
                    "kind": "cookie",
                    "value": cookie,
                }
            )

    if not accounts:
        raise ConfigError("请配置 CODAR_TOKENS 或兼容的访问令牌、Cookie 环境变量")

    deduped: list[dict[str, str]] = []
    seen: set[str] = set()
    for account in accounts:
        if account["value"]:
            fingerprint = hashlib.sha256(
                ("%s\0%s" % (account["kind"], account["value"])).encode("utf-8", "surrogatepass")
            ).hexdigest()
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
        account["account_index"] = str(len(deduped) + 1)
        deduped.append(account)
    return deduped


def _request_headers(account: Mapping[str, Any]) -> dict[str, str]:
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
        "Authorization": "Bearer " + str(account["token"]),
    }
    cookie = str(account.get("cookie", "") or "").strip()
    if cookie:
        headers["Cookie"] = cookie
    return headers


@dataclass
class HTTPResponse:
    status_code: int
    headers: Mapping[str, str]
    body: bytes

    def json(self) -> Any:
        return json.loads(self.body)


class ServiceSession:
    def request(self, method, url, *, headers, json, timeout, allow_redirects):
        endpoint = urlsplit(url)
        if (allow_redirects or endpoint.scheme != "https"
                or endpoint.netloc != urlsplit(DEFAULT_BASE_URL).netloc
                or endpoint.path not in (STATUS_PATH, CLAIM_PATH)):
            raise APIError("NETWORK_ERROR", "接口地址不符合固定的 HTTPS 配置")
        conn = http.client.HTTPSConnection(endpoint.netloc, timeout=timeout[0])
        try:
            conn.connect()
            conn.sock.settimeout(timeout[1])
            conn.request(method, endpoint.path, body=self.encode_body(json), headers=headers)
            with conn.getresponse() as response:
                body = b""
                if not 300 <= response.status < 400:
                    body = response.read(MAX_RESPONSE_BYTES + 1)
                if len(body) > MAX_RESPONSE_BYTES:
                    if response.status not in (401, 403, 429):
                        raise APIError("INVALID_JSON", "接口响应超过大小限制", http_status=response.status)
                    body = b""
                return HTTPResponse(response.status, dict(response.getheaders()), body)
        finally:
            conn.close()

    @staticmethod
    def encode_body(body):
        return json.dumps(body, ensure_ascii=True, separators=(",", ":")).encode("ascii")


def _request_json(
    session: Any,
    method: str,
    path: str,
    account: dict[str, Any],
    body: Optional[Mapping[str, Any]],
) -> ApiReply:
    try:
        response = session.request(
            method,
            DEFAULT_BASE_URL + path,
            headers=_request_headers(account),
            json=dict(body or {}),
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
        )
    except APIError:
        raise
    except TimeoutError:
        raise APIError("NETWORK_ERROR", "连接或读取接口超时") from None
    except (OSError, http.client.HTTPException):
        raise APIError("NETWORK_ERROR", "无法连接接口或读取接口响应") from None

    try:
        status_code = int(getattr(response, "status_code", 0) or 0)
    except (TypeError, ValueError):
        status_code = 0
    headers = getattr(response, "headers", {}) or {}
    if not isinstance(headers, Mapping):
        headers = {}
    if 300 <= status_code < 400:
        raise APIError("REDIRECT", "接口返回重定向，已停止请求", http_status=status_code)
    if status_code == 0:
        raise APIError("NETWORK_ERROR", "接口没有返回 HTTP 状态")

    try:
        payload = response.json()
    except (ValueError, RecursionError):
        if status_code in (401, 403):
            raise APIError("AUTH_EXPIRED", "登录已过期或凭据无效", http_status=status_code) from None
        if status_code == 429:
            raise APIError("RATE_LIMITED", "请求被限流", http_status=status_code,
                           retry_after=_retry_after(headers, None)) from None
        raise APIError("INVALID_JSON", "接口未返回有效 JSON", http_status=status_code) from None
    if 200 <= status_code < 300 and not _business_failure(payload):
        identity = _response_identity(payload, account.get("secrets", ()))
        if identity is not None:
            account["identity"] = identity
    return ApiReply(status_code=status_code, payload=payload, headers=headers)


def _status_from_reply(reply: ApiReply) -> StatusSnapshot:
    status = reply.status_code
    payload = reply.payload
    if _is_account_restricted(payload):
        raise APIError(
            "ACCOUNT_RESTRICTED",
            "账号 API 访问受限（account_restricted）",
            http_status=status,
            payload=payload,
        )
    if status in (401, 403) or _is_auth_error(payload):
        raise APIError(
            "AUTH_EXPIRED",
            "登录已过期或凭据无效",
            http_status=status,
            payload=payload,
        )
    if status == 429:
        raise APIError(
            "RATE_LIMITED",
            "请求被限流",
            http_status=status,
            payload=payload,
            retry_after=_retry_after(reply.headers, payload),
        )
    if not 200 <= status < 300 or _business_failure(payload):
        raise APIError("BUSINESS_ERROR", "状态接口返回异常", http_status=status, payload=payload)

    signed = _extract_signed(payload)
    retry_after = _retry_after(reply.headers, payload)
    if signed is True:
        return StatusSnapshot("signed", retry_after, status)
    if signed is False:
        return StatusSnapshot("unsigned", retry_after, status)
    return StatusSnapshot("unknown", retry_after, status)


def _query_status(
    session: Any,
    account: dict[str, Any],
) -> StatusSnapshot:
    reply = _request_json(
        session,
        "POST",
        STATUS_PATH,
        account,
        {"username": account["username"]},
    )
    return _status_from_reply(reply)


def _poll_status(
    session: Any,
    account: dict[str, Any],
    *,
    attempts: int,
    delay: float,
    sleep: Callable[[float], None],
    timeline: AccountTimeline,
) -> tuple[StatusSnapshot, Optional[APIError]]:
    last: Optional[StatusSnapshot] = None
    last_error: Optional[APIError] = None
    for index in range(max(1, attempts)):
        try:
            last = _query_status(session, account)
            last_error = None
            timeline.request(index + 1, last.state, last.http_status, last.retry_after)
            timeline.identity(account.get("identity"))
        except APIError as exc:
            last = None
            last_error = exc
            timeline.request(index + 1, exc.kind, exc.http_status, exc.retry_after)
            if exc.kind in ("AUTH_EXPIRED", "ACCOUNT_RESTRICTED", "CONFIG_ERROR", "RATE_LIMITED", "REDIRECT"):
                break
        if last is not None and last.state == "signed":
            break
        if index + 1 < max(1, attempts):
            sleep(delay)
    return last or StatusSnapshot("unknown"), last_error


def _claim_signal(reply: ApiReply) -> tuple[str, str, Optional[int]]:
    status = reply.status_code
    payload = reply.payload
    words = _message(payload)
    retry_after = _retry_after(reply.headers, payload)
    if _is_account_restricted(payload):
        return "ACCOUNT_RESTRICTED", "账号 API 访问受限（account_restricted）", retry_after
    if status in (401, 403) or _is_auth_error(payload):
        return "AUTH_EXPIRED", "登录已过期或凭据无效", retry_after
    if status == 429:
        return "RATE_LIMITED", "请求被限流", retry_after

    code = _numeric_business_code(payload)
    success_flag = isinstance(payload, Mapping) and payload.get("success") is True
    data = payload.get("data") if isinstance(payload, Mapping) else None
    if isinstance(data, Mapping) and data.get("success") is True:
        success_flag = True
    explicit_failure = (
        isinstance(payload, Mapping)
        and (
            payload.get("success") is False
            or (isinstance(data, Mapping) and data.get("success") is False)
        )
    )
    has_success_word = bool(SUCCESS_WORDS.search(words))
    has_failure_word = bool(FAILURE_WORDS.search(words))
    already = bool(ALREADY_WORDS.search(words))

    if explicit_failure:
        return "BUSINESS_ERROR", "领取接口返回失败", retry_after
    if has_failure_word and not has_success_word:
        kind = "BUSINESS_ERROR" if status < 500 else "HTTP_ERROR"
        return kind, "领取失败", retry_after
    if success_flag or has_success_word:
        return "SUCCESS", "服务端返回领取回执", retry_after
    if already:
        return "ALREADY", "服务端表示本轮已领取", retry_after
    if code == 200:
        return "SUCCESS", "服务端返回成功业务码", retry_after
    if code == 400 and retry_after:
        return "ALREADY", "服务端表示本轮已领取", retry_after
    if status >= 400 or _business_failure(payload):
        return "BUSINESS_ERROR", "领取接口返回失败", retry_after
    return "UNKNOWN", "领取回执没有明确成功信号", retry_after


def _failure_from_error(error: APIError, account: Mapping[str, Any], before_state: str) -> dict[str, Any]:
    return _result(
        account,
        error.kind,
        False,
        error.message,
        before_state=before_state,
        http_status=error.http_status,
        retry_after=error.retry_after,
    )


def _result(
    account: Mapping[str, Any],
    result: str,
    ok: bool,
    message: str,
    *,
    before_state: str = "",
    after_state: str = "",
    server_confirmed: bool = False,
    claimed: bool = False,
    http_status: Optional[int] = None,
    claim_signal: str = "",
    retry_after: Optional[int] = None,
    credit: Optional[float] = None,
) -> dict[str, Any]:
    index = account.get("account_index")
    label = f"account_{index}" if index else "account"
    if account.get("kind") == "config":
        label = "config"
    record: dict[str, Any] = {
        "provider": PROVIDER,
        "account": label,
        "credential_kind": str(account.get("kind", "")),
        "result": result,
        "ok": ok,
        "claimed": claimed,
        "server_confirmed": server_confirmed,
        "before_state": before_state,
        "after_state": after_state,
        "claim_signal": claim_signal,
        "http_status": http_status,
        "retry_after": retry_after,
        "message": message,
    }
    if credit is not None:
        record["credit"] = credit
    return record


def _extract_credit(payload: Any) -> Optional[float]:
    if not isinstance(payload, Mapping):
        return None
    candidates = [payload.get("granted")]
    data = payload.get("data")
    if isinstance(data, Mapping):
        candidates.extend([data.get("granted"), data.get("credit"), data.get("points")])
    for value in candidates:
        number = _as_number(value)
        if number is not None and number >= 0:
            return number
    return None


def check_account(
    account: Mapping[str, Any],
    *,
    mode: str = "claim",
    session_factory: Callable[[], Any] = ServiceSession,
    sleep: Callable[[float], None] = time.sleep,
    readback_attempts: int = DEFAULT_READBACK_ATTEMPTS,
    readback_delay: float = DEFAULT_READBACK_DELAY,
    dry_run: bool = False,
    timeline: Optional[AccountTimeline] = None,
) -> dict[str, Any]:
    """Process one account. All failures become a structured result."""
    if timeline is None:
        timeline = AccountTimeline()
    timeline.start()
    try:
        prepared = _prepare_account(account)
    except ConfigError as exc:
        return _result(account, "CONFIG_ERROR", False, str(exc))

    if prepared["expired"]:
        return _result(
            prepared,
            "AUTH_EXPIRED",
            False,
            "访问令牌已过期，请在科搭重新登录",
            before_state="expired",
        )

    timeline.finish("success", "已通过本地凭据格式检查")
    if dry_run:
        return _result(prepared, "DRY_RUN", True, "仅验证本地配置，未连接服务或提交签到")

    session = None
    try:
        timeline.start()
        session = session_factory()
        initial, initial_error = _poll_status(
            session,
            prepared,
            attempts=1,
            delay=0,
            sleep=sleep,
            timeline=timeline,
        )
        if initial_error is not None:
            return _failure_from_error(initial_error, prepared, initial.state)
        if initial.state == "signed":
            timeline.finish("already", "服务端已确认签到")
            return _result(
                prepared,
                "ALREADY_CLAIMED",
                True,
                "服务端状态确认本轮已签到，未重复提交领取",
                before_state="signed",
                after_state="signed",
                server_confirmed=True,
                claimed=True,
                http_status=initial.http_status,
                retry_after=initial.retry_after,
            )
        if initial.state != "unsigned":
            return _result(
                prepared,
                "STATUS_UNRECOGNIZED",
                False,
                "状态接口未提供明确且一致的签到布尔值",
                before_state=initial.state,
                http_status=initial.http_status,
                retry_after=initial.retry_after,
            )
        timeline.finish("success", "服务端已确认尚未签到")
        if mode == "status":
            return _result(
                prepared,
                "AVAILABLE",
                True,
                "服务端状态确认本轮尚未签到，查询模式未提交领取",
                before_state="unsigned",
                after_state="unsigned",
                http_status=initial.http_status,
                retry_after=initial.retry_after,
            )

        timeline.start()
        claim_reply: Optional[ApiReply] = None
        claim_error: Optional[APIError] = None
        try:
            claim_reply = _request_json(
                session,
                "POST",
                CLAIM_PATH,
                prepared,
                {"username": prepared["username"]},
            )
        except APIError as exc:
            claim_error = exc

        claim_http = None
        if claim_reply is not None:
            claim_signal, claim_message, claim_retry = _claim_signal(claim_reply)
            claim_http = claim_reply.status_code
        else:
            claim_signal, claim_message = claim_error.kind, claim_error.message
            claim_retry, claim_http = claim_error.retry_after, claim_error.http_status
        timeline.request(1, claim_signal, claim_http, claim_retry)
        timeline.identity(prepared.get("identity"))
        timeline.finish(
            {"SUCCESS": "success", "ALREADY": "already"}.get(claim_signal, "failed"),
            claim_message,
        )
        if claim_signal in ("AUTH_EXPIRED", "ACCOUNT_RESTRICTED", "RATE_LIMITED", "REDIRECT"):
            return _result(
                prepared, claim_signal, False, claim_message, before_state="unsigned",
                http_status=claim_http, claim_signal=claim_signal, retry_after=claim_retry,
            )

        timeline.start()
        after, after_error = _poll_status(
            session,
            prepared,
            attempts=readback_attempts,
            delay=readback_delay,
            sleep=sleep,
            timeline=timeline,
        )
        credit = _extract_credit(claim_reply.payload) if claim_reply is not None else None
        if after.state == "signed":
            result = "ALREADY_CLAIMED" if claim_signal == "ALREADY" else "CLAIMED"
            return _result(
                prepared,
                result,
                True,
                "服务端回读已确认本轮签到"
                + ("；领取回执=已领取" if claim_signal == "ALREADY" else ""),
                before_state="unsigned",
                after_state="signed",
                server_confirmed=True,
                claimed=True,
                http_status=after.http_status,
                claim_signal=claim_signal,
                retry_after=after.retry_after,
                credit=credit,
            )

        if after.state == "unsigned":
            if claim_signal == "SUCCESS":
                return _result(
                    prepared,
                    "CLAIM_NOT_APPLIED",
                    False,
                    "领取回执没有转化为服务端签到状态",
                    before_state="unsigned",
                    after_state="unsigned",
                    http_status=after.http_status,
                    claim_signal=claim_signal,
                    retry_after=after.retry_after,
                    credit=credit,
                )
            if claim_signal == "ALREADY":
                return _result(
                    prepared,
                    "CLAIM_CONFLICT",
                    False,
                    "领取回执称已领取，但服务端状态仍为未签到",
                    before_state="unsigned",
                    after_state="unsigned",
                    http_status=after.http_status,
                    claim_signal=claim_signal,
                    retry_after=after.retry_after,
                    credit=credit,
                )
            if claim_signal in (
                "AUTH_EXPIRED",
                "ACCOUNT_RESTRICTED",
                "RATE_LIMITED",
                "BUSINESS_ERROR",
                "HTTP_ERROR",
                "NETWORK_ERROR",
                "INVALID_JSON",
                "REDIRECT",
            ):
                return _result(
                    prepared,
                    claim_signal,
                    False,
                    claim_message or "领取请求失败",
                    before_state="unsigned",
                    after_state="unsigned",
                    http_status=after.http_status,
                    claim_signal=claim_signal,
                    retry_after=after.retry_after or claim_retry,
                    credit=credit,
                )
            return _result(
                prepared,
                "UNKNOWN_RESULT",
                False,
                "领取回执不明确，服务端状态仍为未签到",
                before_state="unsigned",
                after_state="unsigned",
                http_status=after.http_status,
                claim_signal=claim_signal,
                retry_after=after.retry_after,
                credit=credit,
            )

        if after_error is not None and after_error.kind in (
            "AUTH_EXPIRED",
            "ACCOUNT_RESTRICTED",
            "RATE_LIMITED",
            "REDIRECT",
        ):
            return _failure_from_error(after_error, prepared, "unsigned")
        if claim_signal in (
            "AUTH_EXPIRED",
            "ACCOUNT_RESTRICTED",
            "RATE_LIMITED",
            "BUSINESS_ERROR",
            "HTTP_ERROR",
            "NETWORK_ERROR",
            "INVALID_JSON",
            "REDIRECT",
        ):
            return _result(
                prepared,
                claim_signal,
                False,
                claim_message or "领取请求失败",
                before_state="unsigned",
                after_state=after.state,
                http_status=claim_reply.status_code if claim_reply is not None else None,
                claim_signal=claim_signal,
                retry_after=claim_retry,
                credit=credit,
            )
        return _result(
            prepared,
            "READBACK_UNCONFIRMED",
            False,
            "领取后未能从服务端确认签到状态",
            before_state="unsigned",
            after_state=after.state,
            http_status=after.http_status,
            claim_signal=claim_signal,
            retry_after=after.retry_after,
            credit=credit,
        )
    except Exception:
        return _result(
            prepared,
            "INTERNAL_ERROR",
            False,
            "执行签到流程时发生内部错误",
        )
    finally:
        close = getattr(session, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass


def build_summary(results: Sequence[Mapping[str, Any]], mode: str) -> dict[str, Any]:
    success = sum(1 for result in results if result.get("ok") is True)
    return {
        "provider": PROVIDER,
        "version": VERSION,
        "mode": mode,
        "accounts": len(results),
        "success": success,
        "failed": len(results) - success,
        "results": [dict(result) for result in results],
    }


def _env_int(env: Mapping[str, str], name: str, default: int, low: int, high: int) -> int:
    raw = str(env.get(name, "") or "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} 必须为整数") from exc
    if not low <= value <= high:
        raise ConfigError(f"{name} 必须在 {low} 至 {high} 之间")
    return value


def _env_float(env: Mapping[str, str], name: str, default: float) -> float:
    raw = str(env.get(name, "") or "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} 必须为数字") from exc
    if not 0 <= value <= 30:
        raise ConfigError(f"{name} 必须在 0 至 30 秒之间")
    return value


class ConfigurationParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ConfigError("命令行参数无效，可使用 --status 查询签到状态")


def build_parser() -> argparse.ArgumentParser:
    parser = ConfigurationParser(description=TASK_NAME)
    parser.add_argument(
        "--status",
        action="store_true",
        help="query status only; never submit a claim",
    )
    parser.add_argument(
        "action",
        nargs="?",
        choices=("status",),
        help=argparse.SUPPRESS,
    )
    return parser


TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
NOTIFY_ROOTS = (Path("/ql/data/scripts"), Path("/ql/scripts"))
NOTIFY_TIMEOUT = 20

# Run Qinglong's notifier in a child process so its logs, failures and hangs
# cannot expose account data in this script's output or change its exit code.
PYTHON_NOTIFY = """
import importlib.util
import sys

title, body, script_dir, *locations = sys.argv[1:]
sys.path.insert(0, script_dir)
try:
    from notify import send
except ImportError:
    send = None
if not callable(send):
    for path in locations:
        spec = importlib.util.spec_from_file_location("notify", path)
        if spec is None or spec.loader is None:
            continue
        module = importlib.util.module_from_spec(spec)
        sys.modules["notify"] = module
        spec.loader.exec_module(module)
        send = getattr(module, "send", None)
        if callable(send):
            break
if not callable(send):
    sys.exit(3)
sys.exit(1 if send(title, body) is False else 0)
"""

JAVASCRIPT_NOTIFY = """
const [path, title, body] = process.argv.slice(1);
const { sendNotify } = require(path);
Promise.resolve(sendNotify(title, body))
  .then(result => { if (result === false) process.exitCode = 1; })
  .catch(() => { process.exitCode = 1; });
"""


def _notify_selected(env: Mapping[str, str], script: Path) -> bool:
    switch = env.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch != "auto" and switch not in TRUE_VALUES:
        return False
    selection = env.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return True
    selectors = re.split(r"[,;\s]+", selection.strip())
    paths = {CATALOG_ID, script.name}
    for root in NOTIFY_ROOTS:
        if script.is_relative_to(root):
            paths.add(script.relative_to(root).as_posix())
    return any(selector in paths or fnmatch.fnmatchcase(script.name, selector)
               for selector in selectors if selector)


def notify_summary(env: Mapping[str, str], body: str, dry_run: bool) -> str:
    try:
        script = Path(__file__).resolve()
        if not _notify_selected(env, script):
            return "disabled"
        if dry_run:
            return "dry-run-skipped"

        roots = list(NOTIFY_ROOTS)
        custom = env.get("QINGLONG_NOTIFY_DIR", "").strip()
        if custom:
            roots.insert(0, Path(custom).resolve())
        python_paths = [str(root / "notify.py") for root in roots if (root / "notify.py").is_file()]
        child_env = dict(env)
        for name in (TOKENS_ENV, TOKEN_ENV, COOKIES_ENV, COOKIE_ENV, USERNAME_ENV):
            child_env.pop(name, None)
        options = dict(env=child_env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=NOTIFY_TIMEOUT, check=False)
        result = subprocess.run(
            [sys.executable, "-I", "-c", PYTHON_NOTIFY, TASK_NAME, body,
             str(script.parent), *python_paths], **options,
        )
        if result.returncode == 0:
            return "sent"
        if result.returncode != 3:
            return "failed"
        for root in roots:
            path = root / "sendNotify.js"
            if path.is_file():
                node = shutil.which("node", path=env.get("PATH", os.defpath))
                if node is None:
                    return "unavailable"
                result = subprocess.run([node, "-e", JAVASCRIPT_NOTIFY, str(path), TASK_NAME, body],
                                        **options)
                return "sent" if result.returncode == 0 else "failed"
    except Exception:
        return "failed"
    return "unavailable"


NOTIFY_LABELS = {
    "sent": "已调用青龙通知",
    "disabled": "按通知开关或名单跳过",
    "dry-run-skipped": "断网预演，已生成摘要并跳过发送",
    "failed": "⚠️ 青龙通知执行失败",
    "unavailable": "⚠️ 未找到可用的青龙通知模块",
}
TASK_STATUS = {
    "success": "✅ 成功", "partial-failure": "⚠️ 部分失败", "failure": "❌ 失败",
    "configuration-error": "❌ 配置错误", "dry-run": "⏭️ 断网预演通过",
}


def main(
    argv: Optional[Sequence[str]] = None,
    *,
    env: Optional[Mapping[str, str]] = None,
    session_factory: Callable[[], Any] = ServiceSession,
    output: Callable[[Mapping[str, Any]], None] = emit,
    sleep: Callable[[float], None] = time.sleep,
    logger: Callable[[str], None] = log,
    machine_output: Callable[[str], None] = print,
) -> int:
    values = os.environ if env is None else env
    dry_flag = values.get(DRY_RUN_ENV, "").strip().lower()
    # Fail closed for a misspelled dry-run switch, including notification.
    dry_run = bool(dry_flag) and dry_flag not in FALSE_VALUES
    mode = "claim"
    accounts: list[dict[str, str]] = []
    results: list[dict[str, Any]] = []
    stats = Counter({status: 0 for status in ICONS})
    start_time = datetime.now().astimezone()
    started = time.monotonic()
    logger(f"━━━━━━ {TASK_NAME} ━━━━━━")
    logger(f"开始时间 {start_time.isoformat(timespec='seconds')}")
    try:
        args = build_parser().parse_args(argv)
        mode = "status" if args.status or args.action == "status" else "claim"
        accounts = load_accounts(values)
        if dry_run and dry_flag not in TRUE_VALUES:
            raise ConfigError("CODAR_DRY_RUN 必须使用受支持的开关值")
        attempts = _env_int(
            values,
            READBACK_ATTEMPTS_ENV,
            DEFAULT_READBACK_ATTEMPTS,
            1,
            10,
        )
        delay = _env_float(values, READBACK_DELAY_ENV, DEFAULT_READBACK_DELAY)
    except ConfigError as exc:
        results.append(_result(
            {"kind": "config"}, "CONFIG_ERROR", False, str(exc),
        ))
    logger(f"运行模式 {'断网预演 · ' if dry_run else ''}{'只读查询' if mode == 'status' else '签到'}")
    logger(f"账号数 {len(accounts)}")
    if results:
        result = results[0]
        logger(f"  1. 配置检查 · ❌ {result['message']}（{time.monotonic() - started:.2f} 秒）")
        stats["failed"] += 1
        output(result)
        exit_code, status, success, failed = 2, "configuration-error", 0, len(accounts)
    else:
        for account in accounts:
            logger(f"── 账号 {account['account_index']} ──")
            timeline = AccountTimeline(logger)
            result = check_account(
                account,
                mode=mode,
                session_factory=session_factory,
                sleep=sleep,
                readback_attempts=attempts,
                readback_delay=delay,
                dry_run=dry_run,
                timeline=timeline,
            )
            timeline.finish_account(result)
            stats.update(timeline.stats)
            results.append(result)
            output(result)
        success = sum(result["ok"] for result in results)
        failed = len(results) - success
        exit_code = int(failed > 0)
        status = (
            ("partial-failure" if success else "failure") if failed
            else ("dry-run" if dry_run else "success")
        )

    output(build_summary(results, mode))
    account_totals = f"账号共 {len(accounts)} 个，成功 {success} 个，失败 {failed} 个"
    body = f"{TASK_STATUS[status]}\n{account_totals}\n{_stats_text(stats)}"
    footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notified = notify_summary(values, body + "\n" + footer, dry_run)
    finished = datetime.now().astimezone().isoformat(timespec="seconds")
    elapsed = round(time.monotonic() - started, 2)
    logger("────────────────────────")
    logger(account_totals)
    logger("阶段统计 " + _stats_text(stats))
    logger(f"通知状态 {NOTIFY_LABELS[notified]}")
    logger(f"结束时间 {finished}，总耗时 {elapsed:.2f} 秒")
    logger(f"最终状态 {TASK_STATUS[status]}")
    machine_summary = {
        "provider": PROVIDER, "mode": mode, "dry_run": dry_run, "status": status,
        "accounts": len(accounts), "success": success, "failed": failed, "stages": dict(stats),
        "elapsed_seconds": elapsed, "finished_at": finished, "notification": notified,
        "exit_code": exit_code,
    }
    if logger is log:
        _ql_human_log.summary(machine_summary)
    machine_output("TASK_SUMMARY=" + json.dumps(machine_summary, ensure_ascii=False, separators=(",", ":")))
    print(footer, flush=True)
    return exit_code


def _configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


if __name__ == "__main__":
    _configure_utf8_stdio()
    sys.exit(main())
