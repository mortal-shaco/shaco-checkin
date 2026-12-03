#!/usr/bin/env python3
# name: 百度 DuMate 每日奖励
# cron: 6 11 * * *
# SPDX-License-Identifier: MIT
# 上游来源: L0NE-6/DuMate-Daily, 7ab85522abd223e465265c404af373a8773a69d9
# 合入来源: wang448721577/agent-auto-signin, 99c5ad9a3e6a8e20659892ca8c4c6d645fe8a18c
# 合入来源: Minatoxiaohu/agent-auto-signin, 38bc8a2ece49585340b462629a76d54e87ac4152
# Copyright (c) 2026 L0NE-6
# Copyright (c) 2026 agent-auto-signin contributors
# Copyright (c) wang448721577 / agent-auto-signin contributors
# Copyright (c) 2026 Minatoxiaohu
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""从登录后的百度 DuMate 控制台获取 Cookie，每个账号写一行。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = '百度 DuMate 每日奖励'
_QL_LOG_MODE_VARS = ('DUMATE_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('',), ('accounts',))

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
from contextlib import contextmanager
from datetime import datetime
from fnmatch import fnmatchcase
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time
from typing import NamedTuple
from urllib import error, request
import uuid


NAME = "百度 DuMate 每日奖励"
PROVIDER = "dumate"
CATALOG_ID = "3fee9b684944d22e"
LEGACY_CATALOG_ID = "6a8f3b3e39d831f5"
WRAPPER_CATALOG_ID = "6668281a78cdb694"
ORIGIN = "https://console.bce.baidu.com"
API = "/api/dumate"
BONUS_INFO = API + "/points/loginBonusInfo"
BONUS_CLAIM = API + "/points/loginBonus"
QUOTA = API + "/points/quota_overview?timezone=Asia%2FShanghai&clientType=desktop&ignoreLoginBonus=true"
PROFILE = API + "/user/info"
ACTIVITY = API + "/activity/growth-plan"
VERSION = "1.0.82"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) DuMate/1.0.82 Chrome/130.0.0.0 Electron/33.0.0 Safari/537.36"
)
LEGACY_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
ON = {"1", "true", "yes", "on"}
OFF = {"0", "false", "no", "off"}
REQUEST_TIMEOUT = 20
MAX_RESPONSE_BYTES = 1024 * 1024
EVIDENCE_TYPES = {
    "CODE_MODE", "QUERY_INPUT", "USE_SKILL", "CREATE_SCHEDULED_TASK",
    "FIRST_CREATE_SCHEDULED_TASK", "SUITE", "MEDIA_SUITE_CREATION",
    "INVITATION", "INVITED", "FIRST_PRO_AUTO_RENEW", "PRO_AUTO_RENEW",
}
STOP_MUTATIONS = {
    "AUTH_EXPIRED", "RISK_BLOCKED", "RATE_LIMITED", "NETWORK_ERROR",
    "HTTP_ERROR", "REDIRECT", "INVALID_JSON", "INVALID_RESPONSE",
    "ACTIVITY_UNCONFIRMED", "TASKS_UNCONFIRMED", "DRAW_STATUS_UNCONFIRMED",
    "TASK_UNCONFIRMED", "DRAW_UNCONFIRMED", "CLAIM_UNCONFIRMED",
}
ACCOUNT_RESTRICTIONS = {"AUTH_EXPIRED", "RISK_BLOCKED", "RATE_LIMITED", "REDIRECT"}
ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌"}


class ConfigError(ValueError):
    pass


class AccountLine(NamedTuple):
    value: str
    canonical: bool
    use_legacy_timeout: bool
    from_wrapper: bool = False


class APIError(RuntimeError):
    def __init__(self, code, message, http_status=None):
        super().__init__(message)
        self.code = code
        self.http_status = http_status


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def emit(value):
    print(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
          flush=True)


def timeline(message):
    _ql_log_print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


class AccountLog:
    def __init__(self, index):
        self.index = index
        self.started = time.monotonic()
        self.stats = dict.fromkeys(ICONS, 0)

    def line(self, message):
        timeline(f"账号 {self.index} | {message}")

    @contextmanager
    def stage(self, number, name):
        started = time.monotonic()
        before = self.stats.copy()
        prefix = f"阶段 {number:02d} {name}"
        self.line(f"{prefix} | 开始")
        outcome = "❌ 未完成"
        try:
            yield
            counts = {key: self.stats[key] - before[key] for key in ICONS}
            outcome = stats_text(counts) if any(counts.values()) else "✅ 完成"
        finally:
            self.line(f"{prefix} | {outcome} | 用时 {time.monotonic() - started:.2f} 秒")

    def record(self, status, message):
        self.stats[status] += 1
        self.line(f"{ICONS[status]} {message}")

    def finish(self):
        self.line(f"统计 {stats_text(self.stats)}，用时 {time.monotonic() - self.started:.2f} 秒")


def stats_text(stats):
    return (f"子任务 {sum(stats.values())}，成功 {stats['success']}，已完成 {stats['already']}，"
            f"跳过 {stats['skipped']}，失败 {stats['failed']}")


def safe_text(value, secrets):
    if not isinstance(value, str) or not value.strip() or len(value) > 160:
        return None
    if re.search(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]|(?<!\d)(?:\+?86[ -]?)?1[3-9]\d{9}(?!\d)", value):
        return None
    if re.search(r"(?i)\b(?:cookie|token|csrf|session|password|device[_-]?id|sign(?:ature)?)\s*[:=]", value):
        return None
    if any(secret and secret in value for secret in secrets):
        return None
    return value


