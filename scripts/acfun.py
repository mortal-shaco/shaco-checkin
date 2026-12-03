#!/usr/bin/env python3
# name: AcFun每日任务
# cron: 9 0 * * *
# filename: acfun.py
# qinglong-notification-tasks: 登录验证,签到,等级和香蕉余额查询,点赞,点赞后取消,发布弹幕,投一根香蕉,分享任务上报
# DAILY_ACCOUNTS 中旧 ACFUN 行随此任务执行，原账号选项和专用账号分开。
# Sitoi/dailycheckin @ 135cc236e59ac4f14bcddc44acb3cbb3ed6010b5
# BeacherZ/dailycheckin-plus @ 8d3078bd1418fb6cef268cb9ccc5b8389dffcf86
# MIT License
# Copyright (c) 2021 Sitoi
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
"""兼容原手机号|密码、网页 Cookie 与旧 Cookie 变量的独立青龙任务。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = 'AcFun每日任务'
_QL_LOG_MODE_VARS = ('ACFUN_DRY_RUN',)
_QL_LOG_SCHEMA = (('steps',), ('',), ('accounts',))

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
import builtins
from contextlib import redirect_stderr, redirect_stdout
import datetime
import fnmatch
import http.cookiejar
import importlib
import importlib.util
import inspect
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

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


TITLE = "AcFun每日任务"
CATALOG_ID = "0f0989a0ef3d7803"
WEB = "https://www.acfun.cn"
IDENTITY = "https://id.app.acfun.cn"
INTERACTION = "https://kuaishouzt.com"
APP = "https://api-ipv6.acfunchina.com"
ALLOWED_ORIGINS = {WEB, IDENTITY, INTERACTION, APP}
WEB_HOSTS = ("www.acfun.cn", "id.app.acfun.cn")
COOKIE_FIELDS = ("acPasstoken", "auth_key")
SHARE_PATH = "/rest/app/task/reportTaskAction?taskType=1&market=tencent&product=ACFUN_APP&appMode=0"
TIMEOUT = 15
MAX_RESPONSE = 2 * 1024 * 1024
TRUE = {"1", "true", "yes", "on"}
FALSE = {"0", "false", "no", "off"}
CAPTCHA_FAILURE = "官方要求安全验证或限制请求，请在 AcFun 官方客户端处理后重新运行"
LABELS = {
    "auth": "登录验证",
    "sign": "签到",
    "info": "等级和香蕉余额查询",
    "like": "点赞",
    "like-cycle": "点赞后取消",
    "danmu": "发布弹幕",
    "banana": "投一根香蕉",
    "share": "分享任务上报",
}
VIDEO_ACTIONS = {"like", "like-cycle", "danmu", "banana"}
RESULTS = ("success", "already_complete", "skipped", "failed")
RESULT_NAMES = {"success": "成功", "already_complete": "已完成", "skipped": "跳过", "failed": "失败"}
ICONS = {"success": "✅", "already_complete": "☑️", "skipped": "⏭️", "failed": "❌"}
LEGACY_NOTIFY_IDENTITIES = (
    CATALOG_ID,
    "acfun",
    "acfun.py",
    "scripts/acfun.py",
    "2ecd586638b72a85",
    "beacherz_dailycheckin_plus_acfun",
    "beacherz_dailycheckin_plus_acfun.py",
    "scripts/beacherz_dailycheckin_plus_acfun.py",
)


class TaskError(Exception):
    """可以输出的脱敏错误。"""


class AuthChallenge(TaskError):
    """需要停止请求并转到官方客户端处理的鉴权挑战。"""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise TaskError("接口跳转已拒绝，请在 AcFun 官方客户端核对登录状态")


@dataclass
class Account:
    mode: str
    phone: str = ""
    password: str = ""
    cookies: dict = None
    migrated: bool = False
    text: str = ""

    def exact_key(self):
        if self.mode == "phone":
            return self.mode, self.phone, self.password
        if all(name in self.cookies for name in COOKIE_FIELDS):
            return self.mode, *(self.cookies[name] for name in COOKIE_FIELDS)
        return self.mode, tuple(sorted(self.cookies.items()))

    def secrets(self):
        if self.mode == "phone":
            return self.phone, self.password
        return tuple(value for value in self.cookies.values() if len(value) >= 4)


def log(message):
    _ql_log_print(f"[{datetime.datetime.now():%H:%M:%S}] {message}", flush=True)


def rows_from_env():
    phone = os.getenv("ACFUN_ACCOUNTS", "")
    cookies = [os.getenv(name, "") for name in ("ACFUN_COOKIE", "ACFUN_COOKIES")]
    return [(mode, line) for mode, text in (("phone", phone), ("cookie", "\n".join(cookies)))
            for line in text.splitlines() if line.strip()]


def valid_cookie_value(value):
    return isinstance(value, str) and bool(value) and re.fullmatch(r"[!-~]+", value) and ";" not in value


def parse_account(mode, line, migrated=False):
    if not line.isprintable():
        raise TaskError("账号参数含有无效字符")
    if mode == "phone":
        phone, separator, password = line.partition("|")
        if not separator or not phone.strip() or not password:
            raise TaskError("手机号账号需为 手机号|密码")
        return Account(mode, phone.strip(), password, migrated=migrated)
    pairs = {}
    for item in line.split(";"):
        name, separator, value = item.strip().partition("=")
        if not separator:
            continue
        name, value = name.strip(), value.strip()
        if (migrated or name in COOKIE_FIELDS) and name in pairs and pairs[name] != value:
            raise TaskError("网页 Cookie 含有冲突的登录字段")
        if re.fullmatch(r"[A-Za-z0-9_!#$%&'*+.^`|~-]+", name) and valid_cookie_value(value):
            pairs[name] = value
    if not pairs or (not migrated and not all(pairs.get(name) for name in COOKIE_FIELDS)):
        raise TaskError("网页 Cookie 登录字段不完整，请从官方站点更新本人会话")
    return Account(mode, cookies=pairs, migrated=migrated)


def challenge(data):
    if not isinstance(data, dict):
        return False
    indicators = ("needCaptcha", "needVerify", "captcha", "captchaUrl", "verifyUrl", "challenge")
    if any(data.get(field) not in (None, False, "", "0", "false", [], {}) for field in indicators):
        return True
    message = " ".join(str(data.get(field, "")) for field in ("msg", "message")).casefold()
    return any(word in message for word in ("验证码", "安全验证", "人机验证", "captcha", "security verification"))


def successful(data, code=0):
    if challenge(data):
        raise AuthChallenge(CAPTCHA_FAILURE)
    if not isinstance(data, dict) or type(data.get("result")) is not int or data["result"] != code:
        raise TaskError("AcFun 未返回明确业务成功结果")
    return data


def frontend_request(opener, url, data=None, method="GET", headers=None, limit=MAX_RESPONSE):
    request = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            if response.geturl() != url:
                raise TaskError("接口跳转已拒绝")
            if not 200 <= response.status < 300:
                raise TaskError("AcFun 返回非成功 HTTP 状态")
            raw = response.read(limit + 1)
    except urllib.error.HTTPError as exc:
        code = exc.code
        exc.close()
        if code in {401, 403, 429}:
            raise AuthChallenge(CAPTCHA_FAILURE) from None
        raise TaskError("AcFun 返回非成功 HTTP 状态") from None
    except (OSError, ValueError):
        raise TaskError("网络超时或请求失败") from None
    if len(raw) > limit:
        raise TaskError("接口响应过大")
    return raw


class Client:
    def __init__(self, account):
        self.account = account
        policy = http.cookiejar.DefaultCookiePolicy(
            strict_ns_domain=http.cookiejar.DefaultCookiePolicy.DomainStrictNonDomain
        )
        self.jar = http.cookiejar.CookieJar(policy)
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirect(), urllib.request.HTTPCookieProcessor(self.jar)
        )
        self.profile = None
        self.interaction_token = None
        if account.mode == "cookie":
            for host in WEB_HOSTS:
                for name, value in account.cookies.items():
                    self.jar.set_cookie(http.cookiejar.Cookie(
                        0, name, value, None, False, host, False, False, "/", True,
                        True, None, True, None, None, {}, False,
                    ))

    def request(self, origin, path, *, fields=None, method="GET", raw=False, share_credentials=None):
        # 路径由本模块固定业务入口定义，外部响应无法改变站点或请求目标。
        if origin not in ALLOWED_ORIGINS or not path.startswith("/") or path.startswith("//"):
            raise TaskError("接口超出 AcFun 已审站点")
        if share_credentials is not None and (origin != APP or path != SHARE_PATH):
            raise TaskError("分享凭据只能用于对应的 AcFun 分享入口")
        headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
        if origin in (WEB, IDENTITY):
            headers["Referer"] = WEB + "/"
        if share_credentials:
            headers["Cookie"] = "; ".join(f"{name}={value}" for name, value in share_credentials.items())
        body = None
        if fields is not None:
            body = urllib.parse.urlencode(fields).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
        raw_bytes = frontend_request(self.opener, origin + path, body, method, headers)
        try:
            text = raw_bytes.decode("utf-8")
            if raw:
                title = re.search(r"<title[^>]*>([^<]*)</title>", text, re.I)
                if title and any(word in title[1] for word in ("验证码", "人机验证", "安全验证")):
                    raise AuthChallenge(CAPTCHA_FAILURE)
                return text
            return json.loads(text)
        except (UnicodeError, ValueError):
            raise TaskError("响应无法核验；如页面要求验证，请在 AcFun 官方客户端处理") from None

    def login(self, app=False):
        path = "/rest/app/login/signin" if app else "/rest/web/login/signin"
        fields = {"username": self.account.phone, "password": self.account.password}
        if not app:
            # Preserve the ordinary web login form. Verification responses end this attempt.
            fields.update(key="", captcha="")
        data = self.request(IDENTITY, path, fields=fields, method="POST")
        if not isinstance(data, dict) or type(data.get("result")) is not int or data["result"] != 0:
            if challenge(data):
                raise AuthChallenge(CAPTCHA_FAILURE)
            raise TaskError("登录未确认；如遇验证码，请先在 AcFun 官方客户端完成验证")
        return successful(data)

    def read_profile(self):
        result = successful(self.request(WEB, "/rest/pc-direct/user/personalInfo"))
        info = result.get("info")
        if not isinstance(info, dict) or not info:
            raise TaskError("网页会话已失效或官方账户信息缺失")
        self.profile = info
        return info

    def authenticate(self, identify):
        login = self.login() if self.account.mode == "phone" else None
        return self.read_profile() if identify or login is None else login

    def video(self):
        data = successful(self.request(WEB, "/rest/pc-direct/rank/channel"))
        ranks = data.get("rankList")
        first = ranks[0] if isinstance(ranks, list) and ranks else None
        content = str(first.get("contentId", "")) if isinstance(first, dict) else ""
        if not re.fullmatch(r"[0-9]+", content):
            raise TaskError("排行榜没有可核验的视频")
        return content

    def like(self, action, content):
        if self.interaction_token is None:
            token = successful(self.request(
                IDENTITY, "/rest/web/token/get?sid=acfun.midground.api", method="POST",
            )).get("acfun.midground.api_st")
            if not valid_cookie_value(token):
                raise TaskError("AcFun 未返回有效的点赞授权")
            self.interaction_token = token
        fields = {
            "kpn": "ACFUN_APP", "kpf": "PC_WEB", "subBiz": "mainApp", "interactType": "1",
            "objectType": "2", "objectId": content, "acfun.midground.api_st": self.interaction_token,
        }
        successful(self.request(INTERACTION, "/rest/zt/interact/add", fields=fields, method="POST"), 1)
        if action == "like-cycle":
            log("点赞已确认，开始执行已选的取消点赞")
            successful(self.request(INTERACTION, "/rest/zt/interact/delete", fields=fields, method="POST"), 1)

    def danmu(self, content):
        page = self.request(WEB, "/v/ac" + content, raw=True)
        video = re.search(r'"currentVideoId"\s*:\s*(\d+)', page)
        channel = re.search(r'\{subChannelId:(\d+),subChannelName:"([^"\r\n]+)"\}', page)
        if not video or not channel:
            raise TaskError("未获取可核验的视频或分区，弹幕未提交")
        successful(self.request(WEB, "/rest/pc-direct/new-danmaku/add", fields={
            "mode": "1", "color": "16777215", "size": "25",
            "body": public_text(self.account.text) if self.account.text else public_text(),
            "videoId": video[1], "position": "2719", "type": "douga", "id": content,
            "subChannelId": channel[1], "subChannelName": channel[2],
        }, method="POST"))

    def share(self):
        if self.account.mode == "phone":
            data = self.login(app=True)
            cookie = {"acPasstoken": data.get("acPassToken"), "auth_key": data.get("auth_key")}
        else:
            cookie = {name: self.account.cookies[name] for name in COOKIE_FIELDS}
        if type(cookie["auth_key"]) is int:
            cookie["auth_key"] = str(cookie["auth_key"])
        if not all(valid_cookie_value(value) for value in cookie.values()):
            raise TaskError("AcFun 未提供本次分享所需的账号授权")
        successful(self.request(APP, SHARE_PATH, share_credentials=cookie))

    def action(self, action, content):
        if action == "sign":
            result = self.request(WEB, "/rest/pc-direct/user/signIn", method="POST")
            if self.account.migrated and isinstance(result, dict) and type(result.get("result")) is int and result["result"] == 122:
                successful(result, 122)
                self.profile = None
                return "already_complete", "官方确认今日已签到"
            result = successful(result)
            msg = result.get("msg") or result.get("message") or ""
            if isinstance(msg, str) and any(x in msg for x in ("已签到", "签过到", "签到过")):
                return "already_complete", "官方确认今日已签到"
            if self.account.mode == "phone" or self.account.migrated:
                self.profile = None
        elif action == "info":
            profile = self.profile or self.read_profile()
            values = {key: profile.get(key) for key in ("level", "banana")}
            if any(type(n) not in (int, float) or not math.isfinite(n) or n < 0 for n in values.values()):
                raise TaskError("账户等级或香蕉余额缺失或无效")
            return "success", f"等级 {values['level']}，香蕉余额 {values['banana']}"
        elif action in ("like", "like-cycle"):
            self.like(action, content)
        elif action == "banana":
            successful(self.request(WEB, "/rest/pc-direct/banana/throwBanana", fields={
                "resourceId": content, "count": "1", "resourceType": "2",
            }, method="POST"))
            if self.account.mode == "phone":
                self.profile = None
        elif action == "danmu":
            self.danmu(content)
        elif action == "share":
            self.share()
        return "success", "AcFun 已确认结果"


def account_id(profile):
    ids = set()
    for key in ("userId", "uid"):
        value = profile.get(key)
        if type(value) in (int, str) and re.fullmatch(r"[0-9]{1,24}", str(value)) and int(value):
            ids.add(int(value))
    return next(iter(ids)) if len(ids) == 1 else None


def show_identity(profile, account):
    for key in ("nickname", "nickName", "userName", "username", "displayName", "userId", "uid"):
        value = profile.get(key)
        if type(value) not in (str, int):
            continue
        text = str(value)
        if (text.strip() and text.isprintable() and len(text) <= 120
                and not re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", text)
                and not any(secret in text for secret in account.secrets())):
            log(f"账号身份（{key}）：{json.dumps(text, ensure_ascii=False)}")
            return


def normalize(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def fallback_text():
    return normalize(os.getenv("ACFUN_LOCAL_TEXT", "今天也要保持好心情。"))


def public_text(migrated_fallback=""):
    text, error = random_text([migrated_fallback or fallback_text()])
    if error:
        log("文案提供方不可用或内容未通过校验，使用本地备用文案")
    return text


def notify_enabled():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in TRUE:
        return True
    if switch in FALSE or switch not in {"", "auto"}:
        return False
    selectors = re.split(r"[,;\s]+", os.getenv("QINGLONG_NOTIFY_SCRIPTS", "").strip().lower())
    return any(fnmatch.fnmatchcase(identity, selector)
               for selector in selectors if selector for identity in LEGACY_NOTIFY_IDENTITIES)


def panel_sender():
    for api in (globals().get("QLAPI"), getattr(builtins, "QLAPI", None)):
        sender = getattr(api, "systemNotify", None)
        if callable(sender):
            return sender
    try:
        api = importlib.import_module("QLAPI")
    except ImportError:
        return None
    sender = getattr(api, "systemNotify", None)
    return sender if callable(sender) else None


def call_sender(sender, body):
    with open(os.devnull, "w", encoding="utf-8") as muted, redirect_stdout(muted), redirect_stderr(muted):
        result = sender(TITLE, body)
        if inspect.isawaitable(result):
            result = asyncio.run(result)
    return "通知发送未确认" if result is False else "已发送"


def notify(body, dry_run):
    names = ("DAILY_ACCOUNTS", "DAILY_OPTIONS", "DAILY_LOCAL_TEXT", "ACFUN_ACCOUNTS", "ACFUN_COOKIE", "ACFUN_COOKIES")
    protected = {name: os.environ.pop(name) for name in names if name in os.environ}
    try:
        return send_notification(body, dry_run)
    finally:
        os.environ.update(protected)


def send_notification(body, dry_run):
    if not notify_enabled():
        return "已关闭"
    if dry_run:
        return "断网预演，已生成通知摘要"
    try:
        system_notify = panel_sender()
        if system_notify:
            return call_sender(system_notify, body)
        try:
            sender = importlib.import_module("notify").send
        except (ImportError, AttributeError):
            dirs = [Path("/ql/data/scripts"), Path("/ql/scripts")]
            if os.getenv("QINGLONG_NOTIFY_DIR"):
                dirs.insert(0, Path(os.environ["QINGLONG_NOTIFY_DIR"]))
            path = next((folder / "notify.py" for folder in dirs if (folder / "notify.py").is_file()), None)
            if path:
                spec = importlib.util.spec_from_file_location("acfun_ql_notify", path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                sender = module.send
            else:
                js = next((folder / "sendNotify.js" for folder in dirs if (folder / "sendNotify.js").is_file()), None)
                if js is None:
                    return "通知模块不可用"
                runner = (
                    "const m=require(process.argv[1]); Promise.resolve((m.sendNotify||m)"
                    "(process.argv[2],process.argv[3])).catch(()=>process.exit(1));"
                )
                env = {key: value for key, value in os.environ.items() if not key.startswith("ACFUN_")}
                subprocess.run(["node", "-e", runner, str(js.resolve()), TITLE, body],
                               env=env, timeout=15, check=True, capture_output=True)
                return "已发送"
        return call_sender(sender, body)
    except (Exception, SystemExit):
        return "通知不可用或发送失败"


@dataclass
class AccountRun:
    attempted: set
    challenged: bool = False


def counts_lines(counts):
    return [f"📋 总数 {sum(counts.values())}",
            *(f"{ICONS[result]} {RESULT_NAMES[result]} {counts.get(result, 0)}" for result in RESULTS)]


def run_account(index, mode, line, tasks, dry, identify, seen_exact, seen_uids, *, migrated=False, text=""):
    outcomes = {}
    details = []
    started = time.monotonic()
    planned = len(tasks) + 1

    def begin(action):
        log(f"账号 {index} · 阶段 {len(outcomes) + 1}/{planned} {LABELS[action]} · 开始")
        return time.monotonic()

    def record(action, result, message, stage_started):
        outcomes[action] = result
        count = len(outcomes)
        log(f"账号 {index} · 阶段 {count}/{planned} {LABELS[action]} · "
            f"{ICONS[result]} {RESULT_NAMES[result]}，{message} · 耗时 {time.monotonic() - stage_started:.2f} 秒")
        log(f"📊 账号 {index} · 进度 {count}/{planned} ({100 * count / planned:.1f}%)")

    client = None
    state = AccountRun(set())
    action_keys = {"like" if action == "like-cycle" else action for action in tasks}
    duplicate = False
    auth_started = begin("auth")
    try:
        account = parse_account(mode, line, migrated=True) if migrated else parse_account(mode, line)
        account.text = text
        key = account.exact_key()
        if not dry:
            state = seen_exact.get(key, state)
            duplicate = state.challenged or action_keys <= state.attempted
            if not duplicate:
                client = Client(account)
                profile = client.authenticate(identify)
                uid = account_id(profile)
                if identify and uid is None and any(action != "info" for action in tasks):
                    raise TaskError("多账号配置的去重需要 AcFun 返回明确帐号标识，本账号未提交动作")
                if uid is not None:
                    state = seen_uids.setdefault(uid, state)
                seen_exact[key] = state
                duplicate = state.challenged or action_keys <= state.attempted
                if not duplicate:
                    show_identity(profile, account)
        if duplicate:
            record("auth", "skipped", "同账号业务已处理或暂停", auth_started)
        else:
            record("auth", "skipped" if dry else "success",
                   "配置格式通过，预演未验证登录" if dry else "已验证官方登录状态", auth_started)
    except AuthChallenge as exc:
        state.challenged = True
        seen_exact[key] = state
        record("auth", "failed", str(exc), auth_started)
    except TaskError as exc:
        record("auth", "failed", str(exc), auth_started)
    except Exception:
        record("auth", "failed", "账号验证未完成", auth_started)

    content = None
    for action in tasks:
        stage_started = begin(action)
        action_key = "like" if action == "like-cycle" else action
        if duplicate or action_key in state.attempted:
            record(action, "skipped", "同账号动作已处理或暂停", stage_started)
            continue
        if outcomes["auth"] == "failed" or state.challenged or dry or (migrated and "failed" in outcomes.values()):
            reason = "断网预演，未执行业务" if dry and outcomes["auth"] != "failed" else "账号或安全前置条件未通过"
            record(action, "skipped", reason, stage_started)
            continue
        try:
            if content is None and action in VIDEO_ACTIONS:
                content = client.video()
            state.attempted.add(action_key)
            result, message = client.action(action, content)
            record(action, result, message, stage_started)
            if action in ("sign", "info"):
                details.append(f"{LABELS[action]} {message}")
        except AuthChallenge as exc:
            state.challenged = True
            record(action, "failed", str(exc), stage_started)
        except TaskError as exc:
            record(action, "failed", str(exc), stage_started)
        except Exception:
            record(action, "failed", "业务结果未确认", stage_started)
    counts = {result: list(outcomes.values()).count(result) for result in RESULTS}
    log(f"📊 账号 {index} 签到统计汇总")
    for line in counts_lines(counts):
        log(line)
    log(f"==== 账号 {index} 签到结束 · 耗时 {time.monotonic() - started:.2f} 秒 ====")
    return outcomes, details


def migration_rows():
    for line in os.getenv("DAILY_ACCOUNTS", "").split("\n"):
        task, divider, raw = line.strip().partition("|")
        if divider and task.strip().upper() == "ACFUN":
            yield raw.strip()


def migrated_plan(raw):
    options = json.loads(os.getenv("DAILY_OPTIONS") or "{}")
    if not isinstance(options, dict):
        raise TaskError("聚合选项必须是对象")
    settings = options.get("ACFUN")
    if settings in (None, False, ""):
        settings = {}
    if not isinstance(settings, dict) or any(re.search(r"cookie|token|password|phone|url", key, re.I) for key in settings):
        raise TaskError("聚合选项不得包含账号凭据")
    original = json.loads(raw) if raw.startswith("{") else {"cookie": raw}
    if not isinstance(original, dict):
        raise TaskError("聚合账号必须是 Cookie 或 JSON 对象")
    config = {**settings, **original}
    if config.get("proxy") not in (None, False, ""):
        raise TaskError("AcFun 聚合账号不支持代理")
    cookie = config.get("cookie")
    phone, password = config.get("phone"), config.get("password")
    if isinstance(cookie, str) and cookie.strip():
        mode, row = "cookie", cookie.strip()
    elif type(phone) in (str, int) and str(phone).strip() and isinstance(password, str) and password:
        mode, row = "phone", f"{phone}|{password}"
    else:
        raise TaskError("AcFun 聚合账号缺少 Cookie 或手机号和密码")
    tasks = ["sign", "info"]
    if config.get("like") in (True, 1, "1", "true", "是"):
        tasks.append("like-cycle")
    raw_text = config.get("danmu_text")
    if raw_text not in (None, False, "") and not isinstance(raw_text, str):
        raise TaskError("弹幕文本必须为字符串")
    text = ""
    if isinstance(raw_text, str) and raw_text:
        tasks.append("danmu")
        text = normalize(os.getenv("DAILY_LOCAL_TEXT") or raw_text)
        if not 1 <= len(text) <= 280:
            text = "记录生活，珍惜今天。"
    if config.get("banana") in (True, 1, "1", "true", "是"):
        tasks.append("banana")
    return mode, row, tasks, text


def main():
    started = time.monotonic()
    dry_flag = os.getenv("ACFUN_DRY_RUN", "0").strip().lower()
    global_dry = dry_flag in TRUE
    daily_dry = os.getenv("DAILY_DRY_RUN") == "1"
    source = os.getenv("ACFUN_ACCOUNT_SOURCE", "all").strip().lower()
    dedicated = rows_from_env() if source in {"all", "dedicated"} else []
    migrations = list(migration_rows()) if source in {"all", "migrated"} else []
    dry = global_dry or (daily_dry and bool(migrations) and not dedicated)
    mode = "dry-run" if dry else "live"
    rows = [(kind, row, False) for kind, row in dedicated] + [("", row, True) for row in migrations]
    tasks = [name.strip() for name in os.getenv("ACFUN_TASKS", "sign,info").split(",") if name.strip()]
    invalid_dedicated_tasks = (not tasks
        or bool(set(tasks) - (LABELS.keys() - {"auth"}))
        or len(tasks) != len(set(tasks)) or {"like", "like-cycle"} <= set(tasks)
        or ("danmu" in tasks and not 1 <= len(fallback_text()) <= 280))
    config_error = (source not in {"all", "dedicated", "migrated"} or dry_flag not in TRUE | FALSE
                    or not rows or (not migrations and invalid_dedicated_tasks))
    log(f"========== {TITLE} ==========")
    log(f"开始时间 {datetime.datetime.now():%Y-%m-%d %H:%M:%S}，模式 {mode}，账号配置 {len(rows)} 行")
    task_details = {label: dict.fromkeys(RESULTS, 0) for label in LABELS.values()}
    seen_exact, seen_uids = {}, {}
    verified = failed = duplicates = 0
    useful = []
    if config_error:
        failed = len(rows) or 1
        log("配置错误：请核对账号、账号来源、任务、预演开关或弹幕备用文案")
    else:
        identify = len(rows) > 1
        _ql_human_log.account_plan(rows)
        for index, (kind, row, migrated) in enumerate(rows, 1):
            account_started = time.monotonic()
            log(f"==== 账号 {index}/{len(rows)} 开始 ====")
            account_dry = global_dry or (migrated and daily_dry)
            account_tasks, text = tasks, ""
            if migrated:
                try:
                    kind, row, account_tasks, text = migrated_plan(row)
                except (TaskError, ValueError, RecursionError):
                    log(f"❌ 账号 {index} 阶段 1/1 配置失败：旧聚合凭据或选项无效；耗时 {time.monotonic() - account_started:.2f} 秒")
                    task_details[LABELS["auth"]]["failed"] += 1
                    failed += 1
                    useful.append(f"账号 {index}：配置失败，未执行任务")
                    continue
            elif invalid_dedicated_tasks:
                log(f"❌ 账号 {index} 阶段 1/1 配置失败：专用任务选项无效；耗时 {time.monotonic() - account_started:.2f} 秒")
                task_details[LABELS["auth"]]["failed"] += 1
                failed += 1
                useful.append(f"账号 {index}：配置失败，未执行任务")
                continue
            outcomes, details = run_account(index, kind, row, account_tasks, account_dry,
                                            identify, seen_exact, seen_uids, migrated=migrated, text=text)
            for action, result in outcomes.items():
                task_details[LABELS[action]][result] += 1
            if "failed" in outcomes.values():
                failed += 1
            elif all(outcomes[action] == "skipped" for action in outcomes) and not account_dry:
                duplicates += 1
            elif not account_dry:
                verified += 1
            counts_text = "，".join(f"{RESULT_NAMES[name]} {list(outcomes.values()).count(name)}" for name in RESULTS)
            useful.append(f"账号 {index}：共 {len(outcomes)} 项，{counts_text}，耗时 {time.monotonic() - account_started:.2f} 秒"
                          + ("；" + "，".join(details) if details else ""))
    if config_error:
        status = "configuration-error"
    elif failed:
        status = "partial-failure" if verified else "failure"
    else:
        status = "dry-run" if dry else "success"
    code = int(bool(failed))
    if dry and not code:
        log("DRY_RUN_OK：配置和动作计划通过，未发送任何请求")
    totals = {key: sum(detail[key] for detail in task_details.values()) for key in RESULTS}
    steps = {"total": sum(totals.values()), "success": totals["success"],
             "alreadyComplete": totals["already_complete"], "skipped": totals["skipped"],
             "failed": totals["failed"]}
    counts = f"账号配置 {len(rows)} 行，成功 {verified}，重复 {duplicates}，失败 {failed}，状态 {status}"
    task_lines = [label + "：" + "，".join(f"{RESULT_NAMES[k]} {n}" for k, n in detail.items())
                  for label, detail in task_details.items() if any(detail.values())]
    completed = f"任务总计 {steps['total']} 项 · 业务耗时 {time.monotonic() - started:.2f} 秒"
    body = "\n".join([counts, completed, *counts_lines(totals), *task_lines, *useful])
    footer, _ = random_text(dry_run=dry or config_error, timeout=3.0)
    notification = notify(f"{body}\n{footer}", dry or dry_flag not in TRUE | FALSE)
    log(body)
    log(f"任务统计 {steps}，通知 {notification}，完成时间 {datetime.datetime.now():%Y-%m-%d %H:%M:%S}，"
        f"总耗时 {time.monotonic() - started:.2f} 秒，最终状态 {status}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps({
        "task": TITLE, "catalogId": CATALOG_ID, "mode": mode, "accounts": len(rows),
        "success": verified, "failed": failed, "duplicateAccounts": duplicates, "steps": steps,
        "task_details": task_details, "status": status, "notification": notification, "exitCode": code,
    }, ensure_ascii=False, separators=(",", ":")))
    print(footer)
    return code


if __name__ == "__main__":
    sys.exit(main())
