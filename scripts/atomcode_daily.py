#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: AtomCode 免费套餐领取
# cron: 3 11 * * *
# qinglong-notification-tasks: 查询套餐和额度,领取免费套餐
# 上游：L0NE-6/AtomCode-Daily，MIT License。
# MIT License — L0NE-6/AtomCode-Daily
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
# 来源：atomcode_daily.py、atomcode_auth.py 及 tests/test_atomcode_readback.py。
# 上游输入未附额外版权声明。维护版本继续采用 MIT License。
"""
AtomCode 免费 CodingPlan 自动领取（Python 3.9+，无第三方依赖）。
每天 11:03 运行；--query 仅查询套餐和额度。
ATOMCODE_TOKENS 每个非空行一个账号，推荐：备注|JSON对象
JSON 使用 access_token、refresh_token、expires_at 等字段。
兼容：备注|access_token[|refresh_token[|expires_at[|created_at|expires_in]]]
字段分隔符不得出现在旧格式字段内；JSON 形式可保存任意后续凭据文本。
在本人已登录的官方 AtomCode/AtomGit 客户端本地 auth.json/auth.toml 中
读取 tokens.access_token / refresh_token 与到期字段，在青龙环境变量中填写；
不要发送凭据给他人或粘贴到日志。TOML 读取需 Python 3.11+。
ATOMCODE_AUTH_FILE 可显式读取本人导出的 JSON/TOML 文件，不扫描私人目录。
兼容 ATOMCODE_TOKEN、ATOMCODE_REFRESH_TOKEN、ATOMCODE_EXPIRES_AT。
ATOMCODE_STATE_FILE 显式设置后才以 0600 权限保存续期令牌；未设置不落盘。
--only N 仅处理第 N 个账号，--no-notify / ATOMCODE_NO_NOTIFY=1 关闭通知。
ATOMCODE_DRY_RUN=1 完全断网，不读取本地凭据/状态、不落盘、不发送通知。
QINGLONG_NOTIFY=1 强制启用青龙通知；auto 仅匹配 QINGLONG_NOTIFY_SCRIPTS 列表。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = 'AtomCode 免费套餐领取'
_QL_LOG_MODE_VARS = ('ATOMCODE_DRY_RUN', 'ATOMCODE_TOKENS', 'QINGLONG_NOTIFY')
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


import argparse
import asyncio
import builtins
import fnmatch
import hashlib
import inspect
import json
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BROKER_BASE = os.getenv('ATOMCODE_BROKER_BASE', '').strip().rstrip('/') or 'https://acs.atomgit.com'
API_BASE = os.getenv('ATOMCODE_CODINGPLAN_API_BASE', '').strip().rstrip('/') or 'https://api.gitcode.com/api/v5'
REFRESH_PATH = '/oauth/refresh'
STATUS_PATH = '/coding-plan/status-v2'
CLAIM_PATH = '/coding-plan/claim-v2'
USER_AGENT = 'checkin-daily/1.0'
TIERS = ('Max', 'Pro', 'Lite')
REFRESH_WINDOW_SEC = 3600
STATE_FILE = os.getenv('ATOMCODE_STATE_FILE', '').strip()
DRY_RUN = os.getenv('ATOMCODE_DRY_RUN', '').lower() in ('1', 'true', 'yes', 'on')
TITLE = 'AtomCode 免费套餐领取'
TASK_NAMES = ('查询套餐和额度', '领取免费套餐')
OUTCOMES = ('success', 'already_complete', 'skipped', 'failed')
OUTCOME_LABELS = ('成功', '已完成', '跳过', '失败')
ICONS = dict(zip(OUTCOMES, ('✅', '☑️', '⏭️', '❌')))
SECRET_VALUES = set()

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


class AtomCodeError(Exception):
    pass

def log(message):
    _ql_log_print('[%s] %s' % (time.strftime('%H:%M:%S'), message), flush=True)

def strip_bearer(token):
    text = str(token or "").strip()
    if text.lower().startswith("bearer "):
        text = text[7:].strip()
    if re.search(r'[\x00-\x1f\x7f-\x9f]', text):
        raise AtomCodeError('令牌包含无效字符')
    return text


def parse_timestamp(value):
    if value is None:
        return 0
    if isinstance(value, (int, float)):
        number = float(value)
        if number <= 0:
            return 0
        return int(number * 1000) if number < 100000000000 else int(number)
    text = str(value).strip()
    if not text:
        return 0
    try:
        number = float(text)
        return int(number * 1000) if number < 100000000000 else int(number)
    except Exception:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return int(datetime.strptime(text[:19], fmt).timestamp() * 1000)
        except Exception:
            continue
    return 0


def first_text(record, keys):
    for key in keys:
        value = record.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def normalize_account(record, index):
    if not isinstance(record, dict):
        return None
    tokens = record.get("tokens") if isinstance(record.get("tokens"), dict) else {}
    user = record.get("user") if isinstance(record.get("user"), dict) else {}

    def pick(keys):
        value = first_text(record, keys)
        return value or first_text(tokens, keys)

    access = strip_bearer(
        pick(("accessToken", "access_token", "token"))
    )
    refresh = strip_bearer(
        pick(("refreshToken", "refresh_token"))
    )
    if not access and not refresh:
        return None
    user_id = pick(("userId", "user_id", "uid")) or first_text(user, ("id", "userId"))
    username = pick(("username", "userName")) or first_text(user, ("username", "name"))
    name = first_text(record, ("name", "nickname")) or username or user_id or (
        "账号%d" % index
    )
    expires_at = parse_timestamp(
        pick(("expiresAt", "expires_at"))
    )
    created_at = parse_timestamp(
        pick(("createdAt", "created_at"))
    )
    added_at = parse_timestamp(
        pick(("addedAt", "added_at"))
    )
    try:
        expires_in = int(float(pick(("expiresIn", "expires_in")) or 0))
    except Exception:
        expires_in = 0
    if not expires_at and expires_in > 0:
        basis = created_at or added_at
        if basis:
            expires_at = basis + expires_in * 1000
    key = user_id or username or name
    return {
        "name": name,
        "key": key,
        "user_id": user_id,
        "access_token": access,
        "refresh_token": refresh,
        "expires_at": expires_at,
    }


def plan_expiry(value):
    text = str(value or '').strip()
    try:
        expiry = datetime.fromisoformat(text[:-1] + '+00:00' if text.endswith('Z') else text)
        return expiry if expiry.tzinfo is not None else expiry.replace(tzinfo=timezone(timedelta(hours=8)))
    except ValueError:
        return None


def active_plan(status):
    plan = status.get("codingplan_free") if isinstance(status, dict) else None
    if not isinstance(plan, dict):
        return None
    expiry = plan_expiry(plan.get("expires_at"))
    try:
        remaining = int(plan.get("remaining_days") or 0)
    except Exception:
        remaining = 0
    # 有可解析的到期时间时以它为准；缺失/不可解析时才用 remaining_days。
    # 旧实现只看 expires_at 非空，过期套餐也会被当成有效，永远不会续领。
    active = expiry > datetime.now(timezone.utc) if expiry is not None else remaining > 0
    if not active:
        return None
    return plan_tier(status), expiry, remaining


def plan_tier(status):
    plan = status['codingplan_free']
    for value in (plan.get('plan_name'), plan.get('plan_type'),
                  status.get('plan_type'), status.get('planType')):
        if not isinstance(value, str):
            continue
        matches = [tier for tier in TIERS
                   if re.search(r'(?<![a-z0-9])' + tier.lower() + r'(?![a-z0-9])', value.lower())]
        if len(matches) == 1:
            return matches[0]
        if matches:
            break
    return ''


def quota_summary(status):
    def counter(value):
        if isinstance(value, str):
            digits = value.strip()
            if not digits.isascii() or not digits.isdigit():
                return None
            digits = digits.lstrip("0") or "0"
            if len(digits) > 19:
                return None
            value = int(digits)
        # Keep values within a signed 64-bit counter and reject booleans.
        return value if type(value) is int and 0 <= value <= (1 << 63) - 1 else None

    windows = status.get("rate_limit_windows") if isinstance(status, dict) else None
    if not isinstance(windows, list):
        return ""
    summaries = []
    for item in windows:
        if not isinstance(item, dict):
            continue
        show = item.get("show_enable")
        limit = counter(item.get("call_limit"))
        if (show is not True and counter(show) != 1) or not limit:
            continue
        used = counter(item.get("calls_used"))
        hours = counter(item.get("window_hours"))
        text = "用量未知，上限 %s 次" % limit if used is None else "已用 %s/%s 次" % (used, limit)
        if hours:
            text += "（每 %s 小时滚动）" % hours
        reset_value = item.get("reset_at_display")
        reset_text = reset_value.strip() if isinstance(reset_value, str) else ""
        reset = plan_expiry(reset_text) if 0 < len(reset_text) <= 64 else None
        if reset is not None:
            text += "，%s 重置" % reset.isoformat(timespec='seconds')
        summaries.append(text)
    return "；".join(summaries)


def classify_claim(payload):
    if payload.get("duplicate") is True:
        return "held"
    if payload.get("success") is True:
        return "granted"
    if payload.get("success") is False:
        return "refused"
    raise AtomCodeError('领取回执缺少明确业务结果，停止后续领取')



def load_accounts():
    accounts = []
    auth = os.getenv('ATOMCODE_AUTH_FILE', '').strip()
    if auth and not DRY_RUN:
        try:
            raw = Path(auth).read_text(encoding='utf-8-sig')
            if auth.lower().endswith('.toml'):
                import tomllib
                value = tomllib.loads(raw)
            else:
                value = json.loads(raw)
            if isinstance(value, dict):
                value = value.get('accounts', [value])
            if not isinstance(value, list) or not value:
                raise ValueError()
            for record in value:
                account = normalize_account(record, len(accounts) + 1)
                accounts.append(account or {'invalid': True})
        except Exception:
            accounts.append({'invalid': True})
    for line in os.getenv('ATOMCODE_TOKENS', '').splitlines():
        if not line.strip():
            continue
        try:
            name, credentials = line.strip().split('|', 1)
            if credentials.lstrip().startswith('{'):
                record = json.loads(credentials)
                if not isinstance(record, dict):
                    raise ValueError()
                record['name'] = name
            else:
                parts = credentials.split('|')
                if len(parts) > 5:
                    raise ValueError()
                record = dict(zip(('access_token', 'refresh_token', 'expires_at',
                                   'created_at', 'expires_in'), parts))
                record['name'] = name
            account = normalize_account(record, len(accounts) + 1)
            accounts.append(account or {'invalid': True})
        except Exception:
            accounts.append({'invalid': True})
    if not accounts:
        account = normalize_account({
            'access_token': os.getenv('ATOMCODE_TOKEN', ''),
            'refresh_token': os.getenv('ATOMCODE_REFRESH_TOKEN', ''),
            'expires_at': os.getenv('ATOMCODE_EXPIRES_AT', '')}, 1)
        if account:
            accounts.append(account)
    return accounts


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http_json(method, url, body=None, token=''):
    if DRY_RUN:
        raise AtomCodeError('预演禁止网络请求')
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
        raise AtomCodeError('接口必须为不含凭据的 HTTPS 地址')
    headers = {'Accept': 'application/json', 'User-Agent': USER_AGENT}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    data = None
    if body is not None:
        data = json.dumps(body).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    proxy = os.getenv('ATOMCODE_PROXY', '').strip()
    handlers = [NoRedirect()]
    if proxy:
        handlers.append(urllib.request.ProxyHandler({'http': proxy, 'https': proxy}))
    try:
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.build_opener(*handlers).open(request, timeout=30) as response:
            raw = response.read(1048577)
        if len(raw) > 1048576:
            raise AtomCodeError('响应超过大小限制')
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise AtomCodeError('响应结构不符合契约')
        return value
    except urllib.error.HTTPError as exc:
        # 只保留数字状态码，绝不回显响应正文或请求地址。
        error = AtomCodeError('接口 HTTP %d' % exc.code)
        error.http_status = exc.code
        raise error from None
    except AtomCodeError:
        raise
    except Exception:
        raise AtomCodeError('网络、超时或 JSON 解析失败') from None


def check_business(payload, duplicate=False):
    if (payload.get('success') is False and not duplicate) or payload.get('error'):
        raise AtomCodeError('接口明确返回业务失败')
    if 'code' in payload and (type(payload['code']) not in (str, int)
                              or payload['code'] not in (0, 200, '0', '200')):
        raise AtomCodeError('接口返回非成功业务码')


def show_identity(payload):
    user = payload.get('user')
    records = [user, payload] if isinstance(user, dict) else [payload]
    hidden = SECRET_VALUES.copy()
    for record in records:
        for key, value in record.items():
            field = key.replace('_', '').replace('-', '').lower()
            if isinstance(value, (str, int)) and str(value) and any(
                    part in field for part in ('token', 'secret', 'cookie', 'session',
                                               'phone', 'mobile', 'deviceid', 'signature')):
                hidden.add(str(value))
    keys = ('nickname', 'username', 'userName', 'display_name', 'displayName',
            'user_id', 'userId', 'uid', 'public_uid', 'publicUid')
    for record in records:
        for key in keys + (('id', 'name') if record is user else ()):
            value = record.get(key)
            if type(value) not in (str, int) or not str(value).strip():
                continue
            text = str(value)
            phone = r'(?<!\d)(?:\+?86[ -]?)?1[3-9]\d{9}(?!\d)'
            controls = r'[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]'
            if re.search(phone, text) or re.search(controls, text):
                continue
            if any(secret and secret in text for secret in hidden):
                continue
            log('官方账号身份：' + text)
            return


class AtomCodeClient:
    def __init__(self, account, state):
        self.account = account
        self.state = state
        # 不以用户备注作状态键，避免重名串号和记录明文身份。
        self.key = hashlib.sha256((account.get('refresh_token') or account.get('access_token', '')).encode()).hexdigest()
        saved = state.get('accounts', {}).get(self.key, {})
        self.access_token = saved.get('access_token') or account.get('access_token', '')
        self.refresh_token = saved.get('refresh_token') or account.get('refresh_token', '')
        self.expires_at = saved.get('expires_at') or account.get('expires_at', 0)

    def save_tokens(self):
        if not STATE_FILE:
            log('续期令牌仅保留在本次进程内；未配置状态文件')
            return
        self.state.setdefault('accounts', {})[self.key] = {
            'access_token': self.access_token, 'refresh_token': self.refresh_token,
            'expires_at': self.expires_at}
        path = Path(STATE_FILE)
        tmp = None
        try:
            fd, tmp = tempfile.mkstemp(prefix='.atomcode-', dir=str(path.parent))
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                os.fchmod(handle.fileno(), 0o600)
                json.dump(self.state, handle, ensure_ascii=False)
            os.replace(tmp, path)
        except Exception:
            raise AtomCodeError('令牌续期成功但安全保存失败，请检查状态文件配置') from None
        finally:
            if tmp and os.path.exists(tmp):
                os.unlink(tmp)

    def refresh(self):
        if not self.refresh_token:
            raise AtomCodeError('缺少续期令牌，请重新登录获取凭据')
        payload = http_json('POST', BROKER_BASE + REFRESH_PATH,
                            {'refresh_token': self.refresh_token})
        check_business(payload)
        access = strip_bearer(payload.get('access_token'))
        if not access:
            raise AtomCodeError('续期未返回有效访问令牌')
        self.access_token = access
        self.refresh_token = strip_bearer(payload.get('refresh_token')) or self.refresh_token
        SECRET_VALUES.update((self.access_token, self.refresh_token))
        show_identity(payload)
        try:
            expiry = int(payload.get('expires_in') or 0)
        except (TypeError, ValueError, OverflowError):
            expiry = 0
            log('⚠️ 续期有效期字段无效，已保留服务器签发的令牌')
        self.expires_at = int(time.time() * 1000) + expiry * 1000 if expiry > 0 else 0
        self.save_tokens()
        log('令牌续期成功')

    def request(self, method, path, body=None):
        if self.refresh_token and (not self.access_token or
                (self.expires_at and int(self.expires_at) <= (time.time() + REFRESH_WINDOW_SEC) * 1000)):
            self.refresh()
        if not self.access_token:
            raise AtomCodeError('缺少访问令牌')
        try:
            payload = http_json(method, API_BASE + path, body, self.access_token)
        except AtomCodeError as exc:
            if getattr(exc, 'http_status', None) not in (401, 403) or not self.refresh_token:
                raise
            self.refresh()
            payload = http_json(method, API_BASE + path, body, self.access_token)
        show_identity(payload)
        return payload

    def status(self):
        value = self.request('GET', STATUS_PATH)
        check_business(value)
        if 'codingplan_free' not in value or (value['codingplan_free'] is not None
                and not isinstance(value['codingplan_free'], dict)):
            raise AtomCodeError('套餐状态结构发生变化，无法核验业务成功')
        return value

    def claim(self, tier):
        return self.request('POST', CLAIM_PATH, {'plan_type': tier})


def stage(tasks, number, action):
    title = TASK_NAMES[number - 1]
    started = time.monotonic()
    log('阶段 %d：%s' % (number, title))
    outcome = 'failed'
    detail = '运行异常，详情已隐藏以保护凭据'
    try:
        value, outcome, detail = action()
        return value
    except AtomCodeError as exc:
        detail = str(exc)
        raise
    finally:
        tasks[title] = {'outcome': outcome, 'detail': detail}
        log('%s %s（耗时 %.2f 秒）' % (ICONS[outcome], detail, time.monotonic() - started))


def describe_status(status, plan):
    if plan is None:
        detail = '当前没有有效套餐'
    else:
        tier, expiry, remaining = plan
        detail = ('%s 档套餐有效' % tier) if tier else '套餐有效，未识别档位'
        if remaining > 0:
            detail += '，剩余 %d 天' % remaining
        if expiry is not None:
            detail += '，到期 %s' % expiry.isoformat(timespec='seconds')
    quota = quota_summary(status)
    if quota:
        detail += '；额度' + quota
    return detail


def claim_plan(client):
    for number, tier in enumerate(TIERS, 1):
        started = time.monotonic()
        log('阶段 2.%d：尝试领取 %s 档' % (number, tier))
        try:
            payload = client.claim(tier)
            verdict = classify_claim(payload)
            if verdict != 'refused':
                check_business(payload, duplicate=verdict == 'held')
        except Exception:
            log('❌ %s 档请求或回执核验失败（耗时 %.2f 秒）' % (tier, time.monotonic() - started))
            raise
        if verdict == 'refused':
            log('⚠️ %s 档未获批准（耗时 %.2f 秒）' % (tier, time.monotonic() - started))
            continue
        receipt = '上游确认受理' if verdict == 'granted' else '上游确认已持有'
        log('%s（耗时 %.2f 秒）' % (receipt, time.monotonic() - started))

        readback_started = time.monotonic()
        log('阶段 2.%d：回读套餐状态' % (number + 1))
        try:
            readback = client.status()
        except Exception:
            log('❌ %s 档领取回读未通过（耗时 %.2f 秒）' % (tier, time.monotonic() - readback_started))
            raise AtomCodeError('%s 档%s，但 status-v2 回读失败，结果待确认' % (tier, receipt)) from None
        plan = active_plan(readback)
        if not plan or not plan[0]:
            log('❌ 回读未核验有效档位（耗时 %.2f 秒）' % (time.monotonic() - readback_started))
            raise AtomCodeError('%s 档%s，但回读未确认有效的 Max、Pro 或 Lite 套餐，结果待确认' %
                                (tier, receipt))
        log('✅ 状态回读确认（耗时 %.2f 秒）' % (time.monotonic() - readback_started))
        outcome = 'success' if verdict == 'granted' else 'already_complete'
        return None, outcome, receipt + '，状态回读确认：' + describe_status(readback, plan)
    raise AtomCodeError('三档免费套餐均未领取')


def run_account(client, tasks, query_only):
    def query():
        status = client.status()
        plan = active_plan(status)
        return plan, 'success', describe_status(status, plan)

    plan = stage(tasks, 1, query)

    def claim():
        if plan is not None:
            return None, 'already_complete', '已有有效套餐，无需领取'
        if query_only:
            return None, 'skipped', '只查询模式，未执行领取'
        return claim_plan(client)

    stage(tasks, 2, claim)


def notify_enabled(disabled):
    switch = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    if disabled or switch in ('0', 'false', 'no', 'off'):
        return '已关闭'
    if switch in ('1', 'true', 'yes', 'on'):
        return ''
    selectors = re.split(r'[,;\s]+', os.getenv('QINGLONG_NOTIFY_SCRIPTS', '').strip())
    filename = Path(__file__).name
    names = ['e10a36a978f215b9', 'atomcode_daily.py', filename,
             'scripts/atomcode_daily.py', 'scripts/' + filename]
    path = Path(os.path.abspath(__file__))
    for root in ('/ql/data/scripts', '/ql/scripts'):
        try:
            names.append(str(path.relative_to(root)))
        except ValueError:
            pass
    if not any(fnmatch.fnmatch(name, pattern) for name in names for pattern in selectors if pattern):
        return '未选中'
    return ''


class QuietNotificationStream:
    def __init__(self, stream, worker):
        self.stream = stream
        self.worker = worker

    def write(self, data):
        if threading.current_thread() is self.worker:
            return len(data)
        return self.stream.write(data)

    def writelines(self, lines):
        if threading.current_thread() is not self.worker:
            self.stream.writelines(lines)

    def __getattr__(self, name):
        value = getattr(self.stream, name)
        return QuietNotificationStream(value, self.worker) if name == 'buffer' else value


def notify_injected(sender, body):
    result = queue.Queue(maxsize=1)
    stdout, stderr = sys.stdout, sys.stderr

    def send():
        async def wait_for_delivery(awaitable):
            return await awaitable

        delivered = False
        try:
            payload = {'title': TITLE, 'content': body}
            try:
                signature = inspect.signature(sender)
            except (TypeError, ValueError):
                response = sender(payload)
            else:
                try:
                    signature.bind(payload)
                except TypeError:
                    response = sender(TITLE, body)
                else:
                    response = sender(payload)
            if inspect.isawaitable(response):
                response = asyncio.run(wait_for_delivery(response))
            delivered = response is not False and not (
                isinstance(response, dict) and (response.get('success') is False or response.get('error')
                                                or str(response.get('code', ''))[:1] in ('4', '5')))
        except BaseException:
            pass
        finally:
            sys.stdout, sys.stderr = stdout, stderr
            result.put(delivered)

    # 只过滤通知线程的输出，即使通知超时，主线程仍能输出业务汇总。
    worker = threading.Thread(target=send, daemon=True)
    sys.stdout = QuietNotificationStream(stdout, worker)
    sys.stderr = QuietNotificationStream(stderr, worker)
    try:
        worker.start()
    except RuntimeError:
        sys.stdout, sys.stderr = stdout, stderr
        raise
    return result.get(timeout=30)


def notify_summary(body, disabled):
    if DRY_RUN:
        return '预演禁止外发，已生成脱敏通知摘要'
    gate = notify_enabled(disabled)
    if gate:
        return gate
    failure = '不可用或发送失败（保留业务退出码）'
    qlapi = globals().get('QLAPI', getattr(builtins, 'QLAPI', None))
    sender = getattr(qlapi, 'systemNotify', None)
    if callable(sender):
        return '已发送' if notify_injected(sender, body) else failure

    # 仅在没有可调用的系统通知时查找兼容模块。一旦调用发送，即使失败也不重发。
    folders = [os.getenv('QINGLONG_NOTIFY_DIR', ''), str(Path(__file__).absolute().parent),
               '/ql/data/scripts', '/ql/scripts']
    notify_env = {key: value for key, value in os.environ.items() if not key.startswith('ATOMCODE_')}
    bridge = """