def parse_account(line, *, preserve_header=False, require_session=True):
    label = ""
    head, delimiter, rest = line.partition("|")
    if delimiter and "=" not in head and not head.strip().lower().startswith("cookie:"):
        label, line = head.strip(), rest.strip()
    if line.lower().startswith("cookie:"):
        line = line.split(":", 1)[1].strip()
    controls = r"[\x00-\x1f\x7f-\x9f]" if preserve_header else r"[\x00-\x1f\x7f]"
    if re.search(controls, line):
        raise ConfigError("Cookie 含有非法控制字符")
    try:
        line.encode("latin-1")
    except UnicodeEncodeError:
        raise ConfigError("Cookie 包含无法放入请求头的字符") from None

    # 只在引号外拆分 Cookie；保留值中的竖线、等号、分号和转义。
    cookies = {}
    part_start = 0
    quoted = escaped = False
    for index, char in enumerate(line + ";"):
        if escaped:
            escaped = False
        elif quoted and char == "\\":
            escaped = True
        elif char == '"':
            quoted = not quoted
        elif char == ";" and not quoted:
            part = line[part_start:index].strip()
            part_start = index + 1
            if not part:
                continue
            name, separator, value = part.partition("=")
            name, value = name.strip(), value.strip()
            if not separator or not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name):
                raise ConfigError("Cookie 字段格式无效")
            if name in cookies and name in {"bce-sessionid", "bce-user-info"}:
                raise ConfigError("同一行含重复会话字段，请每行仅填写一个账号")
            if value.startswith('"') and value.endswith('"'):
                value = re.sub(r'\\(["\\])', r'\1', value[1:-1])
            cookies[name] = value
    if quoted:
        raise ConfigError("Cookie 含有未闭合引号")
    if require_session and not cookies.get("bce-sessionid"):
        raise ConfigError("Cookie 缺少有效的 bce-sessionid")
    if preserve_header:
        return label, line, cookies

    rendered = []
    for name, value in cookies.items():
        if re.search(r'[:|;=\s"\\]', value):
            escaped_value = value.replace("\\", "\\\\").replace('"', '\\"')
            value = f'"{escaped_value}"'
        rendered.append(f"{name}={value}")
    return label, "; ".join(rendered), cookies


def account_lines(env, *, include_wrapper=False):
    canonical = str(env.get("DUMATE_COOKIES") or "").strip()
    shared = str(env.get("DUMATE_COOKIE") or "").strip()
    shared_is_canonical = bool(shared and not canonical)
    raw = canonical or shared
    if not raw and env.get("DUMATE_COOKIE_FILE"):
        try:
            with open(env["DUMATE_COOKIE_FILE"], encoding="utf-8") as handle:
                raw = handle.read(1024 * 1024 + 1).strip()
        except (OSError, ValueError):
            raise ConfigError("无法读取 DUMATE_COOKIE_FILE") from None
        if len(raw) > 1024 * 1024:
            raise ConfigError("DUMATE_COOKIE_FILE 超过大小限制")
    if raw.upper().startswith("DUMATE_COOKIES="):
        raw = raw.split("=", 1)[1]
    legacy = (shared or str(env.get("COOKIE_DUMATE") or "").strip()
              or str(env.get("BAIDU_DUMATE_COOKIE") or "").strip())
    if shared_is_canonical:
        # DUMATE_COOKIE 本身是原活动脚本的备用账号列表。
        legacy = ""
    lines = [AccountLine(line, True, shared_is_canonical) for line in split_accounts(raw)]
    lines.extend(AccountLine(line, False, True) for line in split_accounts(legacy))
    wrapper_rows = [row.partition("|") for row in str(env.get("DAILY_CHECKIN_ACCOUNTS") or "").splitlines()]
    wrapper_products = {product.strip().lower() for product, separator, _ in wrapper_rows if separator}
    selection = str(env.get("DAILY_CHECKIN_PRODUCT") or "").strip().lower()
    if include_wrapper or selection == PROVIDER or not selection and wrapper_products == {PROVIDER}:
        for product, _, payload in wrapper_rows:
            if product.strip().lower() == PROVIDER:
                lines.append(AccountLine(payload, False, False, True))
    if not lines:
        raise ConfigError("请设置 DUMATE_COOKIES 或旧版 Cookie 变量，每个非空行填写一个账号")
    return lines


def parse_wrapper_account(payload):
    try:
        fields = json.loads(payload)
    except (ValueError, RecursionError):
        raise ConfigError("DuMate 旧账号的竖线后应填写 JSON 对象") from None
    if not isinstance(fields, dict):
        raise ConfigError("DuMate 旧账号的竖线后应填写 JSON 对象")
    cookie = fields.get("cookie")
    if not isinstance(cookie, str) or not cookie or cookie != cookie.strip():
        raise ConfigError("DuMate 旧账号缺少有效的 Cookie")
    if not re.match(r"^[^\s;=]+\s*=", cookie):
        raise ConfigError("DuMate 旧账号应填写原始 Cookie 字段值")
    _, cookie, cookies = parse_account(cookie, preserve_header=True, require_session=False)
    csrf = fields.get("csrftoken")
    if csrf is None:
        csrf = cookies.get("bce-user-info")
    if csrf is not None:
        if not isinstance(csrf, str) or not csrf or csrf != csrf.strip() or re.search(r"[\x00-\x1f\x7f-\x9f]", csrf):
            raise ConfigError("DuMate 旧账号的 csrftoken 格式错误")
        try:
            csrf.encode("latin-1")
        except UnicodeEncodeError:
            raise ConfigError("DuMate 旧账号的 csrftoken 格式错误") from None
    return "", cookie, cookies, csrf


@contextmanager
def claim_lock():
    owner = os.getuid() if hasattr(os, "getuid") else "local"
    lock = Path(tempfile.gettempdir()) / f"qinglong-{WRAPPER_CATALOG_ID}-{owner}-dumate.lock"
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError:
        raise APIError("CLAIM_BUSY", "已有 DuMate 签到进程，本轮跳过领取") from None
    except OSError:
        raise APIError("CLAIM_LOCK_ERROR", "无法建立 DuMate 签到互斥锁") from None
    try:
        yield
    finally:
        try:
            lock.rmdir()
        except OSError:
            timeline("⚠️ 无法清理 DuMate 签到互斥锁")


def split_accounts(raw):
    return [line for part in re.split(r"[\r\n]+", raw)
            if (line := part.strip()) and not line.startswith("#")]


def legacy_timeout(setting):
    try:
        timeout = int(str(setting or "").strip() or REQUEST_TIMEOUT)
    except ValueError:
        raise ConfigError("DUMATE_TIMEOUT 须为整数秒") from None
    if not 5 <= timeout <= 90:
        raise ConfigError("DUMATE_TIMEOUT 须在 5 到 90 秒之间")
    return timeout


def pick(body, *keys):
    for key in keys:
        if body.get(key) is not None:
            return body[key]
    return None


def number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(str(value).replace(",", ""))
    except (ValueError, OverflowError):
        return None
    if not math.isfinite(parsed):
        return None
    return int(parsed) if parsed.is_integer() else parsed


def flag(value):
    if isinstance(value, bool):
        return value
    normalized = str(value).strip().lower()
    if normalized in ON | {"y"}:
        return True
    if normalized in OFF | {"n"}:
        return False
    return None


