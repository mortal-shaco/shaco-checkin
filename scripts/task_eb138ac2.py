#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: RatioWatch 模型定价与分组监控
# cron: 54 * * * *
# qinglong-notification-tasks: 参数校验,查询账号,查询定价,比较基线
# 上游：a2474377708/RatioWatch app.py（f286ff38eb5726ec55cbea0f34a1271b61105c77）
# https://github.com/a2474377708/RatioWatch
#
# MIT License
#
# Copyright (c) 2026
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


"""以现有登录态查询账户和模型价格。配置格式与获取方式见发布契约。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import asyncio
import builtins
import contextlib
import fcntl
import fnmatch
import gzip
import hashlib
import importlib
import inspect
import io
import json
import zlib
import math
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from subprocess import DEVNULL, run
from typing import NamedTuple


_QL_LOG_TITLE = 'RatioWatch 模型定价与分组监控'
_QL_LOG_MODE_VARS = ('RATIOWATCH_DRY_RUN',)
_QL_LOG_SCHEMA = ((), ('accounts',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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



TITLE = "RatioWatch 模型定价与分组监控"
CATALOG_ID = "eb138ac2cad818a9"
SITES = {
    "anyrouter": "https://anyrouter.top",
    "agentrouter": "https://agentrouter.org",
    "agentrouter-mirror": "https://ps.air-outer.com",
}
TASKS = ("参数校验", "查询账号", "查询定价", "比较基线")
OUTCOMES = {"success": ("✅", "成功"), "already_complete": ("☑️", "已完成"),
            "skipped": ("⏭️", "跳过"), "failed": ("❌", "失败")}
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
TIMEOUT = 45
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
_WAF_POS = [0xf, 0x23, 0x1d, 0x18, 0x21, 0x10, 0x1, 0x26, 0xa, 0x9, 0x13, 0x1f, 0x28,
            0x1b, 0x16, 0x17, 0x19, 0xd, 0x6, 0xb, 0x27, 0x12, 0x14, 0x8, 0xe, 0x15,
            0x20, 0x1a, 0x2, 0x1e, 0x7, 0x4, 0x11, 0x5, 0x3, 0x1c, 0x22, 0x25, 0xc, 0x24]
_WAF_KEY = "3000176000856006061501533003690027800375"


def _solve_acw(arg1: str) -> str:
    box = [""] * len(_WAF_POS)
    for idx, ch in enumerate(arg1):
        for slot, want in enumerate(_WAF_POS):
            if want == idx + 1:
                box[slot] = ch
    shuffled = "".join(box)
    return "".join(
        "%02x" % (int(shuffled[i:i + 2], 16) ^ int(_WAF_KEY[i:i + 2], 16))
        for i in range(0, min(len(shuffled), len(_WAF_KEY)), 2)
    )


def _api_body_ok(body: dict) -> bool:
    if not isinstance(body, dict):
        return False
    if body.get("success") is True:
        return True
    if body.get("code") in (0, "SUCCESS", "OK"):
        return True
    data = body.get("data")
    return isinstance(data, dict) and bool(data.get("id"))
MAX_RESPONSE = 8 * 1024 * 1024
MAX_STATE = 64 * 1024 * 1024
MAX_EVENTS = 300
SENSITIVE_TEXT = re.compile(
    r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]"
    r"|(?<![A-Za-z0-9])(?:\+?[0-9]{10,15}|\+[0-9]{1,3}(?:[ ()-]+[0-9]{2,4}){2,4})(?![A-Za-z0-9])"
    r"|(?:cookie|token|session|password|authorization|device[_ -]?id)\s*[:=]"
    r"|Bearer\s+[A-Za-z0-9._~-]+"
    r"|(?:gh[pousr]_|github_pat_|sk-)[A-Za-z0-9._~-]{16,}",
    re.IGNORECASE,
)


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


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise TaskError("命令参数无效，请使用 --help 查看可用选项")


class Account(NamedTuple):
    site: str
    user_id: str
    headers: dict
    secrets: frozenset

    @property
    def key(self):
        return hashlib.sha256(f"{self.site}:{self.user_id}".encode()).hexdigest()


def timestamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def log(message):
    _ql_log_print(f"{datetime.now():%H:%M:%S} {message}", flush=True)


def parse_account(line):
    prefix, delimiter, credential = line.partition("|")
    site, _, fields = prefix.strip().partition(":")
    user_id, separator, method = fields.partition(":")
    if not delimiter or not separator or site not in SITES or not re.fullmatch(r"[1-9][0-9]{0,18}", user_id):
        raise TaskError("账号行须填写受支持的站点、用户编号和凭据类型")
    credential = credential.strip()
    secrets = {credential}
    headers = {"New-Api-User": user_id}
    if method == "bearer" and re.fullmatch(r"[A-Za-z0-9._~+/\-]+=*", credential):
        headers["Authorization"] = f"Bearer {credential}"
    elif method == "cookie":
        cookies = {}
        for part in credential.split(";"):
            name, eq, value = part.strip().partition("=")
            if (not eq or name in cookies or not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name)
                    or not re.fullmatch(r"[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]*", value)):
                raise TaskError("Cookie 格式无效，请使用官方请求的 Cookie 头值")
            cookies[name] = value
            secrets.add(value)
        cookies.pop("new_api_refresh", None)
        if not cookies or not any(cookies.values()):
            raise TaskError("Cookie 缺少可用登录会话")
        headers["Cookie"] = "; ".join(f"{name}={value}" for name, value in cookies.items())
    else:
        raise TaskError("凭据须为有效的 Cookie 或系统访问令牌")
    return Account(site, user_id, headers, frozenset(value for value in secrets if value))


def safe_label(value, secrets):
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return None
    value = str(value)
    if (not value.strip() or len(value) > 256 or SENSITIVE_TEXT.search(value)
            or any(value == secret or (len(secret) >= 4 and secret in value) for secret in secrets)):
        return None
    return value


def valid_number(value):
    return (type(value) is int and abs(value) <= 10**100
            or type(value) is float and math.isfinite(value))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self, account):
        self.account = account
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        self.cookies = {}
        cookie_header = account.headers.get("Cookie") or ""
        for part in cookie_header.split(";"):
            name, eq, value = part.strip().partition("=")
            if eq:
                self.cookies[name.strip()] = value.strip()

    def _request(self, origin, path):
        headers = {
            "User-Agent": UA,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Referer": origin + "/",
            "Origin": origin,
            "Connection": "keep-alive",
        }
        for key, value in self.account.headers.items():
            if key.lower() != "cookie":
                headers[key] = value
        if self.cookies:
            headers["Cookie"] = "; ".join(f"{name}={value}" for name, value in self.cookies.items())
        request = urllib.request.Request(origin + path, headers=headers, method="GET")
        try:
            response = self.opener.open(request, timeout=TIMEOUT)
        except urllib.error.HTTPError as error:
            raw = error.read(MAX_RESPONSE + 1)
            code, resp = error.code, error
            error.close()
        else:
            raw = response.read(MAX_RESPONSE + 1)
            code, resp = response.status, response
        enc = resp.headers.get("Content-Encoding", "")
        if enc == "gzip":
            raw = gzip.decompress(raw)
        elif enc == "deflate":
            try:
                raw = zlib.decompress(raw, -zlib.MAX_WBITS)
            except zlib.error:
                raw = zlib.decompress(raw)
        for sc in (resp.headers.get_all("Set-Cookie") or []):
            token = sc.split(";")[0]
            name, _, value = token.partition("=")
            self.cookies[name.strip()] = value
        text = raw.decode("utf-8", "replace")
        return code, text

    def get(self, path):
        origin = SITES[self.account.site]
        code, text = self._request(origin, path)
        for _ in range(3):
            if "arg1=" not in text:
                break
            match = re.search(r"arg1='([0-9A-Fa-f]+)'", text)
            if not match:
                break
            self.cookies["acw_sc__v2"] = _solve_acw(match.group(1))
            time.sleep(0.5)
            code, text = self._request(origin, path)
        if code != 200:
            raise TaskError(f"站点返回 HTTP {code}，请检查对应站点的登录态")
        if len(text.encode()) > MAX_RESPONSE:
            raise TaskError("站点响应超过读取上限")
        try:
            body = json.loads(text)
        except (ValueError, RecursionError):
            raise TaskError("站点未返回有效 JSON，请在浏览器确认会话与站点可用性") from None
        if not isinstance(body, dict):
            raise TaskError("站点响应结构不符")
        return body

    def profile(self):
        body = self.get("/api/user/self")
        data = body.get("data")
        if not _api_body_ok(body) or not isinstance(data, dict) or not data:
            raise TaskError("账号查询未获业务确认，请检查登录态与用户编号")
        if "id" in data and str(data["id"]) != self.account.user_id:
            raise TaskError("官方返回的账号与配置编号不符")
        for key in ("display_name", "displayName", "nickname", "username", "public_uid", "publicUid", "uid"):
            label = safe_label(data.get(key), self.account.secrets)
            if label is not None:
                log(f"官方账号身份 {label}")
                break
        return data

    def pricing(self, profile):
        started = time.time_ns()
        snapshot = pricing_snapshot(self.get("/api/pricing"), profile, self.account.secrets)
        snapshot["observed_at_ns"] = started
        return snapshot


def pricing_snapshot(body, profile, secrets):
    if not isinstance(body.get("data"), list):
        if body.get("code") == "AUTH_UNAUTHORIZED":
            raise TaskError("登录态无效（需要更新 cookie）")
        raise TaskError(body.get("message") or "未取得有效的模型与分组定价")
    if (not isinstance(body.get("group_ratio"), dict)
            or not isinstance(body.get("usable_group"), dict)):
        raise TaskError("未取得有效的模型与分组定价")
    groups = body["group_ratio"]
    labels = body["usable_group"]
    if (any(safe_label(key, secrets) is None or not valid_number(value) or value < 0
            for key, value in groups.items())
            or any(safe_label(key, secrets) is None for key in labels)):
        raise TaskError("分组定价字段无效")
    models = {}
    known_groups = set(groups) | set(labels)
    for row in body["data"]:
        if not isinstance(row, dict):
            raise TaskError("模型定价格式无效")
        name = row.get("model_name") or row.get("model")
        permissions = row.get("enable_groups")
        if (not isinstance(name, str) or safe_label(name, secrets) is None or name in models
                or not isinstance(permissions, list)
                or any(not isinstance(group, str) or safe_label(group, secrets) is None
                       for group in permissions)):
            raise TaskError("模型名称或开放分组字段无效")
        model = {key: row.get(field) for key, field in RATIO_KEYS.items()}
        if (not any(model[value] is not None for value in ("ratio", "completion", "price"))
                or any(value is not None and (not valid_number(value) or value < 0)
                       for value in model.values())):
            raise TaskError("模型价格或倍率字段无效")
        model["groups"] = sorted(set(permissions))
        models[name] = model
        known_groups.update(permissions)
    user_group = safe_label(profile.get("group"), secrets) or ""
    return {"fetched_at": timestamp(), "groups": groups, "group_labels": labels,
            "known_groups": sorted(known_groups),
            "user_group": user_group, "user_group_ratio": groups.get(user_group), "models": models}


RATIO_KEYS = {"ratio": "model_ratio", "completion": "completion_ratio",
              "price": "model_price", "quota_type": "quota_type"}
RATIO_FIELDS = (("ratio", "输入价"), ("completion", "补全价"), ("price", "按次价"))


def _event(site_key: str, kind: str, title: str, detail: str, level: str) -> dict:
    return {"ts": timestamp(), "site": site_key,
            "type": kind, "title": title, "detail": detail, "level": level}


def _fmt(value) -> str:
    if value is None:
        return "—"
    return f"{value:g}" if isinstance(value, (int, float)) else str(value)


# new-api 的计价约定：每 100 万 token 的美元价 = 倍率 × 2
# （quota = tokens × ratio，且 500000 quota = $1，所以 1e6 token 正好是 2×ratio 美元）
def _money(value: float, per_call: bool = False) -> str:
    return f"${value:,.4g}/次" if per_call else f"${value:,.2f}/M"


def _model_price(m: dict, gmul: float) -> str:
    """一个模型的展示价：按次计费的报单价，按 token 的报输入/补全每百万单价。"""
    try:
        if m.get("quota_type") == 1 and m.get("price") is not None:
            return _money(float(m["price"]), per_call=True)
        inp = float(m.get("ratio") or 0) * 2 * gmul
        out = inp * float(m.get("completion") or 0)
        return f"输入 {_money(inp)} · 补全 {_money(out)}"
    except (TypeError, ValueError):
        return ""


def _price_of(m: dict, field: str, gmul: float) -> float | None:
    try:
        if field == "price":
            return float(m.get("price") or 0)
        if field == "ratio":
            return float(m.get("ratio") or 0) * 2 * gmul
        return float(m.get("ratio") or 0) * float(m.get("completion") or 0) * 2 * gmul
    except (TypeError, ValueError):
        return None


def diff_snapshot(site_key: str, old: dict, new: dict) -> list[dict]:
    events: list[dict] = []

    # 1) 分组：倍率 / 增删（倍率表、中文标签、模型的 enable_groups 三处合起来看）
    old_groups, new_groups = old.get("groups") or {}, new.get("groups") or {}
    old_labels, labels = old.get("group_labels") or {}, new.get("group_labels") or {}
    old_known = set(old.get("known_groups") or [])
    new_known = set(new.get("known_groups") or [])
    legacy = "known_groups" not in old          # 老基线没这个字段，别误报「新增分组」

    old_ug = (old.get("user_group") or "").strip()
    new_ug = (new.get("user_group") or "").strip()
    old_ug_ratio = old.get("user_group_ratio")
    new_ug_ratio = new.get("user_group_ratio")
    moved = bool(old_ug and new_ug and old_ug != new_ug)   # 自己换组了
    own_group_names = {g for g in (old_ug, new_ug) if g}

    for name in sorted(set(old_groups) | set(new_groups) | set(old_labels)
                       | set(labels) | old_known | new_known):
        if name in own_group_names:
            continue                             # 自己所在的组由下面的 user_group 事件统一表述
        known_before = (name in old_groups or name in old_labels
                        or (not legacy and name in old_known))
        known_now = (name in new_groups or name in labels
                     or (not legacy and name in new_known))
        a, b = old_groups.get(name), new_groups.get(name)

        if not known_before and known_now:
            detail = f"新增 {name} {_fmt(b)}" if b is not None else f"新增 {name}（暂无倍率）"
            events.append(_event(site_key, "group_new", f"新增分组 {name}", detail, "info"))
        elif known_before and not known_now:
            events.append(_event(site_key, "group_gone", f"分组消失 {name}",
                                 f"{name} {_fmt(a)} → 消失", "warn"))
        elif a != b:
            level = "good" if (isinstance(b, (int, float)) and isinstance(a, (int, float))
                               and b < a) else "warn"
            events.append(_event(site_key, "group_ratio", f"分组倍率变化 {name}",
                                 f"{name} {_fmt(a)} → {name} {_fmt(b)}", level))

    # 自己所在的组：换组 or 倍率变动，统一成「旧组 旧倍率 → 新组 新倍率」
    if moved or (old_ug and new_ug and old_ug_ratio != new_ug_ratio):
        try:
            better = old_ug_ratio is not None and new_ug_ratio is not None and new_ug_ratio < old_ug_ratio
        except (TypeError, ValueError):
            better = False
        title = "用户组变更" if moved else "用户组倍率变动"
        detail = f"{old_ug} {_fmt(old_ug_ratio)} → {new_ug} {_fmt(new_ug_ratio)}"
        events.append(_event(site_key, "user_group", title, detail,
                             "good" if better else "warn"))

    # 3) 模型上新 / 下线
    gmul = 1.0
    try:
        gmul = float(1 if new.get("user_group_ratio") is None else new["user_group_ratio"])
    except (TypeError, ValueError):
        gmul = 1.0

    old_models, new_models = old.get("models") or {}, new.get("models") or {}
    for name in sorted(set(new_models) - set(old_models)):
        m = new_models[name]
        price = _model_price(m, gmul) or f"输入价 {_fmt(m.get('ratio'))}"
        events.append(_event(site_key, "model_new", f"新模型 {name}", price, "good"))
    for name in sorted(set(old_models) - set(new_models)):
        events.append(_event(site_key, "model_gone", f"模型下线 {name}",
                             "已从定价表移除", "warn"))

    # 4) 模型倍率 / 5) 开放分组
    for name in sorted(set(old_models) & set(new_models)):
        a, b = old_models[name], new_models[name]
        for field, label in RATIO_FIELDS:
            if a.get(field) != b.get(field):
                before = _price_of(a, field, gmul)
                after = _price_of(b, field, gmul)
                if before is None or after is None:
                    detail = f"{_fmt(a.get(field))} → {_fmt(b.get(field))}"
                else:
                    per_call = field == "price"
                    detail = f"{_money(before, per_call)} → {_money(after, per_call)}"
                events.append(_event(site_key, "model_ratio", f"{name} {label}变动",
                                     detail, "warn"))
        if a.get("quota_type") != b.get("quota_type"):
            events.append(_event(site_key, "model_ratio", f"{name} 计费方式变动",
                                 _model_price(b, gmul), "warn"))
        if (a.get("groups") or []) != (b.get("groups") or []):
            added = set(b.get("groups") or []) - set(a.get("groups") or [])
            removed = set(a.get("groups") or []) - set(b.get("groups") or [])
            bits = []
            if added:
                bits.append("开放给 " + ", ".join(sorted(added)))
            if removed:
                bits.append("关闭给 " + ", ".join(sorted(removed)))
            events.append(_event(site_key, "model_groups", f"{name} 可用分组变化",
                                 "；".join(bits), "info"))
    return events




def load_state(path):
    try:
        with path.open("rb") as handle:
            data = handle.read(MAX_STATE + 1)
        if len(data) > MAX_STATE:
            raise TaskError("基线文件超过读取上限")
        state = json.loads(data)
        if state.get("version") != 1 or not isinstance(state.get("accounts"), dict):
            raise TaskError("基线文件结构不符")
        return state
    except FileNotFoundError:
        return {"version": 1, "accounts": {}}
    except (AttributeError, ValueError, RecursionError, OSError):
        raise TaskError("基线文件读取失败，请检查文件和权限") from None


def save_state(path, state):
    data = json.dumps(state, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    if len(data) > MAX_STATE:
        raise TaskError("基线超过保存上限")
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".ratiowatch-", delete=False) as handle:
            tmp = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except OSError:
        raise TaskError("基线保存失败，请检查文件和权限") from None
    finally:
        if tmp is not None:
            with contextlib.suppress(OSError):
                tmp.unlink(missing_ok=True)


def baseline(account, path, snapshot, reset):
    if snapshot is None:
        previous = load_state(path)["accounts"].get(account.key)
        if previous is None:
            raise TaskError("尚无该账号的定价基线")
        saved = previous["snapshot"]
        return (f"已保存基线，模型 {len(saved['models'])} 个、分组 {len(saved['known_groups'])} 个"
                f"、历史变动 {len(previous['events'])} 项")
    lock_path = path.with_name(path.name + ".lock")
    try:
        with lock_path.open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            state = load_state(path)
            previous = state["accounts"].get(account.key)
            saved = previous["snapshot"] if previous else None
            if saved and saved["observed_at_ns"] > snapshot["observed_at_ns"]:
                raise TaskError("已有更新的基线，本次结果未覆盖")
            events = diff_snapshot(account.site, saved, snapshot) if saved and not reset else []
            history = (previous["events"] if previous else []) + events
            state["accounts"][account.key] = {"snapshot": snapshot, "events": history[-MAX_EVENTS:]}
            save_state(path, state)
    except BlockingIOError:
        raise TaskError("另一个进程正在更新监控基线") from None
    except OSError:
        raise TaskError("基线锁不可用，请检查状态目录权限") from None
    for event in events:
        log(f"  {event['title']}　{event['detail']}")
    if reset or not saved:
        return "已保存定价基线"
    return f"定价核验通过，发现 {len(events)} 项变动"


# 独立子进程为青龙的可选旧版通知入口提供超时，并隔离输出。
NOTIFY_WORKER = """
import importlib
import importlib.util
import inspect
import json
import asyncio
import os
import sys
from pathlib import Path

