#!/usr/bin/env python3
# name: ikuuu 签到
# cron: 1 21 * * *
# qinglong-notification-tasks: 连接,登录,资料,签到,流量,会话退出
# Upstream: Yun-Xn/jihcang_dailycheckin, main.py
# Source commit: 5fb092f554b4153116f63678d51facaea5ded112
# Session cleanup: liudl-hub/ikuuu_checkIn, main.py, 04f9abc493ed573bf8e136a63210c38b1e44a20e
# Session validity reference: supplied checkin.py (catalog 16659a6b86127fbe).
# License: MIT (effectiveLicense supplied by source catalog).
# The upstream input contains no additional copyright/license notices.
#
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
"""Qinglong ikuuu sign-in with independent email and existing session modes.

The maintained entry supports the .nl/.win routes and the older .de settings.
The public service contract was checked against the following pinned sources:
bighammer-link/jichang_dailycheckin (MIT, form and reply), cloudcranes/some_scripts
(MIT, profile), HenryFone/ikuuu-auto-checkin (MIT, domain discovery),
liang97-gz/ikuuu-for-cookies (Apache-2.0, session and traffic page contract),
and mahaoxiong/ikuuu-checkin (MIT, session and verification indicators).
"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = 'ikuuu 签到'
_QL_LOG_MODE_VARS = ('IKUUU_DRY_RUN',)
_QL_LOG_SCHEMA = (('statistics',), ('accountStatistics', ''), ('total',))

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
import base64
import builtins
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass, field
import fnmatch
from html.parser import HTMLParser
from http.cookiejar import Cookie, CookieJar
import importlib
import inspect
import json
import math
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlencode, urljoin, urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, ProxyHandler, Request, build_opener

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

TITLE = "ikuuu 签到"
CATALOG = "7ea70c9e9d579efb"
YES = {"1", "true", "yes", "on"}
NO = {"0", "false", "no", "off"}
STATUS_PAGE = "https://ikuuu.uk/"
LOGIN = "/auth/login"
CHECKIN = "/user/checkin"
OFFICIAL_HOSTS = {"ikuuu.nl", "ikuuu.win", "ikuuu.de", "ikuuu.art", "ikuuu.club", "ikuuu.ch", "ikuuu.pw", "ikuuu.top"}
STEPS = ("连接", "登录", "资料", "签到", "流量", "会话退出")
ICONS = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️", "failed": "❌"}
EMAIL = re.compile(r"[^\s\x00-\x1f\x7f@|:]+@[^\s\x00-\x1f\x7f@|:]+")
COOKIE_NAME = re.compile(r"[\w!#$%&'*+.^`|~-]+", re.ASCII)
LIMIT_CODES = {401, 403, 418, 423, 429}
REDIRECTS = {301, 302, 303, 307, 308}
LIMIT_SIGNAL = re.compile(
    r"captcha|rate[_ -]?limit|too many requests|verification required|"
    r"access denied|cf-chl-|challenge-platform|verify you are human|"
    r"验证码|二次验证|邮箱验证|请.{0,8}验证|访问过于频繁|请求频繁|风控|限流|请重新登录",
    re.I,
)
HTML_CHALLENGE = re.compile(r"access denied|cf-chl-|challenge-platform|verify you are human|checking your browser|"
                            r"请完成验证|访问过于频繁|请求过于频繁|请求已被限制", re.I)
REWARD = re.compile(r"(?<![\d.])(\d{1,9}(?:\.\d{1,3})?)\s*([KMGT]?B)\b", re.I)


class TaskError(Exception):
    """Safe message for logs and notification summary."""


class StopService(TaskError):
    """Service requires normal manual verification or is limiting requests."""


@dataclass(frozen=True)
class Route:
    login: str
    checkin: str
    timeout: float
    user_agent: str
    proxy: dict[str, str] | None
    discover: bool = False

    @property
    def origin(self):
        parsed = urlsplit(self.login)
        return f"https://{parsed.netloc.lower()}"

    @property
    def realm(self):
        login, checkin = urlsplit(self.login), urlsplit(self.checkin)
        if login.hostname in OFFICIAL_HOSTS and login.port in (None, 443) and login.path == LOGIN and checkin.path == CHECKIN:
            return "ikuuu"
        return self.origin


@dataclass
class Account:
    group: str
    email: str = field(default="", repr=False)
    password: str = field(default="", repr=False)
    raw_cookie: str = field(default="", repr=False)
    cookie_mode: bool = False
    route: Route | None = None
    fields: dict[str, str] = field(default_factory=dict, repr=False)
    error: str = ""

    @property
    def identities(self):
        values = set()
        email = self.email or unquote(self.fields.get("email", ""))
        if EMAIL.fullmatch(email):
            values.add(("email", email.casefold()))
        if self.fields.get("uid"):
            values.add(("uid", self.fields["uid"]))
        if self.fields.get("PHPSESSID"):
            values.add(("session", self.fields["PHPSESSID"]))
        return {(self.route.realm, *value) for value in values}


def log(message):
    _ql_log_print(time.strftime("[%H:%M:%S] ") + message, flush=True)


def timestamp():
    return time.strftime("%Y-%m-%d %H:%M:%S %z")


def selected(name, default=False):
    value = os.getenv(name)
    return default if value is None else value.strip().lower() in YES


def option(name, default, low, high, *, integer=False):
    try:
        value = (int if integer else float)(os.getenv(name, str(default)))
        if not math.isfinite(value) or not low <= value <= high:
            raise ValueError
        return value
    except (TypeError, ValueError):
        raise TaskError(f"{name} 需要 {low:g} 至 {high:g} 秒内的有效数值") from None


def secure_url(value):
    try:
        parsed = urlsplit(value)
        if (not isinstance(value, str) or any(ord(c) <= 32 or ord(c) == 127 for c in value)
                or parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
                or parsed.password is not None or not parsed.path.startswith("/")
                or parsed.query or parsed.fragment or "\\" in value
                or parsed.port is not None and not 0 < parsed.port <= 65535):
            raise ValueError
    except (ValueError, TypeError, AttributeError):
        raise TaskError("登录和签到地址须为无凭据、无查询参数的 HTTPS 地址") from None
    return parsed


def read_legacy_config():
    path = Path(__file__).with_name("config.json")
    if not path.is_file():
        return {}
    try:
        value = json.loads(path.read_bytes())
        if not isinstance(value, dict) or any(not isinstance(value.get(k, {}), dict) for k in ("urls", "settings", "proxy", "push")):
            raise ValueError
    except (OSError, ValueError):
        raise TaskError("旧 config.json 无法读取或格式有误") from None
    return value


def old_route(config, primary):
    urls, settings = config.get("urls", {}), config.get("settings", {})
    proxy = config.get("proxy", {})
    if not isinstance(proxy.get("enabled", False), bool):
        raise TaskError("旧配置 proxy.enabled 须为布尔值")
    login = os.getenv("IKUUU_LOGIN_URL", urls.get("login", "https://ikuuu.de" + LOGIN))
    checkin = os.getenv("IKUUU_CHECKIN_URL", urls.get("checkin", "https://ikuuu.de" + CHECKIN))
    if secure_url(login).netloc.lower() != secure_url(checkin).netloc.lower():
        raise TaskError("旧登录和签到地址必须同源")
    timeout = option("IKUUU_TIMEOUT", settings.get("timeout", 10), 0.001, 120)
    agent = settings.get("user_agent", primary.user_agent)
    if not isinstance(agent, str) or not agent or re.search(r"[\x00-\x1f\x7f]", agent):
        raise TaskError("旧配置 settings.user_agent 格式无效")
    routes = {}
    if proxy.get("enabled"):
        for scheme in ("http", "https"):
            address = proxy.get(scheme, "http://127.0.0.1:7890")
            try:
                parsed = urlsplit(address)
                if (not parsed.hostname or parsed.scheme not in {"http", "https"} or not parsed.port
                        or parsed.path not in ("", "/") or parsed.query or parsed.fragment
                        or re.search(r"[\x00-\x20\x7f]", address)):
                    raise ValueError
            except (TypeError, ValueError, AttributeError):
                raise TaskError("旧配置 proxy 地址格式无效") from None
            routes[scheme] = address
    return Route(login, checkin, timeout, agent, routes)


def native_route(cookie_mode):
    default = "ikuuu.win" if cookie_mode else "ikuuu.nl"
    hostname = os.getenv("IKUUU_HOST", default).strip().lower()
    if not re.fullmatch(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9][a-z0-9-]*", hostname):
        raise TaskError("IKUUU_HOST 须为已核对的官方主机名")
    origin = "https://" + hostname
    agent = "Mozilla/5.0 (Qinglong; ikuuu)"
    return Route(origin + LOGIN, origin + CHECKIN, option("IKUUU_TIMEOUT", 15, 1, 120),
                 agent, None, selected("IKUUU_AUTO_DOMAIN"))


def cookiefields(value):
    if re.search(r"[\x00-\x1f\x7f]", value):
        raise TaskError("Cookie 含无效控制字符")
    fields = {}
    for part in value.rstrip("; ").split(";"):
        key, sep, content = part.strip().partition("=")
        if not sep or not COOKIE_NAME.fullmatch(key) or not content.strip() or key in fields:
            raise TaskError("每行需要一份完整且字段唯一的 Cookie")
        fields[key] = content.strip()
    if not ({"uid", "email", "key"} <= fields.keys() or "PHPSESSID" in fields):
        raise TaskError("Cookie 需要 uid、email、key 或 PHPSESSID")
    return fields


def password_account(line, separator, group, route):
    name, sep, password = line.partition(separator)
    if not sep:
        return Account(group, route=route, error="邮箱与密码没有使用对应的分隔符")
    return Account(group, name.strip(), password, route=route)



def jcqd_sites():
    values = list(dict.fromkeys(item.strip() for item in os.getenv("JCQD_TASKS", "ikuuu").split(",")))
    if not set(values) <= {"ikuuu", "v2free", "gw"}:
        raise TaskError("JCQD_TASKS 仅支持 ikuuu、v2free、gw")
    return values


def jcqd_credentials():
    if "JCQD_ACCOUNTS" in os.environ:
        return [raw for raw in os.environ["JCQD_ACCOUNTS"].splitlines() if raw.strip()]
    name, password = os.getenv("jcuname", ""), os.getenv("jcpasswd", "")
    return [f"{name}|{password}"] if name.strip() and password else []


def jcqd_route(primary):
    legacy_origin = os.getenv("IKUUU_BASE_URL", "").strip()
    if not legacy_origin and "IKUUU_HOST" in os.environ:
        return primary
    parts = secure_url((legacy_origin or "https://ikuuu.ch").rstrip("/") + "/")
    if parts.hostname not in OFFICIAL_HOSTS or parts.port not in (None, 443) or parts.path != "/":
        raise TaskError("旧 IKUUU_BASE_URL 需要已核对的 iKuuu 官方 HTTPS 站点")
    origin = f"https://{parts.hostname}"
    return Route(origin + LOGIN, origin + CHECKIN, primary.timeout, primary.user_agent, None)


def load_accounts(mode):
    primary, cookie = native_route(False), native_route(True)
    rows = []
    for name, delimiter in (("IKUUU_ACCOUNT", "|"), ("ikuuu", "#")):
        for raw in os.getenv(name, "").splitlines():
            if not raw.strip():
                continue
            if name == "IKUUU_ACCOUNT" and raw.lstrip().startswith("cookie:"):
                rows.append(Account("primary", raw_cookie=raw.lstrip()[7:].strip(), cookie_mode=True, route=cookie))
            else:
                rows.append(password_account(raw, delimiter, "primary", primary))
    for name in ("IKUUU_COOKIES", "IKUUU_COOKIE"):
        for raw in os.getenv(name, "").splitlines():
            value = raw.strip()
            if value and not value.startswith("#"):
                rows.append(Account("primary", raw_cookie=value.split("||", 1)[-1].strip(), cookie_mode=True, route=cookie))

    legacy = read_legacy_config() if mode != "primary" else {}
    legacy_rows = legacy.get("accounts", [])
    explicit = os.getenv("IKUUU_ACCOUNTS") if mode != "primary" else None
    if explicit is not None:
        legacy_rows = []
        for raw in explicit.splitlines():
            if not raw.strip():
                continue
            prefix = re.match(r"^\s*([^\s@|:]+@[^\s@|:]+)\s*([|:])", raw)
            if not prefix:
                legacy_rows.append({})
            else:
                legacy_rows.append({"email": prefix[1], "password": raw[prefix.end():], "nativeAlias": prefix[2] == ":"})
    if not isinstance(legacy_rows, list):
        raise TaskError("旧配置 accounts 须为数组")
    old = None
    for row in legacy_rows:
        if not isinstance(row, dict):
            row = {}
        route = primary
        if row.get("nativeAlias") is not True or legacy.get("urls") or {"IKUUU_LOGIN_URL", "IKUUU_CHECKIN_URL"} & os.environ.keys():
            if old is None:
                old = old_route(legacy, primary)
            route = old
        rows.append(Account("legacy", row.get("email", ""), row.get("password", ""), route=route))

    if mode == "jcqd":
        if "ikuuu" not in jcqd_sites():
            return [], legacy.get("push", {})
        credentials = jcqd_credentials()
        if not credentials:
            raise TaskError("请配置 JCQD_ACCOUNTS 或旧 jcuname、jcpasswd")
        route = jcqd_route(primary)
        rows.extend(password_account(raw, "|", "jcqd", route) for raw in credentials)

    if not any(mode == "all" or account.group == mode for account in rows):
        raise TaskError("当前模式没有账号。请填写 IKUUU_ACCOUNT、兼容账号变量或旧 config.json")
    for account in rows:
        try:
            if account.cookie_mode:
                account.fields = cookiefields(account.raw_cookie)
            elif not isinstance(account.email, str) or not EMAIL.fullmatch(account.email) or not isinstance(account.password, str) or not account.password:
                raise TaskError("账号需要有效邮箱和非空密码")
        except TaskError as error:
            account.error = account.error or str(error)
    return rows, legacy.get("push", {})


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def new_opener(proxy, jar=None):
    transport = [NoRedirect(), ProxyHandler(proxy) if proxy is not None else ProxyHandler()]
    if jar is not None:
        transport.append(HTTPCookieProcessor(jar))
    return build_opener(*transport)


def read_response(opener, req, timeout, *, tolerate=(), size=262144):
    try:
        try:
            response = opener.open(req, timeout=timeout)
        except HTTPError as error:
            response = error
        with response:
            code = response.code
            if code in LIMIT_CODES:
                raise StopService(f"HTTP {code}。服务需要登录验证或限制访问，请在官网处理后再运行")
            location = response.headers.get("Location", "")
            if code in REDIRECTS:
                if code in tolerate:
                    return code, location, b""
                if urlsplit(urljoin(req.full_url, location)).path.startswith("/auth/"):
                    raise StopService("服务要求重新登录，请在官网完成验证")
                raise TaskError("服务返回重定向，已停止该请求")
            start = time.monotonic()
            pieces = []
            remaining = size + 1
            while remaining:
                chunk = response.read(min(remaining, 8192))
                if not chunk:
                    break
                remaining -= len(chunk)
                if remaining <= 0 or time.monotonic() - start > timeout:
                    raise TaskError("服务回应过大或读取超时")
                pieces.append(chunk)
            payload = b"".join(pieces)
    except (URLError, OSError, TimeoutError, ValueError) as error:
        import ssl
        if isinstance(getattr(error, "reason", error), ssl.SSLError):
            raise TaskError("TLS 校验失败，请核对官网域名、系统时间与证书") from None
        raise TaskError("连接失败或超时，请核对服务状态及已配置的代理") from None
    content_type = response.headers.get("Content-Type", "").lower()
    html = content_type.startswith("text/html") or payload.lstrip().startswith(b"<")
    if html and HTML_CHALLENGE.search(payload[:65536].decode("utf-8", "ignore")):
        raise StopService("服务返回访问验证页面，请在官网正常登录")
    if code != 200 and code not in tolerate:
        raise TaskError(f"服务返回 HTTP {code}")
    return code, location, payload


def candidate_origins(route):
    names = [urlsplit(route.login).hostname]
    for line in os.getenv("IKUUU_CANDIDATE_HOSTS", "").splitlines():
        host = line.strip().lower()
        if not host:
            continue
        if host == "ikuuu.uk" or not re.fullmatch(r"ikuuu\.[a-z]{2,24}", host):
            raise TaskError("备用域名须为经官网核对的 ikuuu 主机名")
        if host not in names:
            names.append(host)
    if len(names) > 12:
        raise TaskError("最多允许 12 个域名候选")
    return ["https://" + name for name in names]


def discovered_origins(payload):
    page = payload.decode("utf-8")
    hosts = re.findall(r"https?://(ikuuu\.[a-z]{2,24})(?=[^a-z0-9.\-]|$)", page, re.I)
    hosts += ["ikuuu." + part for part in re.findall(
        r"""['"]?ikuuu['"]?\s*\+\s*['"]\.([a-z]{2,24})['"]""", page, re.I)]
    return list(dict.fromkeys("https://" + host.lower() for host in hosts if host.lower() != "ikuuu.uk"))


def resolved_route(route, candidates):
    if not route.discover:
        return route
    anonymous = new_opener(route.proxy)
    headers = {"User-Agent": route.user_agent}
    tried = set()

    def try_origins(origins):
        for origin in origins:
            if origin in tried or len(tried) >= 12:
                continue
            tried.add(origin)
            tick = time.monotonic()
            try:
                _, _, body = read_response(anonymous, Request(origin + LOGIN, headers=headers),
                                            min(route.timeout, 12), size=65536)
                if not body.strip():
                    raise TaskError("登录页内容为空")
            except StopService:
                raise
            except TaskError:
                log(f"⚠️ 无凭据探测 {origin}，不可用，耗时 {time.monotonic()-tick:.2f} 秒")
                continue
            log(f"✅ 无凭据探测 {origin}，可用，耗时 {time.monotonic()-tick:.2f} 秒")
            return Route(origin + LOGIN, origin + CHECKIN, route.timeout, route.user_agent, route.proxy)
        return None

    selected_route = try_origins(candidates)
    if selected_route is None and len(tried) < 12:
        try:
            _, _, body = read_response(anonymous, Request(STATUS_PAGE, headers=headers), min(route.timeout, 15), size=65536)
            extra = discovered_origins(body)
        except StopService:
            raise
        except (TaskError, UnicodeError):
            log("⚠️ 官方状态页读取失败")
        else:
            selected_route = try_origins(extra)
    if selected_route is None:
        raise TaskError("无可用的登录域名，请从官网核对配置")
    return selected_route


def business_reply(payload):
    try:
        data = json.loads(payload)
        if not isinstance(data, dict):
            raise ValueError
    except (ValueError, UnicodeError):
        raise TaskError("服务未返回有效业务 JSON") from None
    values = [data.get(key) for key in ("phase", "result", "msg", "message", "error", "code")]
    if data.get("code") in (403, 429, "403", "429") or any(value in ("totp", "email_code", "reverse_email_verify", "captcha_failed")
           or isinstance(value, str) and LIMIT_SIGNAL.search(value[:400]) for value in values):
        raise StopService("服务要求图形验证码、邮件或双重认证，或已限制访问，请在官网处理")
    return data


def is_ret(data, expected, old):
    value = data.get("ret")
    return type(value) is int and value == expected or old and type(value) is str and value == str(expected)


def is_already(data, old):
    message = data.get("msg")
    if not is_ret(data, 0, old) or not isinstance(message, str):
        return False
    return bool(re.fullmatch(
        r"(?:您[，,]?\s*)?(?:今天|今日)?(?:已经|已)签到(?:过)?(?:了)?[！!。.]?"
        r"|(?:you (?:have )?)?already (?:checked in|signed in)(?: today)?[.!]?"
        r"|重复签到[！!。.]?|今日签到过[！!。.]?",
        message[:400].strip(), re.I))


def reply_identity(data, route, secret_values):
    private = set()
    label = ""
    nested = (data.get(key) for key in ("data", "user", "profile"))
    for part in (data, *nested):
        if not isinstance(part, dict):
            continue
        email = part.get("email")
        if isinstance(email, str) and EMAIL.fullmatch(email):
            private.add((route.realm, "email", email.casefold()))
        uid = part.get("uid", part.get("public_uid"))
        if type(uid) in (str, int) and re.fullmatch(r"[\w-]{1,80}", str(uid)):
            private.add((route.realm, "uid", str(uid)))
        for key in ("nickname", "username", "display_name", "displayName", "public_uid", "uid"):
            value = part.get(key)
            if type(value) not in (str, int):
                continue
            identity = str(value)
            if (not label and 0 < len(identity) <= 80 and identity.isprintable()
                    and not re.search(r"[\x00-\x1f\x7f@]|cookie|session|token|bearer", identity, re.I)
                    and not re.search(r"(?:\+?\d[ -]?){7,}", identity)
                    and not any(secret and secret in identity for secret in secret_values)):
                label = identity
    return private, label


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.text = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "template"}:
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style", "template"} and self.hidden:
            self.hidden -= 1

    def handle_data(self, text):
        if not self.hidden:
            self.text.append(text)