def business_error(body, status, accepted_codes):
    code = body.get("code")
    if code in ("Unauthorized", "AUTH_EXPIRED", 401, "401"):
        raise APIError("AUTH_EXPIRED", "会话失效，请更新 Cookie", status)
    if code in ("RISK_BLOCKED", "Forbidden", 403, "403"):
        raise APIError("RISK_BLOCKED", "服务端触发限制，停止本账号后续写操作", status)
    if code in ("RATE_LIMITED", 429, "429"):
        raise APIError("RATE_LIMITED", "请求触发限流", status)
    if (code is None or type(code) in (int, str) and code in accepted_codes) and (
        "success" not in body or flag(body["success"]) is True
    ):
        return
    message = str(pick(body, "message", "msg", "detail") or "")
    if re.search(r"登录|login|expired", message, re.I):
        raise APIError("AUTH_EXPIRED", "会话失效，请更新 Cookie", status)
    if re.search(r"风控|风险|频繁|验证|risk|captcha|forbidden", message, re.I):
        raise APIError("RISK_BLOCKED", "服务端触发限制，停止本账号后续写操作", status)
    raise APIError("BUSINESS_ERROR", "服务端拒绝请求", status)


class DuMate:
    def __init__(self, cookie, csrf, log, opener_factory=None, *, legacy=False, wrapper=False,
                 timeout=REQUEST_TIMEOUT):
        self.cookie = cookie
        self.csrf = csrf
        self.log = log
        self.legacy = legacy
        self.wrapper = wrapper
        self.timeout = timeout
        self.opener = (opener_factory() if opener_factory else
                       request.build_opener(request.ProxyHandler({}), NoRedirect()))

    def call(self, name, path, body=None):
        started = time.monotonic()
        try:
            result, status = self._call(path, body)
        except APIError as exc:
            http = f"，HTTP {exc.http_status}" if exc.http_status else ""
            self.log.line(f"⚠️ {name}：{exc}（{exc.code}{http}，{time.monotonic() - started:.2f} 秒）")
            raise
        self.log.line(f"✅ {name}：接口已确认（HTTP {status}，{time.monotonic() - started:.2f} 秒）")
        return result, status

    def _call(self, path, body):
        headers = {
            "Accept": "application/json", "User-Agent": LEGACY_USER_AGENT if self.legacy else USER_AGENT,
            "Cookie": self.cookie, "Referer": ORIGIN + "/",
        }
        if self.legacy and self.csrf:
            headers["csrftoken"] = self.csrf
        if self.legacy:
            headers.update({"X-Requested-With": "XMLHttpRequest", "Origin": ORIGIN, "Connection": "close"})
        if self.wrapper:
            headers["Content-Type"] = "application/json"
        data = None
        if body is not None:
            if not self.csrf and not self.legacy:
                raise APIError("CREDENTIAL_INCOMPLETE", "Cookie 缺少 bce-user-info")
            headers.update({
                "Content-Type": "application/json", "X-Requested-With": "XMLHttpRequest",
                "Origin": ORIGIN,
            })
            if self.csrf:
                headers["csrftoken"] = self.csrf
            if path == ACTIVITY + "/draw":
                headers["X-Bce-Request-Id"] = str(uuid.uuid4())
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = request.Request(ORIGIN + path, headers=headers, data=data)
        limit = 256 * 1024 if self.legacy else MAX_RESPONSE_BYTES
        try:
            with self.opener.open(req, timeout=self.timeout) as response:
                status = response.status
                content_type = response.headers.get("Content-Type", "").lower()
                raw = response.read(limit + 1)
        except error.HTTPError as exc:
            try:
                status = exc.code
                location = exc.headers.get("Location", "") if exc.headers else ""
            finally:
                exc.close()
            if status in (401, 403) or 300 <= status < 400 and "login" in location.lower():
                raise APIError("AUTH_EXPIRED", "会话失效，请更新 Cookie", status) from None
            if status == 429:
                raise APIError("RATE_LIMITED", "请求触发限流", status) from None
            if 300 <= status < 400:
                raise APIError("REDIRECT", "已阻止接口重定向", status) from None
            raise APIError("HTTP_ERROR", "接口返回 HTTP 错误", status) from None
        except (OSError, ValueError):
            raise APIError("NETWORK_ERROR", "请求失败或超时") from None

        if not 200 <= status < 300 or len(raw) > limit:
            raise APIError("INVALID_RESPONSE", "响应状态或大小超出预期", status)
        if "text/html" in content_type or raw.lstrip().startswith(b"<"):
            raise APIError("AUTH_EXPIRED", "接口返回网页，会话可能失效", status)
        try:
            payload = json.loads(raw)
        except (ValueError, RecursionError):
            raise APIError("INVALID_JSON", "接口未返回有效 JSON", status) from None
        if not isinstance(payload, dict):
            raise APIError("INVALID_RESPONSE", "响应缺少业务对象", status)
        business_error(payload, status, (0, "0"))
        success = payload.get("success")
        code = payload.get("code")
        if self.wrapper:
            verified = status == 200 and type(code) is int and code == 0
            if path == BONUS_CLAIM:
                inner = payload.get("result")
                fields = [payload, inner] if isinstance(inner, dict) else [payload]
                if any(field.get("error") or flag(field.get("hasIssued")) is False for field in fields):
                    raise APIError("CLAIM_REJECTED", "签到回执拒绝本次领取", status)
                if any(type(field["errno"]) is not int or field["errno"] != 0
                       for field in fields if "errno" in field):
                    raise APIError("CLAIM_REJECTED", "签到回执拒绝本次领取", status)
                verified = verified or status == 200 and code is None
        elif self.legacy:
            verified = status == 200 and (success is True or type(success) is int and success == 1)
        else:
            verified = type(code) in (int, str) and code in (0, "0") or flag(success) is True
        if not verified:
            raise APIError("INVALID_RESPONSE", "响应缺少明确的业务成功标记", status)
        result = payload.get("result")
        if isinstance(result, dict):
            business_error(result, status, (0, "0", 200, "200"))
        if result is False:
            raise APIError("BUSINESS_ERROR", "服务端返回操作失败", status)
        if self.wrapper and path == BONUS_CLAIM:
            return payload.get("points", result), status
        return result, status


def identity(client, secrets, *, mutating=False):
    try:
        body, _ = client.call("读取账号身份", PROFILE)
    except APIError as exc:
        if mutating and exc.code in ACCOUNT_RESTRICTIONS:
            raise
        return None
    return public_identity(body, secrets)


def public_identity(body, secrets, *, legacy=False):
    if not isinstance(body, dict):
        return None
    for fields in (body, body.get("userInfo"), body.get("user"), body.get("profile")):
        if isinstance(fields, dict):
            keys = ("nickname", "nickName", "username", "userName", "displayName",
                    "display_name", "publicUid", "public_uid")
            if legacy:
                keys += ("nick_name", "user_name", "publicUID", "uid", "UID")
            for key in keys:
                value = fields.get(key)
                if key in {"publicUid", "public_uid", "publicUID", "uid", "UID"} and type(value) is int:
                    value = str(value)
                if safe_text(value, secrets):
                    return value
    return None


