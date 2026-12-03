#!/usr/bin/env python3
# name: 库街区社区与游戏签到
# cron: 16 1 * * *
# SPDX-License-Identifier: MIT
"""使用本人库街区会话签到并读取业务回执。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
import fnmatch
import getpass
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request


_QL_LOG_TITLE = '库街区社区与游戏签到'
_QL_LOG_MODE_VARS = ('KUROBBS_DRY_RUN',)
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

ORIGIN = 'https://api.kurobbs.com'
TITLE = '库街区社区与游戏签到'
TOKEN_FILE = Path('KURO_TOKEN.txt')
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
DRY_NAMES = ('KURO_DRY_RUN', 'KUROBBS_DRY_RUN')
ICONS = {'success': '✅ 成功', 'alreadyComplete': '☑️ 已完成', 'skipped': '⏭️ 跳过', 'failure': '❌ 失败'}
GAMES = {'2': '战双帕弥什', '3': '鸣潮'}
UTC8 = timezone(timedelta(hours=8))
PROFILES = {'wuwa': ('2', ('3',), True), 'all-roles': ('2', (), False), 'rewards': ('2', (), False),
            'daily': ('2', ('3', '2'), False), 'forum': ('3', ('2', '3'), False),
            'legacy-combo': ('2', ('3', '2'), False)}
LEGACY_ACCOUNTS = {'all-roles': ('KURO_TOKEN',), 'rewards': ('TOKEN',), 'daily': ('KURO_TOKEN',),
                   'forum': ('KURO_ACCOUNTS', 'KURO_TOKEN')}


class TaskFailure(Exception):
    pass


class StopAccount(TaskFailure):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, status, msg, headers, newurl):
        return None


def log(message):
    _ql_log_print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


def flag(name, default=False):
    value = os.getenv(name)
    if value is None:
        return default
    value = value.strip().lower()
    if value not in TRUE | FALSE:
        raise TaskFailure(f'{name} 应配置有效布尔值')
    return value in TRUE


def normal_id(value):
    if type(value) in (int, str) and re.fullmatch(r'[\w-]{1,64}', str(value), flags=re.ASCII):
        return str(value)
    return ''


def secure_header(value):
    return isinstance(value, str) and bool(re.fullmatch(r'[!\x23-\x7e]{1,4096}', value))


class StopService(StopAccount):
    pass


def send_request(url, data=None, headers=None):
    encoded = None if data is None else urlencode(data).encode('utf-8')
    req = Request(url, data=encoded, headers=headers or {})
    try:
        with build_opener(NoRedirect()).open(req, timeout=25) as response:
            raw = response.read(1_048_577)
            if response.status != 200:
                raise TaskFailure(f'服务返回 HTTP {response.status}')
    except HTTPError as error:
        with error:
            if error.code in (403, 412, 429):
                raise StopService(f'服务要求人工验证或限制操作（HTTP {error.code}）') from None
            if error.code in (301, 302, 307, 308, 401):
                raise StopAccount(f'服务拒绝请求或限流（HTTP {error.code}），请在官方 App 确认') from None
            if error.code == 404:
                return None
            raise TaskFailure(f'服务返回 HTTP {error.code}') from None
    except OSError:
        raise TaskFailure('请求失败或超时，写操作未重试') from None
    if len(raw) > 1_048_576:
        raise TaskFailure('响应超过 1 MiB')
    try:
        payload = json.loads(raw)
    except (ValueError, RecursionError):
        raise TaskFailure('响应无法解析为 JSON') from None
    if not isinstance(payload, dict):
        raise TaskFailure('响应应为 JSON 对象')
    return payload


class KuroClient:
    def __init__(self, settings, dry=False):
        self.settings, self.dry = settings, dry
        self.uid = ''

    def call(self, route, data=None, accepted=()):
        if self.dry:
            raise TaskFailure('预演不发送请求')
        headers = {'Content-Type':'application/x-www-form-urlencoded', 'Accept':'application/json',
                   'Origin':'https://www.kurobbs.com', 'Referer':'https://www.kurobbs.com/',
                   'User-Agent':'Qinglong-Kurobbs/1.0', 'source':self.settings.get('source') or 'h5',
                   'version':self.settings.get('version') or '3.0.1'}
        for key, destination in (('token','token'), ('devcode','devCode'), ('distinct_id','distinct_id')):
            if self.settings.get(key):
                headers[destination] = self.settings[key]
        row = send_request(ORIGIN + route, data or {}, headers)
        if row is None:
            return None
        code = row.get('code')
        messages = (row.get('msg'), row.get('message'), row.get('error'))
        if code in (403, 412, 429, '403', '412', '429') or any(isinstance(v, str) and
                re.search(r'极验|人机验证|验证码|访问受限|频率|captcha', v, re.I) for v in messages):
            raise StopService('服务要求人工验证或限制操作，当前账号停止，请在官方 App 继续')
        if code in (220, 401, '220', '401') or any(isinstance(v, str) and '登录失效' in v for v in messages):
            raise StopAccount('服务要求重新登录，当前账号停止')
        details = row.get('data')
        if isinstance(details, dict) and (details.get('geeTest') is True or details.get('needCaptcha') is True):
            raise StopService('服务要求完成验证，请在官方 App 继续')
        if row.get('success') is False and code not in accepted:
            raise TaskFailure('服务明确返回操作未完成')
        if code != 200 and code not in accepted and not (code is None and row.get('success') is True):
            raise TaskFailure(f'业务操作未确认（代码 {code if type(code) is int else "未知"}）')
        return row

    def identity(self):
        response = self.call('/user/mineV2', {'type': 1, 'size': '10'})
        data = response.get('data') if response else None
        profile = data.get('mine') if isinstance(data, dict) else None
        uid = next((normal_id(profile.get(name)) for name in ('userId','uid') if isinstance(profile, dict) and normal_id(profile.get(name))), '')
        if not uid:
            raise StopAccount('服务未确认官方账号，未执行签到')
        if self.settings.get('uid') and self.settings['uid'] != uid:
            raise StopAccount('配置的 UID 与官方账号不同，未执行签到')
        self.uid = uid
        return 'UID 尾号 ' + uid[-min(4, max(1, len(uid) - 2)):]

    def progress(self):
        result = self.call('/encourage/level/getTaskProcess', {'gameId':'0'})
        data = result.get('data') if result else None
        rows = data.get('dailyTask') if isinstance(data, dict) else None
        if not isinstance(rows, list):
            raise TaskFailure('服务未返回社区任务进度')
        keys = {'浏览3篇帖子':'read', '点赞5次':'like', '分享1次帖子':'share', '用户签到':'checkin'}
        out = {}
        for row in rows:
            if not isinstance(row, dict) or row.get('remark') not in keys:
                continue
            goal, completed = row.get('needActionTimes'), row.get('completeTimes')
            if type(goal) is not int or type(completed) is not int or not 0 <= goal <= 100 or completed < 0:
                raise TaskFailure('社区任务计数格式异常')
            out[keys[row['remark']]] = max(0, goal - completed)
        return out

    def community(self, game, initial=None):
        if initial and initial.get('checkin') == 0:
            return 'alreadyComplete', '官方任务状态确认今日已签到'
        result = self.call('/user/signIn', {'gameId':game, 'geeTestData':''}, accepted=(1511, 1551))
        if not result:
            raise TaskFailure('社区签到接口不可用')
        if result.get('code') in (1511, 1551):
            return 'alreadyComplete', '今天已完成社区签到'
        data = result.get('data')
        if not isinstance(data, dict):
            raise TaskFailure('社区签到回执缺少业务数据')
        days = data.get('continueDays')
        total = data.get('totalSignInDay')
        coins = [row['gainValue'] for row in data.get('gainVoList', []) if isinstance(row, dict) and type(row.get('gainValue')) is int] if isinstance(data.get('gainVoList'), list) else []
        if initial and initial.get('checkin') is not None and self.progress().get('checkin') != 0:
            raise TaskFailure('社区签到后回读未确认进度完成')
        if type(days) is not int and not coins and not (initial and initial.get('checkin') is not None):
            raise TaskFailure('社区签到未返回可核验的天数或奖励')
        return 'success', '社区签到已确认' + (f' · 连续 {days} 天' if type(days) is int else '') + (
            f' · 累计 {total} 天' if type(total) is int else '') + (f' · 取得奖励 {sum(coins)}' if coins else '')

    def default_roles(self, wanted, query_all=False):
        rows = None
        for route in (() if query_all else ('/gamer/role/default', '/user/role/findUserDefaultRole')):
            try:
                reply = self.call(route, {'queryUserId':self.uid})
            except StopAccount:
                raise
            except TaskFailure:
                continue
            data = reply.get('data') if reply else None
            if isinstance(data, dict) and isinstance(data.get('defaultRoleList'), list):
                rows = data['defaultRoleList']
                if rows:
                    break
        roles = {}
        for entry in rows or []:
            if not isinstance(entry, dict):
                continue
            role = self.role_fields(entry)
            if role and (not wanted or role['gameId'] in wanted):
                roles[role['gameId'], role['roleId'], role['serverId']] = role
        if wanted:
            for game in (value for value in wanted if query_all or not any(key[0] == value for key in roles)):
                found_list = False
                for route in ('/gamer/role/list', '/user/role/findRoleList'):
                    try:
                        reply = self.call(route, {'gameId':game})
                    except StopAccount:
                        raise
                    except TaskFailure:
                        continue
                    data = reply.get('data') if reply else None
                    entries = data if isinstance(data, list) else (data.get('roleList') if isinstance(data, dict) else None)
                    if not isinstance(entries, list):
                        continue
                    found_list = True
                    rows = entries
                    for entry in entries:
                        role = self.role_fields(entry, game) if isinstance(entry, dict) else None
                        if role:
                            roles[role['gameId'], role['roleId'], role['serverId']] = role
                    if entries:
                        break
                if not any(key[0] == game for key in roles) and not query_all:
                    try:
                        reply = self.call(f'/gamer/widget/game{game}/refresh',
                                          {'gameId':game, 'type':'2' if game == '3' else '1', 'sizeType':'1'})
                    except StopAccount:
                        raise
                    except TaskFailure:
                        reply = None
                    if reply is not None and 'data' in reply:
                        rows = []
                        found_list = True
                        status = reply['data']
                        role = self.role_fields(status, game) if isinstance(status, dict) else None
                        if role:
                            roles[role['gameId'], role['roleId'], role['serverId']] = role
                if query_all and not found_list:
                    raise TaskFailure(f'{GAMES[game]}角色列表未确认')
        if rows is None:
            raise TaskFailure('主备角色接口均未确认角色信息')
        return list(roles.values())

    def role_fields(self, row, default_game=''):
        game = normal_id(row.get('gameId', default_game))
        role = normal_id(row.get('roleId'))
        server = normal_id(row.get('serverId'))
        owner = normal_id(row.get('userId')) or self.uid
        if game and role and server and owner == self.uid:
            return {'gameId':game, 'roleId':role, 'serverId':server, 'userId':owner}
        return None

    def game_sign(self, role):
        signed, state = self.game_status(role)
        if signed:
            return 'alreadyComplete', '游戏今日已签到' + self.reward_text(state)
        result = self.call('/encourage/signIn/v2', {**role, 'reqMonth':datetime.now(UTC8).strftime('%m')}, accepted=(1511,))
        if not result:
            raise TaskFailure('游戏签到没有回执')
        signed, after = self.game_status(role)
        if not signed:
            raise TaskFailure('游戏签到后回读未确认')
        return ('alreadyComplete' if result.get('code') == 1511 else 'success'), '当日签到回读确认' + self.reward_text(after)

    def game_status(self, role):
        before = self.call('/encourage/signIn/initSignInV2', role)
        state = before.get('data') if before else None
        if isinstance(state, dict) and type(state.get('isSigIn')) is bool:
            return state['isSigIn'], state
        return bool(self.reward_records(role)), {}

    def reward_text(self, state):
        findings = []
        for numerator, key in (('sigInNum', 'signInGoodsConfigs'), ('loopSignNum', 'signLoopGoodsList')):
            count, rows = state.get(numerator), state.get(key)
            if type(count) is not int or not isinstance(rows, list):
                continue
            for item in rows:
                if isinstance(item, dict) and item.get('serialNum') == count - 1:
                    name = safe_public(item.get('goodsName'), self.settings)
                    number = item.get('goodsNum')
                    if name and type(number) is int:
                        findings.append(f'{"当月奖励" if numerator == "sigInNum" else "循环活动奖励"} {name} × {number}')
                    break
        return ''.join(' · ' + item for item in findings)

    def reward_records(self, role):
        response = self.call('/encourage/signIn/queryRecordV2', role)
        records = response.get('data') if response else None
        if not isinstance(records, list):
            raise TaskFailure('当日奖励列表查询未确认')
        date = datetime.now(UTC8).date().isoformat()
        values = []
        for record in records:
            if not isinstance(record, dict):
                continue
            when = record.get('sigInDate')
            if type(when) is int:
                try:
                    stamp = when / 1000 if when > 10**11 else when
                    when = datetime.fromtimestamp(stamp, UTC8).date().isoformat()
                except (ValueError, OSError, OverflowError):
                    continue
            if not isinstance(when, str) or not re.match(r'^\d{4}-\d\d-\d\d(?:$|[T ])', when):
                raise TaskFailure('签到记录缺少可核验日期')
            if when[:10] == date:
                name = safe_public(record.get('goodsName'), self.settings)
                count = record.get('goodsNum')
                values.append(f'{name} × {count}' if name and type(count) is int else '已有签到记录')
        return values

    def today_rewards(self, role):
        records = self.reward_records(role)
        return ('success', '、'.join(records)) if records else ('skipped', '无可核验的当日奖励记录')

    def gold(self):
        response = self.call('/encourage/gold/getTotalGold')
        data = response.get('data') if response else None
        amount = data.get('goldNum') if isinstance(data, dict) else None
        if type(amount) is int and amount >= 0:
            return 'success', f'当前库洛币 {amount}'
        raise TaskFailure('未返回有效库洛币余额')

    def interact(self, kind, mode):
        progress = self.progress().get(kind)
        if progress is None:
            raise TaskFailure('日常互动进度缺失，未发送操作')
        if progress == 0:
            return 'alreadyComplete', '站点状态确认任务已完成'
        forum = '9' if mode == 'forum' else '10'
        seen = set()
        for page in range(1, 4):
            reply = self.call('/forum/list', {'forumId':forum, 'gameId':'3', 'pageIndex':str(page),
                'pageSize':'20', 'searchType':'3' if mode == 'forum' else '1', 'timeType':'0'})
            data = reply.get('data') if reply else None
            posts = data.get('postList') if isinstance(data, dict) else None
            if not isinstance(posts, list):
                raise TaskFailure('当前论坛帖子列表无效')
            for post in posts:
                post_id = normal_id(post.get('postId')) if isinstance(post, dict) else ''
                if not post_id or post_id in seen:
                    continue
                seen.add(post_id)
                args = {'postId':post_id}
                if kind == 'read':
                    path = '/forum/getPostDetail'
                    args.update(isOnlyPublisher='0')
                    args['showOrderTyper' if mode == 'forum' else 'showOrderType'] = '2'
                elif kind == 'like':
                    uid = normal_id(post.get('userId'))
                    if not uid or post.get('liked') is True or post.get('isLike') is True:
                        continue
                    path = '/forum/like'
                    comment = '' if mode == 'forum' else '0'
                    args.update(gameId=3, forumId='11' if mode == 'forum' else forum, likeType=1, operateType=1,
                                postType=1, postCommentId=comment, postCommentReplyId=comment, toUserId=uid)
                else:
                    path = '/encourage/level/shareTask'
                    args.update(gameId='3')
                result = self.call(path, args, accepted=(522,))
                if result and result.get('code') == 522:
                    continue
                time.sleep(1 if kind == 'like' else 3)
                current = self.progress().get(kind)
                if current is None or current >= progress:
                    raise TaskFailure('服务未确认进度减少，停止继续提交')
                log(f'📊 互动还需 {current} 项')
                if current == 0:
                    return 'success', '已回读确认互动任务完成'
                progress = current
        raise TaskFailure('当前查询范围内未达到任务进度')


def safe_public(value, account):
    if not isinstance(value, str):
        return ''
    if any(account.get(key) and account[key] in value for key in ('token','devcode','distinct_id')):
        return ''
    value = re.sub(r'[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]', ' ', value).strip()
    return re.sub(r'(?<!\d)1\d{10}(?!\d)', '[手机号已隐藏]', value)[:80]


def account_lines(mode):
    yield from (row.strip() for row in os.getenv('KUROBBS_ACCOUNTS', '').splitlines() if row.strip())
    if mode == 'wuwa':
        if os.getenv('kurobbs', '').strip():
            uid, token = os.getenv('kuro_uid', '').strip(), os.environ['kurobbs'].strip()
            yield f'{uid}|{token}' if uid else token
    elif mode == 'legacy-combo':
        for line in os.getenv('QL_CHECKIN_ACCOUNTS', '').splitlines():
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except ValueError:
                yield '{'
                continue
            kuro = record.get('kuro') if isinstance(record, dict) else None
            if isinstance(kuro, dict) and kuro.get('enabled', True) is not False:
                yield json.dumps({'source':'android', **kuro})
    else:
        for name in LEGACY_ACCOUNTS[mode]:
            yield from (row.strip() for row in os.getenv(name, '').splitlines() if row.strip())


def read_configured(mode, dry):
    configured = list(account_lines(mode))
    if not configured and mode == 'all-roles' and not dry and TOKEN_FILE.is_file() and not TOKEN_FILE.is_symlink():
        configured = [row.strip() for row in TOKEN_FILE.read_text(encoding='utf-8').splitlines() if row.strip()]
    return configured


def parse(line):
    if line.startswith('{'):
        try:
            result = json.loads(line)
        except ValueError:
            raise TaskFailure('账号 JSON 格式无效') from None
        if not isinstance(result, dict):
            raise TaskFailure('账号 JSON 须为对象')
        result = {**result, 'token':result.get('token') or result.get('user_token'),
                  'uid':result.get('uid') or result.get('userId') or result.get('user_id'),
                  'devcode':result.get('devcode') or result.get('devCode')}
    else:
        first, pipe, token = line.partition('|')
        result = {'uid':first, 'token':token} if pipe else {'token':first}
    if not secure_header(result.get('token')):
        raise TaskFailure('Token 不能为空，且须使用无空白的登录凭据')
    for key in ('devcode','distinct_id','version'):
        if result.get(key) and not secure_header(result[key]):
            raise TaskFailure('设备参数须使用本人正常登录请求的有效字段')
    if result.get('uid'):
        uid = normal_id(result['uid'])
        if not uid or not uid.isdecimal():
            raise TaskFailure('账号 UID 格式无效')
        result['uid'] = uid
    if result.get('source') not in (None, '', 'h5', 'ios', 'android'):
        raise TaskFailure('source 只能使用凭据所属的 h5、ios 或 android')
    games = result.get('games')
    if games is not None and (not isinstance(games,list) or any(game not in ('pgr','wuwa') for game in games)):
        raise TaskFailure('账号 games 应为 pgr 和 wuwa 数组')
    return result


def signup_state(uid, action, run):
    configured = os.getenv('KUROBBS_STATE_DIR')
    base = Path(configured).expanduser() if configured else Path(os.getenv('QL_DIR', '/ql/data')) / 'config' / 'kurobbs-state'
    if not base.is_absolute():
        raise TaskFailure('KUROBBS_STATE_DIR 须为绝对目录')
    day = base / datetime.now(UTC8).date().isoformat()
    digest = hashlib.sha256(f'{uid}|{action}'.encode()).hexdigest()
    marker = day / digest
    try:
        day.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        try:
            confirmed = marker.read_text(encoding='ascii') == 'confirmed\n'
        except (OSError, UnicodeError):
            confirmed = False
        return ('alreadyComplete', '今日已有同账号任务的成功签到记录') if confirmed else (
            'skipped', '今日存在待核验签到记录，未重复提交')
    except OSError:
        raise TaskFailure('无法创建私有去重记录，本次未提交签到') from None
    with os.fdopen(fd, 'w', encoding='ascii') as stream:
        stream.write('pending\n')
        stream.flush()
        os.fsync(stream.fileno())
    status, detail = run()
    if status in {'success','alreadyComplete'}:
        try:
            marker.write_text('confirmed\n', encoding='ascii')
        except OSError:
            detail += ' · 本地去重状态留待核验'
    return status, detail


def private_account_save(token):
    if TOKEN_FILE.is_symlink():
        raise TaskFailure('拒绝将 Token 写入符号链接文件')
    previous = TOKEN_FILE.read_text(encoding='utf-8').splitlines() if TOKEN_FILE.is_file() else []
    tokens = list(dict.fromkeys(value.strip() for value in [*previous, token] if secure_header(value.strip())))
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=TOKEN_FILE.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write('\n'.join(tokens) + '\n')
            handle.flush()
            os.fsync(handle.fileno())
            os.replace(temp, TOKEN_FILE)
        finally:
            temp.unlink(missing_ok=True)


def enrol_account():
    if not sys.stdin.isatty():
        raise TaskFailure('添加账号须在人工终端执行')
    method = input('选择登录方式（1 官方短信，2 本人已登录的 Token）：').strip() or '1'
    if method == '1':
        phone = getpass.getpass('手机号（隐藏）：').strip()
        if not re.fullmatch(r'1\d{10}', phone):
            raise TaskFailure('手机号格式无效')
        device = os.getenv('KURO_DEVICE_CODE', '').strip()
        if not secure_header(device):
            raise TaskFailure('短信登录须提供本人登录设备的 KURO_DEVICE_CODE，也可直接使用官方 App 登录')
        client = KuroClient({'devcode':device})
        response = client.call('/user/getSmsCode', {'mobile':phone, 'geeTestData':''})
        if response is None:
            raise TaskFailure('短信登录接口未确认返回')
        code = getpass.getpass('短信验证码（隐藏）：').strip()
        if not re.fullmatch(r'\d{4,10}', code):
            raise TaskFailure('验证码格式无效')
        login = client.call('/user/sdkLogin', {'mobile':phone,'code':code,'devCode':device,'gameList':''})
        info = login.get('data') if login else None
        token = info.get('token') if isinstance(info, dict) else None
    elif method == '2':
        token = getpass.getpass('本人已登录的 Token（隐藏）：').strip()
    else:
        raise TaskFailure('未选择有效的登录方式')
    if not secure_header(token):
        raise TaskFailure('未获得有效 Token')
    private_account_save(token)
    return 'success', '已更新私有账号文件，未执行签到'


def tally(rows):
    return {state:sum(row['status'] == state for row in rows) for state in ICONS}


def count_lines(stats):
    return [f'📋 总数 {sum(stats.values())}', *(f'{label} {stats[state]}' for state, label in ICONS.items())]


def run_account(index, total, mode, raw, dry, plan, known_token, known_uid, service_held=False):
    started = time.monotonic()
    stages = []
    halted = service_held
    reason = ''
    identity = None
    settings = None

    def stage(title, action=None, disabled='未启用或前置阶段未完成', preview=False):
        nonlocal halted, service_held
        began = time.monotonic()
        log(f'🔄 账号 {index} 阶段 {len(stages)+1} · {title}')
        status, detail, data = 'skipped', disabled, None
        if halted or reason:
            detail = reason or '服务保护已触发，后续请求停止'
        elif action is not None:
            if dry and not preview:
                detail = '断网预演，未发送请求或写入'
            else:
                try:
                    status, detail, data = action()
                except (TaskFailure, OSError, UnicodeError) as failure:
                    halted = isinstance(failure, StopAccount)
                    service_held = isinstance(failure, StopService)
                    status = 'failure'
                    detail = str(failure) if isinstance(failure, TaskFailure) else '配置或本地状态无法读取'
        elapsed = round(time.monotonic()-began,3)
        log(f'{ICONS[status]} · {title} · {detail} · 耗时 {elapsed:.3f} 秒')
        stages.append(dict(name=title,status=status,detail=detail,elapsedSeconds=elapsed))
        return data

    def simple(action):
        status, detail = action()
        return status, detail, None

    log(f'════ 账号 {index}/{total} 开始 · 凭据已隐藏 ════')
    if mode == 'add-account':
        stage('添加账号与私有保存', lambda: simple(enrol_account))
    else:
        def configured():
            value = parse(raw)
            scope = tuple(sorted(set(value.get('games', ['pgr','wuwa']))))
            if (value['token'], scope) in known_token:
                return 'skipped', '同一凭据已列出', None
            known_token.add((value['token'], scope))
            return 'success', '凭据格式通过', value

        settings = stage('核验账号参数', configured, preview=True)
        if settings is None:
            reason = stages[-1]['detail']
        client = KuroClient(settings or {}, dry=dry)

        def check_identity():
            label = client.identity()
            scope = tuple(sorted(set(settings.get('games', ['pgr','wuwa']))))
            if (client.uid, scope) in known_uid:
                return 'skipped', '同一社区账号已处理', False
            known_uid.add((client.uid, scope))
            return 'success', '官网确认账号 ' + label, True

        identity = stage('验证官方身份', check_identity)
        if identity is False or (identity is None and not dry):
            reason = stages[-1]['detail']
        if not plan.get('auth_check'):
            game, game_ids, browse = PROFILES[mode]
            def survey():
                progress = client.progress()
                labels = {'checkin':'签到', 'read':'浏览', 'like':'点赞', 'share':'分享'}
                detail = '、'.join(f'{labels[key]}待完成 {count} 项' for key,count in progress.items())
                return 'success', detail or '服务未配置可识别的社区任务', progress

            community_enabled = plan['community'] and mode != 'legacy-combo' and not plan['verify_only']
            progress = stage('查询社区任务进度', survey if community_enabled else None)
            stage('库街区签到', (lambda: simple(lambda: signup_state(client.uid, 'community',
                  lambda: client.community(game, progress)))) if community_enabled else None)

            def find_roles():
                roles = client.default_roles(wanted, query_all=mode == 'legacy-combo')
                if mode == 'rewards' and roles:
                    roles = [next((role for role in roles if role['gameId'] == '3'), roles[0])]
                if not roles:
                    return 'skipped', '官方列表未返回当前模式的已绑定角色', roles
                return 'success', f'确认已绑定 {len(roles)} 个角色', roles

            enabled_games = (settings or {}).get('games', ['pgr','wuwa'])
            wanted = tuple(game for game in game_ids if plan[GAMES[game]] and {'2':'pgr','3':'wuwa'}[game] in enabled_games)
            relevant = plan['game'] and not plan['verify_only'] and (not game_ids or bool(wanted))
            roles = stage('查询游戏角色', find_roles if relevant else None)
            for role in roles or []:
                title = GAMES.get(role['gameId'], '其他绑定游戏')
                action = ':'.join(('role', role['gameId'], role['serverId'], role['roleId']))
                stage(f'{title}每日签到', lambda: simple(lambda: signup_state(client.uid, action, lambda: client.game_sign(role))))
                stage(f'{title}当日奖励', lambda: simple(lambda: client.today_rewards(role)))
            if dry:
                for game in game_ids or tuple(GAMES):
                    stage(f'{GAMES[game]}每日签到与奖励', (lambda: None) if relevant and (not game_ids or game in wanted) else None,
                          disabled='游戏签到关闭')
            stage('查询库洛币余额', (lambda: simple(client.gold)) if mode in {'daily','forum'} and not plan['verify_only'] else None)
            for key, name, allowed in (('read','浏览帖子', browse or plan['forum']), ('like','点赞帖子',plan['like']), ('share','回读分享登记',plan['share'])):
                stage(name, (lambda key=key: simple(lambda: client.interact(key, mode))) if allowed and not plan['verify_only'] else None)
    totals = tally(stages)
    elapsed = round(time.monotonic()-started,3)
    outcome = 'failure' if totals['failure'] else 'skipped' if dry or reason else 'success' if totals['success'] else 'alreadyComplete'
    for line in count_lines(totals):
        log(line)
    log(f'════ 账号 {index} 结束 · {ICONS[outcome]} · 耗时 {elapsed:.3f} 秒 ════')
    log(f'📊 账号进度 {index}/{total} ({100*index/total:.1f}%)')
    result = dict(index=index,status=outcome,total=len(stages),elapsedSeconds=elapsed,stages=stages,**totals)
    if plan.get('auth_check'):
        result.update(ok=identity is True, serviceHeld=service_held)
    return result


def load_notify_sender():
    paths = [Path(os.environ['QINGLONG_NOTIFY_DIR'])] if os.environ.get('QINGLONG_NOTIFY_DIR') else []
    paths.extend([Path('/ql/data/scripts'),Path('/ql/scripts')])
    try:
        from notify import send
    except ImportError:
        pass
    else:
        if callable(send):
            return send
    for path in paths:
        file = path / 'notify.py'
        if not file.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location('kuro_notify',file)
            loaded = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(loaded)
        except Exception:
            continue
        send = getattr(loaded,'send',None)
        if callable(send):
            return send
    return None


def notify(body, dry, profile):
    switch = os.getenv('QINGLONG_NOTIFY', '1' if profile in {'wuwa','daily','forum'} else 'auto').strip().lower()
    if switch not in TRUE | {'auto',''}:
        return '通知关闭'
    names = {'7f6af4cafcff2aaf','df0326edb14b4597','d0719f985bead4d5','c0f8e834c99a1475','c4e95d44d1608371',
             'kurobbs_sign.py','astrbot_plugin_kuro.py','kurobbs.py','kurobbs_c0f8e834c99a.py','auto_checkin.py','sudojia_kuro.js'}
    if profile == 'legacy-combo':
        names.update({'0c4949f3b1b01793', 'task_0c4949f3.py'})
    options = os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    if (options is not None or switch not in TRUE) and not any(
        fnmatch.fnmatchcase(value,selector) for value in names | {'scripts/'+v for v in names}
        for selector in re.split(r'[,;\s]+',options or '') if selector
    ):
        return '未选中通知'
    if dry:
        return '断网预演未发送'
    results = []
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        try:
            sender = load_notify_sender()
            if sender:
                sender(TITLE,body)
                results.append('青龙通知已发送')
        except Exception:
            results.append('青龙通知失败')
    if profile != 'rewards':
        return ' · '.join(results) or '通知模块不可用'
    if not results:
        directories = [Path('/ql/data/scripts'), Path('/ql/scripts')]
        if os.getenv('QINGLONG_NOTIFY_DIR'):
            directories.insert(0, Path(os.environ['QINGLONG_NOTIFY_DIR']))
        for path in (directory / 'sendNotify.js' for directory in directories):
            if not path.is_file():
                continue
            code = 'Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>process.exit(1))'
            try:
                result = subprocess.run(['node','-e',code,str(path.resolve()),TITLE,body], stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, timeout=20, check=False)
            except (OSError,subprocess.TimeoutExpired):
                continue
            if result.returncode == 0:
                results.append('青龙通知已发送')
                break
    bark, key = (os.getenv(name,'').strip() for name in ('BARK_SERVER_URL','BARK_DEVICE_KEY'))
    if bark and key:
        try:
            host = urlsplit(bark)
            if host.scheme != 'https' or not host.hostname or host.username or host.password or host.query or host.fragment:
                raise TaskFailure('Bark 地址配置无效')
            response = send_request(bark.rstrip('/') + '/' + quote(key,safe=''),{'title':TITLE,'body':body})
            results.append('Bark 已确认' if response and response.get('code') == 200 else 'Bark 未确认')
        except (TaskFailure,ValueError):
            results.append('Bark 未发送')
    if os.getenv('SERVER3_SEND_KEY'):
        child = ('import os,sys\nfrom serverchan_sdk import sc_send\n'
                 "r=sc_send(os.environ['SERVER3_SEND_KEY'],sys.argv[1],sys.argv[2],{'tags':'Github Action|库街区'})\n"
                 "sys.exit(0 if isinstance(r,dict) and (r.get('code')==0 or r.get('errno')==0) else 1)")
        try:
            result = subprocess.run([sys.executable,'-c',child,TITLE,body], stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=15, check=False)
            results.append('Server酱已确认' if result.returncode == 0 else 'Server酱未确认')
        except (OSError,subprocess.TimeoutExpired):
            results.append('Server酱未发送')
    return ' · '.join(results) or '通知模块不可用'


def main(argv=None):
    started = time.monotonic()
    start_time = datetime.now().astimezone().isoformat(timespec='seconds')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=PROFILES)
    parser.add_argument('--auth-check', action='store_true', help='仅核验库街区本人登录状态')
    parser.add_argument('--add-account', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--verify-only', action='store_true')
    results = []
    problem = ''
    dry = False
    mode = 'configuration'
    auth_check = False
    try:
        args = parser.parse_args(argv)
        flags = [flag(name) for name in DRY_NAMES]
        old_mode = os.getenv('KURO_TYPE','').strip()
        if old_mode not in ('','sign','add_account'):
            raise TaskFailure('KURO_TYPE 应为 sign 或 add_account')
        auth_check = args.auth_check
        mode = 'add-account' if args.add_account or old_mode == 'add_account' else args.mode or ('forum' if auth_check else 'wuwa')
        if auth_check and mode != 'forum':
            raise TaskFailure('只读登录检查仅适用于库街区社区身份')
        if mode == 'add-account' and args.verify_only:
            raise TaskFailure('添加账号和只读核验须分别运行')
        dry = args.dry_run or any(flags) or (mode == 'legacy-combo' and flag('QL_CHECKIN_DRY_RUN'))
        tasks = os.getenv('KUROBBS_TASKS','all').strip().lower()
        if tasks not in ('all','community','checkin'):
            raise TaskFailure('KUROBBS_TASKS 应为 all、community 或 checkin')
        all_forum = flag('KURO_ENABLE_FORUM_TASKS')
        plan = dict(verify_only=args.verify_only or auth_check, auth_check=auth_check, community=tasks != 'checkin' and flag('KURO_ENABLE_FORUM_SIGN',True), game=tasks != 'community',
                    forum=all_forum, like=flag('KUROBBS_LIKE') or all_forum, share=flag('KUROBBS_SHARE') or all_forum)
        plan.update({GAMES['3']:flag('KURO_ENABLE_WUWA',True), GAMES['2']:flag('KURO_ENABLE_PGR',True)})
        accounts = [''] if mode == 'add-account' else read_configured(mode, dry)
        if not accounts:
            raise TaskFailure('请配置 KUROBBS_ACCOUNTS 或兼容的本人 Token')
        label = '断网预演' if dry else '只读登录检查' if auth_check else mode
        log(f'🌊 {TITLE} · 开始时间 {start_time} · 运行模式 {label} · 账号数量 {len(accounts)}')
        tokens, people = set(), set()
        held = False
        for index, line in enumerate(accounts,1):
            row = run_account(index,len(accounts),mode,line,dry,plan,tokens,people,held)
            results.append(row)
            held = held or (auth_check and row.get('serviceHeld', False))
    except SystemExit as exit:
        if exit.code == 0:
            return 0
        problem = '命令行选项无效'
    except (TaskFailure,OSError,UnicodeError) as error:
        problem = str(error) if isinstance(error,TaskFailure) else '账号配置无法读取'
    if problem:
        log(f'🌊 {TITLE} · 开始时间 {start_time} · 运行模式 配置核验 · 账号数量 {len(results)}')
    by_account = tally(results)
    failed = by_account['failure']
    ok = by_account['success'] + by_account['alreadyComplete']
    exit_code = 2 if problem else int(failed > 0)
    status = ('configuration-error' if problem else 'partial-failure' if failed and ok else 'failure' if failed else
              'dry-run' if dry else 'success')
    if dry and not exit_code:
        print('DRY_RUN_OK: no network requests or file writes')
    task_totals = {key:sum(row[key] for row in results) for key in ICONS}
    summary_lines = ['📊 账号统计',*count_lines(by_account),'📊 任务统计',*count_lines(task_totals)]
    for row in results:
        summary_lines.append(f'账号 {row["index"]} · {ICONS[row["status"]]} · 耗时 {row["elapsedSeconds"]:.3f} 秒')
        summary_lines.extend(f'  {ICONS[step["status"]]} {step["name"]} · {step["detail"]} · 耗时 {step["elapsedSeconds"]:.3f} 秒'
                             for step in row['stages'])
    if problem:
        summary_lines.append('❌ ' + problem)
    footer,_ = random_text(dry_run=dry or bool(problem),timeout=3)
    notification = notify('\n'.join([*summary_lines,footer]),dry or bool(problem),mode)
    finish = datetime.now().astimezone().isoformat(timespec='seconds')
    elapsed = round(time.monotonic()-started,3)
    for line in summary_lines:
        log(line)
    log(f'🏁 完成时间 {finish} · 最终状态 {status} · 耗时 {elapsed:.3f} 秒 · {notification}')
    summary = dict(status=status,mode='dry-run' if dry else mode,accounts=len(results), success=ok,failed=failed,
                   accountResults=results,accountStatistics=by_account, tasks=dict(total=sum(task_totals.values()),
                   failed=task_totals['failure'],**task_totals),
                   startTime=start_time, finishTime=finish,elapsedSeconds=elapsed,notification=notification,exitCode=exit_code)
    if auth_check:
        summary.update(catalogId='7f6af4cafcff2aaf', mode='dry-run' if dry else 'live', results=results)
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary,ensure_ascii=False,separators=(',',':')))
    print(footer)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
