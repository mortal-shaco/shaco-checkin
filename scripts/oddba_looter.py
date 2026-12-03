#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: ODDBA社区签到与任务领取
# cron: 21 0,12 * * *
#
# 来源：andywang425/oddba-looter src/oddba_looter/（MIT）
# https://github.com/andywang425/oddba-looter
# 提交：f40b923ca7ae06113df70e4c1dcdaa75aee56c65
#
# SPDX-License-Identifier: MIT
#
# MIT License
#
# Copyright (c) 2026 andywang425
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
"""ODDBA（sns.oddba.cn）每日签到、累签宝箱与每日任务奖励领取（青龙独立维护版）。

功能清点（相对上游 oddba-looter）：
- 账号密码登录并校验页头 is_login
- 每日签到（已签到视为已完成成功）
- 领取累签宝箱
- 领取每日任务中 status=claimable 且未 claimed 的奖励
- 不自动点赞、评论、发帖、打赏、签到心情；不处理成长任务；不补签
- 去掉项目根 .env、磁盘会话缓存、loguru/curl_cffi/dotenv 仓库依赖
- 多账号：每行「用户名|密码」，仅在首个竖线处分割；兼容 ODDBA_USERNAME+ODDBA_PASSWORD
- ODDBA_DRY_RUN=1 完全断网预演；通知遵循 QINGLONG_NOTIFY 策略

建议 Cron：30 0,12 * * *（与上游 Linux 定时示例一致）。
"""
from __future__ import annotations

_QL_LOG_TITLE = 'ODDBA社区签到与任务领取'
_QL_LOG_MODE_VARS = ('ODDBA_DRY_RUN',)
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

import http.cookiejar
import importlib
import importlib.util
import json
import os
import re
import sys
import time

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
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

TITLE = "ODDBA社区签到与任务领取"
CATALOG_ID = "d4d9e489b3cac0c4"
BASE_URL = "https://sns.oddba.cn"
COOKIE_DOMAIN = "sns.oddba.cn"
TOKEN_COOKIE = "lightsns_token"
HOME_PAGE = BASE_URL + "/"
SIGN_PAGE = BASE_URL + "/sign"
TASK_PAGE = BASE_URL + "/task-center"
LOGIN_ACTION = "/api/user/login"
HEADER_ACTION = "/api/pc/header/index"
SIGN_INIT = "/module/pc/page/jinsom-pc-page-default-sign/init"
SIGN_ACTION = "/api/user/checkin"
SIGN_TREASURE_ACTION = "/api/user/checkin-treasure"
TASK_INIT = "/api/task-center/init"
TASK_ACTION = "/api/task-center/claim"
READ_ONLY_PATHS = {HEADER_ACTION, SIGN_INIT, TASK_INIT}
DEFAULT_TIMEOUT = 30
DEFAULT_RETRIES = 2
RETRY_DELAY = 1.0
MAX_BYTES = 512 * 1024
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
FIXED_REWARD_NAMES = {"vip_days": "VIP 会员", "invite_code": "邀请码"}
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
HTML_TAG_RE = re.compile(r"<[^>]+>")


class SafeError(Exception):
    """可写入日志的脱敏业务/配置错误。"""


class ServiceRestrictionError(SafeError):
    """站点要求本人验证或限制访问，本轮停止后续请求。"""


class RateLimitError(ServiceRestrictionError):
    """站点限流，本轮停止后续请求。"""


class UncertainResultError(SafeError):
    """写请求结果不确定，禁止盲目重发。"""


def env(name: str, default: str = "") -> str:
    return (os.environ.get(name, default) or "").strip()


def env_truthy(name: str) -> bool:
    return env(name).lower() in TRUE_VALUES


def now_ts() -> str:
    return time.strftime("%H:%M:%S")


def now_full() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def log(message: str) -> None:
    _ql_log_print("[{}] {}".format(now_ts(), message), flush=True)


def banner_line(char: str = "═", width: int = 62) -> str:
    return char * width


def resolve_timeout() -> float:
    raw = env("ODDBA_TIMEOUT")
    if not raw:
        return float(DEFAULT_TIMEOUT)
    try:
        value = float(raw)
    except ValueError as exc:
        raise SafeError("ODDBA_TIMEOUT 须为数字秒数") from exc
    if value < 5 or value > 120:
        raise SafeError("ODDBA_TIMEOUT 须在 5 到 120 秒之间")
    return value


def parse_account_line(text: str) -> Dict[str, str]:
    if "|" not in text:
        raise SafeError("账号行缺少竖线分隔符；格式为 用户名|密码")
    username, password = text.split("|", 1)
    username = username.strip()
    # 密码只去掉首尾空白，保留内部内容；上游 .env 中密码可不 strip 首尾，这里统一 strip 一次
    password = password.strip()
    if not username or not password:
        raise SafeError("账号行用户名或密码为空")
    if any(ord(ch) < 32 for ch in username) or any(ord(ch) < 32 for ch in password):
        raise SafeError("账号行含控制字符")
    return {"username": username, "password": password}


