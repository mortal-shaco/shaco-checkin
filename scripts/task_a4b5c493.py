#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: FF14石之家签到
# cron: 47 2 * * *
# SPDX-License-Identifier: MIT
#
# MIT License
# Copyright (c) 2023 StarHeartHunt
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
#
"""FF14 石之家（Rising Stones）独立签到维护版。

上游：StarHeartHunt/ff14risingstone_sign_task，src/client.py 及同仓签到入口（MIT）。
https://github.com/StarHeartHunt/ff14risingstone_sign_task

参数获取：
1. 浏览器登录 https://ff14risingstones.web.sdo.com/
2. 打开开发者工具「网络」，选中发往石之家 API 的已登录请求
3. 复制 Cookie 中的 ff14risingstones=...（可为完整 Cookie，脚本会保留）
4. 复制与登录时一致的 User-Agent（石之家会校验 UA）
5. 写入 FF14_RS_ACCOUNT，每行一个账号，格式：Cookie|User-Agent
   仅在首个竖线处拆分，后续 UA 原文保留；不要用 & 或 @ 分隔账号。

兼容别名（与规范变量二选一）：
- FF14_RS_COOKIE 与 FF14_RS_USER_AGENT、INPUT_COOKIE 与 INPUT_USER_AGENT 各自逐行配对。
- 三组允许同时配置，先采用 FF14_RS_ACCOUNT 再读取两组旧变量；同一 ff14risingstones 会话保留
  首次出现的配置，不因附加 Cookie 的顺序、值或 User-Agent 而重复执行。不同会话继续处理。
- 上游风格 INPUT_COOKIE / INPUT_USER_AGENT 同样按行配对

可选开关（默认与上游正式入口一致）：
- FF14_RS_GET_SIGN_REWARD=1 领取当月可领签到奖励（默认开启）
- FF14_RS_CHECK_HOUSE=0 检查房屋拆除倒计时（默认关闭；发现倒计时则本账号失败）
- FF14_RS_DO_LIKE=0 / FF14_RS_DO_COMMENT=0 点赞/评论（上游正式入口已注释，默认关闭）
- FF14_RS_DO_SEAL=0 完成对应活跃印记（默认关闭）
- FF14_RS_LIKE_POST_ID / FF14_RS_COMMENT_POST_ID 目标帖子 ID（默认 8）
- FF14_RS_LOCAL_TEXT 指定评论的原始纯文本；留空才使用共享随机文案
- FF14_RS_BASE_URL / FF14_RS_IMPERSONATE / FF14_RS_TIMEOUT
- FF14_RS_DRY_RUN=1 完全断网预演

依赖：公开 PyPI 包 curl_cffi（浏览器 TLS 指纹）。不依赖私有仓库或本机预装应用。
"""
_QL_LOG_TITLE = 'FF14石之家签到'
_QL_LOG_MODE_VARS = ('FF14_RS_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('accounts',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import uuid
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

CATALOG_ID = "a4b5c4930f657b54"
TASK_NAME = "FF14石之家签到"
DEFAULT_BASE_URL = "https://apiff14risingstones.web.sdo.com"
DEFAULT_REFERER = "https://ff14risingstones.web.sdo.com/"
DEFAULT_IMPERSONATE = "chrome124"
LOCAL_FALLBACK_TEXTS = (
    "今日签到打卡",
    "石之家日常报到",
    "保持热爱，继续冒险",
    "艾欧泽亚今天也加油",
)
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failed": "❌",
}
SECRETS: List[str] = []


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
    """脱敏业务错误，可安全写入日志。"""


class ServiceStop(SafeError):
    """服务限制请求，停止同一运行的业务访问。"""


def now_text() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S%z")


def clock() -> str:
    return datetime.now().astimezone().strftime("%H:%M:%S")


def log(message: str) -> None:
    _ql_log_print("[{}] {}".format(clock(), message), flush=True)


def truthy(name: str, default: str = "0") -> bool:
    raw = os.getenv(name, default).strip().lower()
    if raw in TRUE_VALUES:
        return True
    if raw in FALSE_VALUES:
        return False
    raise SafeError("{} 必须是开关值 1/0（true/false/yes/no/on/off）".format(name))


def env_flag(name: str, default: str = "0") -> bool:
    try:
        return truthy(name, default)
    except SafeError:
        raise


def current_month() -> str:
    shanghai = timezone(timedelta(hours=8))
    return datetime.now(timezone.utc).astimezone(shanghai).strftime("%Y-%m")


def remember_secret(value: str) -> None:
    value = (value or "").strip()
    if value:
        SECRETS.append(value)


