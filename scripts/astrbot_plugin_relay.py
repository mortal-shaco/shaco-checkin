#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 中转站每日签到
# cron: 39 9 * * *
# qinglong-notification-tasks: 账号验证与余额查询,每日签到
# Upstream: WFCrush/astrbot_plugin_relay_checkin, main.py, v2.0.0
# Upstream: sstxww/relay-checkin, relay_checkin.py and tests/test_relay_checkin.py
# https://github.com/sstxww/relay-checkin
# License: MIT (upstream attribution retained).
"""独立维护版。RELAY_ACCOUNTS 每个非空行一个 JSON 对象：
{"url":"https://站点域名","mode":"token","token":"访问令牌占位符","uid":"本站用户ID"}
也支持 mode=cookie（cookie 字段）及 mode=password（username/password 字段）。
令牌从本站个人设置→安全设置获取系统访问令牌，不是 sk- API 密钥；
uid 从同一站个人资料查看。Cookie 在浏览器登录并自行完成人机校验后，
从本站请求头复制完整 Cookie。密码为本站登录密码，不支持绕过验证码。
JSON 字符串中的分隔符原样保留。可选 name、enabled、sched；禁止存入公开仓库。
兼容上游旧行式：名称|https://域名|token=令牌|uid=编号；复杂凭据请用 JSON。
RELAY_ACTION=checkin（默认）或 query/verify（仅只读验证内联账号，跳过旧站点账号）。
青龙默认每天 09:39 调度；内联账号仍按原算法确定性延迟 0–20 分钟，最多重试 3 次，
每次间隔 30 分钟，不跨天重试；签到提交已开始时不重试整轮。
RELAY_DRY_RUN=1 完全不联网，不等待、不导入通知模块、不写任何账号数据。
RELAY_SELECT 可按原始账号序号或名称选一个账号；空值处理全部启用且 sched 的账号。
站点配置账号每行用 站点标识:数字用户编号|Authorization，仅分割首个竖线。
从同一账号浏览器签到请求复制完整 Authorization 和 New-Api-User 请求头。
站点配置依次读取 --config、RELAY_SITES_JSON、脚本旁 sites.json、RELAY_BASE_URL。
单站地址使用标识 example；无 RELAY_ACCOUNTS 时兼容各站旧凭据变量，
包括 EXAMPLE_ACCESS_TOKEN 和 EXAMPLE_USER_ID。--site 可重复，--list 仅列站点。
站点配置账号默认直接请求指定签到路径，保留旧版超时和执行节奏。
QINGLONG_NOTIFY=auto 默认按 QINGLONG_NOTIFY_SCRIPTS 选择通知；未配置列表不发送。

MIT License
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
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = '中转站每日签到'
_QL_LOG_MODE_VARS = ('RELAY_DRY_RUN',)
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
import contextlib
import fnmatch
import http.client
import http.cookiejar
import importlib
import inspect
import io
import json
import math
import os
import random
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener, HTTPCookieProcessor, HTTPRedirectHandler

TITLE = '中转站每日签到'
VERSION = '0.1.0'
CATALOG = 'c7b19578064eea37'
INCOMING_CATALOG = 'b3357f7fc6526506'
QUERY, SIGN = '账号验证与余额查询', '每日签到'
TASKS = (QUERY, SIGN)
STATES = ('success', 'already_complete', 'skipped', 'failed')
PATHS = ('/api/user/check_in', '/api/user/checkin', '/api/user/clock_in', '/api/user/sign_in')
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
ALREADY = re.compile(r'今[日天].{0,4}签过|已(?:经)?(?:完成)?签到|'
                     r'\balready\s+(?:checked\s*in|signed\s*in|claimed)\b|'
                     r'\b(?:duplicate\s*check[ -]?in|check[ -]?in\s+already)\b|^(?:already|duplicate)$', re.I)
CF = re.compile(r'cloudflare|cf-chl|just a moment|challenge-platform|turnstile|captcha|人机|验证码', re.I)
AUTH = re.compile(r'未登录|无权|token.*(?:无效|invalid|expired)|invalid.*token|unauthor|forbidden|登录已过期|请先登录|未提供\s*\S*-?User|与登录用户不匹配|格式错误', re.I)
DISABLED = re.compile(r'签到.{0,6}(未|没).{0,4}(启用|开启)|未启用|not enabled|disabled', re.I)
SITE_ID = re.compile(r'[A-Za-z0-9_.-]+')
SITE_ACCOUNT = re.compile(r'([A-Za-z0-9_.-]+):([^|｜]*)\|')
ENV_NAME = re.compile(r'[A-Z_][A-Z0-9_]*')
UID = re.compile(r'[0-9]+')
SENSITIVE = re.compile(r'(?i)\bbearer\s+\S+|\b(?:token|cookie|session|device(?:[_-]?id)?|authorization|signature|password|api[_-]?key)\s*[:=]\s*\S+')
PHONE = re.compile(r'(?<!\d)(?:\+?\d{10,15}|(?:\+\d{1,3}[ -]?)?\d{3}[ -]\d{3}[ -]\d{4}|1\d{2}[ -]\d{4}[ -]\d{4})(?!\d)')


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


def log(message):
    _ql_log_print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


def redact(text, secrets, public_uid=False):
    text = ''.join(char for char in str(text) if char.isprintable())
    for secret in sorted(secrets, key=len, reverse=True):
        if text == secret:
            return '[凭据已隐藏]'
        if len(secret) >= 4:
            text = text.replace(secret, '[凭据已隐藏]')
    text = SENSITIVE.sub('[敏感字段已隐藏]', text)
    return text if public_uid else PHONE.sub('[号码已隐藏]', text)


class Failure(Exception):
    def __init__(self, message, retry=False):
        super().__init__(message)
        self.retry = retry


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # 不向其他地址重发带凭据请求


def number(name, default, minimum, maximum):
    try:
        n = int(os.environ.get(name, str(default)))
        if not minimum <= n <= maximum:
            raise ValueError
        return n
    except ValueError:
        raise Failure(f'{name} 必须为 {minimum}–{maximum} 的整数')


def validate_url(value):
    try:
        parts = urlsplit(value)
        if (parts.scheme != 'https' or not parts.hostname or parts.username or parts.password
                or parts.query or parts.fragment or '\\' in value
                or any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in value)):
            raise ValueError
        _ = parts.port
    except ValueError:
        raise Failure('站点须为无内嵌凭据、查询或片段的 HTTPS 地址') from None


@dataclass(frozen=True)
class SiteConfig:
    site_id: str
    name: str
    homepage: str
    base_url: str
    checkin_path: str
    access_token_env: str
    user_id_env: str
    already_checked_in_messages: tuple

    @classmethod
    def from_mapping(cls, value):
        required = ('id', 'name', 'homepage', 'base_url', 'checkin_path', 'access_token_env', 'user_id_env')
        if not isinstance(value, dict) or any(not isinstance(value.get(k), str) or not value[k].strip() for k in required):
            raise Failure('站点配置缺少必要字符串字段')
        for key in ('homepage', 'base_url'):
            validate_url(value[key])
        if not SITE_ID.fullmatch(value['id']):
            raise Failure('站点标识只能使用字母、数字、下划线、点和短横线')
        path = value['checkin_path']
        if (not path.startswith('/') or path.startswith('//') or '\\' in path or '#' in path
                or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in path)):
            raise Failure('签到路径必须是站内绝对路径')
        for key in ('access_token_env', 'user_id_env'):
            if not ENV_NAME.fullmatch(value[key]):
                raise Failure('凭据环境变量名无效')
        markers = value.get('already_checked_in_messages', ['already checked in', '今日已签到'])
        if not isinstance(markers, list) or not all(isinstance(m, str) and m.strip() for m in markers):
            raise Failure('重复签到提示必须为字符串列表，单条提示不得为空')
        return cls(value['id'], value['name'], value['homepage'], value['base_url'].rstrip('/'), path,
                   value['access_token_env'], value['user_id_env'], tuple(markers))


def load_sites(config):
    adjacent = Path(__file__).with_name('sites.json')
    base = os.environ.get('RELAY_BASE_URL', '')
    try:
        if config is not None:
            payload = json.loads(config.read_text(encoding='utf-8'))
        elif os.environ.get('RELAY_SITES_JSON'):
            payload = json.loads(os.environ['RELAY_SITES_JSON'])
        elif adjacent.is_file():
            payload = json.loads(adjacent.read_text(encoding='utf-8'))
        elif base:
            payload = {'sites': [dict(id='example', name='Relay', homepage=base, base_url=base,
                                     checkin_path='/api/user/checkin', access_token_env='EXAMPLE_ACCESS_TOKEN',
                                     user_id_env='EXAMPLE_USER_ID')]}
        else:
            return {}
    except (OSError, ValueError):
        raise Failure('站点配置无法读取或 JSON 格式无效') from None
    items = payload.get('sites') if isinstance(payload, dict) else None
    if not isinstance(items, list) or not items:
        raise Failure('站点配置必须包含非空 sites 数组')
    sites = {}
    for item in items:
        site = SiteConfig.from_mapping(item)
        if site.site_id in sites:
            raise Failure('站点标识重复')
        sites[site.site_id] = site
    return sites


def validate_header(value):
    if any(ord(c) < 32 and c != '\t' or ord(c) == 127 for c in value):
        raise Failure('请求头凭据不能包含换行或控制字符')
    try:
        value.encode('latin-1')
    except UnicodeEncodeError:
        raise Failure('请求头凭据包含无法编码的字符') from None


def parse_account(line, selected_urls=None):
    if line.startswith('{'):
        d = json.loads(line)
    else:
        # 保留上游简单行式；只在第一个等号或冒号处分割字段。
        parts = re.split('[|｜]', line)
        d, positional = {}, []
        aliases = {'base': 'url', 'key': 'token', 'id': 'uid', 'user': 'username', 'pass': 'password', 'cf': 'cloudflare'}
        for p in parts:
            p = p.strip()
            m = re.match(r'^(name|url|base|token|key|uid|id|user|username|pass|password|cookie|cf|cloudflare)\s*[=:]\s*(.*)$', p, re.I)
            if m:
                k = m[1].lower()
                d[aliases.get(k, k)] = m[2]
            elif p:
                positional.append(p)
        for i, p in enumerate(positional):
            if p.startswith(('https://', 'http://')) or re.match(r'^[\w.-]+\.[a-z]{2,}(/|$)', p, re.I):
                d.setdefault('url', p)
                if i:
                    d.setdefault('name', positional.pop(0))
                positional.remove(p)
                break
        for p in positional:
            if p.isdigit() and not d.get('uid'):
                d['uid'] = p
            elif p.lower().startswith('session=') or '; ' in p:
                d.setdefault('cookie', p)
            elif ':' in p and '/' not in p and not d.get('username'):
                d['username'], d['password'] = p.split(':', 1)
            else:
                d.setdefault('token', p)
    if not isinstance(d, dict):
        raise Failure('每行必须是账号 JSON 对象或旧行式配置')
    d = dict(d)
    for old, new in [('base', 'url'), ('user', 'username'), ('pass', 'password'), ('id', 'uid'), ('key', 'token')]:
        if new not in d and old in d:
            d[new] = d[old]
    if not isinstance(d.get('url', ''), str):
        raise Failure('账号文本字段类型错误')
    base = d.get('url', '').strip().rstrip('#').rstrip('/')
    base = re.sub(r'/(profile|console|panel|dashboard|token|setting)s?/?$', '', base, flags=re.I)
    if base and '://' not in base:
        base = 'https://' + base
    validate_url(base)
    d['url'] = base.rstrip('/')
    if selected_urls is not None and d['url'] not in selected_urls:
        return None
    for key in ('mode', 'token', 'cookie', 'username', 'password', 'name'):
        if key in d and not isinstance(d[key], str):
            raise Failure('账号文本字段类型错误')
    mode = d.get('mode') or ('token' if d.get('token') else 'cookie' if d.get('cookie') else 'password')
    required = {'token': ('token',), 'cookie': ('cookie',), 'password': ('username', 'password')}
    if mode not in required or any(not d.get(k) for k in required[mode]):
        raise Failure('缺少对应模式凭据；令牌需系统访问令牌，密码需 username/password，Cookie 需完整 cookie')
    d['mode'] = mode
    d['uid'] = str(d.get('uid') or '')
    if d['uid'] and not UID.fullmatch(d['uid']):
        raise Failure('uid 必须为本站数字用户 ID')
    for k in ('enabled', 'sched'):
        if k in d and not isinstance(d[k], bool):
            raise Failure('enabled 和 sched 必须为 JSON 布尔值')
    for key in ('token', 'cookie'):
        validate_header(d.get(key, ''))
    return d


def site_account(site, token, uid):
    if not token.strip() or not uid:
        raise Failure('缺少站点配套的 Authorization 或数字用户编号')
    validate_header(token)
    if not UID.fullmatch(uid):
        raise Failure('New-Api-User 必须是数字用户编号')
    return dict(url=site.base_url, name=site.name, mode='token', uid=uid, token=token, site=site)


class Client:
    def __init__(self, account, timeout):
        self.a = account
        self.timeout = timeout
        self.opener = build_opener(NoRedirect(), HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def endpoint(self, path):
        base = self.a['url']
        if not self.a.get('site'):
            return base + path
        url = urljoin(base + '/', path.lstrip('/'))
        original, target = urlsplit(base), urlsplit(url)
        if (target.scheme, target.netloc) != (original.scheme, original.netloc):
            raise Failure('配置签到路径不属于本站 HTTPS 地址')
        return url

    def request(self, method, path, payload=None):
        site = self.a.get('site')
        if site and (method != 'POST' or path != site.checkin_path):
            raise Failure('旧站点账号只允许提交已指定的签到路径')
        headers = {'Accept': 'application/json'}
        if site:
            headers['User-Agent'] = f'relay-checkin/{VERSION}'
        else:
            headers.update({'User-Agent': 'RelayCheckin/2.0', 'Referer': self.a['url'] + '/'})
        if self.a.get('token'):
            headers['Authorization'] = self.a['token']
        if self.a.get('cookie'):
            headers['Cookie'] = self.a['cookie']
        if self.a['uid']:
            for k in (('New-Api-User',) if site else ('New-Api-User', 'Veloera-User', 'VoApi-User')):
                headers[k] = self.a['uid']
        body = None
        if payload is not None:
            headers['Content-Type'] = 'application/json'
            body = json.dumps(payload).encode()
        req = Request(self.endpoint(path), data=body, headers=headers, method=method)
        try:
            try:
                resp = self.opener.open(req, timeout=self.timeout)
            except HTTPError as e:
                resp = e
            with resp:
                status = resp.code
                raw = resp.read(1048577)
            if len(raw) > 1048576:
                raise Failure('响应过大，停止处理')
            text = raw.decode('utf-8', errors='replace')
            if CF.search(text) and (status in (403, 429, 503) or '<html' in text.lower()):
                raise Failure('人机校验拦截；请在网页手动签到或重新获取 Cookie')
            try:
                data = json.loads(text)
            except ValueError:
                data = None
            return status, data if isinstance(data, dict) else None, '<html' in text.lower() or '<!doctype html' in text.lower()
        except (URLError, OSError, http.client.HTTPException):
            # 变更请求可能已经到达服务端，不立刻切换接口重复执行。
            raise Failure('请求超时或网络错误，未确认业务成功', retry=method == 'GET')

    @staticmethod
    def check(status, data):
        msg = str((data or {}).get('message') or '')
        if CF.search(msg):
            raise Failure('接口需要人机校验；请在网页手动操作或改用 Cookie')
        if AUTH.search(msg) or status in (401, 403):
            raise Failure('凭据或本站用户 ID 无效；请从同一站个人资料重新获取')
        if not 200 <= status < 300 or not data or data.get('success') is not True:
            raise Failure(f'接口未确认业务成功（HTTP {status}）', retry=status == 429 or status >= 500)
        return data.get('data')

    def info(self):
        status, data, _ = self.request('GET', '/api/user/self')
        info = self.check(status, data)
        if not isinstance(info, dict):
            raise Failure('账号信息响应结构无效')
        if not self.a['uid'] and info.get('id') is not None:
            uid = str(info['id'])
            if not UID.fullmatch(uid):
                raise Failure('服务端用户 ID 格式无效')
            self.a['uid'] = uid
        return info

    def sign(self, attempted):
        site = self.a.get('site')
        paths = (site.checkin_path,) if site else PATHS
        credentials = (self.a.get('token', ''), self.a.get('cookie', ''))
        if self.a['mode'] == 'password':
            credentials += (self.a['username'], self.a['password'])
        for path in paths:
            key = (self.endpoint(path), self.a['uid'], credentials) if self.a['uid'] and any(credentials) else None
            if key is not None:
                if key in attempted:
                    return 'skipped', None, {}
                attempted.add(key)
            status, data, html = self.request('POST', path, {})
            if not site and (status in (404, 405) or (status == 200 and data is None and html)):
                if key is not None:
                    attempted.discard(key)
                log(f'  接口 {path} 不适用，探测下一个接口')
                continue
            msg = str((data or {}).get('message') or '')
            if 200 <= status < 300 and data and not CF.search(msg) and not AUTH.search(msg):
                if site and data.get('success') is not True:
                    if any(marker.lower() in msg.lower() for marker in site.already_checked_in_messages):
                        return 'already_complete', None, data
                elif data.get('success') is False and ALREADY.search(msg):
                    return 'already_complete', None, data
            if not site and DISABLED.search(msg) and (data or {}).get('success') is not True:
                raise Failure('本站未启用签到，未获得签到成功确认')
            reward = self.check(status, data)
            fields = ('quota_awarded',) if site else ('quota_awarded', 'quota', 'reward', 'awarded_quota')
            gained = next((reward[k] for k in fields if reward.get(k) is not None), None) if isinstance(reward, dict) else None
            return 'success', gained, data
        raise Failure('四个已知签到接口均不可用')


def amount(value, unit):
    try:
        n = float(value) / unit
        if math.isfinite(n):
            return f'${n:.4f}' if 0 < abs(n) < .1 else f'${n:.2f}'
    except (TypeError, ValueError, OverflowError):
        pass
    return '未知'


def identity(info, secrets, fields):
    if isinstance(info, dict):
        for key in fields:
            value = info.get(key)
            if isinstance(value, (str, int)) and not isinstance(value, bool) and str(value):
                return redact(value, secrets, public_uid=key in ('id', 'public_uid'))
    return ''


def stage(n, title, fn):
    start = time.monotonic()
    log(f'阶段 {n}：{title}')
    try:
        result = fn()
    except Exception:
        log(f'阶段 {n}：❌ {title}失败（耗时 {time.monotonic()-start:.2f} 秒）')
        raise
    log(f'阶段 {n}：✅ {title}（耗时 {time.monotonic()-start:.2f} 秒）')
    return result


def show_sign_identity(response, secrets):
    for item in (response.get('data'), response):
        who = identity(item, secrets, ('nickname', 'username', 'display_name', 'public_uid'))
        if who:
            log('官方账号身份：' + who)
            break


def run_account(a, action, timeout, results, secrets, attempted):
    c = Client(a, timeout)
    direct = a.get('site') and action == 'checkin'
    phase = 2
    if not direct:
        results[QUERY] = ('failed', '')
        if a['mode'] == 'password':
            def login():
                st, data, _ = c.request('POST', '/api/user/login', {'username': a['username'], 'password': a['password']})
                try:
                    c.check(st, data)
                except Failure as exc:
                    raise Failure(str(exc)) from None
            stage(phase, '登录取得本次会话', login)
            phase += 1
        before = stage(phase, '验证账号并查询余额', c.info)
        phase += 1
        who = identity(before, secrets, ('display_name', 'username', 'nickname', 'public_uid', 'id'))
        if who:
            log('官方账号身份：' + who)
        unit = 500000.0
        try:
            st, data, _ = c.request('GET', '/api/status')
            config = c.check(st, data)
            value = float(config.get('quota_per_unit', 0)) if isinstance(config, dict) else 0
            if math.isfinite(value) and value > 0:
                unit = value
            else:
                log('⚠️ 额度单位缺失，采用上游默认 500000 quota/美元')
        except (Failure, TypeError, ValueError, OverflowError):
            log('⚠️ 无法读取额度单位，采用上游默认 500000 quota/美元')
        balances = '当前余额：' + amount(before.get('quota'), unit) + '；已用额度：' + amount(before.get('used_quota'), unit)
        log(balances)
        results[QUERY] = ('success', balances)
        if action != 'checkin':
            log('✅ 只读验证成功，未发送签到请求')
            results[SIGN] = ('skipped', '只读模式')
            return
    else:
        results[QUERY] = ('skipped', '站点配置签到模式')
        log('阶段 2：⏭️ 站点配置签到模式，按指定接口直接签到')
        phase += 1

    results[SIGN] = ('failed', '')
    state, gained, response = stage(phase, '执行签到或确认今日已签到', lambda: c.sign(attempted))
    if state == 'skipped':
        details = '同站点、路径及同凭据的签到请求本轮已提交，跳过重复请求'
        results[SIGN] = (state, details)
        log('⏭️ ' + details)
        return
    show_sign_identity(response, secrets)
    details = '今日已签到' if state == 'already_complete' else '签到成功'
    if direct:
        if type(gained) is int or type(gained) is float and math.isfinite(gained):
            details += f'；quota_awarded={gained}'
    else:
        try:
            after = stage(phase + 1, '查询签到后余额', c.info)
            if gained is None and state == 'success':
                delta = float(after.get('quota')) - float(before.get('quota'))
                gained = delta if delta > 0 else None
            after_balance = '签到后余额：' + amount(after.get('quota'), unit)
            log(after_balance)
            details += '；' + after_balance
        except (Failure, ValueError, TypeError, OverflowError):
            log('⚠️ 签到已有明确业务确认，签到后余额查询失败')
            details += '；签到后余额查询失败'
        details += '；奖励：' + amount(gained, unit)
    results[SIGN] = (state, details)
    log(('☑️' if state == 'already_complete' else '✅') + ' [OK] ' + details)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Failure('命令行参数无效，请使用 --help 查看说明')


def build_parser():
    parser = Parser(description=__doc__.split('\n\nMIT License', 1)[0], add_help=False, allow_abbrev=False)
    parser.add_argument('-h', '--help', action='store_true', help='显示使用说明')
    parser.add_argument('--version', action='store_true', help='显示兼容命令行版本')
    parser.add_argument('--config', type=Path, help='站点 JSON 文件，兼容原站点配置')
    parser.add_argument('--site', action='append', default=[], help='只运行指定站点，可重复')
    parser.add_argument('--list', action='store_true', help='列出站点，不执行账号任务')
    parser.add_argument('--timeout', type=float, help='覆盖请求超时秒数，须大于 0 且不超过 120')
    parser.add_argument('--dry-run', action='store_true', help='完全断网预演')
    return parser


def remember_secrets(account, secrets):
    secrets.update(account[k] for k in ('token', 'cookie', 'password') if account.get(k))
    scheme, _, credential = account.get('token', '').partition(' ')
    if scheme.lower() == 'bearer' and credential:
        secrets.add(credential)
    for field in account.get('cookie', '').split(';'):
        _, _, value = field.partition('=')
        if value.strip():
            secrets.add(value.strip())


def configured_credentials(site):
    if site.access_token_env == 'EXAMPLE_ACCESS_TOKEN':
        token = os.environ.get('EXAMPLE_ACCESS_TOKEN', '')
    else:
        token = os.environ.get(site.access_token_env, '')
    if site.user_id_env == 'EXAMPLE_USER_ID':
        uid = os.environ.get('EXAMPLE_USER_ID', '')
    else:
        uid = os.environ.get(site.user_id_env, '')
    return token, uid


def compact_match(line, sites):
    match = SITE_ACCOUNT.match(line)
    if not match or match[1] in sites:
        return match
    if not UID.fullmatch(match[2].strip()):
        return None
    tail = line[match.end():]
    if re.match(r'(?:https?://|(?:url|base)\s*[=:])[^|｜]+[|｜]', tail, re.I) and re.search(
            r'[|｜]\s*(?:token|key|uid|id|user|username|pass|password|cookie)\s*[=:]', tail, re.I):
        return None  # 兼容名称带冒号的旧内联配置。
    return match


def prepare_accounts(lines, sites, chosen, filter_sites, site_error, secrets):
    rows = []
    selected_urls = {site.base_url for site in chosen.values()} if filter_sites else None
    for line in lines:
        compact = compact_match(line, sites)
        source = 'site account' if compact else 'inline'
        try:
            if compact:
                sid, uid = compact.groups()
                token = line[compact.end():].strip()
                remember_secrets({'token': token}, secrets)
                if site_error:
                    raise site_error
                if sid not in sites:
                    raise Failure('站点标识不存在，请配置站点目录')
                if sid not in chosen:
                    continue
                account = site_account(sites[sid], token, uid.strip())
            else:
                account = parse_account(line, selected_urls)
                if account is None:
                    continue
                remember_secrets(account, secrets)
            rows.append((source, account, None))
        except Failure as exc:
            rows.append((source, None, str(exc)))
        except (ValueError, TypeError, OverflowError):
            rows.append((source, None, '账号格式无效，详细数据已隐藏'))
    for site in sites.values():
        token, uid = configured_credentials(site)
        remember_secrets({'token': token}, secrets)
        if lines or site.site_id not in chosen:
            continue
        try:
            account = site_account(site, token.strip(), uid.strip())
            rows.append(('legacy env', account, None))
        except Failure as exc:
            rows.append(('legacy env', None, str(exc)))
    return rows


def selected_account(account, index, select):
    return (account.get('enabled', True)
            and (select in (str(index), account.get('name')) if select else account.get('sched', True)))


def empty_results():
    return {task: ('skipped', '') for task in TASKS}


def task_counts(results):
    return {state: sum(item == state for item, _ in results.values()) for state in STATES}


def run_row(row, index, action, args, settings, attempted, secrets, jitter):
    source, account, error = row
    timeout, retries, interval, day = settings
    direct = source != 'inline'
    results = empty_results()
    waited = False
    try:
        if direct and action != 'checkin':
            log('⏭️ 只读验证仅处理维护版账号，已跳过旧站点账号')
            return 'skipped', results, waited
        phase = time.monotonic()
        log('阶段 1：检查账号配置和选择条件')
        if error:
            raise Failure(error)
        log(f'阶段 1：✅ 配置检查通过（耗时 {time.monotonic()-phase:.2f} 秒）')
        if not direct and not selected_account(account, index, os.environ.get('RELAY_SELECT', '')):
            log('⏭️ 未选中或已禁用')
            return 'skipped', results, waited
        if args.dry_run:
            phase = time.monotonic()
            log('阶段 2：⏭️ 断网预演，跳过登录、查询和签到')
            log(f'[OK] configuration is valid；DRY_RUN_OK（耗时 {time.monotonic()-phase:.2f} 秒）')
            return 'dry-run', results, waited
        if jitter and action == 'checkin' and not direct:
            phase = time.monotonic()
            delay = random.Random(f'astrbot_plugin_relay_checkin:{day.isoformat()}:8:30').randint(0, jitter) * 60
            log(f'阶段 0：本轮调度延迟 {delay} 秒')
            waited = True
            time.sleep(delay)
            log(f'阶段 0：调度延迟结束（耗时 {time.monotonic()-phase:.2f} 秒）')
        wait_limit = 0 if direct else retries
        request_timeout = args.timeout if args.timeout is not None else (30 if direct else timeout)
        for attempt in range(wait_limit + 1):
            try:
                run_account(account, action, request_timeout, results, secrets, attempted)
                return results[SIGN if action == 'checkin' else QUERY][0], results, waited
            except Failure as exc:
                if results[SIGN][0] != 'skipped' or not exc.retry or attempt == wait_limit:
                    raise
                log(f'⚠️ 暂时失败，等待 {interval} 分钟后重试 {attempt+1}/{wait_limit}')
                time.sleep(interval*60)
                if datetime.now().date() != day:
                    raise Failure('已跨天，停止本轮重试') from None
                results = empty_results()
    except Failure as exc:
        reason = str(exc)
    except Exception:
        reason = '账号执行异常，详细数据已隐藏'
    task = next((name for name in TASKS if results[name][0] == 'failed'), None)
    if task is None:
        task = SIGN if action == 'checkin' else QUERY
        log(f'阶段 1：❌ 账号配置未通过（耗时 {time.monotonic()-phase:.2f} 秒）')
    results[task] = ('failed', reason)
    log('❌ [ERROR] ' + reason)
    return 'failed', results, waited


def summary_body(status, counts, task_details, all_results, config_error):
    lines = [f'账号总数 {counts["accounts"]}，成功 {counts["success"] - counts["already"]}，'
             f'已完成 {counts["already"]}，跳过 {counts["skipped"]}，失败 {counts["failure"]}']
    for task, detail in task_details.items():
        lines.append(f'{task}：成功 {detail["success"]}，已完成 {detail["already_complete"]}，'
                     f'跳过 {detail["skipped"]}，失败 {detail["failed"]}')
        for index, results in enumerate(all_results, 1):
            _, value = results[task]
            if value:
                lines.append(f'账号 {index} · {value}')
    lines.append(f'最终状态：{status}')
    if config_error:
        lines.append(f'原因：{config_error}')
    return '\n'.join(lines)


def notify(body, dry, control, credential_names):
    if dry:
        return 'dry-run'
    switch = os.environ.get('QINGLONG_NOTIFY', 'auto').strip().lower()
    selection = os.environ.get('QINGLONG_NOTIFY_SCRIPTS')
    if control or switch in FALSE or (selection is None and switch not in TRUE):
        return 'disabled'
    if selection is not None and switch not in TRUE:
        filename = Path(__file__).name
        paths = (CATALOG, INCOMING_CATALOG, filename, 'candidate.py', 'output/candidate.py',
                 'astrbot_plugin_relay.py', 'relay_checkin.py', 'scripts/astrbot_plugin_relay.py',
                 'scripts/relay_checkin.py', 'scripts/candidate.py')
        selectors = re.split(r'[,;\s]+', selection.strip())
        if not any(fnmatch.fnmatchcase(path, pattern) for pattern in selectors if pattern for path in paths):
            return 'disabled'

    panel_api = globals().get('QLAPI', getattr(builtins, 'QLAPI', None))
    system_notify = getattr(panel_api, 'systemNotify', None)
    if callable(system_notify):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            system_send(system_notify, TITLE, body)
        return 'sent'

    env = {name: value for name, value in os.environ.items() if name not in credential_names}
    worker = '''
import asyncio, importlib, importlib.util, inspect, json, os, subprocess, sys
from pathlib import Path
'''+ inspect.getsource(system_send) + '''
v = json.load(sys.stdin)
sys.path.insert(0, v['script_dir'])
try:
    ql = importlib.import_module('QLAPI')
except (ImportError, AttributeError):
    ql = None
system_notify = getattr(ql, 'systemNotify', None)
if callable(system_notify):
    system_send(system_notify, v['title'], v['body'])
    sys.exit(0)
try:
    send = getattr(importlib.import_module('notify'), 'send', None)
except (ImportError, AttributeError):
    send = None
roots = [Path('/ql/data/scripts'), Path('/ql/scripts')]
if os.environ.get('QINGLONG_NOTIFY_DIR'):
    roots.insert(0, Path(os.environ['QINGLONG_NOTIFY_DIR']))
for root in roots:
    if callable(send):
        break
    path = root / 'notify.py'
    if path.is_file():
        spec = importlib.util.spec_from_file_location('ql_notify', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        send = getattr(module, 'send', None)
if callable(send):
    if send(v['title'], v['body']) is False:
        sys.exit(1)
    sys.exit(0)
for root in roots:
    path = root / 'sendNotify.js'
    if path.is_file():
        code = "let b='';process.stdin.on('data',c=>b+=c);process.stdin.on('end',async()=>{try{const v=JSON.parse(b);if(await require(process.argv[1]).sendNotify(v.title,v.body)===false)process.exitCode=1}catch(e){process.exitCode=1}})"
        subprocess.run(['node', '-e', code, str(path.resolve())], input=json.dumps(v), text=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=12, check=True)
        sys.exit(0)
sys.exit(1)
'''
    payload = dict(title=TITLE, body=body, script_dir=str(Path(__file__).resolve().parent))
    proc = subprocess.run([sys.executable, '-c', worker], input=json.dumps(payload), env=env, text=True,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
    return 'sent' if proc.returncode == 0 else 'unavailable'


def system_send(send, title, body):
    try:
        signature = inspect.signature(send)
    except (ValueError, TypeError):
        args = (title, body)
    else:
        try:
            signature.bind(title, body)
            args = (title, body)
        except TypeError:
            args = ({'title': title, 'content': body},)
    response = send(*args)
    if inspect.isawaitable(response):
        async def wait():
            return await asyncio.wait_for(response, 15)
        response = asyncio.run(wait())
    if response is False:
        raise RuntimeError('通知发送失败')


def main(argv=None):
    start = time.monotonic()
    argv = list(sys.argv[1:] if argv is None else argv)
    dry = os.environ.get('RELAY_DRY_RUN', '').strip().lower() in TRUE or '--dry-run' in argv
    lines = [line.strip() for line in os.environ.get('RELAY_ACCOUNTS', '').splitlines() if line.strip()]
    log('=' * 48 + ' ' + TITLE + ' ' + '=' * 8)
    log(f'🕒 开始时间：{datetime.now():%Y-%m-%d %H:%M:%S}；模式：{"断网预演" if dry else "正式"}')
    counts = dict(accounts=len(lines), success=0, failure=0, already=0, skipped=0)
    all_results, listing = [], []
    credential_names = {'RELAY_ACCOUNTS', 'EXAMPLE_ACCESS_TOKEN', 'EXAMPLE_USER_ID'}
    secrets = set()
    status, config_error = 'success', ''
    action = 'checkin'
    dry_valid = 0
    phase = time.monotonic()
    log('阶段 0：读取配置和运行选项')
    try:
        parser = build_parser()
        args = parser.parse_args(argv)
        args.dry_run = dry
        if args.help or args.version:
            status = 'help' if args.help else 'version'
            listing = [parser.format_help().rstrip() if args.help else VERSION]
            counts['accounts'] = 0
        else:
            if args.timeout is not None and (not math.isfinite(args.timeout) or not 0 < args.timeout <= 120):
                raise Failure('命令行超时须大于 0 且不超过 120 秒')
            site_error = None
            try:
                sites = load_sites(args.config)
            except Failure as exc:
                if args.config is not None or args.list or args.site or not lines:
                    raise
                sites, site_error = {}, exc
                log('⚠️ 站点配置无效，继续处理独立内联账号')
            if set(args.site) - sites.keys():
                raise Failure('选择了不存在的站点标识')
            chosen = {sid: site for sid, site in sites.items() if not args.site or sid in args.site}
            for site in sites.values():
                credential_names.update((site.access_token_env, site.user_id_env))
            if args.list:
                if not chosen:
                    raise Failure('请配置 RELAY_BASE_URL、RELAY_SITES_JSON 或 --config')
                prepare_accounts(lines, sites, chosen, bool(args.site), site_error, secrets)
                listing = ['\t'.join(redact(value, secrets) for value in (s.site_id, s.name, s.homepage)) for s in chosen.values()]
                status = 'listed'
                counts['accounts'] = 0
            else:
                action = os.environ.get('RELAY_ACTION', 'checkin')
                if action not in ('checkin', 'query', 'verify'):
                    action = 'checkin'
                    raise Failure('RELAY_ACTION 仅允许 checkin/query/verify')
                rows = prepare_accounts(lines, sites, chosen, bool(args.site), site_error, secrets)
                counts['accounts'] = len(rows)
                if not rows:
                    raise Failure('请设置 RELAY_ACCOUNTS 或配置站点及其配套凭据')
                timeout, jitter, retries, interval = 20, 0, 0, 30
                if any(source == 'inline' and account is not None for source, account, _ in rows):
                    try:
                        timeout = number('RELAY_TIMEOUT', 20, 5, 120)
                        jitter = number('RELAY_RANDOM_DELAY_MINUTES', 20, 0, 60)
                        retries = number('RELAY_RETRY_TIMES', 3, 0, 3)
                        interval = number('RELAY_RETRY_INTERVAL_MINUTES', 30, 1, 60)
                    except Failure as exc:
                        if all(source == 'inline' for source, _, _ in rows):
                            raise
                        rows = [(source, None, error or str(exc)) if source == 'inline' else (source, account, error)
                                for source, account, error in rows]
                log(f'阶段 0：✅ 账号数：{len(rows)}（耗时 {time.monotonic()-phase:.2f} 秒）')
                day = datetime.now().date()
                attempted = set()
                delayed = False
                _ql_human_log.account_plan(rows)
                for index, row in enumerate(rows, 1):
                    account_start = time.monotonic()
                    log(f'--- 账号 {index} / {len(rows)} ---')
                    pending_delay = jitter if not delayed else 0
                    state, results, waited = run_row(row, index, action, args, (timeout, retries, interval, day),
                                                     attempted, secrets, pending_delay)
                    delayed = delayed or waited
                    all_results.append(results)
                    counts['failure'] += int(state == 'failed')
                    counts['skipped'] += int(state in ('skipped', 'dry-run'))
                    counts['already'] += int(state == 'already_complete')
                    counts['success'] += int(state in ('already_complete', 'success'))
                    dry_valid += int(state == 'dry-run')
                    stats = task_counts(results)
                    log(f'账号 {index} 统计：总任务 {len(TASKS)}，成功 {stats["success"]}，'
                        f'已完成 {stats["already_complete"]}，跳过 {stats["skipped"]}，失败 {stats["failed"]}，'
                        f'耗时 {time.monotonic()-account_start:.2f} 秒')
                if counts['failure']:
                    status = 'partial-failure' if counts['success'] or dry_valid else 'failure'
                elif dry_valid:
                    status = 'dry-run'
                elif not counts['success']:
                    if action != 'checkin' and all(source != 'inline' for source, _, _ in rows):
                        status = 'skipped'
                    else:
                        raise Failure('没有可执行账号，请检查选择器和 enabled/sched 设置')
        if status in ('listed', 'help', 'version'):
            log(f'阶段 0：✅ 账号数：0（耗时 {time.monotonic()-phase:.2f} 秒）')
    except Failure as exc:
        config_error = str(exc)
    except Exception:
        config_error = '配置处理异常，详细数据已隐藏'
    if config_error:
        log(f'阶段 0：❌ 配置错误：{config_error}；账号数：{counts["accounts"]}（耗时 {time.monotonic()-phase:.2f} 秒）')
        status = 'configuration-error'
        if not all_results:
            counts['failure'] = counts['accounts']
            for _ in range(counts['accounts']):
                results = empty_results()
                results[SIGN if action == 'checkin' else QUERY] = ('failed', '')
                all_results.append(results)
    code = int(status in ('configuration-error', 'partial-failure', 'failure'))
    task_details = {task: {state: sum(results[task][0] == state for results in all_results) for state in STATES}
                    for task in TASKS}
    totals = {state: sum(detail[state] for detail in task_details.values()) for state in STATES}
    log('-' * 48)
    body = summary_body(status, counts, task_details, all_results, config_error)
    footer, _ = random_text(dry_run=dry or status in ("listed", "help", "version"), timeout=3.0)
    for line in body.splitlines():
        log(line)
    try:
        notice = notify(body + "\n" + footer, dry, status in ('listed', 'help', 'version'), credential_names)
    except Exception:
        notice = 'unavailable'
    label = {'sent': '✅ 已发送', 'disabled': '未启用或未选中', 'dry-run': '断网预演，仅生成本地总结',
             'unavailable': '⚠️ 不可用或发送失败，保留业务退出码'}[notice]
    log(f'通知状态：{label}')
    finish = datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %z')
    duration = round(time.monotonic()-start, 3)
    log(f'完成时间：{finish}；总耗时 {duration:.2f} 秒；最终状态：{status}；退出码 {code}')
    summary = dict(counts, status=status, dryRun=dry, exitCode=code, notification=notice, durationSeconds=duration,
                   mode='dry-run' if dry else 'live', failed=counts['failure'], finishTime=finish, elapsedSeconds=duration,
                   tasks=dict(total=sum(totals.values()), success=totals['success'], alreadyComplete=totals['already_complete'],
                              skipped=totals['skipped'], failed=totals['failed']), task_details=task_details)
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')), flush=True)
    print(footer, flush=True)
    for line in listing:
        print(line)
    return code


if __name__ == '__main__':
    sys.exit(main())
