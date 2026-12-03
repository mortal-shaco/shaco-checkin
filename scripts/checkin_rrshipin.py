#!/usr/bin/env python3
# name: 人人视频日常
# cron: 14 10 * * *
# SPDX-License-Identifier: MIT
"""独立维护的人人视频签到及积分查询。接口事实及来源详见脚本文档。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = '人人视频日常'
_QL_LOG_MODE_VARS = ('RRSHIPIN_DRY_RUN',)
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

TITLE = '人人视频日常'
ORIGIN = 'https://api.qwdjapp.com'
SESSION_FIELDS = {'clientVersion', 'clientType', 'token', 'aliId', 'st'}
TRUE, FALSE = {'1', 'true', 'yes', 'on'}, {'0', 'false', 'no', 'off'}
COUNTS = ('total', 'success', 'already', 'skipped', 'failed')


class TaskError(Exception):
    pass


class SessionStop(TaskError):
    pass


class BlockRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise SessionStop('人人视频要求跳转，请在官方 App 检查登录')


def log(message):
    _ql_log_print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


def timestamp():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def load_config():
    flag = os.getenv('RRSHIPIN_DRY_RUN', '0').strip().lower()
    if flag not in TRUE | FALSE:
        raise TaskError('RRSHIPIN_DRY_RUN 开关值无效')
    raw_ids = os.getenv('RRSHIPIN_TASK_IDS', '').strip()
    task_ids = list(dict.fromkeys(part.strip() for part in raw_ids.split(','))) if raw_ids else []
    if any(not re.fullmatch(r'[0-9]{1,24}', ident) for ident in task_ids):
        raise TaskError('RRSHIPIN_TASK_IDS 需要以逗号分隔的数字任务编号')
    rows = [row.strip() for row in os.getenv('COOKIE_RRShiPin', '').splitlines() if row.strip()]
    if not rows:
        raise TaskError('请配置本人人人视频的 COOKIE_RRShiPin')
    accounts, seen_tokens = [], set()
    for row in rows:
        parsed = {}
        for item in row.strip(';').split(';'):
            name, sep, value = item.strip().partition('=')
            name, value = name.strip(), value.strip()
            if not sep or name not in SESSION_FIELDS or name in parsed or not re.fullmatch(r'[ -~]+', value):
                parsed.clear()
                break
            parsed[name] = value
        if parsed.keys() != SESSION_FIELDS:
            accounts.append(None)
        elif parsed['token'] not in seen_tokens:
            seen_tokens.add(parsed['token'])
            accounts.append(parsed)
    return accounts, task_ids


def guard(code, message=''):
    if str(code) in {'401', '403', '429'} or re.search(
        r'验证码|安全验证|验证后|验证失败|(?:请求|访问|操作)(?:过于)?频繁|风控|限流|未登录|登录过期|captcha|challenge|rate[ _-]?limit|too many requests',
        message,
        re.I,
    ):
        raise SessionStop('服务要求重新登录、验证或暂缓访问，请到人人视频 App 检查')


class Activity:
    def __init__(self, credentials):
        self.credentials = credentials
        self.connection = build_opener(BlockRedirect())

    def request(self, path, fields=None, query=None):
        address = ORIGIN + path
        if query:
            address += '?' + urlencode(query)
        headers = {'Accept': 'application/json', **self.credentials}
        body = None
        if fields:
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
            body = urlencode(fields).encode('ascii')
        request = Request(address, headers=headers, data=body)
        try:
            with self.connection.open(request, timeout=20) as response:
                guard(response.status)
                if response.status != 200:
                    raise TaskError(f'请求 HTTP {response.status}')
                raw = response.read(1_048_577)
        except HTTPError as error:
            guard(error.code)
            raise TaskError(f'请求 HTTP {error.code}，未获得业务回执') from None
        except (URLError, OSError):
            raise TaskError('连接失败或超时，未获得业务回执') from None
        if len(raw) > 1_048_576:
            raise TaskError('接口响应超过安全上限')
        if raw.lstrip().startswith(b'<'):
            raise SessionStop('接口返回网页，请在人人视频 App 检查登录或验证')
        try:
            response = json.loads(raw)
        except (ValueError, UnicodeDecodeError, RecursionError):
            raise TaskError('未收到可解析的业务回执') from None
        if not isinstance(response, dict):
            raise TaskError('接口业务回执结构无效')
        guard(response.get('code'), str(response.get('message') or response.get('msg') or ''))
        if response.get('code') != '0000':
            raise TaskError('未收到明确成功回执，请在人人视频 App 查询')
        return response

    def account(self):
        response = self.request('/user/personal/information', query={'token':self.credentials['token']})
        data = response.get('data')
        person = data.get('user') if isinstance(data, dict) else None
        name = person.get('nickName') if isinstance(person, dict) else None
        if not isinstance(name, str) or not name.strip():
            raise SessionStop('未确认当前会话所属账号，请在人人视频 App 登录')
        if any(value in name for value in self.credentials.values()) or not re.match(r'[\w\u3400-\u9fff]', name):
            return '已核对本人会话'
        return f'已核对本人会话 {name[0]}***'

    def balance(self):
        response = self.request('/activity/index/integral')
        data = response.get('data')
        return f'积分 {numeric(data, "integral")}'

    def sign(self):
        response = self.request('/activity/sign', {'sectionId':'0'})
        if 'data' in response and response['data'] is None:
            return 'already', '今日签到已完成'
        return 'success', f'签到奖励 {numeric(response.get("data"), "value")}'

    def list_tasks(self):
        response = self.request('/activity/index/list')
        data = response.get('data')
        listing = data.get('dailyTaskDto') if isinstance(data, dict) else None
        if not isinstance(listing, list):
            raise TaskError('当前回应缺少官方任务列表')
        ids = []
        for record in listing:
            ident = record.get('id') if isinstance(record, dict) else None
            if not re.fullmatch(r'[0-9]{1,24}', str(ident)):
                raise TaskError('任务列表包含无法确认的编号')
            ids.append(str(ident))
        if len(set(ids)) != len(ids):
            raise TaskError('任务列表包含重复编号')
        return set(ids)


def numeric(data, key):
    value = data.get(key) if isinstance(data, dict) else None
    if type(value) is int and 0 <= value < 10 ** 30:
        return value
    if type(value) is float and math.isfinite(value) and value >= 0:
        return value
    if isinstance(value, str) and re.fullmatch(r'[0-9]{1,30}(?:\.[0-9]{1,9})?', value):
        return value
    raise TaskError('积分或奖励回执缺少有效数字')


def run_account(index, credentials, requested, dry):
    account_started = time.monotonic()
    counts = dict.fromkeys(COUNTS, 0)
    log(f'👤 账号 {index} 开始')
    stopped = False
    configured = credentials is not None
    client = Activity(credentials) if configured and not dry else None
    listing, activated = set(), set()

    def check_config():
        if not configured:
            raise TaskError('本账号需填写五个完整且不同名的会话请求头')
        return '会话请求头格式有效'

    def check_tasks():
        nonlocal listing
        listing = client.list_tasks()
        return '任务编号 ' + ('、'.join(sorted(listing, key=int)) if listing else '今日无任务')

    def activate(ident):
        if ident not in listing:
            raise TaskError('所选任务缺少当前官方任务列表的确认')
        client.request('/activity/task/status/receive', {'taskId':ident})
        activated.add(ident)
        return '已确认任务激活'

    def collect(ident):
        if ident not in activated:
            return 'skipped', '尚未确认任务激活'
        client.request('/activity/task/status/complete', {'taskId':ident})
        return '奖励领取已确认'

    stages = [
        ('配置', check_config),
        ('验证本人会话', lambda: client.account()),
        ('签到前积分', lambda: client.balance()),
        ('每日签到', lambda: client.sign()),
        ('查询官方任务', check_tasks),
    ]
    for ident in requested:
        stages += [
            (f'激活任务 {ident}', lambda ident=ident: activate(ident)),
            (f'领取任务 {ident} 奖励', lambda ident=ident: collect(ident)),
        ]
    stages.append(('运行后积分', lambda: client.balance()))
    counts['total'] = len(stages)
    for number, (name, act) in enumerate(stages, 1):
        started = time.monotonic()
        label = f'账号 {index} · 阶段 {number}/{len(stages)} {name}'
        log(f'🔹 {label} 开始')
        try:
            if stopped:
                state, detail = 'skipped', '会话验证或限流后停止'
            elif number > 1 and (dry or not configured):
                state, detail = 'skipped', '断网预演' if dry else '账号配置无效'
            else:
                result = act()
                state, detail = result if isinstance(result, tuple) else ('success', result)
        except SessionStop as error:
            state, detail, stopped = 'failed', str(error), True
        except TaskError as error:
            state, detail = 'failed', str(error)
            if number == 2:
                configured = False
        counts[state] += 1
        icon = {'success':'✅','already':'☑️','skipped':'⏭️','failed':'❌'}[state]
        log(f'{icon} {label} {detail}，耗时 {time.monotonic() - started:.2f} 秒')
    log(f'账号 {index} 统计：总任务 {counts["total"]}，成功 {counts["success"]}，已完成 {counts["already"]}，'
        f'跳过 {counts["skipped"]}，失败 {counts["failed"]}，耗时 {time.monotonic() - account_started:.2f} 秒')
    return counts, stopped


def notification(body, dry):
    switch = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    names = ('64eaa3a0cf186a0f','scripts/checkin_rrshipin.py','checkin_rrshipin.py',
             'checkin/checkIn_RRShiPin.py','checkIn_RRShiPin.py','candidate.py',Path(__file__).name)
    patterns = re.split(r'[;,\s]+', os.getenv('QINGLONG_NOTIFY_SCRIPTS', '').strip())
    chosen = switch in TRUE or (switch == 'auto' and any(
        fnmatch.fnmatchcase(name, pattern) for pattern in patterns for name in names
    ))
    if not chosen or dry:
        return '断网预演' if chosen else '未选择或已关闭'
    dirs = [Path(value) for value in (os.getenv('QINGLONG_NOTIFY_DIR'), '/ql/data/scripts', '/ql/scripts') if value]
    py = [folder/'notify.py' for folder in dirs]
    spec = find_spec('notify')
    if spec and spec.origin and Path(spec.origin).is_file():
        py.insert(0, Path(spec.origin))
    script = next((path for path in py if path.is_file()), None)
    if script:
        code = ('from pathlib import Path; import runpy, sys; '
                'p=Path(sys.argv[1]); sys.path.insert(0, str(p.parent)); '
                'runpy.run_path(str(p))["send"](sys.argv[2], sys.argv[3])')
        command = [sys.executable, '-c', code, str(script.resolve()), TITLE, body]
    else:
        script = next((folder/'sendNotify.js' for folder in dirs if (folder/'sendNotify.js').is_file()), None)
        if not script:
            return '通知模块不可用'
        code = ('Promise.resolve().then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3]))'
                '.catch(() => {process.exitCode=1})')
        command = ['node', '-e', code, str(script.resolve()), TITLE, body]
    try:
        result = subprocess.run(command, timeout=45, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return '发送失败'
    return '已发送' if result.returncode == 0 else '发送失败'


def main():
    started_at = timestamp()
    started = time.monotonic()
    dry = os.getenv('RRSHIPIN_DRY_RUN', '0').strip().lower() in TRUE
    log(f'🎬 {TITLE} 开始时间 {started_at}，运行模式 {"断网预演" if dry else "正常执行"}')
    error, accounts, requested = None, [], []
    try:
        accounts, requested = load_config()
    except TaskError as caught:
        error = str(caught)
        log(f'❌ 配置错误：{error}')
    results, stopped, stopped_accounts = [], False, 0
    _ql_human_log.account_plan(accounts)
    for index, account in enumerate(accounts, 1):
        if stopped:
            stopped_accounts += 1
            log(f'⏭️ 账号 {index} 因服务要求验证或限流停止')
            continue
        counts, stopped = run_account(index, account, requested, dry)
        results.append(counts)
    totals = {key:sum(item[key] for item in results) for key in COUNTS}
    failed = sum(bool(item['failed']) for item in results)
    completed = len(results) - failed
    status = ('configuration-error' if error else 'partial-failure' if failed and completed else
              'failure' if failed else 'dry-run' if dry else 'success')
    exit_code = int(bool(error or failed))
    account_text = (f'账号总数 {len(accounts)}，成功 {0 if dry else completed}，失败 {failed}，'
                    f'预演 {completed if dry else 0}，跳过 {stopped_accounts}')
    task_text = (f'任务总数 {totals["total"]}，成功 {totals["success"]}，已完成 {totals["already"]}，'
                 f'跳过 {totals["skipped"]}，失败 {totals["failed"]}')
    footer, _ = random_text(dry_run=dry or stopped)
    body = f'状态 {status}\n{account_text}\n{task_text}'
    try:
        delivery = notification(f'{body}\n{footer}', dry)
    except (OSError, ValueError, RuntimeError):
        delivery = '发送失败'
    finished = timestamp()
    elapsed = round(time.monotonic() - started, 3)
    for line in body.splitlines():
        log(line)
    log(f'⏱️ 完成时间 {finished}，总耗时 {elapsed:.2f} 秒，通知 {delivery}')
    summary = dict(task=TITLE, status=status, dryRun=dry, accounts=len(accounts),
        success=0 if dry else completed, failed=failed, configurationError=bool(error), steps=totals,
        dryRunPassed=completed if dry else 0, skippedAccounts=stopped_accounts,
        startedAt=started_at, finishedAt=finished, elapsedSeconds=elapsed, notification=delivery, exitCode=exit_code)
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
