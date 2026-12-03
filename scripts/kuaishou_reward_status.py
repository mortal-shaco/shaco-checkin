#!/usr/bin/env python3
# name: 快手奖励任务
# cron: 22 8,14,20 * * *
# qinglong-notification-tasks: 奖励状态查询
"""Read-only Kuaishou reward status for Qinglong.

name: 快手奖励任务
cron: 22 8,14,20 * * *
new Env('快手奖励任务')
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import builtins
import importlib.util
import json
import os
import re
import sys
import urllib.error
import urllib.request
import time
from datetime import datetime
from pathlib import Path

# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request


_QL_LOG_TITLE = '快手奖励任务'
_QL_LOG_MODE_VARS = ('KUAISHOU_DRY_RUN', 'KUAISHOU_COOKIE', 'QINGLONG_NOTIFY')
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

ENDPOINT = "https://api.kuaishouzt.com/rest/zt/appsupport/yoda/accelerate/info"
MAX_RESPONSE_BYTES = 1024 * 1024
FALSE_VALUES = {"0", "false", "no", "off"}
NOTIFY_TITLE = "快手奖励任务"
VISIBLE_KEYS = {
    "balance", "cash", "coin", "coins", "signed", "signStatus", "taskStatus",
    "todayCoin", "totalCash", "totalCoin", "userName",
}


def enabled(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def emit(event: str, **fields: object) -> None:
    print(json.dumps({"event": event, **fields}, ensure_ascii=False, separators=(",", ":")))


def notification_enabled() -> bool:
    return os.environ.get("QINGLONG_NOTIFY", "1").strip().lower() not in FALSE_VALUES


def load_notify_sender():
    try:
        from notify import send  # type: ignore

        return send
    except Exception:
        pass
    candidates: list[Path] = []
    custom_dir = os.environ.get("QINGLONG_NOTIFY_DIR", "").strip()
    if custom_dir:
        candidates.append(Path(custom_dir) / "notify.py")
    candidates.extend((Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")))
    for candidate in candidates:
        if not candidate.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("qinglong_kuaishou_notify", candidate)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                sender = getattr(module, "send", None)
                if callable(sender):
                    return sender
        except Exception:
            continue
    return None


def notify_summary(body: str, dry_run: bool) -> str:
    if not notification_enabled():
        return "⏭️ 已关闭"
    if dry_run:
        return "⏭️ 预演不推送"
    system_notify = getattr(getattr(builtins, "QLAPI", None), "systemNotify", None)
    if callable(system_notify):
        try:
            result = system_notify({"title": NOTIFY_TITLE, "content": body})
            if isinstance(result, dict) and result.get("code") == 200:
                return "✅ 青龙任务总结已推送"
        except Exception:
            pass
        _ql_log_print("青龙面板通知失败，请检查面板通知配置。", file=sys.stderr)
        return "⚠️ 推送失败"
    sender = load_notify_sender()
    if sender is None:
        _ql_log_print("未找到青龙 notify.py，已跳过任务总结推送", file=sys.stderr)
        return "⚠️ 未找到通知组件"
    try:
        sender(NOTIFY_TITLE, body)
        return "ℹ️ 已调用青龙通知组件"
    except Exception:
        _ql_log_print("青龙任务总结推送失败，不改变任务执行结果", file=sys.stderr)
        return "⚠️ 推送失败"


def log_banner(mode: str, total: int) -> None:
    _ql_log_print("🚀 快手奖励任务")
    _ql_log_print("═" * 62)
    _ql_log_print(f"运行模式  {mode}")
    _ql_log_print(f"账号数量  {total}")
    _ql_log_print(f"开始时间  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    _ql_log_print("═" * 62)


def timeline(message: str, branch: str = "◆") -> None:
    _ql_log_print(f"{datetime.now().strftime('%H:%M:%S')}  {branch} {message}")


def log_task_summary(
    total: int, failed: int, notification: str, started: float, mode: str,
    queries: dict[str, int], footer: str, status_override: str | None = None,
) -> None:
    elapsed = round(time.monotonic() - started, 1)
    status = status_override or ("dry_run" if mode == "dry-run" and not failed else ("success" if not failed else "partial_failure"))
    label = "配置失败" if status == "configuration_error" else ("预演通过" if status == "dry_run" else ("全部成功" if status == "success" else "部分失败"))
    payload = {
        "status": status, "mode": mode, "accounts_total": total,
        "accounts_success": total - failed, "accounts_failed": failed,
        "elapsed_seconds": elapsed, "notification": notification,
        "accountStatistics": {"total": total, "passed": queries["success"], "skipped": total - queries["success"] - failed,
                              "failed": failed},
        "taskStatistics": {"total": sum(queries.values()), **queries},
        "task_details": {"奖励状态查询": queries},
    }
    timeline("生成任务总结")
    timeline(f"通知状态：{notification}", "└─")
    _ql_log_print("\n" + "═" * 24 + " 任务统计 " + "═" * 24)
    _ql_log_print(f"最终状态  {label}")
    _ql_log_print(f"账号统计  总数 {total} │ 成功 {total - failed} │ 失败 {failed}")
    _ql_log_print(
        f"任务统计  总数 {total} │ 成功 {queries['success']} │ 已完成 {queries['already_complete']}"
        f" │ 跳过 {queries['skipped']} │ 失败 {queries['failed']}"
    )
    _ql_log_print(f"通知状态  {notification}")
    _ql_log_print(f"总耗时    {elapsed:.1f} 秒")
    _ql_log_print(f"完成时间  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    _ql_log_print("═" * 62)
    _ql_log_print("TASK_SUMMARY=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    print(footer, flush=True)


def accounts() -> list[str]:
    return list(dict.fromkeys(line.strip() for line in os.environ.get("KUAISHOU_COOKIE", "").splitlines() if line.strip()))


def validate_cookie(cookie: str) -> None:
    if "kuaishou.api_st=" not in cookie:
        raise ValueError("Cookie 缺少 kuaishou.api_st")


def visible_status(value: object) -> dict[str, object]:
    result: dict[str, object] = {}

    def visit(node: object) -> None:
        if isinstance(node, dict):
            for key, item in node.items():
                if key in VISIBLE_KEYS and isinstance(item, (str, int, float, bool, type(None))):
                    result.setdefault(key, item)
                elif isinstance(item, (dict, list)):
                    visit(item)
        elif isinstance(node, list):
            for item in node[:20]:
                visit(item)

    visit(value)
    return result


def format_reward_status(status: dict[str, object]) -> str:
    detail = []
    state_labels = {
        "signed": "签到标记", "signStatus": "签到状态", "taskStatus": "任务状态",
    }
    known_states = {
        "true": "是", "false": "否", "signed": "已签到", "unsigned": "未签到",
        "completed": "已完成", "pending": "待处理", "success": "成功", "failed": "失败",
        "已签到": "已签到", "未签到": "未签到", "已完成": "已完成", "未完成": "未完成",
        "进行中": "进行中", "待领取": "待领取", "已领取": "已领取",
        "成功": "成功", "失败": "失败",
    }
    for key, label in state_labels.items():
        value = status.get(key)
        if key == "signed" and type(value) is bool:
            state = "已签到" if value else "未签到"
        else:
            text = str(value).strip().lower()
            state = known_states.get(text)
            if state is None and re.fullmatch(r"-?[0-9]{1,3}", text):
                state = f"状态码 {text}"
        if state is not None:
            detail.append(f"{label} {state}")

    metric_labels = {
        "todayCoin": "今日金币", "totalCoin": "累计金币", "totalCash": "累计现金",
        "cash": "现金", "coin": "金币", "coins": "金币数", "balance": "余额",
    }
    for key, label in metric_labels.items():
        text = str(status.get(key)).strip()
        if re.fullmatch(r"-?[0-9]{1,16}(?:\.[0-9]{1,8})?", text):
            detail.append(f"{label} {text}")
    return "；".join(detail) or "接口未返回可展示的奖励状态"


class QueryStop(RuntimeError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, new_url):
        return None


def check_protection(value: object) -> None:
    if _ql_text_re.search(r"安全验证|人机验证|验证码|风控|限流|请求过多|请求频繁|操作频繁|captcha|too many requests",
                          str(value or ""), _ql_text_re.I):
        raise QueryStop("服务要求验证或限制后续查询")


def business_error(payload: object) -> str | None:
    if not isinstance(payload, dict):
        return None
    code = payload.get("result", payload.get("code"))
    message = payload.get("error_msg", payload.get("message"))
    if str(code) in {"403", "412", "418", "423", "429", "451", "503"}:
        raise QueryStop("服务返回验证或访问限制")
    check_protection(message)
    if code in (None, 0, 1, 200, "0", "1", "200", "success", "SUCCESS"):
        return None
    return "服务未确认奖励状态查询"


def query(cookie: str) -> dict[str, object]:
    request = urllib.request.Request(
        ENDPOINT,
        data=b"",
        method="POST",
        headers={
            "Cookie": cookie,
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "Kwai/12 Qinglong read-only status",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=20) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise RuntimeError("响应超过 1 MiB 限制")
    except urllib.error.HTTPError as error:
        if error.code in {403, 412, 418, 423, 429, 451, 503}:
            raise QueryStop(f"服务要求暂停查询（HTTP {error.code}）") from None
        raise RuntimeError(f"服务未返回有效查询结果（HTTP {error.code}）") from None
    text = raw.decode("utf-8", errors="replace")
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        check_protection(text)
        raise RuntimeError("服务没有返回预期的 JSON") from None
    error = business_error(payload)
    if error:
        raise RuntimeError(error)
    return visible_status(payload)


def main() -> int:
    started = time.monotonic()
    values = accounts()
    dry_run = enabled(os.environ.get("KUAISHOU_DRY_RUN"))
    mode = "dry-run" if dry_run else "live"
    queries = {"success": 0, "already_complete": 0, "skipped": 0, "failed": 0}
    log_banner("预演" if dry_run else "正式执行", len(values))
    if not values:
        emit("fatal", error="KUAISHOU_COOKIE 未配置；多账号必须每行一个")
        footer, _ = random_text(dry_run=True)
        notification = notify_summary(f"配置失败：KUAISHOU_COOKIE 未配置\n奖励状态查询：未执行\n{footer}", dry_run)
        log_task_summary(0, 0, notification, started, mode, queries, footer, "configuration_error")
        return 2
    failed = 0
    account_details = []
    service_stopped = False
    for index, cookie in enumerate(values, start=1):
        _ql_log_account_entry(values, index)
        account_started = time.monotonic()
        if service_stopped:
            queries["skipped"] += 1
            detail = "服务要求暂停后续账号查询"
            account_details.append(f"账号 {index:02d} · {detail}")
            timeline(f"⏭️ 账号 {index:02d} · {detail}")
            emit("account", account=index, ok=False, result="service-stopped")
            continue
        account_ok = False
        query_attempted = False
        detail = "参数校验失败，未查询"
        stage = 1
        tick = time.monotonic()
        print()
        timeline(f"账号 {index:02d} · 阶段 1/3 参数校验（{index}/{len(values)}）")
        try:
            validate_cookie(cookie)
            timeline(f"✅ 阶段 1 Cookie 必要字段完整（内容已隐藏） · 耗时 {time.monotonic() - tick:.3f} 秒", "└─")
            stage, tick = 2, time.monotonic()
            timeline(f"账号 {index:02d} · 阶段 2/3 查询奖励状态")
            if dry_run:
                detail = "预演检验了参数，未查询"
                timeline(f"⏭️ 阶段 2 预演模式，未发送网络请求 · 耗时 {time.monotonic() - tick:.3f} 秒", "└─")
                emit("account", account=index, ok=True, result="dry-run-no-network")
            else:
                query_attempted = True
                detail = "奖励状态查询失败"
                status = query(cookie)
                detail = f"查询成功；{format_reward_status(status)}"
                timeline(f"✅ 阶段 2 奖励状态读取成功 · 耗时 {time.monotonic() - tick:.3f} 秒", "└─")
                emit("account", account=index, ok=True, result="status-read", status=status)
            account_ok = True
        except (ValueError, RuntimeError, urllib.error.URLError, TimeoutError) as error:
            failed += 1
            service_stopped |= isinstance(error, QueryStop)
            safe_detail = str(error) if isinstance(error, (ValueError, RuntimeError)) else "查询未完成"
            if cookie in safe_detail:
                safe_detail = "查询未完成，详情已隐藏"
            timeline(f"❌ 账号 {index:02d} · 阶段 {stage} 查询失败：{safe_detail} · 耗时 {time.monotonic() - tick:.3f} 秒", "└─")
            emit("account", account=index, ok=False, error=safe_detail)
        tick = time.monotonic()
        timeline(f"账号 {index:02d} · 阶段 3/3 生成账号结果")
        timeline(f"📊 阶段 3 已记录当前账号状态 · 耗时 {time.monotonic() - tick:.3f} 秒", "└─")
        query_result = ("success" if account_ok else "failed") if query_attempted else "skipped"
        queries[query_result] += 1
        account_details.append(f"账号 {index:02d} · {detail}")
        timeline(f"账号 {index:02d}：{'✓ 成功' if account_ok else '✗ 失败'}")
        timeline(
            f"总任务 1 │ 成功 {int(query_result == 'success')} │ 已完成 0 "
            f"│ 跳过 {int(query_result == 'skipped')} │ 失败 {int(query_result == 'failed')} "
            f"│ 用时 {time.monotonic() - account_started:.1f} 秒", "└─",
        )
    emit("summary", mode=mode, total=len(values), failed=failed)
    body = "\n".join([
        f"模式：{mode}；账号：{len(values)}；成功：{len(values) - failed}；失败：{failed}",
        f"奖励状态查询：成功 {queries['success']}，未查询 {queries['skipped']}，失败 {queries['failed']}",
        *account_details,
    ])
    footer, _ = random_text(dry_run=dry_run or service_stopped, timeout=3.0)
    notification = notify_summary(f"{body}\n{footer}", dry_run)
    log_task_summary(len(values), failed, notification, started, mode, queries, footer)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
