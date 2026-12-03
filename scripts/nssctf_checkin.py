#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: NSSCTF 签到
# cron: 8 8 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 登录,签到,查询硬币
#
# 来源：wenject/nssctf_checkin nssctf_checkin.py（MIT）
# https://github.com/wenject/nssctf_checkin
# 提交：71a7b7d5b6ccf1d9902e70d6308ded3e0bbc93d8
# 硬币查询与表单登录来源：Marven11/NSSCTFAutoLogin main.py（MIT）
# https://github.com/Marven11/NSSCTFAutoLogin
# 提交：80809b70095b2d4ada61a74d2919ad81bf372dd0
#
# MIT License
#
# Copyright (c) wenject / nssctf_checkin contributors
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
"""每天登录 NSSCTF、签到并查询硬币余额。仅依赖 Python 3 标准库。

在 https://www.nssctf.cn/ 注册或登录后，把账号与密码写入青龙变量
NSSCTF_ACCOUNTS。每个非空非注释行一个账号，格式为 邮箱或用户名|密码。
仅在第一个竖线分割，密码可含竖线。未设置账号列表时可用单账号别名
NSSCTF_USER/NSSCTF_PASS，其次为 NSSCTF_USERNAME/NSSCTF_PASSWORD。
NSSCTF_TIMEOUT 默认为 15 秒，可设置为 5 到 60 秒。
NSSCTF_DRY_RUN=1 只检查本地配置，不访问接口或通知适配器。
"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
import contextlib
import fnmatch
import http.cookiejar
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


_QL_LOG_TITLE = 'NSSCTF 签到'
_QL_LOG_MODE_VARS = ('NSSCTF_DRY_RUN',)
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



TITLE = "NSSCTF 签到"
CATALOG_ID = "c604755589e5c490"
SOURCE_CATALOG_ID = "13284d0dbe0aac03"
HOST = "www.nssctf.cn"
ORIGIN = f"https://{HOST}"
LOGIN_URL = f"{ORIGIN}/api/user/login/"
CLOCKIN_URL = f"{ORIGIN}/api/user/clockin/"
BALANCE_URL = f"{ORIGIN}/api/user/info/opt/setting/"
DEFAULT_TIMEOUT = 15
MAX_BYTES = 1024 * 1024
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ACCOUNT_ENV = "NSSCTF_ACCOUNTS"
LEGACY_ACCOUNTS = (
    ("NSSCTF_USER", "NSSCTF_PASS"),
    ("NSSCTF_USERNAME", "NSSCTF_PASSWORD"),
)
TASK_NAMES = ("登录", "签到", "查询硬币")
STAGE_NAMES = ("参数检查", "登录", "执行签到", "查询硬币")
STATE_LABELS = {
    "success": ("✅", "成功"),
    "already_complete": ("☑️", "已完成"),
    "skipped": ("⏭️", "跳过"),
    "failed": ("❌", "失败"),
}
LEGACY_STATES = {
    "success": "success",
    "already_complete": "alreadyComplete",
    "skipped": "skipped",
    "failed": "failure",
}
ALREADY_HINTS = (
    "已签到", "重复签到", "已经签到", "今日已签", "签过到",
    "already checked in", "already signed",
)
IDENTITY_KEYS = (
    "username", "userName", "nickname", "nickName", "nick", "display_name",
    "displayName", "name", "id", "uid", "userId", "user_id",
)
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
MOBILE_UA = (
    "Mozilla/5.0 (Linux; Android 10; Pixel 3) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/87.0.4280.141 Mobile Safari/537.36"
)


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


class SafeError(Exception):
    """错误内容仅使用固定说明或 HTTP 状态码。"""


def clock() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def log(text: str) -> None:
    _ql_log_print(f"[{time.strftime('%H:%M:%S')}] {text}", flush=True)


def resolve_timeout() -> float:
    raw = os.getenv("NSSCTF_TIMEOUT", "").strip()
    try:
        value = float(raw) if raw else float(DEFAULT_TIMEOUT)
    except ValueError:
        raise SafeError("NSSCTF_TIMEOUT 须为数字秒数") from None
    if not 5 <= value <= 60:
        raise SafeError("NSSCTF_TIMEOUT 须在 5 到 60 秒之间")
    return value


def account_rows():
    raw = os.getenv(ACCOUNT_ENV, "")
    if raw.strip():
        return [line for line in raw.split("\n")
                if line.strip() and not line.lstrip().startswith("#")]
    for user_key, pass_key in LEGACY_ACCOUNTS:
        user = os.getenv(user_key, "").strip()
        password = os.getenv(pass_key, "")
        if user or password:
            return [(user, password)]
    return []


def parse_account_line(line) -> tuple[str, str]:
    if isinstance(line, tuple):
        username, password = line
        separator = "|"
    else:
        if line.endswith("\r"):
            line = line[:-1]
        username, separator, password = line.partition("|")
    username = username.strip()
    if not separator or not username or not password.strip():
        raise SafeError("需要填写邮箱或用户名与密码，格式为 邮箱或用户名|密码")
    if any(ord(character) < 32 for character in username + password):
        raise SafeError("账号行含控制字符")
    return username, password


def is_already_signed(payload) -> bool:
    if not isinstance(payload, dict):
        return False
    for key in ("message", "msg", "error", "detail", "Message", "data"):
        message = payload.get(key)
        if isinstance(message, str) and any(hint in message.lower() for hint in ALREADY_HINTS):
            return True
    return False


def private_value(text, protected) -> bool:
    return (text in protected
            or any(len(secret) >= 6 and secret in text for secret in protected))


def response_identities(payload, protected) -> list[str]:
    if not isinstance(payload, dict):
        return []
    data = payload.get("data")
    mappings = []
    if isinstance(data, dict):
        mappings.append(data)
        mappings.extend(data.get(key) for key in ("user", "userInfo", "profile", "account"))
    mappings.append(payload)
    identities = []
    for mapping in mappings:
        if not isinstance(mapping, dict):
            continue
        for key in IDENTITY_KEYS:
            value = mapping.get(key)
            if type(value) not in (str, int, float):
                continue
            identity = str(value)
            if not identity.strip() or private_value(identity, protected):
                continue
            if re.search(r"(?<!\d)1[3-9]\d(?:[ -]?\d){8}(?!\d)", identity) or re.search(
                r"(?<!\w)\+\d(?:[ ().-]*\d){6,14}(?!\d)", identity
            ):
                continue
            identity = re.sub(
                r"[\x00-\x1f\x7f-\x9f\ud800-\udfff\u2028\u2029]",
                lambda match: f"\\u{ord(match[0]):04x}",
                identity,
            )
            if identity not in identities:
                identities.append(identity)
    return identities


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class NssctfClient:
    def __init__(self, timeout: float) -> None:
        self.timeout = timeout
        self.jar = http.cookiejar.CookieJar()
        self.form_login = False
        self.protected = set()
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPCookieProcessor(self.jar),
            NoRedirect(),
        )

    def request_json(self, url: str, method: str, body=None):
        headers = {
            "User-Agent": MOBILE_UA if self.form_login else UA,
            "Accept": "application/json, text/plain, */*",
            "Referer": f"{ORIGIN}/user/login",
            "Origin": ORIGIN,
        }
        if not self.form_login:
            headers["Content-Type"] = "application/json"
        elif body is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            try:
                response = self.opener.open(request, timeout=self.timeout)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                status = response.code
                if 300 <= status < 400:
                    raise SafeError(f"拒绝接口重定向（HTTP {status}）")
                if status in (401, 403) or (status == 415 and url == LOGIN_URL):
                    return status, None
                raw = response.read(MAX_BYTES + 1)
        except (OSError, urllib.error.URLError):
            raise SafeError("网络连接失败或请求超时") from None
        if len(raw) > MAX_BYTES:
            raise SafeError("响应超过大小限制")
        if not raw:
            return status, None
        try:
            return status, json.loads(raw)
        except (ValueError, RecursionError):
            if status != 200:
                raise SafeError(f"请求失败（HTTP {status}，响应不是合法 JSON）") from None
            raise SafeError("响应不是合法 JSON") from None

    def session_cookies(self) -> dict[str, str]:
        request = urllib.request.Request(CLOCKIN_URL)
        self.jar.add_cookie_header(request)
        cookies = {}
        for field in request.get_header("Cookie", "").split(";"):
            name, _, value = field.strip().partition("=")
            if value and not name.startswith("$"):
                cookies[name] = value
        return cookies

    def set_token(self, token: str) -> None:
        self.jar.set_cookie(http.cookiejar.Cookie(
            version=0, name="token", value=token, port=None, port_specified=False,
            domain=HOST, domain_specified=False, domain_initial_dot=False,
            path="/api/user/", path_specified=True, secure=True,
            expires=None, discard=True, comment=None, comment_url=None, rest={},
        ))

    def identities(self, payload) -> list[str]:
        return response_identities(payload, self.protected_values())

    def protected_values(self):
        return self.protected | {cookie.value for cookie in self.jar if cookie.value}

    def login(self, username: str, password: str):
        self.protected.add(password)
        credentials = {"username": username, "password": password}
        body = json.dumps({**credentials, "remember": "1"}, ensure_ascii=False).encode("utf-8")
        status, payload = self.request_json(LOGIN_URL, "POST", body)
        if status == 415:
            # 明确拒绝 JSON 请求格式时才尝试上游表单，避免重复提交登录。
            self.form_login = True
            self.jar.clear()
            body = urllib.parse.urlencode(credentials).encode("utf-8")
            status, payload = self.request_json(LOGIN_URL, "POST", body)
        if status in (401, 403):
            raise SafeError("登录凭据无效")
        self.require_success(status, payload, "登录")
        data = payload.get("data")
        token = data.get("token") if isinstance(data, dict) else None
        if isinstance(token, str) and token:
            self.protected.add(token)
            valid_token = re.fullmatch(r"[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]+", token)
            if valid_token and "token" not in self.session_cookies():
                self.set_token(token)
        if not self.session_cookies():
            raise SafeError("登录未返回可用会话")
        return "success", "登录成功（业务 code=200）", payload

    def clockin(self):
        status, payload = self.request_json(CLOCKIN_URL, "POST", None if self.form_login else b"{}")
        if status in (401, 403):
            raise SafeError("签到凭据无效或会话已过期")
        if status == 200 and isinstance(payload, dict) and payload.get("code") == 200:
            detail = "签到成功（业务 code=200）"
            days = payload.get("data")
            if type(days) is int and days >= 0 or isinstance(days, str) and re.fullmatch(r"\d+", days):
                if not private_value(str(days), self.protected_values()):
                    detail += f"，连续签到 {days} 天"
            return "success", detail, payload
        if status == 404 or is_already_signed(payload):
            return "already_complete", "今日已签到，无需重复签到", payload
        self.require_success(status, payload, "签到")

    def balance(self):
        status, payload = self.request_json(BALANCE_URL, "GET")
        self.require_success(status, payload, "硬币查询")
        data = payload.get("data")
        coin = data.get("coin") if isinstance(data, dict) else None
        if not (type(coin) is int or isinstance(coin, str) and re.fullmatch(r"\d+", coin)):
            raise SafeError("硬币查询未返回有效 coin")
        if private_value(str(coin), self.protected_values()):
            return "success", "硬币余额已验证，数值因匹配敏感信息省略", payload
        return "success", f"硬币余额：{coin}", payload, coin

    @staticmethod
    def require_success(status, payload, action):
        if status != 200:
            raise SafeError(f"{action}请求失败（HTTP {status}）")
        if not isinstance(payload, dict) or payload.get("code") != 200:
            raise SafeError(f"{action}业务未确认成功（要求 code=200）")


class AccountRunner:
    def __init__(self, number: int) -> None:
        self.number = number
        self.started = time.monotonic()
        self.stages = []
        self.tasks = {}
        self.status = "failure"
        self.client = None

    def stage(self, index, operation):
        started = time.monotonic()
        name = STAGE_NAMES[index]
        log(f"账号 {self.number} · 阶段 {index + 1} {name}：开始")
        identities = []
        coin = None
        try:
            state, detail, payload, *values = operation()
            if self.client is not None and isinstance(payload, dict):
                identities = self.client.identities(payload)
            if values:
                coin = values[0]
        except SafeError as error:
            state, detail = "failed", str(error)
        except Exception:
            state, detail = "failed", "内部处理失败，已隐藏异常详情"
        self.stages.append(state)
        if index:
            result = {"state": state, "detail": detail}
            if coin is not None:
                result["coin"] = coin
            self.tasks[TASK_NAMES[index - 1]] = result
        icon, _ = STATE_LABELS[state]
        log(f"账号 {self.number} · 阶段 {index + 1} {name}：{icon} {detail}"
            f"（{time.monotonic() - started:.2f}秒）")
        for identity in identities:
            log(f"账号 {self.number} · 公开身份：{identity}")
        if coin is not None:
            _ql_log_print(coin, flush=True)  # 保留上游的独立数字输出。
        return state

    def skip(self, index, reason):
        self.stage(index, lambda: ("skipped", reason, None))

    def run(self, line, timeout, dry_run):
        credentials = None

        def check_parameters():
            nonlocal credentials
            credentials = parse_account_line(line)
            return "success", "账号密码本地格式检查通过", None

        self.stage(0, check_parameters)
        if credentials is None:
            for index in range(1, 4):
                self.skip(index, "账号格式错误")
        elif dry_run:
            for index in range(1, 4):
                self.skip(index, "断网预演：不请求接口")
            self.status = "dry-run"
            log(f"账号 {self.number}：断网预演通过")
        else:
            def login():
                self.client = NssctfClient(timeout)
                return self.client.login(*credentials)

            logged_in = self.stage(1, login) == "success"
            if logged_in:
                signin_state = self.stage(2, self.client.clockin)
                balance_state = self.stage(3, self.client.balance)
                if signin_state != "failed" and balance_state == "success":
                    self.status = "alreadyComplete" if signin_state == "already_complete" else "success"
            else:
                self.skip(2, "登录失败")
                self.skip(3, "登录失败")
        counts = {state: self.stages.count(state) for state in STATE_LABELS}
        log(f"账号 {self.number} 统计：总任务 {len(self.stages)}，{counts_text(counts)}，"
            f"耗时 {time.monotonic() - self.started:.2f}秒，状态 {self.status}")


def counts_text(counts):
    return "，".join(f"{label} {counts[state]}" for state, (_, label) in STATE_LABELS.items())


def notification_enabled() -> bool:
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower() or "auto"
    if switch in FALSE_VALUES:
        return False
    if switch not in TRUE_VALUES | {"auto"}:
        log("通知：⚠️ QINGLONG_NOTIFY 配置无效")
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in TRUE_VALUES
    script = Path(__file__).resolve()
    identities = {
        CATALOG_ID, SOURCE_CATALOG_ID, script.name, "nssctf_checkin.py",
        "candidate.py", "scripts/nssctf_checkin.py", "nssctf_checkin",
        "scripts/task_13284d0d.py", "task_13284d0d.py",
    }
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            identities.add(script.relative_to(root).as_posix())
        except ValueError:
            continue
    selectors = re.split(r"[,;\s]+", selection.lower())
    return any(fnmatch.fnmatchcase(identity.lower(), selector)
               for selector in selectors if selector for identity in identities)


PY_NOTIFY_RUNNER = r"""
import asyncio
import importlib
import importlib.util
import inspect
import json
import sys