def bonus_state(client, name, *, secrets=()):
    body, status = client.call(name, BONUS_INFO)
    if isinstance(body, dict):
        issued = body.get("hasIssued")
        if client.legacy:
            issued = bool(issued) if type(issued) in (bool, int) and issued in (0, 1) else None
        else:
            issued = flag(issued)
        points = number(body.get("totalPoints"))
        times = number(body.get("totalTimes"))
        if issued is not None and (client.legacy or points is not None and points >= 0):
            return {"has_issued": issued, "bonus_points": points, "total_times": times,
                    "identity": public_identity(body, secrets, legacy=True) if client.legacy else None}, status
    raise APIError("STATUS_UNRECOGNIZED", "奖励状态缺少有效的领取标记或积分", status)


def read_quota(client, result, *, mutating=False):
    try:
        body, status = client.call("读取积分额度", QUOTA)
        total = number(body.get("totalPoints")) if isinstance(body, dict) else None
        used = number(body.get("usedPoints")) if isinstance(body, dict) else None
        if total is None or used is None or not math.isfinite(total - used):
            raise APIError("QUOTA_UNCONFIRMED", "额度响应缺少有效积分", status)
        result.pop("quota_error", None)
        result.update(quota_total=total, quota_used=used, quota_remaining=total - used)
        client.log.line(f"积分额度总计 {total}，已用 {used}，剩余 {total - used}")
    except APIError as exc:
        if mutating and exc.code in ACCOUNT_RESTRICTIONS:
            raise
        # 额度属于附加信息；已确认的领取结果仍以奖励接口回读为准。
        result["quota_error"] = str(exc)
        client.log.line(f"⚠️ 积分额度未确认（{exc.code}）")
        return exc
    return None


def result_record(index, code="CONFIG_ERROR", ok=False, message="配置无效"):
    return {
        "provider": PROVIDER, "account": f"account_{index}", "result": code, "ok": ok,
        "message": message, "http_status": None, "claimed": False, "before_has_issued": None,
        "after_has_issued": None, "bonus_points_before": None, "bonus_points_after": None,
        "credit": None, "total_times": None,
    }


def sign_in(client, result, claim, *, secrets=(), mutating=False):
    before, status = bonus_state(client, "读取每日奖励", secrets=secrets)
    result.update(http_status=status, before_has_issued=before["has_issued"],
                  bonus_points_before=before["bonus_points"], total_times=before["total_times"])
    if before["identity"]:
        result["identity"] = before["identity"]
        client.log.line(f"官方账号身份 {before['identity']}")
    if not client.legacy:
        read_quota(client, result, mutating=mutating)
    after = before
    if before["has_issued"]:
        code, state, message = "ALREADY_CLAIMED", "already", "今日奖励已领取"
    elif not claim:
        code, state, message = "AVAILABLE", "success", "今日奖励可领取，已完成状态查询"
    else:
        try:
            receipt, _ = client.call("提交每日奖励领取", BONUS_CLAIM, {})
        except APIError as exc:
            if not client.wrapper or exc.code not in {"NETWORK_ERROR", "INVALID_JSON", "INVALID_RESPONSE"}:
                raise
            receipt = None
        after, status = bonus_state(client, "回读每日奖励", secrets=secrets)
        result.update(http_status=status, after_has_issued=after["has_issued"],
                      bonus_points_after=after["bonus_points"], total_times=after["total_times"])
        if not after["has_issued"]:
            raise APIError("CLAIM_NOT_APPLIED", "回读显示奖励仍未发放", status)
        if client.wrapper:
            credit = number(receipt)
            if before["bonus_points"] is not None and after["bonus_points"] is not None:
                credit = after["bonus_points"] - before["bonus_points"]
            credit = credit if credit is not None and math.isfinite(credit) and credit > 0 else None
        elif client.legacy and (before["bonus_points"] is None or after["bonus_points"] is None):
            credit = number(receipt)
            if credit is None or credit <= 0:
                raise APIError("CREDIT_UNCONFIRMED", "回读未确认积分增加且领取回执缺少有效积分", status)
        else:
            credit = after["bonus_points"] - before["bonus_points"]
            if not math.isfinite(credit) or credit <= 0:
                raise APIError("CREDIT_UNCONFIRMED", "回读未确认积分增加", status)
        result["credit"] = credit
        message = "已确认领取" if credit is None else f"已确认领取，积分增加 {credit}"
        code, state = "CLAIMED", "success"
    result.update(result=code, ok=True, message=message, after_has_issued=after["has_issued"],
                  bonus_points_after=after["bonus_points"], claimed=after["has_issued"])
    client.log.record(state, message)
    if code == "CLAIMED" and not client.legacy:
        quota_error = read_quota(client, result)
        if quota_error and quota_error.code in ACCOUNT_RESTRICTIONS:
            result["optional_restriction"] = {
                "code": quota_error.code, "http_status": quota_error.http_status,
                "message": str(quota_error),
            }


def activity_body(value):
    if not isinstance(value, dict):
        raise APIError("INVALID_RESPONSE", "活动接口缺少结果对象")
    for key in ("result", "data"):
        inner = value.get(key)
        if isinstance(inner, dict) and len(value) <= 3:
            business_error(inner, None, (0, "0", 200, "200"))
            return inner
    return value


def activity_status(client):
    raw, _ = client.call("读取活动开关", ACTIVITY + "/page/status")
    body = activity_body(raw)
    config = body.get("config") if isinstance(body.get("config"), dict) else {}
    enabled = flag(body.get("enabled"))
    growth = flag(pick(body, "growth_plan_enable", "growthPlanEnable"))
    if growth is None:
        growth = flag(pick(config, "growth_plan_enable", "growthPlanEnable"))
    if False in (enabled, growth):
        return False
    if True not in (enabled, growth):
        raise APIError("ACTIVITY_UNCONFIRMED", "无法确认活动已开放")
    return True