def redact(text: Any, limit: int = 180) -> str:
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    for secret in sorted(set(SECRETS), key=len, reverse=True):
        if secret and secret in value:
            value = value.replace(secret, "[已隐藏]")
    value = re.sub(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", value)
    if len(value) > limit:
        value = value[: limit - 1] + "…"
    return value


def clean_identity(value: Any) -> str:
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return ""
    text = str(value).strip()
    if not text:
        return ""
    if any(secret and secret in text for secret in SECRETS):
        return ""
    if re.search(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", text):
        return ""
    if re.search(r"(?i)(cookie|token|session|authorization|ff14risingstones\s*=)", text):
        return ""
    return "".join(ch if ch.isprintable() else " " for ch in text).strip()


def parse_timeout() -> float:
    raw = os.getenv("FF14_RS_TIMEOUT", "30").strip() or "30"
    try:
        value = float(raw)
    except ValueError as exc:
        raise SafeError("FF14_RS_TIMEOUT 必须是数字秒数") from exc
    if value < 5 or value > 120:
        raise SafeError("FF14_RS_TIMEOUT 必须在 5 到 120 秒之间")
    return value


def parse_positive_int(name: str, default: str) -> int:
    raw = os.getenv(name, default).strip() or default
    try:
        value = int(raw)
    except ValueError as exc:
        raise SafeError("{} 必须是整数".format(name)) from exc
    if value <= 0:
        raise SafeError("{} 必须是正整数".format(name))
    return value


def cookie_session(cookie: str) -> str:
    values = set()
    for part in cookie.split(";"):
        name, separator, value = part.strip().partition("=")
        if separator and name.strip().lower() == "ff14risingstones":
            values.add(value.strip())
    if not values or values == {""}:
        raise SafeError("Cookie 需包含非空的 ff14risingstones 会话值")
    if len(values) != 1:
        raise SafeError("Cookie 中存在互相冲突的 ff14risingstones 会话值")
    return next(iter(values))


def normalize_cookie(raw: str) -> str:
    cookie = raw.strip()
    if cookie.lower().startswith("cookie:"):
        cookie = cookie.split(":", 1)[1].strip()
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cookie):
        raise SafeError("Cookie 含控制字符，请重新复制")
    if not cookie:
        raise SafeError("Cookie 为空")
    if "=" not in cookie and ";" not in cookie:
        cookie = "ff14risingstones=" + cookie
    cookie_session(cookie)
    return cookie


def normalize_user_agent(raw: str) -> str:
    ua = raw.strip()
    if not ua or any(ord(ch) < 32 or ord(ch) == 127 for ch in ua):
        raise SafeError("User-Agent 无效或含控制字符")
    if len(ua) < 20:
        raise SafeError("User-Agent 过短，请使用登录时的完整浏览器标识")
    return ua


def credential_lines(name: str) -> List[str]:
    return [line.strip() for line in os.getenv(name, "").splitlines() if line.strip()]


def load_accounts() -> Tuple[List[Dict[str, str]], int]:
    accounts: List[Dict[str, str]] = []
    seen = set()
    duplicates = 0
    pairing_errors = []

    def add(raw_cookie: str, raw_user_agent: str) -> None:
        nonlocal duplicates
        cookie = normalize_cookie(raw_cookie)
        session = cookie_session(cookie)
        remember_secret(cookie)
        for part in cookie.split(";"):
            _name, separator, value = part.strip().partition("=")
            if separator and value.strip():
                remember_secret(value.strip())
        if session in seen:
            duplicates += 1
            return
        accounts.append({"cookie": cookie, "user_agent": normalize_user_agent(raw_user_agent)})
        seen.add(session)

    for line in credential_lines("FF14_RS_ACCOUNT"):
        cookie, separator, user_agent = line.partition("|")
        if not separator or not cookie.strip() or not user_agent.strip():
            raise SafeError("FF14_RS_ACCOUNT 每行格式为 Cookie|User-Agent，仅在首个竖线处拆分")
        add(cookie, user_agent)

    for cookie_name, agent_name in (("FF14_RS_COOKIE", "FF14_RS_USER_AGENT"),
                                    ("INPUT_COOKIE", "INPUT_USER_AGENT")):
        cookies, agents = credential_lines(cookie_name), credential_lines(agent_name)
        if len(cookies) != len(agents):
            pairing_errors.append(f"{cookie_name} 与 {agent_name} 必须逐行配对且数量相同")
            continue
        for cookie, user_agent in zip(cookies, agents):
            add(cookie, user_agent)
    if not accounts:
        if pairing_errors:
            raise SafeError("；".join(pairing_errors))
        raise SafeError(
            "未配置账号：请设置 FF14_RS_ACCOUNT（每行 Cookie|User-Agent），"
            "或配对填写 FF14_RS_COOKIE 与 FF14_RS_USER_AGENT"
        )
    for error in pairing_errors:
        log("⏭️ 已跳过未配对的旧配置：{}".format(error))
    return accounts, duplicates


def api_ok(code: Any) -> bool:
    if not isinstance(code, int) or isinstance(code, bool):
        return False
    return code <= 10000 or code == 10001


def already_done_message(msg: Any, code: Any) -> bool:
    text = str(msg or "")
    if code == 10001:
        return True
    return any(token in text for token in ("已签", "已领取", "已完成", "重复", "已经"))


def extract_identity(payload: Any) -> str:
    if not isinstance(payload, dict):
        return ""
    sources: List[Any] = [payload]
    data = payload.get("data")
    if isinstance(data, dict):
        sources.append(data)
        for key in ("userInfo", "user", "character", "profile"):
            nested = data.get(key)
            if isinstance(nested, dict):
                sources.append(nested)
        details = data.get("characterDetail")
        if isinstance(details, list):
            for item in details[:3]:
                if isinstance(item, dict):
                    sources.append(item)
    fields = (
        "character_name",
        "characterName",
        "CharName",
        "nickname",
        "nickName",
        "username",
        "userName",
        "displayName",
        "name",
        "uid",
        "userId",
        "id",
    )
    for source in sources:
        if not isinstance(source, dict):
            continue
        for field in fields:
            identity = clean_identity(source.get(field))
            if identity and field == "id" and identity.isdigit() and len(identity) > 12:
                continue
            if identity:
                return identity
    return ""


class HttpClient:
    def __init__(
        self,
        base_url: str,
        cookie: str,
        user_agent: str,
        timeout: float,
        impersonate: str,
        dry_run: bool,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.cookie = cookie
        self.user_agent = user_agent
        self.timeout = timeout
        self.impersonate = impersonate
        self.dry_run = dry_run
        self._session = None
        self.stop_reason = ""

    def _ensure_session(self):
        if self._session is not None:
            return self._session
        try:
            from curl_cffi import requests as curl_requests
        except ImportError as exc:
            raise SafeError("缺少公开依赖 curl_cffi，请通过青龙依赖管理从 PyPI 安装") from exc
        self._session = curl_requests
        return self._session

    def headers(self) -> Dict[str, str]:
        return {
            "accept": "application/json, text/plain, */*",
            "cache-control": "no-cache",
            "pragma": "no-cache",
            "Referer": DEFAULT_REFERER,
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "User-Agent": self.user_agent,
            "Cookie": self.cookie,
        }

    def request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        with_credential: bool = True,
        absolute_url: Optional[str] = None,
        timeout: Optional[float] = None,
        limit: int = 1024 * 1024,
    ) -> Tuple[int, Dict[str, Any], str]:
        if self.stop_reason:
            raise ServiceStop(self.stop_reason)
        if self.dry_run:
            raise SafeError("断网预演禁止 HTTP 请求")
        url = absolute_url or (self.base_url + path)
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise SafeError("仅允许 HTTPS 业务或文案地址")
        if with_credential:
            host = parsed.netloc.lower()
            base_host = urlsplit(self.base_url).netloc.lower()
            if host != base_host:
                raise SafeError("拒绝向非石之家 API 域名发送凭据")
        session = self._ensure_session()
        headers = self.headers() if with_credential else {
            "Accept": "application/json, text/plain, */*",
            "User-Agent": "Qinglong-FF14RisingStone/1.0",
        }
        try:
            kwargs = {
                "method": method.upper(),
                "url": url,
                "params": params,
                "headers": headers,
                "timeout": timeout or self.timeout,
                "allow_redirects": False,
            }
            if with_credential:
                kwargs["impersonate"] = self.impersonate
            if data is not None:
                kwargs["data"] = data
            response = session.request(**kwargs)
        except SafeError:
            raise
        except Exception as exc:
            raise SafeError("网络、超时或 TLS 校验失败") from exc
        status = int(getattr(response, "status_code", 0) or 0)
        raw = response.content or b""
        if (300 <= status < 400 or status in {401, 403, 423, 429, 451}
                or raw.lstrip().lower().startswith((b"<!doctype html", b"<html"))):
            self.stop_reason = "服务要求登录、验证或限流，停止后续业务请求"
            raise ServiceStop(self.stop_reason)
        if len(raw) > limit:
            raise SafeError("响应超过大小限制")
        text = ""
        try:
            text = raw.decode("utf-8", errors="replace")
        except Exception:
            text = ""
        payload: Dict[str, Any]
        try:
            loaded = response.json()
            payload = loaded if isinstance(loaded, dict) else {"data": loaded}
        except Exception:
            payload = {}
        code = str(payload.get("code"))
        message = str(payload.get("msg") or payload.get("message") or "").lower()
        if code in {"401", "403", "423", "429", "451"} or any(marker in message for marker in (
            "请先验证", "安全验证", "请完成验证", "请求过于频繁", "限流", "风控",
            "verification required", "too many requests", "challenge required",
        )):
            self.stop_reason = "服务要求验证或限流，停止后续业务请求"
            raise ServiceStop(self.stop_reason)
        return status, payload, text


def explicit_comment_text() -> str:
    text = os.getenv("FF14_RS_LOCAL_TEXT", "")
    if text and (not text.strip() or len(text) > 280):
        raise SafeError("FF14_RS_LOCAL_TEXT 需要有正文且最多 280 字")
    return text


def fetch_public_comment_text(dry_run: bool) -> Tuple[str, str]:
    if text := explicit_comment_text():
        return text, "保留显式提供的评论原文"
    text, error = random_text(LOCAL_FALLBACK_TEXTS, dry_run=dry_run)
    if dry_run:
        return text, "断网预演使用本地评论文案，未访问一言"
    return text, "一言不可用，已回退本地文案" if error else "使用一言文案并保留署名"



def notification_selected() -> bool:
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return True
    raw = os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "")
    if not raw.strip():
        return False
    selectors = [part for part in re.split(r"[,;\s]+", raw.strip()) if part]
    script_path = str(Path(__file__).as_posix())
    names = {
        CATALOG_ID,
        Path(__file__).name,
        "candidate.py",
        "ff14_risingstone_sign.py",
        "scripts/ff14_risingstone_sign.py",
        script_path,
    }
    for selector in selectors:
        if selector == "*":
            return True
        if any(fnmatch.fnmatch(name, selector) for name in names):
            return True
    return False


