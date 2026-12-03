#!/usr/bin/env python3
# name: ActivityWatch 屏幕时长记录
# cron: 49 * * * *
# 来源: michelledaviest/daily-checkin-bot, scripts/screen_logger.py
# 上游提交: d86334d5924df2bd47084c7a55d4628c93ddbd0a
# License: MIT (effectiveLicense); upstream input contains no copyright notice.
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
"""每小时读取 ActivityWatch HTTP 服务，按日期更新 Google 表格。

Python >=3.10；安装公开依赖 google-auth>=2,<3。无须其他仓库或应用可执行文件。
ActivityWatch 必须提供可访问的 HTTP 数据服务；默认 localhost:5600，青龙容器
应通过 AW_SERVER 指向数据所在服务，不能用容器自身替代电脑数据源。

SCREEN_ACCOUNTS 每个非空行是一个 JSON 对象，字段 sheet_id 和 service_account
必填；service_account 为 Google Cloud 服务账号 JSON 密钥对象。先启用 Sheets
API、创建服务账号密钥，并将目标表格共享给 client_email（编辑权限）。从表格 URL
/d/<ID>/ 获取 sheet_id；提前创建 screen_time 工作表及 local_date 和指标表头。
每行可覆盖 aw_server、laptop_bucket、phone_bucket、screen_time_tab、timezone、
break_min_seconds。JSON 字符串中的换行使用转义形式，不能用 & 或 @ 分隔账号。

兼容单账号 SHEET_ID + GSA_KEY_JSON（或显式 GSA_KEY_PATH），不再隐式读取
~/.config/checkin-bot/.env 或默认密钥文件。全局参数保留 TIMEZONE（默认
America/New_York）、SCREEN_TIME_TAB（screen_time）、AW_SERVER、LAPTOP_BUCKET
（aw-watcher-afk_<hostname>）、PHONE_BUCKET（空即仅电脑）、BREAK_MIN_SECONDS
（300）。SHEET_TAB 原说明未实际使用，仍使用 SCREEN_TIME_TAB。

必需表头：local_date, laptop_screen_hours, laptop_breaks_count,
laptop_longest_focus_block_min；启用手机时还需 phone_screen_hours,
phone_breaks_count, phone_longest_focus_block_min。仅更新指标列，其他列保持原样。
SCREEN_DRY_RUN=1 完全断网，仅校验配置并用本地事件验证计算及更新计划，不读密钥文件，
不认证、不通知、不写表。预演允许占位 service_account 对象，不能证明真实业务成功。
QINGLONG_NOTIFY=auto 默认仅匹配 QINGLONG_NOTIFY_SCRIPTS 的任务通知；1 强制启用，
0 禁用。选择器支持目录路径、文件名、通配符和 catalogId，逗号/分号/空白分隔。
通知模块不可用不会改变业务退出码；预演只记录通知摘要。
"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import fnmatch
import json
import math
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from zoneinfo import ZoneInfo


_QL_LOG_TITLE = 'ActivityWatch 屏幕时长记录'
_QL_LOG_MODE_VARS = ('SCREEN_DRY_RUN',)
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



TITLE = 'ActivityWatch 屏幕时长记录'
CATALOG = 'f5dda6d90f455cf3'
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
LAPTOP = ['laptop_screen_hours', 'laptop_breaks_count', 'laptop_longest_focus_block_min']
PHONE = ['phone_screen_hours', 'phone_breaks_count', 'phone_longest_focus_block_min']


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
    _ql_log_print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise TaskError('拒绝 HTTP 重定向')


def http(url, method='GET', headers=None, data=None):
    # No credentials or raw response data are ever included in error messages.
    try:
        with build_opener(NoRedirect()).open(Request(url, data=data, headers=headers or {}, method=method), timeout=15) as response:
            raw = response.read(10 * 1024 * 1024 + 1)
            if len(raw) > 10 * 1024 * 1024:
                raise TaskError('HTTP 响应超过大小限制')
            return response.status, dict(response.headers), raw
    except TaskError:
        raise
    except Exception:
        raise TaskError('HTTP 请求失败或超时（详情已脱敏）') from None


def api(url, method='GET', headers=None, payload=None):
    hdr = dict(headers or {})
    data = None
    if payload is not None:
        hdr['Content-Type'] = 'application/json'
        data = json.dumps(payload).encode()
    status, _, raw = http(url, method, hdr, data)
    try:
        result = json.loads(raw)
    except Exception:
        raise TaskError('接口返回无效 JSON') from None
    if not 200 <= status < 300 or isinstance(result, dict) and 'error' in result:
        raise TaskError('接口未确认业务成功')
    return result


def parse_accounts():
    raw = os.environ.get('SCREEN_ACCOUNTS', '')
    if raw.strip():
        return [line for line in raw.splitlines() if line.strip()]
    # Legacy values are kept as one account, not split on credential content.
    if os.environ.get('SHEET_ID', '').strip():
        return [None]
    raise TaskError('缺少 SCREEN_ACCOUNTS；兼容单账号可使用 SHEET_ID 配套密钥')


def config(line, dry):
    try:
        item = json.loads(line) if line is not None else {}
        if not isinstance(item, dict):
            raise ValueError()
        def value(key, env, default):
            return item.get(key, os.environ.get(env, default))
        sheet = value('sheet_id', 'SHEET_ID', '')
        if not isinstance(sheet, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', sheet):
            raise TaskError('sheet_id 缺失或格式错误')
        info = item.get('service_account')
        if info is None and os.environ.get('GSA_KEY_JSON', '').strip():
            info = json.loads(os.environ['GSA_KEY_JSON'])
        if info is None and os.environ.get('GSA_KEY_PATH'):
            if dry:
                info = {'dry_run_placeholder': True}
            else:
                with open(os.path.expanduser(os.environ['GSA_KEY_PATH']), encoding='utf-8') as stream:
                    info = json.load(stream)
        if not isinstance(info, dict) or not info:
            raise TaskError('缺少 service_account 密钥对象')
        if not dry and (not info.get('client_email') or not info.get('private_key')):
            raise TaskError('服务账号缺少 client_email 或 private_key')
        # Prevent an untrusted token_uri from receiving a signed assertion.
        if info.get('token_uri', 'https://oauth2.googleapis.com/token') != 'https://oauth2.googleapis.com/token':
            raise TaskError('服务账号 token_uri 必须使用 Google 官方地址')
        server = value('aw_server', 'AW_SERVER', 'http://localhost:5600').rstrip('/')
        parts = urlsplit(server)
        if parts.scheme not in {'http', 'https'} or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
            raise TaskError('AW_SERVER 必须是无凭据、无查询参数的 HTTP 服务地址')
        tz = ZoneInfo(value('timezone', 'TIMEZONE', 'America/New_York'))
        threshold = int(value('break_min_seconds', 'BREAK_MIN_SECONDS', '300'))
        if threshold <= 0:
            raise TaskError('BREAK_MIN_SECONDS 必须为正整数')
        tab = value('screen_time_tab', 'SCREEN_TIME_TAB', 'screen_time')
        laptop = value('laptop_bucket', 'LAPTOP_BUCKET', '') or f'aw-watcher-afk_{socket.gethostname()}'
        phone = value('phone_bucket', 'PHONE_BUCKET', '') or None
        if not isinstance(tab, str) or not tab.strip() or not isinstance(laptop, str) or (phone is not None and not isinstance(phone, str)):
            raise TaskError('工作表或数据桶配置格式错误')
        return dict(sheet=sheet, info=info, server=server, tz=tz, threshold=threshold, tab=tab, laptop=laptop, phone=phone)
    except TaskError:
        raise
    except Exception:
        raise TaskError('账号 JSON、密钥、时区或数值配置无效（详情已脱敏）') from None


def bounds(date, tz):
    start = datetime.strptime(date, '%Y-%m-%d').replace(tzinfo=tz)
    return start.astimezone(timezone.utc), (start + timedelta(days=1)).astimezone(timezone.utc)


def validate_events(events, phone=False):
    if not isinstance(events, list):
        raise TaskError('事件响应不是列表')
    try:
        for event in events:
            duration = event['duration']
            if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration < 0:
                raise ValueError()
            stamp = datetime.fromisoformat(event['timestamp'].replace('Z', '+00:00'))
            if stamp.tzinfo is None:
                raise ValueError()
            if not phone and event['data'].get('status') not in {'afk', 'not-afk'}:
                raise ValueError()
    except Exception:
        raise TaskError('事件字段、时间戳或时长无效') from None
    return sorted(events, key=lambda e: datetime.fromisoformat(e['timestamp'].replace('Z', '+00:00')))


def metrics(events, threshold, phone=False):
    events = validate_events(events, phone)
    if not events:
        return {}
    active = 0
    breaks = 0
    longest = current = 0
    previous_end = None
    for event in events:
        duration = event['duration']
        if phone:
            start = datetime.fromisoformat(event['timestamp'].replace('Z', '+00:00'))
            if previous_end is not None and (start - previous_end).total_seconds() >= threshold:
                breaks += 1
                current = 0
            current += duration
            active += duration
            longest = max(longest, current)
            previous_end = start + timedelta(seconds=duration)
        elif event['data']['status'] == 'not-afk':
            active += duration
            current += duration
            longest = max(longest, current)
        elif duration >= threshold:
            breaks += 1
            current = 0
    keys = PHONE if phone else LAPTOP
    return dict(zip(keys, (round(active / 3600, 2), breaks, int(longest // 60))))


def fetch(cfg, bucket, date):
    start, end = bounds(date, cfg['tz'])
    query = urlencode({'start': start.isoformat().replace('+00:00', 'Z'), 'end': end.isoformat().replace('+00:00', 'Z'), 'limit': -1})
    return api(f"{cfg['server']}/api/0/buckets/{quote(bucket, safe='')}/events?{query}")


def token(info):
    try:
        from google.oauth2.service_account import Credentials
        from google.auth.transport import Request as AuthRequest, Response
        class AuthResponse(Response):
            def __init__(self, status, headers, data):
                self._status, self._headers, self._data = status, headers, data
            @property
            def status(self): return self._status
            @property
            def headers(self): return self._headers
            @property
            def data(self): return self._data
        class Transport(AuthRequest):
            def __call__(self, url, method='GET', body=None, headers=None, timeout=None, **kwargs):
                if url != 'https://oauth2.googleapis.com/token':
                    raise TaskError('拒绝非官方认证地址')
                return AuthResponse(*http(url, method, headers, body))
        info = dict(info, token_uri='https://oauth2.googleapis.com/token')
        credentials = Credentials.from_service_account_info(info, scopes=['https://www.googleapis.com/auth/spreadsheets'])
        credentials.refresh(Transport())
        if not credentials.token:
            raise TaskError('未获取有效认证令牌')
        return credentials.token
    except Exception:
        raise TaskError('Google 服务账号认证失败或缺少 google-auth 依赖（详情已脱敏）') from None


def column(number):
    label = ''
    while number:
        number, rest = divmod(number - 1, 26)
        label = chr(65 + rest) + label
    return label


def plan(rows, date, fields):
    if not rows or not isinstance(rows[0], list):
        raise TaskError('工作表缺少表头')
    headers = rows[0]
    required = ['local_date', *fields]
    if any(headers.count(key) != 1 for key in required):
        raise TaskError('工作表必需表头缺失或重复，拒绝静默丢弃指标')
    date_index = headers.index('local_date')
    matches = [i for i, row in enumerate(rows[1:], 2) if len(row) > date_index and str(row[date_index]).lstrip("'") == date]
    if len(matches) > 1:
        raise TaskError('工作表存在重复日期，拒绝不明确更新')
    if matches:
        return 'update', [{'range': f'{column(headers.index(key)+1)}{matches[0]}', 'values': [[val]]} for key, val in fields.items()]
    row = [''] * len(headers)
    row[date_index] = date
    for key, val in fields.items():
        row[headers.index(key)] = val
    return 'append', row


def write_sheet(cfg, date, fields):
    headers = {'Authorization': 'Bearer ' + token(cfg['info'])}
    root = f"https://sheets.googleapis.com/v4/spreadsheets/{cfg['sheet']}"
    tab = "'" + cfg['tab'].replace("'", "''") + "'"
    data = api(root + '/values/' + quote(tab, safe=''), headers=headers)
    if not isinstance(data, dict) or not isinstance(data.get('values'), list):
        raise TaskError('Google 表格读取结果无效')
    action, values = plan(data['values'], date, fields)
    if action == 'update':
        for update in values:
            update['range'] = tab + '!' + update['range']
        result = api(root + '/values:batchUpdate', 'POST', headers, {'valueInputOption': 'RAW', 'data': values})
        if result.get('totalUpdatedCells') != len(fields):
            raise TaskError('Google 表格未确认全部单元格更新')
    else:
        url = root + '/values/' + quote(tab + '!A1', safe='') + ':append?valueInputOption=RAW&insertDataOption=INSERT_ROWS'
        result = api(url, 'POST', headers, {'values': [values]})
        if result.get('updates', {}).get('updatedRows') != 1 or result.get('updates', {}).get('updatedCells', 0) < len(fields) + 1:
            raise TaskError('Google 表格未确认新增行')
    return action


def notification(body, dry):
    switch = os.environ.get('QINGLONG_NOTIFY', 'auto').lower().strip()
    if switch in FALSE:
        return '已关闭'
    selectors = re.split(r'[,;\s]+', os.environ.get('QINGLONG_NOTIFY_SCRIPTS', '').strip())
    identities = [CATALOG, Path(__file__).name, 'screen_logger.py', 'scripts/screen_logger.py']
    if switch not in TRUE and not any(fnmatch.fnmatchcase(name, pattern) for name in identities for pattern in selectors if pattern):
        return '未选中'
    if dry:
        return '预演：已生成脱敏摘要，未投递'
    # Execute notification integration in a subprocess so hangs and errors cannot
    # alter the business result, and suppress untrusted notifier output.
    python_code = '''import importlib.util,sys\np=sys.argv[1]\nif p:\n s=importlib.util.spec_from_file_location("notify",p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)\nelse:\n import notify as m\nm.send(sys.argv[2],sys.argv[3])'''
    candidates = [['python', '']]
    directories = [os.environ.get('QINGLONG_NOTIFY_DIR', ''), '/ql/data/scripts', '/ql/scripts']
    for directory in directories:
        if directory:
            for filename in ('notify.py', 'sendNotify.js'):
                path = Path(directory) / filename
                if path.is_file():
                    candidates.append(['python' if filename.endswith('.py') else 'node', str(path)])
    for kind, path in candidates:
        cmd = [sys.executable, '-c', python_code, path, TITLE, body] if kind == 'python' else ['node', '-e', 'Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>process.exit(1))', path, TITLE, body]
        try:
            result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, check=False)
            if result.returncode == 0:
                return '已投递'
        except Exception:
            pass
    return '不可用或失败（保留业务退出码）'


def run():
    started = time.monotonic()
    dry = os.environ.get('SCREEN_DRY_RUN', '').lower().strip() in TRUE
    log(f'=== {TITLE} ===')
    log(f'开始时间：{datetime.now().astimezone().isoformat(timespec="seconds")}；模式：{"断网预演" if dry else "正式执行"}')
    results = []
    configuration_error = False
    try:
        lines = parse_accounts()
    except TaskError as error:
        lines = []
        configuration_error = True
        log(f'❌ 配置错误：{error}')
    log(f'账号总数：{len(lines)}')
    for number, line in enumerate(lines, 1):
        begin = time.monotonic()
        counters = dict(total=0, success=0, alreadyComplete=0, skipped=0, failed=0)
        failed = False
        def stage(index, title, operation):
            nonlocal failed
            tick = time.monotonic()
            counters['total'] += 1
            log(f'账号 {number} · 阶段 {index} {title} 开始')
            try:
                value = operation()
                counters['success'] += 1
                log(f'✅ 账号 {number} · 阶段 {index} {title} 完成，耗时 {time.monotonic()-tick:.2f} 秒')
                return True, value
            except Exception as error:
                failed = True
                counters['failed'] += 1
                message = str(error) if isinstance(error, TaskError) else '处理失败（详情已脱敏）'
                log(f'❌ 账号 {number} · 阶段 {index} {title}：{message}，耗时 {time.monotonic()-tick:.2f} 秒')
                return False, None
        ok, cfg = stage(1, '校验配置', lambda: config(line, dry))
        if ok:
            date = datetime.now(cfg['tz']).strftime('%Y-%m-%d')
            fields = {}
            fixture = [{'timestamp': '2026-01-01T00:00:00Z', 'duration': 3600, 'data': {'status': 'not-afk'}}]
            ok_laptop, laptop = stage(2, '电脑事件及统计', lambda: metrics(fixture if dry else fetch(cfg, cfg['laptop'], date), cfg['threshold']))
            if ok_laptop:
                fields.update(laptop)
            ok_phone = True
            if cfg['phone']:
                ok_phone, phone = stage(3, '手机事件及统计', lambda: metrics(fixture if dry else fetch(cfg, cfg['phone'], date), cfg['threshold'], True))
                if ok_phone:
                    fields.update(phone)
            else:
                counters['total'] += 1
                counters['skipped'] += 1
                log(f'⏭️ 账号 {number} · 阶段 3 手机统计未配置，跳过；耗时 0.00 秒')
            # As upstream, preserve available laptop data when optional phone fails.
            # Never write phone-only values after required laptop fetch failure.
            if ok_laptop and fields:
                if dry:
                    def preview():
                        bounds(date, cfg['tz'])
                        plan([['local_date', *fields]], date, fields)
                        plan([['local_date', *fields], [date]], date, fields)
                    stage(4, '本地新增及更新计划校验（不写表）', preview)
                else:
                    written, _ = stage(4, '更新 Google 表格并核验响应', lambda: write_sheet(cfg, date, fields))
                # Keep upstream metric output format without exposing config.
                if dry or written:
                    _ql_log_print(f'[{date}] {"dry-run" if dry else "wrote"}: ' + ', '.join(f'{k}={v}' for k, v in sorted(fields.items())))
            else:
                counters['total'] += 1
                counters['skipped'] += 1
                log(f'⏭️ 账号 {number} · 阶段 4 无事件或电脑读取失败，未写表；耗时 0.00 秒')
        else:
            configuration_error = True
        counters.update(account=number, status='failure' if failed else ('dry-run' if dry else 'success'), elapsed=round(time.monotonic()-begin, 2))
        results.append(counters)
        log(f'账号 {number} 统计：总任务 {counters["total"]}，成功 {counters["success"]}，已完成 {counters["alreadyComplete"]}，跳过 {counters["skipped"]}，失败 {counters["failed"]}，耗时 {counters["elapsed"]} 秒')
    failures = sum(item['status'] == 'failure' for item in results)
    successes = len(results) - failures
    code = 1 if failures or configuration_error else 0
    status = 'configuration-error' if configuration_error else ('partial-failure' if failures and successes else 'failure' if failures else 'dry-run' if dry else 'success')
    body = f'账号总数 {len(results)}，成功 {successes}，失败 {failures}；状态 {status}。' + ('预演未认证、未访问网络、未写表。' if dry else '')
    _ql_run_footer, _ = random_text(dry_run=dry or configuration_error, timeout=3.0)
    try:
        notified = notification((body + "\n" + _ql_run_footer), dry)
    except Exception:
        notified = '通知失败（保留业务退出码）'
    log('----------------------------------------')
    log(body)
    totals = {key: sum(item[key] for item in results) for key in ('total', 'success', 'alreadyComplete', 'skipped', 'failed')}
    log('子任务统计：' + json.dumps(totals, ensure_ascii=False))
    finished = datetime.now().astimezone().isoformat(timespec='seconds')
    elapsed = round(time.monotonic()-started, 2)
    log(f'完成时间：{finished}；总耗时 {elapsed} 秒；通知：{notified}；最终状态：{status}')
    _ql_log_print('TASK_SUMMARY=' + json.dumps(dict(status=status, mode='dry-run' if dry else 'live', accounts=len(results), success=successes, failed=failures, configurationError=configuration_error, tasks=totals, results=results, notification=notified, finishedAt=finished, elapsed=elapsed, exitCode=code), ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return code


if __name__ == '__main__':
    sys.exit(run())