def booster_tasks(client):
    raw, _ = client.call("读取活动任务", ACTIVITY + "/tasks", {"device": "pc", "version": VERSION})
    body = activity_body(raw)
    groups = pick(body, "tasks", "task_list", "list", "groups", "modules")
    if isinstance(groups, dict):
        groups = list(groups.values())
    if not isinstance(groups, list):
        raise APIError("TASKS_UNCONFIRMED", "活动任务列表格式无法识别")
    tasks = []
    for item in groups:
        if not isinstance(item, dict):
            continue
        entries = item["tasks"] if isinstance(item.get("tasks"), list) else [item]
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            task_id = pick(entry, "task_id", "taskId")
            if type(task_id) not in (str, int) or not str(task_id).strip():
                continue
            completed = number(pick(entry, "completed_count", "completedCount", "finished_count"))
            repeat = number(pick(entry, "repeat_count", "repeatCount", "max_count"))
            finished = flag(pick(entry, "finished", "completed", "done")) is True
            completed = max(0, completed if completed is not None else int(finished))
            repeat = repeat if repeat is not None and repeat > 0 else max(1, completed)
            kind = pick(entry, "task_type", "taskType")
            tasks.append({
                "task_id": str(task_id), "task_name": pick(entry, "task_name", "taskName", "name"),
                "completed_count": completed, "repeat_count": repeat,
                "finished": finished or completed >= repeat,
                "needs_evidence": not isinstance(kind, str) or kind.upper() in EVIDENCE_TYPES
                or bool(pick(entry, "query", "suite_name", "suiteName")),
            })
    if groups and not tasks:
        raise APIError("TASKS_UNCONFIRMED", "任务列表存在但未能识别任何任务")
    return tasks


def draw_status(client, name):
    raw, _ = client.call(name, ACTIVITY + "/draw/status")
    body = activity_body(raw)
    count = number(pick(body, "remaining_draws", "remainingDraws", "remaining"))
    if type(count) is not int or count < 0:
        raise APIError("DRAW_STATUS_UNCONFIRMED", "抽奖状态缺少有效剩余次数")
    return count


def run_draws(client, args, contact, draw, secrets):
    remaining = draw_status(client, "读取抽奖次数")
    draw["available"] = remaining
    if not args.draw or not remaining:
        client.log.record("skipped", f"抽奖剩余 {remaining} 次，未提交抽奖")
        return
    for _ in range(min(remaining, args.max_draw or 1)):
        raw, _ = client.call("提交一次抽奖", ACTIVITY + "/draw", {})
        data = activity_body(raw)
        record = pick(data, "draw_record_id", "drawRecordId", "record_id", "recordId")
        if type(record) not in (str, int) or not str(record).strip():
            raise APIError("DRAW_UNCONFIRMED", "未返回有效抽奖记录，无法确认抽奖")
        new_remaining = draw_status(client, "回读抽奖次数")
        if new_remaining >= remaining:
            raise APIError("DRAW_UNCONFIRMED", "回读未确认抽奖次数减少")
        remaining = new_remaining
        draw["after"] = {"remaining_draws": remaining}
        draw["done"] += 1
        prize = safe_text(pick(data, "prize_name", "prizeName", "name"), secrets)
        needs_contact = flag(pick(data, "need_contact", "needContact")) is True
        draw["prizes"].append({"prize_name": prize, "need_contact": needs_contact})
        client.log.record("success", f"抽奖已核验，剩余 {remaining} 次" + (f"，奖品 {prize}" if prize else ""))
        if needs_contact and contact:
            reply, _ = client.call("提交实物领奖", ACTIVITY + "/prize/claim",
                                   {"draw_record_id": record, "contact": contact})
            if reply is not True:
                claim = activity_body(reply) if isinstance(reply, dict) else {}
                if flag(pick(claim, "success", "claimed")) is not True:
                    raise APIError("CLAIM_UNCONFIRMED", "实物领奖响应缺少明确确认")
            draw["claimed"].append({"confirmed": True})
            client.log.record("success", "实物领奖已确认")
        elif needs_contact:
            client.log.record("skipped", "实物奖品需要联系方式，未提交领奖")
        if not remaining:
            break


def run_booster(client, args, contact, secrets):
    outcome = {
        "ok": False, "error": None, "page": None, "tasks_before": [],
        "completed": [], "tasks_failed": [],
        "draw": {"available": 0, "done": 0, "prizes": [], "claimed": []},
    }
    try:
        enabled = activity_status(client)
        outcome["page"] = {"enabled": enabled, "growth_plan_enable": enabled}
        if not enabled:
            outcome.update(ok=True, note="活动未开放")
            client.log.record("skipped", outcome["note"])
            return outcome
        tasks = booster_tasks(client)
        selected_ids = set()
        for selector in args.task:
            matches = [task for task in tasks
                       if selector in (task["task_id"], task["task_name"])]
            if not matches:
                raise APIError("TASK_NOT_FOUND", "部分选定的活动任务在服务端列表中不存在")
            if len(matches) != 1:
                raise APIError("TASK_AMBIGUOUS", "部分任务名称对应多个项目，请使用活动任务编号")
            task = matches[0]
            if args.report_completed and task["needs_evidence"] and not task["finished"]:
                raise APIError("EVIDENCE_REQUIRED", "选定任务需要实际行为凭证，请在官方客户端完成")
            selected_ids.add(task["task_id"])
        for index, task in enumerate(tasks, 1):
            task_id = task["task_id"]
            name = safe_text(task["task_name"], secrets)
            status = f"活动任务 {index}" + (f"（{name}）" if name else "")
            # 公布普通活动任务编号以供 --task 选择；隐藏看似敏感的字段。
            visible_id = safe_text(task_id, secrets) if re.fullmatch(r"[\w-]{1,80}", task_id) else None
            outcome["tasks_before"].append({
                "task_id": visible_id, "task_name": name,
                "completed_count": task["completed_count"], "repeat_count": task["repeat_count"],
                "finished": task["finished"], "needs_evidence": task["needs_evidence"],
            })
            if args.task and task_id not in selected_ids:
                client.log.record("skipped", f"{status}未选中")
                continue
            if task["finished"]:
                client.log.record("already", f"{status}已完成")
                continue
            if not args.report_completed or task["needs_evidence"]:
                reason = "服务端要求实际行为凭证，交由客户端处理" if task["needs_evidence"] else "仅查看进度"
                client.log.record("skipped", f"{status} {task['completed_count']}/{task['repeat_count']}，{reason}")
                continue
            try:
                receipt, _ = client.call("上报手动完成的活动任务", ACTIVITY + "/task/complete", {"task_id": task_id})
                reward = (number(pick(activity_body(receipt), "reward_count", "rewardCount", "reward"))
                          if isinstance(receipt, dict) else None)
                updated = next((item for item in booster_tasks(client) if item["task_id"] == task_id), None)
                if not updated or not (updated["finished"] or updated["completed_count"] > task["completed_count"]):
                    raise APIError("TASK_UNCONFIRMED", "回读未确认活动任务进度增加")
                outcome["completed"].append({"task_id": visible_id, "name": name, "reward_count": reward})
                client.log.record("success", f"{status}进度已核验")
            except APIError as exc:
                outcome["tasks_failed"].append({"task_id": visible_id, "name": name, "code": exc.code,
                                                "message": str(exc)})
                client.log.record("failed", f"{status}：{exc}（{exc.code}）")
                if exc.code in STOP_MUTATIONS:
                    return outcome
        if args.no_draw or args.booster_dry_run or outcome["tasks_failed"]:
            client.log.record("skipped", "已跳过抽奖阶段")
        else:
            run_draws(client, args, contact, outcome["draw"], secrets)
        outcome["ok"] = not outcome["tasks_failed"]
    except APIError as exc:
        outcome["error"] = {"code": exc.code, "message": str(exc), "http_status": exc.http_status}
        client.log.record("failed", f"活动未完成：{exc}（{exc.code}）")
    return outcome