def notification_enabled() -> bool:
    value = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if value in FALSE_VALUES:
        return False
    if value in TRUE_VALUES:
        return True
    if value not in {"", "auto"}:
        log("{} QINGLONG_NOTIFY 值无效，按 auto 处理".format(ICONS["warning"]))
    return notification_selected()


def send_notification(title: str, body: str, dry_run: bool) -> str:
    if not notification_enabled():
        log("通知状态：已按 QINGLONG_NOTIFY 或脚本选择规则关闭")
        return "disabled"
    if dry_run:
        log("通知状态：断网预演仅生成脱敏摘要，不调用通知网络")
        return "dry-run"

    python_runner = (
        "import importlib,importlib.util,json,sys;"
        "sys.path.insert(0,sys.argv[2]);"
        "p=sys.argv[1];"
        "s=importlib.util.spec_from_file_location('qinglong_notify',p) if p else None;"
        "m=importlib.util.module_from_spec(s) if s else importlib.import_module('notify');"
        "s.loader.exec_module(m) if s else None;"
        "a=json.load(sys.stdin);m.send(a['title'],a['body'])"
    )
    notify_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    py_paths: List[Optional[Path]] = [None]
    if notify_dir:
        py_paths.append(Path(notify_dir) / "notify.py")
    py_paths.extend([Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")])
    for path in py_paths:
        if path is not None and not path.is_file():
            continue
        try:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    python_runner,
                    str(path) if path else "",
                    str(Path(__file__).resolve().parent),
                ],
                input=json.dumps({"title": title, "body": body}, ensure_ascii=False),
                text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
                check=False,
            )
            if completed.returncode == 0:
                log("通知状态：{} 已调用".format("notify.py" if path else "notify.send"))
                return "sent"
        except Exception:
            continue

    node = shutil.which("node")
    if node:
        js_runner = (
            "const n=require(process.argv[1]);"
            "Promise.resolve(n.sendNotify(process.argv[2],process.argv[3]))"
            ".then(()=>process.exit(0)).catch(()=>process.exit(1));"
        )
        js_paths: List[Path] = []
        if notify_dir:
            js_paths.append(Path(notify_dir) / "sendNotify.js")
        js_paths.extend(
            [Path("/ql/data/scripts/sendNotify.js"), Path("/ql/scripts/sendNotify.js")]
        )
        for path in js_paths:
            if not path.is_file():
                continue
            try:
                result = subprocess.run(
                    [node, "-e", js_runner, str(path), title, body],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=30,
                    check=False,
                )
                if result.returncode == 0:
                    log("通知状态：sendNotify.js 已调用")
                    return "sent"
            except Exception:
                continue

    log("{} 通知状态：未找到可用通知器或发送失败，不改变业务退出码".format(ICONS["warning"]))
    return "unavailable"


