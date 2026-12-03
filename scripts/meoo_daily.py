#!/usr/bin/env python3
# name: Meoo（秒悟）每日登录积分
# cron: 9 11 * * *
# SPDX-License-Identifier: MIT
# Copyright (c) the Meoo-Daily contributors (L0NE-6/Meoo-Daily).
# 上游 https://github.com/L0NE-6/Meoo-Daily/tree/f429b90f1cdea95438e3cc372c872ebc01e854d5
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
"""领取 Meoo 每日登录积分，或在离线模式检查账号配置。

在 meoo.com 登录后，用浏览器开发者工具的「网络」面板查看发往 meoo.com
的请求，复制请求头 Cookie 的完整值。在青龙设置 MEOO_COOKIES，每个非空行
填写「备注|Cookie」。旧变量 MEOO_COOKIE 可保存单账号的完整 Cookie。
MEOO_DRY_RUN=1、--status 和位置参数 status 均为离线预演。
默认执行的积分初始化 GET 会尝试领取积分。
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import fnmatch
import json
import math
import os
import re
import subprocess
import sys
from datetime import datetime
from http.client import HTTPException
from pathlib import Path
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


_QL_LOG_TITLE = 'Meoo（秒悟）每日登录积分'
_QL_LOG_MODE_VARS = ('MEOO_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), (), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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




TITLE = "Meoo（秒悟）每日登录积分"
CATALOG_ID = "1c4d5a1a1eabafaa"
API_URL = "https://meoo.com/api/mc/entitlement/init"
HEADERS = {
    "Accept": "application/json",
    "Referer": "https://meoo.com/",
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/147.0.0.0 Safari/537.36"
    ),
}
TIMEOUT = 20
MAX_RESPONSE = 256 * 1024
ALREADY_GRANTED = "ALREADY_GRANTED_TODAY"
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
IDENTITY_FIELDS = ("nickname", "nickName", "username", "userName",
                   "displayName", "display_name", "publicUid", "public_uid", "uid")
PHONE_PATTERN = r"\+?\d[\d ()-]{8,}\d"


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
    def __init__(self, message, account_count=0):
        super().__init__(message)
        self.account_count = account_count


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigError("命令行参数无效，可使用 --help 查看帮助")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http_json(url, headers, body=None):
    if body is not None:
        body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = {**headers, "Content-Type": "application/json"}
    request = Request(url, data=body, headers=headers)
    opener = build_opener(ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            status = response.status
            raw = response.read(MAX_RESPONSE + 1)
    except HTTPError as exc:
        with exc:
            return exc.code, None
    if len(raw) > MAX_RESPONSE:
        return status, None
    try:
        return status, json.loads(raw)
    except (ValueError, RecursionError):
        return status, None


def load_accounts(env):
    multi = env.get("MEOO_COOKIES", "").strip()
    lines = [line.strip() for line in multi.split("\n") if line.strip()]
    if multi:
        accounts = []
        for index, line in enumerate(lines, 1):
            note, delimiter, cookie = (part.strip() for part in line.partition("|"))
            if not delimiter or not note or not cookie:
                raise ConfigError(
                    f"MEOO_COOKIES 第 {index} 个非空行须填写「备注|Cookie」",
                    len(lines),
                )
            accounts.append((note, cookie))
    else:
        single = env.get("MEOO_COOKIE", "").strip()
        if not single:
            raise ConfigError("未配置 MEOO_COOKIES 或 MEOO_COOKIE")
        accounts = [("默认账号", single)]
    for index, (_, cookie) in enumerate(accounts, 1):
        if re.search(r"[\x00-\x1f\x7f]", cookie) or any(
            ord(char) > 255 for char in cookie
        ):
            raise ConfigError(f"账号 {index} 的 Cookie 含无效请求头字符", len(accounts))
    return accounts


def credential_values(env, accounts):
    cookies = [cookie for _, cookie in accounts]
    cookies.append(env.get("MEOO_COOKIE", "").strip())
    values = [*cookies, env.get("PUSHPLUS_TOKEN", "").strip(),
              env.get("QYWX_WEBHOOK", "").strip()]
    for cookie in cookies:
        for item in cookie.split(";"):
            value = item.partition("=")[2].strip()
            values.extend((value, value.strip('"')))
    values.append(parse_wecom_key(env.get("QYWX_WEBHOOK", "").strip()))
    return {value for value in values if value}


def visible(value, secrets):
    if not value or any(not char.isprintable() for char in value):
        return False
    return not any(
        secret == value or (len(secret) >= 6 and secret in value)
        for secret in secrets
    )


def account_identity(payload, data, secrets):
    for container in (data.get("user"), data.get("profile"), data, payload.get("user"), payload):
        if not isinstance(container, dict):
            continue
        for field in IDENTITY_FIELDS:
            value = container.get(field)
            if field in {"publicUid", "public_uid", "uid"} and type(value) is int:
                value = str(value) if 0 <= value < 10**32 else ""
            if isinstance(value, str) and visible(value, secrets):
                if field not in {"publicUid", "public_uid", "uid"} and re.fullmatch(
                    PHONE_PATTERN, value
                ):
                    continue
                return value
    return None


def optional_number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    if not math.isfinite(number):
        return None
    return int(number) if number.is_integer() else number


def result(note, mode, code, message, status=None, **details):
    record = {
        "account": note,
        "mode": mode,
        "result": code,
        "ok": code in {"GRANTED", "ALREADY_GRANTED", "DRY_RUN"},
        "message": message,
        "http_status": status,
        "granted": code == "GRANTED",
        "amount": None,
        "balance_after": None,
        "skip_reason": "",
    }
    record.update(details)
    return record


def check_response(note, mode, status, payload, secrets):
    if status in (401, 403):
        return result(note, mode, "AUTH_EXPIRED", f"Cookie 可能已失效（HTTP {status}）", status)
    if 300 <= status < 400:
        return result(note, mode, "REDIRECT", f"接口发生重定向（HTTP {status}）", status)
    if not 200 <= status < 300:
        return result(note, mode, "HTTP_ERROR", f"接口请求失败（HTTP {status}）", status)
    if payload is None:
        return result(note, mode, "INVALID_JSON", "接口响应不是有效的限长 JSON", status)
    if not isinstance(payload, dict):
        return result(note, mode, "INVALID_RESPONSE", "接口 JSON 顶层不是对象", status)
    if "success" in payload and payload["success"] is not True:
        return result(note, mode, "BUSINESS_ERROR", "接口返回业务失败", status)
    data = payload.get("data")
    if not isinstance(data, dict):
        return result(note, mode, "INVALID_RESPONSE", "接口响应缺少 data 对象", status)

    identity = account_identity(payload, data, secrets)
    balance = optional_number(data.get("dailyLoginBalanceAfter"))
    amount = optional_number(data.get("dailyLoginGrantAmount"))
    granted = data.get("dailyLoginGranted") is True
    skip = data.get("dailyLoginSkipReason")
    already = isinstance(skip, str) and skip.strip() == ALREADY_GRANTED
    balance_text = f"，余额 {balance}" if balance is not None else ""
    if granted:
        amount_text = f"，获得 {amount} 积分" if amount is not None else ""
        record = result(note, mode, "GRANTED", f"每日登录积分领取成功{amount_text}{balance_text}",
                        status, amount=amount, balance_after=balance)
    elif already:
        record = result(note, mode, "ALREADY_GRANTED", f"今日积分已领取{balance_text}",
                        status, balance_after=balance)
    else:
        record = result(note, mode, "NOT_GRANTED", "接口未确认领取或今日已领",
                        status, amount=amount, balance_after=balance)
    if already:
        record["skip_reason"] = ALREADY_GRANTED
    if identity is not None:
        record["identity"] = identity
    return record


def run_account(note, cookie, mode, dry_run, secrets):
    if dry_run:
        return result(note, mode, "DRY_RUN", "账号格式校验通过，已跳过领取请求")
    try:
        status, payload = http_json(API_URL, {**HEADERS, "Cookie": cookie})
    except (URLError, OSError, ValueError, HTTPException):
        return result(note, mode, "NETWORK_ERROR", "接口连接或读取失败")
    return check_response(note, mode, status, payload, secrets)


def parse_wecom_key(value):
    if not value:
        return ""
    try:
        if not value.startswith("https://"):
            return value if re.fullmatch(r"[A-Za-z0-9_-]+", value) else ""
        parts = urlsplit(value)
        if (parts.netloc != "qyapi.weixin.qq.com"
                or parts.path != "/cgi-bin/webhook/send" or parts.fragment):
            return ""
        query = parse_qs(parts.query, strict_parsing=True)
        if query.keys() == {"key"} and len(query["key"]) == 1:
            key = query["key"][0]
            return key if re.fullmatch(r"[A-Za-z0-9_-]+", key) else ""
    except ValueError:
        pass
    return ""


def notification_match(selectors):
    path = Path(__file__).resolve()
    names = {CATALOG_ID, path.name}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            names.add(path.relative_to(root).as_posix())
        except ValueError:
            pass
    return any(
        fnmatch.fnmatchcase(name, selector)
        for selector in re.split(r"[,;\s]+", selectors) if selector
        for name in names
    )


# 在独立进程中运行青龙通知，限制耗时且不转发通知模块的输出。
NOTIFY_RUNNER = """
import importlib.util
import sys
from pathlib import Path

