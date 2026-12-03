#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 百度知道签到
# cron: 30 10 * * *
# SPDX-License-Identifier: MIT
# Copyright (c) 2017 YingJieGUP
# Derived from gyje/BD_zhidao_qiandao main.py
# commit 3cb56d598f029deb2905b287a516050854b95e51 (MIT).
# Source SHA256: b04a2cee447d709028d91b3f77344609df629ebbb91fbf5f337dc3b50e8e69d9
# MIT License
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
"""百度知道每日签到（青龙维护版）。

参数获取：登录本人百度知道（zhidao.baidu.com），从浏览器开发者工具本站请求
复制完整 Cookie 请求头值（不含 Cookie: 前缀），写入青龙环境变量 BD_ZHIDAO_COOKIE。
每个非空行一个账号；不以 &、@ 或其他符号分隔账号。
上游计划每日 10:30；青龙订阅使用 cron 30 10 * * *。
BD_ZHIDAO_DRY_RUN=1 完全断网预演；QINGLONG_NOTIFY=0 关闭通知。
仅标准库实现 HTTP；不依赖 schedule 常驻循环、私有仓库或外部可执行文件。
无发帖、评论、分享或额外奖励任务。
"""

from __future__ import annotations

_QL_LOG_TITLE = '百度知道签到'
_QL_LOG_MODE_VARS = ('BD_ZHIDAO_DRY_RUN',)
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

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import fnmatch
import importlib
import importlib.util
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

TITLE = "百度知道签到"
CATALOG_ID = "51f65d9bd2e5a68f"
SIGN_URL = "https://zhidao.baidu.com/msubmit/signin"
SIGNINFO_REFERER = "https://zhidao.baidu.com/mmisc/signinfo"
HOST = "zhidao.baidu.com"
USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 9_1 like Mac OS X) "
    "AppleWebKit/601.1.46 (KHTML, like Gecko) Version/9.0 Mobile/13B143 Safari/601.1"
)
MAX_RESPONSE_BYTES = 262144
HTTP_TIMEOUT = 20
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
NOTIFY_IDENTITIES = (
    CATALOG_ID,
    "scripts/bd_zhidao_qiandao.py",
    "bd_zhidao_qiandao.py",
    "bd_zhidao_qiandao",
    "output/candidate.py",
    "candidate.py",
)
TZ_BJ = timezone(timedelta(hours=8))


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


class ConfigError(ValueError):
    """可安全展示的配置错误。"""


class ApiError(RuntimeError):
    """已脱敏的传输或响应错误。"""