def page_text(payload):
    for encoding in ("utf-8", "gbk"):
        try:
            return payload.decode(encoding)
        except UnicodeError:
            continue
    raise TaskError("页面编码异常")


def traffic_remaining(payload):
    html = page_text(payload)
    content = [html]
    token = re.search(r"""\boriginBody\s*=\s*['"]([^'"]+)['"]""", html)
    if token:
        try:
            encoded = token[1].strip()
            padded = encoded + "=" * (-len(encoded) % 4)
            content.insert(0, page_text(base64.b64decode(padded, validate=True)))
        except (ValueError, TaskError):
            pass
    for markup in content:
        parser = VisibleText()
        parser.feed(markup)
        match = re.search(r"(?:剩余流量|Traffic\s+Left|Available)\s*[:：]?\s*(\d[\d,]*(?:\.\d+)?)\s*([KMGT]B?)(?![A-Z])",
                          " ".join(parser.text), re.I)
        if match:
            return match[1].replace(",", "") + " " + match[2].upper()
    raise TaskError("页面未明确返回剩余流量")


class Client:
    def __init__(self, route, account):
        self.route = route
        self.account = account
        self.jar = CookieJar()
        host = urlsplit(route.login).hostname
        for name, content in account.fields.items():
            self.jar.set_cookie(Cookie(0, name, content, None, False, host, False, False,
                                       "/", True, True, None, True, None, None, {}, False))
        self.opener = new_opener(route.proxy, self.jar)
        self.identities = account.identities
        self.headers = {"Origin": route.origin, "Referer": route.origin + "/user",
                        "User-Agent": route.user_agent, "Accept": "application/json, text/plain, */*",
                        "X-Requested-With": "XMLHttpRequest"}
        self.known_label = ""

    def read(self, address, *, data=None, commit=False, tolerate=(), size=262144, reuse=None):
        req = reuse or Request(address, data=data, headers=self.headers,
                               method="POST" if commit else "GET")
        return read_response(self.opener, req, self.route.timeout, tolerate=tolerate, size=size)

    @property
    def old(self):
        return self.route.proxy is not None

    def remember(self, data):
        account = self.account
        identities, label = reply_identity(data, account.route, (account.email, account.password,
                                           *account.fields.values(), *(cookie.value for cookie in self.jar)))
        self.identities |= identities
        if label and label != self.known_label:
            self.known_label = label
            log("👤 已核对的官方账号信息 " + label)

    def login(self):
        if self.account.cookie_mode:
            expiry = self.account.fields.get("expire_in", "")
            if expiry.isdigit() and len(expiry) <= 16:
                epoch = int(expiry)
                days = ((epoch / 1000 if epoch > 10**12 else epoch) - time.time()) / 86400
                if days <= 0:
                    log("⚠️ Cookie 已到期，请在官网更新会话")
                elif days <= 3:
                    log(f"⚠️ Cookie 将在 {days:.1f} 天内到期")
            return "skipped", "使用手动登录取得的会话，签到时核验有效性"
        body = urlencode({"email": self.account.email, "passwd": self.account.password}).encode()
        data = business_reply(self.read(self.route.login, data=body, commit=True)[2])
        if not is_ret(data, 1, self.old):
            raise TaskError("登录未获明确成功，请核对本人凭据和官方接口")
        self.remember(data)
        return "success", "服务明确确认登录"

    def profile(self):
        body = self.read(self.route.origin + "/user/profile", size=1048576)[2]
        if not body.strip():
            raise TaskError("资料页为空")
        if body.lstrip().startswith(b"{"):
            data = business_reply(body)
            if "ret" in data and not is_ret(data, 1, self.old):
                raise TaskError("个人资料接口未明确成功")
            self.remember(data)
        return "success", "资料页已读取"

    def checkin(self):
        data = business_reply(self.read(self.route.checkin, data=b"", commit=True)[2])
        if is_ret(data, 1, self.old):
            self.remember(data)
            message = data.get("msg")
            match = REWARD.search(message[:512]) if isinstance(message, str) else None
            reward = f"，流量奖励 {match[1]} {match[2].upper()}" if match else ""
            return "success", "签到成功" + reward
        if is_already(data, self.old):
            self.remember(data)
            return "alreadyComplete", "今日已签到"
        raise TaskError("签到未获成功或今日已完成的明确回执")

    def remaining(self):
        payload = self.read(self.route.origin + "/user", size=1048576)[2]
        return "success", "剩余流量 " + traffic_remaining(payload)

    def logout(self):
        probe = Request(self.route.origin + "/user", headers=self.headers)
        self.jar.add_cookie_header(probe)
        if not probe.has_header("Cookie"):
            raise TaskError("本次登录未建立可验证会话，未发退出请求")
        allowed = (*REDIRECTS, 201, 202, 204)
        code, location, _ = self.read(self.route.origin + "/user/logout", tolerate=allowed)
        if code in REDIRECTS and not self.same_login_origin(location):
            raise TaskError("退出接口返回非同源跳转")
        code, location, _ = self.read(probe.full_url, tolerate=REDIRECTS, reuse=probe)
        parsed = self.same_login_origin(location)
        if code not in REDIRECTS or parsed is None or parsed.path not in (urlsplit(self.route.login).path, LOGIN):
            raise TaskError("退出后无法确认服务端要求重新登录")
        return "success", "受保护页面已要求重新登录"

    def same_login_origin(self, location):
        if not location:
            return None
        target = urlsplit(urljoin(self.route.origin + "/", location))
        return target if target.scheme == "https" and target.netloc.lower() == urlsplit(self.route.login).netloc.lower() else None


