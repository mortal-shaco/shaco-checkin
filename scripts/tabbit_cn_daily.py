#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: Tabbit 国内版每日签到
# cron: 18 9 * * *
# SPDX-License-Identifier: MIT
# Based on L0NE-6/Tabbit-Daily, tabbit_cn_daily.py (MIT).
# Copyright (c) L0NE-6 and contributors.
#
# MIT License
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""Tabbit 国内版每日签到 - 青龙单文件维护脚本。

区域固定为 https://web.tabbit.com 。只读取 TABBIT_CN_ACCOUNTS，不会回退到国际版
账号变量。登录态是约 7 天有效的 JWT，上游没有 refresh 接口。

登录国内站后，在浏览器开发者工具的 Cookie 中获取 token 和 user_id。
账号：每个非空行一个账号；不以 &、@ 或 && 分隔账号。
推荐格式：
  1) 整行 Cookie（须含 token=...，建议含 user_id=...）
  2) 备注|Cookie或JWT整段（只在第一个 | 处分割，后续凭据原文保留）
  3) 备注|token|uid 或 备注|token|uid|client_version
  4) 单行 JSON 对象，或整体 JSON 数组 / {"accounts":[...]}

可选：TABBIT_UNLOCK_PRO（默认关闭，避免默认伪装 Pro/默认浏览器指纹）、
TABBIT_CLIENT_VERSION、TABBIT_CN_DRY_RUN=1 完全断网预演。
命令：python3 tabbit_cn_daily.py [--query] [--only N] [--no-notify]
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import base64
import fnmatch
import hashlib
import hmac
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union
from urllib import error as urlerror
from urllib import request as urlrequest
from urllib.parse import urlencode


