#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 腾讯视频签到
# cron: 11 1 * * *
# qinglong-notification-tasks: 积分与等级查询,每日签到,领取每日观看奖励,VIP 到期查询
# SPDX-License-Identifier: MIT
"""使用本人腾讯视频官网会话执行签到、已观看奖励领取、积分与 VIP 查询。"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from fnmatch import fnmatchcase
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request


_QL_LOG_TITLE = '腾讯视频签到'
_QL_LOG_MODE_VARS = ('TENCENT_VIDEO_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('accountStatistics', 'accounts'), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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

TITLE = "腾讯视频签到"
CATALOG_ID = "79a75a8c4715aa96"
COOKIE_VARIABLES = ("TENCENT_VIDEO_COOKIES", "TENCENT_VIDEO_COOKIE")
HOST = "https://vip.video.qq.com"
TASK_RPC = "/rpc/trpc.new_task_system.task_system.TaskSystem/"
SCORE = "/fcgi-bin/comm_cgi?name=spp_vscore_user_mashup&cmd=&otype=xjson&type=1"
CHECKIN = TASK_RPC + "CheckIn?rpc_data=%7B%7D"
WATCH_AWARD = TASK_RPC + "ProvideAward?rpc_data=%7B%22task_id%22%3A1%7D"
VIP_STATUS = "/rpc/trpc.query_vipinfo.vipinfo.QueryVipInfo/GetVipUserInfoH5"
REFERER = "https://film.video.qq.com/x/vip-center/?entry=common&hidetitlebar=1"
VIP_BODY = b'{"geticon":1,"viptype":"svip|nfl","platform":8}'
YES = {"1", "true", "yes", "on"}
NO = {"0", "false", "no", "off"}
CODE_FIELDS = ("code", "ret", "retcode", "errcode", "err_code")
LIMIT_HTTP = {401, 403, 418, 423, 429, 503}
REDIRECT_HTTP = {301, 302, 303, 307, 308}
RESTRICTED_NOTICE = re.compile(
    r"验证码|人机验证|安全验证|(?:需要|请).{0,9}(?:验证|重新登录)|未登录|登录过期|登录失效|"
    r"(?:请求|访问|操作)(?:过于|太)?频繁|限流|风控|帐号被限制|账号被限制|"
    r"captcha|verification[ _-]+required|too many requests|rate[ _-]?limit|session[ _-]+expired|"
    r"cf-chl-|challenge-platform|access denied", re.I)
ALREADY_CHECKED = re.compile(
    r"(?:您[，,]?\s*)?(?:(?:今日|今天)?(?:已经|已)签到(?:了|过)?|签到(?:已完成|重复))[。！.!]?"
)
AWARD_UNAVAILABLE = re.compile(
    r"(?:您[，,]?\s*)?(?:(?:今日|今天)?(?:尚未|未)(?:完成|达到)观看任务(?:要求)?|"
    r"(?:今日|今天)?观看(?:时长不足|任务未完成)|请先完成(?:今日|今天|每日)?观看任务)[。！.!]?"
)
ALREADY_AWARDED = re.compile(
    r"(?:您[，,]?\s*)?(?:今日|今天)?(?:观看奖励(?:已经|已)领取|(?:已经|已)领取观看奖励)[。！.!]?"
)
COOKIE_NAME = re.compile(r"[A-Za-z0-9_!#$%&'*+.^`|~-]+", re.ASCII)
STEPS = ("积分与等级查询", "每日签到", "领取每日观看奖励", "VIP 到期查询")
ICONS = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️", "failure": "❌"}


class TaskError(Exception):
    """Safe user-facing error with no request credentials or response bodies."""


class ServiceStop(TaskError):
    """Stop queued Tencent Video work after a service verification or rate limit."""


@dataclass
class Credentials:
    fields: dict[str, str] = field(repr=False)

    @property
    def cookie(self):
        return "; ".join(f"{key}={value}" for key, value in self.fields.items())

    def match_keys(self):
        session = json.dumps(sorted(self.fields.items()), separators=(",", ":")).encode()
        keys = {("cookie", sha256(session).digest())}
        principal = self.fields["main_login"].casefold() + "\0" + self.fields["vqq_openid"]
        keys.add(("openid", sha256(principal.encode()).digest()))
        vip_id = self.fields.get("vqq_vuserid", "")
        if re.fullmatch(r"[1-9][0-9]{0,23}", vip_id):
            keys.add(("vuserid", sha256(vip_id.encode()).digest()))
        return keys


def log(message):
    _ql_log_print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def instant():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def parse_cookie(text):
    if len(text) > 32768 or not text.isascii() or not text.isprintable():
        raise TaskError("Cookie 长度或字符格式无效")
    if len(text) > 1 and text[0] == text[-1] and text[0] in "\"'":
        text = text[1:-1].strip()
    fields = {}
    for part in text.strip(" ;").split(";"):
        key, separator, value = part.strip().partition("=")
        if not separator or not COOKIE_NAME.fullmatch(key) or key in fields:
            raise TaskError("Cookie 须为分号分隔且名称唯一的字段")
        fields[key] = value.strip()
    needed = [key for key in ("vqq_openid", "vqq_access_token", "main_login") if not fields.get(key)]
    if needed:
        raise TaskError("Cookie 缺少非空字段 " + "、".join(needed))
    return Credentials(fields)


def configured():
    rows = []
    for name in COOKIE_VARIABLES:
        for value in os.getenv(name, "").splitlines():
            text = value.strip()
            if text and not text.startswith("#"):
                try:
                    rows.append((parse_cookie(text), ""))
                except TaskError as error:
                    rows.append((None, str(error)))
    if not rows:
        raise TaskError("请配置 TENCENT_VIDEO_COOKIES 或旧 TENCENT_VIDEO_COOKIE，每行一份本人 Cookie")
    return rows


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, status, msg, headers, newurl):
        return None


def json_reply(opener, request, *, business):
    try:
        try:
            response = opener.open(request, timeout=15)
        except HTTPError as error:
            response = error
        with response:
            status = response.code
            if business and status in LIMIT_HTTP | REDIRECT_HTTP:
                raise ServiceStop(f"腾讯视频返回 HTTP {status}，请在官网核对登录验证或访问限制")
            if status in REDIRECT_HTTP:
                raise TaskError("推送服务返回跳转，已结束当前渠道")
            raw = response.read(262145)
    except (URLError, TimeoutError, OSError):
        raise TaskError("请求网络失败或超时，写入结果请在官网核对") from None
    if len(raw) > 262144:
        raise TaskError("接口响应超过限制")
    text = raw.decode("utf-8", "replace")
    leading = text.lstrip()[:1]
    if business and (leading == "<" or leading not in ("{", "[") and RESTRICTED_NOTICE.search(text[:4096])):
        raise ServiceStop("腾讯视频要求登录验证或限制访问，请在官方页面处理")
    if not 200 <= status < 300:
        raise TaskError(f"接口返回 HTTP {status}，本轮不重复提交")
    try:
        obj = json.loads(text)
    except (ValueError, RecursionError):
        raise TaskError("接口未返回可核验的 JSON") from None
    if not isinstance(obj, dict):
        raise TaskError("接口回执结构无效")
    return obj


def as_cues(body):
    cues = []
    for key in ("msg", "message", "errmsg", "err_msg", "retmsg", "error"):
        if isinstance((value := body.get(key)), str):
            cues.append(value.strip()[:300])
    return cues


def restriction(body, cues):
    if any(str(body.get(key)) in {str(code) for code in LIMIT_HTTP} for key in CODE_FIELDS):
        raise ServiceStop("腾讯视频业务服务要求验证或已限制访问，请在官网处理")
    if any(RESTRICTED_NOTICE.search(cue) for cue in cues):
        raise ServiceStop("腾讯视频要求登录验证或限制访问，请在官方页面处理")


def verified_business(body):
    if any(key in body and not (type(body[key]) in (int, str) and body[key] in (0, "0"))
           for key in CODE_FIELDS):
        raise TaskError("腾讯视频业务码未确认成功")


class VideoClient:
    def __init__(self, credentials):
        self.opener = build_opener(NoRedirect())
        self.headers = {
            "Cookie": credentials.cookie,
            "Referer": REFERER,
            "User-Agent": "Mozilla/5.0 (Qinglong Tencent Video task)",
            "Accept": "application/json, text/plain, */*",
        }

    def call(self, route, payload=None):
        if route not in (SCORE, CHECKIN, WATCH_AWARD, VIP_STATUS):
            raise TaskError("请求不在已核对的腾讯视频官方接口范围")
        headers = dict(self.headers)
        if payload is not None:
            headers["Content-Type"] = "text/plain;charset=UTF-8"
        request = Request(HOST + route, data=payload, headers=headers, method="POST" if payload is not None else "GET")
        data = json_reply(self.opener, request, business=True)
        for body in (data, data.get("data"), data.get("result")):
            if isinstance(body, dict):
                restriction(body, as_cues(body))
        return data


def public_name(body, secrets):
    for section in (body, body.get("user_info"), body.get("userinfo")):
        if not isinstance(section, dict):
            continue
        for key in ("nickname", "nick_name", "username", "display_name", "uid", "public_uid"):
            value = section.get(key)
            if type(value) not in (str, int):
                continue
            value = str(value).strip()
            if (not value or len(value) > 72 or not value.isprintable()
                    or re.search(r"(?:\+?\d[ -]?){7,}|@|https?://|cookie|token|bearer|openid|secret", value, re.I)
                    or any(secret and secret in value for secret in secrets)):
                continue
            return value[0] + "***"
    return ""


def count(value):
    if type(value) not in (int, float, str):
        raise TaskError("接口缺少有效数值字段")
    try:
        if len(str(value)) > 64:
            raise ValueError
        number = Decimal(str(value))
        if not number.is_finite() or not 0 <= number <= Decimal("1e15") or number.as_tuple().exponent < -12:
            raise ValueError
        return str(int(number)) if number == int(number) else format(number.normalize(), "f")
    except (InvalidOperation, ValueError):
        raise TaskError("接口数值字段格式异常") from None


def score(client):
    body = client.call(SCORE)
    verified_business(body)
    facts = []
    for parent, key, label in (("lscore_info", "level", "等级"), ("lscore_info", "score", "V力值"),
                               ("cscore_info", "vip_score_total", "会员积分")):
        item = body.get(parent)
        if isinstance(item, dict) and key in item:
            facts.append(f"{label} {count(item[key])}")
    if not facts:
        raise TaskError("腾讯视频未返回可核验的积分或等级")
    return "success", "，".join(facts), body


def checkin(client):
    body = client.call(CHECKIN)
    if any(ALREADY_CHECKED.fullmatch(message) for message in as_cues(body)):
        return "alreadyComplete", "今日已签到", body
    verified_business(body)
    value = count(body.get("check_in_score"))
    return "success", f"签到已核验，获得 {value} V力值", body


def award(client):
    body = client.call(WATCH_AWARD)
    cues = as_cues(body)
    if any(ALREADY_AWARDED.fullmatch(message) for message in cues):
        return "alreadyComplete", "今日观看奖励已领取", body
    if any(AWARD_UNAVAILABLE.fullmatch(message) for message in cues):
        return "skipped", "腾讯视频提示观看条件未满足，请在官方客户端实际观看后领取", body
    verified_business(body)
    value = count(body.get("provide_value"))
    return "success", f"观看奖励已核验，获得 {value} V力值", body


def vip_expiry(client):
    body = client.call(VIP_STATUS, VIP_BODY)
    verified_business(body)
    result = body.get("endTime")
    if type(result) not in (str, int) or not re.fullmatch(r"[0-9TtZz:+ ./-]{1,64}", str(result)) or not str(result).strip():
        raise TaskError("未返回可核验的 VIP 到期时间")
    return "success", "VIP 到期 " + str(result).strip(), body


def execute_account(index, credentials, config_error, dry, status, reason, secrets):
    began = time.monotonic()
    steps, verified, halted = {}, False, bool(status)
    official_label = ""
    client = None
    log(f"👤 账号 {index} · 本人官方 Cookie 会话")
    for order, (stage, action) in enumerate(zip(STEPS, (score, checkin, award, vip_expiry)), 1):
        tick = time.monotonic()
        log(f"⏳ 账号 {index} 阶段 {order}/{len(STEPS)} {stage} 开始")
        phase, message = "skipped", reason
        try:
            if halted:
                pass
            elif config_error:
                raise TaskError(config_error)
            elif dry:
                message = "断网预演通过，未发送请求或写入"
            else:
                if client is None:
                    client = VideoClient(credentials)
                phase, message, body = action(client)
                if not official_label:
                    official_label = public_name(body, secrets)
                    if official_label:
                        log("👤 官方账号 " + official_label)
        except ServiceStop as error:
            phase, message = "failure", str(error)
            verified = halted = True
            reason = "服务要求验证或已限制访问，后续请求已停止"
        except TaskError as error:
            phase, message = "failure", str(error)
            if order == 1:
                halted = True
                reason = "未核验到账号积分会话，跳过后续操作"
        except Exception:
            phase, message = "failure", "接口或回执处理异常，详情已脱敏"
            if order == 1:
                halted = True
                reason = "未核验到账号积分会话，跳过后续操作"
        elapsed = round(time.monotonic() - tick, 3)
        steps[stage] = {"status": phase, "message": message, "seconds": elapsed}
        log(f"{ICONS[phase]} 账号 {index} 阶段 {order}/{len(STEPS)} {stage} {message} · {elapsed:.3f} 秒")
        if not dry and not halted and order < len(STEPS):
            time.sleep(1)
    counts = {key: sum(item["status"] == key for item in steps.values()) for key in ICONS}
    if not status:
        status = ("failure" if counts["failure"] else "dry-run" if dry
                  else "alreadyComplete" if counts["alreadyComplete"] == 2 else "success")
    summary = {"total": len(STEPS), **counts}
    elapsed = round(time.monotonic() - began, 3)
    log(f"📊 账号 {index} 总任务 {len(STEPS)} | 成功 {counts['success']} | 已完成 {counts['alreadyComplete']}"
        f" | 跳过 {counts['skipped']} | 失败 {counts['failure']} · {elapsed:.3f} 秒")
    return {"account": index, "status": status, "ok": status in {"success", "alreadyComplete"},
            "tasks": summary, "steps": steps, "elapsedSeconds": elapsed, "serviceStopped": verified}


def notification_selected():
    preference = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower() or "auto"
    if preference in NO or preference not in YES | {"auto"}:
        return False
    if preference in YES:
        return True
    chosen = re.split(r"[,;\s]+", os.getenv("QINGLONG_NOTIFY_SCRIPTS", "").strip())
    names = (CATALOG_ID, TITLE, "tencent_video_checkin.py", "scripts/tencent_video_checkin.py", Path(__file__).name)
    return any(fnmatchcase(name, pattern) for pattern in chosen if pattern for name in names)


PY_NOTIFY = '''import json, runpy, sys
p = json.load(sys.stdin)
if p["file"]:
    send = runpy.run_path(p["file"]).get("send")
else:
    from notify import send
sys.exit(0 if callable(send) and send(p["title"], p["body"]) is not False else 1)
'''
JS_NOTIFY = '''const p=JSON.parse(require('fs').readFileSync(0,'utf8'));
Promise.resolve(require(p.file).sendNotify(p.title,p.body))
.then(x=>{if(x===false)process.exitCode=1}).catch(()=>process.exitCode=1);'''


def panel_delivery(title, body):
    paths = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if value := os.getenv("QINGLONG_NOTIFY_DIR", "").strip():
        paths.insert(0, Path(value))
    python = [(sys.executable, PY_NOTIFY, "")]
    node = []
    for directory in dict.fromkeys(paths):
        py, js = (directory / "notify.py").resolve(), (directory / "sendNotify.js").resolve()
        if py.is_file():
            python.append((sys.executable, PY_NOTIFY, str(py)))
        if js.is_file():
            node.append(("node", JS_NOTIFY, str(js)))
    child_env = {name: value for name, value in os.environ.items() if name not in COOKIE_VARIABLES}
    for executable, source, file in (*python, *node):
        try:
            response = subprocess.run([executable, "-c" if executable != "node" else "-e", source],
                                    input=json.dumps({"file": file, "title": title, "body": body}, ensure_ascii=False),
                                    env=child_env, text=True, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=30, check=False)
            if response.returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            continue
    return False


def push_delivery(url, payload, mime, expected):
    opener = build_opener(NoRedirect())
    request = Request(url, data=payload, headers={"Content-Type": mime}, method="POST")
    try:
        data = json_reply(opener, request, business=False)
    except TaskError:
        return False
    code = data.get("code")
    if expected == 200:
        return type(code) is int and code == 200
    return type(code) in (int, str) and code in (0, "0")


def notify(title, body, offline):
    if not notification_selected():
        return "已关闭"
    if offline:
        return "断网预演，汇总已生成"
    if panel_delivery(title, body):
        return "青龙通知"
    key = os.getenv("PUSHPLUS_TOKEN", "").strip()
    if key:
        package = json.dumps({"token": key, "title": title, "content": body}, ensure_ascii=False).encode()
        if push_delivery("https://www.pushplus.plus/send", package, "application/json", 200):
            return "PushPlus"
    send_key = os.getenv("SENDKEY", "").strip()
    if re.fullmatch(r"[A-Za-z0-9_.-]{1,256}", send_key):
        address = "https://sctapi.ftqq.com/" + quote(send_key, safe="") + ".send"
        package = urlencode({"title": title, "desp": body}).encode()
        if push_delivery(address, package, "application/x-www-form-urlencoded", 0):
            return "Server酱"
    return "通知不可用或失败"


def main():
    started, started_at = time.monotonic(), instant()
    dry_flag = os.getenv("TENCENT_VIDEO_DRY_RUN", "").strip().lower()
    dry = dry_flag in YES
    log(f"🚀 {TITLE} · 开始时间 {started_at}")
    log(f"🧭 运行模式 {'断网预演' if dry else '实跑'}")
    seen, outcomes = set(), []
    config_error = ""
    stopped = False
    tick = time.monotonic()
    log("⏳ 配置检查开始")
    try:
        if dry_flag not in YES | NO | {""}:
            raise TaskError("TENCENT_VIDEO_DRY_RUN 须为布尔值")
        accounts = configured()
        log(f"✅ 已读取 {len(accounts)} 行配置 · {time.monotonic() - tick:.3f} 秒")
        secrets = {value for creds, _ in accounts if creds for value in creds.fields.values() if value}
        secrets.update(os.getenv(key, "").strip() for key in ("PUSHPLUS_TOKEN", "SENDKEY"))
        for index, (credentials, error) in enumerate(accounts, 1):
            _ql_log_account_entry(accounts, index)
            status, why = "", ""
            if stopped:
                status, why = "skipped", "前序账号遇验证或限流，已暂停后续账号"
            elif credentials:
                keys = credentials.match_keys()
                if seen & keys:
                    status, why = "skipped", "同一腾讯视频账号或同一会话已配置"
                seen.update(keys)
            result = execute_account(index, credentials, error, dry, status, why, secrets)
            stopped = stopped or result["serviceStopped"]
            outcomes.append(result)
    except TaskError as error:
        config_error = str(error)
        log(f"❌ 配置失败 {config_error} · {time.monotonic() - tick:.3f} 秒")
    except Exception:
        config_error = "任务初始化异常"
        log("❌ " + config_error)

    counts = {key: sum(item["status"] == key for item in outcomes)
              for key in ("success", "alreadyComplete", "failure", "skipped", "dry-run")}
    completed = counts["success"] + counts["alreadyComplete"]
    failed = counts["failure"]
    labels = {key: sum(item["tasks"][key] for item in outcomes) for key in ICONS}
    tasks = {"total": sum(labels.values()), **labels}
    details = {stage: {key: sum(item["steps"][stage]["status"] == key for item in outcomes) for key in ICONS}
               for stage in STEPS}
    status = ("configuration-error" if config_error else "partial-failure" if failed and completed
              else "failure" if failed else "dry-run" if dry else "success")
    exit_code = int(bool(config_error or failed))
    body = [f"状态 {status}", f"账号 {len(outcomes)} | 成功 {counts['success']} | 已完成 {counts['alreadyComplete']}"
            f" | 跳过 {counts['skipped']} | 失败 {failed} | 预演 {counts['dry-run']}"]
    body.extend(f"{stage} · 成功 {tally['success']} | 已完成 {tally['alreadyComplete']} | 跳过 {tally['skipped']}"
                f" | 失败 {tally['failure']}" for stage, tally in details.items())
    for item in outcomes:
        for stage, record in item["steps"].items():
            if record["status"] == "failure":
                body.append(f"账号 {item['account']} · {stage} · {record['message']}")
    if config_error:
        body.append(config_error)
    footer, _ = random_text(dry_run=dry or stopped or bool(config_error), timeout=3)
    tick = time.monotonic()
    log("⏳ 通知汇总开始")
    try:
        delivery = notify(TITLE, "\n".join([*body, footer]), dry or bool(config_error))
    except Exception:
        delivery = "通知不可用或失败"
    log(f"📨 通知 {delivery} · {time.monotonic() - tick:.3f} 秒")
    elapsed = round(time.monotonic() - started, 3)
    finished_at = instant()
    log("📊 " + body[1])
    log(f"📊 任务总数 {tasks['total']} | 成功 {tasks['success']} | 已完成 {tasks['alreadyComplete']}"
        f" | 跳过 {tasks['skipped']} | 失败 {tasks['failure']}")
    if status == "dry-run":
        log("🔒 DRY-RUN OK 无网络预演通过")
    log(f"🏁 完成时间 {finished_at} · 耗时 {elapsed:.3f} 秒 · 最终状态 {status}")
    summary = {"task": TITLE, "mode": "dry-run" if dry else "live", "status": status,
               "accounts": {"total": len(outcomes), "success": completed, "failure": failed, "skipped": counts["skipped"]},
               "accountStatistics": counts, "dryRunAccounts": counts["dry-run"], "tasks": tasks,
               "task_details": details, "results": outcomes, "startedAt": started_at, "finishedAt": finished_at,
               "elapsedSeconds": elapsed, "notification": delivery, "exitCode": exit_code,
               "configurationError": config_error}
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
