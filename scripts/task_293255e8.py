# -*- coding: utf-8 -*-
# name: 联想商城每日签到
# cron: 22 10 * * *
# SPDX-License-Identifier: Apache-2.0
# Derived from fukfsa/lenovo_auto_signin_zyc, main.py
# https://github.com/fukfsa/lenovo_auto_signin_zyc
# Original notices:
# @Time : 2021/1/24 0:27
# @Auther : cmodog
# @File : main.py
# @Software: PyCharm
"""联想商城登录、签到、查询连续天数。仅使用 Python 标准库。

LENOVO_ACCOUNTS：每个非空行一个 账号|密码，只在第一个 | 分割。
账号密码取自本人联想账号；密码含 | 时仍完整保留，账号不能含 |。
未设置该变量时兼容单账号 USERNAME、PASSWORD，不打印这些值。
LENOVO_DRY_RUN=1 完全断网，仅验证配置和执行流程。
LENOVO_TICKET 是上游共享的业务 ticket 参数，可从本人官方网页登录
请求中的 ticket/sts 字段核对；默认保留上游值，不沿用上游固定 Cookie。
PUSH_KEY 为可选的旧版 Server 酱密钥；推荐使用青龙统一通知。
上游没有定时声明，此处建议每日北京时间 08:15，依赖青龙所在时区。
不重试签到写请求，避免网络不确定时重复操作。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import fnmatch
import http.cookiejar
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request


_QL_LOG_TITLE = '联想商城每日签到'
_QL_LOG_MODE_VARS = ('LENOVO_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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
from datetime import datetime
from html.parser import HTMLParser
from urllib import error, parse, request

TITLE = "联想商城每日签到"
CATALOG = "293255e8d83b79db"
TICKET = "e40e7004-4c8a-4963-8564-31271a8337d8"  # 上游业务参数，不是登录 Cookie
UA = "Mozilla/5.0 (Linux; Android 11) AppleWebKit/537.36 Chrome/86.0.4240.185 Mobile Safari/537.36/lenovoofficialapp/16112154380982287_10181446134/newversion/versioncode-124/"
TRUE = {"1", "true", "yes", "on"}
FALSE = {"0", "false", "no", "off"}


class TaskError(Exception):
    pass


def log(message):
    _ql_log_print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def scrub(value, secrets):
    text = str(value)
    for secret in sorted((s for s in secrets if s), key=len, reverse=True):
        text = text.replace(secret, "[已脱敏]")
    text = re.sub(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", "[手机号已脱敏]", text)
    return " ".join(text.split())[:160]


def accounts_from_env():
    if "LENOVO_ACCOUNTS" in os.environ:
        lines = [line for line in os.environ["LENOVO_ACCOUNTS"].splitlines() if line.strip()]
        accounts = []
        for line in lines:
            user, sep, password = line.partition("|")
            accounts.append((user.strip(), password) if sep else ("", ""))
        return accounts
    if os.getenv("USERNAME") or os.getenv("PASSWORD"):
        return [(os.getenv("USERNAME", ""), os.getenv("PASSWORD", ""))]
    return []


class SafeRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = parse.urlparse(newurl)
        host = target.hostname or ""
        if target.scheme != "https" or not (host == "lenovo.com.cn" or host.endswith(".lenovo.com.cn")):
            raise TaskError("拒绝非官方或非 HTTPS 跳转")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Client:
    def __init__(self):
        self.cookies = http.cookiejar.CookieJar()
        self.opener = request.build_opener(request.HTTPCookieProcessor(self.cookies), SafeRedirect())

    def fetch(self, url, fields=None):
        data = parse.urlencode(fields).encode() if fields is not None else None
        req = request.Request(url, data=data, headers={"User-Agent": UA, "Referer": "https://www.lenovo.com.cn/"})
        try:
            with self.opener.open(req, timeout=20) as response:
                if response.status != 200:
                    raise TaskError("官方接口 HTTP 状态异常")
                payload = response.read(1048577)
                if len(payload) > 1048576:
                    raise TaskError("官方响应超过大小限制")
                charset = response.headers.get_content_charset() or "utf-8"
                return payload.decode(charset)
        except (error.URLError, OSError, ValueError, UnicodeError, LookupError):
            raise TaskError("请求失败、超时或响应编码无效") from None


def json_object(text):
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        raise TaskError("接口未返回可核验的 JSON，可能需要验证码或接口已变更") from None


def identity(payload, secrets):
    if not isinstance(payload, dict):
        return None
    for obj in (payload, payload.get("data"), payload.get("user")):
        if isinstance(obj, dict):
            for key in ("nickname", "nickName", "displayName", "username", "publicUid", "uid"):
                if isinstance(obj.get(key), (str, int)) and not isinstance(obj.get(key), bool):
                    return scrub(obj[key], secrets)
    return None


def check_sign(text):
    payload = json_object(text)
    # 上游仅依据 true 和“乐豆”判定。这里要求结构化布尔成功与明确业务结果，
    # 不将任意包含 true 的页面或所有无“乐豆”的响应误报为重复签到。
    positive = payload is True or (isinstance(payload, dict) and any(
        payload.get(key) is True for key in ("success", "result", "status")))
    if not positive:
        raise TaskError("签到响应没有明确布尔成功标记")
    message = json.dumps(payload, ensure_ascii=False)
    if any(word in message for word in ("已签到", "已经签到", "重复签到", "已签过")):
        return "already"
    if "乐豆" in message and not any(word in message for word in ("失败", "未登录", "异常")):
        return "success"
    raise TaskError("签到结果不明确，不能确认奖励或今日已完成")


class DaysParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.capture = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "p" and "signInTimeMiddleBtn" in dict(attrs).get("class", "").split():
            self.capture = True

    def handle_endtag(self, tag):
        if tag == "p":
            self.capture = False

    def handle_data(self, data):
        if self.capture:
            self.parts.append(data)


def read_days(text):
    parser = DaysParser()
    parser.feed(text)
    label = " ".join("".join(parser.parts).split())
    match = re.search(r"(?:连续|累计|已)?\s*签到\s*(\d+)\s*天", label)
    if not match:
        match = re.fullmatch(r"\s*(\d+)\s*(?:天)?\s*", label)
    if not match:
        raise TaskError("连续签到天数节点缺失或格式已变更")
    return int(match.group(1))


def run_account(index, account, dry_run, ticket):
    started = time.monotonic()
    result = {"account": index, "total": 3, "success": 0, "already": 0, "skipped": 0, "failed": 0}
    user, password = account
    failed = False
    client = None
    icons = {"success":"✅", "already":"☑️", "skipped":"⏭️", "failed":"❌"}
    for stage, name in enumerate(("登录", "每日签到", "查询连续签到天数"), 1):
        tick = time.monotonic()
        detail = ""
        state = "success"
        try:
            if failed:
                state, detail = "skipped", "前置步骤未完成"
            elif not user or not password:
                raise TaskError("缺少账号或密码；请检查 LENOVO_ACCOUNTS 或兼容变量")
            elif dry_run:
                state, detail = "skipped", "离线预演：配置有效，不发起请求、不签到"
            elif stage == 1:
                client = Client()
                body = client.fetch("https://reg.lenovo.com.cn/auth/v3/dologin", {"account": user, "password": password, "ticket": ticket})
                if not any(c.name == "cerpreg-passport" and c.value and (c.domain.lstrip(".") == "lenovo.com.cn" or c.domain.endswith(".lenovo.com.cn")) for c in client.cookies):
                    raise TaskError("登录未获得有效会话；请核对密码、业务 ticket 或验证码要求")
                detail = "获得官方登录会话"
                try:
                    who = identity(json.loads(body), (password, ticket, os.getenv("PUSH_KEY", "")))
                    if who:
                        detail += f"；官方身份：{who}"
                except (ValueError, TypeError):
                    pass
            elif stage == 2:
                body = client.fetch("https://i.lenovo.com.cn/signIn/add.jhtml?" + parse.urlencode({"sts": ticket}))
                state = check_sign(body)
                detail = "今日已签到" if state == "already" else "签到成功，响应包含乐豆结果"
            else:
                days = read_days(client.fetch("https://club.lenovo.com.cn/signlist/"))
                detail = f"连续签到 {days} 天"
                result["days"] = days
        except TaskError as exc:
            state, detail, failed = "failed", str(exc), True
        except Exception:
            state, detail, failed = "failed", "处理响应失败，已隐藏异常内容", True
        result[state] += 1
        log(f"{icons[state]} 账号 {index} · 阶段 {stage}/3 {name} · {state} · {detail} · 耗时 {time.monotonic() - tick:.2f} 秒")
    result["ok"] = not failed
    result["seconds"] = round(time.monotonic() - started, 2)
    log(f"账号 {index} 统计：总任务 3，成功 {result['success']}，已完成 {result['already']}，跳过 {result['skipped']}，失败 {result['failed']}，耗时 {result['seconds']} 秒")
    return result


def notify(summary, dry_run, footer):
    switch = os.getenv("QINGLONG_NOTIFY", "auto").lower().strip()
    if switch in FALSE:
        return "已全局关闭"
    if dry_run:
        return "离线预演：已生成通知摘要，禁止网络投递"
    selected = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    names = (CATALOG, "candidate.py", Path(__file__).name, "scripts/" + Path(__file__).name)
    enabled = switch in TRUE if selected is None else any(
        fnmatch.fnmatch(name, pattern) for pattern in re.split(r"[,;\s]+", selected.strip()) if pattern for name in names)
    body = f"账号总数 {summary['accounts']}，成功 {summary['succeeded']}，失败 {summary['failed']}；状态 {summary['status']}。"
    body += " 子任务成功 {success}，已完成 {already}，跳过 {skipped}，失败 {failed}。".format(**summary["tasks"])
    body += "\n" + footer
    statuses = []
    if enabled:
        # 在子进程中执行通知，屏蔽通知模块可能输出的凭据和原始响应。
        program = "import importlib.util,sys; p=sys.argv[1]; s=importlib.util.spec_from_file_location('qinglong_notify',p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); m.send(sys.argv[2],sys.argv[3])"
        directories = [os.getenv("QINGLONG_NOTIFY_DIR"), "/ql/data/scripts", "/ql/scripts"]
        candidates = []
        try:
            spec = importlib.util.find_spec("notify")
            if spec and spec.origin:
                candidates.append(Path(spec.origin))
        except (ImportError, ValueError):
            pass
        candidates.extend(Path(d) / "notify.py" for d in directories if d)
        delivered = False
        for path in dict.fromkeys(candidates):
            if not path.is_file():
                continue
            try:
                proc = subprocess.run([sys.executable, "-c", program, str(path), TITLE, body], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25)
                if proc.returncode == 0:
                    delivered = True
                    break
            except (OSError, subprocess.SubprocessError):
                pass
        if not delivered:
            for directory in directories:
                path = Path(directory) / "sendNotify.js" if directory else None
                if path and path.is_file():
                    try:
                        proc = subprocess.run(["node", "-e", "Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>process.exit(1))", str(path), TITLE, body], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25)
                        if proc.returncode == 0:
                            delivered = True
                            break
                    except (OSError, subprocess.SubprocessError):
                        pass
        statuses.append("青龙通知已调用" if delivered else "青龙通知不可用或失败，保留业务退出码")
    else:
        statuses.append("未列入青龙通知名单")
    key = os.getenv("PUSH_KEY", "")
    if key:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
            statuses.append("旧版推送密钥格式无效")
        else:
            try:
                days = [f"账号 {r['account']}：连续签到 {r['days']} 天" for r in summary["results"] if "days" in r]
                payload = json_object(Client().fetch("https://sc.ftqq.com/" + key + ".send", {"text": TITLE, "desp": body + "\n" + "\n".join(days)}))
                if not isinstance(payload, dict) or not any(type(payload.get(k)) is int and payload[k] == 0 for k in ("errno", "code")):
                    raise TaskError("推送未确认")
                statuses.append("旧版推送成功")
            except Exception:
                statuses.append("旧版推送失败，保留业务退出码")
    return "；".join(statuses)


def main():
    started = time.monotonic()
    start_time = datetime.now().astimezone().isoformat(timespec="seconds")
    dry_run = os.getenv("LENOVO_DRY_RUN", "0").lower().strip() in TRUE
    accounts = accounts_from_env()
    log(f"========== {TITLE} ==========\n🚀 开始时间：{start_time}\n运行模式：{'离线预演' if dry_run else '正式执行'}\n账号数：{len(accounts)}")
    results = []
    ticket = os.getenv("LENOVO_TICKET", TICKET).strip()
    configuration_error = not accounts or not ticket
    if configuration_error:
        log("配置错误：未提供账号或业务 ticket 为空")
    else:
        results = [run_account(i, account, dry_run, ticket) for i, account in enumerate(accounts, 1)]
    succeeded = sum(r["ok"] for r in results)
    failed = len(accounts) - succeeded
    code = 1 if configuration_error or failed else 0
    status = "configuration-error" if configuration_error else ("partial-failure" if failed and succeeded else "failure" if failed else "dry-run" if dry_run else "success")
    summary = {"status": status, "mode": "dry-run" if dry_run else "live", "accounts": len(accounts), "succeeded": succeeded, "failed": failed,
               "tasks": {k: sum(r[k] for r in results) for k in ("total", "success", "already", "skipped", "failed")}, "results": results, "exitCode": code, "startTime": start_time}
    footer, _ = random_text(dry_run=dry_run or configuration_error, timeout=3.0)
    try:
        notification = notify(summary, dry_run, footer)
    except Exception:
        notification = "通知异常，保留业务退出码"
    summary.update(notification=notification, seconds=round(time.monotonic() - started, 2), finishTime=datetime.now().astimezone().isoformat(timespec="seconds"))
    log(f"--------------------\n账号统计：总数 {len(accounts)}，成功 {succeeded}，失败 {failed}\n子任务统计：{json.dumps(summary['tasks'], ensure_ascii=False)}\n总耗时：{summary['seconds']} 秒\n完成时间：{summary['finishTime']}\n通知状态：{notification}\n最终状态：{status}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(footer, flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