class SameHostHttpsRedirect(urllib.request.HTTPRedirectHandler):
    """禁止携带 Cookie 跟随到非 HTTPS 或异站地址。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urllib.parse.urlsplit(newurl)
        if parsed.scheme.lower() != "https" or (parsed.hostname or "").lower() != HOST:
            raise ApiError("拒绝把账号凭据重定向到非目标 HTTPS 主机")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPENER = urllib.request.build_opener(SameHostHttpsRedirect())


def now_bj() -> datetime:
    return datetime.now(TZ_BJ)


def clock() -> str:
    return now_bj().strftime("%H:%M:%S")


def log(message: str) -> None:
    _ql_log_print(f"[{clock()}] {message}", flush=True)


def enabled(name: str, default: str = "0") -> bool:
    return os.getenv(name, default).strip().lower() in TRUE_VALUES


def notification_enabled() -> bool:
    mode = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode in FALSE_VALUES:
        return False
    if mode in TRUE_VALUES:
        return True
    if mode not in {"", "auto"}:
        log("⚠️ QINGLONG_NOTIFY 值无效，为避免意外外发通知，本次不发送")
        return False
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return True
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "")
    selectors = [item.lower() for item in re.split(r"[,;\s]+", selection.strip()) if item]
    return any(
        selector == "*"
        or any(fnmatch.fnmatch(identity.lower(), selector) for identity in NOTIFY_IDENTITIES)
        for selector in selectors
    )


def parse_accounts(raw: str) -> list[str]:
    return [line.strip() for line in raw.splitlines() if line.strip()]


def validate_cookie(cookie: str, index: int) -> None:
    if "=" not in cookie:
        raise ConfigError(f"账号{index} Cookie 格式无效：缺少键值对")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cookie):
        raise ConfigError(f"账号{index} Cookie 含非法控制字符")
    try:
        cookie.encode("latin-1")
    except UnicodeEncodeError as exc:
        raise ConfigError(f"账号{index} Cookie 编码无效") from exc
    lowered = cookie.lower()
    if "复制cookie" in cookie or lowered in {"cookie", "your_cookie", "bduss"}:
        raise ConfigError(f"账号{index} 仍是占位凭据，请填入本人 Cookie")


def secret_fragments(cookie: str) -> list[str]:
    parts = [cookie]
    for item in cookie.split(";"):
        item = item.strip()
        if "=" in item:
            value = item.split("=", 1)[1].strip()
            if value:
                parts.append(value)
    return [part for part in parts if part]


def redact(text: object, secrets: list[str], limit: int = 180) -> str:
    value = str(text or "")
    for secret in sorted(secrets, key=len, reverse=True):
        if secret:
            value = value.replace(secret, "[凭据已隐藏]")
    value = re.sub(r"(?i)(bduss|stoken|baiduid|cookie|token)=([^;\s&]+)", r"\1=[凭据已隐藏]", value)
    value = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", value)
    value = re.sub(r"[\x00-\x1f\x7f]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value[:limit]


def extract_identity(payload: dict[str, Any], secrets: list[str]) -> Optional[str]:
    sources: list[Any] = [payload]
    data = payload.get("data")
    if isinstance(data, dict):
        sources.append(data)
    elif isinstance(data, list):
        sources.extend(item for item in data if isinstance(item, dict))
    for source in sources:
        if not isinstance(source, dict):
            continue
        for field in (
            "nickname",
            "nickName",
            "uname",
            "username",
            "userName",
            "displayName",
            "display_name",
            "name",
            "uid",
            "uk",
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
                if re.fullmatch(r"[0-9a-fA-F]{32,}", text):
                    continue
                return text.replace("\r", " ").replace("\n", " ")
    return None


def sign_url() -> str:
    return f"{SIGN_URL}?random={random.random()}"


def post_signin(cookie: str) -> dict[str, Any]:
    body = urllib.parse.urlencode({"ssid": "", "cifr": ""}).encode("utf-8")
    headers = {
        "Accept": "application/json",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Connection": "keep-alive",
        "Content-Type": "application/x-www-form-urlencoded",
        "Cookie": cookie,
        "Host": HOST,
        "Origin": "https://zhidao.baidu.com",
        "Referer": SIGNINFO_REFERER,
        "User-Agent": USER_AGENT,
        "X-ik-ssl": "1",
        "X-Requested-With": "XMLHttpRequest",
    }
    request = urllib.request.Request(sign_url(), data=body, headers=headers, method="POST")
    try:
        with OPENER.open(request, timeout=HTTP_TIMEOUT) as response:
            status = int(getattr(response, "status", 200) or 200)
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise ApiError(f"HTTP 状态异常（{exc.code}）") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ApiError("网络请求失败或超时") from None
    if status < 200 or status >= 300:
        raise ApiError(f"HTTP 状态异常（{status}）")
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ApiError("响应超过安全大小限制")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
        raise ApiError("响应不是有效 JSON") from None
    if not isinstance(payload, dict):
        raise ApiError("响应结构无效")
    return payload


def evaluate_signin(payload: dict[str, Any], secrets: list[str]) -> tuple[bool, str, str, Optional[str]]:
    """返回 (ok, status, message, identity)。仅在明确业务成功时 ok=True。"""
    identity = extract_identity(payload, secrets)
    errno = payload.get("errno")
    if errno is None:
        errno = payload.get("errNo")
    if errno is None:
        errno = payload.get("err_no")
    errmsg = payload.get("errmsg")
    if errmsg is None:
        errmsg = payload.get("errMsg")
    if errmsg is None:
        errmsg = payload.get("msg")
    errmsg_text = redact(errmsg, secrets) if errmsg is not None else ""

    already_markers = ("已签到", "已经签到", "今日已签", "重复签到", "signed")
    success_markers = ("成功", "success", "ok", "签到成功")
    auth_markers = ("登录", "登陆", "未登录", "cookie", "过期", "失效", "非法")

    already = any(marker.lower() in errmsg_text.lower() for marker in already_markers)
    auth_failed = any(marker.lower() in errmsg_text.lower() for marker in auth_markers)

    if errno in (0, "0") or errno is True:
        if already:
            return True, "already", "今日已签到", identity
        if not errmsg_text or any(marker.lower() in errmsg_text.lower() for marker in success_markers):
            return True, "success", "签到成功（errno=0）", identity
        if auth_failed:
            return False, "failure", "凭据失效或未登录", identity
        # errno=0 但文案未知：仍视为业务成功（百度常见约定）
        return True, "success", "签到成功（errno=0）", identity

    if already:
        return True, "already", "今日已签到", identity
    if auth_failed:
        return False, "failure", "凭据失效或未登录", identity
    if errno is None:
        return False, "failure", "缺少明确业务成功字段（errno）", identity
    return False, "failure", f"签到未确认成功（errno={redact(errno, secrets, 40)}）", identity


def notify_summary(body: str, dry_run: bool) -> str:
    if not notification_enabled():
        log("阶段 3 通知：⏭️ 已由 QINGLONG_NOTIFY 关闭")
        return "disabled"
    if dry_run:
        log("阶段 3 通知：⏭️ 断网预演，已生成脱敏摘要，未加载通知组件")
        _ql_log_print(body, flush=True)
        return "dry-run"
    try:
        module = importlib.import_module("notify")
        sender = getattr(module, "send", None)
        if callable(sender):
            sender(TITLE, body)
            log("阶段 3 通知：✅ 已通过 notify.py 推送")
            return "sent"
    except Exception:
        pass
    paths: list[Path] = []
    configured = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if configured:
        paths.append(Path(configured) / "notify.py")
    paths.extend([Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")])
    for path in paths:
        try:
            if not path.is_file():
                continue
            spec = importlib.util.spec_from_file_location("qinglong_notify_bd_zhidao", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if not callable(sender):
                continue
            sender(TITLE, body)
            log("阶段 3 通知：✅ 已通过 notify.py 推送")
            return "sent"
        except Exception:
            continue
    log("阶段 3 通知：⚠️ 通知助手不可用或发送失败，保留业务退出码")
    return "unavailable"


def run_account(index: int, cookie: str, dry_run: bool) -> dict[str, Any]:
    started = time.monotonic()
    secrets = secret_fragments(cookie)
    log(f"账号 {index} 阶段 1：凭据已读取（隐藏）")
    try:
        validate_cookie(cookie, index)
    except ConfigError as exc:
        elapsed = round(time.monotonic() - started, 3)
        log(f"账号 {index} 阶段 1：❌ {exc}")
        counts = {"success": 0, "already": 0, "skipped": 0, "failure": 1}
        log(
            f"账号 {index} 统计：总任务 1；成功 0；已完成 0；跳过 0；失败 1；耗时 {elapsed:.2f}s"
        )
        return {
            "account": index,
            "ok": False,
            "status": "failure",
            "message": str(exc),
            "identity": None,
            "tasks": counts,
            "elapsedSeconds": elapsed,
        }

    if dry_run:
        elapsed = round(time.monotonic() - started, 3)
        message = "DRY_RUN_OK：配置预演通过，未发起网络请求、未执行签到"
        log(f"账号 {index} 阶段 2：⏭️ {message}；耗时 {elapsed:.2f}s")
        counts = {"success": 0, "already": 0, "skipped": 1, "failure": 0}
        log(
            f"账号 {index} 统计：总任务 1；成功 0；已完成 0；跳过 1；失败 0；耗时 {elapsed:.2f}s"
        )
        return {
            "account": index,
            "ok": True,
            "status": "skipped",
            "message": message,
            "identity": None,
            "tasks": counts,
            "elapsedSeconds": elapsed,
        }

    request_started = time.monotonic()
    try:
        payload = post_signin(cookie)
        ok, status, message, identity = evaluate_signin(payload, secrets)
    except ApiError as exc:
        ok, status, message, identity = False, "failure", str(exc), None
    request_elapsed = time.monotonic() - request_started
    icon = "✅" if ok and status == "success" else "☑️" if ok and status == "already" else "❌"
    log(f"账号 {index} 阶段 2：{icon} {message}；耗时 {request_elapsed:.2f}s")
    if identity:
        log(f"账号 {index} 身份：{identity}")
    counts = {
        "success": int(status == "success"),
        "already": int(status == "already"),
        "skipped": 0,
        "failure": int(not ok),
    }
    elapsed = round(time.monotonic() - started, 3)
    log(
        f"账号 {index} 统计：总任务 1；成功 {counts['success']}；已完成 {counts['already']}；"
        f"跳过 {counts['skipped']}；失败 {counts['failure']}；耗时 {elapsed:.2f}s"
    )
    return {
        "account": index,
        "ok": ok,
        "status": status,
        "message": message,
        "identity": identity,
        "tasks": counts,
        "elapsedSeconds": elapsed,
    }


def main() -> int:
    started = time.monotonic()
    dry_run = enabled("BD_ZHIDAO_DRY_RUN")
    accounts = parse_accounts(os.getenv("BD_ZHIDAO_COOKIE", ""))
    _ql_log_print(f"══════════ {TITLE} ══════════", flush=True)
    log(
        f"阶段 0 任务横幅：🚀 开始时间 {now_bj():%Y-%m-%d %H:%M:%S %z}；"
        f"模式 {'断网预演' if dry_run else '正式运行'}；账号数 {len(accounts)}"
    )
    results: list[dict[str, Any]] = []
    if not accounts:
        log("阶段 1 配置：❌ 未配置必填 BD_ZHIDAO_COOKIE；每个非空行一个账号 Cookie")
    for index, cookie in enumerate(accounts, 1):
        results.append(run_account(index, cookie, dry_run))

    passed = sum(1 for item in results if item["ok"])
    failed = len(results) - passed
    exit_code = 0 if accounts and failed == 0 else 1
    if not accounts:
        status = "configuration-error"
    elif failed == 0 and dry_run:
        status = "dry-run"
    elif failed == 0:
        status = "success"
    elif passed:
        status = "partial-failure"
    else:
        status = "failure"
    totals = {
        key: sum(item["tasks"][key] for item in results)
        for key in ("success", "already", "skipped", "failure")
    }
    body = (
        f"状态：{status}；账号总数：{len(accounts)}；成功数：{passed}；失败数：{failed}。"
        f"子任务：成功 {totals['success']}，已完成 {totals['already']}，"
        f"跳过 {totals['skipped']}，失败 {totals['failure']}。"
    )
    if not accounts:
        body += " 配置错误：缺少 BD_ZHIDAO_COOKIE。"
    if dry_run:
        body += " 断网预演，未进行真实签到。"
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification = notify_summary((body + "\n" + _ql_run_footer), dry_run)
    _ql_log_print("────────────────────────────────", flush=True)
    log(f"最终统计：{body}；总耗时 {time.monotonic() - started:.2f}s")
    log(
        f"任务结束：完成时间 {now_bj():%Y-%m-%d %H:%M:%S %z}；"
        f"通知状态 {notification}；最终状态 {status}；退出码 {exit_code}"
    )
    summary = {
        "task": TITLE,
        "catalogId": CATALOG_ID,
        "mode": "dry-run" if dry_run else "live",
        "status": status,
        "accounts": len(accounts),
        "success": passed,
        "failure": failed,
        "tasks": totals,
        "results": [
            {
                "account": item["account"],
                "ok": item["ok"],
                "status": item["status"],
                "identity": item["identity"],
                "tasks": item["tasks"],
                "elapsedSeconds": item["elapsedSeconds"],
            }
            for item in results
        ],
        "notification": notification,
        "elapsedSeconds": round(time.monotonic() - started, 3),
        "exitCode": exit_code,
    }
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