class AccountRun:
    def __init__(self, index: int) -> None:
        self.index = index
        self.started = time.monotonic()
        self.identity = "账号{}".format(index)
        self.stats = {
            "total": 0,
            "success": 0,
            "alreadyComplete": 0,
            "skipped": 0,
            "failed": 0,
        }
        self.ok = False
        self.errors: List[str] = []
        self.service_stopped = False

    def mark(self, state: str) -> None:
        self.stats["total"] += 1
        self.stats[state] += 1

    def stage(self, number: int, name: str, fn):
        started = time.monotonic()
        log("账号 {} · 阶段 {} {}：开始".format(self.index, number, name))
        state = "failed"
        detail = "操作未完成"
        try:
            if self.service_stopped:
                state, detail = "skipped", "服务保护已触发，未发起请求"
            else:
                state, detail = fn()
            if state not in self.stats:
                state = "failed"
            return state, detail
        except SafeError as exc:
            self.service_stopped = isinstance(exc, ServiceStop)
            state, detail = "failed", str(exc)
            self.errors.append(detail)
            raise
        except Exception:
            state, detail = "failed", "内部处理失败，已抑制异常详情"
            self.errors.append(detail)
            raise SafeError(detail) from None
        finally:
            self.mark(state)
            log(
                "账号 {} · 阶段 {} {}：{} {}（{:.2f}秒）".format(
                    self.index,
                    number,
                    name,
                    ICONS.get(state, ICONS["failed"]),
                    redact(detail),
                    time.monotonic() - started,
                )
            )


