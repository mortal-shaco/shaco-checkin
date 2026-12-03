#!/usr/bin/env python3
# name: 小米VIP会员签到
# cron: 29 8 * * *
# SPDX-License-Identifier: MIT
"""聚合小米 VIP 网页签到与微信小程序成长值功能。

当前时刻按青龙面板时区。原 VIP 08:29 继续运行本脚本默认模式。
原小程序 01:25 运行 python3 scripts/xiaomi_sign.py --community。
接口事实以两个线上入口及锁定的上游请求字段为依据。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import argparse
import fnmatch
import json
import os
from pathlib import Path
import re
import shutil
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


_QL_LOG_TITLE = '小米VIP会员签到'
_QL_LOG_MODE_VARS = ('XIAOMI_DRY_RUN',)
_QL_LOG_SCHEMA = (('taskStatistics', 'tasks'), ('accountStatistics',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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

ORIGIN = "https://api.vip.miui.com"
VIP = "/mtop/planet/vip/user/checkinV2"
PROFILE = "/mtop/planet/lite/userinfo"
WECHAT_CHECKIN = "/mtop/planet/vip/member/addCommunityGrowUpPointByActionV2"
POINTS = "/mtop/planet/wechat/growup/points/detail"
VIP_SELECTOR = "201d530a0f4973ba"
COMMUNITY_SELECTOR = "8b06f8c5b53252cf"
TITLES = {"vip": "小米VIP会员签到", "community": "小米社区-小程序"}
ICONS = {"success": "✅ 成功", "alreadyComplete": "☑️ 已完成", "skipped": "⏭️ 跳过", "failure": "❌ 失败"}
CREDENTIALS = ("XIAOMI_ACCOUNTS", "XIAOMI_VIP_COOKIE", "MIUI_VIP_COOKIE", "XIAOMI_COOKIE", "XIAOMI_COMM_COOKIE")


class TaskError(RuntimeError):
    pass


class StopAccount(TaskError):
    pass


class RedirectsDisabled(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def log(message):
    _ql_log_print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def read_accounts(mode):
    canonical = os.getenv("XIAOMI_ACCOUNTS", "")
    older = CREDENTIALS[1:4] if mode == "vip" else CREDENTIALS[4:]
    fallback = next((os.environ[name] for name in older if os.getenv(name, "").strip()), "")
    sources = ((canonical, True), (fallback, False))
    entries = []
    for raw, modern in sources:
        for line in raw.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if modern:
                try:
                    item = json.loads(line)
                    if not isinstance(item, dict):
                        raise ValueError
                    modes = item.get("modes")
                    if not isinstance(modes, list) or not modes or any(name not in TITLES for name in modes):
                        raise ValueError
                except (ValueError, TypeError, RecursionError):
                    entries.append(TaskError("XIAOMI_ACCOUNTS 每行须提供 JSON 对象及 modes 列表"))
                    continue
                if mode in modes:
                    token = item.get("token", "") if mode == "vip" else ""
                    entries.append((item.get("cookie"), token))
            elif mode == "vip":
                cookie, _, token = line.partition("|")
                entries.append((cookie.strip(), token.strip()))
            else:
                entries.append((line, ""))
    return entries


def validate_account(entry, mode):
    if isinstance(entry, TaskError):
        raise entry
    cookie, token = entry
    for value in (cookie, token):
        if not isinstance(value, str) or any(not 32 <= ord(char) <= 255 or ord(char) == 127 for char in value):
            raise TaskError("凭据为空或含非法请求头字符")
    fields = {name.strip(): value.strip() for field in cookie.split(";")
              for name, separator, value in [field.partition("=")] if separator and name.strip()}
    if not fields.get("miui_vip_ph"):
        raise TaskError("Cookie 缺少 miui_vip_ph，请重新登录并复制完整请求头")
    if mode == "community" and not fields.get("serviceToken"):
        raise TaskError("小程序 Cookie 缺少 serviceToken，请重新登录")
    if mode == "vip" and len(token) < 8:
        raise TaskError("VIP 签到 token 缺失或过短")
    return cookie, token, fields


def request(path, cookie, mode, timeout, *, params=None, form=None):
    headers = {"Accept": "application/json, text/plain, */*", "Cookie": cookie, "Accept-Language": "zh-CN"}
    if mode == "vip":
        headers.update({
            "Origin": "https://web.vip.miui.com", "Referer": "https://web.vip.miui.com/",
            "X-Requested-With": "com.xiaomi.vipaccount",
            "User-Agent": "Mozilla/5.0 (Linux; Android 13) Mobile XiaoMi/HybridView/ app/vipaccount/dev.250321",
        })
    else:
        headers.update({
            "Origin": "https://servicewechat.com", "Referer": "https://servicewechat.com/wx240a4a764023c444/3/page-frame.html",
            "User-Agent": "Mozilla/5.0 MicroMessenger/8.0", "xweb_xhr": "1",
        })
    location = ORIGIN + path
    if params:
        location += "?" + urlencode(params)
    if form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = Request(location, headers=headers, method="GET" if form is None else "POST",
                  data=None if form is None else urlencode(form).encode())
    try:
        with build_opener(RedirectsDisabled()).open(req, timeout=timeout) as response:
            if mode == "community" and response.getcode() != 200:
                raise TaskError(f"接口返回 HTTP {response.getcode()}")
            body = response.read(262145)
    except HTTPError as error:
        status = error.code
        error.close()
        if status == 429:
            raise StopAccount("请求遇到限流，停止本账号剩余步骤") from None
        if status in (401, 403):
            raise StopAccount("登录凭据失效或需要验证，请从官方入口处理") from None
        raise TaskError(f"接口返回 HTTP {status}") from None
    except (URLError, OSError, ValueError):
        raise TaskError("连接或读取接口失败") from None
    if len(body) > 262144:
        raise TaskError("接口响应过大")
    try:
        payload = json.loads(body)
    except (ValueError, UnicodeError, RecursionError):
        raise TaskError("接口响应不是有效 JSON") from None
    if not isinstance(payload, dict):
        raise TaskError("接口响应结构无效")
    message = next((payload[key] for key in ("message", "msg", "errorMsg", "error_msg")
                    if isinstance(payload.get(key), str)), "")
    code = payload.get("status")
    if code == 429 or re.search(r"限流|频繁|人机验证|风控|captcha|rate.?limit|verification required", message, re.I):
        raise StopAccount("服务要求验证或限制请求频率，停止本账号剩余步骤")
    if code in (401, 403) or re.search(r"未登录|登录失效|登录过期|重新登录|unauthorized", message, re.I):
        raise StopAccount("登录凭据失效或需要验证，请从官方入口处理")
    if type(code) is int and code == 200:
        return payload.get("entity"), False
    if path == VIP and re.search(r"今日已签到|已签到|已经签到|already checked", message, re.I):
        return None, True
    if type(code) is int and abs(code) <= 999999:
        raise TaskError(f"接口业务状态未确认成功（{code}）")
    raise TaskError("接口未返回可确认的成功状态")


def mask_identity(entity, fields):
    if not isinstance(entity, dict):
        return ""
    for name in ("displayName", "nickname", "username", "userId"):
        value = entity.get(name)
        if type(value) not in (str, int):
            continue
        text = str(value).strip()
        if not text or text in fields.values() or not all(char.isprintable() for char in text):
            continue
        return text[0] + "***" + text[-1] if len(text) > 3 else "***"
    return ""


def run_membership(cookie, token, fields, timeout):
    ph = fields["miui_vip_ph"]
    entity, already = request(VIP, cookie, "vip", timeout, params={
        "ref": "vipAccountShortcut", "pathname": "/mio/checkIn", "version": "dev.250321",
        "miui_version": "V14.0.27.0.TMRCNXM", "android_version": "13", "oaid": "", "device": "generic",
        "restrict_imei": "", "miui_big_version": "V130", "model": "Redmi Note 12 Turbo",
        "androidVersion": "13", "miuiBigVersion": "V130", "miui_vip_ph": ph,
    }, form={"token": token, "miui_vip_ph": ph})
    identity = mask_identity(entity, fields)
    detail = "今日已签到" if already else "签到回执成功"
    if identity:
        detail += f" · 官方账号 {identity}"
    return ("alreadyComplete" if already else "success"), detail


def run_profile(cookie, fields, timeout):
    entity, _ = request(PROFILE, cookie, "community", timeout)
    if not isinstance(entity, dict):
        raise TaskError("小程序账号回执无效，跳过签到")
    identity = mask_identity(entity, fields)
    return "success", f"官方账号 {identity}" if identity else "身份已确认"


def run_community_checkin(cookie, fields, timeout):
    entity, _ = request(WECHAT_CHECKIN, cookie, "community", timeout,
                        params={"miui_vip_ph": fields["miui_vip_ph"]}, form={"action": "WECHAT_CHECKIN_TASK"})
    score = entity.get("score") if isinstance(entity, dict) else None
    if type(score) not in (str, int, float) or not re.fullmatch(r"\d{1,12}(?:\.\d{1,8})?", str(score)):
        raise TaskError("签到回执缺少有效成长值，停止并待核实")
    return "success", f"签到成长值 +{score}"


def run_points(cookie, timeout):
    items, _ = request(POINTS, cookie, "community", timeout)
    if not isinstance(items, list) or any(not isinstance(item, dict) or not isinstance(item.get("jumpText"), str) for item in items):
        raise TaskError("成长值响应结构异常")
    totals = [re.search(r"\d{1,12}", re.sub(r"\D", "", item["jumpText"])) for item in items]
    total = sum(int(match[0]) for match in totals if match)
    return "success", f"当前成长值 {total}"


def run_account(index, entry, mode, timeout, dry, seen):
    stages = ["校验账号参数", "提交 VIP 签到"] if mode == "vip" else ["校验账号参数", "查询登录身份", "提交小程序签到", "查询成长值"]
    started = time.monotonic()
    record = dict.fromkeys(ICONS, 0)
    log(f"╭─ 👤 账号 {index}")
    failures = []
    duplicate = False
    authenticated = False
    for number, name in enumerate(stages, 1):
        begin = time.monotonic()
        stop = False
        log(f"▶️ 账号 {index} · 阶段 {number}/{len(stages)} · {name}")
        try:
            if number == 1:
                cookie, token, fields = validate_account(entry, mode)
                identity = fields["miui_vip_ph"]
                duplicate = identity in seen
                seen.add(identity)
                state, detail = "success", "参数有效"
            elif duplicate or dry:
                state, detail = "skipped", "同一会话重复配置" if duplicate else "断网预演"
            elif mode == "vip":
                state, detail = run_membership(cookie, token, fields, timeout)
            elif number == 2:
                state, detail = run_profile(cookie, fields, timeout)
                authenticated = True
            elif number == 3:
                if authenticated:
                    state, detail = run_community_checkin(cookie, fields, timeout)
                else:
                    state, detail = "skipped", "未确认登录"
            else:
                state, detail = run_points(cookie, timeout)
        except TaskError as error:
            state, detail = "failure", str(error)
            failures.append(detail)
            stop = number == 1 or isinstance(error, StopAccount)
        record[state] += 1
        log(f"{ICONS[state]} · {name} · {detail} · {time.monotonic() - begin:.2f} 秒 · "
            f"进度 {number}/{len(stages)} ({number * 100 // len(stages)}%)")
        if stop:
            break
        if mode == "community" and not dry and not duplicate and 1 < number < len(stages):
            time.sleep(1.2)
    count_line = "；".join(f"{icon} {record[key]}" for key, icon in ICONS.items())
    result = f"账号 {index} · {count_line}" + (" · " + "；".join(failures) if failures else "")
    log(f"╰─ {result} · 耗时 {time.monotonic() - started:.2f} 秒")
    return record, result, duplicate


PY_NOTIFY = """
import importlib.util
import sys
target, title, body = sys.argv[1:]
spec = importlib.util.spec_from_file_location("notify", target)
module = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(__import__("pathlib").Path(target).parent))
spec.loader.exec_module(module)
send = getattr(module, "send", None)
sys.exit(0 if callable(send) and send(title, body) is not False else 1)
"""
JS_NOTIFY = """
const [target,title,body]=process.argv.slice(1);
Promise.resolve().then(()=>require(target).sendNotify(title,body))
  .then(value=>process.exit(value===false?1:0),()=>process.exit(1));
