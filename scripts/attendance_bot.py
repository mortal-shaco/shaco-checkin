#!/usr/bin/env python3
# name: hadirIn 群考勤提醒
# cron: 0,30 * * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 拉取群回复,处理提醒和致谢
# 上游：iggusti/hadirIn，attendance_bot.py（33d35f1bfeebe58d1a7365f82186a54842337f2c）。
# 上游更新：iggusti/hadirIn，attendance_bot.py（6dbbe8c6f5b374f0c544fec38ba58d291fa22235）。
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = 'hadirIn 群考勤提醒'
_QL_LOG_MODE_VARS = ('HADIRIN_DRY_RUN',)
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


import asyncio
import datetime as dt
import fcntl
import fnmatch
import hashlib
import http.client
import importlib
import inspect
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from dataclasses import dataclass
from pathlib import Path

TITLE = "hadirIn 群考勤提醒"
CATALOG_ID = "5913cf8b9b4b763e"
WIB = dt.timezone(dt.timedelta(hours=7), "WIB")
START, END = dt.time(16, 30), dt.time(21, 30)
SLOT_SECONDS = 30 * 60
PEOPLE = ("Ilham", "Nia")
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
ICONS = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️", "failure": "❌"}
LEGACY = ("BOT_TOKEN", "CHAT_ID", "ILHAM_ID", "NIA_ID", "NIA_ID_2")
ACCOUNT_SECRETS = ("HADIRIN_ACCOUNTS", *LEGACY, "GH_TOKEN", "REPO")
RELEASE_FILENAME = "attendance_bot.py"
TASKS = ("拉取群回复", "处理提醒和致谢")
SUMMARY_KEYS = {"success": "success", "alreadyComplete": "already_complete",
                "skipped": "skipped", "failure": "failed"}


FIRST_REMINDERS = [
    # English
    "⏰ Friendly check-in reminder\n\nHi {who}, hope your day’s going well! Have you had a chance to check in today? Just drop a quick reply here when you can ✅",
    "⏰ A little check-in nudge\n\nHey {who}, just checking in with a smile 😊 Have you done your check-in yet? A quick reply here would be lovely ✅",
    "⏰ Gentle reminder\n\nHi {who}, hope you’re having a nice afternoon! Don’t forget to check in — just send a quick message here when you’re ready ✅",
    "⏰ Warm check-in time\n\nHey {who}, sending a little reminder your way! Have you checked in today? Let us know with a quick reply 💛",
    "⏰ Quick hello & reminder\n\nHi {who}, hope everything’s going smoothly! When you get a moment, please check in with a short reply here ✅",
    "⏰ Friendly ping\n\nHey {who}, just a warm little ping! Have you checked in for today? A quick “done” here would be perfect 😊",
    "⏰ Sweet reminder\n\nHi {who}, hope you’re doing great today! Please remember to check in — we’d love to hear from you here ✅",
    "⏰ Check-in time\n\nHey {who}, hope your afternoon is treating you kindly! Have you checked in yet? Drop a quick reply when you can 🌼",
    "⏰ Little reminder from home\n\nHi {who}, just a cozy reminder to check in today. A small reply here is all we need ✅",
    "⏰ Afternoon check-in\n\nHey {who}, hope you’re having a good one! Please check in when you have a moment — we’re cheering for you 💫",
    # Indonesian
    "⏰ Pengingat check-in hangat\n\nHai {who}, semoga harimu menyenangkan ya! Sudah sempat check-in belum? Balas sebentar di sini kalau sudah ✅",
    "⏰ Ngingetin dengan sayang\n\nHai {who}, semoga soremu enak! Jangan lupa check-in ya, cukup balas singkat di grup ini 😊",
    "⏰ Pengingat kecil buat kamu\n\nHalo {who}, semoga hari ini baik-baik saja! Sudah check-in belum? Yuk, balas di sini sebentar ya ✅",
    "⏰ Check-in yuk\n\nHai {who}, semoga lagi lancar-lancar ya! Kalau sudah check-in, kabari dengan balasan singkat di sini ya 💛",
    "⏰ Pengingat sore yang hangat\n\nHalo {who}, semoga soremu nyaman! Sudah absen/check-in hari ini? Tinggal balas sebentar di sini ya ✅",
    "⏰ Halo dari rumah\n\nHai {who}, ngingetin dengan lembut nih 😊 Sudah check-in belum? Balas cepat di sini ya kalau sudah ✅",
    "⏰ Pengingat manis\n\nHalo {who}, semoga harimu penuh hal baik! Jangan lupa check-in ya, cukup satu balasan singkat di sini 🌼",
    "⏰ Yuk check-in\n\nHai {who}, semoga semuanya berjalan baik! Sudah check-in hari ini? Kasih kabar sebentar di sini ya ✅",
    "⏰ Reminder hangat\n\nHalo {who}, semoga sore ini menyenangkan! Kalau sudah check-in, yuk balas singkat di grup ini ya 💫",
    "⏰ Sapa hangat sore ini\n\nHai {who}, cuma mau ngingetin dengan sayang: sudah check-in belum? Balas di sini ya kalau sudah ✅",
    # Arabic
    "⏰ تذكير لطيف بالحضور\n\nمرحبًا {who}، أتمنى أن يكون يومكم جميلًا! هل سجّلتم الحضور اليوم؟ ردّوا هنا سريعًا عندما تستطيعون ✅",
    "⏰ تذكير دافئ\n\nأهلًا {who}، أتمنى لكم مساءً لطيفًا! لا تنسوا تسجيل الحضور، يكفي رد قصير هنا 😊",
    "⏰ لمسة تذكير محبّة\n\nمرحبًا {who}، نذكّركم بلطف بتسجيل الحضور اليوم. ردّوا علينا هنا عندما يتسنّى لكم ✅",
    "⏰ وقت تسجيل الحضور\n\nأهلًا {who}، أتمنى أن يكون يومكم سلسًا! هل سجّلتم حضوركم؟ ننتظر ردًا قصيرًا منكم هنا 💛",
    "⏰ تذكير صغير وودود\n\nمرحبًا {who}، مجرد تذكير لطيف! إذا سجلتم الحضور، أرسلوا ردًا سريعًا هنا ✅",
    "⏰ تحية وتذكير\n\nأهلًا {who}، أتمنى لكم وقتًا طيبًا! هل تم تسجيل الحضور اليوم؟ ردّوا هنا بكلمة قصيرة 🌼",
    "⏰ تذكير المساء\n\nمرحبًا {who}، نرسل لكم تذكيرًا دافئًا بتسجيل الحضور. بانتظار ردكم اللطيف هنا ✅",
    "⏰ تنبيه لطيف\n\nأهلًا {who}، نتمنى لكم يومًا سعيدًا! لا تنسوا تسجيل الحضور، وردّ بسيط هنا يكفي 😊",
    "⏰ تذكير بحب\n\nمرحبًا {who}، فقط نذكّركم بلطف: هل سجّلتم الحضور؟ يسعدنا ردّكم هنا ✅",
    "⏰ رسالة صغيرة ودافئة\n\nأهلًا {who}، أتمنى أن يكون كل شيء بخير! سجلتم الحضور؟ اتركوا لنا ردًا سريعًا هنا 💫",
]

