#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 奥波莱大学Moodle作业监控
# cron: */5 * * * *
#
# 来源：Anav0/uo-moodle-notifier main.py（GPL-3.0-only）
# https://gitlab.com/Anav0/uo-moodle-notifier
# 提交：d5fd430e7515f13157eb034ee7ea097439fb7dd9
# SPDX-License-Identifier: GPL-3.0-only
#
# Copyright (C) Anav0 and contributors
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version. See the LICENSE file distributed
# with the upstream project for the full text of the GPL-3.0 license.
#
"""奥波莱大学 Moodle 课程作业变更监控 - 青龙维护版。

功能清点（相对上游 main.py）：
- 使用 Moodle 账号登录固定站点 moodle.math.uni.opole.pl（可用环境变量覆盖基址）
- 读取指定课程页上的作业（assign）活动列表
- 与本地缓存的作业 ID 集合比较，检测新增或移除
- 变更时输出作业短列表并通过青龙通知推送脱敏摘要
- 将当前作业 ID 写入本地状态文件，供下次定时运行对比
- 移除交互式 getpass、桌面 notify-send、无限轮询 sleep、无超时请求与原始页面打印
- 改为青龙 Cron 单次检查、逐行多账号、UO_MOODLE_DRY_RUN 断网预演、
  标准库 HTTPS、时间轴日志、青龙通知与 TASK_SUMMARY

UO_MOODLE_ACCOUNTS：每个非空行一个账号，格式
username|password|course_id；先按最后一个 | 取出课程 ID，再按第一个 |
分割用户名与密码，密码中后续 | 原样保留。
兼容单账号别名：UO_MOODLE_USERNAME + UO_MOODLE_PASSWORD + UO_MOODLE_COURSE_ID
（仅当规范变量为空时生效）。
UO_MOODLE_BASE_URL：Moodle 根地址，默认 https://moodle.math.uni.opole.pl
UO_MOODLE_STATE_DIR：作业 ID 缓存目录，默认脚本旁 uo_moodle_state
新缓存按站点、账号和课程隔离。旧 course-*.txt 缓存保留，不自动作为任何账号的基线。
UO_MOODLE_TIMEOUT：单次 HTTPS 请求超时秒数，默认 20，范围 5..60
UO_MOODLE_DRY_RUN=1：完全断网预演，只校验配置与流程，不发起网络请求、不写状态
建议 Cron：*/5 * * * *（对应上游默认约 5 分钟检查一次）。
不打印密码、Cookie、Token、会话值或原始响应。
本脚本不发布帖子、评论或分享文字。
"""
from __future__ import annotations

_QL_LOG_TITLE = '奥波莱大学Moodle作业监控'
_QL_LOG_MODE_VARS = ('UO_MOODLE_DRY_RUN',)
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

from contextlib import contextmanager
import fcntl
import fnmatch
import hashlib
import html
import http.cookiejar
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

