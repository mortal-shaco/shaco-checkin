#!/usr/bin/env python3
# name: 塔吉多游戏签到与奖励状态
# cron: 0 1 * * *
# SPDX-License-Identifier: MIT
# Sources: Candy-QAQ/NTE-Auto-Sign and SkyBlue997/tjd-daily.
# Copyright (c) 2023 xxyz30
# Copyright (c) 2026 海空蒼
# MIT License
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
"""使用本人从塔吉多官方活动页取得的 H5 会话办理游戏签到和奖励查询。

原 TJD 每天 02:24 的任务改用本脚本的 --mode tjd。
"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
from contextlib import contextmanager
from datetime import datetime
import fcntl
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from zoneinfo import ZoneInfo

# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request


_QL_LOG_TITLE = '塔吉多游戏签到与奖励状态'
_QL_LOG_MODE_VARS = ('TAJIDUO_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('accountStatistics',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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

TITLE = "塔吉多游戏签到与奖励状态"
CATALOG = "6919295133257387"
BASE = "https://bbs-api.tajiduo.com"
ORIGIN = "https://webstatic.tajiduo.com"
DEFAULT_TZ = ZoneInfo("Asia/Shanghai")
TRUE = {"1", "true", "yes", "on"}
FALSE = {"", "0", "false", "no", "off"}
COUNTS = ("success", "alreadyComplete", "skipped", "failed")
ICON = {"success":"✅", "alreadyComplete":"☑️", "skipped":"⏭️", "failed":"❌"}

def notice_selected(env):
    mode = env.get("QINGLONG_NOTIFY", "").strip().lower()
    if mode in TRUE:
        return True
    if mode in FALSE - {""} or mode not in {"", "auto"}:
        return False
    identities = (CATALOG, TITLE, "nte", "nte.py", "scripts/nte.py", "e096ba77bcda7172", "tjd_daily.py", "scripts/tjd_daily.py")
    return any(fnmatch.fnmatchcase(item.casefold(), pattern.casefold())
               for pattern in re.split(r"[,;\s]+", env.get("QINGLONG_NOTIFY_SCRIPTS", "")) if pattern
               for item in identities)


def deliver(command, payload, env):
    try:
        result = subprocess.run(command, env=env, input=payload, text=True, timeout=20,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def notice(env, body, offline):
    if not notice_selected(env):
        return "disabled"
    if offline:
        return "dry-run"
    folders = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if directory := env.get("QINGLONG_NOTIFY_DIR", "").strip():
        folders.insert(0, Path(directory).resolve())
    child_env = {key:value for key,value in env.items()
                 if not key.upper().startswith(("NTE_", "TJD_", "TGD_", "TAJIDUO_")) and key.upper() != "TOKEN"}
    payload = json.dumps({"title":TITLE,"body":body}, ensure_ascii=False)
    runner = """
import importlib.util
import json
import sys
sys.path.insert(0, sys.argv[2])
if sys.argv[1]:
    spec=importlib.util.spec_from_file_location('qinglong_notify', sys.argv[1])
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
else:
    import notify as module
data=json.load(sys.stdin)
if module.send(data['title'],data['body']) is False:
    sys.exit(1)
"""
    hooks = dict.fromkeys(["", *(str(folder/"notify.py") for folder in folders if (folder/"notify.py").is_file())])
    for hook in hooks:
        if deliver([sys.executable,"-c",runner,hook,str(Path(__file__).resolve().parent)],payload,child_env):
            return "sent"
    node=shutil.which("node",path=env.get("PATH"))
    if node:
        sender=("const a=JSON.parse(require('fs').readFileSync(0,'utf8'));"
                "Promise.resolve(require(process.argv[1]).sendNotify(a.title,a.body))"
                ".then(ok=>{if(ok===false)process.exitCode=1}).catch(()=>process.exitCode=1);")
        for hook in dict.fromkeys(folder/"sendNotify.js" for folder in folders):
            if hook.is_file() and deliver([node,"-e",sender,str(hook)],payload,child_env):
                return "sent"
    return "unavailable"




class SafeError(Exception):
    """Sanitized configuration or business failure."""


class ServiceStop(SafeError):
    """The platform requires authentication or requests that clients pause."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ServiceStop("塔吉多要求重新登录，请在官方页面办理")


