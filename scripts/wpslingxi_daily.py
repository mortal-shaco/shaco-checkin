#!/usr/bin/env python3
# name: WPS 灵犀每日签到
# cron: 19 11 * * *
# SPDX-License-Identifier: MIT
# Upstream: L0NE-6/WPSLingxi-Daily, wpslingxi_daily.py and its offline tests.
# https://github.com/L0NE-6/WPSLingxi-Daily/tree/6696a73859057df504ae5b41d768a3f36087e64a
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
"""WPS 灵犀每日签到与积分核验。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import base64
import binascii
import fnmatch
import hashlib
import http.client
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path


_QL_LOG_TITLE = 'WPS 灵犀每日签到'
_QL_LOG_MODE_VARS = ('WPSLINGXI_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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

def _ql_log_wps_account_run(index, account, dry_run, jsonl_path):
    _ql_human_log.human(f'账号 {index} 开始处理')
    return account_run(index, account, dry_run, jsonl_path)




NAME = "WPS 灵犀每日签到"
VERSION = "1.0.2"
CATALOG_ID = "1b9cd877bdf7b93d"
PRIMARY_BASE = "https://lingxi.wps.cn"
FALLBACK_BASE = "https://lingxi.kdocs.cn"
TASKS_PATH = "/api/public/v1/tasks"
BALANCE_PATH = "/api/public/v1/credits/balance"
CHECKIN_KEY = "daily_check_in"
BEIJING = timezone(timedelta(hours=8))
ON = {"1", "true", "yes", "on"}
OFF = {"0", "false", "no", "off"}
CLOUD_FIELDS = ("WPSLINGXI_COOKIECLOUD_URL", "WPSLINGXI_COOKIECLOUD_UUID",
                "WPSLINGXI_COOKIECLOUD_PASSWORD")
CREDENTIAL_VARS = {"WPSLINGXI_COOKIES", "WPSLINGXI_COOKIE",
                   "WPSLINGXI_COOKIECLOUD_PROFILES", *CLOUD_FIELDS}
FINISHED = {"claimed", "completed", "complete", "done"}
ELIGIBLE = {"claimable", "available"}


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


class TaskError(Exception):
    """A fixed, safe-to-log error produced by this script."""

    def __init__(self, message, *, fallback=False):
        super().__init__(message)
        self.fallback = fallback


@dataclass(frozen=True)
class CloudProfile:
    url: str = field(repr=False)
    uuid: str = field(repr=False)
    password: str = field(repr=False)


@dataclass(frozen=True)
class Account:
    cookie: str = field(default="", repr=False)
    cloud: CloudProfile | None = field(default=None, repr=False)
    error: str = ""


@dataclass
class Result:
    outcome: str
    message: str
    credit: float = 0
    detail: dict = field(default_factory=dict)

    @property
    def ok(self):
        return self.outcome != "failed"


def env(name):
    return os.environ.get(name, "").strip()


def entries(text):
    for line in text.split("\n"):
        line = line.strip(" \t\r")
        if line and not line.startswith("#"):
            yield line


def normalize_cookie(text):
    text = text.strip()
    if text.lower().startswith("cookie:"):
        text = text[7:].strip()
    if not text or len(text) > 8192 or not text.isascii() or not text.isprintable():
        raise TaskError("Cookie 为空、过长或包含无效字符")
    if not re.search(r"(?i)(?:^|;\s*)wps_sid\s*=", text):
        if ";" in text or re.match(r"(?i)^(?:uid|token|session|authorization)\s*=", text):
            raise TaskError("Cookie 缺少 wps_sid")
        text = "wps_sid=" + text
    sid = cookie_sid(text)
    if not sid or sid in ('""', "''"):
        raise TaskError("Cookie 中的 wps_sid 为空或重复")
    return text


def cookie_sid(cookie):
    values = []
    for part in cookie.split(";"):
        name, sep, value = part.partition("=")
        if sep and name.strip().lower() == "wps_sid":
            values.append(value.strip())
    return values[0] if len(values) == 1 else ""


def parse_cookie_entry(line):
    label, sep, tail = line.partition("|")
    if sep and "=" not in label and ";" not in label:
        line = tail.strip()
        # The legacy remark|sid|uid form is recognized only for a numeric UID.
        sid, last_sep, uid = line.rpartition("|")
        if last_sep and uid.isascii() and uid.isdecimal() and ";" not in line:
            if not line.lower().startswith(("wps_sid=", "cookie:")):
                if not sid:
                    raise TaskError("Cookie 中的 wps_sid 为空")
                line = f"wps_sid={sid}; uid={uid}"
    return normalize_cookie(line)


def cloud_profile(url, uuid, password):
    try:
        parsed = urllib.parse.urlsplit(url)
        host, port = parsed.hostname, parsed.port
    except ValueError:
        raise TaskError("CookieCloud URL 无效") from None
    if (not host or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment or port == 0
            or any(not char.isprintable() or char.isspace() for char in url)):
        raise TaskError("CookieCloud URL 必须是无内嵌凭据、查询参数和片段的服务地址")
    if parsed.scheme != "https" and not (
        parsed.scheme == "http" and host in {"localhost", "127.0.0.1", "::1"}
    ):
        raise TaskError("CookieCloud 需要 HTTPS，本机回环地址可使用 HTTP")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", uuid):
        raise TaskError("CookieCloud UUID 格式无效")
    return CloudProfile(url.rstrip("/"), uuid, password)


def configured_accounts():
    accounts = []
    for line in entries(env("WPSLINGXI_COOKIES") or env("WPSLINGXI_COOKIE")):
        try:
            accounts.append(Account(cookie=parse_cookie_entry(line)))
        except TaskError as exc:
            accounts.append(Account(error=str(exc)))

    for line in entries(env("WPSLINGXI_COOKIECLOUD_PROFILES")):
        fields = [part.strip() for part in line.split("|", 3)]
        if len(fields) != 4 or not all(fields):
            accounts.append(Account(error="CookieCloud 每行应为备注|地址|UUID|密码"))
            continue
        try:
            accounts.append(Account(cloud=cloud_profile(*fields[1:])))
        except TaskError as exc:
            accounts.append(Account(error=str(exc)))

    single = tuple(env(name) for name in CLOUD_FIELDS)
    if all(single):
        try:
            accounts.append(Account(cloud=cloud_profile(*single)))
        except TaskError as exc:
            accounts.append(Account(error=str(exc)))
    elif any(single):
        accounts.append(Account(error="CookieCloud 单账号配置须同时提供地址、UUID 和密码"))
    return accounts


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http_json(url, *, method="GET", cookie=None, body=None, timeout=20, cap=2_097_152):
    headers = {"Accept": "application/json"}
    if cookie is not None:
        headers.update({
            "Cookie": cookie,
            "Content-Type": "application/json",
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
        })
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            if not 200 <= response.status < 300:
                raise TaskError(f"请求失败（HTTP {response.status}）")
            raw = response.read(cap + 1)
    except urllib.error.HTTPError as exc:
        exc.close()
        raise TaskError(
            f"请求失败（HTTP {exc.code}）",
            fallback=cookie is not None and exc.code in (401, 403, 404),
        ) from None
    except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException) as exc:
        reason = exc.reason if isinstance(exc, urllib.error.URLError) else exc
        message = "请求超时" if isinstance(reason, TimeoutError) else "网络请求失败"
        raise TaskError(message) from None
    if len(raw) > cap:
        raise TaskError("服务端响应过大")
    try:
        payload = json.loads(raw)
    except (ValueError, RecursionError):
        raise TaskError("服务端未返回有效的 JSON") from None
    if not isinstance(payload, dict):
        raise TaskError("服务端响应不是对象")
    return payload


def decrypt_cloud(encrypted, profile):
    from Crypto.Cipher import AES
    from Crypto.Util.Padding import unpad

    blob = base64.b64decode(encrypted, validate=True)
    if len(blob) < 32 or blob[:8] != b"Salted__":
        raise ValueError("Invalid CryptoJS envelope")
    salt = blob[8:16]
    # CookieCloud uses a CryptoJS passphrase and the OpenSSL salted AES format.
    passphrase = hashlib.md5(f"{profile.uuid}-{profile.password}".encode()).hexdigest()[:16]
    passphrase = passphrase.encode("ascii")
    key_material = b""
    previous = b""
    while len(key_material) < 48:
        previous = hashlib.md5(previous + passphrase + salt).digest()
        key_material += previous
    cipher = AES.new(key_material[:32], AES.MODE_CBC, key_material[32:48])
    return json.loads(unpad(cipher.decrypt(blob[16:]), AES.block_size))


def select_cloud_cookie(cookie_data):
    if not isinstance(cookie_data, dict):
        raise TaskError("CookieCloud 缺少有效 cookie_data")

    def domain_rank(domain):
        try:
            host = (urllib.parse.urlsplit(domain).hostname or "") if "://" in domain else (
                domain.lstrip(".").split("/", 1)[0].split(":", 1)[0]
            )
        except ValueError:
            return 0
        host = host.lower()
        ranks = {"lingxi.wps.cn": 100, "wps.cn": 90, "lingxi.kdocs.cn": 70, "kdocs.cn": 60}
        if host in ranks:
            return ranks[host]
        if host.endswith(".wps.cn"):
            return 80
        return 50 if host.endswith(".kdocs.cn") else 0

    for domain in sorted(cookie_data, key=lambda key: (-domain_rank(key), key.lower())):
        items = cookie_data[domain]
        if not domain_rank(domain) or not isinstance(items, list):
            continue
        groups = {}
        for item in items:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").lower()
            value = item.get("value")
            item_domain = str(item.get("domain") or domain).strip().lower()
            path = str(item.get("path") or "/").strip() or "/"
            if name not in {"wps_sid", "uid"} or not domain_rank(item_domain):
                continue
            if isinstance(value, bool) or not isinstance(value, (str, int)):
                continue
            value = str(value)
            if (value and len(value) <= 4096 and ";" not in value
                    and value.isascii() and value.isprintable()):
                groups.setdefault((item_domain, path), {})[name] = value
        choices = [(key, values) for key, values in groups.items() if "wps_sid" in values]
        choices.sort(key=lambda pair: (
            "uid" not in pair[1], pair[0][1] != "/",
            pair[0][0].lstrip(".") != domain.lstrip(".").lower(),
            len(pair[0][1]), pair[0],
        ))
        if choices:
            values = choices[0][1]
            cookie = f"wps_sid={values['wps_sid']}"
            if "uid" in values:
                cookie += f"; uid={values['uid']}"
            return normalize_cookie(cookie)
    raise TaskError("CookieCloud 中没有可用的 WPS 登录状态")


def fetch_cloud(profile):
    path = "/get/" + urllib.parse.quote(profile.uuid, safe="")
    payload = http_json(profile.url + path, timeout=30, cap=8_388_608)
    try:
        decrypted = decrypt_cloud(payload["encrypted"], profile)
    except ImportError:
        raise TaskError("CookieCloud 模式需要在青龙安装 Python 依赖 pycryptodome") from None
    except (KeyError, TypeError, ValueError, binascii.Error, RecursionError):
        raise TaskError("CookieCloud 密文无效或本地解密失败，请检查同步状态和加密密码") from None
    if not isinstance(decrypted, dict):
        raise TaskError("CookieCloud 解密结果不是对象")
    return select_cloud_cookie(decrypted.get("cookie_data"))


def stamp():
    return datetime.now(BEIJING).strftime("%H:%M:%S")


def log(message):
    _ql_log_print(f"[{stamp()}] {message}", flush=True)


class Timeline:
    def __init__(self, index):
        self.index = index
        self.stage = 0
        self.identity = ""

    def step(self, title, action):
        self.stage += 1
        stage = f"账号 {self.index} · 阶段 {self.stage:02d} · {title}"
        log(f"{stage} · 开始")
        start = time.monotonic()
        try:
            value = action()
        except TaskError as exc:
            log(f"{stage} · {'⚠️' if exc.fallback else '❌'} {exc} · {time.monotonic()-start:.2f} 秒")
            raise
        log(f"{stage} · ✅ 完成 · {time.monotonic()-start:.2f} 秒")
        return value


def public_identity(payload, cookie):
    data = payload.get("data")
    scopes = [payload]
    if isinstance(data, dict):
        scopes.append(data)
    for scope in tuple(scopes):
        scopes.extend(scope[key] for key in ("user", "profile") if isinstance(scope.get(key), dict))
    secrets = {
        part.partition("=")[2].strip().strip('"')
        for part in cookie.split(";") if "=" in part
    }
    fields = ("nickname", "nick_name", "username", "user_name", "display_name", "displayName",
              "nickName", "userName", "public_uid", "publicUid")
    for scope in scopes:
        for key in fields:
            value = scope.get(key)
            if isinstance(value, int) and not isinstance(value, bool) and key in {"public_uid", "publicUid"}:
                value = str(value)
            if (isinstance(value, str) and value.strip() and value.isprintable()
                    and len(value) <= 200
                    and not any(secret == value or (len(secret) >= 8 and secret in value) for secret in secrets)
                    and not re.search(r"(?i)https?://|(?:token|cookie|session|authorization|uid|device[_ -]?id)\s*[:=]", value)
                    and not re.search(r"(?<!\d)(?:\+86[ -]?)?1[3-9]\d{9}(?!\d)", value)):
                return value
    return ""


def wps_request(base, cookie, timeline, path, *, claim=False):
    payload = http_json(
        base + path, method="POST" if claim else "GET",
        cookie=cookie, body={} if claim else None,
    )
    result = payload.get("result")
    if result == "UserUnauthorized":
        raise TaskError("WPS 登录状态已失效", fallback=True)
    if (("result" in payload and result != "ok")
            or ("success" in payload and payload["success"] is not True)
            or ("code" in payload and payload["code"] not in (0, "0", 200, "200"))):
        raise TaskError("WPS 接口返回业务失败")
    if claim and result != "ok":
        raise TaskError("签到接口未明确返回成功")
    if not timeline.identity:
        timeline.identity = public_identity(payload, cookie)
        if timeline.identity:
            log(f"账号 {timeline.index} · 官方身份 {timeline.identity}")
    return payload.get("data", payload)


def read_daily(base, cookie, timeline):
    data = wps_request(base, cookie, timeline, TASKS_PATH)
    tasks = data.get("tasks") if isinstance(data, dict) else None
    if not isinstance(tasks, list):
        raise TaskError("任务中心缺少任务列表")
    matches = [task for task in tasks if isinstance(task, dict) and task.get("task_key") == CHECKIN_KEY]
    if len(matches) != 1:
        raise TaskError("任务中心缺少唯一的每日签到任务")
    return matches[0]


def read_balance(base, cookie, timeline):
    data = wps_request(base, cookie, timeline, BALANCE_PATH)
    if isinstance(data, dict):
        for key in ("total_balance", "balance"):
            raw = data.get(key)
            if isinstance(raw, bool):
                continue
            try:
                value = float(raw)
            except (ValueError, TypeError, OverflowError):
                continue
            if math.isfinite(value) and value >= 0:
                return value
    raise TaskError("余额接口缺少有效的积分余额")


def task_status(task):
    return str(task.get("status") or "").lower()


def task_detail(status):
    return {"task_key": CHECKIN_KEY, "status": status}


def sign_in(account, trace):
    cookie = account.cookie
    for base in (PRIMARY_BASE, FALLBACK_BASE):
        host = urllib.parse.urlsplit(base).hostname
        try:
            daily = trace.step(f"查询每日签到状态（{host}）", lambda: read_daily(base, cookie, trace))
            status = task_status(daily)
            if status in FINISHED:
                return Result("done", "服务端确认今日已签到",
                              detail={"base": base, "task": task_detail(status)})
            if status not in ELIGIBLE:
                raise TaskError("服务端未确认今日任务可领取")
            before = trace.step("查询签到前积分余额", lambda: read_balance(base, cookie, trace))
        except TaskError as exc:
            if base != PRIMARY_BASE or not exc.fallback:
                raise
            log(f"账号 {trace.index} · ⚠️ 主站不可用，改用金山文档域名查询")
            continue
        break

    today = datetime.now(BEIJING).date().isoformat()
    path = f"{TASKS_PATH}/{CHECKIN_KEY}/claim?date={today}"
    # Once submitted, never replay the mutation against the fallback domain.
    trace.step("提交北京时间当日签到", lambda: wps_request(base, cookie, trace, path, claim=True))

    def verify():
        status_after = task_status(read_daily(base, cookie, trace))
        if status_after not in FINISHED:
            raise TaskError("签到提交后，任务回读未确认领取")
        return status_after

    after_status = trace.step("回读签到状态", verify)
    after = trace.step("核验签到后积分余额", lambda: read_balance(base, cookie, trace))
    delta = after - before
    detail = {
        "base": base, "date": today, "task_before": task_detail(status),
        "task_after": task_detail(after_status), "balance_before": before,
        "balance_after": after, "claim_result": "ok",
    }
    if delta > 0:
        return Result("claimed", f"服务端确认签到，积分余额 +{delta:g}", delta, detail)
    message = "服务端确认签到，积分余额未变化" if delta == 0 else "服务端确认签到，积分余额未增加"
    return Result("done", message, detail=detail)


def load_accounts(accounts, dry_run):
    loaded = []
    seen = set()
    for number, account in enumerate(accounts, 1):
        if account.cloud and not dry_run:
            start = time.monotonic()
            log(f"配置记录 {number} · 开始读取 CookieCloud")
            try:
                account = Account(cookie=fetch_cloud(account.cloud))
            except TaskError as exc:
                account = Account(error=str(exc))
            except Exception:
                account = Account(error="CookieCloud 读取异常")
            status = f"❌ {account.error}" if account.error else "✅ 已读取并校验 WPS 登录状态"
            log(f"配置记录 {number} · {status} · {time.monotonic()-start:.2f} 秒")
        if account.cookie:
            sid = cookie_sid(account.cookie)
            if sid in seen:
                log(f"配置记录 {number} · ⏭️ 跳过重复登录状态")
                continue
            seen.add(sid)
        loaded.append(account)
    return loaded


def append_jsonl(path, index, result):
    record = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "provider": "wps-lingxi",
        "label": f"账号 {index}",
        "outcome": result.outcome,
        "ok": result.ok,
        "credit": result.credit,
        "message": result.message,
        "detail": result.detail,
    }
    target = Path(path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NONBLOCK | os.O_NOFOLLOW
    fd = os.open(target, flags, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise OSError("Result target must be a regular file")
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n")


def notification_selected(args, exit_code):
    mode = env("QINGLONG_NOTIFY").lower()
    legacy = env("WPSLINGXI_NOTIFY").lower()
    if args.no_notify or mode in OFF or legacy in OFF | {"none"}:
        return False
    failures_only = {"fail", "failure", "failed"}
    if legacy in failures_only and exit_code == 0:
        return False
    selected = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selected is None:
        return mode in ON or legacy in ON | failures_only

    script = Path(__file__).absolute()
    names = {CATALOG_ID, script.name, "wpslingxi_daily.py"}
    for index, component in enumerate(script.parts[:-1]):
        if component == "scripts":
            names.add("/".join(script.parts[index + 1:]))
    return any(
        fnmatch.fnmatchcase(name, selector)
        for selector in re.split(r"[,;\s]+", selected.strip()) if selector
        for name in names
    )


PY_NOTIFIER = """
import importlib
import importlib.util
import json
import sys

