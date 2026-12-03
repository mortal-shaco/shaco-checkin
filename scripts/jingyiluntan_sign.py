#!/usr/bin/env python3
# name: 精易论坛签到
# cron: 2 2 * * *
# 上游未声明 cron；维护版建议每日北京时间 08:00 执行。
# 来源：CSDN2024/QianDaoMZH，JingYiLunTan-sign.py
# 上游提交：b99c67e46d1e74d2fd3a0bff7cac3f83e5ee6903
# SPDX-License-Identifier: GPL-3.0
# 本维护版沿用上游 GPL-3.0 许可。上游文件没有其他版权声明。
"""精易论坛每日签到；JYLT_Cookie 每个非空行一个已登录账号的完整 Cookie。
浏览器登录 https://bbs.125.la 后，从开发者工具网络面板本站请求头复制 Cookie。
JYLT_RATE=1 显式开启热门帖评分（每帖 score4=+1，可能消耗评分额度）。
JYLT_DRY_RUN=1 完全断网预演，包括模拟通知；不验证登录或业务成功。
评分附言首先读取一言，失败使用 JYLT_LOCAL_TEXT 或内置本地文字。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = '精易论坛签到'
_QL_LOG_MODE_VARS = ('JYLT_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('',), ('accounts',))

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


import datetime
import html
from html.parser import HTMLParser
import http.cookiejar
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request

BASE = 'https://bbs.125.la/'
TITLE = '精易论坛签到'
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}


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


def log(message):
    _ql_log_print('[{}] {}'.format(datetime.datetime.now().strftime('%H:%M:%S'), message), flush=True)


class TaskError(Exception):
    pass


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.hashes, self.threads, self.rate, self.identity = [], [], [], None
        self.identity_depth = 0
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'input' and a.get('name') == 'formhash':
            self.hashes.append(a.get('value', ''))
        if tag == 'a':
            href = a.get('href', '')
            if 'action=logout' in href:
                self.hashes.extend(urllib.parse.parse_qs(urllib.parse.urlsplit(href).query).get('formhash', []))
            if re.fullmatch(r'/?thread-\d+-\d+-\d+\.html', href):
                self.threads.append(urllib.parse.urljoin(BASE, href))
            if a.get('class') == 'vwmy' or ('vwmy' in a.get('class', '').split()):
                self.identity_depth = 1
        if a.get('id') == 'ak_rate':
            self.rate.append(a.get('onclick', ''))

    def handle_endtag(self, tag):
        if tag == 'a':
            self.identity_depth = 0

    def handle_data(self, data):
        if self.identity_depth and data.strip():
            self.identity = (self.identity or '') + data.strip()

    def formhash(self):
        for value in self.hashes:
            if re.fullmatch(r'[a-zA-Z0-9]{6,32}', value):
                return value
        raise TaskError('未取得有效表单令牌，请更新登录 Cookie')


class SameHostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urllib.parse.urljoin(req.full_url, newurl)
        if urllib.parse.urlsplit(url).scheme != 'https' or urllib.parse.urlsplit(url).netloc != 'bbs.125.la':
            raise TaskError('拒绝向外站或非 HTTPS 地址转发登录请求')
        return super().redirect_request(req, fp, code, msg, headers, url)


class Client:
    def __init__(self, cookie):
        self.cookie = cookie
        self.opener = urllib.request.build_opener(SameHostRedirect(), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def request(self, url, data=None, referer=None):
        if urllib.parse.urlsplit(url).netloc != 'bbs.125.la':
            raise TaskError('拒绝非本站业务请求')
        headers = {'Cookie': self.cookie, 'User-Agent': 'Mozilla/5.0', 'Referer': referer or BASE}
        body = urllib.parse.urlencode(data).encode() if data is not None else None
        req = urllib.request.Request(url, data=body, headers=headers)
        try:
            with self.opener.open(req, timeout=15) as response:
                raw = response.read(2 * 1024 * 1024 + 1)
                if len(raw) > 2 * 1024 * 1024:
                    raise TaskError('业务响应超过大小限制')
                return raw.decode(response.headers.get_content_charset() or 'utf-8', errors='replace')
        except TaskError:
            raise
        except Exception:
            raise TaskError('业务网络请求失败或超时') from None


def clean(value):
    return ' '.join(value.split()) if isinstance(value, str) else ''


def public_text():
    fallback = clean(os.getenv("JYLT_LOCAL_TEXT", "感谢分享，很给力！~"))
    if not fallback or len(fallback) > 280 or any(ord(c) < 32 for c in fallback):
        fallback = "感谢分享，很给力！~"
    return random_text([fallback])[0]



def sign_result(text):
    # 兼容 JSON 与 Discuz XML/HTML 包装；仅识别明确业务信息。
    match = re.search(r'\{\s*"status"\s*:\s*-?\d+\s*,\s*"msg"\s*:\s*"(?:[^"\\]|\\.)*"\s*\}', text)
    if not match:
        raise TaskError('签到响应结构无法确认')
    obj = json.loads(match.group())
    message = obj.get('msg', '')
    if any(s in message for s in ('已经签到', '已签到', '已经签过', '今日已签')):
        return 'already'
    if obj.get('status') == 0 and any(s in message for s in ('签到成功', '签到了', '签到完成')):
        return 'success'
    raise TaskError('签到未返回明确成功标志，请检查登录状态和论坛提示')


def run_account(cookie, index, dry, rate):
    stats = dict(total=0, success=0, already=0, skipped=0, failed=0)
    started = time.monotonic()
    def stage(number, name, action):
        before = time.monotonic()
        stats['total'] += 1
        log('账号 {} 阶段 {}：{}'.format(index, number, name))
        try:
            result = action()
            stats[result] += 1
            log('账号 {} 阶段 {}：{}，耗时 {:.2f} 秒'.format(index, number, {'success': '✅ 成功', 'already': '☑️ 已完成', 'skipped': '⏭️ 预演或未开启'}[result], time.monotonic() - before))
            return True
        except Exception as exc:
            stats['failed'] += 1
            message = str(exc) if isinstance(exc, TaskError) else '响应解析或本地处理失败'
            log('账号 {} 阶段 {}：❌ {}，耗时 {:.2f} 秒'.format(index, number, message, time.monotonic() - before))
            return False
    if dry:
        stage(1, '模拟登录页面与令牌读取（无网络）', lambda: 'skipped')
        stage(2, '模拟每日签到（无状态变更）', lambda: 'skipped')
        stage(3, '模拟热门帖评分' if rate else '热门帖评分未开启', lambda: 'skipped')
    else:
        client = Client(cookie)
        state = {}
        def login():
            page = Page(client.request(BASE + 'plugin.php?id=dsu_paulsign:sign'))
            state['hash'] = page.formhash()
            state['threads'] = list(dict.fromkeys(page.threads))
            if page.identity:
                # 输出官方昵称，不输出登录令牌或原始页面。
                identity = clean(page.identity)
                if cookie not in identity and not re.search(r'1[3-9]\d{9}', identity):
                    log('账号 {} 官方昵称：{}'.format(index, identity))
            return 'success'
        if stage(1, '获取登录页面、表单令牌与热门帖', login):
            stage(2, '每日签到', lambda: sign_result(client.request(BASE + 'plugin.php?id=dsu_paulsign:sign&operation=qiandao&infloat=1', {'formhash': state['hash'], 'submit': '1', 'targerurl': '', 'todaysay': '', 'qdxq': 'kx'})))
            if rate:
                reason = public_text()
                if not state['threads']:
                    stage(3, '热门帖评分', lambda: (_ for _ in ()).throw(TaskError('页面没有可评分热门帖，无法确认完成')))
                for n, url in enumerate(state['threads'], 3):
                    def rating(url=url):
                        text = client.request(url)
                        page = Page(text)
                        points = re.search(r'class=["\']showmenu["\']>积分:\s*(\d+)', text)
                        if points:
                            log('账号 {} 积分：{}'.format(index, points.group(1)))
                        params = {}
                        for onclick in page.rate:
                            for key in ('tid', 'pid'):
                                match = re.search(r'(?:[?&])' + key + r'=(\d+)', onclick)
                                if match:
                                    params[key] = match.group(1)
                        if set(params) != {'tid', 'pid'}:
                            raise TaskError('未取得评分帖子参数')
                        params.update(formhash=page.formhash(), referer=url, handlekey='rate', score4='+1', reason=reason)
                        result = client.request(BASE + 'forum.php?mod=misc&action=rate&ratesubmit=yes&infloat=yes&inajax=1', params, url)
                        visible = html.unescape(re.sub(r'<[^>]+>', ' ', result))
                        if '超过限制' in visible:
                            raise TaskError('评分次数超过限制，停止评分')
                        if not any(s in visible for s in ('评分成功', '评分完成')):
                            raise TaskError('评分响应没有明确成功标志')
                        return 'success'
                    if not stage(n, '热门帖评分 +1', rating):
                        break
                    time.sleep(2)
            else:
                stage(3, '热门帖评分未开启', lambda: 'skipped')
    log('账号 {} 统计：总任务 {total}，成功 {success}，已完成 {already}，跳过 {skipped}，失败 {failed}；耗时 {elapsed:.2f} 秒'.format(index, elapsed=time.monotonic()-started, **stats))
    return stats


def notify(body, dry):
    if os.getenv('QINGLONG_NOTIFY', '1').lower() in FALSE:
        return '已关闭'
    if dry:
        log('⏭️ 断网预演通知：' + body)
        return '已模拟（无网络）'
    # 通知模块为可选集成，子进程限制耗时且不回显模块输出。
    code = """import importlib.util, os, pathlib, sys