class Arguments(argparse.ArgumentParser):
    def error(self, _message):
        raise SafeError("命令行参数无效，请查看 --help")


def log(message):
    _ql_log_print(f"[{datetime.now(DEFAULT_TZ):%H:%M:%S}] {message}",flush=True)


def flag(env,key):
    value=env.get(key,"").strip().lower()
    if value in TRUE:
        return True
    if value in FALSE:
        return False
    raise SafeError(f"{key} 必须为布尔值")


def perform(stats,name,process,details=None):
    began=time.monotonic()
    stage=f"阶段 {sum(stats.values())+1} · {name}"
    log(f"⏳ {stage} 开始")
    state,reason="failed","未确认业务"
    try:
        state,reason,result=process()
        return result
    except SafeError as error:
        reason=str(error)
        raise
    finally:
        stats[state]+=1
        if details is not None:
            details.append(f"{ICON[state]} {stage} · {reason}")
        log(f"{ICON[state]} {stage}；{reason}；耗时 {time.monotonic()-began:.3f} 秒")


def call(endpoint, token, fields, write=False):
    if endpoint not in {"signin/state","sign/rewards","sign"} or write != (endpoint=="sign"):
        raise SafeError("仅支持已核对的塔吉多官网游戏路由")
    url=f"{BASE}/apihub/awapi/{endpoint}"
    headers={"Accept":"application/json","Authorization":token,"Origin":ORIGIN,"Referer":ORIGIN+"/"}
    body=None
    if write:
        headers["Content-Type"]="application/json"
        body=json.dumps(fields,separators=(",",":")).encode("utf-8")
    else:
        url+="?"+urlencode(fields)
    request=Request(url,data=body,headers=headers,method="POST" if write else "GET")
    try:
        with build_opener(ProxyHandler({}),NoRedirect()).open(request,timeout=20) as result:
            status=result.status
            raw=result.read(262_145)
    except HTTPError as error:
        status=error.code
        error.close()
        raw=b""
    except (OSError,URLError):
        raise SafeError("官网请求失败或超时") from None
    if status in {401,402,403,412,418,429,503}:
        raise ServiceStop(f"塔吉多 HTTP {status}，请在官方页面核对会话或服务状态")
    if len(raw)>262_144:
        raise SafeError("官网回执超过大小限制")
    if raw.lstrip().startswith(b"<"):
        raise ServiceStop("服务返回登录或验证页面")
    try:
        payload=json.loads(raw)
    except (ValueError,UnicodeError,RecursionError):
        raise SafeError("官网回执无法解析") from None
    if not isinstance(payload,dict):
        raise SafeError("官网回执结构无效")
    code=payload.get("code")
    text=payload.get("message") or payload.get("msg")
    if str(code) in {"401","402","403","429","503","4011"} or (
        isinstance(text,str) and re.search(r"验证码|安全验证|重新登录|登录失效|限流|请求频繁|风控|captcha",text,re.I)
    ):
        raise ServiceStop("塔吉多要求会话验证或限制访问")
    if write and status==200 and code==5052:
        return code,payload.get("data")
    if status!=200 or type(code) is not int or code!=0 or payload.get("ok") is False:
        raise SafeError("官网未确认业务回执")
    return code,payload.get("data")


def game_state(token, game):
    _,info=call("signin/state",token,{"gameId":game})
    if not isinstance(info,dict):
        raise SafeError("官方游戏签到状态缺失")
    signed=info.get("todaySign")
    days=info.get("days")
    if type(signed) not in {bool,int} or signed not in {0,1} or type(days) is not int or days<0:
        raise SafeError("官方游戏签到状态或连签天数无效")
    return bool(signed),days


