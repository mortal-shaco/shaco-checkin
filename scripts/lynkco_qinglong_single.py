#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 领克App每日签到分享
# cron: 51 9 * * *
"""领克账号签到、能量及成长任务。本人正常登录领克 App 后配置同账号令牌。
LYNKCO_ACCOUNTS 每行 JSON，字段 token 或 refreshToken、deviceId，旧 LYNKCO_* 变量可沿用。
LYNKCO_APP_SECRETS 填写本人已授权的领克网关参数，兼容已显式设置的旧 LYNK_* 签名名。
原每日 09:51 使用本文件。旧 ql_lynk.py 的 10:56 使用 LYNKCO_MODE=legacy 运行本文件；
旧 LYNK_ACCOUNTS、LYNK_REFRESH_TOKEN、LYNK_DEVICE_ID、LYNK_TOKEN_B 和命令参数仍可使用。
旧模式保留本人私有轮换缓存、本人配置的分享参与账号及手工分享链接。
需要短信、极验和设备校验时请在领克官方 App 完成，随后使用本人有效会话。
LYNKCO_TASK_MODE=status 只查询业务状态；daily 保留签到与已授权分享。
LYNKCO_SHARE_URL 可填本人从领克 App 复制的合法分享链接，或通过 LYNKCO_SHARE_CODE 填本人有效码。
LYNKCO_DRY_RUN=1 或 LYNK_DRY_RUN=1 完全断网预演。正式通知遵守原选择及开关。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
# MIT License — upstream: zhaosongbing/LynkCoHelper-QingLong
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
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.

import argparse
import base64
import fnmatch
import fcntl
import re
import stat
import tempfile
import hashlib
import hmac
import importlib.util
import json
import os
import socket
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import parse_qs, urlencode, urlsplit

# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request


_QL_LOG_TITLE = '领克App每日签到分享'
_QL_LOG_MODE_VARS = ('LYNKCO_DRY_RUN',)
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

BASE_URL = "https://app-api-gw-toc.lynkco.com"
NATIVE_BASE_URL = "https://app-services.lynkco.com.cn"
NATIVE_ANDROID_UA = "ALIYUN-ANDROID-UA"
APP_VERSION = "4.2.7"
ANDROID_APP_BUILD = "402071520"
IOS_APP_BUILD = "40203073"
EP_SIGN_DAY_INFO = "/up/api/v1/user/sign/day/info"
EP_SIGN_UPGRADE = "/up/api/v1/user/sign/upgrade"
EP_CONTINUE_DAYS = "/up/api/v1/userReward/getContinueDaysAndSignCard"
EP_MY_ENERGY = "/app/energy/myEnergy"
EP_GET_SHARE_CODE = "/app/v1/task/getShareCode"
EP_SHARE_LOOKUP = "/app/v1/task/shareCodeToUserId"
EP_SHARE_CHECK = "/app/v1/task/shareContentContectCheck"
EP_SHARE_REPORT = "/app/v1/task/shareContentContectReporting"
EP_SHARE_REPORTING_SIMPLE = "/app/v1/task/shareReporting"
EP_EXPLORE_SQUARE_INDEX = "/app/explore/home-page/square/index2"
DEFAULT_SHARE_ARTICLE_ID = "2075054309774663680"
H5_SHARE_ORIGIN = "https://h5.lynkco.com"
SECRETS = {}
TIMEOUT = 30
DRY_RUN = False
TASK_MODE = 'daily'
SCHEDULE_MODE = 'all'
ARGS = None
SEEN_TOKENS = set()
SEEN_HELPERS = set()
EP_GROWTH = '/app/energy/my/growth'
EP_TASKS = '/up/api/v1/userReward/getTaskList'
EP_NAME = '/auth/user/info'
LEGACY_ARTICLE = '2072260486405246976'

class TaskError(Exception):
    pass


class ServiceStop(TaskError):
    pass


def service_check(code, payload=None, text=''):
    if code in (401, 403, 412, 418, 423, 429, 468):
        raise ServiceStop(f'领克服务拒绝、要求验证或已限流（HTTP {code}），请在官方 App 处理')
    payload = payload if isinstance(payload, dict) else {}
    data = payload.get('data') if isinstance(payload.get('data'), dict) else {}
    message = ' '.join(value for key in ('msg','message','error') if isinstance((value := payload.get(key)), str))
    if (any(str(body.get('code', '')).lower() in ('401', '403', '429', 'risk_blocked', 'captcha_required', 'verify_required') for body in (payload, data))
            or re.search(r'验证码未通过|需要验证码|请完成(?:安全|人机)?验证|频繁|风控|captcha required|invalid captcha|verify you are human|<title>\s*just a moment', message or text, re.I)):
        raise ServiceStop('领克服务需要官方 App 验证或已限制请求，本轮停止')


def enabled(name, default="1"):
    return os.getenv(name, default).strip().lower() not in ("0", "false", "no", "off")


def log(message):
    _ql_log_print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def _get_secret(name):
    keys = {"NATIVE_APP_KEY": "nativeAppKey", "NATIVE_APP_SECRET": "nativeAppSecret",
            "NATIVE_APP_CODE": "nativeAppCode", "LOGIN_APP_CODE": "loginAppCode",
            "NATIVE_GL_DEV_ID": "glDevId", "H5_APP_KEY": "h5AppKey", "H5_APP_SECRET": "h5AppSecret"}
    value = SECRETS.get(keys[name])
    if not isinstance(value, str) or not value.strip():
        raise TaskError("签名配置缺少 " + keys[name])
    return value


def _format_gmt_date():
    # HTTP日期必须使用英文星期和月份，避免本地语言影响签名。
    from email.utils import formatdate
    return formatdate(usegmt=True)


def device_headers():
    headers = {'gl_app_version': APP_VERSION, 'gl_app_build': ANDROID_APP_BUILD}
    device = ACTIVE_ACCOUNT.get('deviceId') or SECRETS.get('glDevId')
    if device:
        if not isinstance(device, str) or not re.fullmatch(r'[A-Za-z0-9._:-]{1,128}', device):
            raise TaskError('请核对本人领克设备值')
        headers['gl_dev_id'] = device
    return headers


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise TaskError("拒绝重定向，防止凭据发送到其他地址")


class Response:
    def __init__(self, data):
        self.data = data
    def json(self):
        return self.data


def http(method, url, headers=None, params=None, data=None):
    if DRY_RUN:
        raise TaskError("预演禁止网络请求")
    if params:
        url += "?" + urlencode(params)
    # 凭据只发送到固定领克HTTPS服务；Bark有独立固定目标。
    if not url.startswith((BASE_URL + "/", NATIVE_BASE_URL + "/", "https://api.day.app/")):
        raise TaskError("请求目标未获允许")
    safe_headers = {k: v for k, v in (headers or {}).items() if not k.startswith("_")}
    try:
        req = Request(url, data=data, headers=safe_headers, method=method)
        try:
            response = build_opener(NoRedirect).open(req, timeout=TIMEOUT)
        except HTTPError as error:
            response = error
        with response:
            if url.startswith((BASE_URL + "/", NATIVE_BASE_URL + "/")):
                service_check(response.status)
            if not 200 <= response.status < 300:
                raise TaskError("HTTP请求失败")
            payload = response.read(1024 * 1024 + 1)
        if len(payload) > 1024 * 1024:
            raise TaskError("响应超过大小限制")
        try:
            result = json.loads(payload.decode('utf-8'))
        except ValueError:
            if url.startswith((BASE_URL + '/', NATIVE_BASE_URL + '/')):
                service_check(response.status, text=payload[:65536].decode(errors='replace'))
            raise
        if url.startswith((BASE_URL + '/', NATIVE_BASE_URL + '/')):
            service_check(response.status, result)
        if not isinstance(result, dict):
            raise TaskError("响应结构异常")
        return Response(result)
    except TaskError:
        raise
    except Exception:
        # 异常可能包含URL查询中的凭据；禁止打印异常正文。
        raise TaskError("网络、HTTP或JSON响应失败，请核对网络及凭据") from None


def accepted(value, kind="code"):
    if not isinstance(value, dict):
        return False
    if value.get("success") is False:
        return False
    return str(value.get("code")) in ("success", "0", "200") or value.get("success") is True


def checked(value, kind="code"):
    service_check(200, value)
    if not accepted(value, kind):
        raise TaskError("接口未确认业务成功")
    return value


class ClientBase:
    def __init__(self, token):
        if not token:
            raise TaskError("缺少账号令牌")
        self.token = token if ACTIVE_ACCOUNT.get('_legacy') or token.lower().startswith("bearer") else "bearer" + token

    def _request(self, method, path, **kwargs):
        extra = kwargs.pop("extra_headers", {})
        body = kwargs.pop("json", None)
        body = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode() if body is not None else None
        if ACTIVE_ACCOUNT.get('_legacy') and SECRETS.get('h5AppKey') and SECRETS.get('h5AppSecret'):
            headers = legacy_h5_headers(method, path, kwargs.get('params'))
        else:
            headers = build_native_signature(method, path, query=kwargs.get("params"),
                content_type="application/json; charset=utf-8",
                signature_headers_order="x-ca-nonce,x-ca-key,x-ca-timestamp", body=body)
        headers.update({"token": self.token, "ca_version": "1", "x-requiretoken": "false",
                        "User-Agent": NATIVE_ANDROID_UA})
        if isinstance(self, LynkCoShareClient):
            headers.update(device_headers())
            headers.update({"Origin": "https://h5.lynkco.cn", "Referer": "https://h5.lynkco.cn/"})
        headers.update(extra)
        return http(method, BASE_URL + path, headers=headers, data=body, **kwargs)

    def _native_request(self, method, path, body=None, **kwargs):
        extra = kwargs.pop("extra_headers", {}) or {}
        share = isinstance(self, LynkCoShareClient)
        headers = build_native_signature(method, path, query=kwargs.get("params"),
            content_type=("application/x-www-form-urlencoded; charset=utf-8" if share else "application/json; charset=utf-8"),
            signature_headers_order="x-ca-nonce,x-ca-key,x-ca-timestamp", body=body)
        headers.update({"token": self.token, "ca_version": "1", "User-Agent": NATIVE_ANDROID_UA})
        if share:
            headers.update({"svcsid": self.token, "appversion": APP_VERSION,
                "appVersionCode": APP_VERSION, "appVersionName": ANDROID_APP_BUILD, "publicPlatform": "android"})
            headers.update(device_headers())
        else:
            headers["x-requiretoken"] = "false"
        headers.update(extra)
        return http(method, BASE_URL + path, headers=headers, data=body, **kwargs)


class LynkCoSignClient(ClientBase):
    def get_sign_day_info(self):
        return checked(self._request("GET", EP_SIGN_DAY_INFO).json(), "sign")
    def do_sign(self):
        return checked(self._native_request("POST", EP_SIGN_UPGRADE, body=b"{}").json(), "sign")
    def get_continue_days(self):
        return checked(self._request("GET", EP_CONTINUE_DAYS).json())


def build_native_signature(method: str, path: str, query: dict = None,
                            accept: str = "application/json; charset=utf-8",
                            content_type: str = "application/x-www-form-urlencoded; charset=utf-8",
                            signature_headers_order: str = "x-ca-nonce,x-ca-timestamp,x-ca-key",
                            body: bytes = None,
                            extra_ca_headers: dict = None,
                            signature_header_items: list = None) -> dict:
    """
    复刻领克 App 原生 SDK 访问 app-services.lynkco.com.cn 网关的签名逻辑，
    对照阿里云官方 SDK `SignUtil.buildStringToSign` 实现：

        METHOD\\n Accept\\n Content-MD5\\n Content-Type\\n Date\\n
        (参与签名的 header，每行 "name:value\\n") path(?排序后的query)

    参数说明：
        extra_ca_headers: 额外的 x-ca- 前缀头，与默认的 x-ca-key/nonce/timestamp
            一起按字典序排序参与签名。
        signature_header_items: 传入 [(name, value), ...] 可完全自定义参与签名
            的 header 集合/顺序/大小写（部分接口如 iOS 端登录需要），不传则用默认模式。
        body: 传入则计算 Content-MD5 = Base64(MD5(body))，部分登录接口会校验，
            默认接口（refresh/getShareCode）无需传。

    签名 = Base64(HMAC-SHA256(待签名字符串, appSecret))
    """
    nonce = str(uuid.uuid4())
    timestamp = str(int(time.time() * 1000))
    date_str = _format_gmt_date()

    content_md5 = ""
    if body:
        content_md5 = base64.b64encode(hashlib.md5(body).digest()).decode()

    parts = [method.upper(), "\n", accept, "\n", content_md5, "\n", content_type, "\n", date_str, "\n"]

    if signature_header_items is not None:
        header_items = signature_header_items
        result_headers = {}
        for name, value in header_items:
            parts.append(f"{name}:{value}")
            parts.append("\n")
            result_headers[name] = value
    else:
        ca_headers = {
            "x-ca-key": _get_secret("NATIVE_APP_KEY"),
            "x-ca-nonce": nonce,
            "x-ca-timestamp": timestamp,
        }
        if extra_ca_headers:
            ca_headers.update(extra_ca_headers)
        for k in sorted(ca_headers.keys()):
            parts.append(f"{k}:{ca_headers[k]}")
            parts.append("\n")
        result_headers = dict(ca_headers)

    parts.append(path)
    if query:
        sorted_query = "&".join(f"{k}={v}" for k, v in sorted(query.items()) if v is not None and v != "")
        if sorted_query:
            parts.append("?")
            parts.append(sorted_query)

    string_to_sign = "".join(parts)
    digest = hmac.new(_get_secret("NATIVE_APP_SECRET").encode(), string_to_sign.encode(), hashlib.sha256).digest()
    signature = base64.b64encode(digest).decode()

    result = dict(result_headers)
    result["x-ca-signature-headers"] = signature_headers_order
    result["x-ca-signature"] = signature
    result["date"] = date_str
    result["accept"] = accept
    result["content-type"] = content_type
    if content_md5:
        result["content-md5"] = content_md5
    result["_nonce"] = nonce
    result["_timestamp"] = timestamp
    return result

class LynkCoShareClient(ClientBase):
    def get_share_code(self):
        return self._request('GET', EP_GET_SHARE_CODE).json()

    def share_reporting(self, share_code: str, business_no: str = None,
                             first_classification: str = "文章", second_classification: str = "") -> dict:
            """
            分享上报（POST /app/v1/task/shareReporting?shareCode=<shareCode>，Origin 需为
            https://h5.lynkco.com）。网关会校验 businessNo 与 getShareCode 时的文章 id 是否
            一致。返回 success 不代表真正加分成功，需自行对比 myEnergy 的 point 字段确认。
            """
            business_no = business_no or DEFAULT_SHARE_ARTICLE_ID
            body = {
                "businessNo": business_no,
                "eventData": {
                    "firstClassification": first_classification,
                    "secondClassification": second_classification,
                },
            }
            resp = self._request(
                "POST", EP_SHARE_REPORTING_SIMPLE,
                params={"shareCode": share_code},
                json=body,
                extra_headers={"Origin": H5_SHARE_ORIGIN, "Referer": H5_SHARE_ORIGIN + "/"},
            )
            return resp.json()

    def share_lookup(self, share_code: str) -> dict:
            """（完整三步法-第1步）通过 shareCode 反查分享人 userId"""
            resp = self._request("POST", EP_SHARE_LOOKUP, json={"shareCode": share_code})
            return resp.json()

    def share_check(self, content_id: str, share_code: str) -> dict:
            """（完整三步法-第2步）分享前置校验"""
            resp = self._request("POST", EP_SHARE_CHECK, json={"contentId": content_id, "shareCode": share_code})
            return resp.json()

    def share_report(self, content_id: str, share_code: str) -> dict:
            """（完整三步法-第3步）真正上报分享、加能量体"""
            resp = self._request("POST", EP_SHARE_REPORT, json={"contentId": content_id, "shareCode": share_code})
            return resp.json()

    def do_share(self, article_id=None, content_id=None, use_simple=True):
        target = shared_target(article_id, content_id)
        article = latest_article(self) if not target['article'] and not target['code'] else {}
        article_id = target['article'] or article.get('articleId') or DEFAULT_SHARE_ARTICLE_ID
        code = target['code'] or share_code(self)
        if use_simple:
            checked(self.share_reporting(code, target['business'] or article_id, target['first'], target['second']))
            return {'via': 'simple', 'articleId': article_id, 'articleTitle': article.get('title','')}
        if not target['content']:
            raise TaskError('完整分享链需要本人分享内容的编号')
        complete_share(self,target['content'],code)
        return {'via':'full', 'articleId':article_id, 'articleTitle':article.get('title','')}


def legacy_h5_headers(method, path, params=None):
    fields = {'X-Ca-Key':_get_secret('H5_APP_KEY'), 'X-Ca-Nonce':str(uuid.uuid4()).upper(),
              'X-Ca-Signature-Method':'HmacSHA256', 'X-Ca-Timestamp':str(int(time.time() * 1000))}
    path = path + '?' + urlencode(sorted(params.items())) if params else path
    statement = '\n'.join([method.upper(), '*/*', '', 'application/json', '',
                            *(f'{key}:{value}' for key,value in fields.items()), path])
    signature = hmac.new(_get_secret('H5_APP_SECRET').encode(), statement.encode(), hashlib.sha256).digest()
    return {**fields, 'X-Ca-Signature-Headers':','.join(fields), 'X-Ca-Signature':base64.b64encode(signature).decode(),
            'Accept':'*/*', 'Content-Type':'application/json'}


def shared_target(article=None, content=None):
    url = os.getenv('LYNKCO_SHARE_URL', '').strip()
    business = os.getenv('LYNKCO_BUSINESS_NO', '').strip()
    first = os.getenv('LYNKCO_FIRST_CLASSIFICATION', '').strip()
    second = os.getenv('LYNKCO_SECOND_CLASSIFICATION', '').strip()
    code = os.getenv('LYNKCO_SHARE_CODE', '').strip()
    if url:
        parsed = urlsplit(url)
        if parsed.scheme != 'https' or parsed.netloc != 'h5.lynkco.com' or parsed.fragment:
            raise TaskError('分享地址须为本人从领克官方 App 复制的 HTTPS 链接')
        query = {key: values[0] for key, values in parse_qs(parsed.query,max_num_fields=50).items()}
        found = next((query[key] for key in ('id','dynamicId','articleId','goodId') if query.get(key)), '')
        if not found or business and found != business:
            raise TaskError('本人分享地址形成的内容编号与配置不一致')
        kinds = (('/dynamic/page-dynamic','动态'),('/activityDetail/page-activityDetail','活动'),
                 ('/series/page-detail','活动'),('/goods/page-info','商品'),('/exploration/activity/page-special-info','专题'))
        inferred = next((kind for route, kind in kinds if route in parsed.path), '文章' if '/article/' in parsed.path else '')
        if not inferred or first and first != inferred:
            raise TaskError('不识别领克分享地址所给内容分类')
        business, first = found, inferred
        second = second or query.get('typeCode','')
        code = code or query.get('shareCode','')
    first = first or '文章'
    if first != '文章' and not url:
        raise TaskError('非文章类型需要本人正式分享链接')
    article = article or business
    for candidate in (article, content, business):
        if candidate and not re.fullmatch(r'[A-Za-z0-9_-]{1,128}',candidate):
            raise TaskError('分享内容编号格式有误')
    if code and not re.fullmatch(r'[A-Za-z0-9_-]{8,256}',code):
        raise TaskError('本人分享码的格式有误')
    return {'article':article,'business':business,'first':first,'second':second,'code':code,'content':content or business}


def share_code(client):
    code = checked(client.get_share_code()).get('data')
    if not isinstance(code, str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,256}', code):
        raise TaskError('官方会话未返回可识别分享码，请从领克 App 使用正式分享功能')
    return code


def complete_share(client, content_id, code):
    checked(client.share_lookup(code))
    checked(client.share_check(content_id,code))
    checked(client.share_report(content_id,code))


def legacy_rows(raw, fallback, *, helpers=False):
    rows=[]
    for line in raw.splitlines():
        if not line.strip():
            continue
        token, pipe, device = line.partition('|')
        device = device.strip() if pipe else fallback
        token = token.strip()
        if not token or not device and not helpers:
            rows.append({'configurationError':True,'_legacy':True})
        elif not device:
            rows.append({'token':token,'_legacy':True})
        else:
            rows.append({'refreshToken':token,'deviceId':device,'_legacy':True})
    return rows


def private_cache_path(refresh, device):
    digest = hashlib.sha256((refresh+'\0'+device).encode()).hexdigest()
    folder = os.getenv('LYNK_CACHE_DIR','').strip()
    return (Path(folder).expanduser() if folder else Path.home()/'.cache'/'lynk-sign')/(digest+'.json')


def read_legacy_cache(path):
    try:
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,encoding='utf-8') as stream:
            details=os.fstat(stream.fileno())
            if not stat.S_ISREG(details.st_mode) or details.st_uid!=os.getuid() or details.st_mode & 0o077 or details.st_size>65536:
                raise ValueError()
            data=json.load(stream)
        if not isinstance(data,dict) or any(not isinstance(data[key],str) or not data[key] or re.search(r'[\x00-\x20\x7f]',data[key])
                for key in ('access','refresh') if key in data):
            raise ValueError()
        return data
    except FileNotFoundError:
        return {}
    except (OSError,ValueError,TypeError):
        raise TaskError('原会话缓存需为本人所有的合法 0600 文件') from None


@contextmanager
def locked_legacy_cache(path):
    lock = None
    try:
        path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        lock=os.open(str(path)+'.lock',os.O_NOFOLLOW|os.O_CREAT|os.O_RDWR,0o600)
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    except OSError:
        raise TaskError('旧账号缓存尚被使用或无法保存，请核对配置') from None
    finally:
        if lock is not None:
            os.close(lock)


def save_legacy_cache(path, record):
    temporary=None
    try:
        with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=path.parent,prefix='.lynk-',delete=False) as handle:
            temporary=Path(handle.name)
            json.dump(record,handle)
        os.replace(temporary,path)
    except OSError:
        raise TaskError('轮换结果无法安全保存，请通过官方 App 更新本人登录凭据') from None
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


def expiry_stamp(value):
    try:
        value=float(value)
        return value/1000 if value>1e12 else value
    except (TypeError,ValueError):
        from datetime import datetime
        try:
            return datetime.fromisoformat(str(value).replace('Z','+00:00')).timestamp()
        except (ValueError,OverflowError):
            return 0


def inspect_metrics(client, kind):
    path = {'growth':EP_GROWTH,'tasks':EP_TASKS,'name':EP_NAME}[kind]
    result = checked(client._request('GET',path).json())
    identity(result)
    data = result.get('data')
    if kind == 'growth':
        info = data.get('accountLevelVo', {}) if isinstance(data,dict) else {}
        if info and isinstance(info.get('growth'),(int,float)):
            log(f'领克成长值：{info["growth"]}')
    if kind == 'tasks':
        if not isinstance(data,(list,dict)):
            raise TaskError('领克任务列表响应格式不符')
        rows = data if isinstance(data,list) else data.get('tasks',data.get('list',[]))
        for row in rows:
            if isinstance(row,dict):
                title=public_title(row.get('taskName',row.get('taskTitle','')))[:80]
                progress=row.get('taskProcess')
                if title:
                    log(f'签到任务 {title}'+(f'，进度 {progress}' if isinstance(progress,(int,float)) else ''))
    return {'success':True}


def legacy_share(token, account):
    global ACTIVE_ACCOUNT
    content=ARGS.content_id or os.getenv('LYNK_SHARE_CONTENT_ID','') or LEGACY_ARTICLE
    if not re.fullmatch(r'\d{1,30}',content):
        raise TaskError('旧分享文章编号须为数字')
    code=share_code(LynkCoShareClient(token))
    query=urlencode({'id':content,'isShare':f'lynkco://wx/?routeUrl=/pages/exploration/article/index.js?id={content}', 'shareCode':code})
    log(f'手工分享链接：{H5_SHARE_ORIGIN}/app-h5/dist/web/pages/exploration/article/index.html?{query}')
    if not (ARGS.auto_share or enabled('LYNK_AUTO_SHARE','0')):
        return {'ok':True,'via':'manual-link'}
    helpers=legacy_rows(ARGS.token_b if ARGS.token_b is not None else os.getenv('LYNK_TOKEN_B',''),'',helpers=True)
    if not helpers:
        raise TaskError('启用旧分享点击需要本人显式配置 LYNK_TOKEN_B 账户')
    try:
        for index, helper in enumerate(helpers,1):
            validate_account(helper)
            helper_key = helper.get('token') or helper.get('refreshToken')
            if helper_key in {account.get('token'),account.get('refreshToken'),token} or (helper_key, content) in SEEN_HELPERS:
                log(f'⏭️ 分享参与账号 {index} 已用或为同一账号，本轮跳过')
                continue
            SEEN_HELPERS.add((helper_key,content))
            ACTIVE_ACCOUNT=helper
            helper_token=load_token(helper)
            if helper_token == token:
                log(f'⏭️ 分享参与账号 {index} 与发起账号相同')
                continue
            client=LynkCoShareClient(helper_token)
            before=energy(client)
            complete_share(client,content,code)
            time.sleep(2)
            after=energy(client)
            if after <= before:
                raise TaskError('分享点击未核验到积分增加，请在领克 App 核对')
            log(f'✅ 分享参与账号 {index} 已核实能量体增加')
    finally:
        ACTIVE_ACCOUNT=account
    return {'ok':True,'via':'legacy'}


def refresh_session(refresh, device_id):
    route='/auth/login/refresh'
    payload=None
    if SECRETS.get('nativeAppCode'):
        headers={'Authorization':'APPCODE '+_get_secret('NATIVE_APP_CODE'), 'Accept':'application/json',
                 'publicplatform':'iOS','user-agent':'CA_iOS_SDK_2.0','gl_dev_id':device_id,
                 'gl_app_version':APP_VERSION,'gl_app_build':IOS_APP_BUILD}
        try:
            payload=http('GET',NATIVE_BASE_URL+route, headers=headers, params={'refreshToken':refresh,'deviceId':device_id,
                 'deviceType':'IOS','appVersion':APP_VERSION}).json()
            service_check(200,payload)
            if not accepted(payload):
                payload=None
        except ServiceStop:
            raise
        except TaskError:
            raise TaskError('本人 AppCode 续期结果未确认，请在领克 App 核对会话') from None
    if payload is None:
        params={'refreshToken':refresh,'deviceId':device_id}
        headers=build_native_signature('GET',route,params)
        headers.update(device_headers())
        headers['gl_dev_id']=device_id
        payload=http('GET',NATIVE_BASE_URL+route,headers=headers,params=params).json()
    data=checked(payload).get('data')
    data=data if isinstance(data,dict) else {}
    dto=data.get('centerTokenDto') if isinstance(data.get('centerTokenDto'),dict) else data
    access=dto.get('token') or dto.get('accessToken')
    replacement=dto.get('refreshToken') or refresh
    if not all(isinstance(value,str) and value and not re.search(r'[\x00-\x20\x7f]',value) for value in (access,replacement)):
        raise TaskError('续期接口未确认有效的本人令牌')
    return {'access':access,'refresh':replacement,'expires':dto.get('expireAt',dto.get('expiresAt'))}


def load_token(account):
    refresh=account.get('refreshToken')
    try:
        if refresh and account.get('_legacy'):
            path=private_cache_path(refresh,account['deviceId'])
            with locked_legacy_cache(path):
                saved=read_legacy_cache(path)
                if not ARGS.no_cache and saved.get('access') and expiry_stamp(saved.get('expires'))>time.time()+60:
                    log('✅ 复用已保存的本人会话')
                    return saved['access']
                record=refresh_session(saved.get('refresh') or refresh,account['deviceId'])
                save_legacy_cache(path,record)
                log('✅ 已续期并保存轮换凭据')
                return record['access']
        if refresh:
            return refresh_session(refresh,account['deviceId'])['access']
    except ServiceStop:
        raise
    except TaskError:
        if not account.get('token'):
            raise
        log('⚠️ 续期失败，核对同账号显式配置的访问令牌')
    if account.get('token'):
        return account['token']
    raise TaskError('请提供本人正常登录后取得的访问令牌')


def lines(name):
    return [line.strip() for line in os.getenv(name, '').splitlines() if line.strip()]


def read_configuration():
    global SECRETS, TIMEOUT, TASK_MODE, SCHEDULE_MODE, ARGS
    class PrivateParser(argparse.ArgumentParser):
        def error(self, message):
            raise TaskError('命令参数无效，请检查账号选项的格式')

    parser=PrivateParser(description='领克签到与任务')
    parser.add_argument('--token')
    parser.add_argument('--device-id')
    parser.add_argument('--token-b')
    parser.add_argument('--content-id')
    parser.add_argument('--auto-share',action='store_true')
    parser.add_argument('--no-cache',action='store_true')
    parser.add_argument('--clear-cache',action='store_true')
    parser.add_argument('--quiet',action='store_true')
    ARGS=parser.parse_args()
    TASK_MODE=os.getenv('LYNKCO_TASK_MODE','daily').lower().strip()
    SCHEDULE_MODE=os.getenv('LYNKCO_MODE','all').lower().strip()
    if TASK_MODE not in ('daily','status','login','send-sms') or SCHEDULE_MODE not in ('all','native','legacy'):
        raise TaskError('请检查 LYNKCO_TASK_MODE 和 LYNKCO_MODE')
    if TASK_MODE in ('login','send-sms'):
        raise TaskError('需要短信或极验时请在领克官方 App 登录，随后使用本人授权会话')
    file_data={}
    if path:=os.getenv('LYNKCO_ENV_FILE','').strip():
        try:
            file_data=json.loads(Path(path).read_text(encoding='utf-8'))
            if not isinstance(file_data,dict):
                raise ValueError()
        except (OSError,TypeError,ValueError):
            raise TaskError('LYNKCO_ENV_FILE 不是可读取的本人 JSON 配置') from None
    try:
        bundle=json.loads(os.getenv('LYNKCO_APP_SECRETS','{}'))
        if not isinstance(bundle,dict):
            raise ValueError()
        SECRETS={**(file_data.get('secrets') or {}), **bundle}
    except (TypeError,ValueError):
        raise TaskError('LYNKCO_APP_SECRETS 必须是 JSON 对象') from None
    keys={'nativeAppKey':('LYNKCO_NATIVE_APP_KEY','LYNKCO_CA_KEY','LYNK_NATIVE_APP_KEY'),
          'nativeAppSecret':('LYNKCO_NATIVE_APP_SECRET','LYNKCO_CA_SECRET','LYNK_NATIVE_APP_SECRET'),
          'nativeAppCode':('LYNKCO_NATIVE_APP_CODE','LYNKCO_APP_CODE','LYNK_APP_CODE'),
          'loginAppCode':('LYNKCO_LOGIN_APP_CODE',), 'glDevId':('LYNKCO_NATIVE_GL_DEV_ID',),
          'h5AppKey':('LYNK_H5_APP_KEY',), 'h5AppSecret':('LYNK_H5_APP_SECRET',)}
    for key, aliases in keys.items():
        if raw_value:=next((os.environ[alias] for alias in aliases if os.getenv(alias)), ''):
            SECRETS.setdefault(key,raw_value)
    accounts=[]
    if SCHEDULE_MODE in ('all','native') and ARGS.token is None and not ARGS.clear_cache:
        if raw_accounts:=lines('LYNKCO_ACCOUNTS'):
            for line in raw_accounts:
                try:
                    row=json.loads(line)
                    if not isinstance(row,dict):
                        raise ValueError()
                    accounts.append(row)
                except (ValueError,TypeError):
                    accounts.append({'configurationError':True})
        else:
            groups=[lines(name) for name in ('LYNKCO_REFRESH_TOKEN','LYNKCO_DEVICE_ID','LYNKCO_TOKEN')]
            for index in range(max(map(len,groups))):
                accounts.append({name:row[index] if index<len(row) else ''
                                 for name,row in zip(('refreshToken','deviceId','token'),groups)})
            if not accounts and isinstance(file_data.get('user'),dict):
                accounts.append(file_data['user'])
    if SCHEDULE_MODE in ('all','legacy') or ARGS.token is not None or ARGS.clear_cache:
        fallback=ARGS.device_id or os.getenv('LYNK_DEVICE_ID','')
        raw=ARGS.token if ARGS.token is not None else (os.getenv('LYNK_ACCOUNTS','') or os.getenv('LYNK_REFRESH_TOKEN',''))
        accounts.extend(legacy_rows(raw,fallback))
    if not accounts:
        raise TaskError('未配置领克账号，请设置 LYNKCO_ACCOUNTS 或旧 LYNK_ACCOUNTS')
    if not ARGS.clear_cache:
        _get_secret('NATIVE_APP_KEY')
        _get_secret('NATIVE_APP_SECRET')
    try:
        TIMEOUT=float(os.getenv('LYNKCO_TIMEOUT','30'))
        delay=float(os.getenv('LYNKCO_ENERGY_DELAY','5'))
        if not 0<TIMEOUT<=120 or not 0<=delay<=120:
            raise ValueError()
    except ValueError:
        raise TaskError('网络超时或积分查询等待超出有效范围') from None
    if os.getenv('LYNKCO_SHARE_MODE','simple') not in ('simple','full'):
        raise TaskError('LYNKCO_SHARE_MODE 支持 simple 或 full')
    return accounts,delay


def validate_account(account):
    if account.get("configurationError"):
        raise TaskError("账号行不是有效JSON对象")
    for key in ("token", "refreshToken", "deviceId"):
        if key in account and (not isinstance(account[key], str) or re.search(r"[\x00-\x1f\x7f]",account[key])):
            raise TaskError("账号凭据字段必须是字符串")
    if account.get("refreshToken") and not account.get("deviceId"):
        raise TaskError("refreshToken必须配套同账号deviceId")
    if not (account.get("refreshToken") or account.get("token")):
        raise TaskError("账号缺少token或refreshToken")


def identity(response):
    data = response.get("data")
    if isinstance(data, dict):
        # 只展示官方明确的非秘密身份字段，不打印任意响应内容。
        for key in ("nickname", "nickName", "username", "displayName", "publicUid", "uid", "userId", "accountId"):
            value = data.get(key)
            if isinstance(value, (str, int)) and value != "":
                text = str(value)
                if key in ("nickname", "nickName", "username", "displayName"):
                    import re
                    text = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", text)
                # 防止错误响应把已知凭据放入身份字段。
                secrets = list(SECRETS.values()) + list(ACTIVE_ACCOUNT.values())
                if any(isinstance(s, str) and s and s in text for s in secrets):
                    continue
                log("官方账号身份：" + text.replace("\n", " ").replace("\r", " "))
                return


def public_title(value):
    import re
    text = str(value).replace("\n", " ").replace("\r", " ")
    for secret in list(SECRETS.values()) + list(ACTIVE_ACCOUNT.values()):
        if isinstance(secret, str) and secret:
            text = text.replace(secret, "[REDACTED]")
    return re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[REDACTED]", text)


ACTIVE_ACCOUNT = {}


def energy(client):
    result = checked(client._request("GET", EP_MY_ENERGY).json())
    identity(result)
    data = result.get("data")
    if not isinstance(data, dict) or "point" not in data:
        raise TaskError("积分响应缺少point字段")
    try:
        value = float(data["point"])
        if not __import__("math").isfinite(value):
            raise ValueError()
    except (TypeError, ValueError):
        raise TaskError("积分字段格式异常") from None
    log(f"当前能量体积分：{value:g}")
    return value


def run_account(index, account, delay):
    global ACTIVE_ACCOUNT
    ACTIVE_ACCOUNT = account
    stopped = False
    start = time.monotonic()
    stats = {"total": 0, "success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0}
    result = {"already_signed": False, "day_info": None, "sign_result": None, "share_result": None,
              "energy_before": None, "energy_after": None, "continue_info": None}
    def stage(name, function, skip=False):
        nonlocal stopped
        skip = skip or stopped
        stats["total"] += 1
        clock = time.monotonic()
        log(f"账号{index} · 阶段{stats['total']}：{name}")
        state = "skipped" if skip or DRY_RUN else "success"
        value = None
        try:
            if DRY_RUN:
                log("⏭️ 断网预演：检查流程，不发送请求、不改变业务状态")
            elif skip:
                log("⏭️ 配置关闭或前置条件未满足")
            else:
                value = function()
                if isinstance(value, dict) and value.get("already_signed"):
                    state = "alreadyComplete"
                log("☑️ 今日已完成" if state == "alreadyComplete" else "✅ 业务结果已核验")
        except Exception as exc:
            state = "failed"
            if isinstance(exc, ServiceStop):
                stopped = True
            # 只允许本程序定义的固定错误信息进入日志。
            log("❌ " + (str(exc) if isinstance(exc, TaskError) else "处理失败，响应字段或运行环境异常"))
        stats[state] += 1
        log(f"账号{index} · 阶段{stats['total']}结束：{state}，耗时{time.monotonic()-clock:.2f}秒")
        return value
    log(f"===== 账号{index}开始 =====")
    try:
        validate_account(account)
    except TaskError as exc:
        log("❌ 账号配置错误：" + str(exc))
        stats.update(total=1, failed=1)
    else:
        token = stage("令牌获取与续期", lambda: load_token(account))
        if token:
            ACTIVE_ACCOUNT = dict(account, token=token)
        if DRY_RUN:
            # 预演同时构造原生签名，检查凭据类型及签名契约，不请求接口。
            try:
                build_native_signature("POST", EP_SIGN_UPGRADE, content_type="application/json; charset=utf-8", body=b"{}")
                log("✅ DRY_RUN 签名构造检查通过")
            except Exception:
                stats["failed"] += 1
                stats["total"] += 1
                log("❌ DRY_RUN 签名配置异常")
        client = LynkCoSignClient(token) if token else None
        result["energy_before"] = stage("查询任务前积分", lambda: energy(client), skip=not token)
        def sign():
            info = client.get_sign_day_info()
            identity(info)
            status = (info.get("data") or {}).get("signStatus")
            result["day_info"] = {"success": True, "data": {"signStatus": status}}
            if status not in (0, 1, "0", "1"):
                raise TaskError("签到状态不明确，停止写操作")
            if str(status) == "1":
                result["already_signed"] = True
                return {"already_signed": True}
            sign_response = client.do_sign()
            if str((client.get_sign_day_info().get("data") or {}).get("signStatus")) != "1":
                raise TaskError("签到请求已提交，但复查未确认今日签到")
            reward = (sign_response.get("data") or {}).get("rewardEnergyNumber")
            result["sign_result"] = {"success": True, "data": {}}
            if isinstance(reward, (int, float)):
                result["sign_result"]["data"]["rewardEnergyNumber"] = reward
                log(f"签到奖励能量体：{reward}")
        def status_only():
            data=client.get_sign_day_info()
            identity(data)
            status=(data.get('data') or {}).get('signStatus')
            if status not in (0,1,'0','1'):
                raise TaskError('签到状态不明确')
            log('今日签到：'+('已经签到' if str(status)=='1' else '尚未签到'))
            return {'already_signed':str(status)=='1'}
        stage("查询签到状态并签到" if TASK_MODE=='daily' else '查询今日签到状态',
              sign if TASK_MODE=='daily' else status_only,skip=not token)
        def continued():
            data = client.get_continue_days()
            identity(data)
            info = data.get("data") or {}
            safe = {}
            if isinstance(info, dict):
                for key in ("continueDays", "signCard", "signCardCount", "signCardNumber", "continueSignDays"):
                    if isinstance(info.get(key), (int, float)):
                        log(f"连续签到信息 {key}：{info[key]}")
                        safe[key] = info[key]
            return {"success": True, "data": safe}
        result["continue_info"] = stage("连续签到天数及签到卡查询", continued, skip=not token)
        stage('查询成长值',lambda:inspect_metrics(client,'growth'),skip=not token or not (account.get('_legacy') or TASK_MODE=='status' or enabled('LYNKCO_QUERY_GROWTH','0')))
        stage('查询签到任务',lambda:inspect_metrics(client,'tasks'),skip=not token or not (account.get('_legacy') or TASK_MODE=='status' or enabled('LYNKCO_QUERY_TASKS','0')))
        stage('查询本人官方身份',lambda:inspect_metrics(client,'name'),skip=not token or not enabled('LYNKCO_FETCH_ACCOUNT_NAME','0'))
        def share():
            if account.get('_legacy'):
                return legacy_share(token,account)
            try:
                share_delay=float(os.getenv('LYNKCO_SHARE_DELAY_SECONDS','0'))
                if not 0<=share_delay<=3600:
                    raise ValueError()
            except ValueError:
                raise TaskError('分享等待须为 0 至 3600 秒') from None
            if share_delay:
                time.sleep(share_delay)
            before = energy(client)
            share_client = LynkCoShareClient(token)
            response = share_client.do_share(article_id=os.getenv("LYNKCO_ARTICLE_ID") or None,
                content_id=os.getenv("LYNKCO_CONTENT_ID") or None,
                use_simple=os.getenv("LYNKCO_SHARE_MODE", "simple") == "simple")
            time.sleep(delay)
            after = energy(client)
            log(f"分享链路：{response['via']}；分享前后积分变化：{after-before:g}")
            if after <= before:
                raise TaskError("分享上报已受理，但未核验到加分；可能已达每日上限，请在App核对")
            title = public_title(response.get("articleTitle", ""))
            if title:
                log("分享文章：" + title)
            return {"ok": True, "via": response["via"], "pointsDelta": after-before,
                    "articleId": response["articleId"], "articleTitle": title}
        should_share = (account.get('_legacy') or enabled('LYNKCO_DO_SHARE')) and TASK_MODE=='daily'
        result['share_result'] = stage('正式分享及积分核验',share,skip=not token or not should_share)
        def after():
            time.sleep(delay)
            return energy(client)
        result["energy_after"] = stage("查询任务后积分", after, skip=not token)
    ok = stats["failed"] == 0
    stats["seconds"] = round(time.monotonic()-start, 3)
    log(f"账号{index}统计：总任务{stats['total']}，成功{stats['success']}，已完成{stats['alreadyComplete']}，跳过{stats['skipped']}，失败{stats['failed']}，耗时{stats['seconds']}秒")
    # 保留原编排结果字段，输出只包含核验摘要而非服务端原始响应。
    for key in ("energy_before", "energy_after"):
        value = result[key]
        if value is not None:
            result[key] = {"success": True, "data": {"point": value}}
    print(json.dumps({"account": index, "ok": ok, "mode": "dry-run" if DRY_RUN else "live", **result}, ensure_ascii=False))
    return {"account": index, "ok": ok, "statistics": stats}


def notification_selected():
    switch=os.getenv('QINGLONG_NOTIFY','auto').strip().lower()
    if switch in ('0','false','no','off'):
        return False
    if switch in ('1','true','yes','on'):
        return True
    names={'c087eb48daa78349','lynkco_qinglong_single.py','scripts/lynkco_qinglong_single.py'}
    if SCHEDULE_MODE in ('all','legacy'):
        names.update({'c537807373d74e3f','ql_lynk.py','scripts/ql_lynk.py'})
    selectors=os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    if selectors is None:
        return False
    return any(fnmatch.fnmatchcase(name,selector) for selector in re.split(r'[,;\s]+',selectors) if selector for name in names)


def legacy_notice(body):
    title='领克签到与账户任务'
    destinations=[]
    for key, hosts, data in (
        ('PUSH_WECOM_WEBHOOK',{'qyapi.weixin.qq.com'},{'msgtype':'text','text':{'content':body}}),
        ('PUSH_DINGTALK_WEBHOOK',{'oapi.dingtalk.com'},{'msgtype':'text','text':{'content':body}}),
        ('PUSH_FEISHU_WEBHOOK',{'open.feishu.cn','open.larksuite.com'},{'msg_type':'text','content':{'text':body}}),
    ):
        if url:=os.getenv(key,'').strip():
            if urlsplit(url).hostname in hosts:
                destinations.append((url,data))
    bot=os.getenv('PUSH_TG_BOT_TOKEN','').strip()
    chat=os.getenv('PUSH_TG_CHAT_ID','').strip()
    if re.fullmatch(r'[0-9]{1,25}:[A-Za-z0-9_-]{1,150}',bot) and chat:
        destinations.append((f'https://api.telegram.org/bot{bot}/sendMessage',{'chat_id':chat,'text':body}))
    for key,url in (('PUSH_SERVERCHAN_KEY','https://sctapi.ftqq.com/'), ('PUSH_PUSHPLUS_TOKEN','https://www.pushplus.plus/send')):
        if token:=os.getenv(key,'').strip():
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,128}',token):
                continue
            if key=='PUSH_SERVERCHAN_KEY':
                destinations.append((url+token+'.send',{'title':title,'desp':body}))
            else:
                destinations.append((url,{'token':token,'title':title,'content':body,'template':'txt'}))
    if bark:=os.getenv('PUSH_BARK_URL','').strip():
        if '://' not in bark:
            bark='https://api.day.app/'+bark
        destinations.append((bark,{'title':title,'body':body}))
    for url,payload in destinations:
        try:
            parts=urlsplit(url)
            if parts.scheme!='https' or parts.username or parts.password:
                raise ValueError()
            request=Request(url,method='POST',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
            with build_opener(NoRedirect).open(request,timeout=8) as reply:
                if not 200<=reply.status<300:
                    raise TaskError('通知失败')
            log('✅ 旧通知渠道已发送')
        except Exception:
            log('⚠️ 旧通知渠道不可用')


def article_candidates(node):
    if isinstance(node,dict):
        if isinstance(node.get('title'),str) and re.fullmatch(r'\d{1,30}',str(node.get('articleId',''))):
            yield node
        for child in node.values():
            yield from article_candidates(child)
    elif isinstance(node,list):
        for child in node:
            yield from article_candidates(child)


def latest_article(client):
    try:
        limit=int(os.getenv('LYNKCO_LATEST_ARTICLE_LIMIT','0'))
        if not 0<=limit<=50:
            raise ValueError()
    except ValueError:
        raise TaskError('详情排序的文章数须为 0 至 50') from None
    found={}
    for page in range(1,6):
        try:
            result=checked(client._request('POST',EP_EXPLORE_SQUARE_INDEX,json={
                'dynamicSort':'new','uniqueId':'','refreshType':'MORE','pageNo':page}).json())
            for current in article_candidates(result.get('data')):
                found.setdefault(str(current['articleId']),current)
                if len(found)>=max(1,limit):
                    break
            if len(found)>=max(1,limit):
                break
        except ServiceStop:
            raise
        except TaskError:
            log(f'⚠️ 信息流第 {page} 页未通过查询')
    if not found:
        return {}
    if not limit:
        return next(iter(found.values()))
    def sort_stamp(item):
        return max(expiry_stamp(item.get(key)) for key in ('publishTime','updatedAt','updateTime','createdAt','createTime'))
    for article_id, metadata in found.items():
        try:
            result=checked(client._request('GET','/app/explore/home-page/article/content/'+article_id).json()).get('data')
            if isinstance(result,dict):
                detail=result.get('data',result)
                if isinstance(detail,dict):
                    found[article_id]={**metadata,**detail,'articleId':article_id}
        except ServiceStop:
            raise
        except TaskError:
            log('⚠️ 文章详情暂不可用，保留已下发的信息流内容')
    return max(found.values(),key=sort_stamp)


def notify_summary(body):
    if DRY_RUN:
        return 'dry-run'
    if not notification_selected():
        log("⏭️ QINGLONG_NOTIFY已关闭通知")
        return "disabled"
    delivered = False
    if enabled("LYNKCO_QL_NOTIFY") and (SCHEDULE_MODE!='legacy' or enabled('LYNK_USE_QL_NOTIFY')):
        env={key:value for key,value in os.environ.items() if not key.startswith(('LYNK_', 'LYNKCO_'))}
        paths = []
        directory = os.getenv("QINGLONG_NOTIFY_DIR", "")
        if directory:
            paths.append(Path(directory) / "notify.py")
        paths += [Path(__file__).parent / "notify.py", Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")]
        try:
            spec = importlib.util.find_spec("notify")
            if spec and spec.origin:
                paths.insert(0, Path(spec.origin))
        except Exception:
            pass
        # 子进程隔离通知模块，限定超时、禁止其输出，保护业务退出码。
        code = '''import sys, socket, importlib.util
if sys.argv[4] == "1":
    def deny(*a, **k): raise RuntimeError("dry-run: network disabled")
    socket.socket.connect = deny
    socket.socket.connect_ex = deny
    socket.create_connection = deny
    socket.getaddrinfo = deny
    socket.socket.sendto = deny
spec = importlib.util.spec_from_file_location("ql_notify", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.send(sys.argv[2], sys.argv[3])
'''
        for path in dict.fromkeys(paths):
            if path.is_file():
                try:
                    subprocess.run([sys.executable, "-c", code, str(path), "领克App每日签到分享", body, "1" if DRY_RUN else "0"],
                        timeout=20, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
                    delivered = True
                    break
                except Exception:
                    log("⚠️ 青龙Python通知不可用，业务退出码保持不变")
        if not delivered and not DRY_RUN:
            node_paths = ([Path(directory) / "sendNotify.js"] if directory else []) + [Path("/ql/data/scripts/sendNotify.js"), Path("/ql/scripts/sendNotify.js")]
            for path in node_paths:
                if path.is_file():
                    try:
                        subprocess.run(["node", "-e", "Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>process.exit(1));", str(path), "领克App每日签到分享", body],
                            timeout=20, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
                        delivered = True
                        break
                    except Exception:
                        log("⚠️ 青龙Node通知不可用，业务退出码保持不变")
    key = os.getenv("LYNKCO_BARK_KEY", "")
    if key and not DRY_RUN:
        try:
            payload = {"title": "领克App每日签到分享", "markdown": body, "group": "LynkCo签到", "level": "active"}
            if os.getenv("LYNKCO_BARK_ICON"):
                payload["icon"] = os.environ["LYNKCO_BARK_ICON"]
            # Key只出现在固定目标URL，不记录请求URL和异常。
            from urllib.parse import quote
            checked(http("POST", "https://api.day.app/" + quote(key, safe=""),
                headers={"Content-Type": "application/json; charset=utf-8"}, data=json.dumps(payload).encode()).json())
            log("✅ Bark摘要通知已发送")
        except Exception:
            log("⚠️ Bark通知失败，业务退出码保持不变")
    if SCHEDULE_MODE in ('all','legacy'):
        legacy_notice(body)
    state = "delivered" if delivered else ("dry-run-unavailable" if DRY_RUN else "unavailable")
    log("通知状态：" + state + ("（预演禁止联网）" if DRY_RUN else ""))
    return state


def main():
    global DRY_RUN
    DRY_RUN = enabled('LYNKCO_DRY_RUN','0') or enabled('LYNK_DRY_RUN','0')
    SEEN_TOKENS.clear()
    SEEN_HELPERS.clear()
    start = time.monotonic()
    log("========== 🐉 领克 App 每日签到与任务 ==========")
    log("开始时间：" + time.strftime("%Y-%m-%d %H:%M:%S"))
    log("运行模式：" + ("完全断网预演" if DRY_RUN else "正式运行"))
    summaries = []
    count = max(len(lines("LYNKCO_ACCOUNTS")), len(lines("LYNKCO_REFRESH_TOKEN")), len(lines("LYNKCO_DEVICE_ID")), len(lines("LYNKCO_TOKEN")))
    configuration_error = False
    try:
        accounts, delay = read_configuration()
        count = len(accounts)
        log(f"账号总数：{count}")
        for index, account in enumerate(accounts,1):
            keys={account[k] for k in ('token','refreshToken') if isinstance(account.get(k),str) and account[k]}
            if keys.intersection(SEEN_TOKENS):
                log(f'⏭️ 账号 {index} 与已配置账号凭据重复，跳过')
                summaries.append({'account':index,'ok':True,'duplicate':True,'statistics':
                                  {'total':1,'success':0,'alreadyComplete':0,'skipped':1,'failed':0,'seconds':0}})
                continue
            SEEN_TOKENS.update(keys)
            if ARGS.clear_cache:
                validate_account(account)
                if not DRY_RUN:
                    private_cache_path(account['refreshToken'], account['deviceId']).unlink(missing_ok=True)
                log(f'✅ 账号 {index} '+('预演清理缓存' if DRY_RUN else '已清除原私有缓存'))
                summaries.append({'account':index,'ok':True,'statistics':
                                  {'total':1,'success':1,'alreadyComplete':0,'skipped':0,'failed':0,'seconds':0}})
            else:
                summaries.append(run_account(index, account, delay))
    except (Exception, SystemExit) as exc:
        configuration_error = True
        log(f"账号总数：{count}")
        log("❌ 配置或执行错误：" + (str(exc) if isinstance(exc, TaskError) else "配置格式或运行环境异常"))
    duplicate = sum(bool(item.get("duplicate")) for item in summaries)
    success = sum(item["ok"] for item in summaries)-duplicate
    failed = count-success-duplicate
    status = ("configuration-error" if configuration_error else "failure" if failed == count and failed else
              "partial-failure" if failed else "dry-run" if DRY_RUN else "success")
    code = 1 if configuration_error or failed else 0
    log("--------------------------------------------------------")
    log(f"任务统计：账号总数{count}，成功{success}，失败{failed}，重复跳过{duplicate}")
    totals = {key: sum(item["statistics"][key] for item in summaries) for key in ("total", "success", "alreadyComplete", "skipped", "failed")}
    log("子任务统计：" + json.dumps(totals, ensure_ascii=False))
    body = f"状态：{status}\n账号总数：{count}\n成功：{success}\n失败：{failed}\n配置错误：{'是' if configuration_error else '否'}"
    footer, _=random_text(dry_run=DRY_RUN or configuration_error,timeout=3.0)
    notification=notify_summary(body+'\n'+footer)
    elapsed = round(time.monotonic()-start, 3)
    finish = time.strftime("%Y-%m-%d %H:%M:%S")
    log(f"总耗时：{elapsed}秒；完成时间：{finish}")
    log("最终状态：" + status)
    if DRY_RUN and not code:
        log("✅ DRY_RUN_OK：断网预演通过；未验证真实业务")
    elif not code:
        log("✅ LYNKCO_TASK_SUCCESS：所有账号业务核验通过")
    _ql_log_print("TASK_SUMMARY=" + json.dumps({"status": status, "mode": "dry-run" if DRY_RUN else "live",
        "accounts": count, "success": success, "failed": failed, "skippedDuplicateAccounts":duplicate, "configurationError": configuration_error,
        "accountResults": summaries, "tasks": totals, "notification": notification,
        "elapsedSeconds": elapsed, "finishTime": finish, "exitCode": code}, ensure_ascii=False, separators=(",", ":")))
    print(footer,flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