def load_accounts() -> List[Dict[str, str]]:
    raw = os.environ.get("ODDBA_ACCOUNTS", "")
    if raw is None:
        raw = ""
    lines = []
    for line in raw.splitlines():
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        lines.append(parse_account_line(text))
    if lines:
        return lines
    username = env("ODDBA_USERNAME")
    # 密码允许首尾空白有意义时仍建议用户避免；兼容上游取原值再判断空
    password_raw = os.environ.get("ODDBA_PASSWORD")
    password = "" if password_raw is None else password_raw
    if username or password.strip():
        if not username or not password:
            raise SafeError("单账号别名须同时提供 ODDBA_USERNAME 与 ODDBA_PASSWORD")
        return [{"username": username, "password": password}]
    raise SafeError("未配置 ODDBA_ACCOUNTS，或单账号别名 ODDBA_USERNAME/ODDBA_PASSWORD")


def strip_html(value: Any) -> str:
    if value is None:
        return ""
    text = HTML_TAG_RE.sub("", str(value))
    return " ".join(text.split()).strip()


def require_field(data: Dict[str, Any], key: str, expected: Any) -> Any:
    value = data.get(key)
    if expected is str and isinstance(value, str):
        return value
    if expected is int and isinstance(value, int) and not isinstance(value, bool):
        return value
    if expected is bool and isinstance(value, bool):
        return value
    if expected is dict and isinstance(value, dict):
        return value
    if expected is list and isinstance(value, list):
        return value
    raise SafeError("响应字段 {} 缺失或类型异常".format(key))


def restriction_reason(message: str) -> str:
    message = message.lower() if isinstance(message, str) else ""
    if any(word in message for word in ("验证码", "请先验证", "安全验证", "captcha", "verification required")):
        return "服务要求本人验证"
    if any(word in message for word in ("限流", "过于频繁", "too many requests")):
        return "服务限制请求频率"
    return ""


def require_success(result: Dict[str, Any], operation: str) -> None:
    code = result.get("code")
    if code != 1:
        message = result.get("msg")
        restriction = restriction_reason(message)
        if restriction:
            raise ServiceRestrictionError(restriction)
        message = message if isinstance(message, str) else ""
        if "积分不足" in message or "余额不足" in message:
            reason = "可用积分或余额不足"
        elif any(word in message for word in ("未登录", "会话过期", "登录过期")):
            reason = "会话已失效"
        else:
            reason = "服务未确认成功"
        raise SafeError("{}失败（code={}）：{}".format(operation, code, reason))


def identity_label(user: Dict[str, Any]) -> str:
    uid = user.get("user_id")
    if type(uid) is int and uid >= 0:
        digits = str(uid)
        return "官方 UID 尾号 {}".format(digits[-4:]) if len(digits) > 4 else "官方身份已核对"
    return ""


def compact(value: Any, limit: int = 120) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:limit]


def reward_amount(reward: Dict[str, Any]) -> Any:
    amount = reward.get("amount")
    if amount is None or isinstance(amount, bool):
        return None
    if isinstance(amount, (int, float, str)):
        return amount
    return None


def reward_detail(reward: Dict[str, Any]) -> str:
    kind = require_field(reward, "type", str)
    if kind == "invite_code":
        return "邀请码（内容已脱敏）"
    if kind == "user_title":
        title = strip_html(reward.get("title")) or "未知"
        return "头衔「{}」".format(title)
    name = strip_html(reward.get("name")) or FIXED_REWARD_NAMES.get(kind, "")
    if not name:
        name = "未知奖励（{}）".format(kind)
    qty = ""
    if kind == "vip_days" and reward.get("forever"):
        qty = "永久"
    else:
        amount = reward_amount(reward)
        if amount is not None and kind != "user_title":
            if kind == "currency":
                qty = "+{}".format(amount)
            elif kind == "vip_days":
                qty = "+{} 天".format(amount)
            else:
                qty = "×{}".format(amount)
    note = ""
    if kind == "currency":
        balance = reward.get("balance")
        if balance is not None:
            note = "现有 {}".format(balance)
    elif kind == "prop":
        left = reward.get("left")
        if left is not None:
            note = "剩余 {}".format(left)
    elif kind == "vip_days":
        if reward.get("forever"):
            note = "不再过期"
        else:
            until = strip_html(reward.get("until"))
            if until:
                note = "有效期至 {}".format(until)
    parts = [p for p in (name, qty) if p]
    detail = " ".join(parts)
    return "{}（{}）".format(detail, note) if note else detail


def show_rewards(data: Dict[str, Any], key: str) -> str:
    rewards = data.get(key)
    if not isinstance(rewards, list) or not rewards:
        return ""
    details: List[str] = []
    for item in rewards:
        if not isinstance(item, dict):
            continue
        try:
            details.append(reward_detail(item))
        except SafeError:
            continue
    return "，".join(details)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        raise ServiceRestrictionError("接口跳转已拒绝，本轮停止请求")


