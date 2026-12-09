#!/usr/bin/env python3
# name: Trustoken 每日签到与奖励
# cron: 10 11 * * *
# SPDX-License-Identifier: MIT
# 改编自 L0NE-6/Trustoken-Daily 的 trustoken_daily.py
# https://github.com/L0NE-6/Trustoken-Daily/tree/24cb94b02b0765afac8fc7ffcf585a16cee112fd
"""在青龙中运行 Trustoken 每日签到和奖励领取。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
from collections import Counter
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from fnmatch import fnmatchcase
from http.cookiejar import CookieJar
import http.client
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import (
    HTTPCookieProcessor, HTTPRedirectHandler, ProxyHandler, Request, build_opener,
)


_QL_LOG_TITLE = 'Trustoken 每日签到与奖励'
_QL_LOG_MODE_VARS = ('TRUSTOKEN_DRY_RUN',)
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




TITLE = "Trustoken 每日签到与奖励"
VERSION = "1.0.0"
CATALOG_ID = "fb56d919f60646af"
BASE = "https://www.trustoken.cn"
SELF_PATH = "/api/user/self"
CHECKIN_STATUS_PATH = "/api/user/checkin/status"
CHECKIN_PATH = "/api/user/checkin"
DAILY_TASKS_PATH = "/api/user/daily_tasks/status"
DAILY_CLAIM_PATH = "/api/user/daily_tasks/claim"
TIMEOUT = 20
MAX_RESPONSE = 1024 * 1024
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


class TrustokenError(Exception):
    """只使用脚本定义的脱敏诊断信息。"""


class ApiError(TrustokenError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class Account:
    label: str
    token: str = ""
    uid: str = ""
    error: str = ""


@dataclass
class Counts:
    success: int = 0
    alreadyComplete: int = 0
    skipped: int = 0
    failed: int = 0

    def add(self, other):
        for key, value in asdict(other).items():
            setattr(self, key, getattr(self, key) + value)

    def record(self):
        values = asdict(self)
        return {"total": sum(values.values()), **values}


@dataclass
class AccountResult:
    account: Account
    ok: bool
    outcome: str
    message: str
    credit: float = 0
    detail: dict = field(default_factory=dict)
    counts: Counts = field(default_factory=Counts)
    configuration_error: bool = False


def log(message):
    _ql_log_print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


@contextmanager
def stage(label, number, name):
    start = time.monotonic()
    log(f"{label} · 阶段 {number} · {name}")
    try:
        yield
    finally:
        log(f"{label} · 阶段 {number}结束 · {time.monotonic() - start:.2f} 秒")


def env(name):
    return os.getenv(name, "").strip()


def parse_accounts(raw, default_uid=""):
    accounts = []
    for line in raw.split("\n"):
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        label = f"TRUSTOKEN-{len(accounts) + 1}"
        uid, token = default_uid, entry
        prefix, colon, remaining = entry.partition(":")
        if colon and (not prefix.strip() or re.fullmatch(r"[0-9]+", prefix.strip())):
            uid, token = prefix.strip() or default_uid, remaining
        elif "|" in entry:
            _, _, token = entry.partition("|")
            legacy_token, separator, suffix = token.rpartition("|")
            if separator and re.fullmatch(r"[0-9]*", suffix.strip()):
                token, uid = legacy_token, suffix.strip() or default_uid
        token = token.strip()
        if token[:7].lower() == "bearer ":
            token = token[7:].strip()
        if not re.fullmatch(r"[ -~]{1,4096}", token):
            accounts.append(Account(label, error="访问令牌为空、过长或含无效字符"))
        elif uid and not re.fullmatch(r"[0-9]{1,64}", uid):
            accounts.append(Account(label, error="用户编号必须为数字"))
        else:
            accounts.append(Account(label, token, uid))
    return accounts


def unique_accounts(accounts):
    seen = set()
    selected = []
    for account in accounts:
        if not account.error:
            identity = (account.token, account.uid)
            if identity in seen:
                continue
            seen.add(identity)
        selected.append(account)
    return selected


class Session:
    def __init__(self, account):
        self.opener = build_opener(ProxyHandler({}), NoRedirect(), HTTPCookieProcessor(CookieJar()))
        self.headers = {
            "Authorization": f"Bearer {account.token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "AiPy/2.1.1",
        }
        if account.uid:
            self.headers["New-Api-User"] = account.uid

    def request(self, method, path, *, body=None, soft=False):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        request = Request(BASE + path, data=data, headers=self.headers, method=method)
        try:
            with self.opener.open(request, timeout=TIMEOUT) as response:
                content = response.read(MAX_RESPONSE + 1)
        except HTTPError as exc:
            with exc:
                raise ApiError(f"接口返回 HTTP {exc.code}") from None
        except (URLError, OSError, http.client.HTTPException):
            raise TrustokenError("网络请求失败或超时") from None
        if len(content) > MAX_RESPONSE:
            raise TrustokenError("接口响应超过大小限制")
        try:
            payload = json.loads(content)
        except (ValueError, RecursionError):
            raise TrustokenError("接口返回无效 JSON") from None
        if not isinstance(payload, dict):
            raise TrustokenError("接口响应不是 JSON 对象")
        if not soft and payload.get("success", True) is not True:
            raise ApiError("接口未确认业务成功")
        return payload


def response_data(payload):
    return payload.get("data", payload)


def looks_like_phone(value):
    if re.search(r"(?<!\d)(?:\+?86[ -]?)?1[3-9]\d{9}(?!\d)", value):
        return True
    compact = re.sub(r"[ ()-]", "", value)
    return bool(re.fullmatch(r"\+[0-9]{7,15}|(?:86)?1[3-9][0-9]{9}", compact))


def account_profile(session, account, tokens):
    try:
        data = response_data(session.request("GET", SELF_PATH))
        if not isinstance(data, dict):
            raise TrustokenError("账号资料缺少有效对象")
    except TrustokenError:
        if account.uid:
            log("⚠️ 暂未取得账号资料，使用已配置的用户编号查询业务状态")
            return
        raise
    value = data.get("id") or data.get("user_id")
    uid = str(value) if isinstance(value, (str, int)) and not isinstance(value, bool) else ""
    if not re.fullmatch(r"[0-9]{1,64}", uid):
        if not account.uid:
            raise TrustokenError("账号资料缺少有效用户编号")
    elif account.uid and int(uid) != int(account.uid):
        raise ApiError("账号资料中的用户编号与配置不一致")
    elif not account.uid:
        session.headers["New-Api-User"] = uid

    log("✅ 账号资料查询成功")
    for key in ("display_name", "nickname", "username", "public_uid"):
        identity = data.get(key)
        if key == "public_uid" and type(identity) is int:
            identity = str(identity)
        if (
            isinstance(identity, str) and identity.strip() and identity.isprintable()
            and not any(token in identity for token in tokens)
            and not looks_like_phone(identity)
        ):
            log(f"账号身份 · {identity}")
            break


def checked_in(session):
    data = response_data(session.request("GET", CHECKIN_STATUS_PATH))
    if not isinstance(data, dict) or not isinstance(data.get("checked_in_today"), bool):
        raise TrustokenError("签到状态缺少布尔字段 checked_in_today")
    return data["checked_in_today"]


def reward(payload):
    data = response_data(payload)
    if isinstance(data, dict):
        for key in ("total_reward", "reward", "reward_amount"):
            try:
                amount = float(data.get(key) or 0)
            except (TypeError, ValueError, OverflowError):
                continue
            if math.isfinite(amount) and amount > 0:
                return amount
    return 0.0


def run_checkin(session, result):
    if checked_in(session):
        result.counts.alreadyComplete += 1
        result.detail["checkin"] = {"outcome": "done", "checked_in_today": True}
        log("☑️ 签到状态确认今日已签到")
        return
    log("查询确认今日未签到，提交一次签到")
    response = {}
    try:
        response = session.request("POST", CHECKIN_PATH, soft=True)
        if response.get("success") is not True:
            log("⚠️ 签到提交未明确确认成功，查询最终状态")
    except TrustokenError as exc:
        log(f"⚠️ 签到提交结果未确认 · {exc}，查询最终状态")
    if not checked_in(session):
        raise ApiError("签到回读仍显示今日未签到")
    amount = reward(response)
    result.credit += amount
    result.counts.success += 1
    result.detail["checkin"] = {"outcome": "claimed", "checked_in_today": True, "reward": amount}
    log(f"✅ 签到回读确认完成 · 本次报告奖励 {amount:g}")


def daily_tasks(session):
    data = response_data(session.request("GET", DAILY_TASKS_PATH))
    rows = data.get("tasks") if isinstance(data, dict) else None
    if not isinstance(rows, list) or any(
        not isinstance(row, dict) or not isinstance(row.get("status"), str)
        or not row["status"].strip() for row in rows
    ):
        raise TrustokenError("每日任务清单缺少有效任务状态")
    return rows


def task_done(task):
    status = task["status"].lower()
    if status in {"claimed", "completed", "complete", "done"}:
        return True
    if status in {"claimable", "in_progress", "locked"}:
        return False
    try:
        progress, target = float(task["progress"]), float(task["target"])
        return math.isfinite(progress) and math.isfinite(target) and 0 < target <= progress
    except (KeyError, TypeError, ValueError, OverflowError):
        return False


def task_key(task):
    value = task.get("task_type")
    return str(value).strip() if type(value) in (str, int) else ""


def task_view(tasks):
    safe_states = {"claimed", "completed", "complete", "done", "claimable", "in_progress", "locked"}
    rows = []
    for task in tasks:
        state = task["status"].lower()
        row = {"status": state if state in safe_states else None}
        for key in ("progress", "target"):
            value = task.get(key)
            row[key] = value if type(value) is int or (type(value) is float and math.isfinite(value)) else None
        rows.append(row)
    return rows


def run_daily_tasks(session, result):
    tasks = daily_tasks(session)
    log(f"每日任务状态查询成功 · {len(tasks)} 项")
    result.detail["daily_tasks"] = task_view(tasks)
    confirmed = []
    key_counts = Counter(task_key(task) for task in tasks)
    for index, task in enumerate(tasks, 1):
        state = task["status"].lower()
        if state != "claimable":
            if task_done(task):
                result.counts.alreadyComplete += 1
                log(f"☑️ 每日任务 {index} 已完成")
            else:
                result.counts.skipped += 1
                log(f"⏭️ 每日任务 {index} 当前不可领取")
            continue
        key = task_key(task)
        if not key or key_counts[key] != 1:
            result.counts.failed += 1
            log(f"❌ 每日任务 {index} 缺少有效且唯一的任务类型")
            continue
        try:
            payload = session.request("POST", DAILY_CLAIM_PATH, body={"task_type": key})
            if payload.get("success") is not True:
                raise ApiError("领取接口缺少业务成功确认")
        except TrustokenError as exc:
            result.counts.failed += 1
            log(f"❌ 每日任务 {index} 领取失败 · {exc}")
            continue
        confirmed.append((index, key, reward(payload)))
        log(f"✅ 每日任务 {index} 的领取请求已受理，等待回读")

    result.detail["claimed_tasks"] = []
    if not confirmed:
        return
    try:
        rows_after = daily_tasks(session)
    except TrustokenError as exc:
        result.counts.failed += len(confirmed)
        log(f"❌ {len(confirmed)} 项领取结果无法核对 · {exc}")
        return
    tasks_after = {}
    duplicate_keys = set()
    for row in rows_after:
        key = task_key(row)
        if key in tasks_after:
            duplicate_keys.add(key)
        tasks_after[key] = row
    result.detail["daily_tasks_before"] = result.detail["daily_tasks"]
    result.detail["daily_tasks_after"] = result.detail["daily_tasks"] = task_view(rows_after)
    for index, key, amount in confirmed:
        if key in duplicate_keys or key not in tasks_after or not task_done(tasks_after[key]):
            result.counts.failed += 1
            log(f"❌ 每日任务 {index} 领取后回读未确认完成")
            continue
        result.counts.success += 1
        result.credit += amount
        result.detail["claimed_tasks"].append({"index": index, "reward": amount})
        log(f"✅ 每日任务 {index} 回读确认完成 · 本次报告奖励 {amount:g}")


def run_account(account, dry_run, tokens):
    result = AccountResult(account, False, "failed", "账号任务执行失败")
    label = account.label
    with stage(label, 1, "校验账号配置"):
        if account.error:
            result.counts.failed += 1
            result.configuration_error = True
            result.message = account.error
            log(f"❌ {account.error}")
            return result
        log("✅ 账号配置格式有效")
    actions = ("读取账号资料", "查询与执行签到", "查询与领取每日奖励")
    if dry_run:
        for number, name in enumerate(actions, 2):
            with stage(label, number, name):
                log("⏭️ 断网预演跳过远程查询及提交")
                result.counts.skipped += 1
        result.ok, result.outcome, result.message = True, "dry-run", "断网预演通过"
        return result
    session = Session(account)
    with stage(label, 2, actions[0]):
        try:
            account_profile(session, account, tokens)
        except TrustokenError as exc:
            result.counts.failed += 1
            result.counts.skipped += 2
            log(f"❌ {exc}")
            return result
    with stage(label, 3, actions[1]):
        try:
            run_checkin(session, result)
        except TrustokenError as exc:
            result.counts.failed += 1
            result.counts.skipped += 1
            log(f"❌ {exc} · 跳过每日奖励领取")
            return result
    with stage(label, 4, actions[2]):
        try:
            run_daily_tasks(session, result)
        except TrustokenError as exc:
            result.counts.failed += 1
            log(f"❌ {exc}")
    if not result.counts.failed:
        result.ok = True
        result.outcome = "claimed" if result.counts.success else "done"
        result.message = "签到状态和可领取奖励均已核对"
    return result


def append_jsonl(path, result):
    record = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "provider": "trustoken",
        "label": result.account.label,
        "outcome": result.outcome,
        "ok": result.ok,
        "credit": result.credit,
        "message": result.message,
        "detail": result.detail,
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, allow_nan=False, sort_keys=True) + "\n")


def notification_enabled(args, status):
    mode = env("QINGLONG_NOTIFY").lower()
    legacy = env("TRUSTOKEN_NOTIFY").lower()
    if args.no_notify or mode in DISABLED or legacy in DISABLED | {"none"}:
        return False
    if legacy in {"fail", "failure", "failed"} and status not in {
        "failure", "partial-failure", "configuration-error",
    }:
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return mode in ENABLED
    path = Path(__file__).resolve()
    names = {CATALOG_ID, path.name, "trustoken_daily.py"}
    for directory in path.parents:
        if directory.name == "scripts":
            names.add(path.relative_to(directory).as_posix())
    return any(
        fnmatchcase(name, pattern)
        for pattern in re.split(r"[,;\s]+", selection.strip())
        if pattern
        for name in names
    )


# 在子进程中隔离青龙通知模块的输出和退出码，并限制通知耗时。
PYTHON_NOTIFY = r"""
import importlib
import importlib.util
import json
import os
import sys