script_dir, path = sys.argv[1:]
sys.path.insert(0, script_dir)
if path:
    sys.path.insert(0, str(__import__("pathlib").Path(path).parent))
    spec = importlib.util.spec_from_file_location("notify", path)
else:
    spec = importlib.util.find_spec("notify")
if not spec or not spec.loader:
    raise SystemExit(3)
module = importlib.util.module_from_spec(spec)
sys.modules["notify"] = module
spec.loader.exec_module(module)
send = getattr(module, "send", None)
if not callable(send):
    raise SystemExit(3)
title, body = json.load(sys.stdin)
if send(title, body) is False:
    raise SystemExit(1)
"""

JS_NOTIFIER = """
const [title, body] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const adapter = require(process.argv[1]);
if (typeof adapter.sendNotify !== 'function') process.exit(3);
Promise.resolve().then(() => adapter.sendNotify(title, body))
    .then(result => { if (result === false) process.exitCode = 1; })
    .catch(() => { process.exitCode = 1; });
"""


def notify(args, dry_run, exit_code, body):
    if not notification_selected(args, exit_code):
        return "skipped"
    if dry_run:
        log("⏭️ 离线预演已生成脱敏通知摘要，跳过外部发送")
        return "dry-run"
    roots = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if env("QINGLONG_NOTIFY_DIR"):
        roots.insert(0, Path(env("QINGLONG_NOTIFY_DIR")).expanduser())
    python = [sys.executable, "-B", "-c", PY_NOTIFIER, str(Path(__file__).resolve().parent)]
    commands = [python + [""]]
    for root in roots:
        path = root / "notify.py"
        if path.is_file():
            commands.append(python + [str(path.resolve())])
    node = shutil.which("node")
    if node:
        for root in roots:
            path = root / "sendNotify.js"
            if path.is_file():
                commands.append([node, "-e", JS_NOTIFIER, str(path.resolve())])

    safe_env = {key: value for key, value in os.environ.items() if key not in CREDENTIAL_VARS}
    for command in commands:
        try:
            sent = subprocess.run(
                command, input=json.dumps([NAME, body], ensure_ascii=True).encode("ascii"),
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=safe_env,
                timeout=20, check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return "failed"
        if sent.returncode == 0:
            return "sent"
        if sent.returncode != 3:
            return "failed"  # Delivery can already have happened. Avoid duplicate notifications.
    return "unavailable"


def account_run(index, account, dry_run, jsonl_path):
    start = time.monotonic()
    trace = Timeline(index)
    log(f"──────── 账号 {index} ────────")

    def check_config():
        if account.error:
            raise TaskError(account.error)

    try:
        trace.step("检查账号配置", check_config)
        if dry_run:
            description = "CookieCloud 配置" if account.cloud else "静态 Cookie 配置"
            log(f"账号 {index} · 阶段 02 · ⏭️ {description}校验通过，跳过联网和签到 · 0.00 秒")
            result = Result("dry-run", "离线配置校验通过")
        else:
            result = sign_in(account, trace)
    except TaskError as exc:
        result = Result("failed", str(exc))
    except Exception:
        result = Result("failed", "账号执行异常")

    if jsonl_path and not dry_run:
        try:
            append_jsonl(jsonl_path, index, result)
        except (OSError, RuntimeError, ValueError):
            log(f"账号 {index} · ⚠️ 无法写入配置的 JSONL 结果文件")

    icon = {"claimed": "✅", "done": "☑️", "dry-run": "⏭️", "failed": "❌"}[result.outcome]
    log(f"{icon} 账号 {index} · {result.message}")
    log(f"账号 {index} 统计 · 总任务 1 · 成功 {int(result.outcome == 'claimed')} · "
        f"已完成 {int(result.outcome == 'done')} · 跳过 {int(result.outcome == 'dry-run')} · "
        f"失败 {int(not result.ok)} · 耗时 {time.monotonic()-start:.2f} 秒")
    return result


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        raise TaskError("命令行参数无效，请使用 --help 查看用法")


def build_parser():
    parser = SafeParser(description=NAME, allow_abbrev=False)
    parser.add_argument("--only", type=int, default=0, help="只运行去重后的指定账号序号，从 1 开始")
    parser.add_argument("--no-notify", action="store_true", help="关闭本轮通知")
    parser.add_argument("--jsonl", default=env("WPSLINGXI_JSONL"), help="追加脱敏 JSONL 结果到指定路径")
    parser.add_argument("--version", action="version", version=VERSION)
    return parser


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    started = datetime.now(BEIJING)
    start = time.monotonic()
    dry_mode = env("WPSLINGXI_DRY_RUN").lower()
    dry_run = bool(dry_mode) and dry_mode not in OFF
    args = argparse.Namespace(no_notify=False, only=0, jsonl="")
    configuration_error = ""
    selected = []
    configured = 0
    invalid_accounts = False
    _ql_log_print(f"========== {NAME} v{VERSION} ==========")
    log(f"开始时间 {started.isoformat(timespec='seconds')} · 模式 {'离线预演' if dry_run else '正式执行'}")
    log("阶段 01 · 读取账号配置 · 开始")
    try:
        args = build_parser().parse_args(argv)
        if dry_mode and dry_mode not in ON | OFF:
            raise TaskError("WPSLINGXI_DRY_RUN 的开关值无效")
        accounts = configured_accounts()
        configured = len(accounts)
        if not accounts:
            raise TaskError("未配置 WPS 登录凭据或 CookieCloud")
        if args.only and not 1 <= args.only <= configured:
            raise TaskError("--only 指定的账号序号超出范围")
        invalid_accounts = all(account.error for account in accounts)
        loaded = load_accounts(accounts, dry_run)
        if args.only and not 1 <= args.only <= len(loaded):
            raise TaskError("--only 指定的账号序号超出范围")
        selected = [(args.only, loaded[args.only - 1])] if args.only else list(enumerate(loaded, 1))
    except TaskError as exc:
        configuration_error = str(exc)
    except Exception:
        configuration_error = "读取账号配置时发生异常"

    prep_status = f"❌ {configuration_error}" if configuration_error else "✅ 配置读取完成"
    log(f"阶段 01 · {prep_status} · {time.monotonic()-start:.2f} 秒")
    log(f"账号数 · 配置 {configured} · 本轮执行 {len(selected)}")
    _ql_human_log.account_plan(selected)
    results = [_ql_log_wps_account_run(index, account, dry_run, args.jsonl) for index, account in selected]
    succeeded = sum(result.ok for result in results)
    failed = len(results) - succeeded
    exit_code = 2 if configuration_error or invalid_accounts else int(bool(failed))
    if exit_code == 2:
        status = "configuration-error"
    elif failed:
        status = "partial-failure" if succeeded else "failure"
    else:
        status = "dry-run" if dry_run else "success"
    names = {
        "success": "✅ 成功",
        "partial-failure": "⚠️ 部分账号失败",
        "failure": "❌ 失败",
        "configuration-error": "❌ 配置错误",
        "dry-run": "⏭️ 离线预演通过",
    }
    counts = {
        "total": len(results),
        "success": sum(result.outcome == "claimed" for result in results),
        "alreadyComplete": sum(result.outcome == "done" for result in results),
        "skipped": sum(result.outcome == "dry-run" for result in results),
        "failed": failed,
    }
    body = (f"{names[status]}\n账号总数 {len(results)} · 成功 {succeeded} · 失败 {failed}\n"
            f"子任务成功 {counts['success']} · 已完成 {counts['alreadyComplete']} · 跳过 {counts['skipped']}")
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        delivery = notify(args, dry_run, exit_code, (body + "\n" + _ql_run_footer))
    except Exception:
        delivery = "failed"
    delivery_text = {
        "sent": "已交给青龙通知",
        "failed": "⚠️ 青龙通知发送失败",
        "unavailable": "⚠️ 未找到可用的青龙通知模块",
        "dry-run": "离线预演，未发送",
        "skipped": "按通知配置跳过",
    }
    finished = datetime.now(BEIJING)
    elapsed = round(time.monotonic() - start, 2)
    _ql_log_print("----------------------------------------")
    log(f"任务统计 · 账号总数 {len(results)} · 成功 {succeeded} · 失败 {failed}")
    log(f"子任务统计 · 总数 {counts['total']} · 成功 {counts['success']} · "
        f"已完成 {counts['alreadyComplete']} · 跳过 {counts['skipped']} · 失败 {failed}")
    log(f"通知状态 · {delivery_text[delivery]}")
    log(f"完成时间 {finished.isoformat(timespec='seconds')} · 总耗时 {elapsed:.2f} 秒 · 最终状态 {names[status]}")
    summary = {
        "status": status, "mode": "dry-run" if dry_run else "live", "accounts": len(results),
        "configuredAccounts": configured, "success": succeeded, "failed": failed, "tasks": counts,
        "startedAt": started.isoformat(timespec="seconds"), "finishedAt": finished.isoformat(timespec="seconds"),
        "elapsedSeconds": elapsed, "notification": delivery, "exitCode": exit_code,
    }
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