class Batch:
    def __init__(self, dry, mode):
        self.dry = dry
        self.mode = mode
        self.configured = set()
        self.seen = set()
        self.routes = {}
        self.stopped = False

    def account(self, index, account):
        started = time.monotonic()
        identity = account.email or unquote(account.fields.get("email", ""))
        label = (identity[0] + "***@***") if isinstance(identity, str) and EMAIL.fullmatch(identity) else "账号编号"
        login_mode = "Cookie 会话" if account.cookie_mode else "邮箱登录"
        log(f"👤 账号 {index} · {login_mode} · {label}")
        steps, detail, failures = {}, "", []
        skipped = account.group != self.mode and self.mode != "all"
        inactive = "当前调度模式未选中此账号" if skipped else ""
        if self.stopped:
            skipped, inactive = True, "已按服务访问限制停止本轮任务"
        elif not inactive and not account.error and (self.configured | self.seen) & account.identities:
            skipped, inactive = True, "已由同服务的规范账号或同一次运行的前序账号覆盖"
        precedence = (self.mode == "legacy" and account.group == "primary"
                      or self.mode == "jcqd" and account.group in {"primary", "legacy"})
        if not account.error and (not inactive or precedence):
            # Older schedules skip accounts covered by an earlier configuration group.
            self.configured |= account.identities
        flow = selected("IKUUU_FLOW", account.cookie_mode)
        profile = selected("IKUUU_PROFILE")
        logout = not account.cookie_mode and selected("IKUUU_LOGOUT")
        client = None
        blocked = False

        for number, step in enumerate(STEPS, 1):
            tag = f"阶段 {number}/{len(STEPS)} {step}"
            tick = time.monotonic()
            log(f"⏳ {tag} 开始")
            status = "skipped"
            message = inactive or "前置阶段未通过"
            try:
                if inactive or blocked or self.stopped:
                    pass
                elif step == "连接":
                    if account.error:
                        raise TaskError(account.error)
                    candidates = candidate_origins(account.route) if account.route.discover else [account.route.origin]
                    if self.dry:
                        message = "预演已校验主机和动作计划，未发送请求"
                        if account.route.discover:
                            log("🔎 无凭据域名探测计划 " + "、".join(candidates) + " · 官方状态页")
                    else:
                        key = id(account.route)
                        if key not in self.routes:
                            self.routes[key] = resolved_route(account.route, candidates)
                        route = self.routes[key]
                        client = Client(route, account)
                        proxy_mode = "指定代理" if route.proxy else "直连或系统代理"
                        log(f"🔗 HTTPS 主机 {route.origin} · {proxy_mode}")
                        status, message = "success", "会话已配置"
                elif step == "登录":
                    if self.dry:
                        message = ("预演载入 Cookie 格式，未验证服务会话" if account.cookie_mode
                                   else "预演 POST " + urlsplit(account.route.login).path + "，未发送请求")
                    else:
                        status, message = client.login()
                elif step == "资料":
                    if not profile:
                        message = "未开启 IKUUU_PROFILE"
                    elif self.dry:
                        message = "预演 GET /user/profile，未发送请求"
                    else:
                        status, message = client.profile()
                elif step == "签到":
                    identities = account.identities if self.dry else client.identities
                    if self.seen & identities:
                        skipped = True
                        message = "已确认相同账号，跳过重复签到"
                        inactive = message
                        if logout and client is not None:
                            inactive = ""
                    else:
                        # Reserve before the mutation to cover timeouts with uncertain results.
                        self.seen |= identities
                        if self.dry:
                            message = "预演 POST " + urlsplit(account.route.checkin).path + "，未发送请求"
                        else:
                            status, message = client.checkin()
                            self.seen |= client.identities
                    detail = message
                elif step == "流量":
                    if skipped:
                        message = "已去重"
                    elif not flow:
                        message = "未开启剩余流量读取"
                    elif self.dry:
                        message = "预演 GET /user，未发送请求"
                    else:
                        status, message = client.remaining()
                elif not logout:
                    message = "未开启 IKUUU_LOGOUT 或使用本人已有会话"
                elif self.dry:
                    message = "预演 GET /user/logout 和 GET /user，未发送请求"
                else:
                    status, message = client.logout()
            except StopService as error:
                status, message = "failed", str(error)
                self.stopped = True
            except TaskError as error:
                status, message = "failed", str(error)
                blocked = step in ("连接", "登录")
            except Exception:
                status, message = "failed", "网络、配置或服务回应处理异常"
                blocked = step in ("连接", "登录")
            if self.stopped and status == "skipped" and not inactive:
                message = "已按服务访问限制停止后续操作"
            if status == "failed":
                failures.append(f"{step} · {message}")
            elapsed = round(time.monotonic() - tick, 3)
            steps[step] = {"status": status, "message": message, "seconds": elapsed}
            log(f"{ICONS[status]} {tag} {message} · {elapsed:.3f} 秒")

        counts = {name: sum(record["status"] == name for record in steps.values()) for name in ICONS}
        event = "failed" if counts["failed"] else "skipped" if skipped else "dry-run" if self.dry else "success"
        if failures:
            detail = "；".join(failures)
        elif event == "skipped" and inactive:
            detail = inactive
        statistics = {"total": len(STEPS), **counts, "succeeded": counts["success"]}
        elapsed = round(time.monotonic() - started, 3)
        log(f"📊 账号 {index} 总任务 {len(STEPS)} | 成功 {counts['success']} | 已完成 {counts['alreadyComplete']} "
            f"| 跳过 {counts['skipped']} | 失败 {counts['failed']} · {elapsed:.3f} 秒")
        return {"index": index, "account": index, "status": event, "success": event == "success",
                "detail": detail, "statistics": statistics, "steps": steps, "elapsedSeconds": elapsed}