TITLE = "奥波莱大学Moodle作业监控"
CATALOG_ID = "6bed5fef3c9bac1c"
ACCOUNTS_ENV = "UO_MOODLE_ACCOUNTS"
DRY_RUN_ENV = "UO_MOODLE_DRY_RUN"
TIMEOUT_ENV = "UO_MOODLE_TIMEOUT"
BASE_URL_ENV = "UO_MOODLE_BASE_URL"
STATE_DIR_ENV = "UO_MOODLE_STATE_DIR"
DEFAULT_BASE_URL = "https://moodle.math.uni.opole.pl"
DEFAULT_TIMEOUT = 20
MAX_BYTES = 1024 * 1024
TRUE_VALUES = {"1", "true", "yes", "on", "y"}
FALSE_VALUES = {"0", "false", "no", "off", "n"}
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
STATES = ("success", "alreadyComplete", "skipped", "failure")
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:137.0) "
    "Gecko/20100101 Firefox/137.0"
)
LOGIN_TOKEN_RE = re.compile(r'name="logintoken"\s+value="([^"]+)"', re.I)
ASSIGN_RE = re.compile(
    r'<li class="activity assign modtype_assign\s*"[^>]*>.*?'
    r'(https?://[^"\']+/mod/assign/view\.php\?id=(\d+))".*?'
    r'<span class="instancename">(.*?)<span',
    re.I | re.S,
)
COURSE_NAME_RE = re.compile(
    r'class="page-header-headings"><h1>(.*?)</h1>',
    re.I | re.S,
)
IDENTITY_RE = re.compile(
    r'(?:id="action-menu-toggle-\d+"[^>]*>\s*<span[^>]*>\s*([^<]{1,64})\s*</span>)'
    r'|(?:class="[^"]*usertext[^"]*"[^>]*>\s*([^<]{1,64}))'
    r'|(?:logininfo[^>]*>.*?>([^<]{1,64}))',
    re.I | re.S,
)
COOKIE_CONSENT_HINT = "Przyjmowanie cookies"
LOGIN_FAIL_HINTS = (
    "logintoken",
    "invalidlogin",
    "loginerrors",
    "errormessage",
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


class SafeError(Exception):
    """只允许固定的脱敏说明进入日志。"""


class Assignment:
    def __init__(self, assign_id: str, name: str, link: str) -> None:
        self.id = assign_id
        self.name = plain(name)
        self.link = link

    def short(self) -> str:
        return "{} {}".format(self.id, self.name)


def clock() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def log(text: str) -> None:
    _ql_log_print("[{}] {}".format(time.strftime("%H:%M:%S"), text), flush=True)


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def plain(value: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]*>", "", value or "")).split())


def redact(text: str, secrets: List[str]) -> str:
    result = str(text or "")
    for secret in sorted(
        {item for item in secrets if item},
        key=len,
        reverse=True,
    ):
        result = result.replace(secret, "[已脱敏]")
    return result


def resolve_timeout() -> float:
    raw = env(TIMEOUT_ENV)
    if not raw:
        return float(DEFAULT_TIMEOUT)
    try:
        value = float(raw)
    except ValueError as exc:
        raise SafeError("{} 须为数字秒数".format(TIMEOUT_ENV)) from exc
    if value < 5 or value > 60:
        raise SafeError("{} 须在 5 到 60 秒之间".format(TIMEOUT_ENV))
    return value


def moodle_site(base_url: str) -> Tuple[str, int, str]:
    try:
        parsed = urllib.parse.urlsplit(base_url)
        port = parsed.port
    except ValueError:
        raise SafeError("Moodle 根地址的主机或端口无效") from None
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or port == 0
        or any(char.isspace() for char in base_url)
        or any(char in base_url for char in "?#\\")
    ):
        raise SafeError("{} 须为无凭据、查询或片段的 HTTPS Moodle 根地址".format(BASE_URL_ENV))
    return parsed.hostname, 443 if port is None else port, parsed.path.rstrip("/")


def resolve_base_url() -> str:
    raw = env(BASE_URL_ENV, DEFAULT_BASE_URL).rstrip("/")
    moodle_site(raw)
    return raw


def resolve_state_dir() -> Path:
    raw = env(STATE_DIR_ENV)
    if raw:
        path = Path(raw).expanduser()
    else:
        path = Path(__file__).resolve().parent / "uo_moodle_state"
    return path


def parse_account_line(line: str) -> Dict[str, str]:
    text = line.strip()
    if "|" not in text:
        raise SafeError(
            "账号行须为 username|password|course_id（密码可含 |，课程 ID 在末段）"
        )
    left, course_id = text.rsplit("|", 1)
    course_id = course_id.strip()
    if not re.fullmatch(r"[0-9]+", course_id) or not course_id.lstrip("0"):
        raise SafeError("课程 ID 须为正整数字符串")
    if "|" not in left:
        raise SafeError("账号行缺少密码字段，格式 username|password|course_id")
    username, password = left.split("|", 1)
    username = username.strip()
    password = password.strip()
    if not username:
        raise SafeError("用户名不能为空")
    if not password:
        raise SafeError("密码不能为空")
    return {
        "username": username,
        "password": password,
        "course_id": course_id,
    }