FOLLOWUP_REMINDERS = [
    # English
    "⏰ Just a friendly nudge\n\nStill waiting to hear from: {who}.\nNo worries — just send a quick reply here when you’re ready ✅",
    "⏰ Gentle follow-up\n\nHaven’t heard from {who} yet.\nWhenever you get a chance, a quick check-in reply here would be great 😊",
    "⏰ Little reminder\n\nStill waiting on: {who}.\nHope everything’s okay! Please drop a quick check-in message when you can 💛",
    "⏰ Warm nudge\n\nWe’re still missing a check-in from: {who}.\nJust a small reply here is all that’s needed ✅",
    "⏰ Friendly check-in ping\n\n{who}, we’re still waiting to hear from you.\nNo rush — just pop in a quick reply when you’re free 🌼",
    "⏰ Soft reminder\n\nStill no check-in from: {who}.\nSending a gentle nudge your way — please reply here when you can ✅",
    "⏰ Quick follow-up\n\nWe haven’t heard from {who} yet.\nA tiny reply here will do the trick! 😊",
    "⏰ Cozy reminder\n\nStill waiting for: {who}.\nHope your day is going well — please check in with a quick message here 💫",
    "⏰ Just checking in again\n\n{who}, we’re still looking out for your check-in.\nSend a quick reply here whenever it’s convenient ✅",
    "⏰ Kind reminder\n\nStill missing: {who}.\nNo pressure, just a little reminder to check in when you can 💛",
    # Indonesian
    "⏰ Ngingetin lagi dengan lembut\n\nYang belum balas: {who}.\nNggak apa-apa, kapan sempat langsung balas singkat di sini ya ✅",
    "⏰ Follow-up hangat\n\nMasih nunggu kabar dari: {who}.\nSemoga semuanya baik — jangan lupa check-in ya 😊",
    "⏰ Reminder kecil lagi\n\nBelum ada balasan dari: {who}.\nKalau sudah sempat, yuk balas sebentar di sini ya 💛",
    "⏰ Nudge sayang\n\nYang belum check-in: {who}.\nSantai aja, tapi jangan lupa kabari di sini ya kalau sudah ✅",
    "⏰ Masih nunggu nih\n\nKami masih menunggu balasan dari: {who}.\nBalas singkat saja di sini kalau sudah check-in ya 🌼",
    "⏰ Pengingat lembut\n\nBelum dengar kabar dari: {who}.\nSemoga harinya lancar! Jangan lupa balas di sini ya ✅",
    "⏰ Cek-in lagi yuk\n\nYang masih belum balas: {who}.\nTinggal satu balasan singkat kok, ditunggu ya 😊",
    "⏰ Reminder hangat sore ini\n\nMasih belum ada check-in dari: {who}.\nKalau sudah siap, balas cepat di sini ya 💫",
    "⏰ Ngingetin pelan-pelan\n\nBelum check-in: {who}.\nNggak buru-buru kok, tapi jangan lupa ya. Balas di sini kalau sudah ✅",
    "⏰ Masih ditunggu\n\nKami masih nunggu {who} untuk check-in.\nKabarin lewat balasan singkat di sini ya, terima kasih 💛",
    # Arabic
    "⏰ تذكير لطيف مرة أخرى\n\nما زلنا ننتظر رد: {who}.\nلا بأس، ردّوا هنا عندما تكونون جاهزين ✅",
    "⏰ متابعة ودودة\n\nلم يصلنا تسجيل حضور من: {who}.\nنتمنى أن يكون كل شيء بخير! ننتظر ردًا قصيرًا منكم 😊",
    "⏰ تذكير بسيط\n\nما زال الانتظار لـ: {who}.\nعندما يتسنّى لكم الوقت، أرسلوا ردًا سريعًا هنا 💛",
    "⏰ دفعة لطيفة\n\nننتظر تسجيل الحضور من: {who}.\nيكفي رد قصير هنا عندما تكونون مستعدين ✅",
    "⏰ تذكير ناعم\n\nلم نسمع بعد من: {who}.\nأرسلوا لنا رسالة قصيرة هنا عند الإمكان 🌼",
    "⏰ متابعة دافئة\n\nما زلنا بانتظار: {who}.\nتذكير لطيف فقط — ردّوا هنا عندما يناسبكم ✅",
    "⏰ تنبيه ودي\n\nلا يزال {who} لم يسجل الحضور.\nرد صغير هنا سيكون كافيًا 😊",
    "⏰ رسالة تذكير لطيفة\n\nننتظر ردًا من: {who}.\nنتمنى لكم وقتًا طيبًا، ولا تنسوا الرد هنا 💫",
    "⏰ نذكّركم بلطف\n\nما زال ناقصنا تسجيل حضور: {who}.\nبانتظار ردكم القصير هنا ✅",
    "⏰ تذكير محبّة\n\nلا يزال {who} على قائمة الانتظار.\nردّوا لنا هنا بكلمة بسيطة عندما تستطيعون 💛",
]

