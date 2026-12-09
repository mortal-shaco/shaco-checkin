# -*- coding: utf-8 -*-
# name: 塔斯汀每日签到
# cron: 4 11 * * *
# publish-path: scripts/tastin_checkin.py
# qinglong-notification-tasks: 参数校验,凭据验证及积分查询,会员详情及手机号获取,活动发现,活动状态查询,每日签到,签到后积分查询
# SPDX-License-Identifier: MIT
"""塔斯汀小程序每日签到，Python 3.9+，仅标准库。
来源：syx-love-you/tastin-checkin / tastin_checkin.py，MIT。
原始功能说明：塔斯汀小程序每日自动签到（本地版，仅用 Python 标准库）。

参数获取：在本人微信塔斯汀小程序登录后，用自行授权的 HTTPS 调试工具查看
sss-web.tastientech.com 请求头 user-token。memberPhone 可从
/api/sign/member/signV2/sign 请求体取得，也可留空由会员详情接口获取。
TASTIN_ACCOUNTS 每个非空行一个账号：user-token 或 user-token|memberPhone。
只在第一个 | 分隔，后续内容属于 memberPhone。不得使用 & 或 @ 分隔账号。
可选 TASTIN_SHOP_ID=28416、TASTIN_VERSION=3.78.0、TASTIN_ACTIVITY_ID=74，
TASTIN_STATUS=1 只读查询；默认每天签到，建议北京时间 11:04。
TASTIN_DRY_RUN=1 完全离线预演（包括通知，不导入通知模块）。
支持旧 --token、--phone、--shop-id、--status 参数和同目录 config.json 只读配置；
命令行 token 优先，其次 TASTIN_ACCOUNTS，再用旧单账号
TASTIN_USER_TOKEN 和 TASTIN_MEMBER_PHONE，最后只读 config.json。
沿用旧 09:40 配置时将命令迁移到本入口，只保留一条同账号定时。
QINGLONG_NOTIFY=auto/1/0 控制通知；auto 默认选择本任务，可用
QINGLONG_NOTIFY_SCRIPTS 按 catalog-id、文件名、scripts 相对路径或通配符替换。
通知目录可由 QINGLONG_NOTIFY_DIR 指定，通知不可用不改变业务退出码。

MIT License
Copyright (c) 2026 syx-love-you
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
import fnmatch as _ql_notify_fnmatch
import os as _ql_notify_os
import re as _ql_notify_re
_ql_notify_raw = _ql_notify_os.environ.get("QINGLONG_NOTIFY")
if _ql_notify_raw is None or str(_ql_notify_raw).strip().lower() in {"", "auto"}:
    _ql_notify_selection = _ql_notify_os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if _ql_notify_selection is None:
        _ql_notify_enabled = True
    else:
        _ql_notify_selectors = [item.lower() for item in _ql_notify_re.split(r"[,;\s]+", _ql_notify_selection.strip()) if item]
        _ql_notify_identities = ('e95a788a158b7b85', 'scripts/tastin_checkin.py', 'tastin_checkin.py', 'tastin_checkin', 'b2b2643c2ae50051', 'scripts/tastin_sign.py', 'tastin_sign.py', 'tastin_sign', '82616d06df4e5f53', 'scripts/tsthb_checkin.py', 'tsthb_checkin.py', 'tsthb_checkin')
        _ql_notify_enabled = any(
            _ql_notify_fnmatch.fnmatch(identity, selector)
            for selector in _ql_notify_selectors
            for identity in _ql_notify_identities
        )
    _ql_notify_os.environ["QINGLONG_NOTIFY"] = "1" if _ql_notify_enabled else "0"
# qinglong-notification-policy: end

import argparse
import contextlib
import fnmatch
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import re
import random
import smtplib
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request


_QL_LOG_TITLE = '塔斯汀每日签到'
_QL_LOG_MODE_VARS = ('TASTIN_DRY_RUN',)
_QL_LOG_SCHEMA = (('subtasks', 'steps'), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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


BASE_URL = "https://sss-web.tastientech.com"
CONFIG_PATH = Path(__file__).resolve().with_name("config.json")
CATALOG_ID = "e95a788a158b7b85"
TITLE = "塔斯汀每日签到"
TRUE = {"1", "true", "yes", "on"}
FALSE = {"0", "false", "no", "off"}
SECRETS = []
POINT_PATH = "/api/wx/point/myPoint"
MEMBER_PATH = "/api/intelligence/member/getMemberDetail/sign"
BANNER_PATH = "/api/minic/shop/intelligence/banner/c/list/sign"
DETAIL_PATH = "/api/sign/member/signInfoV2"
SIGN_PATH = "/api/sign/member/signV2/sign"
LEGACY_MEMBER_PATH = "/api/intelligence/member/getMemberDetail"
LEGACY_BANNER_PATH = "/api/minic/shop/intelligence/banner/c/list"
LEGACY_SIGN_PATH = "/api/sign/member/signV2"
READ_ROUTES = {("POST", POINT_PATH), ("GET", MEMBER_PATH), ("POST", BANNER_PATH), ("POST", DETAIL_PATH)}
LEGACY_ROUTES = {("GET", LEGACY_MEMBER_PATH), ("POST", LEGACY_BANNER_PATH), ("POST", LEGACY_SIGN_PATH)}
STEP_NAMES = ("参数校验", "凭据验证及积分查询", "会员详情及手机号获取", "活动发现", "活动状态查询", "每日签到", "签到后积分查询")
STEP_LABELS = {"success": "✅ 成功", "alreadyComplete": "☑️ 已完成", "skipped": "⏭️ 跳过", "failed": "❌ 失败"}
SAFE_ENV_DROP = {
    "TASTIN_ACCOUNTS", "TASTIN_USER_TOKEN", "TASTIN_MEMBER_PHONE", "TASTIN_PROXY",
    "SMTP_PASS", "SMTP_USER", "SMTP_TO", "tsthbck",
}
ALREADY_MESSAGE = re.compile(r"(?:(?:今[天日])?(?:您)?(?:已经|已)(?:签到|签过(?:到)?)(?:了)?)[。！.!]?$")
ACCESS_MESSAGE = re.compile(
    r"验证码|安全验证|风险|风控|登录失效|登录过期|请(?:先|重新)登录|凭据.{0,8}(?:无效|过期)|"
    r"(?:token|session).{0,12}(?:失效|过期|invalid|expir)|"
    r"频繁|限流|captcha|too many requests|unauthori[sz]ed|forbidden",
    re.IGNORECASE,
)


def enabled(name):
    return os.getenv(name, "").strip().lower() in TRUE


def now():
    return datetime.now(timezone(timedelta(hours=8)))


def safe(value):
    text = str(value)
    for secret in sorted(set(SECRETS), key=len, reverse=True):
        if secret:
            text = text.replace(secret, "[凭据已隐藏]")
    text = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", text)
    return " ".join(text.split())[:400]


def log(text):
    _ql_log_print(f"[{now():%H:%M:%S}] {safe(text)}", flush=True)


class TaskError(Exception):
    pass


class AuthUnavailable(TaskError):
    pass


class AccessRestricted(TaskError):
    pass


class UnknownActivity(TaskError):
    pass


def proxy_settings():
    raw = os.getenv("TASTIN_PROXY", "").strip()
    if not raw:
        return {}
    SECRETS.append(raw)
    try:
        proxy = urllib.parse.urlsplit(raw)
        valid = (
            proxy.scheme in {"http", "https"} and proxy.hostname
            and (proxy.port is None or 1 <= proxy.port <= 65535)
            and proxy.path in {"", "/"} and not proxy.query and not proxy.fragment
            and not re.search(r"[\x00-\x20\x7f]", raw)
        )
    except ValueError:
        valid = False
    if not valid:
        raise TaskError("TASTIN_PROXY 须为明确配置的 HTTP 或 HTTPS 代理地址")
    return {"https": raw}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise AccessRestricted("接口要求跳转，请在本人官方小程序核对")


def build_headers(cfg: dict) -> dict:
    if cfg.get("legacy"):
        return {"Content-Type": "application/json", "user-token": cfg["token"], "version": "1.46.8", "channel": "1"}
    return {
        "Content-Type": "application/json",
        "user-token": cfg["token"],
        "gray-shop-id": str(cfg.get("shop_id", "28416")),
        "channel": "1",
        "version": str(cfg.get("version", "3.78.0")),
        "xweb_xhr": "1",
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36 "
            "MicroMessenger/7.0.20.1781(0x6700143B) NetType/WIFI "
            "MiniProgramEnv/Windows WindowsWechat/WMPF "
            "WindowsWechat(0x63090a13) UnifiedPCWindowsWechat(0xf2541b36) XWEB/20089"
        ),
        "Referer": "https://servicewechat.com/wx557473f23153a429/537/page-frame.html",
    }



def check_access(result):
    code = str(result.get("code", ""))
    if code in {"403", "418", "429", "451"}:
        raise AccessRestricted("官方限制请求，等待限制解除后再处理")
    messages = [result.get(key) for key in ("msg", "message", "error")]
    nested = result.get("result")
    if isinstance(nested, dict):
        nested_code = str(nested.get("code", ""))
        if nested.get("requiresVerification") is True or nested_code in {"403", "418", "429", "451"}:
            raise AccessRestricted("官方要求验证或限制请求，请在本人官方小程序核对")
        messages.extend(nested.get(key) for key in ("msg", "message", "error"))
    if result.get("requiresVerification") is True:
        raise AccessRestricted("官方要求验证，请在本人官方小程序核对")
    if any(isinstance(value, str) and ACCESS_MESSAGE.search(value) for value in messages):
        if any(isinstance(value, str) and re.search(r"验证|验证码|风险|风控|频繁|限流|captcha|too many|forbidden", value, re.I)
               for value in messages):
            raise AccessRestricted("官方限制请求，请通过官方客户端处理后再运行")
        raise AuthUnavailable("官方未确认授权，请通过官方客户端核对")
    if code == "401" or (isinstance(nested, dict) and nested_code == "401"):
        raise AuthUnavailable("官方拒绝当前凭据，请通过官方客户端更新")


def request(cfg, method, path, body=None):
    if enabled("TASTIN_DRY_RUN"):
        raise TaskError("离线预演禁止 HTTP 请求")
    allowed = LEGACY_ROUTES if cfg.get("legacy") else READ_ROUTES | {("POST", SIGN_PATH)}
    if (method, path) not in allowed:
        raise TaskError("请求路径不在已核验的塔斯汀 HTTPS 范围")
    req = urllib.request.Request(
        BASE_URL + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers=build_headers(cfg), method=method,
    )
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler(cfg.get("proxy", {})), NoRedirect())
        with opener.open(req, timeout=20) as resp:
            raw = resp.read(1048577)
        if len(raw) > 1048576:
            raise TaskError("响应过大")
        if raw.lstrip().startswith(b"<"):
            raise AccessRestricted("官方接口返回网页，请在本人官方小程序完成验证")
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise TaskError("响应结构异常")
        check_access(result)
        return result
    except urllib.error.HTTPError as exc:
        code = exc.code
        exc.close()
        if code == 401:
            raise AuthUnavailable("官方拒绝当前凭据，请通过官方客户端更新") from None
        if code in {403, 418, 429, 451, 503}:
            raise AccessRestricted("官方限制请求，停止后续任务") from None
        raise TaskError(f"HTTP 错误 {code}，未展示响应内容") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise TaskError("网络请求失败或超时") from None
    except (ValueError, UnicodeError):
        raise TaskError("响应不是有效 JSON") from None


def checked(res):
    check_access(res)
    if type(res.get("code")) is not int or res["code"] != 200 or res.get("success") is False or res.get("error"):
        raise TaskError("业务接口未确认成功，请核对凭据、活动及网络")
    return res.get("result")


def identity(result):
    if isinstance(result, dict):
        for key in ("nickName", "nickname", "userName", "username", "displayName"):
            name = result.get(key)
            if isinstance(name, str) and name.strip() and name.strip()[0].isalpha():
                log(f"👤 本人会员昵称：{name.strip()[0]}***")
                break


def points(cfg):
    result = checked(request(cfg, "POST", POINT_PATH, {}))
    if not isinstance(result, dict) or not isinstance(result.get("point"), (int, float, str)):
        raise TaskError("积分响应字段缺失")
    identity(result)
    log(f"当前积分：{result['point']}")


def member(cfg, *, required=True):
    try:
        result = checked(request(cfg, "GET", LEGACY_MEMBER_PATH if cfg.get("legacy") else MEMBER_PATH))
    except (AccessRestricted, AuthUnavailable):
        raise
    except TaskError:
        if cfg.get("phone") or not required:
            log("⚠️ 会员详情不可用，本轮继续使用已有参数")
            return
        raise TaskError("未获取本账号会员详情，请为此账号提供本人 memberPhone") from None
    if not isinstance(result, dict):
        raise TaskError("会员详情字段缺失")
    identity(result)
    issued = [result.get(field) for field in ("phone", "phoneEncrypted")]
    issued = [value for value in issued if isinstance(value, str) and value and not re.search(r"[\x00-\x1f\x7f]", value)]
    SECRETS.extend(issued)
    if cfg.get("phone") and issued and cfg["phone"] not in issued:
        raise TaskError("配置的 memberPhone 与本人会员资料不一致")
    if not cfg.get("phone") and issued:
        cfg["phone"] = issued[0]
        log("已自动取得本人 memberPhone（不显示内容）")
    if not cfg.get("phone"):
        if required:
            raise TaskError("缺少本账号的 memberPhone，已停止签到准备")
        return
    public_uid = result.get("publicUid") or result.get("uid") or result.get("memberId")
    cfg["official_identity"] = {
        ("phone", value) for value in issued if re.fullmatch(r"[0-9A-Za-z+/=_-]{8,128}", value)
    }
    if re.fullmatch(r"[1-9][0-9]{3,19}", str(public_uid)):
        cfg["official_identity"].add(("uid", str(public_uid)))


def activity_info(cfg, aid):
    if type(aid) is not int or aid <= 0:
        raise UnknownActivity("活动编号不明确")
    response = request(cfg, "POST", DETAIL_PATH, {"activityId": aid})
    check_access(response)
    result = response.get("result")
    if type(response.get("code")) is not int or response["code"] != 200 or response.get("success") is False or response.get("error"):
        raise UnknownActivity("官方未确认此签到活动")
    if not isinstance(result, dict) or not isinstance(result.get("activityInfo"), dict):
        raise UnknownActivity("活动响应字段缺失")
    info = result["activityInfo"]
    returned_id = info.get("activityId")
    if returned_id is not None and str(returned_id) != str(aid):
        raise UnknownActivity("返回的活动编号与查询不一致")
    return info


def activity_state(info, timestamp):
    switch = info.get("daySignOpen")
    opened = switch is True or (type(switch) is int and switch == 1)
    closed = switch is False or (type(switch) is int and switch == 0)
    if closed:
        return "closed"
    values = (info.get("startTime"), info.get("endTime"))
    if not all(type(value) in (int, float, str) and str(value).strip() for value in values):
        return "unknown"
    try:
        start, end = map(float, values)
    except ValueError:
        return "unknown"
    if not all(math.isfinite(value) for value in (start, end)) or not 0 < start <= end:
        return "unknown"
    if not start <= timestamp <= end:
        return "outside"
    return "open" if opened else "unknown"


def discover(cfg):
    def inspect(ids, stop_at_open=False):
        confirmed = []
        for aid in ids:
            try:
                info = activity_info(cfg, aid)
            except UnknownActivity:
                continue
            item = (aid, info, activity_state(info, int(time.time() * 1000)))
            if stop_at_open and item[2] == "open":
                return item
            confirmed.append(item)
        opened = [item for item in confirmed if item[2] == "open"]
        if len(opened) > 1:
            raise TaskError("存在多个同时开放的日签活动，无法确定填写目标")
        return opened[0] if opened else confirmed[0] if len(confirmed) == 1 else None

    body = {"shopId": cfg["shop_id"], "birthday": "", "gender": 0,
            "nickName": None, "phone": cfg.get("phone", "")}
    items = checked(request(cfg, "POST", BANNER_PATH, body))
    if not isinstance(items, list):
        raise TaskError("官方活动列表结构未获确认")
    ids = []
    for item in items:
        if not isinstance(item, dict) or item.get("jumpCode") != "SIGN":
            continue
        try:
            raw = item.get("jumpPara")
            detail = json.loads(raw) if isinstance(raw, str) else raw
            aid = int(detail["activityId"])
        except (ValueError, TypeError, KeyError, OverflowError):
            continue
        if aid > 0 and aid not in ids:
            ids.append(aid)
    if ids:
        return inspect(ids[:30])
    # 原配置的活动 ID 范围仅用于有限读取。没有明确开放状态时不提交。
    return inspect(range(cfg["activity_id"], cfg["activity_id"] + 30), stop_at_open=True)


def fmt_ms(value):
    try:
        return datetime.fromtimestamp(float(value) / 1000, now().tzinfo).strftime("%Y-%m-%d %H:%M")
    except (ValueError, TypeError, OverflowError, OSError):
        return "未知"


def status(activity):
    if activity is None:
        raise TaskError("未确认签到活动")
    aid, info, state = activity
    label = {"open": "当期开放", "closed": "明确关闭", "outside": "不在活动时间", "unknown": "状态未确认"}[state]
    log(f"活动 {aid}：{info.get('name', '未知')}；每日签到：{label}")
    log(f"活动时间：{fmt_ms(info.get('startTime'))} ~ {fmt_ms(info.get('endTime'))}")
    if state == "unknown":
        raise TaskError("官方活动开放状态未确认")


def sign(cfg, activity, seen_owners=None):
    if activity is None:
        raise TaskError("未确认签到活动，停止提交")
    aid, info, state = activity
    state = activity_state(info, int(time.time() * 1000))
    if state in {"closed", "outside"}:
        status((aid, info, state))
        return "skipped"
    if state != "open":
        raise TaskError("官方活动时间或签到开关未确认，停止提交")
    identities = cfg.get("official_identity", set())
    if seen_owners is not None:
        if not identities:
            raise TaskError("未确认本人会员标识，停止签到")
        if seen_owners.intersection(identities):
            log("本人官方账号已在本轮处理，跳过重复签到")
            return "skipped"
        seen_owners.update(identities)
    try:
        res = request(cfg, "POST", SIGN_PATH, {
            "activityId": aid, "memberName": "", "memberPhone": cfg["phone"],
        })
        check_access(res)
        msg = res.get("msg", "")
        if (isinstance(msg, str) and ALREADY_MESSAGE.fullmatch(msg.strip())
                and not res.get("error") and str(res.get("code")) not in {"401", "403", "418", "429", "451"}):
            log("☑️ 今天已签到")
            return "alreadyComplete"
        result = checked(res)
        if (
            not isinstance(result, dict) or result.get("success") is False or result.get("error")
            or not (type(result.get("continuousNum")) in (int, float) or isinstance(result.get("rewardInfoList"), list))
        ):
            raise TaskError("签到响应缺少明确的成功结果")
        log(f"✅ 签到成功；连续签到 {result.get('continuousNum', '未知')} 天")
        for reward in result.get("rewardInfoList") or []:
            if not isinstance(reward, dict):
                continue
            log(f"奖励：{reward.get('rewardName', '未知')}")
            for coupon in reward.get("couponInfo") or []:
                if isinstance(coupon, dict):
                    log(f"优惠券：{coupon.get('name', '未知')}；{coupon.get('couponContent', '')}；{coupon.get('couponTime', '')}")
            if type(reward.get("point")) in (int, float) and reward["point"] > 0:
                log(f"奖励积分：+{reward['point']}")
        return "success"
    except (AuthUnavailable, AccessRestricted):
        raise
    except TaskError as exc:
        raise TaskError(f"{exc}；本轮不会再次提交") from None


def legacy_activity(cfg):
    received = checked(request(cfg, "POST", LEGACY_BANNER_PATH, {
        "shopId": "", "birthday": "", "gender": 0, "nickName": None, "phone": "",
    }))
    if not isinstance(received, list):
        raise TaskError("旧活动列表格式未确认")
    choices = {True: {}, False: {}}
    for entry in received:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("bannerName", "")).strip()
        daily = "每日签到" in name
        if not daily and name not in {"签到", "签到有礼"}:
            continue
        try:
            detail = entry.get("jumpPara")
            detail = json.loads(detail) if isinstance(detail, str) else detail
            activity = detail["activityId"]
            if type(activity) is bool or not re.fullmatch(r"[1-9]\d{0,15}", str(activity)):
                continue
            choices[daily].setdefault(str(activity), activity)
        except (ValueError, KeyError, TypeError, RecursionError):
            continue
    selected = choices[True] or choices[False]
    if len(selected) != 1:
        raise TaskError("旧活动列表未确认唯一签到活动")
    activity = next(iter(selected.values()))
    log(f"已从旧活动列表确认签到入口 {activity}")
    return activity


def legacy_sign(cfg, activity, seen_owners):
    if not activity:
        raise TaskError("未确认旧签到活动")
    identities = cfg.get("official_identity", set())
    if not identities:
        raise TaskError("未确认本人会员标识，停止签到")
    if seen_owners.intersection(identities):
        log("本人官方账号已在本轮处理，跳过重复签到")
        return "skipped"
    seen_owners.update(identities)
    response = request(cfg, "POST", LEGACY_SIGN_PATH, {
        "activityId": activity, "memberName": "", "memberPhone": cfg["phone"],
    })
    check_access(response)
    msg = response.get("msg", "")
    if isinstance(msg, str) and ALREADY_MESSAGE.fullmatch(msg.strip()) and not response.get("error"):
        return "alreadyComplete"
    result = checked(response)
    if msg not in ("签到成功", "签到成功！", "签到成功。") and (
        not isinstance(result, dict) or result.get("success") is False or result.get("error")
        or not (type(result.get("continuousNum")) is int or isinstance(result.get("rewardInfoList"), list))
    ):
        raise TaskError("旧接口回执未明确确认签到成功")
    if isinstance(result, dict):
        rewards = result.get("rewardInfoList")
        if isinstance(rewards, list):
            for reward in rewards:
                if isinstance(reward, dict):
                    log(f"奖励：{reward.get('rewardName') or reward.get('point') or '已发放'}")
    return "success"


def accounts(args):
    defaults = {"shop_id": os.getenv("TASTIN_SHOP_ID", "28416"),
                "version": os.getenv("TASTIN_VERSION", "3.78.0"),
                "activity_id": os.getenv("TASTIN_ACTIVITY_ID", "74")}
    mode = os.getenv("TASTIN_ACCOUNT_SOURCE", "all").strip().lower()
    if mode not in {"all", "current", "legacy"}:
        raise TaskError("账号来源须为 all、current 或 legacy")
    protocol = os.getenv("TASTIN_PROTOCOL", "current").strip().lower()
    if protocol not in {"current", "legacy"}:
        raise TaskError("签到接口须为 current 或 legacy")
    rows = []
    if args.token:
        rows = [{"token": args.token, "phone": args.phone or "", "legacy": protocol == "legacy"}]
    else:
        if mode != "legacy":
            for line in os.getenv("TASTIN_ACCOUNTS", "").splitlines():
                if line.strip():
                    token, _, phone = line.strip().partition("|")
                    rows.append({"token": token.strip(), "phone": phone, "legacy": protocol == "legacy"})
            if os.getenv("TASTIN_USER_TOKEN", "").strip():
                rows.append({"token": os.environ["TASTIN_USER_TOKEN"], "phone": os.getenv("TASTIN_MEMBER_PHONE", ""),
                             "legacy": protocol == "legacy"})
        if mode != "current":
            rows.extend({"token": line, "legacy": True} for line in os.getenv("tsthbck", "").splitlines() if line.strip())
        if not rows and mode != "legacy" and CONFIG_PATH.exists():
            try:
                row = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                if not isinstance(row, dict):
                    raise ValueError()
                rows = [{**row, "legacy": protocol == "legacy"}]
            except (OSError, ValueError):
                raise TaskError("旧 config.json 无法读取；建议改用 TASTIN_ACCOUNTS") from None
    if not rows:
        raise TaskError("缺少 TASTIN_ACCOUNTS 或旧单账号变量，请提供本人 user-token")
    if args.phone and len(rows) != 1:
        raise TaskError("--phone 只适用于一个账号，多个账号请各自在对应行配置")
    proxy = proxy_settings()
    output = []
    seen = {}
    for row in rows:
        cfg = {**defaults, **row, "proxy": proxy}
        if args.shop_id:
            cfg["shop_id"] = args.shop_id
        if args.phone:
            cfg["phone"] = args.phone
        cfg["token"] = str(cfg.get("token", "")).strip()
        raw_phone = cfg.get("phone")
        cfg["phone"] = str(raw_phone) if type(raw_phone) in (str, int) else ""
        SECRETS.extend([cfg["token"], cfg["phone"]])
        # 每个账号独立校验，不能使其他有效账号被配置错误阻断。
        try:
            cfg["shop_id"] = int(cfg["shop_id"])
            cfg["activity_id"] = int(cfg["activity_id"])
            if (not cfg["token"] or cfg["shop_id"] <= 0 or cfg["activity_id"] <= 0
                    or not re.fullmatch(r"[!-~]{1,8192}", cfg["token"])
                    or re.search(r"[\x00-\x1f\x7f]", cfg["phone"])
                    or any(ord(c) < 32 for c in str(cfg["version"]))):
                raise ValueError()
        except (TypeError, ValueError):
            cfg["invalid"] = True
        previous = seen.get(cfg["token"])
        if previous is not None:
            if previous["phone"] and cfg["phone"] and previous["phone"] != cfg["phone"]:
                previous["invalid"] = True
            elif not previous["phone"]:
                previous["phone"] = cfg["phone"]
            if cfg.get("invalid"):
                previous["invalid"] = True
            continue
        if cfg["token"]:
            seen[cfg["token"]] = cfg
        output.append(cfg)
    return output


def notification_selected():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    selected = True  # 本任务属于需通知的已列出账号任务。
    if selection is not None:
        p = Path(__file__).resolve().as_posix()
        aliases = [CATALOG_ID, Path(__file__).name, p, "tastin_checkin.py", "scripts/tastin_checkin.py",
                   "b2b2643c2ae50051", "tastin_sign.py", "scripts/tastin_sign.py", "tastin_sign",
                   "82616d06df4e5f53", "tsthb_checkin.py", "scripts/tsthb_checkin.py", "tsthb_checkin"]
        if "/scripts/" in p:
            aliases.append(p.split("/scripts/", 1)[1])
        selected = any(fnmatch.fnmatch(alias, pattern)
                       for pattern in re.split(r"[,;\s]+", selection.strip()) if pattern
                       for alias in aliases)
    return switch not in FALSE and (switch in TRUE or selected)


def notify(summary, dry):
    if not notification_selected():
        return "已关闭"
    if dry:
        log("通知阶段：离线预演，仅展示脱敏通知摘要，不加载通知组件")
        log(summary)
        return "离线模拟"
    body = summary
    # 隔离通知模块输出，禁止其调试日志影响单行汇总及泄漏通知配置。
    worker = '''import contextlib, importlib.util, io, sys
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    if sys.argv[1] == "import":
        import notify
    else:
        spec = importlib.util.spec_from_file_location("notify", sys.argv[1])
        notify = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(notify)
    notify.send(sys.argv[2], sys.argv[3])
'''
    paths = ["import"]
    dirs = [os.getenv("QINGLONG_NOTIFY_DIR"), "/ql/data/scripts", "/ql/scripts"]
    paths += [str(Path(d) / "notify.py") for d in dirs if d and (Path(d) / "notify.py").is_file()]
    for path in paths:
        try:
            result = subprocess.run([sys.executable, "-c", worker, path, TITLE, body],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30,
                                    env={k: v for k, v in os.environ.items() if k not in SAFE_ENV_DROP})
            if result.returncode == 0:
                return "已发送"
        except (OSError, subprocess.TimeoutExpired):
            pass
    for directory in dirs:
        if directory and (Path(directory) / "sendNotify.js").is_file():
            js = "Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>process.exit(1))"
            try:
                result = subprocess.run(["node", "-e", js, str(Path(directory) / "sendNotify.js"), TITLE, body],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30,
                                    env={k: v for k, v in os.environ.items() if k not in SAFE_ENV_DROP})
                if result.returncode == 0:
                    return "已发送"
            except (OSError, subprocess.TimeoutExpired):
                pass
    return "通知组件不可用或发送失败（保留业务退出码）"


def smtp_notify(summary, dry, auth_alert):
    if dry or not notification_selected() or not (auth_alert or enabled("SMTP_NOTIFY_SIGN")):
        return "未请求"
    host = os.getenv("SMTP_HOST", "").strip()
    if not host:
        return "未配置"
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASS", "")
    to = os.getenv("SMTP_TO", "").strip() or user
    recipients = [value for value in re.split(r"[,;\s]+", to) if value]
    port = os.getenv("SMTP_PORT", "465").strip() or "465"
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}", host)
            or not user or not password or not recipients or len(recipients) > 20
            or not re.fullmatch(r"\d{1,5}", port) or not 1 <= int(port) <= 65535
            or re.search(r"[\r\n]", user + password + to)):
        return "配置无效（保留业务退出码）"
    try:
        security = ssl.create_default_context()
        message = EmailMessage()
        message["From"] = user
        message["To"] = ", ".join(recipients)
        message["Subject"] = TITLE + ("凭据提醒" if auth_alert else "结果")
        message.set_content(("有账号认证失败，请在官方客户端核对。\n" if auth_alert else "") + summary)
        if int(port) == 465:
            with smtplib.SMTP_SSL(host, int(port), timeout=12, context=security) as mail:
                mail.login(user, password)
                mail.send_message(message)
        else:
            with smtplib.SMTP(host, int(port), timeout=12) as mail:
                mail.starttls(context=security)
                mail.login(user, password)
                mail.send_message(message)
        return "已发送"
    except (OSError, smtplib.SMTPException, ValueError):
        return "投递失败（保留业务退出码）"


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise TaskError("命令行参数错误，请使用 --help 查看参数说明")


def legacy_delay():
    raw = os.getenv("MAX_RANDOM_DELAY", "3600")
    try:
        delay_max = int(raw)
    except ValueError:
        raise TaskError("MAX_RANDOM_DELAY 必须为非负整数") from None
    if delay_max < 0:
        raise TaskError("MAX_RANDOM_DELAY 必须为非负整数")
    if os.getenv("RANDOM_SIGNIN", "true").strip().lower() != "true":
        return
    remaining = random.randint(0, delay_max)
    while remaining:
        log(f"🕐 旧入口随机等待 · 剩余 {remaining} 秒")
        interval = min(60, remaining)
        time.sleep(interval)
        remaining -= interval


def show_totals(counts):
    return [f"📋 总数 {counts['total']}", *(f"{label} {counts[key]}" for key, label in STEP_LABELS.items())]


def main():
    begin = time.monotonic()
    started_at = now()
    dry = enabled("TASTIN_DRY_RUN")
    summary = {"task": TITLE, "mode": "dry-run" if dry else "live", "accounts": 0,
               "success": 0, "alreadyComplete": 0, "failed": 0, "skippedAccounts": 0, "dryRunAccounts": 0,
               "results": [], "startedAt": started_at.isoformat(timespec="seconds")}
    log(f"🍔 {TITLE} · 开始时间 {started_at:%Y-%m-%d %H:%M:%S %z} · 运行模式 {summary['mode']}")
    config_error = False
    auth_alert = False
    restricted = False
    seen_owners = set()
    step_counts = {name: dict.fromkeys(("success", "already_complete", "skipped", "failed"), 0)
                   for name in STEP_NAMES}
    delay_checked = False
    delay_error = None
    try:
        ap = Parser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        ap.add_argument("--token", help="旧版单账号 user-token，仅使用、不保存")
        ap.add_argument("--phone", help="旧版 memberPhone，仅使用、不保存")
        ap.add_argument("--shop-id", help="门店 ID")
        ap.add_argument("--status", action="store_true", help="只读查询状态")
        args = ap.parse_args()
        rows = accounts(args)
        summary["accounts"] = len(rows)
        old_dry = enabled("TSTHB_DRY_RUN")
        if old_dry and all(cfg.get("legacy") for cfg in rows):
            dry = True
            summary["mode"] = "dry-run"
        log(f"账号数：{len(rows)} · 实际模式 {summary['mode']}")
        for index, cfg in enumerate(rows, 1):
            if restricted:
                summary["skippedAccounts"] += 1
                log(f"⏭️ 账号 {index}/{len(rows)}，官方限制访问，停止后续任务")
                continue
            started = time.monotonic()
            stats = {"account": index, "total": 0, "success": 0, "alreadyComplete": 0,
                     "skipped": 0, "failed": 0}
            legacy = cfg.get("legacy")
            account_dry = dry or (legacy and old_dry)
            readonly = args.status or enabled("TASTIN_STATUS")
            signing_state = "skipped"
            log(f"==== 账号 {index}/{len(rows)} 开始 · {'旧版' if legacy else '现版'} ====")
            if legacy and not readonly and not account_dry and not delay_checked:
                try:
                    legacy_delay()
                except TaskError as error:
                    delay_error = str(error)
                delay_checked = True
            aid = None
            steps = [("参数校验", lambda: None)]
            if not legacy:
                steps.append(("凭据验证及积分查询", lambda: points(cfg)))
            steps.extend((
                ("会员详情及手机号获取", lambda: member(cfg, required=not readonly)),
                ("活动发现", lambda: legacy_activity(cfg) if legacy else discover(cfg)),
            ))
            if readonly:
                steps.append(("活动状态查询", lambda: log(f"旧版活动编号 {aid}") if legacy else status(aid)))
            elif legacy:
                steps.append(("每日签到", lambda: legacy_sign(cfg, aid, seen_owners)))
            else:
                steps.extend((("每日签到", lambda: sign(cfg, aid, seen_owners)),
                              ("签到后积分查询", lambda: points(cfg))))
            for number, (name, action) in enumerate(steps, 1):
                stats["total"] += 1
                tick = time.monotonic()
                log(f"账号 {index} · 阶段 {number}/{len(steps)} {name} · 开始")
                key = "failed"
                try:
                    if legacy and not readonly and not account_dry and delay_error:
                        raise TaskError(delay_error)
                    if cfg.get("invalid"):
                        raise TaskError("账号参数无效，请核对 token、门店及活动 ID")
                    if account_dry:
                        key = "skipped"
                        log("⏭️ DRY_RUN_OK：已校验任务计划，不请求接口、不执行签到、不保存凭据")
                        stats["skipped"] += 1
                    else:
                        result = action()
                        if name == "活动发现":
                            aid = result
                        key = result if result in ("alreadyComplete", "skipped") else "success"
                        if name == "每日签到":
                            signing_state = key
                        stats[key] += 1
                        log({"alreadyComplete": "☑️ 已完成", "skipped": "⏭️ 按官方活动状态跳过", "success": "✅ 阶段完成"}[key])
                except TaskError as exc:
                    auth_alert = auth_alert or isinstance(exc, AuthUnavailable)
                    restricted = restricted or isinstance(exc, AccessRestricted)
                    stats["failed"] += 1
                    log(f"❌ {exc}")
                except Exception:
                    stats["failed"] += 1
                    log("❌ 响应处理异常（不展示原始数据）")
                step_counts[name]["already_complete" if key == "alreadyComplete" else key] += 1
                log(f"账号 {index} · 阶段 {number}/{len(steps)} {name} · 耗时 {time.monotonic() - tick:.2f} 秒")
                log(f"📊 账号 {index} · 进度 {number}/{len(steps)} ({100 * number / len(steps):.1f}%)")
                if stats["failed"]:
                    for skipped_name, _ in steps[number:]:
                        step_counts[skipped_name]["skipped"] += 1
                    stats["skipped"] += len(steps) - number
                    stats["total"] += len(steps) - number
                    break
            stats["seconds"] = round(time.monotonic() - started, 2)
            summary["results"].append(stats)
            outcome = ("failed" if stats["failed"] else "dryRunAccounts" if account_dry else
                       "success" if readonly or signing_state == "success" else
                       "alreadyComplete" if signing_state == "alreadyComplete" else "skippedAccounts")
            summary[outcome] += 1
            log(f"📊 账号 {index} 统计汇总")
            for line in show_totals(stats):
                log(line)
            log(f"==== 账号 {index} 结束 · 耗时 {stats['seconds']} 秒 ====")
    except TaskError as exc:
        config_error = True
        log(f"❌ 配置错误：{exc}")
        log(f"账号数：{summary['accounts']}")
    code = 1 if config_error or summary["failed"] else 0
    confirmed = summary["success"] or summary["alreadyComplete"]
    summary["status"] = ("configuration-error" if config_error else
                         "partial-failure" if summary["failed"] and confirmed else
                         "failure" if summary["failed"] else "dry-run" if dry else
                         "skipped" if not confirmed and summary["skippedAccounts"] else "success")
    summary["subtasks"] = {k: sum(r[k] for r in summary["results"])
                           for k in ("total", "success", "alreadyComplete", "skipped", "failed")}
    summary.update(steps=summary["subtasks"], configurationError=config_error, exitCode=code)
    log("----------------------------------------")
    summary["task_details"] = step_counts
    body = "\n".join([
        f"账号总数 {summary['accounts']}，通过 {summary['success']}，已完成 {summary['alreadyComplete']}，"
        f"预演 {summary['dryRunAccounts']}，跳过 {summary['skippedAccounts']}，失败 {summary['failed']}；状态 {summary['status']}",
        *show_totals(summary["subtasks"]),
        *(name + " · " + "，".join(
            f"{STEP_LABELS['alreadyComplete' if key == 'already_complete' else key]} {value}"
            for key, value in counts.items()
        ) for name, counts in step_counts.items() if any(counts.values())),
        *(f"账号 {row['account']} · 成功 {row['success']} · 已完成 {row['alreadyComplete']} · "
          f"跳过 {row['skipped']} · 失败 {row['failed']} · 耗时 {row['seconds']:.2f} 秒"
          for row in summary["results"]),
    ])
    footer, _ = random_text(dry_run=dry or config_error or restricted, timeout=3.0)
    notice = f"{body}\n{footer}"
    try:
        summary["notification"] = notify(notice, dry)
    except Exception:
        summary["notification"] = "通知失败（保留业务退出码）"
    summary["smtpNotification"] = smtp_notify(notice, dry, auth_alert)
    summary["seconds"] = round(time.monotonic() - begin, 2)
    summary["finishedAt"] = now().isoformat(timespec="seconds")
    for line in body.splitlines():
        log(line)
    log(f"总耗时：{summary['seconds']} 秒；通知状态：{summary['notification']}")
    log(f"完成时间：{summary['finishedAt']}；最终状态：{summary['status']}")
    if summary["smtpNotification"] not in {"未请求", "未配置"}:
        log(f"邮件提醒：{summary['smtpNotification']}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(footer)
    return code


if __name__ == "__main__":
    sys.exit(main())
