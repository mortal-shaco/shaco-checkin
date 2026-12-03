#!/usr/bin/env python3
# name: 鸿星尔克签到与积分查询
# cron: 48 9 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 核验账号配置,查询积分明细,提交会员签到

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = '鸿星尔克签到与积分查询'
_QL_LOG_MODE_VARS = ('ERKE_DRY_RUN',)
_QL_LOG_SCHEMA = (('steps',), ('',), ('accounts',))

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
import builtins
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from fnmatch import fnmatchcase
from hashlib import md5
import inspect
import io
import json
import math
import os
from pathlib import Path
import re
from secrets import randbelow
import subprocess
import sys
import time
from urllib import error, parse, request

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

TITLE = "鸿星尔克签到与积分查询"
BASE_URL = "https://hope.demogic.com/gic-wx-app"
APP_ID = "wxa1f1fa3785a47c7d"
ACCOUNT_FIELDS = {
    "member_id": "memberId", "enterprise_id": "enterpriseId", "unionid": "unionid",
    "openid": "openid", "wx_openid": "wxOpenid",
}
DEFAULT_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 "
    "NetType/WIFI MiniProgramEnv/Windows WindowsWechat/4.0"
)
STEPS = ("核验账号配置", "查询积分明细", "提交会员签到")
STATES = {"success": "✅ 成功", "already_complete": "☑️ 已完成", "skipped": "⏭️ 跳过", "failed": "❌ 失败"}
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
SELECTORS = ("8f2a9a5ae3fed5d4", "2eeae7b152108dae", "erke.py", "scripts/erke.py",
             "comeonbabyy1_qiandao_jiaob_erke.py", "scripts/comeonbabyy1_qiandao_jiaob_erke.py")
BEIJING = timezone(timedelta(hours=8))


class TaskError(Exception):
    pass


