#!/usr/bin/env python3
# name: LINUX DO 登录与浏览统计
# cron: 37 */5 * * *
# 来源: lzylipu/l-checkin main.py, commit 2c71083614d6ef87c8b502e1440fec3b08ab59c3
# 原始通知参考: lzylipu/l-checkin notify.py。原源码未附版权声明。
# SPDX-License-Identifier: MIT
"""LINUX DO 维护版（Python 标准库，无浏览器或私有仓库依赖）。
LINUXDO_COOKIES: 浏览器登录 https://linux.do 后，从开发者工具网络面板
复制本站请求的完整 Cookie 请求头；每个非空行一个账号，不用 & 或 @ 分隔。
BROWSE_ENABLED=true、TOPIC_LIMIT=50、BROWSE_COUNT=20 保持上游参数默认值。
仅读取登录状态、话题和统计；不随机点赞，不伪造阅读时长，不承诺签到积分。
LINUXDO_DRY_RUN=1 完全断网，使用本地样例验证流程，不验证真实凭据。
QINGLONG_NOTIFY=0 关闭通知；可用 QINGLONG_NOTIFY_DIR 指定青龙通知模块目录。

MIT License (upstream: lzylipu/l-checkin)
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:
The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.
THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import datetime as dt
import json
import os
from pathlib import Path
import random
import re
import sys
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser


_QL_LOG_TITLE = 'LINUX DO 登录与浏览统计'
_QL_LOG_MODE_VARS = ('LINUXDO_DRY_RUN',)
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



TITLE = 'LINUX DO 登录与浏览统计'
HOME = 'https://linux.do'
DISABLED = {'0', 'false', 'no', 'off'}
METRICS = {'days_visited': '访问天数', 'topics_entered': '浏览话题',
           'posts_read_count': '已读帖子', 'time_read': '阅读时长（秒）',
           'likes_given': '给出点赞', 'likes_received': '收到点赞', 'post_count': '发帖数'}
REQUIREMENTS = {0: {'topics_entered': 5, 'posts_read_count': 30, 'time_read': 600},
                1: {'days_visited': 15, 'likes_given': 1, 'likes_received': 1,
                    'post_count': 3, 'topics_entered': 20, 'posts_read_count': 100, 'time_read': 3600}}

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


class TaskError(Exception):
    pass

def log(message):
    _ql_log_print(f'[{dt.datetime.now():%H:%M:%S}] {message}', flush=True)

def boolean(name, default):
    value = os.getenv(name, default).strip().lower()
    if value not in DISABLED | {'1', 'true', 'yes', 'on'}:
        raise TaskError(f'{name} 必须为布尔值')
    return value not in DISABLED

def integer(name, default, low, high):
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        raise TaskError(f'{name} 必须为整数') from None
    if not low <= value <= high:
        raise TaskError(f'{name} 必须在 {low} 至 {high} 之间')
    return value

def validate_cookie(cookie):
    for part in cookie.split(';'):
        if not part.strip():
            continue
        name, sep, value = part.strip().partition('=')
        if not sep or not re.fullmatch(r'[!#$%&\'*+.^_`|~0-9A-Za-z-]+', name) or not value:
            raise TaskError('Cookie 格式无效，请复制完整请求头')
    if not cookie or any(ord(c) < 32 or ord(c) > 126 for c in cookie):
        raise TaskError('Cookie 包含无效字符')

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class Client:
    def __init__(self, cookie):
        self.cookie = cookie
        self.opener = urllib.request.build_opener(NoRedirect())

    def get(self, path, as_json=True):
        if not path.startswith('/') or path.startswith('//'):
            raise TaskError('拒绝非本站地址')
        request = urllib.request.Request(HOME + path, headers={
            'Cookie': self.cookie, 'User-Agent': 'Mozilla/5.0 Qinglong-LinuxDo/1.0',
            'Accept': 'application/json' if as_json else 'text/html',
            'Accept-Language': 'zh-CN,zh;q=0.9'})
        try:
            with self.opener.open(request, timeout=15) as response:
                if response.status != 200:
                    raise TaskError('接口 HTTP 状态异常')
                raw = response.read(2 * 1024 * 1024 + 1)
                if len(raw) > 2 * 1024 * 1024:
                    raise TaskError('接口响应超出大小限制')
                text = raw.decode('utf-8')
        except urllib.error.HTTPError as exc:
            raise TaskError(f'接口 HTTP {exc.code}，请检查 Cookie 或站点访问限制') from None
        except (urllib.error.URLError, TimeoutError, OSError, UnicodeError):
            raise TaskError('接口网络、超时或编码错误') from None
        if not as_json:
            return text
        try:
            data = json.loads(text)
        except ValueError:
            raise TaskError('接口未返回有效 JSON，可能遇到登录或访问验证页面') from None
        if not isinstance(data, dict) or data.get('errors') or data.get('error') or data.get('success') is False:
            raise TaskError('接口业务失败或响应结构异常')
        return data

class TopicParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = {}
        self.has_heading = False
        self.has_post = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'h1':
            self.has_heading = True
        if re.fullmatch(r'post_\d+', attrs.get('id', '')):
            self.has_post = True
        if tag == 'a':
            href = attrs.get('href', '')
            parsed = urllib.parse.urlsplit(href)
            if parsed.netloc and (parsed.scheme != 'https' or parsed.netloc != 'linux.do'):
                return
            match = re.fullmatch(r'/t/(?:[^/]+/)?(\d+)(?:/\d+)?/?', parsed.path)
            if match:
                self.links.setdefault(match.group(1), parsed.path)

def stage(stats, number, name, operation):
    started = time.monotonic()
    log(f'阶段 {number}：{name}')
    try:
        operation()
        stats['success'] += 1
        log(f'✅ 阶段 {number} 完成，耗时 {time.monotonic() - started:.2f} 秒')
    except TaskError as exc:
        stats['failed'] += 1
        log(f'❌ 阶段 {number}：{exc}，耗时 {time.monotonic() - started:.2f} 秒')
        raise

def account(cookie, dry, browse, limit, count, stats):
    client = None if dry else Client(cookie)
    user = {}
    def login():
        nonlocal user
        data = {'current_user': {'username': '断网预演账号', 'trust_level': 0}} if dry else client.get('/session/current.json')
        user = data.get('current_user')
        if not isinstance(user, dict) or not isinstance(user.get('username'), str) or not user['username'].strip():
            raise TaskError('未取得已登录账号身份，Cookie 可能过期')
        level = user.get('trust_level')
        if type(level) is not int or not 0 <= level <= 4:
            raise TaskError('信任等级字段无效')
        # 官方公开用户名按原值输出；不输出其他可能含敏感字段的数据。
        log(f'账号身份：{user["username"]}；信任等级 TL{level}')
    stage(stats, 1, '登录身份校验' if not dry else '本地登录结构预演', login)
    def browsing():
        if dry:
            log(f'本地预演：发现上限 {limit}，浏览目标 {count}；不请求站点')
            return
        parser = TopicParser()
        parser.feed(client.get('/', False))
        links = list(parser.links.values())[:limit]
        if not links:
            raise TaskError('首页未发现话题；不把访问验证页面视为浏览成功')
        selected = random.sample(links, min(count, len(links)))
        log(f'发现 {len(links)} 个话题，读取 {len(selected)} 个')
        failures = 0
        for index, path in enumerate(selected, 1):
            try:
                page = TopicParser()
                page.feed(client.get(path, False))
                if not (page.has_heading and page.has_post):
                    raise TaskError('话题正文校验失败')
                log(f'✅ 话题 {index}/{len(selected)}：正文读取成功')
            except TaskError as exc:
                failures += 1
                log(f'❌ 话题 {index}/{len(selected)}：{exc}')
        if failures:
            raise TaskError(f'{failures} 个话题读取失败')
    browsing_failed = False
    if browse and count:
        try:
            stage(stats, 2, '话题浏览（不点赞、不上报模拟时长）', browsing)
        except TaskError:
            browsing_failed = True
    else:
        stats['skipped'] += 1
        log('阶段 2：⏭️ 话题浏览已按配置跳过')
    def summary():
        if dry:
            data = {'user_summary': {key: 0 for key in METRICS}}
        else:
            data = client.get('/u/' + urllib.parse.quote(user['username'], safe='') + '/summary.json')
        values = data.get('user_summary')
        if not isinstance(values, dict):
            raise TaskError('缺少用户统计数据')
        for key in METRICS:
            value = values.get(key)
            if type(value) not in (int, float) or value < 0 or not value < float('inf'):
                raise TaskError('统计指标缺失或格式无效')
        for key, label in METRICS.items():
            requirement = REQUIREMENTS.get(user['trust_level'], {}).get(key)
            result = str(values[key])
            if requirement is not None:
                result += f' / 参考要求 {requirement}（' + ('达标' if values[key] >= requirement else '未达标') + '）'
            log(f'{label}：{result}')
        log('升级要求为上游参考值，站点实际审核结果以官方为准')
    # 登录失败禁止后续请求；浏览失败仍查询统计，最后保持失败。
    stage(stats, 3, '用户统计与升级参考', summary)
    if browsing_failed:
        raise TaskError('浏览阶段失败，统计已完成')

def notify(body, dry):
    if os.getenv('QINGLONG_NOTIFY', '1').strip().lower() in DISABLED:
        return '已关闭'
    if dry:
        log('断网预演：已生成脱敏通知摘要，跳过通知模块联网发送')
        return '断网预演未发送'
    paths = [Path(__file__).resolve().parent / 'notify.py']
    if os.getenv('QINGLONG_NOTIFY_DIR'):
        paths.insert(0, Path(os.environ['QINGLONG_NOTIFY_DIR']) / 'notify.py')
    paths += [Path('/ql/data/scripts/notify.py'), Path('/ql/scripts/notify.py')]
    for path in paths:
        if not path.is_file():
            continue
        try:
            # 独立进程限制通知耗时并抑制第三方模块的输出。
            code = ("import importlib.util,sys; "
                    "s=importlib.util.spec_from_file_location('notify',sys.argv[1]); "
                    "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
                    "r=m.send(sys.argv[2],sys.argv[3]); sys.exit(1 if r is False else 0)")
            result = subprocess.run([sys.executable, '-c', code, str(path), TITLE, body],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    timeout=20, check=False)
            if result.returncode == 0:
                return '已调用青龙通知'
        except (OSError, subprocess.TimeoutExpired):
            continue
    return '通知模块不可用或发送失败（保留业务退出码）'

def main():
    started = time.monotonic()
    dry = os.getenv('LINUXDO_DRY_RUN', '0').strip().lower() not in DISABLED
    rows = (line.strip() for line in os.getenv('LINUXDO_COOKIES', '').splitlines())
    cookies = list(dict.fromkeys(row for row in rows if row))
    log(f'========== {TITLE} ==========')
    log(f'开始时间：{dt.datetime.now().isoformat(timespec="seconds")}；模式：{"断网预演" if dry else "正式运行"}；账号数：{len(cookies)}')
    results = []
    config_error = False
    try:
        dry = boolean('LINUXDO_DRY_RUN', '0')
        browse = boolean('BROWSE_ENABLED', 'true')
        limit = integer('TOPIC_LIMIT', 50, 1, 500)
        count = integer('BROWSE_COUNT', 20, 0, 500)
        if not cookies:
            raise TaskError('请设置必填 LINUXDO_COOKIES，每个非空行一个账号')
    except TaskError as exc:
        config_error = True
        log(f'❌ 配置错误：{exc}')
    if not config_error:
        for number, cookie in enumerate(cookies, 1):
            begin = time.monotonic()
            stats = {'account': number, 'success': 0, 'alreadyComplete': 0, 'skipped': 0, 'failed': 0}
            log(f'---------- 账号 {number}/{len(cookies)} ----------')
            try:
                validate_cookie(cookie)
                account(cookie, dry, browse, limit, count, stats)
            except TaskError as exc:
                if not stats['failed']:
                    stats['failed'] += 1
                    log(f'❌ 账号配置错误：{exc}')
            except Exception:
                stats['failed'] += 1
                log('❌ 未预期的运行或响应结构异常（已抑制敏感详情）')
            stats['total'] = sum(stats[key] for key in ('success', 'alreadyComplete', 'skipped', 'failed'))
            stats['seconds'] = round(time.monotonic() - begin, 2)
            stats['status'] = 'failed' if stats['failed'] else 'success'
            results.append(stats)
            log(f'账号 {number} 统计：总任务 {stats["total"]}，成功 {stats["success"]}，已完成 {stats["alreadyComplete"]}，跳过 {stats["skipped"]}，失败 {stats["failed"]}，耗时 {stats["seconds"]} 秒')
    good = sum(item['status'] == 'success' for item in results)
    bad = len(results) - good
    status = 'configuration-error' if config_error else ('partial-failure' if bad and good else 'failure' if bad else 'dry-run' if dry else 'success')
    code = 1 if config_error or bad else 0
    body = f'状态：{status}；账号总数：{len(cookies)}；成功：{good}；失败：{bad}；配置错误：{int(config_error)}'
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    delivery = notify((body + "\n" + _ql_run_footer), dry)
    log('----------------------------------------')
    log(body)
    totals = {key: sum(item[key] for item in results) for key in ('total', 'success', 'alreadyComplete', 'skipped', 'failed')}
    log('子任务统计：' + json.dumps(totals, ensure_ascii=False))
    log(f'通知状态：{delivery}')
    finish = dt.datetime.now().isoformat(timespec='seconds')
    elapsed = round(time.monotonic() - started, 2)
    log(f'完成时间：{finish}；总耗时：{elapsed} 秒；最终状态：{status}')
    if dry and code == 0:
        log('DRY_RUN_OK：本地预演通过，未验证真实业务')
    elif code == 0:
        log('LINUXDO_TASK_SUCCESS：已验证登录及启用任务')
    _ql_log_print('TASK_SUMMARY=' + json.dumps({'status': status, 'mode': 'dry-run' if dry else 'live',
          'accounts': len(cookies), 'success': good, 'failed': bad, 'configurationError': config_error,
          'tasks': totals, 'accountResults': results, 'notification': delivery, 'seconds': elapsed,
          'finishTime': finish, 'exitCode': code}, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return code

if __name__ == '__main__':
    sys.exit(main())
