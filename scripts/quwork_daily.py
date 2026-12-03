#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: QuWork 每日奖励
# cron: 13 11 * * *
# SPDX-License-Identifier: MIT
# 上游及原作者：L0NE-6/QuWork-Daily (quwork_daily.py)
# https://github.com/L0NE-6/QuWork-Daily/tree/507a249294dd694291fa3d300e782ff3aa36cc89
"""在青龙查询并领取 QuWork 每日奖励，支持断网预演。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import base64
import fcntl
import fnmatch
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import unquote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


_QL_LOG_TITLE = 'QuWork 每日奖励'
_QL_LOG_MODE_VARS = ('QUWORK_DRY_RUN',)
_QL_LOG_SCHEMA = (('steps',), (), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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




TITLE = "QuWork 每日奖励"
CATALOG_ID = "10eace6dbc68fc46"
BASE = "https://llm.rrzu.com"
STATUS_PATH = "/api/user/daily-reward/status"
CLAIM_PATH = "/api/user/daily-reward/claim"
REFRESH_PATH = "/api/user/refresh"
CLIENT_VERSION = "1.6.0"
MAX_RESPONSE_BYTES = 262144
SWITCH_ON = {"1", "true", "yes", "on"}
SWITCH_OFF = {"0", "false", "no", "off"}
COUNTERS = ("success", "alreadyComplete", "skipped", "failure")
SCRIPT_PATH = Path(__file__).resolve()
NOTIFY_ROOTS = (Path("/ql/data/scripts"), Path("/ql/scripts"))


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


class TaskError(RuntimeError):
    """可安全输出的固定任务错误。"""


def now_ms():
    return time.time_ns() // 1_000_000


def enabled(name):
    return os.getenv(name, "").strip().lower() in SWITCH_ON


def api_true(value):
    return value is True or type(value) in (int, float) and value == 1 or (
        isinstance(value, str) and value.strip().lower() in {"1", "true", "yes", "ok", "success"}
    )


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        result = float(value)
    except (ValueError, OverflowError):
        return None
    return result if math.isfinite(result) and result >= 0 else None


def timestamp_ms(value):
    result = number(value)
    if not result:
        return None
    converted = result if result >= 100_000_000_000 else result * 1000
    return int(converted) if converted >= 1 else None


def jwt_claims(token):
    try:
        part = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        return claims if isinstance(claims, dict) else {}
    except (IndexError, ValueError, RecursionError):
        return {}


def nested_objects(value, depth=0):
    if depth > 6 or not isinstance(value, dict):
        return
    yield value
    for key in ("secret", "session", "data", "auth", "user"):
        yield from nested_objects(value.get(key), depth + 1)


def first_value(rows, keys):
    for row in rows:
        for key in keys:
            value = row.get(key)
            if type(value) in (str, int) and str(value).strip():
                return str(value).strip()
    return ""


def parse_token(value):
    if not isinstance(value, str):
        return ""
    value = value.strip()
    if value.lower().startswith("bearer "):
        value = value[7:].strip()
    if not value or any(not 33 <= ord(char) <= 126 for char in value):
        return ""
    return value


def credential_rows(raw):
    if raw.startswith(("[", "{")):
        # 优先接受旧版数组、会话对象及 accounts 导出对象。
        try:
            value = json.loads(raw)
        except (ValueError, RecursionError):
            if "\n" not in raw:
                return [None]
        else:
            if isinstance(value, dict):
                value = value.get("accounts", [value])
            return value if isinstance(value, list) else [None]
    rows = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("{"):
            try:
                row = json.loads(line)
            except (ValueError, RecursionError):
                row = None
        elif line.startswith("["):
            row = None
        else:
            row = line
        rows.append(row)
    return rows


def parse_accounts():
    raw = os.getenv("QUWORK_ACCOUNTS", "").strip()
    rows = credential_rows(raw) if raw else os.getenv("QUWORK_ACCESS_TOKEN", "").splitlines()
    accounts = []
    keys = set()
    tokens = set()
    for row in rows:
        if isinstance(row, str) and not row.strip():
            continue
        obj = row if isinstance(row, dict) else {}
        raw_token = row if isinstance(row, str) else next(
            (obj[key] for obj in nested_objects(obj)
             for key in ("accessToken", "access_token", "token")
             if isinstance(obj.get(key), str) and obj[key].strip()), ""
        )
        token = parse_token(raw_token)
        if not token:
            accounts.append(None)
            continue
        claims = jwt_claims(token)
        uid = first_value([obj], ("uid",)) or first_value([claims], ("sub", "uid", "user_id"))
        uid = uid or first_value(
            [claims[key] for key in ("data", "user") if isinstance(claims.get(key), dict)],
            ("id", "uid"),
        )
        if uid:
            key = "quwork:" + uid
        else:
            label = first_value(
                nested_objects(obj), ("name", "nickname", "displayName", "username", "phone", "uid")
            )
            # 保留旧配置的状态键。裸凭据的键与账号顺序无关。
            label = label or ("账号%d" % (len(accounts) + 1) if obj else "账号1")
            digest = hashlib.sha256((label + "\0" + token).encode(errors="surrogatepass")).hexdigest()[:24]
            key = "quwork:key:" + digest
        if key in keys or token in tokens:
            continue
        keys.add(key)
        tokens.add(token)
        proxy = obj.get("proxy") or os.getenv("QUWORK_PROXY", "")
        accounts.append((token, key, proxy))
    return accounts


def state_path():
    directory = os.getenv("QUWORK_STATE_DIR", "").strip()
    return (Path(directory).expanduser() if directory else SCRIPT_PATH.parent) / ".quwork_state.json"


@contextmanager
def state_lock(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(
        path.with_suffix(".lock"), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600
    )
    with os.fdopen(fd, "rb"):
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise TaskError("另一进程正在使用同一状态目录，本账号未发起请求") from None
        yield


def load_state(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return {"version": 1, "accounts": {}, "claims": {}}
    with os.fdopen(fd, encoding="utf-8") as handle:
        if os.fstat(fd).st_mode & 0o077:
            raise TaskError("本地状态文件权限过宽，请设为仅当前用户可读写")
        try:
            state = json.load(handle)
        except (ValueError, RecursionError):
            raise TaskError("本地状态文件损坏，已停止请求以避免重复领取") from None
    if (
        not isinstance(state, dict)
        or state.get("version") != 1
        or not isinstance(state.get("accounts"), dict)
        or not isinstance(state.get("claims"), dict)
    ):
        raise TaskError("本地状态格式不兼容，已停止请求以避免重复领取")
    return state


def save_state(path, state):
    fd, temporary = tempfile.mkstemp(prefix=".quwork_state.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def log(message):
    _ql_log_print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


class AccountLog:
    def __init__(self, index):
        self.label = f"账号{index}"
        self.start = time.monotonic()
        self.counts = Counter()
        self.stage = 0

    @contextmanager
    def step(self, title, success="success"):
        self.stage += 1
        label = f"{self.label} 阶段 {self.stage:02d} {title}"
        log(label)
        start = time.monotonic()
        try:
            yield
        except Exception:
            self.counts["failure"] += 1
            log(f"❌ {label} · 失败 · {time.monotonic() - start:.2f} 秒")
            raise
        else:
            self.counts[success] += 1
            icon, detail = {
                "success": ("✅", "完成"),
                "alreadyComplete": ("☑️", "已领取"),
                "skipped": ("⏭️", "跳过"),
                "failure": ("❌", "失败"),
            }[success]
            log(f"{icon} {label} · {detail} · {time.monotonic() - start:.2f} 秒")

    def finish(self):
        log(f"{self.label} · {format_counts(self.counts)} · {time.monotonic() - self.start:.2f} 秒")


def format_counts(counts):
    return (
        f"总任务 {sum(counts.values())}，成功 {counts['success']}，"
        f"已完成 {counts['alreadyComplete']}，跳过 {counts['skipped']}，失败 {counts['failure']}"
    )


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_json(response):
    raw = response.read(MAX_RESPONSE_BYTES + 1)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise TaskError("接口响应超过大小限制")
    try:
        payload = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    return payload if isinstance(payload, dict) else None


def data_if_success(code, payload, title):
    if not 200 <= code < 300:
        raise TaskError(f"{title}失败，HTTP {code}")
    if payload is None or not api_true(payload.get("success")):
        raise TaskError(f"{title}未通过业务成功检查")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise TaskError(f"{title}的响应数据格式异常")
    return data


class QuWorkClient:
    def __init__(self, account, path, state, trace):
        self.original_token, self.key, proxy = account
        self.path = path
        self.state = state
        self.trace = trace
        self.token = self.original_token
        self.identity_shown = False
        self.secrets = {self.original_token}
        if isinstance(proxy, str) and proxy:
            self.secrets.add(proxy)
            parsed_proxy = urlsplit(proxy)
            if parsed_proxy.password:
                self.secrets.add(unquote(parsed_proxy.password))
        cached = state["accounts"].get(self.key)
        if isinstance(cached, dict):
            cached_token = parse_token(cached.get("accessToken"))
            if cached_token:
                self.secrets.add(cached_token)
                self.token = cached_token
        if proxy and not isinstance(proxy, str):
            raise TaskError("账号代理配置格式异常")
        proxy_handler = ProxyHandler({"https": proxy.strip()}) if proxy else ProxyHandler()
        self.http = build_opener(proxy_handler, NoRedirect())

    def request(self, method, path):
        headers = {
            "Accept": "application/json",
            "Authorization": "Bearer " + self.token,
            "Cache-Control": "no-cache",
            "Content-Type": "application/json",
            "User-Agent": "QuWork/" + CLIENT_VERSION,
            "X-QurWork-Env": "prod",
            "X-QurWork-Version": CLIENT_VERSION,
        }
        try:
            request = Request(BASE + path, headers=headers, method=method)
            try:
                response = self.http.open(request, timeout=25)
            except HTTPError as error:
                response = error
            with response:
                code = response.getcode()
                if code == 401:
                    return code, None
                return code, read_json(response)
        except TaskError:
            raise
        except Exception:
            raise TaskError("网络请求失败或超时") from None

    def refresh(self):
        with self.trace.step("登录凭据续期"):
            code, payload = self.request("GET", REFRESH_PATH)
            data = data_if_success(code, payload, "登录续期")
            token = parse_token(data.get("token"))
            expiry = timestamp_ms(data.get("expire")) or timestamp_ms(jwt_claims(token).get("exp"))
            if not token or (expiry is not None and expiry <= now_ms()):
                raise TaskError("登录续期未返回有效凭据")
            self.state["accounts"][self.key] = {
                "accessToken": token, "expiresAt": expiry, "updatedAt": now_ms(),
            }
            save_state(self.path, self.state)
            self.token = token
            self.secrets.add(token)
            self.show_identity(data)

    def show_identity(self, data):
        if self.identity_shown:
            return
        rows = [data.get("user"), data]
        uid_keys = ("publicUid", "public_uid", "uid")
        identity_keys = ("nickname", "username", "displayName", "display_name", "name", *uid_keys)
        for row in rows:
            if not isinstance(row, dict):
                continue
            for field in (
                "phone", "mobile", "phoneNumber", "phone_number", "deviceId", "device_id", "device",
                "accessToken", "access_token", "token", "refreshToken", "refresh_token",
                "session", "cookie", "Cookie", "llmToken", "apiKey", "signature",
            ):
                value = row.get(field)
                if type(value) in (str, int) and str(value).strip():
                    self.secrets.add(str(value).strip())
        for field in identity_keys:
            for row in rows:
                value = row.get(field) if isinstance(row, dict) else None
                if type(value) not in (str, int):
                    continue
                identity = str(value)
                resembles_phone = (
                    field not in uid_keys
                    and re.fullmatch(r"\+?[\d ()-]+", identity)
                    and 10 <= sum(map(str.isdigit, identity)) <= 15
                )
                if (
                    not identity.strip() or len(identity) > 200 or not identity.isprintable()
                    or any(secret in identity for secret in self.secrets)
                    or resembles_phone
                    or re.search(r"(?i)bearer\s|cookie\s*=|token\s*=|session\s*=|eyJ[\w-]+\.", identity)
                ):
                    continue
                log(f"{self.trace.label} · 官方身份 {identity}")
                self.identity_shown = True
                return

    def status(self, title):
        with self.trace.step(title):
            code, payload = self.request("GET", STATUS_PATH)
            if code == 401 or (
                payload and not api_true(payload.get("success"))
                and (payload.get("message") in ("未登录", "用户未登录")
                     or (isinstance(payload.get("error"), dict)
                         and payload["error"].get("message") in ("未登录", "用户未登录"))
                     or payload.get("msg") in ("未登录", "用户未登录"))
            ):
                self.refresh()
                code, payload = self.request("GET", STATUS_PATH)
            data = data_if_success(code, payload, title)
            claimed = data.get("claimed")
            available = data.get("can_claim")
            points = number(data.get("points"))
            streak = number(data.get("consecutive_days"))
            reset = timestamp_ms(data.get("next_refresh_at"))
            if (
                not isinstance(claimed, bool) or not isinstance(available, bool)
                or points is None or streak is None or not streak.is_integer() or reset is None
            ):
                raise TaskError("每日奖励状态格式异常")
            self.show_identity(data)
            log(
                f"{self.trace.label} · 已领取 {'是' if claimed else '否'}，"
                f"可领取 {'是' if available else '否'}，积分 {points:g}，连续 {int(streak)} 天"
            )
            return claimed, available, reset, points

    def mark_claim(self, reset, outcome):
        self.state["claims"][self.key] = {"resetAt": reset, "state": outcome, "at": now_ms()}
        save_state(self.path, self.state)

    def checkin(self, query_only):
        claimed, available, reset, points = self.status("查询每日奖励状态")
        if query_only:
            return "query"
        saved = self.state["claims"].get(self.key)
        if claimed:
            with self.trace.step("确认今日奖励", "alreadyComplete"):
                if not isinstance(saved, dict) or saved.get("state") != "claimed" or saved.get("resetAt") != reset:
                    self.mark_claim(reset, "claimed")
            return "done"

        if saved is not None and (
            not isinstance(saved, dict)
            or type(saved.get("resetAt")) is not int
            or saved.get("state") not in {"confirming", "claimed", "rejected"}
        ):
            raise TaskError("领取记录格式异常，已停止以避免重复提交")
        if saved and saved["resetAt"] == reset and saved["state"] in {"confirming", "claimed"}:
            log(f"⚠️ {self.trace.label} · 同一周期已有提交记录，当前回查尚未确认")
            return "pending"
        if not available or reset <= now_ms():
            with self.trace.step("当前没有可领取的奖励", "skipped"):
                pass
            return "inactive"

        with self.trace.step("写入防重记录"):
            self.mark_claim(reset, "confirming")
        code, payload = None, None
        try:
            with self.trace.step("提交每日奖励领取"):
                code, payload = self.request("POST", CLAIM_PATH)
                data = data_if_success(code, payload, "领取请求")
                if not api_true(data.get("granted")):
                    raise TaskError("领取接口未确认发放")
                log(f"{self.trace.label} · 领取接口确认发放，等待状态回查")
        except TaskError as error:
            log(f"⚠️ {self.trace.label} · {error}，以状态回查为准")
        try:
            confirmed, _, after_reset, after_points = self.status("回查每日奖励状态")
        except TaskError as error:
            log(f"⚠️ {self.trace.label} · {error}，已保留同周期防重记录")
            return "pending"
        if confirmed and after_reset == reset:
            with self.trace.step("保存领取确认"):
                self.mark_claim(reset, "claimed")
                data = payload.get("data") if payload else None
                credit = number(data.get("points")) if isinstance(data, dict) else None
                if credit is None:
                    credit = max(0, after_points - points)
                log(f"{self.trace.label} · 领取成功，新增积分 {credit:g}")
            return "claimed"
        if after_reset == reset and code in (400, 403, 422) and payload and payload.get("success") is False:
            # 明确拒绝且同周期回查未领取，允许人工修正配置后再次执行。
            with self.trace.step("保存明确拒绝结果"):
                self.mark_claim(reset, "rejected")
            return "failed"
        log(f"⚠️ {self.trace.label} · 尚无同周期领取确认，已保留防重记录")
        return "pending"


def wants_notification():
    mode = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode in SWITCH_OFF:
        return False
    if mode in SWITCH_ON:
        return True
    raw_selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if raw_selectors is None:
        return False  # 此脚本没有列入通知默认名单。
    names = {CATALOG_ID, SCRIPT_PATH.name}
    for root in NOTIFY_ROOTS:
        try:
            names.add(SCRIPT_PATH.relative_to(root).as_posix())
        except ValueError:
            continue
    selectors = re.split(r"[,;\s]+", raw_selectors)
    return any(fnmatch.fnmatchcase(name, selector) for name in names for selector in selectors)


# 将通知工具的输出与任务日志隔离，避免工具打印外部响应或额外的任务汇总。
PY_NOTIFY = """
import importlib.util
import sys
path, title, body = sys.argv[1:]
if path:
    from pathlib import Path
    sys.path.insert(0, str(Path(path).parent))
    spec = importlib.util.spec_from_file_location("notify", path)