try:
    import notify
except ImportError:
    notify = None
if notify is None:
    roots = [os.getenv('QINGLONG_NOTIFY_DIR', ''), '/ql/data/scripts', '/ql/scripts']
    for root in roots:
        if not root: continue
        p = pathlib.Path(root) / 'notify.py'
        if p.is_file():
            spec = importlib.util.spec_from_file_location('notify', p)
            notify = importlib.util.module_from_spec(spec)
            sys.path.insert(0, root)
            spec.loader.exec_module(notify)
            break
if notify is None: sys.exit(3)
notify.send(sys.argv[1], sys.argv[2])
"""
    try:
        result = subprocess.run([sys.executable, '-c', code, TITLE, body], capture_output=True, timeout=30)
        if result.returncode == 0:
            return '已发送'
        if result.returncode == 3:
            for root in [os.getenv('QINGLONG_NOTIFY_DIR', ''), '/ql/data/scripts', '/ql/scripts']:
                if root and (Path(root) / 'sendNotify.js').is_file():
                    js = "Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>process.exit(1))"
                    result = subprocess.run(['node', '-e', js, str(Path(root)/'sendNotify.js'), TITLE, body], capture_output=True, timeout=30)
                    return '已发送' if result.returncode == 0 else '发送失败'
        return '不可用或发送失败'
    except Exception:
        return '不可用或发送失败'


def main():
    started = time.monotonic()
    dry = os.getenv('JYLT_DRY_RUN', '').lower() in TRUE
    rate = os.getenv('JYLT_RATE', '0').lower() in TRUE
    accounts = [line.strip() for line in os.getenv('JYLT_Cookie', '').splitlines() if line.strip()]
    log('========== 精易论坛签到 ==========')
    log('🚀 开始时间：' + datetime.datetime.now().isoformat(timespec='seconds'))
    log('运行模式：{}；账号数：{}'.format('断网预演' if dry else '正式', len(accounts)))
    results = []
    config_error = not accounts or any(any(ord(c) < 32 or ord(c) > 255 for c in cookie) for cookie in accounts)
    if config_error:
        log('❌ 配置错误：请设置 JYLT_Cookie，每个非空行一个有效 HTTP Cookie，不含控制字符')
    else:
        _ql_human_log.account_plan(accounts)
        for index, cookie in enumerate(accounts, 1):
            results.append(run_account(cookie, index, dry, rate))
    failed = len(accounts) if config_error else sum(s['failed'] > 0 for s in results)
    passed = 0 if config_error else len(results) - failed
    status = 'configuration-error' if config_error else ('partial-failure' if failed and passed else 'failure' if failed else 'dry-run' if dry else 'success')
    body = '状态：{}；账号总数：{}；成功数：{}；失败数：{}{}'.format(status, len(accounts), passed, failed, '；预演未验证业务' if dry else '')
    footer, _ = random_text(dry_run=dry or status == "configuration-error", timeout=3.0)
    notification = notify(f"{body}\n{footer}", dry)
    totals = {key: sum(s[key] for s in results) for key in ('total', 'success', 'already', 'skipped', 'failed')}
    log('----------------------------------------')
    log(body)
    log('子任务统计：总任务 {total}，成功 {success}，已完成 {already}，跳过 {skipped}，失败 {failed}'.format(**totals))
    log('总耗时：{:.2f} 秒；通知：{}'.format(time.monotonic()-started, notification))
    log('完成时间：{}；最终状态：{}'.format(datetime.datetime.now().isoformat(timespec='seconds'), status))
    _ql_log_print('TASK_SUMMARY=' + json.dumps(dict(status=status, mode='dry-run' if dry else 'live', accounts=len(accounts), successfulAccounts=passed, failedAccounts=failed, tasks=totals, notification=notification), ensure_ascii=False, separators=(',', ':')))
    if not config_error and not failed:
        _ql_log_print('DRY_RUN_OK' if dry else '精易论坛任务成功')
    _ql_log_print('执行完毕~')
    print(footer, flush=True)
    return 1 if config_error or failed else 0


if __name__ == '__main__':
    sys.exit(main())