def load_accounts() -> List[Dict[str, str]]:
    raw = os.environ.get(ACCOUNTS_ENV, "")
    accounts: List[Dict[str, str]] = []
    if raw.strip():
        for line in raw.splitlines():
            text = line.strip()
            if not text or text.startswith("#"):
                continue
            accounts.append(parse_account_line(text))
        if not accounts:
            raise SafeError("{} 仅含空行或注释，未解析到账号".format(ACCOUNTS_ENV))
        return accounts

    username = env("UO_MOODLE_USERNAME")
    password = env("UO_MOODLE_PASSWORD")
    course_id = env("UO_MOODLE_COURSE_ID")
    if username or password or course_id:
        if not (username and password and course_id):
            raise SafeError(
                "兼容别名须同时提供 UO_MOODLE_USERNAME、"
                "UO_MOODLE_PASSWORD、UO_MOODLE_COURSE_ID"
            )
        return [
            parse_account_line("{}|{}|{}".format(username, password, course_id))
        ]
    raise SafeError(
        "未配置账号：请设置 {}，每行 username|password|course_id".format(ACCOUNTS_ENV)
    )


def state_file_for(base_url: str, username: str, course_id: str, state_dir: Path) -> Path:
    key = json.dumps((moodle_site(base_url), username, course_id.lstrip("0")), separators=(",", ":"))
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return state_dir / "v1-{}.json".format(digest)


@contextmanager
def state_lock(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path.with_suffix(".lock"), os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(descriptor, "rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def read_ids(path: Path) -> Optional[List[str]]:
    malformed = "作业缓存格式无效，已保留原文件供检查"
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (ValueError, RecursionError):
        raise SafeError(malformed) from None
    if (
        not isinstance(document, dict)
        or document.keys() != {"version", "assignmentIds"}
        or type(document["version"]) is not int
        or document["version"] != 1
    ):
        raise SafeError(malformed)
    ids = document.get("assignmentIds")
    if (
        not isinstance(ids, list)
        or any(not isinstance(item, str) or not item.isdecimal() for item in ids)
        or len(set(ids)) != len(ids)
    ):
        raise SafeError(malformed)
    return ids


def write_ids(path: Path, ids: List[str]) -> None:
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".moodle-state-", delete=False) as temporary:
            temporary_path = Path(temporary.name)
            json.dump({"version": 1, "assignmentIds": ids}, temporary)
            temporary.write("\n")
            temporary.flush()
            os.fsync(temporary.fileno())
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def ids_differ(left: List[str], right: List[str]) -> bool:
    return set(left) != set(right)


class MoodleClient:
    def __init__(self, base_url: str, timeout: float, secrets: List[str]) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.secrets = secrets
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar)
        )

    def _request(
        self,
        method: str,
        url: str,
        data: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, str, str]:
        req_headers = {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        }
        if headers:
            req_headers.update(headers)
        request = urllib.request.Request(
            url, data=data, headers=req_headers, method=method
        )
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                raw = response.read(MAX_BYTES + 1)
                if len(raw) > MAX_BYTES:
                    raise SafeError("响应过大，已中止解析")
                charset = response.headers.get_content_charset() or "utf-8"
                text = raw.decode(charset, errors="replace")
                final_url = response.geturl()
                return int(response.status), final_url, text
        except SafeError:
            raise
        except urllib.error.HTTPError as exc:
            raw = exc.read(MAX_BYTES + 1) if exc.fp else b""
            if len(raw) > MAX_BYTES:
                raise SafeError("HTTP {} 且响应过大".format(exc.code)) from exc
            text = raw.decode("utf-8", errors="replace")
            return int(exc.code), exc.geturl() if hasattr(exc, "geturl") else url, text
        except urllib.error.URLError as exc:
            raise SafeError(
                "网络错误：{}".format(redact(str(exc.reason), self.secrets))
            ) from exc
        except Exception as exc:
            raise SafeError(
                "请求失败：{}".format(redact(str(exc), self.secrets))
            ) from exc

    def get(self, path_or_url: str) -> Tuple[int, str, str]:
        url = (
            path_or_url
            if path_or_url.startswith("http")
            else self.base_url + path_or_url
        )
        return self._request("GET", url)

    def post_form(self, url: str, payload: Dict[str, str]) -> Tuple[int, str, str]:
        body = urllib.parse.urlencode(payload).encode("utf-8")
        return self._request(
            "POST",
            url,
            data=body,
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
            },
        )

    def login(self, username: str, password: str) -> None:
        login_url = self.base_url + "/login/index.php"
        status, _, login_html = self.get(login_url)
        if status >= 400:
            raise SafeError("登录页 HTTP {}".format(status))
        tokens = LOGIN_TOKEN_RE.findall(login_html)
        if not tokens:
            raise SafeError("未能从登录页提取 logintoken")
        payload = {
            "anchor": "",
            "username": username,
            "password": password,
            "logintoken": tokens[0],
        }
        status, final_url, text = self.post_form(login_url, payload)
        if status >= 400:
            raise SafeError("登录请求 HTTP {}".format(status))
        lowered = text.lower()
        if "logintoken" in lowered and (
            "invalidlogin" in lowered
            or "loginerrors" in lowered
            or "/login/index.php" in final_url
        ):
            raise SafeError("登录失败：用户名或密码无效，或站点拒绝会话")
        if COOKIE_CONSENT_HINT in text:
            # 部分会话仍提示 Cookie 同意页，再尝试一次登录刷新会话
            status, final_url, text = self.post_form(login_url, payload)
            if status >= 400:
                raise SafeError("Cookie 同意后重登 HTTP {}".format(status))
            if "logintoken" in text.lower() and "/login/index.php" in final_url:
                raise SafeError("登录后仍停留在登录页")

    def course_page(self, course_id: str) -> Tuple[str, str]:
        url = self.base_url + "/course/view.php?id={}".format(course_id)
        status, final_url, text = self.get(url)
        if status >= 400:
            raise SafeError("课程页 HTTP {}".format(status))
        if COOKIE_CONSENT_HINT in text or (
            "logintoken" in text.lower() and "/login/index.php" in final_url
        ):
            raise SafeError("会话失效，课程页要求重新登录")
        return final_url, text


