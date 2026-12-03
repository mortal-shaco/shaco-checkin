#!/usr/bin/env python3
# name: 网易云全能打卡
# cron: 53 1 * * *
# SPDX-License-Identifier: MIT
"""网易云音乐个人账号签到与可领取的任务奖励。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import base64
import datetime
from contextlib import redirect_stderr, redirect_stdout
import fnmatch
import hashlib
from http.cookiejar import CookieJar
import importlib.util
import io
import json
import os
from pathlib import Path
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request


_QL_LOG_TITLE = '网易云全能打卡'
_QL_LOG_MODE_VARS = ('NETEASE_DRY_RUN',)
_QL_LOG_SCHEMA = (('taskStatistics',), ('accountStatistics',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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

TITLE = '网易云全能打卡'
DISABLED = {'0', 'false', 'no', 'off'}
SECRETS = []


def safe_log_text(text):
    text = str(text)
    for secret in sorted(set(SECRETS), key=len, reverse=True):
        if len(secret) >= 4:
            text = text.replace(secret, '[凭据已隐藏]')
    text = re.sub(r'(?<![0-9])1[0-9]{10}(?![0-9])', '[手机号已隐藏]', text)
    return ''.join(char if char >= ' ' else ' ' for char in text)


def log(text):
    _ql_log_print(f'[{time.strftime("%H:%M:%S")}] {safe_log_text(text)}', flush=True)


class RequestFailure(Exception):
    """A fixed error that may be written to logs."""


class StopAccount(Exception):
    """A service access or verification error requiring a stop for this account."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, status, message, headers, newurl):
        return None


def nested(value, *paths, default=None):
    for path in paths:
        item = value
        for field in path:
            item = item.get(field) if isinstance(item, dict) else None
        if item is not None:
            return item
    return default


def number(value):
    try:
        return int(value)
    except (ValueError, OverflowError, TypeError):
        return 0


def code(response):
    return nested(response, ('code',), ('data', 'code'))


def response_messages(response):
    return [str(message) for record in (response, response.get('data')) if isinstance(record, dict)
            for field in ('msg', 'message', 'error') if (message := record.get(field))]


def good(response):
    negative = r'暂不支持|不支持|未登录|请登录|失效|失败|异常|错误|unsupported|not supported|unauthorized|not logged|invalid|failed|error'
    return code(response) in (0, 200) and not any(re.search(negative, message, re.I) for message in response_messages(response))


def secure_url(value):
    parsed = urllib.parse.urlsplit(value)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or
            parsed.query or parsed.fragment):
        raise ValueError('服务地址必须使用 HTTPS，且不能含凭据、查询或片段')
    return value.rstrip('/')


def http_json(url, fields, timeout=15, as_json=False, headers=None, opener=None):
    if os.getenv('NETEASE_DRY_RUN') == '1':
        raise RequestFailure('断网预演不执行请求')
    if as_json:
        data = json.dumps(fields, ensure_ascii=False).encode('utf-8')
        content_type = 'application/json; charset=utf-8'
    else:
        data = urllib.parse.urlencode(fields).encode('ascii')
        content_type = 'application/x-www-form-urlencoded'
    request = urllib.request.Request(url, data=data, headers={'Content-Type': content_type,
                                     'User-Agent': 'Qinglong-Netease-Maintained/1.0', **(headers or {})}, method='POST')
    connection = opener if opener is not None else urllib.request.build_opener(NoRedirect())
    try:
        with connection.open(request, timeout=timeout) as response:
            payload = response.read(2_097_153)
    except urllib.error.HTTPError as failure:
        with failure:
            status = failure.code
            if status in (401, 403, 412, 429):
                raise StopAccount(f'服务拒绝请求或限流（HTTP {status}）') from None
            raise RequestFailure(f'服务返回 HTTP {status}') from None
    except (OSError, ValueError):
        raise RequestFailure('请求未能完成，请检查网络和站点状态') from None
    if len(payload) > 2_097_152:
        raise RequestFailure('响应超过 2 MiB')
    try:
        document = json.loads(payload)
    except (ValueError, RecursionError):
        raise RequestFailure('响应无法解析为 JSON') from None
    if not isinstance(document, dict):
        raise RequestFailure('响应应为 JSON 对象')
    challenge = r'验证码|人机验证|风控|操作过于频繁|rate limit|captcha'
    if code(document) in (301, 401, 403, 407, 412, 429) or any(
            re.search(challenge, message, re.I) for message in response_messages(document)):
        raise StopAccount('服务要求验证、拒绝访问或限制频率，请在官方客户端确认')
    return document