def legacy_sender():
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
        if callable(sender):
            return sender
    except (Exception, SystemExit):
        pass
    configured = os.getenv("QINGLONG_NOTIFY_DIR")
    roots = ([Path(configured)] if configured else []) + [Path("/ql/data/scripts"), Path("/ql/scripts")]
    for root in roots:
        path = root / "notify.py"
        if not path.is_file():
            continue
        try:
            sys.path.insert(0, str(root))
            spec = importlib.util.spec_from_file_location("ratiowatch_ql_notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                return sender
        except (Exception, SystemExit):
            pass
        finally:
            sys.path.pop(0)
    return None

async def resolve(result):
    return await result

sender = legacy_sender()
if sender is None:
    sys.exit(3)
try:
    result = sender(*json.load(sys.stdin))
    if inspect.isawaitable(result):
        result = asyncio.run(resolve(result))
except (Exception, SystemExit):
    sys.exit(4)
sys.exit(4 if result is False else 0)
"""


def notification_enabled():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in DISABLED or switch not in ENABLED | {"", "auto"}:
        return False
    selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is None:
        return switch in ENABLED
    script = Path(__file__)
    paths = {CATALOG_ID, script.name.lower(), f"scripts/{script.name.lower()}"}
    if "scripts" in script.parts:
        parts = script.parts
        index = max(i for i, part in enumerate(parts) if part == "scripts")
        paths.add("/".join(parts[index:]).lower())
        paths.add("/".join(parts[index + 1:]).lower())
    return any(fnmatch.fnmatchcase(identity, selector)
               for selector in re.split(r"[,;\s]+", selectors.lower()) if selector
               for identity in paths)


async def await_notification(value):
    return await asyncio.wait_for(value, timeout=TIMEOUT)


def notify(body, allowed):
    if not allowed or not notification_enabled():
        return "未启用"
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
            if api is None:
                try:
                    api = importlib.import_module("QLAPI")
                except (Exception, SystemExit):
                    api = None
            sender = getattr(api, "systemNotify", None)
            if callable(sender):
                result = sender(TITLE, body)
                if inspect.isawaitable(result):
                    result = asyncio.run(await_notification(result))
                return "发送失败" if result is False else "已发送"
        env = os.environ.copy()
        env.pop("RATIOWATCH_ACCOUNTS", None)
        result = run([sys.executable, "-c", NOTIFY_WORKER],
                     input=json.dumps([TITLE, body], ensure_ascii=False), text=True,
                     cwd=Path(__file__).resolve().parent, env=env, timeout=TIMEOUT,
                     stdout=DEVNULL, stderr=DEVNULL, check=False)
        return {0: "已发送", 3: "通知入口不可用"}.get(result.returncode, "发送失败")
    except (Exception, SystemExit):
        return "发送失败"


def empty_counts():
    return dict.fromkeys(OUTCOMES, 0)


def count_text(counts):
    return "、".join(f"{label} {counts[key]}" for key, (_, label) in OUTCOMES.items())


def stage_results(index, row, args, dry, state_path):
    start = time.monotonic()
    log(f"---- 账号 {index} ----")
    results = {}
    phase = 0

    def begin(task):
        log(f"账号 {index} · 阶段 {task + 1}/{len(TASKS)} · {TASKS[task]}")
        return time.monotonic()

    def complete(task, outcome, message, began):
        results[TASKS[task]] = (outcome, message)
        log(f"账号 {index} · 阶段 {task + 1} · {OUTCOMES[outcome][0]} {message}"
            f" · 耗时 {time.monotonic() - began:.2f} 秒")

    began = begin(phase)
    try:
        account = parse_account(row)
        complete(phase, "success", f"{account.site} 账号配置有效", began)
        if args.site and account.site not in args.site:
            defer_reason = "站点已筛除"
        elif dry:
            defer_reason = "断网预演"
        elif args.status:
            defer_reason = "读取本地基线"
        else:
            defer_reason = None
        if defer_reason:
            for phase in (1, 2):
                began = begin(phase)
                complete(phase, "skipped", defer_reason, began)
            phase = 3
            began = begin(phase)
            if args.status and not dry and defer_reason == "读取本地基线":
                complete(phase, "success", baseline(account, state_path, None, False), began)
            else:
                complete(phase, "skipped", defer_reason, began)
        else:
            phase = 1
            began = begin(phase)
            client = Client(account)
            profile = client.profile()
            quotas = [f"{label} {profile[key]:g}" for key, label in
                      (("quota", "剩余额度"), ("used_quota", "已用额度"))
                      if valid_number(profile.get(key))]
            complete(phase, "success", "账号状态已核验" + ("，" + "、".join(quotas) if quotas else ""), began)
            phase = 2
            began = begin(phase)
            snapshot = client.pricing(profile)
            complete(phase, "success", f"模型 {len(snapshot['models'])} 个、分组 {len(snapshot['known_groups'])} 个", began)
            phase = 3
            began = begin(phase)
            complete(phase, "success", baseline(account, state_path, snapshot, args.baseline), began)
    except Exception as error:
        message = str(error) if isinstance(error, TaskError) else "执行异常，阶段未完成"
        complete(phase, "failed", message, began)
        for phase in range(phase + 1, len(TASKS)):
            began = begin(phase)
            complete(phase, "skipped", "前置阶段失败", began)

    counts = empty_counts()
    for outcome, _ in results.values():
        counts[outcome] += 1
    log(f"账号 {index} 统计 · 共 {len(TASKS)} 项 · {count_text(counts)}"
        f" · 耗时 {time.monotonic() - start:.2f} 秒")
    if counts["failed"]:
        status = "failed"
    elif results[TASKS[-1]][0] == "success":
        status = "success"
    else:
        status = "skipped"
    return status, results


def main(argv=None):
    started = time.monotonic()
    dry_value = os.getenv("RATIOWATCH_DRY_RUN", "").strip().lower()
    dry = dry_value in ENABLED
    _ql_log_print(f"========== {TITLE} ==========", flush=True)
    log(f"开始时间 {timestamp()}")
    log(f"运行模式 {'断网预演' if dry else '正式运行'}")
    rows = [row for row in os.getenv("RATIOWATCH_ACCOUNTS", "").split("\n") if row.strip()]
    log(f"账号数量 {len(rows)}")
    config_error = None
    parser = ArgumentParser(description=TITLE, add_help=False, allow_abbrev=False)
    parser.add_argument("action", choices=["watch"], nargs="?")
    parser.add_argument("--help", "-h", action="store_true", help="显示帮助")
    parser.add_argument("--site", action="append", choices=SITES, help="只处理所选站点，可重复指定")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--baseline", action="store_true", help="仅重建对应账号的基线")
    mode.add_argument("--status", action="store_true", help="只读取本地基线")
    reports = []
    task_details = {task: empty_counts() for task in TASKS}
    allow_notification = not dry
    args = argparse.Namespace(help=False, status=False, baseline=False, site=None, action=None)
    try:
        args = parser.parse_args(argv)
        allow_notification = allow_notification and not args.help and not args.status
        if args.help:
            parser.print_help()
        elif dry_value and dry_value not in ENABLED | DISABLED:
            allow_notification = False
            raise TaskError("RATIOWATCH_DRY_RUN 开关无效，请使用 1 或 0")
        elif not rows:
            raise TaskError("缺少 RATIOWATCH_ACCOUNTS 账号配置")
        else:
            custom_path = os.getenv("RATIOWATCH_STATE_FILE", "").strip()
            state_path = Path(custom_path).expanduser() if custom_path else Path(__file__).with_name("ratiowatch_state.json")
            for index, row in enumerate(rows, 1):
                _ql_log_account_entry(rows, index)
                account_status, results = stage_results(index, row, args, dry, state_path)
                reports.append((account_status, results))
                for task, (outcome, _) in results.items():
                    task_details[task][outcome] += 1
    except (TaskError, OSError, RuntimeError) as error:
        config_error = str(error) if isinstance(error, TaskError) else "无法解析状态文件位置"
        log(f"❌ {config_error}")

    totals = {status: sum(report[0] == status for report in reports)
              for status in ("success", "failed", "skipped")}
    if config_error:
        status = "configuration-error"
    elif args.help:
        status = "help"
    elif totals["failed"]:
        status = "partial-failure" if totals["success"] else "failure"
    elif dry and totals["skipped"]:
        status = "dry-run"
    elif totals["success"]:
        status = "success"
    else:
        status = "failure"

    lines = [f"账号共 {len(rows)} 个，成功 {totals['success']}，跳过 {totals['skipped']}，失败 {totals['failed']}"]
    if config_error:
        lines.append(config_error)
    lines.extend(f"{task} · {count_text(counts)}" for task, counts in task_details.items())
    for index, (_, results) in enumerate(reports, 1):
        details = "；".join(f"{task} {message}" for task, (outcome, message) in results.items()
                          if outcome != "skipped")
        lines.append(f"账号 {index} · {details}")
    _ql_log_print("---------- 任务统计 ----------", flush=True)
    for line in lines[:len(TASKS) + 1 + bool(config_error)]:
        log(line)
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    delivery = notify(("\n".join(lines) + "\n" + _ql_run_footer), allow_notification)
    log(f"青龙通知 {delivery}")
    log(f"完成时间 {timestamp()} · 总耗时 {time.monotonic() - started:.2f} 秒")
    status_labels = {"success": "成功", "dry-run": "预演通过", "help": "已显示帮助",
                     "partial-failure": "部分失败", "failure": "失败", "configuration-error": "配置错误"}
    log(f"最终状态 {status_labels[status]}")
    if status == "dry-run":
        print("DRY_RUN_OK", flush=True)
    elif status == "success" and not args.status:
        log("正式监控已核验")
    notify_status = {"未启用": "disabled", "已发送": "sent", "发送失败": "failed",
                     "通知入口不可用": "unavailable"}.get(delivery, "off")
    _ql_log_print("TASK_SUMMARY=" + json.dumps({
        "status": status, "dry_run": dry, "mode": "dry-run" if dry else "live",
        "account_count": len(rows), "accounts": totals, "task_details": task_details,
        "notification": notify_status,
    }, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return 0 if status in {"success", "dry-run", "help"} else 1


if __name__ == "__main__":
    sys.exit(main())
