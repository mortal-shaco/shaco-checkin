#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: BreezeBlue 每日积分签到
# cron: 2 11 * * *
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 MeowAndy
# qinglong-notification-tasks: 配置检查,配置概况,身份及登录态验证,每日积分领取,积分余额查询
"""BreezeBlue 每日积分签到（青龙独立维护版，MIT）。
来源：MeowAndy/auto-breezeblue，bb_checkin.py、bb_web.py。

BB_ACCOUNTS：每个非空行一个账号；支持原始 Cookie、Cookie: 请求头、
单行 Copy as cURL、邮箱|密码（仅按第一个 | 分割），或单行 JSON 对象：
cookie、email、password、enabled、reward_tier。JSON 可同时提供 Cookie
和邮箱密码，用于会话过期后仅重登一次；密码只在内存使用。
获取 Cookie：浏览器登录 https://breezeblue.ai → 开发者工具 Network →
刷新 → 本站 /api/me 请求 → Request Headers → 复制 Cookie。
邮箱密码使用已注册的邮箱账号；Google 注册账号请用 Cookie。
遇到人机验证请在浏览器完成后改用 Cookie，不注册账号、不伪造验证码。
可显式设置 BB_CONFIG 读取旧版 config.json（只读、不迁移、不回写）；
BB_ACCOUNTS 存在时优先，格式错误不会回退。run 默认签到；test 只查
登录态和余额；list/status 只显示脱敏配置。BB_ACTION 与命令行同名。
保留已发布任务的北京时间 cron 2 11 * * *；UTC 面板对应 2 3 * * *。
服务端每日在 UTC 00:00（北京时间 08:00）重置领取状态。
不安装系统任务、不启动后台进程、不存储凭据；由青龙负责调度。
BB_DRY_RUN=1 完全断网演练；通知仅预览，不调用可能联网的通知模块。
"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = 'BreezeBlue 每日积分签到'
_QL_LOG_MODE_VARS = ('BB_DRY_RUN',)
_QL_LOG_SCHEMA = ((), ('',), ('accounts',))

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


import asyncio
import builtins
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
import fnmatch
import http.cookiejar
import inspect
import json
import math
import os
from pathlib import Path
import re
import signal
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid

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

TITLE = 'BreezeBlue 每日积分签到'
BASE = 'https://breezeblue.ai'
USER_AGENT = (
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
    '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
)
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
AUTH_CODES = {'AUTH_REQUIRED', 'UNAUTHORIZED'}
CONFIG_CHECK = '配置检查'
CONFIG_VIEW = '配置概况'
SESSION_CHECK = '身份及登录态验证'
DAILY_CLAIM = '每日积分领取'
BALANCE_CHECK = '积分余额查询'
TASKS = (CONFIG_CHECK, CONFIG_VIEW, SESSION_CHECK, DAILY_CLAIM, BALANCE_CHECK)
OUTCOMES = ('success', 'already_complete', 'skipped', 'failed')
ICONS = dict(zip(OUTCOMES, ('✅', '☑️', '⏭️', '❌')))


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


def cookie_value(value):
    if not isinstance(value, str) or not value.strip():
        raise TaskError('Cookie 不能为空')
    value = value.strip()
    m = re.search(r'(?:-b|--cookie)\s+[\'\"]([^\'\"]+)[\'\"]', value)
    if not m:
        m = re.search(r'[\'\"]?cookie[\'\"]?\s*:\s*[\'\"]?([^\r\n\'\"]+)', value, re.I)
    if m:
        value = m.group(1).strip()
    if any(c in value for c in '\r\n\x00') or '=' not in value:
        raise TaskError('Cookie 格式错误，请复制请求头的完整值')
    return value


def normalize(account):
    if not isinstance(account, dict):
        raise TaskError('账号必须是对象')
    a = {}
    for k in ('email', 'password', 'cookie', 'reward_tier'):
        v = account.get(k, '')
        if not isinstance(v, str):
            raise TaskError('账号凭据字段必须是文本')
        a[k] = v
    a['email'] = a['email'].strip()
    if not isinstance(account.get('enabled', True), bool):
        raise TaskError('enabled 必须为布尔值')
    a['enabled'] = account.get('enabled', True)
    if a['cookie']:
        a['cookie'] = cookie_value(a['cookie'])
    if bool(a['email']) != bool(a['password']):
        raise TaskError('邮箱与密码必须成对提供')
    if not a['cookie'] and not a['email']:
        raise TaskError('缺少 Cookie 或邮箱密码')
    if a['reward_tier'] not in ('', 'standard', 'discord'):
        raise TaskError('reward_tier 仅支持 standard 或 discord')
    return a


def load_accounts():
    if 'BB_ACCOUNTS' in os.environ:
        rows = [s.rstrip('\r') for s in os.environ['BB_ACCOUNTS'].split('\n') if s.strip()]

        def parse(row):
            if row.lstrip().startswith('{'):
                return json.loads(row)
            email, separator, password = row.partition('|')
            if separator and '@' in email and '=' not in email:
                return {'email': email, 'password': password}
            return {'cookie': row}
    elif os.environ.get('BB_CONFIG'):
        try:
            cfg = json.loads(Path(os.environ['BB_CONFIG']).read_text(encoding='utf-8'))
            if not isinstance(cfg, dict):
                raise ValueError
            rows = cfg.get('accounts', [cfg])
            if not isinstance(rows, list):
                raise ValueError
        except (OSError, ValueError, RecursionError):
            raise TaskError('BB_CONFIG 无法读取或配置格式错误') from None
        parse = lambda row: row
    else:
        raise TaskError('请设置 BB_ACCOUNTS，每个非空行一个账号')
    if not rows:
        raise TaskError('未配置账号')
    accounts = []
    for row in rows:
        try:
            accounts.append(normalize(parse(row)))
        except (TaskError, ValueError, TypeError, RecursionError):
            accounts.append({'invalid': True})
    return accounts


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # 防止凭据随重定向发送到其它地址


class Client:
    def __init__(self, account, dry):
        self.account = account
        self.dry = dry
        self.cookie = account['cookie']
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPCookieProcessor(self.jar))
        self.relogged = False

    def request(self, method, path, payload=None):
        if self.dry:
            raise TaskError('断网预演禁止 HTTP 请求')
        headers = {'Accept': 'application/json', 'User-Agent': USER_AGENT,
                   'Accept-Language': 'en-US,en;q=0.9',
                   'Origin': BASE, 'Referer': BASE + '/app/home',
                   'x-breeze-client-request-id': 'cfr_' + uuid.uuid4().hex}
        if self.cookie:
            headers['Cookie'] = self.cookie
        data = None
        if payload is not None:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(BASE + '/api' + path, data=data, headers=headers, method=method)
        try:
            try:
                response = self.opener.open(req, timeout=25)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                status = response.code
                if status == 401:
                    return status, {}
                raw = response.read(262145)
        except (OSError, urllib.error.URLError, TimeoutError):
            raise TaskError('网络请求失败或超时，未输出响应内容') from None
        if len(raw) > 262144:
            raise TaskError('响应超过大小限制')
        try:
            body = json.loads(raw)
        except (ValueError, UnicodeError):
            raise TaskError(f'HTTP {status}，响应不是有效 JSON') from None
        if not isinstance(body, dict):
            raise TaskError(f'HTTP {status}，响应结构不符')
        return status, body

    def login(self):
        a = self.account
        if not a['email'] or not a['password']:
            raise TaskError('登录态失效，请重新获取 Cookie')
        self.cookie = ''
        self.jar.clear()
        status, body = self.request('POST', '/auth/email/continue', {
            'email': a['email'], 'password': a['password'], 'locale': 'zh', 'next_path': '/app/home'})
        code = business_code(body)
        if code == 'AUTH_SIGNUP_VERIFICATION_REQUIRED':
            raise TaskError('登录需要人机验证，请在浏览器完成验证并重新获取 Cookie')
        if code == 'VALIDATION_ERROR':
            raise TaskError('登录参数未通过校验，请核对已注册邮箱账号与密码，或改用 Cookie')
        if (status != 200 or code in AUTH_CODES or body.get('ok') is False
                or body.get('success') is False or not any(self.jar)):
            raise TaskError(f'登录未通过（HTTP {status}），请在浏览器确认账号及人机验证')
        log('登录接口成功，临时会话仅保留在内存')

    def authenticated(self, method, path, payload=None):
        if not self.cookie and not any(self.jar):
            if self.relogged:
                raise TaskError('本次运行已尝试登录，请在浏览器确认会话')
            self.relogged = True
            self.login()
        status, body = self.request(method, path, payload)
        if status == 401 or business_code(body) in AUTH_CODES:
            if self.relogged or not self.account['email']:
                raise TaskError('登录态失效，请重新获取 Cookie')
            self.relogged = True
            log('会话失效，使用已配置的邮箱密码重登一次')
            self.login()
            status, body = self.request(method, path, payload)
            if status == 401 or business_code(body) in AUTH_CODES:
                raise TaskError('重登后登录态仍无效，请重新获取 Cookie')
        if body.get('ok') is False or body.get('success') is False:
            raise TaskError(f'接口明确报告失败（HTTP {status}）')
        return status, body


def business_code(body):
    code = body.get('code')
    return code.upper() if isinstance(code, str) else ''


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def identity(body, client):
    # 只展示官方明确的非凭据身份；不使用邮箱、手机号或原始响应兜底。
    account = client.account
    credentials = [account['email'], account['password'], account['cookie']]
    credentials.extend(part.partition('=')[2].strip() for part in account['cookie'].split(';'))
    credentials.extend(cookie.value for cookie in client.jar)
    for key in ('display_name', 'nickname', 'username', 'public_uid'):
        v = body.get(key)
        if isinstance(v, (str, int)) and not isinstance(v, bool) and str(v):
            name = str(v)
            if (all(c.isprintable() or c in '\u200c\u200d\u00a0' for c in name)
                    and not re.search(r'[^\s@]+@[^\s@]+\.[^\s@]+|(?<!\d)1[3-9]\d{9}(?!\d)', name)
                    and not any(secret and (secret == name or (len(secret) >= 8 and secret in name))
                                for secret in credentials)):
                return name
    return None


def reset_message(body):
    reset = body.get('daily_claim_next_reset_at')
    if isinstance(reset, str):
        try:
            return '；下次重置 ' + datetime.fromisoformat(reset.replace('Z', '+00:00')).isoformat()
        except ValueError:
            pass
    return ''


def run_account(account, index, action, dry):
    started = time.monotonic()
    steps = {}
    client = None

    def stage(title, operation):
        t = time.monotonic()
        prefix = f'账号 {index} 阶段 {len(steps) + 1}：{title}'
        log(prefix)
        try:
            outcome, message = operation()
        except TaskError as error:
            outcome, message = 'failed', str(error)
        except Exception:
            outcome, message = 'failed', '执行异常，已隐藏异常详情'
        steps[title] = {'outcome': outcome, 'message': message}
        log(f'{prefix} {ICONS[outcome]} {message}；耗时 {time.monotonic() - t:.2f} 秒')
        return outcome

    def check_config():
        if account.get('invalid'):
            raise TaskError('账号格式错误，请检查本账号配置')
        if not account['enabled']:
            return 'skipped', '账号已停用'
        if dry:
            return 'skipped', 'DRY_RUN_OK：配置有效，未发送请求、未修改状态'
        return 'success', '配置有效'

    def config_overview():
        return ('success', f'Cookie：{"已配置" if account["cookie"] else "未配置"}'
                           f'；邮箱密码：{"已配置" if account["email"] else "未配置"}')

    def me():
        nonlocal client
        client = Client(account, dry)
        status, body = client.authenticated('GET', '/me')
        if status != 200 or not any(body.get(k) for k in (
                'id', 'uid', 'email', 'display_name', 'username', 'nickname', 'public_uid')):
            raise TaskError(f'登录态验证未通过（HTTP {status}）')
        who = identity(body, client)
        if who:
            log(f'账号 {index} 官方身份：{who}')
        return 'success', '登录态有效'

    def claim():
        tier = account['reward_tier']
        status, body = client.authenticated('POST', '/credits/daily-claim', {'reward_tier': tier} if tier else None)
        if status in (200, 409) and (body.get('already_claimed') is True or body.get('claimed_today') is True):
            outcome, message = 'already_complete', '今天已签到，无需重复'
        elif status == 200 and body.get('claimed') is True:
            outcome, message = 'success', '签到成功'
        else:
            raise TaskError(f'未得到明确领取成功或已签到凭据（HTTP {status}），不自动重试')
        for key, label in (('credits_issued', '领取积分'), ('balance', '余额')):
            if number(body.get(key)):
                message += f'；{label} {body[key]:g}'
        return outcome, message + reset_message(body)

    def balance():
        status, body = client.authenticated('GET', '/credits/summary')
        if status != 200 or not number(body.get('balance')):
            raise TaskError(f'积分余额查询未通过（HTTP {status}）')
        message = f'余额 {body["balance"]:g}'
        flag = body.get('daily_claim_claimed_today')
        if isinstance(flag, bool):
            message += f'；今日已签：{"是" if flag else "否"}'
        tier = body.get('daily_claim_reward_tier')
        if tier in ('standard', 'discord'):
            message += f'；档位 {tier}'
        return 'success', message + reset_message(body)

    if action in ('list', 'status'):
        operations = [(CONFIG_VIEW, config_overview)]
    else:
        operations = [(SESSION_CHECK, me)]
        if action == 'run':
            operations.append((DAILY_CLAIM, claim))
        operations.append((BALANCE_CHECK, balance))

    configuration = stage(CONFIG_CHECK, check_config)
    for title, operation in operations:
        if configuration != 'success':
            reason = steps[CONFIG_CHECK]['message'] if configuration == 'skipped' else '账号配置错误'
            stage(title, lambda: ('skipped', reason))
        elif title != SESSION_CHECK and SESSION_CHECK in steps and steps[SESSION_CHECK]['outcome'] == 'failed':
            stage(title, lambda: ('skipped', '登录态未验证'))
        else:
            stage(title, operation)

    counts = dict(total=len(steps), success=0, alreadyComplete=0, skipped=0, failure=0)
    legacy_keys = {'already_complete': 'alreadyComplete', 'failed': 'failure'}
    for step in steps.values():
        outcome = step['outcome']
        counts[legacy_keys.get(outcome, outcome)] += 1
    counts['seconds'] = round(time.monotonic() - started, 3)
    log(f'账号 {index} 统计：总任务 {counts["total"]}，成功 {counts["success"]}，'
        f'已完成 {counts["alreadyComplete"]}，跳过 {counts["skipped"]}，失败 {counts["failure"]}，'
        f'耗时 {counts["seconds"]} 秒')
    return {'account': index, 'ok': counts['failure'] == 0,
            'kind': 'error' if counts['failure'] else ('dry-run' if dry else 'completed'),
            'statistics': counts, 'tasks': steps}


def notification_selected():
    switch = os.environ.get('QINGLONG_NOTIFY', 'auto').strip().lower()
    if switch in FALSE:
        return False
    if switch in TRUE:
        return True
    if 'QINGLONG_NOTIFY_SCRIPTS' not in os.environ:
        return False  # listed-only，本脚本没有默认入选名单
    selectors = re.split(r'[,;\s]+', os.environ['QINGLONG_NOTIFY_SCRIPTS'].strip())
    filename = Path(__file__).name
    paths = ('42f0a79c5da31311', 'fcdf36a7475913e5', 'scripts/bb_checkin.py', 'bb_checkin.py',
             filename, 'scripts/' + filename, 'checkin/' + filename)
    return any(fnmatch.fnmatch(p, s) for p in paths for s in selectors if s)


async def await_notice(notice):
    return await asyncio.wait_for(notice, timeout=25)


def send_panel_notice(send, body):
    def timeout(*_):
        raise TimeoutError

    previous_handler = None
    if (hasattr(signal, 'setitimer') and threading.current_thread() is threading.main_thread()
            and not any(signal.getitimer(signal.ITIMER_REAL))):
        previous_handler = signal.signal(signal.SIGALRM, timeout)
        signal.setitimer(signal.ITIMER_REAL, 30)
    try:
        with open(os.devnull, 'w') as sink, redirect_stdout(sink), redirect_stderr(sink):
            result = send(TITLE, body)
            return asyncio.run(await_notice(result)) if inspect.isawaitable(result) else result
    finally:
        if previous_handler is not None:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous_handler)


def notify(body, dry):
    if dry:
        log('通知预览（断网预演不调用通知模块）：' + body)
        return 'dry-run-preview'
    if not notification_selected():
        log('通知：未入选或全局开关关闭')
        return 'disabled'
    # 支持面板注入的 QLAPI.systemNotify，其余发现工作在限时子进程完成。
    helper = """
