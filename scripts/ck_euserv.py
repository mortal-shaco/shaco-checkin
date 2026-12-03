#!/usr/bin/env python3
# name: EUserv 续期状态检查
# cron: 56 10 */7 * *
# qinglong-notification-tasks: 登录或会话核验,合同状态查询,续期窗口检查
# SPDX-License-Identifier: MIT
# 独立维护。接口事实参照 EUserv 客户中心和原公开入口，来源记录见仓库说明。
"""EUSERV_ACCOUNTS 每行一项，填本人正常登录取得的 cookie，或 username/password。
EUSERV 兼容旧账号变量及 JSON 数组。旧验证码和邮件解析配置可留在原账号行。
合同可续期时在 EUserv 客户中心使用官方流程完成。保持原计划，预演完全断网。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = 'EUserv 续期状态检查'
_QL_LOG_MODE_VARS = ('EUSERV_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('accounts', ''), ())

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


import fnmatch
import http.cookiejar
import json
import os
from dataclasses import dataclass
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener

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

TITLE = 'EUserv 续期状态检查'
CATALOG_ID = '9b86f9dc679c7816'
PORTAL = 'https://support.euserv.com/index.iphp'
MAX_PAGE = 2 * 1024 * 1024
SWITCH_TRUE = {'1', 'true', 'yes', 'on'}
SWITCH_FALSE = {'0', 'false', 'no', 'off'}


class TaskError(Exception):
    """Expected error with a message safe for logs."""


@dataclass(frozen=True)
class Account:
    login: str
    password: str
    cookie: str


class Contracts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.table_seen = False
        self.row = None
        self.cell = None
        self.status = {}

    def handle_starttag(self, tag, fields):
        attrs = dict(fields)
        classes = (attrs.get('class') or '').split()
        if (attrs.get('id') == 'kc2_order_customer_orders_tab_content_1' or 'kc2_order_table' in classes):
            self.table_seen = True
        if tag == 'tr':
            self.row, self.cell = {'number': [], 'action': []}, None
        if self.row is None:
            return
        if tag == 'td':
            if 'td-z1-sp1-kc' in classes:
                self.cell = 'number'
            elif 'kc2_order_action_container' in classes:
                self.cell = 'action'
        elif 'kc2_order_action_container' in classes:
            self.cell = 'action'
        if self.cell == 'action':
            self.row[self.cell].extend(attrs[key] for key in ('title', 'value', 'aria-label') if attrs.get(key))

    def handle_data(self, text):
        if self.row is not None and self.cell:
            self.row[self.cell].append(text)

    def handle_endtag(self, tag):
        if tag == 'td':
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            number = ''.join(self.row['number']).strip()
            text = ' '.join(' '.join(self.row['action']).split()).casefold()
            if re.fullmatch(r'\d{1,24}', number):
                if 'contract extension possible from' in text or 'vertragsverlängerung möglich ab' in text:
                    self.status[number] = 'not-due'
                elif 'extend contract' in text or 'vertrag verlängern' in text:
                    self.status[number] = 'manual-renewal'
                else:
                    self.status[number] = 'unknown'
            self.row, self.cell = None, None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        return None


class Portal:
    def __init__(self, account, timeout):
        self.account = account
        self.timeout = timeout
        self.jar = http.cookiejar.CookieJar()
        self.opener = build_opener(HTTPCookieProcessor(self.jar), NoRedirect())

    def page(self, form=None):
        headers = {'Accept': 'text/html, application/xhtml+xml', 'User-Agent': 'Qinglong-EUserv-Contract-Status/1.0'}
        if self.account.cookie:
            headers['Cookie'] = self.account.cookie
        body = urlencode(form).encode() if form is not None else None
        request = Request(PORTAL, headers=headers, data=body)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                raw = response.read(MAX_PAGE + 1)
        except HTTPError as error:
            if error.code in (401, 403, 412, 418, 423, 429):
                raise TaskError(f'官方要求验证、拒绝访问或限流（HTTP {error.code}），请在客户中心处理') from None
            if form is not None and error.code in (302, 303):
                # 只读取固定的客户中心地址，保留服务器签发的 Cookie。
                url = urlsplit(error.headers.get('Location', ''))
                if not url.hostname or url.scheme == 'https' and url.netloc == 'support.euserv.com':
                    if url.path in ('', '/', '/index.iphp'):
                        return self.page()
            raise TaskError(f'客户中心请求失败（HTTP {error.code}）') from None
        except (URLError, TimeoutError, OSError, ValueError):
            raise TaskError('客户中心网络连接失败或请求超时') from None
        if len(raw) > MAX_PAGE:
            raise TaskError('客户中心页面过大')
        text = raw.decode('utf-8', errors='replace')
        if re.search(r'solve the following captcha|captcha[_-]code|securimage_show\.php|sicherheitsabfrage|please verify you are human|too many requests|请完成(?:安全|人机)?验证', text, re.I):
            raise TaskError('站点需要人工验证，请在 EUserv 客户中心完成')
        return text

    def authorized_page(self):
        first = self.page()
        if self.account.cookie:
            return first
        session_id = next((cookie.value for cookie in self.jar if cookie.name == 'PHPSESSID'), '')
        if not re.fullmatch(r'[A-Za-z0-9,-]{10,128}', session_id):
            raise TaskError('普通登录未建立会话，请先在 EUserv 客户中心登录')
        return self.page({'email': self.account.login, 'password': self.account.password,
                          'form_selected_language': 'en', 'Submit': 'Login', 'subaction': 'login', 'sess_id': session_id})


def load_accounts():
    raw = os.getenv('EUSERV_ACCOUNTS', os.getenv('EUSERV', '')).strip()
    if not raw:
        raise TaskError('请设置 EUSERV_ACCOUNTS')
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        value = [line for line in raw.splitlines() if line.strip()]
    if isinstance(value, dict):
        value = value.get('EUSERV', [value])
    if not isinstance(value, list):
        raise TaskError('账号配置须为 JSON 对象逐行填写')
    accounts, errors = [], []
    for index, raw_row in enumerate(value, 1):
        try:
            row = json.loads(raw_row) if isinstance(raw_row, str) else raw_row
            if not isinstance(row, dict):
                raise ValueError()
            login = next((row[name].strip() for name in ('username', 'user', 'email') if isinstance(row.get(name), str) and row[name].strip()), '')
            password = next((row[name] for name in ('password', 'pass') if isinstance(row.get(name), str) and row[name]), '')
            cookie = row.get('cookie') or row.get('session_cookie') or ''
            if not isinstance(cookie, str) or cookie and (not re.search(r'(^|;\s*)PHPSESSID=[^;\s]+', cookie)
                    or re.search(r'[^\x20-\x7e]', cookie)):
                raise ValueError()
            if not cookie and not (login and password):
                raise ValueError()
            accounts.append((index, Account(login, password, cookie)))
        except (ValueError, TypeError):
            errors.append(index)
    return accounts, errors


def log(text):
    _ql_log_print(f'[{datetime.now().astimezone():%H:%M:%S}] {text}', flush=True)


def notified(body, dry_run):
    if dry_run:
        return '断网预演'
    switch = os.getenv('QINGLONG_NOTIFY', 'auto').lower()
    aliases = {CATALOG_ID, 'scripts/ck_euserv.py', 'ck_euserv.py', TITLE, 'EUserv 自动续期'}
    selectors = re.split(r'[,;\s]+', os.getenv('QINGLONG_NOTIFY_SCRIPTS', ''))
    if switch in SWITCH_FALSE or switch not in SWITCH_TRUE and not any(fnmatch.fnmatchcase(name, pattern) for pattern in selectors for name in aliases):
        return '已关闭'
    folders = [value for value in (os.getenv('QINGLONG_NOTIFY_DIR'), '/ql/data/scripts', '/ql/scripts') if value]
    env = {name: value for name, value in os.environ.items() if not name.startswith('EUSERV')}
    for folder in folders:
        entry = Path(folder) / 'notify.py'
        if entry.is_file():
            code = 'import runpy,sys; runpy.run_path(sys.argv[1])["send"](sys.argv[2], sys.stdin.read())'
            command = [sys.executable, '-c', code, str(entry), TITLE]
        else:
            entry = Path(folder) / 'sendNotify.js'
            if not entry.is_file():
                continue
            code = 'const fs=require("fs");Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],fs.readFileSync(0,"utf8"))).catch(()=>process.exitCode=1);'
            command = ['node', '-e', code, str(entry), TITLE]
        try:
            sent = subprocess.run(command, input=body, text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, env=env)
            if sent.returncode == 0:
                return '已发送'
        except (OSError, subprocess.TimeoutExpired):
            continue
    return '不可用或发送失败'


def account_work(index, account, timeout, dry_run):
    began = time.monotonic()
    tasks = {'success': 0, 'already_complete': 0, 'skipped': 0, 'failed': 0}
    states = []
    failure = ''
    for stage, name in enumerate(('登录或会话核验', '合同状态查询', '续期窗口检查'), 1):
        current = time.monotonic()
        log(f'账号 {index}｜阶段 {stage}/3 {name}')
        try:
            if dry_run:
                tasks['skipped'] += 1
                log(f'⏭️ 账号 {index} 阶段 {stage} 断网预演，耗时 {time.monotonic() - current:.2f} 秒')
                continue
            if stage == 1:
                page = Portal(account, timeout).authorized_page()
            elif stage == 2:
                parser = Contracts()
                parser.feed(page)
                parser.close()
                if not parser.table_seen and not parser.status:
                    raise TaskError('未获得本人合同列表，请在 EUserv 客户中心检查会话')
                states = list(parser.status.values())
            else:
                for order, state in enumerate(states, 1):
                    if state == 'not-due':
                        tasks['already_complete'] += 1
                        log(f'☑️ 账号 {index} 合同 {order} 当前未到续期窗口')
                    elif state == 'manual-renewal':
                        tasks['skipped'] += 1
                        log(f'⏭️ 账号 {index} 合同 {order} 已到续期窗口，请到客户中心完成续期')
                    else:
                        tasks['failed'] += 1
                        log(f'❌ 账号 {index} 合同 {order} 状态待检查，请到客户中心核对')
            tasks['success'] += 1
            log(f'✅ 账号 {index} 阶段 {stage} 完成，耗时 {time.monotonic() - current:.2f} 秒')
        except TaskError as error:
            tasks['failed'] += 1
            failure = str(error)
            log(f'❌ 账号 {index} 阶段 {stage} {failure}，耗时 {time.monotonic() - current:.2f} 秒')
            break
        except Exception:
            tasks['failed'] += 1
            failure = '账号处理发生异常，详情已脱敏'
            log(f'❌ 账号 {index} 阶段 {stage} {failure}，耗时 {time.monotonic() - current:.2f} 秒')
            break
    due = states.count('manual-renewal')
    status = 'failure' if tasks['failed'] else 'manual-renewal' if due else 'dry-run' if dry_run else 'success'
    elapsed = time.monotonic() - began
    log(f'账号 {index} 统计：成功 {tasks["success"]}，已完成 {tasks["already_complete"]}，'
        f'跳过 {tasks["skipped"]}，失败 {tasks["failed"]}，耗时 {elapsed:.2f} 秒，状态 {status}')
    return {'account': index, 'status': status, 'tasks': tasks, 'manualRenewal': due, 'reason': failure, 'elapsedSeconds': round(elapsed, 2)}


def main():
    began = time.monotonic()
    dry_run = os.getenv('EUSERV_DRY_RUN', '').lower() in SWITCH_TRUE or '--dry-run' in sys.argv[1:]
    start = datetime.now().astimezone().isoformat(timespec='seconds')
    log(f'🐉 {TITLE}｜开始时间 {start}｜运行模式 {"断网预演" if dry_run else "正式"}')
    rows, error = [], ''
    try:
        accounts, errors = load_accounts()
        timeout = float(os.getenv('EUSERV_HTTP_TIMEOUT', '20'))
        if not 3 <= timeout <= 120:
            raise ValueError()
        for index in errors:
            log(f'❌ 账号 {index} 配置无效，请检查本人 Cookie 或账号密码')
            rows.append({'account': index, 'status': 'failure', 'tasks': {'failed': 1}, 'manualRenewal': 0})
        used = set()
        _ql_human_log.account_plan(accounts)
        for index, account in accounts:
            keys = {('cookie', account.cookie)} if account.cookie else {('login', account.login.casefold())}
            if used.intersection(keys):
                rows.append({'account': index, 'status': 'duplicate', 'tasks': {'skipped': 1}, 'manualRenewal': 0})
                log(f'⏭️ 账号 {index} 与现有配置重复，跳过本轮请求')
                continue
            used.update(keys)
            rows.append(account_work(index, account, timeout, dry_run))
    except ValueError:
        error = 'EUSERV_HTTP_TIMEOUT 应为 3 至 120 秒的数值'
    except TaskError as failure:
        error = str(failure)
    if error:
        log('❌ 配置错误：' + error)
    due = sum(row['manualRenewal'] for row in rows)
    failed = sum(row['status'] == 'failure' for row in rows)
    good = sum(row['status'] in ('success', 'dry-run') for row in rows)
    manual = sum(row['status'] == 'manual-renewal' for row in rows)
    totals = {key: sum(row['tasks'].get(key, 0) for row in rows) for key in ('success', 'already_complete', 'skipped', 'failed')}
    totals['total'] = sum(totals.values())
    status = 'configuration-error' if error or not rows else 'failure' if failed else 'manual-renewal' if due else 'dry-run' if dry_run else 'success'
    code = 0 if status in ('success', 'dry-run') else 1
    finish = datetime.now().astimezone().isoformat(timespec='seconds')
    duration = round(time.monotonic() - began, 2)
    duplicate = sum(row['status'] == 'duplicate' for row in rows)
    overview = f'账号总数 {len(rows)}，成功 {good}，失败 {failed}，重复跳过 {duplicate}，需续期 {manual} 个账号、{due} 份合同；状态 {status}'
    log(overview)
    log(f'任务统计：总数 {totals["total"]}，成功 {totals["success"]}，已完成 {totals["already_complete"]}，'
        f'跳过 {totals["skipped"]}，失败 {totals["failed"]}；耗时 {duration:.2f} 秒；完成时间 {finish}')
    footer, _ = random_text(dry_run=dry_run or bool(error))
    notify = notified(overview + '\n' + footer, dry_run)
    log(f'通知状态 {notify}')
    summary = {'task': TITLE, 'status': status, 'mode': 'dry-run' if dry_run else 'live',
               'accounts': {'total': len(rows), 'success': good, 'failed': failed, 'skipped': duplicate, 'manualRenewal': manual},
               'tasks': totals, 'manualRenewalContracts': due, 'results': rows, 'started_at': start, 'finished_at': finish,
               'notification': notify, 'elapsed_seconds': duration, 'exitCode': code}
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer, flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
