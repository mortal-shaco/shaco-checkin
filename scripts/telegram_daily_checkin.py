#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: Telegram每日Bot签到
# cron: 33 8 * * *
# dependencies: telethon,PySocks
"""Telegram 每日 Bot 签到（青龙维护版）。

MIT License
Copyright (c) 2026 Md. Redwan Ahmed

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

Derived from redwan-cse/telegram-daily-checkin telegram_daily_checkin.py
(commit 67be15b79b34cdd112208e33cfe7524d90df7e45, MIT).
Catalog 2422813024d0fddc / SHA256
922182284336e7a766b32e1772f392c0c327834c32d112a83835d4021d50d81c.

保留上游用户可见能力：多账号、每账号多 Bot、send_command / send_message /
click_button、显式 manual_ui_required 失败、可选 SOCKS5、Bot 间与账号间随机
间隔、Bot 失败隔离、展示 Telegram 公开身份。

青龙适配：
- 凭据改为环境变量，每行一个账号；不再依赖 YAML / Docker / 交互式登录。
- 必须预先准备 Telethon StringSession；定时任务禁止交互输入验证码。
- 默认关闭随机延迟与会话落盘，避免不安全的默认副作用。
- TELEGRAM_DAILY_DRY_RUN=1 完全断网预演；不导入 Telethon、不触网。
- 时间轴日志、TASK_SUMMARY、青龙 notify.py / sendNotify.js 脱敏通知。

参数获取：
1. 打开 https://my.telegram.org/apps 登录本人账号，创建应用取得 api_id / api_hash。
2. 在可信本机用 Telethon 一次性登录并导出 StringSession（勿把会话发给他人）。
3. 将账号标签、api_id、api_hash、StringSession 与机器人动作写入
   TELEGRAM_DAILY_ACCOUNTS，每行一个账号。

仅对本人授权操作的 Telegram 账号与 Bot 使用。
"""

from __future__ import annotations

_QL_LOG_TITLE = 'Telegram每日Bot签到'
_QL_LOG_MODE_VARS = ('TELEGRAM_DAILY_DRY_RUN',)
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

import asyncio
import fnmatch
import importlib.util
import json
import os
import random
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
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

TASK_NAME = "Telegram每日Bot签到"
CATALOG_ID = "2422813024d0fddc"
NOTIFY_IDENTITIES = (
    CATALOG_ID,
    "scripts/telegram_daily_checkin.py",
    "telegram_daily_checkin.py",
    "candidate.py",
    "output/candidate.py",
)
DRY_RUN_ENV = "TELEGRAM_DAILY_DRY_RUN"
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
SUPPORTED_ACTIONS = {"send_command", "send_message", "click_button", "manual_ui_required"}
DEFAULT_TIMEOUT = 30


@dataclass(frozen=True)
class BotAction:
    type: str
    value: str
    wait_seconds: int = 5


@dataclass(frozen=True)
class BotCheckin:
    username: str
    actions: tuple[BotAction, ...]


@dataclass(frozen=True)
class AccountConfig:
    account_id: str
    api_id: int
    api_hash: str
    session: str
    bots: tuple[BotCheckin, ...]


@dataclass
class StageStat:
    name: str
    ok: int = 0
    failed: int = 0
    skipped: int = 0
    already: int = 0


@dataclass
class AccountResult:
    index: int
    account_id: str
    identity: str
    ok: bool
    message: str
    stages: list[dict[str, Any]]
    elapsed: float
    bot_ok: int = 0
    bot_fail: int = 0
    limited: bool = False
    skipped: bool = False


def now_text() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S%z")


def clock() -> str:
    return datetime.now().astimezone().strftime("%H:%M:%S")


def log(message: str, icon: str = "◆") -> None:
    _ql_log_print(f"{clock()}  {icon} {message}", flush=True)


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def truthy(name: str) -> bool:
    return env(name).lower() in TRUE_VALUES


def dry_run_enabled() -> bool:
    return truthy(DRY_RUN_ENV)


def parse_bool(value: str, label: str) -> bool:
    normalized = str(value or "").strip().lower()
    if normalized in TRUE_VALUES:
        return True
    if normalized in FALSE_VALUES or normalized == "":
        return False
    raise ValueError(f"{label} 必须是布尔值")


