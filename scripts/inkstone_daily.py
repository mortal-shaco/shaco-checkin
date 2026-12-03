#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: Inkstone 每月免费墨点
# cron: 8 11 * * *
# SPDX-License-Identifier: MIT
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
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""Claim the monthly free Inkstone ink credits for one or more accounts.

Maintained by L0NE-6. The script uses the console TokenPlan credit APIs and
verifies the result through server-side balance and package readback.

The console accepts the browser uaa-token cookie value as a Bearer token for
the tokenplan credit APIs. A pasted full cookie is reduced to that value.

Environment:
    INKSTONE_TOKENS
        One account per line: ``note|uaa-token`` or a bare token/cookie.
    INKSTONE_TOKEN
        Single account credential. INKSTONE_TOKENS takes precedence.
    INKSTONE_BASE_URL
        Optional trusted HTTPS console URL. Credentials are sent there.
    INKSTONE_MODE
        Set to status for read-only scheduling. Default is claim.
    INKSTONE_DRY_RUN
        Set to 1 to validate configuration and preview the workflow offline.
        Copy uaa-token from the signed-in console's browser storage.

Modes:
    claim   Read balance/packages, claim only when the current monthly free
            package is absent, then re-read balance/packages.
    status  Read balance/packages only. This mode never POSTs or claims.

Every account emits one compact JSON object. The legacy SUMMARY object is
preserved before the final TASK_SUMMARY record.
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = 'Inkstone 每月免费墨点'
_QL_LOG_MODE_VARS = ('INKSTONE_DRY_RUN',)
_QL_LOG_SCHEMA = (('steps',), ('',), ('total',))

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


import argparse
import fnmatch
import http.client
import json
import math
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic
from typing import Any, Callable, Mapping, Optional, Sequence
from urllib.parse import unquote, urlencode, urlsplit, urlunsplit

PROVIDER = "inkstone"
TASK_NAME = "Inkstone 每月免费墨点"
CATALOG_ID = "161723a320ae83a7"
DEFAULT_BASE_URL = "https://discovery.intern-ai.org.cn"
BASE_URL_ENV = "INKSTONE_BASE_URL"
TOKENS_ENV = "INKSTONE_TOKENS"
TOKEN_ENV = "INKSTONE_TOKEN"
MODE_ENV = "INKSTONE_MODE"
DRY_RUN_ENV = "INKSTONE_DRY_RUN"
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}

BALANCE_PATH = "/api/tokenplan/v1/credits/balance"
PACKAGES_PATH = "/api/tokenplan/v1/credits/packages"
FREE_GRANT_PATH = "/api/tokenplan/v1/users/free-grant"
PACKAGE_PAGE_SIZE = 50
PACKAGES_QUERY = (
    ("status", "all"),
    ("page", "1"),
    ("page_size", str(PACKAGE_PAGE_SIZE)),
)

REQUEST_TIMEOUT = 20
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_PACKAGE_PAGES = 20
INELIGIBLE_CODE = -15900
AUTH_BUSINESS_CODES = {-10001, -10002, 401, 403}
BUSINESS_CODE_KEYS = ("code", "errno", "errorCode", "error_code")
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/152.0.0.0 Safari/537.36"
)
BASE_HEADERS = {
    "Accept": "application/json",
    "Accept-Language": "zh-CN",
    "User-Agent": USER_AGENT,
    "sec-ch-ua": '"Chromium";v="152", "Not;A=Brand";v="24", "Google Chrome";v="152"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
}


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


class ConfigError(ValueError):
    """Configuration or credential input error."""


class APIError(RuntimeError):
    """A classified request or response failure."""

    def __init__(
        self,
        result: str,
        message: str,
        *,
        http_status: Optional[int] = None,
    ) -> None:
        super().__init__(message)
        self.result = result
        self.message = message
        self.http_status = http_status


@dataclass(frozen=True)
class BalanceSnapshot:
    available_credits: Optional[float]
    active_package_count: Optional[int]
    http_status: int
    identity: Optional[str] = None


@dataclass(frozen=True)
class PackagesSnapshot:
    items: tuple[Mapping[str, Any], ...]
    total: Optional[int]
    free_grant_present: bool
    http_status: int
    identity: Optional[str] = None


class ConsoleSession:
    """Send HTTPS requests without redirects, proxy lookup, or ambient credentials."""

    def get(self, url, *, headers, timeout, allow_redirects):
        return self._request("GET", url, headers, timeout)

    def post(self, url, *, headers, timeout, allow_redirects):
        return self._request("POST", url, headers, timeout)

    @staticmethod
    def _request(method, url, headers, timeout):
        parsed = urlsplit(url)
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        connection = http.client.HTTPSConnection(parsed.hostname, parsed.port, timeout=timeout)
        try:
            connection.request(method, path, headers=dict(headers))
            response = connection.getresponse()
            body = response.read(MAX_RESPONSE_BYTES + 1) if 200 <= response.status < 300 else b""
            return ConsoleResponse(response.status, body)
        finally:
            connection.close()


@dataclass(frozen=True)
class ConsoleResponse:
    status_code: int
    body: bytes

    def json(self):
        if len(self.body) > MAX_RESPONSE_BYTES:
            raise ValueError("response exceeds size limit")
        return json.loads(self.body)


def emit(payload: Mapping[str, Any]) -> None:
    """Print one compact JSON line."""
    print(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str),
        flush=True,
    )


