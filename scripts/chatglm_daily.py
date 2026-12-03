#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 智谱清言每日签到
# cron: 23 1 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 网页身份与余额核验,每日登录积分,领取后余额核验,会员积分活动,季节活动,每日任务,新手任务,积分余额与进度

# 基于 L0NE-6/ChatGLM-Daily（MIT）维护。
# @name         zhipu-switch · 智谱清言多账号积分助手
# @author       apmengzi
# @license      MIT
# 来源：apmengzi/zhipu-switch，edge-ext/content.js，版本 0.3.4。
# MIT License
# Copyright (c) apmengzi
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

"""智谱清言每日签到。使用 Python 标准库，完全断网预演由 CHATGLM_DRY_RUN=1 开启。

CHATGLM_ACCOUNTS 每行填 备注|access_token|refresh_token|device_id。
也可每行填同账号 JSON 对象，包含 name、access、refresh、device_id。
没有可解析的维护版账号行时，可继续使用原单账号变量。
登录 chatglm.cn 后在开发者工具的网络面板查看本站 /chatglm/user-api/user/info
请求，从 Authorization 和 X-Device-Id 获取访问令牌与设备标识。可选刷新令牌
来自同一会话的 chatglm_refresh_token Cookie。仅保存到面板私密变量。
ZHIPU_ACCOUNTS 的网页兼容账号可以单独使用，也可与维护版账号同时配置。
两组使用完全相同的访问令牌时只执行维护版账号，其他账号分别执行各自的任务。
从 scripts/content.js（09:37）迁移后，仅保留 scripts/chatglm_daily.py（01:23）的定时任务。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = '智谱清言每日签到'
_QL_LOG_MODE_VARS = ('CHATGLM_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('accounts', ''), ())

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


import argparse
import asyncio
import base64
import fnmatch
import hashlib
import importlib
import importlib.util
import inspect
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from contextlib import redirect_stderr
from datetime import datetime
from io import StringIO
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Tuple
from urllib.parse import urlsplit

try:
    import fcntl
except ImportError:
    fcntl = None

CATALOG_ID = "75a199c398e3576c"
TASK_NAME = "智谱清言每日签到"
BASE_URL_DEFAULT = "https://chatglm.cn"
SIGN_SECRET_PROD = "8a1317a7468aa3ad86e997d08f3f31cb"
SIGN_SECRET_TEST = "befbc3fe57555ffa1daaf52b39be0fbe"
APP_VERSION = "2.0.7"
APP_PLATFORM = "pc"
APP_NAME = "chatglm"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36"
)
MAX_RESPONSE_BYTES = 1024 * 1024
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}

PATH_USER_INFO = "/chatglm/user-api/user/info"
PATH_REFRESH = "/chatglm/user-api/user/refresh"
PATH_MEMBER_INFO = "/chatglm/member-api/member/member_info"
PATH_SCORE_ACTIVITY_OPEN = "/chatglm/member-api/member/score_activity_open"
PATH_SCORE_ACTIVITY_DRAW = "/chatglm/member-api/member/score_activity_draw"
PATH_DAILY_LOGIN_SCORE = "/chatglm/member-api/member/daily_login_score"
PATH_SUMMER_DAY_CLAIM_STATUS = "/chatglm/member-api/member/summer_day_claim_status"
PATH_SUMMER_DAY_GIVE_SCORE = "/chatglm/member-api/member/summer_day_give_score"
PATH_TASK_CENTER = "/chatglm/agent-api/task/center"
PATH_TASK_CLICK = "/chatglm/agent-api/task/click"
PATH_TASK_COMPLETE = "/chatglm/agent-api/task/complete"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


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
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S%z")


def clock() -> str:
    return datetime.now().astimezone().strftime("%H:%M:%S")


def log(message: str) -> None:
    _ql_log_print("[{}] {}".format(clock(), message), flush=True)


def truthy(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in TRUE_VALUES


def parse_timeout() -> float:
    raw = os.getenv("CHATGLM_TIMEOUT", "30").strip()
    try:
        value = float(raw)
    except ValueError:
        raise ValueError("CHATGLM_TIMEOUT 必须是数字秒数")
    if not math.isfinite(value) or not 1 <= value <= 60:
        raise ValueError("CHATGLM_TIMEOUT 必须在 1 到 60 秒之间")
    return value


def strip_bearer(token: Any) -> str:
    text = str(token or "").strip()
    if text.lower().startswith("bearer "):
        text = text[7:].strip()
    return text


def decode_jwt_claims(token: str) -> Dict[str, Any]:
    raw = strip_bearer(token)
    parts = raw.split(".")
    if len(parts) < 2:
        return {}
    payload = parts[1].replace("-", "+").replace("_", "/")
    payload += "=" * ((4 - len(payload) % 4) % 4)
    try:
        value = json.loads(base64.b64decode(payload).decode("utf-8"))
        return value if isinstance(value, dict) else {}
    except Exception:
        return {}


def claim_text(claims: Dict[str, Any], keys: Tuple[str, ...]) -> str:
    for key in keys:
        value = claims.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def load_json(path: str, default: Any) -> Any:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return default


def save_json(path: str, value: Any) -> None:
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    # 临时文件从创建起即只允许当前账号读写，同目录替换保证原子性。
    # 每次写入使用独立文件，避免并行运行互相截断临时文件。
    with tempfile.NamedTemporaryFile(
        dir=folder or ".", mode="w", encoding="utf-8", newline="\n", delete=False
    ) as handle:
        temp = handle.name
        try:
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.close()
            os.replace(temp, path)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)


def state_file() -> str:
    return os.getenv("CHATGLM_STATE_FILE", "").strip() or os.path.join(
        SCRIPT_DIR, "chatglm_state.json"
    )


def load_state() -> Dict[str, Any]:
    value = load_json(state_file(), {})
    if not isinstance(value, dict):
        value = {}
    for key in ("accounts", "onboarding"):
        if not isinstance(value.get(key), dict):
            value[key] = {}
    return value


def save_state_entry(section: str, key: str, value: Dict[str, Any]) -> None:
    path = state_file()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if fcntl is None:
        state = load_state()
        state[section][key] = value
        save_json(path, state)
        return
    with os.fdopen(os.open(path + ".lock", os.O_CREAT | os.O_RDWR, 0o600), "rb+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = load_state()
        state[section][key] = value
        save_json(path, state)


def x_timestamp(millis: Optional[int] = None) -> str:
    text = str(int(millis if millis is not None else time.time() * 1000))
    if len(text) < 2:
        return text
    digits = [int(ch) for ch in text]
    checksum = (sum(digits) - digits[-2]) % 10
    return text[:-2] + str(checksum) + text[-1]


def sign_secret(base_url: str) -> str:
    lowered = base_url.lower()
    if "test.chatglm.cn" in lowered or "staging" in lowered or "dev" in lowered:
        return SIGN_SECRET_TEST
    if "chatglm.cn" in lowered:
        return SIGN_SECRET_PROD
    return SIGN_SECRET_TEST


def build_headers(
    base_url: str, token: str, device_id: str, web: bool = False, raw_auth: bool = False
) -> Dict[str, str]:
    timestamp = x_timestamp()
    nonce = uuid.uuid4().hex
    sign = hashlib.md5(
        ("%s-%s-%s" % (timestamp, nonce, sign_secret(base_url))).encode("utf-8")
    ).hexdigest()
    headers = {
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json;charset=utf-8",
        "App-Name": APP_NAME,
        "X-Device-Id": device_id,
        "X-App-Platform": APP_PLATFORM,
        "X-App-Version": "0.0.1" if web else APP_VERSION,
        "X-Timestamp": timestamp,
        "X-Nonce": nonce,
        "X-Sign": sign,
        "Origin": base_url,
        "Referer": base_url + "/",
        "User-Agent": USER_AGENT,
    }
    cleaned = strip_bearer(token)
    if cleaned:
        headers["Authorization"] = cleaned if raw_auth else "Bearer " + cleaned
    if web:
        headers.update({"X-Lang": "zh", "X-Request-Id": str(uuid.uuid4())})
    return headers


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def build_opener(proxy: str, web: bool) -> urllib.request.OpenerDirector:
    handlers: List[Any] = [NoRedirect()]
    if proxy:
        lowered = proxy.lower()
        if not lowered.startswith(("http://", "https://")):
            raise ValueError(
                "CHATGLM_PROXY 当前仅支持 http(s) 代理；socks 代理请改用标准库兼容的 http 隧道"
            )
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    elif web:
        handlers.append(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener(*handlers)


def configured_base_url() -> str:
    base = os.getenv("CHATGLM_BASE_URL", "").strip().rstrip("/") or BASE_URL_DEFAULT
    try:
        parsed = urlsplit(base)
        valid = parsed.hostname and not (
            parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment or re.search(r"\s", base)
        )
        if valid and (parsed.scheme == "https" or (
            parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        )):
            return base
    except ValueError:
        pass
    raise ValueError("CHATGLM_BASE_URL 必须是无凭据的 HTTPS 地址，HTTP 仅支持本机地址")


def request_json(
    method: str,
    path: str,
    base_url: str,
    token: str,
    device_id: str,
    timeout: float,
    opener: urllib.request.OpenerDirector,
    body: Optional[Dict[str, Any]] = None,
    *,
    web: bool = False,
    raw_auth: bool = False,
) -> Tuple[int, Dict[str, Any]]:
    url = base_url + path
    headers = build_headers(base_url, token, device_id, web, raw_auth)
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    elif method == "POST":
        data = b"{}"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with opener.open(request, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            payload_bytes = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        with exc:
            return exc.code, {}
    except TimeoutError:
        raise ChatGLMError("网络请求超时") from None
    except (urllib.error.URLError, OSError):
        raise ChatGLMError("网络请求失败") from None
    if len(payload_bytes) > MAX_RESPONSE_BYTES:
        raise ChatGLMError("接口响应超过 1 MiB 安全上限")
    try:
        payload = json.loads(payload_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ChatGLMError("接口未返回有效 JSON") from None
    if not isinstance(payload, dict):
        raise ChatGLMError("接口 JSON 顶层结构无效")
    return status, payload


class ChatGLMError(Exception):
    """含义固定、可直接展示的业务错误。"""


class Outcome(NamedTuple):
    status: str
    message: str


def status_code(payload: Dict[str, Any]) -> Optional[int]:
    raw = payload.get("status")
    if type(raw) is int or isinstance(raw, str) and re.fullmatch(r"-?\d{1,9}", raw):
        return int(raw)
    return None


def failure_message(payload: Dict[str, Any], what: str) -> str:
    code = status_code(payload)
    return "{}失败（业务码 {}）".format(what, code if code is not None else "缺失或无效")


def envelope(payload: Dict[str, Any], what: str, *, read_only: bool = False) -> Any:
    if status_code(payload) in (0, 200) or (
        read_only and "status" not in payload and "result" in payload
    ):
        return payload.get("result")
    raise ChatGLMError(failure_message(payload, what))


def message_contains(payload: Dict[str, Any], phrases: Tuple[str, ...]) -> bool:
    # 只在本地识别已知业务状态，不把接口消息写入任何输出。
    return any(
        phrase in value.lower()
        for key in ("message", "msg")
        for value in [payload.get(key)]
        if isinstance(value, str)
        for phrase in phrases
    )


ALREADY_CLAIMED = ("已领取", "已领过", "already claimed", "already received")
ACTIVITY_CLOSED = ("活动未开启", "活动未开放", "活动未开始", "活动已结束")


def amount(raw: Any, *, web: bool = False) -> Any:
    if not isinstance(raw, (int, float) if web else (int, float, str)) or isinstance(raw, bool):
        raise ChatGLMError("积分字段缺失或无效")
    try:
        value = float(raw)
    except (ValueError, OverflowError):
        raise ChatGLMError("积分字段无效") from None
    if not math.isfinite(value) or value < 0:
        raise ChatGLMError("积分字段无效")
    return raw if web else value


def parse_activity_open(payload: Dict[str, Any]) -> Optional[bool]:
    result = envelope(payload, "积分活动状态查询", read_only=True)
    if isinstance(result, bool):
        return result
    if isinstance(result, dict):
        for key in ("open", "is_open"):
            if isinstance(result.get(key), bool):
                return result[key]
    return None


def daily_login_result(payload: Dict[str, Any], activity_open: Optional[bool], web: bool) -> Outcome:
    if status_code(payload) == 10001 or (not web and message_contains(payload, ALREADY_CLAIMED)):
        return Outcome("already_complete", "今日登录积分已领取")
    if not web and message_contains(payload, ACTIVITY_CLOSED):
        return Outcome("skipped", "积分活动未开启，无登录积分可领")
    if web:
        if payload.get("status") != 0 or type(payload.get("status")) is not int:
            raise ChatGLMError(failure_message(payload, "每日登录积分领取"))
        result = payload.get("result")
    else:
        result = envelope(payload, "每日登录积分领取")
    score = amount(result.get("score") if isinstance(result, dict) else (None if web else result), web=web)
    if web:
        return Outcome("success", "每日登录积分 +{} 分".format(score))
    if score > 0:
        return Outcome("success", "每日登录积分 +{}".format(round(score / 100, 2)))
    if activity_open is False:
        return Outcome("skipped", "积分活动未开启，无登录积分可领")
    if activity_open is True:
        return Outcome("already_complete", "今日登录积分已领取")
    raise ChatGLMError("本次没有登录积分入账，活动状态尚未确认")


def valid_header_field(value: str) -> bool:
    return not value or all(32 <= ord(char) <= 126 for char in value)


def web_device(claims: Dict[str, Any], configured: str) -> str:
    device = claims.get("device_id") or configured
    if not isinstance(device, str) or not re.fullmatch(r"[a-fA-F0-9]{32}", device):
        raise ChatGLMError("device_id 必须为同账号的 32 位十六进制设备标识")
    return device


def remember_sensitive(secrets: set, *values: Any) -> None:
    secrets.update(value for value in values if isinstance(value, str) and value)


def show_identity(value: Any, secrets: set) -> bool:
    if type(value) not in (str, int) or value == "":
        return False
    text = str(value)
    if text in secrets or any(secret in text for secret in secrets if len(secret) >= 8):
        return False
    if re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)|(?i:bearer\s)|eyJ[\w-]+\.[\w-]+\.[\w-]+", text):
        return False
    if re.search(r"[\x00-\x1f\x7f]", text):
        return False
    log("官方账号身份：{}".format(text))
    return True


def official_identity(profile: Dict[str, Any], secrets: set) -> None:
    names = ("nickname", "username", "display_name", "displayName")
    profiles = (profile, profile.get("user_info"), profile.get("user"))
    for keys in (names, ("public_uid", "uid", "_id", "user_id")):
        for item in profiles:
            if isinstance(item, dict):
                for key in keys:
                    value = item.get(key)
                    if show_identity(value, secrets):
                        return


class ChatGLMClient:
    def __init__(
        self, account: Dict[str, Any], state: Dict[str, Any], timeout: float,
        secrets: set, allow_web_refresh: bool, dry_run: bool
    ):
        self.name = account["name"]
        self.key = account["_key"]
        self.state = state
        self.web = account["web"]
        self.secrets = secrets
        self.dry_run = dry_run
        self.timeout = timeout
        self.allow_refresh = allow_web_refresh if self.web else True
        saved = {} if self.web else self.state["accounts"].get(self.key, {})
        if not isinstance(saved, dict):
            saved = {}
        input_access, input_refresh = account["access_token"], account["refresh_token"]
        self.input_fingerprint = hashlib.sha256(
            json.dumps([input_access, input_refresh, account["device_id"]]).encode("utf-8")
        ).hexdigest()
        saved_fingerprint = saved.get("input_fingerprint")
        if saved_fingerprint and saved_fingerprint != self.input_fingerprint:
            saved = {}
        elif account.get("_ambiguous_key") and not saved_fingerprint:
            # 旧状态只按备注保存，多个同名账号无法可靠共用该状态。
            saved = {}
        self.access_token = strip_bearer(saved.get("access_token") or input_access)
        self.refresh_token = strip_bearer(saved.get("refresh_token") or input_refresh)
        claims = decode_jwt_claims(self.access_token)
        self.uid = claim_text(claims, ("uid", "user_id", "sub"))
        self.is_guest = bool(claims.get("is_guest"))
        self.device_id = (
            web_device(claims, account["device_id"])
            if self.web else
            str(saved.get("device_id") or account["device_id"]).strip()
            or claim_text(claims, ("device_id",)) or str(uuid.uuid4())
        )
        remember_sensitive(self.secrets, self.access_token, self.refresh_token, self.device_id)
        self.validate_credentials()
        self.base_url = BASE_URL_DEFAULT if self.web else configured_base_url()
        self.opener = build_opener("" if self.web else os.getenv("CHATGLM_PROXY", "").strip(), self.web)
        if dry_run:
            build_headers(self.base_url, self.access_token, self.device_id, web=self.web)

    def validate_credentials(self) -> None:
        fields = (self.access_token, self.refresh_token, self.device_id)
        if any(not valid_header_field(value) for value in fields):
            raise ChatGLMError("凭据含无效请求头字符")
        if any(" " in value for value in fields[:2]):
            raise ChatGLMError("令牌不能含空白")
        if self.web and (not self.access_token or self.is_guest):
            raise ChatGLMError("网页模式需要本人登录的非访客访问令牌")

    def save_tokens(self) -> None:
        entry = {
            "name": self.name,
            "uid": self.uid,
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
            "device_id": self.device_id,
            "input_fingerprint": self.input_fingerprint,
            "updated_at": int(time.time()),
        }
        self.state["accounts"][self.key] = entry
        try:
            save_state_entry("accounts", self.key, entry)
        except OSError:
            log("⚠️ 本地续期状态保存失败，本轮继续使用已更新的令牌")

    def http(self, method, path, token, body=None, *, raw_auth=False):
        if self.dry_run:
            raise ChatGLMError("断网预演禁止发送 HTTP 请求")
        return request_json(
            method, path, self.base_url, token, self.device_id,
            self.timeout, self.opener, body, web=self.web, raw_auth=raw_auth,
        )

    def refresh(self) -> None:
        if not self.allow_refresh or not self.refresh_token:
            raise ChatGLMError("登录态已失效，请重新获取令牌或检查续期设置")
        # 维护版沿用 Bearer。网页仅在明确拒绝原值认证时回退到 Bearer。
        for raw_auth in ((True, False) if self.web else (False,)):
            status, payload = self.http("POST", PATH_REFRESH, self.refresh_token, {}, raw_auth=raw_auth)
            if status in (401, 403) or status_code(payload) in (401, 403, 40103):
                continue
            if status != 200 and (self.web or not 200 <= status < 300):
                raise ChatGLMError("令牌续期失败（HTTP {}）".format(status))
            if self.web and (type(payload.get("status")) is not int or payload["status"] != 0):
                raise ChatGLMError(failure_message(payload, "令牌续期"))
            result = envelope(payload, "令牌续期")
            access = (result.get("access_token") or result.get("token")) if isinstance(result, dict) else None
            rotated = result.get("refresh_token") if isinstance(result, dict) else None
            if not isinstance(access, str) or rotated is not None and not isinstance(rotated, str):
                raise ChatGLMError("续期未返回有效令牌")
            access = strip_bearer(access)
            if not access:
                raise ChatGLMError("续期未返回有效访问令牌")
            self.access_token = access
            self.refresh_token = strip_bearer(rotated) or self.refresh_token
            claims = decode_jwt_claims(access)
            self.uid = str(result.get("user_id") or claim_text(claims, ("uid", "user_id", "sub")) or self.uid)
            self.is_guest = bool(claims.get("is_guest"))
            self.device_id = (
                web_device(claims, self.device_id) if self.web else
                claim_text(claims, ("device_id",)) or self.device_id
            )
            remember_sensitive(self.secrets, self.access_token, self.refresh_token, self.device_id)
            self.validate_credentials()
            if self.is_guest:
                raise ChatGLMError("续期返回访客登录态")
            if not self.web:
                self.save_tokens()
            log("令牌续期成功，{}".format("新令牌仅本轮有效" if self.web else "已保存本地状态"))
            return
        raise ChatGLMError("刷新令牌认证失败，请重新登录")

    def request(self, method, path, body=None, what="上游请求"):
        refreshed = False
        if not self.access_token:
            self.refresh()
            refreshed = True
        status, payload = self.http(method, path, self.access_token, body)
        code = status_code(payload)
        needs_refresh = (status == 401 or code == 401) if self.web else (
            status in (401, 403) or code == 40103
        )
        if needs_refresh and not refreshed and self.allow_refresh and self.refresh_token:
            self.refresh()
            status, payload = self.http(method, path, self.access_token, body)
        if not 200 <= status < 300 or self.web and status != 200:
            raise ChatGLMError("{}失败（HTTP {}）".format(what, status))
        if self.web and type(payload.get("status")) is not int:
            raise ChatGLMError("{}未返回有效业务状态".format(what))
        return payload

    def get(self, path, what="查询"):
        return self.request("GET", path, what=what)

    def post(self, path, body=None, what="提交"):
        return self.request("POST", path, body=body or {}, what=what)

    def task_center(self) -> Dict[str, Any]:
        result = envelope(self.get(PATH_TASK_CENTER, "任务中心查询"), "任务中心查询", read_only=True)
        if not isinstance(result, dict) or not isinstance(result.get("categories"), list):
            raise ChatGLMError("任务中心未返回有效分类")
        if any(not isinstance(item, dict) or not isinstance(item.get("code"), str) for item in result["categories"]):
            raise ChatGLMError("任务中心分类结构无效")
        return result

    def query_balance(self) -> float:
        member = envelope(self.get(PATH_MEMBER_INFO, "积分查询"), "积分查询", read_only=True)
        if not isinstance(member, dict):
            raise ChatGLMError("积分查询未返回有效会员数据")
        official_identity(member, self.secrets)
        return round(amount(member.get("left_score", member.get("true_left_score"))) / 100, 2)

    def web_balance(self) -> Outcome:
        payload = self.get(PATH_USER_INFO, "网页身份与余额查询")
        if payload.get("status") != 0:
            raise ChatGLMError(failure_message(payload, "网页身份与余额查询"))
        info = payload.get("result")
        if not isinstance(info, dict):
            raise ChatGLMError("网页账号查询未返回有效账号数据")
        official_identity(info, self.secrets)
        member = info.get("member_info")
        balance = amount(member.get("left_score") if isinstance(member, dict) else None, web=True)
        return Outcome("success", "当前余额 {} 分".format(balance))

    def claim_login(self) -> Outcome:
        activity_open = None
        if not self.web:
            try:
                activity_open = parse_activity_open(self.get(PATH_SCORE_ACTIVITY_OPEN, "积分活动状态查询"))
            except ChatGLMError:
                log("⚠️ 积分活动开启状态未取得，将根据领分业务结果核验")
        payload = self.post(PATH_DAILY_LOGIN_SCORE, what="每日登录积分领取")
        return daily_login_result(payload, activity_open, self.web)

    def claim_member_activity(self) -> Outcome:
        payload = self.post(PATH_SCORE_ACTIVITY_DRAW, what="会员积分活动领取")
        if message_contains(payload, ALREADY_CLAIMED):
            return Outcome("already_complete", "会员积分活动奖励已领取")
        if message_contains(payload, ACTIVITY_CLOSED):
            return Outcome("skipped", "会员积分活动未开启")
        if status_code(payload) != 0:
            raise ChatGLMError(failure_message(payload, "会员积分活动领取"))
        result = payload.get("result")
        if not isinstance(result, dict):
            raise ChatGLMError("会员积分活动未返回有效奖励数据")
        score = amount(result.get("score", result.get("reward")))
        if score:
            return Outcome("success", "会员积分活动 +{}".format(round(score / 100, 2)))
        return Outcome("skipped", "会员积分活动当前无可领取积分")

    def claim_seasonal_activity(self) -> Outcome:
        payload = self.get(PATH_SUMMER_DAY_CLAIM_STATUS, "季节活动状态查询")
        if message_contains(payload, ACTIVITY_CLOSED):
            return Outcome("skipped", "季节活动未开启")
        state = envelope(payload, "季节活动状态查询", read_only=True)
        if not isinstance(state, dict):
            raise ChatGLMError("季节活动未返回有效领取状态")
        def flag(key):
            value = state.get(key)
            if type(value) in (bool, int) and value in (0, 1):
                return bool(value)
            if key in state and value is not None:
                raise ChatGLMError("季节活动未返回有效领取状态")
            return None

        claimed, claimable = flag("claimed"), flag("claimable")
        if claimed is True:
            return Outcome("already_complete", "季节活动奖励已领取")
        if claimable is False:
            return Outcome("skipped", "季节活动当前无可领取奖励")
        if claimable is not True and not (claimable is None and claimed is False):
            raise ChatGLMError("季节活动未返回有效领取状态")
        payload = self.post(PATH_SUMMER_DAY_GIVE_SCORE, what="季节活动领取")
        if message_contains(payload, ALREADY_CLAIMED):
            return Outcome("already_complete", "季节活动奖励已领取")
        if message_contains(payload, ACTIVITY_CLOSED):
            return Outcome("skipped", "季节活动未开启")
        envelope(payload, "季节活动领取")
        return Outcome("success", "季节活动奖励已领取")

    @staticmethod
    def category(center: Dict[str, Any], code: str) -> Optional[Dict[str, Any]]:
        return next((item for item in center["categories"] if item["code"] == code), None)

    @staticmethod
    def progress(category: Optional[Dict[str, Any]]) -> Tuple[Optional[int], Optional[int]]:
        progress = (category or {}).get("progress")
        if not isinstance(progress, dict):
            return None, None

        def count(value):
            if type(value) is int and value >= 0:
                return value
            return int(value) if isinstance(value, str) and re.fullmatch(r"\d{1,9}", value) else None

        return count(progress.get("done")), count(progress.get("total"))

    def settle_tasks(self, category: Optional[Dict[str, Any]], label: str) -> Outcome:
        tasks = [] if category is None else category.get("tasks")
        if tasks is None and self.progress(category)[1] == 0:
            tasks = []
        if not isinstance(tasks, list):
            raise ChatGLMError("{}未返回有效任务列表".format(label))
        if not tasks:
            return Outcome("skipped", "{}：当前没有任务".format(label))
        claimed = points = completed = 0
        failures = []
        for index, task in enumerate(tasks, 1):
            try:
                if not isinstance(task, dict):
                    raise ChatGLMError("任务结构无效")
                raw_status = task.get("status", 0)
                if type(raw_status) is not int and not (
                    isinstance(raw_status, str) and re.fullmatch(r"\d{1,9}", raw_status)
                ):
                    raise ChatGLMError("任务状态无效")
                if int(raw_status) >= 3:
                    completed += 1
                    continue
                task_id = task.get("task_id")
                if type(task_id) not in (int, str) or not str(task_id).strip():
                    raise ChatGLMError("缺少任务标识")
                request_body = {"task_id": str(task_id).strip()}
                clicked = self.post(PATH_TASK_CLICK, request_body, "任务登记")
                if not message_contains(clicked, ("已登记", "already registered", "已完成")):
                    envelope(clicked, "任务登记")
                payload = self.post(PATH_TASK_COMPLETE, request_body, "任务结算")
                if message_contains(payload, ("已完成",) + ALREADY_CLAIMED):
                    completed += 1
                    continue
                result = envelope(payload, "任务结算")
                reward = result.get("reward") if isinstance(result, dict) else None
                if reward is not None:
                    if not isinstance(reward, dict):
                        raise ChatGLMError("任务奖励字段无效")
                    points += int(amount(reward.get("points_awarded", 0)))
                claimed += 1
            except ChatGLMError as exc:
                failures.append("第 {} 项{}".format(index, exc))
        message = "{}：完成 {} 个，已完成 {} 个，+{} 积分".format(label, claimed, completed, points)
        if failures:
            return Outcome("failed", "{}；失败 {} 个（{}）".format(
                message, len(failures), "；".join(failures[:3])
            ))
        return Outcome("success" if claimed else "already_complete", message)

    def settle_newbie(self) -> Outcome:
        marker = self.state["onboarding"].get(self.key)
        if isinstance(marker, dict) and marker.get("input_fingerprint", self.input_fingerprint) == self.input_fingerprint:
            return Outcome("already_complete", "新手任务：此前已完成")
        category = self.category(self.task_center(), "newbie")
        outcome = self.settle_tasks(category, "新手任务")
        if category is None:
            return outcome
        done, total = self.progress(self.category(self.task_center(), "newbie"))
        if done is not None and total and done >= total:
            marker = {"settled_at": int(time.time()), "input_fingerprint": self.input_fingerprint}
            try:
                save_state_entry("onboarding", self.key, marker)
            except OSError:
                return Outcome("failed", outcome.message + "；新手任务本地进度保存失败")
            self.state["onboarding"][self.key] = marker
        if done is not None and total is not None:
            return Outcome(outcome.status, outcome.message + "；回读进度 {}/{}".format(done, total))
        return outcome

    def query_snapshot(self) -> Outcome:
        balance = self.query_balance()
        center = self.task_center()
        counts = [
            count if count is not None else "?"
            for code in ("daily", "newbie") for count in self.progress(self.category(center, code))
        ]
        return Outcome("success", "余额 {} | 每日任务 {}/{} | 新手任务 {}/{}".format(balance, *counts))


def account_lines(raw: str) -> List[str]:
    return [line.strip() for line in raw.splitlines() if line.strip()]


def split_account(line: str, index: int, web: bool, secrets: set) -> Dict[str, Any]:
    name = "账号{}".format(index)
    if web or line.startswith("{"):
        try:
            value = json.loads(line)
        except (ValueError, RecursionError):
            raise ChatGLMError("账号行必须是有效 JSON 对象") from None
        if not isinstance(value, dict):
            raise ChatGLMError("账号行必须是 JSON 对象")
        access, refresh = value.get("access", ""), value.get("refresh", "")
        device = value.get("device_id", "")
        remember_sensitive(secrets, access, refresh, device)
        if any(not isinstance(field, str) for field in (access, refresh, device)):
            raise ChatGLMError("账号凭据字段必须是文本")
        if web and (not access or re.search(r"\s", access) or (
            "refresh" in value and (not refresh or re.search(r"\s", refresh))
        )):
            raise ChatGLMError("网页账号需要访问令牌，凭据不能含 Bearer 前缀或空白")
        if not web and isinstance(value.get("name"), str) and value["name"].strip():
            name = value["name"].strip()
    else:
        label, separator, credentials = line.partition("|")
        if not separator:
            raise ChatGLMError("账号行缺少凭据字段")
        name = label.strip() or name
        access, _, rest = credentials.partition("|")
        refresh, _, device = rest.partition("|")
    access, refresh, device = strip_bearer(access), strip_bearer(refresh), device.strip()
    remember_sensitive(secrets, access, refresh, device)
    if not (access or refresh):
        raise ChatGLMError("缺少访问令牌和刷新令牌")
    return {"name": name, "access_token": access, "refresh_token": refresh, "device_id": device, "web": web}


def load_accounts(secrets: set) -> List[Dict[str, Any]]:
    canonical = account_lines(os.getenv("CHATGLM_ACCOUNTS", ""))
    legacy = [os.getenv(name, "") for name in ("CHATGLM_TOKEN", "CHATGLM_REFRESH_TOKEN", "CHATGLM_DEVICE_ID")]
    web_lines = account_lines(os.getenv("ZHIPU_ACCOUNTS", ""))
    accounts = []
    for index, line in enumerate(canonical, 1):
        remember_sensitive(secrets, line)
        try:
            accounts.append(split_account(line, index, False, secrets))
        except ChatGLMError as exc:
            accounts.append({"error": str(exc), "web": False})

    if not any("error" not in account for account in accounts) and any(legacy[:2]):
        token, refresh, device = legacy
        access, refresh_token = strip_bearer(token), strip_bearer(refresh)
        remember_sensitive(secrets, token, refresh, device, access, refresh_token)
        if access or refresh_token:
            accounts = [{
                "name": "账号1", "access_token": access, "refresh_token": refresh_token,
                "device_id": device.strip(), "web": False,
            }]
        elif not accounts:
            accounts.append({"error": "缺少访问令牌和刷新令牌", "web": False})

    canonical_tokens = {account["access_token"] for account in accounts if "error" not in account}
    for line in web_lines:
        remember_sensitive(secrets, line)
        try:
            account = split_account(line, len(accounts) + 1, True, secrets)
        except ChatGLMError as exc:
            accounts.append({"error": str(exc), "web": True})
            continue
        if account["access_token"] not in canonical_tokens:
            accounts.append(account)

    keys_by_mode = {False: {}, True: {}}
    for index, account in enumerate(accounts, 1):
        if "error" in account:
            continue
        keys = keys_by_mode[account["web"]]
        claims = decode_jwt_claims(account["access_token"] or account["refresh_token"])
        base_key = claim_text(claims, ("uid", "user_id", "sub")) or account["name"]
        previous = keys.get(base_key)
        key = base_key
        while key in keys:
            key += "-{}".format(index)
        account["_key"] = key
        keys[key] = account
        if previous is not None:
            account["_ambiguous_key"] = previous["_ambiguous_key"] = True
    return accounts


def web_options() -> Tuple[bool, bool]:
    tasks = {name.strip() for name in (os.getenv("ZHIPU_TASKS") or "checkin,balance").split(",")}
    if not tasks <= {"checkin", "balance"}:
        raise ValueError("ZHIPU_TASKS 仅支持 checkin、balance")
    refresh = os.getenv("ZHIPU_ALLOW_REFRESH", "").strip().lower()
    if refresh and refresh not in TRUE_VALUES | FALSE_VALUES:
        raise ValueError("ZHIPU_ALLOW_REFRESH 只能使用布尔开关值")
    return "checkin" in tasks, refresh in TRUE_VALUES


def parse_args():
    parser = argparse.ArgumentParser(description=TASK_NAME, allow_abbrev=False)
    parser.add_argument("--only", help="仅运行指定的账号序号")
    parser.add_argument("--query", action="store_true", help="仅查询余额及任务进度")
    parser.add_argument("--skip-newbie", action="store_true", help="跳过新手任务")
    parser.add_argument("--no-notify", action="store_true", help="关闭青龙结果通知")
    # 避免 argparse 错误输出回显未知的命令行内容。
    try:
        with redirect_stderr(StringIO()):
            return parser.parse_args()
    except SystemExit as exc:
        if exc.code == 0:
            raise
        raise ValueError("命令行参数无效，可用 --help 查看选项") from None


WEB_BALANCE = "网页身份与余额核验"
DAILY_LOGIN = "每日登录积分"
AFTER_BALANCE = "领取后余额核验"
MEMBER_ACTIVITY = "会员积分活动"
SEASONAL_ACTIVITY = "季节活动"
DAILY_TASKS = "每日任务"
NEWBIE_TASKS = "新手任务"
BALANCE = "积分余额与进度"
TASK_NAMES = (WEB_BALANCE, DAILY_LOGIN, AFTER_BALANCE, MEMBER_ACTIVITY, SEASONAL_ACTIVITY, DAILY_TASKS, NEWBIE_TASKS, BALANCE)
STAT_NAMES = ("success", "already_complete", "skipped", "failed")
STATUS_CN = {"success": "成功", "already_complete": "已完成", "skipped": "跳过", "failed": "失败"}
ICON = {"success": "✅", "already_complete": "☑️", "skipped": "⏭️", "failed": "❌"}


def plan(web: bool, query_only: bool, web_checkin: bool) -> Tuple[str, ...]:
    if web:
        return (WEB_BALANCE, DAILY_LOGIN, AFTER_BALANCE) if web_checkin and not query_only else (WEB_BALANCE,)
    if query_only:
        return (BALANCE,)
    return (DAILY_LOGIN, MEMBER_ACTIVITY, SEASONAL_ACTIVITY, DAILY_TASKS, NEWBIE_TASKS, BALANCE)


def safe_error(exc: Exception) -> str:
    return str(exc) if isinstance(exc, ChatGLMError) else "任务执行异常"


def run_account(index, account, state, timeout, secrets, args, dry_run, allow_web_refresh, web_checkin):
    stages = plan(account["web"], args.query, web_checkin)
    started = time.monotonic()
    label = "账号 {}".format(index)
    log("[{}][0/{}] 校验账号配置".format(label, len(stages)))
    if "error" in account:
        config_error = account["error"]
        client = None
    else:
        try:
            client = ChatGLMClient(account, state, timeout, secrets, allow_web_refresh, dry_run)
            config_error = ""
        except (ChatGLMError, ValueError) as exc:
            # ValueError 只展示固定配置错误，避免信任底层 HTTP 库的异常文本。
            config_error = safe_error(exc) if isinstance(exc, ChatGLMError) else "接口地址或代理配置无效"
            client = None
        except Exception:
            config_error = "账号初始化异常"
            client = None
    if config_error:
        log("[{}] ❌ {}（{:.2f}秒）".format(label, config_error, time.monotonic() - started))
    else:
        log("[{}] ✅ 账号配置有效（{:.2f}秒）".format(label, time.monotonic() - started))

    outcomes = {}
    for step, name in enumerate(stages, 1):
        stage_started = time.monotonic()
        marker = "[{}][{}/{}]".format(label, step, len(stages))
        log("{} {}开始".format(marker, name))
        try:
            if config_error:
                result = Outcome("skipped", "账号配置无效，未执行")
            elif client.is_guest:
                result = Outcome("skipped", "访客账号没有积分体系")
            elif name == NEWBIE_TASKS and args.skip_newbie:
                result = Outcome("skipped", "已按 --skip-newbie 跳过")
            elif dry_run:
                result = Outcome("skipped", "断网预演，未发送请求、未修改账号")
            elif name == DAILY_LOGIN:
                result = (
                    Outcome("skipped", "领取前身份与余额核验未通过")
                    if client.web and outcomes[WEB_BALANCE].status != "success" else client.claim_login()
                )
            elif name == AFTER_BALANCE:
                result = (
                    client.web_balance() if outcomes[DAILY_LOGIN].status in ("success", "already_complete")
                    else Outcome("skipped", "领分尚未核验，未复查余额")
                )
            elif name == WEB_BALANCE:
                result = client.web_balance()
            elif name == MEMBER_ACTIVITY:
                result = client.claim_member_activity()
            elif name == SEASONAL_ACTIVITY:
                result = client.claim_seasonal_activity()
            elif name == DAILY_TASKS:
                result = client.settle_tasks(client.category(client.task_center(), "daily"), "每日任务")
            elif name == NEWBIE_TASKS:
                result = client.settle_newbie()
            elif args.query:
                result = client.query_snapshot()
            else:
                result = Outcome("success", "当前积分 {}".format(client.query_balance()))
        except Exception as exc:
            result = Outcome("failed", safe_error(exc))
        outcomes[name] = result
        log("{} {} {}（{:.2f}秒）".format(marker, ICON[result.status], result.message, time.monotonic() - stage_started))

    counts = {key: sum(result.status == key for result in outcomes.values()) for key in STAT_NAMES}
    elapsed = time.monotonic() - started
    log("[{}] 总任务 {}，{}，耗时 {:.2f}秒".format(label, len(outcomes), counts_text(counts), elapsed))
    return {"index": index, "outcomes": outcomes, "error": config_error, "counts": counts}


def counts_text(counts: Dict[str, int]) -> str:
    return "，".join("{} {}".format(STATUS_CN[key], counts[key]) for key in STAT_NAMES)


def notification_enabled() -> bool:
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in FALSE_VALUES or os.getenv("CHATGLM_NO_NOTIFY", "").strip() == "1":
        return False
    if switch not in TRUE_VALUES and switch != "auto":
        log("⚠️ QINGLONG_NOTIFY 值无效，按 auto 处理")
    selected = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selected is None:
        return True
    names = {
        CATALOG_ID, Path(__file__).name, Path(__file__).as_posix(), "candidate.py",
        "chatglm_daily.py", "scripts/chatglm_daily.py",
        "293d29f23c4b62a2", "scripts/content.js", "content.js", "candidate.js",
        "edge-ext/content.js", "scripts/candidate.js",
    }
    return any(
        fnmatch.fnmatchcase(name, selector)
        for selector in re.split(r"[,;\s]+", selected.strip()) if selector
        for name in names
    )


def call_notifier(sender, title: str, body: str):
    result = sender(title, body)
    if inspect.isawaitable(result):
        result = asyncio.run(result)
    if result is False or isinstance(result, dict) and (
        result.get("success") is False or result.get("code") not in (None, 0, 200, "0", "200")
    ):
        raise RuntimeError("通知未送达")


def notifier_worker() -> int:
    if truthy("CHATGLM_DRY_RUN") or truthy("ZHIPU_DRY_RUN") or not notification_enabled():
        return 3
    data = json.load(sys.stdin)
    title, body = data["title"], data["body"]
    api = globals().get("QLAPI")
    for module_name in ("QLAPI", "qlapi"):
        if callable(getattr(api, "systemNotify", None)):
            break
        try:
            module = importlib.import_module(module_name)
        except Exception:
            continue
        api = module if callable(getattr(module, "systemNotify", None)) else getattr(module, "QLAPI", None)
    sender = getattr(api, "systemNotify", None)
    if callable(sender):
        call_notifier(sender, title, body)
        return 0

    notify_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    paths = [Path(notify_dir)] if notify_dir else []
    paths.extend((Path("/ql/data/scripts"), Path("/ql/scripts")))
    try:
        module = importlib.import_module("notify")
    except Exception:
        module = None
    sender = getattr(module, "send", None)
    if callable(sender):
        call_notifier(sender, title, body)
        return 0
    for location in paths:
        path = location / "notify.py"
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("qinglong_notify", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except Exception:
            continue
        sender = getattr(module, "send", None)
        if callable(sender):
            call_notifier(sender, title, body)
            return 0

    node = shutil.which("node")
    if node:
        runner = (
            "const fs=require('node:fs');"
            "let m;try{m=require(process.argv[1]);}catch{process.exit(3);}"
            "if(typeof m.sendNotify!=='function')process.exit(3);"
            "const d=JSON.parse(fs.readFileSync(0,'utf8'));"
            "Promise.resolve().then(()=>m.sendNotify(d.title,d.body))"
            ".then(x=>process.exit(x===false?1:0),()=>process.exit(1));"
        )
        for location in paths:
            path = location / "sendNotify.js"
            if not path.is_file():
                continue
            result = subprocess.run(
                [node, "-e", runner, str(path.resolve())],
                input=json.dumps(data), text=True, timeout=12, check=False,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            if result.returncode != 3:
                return result.returncode
    return 3


def send_notification(body: str, dry_run: bool, no_notify: bool) -> str:
    if no_notify or not notification_enabled():
        return "disabled"
    if dry_run:
        return "dry-run"
    notify_env = os.environ.copy()
    for name in (
        "CHATGLM_ACCOUNTS", "CHATGLM_TOKEN", "CHATGLM_REFRESH_TOKEN", "CHATGLM_DEVICE_ID",
        "CHATGLM_STATE_FILE", "CHATGLM_PROXY", "ZHIPU_ACCOUNTS",
    ):
        notify_env.pop(name, None)
    try:
        result = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--notification-worker"],
            input=json.dumps({"title": TASK_NAME, "body": body}), text=True,
            env=notify_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=15, check=False,
        )
        return {0: "sent", 3: "unavailable"}.get(result.returncode, "failed")
    except (OSError, subprocess.SubprocessError):
        return "failed"


def summarize(results, account_count, error, started, started_at, dry_run, no_notify, config_exit):
    task_details = {name: {key: 0 for key in STAT_NAMES} for name in TASK_NAMES}
    for item in results:
        for name, outcome in item["outcomes"].items():
            task_details[name][outcome.status] += 1
    task_stats = {key: sum(stats[key] for stats in task_details.values()) for key in STAT_NAMES}
    task_stats["total"] = sum(task_stats.values())
    failed = sum(bool(item["error"] or item["counts"]["failed"]) for item in results)
    success = sum(
        not item["error"] and not item["counts"]["failed"]
        and bool(item["counts"]["success"] or item["counts"]["already_complete"])
        for item in results
    )
    skipped = sum(not item["error"] and item["counts"]["skipped"] == len(item["outcomes"]) for item in results)
    accounts = {"total": account_count, "success": success, "failed": failed, "skipped": skipped}
    if error:
        status, exit_code = "configuration-error", config_exit
    elif failed:
        status, exit_code = ("partial-failure" if failed < account_count else "failure"), 1
    elif dry_run:
        status, exit_code = "dry-run", 0
    elif success:
        status, exit_code = "success", 0
    else:
        status, exit_code = "failure", 1
        error = "没有取得可核验的正式业务结果"

    state_text = {
        "success": "成功", "partial-failure": "部分失败", "failure": "失败",
        "configuration-error": "配置错误", "dry-run": "断网预演完成",
    }[status]
    headline = "账号总数 {total}，成功 {success}，跳过 {skipped}，失败 {failed}".format(**accounts)
    body = [headline, "运行结果：{}".format(state_text)]
    if error:
        body.append(error)
    for item in results:
        if item["error"]:
            body.append("账号 {}：{}".format(item["index"], item["error"]))
    for name, counts in task_details.items():
        body.append("{}：{}".format(name, counts_text(counts)))
        for item in results:
            outcome = item["outcomes"].get(name)
            if outcome and (not dry_run or outcome.status == "failed"):
                body.append("  账号 {} {}：{}".format(item["index"], STATUS_CN[outcome.status], outcome.message))
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification = send_notification(("\n".join(body) + "\n" + _ql_run_footer), dry_run, no_notify)
    finished_at = now_text()
    elapsed = time.monotonic() - started

    print("-" * 56)
    log(headline)
    log("子任务总数 {}，{}".format(task_stats["total"], counts_text(task_stats)))
    for name, counts in task_details.items():
        log("{}：{}".format(name, counts_text(counts)))
    notify_status = {"disabled": "关闭", "dry-run": "预演未投递", "sent": "已投递",
                     "unavailable": "通知器不可用", "failed": "投递失败"}
    notify_icon = "⚠️ " if notification in {"failed", "unavailable"} else ""
    log("{}通知状态：{}".format(notify_icon, notify_status[notification]))
    log("完成时间：{}；总耗时 {:.2f}秒；最终状态：{}（{}）".format(
        finished_at, elapsed, status.upper(), state_text
    ))
    summary = {
        "status": status, "mode": "dry-run" if dry_run else "live",
        "accounts": accounts, "tasks": task_stats, "task_details": task_details,
        "notification": notification, "elapsedSeconds": round(elapsed, 3),
        "startedAt": started_at, "finishedAt": finished_at,
    }
    if error:
        summary["error"] = error
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


def main() -> int:
    started = time.monotonic()
    started_at = now_text()
    dry_switches = ("CHATGLM_DRY_RUN", "ZHIPU_DRY_RUN")
    # 拼错预演开关时失败闭合，连配置错误通知也保持断网。
    dry_run = any(os.getenv(name, "").strip().lower() not in FALSE_VALUES | {""} for name in dry_switches)
    print("=" * 56)
    _ql_log_print("{} | 独立维护版".format(TASK_NAME))
    log("开始时间：{}".format(started_at))
    log("运行模式：{}".format("DRY_RUN（完全断网）" if dry_run else "LIVE"))
    print("=" * 56, flush=True)
    secrets = set()
    results, selected = [], []
    error = ""
    no_notify = "--no-notify" in sys.argv[1:]
    config_exit = 2
    try:
        accounts = load_accounts(secrets)
        args = parse_args()
        no_notify = args.no_notify
        selected = [(index, account) for index, account in enumerate(accounts, 1) if not args.only or str(index) == args.only]
        if not accounts:
            raise ValueError("未配置 CHATGLM_ACCOUNTS、单账号兼容凭据或 ZHIPU_ACCOUNTS")
        if not selected:
            config_exit = 1
            raise ValueError("没有匹配的账号")
        modes = {account["web"] for _, account in selected}
        for switch in dry_switches:
            value = os.getenv(switch, "").strip().lower()
            if value and value not in TRUE_VALUES | FALSE_VALUES:
                raise ValueError("{} 只能使用布尔开关值".format(switch))
        timeouts = {False: 30.0, True: 12.0}
        web_checkin, allow_web_refresh = False, False
        mode_errors = {}
        if False in modes:
            try:
                timeouts[False] = parse_timeout()
            except ValueError as exc:
                mode_errors[False] = str(exc)
        if True in modes:
            try:
                web_checkin, allow_web_refresh = web_options()
            except ValueError as exc:
                mode_errors[True] = str(exc)
        if len(modes) == 1 and mode_errors:
            raise ValueError(next(iter(mode_errors.values())))
    except ValueError as exc:
        error = str(exc)

    log("账号数量：{}".format(len(selected)))
    if error:
        log("❌ 配置错误：{}".format(error))
    else:
        mode_label = "网页兼容" if True in modes else "每日签到维护版"
        if len(modes) == 2:
            mode_label = "维护版与网页兼容"
        log("任务模式：{}".format(mode_label))
        state = {"accounts": {}, "onboarding": {}}
        if not dry_run and False in modes and False not in mode_errors:
            state = load_state()
        for saved in state["accounts"].values():
            if isinstance(saved, dict):
                remember_sensitive(secrets, saved.get("access_token"), saved.get("refresh_token"), saved.get("device_id"))
        _ql_human_log.account_plan(selected)
        for position, (index, account) in enumerate(selected, 1):
            web = account["web"]
            if web in mode_errors:
                account.setdefault("error", mode_errors[web])
            results.append(run_account(
                index, account, state, timeouts[web], secrets, args, dry_run, allow_web_refresh, web_checkin
            ))
            if position < len(selected) and not dry_run and not web:
                time.sleep(1.0)

    return summarize(results, len(selected), error, started, started_at, dry_run, no_notify, config_exit)


if __name__ == "__main__":
    if sys.argv[1:] == ["--notification-worker"]:
        try:
            sys.exit(notifier_worker())
        except Exception:
            sys.exit(1)
    sys.exit(main())