def parse_non_negative_int(name: str, default: int) -> int:
    raw = env(name)
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} 必须是整数") from exc
    if value < 0:
        raise ValueError(f"{name} 不能为负数")
    return value


def normalize_bot_username(username: str) -> str:
    text = username.strip()
    if not text:
        raise ValueError("机器人用户名不能为空")
    if not text.startswith("@"):
        text = "@" + text
    if not text.lstrip("@").strip():
        raise ValueError("机器人用户名不能为空")
    return text


def parse_simple_bots(spec: str) -> tuple[BotCheckin, ...]:
    bots: list[BotCheckin] = []
    for raw_item in spec.split(";"):
        item = raw_item.strip()
        if not item:
            continue
        if ":" not in item:
            username = normalize_bot_username(item)
            bots.append(BotCheckin(username=username, actions=(BotAction("send_command", "/checkin"),)))
            continue
        username_raw, command = item.split(":", 1)
        username = normalize_bot_username(username_raw)
        command = command.strip()
        if not command:
            raise ValueError("机器人命令/消息不能为空")
        action_type = "send_command" if command.startswith("/") else "send_message"
        bots.append(BotCheckin(username=username, actions=(BotAction(action_type, command),)))
    if not bots:
        raise ValueError("至少配置一个机器人")
    return tuple(bots)


def parse_json_bots(spec: str) -> tuple[BotCheckin, ...]:
    try:
        payload = json.loads(spec)
    except json.JSONDecodeError as exc:
        raise ValueError("机器人 JSON 配置无效") from exc
    if not isinstance(payload, list) or not payload:
        raise ValueError("机器人 JSON 必须是非空数组")
    bots: list[BotCheckin] = []
    for index, item in enumerate(payload, start=1):
        if isinstance(item, str):
            bots.append(
                BotCheckin(
                    username=normalize_bot_username(item),
                    actions=(BotAction("send_command", "/checkin"),),
                )
            )
            continue
        if not isinstance(item, dict):
            raise ValueError(f"bots[{index}] 必须是字符串或对象")
        username = normalize_bot_username(str(item.get("username") or ""))
        actions_raw = item.get("actions")
        if actions_raw is None:
            command = str(item.get("command") or "/checkin")
            if not command.strip():
                raise ValueError(f"机器人 {index} 的 command 不能为空")
            action_type = "send_command" if command.startswith("/") else "send_message"
            actions = (BotAction(action_type, command),)
        else:
            if not isinstance(actions_raw, list) or not actions_raw:
                raise ValueError(f"机器人 {index} 的 actions 必须是非空数组")
            parsed: list[BotAction] = []
            for action_index, action_raw in enumerate(actions_raw, start=1):
                if not isinstance(action_raw, dict):
                    raise ValueError(f"机器人 {index} 的 action[{action_index}] 必须是对象")
                action_type = str(action_raw.get("type") or "").strip()
                if action_type not in SUPPORTED_ACTIONS:
                    raise ValueError(f"机器人 {index} 有不支持的动作类型")
                value = str(
                    action_raw.get("value")
                    or action_raw.get("text")
                    or action_raw.get("button_text")
                    or ""
                )
                if not value.strip():
                    raise ValueError(f"机器人 {index} 的 action[{action_index}] value 不能为空")
                wait_seconds = int(action_raw.get("wait_seconds", 5))
                if wait_seconds < 0:
                    raise ValueError(f"机器人 {index} 的 wait_seconds 不能为负数")
                parsed.append(BotAction(action_type, value, wait_seconds))
            actions = tuple(parsed)
        bots.append(BotCheckin(username=username, actions=actions))
    return tuple(bots)


def parse_bots(spec: str) -> tuple[BotCheckin, ...]:
    text = spec.strip()
    if not text:
        raise ValueError("机器人配置不能为空")
    if text.startswith("["):
        return parse_json_bots(text)
    return parse_simple_bots(text)