def ledger_path(env):
    configured = env.get("TAJIDUO_STATE_FILE", "").strip()
    return Path(configured).expanduser() if configured else Path(__file__).with_name(".tajiduo_h5_state.json")


def save_sign_ledger(path, day, pending):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump({"day":day,"submitted":sorted(pending)},stream,separators=(",",":"))
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


@contextmanager
def protect_sign(path, scopes):
    lock = path.with_name(path.name + ".lock")
    try:
        with os.fdopen(os.open(lock, os.O_CREAT | os.O_RDWR, 0o600), "rb") as handle:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            day = datetime.now(DEFAULT_TZ).date().isoformat()
            record = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
            if not isinstance(record, dict):
                raise ValueError
            seen = record.get("submitted",[]) if record.get("day")==day else []
            if not isinstance(seen,list) or any(not isinstance(key,str) for key in seen):
                raise ValueError
            digests = {hashlib.sha256(json.dumps(scope).encode()).hexdigest() for scope in scopes}
            if not digests.isdisjoint(seen):
                raise SafeError("今日已有签到请求，状态尚未确认；请在官方活动页核对")
            save_sign_ledger(path,day,set(seen)|digests)
            yield
    except (OSError,ValueError,RecursionError):
        raise SafeError("本地签到记录不可用，停止提交") from None


def game_sign(token,game,roles,signed,path,scopes):
    if signed:
        return "alreadyComplete","官方游戏状态为今日已签到",None
    if len(roles)!=1:
        return "skipped","本人需提供唯一绑定角色；请在官方活动页确认",None
    with protect_sign(path,scopes):
        code,_=call("sign",token,{"gameId":game,"roleId":roles[0]},write=True)
        confirmed,days=game_state(token,game)
    if not confirmed:
        raise SafeError("单次提交后的官方状态未确认已签")
    if code==5052:
        return "alreadyComplete","官方状态复核已签到",days
    return "success","单次签到及官方状态复核成功",days


def game_rewards(token,game,roles,days):
    fields={"gameId":game}
    if len(roles)==1:
        fields["roleId"]=roles[0]
    _,data=call("sign/rewards",token,fields)
    if isinstance(data,dict):
        data=next((data[key] for key in ("items","rewards","list") if isinstance(data.get(key),list)),None)
    if not isinstance(data,list) or any(not isinstance(item,dict) for item in data):
        raise SafeError("官方游戏奖励回执结构无效")
    reward=data[days-1] if 0<days<=len(data) else {}
    title=next((reward[key] for key in ("name","itemName","title") if isinstance(reward.get(key),str)), "")
    title=re.sub(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]"," ",title).strip()
    if any(secret in title for secret in (re.sub(r"^Bearer\s+","",token,flags=re.I),*roles) if secret) or re.search(
        r"(?<!\d)1[3-9]\d{9}(?!\d)|(?:authorization|token|cookie)\s*[:=]",title,re.I,
    ):
        title=""
    title=title[:80]
    quantity=next((reward[key] for key in ("num","count","quantity") if type(reward.get(key)) is int),None)
    detail=f"奖励列表 {len(data)} 项"
    if title:
        detail+=f"；对应奖励 {title}"+(f" ×{quantity}" if quantity is not None and quantity>=0 else "")
    return "success",detail,None


def text(value):
    if value is None:
        return ""
    if type(value) not in {str,int}:
        raise SafeError("账号字段格式无效")
    result=str(value).strip()
    if any(ord(char)<32 or ord(char)==127 for char in result):
        raise SafeError("账号字段包含无效字符")
    return result


def keys(values):
    if isinstance(values,list):
        fields=values
    else:
        fields=text(values).split(",")
    parsed=tuple(dict.fromkeys(text(item) for item in fields if text(item)))
    if any(not re.fullmatch(r"[0-9]{1,25}",item) for item in parsed):
        raise SafeError("游戏和角色编号必须是官方数字编号")
    return parsed


