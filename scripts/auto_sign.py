#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 天使动漫签到打工
# cron: 31 9 * * *
#
# 来源：Mashiro-Sorata/TSDM-Automatic_SIGN dist/V1.0/Auto_Sign.py（MIT）
# https://github.com/Mashiro-Sorata/TSDM-Automatic_SIGN
# 提交：78403f4904f78b08d8945db9e2cbc9134bda2b32
# 相关：dist/V1.0/_data_init.py、source/V1.0/_data_init.py（端点与请求头内联）
# SPDX-License-Identifier: MIT
#
# MIT License
#
# Copyright (c) 2017 SO_RA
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
"""天使动漫（TSDM）每日签到与打工（青龙维护版）。

功能清点（相对上游 Auto_Sign.py + _data_init.py）：
- 校验登录态并展示公开昵称
- 每日 dsu_paulsign 签到（含已签到判断；默认发言模式 qdmode=1）
- 可选 np_cliworkdz 打工：点击广告满 6 次后领取天使币（默认开启，对齐上游 mission=True）
- 移除硬编码账号密码、交互验证码、pickle/_data 私有文件、QQ pgv 探测与落盘 Cookie
- 改为环境变量 Cookie 认证；端点与请求头内联，默认站点 https://www.tsdm39.net
- 增加换行多账号、TSDM_DRY_RUN 断网预演、超时、业务成功核验、
  时间轴日志、TASK_SUMMARY、青龙脱敏通知与任一账号失败非零退出

TSDM_COOKIE（必填）：浏览器登录天使动漫后，从开发者工具网络面板本站请求头复制
完整 Cookie；每个非空行一个账号；可选 备注|Cookie（仅按第一个 | 分割）。
TSDM_BASE_URL：论坛根地址，默认 https://www.tsdm39.net
TSDM_ENABLE_WORK：是否执行打工，默认 1（开启）；0/false/off 关闭
TSDM_SIGN_MODE：签到模式，默认 1（发言，使用 todaysay）；3 为不发言
TSDM_MOOD：签到心情代码，默认 kx
TSDM_LOCAL_TEXT：签到发言本地兜底文字；未设置时使用内置短句
TSDM_WORK_DELAY：打工点击间隔秒数，默认 2，范围 1..8
TSDM_TIMEOUT：单次请求超时秒数，默认 20，范围 5..60
TSDM_DRY_RUN=1：完全断网预演，不发起网络请求，也不调用一言。
建议 Cron：30 9 * * *。不打印 Cookie、Token、会话值或原始响应。
"""
from __future__ import annotations

