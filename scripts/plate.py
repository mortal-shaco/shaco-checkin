#!/usr/bin/env python3
# name: 光盘打卡
# cron: 29 7,12,18 * * *
# SPDX-License-Identifier: MIT
# 上游: poboll/clearplate plate.py (4794753df77fd514057ffe7b0b0f08e4cc46de73)
#
# MIT License
#
# Copyright (c) 2023 在虎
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

"""光盘打卡的独立青龙任务。每次启动执行一轮，亦可使用原有的 --loop。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import asyncio
import builtins
import contextlib
import datetime as dt
import fnmatch
import importlib
import importlib.util
import inspect
import json
import os
import re
import sys
import threading
import time
from collections import Counter
from dataclasses import dataclass, field
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


_QL_LOG_TITLE = '光盘打卡'
_QL_LOG_MODE_VARS = ('CLEARPLATE_DRY_RUN',)
_QL_LOG_SCHEMA = (('taskStatistics',), ('accountStatistics',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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




NAME = "光盘打卡"
CATALOG_ID = "b8c75fac18a57256"
API_URL = "https://clearplate-api.guangpanxingdong.com/index.php"
RUN_TIMES = "07:01,12:01,18:01"
MAX_RESPONSE_BYTES = 1024 * 1024
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Linux; Android 15) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Version/4.0 Chrome/134.0.6998.136 "
        "Mobile Safari/537.36 XWEB/1340043 MMWEBSDK/20250201 "
        "MicroMessenger/8.0.57.2820(0x28003933) WeChat/arm64 "
        "Weixin NetType/4G Language/zh_CN ABI/arm64 MiniProgramEnv/android"
    ),
    "x-version": "8.0.11",
    "x-access-token": "",
    "x-form-id-list": "[]",
    "x-requested-with": "XMLHttpRequest",
    "x-oauth-type": "1",
    "x-app-platform": "wx",
    "charset": "utf-8",
}
ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failure": "❌"}
ACTION_MESSAGES = {
    "签到": (
        {"success", "checked", "打卡成功", "签到成功", "光盘打卡成功"},
        {"已打卡", "已签到", "今日已打卡", "今天已打卡", "今日已签到", "今天已签到", "请勿重复打卡"},
    ),
    "补签": ({"success", "supplemented", "补卡成功", "补签成功"}, {"已补卡", "已补签", "该日期已打卡", "该日期已补签", "请勿重复补卡"}),
    "互赞": ({"liked", "点赞成功"}, {"已点赞", "已经点赞", "请勿重复点赞"}),
}
STAGES = ("核验账号", "互赞", "签到", "补签")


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
    pass


class APIError(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigError("命令行参数无效，请使用 --help 查看写法")


@dataclass(repr=False)
class Account:
    number: int
    token: str
    uid: int | None = None
    duplicate: bool = False
    stats: Counter = field(default_factory=Counter)
    elapsed: float = 0.0

    @property
    def label(self):
        return f"账号 {self.number}"


class RunLog:
    def __init__(self):
        self.file = None

    def open_file(self, path):
        if path:
            try:
                self.file = Path(path).open("a", encoding="utf-8")
            except (OSError, ValueError):
                self.line("⚠️ 无法打开日志文件")

    def line(self, message):
        line = f"[{dt.datetime.now():%H:%M:%S}] {message}"
        _ql_log_print(line)
        if self.file is not None:
            try:
                self.file.write(line + "\n")
                self.file.flush()
            except (OSError, UnicodeError):
                self.close()
                _ql_log_print(f"[{dt.datetime.now():%H:%M:%S}] ⚠️ 无法追加日志")

    def close(self):
        if self.file is not None:
            try:
                self.file.close()
            except OSError:
                pass
            self.file = None

    def result(self, account, status, detail):
        account.stats[status] += 1
        self.line(f"{account.label} {ICONS[status]} {detail}")

    @contextlib.contextmanager
    def stage(self, account, number):
        label = f"{account.label} 阶段 {number}/{len(STAGES)} {STAGES[number - 1]}"
        start = time.monotonic()
        self.line(f"{label} 开始")
        try:
            yield
        finally:
            elapsed = time.monotonic() - start
            account.elapsed += elapsed
            self.line(f"{label} 结束，耗时 {elapsed:.2f} 秒")


def env_switch(name):
    value = os.getenv(name, "").strip().lower()
    if value in TRUE_VALUES:
        return True
    if value and value not in FALSE_VALUES:
        raise ConfigError(f"{name} 开关格式无效")
    return False


def build_parser():
    parser = SafeParser(description=NAME)
    parser.add_argument("--token-file", default=os.getenv("CLEARPLATE_TOKEN_FILE", "tokens.txt"))
    parser.add_argument("--log-file", default=os.getenv("CLEARPLATE_LOG_FILE"))
    parser.add_argument("--group-id", type=int, default=os.getenv("CLEARPLATE_GROUP_ID") or None)
    parser.add_argument("--longitude", type=float, default=os.getenv("CLEARPLATE_LONGITUDE") or None)
    parser.add_argument("--latitude", type=float, default=os.getenv("CLEARPLATE_LATITUDE") or None)
    parser.add_argument("--supplement-days", type=int, default=os.getenv("CLEARPLATE_SUPPLEMENT_DAYS") or "7")
    parser.add_argument("--request-delay", type=float, default=os.getenv("CLEARPLATE_REQUEST_DELAY") or "1")
    parser.add_argument("--timeout", type=float, default=os.getenv("CLEARPLATE_TIMEOUT") or "15")
    parser.add_argument("--location-jitter", type=float, default=os.getenv("CLEARPLATE_LOCATION_JITTER") or "0")
    parser.add_argument("--run-times", default=os.getenv("CLEARPLATE_RUN_TIMES") or RUN_TIMES)
    parser.add_argument("--loop", action="store_true", help="按指定时间在本地常驻执行")
    return parser


def account_id(value):
    if type(value) is int and 0 < value < 10**32:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,32}", value) and int(value) > 0:
        return int(value)
    return None


def read_uid_mapping(name, parse_value):
    raw = os.getenv(name, "").strip()
    if not raw:
        return {}
    try:
        values = json.loads(raw)
        if not isinstance(values, dict):
            raise ValueError
        result = {}
        for key, value in values.items():
            uid = account_id(key)
            if uid is None or uid in result:
                raise ValueError
            result[uid] = parse_value(value)
        return result
    except (ValueError, RecursionError):
        raise ConfigError(f"{name} 格式无效") from None


def parse_photo(value):
    if not isinstance(value, str) or not re.fullmatch(r"https://[^\s\x00-\x1f\x7f]{1,4096}", value):
        raise ValueError
    url = urlsplit(value)
    if not url.hostname or url.username is not None or url.password is not None:
        raise ValueError
    return value


def parse_dates(values):
    if not isinstance(values, list) or not values:
        raise ValueError
    dates = set()
    for value in values:
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError
        dates.add(dt.date.fromisoformat(value))
    return dates


def load_accounts(token_file):
    raw = os.getenv("CLEARPLATE_TOKENS", "")
    if not raw.strip() and token_file:
        try:
            contents = Path(token_file).read_bytes()
            try:
                raw = contents.decode("utf-8-sig")
            except UnicodeDecodeError:
                raw = contents.decode("gbk")
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            raise ConfigError("无法读取旧版凭据文件") from None
    tokens = (line.strip() for line in raw.split("\n"))
    unique = dict.fromkeys(token for token in tokens if token and not token.startswith("#"))
    if not unique:
        raise ConfigError("请配置 CLEARPLATE_TOKENS，每行填写一个账号的 x-token")
    return [Account(number, token) for number, token in enumerate(unique, 1)]


def configure(config):
    config.dry_run = env_switch("CLEARPLATE_DRY_RUN")
    config.likes = env_switch("CLEARPLATE_ENABLE_LIKES")
    config.photos = read_uid_mapping("CLEARPLATE_PHOTOS", parse_photo)
    config.supplement_dates = read_uid_mapping("CLEARPLATE_SUPPLEMENT_DATES", parse_dates)
    if (config.group_id is not None and config.group_id <= 0) or config.supplement_days < 0:
        raise ConfigError("打卡分组编号须为正整数，补签回溯天数须为非负整数")
    if not 0 < config.timeout <= threading.TIMEOUT_MAX:
        raise ConfigError("请求超时须为有限正数")
    if not 0 <= config.request_delay <= threading.TIMEOUT_MAX:
        raise ConfigError("请求间隔须为有限非负数")
    if config.location_jitter != 0:
        raise ConfigError("已关闭坐标随机偏移，请将 CLEARPLATE_LOCATION_JITTER 设为 0")
    if config.photos and config.group_id is None:
        raise ConfigError("打卡照片须配套配置实际打卡分组编号 CLEARPLATE_GROUP_ID")
    if (
        (config.latitude is None) != (config.longitude is None)
        or (config.photos and config.latitude is None)
        or (config.latitude is not None and not (
            abs(config.latitude) <= 90 and abs(config.longitude) <= 180
        ))
    ):
        raise ConfigError("打卡照片须同时配套有效的真实纬度和经度")
    times = [item.strip() for item in config.run_times.split(",") if item.strip()]
    if not times or any(not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", item) for item in times):
        raise ConfigError("执行时间须为逗号分隔的 HH:MM")
    config.run_times = [dt.time.fromisoformat(item) for item in times]


def request_json(opener, config, account, method, route, data=None):
    body = urlencode(data).encode("ascii") if data is not None else None
    url = f"{API_URL}?{urlencode({'r': route})}"
    request = Request(url, data=body, headers={**HEADERS, "x-token": account.token}, method=method)
    try:
        with opener.open(request, timeout=config.timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        with contextlib.suppress(OSError):
            exc.close()
        raise APIError(f"HTTP {exc.code}") from None
    except (URLError, OSError, HTTPException, ValueError, OverflowError):
        raise APIError("网络连接、读取或超时失败") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise APIError("响应超出大小限制")
    try:
        payload = json.loads(raw)
    except (ValueError, RecursionError):
        raise APIError("响应无法解析为 JSON") from None
    if not isinstance(payload, dict):
        raise APIError("响应结构无效")
    return payload


def response_messages(payload):
    return {
        value.strip().rstrip("。！!.").casefold()
        for key in ("msg", "message")
        if isinstance(value := payload.get(key), str) and value.strip()
    }


def reported_failure(payload, messages):
    code = payload.get("code")
    return (
        payload.get("success") is False
        or payload.get("status") is False
        or payload.get("status") in ("error", "failed", "failure")
        or bool(payload.get("error"))
        or ("code" in payload and (type(code) not in (int, str) or code not in (0, "0", 200, "200")))
        or not messages.isdisjoint({"access deny", "access denied", "unauthorized", "forbidden", "失败"})
    )


def action_result(payload, action):
    success_messages, already_messages = ACTION_MESSAGES[action]
    messages = response_messages(payload)
    if messages and messages <= already_messages and payload.get("code") not in (401, "401", 403, "403"):
        return "already", "官方确认已完成"
    if reported_failure(payload, messages):
        return "failure", "官方返回失败"
    if (messages and messages <= success_messages) or (not messages and payload.get("success") is True):
        return "success", "官方确认成功"
    return "failure", "官方响应未明确确认结果"


def account_identity(data, secrets):
    sensitive = {
        str(value)
        for key, value in data.items()
        if isinstance(key, str) and isinstance(value, (str, int))
        and re.search(r"token|phone|mobile|cookie|session|device|openid|unionid|sign|手机号", key, re.I)
        and value
    }
    sensitive.update(secrets)
    parts = []
    for key in ("nickname", "nick_name", "nickName", "username", "user_name", "userName", "display_name", "displayName"):
        value = data.get(key)
        if (
            isinstance(value, str) and value.strip() and value.isprintable()
            and not re.search(r"(?<!\d)(?:\+?86[- ]?)?1[3-9](?:[- ]?\d){9}(?!\d)", value)
            and not any(secret and secret in value for secret in sensitive)
        ):
            parts.append(f"身份 {value}")
            break
    uid = str(data["user_id"])
    if uid not in sensitive and not any(secret and secret in uid for secret in secrets):
        parts.append(f"公开 UID {uid}")
    return f"（{'，'.join(parts)}）" if parts else ""


def identify(log, opener, config, account, seen_ids, secrets):
    with log.stage(account, 1):
        if not re.fullmatch(r"[ -~]+", account.token):
            log.result(account, "failure", "凭据含非法请求头字符")
            return
        if config.dry_run:
            log.result(account, "skipped", "凭据格式已检查，预演跳过账号请求")
            return
        try:
            payload = request_json(opener, config, account, "GET", "/user/user-info")
            data = payload.get("data")
            if reported_failure(payload, response_messages(payload)) or not isinstance(data, dict):
                raise APIError("官方未确认账号有效")
            account.uid = account_id(data.get("user_id"))
            if account.uid is None:
                raise APIError("官方响应缺少有效用户编号")
            account.duplicate = account.uid in seen_ids
            seen_ids.add(account.uid)
            identity = account_identity(data, secrets)
            label = "身份已核验，重复 UID 将跳过写操作" if account.duplicate else "身份已核验"
            log.result(account, "success", f"{label}{identity}")
        except APIError as exc:
            log.result(account, "failure", f"核验失败，{exc}")


def perform(log, opener, config, account, action, label, route, data):
    started = time.monotonic()
    try:
        payload = request_json(opener, config, account, "POST", route, data)
        status, detail = action_result(payload, action)
    except APIError as exc:
        status, detail = "failure", str(exc)
    log.result(account, status, f"{label}，{detail}，请求耗时 {time.monotonic() - started:.2f} 秒")


def mutations(log, opener, config, account, seen_ids):
    dry = config.dry_run
    today = dt.date.today()
    # 先去重，再用已核验 UID 限定互赞对象。
    peers = sorted(seen_ids - {account.uid}) if config.likes else []
    dates = sorted(
        (day for day in config.supplement_dates.get(account.uid, ()) if 1 <= (today - day).days <= config.supplement_days),
        reverse=True,
    )
    photo = config.photos.get(account.uid)

    for number in range(2, len(STAGES) + 1):
        action = STAGES[number - 1]
        with log.stage(account, number):
            if dry:
                log.result(account, "skipped", f"预演跳过{action}请求")
            elif account.uid is None or account.duplicate:
                log.result(account, "skipped", f"账号未核验或重复，跳过{action}")
            elif action == "互赞" and peers:
                for index, uid in enumerate(peers, 1):
                    perform(log, opener, config, account, action, f"互赞对象 {index}/{len(peers)}", "/user/like", {"user_id": uid})
                    time.sleep(config.request_delay)
            elif action == "签到" and photo:
                perform(log, opener, config, account, action, "签到", "/user-clear-plate/clear-plate", {
                    "group_id": config.group_id, "path_url": photo, "location": f"{config.latitude:.6f},{config.longitude:.6f}",
                    "ai_type": "", "ai_weight": "",
                })
            elif action == "补签" and dates:
                for day in dates:
                    perform(log, opener, config, account, action, f"补签 {day}", "/user-clear-plate/clear-plate-supplement", {
                        "sup_date": str(day), "is_watch_video": "1",
                    })
                    time.sleep(config.request_delay)
            else:
                reasons = {
                    "互赞": "未启用互赞或无其他已核验账号",
                    "签到": "未配置此账号的正式打卡照片",
                    "补签": "回溯窗口内无已完成观看的补签日期",
                }
                log.result(account, "skipped", reasons[action])


def notification_selected():
    # 已上架版本的青龙入口会先按上架名单解析 auto，再注入启停开关。
    if os.getenv("QINGLONG_NOTIFY", "auto").strip().lower() not in TRUE_VALUES:
        return False
    selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is None:
        return True
    path = Path(__file__).resolve()
    names = {path.name, CATALOG_ID}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts"), Path.cwd()):
        try:
            names.add(path.relative_to(root).as_posix())
        except ValueError:
            continue
    return any(
        selector == "*" or selector in names or fnmatch.fnmatchcase(path.name, selector)
        for selector in re.split(r"[,;\s]+", selectors) if selector
    )


def find_notify():
    api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    send = getattr(api, "systemNotify", None)
    if callable(send):
        return lambda title, body: send({"title": title, "content": body})
    try:
        send = getattr(importlib.import_module("notify"), "send", None)
    except Exception:
        send = None
    if callable(send):
        return send
    roots = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if configured_dir := os.getenv("QINGLONG_NOTIFY_DIR"):
        roots.insert(0, Path(configured_dir))
    for root in roots:
        path = root / "notify.py"
        try:
            if path.is_file():
                spec = importlib.util.spec_from_file_location("_clearplate_qinglong_notify", path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                send = getattr(module, "send", None)
                if callable(send):
                    return send
        except Exception:
            continue
    return None


async def await_notification(result):
    return await result


def notify_result(dry_run, body):
    if dry_run:
        return "预演，未发送"
    try:
        if not notification_selected():
            return "已关闭或未选中"
        with open(os.devnull, "w", encoding="utf-8") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                send = find_notify()
                if send is None:
                    return "通知渠道不可用"
                result = send(NAME, body)
                if inspect.isawaitable(result):
                    result = asyncio.run(await_notification(result))
                if result is False:
                    return "发送失败"
        return "已调用通知渠道"
    except (Exception, SystemExit):
        return "发送失败"


def statistics(stats):
    return (
        f"总任务 {sum(stats.values())}，成功 {stats['success']}，已完成 {stats['already']}，"
        f"跳过 {stats['skipped']}，失败 {stats['failure']}"
    )


def finish(log, started, accounts, dry_run, config_error):
    totals = Counter()
    failed = 0
    for account in accounts:
        totals.update(account.stats)
        failed += bool(account.stats["failure"])
        log.line(f"{account.label} 统计 {statistics(account.stats)}，耗时 {account.elapsed:.2f} 秒")
    verified = 0 if dry_run or not accounts else len(accounts) - failed
    previewed = len(accounts) - failed if dry_run else 0
    if config_error:
        status, label, exit_code = "configuration-error", "❌ 配置错误", 1
    elif failed:
        status = "partial-failure" if failed < len(accounts) else "failure"
        label, exit_code = ("❌ 部分账号失败" if failed < len(accounts) else "❌ 任务失败"), 1
    elif dry_run:
        status, label, exit_code = "dry-run", "✅ 预演通过", 0
    else:
        status, label, exit_code = "success", "✅ 任务成功", 0
    counts = f"账号总数 {len(accounts)}，成功 {verified}，失败 {failed}，预演 {previewed}"
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification = notify_result(dry_run, (f"{label}\n{counts}\n{statistics(totals)}" + "\n" + _ql_run_footer))
    timestamp = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    elapsed = round(time.monotonic() - started, 3)
    log.line("----------------------------------------")
    log.line(f"账号统计 {counts}")
    log.line(f"子任务统计 {statistics(totals)}")
    log.line(f"总耗时 {elapsed:.2f} 秒，通知状态 {notification}")
    log.line(f"完成时间 {timestamp}")
    log.line(f"最终状态 {label}")
    summary = {
        "status": status, "mode": "dry-run" if dry_run else "live",
        "accounts_total": len(accounts), "accounts_ok": verified, "accounts_failed": failed,
        "accounts_previewed": previewed, "tasks_total": sum(totals.values()),
        "accountStatistics": {"total": len(accounts), "success": verified, "dryRunPassed": previewed, "failed": failed},
        "taskStatistics": {"total": sum(totals.values()), "success": 0 if dry_run else totals["success"],
                           "dryRunChecks": totals["success"] if dry_run else 0, "alreadyComplete": totals["already"],
                           "skipped": totals["skipped"], "failed": totals["failure"]},
        "tasks_ok": totals["success"], "tasks_already_complete": totals["already"],
        "tasks_skipped": totals["skipped"], "tasks_failed": totals["failure"],
        "elapsed_seconds": elapsed, "finished_at": timestamp, "notification": notification,
        "exit_code": exit_code,
    }
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    log.close()
    print(_ql_run_footer, flush=True)
    return exit_code


def next_run(run_times):
    now = dt.datetime.now()
    candidates = [dt.datetime.combine(now.date(), item) for item in run_times]
    return min(item if item > now else item + dt.timedelta(days=1) for item in candidates)


def run_once(config, accounts):
    log = RunLog()
    started = time.monotonic()
    if not config.dry_run:
        log.open_file(config.log_file)
    log.line(f"========== {NAME} ==========")
    log.line(f"开始时间 {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log.line(f"运行模式 {'离线预演' if config.dry_run else '正式运行'}，账号数量 {len(accounts)}")
    log.line(
        f"写操作配置，照片账号 {len(config.photos)}，补签账号 {len(config.supplement_dates)}，"
        f"互赞{'已开启' if config.likes else '已关闭'}"
    )
    opener = None if config.dry_run else build_opener(ProxyHandler({}), NoRedirect())
    seen_ids = set()
    secrets = {account.token for account in accounts}
    secrets.update(config.photos.values())
    for account in accounts:
        identify(log, opener, config, account, seen_ids, secrets)
    unmatched = (config.photos.keys() | config.supplement_dates.keys()) - seen_ids
    config_error = bool(unmatched and not config.dry_run)
    if config_error:
        log.line(f"⚠️ {len(unmatched)} 项账号写操作配置的 UID 未通过核验")
    for account in accounts:
        mutations(log, opener, config, account, seen_ids)
    return finish(log, started, accounts, config.dry_run, config_error)


def configuration_failure(message, dry):
    log = RunLog()
    started = time.monotonic()
    log.line(f"========== {NAME} ==========")
    log.line(f"开始时间 {dt.datetime.now().astimezone().isoformat(timespec='seconds')}")
    log.line(f"运行模式 {'离线预演' if dry else '正式运行'}，账号数量 0")
    log.line(f"❌ {message}")
    return finish(log, started, [], dry, True)


def main(argv=None):
    dry_value = os.getenv("CLEARPLATE_DRY_RUN", "").strip().lower()
    # 无法判定开关时拒绝执行，并保持断网。
    dry = bool(dry_value and dry_value not in FALSE_VALUES)
    try:
        config = build_parser().parse_args(argv)
        configure(config)
        accounts = load_accounts(config.token_file)
    except ConfigError as exc:
        return configuration_failure(exc, dry)

    if config.dry_run or not config.loop:
        return run_once(config, accounts)
    while True:
        scheduled = next_run(config.run_times)
        _ql_log_print(f"[{dt.datetime.now():%H:%M:%S}] 下次运行 {scheduled:%Y-%m-%d %H:%M:%S}")
        time.sleep(max(0, (scheduled - dt.datetime.now()).total_seconds()))
        exit_code = run_once(config, accounts)
        if exit_code:
            return exit_code
        try:
            accounts = load_accounts(config.token_file)
        except ConfigError as exc:
            return configuration_failure(exc, False)


if __name__ == "__main__":
    sys.exit(main())