def extract_course_name(html_text: str) -> str:
    match = COURSE_NAME_RE.search(html_text or "")
    if not match:
        return ""
    return plain(match.group(1))


def extract_identity(html_text: str, secrets: List[str]) -> str:
    match = IDENTITY_RE.search(html_text or "")
    if not match:
        return ""
    value = next((group for group in match.groups() if group), "")
    value = plain(value)
    value = redact(value, secrets)
    if not value or value in {"登录", "Log in", "Guest", "游客"}:
        return ""
    return value[:64]


def search_assignments(html_text: str, base_url: str) -> List[Assignment]:
    found: List[Assignment] = []
    for link, assign_id, name in ASSIGN_RE.findall(html_text or ""):
        if not link.startswith("http"):
            link = base_url.rstrip("/") + "/" + link.lstrip("/")
        found.append(Assignment(assign_id, name, link))
    # 去重保序
    seen = set()
    unique: List[Assignment] = []
    for item in found:
        if item.id in seen:
            continue
        seen.add(item.id)
        unique.append(item)
    return unique


def notification_enabled() -> Tuple[bool, str]:
    switch = env("QINGLONG_NOTIFY", "auto").lower() or "auto"
    if switch in FALSE_VALUES:
        return False, "全局通知已关闭"
    if switch in TRUE_VALUES:
        return True, "全局通知已启用"
    if switch != "auto":
        return False, "通知开关无效，仅允许 auto 或布尔值"
    selectors = re.split(r"[,;\s]+", env("QINGLONG_NOTIFY_SCRIPTS"))
    script = Path(__file__).resolve()
    identities = {
        CATALOG_ID,
        script.name,
        "main.py",
        "uo_moodle_notifier.py",
        "candidate.py",
        "scripts/uo_moodle_notifier.py",
        "uo_moodle_notifier",
    }
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            identities.add(script.relative_to(root).as_posix())
        except ValueError:
            pass
    enabled = any(
        selector
        and any(fnmatch.fnmatchcase(identity, selector) for identity in identities)
        for selector in selectors
    )
    return enabled, "已匹配通知选择列表" if enabled else "默认仅通知名单内脚本，本任务未被选择"


