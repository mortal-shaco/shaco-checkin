# name: 有道云笔记每日空间奖励
# cron: 55 0 * * *
"""独立维护版；来源 Sitoi/dailycheckin dailycheckin/youdao/main.py，
以及 lizhixu/ql-script-hub 的 youdao.py。
上游提交：135cc236e59ac4f14bcddc44acb3cbb3ed6010b5、
ac591a320092dcaeaf236b7c2b6acfd28981e589；均为 MIT。
YOUDAO_COOKIE：网页 note.youdao.com 登录后，从开发者工具 Network 中复制
发往 note.youdao.com 请求的完整 Cookie 请求头（不含 Cookie: 前缀）。
每行一个账号；分号分隔 Cookie 字段，字段只在第一个等号处分割。
默认依次同步奖励、签到、领取三次广告空间奖励；会改变账号空间额度。
YOUDAO_AD_REWARDS=0 可关闭三次广告奖励；默认 1 保留原动作。
YOUDAO_DRY_RUN=1 完全断网预演，通知也只模拟；不验证真实凭据。
QINGLONG_NOTIFY=0 关闭通知；可用 QINGLONG_NOTIFY_DIR 指定青龙通知目录。
兼容 DAILY_ACCOUNTS 中 YOUDAO|Cookie 和 YOUDAO|{"cookie":"Cookie"}。
迁移账号沿用 ad_count（0 至 3，默认 0）和 DAILY_DRY_RUN=1。
专用任务保留 00:55。如要使用原聚合有道时段，只将此专用任务改至 09:41。
原 youdaonote.py 改为 python3 scripts/youdao.py --sign-only，保留 09:50。
原密码登录需要完成官方验证。使用本人正常登录所得 Cookie 执行签到。

MIT License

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

import argparse
import base64
import configparser
from contextlib import contextmanager
import fcntl
import fnmatch
import hashlib
import hmac
import http.cookiejar
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request


_QL_LOG_TITLE = '有道云笔记每日空间奖励'
_QL_LOG_MODE_VARS = ('YOUDAO_DRY_RUN', 'DAILY_DRY_RUN')
_QL_LOG_SCHEMA = (('statistics',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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

TITLE = "有道云笔记每日空间奖励"
DISABLED = {"0", "false", "no", "off"}
BASE = "https://note.youdao.com"
LIMIT = 1024 * 1024
SIGN = "/yws/mapi/user?method=checkin"
BEIJING = timezone(timedelta(hours=8))


def log(message):
    _ql_log_print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def enabled(name, default="0"):
    return os.getenv(name, default).strip().lower() not in DISABLED | {""}


class TaskError(Exception):
    pass


class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 登录跳转不代表业务成功，禁止重定向携带凭据。
        raise TaskError("接口发生重定向，可能需要重新登录")


def parse_cookie(line, *, migrated=False, sign_only=False):
    result = {}
    for part in line.split(";"):
        if not part.strip():
            continue
        name, sep, value = part.strip().partition("=")
        if (not sep or not name or not value
                or any(c in name for c in " \t\r\n:")
                or any(ord(c) < 32 or ord(c) == 127 or ord(c) > 255 for c in value)
                or (name in result and result[name] != value)):
            raise TaskError("Cookie 格式错误，请复制完整请求头")
        result[name] = value
    signed_session = sign_only and result.get("YNOTE_LOGIN") and result.get("YNOTE_SESS")
    if not result or (not migrated and not result.get("YNOTE_PERS") and not signed_session):
        raise TaskError("Cookie 缺少 YNOTE_PERS，请重新获取登录凭据")
    return result


class Client:
    def __init__(self, cookies, *, migrated=False, timeout=15):
        self.migrated = migrated
        self.timeout = timeout
        jar = http.cookiejar.CookieJar()
        for name, value in cookies.items():
            jar.set_cookie(http.cookiejar.Cookie(
                0, name, value, None, False, "note.youdao.com", False, False,
                "/", True, True, None, True, None, None, {}, False))
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(jar), RestrictedRedirect())

    def request(self, path, method="POST", require_json=True, detailed=False):
        agent = "YNote" if self.migrated else "Youdao-Qinglong/1.0"
        req = urllib.request.Request(
            BASE + path, data=b"" if method == "POST" else None,
            method=method, headers={"Accept": "application/json", "User-Agent": agent})
        try:
            with self.opener.open(req, timeout=self.timeout) as response:
                data = response.read(LIMIT + 1)
                if response.status != 200:
                    raise TaskError("接口 HTTP 状态异常")
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403, 429):
                raise TaskError("登录凭据失效、需要验证或受到限流，请从官方入口处理") from None
            raise TaskError(f"接口 HTTP 错误 {exc.code}") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise TaskError("网络连接失败或超时") from None
        if len(data) > LIMIT:
            raise TaskError("接口响应超过大小限制")
        if not require_json:
            # 会话接口响应格式未在源码中声明；后续奖励接口必须逐项验证。
            return None
        try:
            result = json.loads(data)
        except (ValueError, UnicodeError):
            raise TaskError("接口未返回有效 JSON，可能需要重新登录") from None
        if not isinstance(result, dict):
            raise TaskError("接口响应结构异常")
        message = next((result[key] for key in ("message", "msg", "error") if isinstance(result.get(key), str)), "")
        if re.search(r"验证码|风控|限流|人机验证|captcha|verification required|rate.?limit", message, re.I):
            raise TaskError("服务端要求验证或限制请求频率，停止后续请求")
        if "errorCode" in result or ("error" in result and (not self.migrated or result["error"] not in (None, False, ""))):
            raise TaskError("接口返回业务错误，请检查登录状态")
        # 不臆测未知业务码含义；遇到未有依据的状态字段时失败闭合。
        use_old_success_code = self.migrated and type(result.get("code")) in (int, str) and str(result["code"]) == "0"
        if ("code" in result and not use_old_success_code) or (
            "success" in result and (not detailed or result["success"] is not True)
        ):
            raise TaskError("接口新增状态字段，需核对业务协议后继续")
        return result


def reward(result, key, *, migrated=False):
    value = result.get(key)
    if migrated and isinstance(value, str) and re.fullmatch(r"[0-9]{1,18}", value):
        value = int(value)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise TaskError("奖励字段缺失或无效，无法确认业务成功")
    return value // 1048576


def sign_reward(result, *, detailed=False, migrated=False):
    if not detailed:
        return reward(result, "space", migrated=migrated), ""
    try:
        if any(type(result.get(key)) not in (int, float, str) for key in ("space", "total", "time")):
            raise ValueError
        amount, total, stamp = (float(result[key]) for key in ("space", "total", "time"))
        if not all(math.isfinite(value) for value in (amount, total, stamp)) or not 0 <= amount <= total or stamp <= 0:
            raise ValueError
        signed_at = datetime.fromtimestamp(stamp / 1000).strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, OverflowError, OSError):
        raise TaskError("签到回执奖励或时间字段无效") from None
    return amount // 1048576, f"签到时间 {signed_at}；本次获得 {amount / 1048576:.1f} MB；累计获得 {total / 1048576:.1f} MB"


def account_ledger_key(cookies):
    for name in ("YNOTE_PERS", "YNOTE_LOGIN"):
        value = cookies.get(name)
        if value:
            return hashlib.sha256(f"{name}={value}".encode()).hexdigest()
    safe_key = json.dumps(sorted(cookies.items()), ensure_ascii=False)
    return hashlib.sha256(safe_key.encode()).hexdigest()


def ledger_record(location, day, records):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=location.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump({"day": day, "accounts": records}, stream, separators=(",", ":"))
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(location)
    except OSError:
        raise TaskError("无法保存今日签到记录，停止重复提交风险") from None
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


@contextmanager
def protected_sign(cookies):
    location = Path(os.getenv("YOUDAO_STATE_FILE", "").strip() or Path(__file__).with_name(".youdao_sign_state.json"))
    location = location.expanduser().absolute()
    key = account_ledger_key(cookies)
    lock = location.with_name(location.name + ".lock")
    try:
        with os.fdopen(os.open(lock, os.O_CREAT | os.O_RDWR, 0o600), "r+b") as handle:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            day = datetime.now(BEIJING).date().isoformat()
            state = json.loads(location.read_text()) if location.is_file() else {}
            if not isinstance(state, dict):
                raise ValueError
            records = state.get("accounts", {}) if state.get("day") == day else {}
            if not isinstance(records, dict):
                raise ValueError
            if records.get(key) == "pending":
                raise TaskError("本账号今日签到已提交且尚未确认，请在官方页面检查")
            if records.get(key) == "confirmed":
                yield False
                return
            records[key] = "pending"
            ledger_record(location, day, records)
            yield True
            records[key] = "confirmed"
            ledger_record(location, day, records)
    except (OSError, ValueError, RecursionError):
        raise TaskError("今日签到记录不可用，停止提交") from None


def identity(result, cookies):
    # 只显示官方返回的非敏感身份，不从会话 Cookie 推导身份。
    for key in ("nickname", "username", "displayName", "publicUid"):
        value = result.get(key)
        if isinstance(value, (str, int)) and not isinstance(value, bool):
            value = str(value)
            if value and not any(c in value for c in "\r\n") and not any(
                len(secret) >= 4 and secret in value for secret in cookies.values()
            ):
                # 手机号即使被标记为用户名也不输出。
                digits = "".join(c for c in value if c.isdigit())
                if key != "publicUid" and len(digits) >= 11:
                    continue
                log(f"官方账号身份（{key}）：{value}")


def notify(body, dry, sign_only=False):
    if not enabled("QINGLONG_NOTIFY", "1"):
        return "已关闭"
    selected = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    names = ("4cc5f70c13c67bbd", "youdao", "youdao.py", "scripts/youdao.py", "candidate.py")
    if sign_only:
        names += ("575d117646dd4fd8", "youdaonote.py", "scripts/youdaonote.py")
    if os.getenv("QINGLONG_NOTIFY", "auto").lower() == "auto" and selected is not None and not any(
        fnmatch.fnmatchcase(name, pattern)
        for pattern in re.split(r"[,;\s]+", selected) if pattern for name in names
    ):
        return "已关闭"
    if dry:
        log("⏭️ 断网预演：模拟发送脱敏通知")
        return "预演模拟"
    paths = []
    custom = os.getenv("QINGLONG_NOTIFY_DIR")
    if custom:
        paths.append(Path(custom))
    paths.extend([Path(__file__).resolve().parent, Path("/ql/data/scripts"), Path("/ql/scripts")])
    try:
        spec = importlib.util.find_spec("notify")
    except (ImportError, ValueError):
        spec = None
    candidates = ([Path(spec.origin)] if spec and spec.origin else [])
    candidates.extend(p / "notify.py" for p in paths)
    protected = {"YOUDAO_COOKIE", "DAILY_ACCOUNTS", "DAILY_OPTIONS", "YOUDAO_ACCOUNTS", "YOUDAO_CONFIG", "YOUDAO_DINGTALK"}
    child_env = {key: value for key, value in os.environ.items() if key not in protected}
    # 子进程设超时，禁止通知实现改变业务退出码或向日志输出凭据。
    for path in dict.fromkeys(candidates):
        if not path.is_file():
            continue
        program = ("import importlib.util,sys; "
                   "s=importlib.util.spec_from_file_location('ql_notify',sys.argv[1]); "
                   "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
                   "m.send(sys.argv[2],sys.argv[3])")
        try:
            subprocess.run([sys.executable, "-c", program, str(path), TITLE, body],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=20, check=True, env=child_env)
            return "已发送"
        except (OSError, subprocess.SubprocessError):
            log("⚠️ Python 通知发送失败，继续尝试兼容通知")
    for directory in paths:
        path = directory / "sendNotify.js"
        if not path.is_file():
            continue
        program = "Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>process.exit(1))"
        try:
            subprocess.run(["node", "-e", program, str(path), TITLE, body],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=20, check=True, env=child_env)
            return "已发送"
        except (OSError, subprocess.SubprocessError):
            log("⚠️ JavaScript 通知发送失败")
    log("⚠️ 通知不可用，保留业务退出码")
    return "不可用或失败"


def legacy_settings():
    config = configparser.ConfigParser(interpolation=None)
    config.read_dict({"account": {"cookie": "", "username": "", "password": ""},
                      "dingtalk": {"access_token": "", "secret": ""}, "schedule": {"time": "08:00"}})
    path = os.getenv("YOUDAO_CONFIG", "").strip()
    if path:
        try:
            with open(path, encoding="utf-8") as stream:
                config.read_file(stream)
        except (OSError, UnicodeError, configparser.Error):
            raise TaskError("无法读取旧有道 INI 配置") from None
    cookie = config["account"]["cookie"]
    old_account = bool(os.getenv("YOUDAO_ACCOUNTS") or config["account"]["username"] or config["account"]["password"])
    daily_time = os.getenv("YOUDAO_SCHEDULE_TIME", config["schedule"]["time"])
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", daily_time):
        raise TaskError("旧定时变量 YOUDAO_SCHEDULE_TIME 需要 HH:MM")
    bot = os.getenv("YOUDAO_DINGTALK")
    if bot is not None:
        token, sep, key = bot.partition("|")
        if bot and (not sep or not token or not key):
            raise TaskError("YOUDAO_DINGTALK 需要配套令牌和加签密钥")
    else:
        token = config["dingtalk"]["access_token"]
        key = config["dingtalk"]["secret"]
    if bool(token) != bool(key):
        raise TaskError("钉钉通知需要配套令牌和加签密钥")
    return cookie, old_account, daily_time, (token, key)


def dingtalk_notify(body, delivery, dry, bot, timeout):
    if dry or not all(bot) or delivery in {"已关闭", "预演模拟"}:
        return delivery
    token, key = bot
    timestamp = str(round(time.time() * 1000))
    signature = base64.b64encode(hmac.new(
        key.encode(), f"{timestamp}\n{key}".encode(), hashlib.sha256,
    ).digest()).decode()
    query = urlencode({"access_token": token, "timestamp": timestamp, "sign": signature})
    req = urllib.request.Request(
        "https://oapi.dingtalk.com/robot/send?" + query,
        data=json.dumps({"msgtype": "text", "text": {"content": TITLE + "\n" + body}}, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    try:
        opener = urllib.request.build_opener(RestrictedRedirect())
        with opener.open(req, timeout=timeout) as response:
            outcome = json.loads(response.read(65536))
        if response.status == 200 and isinstance(outcome, dict) and outcome.get("errcode") == 0:
            return "已发送"
    except (OSError, ValueError, TaskError):
        pass
    log("⚠️ 钉钉投递结果未确认")
    return delivery


def migrated_account(raw):
    options = json.loads(os.getenv("DAILY_OPTIONS") or "{}")
    if not isinstance(options, dict):
        raise TaskError("DAILY_OPTIONS 必须是对象")
    settings = options.get("YOUDAO")
    if settings in (None, False, ""):
        settings = {}
    if not isinstance(settings, dict) or any(re.search(r"cookie|token|password|phone|url", key, re.I) for key in settings):
        raise TaskError("YOUDAO 选项不得包含凭据")
    original = json.loads(raw) if raw.startswith("{") else {"cookie": raw}
    if not isinstance(original, dict):
        raise TaskError("YOUDAO 凭据必须是对象")
    config = {**settings, **original}
    if config.get("proxy") not in (None, False, ""):
        raise TaskError("YOUDAO 账号行不支持代理")
    cookie = config.get("cookie")
    if not isinstance(cookie, str) or not cookie.strip():
        raise TaskError("YOUDAO 账号行缺少 Cookie")
    ad_count = config.get("ad_count", 0)
    if ad_count is None:
        ad_count = 0
    if type(ad_count) not in (int, float, str, bool):
        raise TaskError("广告次数必须是数值")
    try:
        ad_count = math.floor(float(ad_count))
    except (ValueError, OverflowError):
        ad_count = 0
    return parse_cookie(cookie.strip(), migrated=True), max(0, min(ad_count, 3))


def load_accounts(dedicated_count, legacy_cookie="", sign_only=False):
    dedicated = [(line.strip(), False) for line in os.getenv("YOUDAO_COOKIE", "").splitlines() if line.strip()]
    if not dedicated and legacy_cookie:
        dedicated.append((legacy_cookie.strip(), False))
    migrated = []
    for line in os.getenv("DAILY_ACCOUNTS", "").split("\n"):
        tag, delimiter, raw = line.strip().partition("|")
        if delimiter and tag.strip().upper() == "YOUDAO":
            migrated.append((raw.strip(), True))
    accounts = []
    seen = set()
    for raw, old in dedicated + migrated:
        try:
            cookies, ad_count = migrated_account(raw) if old else (parse_cookie(raw, sign_only=sign_only), dedicated_count)
        except (TaskError, ValueError, RecursionError):
            accounts.append((None, 0, old))
            continue
        key = account_ledger_key(cookies)
        if key not in seen:
            seen.add(key)
            accounts.append((cookies, ad_count, old))
    return accounts


def run(sign_only=False):
    started = time.monotonic()
    global_dry = enabled("YOUDAO_DRY_RUN")
    daily_dry = os.getenv("DAILY_DRY_RUN") == "1"
    legacy_cookie, old_account, bot, options_error = "", False, ("", ""), ""
    timeout = 15
    try:
        if sign_only:
            legacy_cookie, old_account, _, bot = legacy_settings()
        if os.getenv("YOUDAO_TIMEOUT", "") or sign_only:
            timeout = float(os.getenv("YOUDAO_TIMEOUT", "20" if sign_only else "15"))
            if not 1 <= timeout <= 120:
                raise ValueError
    except ValueError:
        options_error = "YOUDAO_TIMEOUT 须为 1 至 120 秒"
    except TaskError as error:
        options_error = str(error)
    accounts = [] if options_error else load_accounts(3 if enabled("YOUDAO_AD_REWARDS", "1") else 0, legacy_cookie, sign_only)
    dry = global_dry or (daily_dry and bool(accounts) and all(old for _, _, old in accounts))
    title = "有道云笔记签到" if sign_only else TITLE
    log(f"🎯 {title}")
    log(f"开始时间：{datetime.now():%Y-%m-%d %H:%M:%S}；模式：{'断网预演' if dry else '实际运行'}；账号数：{len(accounts)}")
    totals = {"success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0}
    results = []
    config_error = not accounts
    if config_error:
        options_error = options_error or (
            "旧密码登录需要完成官方验证；请正常登录，将本人 Cookie 配置为 YOUDAO_COOKIE"
            if old_account else "请设置 YOUDAO_COOKIE，或沿用 DAILY_ACCOUNTS 的 YOUDAO 行"
        )
        log("❌ 配置错误：" + options_error)
    for index, (cookies, ad_count, old) in enumerate(accounts, 1):
        account_dry = global_dry or (old and daily_dry)
        account_start = time.monotonic()
        counts = {key: 0 for key in totals}
        earned = 0
        if sign_only:
            stages = [("每日签到", SIGN, "space", True)]
        else:
            stages = [("同步奖励", "/yws/api/daupromotion?method=sync", "rewardSpace", True),
                      ("每日签到", SIGN, "space", True)]
            stages.extend((f"广告奖励 {n}/3", "/yws/mapi/user?method=adRandomPrompt", "space", n <= ad_count)
                          for n in range(1, 4))
        planned = len(stages) + 1
        log(f"╭─ 👤 账号 {index}/{len(accounts)}")
        completed = 0
        stage_start = account_start
        try:
            if cookies is None:
                raise TaskError("Cookie 或账号选项配置无效")
            client = None if account_dry else Client(cookies, migrated=old or sign_only, timeout=timeout)
            stage_start = time.monotonic()
            log(f"▶️ 账号 {index} 阶段 1/{planned}：刷新登录会话")
            if client:
                client.request("/login/acc/pe/getsess?product=YNOTE", "GET", False)
            counts["success"] += 1
            completed += 1
            log(f"{'⏭️ 预演：不发送请求' if account_dry else '✅ 会话请求完成，等待奖励接口验证登录'}；"
                f"耗时 {time.monotonic() - stage_start:.2f} 秒；进度 1/{planned} ({100 // planned}%)")
            for number, (label, path, key, selected) in enumerate(stages, 2):
                stage_start = time.monotonic()
                log(f"▶️ 账号 {index} 阶段 {number}/{planned}：{label}")
                if not selected:
                    counts["skipped"] += 1
                    completed += 1
                    log(f"⏭️ 此账号未选择该广告奖励；耗时 {time.monotonic() - stage_start:.2f} 秒；"
                        f"进度 {completed}/{planned} ({completed * 100 // planned}%)")
                    continue
                if account_dry:
                    log("⏭️ 预演：接口、方法和奖励校验已就绪，不发送请求")
                else:
                    if old and number > 4:
                        time.sleep(0.5)
                    detail = ""
                    if path == SIGN:
                        with protected_sign(cookies) as send:
                            if not send:
                                counts["alreadyComplete"] += 1
                                completed += 1
                                log(f"☑️ 今日已核验签到；耗时 {time.monotonic() - stage_start:.2f} 秒；"
                                    f"进度 {completed}/{planned} ({completed * 100 // planned}%)")
                                continue
                            result = client.request(path, detailed=sign_only)
                            space, detail = sign_reward(result, detailed=sign_only, migrated=old)
                    else:
                        result = client.request(path)
                        space = reward(result, key, migrated=old)
                    identity(result, cookies)
                    earned += space
                    log(f"✅ {label}已确认，{detail or f'空间奖励 {space}M'}")
                counts["success"] += 1
                completed += 1
                log(f"阶段耗时 {time.monotonic() - stage_start:.2f} 秒；进度 {completed}/{planned} ({completed * 100 // planned}%)")
        except TaskError as exc:
            counts["failed"] += 1
            counts["skipped"] = planned - completed - 1
            log(f"❌ 账号 {index}：{exc}；阶段耗时 {time.monotonic()-stage_start:.2f} 秒；后续步骤已跳过")
        except Exception:
            counts["failed"] += 1
            counts["skipped"] = planned - completed - 1
            log(f"❌ 账号 {index}：未预期的本地错误，已隐藏异常详情；阶段耗时 {time.monotonic()-stage_start:.2f} 秒")
        for key in totals:
            totals[key] += counts[key]
        ok = counts["failed"] == 0
        results.append({"account": index, "ok": ok, "statistics": counts})
        log(f"╰─ 账号 {index} 统计：总任务 {planned}，成功 {counts['success']}，已完成 {counts['alreadyComplete']}，"
            f"跳过 {counts['skipped']}，失败 {counts['failed']}；耗时 {time.monotonic() - account_start:.2f} 秒")
        log(f"获取空间: {'预演未领取' if account_dry else '+' + str(earned) + 'M（仅已确认奖励）'}")
    succeeded = sum(item["ok"] for item in results)
    failed = len(results) - succeeded
    exit_code = 1 if config_error or failed else 0
    status = "configuration-error" if config_error else ("partial-failure" if failed and succeeded else "failure" if failed else "dry-run" if dry else "success")
    body = f"状态：{status}；账号总数：{len(accounts)}；成功：{succeeded}；失败：{failed}；预演：{'是，未验证真实业务' if dry else '否'}"
    summary_rows = [body, *(f"{label} {totals[key]}" for key, label in (
        ("success", "✅ 成功"), ("alreadyComplete", "☑️ 已完成"), ("skipped", "⏭️ 跳过"), ("failed", "❌ 失败"),
    ))]
    summary_rows.extend(f"账号 {item['account']} · {'成功' if item['ok'] else '失败'}" for item in results)
    if options_error:
        summary_rows.append(options_error)
    footer, _ = random_text(dry_run=dry or config_error, timeout=3.0)
    notification_text = "\n".join([*summary_rows, footer])
    notification = notify(notification_text, dry, sign_only)
    if sign_only:
        notification = dingtalk_notify(notification_text, notification, dry, bot, timeout)
    log("----------------------------------------")
    for row in summary_rows:
        log(row)
    log(f"子任务统计：{json.dumps(totals, ensure_ascii=False)}；总耗时 {time.monotonic()-started:.2f} 秒")
    log(f"完成时间：{datetime.now():%Y-%m-%d %H:%M:%S}；通知：{notification}；最终状态：{status}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps({"task": title, "mode": "dry-run" if dry else "live", "status": status,
          "accounts": len(accounts), "succeeded": succeeded, "failed": failed, "statistics": totals,
          "notification": notification, "results": results, "exitCode": exit_code}, ensure_ascii=False, separators=(",", ":")))
    print(footer, flush=True)
    return exit_code


def main():
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument("--sign-only", action="store_true", help="运行原 09:50 签到任务")
    parser.add_argument("--daemon", action="store_true", help="沿用旧签到常驻定时")
    args = parser.parse_args()
    if not args.daemon or enabled("YOUDAO_DRY_RUN"):
        return run(args.sign_only or args.daemon)
    while True:
        try:
            _, _, daily_time, _ = legacy_settings()
        except TaskError:
            return run(True)
        now = datetime.now()
        hour, minute = map(int, daily_time.split(":"))
        target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        time.sleep((target - now).total_seconds())
        run(True)


if __name__ == "__main__":
    sys.exit(main())