THANK_YOU_MESSAGES = [
    # English
    "✅ All checked in!\n\nThank you, Ilham and Nia — really appreciate you both. Have a lovely rest of your day!",
    "✅ Everyone’s checked in!\n\nThanks so much, Ilham and Nia! So glad to hear from you both. Have a cozy evening 💛",
    "✅ All done!\n\nBig thanks to Ilham and Nia for checking in. Wishing you both a wonderful rest of the day!",
    "✅ Check-in complete!\n\nThank you, Ilham and Nia — you’re the best! Have a warm and relaxing evening 😊",
    "✅ All set!\n\nThanks, Ilham and Nia! Appreciate you both checking in. Enjoy the rest of your day 🌼",
    "✅ We’re all good!\n\nThank you both, Ilham and Nia. So happy to have you checked in — have a lovely evening!",
    "✅ Done and dusted!\n\nThanks a lot, Ilham and Nia! Really appreciate the quick check-in. Have a great rest of your day 💫",
    "✅ All checked in!\n\nWarm thanks to Ilham and Nia. Hope the rest of your evening is peaceful and nice!",
    "✅ Complete!\n\nThank you, Ilham and Nia, for checking in. Sending you both good vibes for the rest of the day 😊",
    "✅ All here!\n\nThanks, Ilham and Nia! Lovely to hear from you both — have a beautiful evening 💛",
    # Indonesian
    "✅ Sudah lengkap!\n\nTerima kasih, Ilham dan Nia — senang banget sudah check-in semua. Semoga malamnya menyenangkan ya!",
    "✅ Semua sudah hadir!\n\nMakasih banyak, Ilham dan Nia! Kalian keren. Selamat lanjut istirahat dan semoga harinya indah 💛",
    "✅ Check-in beres!\n\nTerima kasih ya, Ilham dan Nia. Senang dengar kabarnya — semoga sisa harinya hangat dan nyaman 😊",
    "✅ Lengkap semua!\n\nMakasih Ilham dan Nia sudah check-in. Semoga malam kalian menyenangkan dan penuh ketenangan 🌼",
    "✅ Sudah absen semua!\n\nTerima kasih banyak, Ilham dan Nia! Semoga sisa hari ini berjalan baik dan menyenangkan ya 💫",
    "✅ Sip, lengkap!\n\nMakasih ya Ilham dan Nia sudah kabari. Semoga malamnya enak dan hati tetap hangat 😊",
    "✅ Semua sudah check-in!\n\nTerima kasih, Ilham dan Nia. Senang semuanya sudah lengkap — selamat menikmati sisa hari ini!",
    "✅ Beres semua!\n\nMakasih banyak buat Ilham dan Nia. Semoga malam ini tenang, nyaman, dan menyenangkan 💛",
    "✅ Lengkap!\n\nTerima kasih Ilham dan Nia sudah check-in hari ini. Semoga sisa harinya manis dan menyenangkan ya 🌼",
    "✅ Sudah komplit!\n\nMakasih ya, Ilham dan Nia! Senang banget kalian sudah check-in. Semoga malamnya indah 💫",
    # Arabic
    "✅ تم تسجيل الحضور!\n\nشكرًا لكما، إلهام ونيا — سعدنا جدًا بردّكما. نتمنى لكما بقية يوم لطيفة!",
    "✅ اكتمل الحضور!\n\nشكرًا جزيلًا، إلهام ونيا! سعدنا بسماع أخباركما. نتمنى لكما أمسية جميلة 💛",
    "✅ تمّت المتابعة!\n\nشكرًا لكما، إلهام ونيا، على تسجيل الحضور. نتمنى لكما بقية يوم هادئة وممتعة 😊",
    "✅ الجميع حاضر!\n\nشكرًا إلهام ونيا! نقدّر تجاوبكما. نتمنى لكما أمسية دافئة وجميلة 🌼",
    "✅ اكتمل كل شيء!\n\nشكرًا من القلب، إلهام ونيا. سعدنا بتسجيل حضوركما — أتمنى لكما وقتًا ممتعًا 💫",
    "✅ تم الحضور!\n\nشكرًا لكما، إلهام ونيا. وجودكما يسعدنا دائمًا — نتمنى لكما بقية يوم رائعة!",
    "✅ اكتمل التسجيل!\n\nشكرًا جزيلاً إلهام ونيا! نتمنى لكما مساءً هادئًا وسعيدًا 😊",
    "✅ كل شيء تمام!\n\nشكرًا لكما، إلهام ونيا، على الرد السريع. أتمنى لكما بقية يوم مليئة بالراحة 💛",
    "✅ تم!\n\nشكرًا إلهام ونيا، سعدنا بتسجيل حضوركما اليوم. نتمنى لكما أمسية لطيفة وجميلة 🌼",
    "✅ الحضور مكتمل!\n\nشكرًا لكما، إلهام ونيا. ممتنون لكما — نتمنى لكما بقية يوم سعيدة 💫",
]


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


