#!/usr/bin/env python3
# name: 阿里云盘签到
# cron: 47 1 * * *
# SPDX-License-Identifier: MIT
"""本人阿里云盘的签到、奖励和容量查询。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = '阿里云盘签到'
_QL_LOG_MODE_VARS = ('ALIYUN_DRIVE_DRY_RUN',)
_QL_LOG_SCHEMA = (('task_stats', 'tasks'), ('accountStatistics', ''), ('accounts_total',))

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


from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
import fnmatch
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import random
import re
import sys
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener
import uuid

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

TITLE = '阿里云盘签到'
BASE = 'https://member.aliyundrive.com'
TOKEN = 'https://auth.aliyundrive.com/v2/account/token'
PROFILE = 'https://user.aliyundrive.com/v2/user/get'
CAPACITY = 'https://api.aliyundrive.com/v2/user/get'
SIGN = BASE + '/v1/activity/sign_in_list'
AWARD = BASE + '/v1/activity/sign_in_reward'
TASKS = BASE + '/v2/activity/sign_in_list?_rx-s=mobile'
TASK_AWARD = BASE + '/v2/activity/sign_in_task_reward?_rx-s=mobile'
DEVICE_SESSION = 'https://api.aliyundrive.com/users/v1/users/device/create_session'
PUSHPLUS_URL = 'https://www.pushplus.plus/send'
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
ALIASES = ('ALIYUN_REFRESH_TOKEN', 'refreshToken', 'ALI_REFRESH_TOKEN')
DRY_FLAGS = ('ALIYUN_DRIVE_DRY_RUN', 'ALIYUN_DRY_RUN', 'ALIYUNDRIVE_DRY_RUN')
STEPS = ('更新访问会话', '读取账号身份', '查询存储容量', '提交每日签到', '读取签到日历', '领取签到奖励', '领取每日任务奖励')
ICONS = {'success': '✅ 成功', 'already': '☑️ 已完成', 'skipped': '⏭️ 跳过', 'failed': '❌ 失败'}


class TaskFailure(Exception):
    """A fixed reason safe for logs and notification."""


class StopAccount(TaskFailure):
    """The service stopped this account."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, status, message, headers, newurl):
        return None


def log(message):
    _ql_log_print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


