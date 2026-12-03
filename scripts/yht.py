#!/usr/bin/env python3
# name: 益禾堂手机点单
# cron: 27 2 * * *
# SPDX-License-Identifier: MIT
"""独立维护。使用本人正常登录的益禾堂小程序会话查询活动和自愿签到。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

from datetime import datetime
import fnmatch
from importlib.util import find_spec
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request


_QL_LOG_TITLE = '益禾堂手机点单'
_QL_LOG_MODE_VARS = ('YHT_DRY_RUN',)
_QL_LOG_SCHEMA = (('stages',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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

NAME='益禾堂手机点单'
APP='wx4080846d0cec2fd5'
ORIGIN='https://webapi.qmai.cn/web/'
TRUE,FALSE={'1','true','yes','on'},{'0','false','no','off'}
COUNTS=('total','success','alreadyComplete','skipped','failed')


class TaskError(Exception):
    pass


class ServiceStop(TaskError):
    pass


class BlockRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ServiceStop('接口要求跳转，请从本人益禾堂小程序登录')


def log(message):
    _ql_log_print(f'[{datetime.now():%H:%M:%S}] {message}',flush=True)


def stamp():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def flag(key):
    value=os.getenv(key,'0').strip().lower()
    if value not in TRUE | FALSE:
        raise TaskError(f'{key} 开关值无效')
    return value in TRUE


def load():
    tokens=list(dict.fromkeys(row.strip() for row in os.getenv('Yht_token','').splitlines() if row.strip()))
    if not tokens:
        raise TaskError('请配置本人益禾堂小程序的 Yht_token')
    plant=os.getenv('YHT_PLANT_ACTIVITY_ID','1025694534292430849').strip()
    sign=os.getenv('YHT_SIGN_ACTIVITY_ID','992065397145317377').strip()
    if not all(re.fullmatch(r'[0-9]{1,24}',item) for item in (plant,sign)):
        raise TaskError('活动编号须为原小程序显示的数字标识')
    try:
        timeout=float(os.getenv('YHT_TIMEOUT','15'))
    except ValueError:
        raise TaskError('YHT_TIMEOUT 需要有效秒数') from None
    if not 1<=timeout<=60:
        raise TaskError('YHT_TIMEOUT 范围 1 至 60 秒')
    return tokens,plant,sign,flag('YHT_SIGN'),flag('YHT_HELP'),timeout


def guard(code,message=''):
    if str(code) in {'401','403','429'} or re.search(
        r'验证码|安全验证|验证失败|(?:请求|访问|操作)(?:过于)?频繁|风控|限流|未登录|请(?:先)?登录|会话失效|captcha|challenge|rate[ _-]?limit|too many requests',
        message,re.I,
    ):
        raise ServiceStop('服务要求重新登录、验证或暂停访问，请在本人益禾堂小程序确认')


def count(value):
    return type(value) in (int,float) and 0<=value<10**20 and math.isfinite(value)


def today_checked(response):
    message=response.get('message') or response.get('msg')
    return isinstance(message,str) and re.fullmatch(r'(?:今天|今日)?(?:已|已经)签到(?:过)?[！!。]*',message.strip()) is not None


class Member:
    def __init__(self,token,timeout):
        self.token=token
        self.timeout=timeout
        self.transport=build_opener(BlockRedirect())

    def invoke(self,route,params,*,query=False,activity=False):
        address=ORIGIN+route
        headers={'Accept':'application/json','qm-from':'wechat','qm-from-type':'catering',
                 'qm-user-token':self.token,'Referer':f'https://servicewechat.com/{APP}/327/page-frame.html'}
        if query:
            address+='?'+urlencode(params)
            body=None
        else:
            headers['Content-Type']='application/json'
            body=json.dumps(params,separators=(',',':')).encode()
        request=Request(address,data=body,headers=headers)
        try:
            with self.transport.open(request,timeout=self.timeout) as reply:
                guard(reply.status)
                if reply.status!=200:
                    raise TaskError(f'接口 HTTP {reply.status}')
                raw=reply.read(1_048_577)
        except HTTPError as error:
            guard(error.code)
            raise TaskError(f'接口 HTTP {error.code}，未确认业务') from None
        except (URLError,OSError):
            raise TaskError('连接失败或超时，未确认业务') from None
        if len(raw)>1_048_576:
            raise TaskError('响应超过安全上限')
        if raw.lstrip().startswith(b'<'):
            raise ServiceStop('接口返回网页，请在益禾堂小程序检查会话和验证')
        try:
            response=json.loads(raw)
        except (ValueError,UnicodeError,RecursionError):
            guard(None,raw[:180].decode(errors='replace'))
            raise TaskError('接口未返回可解析的 JSON') from None
        if not isinstance(response,dict):
            raise TaskError('业务回执缺少可核对的对象格式')
        for item in (response,response.get('data')):
            if isinstance(item,dict):
                guard(item.get('code'),str(item.get('message') or item.get('msg') or ''))
                if item.get('requires_verification') is True:
                    raise ServiceStop('服务要求验证，请使用本人益禾堂小程序')
        if route.endswith('takePartInSign') and today_checked(response):
            return 'alreadyComplete',None
        valid=(type(response.get('code')) is int and response['code']==0 and response.get('status') is not False
               if activity else response.get('status') is True)
        if not valid:
            raise TaskError('服务没有明确确认业务成功，请在益禾堂核对')
        return 'success',response.get('data')

    def profile(self):
        _,user=self.invoke('catering/crm/personal-info',{'appid':APP},query=True)
        if not isinstance(user,dict):
            raise TaskError('未取得可确认的本人资料回执')
        name=next((user[field].strip() for field in ('name','nickname','displayName','username')
                   if isinstance(user.get(field),str) and user[field].strip()),'')
        identity=name[0]+'***' if name and name[0].isalpha() and self.token not in name else '本人会话已确认'
        return 'success',identity

    def activity(self, ident):
        _, item=self.invoke('cmk-center/nurture/activityInfo',{'activityId':ident,'appid':APP},activity=True)
        if not isinstance(item,dict) or not isinstance(item.get('activityTitle'),str) or not item['activityTitle'].strip():
            raise TaskError('活动回执缺少当前种植项目')
        return 'success','已读取本人小程序显示的种植活动'

    def progress(self, ident):
        _, value=self.invoke('cmk-center/nurture/stageInfo',{'activityId':ident,'appid':APP})
        labels={'level':'当前等级','upgradeThreshold':'下一阶段目标','nutrientUsed':'已记录营养值'}
        if not isinstance(value,dict) or not all(count(value.get(key)) for key in labels):
            raise TaskError('未取得可核对的种植阶段及进度')
        return 'success','，'.join(f'{label} {value[key]}' for key,label in labels.items())

    def sign(self, ident):
        state,result=self.invoke('cmk-center/sign/takePartInSign',{'activityId':ident,'appid':APP})
        if state=='alreadyComplete':
            return state,'今日已签到'
        awards=result.get('rewardDetailList') if isinstance(result,dict) else None
        if not isinstance(awards,list) or not awards or not all(
            isinstance(item,dict) and isinstance(item.get('rewardName'),str) and count(item.get('sendNum'))
            and item['sendNum']>0 for item in awards
        ):
            raise TaskError('签到未取得明确奖励回执，请在小程序人工核对')
        return 'success',f'签到回执已确认，记录 {len(awards)} 项奖励'


def run_account(index, token, plant, sign, sign_enabled, help_enabled, timeout, dry):
    began=time.monotonic()
    counts=dict.fromkeys(COUNTS,0)
    valid=re.fullmatch(r'[!-~]+',token) is not None and not any(char in token for char in '#&@')
    member=Member(token,timeout) if valid and not dry else None
    stopped=False
    allowed=False
    existing=False
    manual_count=0
    log(f'👤 账号 {index} 开始')

    def manual(message):
        nonlocal manual_count
        manual_count+=1
        return 'skipped',message

    stages=[
        ('登录会话',lambda: member.profile(),True),
        ('每日签到',lambda: member.sign(sign),sign_enabled),
        ('种植活动',lambda: member.activity(plant),True),
        ('种植进度',lambda: member.progress(plant),True),
        ('种植与奖励提醒',lambda: manual('请在小程序核对并办理种植、施肥及领取'),True),
        ('互助提醒',lambda: manual('请在小程序按活动规则完成本人授权互助'),help_enabled),
    ]
    counts['total']=len(stages)
    for step,(name,perform,enabled) in enumerate(stages,1):
        started=time.monotonic()
        prefix=f'账号 {index} · 阶段 {step}/{len(stages)} {name}'
        log(f'🔹 {prefix} 开始')
        try:
            if not valid and step==1:
                raise TaskError('Yht_token 格式无效')
            if stopped or (step>1 and not allowed and not dry):
                state,message='skipped','本账号未获登录确认或服务要求停止'
            elif not enabled or dry:
                state,message='skipped','断网预演' if dry else '旧可选动作未开启'
            elif step==4 and not existing:
                state,message='skipped','未取得当前活动回执，请在小程序核对'
            else:
                state,message=perform()
                if step==1:
                    allowed=state=='success'
                elif step==3:
                    existing=state=='success'
        except ServiceStop as error:
            stopped=True
            state,message='failed',str(error)
        except TaskError as error:
            state,message='failed',str(error)
        counts[state]+=1
        icon={'success':'✅','alreadyComplete':'☑️','skipped':'⏭️','failed':'❌'}[state]
        log(f'{icon} {prefix} {message}，耗时 {time.monotonic()-started:.2f} 秒')
    elapsed=round(time.monotonic()-began,2)
    log(f'账号 {index} 统计：总任务 {counts["total"]}，成功 {counts["success"]}，已完成 {counts["alreadyComplete"]}，'
        f'跳过 {counts["skipped"]}，失败 {counts["failed"]}，耗时 {elapsed:.2f} 秒')
    return dict(account=index,**counts,elapsedSeconds=elapsed),stopped,manual_count


def send_notice(body, dry):
    switch=os.getenv('QINGLONG_NOTIFY','').strip().lower()
    configured=os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    names=('e4af0e04fafedbd8','yht.py','scripts/yht.py','candidate.py',Path(__file__).name)
    selected=any(fnmatch.fnmatchcase(name,pattern) for name in names for pattern in re.split(r'[;,\s]+',configured or ''))
    if switch in FALSE or switch in ('','auto') and configured is not None and not selected:
        return '未选择通知'
    if dry:
        return '预演已模拟通知'
    paths=[Path(p) for p in (os.getenv('QINGLONG_NOTIFY_DIR'),'/ql/data/scripts','/ql/scripts') if p]
    py=[folder/'notify.py' for folder in paths]
    spec=find_spec('notify')
    if spec and spec.origin and Path(spec.origin).is_file():
        py.insert(0,Path(spec.origin))
    script=next((path for path in py if path.is_file()),None)
    if script:
        code=('from pathlib import Path; import runpy, sys; p=Path(sys.argv[1]); '
              'sys.path.insert(0, str(p.parent)); runpy.run_path(str(p))["send"](sys.argv[2], sys.argv[3])')
        command=[sys.executable,'-c',code,str(script.resolve()),TITLE,body]
    else:
        script=next((folder/'sendNotify.js' for folder in paths if (folder/'sendNotify.js').is_file()),None)
        if not script:
            return '通知模块不可用'
        code=('Promise.resolve().then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3]))'
              '.catch(() => {process.exitCode=1})')
        command=['node','-e',code,str(script.resolve()),TITLE,body]
    try:
        result=subprocess.run(command,timeout=20,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except (OSError,subprocess.TimeoutExpired):
        return '通知发送失败'
    return '已发送' if result.returncode==0 else '通知发送失败'


def main():
    started=stamp()
    begin=time.monotonic()
    dry=os.getenv('YHT_DRY_RUN','0').strip().lower() in TRUE
    log(f'🧋 {NAME} 开始时间 {started}，运行模式 {"断网预演" if dry else "正常会话"}')
    tokens,results=[],[]
    configuration_error=stopped=False
    skipped=manual=manual_accounts=0
    try:
        dry=flag('YHT_DRY_RUN')
        tokens,plant,sign,sign_enabled,help_enabled,timeout=load()
    except TaskError as error:
        configuration_error=True
        log(f'❌ 配置错误：{error}')
    else:
        for index,token in enumerate(tokens,1):
            _ql_log_account_entry(tokens, index)
            if stopped:
                skipped+=1
                log(f'⏭️ 账号 {index} 服务已触发验证或限流，停止后续请求')
                continue
            result,stopped,current_manual=run_account(index,token,plant,sign,sign_enabled,help_enabled,timeout,dry)
            results.append(result)
            manual+=current_manual
            manual_accounts+=bool(current_manual and not result['failed'])
    stats={key:sum(item[key] for item in results) for key in COUNTS}
    failed=sum(bool(item['failed']) for item in results)
    valid=len(results)-failed
    success=0 if dry else valid-manual_accounts
    status=('configuration-error' if configuration_error else 'partial-failure' if failed and success else
            'failure' if failed else 'dry-run' if dry else 'manual-action-required' if manual else 'success')
    code=2 if configuration_error else int(bool(failed or manual))
    body=(f'状态 {status}\n账号 {len(tokens)}，成功 {success}，失败 {failed}，预演 {valid if dry else 0}，跳过 {skipped}，待小程序 {manual_accounts}\n'
          f'任务 {stats["total"]}，成功 {stats["success"]}，已完成 {stats["alreadyComplete"]}，跳过 {stats["skipped"]}，失败 {stats["failed"]}，人工待办 {manual}')
    footer,_=random_text(dry_run=dry or stopped)
    try:
        delivery=send_notice(f'{body}\n{footer}',dry)
    except (OSError,ValueError,RuntimeError):
        delivery='通知发送失败'
    finished=stamp()
    elapsed=round(time.monotonic()-begin,3)
    for line in body.splitlines():
        log(line)
    log(f'⏱️ 完成时间 {finished}，总耗时 {elapsed:.2f} 秒，最终状态 {status}，通知 {delivery}')
    summary=dict(task=NAME,status=status,mode='dry-run' if dry else 'live',accounts=len(tokens),success=success,
        failed=failed,skippedAccounts=skipped,dryRunAccounts=valid if dry else 0,manualActions=manual,manualAccounts=manual_accounts,
        stages=stats,accountResults=results,startTime=started,finishTime=finished,elapsedSeconds=elapsed,
        notification=delivery,exitCode=code)
    _ql_log_print('TASK_SUMMARY='+json.dumps(summary,ensure_ascii=False,separators=(',',':')))
    print(footer)
    return code


if __name__=='__main__':
    sys.exit(main())