def run_account(index, account, args, mode, dry_run, contact, opener_factory, *,
                timeout_setting, seen_sessions):
    log = AccountLog(index)
    result = result_record(index)
    canonical = account.canonical
    shared_fallback = canonical and account.use_legacy_timeout
    try:
        with log.stage(1, "检查账号与身份"):
            compatibility = not canonical or shared_fallback
            if account.from_wrapper:
                label, cookie, cookies, csrf = parse_wrapper_account(account.value)
            else:
                label, cookie, cookies = parse_account(
                    account.value, preserve_header=compatibility, require_session=not compatibility or mode == "claim"
                )
                csrf = cookies.get("bce-user-info")
            session = cookies.get("bce-sessionid")
            account_key = ("session", session) if session else ("cookie", cookie)
            if account_key in seen_sessions:
                message = "该会话已列入本轮，已跳过重复账号"
                result.update(result="DUPLICATE_SKIPPED", message=message)
                log.record("skipped", message)
                return result, log.stats
            if shared_fallback:
                canonical = bool(session and (csrf or mode == "query"))
                if canonical:
                    _, cookie, _ = parse_account(account.value)
                elif contact:
                    raise ConfigError("实物领奖需要每日奖励账号的完整 Cookie")
            booster = canonical and args.booster
            mutating = mode == "claim" or booster and (args.report_completed or args.draw)
            timeout = (30 if account.from_wrapper else legacy_timeout(timeout_setting)
                       if account.use_legacy_timeout else REQUEST_TIMEOUT)
            secrets = [cookie, contact, csrf, *cookies.values()]
            if safe_text(label, secrets):
                result["account"] = label
            if canonical and (mode == "claim" or booster) and not csrf:
                raise ConfigError("领取奖励或读取活动任务需要 Cookie 包含 bce-user-info")
            seen_sessions.add(account_key)
            log.line("✅ Cookie 结构已核验")
            if not dry_run:
                client = DuMate(cookie, csrf, log, opener_factory, legacy=not canonical,
                                wrapper=account.from_wrapper, timeout=timeout)
                display = identity(client, secrets, mutating=mutating) if canonical else None
                if display:
                    result["identity"] = display
                    log.line(f"官方账号身份 {display}")
        with log.stage(2, "每日奖励"):
            if dry_run:
                result.update(result="DRY_RUN", ok=True, message="账号配置已通过断网预演")
                log.record("skipped", "断网预演，跳过每日奖励查询和领取")
            elif mode == "claim":
                with claim_lock():
                    sign_in(client, result, claim=True, secrets=secrets, mutating=mutating)
            else:
                sign_in(client, result, claim=False, secrets=secrets, mutating=mutating)
        with log.stage(3, "充能活动"):
            if booster and result.get("optional_restriction"):
                log.record("skipped", "服务端限制已生效，保留已确认的每日奖励并跳过后续活动")
            elif args.booster and not canonical:
                log.record("skipped", "活动仅使用原每日奖励脚本的账号列表")
            elif dry_run or not booster:
                log.record("skipped", "断网预演，跳过全部活动请求" if dry_run else "充能活动未开启")
            else:
                booster = run_booster(client, args, contact, secrets)
                result["booster"] = booster
                if not booster["ok"]:
                    result["ok"] = False
    except ConfigError as exc:
        result.update(result="CONFIG_ERROR", ok=False, message=str(exc))
        log.record("failed", result["message"])
    except APIError as exc:
        result.update(result=exc.code, ok=False, message=str(exc), http_status=exc.http_status)
        log.record("failed", f"{exc}（{exc.code}）")
    except Exception:
        result.update(result="UNEXPECTED_ERROR", ok=False, message="执行时发生未预期错误")
        log.record("failed", result["message"])
    finally:
        log.finish()
    return result, log.stats


def build_summary(results):
    boosters = [result["booster"] for result in results if "booster" in result]
    success = sum(result["ok"] for result in results)
    skipped = sum(result["result"] == "DUPLICATE_SKIPPED" for result in results)
    return {
        "provider": PROVIDER, "accounts": len(results), "success": success,
        "failed": len(results) - success - skipped, "skipped": skipped,
        "claimed_now": sum(result["result"] == "CLAIMED" for result in results),
        "already_claimed": sum(result["result"] == "ALREADY_CLAIMED" for result in results),
        "booster": {
            "accounts": len(boosters),
            "tasks_completed": sum(len(booster["completed"]) for booster in boosters),
            "tasks_failed": sum(len(booster["tasks_failed"]) for booster in boosters),
            "draws_done": sum(booster["draw"]["done"] for booster in boosters),
        },
        "results": results,
    }


def selected_for_notify(env, *, wrapper=False):
    switch = str(env.get("QINGLONG_NOTIFY", "auto")).strip().lower()
    if switch in OFF or str(env.get("DUMATE_NOTIFY", "")).strip().lower() in OFF:
        return False
    if "QINGLONG_NOTIFY_SCRIPTS" not in env:
        # 本任务未配置默认通知名单。显式全局开启仍然有效。
        return switch in ON or wrapper and switch == "auto"
    selectors = re.split(r"[,;\s]+", env["QINGLONG_NOTIFY_SCRIPTS"].strip())
    script = Path(__file__).resolve()
    relative_paths = {
        Path(*script.parts[index + 1:]).as_posix()
        for index, part in enumerate(script.parts[:-1]) if part == "scripts"
    }
    identities = relative_paths | {CATALOG_ID, script.name, LEGACY_CATALOG_ID,
                                   "scripts/dumate_signin.py", "dumate_signin.py", "dumate", "百度搭子每日签到"}
    if wrapper:
        identities.update({WRAPPER_CATALOG_ID, "scripts/daily_checkin.js", "daily_checkin.js"})
    return any(fnmatchcase(identity.casefold(), selector.casefold())
               for identity in identities for selector in selectors if selector)