class ODDBAClient:
    def __init__(self, username: str, password: str, timeout: float, dry_run: bool = False) -> None:
        self.username = username
        self.password = password
        self.timeout = timeout
        self.dry_run = dry_run
        self._reauthenticated = False
        self._restricted = False
        self.cookie_jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            NoRedirect(),
            urllib.request.HTTPCookieProcessor(self.cookie_jar),
        )
        self.identity = ""

    def _install_token(self, token: str) -> None:
        # 先删除旧 Cookie，再写入新 token
        for cookie in list(self.cookie_jar):
            if cookie.name == TOKEN_COOKIE:
                self.cookie_jar.clear(cookie.domain, cookie.path, cookie.name)
        cookie = http.cookiejar.Cookie(
            version=0,
            name=TOKEN_COOKIE,
            value=token,
            port=None,
            port_specified=False,
            domain=COOKIE_DOMAIN,
            domain_specified=True,
            domain_initial_dot=False,
            path="/",
            path_specified=True,
            secure=True,
            expires=None,
            discard=True,
            comment=None,
            comment_url=None,
            rest={"HttpOnly": ""},
            rfc2109=False,
        )
        self.cookie_jar.set_cookie(cookie)

    def _post(
        self,
        path: str,
        *,
        referer: str,
        data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if self.dry_run:
            raise SafeError("断网预演禁止 HTTP 请求")
        if self._restricted:
            raise ServiceRestrictionError("站点已限制访问，本轮不再发送请求")
        read_only = path in READ_ONLY_PATHS
        retries = DEFAULT_RETRIES if read_only else 0
        body = None
        if data is not None:
            body = urllib.parse.urlencode(
                {k: "" if v is None else str(v) for k, v in data.items()}
            ).encode("utf-8")
        headers = {
            "User-Agent": UA,
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
            "Origin": BASE_URL,
            "Referer": referer,
        }
        url = BASE_URL + path
        last_error: Optional[Exception] = None
        for attempt in range(retries + 1):
            try:
                req = urllib.request.Request(url, data=body, headers=headers, method="POST")
                with self.opener.open(req, timeout=self.timeout) as response:
                    status = getattr(response, "status", None) or response.getcode()
                    raw = response.read(MAX_BYTES + 1)
                if len(raw) > MAX_BYTES:
                    raise SafeError("接口响应过大")
                if status == 429:
                    self._restricted = True
                    raise RateLimitError("站点返回 HTTP 429，已停止本轮请求，请稍后再运行")
                if (300 <= int(status) < 400 or status in {403, 423, 451}
                        or raw.lstrip().lower().startswith((b"<!doctype html", b"<html"))):
                    self._restricted = True
                    raise ServiceRestrictionError("服务要求本人验证或限制访问，本轮停止请求")
                if not 200 <= int(status) < 300:
                    retryable = int(status) == 408 or int(status) >= 500
                    if retryable and attempt < retries:
                        time.sleep(RETRY_DELAY * (attempt + 1))
                        continue
                    if retryable and not read_only:
                        raise UncertainResultError(
                            "HTTP {}，请求结果不确定：{}".format(status, path)
                        )
                    raise SafeError("HTTP {}：{}".format(status, path))
                try:
                    result = json.loads(raw.decode("utf-8"))
                except (UnicodeError, ValueError) as exc:
                    raise SafeError("接口未返回有效 JSON：{}".format(path)) from exc
                if not isinstance(result, dict):
                    raise SafeError("接口 JSON 信封不是对象：{}".format(path))
                if "code" not in result or not isinstance(result.get("code"), int):
                    raise SafeError("响应字段 code 缺失或类型异常")
                msg = result.get("msg")
                if msg is not None and not isinstance(msg, str):
                    raise SafeError("响应字段 msg 类型异常")
                if result["code"] != 1:
                    reason = restriction_reason(msg)
                    if reason or result["code"] in {403, 423, 429, 451}:
                        self._restricted = True
                        raise ServiceRestrictionError(reason or "服务限制访问，本轮停止请求")
                return result
            except ServiceRestrictionError:
                self._restricted = True
                raise
            except urllib.error.HTTPError as error:
                if error.code == 429:
                    self._restricted = True
                    raise RateLimitError("站点返回 HTTP 429，已停止本轮请求，请稍后再运行") from None
                if 300 <= error.code < 400 or error.code in {403, 423, 451}:
                    self._restricted = True
                    raise ServiceRestrictionError("服务要求本人验证或限制访问，本轮停止请求") from None
                retryable = error.code == 408 or error.code >= 500
                if retryable and read_only and attempt < retries:
                    time.sleep(RETRY_DELAY * (attempt + 1))
                    continue
                if retryable and not read_only:
                    raise UncertainResultError("HTTP {}，请求结果不确定：{}".format(error.code, path)) from None
                raise SafeError("HTTP {}：{}".format(error.code, path)) from None
            except UncertainResultError:
                raise
            except SafeError:
                raise
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = exc
                if attempt < retries:
                    time.sleep(RETRY_DELAY * (attempt + 1))
                    continue
                if not read_only:
                    raise UncertainResultError("请求结果不确定，未自动重发：{}".format(path)) from exc
                raise SafeError("网络请求失败：{}".format(path)) from exc
        raise SafeError("网络请求失败：{}".format(path)) from last_error

    def _request(
        self,
        path: str,
        *,
        referer: str,
        data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        result = self._post(path, referer=referer, data=data)
        if result.get("code") == 401:
            if self._reauthenticated:
                raise SafeError("会话再次失效，本次不再自动登录，请在浏览器检查账号状态")
            self._reauthenticated = True
            log("⚠️ 会话已过期，重新认证一次后重发被拒绝的请求")
            self._login()
            result = self._post(path, referer=referer, data=data)
            if result.get("code") == 401:
                raise SafeError("重新认证后请求仍被拒绝，已停止")
        return result

    def _response_data(self, result: Dict[str, Any], operation: str) -> Dict[str, Any]:
        require_success(result, operation)
        data = result.get("data")
        if not isinstance(data, dict):
            raise SafeError("响应字段 data 缺失或类型异常")
        return data

    def _is_logged_in(self) -> bool:
        result = self._post(HEADER_ACTION, referer=HOME_PAGE)
        if result.get("code") == 401:
            return False
        data = self._response_data(result, "验证登录状态")
        logged_in = data.get("is_login")
        if not isinstance(logged_in, bool):
            raise SafeError("响应字段 is_login 缺失或类型异常")
        if logged_in:
            self.identity = identity_label(data)
        return logged_in

    def _login(self) -> None:
        for cookie in list(self.cookie_jar):
            if cookie.name == TOKEN_COOKIE:
                self.cookie_jar.clear(cookie.domain, cookie.path, cookie.name)
        result = self._post(
            LOGIN_ACTION,
            referer=HOME_PAGE,
            data={
                "account": self.username,
                "password": self.password,
                "captcha_token": "",
            },
        )
        if result.get("code") != 1:
            raise SafeError("登录失败，请检查账号密码或在浏览器中处理验证码")
        data = self._response_data(result, "登录")
        token = data.get("token")
        if not isinstance(token, str) or not token:
            raise SafeError("登录响应缺少 token")
        self._install_token(token)
        if not self._is_logged_in():
            raise SafeError("登录后仍未确认有效会话，已停止")

    def authenticate(self) -> None:
        self._login()

    def get_sign_state(self) -> Dict[str, Any]:
        return self._response_data(self._request(SIGN_INIT, referer=SIGN_PAGE), "初始化签到中心")

    def do_sign(self) -> Dict[str, Any]:
        return self._response_data(
            self._request(SIGN_ACTION, referer=SIGN_PAGE, data={"mark": "", "captcha_token": ""}),
            "每日签到",
        )

    def claim_treasure(self, day: int) -> Dict[str, Any]:
        return self._response_data(
            self._request(SIGN_TREASURE_ACTION, referer=SIGN_PAGE, data={"day": day}),
            "领取累签宝箱",
        )

    def get_task_state(self) -> Dict[str, Any]:
        return self._response_data(self._request(TASK_INIT, referer=TASK_PAGE), "初始化任务中心")

    def claim_task(self, group: str, task_id: Any) -> Dict[str, Any]:
        return self._response_data(
            self._request(
                TASK_ACTION,
                referer=TASK_PAGE,
                data={"group": group, "task_id": task_id},
            ),
            "领取每日任务奖励",
        )


class AccountStats:
    def __init__(self, index: int) -> None:
        self.index = index
        self.label = "账号{:02d}".format(index)
        self.identity = ""
        self.total = 0
        self.success = 0
        self.already = 0
        self.skipped = 0
        self.failed = 0
        self.status = "success"
        self.messages: List[str] = []
        self.started = time.monotonic()

    def note(self, kind: str, text: str) -> None:
        self.total += 1
        if kind == "success":
            self.success += 1
        elif kind == "alreadyComplete":
            self.already += 1
        elif kind == "skipped":
            self.skipped += 1
        else:
            self.failed += 1
            self.status = "failure"
        self.messages.append("{} {}".format(ICONS.get(kind, ""), text))

    def mark_partial(self) -> None:
        if self.failed and (self.success or self.already):
            self.status = "partial_success"
        elif self.failed:
            self.status = "failure"
        elif self.success or self.already:
            self.status = "success"
        else:
            self.status = "success"

    def elapsed(self) -> float:
        return time.monotonic() - self.started


def stage_header(account: AccountStats, stage_no: int, stage_total: int, name: str) -> float:
    log(
        "🔄 {}：阶段 [{}/{}] {}".format(
            account.identity or account.label, stage_no, stage_total, name
        )
    )
    return time.monotonic()


def stage_result(ok: bool, text: str, started: float, already: bool = False) -> None:
    icon = ICONS["alreadyComplete"] if already else (ICONS["success"] if ok else ICONS["failure"])
    elapsed = time.monotonic() - started
    log("└─ {} {}  {:.1f}s".format(icon, text, elapsed))


def confirm_claim(check: Callable[[], bool], label: str) -> bool:
    log("⚠️ {} 请求结果不确定，重新查询领取状态".format(label))
    try:
        confirmed = check()
    except ServiceRestrictionError:
        raise
    except SafeError as exc:
        log("{} 无法核验领取状态：{}".format(ICONS["failure"], compact(exc)))
        return False
    if confirmed:
        log("{} {} 已通过当前状态确认已领取".format(ICONS["success"], label))
    else:
        log("{} {} 尚未确认领取生效，本轮不再提交".format(ICONS["failure"], label))
    return confirmed


def run_sign(client: ODDBAClient, stats: AccountStats) -> Tuple[Dict[str, Any], bool]:
    started = stage_header(stats, 2, 4, "每日签到")
    try:
        state = client.get_sign_state()
        user = require_field(state, "user", dict)
        signed = require_field(user, "signed", bool)
        if label := identity_label(user):
            stats.identity = label
            client.identity = label
    except ServiceRestrictionError:
        raise
    except SafeError as exc:
        stage_result(False, "获取签到中心失败：{}".format(compact(exc)), started)
        stats.note("failure", "签到中心初始化失败")
        return {}, False

    if signed:
        stage_result(True, "今日已签到", started, already=True)
        stats.note("alreadyComplete", "今日已签到")
        return state, False

    try:
        data = client.do_sign()
    except ServiceRestrictionError:
        raise
    except UncertainResultError:
        log("⚠️ 签到请求结果不确定，重新查询签到中心")
        try:
            refreshed = client.get_sign_state()
            confirmed = require_field(require_field(refreshed, "user", dict), "signed", bool)
        except ServiceRestrictionError:
            raise
        except SafeError as exc:
            stage_result(False, "无法核验签到状态：{}".format(compact(exc)), started)
            stats.note("failure", "签到结果不确定且无法核验")
            return {}, False
        if confirmed:
            stage_result(True, "已通过状态确认今日已签到", started, already=True)
            stats.note("alreadyComplete", "签到核验已完成")
            return refreshed, False
        stage_result(False, "尚未确认签到生效，本轮不再提交", started)
        stats.note("failure", "签到未确认")
        return refreshed, False
    except SafeError as exc:
        stage_result(False, "签到失败：{}".format(compact(exc)), started)
        stats.note("failure", "签到失败")
        return state, False

    confirmed = data.get("signed") is True
    if not confirmed:
        stage_result(False, "服务端未确认签到生效", started)
        stats.note("failure", "签到未确认")
        return state, False
    detail = show_rewards(data, "granted")
    text = "签到成功" + ("，奖励：{}".format(detail) if detail else "")
    stage_result(True, text, started)
    stats.note("success", "签到成功")
    return state, True


def treasure_claimed(client: ODDBAClient, day: int) -> bool:
    for chest in require_field(client.get_sign_state(), "chests", list):
        if isinstance(chest, dict) and chest.get("day") == day:
            return require_field(chest, "claimed", bool)
    return False


def run_treasure(client: ODDBAClient, stats: AccountStats, state: Dict[str, Any], did_sign: bool) -> None:
    started = stage_header(stats, 3, 4, "累签宝箱")
    if not state:
        stage_result(False, "无签到状态，跳过累签宝箱", started)
        stats.note("failure", "累签宝箱缺少签到状态")
        return
    try:
        chests = require_field(state, "chests", list)
    except SafeError as exc:
        stage_result(False, "无法读取宝箱列表：{}".format(compact(exc)), started)
        stats.note("failure", "累签宝箱列表异常")
        return

    available: List[int] = []
    parse_failures = 0
    for chest in chests:
        if not isinstance(chest, dict):
            parse_failures += 1
            continue
        try:
            day = require_field(chest, "day", int)
            active = require_field(chest, "active", bool)
            claimed = require_field(chest, "claimed", bool)
            remain = require_field(chest, "remain", int)
        except SafeError:
            parse_failures += 1
            continue
        if not claimed and (active or (remain == 1 and did_sign)):
            available.append(day)

    if parse_failures:
        stats.note("failure", "累签宝箱有 {} 条结构异常".format(parse_failures))

    if not available:
        if parse_failures:
            stage_result(False, "暂无可领取宝箱，且存在结构异常", started)
        else:
            stage_result(True, "暂无可领取奖励", started, already=True)
            stats.note("alreadyComplete", "累签宝箱暂无可领")
        return

    claimed_any = False
    for day in available:
        try:
            data = client.claim_treasure(day)
        except ServiceRestrictionError:
            raise
        except UncertainResultError:
            if confirm_claim(lambda d=day: treasure_claimed(client, d), "累签宝箱·{} 天".format(day)):
                claimed_any = True
                stats.note("success", "{} 天宝箱（核验已领取）".format(day))
            else:
                stats.note("failure", "{} 天宝箱领取未确认".format(day))
            continue
        except SafeError as exc:
            stats.note("failure", "{} 天宝箱失败：{}".format(day, compact(exc)))
            continue
        detail = show_rewards(data, "rewards")
        claimed_any = True
        stats.note(
            "success",
            "{} 天宝箱领取成功{}".format(day, "：" + detail if detail else ""),
        )
    if claimed_any and stats.failed == 0:
        stage_result(True, "累签宝箱处理完成", started)
    elif claimed_any:
        stage_result(False, "累签宝箱部分失败", started)
    else:
        stage_result(False, "累签宝箱领取失败", started)


def daily_items(state: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], int]:
    sections = require_field(state, "sections", list)
    items: List[Dict[str, Any]] = []
    found_daily = False
    failures = 0
    for section in sections:
        if not isinstance(section, dict):
            failures += 1
            continue
        key = section.get("key")
        if not isinstance(key, str):
            failures += 1
            continue
        if key != "daily":
            continue
        found_daily = True
        section_items = section.get("items")
        if not isinstance(section_items, list):
            failures += 1
            continue
        for item in section_items:
            if not isinstance(item, dict):
                failures += 1
                continue
            try:
                if not isinstance(item.get("group"), str):
                    raise SafeError("group")
                tid = item.get("id")
                if not (isinstance(tid, str) or (isinstance(tid, int) and not isinstance(tid, bool))):
                    raise SafeError("id")
                if not isinstance(item.get("name"), str):
                    raise SafeError("name")
                if not isinstance(item.get("status"), str):
                    raise SafeError("status")
                if not isinstance(item.get("claimed"), bool):
                    raise SafeError("claimed")
            except SafeError:
                failures += 1
                continue
            items.append(item)
    if not found_daily:
        raise SafeError("任务中心缺少 daily 分组，不能确认每日任务状态")
    return items, failures


def task_claimed(client: ODDBAClient, group: str, task_id: Any) -> bool:
    items, _ = daily_items(client.get_task_state())
    return any(item["group"] == group and item["id"] == task_id and item["claimed"] for item in items)


def run_task(client: ODDBAClient, stats: AccountStats) -> None:
    started = stage_header(stats, 4, 4, "每日任务奖励")
    try:
        items, parse_failures = daily_items(client.get_task_state())
    except ServiceRestrictionError:
        raise
    except SafeError as exc:
        stage_result(False, "获取任务中心失败：{}".format(compact(exc)), started)
        stats.note("failure", "任务中心初始化失败")
        return

    if parse_failures:
        stats.note("failure", "每日任务有 {} 条结构异常".format(parse_failures))

    claimable = [t for t in items if t["status"] == "claimable" and not t["claimed"]]
    if not claimable:
        if parse_failures:
            stage_result(False, "暂无可领取奖励，且存在结构异常", started)
        else:
            stage_result(True, "暂无可领取奖励", started, already=True)
            stats.note("alreadyComplete", "每日任务暂无可领")
        return

    claimed = 0
    for task in claimable:
        group, task_id, name = task["group"], task["id"], task["name"]
        try:
            data = client.claim_task(group, task_id)
        except ServiceRestrictionError:
            raise
        except UncertainResultError:
            if confirm_claim(
                lambda g=group, i=task_id: task_claimed(client, g, i),
                "每日任务·{}".format(name),
            ):
                claimed += 1
                stats.note("success", "领取「{}」（核验已领取）".format(name))
            else:
                stats.note("failure", "领取「{}」未确认".format(name))
            continue
        except SafeError as exc:
            stats.note("failure", "领取「{}」失败：{}".format(name, compact(exc)))
            continue
        claimed += 1
        detail = show_rewards(data, "rewards")
        stats.note(
            "success",
            "领取「{}」成功{}".format(name, "：" + detail if detail else ""),
        )
    if claimed and stats.failed == 0:
        stage_result(True, "领取 {} 项每日任务奖励".format(claimed), started)
    elif claimed:
        stage_result(False, "每日任务部分领取失败", started)
    else:
        stage_result(False, "每日任务奖励领取失败", started)


def run_account_dry(stats: AccountStats, username: str) -> None:
    t0 = stage_header(stats, 1, 4, "参数校验")
    stage_result(True, "用户名已配置（长度 {}）".format(len(username)), t0)
    stats.note("success", "参数校验通过")
    t1 = stage_header(stats, 2, 4, "登录验证")
    stage_result(True, "dry-run 跳过登录与会话校验", t1)
    stats.note("skipped", "登录（预演跳过）")
    t2 = stage_header(stats, 3, 4, "每日签到与累签宝箱")
    stage_result(True, "dry-run 已跳过签到与宝箱副作用", t2)
    stats.note("skipped", "签到与宝箱（预演跳过）")
    t3 = stage_header(stats, 4, 4, "每日任务奖励")
    stage_result(True, "dry-run 已跳过任务领取副作用", t3)
    stats.note("skipped", "每日任务（预演跳过）")
    stats.identity = stats.label
    stats.status = "dry-run"


def run_account_live(stats: AccountStats, account: Dict[str, str], timeout: float) -> None:
    client = ODDBAClient(account["username"], account["password"], timeout=timeout)
    t0 = stage_header(stats, 1, 4, "登录验证")
    try:
        client.authenticate()
        if client.identity:
            stats.identity = client.identity
        stage_result(
            True,
            "登录成功{}".format(
                "，{}".format(stats.identity) if stats.identity else ""
            ),
            t0,
        )
        stats.note("success", "登录成功")
    except ServiceRestrictionError:
        raise
    except SafeError as exc:
        stage_result(False, compact(str(exc)), t0)
        stats.note("failure", "登录失败")
        stats.mark_partial()
        return

    try:
        state, did_sign = run_sign(client, stats)
        if state:
            run_treasure(client, stats, state, did_sign)
        else:
            t = stage_header(stats, 3, 4, "累签宝箱")
            stage_result(False, "因签到状态缺失已跳过", t)
            stats.note("skipped", "累签宝箱因签到失败跳过")
        run_task(client, stats)
    except ServiceRestrictionError:
        raise
    finally:
        if client.identity and not stats.identity:
            stats.identity = client.identity
    stats.mark_partial()


def send_qinglong_notify(title: str, content: str) -> str:
    switch = env("QINGLONG_NOTIFY", "auto").lower()
    if switch in FALSE_VALUES:
        return "已关闭"
    if switch in TRUE_VALUES or switch in {"", "auto"}:
        pass
    else:
        # 未知值按 auto 处理；auto 时若未设 QINGLONG_NOTIFY 已在文件头改写
        if switch != "auto":
            return "已关闭"
    try:
        try:
            sender = importlib.import_module("notify").send
        except (ImportError, AttributeError):
            paths: List[Path] = []
            notify_dir = env("QINGLONG_NOTIFY_DIR")
            if notify_dir:
                paths.append(Path(notify_dir) / "notify.py")
            paths += [Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")]
            path = next((p for p in paths if p.is_file()), None)
            if path is None:
                raise RuntimeError("notify.py not found")
            spec = importlib.util.spec_from_file_location("qinglong_notify", path)
            if spec is None or spec.loader is None:
                raise RuntimeError("notify load failed")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = module.send
        sender(title, content)
        return "已发送"
    except Exception:
        log("{} 通知不可用或发送失败，保留业务退出码".format(ICONS["warning"]))
        return "不可用或失败"


def print_account_summary(stats: AccountStats) -> None:
    log("◆ {}：生成账号结果".format(stats.identity or stats.label))
    if stats.status == "dry-run":
        summary = "预演完成：成功 {} / 已完成 {} / 跳过 {} / 失败 {}".format(
            stats.success, stats.already, stats.skipped, stats.failed
        )
        icon = "!"
    elif stats.failed and (stats.success or stats.already):
        summary = "部分成功：成功 {} / 已完成 {} / 跳过 {} / 失败 {}".format(
            stats.success, stats.already, stats.skipped, stats.failed
        )
        icon = "!"
    elif stats.failed:
        summary = "失败：成功 {} / 已完成 {} / 跳过 {} / 失败 {}".format(
            stats.success, stats.already, stats.skipped, stats.failed
        )
        icon = ICONS["failure"]
    else:
        summary = "成功：成功 {} / 已完成 {} / 跳过 {} / 失败 {}".format(
            stats.success, stats.already, stats.skipped, stats.failed
        )
        icon = ICONS["success"]
    log("└─ {} {}  耗时 {:.1f}s".format(icon, summary, stats.elapsed()))


def main() -> int:
    started_at = now_full()
    started_mono = time.monotonic()
    dry_run = env_truthy("ODDBA_DRY_RUN")
    mode = "DRY-RUN" if dry_run else "LIVE"

    _ql_log_print(TITLE, flush=True)
    _ql_log_print(banner_line(), flush=True)
    _ql_log_print("运行模式  {}".format(mode), flush=True)

    try:
        accounts = load_accounts()
        timeout = resolve_timeout()
    except SafeError as exc:
        _ql_log_print("账号数量  0", flush=True)
        _ql_log_print("开始时间  {}".format(started_at), flush=True)
        _ql_log_print(banner_line(), flush=True)
        log("{} 配置错误：{}".format(ICONS["failure"], compact(exc)))
        footer, _ = random_text(dry_run=True)
        notify_status = send_qinglong_notify(
            TITLE,
            "配置错误：{}\n账号总数 0\n成功 0\n失败 0\n子任务 成功 0 / 已完成 0 / 跳过 0 / 失败 0\n模式 {}\n{}".format(compact(exc), mode, footer),
        )
        finish = now_full()
        _ql_log_print(banner_line("═"), flush=True)
        _ql_log_print("最终状态  配置错误", flush=True)
        _ql_log_print("任务统计  总数 0 │ 成功 0 │ 已完成 0 │ 跳过 0 │ 失败 0", flush=True)
        _ql_log_print("总耗时    {:.1f} 秒".format(time.monotonic() - started_mono), flush=True)
        _ql_log_print("通知状态  {}".format(notify_status), flush=True)
        _ql_log_print("完成时间  {}".format(finish), flush=True)
        _ql_log_print(banner_line(), flush=True)
        summary = {
            "status": "configuration_error",
            "exitCode": 2,
            "mode": "dry-run" if dry_run else "live",
            "accountTotal": 0,
            "accountSuccess": 0,
            "accountFailed": 0,
            "configurationErrors": 1,
            "taskStatistics": {"total": 0, "success": 0, "dryRunChecks": 0,
                               "alreadyComplete": 0, "skipped": 0, "failed": 0},
            "elapsedSeconds": round(time.monotonic() - started_mono, 3),
            "notifyStatus": notify_status,
            "catalogId": CATALOG_ID,
        }
        _ql_log_print("TASK_SUMMARY={}".format(json.dumps(summary, ensure_ascii=False, separators=(",", ":"))), flush=True)
        print(footer, flush=True)
        return 2

    _ql_log_print("账号数量  {}".format(len(accounts)), flush=True)
    _ql_log_print("开始时间  {}".format(started_at), flush=True)
    _ql_log_print(banner_line(), flush=True)

    results: List[AccountStats] = []
    service_restricted = False
    for idx, account in enumerate(accounts, start=1):
        _ql_log_account_entry(accounts, idx)
        stats = AccountStats(idx)
        _ql_log_print("", flush=True)
        try:
            if dry_run:
                run_account_dry(stats, account["username"])
            else:
                run_account_live(stats, account, timeout)
        except ServiceRestrictionError as exc:
            service_restricted = True
            log("{} {}".format(ICONS["failure"], compact(exc)))
            stats.note("failure", "服务验证或限制访问中止")
            stats.status = "failure"
            results.append(stats)
            print_account_summary(stats)
            for rest_idx in range(idx + 1, len(accounts) + 1):
                skipped = AccountStats(rest_idx)
                skipped.note("skipped", "因服务验证或限制访问未执行")
                skipped.status = "failure"
                results.append(skipped)
                print_account_summary(skipped)
            break
        except SafeError as exc:
            stats.note("failure", compact(exc))
            stats.status = "failure"
        except Exception:
            stats.note("failure", "未预期错误（已脱敏）")
            stats.status = "failure"
        results.append(stats)
        print_account_summary(stats)

    account_success = sum(1 for r in results if r.status in {"success", "dry-run"})
    account_partial = sum(1 for r in results if r.status == "partial_success")
    account_failed = sum(1 for r in results if r.status == "failure")
    task_total = sum(r.total for r in results)
    task_success = sum(r.success for r in results)
    task_already = sum(r.already for r in results)
    task_skipped = sum(r.skipped for r in results)
    task_failed = sum(r.failed for r in results)

    if dry_run:
        final_status = "dry-run"
        exit_code = 0
    elif service_restricted:
        final_status = "failure"
        exit_code = 2
    elif account_failed == 0 and account_partial == 0:
        final_status = "success"
        exit_code = 0
    elif account_success > 0 or account_partial > 0:
        final_status = "partial_success"
        exit_code = 1
    else:
        final_status = "failure"
        exit_code = 1

    body_lines = [
        "账号总数 {}".format(len(results)),
        "成功 {}".format(account_success),
        "部分成功 {}".format(account_partial),
        "失败 {}".format(account_failed),
        "子任务 成功 {} / 已完成 {} / 跳过 {} / 失败 {}".format(
            task_success, task_already, task_skipped, task_failed
        ),
        "最终状态 {}".format(final_status),
        "模式 {}".format(mode),
    ]
    notify_event = (
        "dry-run"
        if dry_run
        else (
            "success"
            if final_status == "success"
            else ("partial-failure" if final_status == "partial_success" else "failure")
        )
    )
    footer, _ = random_text(dry_run=dry_run or service_restricted, timeout=3.0)
    notify_status = send_qinglong_notify(TITLE, "\n".join([*body_lines, footer]))
    finish = now_full()
    elapsed = time.monotonic() - started_mono

    _ql_log_print("", flush=True)
    _ql_log_print("════════════════════════ 任务统计 ════════════════════════════", flush=True)
    _ql_log_print("最终状态  {}".format(final_status), flush=True)
    _ql_log_print(
        "账号统计  总数 {} │ 成功 {} │ 部分成功 {} │ 失败 {}".format(
            len(results), account_success, account_partial, account_failed
        ),
        flush=True,
    )
    _ql_log_print(
        "任务统计  总数 {} │ 成功 {} │ 已完成 {} │ 跳过 {} │ 失败 {}".format(
            task_total, task_success, task_already, task_skipped, task_failed
        ),
        flush=True,
    )
    _ql_log_print("通知状态  {}".format(notify_status), flush=True)
    _ql_log_print("总耗时    {:.1f} 秒".format(elapsed), flush=True)
    _ql_log_print("完成时间  {}".format(finish), flush=True)
    _ql_log_print(banner_line(), flush=True)

    summary = {
        "status": final_status,
        "exitCode": exit_code,
        "mode": "dry-run" if dry_run else "live",
        "accountTotal": len(results),
        "accountSuccess": account_success,
        "accountPartialSuccess": account_partial,
        "accountStatistics": {"total": len(results), "success": 0 if dry_run else account_success,
                              "dryRunPassed": account_success if dry_run else 0,
                              "partial": account_partial, "failed": account_failed},
        "taskStatistics": {"total": task_total, "success": 0 if dry_run else task_success,
                           "dryRunChecks": task_success if dry_run else 0,
                           "alreadyComplete": task_already, "skipped": task_skipped, "failed": task_failed},
        "accountFailed": account_failed,
        "taskTotal": task_total,
        "taskSuccess": task_success,
        "taskAlreadyComplete": task_already,
        "taskSkipped": task_skipped,
        "taskFailed": task_failed,
        "notifyStatus": notify_status,
        "notifyEvent": notify_event,
        "elapsedSeconds": round(elapsed, 3),
        "catalogId": CATALOG_ID,
    }
    _ql_log_print(
        "TASK_SUMMARY={}".format(json.dumps(summary, ensure_ascii=False, separators=(",", ":"))),
        flush=True,
    )
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