MODULUS = (
    "00e0b509f6259df8642dbc35662901477df22677ec152b5ff68ace615bb7"
    "b725152b3ab17a876aea8a5aa76d2e417629ec4ee341f56135fccf695280"
    "104e0312ecbda92557c93870114af6c9d05c4f7f0c3685b7a46bee255932"
    "575cce10b424d813cfe4875d3e82047b97ddef52741d546b8e289dc6935b"
    "3ece0462db0a22b8e7"
)


def weapi_encrypt(fields):
    try:
        from Crypto.Cipher import AES
        from Crypto.Util.Padding import pad
    except ImportError:
        raise RequestFailure('官方接口需要在青龙依赖管理安装 pycryptodome') from None
    nonce = b'0CoJUm6Qyw8W8jud'
    iv = b'0102030405060708'
    session_key = base64.b64encode(os.urandom(12))
    payload = json.dumps(fields, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    for key in (nonce, session_key):
        payload = base64.b64encode(AES.new(key, AES.MODE_CBC, iv).encrypt(pad(payload, AES.block_size)))
    reverse_key = int.from_bytes(session_key, 'little')
    rsa_number = pow(reverse_key, 65537, int(MODULUS, 16))
    return {'params': payload.decode('ascii'), 'encSecKey': f'{rsa_number:0256x}'}


def parse_accounts():
    for name in ('NETEASE_COOKIE', 'NETEASE_COOKIES', 'NETEASE_MUSIC_U', 'NETEASE_PHONE_ACCOUNTS', 'WYY_ACCOUNTS'):
        for line in os.getenv(name, '').splitlines():
            line = line.strip()
            if len(line) >= 2 and line[0] == line[-1] and line[0] in ('"', "'"):
                line = line[1:-1].strip()
            if not line or line.startswith('#'):
                continue
            if name in ('NETEASE_PHONE_ACCOUNTS', 'WYY_ACCOUNTS'):
                legacy_dry = os.getenv('WYY_DRY_RUN', '').strip().lower() in {'1', 'true', 'yes', 'on'}
                dry = os.getenv('NETEASE_DRY_RUN', '').strip() == '1' or legacy_dry
                yield 'phone', line, dry, False
            else:
                legacy = name == 'NETEASE_MUSIC_U'
                cookie = 'MUSIC_U=' + line + '; os=pc; appver=2.10.6;' if legacy else line
                yield 'cookie', cookie, os.getenv('NETEASE_DRY_RUN', '0') == '1', legacy


def cookie_fields(cookie):
    return dict((k.strip(), v.strip()) for part in cookie.split(';') if '=' in part
                for k, v in [part.split('=', 1)])


MUSIC_WEB = 'https://music.163.com'
MUSIC_MOBILE = 'https://interface3.music.163.com'
PLAYLISTS = (3778678, 3779629, 19723756, 2884035)
VIP_REQUIRED = '普通账号没有该 VIP 功能'


def dictionary_rows(document):
    pending = [document]
    while pending:
        branch = pending.pop()
        if isinstance(branch, dict):
            yield branch
            pending.extend(reversed(tuple(branch.values())))
        elif isinstance(branch, list):
            pending.extend(reversed(branch))


def verified_list(value, name):
    if not isinstance(value, list):
        raise RequestFailure(f'{name}未返回可核验的列表')
    return [item for item in value if isinstance(item, dict)]


def confirmed_number(result, fields, label):
    value = nested(result, *fields)
    if type(value) is int:
        return value
    if isinstance(value, str) and re.fullmatch(r'-?\d{1,16}', value):
        return int(value)
    raise RequestFailure(label + '未返回有效数值')


def run_claims(label, available, claim):
    if not available:
        return 'alreadyComplete', f'当前无可领取{label}'
    approved = 0
    for index, item in enumerate(available, 1):
        started = time.monotonic()
        try:
            claim(item)
        except RequestFailure as failure:
            log(f'❌ {label} {index}/{len(available)} · {failure} · {time.monotonic() - started:.2f} 秒')
        else:
            approved += 1
            log(f'✅ {label} {index}/{len(available)} · 领取已确认 · {time.monotonic() - started:.2f} 秒')
    message = f'{label}可领取 {len(available)} 项，已确认 {approved} 项'
    return ('success' if approved == len(available) else 'failure'), message


class Account:
    def __init__(self, index, cookie, base):
        self.index, self.cookie, self.base = index, cookie, base
        self.stats = dict(success=0, alreadyComplete=0, skipped=0, failure=0)
        self.stages = []
        self.stop = False
        self.uid = None
        self.vip = False

    def gateway(self, route, **fields):
        return http_json(self.base + route, {'cookie': self.cookie, **fields})

    def official_route(self, route, fields=None, *, mobile=False):
        values = dict(fields or {})
        if route.startswith('/weapi/'):
            values['csrf_token'] = cookie_fields(self.cookie).get('__csrf', '')
            values = weapi_encrypt(values)
        return http_json((MUSIC_MOBILE if mobile else MUSIC_WEB) + route, values, headers={
            'Cookie': self.cookie, 'Referer': MUSIC_WEB + '/', 'Origin': MUSIC_WEB,
            'Accept': 'application/json',
        })

    @staticmethod
    def require(response):
        if not good(response):
            raise RequestFailure('站点未确认业务成功')
        return response

    def step(self, title, action=None, reason='前置验证未通过'):
        index = len(self.stages) + 1
        start = time.monotonic()
        log(f'🔄 账号 {self.index} · 阶段 {index} · {title}')
        if action is not None:
            try:
                status, detail = action()
            except (RequestFailure, StopAccount) as exc:
                self.stop = isinstance(exc, StopAccount)
                status, detail = 'failure', str(exc)
            except Exception as exc:
                status, detail = 'failure', f'处理异常（{type(exc).__name__}）'
        else:
            status, detail = 'skipped', reason
        self.stats[status] += 1
        icon = {'success': '✅', 'alreadyComplete': '☑️', 'skipped': '⏭️', 'failure': '❌'}[status]
        elapsed = round(time.monotonic() - start, 3)
        self.stages.append(dict(name=title, status=status, message=safe_log_text(detail), elapsedSeconds=elapsed))
        log(f'{icon} {title}：{detail} · 耗时 {elapsed:.3f} 秒')
        return status

    def login(self):
        response = self.require(self.gateway('/login/status'))
        data = response.get('data')
        profile = (data.get('profile') if isinstance(data, dict) else None) or response.get('profile')
        if not isinstance(profile, dict) or not profile:
            raise StopAccount('会话失效，请从已登录的官方页面更新 Cookie')
        uid = str(profile.get('userId', ''))
        self.uid = uid if re.fullmatch(r'[1-9]\d{0,19}', uid) else None
        self.vip = number(profile.get('vipType')) > 0
        public_name = next((profile[key][:50] for key in ('nickname', 'username', 'displayName')
                            if isinstance(profile.get(key), str) and profile[key]), '')
        identity = public_name or (f'UID 尾号 {self.uid[-4:]}' if self.uid else '站点未返回身份字段')
        log(f'账号 {self.index} · 官方身份 {identity} · {"VIP 会员" if self.vip else "普通账号"}')
        return 'success', '站点登录状态已确认'

    def sign(self, kind):
        response = (self.official_route('/weapi/point/dailyTask', {'type': kind})
                    if kind == 1 and os.getenv('NETEASE_WEB_SIGN_WEAPI') == '1'
                    else self.gateway('/daily_signin', type=kind))
        if code(response) == -2:
            return 'alreadyComplete', '今日已签到'
        self.require(response)
        points = nested(response, ('point',), ('data', 'point'))
        shown = f' · 本次积分 {points}' if type(points) is int and points >= 0 else ''
        return 'success', '签到完成' + shown

    def yunbei_sign(self):
        result = self.require(self.gateway('/yunbei/sign'))
        points = nested(result, ('point',), ('data', 'point'))
        return 'success', f'云贝签到完成 · 新增 {points}' if type(points) is int and points >= 0 else '云贝签到完成'

    def yunbei_progress(self):
        result = self.require(self.official_route('/weapi/pointmall/user/sign/progress'))
        records = verified_list(nested(result, ('data', 'lotteryConfig')), '云贝连续签到')
        ids = list(dict.fromkeys(str(record['baseLotteryId']) for record in records
                                 if number(record.get('baseLotteryStatus')) == 1 and number(record.get('baseLotteryId')) > 0))

        def receive(lottery_id):
            result = self.require(self.official_route('/weapi/pointmall/user/lottery/get', {'userLotteryId': lottery_id}))
            if result.get('data') is None:
                raise RequestFailure('服务未返回领取详情')

        return run_claims('云贝连签奖励', ids, receive)

    def yunbei_balance(self):
        result = self.require(self.official_route('/weapi/v1/user/info'))
        value = confirmed_number(result, [('userPoint', 'balance'), ('data', 'userPoint', 'balance')], '云贝余额')
        return 'success', f'当前云贝余额 {value}'

    def yunbei_tasks(self):
        result = self.require(self.gateway('/yunbei/tasks/todo'))
        items = {}
        for record in dictionary_rows(result):
            identity = record.get('userTaskId')
            state = next((record[key] for key in ('taskStatus', 'status', 'taskStatusCode') if key in record), None)
            if identity is None or (record.get('needReceive') is not True and str(state).casefold() not in {
                    '1', '2', '20', 'completed', 'done', 'finished'}):
                continue
            args = {'userTaskId': str(identity)}
            if record.get('depositCode') is not None:
                args['depositCode'] = str(record['depositCode'])
            items[str(identity)] = args
        return run_claims('云贝任务奖励', list(items.values()),
                          lambda args: self.require(self.gateway('/yunbei/task/finish', **args)))

    def vip_growth(self):
        if not self.vip:
            return 'skipped', VIP_REQUIRED
        task_state = None
        try:
            task_state = self.require(self.gateway('/vip/tasks'))
        except RequestFailure:
            log('⚠️ VIP 任务查询未确认')
        try:
            result = self.require(self.gateway('/vip/growthpoint/getall'))
        except RequestFailure:
            if task_state is None:
                raise RequestFailure('VIP 任务清单及批量领取均未确认') from None
            ids = {}
            for item in dictionary_rows(task_state):
                values = item.get('unGetIds')
                if isinstance(values, str):
                    values = values.split(',')
                if isinstance(values, list):
                    for key in values:
                        if isinstance(key, (str, int)) and str(key).strip():
                            ids[str(key).strip()] = None
            if not ids:
                return 'alreadyComplete', '站点任务清单无待领取成长值'
            log('⚠️ 批量领取未确认，按明确的待领取任务 ID 调用原备用接口')
            result = self.require(self.gateway('/vip/growthpoint/get', ids=','.join(ids)))
        keys = ('growthPoint', 'score', 'point')
        points = nested(result, *((key,) for key in keys), *(('data', key) for key in keys))
        return 'success', f'成长值领取已确认 · 新增 {points}' if type(points) is int else '成长值领取已确认'

    def vip_sign(self):
        if not self.vip:
            return 'skipped', VIP_REQUIRED
        result = self.require(self.official_route('/weapi/vip-center-bff/task/sign', mobile=True))
        sign = result.get('data')
        if type(sign) is not bool:
            raise RequestFailure('黑胶乐签未返回布尔签到状态')
        verify = self.require(self.official_route('/api/vipnewcenter/app/level/user/checkin/history/detail',
                                                  {'signDayTime': time.time_ns() // 1_000_000, 'type': 1}))
        if code(verify) != 200 or not verify.get('data'):
            raise RequestFailure('站点未能验证今天的黑胶乐签记录')
        return ('success', '黑胶乐签与当日记录已确认') if sign else ('alreadyComplete', '黑胶乐签今日已完成')

    def vip_official_rewards(self):
        if not self.vip:
            return 'skipped', VIP_REQUIRED
        response = self.require(self.official_route('/api/vipnewcenter/app/level/task/reward/getall'))
        if code(response) != 200 or nested(response, ('data', 'result')) is not True:
            raise RequestFailure('官方成长值批量领取缺少明确确认')
        return 'success', '官方批量领取已确认'

    def vip_missions(self):
        if not self.vip:
            return 'skipped', VIP_REQUIRED
        result = self.require(self.official_route('/weapi/middle/vip/mission/user/progress/list', mobile=True))
        missions = verified_list(result.get('data'), 'VIP 成长任务')
        rewards = {}
        for mission in missions:
            progress = mission.get('stageProgressDTOS')
            if not isinstance(progress, list):
                continue
            for row in progress:
                if not isinstance(row, dict) or number(row.get('stageStatus')) != 100:
                    continue
                reward, progress_id = row.get('userRewardId'), row.get('userProgressId')
                if reward and progress_id:
                    rewards[str(reward), str(progress_id)] = {'userRewardId': str(reward), 'userProgressId': str(progress_id)}
        return run_claims('VIP 每日奖励', list(rewards.values()), lambda fields: self.require(self.official_route(
            '/weapi/middle/vip/mission/user/reward/receive', fields, mobile=True)))

    def vip_info(self):
        if not self.vip:
            return 'skipped', VIP_REQUIRED
        result = self.require(self.official_route('/weapi/vipnewcenter/app/level/growhpoint/basic'))
        profile = nested(result, ('data', 'userLevel'), ('data',))
        value = confirmed_number(profile, [('growthPoint',)], 'VIP 成长值')
        level = profile.get('levelName') or profile.get('level') or '未知'
        previous = profile.get('yesterdayPoint')
        return 'success', f'VIP 等级 {level} · 成长值 {value} · 昨日新增 {previous if type(previous) is int else "未知"}'

    def scrobble(self):
        if os.getenv('NETEASE_SCROBBLE') != '1':
            return 'skipped', '未开启模拟播放'
        tracks = {}
        for playlist in PLAYLISTS:
            try:
                result = self.require(self.gateway('/playlist/track/all', id=playlist))
                songs = verified_list(nested(result, ('songs',), ('data', 'songs')), '榜单歌曲')
            except RequestFailure as failure:
                log(f'⚠️ 榜单读取未确认 · {failure}')
                continue
            for track in songs:
                if track.get('id') is not None:
                    tracks[str(track['id'])] = None
            if len(tracks) >= 300:
                break
        if not tracks:
            raise RequestFailure('站点未返回可提交的歌曲')
        selected = random.sample(list(tracks), min(300, len(tracks)))
        sent = 0
        for index, track in enumerate(selected, 1):
            begin = time.monotonic()
            try:
                self.require(self.gateway('/scrobble', id=track, sourceid='al', time=random.randint(60, 250)))
            except RequestFailure:
                status = '❌ 未确认'
            else:
                sent += 1
                status = '✅ 记录已接受'
            log(f'播放记录 {index}/{len(selected)} · {status} · {time.monotonic() - begin:.2f} 秒')
            time.sleep(0.15)
        return ('success' if sent == 300 else 'failure'), f'站点接受 {sent}/300 条记录'

    def level(self):
        result = self.require(self.gateway('/user/level'))
        level = confirmed_number(result, [('data', 'level')], '账号等级')
        plays = nested(result, ('data', 'nowPlayCount'), ('data', 'playCount'))
        return 'success', f'账号等级 Lv.{level} · 站点累计播放 {number(plays) if plays is not None else "未知"} 首'


class PhoneAccount(Account):
    """The former WYY task used the official account login and mobile sign-in only."""

    def __init__(self, index, credentials):
        super().__init__(index, '', '')
        self.phone, _, self.password = credentials.partition('|')
        self.phone = self.phone.strip()
        self.jar = CookieJar()
        self.opener = None

    def configured(self):
        return re.fullmatch(r'1[0-9]{10}', self.phone) and bool(self.password.strip())

    def official(self, route, fields):
        origin = 'https://music.163.com'
        try:
            data = weapi_encrypt(fields)
        except ImportError:
            raise RequestFailure('官方登录模式缺少依赖 pycryptodome') from None
        return http_json(origin + route, data, timeout=10, opener=self.opener, headers={
            'Origin': origin, 'Referer': origin + '/', 'User-Agent': 'Mozilla/5.0',
        })

    def login(self):
        self.opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPCookieProcessor(self.jar))
        result = self.require(self.official('/weapi/login/cellphone', {
            'phone': self.phone, 'countrycode': '86',
            'password': hashlib.md5(self.password.encode('utf-8')).hexdigest(), 'rememberLogin': 'true',
        }))
        uid = number(nested(result, ('profile', 'userId'), ('account', 'id')))
        if uid <= 0:
            raise RequestFailure('登录后未获得可核验的账号身份')
        if not any(cookie.name == 'MUSIC_U' and cookie.value for cookie in self.jar):
            raise RequestFailure('登录回执未建立有效会话')
        self.uid = str(uid)
        log(f'账号 {self.index} 官方身份：UID 尾号 {self.uid[-4:]}')
        return 'success', '登录状态已确认'

    def mobile_sign(self):
        csrf = next((cookie.value for cookie in self.jar if cookie.name == '__csrf'), '')
        result = self.official('/weapi/point/dailyTask', {'type': 0, 'csrf_token': csrf})
        if code(result) == -2:
            return 'alreadyComplete', '今日已签到'
        self.require(result)
        points = result.get('point')
        if type(points) is not int or not 0 <= points <= 100_000:
            raise RequestFailure('签到回执未提供有效经验值')
        return 'success', f'签到成功，经验 +{points}'


def qinglong_sender():
    try:
        from notify import send
    except Exception:
        pass
    else:
        if callable(send):
            yield send
    custom = os.getenv('QINGLONG_NOTIFY_DIR')
    paths = [Path(custom)] if custom else []
    paths.extend([Path('/ql/data/scripts'), Path('/ql/scripts')])
    for directory in paths:
        path = directory / 'notify.py'
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location('qinglong_notify', path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            if callable(getattr(module, 'send', None)):
                yield module.send
        except Exception:
            continue


def send_channel(name, callback):
    try:
        if callback():
            log(f'✅ {name} 已确认送达')
            return True
    except Exception:
        pass
    log(f'⚠️ {name} 未确认送达')
    return False


def notify(summary, dry, footer):
    if os.getenv('QINGLONG_NOTIFY', 'auto').strip().casefold() in DISABLED:
        return '已关闭'
    selection = os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    names = {'6509b5485be83574', 'ac91e814235a5576', 'a8a311f3f5aaa2e6', 'candidate.py',
             'netease_task.py', 'scripts/netease_task.py', '2066e906a13b0cdc', 'task_2066e906.py', 'scripts/task_2066e906.py'}
    if selection is not None and not any(fnmatch.fnmatchcase(name, pattern) for name in names
                                         for pattern in re.split(r'[,;\s]+', selection) if pattern):
        return '未列入通知名单'
    if dry:
        log('⏭️ 通知预演已生成，未发送')
        return '断网预演'
    body = '\n'.join([*summary_lines(summary), footer])
    delivered = False
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        for send in qinglong_sender():
            try:
                send(TITLE, body)
            except Exception:
                continue
            delivered = True
            break
    pushplus, sendkey, bark = (os.getenv(var, '').strip() for var in ('PUSHPLUS_TOKEN', 'SENDKEY', 'BARK_URL'))
    if not delivered and pushplus:
        delivered = send_channel('PushPlus', lambda: http_json('https://www.pushplus.plus/send',
                                 {'token': pushplus, 'title': TITLE, 'content': body}, as_json=True).get('code') == 200)
    if not delivered and sendkey:
        address = 'https://sctapi.ftqq.com/' + urllib.parse.quote(sendkey, safe='') + '.send'
        delivered = send_channel('Server酱', lambda: http_json(address, {'title': TITLE, 'desp': body}).get('code') == 0)
    if bark:
        send_channel('Bark', lambda: http_json(secure_url(bark), {'title': TITLE, 'body': body,
                     'group': '网易云打卡'}, as_json=True).get('code') in (0, 200))
    return '已发送' if delivered else '不可用或失败'


STATUS_LABELS = {'success': '✅ 成功', 'alreadyComplete': '☑️ 已完成',
                 'skipped': '⏭️ 跳过', 'failure': '❌ 失败'}


def count_lines(values):
    return [f'📋 总数 {sum(values.values())}', *(f'{text} {values[key]}' for key, text in STATUS_LABELS.items())]


def summary_lines(summary):
    rows = summary['accountResults']
    lines = ['📊 账号统计', *count_lines(summary['accountStatistics']),
             '📊 任务统计', *count_lines(summary['taskStatistics'])]
    for row in rows:
        lines.append(f'账号 {row["index"]} · {row["mode"]} · {row["elapsedSeconds"]:.3f} 秒')
        lines.extend(f'  {STATUS_LABELS[stage["status"]]} {stage["name"]} · {stage["message"]}' for stage in row['stages'])
    return lines


def main():
    started = time.monotonic()
    started_at = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    accounts = list(parse_accounts())
    if accounts:
        dry = all(row[2] for row in accounts)
    else:
        dry = os.getenv('NETEASE_DRY_RUN', '0') == '1'
    mode = 'dry-run' if dry else 'mixed' if any(row[2] for row in accounts) else 'live'
    labels = {'dry-run': '断网预演', 'mixed': '混合执行（按账号）', 'live': '正式执行'}
    log(f'🎵 {TITLE} · 开始时间 {started_at} · 运行模式 {labels[mode]} · 计划账号 {len(accounts)}')
    SECRETS[:] = [os.getenv(key, '').strip() for key in ('PUSHPLUS_TOKEN', 'SENDKEY', 'BARK_URL')]
    for kind, credential, _, _ in accounts:
        SECRETS.append(credential)
        if kind == 'cookie':
            SECRETS.extend(cookie_fields(credential).values())
        else:
            SECRETS.extend(credential.split('|', 1))
    results, seen_uids, seen_credentials = [], set(), set()
    base = ''
    configuration_error = not accounts
    if not accounts:
        log('❌ 请设置 NETEASE_COOKIE 或 NETEASE_PHONE_ACCOUNTS；兼容旧配置')
    if any(kind == 'cookie' and not preview for kind, _, preview, _ in accounts):
        try:
            base = secure_url(os.getenv('NETEASE_API_BASE', '').strip())
        except ValueError:
            configuration_error = True
            log('❌ Cookie 模式须设置可信的 NETEASE_API_BASE HTTPS 地址')
    account_totals = dict.fromkeys(STATUS_LABELS, 0)
    for index, (kind, credential, preview, legacy) in enumerate(accounts, 1):
        before = time.monotonic()
        profile_label = '手机号签到' if kind == 'phone' else 'Cookie 全能任务'
        log(f'════ 账号 {index}/{len(accounts)} 开始 · {profile_label} · {"断网预演" if preview else "正式"} ════')
        if kind == 'phone':
            account = PhoneAccount(index, credential)
            configured = account.configured()
            signature = (kind, account.phone)
            tasks = [('手机签到', account.mobile_sign)]
        else:
            account = Account(index, credential, base)
            fields = cookie_fields(credential)
            configured = fields.get('MUSIC_U') and (legacy or fields.get('__csrf')) and (preview or base)
            signature = (kind, fields.get('MUSIC_U'))
            tasks = [('手机签到', lambda: account.sign(0)), ('网页签到', lambda: account.sign(1)),
                     ('云贝签到', account.yunbei_sign), ('云贝连签奖励', account.yunbei_progress),
                     ('云贝奖励领取', account.yunbei_tasks), ('云贝余额', account.yunbei_balance),
                     ('黑胶乐签', account.vip_sign), ('VIP 每日奖励', account.vip_missions),
                     ('VIP 成长值', account.vip_growth), ('官方批量领取 VIP 成长值', account.vip_official_rewards),
                     ('VIP 成长值详情', account.vip_info),
                     ('模拟听歌', account.scrobble), ('等级查询', account.level)]
        ready = False
        reason = '前置验证未通过'
        if not configured:
            account.step('凭据检查', lambda: ('failure', '凭据格式或 API 配置不符合要求'))
            account.step('登录状态')
        elif signature in seen_credentials:
            reason = '同一凭据已列出'
            account.step('登录状态', reason=reason)
        elif preview:
            seen_credentials.add(signature)
            reason = 'DRY_RUN_OK：凭据格式通过，未发出网络请求'
            account.step('登录状态', reason=reason)
        else:
            seen_credentials.add(signature)
            def login():
                status, detail = account.login()
                if account.uid and account.uid in seen_uids:
                    return 'skipped', '同一网易云音乐账号已执行'
                if account.uid:
                    seen_uids.add(account.uid)
                return status, detail
            login_state = account.step('登录状态', login)
            ready = login_state == 'success'
            if login_state == 'skipped':
                reason = '同一网易云音乐账号已执行'
        for title, action in tasks:
            account.step(title, action if ready and not account.stop else None,
                         '服务保护已触发' if account.stop else reason)
        outcome = ('failure' if account.stats['failure'] else 'skipped' if not ready else
                   'alreadyComplete' if kind == 'phone' and account.stats['alreadyComplete'] else 'success')
        account_totals[outcome] += 1
        elapsed = round(time.monotonic() - before, 3)
        for line in count_lines(account.stats):
            log(line)
        log(f'════ 账号 {index} 结束 · {STATUS_LABELS[outcome]} · 耗时 {elapsed:.3f} 秒 ════')
        log(f'📊 账号进度 {index}/{len(accounts)} ({100 * index / len(accounts):.1f}%)')
        results.append({'index': index, **account.stats, 'elapsedSeconds': elapsed,
                        'mode': profile_label, 'status': outcome, 'stages': account.stages})
    failed = account_totals['failure']
    exit_code = int(configuration_error or failed > 0)
    status = ('configuration-error' if configuration_error else
              ('partial-failure' if failed < len(accounts) else 'failure') if failed else
              'dry-run' if dry else 'success')
    summary = {'task': TITLE, 'mode': mode, 'status': status, 'startTime': started_at,
               'accounts': len(accounts), 'succeeded': account_totals['success'] + account_totals['alreadyComplete'],
               'failed': failed, 'accountResults': results, 'accountStatistics': account_totals,
               'taskStatistics': {key: sum(row[key] for row in results) for key in STATUS_LABELS},
               'exitCode': exit_code}
    footer, _ = random_text(dry_run=dry or not accounts, timeout=3)
    summary['notification'] = notify(summary, dry, footer)
    summary['elapsedSeconds'] = round(time.monotonic() - started, 3)
    summary['finishTime'] = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    for line in summary_lines(summary):
        log(line)
    log(f'🏁 完成时间 {summary["finishTime"]} · 总耗时 {summary["elapsedSeconds"]:.3f} 秒 · {status} · 通知 {summary["notification"]}')
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
