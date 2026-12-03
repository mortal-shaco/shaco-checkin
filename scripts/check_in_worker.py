#!/usr/bin/env python3
# name: 接龙管家打卡
# cron: 37 9 * * *
# qinglong-notification-tasks: 打卡
# SPDX-License-Identifier: MIT
# 上游来源：Cccc-owo/CheckInApp
# 04d546760005406e2e935548a7164d88dc1288a5
# apps/backend/workers/check_in_worker.py
# 登录凭据获取参考：apps/backend/workers/token_refresher.py

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = '接龙管家打卡'
_QL_LOG_MODE_VARS = ('JIELONG_CHECKIN_DRY_RUN',)
_QL_LOG_SCHEMA = ((), ('',), ('account_count',))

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
    _ql_human_log.human(text)
# qinglong-human-log: end


import asyncio
import contextlib
import fnmatch
import http.client
import importlib
import importlib.util
import inspect
import json
import os
import re
import ssl
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


TITLE = "接龙管家打卡"
TASK = "打卡"
CATALOG_ID = "7b58807b884d24c3"
ACCOUNTS_ENV = "JIELONG_CHECKIN_ACCOUNTS"
DRY_RUN_ENV = "JIELONG_CHECKIN_DRY_RUN"
SUBMIT_ENV = "JIELONG_CHECKIN_SUBMIT"
API_HOST = "api.jielong.com"
API_PATH = "/api/CheckIn/EditRecord"
HTTP_TIMEOUT = 15
MAX_RESPONSE_BYTES = 256 * 1024
ON = {"1", "true", "yes", "on"}
OFF = {"0", "false", "no", "off", ""}
STATUS_LABELS = {
    "success": "成功",
    "already_complete": "已完成",
    "skipped": "跳过",
    "failed": "失败",
}
STATUS_ICONS = {
    "success": "✅",
    "already_complete": "☑️",
    "skipped": "⏭️",
    "failed": "❌",
}
ALREADY_MESSAGE = re.compile(
    r"(?:(?:该|本次|当前)?(?:打卡记录|打卡|记录)?已被提交"
    r"|(?:您|今日|今天|您今日|您今天)?已经打卡"
    r"|(?:请勿|请不要|不能|不可)?重复提交)"
)
IDENTITY_FIELDS = ("nickname", "username", "displayname", "publicuid")
MAINLAND_PHONE = re.compile(r"(?:\+?86[- ]?)?1[3-9](?:[- ]?[0-9]){9}")


@dataclass(frozen=True, repr=False)
class Account:
    token: str
    request_payload: str
    body: bytes


@dataclass(frozen=True)
class Outcome:
    status: str
    message: str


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


class ConfigError(ValueError):
    """消息为可公开的固定描述。"""


def log(message):
    _ql_log_print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def read_switch(name):
    value = os.environ.get(name, "").strip().lower()
    if value in ON:
        return True
    if value in OFF:
        return False
    raise ConfigError(f"{name} 需要有效的开关值")


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("JSON 含有重复字段")
        obj[key] = value
    return obj


def reject_nonfinite(_value):
    raise ValueError("JSON 数值无效")


def parse_json(text):
    return json.loads(
        text,
        object_pairs_hook=unique_object,
        parse_constant=reject_nonfinite,
    )


def parse_account(line):
    token, delimiter, settings_text = line.partition("|")
    token = token.strip()
    if token[:7].lower() == "bearer ":
        token = token[7:].strip()
    if not delimiter or not re.fullmatch(r"[!-~]+", token):
        raise ConfigError("需要填写令牌和竖线分隔的账号配置")

    try:
        settings = parse_json(settings_text)
    except (ValueError, RecursionError):
        raise ConfigError("账号配置需要是有效的单行 JSON 对象") from None
    if not isinstance(settings, dict):
        raise ConfigError("账号配置需要是有效的单行 JSON 对象")
    signature = settings.get("requestPayload")
    if not isinstance(signature, str) or not re.fullmatch(r"[!-~][ -~]*", signature):
        raise ConfigError("需要填写有效的 x-api-request-payload 请求头")

    payload = settings.get("payload")
    try:
        if isinstance(payload, str):
            body_text = payload
            payload = parse_json(body_text)
        else:
            body_text = json.dumps(payload, ensure_ascii=False, allow_nan=False)
        body = body_text.encode("utf-8")
    except (ValueError, RecursionError):
        raise ConfigError("打卡请求体需要是有效的 JSON 对象") from None
    thread_id = payload.get("ThreadId") if isinstance(payload, dict) else None
    if not (
        isinstance(thread_id, str) and thread_id.strip()
        or type(thread_id) is int and thread_id > 0
    ):
        raise ConfigError("打卡请求体缺少有效的 ThreadId")
    return Account(token, signature, body)