def notify_selected():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in NO or selected("IKUUU_NO_NOTIFY"):
        return False
    if switch in YES or "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return True
    aliases = {CATALOG, "ae5775497353fb56", "2e5d05676f41acb8", "444530f6f4a25554", "16659a6b86127fbe",
               "ikuuu_checkin.py", "scripts/ikuuu_checkin.py", "jihcang_daily.py", "scripts/jihcang_daily.py",
               "757bc6292780fb17", "jcqd.py", "scripts/jcqd.py", Path(__file__).name}
    selectors = os.environ["QINGLONG_NOTIFY_SCRIPTS"].strip()
    return any(fnmatch.fnmatchcase(alias, token) for token in re.split(r"[,;\s]+", selectors) if token for alias in aliases)


async def wait_for_notify(result):
    return await asyncio.wait_for(result, 30)


def panel_api_notify(body):
    payload = {'title': TITLE, 'content': body}
    with open(os.devnull, 'w') as sink, redirect_stdout(sink), redirect_stderr(sink):
        api = globals().get('QLAPI') or getattr(builtins, 'QLAPI', None)
        if api is None:
            try:
                api = importlib.import_module('QLAPI')
            except ModuleNotFoundError as exc:
                if exc.name != 'QLAPI':
                    raise
                return None
        send = getattr(api, 'systemNotify', None)
        if not callable(send):
            return None
        try:
            params = inspect.signature(send)
        except (TypeError, ValueError):
            response = send(payload)
        else:
            for args, kwargs in (((), payload), ((payload,), {}), ((TITLE, body), {})):
                try:
                    params.bind(*args, **kwargs)
                except TypeError:
                    continue
                response = send(*args, **kwargs)
                break
            else:
                return 'failed'
        if inspect.isawaitable(response):
            response = asyncio.run(wait_for_notify(response))
    return 'failed' if response is False else 'sent'

