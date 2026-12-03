#!/usr/bin/env python3
# name: Croli 每日签到
# cron: 15 11 * * *
# SPDX-License-Identifier: MIT
# Upstream: L0NE-6/Croli-Daily, croli_daily.py
# Revision: 0bc01a5b7eb48571e2d99b2b0f44501f16d95000
"""Croli daily check-in with server-side verification and an offline preview."""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = 'Croli 每日签到'
_QL_LOG_MODE_VARS = ('CROLI_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('accounts', ''), ())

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
import fnmatch
import json
import math
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional


VERSION = "1.0.0"
TITLE = "Croli 每日签到"
CATALOG_ID = "3be181567d46d66c"
CREDITS_BASE = "https://ds.croli.net/credits"
HOME_PATH = "/v1/ops/home"
CHECKIN_PATH = "/v1/ops/checkin"
BALANCE_PATH = "/v1/account/balance"
CHECKIN_KEY = "daily-checkin"
COMPLETE_STATUSES = {"claimed", "completed", "complete", "done"}
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "warning": "⚠️", "failure": "❌"}
REQUEST_TIMEOUT = 20
RESPONSE_LIMIT = 1024 * 1024
STAGES = ("查询今日签到任务", "记录签到前余额", "提交签到", "回读任务并核算积分")
IDENTITY_FIELDS = ("nickname", "nickName", "username", "userName", "displayName",
                   "display_name", "publicUid", "publicUID", "public_uid")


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


class CroliError(Exception):
    """A safe, locally generated business or transport error."""


class ConfigError(Exception):
    """A safe command-line or environment error."""


@dataclass(frozen=True)
class Account:
    index: int
    label: str
    token: str = field(repr=False)


@dataclass
class Result:
    outcome: str
    message: str
    credit: float = 0
    detail: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.outcome in {"claimed", "done"}


def load_accounts() -> list[Account]:
    raw = os.environ.get("CROLI_TOKENS", "").strip() or os.environ.get("CROLI_TOKEN", "").strip()
    accounts = []
    for line in raw.split("\n"):
        entry = line.removesuffix("\r").strip(" \t")
        if not entry or entry.startswith("#"):
            continue
        index = len(accounts) + 1
        label, delimiter, token = entry.partition("|")
        if not delimiter:
            label, token = "", label
        token = token.strip(" \t")
        if token.lower() == "bearer":
            token = ""
        elif token.lower().startswith("bearer "):
            token = token[7:].strip(" \t")
        if (len(token) > 4096 or not token.isascii()
                or any(ord(char) < 32 or ord(char) == 127 for char in token)):
            token = ""
        accounts.append(Account(index, label.strip(), token))
    return accounts


def safe_identity(value: Any, secrets: tuple[str, ...]) -> Optional[str]:
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return None
    identity = str(value)
    if (not identity.strip() or len(identity) > 160 or not identity.isprintable()
            or re.search(r"(?<!\d)(?:\+?86[ -]?)?1[3-9]\d[ -]?\d{4}[ -]?\d{4}(?!\d)", identity)
            or re.search(r"(?i)\b(?:bearer\s|cookie\s*[:=]|token\s*[:=]|session\s*[:=])", identity)
            or any(token == identity or (len(token) >= 6 and token in identity) for token in secrets)):
        return None
    return identity