def response_objects(value):
    if not isinstance(value, dict):
        return []
    root = {key.lower(): item for key, item in value.items()}
    containers = [root]
    if isinstance(root.get("data"), dict):
        containers.append({key.lower(): item for key, item in root["data"].items()})
    return containers


def log_identity(containers, account):
    for container in containers:
        user = container.get("user")
        fields = [container]
        if isinstance(user, dict):
            fields.append({key.lower(): value for key, value in user.items()})
        for obj in fields:
            obj = {key.replace("_", ""): value for key, value in obj.items()}
            for key in IDENTITY_FIELDS:
                identity = obj.get(key)
                if key == "publicuid" and type(identity) is int:
                    identity = str(identity)
                if (
                    isinstance(identity, str)
                    and identity.strip()
                    and identity.isprintable()
                    and len(identity) <= 128
                    and not MAINLAND_PHONE.fullmatch(identity.strip())
                    and account.token not in identity
                    and account.request_payload not in identity
                ):
                    log(f"账号身份 {identity}")
                    return


def classify_response(raw_body, content_type, account):
    try:
        body_text = raw_body.decode("utf-8-sig").strip()
        is_json = content_type == "application/json" or content_type.endswith("+json")
        if is_json or body_text.startswith(("{", "[", '"')):
            value = parse_json(body_text)
        elif content_type in ("", "text/plain"):
            value = body_text
        else:
            return Outcome("failed", "接口响应类型无法确认")
    except (ValueError, RecursionError):
        return Outcome("failed", "接口响应格式异常")

    containers = response_objects(value)
    if isinstance(value, str):
        messages = [value]
    else:
        messages = [
            obj[key]
            for obj in containers
            for key in ("message", "msg", "errormessage", "error_message", "error")
            if isinstance(obj.get(key), str)
        ]
    messages = [message.strip().rstrip("。.!！") for message in messages]
    log_identity(containers, account)
    if any("不在打卡时间" in message for message in messages):
        return Outcome("failed", "不在打卡时间范围内")
    auth_markers = ("未登录", "请登录", "重新登录", "登录失效", "登录过期",
                    "未授权", "授权失败", "授权失效", "授权过期", "unauthorized")
    for message in messages:
        lower = message.lower()
        if any(marker in lower for marker in auth_markers) or (
            "token" in lower
            and any(word in lower for word in ("invalid", "expired", "无效", "失效", "过期"))
        ):
            return Outcome("failed", "授权失效，请重新获取同账号凭据")

    acknowledgments = [message for message in messages if message]
    if acknowledgments and all(ALREADY_MESSAGE.fullmatch(msg) for msg in acknowledgments):
        return Outcome("already_complete", "已经打卡")
    if (
        acknowledgments
        and all(message == "打卡成功" for message in acknowledgments)
        and not any(obj.get("success") is False for obj in containers)
    ):
        return Outcome("success", "打卡成功")
    return Outcome("failed", "接口未返回可确认的打卡结果")