def _safe_identity(value: Any, secrets: Sequence[str], *, public_uid=False) -> Optional[str]:
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return None
    label = str(value)
    if not label.strip() or len(label) > 120 or not label.isprintable():
        return None
    if any(label == secret or (len(secret) >= 4 and secret in label) for secret in secrets):
        return None
    if re.search(r"(?i)\b(?:bearer\s+|(?:cookie|authorization|token|session|sid|device[_-]?id|signature)\s*[:=])", label):
        return None
    if re.search(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", label):
        return None
    if not public_uid and re.search(r"(?<!\d)(?:\+?86[ -]?)?1[3-9](?:[ -]?\d){9}(?!\d)", label):
        return None
    return label


def _official_identity(payload: Mapping[str, Any], secrets: Sequence[str]) -> Optional[str]:
    sources = [payload, payload.get("data")]
    for source in tuple(sources):
        if isinstance(source, Mapping):
            sources.extend(source.get(key) for key in ("user", "account", "profile"))
    for source in sources:
        if not isinstance(source, Mapping):
            continue
        for key in ("nickname", "username", "display_name", "displayName", "public_uid", "publicUid"):
            identity = _safe_identity(source.get(key), secrets, public_uid=key in {"public_uid", "publicUid"})
            if identity is not None:
                return identity
    return None


def _cookie_secret_parts(raw: str) -> list[str]:
    parts = []
    for part in str(raw or "").split(";"):
        part = part.strip()
        if not part:
            continue
        parts.append(part)
        if "=" in part:
            parts.append(part.split("=", 1)[1].strip())
    return parts


def _credential_secrets(raw: str, token: str) -> list[str]:
    return [item for item in (raw, token, *_cookie_secret_parts(raw)) if item]


def parse_uaa_token(raw: str) -> str:
    """Extract the uaa-token value from a cookie, header, or bare token."""
    text = str(raw or "").strip()
    if not text:
        raise ConfigError("credential is empty")
    text = text.strip("\"'`").strip()
    if not text:
        raise ConfigError("credential is empty")

    lowered = text.lower()
    if lowered.startswith("cookie:"):
        text = text.split(":", 1)[1].strip()
        lowered = text.lower()
    if lowered.startswith("authorization:"):
        text = text.split(":", 1)[1].strip()
        lowered = text.lower()

    match = re.search(
        r"(?:^|;)\s*uaa-token\s*=\s*([^;]*)",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        token = unquote(match.group(1).strip().strip("\"'`"))
        if not token:
            raise ConfigError("uaa-token cookie value is empty")
        return token

    if ";" in text:
        raise ConfigError("cookie input does not contain uaa-token")

    if lowered.startswith("bearer "):
        text = text[7:].strip()

    if not text:
        raise ConfigError("bearer token is empty")
    if text.lower() == "uaa-token":
        raise ConfigError("credential is the cookie name, not its value")
    if re.search(r"\s", text):
        raise ConfigError("credential contains whitespace")
    if re.search(r"=[^=]", text):
        raise ConfigError("cookie input does not contain uaa-token")
    return text


def load_accounts(env: Optional[Mapping[str, str]] = None) -> list[dict[str, Any]]:
    """Keep invalid rows as account failures so other rows can still run."""
    values = os.environ if env is None else env
    multi = str(values.get(TOKENS_ENV, "") or "").strip()
    single = str(values.get(TOKEN_ENV, "") or "").strip()
    if multi:
        rows = []
        for line in multi.split("\n"):
            if not line.strip():
                continue
            note, delimiter, raw = line.partition("|")
            rows.append((note.strip(), raw.strip()) if delimiter else ("", note.strip()))
    elif single and len(single.splitlines()) == 1:
        rows = [("默认账号", single)]
    else:
        raise ConfigError("请设置 INKSTONE_TOKENS 或单行 INKSTONE_TOKEN")

    accounts = []
    secrets = _credential_secrets(single, "") if single else []
    for index, (note, raw) in enumerate(rows, 1):
        account = {"index": index, "note": note}
        token = ""
        try:
            token = parse_uaa_token(raw)
            if re.search(r"[^\x21-\x7e]", token):
                raise ConfigError("Invalid bearer token characters")
        except ConfigError:
            account["config_error"] = "第 %d 个账号的凭据格式无效，请检查 uaa-token" % index
        secrets.extend(_credential_secrets(raw, token))
        account["token"] = token
        accounts.append(account)
    for account in accounts:
        account["secrets"] = secrets
    return accounts


def _normalize_base_url(base_url: str) -> str:
    text = str(base_url or "").strip().rstrip("/")
    if re.search(r"[^\x21-\x7e]|[\\?#@]", text):
        raise ConfigError("INKSTONE_BASE_URL 含有不允许的字符")
    try:
        parsed = urlsplit(text)
        port = parsed.port
    except ValueError:
        raise ConfigError("INKSTONE_BASE_URL 格式无效") from None
    if parsed.scheme != "https" or not parsed.hostname or port == 0:
        raise ConfigError("INKSTONE_BASE_URL 必须是有效的 HTTPS 地址")
    path = parsed.path.rstrip("/")
    return urlunsplit((parsed.scheme, parsed.netloc, path, "", ""))


def resolve_base_url(env: Optional[Mapping[str, str]] = None) -> str:
    values = os.environ if env is None else env
    configured = str(values.get(BASE_URL_ENV, "") or "").strip()
    return _normalize_base_url(configured or DEFAULT_BASE_URL)


def _origin(base_url: str) -> str:
    parsed = urlsplit(base_url)
    return "%s://%s" % (parsed.scheme, parsed.netloc)


def _auth_headers(
    account: Mapping[str, Any],
    base_url: str,
) -> dict[str, str]:
    token = str(account.get("token", "") or "").strip()
    if not token:
        raise ConfigError("account token is empty")
    origin = _origin(base_url)
    headers = dict(BASE_HEADERS)
    headers.update(
        {
            "Authorization": "Bearer " + token,
            "Origin": origin,
            "Referer": origin + "/token-plan/home",
            "sec-fetch-site": "same-origin",
            "sec-fetch-mode": "cors",
            "sec-fetch-dest": "empty",
        }
    )
    return headers


def make_session() -> ConsoleSession:
    """Create an isolated session for one account."""
    return ConsoleSession()


def _optional_number(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number):
        return None
    if number.is_integer():
        return int(number)
    return number


def _optional_int(value: Any) -> Optional[int]:
    number = _optional_number(value)
    return number if isinstance(number, int) and number >= 0 else None


def _format_number(value: Optional[float]) -> str:
    if value is None:
        return "未返回"
    number = float(value)
    if number.is_integer():
        return str(int(number))
    return ("%.6f" % number).rstrip("0").rstrip(".")


def _package_count(snapshot: Optional[PackagesSnapshot]) -> Optional[int]:
    if snapshot is None:
        return None
    if snapshot.total is not None:
        return snapshot.total
    return len(snapshot.items)


def _balance_delta(
    before: Optional[BalanceSnapshot],
    after: Optional[BalanceSnapshot],
) -> Optional[float]:
    if (
        before is None
        or after is None
        or before.available_credits is None
        or after.available_credits is None
    ):
        return None
    return _optional_number(round(after.available_credits - before.available_credits, 6))


def _parse_datetime(value: Any) -> Optional[datetime]:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        number = float(value)
        if number <= 0:
            return None
        seconds = number / 1000 if number > 1_000_000_000_000 else number
        try:
            return datetime.fromtimestamp(seconds, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    text = str(value).strip()
    if not text:
        return None
    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        return _parse_datetime(float(text))
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _package_is_free_grant(package: Mapping[str, Any]) -> bool:
    status = str(package.get("status", "") or "").strip().lower()
    if status in {"expired", "disabled", "deleted", "invalid", "revoked"}:
        return False

    cycle = package.get("current_cycle")
    if isinstance(cycle, Mapping):
        end_at = _parse_datetime(cycle.get("end_at"))
        if end_at is not None and end_at < datetime.now(timezone.utc):
            return False

    remark = " ".join(
        str(package.get(key, "") or "")
        for key in ("remark", "remark_en", "name", "title")
    ).strip()
    lowered = remark.lower()
    free_word = "免费" in remark or "free" in lowered
    monthly_word = (
        "每月" in remark
        or "基础包" in remark
        or "monthly" in lowered
        or "base package" in lowered
    )
    if free_word and monthly_word:
        return True

    identity = " ".join(
        str(package.get(key, "") or "")
        for key in ("pkg_id", "id", "code")
    ).lower()
    return "free" in identity and ("month" in identity or "grant" in identity)


def _payload_message(payload: Any) -> str:
    if not isinstance(payload, Mapping):
        return ""
    for key in ("msg", "message", "detail", "errorMessage", "error"):
        value = payload.get(key)
        if isinstance(value, Mapping):
            nested = _payload_message(value)
            if nested:
                return nested
        elif value not in (None, "", False):
            return str(value)
    return ""


def _business_code(payload: Any) -> Optional[int]:
    if not isinstance(payload, Mapping):
        return None
    for key in BUSINESS_CODE_KEYS:
        value = payload.get(key)
        if type(value) is int:
            return value
        if isinstance(value, str) and re.fullmatch(r"-?[0-9]{1,9}", value.strip()):
            return int(value)
    error = payload.get("error")
    if isinstance(error, Mapping):
        return _business_code(error)
    return None


def _looks_ineligible(message: str) -> bool:
    lowered = str(message or "").lower()
    return any(
        marker in lowered
        for marker in (
            "phonerequired",
            "phone required",
            "bind a phone",
            "绑定手机",
            "未绑定手机",
            "手机号",
        )
    )


def _looks_auth_failure(message: str) -> bool:
    lowered = str(message or "").lower()
    return any(
        marker in lowered
        for marker in (
            "not authenticated",
            "unauthorized",
            "token expired",
            "session expired",
            "request is not authenticated",
            "未认证",
            "鉴权失败",
            "登录已过期",
        )
    )


def _response_status(response: Any) -> int:
    try:
        return int(getattr(response, "status_code", 0) or 0)
    except (TypeError, ValueError):
        return 0


def _api_url(
    base_url: str,
    path: str,
    query: Optional[Sequence[tuple[str, str]]] = None,
) -> str:
    url = base_url + path
    if query:
        url += "?" + urlencode(list(query))
    return url


def _request_json(
    session: Any,
    method: str,
    url: str,
    *,
    headers: Mapping[str, str],
) -> tuple[Mapping[str, Any], int]:
    request = session.get if method == "GET" else session.post
    try:
        response = request(
            url, headers=dict(headers), timeout=REQUEST_TIMEOUT, allow_redirects=False,
        )
    except TimeoutError:
        raise APIError("NETWORK_ERROR", "网络请求超时") from None
    except Exception:
        raise APIError("NETWORK_ERROR", "无法连接墨点服务") from None

    status = _response_status(response)
    if status in (401, 403):
        raise APIError("AUTH_FAILED", "凭据无效或已过期", http_status=status)
    if not 200 <= status < 300:
        descriptions = {429: "接口限流"}
        message = "接口返回重定向" if 300 <= status < 400 else descriptions.get(status, "接口返回错误")
        raise APIError("HTTP_ERROR", message, http_status=status)
    try:
        payload = response.json()
    except (ValueError, RecursionError):
        raise APIError("INVALID_JSON", "接口响应无法解析为限定大小的 JSON", http_status=status) from None
    if not isinstance(payload, Mapping):
        raise APIError("INVALID_RESPONSE", "接口响应不是 JSON 对象", http_status=status)

    code = _business_code(payload)
    message = _payload_message(payload)
    rejected = code != 0 or payload.get("success") is False
    if code == INELIGIBLE_CODE or (rejected and _looks_ineligible(message)):
        raise APIError("INELIGIBLE", "账号需要在官方控制台绑定手机", http_status=status)
    if code in AUTH_BUSINESS_CODES or (rejected and _looks_auth_failure(message)):
        raise APIError("AUTH_FAILED", "凭据无效或已过期", http_status=status)
    if payload.get("success") is False or (code is not None and code != 0):
        raise APIError("BUSINESS_ERROR", "接口业务操作失败", http_status=status)
    if code is None and (
        any(key in payload for key in BUSINESS_CODE_KEYS) or payload.get("success") is not True
    ):
        raise APIError("INVALID_RESPONSE", "接口缺少明确的业务成功标记", http_status=status)
    return payload, status


def parse_balance(
    payload: Mapping[str, Any],
    http_status: int = 0,
    *,
    secrets: Sequence[str] = (),
) -> BalanceSnapshot:
    data = payload.get("data")
    if not isinstance(data, Mapping):
        raise APIError(
            "INVALID_RESPONSE",
            "balance response is missing a data object",
            http_status=http_status,
        )
    credits = _optional_number(data.get("available_credits"))
    active_count = _optional_int(data.get("active_package_count"))
    if credits is None and active_count is None:
        raise APIError("INVALID_RESPONSE", "余额接口缺少可核验的余额或在用包数量", http_status=http_status)
    return BalanceSnapshot(credits, active_count, http_status, _official_identity(payload, secrets))


def parse_packages(
    payload: Mapping[str, Any],
    http_status: int = 0,
    *,
    secrets: Sequence[str] = (),
) -> PackagesSnapshot:
    data = payload.get("data")
    if isinstance(data, Mapping):
        raw_items = data.get("packages")
        if raw_items is None:
            raw_items = data.get("items")
        total = _optional_int(data.get("total"))
        if data.get("total") is not None and total is None:
            raise APIError("INVALID_RESPONSE", "墨点包接口返回的总数无效", http_status=http_status)
        if raw_items is None and total == 0:
            raw_items = []
    elif isinstance(data, list):
        raw_items = data
        total = None
    else:
        raise APIError(
            "INVALID_RESPONSE",
            "packages response is missing data",
            http_status=http_status,
        )
    if not isinstance(raw_items, list) or not all(isinstance(item, Mapping) for item in raw_items):
        raise APIError(
            "INVALID_RESPONSE",
            "packages response data is not a list",
            http_status=http_status,
        )

    items = tuple(raw_items)
    return PackagesSnapshot(
        items=items,
        total=total,
        free_grant_present=any(_package_is_free_grant(item) for item in items),
        http_status=http_status,
        identity=_official_identity(payload, secrets),
    )


def _read_balance(
    session: Any,
    base_url: str,
    headers: Mapping[str, str],
    secrets: Sequence[str],
) -> BalanceSnapshot:
    payload, status_code = _request_json(
        session,
        "GET",
        _api_url(base_url, BALANCE_PATH),
        headers=headers,
    )
    return parse_balance(payload, status_code, secrets=secrets)


def _read_packages(
    session: Any,
    base_url: str,
    headers: Mapping[str, str],
    secrets: Sequence[str],
) -> PackagesSnapshot:
    items = []
    seen_pages = []
    identity = None
    total = None
    for page in range(1, MAX_PACKAGE_PAGES + 1):
        query = dict(PACKAGES_QUERY)
        query["page"] = str(page)
        payload, status = _request_json(
            session, "GET", _api_url(base_url, PACKAGES_PATH, tuple(query.items())), headers=headers,
        )
        snapshot = parse_packages(payload, status, secrets=secrets)
        if snapshot.items and snapshot.items in seen_pages:
            break
        seen_pages.append(snapshot.items)
        items.extend(snapshot.items)
        identity = identity or snapshot.identity
        if total is None:
            total = snapshot.total
        if snapshot.total is not None and snapshot.total != total:
            break
        if total is not None and len(items) > total:
            break
        if snapshot.free_grant_present:
            return PackagesSnapshot(tuple(items), total, True, status, identity)
        if (total is not None and len(items) == total) or (
            total is None and len(snapshot.items) < PACKAGE_PAGE_SIZE
        ):
            return PackagesSnapshot(tuple(items), total, False, status, identity)
        if not snapshot.items:
            break
    raise APIError("INVALID_RESPONSE", "墨点包分页不完整，无法确认本月领取状态", http_status=status)


def _read_snapshots(
    session: Any,
    base_url: str,
    headers: Mapping[str, str],
    secrets: Sequence[str],
    log: Optional["AccountLog"] = None,
) -> tuple[BalanceSnapshot, PackagesSnapshot]:
    balance = _read_balance(session, base_url, headers, secrets)
    if log is not None:
        log.identity(balance.identity)
        log.detail("✅ 余额查询通过（HTTP %d）" % balance.http_status)
    packages = _read_packages(session, base_url, headers, secrets)
    if log is not None:
        log.identity(packages.identity)
        log.detail("✅ 墨点包查询通过（HTTP %d）。%s" % (packages.http_status, _snapshot_message(balance, packages)))
    return balance, packages


def _claim_has_received(payload: Mapping[str, Any]) -> Optional[bool]:
    data = payload.get("data")
    if not isinstance(data, Mapping):
        return None
    value = data.get("has_received")
    if isinstance(value, bool):
        return value
    if type(value) is int and value in (0, 1):
        return bool(value)
    return None


def _snapshot_message(
    balance: Optional[BalanceSnapshot],
    packages: Optional[PackagesSnapshot],
) -> str:
    available = None if balance is None else balance.available_credits
    count = _package_count(packages)
    if count is None:
        count = 0
    return "余额 %s，墨点包 %d 个" % (_format_number(available), count)


def _result(
    account: Mapping[str, Any],
    mode: str,
    result: str,
    ok: bool,
    message: str,
    *,
    phase: str,
    http_status: Optional[int] = None,
    claim_request_sent: bool = False,
    claimable: Optional[bool] = None,
    granted: bool = False,
    already_claimed: bool = False,
    ineligible: bool = False,
    before_balance: Optional[BalanceSnapshot] = None,
    before_packages: Optional[PackagesSnapshot] = None,
    after_balance: Optional[BalanceSnapshot] = None,
    after_packages: Optional[PackagesSnapshot] = None,
    error_kind: str = "",
) -> dict[str, Any]:
    before_count = _package_count(before_packages)
    after_count = _package_count(after_packages)
    delta = _balance_delta(before_balance, after_balance)
    before_credits = (
        None if before_balance is None else before_balance.available_credits
    )
    after_credits = (
        None if after_balance is None else after_balance.available_credits
    )
    label = _safe_identity(account.get("note"), account.get("secrets", ()))
    if label and re.fullmatch(r"[^@\s]+@[^@\s]+", label):
        local, domain = label.split("@", 1)
        label = "%s***@%s" % (local[:1], domain)
    return {
        "account": label or "account_%d" % account.get("index", 1),
        "provider": PROVIDER,
        "mode": mode,
        "result": result,
        "ok": ok,
        "message": message,
        "phase": phase,
        "http_status": http_status,
        "read_only": mode == "status",
        "query_side_effect": False,
        "claim_side_effect": True,
        "claim_request_sent": claim_request_sent,
        "side_effect": FREE_GRANT_PATH if claim_request_sent else "none",
        "claimable": claimable,
        "granted": granted,
        "claimed": granted,
        "already_claimed": already_claimed,
        "ineligible": ineligible,
        "balance_before": before_credits,
        "balance_after": after_credits,
        "balance_delta": delta,
        "credits": after_credits if after_credits is not None else before_credits,
        "packages_before": before_count,
        "packages_after": after_count,
        "package_delta": (
            None
            if before_count is None or after_count is None
            else after_count - before_count
        ),
        "free_grant_package_before": (
            None
            if before_packages is None
            else before_packages.free_grant_present
        ),
        "free_grant_package_after": (
            None
            if after_packages is None
            else after_packages.free_grant_present
        ),
        "error_kind": error_kind,
    }


def _normalize_mode(mode: str) -> str:
    normalized = str(mode or "claim").strip().lower()
    if normalized not in ("claim", "status"):
        raise ConfigError("INKSTONE_MODE 必须是 claim 或 status")
    return normalized


def check_account(
    account: Mapping[str, Any],
    *,
    mode: str = "claim",
    base_url: Optional[str] = None,
    session_factory: Callable[[], Any] = make_session,
    dry_run: bool = False,
    log: Optional["AccountLog"] = None,
) -> dict[str, Any]:
    """Process one account. One account's failure never stops the next."""
    try:
        resolved_mode = _normalize_mode(mode)
    except ConfigError as exc:
        return _result(
            account,
            "claim",
            "CONFIG_ERROR",
            False,
            str(exc),
            phase="config",
            error_kind="CONFIG",
        )

    try:
        if account.get("config_error"):
            raise ConfigError(account["config_error"])
        resolved_base_url = _normalize_base_url(
            base_url or resolve_base_url()
        )
        headers = _auth_headers(account, resolved_base_url)
    except ConfigError as exc:
        return _result(
            account,
            resolved_mode,
            "CONFIG_ERROR",
            False,
            str(exc),
            phase="config",
            error_kind="CONFIG",
        )

    if dry_run:
        if log is not None:
            log.finish("success", "凭据和地址格式检查通过")
        return _result(account, resolved_mode, "DRY_RUN", True, "离线预演通过", phase="complete")

    secrets = account.get("secrets", ())
    session = None
    phase = "query"
    claim_request_sent = False
    before_balance: Optional[BalanceSnapshot] = None
    before_packages: Optional[PackagesSnapshot] = None
    after_balance: Optional[BalanceSnapshot] = None
    after_packages: Optional[PackagesSnapshot] = None

    try:
        if log is not None:
            log.start(2)
        try:
            session = session_factory()
        except Exception:
            return _result(
                account,
                resolved_mode,
                "SESSION_ERROR",
                False,
                "无法创建账号会话",
                phase="query",
                error_kind="SESSION",
            )

        if hasattr(session, "trust_env"):
            session.trust_env = False
        if hasattr(session, "headers"):
            session.headers.update(BASE_HEADERS)

        before_balance, before_packages = _read_snapshots(
            session,
            resolved_base_url,
            headers,
            secrets,
            log,
        )

        if resolved_mode == "status":
            available = not before_packages.free_grant_present
            if available:
                result = "AVAILABLE"
                message = "本月免费墨点可领取；" + _snapshot_message(
                    before_balance,
                    before_packages,
                )
            else:
                result = "ALREADY_CLAIMED"
                message = "本月免费墨点已领取；" + _snapshot_message(
                    before_balance,
                    before_packages,
                )
            return _result(
                account,
                resolved_mode,
                result,
                True,
                message,
                phase="complete",
                http_status=before_packages.http_status,
                claim_request_sent=False,
                claimable=available,
                already_claimed=not available,
                before_balance=before_balance,
                before_packages=before_packages,
                after_balance=before_balance,
                after_packages=before_packages,
            )

        if before_packages.free_grant_present:
            return _result(
                account,
                resolved_mode,
                "ALREADY_CLAIMED",
                True,
                "本月免费墨点已领取；" + _snapshot_message(
                    before_balance,
                    before_packages,
                ),
                phase="complete",
                http_status=before_packages.http_status,
                claim_request_sent=False,
                claimable=False,
                already_claimed=True,
                before_balance=before_balance,
                before_packages=before_packages,
                after_balance=before_balance,
                after_packages=before_packages,
            )

        claim_request_sent = True
        phase = "claim"
        if log is not None:
            log.start(3)
        claim_payload, claim_status = _request_json(
            session,
            "POST",
            _api_url(resolved_base_url, FREE_GRANT_PATH),
            headers=headers,
        )
        has_received = _claim_has_received(claim_payload)
        if log is not None:
            log.identity(_official_identity(claim_payload, secrets))
            log.detail("✅ 领取接口业务响应通过（HTTP %d）" % claim_status)
            log.start(4)

        phase = "readback"
        after_balance, after_packages = _read_snapshots(
            session,
            resolved_base_url,
            headers,
            secrets,
            log,
        )
        new_free_package = (
            after_packages.free_grant_present
            and not before_packages.free_grant_present
        )
        if new_free_package:
            message = (
                "本月免费墨点到账；余额 %s -> %s，墨点包 %d -> %d"
                % (
                    _format_number(before_balance.available_credits),
                    _format_number(after_balance.available_credits),
                    _package_count(before_packages) or 0,
                    _package_count(after_packages) or 0,
                )
            )
            return _result(
                account,
                resolved_mode,
                "GRANTED",
                True,
                message,
                phase="complete",
                http_status=after_packages.http_status or claim_status,
                claim_request_sent=True,
                claimable=True,
                granted=True,
                before_balance=before_balance,
                before_packages=before_packages,
                after_balance=after_balance,
                after_packages=after_packages,
            )

        if has_received is True:
            message = (
                "服务端 free-grant 返回 has_received=true；"
                "余额和墨点包未观察到新增，按服务端领取状态确认；"
                + _snapshot_message(after_balance, after_packages)
            )
            return _result(
                account,
                resolved_mode,
                "CLAIMED",
                True,
                message,
                phase="readback",
                http_status=after_packages.http_status or claim_status,
                claim_request_sent=True,
                claimable=True,
                granted=True,
                before_balance=before_balance,
                before_packages=before_packages,
                after_balance=after_balance,
                after_packages=after_packages,
            )

        if has_received is False:
            return _result(
                account,
                resolved_mode,
                "CLAIM_NOT_APPLIED",
                False,
                "领取接口返回 has_received=false；"
                + _snapshot_message(after_balance, after_packages),
                phase="readback",
                http_status=after_packages.http_status or claim_status,
                claim_request_sent=True,
                claimable=True,
                before_balance=before_balance,
                before_packages=before_packages,
                after_balance=after_balance,
                after_packages=after_packages,
                error_kind="CLAIM_NOT_APPLIED",
            )

        return _result(
            account,
            resolved_mode,
            "READBACK_UNCONFIRMED",
            False,
            "领取接口已返回，但回读未确认本月免费包到账；"
            + _snapshot_message(after_balance, after_packages),
            phase="readback",
            http_status=after_packages.http_status or claim_status,
            claim_request_sent=True,
            claimable=True,
            before_balance=before_balance,
            before_packages=before_packages,
            after_balance=after_balance,
            after_packages=after_packages,
            error_kind="READBACK_UNCONFIRMED",
        )
    except APIError as exc:
        if phase == "readback" and claim_request_sent:
            message = "领取请求已发送，但回读失败：%s" % exc.message
            error_kind = "READBACK_" + exc.result
        elif phase == "claim" and claim_request_sent:
            message = "领取请求失败：%s" % exc.message
            error_kind = "CLAIM_" + exc.result
        else:
            message = exc.message
            error_kind = exc.result
        return _result(
            account,
            resolved_mode,
            exc.result,
            False,
            message,
            phase=phase,
            http_status=exc.http_status,
            claim_request_sent=claim_request_sent,
            ineligible=exc.result == "INELIGIBLE",
            before_balance=before_balance,
            before_packages=before_packages,
            after_balance=after_balance,
            after_packages=after_packages,
            error_kind=error_kind,
        )
    except ConfigError as exc:
        return _result(
            account,
            resolved_mode,
            "CONFIG_ERROR",
            False,
            str(exc),
            phase=phase,
            claim_request_sent=claim_request_sent,
            before_balance=before_balance,
            before_packages=before_packages,
            after_balance=after_balance,
            after_packages=after_packages,
            error_kind="CONFIG",
        )
    except Exception:
        return _result(
            account,
            resolved_mode,
            "UNEXPECTED_ERROR",
            False,
            "处理账号时发生意外错误",
            phase=phase,
            claim_request_sent=claim_request_sent,
            before_balance=before_balance,
            before_packages=before_packages,
            after_balance=after_balance,
            after_packages=after_packages,
            error_kind="UNEXPECTED",
        )
    finally:
        close = getattr(session, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                if log is not None:
                    log.detail("⚠️ 释放账号会话时发生错误")


STAGES = {
    1: "检查账号配置",
    2: "查询余额与墨点包",
    3: "领取本月免费墨点",
    4: "回读余额与墨点包",
}
OUTCOME_ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌"}


def timeline(message: str) -> None:
    _ql_log_print("[%s] %s" % (datetime.now().strftime("%H:%M:%S"), message), flush=True)


class AccountLog:
    def __init__(self, index):
        self.index = index
        self.account_started = monotonic()
        self.number = 0
        self.active_since = None
        self.official_name = None
        self.counts = dict.fromkeys(OUTCOME_ICONS, 0)

    def detail(self, message):
        timeline("账号 %d｜%s" % (self.index, message))

    def identity(self, name):
        if name is not None and self.official_name is None:
            self.official_name = name
            self.detail("官方账号 %s" % name)

    def start(self, number):
        self.finish("success", "通过")
        self.number = number
        self.active_since = monotonic()
        self.detail("阶段 %d %s 开始" % (number, STAGES[number]))

    def finish(self, outcome, message):
        if self.active_since is None:
            return
        elapsed = monotonic() - self.active_since
        self.active_since = None
        self.counts[outcome] += 1
        self.detail("阶段 %d %s %s %s（%.2f 秒）" % (
            self.number, STAGES[self.number], OUTCOME_ICONS[outcome], message, elapsed,
        ))

    def complete(self, result, dry_run):
        message = result["message"]
        if result["http_status"] is not None:
            message += "（HTTP %d）" % result["http_status"]
        self.finish("success" if result["ok"] else "failed", message)
        for number in range(self.number + 1, len(STAGES) + 1):
            self.number = number
            self.active_since = monotonic()
            if number == 3 and result["already_claimed"] and result["mode"] == "claim":
                self.finish("already", "本月已领取")
            else:
                reason = "前序阶段未通过"
                if result["ok"]:
                    reason = "离线预演跳过真实请求" if dry_run else "此模式或账户状态无需执行"
                self.finish("skipped", reason)
        if self.official_name is not None:
            result["identity"] = self.official_name
        result["steps"] = {"total": len(STAGES), **self.counts}
        elapsed = monotonic() - self.account_started
        self.detail("统计 总任务 %d，成功 %d，已完成 %d，跳过 %d，失败 %d，耗时 %.2f 秒" % (
            len(STAGES), self.counts["success"], self.counts["already"],
            self.counts["skipped"], self.counts["failed"], elapsed,
        ))


def run_accounts(
    accounts: Sequence[Mapping[str, Any]],
    *,
    mode: str = "claim",
    base_url: Optional[str] = None,
    session_factory: Callable[[], Any] = make_session,
    output: Callable[[Mapping[str, Any]], None] = emit,
    dry_run: bool = False,
) -> list[dict[str, Any]]:
    """Process every account independently and print one JSON line each."""
    resolved_mode = _normalize_mode(mode)
    resolved_base_url = _normalize_base_url(base_url or resolve_base_url())
    results = []
    for index, account in enumerate(accounts, 1):
        log = AccountLog(index)
        log.start(1)
        result = check_account(
            account,
            mode=resolved_mode,
            base_url=resolved_base_url,
            session_factory=session_factory,
            dry_run=dry_run,
            log=log,
        )
        log.complete(result, dry_run)
        results.append(result)
        output(result)
    return results


def build_summary(
    results: Sequence[Mapping[str, Any]],
    mode: str = "claim",
) -> dict[str, Any]:
    resolved_mode = _normalize_mode(mode)
    total = len(results)
    success = sum(1 for item in results if item.get("ok") is True)
    failed = total - success
    granted = sum(1 for item in results if item.get("granted") is True)
    already = sum(
        1 for item in results if item.get("already_claimed") is True
    )
    ineligible = sum(1 for item in results if item.get("ineligible") is True)
    available = sum(
        1 for item in results if item.get("result") == "AVAILABLE"
    )
    claim_requests = sum(
        1 for item in results if item.get("claim_request_sent") is True
    )
    return {
        "provider": PROVIDER,
        "result": "SUMMARY",
        "status": "success" if failed == 0 and total > 0 else "failed",
        "ok": failed == 0 and total > 0,
        "mode": resolved_mode,
        "read_only": resolved_mode == "status",
        "query_side_effect": False,
        "claim_side_effect": True,
        "claim_requests": claim_requests,
        "side_effect": FREE_GRANT_PATH if claim_requests else "none",
        "accounts": total,
        "total": total,
        "success": success,
        "failed": failed,
        "granted": granted,
        "already_granted": already,
        "available": available,
        "ineligible": ineligible,
        "results": [dict(item) for item in results],
    }


NOTIFIER_TIMEOUT = 30
NOTIFY_DIRS = (Path("/ql/data/scripts"), Path("/ql/scripts"))
PYTHON_NOTIFY = """
import importlib
import importlib.util
import json
import sys
from pathlib import Path

title, body = json.load(sys.stdin)
sys.path.insert(0, sys.argv[1])
if importlib.util.find_spec('notify') is not None:
    sender = getattr(importlib.import_module('notify'), 'send', None)
    if callable(sender):
        sys.exit(1 if sender(title, body) is False else 0)
for directory in sys.argv[2:]:
    path = Path(directory) / 'notify.py'
    if path.is_file():
        sys.path.insert(0, str(path.parent))
        spec = importlib.util.spec_from_file_location('notify', path)
        module = importlib.util.module_from_spec(spec)
        sys.modules['notify'] = module
        spec.loader.exec_module(module)
        sender = getattr(module, 'send', None)
        if callable(sender):
            sys.exit(1 if sender(title, body) is False else 0)
sys.exit(10)
"""
JAVASCRIPT_NOTIFY = """
const args = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const { sendNotify } = require(process.argv[1]);
Promise.resolve(sendNotify(...args)).then(result => {
    if (result === false) process.exitCode = 1;
}, () => { process.exitCode = 1; });
"""


def _notification_enabled(env: Mapping[str, str], script_path: Path) -> bool:
    switch = str(env.get("QINGLONG_NOTIFY", "auto")).strip().lower()
    if switch in DISABLED or switch not in ENABLED | {"auto", ""}:
        return False
    if "QINGLONG_NOTIFY_SCRIPTS" not in env:
        return switch in ENABLED
    names = {script_path.name, CATALOG_ID}
    for root in (Path(env.get("QL_DIR") or "/ql") / "data/scripts", *NOTIFY_DIRS):
        try:
            names.add(script_path.relative_to(root).as_posix())
        except ValueError:
            continue
    selectors = re.split(r"[,;\s]+", env.get("QINGLONG_NOTIFY_SCRIPTS", "").strip())
    return any(fnmatch.fnmatchcase(name, selector) for selector in selectors if selector for name in names)


def notify_summary(env: Mapping[str, str], body: str, *, dry_run: bool) -> str:
    script_path = Path(__file__).resolve()
    if not _notification_enabled(env, script_path):
        return "disabled"
    if dry_run:
        timeline("⏭️ 离线通知预演｜" + body)
        return "dry-run"

    search_dirs = NOTIFY_DIRS
    if env.get("QINGLONG_NOTIFY_DIR"):
        search_dirs = (Path(env["QINGLONG_NOTIFY_DIR"]).expanduser(), *search_dirs)
    child_env = {key: value for key, value in env.items() if key not in {TOKENS_ENV, TOKEN_ENV}}
    options = {
        "input": json.dumps([TASK_NAME, body], ensure_ascii=False).encode("utf-8"),
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "env": child_env,
        "timeout": NOTIFIER_TIMEOUT,
        "check": False,
    }
    try:
        command = [sys.executable, "-c", PYTHON_NOTIFY, str(script_path.parent), *map(str, search_dirs)]
        status = subprocess.run(command, **options).returncode
        if status != 10:
            return "sent" if status == 0 else "failed"
        for directory in search_dirs:
            notifier = directory / "sendNotify.js"
            if notifier.is_file():
                node = shutil.which("node", path=child_env.get("PATH"))
                if node is None:
                    return "unavailable"
                command = [node, "-e", JAVASCRIPT_NOTIFY, str(notifier.resolve())]
                status = subprocess.run(command, **options).returncode
                return "sent" if status == 0 else "failed"
        return "unavailable"
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
        return "failed"


class TaskParser(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigError("命令行参数无效，可用 --status 或 status 查询")


def build_parser() -> argparse.ArgumentParser:
    parser = TaskParser(
        description=(
            "Claim the monthly free Inkstone ink credits. "
            "status mode is read-only."
        )
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="read balance and packages without claiming",
    )
    parser.add_argument(
        "action",
        nargs="?",
        choices=("status",),
        help=argparse.SUPPRESS,
    )
    return parser


def main(
    argv: Optional[Sequence[str]] = None,
    *,
    env: Optional[Mapping[str, str]] = None,
    session_factory: Callable[[], Any] = make_session,
    output: Callable[[Mapping[str, Any]], None] = emit,
) -> int:
    env = os.environ if env is None else env
    started = monotonic()
    start_time = datetime.now().astimezone().isoformat(timespec="seconds")
    raw_dry_run = env.get(DRY_RUN_ENV, "").strip().lower()
    dry_run = raw_dry_run in ENABLED
    mode = "claim"
    accounts = []
    timeline("========== %s ==========" % TASK_NAME)
    timeline("开始时间 %s" % start_time)
    try:
        if raw_dry_run not in ENABLED | DISABLED | {""}:
            raise ConfigError("INKSTONE_DRY_RUN 必须是有效的开关值")
        args = build_parser().parse_args(argv)
        mode = "status" if args.status or args.action == "status" else _normalize_mode(env.get(MODE_ENV, "claim"))
        accounts = load_accounts(env)
        base_url = resolve_base_url(env)
        error = None
    except ConfigError as exc:
        error = str(exc)

    if raw_dry_run not in ENABLED | DISABLED | {""}:
        run_mode = "预演开关无效"
    else:
        run_mode = "离线预演" if dry_run else "正式运行"
    timeline("运行模式 %s / %s｜账号总数 %d" % (
        run_mode, "查询" if mode == "status" else "领取", len(accounts),
    ))
    if error is not None:
        timeline("阶段 1 检查任务配置 ❌ %s（%.2f 秒）" % (error, monotonic() - started))
        config_result = _result(
            {"note": "config", "secrets": []},
            mode,
            "CONFIG_ERROR",
            False,
            error,
            phase="config",
            error_kind="CONFIG",
        )
        results = []
        output(config_result)
        summary = build_summary([config_result], mode)
    else:
        results = run_accounts(
            accounts, mode=mode, base_url=base_url, session_factory=session_factory,
            output=output, dry_run=dry_run,
        )
        summary = build_summary(results, mode)
    output(summary)

    total = len(accounts)
    succeeded = summary["success"]
    failed = total - succeeded
    if error is not None or all(result["result"] == "CONFIG_ERROR" for result in results):
        status, exit_code = "configuration-error", 2
    elif failed:
        status, exit_code = ("partial-failure" if succeeded else "failure"), 1
    else:
        status, exit_code = ("dry-run" if dry_run else "success"), 0
    labels = {
        "configuration-error": "配置错误", "partial-failure": "部分失败", "failure": "失败",
        "dry-run": "离线预演通过", "success": "成功",
    }
    body = "%s。账号总数 %d，成功 %d，失败 %d。" % (labels[status], total, succeeded, failed)
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        notify_state = notify_summary(env, (body + "\n" + _ql_run_footer), dry_run=raw_dry_run not in DISABLED | {""})
    except Exception:
        notify_state = "failed"
    notification_labels = {
        "disabled": "未启用", "dry-run": "已离线预演", "sent": "已交给青龙通知", "failed": "⚠️ 通知调用失败",
        "unavailable": "⚠️ 青龙通知组件不可用",
    }
    steps = {key: sum(result["steps"][key] for result in results) for key in ("total", *OUTCOME_ICONS)}
    finish_time = datetime.now().astimezone().isoformat(timespec="seconds")
    duration = round(monotonic() - started, 3)
    timeline("----------------------------------------")
    timeline(body)
    timeline("子任务总数 %(total)d，成功 %(success)d，已完成 %(already)d，跳过 %(skipped)d，失败 %(failed)d" % steps)
    timeline("完成时间 %s｜总耗时 %.2f 秒｜通知 %s｜最终状态 %s" % (finish_time, duration, notification_labels[notify_state], labels[status]))
    _ql_log_print("TASK_SUMMARY=" + json.dumps({
        "provider": PROVIDER, "status": status, "mode": mode, "dry_run": dry_run,
        "total": total, "success": succeeded, "failed": failed, "notification": notify_state,
        "steps": steps, "started_at": start_time, "finished_at": finish_time,
        "duration_seconds": duration, "exit_code": exit_code,
    }, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


def _configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


if __name__ == "__main__":
    _configure_utf8_stdio()
    sys.exit(main())
