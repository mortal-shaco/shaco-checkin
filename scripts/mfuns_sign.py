#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 喵御宅每日签到
# cron: 9 9 * * *
# new Env("喵御宅每日签到")
# 上游：Kou-JunHao/Neko_mfuns_login，mfuns_sign.py
# 来源提交：69d939349956d6b1da6b28b25a5e54a4bd39330d
# SPDX-License-Identifier: MIT
#
# MIT License
#
# Copyright (c) 2025 SKKK
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""喵御宅(MFUNS)每日签到。

NEKO_MFUNS_COOKIE：每个非空行填写一个账号的 Authorization 头值（不是整段 Cookie
请求头）。登录 https://www.mfuns.net 后，打开浏览器开发者工具 → Network，
刷新或发起任意已登录请求，在 Request Headers 中复制 Authorization 字段的值。
不要公开或打印该值。多账号只按换行分隔，不使用 & 或 @。

上游定时建议每天 09:00（0 9 * * *）。正式模式先校验凭证，再执行签到；
code=1 视为签到成功，code=0 视为今日已签到。失败时最多额外重试 1 次。
NEKO_MFUNS_DRY_RUN=1：完全断网预演，只校验参数与流程，不发起任何网络请求。
QINGLONG_NOTIFY 默认 auto（仅名单命中才通知）；1 强制启用，0 关闭。
QINGLONG_NOTIFY_SCRIPTS 支持目录编号、文件名、相对路径与通配符；* 全选，
显式空值全关。通知失败不改变业务退出码。本脚本不发帖、评论或分享。
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import fnmatch
import importlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


_QL_LOG_TITLE = '喵御宅每日签到'
_QL_LOG_MODE_VARS = ('NEKO_MFUNS_DRY_RUN',)
_QL_LOG_SCHEMA = (('taskStatistics',), ('accountStatistics',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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



TITLE = "喵御宅每日签到"
CATALOG_ID = "bacc70efebb57480"
APPLICATION_KEY = "kou-junhao/neko_mfuns_login::mfuns"
HISTORY_URL = "https://api.mfuns.net/v1/history/get"
SIGN_URL = "https://api.mfuns.net/v1/sign/sign"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0"
)
MAX_RESPONSE_BYTES = 65536
MAX_RETRY_COUNT = 1
CONNECT_READ_TIMEOUT = 30
DISABLED = {"0", "false", "no", "off"}
ENABLED = {"1", "true", "yes", "on"}
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}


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


def now_text() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def stamp() -> str:
    return time.strftime("%H:%M:%S")


def log(message: str) -> None:
    _ql_log_print("[{}] {}".format(stamp(), message), flush=True)


def env_flag(name: str, default: str = "0") -> bool:
    return os.getenv(name, default).strip().lower() in ENABLED


def build_headers(token: str) -> Dict[str, str]:
    return {
        "Authorization": token,
        "User-Agent": USER_AGENT,
        "Origin": "https://www.mfuns.net",
        "Referer": "https://www.mfuns.net",
        "Accept": "application/json, text/plain, */*",
        "sec-fetch-mode": "cors",
    }


def validate_token_format(token: str) -> Optional[str]:
    if not token or not token.strip():
        return "Token 为空"
    token = token.strip()
    if len(token) < 10:
        return "Token 格式异常，长度过短"
    if any(ord(ch) < 32 for ch in token):
        return "Token 含有非法控制字符"
    return None


def load_accounts() -> List[str]:
    raw = os.getenv("NEKO_MFUNS_COOKIE", "")
    return [line.strip() for line in raw.splitlines() if line.strip()]