def submit_check_in(account):
    headers = {
        "User-Agent": (
            "Mozilla%2f5.0+(Linux%3b+Android+16%3b+wv)+AppleWebKit%2f537.36+"
            "(KHTML%2c+like+Gecko)+Chrome%2f142.0.0.0+Safari%2f537.36+"
            "QQ%2f9.2.30.31620+QQ%2fMiniApp"
        ),
        "Content-Type": "application/json",
        "authorization": f"Bearer {account.token}",
        "x-api-request-referer": "https://appservice.qq.com/1110276759",
        "x-api-request-payload": account.request_payload,
        "referer": "https://appservice.qq.com/1110276759/8.10.1.7/page-frame.html",
        "platform": "qq",
        "x-api-request-mode": "cors",
    }
    connection = http.client.HTTPSConnection(
        API_HOST, timeout=HTTP_TIMEOUT, context=ssl.create_default_context()
    )
    try:
        # 只向官方地址发送一次，超时后由操作者先核对打卡状态。
        connection.request("POST", API_PATH, body=account.body, headers=headers)
        with connection.getresponse() as response:
            if response.status in (401, 403):
                return Outcome("failed", f"接口拒绝授权（HTTP {response.status}）")
            if not 200 <= response.status < 300:
                return Outcome("failed", f"接口请求失败（HTTP {response.status}）")
            content_type = response.headers.get_content_type()
            raw_body = response.read(MAX_RESPONSE_BYTES + 1)
            truncated = bool(response.length)
    except TimeoutError:
        return Outcome("failed", "请求超时，请先在官方客户端核对打卡状态")
    except (OSError, http.client.HTTPException):
        return Outcome("failed", "连接或响应中断，请先在官方客户端核对打卡状态")
    finally:
        connection.close()
    if len(raw_body) > MAX_RESPONSE_BYTES:
        return Outcome("failed", "接口响应超出大小限制")
    if truncated:
        return Outcome("failed", "接口响应不完整，请先在官方客户端核对打卡状态")
    return classify_response(raw_body, content_type, account)


def process_account(index, total, line, dry_run, submit_enabled):
    start = time.monotonic()
    log(f"──── 账号 {index}/{total} ────")
    log("阶段 1/2 · 校验账号配置")
    try:
        account = parse_account(line)
    except ConfigError as error:
        log(f"❌ 配置校验失败 · {error} · 耗时 {time.monotonic() - start:.2f} 秒")
        result = Outcome("failed", str(error))
    else:
        log(f"✅ 配置有效 · 耗时 {time.monotonic() - start:.2f} 秒")
        step_start = time.monotonic()
        log("阶段 2/2 · 打卡")
        if dry_run:
            result = Outcome("skipped", "断网预演配置校验通过，跳过提交")
        elif not submit_enabled:
            result = Outcome("skipped", f"未启用 {SUBMIT_ENV}，跳过提交")
        else:
            try:
                result = submit_check_in(account)
            except Exception:
                result = Outcome("failed", "打卡执行异常，请先在官方客户端核对打卡状态")
        log(
            f"{STATUS_ICONS[result.status]} {result.message}"
            f" · 耗时 {time.monotonic() - step_start:.2f} 秒"
        )
    log(f"账号 {index} · 任务数 1 · {format_counts(count_outcomes([result]))}"
        f" · 耗时 {time.monotonic() - start:.2f} 秒")
    return result


def count_outcomes(results):
    counts = dict.fromkeys(STATUS_LABELS, 0)
    for result in results:
        counts[result.status] += 1
    return counts


def format_counts(counts):
    return "，".join(f"{label} {counts[key]}" for key, label in STATUS_LABELS.items())


def notification_enabled():
    mode = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode != "auto" and mode not in ON:
        return False
    listed = os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "")
    selectors = [value for value in re.split(r"[,;\s]+", listed) if value]
    path = Path(__file__).absolute()
    paths = {CATALOG_ID, path.name}
    if "scripts" in path.parts:
        boundary = path.parts.index("scripts")
        paths.update((
            Path(*path.parts[boundary:]).as_posix(),
            Path(*path.parts[boundary + 1:]).as_posix(),
        ))
    return any(selector in paths or fnmatch.fnmatchcase(path.name, selector)
               for selector in selectors)


def notification_sender():
    api = globals().get("QLAPI")
    sender = getattr(api, "systemNotify", None)
    if callable(sender):
        return sender
    try:
        api = importlib.import_module("QLAPI")
    except ImportError:
        pass
    else:
        sender = getattr(api, "systemNotify", None)
        if not callable(sender):
            sender = getattr(getattr(api, "QLAPI", None), "systemNotify", None)
        if callable(sender):
            return sender

    try:
        notify = importlib.import_module("notify")
    except ImportError:
        loaded = None
    else:
        sender = getattr(notify, "send", None)
        if callable(sender):
            return sender
        loaded = getattr(notify, "__file__", None)

    folders = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    configured = os.environ.get("QINGLONG_NOTIFY_DIR", "").strip()
    if configured:
        folders.insert(0, Path(configured))
    for folder in folders:
        path = folder / "notify.py"
        if not path.is_file() or loaded and path.resolve() == Path(loaded).resolve():
            continue
        spec = importlib.util.spec_from_file_location("_qinglong_notify", path)
        if spec is None or spec.loader is None:
            continue
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sender = getattr(module, "send", None)
        if callable(sender):
            return sender
    return None


