# -*- coding: utf-8 -*-
# name: 足下成长打卡
# cron: 24 11 * * *
# SPDX-License-Identifier: MIT
# 上游作者 wazhrrr，源自 https://github.com/wazhrrr/zuxia-Checkin
# Copyright (c) 2026 gnor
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

"""足下成长。默认核验登录并查询当日记录，指定打卡类型后才提交。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import contextlib
import fnmatch
import importlib
import importlib.util
import json
import math
import os
import random
import re
import sys
import time
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


_QL_LOG_TITLE = '足下成长打卡'
_QL_LOG_MODE_VARS = ('PUNCH_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('accounts',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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



TITLE = "足下成长打卡"
CATALOG_ID = "b5e39961b8952301"
BASE_URL = "https://ai.cqzuxia.com"
TOKEN_PATH = "/connect/token"
LIST_PATH = "/growing/api/StuTask/GetStuDailyList"
DAILY_PATH = "/growing/api/StuTask/SaveStuDailyAssignment"
ELEVATE_PATH = "/growing/api/StuTask/SaveStuElevateAssignment"
UPLOAD_PATH = "/oss/api/SmartFiles/UpLoadFormFile"
TASKS = {
    "学习": (DAILY_PATH, "1", "学习", None, False),
    "运动": (DAILY_PATH, "0", "运动", None, True),
    "风-健康": (ELEVATE_PATH, "0", "运动", "其它", True),
    "风-思维": (ELEVATE_PATH, "1", "学习", "其他", True),
    "风-技术": (ELEVATE_PATH, "2", "学习", "其他", True),
}
IMAGE_MIME = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".webp": "image/webp", ".bmp": "image/bmp", ".gif": "image/gif",
}
APP_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36 Edg/157.0.0.0"),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Origin": BASE_URL,
    "Referer": BASE_URL + "/stu-growing/",
}
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
ICONS = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️", "failure": "❌"}
RATE_HINTS = ("速率限制", "频率过快", "操作频繁", "请求过于频繁", "rate limit",
              "too many requests")
IMAGE_LIMIT = 20 * 1024 * 1024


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
    """构造时只传入固定提示或 HTTP 状态码。"""


class ConfigurationError(TaskError):
    pass


class AuthError(TaskError):
    pass


class RateLimit(TaskError):
    pass


class TemporaryError(TaskError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def log(message):
    _ql_log_print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def lines(name):
    return [line.removesuffix("\r") for line in os.getenv(name, "").split("\n") if line.strip()]


def env_bool(name, default):
    value = os.getenv(name, "").strip().lower()
    if value and value not in ENABLED | DISABLED:
        raise ConfigurationError(f"{name} 必须为 1 或 0")
    return value in ENABLED if value else default


def number(name, default, parse, minimum):
    try:
        value = parse(os.getenv(name, str(default)))
        if math.isfinite(value) and value >= minimum:
            return value
    except (ValueError, OverflowError):
        pass
    raise ConfigurationError(f"{name} 须为不小于 {minimum} 的有效数字")


def json_object(raw, label):
    try:
        value = json.loads(raw)
    except (ValueError, RecursionError):
        raise ConfigurationError(f"{label} 必须是有效的 JSON 对象") from None
    if not isinstance(value, dict):
        raise ConfigurationError(f"{label} 必须是 JSON 对象")
    return value


def header_value(value):
    return isinstance(value, str) and bool(value.strip()) and all(
        32 <= ord(character) < 127 for character in value
    )


def bearer_value(value):
    return header_value(value) and not any(character.isspace() for character in value)


def credentials(line):
    kind, sep, value = line.partition("|")
    if not sep:
        kind, value = "access", line
    kind = kind.strip()
    if kind in {"access", "refresh", "cookie"} and value.strip():
        field = {"access": "access_token", "refresh": "refresh_token", "cookie": "cookie"}[kind]
        fields = {field: value}
    elif kind in {"oauth", "password"}:
        fields = json_object(value, "账号行中的凭据")
        if kind == "password" and not fields.get("username"):
            raise ConfigurationError("密码模式须提供 username 和 password")
    else:
        raise ConfigurationError("账号行须使用访问令牌或受支持的凭据类型")
    allowed = {"access_token", "refresh_token", "cookie", "username", "password",
               "code", "client_id", "client_secret", "tenant_id"}
    if (fields.keys() - allowed
            or any(not isinstance(value, str) for value in fields.values())
            or any(key in fields and not fields[key] for key in fields.keys() - {"code"})
            or bool(fields.get("username")) != bool(fields.get("password"))
            or bool(fields.get("client_id")) != bool(fields.get("client_secret"))
            or not any(fields.get(k) for k in ("access_token", "refresh_token", "cookie", "username"))):
        raise ConfigurationError("账号行的凭据字段无效、缺失或未成对填写")
    if (fields.get("access_token") and not bearer_value(fields["access_token"])
            or fields.get("cookie") and not header_value(fields["cookie"])):
        raise ConfigurationError("访问令牌或 Cookie 包含无效字符")
    return fields


def account_rows():
    primary = lines("PUNCH_ACCOUNTS")
    if primary:
        return primary
    refreshes, cookies = lines("PUNCH_REFRESH_TOKEN"), lines("PUNCH_COOKIE")
    if refreshes and cookies:
        if len(refreshes) != len(cookies):
            raise ConfigurationError("旧版刷新令牌与 Cookie 数量不同，请改用 PUNCH_ACCOUNTS")
        return ["oauth|" + json.dumps({"refresh_token": refresh, "cookie": cookie})
                for refresh, cookie in zip(refreshes, cookies)]
    return [f"refresh|{value}" for value in refreshes] or [f"cookie|{value}" for value in cookies]


def get_json(opener, request, timeout, limit, *, oauth=False):
    try:
        with opener.open(request, timeout=timeout) as response:
            if not 200 <= response.status < 300:
                raise TaskError(f"请求被拒绝（HTTP {response.status}）")
            if "json" not in response.headers.get("Content-Type", "").lower():
                raise TaskError("接口未返回 JSON")
            data = response.read(limit + 1)
    except HTTPError as error:
        status = error.code
        error.close()
        if status == 429:
            raise RateLimit("收到 HTTP 429 限流响应") from None
        if status in (401, 403) or oauth and status == 400:
            raise AuthError(f"认证被拒绝（HTTP {status}）") from None
        if 300 <= status < 400:
            raise AuthError(f"接口发生重定向（HTTP {status}）") from None
        if 500 <= status < 600:
            raise TemporaryError(f"服务端暂时不可用（HTTP {status}）") from None
        raise TaskError(f"请求被拒绝（HTTP {status}）") from None
    except (URLError, OSError, HTTPException):
        raise TemporaryError("网络连接或响应读取失败") from None
    if len(data) > limit:
        raise TaskError("响应超过大小上限")
    try:
        obj = json.loads(data)
    except (ValueError, RecursionError):
        raise TaskError("响应不是有效的 JSON") from None
    if not isinstance(obj, dict):
        raise TaskError("响应结构无效")
    return obj


def business_result(obj, *, oauth=False):
    code, success = obj.get("code"), obj.get("success")
    zero = (type(code) is int and code == 0) or code == "0"
    if (
        success is False
        or (success is not None and type(success) is not bool)
        or (code is not None and not zero)
        or obj.get("error")
    ):
        message = obj.get("msg") or obj.get("message") or ""
        message = message.lower() if isinstance(message, str) else ""
        if code in (429, "429") or any(hint in message for hint in RATE_HINTS):
            raise RateLimit("收到业务限流响应")
        if oauth or code in (401, 403, "401", "403") or "登录" in message or "未授权" in message:
            raise AuthError("接口拒绝认证，请核对账号凭据")
        raise TaskError("接口明确拒绝本次操作")
    if oauth:
        token_type = obj.get("token_type", "bearer")
        if not bearer_value(obj.get("access_token")) or not isinstance(token_type, str) or token_type.lower() != "bearer":
            raise AuthError("认证接口未返回有效的 Bearer 访问令牌")
    elif not (zero or success is True):
        raise TaskError("接口未返回明确的业务成功标志")
    return obj


def rate_retry(operation):
    for attempt in range(4):
        try:
            return operation()
        except RateLimit:
            if attempt == 3:
                raise
            pause = 30 * 2 ** attempt + random.uniform(0, 3)
            log(f"⚠️ 服务端明确限流，约 {pause:.0f} 秒后重试（第 {attempt + 1}/3 次）")
            time.sleep(pause)


class Service:
    def __init__(self, credentials):
        self.opener = build_opener(ProxyHandler({}), NoRedirect())
        self.authorization = {}
        self.credentials = credentials
        self.secrets = {value for key, value in credentials.items()
                        if key in {"access_token", "refresh_token", "cookie", "password",
                                   "client_id", "client_secret", "code"}}
        cookie = credentials.get("cookie", "")
        self.secrets.update(part.partition("=")[2].strip() for part in cookie.split(";")
                            if part.partition("=")[2].strip())
        self.reported_identities = set()

    def report_identity(self, obj):
        data = obj.get("data")
        nodes = [obj, data] if isinstance(data, dict) else [obj]
        for node in tuple(nodes):
            nodes.extend(node[key] for key in ("userInfo", "profile") if isinstance(node.get(key), dict))
        for node in nodes:
            for key in ("nickname", "nickName", "username", "userName", "displayName", "publicUid", "publicUID", "uid"):
                value = node.get(key)
                if not isinstance(value, str) and type(value) is not int:
                    continue
                identity = str(value)
                phone_like = (
                    key not in {"publicUid", "publicUID", "uid"}
                    and re.fullmatch(r"\+?[\d\s()-]{7,}", identity)
                    and 10 <= sum(character.isdecimal() for character in identity) <= 15
                )
                if (
                    not identity.strip() or not identity.isprintable() or phone_like
                    or any(secret and (identity == secret or len(secret) >= 6 and secret in identity)
                           for secret in self.secrets)
                    or identity in self.reported_identities
                ):
                    continue
                self.reported_identities.add(identity)
                log(f"官方账号身份 {key}={identity}")

    def request(self, path, method="GET", *, query=None, body=None, content_type=None, oauth=False):
        url = BASE_URL + path + (f"?{urlencode(query)}" if query else "")
        headers = dict(APP_HEADERS)
        if not oauth:
            headers.update(self.authorization)
        if content_type:
            headers["Content-Type"] = content_type
        request = Request(url, data=body, headers=headers, method=method)
        obj = get_json(self.opener, request, 20, 2 * 1024 * 1024, oauth=oauth)
        obj = business_result(obj, oauth=oauth)
        if oauth:
            self.secrets.update(obj[key] for key in ("access_token", "refresh_token")
                                if isinstance(obj.get(key), str))
        self.report_identity(obj)
        return obj

    def exchange(self, shared_client, refresh):
        fields = self.credentials
        client = fields if fields.get("client_id") else shared_client
        if not client:
            raise AuthError("密码登录或令牌换发须配置对应的 OAuth 应用凭据")
        self.secrets.update((client["client_id"], client["client_secret"]))
        form = {key: client[key] for key in ("client_id", "client_secret")}
        if refresh:
            form.update(grant_type="refresh_token", refresh_token=fields["refresh_token"])
        else:
            form.update(grant_type="password", username=fields["username"], password=fields["password"],
                        code=fields.get("code", ""), vid="", tenant_id=fields.get("tenant_id", "32"))
        obj = rate_retry(lambda: self.request(
            TOKEN_PATH, "POST", body=urlencode(form).encode("ascii"),
            content_type="application/x-www-form-urlencoded", oauth=True,
        ))
        log("✅ OAuth 接口已换发访问令牌")
        return obj["access_token"]

    def list_today(self):
        now = datetime.now()
        for attempt in range(3):
            try:
                obj = rate_retry(lambda: self.request(LIST_PATH, query={"Year": now.year, "Month": now.month}))
                break
            except TemporaryError:
                if attempt == 2:
                    raise
                log(f"⚠️ 记录查询暂时失败，重试（第 {attempt + 1}/2 次）")
                time.sleep(0.8 * 2 ** attempt)
        days = obj.get("data")
        if not isinstance(days, list) or any(not isinstance(day, dict) or not isinstance(day.get("date"), str)
                                             for day in days):
            raise TaskError("每日记录响应结构不符合预期")
        today = []
        for day in days:
            if day["date"].startswith(f"{now:%Y-%m-%d}"):
                records = day.get("stuDailyAssList")
                if records is None and "stuDailyAssList" in day:
                    continue
                if not isinstance(records, list) or any(not isinstance(record, dict)
                                                        or type(record.get("assType")) not in (str, int)
                                                        for record in records):
                    raise TaskError("当日任务记录结构不符合预期")
                today.extend(records)
        log(f"✅ 登录态有效：当月返回 {len(days)} 天数据，当天已有 {len(today)} 条每日任务记录")
        return today

    def authenticate(self, shared_client):
        fields = self.credentials
        methods = ("access_token", "refresh_token", "username", "cookie")
        for method in methods:
            if not fields.get(method):
                continue
            try:
                if method == "cookie":
                    self.authorization = {"Cookie": fields["cookie"]}
                else:
                    token = fields[method] if method == "access_token" else self.exchange(
                        shared_client, refresh=method == "refresh_token")
                    self.authorization = {"Authorization": "Bearer " + token}
                    if fields.get("cookie"):
                        self.authorization["Cookie"] = fields["cookie"]
                return self.list_today()
            except AuthError as error:
                log(f"⚠️ {error}")
        raise AuthError("未能核验登录，请更新该账号凭据")


def normalize_text(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def comment_text(fallback):
    return random_text([fallback])[0]



def collect_images(paths):
    images = set()
    try:
        for raw in paths:
            path = Path(raw).expanduser()
            if path.is_symlink() or not path.exists():
                raise ConfigurationError("图片路径不存在或是符号链接")
            if path.is_file():
                if path.suffix.lower() not in IMAGE_MIME:
                    raise ConfigurationError("指定的图片文件格式不受支持")
                images.add(path.resolve())
                continue
            if not path.is_dir():
                raise ConfigurationError("图片路径须为普通文件或目录")
            root = path.resolve()
            for child in root.rglob("*"):
                if (child.suffix.lower() in IMAGE_MIME and not child.is_symlink()
                        and child.is_file() and child.resolve().is_relative_to(root)):
                    images.add(child.resolve())
    except (OSError, ValueError, RuntimeError):
        raise ConfigurationError("无法读取配置的图片路径") from None
    if not images:
        raise ConfigurationError("选中的任务需要图片，请配置可用的图片文件或目录")
    return sorted(images)


def multipart_image(path):
    try:
        with path.open("rb") as file:
            content = file.read(IMAGE_LIMIT + 1)
    except OSError:
        raise TaskError("所选图片无法读取") from None
    if not 0 < len(content) <= IMAGE_LIMIT:
        raise TaskError("所选图片为空或超过 20 MiB")
    boundary = uuid.uuid4().hex
    fields = {"bucketName": "stu-growing", "filePath": f"student-pc/{datetime.now():%Y%m%d}", "FileType": "1"}
    parts = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode("ascii")
        for name, value in fields.items()
    ]
    suffix = path.suffix.lower()
    parts.extend([
        (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{uuid.uuid4().hex}{suffix}"\r\n'
         f"Content-Type: {IMAGE_MIME[suffix]}\r\n\r\n").encode("ascii"),
        content,
        f"\r\n--{boundary}--\r\n".encode("ascii"),
    ])
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def punch(service, task, pool, image_count, fallback):
    path, asstype, default_text, tag, need_image = task
    files = []
    if need_image:
        chosen = random.sample(pool, image_count) if image_count <= len(pool) else random.choices(pool, k=image_count)
        for index, image in enumerate(chosen, 1):
            body, mime = multipart_image(image)
            obj = rate_retry(lambda: service.request(UPLOAD_PATH, "POST", body=body, content_type=mime))
            data = obj.get("data")
            file_id = data.get("id") if isinstance(data, dict) else None
            if not ((isinstance(file_id, str) and file_id.strip()) or type(file_id) is int and file_id > 0):
                raise TaskError("图片上传未返回有效文件标识")
            files.append(file_id)
            log(f"✅ 图片 {index}/{image_count} 上传已核验")
    payload = {"ASSType": asstype, "Comment": comment_text(fallback or default_text),
               "ImgJson": json.dumps(files, ensure_ascii=False, separators=(",", ":"))}
    if tag:
        payload["Tag"] = tag
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    rate_retry(lambda: service.request(path, "POST", body=body, content_type="application/json; charset=utf-8"))
    return "success", "打卡成功，接口已确认"


class Arguments(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigurationError("命令行参数有误，请用 --help 查看用法，凭据请通过环境变量配置")


@dataclass
class Settings:
    names: list
    shared_client: dict
    pools: dict
    image_count: int
    delay: float
    skip_done: bool
    fallback: str


def configure(args, dry):
    raw_types = args.types if args.types is not None else os.getenv("PUNCH_TYPES", "")
    chosen = {name.strip() for name in raw_types.split(",") if name.strip()}
    if args.check:
        chosen.clear()
    if chosen == {"all"}:
        chosen = set(TASKS)
    if chosen - TASKS.keys():
        raise ConfigurationError("打卡类型无效，可选学习、运动、风-健康、风-思维、风-技术或 all")
    names = [name for name in TASKS if name in chosen]
    client_raw = os.getenv("PUNCH_OAUTH_CLIENT", "")
    client = json_object(client_raw, "PUNCH_OAUTH_CLIENT") if client_raw else {}
    if client_raw and (client.keys() != {"client_id", "client_secret"}
                       or not all(isinstance(value, str) and value.strip() for value in client.values())):
        raise ConfigurationError("PUNCH_OAUTH_CLIENT 须包含 client_id 和 client_secret")
    image_count = number("PUNCH_IMAGE_COUNT", 1, int, 1)
    delay = number("PUNCH_DELAY", 10, float, 0)
    skip_done = env_bool("PUNCH_SKIP_IF_DONE", True)
    fallback = normalize_text(os.getenv("PUNCH_FALLBACK_TEXT", ""))
    if fallback and (len(fallback) > 280 or not fallback.isprintable()):
        raise ConfigurationError("PUNCH_FALLBACK_TEXT 须为最多 280 字的可显示文字")

    pools = {}
    image_tasks = [name for name in names if TASKS[name][4]]
    if image_tasks:
        raw_paths = os.getenv("PUNCH_TASK_IMAGE_PATHS", "")
        per_task = json_object(raw_paths, "PUNCH_TASK_IMAGE_PATHS") if raw_paths else {}
        if per_task.keys() - {name for name, task in TASKS.items() if task[4]} or any(
            not isinstance(paths, list) or not paths
            or any(not isinstance(path, str) or not path.strip() for path in paths)
            for paths in per_task.values()
        ):
            raise ConfigurationError("PUNCH_TASK_IMAGE_PATHS 须按需图任务填写非空路径数组")
        common = [path.strip() for path in lines("PUNCH_IMAGE_PATHS")]
        if not dry:
            image_pools = {}
            for name in image_tasks:
                paths = tuple(args.images or per_task.get(name) or common)
                if paths not in image_pools:
                    image_pools[paths] = collect_images(paths)
                pools[name] = image_pools[paths]
    return Settings(names, client, pools, image_count, delay, skip_done, fallback)


def stage(stats, number, title, operation):
    started = time.monotonic()
    log(f"阶段 {number} · {title} 开始")
    try:
        status, message = operation()
    except ConfigurationError as error:
        status, message = "configuration-error", str(error)
    except TaskError as error:
        status, message = "failure", str(error)
    except Exception:
        status, message = "failure", "该阶段发生未预期错误"
    outcome = "failure" if status == "configuration-error" else status
    stats[outcome] += 1
    log(f"{ICONS[outcome]} 阶段 {number} · {title} {message}（{time.monotonic() - started:.2f} 秒）")
    return status


def account(number, row, settings, dry):
    started = time.monotonic()
    log(f"──── 账号 {number} ────")
    stats = Counter()
    service = None
    today = []

    def verify():
        nonlocal service, today
        fields = credentials(row)
        needs_exchange = not fields.get("access_token") and not fields.get("cookie")
        if needs_exchange and not (fields.get("client_id") or settings.shared_client):
            raise ConfigurationError("仅使用刷新令牌或密码时须配置对应的 OAuth 应用凭据")
        if dry:
            return "skipped", "预演已核对凭据格式，未发送登录或查询请求"
        service = Service(fields)
        today = service.authenticate(settings.shared_client)
        for record in today:
            kind = {"0": "运动", "1": "学习"}.get(str(record.get("assType")), "其他")
            score = record.get("score")
            if type(score) is int or type(score) is float and math.isfinite(score):
                log(f"当日记录 · {kind} · 积分 {score}")
            else:
                log(f"当日记录 · {kind}")
        return "success", "登录核验及记录查询完成"

    verification = stage(stats, 1, "核验登录与查询每日记录", verify)
    for index, name in enumerate(settings.names, 2):
        task = TASKS[name]

        def execute():
            if verification in {"failure", "configuration-error"}:
                return "skipped", "账号前置核验未通过"
            if dry:
                detail = f"拟上传 {settings.image_count} 张图片并提交" if task[4] else "拟提交文字打卡"
                return "skipped", f"预演{detail}，未发送"
            if settings.skip_done and task[0] == DAILY_PATH and any(
                str(record.get("assType")) == task[1] for record in today
            ):
                return "alreadyComplete", "已有同类每日记录，跳过提交"
            return punch(service, task, settings.pools.get(name), settings.image_count, settings.fallback)

        stage(stats, index, name, execute)
        if not dry and verification == "success" and index < len(settings.names) + 1 and settings.delay:
            time.sleep(random.uniform(settings.delay * 0.7, settings.delay * 1.3))
    log(f"账号 {number} 统计 {format_stats(stats)}，耗时 {time.monotonic() - started:.2f} 秒")
    return stats, verification == "configuration-error"


def format_stats(stats):
    return (f"总任务 {sum(stats.values())}，成功 {stats['success']}，已完成 {stats['alreadyComplete']}，"
            f"跳过 {stats['skipped']}，失败 {stats['failure']}")


def notification_enabled():
    mode = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode not in {"", "auto"}:
        return mode in ENABLED
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if not selection:
        return False
    path = Path(__file__).resolve()
    names = {CATALOG_ID, path.name}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        if path.is_relative_to(root):
            names.add(path.relative_to(root).as_posix())
    for index, part in enumerate(path.parts):
        if part == "scripts":
            names.add("/".join(path.parts[index + 1:]))
    for selector in re.split(r"[,;\s]+", selection.strip()):
        if selector in names or ("/" not in selector and fnmatch.fnmatchcase(path.name, selector)):
            return True
    return False


def notification_sender():
    qlapi = globals().get("QLAPI")
    if callable(sender := getattr(qlapi, "systemNotify", None)):
        return sender
    try:
        module = importlib.import_module("notify")
        if callable(sender := getattr(module, "send", None)):
            return sender
    except (Exception, SystemExit):
        pass
    paths = [Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")]
    if directory := os.getenv("QINGLONG_NOTIFY_DIR"):
        paths.insert(0, Path(directory).expanduser() / "notify.py")
    for path in paths:
        try:
            if path.is_file():
                spec = importlib.util.spec_from_file_location("_qinglong_notify", path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                if callable(sender := getattr(module, "send", None)):
                    return sender
        except (Exception, SystemExit):
            continue
    return None


def notify(summary_text, dry):
    if dry:
        return "预演，未发送"
    try:
        if not notification_enabled():
            return "已关闭或未选中"
        with open(os.devnull, "w", encoding="utf-8") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                sender = notification_sender()
                if sender is None:
                    return "不可用"
                outcome = sender(TITLE, summary_text)
        return "发送失败" if outcome is False else "已调用通知"
    except (Exception, SystemExit):
        return "发送失败"


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = Arguments(description="足下成长登录核验与按需打卡", allow_abbrev=False)
    parser.add_argument("--dry-run", action="store_true", help="完全离线预演")
    parser.add_argument("--check", action="store_true", help="只查询登录态和每日记录")
    parser.add_argument("-t", "--types", help="逗号分隔的打卡类型，或 all")
    parser.add_argument("-i", "--images", action="append", help="显式指定图片目录或文件，可重复")

    started = time.monotonic()
    begin = datetime.now().astimezone()
    rows, results = [], []
    config_error = False
    interrupted = unexpected = False
    account_config_errors = 0
    dry = "--dry-run" in sys.argv[1:] or os.getenv("PUNCH_DRY_RUN", "").strip().lower() in ENABLED
    if "-h" in sys.argv[1:] or "--help" in sys.argv[1:]:
        parser.print_help()
        return 0
    log(f"════════ {TITLE} ════════")
    log(f"开始时间 {begin.isoformat(timespec='seconds')}")
    log(f"运行模式 {'断网预演' if dry else '实际执行'}")
    config_started = time.monotonic()
    log("阶段 0 · 核对运行配置")
    try:
        try:
            rows = account_rows()
        finally:
            log(f"账号总数 {len(rows)}")
        args = parser.parse_args()
        env_bool("PUNCH_DRY_RUN", False)
        if not rows:
            raise ConfigurationError("请在 PUNCH_ACCOUNTS 填写账号凭据，每行一个账号")
        settings = configure(args, dry)
        log(f"✅ 阶段 0 · 配置核对完成（{time.monotonic() - config_started:.2f} 秒）")
        for index, row in enumerate(rows, 1):
            stats, bad_credentials = account(index, row, settings, dry)
            results.append(stats)
            account_config_errors += bad_credentials
    except ConfigurationError as error:
        config_error = True
        log(f"❌ 阶段 0 · 配置错误 · {error}（{time.monotonic() - config_started:.2f} 秒）")
    except KeyboardInterrupt:
        log("⚠️ 运行中断")
        interrupted = True
    except Exception:
        log("❌ 运行发生未预期错误")
        unexpected = True

    successes = sum(not item["failure"] for item in results) if not dry else 0
    previewed = sum(not item["failure"] for item in results) if dry else 0
    failed = len(rows) - successes - previewed
    totals = Counter()
    for item in results:
        totals.update(item)
    if interrupted:
        status, label, exit_code = "failure", "已中断", 130
    elif unexpected:
        status, label, exit_code = "failure", "失败", 1
    elif config_error or rows and account_config_errors == len(rows):
        status, label, exit_code = "configuration-error", "配置错误", 2
    elif failed:
        status, label, exit_code = ("partial-failure", "部分失败", 1) if successes or previewed else (
            "failure", "失败", 1)
    elif dry:
        status, label, exit_code = "dry-run", "预演完成", 0
    else:
        status, label, exit_code = "success", "成功", 0
    task_stats = f"账号总数 {len(rows)}，成功 {successes}，失败 {failed}，预演 {previewed}"
    footer, _ = random_text(dry_run=dry or status == "configuration-error", timeout=3.0)
    notification = notify(f"{label}\n{task_stats}\n{format_stats(totals)}\n{footer}", dry)
    finished = datetime.now().astimezone()
    elapsed = round(time.monotonic() - started, 2)
    log("────────────────────────────")
    log(f"任务统计 {task_stats}")
    log(f"子任务统计 {format_stats(totals)}")
    log(f"通知状态 {notification}")
    log(f"完成时间 {finished.isoformat(timespec='seconds')}，总耗时 {elapsed:.2f} 秒")
    log(f"最终状态 {label}")
    summary = {
        "status": status, "mode": "dry-run" if dry else "live", "exitCode": exit_code,
        "accounts": {"total": len(rows), "success": successes, "failure": failed, "previewed": previewed},
        "tasks": {key: totals[key] for key in ICONS},
        "elapsedSeconds": elapsed, "notification": notification,
        "startedAt": begin.isoformat(timespec="seconds"), "finishedAt": finished.isoformat(timespec="seconds"),
    }
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
