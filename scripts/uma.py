# -*- coding: utf-8 -*-
# name: 赛马娘官网每日签到
# cron: 8 10 * * *
# @File     : uma.py
# @Time     : 2026/07/14 14:30
# @Author   : Jckling
# Source: jckling/Daily-Bonus, checkin/uma.py
# License: MIT
# Copyright (c) Jckling
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""赛马娘官网签到（Python 3，仅标准库）。

登录 https://uma.komoejoy.com/ 的签到活动页，用浏览器开发者工具的
网络面板查看该站签到请求的 Cookie 请求头。将完整值写入 UMA_COOKIES，
每个账号占一行；仅提取 site、joy_jct、DedeUserID、SESSDATA。
不使用 &、@ 分隔账号，不记录 Cookie。保留原单账号格式。
UMA_DRY_RUN=1 时只检查配置并展示计划，不进行任何网络调用或通知投递。
每日 08:00 为独立版建议周期；上游文件未声明 cron。
只自动执行每日签到；不抽奖、不消费积分、不发布内容。
QINGLONG_NOTIFY=auto 默认仅为显式选择的脚本投递通知；可设 1 强制开启，
0 关闭。QINGLONG_NOTIFY_SCRIPTS 支持目录路径、文件名、glob 和目录编号，
以逗号、分号或空白分隔，* 表示全部，空值表示全部关闭。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import string
import subprocess
import sys
import time
from datetime import datetime
from urllib import request, parse, error


_QL_LOG_TITLE = '赛马娘官网每日签到'
_QL_LOG_MODE_VARS = ('UMA_DRY_RUN',)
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



TITLE = '赛马娘官网每日签到'
CATALOG_ID = '792bd50268357a67'
BASE_URL = 'https://l11-activity-web-hk.komoejoy.com'
ACTIVITY_GROUP_ID = '1755595320481626'
ACTIVITY_ID = '10000244'
DRAW_ACTIVITY_ID = '10000385'
APP_ID = '6829'
APPKEY = '7200bfa761c94eae9ceb168bf4b129d0'
SECRET = '+RIq/MaHJf9h23eOdjyXB6lkXL0LjcTGuPiNRyTtZX4='
NEEDED_KEYS = ('site', 'joy_jct', 'DedeUserID', 'SESSDATA')
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
TIMEOUT = 15
MAX_BYTES = 1024 * 1024
REDACTIONS = []


class TaskError(Exception):
    pass


def clean(value):
    text = str(value)
    for secret in sorted(set(REDACTIONS), key=len, reverse=True):
        if secret:
            text = text.replace(secret, '[已隐藏]')
    text = re.sub(r'(?i)(cookie|token|sessdata|joy_jct|session|sign)\s*[:=]\s*[^\s;]+', r'\1=[已隐藏]', text)
    text = re.sub(r'(?<!\d)1[3-9]\d{9}(?!\d)', '[手机号已隐藏]', text)
    return ''.join(ch if ch.isprintable() else ' ' for ch in text)


def log(text):
    _ql_log_print(f'[{datetime.now():%H:%M:%S}] {clean(text)}', flush=True)


def parse_cookie(line):
    if any(ord(c) < 32 or ord(c) > 126 for c in line):
        raise TaskError('Cookie 必须为无控制字符的请求头文本')
    values = {}
    for part in line.split(';'):
        key, sep, value = part.strip().partition('=')
        if sep and key in NEEDED_KEYS:
            values[key] = value
    if not values or not any(values.values()):
        raise TaskError('Cookie 中缺少有效的站点字段，请重新从签到请求获取')
    # 上游未证明全部四个字段对所有登录方式均为必填，交由状态接口验证。
    return '; '.join(f'{k}={v}' for k, v in values.items())


def build_params(extra=None):
    ts = int(time.time() * 1000)
    nonce = str(ts) + ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(10))
    params = dict(activity_group_id=ACTIVITY_GROUP_ID, activity_id=ACTIVITY_ID,
                  lang='zh', app_id=APP_ID, nonce=nonce, ts=ts, appkey=APPKEY)
    params.update(extra or {})
    raw = '&'.join(f'{k}={params[k]}' for k in sorted(params) if params[k] or params[k] == 0)
    params['sign'] = hashlib.md5((raw + '&secret=' + SECRET).encode()).hexdigest()
    return params


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Cookie 与签名绝不转发至跳转地址，也不自动重放写入请求。
        return None