def account_identity(home: dict[str, Any], secrets: tuple[str, ...]) -> Optional[str]:
    containers = [home, home.get("user"), home.get("account"), home.get("profile"),
                  home.get("userInfo")]
    for container in containers:
        if isinstance(container, dict):
            for key in IDENTITY_FIELDS:
                identity = safe_identity(container.get(key), secrets)
                if identity is not None:
                    return identity
    return None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self, account: Account) -> None:
        self.opener = urllib.request.build_opener(NoRedirect())
        self.headers = {
            "Authorization": f"Bearer {account.token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Croli/1.0",
        }

    def request(self, method: str, path: str, body: Optional[dict[str, Any]] = None) -> Any:
        request = urllib.request.Request(
            CREDITS_BASE + path, method=method, headers=self.headers,
            data=json.dumps(body).encode("utf-8") if body is not None else None,
        )
        try:
            with self.opener.open(request, timeout=REQUEST_TIMEOUT) as response:
                if not 200 <= response.status < 300:
                    raise CroliError(f"请求失败（HTTP {response.status}）")
                raw = response.read(RESPONSE_LIMIT + 1)
        except urllib.error.HTTPError as exc:
            if exc.fp is not None:
                exc.close()
            if exc.code in (401, 403):
                raise CroliError(f"Croli 登录凭证无效或无权限（HTTP {exc.code}）") from None
            raise CroliError(f"请求失败（HTTP {exc.code}）") from None
        except TimeoutError:
            raise CroliError("请求超时") from None
        except urllib.error.URLError as exc:
            message = "请求超时" if isinstance(exc.reason, TimeoutError) else "请求传输失败"
            raise CroliError(message) from None
        except (OSError, ValueError):
            raise CroliError("请求传输失败") from None
        if len(raw) > RESPONSE_LIMIT:
            raise CroliError("响应超过大小限制")
        try:
            return json.loads(raw)
        except (ValueError, RecursionError):
            raise CroliError("服务端返回无效 JSON") from None


def response_data(payload: Any, description: str) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise CroliError(f"{description}响应缺少数据对象")
    data = payload.get("data")
    if not isinstance(data, dict):
        data = payload
    for item in (payload, data):
        if item.get("success") is False or item.get("ok") is False:
            raise CroliError(f"服务端拒绝{description}请求")
    return data


def daily_task(home: dict[str, Any]) -> dict[str, Any]:
    programs = home.get("programs")
    if not isinstance(programs, list):
        raise CroliError("任务主页缺少任务列表")
    for program in programs:
        tasks = program.get("tasks") if isinstance(program, dict) else None
        if isinstance(tasks, list):
            for task in tasks:
                if isinstance(task, dict) and task.get("key") == CHECKIN_KEY:
                    return task
    raise CroliError("任务主页未提供今日签到任务")


def task_done(task: dict[str, Any]) -> bool:
    if str(task.get("status", "")).lower() in COMPLETE_STATUSES:
        return True
    milestones = task.get("milestones")
    return isinstance(milestones, list) and any(
        isinstance(item, dict) and str(item.get("status", "")).lower() in COMPLETE_STATUSES
        for item in milestones
    )


def nonnegative_number(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) and number >= 0 else None


def log(message: str, status: str = "") -> None:
    icon = f"{ICONS[status]} " if status else ""
    _ql_log_print(f"[{datetime.now():%H:%M:%S}] {icon}{message}", flush=True)


@contextmanager
def stage(number: int):
    start = time.monotonic()
    name = STAGES[number - 1]
    log(f"阶段 {number}/{len(STAGES)} {name}")
    try:
        yield
    finally:
        log(f"阶段 {number} 结束，耗时 {time.monotonic() - start:.2f} 秒")


def balance(client: Client, report_identity: Callable[[dict[str, Any], Any], None]) -> Optional[float]:
    try:
        payload = client.request("GET", BALANCE_PATH)
        data = response_data(payload, "积分余额")
    except CroliError as exc:
        log(f"积分余额暂不可用，{exc}", "warning")
        return None
    report_identity(data, payload)
    for key in ("balance", "credits", "total_balance"):
        value = nonnegative_number(data.get(key))
        if value is not None:
            log(f"积分余额 {value:g}", "success")
            return value
    log("积分余额响应缺少有效数值", "warning")
    return None