def parse_nte(env):
    raw=env.get("NTE_TOKEN","").strip() or env.get("TOKEN","").strip()
    for line in raw.splitlines():
        line=line.strip()
        if not line:
            continue
        if not line.startswith(("{","[")):
            yield {"refreshToken":line}
        else:
            try:
                yield json.loads(line)
            except (ValueError,RecursionError):
                yield None


def parse_canonical(env, profile, chosen_account):
    default_source = "nte" if profile=="all" else profile
    for line in env.get("TAJIDUO_ACCOUNTS","").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if not isinstance(row,dict) or row.get("mode") not in ("nte","tjd","both"):
                raise ValueError
        except (ValueError,RecursionError):
            yield (default_source,None)
            continue
        mode = row["mode"]
        if profile!="all" and mode not in (profile,"both"):
            continue
        if chosen_account and row.get("name")!=chosen_account:
            continue
        if not row.get("accessToken") or not row.get("gameId"):
            yield (default_source,None)
            continue
        yield (profile if profile!="all" else "tjd" if mode=="tjd" else "nte",row)


def load_tjd(env, path):
    raw=env.get("TJD_ACCOUNTS","").strip()
    if raw:
        try:
            result=json.loads(raw)
            return result if isinstance(result,list) else [result]
        except (ValueError,RecursionError):
            results=[]
            for line in raw.splitlines():
                if line.strip():
                    try:
                        results.append(json.loads(line))
                    except (ValueError,RecursionError):
                        results.append(None)
            return results
    if env.get("TJD_TOKEN","").strip():
        optional={key:env.get(f"TJD_{key.upper()}","").splitlines() for key in ("uid","name","deviceid")}
        tokens=[item.strip() for item in env["TJD_TOKEN"].splitlines() if item.strip()]
        return [
            {"token":token,**{key:values[index] for key,values in optional.items() if index<len(values)}}
            for index,token in enumerate(tokens)]
    if not path.is_file():
        return []
    try:
        with path.open("rb") as file:
            raw=file.read(1_048_577)
        if len(raw)>1_048_576:
            raise ValueError
        data=json.loads(raw)
        result=data.get("accounts",[data]) if isinstance(data,dict) else data
        if not isinstance(result,list):
            raise ValueError
        return result
    except (OSError,ValueError,UnicodeError,RecursionError):
        raise SafeError("原 TJD 本地配置格式不符") from None


def account(row,source,env):
    if not isinstance(row,dict):
        raise SafeError("账号须使用旧版会话或单行 JSON 对象")
    token=text(row.get("accessToken") or row.get("access_token") or row.get("Authorization")
               or (row.get("token") if source=="tjd" else ""))
    if token and not token.isascii():
        raise SafeError("本人 H5 会话格式无效")
    refresh=text(row.get("refreshToken") or (row.get("token") if source=="nte" else ""))
    cloud=row.get("cloud") or {}
    if not isinstance(cloud,dict):
        raise SafeError("旧云异环账户需使用 JSON 对象")
    cloud_token=text(row.get("cloudToken") or row.get("cloud_token") or cloud.get("token"))
    cloud_user=text(row.get("cloudUserId") or row.get("cloud_user_id") or row.get("cloudUid") or cloud.get("userId") or cloud.get("uid"))
    if bool(cloud_token)!=bool(cloud_user):
        raise SafeError("旧云异环账号字段需成对填写")
    if not (token or refresh or cloud_token):
        raise SafeError("缺少本人 H5 会话或旧配置字段")
    possible_games=keys(row.get("gameId") or row.get("game_id") or env.get("TGD_GAME_ID") or
                        env.get("TGD_SIGN_GAME_IDS") or "1289")
    if len(possible_games)!=1:
        raise SafeError("请为本账号明确设置唯一 gameId；自动切换游戏编号已停止")
    roles=keys(row.get("roleIds") or row.get("role_ids") or row.get("roleId") or "")
    if env.get("TGD_ROLE_IDS"):
        roles=tuple(dict.fromkeys([*roles,*keys(env["TGD_ROLE_IDS"])]))
    user=text(row.get("uid"))
    return dict(token=token,refresh=bool(refresh),cloud=bool(cloud_token),cloud_id=cloud_user,
                game=possible_games[0],roles=roles,user=user)


