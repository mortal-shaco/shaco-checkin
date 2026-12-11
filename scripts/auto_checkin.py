#!/usr/bin/env python3
# name: 厦门大学畅课自动签到
# cron: */2 8-18 * * 1-5
# qinglong-notification-tasks: 会话与课程,点名状态
# SPDX-License-Identifier: MIT
# Copyright (c) spicysuimai / XMU-AC contributors
"""厦门大学畅课本人点名状态查询（只读）。

源自 spicysuimai/XMU-AC 的 auto_checkin.py；青龙维护版改为有界只读查询，
数字/二维码/位置签到请本人在厦门大学企业微信数字化教学平台按课堂要求完成。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = '厦门大学畅课自动签到'
_QL_LOG_MODE_VARS = ('XMU_AC_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('',), ('accounts', 'accountTotal'))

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


from datetime import datetime, timedelta, timezone
import builtins
import fnmatch
import importlib
from importlib.util import find_spec
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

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

TRUE, FALSE = {'1','true','yes','on'}, {'0','false','no','off'}
BEIJING = timezone(timedelta(hours=8), 'Asia/Shanghai')
COUNTS = ('total','success','alreadyComplete','skipped','failed')


class Failure(Exception):
    pass


class ServiceStop(Failure):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ServiceStop('学校要求跳转，请在官方入口检查本人登录')


def log(message):
    _ql_log_print(f'[{datetime.now(BEIJING):%H:%M:%S}] {message}', flush=True)


def flag(name, default=False):
    value=os.getenv(name,'').strip().lower()
    if not value:
        return default
    if value not in TRUE | FALSE:
        raise Failure(f'{name} 开关值无效')
    return value in TRUE


def timeout_config(name, bottom):
    try:
        value=float(os.getenv(name,'15'))
    except ValueError:
        raise Failure(f'{name} 需要秒数') from None
    if not bottom<=value<=120:
        raise Failure(f'{name} 超出允许范围')
    return value


def read_json(request,timeout,*,allow_rows=False):
    def guard(code,message=''):
        if str(code) in {'401','403','429'} or re.search(
            r'验证码|安全验证|人机验证|验证失败|(?:操作|请求|访问)(?:过于)?频繁|风控|限流|未登录|请(?:先)?登录|登录过期|captcha|challenge|rate[ _-]?limit|too many requests',
            message,re.I,
        ):
            raise ServiceStop('校方要求重新登录、验证或暂停请求，请回官方入口')
    try:
        with build_opener(NoRedirect()).open(request,timeout=timeout) as response:
            guard(response.status)
            if response.status!=200:
                raise Failure(f'校方接口 HTTP {response.status}')
            raw=response.read(1_048_577)
    except HTTPError as error:
        guard(error.code)
        raise Failure(f'校方接口 HTTP {error.code}，未确认查询结果') from None
    except (URLError,OSError):
        raise Failure('校方 HTTPS 连接失败或超时，请在官方入口核对') from None
    if len(raw)>1_048_576:
        raise Failure('校方响应超出安全读取上限')
    if raw.lstrip().startswith(b'<'):
        raise ServiceStop('校方返回网页，请在官方入口检查身份或验证')
    try:
        payload=json.loads(raw)
    except (ValueError,UnicodeError,RecursionError):
        guard(None,raw[:180].decode(errors='replace'))
        raise Failure('校方接口未返回有效查询回执') from None
    if allow_rows and isinstance(payload,list):
        sections=payload
    elif isinstance(payload,dict):
        sections=(payload,payload.get('data'))
    else:
        raise Failure('校方接口返回数据结构无效')
    for part in sections:
        if not isinstance(part,dict):
            continue
        guard(part.get('code'))
        guard(part.get('errcode'), str(part.get('message') or part.get('msg') or part.get('errmsg') or ''))
        if part.get('requires_verification') is True:
            raise ServiceStop('校方要求验证，请回官方入口')
    return payload


from uuid import NAMESPACE_URL, uuid5

TITLE = '厦门大学畅课自动签到'
CATALOG = 'f0ed23d57cf865a3'
OLD_FILENAME = 'auto_checkin.py'
CRON_QUERY = 'XMU_AC_DRY_RUN'
GATE_ENV = 'XMU_AC_CHECKIN_GATE'
ORIGIN = 'https://lnt.xmu.edu.cn'
# 课程列表里的 absent / on_call_fine 是本人状态；详情接口的 in_progress / finished 是点名本身状态。
ACTIVE = {'active','on_going','on_coming','started','in_progress','waiting','pending','not_started','absent'}
ENDED = {'finished','expired','closed','on_personal_leave'}
SIGNED_STUDENT_STATUS = 'on_call_fine'
NOTIFY_TASKS = ('会话与课程', '点名状态')


def count_config(name,default,low,high):
    try:
        value=int(os.getenv(name,str(default)))
    except ValueError:
        raise Failure(f'{name} 需要整数秒') from None
    if not low<=value<=high:
        raise Failure(f'{name} 超出允许范围')
    return value


def lines(name):
    return [row.strip() for row in os.getenv(name,'').splitlines() if row.strip() and not row.lstrip().startswith('#')]


def cached_cookie(student):
    directory=Path(os.getenv('XMU_AC_SESSION_DIR') or Path(__file__).resolve().parent/'.xmu_ac_sessions')
    digest=uuid5(NAMESPACE_URL,'xmu-ac:'+student).hex[:16]
    cache=directory/f'session_{digest}.json'
    try:
        if cache.is_symlink() or not cache.is_file() or cache.stat().st_mode & 0o077:
            return ''
        if cache.stat().st_size>65_536:
            return ''
        with cache.open(encoding='utf-8') as stream:
            rows=json.load(stream)
    except (OSError,ValueError,RecursionError):
        return ''
    if not isinstance(rows,list):
        return ''
    pairs=[]
    for row in rows:
        if not isinstance(row,dict) or not isinstance(row.get('domain'),str):
            continue
        domain=row['domain'].lstrip('.').lower()
        if domain not in ('lnt.xmu.edu.cn','xmu.edu.cn') or row.get('path') not in (None,'/','/api','/api/'):
            continue
        expires=row.get('expires')
        if expires is not None and (type(expires) not in (int,float) or expires<=time.time()):
            continue
        name,value=row.get('name'),row.get('value')
        if isinstance(name,str) and isinstance(value,str) and cookie_header(f'{name}={value}'):
            pairs.append(f'{name}={value}')
    return '; '.join(pairs)


def cookie_header(header):
    if not re.fullmatch(r'[ -~]+',header):
        return False
    fields = [pair.strip() for pair in header.strip(';').split(';') if pair.strip()]
    return bool(fields) and all(re.fullmatch(r'[^=;\s]+=[^;\r\n]+',field) for field in fields)


def config():
    rosters=[]
    by_student=set()
    cookies=set()
    for row in lines('XMU_AC_SESSION_COOKIES'):
        label, marker, value = row.partition('|')
        if marker and '=' not in label:
            sid=label.strip()
            value=value.strip()
        else:
            sid=''
            value=row
        if not cookie_header(value):
            raise Failure('XMU_AC_SESSION_COOKIES 需要本人完整 Cookie')
        key=tuple(sorted(pair.strip() for pair in value.split(';') if pair.strip()))
        if key in cookies or (sid and sid in by_student):
            continue
        cookies.add(key)
        if sid:
            by_student.add(sid)
        rosters.append(value)
    known_ids=[]
    for row in lines('XMU_AC_ACCOUNTS'):
        user,marker,password=row.partition('|')
        if not marker or not user.strip() or not password.strip():
            raise Failure('旧名册需每行填写 学号|密码')
        known_ids.append(user.strip())
    legacy_ids, legacy_passwords = lines('STUDENT_ID'), lines('PASSWORD')
    if len(legacy_ids)!=len(legacy_passwords):
        raise Failure('旧 STUDENT_ID 与 PASSWORD 必须逐行对应')
    known_ids.extend(legacy_ids)
    read_cache=flag('XMU_AC_PERSIST_COOKIE',True)
    for sid in dict.fromkeys(known_ids):
        if sid in by_student:
            continue
        supplied=cached_cookie(sid) if read_cache else ''
        if supplied:
            cookie_key=tuple(sorted(piece.strip() for piece in supplied.split(';') if piece.strip()))
            if cookie_key in cookies:
                continue
            cookies.add(cookie_key)
        rosters.append(supplied)
    if not rosters:
        raise Failure('请提供本人畅课会话 XMU_AC_SESSION_COOKIES 或旧名册对应的已登录会话')
    poll=count_config('XMU_AC_POLL_SECONDS',0,0,86400)
    interval=count_config('XMU_AC_INTERVAL',15,1,600)
    # 兼容旧门控开关：仅作记录与提示，本维护版不代为提交数字/GPS 签到。
    gate=flag(GATE_ENV,True)
    return rosters,timeout_config('XMU_AC_TIMEOUT',3),(poll,interval),gate


class Portal:
    def __init__(self,cookie,timeout):
        self.cookie=cookie
        self.timeout=timeout

    def read(self,path,body=None):
        headers={'Cookie':self.cookie,'Accept':'application/json'}
        data=None
        if body is not None:
            headers['Content-Type']='application/json'
            data=json.dumps(body,separators=(',',':')).encode()
        return read_json(Request(ORIGIN+path,headers=headers,data=data),self.timeout,allow_rows=True)

    def profile(self):
        value=self.read('/api/profile')
        if not isinstance(value,dict):
            raise Failure('平台未返回本人身份信息')
        ident=str(value.get('id') or '')
        if not re.fullmatch(r'[0-9]{1,21}',ident):
            raise Failure('本人会话未返回可确认的校内身份编号')
        raw=value.get('name') or value.get('user_name') or value.get('nickname') or value.get('user_no')
        if isinstance(raw,str) and raw.strip():
            identity=raw.strip()
        else:
            identity=f'UID {ident}'
        return ident,identity

    def courses(self):
        semester=self.read('/api/current-semester-info')
        if not isinstance(semester,dict):
            raise Failure('未收到实际学期回执')
        term,year=semester.get('semester'),semester.get('academic_year')
        term=term.get('id') if isinstance(term,dict) else None
        year=year.get('id') if isinstance(year,dict) else None
        if not all(re.fullmatch(r'[0-9]{1,21}',str(item)) for item in (term,year)):
            raise Failure('当前学期字段不足，无法核对本人课程')
        payload={'conditions':{'semester_id':[str(term)],'academic_year_id':[str(year)],
                 'keyword':'','classify_type':'recently_started','display_studio_list':False},
                 'fields':'id,name,display_name','page':1,'page_size':30,'showScorePassedStatus':False}
        result=self.read('/api/my-courses',payload)
        courses=pick_rows(result,'courses')
        ids=[]
        for item in courses:
            ident=str(item.get('id') or '')
            if not re.fullmatch(r'[0-9]{1,21}',ident):
                raise Failure('课程列表含未确认的课程编号')
            ids.append(ident)
        return list(dict.fromkeys(ids))

    def rollcalls(self,course,student):
        return pick_rows(self.read(f'/api/course/{course}/student/{student}/rollcalls?page=1&page_size=20'),'rollcalls')


def pick_rows(response,key):
    rows=response.get(key,response.get('data')) if isinstance(response,dict) else response
    if not isinstance(rows,list) or any(not isinstance(item,dict) for item in rows):
        raise Failure('校方列表缺少可核对的记录')
    return rows


def closed_at(raw):
    if not isinstance(raw,str):
        return False
    try:
        finished=datetime.fromisoformat(raw.replace('Z','+00:00'))
    except ValueError:
        return False
    if finished.tzinfo is None:
        finished=finished.replace(tzinfo=timezone.utc)
    return finished<=datetime.now(timezone.utc)


def entries(cookie,timeout,mode,gate):
    portal=Portal(cookie,timeout)
    student,identity=portal.profile()
    log(f'✅ 本人会话已确认，身份 {identity}')
    courses=portal.courses()
    log(f'✅ 当前学期确认 {len(courses)} 门本人课程')
    poll,interval=mode
    deadline=time.monotonic()+poll
    seen={}
    while True:
        for number,course in enumerate(courses,1):
            for rollcall in portal.rollcalls(course,student):
                ident=str(rollcall.get('id') or rollcall.get('rollcall_id') or '')
                if not re.fullmatch(r'[0-9]{1,21}',ident):
                    continue
                key=(number,ident)
                # 优先本人 rollcall_status；缺省时再看点名级 status。
                state=rollcall.get('rollcall_status') or rollcall.get('status')
                kind=rollcall_label(rollcall)
                label=f'课程 {number} {kind}点名'
                if state==SIGNED_STUDENT_STATUS:
                    seen[key]=(label,'alreadyComplete','校方已确认本人签到')
                elif state in ENDED or closed_at(rollcall.get('end_time')):
                    seen[key]=(label,'skipped','校方点名已结束或已有请假记录')
                elif state in ACTIVE:
                    tip=('请本人在厦门大学企业微信数字化教学平台按课堂指示完成'
                         + ('；旧门控开关已记录，本脚本不代提交' if gate else '；旧门控已关闭，本脚本仍不代提交'))
                    seen[key]=(label,'manual',tip)
        remaining=deadline-time.monotonic()
        if remaining<=0 or not courses:
            break
        log(f'⏳ 一轮本人点名查询完成，已取得 {len(seen)} 条状态')
        time.sleep(min(interval,remaining))
    return [('学期及课程','success',f'读取 {len(courses)} 门本人课程'),
            *(seen.values() or [('点名查询','skipped','当前未读到本人可操作点名')])]


def rollcall_label(rollcall):
    if rollcall.get('is_radar'):
        return 'GPS'
    if rollcall.get('is_number'):
        return '数字'
    if rollcall.get('is_qr'):
        return '二维码'
    return ''


def empty_task_details():
    return {name: {'success': 0, 'already_complete': 0, 'skipped': 0, 'failed': 0} for name in NOTIFY_TASKS}


def bump_task(details, name, kind):
    bucket = details.setdefault(name, {'success': 0, 'already_complete': 0, 'skipped': 0, 'failed': 0})
    mapped = {'alreadyComplete': 'already_complete'}.get(kind, kind)
    if mapped not in bucket:
        mapped = 'failed'
    bucket[mapped] += 1


def panel_notify():
    panel = globals().get('QLAPI') or getattr(builtins, 'QLAPI', None)
    if panel is None:
        for module_name in ('QLAPI', 'qlapi'):
            try:
                module = importlib.import_module(module_name)
            except (Exception, SystemExit):
                continue
            panel = getattr(module, 'QLAPI', module)
            if callable(getattr(panel, 'systemNotify', None)):
                break
    return getattr(panel, 'systemNotify', None) if panel is not None else None


def send_notice(body, dry):
    switch=os.getenv('QINGLONG_NOTIFY','').strip().lower()
    configured=os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    names=(CATALOG,OLD_FILENAME,Path(__file__).name,'scripts/'+Path(__file__).name,'scripts/auto_checkin.py','candidate.py')
    selected=any(fnmatch.fnmatchcase(name,pattern) for name in names for pattern in re.split(r'[;,\s]+',configured or '') if pattern)
    if switch in FALSE:
        return 'disabled'
    if switch in ('','auto') and configured is not None and not selected:
        return 'disabled'
    if switch in ('','auto') and configured is None:
        # listed-only 默认：未配置名单时不强制推送
        return 'disabled'
    if dry:
        return 'dry-run'
    sender = panel_notify()
    if callable(sender):
        try:
            result = sender(TITLE, body)
            if result is False or (
                isinstance(result, dict)
                and (result.get('success') is False or result.get('code') not in {None, 0, 200, '0', '200'})
            ):
                return 'failed'
            return 'sent'
        except (OSError, RuntimeError, TypeError, ValueError):
            pass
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
            return 'unavailable'
        code=('Promise.resolve().then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3]))'
              '.catch(() => {process.exitCode=1})')
        command=['node','-e',code,str(script.resolve()),TITLE,body]
    try:
        result=subprocess.run(command,timeout=20,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except (OSError,subprocess.TimeoutExpired):
        return 'failed'
    return 'sent' if result.returncode==0 else 'failed'




def run_account(index, total, token, timeout, mode, dry, gate):
    started=time.monotonic()
    results=dict.fromkeys(COUNTS,0)
    details=empty_task_details()
    stopped=False
    began=time.monotonic()
    log(f'==== 账号 {index}/{total} 开始 ====')
    log(f'🔹 账号 {index} · 阶段 1 校方会话与计划 开始')
    try:
        if dry:
            stages=[
                ('会话与课程','skipped',f'断网预演，已检查本人会话与门控配置（XMU_AC_CHECKIN_GATE={"开" if gate else "关"}）'),
                ('点名状态','skipped','断网预演，不扫描、不提交签到'),
            ]
        elif not token:
            stages=[('会话与课程','manual','请在官方平台正常登录，提供本人畅课会话 Cookie')]
        else:
            stages=entries(token,timeout,mode,gate)
    except ServiceStop as error:
        stopped=True
        stages=[('会话与课程','failed',str(error))]
    except Failure as error:
        stages=[('会话与课程','failed',str(error))]
    manual=0
    for position,(label,kind,message) in enumerate(stages,1):
        if position>1:
            began=time.monotonic()
            log(f'🔹 账号 {index} · 阶段 {position} {label} 开始')
        raw_kind=kind
        if kind=='manual':
            manual+=1
            kind='skipped'
        results['total']+=1
        results[kind]+=1
        task_name = NOTIFY_TASKS[0] if position == 1 or label in {'学期及课程', '会话与课程', '校方会话与计划'} else NOTIFY_TASKS[1]
        if label in NOTIFY_TASKS:
            task_name = label
        bump_task(details, task_name, kind if raw_kind != 'manual' else 'skipped')
        icon={'success':'✅','alreadyComplete':'☑️','skipped':'⏭️','failed':'❌'}[kind]
        log(f'{icon} 账号 {index} · 阶段 {position} {label} {message}，耗时 {time.monotonic()-began:.2f} 秒')
    log(f'账号 {index} 统计：总任务 {results["total"]}，成功 {results["success"]}，已完成 {results["alreadyComplete"]}，'
        f'跳过 {results["skipped"]}，失败 {results["failed"]}，需本人操作 {manual}，耗时 {time.monotonic()-started:.2f} 秒')
    log(f'==== 账号 {index}/{total} 完成 ====')
    return results, details, stopped, manual


def merge_task_details(rows):
    merged = empty_task_details()
    for details in rows:
        for name in NOTIFY_TASKS:
            for key in ('success', 'already_complete', 'skipped', 'failed'):
                merged[name][key] += details.get(name, {}).get(key, 0)
    return merged


def main():
    begun=time.monotonic()
    started_local=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    started=datetime.now(BEIJING).isoformat(timespec='seconds')
    dry=os.getenv(CRON_QUERY,'0').strip().lower() in TRUE
    config_error=None
    stopped=False
    gate=True
    accounts,results,detail_rows=[],[],[]
    manual_count=unrun=manual_accounts=0
    timeout=15.0
    mode=(0,15)
    log(f'==== {TITLE} 开始 ====')
    log(f'开始时间：{started_local}')
    try:
        dry=flag(CRON_QUERY)
        accounts,timeout,mode,gate=config()
    except Failure as error:
        config_error=str(error)
        log(f'运行模式：{"断网预演" if dry else "正式执行"}')
        log('账号数量：0')
        log(f'❌ 配置错误：{error}')
    else:
        log(f'运行模式：{"断网预演" if dry else "正式执行"}')
        log(f'账号数量：{len(accounts)}')
        log(f'参数：timeout={timeout}s interval={mode[1]}s poll_seconds={mode[0]} XMU_AC_CHECKIN_GATE={"开" if gate else "关"}（只读，不代提交）')
        _ql_human_log.account_plan(accounts)
        total=len(accounts)
        for index,token in enumerate(accounts,1):
            if stopped:
                unrun+=1
                log(f'==== 账号 {index}/{total} 开始 ====')
                log(f'⏭️ 账号 {index} 校方要求验证或限流，停止后续请求')
                log(f'==== 账号 {index}/{total} 完成 ====')
                continue
            stats,details,stopped,manual=run_account(index,total,token,timeout,mode,dry,gate)
            results.append(stats)
            detail_rows.append(details)
            manual_count+=manual
            manual_accounts+=bool(manual and not stats['failed'])
            if index % 10 == 0 or index == total:
                log(f'📊 账号进度：{index}/{total}（{100 * index / total:.1f}%）')
    failed=sum(bool(item['failed']) for item in results)
    good=len(results)-failed
    success=0 if dry else good-manual_accounts
    stats={key:sum(result[key] for result in results) for key in COUNTS}
    task_details=merge_task_details(detail_rows) if detail_rows else empty_task_details()
    if config_error:
        for name in NOTIFY_TASKS:
            task_details[name]['failed'] = 1
    status=('configuration-error' if config_error else 'partial-failure' if failed and success else
            'failure' if failed else 'dry-run' if dry else 'manual-action-required' if manual_count else 'success')
    code=2 if config_error else int(bool(failed or manual_count))
    footer,_=random_text(dry_run=dry or stopped)
    body_lines=[
        f'账号统计 · 总数：{len(accounts)} · 成功 {success} · 失败 {failed} · 预演 {good if dry else 0} · 跳过 {unrun} · 待本人操作 {manual_accounts}',
        f'任务统计 · 总数：{stats["total"]} · 成功 {stats["success"]} · 已完成 {stats["alreadyComplete"]} · 跳过 {stats["skipped"]} · 失败 {stats["failed"]} · 人工待办 {manual_count}',
        f'旧门控 XMU_AC_CHECKIN_GATE：{"开" if gate else "关"}（维护版只读查询，不代提交签到）',
    ]
    for name in NOTIFY_TASKS:
        counts=task_details[name]
        body_lines.append(
            f'{name} · 成功 {counts["success"]} · 已完成 {counts["already_complete"]} · 跳过 {counts["skipped"]} · 失败 {counts["failed"]}'
        )
    if config_error:
        body_lines.append(f'配置错误：{config_error}')
    body_lines.append(f'最终状态：{status}')
    body='\n'.join(body_lines)
    try:
        notice='disabled' if '--no-notify' in sys.argv[1:] else send_notice(f'{body}\n{footer}',dry)
    except (OSError,ValueError,RuntimeError):
        notice='failed'
    finished_local=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    finished=datetime.now(BEIJING).isoformat(timespec='seconds')
    elapsed=round(time.monotonic()-begun,3)
    log('📊 === 汇总统计 ===')
    log(f'任务统计 · 总数：{stats["total"]}')
    for name in NOTIFY_TASKS:
        counts=task_details[name]
        log(f'  {name} · 成功 {counts["success"]} · 已完成 {counts["already_complete"]} · 跳过 {counts["skipped"]} · 失败 {counts["failed"]}')
    log(f'账号统计 · 总数：{len(accounts)}')
    log(f'✅ 成功：{success}')
    log(f'❌ 失败：{failed}')
    if dry:
        log(f'🧪 预演：{good}')
    log(f'⏱️ 总耗时：{elapsed:.2f} 秒')
    log(f'完成时间：{finished_local}')
    final_label={'configuration-error':'配置错误','dry-run':'断网预演','manual-action-required':'待本人操作',
                 'partial-failure':'部分失败','failure':'失败','success':'成功'}.get(status,status)
    log(f'最终状态：{final_label}')
    log(f'通知状态：{notice}')
    summary=dict(status=status,mode='dry-run' if dry else 'live',accounts=len(accounts),success=success,failed=failed,
                 skippedAccounts=unrun,manualActions=manual_count,manualAccounts=manual_accounts,dryRunPassed=good if dry else 0,
                 tasks=stats,task_details=task_details,startedAt=started,finishedAt=finished,notification=notice,
                 elapsedSeconds=elapsed,exitCode=code,checkinGate=gate)
    legacy_status={'configuration-error':'CONFIG_ERROR','dry-run':'DRY_RUN_SUCCESS','manual-action-required':'MANUAL_ACTION_REQUIRED'}
    summary.update(catalogId='f0ed23d57cf865a3',task='厦门大学畅课自动签到',accountTotal=len(accounts),
                   accountSuccess=success,accountFailed=failed,taskSuccess=stats['success'],
                   taskAlreadyComplete=stats['alreadyComplete'],taskSkipped=stats['skipped'],taskFailed=stats['failed'],
                   dryRun=dry,finalStatus=legacy_status.get(status,status.replace('-','_').upper()),notifyStatus=notice)
    if config_error:
        summary['configError']=config_error
    _ql_log_print('TASK_SUMMARY='+json.dumps(summary,ensure_ascii=False,separators=(',',':')))
    print(footer)
    return code


if __name__=='__main__':
    sys.exit(main())