def daily_pick(options, today, purpose):
    """Pick one message variant deterministically for the given day."""
    return random.Random(f"{today}:{purpose}").choice(options)



class TaskError(Exception):
    """The message contains only a fixed diagnostic or a numeric HTTP status."""


class Rejected(TaskError):
    """Telegram explicitly rejected the operation."""


@dataclass
class Account:
    token: str
    chat: int
    participants: dict


def enabled(name):
    return os.getenv(name, "").strip().lower() in ENABLED


def log(message):
    _ql_log_print(f"[{dt.datetime.now(WIB):%H:%M:%S}] {message}", flush=True)


def account_rows():
    raw = os.getenv("HADIRIN_ACCOUNTS", "")
    if raw.strip():
        rows = []
        for line in raw.splitlines():
            if line.strip():
                fields, _, token = line.partition("|")
                rows.append((token.strip(), [field.strip() for field in fields.split(",")]))
        return rows
    if any(os.getenv(key) for key in LEGACY):
        return [(os.getenv(LEGACY[0], "").strip(), [os.getenv(key, "").strip() for key in LEGACY[1:]])]
    return []


def parse_account(token, fields):
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise TaskError("机器人令牌格式无效")
    if len(fields) not in (3, 4):
        raise TaskError("账号行应包含群编号和两位成员编号，可追加 Nia 的备用编号")
    try:
        chat, ilham, nia = map(int, fields[:3])
        alternate = int(fields[3] or 0) if len(fields) == 4 else 0
    except ValueError:
        raise TaskError("群编号和成员编号必须是整数") from None
    if not chat or ilham <= 0 or nia <= 0 or alternate < 0 or ilham in (nia, alternate):
        raise TaskError("群编号不可为零，两位成员的编号须为不同的正整数")
    participants = {ilham: PEOPLE[0], nia: PEOPLE[1]}
    if alternate:
        participants[alternate] = PEOPLE[1]
    return Account(token, chat, participants)


class DenyRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Telegram:
    def __init__(self, token):
        self.base = f"https://api.telegram.org/bot{token}/"
        self.http = urllib.request.build_opener(DenyRedirects())

    @staticmethod
    def read_response(stream):
        raw = stream.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise TaskError("Telegram 响应超过大小上限")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise TaskError("Telegram 响应格式无效")
        return data

    def call(self, method, fields):
        request = urllib.request.Request(
            self.base + method, data=urllib.parse.urlencode(fields).encode(), method="POST"
        )
        for attempt in range(4):
            try:
                with self.http.open(request, timeout=30) as response:
                    status = response.status
                    data = self.read_response(response)
            except urllib.error.HTTPError as error:
                status = error.code
                with error:
                    if not 400 <= status < 500 or status == 408:
                        raise TaskError(f"Telegram HTTP {status}，请求结果无法确认") from None
                    try:
                        data = self.read_response(error)
                    except (TaskError, OSError, ValueError, http.client.HTTPException, RecursionError):
                        data = {}
            except (OSError, ValueError, http.client.HTTPException, RecursionError):
                raise TaskError("Telegram 连接失败、超时或返回无效数据") from None

            code = data.get("error_code")
            if status == 429 or (data.get("ok") is False and code == 429):
                if attempt == 3:
                    raise Rejected("Telegram 限流，已用完重试次数")
                parameters = data.get("parameters")
                delay = parameters.get("retry_after", 5) if isinstance(parameters, dict) else 5
                if type(delay) is not int:
                    delay = 5
                log("⚠️ Telegram 限流，等待后重试")
                time.sleep(min(max(delay + 1, 1), 30))
                continue
            if 200 <= status < 300 and data.get("ok") is True and "result" in data:
                return data["result"]
            if 400 <= status < 500 or (
                data.get("ok") is False and type(code) is int and 400 <= code < 500 and code != 408
            ):
                safe_code = code if type(code) is int and 400 <= code < 500 else status
                raise Rejected(f"Telegram 拒绝请求（错误码 {safe_code}）")
            raise TaskError("Telegram 未确认业务成功")


class OfflineTelegram:
    """Exercise the same request and decision paths with fixed, local responses."""

    def __init__(self, account):
        self.account = account
        self.updates = []
        self.sent = []

    def call(self, method, fields):
        if method == "getUpdates":
            return self.updates
        if method == "sendMessage" and fields["chat_id"] == self.account.chat:
            self.sent.append(fields["text"])
            return {"message_id": len(self.sent), "chat": {"id": self.account.chat}}
        raise TaskError("离线模拟收到未知请求")