class Client:
    def __init__(self, cookie, dry=False):
        self.cookie, self.dry = cookie, dry
        self.opener = request.build_opener(NoRedirect())
        self.identities = set()

    def call(self, path, extra=None, method='GET'):
        if self.dry:
            raise TaskError('预演禁止网络请求')
        params = parse.urlencode(build_params(extra)).encode('ascii')
        headers = {'accept': 'application/json, text/plain, */*',
                   'cookie': self.cookie, 'origin': 'https://uma.komoejoy.com',
                   'referer': 'https://uma.komoejoy.com/',
                   'user-agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36'}
        url = BASE_URL + path
        data = None
        if method == 'GET':
            url += '?' + params.decode('ascii')
        else:
            data = params
            headers['content-type'] = 'application/x-www-form-urlencoded;charset=UTF-8'
        try:
            with self.opener.open(request.Request(url, data=data, headers=headers, method=method), timeout=TIMEOUT) as response:
                if response.status != 200:
                    raise TaskError('HTTP 状态异常')
                payload = response.read(MAX_BYTES + 1)
            if len(payload) > MAX_BYTES:
                raise TaskError('响应超过大小限制')
            obj = json.loads(payload)
        except TaskError:
            raise
        except error.HTTPError as exc:
            raise TaskError(f'HTTP 请求失败（状态 {exc.code}）') from None
        except Exception:
            raise TaskError('网络超时、连接失败或响应不是有效 JSON') from None
        if not isinstance(obj, dict) or type(obj.get('code')) is not int or obj['code'] != 0:
            raise TaskError('业务未成功（需要 code=0），请检查活动与登录状态')
        self.show_identity(obj)
        return obj.get('data')

    def show_identity(self, obj):
        # 仅打印官方明确命名的公开身份字段，绝不遍历 Cookie 或设备字段。
        if not isinstance(obj, dict):
            return
        for key in ('nickname', 'nickName', 'username', 'displayName', 'uid', 'publicUid'):
            value = obj.get(key)
            if isinstance(value, (str, int)) and not isinstance(value, bool) and str(value):
                item = (key, str(value))
                if item not in self.identities:
                    self.identities.add(item)
                    # UID 为公开身份，不按手机号规则处理。
                    safe = str(value)
                    for credential in REDACTIONS:
                        if credential:
                            safe = safe.replace(credential, '[已隐藏]')
                    safe = ''.join(c if c.isprintable() else ' ' for c in safe)
                    _ql_log_print(f'[{datetime.now():%H:%M:%S}] 官方身份 {key}: {safe}', flush=True)
        for key in ('data', 'user', 'profile', 'account'):
            if isinstance(obj.get(key), dict):
                self.show_identity(obj[key])


def month_range(now=None):
    now = now or datetime.now()
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end = start.replace(year=start.year + 1, month=1) if start.month == 12 else start.replace(month=start.month + 1)
    return int(start.timestamp() * 1000), int(end.timestamp() * 1000) - 1