def run_account(
    index: int,
    account: Dict[str, str],
    *,
    base_url: str,
    timeout: float,
    impersonate: str,
    dry_run: bool,
    get_reward: bool,
    check_house: bool,
    do_like: bool,
    do_comment: bool,
    do_seal: bool,
    like_post_id: int,
    comment_post_id: int,
) -> Dict[str, Any]:
    run = AccountRun(index)
    client = HttpClient(
        base_url,
        account["cookie"],
        account["user_agent"],
        timeout,
        impersonate,
        dry_run,
    )

    def stage_config():
        normalize_cookie(account["cookie"])
        normalize_user_agent(account["user_agent"])
        return "success", "本地凭据格式检查通过（内容不输出）"

    try:
        run.stage(1, "配置检查", stage_config)
    except SafeError:
        run.ok = False
        elapsed = time.monotonic() - run.started
        log(
            "账号 {} 统计：总任务 {}，成功 {}，已完成 {}，跳过 {}，失败 {}，耗时 {:.2f}秒；状态 FAILED".format(
                index,
                run.stats["total"],
                run.stats["success"],
                run.stats["alreadyComplete"],
                run.stats["skipped"],
                run.stats["failed"],
                elapsed,
            )
        )
        return {
            "index": index,
            "identity": run.identity,
            "ok": False,
            "stats": run.stats,
            "elapsed": elapsed,
            "errors": run.errors,
        }

    if dry_run:
        plan = ["每日签到"]
        if get_reward:
            plan.append("领取当月签到奖励")
        if check_house:
            plan.append("房屋拆除倒计时检查")
        if do_like:
            plan.append("点赞")
        if do_comment:
            plan.append("评论")
        if do_seal:
            plan.append("活跃印记")

        def stage_dry():
            return "skipped", "DRY_RUN_OK：计划执行 {}；未发送请求或产生副作用".format(
                "、".join(plan)
            )

        try:
            run.stage(2, "断网预演", stage_dry)
            run.ok = True
        except SafeError:
            run.ok = False
        elapsed = time.monotonic() - run.started
        log(
            "账号 {} 统计：总任务 {}，成功 {}，已完成 {}，跳过 {}，失败 {}，耗时 {:.2f}秒；状态 {}".format(
                index,
                run.stats["total"],
                run.stats["success"],
                run.stats["alreadyComplete"],
                run.stats["skipped"],
                run.stats["failed"],
                elapsed,
                "DRY_RUN" if run.ok else "FAILED",
            )
        )
        return {
            "index": index,
            "identity": run.identity,
            "ok": run.ok,
            "stats": run.stats,
            "elapsed": elapsed,
            "errors": run.errors,
        }

    stage_no = 2

    def stage_signin():
        status, payload, _text = client.request(
            "POST",
            "/api/home/sign/signIn",
            params={"tempsuid": str(uuid.uuid4())},
            data={"tempsuid": str(uuid.uuid4())},
        )
        if status != 200:
            raise SafeError("签到 HTTP {}".format(status))
        code = payload.get("code")
        msg = payload.get("msg") or payload.get("message") or ""
        if not api_ok(code):
            raise SafeError("签到业务失败：{}".format(redact(msg) or "未返回成功码"))
        if already_done_message(msg, code):
            return "alreadyComplete", "今日已签到（code={}）".format(code)
        return "success", "签到成功（code={}）".format(code)

    try:
        run.stage(stage_no, "每日签到", stage_signin)
    except SafeError:
        pass
    stage_no += 1

    def stage_profile():
        status, payload, _text = client.request(
            "GET",
            "/api/home/userInfo/getUserInfo",
            params={"page": 1},
        )
        if status != 200:
            raise SafeError("用户信息 HTTP {}".format(status))
        code = payload.get("code")
        if code is not None and not api_ok(code):
            raise SafeError("用户信息业务失败")
        identity = extract_identity(payload)
        if identity:
            run.identity = identity
            log("账号 {} 身份：{}".format(index, identity))
        if check_house:
            data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
            details = data.get("characterDetail") if isinstance(data, dict) else None
            house_remain = None
            if isinstance(details, list) and details:
                first = details[0] if isinstance(details[0], dict) else {}
                house_remain = first.get("house_remain_day")
            if house_remain:
                raise SafeError("房屋拆除倒计时：{}".format(redact(house_remain)))
            return "success", "用户信息已读取；未发现房屋拆除倒计时"
        return "success", "用户信息已读取" + ("；已显示公开身份" if identity else "")

    try:
        run.stage(stage_no, "读取身份" + ("/房屋检查" if check_house else ""), stage_profile)
    except SafeError:
        pass
    stage_no += 1

    if get_reward:

        def stage_rewards():
            month = current_month()
            status, payload, _text = client.request(
                "GET",
                "/api/home/sign/signRewardList",
                params={"month": month, "tempsuid": str(uuid.uuid4())},
            )
            if status != 200:
                raise SafeError("奖励列表 HTTP {}".format(status))
            code = payload.get("code")
            if code is not None and not api_ok(code):
                raise SafeError("奖励列表业务失败")
            items = payload.get("data")
            if not isinstance(items, list):
                raise SafeError("奖励列表结构无效")
            claimed = 0
            available = 0
            for item in items:
                if not isinstance(item, dict):
                    continue
                if item.get("is_get") != 0:
                    continue
                available += 1
                reward_id = item.get("id")
                name = redact(item.get("item_name") or reward_id)
                if not isinstance(reward_id, int):
                    raise SafeError("奖励项缺少有效 id")
                r_status, r_payload, _r_text = client.request(
                    "POST",
                    "/api/home/sign/getSignReward",
                    params={"tempsuid": str(uuid.uuid4())},
                    data={
                        "id": reward_id,
                        "month": month,
                        "tempsuid": str(uuid.uuid4()),
                    },
                )
                if r_status != 200:
                    raise SafeError("领取奖励 HTTP {}".format(r_status))
                r_code = r_payload.get("code")
                if not api_ok(r_code):
                    raise SafeError("领取奖励失败：{}".format(name))
                claimed += 1
                log("账号 {} 领取奖励：{}".format(index, name))
            if available == 0:
                return "alreadyComplete", "本月无可领签到奖励"
            return "success", "领取签到奖励 {}/{} 项".format(claimed, available)

        try:
            run.stage(stage_no, "领取签到奖励", stage_rewards)
        except SafeError:
            pass
        stage_no += 1
    else:

        def stage_skip_reward():
            return "skipped", "已按配置跳过领取签到奖励"

        try:
            run.stage(stage_no, "领取签到奖励", stage_skip_reward)
        except SafeError:
            pass
        stage_no += 1

    if do_like:

        def stage_like():
            success_count = 0
            for _ in range(10):
                status, payload, _text = client.request(
                    "POST",
                    "/api/home/posts/like",
                    params={"tempsuid": str(uuid.uuid4())},
                    data={"id": like_post_id, "type": 1},
                )
                if status != 200:
                    raise SafeError("点赞 HTTP {}".format(status))
                code = payload.get("code")
                if not api_ok(code):
                    raise SafeError("点赞业务失败")
                if payload.get("data") == 1:
                    success_count += 1
                time.sleep(1)
            if success_count <= 0:
                raise SafeError("点赞未确认成功次数")
            if do_seal:
                seal_status, seal_payload, _seal_text = client.request(
                    "POST",
                    "/api/home/active/online2312/doSeal",
                    data={"type": 2},
                )
                if seal_status != 200 or not api_ok(seal_payload.get("code")):
                    raise SafeError("点赞印记提交失败")
            return "success", "点赞成功 {} 次".format(success_count)

        try:
            run.stage(stage_no, "点赞", stage_like)
        except SafeError:
            pass
        stage_no += 1
    else:

        def stage_skip_like():
            return "skipped", "上游正式入口已停用点赞；保持默认关闭"

        try:
            run.stage(stage_no, "点赞", stage_skip_like)
        except SafeError:
            pass
        stage_no += 1

    if do_comment:
        def stage_comment():
            if client.stop_reason:
                raise ServiceStop(client.stop_reason)
            comment_text, comment_source = fetch_public_comment_text(dry_run=False)
            content = "<p>{}</p>".format(escape(comment_text))
            status, payload, _text = client.request(
                "POST",
                "/api/home/posts/comment",
                params={"tempsuid": str(uuid.uuid4())},
                data={
                    "content": content,
                    "posts_id": comment_post_id,
                    "parent_id": "0",
                    "root_parent": "0",
                    "comment_pic": "",
                },
            )
            if status != 200:
                raise SafeError("评论 HTTP {}".format(status))
            code = payload.get("code")
            if not api_ok(code):
                raise SafeError("评论业务失败")
            if do_seal:
                seal_status, seal_payload, _seal_text = client.request(
                    "POST",
                    "/api/home/active/online2312/doSeal",
                    data={"type": 3},
                )
                if seal_status != 200 or not api_ok(seal_payload.get("code")):
                    raise SafeError("评论印记提交失败")
            return "success", "评论成功（{}）".format(comment_source)

        try:
            run.stage(stage_no, "评论", stage_comment)
        except SafeError:
            pass
        stage_no += 1
    else:

        def stage_skip_comment():
            return "skipped", "上游正式入口已停用评论；保持默认关闭"

        try:
            run.stage(stage_no, "评论", stage_skip_comment)
        except SafeError:
            pass
        stage_no += 1

    if do_seal:

        def stage_sign_seal():
            status, payload, _text = client.request(
                "POST",
                "/api/home/active/online2312/doSeal",
                data={"type": 1},
            )
            if status != 200:
                raise SafeError("签到印记 HTTP {}".format(status))
            code = payload.get("code")
            msg = payload.get("msg") or ""
            if not api_ok(code):
                raise SafeError("签到印记业务失败")
            if already_done_message(msg, code):
                return "alreadyComplete", "签到印记已完成"
            return "success", "签到印记已提交"

        try:
            run.stage(stage_no, "签到印记", stage_sign_seal)
        except SafeError:
            pass

    run.ok = run.stats["failed"] == 0
    elapsed = time.monotonic() - run.started
    log(
        "账号 {} 统计：总任务 {}，成功 {}，已完成 {}，跳过 {}，失败 {}，耗时 {:.2f}秒；状态 {}".format(
            index,
            run.stats["total"],
            run.stats["success"],
            run.stats["alreadyComplete"],
            run.stats["skipped"],
            run.stats["failed"],
            elapsed,
            "SUCCESS" if run.ok else "FAILED",
        )
    )
    return {
        "index": index,
        "identity": run.identity,
        "ok": run.ok,
        "stats": run.stats,
        "elapsed": elapsed,
        "errors": run.errors,
        "serviceStop": bool(client.stop_reason),
    }