def new_day(now, offset):
    return {"date": now.date().isoformat(), "offset": offset, "replied": [], "last_sent": 0,
            "last_slot": -1, "thanked": False, "pending": None}


@contextmanager
def local_state(account):
    configured = os.getenv("HADIRIN_STATE_DIR")
    root = Path(configured).expanduser() if configured else (
        Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state") / "hadirin"
    )
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    bot_key = hashlib.sha256(account.token.encode()).hexdigest()
    state_key = hashlib.sha256(f"{bot_key}|{account.chat}".encode()).hexdigest()
    state_path = root / f"{state_key}.json"
    with (root / f"{bot_key}.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise TaskError("同一机器人已有任务运行") from None
        try:
            with state_path.open(encoding="utf-8") as source:
                state = json.load(source)
        except FileNotFoundError:
            state = None
        except ValueError:
            raise TaskError("本地状态无效，已停止该账号") from None
        if state is not None:
            validate_state(state)
        yield state, lambda value: write_state(state_path, value)


def validate_state(state):
    if not isinstance(state, dict):
        raise TaskError("本地状态无效，已停止该账号")
    pending = state.get("pending")
    if (
        not isinstance(state.get("date"), str)
        or type(state.get("offset")) is not int or state["offset"] < 0
        or not isinstance(state.get("replied"), list)
        or any(name not in PEOPLE for name in state["replied"])
        or type(state.get("last_slot")) is not int
        or type(state.get("thanked")) is not bool
        or pending is not None and (
            not isinstance(pending, dict) or pending.get("action") not in ("reminder", "thanks")
            or type(pending.get("slot")) is not int
        )
    ):
        raise TaskError("本地状态无效，已停止该账号")


def write_state(path, state):
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as target:
            temp_path = Path(target.name)
            json.dump(state, target, ensure_ascii=False, allow_nan=False)
            target.flush()
            os.fsync(target.fileno())
        temp_path.replace(path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def public_identity(user, account):
    first, last = user.get("first_name"), user.get("last_name")
    name = " ".join(part for part in (first, last) if isinstance(part, str) and part)
    for value in (user.get("username"), name):
        if (
            isinstance(value, str) and value and value.isprintable()
            and account.token not in value
            and not re.search(r"\d+:[A-Za-z0-9_-]+|(?<!\w)\+?(?:\d[ ().-]*){7,}(?!\w)", value)
        ):
            return value
    return ""


def collect_replies(api, account, state, now, save, show_identities):
    day_start = dt.datetime.combine(now.date(), START, tzinfo=WIB).timestamp()
    update_count = 0
    for _ in range(10):
        offset = state["offset"]
        updates = api.call("getUpdates", {"offset": offset})
        if not isinstance(updates, list) or len(updates) > 100:
            raise TaskError("Telegram 更新列表格式无效")
        for item in updates:
            if not isinstance(item, dict) or type(item.get("update_id")) is not int or item["update_id"] < offset:
                raise TaskError("Telegram 更新编号无效")
            message = item.get("message") or item.get("edited_message")
            if message is None:
                continue
            if not isinstance(message, dict) or not isinstance(message.get("chat"), dict):
                raise TaskError("Telegram 群消息格式无效")
            if message["chat"].get("id") != account.chat:
                continue
            sender = message.get("from")
            if sender is None:
                continue  # Telegram also supports messages from anonymous group admins.
            if not isinstance(sender, dict) or type(sender.get("id")) is not int or type(message.get("date")) is not int:
                raise TaskError("Telegram 回复信息格式无效")
            name = account.participants.get(sender["id"])
            if sender.get("is_bot") or not name or message["date"] < day_start or name in state["replied"]:
                continue
            state["replied"].append(name)
            identity = public_identity(sender, account) if show_identities else ""
            log(f"✅ 已确认 {name} 回复" + (f"（{identity}）" if identity else ""))
        if updates:
            state["offset"] = max(item["update_id"] for item in updates) + 1
            save(state)  # Save replies before advancing Telegram's acknowledged offset.
            update_count += len(updates)
        if len(updates) < 100:
            return update_count
    raise TaskError("Telegram 仍有待处理更新，本轮暂缓发送")


def attendance_message(state, action, first_run, missing, multilingual):
    if action == "thanks":
        if multilingual:
            return daily_pick(THANK_YOU_MESSAGES, state["date"], "thanks")
        return "✅ Both check-ins confirmed.\nThank you, Ilham and Nia — have a productive day."
    who = ", ".join(missing)
    if multilingual:
        options, purpose = (FIRST_REMINDERS, "first") if first_run else (FOLLOWUP_REMINDERS, "followup")
        return daily_pick(options, state["date"], purpose).format(who=who)
    if first_run:
        return f"⏰ Attendance reminder 16:30 WIB\n\nHave you checked in today, {who}?\nReply in the group ✅"
    return f"⏰ Attendance reminder\n\nStill no reply from: {who}.\nHave you checked in? Reply in the group ✅"


def send_attendance(api, account, state, now, first_run, force, save, show_identities, multilingual):
    missing = [name for name in PEOPLE if name not in state["replied"]]
    slot = int(now.timestamp() // SLOT_SECONDS)
    saved = state.get("pending")
    if saved and (saved["action"] == "thanks" or saved["slot"] >= slot):
        raise TaskError("上次群消息结果无法确认，本轮暂缓重发")
    if not missing:
        if state["thanked"]:
            return "alreadyComplete", "两位成员已回复，已发送过致谢", False
        action = "thanks"
    elif slot <= state["last_slot"] and not force:
        return "alreadyComplete", "当前半小时时段已发送提醒", False
    else:
        action = "reminder"

    message = attendance_message(state, action, first_run, missing, multilingual)
    state["pending"] = {"action": action, "slot": slot}
    save(state)
    try:
        result = api.call("sendMessage", {"chat_id": account.chat, "text": message})
    except Rejected:
        state["pending"] = None
        save(state)
        raise
    if (
        not isinstance(result, dict) or type(result.get("message_id")) is not int
        or result["message_id"] <= 0 or not isinstance(result.get("chat"), dict)
        or result["chat"].get("id") != account.chat
    ):
        raise TaskError("Telegram 未确认群消息送达")
    state["pending"] = None
    state["last_sent"] = now.timestamp()
    state["last_slot"] = slot
    if action == "thanks":
        state["thanked"] = True
    save(state)
    sender = result.get("from")
    identity = public_identity(sender, account) if show_identities and isinstance(sender, dict) else ""
    detail = "群内致谢已确认" if action == "thanks" else f"群内提醒已确认（待回复 {len(missing)} 人）"
    if identity:
        log(f"✅ 发送身份 {identity}")
    return "success", detail, True


def stage(results, number, operation, simulated=False):
    started = time.monotonic()
    name = TASKS[number - 1]
    log(f"阶段 {number}/{len(TASKS)} · {'模拟' if simulated else ''}{name}")
    try:
        status, detail = operation()
    except (TaskError, OSError) as error:
        status = "failure"
        detail = str(error) if isinstance(error, TaskError) else "本地状态读取或写入失败"
    results[name] = (status, detail)
    log(f"{ICONS[status]} {detail}（{time.monotonic() - started:.2f} 秒）")
    return status != "failure"


def compatibility_line(now, state, sent, dry_run):
    missing = [name for name in PEOPLE if name not in state["replied"]]
    print(f"{now:%Y-%m-%d %H:%M WIB} | replied: {state['replied'] or '-'} | "
          f"pending: {missing or '-'} | thanked: {state['thanked']} | "
          f"slot: {int(now.timestamp() // SLOT_SECONDS)} | sent: {sent} | dry_run: {dry_run}")


def dry_account(account, results, now, multilingual):
    simulated = dt.datetime.combine(now.date(), START, tzinfo=WIB)
    state = new_day(simulated, 0)
    api = OfflineTelegram(account)
    api.updates = [{"update_id": 0, "message": {
        "chat": {"id": account.chat}, "date": int(simulated.timestamp()),
        "from": {"id": next(iter(account.participants))},
    }}]

    def poll():
        collect_replies(api, account, state, simulated, lambda value: None, False)
        if state["replied"] != [PEOPLE[0]] or state["offset"] != 1:
            raise TaskError("离线回复识别验证失败")
        return "success", "离线回复识别与游标更新通过"

    def send():
        def save(value):
            pass

        def simulate(at, first_run=False):
            status, _, _ = send_attendance(api, account, state, at, first_run, False, save, False, multilingual)
            return status

        first = simulate(simulated, first_run=True)
        repeated = simulate(simulated)
        next_slot = simulated + dt.timedelta(seconds=SLOT_SECONDS)
        escalation = simulate(next_slot)
        api.updates = [{"update_id": 1, "edited_message": {
            "chat": {"id": account.chat}, "date": int(simulated.timestamp()),
            "from": {"id": next(reversed(account.participants))},
        }}]
        collect_replies(api, account, state, simulated, save, False)
        thanks = simulate(next_slot)
        repeated_thanks = simulate(next_slot)
        if (
            (first, repeated, escalation, thanks, repeated_thanks)
            != ("success", "alreadyComplete", "success", "success", "alreadyComplete")
            or len(api.sent) != 3 or not state["thanked"]
        ):
            raise TaskError("离线提醒、致谢或去重验证失败")
        if multilingual:
            for actual, variants in zip(api.sent, (FIRST_REMINDERS, FOLLOWUP_REMINDERS, THANK_YOU_MESSAGES)):
                if actual not in [variant.format(who="Nia") for variant in variants]:
                    raise TaskError("离线多语种文案验证失败")
        elif "today, Nia?" not in api.sent[0] or "Still no reply from: Nia." not in api.sent[1]:
            raise TaskError("离线原有提醒文案验证失败")
        return "success", "离线首轮提醒、后续提醒、致谢与去重验证通过"

    if stage(results, 1, poll, simulated=True):
        stage(results, 2, send, simulated=True)
    else:
        stage(results, 2, lambda: ("skipped", "回复阶段失败"), simulated=True)
    compatibility_line(now, new_day(now, 0), False, True)


def live_account(account, results, now, force, multilingual):
    with local_state(account) as (saved, save):
        first_run = saved is None or saved["date"] != now.date().isoformat()
        state = new_day(now, saved["offset"] if saved else 0) if first_run else saved
        api = Telegram(account.token)
        sent = False

        def poll():
            count = collect_replies(api, account, state, now, save, True)
            save(state)
            return "success", f"已核验 Telegram 更新 {count} 条，已确认回复 {len(state['replied'])} 人"

        def send():
            nonlocal sent
            if not force and dt.datetime.now(WIB).time() >= END:
                return "skipped", "已超过本日考勤时段"
            if not notification_enabled():
                return "skipped", "通知已关闭，未发送群提醒或致谢"
            status, detail, sent = send_attendance(api, account, state, now, first_run, force, save, True, multilingual)
            return status, detail

        if stage(results, 1, poll):
            stage(results, 2, send)
        else:
            stage(results, 2, lambda: ("skipped", "回复阶段失败"))
        compatibility_line(now, state, sent, False)


def notification_enabled():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in DISABLED:
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in ENABLED
    script = Path(__file__).absolute()
    identities = {CATALOG_ID, RELEASE_FILENAME, Path(RELEASE_FILENAME).stem, f"scripts/{RELEASE_FILENAME}",
                  script.name, script.stem}
    for parent in script.parents:
        if parent.name == "scripts":
            identities.add(script.relative_to(parent).as_posix())
            identities.add(script.relative_to(parent.parent).as_posix())
            break
    return any(fnmatch.fnmatchcase(identity.lower(), selector)
               for selector in re.split(r"[,;\s]+", selection.lower()) if selector
               for identity in identities)


PY_NOTIFY = """
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
path = sys.argv[2]
if path:
    spec = importlib.util.spec_from_file_location('notify', path)
    notify = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(Path(path).parent))
    spec.loader.exec_module(notify)
else:
    if importlib.util.find_spec('notify') is None:
        sys.exit(75)
    import notify
if not callable(getattr(notify, 'send', None)):
    sys.exit(75)
sys.exit(1 if notify.send(*json.load(sys.stdin)) is False else 0)
"""

JS_NOTIFY = """
const fs = require('fs');
const notify = require(process.argv[1]);
if (typeof notify.sendNotify !== 'function') process.exit(75);
const [title, body] = JSON.parse(fs.readFileSync(0, 'utf8'));
Promise.resolve(notify.sendNotify(title, body)).then(result => {
  if (result === false) process.exitCode = 1;
}, () => { process.exitCode = 1; });
"""


def notification_body(summary):
    lines = [f"账号总数 {summary['accounts']}，成功 {summary['succeeded']}，"
             f"失败 {summary['failed']}，跳过 {summary['skippedAccounts']}。"]
    for name, counts in summary["task_details"].items():
        lines.append(f"{name}｜成功 {counts['success']}，已完成 {counts['already_complete']}，"
                     f"跳过 {counts['skipped']}，失败 {counts['failed']}。")
    if summary["configurationErrors"]:
        lines.append(f"配置错误 {summary['configurationErrors']} 项。")
    for account in summary["account_results"]:
        details = "；".join(f"{name}：{result['detail']}" for name, result in account["tasks"].items())
        lines.append(f"账号 {account['index']}｜{details}。")
    return "\n".join(lines)


def panel_api_notify(body):
    """Return None only when the panel does not provide systemNotify."""
    with open(os.devnull, "w") as sink, redirect_stdout(sink), redirect_stderr(sink):
        try:
            api = QLAPI  # The panel may inject its API into the script runtime.
        except NameError:
            try:
                api = importlib.import_module("QLAPI")
            except ModuleNotFoundError as error:
                if error.name == "QLAPI":
                    return None
                raise
        send = getattr(api, "systemNotify", None)
        if not callable(send):
            return None

        args = (TITLE, body)
        try:
            signature = inspect.signature(send)
        except (TypeError, ValueError):
            pass
        else:
            try:
                signature.bind(*args)
            except TypeError:
                args = ({"title": TITLE, "content": body},)
        result = send(*args)
        if inspect.isawaitable(result):
            async def wait_for_delivery():
                return await asyncio.wait_for(result, timeout=30)

            result = asyncio.run(wait_for_delivery())
    return "通知失败" if result is False else "调用完成"


def notify(body, dry_run):
    if not notification_enabled():
        return "已关闭"
    if dry_run:
        log(f"⏭️ 通知预演 · {body}")
        return "已预演"
    panel_status = panel_api_notify(body)
    if panel_status is not None:
        return panel_status
    custom = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    directories = ([Path(custom).expanduser()] if custom else []) + [
        Path("/ql/data/scripts"), Path("/ql/scripts")
    ]
    payload = json.dumps([TITLE, body], ensure_ascii=False).encode()
    env = {key: value for key, value in os.environ.items() if key not in ACCOUNT_SECRETS}
    script_dir = str(Path(__file__).resolve().parent)
    commands = [[sys.executable, "-B", "-c", PY_NOTIFY, script_dir, ""]]
    for directory in directories:
        path = directory / "notify.py"
        if path.is_file():
            commands.append([sys.executable, "-B", "-c", PY_NOTIFY, script_dir, str(path.resolve())])
    for directory in directories:
        path = directory / "sendNotify.js"
        if path.is_file():
            commands.append(["node", "-e", JS_NOTIFY, str(path.resolve())])
    for command in commands:
        try:
            result = subprocess.run(command, input=payload, env=env, timeout=30,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            continue
        except subprocess.TimeoutExpired:
            return "通知超时"
        if result.returncode != 75:
            return "调用完成" if result.returncode == 0 else "通知失败"
    return "未找到青龙通知组件"


def counters_line(counts):
    return (f"子任务 {sum(counts.values())}，成功 {counts['success']}，已完成 {counts['alreadyComplete']}，"
            f"跳过 {counts['skipped']}，失败 {counts['failure']}")


def main():
    start = dt.datetime.now(WIB)
    clock = time.monotonic()
    dry_run = enabled("HADIRIN_DRY_RUN") or enabled("DRY_RUN")
    force = enabled("FORCE")
    style = os.getenv("HADIRIN_MESSAGE_STYLE", "classic").strip().lower() or "classic"
    scheduled_skip = not dry_run and not force and (start.weekday() >= 5 or not START <= start.time() < END)
    totals = Counter({key: 0 for key in ICONS})
    task_details = {name: dict.fromkeys(SUMMARY_KEYS.values(), 0) for name in TASKS}
    account_results = []
    passed = failed = skipped = configuration_errors = 0
    print(f"========== {TITLE} ==========")
    log(f"🕒 开始时间 {start:%Y-%m-%d %H:%M:%S} WIB")
    configured_at = time.monotonic()
    log("阶段 0 · 读取账号配置")
    rows = account_rows()
    tokens = Counter(token for token, _ in rows if token)
    log(f"运行模式：{'离线预演' if dry_run else '强制实跑' if force else '定时实跑'}｜账号数 {len(rows)}")
    if not rows and not scheduled_skip:
        configuration_errors += 1
        log(f"❌ 配置错误：请设置 HADIRIN_ACCOUNTS（{time.monotonic() - configured_at:.2f} 秒）")
    else:
        log(f"✅ 账号配置读取完成（{time.monotonic() - configured_at:.2f} 秒）")
    if scheduled_skip:
        log("⏭️ 当前不在雅加达工作日考勤时段")

    _ql_human_log.account_plan(rows)
    for index, (token, fields) in enumerate(rows, start=1):
        account_started = time.monotonic()
        results = {}
        log(f"账号 {index}/{len(rows)}")
        if scheduled_skip:
            stage(results, 1, lambda: ("skipped", "当前不在考勤时段"))
            stage(results, 2, lambda: ("skipped", "本轮无需发送群消息"))
            compatibility_line(start, new_day(start, 0), False, False)
        else:
            try:
                account = parse_account(token, fields)
                if tokens[token] > 1:
                    raise TaskError("账号配置重复使用同一机器人令牌")
                if style not in ("classic", "multilingual"):
                    raise TaskError("HADIRIN_MESSAGE_STYLE 仅支持 classic 或 multilingual")
            except TaskError as error:
                configuration_errors += 1
                stage(results, 1, lambda: ("failure", f"配置错误：{error}"))
                stage(results, 2, lambda: ("skipped", "账号配置无效"))
            else:
                try:
                    if dry_run:
                        dry_account(account, results, start, style == "multilingual")
                    else:
                        live_account(account, results, start, force, style == "multilingual")
                except Exception as error:
                    detail = str(error) if isinstance(error, TaskError) else "考勤处理异常，无法确认结果"
                    if TASKS[0] not in results:
                        stage(results, 1, lambda: ("failure", detail))
                        stage(results, 2, lambda: ("skipped", "无法准备或核验考勤状态"))
                    else:
                        stage(results, 2, lambda: ("failure", detail))
        counts = Counter(status for status, _ in results.values())
        account_tasks = {}
        for name, (outcome, detail) in results.items():
            key = SUMMARY_KEYS[outcome]
            task_details[name][key] += 1
            account_tasks[name] = {"status": key, "detail": detail}
        account_results.append({"index": index, "tasks": account_tasks})
        totals.update(counts)
        if counts["failure"]:
            failed += 1
        elif counts["skipped"] == 2:
            skipped += 1
        else:
            passed += 1
        log(f"账号 {index} 统计｜{counters_line(counts)}｜耗时 {time.monotonic() - account_started:.2f} 秒")

    exit_code = 1 if failed or configuration_errors else 0
    if scheduled_skip:
        status = "skipped"
    elif configuration_errors and configuration_errors == max(len(rows), 1):
        status = "configuration-error"
    elif failed:
        status = "partial-failure" if passed else "failure"
    else:
        status = "dry-run" if dry_run else "success"
    summary = {
        "status": status, "mode": "dry-run" if dry_run else "live", "accounts": len(rows),
        "succeeded": passed, "failed": failed, "skippedAccounts": skipped,
        "configurationErrors": configuration_errors, "tasks": dict(totals), "exitCode": exit_code,
        "task_details": task_details, "account_results": account_results,
        "startedAt": start.isoformat(timespec="seconds"),
    }
    body = notification_body(summary)
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        summary["notification"] = "无需通知" if scheduled_skip else notify((body + "\n" + _ql_run_footer), dry_run)
    except Exception:
        summary["notification"] = "通知失败"
    finish = dt.datetime.now(WIB)
    summary["finishedAt"] = finish.isoformat(timespec="seconds")
    summary["durationSeconds"] = round(time.monotonic() - clock, 3)
    _ql_log_print("----------------------------------------")
    log(f"任务统计｜账号 {len(rows)}，成功 {passed}，失败 {failed}，跳过 {skipped}｜{counters_line(totals)}")
    log(f"结束时间 {finish:%Y-%m-%d %H:%M:%S} WIB｜总耗时 {summary['durationSeconds']:.2f} 秒｜通知 {summary['notification']}")
    labels = {"dry-run": "离线预演通过", "success": "实跑成功：已核验 Telegram 业务结果",
              "partial-failure": "部分账号失败", "failure": "任务失败",
              "configuration-error": "配置错误", "skipped": "时段外跳过"}
    log(f"最终状态：{labels[status]}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