def notify(body: str, dry_run: bool) -> str:
    enabled, reason = notification_enabled()
    if not enabled:
        log("通知：⏭️ " + reason)
        return "disabled"
    if dry_run:
        log("通知：⏭️ 断网预演禁止执行可能联网的通知模块；摘要已生成")
        return "dry-run-skipped"
    paths: List[Path] = []
    directory = env("QINGLONG_NOTIFY_DIR")
    if directory:
        paths.append(Path(directory).expanduser() / "notify.py")
    paths.extend(
        [
            Path("/ql/data/scripts/notify.py"),
            Path("/ql/scripts/notify.py"),
        ]
    )
    try:
        module = None
        try:
            import notify as imported  # type: ignore

            module = imported
        except Exception:
            module = None
            for path in paths:
                if path.is_file():
                    spec = importlib.util.spec_from_file_location(
                        "qinglong_notify", path
                    )
                    if spec is None or spec.loader is None:
                        continue
                    candidate = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(candidate)
                    module = candidate
                    break
        if module is not None and callable(getattr(module, "send", None)):
            outcome: List[bool] = []

            def deliver() -> None:
                try:
                    module.send(TITLE, body)
                    outcome.append(True)
                except Exception:
                    outcome.append(False)

            worker = threading.Thread(target=deliver, daemon=True)
            worker.start()
            worker.join(20)
            if outcome and outcome[0]:
                log("通知：✅ 脱敏总结已交给青龙 notify.py")
                return "sent"
            log("通知：⚠️ 投递失败或超时；保留业务退出码")
            return "unavailable-or-failed"
        node = shutil.which("node")
        if node:
            for path in paths:
                js_path = path.with_name("sendNotify.js")
                if not js_path.is_file():
                    continue
                result = subprocess.run(
                    [
                        node,
                        "-e",
                        "Promise.resolve(require(process.argv[1]).sendNotify("
                        "process.argv[2],process.argv[3])).catch(()=>process.exit(1))",
                        str(js_path),
                        TITLE,
                        body,
                    ],
                    timeout=20,
                    capture_output=True,
                    check=False,
                )
                if result.returncode == 0:
                    log("通知：✅ 脱敏总结已交给青龙 sendNotify.js")
                    return "sent"
        log("通知：⚠️ 青龙适配器不可用；保留业务退出码")
        return "unavailable-or-failed"
    except Exception:
        log("通知：⚠️ 适配器发现或调用失败；保留业务退出码")
        return "unavailable-or-failed"


class AccountResult:
    def __init__(self, number: int) -> None:
        self.number = number
        self.status = "failure"
        self.identity = "账号{}".format(number)
        self.stats = {key: 0 for key in STATES}
        self.started = time.monotonic()
        self.message = ""
        self.changed = False
        self.assignment_count = 0