PY_NOTIFY = """
import importlib.util
from pathlib import Path
import sys

path, title, message = sys.argv[1:]
try:
    if path:
        sys.path.insert(0, str(Path(path).resolve().parent))
        spec = importlib.util.spec_from_file_location("qinglong_local_notify", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        send = module.send
    else:
        from notify import send
    if not callable(send):
        raise TypeError("notify.send")
except Exception:
    raise SystemExit(3) from None
try:
    sent = send(title, message)
except Exception:
    raise SystemExit(1) from None
raise SystemExit(1 if sent is False else 0)
"""
JS_NOTIFY = """
const [file, title, message] = process.argv.slice(1);
Promise.resolve().then(() => require(file).sendNotify(title, message))
  .then((sent) => { if (sent === false) process.exitCode = 1; })
  .catch(() => { process.exitCode = 1; });
"""


def notify(env, disabled, dry_run, status, accounts, success, failed, *, wrapper=False, stats=None, elapsed=None, footer=""):
    if disabled or not selected_for_notify(env, wrapper=wrapper):
        return "disabled"
    body = f"运行状态 {STATUS_TEXT[status]}\n账号总数 {accounts}，成功 {success}，失败 {failed}"
    if stats is not None and elapsed is not None:
        body += f"\n{stats_text(stats)}\n业务用时 {elapsed:.2f} 秒"
    if footer:
        body += "\n" + footer
    if dry_run:
        timeline("通知预览 | " + body.replace("\n", " | "))
        return "preview"
    # 独立进程隔离通知输出及超时，且通知模块不接收业务环境变量。
    notify_env = {key: value for key, value in env.items()
                  if not key.startswith("DUMATE_")
                  and key not in {"COOKIE_DUMATE", "BAIDU_DUMATE_COOKIE", "DAILY_CHECKIN_ACCOUNTS",
                                  "PYTHONINSPECT", "NODE_OPTIONS"}}
    roots = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if env.get("QINGLONG_NOTIFY_DIR"):
        roots.insert(0, Path(env["QINGLONG_NOTIFY_DIR"]))
    python = [("notify.py", [sys.executable, "-c", PY_NOTIFY, str(root / "notify.py")])
              for root in roots if (root / "notify.py").is_file()]
    javascript = [("sendNotify.js", ["node", "-e", JS_NOTIFY, str((root / "sendNotify.js").resolve())])
                  for root in roots if (root / "sendNotify.js").is_file()]
    commands = [("notify.send", [sys.executable, "-c", PY_NOTIFY, ""]), *python, *javascript]
    for label, command in commands:
        try:
            completion = subprocess.run(
                [*command, NAME, body], env=notify_env, cwd=Path(__file__).resolve().parent,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                check=False, timeout=20,
            )
        except subprocess.TimeoutExpired:
            timeline(f"⚠️ {label} 调用超时，通知结果未知")
            return "failed"
        except OSError:
            continue
        if completion.returncode == 0:
            return "sent"
        if completion.returncode != 3:
            timeline(f"⚠️ {label} 发送失败")
            return "failed"
    timeline("⚠️ 青龙通知模块不可用或发送失败")
    return "unavailable"


STATUS_TEXT = {
    "success": "成功", "partial-failure": "部分失败", "failure": "失败",
    "configuration-error": "配置错误", "dry-run": "断网预演通过",
}
NOTIFY_TEXT = {
    "sent": "已发送", "disabled": "未启用", "preview": "已生成断网预览",
    "unavailable": "不可用或发送失败", "failed": "失败",
}


