#!/usr/bin/env python3
# name: PassNAT 签到
# cron: 13 1 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 校验凭据,提交签到,查询套餐
"""使用本人 PassNAT 会话完成每日签到，输出脱敏套餐信息。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import ipaddress
import json
import os
import random
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime
from fnmatch import fnmatchcase
from pathlib import Path
from urllib import error, request


_QL_LOG_TITLE = 'PassNAT 签到'
_QL_LOG_MODE_VARS = ('PASSNAT_DRY_RUN',)
_QL_LOG_SCHEMA = ((), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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




TITLE = "PassNAT 每日签到"
CATALOG_ID = "7e0ea7b66d8114d3"
ORIGIN = "https://api.passnat.com"
STEPS = ("校验凭据", "提交签到", "查询套餐")
STATUS = {"success": ("✅", "成功"), "already_complete": ("☑️", "已完成"),
          "skipped": ("⏭️", "跳过"), "failed": ("❌", "失败")}
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"", "0", "false", "no", "off"}
SELECTORS = (CATALOG_ID, "passnat_checkin.py", "scripts/passnat_checkin.py")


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
    pass


class FixedOrigin(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def timestamp():
    return datetime.now().astimezone()


def log(text):
    _ql_log_print(f"[{timestamp():%H:%M:%S}] {text}", flush=True)


def flag(env, name):
    value = str(env.get(name) or "").strip().lower()
    if value not in ENABLED | DISABLED:
        raise TaskError(f"{name} 需要布尔开关")
    return value in ENABLED


def api_get(opener, path, auth):
    req = request.Request(ORIGIN + path, headers={"Authorization": auth, "Accept": "application/json"})
    try:
        with opener.open(req, timeout=15) as response:
            raw = response.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise TaskError("接口响应超过大小限制")
    except error.HTTPError as exc:
        code = exc.code
        exc.close()
        if code == 429:
            raise TaskError("接口限流，当前账号已停止") from None
        if code in (401, 403) or 300 <= code < 400:
            raise TaskError("授权失败或服务要求跳转，请在官网核对会话") from None
        raise TaskError(f"接口返回 HTTP {code}") from None
    except (OSError, ValueError):
        raise TaskError("连接异常，任务回执未确认") from None
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        raise TaskError("接口返回无法识别的响应") from None
    if not isinstance(data, dict) or type(data.get("code")) is not int:
        raise TaskError("接口缺少明确业务码")
    return data


def dict_value(value):
    return value if isinstance(value, dict) else {}


def natural(value):
    if type(value) is int:
        return value if 0 <= value <= 10 ** 21 else None
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,21}", value):
        return int(value)
    return None


def traffic(value):
    if value is None:
        return "未返回"
    step = 0
    amount = float(value)
    labels = ("B", "KiB", "MiB", "GiB", "TiB", "PiB")
    while amount >= 1024 and step < len(labels) - 1:
        amount /= 1024
        step += 1
    return f"{amount:.2f} {labels[step]}"


def safe_label(value, secret):
    if not isinstance(value, str):
        return ""
    value = " ".join(value.split()).strip()
    sensitive = (secret, secret.removeprefix("Bearer ").removeprefix("bearer "))
    if (not value or len(value) > 100 or any(item and item in value for item in sensitive)
            or re.search(r"(?i)\b(?:token|cookie|bearer|authorization|password)\s*[:=]", value)
            or re.search(r"(?<!\d)1\d{10}(?!\d)|\S+@\S+", value)):
        return ""
    return value


def show_profile(body, secret, number):
    info = dict_value(body)
    plan = dict_value(info.get("plan_info"))
    user = dict_value(info.get("personal_info"))
    geo = dict_value(user.get("last_login_region"))
    if not (plan or user):
        raise TaskError("套餐和用户资料未返回有效字段")
    facts = {}
    for label, value in (("套餐", plan.get("plan_name")), ("地区", " / ".join(
            part for key in ("country", "province", "city") if (part := safe_label(geo.get(key), secret)))),
            ("运营商", geo.get("ISP"))):
        if text := safe_label(value, secret):
            facts[label] = text
    allotted, addon, used, bonus = (natural(plan.get(name)) for name in (
        "plan_traffic", "addon_traffic", "used_traffic", "check_in_traffic"))
    if allotted is not None or addon is not None:
        total = (allotted or 0) + (addon or 0)
        facts["可用总流量"] = traffic(total)
        if used is not None:
            facts.update({"已用流量": traffic(used), "剩余流量": traffic(max(0, total - used))})
    if bonus is not None:
        facts["签到流量"] = traffic(bonus)
    count, limit = (natural(plan.get(key)) for key in ("tunnel_count", "tunnel_limit"))
    if count is not None and limit is not None:
        facts["隧道"] = f"{count}/{limit}"
    status = {0: "已过期", 1: "正常"}.get(natural(plan.get("plan_status")))
    if status:
        facts["套餐状态"] = status
    expiry = natural(plan.get("expire_date"))
    if expiry is not None and expiry > 0:
        try:
            facts["到期"] = datetime.fromtimestamp(expiry / 1000).astimezone().strftime("%Y-%m-%d %H:%M:%S")
        except (OverflowError, OSError, ValueError):
            pass
    try:
        ip = ipaddress.ip_address(safe_label(geo.get("IP"), secret))
        facts["最近登录 IP"] = str(ipaddress.ip_network(f"{ip}/{24 if ip.version == 4 else 48}", strict=False))
    except ValueError:
        pass
    for name, value in facts.items():
        log(f"账号 {number} · {name} {value}")
    return facts


def verified_auth(auth):
    if not auth or not re.fullmatch(r"[\x20-\x7e]{1,8192}", auth):
        raise TaskError("Authorization 格式无效")
    return "success", "授权字段格式通过"


def checkin(opener, auth):
    reply = api_get(opener, "/user/checkIn", auth)
    if reply["code"] == 6001:
        return "already_complete", "官方返回今日已签到"
    if reply["code"] != 10000:
        raise TaskError(f"签到未获确认（业务码 {reply['code']}）")
    data = natural(reply.get("data"))
    return "success", "签到已确认" + (f"，奖励流量 {traffic(data)}" if data is not None else "")


def profile(opener, auth, number):
    reply = api_get(opener, "/user/userInfo", auth)
    if reply["code"] != 10000:
        raise TaskError(f"套餐未获确认（业务码 {reply['code']}）")
    data = show_profile(reply.get("data"), auth, number)
    return "success", "；".join(f"{key} {value}" for key, value in data.items()) or "已确认用户资料"


def log_counts(heading, counts):
    log("=" * 60)
    log(f"📊 === {heading} ===")
    log(f"📋 总数 {sum(counts.values())}")
    for key, (icon, label) in STATUS.items():
        log(f"{icon} {label} {counts.get(key, 0)}")
    log("=" * 60)


def run_account(number, done, total, auth, dry, opener_factory):
    begin = time.monotonic()
    counts = Counter()
    phases = {}
    log(f"==== 账号 {number} 开始签到 | 账号进度 {done}/{total} ====")
    if not dry:
        opener = opener_factory()
    for i, (name, action) in enumerate(zip(STEPS, (
        lambda: verified_auth(auth), lambda: checkin(opener, auth), lambda: profile(opener, auth, number))), 1):
        tick = time.monotonic()
        log(f"账号 {number} · 阶段 {i}/{len(STEPS)} {name} · 开始")
        if counts["failed"]:
            state, detail = "skipped", "前置阶段未完成"
        elif dry and i != 1:
            state, detail = "skipped", "断网预演"
        else:
            try:
                state, detail = action()
            except TaskError as exc:
                state, detail = "failed", str(exc)
        counts[state] += 1
        seconds = round(time.monotonic() - tick, 3)
        phases[name] = {"status": state, "result": detail, "seconds": seconds}
        log(f"账号 {number} · 阶段 {i}/{len(STEPS)} {name} · {STATUS[state][0]} {detail} · 耗时 {seconds:.3f} 秒")
        log(f"📊 账号 {number} · 任务进度 {i}/{len(STEPS)} ({100*i/len(STEPS):.1f}%)")
    log_counts(f"账号 {number} 统计汇总", counts)
    duration = round(time.monotonic() - begin, 3)
    log(f"==== 账号 {number} 签到结束 · 耗时 {duration:.3f} 秒 ====")
    return {"account": number, "phases": phases, "failed": bool(counts["failed"]), "durationSeconds": duration}


NOTIFY = '''import importlib.util
from pathlib import Path
import sys
file, title = sys.argv[1:]
if file:
    sys.path.insert(0, str(Path(file).parent))
    spec = importlib.util.spec_from_file_location("ql_passnat_notify", file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    send = module.send
else:
    try:
        from notify import send
    except ImportError:
        raise SystemExit(3)
raise SystemExit(1 if send(title, sys.stdin.read()) is False else 0)
'''


def notify(env, body, dry):
    mode = str(env.get("QINGLONG_NOTIFY", "auto")).strip().lower()
    if mode not in ENABLED | {"auto"}:
        return "未启用"
    if mode == "auto" and "QINGLONG_NOTIFY_SCRIPTS" in env:
        patterns = re.split(r"[,;\s]+", env["QINGLONG_NOTIFY_SCRIPTS"])
        if not any(fnmatchcase(name, pattern) for name in SELECTORS for pattern in patterns if pattern):
            return "未选中"
    if dry:
        log(body.replace("\n", " | "))
        return "断网预演"
    paths = [Path(__file__).resolve().parent, Path("/ql/data/scripts"), Path("/ql/scripts")]
    if directory := env.get("QINGLONG_NOTIFY_DIR"):
        paths.insert(0, Path(directory))
    candidates = [str(root / "notify.py") for root in paths if (root / "notify.py").is_file()] + [""]
    child_env = {k: v for k, v in env.items() if not k.startswith("PASSNAT_")}
    for script in candidates:
        try:
            run = subprocess.run([sys.executable, "-c", NOTIFY, script, TITLE], input=body, text=True,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, env=child_env)
        except (OSError, subprocess.TimeoutExpired):
            return "通知失败"
        if run.returncode != 3:
            return "已发送" if run.returncode == 0 else "通知失败"
    return "通知组件不可用"


def main(env=None, opener_factory=None):
    env = os.environ if env is None else env
    opener_factory = opener_factory or (lambda: request.build_opener(FixedOrigin(), request.ProxyHandler({})))
    started, begin = timestamp(), time.monotonic()
    _ql_log_print(f"==== {TITLE}开始 - {started:%Y-%m-%d %H:%M:%S} ====")
    results, configuration_error, dry = [], None, False
    accounts = list(dict.fromkeys(line.strip() for line in env.get("PASSNAT_SK", "").splitlines() if line.strip()))
    try:
        dry = flag(env, "PASSNAT_DRY_RUN")
        randomize = flag(env, "RANDOM_SIGNIN")
        raw_delay = str(env.get("MAX_RANDOM_DELAY") or "0").strip()
        if not re.fullmatch(r"[0-9]{1,9}", raw_delay):
            raise TaskError("MAX_RANDOM_DELAY 须为非负整数秒")
        window = int(raw_delay) if randomize and not dry else 0
        if not accounts:
            raise TaskError("请在 PASSNAT_SK 为每个账号填写一行授权值")
    except TaskError as exc:
        configuration_error = str(exc)
    log(f"🕐 开始时间 {started:%Y-%m-%d %H:%M:%S} · 运行模式 {'断网预演' if dry else '正式运行'}")
    log(f"📋 账号总数 {len(accounts)}")
    if configuration_error:
        log(f"❌ {configuration_error}")
    else:
        order = [(random.randint(0, window) if window else 0, i, auth) for i, auth in enumerate(accounts, 1)]
        for done, (offset, index, auth) in enumerate(sorted(order), 1):
            waiting = round(max(0, begin + offset - time.monotonic()), 3)
            if waiting > 0:
                log(f"账号 {index} · 随机错峰等待 {waiting:.2f} 秒")
                time.sleep(waiting)
            results.append(run_account(index, done, len(accounts), auth, dry, opener_factory))
    metrics = {name: {key: sum(row['phases'][name]['status'] == key for row in results) for key in STATUS}
               for name in STEPS}
    counts = {key: sum(row[key] for row in metrics.values()) for key in STATUS}
    errors = sum(item["failed"] for item in results)
    status = ("configuration-error" if configuration_error else "failure" if results and errors == len(results)
              else "partial-failure" if errors else "dry-run" if dry else "success")
    code = 2 if configuration_error else int(errors > 0)
    log(f"📋 账号总数 {len(accounts)}，正式成功 {0 if dry else len(results) - errors}，"
        f"预演通过 {len(results) - errors if dry else 0}，失败 {errors}")
    log_counts("任务统计汇总", counts)
    report = f"📋 账号总数 {len(accounts)}\n✅ 业务成功 {0 if dry else len(results) - errors}\n⏭️ 预演通过 {len(results) - errors if dry else 0}\n❌ 失败 {errors}"
    report += "\n" + "\n".join(f"{name}：" + "，".join(f"{STATUS[k][1]} {n}" for k, n in row.items()) for name, row in metrics.items())
    for item in results:
        report += f"\n账号 {item['account']} · 耗时 {item['durationSeconds']:.3f} 秒"
        for name in STEPS[1:]:
            result = item['phases'][name]
            report += f"\n  {name} {STATUS[result['status']][1]} · {result['result']}"
    if configuration_error:
        report += f"\n配置错误 {configuration_error}"
    report += f"\n业务用时 {time.monotonic() - begin:.3f} 秒"
    _ql_run_footer, _ = random_text(dry_run=dry or bool(configuration_error), timeout=3.0)
    notification = notify(env, (report + "\n" + _ql_run_footer), dry or bool(configuration_error))
    finished = timestamp()
    duration = round(time.monotonic() - begin, 3)
    log(f"完成时间 {finished:%Y-%m-%d %H:%M:%S} · 总耗时 {duration:.3f} 秒 · 通知 {notification} · 最终状态 {status}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps({"task": TITLE, "mode": "dry-run" if dry else "live", "status": status,
        "accounts": len(accounts), "failed": errors, "task_details": metrics, "accountResults": results,
        "notification": notification, "startedAt": started.isoformat(), "finishedAt": finished.isoformat(),
        "durationSeconds": duration, "exitCode": code}, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