def run_account(
    result: AccountResult,
    account: Dict[str, str],
    base_url: str,
    state_dir: Path,
    timeout: float,
    dry_run: bool,
) -> None:
    username = account["username"]
    password = account["password"]
    course_id = account["course_id"]
    state_path = state_file_for(base_url, username, course_id, state_dir)
    secrets = [password, username]
    stages = [
        (1, "校验账号与课程参数"),
        (2, "登录 Moodle"),
        (3, "读取课程作业并比对缓存"),
    ]
    total_stages = len(stages)
    log("账号 {}：开始处理；子任务 {} 项".format(result.number, total_stages))
    client: Optional[MoodleClient] = None
    for index, name in stages:
        tick = time.monotonic()
        log("账号 {} 阶段 {}/{}：{}".format(result.number, index, total_stages, name))
        if dry_run:
            result.stats["skipped"] += 1
            log(
                "{} 参数及流程有效，未发送请求、未读写状态；耗时 {:.2f} 秒".format(
                    ICONS["skipped"], time.monotonic() - tick
                )
            )
            continue
        try:
            if index == 1:
                result.stats["success"] += 1
                log(
                    "{} 账号参数有效，课程 ID={}；耗时 {:.2f} 秒".format(
                        ICONS["success"],
                        course_id,
                        time.monotonic() - tick,
                    )
                )
            elif index == 2:
                client = MoodleClient(base_url, timeout, secrets)
                client.login(username, password)
                result.stats["success"] += 1
                log(
                    "{} 登录流程完成；耗时 {:.2f} 秒".format(
                        ICONS["success"], time.monotonic() - tick
                    )
                )
            else:
                assert client is not None
                with state_lock(state_path):
                    previous_ids = read_ids(state_path)
                    _, html_text = client.course_page(course_id)
                    if COOKIE_CONSENT_HINT in html_text:
                        client.login(username, password)
                        _, html_text = client.course_page(course_id)
                    course_name = extract_course_name(html_text)
                    if course_name:
                        log("课程名称：{}".format(redact(course_name, secrets)))
                    else:
                        log("未解析到课程名称，继续比对作业列表")
                    identity = extract_identity(html_text, secrets)
                    if identity:
                        result.identity = identity
                        log("账号 {} 官方身份：{}".format(result.number, identity))
                    else:
                        log("账号 {}：页面未返回公开身份，使用账号序号".format(result.number))
                    assignments = search_assignments(html_text, base_url)
                    current_ids = [item.id for item in assignments]
                    result.assignment_count = len(assignments)
                    if previous_ids is None:
                        write_ids(state_path, current_ids)
                        result.stats["success"] += 1
                        result.status = "success"
                        result.message = "首次缓存 {} 个作业 ID".format(len(current_ids))
                        log("{} {}".format(ICONS["success"], result.message))
                    elif ids_differ(current_ids, previous_ids):
                        write_ids(state_path, current_ids)
                        result.changed = True
                        result.stats["success"] += 1
                        result.status = "success"
                        result.message = "作业列表已变更，当前 {} 项".format(len(assignments))
                        log("{} {}".format(ICONS["success"], result.message))
                        short_list = "；".join(item.short() for item in assignments) or "无"
                        log("当前作业短列表：{}".format(redact(short_list, secrets)[:500]))
                    else:
                        result.stats["alreadyComplete"] += 1
                        result.status = "alreadyComplete"
                        result.message = "无新作业（{} 项，与缓存一致）".format(len(assignments))
                        log("{} {}".format(ICONS["alreadyComplete"], result.message))
                log(
                    "{} 阶段完成；耗时 {:.2f} 秒".format(
                        ICONS["success"], time.monotonic() - tick
                    )
                )
        except SafeError as error:
            result.stats["failure"] += 1
            for pending in range(index + 1, total_stages + 1):
                result.stats["skipped"] += 1
                log(
                    "账号 {} 阶段 {}/{}：⏭️ 因前置失败跳过".format(
                        result.number, pending, total_stages
                    )
                )
            result.status = "failure"
            result.message = redact(str(error), secrets)
            log(
                "{} 账号 {} 阶段 {} 失败：{}；耗时 {:.2f} 秒".format(
                    ICONS["failure"],
                    result.number,
                    index,
                    result.message,
                    time.monotonic() - tick,
                )
            )
            return
        except Exception:
            result.stats["failure"] += 1
            for pending in range(index + 1, total_stages + 1):
                result.stats["skipped"] += 1
            result.status = "failure"
            result.message = "未预期本地错误"
            log(
                "{} 账号 {} 阶段 {} 失败：未预期本地错误，详情已抑制；耗时 {:.2f} 秒".format(
                    ICONS["failure"],
                    result.number,
                    index,
                    time.monotonic() - tick,
                )
            )
            return
    if dry_run:
        result.status = "dry-run"
        result.stats["success"] = 0
        result.message = "断网预演通过"
    elapsed = time.monotonic() - result.started
    log(
        "账号 {}（{}）统计：总任务 {}，成功 {}，已完成 {}，跳过 {}，失败 {}，耗时 {:.2f} 秒".format(
            result.number,
            result.identity,
            total_stages,
            result.stats["success"],
            result.stats["alreadyComplete"],
            result.stats["skipped"],
            result.stats["failure"],
            elapsed,
        )
    )


