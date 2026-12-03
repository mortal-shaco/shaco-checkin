#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 老王FIP签到
# cron: 7 10 * * *
# qinglong-notification-tasks: 验证会话与登录,每日签到与结果核验,读取签到统计
# SPDX-License-Identifier: MIT
# 上游 zephyr-xiao/qinglong-script，作者 zephyr_xiao，MIT 许可。
"""老王 FIP 论坛会话状态、免验证签到和统计。"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

from dataclasses import dataclass, field
from datetime import datetime
import fnmatch
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import random
import re
import stat
import subprocess
import sys
import tempfile
import time
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit

# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request


_QL_LOG_TITLE = '老王FIP签到'
_QL_LOG_MODE_VARS = ('LWFIP_DRY_RUN',)
_QL_LOG_SCHEMA = (('',), ('accountStatistics',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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

TITLE = "老王FIP签到"
CATALOG = "91d3322eb735e2d2"
DEFAULT_BASE_URL = "https://laowangfip372.vip"
LOGIN_PATH = "/member.php?mod=logging&action=login"
FORUM_PATH = "/forum.php"
SIGN_PATH = "/plugin.php?id=k_misign:sign"
CACHE_DIR = Path(__file__).resolve().parent
PROXY_KEYS = ("LWFIP_PROXY", "HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy")
STEPS = ("验证会话与登录", "每日签到与结果核验", "读取签到统计")
ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌"}
VERIFICATION = re.compile(
    r"v2_captcha_form|cf-chl-|challenge-platform|cf-turnstile|"
    r"verify you are human|too many requests|rate[ _-]?limit|access denied|"
    r"(?:請|请)(?:先)?(?:完成|通過|通过|輸入|输入)(?:人機|人机|滑塊|滑块|安全|登入|登录)?(?:驗證|验证)|"
    r"(?:驗證碼|验证码)(?:必填|錯誤|错误|不正確|不正确)|"
    r"操作(?:過於|过于)[頻频]繁|请求过于频繁|請求過於頻繁|訪問受限|访问受限|風控|风控|限流|"
    r"(?:登[錄录]|訪問|访问).{0,6}[頻频]繁|暫時鎖定|暂时锁定|安全[提詢询][問问].{0,10}(?:错误|錯誤|必填)", re.I)
PLAIN_SIGN = re.compile(r"(?:免(?:验证|驗證|验证码|驗證碼)(?:签到|簽到)|"
                        r"(?:签到|簽到)(?:无需|無需)(?:验证|驗證|验证码|驗證碼)|"
                        r"(?:无需|無需)(?:验证码|驗證碼|验证|驗證)(?:即可|可)(?:签到|簽到))")
NAME = re.compile(r"[A-Za-z0-9_.!#$%&'*+^`|~-]+")
COOKIE_START = re.compile(r"(?:^|;)\s*(?:[A-Za-z0-9_]+_)?(?:auth|saltkey)\s*=", re.I)
INTERRUPT_HTTP = {401, 403, 418, 423, 429, 503}
REDIRECTS = {301, 302, 303, 307, 308}


class SafeError(Exception):
    """Clean error whose message never includes secrets or complete replies."""


class StopService(SafeError):
    pass


class NeedsLogin(SafeError):
    pass


@dataclass
class Account:
    username: str = field(default="", repr=False)
    password: str = field(default="", repr=False)
    cookies: dict = field(default_factory=dict, repr=False)
    error: str = ""

    @property
    def identities(self):
        return cookie_ids(self.cookies) if self.cookies else {("username", self.username.casefold())}


def stamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def log(message):
    _ql_log_print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def enabled(key, default=False):
    value = os.getenv(key, "").strip().lower()
    return default if not value else value in {"1", "true", "yes", "y", "on"}


def integer(key, default, minimum):
    try:
        result = int(os.getenv(key) or default)
    except ValueError:
        raise SafeError(f"{key} 须为整数") from None
    if result < minimum:
        raise SafeError(f"{key} 超出有效范围")
    return result


def config():
    base = (os.getenv("LWFIP_BASE_URL") or DEFAULT_BASE_URL).strip().rstrip("/")
    try:
        parsed = urlsplit(base)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None or parsed.password is not None
                or parsed.query or parsed.fragment or parsed.path or "\\" in base or not all(c.isprintable() for c in base)):
            raise ValueError
        if parsed.port is not None and not 1 <= parsed.port <= 65535:
            raise ValueError
    except ValueError:
        raise SafeError("LWFIP_BASE_URL 须为无凭据、无路径的本人核对过的官方 HTTPS 源站") from None
    proxy = next(((os.environ[key].strip(), key) for key in PROXY_KEYS if os.environ.get(key, "").strip()), ("", ""))
    if enabled("LWFIP_PROXY_REQUIRED") and not proxy[0]:
        raise SafeError("要求代理时须提供 LWFIP_PROXY 或原有青龙全局代理变量")
    return (base, proxy, integer("LWFIP_TIMEOUT", 30, 1), integer("LWFIP_MAX_RETRY", 5, 1),
            integer("LWFIP_RETRY_INTERVAL", 60, 0), enabled("LWFIP_COOKIE_CACHE"))


def valid_pair(name, value):
    return (isinstance(name, str) and NAME.fullmatch(name) and isinstance(value, str)
            and 0 < len(value) <= 32768 and value.isascii() and value.isprintable()
            and ";" not in value and not value.startswith((" ", "\t")))


def parse_cookie(raw):
    label, sep, tail = raw.partition("|")
    if sep and COOKIE_START.search(tail) and not COOKIE_START.search(label):
        raw = tail.strip()
    if raw.lower().startswith("cookie:"):
        raw = raw[7:].strip()
    cookies = {}
    for part in raw.strip(" ;").split(";"):
        name, sep, value = part.strip().partition("=")
        if not sep or name in cookies or not valid_pair(name, value):
            raise SafeError("Cookie 字段格式无效")
        cookies[name] = value
    if not COOKIE_START.search(";".join(f"{name}=" for name in cookies)):
        raise SafeError("Cookie 需要本人论坛 auth 或 saltkey 字段")
    return cookies


def read_accounts():
    accounts = []
    for key in ("LWFIP_ACCOUNTS", "LWFIP_COOKIE"):
        for raw in os.getenv(key, "").splitlines():
            if not raw.strip():
                continue
            try:
                value = raw.strip()
                username, sep, password = raw.partition("#")
                password_line = (key == "LWFIP_ACCOUNTS" and sep and not any(mark in username for mark in "=;|")
                                 and not value.lower().startswith("cookie:"))
                if not password_line and (key == "LWFIP_COOKIE" or value.lower().startswith("cookie:")
                       or COOKIE_START.search(value) or "|" in value and COOKIE_START.search(value.partition("|")[2])):
                    accounts.append(Account(cookies=parse_cookie(value)))
                else:
                    if not (sep and username.strip() and password and username.isprintable() and password.isprintable()):
                        raise SafeError("账号行需要 用户名#密码 或本人论坛 Cookie")
                    accounts.append(Account(username.strip(), password))
            except SafeError as error:
                accounts.append(Account(error=str(error)))
    if not accounts:
        raise SafeError("请设置 LWFIP_ACCOUNTS 或 LWFIP_COOKIE")
    return accounts


def cookie_ids(fields):
    found = set()
    if fields:
        payload = json.dumps(sorted(fields.items()), separators=(",", ":")).encode()
        found.add(("cookie", hashlib.sha256(payload).digest()))
    for key, value in fields.items():
        if key.lower() == "auth" or key.lower().endswith("_auth"):
            found.add(("session", hashlib.sha256(value.encode()).digest()))
    return found


def cache_path(base, username):
    digest = hashlib.sha256((base + "\0" + username).encode("utf-8")).hexdigest()[:24]
    return CACHE_DIR / f"cookie_{digest}.json"


def cache_rows(rows, host):
    if not isinstance(rows, list) or not rows or len(rows) > 160:
        return []
    for row in rows:
        if not isinstance(row, dict) or not valid_pair(row.get("name"), row.get("value")):
            return []
        domain, path = row.get("domain") or host, row.get("path") or "/"
        if (not isinstance(domain, str) or domain.lower().lstrip(".") != host.lower()
                or not isinstance(path, str) or not path.startswith("/") or not path.isascii()
                or not path.isprintable() or path.startswith("//")):
            return []
    return rows


def read_cache(base, username):
    path = cache_path(base, username)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as handle:
            meta = os.fstat(handle.fileno())
            if (not stat.S_ISREG(meta.st_mode) or meta.st_uid != os.geteuid()
                    or meta.st_mode & 0o077):
                raise SafeError("旧会话缓存须为本人所有的私有普通文件，权限 0600")
            raw = handle.read(524289)
        if len(raw) > 524288:
            raise SafeError("旧会话缓存超过安全读取大小")
        rows = cache_rows(json.loads(raw), urlsplit(base).hostname)
        if not rows:
            raise SafeError("旧会话缓存字段或源站校验未通过")
        return rows
    except FileNotFoundError:
        return []
    except (OSError, ValueError, UnicodeError, RecursionError):
        raise SafeError("无法安全读取旧会话缓存，请在官网正常登录后更新会话") from None


def save_cache(base, username, cookies):
    rows = [{"name": item.name, "value": item.value, "domain": item.domain, "path": item.path} for item in cookies]
    if not cache_rows(rows, urlsplit(base).hostname):
        return False
    target = cache_path(base, username)
    temp = None
    try:
        if target.is_symlink():
            return False
        fd, temp = tempfile.mkstemp(prefix=".cookie_", dir=target.parent)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(rows, stream, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, target)
        return True
    except OSError:
        return False
    finally:
        if temp and os.path.exists(temp):
            os.unlink(temp)


class ForumPage(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.hidden = 0
        self.signed = False
        self.logout = False
        self.identity = []
        self.identity_active = False
        self.current = None
        self.controls = []
        self.text = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        fields = {key: value or "" for key, value in attrs}
        if tag in ("script", "style", "template"):
            self.hidden += 1
        if self.hidden:
            return
        if tag in ("span", "a", "button") and "btnvisted" in fields.get("class", "").split():
            self.signed = True
        if tag == "a" and "action=logout" in fields.get("href", ""):
            self.logout = True
        if tag == "strong" and "vwmy" in fields.get("class", "").split():
            self.identity_active = True
        if tag == "form" or tag == "a" and self.current is None:
            target = fields.get("action") if tag == "form" else fields.get("href")
            self.current = {"tag": tag, "action": target or "", "method": fields.get("method", "GET").upper(),
                            "inputs": {}, "text": []}
        if self.current is not None and tag == "input":
            if name := fields.get("name"):
                self.current["inputs"][name] = (fields.get("value", ""), fields.get("type", "text").lower())

    def handle_endtag(self, tag):
        if tag in ("script", "style", "template"):
            self.hidden = max(0, self.hidden - 1)
        if tag == "strong":
            self.identity_active = False
        if self.current and tag == self.current["tag"]:
            self.controls.append(self.current)
            self.current = None

    def handle_data(self, value):
        if not self.hidden:
            self.text.append(value)
            if self.current:
                self.current["text"].append(value)
            if self.identity_active:
                self.identity.append(value)


def reject_verification(html, *, form=False):
    if VERIFICATION.search(html):
        raise StopService("论坛要求验证或限制访问，请到官方页面手动处理")
    if form and re.search(
            r'''(?:<[^>]*(?:name|id)=["'](?:seccodeverify|v2_captcha_form)["']|'''
            r'''<[^>]*(?:required|aria-required=["']true["'])[^>]*(?:seccode|captcha)|'''
            r'''\bupdateseccode\s*\(\s*["']|<[^>]*\bdata-sitekey=["'])''', html, re.I):
        raise StopService("论坛表单要求验证，请到官方页面手动处理")


def validate_target(base, url):
    origin, requested = urlsplit(base), urlsplit(url)
    if ((requested.scheme, requested.netloc.lower()) != (origin.scheme, origin.netloc.lower())
            or requested.fragment or requested.path not in ("/", "/index.php", "/member.php", "/forum.php", "/plugin.php")):
        raise StopService("论坛请求或重定向超出同源范围")
    return requested


def login_location(parts):
    args = parse_qs(parts.query)
    return parts.path == "/member.php" and args.get("mod") == ["logging"] and args.get("action") == ["login"]


class Site:
    def __init__(self, requests, base, proxy, timeout, maximum, interval):
        self.lib = requests
        self.base = base
        self.host = urlsplit(base).hostname
        self.timeout = timeout
        self.retries = maximum - 1
        self.interval = interval
        self.debug = enabled("LWFIP_DEBUG")
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.headers.update({"User-Agent": "Mozilla/5.0 (Qinglong FIP task)",
            "Accept-Language": "zh-CN,zh;q=0.9", "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"})
        if proxy:
            self.session.proxies.update({"http": proxy, "https": proxy})

    def set_cookies(self, rows):
        for item in rows:
            self.session.cookies.set(item["name"], item["value"],
                domain=item.get("domain") or self.host, path=item.get("path") or "/", secure=True)

    def get_cookie_ids(self):
        return cookie_ids({c.name: c.value for c in self.session.cookies})

    def request(self, url, *, method="GET", data=None, mutation=False, form=False):
        requested = validate_target(self.base, url)
        while True:
            try:
                return self._request_once(url, requested, method, data, mutation, form)
            except (self.lib.exceptions.ConnectionError, self.lib.exceptions.Timeout) as error:
                if isinstance(error, self.lib.exceptions.SSLError):
                    raise SafeError("论坛 TLS 校验失败，请核对官网域名和证书") from None
                if mutation or method != "GET" or not self.retries:
                    raise SafeError("论坛连接错误或超时，写入结果请到官网核对") from None
                self.retries -= 1
                log(f"⚠️ 只读请求暂时失败，等待 {self.interval} 秒后重试")
                time.sleep(self.interval)
            except self.lib.exceptions.RequestException:
                raise SafeError("论坛 HTTPS 请求失败") from None

    def _request_once(self, url, requested, method, data, mutation, form):
        if self.debug:
            log(f"🔎 官网接口 {method} {requested.path} · {'写入' if mutation else '读取'}")
        with self.session.request(method, url, data=data, timeout=self.timeout,
                                  verify=True, allow_redirects=False, stream=True) as response:
            code = response.status_code
            if self.debug:
                log(f"🔎 官网返回 HTTP {code}")
            if code in INTERRUPT_HTTP:
                raise StopService(f"论坛返回 HTTP {code}，请在官网核对验证或访问限制")
            if code in REDIRECTS:
                location = response.headers.get("Location")
                if not location:
                    raise SafeError("论坛重定向缺少目标")
                target = validate_target(self.base, urljoin(url, location))
                if login_location(target):
                    if login_location(requested):
                        raise StopService("论坛继续要求登录验证，请到官网处理")
                    raise NeedsLogin("论坛会话已失效，请到官网登录后更新 Cookie")
                if mutation and code in (301, 302, 303) and target.path in ("/", "/forum.php", "/index.php", "/plugin.php"):
                    return ""
                raise SafeError("论坛返回重定向，已停止该请求")
            result = bytearray()
            began = time.monotonic()
            for piece in response.iter_content(8192):
                result.extend(piece)
                if len(result) > 2 * 1024 * 1024 or time.monotonic() - began > self.timeout:
                    raise SafeError("论坛响应过大或读取超时")
            try:
                body = result.decode(response.encoding or "utf-8", errors="replace")
            except LookupError:
                body = result.decode("utf-8", errors="replace")
            reject_verification(body, form=form)
            if code in (502, 504):
                raise self.lib.exceptions.ConnectionError()
            if not 200 <= code < 300:
                raise SafeError(f"论坛业务返回 HTTP {code}")
            return body


def check_session(site, secrets):
    body = site.request(site.base + FORUM_PATH)
    view = ForumPage(body)
    match = re.search(r"""\bdiscuz_uid\s*=\s*["']([1-9]\d{0,15})["']""", body)
    if not match and not view.logout:
        raise NeedsLogin("未核验到论坛登录态，请在官网登录")
    name = " ".join("".join(view.identity).split())
    if (name and len(name) <= 48 and name.isprintable() and not re.search(r"@|\d{7,}|https?://|token|cookie", name, re.I)
            and not any(value and value in name for value in secrets)):
        log("👤 官方账号 " + name)
    if match:
        return {("uid", match[1])}
    return {("username", name.casefold())} if name else set()


def ordinary_login(site, account):
    body = site.request(site.base + LOGIN_PATH, form=True)
    view = ForumPage(body)
    for control in view.controls:
        fields = control["inputs"]
        if not (control["tag"] == "form" and control["method"] == "POST" and
                fields.get("password", ("", ""))[1] == "password" and "username" in fields):
            continue
        route = validate_target(site.base, urljoin(site.base + LOGIN_PATH, control["action"]))
        if not login_location(route):
            continue
        args = parse_qs(route.query)
        loginhash = args.get("loginhash", [""])[0]
        formhash = fields.get("formhash", ("", ""))[0]
        if not (re.fullmatch(r"[A-Za-z0-9]{1,32}", loginhash) and re.fullmatch(r"[a-fA-F0-9]{4,32}", formhash)
                and not any(re.search(r"captcha|seccode|seccheck|verification|fingerprint", field, re.I) for field in fields)):
            continue
        url = site.base + LOGIN_PATH + "&" + urlencode({"loginsubmit": "yes", "loginhash": loginhash, "inajax": 1})
        params = {"formhash": formhash, "referer": site.base + "/./", "username": account.username,
                  "password": account.password, "cookietime": "2592000", "loginfield": "username", "answer": ""}
        reply = site.request(url, method="POST", data=params, mutation=True, form=True)
        if re.search(r"密码错误|密码不正确|密碼錯誤|用户名不存在|用戶名不存在|用户不存在", reply):
            raise SafeError("论坛未接受本人用户名或密码，请在官网核对")
        return
    raise StopService("论坛未提供可确认无需验证的普通登录表单，请手动登录并更新 Cookie")


def signed(view, *, after_write=False):
    visible = " ".join(view.text)
    if any(text in visible for text in ("签到失败", "未签到成功", "未完成签到", "签到未完成", "签到错误")):
        return False
    hints = ("您今日已签到", "今日已经签到", "今天已经签到", "您今日已簽到", "今日已签到", "今日已簽到")
    if after_write:
        hints += ("签到成功", "签到完成", "簽到成功", "簽到完成")
    return view.signed or any(text in visible for text in hints)


def ordinary_sign_route(site, page):
    for control in page.controls:
        if not PLAIN_SIGN.fullmatch("".join("".join(control["text"]).split())):
            continue
        target = urljoin(site.base + SIGN_PATH, control["action"])
        parts = validate_target(site.base, target)
        args = parse_qs(parts.query)
        fields = control["inputs"]
        if (parts.path != "/plugin.php" or args.get("id") != ["k_misign:sign"]
                or args.get("operation") != ["qiandao"] or control["method"] not in ("GET", "POST")
                or any(re.search(r"captcha|seccode|verification|fingerprint", name, re.I) for name in fields)):
            continue
        formhash = args.get("formhash", [fields.get("formhash", ("", ""))[0]])[0]
        if not re.fullmatch(r"[a-fA-F0-9]{4,32}", formhash):
            continue
        if set(args) - {"id", "operation", "formhash", "inajax", "ajaxtarget", "handlekey", "format"}:
            continue
        if control["method"] == "GET" and "formhash" not in args:
            target += "&" + urlencode({"formhash": formhash})
        return target, control["method"], ({"formhash": formhash} if control["method"] == "POST" else None)
    raise StopService("论坛未确认当前签到可免验证，请在官方签到页面完成")


def sign_account(site):
    body = site.request(site.base + SIGN_PATH, form=True)
    view = ForumPage(body)
    if signed(view):
        return "already", "今日已签到", body
    url, method, data = ordinary_sign_route(site, view)
    site.request(url, method=method, data=data, mutation=True, form=True)
    receipt = site.request(site.base + SIGN_PATH, form=True)
    if not signed(ForumPage(receipt), after_write=True):
        raise SafeError("论坛未回读确认签到，写入结果请在官网核对")
    return "success", "签到成功", receipt


def sign_stats(html):
    names = {"连续签到": "天", "签到等级": "级", "积分奖励": "分", "总天数": "天"}
    block = re.search(r'''<ul class=["']countqian[^"']*["'][^>]*>(.*?)</ul>''', html, re.S)
    if not block:
        return ""
    fields = []
    for li in re.findall(r"<li>(.*?)</li>", block[1], re.S):
        label = re.search(r"<h4>([^<>]*)</h4>", li)
        tag = re.search(r"<input[^>]*hidnum[^>]*>", li)
        value = re.search(r'''\bvalue=["'](\d{1,10}(?:\.\d{1,4})?)["']''', tag[0]) if tag else None
        if label and value and label[1].strip() in names:
            item = label[1].strip()
            fields.append(f"{item} {value[1]} {names[item]}")
    return "，".join(fields)


def authenticate(site, account, cache, secrets):
    if account.cookies:
        site.set_cookies([{"name": name, "value": value} for name, value in account.cookies.items()])
        return check_session(site, secrets), "本人 Cookie 会话已核验"
    if cache:
        try:
            cached = read_cache(site.base, account.username)
        except SafeError as error:
            log("⚠️ " + str(error))
            cached = []
        if cached:
            site.set_cookies(cached)
            try:
                identity = check_session(site, secrets | {row["value"] for row in cached})
                return identity, "私有同源缓存会话已核验"
            except NeedsLogin:
                log("⚠️ 私有会话已失效，检查普通登录表单")
                site.session.cookies.clear()
    ordinary_login(site, account)
    identity = check_session(site, secrets | {item.value for item in site.session.cookies})
    if cache:
        stored = save_cache(site.base, account.username, site.session.cookies)
        log("🍪 本次官网会话已保存至私有缓存" if stored else "⚠️ 会话缓存写入未完成")
    return identity, "普通登录已验证"


def account_run(index, total, account, dry, options, seen, restricted, secrets, site_factory=Site):
    start = time.monotonic()
    base, proxy, timeout, maximum, interval, cache = options
    keys = account.identities if not account.error else set()
    duplicate = bool(keys & seen)
    unavailable = restricted or duplicate
    reason = "前序账号遇服务要求验证或限制访问" if restricted else "同一账号已覆盖" if duplicate else ""
    mode = "Cookie 会话" if account.cookies else "普通登录与已授权缓存" if cache else "普通登录"
    log(f"👤 账号 {index}/{total} · {mode}")
    site, receipt, stopped = None, "", False
    steps = {}
    details = []
    try:
        for step, title in enumerate(STEPS, 1):
            tick = time.monotonic()
            tag = f"阶段 {step}/{len(STEPS)} {title}"
            log(f"⏳ {tag} 开始")
            status, message = "skipped", reason
            try:
                if unavailable:
                    pass
                elif step == 1 and account.error:
                    raise SafeError(account.error)
                elif dry:
                    if step == 1:
                        seen.update(keys)
                    message = "断网预演通过，未发送请求或访问缓存"
                elif step == 1:
                    try:
                        import requests
                    except ImportError:
                        raise SafeError("缺少 Python requests 依赖") from None
                    site = site_factory(requests, base, proxy[0], timeout, maximum, interval)
                    more, message = authenticate(site, account, cache, secrets)
                    identities = keys | more | site.get_cookie_ids()
                    if identities & seen:
                        duplicate = unavailable = True
                        reason = message = "已确认同一账号，跳过重复签到"
                    else:
                        status = "success"
                    seen.update(identities)
                elif step == 2:
                    status, message, receipt = sign_account(site)
                else:
                    info = sign_stats(receipt)
                    status, message = ("success", info) if info else ("skipped", "已核验签到，当前页面未提供统计")
            except StopService as error:
                status, message, reason = "failed", str(error), str(error)
                unavailable = stopped = True
            except SafeError as error:
                status, message = "failed", str(error)
                unavailable, reason = True, "前序阶段失败"
                seen.update(keys)
            except Exception:
                status, message = "failed", "请求或回执处理异常"
                unavailable, reason = True, "前序阶段失败"
                seen.update(keys)
            if status != "skipped" or dry and step == 1 and not unavailable:
                details.append(message)
            elapsed = round(time.monotonic() - tick, 3)
            steps[title] = {"status": status, "message": message, "seconds": elapsed}
            log(f"{ICONS[status]} {tag} {message} · {elapsed:.3f} 秒")
    finally:
        if site is not None:
            site.session.close()
    counts = {key: sum(row["status"] == key for row in steps.values()) for key in ICONS}
    status = ("failure" if counts["failed"] else "skipped" if duplicate or restricted else
              "dry-run" if dry else "already" if counts["already"] else "success")
    elapsed = round(time.monotonic() - start, 3)
    log(f"📊 账号 {index} 总任务 {len(STEPS)} | 成功 {counts['success']} | 已完成 {counts['already']} "
        f"| 跳过 {counts['skipped']} | 失败 {counts['failed']} · {elapsed:.3f} 秒")
    return {"account": index, "status": status, "steps": steps, "stats": counts,
            "detail": "；".join(details) or reason, "restricted": stopped, "elapsedSeconds": elapsed}


def notify_selected(status):
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in ("0", "false", "no", "off"):
        return False
    if switch in ("1", "true", "yes", "on"):
        return True
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is not None:
        selectors = re.split(r"[,;\s]+", selection.strip())
        names = (CATALOG, Path(__file__).name, "laowangfip_checkin.py",
                 "scripts/laowangfip_checkin.py", "laowangfip_checkin/laowangfip_checkin.py")
        return any(fnmatch.fnmatchcase(name, rule) for rule in selectors for name in names if rule)
    return enabled("LWFIP_NOTIFY", True) and (
        not enabled("LWFIP_NOTIFY_ONLY_FAIL") or status not in ("success", "dry-run"))


def send_summary(status, body, dry):
    if not notify_selected(status):
        return "已关闭"
    if dry:
        return "离线预演，未发送"
    # 隔离执行通知，吞掉插件输出与异常，避免插件泄漏配置，限制最长耗时。
    python_code = '''import importlib.util, json, sys
p = json.loads(sys.stdin.read())
if p['path']:
    sys.path.insert(0, p['directory'])
    spec = importlib.util.spec_from_file_location('_ql_notify', p['path'])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
else:
    import notify as module
sys.exit(module.send(p['title'], p['body']) is False)
'''
    directories = [os.getenv("QINGLONG_NOTIFY_DIR", ""), "/ql/data/scripts", "/ql/scripts"]
    candidates = [("python", "", "")]
    for directory in directories:
        if directory:
            for language, filename in (("python", "notify.py"), ("javascript", "sendNotify.js")):
                path = Path(directory) / filename
                if path.is_file():
                    candidates.append((language, str(path.resolve()), str(path.parent.resolve())))
    for language, path, directory in candidates:
        payload = json.dumps(dict(title="老王FIP签到", body=body, path=path, directory=directory))
        command = [sys.executable, "-c", python_code]
        if language == "javascript":
            command = ["node", "-e", "let s='';process.stdin.on('data',d=>s+=d);process.stdin.on('end',async()=>{try{const p=JSON.parse(s);await require(p.path).sendNotify(p.title,p.body);}catch(e){process.exitCode=1;}});"]
        try:
            completed = subprocess.run(command, input=payload, text=True, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, timeout=30, check=False)
            if completed.returncode == 0:
                return "已发送"
        except (OSError, subprocess.TimeoutExpired):
            pass
    _ql_log_print("⚠️ 青龙通知不可用或发送失败，保留业务退出码")
    return "不可用或失败"

def main(*, site_factory=Site):
    start, started_at = time.monotonic(), stamp()
    dry = enabled("LWFIP_DRY_RUN")
    log(f"🚀 {TITLE} · 开始时间 {started_at}")
    log(f"🧭 运行模式 {'断网预演' if dry else '实跑'}")
    config_started = time.monotonic()
    log("⏳ 配置检查开始")
    results, restricted, error = [], False, ""
    try:
        options = config()
        accounts = read_accounts()
        proxy = options[1]
        log(f"✅ 配置 {len(accounts)} 个账号 · "
            f"{'代理来源 ' + proxy[1] if proxy[0] else '直连'} · {time.monotonic() - config_started:.3f} 秒")
        secrets = {value for account in accounts for value in (account.password, account.username, *account.cookies.values()) if value}
        seen = set()
        for index, account in enumerate(accounts, 1):
            detail = account_run(index, len(accounts), account, dry, options, seen, restricted, secrets, site_factory)
            results.append(detail)
            restricted = restricted or detail["restricted"]
            if index < len(accounts) and not dry and not restricted:
                time.sleep(random.uniform(3, 8))
    except SafeError as failure:
        error = str(failure)
        log(f"❌ 配置失败 {error} · {time.monotonic() - config_started:.3f} 秒")
    except KeyboardInterrupt:
        error = "任务已中断"
        log("❌ " + error)
    except Exception:
        error = "配置或运行初始化异常"
        log("❌ " + error)

    accounts = {kind: sum(row["status"] == kind for row in results)
                for kind in ("success", "already", "failure", "skipped", "dry-run")}
    complete, failed = accounts["success"] + accounts["already"], accounts["failure"]
    counts = {key: sum(row["stats"][key] for row in results) for key in ICONS}
    tasks = {step: {key: sum(row["steps"][step]["status"] == key for row in results) for key in ICONS} for step in STEPS}
    status = ("configuration-error" if error else "partial-failure" if failed and complete
              else "failure" if failed else "dry-run" if dry else "success")
    code = int(bool(error or failed))
    lines = [f"状态 {status}", f"账号 {len(results)} · 成功 {accounts['success']} · 已完成 {accounts['already']}"
             f" · 跳过 {accounts['skipped']} · 失败 {failed} · 预演通过 {accounts['dry-run']}"]
    lines.extend(f"{step} · 成功 {values['success']} · 已完成 {values['already']} · 跳过 {values['skipped']} · 失败 {values['failed']}"
                 for step, values in tasks.items())
    lines.extend(f"账号 {record['account']} · {record['detail']}" for record in results)
    if error:
        lines.append(error)
    footer, _ = random_text(dry_run=dry or bool(error) or restricted, timeout=3)
    tick = time.monotonic()
    log("⏳ 通知汇总开始")
    try:
        delivery = send_summary(status, "\n".join([*lines, footer]), dry or bool(error))
    except Exception:
        delivery = "失败"
    log(f"📨 通知 {delivery} · {time.monotonic() - tick:.3f} 秒")
    elapsed = round(time.monotonic() - start, 3)
    finished = stamp()
    log("📊 " + lines[1])
    log(f"📊 子任务总数 {sum(counts.values())} · 成功 {counts['success']} · 已完成 {counts['already']}"
        f" · 跳过 {counts['skipped']} · 失败 {counts['failed']}")
    if status == "dry-run":
        log("🔒 DRY_RUN_OK 无网络预演通过")
    log(f"🏁 完成时间 {finished} · 总耗时 {elapsed:.3f} 秒 · 最终状态 {status}")
    summary = {"status": status, "accounts": len(results), "success": complete, "failed": failed,
               "dryRunAccounts": accounts["dry-run"], "tasks": sum(counts.values()), "passed": counts["success"],
               "already": counts["already"], "skipped": counts["skipped"], "taskFailures": counts["failed"],
               "accountStatistics": accounts, "task_details": tasks, "results": results, "notification": delivery,
               "startedAt": started_at, "finishedAt": finished, "elapsedSeconds": elapsed, "exitCode": code,
               "configurationError": error}
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