def parse_account_line(line: str, index: int, global_api_id: int, global_api_hash: str) -> AccountConfig:
    # 按有限次 | 拆分，保留机器人配置原文（可含 JSON 与冒号）。
    parts = [item.strip() for item in line.split("|", 4)]
    account_id = f"account{index}"
    api_id = global_api_id
    api_hash = global_api_hash
    session = ""
    bots_spec = ""

    if len(parts) == 5:
        # 账号标签|api_id|api_hash|string_session|机器人配置
        account_id = parts[0] or account_id
        try:
            api_id = int(parts[1] or global_api_id)
        except ValueError as exc:
            raise ValueError(f"账号 {index} 的 api_id 必须是整数") from exc
        api_hash = parts[2] or global_api_hash
        session = parts[3]
        bots_spec = parts[4]
    elif len(parts) == 4:
        if parts[0].isdigit():
            # api_id|api_hash|string_session|机器人配置
            api_id = int(parts[0])
            api_hash = parts[1] or global_api_hash
            session = parts[2]
            bots_spec = parts[3]
        elif parts[1].isdigit():
            # 账号标签|api_id|api_hash|string_session（机器人用 TELEGRAM_DAILY_BOTS）
            account_id = parts[0] or account_id
            api_id = int(parts[1])
            api_hash = parts[2] or global_api_hash
            session = parts[3]
            bots_spec = ""
        else:
            raise ValueError(
                "四字段格式请使用 api_id|api_hash|string_session|机器人配置，"
                "或 账号标签|api_id|api_hash|string_session"
            )
    elif len(parts) == 3:
        # 账号标签|string_session|机器人配置（依赖全局 TELEGRAM_API_ID/HASH）
        account_id = parts[0] or account_id
        session = parts[1]
        bots_spec = parts[2]
    elif len(parts) == 2:
        # string_session|机器人配置
        session = parts[0]
        bots_spec = parts[1]
    else:
        raise ValueError(
            "账号行格式无效。推荐：账号标签|api_id|api_hash|string_session|机器人配置"
        )

    if not account_id:
        raise ValueError("账号标签不能为空")
    if api_id <= 0 or not api_hash:
        raise ValueError(
            f"账号 {index} 缺少有效 api_id/api_hash；"
            "请写在行内或设置 TELEGRAM_API_ID 与 TELEGRAM_API_HASH"
        )
    if not session:
        raise ValueError(f"账号 {index} 缺少 StringSession")
    if any(ch in session for ch in ("\r", "\n", "\x00")):
        raise ValueError(f"账号 {index} 的会话值包含非法控制字符")
    if not bots_spec:
        bots_spec = env("TELEGRAM_DAILY_BOTS")
    if not bots_spec:
        raise ValueError(
            f"账号 {index} 缺少机器人配置；请写在行末或设置 TELEGRAM_DAILY_BOTS"
        )
    bots = parse_bots(bots_spec)
    return AccountConfig(
        account_id=account_id,
        api_id=api_id,
        api_hash=api_hash,
        session=session,
        bots=bots,
    )