def run_account(client: Client, secrets: tuple[str, ...]) -> Result:
    reported = set()

    def report_identity(data: dict[str, Any], payload: Any) -> None:
        identity = account_identity(data, secrets)
        if identity is None and isinstance(payload, dict) and data is not payload:
            identity = account_identity(payload, secrets)
        if identity is not None and identity not in reported:
            log(f"官方账号身份 {identity}")
            reported.add(identity)

    with stage(1):
        home = client.request("GET", HOME_PATH)
        data = response_data(home, "任务主页")
        report_identity(data, home)
        task = daily_task(data)
        already_done = task_done(task)
        log("今日已签到" if already_done else "服务端已返回今日签到任务",
            "already" if already_done else "success")
    if already_done:
        for number in range(2, len(STAGES) + 1):
            with stage(number):
                log("今日已完成，无需操作", "skipped")
        return Result("done", "服务端确认今日已签到", detail={"task_status": "completed"})

    with stage(2):
        before = balance(client, report_identity)
    with stage(3):
        task_id = task.get("id")
        if type(task_id) not in (str, int) or not str(task_id).strip():
            raise CroliError("今日签到任务缺少有效标识")
        payload = client.request("POST", CHECKIN_PATH, {"taskId": task_id})
        reply = response_data(payload, "签到")
        report_identity(reply, payload)
        awarded = nonnegative_number(payload.get("creditsAwarded", reply.get("creditsAwarded", 0)))
        if awarded is None:
            raise CroliError("签到响应的奖励数值无效")
        already = payload.get("alreadyCheckedIn", reply.get("alreadyCheckedIn")) is True
        log("收到签到响应，等待服务端状态回读", "success")
    with stage(4):
        home_after = client.request("GET", HOME_PATH)
        data_after = response_data(home_after, "任务主页")
        report_identity(data_after, home_after)
        if not task_done(daily_task(data_after)):
            raise CroliError("签到提交后，服务端任务回读仍未完成")
        log("服务端任务回读确认完成", "success")
        after = balance(client, report_identity)

    detail = {"task_status": "completed", "already_checked_in": already, "credits_awarded": awarded,
              "balance_before": before, "balance_after": after}
    if already:
        return Result("done", "服务端确认今日已签到", detail=detail)
    delta = after - before if after is not None and before is not None else 0
    if delta > 0:
        return Result("claimed", f"服务端确认签到，余额 +{delta:g}", delta, detail)
    if awarded > 0:
        return Result("claimed", f"服务端确认签到，奖励 +{awarded:g}", awarded, detail)
    return Result("claimed", "服务端确认签到", detail=detail)


def preview_account() -> Result:
    for number in range(1, len(STAGES) + 1):
        with stage(number):
            log("离线预演，跳过远程请求", "skipped")
    return Result("skipped", "预演通过")


def append_jsonl(path: str, label: str, result: Result) -> None:
    record = {
        "ts": datetime.now(timezone.utc).isoformat(), "provider": "croli", "label": label,
        "outcome": result.outcome, "ok": result.ok, "credit": result.credit,
        "message": result.message, "detail": result.detail,
    }
    try:
        destination = Path(path).expanduser()
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    except (OSError, ValueError, RuntimeError):
        log("追加 JSONL 日志失败", "warning")


def selected_for_notify() -> bool:
    selectors = re.split(r"[,;\s]+", os.getenv("QINGLONG_NOTIFY_SCRIPTS", "").strip())
    script = Path(__file__).absolute()
    names = {CATALOG_ID, script.name}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts"), Path.cwd()):
        try:
            names.add(script.relative_to(root).as_posix())
        except ValueError:
            continue
    return any(
        selector in names or fnmatch.fnmatchcase(script.name, selector)
        for selector in selectors if selector
    )


# Run the local notifier separately so its logs and failures cannot disclose
# credentials or change the business exit code. Dry-run also blocks network I/O.
NOTIFY_DRIVER = r"""
import importlib
import importlib.util
import os
import sys
from pathlib import Path

dry_run, script_dir, title, body = sys.argv[1:]
network_blocked = False

if dry_run == "1":
    def offline(event, args):
        global network_blocked
        if event.startswith(("socket.", "subprocess.", "os.exec", "os.spawn", "ctypes.")) or event in {
            "os.system", "os.posix_spawn", "os.fork", "os.forkpty", "pty.spawn",
        }:
            network_blocked = True
            raise RuntimeError("offline preview")

    sys.addaudithook(offline)
    import site
    site.main()

sys.path.insert(0, script_dir)
send = None
try:
    send = getattr(importlib.import_module("notify"), "send", None)
except Exception:
    pass

if not callable(send):
    directories = ["/ql/data/scripts", "/ql/scripts"]
    configured = os.getenv("QINGLONG_NOTIFY_DIR")
    if configured:
        directories.insert(0, configured)
    for directory in directories:
        path = Path(directory) / "notify.py"
        if not path.is_file():
            continue
        sys.path.insert(0, directory)
        try:
            spec = importlib.util.spec_from_file_location("_qinglong_notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
        except Exception:
            continue
        finally:
            sys.path.pop(0)
        if callable(send):
            break

if network_blocked:
    sys.exit(4)
if not callable(send):
    sys.exit(3)
try:
    result = send(title, body)
except Exception:
    sys.exit(4 if network_blocked else 1)
sys.exit(4 if network_blocked else 1 if result is False else 0)
"""