def qinglong_notify(body):
    result = panel_api_notify(body)
    if result is not None:
        return result
    python_notify = ('import importlib.util,sys; spec=importlib.util.spec_from_file_location("ql_notify",sys.argv[1]); '
                     'mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); '
                     'sys.exit(mod.send(sys.argv[2],sys.argv[3]) is False)')
    node_notify = ('Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3]))'
                   '.then(x=>{if(x===false)process.exitCode=1}).catch(()=>process.exit(1))')
    directories = [Path(__file__).parent, Path("/ql/data/scripts"), Path("/ql/scripts")]
    if os.getenv("QINGLONG_NOTIFY_DIR"):
        directories.insert(1, Path(os.environ["QINGLONG_NOTIFY_DIR"]))
    commands = []
    for directory in dict.fromkeys(directories):
        py, js = directory / "notify.py", directory / "sendNotify.js"
        if py.is_file():
            commands.append([sys.executable, "-c", python_notify, str(py), TITLE, body])
        elif js.is_file():
            commands.append(["node", "-e", node_notify, str(js), TITLE, body])
    if not commands and importlib.util.find_spec("notify"):
        commands.append([sys.executable, "-c", "from notify import send; import sys; sys.exit(send(sys.argv[1],sys.argv[2]) is False)",
                         TITLE, body])
    if not commands:
        return "unavailable"
    try:
        process = subprocess.run(commands[0], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, check=False)
        return "sent" if process.returncode == 0 else "failed"
    except (OSError, subprocess.TimeoutExpired):
        return "failed"