else:
    spec = importlib.util.find_spec("notify")
if spec is None:
    sys.exit(4)
try:
    notify = importlib.util.module_from_spec(spec)
    sys.modules["notify"] = notify
    spec.loader.exec_module(notify)
except Exception:
    sys.exit(4)
if not callable(getattr(notify, "send", None)):
    sys.exit(4)
try:
    if notify.send(title, body) is False:
        sys.exit(5)
except Exception:
    sys.exit(5)
"""
JS_NOTIFY = """
const [file, title, body] = process.argv.slice(1);
Promise.resolve().then(async () => {
  const imported = require(file);
  const send = imported.sendNotify || imported.send || imported.default || imported;
  if (typeof send !== 'function' || await send(title, body) === false) process.exitCode = 1;
}).catch(() => { process.exitCode = 1; });
"""


def notify(body, dry_run):
    if not wants_notification():
        return "已关闭"
    if dry_run:
        log(f"⏭️ 断网预演通知摘要 · {body}")
        return "仅预览"
    configured_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    roots = ([Path(configured_dir).expanduser()] if configured_dir else []) + list(NOTIFY_ROOTS)
    python_cmd = [sys.executable, "-c", PY_NOTIFY]
    search_path = [str(SCRIPT_PATH.parent)]
    if os.getenv("PYTHONPATH"):
        search_path.append(os.environ["PYTHONPATH"])
    env = {key: value for key, value in os.environ.items() if not key.startswith("QUWORK_")}
    env["PYTHONPATH"] = os.pathsep.join(search_path)
    commands = [python_cmd + ["", TITLE, body]]
    commands.extend(
        python_cmd + [str(path.resolve()), TITLE, body]
        for root in roots if (path := root / "notify.py").is_file()
    )
    commands.extend(
        ["node", "-e", JS_NOTIFY, str(path.resolve()), TITLE, body]
        for root in roots if (path := root / "sendNotify.js").is_file()
    )
    for command in commands:
        try:
            result = subprocess.run(
                command, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL, timeout=15, check=False,
            )
        except FileNotFoundError:
            continue
        except (OSError, subprocess.SubprocessError):
            return "发送失败"
        if result.returncode == 0:
            return "已发送"
        if result.returncode != 4:
            return "发送失败"
    return "工具不可用"


def run_account(index, account, dry_run, query_only):
    trace = AccountLog(index)
    try:
        with trace.step("检查账号凭据"):
            if account is None:
                raise TaskError("缺少有效的 QuWork 访问凭据")
        if dry_run:
            plan = "查询奖励状态" if query_only else "查询状态、按条件领取并回查"
            with trace.step(f"预演 {plan}", "skipped"):
                log(f"{trace.label} · 预演通过，未发起请求或写入状态")
            outcome = "dry-run"
        else:
            path = state_path()
            with state_lock(path):
                with trace.step("读取本地状态"):
                    state = load_state(path)
                outcome = QuWorkClient(account, path, state, trace).checkin(query_only)
    except Exception as error:
        outcome = "failed"
        detail = str(error) if isinstance(error, TaskError) else "本地状态或运行环境异常"
        log(f"❌ {trace.label} · {detail}")
    if outcome in {"failed", "pending"} and not trace.counts["failure"]:
        with trace.step("核对账号结果", "failure"):
            pass
    log(f"{trace.label} · 结果 [{outcome}]")
    trace.finish()
    return outcome, trace.counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", action="store_true", help="只查询每日奖励状态")
    parser.epilog = (
        "设置 QUWORK_ACCOUNTS，每行一条访问凭据，兼容旧版账号 JSON。"
        "设置 QUWORK_DRY_RUN=1 可进行断网预演。"
    )
    args = parser.parse_args()
    started = datetime.now().astimezone()
    start = time.monotonic()
    dry_setting = os.getenv("QUWORK_DRY_RUN", "").strip().lower()
    invalid_dry_setting = dry_setting and dry_setting not in SWITCH_ON | SWITCH_OFF
    dry_run = bool(invalid_dry_setting or dry_setting in SWITCH_ON)
    query_only = args.query or enabled("QUWORK_QUERY_ONLY")
    accounts = parse_accounts()
    mode = "dry-run" if dry_run else ("query" if query_only else "checkin")
    mode_label = "断网预演" if dry_run else ("只查询" if query_only else "查询并领取")
    log(f"========== {TITLE} ==========")
    log(f"开始时间 {started.isoformat(timespec='seconds')} · 模式 {mode_label} · 账号数 {len(accounts)}")
    counts = Counter()
    outcomes = Counter()
    if invalid_dry_setting:
        log("❌ 阶段 01 检查运行配置 · QUWORK_DRY_RUN 开关无效 · 0.00 秒")
    elif not accounts:
        log("❌ 阶段 01 检查账号配置 · 未找到 QUWORK_ACCOUNTS 或 QUWORK_ACCESS_TOKEN · 0.00 秒")
    else:
        for index, account in enumerate(accounts, 1):
            outcome, steps = run_account(index, account, dry_run, query_only)
            outcomes[outcome] += 1
            counts.update(steps)

    failed = len(accounts) if invalid_dry_setting else outcomes["failed"] + outcomes["pending"]
    successful = len(accounts) - failed
    if invalid_dry_setting or not accounts or all(account is None for account in accounts):
        status = "configuration-error"
    elif failed:
        status = "partial-failure" if successful else "failure"
    else:
        status = "dry-run" if dry_run else "success"
    summary = (
        f"QuWork：claimed={outcomes['claimed']}, done={outcomes['done']}, "
        f"inactive={outcomes['inactive']}, pending={outcomes['pending']}, failed={outcomes['failed']}"
    )
    labels = {
        "configuration-error": "配置错误", "partial-failure": "部分账号失败",
        "failure": "执行失败", "dry-run": "预演通过", "success": "执行成功",
    }
    stats = (
        f"{labels[status]}，账号总数 {len(accounts)}，成功 {successful}，"
        f"失败 {failed}，待确认 {outcomes['pending']}"
    )
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        notification = notify((stats + "\n" + _ql_run_footer), dry_run)
    except Exception:
        notification = "发送失败"
    finished = datetime.now().astimezone()
    duration = round(time.monotonic() - start, 2)
    _ql_log_print(summary)
    _ql_log_print("----------------------------------------")
    log(f"账号统计 · {stats}")
    log(f"子任务统计 · {format_counts(counts)}")
    log(f"完成时间 {finished.isoformat(timespec='seconds')} · 耗时 {duration:.2f} 秒 · 通知 {notification}")
    log(f"最终状态 {labels[status]}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps(
        {
            "status": status, "mode": mode, "total": len(accounts), "success": successful,
            "failed": failed, "outcomes": dict(outcomes),
            "steps": {"total": sum(counts.values()), **{key: counts[key] for key in COUNTERS}},
            "startTime": started.isoformat(timespec="seconds"),
            "finishTime": finished.isoformat(timespec="seconds"),
            "durationSeconds": duration, "notification": notification,
        },
        separators=(",", ":"), ensure_ascii=False,
    ))
    print(_ql_run_footer, flush=True)
    return 0 if status in {"dry-run", "success"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