def notify(args: argparse.Namespace, status: str, counts: dict[str, int], dry_run: bool, *, _ql_footer="") -> str:
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    local = os.getenv("CROLI_NOTIFY", "").strip().lower()
    if args.no_notify or switch in DISABLED or local in DISABLED | {"none"}:
        return "已关闭"
    if switch not in ENABLED and not selected_for_notify():
        return "未列入通知名单"
    if local in {"fail", "failure", "failed"} and status not in {
        "partial-failure", "failure", "configuration-error",
    }:
        return "仅失败时通知"
    body = (
        (f"{STATUS_TEXT[status]}\n账号总数 {counts['total']}，成功 {counts['success']}，"
        f"失败 {counts['failed']}，预演跳过 {counts['skipped']}" + ("\n" + _ql_footer if _ql_footer else ""))
    )
    env = {key: value for key, value in os.environ.items() if key not in {"CROLI_TOKENS", "CROLI_TOKEN"}}
    command = [sys.executable, "-B"]
    if dry_run:
        command.append("-S")
    command += ["-c", NOTIFY_DRIVER, "1" if dry_run else "0",
                str(Path(__file__).resolve().parent), TITLE, body]
    try:
        result = subprocess.run(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=30, check=False)
    except (OSError, subprocess.SubprocessError, ValueError):
        return "通知执行失败"
    if result.returncode == 0:
        return "离线通知入口调用完成" if dry_run else "通知入口调用完成"
    if result.returncode == 3:
        return "找不到青龙 notify.py 通知入口"
    if dry_run and result.returncode == 4:
        return "离线预演已拦截通知外发"
    return "通知执行失败"


STATUS_TEXT = {
    "success": "签到成功", "partial-failure": "部分账号失败", "failure": "签到失败",
    "configuration-error": "配置错误", "dry-run": "预演通过",
}


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ConfigError("命令行参数无效，请查看 --help")


def build_parser() -> argparse.ArgumentParser:
    parser = ArgumentParser(description=TITLE)
    parser.add_argument("--only", type=int, default=0, help="仅运行指定序号的账号，从 1 开始")
    parser.add_argument("--no-notify", action="store_true", help="关闭本次青龙通知")
    parser.add_argument("--jsonl", default=os.getenv("CROLI_JSONL", ""),
                        help="指定实跑结果的 JSONL 追加路径")
    parser.add_argument("--version", action="version", version=VERSION)
    return parser


def summarize_accounts(results: list[Result]) -> dict[str, int]:
    return {
        "total": len(results),
        "success": sum(result.ok for result in results),
        "alreadyComplete": sum(result.outcome == "done" for result in results),
        "skipped": sum(result.outcome == "skipped" for result in results),
        "failed": sum(result.outcome == "failed" for result in results),
    }