def enabled(name, default=False):
    raw = os.getenv(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value not in TRUE | FALSE:
        raise TaskFailure(f'{name} 应设为 1 或 0')
    return value in TRUE


def configuration():
    dry_flags = [enabled(name) for name in DRY_FLAGS]
    delay_env = 'ALIYUN_MAX_DELAY_SECONDS' if 'ALIYUN_MAX_DELAY_SECONDS' in os.environ else 'MAX_RANDOM_DELAY'
    try:
        delay = int(os.getenv(delay_env, '0'))
    except ValueError:
        raise TaskFailure(f'{delay_env} 应是非负整数秒') from None
    if delay < 0:
        raise TaskFailure(f'{delay_env} 应是非负整数秒')
    target = None
    if enabled('ALIYUN_PERSIST_ROTATED_TOKENS'):
        target = Path(os.getenv('ALIYUN_TOKEN_OUTPUT_FILE', '')).expanduser()
        if not target.is_absolute() or not target.parent.is_dir() or target.is_dir():
            raise TaskFailure('令牌输出文件须是父目录已存在的绝对路径')
    return {'dry': any(dry_flags), 'drySpecified': any(name in os.environ for name in DRY_FLAGS),
            'delay': delay if enabled('RANDOM_SIGNIN', True) else 0, 'file': target,
            'device': enabled('ENABLE_DEVICE_SESSION'), 'claim': enabled('ALIYUN_CLAIM_REWARD', True),
            'all': enabled('ALIYUN_CLAIM_ALL_REWARDS'), 'task': enabled('ALIYUN_CLAIM_TASK_REWARD', True),
            'taskSpecified': 'ALIYUN_CLAIM_TASK_REWARD' in os.environ}


def accounts():
    for name in ALIASES:
        for line in os.getenv(name, '').splitlines():
            if line.strip():
                yield line.strip(), False
    for row in os.getenv('DAILY_ACCOUNTS', '').splitlines():
        task, separator, raw = row.partition('|')
        if not separator or task.strip().upper() != 'ALIYUN':
            continue
        token = raw.strip()
        if token.startswith('{'):
            try:
                value = json.loads(token)
                token = value.get('refresh_token') if isinstance(value, dict) else None
            except ValueError:
                token = None
        yield token if isinstance(token, str) else '', True


def valid_token(value):
    return isinstance(value, str) and bool(re.fullmatch(r'[^\s\x00-\x1f\x7f|&@]{1,2048}', value))


def post(url, fields, access='', headers=None):
    request_headers = {'Content-Type': 'application/json', 'Accept': 'application/json', 'User-Agent': 'Qinglong-AliyunDrive/1.0'}
    if access:
        request_headers['Authorization'] = 'Bearer ' + access
    request_headers.update(headers or {})
    query = Request(url, data=json.dumps(fields, separators=(',', ':')).encode('utf-8'), headers=request_headers, method='POST')
    try:
        with build_opener(NoRedirect()).open(query, timeout=15) as response:
            raw = response.read(2_097_153)
    except HTTPError as error:
        with error:
            if error.code in (401, 403, 412, 429):
                raise StopAccount(f'服务要求登录或限制请求（HTTP {error.code}）') from None
            raise TaskFailure(f'服务返回 HTTP {error.code}') from None
    except OSError:
        raise TaskFailure('网络请求失败或超时') from None
    if len(raw) > 2_097_152:
        raise TaskFailure('响应超过 2 MiB')
    try:
        result = json.loads(raw)
    except (ValueError, RecursionError):
        raise TaskFailure('响应无法解析为 JSON') from None
    if not isinstance(result, dict):
        raise TaskFailure('响应不是 JSON 对象')
    code = str(result.get('code', '')).strip()
    if code in {'401', '403', '412', '429', 'InvalidAccessToken', 'AccessTokenExpired', 'TooManyRequests'}:
        raise StopAccount('服务要求验证当前账号或降低频率')
    if any(isinstance(value, str) and re.search(r'人机验证|安全验证|访问过于频繁|验证码|captcha', value, re.I)
           for value in (result.get('message'), result.get('msg'))):
        raise StopAccount('请在官方客户端恢复正常登录后重试')
    return result


def require_success(row):
    if row.get('success') is not True:
        raise TaskFailure('站点未明确确认操作成功')
    return row.get('result')


def synced_tokens(path, tokens):
    descriptor, filename = tempfile.mkstemp(prefix='.' + path.name + '.', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
            os.fchmod(handle.fileno(), 0o600)
            handle.write('\n'.join(tokens) + '\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(filename, path)
    finally:
        try:
            os.unlink(filename)
        except FileNotFoundError:
            pass


def display(value, secrets, default='未提供'):
    if not isinstance(value, str) or any(secret and secret in value for secret in secrets):
        return default
    safe = re.sub(r'[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]+', ' ', value).strip()
    safe = re.sub(r'(?<![0-9])(?:\+?86[- ]?)?1[0-9]{10}(?![0-9])', '[手机号已隐藏]', safe)
    return safe[:90] or default


class Drive:
    def __init__(self, token, secrets):
        self.input = self.rotated = token
        self.secrets = secrets
        self.access = ''
        self.uid = ''
        self.sign = {}
        self.device = {}

    def authorise(self):
        reply = post(TOKEN, {'grant_type': 'refresh_token', 'refresh_token': self.input})
        if reply.get('code') or reply.get('success') is False or not valid_token(reply.get('access_token')):
            raise StopAccount('刷新会话未确认，请更新本人 refresh_token')
        self.access = reply['access_token']
        rotated = reply.get('refresh_token', self.input)
        if not valid_token(rotated):
            raise StopAccount('服务没有返回有效续期凭据')
        self.rotated = rotated
        self.secrets.update((self.access, rotated))
        uid = reply.get('user_id')
        if isinstance(uid, str) and uid:
            self.uid = uid
        name = next((display(reply.get(key), self.secrets) for key in ('nick_name', 'user_name', 'display_name')
                     if isinstance(reply.get(key), str)), '未提供')
        return 'success', f'访问会话已更新 · 账号 {name}'

    def identity(self):
        result = post(PROFILE, {}, self.access)
        if result.get('code') or result.get('success') is False:
            raise TaskFailure('用户接口没有确认身份')
        if not self.uid and isinstance(result.get('user_id'), str):
            self.uid = result['user_id']
        for name in ('nick_name', 'display_name', 'user_name'):
            value = display(result.get(name), self.secrets, '')
            if value:
                return 'success', f'官方账号 {value}'
        if self.uid:
            return 'success', '官方用户编号尾号 ' + self.uid[-4:]
        raise TaskFailure('服务未返回可核验的官方身份')

    def capacity(self):
        response = post(CAPACITY, {}, self.access)
        info = response.get('personal_space_info')
        if response.get('code') or response.get('success') is False or not isinstance(info, dict):
            raise TaskFailure('服务未返回存储容量字段')
        used, total = info.get('used_size'), info.get('total_size')
        if any(type(value) not in (int, float) or not 0 <= value < 2**63 or not math.isfinite(value) for value in (used, total)) or total == 0:
            raise TaskFailure('存储容量数值无效')
        return 'success', f'已用 {used / 1024**3:.2f} GB / {total / 1024**3:.2f} GB（{used / total:.1%}）'

    def checkin(self):
        self.sign = require_success(post(SIGN, {}, self.access))
        if not isinstance(self.sign, dict) or type(self.sign.get('signInCount')) is not int or not 0 <= self.sign['signInCount'] <= 31:
            raise TaskFailure('签到回执未返回有效的累计天数')
        status = 'already' if self.sign.get('alreadySigned') is True else 'success'
        return status, f'站点确认本月累计签到 {self.sign["signInCount"]} 天'

    def calendar_rows(self):
        values = self.sign.get('signInLogs')
        if not isinstance(values, list):
            raise TaskFailure('站点未返回签到日历')
        rows = {}
        for entry in values:
            if not isinstance(entry, dict) or type(entry.get('day')) not in (str, int):
                raise TaskFailure('签到日期格式无效')
            raw_day = str(entry['day'])
            if not re.fullmatch(r'\d{1,2}', raw_day) or not 1 <= int(raw_day) <= 31 or int(raw_day) in rows:
                raise TaskFailure('签到日期无效或重复')
            if entry.get('status') == 'normal' and type(entry.get('isReward')) is not bool:
                raise TaskFailure('已签到日期缺少明确的领奖状态')
            rows[int(raw_day)] = entry
        return rows

    def reward_name(self, data):
        if not isinstance(data, dict):
            return ''
        for field in ('name', 'description', 'notice'):
            text = display(data.get(field), self.secrets, '')
            if text:
                return text
        kind, amount = data.get('type'), data.get('rewardAmount')
        if kind in ('postpone', 'backupSpaceMb') and type(amount) is int and amount > 0:
            return f'延期卡 {amount} 张' if kind == 'postpone' else f'备份空间 {amount} MB'
        return ''

    def calendar(self):
        rows = self.calendar_rows()
        for day, record in sorted(rows.items()):
            status = '未签到或未开放' if record.get('status') != 'normal' else '已领' if record['isReward'] else '待领'
            detail = self.reward_name(record.get('reward')) or self.reward_name(record)
            log(f'📅 第 {day} 天 · {status}' + (f' · {detail}' if detail else ''))
        return 'success', f'已读取 {len(rows)} 天的签到明细'

    def prepare_device(self):
        if not self.uid:
            raise TaskFailure('启用设备会话需要站点确认的用户编号')
        try:
            from ecdsa import SigningKey, SECP256k1
        except ImportError:
            raise TaskFailure('设备会话需要依赖 ecdsa') from None
        device_id = uuid.uuid4().hex + uuid.uuid4().hex
        key = SigningKey.generate(curve=SECP256k1)
        message = ':'.join(('25dzX3vbYqktVxyX', device_id, self.uid, '0')).encode('utf-8')
        headers = {'x-device-id': device_id, 'x-signature': key.sign(message, hashfunc=hashlib.sha256).hex() + '01',
                   'x-signature-v2': hashlib.sha1(message).hexdigest(), 'x-canary': 'client=windows,app=adrive,version=v7.1.2'}
        require_success(post(DEVICE_SESSION, {'deviceName': 'Qinglong', 'modelName': 'Qinglong scheduler',
                        'pubKey': key.get_verifying_key().to_string('uncompressed').hex()}, self.access, headers))
        self.device = headers

    def rewards(self, complete_month, device):
        days = self.sign['signInCount']
        rows = self.calendar_rows()
        if days == 0:
            return 'skipped', '当前没有完成签到的日期'
        signed = {day: row for day, row in rows.items() if row.get('status') == 'normal'}
        if complete_month:
            pending = [day for day, row in sorted(signed.items()) if row['isReward'] is False]
        elif days not in signed:
            raise TaskFailure('日历未确认当日签到，略过领奖请求')
        else:
            pending = [] if signed[days]['isReward'] else [days]
        if not pending:
            return 'already', '当前无待领签到奖励'
        if device:
            self.prepare_device()
        succeeded = 0
        for index, day in enumerate(pending, 1):
            begin = time.monotonic()
            try:
                value = require_success(post(AWARD, {'signInDay': day}, self.access, self.device))
            except StopAccount:
                raise
            except TaskFailure as failure:
                log(f'❌ 签到奖励 {index}/{len(pending)} · 第 {day} 天 · {failure} · 耗时 {time.monotonic() - begin:.2f} 秒')
            else:
                succeeded += 1
                name = self.reward_name(value) or self.reward_name(signed[day].get('reward'))
                log(f'✅ 签到奖励 {index}/{len(pending)} · 第 {day} 天 · {name or "已确认"} · 耗时 {time.monotonic() - begin:.2f} 秒')
        return ('success' if succeeded == len(pending) else 'failed'), f'签到奖励 {succeeded}/{len(pending)} 已确认'

    def task_rewards(self):
        day = self.sign['signInCount']
        if not day:
            return 'skipped', '当前未达到当日任务领奖条件'
        details = require_success(post(TASKS, {'isReward': False}, self.access, self.device))
        rows = details.get('signInInfos') if isinstance(details, dict) else None
        if not isinstance(rows, list):
            raise TaskFailure('服务未返回任务奖励日历')
        current = next((row for row in rows if isinstance(row, dict) and str(row.get('day')) == str(day)), None)
        if current is None:
            return 'skipped', '当日没有任务奖励记录'
        rewards = current.get('rewards')
        if not isinstance(rewards, list):
            raise TaskFailure('服务未返回当日任务奖励列表')
        eligible = False
        for item in rewards:
            if not isinstance(item, dict) or item.get('type') not in {'dailyTask', 'dailySignIn'}:
                raise TaskFailure('服务返回无法核验的奖励类型')
            if item['type'] == 'dailyTask':
                if item.get('status') not in {'finished', 'unfinished', 'end'}:
                    raise TaskFailure('服务返回无法核验的任务状态')
                eligible |= item['status'] == 'finished'
        if not eligible:
            return 'skipped', '没有已完成且可领的每日任务奖励'
        result = require_success(post(TASK_AWARD, {'signInDay': day}, self.access, self.device))
        return 'success', '当日任务奖励已确认 · ' + (self.reward_name(result) or '名称未提供')


def execute_account(index, total, token, legacy, options, live_uids, seen_tokens, secrets):
    begin = time.monotonic()
    preview = options['dry'] or (legacy and not options['drySpecified'] and os.getenv('DAILY_DRY_RUN') == '1')
    log(f'════ 账号 {index}/{total} 开始 · {"断网预演" if preview else "正式执行"} · 凭据已隐藏 ════')
    stages = []
    stopped = False
    client = Drive(token, secrets)
    summary = {'index': index, 'status': 'failed', 'preview': preview, 'stages': stages}

    def stage(title, action=None, reason='前置阶段未通过'):
        nonlocal stopped
        started = time.monotonic()
        log(f'🔄 阶段 {len(stages) + 1} · {title}')
        if stopped:
            action = None
            reason = '服务保护已触发'
        state, detail = 'skipped', reason
        if action is not None:
            try:
                state, detail = action()
            except TaskFailure as failure:
                stopped = isinstance(failure, StopAccount)
                state, detail = 'failed', str(failure)
        elapsed = round(time.monotonic() - started, 3)
        stages.append(dict(name=title, status=state, message=detail, elapsedSeconds=elapsed))
        log(f'{ICONS[state]} · {title} · {detail} · 耗时 {elapsed:.3f} 秒')
        return state

    if not valid_token(token):
        def invalid():
            raise TaskFailure('refresh_token 格式无效')
        stage('核验账号参数', invalid)
        reason = '账号参数无效'
    elif token in seen_tokens:
        stage('核验账号参数', reason='相同凭据已列出')
        summary['status'] = 'skipped'
        reason = '相同凭据已列出'
    else:
        seen_tokens.add(token)
        stage('核验账号参数', lambda: ('success', '凭据格式通过'))
        reason = '断网预演未发送请求' if preview else ''
        if preview:
            summary['status'] = 'dry_run'
    if reason:
        for label in STEPS:
            stage(label, reason=reason)
    else:
        authorise = stage(STEPS[0], client.authorise) == 'success'
        stage(STEPS[1], client.identity if authorise and (not legacy or not client.uid) else None,
              '旧组合账号已由官方令牌确认身份' if authorise and legacy else '会话未确认')
        duplicate = bool(client.uid and client.uid in live_uids)
        if duplicate:
            for label in STEPS[2:]:
                stage(label, reason='同一官方账号已处理')
            summary['status'] = 'skipped'
        else:
            if client.uid:
                live_uids.add(client.uid)
            stage(STEPS[2], client.capacity if authorise and not legacy else None,
                  '旧组合计划无需查询容量' if legacy else '会话未确认')
            signed = stage(STEPS[3], client.checkin if authorise else None, '会话未确认') in {'success', 'already'}
            calendar = stage(STEPS[4], client.calendar if signed else None) == 'success'
            stage(STEPS[5], (lambda: client.rewards(options['all'], options['device'])) if calendar and options['claim'] else None,
                  '未启用签到领奖' if not options['claim'] else '签到日历未确认')
            claim_tasks = options['task'] and (not legacy or options['taskSpecified'])
            stage(STEPS[6], client.task_rewards if signed and claim_tasks else None,
                  '未启用每日任务领奖' if not claim_tasks else '签到未确认')
            if signed and not any(row['status'] == 'failed' for row in stages):
                summary['status'] = 'already' if stages[4]['status'] == 'already' else 'success'
    summary['elapsedSeconds'] = round(time.monotonic() - begin, 3)
    totals = {key: sum(step['status'] == key for step in stages) for key in ICONS}
    summary['taskStatistics'] = totals
    for line in counters(totals):
        log(line)
    result_text = '预演通过' if summary['status'] == 'dry_run' else ICONS[summary['status']]
    log(f'════ 账号 {index} 结束 · {result_text} · 耗时 {summary["elapsedSeconds"]:.3f} 秒 ════')
    log(f'📊 账号进度 {index}/{total} ({100 * index / total:.1f}%)')
    return summary, client.rotated


def counters(stats):
    return [f'📋 总数 {sum(stats.values())}', *(f'{tag} {stats[key]}' for key, tag in ICONS.items())]


def load_notify_sender():
    try:
        from notify import send
    except Exception:
        pass
    else:
        if callable(send):
            return send
    custom = os.getenv('QINGLONG_NOTIFY_DIR')
    paths = [Path(custom)/'notify.py'] if custom else []
    paths.extend([Path('/ql/data/scripts/notify.py'), Path('/ql/scripts/notify.py')])
    for path in paths:
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location('qinglong_notify', path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, 'send', None)
        except Exception:
            continue
        if callable(sender):
            return sender


def post_json(url, payload, operation):
    return 200, post(url, payload)


def notify_summary(body, dry_run):
    mode = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    if mode not in TRUE | {'auto', ''}:
        return '通知关闭'
    aliases = ('9c6fa7a75879fa8b', 'aliyunpan_checkin.py', 'scripts/aliyunpan_checkin.py',
               '356ce64d45cd5e6e', 'polymerization.js', 'scripts/polymerization.js')
    selectors = os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    if selectors is not None and not any(fnmatch.fnmatchcase(name, glob) for name in aliases
                                         for glob in re.split(r'[,;\s]+', selectors) if glob):
        return '未选中通知'
    if dry_run:
        return '断网预演未发送'
    choices = []
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        send = load_notify_sender()
        if send is not None:
            try:
                send(TITLE, body)
            except Exception:
                choices.append('青龙通知发送失败')
            else:
                choices.append('青龙通知已发送')
    push_token = os.getenv('ALIYUN_PUSH_PLUS', '').strip()
    if push_token:
        try:
            status, reply = post_json(PUSHPLUS_URL, {'token': push_token, 'title': TITLE, 'content': body, 'template': 'txt'},
                                      'PushPlus notification')
            choices.append('PushPlus 已推送' if status == 200 and reply.get('code') == 200 else 'PushPlus 未确认')
        except TaskFailure:
            choices.append('PushPlus 发送失败')
    return ' · '.join(choices) if choices else '通知模块不可用或发送失败'


def main():
    begin = time.monotonic()
    started = datetime.now().astimezone().isoformat(timespec='seconds')
    configured = list(accounts())
    result_rows = []
    next_tokens = []
    error = ''
    preview = False
    persist_failed = False
    try:
        options = configuration()
        if not configured:
            raise TaskFailure('请配置本人 ALIYUN_REFRESH_TOKEN，每行一个账号')
    except TaskFailure as failure:
        error = str(failure)
    if not error:
        legacy_dry = not options['drySpecified'] and os.getenv('DAILY_DRY_RUN') == '1'
        preview = options['dry'] or (legacy_dry and all(legacy for _, legacy in configured))
        mode = '断网预演' if preview else '混合（按账号）' if legacy_dry and any(legacy for _, legacy in configured) else '正式执行'
        log(f'☁️ {TITLE} · 开始时间 {started} · 运行模式 {mode} · 账号数量 {len(configured)}')
        if options['delay'] and not preview:
            seconds = random.SystemRandom().randint(0, options['delay'])
            log(f'⏳ 启动延迟 {seconds} 秒')
            time.sleep(seconds)
        seen_uids, seen_tokens = set(), set()
        secrets = {token for token, _ in configured if token}
        _ql_human_log.account_plan(configured)
        for index, (token, legacy) in enumerate(configured, 1):
            row, rotated = execute_account(index, len(configured), token, legacy, options, seen_uids, seen_tokens, secrets)
            result_rows.append(row)
            next_tokens.append(rotated)
        changes = sum(before != after for (before, _), after in zip(configured, next_tokens))
        if changes and options['file'] and not preview:
            collected = {}
            for (original, _), token in zip(configured, next_tokens):
                if valid_token(original):
                    collected.setdefault(original, token)
            try:
                synced_tokens(options['file'], list(collected.values()))
            except OSError:
                persist_failed = True
                log('❌ 私有凭据文件未能写入')
            else:
                log('✅ 已轮换的令牌写入私有凭据文件')
        elif changes:
            log('ℹ️ 令牌已轮换，需要时通过正常登录更新配置')
    else:
        log(f'☁️ {TITLE} · 开始时间 {started} · 运行模式 配置核验 · 账号数量 {len(configured)}')
        log(f'❌ 配置错误 · {error}')
        changes = 0
    by_account = {key: sum((row['status'] == key) or (key == 'skipped' and row['status'] == 'dry_run')
                           for row in result_rows) for key in ICONS}
    success = by_account['success'] + by_account['already']
    fail = by_account['failed']
    exit_code = 2 if error else int(fail > 0 or persist_failed)
    status = ('configuration_error' if error else ('partial_failure' if success else 'failure') if exit_code else
              'dry_run' if preview else 'success')
    if preview and not exit_code:
        print(f'DRY-RUN SUCCESS: all {len(result_rows)} account(s) simulated')
    totals = {key: sum(row['taskStatistics'][key] for row in result_rows) for key in ICONS}
    lines = ['📊 账号统计', *counters(by_account), '📊 任务统计', *counters(totals)]
    if error:
        lines.append('❌ ' + error)
    for row in result_rows:
        lines.append(f'账号 {row["index"]} · 耗时 {row["elapsedSeconds"]:.3f} 秒')
        lines.extend(f'  {ICONS[step["status"]]} · {step["name"]} · {step["message"]}' for step in row['stages'])
    if persist_failed:
        lines.append('❌ 私有凭据文件未能写入')
    footer, _ = random_text(dry_run=bool(error or preview), timeout=3)
    delivery = notify_summary('\n'.join([*lines, footer]), dry_run=bool(error or preview))
    finished = datetime.now().astimezone().isoformat(timespec='seconds')
    elapsed = round(time.monotonic() - begin, 3)
    for line in lines:
        log(line)
    log(f'🏁 完成时间 {finished} · 总耗时 {elapsed:.3f} 秒 · 最终状态 {status} · {delivery}')
    output = {'status': status, 'status_label': '配置失败' if error else '失败' if exit_code else '预演通过' if preview else '全部成功',
              'accounts_total': len(configured), 'accounts_success': success, 'accounts_failed': fail,
              'task_stats': totals, 'tokens_rotated': changes, 'persistence_failed': persist_failed, 'notification': delivery,
              'startTime': started, 'finishedAt': finished, 'elapsed_seconds': elapsed, 'elapsedSeconds': elapsed, 'exitCode': exit_code,
              'accountStatistics': by_account, 'accountResults': result_rows, 'dryRun': preview}
    output['tasks'] = {'total': sum(totals.values()), 'success': totals['success'], 'alreadyComplete': totals['already'],
                       'skipped': totals['skipped'], 'failed': totals['failed']}
    legacy_summary = {'event': status.replace('_', '-'), 'total': len(configured),
                      'succeeded': sum(row['status'] == 'dry_run' for row in result_rows) if preview else success,
                      'failed': fail, 'rotated': changes}
    print('ALIYUN_DRIVE_SUMMARY=' + json.dumps(legacy_summary, ensure_ascii=False, separators=(',', ':')))
    _ql_log_print('TASK_SUMMARY=' + json.dumps(output, ensure_ascii=False, separators=(',', ':')))
    print(footer)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