def notify_external(provider, secret, body, legacy=False):
    if not isinstance(secret, str) or not secret:
        return provider + "-invalid"
    if provider == "serverchan":
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", secret):
            return provider + "-invalid"
        address = "https://sctapi.ftqq.com/" + secret + ".send"
        headers = {"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"}
        content = urlencode({"title": TITLE, "desp": body}).encode()
        expected = 0
    else:
        address = "https://www.pushplus.plus/send"
        headers = {"Content-Type": "application/json"}
        content = json.dumps({"token": secret, "title": TITLE, "content": body,
                              "template": "json" if legacy else "txt"}, ensure_ascii=False).encode()
        expected = 200
    try:
        req = Request(address, headers=headers, data=content, method="POST")
        payload = read_response(new_opener({}), req, 10, size=16384)[2]
        code = json.loads(payload).get("code")
        ok = type(code) is int and code == expected or provider == "serverchan" and code == "0" and not legacy
        return provider + ("-sent" if ok else "-failed")
    except Exception:
        return provider + "-failed"


def notify(body, dry, push):
    if dry:
        return "dry-run-no-network"
    if not notify_selected():
        return "disabled"
    try:
        states = [qinglong_notify(body)]
    except Exception:
        states = ["failed"]
    key = os.getenv("SCKEY", "").strip()
    server = os.getenv("SERVERCHAN_SENDKEY", "").strip() or os.getenv("PUSH_KEY", "").strip() or (key if key != "1" else "")
    token = os.getenv("PUSHPLUS_TOKEN", "").strip() or (os.getenv("TOKEN", "").strip() if key == "1" else "")
    if server:
        states.append(notify_external("serverchan", server, body))
    if token:
        states.append(notify_external("pushplus", token, body))
    if not server and not token:
        if push.get("sckey", "1") != "1":
            states.append(notify_external("serverchan", push["sckey"], body, legacy=True))
        elif push.get("token", "1") != "1":
            states.append(notify_external("pushplus", push["token"], body, legacy=True))
    return ",".join(states)


