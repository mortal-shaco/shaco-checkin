#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: LobsterAI 每日签到
# cron: 27 0 * * *
# 来源：L0NE-6/LobsterAI-AutoCheckin / lobsterai_checkin.py，许可证：MIT。
# 上游提供的三个输入文件未包含额外版权声明；保留来源归属。
"""LobsterAI 独立每日签到（Python 标准库，无需桌面客户端或仓库）。

LOBSTERAI_TOKEN：每个非空行一个账号，uid:AT:RT、uid:AT 或纯 AT。
在官方门户 https://lobsterai.youdao.com/portal#/login 登录，开发者工具
Network 中复制 Authorization 的 Bearer 后的 accessToken；refreshToken
可从本人登录响应或 Application 的本地存储获取，UID 从本人账号资料获取。
RT 可不填；过期时需手动更新。不得分享凭据。也可 --auths 显式指定自己的
JSON 目录（lobsterai-*.json，auth.accessToken/refreshToken 与 account.uid）。
--only UID 筛选账号，--version 数字版本覆盖自动版本，--base 仅允许 HTTPS。
默认每天 9 点；AT 七天内到期时自动续期，私密缓存采用 0600 原子保存。
LOBSTERAI_REFRESH_STORE 可指定缓存文件，默认脚本目录 lb_refresh_tokens.json。
LOBSTERAI_DRY_RUN=1 完全离线：仅检查配置并模拟流程，不读写续期缓存，不发通知。
QINGLONG_NOTIFY=0 禁用通知；QINGLONG_NOTIFY_DIR 指定青龙通知模块目录。
PUSHPLUS_TOKEN 保留可选微信推送；同样服从全局通知开关。

MIT License
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:
The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.
THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import argparse
import base64
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid


_QL_LOG_TITLE = 'LobsterAI 每日签到'
_QL_LOG_MODE_VARS = ('LOBSTERAI_DRY_RUN',)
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



BASE = 'https://lobsterai-server.youdao.com'
UPDATE = 'https://api-overmind.youdao.com/openapi/get/luna/hardware/lobsterai/prod/update'
DEFAULT_VERSION = '2026.9.4'
TITLE = 'LobsterAI 每日签到'
DISABLED = {'0', 'false', 'no', 'off'}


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


def log(message):
    _ql_log_print('[%s] %s' % (time.strftime('%H:%M:%S'), message), flush=True)


def stage(number, name, fn):
    start = time.monotonic()
    log('阶段 %d：%s' % (number, name))
    try:
        value = fn()
        log('阶段 %d 完成，耗时 %.2f 秒' % (number, time.monotonic() - start))
        return value
    except Exception:
        log('阶段 %d 失败，耗时 %.2f 秒' % (number, time.monotonic() - start))
        raise


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise TaskError('接口重定向被拒绝，避免凭据泄漏')


def http(url, body=None, token='', version=DEFAULT_VERSION, timeout=30):
    headers = {'Accept': 'application/json', 'User-Agent': 'LobsterAI/' + version}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if body is not None:
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers=headers)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=timeout) as response:
            data = response.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            raise TaskError('响应过大')
        doc = json.loads(data)
        if not isinstance(doc, dict):
            raise TaskError('响应结构异常')
        return doc
    except TaskError:
        raise
    except urllib.error.HTTPError as exc:
        raise TaskError('HTTP 请求失败（状态 %d）' % exc.code) from None
    except Exception:
        raise TaskError('网络、超时或响应解析失败') from None


def api(base, path, token, version, body=None):
    doc = http(base + path, body, token, version)
    if type(doc.get('code')) is not int or doc['code'] != 0:
        raise TaskError('业务接口未明确返回成功码 0')
    data = doc.get('data')
    if not isinstance(data, dict):
        raise TaskError('业务数据结构异常')
    return data


def jwt(token):
    try:
        payload = token.split('.')[1]
        data = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def parse_line(line):
    uid, delimiter, rest = line.partition(':')
    if delimiter:
        at, _, rt = rest.partition(':')
    else:
        at, rt, uid = line, '', ''
    at, rt = at.strip(), rt.strip()
    return {'uid': uid.strip() or str(jwt(at).get('sub', '')), 'token': at, 'rt': rt}


def accounts(args):
    raw = os.environ.get('LOBSTERAI_TOKEN', '').strip()
    if raw:
        rows = [parse_line(line.strip()) for line in raw.splitlines() if line.strip()]
    elif args.auths:
        rows = []
        for path in sorted(Path(args.auths).glob('lobsterai-*.json')):
            try:
                doc = json.loads(path.read_text(encoding='utf-8'))
                auth = doc.get('auth') or doc
                account = doc.get('account') or {}
                at = auth.get('accessToken') or auth.get('access_token') or ''
                rows.append({'token': at, 'rt': auth.get('refreshToken') or auth.get('refresh_token') or '',
                             'uid': str(account.get('uid') or auth.get('uid') or jwt(at).get('sub', ''))})
            except Exception:
                rows.append({'uid': '', 'token': '', 'rt': ''})
    else:
        rows = []
    return [row for row in rows if not args.only or row['uid'] == args.only]


def save_store(path, store):
    fd, temporary = tempfile.mkstemp(prefix='.lb-refresh-', dir=str(path.parent))
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(store, stream, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def refresh(acc, base, version, path):
    store = {}
    if path.exists():
        try:
            if path.is_symlink() or path.stat().st_mode & 0o077:
                raise TaskError('续期缓存权限不安全，请设置为 0600')
            store = json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(store, dict):
                raise ValueError()
        except TaskError:
            raise
        except Exception:
            raise TaskError('续期缓存无法读取，请安全检查文件') from None
    # 没有 UID 时不共用缓存，避免多个纯 AT 账号串号。
    cached = store.get(acc['uid'], {}) if acc['uid'] else {}
    if cached:
        cached_at = cached.get('access_token', '')
        if jwt(cached_at).get('sub') and str(jwt(cached_at)['sub']) != acc['uid']:
            raise TaskError('续期缓存账号不匹配')
        acc['token'] = cached_at or acc['token']
        acc['rt'] = cached.get('refresh_token') or acc['rt']
    try:
        exp = float(jwt(acc['token']).get('exp', 0))
    except (ValueError, TypeError):
        exp = 0
    if exp > time.time() + 7 * 86400:
        log('⏭️ AT 有效期充足，无需续期')
        return
    if not acc['rt']:
        if exp and exp <= time.time():
            raise TaskError('AT 已过期且未配置 RT，请重新登录更新凭据')
        log('⏭️ 未配置 RT，使用 AT 由业务接口核验')
        return
    if not acc['uid']:
        raise TaskError('自动续期需提供 UID，以安全保存轮换凭据')
    stamp = str(int(time.time() * 1000))
    data = api(base, '/api/auth/refresh', '', version, {
        'refreshToken': acc['rt'], 'firstKeyfrom': stamp, 'latestKeyfrom': stamp,
        'version': '0.1.0', 'uuid': str(uuid.uuid4())})
    at = data.get('accessToken')
    rt = data.get('refreshToken') or acc['rt']
    if not isinstance(at, str) or not at or not isinstance(rt, str):
        raise TaskError('续期响应缺少有效凭据')
    if jwt(at).get('sub') and str(jwt(at)['sub']) != acc['uid']:
        raise TaskError('续期响应账号不匹配')
    store[acc['uid']] = {'access_token': at, 'refresh_token': rt, 'updated': time.strftime('%Y-%m-%d %H:%M')}
    try:
        save_store(path, store)
    except Exception:
        raise TaskError('续期成功但私密缓存保存失败，请重新获取凭据') from None
    acc.update(token=at, rt=rt)
    log('✅ 续期成功，凭据已私密保存')


def identity(data):
    # 只读取明确的非敏感身份字段，不打印本地凭据或原始响应。
    user = data.get('user') or data.get('account') or {}
    if isinstance(user, dict):
        for key in ('nickname', 'username', 'displayName', 'uid'):
            if isinstance(user.get(key), (str, int)) and str(user[key]):
                value = str(user[key])
                if re.fullmatch(r'\+?\d[\d -]{9,14}', value) and key != 'uid':
                    continue
                log('官方账号身份：' + value.replace('\n', ' ').replace('\r', ' '))


def credits(data):
    for key in ('creditsGranted', 'rewardCredits', 'credits', 'grantedCredits', 'creditAmount'):
        try:
            val = float(data.get(key))
            if math.isfinite(val) and val > 0:
                return val
        except (TypeError, ValueError):
            pass
    return credits(data['result']) if isinstance(data.get('result'), dict) else 0


def checkin(acc, base, version):
    slot = stage(2, '查询签到活动', lambda: api(base,
        '/api/client-activities/slot?' + urllib.parse.urlencode({'placement': 'desktop_sidebar',
        'clientVersion': version, 'containerApiVersion': 2, 'platform': 'win32'}), acc['token'], version))
    identity(slot)
    activity = slot.get('activity')
    if slot.get('slotState') != 'available' or not isinstance(activity, dict):
        raise TaskError('签到活动未投放，无法核验签到成功；可用 --version 指定官方版本')
    code = activity.get('activityCode')
    rev = activity.get('configRevision')
    if not isinstance(code, str) or not code or type(rev) is not int:
        raise TaskError('活动配置字段异常')
    prefix = '/api/client-activities/' + urllib.parse.quote(code, safe='')
    def context():
        return api(base, prefix + '/context?configRevision=%d' % rev, acc['token'], version)
    ctx = stage(3, '查询今日状态', context)
    identity(ctx)
    if type(ctx.get('configRevision')) is int:
        rev = ctx['configRevision']
    state = ctx.get('state') or {}
    if state.get('claimedToday') is True:
        log('☑️ 今天已签到（官方状态已核验）')
        return 'already', 0
    actions = ctx.get('actions') or []
    if not isinstance(actions, list) or 'check_in' not in [a.lower().strip() for a in actions if isinstance(a, str)]:
        raise TaskError('未提供签到动作，不能视为已签到')
    before = state.get('claimedDays', 0)
    response = stage(4, '提交幂等签到', lambda: api(base, prefix + '/actions/check_in', acc['token'], version,
        {'configRevision': rev, 'idempotencyKey': str(uuid.uuid4()), 'payload': {}}))
    after = stage(5, '复核签到结果', context)
    identity(after)
    new = after.get('state') or {}
    changed = (type(new.get('claimedDays')) is int and type(before) is int and new['claimedDays'] > before)
    if new.get('claimedToday') is not True and not changed:
        raise TaskError('未核验到今日领取或领取天数变化，不计成功')
    granted = credits(response)
    log('✅ 签到成功，积分 +%g' % granted)
    for key, label in (('streakDays', '连续签到天数'), ('streak', '连登天数'), ('claimedDays', '已领取天数'), ('totalDays', '活动总天数')):
        if type(new.get(key, state.get(key))) is int:
            log('%s：%d' % (label, new.get(key, state.get(key))))
    total = new.get('totalDays', state.get('totalDays'))
    days = new.get('claimedDays')
    if type(total) is int and type(days) is int and total > days:
        log('剩余领取天数：%d' % (total - days))
    return 'ok', granted


def notify(body, dry):
    if os.environ.get('QINGLONG_NOTIFY', '1').lower() in DISABLED:
        return '已禁用'
    if dry:
        log('⏭️ 离线预演通知摘要已生成，未调用通知模块或推送接口')
        return '离线预演跳过发送'
    delivered = False
    paths = []
    if os.environ.get('QINGLONG_NOTIFY_DIR'):
        paths.append(Path(os.environ['QINGLONG_NOTIFY_DIR']) / 'notify.py')
    paths.extend([Path(__file__).resolve().parent / 'notify.py', Path('/ql/data/scripts/notify.py'), Path('/ql/scripts/notify.py')])
    # 独立子进程隔离通知日志，避免模块意外输出凭据，并限制等待时长。
    code = "import importlib.util,json,sys; p=json.load(sys.stdin); s=importlib.util.spec_from_file_location('notify',p['path']); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); m.send(p['title'],p['body'])"
    for path in paths:
        if path.is_file():
            try:
                result = subprocess.run([sys.executable, '-c', code], input=json.dumps({'path': str(path), 'title': TITLE, 'body': body}), text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
                delivered = result.returncode == 0
            except Exception:
                pass
            if delivered:
                break
    if not delivered:
        # 支持导入路径中的 notify.send。
        try:
            result = subprocess.run([sys.executable, '-c', "import notify,sys; notify.send(sys.argv[1],sys.stdin.read())", TITLE], input=body, text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            delivered = result.returncode == 0
        except Exception:
            pass
    push = os.environ.get('PUSHPLUS_TOKEN', '').strip()
    if push:
        try:
            response = http('https://www.pushplus.plus/send', {'token': push, 'title': TITLE, 'content': body, 'template': 'txt'}, timeout=20)
            log('PushPlus：' + ('✅ 推送成功' if response.get('code') == 200 else '⚠️ 推送失败'))
        except Exception:
            log('⚠️ PushPlus 推送失败')
    return '青龙通知成功' if delivered else '青龙通知不可用或失败，保留业务退出码'


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise TaskError('命令行参数错误，请使用 --help 查看用法')


def main():
    started = time.monotonic()
    dry = os.environ.get('LOBSTERAI_DRY_RUN', '0').lower() in {'1', 'true', 'yes', 'on'}
    log('========== 🦞 %s ==========' % TITLE)
    log('开始时间：' + time.strftime('%Y-%m-%d %H:%M:%S'))
    log('模式：' + ('离线预演' if dry else '正式签到'))
    results, rows, config_error = [], [], ''
    parser = Parser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--auths', default='', help='可选本人凭据目录，不依赖其他仓库')
    parser.add_argument('--base', default=BASE, help='HTTPS 上游地址')
    parser.add_argument('--version', default='', help='数字客户端版本')
    parser.add_argument('--only', default='', help='只运行指定 UID')
    try:
        args = parser.parse_args()
        parsed = urllib.parse.urlsplit(args.base)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise TaskError('上游地址必须为无凭据的 HTTPS 地址')
        args.base = args.base.rstrip('/')
        if args.version and not re.fullmatch(r'\d+(?:\.\d+)*', args.version):
            raise TaskError('版本参数格式错误')
        rows = accounts(args)
        if not rows:
            raise TaskError('未找到账号，请设置 LOBSTERAI_TOKEN，每行 uid:AT:RT 或 AT')
        log('账号数：%d' % len(rows))
        version = args.version or DEFAULT_VERSION
        if not args.version and not dry:
            try:
                doc = http(UPDATE, timeout=8)
                value = doc['data']['value']['version']
                if not isinstance(value, str) or not re.fullmatch(r'\d+(?:\.\d+)*', value):
                    raise ValueError()
                version = value
                log('✅ 自动获取官方客户端版本：' + version)
            except Exception:
                log('⚠️ 官方版本查询失败，使用兜底版本：' + version)
        path = Path(os.environ.get('LOBSTERAI_REFRESH_STORE', str(Path(__file__).resolve().parent / 'lb_refresh_tokens.json')))
        for idx, acc in enumerate(rows, 1):
            t = time.monotonic()
            log('----- 账号 %d -----' % idx)
            status, granted = 'error', 0
            try:
                if not acc['token'] or any(c in acc['token'] + acc['rt'] for c in '\r\n@&'):
                    raise TaskError('账号凭据为空或包含不支持的分隔符')
                if dry:
                    stage(1, '检查凭据配置', lambda: None)
                    for number, name in enumerate(('查询活动', '查询今日状态', '提交签到', '复核结果'), 2):
                        stage(number, name + '（仅模拟，不请求）', lambda: None)
                    log('✅ DRY_RUN_OK：离线流程完成，不代表真实业务成功')
                    status = 'dry-run'
                else:
                    stage(1, '检查与续期凭据', lambda: refresh(acc, args.base, version, path))
                    status, granted = checkin(acc, args.base, version)
            except TaskError as exc:
                log('❌ ' + str(exc))
            except Exception:
                log('❌ 数据结构、配置或执行异常（已隐藏原始内容）')
            result = {'idx': idx, 'status': status, 'granted': granted, 'elapsed': round(time.monotonic() - t, 2)}
            results.append(result)
            log('账号统计：总任务 1，成功 %d，已完成 %d，跳过 %d，失败 %d，耗时 %.2f 秒' %
                (status == 'ok', status == 'already', status == 'dry-run', status == 'error', result['elapsed']))
    except TaskError as exc:
        config_error = str(exc)
        log('账号数：%d' % len(rows))
        log('❌ 配置错误：' + config_error)
    except Exception:
        config_error = '配置读取失败（已隐藏原始内容）'
        log('账号数：%d' % len(rows))
        log('❌ ' + config_error)
    counts = {state: sum(result['status'] == state for result in results)
              for state in ('ok', 'already', 'dry-run', 'error')}
    failed = counts['error']
    task_statistics = {'total': len(results), 'success': counts['ok'], 'alreadyComplete': counts['already'],
                       'skipped': counts['dry-run'], 'failed': failed}
    account_statistics = {'total': len(rows), 'success': counts['ok'], 'alreadyComplete': counts['already'],
                          'dryRunPassed': counts['dry-run'], 'failed': failed}
    success = sum(r['status'] in {'ok', 'already', 'dry-run'} for r in results)
    exit_code = 1 if config_error or failed else 0
    final = 'configuration-error' if config_error else ('partial-failure' if failed and success else 'failure' if failed else 'dry-run' if dry else 'success')
    body = '%s\n状态：%s\n账号总数 %d，成功数 %d，失败数 %d\n已签到 %d，预演 %d，积分 %g' % (
        TITLE, final, len(rows), counts['ok'], failed, counts['already'], counts['dry-run'], sum(r['granted'] for r in results))
    if config_error:
        body += '\n配置错误：' + config_error
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    notification = notify((body + "\n" + _ql_run_footer), dry)
    log('----------------------------------------')
    log(body.replace('\n', ' | '))
    log('子任务统计：总数 {total}，成功 {success}，已完成 {alreadyComplete}，跳过 {skipped}，失败 {failed}'.format(**task_statistics))
    log('通知状态：' + notification)
    log('完成时间：' + time.strftime('%Y-%m-%d %H:%M:%S'))
    log('总耗时：%.2f 秒，最终状态：%s' % (time.monotonic() - started, final))
    _ql_log_print('TASK_SUMMARY=' + json.dumps({'task': TITLE, 'mode': 'dry-run' if dry else 'live', 'status': final,
        'accounts': len(rows), 'success': success, 'failed': failed, 'configurationError': bool(config_error),
        'accountStatistics': account_statistics, 'taskStatistics': task_statistics,
        'results': results, 'notification': notification, 'exitCode': exit_code}, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
