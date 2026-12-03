#!/usr/bin/env python3
# name: Baipiao 每日签到
# cron: 11 11 * * *
# SPDX-License-Identifier: MIT
# 原作 L0NE-6/Baipiao-Daily (https://github.com/L0NE-6/Baipiao-Daily)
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
"""Baipiao 每日签到，使用服务端状态复核签到结果。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = 'Baipiao 每日签到'
_QL_LOG_MODE_VARS = ('BAIPIAO_DRY_RUN',)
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
from dataclasses import dataclass, field
from datetime import datetime
from fnmatch import fnmatchcase
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic
from typing import Any, Callable, Mapping, Optional, Sequence
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


TITLE = "Baipiao 每日签到"
PROVIDER = "baipiao"
CATALOG_ID = "f932a7be695f7e67"
DEFAULT_BASE_URL = "https://ai.baipiao.co"
BASE_URL_ENV = "BAIPIAO_BASE_URL"
ACCOUNTS_ENV = "BAIPIAO_ACCOUNTS"
SESSION_ENV = "BAIPIAO_SESSION"
DRY_RUN_ENV = "BAIPIAO_DRY_RUN"
OVERVIEW_PATH = "/api/overview"
CHECKIN_PATH = "/api/checkin"
REQUEST_TIMEOUT = 20
MAX_RESPONSE_BYTES = 1024 * 1024
USER_AGENT = "Mozilla/5.0 Baipiao-Daily/1.0"
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}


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
    """配置错误，消息可公开。"""


class APIError(RuntimeError):
    """接口错误，消息可公开。"""

    def __init__(self, result: str, message: str, *, http_status=None) -> None:
        super().__init__(message)
        self.result = result
        self.http_status = http_status


@dataclass(frozen=True)
class Account:
    note: str
    session_token: str = field(repr=False)


def emit(payload: Mapping[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True), flush=True)


def log(message: str) -> None:
    _ql_log_print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def _safe_label(raw: str, index: int) -> str:
    text = re.sub(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]", " ", raw)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return f"account_{index}"
    if re.fullmatch(r"1\d{10}", text):
        return text[:3] + "****" + text[-4:]
    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text):
        local, domain = text.split("@", 1)
        return f"{local[:1]}***@{domain}"
    return text[:64]


def normalize_session(raw: str) -> str:
    if "\n" in raw.strip() or "\r" in raw.strip():
        return ""
    text = re.sub(r"^bearer\s+", "", raw.strip(), flags=re.IGNORECASE)
    is_cookie = bool(re.match(r"^cookie:", text, flags=re.IGNORECASE))
    text = re.sub(r"^cookie:\s*", "", text, flags=re.IGNORECASE)
    if is_cookie or ";" in text or re.match(r"^bitapi_session\s*=", text):
        for part in text.split(";"):
            name, separator, value = part.partition("=")
            if separator and name.strip() == "bitapi_session":
                text = value.strip()
                break
        else:
            return ""
    return text if re.fullmatch(r"[!-~]+", text) else ""


def _account_entries(values: Mapping[str, str]):
    raw = values.get(ACCOUNTS_ENV, "").strip()
    if not raw:
        token = normalize_session(values.get(SESSION_ENV, ""))
        if not token:
            raise ConfigError("请配置有效的 BAIPIAO_ACCOUNTS 或 BAIPIAO_SESSION")
        return [(1, Account("account_1", token), None)]

    entries = []
    for index, line in enumerate((line for line in raw.splitlines() if line.strip()), 1):
        label, separator, pasted = line.partition("|")
        token = normalize_session(pasted) if separator else ""
        if not token:
            entries.append((index, None, f"第 {index} 行须填写 备注|bitapi_session"))
            continue
        entries.append((index, Account(_safe_label(label, index), token), None))
    return entries


def load_accounts(env: Optional[Mapping[str, str]] = None) -> list[Account]:
    accounts = []
    for _, account, error in _account_entries(os.environ if env is None else env):
        if error:
            raise ConfigError(error)
        accounts.append(account)
    return accounts


def resolve_base_url(env: Optional[Mapping[str, str]] = None) -> str:
    values = os.environ if env is None else env
    text = (values.get(BASE_URL_ENV, "").strip() or DEFAULT_BASE_URL).rstrip("/")
    try:
        parts = urlsplit(text)
        port = parts.port
        if (
            parts.scheme == "https"
            and parts.hostname
            and parts.username is None
            and not re.search(r"[\s\x00-\x1f\x7f\\?#]", text)
            and (port is None or port > 0)
        ):
            return text
    except ValueError:
        pass
    raise ConfigError("BAIPIAO_BASE_URL 须为无账号信息、查询串或片段的 HTTPS 地址")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass
class HTTPResponse:
    status_code: int
    text: str

    def json(self):
        return json.loads(self.text)


class HTTPSession:
    def __init__(self):
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def request(self, method, url, *, headers, timeout, allow_redirects):
        if allow_redirects:
            raise ValueError("凭据请求禁止重定向")
        request = Request(url, headers=headers, method=method)
        try:
            response = self.opener.open(request, timeout=timeout)
        except HTTPError as exc:
            response = exc
        with response:
            if response.code in (401, 403, 429) or 300 <= response.code < 400:
                return HTTPResponse(response.code, "")
            body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                if not 200 <= response.code < 300:
                    return HTTPResponse(response.code, "")
                raise APIError("INVALID_RESPONSE", "接口响应超出大小限制")
            return HTTPResponse(response.code, body.decode("utf-8-sig", errors="replace"))

    def close(self):
        pass


def make_session() -> HTTPSession:
    return HTTPSession()


def _request_json(session, method, url, account):
    try:
        response = session.request(
            method,
            url,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
                "Authorization": "Bearer " + account.session_token,
            },
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
        )
    except (OSError, http.client.HTTPException):
        raise APIError("NETWORK_ERROR", "请求失败或超时") from None

    status = response.status_code
    if status in (401, 403) or 300 <= status < 400:
        raise APIError("AUTH_EXPIRED", "会话失效或服务器要求跳转登录", http_status=status)
    if status == 429:
        raise APIError("RATE_LIMITED", "请求被限流", http_status=status)
    if not 200 <= status < 300:
        try:
            error_payload = response.json()
        except (ValueError, RecursionError):
            error_payload = None
        if isinstance(error_payload, Mapping) and any(
            error_payload.get(key) for key in ("detail", "message", "msg", "error")
        ):
            raise APIError("BUSINESS_ERROR", "业务请求失败 [REDACTED]", http_status=status)
        raise APIError("HTTP_ERROR", "服务器返回异常状态", http_status=status)
    if re.search(r"<html|<!doctype", response.text[:500], flags=re.IGNORECASE):
        raise APIError("BLOCKED", "服务器返回网页，无法确认接口状态", http_status=status)
    try:
        payload = response.json()
    except (ValueError, RecursionError):
        raise APIError("INVALID_JSON", "接口响应无法解析为 JSON", http_status=status) from None
    if not isinstance(payload, Mapping):
        raise APIError("INVALID_RESPONSE", "接口响应须为 JSON 对象", http_status=status)
    if (
        payload.get("ok") is False
        or payload.get("success") is False
        or payload.get("error") not in (None, "", False, {}, [])
    ):
        raise APIError("BUSINESS_ERROR", "业务请求失败 [REDACTED]", http_status=status)
    return payload, status


def _number(value: Any):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not -float("inf") < number < float("inf"):
        return None
    return int(number) if number.is_integer() else number


def parse_overview(payload: Mapping[str, Any]) -> dict[str, Any]:
    checkin = payload.get("checkin")
    if not isinstance(checkin, Mapping) or not isinstance(checkin.get("checked_in"), bool):
        raise APIError("STATUS_UNRECOGNIZED", "总览缺少布尔型签到状态")
    return {
        "checked_in": checkin["checked_in"],
        "date": checkin.get("date"),
        "balance": _number(payload.get("balance")),
    }


def parse_checkin(payload: Mapping[str, Any]) -> dict[str, Any]:
    claimed = payload.get("claimed")
    checked_in = payload.get("checked_in")
    if not isinstance(claimed, bool) or not isinstance(checked_in, bool):
        raise APIError("INVALID_RESPONSE", "签到响应缺少布尔型领取或签到状态")
    return {
        "claimed": claimed,
        "checked_in": checked_in,
        "reward": _number(payload.get("reward")),
        "date": payload.get("date"),
        "balance": _number(payload.get("balance")),
    }


def _public_identity(payload: Mapping[str, Any], secrets: Sequence[str]) -> Optional[str]:
    for fields in (payload.get("user"), payload.get("account"), payload):
        if not isinstance(fields, Mapping):
            continue
        for key in ("nickname", "username", "display_name", "displayName", "public_uid", "publicUid", "uid"):
            value = fields.get(key)
            if type(value) is int and key in {"public_uid", "publicUid", "uid"}:
                value = str(value)
            if (
                isinstance(value, str)
                and 0 < len(value) <= 256
                and value.strip()
                and not re.search(r"[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069]", value)
                and not re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)|^\+\d[\d ().-]{7,}\d$", value)
                and not re.search(r"(?i)\b(?:bearer\s|cookie\s*[:=]|(?:token|session|device_id)\s*=)", value)
                and not any(secret and secret in value for secret in secrets)
            ):
                return value
    return None


STAGES = {1: "查询签到状态", 2: "提交签到", 3: "复核签到状态"}


class AccountTimeline:
    def __init__(self, index: int, secrets: Sequence[str]):
        self.prefix = f"账号 {index}"
        self.secrets = secrets
        self.identity = None
        self.steps = set()

    @contextmanager
    def stage(self, number: int):
        self.steps.add(number)
        label = f"{self.prefix} 阶段 {number} {STAGES[number]}"
        started = monotonic()
        log(f"{label} · 开始")
        try:
            yield
        except APIError as exc:
            log(f"❌ {label} · {exc.result} · {monotonic() - started:.2f} 秒")
            raise
        except Exception:
            log(f"❌ {label} · 执行异常 · {monotonic() - started:.2f} 秒")
            raise
        else:
            log(f"✅ {label} · {monotonic() - started:.2f} 秒")

    def response(self, payload, status, state):
        identity = _public_identity(payload, self.secrets)
        if identity is not None and identity != self.identity:
            self.identity = identity
            log(f"{self.prefix} 服务端身份 · {identity}")
        checked_in = "是" if state["checked_in"] else "否"
        claimed = ""
        if "claimed" in state:
            claimed = " · 已领取 " + ("是" if state["claimed"] else "否")
        log(f"{self.prefix} 接口结果 · HTTP {status} · 已签到 {checked_in}{claimed}")

    def skip_remaining(self):
        for number, title in STAGES.items():
            if number not in self.steps:
                log(f"⏭️ {self.prefix} 阶段 {number} {title} · 未执行 · 0.00 秒")


def _read_state(session, base_url, account, number, timeline):
    method, path, parse = (
        ("POST", CHECKIN_PATH, parse_checkin)
        if number == 2 else ("GET", OVERVIEW_PATH, parse_overview)
    )
    with timeline.stage(number):
        payload, status = _request_json(session, method, base_url + path, account)
        try:
            state = parse(payload)
        except APIError as exc:
            exc.http_status = status
            raise
        timeline.response(payload, status, state)
        return state, status


def _safe_date(value, secrets):
    if (
        isinstance(value, str)
        and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)
        and not any(secret and secret in value for secret in secrets)
    ):
        return value
    return None


def _result(
    account, result, ok, message, *, http_status=None, claimed=False,
    checked_in=None, reward=None, date=None, before=None, after=None,
    response_balance=None,
):
    before = before or {}
    after = after or {}
    balance_before = before.get("balance")
    balance_after = after.get("balance")
    delta = None
    if balance_before is not None and balance_after is not None:
        try:
            delta = _number(round(balance_after - balance_before, 10))
        except OverflowError:
            pass
    secrets = (account.session_token,)
    return {
        "account": account.note,
        "provider": PROVIDER,
        "result": result,
        "ok": ok,
        "message": message,
        "http_status": http_status,
        "claimed": claimed,
        "checked_in": checked_in,
        "reward": reward,
        "date": _safe_date(date, secrets),
        "before_checked_in": before.get("checked_in"),
        "after_checked_in": after.get("checked_in"),
        "before_date": _safe_date(before.get("date"), secrets),
        "after_date": _safe_date(after.get("date"), secrets),
        "balance_before": balance_before,
        "balance_after": balance_after,
        "balance_delta": delta,
        "response_balance": response_balance,
    }


def check_account(
    account: Account, *, mode="claim", base_url=None, session_factory=make_session,
    timeline=None,
) -> dict[str, Any]:
    timeline = timeline or AccountTimeline(1, (account.session_token,))
    session = None
    try:
        resolved_url = resolve_base_url({BASE_URL_ENV: base_url} if base_url else None)
        session = session_factory()
        before, status = _read_state(session, resolved_url, account, 1, timeline)
        if before["checked_in"]:
            return _result(
                account, "ALREADY_CLAIMED", True, "总览显示今日已签到",
                http_status=status, claimed=True, checked_in=True, before=before, after=before,
            )
        if mode == "query":
            return _result(
                account, "AVAILABLE", True, "总览显示今日尚未签到",
                http_status=status, before=before, after=before,
            )

        response, status = _read_state(session, resolved_url, account, 2, timeline)
        claimed = response["claimed"]
        checked_in = response["checked_in"]
        reward = response["reward"]
        date = response["date"]
        if not checked_in:
            if claimed:
                raise APIError("INVALID_RESPONSE", "领取状态与签到状态矛盾", http_status=status)
            return _result(
                account, "INACTIVE", False, "服务端显示签到未生效或未开放",
                http_status=status, before=before,
            )
        claim_details = {
            "reward": reward, "date": date, "before": before,
            "response_balance": response["balance"],
        }
        if claimed and reward is None:
            raise APIError("INVALID_RESPONSE", "服务端未返回有效奖励数值", http_status=status)
        if claimed and reward <= 0:
            return _result(
                account, "CREDIT_UNCONFIRMED", False, "服务端未确认正数奖励",
                http_status=status, checked_in=True, **claim_details,
            )
        after, status = _read_state(session, resolved_url, account, 3, timeline)
        if not after["checked_in"]:
            if not claimed:
                return _result(
                    account, "STATE_CONFLICT", False, "签到响应与总览状态矛盾",
                    http_status=status, before=before, after=after,
                )
            return _result(
                account, "CLAIM_NOT_APPLIED", False, "总览未确认本次签到",
                http_status=status, after=after, **claim_details,
            )
        if not claimed:
            return _result(
                account, "ALREADY_CLAIMED", True, "总览确认今日已签到",
                http_status=status, claimed=True, checked_in=True, after=after, **claim_details,
            )
        overview_date = after["date"]
        if date not in (None, "") and overview_date not in (None, "") and str(date) != str(overview_date):
            return _result(
                account, "STATE_CONFLICT", False, "签到日期与总览日期不一致",
                http_status=status, after=after, **claim_details,
            )
        return _result(
            account, "CLAIMED", True, "已确认签到和正数奖励",
            http_status=status, claimed=True, checked_in=True, after=after, **claim_details,
        )
    except APIError as exc:
        return _result(account, exc.result, False, str(exc), http_status=exc.http_status)
    except ConfigError as exc:
        return _result(account, "CONFIG_ERROR", False, str(exc))
    except Exception:
        return _result(account, "UNEXPECTED_ERROR", False, "账号处理异常")
    finally:
        timeline.skip_remaining()
        close = getattr(session, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                log("⚠️ 当前账号的请求会话关闭失败")


def run_accounts(accounts, *, mode="claim", base_url=None, session_factory=make_session, output=emit):
    results = []
    for account in accounts:
        result = check_account(account, mode=mode, base_url=base_url, session_factory=session_factory)
        results.append(result)
        output(result)
    return results


def build_summary(results: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    success = sum(result["ok"] is True for result in results)
    return {
        "provider": PROVIDER,
        "accounts": len(results),
        "success": success,
        "failed": len(results) - success,
        "claimed_now": sum(result["result"] == "CLAIMED" for result in results),
        "already_claimed": sum(result["result"] == "ALREADY_CLAIMED" for result in results),
        "results": list(results),
    }


def notification_enabled(values: Mapping[str, str]) -> bool:
    switch = values.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in DISABLED:
        return False
    selectors = values.get("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is None:
        return switch in ENABLED
    script = Path(__file__).resolve()
    names = {script.name, CATALOG_ID}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            names.add(script.relative_to(root).as_posix())
        except ValueError:
            continue
    return any(
        selector in names or selector == "*" or fnmatchcase(script.name, selector)
        for selector in re.split(r"[,;\s]+", selectors.strip())
        if selector
    )


# Run optional Qinglong integrations outside the task process. The child never
# receives this task's credential variables and its output is suppressed.
PYTHON_NOTIFY = """
import importlib
import runpy
import sys

