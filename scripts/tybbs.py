#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: V次元论坛签到
# cron: 30 6 * * *
#
# SPDX-License-Identifier: MIT
# Source: Takeoff0518/tybbs-checkin checkin.py
# Upstream commit: d9001e58f6c753086c9b095826181b78e5083520
# Catalog ID: 0d4996a9f8a038f6
# License: MIT
# Copyright (c) 2023 RainSpark
#
# MIT License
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
"""V次元（bbs.66ccff.cc）每日签到独立维护版。

环境变量：
  TYBBS_COOKIE     必填。每个非空行一个账号的完整 Cookie（请求头值，不含 Cookie: 前缀）。
                   浏览器登录 https://bbs.66ccff.cc 后，在开发者工具网络面板复制同站已登录
                   请求的 Cookie；通常需含 wordpress_logged_in_* / wordpress_sec_* 等登录字段。
                   Cookie 内的 &、@、; 不会用于分割账号。
  BBS_COOKIE       可选。上游兼容别名；仅当 TYBBS_COOKIE 为空时使用，格式相同。
  TYBBS_DRY_RUN    设为 1/true/yes/on 时完全断网预演，只校验配置不发起业务请求。
  QINGLONG_NOTIFY  青龙通知开关；未设置时按 QINGLONG_NOTIFY_SCRIPTS 名单策略。
  QINGLONG_NOTIFY_DIR  可选，notify.py / sendNotify.js 所在目录。

上游调度为每天 06:30（CST，对应 Actions cron 30 22 * * * UTC）。
"""

from __future__ import annotations