input_data = json.load(sys.stdin)
sys.path.insert(0, input_data["directory"])
try:
    if input_data["path"] is None:
        module = importlib.import_module("notify")
    else:
        spec = importlib.util.spec_from_file_location("qinglong_notify_adapter", input_data["path"])
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    sender = getattr(module, "send", None)
except BaseException:
    sys.exit(3)
if not callable(sender):
    sys.exit(3)

async def wait_result(result):
    return await asyncio.wait_for(result, timeout=12)

try:
    result = sender(input_data["title"], input_data["body"])
    if inspect.isawaitable(result):
        result = asyncio.run(wait_result(result))
except BaseException:
    sys.exit(1)
sys.exit(1 if result is False else 0)
"""

JS_NOTIFY_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let adapter;
try { adapter = require(input.path); } catch { process.exit(3); }
if (typeof adapter.sendNotify !== 'function') process.exit(3);
Promise.resolve().then(() => adapter.sendNotify(input.title, input.body))
  .then(result => process.exit(result === false ? 1 : 0))
  .catch(() => process.exit(1));
"""


async def wait_notification(result):
    return await asyncio.wait_for(result, timeout=15)


def send_qlapi(sender, body):
    message = {"title": TITLE, "content": body}
    args = (message,)
    try:
        inspect.signature(sender).bind(TITLE, body)
    except (TypeError, ValueError):
        pass
    else:
        args = (TITLE, body)
    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        result = sender(*args)
        if inspect.isawaitable(result):
            result = asyncio.run(wait_notification(result))
    return result is not False


