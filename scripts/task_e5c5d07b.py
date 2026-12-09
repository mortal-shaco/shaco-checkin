#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: hao4k每日签到
# cron: 55 8 * * *
#
# 来源（合并）：
# 1) zhoushanbao1994/hao4k_auto_chech_in signin.py
#    https://github.com/zhoushanbao1994/hao4k_auto_chech_in
#    提交：009d83bf00a9439f977a537a9b6690ff030c65ea
# 2) cy920820/hao4k-signin-action signin.py（已发布维护基线）
#    https://github.com/cy920820/hao4k-signin-action
#    提交：687e628f799d53f8db8d8e6e225013e1904c0f25
#
# SPDX-License-Identifier: MIT
#
# MIT License
#
# Copyright (c) 2021 Zlzzzupup
# Copyright (c) contributors of zhoushanbao1994/hao4k_auto_chech_in
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the Software), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED AS IS, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#
# qinglong-notification-tasks: 账号配置校验,登录,签到,签到统计,积分查询
"""在 hao4k.cn 注册论坛账号并确认可以登录，再在青龙设置 HAO4K_ACCOUNT。
每个非空行填写「用户名&密码」，仅在首个 & 处拆分。也兼容旧版单账号变量。
设置 HAO4K_DRY_RUN=1 可断网校验配置，真实运行才登录、签到和查询积分。
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
import fnmatch
import importlib
import importlib.util
import inspect
import io
import json
import os
import re
import sys
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from html import unescape
from http.cookiejar import CookieJar
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlencode, urljoin, urlsplit
from urllib.request import (
    HTTPCookieProcessor,
    HTTPRedirectHandler,
    Request,
    build_opener,
)


_QL_LOG_TITLE = 'hao4k每日签到'
_QL_LOG_MODE_VARS = ('HAO4K_DRY_RUN',)
_QL_LOG_SCHEMA = ((), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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



SCRIPT_NAME = "hao4k每日签到"
CATALOG_ID = "e5c5d07b8910c44e"
INCOMING_ID = "7a56bf211c074a00"
BASE_URL = "https://www.hao4k.cn/"
LOGIN_PAGE = BASE_URL + "member.php?mod=logging&action=login"
SIGN_PAGE = BASE_URL + "k_misign-sign.html"
SIGN_URL_TMPL = BASE_URL + (
    "plugin.php?id=k_misign:sign&operation=qiandao&formhash={formhash}&format=empty"
)
CREDIT_URL = BASE_URL + "home.php?mod=spacecp&ac=credit"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/91.0.4472.106 Safari/537.36"
)
HTTP_TIMEOUT = 20
CRED_ENV = "HAO4K_ACCOUNT"
LEGACY_USER_ENV = "HAO4K_USERNAME"
LEGACY_PASS_ENV = "HAO4K_PASSWORD"
DRY_RUN_ENV = "HAO4K_DRY_RUN"
ON_VALUES = {"1", "true", "yes", "on"}
OFF_VALUES = {"0", "false", "no", "off"}
TASKS = ("账号配置校验", "登录", "签到", "签到统计", "积分查询")
OUTCOMES = {
    "success": ("✅", "成功"),
    "already_complete": ("☑️", "已完成"),
    "skipped": ("⏭️", "跳过"),
    "failed": ("❌", "失败"),
}
STAT_KEYS = (
    "signin_ranking",
    "consecutive_days",
    "signin_level",
    "points_reward",
    "total_days",
    "today_signin",
)
CREDIT_KEYS = ("h_currency", "k_currency")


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


class TaskError(RuntimeError):
    """仅使用固定脱敏文案描述业务或请求错误。"""


def log(message: str) -> None:
    _ql_log_print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def elapsed_ms(start: float) -> int:
    return int((monotonic() - start) * 1000)


def http_timeout() -> int:
    try:
        value = int(os.getenv("HAO4K_TIMEOUT", ""))
    except ValueError:
        return HTTP_TIMEOUT
    return max(5, min(90, value))


def read_accounts() -> tuple[list[tuple[str, str, str]], str]:
    raw = os.getenv(CRED_ENV, "")
    source = CRED_ENV
    if not raw.strip():
        username = os.getenv(LEGACY_USER_ENV, "").strip()
        password = os.getenv(LEGACY_PASS_ENV, "")
        if not username or not password.strip():
            return [], ""
        return [(username, password.strip(), "")], f"{LEGACY_USER_ENV}+{LEGACY_PASS_ENV}"

    accounts = []
    seen_credentials: set[tuple[str, str]] = set()
    for line_number, line in enumerate(raw.splitlines(), 1):
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        username, separator, password = text.partition("&")
        if not separator:
            accounts.append(("", "", f"第 {line_number} 行缺少用户名与密码之间的 &"))
        elif not username.strip() or not password.strip():
            accounts.append(("", "", f"第 {line_number} 行的用户名或密码为空"))
        else:
            credentials = (username.strip(), password.strip())
            if credentials in seen_credentials:
                continue
            seen_credentials.add(credentials)
            accounts.append((*credentials, ""))
    return accounts, source


def should_notify() -> bool:
    mode = os.getenv("QINGLONG_NOTIFY", "").strip().lower()
    if mode in OFF_VALUES:
        return False
    if mode in ON_VALUES:
        return True
    names = {
        "candidate.py",
        os.path.basename(__file__).lower(),
        "hao4k_signin.py",
        "task_e5c5d07b.py",
        "task_7a56bf21.py",
    }
    identities = names | {f"scripts/{name}" for name in names}
    identities.update({CATALOG_ID, INCOMING_ID, "hao4k_signin", SCRIPT_NAME})
    selectors = re.split(r"[,;\s]+", os.getenv("QINGLONG_NOTIFY_SCRIPTS", "").lower())
    return any(
        fnmatch.fnmatchcase(identity, selector)
        for selector in selectors if selector
        for identity in identities
    )


def load_system_notify():
    api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    if api is None:
        try:
            api = importlib.import_module("QLAPI")
        except (Exception, SystemExit):
            return None
    sender = getattr(api, "systemNotify", None)
    return sender if callable(sender) else None


def load_notify_send():
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
        if callable(sender):
            return sender
    except (Exception, SystemExit):
        pass
    for directory in (
        os.getenv("QINGLONG_NOTIFY_DIR", "").strip(),
        "/ql/data/scripts",
        "/ql/scripts",
    ):
        if not directory:
            continue
        path = os.path.join(directory, "notify.py")
        if not os.path.isfile(path):
            continue
        try:
            spec = importlib.util.spec_from_file_location("ql_notify", path)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                sender = getattr(module, "send", None)
                if callable(sender):
                    return sender
        except (Exception, SystemExit):
            continue
    return None


def call_system_notify(sender, title: str, body: str):
    payload = {"title": title, "content": body}
    try:
        signature = inspect.signature(sender)
    except (TypeError, ValueError):
        return sender(payload)
    for args, kwargs in (((payload,), {}), ((title, body), {}), ((), payload)):
        try:
            signature.bind(*args, **kwargs)
        except TypeError:
            continue
        return sender(*args, **kwargs)
    raise TaskError("青龙通知接口参数不兼容")


async def await_notification(result):
    return await result


def send_notification(body: str, dry: bool) -> str:
    if dry:
        log("⏭️ 通知已跳过（断网预演）")
        return "skipped"
    if not should_notify():
        log("⏭️ 通知已跳过（全局开关或脚本选择未启用）")
        return "skipped"
    try:
        sender = None
        # 面板组件可能自行打印环境信息或外部响应，业务日志只保留脱敏状态。
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            system_sender = load_system_notify()
            if system_sender is not None:
                result = call_system_notify(system_sender, SCRIPT_NAME, body)
            else:
                sender = load_notify_send()
                result = sender(SCRIPT_NAME, body) if sender is not None else None
            if inspect.isawaitable(result):
                result = asyncio.run(await_notification(result))
        if system_sender is None and sender is None:
            log("⚠️ 通知组件不可用")
            return "unavailable"
        if result is False or (isinstance(result, dict) and result.get("success") is False):
            log("⚠️ 通知组件报告发送失败")
            return "failed"
        log("✅ 通知已发送")
        return "sent"
    except (Exception, SystemExit):
        log("⚠️ 通知发送失败")
        return "failed"


def is_forum_url(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme == "https" and parts.netloc.lower() in {
        "www.hao4k.cn", "www.hao4k.cn:443",
    }


class ForumRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not is_forum_url(newurl):
            raise TaskError("论坛返回了非本站 HTTPS 跳转")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def extract_login_action(html: str) -> str:
    for match in re.finditer(r"""\baction\s*=\s*(["'])(.*?)\1""", html, re.I):
        action = urlsplit(urljoin(BASE_URL, unescape(match.group(2))))
        parameters = parse_qs(action.query)
        if "loginhash" not in parameters:
            continue
        if not is_forum_url(action.geturl()):
            raise TaskError("登录表单目标不是本站 HTTPS 地址")
        if "inajax" not in parameters:
            action = action._replace(query=f"{action.query}&inajax=1")
        return action.geturl()
    raise TaskError("未能从登录页解析登录表单")


def extract_formhash(html: str) -> str:
    for pattern in (
        r'name="formhash"\s+value="([^"]+)"',
        r"formhash=([0-9a-fA-F]+)",
        r"""formhash=([^"'&>\s]+)""",
    ):
        match = re.search(pattern, html)
        if match:
            return match.group(1)
    raise TaskError("未能解析论坛表单校验值")


def safe_forum_text(value: str, private_values: set[str]) -> str:
    text = unescape(value).strip()
    if not text or re.search(r"<[^>]*>", value):
        return ""
    if re.search(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", text):
        return ""
    if re.search(r"(?<!\d)(?:\+?86[ -]?)?1[3-9](?:[ -]?\d){9}(?!\d)", text):
        return ""
    if re.search(
        r"\b(?:cookie|token|session(?:id)?|device[_-]?id|password|formhash|loginhash)"
        r"\s*[:=：]",
        text,
        re.I,
    ):
        return ""
    if any(
        text == private or (len(private) >= 4 and private in text)
        for private in private_values if private
    ):
        return ""
    return text


def extract_display_name(html: str, private_values: set[str]) -> str:
    for pattern in (
        r"欢迎您回来[，,]\s*(.+?)[，,]",
        r'title="访问我的空间">([^<]+)</a>',
        r'id="um"[^>]*>[\s\S]*?<strong>([^<]+)</strong>',
    ):
        match = re.search(pattern, html)
        if match:
            name = safe_forum_text(match.group(1), private_values)
            if name:
                return name
    return ""


def input_value(html: str, element_id: str) -> str:
    for pattern in (
        rf'id="{element_id}"[^>]*value="([^"]*)"',
        rf'value="([^"]*)"[^>]*id="{element_id}"',
    ):
        match = re.search(pattern, html, re.I)
        if match:
            return match.group(1).strip()
    return ""


def parse_sign_stats(html: str) -> dict[str, str]:
    stats = {}
    rank = re.search(r"您的签到排名：\s*(\d+)", html)
    if rank:
        stats["signin_ranking"] = f"签到排名：{rank.group(1)}"
    today = re.search(r"(\d+)\s*<span>\s*人\s*</span>", html)
    if not today:
        today = re.search(r"今日签到[^\d]*(\d+)\s*人", html)
    if today:
        stats["today_signin"] = f"今日签到人数：{today.group(1)}"
    for key, element_id, label, suffix in (
        ("consecutive_days", "lxdays", "连续天数", "天"),
        ("signin_level", "lxlevel", "签到等级", ""),
        ("points_reward", "lxreward", "积分奖励", ""),
        ("total_days", "lxtdays", "总天数", "天"),
    ):
        value = input_value(html, element_id)
        if value:
            stats[key] = f"{label}：{value}{suffix}"
    return stats


def parse_credit_summary(html: str) -> dict[str, str]:
    credits = {}
    for key, label in (("h_currency", "H币"), ("k_currency", "K币")):
        balance = re.search(rf"<em>\s*{label}\s*:\s*</em>\s*(\d+)", html, re.I)
        if not balance:
            balance = re.search(rf"{label}\s*[:：]\s*(\d+)", html)
        if balance:
            credits[key] = f"{label}: {balance.group(1)}"
    return credits


class ForumClient:
    def __init__(self, username: str, password: str, timeout: int):
        self.username = username
        self.password = password
        self.timeout = timeout
        self.cookies = CookieJar()
        self.opener = build_opener(HTTPCookieProcessor(self.cookies), ForumRedirectHandler())
        self.private_values = {password}
        self.sign_page = ""
        self.login_response = ""

    def request(self, url: str, data: dict[str, str] | None = None) -> str:
        if not is_forum_url(url):
            raise TaskError("请求目标不是本站 HTTPS 地址")
        headers = {"User-Agent": UA, "Referer": BASE_URL, "Connection": "close"}
        body = None
        if data is not None:
            body = urlencode(data).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        request = Request(url, data=body, headers=headers)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                self.private_values.update(cookie.value for cookie in self.cookies)
                charset = response.headers.get_content_charset() or "utf-8"
                return response.read().decode(charset, errors="replace")
        except HTTPError as exc:
            raise TaskError(f"论坛返回 HTTP {exc.code}") from None
        except (URLError, OSError):
            raise TaskError("论坛网络请求失败或超时") from None
        except LookupError:
            raise TaskError("论坛响应字符编码无效") from None

    def login(self) -> None:
        page = self.request(LOGIN_PAGE)
        action = extract_login_action(page)
        formhash = extract_formhash(page)
        self.private_values.add(formhash)
        self.private_values.update(parse_qs(urlsplit(action).query).get("loginhash", []))
        self.login_response = self.request(action, {
            "formhash": formhash,
            "referer": BASE_URL,
            "username": self.username,
            "password": self.password,
            "questionid": "0",
            "answer": "",
        })
        self.sign_page = self.request(SIGN_PAGE)
        if "退出" in self.sign_page:
            return
        rejected = ("密码错误", "登录失败", "用户名不存在")
        if any(marker in self.login_response for marker in rejected):
            raise TaskError("登录失败：账号或密码未通过论坛验证")
        if self.username not in self.sign_page:
            raise TaskError("登录失败：签到页未检测到已登录会话")

    def display_name(self) -> str:
        return (
            extract_display_name(self.sign_page, self.private_values)
            or extract_display_name(self.login_response, self.private_values)
        )

    def sign(self) -> tuple[str, str]:
        if "您的签到排名" in self.sign_page:
            return "already_complete", "今日已签到（检测到签到排名）"
        formhash = extract_formhash(self.sign_page)
        self.private_values.add(formhash)
        self.request(SIGN_URL_TMPL.format(formhash=quote(formhash, safe="")))
        self.sign_page = self.request(SIGN_PAGE)
        if "您的签到排名" not in self.sign_page:
            raise TaskError("签到失败：回读页未出现签到排名")
        return "success", "签到成功（回读确认出现签到排名）"

    def format_stats(self, stats: dict[str, str], keys: tuple[str, ...]) -> str:
        values = []
        for key in keys:
            if key in stats:
                value = safe_forum_text(stats[key], self.private_values | {self.username})
                if value:
                    values.append(value)
        return "，".join(values)


def outcome_counts(outcomes) -> dict[str, int]:
    counts = dict.fromkeys(OUTCOMES, 0)
    for outcome in outcomes:
        counts[outcome] += 1
    return counts


def format_counts(counts: dict[str, int]) -> str:
    return " ".join(f"{label}={counts[status]}" for status, (_, label) in OUTCOMES.items())


def run_account(index: int, total: int, account, timeout: int, dry: bool) -> dict:
    username, password, config_error = account
    started = monotonic()
    tasks = {}
    client = None
    identity = ""
    log(f"—— 账号{index}/{total} 开始{'（预演）' if dry else ''} ——")

    def step(operation):
        task = TASKS[len(tasks)]
        stage_start = monotonic()
        log(f"阶段{len(tasks) + 1} {task}")
        try:
            status, message = operation()
        except TaskError as exc:
            status, message = "failed", str(exc)
        except Exception:
            status, message = "failed", "执行异常，请核对论坛页面和网络状态"
        tasks[task] = {"status": status, "result": message}
        icon, _ = OUTCOMES[status]
        log(f"  {icon} {message}（耗时 {elapsed_ms(stage_start)}ms）")
        return status in {"success", "already_complete"}

    def check_config():
        if config_error:
            raise TaskError(config_error)
        return "success", "账号参数就绪"

    def login():
        nonlocal client, identity
        client = ForumClient(username, password, timeout)
        client.login()
        identity = client.display_name()
        if identity:
            log(f"  论坛返回的账号身份：{identity}")
        return "success", "登录成功（签到页确认会话）"

    def sign():
        outcome = client.sign()
        if not identity:
            confirmed_identity = client.display_name()
            if confirmed_identity:
                log(f"  论坛返回的账号身份：{confirmed_identity}")
        return outcome

    def sign_stats():
        stats = client.format_stats(parse_sign_stats(client.sign_page), STAT_KEYS)
        if stats:
            return "success", stats
        return "skipped", "论坛未返回可展示的签到统计"

    def credit():
        credit_page = client.request(CREDIT_URL)
        balances = client.format_stats(parse_credit_summary(credit_page), CREDIT_KEYS)
        if balances:
            return "success", balances
        return "skipped", "积分页未返回可展示的 H币、K币余额"

    configured = step(check_config)

    def skip():
        return "skipped", "断网预演：跳过真实请求" if dry and configured else "前置阶段未通过"

    logged_in = step(login if configured and not dry else skip)
    signed = step(sign if logged_in else skip)
    step(sign_stats if signed else skip)
    step(credit if signed else skip)

    counts = outcome_counts(task["status"] for task in tasks.values())
    log(f"账号{index}统计  总任务={len(tasks)} {format_counts(counts)} 耗时={elapsed_ms(started)}ms")
    ok = configured and (dry or signed)
    return {"index": index, "ok": ok, "tasks": tasks}


def main() -> int:
    started_at = datetime.now()
    started = monotonic()
    dry = os.getenv(DRY_RUN_ENV, "").strip().lower() in ON_VALUES
    mode = "dry-run" if dry else "live"

    _ql_log_print("=" * 56)
    _ql_log_print(f"  {SCRIPT_NAME}")
    _ql_log_print("=" * 56)
    log(f"开始时间: {started_at:%Y-%m-%d %H:%M:%S}")
    log(f"运行模式: {mode}")
    log(f"目录 ID: {CATALOG_ID}")

    accounts, source = read_accounts()
    config_message = ""
    if source:
        log(f"凭据来源: {source}（内容已脱敏）")
    if not accounts:
        config_message = f"未配置有效账号。请在青龙设置 {CRED_ENV}，每行填写用户名&密码"
        log(f"❌ {config_message}")
    log(f"账号数量: {len(accounts)}")
    timeout = http_timeout()
    results = [
        run_account(index, len(accounts), account, timeout, dry)
        for index, account in enumerate(accounts, 1)
    ]
    ok_count = sum(account["ok"] for account in results)
    failure_count = len(results) - ok_count
    if not accounts or all(account[2] for account in accounts):
        status, exit_code = "configuration-error", 2
    elif failure_count:
        status, exit_code = ("partial-failure" if ok_count else "failure"), 1
    else:
        status, exit_code = ("dry-run" if dry else "success"), 0

    details = {
        name: outcome_counts(account["tasks"][name]["status"] for account in results)
        for name in TASKS
    }
    success_label = "校验通过" if dry else "成功"
    account_header = f"账号总数={len(results)} {success_label}={ok_count} 失败={failure_count}"
    body_lines = [account_header, f"运行状态 {status}"]
    _ql_log_print("-" * 56)
    log("任务统计")
    log(f"  {account_header}")
    for name, counts in details.items():
        text = f"{name}  {format_counts(counts)}"
        log(f"  {text}")
        body_lines.append(text)
    log("  子任务总计  " + format_counts({
        status: sum(counts[status] for counts in details.values())
        for status in OUTCOMES
    }))
    for account in results:
        notes = []
        for name in TASKS[1:]:
            task = account["tasks"][name]
            if task["status"] == "failed" or name in TASKS[2:]:
                notes.append(f"{name} {task['result']}")
        if account["tasks"][TASKS[0]]["status"] == "failed":
            notes = [account["tasks"][TASKS[0]]["result"]]
        if notes:
            body_lines.append(f"账号{account['index']}  " + "。".join(notes))
    if config_message:
        body_lines.append(config_message)
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    notify_status = send_notification(("\n".join(body_lines) + "\n" + _ql_run_footer), dry)
    elapsed = elapsed_ms(started)
    log(f"  总耗时: {elapsed}ms")
    log(f"  完成时间: {datetime.now():%Y-%m-%d %H:%M:%S}")
    log(f"通知状态: {notify_status}")
    log(f"最终状态：{status}")
    if dry and exit_code == 0:
        print("DRY_RUN_OK")
    summary = {
        "script": SCRIPT_NAME,
        "catalogId": CATALOG_ID,
        "mode": mode,
        "status": status,
        "accountsTotal": len(results),
        "accountsSuccess": ok_count,
        "accountsFailed": failure_count,
        "elapsedMs": elapsed,
        "notify": notify_status,
        "dryRun": dry,
        "exitCode": exit_code,
        "task_details": details,
    }
    _ql_log_print(f"TASK_SUMMARY={json.dumps(summary, ensure_ascii=False)}")
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