"""


def notify(mode, body, dry):
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in {"0", "false", "off", "no"}:
        return "disabled"
    if switch not in {"1", "true", "on", "yes"}:
        aliases = ("xiaomi_sign.py", "scripts/xiaomi_sign.py", VIP_SELECTOR, TITLES[mode])
        if mode == "community":
            aliases += (COMMUNITY_SELECTOR, "sudojia_xiaomi_community.js", "scripts/sudojia_xiaomi_community.js")
        selectors = re.split(r"[,;\s]+", os.getenv("QINGLONG_NOTIFY_SCRIPTS", ""))
        if not any(fnmatch.fnmatchcase(alias, selector) for alias in aliases for selector in selectors if selector):
            return "disabled"
    if dry:
        return "dry-run"
    directory = os.getenv("QINGLONG_NOTIFY_DIR", "")
    paths = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if directory:
        paths.insert(0, Path(directory))
    node = shutil.which("node")
    adapters = [("notify.py", sys.executable, PY_NOTIFY), ("sendNotify.js", node, JS_NOTIFY)]
    for folder in paths:
        for filename, executable, source in adapters:
            if not executable or not (folder / filename).is_file():
                continue
            target = (folder / filename).resolve()
            env = {name: value for name, value in os.environ.items() if name not in CREDENTIALS}
            try:
                process = subprocess.run(
                    [executable, "-c" if filename.endswith(".py") else "-e", source, str(target), TITLES[mode], body],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    env=env, timeout=15, check=False,
                )
                if process.returncode == 0:
                    return "sent"
            except (OSError, subprocess.TimeoutExpired):
                continue
    return "unavailable-or-failed"


def main():
    parser = argparse.ArgumentParser(description="小米 VIP 与小程序签到")
    parser.add_argument("--community", action="store_true", help="运行原微信小程序 01:25 定时任务")
    args = parser.parse_args()
    mode = "community" if args.community else "vip"
    startup = time.monotonic()
    start = time.strftime("%Y-%m-%d %H:%M:%S")
    flags = {os.getenv("XIAOMI_DRY_RUN", "").strip().lower(), os.getenv(
        "XIAOMI_COMM_DRY_RUN" if args.community else "XIAOMI_VIP_DRY_RUN", "",
    ).strip().lower()}
    true = {"1", "true", "yes", "on"}
    dry = bool(flags & true)
    log(f"🎯 {TITLES[mode]}")
    log(f"🕒 开始时间 {start} · 运行模式 {'断网预演' if dry else '正式执行'}")
    results = []
    accounts = []
    details = []
    config_error = ""
    try:
        if flags - true - {"", "0", "false", "no", "off"}:
            raise TaskError("断网预演开关须为 1 或 0")
        config_timeout = os.getenv("XIAOMI_TIMEOUT") or (os.getenv("XIAOMI_VIP_TIMEOUT", "20") if mode == "vip" else "15")
        try:
            timeout = float(config_timeout)
            if not 5 <= timeout <= 120:
                raise ValueError
        except ValueError:
            raise TaskError("超时须为 5 至 120 秒") from None
        accounts = read_accounts(mode)
        if not accounts:
            raise TaskError("本模式缺少可用账号，请设置 XIAOMI_ACCOUNTS 或原账号配置")
    except TaskError as error:
        config_error = str(error)

    if config_error:
        log(f"❌ 配置错误 · {config_error}")
        details.append(config_error)
    else:
        seen = set()
        for index, account in enumerate(accounts, 1):
            _ql_log_account_entry(accounts, index)
            record, line, duplicate = run_account(index, account, mode, timeout, dry, seen)
            details.append(line)
            if not duplicate:
                results.append({"account": index, **record})
            if not dry and not duplicate and index < len(accounts):
                time.sleep(2.2)

    totals = {key: sum(row[key] for row in results) for key in ICONS}
    failed = sum(row["failure"] > 0 for row in results)
    total = len(results)
    passed = total - failed if not dry else 0
    already = sum(row["alreadyComplete"] > 0 for row in results)
    already_accounts = sum(row["alreadyComplete"] > 0 and not row["failure"] for row in results)
    if config_error:
        state, exit_code = "configuration-error", 1
    elif failed == total:
        state, exit_code = "failure", 1
    elif failed:
        state, exit_code = "partial-failure", 1
    elif dry:
        state, exit_code = "dry-run", 0
    else:
        state, exit_code = "success", 0
    footer, _ = random_text(dry_run=dry or bool(config_error), timeout=3.0)
    summary = [
        f"📋 账号统计：总数 {total} · 成功 {passed - already_accounts} · 已完成 {already_accounts}"
        f" · 失败 {failed} · 预演 {total - failed if dry else 0} · 状态 {state}",
        f"📋 任务统计：总数 {sum(totals.values())} · ✅ 成功 {0 if dry else totals['success']}"
        f" · ☑️ 已完成 {totals['alreadyComplete']} · ⏭️ 跳过 {totals['skipped']}"
        f" · ❌ 失败 {totals['failure']}" + (f" · 预演校验 {totals['success']}" if dry else ""),
        *details,
    ]
    notification = notify(mode, "\n".join([*summary, footer]), dry)
    for line in summary:
        log(line)
    finish = time.strftime("%Y-%m-%d %H:%M:%S")
    duration = round(time.monotonic() - startup, 3)
    log(f"完成时间 {finish} · 总耗时 {duration:.2f} 秒 · 通知 {notification} · 最终状态 {state}")
    payload = {
        "task": TITLES[mode], "mode": "dry-run" if dry else "live", "status": state,
        "accounts": total, "success": passed, "exitCode": exit_code, "notification": notification,
        "tasks": totals,
        "accountStatistics": {"total": total, "success": passed - already_accounts,
                              "dryRunPassed": total - failed if dry else 0,
                              "alreadyComplete": already_accounts, "failed": failed},
        "taskStatistics": {"total": sum(totals.values()), "success": 0 if dry else totals["success"],
                           "dryRunChecks": totals["success"] if dry else 0, "alreadyComplete": totals["alreadyComplete"],
                           "skipped": totals["skipped"], "failed": totals["failure"]},
    }
    if mode == "vip":
        payload.update(alreadyComplete=already, failure=failed, dryRun=total - failed if dry else 0,
                       configurationError=bool(config_error), startTime=start, finishTime=finish, durationSeconds=duration)
    else:
        shaped = [{**row, "failed": row["failure"], "total": sum(row[key] for key in ICONS),
                   "status": "failure" if row["failure"] else "dry-run" if dry else "success"} for row in results]
        payload.update(failed=failed, results=shaped, durationMs=int(duration * 1000), finishedAt=finish)
    _ql_log_print("TASK_SUMMARY=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