def http_get_json(url: str, headers: Dict[str, str], timeout: int = CONNECT_READ_TIMEOUT) -> Dict[str, Any]:
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = getattr(response, "status", None) or response.getcode()
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as error:
        status = error.code
        raw = error.read(MAX_RESPONSE_BYTES + 1) if error.fp is not None else b""
    except Exception as exc:
        raise RuntimeError("网络连接失败或超时") from exc
    if status != 200:
        raise RuntimeError("HTTP 状态异常: {}".format(status))
    if len(raw) > MAX_RESPONSE_BYTES:
        raise RuntimeError("响应过大")
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise RuntimeError("响应不是有效 JSON") from exc
    if not isinstance(data, dict):
        raise RuntimeError("响应结构无效")
    return data


def extract_identity(data: Any, token: str) -> Optional[str]:
    sources: List[Any] = []
    if isinstance(data, dict):
        sources.append(data)
        nested = data.get("data")
        if isinstance(nested, dict):
            sources.append(nested)
            for key in ("user", "user_info", "profile", "member"):
                if isinstance(nested.get(key), dict):
                    sources.append(nested[key])
        for key in ("user", "user_info", "profile", "member"):
            if isinstance(data.get(key), dict):
                sources.append(data[key])
    secrets = [token]
    if token.lower().startswith("bearer "):
        secrets.append(token[7:].strip())
    for source in sources:
        if not isinstance(source, dict):
            continue
        for field in (
            "nickname",
            "nick_name",
            "username",
            "user_name",
            "displayName",
            "display_name",
            "name",
            "uid",
            "user_id",
            "id",
        ):
            value = source.get(field)
            if isinstance(value, bool) or value is None:
                continue
            if isinstance(value, (str, int)):
                text = str(value).strip()
                if not text:
                    continue
                if any(secret and secret in text for secret in secrets):
                    continue
                if re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", text):
                    continue
                if field in {"id", "uid", "user_id"} and not re.fullmatch(r"\d{1,18}", text):
                    # 避免把非公开数字标识或长会话片段当 UID。
                    if field != "uid":
                        continue
                return text.replace("\r", " ").replace("\n", " ")
    return None


def test_token_validity(token: str) -> Tuple[bool, str, Optional[str], Optional[Dict[str, Any]]]:
    data = http_get_json(HISTORY_URL, build_headers(token), timeout=10)
    code = data.get("code")
    who = extract_identity(data, token)
    if code == 401:
        return False, "Token 已过期或无效", who, data
    if code == 1:
        return True, "Token 有效性测试通过", who, data
    if "code" not in data:
        # 与上游一致：无 code 但 HTTP 成功时视为有效。
        return True, "Token 有效性测试通过", who, data
    return False, "Token 有效性测试未获业务确认", who, data


def sign_in(token: str, retry_count: int = MAX_RETRY_COUNT) -> Tuple[str, str, Optional[str], int]:
    last_message = "签到失败"
    who: Optional[str] = None
    for attempt in range(retry_count + 1):
        try:
            data = http_get_json(SIGN_URL, build_headers(token), timeout=CONNECT_READ_TIMEOUT)
            who = extract_identity(data, token) or who
            code = data.get("code")
            msg = data.get("msg")
            if not isinstance(msg, str):
                msg = ""
            msg = msg.strip()
            if code == 1:
                return "success", (msg or "签到成功"), who, attempt + 1
            if code == 0:
                return "alreadyComplete", (msg or "今日已签到"), who, attempt + 1
            last_message = "签到失败: {}".format(msg or "未知业务码")
        except RuntimeError as error:
            last_message = str(error)
        except Exception:
            last_message = "网络、超时或响应处理失败"
        if attempt < retry_count:
            log("{} 第{}次签到未确认成功，3秒后重试...".format(ICONS["warning"], attempt + 1))
            time.sleep(3)
            continue
    return "failure", last_message, who, retry_count + 1


def script_selectors() -> List[str]:
    script = Path(__file__).resolve()
    return [
        CATALOG_ID,
        script.name,
        "candidate.py",
        "mfuns_sign.py",
        "output/candidate.py",
        "scripts/mfuns_sign.py",
        script.as_posix(),
    ]


