#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: mybt 每日签到与访问积分
# cron: 2 8 * * *
"""独立 mybt 维护脚本，Python 3.9+，仅使用标准库。

来源：elongou-checkin/mybt-signin / signin.py，MIT 许可。
上游提交：f4bafa58df133dc3185e1f7908bb21ffc5d577e6。
提供的源文件未包含单独的版权声明；保留其来源与许可归属。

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

参数：MYBT_ACCOUNTS 每个非空行一个 JSON 对象；优先使用本人官网会话 token。
普通 Casdoor 登录可使用 username、password。可选字段为 cookie、user_id、secret。
也支持 username|password，每行仅在第一个 | 分割，密码里的 | 保留。
Token/Cookie 从本人登录 mybt 后的本站请求中获取。遇人机验证、限流或风控即
停止本站后续请求，在官网完成验证后用正常会话运行。
旧环境变量 MYBT_TOKEN、MYBT_USERNAME/MYBT_PASSWORD（兼容 CASDOOR_*）等
仅在未设置 MYBT_ACCOUNTS 时作为单账号输入。详细字段见同包 contract.json。
MYBT_DO_VISIT 默认 1；MYBT_DRY_RUN=1 完全断网，只检查配置，不声明业务成功。
沿用已上架计划，每日 08:02，按青龙服务器时区运行。
不自动注册、修改资料、发帖、消费积分或保存新令牌。
"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import fnmatch
import hashlib
import hmac
import http.cookiejar
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


_QL_LOG_TITLE = 'mybt 每日签到与访问积分'
_QL_LOG_MODE_VARS = ('MYBT_DRY_RUN',)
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



TITLE = "mybt 每日签到与访问积分"
CATALOG_ID = "3ec01ce8ee76b6c7"
TRUE = {"1", "true", "yes", "on", "y"}
FALSE = {"0", "false", "no", "off", "n"}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36"
MAX_BYTES = 1024 * 1024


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
    """仅承载脚本生成的安全错误，不包含响应、URL 或凭据。"""


class VerificationRequired(TaskError):
    """站点要求人工操作或暂停，结束本站本轮请求。"""


class SessionExpired(TaskError):
    """会话已明确失效，可使用普通登录。"""


VERIFICATION_FIELDS = ("requireCaptcha", "captchaRequired", "needCaptcha", "requireMfa", "mfaRequired", "needMfa")
VERIFICATION_TERMS = (
    "captcha", "turnstile", "turing test", "人机", "验证码", "图灵测试", "双重验证", "二次验证", "多因素",
    "too many requests", "too many failed", "rate limit", "risk control", "请求过于频繁", "尝试次数过多", "风控", "限流",
    "multi-factor", "two-factor", "mfa required", "access temporarily denied",
)


def stop_for_verification(message="服务要求人工验证或触发风控"):
    raise VerificationRequired(message + "，已停止本站本轮请求；请在官网核对")


def check_verification(result):
    _, status, headers, raw = result
    if status == 429:
        stop_for_verification("服务返回 HTTP 429 限流")
    if status == 403:
        stop_for_verification("服务返回 HTTP 403 拒绝访问")
    if any(key.lower() == "cf-mitigated" and value.lower() == "challenge" for key, value in headers.items()):
        stop_for_verification()
    html = raw[:8192].lower()
    if b"/cdn-cgi/challenge-platform/" in html or b"<title>just a moment" in html:
        stop_for_verification()


def check_payload_verification(payload):
    if not isinstance(payload, dict):
        return
    if any(payload.get(key) is True for key in VERIFICATION_FIELDS):
        stop_for_verification()
    if str(payload.get("code")) in {"403", "429"}:
        stop_for_verification()
    for key in ("error", "message", "msg", "status", "code"):
        value = payload.get(key)
        if isinstance(value, str) and any(term in value.casefold() for term in VERIFICATION_TERMS):
            stop_for_verification()


def env(name, default=""):
    return os.environ.get(name, default).strip()


def flag(name, default=False):
    value = env(name, "1" if default else "0").lower()
    if value not in TRUE | FALSE:
        raise TaskError(f"{name} 只能使用布尔开关值")
    return value in TRUE


def log(text):
    _ql_log_print(f"[{time.strftime('%H:%M:%S')}] {text}", flush=True)


def origin(url):
    p = urllib.parse.urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.username or p.password:
        raise TaskError("服务地址必须为不含凭据的 HTTPS 地址")
    try:
        port = p.port or 443
    except ValueError:
        raise TaskError("服务地址端口无效") from None
    return p.hostname.lower(), port


def base_address(name, default):
    value = env(name, default).rstrip("/")
    origin(value)
    p = urllib.parse.urlsplit(value)
    if p.path or p.query or p.fragment:
        raise TaskError(f"{name} 仅支持 HTTPS 站点根地址")
    return value


class GuardedRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed, enabled):
        self.allowed = allowed
        self.enabled = enabled

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not self.enabled or origin(newurl) not in self.allowed:
            raise TaskError("拒绝意外重定向，未转发凭据")
        if req.get_method() not in {"GET", "HEAD"}:
            raise TaskError("拒绝重定向带凭据的提交请求")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class HTTP:
    def __init__(self, urls, dry=False, redirects=False):
        self.allowed = {origin(url) for url in urls}
        self.dry = dry
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
            GuardedRedirect(self.allowed, redirects),
        )

    def request(self, url, method="GET", obj=None, headers=None, body=None):
        if self.dry:
            raise TaskError("断网预演禁止 HTTP 请求")
        if origin(url) not in self.allowed:
            raise TaskError("拒绝向非预期站点发送请求")
        h = {"User-Agent": UA, "Accept": "application/json, text/html;q=0.9,*/*;q=0.8",
             "Accept-Language": "zh-CN,zh;q=0.9"}
        if obj is not None:
            body = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            h["Content-Type"] = "application/json"
        h.update(headers or {})
        request = urllib.request.Request(url, data=body, headers=h, method=method)
        try:
            response = self.opener.open(request, timeout=30)
        except urllib.error.HTTPError as exc:
            response = exc
        except TaskError:
            raise
        except Exception:
            raise TaskError("网络请求失败或超时，请检查连接及服务状态") from None
        try:
            with response:
                raw = response.read(MAX_BYTES + 1)
                if len(raw) > MAX_BYTES:
                    raise TaskError("响应过大，已拒绝处理")
                return response.geturl(), response.code, dict(response.headers), raw
        except TaskError:
            raise
        except Exception:
            raise TaskError("读取网络响应失败") from None


def object_response(result):
    _, status, _, raw = result
    check_verification(result)
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError):
        if status == 401:
            raise SessionExpired("站点会话已失效，请在官网登录后更新 Token") from None
        if not 200 <= status < 300:
            raise TaskError(f"接口返回 HTTP {status}，未确认业务成功") from None
        raise TaskError("响应不是有效 JSON，未确认业务成功") from None
    check_payload_verification(value)
    if status == 401:
        raise SessionExpired("站点会话已失效，请在官网登录后更新 Token")
    if not 200 <= status < 300:
        raise TaskError(f"接口返回 HTTP {status}，未确认业务成功")
    if not isinstance(value, dict):
        raise TaskError("响应结构不符，未确认业务成功")
    return value


def rejected(data):
    if data.get("error") or data.get("success") is False or data.get("ok") is False:
        return True
    if "code" in data and (type(data["code"]) not in {str, int} or data["code"] not in (0, 200, "0", "200")):
        return True
    return "status" in data and data["status"] not in ("ok", "success", 0, 200)


def numeric(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def sort_query(query):
    values = {}
    for pair in query.split("&") if query else []:
        key, sep, val = pair.partition("=")
        values[key] = val if sep else None
    return "&".join(k if values[k] is None else f"{k}={values[k]}" for k in sorted(values))


def build_sign_headers(method, api_path, body, secret):
    path, _, query = api_path.partition("?")
    timestamp = str(int(time.time()))
    digest = hashlib.sha256((body or "").encode("utf-8")).hexdigest()
    canonical = f"{method.upper()}\n{path}\n{sort_query(query)}\n{digest}\n{timestamp}"
    signature = hmac.new(secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()
    return {"X-Sign": signature, "X-Timestamp": timestamp}


class CasdoorLogin:
    def __init__(self, base, auth, account, dry=False):
        self.base, self.auth, self.account = base, auth, account
        self.http = HTTP([base, auth], dry, redirects=True)

    @staticmethod
    def param(url, key):
        p = urllib.parse.urlsplit(url)
        return (urllib.parse.parse_qs(p.query).get(key) or
                urllib.parse.parse_qs(p.fragment).get(key) or [""])[0].strip()

    def finish(self, result):
        check_verification(result)
        url, status, headers, body = result
        if not 200 <= status < 400:
            raise TaskError(f"登录回调 HTTP {status}")
        location = headers.get("Location") or headers.get("location")
        if location:
            url = urllib.parse.urljoin(url, location)
        if self.param(url, "error") in {"interaction_required", "consent_required"}:
            stop_for_verification("Casdoor 要求在官网继续授权")
        if origin(url) != origin(self.base):
            return ""
        token = self.param(url, "token")
        if not token:
            text = body.decode("utf-8", "replace")
            match = re.search(r"[?&#]token=([A-Za-z0-9_\-.]+)", text)
            token = match.group(1) if match else ""
        if token:
            return token
        login_code = self.param(url, "login_code")
        if login_code:
            log("登录回调使用 login_code，正在交换会话令牌")
            payload = object_response(self.http.request(
                self.base + "/api/auth/session", "POST", {"login_code": login_code},
                {"Origin": self.base, "Referer": self.base + "/login"}))
            if rejected(payload):
                raise TaskError("会话交换被服务拒绝")
            token = payload.get("token")
            if not token and isinstance(payload.get("data"), dict):
                token = payload["data"].get("token")
            if isinstance(token, str) and token.strip():
                return token.removeprefix("Bearer ").strip()
            raise TaskError("会话交换未返回令牌")
        return ""

    def login(self):
        result = self.http.request(self.base + "/api/auth/casdoor/login")
        token = self.finish(result)
        if token:
            return token
        authorize_url, status, _, _ = result
        if not 200 <= status < 400:
            raise TaskError(f"OAuth 初始化 HTTP {status}")
        if origin(authorize_url) != origin(self.auth):
            raise TaskError("OAuth 授权站点不匹配，请检查 MYBT_AUTH_URL")
        params = {k: self.param(authorize_url, k) for k in ("client_id", "redirect_uri", "scope", "state")}
        if not params["client_id"] or not params["redirect_uri"]:
            raise TaskError("OAuth 缺少 client_id 或 redirect_uri")
        if origin(params["redirect_uri"]) != origin(self.base):
            raise TaskError("OAuth 回调地址不属于配置的 mybt 站点")
        query = {"clientId": params["client_id"], "responseType": "code", "type": "code",
                 "redirectUri": params["redirect_uri"], "scope": params["scope"] or "openid profile email",
                 "state": params["state"]}
        suffix = "?" + urllib.parse.urlencode(query)
        app_json = object_response(self.http.request(self.auth + "/api/get-app-login" + suffix))
        if app_json.get("status") != "ok" or not isinstance(app_json.get("data"), dict):
            raise TaskError("Casdoor 未返回有效应用信息")
        app = app_json["data"]
        check_payload_verification(app)
        for item in app.get("providers") or []:
            if not isinstance(item, dict) or item.get("rule") not in {"Always", "Internet-Only"}:
                continue
            provider = item.get("provider") or item
            if isinstance(provider, dict) and provider.get("category") == "Captcha":
                stop_for_verification("Casdoor 要求官网交互式验证")
        payload = {"application": app.get("name") or "KiteYuan KiteMagnet",
                   "organization": app.get("organization") or "KiteYuan Users Organization",
                   "username": self.account["username"], "password": self.account["password"],
                   "autoSignin": True, "type": "code", "signinMethod": "Password"}
        result = self.http.request(self.auth + "/api/login" + suffix, "POST", payload,
                                   {"Origin": self.auth, "Referer": authorize_url})
        data = object_response(result)
        if data.get("status") != "ok":
            raise TaskError("Casdoor 登录被拒绝，请检查账号密码及验证要求")
        auth_data = data.get("data")
        if auth_data in ("NextMfa", "RequiredMfa") or (isinstance(auth_data, dict) and auth_data.get("required") is True):
            stop_for_verification("Casdoor 要求在官网继续授权")
        code = ""
        for value in (data.get("data"), data.get("data2")):
            if isinstance(value, dict):
                value = value.get("code") or value.get("authCode")
            if isinstance(value, str) and value:
                if value.startswith(("https://", "http://")):
                    if origin(value) not in {origin(self.base), origin(self.auth)}:
                        raise TaskError("授权结果指向非预期站点")
                    code = self.param(value, "code")
                elif len(value) < 4096:
                    code = value
                if code:
                    break
        if not code:
            log("登录已接受，继续授权回调以获取会话")
            result = self.http.request(authorize_url)
            token = self.finish(result)
            if token:
                return token
            code = self.param(result[0], "code")
            if not code:
                match = re.search(r"code=([A-Za-z0-9_\-.]+)", result[3].decode("utf-8", "replace"))
                code = match.group(1) if match else ""
        if not code:
            raise TaskError("授权结果未提供可用授权码或令牌")
        callback = self.base + "/api/auth/casdoor/callback?" + urllib.parse.urlencode({"code": code, "state": params["state"]})
        token = self.finish(self.http.request(callback))
        if not token:
            raise TaskError("登录回调未返回令牌或 login_code")
        return token


class MybtClient:
    def __init__(self, base, token, account, dry=False):
        self.base = base
        self.token = token.removeprefix("Bearer ").strip()
        self.cookie = account.get("cookie", "")
        self.secret = account.get("secret") or env("MYBT_SECRET", "change-this-secret")
        self.http = HTTP([base], dry)

    def request(self, method, path, obj=None):
        path = "/api" + path
        body = "" if obj is None else json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        headers = {"Authorization": "Bearer " + self.token, "Content-Type": "application/json",
                   "Origin": self.base, "Referer": self.base + "/"}
        if self.cookie:
            headers["Cookie"] = self.cookie
        headers.update(build_sign_headers(method, path, body, self.secret))
        return self.http.request(self.base + path, method, headers=headers,
                                 body=None if obj is None else body.encode("utf-8"))

    def me(self):
        payload = object_response(self.request("GET", "/auth/me"))
        if rejected(payload) or not isinstance(payload.get("user"), dict) or not payload["user"]:
            raise TaskError("账号信息未通过业务校验，请检查登录凭据")
        user = payload["user"]
        if not any(user.get(k) is not None and user.get(k) != "" for k in ("id", "uid", "username", "nickname", "displayName", "display_name", "name")):
            raise TaskError("账号信息缺少身份字段，未确认登录成功")
        if payload.get("sign_secret"):
            if not isinstance(payload["sign_secret"], str):
                raise TaskError("接口签名密钥格式异常")
            self.secret = payload["sign_secret"]
        return user

    def action(self, name):
        result = self.request("POST", "/auth/points/tasks/" + name, {})
        check_verification(result)
        _, status, _, raw = result
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeError):
            raise TaskError("任务响应不是有效 JSON，未确认成功") from None
        check_payload_verification(data)
        if not isinstance(data, dict):
            raise TaskError("任务响应结构异常，未确认成功")
        message = str(data.get("error") or data.get("message") or data.get("msg") or "").strip().lower()
        # 不使用上游对任意 2xx 的宽松判定；仅接受已观察到的 added 字段或明确重复完成语义。
        already = message in {"已签到", "今日已签到", "今天已签到", "已完成", "今日已完成", "已领取",
                              "already signed in", "already checked in", "already completed", "already claimed"}
        if status in {200, 400, 409} and already and data.get("success") is not False:
            return "already", "☑️ 服务确认今日已完成"
        if not 200 <= status < 300 or rejected(data):
            raise TaskError(f"任务被拒绝（HTTP {status}），未确认成功")
        added = data.get("added")
        if not numeric(added) or added < 0:
            raise TaskError("任务未返回有效 added 积分字段，未确认成功")
        return "success", f"✅ 任务成功，获得 {added} 积分"


def load_accounts():
    if "MYBT_ACCOUNTS" in os.environ:
        lines = [line for line in os.environ["MYBT_ACCOUNTS"].splitlines() if line.strip()]
        accounts = []
        for line in lines:
            try:
                if line.lstrip().startswith("{"):
                    item = json.loads(line)
                elif "|" in line:
                    username, password = line.split("|", 1)
                    item = {"username": username, "password": password}
                else:
                    raise ValueError()
                if isinstance(item, dict):
                    item.pop("turnstile_token", None)
                accounts.append(item if isinstance(item, dict) else {"_invalid": True})
            except ValueError:
                accounts.append({"_invalid": True})
        return accounts
    item = {
        "token": env("MYBT_TOKEN"), "username": env("MYBT_USERNAME") or env("CASDOOR_USERNAME"),
        "password": env("MYBT_PASSWORD") or env("CASDOOR_PASSWORD"), "cookie": env("MYBT_COOKIE"),
        "user_id": env("MYBT_USER_ID"),
    }
    return [item] if any(item.values()) else []


def validate_account(item):
    allowed = {"token", "username", "password", "cookie", "user_id", "secret"}
    if set(item) - allowed:
        raise TaskError("账号行不是有效对象或含未知字段，请按契约填写")
    if any(not isinstance(value, str) or any(c in value for c in "\r\n\x00") for value in item.values()):
        raise TaskError("账号字段必须为无换行的字符串")
    token = item.get("token", "").removeprefix("Bearer ").strip()
    if not token and bool(item.get("username")) != bool(item.get("password")):
        raise TaskError("username 和 password 必须成对提供")
    if not token and not (item.get("username") and item.get("password")):
        raise TaskError("缺少 token 或 username/password 凭据")


def public_value(value, secrets):
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return ""
    text = str(value)
    for secret in sorted((s for s in secrets if isinstance(s, str) and s), key=len, reverse=True):
        text = text.replace(secret, "[凭据已隐藏]")
    text = re.sub(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", text)
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[邮箱已隐藏]", text)
    text = re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\u202a-\u202e\u2066-\u2069]", " ", text)
    return text


def show_user(user, secrets):
    fields = [(label, public_value(user.get(key), secrets)) for key, label in (
        ("nickname", "昵称"), ("username", "用户名"), ("displayName", "显示名称"),
        ("display_name", "显示名称"), ("name", "名称"), ("uid", "公开 UID"), ("id", "公开 UID"))]
    visible = [f"{label}: {value}" for label, value in fields if value]
    points = user.get("points")
    if numeric(points):
        visible.append(f"积分: {points}")
    log("；".join(visible) if visible else "接口未返回可公开显示的身份")


class AccountRun:
    def __init__(self, number, dry):
        self.number, self.dry = number, dry
        self.started = time.monotonic()
        self.stopped = False
        self.blocked = False
        self.stats = dict(total=0, success=0, already=0, skipped=0, failed=0)

    def stage(self, title, call=None, skip=False):
        self.stats["total"] += 1
        stage = self.stats["total"]
        started = time.monotonic()
        log(f"账号 {self.number} · 阶段 {stage} · {title} · 开始")
        try:
            if self.stopped or self.blocked:
                outcome, message, value = "skipped", "⏭️ 已停止本站请求", None
            elif skip:
                outcome, message, value = "skipped", "⏭️ 已按配置跳过", None
            elif self.dry and call is None:
                outcome, message, value = "skipped", "⏭️ 断网预演：仅展示计划，未执行业务请求", None
            else:
                value = call()
                outcome, message = value if isinstance(value, tuple) else ("success", "✅ 阶段校验通过")
            self.stats[outcome] += 1
            log(f"账号 {self.number} · 阶段 {stage} · {message} · 耗时 {time.monotonic() - started:.2f} 秒")
            return not (self.stopped or self.blocked), value
        except Exception as exc:
            self.stopped = isinstance(exc, VerificationRequired)
            self.stats["failed"] += 1
            message = str(exc) if isinstance(exc, TaskError) else "内部处理失败（详情已隐藏），请检查接口契约"
            log(f"账号 {self.number} · 阶段 {stage} · ❌ {message} · 耗时 {time.monotonic() - started:.2f} 秒")
            return False, None

    def finish(self):
        elapsed = round(time.monotonic() - self.started, 3)
        ok = not self.stats["failed"] and not self.blocked
        log(f"账号 {self.number} 统计：总任务 {self.stats['total']}，成功 {self.stats['success']}，"
            f"已完成 {self.stats['already']}，跳过 {self.stats['skipped']}，失败 {self.stats['failed']}，"
            f"耗时 {elapsed:.2f} 秒，状态 {'安全停止' if self.stopped or self.blocked else '预演通过' if self.dry and ok else '成功' if ok else '失败'}")
        return {"account": self.number, "ok": ok, "tasks": self.stats, "seconds": elapsed,
                "verificationStopped": self.stopped or self.blocked}


def run_account(number, item, base, auth, dry, do_visit, seen_configs, seen_accounts):
    run = AccountRun(number, dry)
    valid, _ = run.stage("配置校验", lambda: validate_account(item))
    if not valid:
        return run.finish()
    token = item.get("token", "").removeprefix("Bearer ").strip()
    account_config = ("token", token) if token else ("login", item["username"].casefold())
    if account_config in seen_configs:
        run.stage("同账号重复配置", skip=True)
        return {**run.finish(), "duplicate": True}
    seen_configs.add(account_config)
    if dry:
        for title in ("官网会话或普通 Casdoor 登录计划", "账号与签名密钥校验", "每日签到"):
            run.stage(title)
        run.stage("访问积分", skip=not do_visit)
        run.stage("完成后积分查询")
        return run.finish()
    secrets = [item.get(key, "") for key in ("token", "username", "password", "cookie", "secret")]
    secrets.append(env("MYBT_SECRET"))
    secrets.append(item.get("token", "").removeprefix("Bearer ").strip())
    for part in item.get("cookie", "").split(";"):
        if "=" in part:
            secrets.append(part.split("=", 1)[1].strip())

    def authenticate():
        if token:
            client = MybtClient(base, token, item)
            try:
                user = client.me()
            except SessionExpired:
                if not (item.get("username") and item.get("password")):
                    raise
                log("⚠️ 站点会话已失效，尝试一次普通 Casdoor 登录")
            else:
                log("✅ 本人官网会话通过校验")
                return {"client": client, "user": user}
        active_token = CasdoorLogin(base, auth, item).login()
        secrets.extend((active_token, active_token.removeprefix("Bearer ").strip()))
        log("✅ Casdoor 登录成功，令牌仅在内存使用")
        return {"client": MybtClient(base, active_token, item), "user": None}

    ok, auth_result = run.stage("官网会话或普通 Casdoor 登录", authenticate)
    if ok:
        client = auth_result["client"]
        ok, user = run.stage("账号与签名密钥校验", lambda: auth_result["user"] or client.me())
        if ok:
            secrets.append(client.secret)
            show_user(user, secrets)
            account_key = next((("username" if key == "username" else "uid", str(user[key]).casefold())
                                for key in ("id", "uid", "username")
                                if type(user.get(key)) in (str, int) and user[key] != ""), None)
            if account_key and account_key in seen_accounts:
                for title in ("每日签到", "访问积分", "完成后积分查询"):
                    run.stage(title, skip=True)
                log("⏭️ 本人官网账户已在本轮处理，跳过重复任务")
                return {**run.finish(), "duplicate": True}
            if account_key:
                seen_accounts.add(account_key)
    else:
        run.stage("账号与签名密钥校验", skip=True)
    if not ok:
        for title in ("每日签到", "访问积分", "完成后积分查询"):
            run.stage(title, skip=True)
        return run.finish()
    run.stage("每日签到", lambda: client.action("signin"))
    run.stage("访问积分", lambda: client.action("visit"), skip=not do_visit)
    final_ok, user = run.stage("完成后积分查询", client.me)
    if final_ok:
        secrets.append(client.secret)
        show_user(user, secrets)
        points = user.get("points")
        if numeric(points):
            print(f"points_after: {points}", flush=True)
    return run.finish()


def notification_selected():
    switch = env("QINGLONG_NOTIFY", "auto").lower()
    if switch in FALSE:
        return False
    if switch not in TRUE | {"auto"}:
        log("⚠️ QINGLONG_NOTIFY 无效，通知已禁用")
        return False
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return True  # 本脚本列入通知默认清单。
    selectors = re.split(r"[,;\s]+", os.environ["QINGLONG_NOTIFY_SCRIPTS"].strip())
    path = Path(__file__)
    names = {CATALOG_ID, path.name, path.as_posix()}
    for marker in ("/ql/data/scripts/", "/ql/scripts/"):
        if marker in path.as_posix():
            names.add(path.as_posix().split(marker, 1)[1])
    return any(fnmatch.fnmatchcase(name, pattern) for pattern in selectors if pattern for name in names)


def qinglong_notify(body):
    # 子进程隔离青龙通知模块；捕获而不回显第三方日志，异常不能改变业务退出码。
    python_code = """import importlib, importlib.util, json, sys
