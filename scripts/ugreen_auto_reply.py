#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 绿联社区自动回复
# cron: 2 10 * * *
#
# 来源：silence9527/ugreen_auto_reply ugreen_auto_reply.py（MIT）
# https://github.com/silence9527/ugreen_auto_reply
# 提交：b5b3e986f9d11b60c194a8d4ad85b350f75d1b6d
# 上游署名：By:Matata
#
# SPDX-License-Identifier: MIT
#
# MIT License
#
# Copyright (c) 2024 Matata / silence9527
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
"""绿联社区（club.ugnas.com）自动回复（青龙独立维护版）。

功能清点（相对上游 ugreen_auto_reply.py）：
- 使用 Cookie 登录绿联社区 Discuz 论坛
- 从「功能讨论 / 玩法攻略 / 用户互助」三个板块抓取帖子
- 提取 formhash 后对随机帖子提交回复
- 公开回复文案优先使用一言 HTTPS，失败回退本地语料；dry-run 不请求一言
- 保留上游多风格本地语料作为回退文案
- 移除 ugreen_log.txt 文件写入、QYWX_AM 第三方推送与 30–600 秒默认长等待
- 默认每次仅回复 3 帖（可用 UGREEN_REPLY_COUNT 调高至最多 20），动作间隔默认 2 秒
- 多账号：UGREEN_COOKIE 每行一个 Cookie
- UGREEN_DRY_RUN=1 完全断网预演；青龙通知与 TASK_SUMMARY
"""

from __future__ import annotations

_QL_LOG_TITLE = '绿联社区自动回复'
_QL_LOG_MODE_VARS = ('UGREEN_DRY_RUN',)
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

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import html
import importlib.util
import json
import os
import random
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

CATALOG_ID = "a941733da99ecdb7"
SCRIPT_NAME = "绿联社区自动回复"
SCRIPT_FILENAME = "ugreen_auto_reply.py"
SCRIPT_IDENTITIES = (
    CATALOG_ID,
    SCRIPT_FILENAME,
    "scripts/ugreen_auto_reply.py",
    "candidate.py",
    "output/candidate.py",
    "ugreen",
    SCRIPT_NAME,
)

COOKIE_ENV = "UGREEN_COOKIE"
DRY_RUN_ENV = "UGREEN_DRY_RUN"
TIMEOUT_ENV = "UGREEN_TIMEOUT"
REPLY_COUNT_ENV = "UGREEN_REPLY_COUNT"
ACTION_DELAY_ENV = "UGREEN_ACTION_DELAY_SEC"
LOCAL_TEXT_ENV = "UGREEN_LOCAL_TEXT"

BASE_HOST = "club.ugnas.com"
BASE_URL = "https://club.ugnas.com"
HOME_URL = BASE_URL + "/"
FORMHASH_URL = BASE_URL + "/forum.php?mod=post&action=newthread&fid=10"
HTTP_TIMEOUT = 30
MAX_RESPONSE_BYTES = 1024 * 1024
DEFAULT_REPLY_COUNT = 3
MAX_REPLY_COUNT = 20
DEFAULT_ACTION_DELAY = 2.0
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

FORUM_URLS = {
    "功能讨论": f"{BASE_URL}/forum.php?mod=forumdisplay&fid=10",
    "玩法攻略": f"{BASE_URL}/forum.php?mod=forumdisplay&fid=9",
    "用户互助": f"{BASE_URL}/forum.php?mod=forumdisplay&fid=13",
}

TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}

STATUS_ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}