def main() -> int:
    started = time.monotonic()
    started_at = clock()
    dry_setting = env(DRY_RUN_ENV, "0").lower()
    dry_run = dry_setting in TRUE_VALUES
    accounts_data: List[Dict[str, str]] = []
    timeout = float(DEFAULT_TIMEOUT)
    base_url = DEFAULT_BASE_URL
    state_dir = Path(__file__).resolve().parent / "uo_moodle_state"
    config_error: Optional[str] = None

    log("========== {} ==========".format(TITLE))
    log(
        "🚀 开始时间：{}；运行模式：{}；账号数：待解析".format(
            started_at, "断网预演" if dry_run else "真实执行"
        )
    )

    try:
        if dry_setting not in TRUE_VALUES | FALSE_VALUES | {""}:
            raise SafeError("{} 配置无效，停止执行".format(DRY_RUN_ENV))
        timeout = resolve_timeout()
        base_url = resolve_base_url()
        state_dir = resolve_state_dir()
        accounts_data = load_accounts()
        log(
            "运行模式：{}；账号数：{}；请求超时：{}秒；基址：{}".format(
                "断网预演" if dry_run else "真实执行",
                len(accounts_data),
                int(timeout) if timeout.is_integer() else timeout,
                base_url,
            )
        )
    except SafeError as error:
        config_error = str(error)
        log("阶段 0 参数配置：❌ " + config_error)

    results: List[AccountResult] = []
    if config_error is None:
        for number, account in enumerate(accounts_data, 1):
            item = AccountResult(number)
            results.append(item)
            run_account(
                item,
                account,
                base_url,
                state_dir,
                timeout,
                dry_run,
            )
            if not dry_run and number != len(accounts_data):
                time.sleep(1)

    account_total = len(accounts_data)
    counts = {
        "success": sum(1 for item in results if item.status == "success"),
        "alreadyComplete": sum(
            1 for item in results if item.status == "alreadyComplete"
        ),
        "failure": sum(1 for item in results if item.status == "failure"),
        "dry-run": sum(1 for item in results if item.status == "dry-run"),
    }
    succeeded = counts["success"] + counts["alreadyComplete"]
    failed = account_total if config_error else counts["failure"]
    exit_code = 1 if config_error or failed else 0
    if config_error:
        status = "configuration-error"
    elif failed and (succeeded or counts["dry-run"]):
        status = "partial-failure"
    elif failed:
        status = "failure"
    elif dry_run:
        status = "dry-run"
    else:
        status = "success"
    tasks = {key: sum(item.stats[key] for item in results) for key in STATES}
    changed_accounts = sum(1 for item in results if item.changed)
    body = (
        "状态：{}；账号总数：{}；成功数：{}；失败数：{}；预演数：{}；"
        "作业变更账号：{}；配置错误：{}。".format(
            status,
            account_total,
            succeeded,
            failed,
            counts["dry-run"],
            changed_accounts,
            "是" if config_error else "否",
        )
    )
    log("阶段 通知：开始")
    notification_started = time.monotonic()
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        notification = notify((body + "\n" + _ql_run_footer), dry_run)
    except Exception:
        notification = "unavailable-or-failed"
        log("通知：⚠️ 适配器发现或调用失败；保留业务退出码")
    log("阶段 通知：结束（{:.2f}秒）".format(time.monotonic() - notification_started))
    finished_at = clock()
    elapsed = round(time.monotonic() - started, 2)
    log("--------------------------------------------------------")
    log(
        "任务统计：账号 {}，成功 {}（含无变更 {}），失败 {}，预演 {}，变更 {}".format(
            account_total,
            succeeded,
            counts["alreadyComplete"],
            failed,
            counts["dry-run"],
            changed_accounts,
        )
    )
    log(
        "子任务统计：总数 {}，成功 {}，已完成 {}，跳过 {}，失败 {}".format(
            sum(tasks.values()),
            tasks["success"],
            tasks["alreadyComplete"],
            tasks["skipped"],
            tasks["failure"],
        )
    )
    final_label = {
        "success": "SUCCESS",
        "partial-failure": "PARTIAL_FAILURE",
        "failure": "FAILURE",
        "configuration-error": "CONFIG_ERROR",
        "dry-run": "DRY-RUN",
    }.get(status, status.upper())
    log(
        "完成时间：{}；总耗时 {:.2f}秒；通知状态 {}；最终状态：{}".format(
            finished_at, elapsed, notification, final_label
        )
    )
    if dry_run and exit_code == 0:
        print("DRY_RUN_OK", flush=True)
    _ql_log_print(
        "TASK_SUMMARY="
        + json.dumps(
            {
                "task": TITLE,
                "catalogId": CATALOG_ID,
                "mode": "dry-run" if dry_run else "live",
                "status": status,
                "accounts": account_total,
                "success": succeeded,
                "alreadyComplete": counts["alreadyComplete"],
                "failure": failed,
                "dryRun": counts["dry-run"],
                "changedAccounts": changed_accounts,
                "configurationError": bool(config_error),
                "tasks": tasks,
                "notification": notification,
                "startTime": started_at,
                "finishTime": finished_at,
                "durationSeconds": elapsed,
                "exitCode": exit_code,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        flush=True,
    )
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