import asyncio, importlib, importlib.util, inspect, json, os, sys
from pathlib import Path
title, body = json.load(sys.stdin)
try:
    api = importlib.import_module('QLAPI')
except ImportError:
    api = None
send = getattr(api, 'systemNotify', None)
if not callable(send):
    try:
        module = importlib.import_module('notify')
    except ImportError:
        module = None
    send = getattr(module, 'send', None)
    if not callable(send):
        for root in (os.environ.get('QINGLONG_NOTIFY_DIR', ''), '/ql/data/scripts', '/ql/scripts'):
            path = Path(root) / 'notify.py'
            if root and path.is_file():
                spec = importlib.util.spec_from_file_location('ql_notify', path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                send = getattr(module, 'send', None)
                if callable(send):
                    break
if not callable(send):
    sys.exit(1)
result = send(title, body)
if inspect.isawaitable(result):
    result = asyncio.run(asyncio.wait_for(result, timeout=25))
if result is False:
    sys.exit(1)
"""
    try:
        api = globals().get('QLAPI', getattr(builtins, 'QLAPI', None))
        send = getattr(api, 'systemNotify', None)
        if callable(send):
            if send_panel_notice(send, body) is False:
                raise TaskError('通知器报告失败')
        else:
            import subprocess
            env = {key: value for key, value in os.environ.items() if key not in ('BB_ACCOUNTS', 'BB_CONFIG')}
            subprocess.run([sys.executable, '-c', helper], env=env, input=json.dumps([TITLE, body]),
                           text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=30, check=True)
        log('通知：已调用青龙通知器')
        return 'sent'
    except (Exception, SystemExit):
        log('通知：不可用或发送失败，保留业务退出码')
        return 'unavailable-or-failed'


def summarize_tasks(results, config_error):
    details = {title: dict.fromkeys(OUTCOMES, 0) for title in TASKS}
    lines = {title: [] for title in TASKS}
    if config_error:
        details[CONFIG_CHECK]['failed'] += 1
        lines[CONFIG_CHECK].append('❌ ' + config_error)
    for result in results:
        for title, step in result['tasks'].items():
            outcome = step['outcome']
            details[title][outcome] += 1
            lines[title].append(f'账号 {result["account"]} {ICONS[outcome]} {step["message"]}')
    report = []
    for title, counts in details.items():
        report.append(f'{title}：成功 {counts["success"]}，已完成 {counts["already_complete"]}，'
                      f'跳过 {counts["skipped"]}，失败 {counts["failed"]}')
        report.extend(lines[title])
    return details, report


def main():
    start = time.monotonic()
    dry = os.environ.get('BB_DRY_RUN', '').lower() in TRUE
    action = sys.argv[1] if len(sys.argv) == 2 else os.environ.get('BB_ACTION', 'run')
    log('=' * 48)
    log(TITLE + f'；🚀 开始时间 {datetime.now().isoformat(timespec="seconds")}')
    log(f'运行模式：{"断网预演" if dry else "正式"}；动作：' + (action if action in ('run', 'test', 'list', 'status') else '无效'))
    results, accounts, config_error = [], [], ''
    try:
        if len(sys.argv) > 2 or action not in ('run', 'test', 'list', 'status'):
            raise TaskError('动作仅支持 run/test/list/status；计划任务请在青龙管理')
        accounts = load_accounts()
        log(f'账号数量：{len(accounts)}')
        _ql_human_log.account_plan(accounts)
        for i, a in enumerate(accounts, 1):
            results.append(run_account(a, i, action, dry))
    except TaskError as error:
        config_error = str(error)
        log(f'账号数量：{len(accounts)}；❌ 配置错误：{error}')
    if accounts and not any(a.get('enabled', True) for a in accounts):
        config_error = '没有启用的账号，无法确认业务成功'
        log('❌ ' + config_error)
    failed = sum(not r['ok'] for r in results)
    success = sum(r['ok'] and r['statistics']['success'] + r['statistics']['alreadyComplete'] > 0 for r in results)
    skipped = len(results) - failed - success
    code = 1 if config_error or failed else 0
    status = 'configuration-error' if config_error else ('partial-failure' if failed and success else 'failure') if failed else 'dry-run' if dry else 'success'
    details, report = summarize_tasks(results, config_error)
    summary = {'ok': code == 0, 'kind': 'summary', 'status': status, 'dryRun': dry, 'accounts': len(accounts),
               'success': success, 'failure': failed, 'skipped': skipped, 'results': results,
               'task_details': details}
    log('-' * 48)
    overview = (f'账号总数 {len(accounts)}，成功 {success}，失败 {failed}，跳过/预演 {skipped}'
                f'；配置错误 {int(bool(config_error))}；状态 {status}')
    log(overview)
    log('子任务统计')
    for line in report:
        log(line)
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    summary['notification'] = notify(('\n'.join([overview, *report]) + "\n" + _ql_run_footer), dry)
    summary['seconds'] = round(time.monotonic() - start, 3)
    summary['finishedAt'] = datetime.now().isoformat(timespec='seconds')
    log(f'完成时间 {summary["finishedAt"]}；总耗时 {summary["seconds"]} 秒；最终状态 {status}；退出码 {code}')
    log('-' * 48)
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return code


if __name__ == '__main__':
    sys.exit(main())