def send_notification(body, allow_delivery):
    if not allow_delivery or not notification_enabled():
        return "未发送"
    try:
        # 面板通知模块可能自行打印连接信息。
        with open(os.devnull, "w", encoding="utf-8") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                sender = notification_sender()
                if sender is None:
                    return "渠道不可用"
                sent = sender(TITLE, body)
                if inspect.isawaitable(sent):
                    sent = asyncio.run(sent)
    except (Exception, SystemExit):
        return "发送失败"
    return "发送失败" if sent is False else "已发送"


def main():
    started = datetime.now().astimezone()
    timer = time.monotonic()
    log(f"════════ {TITLE} ════════")
    log(f"开始时间 {started:%Y-%m-%d %H:%M:%S %z}")
    lines = [line for line in os.environ.get(ACCOUNTS_ENV, "").split("\n") if line.strip()]
    dry_run = None
    config_error = ""
    results = []
    try:
        dry_run = read_switch(DRY_RUN_ENV)
        submit_enabled = read_switch(SUBMIT_ENV)
        if not lines:
            raise ConfigError(f"缺少 {ACCOUNTS_ENV}，请按每行一个账号配置")
    except ConfigError as error:
        config_error = str(error)
    mode = {True: "断网预演", False: "真实运行", None: "配置错误"}[dry_run]
    log(f"运行模式 {mode} · 账号数 {len(lines)}")

    if config_error:
        log(f"阶段 1/1 · 读取配置 · ❌ {config_error}"
            f" · 耗时 {time.monotonic() - timer:.2f} 秒")
        results = [Outcome("failed", config_error) for _ in lines]
    else:
        results = [
            process_account(index, len(lines), line, dry_run, submit_enabled)
            for index, line in enumerate(lines, 1)
        ]
    counts = count_outcomes(results)
    verified = counts["success"] + counts["already_complete"]
    if config_error:
        status, exit_code = "configuration-error", 2
    elif counts["failed"]:
        status, exit_code = ("partial-failure" if counts["failed"] < len(lines) else "failure"), 1
    elif dry_run:
        status, exit_code = "dry-run", 0
    elif verified == len(lines):
        status, exit_code = "success", 0
    else:
        status, exit_code = "skipped", 1
    status_label = {
        "configuration-error": "配置错误",
        "partial-failure": "部分失败",
        "failure": "失败",
        "dry-run": "预演通过",
        "success": "成功",
        "skipped": "已跳过",
    }[status]
    final_lines = [
        f"账号统计 · 共 {len(lines)} 个，{format_counts(counts)}",
        f"{TASK}统计 · {format_counts(counts)}",
    ]
    if results:
        final_lines.extend(f"账号 {index} · {result.message}"
                           for index, result in enumerate(results, 1))
    elif config_error:
        final_lines.append(config_error)
    log("────────────────────────────────")
    for line in final_lines:
        log(line)
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification = send_notification(
        ("\n".join(final_lines) + "\n" + _ql_run_footer), allow_delivery=dry_run is False and status != "skipped"
    )
    finished = datetime.now().astimezone()
    log(f"完成时间 {finished:%Y-%m-%d %H:%M:%S %z} · 总耗时 {time.monotonic() - timer:.2f} 秒")
    log(f"最终状态 {status_label} · 通知 {notification}")
    summary = {
        "status": status,
        "dry_run": dry_run is True,
        "account_count": len(lines),
        "account_details": [
            {"account": index, "status": result.status, "message": result.message}
            for index, result in enumerate(results, 1)
        ],
        "task_details": {TASK: counts},
    }
    if config_error:
        summary["configuration_error"] = config_error
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