_QL_LOG_TITLE = 'Tabbit 国内版每日签到'
_QL_LOG_MODE_VARS = ('TABBIT_CN_DRY_RUN',)
_QL_LOG_SCHEMA = (('subtasks',), ('accounts',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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



try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


SCRIPT_VERSION = "1.2.0"
CATALOG_ID = "138727873cd50b7e"
TITLE = "Tabbit 国内版每日签到"
REALM = "cn"
REALM_LABEL = "国内版"
BASE_URL = "https://web.tabbit.com"
ACCOUNT_ENV = "TABBIT_CN_ACCOUNTS"
DRY_RUN_ENV = "TABBIT_CN_DRY_RUN"
TIME_ZONE = "Asia/Shanghai"

SIGN_KEY_PATH = "/chat/sign-key"
STATUS_PATH = (
    "/api/commerce/activity/v1/sign-in/status"
    "?scene_codes=daily_sign_in&scene_codes=desktop_pet"
)
SIGN_IN_PATH = "/api/commerce/activity/v1/sign-in"
USAGE_PATH = "/api/commerce/quota/v1/usage"

DEFAULT_CLIENT_VERSION = "1.17.16(10117016)"
DEFAULT_CLIENT_ID = "2dd8eb4c1ed9c344d173"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36"
)
SEC_CH_UA = '"Tabbit Browser";v="149", "Chromium";v="149", "Not)A;Brand";v="24"'
WANTED_COOKIE_NAMES = ("token", "user_id", "managed", "NEXT_LOCALE", "SAPISID")
REQUEST_TIMEOUT = 20
MAX_RESPONSE_BYTES = 4 * 1024 * 1024

TRUE_TEXT = {"1", "true", "yes", "on", "开启", "是"}
FALSE_TEXT = {"0", "false", "no", "off", "关闭", "否"}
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


class TabbitError(RuntimeError):
    """Base error for a single account operation."""


class ConfigError(TabbitError):
    """Account configuration is missing or malformed."""


class CredentialError(TabbitError):
    """Cookie/JWT credentials are incomplete."""


class AuthError(TabbitError):
    """The site rejected the account login state."""


class ContractError(TabbitError):
    """The response does not match the observed sign-in contract."""


class ApiError(TabbitError):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


@dataclass
class Account:
    index: int
    name: str
    token: str
    uid: str
    cookie: str
    unlock_pro: bool
    client_version: str


@dataclass
class InvalidAccount:
    index: int
    message: str


def dry_run_enabled() -> bool:
    return parse_bool(env_value(DRY_RUN_ENV), False)


def stamp() -> str:
    return datetime.now().strftime("%H:%M:%S")


def log(message: str) -> None:
    _ql_log_print("[%s] %s" % (stamp(), message), flush=True)


def elapsed(start: float) -> str:
    return "%.2f秒" % (time.monotonic() - start)


def env_value(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    return default if value is None else value.strip()


def parse_bool(value: Any, default: Optional[bool] = False) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        text = value.strip().lower()
        if text in TRUE_TEXT:
            return True
        if text in FALSE_TEXT:
            return False
    return default


def compact_text(value: Any, limit: int = 300) -> str:
    if not isinstance(value, str):
        return ""
    text = " ".join(value.split())
    return text[:limit]


def strip_bearer(value: str) -> str:
    text = str(value or "").strip()
    return text[7:].strip() if text.lower().startswith("bearer ") else text


def display_name(account: Union[Account, InvalidAccount]) -> str:
    return "账号%d" % account.index


def public_identity(
    payload: Mapping[str, Any], account: Account, *, fallback: bool = True
) -> str:
    sources = [payload, find_daily_entry(payload)]
    for record in sources[:]:
        for key in ("data", "user", "profile", "account"):
            value = record.get(key)
            if isinstance(value, dict):
                sources.append(value)
                for nested in ("user", "profile", "account"):
                    if isinstance(value.get(nested), dict):
                        sources.append(value[nested])
    secrets = set(cookie_map(account.cookie).values()) - {account.uid}
    secrets.update((account.token, device_id(account.uid), DEFAULT_CLIENT_ID))
    for record in sources:
        for key, value in record.items():
            field = key.replace("_", "").replace("-", "").lower()
            if type(value) in (str, int) and (
                field.endswith(("token", "cookie", "session", "sessionid", "signature", "phone", "phonenumber"))
                or field in ("authorization", "mobile", "deviceid", "nonce")
            ):
                secrets.add(str(value))
    for key in (
        "nickname", "nick_name", "nickName", "username", "user_name", "userName",
        "display_name", "displayName", "public_uid", "publicUid", "uid", "user_id", "userId",
    ):
        for record in sources:
            identity = safe_identity(record.get(key), secrets)
            if identity:
                return identity
    return safe_identity(account.uid, secrets) if fallback else ""


def safe_identity(value: Any, secrets: set) -> str:
    if type(value) not in (str, int):
        return ""
    identity = str(value)
    if not identity.strip() or any(not char.isprintable() for char in identity):
        return ""
    if any(
        secret and (identity == secret or (len(secret) >= 8 and secret in identity))
        for secret in secrets
    ):
        return ""
    if re.search(
        r"(?i)(?<!\d)1[3-9]\d{9}(?!\d)|\+\d[\d ()-]{6,18}\d|"
        r"\b(?:bearer\s|(?:token|cookie|session|authorization|signature|device[_-]?id)\s*[:=])|"
        r"[\w-]{8,}\.[\w-]{8,}\.[\w-]{8,}",
        identity,
    ):
        return ""
    return identity


def decode_jwt_claims(token: str) -> Dict[str, Any]:
    try:
        pieces = token.split(".")
        if len(pieces) < 2:
            return {}
        payload = pieces[1] + "=" * (-len(pieces[1]) % 4)
        decoded = base64.urlsafe_b64decode(payload.encode("ascii"))
        claims = json.loads(decoded.decode("utf-8"))
        return claims if isinstance(claims, dict) else {}
    except Exception:
        return {}


def jwt_user_id(token: str) -> str:
    claims = decode_jwt_claims(token)
    for key in ("user_id", "uid", "sub", "userId"):
        value = claims.get(key)
        if isinstance(value, (str, int)) and str(value).strip():
            return str(value).strip()
    data = claims.get("data")
    if isinstance(data, dict):
        for key in ("user_id", "uid", "sub", "userId"):
            value = data.get(key)
            if isinstance(value, (str, int)) and str(value).strip():
                return str(value).strip()
    return ""


def extract_cookie(raw: str) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    lower = text.lower()
    marker = lower.find("cookie:")
    if marker >= 0:
        rest = text[marker + len("cookie:") :].strip()
        end = len(rest)
        for char in ('"', "'", "\r", "\n"):
            found = rest.find(char)
            if found >= 0:
                end = min(end, found)
        candidate = rest[:end].strip()
        if "=" in candidate:
            return candidate
    marker = lower.find(" -b ")
    if marker >= 0:
        rest = text[marker + 4 :].strip()
        if rest:
            quote = rest[0] if rest[0] in ("'", '"') else ""
            if quote:
                candidate = rest[1:].split(quote, 1)[0].strip()
            else:
                candidate = rest.split(None, 1)[0].strip()
            if "=" in candidate:
                return candidate
    return text


def cookie_map(cookie: str) -> Dict[str, str]:
    result: Dict[str, str] = {}
    for part in extract_cookie(cookie).split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        name, value = part.split("=", 1)
        name = name.strip()
        value = value.strip()
        if name and value:
            result[name] = value
    return result


def build_cookie(token: str, uid: str, raw_cookie: str = "") -> str:
    values = cookie_map(raw_cookie)
    values["token"] = token
    if uid:
        values.setdefault("user_id", uid)
        values.setdefault("SAPISID", uid)
    values.setdefault("managed", "tab_browser")
    values.setdefault("NEXT_LOCALE", "zh")
    return "; ".join(
        "%s=%s" % (name, values[name])
        for name in WANTED_COOKIE_NAMES
        if values.get(name)
    )


def account_from_payload(
    payload: Mapping[str, Any],
    index: int,
    default_unlock_pro: bool,
    default_client_version: str,
) -> Account:
    raw_cookie = payload.get("cookie") or ""
    raw_token = (
        payload.get("token")
        or payload.get("accessToken")
        or payload.get("access_token")
        or ""
    )
    uid = payload.get("uid") or payload.get("user_id") or payload.get("userId") or ""
    token = strip_bearer(str(raw_token or ""))
    cookie = extract_cookie(str(raw_cookie or ""))
    parsed_cookie = cookie_map(cookie)
    cookie_token = parsed_cookie.get("token", "").strip()
    if token and cookie_token and token != cookie_token:
        raise CredentialError("显式 token 与 Cookie 中的 token 不一致")
    if cookie_token:
        token = cookie_token
    if not token and cookie and "=" not in cookie:
        token = strip_bearer(cookie)
    if not token:
        raise CredentialError("缺少 Cookie 或 JWT（Cookie 中应有 token=...）")
    token = strip_bearer(token)
    if len(token) > 32768 or "\r" in token or "\n" in token:
        raise CredentialError("JWT 格式无效")
    explicit_uid = str(uid or "").strip()
    cookie_uid = parsed_cookie.get("user_id", "").strip()
    token_uid = jwt_user_id(token)
    uid_candidates = {
        value for value in (explicit_uid, cookie_uid, token_uid) if value
    }
    if len(uid_candidates) > 1:
        raise CredentialError("账号配置中的 user_id 与 JWT/Cookie 不一致")
    uid = next(iter(uid_candidates), "")
    if not uid:
        raise CredentialError("缺少 user_id，且 JWT 中没有可识别的用户标识")
    unlock_pro = parse_bool(
        payload.get("unlock_pro", payload.get("unlockPro")),
        default_unlock_pro,
    )
    client_version = str(
        payload.get("client_version")
        or payload.get("clientVersion")
        or default_client_version
    ).strip()
    if not client_version:
        client_version = DEFAULT_CLIENT_VERSION
    if len(client_version) > 80 or "\r" in client_version or "\n" in client_version:
        raise ConfigError("client_version 格式无效")
    cookie = build_cookie(token, uid, cookie)
    if len(cookie) > 32768 or any(ord(char) < 32 or ord(char) > 126 for char in cookie):
        raise CredentialError("Cookie 格式无效")
    name = compact_text(str(payload.get("name") or payload.get("note") or ""), 100)
    return Account(
        index, name or "账号%d" % index, token, uid, cookie, unlock_pro, client_version
    )


def account_from_text(
    raw: str,
    index: int,
    default_unlock_pro: bool,
    default_client_version: str,
) -> Account:
    text = str(raw or "").strip()
    if not text:
        raise CredentialError("账号内容为空")
    if text.startswith("{"):
        try:
            value = json.loads(text)
        except (ValueError, RecursionError) as error:
            raise ConfigError("JSON 账号格式错误") from error
        if not isinstance(value, dict):
            raise ConfigError("JSON 账号必须是对象")
        return account_from_payload(
            value, index, default_unlock_pro, default_client_version
        )
    cookie = extract_cookie(text)
    if "|" not in cookie.split("=", 1)[0] and cookie_map(cookie).get("token"):
        return account_from_payload(
            {"cookie": cookie}, index, default_unlock_pro, default_client_version
        )
    # 只在第一个 | 处分割备注与凭据；仅旧版 token|uid 格式需要解析剩余字段。
    if "|" in text:
        name, rest = text.split("|", 1)
        name = name.strip()
        rest = rest.strip()
        if not rest:
            raise ConfigError("账号行在 | 后缺少凭据")
        if rest.startswith("{"):
            try:
                value = json.loads(rest)
            except (ValueError, RecursionError) as error:
                raise ConfigError("JSON 账号格式错误") from error
            if not isinstance(value, dict):
                raise ConfigError("JSON 账号必须是对象")
            if name and not value.get("name") and not value.get("note"):
                value = dict(value)
                value["name"] = name
            return account_from_payload(
                value, index, default_unlock_pro, default_client_version
            )
        if "=" in rest:
            return account_from_payload(
                {"name": name, "cookie": rest},
                index,
                default_unlock_pro,
                default_client_version,
            )
        if "|" in rest:
            parts = [item.strip() for item in rest.split("|")]
            if len(parts) == 2:
                token, uid = parts
                return account_from_payload(
                    {"name": name, "token": token, "uid": uid},
                    index,
                    default_unlock_pro,
                    default_client_version,
                )
            if len(parts) == 3:
                token, uid, client_version = parts
                return account_from_payload(
                    {
                        "name": name,
                        "token": token,
                        "uid": uid,
                        "client_version": client_version,
                    },
                    index,
                    default_unlock_pro,
                    default_client_version,
                )
            raise ConfigError(
                "账号行应使用 备注|Cookie、备注|token|uid 或 备注|token|uid|client_version"
            )
        return account_from_payload(
            {"name": name, "token": rest},
            index,
            default_unlock_pro,
            default_client_version,
        )
    payload = {"cookie": text} if "=" in text else {"token": text}
    return account_from_payload(
        payload, index, default_unlock_pro, default_client_version
    )


def load_accounts(
    raw: Optional[str] = None,
    default_unlock_pro: Optional[bool] = None,
    default_client_version: Optional[str] = None,
) -> List[Union[Account, InvalidAccount]]:
    source = env_value(ACCOUNT_ENV) if raw is None else str(raw)
    if not source.strip():
        raise ConfigError("未配置 %s" % ACCOUNT_ENV)
    # 默认关闭 unlock_pro，避免默认伪装 Pro/默认浏览器指纹。
    if default_unlock_pro is None:
        default_unlock_pro = parse_bool(env_value("TABBIT_UNLOCK_PRO", "0"), False)
    if default_client_version is None:
        default_client_version = env_value(
            "TABBIT_CLIENT_VERSION", DEFAULT_CLIENT_VERSION
        ) or DEFAULT_CLIENT_VERSION
    items: List[Any]
    text = source.strip()
    if text.startswith("[") or text.startswith("{"):
        try:
            value = json.loads(text)
            if isinstance(value, list):
                items = value
            elif isinstance(value, dict) and isinstance(value.get("accounts"), list):
                items = value["accounts"]
            elif isinstance(value, dict):
                items = [value]
            else:
                raise ConfigError("账号 JSON 必须是对象或数组")
        except (ValueError, RecursionError):
            items = [
                line.strip()
                for line in text.splitlines()
                if line.strip() and not line.lstrip().startswith("#")
            ]
    else:
        items = [
            line.strip()
            for line in text.splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
    accounts: List[Union[Account, InvalidAccount]] = []
    for index, item in enumerate(items, 1):
        try:
            if isinstance(item, dict):
                account = account_from_payload(
                    item, index, default_unlock_pro, default_client_version
                )
            else:
                account = account_from_text(
                    str(item), index, default_unlock_pro, default_client_version
                )
            accounts.append(account)
        except TabbitError as error:
            accounts.append(InvalidAccount(index, str(error)))
    if not accounts:
        raise ConfigError("没有可用账号")
    return accounts


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def signature_headers(
    sign_key: str,
    body: bytes,
    now_ms: Optional[int] = None,
    request_uuid: Optional[str] = None,
) -> Dict[str, str]:
    timestamp = str(int(time.time() * 1000) if now_ms is None else int(now_ms))
    nonce_uuid = request_uuid or str(uuid.uuid4())
    message = "%s.%s.%s" % (timestamp, nonce_uuid, sha256_hex(body))
    nonce = hmac.new(
        sign_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return {
        "x-timestamp": timestamp,
        "x-signature": nonce_uuid,
        "x-nonce": nonce,
    }


def unique_uuid(
    default_browser: bool,
    now_ms: Optional[int] = None,
    random_value: Optional[bytes] = None,
) -> str:
    raw = random_value if random_value is not None else os.urandom(32)
    if len(raw) != 32:
        raise ValueError("random_value must contain 32 bytes")
    seconds = max(0, int(time.time() * 1000) if now_ms is None else int(now_ms)) // 1000
    timestamp = format(seconds, "08x")[-8:]
    positions = (2, 7, 11, 14, 18, 21, 25, 28)
    digits = "0123456789abcdef"
    non_one = "023456789abcdef"
    chars: List[str] = []
    for index in range(32):
        if index in positions:
            chars.append(timestamp[positions.index(index)])
        elif index == 5:
            chars.append("1" if default_browser else non_one[raw[index] % len(non_one)])
        else:
            chars.append(digits[raw[index] % len(digits)])
    text = "".join(chars)
    return "%s-%s-%s-%s-%s" % (
        text[0:8],
        text[8:12],
        text[12:16],
        text[16:20],
        text[20:32],
    )


def device_id(uid: str) -> str:
    digest = bytearray(
        hashlib.sha256(("tabbit-device:%s" % uid).encode("utf-8")).digest()[:16]
    )
    digest[6] = (digest[6] & 0x0F) | 0x40
    digest[8] = (digest[8] & 0x3F) | 0x80
    text = digest.hex()
    return "%s-%s-%s-%s-%s" % (
        text[0:8],
        text[8:12],
        text[12:16],
        text[16:20],
        text[20:32],
    )


def chrome_consistency(uid: str) -> str:
    return (
        "version=1,client_id=%s,device_id=%s,sync_account_id=%s,"
        "signin_mode=all_accounts,signout_mode=show_confirmation"
        % (DEFAULT_CLIENT_ID, device_id(uid), uid)
    )


def base_headers(account: Account, referer_path: str) -> Dict[str, str]:
    return {
        "User-Agent": USER_AGENT,
        "sec-ch-ua": SEC_CH_UA,
        "sec-ch-ua-platform": '"Windows"',
        "sec-ch-ua-mobile": "?0",
        "x-chrome-id-consistency-request": chrome_consistency(account.uid),
        "referer": BASE_URL + referer_path,
        "Origin": BASE_URL,
        "x-req-ctx": base64.b64encode(account.client_version.encode("utf-8")).decode(
            "ascii"
        ),
        "unique-uuid": unique_uuid(account.unlock_pro),
    }


def make_sign_in_body(
    usage_percentage: str, request_no: Optional[str] = None
) -> Dict[str, Any]:
    return {
        "request_no": request_no or str(uuid.uuid4()),
        "scene_codes": ["daily_sign_in"],
        "usage_percentage": usage_percentage,
    }


def json_body_bytes(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )


def format_usage_percentage(value: Any) -> str:
    try:
        number = float(str(value).strip().rstrip("%"))
    except (TypeError, ValueError, OverflowError):
        number = 0.0
    return "%.2f%%" % max(0.0, min(100.0, number))


def find_daily_entry(payload: Any) -> Mapping[str, Any]:
    if not isinstance(payload, dict):
        raise ContractError("响应不是 JSON 对象")
    results = payload.get("results")
    if not isinstance(results, list):
        raise ContractError("响应缺少 results 数组")
    for entry in results:
        if isinstance(entry, dict) and entry.get("scene_code") == "daily_sign_in":
            return entry
    raise ContractError("响应缺少 daily_sign_in 场景")


def interpret_status(payload: Any) -> Dict[str, Any]:
    entry = find_daily_entry(payload)

    def status_flag(key: str) -> Optional[bool]:
        value = entry.get(key)
        if isinstance(value, (int, float)) and value not in (0, 1):
            return None
        return parse_bool(value, None)

    activity_open = status_flag("activity_open")
    signed_today = status_flag("signed_today")
    if activity_open is None or (activity_open and signed_today is None):
        raise ContractError("签到状态缺少可识别的 activity_open 或 signed_today")
    if not activity_open:
        state = "activity_closed"
        message = "今日签到活动未开启"
    elif signed_today:
        state = "already_signed"
        message = "今日已签到"
    else:
        state = "ready"
        message = "今日尚未签到"
    return {
        "state": state,
        "activity_open": activity_open,
        "signed_today": signed_today,
        "message": message,
        "entry": entry,
    }


def interpret_sign_in(payload: Any) -> Dict[str, Any]:
    entry = find_daily_entry(payload)
    result = str(entry.get("sign_in_result") or "").strip()
    reward = entry.get("usage_reward_result")
    if not isinstance(reward, str) or reward.strip().lower() in ("", "skipped"):
        reward = ""
    elif reward != "reset_coupon":
        reward = "其他奖励结果（已隐藏上游原文）"
    if result == "success":
        return {
            "outcome": "success",
            "ok": True,
            "neutral": False,
            "succeeded": True,
            "reward": reward,
            "message": "签到成功",
        }
    if result == "already_signed":
        return {
            "outcome": "already_signed",
            "ok": True,
            "neutral": True,
            "succeeded": False,
            "reward": "",
            "message": "今日已签到",
        }
    if not result:
        return {
            "outcome": "unknown",
            "ok": False,
            "neutral": False,
            "succeeded": False,
            "reward": "",
            "message": "上游没有给出明确的签到结论",
        }
    return {
        "outcome": "failed",
        "ok": False,
        "neutral": False,
        "succeeded": False,
        "reward": "",
        "message": "签到未成功（未识别的业务结果，原文已隐藏 <redacted>）",
    }


def extract_usage_percentage(payload: Any) -> str:
    if not isinstance(payload, dict):
        raise ContractError("额度响应不是 JSON 对象")
    data = payload.get("data")
    if not isinstance(data, dict):
        data = payload
    value = data.get("usage_percentage")
    if value is None:
        value = data.get("usage")
    if value is None:
        raise ContractError("额度响应缺少 usage_percentage")
    return format_usage_percentage(value)


@dataclass
class HttpResponse:
    status_code: int
    content: bytes

    def json(self) -> Dict[str, Any]:
        try:
            payload = json.loads(self.content.decode("utf-8"))
        except Exception:
            return {}
        return payload if isinstance(payload, dict) else {}


class NoRedirect(urlrequest.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ApiError(code, "拒绝跟随 HTTP 重定向")


def http_request(
    method: str,
    url: str,
    *,
    headers: Optional[Mapping[str, str]] = None,
    body: Optional[bytes] = None,
    timeout: int = REQUEST_TIMEOUT,
) -> HttpResponse:
    if dry_run_enabled():
        raise ApiError(0, "无网络预演禁止 HTTP 请求")
    if not str(url).lower().startswith("https://"):
        raise ApiError(0, "请求必须使用 HTTPS")
    req = urlrequest.Request(
        url,
        data=body,
        headers=dict(headers or {}),
        method=method.upper(),
    )
    opener = urlrequest.build_opener(NoRedirect(), urlrequest.ProxyHandler())
    try:
        try:
            response = opener.open(req, timeout=timeout)
        except urlerror.HTTPError as error:
            response = error
        with response:
            status = int(response.status)
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except (OSError, http.client.HTTPException, ValueError) as error:
        raise ApiError(0, "网络请求失败：%s" % type(error).__name__) from error
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ContractError("响应超过 4 MiB 上限")
    return HttpResponse(status, raw)


def raise_for_status(status: int) -> None:
    if 200 <= status < 300:
        return
    if status in (401, 403):
        raise AuthError("登录状态失效，可能使用了另一地区的令牌")
    if status == 409:
        raise ApiError(status, "上游会话冲突，请稍后重试")
    if status == 429:
        raise ApiError(status, "请求过于频繁，请稍后重试")
    if status == 492:
        raise ApiError(status, "账号额度或会员权限不足")
    if status >= 500:
        raise ApiError(status, "上游服务异常（HTTP %d）" % status)
    raise ApiError(status, "请求失败（HTTP %d）" % status)


class TabbitClient:
    def __init__(
        self,
        account: Account,
        session: Optional[Any] = None,
        timeout: int = REQUEST_TIMEOUT,
    ):
        self.account = account
        self.timeout = timeout
        # session 仅保留给测试替身注入；正式路径使用标准库 HTTPS。
        self.session = session
        self._sign_key = ""

    def close(self) -> None:
        close = getattr(self.session, "close", None) if self.session is not None else None
        if callable(close):
            close()

    def _transport(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        body: Optional[bytes] = None,
    ) -> HttpResponse:
        if self.session is not None:
            if dry_run_enabled():
                raise ApiError(0, "无网络预演禁止 HTTP 请求")
            kwargs: Dict[str, Any] = {
                "headers": dict(headers),
                "timeout": self.timeout,
                "allow_redirects": False,
            }
            if body is not None:
                kwargs["data"] = body
            response = self.session.request(method.upper(), url, **kwargs)
            content = getattr(response, "content", None)
            if not isinstance(content, bytes):
                text = getattr(response, "text", "")
                content = text.encode("utf-8") if isinstance(text, str) else b""
            if len(content) > MAX_RESPONSE_BYTES:
                raise ContractError("响应超过 4 MiB 上限")
            return HttpResponse(int(response.status_code), content)
        return http_request(
            method, url, headers=headers, body=body, timeout=self.timeout
        )

    def _request(
        self,
        method: str,
        path: str,
        body: Optional[Mapping[str, Any]] = None,
        referer_path: str = "/member/usage",
        headers: Optional[Mapping[str, str]] = None,
        signed: bool = True,
    ) -> Tuple[int, Any]:
        request_headers = dict(headers or {})
        if signed:
            request_headers.update(base_headers(self.account, referer_path))
            request_headers["trace-id"] = str(uuid.uuid4())
            request_headers["Cookie"] = self.account.cookie
            request_headers["Authorization"] = "Bearer " + self.account.token
            body_bytes = b"" if body is None else json_body_bytes(body)
            request_headers.update(signature_headers(self.sign_key(), body_bytes))
        else:
            body_bytes = b"" if body is None else json_body_bytes(body)
        request_headers.setdefault("Accept", "application/json")
        if method.upper() == "POST":
            request_headers.setdefault("Content-Type", "application/json")
        response = self._transport(
            method,
            BASE_URL + path,
            request_headers,
            body_bytes if body is not None else None,
        )
        raise_for_status(response.status_code)
        return response.status_code, response.json()

    def sign_key(self, refresh: bool = False) -> str:
        if self._sign_key and not refresh:
            return self._sign_key
        headers = base_headers(self.account, "/")
        headers.update(
            {
                "Accept": "text/plain",
                "Cookie": self.account.cookie,
            }
        )
        response = self._transport("GET", BASE_URL + SIGN_KEY_PATH, headers)
        status = int(response.status_code)
        text = response.content.decode("utf-8", errors="replace").strip()
        if status in (401, 403):
            raise AuthError("登录状态失效，可能使用了另一地区的令牌")
        if status != 200:
            raise ApiError(status, "签名 key 获取失败（HTTP %d）" % status)
        if (
            not text
            or len(text) > 512
            or any(char in text for char in '<> \n\r{}"')
        ):
            raise ContractError("签名 key 格式无效")
        self._sign_key = text
        return text

    def query_status(self) -> Dict[str, Any]:
        _, payload = self._request("GET", STATUS_PATH, referer_path="/member/usage")
        return payload

    def query_usage_percentage(self) -> str:
        query = urlencode({"user_id": self.account.uid, "timezone": TIME_ZONE})
        _, payload = self._request(
            "GET", USAGE_PATH + "?" + query, referer_path="/"
        )
        return extract_usage_percentage(payload)

    def claim(self, usage_percentage: str) -> Dict[str, Any]:
        body = make_sign_in_body(usage_percentage)
        _, payload = self._request(
            "POST", SIGN_IN_PATH, body=body, referer_path="/member/usage"
        )
        return payload


def empty_stats() -> Dict[str, int]:
    return {
        "total": 0,
        "success": 0,
        "alreadyComplete": 0,
        "skipped": 0,
        "failed": 0,
    }


def process_account(
    account: Union[Account, InvalidAccount],
    query_only: bool = False,
    stage_logger: Optional[Any] = None,
) -> Dict[str, Any]:
    stats = empty_stats()
    label = display_name(account)
    result: Dict[str, Any] = {
        "index": account.index,
        "name": label,
        "identity": label,
        "ok": False,
        "outcome": "failed",
        "neutral": False,
        "succeeded": False,
        "reward": "",
        "message": "",
        "stats": stats,
    }

    def complete(number: int, name: str, state: str, message: str, since: float) -> None:
        counter = {"failure": "failed", "warning": "failed"}.get(state, state)
        stats["total"] += 1
        stats[counter] += 1
        if stage_logger:
            stage_logger(number, name, state, "%s；耗时%s" % (message, elapsed(since)))

    started = time.monotonic()
    if isinstance(account, InvalidAccount):
        complete(1, "配置检查", "failure", account.message, started)
        result.update(outcome="configuration_error", message=account.message)
        return result

    if dry_run_enabled():
        complete(1, "凭据格式检查", "success", "已提供 Cookie/JWT 与 user_id", started)
        plan = ["查询签到状态", "查询额度用量"]
        if not query_only:
            plan.extend(("执行每日签到", "回读签到状态"))
        for number, name in enumerate(plan, 2):
            complete(number, name, "skipped", "无网络预演，未请求", time.monotonic())
        result.update(ok=True, outcome="dry_run", neutral=True, message="账号配置预演通过")
        return result

    client = TabbitClient(account)
    number, name = 1, "查询签到状态"
    try:
        payload = client.query_status()
        status = interpret_status(payload)
        identity = public_identity(payload, account)
        if identity:
            result["identity"] = identity
        result.update(status=status["state"], message=status["message"])
        detail = status["message"]
        if identity:
            detail += "；账号 " + identity
        complete(number, name, "success", detail, started)

        if status["state"] != "ready":
            if query_only:
                complete(2, "查询额度用量", "skipped", "当前状态无需查询额度", time.monotonic())
                result.update(ok=True, outcome="query")
            else:
                complete(2, "执行每日签到", "alreadyComplete", status["message"], time.monotonic())
                result.update(ok=True, outcome=status["state"], neutral=True)
            return result

        number, name = 2, "查询额度用量"
        started = time.monotonic()
        try:
            usage = client.query_usage_percentage()
        except TabbitError as error:
            if query_only:
                complete(number, name, "skipped", str(error), started)
            else:
                usage = "0.00%"
                result["usage_percentage"] = usage
                complete(number, name, "skipped", "按契约回退 0.00%%：%s" % error, started)
        else:
            result["usage_percentage"] = usage
            complete(number, name, "success", usage, started)
        if query_only:
            result.update(ok=True, outcome="query")
            return result

        number, name = 3, "执行每日签到"
        started = time.monotonic()
        payload = client.claim(usage)
        outcome = interpret_sign_in(payload)
        identity = public_identity(payload, account, fallback=False)
        if identity:
            result["identity"] = identity
        state = "failure"
        detail = outcome["message"]
        if outcome["neutral"]:
            state = "alreadyComplete"
        elif outcome["succeeded"]:
            state = "success"
            detail = "签到请求已受理"
        if outcome["reward"]:
            detail += "；奖励 " + outcome["reward"]
        complete(number, name, state, detail, started)

        if outcome["succeeded"]:
            number, name = 4, "回读签到状态"
            started = time.monotonic()
            try:
                payload = client.query_status()
                readback = interpret_status(payload)
                identity = public_identity(payload, account, fallback=False)
                if identity:
                    result["identity"] = identity
                confirmed = readback["signed_today"] is True
            except TabbitError as error:
                confirmed = False
                detail = "状态回读失败：" + str(error)
            else:
                detail = "状态回读 signed_today=true" if confirmed else "回读未确认今日已签到"
            if confirmed:
                outcome["message"] = "签到成功，" + detail
                complete(number, name, "success", detail, started)
            else:
                outcome.update(
                    ok=False, succeeded=False, outcome="pending_confirmation",
                    message="签到待确认：" + detail,
                )
                complete(number, name, "warning", outcome["message"], started)

        result.update(outcome)
        result["status"] = outcome["outcome"]
        return result
    except TabbitError as error:
        outcome = "auth_failed" if isinstance(error, AuthError) else "failed"
        result.update(outcome=outcome, message=str(error))
        complete(number, name, "failure", result["message"], started)
        return result
    except Exception:
        result.update(message="账号处理发生异常")
        complete(number, name, "failure", result["message"], started)
        return result
    finally:
        client.close()


def notification_selected(no_notify: bool = False) -> bool:
    if no_notify or parse_bool(env_value("TABBIT_CN_NO_NOTIFY"), False):
        return False
    switch = env_value("QINGLONG_NOTIFY", "auto").lower()
    if switch in FALSE_TEXT:
        return False
    if switch in TRUE_TEXT:
        return True
    selected = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selected is None:
        return False
    if not selected.strip():
        return False
    selectors = [part for part in re.split(r"[,;\s]+", selected.strip()) if part]
    script = Path(__file__)
    choices = (
        CATALOG_ID,
        script.name,
        script.as_posix(),
        "output/candidate.py",
        "tabbit_cn_daily.py",
        "scripts/tabbit_cn_daily.py",
    )
    if "*" in selectors:
        return True
    return any(
        fnmatch.fnmatchcase(choice, pattern)
        for pattern in selectors
        for choice in choices
    )


def qinglong_notify(title: str, body: str) -> bool:
    if dry_run_enabled():
        return False
    worker = r"""
import importlib, importlib.util, json, sys
from pathlib import Path
payload = json.load(sys.stdin)
paths = payload["paths"]
sys.path.insert(0, payload["scriptDir"])
try:
    module = importlib.import_module("notify")
    send = getattr(module, "send", None)
    if callable(send):
        result = send(payload["title"], payload["body"])
        if result is not False:
            sys.exit(0)
except Exception:
    pass
for filename in paths:
    try:
        if not Path(filename).is_file():
            continue
        spec = importlib.util.spec_from_file_location("qinglong_task_notify", filename)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        send = getattr(module, "send", None)
        if callable(send) and send(payload["title"], payload["body"]) is not False:
            sys.exit(0)
    except Exception:
        continue
sys.exit(1)
"""
    dirs: List[Path] = []
    custom = env_value("QINGLONG_NOTIFY_DIR")
    if custom:
        dirs.append(Path(custom))
    dirs.extend((Path("/ql/data/scripts"), Path("/ql/scripts")))
    payload = {
        "title": title,
        "body": body,
        "scriptDir": str(Path(__file__).resolve().parent),
        "paths": [str(directory / "notify.py") for directory in dirs],
    }
    notify_env = os.environ.copy()
    notify_env.pop(ACCOUNT_ENV, None)
    try:
        result = subprocess.run(
            [sys.executable, "-c", worker],
            input=json.dumps(payload, ensure_ascii=False),
            text=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=notify_env,
            timeout=30,
            check=False,
        )
        if result.returncode == 0:
            return True
    except Exception:
        pass
    node = shutil.which("node")
    if node:
        js_worker = (
            "const fs=require('fs');const p=JSON.parse(fs.readFileSync(0,'utf8'));"
            "Promise.resolve().then(()=>require(process.argv[1]).sendNotify(p.title,p.body))"
            ".then(r=>process.exit(r===false?1:0)).catch(()=>process.exit(1));"
        )
        for directory in dirs:
            path = directory / "sendNotify.js"
            if not path.is_file():
                continue
            try:
                result = subprocess.run(
                    [node, "-e", js_worker, str(path.resolve())],
                    input=json.dumps(payload, ensure_ascii=False),
                    text=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    env=notify_env,
                    timeout=30,
                    check=False,
                )
                if result.returncode == 0:
                    return True
            except Exception:
                continue
    return False


def legacy_notify(title: str, content: str) -> int:
    if dry_run_enabled():
        return 0
    destinations: List[Tuple[str, Dict[str, Any]]] = []
    token = env_value("PUSHPLUS_TOKEN")
    if token:
        destinations.append(
            (
                "https://www.pushplus.plus/send",
                {
                    "token": token,
                    "title": title,
                    "content": content[:18000],
                    "template": "markdown",
                },
            )
        )
    bark = env_value("BARK_URL").rstrip("/")
    if bark.startswith("https://"):
        destinations.append(
            (bark, {"title": title, "body": content[:12000], "group": "Tabbit"})
        )
    hook = env_value("WECOM_WEBHOOK")
    if hook:
        if not hook.startswith(("http://", "https://")):
            hook = "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=" + hook
        if hook.startswith("https://"):
            destinations.append(
                (
                    hook,
                    {
                        "msgtype": "text",
                        "text": {"content": ("%s\n%s" % (title, content))[:3900]},
                    },
                )
            )
    sent = 0
    for url, payload in destinations:
        try:
            response = http_request(
                "POST",
                url,
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                timeout=15,
            )
            if not 200 <= response.status_code < 300:
                continue
            data = response.json()
            code = data.get("code")
            if data.get("errcode") == 0 or str(code) in ("0", "200"):
                sent += 1
        except Exception:
            pass
    return sent


def build_notify_body(
    results: Sequence[Mapping[str, Any]],
    *,
    query_only: bool,
    dry: bool,
    status: str,
    config_error: str = "",
) -> str:
    total = len(results)
    success = sum(1 for item in results if item.get("ok"))
    failed = total - success
    pending = sum(1 for item in results if item.get("outcome") == "pending_confirmation")
    lines = [
        "账号总数%d，成功%d，失败%d；状态：%s"
        % (total, success, failed, status)
    ]
    if config_error:
        lines.append("配置错误：" + compact_text(config_error, 200))
    if pending:
        lines.append("其中待确认%d" % pending)
    for item in results:
        suffix = ""
        if item.get("reward"):
            suffix += " · 奖励 %s" % item["reward"]
        if item.get("usage_percentage"):
            suffix += " · 用量 %s" % item["usage_percentage"]
        identity = item.get("identity") or item.get("name") or ("账号%s" % item.get("index"))
        lines.append(
            "- %s: %s%s"
            % (identity, item.get("message") or item.get("outcome"), suffix)
        )
    if dry:
        lines.append("模式：无网络预演（未调用业务接口与通知通道）")
    elif query_only:
        lines.append("模式：仅查询状态")
    return "\n".join(lines)


class AccountArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ConfigError("命令参数无效，请用 --help 查看支持的选项")


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = AccountArgumentParser(description=TITLE)
    parser.add_argument("--query", action="store_true", help="只查询状态，不发送签到请求")
    parser.add_argument(
        "--only", type=int, metavar="N", help="只处理第 N 个账号（从 1 开始）"
    )
    parser.add_argument("--no-notify", action="store_true", help="不发送通知")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    config_exit = 1
    config_error = ""
    try:
        args = parse_args(argv)
    except ConfigError as error:
        args = argparse.Namespace(query=False, only=None, no_notify=False)
        config_error = str(error)
        config_exit = 2
    started = time.monotonic()
    start_at = datetime.now().astimezone().isoformat(timespec="seconds")
    dry = dry_run_enabled()
    accounts: List[Union[Account, InvalidAccount]] = []

    log("===== %s =====" % TITLE)
    log("开始时间：%s" % start_at)
    log("运行模式：%s" % ("无网络预演" if dry else ("仅查询" if args.query else "正式签到")))
    log("脚本版本：v%s · 区域：%s" % (SCRIPT_VERSION, BASE_URL))

    try:
        if not config_error:
            configured = load_accounts()
            if args.only is None:
                accounts = configured
            elif 1 <= args.only <= len(configured):
                accounts = [configured[args.only - 1]]
            else:
                raise ConfigError("--only 超出范围: 1..%d" % len(configured))
    except ConfigError as error:
        config_error = str(error)

    log("账号数量：%d" % len(accounts))
    results: List[Dict[str, Any]] = []
    substats = empty_stats()

    if config_error:
        log("%s [阶段1] 配置检查：%s；耗时%s" % (ICONS["failure"], config_error, elapsed(started)))
    else:
        for position, account in enumerate(accounts, 1):
            account_start = time.monotonic()
            label = display_name(account)
            log("----- 账号 %d/%d（配置第 %d 条）-----" % (position, len(accounts), account.index))

            def stage_logger(number: int, name: str, result: str, detail: str = "") -> None:
                icon = {
                    "success": ICONS["success"],
                    "alreadyComplete": ICONS["alreadyComplete"],
                    "skipped": ICONS["skipped"],
                    "failure": ICONS["failure"],
                    "warning": ICONS["warning"],
                }.get(result, "·")
                status_text = {
                    "success": "成功",
                    "alreadyComplete": "已完成",
                    "skipped": "跳过",
                    "failure": "失败",
                    "warning": "警告",
                }.get(result, result)
                log(
                    "[阶段%d] %s %s：%s%s"
                    % (number, icon, name, status_text, ("；" + detail) if detail else "")
                )

            result = process_account(
                account, query_only=args.query, stage_logger=stage_logger
            )
            results.append(result)
            stats = result.get("stats") or empty_stats()
            for key in substats:
                substats[key] += int(stats.get(key, 0))
            identity = result.get("identity") or label
            icon = ICONS["success"] if result.get("ok") else ICONS["failure"]
            reward = (" · 奖励 %s" % result["reward"]) if result.get("reward") else ""
            log(
                "%s 账号结果：%s · %s%s"
                % (icon, identity, result.get("message") or result.get("outcome"), reward)
            )
            log(
                "账号%d统计：总任务%d，成功%d，已完成%d，跳过%d，失败%d，耗时%s"
                % (
                    account.index,
                    stats.get("total", 0),
                    stats.get("success", 0),
                    stats.get("alreadyComplete", 0),
                    stats.get("skipped", 0),
                    stats.get("failed", 0),
                    elapsed(account_start),
                )
            )

    success_count = sum(1 for item in results if item.get("ok"))
    failed_count = len(results) - success_count
    invalid_count = sum(1 for item in results if item.get("outcome") == "configuration_error")
    pending_count = sum(1 for item in results if item.get("outcome") == "pending_confirmation")
    if config_error or (results and invalid_count == len(results)):
        status = "配置错误"
        business_exit = config_exit
    elif dry:
        status = (
            "预演完成"
            if failed_count == 0
            else ("预演部分失败" if success_count else "预演失败")
        )
        business_exit = 0 if failed_count == 0 else 1
    else:
        status = (
            "成功"
            if failed_count == 0
            else ("部分失败" if success_count else "失败")
        )
        business_exit = 0 if failed_count == 0 and results else 1

    notify_body = build_notify_body(
        results,
        query_only=args.query,
        dry=dry,
        status=status,
        config_error=config_error,
    )
    notify_status = "已关闭或未列入通知清单"
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    if notification_selected(args.no_notify):
        if dry:
            notify_status = "预演通知摘要已生成（无网络，不调用通知模块）"
            log("预演通知：%s" % notify_body.splitlines()[0])
        else:
            try:
                ql_ok = qinglong_notify(TITLE, (notify_body[:1800] + "\n" + _ql_run_footer))
            except Exception:
                ql_ok = False
            try:
                legacy_count = legacy_notify(TITLE, (notify_body[:1800] + "\n" + _ql_run_footer))
            except Exception:
                legacy_count = 0
            notify_status = "青龙已发送" if ql_ok else "青龙不可用或发送失败"
            if legacy_count:
                notify_status += "；兼容渠道发送%d个" % legacy_count

    log("===== 任务汇总 =====")
    log("账号结果：总数%d，成功%d，失败%d（其中待确认%d）" %
        (len(results), success_count, failed_count, pending_count))
    if config_error:
        log("配置错误：%s" % config_error)
    log(
        "子任务结果：总数%d，成功%d，已完成%d，跳过%d，失败%d"
        % (
            substats["total"],
            substats["success"],
            substats["alreadyComplete"],
            substats["skipped"],
            substats["failed"],
        )
    )
    finish_at = datetime.now().astimezone().isoformat(timespec="seconds")
    log("总耗时：%s；通知状态：%s" % (elapsed(started), notify_status))
    log("完成时间：%s；最终状态：%s" % (finish_at, status))
    if business_exit == 0:
        log("无网络预演通过" if dry else "业务核验通过")

    summary = {
        "task": "tabbit_cn_daily",
        "catalogId": CATALOG_ID,
        "realm": REALM,
        "mode": "dry-run" if dry else ("query" if args.query else "live"),
        "status": status,
        "accounts": {
            "total": len(accounts),
            "success": success_count,
            "failed": failed_count,
        },
        "subtasks": substats,
        "notification": notify_status,
        "exitCode": business_exit,
        "configurationError": bool(config_error or invalid_count),
        "startedAt": start_at,
        "finishedAt": finish_at,
    }
    _ql_log_print(
        "TASK_SUMMARY="
        + json.dumps(summary, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )
    print(_ql_run_footer, flush=True)
    return business_exit


if __name__ == "__main__":
    sys.exit(main())