import asyncio, builtins, importlib, importlib.util, inspect, json, pathlib, sys
folders = json.loads(sys.argv[2])

def discover():
    send = getattr(getattr(builtins, 'QLAPI', None), 'systemNotify', None)
    if callable(send):
        return system_sender(send)
    for name in ('qinglong', 'QLAPI', 'qlapi'):
        try:
            module = importlib.import_module(name)
            send = getattr(getattr(module, 'QLAPI', module), 'systemNotify', None)
            if callable(send):
                return system_sender(send)
        except Exception:
            pass
    try:
        send = getattr(importlib.import_module('notify'), 'send', None)
        if callable(send):
            return send
    except Exception:
        pass
    for folder in filter(None, folders):
        path = pathlib.Path(folder) / 'notify.py'
        if path.is_file():
            try:
                sys.path.insert(0, str(path.parent))
                spec = importlib.util.spec_from_file_location('atomcode_ql_notify', path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                send = getattr(module, 'send', None)
                if callable(send):
                    return send
            except Exception:
                pass
    return None

def system_sender(sender):
    def send(title, body):
        payload = {'title': title, 'content': body}
        try:
            signature = inspect.signature(sender)
        except (TypeError, ValueError):
            return sender(payload)
        try:
            signature.bind(payload)
        except TypeError:
            return sender(title, body)
        return sender(payload)
    return send

async def wait_for_delivery(awaitable):
    return await awaitable

sender = discover()
if sender is None:
    sys.exit(2)
try:
    response = sender(sys.argv[1], sys.stdin.buffer.read().decode('utf-8'))
    if inspect.isawaitable(response):
        response = asyncio.run(wait_for_delivery(response))
except BaseException:
    sys.exit(1)
failed = response is False or (isinstance(response, dict) and
                               (response.get('success') is False or response.get('error') or
                                str(response.get('code', ''))[:1] in ('4', '5')))
sys.exit(1 if failed else 0)
"""
    options = {'input': body.encode('utf-8'), 'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL,
               'timeout': 30, 'env': notify_env}
    result = subprocess.run([sys.executable, '-c', bridge, TITLE, json.dumps(folders)], **options)
    if result.returncode == 0:
        return '已发送'
    if result.returncode != 2:
        return failure
    for folder in folders:
        if not folder:
            continue
        path = Path(folder).absolute() / 'sendNotify.js'
        if path.is_file():
            js = ("const send=require(process.argv[1]).sendNotify;"
                  "if(typeof send!=='function')process.exit(2);"
                  "Promise.resolve(send(process.argv[2],require('fs').readFileSync(0,'utf8')))"
                  ".then(value=>{if(value===false)process.exitCode=1;}).catch(()=>process.exitCode=1)")
            result = subprocess.run(['node', '-e', js, str(path), TITLE], **options)
            if result.returncode != 2:
                return '已发送' if result.returncode == 0 else failure
    return failure


def counts(outcomes):
    result = dict.fromkeys(OUTCOMES, 0)
    for outcome in outcomes:
        result[outcome] += 1
    return result


def format_counts(result):
    return '，'.join('%s %d' % (label, result[key]) for key, label in zip(OUTCOMES, OUTCOME_LABELS))


def reject_account():
    raise AtomCodeError('账号格式错误或凭据文件无法解析')


def register_secrets(records):
    for record in records:
        if isinstance(record, dict):
            for field in ('access_token', 'refresh_token'):
                token = record.get(field)
                if isinstance(token, str) and token:
                    SECRET_VALUES.add(token)


def main():
    SECRET_VALUES.clear()
    started = time.monotonic()
    log('========== %s ==========' % TITLE)
    log('🚀 开始时间：' + datetime.now().isoformat(timespec='seconds'))
    log('运行模式：' + ('断网预演' if DRY_RUN else '正式运行'))
    results = []
    config_error = ''
    no_notify = os.getenv('ATOMCODE_NO_NOTIFY', '').strip() == '1' or '--no-notify' in sys.argv
    try:
        # 不使用 argparse 默认错误退出，配置错误也进入统一汇总和通知。
        class Parser(argparse.ArgumentParser):
            def error(self, message):
                raise AtomCodeError('命令参数无效；支持 --query、--only 正整数、--no-notify')
        parser = Parser(add_help=False)
        parser.add_argument('--query', action='store_true')
        parser.add_argument('--only', type=int)
        parser.add_argument('--no-notify', action='store_true')
        args = parser.parse_args()
        accounts = load_accounts()
        register_secrets(accounts)
        if not accounts:
            raise AtomCodeError('未配置 ATOMCODE_TOKENS 或兼容凭据输入')
        if args.only is not None and not 1 <= args.only <= len(accounts):
            raise AtomCodeError('--only 未匹配有效账号序号')
        selected = [(i, a) for i, a in enumerate(accounts, 1) if args.only is None or i == args.only]
        log('账号数量：%d' % len(selected))
        if args.query:
            log('任务动作：仅查询')
        state = {'accounts': {}}
        if STATE_FILE and not DRY_RUN and Path(STATE_FILE).exists():
            try:
                state = json.loads(Path(STATE_FILE).read_text(encoding='utf-8'))
                if not isinstance(state, dict) or not isinstance(state.get('accounts'), dict):
                    raise ValueError()
            except Exception:
                raise AtomCodeError('状态文件无效，停止运行以免覆盖凭据') from None
            register_secrets(state['accounts'].values())
        for i, account in selected:
            account_start = time.monotonic()
            tasks = {}
            log('----- 账号 %d -----' % i)
            try:
                if account.get('invalid'):
                    stage(tasks, 1, reject_account)
                elif DRY_RUN:
                    stage(tasks, 1, lambda: (None, 'skipped', 'DRY_RUN_OK：凭据格式通过；不请求、不续期、不落盘'))
                    stage(tasks, 2, lambda: (None, 'skipped', '断网预演，未执行领取'))
                else:
                    run_account(AtomCodeClient(account, state), tasks, args.query)
            except Exception:
                if TASK_NAMES[0] not in tasks:
                    stage(tasks, 1, lambda: (None, 'failed', '无法初始化账号，敏感详情已隐藏'))
                if TASK_NAMES[1] not in tasks:
                    stage(tasks, 2, lambda: (None, 'skipped', '前置校验失败，未执行领取'))
            stats = counts(task['outcome'] for task in tasks.values())
            stats['total'] = len(tasks)
            ok = not stats['failed']
            result = {'account': i, 'ok': ok, 'tasks': stats,
                      'elapsed': round(time.monotonic() - account_start, 2), 'task_results': tasks}
            results.append(result)
            outcome = ('预演通过' if DRY_RUN else '成功') if ok else '失败'
            log('账号 %d：%s；总任务 %d，%s；耗时 %.2f 秒' %
                (i, outcome, stats['total'], format_counts(stats), result['elapsed']))
    except AtomCodeError as exc:
        config_error = str(exc)
    except Exception:
        config_error = '配置解析失败（敏感详情已隐藏）'
    if config_error:
        log('本次已处理账号数量：%d；配置错误：%s' % (len(results), config_error))
    passed = sum(r['ok'] for r in results)
    failed = len(results) - passed
    succeeded = 0 if DRY_RUN else passed
    exit_code = 1 if config_error or failed or not results else 0
    status = 'dry-run' if DRY_RUN else 'success'
    if config_error:
        status = 'configuration-error'
    elif failed:
        status = 'partial-failure' if passed else 'failure'
    task_details = {name: counts(r['task_results'][name]['outcome'] for r in results) for name in TASK_NAMES}
    totals = {key: sum(result[key] for result in task_details.values()) for key in OUTCOMES}
    totals['total'] = sum(totals.values())
    lines = ['账号总数 %d，成功 %d，失败 %d；状态 %s' % (len(results), succeeded, failed, status)]
    if DRY_RUN:
        lines.append('预演配置通过 %d 个账号' % passed)
    if config_error:
        lines.append('配置错误：' + config_error)
    for name, counters in task_details.items():
        lines.append('%s：%s' % (name, format_counts(counters)))
        for result in results:
            task = result['task_results'][name]
            lines.append('  账号 %d %s %s' % (result['account'], ICONS[task['outcome']], task['detail']))
    body = '\n'.join(lines)
    log('------------------------------')
    for line in lines:
        log(line)
    _ql_run_footer, _ = random_text(dry_run=DRY_RUN, timeout=3.0)
    try:
        notification = notify_summary((body + "\n" + _ql_run_footer), no_notify)
    except Exception:
        notification = '不可用或发送失败（保留业务退出码）'
    log('子任务统计：' + json.dumps(totals, ensure_ascii=False))
    log('通知状态：' + notification)
    finish = datetime.now().isoformat(timespec='seconds')
    log('完成时间：%s；总耗时 %.2f 秒；最终状态：%s' % (finish, time.monotonic() - started, status))
    _ql_log_print('TASK_SUMMARY=' + json.dumps({'applicationKey': 'atomcode', 'status': status,
        'accounts': len(results), 'success': succeeded, 'failed': failed,
        'configurationError': bool(config_error), 'dryRun': DRY_RUN, 'dryRunPassed': passed if DRY_RUN else 0,
        'tasks': totals, 'task_details': task_details,
        'results': results, 'notification': notification, 'finishTime': finish,
        'exitCode': exit_code}, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