def numeric(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0 and value < float('inf')


def run_account(index, line, dry):
    started = time.monotonic()
    stats = dict(total=5, success=0, alreadyComplete=0, skipped=0, failed=0)
    log(f'账号 {index} 开始')
    try:
        cookie = parse_cookie(line)
    except TaskError as exc:
        log(f'账号 {index} 配置错误：{exc}')
        stats.update(failed=1, skipped=4)
        stats['configurationError'] = True
        stats['seconds'] = round(time.monotonic() - started, 3)
        log(f'账号 {index} 统计：总任务 5，成功 0，已完成 0，跳过 4，失败 1，耗时 {stats["seconds"]} 秒')
        return stats
    client = Client(cookie, dry)
    signed = False
    record_total = None

    def stage(number, name, action):
        begin = time.monotonic()
        log(f'账号 {index} 阶段 {number}/5 {name} 开始')
        try:
            result = action()
            status, detail = result
            stats[status] += 1
            log(f'账号 {index} 阶段 {number}/5 {name}：{detail}；耗时 {time.monotonic()-begin:.3f} 秒')
        except Exception as exc:
            stats['failed'] += 1
            detail = str(exc) if isinstance(exc, TaskError) else '响应结构异常或本地处理失败'
            log(f'账号 {index} 阶段 {number}/5 {name} 失败：{detail}；耗时 {time.monotonic()-begin:.3f} 秒')

    def sign():
        nonlocal signed
        status = client.call('/activity/sign/v2/status')
        if type(status) is not int or status not in (0, 1):
            raise TaskError('签到状态未知，停止签到写入')
        if status == 1:
            signed = True
            return 'alreadyComplete', '今日已签到'
        client.call('/activity/sign/v2/in', method='POST')
        confirmed = client.call('/activity/sign/v2/status')
        if type(confirmed) is not int or confirmed != 1:
            raise TaskError('写入后未确认签到状态，不重试写入')
        signed = True
        return 'success', '签到成功'

    def records():
        nonlocal record_total
        start, end = month_range()
        data = client.call('/activity/sign/v2/record', dict(start_time=str(start), end_time=str(end), page_num='1', page_size='31'))
        if not isinstance(data, dict) or type(data.get('total')) is not int or data['total'] < 0 or not isinstance(data.get('data'), list):
            raise TaskError('签到记录字段不完整')
        record_total = data['total']
        dates = [r.get('signDateTimeString') for r in data['data'] if isinstance(r, dict) and isinstance(r.get('signDateTimeString'), str)]
        return 'success', f'本月签到: 已签到 {record_total} 天；最近签到时间: {max(dates) if dates else "无记录"}'

    def rewards():
        data = client.call('/activity/uma/sign/config')
        if not isinstance(data, dict) or not all(isinstance(data.get(k), dict) for k in ('daily_sign_prize_list', 'total_sign_prize_list')):
            raise TaskError('奖励配置字段不完整')
        if not signed or record_total is None:
            raise TaskError('奖励配置已读取，但缺少已确认签到与本月次数，无法判断今日奖励')
        key = str(record_total) if record_total else str(datetime.now().day)
        parts = []
        for field, title in [('daily_sign_prize_list', '今日奖励'), ('total_sign_prize_list', '累计签到奖励')]:
            reward = data[field].get(key)
            if reward is None:
                parts.append(f'{title}: 无对应奖励')
            elif isinstance(reward, dict):
                name = reward.get('prize_name') or ''
                num, point = reward.get('prize_num', 0), reward.get('add_point', 0)
                if not isinstance(name, str) or not numeric(num) or not numeric(point):
                    raise TaskError('奖励数据格式异常')
                parts.append(f'{title}: {name.strip()} x{num} + {point} 积分')
            else:
                raise TaskError('奖励项格式异常')
        return 'success', '；'.join(parts)

    def points():
        data = client.call('/activity/uma/sign/draw_assert', {'activity_id': DRAW_ACTIVITY_ID})
        if not isinstance(data, dict) or not all(numeric(data.get(k)) for k in ('available', 'total')):
            raise TaskError('积分余额字段不完整')
        text = f'积分余额: 可用 {data["available"]}，总计 {data["total"]}'
        for key, title in [('used', '已用'), ('expiring', '即将到期')]:
            if key in data:
                if not numeric(data[key]):
                    raise TaskError('积分明细格式异常')
                text += f'，{title} {data[key]}'
        return 'success', text

    stage(1, '凭据检查', lambda: ('success', 'Cookie 格式已检查，未输出凭据'))
    for n, name, action in [(2, '每日签到', sign), (3, '当月记录', records), (4, '每日与累计奖励', rewards), (5, '积分余额', points)]:
        stage(n, name, (lambda: ('skipped', 'DRY_RUN：已检查执行计划，未发送请求')) if dry else action)
    stats['seconds'] = round(time.monotonic() - started, 3)
    log(f'账号 {index} 统计：总任务 {stats["total"]}，成功 {stats["success"]}，已完成 {stats["alreadyComplete"]}，跳过 {stats["skipped"]}，失败 {stats["failed"]}，耗时 {stats["seconds"]} 秒')
    return stats


def notify(summary, dry, footer=""):
    switch = os.environ.get('QINGLONG_NOTIFY', 'auto').lower().strip()
    selected = os.environ.get('QINGLONG_NOTIFY_SCRIPTS')
    names = [CATALOG_ID, 'checkin/uma.py', 'uma.py', 'candidate.py', Path(__file__).name, str(Path(__file__))]
    listed = selected is not None and any(fnmatch.fnmatch(name, pattern) for pattern in re.split(r'[,;\s]+', selected.strip()) if pattern for name in names)
    enabled = switch in TRUE or (switch == 'auto' and listed)
    if switch in FALSE or not enabled:
        return '已关闭或未被选择'
    if dry:
        return '预演摘要已记录，断网模式不投递通知'
    body = f'状态 {summary["status"]}；账号总数 {summary["accounts"]}，成功 {summary["success"]}，失败 {summary["failed"]}；子任务失败 {summary["tasks"]["failed"]}'
    # 隔离通知库的输出和异常，防止通知模块打印配置；超时不影响业务退出码。
    if footer:
        body += '\n' + footer
    child = '''import importlib.util, sys
from pathlib import Path
kind, target, title, body = sys.argv[1:]
if kind == 'module':
    from notify import send
else:
    spec = importlib.util.spec_from_file_location('ql_notify', target)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    send = module.send
send(title, body)
'''
    candidates = [('module', '')]
    directories = [os.environ.get('QINGLONG_NOTIFY_DIR'), '/ql/data/scripts', '/ql/scripts']
    for directory in directories:
        if directory:
            path = Path(directory) / 'notify.py'
            if path.is_file():
                candidates.append(('file', str(path)))
    for kind, target in candidates:
        try:
            result = subprocess.run([sys.executable, '-c', child, kind, target, TITLE, body], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
            if result.returncode == 0:
                return '已投递'
        except Exception:
            pass
    for directory in directories:
        if directory and (Path(directory) / 'sendNotify.js').is_file():
            try:
                result = subprocess.run(['node', '-e', 'Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>process.exit(1))', str(Path(directory) / 'sendNotify.js'), TITLE, body], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
                if result.returncode == 0:
                    return '已投递'
            except Exception:
                pass
    return '不可用或投递失败（保留业务退出码）'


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

def main():
    started = time.monotonic()
    start_time = datetime.now().isoformat(timespec='seconds')
    lines = [line.strip() for line in os.environ.get('UMA_COOKIES', '').splitlines() if line.strip()]
    for line in lines:
        REDACTIONS.append(line)
        for part in line.split(';'):
            key, sep, value = part.strip().partition('=')
            if sep and key in NEEDED_KEYS and value:
                REDACTIONS.append(value)
    raw_mode = os.environ.get('UMA_DRY_RUN', '0').strip().lower()
    dry = raw_mode in TRUE
    invalid_mode = raw_mode not in TRUE | FALSE
    log(f'========== {TITLE} ==========')
    log(f'🚀 开始时间：{start_time}；运行模式：{"断网预演" if dry else "正式"}；账号数量：{len(lines)}')
    results = []
    if invalid_mode:
        log('配置错误：UMA_DRY_RUN 必须为 1/0、true/false、yes/no 或 on/off')
    elif not lines:
        log('配置错误：缺少 UMA_COOKIES，请按每行一个账号填写')
    else:
        for index, line in enumerate(lines, 1):
            results.append(run_account(index, line, dry))
    failed = sum(r['failed'] > 0 for r in results)
    config_error = invalid_mode or not lines or any(r.get('configurationError') for r in results)
    exit_code = int(bool(failed or config_error))
    status = 'configuration-error' if config_error else ('partial-failure' if 0 < failed < len(lines) else 'failure') if failed else 'dry-run' if dry else 'success'
    tasks = {key: sum(r[key] for r in results) for key in ('total', 'success', 'alreadyComplete', 'skipped', 'failed')}
    summary = dict(status=status, mode='dry-run' if dry else 'live', accounts=len(lines), success=len(results)-failed, failed=failed, tasks=tasks, startTime=start_time, exitCode=exit_code)
    footer, _ = random_text(dry_run=dry or config_error, timeout=3.0)
    summary['notification'] = notify(summary, dry or invalid_mode, footer)
    summary['seconds'] = round(time.monotonic() - started, 3)
    summary['finishTime'] = datetime.now().isoformat(timespec='seconds')
    log('------------------------------------------------------------')
    log(f'任务统计：账号总数 {len(lines)}，成功 {summary["success"]}，失败 {failed}；子任务 {json.dumps(tasks, ensure_ascii=False)}')
    log(f'通知状态：{summary["notification"]}；总耗时 {summary["seconds"]} 秒')
    log(f'完成时间：{summary["finishTime"]}；最终状态：{status}')
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer, flush=True)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