def notification_selected() -> bool:
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in DISABLED:
        return False
    if switch in ENABLED:
        return True
    selected = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selected is None:
        return False
    stripped = selected.strip()
    if stripped == "":
        return False
    if stripped == "*":
        return True
    patterns = [part for part in re.split(r"[,;\s]+", stripped) if part]
    choices = script_selectors()
    return any(
        fnmatch.fnmatchcase(choice, pattern)
        for pattern in patterns
        for choice in choices
    )


def discover_notify_paths() -> Tuple[List[Path], List[Path]]:
    dirs: List[Path] = []
    custom = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if custom:
        dirs.append(Path(custom))
    dirs.extend([Path("/ql/data/scripts"), Path("/ql/scripts")])
    py_paths = [directory / "notify.py" for directory in dirs]
    js_paths = [directory / "sendNotify.js" for directory in dirs]
    return py_paths, js_paths


def send_via_python(title: str, body: str, paths: List[Path]) -> bool:
    try:
        module = importlib.import_module("notify")
        sender = getattr(module, "send", None)
        if callable(sender):
            sender(title, body)
            return True
    except Exception:
        pass
    for path in paths:
        try:
            if not path.is_file():
                continue
            spec = importlib.util.spec_from_file_location("qinglong_mfuns_notify", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                sender(title, body)
                return True
        except Exception:
            continue
    return False


def send_via_node(title: str, body: str, paths: List[Path]) -> bool:
    node = None
    for candidate in ("node", "nodejs"):
        from shutil import which

        node = which(candidate)
        if node:
            break
    if not node:
        return False
    payload = json.dumps({"title": title, "body": body}, ensure_ascii=False)
    worker = (
        "const fs=require('fs');const p=JSON.parse(fs.readFileSync(0,'utf8'));"
        "Promise.resolve().then(()=>require(process.argv[1]).sendNotify(p.title,p.body))"
        ".then(r=>process.exit(r===false?1:0)).catch(()=>process.exit(1));"
    )
    for path in paths:
        if not path.is_file():
            continue
        try:
            completed = subprocess.run(
                [node, "-e", worker, str(path.resolve())],
                input=payload,
                text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
                check=False,
            )
            if completed.returncode == 0:
                return True
        except Exception:
            continue
    return False


def notify(summary: str, dry_run: bool) -> str:
    if not notification_selected():
        log("{} 通知：未启用或未命中通知名单".format(ICONS["skipped"]))
        return "disabled"
    if dry_run:
        log("{} 通知预演：{}".format(ICONS["skipped"], summary))
        return "dry-run"
    py_paths, js_paths = discover_notify_paths()
    try:
        if send_via_python(TITLE, summary, py_paths):
            log("{} 通知已通过 notify.py 发送".format(ICONS["success"]))
            return "sent"
        if send_via_node(TITLE, summary, js_paths):
            log("{} 通知已通过 sendNotify.js 发送".format(ICONS["success"]))
            return "sent"
        log("{} 通知工具不可用；保留业务退出码".format(ICONS["warning"]))
        return "unavailable"
    except Exception:
        log("{} 通知发送失败；保留业务退出码".format(ICONS["warning"]))
        return "failed"


def process_account(index: int, total: int, token: str, dry_run: bool) -> Dict[str, Any]:
    account_started = time.monotonic()
    label = "账号{}".format(index)
    result = {
        "account": index,
        "ok": False,
        "status": "failure",
        "identity": None,
        "message": "",
        "attempts": 0,
        "elapsedSeconds": 0.0,
        "tasks": {"total": 1, "success": 0, "alreadyComplete": 0, "skipped": 0, "failure": 0},
    }
    log("---------- 账号 {}/{} ----------".format(index, total))
    stage1 = time.monotonic()
    log("账号 {} / 阶段 1 参数检查".format(index))
    format_error = validate_token_format(token)
    if format_error:
        log("{} {}".format(ICONS["failure"], format_error))
        result["message"] = format_error
        result["tasks"]["failure"] = 1
        result["elapsedSeconds"] = round(time.monotonic() - account_started, 3)
        log(
            "账号 {} 统计：总任务 1，成功 0，已完成 0，跳过 0，失败 1，耗时 {:.2f}秒".format(
                index, result["elapsedSeconds"]
            )
        )
        return result
    log("{} 参数检查通过；阶段 1 耗时 {:.2f}秒".format(ICONS["success"], time.monotonic() - stage1))

    if dry_run:
        stage2 = time.monotonic()
        log("账号 {} / 阶段 2 凭证预检（预演）".format(index))
        log("{} DRY_RUN_OK：已预演凭证校验，未发送请求".format(ICONS["skipped"]))
        log("阶段 2 耗时 {:.2f}秒".format(time.monotonic() - stage2))
        stage3 = time.monotonic()
        log("账号 {} / 阶段 3 每日签到（预演）".format(index))
        log("{} DRY_RUN_OK：已预演签到，未发送请求、无副作用".format(ICONS["skipped"]))
        log("阶段 3 耗时 {:.2f}秒".format(time.monotonic() - stage3))
        result.update(ok=True, status="skipped", message="DRY_RUN_OK")
        result["tasks"]["skipped"] = 1
        result["elapsedSeconds"] = round(time.monotonic() - account_started, 3)
        log(
            "账号 {} 统计：总任务 1，成功 0，已完成 0，跳过 1，失败 0，耗时 {:.2f}秒".format(
                index, result["elapsedSeconds"]
            )
        )
        return result

    stage2 = time.monotonic()
    log("账号 {} / 阶段 2 凭证有效性测试".format(index))
    try:
        valid, message, who, _ = test_token_validity(token)
    except Exception:
        valid, message, who = False, "凭证测试网络或响应处理失败", None
    if who:
        label = who
        result["identity"] = who
        log("账号 {} 官方身份：{}".format(index, who))
    if not valid:
        log("{} {}".format(ICONS["failure"], message))
        result["message"] = message
        result["tasks"]["failure"] = 1
        result["elapsedSeconds"] = round(time.monotonic() - account_started, 3)
        log("阶段 2 耗时 {:.2f}秒".format(time.monotonic() - stage2))
        log(
            "账号 {} 统计：总任务 1，成功 0，已完成 0，跳过 0，失败 1，耗时 {:.2f}秒".format(
                index, result["elapsedSeconds"]
            )
        )
        return result
    log("{} {}；阶段 2 耗时 {:.2f}秒".format(ICONS["success"], message, time.monotonic() - stage2))

    stage3 = time.monotonic()
    log("账号 {} / 阶段 3 每日签到（最多重试 {} 次）".format(index, MAX_RETRY_COUNT))
    status, message, who, attempts = sign_in(token, retry_count=MAX_RETRY_COUNT)
    result["attempts"] = attempts
    if who:
        label = who
        result["identity"] = who
        log("账号 {} 官方身份：{}".format(index, who))
    icon = ICONS.get(status, ICONS["failure"])
    log("{} {}（尝试 {} 次）；阶段 3 耗时 {:.2f}秒".format(icon, message, attempts, time.monotonic() - stage3))
    result["message"] = message
    result["status"] = status
    result["ok"] = status in {"success", "alreadyComplete"}
    if status == "success":
        result["tasks"]["success"] = 1
    elif status == "alreadyComplete":
        result["tasks"]["alreadyComplete"] = 1
    else:
        result["tasks"]["failure"] = 1
    result["elapsedSeconds"] = round(time.monotonic() - account_started, 3)
    log(
        "账号 {}（{}）统计：总任务 1，成功 {}，已完成 {}，跳过 {}，失败 {}，耗时 {:.2f}秒".format(
            index,
            label,
            result["tasks"]["success"],
            result["tasks"]["alreadyComplete"],
            result["tasks"]["skipped"],
            result["tasks"]["failure"],
            result["elapsedSeconds"],
        )
    )
    return result


def main() -> int:
    started = time.monotonic()
    dry_run = env_flag("NEKO_MFUNS_DRY_RUN", "0")
    accounts = load_accounts()
    log("========== {} ==========".format(TITLE))
    log(
        "开始时间：{}；模式：{}；账号数：{}".format(
            now_text(),
            "断网预演" if dry_run else "正式运行",
            len(accounts),
        )
    )
    config_error = not accounts
    results: List[Dict[str, Any]] = []
    if config_error:
        log("{} 阶段 1 参数检查：缺少 NEKO_MFUNS_COOKIE；每个非空行填写一个账号 Authorization 值".format(ICONS["failure"]))

    for index, token in enumerate(accounts, 1):
        results.append(process_account(index, len(accounts), token, dry_run))

    success = sum(1 for item in results if item["status"] == "success")
    already = sum(1 for item in results if item["status"] == "alreadyComplete")
    skipped = sum(1 for item in results if item["status"] == "skipped")
    failure = sum(1 for item in results if item["status"] == "failure")
    passed = sum(1 for item in results if item["ok"])
    failed_accounts = len(results) - passed
    exit_code = 1 if config_error or failed_accounts > 0 or not accounts else 0
    if config_error:
        final_status = "configuration-error"
    elif dry_run and exit_code == 0:
        final_status = "dry-run"
    elif exit_code == 0:
        final_status = "success"
    elif passed > 0 and failed_accounts > 0:
        final_status = "partial-failure"
    else:
        final_status = "failure"

    body = (
        "账号总数 {}，成功 {}，已完成 {}，跳过 {}，失败 {}；状态 {}".format(
            len(accounts), success, already, skipped, failure, final_status
        )
    )
    if config_error:
        body += "。配置错误：缺少 NEKO_MFUNS_COOKIE"
    if dry_run:
        body += "。断网预演，未进行真实签到"
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification = notify((body + "\n" + _ql_run_footer), dry_run)

    log("----------------------------------------")
    log("任务统计：" + body)
    log(
        "子任务统计：成功 {}，已完成 {}，跳过 {}，失败 {}；通知状态：{}".format(
            success, already, skipped, failure, notification
        )
    )
    log(
        "完成时间：{}；总耗时 {:.2f}秒；最终状态：{}；退出码 {}".format(
            now_text(), time.monotonic() - started, final_status, exit_code
        )
    )
    summary = {
        "applicationKey": APPLICATION_KEY,
        "task": TITLE,
        "mode": "dry-run" if dry_run else "live",
        "status": final_status,
        "accounts": len(accounts),
        "accountStatistics": {
            "total": len(accounts), "success": success, "alreadyComplete": already,
            "dryRunPassed": passed if dry_run else 0, "failed": failed_accounts,
        },
        "taskStatistics": {
            "total": sum(item["tasks"]["total"] for item in results), "success": success,
            "alreadyComplete": already, "skipped": skipped, "failed": failure,
        },
        "success": success,
        "alreadyComplete": already,
        "skipped": skipped,
        "failure": failure,
        "passedAccounts": passed,
        "failedAccounts": failed_accounts,
        "configurationError": config_error,
        "dryRun": dry_run,
        "notification": notification,
        "elapsedSeconds": round(time.monotonic() - started, 3),
        "exitCode": exit_code,
        "results": [
            {
                "account": item["account"],
                "ok": item["ok"],
                "status": item["status"],
                "identity": item["identity"],
                "attempts": item["attempts"],
                "elapsedSeconds": item["elapsedSeconds"],
                "tasks": item["tasks"],
            }
            for item in results
        ],
    }
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