def actions(env,args,source):
    if args.only:
        return {args.only}
    return set(("signin","gamesign") if source=="nte" else (
        part for item in env.get("TJD_TASKS","signin,gamesign,browse").split(",") if (part:=item.strip())))


MANUAL = {
    "signin":"社区签到和币值请在塔吉多官方任务中心办理",
    "browse":"请在官方社区按本人实际阅读办理",
    "like":"请在官方界面由本人选择内容和点赞",
    "share":"请在官方界面由本人有意选择分享目标",
}


def describe(stats,prefix,label,reason,details):
    perform(stats,f"{prefix} {label}",lambda:("skipped",reason,None),details)


def main(argv=None, env=None):
    env=os.environ if env is None else env
    began=time.monotonic()
    started=datetime.now(DEFAULT_TZ)
    dry=any(env.get(key,"").strip().lower() in TRUE for key in ("TAJIDUO_DRY_RUN","NTE_DRY_RUN","TJD_DRY_RUN"))
    config_error=""
    profile=""
    rows=[]
    try:
        parser=Arguments(description=__doc__)
        parser.add_argument("--mode",choices=("scheduled","nte","tjd","all"),default="nte",
                            help="默认处理原 NTE 排期；原 TJD 排期使用 --mode tjd")
        parser.add_argument("--only",choices=("status","signin","gamesign","browse","like","share"))
        parser.add_argument("--config",default=str(Path(__file__).with_name("tjd_config.json")))
        parser.add_argument("--account")
        parser.add_argument("--no-notify",action="store_true")
        parser.add_argument("--loop",type=int,default=0)
        args=parser.parse_args(argv)
        switches={name:flag(env,name.upper()+"_DRY_RUN") for name in ("nte","tjd")}
        profile="nte" if args.mode=="scheduled" else args.mode
        dry=flag(env,"TAJIDUO_DRY_RUN") or any(switches[name] for name in (("nte","tjd") if profile=="all" else (profile,)))
        if args.loop<0 or env.get("TJD_SHARE_PLATFORM","qq") not in {"qq","wechat","timeline","wb"}:
            raise SafeError("旧间隔或分享平台参数无效")
        rows.extend(parse_canonical(env,profile,args.account if profile!="nte" else None))
        if profile in {"nte","all"}:
            rows.extend(("nte",row) for row in parse_nte(env))
        if profile in {"tjd","all"}:
            selected=load_tjd(env,Path(args.config).expanduser())
            if args.account:
                selected=[row for row in selected if isinstance(row,dict) and row.get("name")==args.account]
            rows.extend(("tjd",row) for row in selected)
        if not rows:
            raise SafeError("所选模式缺少配置账号")
        allowed={"status","gamesign",*MANUAL}
        for source,_ in rows:
            requested=actions(env,args,source)
            if not requested or requested-allowed:
                raise SafeError("旧 TJD_TASKS 含无效动作")
    except SafeError as error:
        config_error=str(error)
    log(f"🚀 {TITLE}；开始时间 {started.isoformat(timespec='seconds')}；模式 {profile or '无计划'}；"
        f"{'断网预演' if dry else '官网本人会话'}；账号 {len(rows)}")
    setup_elapsed=time.monotonic()-began
    if config_error:
        log(f"❌ 阶段 运行配置；{config_error}；耗时 {setup_elapsed:.3f} 秒")
        log(f"📋 账号处理未开始；进度 0/{len(rows)} (0%)")
    else:
        log(f"✅ 阶段 运行配置；模式和账号已加载；耗时 {setup_elapsed:.3f} 秒")
    if env.get("NTE_TOKEN_CACHE","").strip().lower() not in FALSE:
        log("⏭️ 旧令牌轮换缓存不读取及写回，请由本人在官方客户端更新会话")
    blocked=False
    seen=set()
    results=[]
    prepared=[]
    if not config_error:
        for index,(source,row) in enumerate(rows,1):
            try:
                value,error=account(row,source,env),""
            except SafeError as problem:
                value,error=None,str(problem)
            prepared.append((index,source,value,error))
    # A manual-only alias must not suppress the same user's complete H5 configuration.
    prepared.sort(key=lambda item: -int(bool(item[2] and item[2]["token"] and len(item[2]["roles"])==1)))
    for ordinal,(index,source,configured,input_error) in enumerate(prepared,1):
        _ql_log_account_entry(prepared, index)
        account_at=time.monotonic()
        stats=dict.fromkeys(COUNTS,0)
        details=[]
        entry={"account":index,"status":"failed","tasks":stats,"details":details}
        results.append(entry)
        prefix=f"账号 {index}"
        log(f"╭─ 👤 {prefix} · 当前处理 {ordinal}/{len(prepared)} · {source} 模式")
        try:
            if blocked:
                describe(stats,prefix,"授权状态","要求验证后本账号未启动",details)
                entry["status"]="skipped"
                continue
            def input_check():
                if input_error:
                    raise SafeError(input_error)
                return "success","已有配置格式通过",configured
            credentials=perform(stats,f"{prefix} 本地参数",input_check,details)
            token=credentials["token"]
            game=credentials["game"]
            roles=credentials["roles"]
            requested=actions(env,args,source)
            scopes=set()
            if token and requested.intersection({"gamesign","status"}):
                scopes.add(("token",re.sub(r"^Bearer\s+","",token,flags=re.I),game))
                if credentials["user"]:
                    scopes.add(("uid",credentials["user"],game))
            if credentials["cloud"]:
                cloud_scope=("cloud",credentials["cloud_id"])
                if cloud_scope not in seen:
                    describe(stats,prefix,"云异环","在官方云异环查看时长、VIP 与待领资格",details)
                    seen.add(cloud_scope)
            if scopes and not scopes.isdisjoint(seen):
                describe(stats,prefix,"授权会话","同一游戏会话或账号已处理",details)
                entry["status"]="duplicate"
                continue
            seen.update(scopes)
            for mode,reason in MANUAL.items():
                if mode in requested:
                    describe(stats,prefix,mode,reason,details)
            if not requested.intersection({"gamesign","status"}):
                entry["status"]="dry-run" if dry else "manual"
                continue
            if not token:
                describe(stats,prefix,"游戏页会话","请在塔吉多官网游戏活动页正常登录并单独提供本人 accessToken",details)
                entry["status"]="dry-run" if dry else "manual"
                continue
            if dry:
                describe(stats,prefix,"游戏签到与奖励","断网预演，未请求状态、签到或奖励",details)
                entry["status"]="dry-run"
                continue
            def read_state():
                signed,days=game_state(token,game)
                label="今日已签到" if signed else "今日待签到"
                return "success",f"官方当前签到状态已核对，{label}，当前累计 {days} 天",(signed,days)
            signed,days=perform(stats,f"{prefix} 游戏签到状态",read_state,details)
            needs_role="gamesign" in requested and not signed and len(roles)!=1
            if "gamesign" in requested:
                confirmed_days=perform(stats,f"{prefix} 游戏签到",
                                       lambda:game_sign(token,game,roles,signed,ledger_path(env),scopes),details)
                if confirmed_days is not None:
                    days=confirmed_days
            perform(stats,f"{prefix} 奖励列表",lambda:game_rewards(token,game,roles,days),details)
            entry["status"]="manual" if needs_role else "success"
        except ServiceStop as problem:
            blocked=True
            log(f"❌ {prefix}；{problem}")
        except SafeError as problem:
            log(f"❌ {prefix}；{problem}")
        except Exception:
            log(f"❌ {prefix}；未确认业务结果")
        finally:
            elapsed=round(time.monotonic()-account_at,3)
            entry["durationSeconds"]=elapsed
            log(f"╰─ 📋 {prefix}；任务总数 {sum(stats.values())}；成功 {stats['success']}；已完成 {stats['alreadyComplete']}；"
                f"跳过 {stats['skipped']}；失败 {stats['failed']}；耗时 {elapsed:.3f} 秒；"
                f"进度 {ordinal}/{len(prepared)} ({ordinal*100//len(prepared)}%)")
    accounts_total={state:sum(i["status"]==state for i in results) for state in
                    ("success","manual","dry-run","failed","skipped","duplicate")}
    stats_total={key:sum(row["tasks"][key] for row in results) for key in COUNTS}
    code=int(bool(config_error or accounts_total["failed"]))
    status=("configuration-error" if config_error else "service-stopped" if blocked else
            ("partial-failure" if accounts_total["success"] else "failure") if code else
            "dry-run" if dry else "skipped" if not profile else "success" if accounts_total["success"] else "manual-required")
    totals=(f"任务总数 {sum(stats_total.values())}；成功 {stats_total['success']}；已完成 {stats_total['alreadyComplete']}；"
            f"跳过 {stats_total['skipped']}；失败 {stats_total['failed']}")
    counts=(f"账号总数 {len(rows)}；成功 {accounts_total['success']}；需官方办理 {accounts_total['manual']}；"
            f"跳过 {accounts_total['skipped']+accounts_total['duplicate']}；失败 {accounts_total['failed']}；预演 {accounts_total['dry-run']}")
    tail,_=random_text(dry_run=dry or blocked or not bool(profile) or bool(config_error),timeout=3)
    log("⏳ 阶段 通知汇总开始")
    notice_at=time.monotonic()
    summary_lines=[status,totals,counts,*(f"{ICON[key]} {count}" for key,count in stats_total.items())]
    for entry in results:
        summary_lines.extend([f"账号 {entry['account']} · {entry['status']}",*entry["details"]])
    report="\n".join([*summary_lines,tail])
    notification=notice(env,report,dry) if (profile and not config_error and not args.no_notify) else "skipped"
    log(f"📨 阶段 通知汇总；{notification}；耗时 {time.monotonic()-notice_at:.3f} 秒")
    log("📊 "+totals)
    log("📊 "+counts)
    for key,count in stats_total.items():
        log(f"{ICON[key]} {count}")
    ended=datetime.now(DEFAULT_TZ)
    log(f"🏁 完成时间 {ended.isoformat(timespec='seconds')}；状态 {status}；总耗时 {time.monotonic()-began:.3f} 秒")
    _ql_log_print("TASK_SUMMARY="+json.dumps(dict(status=status,mode=profile,accounts=len(rows),accountStatistics=accounts_total,
                                        tasks=stats_total,results=results,notification=notification,exitCode=code),
                                     ensure_ascii=False,separators=(",",":")),flush=True)
    print(tail,flush=True)
    if config_error or dry or blocked or not profile or not args.loop:
        return code
    try:
        options=[]
        raw=iter(argv if argv is not None else sys.argv[1:])
        for value in raw:
            if value=="--loop":
                next(raw,None)
            elif value=="--mode":
                next(raw,None)
            elif not value.startswith(("--loop=","--mode=")):
                options.append(value)
        options.extend(("--mode",profile))
        while True:
            time.sleep(args.loop)
            status=main(options,env)
            if status:
                return status
    except KeyboardInterrupt:
        return code


if __name__=="__main__":
    raise SystemExit(main())