p = json.load(sys.stdin)
if p['path']:
    spec = importlib.util.spec_from_file_location('qinglong_task_notify', p['path'])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
else:
    module = importlib.import_module('notify')
module.send(p['title'], p['body'])
"""
    paths = [None]
    if env("QINGLONG_NOTIFY_DIR"):
        paths.append(str(Path(env("QINGLONG_NOTIFY_DIR")) / "notify.py"))
    paths.extend(["/ql/data/scripts/notify.py", "/ql/scripts/notify.py"])
    for path in paths:
        if path is not None and not Path(path).is_file():
            continue
        try:
            result = subprocess.run([sys.executable, "-c", python_code],
                input=json.dumps({"path": path, "title": TITLE, "body": body}),
                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45, check=False)
            if result.returncode == 0:
                return "已调用青龙通知"
        except Exception:
            pass
    directories = ([env("QINGLONG_NOTIFY_DIR")] if env("QINGLONG_NOTIFY_DIR") else [])
    directories.extend(["/ql/data/scripts", "/ql/scripts"])
    node_code = "const fs=require('fs');const p=JSON.parse(fs.readFileSync(0,'utf8'));Promise.resolve().then(()=>require(p.path).sendNotify(p.title,p.body)).catch(()=>{process.exitCode=1});"
    for directory in directories:
        path = Path(directory) / "sendNotify.js"
        if not path.is_file():
            continue
        try:
            result = subprocess.run(["node", "-e", node_code],
                input=json.dumps({"path": str(path.resolve()), "title": TITLE, "body": body}),
                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45, check=False)
            if result.returncode == 0:
                return "已调用青龙通知"
        except Exception:
            pass
    return "青龙通知不可用或失败（不改变业务退出码）"


def legacy_notifications(ok, body):
    """保留上游可选通知：微信测试号优先，失败后 WxPusher 和配置的 PushPlus。"""
    def request(url, payload=None):
        return object_response(HTTP([url]).request(url, "POST" if payload is not None else "GET", payload))

    title = "mybt 签到成功" if ok else "mybt 签到失败"
    appid, secret, template, openid = [env(k) for k in ("WX_TEST_APPID", "WX_TEST_APP_SECRET", "WX_TEST_TEMPLATE_ID", "WX_TEST_OPENID")]
    if all((appid, secret, template, openid)):
        try:
            query = urllib.parse.urlencode({"grant_type": "client_credential", "appid": appid, "secret": secret})
            data = request("https://api.weixin.qq.com/cgi-bin/token?" + query)
            token = data.get("access_token")
            if not isinstance(token, str) or not token:
                raise TaskError("微信测试号未返回令牌")
            data = request("https://api.weixin.qq.com/cgi-bin/message/template/send?" + urllib.parse.urlencode({"access_token": token}),
                {"touser": openid, "template_id": template, "data": {"result": {"value": title}, "detail": {"value": body[:200]}}})
            if data.get("errcode") == 0:
                log("✅ 微信测试号通知已发送")
                return
            raise TaskError("微信测试号返回失败")
        except Exception:
            log("⚠️ 微信测试号通知失败，继续备用通知渠道（详情已隐藏）")
    app_token, uids = env("WXPUSHER_APP_TOKEN"), [x.strip() for x in env("WXPUSHER_UIDS").split(",") if x.strip()]
    if app_token and uids:
        try:
            data = request("https://wxpusher.zjiecode.com/api/send/message", {"appToken": app_token, "content": title + "\n" + body,
                           "summary": title, "contentType": 1, "uids": uids})
            log("✅ WxPusher 通知已发送" if data.get("code") == 1000 else "⚠️ WxPusher 通知失败（详情已隐藏）")
        except Exception:
            log("⚠️ WxPusher 通知失败（详情已隐藏）")
    if env("PUSHPLUS_TOKEN"):
        try:
            data = request("https://www.pushplus.plus/send", {"token": env("PUSHPLUS_TOKEN"), "title": title, "content": body, "template": "txt"})
            log("✅ PushPlus 通知已发送" if data.get("code") == 200 else "⚠️ PushPlus 通知失败（详情已隐藏）")
        except Exception:
            log("⚠️ PushPlus 通知失败（详情已隐藏）")


def main():
    started, start_time = time.monotonic(), time.strftime("%Y-%m-%d %H:%M:%S")
    accounts, results = [], []
    # 错写预演开关时也禁止错误收尾意外联网；flag 随后报告配置错误。
    dry = "MYBT_DRY_RUN" in os.environ and env("MYBT_DRY_RUN").lower() not in FALSE
    configured, interrupted = True, False
    log("📋 ========== " + TITLE + " ==========")
    log("🕒 开始时间：" + start_time)
    try:
        accounts = load_accounts()
        dry = flag("MYBT_DRY_RUN")
        log(f"运行模式：{'断网预演' if dry else '正式执行'}；账号总数：{len(accounts)}")
        base = base_address("MYBT_BASE_URL", "https://mybt.kiteyuan.info")
        auth = base_address("MYBT_AUTH_URL", "https://auth.kiteyuan.info")
        do_visit = flag("MYBT_DO_VISIT", True)
        if not accounts:
            raise TaskError("未配置账号，请设置 MYBT_ACCOUNTS；兼容旧单账号凭据变量")
        seen_configs, seen_accounts = set(), set()
        stopped = False
        for number, item in enumerate(accounts, 1):
            if stopped:
                blocked_run = AccountRun(number, dry)
                blocked_run.blocked = True
                blocked_run.stage("账号处理")
                result = blocked_run.finish()
            else:
                try:
                    result = run_account(number, item, base, auth, dry, do_visit, seen_configs, seen_accounts)
                except Exception:
                    failed_run = AccountRun(number, dry)
                    def account_error():
                        raise TaskError("账号处理异常，详情已隐藏；继续其他账号")
                    failed_run.stage("账号处理", account_error)
                    result = failed_run.finish()
            results.append(result)
            stopped = result["verificationStopped"]
    except KeyboardInterrupt:
        interrupted = True
        log("❌ 用户中断，未完成的账号不能视为成功")
    except Exception as exc:
        configured = False
        log("❌ 配置错误：" + (str(exc) if isinstance(exc, TaskError) else "配置处理失败，详情已隐藏"))
        log(f"运行模式：{'断网预演' if dry else '未执行'}；账号总数：{len(accounts)}")
    duplicates = sum(item.get("duplicate", False) for item in results)
    successes = sum(item["ok"] and not item.get("duplicate", False) for item in results)
    failures = len(accounts) - successes - duplicates
    exit_code = 130 if interrupted else 2 if not configured else 1 if failures else 0
    status = ("configuration-error" if not configured else "failure" if interrupted else
              "partial-failure" if failures and successes else "failure" if failures else "dry-run" if dry else "success")
    totals = {key: sum(item["tasks"][key] for item in results) for key in ("total", "success", "already", "skipped", "failed")}
    log("--------------------------------------------------")
    body = (f"状态：{status}；模式：{'断网预演，未执行业务' if dry else '正式执行'}；"
            f"账号总数：{len(accounts)}，成功数：{successes}，失败数：{failures}，重复跳过：{duplicates}；"
            f"子任务总数：{totals['total']}，成功：{totals['success']}，已完成：{totals['already']}，"
            f"跳过：{totals['skipped']}，失败：{totals['failed']}")
    log(body)
    notification = "已禁用"
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    try:
        if notification_selected():
            if dry:
                notification = "断网预演：已生成脱敏通知摘要，未发送通知"
            else:
                notification = qinglong_notify((body + "\n" + _ql_run_footer))
                legacy_notifications(exit_code == 0, (body + "\n" + _ql_run_footer))
    except Exception:
        notification = "通知异常（不改变业务退出码）"
    log("通知状态：" + notification)
    finish_time = time.strftime("%Y-%m-%d %H:%M:%S")
    elapsed = round(time.monotonic() - started, 3)
    log(f"总耗时：{elapsed:.2f} 秒；完成时间：{finish_time}；最终状态：{status}；退出码：{exit_code}")
    if not dry:
        print("DONE: success" if exit_code == 0 else "DONE: failed", flush=True)
    elif exit_code == 0:
        log("MYBT_DRY_RUN_OK：配置校验通过，未执行网络请求或业务操作")
    summary = {"applicationKey": "mybt", "status": status, "mode": "dry-run" if dry else "live",
               "accounts": len(accounts), "succeeded": successes, "failed": failures, "duplicate": duplicates, "tasks": totals,
               "accountResults": results, "startTime": start_time, "finishTime": finish_time,
               "seconds": elapsed, "notification": notification, "exitCode": exit_code}
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