def main() -> int:
    overall_started = time.monotonic()
    started_at = now_text()
    dry_run = False
    mode_printed = False
    _ql_log_print("=" * 56)
    _ql_log_print("{} | 独立维护版".format(TASK_NAME))
    _ql_log_print("开始时间：{}".format(started_at))

    try:
        dry_run = truthy("FF14_RS_DRY_RUN", "0")
        _ql_log_print("运行模式：{}".format("DRY_RUN（完全断网）" if dry_run else "LIVE"))
        _ql_log_print("=" * 56, flush=True)
        mode_printed = True
        timeout = parse_timeout()
        base_url = os.getenv("FF14_RS_BASE_URL", DEFAULT_BASE_URL).strip() or DEFAULT_BASE_URL
        parsed = urlsplit(base_url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise SafeError("FF14_RS_BASE_URL 必须是 HTTPS 根地址")
        if parsed.netloc.lower() not in {
            "apiff14risingstones.web.sdo.com",
            "ff14risingstones.web.sdo.com",
        }:
            raise SafeError("FF14_RS_BASE_URL 仅允许石之家官方域名")
        base_url = "{}://{}".format(parsed.scheme, parsed.netloc)
        impersonate = (
            os.getenv("FF14_RS_IMPERSONATE", DEFAULT_IMPERSONATE).strip() or DEFAULT_IMPERSONATE
        )
        get_reward = env_flag("FF14_RS_GET_SIGN_REWARD", "1")
        check_house = env_flag("FF14_RS_CHECK_HOUSE", "0")
        do_like = env_flag("FF14_RS_DO_LIKE", "0")
        do_comment = env_flag("FF14_RS_DO_COMMENT", "0")
        if do_comment:
            explicit_comment_text()
        do_seal = env_flag("FF14_RS_DO_SEAL", "0")
        like_post_id = parse_positive_int("FF14_RS_LIKE_POST_ID", "8")
        comment_post_id = parse_positive_int("FF14_RS_COMMENT_POST_ID", "8")
        accounts, duplicate_accounts = load_accounts()
    except SafeError as exc:
        if not mode_printed:
            _ql_log_print("运行模式：配置检查失败")
            _ql_log_print("=" * 56, flush=True)
        log("账号数量：0")
        log("[0/0] ❌ 配置错误：{}".format(redact(exc)))
        body = "账号总数：0；成功：0；失败：1；状态：配置错误"
        footer, _ = random_text(dry_run=True)
        notify_state = send_notification(TASK_NAME, f"{body}\n{footer}", dry_run)
        finished_at = now_text()
        _ql_log_print("-" * 56)
        _ql_log_print("账号结果：总数 0，成功 0，失败 1")
        _ql_log_print("子任务结果：总数 0，成功 0，已完成 0，跳过 0，失败 0")
        _ql_log_print("总耗时：{:.2f}秒".format(time.monotonic() - overall_started))
        _ql_log_print("完成时间：{}".format(finished_at))
        _ql_log_print("通知状态：{}".format(notify_state))
        _ql_log_print("最终状态：CONFIG_ERROR")
        _ql_log_print(
            "TASK_SUMMARY="
            + json.dumps(
                {
                    "status": "configuration-error",
                    "mode": "dry-run" if dry_run else "live",
                    "accounts": {"total": 0, "success": 0, "failed": 1},
                    "tasks": {
                        "total": 0,
                        "success": 0,
                        "alreadyComplete": 0,
                        "skipped": 0,
                        "failed": 0,
                    },
                    "notification": notify_state,
                    "startedAt": started_at,
                    "finishedAt": finished_at,
                },
                ensure_ascii=False,
                separators=(",", ":"),
            ),
            flush=True,
        )
        print(footer, flush=True)
        return 2

    configured_accounts = len(accounts) + duplicate_accounts
    log("账号数量：{}；相同会话跳过 {}；待处理 {}".format(configured_accounts, duplicate_accounts, len(accounts)))
    results = []
    for index, account in enumerate(accounts, 1):
        results.append(run_account(
            index,
            account,
            base_url=base_url,
            timeout=timeout,
            impersonate=impersonate,
            dry_run=dry_run,
            get_reward=get_reward,
            check_house=check_house,
            do_like=do_like,
            do_comment=do_comment,
            do_seal=do_seal,
            like_post_id=like_post_id,
            comment_post_id=comment_post_id,
        ))
        if results[-1].get("serviceStop"):
            log("⏭️ 服务保护已触发，跳过剩余 {} 个账号".format(len(accounts) - index))
            break

    account_success = sum(1 for item in results if item["ok"])
    account_failed = len(results) - account_success
    accounts_skipped = configured_accounts - len(results)
    task_stats = {
        key: sum(item["stats"][key] for item in results)
        for key in ("total", "success", "alreadyComplete", "skipped", "failed")
    }
    if dry_run and account_failed == 0:
        status = "dry-run"
        exit_code = 0
    elif account_failed == 0:
        status = "success"
        exit_code = 0
    elif account_success:
        status = "partial-failure"
        exit_code = 1
    else:
        status = "failure"
        exit_code = 1

    body = "账号总数：{}；成功：{}；失败：{}；跳过：{}；状态：{}".format(
        configured_accounts, account_success, account_failed, accounts_skipped, status
    )
    footer, _ = random_text(dry_run=dry_run or bool(results and results[-1].get("serviceStop")), timeout=3.0)
    notify_state = send_notification(TASK_NAME, f"{body}\n{footer}", dry_run)
    finished_at = now_text()
    elapsed = time.monotonic() - overall_started
    _ql_log_print("\n" + "-" * 56)
    _ql_log_print(
        "账号结果：总数 {}，成功 {}，失败 {}，跳过 {}".format(
            configured_accounts, account_success, account_failed, accounts_skipped
        )
    )
    _ql_log_print(
        "子任务结果：总数 {total}，成功 {success}，已完成 {alreadyComplete}，跳过 {skipped}，失败 {failed}".format(
            **task_stats
        )
    )
    _ql_log_print("总耗时：{:.2f}秒".format(elapsed))
    _ql_log_print("完成时间：{}".format(finished_at))
    _ql_log_print("通知状态：{}".format(notify_state))
    _ql_log_print("最终状态：{}".format(status.upper()))
    _ql_log_print(
        "TASK_SUMMARY="
        + json.dumps(
            {
                "status": status,
                "mode": "dry-run" if dry_run else "live",
                "accounts": {
                    "total": configured_accounts,
                    "success": account_success,
                    "failed": account_failed,
                    "skipped": accounts_skipped,
                    "duplicateSessions": duplicate_accounts,
                },
                "tasks": task_stats,
                "notification": notify_state,
                "elapsedSeconds": round(elapsed, 3),
                "startedAt": started_at,
                "finishedAt": finished_at,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        flush=True,
    )
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