# 上游多风格语料，仅作一言失败时的本地回退
LOCAL_REPLY_POOL = [
    "这个功能确实值得优化",
    "建议加个远程端口配置选项",
    "我也遇到类似情况，建议官方看看",
    "这个问题我用 Docker 解决了",
    "这个玩法太赞了",
    "学习了新技巧，感谢分享",
    "我也试过这个方法，确实有效",
    "适合新手参考",
    "我也遇到过类似问题",
    "建议检查网络设置",
    "可以试试重启设备",
    "这个方法值得一试",
    "太棒了这个建议！",
    "支持楼主！",
    "功能细节讲得很清楚",
    "希望官方采纳！",
    "感谢分享！我马上试试",
    "这个教程太实用了",
    "赞一个！",
    "我来打卡学习了",
    "大家都好热心！",
    "楼主的问题解决了吗？",
    "欢迎交流",
    "希望你能顺利解决",
    "这个功能让我头秃了",
    "官方快来救命！",
    "我也踩过这个坑",
    "功能不够用，脑洞来凑",
    "这招太骚了！",
    "我抄作业来了",
    "这波操作我给满分",
    "高手在民间啊",
    "我来围观学习了",
    "这个问题我也翻车过",
    "大家都是技术人！",
    "互助区就是温暖",
]

THREAD_HREF_RE = re.compile(
    r'href=["\']([^"\']*thread-(\d+)-\d+-\d+[^"\']*)["\'][^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)
THREAD_TID_RE = re.compile(r"[?&]tid=(\d+)", re.IGNORECASE)
FORMHASH_RE = re.compile(
    r'name=["\']formhash["\']\s+value=["\']([a-fA-F0-9]+)["\']'
    r'|value=["\']([a-fA-F0-9]+)["\']\s+name=["\']formhash["\']'
    r'|formhash=([a-fA-F0-9]+)',
    re.IGNORECASE,
)
USERNAME_PATTERNS = [
    re.compile(r'id=["\']um["\'][^>]*>.*?<strong[^>]*>(.*?)</strong>', re.I | re.S),
    re.compile(r'id=["\']space_nickname["\'][^>]*>(.*?)<', re.I | re.S),
    re.compile(r'class=["\']vwmy["\'][^>]*>.*?<a[^>]*>(.*?)</a>', re.I | re.S),
    re.compile(r'title=["\']访问我的空间["\'][^>]*>(.*?)<', re.I | re.S),
]
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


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


class SafeError(Exception):
    """仅携带可安全打印的说明。"""


def _now() -> datetime:
    return datetime.now().astimezone()


def _clock() -> str:
    return _now().strftime("%H:%M:%S")


def _full_ts() -> str:
    return _now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg: str = "") -> None:
    if msg:
        _ql_log_print(f"[{_clock()}] {msg}", flush=True)
    else:
        print(flush=True)