_QL_LOG_TITLE = '天使动漫签到打工'
_QL_LOG_MODE_VARS = ('TSDM_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('',), ('accounts',))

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

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import gzip
import http.cookiejar
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TITLE = "天使动漫签到打工"
CATALOG_ID = "ba4842f946bbd44b"
DEFAULT_BASE = "https://www.tsdm39.net"
DRY_RUN_ENV = "TSDM_DRY_RUN"
COOKIE_ENV = "TSDM_COOKIE"
DEFAULT_TIMEOUT = 20
MAX_BYTES = 2 * 1024 * 1024
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
STATES = ("success", "alreadyComplete", "skipped", "failure")
LOCAL_SAY_FALLBACK = [
    "Happy day again",
    "Working hard, and make it!",
    "Another peaceful day on TSDM",
]
UA = (
    "Mozilla/5.0 (Windows NT 10.0; WOW64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.36"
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


def clock() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def log(message: str) -> None:
    _ql_log_print("[{}] {}".format(time.strftime("%H:%M:%S"), message), flush=True)


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r", " ").replace("\n", " ")
    return " ".join(text.split()).strip()


def redact(text: str, secrets: List[str]) -> str:
    out = clean_text(text)
    for secret in sorted({s for s in secrets if s}, key=len, reverse=True):
        if len(secret) >= 4:
            out = out.replace(secret, "[敏感值]")
    out = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号]", out)
    out = re.sub(
        r"(?i)(cookie|token|authorization|session|password|auth)=([^;\s&]+)",
        r"\1=[敏感值]",
        out,
    )
    return "".join(ch for ch in out if ch.isprintable())[:240]


def resolve_bool(name: str, default: bool) -> bool:
    raw = env(name)
    if not raw:
        return default
    low = raw.lower()
    if low in TRUE_VALUES:
        return True
    if low in FALSE_VALUES:
        return False
    raise SafeError("{} 须为开关值（1/0、true/false）".format(name))


def resolve_timeout() -> float:
    raw = env("TSDM_TIMEOUT")
    if not raw:
        return float(DEFAULT_TIMEOUT)
    try:
        value = float(raw)
    except ValueError as exc:
        raise SafeError("TSDM_TIMEOUT 须为数字秒数") from exc
    if value < 5 or value > 60:
        raise SafeError("TSDM_TIMEOUT 须在 5 到 60 秒之间")
    return value


def resolve_work_delay() -> float:
    raw = env("TSDM_WORK_DELAY")
    if not raw:
        return 2.0
    try:
        value = float(raw)
    except ValueError as exc:
        raise SafeError("TSDM_WORK_DELAY 须为数字秒数") from exc
    if value < 1 or value > 8:
        raise SafeError("TSDM_WORK_DELAY 须在 1 到 8 秒之间")
    return value


def resolve_base_url() -> str:
    raw = env("TSDM_BASE_URL", DEFAULT_BASE) or DEFAULT_BASE
    parts = urllib.parse.urlsplit(raw)
    if parts.scheme != "https" or not parts.netloc:
        raise SafeError("TSDM_BASE_URL 须为 https:// 开头的论坛根地址")
    return raw.rstrip("/")


def resolve_sign_mode() -> str:
    raw = env("TSDM_SIGN_MODE", "1") or "1"
    if raw not in {"1", "3"}:
        raise SafeError("TSDM_SIGN_MODE 仅支持 1（发言）或 3（不发言）")
    return raw


def resolve_mood() -> str:
    raw = env("TSDM_MOOD", "kx") or "kx"
    if not re.fullmatch(r"[A-Za-z]{1,16}", raw):
        raise SafeError("TSDM_MOOD 须为字母心情代码，例如 kx")
    return raw


def load_accounts() -> List[Dict[str, str]]:
    raw = env(COOKIE_ENV)
    if not raw:
        alias = env("TSDM_COOKIES")
        if alias:
            raw = alias
    accounts: List[Dict[str, str]] = []
    seen = set()
    for line_no, line in enumerate(raw.splitlines(), 1):
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        label = ""
        cookie = text
        if "|" in text:
            label, cookie = text.split("|", 1)
            label = label.strip()
            cookie = cookie.strip()
        if not cookie or any(ord(ch) < 32 for ch in cookie):
            raise SafeError("第 {} 行 Cookie 无效或含控制字符".format(line_no))
        if "=" not in cookie:
            raise SafeError("第 {} 行不像有效 Cookie（缺少 name=value）".format(line_no))
        if cookie in seen:
            continue
        seen.add(cookie)
        accounts.append(
            {
                "label": label or "账号{}".format(len(accounts) + 1),
                "cookie": cookie,
            }
        )
    if not accounts:
        raise SafeError(
            "请设置 {}，每个非空行一个账号 Cookie；可选 备注|Cookie".format(COOKIE_ENV)
        )
    return accounts


def join_url(base: str, path: str) -> str:
    if path.startswith("http://") or path.startswith("https://"):
        return path
    return "{}/{}".format(base.rstrip("/"), path.lstrip("/"))


class Client:
    def __init__(self, cookie: str, base: str, timeout: float) -> None:
        self.cookie = cookie
        self.base = base
        self.timeout = timeout
        self.host = urllib.parse.urlsplit(base).netloc.lower()
        jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(jar)
        )

    def _headers(self, referer: Optional[str] = None) -> Dict[str, str]:
        headers = {
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Accept-Language": "zh-CN,zh;q=0.8",
            "User-Agent": UA,
            "Connection": "keep-alive",
            "Cookie": self.cookie,
            "Host": self.host,
            "Referer": referer or (self.base + "/"),
        }
        return headers

    def _decode(self, response: Any) -> str:
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise SafeError("业务响应超过大小限制")
        encoding = (response.headers.get("Content-Encoding") or "").lower()
        if encoding == "gzip" or raw[:2] == b"\x1f\x8b":
            try:
                raw = gzip.decompress(raw)
            except OSError:
                raw = zlib.decompress(raw, zlib.MAX_WBITS | 16)
        elif encoding == "deflate":
            try:
                raw = zlib.decompress(raw, -zlib.MAX_WBITS)
            except zlib.error:
                raw = zlib.decompress(raw)
        charset = response.headers.get_content_charset() or "utf-8"
        return raw.decode(charset, errors="replace")

    def request(
        self,
        path: str,
        data: Optional[Dict[str, str]] = None,
        referer: Optional[str] = None,
        content_type_form: bool = False,
    ) -> str:
        url = join_url(self.base, path)
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != "https" or parts.netloc.lower() != self.host:
            raise SafeError("拒绝非本站或非 HTTPS 业务请求")
        headers = self._headers(referer=referer)
        body = None
        if data is not None:
            body = urllib.parse.urlencode(data).encode("utf-8")
            if content_type_form:
                headers["Content-Type"] = "application/x-www-form-urlencoded"
        req = urllib.request.Request(url, data=body, headers=headers, method="POST" if body else "GET")
        try:
            with self.opener.open(req, timeout=self.timeout) as response:
                return self._decode(response)
        except SafeError:
            raise
        except Exception as exc:
            raise SafeError("业务网络请求失败或超时") from exc


