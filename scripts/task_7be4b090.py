#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 班级魔法自动签到
# cron: 44 8 * * 1-5
#
# SPDX-License-Identifier: GPL-3.0-only
# effectiveLicense: GPL-3.0
#
# 来源：JasonYANG170/AutoCheckBJMF/main.py
# 上游提交：51db1e7fab5d41411cb089cf62f9ef62899bf90e
# 项目：https://github.com/JasonYANG170/AutoCheckBJMF
# 教程：https://github.com/JasonYANG170/AutoCheckBJMF/wiki/
# 登录：https://k8n.cn/student/login
#
# 本文件为青龙独立维护版：环境变量多账号、断网预演、超时与业务成功判定、
# 脱敏时间轴日志与青龙通知。已移除交互式 input、本地 config.json 自动写入、
# 进程内长驻 schedule 轮询、PushPlus 直连与调试明文 Cookie 输出。
#
# Copyright (C) JasonYANG170 and contributors
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""班级魔法（k8n.cn）课堂签到独立维护版。

BJMF_COOKIE：每个非空行一个账号 Cookie。可含可选备注 username=<备注>，
以及 remember_student_59ba36addc2b2f9401580f014c7f58ea4e30989d=<令牌>。
仅在第一个字段分隔符处拆分同账号配套字段时保留后续凭据原文。
BJMF_CLASS_ID：本人班级。默认只读任务，活动需二维码或其他校验时在官网操作。
BJMF_ACTION=sign 只提交官网明确开放普通定位入口的活动，填写本人当前实际 BJMF_LAT、BJMF_LNG。
BJMF_ACC：本人定位材料中的原字段，可空。旧配置不生成或调整位置。
BJMF_DRY_RUN=1：完全断网预演，不发起网络请求。
"""

from __future__ import annotations

_QL_LOG_TITLE = '班级魔法自动签到'
_QL_LOG_MODE_VARS = ('BJMF_DRY_RUN',)
_QL_LOG_SCHEMA = (('taskStatistics',), (), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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
import math
import gzip
import html
import importlib
import importlib.util
import io
import json
import os
import random
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TITLE = "班级魔法自动签到"
CATALOG_ID = "7be4b090d277382e"
BASE_HOST = "k8n.cn"
REMEMBER_KEY = "remember_student_59ba36addc2b2f9401580f014c7f58ea4e30989d"
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
STATES = ("success", "alreadyComplete", "skipped", "failure")
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
UA = (
    "Mozilla/5.0 (Linux; Android 9; AKT-AK47 Build/USER-AK47; wv) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/116.0.0.0 "
    "Mobile Safari/537.36 XWEB/1160065 MMWEBSDK/20231202 MMWEBID/1136 "
    "MicroMessenger/8.0.47.2560(0x28002F35) WeChat/arm64 Weixin NetType/4G "
    "Language/zh_CN ABI/arm64"
)
MAX_RESPONSE_BYTES = 2 * 1024 * 1024

PY_NOTIFY_RUNNER = r"""
import importlib, importlib.util, json, os, socket, subprocess, sys
specification = json.loads(sys.stdin.read())
if specification["dry_run"]:
    def denied(*args, **kwargs):
        raise RuntimeError("dry-run forbids network and external processes")
    class OfflineSocket(socket.socket):
        connect = denied
        connect_ex = denied
        sendto = denied
        sendmsg = denied
    socket.socket = OfflineSocket
    socket.create_connection = denied
    socket.getaddrinfo = denied
    subprocess.Popen = denied
    os.system = denied
    os.popen = denied
    for name in dir(os):
        if name.startswith(("exec", "spawn")) or name in ("fork", "forkpty", "posix_spawn", "posix_spawnp"):
            setattr(os, name, denied)
sys.path.insert(0, specification["directory"])
module = None
if specification["path"] is None:
    try:
        module = importlib.import_module("notify")
    except ModuleNotFoundError as error:
        sys.exit(3 if error.name == "notify" else 1)