def print_totals(results, outcomes, counts, elapsed):
    log(f"📊 账号总计 {len(results)} | 成功 {outcomes['success']} | 已完成 {outcomes['alreadyComplete']} "
        f"| 跳过 {outcomes['skipped']} | 失败 {outcomes['failed']} | 断网预演 {outcomes['dry-run']}")
    log(f"📊 阶段总计 {sum(counts.values())} | 成功 {counts['success']} | 已完成 {counts['alreadyComplete']} "
        f"| 跳过 {counts['skipped']} | 失败 {counts['failed']}")
    log(f"🏁 完成时间 {timestamp()} · 耗时 {elapsed:.3f} 秒")


def main():
    started, started_at = time.monotonic(), timestamp()
    dry = selected("IKUUU_DRY_RUN") or (os.getenv("IKUUU_MODE", "").strip().lower() == "jcqd" and selected("JCQD_DRY_RUN"))
    mode = os.getenv("IKUUU_MODE", "all").strip().lower()
    log(f"🚀 {TITLE} · 开始时间 {started_at}")
    log(f"🧭 运行模式 {'断网预演' if dry else '实跑'}")
    results, push = [], {}
    configuration_error = ""
    batch = Batch(dry, mode)
    try:
        if mode not in {"all", "primary", "legacy", "jcqd"}:
            raise TaskError("IKUUU_MODE 需要 all、primary、legacy 或 jcqd")
        accounts, push = load_accounts(mode)
        maximum = option("IKUUU_MAX_RANDOM_DELAY", 0, 0, 3600, integer=True)
        delay = option("IKUUU_DELAY", 0, 0, 3600)
        log(f"👥 调度模式 {mode} · 账号配置 {len(accounts)} 行")
        if maximum and not dry:
            seconds = random.randint(0, maximum)
            log(f"🕒 随机错峰 {seconds} 秒")
            time.sleep(seconds)
        _ql_human_log.account_plan(accounts)
        for index, account in enumerate(accounts, 1):
            if delay and index > 1 and not dry and not batch.stopped and mode in ("all", account.group):
                time.sleep(delay)
            results.append(batch.account(index, account))
    except TaskError as error:
        configuration_error = str(error)
        log(f"❌ 配置失败 {configuration_error}")
    except Exception:
        configuration_error = "账号配置或运行初始化异常"
        log(f"❌ 配置失败 {configuration_error}")
    counts = {key: sum(result["statistics"][key] for result in results) for key in ICONS}
    outcomes = {status: sum(result["status"] == status for result in results)
                for status in ("success", "failed", "skipped", "dry-run")}
    outcomes["alreadyComplete"] = sum(result["status"] == "success" and
                                      result["steps"]["签到"]["status"] == "alreadyComplete" for result in results)
    outcomes["success"] -= outcomes["alreadyComplete"]
    succeeded = outcomes["success"] + outcomes["alreadyComplete"]
    failed = outcomes["failed"]
    event = ("configuration-error" if configuration_error else "partial-failure" if failed and succeeded
             else "failure" if failed else "skipped" if mode == "jcqd" and not results
             else "dry-run" if dry else "success")
    exit_code = 2 if configuration_error else 1 if failed else 0
    if event == "dry-run":
        log(f"🔒 DRY-RUN OK · 已校验 {outcomes['dry-run']} 个账号，未发送请求")
    stats = {"total": sum(counts.values()), "succeeded": counts["success"], **counts}
    details = {task: {key: sum(record["steps"][task]["status"] == key for record in results) for key in ICONS}
               for task in STEPS}
    old_summary = {"event": event, "total": len(results), "succeeded": succeeded, "failed": failed}
    summary = {**old_summary, "status": event, "statistics": stats, "accountStatistics": outcomes,
               "dryRunAccounts": outcomes["dry-run"], "accounts": results, "task_details": details,
               "startedAt": started_at, "configurationError": configuration_error, "exitCode": exit_code}
    idle = mode == "jcqd" and event == "skipped"
    footer, _ = random_text(dry_run=dry or batch.stopped or idle, timeout=3)
    lines = [f"最终状态 {event} | 账号 {len(results)} | 成功 {outcomes['success']} | 已完成 {outcomes['alreadyComplete']} "
             f"| 跳过 {outcomes['skipped']} | 失败 {failed} | 预演 {outcomes['dry-run']}"]
    if configuration_error:
        lines.append(configuration_error)
    for task, tally in details.items():
        lines.append(f"{task} · 成功 {tally['success']} | 已完成 {tally['alreadyComplete']} "
                     f"| 跳过 {tally['skipped']} | 失败 {tally['failed']}")
    for result in results:
        lines.append(f"账号 {result['index']} · {result['detail']}")
    tick = time.monotonic()
    log("⏳ 通知汇总开始")
    try:
        summary["notification"] = "skipped" if idle else notify("\n".join([*lines, footer]), dry, push)
    except Exception:
        summary["notification"] = "failed"
    log(f"📨 通知 {summary['notification']} · {time.monotonic() - tick:.3f} 秒")
    elapsed = round(time.monotonic() - started, 3)
    summary.update(elapsedSeconds=elapsed, finishedAt=timestamp())
    print_totals(results, outcomes, counts, elapsed)
    log(f"🏁 最终状态 {event}")
    print("IKUUU_SUMMARY=" + json.dumps(old_summary, ensure_ascii=False, separators=(",", ":")))
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(footer, flush=True)
    return exit_code


def handler(event=None, context=None):
    return main()


if __name__ == "__main__":
    sys.exit(main())