def env_raw(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    if value is None:
        return default
    return value


def env_truthy(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or str(raw).strip() == "":
        return default
    text = str(raw).strip().lower()
    if text in TRUE_VALUES:
        return True
    if text in FALSE_VALUES:
        return False
    return default


def compact(text: str, limit: int = 160) -> str:
    cleaned = WS_RE.sub(" ", str(text or "")).strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: max(0, limit - 1)] + "…"


def strip_html(text: str) -> str:
    return WS_RE.sub(" ", TAG_RE.sub(" ", html.unescape(text or ""))).strip()


def parse_accounts(raw: str) -> List[str]:
    """每个非空行一个 Cookie；账号之间只用换行分隔。"""
    accounts: List[str] = []
    for line_no, line in enumerate(raw.splitlines(), start=1):
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        if any(ord(ch) < 32 for ch in text):
            raise SafeError(f"第 {line_no} 行 Cookie 含非法控制字符")
        accounts.append(text)
    return accounts


def bounded_float(name: str, default: float, minimum: float, maximum: float) -> float:
    raw = env_raw(name).strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise SafeError(f"{name} 须为数字") from exc
    if value < minimum or value > maximum:
        raise SafeError(f"{name} 须在 {minimum} 到 {maximum} 之间")
    return value


def bounded_int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = env_raw(name).strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise SafeError(f"{name} 须为整数") from exc
    if value < minimum or value > maximum:
        raise SafeError(f"{name} 须在 {minimum} 到 {maximum} 之间")
    return value


def extract_formhash(page: str) -> Optional[str]:
    match = FORMHASH_RE.search(page or "")
    if not match:
        return None
    for group in match.groups():
        if group:
            return group
    return None


def extract_username(page: str) -> str:
    for pattern in USERNAME_PATTERNS:
        match = pattern.search(page or "")
        if not match:
            continue
        name = strip_html(match.group(1))
        if name and name.lower() not in {"登录", "注册", "login"}:
            return name
    return ""


def look_logged_in(page: str) -> bool:
    text = page or ""
    if extract_formhash(text):
        return True
    lowered = text.lower()
    markers = ("退出", "logout", "uid=", "space.php?uid=")
    negative = ("您尚未登录", "请先登录", "需要先登录", "member.php?mod=logging")
    if any(n in text for n in negative) and "退出" not in text:
        return False
    return any(m.lower() in lowered or m in text for m in markers)


def parse_threads(forum_name: str, page: str) -> List[Tuple[str, str, str]]:
    found: Dict[str, Tuple[str, str, str]] = {}
    for match in THREAD_HREF_RE.finditer(page or ""):
        href, tid, title_html = match.group(1), match.group(2), match.group(3)
        title = strip_html(title_html)
        if not tid or not title:
            continue
        if "javascript" in (href or "").lower():
            continue
        found[tid] = (forum_name, tid, title)
    if not found:
        for match in THREAD_TID_RE.finditer(page or ""):
            tid = match.group(1)
            found.setdefault(tid, (forum_name, tid, f"帖子{tid}"))
    return list(found.values())


def reply_success(body: str, status: int) -> Tuple[bool, str]:
    text = body or ""
    lowered = text.lower()
    fail_markers = (
        "errorhandle",
        "您尚未登录",
        "请先登录",
        "需要先登录",
        "抱歉，您没有权限",
        "没有权限进行此操作",
        "验证码",
        "发表受限",
        "两次发表间隔",
        "内容包含敏感词",
        "不能为空",
    )
    for marker in fail_markers:
        if marker.lower() in lowered or marker in text:
            return False, compact(f"业务失败：{marker}", 120)
    success_markers = (
        "succeedhandle_fastpost",
        "succeedhandle",
        "回复发布成功",
        "非常感谢",
        "帖子发布成功",
        "post_reply_succeed",
    )
    for marker in success_markers:
        if marker.lower() in lowered or marker in text:
            return True, "回复成功"
    if status == 200 and ("tid=" in text or "viewthread" in lowered or "pid=" in lowered):
        # Discuz 部分主题返回帖子页且无明确错误文案，视为成功
        if "message_error" not in lowered and "alert_error" not in lowered:
            return True, "回复成功（页面回跳）"
    if 200 <= status < 400:
        return False, f"未识别到明确成功标记（HTTP {status}）"
    return False, f"HTTP {status}"




def configured_reply() -> str:
    value = env_raw(LOCAL_TEXT_ENV)
    if not value.strip():
        return ""
    if len(value) > 280 or any(ord(char) < 32 and char not in "\t\r\n" for char in value):
        raise SafeError("UGREEN_LOCAL_TEXT 需要有效文字，不超过 280 字")
    return value


def http_request(
    url: str,
    *,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    data: Optional[bytes] = None,
    timeout: float = HTTP_TIMEOUT,
    dry_run: bool = False,
    allow_hosts: Tuple[str, ...] = (BASE_HOST,),
    max_bytes: int = MAX_RESPONSE_BYTES,
) -> Dict[str, Any]:
    if dry_run:
        raise SafeError("dry-run 禁止发起网络请求")
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https":
        raise SafeError("仅允许 HTTPS 请求")
    host = parsed.hostname or ""
    if host not in allow_hosts:
        raise SafeError(f"不允许的主机：{host}")
    request = urllib.request.Request(url, data=data, method=method.upper())
    for key, value in (headers or {}).items():
        request.add_header(key, value)
    context = ssl.create_default_context()
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
            status = int(response.getcode())
            raw = response.read(max_bytes + 1)
            final_url = response.geturl()
    except urllib.error.HTTPError as error:
        status = int(error.code)
        try:
            raw = error.read(max_bytes + 1)
        except Exception:
            raw = b""
        finally:
            try:
                error.close()
            except Exception:
                pass
        final_url = url
    except Exception as exc:
        raise SafeError(f"网络请求失败：{exc.__class__.__name__}") from None
    if len(raw) > max_bytes:
        raise SafeError("响应过大，已中止解析")
    text = raw.decode("utf-8", errors="replace")
    return {"status": status, "text": text, "url": final_url}


def fetch_public_text(*, dry_run: bool, timeout: float) -> Tuple[str, str]:
    configured = configured_reply()
    if configured:
        return configured, "显式配置"
    text, error = random_text(LOCAL_REPLY_POOL, dry_run=dry_run, timeout=min(timeout, 8.0))
    return text, "dry-run-local" if dry_run else "local-fallback" if error else "一言"



def _notify_global_mode() -> str:
    raw = env_raw("QINGLONG_NOTIFY", "auto").strip().lower()
    if raw in {"", "auto"}:
        return "auto"
    if raw in TRUE_VALUES:
        return "enabled"
    if raw in FALSE_VALUES:
        return "disabled"
    return "auto"


def _script_selectors() -> Optional[List[str]]:
    raw = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if raw is None:
        return None
    if raw.strip() == "":
        return []
    parts = re.split(r"[\s,;]+", raw.strip())
    return [p for p in parts if p]


def _selector_match(selector: str) -> bool:
    sel = selector.strip()
    if not sel:
        return False
    if sel == "*":
        return True
    candidates = {c.lower() for c in SCRIPT_IDENTITIES}
    sel_l = sel.lower()
    if sel_l in candidates:
        return True
    for identity in SCRIPT_IDENTITIES:
        if _ql_notify_fnmatch.fnmatch(identity.lower(), sel_l):
            return True
    return False


def _should_notify() -> bool:
    mode = _notify_global_mode()
    if mode == "disabled":
        return False
    if mode == "enabled":
        return True
    selectors = _script_selectors()
    if selectors is None:
        return True
    if not selectors:
        return False
    return any(_selector_match(s) for s in selectors)


def _load_notify_send():
    try:
        from notify import send as notify_send  # type: ignore

        return notify_send
    except Exception:
        pass
    candidates: List[str] = []
    custom = env_raw("QINGLONG_NOTIFY_DIR").strip()
    if custom:
        candidates.append(os.path.join(custom, "notify.py"))
    candidates.extend(
        [
            "/ql/data/scripts/notify.py",
            "/ql/scripts/notify.py",
        ]
    )
    for path in candidates:
        try:
            if not os.path.isfile(path):
                continue
            spec = importlib.util.spec_from_file_location("ql_notify_mod", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            if callable(send):
                return send
        except Exception:
            continue
    return None


def send_notification(title: str, content: str) -> str:
    if not _should_notify():
        return "skipped"
    send = _load_notify_send()
    if send is None:
        log(f"{STATUS_ICONS['warning']} 未找到可用 notify.py，跳过通知并保留业务退出码")
        return "unavailable"
    try:
        send(title, content)
        return "sent"
    except Exception:
        log(f"{STATUS_ICONS['warning']} 通知发送失败，已忽略并保留业务退出码")
        return "failed"


class UgreenClient:
    def __init__(self, cookie: str, timeout: float, dry_run: bool = False):
        self.cookie = cookie
        self.timeout = timeout
        self.dry_run = dry_run
        self.headers = {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Cookie": cookie,
            "Referer": HOME_URL,
        }

    def get(self, url: str) -> Dict[str, Any]:
        return http_request(
            url,
            method="GET",
            headers=self.headers,
            timeout=self.timeout,
            dry_run=self.dry_run,
            allow_hosts=(BASE_HOST,),
        )

    def post_form(self, url: str, form: Dict[str, str]) -> Dict[str, Any]:
        body = urllib.parse.urlencode(form).encode("utf-8")
        headers = dict(self.headers)
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        headers["Origin"] = BASE_URL
        return http_request(
            url,
            method="POST",
            headers=headers,
            data=body,
            timeout=self.timeout,
            dry_run=self.dry_run,
            allow_hosts=(BASE_HOST,),
        )

    def fetch_identity_and_formhash(self) -> Tuple[str, str]:
        home = self.get(HOME_URL)
        username = extract_username(home["text"])
        if not look_logged_in(home["text"]):
            raise SafeError("Cookie 无效或未登录绿联社区")
        formhash = extract_formhash(home["text"])
        if not formhash:
            page = self.get(FORMHASH_URL)
            formhash = extract_formhash(page["text"])
            if not username:
                username = extract_username(page["text"])
        if not formhash:
            raise SafeError("未能提取 formhash")
        return username, formhash

    def list_threads(self) -> List[Tuple[str, str, str]]:
        threads: List[Tuple[str, str, str]] = []
        seen = set()
        for name, url in FORUM_URLS.items():
            page = self.get(url)
            if page["status"] >= 400:
                raise SafeError(f"获取板块【{name}】失败 HTTP {page['status']}")
            batch = parse_threads(name, page["text"])
            for item in batch:
                if item[1] in seen:
                    continue
                seen.add(item[1])
                threads.append(item)
        return threads

    def reply(self, tid: str, message: str, formhash: str) -> Tuple[bool, str]:
        url = (
            f"{BASE_URL}/forum.php?mod=post&action=reply&tid={urllib.parse.quote(tid)}"
            "&replysubmit=yes&infloat=yes&handlekey=fastpost"
        )
        form = {
            "message": message,
            "formhash": formhash,
            "posttime": str(int(time.time())),
        }
        result = self.post_form(url, form)
        return reply_success(result["text"], result["status"])


def action_delay(seconds: float, dry_run: bool) -> None:
    if dry_run or seconds <= 0:
        return
    time.sleep(seconds)


def empty_stats() -> Dict[str, int]:
    return {
        "success": 0,
        "alreadyComplete": 0,
        "skipped": 0,
        "failed": 0,
    }


def run_account(
    index: int,
    total: int,
    cookie: str,
    *,
    dry_run: bool,
    timeout: float,
    reply_count: int,
    delay_sec: float,
) -> Dict[str, Any]:
    started = time.monotonic()
    identity = f"账号{index}"
    stats = empty_stats()
    messages: List[str] = []

    def mark(state: str) -> None:
        if state in stats:
            stats[state] += 1
        else:
            stats["failed"] += 1

    def stage(num: int, title: str, state: str, detail: str) -> None:
        icon = STATUS_ICONS.get(state, STATUS_ICONS["failure"])
        log(f"阶段{num} {title}：{icon} {detail}")
        mark(state)
        messages.append(f"{title}:{detail}")

    log(f"—— 账号 {index}/{total}（{identity}）——")

    if not cookie:
        stage(1, "校验Cookie", "failure", "Cookie 为空")
        elapsed = time.monotonic() - started
        log(
            f"账号统计：总任务 {sum(stats.values())}，成功 {stats['success']}，"
            f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，"
            f"失败 {stats['failed']}，耗时 {elapsed:.2f}秒"
        )
        return {
            "ok": False,
            "identity": identity,
            "status": "failure",
            "message": "Cookie 为空",
            "stats": stats,
            "replies_ok": 0,
            "replies_fail": 0,
        }

    if dry_run:
        stage(1, "校验Cookie", "success", "dry-run 跳过真实登录校验")
        stage(2, "提取formhash", "success", "dry-run 跳过 formhash 提取")
        stage(3, "抓取帖子列表", "success", f"dry-run 模拟抓取 {len(FORUM_URLS)} 个板块")
        planned = reply_count
        reply_ok = 0
        for i in range(planned):
            _, source = fetch_public_text(dry_run=True, timeout=timeout)
            stage(
                4 + i,
                f"回复帖子({i + 1}/{planned})",
                "success",
                f"dry-run 使用{source}文案，未提交",
            )
            reply_ok += 1
        elapsed = time.monotonic() - started
        log(
            f"账号统计：总任务 {sum(stats.values())}，成功 {stats['success']}，"
            f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，"
            f"失败 {stats['failed']}，耗时 {elapsed:.2f}秒"
        )
        return {
            "ok": True,
            "identity": identity,
            "status": "dry-run-success",
            "message": "断网预演通过",
            "stats": stats,
            "replies_ok": reply_ok,
            "replies_fail": 0,
        }

    client = UgreenClient(cookie, timeout=timeout, dry_run=False)
    try:
        t0 = time.monotonic()
        username, formhash = client.fetch_identity_and_formhash()
        if username:
            identity = username
            log(f"公开身份: {username}")
        stage(
            1,
            "校验登录",
            "success",
            f"已登录（耗时 {time.monotonic() - t0:.2f}秒）",
        )
        stage(2, "提取formhash", "success", "已获取 formhash")
    except SafeError as exc:
        stage(1, "校验登录", "failure", str(exc))
        elapsed = time.monotonic() - started
        log(
            f"账号统计：总任务 {sum(stats.values())}，成功 {stats['success']}，"
            f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，"
            f"失败 {stats['failed']}，耗时 {elapsed:.2f}秒"
        )
        return {
            "ok": False,
            "identity": identity,
            "status": "failure",
            "message": str(exc),
            "stats": stats,
            "replies_ok": 0,
            "replies_fail": 0,
        }

    try:
        t0 = time.monotonic()
        threads = client.list_threads()
        stage(
            3,
            "抓取帖子列表",
            "success",
            f"共 {len(threads)} 个候选帖（耗时 {time.monotonic() - t0:.2f}秒）",
        )
    except SafeError as exc:
        stage(3, "抓取帖子列表", "failure", str(exc))
        elapsed = time.monotonic() - started
        log(
            f"账号统计：总任务 {sum(stats.values())}，成功 {stats['success']}，"
            f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，"
            f"失败 {stats['failed']}，耗时 {elapsed:.2f}秒"
        )
        return {
            "ok": False,
            "identity": identity,
            "status": "failure",
            "message": str(exc),
            "stats": stats,
            "replies_ok": 0,
            "replies_fail": 0,
        }

    if not threads:
        stage(4, "回复帖子", "failure", "未获取到任何帖子")
        elapsed = time.monotonic() - started
        log(
            f"账号统计：总任务 {sum(stats.values())}，成功 {stats['success']}，"
            f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，"
            f"失败 {stats['failed']}，耗时 {elapsed:.2f}秒"
        )
        return {
            "ok": False,
            "identity": identity,
            "status": "failure",
            "message": "未获取到任何帖子",
            "stats": stats,
            "replies_ok": 0,
            "replies_fail": 0,
        }

    planned = min(reply_count, len(threads))
    selected = random.sample(threads, planned) if planned < len(threads) else list(threads)
    reply_ok = 0
    reply_fail = 0
    for i, (forum_name, tid, title) in enumerate(selected):
        stage_num = 4 + i
        text, source = fetch_public_text(dry_run=False, timeout=timeout)
        try:
            t0 = time.monotonic()
            ok, detail = client.reply(tid, text, formhash)
            cost = time.monotonic() - t0
            title_brief = compact(title, 24) or tid
            if ok:
                reply_ok += 1
                stage(
                    stage_num,
                    f"回复帖子({i + 1}/{planned})",
                    "success",
                    f"【{forum_name}】{title_brief} / {source} / {detail}（{cost:.2f}秒）",
                )
            else:
                reply_fail += 1
                stage(
                    stage_num,
                    f"回复帖子({i + 1}/{planned})",
                    "failure",
                    f"【{forum_name}】{title_brief} / {detail}（{cost:.2f}秒）",
                )
        except SafeError as exc:
            reply_fail += 1
            stage(
                stage_num,
                f"回复帖子({i + 1}/{planned})",
                "failure",
                str(exc),
            )
        if i + 1 < planned:
            action_delay(delay_sec, dry_run=False)

    elapsed = time.monotonic() - started
    account_ok = reply_ok > 0 and reply_fail == 0
    if reply_ok > 0 and reply_fail > 0:
        status = "partial-failure"
        message = f"部分回复成功 {reply_ok}/{planned}"
        account_ok = False
    elif account_ok:
        status = "success"
        message = f"全部回复成功 {reply_ok}/{planned}"
    else:
        status = "failure"
        message = f"回复失败 {reply_fail}/{planned}"

    log(
        f"账号统计：总任务 {sum(stats.values())}，成功 {stats['success']}，"
        f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，"
        f"失败 {stats['failed']}，耗时 {elapsed:.2f}秒"
    )
    return {
        "ok": account_ok,
        "identity": identity,
        "status": status,
        "message": message,
        "stats": stats,
        "replies_ok": reply_ok,
        "replies_fail": reply_fail,
    }


def print_task_summary(payload: Dict[str, Any]) -> None:
    _ql_log_print("TASK_SUMMARY=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")))