title, body, offline, script_dir, paths = json.load(sys.stdin)
if offline:
    blocked = (
        "socket.", "subprocess.", "ctypes.", "os.exec", "os.spawn",
        "os.posix_spawn", "os.fork", "os.system", "os.startfile", "os.openpty",
        "os.popen",
    )
    denied = False

    def guard(event, args):
        global denied
        if event.startswith(blocked):
            denied = True
            raise PermissionError("offline notification")

    sys.addaudithook(guard)
    import site
    site.main()

def load(path):
    spec = importlib.util.spec_from_file_location("notify", path)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(path))
    spec.loader.exec_module(module)
    return module

sys.path.insert(0, script_dir)
try:
    module = importlib.import_module("notify")
except Exception:
    module = None
send = getattr(module, "send", None)
if not callable(send):
    for path in paths:
        if not os.path.isfile(path):
            continue
        try:
            send = getattr(load(path), "send", None)
        except Exception:
            continue
        if callable(send):
            break
if not callable(send):
    sys.exit(3)
try:
    outcome = send(title, body)
except Exception:
    sys.exit(4)
sys.exit(4 if outcome is False or (offline and denied) else 0)
"""

NODE_NOTIFY = r"""
const fs = require('fs');
const [title, body] = JSON.parse(fs.readFileSync(0, 'utf8'));
Promise.resolve().then(() => require(process.argv[1]).sendNotify(title, body))
  .then(result => { if (result === false) process.exitCode = 4; })
  .catch(() => { process.exitCode = 4; });