title, body, configured_dir = sys.argv[1:]
try:
    from notify import send
except (ImportError, AttributeError):
    directories = [configured_dir, "/ql/data/scripts", "/ql/scripts"]
    for directory in filter(None, directories):
        path = Path(directory) / "notify.py"
        if path.is_file():
            sys.path.insert(0, str(path.parent))
            spec = importlib.util.spec_from_file_location("notify", path)
            module = importlib.util.module_from_spec(spec)
            sys.modules["notify"] = module
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            if callable(send):
                break
    else:
        sys.exit(3)
if not callable(send):
    sys.exit(3)
if send(title, body) is False:
    sys.exit(1)
"""


def qinglong_notify(body, env):
    child_env = {key: value for key, value in env.items()
                 if key not in {"MEOO_COOKIES", "MEOO_COOKIE"}}
    try:
        process = subprocess.run(
            [sys.executable, "-c", NOTIFY_RUNNER, TITLE, body,
             env.get("QINGLONG_NOTIFY_DIR", "")],
            cwd=Path(__file__).resolve().parent, env=child_env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=TIMEOUT, check=False,
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        return "失败"
    return {0: "成功", 3: "不可用"}.get(process.returncode, "失败")


def legacy_notify(channel, body, credential):
    headers = {"Accept": "application/json"}
    if channel == "pushplus":
        url = "https://www.pushplus.plus/send"
        request = {"token": credential, "title": TITLE, "content": body, "template": "txt"}
    else:
        key = parse_wecom_key(credential)
        if not key:
            return "配置无效"
        url = "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?" + urlencode({"key": key})
        request = {"msgtype": "text", "text": {"content": f"{TITLE}\n{body}"}}
    try:
        status, response = http_json(url, headers, request)
    except (URLError, OSError, ValueError, HTTPException):
        return "失败"
    if not 200 <= status < 300 or not isinstance(response, dict):
        return "失败"
    if channel == "pushplus":
        ok = str(response.get("code")) == "200"
    else:
        ok = type(response.get("errcode")) is int and response["errcode"] == 0
    return "成功" if ok else "失败"


def notifications(body, env, dry_run):
    switch = env.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in DISABLED:
        return "已关闭", []
    selectors = env.get("QINGLONG_NOTIFY_SCRIPTS")
    selected = notification_match(selectors) if selectors is not None else switch in ENABLED
    legacy = []
    if selectors is None or selected:
        for channel, key in (("pushplus", "PUSHPLUS_TOKEN"), ("qywx", "QYWX_WEBHOOK")):
            credential = env.get(key, "").strip()
            if credential:
                legacy.append((channel, credential))
    if dry_run:
        return "离线预演，未发送", []
    if not selected and not legacy:
        return "未选中通知渠道", []

    channels = []
    if selected:
        state = qinglong_notify(body, env)
        channels.append({"channel": "qinglong", "ok": state == "成功", "message": state})
    for channel, credential in legacy:
        state = legacy_notify(channel, body, credential)
        channels.append({"channel": channel, "ok": state == "成功", "message": state})
    state = "，".join(f"{item['channel']} {item['message']}" for item in channels)
    return state, channels


def now():
    return datetime.now().astimezone()


def timeline(message):
    _ql_log_print(f"[{now():%H:%M:%S}] {message}", flush=True)


def as_json(record):
    return json.dumps(record, ensure_ascii=False, sort_keys=True)


def emit(record):
    print(as_json(record), flush=True)


def main(argv=None, *, env=None):
    env = os.environ if env is None else env
    start = now()
    started = monotonic()
    dry_run = env.get("MEOO_DRY_RUN", "").strip().lower() in ENABLED
    mode = "checkin"
    accounts = []
    records = []
    total = 0
    error = None
    parser = Parser(description="领取 Meoo 每日登录积分。状态模式仅离线校验配置。")
    parser.add_argument("--status", action="store_true", help="离线校验配置")
    parser.add_argument("action", nargs="?", choices=("status",), help=argparse.SUPPRESS)
    try:
        args = parser.parse_args(argv)
        if args.status or args.action == "status":
            mode = "status"
            dry_run = True
        accounts = load_accounts(env)
        total = len(accounts)
    except ConfigError as exc:
        error = str(exc)
        total = exc.account_count

    _ql_log_print(f"======== {TITLE} ========", flush=True)
    _ql_log_print(f"开始时间 {start.isoformat(timespec='seconds')}", flush=True)
    _ql_log_print(f"运行模式 {'离线预演' if dry_run else '每日领取'}，账号总数 {total}", flush=True)
    timeline(f"阶段 1 参数检查（{monotonic() - started:.2f} 秒）")
    action = "校验账号配置" if dry_run else "每日积分领取"
    if error is not None:
        timeline(f"❌ {error}")
        emit({"mode": mode, "result": "CONFIG_ERROR", "ok": False, "message": error})
    else:
        timeline("✅ 参数检查通过")
        secrets = credential_values(env, accounts)
        for index, (note, cookie) in enumerate(accounts, 1):
            if not visible(note, secrets) or re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", note):
                note = f"账号 {index}"
            stage_start = monotonic()
            timeline(f"账号 {index}/{total}（{note}） 阶段 2 {action}开始")
            record = run_account(note, cookie, mode, dry_run, secrets)
            records.append(record)
            code = record["result"]
            counts = (int(code == "GRANTED"), int(code == "ALREADY_GRANTED"),
                      int(code == "DRY_RUN"), int(not record["ok"]))
            icon = {"GRANTED": "✅", "ALREADY_GRANTED": "☑️", "DRY_RUN": "⏭️"}.get(code, "❌")
            identity = f" · 官方身份 {record['identity']}" if "identity" in record else ""
            timeline(f"{icon} 账号 {index} 阶段 2 {record['message']}{identity}"
                     f"（{monotonic() - stage_start:.2f} 秒）")
            timeline(f"账号 {index} 统计 · 总任务 1，成功 {counts[0]}，已完成 {counts[1]}，"
                     f"跳过 {counts[2]}，失败 {counts[3]}，耗时 {monotonic() - stage_start:.2f} 秒")
            emit(record)

    granted = sum(item["result"] == "GRANTED" for item in records)
    already = sum(item["result"] == "ALREADY_GRANTED" for item in records)
    skipped = sum(item["result"] == "DRY_RUN" for item in records)
    task_failed = sum(not item["ok"] for item in records)
    successful = granted + already + skipped
    failed = total - successful
    exit_code = 2 if error is not None else int(failed > 0)
    if error is not None:
        state, label = "configuration-error", "配置错误"
    elif failed:
        state, label = ("partial-failure", "部分失败") if successful else ("failure", "失败")
    elif dry_run:
        state, label = "dry-run", "离线预演通过"
    else:
        state, label = "success", "成功"

    notification_body = (
        f"状态 {label}\n账号总数 {total}，成功 {successful}，失败 {failed}\n"
        f"领取 {granted}，已领 {already}，预演跳过 {skipped}"
    )
    notify_start = monotonic()
    timeline("阶段 3 处理任务通知")
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification_state, channels = notifications((notification_body + "\n" + _ql_run_footer), env, dry_run)
    timeline(f"通知状态 {notification_state}（{monotonic() - notify_start:.2f} 秒）")

    finish = now()
    elapsed = round(monotonic() - started, 2)
    _ql_log_print("----------------------------------------", flush=True)
    _ql_log_print(f"账号结果 · 总数 {total}，成功 {successful}，失败 {failed}", flush=True)
    _ql_log_print(f"子任务结果 · 总数 {len(records)}，成功 {granted}，已完成 {already}，"
          f"跳过 {skipped}，失败 {task_failed}", flush=True)
    _ql_log_print(f"完成时间 {finish.isoformat(timespec='seconds')}，耗时 {elapsed:.2f} 秒", flush=True)
    _ql_log_print(f"最终状态 {label}，通知 {notification_state}", flush=True)

    if error is None:
        legacy_summary = {"mode": mode, "result": "SUMMARY", "ok": exit_code == 0,
                          "total": total, "granted": granted, "already_granted": already,
                          "failed": failed}
        if dry_run:
            legacy_summary["dry_run"] = skipped
        if channels:
            legacy_summary["notifications"] = channels
        emit(legacy_summary)

    if exit_code == 0:
        print("MEOO_DRY_RUN_OK" if dry_run else "MEOO_CHECKIN_OK", flush=True)
    summary = {"status": state, "mode": mode, "dry_run": dry_run, "ok": exit_code == 0,
               "exit_code": exit_code, "total": total, "success": successful, "failed": failed,
               "tasks": {"total": len(records), "success": granted, "already_complete": already,
                         "skipped": skipped, "failed": task_failed},
               "elapsed_seconds": elapsed, "finished_at": finish.isoformat(timespec="seconds"),
               "notification": notification_state}
    _ql_log_print("TASK_SUMMARY=" + as_json(summary), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