def main() -> int:
    started_at = _full_ts()
    mono_start = time.monotonic()
    dry_run = env_truthy(DRY_RUN_ENV, False)
    notify_status = "skipped"

    log("=" * 62)
    log(f"任务：{SCRIPT_NAME}")
    log(f"开始时间：{started_at}")
    log(f"运行模式：{'dry-run（完全断网预演）' if dry_run else 'live'}")
    log("=" * 62)

    try:
        timeout = bounded_float(TIMEOUT_ENV, float(HTTP_TIMEOUT), 5.0, 120.0)
        reply_count = bounded_int(REPLY_COUNT_ENV, DEFAULT_REPLY_COUNT, 1, MAX_REPLY_COUNT)
        delay_sec = bounded_float(ACTION_DELAY_ENV, DEFAULT_ACTION_DELAY, 0.0, 60.0)
        configured_reply()
        accounts = parse_accounts(env_raw(COOKIE_ENV))
    except SafeError as exc:
        log(f"{STATUS_ICONS['failure']} 配置错误：{exc}")
        footer, _ = random_text(dry_run=True)
        notify_status = send_notification(
            SCRIPT_NAME,
            f"配置错误\n原因：{exc}\n模式：{'dry-run' if dry_run else 'live'}\n{footer}",
        )
        summary = {
            "catalogId": CATALOG_ID,
            "script": SCRIPT_FILENAME,
            "status": "configuration-error",
            "exitCode": 2,
            "accountTotal": 0,
            "accountSuccess": 0,
            "accountFailed": 0,
            "accountStatistics": {"total": 0, "success": 0, "dryRunPassed": 0, "failed": 0},
            "taskStatistics": {"total": 0, "success": 0, "dryRunChecks": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0},
            "mode": "dry-run" if dry_run else "live",
            "dryRun": dry_run,
            "notifyStatus": notify_status,
            "message": str(exc),
            "finishedAt": _full_ts(),
        }
        print_task_summary(summary)
        print(footer, flush=True)
        return 2

    if not accounts:
        msg = f"未配置必填环境变量 {COOKIE_ENV}"
        log(f"{STATUS_ICONS['failure']} {msg}")
        footer, _ = random_text(dry_run=True)
        notify_status = send_notification(
            SCRIPT_NAME,
            f"配置错误\n原因：{msg}\n模式：{'dry-run' if dry_run else 'live'}\n{footer}",
        )
        summary = {
            "catalogId": CATALOG_ID,
            "script": SCRIPT_FILENAME,
            "status": "configuration-error",
            "exitCode": 2,
            "accountTotal": 0,
            "accountSuccess": 0,
            "accountFailed": 0,
            "accountStatistics": {"total": 0, "success": 0, "dryRunPassed": 0, "failed": 0},
            "taskStatistics": {"total": 0, "success": 0, "dryRunChecks": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0},
            "mode": "dry-run" if dry_run else "live",
            "dryRun": dry_run,
            "notifyStatus": notify_status,
            "message": msg,
            "finishedAt": _full_ts(),
        }
        print_task_summary(summary)
        print(footer, flush=True)
        return 2

    log(f"账号数量：{len(accounts)}")
    log(f"计划每账号回复数：{reply_count}（上限 {MAX_REPLY_COUNT}）")
    if not dry_run:
        log(f"动作间隔：{delay_sec} 秒")

    results: List[Dict[str, Any]] = []
    for idx, cookie in enumerate(accounts, start=1):
        result = run_account(
            idx,
            len(accounts),
            cookie,
            dry_run=dry_run,
            timeout=timeout,
            reply_count=reply_count,
            delay_sec=delay_sec,
        )
        results.append(result)

    success_count = sum(1 for item in results if item.get("ok"))
    failed_count = len(results) - success_count
    reply_ok_total = sum(int(item.get("replies_ok") or 0) for item in results)
    reply_fail_total = sum(int(item.get("replies_fail") or 0) for item in results)
    task_statistics = {key: sum((item.get("stats") or {}).get(key, 0) for item in results)
                       for key in ("success", "alreadyComplete", "skipped", "failed")}
    task_statistics["total"] = sum(task_statistics.values())
    task_statistics["dryRunChecks"] = task_statistics["success"] if dry_run else 0
    if dry_run:
        task_statistics["success"] = 0
    elapsed = time.monotonic() - mono_start
    finished_at = _full_ts()

    if dry_run and failed_count == 0:
        final_status = "dry-run"
        exit_code = 0
        final_icon = STATUS_ICONS["success"]
        final_text = "dry-run 预演成功"
    elif failed_count == 0:
        final_status = "success"
        exit_code = 0
        final_icon = STATUS_ICONS["success"]
        final_text = "全部账号成功"
    elif success_count == 0:
        final_status = "failure"
        exit_code = 1
        final_icon = STATUS_ICONS["failure"]
        final_text = "全部账号失败"
    else:
        final_status = "partial-failure"
        exit_code = 1
        final_icon = STATUS_ICONS["warning"]
        final_text = "部分账号失败"

    log("-" * 62)
    log(
        f"任务统计：账号成功 {success_count}/{len(accounts)}，失败 {failed_count}；"
        f"{'回复预演' if dry_run else '回复成功'} {reply_ok_total}，回复失败 {reply_fail_total}；"
        f"总耗时 {elapsed:.2f}秒"
    )
    for item in results:
        icon = STATUS_ICONS["success"] if item.get("ok") else STATUS_ICONS["failure"]
        log(f"  {icon} {item.get('identity')}: {item.get('message')}")
    log(f"完成时间：{finished_at}")

    body_lines = [
        f"模式：{'dry-run' if dry_run else 'live'}",
        f"账号总数：{len(accounts)}",
        f"成功：{success_count}",
        f"失败：{failed_count}",
        f"{'回复预演' if dry_run else '回复成功'}：{reply_ok_total}",
        f"回复失败：{reply_fail_total}",
        f"结果：{final_text}",
    ]
    for item in results:
        body_lines.append(f"- {item.get('identity')}: {item.get('message')}")
    footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notify_status = send_notification(SCRIPT_NAME, "\n".join([*body_lines, footer]))
    log(f"通知状态：{notify_status}")
    log(f"最终状态：{final_icon} {final_text}")

    summary = {
        "catalogId": CATALOG_ID,
        "script": SCRIPT_FILENAME,
        "status": "dry-run" if dry_run and exit_code == 0 else final_status,
        "exitCode": exit_code,
        "accountTotal": len(accounts),
        "accountSuccess": success_count,
        "accountFailed": failed_count,
        "accountStatistics": {"total": len(accounts), "success": 0 if dry_run else success_count,
                              "dryRunPassed": success_count if dry_run else 0, "failed": failed_count},
        "taskStatistics": task_statistics,
        "mode": "dry-run" if dry_run else "live",
        "replySuccess": 0 if dry_run else reply_ok_total,
        "replyPreview": reply_ok_total if dry_run else 0,
        "replyFailed": reply_fail_total,
        "dryRun": dry_run,
        "notifyStatus": notify_status,
        "elapsedSeconds": round(elapsed, 2),
        "finishedAt": finished_at,
    }
    print_task_summary(summary)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