def load_accounts() -> list[AccountConfig]:
    raw = env("TELEGRAM_DAILY_ACCOUNTS")
    if not raw:
        raise ValueError(
            "缺少必填凭据 TELEGRAM_DAILY_ACCOUNTS。"
            "每行一个账号：账号标签|api_id|api_hash|string_session|机器人配置"
        )
    global_api_id = 0
    api_id_raw = env("TELEGRAM_API_ID")
    if api_id_raw:
        try:
            global_api_id = int(api_id_raw)
        except ValueError as exc:
            raise ValueError("TELEGRAM_API_ID 必须是整数") from exc
    global_api_hash = env("TELEGRAM_API_HASH")

    accounts: list[AccountConfig] = []
    seen: set[str] = set()
    for index, raw_line in enumerate(raw.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        account = parse_account_line(line, index, global_api_id, global_api_hash)
        if account.account_id in seen:
            raise ValueError(f"第 {index} 行使用了重复的账号标签")
        seen.add(account.account_id)
        accounts.append(account)
    if not accounts:
        raise ValueError("TELEGRAM_DAILY_ACCOUNTS 没有有效账号行")
    return accounts


def summarize_actions(bot: BotCheckin) -> str:
    return ", ".join(action.type for action in bot.actions)


def notification_enabled() -> bool:
    value = env("QINGLONG_NOTIFY", "auto").lower() or "auto"
    if value in FALSE_VALUES:
        return False
    if value in TRUE_VALUES:
        return True
    if value != "auto":
        log("QINGLONG_NOTIFY 值无效，按 auto 处理", ICONS["warning"])
    selectors_raw = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selectors_raw is None:
        return True
    selectors = [
        item.lower()
        for item in re.split(r"[,;\s]+", selectors_raw.strip())
        if item
    ]
    if not selectors:
        return False
    if "*" in selectors:
        return True
    return any(
        fnmatch.fnmatch(identity.lower(), selector)
        for selector in selectors
        for identity in NOTIFY_IDENTITIES
    )


def send_notify(title: str, content: str) -> str:
    if not notification_enabled():
        return f"{ICONS['skipped']} 已关闭"
    if dry_run_enabled():
        log(f"断网预演通知汇总：{content}", ICONS["skipped"])
        return f"{ICONS['skipped']} 断网预演：已生成通知汇总，未加载通知组件"
    sender = None
    try:
        from notify import send as sender  # type: ignore
    except Exception:
        roots = [
            env("QINGLONG_NOTIFY_DIR"),
            "/ql/data/scripts",
            "/ql/scripts",
        ]
        for root in filter(None, roots):
            for filename in ("notify.py", "sendNotify.js"):
                path = Path(root) / filename
                if filename.endswith(".py") and path.is_file():
                    spec = importlib.util.spec_from_file_location("qinglong_notify", path)
                    if not spec or not spec.loader:
                        continue
                    try:
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        candidate = getattr(module, "send", None)
                        if callable(candidate):
                            sender = candidate
                            break
                    except Exception:
                        continue
            if callable(sender):
                break
            js_path = Path(root) / "sendNotify.js"
            if js_path.is_file():
                try:
                    import subprocess

                    subprocess.run(
                        ["node", str(js_path), title, content],
                        check=False,
                        timeout=30,
                        capture_output=True,
                        text=True,
                    )
                    return f"{ICONS['success']} 已推送"
                except Exception as error:
                    log(f"sendNotify.js 调用失败：{type(error).__name__}", ICONS["warning"])
                    return f"{ICONS['warning']} 推送失败"
    if not callable(sender):
        log("未找到青龙 notify.py，已跳过任务总结推送", ICONS["warning"])
        return f"{ICONS['warning']} 未找到通知组件"
    try:
        sender(title, content)
        return f"{ICONS['success']} 已推送"
    except Exception as error:
        log(f"通知发送失败：{type(error).__name__}", ICONS["warning"])
        return f"{ICONS['warning']} 推送失败"


def build_proxy_tuple() -> Any:
    if not truthy("TELEGRAM_DAILY_PROXY_ENABLED") and not truthy("PROXY_ENABLED"):
        return None
    host = env("TELEGRAM_DAILY_PROXY_HOST") or env("PROXY_HOST")
    port_raw = env("TELEGRAM_DAILY_PROXY_PORT") or env("PROXY_PORT") or "1080"
    if not host:
        raise ValueError("已启用代理但未设置 TELEGRAM_DAILY_PROXY_HOST / PROXY_HOST")
    try:
        port = int(port_raw)
    except ValueError as exc:
        raise ValueError("代理端口必须是整数") from exc
    username = env("TELEGRAM_DAILY_PROXY_USERNAME") or env("PROXY_USERNAME") or None
    password = env("TELEGRAM_DAILY_PROXY_PASSWORD") or env("PROXY_PASSWORD") or None
    try:
        import socks  # type: ignore
    except ImportError as exc:
        raise RuntimeError("已启用代理但未安装 PySocks，请从 PyPI 安装") from exc
    return (socks.SOCKS5, host, port, True, username or None, password or None)


async def click_latest_button_by_text(client: Any, entity: Any, button_text: str) -> None:
    messages = await client.get_messages(entity, limit=5)
    for message in messages:
        buttons = getattr(message, "buttons", None)
        if not buttons or not any(button.text == button_text for row in buttons for button in row):
            continue
        try:
            await message.click(text=button_text)
            return
        except ValueError:
            continue
    raise RuntimeError("在最近消息中未找到所配置的按钮")


async def execute_bot_action(client: Any, entity: Any, account_id: str, bot_label: str, action: BotAction) -> str:
    if action.type in {"send_command", "send_message"}:
        await client.send_message(entity, action.value)
        return f"{action.type} 已发送"
    if action.type == "click_button":
        if action.wait_seconds > 0:
            log(
                f"{account_id} 等待 {action.wait_seconds}s 后点击 {bot_label} 的指定按钮",
                ICONS["skipped"],
            )
            await asyncio.sleep(action.wait_seconds)
        await click_latest_button_by_text(client, entity, action.value)
        return "已点击指定按钮"
    if action.type == "manual_ui_required":
        raise RuntimeError(
            "manual_ui_required：该 Bot 需要 Telegram 客户端原生界面点击，"
            "青龙 MTProto 任务无法完成，请改用独立桌面自动化"
        )
    raise RuntimeError(f"不支持的动作类型: {action.type}")


async def sleep_jitter(label: str, minimum: int, maximum: int) -> None:
    if minimum < 0 or maximum < 0 or minimum > maximum:
        raise ValueError(f"{label} 延迟窗口无效")
    seconds = random.randint(minimum, maximum)
    if seconds <= 0:
        return
    log(f"{label} 等待 {seconds}s", ICONS["skipped"])
    await asyncio.sleep(seconds)


async def run_account_live(account: AccountConfig, index: int, proxy: Any, timeout: int) -> AccountResult:
    started = time.monotonic()
    stages: list[dict[str, Any]] = []
    bot_ok = 0
    bot_fail = 0
    identity = f"账号 {index}"
    limited = False

    from telethon import TelegramClient
    from telethon.errors import FloodWaitError, SlowModeWaitError
    from telethon.sessions import StringSession

    client = TelegramClient(
        StringSession(account.session),
        account.api_id,
        account.api_hash,
        proxy=proxy,
        connection_retries=3,
        request_retries=2,
        flood_sleep_threshold=0,
        timeout=timeout,
    )
    stage_no = 1
    stage_start = time.monotonic()
    try:
        log(f"[阶段1] 连接并校验会话 · {identity}")
        await client.connect()
        if not await client.is_user_authorized():
            raise RuntimeError("StringSession 未授权或已失效，请在本机重新导出会话后更新环境变量")
        if await client.get_me() is None:
            raise RuntimeError("官方会话未返回本人信息")
        log(f"{identity} 会话已授权", ICONS["success"])
        stages.append(
            {
                "stage": 1,
                "name": "连接会话",
                "status": "success",
                "elapsed": round(time.monotonic() - stage_start, 3),
                "detail": "已授权",
            }
        )

        for bot_index, bot in enumerate(account.bots, start=1):
            stage_no = bot_index + 1
            stage_start = time.monotonic()
            bot_label = f"机器人 {bot_index}"
            action_summary = summarize_actions(bot)
            log(f"[阶段{stage_no}] 处理 {bot_label} · {action_summary}")
            try:
                entity = await client.get_entity(bot.username)
                details: list[str] = []
                for action in bot.actions:
                    details.append(
                        await execute_bot_action(client, entity, identity, bot_label, action)
                    )
                detail = "; ".join(details) or "completed"
                log(f"{bot_label} 完成：{detail}", ICONS["success"])
                bot_ok += 1
                stages.append(
                    {
                        "stage": stage_no,
                        "name": bot_label,
                        "status": "success",
                        "elapsed": round(time.monotonic() - stage_start, 3),
                        "detail": detail,
                    }
                )
            except (FloodWaitError, SlowModeWaitError):
                raise
            except Exception as exc:
                bot_fail += 1
                detail = f"{type(exc).__name__}"
                log(f"{bot_label} 失败：{detail}", ICONS["failure"])
                stages.append(
                    {
                        "stage": stage_no,
                        "name": bot_label,
                        "status": "failure",
                        "elapsed": round(time.monotonic() - stage_start, 3),
                        "detail": detail,
                    }
                )
            if bot_index < len(account.bots):
                await sleep_jitter(
                    "Bot间隔",
                    parse_non_negative_int("TELEGRAM_DAILY_BETWEEN_BOT_MIN_SECONDS", 0),
                    parse_non_negative_int("TELEGRAM_DAILY_BETWEEN_BOT_MAX_SECONDS", 0),
                )
    except (FloodWaitError, SlowModeWaitError) as exc:
        limited = True
        if stage_no > 1:
            bot_fail += 1
        detail = f"触发限流，服务要求等待 {exc.seconds}s；停止本轮后续请求"
        stages.append({"stage": stage_no, "name": "服务限流", "status": "failure",
                       "elapsed": round(time.monotonic() - stage_start, 3), "detail": detail})
        for remaining in range(stage_no + 1, len(account.bots) + 2):
            stages.append({"stage": remaining, "name": f"机器人 {remaining - 1}", "status": "skipped",
                           "elapsed": 0.0, "detail": "服务限流"})
        log(detail, ICONS["failure"])
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass

    ok = not limited and bot_fail == 0 and bot_ok > 0
    message = f"成功 {bot_ok} 个Bot，失败 {bot_fail} 个"
    if limited:
        message += "；服务限流，停止后续请求"
    return AccountResult(
        index=index,
        account_id=identity,
        identity=identity,
        ok=ok,
        message=message,
        stages=stages,
        elapsed=round(time.monotonic() - started, 3),
        bot_ok=bot_ok,
        bot_fail=bot_fail,
        limited=limited,
    )


def run_account_dry(account: AccountConfig, index: int) -> AccountResult:
    started = time.monotonic()
    stages: list[dict[str, Any]] = []
    identity = f"账号 {index}"
    log(f"[阶段1] 校验账号配置 · {identity}")
    if account.api_id <= 0 or not account.api_hash or not account.session:
        raise RuntimeError("账号凭据不完整")
    stages.append(
        {
            "stage": 1,
            "name": "校验配置",
            "status": "success",
            "elapsed": 0.0,
            "detail": f"bots={len(account.bots)}",
        }
    )
    bot_ok = 0
    for bot_index, bot in enumerate(account.bots, start=1):
        stage_no = bot_index + 1
        for action in bot.actions:
            if action.type not in SUPPORTED_ACTIONS:
                raise RuntimeError(f"不支持的动作 {action.type}")
            if action.type == "manual_ui_required":
                raise RuntimeError("存在 manual_ui_required，预演判定为需人工处理的失败配置")
        bot_label = f"机器人 {bot_index}"
        detail = f"预演动作 {summarize_actions(bot)}"
        log(f"[阶段{stage_no}] {bot_label} · {detail}")
        log(f"DRY_RUN_OK {bot_label}", ICONS["success"])
        bot_ok += 1
        stages.append(
            {
                "stage": stage_no,
                "name": bot_label,
                "status": "success",
                "elapsed": 0.0,
                "detail": detail,
            }
        )
    return AccountResult(
        index=index,
        account_id=identity,
        identity=identity,
        ok=True,
        message=f"预演通过，Bot数 {bot_ok}",
        stages=stages,
        elapsed=round(time.monotonic() - started, 3),
        bot_ok=bot_ok,
        bot_fail=0,
    )


def print_banner(mode: str, total: int) -> None:
    _ql_log_print(TASK_NAME, flush=True)
    _ql_log_print("═" * 62, flush=True)
    _ql_log_print(f"🚀 开始时间  {now_text()}", flush=True)
    _ql_log_print(f"运行模式  {mode}", flush=True)
    _ql_log_print(f"账号数量  {total}", flush=True)
    _ql_log_print("═" * 62, flush=True)


def print_account_stats(result: AccountResult) -> None:
    total_stages = len(result.stages)
    success = sum(1 for item in result.stages if item.get("status") == "success")
    failed = sum(1 for item in result.stages if item.get("status") == "failure")
    skipped = sum(1 for item in result.stages if item.get("status") == "skipped")
    already = sum(1 for item in result.stages if item.get("status") == "alreadyComplete")
    if dry_run_enabled():
        log(f"账号统计 {result.identity}：总任务 {total_stages}，预演通过 {success}，"
            f"跳过 {skipped}，失败 {failed}，耗时 {result.elapsed}s")
    else:
        log(f"账号统计 {result.identity}：总任务 {total_stages}，成功 {success}，"
            f"已完成 {already}，跳过 {skipped}，失败 {failed}，耗时 {result.elapsed}s")


def build_notify_body(results: list[AccountResult], final_status: str) -> str:
    success = sum(1 for item in results if item.ok)
    skipped = sum(item.skipped for item in results)
    failed = len(results) - success - skipped
    dry = final_status == "dry-run"
    lines = [
        f"状态：{final_status}",
        f"账号总数：{len(results)}",
        f"成功：{0 if dry else success}",
        f"失败：{failed}",
        f"跳过：{skipped}",
        f"预演通过：{success if dry else 0}",
    ]
    for item in results:
        icon = ICONS["skipped"] if item.skipped else ICONS["success"] if item.ok else ICONS["failure"]
        lines.append(f"{icon} {item.identity}：{item.message}")
    return "\n".join(lines)


def emit_task_summary(payload: dict[str, Any]) -> None:
    _ql_log_print("TASK_SUMMARY=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")), flush=True)