script_dir, path, title, body = sys.argv[1:]
sys.path.insert(0, script_dir)
if path:
    from pathlib import Path
    sys.path.insert(0, str(Path(path).parent))
    module = runpy.run_path(path)
    send = module.get('send')
else:
    try:
        module = importlib.import_module('notify')
    except ModuleNotFoundError as exc:
        if exc.name == 'notify':
            sys.exit(3)
        raise
    send = getattr(module, 'send', None)
if not callable(send):
    sys.exit(3)
if send(title, body) is False:
    sys.exit(1)
"""

JS_NOTIFY = """
const [path, title, body] = process.argv.slice(1);
Promise.resolve().then(() => {
  const { sendNotify } = require(path);
  return sendNotify(title, body);
}).then(result => {
  if (result === false) process.exitCode = 1;
}).catch(() => { process.exitCode = 1; });
"""


def notify_summary(values, dry_run, body):
    if not notification_enabled(values):
        return "disabled"
    if dry_run:
        return "offline"

    script_dir = str(Path(__file__).resolve().parent)
    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    custom_dir = values.get("QINGLONG_NOTIFY_DIR", "").strip()
    if custom_dir:
        directories.insert(0, Path(custom_dir).expanduser().resolve())

    commands = [[sys.executable, "-c", PYTHON_NOTIFY, script_dir, "", TITLE, body]]
    for directory in directories:
        path = directory / "notify.py"
        if path.is_file():
            commands.append([sys.executable, "-c", PYTHON_NOTIFY, script_dir, str(path), TITLE, body])
    for directory in directories:
        path = directory / "sendNotify.js"
        if path.is_file():
            commands.append(["node", "-e", JS_NOTIFY, str(path), TITLE, body])

    child_env = dict(values)
    for name in (ACCOUNTS_ENV, SESSION_ENV, BASE_URL_ENV):
        child_env.pop(name, None)
    for command in commands:
        try:
            result = subprocess.run(
                command, env=child_env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=20, check=False,
            )
        except FileNotFoundError:
            continue
        except (OSError, subprocess.TimeoutExpired):
            return "failed"
        if result.returncode == 0:
            return "sent"
        if result.returncode != 3:
            return "failed"
    return "unavailable"


class TaskParser(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigError("命令行参数无效，请通过 --help 查看支持的选项")


def build_parser() -> argparse.ArgumentParser:
    parser = TaskParser(description=TITLE)
    parser.add_argument("--query", "--status", action="store_true", dest="query", help="仅查询")
    parser.add_argument("--only", type=int, default=0, help="仅处理指定账号，序号从 1 开始")
    return parser


STATUS_LABELS = {
    "success": "成功", "partial-failure": "部分失败", "failure": "失败",
    "configuration-error": "配置错误", "dry-run": "预演完成",
}
NOTIFY_LABELS = {
    "sent": "已发送", "disabled": "未启用", "offline": "断网预演，已跳过发送",
    "unavailable": "⚠️ 未发现青龙通知组件", "failed": "⚠️ 发送失败",
}


def main(
    argv: Optional[Sequence[str]] = None, *, env: Optional[Mapping[str, str]] = None,
    session_factory: Callable[[], HTTPSession] = make_session, output=emit,
) -> int:
    values = os.environ if env is None else env
    dry_run = values.get(DRY_RUN_ENV, "").strip().lower() in ENABLED
    started = monotonic()
    start_time = datetime.now().astimezone()
    print(f"========== {TITLE} ==========", flush=True)
    log(f"开始时间 · {start_time:%Y-%m-%d %H:%M:%S %z}")
    results = []
    config_result = None
    mode = "claim"
    entries = []
    secrets = ()
    try:
        args = build_parser().parse_args(argv)
        mode = "query" if args.query else "claim"
        entries = _account_entries(values)
        secrets = tuple(account.session_token for _, account, _ in entries if account is not None)
        if args.only:
            if not 1 <= args.only <= len(entries):
                raise ConfigError("--only 超出已配置的账号范围")
            entries = [entries[args.only - 1]]
        base_url = resolve_base_url(values)
    except ConfigError as exc:
        entries = []
        config_result = _result(Account("config", ""), "CONFIG_ERROR", False, str(exc))

    mode_text = "仅查询" if mode == "query" else "签到"
    mode_text = "断网预演（" + mode_text + "）" if dry_run else mode_text
    log(f"运行模式 · {mode_text}")
    log(f"账号数量 · {len(entries)}")
    if config_result:
        log(f"❌ 阶段 1 配置检查 · {config_result['message']} · {monotonic() - started:.2f} 秒")
        output(config_result)
    steps = {"success": 0, "already_complete": 0, "skipped": 0, "failed": 0}
    for index, account, error in entries:
        account_start = monotonic()
        public_account = Account(f"account_{index}", account.session_token if account else "")
        log(f"---------- 账号 {index} ----------")
        if error:
            result = _result(public_account, "CONFIG_ERROR", False, error)
            log(f"❌ 账号 {index} 阶段 1 配置检查 · {error} · 0.00 秒")
        elif dry_run:
            result = _result(public_account, "DRY_RUN", True, "配置检查通过，未访问服务端")
            log(f"✅ 账号 {index} 阶段 1 配置检查 · 通过 · {monotonic() - account_start:.2f} 秒")
            log(f"⏭️ 账号 {index} 阶段 2 接口操作 · 断网预演 · 0.00 秒")
        else:
            result = check_account(
                public_account, base_url=base_url, mode=mode, session_factory=session_factory,
                timeline=AccountTimeline(index, secrets),
            )

        if not result["ok"]:
            category, icon = "failed", "❌"
        elif result["result"] == "ALREADY_CLAIMED":
            category, icon = "already_complete", "☑️"
        elif result["result"] == "DRY_RUN":
            category, icon = "skipped", "⏭️"
        else:
            category, icon = "success", "✅"
        steps[category] += 1
        log(f"{icon} 账号 {index} 结果 · {result['result']} · {result['message']}")
        log(
            f"账号 {index} 统计 · 总任务 1 · 成功 {int(category == 'success')} · "
            f"已完成 {int(category == 'already_complete')} · 跳过 {int(category == 'skipped')} · "
            f"失败 {int(category == 'failed')} · 耗时 {monotonic() - account_start:.2f} 秒"
        )
        results.append(result)
        output(result)

    summary = build_summary(results)
    if config_result or all(result["result"] == "CONFIG_ERROR" for result in results):
        code, status = 2, "configuration-error"
    elif summary["failed"]:
        code, status = 1, "partial-failure" if summary["success"] else "failure"
    else:
        code, status = 0, "dry-run" if dry_run else "success"

    counts = f"账号总数 {summary['accounts']}，成功 {summary['success']}，失败 {summary['failed']}"
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        notification = notify_summary(values, dry_run, (f"{STATUS_LABELS[status]}。{counts}。" + "\n" + _ql_run_footer))
    except Exception:
        notification = "failed"
    finished = datetime.now().astimezone()
    elapsed = round(monotonic() - started, 2)
    print("-" * 48, flush=True)
    log(f"任务统计 · {counts}")
    log(
        f"子任务统计 · 总任务 {len(results)} · 成功 {steps['success']} · "
        f"已完成 {steps['already_complete']} · 跳过 {steps['skipped']} · 失败 {steps['failed']}"
    )
    log(f"通知状态 · {NOTIFY_LABELS[notification]}")
    log(f"完成时间 · {finished:%Y-%m-%d %H:%M:%S %z} · 总耗时 {elapsed:.2f} 秒")
    log(f"最终状态 · {STATUS_LABELS[status]} · 退出码 {code}")

    output(build_summary([config_result]) if config_result else summary)
    _ql_log_print("TASK_SUMMARY=" + json.dumps({
        "provider": PROVIDER,
        "status": status,
        "mode": mode,
        "dry_run": dry_run,
        "accounts": summary["accounts"],
        "success": summary["success"],
        "failed": summary["failed"],
        "claimed_now": summary["claimed_now"],
        "already_claimed": summary["already_claimed"],
        "tasks": {"total": len(results), **steps},
        "notification": notification,
        "started_at": start_time.isoformat(timespec="seconds"),
        "finished_at": finished.isoformat(timespec="seconds"),
        "elapsed_seconds": elapsed,
        "exit_code": code,
    }, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return code


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