"""


def call_notifier(command, payload):
    child_env = {
        key: value for key, value in os.environ.items()
        if key not in {"TRUSTOKEN_TOKENS", "TRUSTOKEN_TOKEN", "TRUSTOKEN_UID"}
    }
    try:
        result = subprocess.run(
            command, input=json.dumps(payload), text=True, encoding="utf-8",
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=child_env, timeout=20, check=False,
        )
        return result.returncode
    except (OSError, ValueError, subprocess.SubprocessError):
        return 4


def notify(args, dry_run, status, accounts, *, _ql_footer=""):
    if not notification_enabled(args, status):
        return "disabled", "⏭️ 按通知配置跳过发送"
    body = (
        (f"状态 {STATUS_LABELS[status]}\n"
        f"账号总数 {accounts['total']}，成功 {accounts['success']}，失败 {accounts['failed']}" + ("\n" + _ql_footer if _ql_footer else ""))
    )
    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if env("QINGLONG_NOTIFY_DIR"):
        directories.insert(0, Path(env("QINGLONG_NOTIFY_DIR")).resolve())
    paths = [str(directory / "notify.py") for directory in directories]
    python_flags = ["-I", "-S", "-B"] if dry_run else ["-B"]
    code = call_notifier(
        [sys.executable, *python_flags, "-c", PYTHON_NOTIFY],
        [TITLE, body, dry_run, str(Path(__file__).resolve().parent), paths],
    )
    if dry_run:
        if code == 0:
            return "offline", "⏭️ 已将预演摘要交给本地通知模块，保持断网"
        return "offline", "⏭️ 已生成预演通知摘要，离线通知模块不可用或需要联网"
    if code == 0:
        return "submitted", "✅ 已将摘要交给青龙通知模块"
    # 仅在 Python 通知模块不可用时改用 JS，防止部分发送后重新推送。
    if code == 3:
        for directory in directories:
            path = directory / "sendNotify.js"
            if path.is_file() and shutil.which("node"):
                if call_notifier(["node", "-e", NODE_NOTIFY, str(path)], [TITLE, body]) == 0:
                    return "submitted", "✅ 已将摘要交给青龙通知模块"
                break
        else:
            return "unavailable", "⚠️ 青龙通知模块不可用"
    return "failed", "⚠️ 青龙通知调用失败"


STATUS_LABELS = {
    "success": "业务核验成功",
    "partial-failure": "部分账号失败",
    "failure": "账号任务失败",
    "configuration-error": "配置错误",
    "dry-run": "断网预演通过",
}


class ArgumentError(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ArgumentError("命令行参数无效，请查阅 --help")


def build_parser():
    parser = Parser(description=TITLE)
    parser.add_argument("--only", type=int, help="仅处理指定的账号序号，从 1 开始")
    parser.add_argument("--no-notify", action="store_true", help="关闭本次青龙通知")
    parser.add_argument("--jsonl", default=env("TRUSTOKEN_JSONL"), help="追加脱敏账号结果的文件路径")
    parser.add_argument("--version", action="version", version=VERSION)
    return parser


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    started = datetime.now().astimezone()
    clock = time.monotonic()
    dry_mode = env("TRUSTOKEN_DRY_RUN").lower()
    dry_run = dry_mode not in DISABLED | {""}
    try:
        args = build_parser().parse_args(argv)
        error = ""
    except ArgumentError as exc:
        args = argparse.Namespace(only=None, no_notify=False, jsonl="")
        error = str(exc)
    if dry_run and dry_mode not in ENABLED and not error:
        error = "TRUSTOKEN_DRY_RUN 开关值无效"
    accounts = parse_accounts(env("TRUSTOKEN_TOKENS") or env("TRUSTOKEN_TOKEN"), env("TRUSTOKEN_UID"))
    tokens = tuple(account.token for account in accounts if account.token)
    if not error and args.only is not None and args.only != 0:
        if 1 <= args.only <= len(accounts):
            accounts = [accounts[args.only - 1]]
        else:
            error = "--only 超出已配置的账号范围"
    accounts = unique_accounts(accounts)
    if not accounts and not error:
        error = "请配置 TRUSTOKEN_TOKENS，每个非空行填写一个账号"

    _ql_log_print(f"========== {TITLE} ==========", flush=True)
    log(f"开始时间 · {started:%Y-%m-%d %H:%M:%S %Z}")
    log(f"运行模式 · {'断网预演' if dry_run else '正式任务'}")
    log(f"账号数 · {0 if error else len(accounts)}")
    totals = Counts()
    results = []
    if error:
        accounts = []
        with stage("任务", 1, "校验运行配置"):
            log(f"❌ {error}")

    for account in accounts:
        _ql_log_account_entry(accounts, None)
        start = time.monotonic()
        log(f"---------- {account.label} ----------")
        try:
            result = run_account(account, dry_run, tokens)
        except Exception:
            result = AccountResult(account, False, "failed", "账号执行发生未预期错误", counts=Counts(failed=1))
            log(f"❌ {result.message}")
        results.append(result)
        totals.add(result.counts)
        statistics = result.counts.record()
        log(
            f"{'✅' if result.ok else '❌'} {account.label} · {result.message} · 奖励 {result.credit:g}"
            f" · 总任务 {statistics['total']}，成功 {statistics['success']}，"
            f"已完成 {statistics['alreadyComplete']}，跳过 {statistics['skipped']}，失败 {statistics['failed']}"
            f" · 耗时 {time.monotonic() - start:.2f} 秒"
        )
        if args.jsonl and not dry_run:
            try:
                append_jsonl(args.jsonl, result)
            except (OSError, ValueError):
                log("⚠️ 无法写入已配置的 JSONL 结果")

    successes = sum(result.ok for result in results)
    failures = len(results) - successes
    if error or (results and all(result.configuration_error for result in results)):
        status, exit_code = "configuration-error", 2
    elif failures:
        status, exit_code = ("partial-failure" if successes else "failure"), 1
    else:
        status, exit_code = ("dry-run" if dry_run else "success"), 0
    account_counts = {"total": len(results), "success": successes, "failed": failures}
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        notification, notice = notify(args, dry_run, status, account_counts, _ql_footer=_ql_run_footer)
    except Exception:
        notification, notice = "failed", "⚠️ 青龙通知调用失败"
    finished = datetime.now().astimezone()
    elapsed = round(time.monotonic() - clock, 2)
    statistics = totals.record()
    _ql_log_print("----------------------------------------", flush=True)
    log(f"账号统计 · 总数 {len(results)}，成功 {successes}，失败 {failures}")
    log(
        f"子任务统计 · 总数 {statistics['total']}，成功 {statistics['success']}，"
        f"已完成 {statistics['alreadyComplete']}，跳过 {statistics['skipped']}，失败 {statistics['failed']}"
    )
    log(f"通知状态 · {notice}")
    log(f"完成时间 · {finished:%Y-%m-%d %H:%M:%S %Z} · 总耗时 {elapsed:.2f} 秒")
    log(f"最终状态 · {STATUS_LABELS[status]}")
    summary = {
        "applicationKey": "trustoken", "mode": "dry-run" if dry_run else "live",
        "status": status, "exitCode": exit_code, "accounts": account_counts,
        "tasks": statistics, "startedAt": started.isoformat(), "finishedAt": finished.isoformat(),
        "durationSeconds": elapsed, "notification": notification,
    }
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