async def async_main() -> int:
    mode = "dry-run" if dry_run_enabled() else "live"
    results: list[AccountResult] = []
    notify_status = f"{ICONS['skipped']} 未发送"
    exit_code = 1
    final_status = "failure"
    started_at = now_text()
    task_started = time.monotonic()

    try:
        accounts = load_accounts()
    except Exception as exc:
        print_banner(mode, 0)
        log(f"配置错误：{exc}", ICONS["failure"])
        footer, _ = random_text(dry_run=True)
        notify_status = send_notify(TASK_NAME, "状态：configuration-error\n错误：配置无效\n" + footer)
        emit_task_summary(
            {
                "task": TASK_NAME,
                "catalogId": CATALOG_ID,
                "status": "configuration_error",
                "mode": mode,
                "accounts": 0,
                "success": 0,
                "failed": 0,
                "taskStatistics": {"total": 0, "success": 0, "failure": 0, "skipped": 0, "dryRunPassed": 0},
                "notify": notify_status,
                "startedAt": started_at,
                "finishedAt": now_text(),
            }
        )
        print(footer, flush=True)
        return 2

    print_banner(mode, len(accounts))
    if dry_run_enabled():
        log("完全断网预演：不导入 Telethon、不连接 Telegram、不发送消息")
    else:
        timeout = parse_non_negative_int("TELEGRAM_DAILY_TIMEOUT", DEFAULT_TIMEOUT) or DEFAULT_TIMEOUT
        try:
            proxy = build_proxy_tuple()
        except Exception as exc:
            log(f"代理配置错误：{exc}", ICONS["failure"])
            footer, _ = random_text(dry_run=True)
            notify_status = send_notify(TASK_NAME, "状态：configuration-error\n错误：代理配置无效\n" + footer)
            emit_task_summary(
                {
                    "task": TASK_NAME,
                    "catalogId": CATALOG_ID,
                    "status": "configuration_error",
                    "mode": mode,
                    "accounts": len(accounts),
                    "success": 0,
                    "failed": len(accounts),
                    "taskStatistics": {"total": 0, "success": 0, "failure": 0, "skipped": 0, "dryRunPassed": 0},
                    "notify": notify_status,
                    "startedAt": started_at,
                    "finishedAt": now_text(),
                }
            )
            print(footer, flush=True)
            return 2
        if proxy:
            log("SOCKS5 代理已启用（不输出主机凭据）")
        await sleep_jitter(
            "初始延迟",
            parse_non_negative_int("TELEGRAM_DAILY_INITIAL_DELAY_MIN_SECONDS", 0),
            parse_non_negative_int("TELEGRAM_DAILY_INITIAL_DELAY_MAX_SECONDS", 0),
        )

    halted = False
    for index, account in enumerate(accounts, start=1):
        _ql_log_account_entry(accounts, index)
        identity = f"账号 {index}"
        log(f"—— {identity}/{len(accounts)} ——")
        if halted:
            stages = [{"stage": stage, "status": "skipped"} for stage in range(1, len(account.bots) + 2)]
            result = AccountResult(index, identity, identity, False, "服务限流，跳过后续请求", stages, 0.0, skipped=True)
            results.append(result)
            log(result.message, ICONS["skipped"])
            print_account_stats(result)
            continue
        try:
            if mode == "dry-run":
                result = run_account_dry(account, index)
            else:
                result = await run_account_live(
                    account,
                    index,
                    proxy,
                    parse_non_negative_int("TELEGRAM_DAILY_TIMEOUT", DEFAULT_TIMEOUT) or DEFAULT_TIMEOUT,
                )
            halted = result.limited
        except Exception as exc:
            result = AccountResult(
                index=index,
                account_id=identity,
                identity=identity,
                ok=False,
                message=f"{type(exc).__name__}",
                stages=[
                    {
                        "stage": 1,
                        "name": "账号执行",
                        "status": "failure",
                        "elapsed": 0.0,
                        "detail": type(exc).__name__,
                    }
                ],
                elapsed=0.0,
                bot_ok=0,
                bot_fail=1,
            )
            log(f"账号失败：{type(exc).__name__}", ICONS["failure"])
        results.append(result)
        print_account_stats(result)
        if not halted and index < len(accounts) and mode == "live":
            await sleep_jitter(
                "账号间隔",
                parse_non_negative_int("TELEGRAM_DAILY_BETWEEN_ACCOUNT_MIN_SECONDS", 0),
                parse_non_negative_int("TELEGRAM_DAILY_BETWEEN_ACCOUNT_MAX_SECONDS", 0),
            )

    success_count = sum(1 for item in results if item.ok)
    skipped_count = sum(item.skipped for item in results)
    failed_count = len(results) - success_count - skipped_count
    if mode == "dry-run" and failed_count == 0:
        final_status = "dry_run"
        exit_code = 0
        status_text = f"{ICONS['success']} 预演通过"
    elif failed_count == 0:
        final_status = "success"
        exit_code = 0
        status_text = f"{ICONS['success']} 全部成功"
    elif success_count == 0:
        final_status = "failure"
        exit_code = 1
        status_text = f"{ICONS['failure']} 全部失败"
    else:
        final_status = "partial_failure"
        exit_code = 1
        status_text = f"{ICONS['warning']} 部分失败"

    notify_map = {
        "dry_run": "dry-run",
        "success": "success",
        "failure": "failure",
        "partial_failure": "partial-failure",
    }
    footer, _ = random_text(dry_run=mode == "dry-run" or halted, timeout=3.0)
    notify_status = send_notify(
        TASK_NAME,
        build_notify_body(results, notify_map.get(final_status, final_status)) + "\n" + footer,
    )

    elapsed = round(time.monotonic() - task_started, 3)
    dry = mode == "dry-run"
    task_stats = {"total": sum(len(item.stages) for item in results),
                  "success": 0 if dry else sum(row.get("status") == "success" for item in results for row in item.stages),
                  "failure": sum(row.get("status") == "failure" for item in results for row in item.stages),
                  "skipped": sum(row.get("status") == "skipped" for item in results for row in item.stages),
                  "dryRunPassed": sum(row.get("status") == "success" for item in results for row in item.stages) if dry else 0}
    _ql_log_print("─" * 62, flush=True)
    log(f"账号统计：成功 {0 if dry else success_count}/{len(results)}，失败 {failed_count}，"
        f"跳过 {skipped_count}，预演通过 {success_count if dry else 0}")
    log(f"任务统计：总数 {task_stats['total']}，成功 {task_stats['success']}，失败 {task_stats['failure']}，"
        f"跳过 {task_stats['skipped']}，预演通过 {task_stats['dryRunPassed']}，总耗时 {elapsed}s")
    _ql_log_print(f"完成时间  {now_text()}", flush=True)
    _ql_log_print(f"最终状态  {status_text}", flush=True)
    _ql_log_print(f"通知状态  {notify_status}", flush=True)
    emit_task_summary(
        {
            "task": TASK_NAME,
            "catalogId": CATALOG_ID,
            "status": final_status,
            "mode": mode,
            "accounts": len(results),
            "success": success_count,
            "failed": failed_count,
            "botSuccess": sum(item.bot_ok for item in results),
            "botFailed": sum(item.bot_fail for item in results),
            "taskStatistics": task_stats,
            "accountStatistics": {"total": len(results), "success": 0 if dry else success_count,
                                  "failure": failed_count, "skipped": skipped_count,
                                  "dryRunPassed": success_count if dry else 0},
            "elapsedSeconds": elapsed,
            "notify": notify_status,
            "startedAt": started_at,
            "finishedAt": now_text(),
        }
    )
    if dry_run_enabled() and exit_code == 0:
        print("DRY_RUN_OK", flush=True)
    print(footer, flush=True)
    return exit_code


def main() -> None:
    try:
        raise SystemExit(asyncio.run(async_main()))
    except KeyboardInterrupt:
        _ql_log_print(f"{ICONS['warning']} 用户中断", flush=True)
        raise SystemExit(130)


if __name__ == "__main__":
    main()