class TaskParser(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigError("任务参数无效，请使用 --help 查看可用开关")


def parse_args(argv):
    parser = TaskParser(description=NAME)
    parser.add_argument("--query", "--status", action="store_true", help="只查询每日奖励和积分额度")
    parser.add_argument("--only", type=int, default=0, help="仅处理指定序号的账号，从 1 开始")
    parser.add_argument("--no-notify", action="store_true", help="关闭本轮通知")
    parser.add_argument("--include-daily-checkin", action="store_true", help="同时处理每日积分签到中显式调度的 DuMate 旧账号")
    parser.add_argument("--dry-run", action="store_true", help="仅核验本地配置")
    campaign = parser.add_mutually_exclusive_group()
    campaign.add_argument("--no-booster", action="store_true", help="不执行充能活动，默认行为")
    campaign.add_argument("--booster", action="store_true", help="额外查询充能活动")
    campaign.add_argument("--booster-only", action="store_true", help="查询每日奖励并执行选定的充能操作")
    campaign.add_argument("--booster-dry-run", action="store_true", help="联网查询活动和奖励状态，不提交业务写操作")
    parser.add_argument("--report-completed", action="store_true", help="上报由本人实际完成且显式选中的活动任务")
    parser.add_argument("--task", action="append", default=[], metavar="任务名称或编号", help="筛选活动任务，可重复使用")
    draws = parser.add_mutually_exclusive_group()
    draws.add_argument("--no-draw", action="store_true", help="跳过抽奖阶段")
    draws.add_argument("--draw", action="store_true", help="使用一次服务端确认的抽奖机会")
    parser.add_argument("--max-draw", type=int, default=0, help="配合 --draw 指定次数上限")
    parser.add_argument("--contact", default="", help="仅为单个账号提交实物领奖联系方式")
    parser.add_argument("action", nargs="?", choices=("auto", "status", "claim"), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.booster_only or args.booster_dry_run:
        args.booster = True
    if args.report_completed and (not args.booster or not args.task):
        raise ConfigError("上报需要开启活动并通过 --task 指定实际完成的任务")
    if (args.report_completed or args.draw) and (args.query or args.action == "status" or args.booster_dry_run):
        raise ConfigError("只读模式不允许活动写操作")
    if args.draw and not args.booster:
        raise ConfigError("抽奖需要开启活动")
    if args.max_draw < 0 or args.max_draw and not args.draw:
        raise ConfigError("--max-draw 需要配合 --draw 并使用正整数")
    return args


def write_wrapper_state(directory, results):
    if not directory or not results:
        return
    target = Path(directory) / "state.json"
    temporary = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        prior = {}
        try:
            existing = target.lstat()
        except FileNotFoundError:
            existing = None
        if existing is not None:
            if not stat.S_ISREG(existing.st_mode) or existing.st_size > 262144:
                raise ValueError
            with target.open(encoding="utf-8") as handle:
                prior = json.load(handle)
            if not isinstance(prior, dict):
                raise ValueError
        when = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        detail = [
            {"name": "杜搭子（DuMate）", "ok": result["ok"], "msg": result["message"]}
            for result in results
        ]
        prior["lastRun"] = {
            "when": when, "date": when[:10], "mode": "real", "total": len(detail),
            "success": sum(item["ok"] for item in detail), "detail": detail,
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target.parent, delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(prior, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        temporary.replace(target)
    except (OSError, ValueError, TypeError, RecursionError):
        timeline("⚠️ 无法写入每日积分签到的脱敏状态文件")
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                timeline("⚠️ 无法清理临时状态文件")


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


def main(argv=None, *, env=None, opener_factory=None):
    env = os.environ if env is None else env
    started = time.monotonic()
    start_time = datetime.now().astimezone().isoformat(timespec="seconds")
    dry_run_setting = str(env.get("DUMATE_DRY_RUN", "")).strip().lower()
    # 无法识别的开关按配置错误处理，同时保持断网。
    dry_run = bool(dry_run_setting) and dry_run_setting not in OFF
    print(f"========== {NAME} ==========", flush=True)
    timeline(f"开始时间 {start_time}")

    args = None
    mode = "claim"
    results = []
    stats = dict.fromkeys(ICONS, 0)
    config_error = None
    account_count = 0
    wrapper_present = False
    wrapper_results = []
    try:
        if dry_run and dry_run_setting not in ON:
            raise ConfigError("DUMATE_DRY_RUN 仅接受 1、0 或等价开关值")
        args = parse_args(argv)
        dry_run = dry_run or args.dry_run
        query = args.query or args.action == "status" or args.booster_only or args.booster_dry_run
        mode = "query" if query else "claim"
        configured_origin = str(env.get("DUMATE_BASE_URL") or ORIGIN).strip().rstrip("/")
        if configured_origin != ORIGIN:
            raise ConfigError("DUMATE_BASE_URL 仅支持百度 DuMate 官方 HTTPS 地址")
        accounts = list(enumerate(account_lines(env, include_wrapper=args.include_daily_checkin), 1))
        if args.only:
            if args.only < 1 or args.only > len(accounts):
                raise ConfigError("--only 超出已配置账号范围")
            accounts = [accounts[args.only - 1]]
        account_count = len(accounts)
        wrapper_present = any(account.from_wrapper for _, account in accounts)
        wrapper_dry = str(env.get("DAILY_CHECKIN_DRY_RUN") or "").strip().lower() in ON
        dry_run = dry_run or wrapper_dry and all(account.from_wrapper for _, account in accounts)
        contact = args.contact or str(env.get("DUMATE_PRIZE_CONTACT") or "").strip()
        if contact and args.draw and sum(account.canonical for _, account in accounts) != 1:
            raise ConfigError("实物领奖仅支持一次处理一个每日奖励账号，请使用 --only 选择")
        contact = contact if args.draw else ""
        timeline(f"模式 {'断网预演' if dry_run else '正式运行'} / {'查询' if mode == 'query' else '领取'}，账号总数 {account_count}")
        seen_sessions = set()
        dry_sessions = set()
        _ql_human_log.account_plan(accounts)
        for done, (index, account) in enumerate(accounts, 1):
            timeline(f"账号进度 {done}/{account_count} | 开始处理账号 {index}")
            account_dry = dry_run or account.from_wrapper and wrapper_dry
            result, counts = run_account(
                index, account, args, mode, account_dry, contact if account.canonical else "", opener_factory,
                timeout_setting=env.get("DUMATE_TIMEOUT"),
                seen_sessions=dry_sessions if account_dry else seen_sessions,
            )
            results.append(result)
            if account.from_wrapper and not account_dry and mode == "claim" and result["result"] != "DUPLICATE_SKIPPED":
                wrapper_results.append(result)
            emit(result)
            for key, count in counts.items():
                stats[key] += count
            timeline(f"账号进度 {done}/{account_count} | 账号 {index} 已结束")
    except ConfigError as exc:
        config_error = str(exc)
        timeline(f"模式 {'断网预演' if dry_run else '正式运行'}，账号总数 {account_count}")
        timeline(f"❌ 01 配置检查：{config_error}")
        failure = result_record(0, message=config_error)
        failure["account"] = "config"
        emit(failure)
        results.append(failure)

    write_wrapper_state(env.get("CHECKIN_BASE_DIR"), wrapper_results)
    legacy = build_summary(results)
    emit(legacy)
    success = legacy["success"]
    failed = legacy["failed"] if not config_error else account_count
    attempted = [result for result in results if result["result"] != "DUPLICATE_SKIPPED"]
    if config_error or attempted and all(result["result"] == "CONFIG_ERROR" for result in attempted):
        status, exit_code = "configuration-error", 2
    elif failed:
        status, exit_code = ("partial-failure" if success else "failure"), 1
    else:
        status, exit_code = ("dry-run" if dry_run else "success"), 0

    protected = any(item["result"] in {"RISK_BLOCKED","RATE_LIMITED","REDIRECT"} for item in results)
    footer, _ = random_text(dry_run=dry_run or protected or status == "configuration-error", timeout=3.0)
    try:
        notification = notify(
            env, bool(args and args.no_notify), dry_run, status, account_count, success, failed,
            wrapper=wrapper_present, stats=stats, elapsed=time.monotonic() - started, footer=footer,
        )
    except Exception:
        notification = "failed"
        timeline("⚠️ 青龙通知出现异常")
    finish_time = datetime.now().astimezone().isoformat(timespec="seconds")
    elapsed = round(time.monotonic() - started, 2)
    _ql_log_print("----------------------------------------", flush=True)
    timeline(f"任务统计 | 账号总数 {account_count}，成功 {success}，失败 {failed} | {stats_text(stats)}")
    timeline(f"完成时间 {finish_time}，总用时 {elapsed:.2f} 秒，通知 {NOTIFY_TEXT[notification]}")
    timeline(f"最终状态 {STATUS_TEXT[status]}")
    report = {
        "provider": PROVIDER, "mode": "dry-run" if dry_run else mode, "status": status,
        "accounts": account_count, "success": success, "failed": failed, "skipped": legacy["skipped"],
        "tasks": {"total": sum(stats.values()), **stats}, "notification": notification,
        "started_at": start_time, "finished_at": finish_time, "elapsed_seconds": elapsed,
        "exit_code": exit_code,
    }
    _ql_log_print("TASK_SUMMARY=" + json.dumps(report, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