class FixedOrigin(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def now():
    return datetime.now(BEIJING)


def log(message):
    _ql_log_print(f"[{now():%H:%M:%S}] {message}", flush=True)


def parse_account(row):
    try:
        data = json.loads(row)
    except (ValueError, RecursionError):
        raise TaskError("每个账号须为单行 JSON 对象") from None
    if not isinstance(data, dict):
        raise TaskError("每个账号须为单行 JSON 对象")
    values = {name: data.get(name) for name in ACCOUNT_FIELDS}
    values["user_agent"] = data.get("user_agent", DEFAULT_AGENT)
    for name, value in values.items():
        if not isinstance(value, str) or not value.strip() or re.search(r"[\x00-\x1f\x7f]", value):
            raise TaskError(f"字段 {name} 缺失或格式无效")
    try:
        values["enterprise_id"].encode("latin-1")
        values["user_agent"].encode("latin-1")
    except UnicodeEncodeError:
        raise TaskError("企业编号或 User-Agent 不是有效的请求头值") from None
    return values


def request_for(account, signing):
    timestamp = now().strftime("%Y-%m-%d %H:%M:%S")
    transaction = APP_ID + timestamp
    nonce = randbelow(10_000_000)
    signature = md5(
        f"timestamp={timestamp}transId={transaction}secret=damogic8888random={nonce}memberId={account['member_id']}".encode()
    ).hexdigest()
    form = {api: account[key] for key, api in ACCOUNT_FIELDS.items()}
    form.update(
        cliqueId="-1", cliqueMemberId="-1", useClique=0 if signing else "0",
        random=nonce, appid=APP_ID, transId=transaction, sign=signature, timestamp=timestamp,
        gicWxaVersion="3.9.56",
        launchOptions=json.dumps({"path": "pages/authorize/authorize", "query": {}, "scene": 1101,
                                  "referrerInfo": {}, "apiCategory": "default"}, separators=(",", ":")),
    )
    if signing:
        form["source"] = "wxapp"
        path, body, content_type = "/sign/member_sign.json", json.dumps(form), "application/json;charset=UTF-8"
    else:
        form.update(currentPage=1, pageSize=5)
        path, body, content_type = "/integral_record.json", parse.urlencode(form), "application/x-www-form-urlencoded"
    return request.Request(BASE_URL + path, method="POST", data=body.encode(), headers={
        "Content-Type": content_type, "User-Agent": account["user_agent"], "sign": account["enterprise_id"],
        "channelEntrance": "wx_app", "xweb_xhr": "1", "Pragma": "no-cache", "Cache-Control": "no-cache",
        "Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "cors", "Sec-Fetch-Dest": "empty",
        "Referer": f"https://servicewechat.com/{APP_ID}/85/page-frame.html", "Accept-Language": "zh-CN,zh;q=0.9",
    })


def receive(opener, req):
    try:
        with opener.open(req, timeout=30) as response:
            if response.getcode() != 200:
                raise TaskError("HTTP 状态未确认成功")
            raw = response.read(1_048_577)
    except error.HTTPError as exc:
        status = exc.code
        if exc.fp is not None:
            exc.close()
        raise TaskError(f"官方接口返回 HTTP {status}") from None
    except (OSError, ValueError):
        raise TaskError("网络请求未取得回执") from None
    if len(raw) > 1_048_576:
        raise TaskError("接口回执超过大小限制")
    try:
        response = json.loads(raw)
    except (ValueError, RecursionError):
        raise TaskError("官方回执不是有效 JSON") from None
    if not isinstance(response, dict):
        raise TaskError("官方回执结构异常")
    return response


def points_receipt(response):
    detail = response.get("response")
    if not isinstance(detail, dict):
        raise TaskError("积分回执缺少数据")
    total = detail.get("accumulatPoints")
    frozen = detail.get("frozenPoints")
    if not all(type(value) in (int, float) and math.isfinite(value) for value in (total, frozen)):
        raise TaskError("累计积分或冻结积分无效")
    message = f"累计积分 {total:g}，冻结积分 {frozen:g}，可用积分 {total - frozen:g}"
    page = detail.get("page")
    count = page.get("totalCount") if isinstance(page, dict) else None
    if type(count) is int and count >= 0:
        message += f"，积分记录数 {count}"
    return message


def read_receipt(response, signing):
    code = str(response.get("code", "")).strip()
    message = response.get("message") or response.get("msg") or ""
    if response.get("success") is False or response.get("error"):
        raise TaskError("业务接口明确返回失败")
    if signing and code == "1001":
        if not message or (isinstance(message, str) and "已签到" in message and not re.search("未|失败|不能", message)):
            return "already_complete", "官方确认今日已签到"
        raise TaskError("签到回执未明确确认已签到")
    if code not in {"0000", "0", "200"}:
        raise TaskError("官方业务码未确认成功")
    if signing:
        return "success", "官方确认会员签到成功"
    return "success", points_receipt(response)


def public_identity(response, account):
    detail = response.get("response")
    for item in (response, detail):
        if not isinstance(item, dict):
            continue
        for name in ("nickname", "nickName", "username", "displayName", "publicUid"):
            value = item.get(name)
            if type(value) not in (str, int):
                continue
            text = str(value)
            if (0 < len(text) <= 80 and not re.search(r"[\x00-\x1f\x7f]|(?<!\d)1[3-9]\d{9}(?!\d)|\S+@\S+", text)
                    and not any(account[key] in text for key in ACCOUNT_FIELDS)):
                return text
    return ""


def run_account(index, size, row, dry, used, opener):
    start = time.monotonic()
    outcome = {}
    account = None
    duplicate = False
    log(f"==== 账号 {index}/{size} 开始 ====")
    for number, name in enumerate(STEPS, 1):
        phase_started = time.monotonic()
        log(f"账号 {index} · 阶段 {number}/{len(STEPS)} {name} · 开始")
        try:
            if number == 1:
                account = parse_account(row)
                identity = account["enterprise_id"], account["member_id"]
                duplicate = identity in used
                used.add(identity)
                flag, detail = "success", "字段格式验证通过"
            elif account is None:
                flag, detail = "skipped", "账号配置校验失败"
            elif duplicate:
                flag, detail = "skipped", "同企业的会员已纳入本轮"
            elif dry:
                request_for(account, signing=number == 3)
                flag, detail = "skipped", "请求参数可构造，断网预演未发送"
            else:
                signing = number == 3
                response = receive(opener, request_for(account, signing))
                flag, detail = read_receipt(response, signing)
                if official_name := public_identity(response, account):
                    detail = f"官方账号 {official_name} · {detail}"
        except TaskError as exc:
            flag, detail = "failed", str(exc)
        except (ValueError, OverflowError):
            flag, detail = "failed", "账号参数或回执字段超出支持范围"
        step = STEPS[number - 1]
        outcome[step] = (flag, detail)
        log(f"账号 {index} · 阶段 {number}/{len(STEPS)} {step} · {STATES[flag]} · {detail} · "
            f"耗时 {time.monotonic() - phase_started:.2f} 秒")
        log(f"📊 账号 {index} · 进度 {number}/{len(STEPS)} ({100 * number / len(STEPS):.1f}%)")
    elapsed = time.monotonic() - start
    counts = count_outcomes(outcome.values())
    for line in counts_lines(f"账号 {index} 结果", counts):
        log(line)
    log(f"==== 账号 {index} 结束 · 耗时 {elapsed:.2f} 秒 ====")
    return outcome, elapsed


def count_outcomes(outcomes):
    values = dict.fromkeys(STATES, 0)
    for flag, _ in outcomes:
        values[flag] += 1
    return values


def counts_lines(title, counts):
    return [f"📊 {title} · 总数 {sum(counts.values())}",
            *(f"{STATES[flag]} {counts[flag]}" for flag in STATES)]


NOTIFY = '''import importlib.util
from pathlib import Path
import sys
file, title = sys.argv[1:]
if file:
    sys.path.insert(0, str(Path(file).parent))
    spec = importlib.util.spec_from_file_location("ql_erke_notify", file)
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
    if "QINGLONG_NOTIFY_SCRIPTS" in env:
        patterns = re.split(r"[,;\s]+", env["QINGLONG_NOTIFY_SCRIPTS"])
        if not any(fnmatchcase(name, pattern) for name in SELECTORS for pattern in patterns if pattern):
            return "未选中"
    if dry:
        log(body.replace("\n", " | "))
        return "断网预演"
    panel = getattr(getattr(builtins, "QLAPI", None), "systemNotify", None)
    if callable(panel):
        try:
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                sent = panel(TITLE, body)
                if inspect.isawaitable(sent):
                    sent = asyncio.run(sent)
            return "已发送" if sent is not False else "通知失败"
        except Exception:
            return "通知失败"
    paths = [Path(__file__).resolve().parent, Path("/ql/data/scripts"), Path("/ql/scripts")]
    if directory := env.get("QINGLONG_NOTIFY_DIR"):
        paths.insert(0, Path(directory))
    candidates = [str(root / "notify.py") for root in paths if (root / "notify.py").is_file()] + [""]
    child_env = {k: v for k, v in env.items() if not k.startswith("ERKE_")}
    for script in candidates:
        try:
            run = subprocess.run([sys.executable, "-c", NOTIFY, script, TITLE], input=body, text=True,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, env=child_env)
        except (OSError, subprocess.TimeoutExpired):
            return "通知失败"
        if run.returncode != 3:
            return "已发送" if run.returncode == 0 else "通知失败"
    for folder in paths:
        script = folder / "sendNotify.js"
        if not script.is_file():
            continue
        js = """
const fs = require('node:fs');
const {sendNotify} = require(process.argv[1]);
Promise.resolve().then(() => sendNotify(process.argv[2], fs.readFileSync(0, 'utf8')))
  .then(result => { if (result === false) process.exitCode = 1; })
  .catch(() => { process.exitCode = 1; });
"""
        try:
            run = subprocess.run(["node", "-e", js, str(script), TITLE], input=body, text=True, env=child_env,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
            return "已发送" if run.returncode == 0 else "通知失败"
        except (OSError, subprocess.TimeoutExpired):
            return "通知失败"
    return "通知组件不可用"


def main(env=None, opener=None):
    env = os.environ if env is None else env
    started = time.monotonic()
    raw = env.get("ERKE_DRY_RUN", "0").strip().lower()
    dry = raw in ENABLED
    rows = [row for row in env.get("ERKE_ACCOUNTS", "").splitlines() if row.strip()]
    log("=" * 58)
    log(f"📋 {TITLE} · 开始时间 {now():%Y-%m-%d %H:%M:%S} · {'断网预演' if dry else '正式执行'} · 账号数 {len(rows)}")
    config_error = None
    if raw not in ENABLED | DISABLED:
        config_error = "ERKE_DRY_RUN 须为布尔开关"
    elif not rows:
        config_error = "请填写 ERKE_ACCOUNTS，每个非空行一个账号"
    if config_error:
        log(f"❌ {config_error}")
    used = set()
    results = []
    if not config_error:
        opener = opener or request.build_opener(FixedOrigin(), request.ProxyHandler({}))
        _ql_human_log.account_plan(rows)
        for index, row in enumerate(rows, 1):
            results.append(run_account(index, len(rows), row, dry, used, opener))
    failures = sum(any(flag == "failed" for flag, _ in report.values()) for report, _ in results)
    signed = sum(report[STEPS[-1]][0] == "success" for report, _ in results)
    details = {step: count_outcomes(report[step] for report, _ in results) for step in STEPS}
    totals = count_outcomes(item for report, _ in results for item in report.values())
    status = ("configuration-error" if config_error else "partial-failure" if 0 < failures < len(results)
              else "failure" if failures else "dry-run" if dry else "success")
    exit_code = int(bool(config_error or failures))
    lines = [f"账号 {len(rows)} · 签到成功 {signed} · 执行失败 {failures} · 状态 {status}",
             *counts_lines("全任务统计", totals)]
    if config_error:
        lines.append(f"❌ {config_error}")
    for index, (report, elapsed) in enumerate(results, 1):
        lines.append(f"账号 {index} · 耗时 {elapsed:.2f} 秒")
        lines.extend(f"{step} · {STATES[flag]} · {message}" for step, (flag, message) in report.items())
    footer, _ = random_text(dry_run=dry or bool(config_error), timeout=3.0)
    delivery = notify(env, "\n".join([*lines, footer]), dry or bool(config_error))
    log("=" * 58)
    for line in lines:
        log(line)
    elapsed = time.monotonic() - started
    log(f"完成时间 {now():%Y-%m-%d %H:%M:%S} · 总耗时 {elapsed:.2f} 秒 · 通知 {delivery} · 最终状态 {status}")
    summary = {
        "task": TITLE, "status": status, "mode": "dry-run" if dry else "live", "accounts": len(rows),
        "success": signed, "failed": failures, "task_details": details,
        "steps": {**totals, "alreadyComplete": totals["already_complete"]},
        "notification": delivery, "elapsedSeconds": round(elapsed, 3), "exitCode": exit_code,
    }
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