def send_adapter(body):
    paths = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    directory = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if directory:
        paths.insert(0, Path(directory).expanduser().resolve())
    paths = list(dict.fromkeys(paths))
    python = [sys.executable, "-c", PY_NOTIFY_RUNNER]
    adapters = [(python, None)]
    adapters.extend((python, path / "notify.py") for path in paths if (path / "notify.py").is_file())
    node = shutil.which("node")
    if node:
        javascript = [node, "-e", JS_NOTIFY_RUNNER]
        adapters.extend((javascript, path / "sendNotify.js")
                        for path in paths if (path / "sendNotify.js").is_file())
    adapter_env = os.environ.copy()
    adapter_env.pop(ACCOUNT_ENV, None)
    for pair in LEGACY_ACCOUNTS:
        for name in pair:
            adapter_env.pop(name, None)
    specification = {
        "title": TITLE,
        "body": body,
        "directory": str(Path(__file__).resolve().parent),
    }
    for command, path in adapters:
        specification["path"] = str(path) if path else None
        try:
            result = subprocess.run(
                command, input=json.dumps(specification, ensure_ascii=False), text=True,
                encoding="utf-8", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=15, check=False, env=adapter_env,
            )
        except OSError:
            continue
        if result.returncode != 3:
            # 已调用过一个适配器，收到失败时也不再发送第二次。
            return result.returncode == 0
    return False