def main(argv: Optional[list[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (LookupError, ValueError):
                pass

    start = datetime.now().astimezone()
    clock = time.monotonic()
    dry_run = os.getenv("CROLI_DRY_RUN", "").strip().lower() in ENABLED
    path = ""
    config_error = None
    accounts: list[Account] = []
    secrets: tuple[str, ...] = ()
    try:
        args = build_parser().parse_args(argv)
        accounts = load_accounts()
        secrets = tuple(account.token for account in accounts if account.token)
        if args.only and not 1 <= args.only <= len(accounts):
            raise ConfigError("--only 超出已配置账号范围")
        if args.only:
            accounts = [accounts[args.only - 1]]
        if not accounts:
            raise ConfigError("请设置 CROLI_TOKENS 或兼容变量 CROLI_TOKEN")
        path = args.jsonl
    except ConfigError as exc:
        config_error = str(exc)
        # Honor explicit opt-out even when another CLI option was invalid.
        args = argparse.Namespace(no_notify="--no-notify" in (sys.argv[1:] if argv is None else argv))

    print(f"========== {TITLE} · v{VERSION} ==========", flush=True)
    log(f"开始时间 {start.isoformat(timespec='seconds')}")
    log(f"运行模式 {'离线预演' if dry_run else '实跑'}")
    log(f"账号数: {len(accounts)}")
    results = []
    if config_error:
        log(config_error, "failure")
    else:
        for account in accounts:
            account_clock = time.monotonic()
            label = safe_identity(account.label, secrets) if account.token else None
            heading = f"账号 {account.index}"
            if label:
                heading += f" · {label}"
            log(f"---------- {heading} ----------")
            try:
                if not account.token:
                    raise CroliError("凭据为空或格式无效，请检查这一行")
                result = preview_account() if dry_run else run_account(Client(account), secrets)
            except CroliError as exc:
                result = Result("failed", str(exc))
            except Exception:
                result = Result("failed", "处理账号时发生异常")
            if path and not dry_run:
                append_jsonl(path, label or f"CROLI-{account.index}", result)
            results.append(result)
            level = {"claimed": "success", "done": "already", "skipped": "skipped", "failed": "failure"}
            log(f"{result.message} · credit={result.credit:g}", level[result.outcome])
            log(
                f"账号 {account.index} 统计  总任务 1  成功 {int(result.outcome == 'claimed')}  "
                f"已完成 {int(result.outcome == 'done')}  跳过 {int(result.outcome == 'skipped')}  "
                f"失败 {int(not result.ok and result.outcome != 'skipped')}  "
                f"耗时 {time.monotonic() - account_clock:.2f} 秒"
            )

    counts = summarize_accounts(results)
    if config_error or (accounts and not any(account.token for account in accounts)):
        status, exit_code = "configuration-error", 2
    elif counts["failed"]:
        status = "partial-failure" if counts["success"] or counts["skipped"] else "failure"
        exit_code = 1
    elif dry_run:
        status, exit_code = "dry-run", 0
    else:
        status, exit_code = "success", 0

    if config_error:
        counts["total"] = len(accounts)
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        notification = notify(args, status, counts, dry_run, _ql_footer=_ql_run_footer)
    except Exception:
        notification = "通知执行失败"
    finish = datetime.now().astimezone()
    duration = round(time.monotonic() - clock, 3)
    claimed = counts["success"] - counts["alreadyComplete"]
    _ql_log_print("----------------------------------------", flush=True)
    log(f"结果: {counts['success']}/{counts['total']} 成功")
    log(f"账号统计  总数 {counts['total']}  失败 {counts['failed']}  预演跳过 {counts['skipped']}")
    log(f"子任务统计  总任务 {len(results)}  成功 {claimed}  已完成 {counts['alreadyComplete']}  "
        f"跳过 {counts['skipped']}  失败 {counts['failed']}")
    log(f"通知状态 {notification}")
    log(f"总耗时 {duration:.2f} 秒，完成时间 {finish.isoformat(timespec='seconds')}")
    log(f"最终状态 {STATUS_TEXT[status]}", "failure" if exit_code else "success")
    summary = {
        "applicationKey": "croli", "status": status, "mode": "dry-run" if dry_run else "live",
        "accounts": counts, "tasks": {"total": len(results), "success": claimed,
                                      "alreadyComplete": counts["alreadyComplete"],
                                      "skipped": counts["skipped"], "failed": counts["failed"]},
        "exitCode": exit_code, "notification": notification, "durationSeconds": duration,
        "startedAt": start.isoformat(timespec="seconds"), "finishedAt": finish.isoformat(timespec="seconds"),
    }
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())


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