_QL_LOG_TITLE = 'V次元论坛签到'
_QL_LOG_MODE_VARS = ('TYBBS_DRY_RUN',)
_QL_LOG_SCHEMA = (('taskStatistics',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import importlib.util
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

CATALOG_ID = "0d4996a9f8a038f6"
TITLE = "V次元论坛签到"
BASE_URL = "https://bbs.66ccff.cc"
CHECKIN_URL = f"{BASE_URL}/wp-admin/ajax.php"
TIMEOUT_SECONDS = 15
MAX_RESPONSE_BYTES = 262144
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 "
    "Safari/537.36 Edg/118.0.2088.76"
)
ICON = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
ALREADY_MARKERS = (
    "今日已签到",
    "今天已经签到",
    "今天已签到",
    "已经签到",
    "已签过到",
    "重复签到",
)
SUCCESS_MARKERS = (
    "签到成功",
    "签到完成",
    "打卡成功",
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


class RequestFailure(Exception):
    """可安全展示的 HTTP / 响应错误。"""


def clock() -> str:
    return datetime.now().astimezone().strftime("%H:%M:%S")


def log(message: str) -> None:
    _ql_log_print(f"[{clock()}] {message}", flush=True)


def env_flag(name: str, default: str = "0") -> bool:
    raw = os.environ.get(name, default)
    if raw is None:
        raw = default
    value = raw.strip().lower()
    if value in FALSE_VALUES:
        return False
    if value in TRUE_VALUES:
        return True
    raise ValueError(f"{name} 必须为 1/0、true/false、yes/no 或 on/off")


def load_accounts() -> list[str]:
    raw = os.environ.get("TYBBS_COOKIE", "").strip()
    if not raw:
        raw = os.environ.get("BBS_COOKIE", "").strip()
    text = raw.replace("\r\n", "\n")
    accounts = []
    seen = set()
    for line in text.split("\n"):
        cookie = line.strip()
        if not cookie or cookie in seen:
            continue
        accounts.append(cookie)
        try:
            validate_cookie(cookie)
        except ValueError:
            continue
        seen.add(cookie)
    return accounts


def validate_cookie(cookie: str) -> None:
    if not cookie:
        raise ValueError("Cookie 为空")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cookie):
        raise ValueError("Cookie 包含控制字符")
    if "=" not in cookie:
        raise ValueError("Cookie 至少应包含 name=value 字段")


def build_headers(cookie: str) -> dict[str, str]:
    return {
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "Cookie": cookie,
        "Origin": BASE_URL,
        "Referer": f"{BASE_URL}/",
        "User-Agent": USER_AGENT,
        "X-Requested-With": "XMLHttpRequest",
    }


def http_post_form(url: str, *, cookie: str, form: dict[str, str]) -> dict[str, Any]:
    body = urllib.parse.urlencode(form).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers=build_headers(cookie),
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            status = response.getcode()
            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) > MAX_RESPONSE_BYTES:
                raise RequestFailure("响应过大")
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise RequestFailure(f"HTTP 状态码 {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RequestFailure("网络请求失败或超时") from exc
    if status < 200 or status >= 300:
        raise RequestFailure(f"HTTP 状态码 {status}")
    if len(raw) > MAX_RESPONSE_BYTES:
        raise RequestFailure("响应过大")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise RequestFailure("响应编码无效") from exc
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise RequestFailure("服务器返回了无效 JSON") from exc
    if not isinstance(payload, dict):
        raise RequestFailure("服务器响应结构不正确")
    return payload


def safe_message(value: Any) -> str:
    if value is None:
        return ""
    text = " ".join(str(value).split())
    if len(text) > 120:
        text = text[:117] + "..."
    return text


def extract_identity(payload: dict[str, Any]) -> str | None:
    containers: list[dict[str, Any]] = [payload]
    data = payload.get("data")
    if isinstance(data, dict):
        containers.append(data)
        user = data.get("user")
        if isinstance(user, dict):
            containers.append(user)
    user_root = payload.get("user")
    if isinstance(user_root, dict):
        containers.append(user_root)
    for container in containers:
        for key in (
            "display_name",
            "displayName",
            "nickname",
            "nick_name",
            "user_nicename",
            "username",
            "user_name",
            "name",
            "uid",
            "user_id",
            "id",
        ):
            value = container.get(key)
            if isinstance(value, (str, int)) and str(value).strip():
                text = str(value).strip()
                if len(text) > 64:
                    continue
                if any(token in text.lower() for token in ("cookie", "token", "wordpress_", "password")):
                    continue
                return text
    return None


def classify_checkin(payload: dict[str, Any]) -> tuple[str, str]:
    msg = safe_message(payload.get("msg") or payload.get("message") or payload.get("info"))
    error = payload.get("error")
    code = payload.get("code")
    success_flag = payload.get("success")

    if any(marker in msg for marker in ALREADY_MARKERS):
        return "already", "今日已签到（官方响应确认）"
    if error in (0, "0", False) or code in (0, "0", 200, "200") or success_flag in (True, 1, "1"):
        if msg and any(marker in msg for marker in SUCCESS_MARKERS):
            return "success", f"签到成功（官方响应确认）：{msg}"
        if msg and any(bad in msg for bad in ("失败", "未登录", "请先登录", "登录过期", "无效")):
            return "failed", "签到未获得明确成功确认；请核对登录状态或接口，响应已隐藏"
        if msg:
            return "success", f"签到成功（官方响应确认）：{msg}"
        return "success", "签到成功（官方响应确认）"
    if any(marker in msg for marker in SUCCESS_MARKERS) and not any(
        bad in msg for bad in ("失败", "未", "不能", "无法")
    ):
        return "success", f"签到成功（官方响应确认）：{msg}"
    return "failed", "签到未获得明确成功确认；请核对登录状态或接口，响应已隐藏"


def check_in(cookie: str) -> tuple[str, str, str | None]:
    payload = http_post_form(CHECKIN_URL, cookie=cookie, form={"action": "user_checkin"})
    identity = extract_identity(payload)
    status, detail = classify_checkin(payload)
    return status, detail, identity


def notify_enabled() -> bool:
    value = os.environ.get("QINGLONG_NOTIFY", "1").strip().lower()
    if value in FALSE_VALUES:
        return False
    if value in TRUE_VALUES or value in {"auto", ""}:
        return True
    return True


def send_notification(body: str, *, dry_run: bool) -> str:
    try:
        if not notify_enabled():
            return "已关闭"
        if dry_run:
            log("预演通知摘要：" + body)
            return "预演摘要已生成，断网模式不外发"
        module = None
        try:
            module = importlib.import_module("notify")
        except ImportError:
            candidates: list[Path] = []
            directory = os.environ.get("QINGLONG_NOTIFY_DIR")
            if directory:
                candidates.append(Path(directory) / "notify.py")
            candidates += [
                Path("/ql/data/scripts/notify.py"),
                Path("/ql/scripts/notify.py"),
            ]
            for path in candidates:
                if path.is_file():
                    spec = importlib.util.spec_from_file_location("qinglong_notify", path)
                    if spec and spec.loader:
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        break
        if module is None or not callable(getattr(module, "send", None)):
            return "通知组件不可用，保留业务退出码"
        module.send(TITLE, body)
        return "通知已发送"
    except Exception:
        return "通知失败，保留业务退出码（异常内容已隐藏）"


def main() -> int:
    began = time.monotonic()
    start_time = datetime.now().astimezone().isoformat(timespec="seconds")
    log("========== " + TITLE + " ==========")
    log("🚀 开始时间：" + start_time)
    log(f"目录编号：{CATALOG_ID}")

    accounts: list[str] = []
    results: list[dict[str, Any]] = []
    config_error = False
    dry = False

    try:
        dry = env_flag("TYBBS_DRY_RUN", "0")
        env_flag("QINGLONG_NOTIFY", os.environ.get("QINGLONG_NOTIFY", "1"))
        accounts = load_accounts()
        if not accounts:
            raise ValueError(
                "请配置 TYBBS_COOKIE（或兼容别名 BBS_COOKIE），每个非空行一个完整 Cookie"
            )
        for cookie in accounts:
            validate_cookie(cookie)
    except ValueError as exc:
        log(f"{ICON['failure']} 配置错误：" + str(exc))
        config_error = True

    log(f"运行模式：{'断网预演' if dry else '正式执行'}；账号总数：{len(accounts)}")

    if not config_error:
        for index, cookie in enumerate(accounts, 1):
            account_start = time.monotonic()
            log(f"----- 账号 {index} -----")
            stage_start = time.monotonic()
            step_status = "failed"
            detail = ""
            identity: str | None = None
            try:
                if dry:
                    validate_cookie(cookie)
                    step_status = "skipped"
                    detail = "DRY_RUN_OK 参数已解析，未发送请求，未产生业务成功记录"
                    log(f"阶段 1 签到：{ICON['skipped']} {detail}")
                else:
                    step_status, detail, identity = check_in(cookie)
                    icon = ICON.get(
                        "alreadyComplete" if step_status == "already" else step_status,
                        ICON["failure"],
                    )
                    if identity:
                        log(f"官方账号身份：{identity}")
                    log(f"阶段 1 签到：{icon} {detail}")
            except RequestFailure as exc:
                step_status = "failed"
                detail = str(exc)
                log(f"阶段 1 签到：{ICON['failure']} {detail}；响应已隐藏")
            except Exception:
                step_status = "failed"
                detail = "凭据格式错误或请求失败；详情已隐藏"
                log(f"阶段 1 签到：{ICON['failure']} {detail}")
            log(f"阶段 1 耗时 {time.monotonic() - stage_start:.2f} 秒")

            stats = {
                "success": 1 if step_status == "success" else 0,
                "already": 1 if step_status == "already" else 0,
                "skipped": 1 if step_status == "skipped" else 0,
                "failed": 1 if step_status == "failed" else 0,
            }
            account_ok = stats["failed"] == 0
            result = {
                "account": index,
                "ok": account_ok,
                "identity": identity or f"账号{index}",
                "tasks": 1,
                **stats,
                "elapsedSeconds": round(time.monotonic() - account_start, 2),
                "detail": detail,
            }
            results.append(result)
            log(
                f"账号 {index} 统计：总任务 1，成功 {stats['success']}，"
                f"已完成 {stats['already']}，跳过 {stats['skipped']}，"
                f"失败 {stats['failed']}，耗时 {result['elapsedSeconds']} 秒"
            )

    failed = sum(1 for item in results if not item["ok"])
    passed = sum(1 for item in results if item["ok"])
    ok = not config_error and failed == 0 and (bool(results) or dry)
    if config_error:
        status = "configuration-error"
    elif dry and ok:
        status = "dry-run"
    elif ok:
        status = "success"
    elif failed and passed:
        status = "partial-failure"
    else:
        status = "failure"

    summary = (
        f"账号总数 {len(accounts)}，"
        f"{'预演通过' if dry else '成功'} {passed}，失败 {failed}；状态 {status}"
    )
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    notification = send_notification((summary + "\n" + _ql_run_footer), dry_run=dry)

    log("----------------------------------------")
    log(summary)
    totals = {
        key: sum(item[key] for item in results)
        for key in ("tasks", "success", "already", "skipped", "failed")
    }
    log(
        "子任务统计：总数 {tasks}，成功 {success}，已完成 {already}，"
        "跳过 {skipped}，失败 {failed}".format(**totals)
    )
    log("通知状态：" + notification)
    finish = datetime.now().astimezone().isoformat(timespec="seconds")
    elapsed = round(time.monotonic() - began, 2)
    log(f"完成时间：{finish}；总耗时 {elapsed} 秒；最终状态：{status}")
    _ql_log_print(
        "TASK_SUMMARY="
        + json.dumps(
            {
                "status": status,
                "dryRun": dry,
                "accountCount": len(accounts),
                "passedAccounts": passed,
                "failedAccounts": failed,
                "configurationError": config_error,
                "accounts": results,
                "taskStatistics": totals,
                "notification": notification,
                "startTime": start_time,
                "finishTime": finish,
                "elapsedSeconds": elapsed,
                "catalogId": CATALOG_ID,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
    )
    print(_ql_run_footer, flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