def notify(body, dry_run, valid_mode):
    if dry_run:
        log("通知：⏭️ 断网预演")
        return "dry-run"
    if not valid_mode or not notification_enabled():
        log("通知：⏭️ 未启用")
        return "disabled"
    api = globals().get("QLAPI", getattr(builtins, "QLAPI", None))
    sender = getattr(api, "systemNotify", None)
    if callable(sender):
        sent = send_qlapi(sender, body)
    else:
        sent = send_adapter(body)
    if sent:
        log("通知：✅ 脱敏总结已提交")
        return "sent"
    log("通知：⚠️ 青龙通知不可用或投递失败，保留业务退出码")
    return "unavailable-or-failed"


def main() -> int:
    started = time.monotonic()
    started_at = clock()
    dry_setting = os.getenv("NSSCTF_DRY_RUN", "0").strip().lower()
    dry_run = dry_setting in TRUE_VALUES
    valid_mode = dry_setting in TRUE_VALUES | FALSE_VALUES | {""}
    rows = account_rows()
    mode = "断网预演" if dry_run else "真实执行" if valid_mode else "配置无效"
    log(f"========== {TITLE} ==========")
    log(f"开始时间：{started_at}，运行模式：{mode}，账号数：{len(rows)}")
    accounts = []
    config_error = None

    config_started = time.monotonic()
    try:
        if not valid_mode:
            raise SafeError("NSSCTF_DRY_RUN 配置无效，停止执行")
        timeout = resolve_timeout()
        if not rows:
            raise SafeError("未配置有效账号，请填写 NSSCTF_ACCOUNTS 或一组完整的兼容别名")
        log(f"阶段 0 参数配置：✅ 已读取账号行，请求超时 {timeout:g} 秒"
            f"（{time.monotonic() - config_started:.2f}秒）")
    except SafeError as error:
        config_error = str(error)
        log(f"阶段 0 参数配置：❌ {config_error}（{time.monotonic() - config_started:.2f}秒）")

    if config_error is None:
        for number, row in enumerate(rows, 1):
            runner = AccountRunner(number)
            runner.run(row, timeout, dry_run)
            accounts.append(runner)
            if not dry_run and number < len(rows):
                time.sleep(1)

    counts = {state: sum(account.status == state for account in accounts)
              for state in ("success", "alreadyComplete", "failure", "dry-run")}
    succeeded = counts["success"] + counts["alreadyComplete"]
    failed = len(rows) if config_error else counts["failure"]
    exit_code = int(bool(config_error or failed))
    if config_error:
        status = "configuration-error"
    elif failed:
        status = "partial-failure" if succeeded or counts["dry-run"] else "failure"
    else:
        status = "dry-run" if dry_run else "success"

    tasks = {key: sum(account.stages.count(state) for account in accounts)
             for state, key in LEGACY_STATES.items()}
    task_details = {name: dict.fromkeys(STATE_LABELS, 0) for name in TASK_NAMES}
    for account in accounts:
        for name, result in account.tasks.items():
            task_details[name][result["state"]] += 1

    body_lines = [
        f"账号总数 {len(rows)}，成功 {succeeded}（含已完成 {counts['alreadyComplete']}），"
        f"失败 {failed}，预演 {counts['dry-run']}，状态 {status}",
    ]
    if config_error:
        body_lines.append(f"配置错误：{config_error}")
    for name, detail in task_details.items():
        body_lines.append(f"{name}：{counts_text(detail)}")
        for account in accounts:
            result = account.tasks[name]
            _, label = STATE_LABELS[result["state"]]
            body_lines.append(f"  账号 {account.number}：{label}，{result['detail']}")

    log("--------------------------------------------------------")
    log("任务统计：" + body_lines[0])
    log(f"子任务统计：总数 {sum(tasks.values())}，成功 {tasks['success']}，"
        f"已完成 {tasks['alreadyComplete']}，跳过 {tasks['skipped']}，失败 {tasks['failure']}")
    for line in body_lines[1:]:
        log(line)
    notification_started = time.monotonic()
    log("阶段 5 通知：开始")
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        notification = notify(("\n".join(body_lines) + "\n" + _ql_run_footer), dry_run, valid_mode)
    except Exception:
        notification = "unavailable-or-failed"
        log("通知：⚠️ 青龙通知失败，保留业务退出码")
    log(f"阶段 5 通知：结束（{time.monotonic() - notification_started:.2f}秒）")
    finished_at = clock()
    elapsed = round(time.monotonic() - started, 2)
    log(f"完成时间：{finished_at}，总耗时 {elapsed:.2f}秒，通知状态 {notification}，最终状态 {status}")

    if dry_run and exit_code == 0:
        print("DRY_RUN_OK", flush=True)
    _ql_log_print("TASK_SUMMARY=" + json.dumps({
        "task": TITLE,
        "mode": "dry-run" if dry_run else "live",
        "status": status,
        "accounts": len(rows),
        "success": succeeded,
        "alreadyComplete": counts["alreadyComplete"],
        "failure": failed,
        "dryRun": counts["dry-run"],
        "configurationError": bool(config_error),
        "tasks": tasks,
        "task_details": task_details,
        "account_results": [{"account": account.number, "tasks": account.tasks} for account in accounts],
        "notification": notification,
        "startTime": started_at,
        "finishTime": finished_at,
        "durationSeconds": elapsed,
        "exitCode": exit_code,
    }, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