else:
    spec = importlib.util.spec_from_file_location("qinglong_notify_adapter", specification["path"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
sender = getattr(module, "send", None)
if not callable(sender):
    sys.exit(3)
result = sender(specification["title"], specification["body"])
sys.exit(1 if result is False else 0)
"""

JS_NOTIFY_RUNNER = r"""
const fs = require('fs');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
if (input.dry_run) {
  const denied = () => { throw new Error('dry-run forbids network and external processes'); };
  require('net').Socket.prototype.connect = denied;
  require('dgram').createSocket = denied;
  for (const name of ['http', 'https']) {
    require(name).request = denied;
    require(name).get = denied;
  }
  require('tls').connect = denied;
  require('http2').connect = denied;
  const dns = require('dns');
  for (const key of Object.keys(dns)) if (typeof dns[key] === 'function') dns[key] = denied;
  for (const key of Object.keys(dns.promises)) if (typeof dns.promises[key] === 'function') dns.promises[key] = denied;
  const cp = require('child_process');
  for (const key of ['spawn', 'spawnSync', 'exec', 'execSync', 'execFile', 'execFileSync', 'fork']) cp[key] = denied;
  require('worker_threads').Worker = denied;
}
const path = input.path;
let mod;
if (path) {
  mod = require(path);
} else {
  process.exit(3);
}
const send = mod.sendNotify || mod.send || mod.default;
if (typeof send !== 'function') process.exit(3);
Promise.resolve(send(input.title, input.body)).then((result) => {
  process.exit(result === false ? 1 : 0);
}).catch(() => process.exit(1));
"""


def now_ts() -> str:
    return datetime.now().strftime("%H:%M:%S")


def log(message: str, icon: str = "") -> None:
    prefix = f"{icon} " if icon else ""
    _ql_log_print(f"[{now_ts()}] {prefix}{message}", flush=True)


def env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or not str(raw).strip():
        return default
    value = str(raw).strip().lower()
    if value in TRUE_VALUES:
        return True
    if value in FALSE_VALUES:
        return False
    return default


def bounded_int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = env(name, str(default))
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} 必须是整数") from exc
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} 必须在 {minimum}..{maximum} 之间")
    return value


def first_env(*names: str, default: str = "") -> str:
    for name in names:
        value = os.environ.get(name)
        if value is not None and str(value).strip():
            return str(value).strip()
    return default


def redact(text: str, secrets: List[str]) -> str:
    cleaned = html.unescape(re.sub(r"<[^>]*>", " ", str(text or "")))
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    for secret in secrets:
        if not secret:
            continue
        cleaned = cleaned.replace(secret, "[REDACTED]")
        for part in secret.split(";"):
            part = part.strip()
            if "=" in part:
                key, val = part.split("=", 1)
                if val:
                    cleaned = cleaned.replace(val, f"[{key or 'SECRET'}_REDACTED]")
            elif part:
                cleaned = cleaned.replace(part, "[REDACTED]")
    cleaned = re.sub(r"(?<![0-9])1[3-9][0-9]{9}(?![0-9])", "[手机号已隐藏]", cleaned)
    cleaned = re.sub(re.escape(REMEMBER_KEY) + r"=[^;\s]+", f"{REMEMBER_KEY}=[REDACTED]", cleaned)
    return cleaned[:240]


def parse_account_line(line: str) -> Dict[str, str]:
    """每行一个账号；可选 username=备注；提取 remember_student Cookie。"""
    raw = line.strip()
    if not raw:
        raise ValueError("空账号行")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise ValueError("Cookie 含非法控制字符")

    remark = ""
    remark_match = re.search(r"(?:^|[;\s])username=([^;]*)", raw, re.I)
    if remark_match:
        remark = remark_match.group(1).strip()

    remember_match = re.search(
        re.escape(REMEMBER_KEY) + r"=([^;]+)",
        raw,
        re.I,
    )
    if remember_match:
        token = remember_match.group(1).strip()
        cookie = f"{REMEMBER_KEY}={token}"
    else:
        # 允许仅填写令牌值（无键名）
        if "=" not in raw and ";" not in raw and len(raw) >= 16:
            cookie = f"{REMEMBER_KEY}={raw}"
            token = raw
        else:
            raise ValueError(f"未找到 {REMEMBER_KEY}")
    if not token or len(token) < 8:
        raise ValueError("remember_student 令牌过短或无效")
    try:
        cookie.encode("latin-1")
    except UnicodeEncodeError as exc:
        raise ValueError("Cookie 含非 Latin-1 字符") from exc
    return {"cookie": cookie, "remark": remark, "raw": raw, "token": token}


def parse_accounts(raw: str) -> List[Dict[str, str]]:
    accounts = {}
    for line in raw.splitlines():
        if line.strip():
            account = parse_account_line(line)
            accounts.setdefault(account["cookie"],account)
    return list(accounts.values())


def extract_title(page: str) -> str:
    match = re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S)
    return html.unescape(re.sub(r"\s+", " ", match.group(1))).strip() if match else ""


def extract_div_title(page: str) -> str:
    match = re.search(
        r'<div[^>]*\bid=["\']title["\'][^>]*>(.*?)</div>',
        page,
        re.I | re.S,
    )
    if not match:
        return ""
    text = re.sub(r"<[^>]+>", " ", match.group(1))
    return html.unescape(re.sub(r"\s+", " ", text)).strip()


def find_punch_ids(page: str) -> List[str]:
    """只识别学校页面明确开放的普通定位入口。"""
    return list(dict.fromkeys(re.findall(r"punch_gps\((\d+)\)",page)))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class SchoolProtection(RuntimeError):
    pass


class TransportError(RuntimeError):
    pass


def stop_when_protected(status, page=""):
    if (status in {403,412,418,429,451,503} or
        re.search(r"cf-chl-|challenge-platform|turnstile|人机验证|请求频繁|访问受限",page,re.I)):
        raise SchoolProtection("学校站点限制访问或要求验证，请在官网处理")




def http_request(
    method: str,
    url: str,
    headers: Dict[str, str],
    data: Optional[Dict[str, str]],
    timeout: int,
) -> Tuple[int, str]:
    target = urllib.parse.urlsplit(url)
    if target.scheme!="https" or target.netloc!=BASE_HOST:
        raise RuntimeError("请求超出本人班级官网权限范围")
    body = None
    req_headers = dict(headers)
    if data is not None:
        body = urllib.parse.urlencode(data).encode("utf-8")
        req_headers.setdefault(
            "Content-Type",
            "application/x-www-form-urlencoded; charset=UTF-8",
        )
    request = urllib.request.Request(url, data=body, headers=req_headers, method=method)
    opener = urllib.request.build_opener(NoRedirect())
    try:
        response = opener.open(request, timeout=timeout)
    except urllib.error.HTTPError as exc:
        response = exc
    except (urllib.error.URLError, TimeoutError, socket.timeout) as exc:
        raise TransportError(f"网络错误（{type(exc).__name__}）") from None
    try:
        raw = response.read(MAX_RESPONSE_BYTES + 1)
        status = int(getattr(response, "status", getattr(response, "code", 0)) or 0)
        encoding = (response.headers.get("Content-Encoding") or "").lower()
    finally:
        try:
            response.close()
        except Exception:
            pass
    if len(raw) > MAX_RESPONSE_BYTES:
        raise RuntimeError("响应超过大小限制")
    if encoding == "gzip":
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as gz:
            raw = gz.read(MAX_RESPONSE_BYTES + 1)
    elif encoding == "deflate":
        decoder = zlib.decompressobj()
        raw = decoder.decompress(raw, MAX_RESPONSE_BYTES + 1)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise RuntimeError("解压响应超过大小限制")
    charset = "utf-8"
    try:
        charset = response.headers.get_content_charset() or "utf-8"
    except Exception:
        pass
    return status, raw.decode(charset, errors="replace")


def classify_punch_message(message: str) -> str:
    text = message or ""
    if any(token in text for token in ("签到成功", "打卡成功")):
        return "success"
    if any(token in text for token in ("已签到", "已经签到", "重复签到", "无需再签")):
        return "alreadyComplete"
    if any(token in text for token in ("失败", "错误", "无效", "过期", "异常", "未登录")):
        return "failure"
    return "failure"


class AccountRunner:
    def __init__(self, number: int, remark: str = "") -> None:
        self.number = number
        self.remark = remark
        self.identity = remark
        self.started = time.monotonic()
        self.stats = {key: 0 for key in STATES}
        self.status = "failure"
        self.message = ""
        self.details: List[str] = []

    def stage_begin(self, number: int, name: str) -> float:
        log(f"账号{self.number} · 阶段{number} {name}：开始")
        return time.monotonic()

    def stage_end(self, number: int, name: str, state: str, detail: str, began: float) -> None:
        self.stats[state] = self.stats.get(state, 0) + 1
        icon = ICONS.get(state, ICONS["failure"])
        log(
            f"账号{self.number} · 阶段{number} {name}：{icon} {detail}"
            f"（{time.monotonic() - began:.2f}秒）"
        )
        self.details.append(f"{name}:{detail}")

    def finish_log(self) -> None:
        label = self.identity or self.remark or f"账号{self.number}"
        total = sum(self.stats.values())
        log(
            f"账号{self.number}（{label}）统计：总任务{total}，成功{self.stats['success']}，"
            f"已完成{self.stats['alreadyComplete']}，跳过{self.stats['skipped']}，"
            f"失败{self.stats['failure']}，耗时{time.monotonic() - self.started:.2f}秒；"
            f"状态 {self.status}"
        )


def notification_enabled() -> Tuple[bool, str]:
    switch = env("QINGLONG_NOTIFY", "auto").lower() or "auto"
    if switch in FALSE_VALUES:
        return False, "全局通知已关闭"
    if switch in TRUE_VALUES:
        return True, "全局通知已启用"
    if switch != "auto":
        log("QINGLONG_NOTIFY 值无效，按 auto 处理", ICONS["warning"])
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return False, "默认仅通知名单内脚本，未配置 QINGLONG_NOTIFY_SCRIPTS"
    selectors = [
        item.strip()
        for item in re.split(r"[,;\s]+", os.environ.get("QINGLONG_NOTIFY_SCRIPTS", ""))
        if item.strip()
    ]
    if not selectors:
        return False, "QINGLONG_NOTIFY_SCRIPTS 为空，已禁用全部通知"
    script = Path(__file__).resolve()
    identities = {
        CATALOG_ID,
        script.name,
        "candidate.py",
        "bjmf_autocheck.py",
        "scripts/bjmf_autocheck.py",
        "autocheckbjmf",
        "jasonyang170/autocheckbjmf",
    }
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            identities.add(script.relative_to(root).as_posix())
        except ValueError:
            pass
    enabled = any(
        any(fnmatch.fnmatchcase(identity.lower(), selector.lower()) for identity in identities)
        for selector in selectors
    )
    return enabled, "已匹配通知选择列表" if enabled else "默认仅通知名单内脚本，本任务未被选择"


def notify(body: str, dry_run: bool) -> str:
    enabled, reason = notification_enabled()
    if not enabled:
        log(f"通知：{ICONS['skipped']} {reason}")
        return "disabled"
    specification = {
        "title": TITLE,
        "body": body,
        "dry_run": dry_run,
        "directory": str(Path(__file__).resolve().parent),
        "path": None,
    }
    paths: List[Path] = []
    directory = env("QINGLONG_NOTIFY_DIR")
    if directory:
        paths.append(Path(directory).expanduser())
    paths.extend((Path("/ql/data/scripts"), Path("/ql/scripts")))
    adapters: List[Tuple[str, Optional[Path]]] = [("python", None)]
    adapters.extend(
        ("python", folder / "notify.py")
        for folder in paths
        if (folder / "notify.py").is_file()
    )
    node = shutil.which("node")
    if node:
        adapters.extend(
            ("javascript", folder / "sendNotify.js")
            for folder in paths
            if (folder / "sendNotify.js").is_file()
        )
    for kind, path in adapters:
        specification["path"] = str(path.resolve()) if path is not None else None
        command = (
            [sys.executable, "-c", PY_NOTIFY_RUNNER]
            if kind == "python"
            else [node, "-e", JS_NOTIFY_RUNNER]
        )
        try:
            result = subprocess.run(
                command,
                input=json.dumps(specification, ensure_ascii=False),
                text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
                check=False,
            )
            if result.returncode == 0:
                log(
                    "通知：✅ 脱敏总结已交给青龙适配器"
                    + ("（断网保护启用）" if dry_run else "")
                )
                return "sent"
        except Exception:
            pass
    log("通知：⚠️ 青龙适配器不可用、投递失败或被断网保护阻止；保留业务退出码")
    return "unavailable-or-failed"


def load_shared_config():
    class_id=first_env("BJMF_CLASS_ID","BJMF_CLASS","ClassID")
    if not re.fullmatch(r"[0-9A-Za-z_-]{1,64}",class_id):
        raise ValueError("请配置本人班级 ID")
    action=first_env("BJMF_ACTION",default="query").lower()
    if action not in ("query","sign"):
        raise ValueError("BJMF_ACTION 须为 query 或 sign")
    lat=first_env("BJMF_LAT","X")
    lon=first_env("BJMF_LNG","Y")
    if action=="sign":
        try:
            coordinates=[float(lat),float(lon)]
            if not all(math.isfinite(x) for x in coordinates) or not -90<=coordinates[0]<=90 or not -180<=coordinates[1]<=180:
                raise ValueError
        except ValueError:
            raise ValueError("签到模式须填写本人当前真实经纬度") from None
    return {"class_id":class_id,"lat":lat,"lng":lon,"acc":first_env("BJMF_ACC","ACC"),"action":action}


def run_account(number,account,shared,timeout,retries,retry_delay,service):
    runner=AccountRunner(number)
    runner.identity=f"账号 {number}"
    class_id=shared["class_id"]
    site=f"https://{BASE_HOST}"
    list_url=f"{site}/student/course/{class_id}/punchs"
    headers={"User-Agent":UA,"Accept":"text/html","Cookie":account["cookie"],
             "Referer":f"{site}/student/course/{class_id}"}
    began=runner.stage_begin(1,"读取本人班级当前签到")
    if service["stopped"]:
        runner.stage_end(1,"读取本人班级当前签到","skipped","站点已停止后续请求",began)
        runner.status="skipped"
        runner.message="站点已停止后续请求"
        runner.finish_log()
        return runner
    try:
        for attempt in range(retries+1):
            try:
                status,page=http_request("GET",list_url,headers,None,timeout)
                break
            except TransportError:
                if attempt==retries:
                    raise
                time.sleep(retry_delay)
        stop_when_protected(status,page)
        if status!=200 or re.search(r"/student/login|请先登录|登录失效",page,re.I) or "出错" in extract_title(page):
            raise RuntimeError("未确认本人班级会话，请从官网重新登录")
        ids=find_punch_ids(page)
        has_manual=re.search(r"扫码|二维码|punchcard_\d+",page) is not None
        if not (ids or has_manual or re.search(r"签到记录|无签到|暂无签到|正在进行|班级签到|课程签到",page)):
            raise RuntimeError("无法确认当前班级任务页面")
        runner.stage_end(1,"读取本人班级当前签到","success",
                         f"普通定位入口 {len(ids)} 项"+("，含需官网处理的签到形式" if has_manual else ""),began)
    except RuntimeError as error:
        if isinstance(error,SchoolProtection):
            service["stopped"]=True
        runner.status="failure"
        runner.message=str(error)
        runner.stage_end(1,"读取本人班级当前签到","failure",runner.message,began)
        runner.finish_log()
        return runner
    if shared["action"]=="query" or not ids:
        began=runner.stage_begin(2,"核对签到计划")
        message=("请在官网完成所需签到" if ids or has_manual else "当前没有普通定位签到")
        runner.stage_end(2,"核对签到计划","skipped",message,began)
        runner.status=("manual-action-required" if shared["action"]=="sign" and has_manual
                       else "skipped" if ids or has_manual else "success")
        runner.message=message
        runner.finish_log()
        return runner

    for offset,punch in enumerate(ids,2):
        title="官方普通定位签到"
        began=runner.stage_begin(offset,title)
        payload={"id":punch,"lat":shared["lat"],"lng":shared["lng"],"acc":shared["acc"],"res":"","gps_addr":""}
        target=f"{site}/student/punchs/course/{class_id}/{punch}"
        try:
            status,body=http_request("POST",target,headers,payload,timeout)
            stop_when_protected(status,body)
            if re.search(r"二维码|扫码|位置不符|定位异常|定位验证",body):
                raise SchoolProtection("学校要求额外签到核验，请在官网完成")
            response=extract_div_title(body) or extract_title(body)
            state=classify_punch_message(response) if status==200 else "failure"
            if state=="failure":
                raise RuntimeError("学校未确认签到结果，请在官网核对")
            label="官网确认已签到" if state=="alreadyComplete" else "官网确认普通签到"
            runner.stage_end(offset,title,state,label,began)
            runner.status=state
            runner.message=label
        except RuntimeError as error:
            if isinstance(error,SchoolProtection):
                service["stopped"]=True
            runner.status="failure"
            runner.message="签到回执未知，请在官网核对" if isinstance(error,TransportError) else str(error)
            runner.stage_end(offset,title,"failure",runner.message,began)
            break
    if has_manual:
        log("扫码或其他需核验的签到，请在官网完成",ICONS["skipped"])
        if runner.status!="failure":
            runner.status="manual-action-required"
            runner.message="普通签到已处理；扫码或其他核验仍需在官网完成"
    runner.finish_log()
    return runner


def dry_run_account(number,account,shared):
    runner=AccountRunner(number)
    for stage,label,text in ((1,"校验本人学校会话","格式已核验"),
                             (2,"查看班级进行中任务","完全断网预演"),
                             (3,"核对本轮办理方式",f"模式 {shared['action']}，完全断网预演")):
        began=runner.stage_begin(stage,label)
        runner.stage_end(stage,label,"success" if stage==1 else "skipped",text,began)
    runner.status="dry-run"
    runner.message="DRY_RUN_OK 断网预演通过"
    runner.finish_log()
    return runner


def account_ok(runner: AccountRunner) -> bool:
    return runner.status in {"success", "alreadyComplete", "skipped", "dry-run"}


def build_notify_body(
    runners: List[AccountRunner],
    dry_run: bool,
    status: str,
    config_error: str = "",
) -> str:
    total = len(runners)
    succeeded = sum(1 for item in runners if account_ok(item) and item.status != "failure")
    failed = sum(1 for item in runners if not account_ok(item))
    lines = [
        f"账号总数{total}，成功{succeeded}，失败{failed}；状态{status}",
    ]
    if config_error:
        lines.append(config_error)
    for item in runners:
        label = item.identity or item.remark or f"账号{item.number}"
        lines.append(f"账号{item.number} {label}：{item.message or item.status}")
    if dry_run:
        lines.append("模式：断网预演")
    return "\n".join(lines)


def emit_summary(payload: Dict[str, Any]) -> None:
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    _ql_log_print("TASK_SUMMARY=" + encoded, flush=True)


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


def main() -> int:
    started = time.monotonic()
    started_at = datetime.now().astimezone().isoformat(timespec="seconds")
    dry_run = env_bool("BJMF_DRY_RUN")
    log(f"==== {TITLE} ====")
    log(f"开始时间 {started_at}")
    log(f"运行模式 {'断网预演' if dry_run else '正式签到'}")

    runners: List[AccountRunner] = []
    config_error = ""
    notify_status = "disabled"
    exit_code = 0

    try:
        timeout = bounded_int("BJMF_TIMEOUT", 20, 5, 120)
        retries = bounded_int("BJMF_RETRY", 1, 0, 3)
        retry_delay = bounded_int("BJMF_RETRY_DELAY", 3, 0, 30)
        shared = load_shared_config()
        cookie_raw = "\n".join(os.environ.get(name,"") for name in ("BJMF_COOKIE","BJMF_COOKIES","Cookies"))
        if not cookie_raw.strip():
            raise ValueError("缺少 BJMF_COOKIE：请每行填写一个账号 Cookie")
        accounts = parse_accounts(cookie_raw)
        if not accounts:
            raise ValueError("BJMF_COOKIE 无有效账号行")
    except ValueError as exc:
        config_error = str(exc)
        log(f"账号数 0；{ICONS['failure']} 配置错误：{config_error}")
        exit_code = 2
        status = "configuration_error"
        task_totals = dict.fromkeys(STATES, 0)
        body = build_notify_body([], dry_run, status, config_error)
        body += "\n子任务成功 0，已完成 0，跳过 0，失败 0（配置校验未通过，未执行）"
        footer, _ = random_text(dry_run=True,timeout=3.0)
        notify_status = notify(body+"\n"+footer,dry_run=dry_run)
        finished_at = datetime.now().astimezone().isoformat(timespec="seconds")
        log("----------------------------------------")
        log(body.replace("\n", "；"))
        log(
            f"完成时间 {finished_at}；耗时{time.monotonic() - started:.2f}秒；"
            f"最终状态 {status}；通知 {notify_status}"
        )
        emit_summary(
            {
                "application": "bjmf",
                "catalogId": CATALOG_ID,
                "dryRun": dry_run,
                "total": 0,
                "succeeded": 0,
                "failed": 0,
                "status": status,
                "exitCode": exit_code,
                "notification": notify_status,
                "finishedAt": finished_at,
                "elapsedSeconds": round(time.monotonic() - started, 2),
                "message": config_error,
                "configurationErrors": 1,
                "taskStatistics": task_totals,
                "accounts": [],
            }
        )
        print(footer,flush=True)
        return exit_code

    log(f"账号数 {len(accounts)} · 本人班级 ID 已配置 · 模式 {shared['action']} · 凭据已隐藏")
    if dry_run:
        for index, account in enumerate(accounts, 1):
            runners.append(dry_run_account(index, account, shared))
        ok = all(account_ok(item) for item in runners)
        exit_code = 0 if ok else 2
        status = "dry-run" if ok else "configuration_error"
        if ok:
            log("断网预演通过", ICONS["success"])
    else:
        service = {"stopped":False}
        for index, account in enumerate(accounts, 1):
            runners.append(
                run_account(
                    index,
                    account,
                    shared,
                    timeout=timeout,
                    retries=retries,
                    retry_delay=retry_delay,
                    service=service,
                )
            )
        ok = all(account_ok(item) for item in runners)
        exit_code = 0 if ok else 1
        if ok:
            if all(item.status == "skipped" for item in runners):
                status = "success"
            elif any(item.status == "failure" for item in runners):
                status = "partial-failure"
            else:
                status = "success"
        else:
            status = (
                "partial-failure"
                if any(account_ok(item) for item in runners)
                else "failure"
            )

    if not dry_run and shared["action"]=="query" and status=="success":
        status="query-success"
    if not dry_run and any(item.status=="manual-action-required" for item in runners):
        status="manual-action-required" if all(item.status in ("success","manual-action-required") for item in runners) else "partial-failure"
    body = build_notify_body(runners,dry_run,status,config_error)
    footer, _ = random_text(dry_run=dry_run or service["stopped"],timeout=3.0)
    notify_status = notify(body+"\n"+footer,dry_run=dry_run)
    finished_at = datetime.now().astimezone().isoformat(timespec="seconds")
    totals = {key: sum(item.stats.get(key, 0) for item in runners) for key in STATES}
    succeeded = sum(1 for item in runners if account_ok(item))
    failed = len(runners) - succeeded

    log("----------------------------------------")
    log(
        f"任务统计：账号总数{len(runners)}，成功{succeeded}，失败{failed}；"
        f"子任务成功{totals['success']}，已完成{totals['alreadyComplete']}，"
        f"跳过{totals['skipped']}，失败{totals['failure']}"
    )
    log(
        f"完成时间 {finished_at}；耗时{time.monotonic() - started:.2f}秒；"
        f"最终状态 {status}；通知 {notify_status}"
    )
    emit_summary(
        {
            "application": "bjmf",
            "catalogId": CATALOG_ID,
            "dryRun": dry_run,
            "total": len(runners),
            "succeeded": succeeded,
            "failed": failed,
            "status": status,
            "exitCode": exit_code,
            "notification": notify_status,
            "finishedAt": finished_at,
            "elapsedSeconds": round(time.monotonic() - started, 2),
            "taskStatistics": totals,
            "accounts": [
                {
                    "account": item.number,
                    "identity": item.identity or item.remark or "",
                    "status": item.status,
                    "message": item.message,
                    "statistics": item.stats,
                }
                for item in runners
            ],
        }
    )
    print(footer,flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