def extract_formhash(html: str) -> str:
    patterns = [
        r'name=["\']formhash["\']\s+value=["\']([^"\']+)["\']',
        r'value=["\']([^"\']+)["\']\s+name=["\']formhash["\']',
        r"formhash=([a-zA-Z0-9]{6,32})",
    ]
    for pattern in patterns:
        match = re.search(pattern, html, flags=re.I)
        if match and re.fullmatch(r"[a-zA-Z0-9]{6,32}", match.group(1)):
            return match.group(1)
    raise SafeError("未取得有效表单令牌，请更新登录 Cookie")


def extract_nickname(html: str) -> Optional[str]:
    patterns = [
        r'title=["\']访问我的空间["\']>([^<]+)</a>',
        r'class=["\'][^"\']*vwmy[^"\']*["\'][^>]*>([^<]+)<',
        r"<strong[^>]*class=[\"'][^\"']*vwmy[^\"']*[\"'][^>]*>([^<]+)</strong>",
    ]
    for pattern in patterns:
        match = re.search(pattern, html, flags=re.I)
        if match:
            name = clean_text(re.sub(r"<[^>]+>", "", match.group(1)))
            if name and len(name) <= 64 and "http" not in name.lower():
                return name
    return None


def visible_text(html: str) -> str:
    text = re.sub(r"(?is)<script[^>]*>.*?</script>", " ", html)
    text = re.sub(r"(?is)<style[^>]*>.*?</style>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return clean_text(text)


def fetch_sign_say(dry_run: bool) -> str:
    override = clean_text(env("TSDM_LOCAL_TEXT"))
    return random_text([override] if override else LOCAL_SAY_FALLBACK, dry_run=dry_run)[0]



def parse_sign_result(html: str) -> str:
    text = visible_text(html)
    if any(token in text for token in ("您今日已经签到", "今天已签到", "已经签到过")):
        return "alreadyComplete"
    if "恭喜你签到成功" in text or "签到成功" in text:
        return "success"
    if any(token in text for token in ("已经过了签到时间段", "签到时间还没有到", "不在签到时间")):
        raise SafeError("当前不在签到时间段")
    if "未定义操作" in text:
        raise SafeError("签到失败：表单令牌可能失效，请更新 Cookie")
    raise SafeError("签到未返回明确成功标志，请检查登录状态")


def parse_work_click(html: str) -> Tuple[str, Optional[int]]:
    text = clean_text(html)
    if "请先登录" in text:
        raise SafeError("打工失败：Cookie 已失效")
    wait = re.search(r"您需要等待(.+?)后即可进行", text)
    if wait or "必须与上一次间隔" in text or "刚刚完成过" in text:
        return "alreadyComplete", None
    if "不要作弊" in text or "作弊" in text:
        raise SafeError("打工失败：触发防作弊判定")
    if "服务器负荷较重" in text:
        raise SafeError("打工失败：服务器负荷较重")
    digits = re.fullmatch(r"\d+", text)
    if digits:
        value = int(digits.group(0))
        if value > 1_000_000_000:
            raise SafeError("打工失败：检测到异常时间戳判定")
        return "progress", value
    raise SafeError("打工点击响应无法确认")


def parse_work_reward(html: str) -> str:
    text = visible_text(html)
    if "成功领取了奖励天使币" in text or "恭喜，您已经成功领取了奖励" in text:
        return "success"
    if "不要作弊" in text or "作弊" in text:
        raise SafeError("领取奖励失败：防作弊判定")
    if "请先登录" in text:
        raise SafeError("领取奖励失败：Cookie 已失效")
    if "已经领取" in text or "已经成功领取" in text:
        return "alreadyComplete"
    raise SafeError("领取奖励未返回明确成功标志")


def empty_stats() -> Dict[str, int]:
    return {key: 0 for key in ("total",) + STATES}


def run_account(
    account: Dict[str, str],
    index: int,
    *,
    dry_run: bool,
    base: str,
    timeout: float,
    enable_work: bool,
    sign_mode: str,
    mood: str,
    work_delay: float,
) -> Dict[str, Any]:
    stats = empty_stats()
    started = time.monotonic()
    display = account["label"]
    secrets = [account["cookie"]]

    def stage(number: int, name: str, action) -> str:
        before = time.monotonic()
        stats["total"] += 1
        log("账号 {}（{}）阶段 {}：{}".format(index, display, number, name))
        try:
            result = action()
            if result not in STATES:
                raise SafeError("内部状态异常")
            stats[result] += 1
            icon = ICONS[result]
            label = {
                "success": "成功",
                "alreadyComplete": "已完成",
                "skipped": "跳过",
                "failure": "失败",
            }[result]
            log(
                "账号 {} 阶段 {}：{} {}，耗时 {:.2f} 秒".format(
                    index, number, icon, label, time.monotonic() - before
                )
            )
            return result
        except Exception as exc:
            stats["failure"] += 1
            message = str(exc) if isinstance(exc, SafeError) else "响应解析或本地处理失败"
            log(
                "账号 {} 阶段 {}：{} {}，耗时 {:.2f} 秒".format(
                    index,
                    number,
                    ICONS["failure"],
                    redact(message, secrets),
                    time.monotonic() - before,
                )
            )
            return "failure"

    if dry_run:
        stage(1, "模拟登录态校验（无网络）", lambda: "skipped")
        stage(2, "模拟每日签到（无状态变更）", lambda: "skipped")
        if enable_work:
            stage(3, "模拟打工点击与领奖（无状态变更）", lambda: "skipped")
        else:
            stage(3, "打工未开启", lambda: "skipped")
    else:
        client = Client(account["cookie"], base, timeout)
        state: Dict[str, Any] = {}

        def check_login() -> str:
            html = client.request("forum.php")
            nick = extract_nickname(html)
            logged_in = bool(nick) or ("action=logout" in html)
            if not logged_in:
                raise SafeError("登录态无效，请更新 Cookie")
            if nick:
                # 直接展示官方昵称，便于核对账号
                log("账号 {} 官方昵称：{}".format(index, nick))
                account["label"] = nick
            state["logged_in"] = True
            return "success"

        login_result = stage(1, "校验登录态并读取公开昵称", check_login)
        if login_result == "success":

            def do_sign() -> str:
                page = client.request(
                    "plugin.php?id=dsu_paulsign:sign",
                    referer=join_url(base, "forum.php"),
                )
                formhash = extract_formhash(page)
                todaysay = ""
                if sign_mode == "1":
                    todaysay = fetch_sign_say(False)
                payload = {
                    "formhash": formhash,
                    "qdxq": mood,
                    "qdmode": sign_mode,
                    "todaysay": todaysay,
                    "fastreply": "1",
                }
                result_html = client.request(
                    "plugin.php?id=dsu_paulsign:sign&operation=qiandao&infloat=1&inajax=1",
                    data=payload,
                    referer=join_url(base, "plugin.php?id=dsu_paulsign:sign"),
                    content_type_form=True,
                )
                outcome = parse_sign_result(result_html)
                if outcome == "success":
                    reward = re.search(r"恭喜你签到成功[!！]?([^<\n]{0,80})", visible_text(result_html))
                    if reward:
                        log("账号 {} 签到奖励摘要：{}".format(index, clean_text(reward.group(1))[:80]))
                return outcome

            stage(2, "每日签到", do_sign)

            if enable_work:

                def do_work() -> str:
                    # 上游先访问任务帖，再请求打工插件
                    client.request(
                        "forum.php?mod=viewthread&tid=321479",
                        referer=join_url(base, "forum.php"),
                    )
                    work_path = "plugin.php?id=np_cliworkdz:work"
                    client.request(work_path, referer=join_url(base, "forum.php"))
                    click_count = 0
                    for round_idx in range(8):
                        html = client.request(
                            work_path,
                            data={"act": "clickad"},
                            referer=join_url(base, work_path),
                            content_type_form=True,
                        )
                        status, value = parse_work_click(html)
                        if status == "alreadyComplete":
                            log("账号 {} 打工：今日已完成或仍在冷却".format(index))
                            return "alreadyComplete"
                        if value is not None:
                            click_count = value
                            log("账号 {} 打工点击进度：{}/6".format(index, min(click_count, 6)))
                            if click_count >= 6:
                                break
                        time.sleep(work_delay + random.uniform(0, 0.5))
                        if round_idx >= 7 and click_count < 6:
                            raise SafeError("打工点击未达到 6 次")
                    reward_html = client.request(
                        work_path,
                        data={"act": "getcre"},
                        referer=join_url(base, work_path),
                        content_type_form=True,
                    )
                    return parse_work_reward(reward_html)

                stage(3, "广告打工并领取天使币", do_work)
            else:
                stage(3, "打工未开启", lambda: "skipped")
        else:
            stage(2, "每日签到", lambda: "skipped")
            stage(3, "打工" if enable_work else "打工未开启", lambda: "skipped")

    elapsed = time.monotonic() - started
    log(
        "账号 {} 统计：总任务 {total}，成功 {success}，已完成 {alreadyComplete}，"
        "跳过 {skipped}，失败 {failure}；耗时 {elapsed:.2f} 秒".format(
            index, elapsed=elapsed, **stats
        )
    )
    account_ok = stats["failure"] == 0
    return {
        "ok": account_ok,
        "stats": stats,
        "label": account.get("label") or display,
        "elapsed": elapsed,
    }


def notify_enabled() -> bool:
    switch = env("QINGLONG_NOTIFY", "auto").lower() or "auto"
    if switch in FALSE_VALUES:
        return False
    if switch in TRUE_VALUES:
        return True
    return switch == "auto" and env("QINGLONG_NOTIFY") != ""


def send_notification(body: str, dry_run: bool) -> str:
    if env("QINGLONG_NOTIFY", "auto").lower() in FALSE_VALUES:
        return "已关闭"
    if dry_run:
        log("{} 断网预演通知：{}".format(ICONS["skipped"], body))
        return "已模拟（无网络）"
    code = """import importlib.util, os, pathlib, sys
try:
    import notify
except ImportError:
    notify = None
if notify is None:
    roots = [os.getenv('QINGLONG_NOTIFY_DIR', ''), '/ql/data/scripts', '/ql/scripts']
    for root in roots:
        if not root:
            continue
        path = pathlib.Path(root) / 'notify.py'
        if path.is_file():
            spec = importlib.util.spec_from_file_location('notify', path)
            notify = importlib.util.module_from_spec(spec)
            sys.path.insert(0, root)
            spec.loader.exec_module(notify)
            break
if notify is None:
    sys.exit(3)
notify.send(sys.argv[1], sys.argv[2])
"""
    try:
        result = subprocess.run(
            [sys.executable, "-c", code, TITLE, body],
            capture_output=True,
            timeout=30,
        )
        if result.returncode == 0:
            return "已发送"
        if result.returncode == 3:
            for root in [env("QINGLONG_NOTIFY_DIR"), "/ql/data/scripts", "/ql/scripts"]:
                path = Path(root) / "sendNotify.js" if root else None
                if path and path.is_file():
                    js = (
                        "Promise.resolve(require(process.argv[1])"
                        ".sendNotify(process.argv[2], process.argv[3]))"
                        ".catch(() => process.exit(1))"
                    )
                    js_result = subprocess.run(
                        ["node", "-e", js, str(path), TITLE, body],
                        capture_output=True,
                        timeout=30,
                    )
                    return "已发送" if js_result.returncode == 0 else "发送失败"
        return "不可用或发送失败"
    except Exception:
        return "不可用或发送失败"


def main() -> int:
    started = time.monotonic()
    log("========== {} ==========".format(TITLE))
    log("🚀 开始时间：{}".format(clock()))
    config_error = False
    dry_run = False
    accounts: List[Dict[str, str]] = []
    results: List[Dict[str, Any]] = []
    try:
        dry_run = resolve_bool(DRY_RUN_ENV, False)
        accounts = load_accounts()
        base = resolve_base_url()
        timeout = resolve_timeout()
        enable_work = resolve_bool("TSDM_ENABLE_WORK", True)
        sign_mode = resolve_sign_mode()
        mood = resolve_mood()
        work_delay = resolve_work_delay()
    except SafeError as exc:
        config_error = True
        log("{} 配置错误：{}".format(ICONS["failure"], exc))
        base = DEFAULT_BASE
        timeout = float(DEFAULT_TIMEOUT)
        enable_work = True
        sign_mode = "1"
        mood = "kx"
        work_delay = 2.0

    mode_text = "断网预演" if dry_run else "正式"
    log("运行模式：{}；账号数：{}".format(mode_text, len(accounts)))
    if not config_error:
        log(
            "站点：{}；打工：{}；签到模式：{}".format(
                base, "开启" if enable_work else "关闭", sign_mode
            )
        )
        _ql_human_log.account_plan(accounts)
        for index, account in enumerate(accounts, 1):
            results.append(
                run_account(
                    account,
                    index,
                    dry_run=dry_run,
                    base=base,
                    timeout=timeout,
                    enable_work=enable_work,
                    sign_mode=sign_mode,
                    mood=mood,
                    work_delay=work_delay,
                )
            )

    failed_accounts = len(accounts) if config_error else sum(1 for item in results if not item["ok"])
    passed_accounts = 0 if config_error else len(results) - failed_accounts
    if config_error:
        status = "configuration-error"
        final_status = "CONFIG-ERROR"
    elif dry_run and failed_accounts == 0:
        status = "dry-run"
        final_status = "DRY-RUN"
    elif failed_accounts == 0:
        status = "success"
        final_status = "SUCCESS"
    elif passed_accounts == 0:
        status = "failure"
        final_status = "FAILURE"
    else:
        status = "partial-failure"
        final_status = "PARTIAL-FAILURE"

    totals = empty_stats()
    for item in results:
        for key in totals:
            totals[key] += item["stats"][key]

    body = "状态：{}；账号总数：{}；成功数：{}；失败数：{}{}".format(
        status,
        len(accounts),
        passed_accounts,
        failed_accounts,
        "；预演未验证业务" if dry_run and not config_error else "",
    )
    footer, _ = random_text(dry_run=dry_run or config_error, timeout=3.0)
    notification = send_notification(f"{body}\n{footer}", dry_run=dry_run or config_error)

    log("----------------------------------------")
    log(body)
    log(
        "子任务统计：总任务 {total}，成功 {success}，已完成 {alreadyComplete}，"
        "跳过 {skipped}，失败 {failure}".format(**totals)
    )
    log("总耗时：{:.2f} 秒；通知：{}".format(time.monotonic() - started, notification))
    log("完成时间：{}；最终状态：{}".format(clock(), final_status))
    summary = {
        "status": status,
        "mode": "dry-run" if dry_run else "live",
        "accounts": len(accounts),
        "successfulAccounts": passed_accounts,
        "failedAccounts": failed_accounts,
        "tasks": totals,
        "notification": notification,
        "catalogId": CATALOG_ID,
    }
    _ql_log_print(
        "TASK_SUMMARY="
        + json.dumps(summary, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )
    if not config_error and failed_accounts == 0:
        _ql_log_print("DRY_RUN_OK" if dry_run else "天使动漫签到打工成功", flush=True)
    print(footer, flush=True)
    return 1 if config_error or failed_accounts else 0


if __name__ == "__main__":
    sys.exit(main())
