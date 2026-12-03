#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 创想云国内站签到
# cron: 44 2 * * *
# qinglong-notification-tasks: 参数检查,登录,查询签到状态,签到,连续天数与奖励,身份与积分查询,查询商城库存
# SPDX-License-Identifier: MIT
# 上游作者及来源：xz0609/crealitycloud-checkin-ql
# https://github.com/xz0609/crealitycloud-checkin-ql (ba2872b75372f62157b1f0cdcdf57ed59f9bd1fb)
# 上游：miaomiao-r1/creality-cloud-automation，creality_checkin.py
# https://github.com/miaomiao-r1/creality-cloud-automation/blob/d4b4349eb03aa137429a00815c0749d6dff74235/creality_checkin.py
# 本次迁移参考：https://github.com/miaomiao-r1/creality-cloud-automation/blob/7db48291809f0e8e9eda082720bc495efc00adbf/creality_checkin.py
# 商城库存查询参考：miaomiao-r1/creality-cloud-automation，MIT。
# https://github.com/miaomiao-r1/creality-cloud-automation/blob/e25837fd2a37d2dcaa560aa2037a89c82e2df384/watch_goods.py
# Copyright (c) 2026 creality-cloud-automation contributors
# MIT License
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

"""创想云国内站每日签到，保持已维护任务的调度和两种独立的认证方式。

在 https://www.crealitycloud.cn 注册或登录。将账号配置到 CREALITY_ACCOUNTS，
每个非空非注释行一个账号，支持混填下列格式：
- 手机号或邮箱 空格 密码。密码可通过官网重置。手机号自动补 86 区号。
- model_user_id|model_token。从登录后的浏览器开发者工具「应用→Cookie」
  复制这两个值，失效后重新登录获取。仅拆分第一个竖线。
Cookie 账号可用 CREALITY_DEVICE_IDS 逐行配对浏览器请求头中的 __CXY_DUID_。
使用 --check 或 CREALITY_CHECK_ONLY=1 仅查询签到，CREALITY_DRY_RUN=1 完全离线预演。
--stock 独立运行商城库存查询，读取 CREALITY_STOCK_GOODS_IDS 中明确填写的商品 ID。

从 scripts/creality_checkin.py 迁移到 scripts/crealitycloud_checkin.py 后，
保留每天 02:44（44 2 * * *）的国内站签到任务，停用旧入口的并行调度。
已有单账号 config.json 可用 CREALITY_LEGACY_CONFIG_PATH 指定并只读加载。
旧多账号从原账号管理配置迁移，每个账号按 model_user_id|model_token 写入
CREALITY_LEGACY_ACCOUNTS，再用 CREALITY_LEGACY_ACCOUNT_OPTIONS 逐行配对
JSON 对象，可填写 id、enabled、device_id、random_delay_minutes、
retry_attempts、retry_delay。两组账号可以同时使用。
--account ID 或 --account=ID 仅运行指定的旧 Cookie 账号，未另填 ID 时使用
model_user_id。--no-delay 跳过启动延时和账号间错峰，保留状态复查间隔。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = '创想云国内站签到'
_QL_LOG_MODE_VARS = ('CREALITY_DRY_RUN',)
_QL_LOG_SCHEMA = (('stages',), ('',), ('accounts', 'accounts_total'))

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


import asyncio
import builtins
import contextlib
import fnmatch
import http.client
import importlib
import inspect
import io
import json
import math
import os
import random
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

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
from datetime import datetime, timedelta, timezone
from http.cookiejar import CookieJar
from pathlib import Path

ENV_ACCOUNTS = "CREALITY_ACCOUNTS"
ENV_LEGACY_ACCOUNTS = "CREALITY_LEGACY_ACCOUNTS"
ENV_LEGACY_OPTIONS = "CREALITY_LEGACY_ACCOUNT_OPTIONS"
ENV_LEGACY_CONFIG = "CREALITY_LEGACY_CONFIG_PATH"

# 随机延时开关与上限（签到开始前的整体随机延时，防风控）
ENV_RANDOM_SIGNIN = "RANDOM_SIGNIN"        # 开关：默认 true 开启，设 false 关闭
ENV_MAX_RANDOM_DELAY = "MAX_RANDOM_DELAY"  # 随机延时上限（秒），默认 3600

# 内置账号配置：仅当环境变量未设置时生效
# 格式：每行「账号 密码」（账号与密码用空格分隔）；手机号自动补 86 区号，邮箱直接填
CONFIG_ACCOUNTS = ""

# 登录 / OAuth 授权 / 签到相关接口
LOGIN_URL = "https://id.creality.cn/api/cxy/account/v2/loginV2"          # 账号密码登录
AUTHORIZE_URL = "https://id.creality.cn/api/cxy/oauth2/authorize"        # OAuth 授权拿 code
OAUTH_LOGIN_URL = "https://api.crealitycloud.cn/api/cxy/account/v2/oauthLogin"  # code 换 token
CHECKIN_URL = "https://api.crealitycloud.cn/api/cxy/v2/task/checkinV2"    # 签到
LAST_CHECKIN_URL = "https://api.crealitycloud.cn/api/cxy/v2/task/getLastCheckin"  # 最近签到状态
USER_INFO_URL = "https://api.crealitycloud.cn/api/cxy/v2/user/getInfo"           # 用户信息（含总积分）

# 国内 CN 站 clientId（从官方前端环境配置提取）
CLIENT_ID = "8ea5010984fa52a298f12110af8b05d0"

# OAuth 回调地址（创想云 oauth 路由）
OAUTH_REDIRECT_URI = "https://www.crealitycloud.cn/oauth"

# 登录中心（id.creality.cn）与主站（api.crealitycloud.cn）的设备标识
APP_ID_SSO = "creality_account"   # 登录中心 appId
APP_ID_CN = "cxy-gen2"            # 国内站 appId
APP_VER_SSO = "0.0.1"
APP_VER_CN = "7.3.28"

# 稳定设备唯一标识（可自行修改，避免频繁变动触发风控）
DEVICE_DUID = "wb-checkin-duid-2026"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

# 错误码含义（官方前端提取）
ERR_MSG = {
    0: "成功",
    1: "参数错误",
    4: "Token 无效",
    5: "身份无效",
    9: "账号不存在",
    35: "用户被封禁",
}


def _uuid():
    return str(uuid.uuid4())


def _build_sso_headers(extra=None):
    """登录中心（id.creality.cn）请求头"""
    h = {
        "Content-Type": "application/json;charset=UTF-8",
        "User-Agent": UA,
        "__CXY_REQUESTID_": _uuid(),
        "__CXY_APP_ID_": APP_ID_SSO,
        "__CXY_APP_VER_": APP_VER_SSO,
        "__CXY_OS_LANG_": "1",
        "__CXY_PLATFORM_": "pc",
        "__CXY_DUID_": DEVICE_DUID,
        "__CXY_TIMEZONE_": "GMT+08:00",
    }
    if extra:
        h.update(extra)
    return h


def _build_cn_headers(token="", uid="", extra=None):
    """国内主站（api.crealitycloud.cn）请求头"""
    h = {
        "Content-Type": "application/json;charset=UTF-8",
        "User-Agent": UA,
        "__CXY_REQUESTID_": _uuid(),
        "__CXY_APP_ID_": APP_ID_CN,
        "__CXY_APP_VER_": APP_VER_CN,
        "__CXY_OS_LANG_": "1",
        "__CXY_PLATFORM_": "2",
        "__CXY_DUID_": DEVICE_DUID,
        "__CXY_TIMEZONE_": "GMT+08:00",
        "__CXY_TOKEN_": token or "",
        "__CXY_UID_": str(uid or ""),
    }
    if extra:
        h.update(extra)
    return h


def parse_account(account):
    """解析账号，返回 (type, 标准账号)

    type: 1=手机号  2=邮箱
    """
    account = account.strip()
    if "@" in account:
        return 2, account
    # 手机号：去掉可能存在的 +、空格、- 后应得到 11 位（或 86+11=13 位）
    phone = account.replace("+", "").replace(" ", "").replace("-", "")
    if not phone.isdigit():
        raise ValueError("账号格式错误：应为邮箱或国内手机号")
    if len(phone) == 11:
        return 1, "86" + phone           # 纯 11 位手机号，补 +86 区号
    if len(phone) == 13 and phone.startswith("86"):
        return 1, phone                   # 已带 86 区号
    raise ValueError("手机号格式错误：应为 11 位或 86 加 11 位")


TITLE = "创想云国内站签到"
LEGACY_TITLE = "创想云签到"
WEB_CHECK_URL = "https://www.crealitycloud.cn/api/cxy/v2/task/getLastCheckin"
WEB_SIGN_URL = "https://www.crealitycloud.cn/api/cxy/v2/task/checkinV2"
WEB_ORIGIN = "https://www.crealitycloud.cn"
WEB_UA = UA.replace("Chrome/120.0.0.0", "Chrome/157.0.0.0")
OFFICIAL_URLS = frozenset({
    LOGIN_URL, AUTHORIZE_URL, OAUTH_LOGIN_URL, CHECKIN_URL, LAST_CHECKIN_URL,
    USER_INFO_URL, WEB_CHECK_URL, WEB_SIGN_URL,
})
CHINA_TZ = timezone(timedelta(hours=8))
MAX_RESPONSE = 1024 * 1024
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
PLACEHOLDER = re.compile(r"YOUR_[A-Z0-9_]+_HERE", re.IGNORECASE)
PHONE = re.compile(r"(?<![0-9])(?:86)?1[3-9][0-9][ -]?[0-9]{4}[ -]?[0-9]{4}(?![0-9])"
                   r"|\+[1-9](?:[ -]?[0-9]){8,14}")
PARAMS, LOGIN, QUERY, SIGN, REWARDS, PROFILE = TASK_NAMES = (
    "参数检查", "登录", "查询签到状态", "签到", "连续天数与奖励", "身份与积分查询",
)
STOCK_TASK = "查询商城库存"
ALL_TASKS = (*TASK_NAMES, STOCK_TASK)
STATUS = {
    "success": ("✅", "成功"),
    "already_complete": ("☑️", "已完成"),
    "skipped": ("⏭️", "跳过"),
    "failed": ("❌", "失败"),
}
LEGACY_COUNTS = {
    "success": "success", "already_complete": "alreadyComplete",
    "skipped": "skipped", "failed": "failure",
}


class ApiError(RuntimeError):
    """仅携带可安全输出的本地错误描述。"""

    def __init__(self, message, exit_code=3):
        super().__init__(message)
        self.exit_code = exit_code


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True, repr=False)
class Account:
    method: str
    identity: str
    credential: str
    device: str = DEVICE_DUID


@dataclass(frozen=True, repr=False)
class LegacyOptions:
    account_id: str
    enabled: bool
    jitter: int
    attempts: int
    retry_delay: int


@dataclass(frozen=True, repr=False)
class ScheduledAccount:
    account: Account = None
    issue: ApiError = None
    legacy: LegacyOptions = None


@dataclass(frozen=True)
class Step:
    status: str
    detail: str
    value: object = None


def log(message):
    _ql_log_print(f"[{datetime.now(CHINA_TZ):%H:%M:%S}] {message}", flush=True)


def env_flag(name):
    value = os.getenv(name, "").strip().lower()
    if value in ENABLED:
        return True
    if not value or value in DISABLED:
        return False
    raise ApiError(f"{name} 必须填写 1 或 0", 1)


def env_int(name, default, minimum):
    try:
        return max(minimum, int(os.getenv(name, "").strip() or default))
    except ValueError:
        raise ApiError(f"{name} 必须填写整数", 1) from None


def nonempty_rows(text):
    return [line.rstrip("\r") for line in text.split("\n")
            if line.strip() and not line.lstrip().startswith("#")]


def load_rows():
    text = os.getenv(ENV_ACCOUNTS, "")
    return nonempty_rows(text if text.strip() else CONFIG_ACCOUNTS)


def account_fields(line):
    parts = line.split(None, 1)
    # 邮箱本地部分可以含竖线，域名部分不可以。
    if len(parts) == 2 and "|" not in parts[0].rpartition("@")[2]:
        try:
            parse_account(parts[0])
        except ValueError:
            pass
        else:
            return "password", parts[0], parts[1]
    uid, delimiter, token = line.partition("|")
    if delimiter:
        return "cookie", uid.strip(), token.strip()
    return "password", parts[0], parts[1] if len(parts) == 2 else ""


def valid_header(value, dry):
    return (bool(value) and value.isascii() and value.isprintable()
            and not any(char in value for char in ' ",;\\')
            and (dry or not PLACEHOLDER.fullmatch(value)))


def prepare_account(fields, dry, device):
    method, identity, credential = fields
    if method == "cookie":
        if not all(valid_header(value, dry) for value in (identity, credential)):
            raise ApiError("请填写有效的 model_user_id|model_token", 1)
        if device and not valid_header(device, dry):
            raise ApiError("所配对的 CREALITY_DEVICE_IDS 值无效", 1)
        return Account(method, identity, credential, device or _uuid())
    if not credential.strip():
        raise ApiError("账号行应为手机号或邮箱、空格、密码", 1)
    try:
        parse_account(identity)
    except ValueError as error:
        raise ApiError(str(error), 1) from None
    return Account(method, identity, credential)


def build_opener(cookies=None):
    handlers = [SafeRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context())]
    if cookies is not None:
        handlers.append(urllib.request.HTTPCookieProcessor(cookies))
    return urllib.request.build_opener(*handlers)


def http_request(url, method="POST", headers=None, data=None, opener=None, timeout=30):
    if env_flag("CREALITY_DRY_RUN"):
        raise ApiError("断网预演禁止业务网络请求")
    if url.split("?", 1)[0] not in OFFICIAL_URLS:
        raise ApiError("拒绝请求未知接口")
    body = json.dumps(data).encode("utf-8") if data is not None else None
    request = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with (opener or build_opener()).open(request, timeout=timeout) as response:
            if response.status != 200:
                raise ApiError(f"HTTP 状态异常：{response.status}")
            raw = response.read(MAX_RESPONSE + 1)
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
        raise ApiError(f"HTTP 状态异常：{status}") from None
    except (OSError, http.client.HTTPException, ValueError):
        raise ApiError("网络、超时或 TLS 校验失败") from None
    if len(raw) > MAX_RESPONSE:
        raise ApiError("接口响应超出大小限制")
    try:
        result = json.loads(raw)
    except (ValueError, RecursionError):
        raise ApiError("接口未返回有效 JSON") from None
    if not isinstance(result, dict):
        raise ApiError("接口响应结构错误")
    return result


def require_ok(body, action):
    code = body.get("code")
    if type(code) is not int:
        raise ApiError(f"{action}缺少有效业务码")
    if code == 4:
        raise ApiError(f"{action}的登录凭据已失效（业务码 4）", 2)
    if code != 0:
        raise ApiError(f"{action}未成功：{ERR_MSG.get(code, '服务器拒绝操作')}")
    return body


def result_dict(body):
    result = body.get("result")
    if not isinstance(result, dict):
        raise ApiError("接口 result 字段缺失或格式错误")
    return result


def login_credentials(body):
    result = result_dict(body)
    token, uid = result.get("token"), result.get("userId")
    if not isinstance(token, str) or not valid_login_header(token):
        raise ApiError("登录结果缺少有效凭据")
    if type(uid) not in (str, int) or not valid_login_header(str(uid)):
        raise ApiError("登录结果缺少有效用户标识")
    return token, uid


def valid_login_header(value):
    return bool(value.strip()) and value.isprintable() and not any(ord(char) > 255 for char in value)


IDENTITY_FIELDS = (
    ("昵称", ("nickname", "nickName")),
    ("用户名", ("username", "userName")),
    ("显示名称", ("displayName", "display_name")),
    ("公开 UID", ("publicUid", "publicUID", "public_uid", "userId", "uid")),
)


def log_identities(body, secrets):
    result = body.get("result")
    scopes = [body]
    if isinstance(result, dict):
        scopes.insert(0, result)
    nested_scopes = [scope[key] for scope in scopes for key in ("userInfo", "user", "account")
                     if isinstance(scope.get(key), dict)]
    shown = set()
    for label, keys in IDENTITY_FIELDS:
        for scope in nested_scopes + scopes:
            for key in keys:
                value = scope.get(key)
                if type(value) not in (str, int):
                    continue
                text = str(value)
                if (len(text) > 128 or not text.strip() or not text.isprintable() or PHONE.search(text)
                        or text in shown or any(
                            secret == text or (len(secret) >= 6 and secret in text) for secret in secrets
                        )):
                    continue
                shown.add(text)
                log(f"账号{label}：{text}")


class PasswordSession:
    def __init__(self, account, secrets):
        self.cookies = CookieJar()
        self.opener = build_opener(self.cookies)
        self.secrets = secrets
        kind, normalized = parse_account(account.identity)
        secrets.add(normalized)
        body = http_request(LOGIN_URL, headers=_build_sso_headers(), data={
            "type": kind, "account": normalized, "password": account.credential, "clientId": CLIENT_ID,
        }, opener=self.opener)
        self.set_credentials(require_ok(body, "密码登录"))
        log_identities(body, secrets)

    def set_credentials(self, body):
        self.token, self.uid = login_credentials(body)
        self.secrets.add(self.token)
        self.secrets.update(cookie.value for cookie in self.cookies if cookie.value)

    def refresh(self):
        params = {
            "response_type": "code", "client_id": CLIENT_ID,
            "redirect_uri": OAUTH_REDIRECT_URI, "state": "checkin",
            "timestamp": int(time.time() * 1000), "uid": _uuid(),
        }
        body = http_request(AUTHORIZE_URL + "?" + urllib.parse.urlencode(params),
                            method="GET", headers=_build_sso_headers(), opener=self.opener)
        location = result_dict(require_ok(body, "OAuth 授权")).get("location")
        if not isinstance(location, str):
            raise ApiError("OAuth 授权缺少跳转地址")
        try:
            code = urllib.parse.parse_qs(urllib.parse.urlparse(location).query).get("code", [""])[0]
        except ValueError:
            raise ApiError("OAuth 授权地址格式无效") from None
        if not code:
            raise ApiError("OAuth 授权缺少授权码")
        self.secrets.add(code)
        body = http_request(OAUTH_LOGIN_URL, headers=_build_cn_headers(), data={
            "code": code, "clientId": CLIENT_ID, "redirecturi": OAUTH_REDIRECT_URI,
        })
        self.set_credentials(require_ok(body, "OAuth 换取登录态"))
        log_identities(body, self.secrets)

    def request(self, url, action, allow_refresh=True):
        body = http_request(url, headers=_build_cn_headers(self.token, self.uid), data={})
        if allow_refresh and type(body.get("code")) is int and body["code"] == 4:
            began = time.monotonic()
            log("⚠️ 直接登录态失效，开始 OAuth 授权码回退")
            try:
                self.refresh()
            finally:
                log(f"OAuth 授权码回退结束，耗时 {time.monotonic() - began:.2f} 秒")
            body = http_request(url, headers=_build_cn_headers(self.token, self.uid), data={})
        return require_ok(body, action)

    def query(self):
        return self.request(LAST_CHECKIN_URL, QUERY)

    def sign(self):
        return self.request(CHECKIN_URL, SIGN)

    def profile(self):
        return self.request(USER_INFO_URL, PROFILE, allow_refresh=False)


def web_headers(account):
    return {
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Content-Type": "application/json",
        "Origin": WEB_ORIGIN,
        "Referer": WEB_ORIGIN + "/",
        "User-Agent": WEB_UA,
        "Cookie": f"model_token={account.credential}; model_user_id={account.identity}",
        "__CXY_APP_ID_": APP_ID_CN,
        "__CXY_APP_VER_": APP_VER_CN,
        "__CXY_BRAND_": "creality",
        "__CXY_PLATFORM_": "2",
        "__CXY_OS_VER_": "not set",
        "__CXY_OS_LANG_": "0",
        "__CXY_APP_CH_": "nuxt_proxy_pc",
        "__CXY_DUID_": account.device,
        "__CXY_TIMEZONE_": "28800",
        "__CXY_REQUESTID_": _uuid(),
        "__CXY_TOKEN_": account.credential,
        "__CXY_UID_": account.identity,
    }


class CookieSession:
    def __init__(self, account):
        self.account = account
        self.opener = build_opener()

    def request(self, url, action):
        headers = web_headers(self.account)
        body = http_request(url, headers=headers, data={}, opener=self.opener, timeout=20)
        try:
            return require_ok(body, action)
        except ApiError as error:
            if error.exit_code == 2:
                raise ApiError("登录凭据已失效（业务码 4），请重新登录后更新账号变量", 2) from None
            raise

    def query(self):
        return self.request(WEB_CHECK_URL, QUERY)

    def sign(self):
        return self.request(WEB_SIGN_URL, SIGN)


def numeric(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def checkin_state(body, password):
    result = result_dict(body)
    flag = result.get("hasDid")
    if password:
        if type(flag) is bool or (type(flag) is int and flag in (0, 1)):
            return bool(flag)
        raise ApiError("签到状态 hasDid 缺失或格式错误，取消签到")
    if flag is True:
        return True
    last = result.get("lastCheckin")
    day = last.get("checkinDay") if isinstance(last, dict) else None
    today = datetime.now(CHINA_TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    if numeric(day) and 0 <= day < (today + timedelta(days=1)).timestamp():
        return day >= today.timestamp()
    if flag is False and day is None:
        return False
    raise ApiError("服务应答无法确认今日签到状态，取消签到")


def reward_details(body):
    last = result_dict(body).get("lastCheckin") or {}
    if not isinstance(last, dict):
        raise ApiError("签到详情字段格式错误")
    details = []
    days = last.get("continueStep")
    if numeric(days):
        details.append(f"连续签到 {days} 天")
    rewards = last.get("rewards")
    if isinstance(rewards, list):
        for reward in rewards:
            if not isinstance(reward, dict) or not numeric(reward.get("rewardValue")):
                continue
            kind = reward.get("rewardType")
            label = {1: "积分", 2: "经验"}.get(kind, "其他奖励") if numeric(kind) else "其他奖励"
            details.append(f"{label}+{reward['rewardValue']}")
    return details


def profile_details(body, secrets):
    info = result_dict(body).get("userInfo")
    if not isinstance(info, dict):
        raise ApiError("用户信息字段缺失或格式错误")
    log_identities(body, secrets)
    return "，".join(
        f"{label} {info[key]}" for key, label in
        (("kwbeans", "当前总积分"), ("expPoints", "经验值"), ("coin", "创想币"))
        if numeric(info.get(key))
    ) or "身份信息查询成功"


class AccountReport:
    def __init__(self, index):
        self.index = index
        self.started = time.monotonic()
        self.steps = {}
        self.already = False
        self.previewed = False
        self.skipped = False
        self.exit_code = 0

    def begin(self, name, attempt=None):
        suffix = f"（第 {attempt} 次尝试）" if attempt is not None else ""
        log(f"账号 {self.index} · 阶段 {TASK_NAMES.index(name) + 1}/{len(TASK_NAMES)} · {name}{suffix}")
        return time.monotonic()

    def record(self, name, step, started):
        self.steps[name] = Step(step.status, step.detail)
        icon, label = STATUS[step.status]
        log(f"{icon} {name} · {label} · {step.detail} · 耗时 {time.monotonic() - started:.2f} 秒")

    def mark(self, name, status, detail):
        self.record(name, Step(status, detail), self.begin(name))

    def run(self, name, action, attempt=None):
        started = self.begin(name, attempt)
        try:
            step = action()
        except Exception as error:
            if not isinstance(error, ApiError):
                error = ApiError("接口结构或运行异常，详情已脱敏")
            self.record(name, Step("failed", str(error)), started)
            raise error from None
        self.record(name, step, started)
        return step.value

    def finish(self):
        for name in TASK_NAMES:
            if name not in self.steps:
                self.mark(name, "skipped", "前置任务未完成")
        self.elapsed = round(time.monotonic() - self.started, 2)
        counts = {status: sum(step.status == status for step in self.steps.values()) for status in STATUS}
        label = ("失败" if self.exit_code else "离线预演通过" if self.previewed else
                 "已跳过" if self.skipped else "业务成功")
        log(f"账号 {self.index} 统计 · 总任务 {len(self.steps)} · {count_text(counts)} · "
            f"耗时 {self.elapsed:.2f} 秒 · {label}")
        return dict(account=self.index, ok=not self.exit_code and not self.skipped, alreadyComplete=self.already,
                    stages={LEGACY_COUNTS[key]: value for key, value in counts.items()},
                    elapsedSeconds=self.elapsed)


def status_result(session, secrets, password):
    body = session.query()
    signed = checkin_state(body, password)
    log_identities(body, secrets)
    return Step("success", "今日已签到" if signed else "今日未签到", (signed, body))


def reward_result(body):
    return Step("success", "，".join(reward_details(body)) or "接口未提供连续天数或奖励明细")


def run_password(report, account, check_only, secrets):
    def login_step():
        session = PasswordSession(account, secrets)
        return Step("success", "官方密码登录成功", session)

    session = report.run(LOGIN, login_step)
    signed, last = report.run(QUERY, lambda: status_result(session, secrets, password=True))
    report.already = signed
    if check_only:
        report.mark(SIGN, "skipped", "仅查询模式")
    elif signed:
        report.mark(SIGN, "already_complete", "今日已签到，无需重复操作")
    else:
        def sign_step():
            body = session.sign()
            log_identities(body, secrets)
            return Step("success", "签到成功，官方业务码为 0")

        report.run(SIGN, sign_step)

    try:
        report.run(REWARDS, lambda: reward_result(last if signed or check_only else session.query()))
    except ApiError:
        if signed and not check_only:
            raise
        log("⚠️ 奖励或连续签到查询失败，保留已确认的业务结果")
    try:
        report.run(PROFILE, lambda: Step("success", profile_details(session.profile(), secrets)))
    except ApiError:
        log("⚠️ 身份与积分查询失败，保留已确认的业务结果")


def run_cookie(report, account, check_only, secrets, attempts, delay, write_attempts):
    report.mark(LOGIN, "skipped", "使用已有 Cookie 登录态")
    session = CookieSession(account)
    sign_error = None
    for attempt in range(1, attempts + 1):
        try:
            signed, body = report.run(QUERY, lambda: status_result(session, secrets, password=False), attempt)
        except ApiError as error:
            if error.exit_code == 2 or attempt == attempts:
                raise
        else:
            report.already = signed
            if check_only:
                report.mark(SIGN, "skipped", "仅查询模式")
                break
            if signed:
                detail = "复查确认今日已签到" if sign_error else "今日已签到，无需重复操作"
                report.mark(SIGN, "already_complete", detail)
                break
            if sign_error is None:
                def sign_step():
                    if account.identity in write_attempts:
                        raise ApiError("本轮同一 Cookie 账号已有签到请求，仅复查状态")
                    write_attempts.add(account.identity)
                    try:
                        response = session.sign()
                    except ApiError as error:
                        if error.exit_code == 2:
                            write_attempts.remove(account.identity)
                        raise
                    log_identities(response, secrets)
                    return Step("success", "签到成功，官方业务码为 0", response)

                try:
                    body = report.run(SIGN, sign_step, attempt)
                except ApiError as error:
                    if error.exit_code == 2 or attempt == attempts:
                        raise
                    sign_error = error
                else:
                    break
            elif attempt == attempts:
                raise sign_error
        if sign_error:
            log("⚠️ 上次签到结果未确认，后续只复查状态")
        log(f"⚠️ {delay} 秒后复查签到状态（{attempt}/{attempts}）")
        time.sleep(delay)

    result = body.get("result")
    details = reward_details(body) if isinstance(result, dict) and isinstance(result.get("lastCheckin"), dict) else []
    if details:
        report.mark(REWARDS, "success", "，".join(details))
    else:
        report.mark(REWARDS, "skipped", "接口未提供连续天数或奖励明细")
    report.mark(PROFILE, "skipped", "Cookie 流程仅展示签到接口返回的官方身份")


def preview_account(report, account, check_only):
    report.mark(LOGIN, "skipped", "断网预演，无需登录" if account.method == "cookie"
                else "断网预演，未请求密码登录或 OAuth 接口")
    report.mark(QUERY, "skipped", "断网预演，未请求签到状态")
    report.mark(SIGN, "skipped", "仅查询模式" if check_only else "断网预演，未执行签到")
    report.mark(REWARDS, "skipped", "断网预演，未请求奖励明细")
    report.mark(PROFILE, "skipped", "断网预演，未请求账户资料")
    report.previewed = True
    log(f"DRY_RUN_OK · 账号 {report.index} 参数有效，业务未执行")


def password_delay():
    if os.getenv(ENV_RANDOM_SIGNIN, "true").lower() != "true":
        return 0
    try:
        maximum = env_int(ENV_MAX_RANDOM_DELAY, 3600, 0)
    except ApiError:
        maximum = 3600
    return random.randint(0, maximum)


def wait_to_start(seconds, method, index):
    if seconds:
        began = time.monotonic()
        log(f"账号 {index} · 阶段 0 · {method}随机延时 {seconds} 秒")
        if method == "密码账号":
            remaining = seconds
            while remaining:
                log(f"整体随机延时剩余 {remaining} 秒")
                step = min(10, remaining)
                time.sleep(step)
                remaining -= step
        else:
            time.sleep(seconds)
        log(f"账号 {index} · 阶段 0 · 延时结束，耗时 {time.monotonic() - began:.2f} 秒")


def notification_enabled():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch not in ENABLED | {"auto", ""}:
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in ENABLED  # 打包入口可直接传入名单判定结果。
    script = Path(__file__).absolute()
    aliases = {
        script.name, "f9739e4f6c54dce7", "be14b63644299b26",
        "crealitycloud_checkin.py", "scripts/crealitycloud_checkin.py",
        "creality_checkin.py", "scripts/creality_checkin.py",
    }
    for directory in script.parents:
        if directory.name == "scripts":
            relative = script.relative_to(directory).as_posix()
            aliases.update((relative, f"scripts/{relative}"))
    return any(fnmatch.fnmatchcase(alias, selector)
               for selector in re.split(r"[,;\s]+", selection) if selector
               for alias in aliases)


NOTIFY_WORKER = r'''
import asyncio, importlib, importlib.util, inspect, json, os, sys
from pathlib import Path

def find_sender():
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
        if callable(sender):
            return sender
    except (Exception, SystemExit):
        pass
    paths = [Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")]
    custom = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if custom:
        paths.insert(0, Path(custom) / "notify.py")
    for path in paths:
        try:
            if not path.is_file():
                continue
            spec = importlib.util.spec_from_file_location("_creality_qinglong_notify", path)
            module = importlib.util.module_from_spec(spec)
            sys.path.insert(0, str(path.parent))
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                return sender
        except (Exception, SystemExit):
            continue
    return None

async def deliver(pending):
    return await pending

sender = find_sender()
if sender is None:
    sys.exit(3)
try:
    message = json.load(sys.stdin)
    result = sender(message["title"], message["body"])
    if inspect.isawaitable(result):
        result = asyncio.run(deliver(result))
except (Exception, SystemExit):
    sys.exit(4)
sys.exit(4 if result is False else 0)
'''


async def await_notification(pending):
    return await asyncio.wait_for(pending, timeout=30)


def panel_sender():
    api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    if api is None:
        try:
            api = importlib.import_module("QLAPI")
        except (Exception, SystemExit):
            return None
    sender = getattr(api, "systemNotify", None)
    return sender if callable(sender) else None


def notify(body, disabled):
    if disabled:
        return "disabled"
    try:
        if not notification_enabled():
            return "disabled"
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            sender = panel_sender()
            if sender is not None:
                result = sender(TITLE, body)
                if inspect.isawaitable(result):
                    result = asyncio.run(await_notification(result))
                return "failed" if result is False else "sent"
        env = dict(os.environ)
        for name in (ENV_ACCOUNTS, "CREALITY_DEVICE_IDS", ENV_LEGACY_ACCOUNTS,
                     ENV_LEGACY_OPTIONS, ENV_LEGACY_CONFIG):
            env.pop(name, None)
        child = subprocess.run([sys.executable, "-c", NOTIFY_WORKER],
                               input=json.dumps({"title": TITLE, "body": body}, ensure_ascii=False),
                               text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               cwd=Path(__file__).absolute().parent, env=env, timeout=30, check=False)
    except (Exception, SystemExit):
        return "failed"
    return {0: "sent", 3: "unavailable"}.get(child.returncode, "failed")


def count_text(counts):
    return "、".join(f"{label} {counts[key]}" for key, (_, label) in STATUS.items())


def prepare_rows(rows, dry, configuration_error):
    fields = [account_fields(line) for line in rows]
    devices = [line.strip() for line in os.getenv("CREALITY_DEVICE_IDS", "").split("\n") if line.strip()]
    secrets = {DEVICE_DUID, *devices}
    secrets.update(value for _, identity, credential in fields for value in (identity, credential) if value)
    cookie_count = sum(method == "cookie" for method, _, _ in fields)
    cookie_issue = None
    jitter, attempts, retry_delay = 0, 1, 10
    if cookie_count and not configuration_error:
        try:
            if devices and len(devices) != cookie_count:
                raise ApiError("CREALITY_DEVICE_IDS 的非空行数须与 Cookie 账号数相同", 1)
            jitter = env_int("CREALITY_RANDOM_DELAY_MINUTES", 15, 0)
            attempts = env_int("CREALITY_RETRY_ATTEMPTS", 6, 1)
            retry_delay = env_int("CREALITY_RETRY_DELAY", 60, 10)
        except ApiError as error:
            cookie_issue = error
    device_iter = iter(devices)
    entries = []
    for fields_row in fields:
        cookie = fields_row[0] == "cookie"
        device = next(device_iter, "") if cookie else ""
        issue = configuration_error or (cookie_issue if cookie else None)
        account = None
        if issue is None:
            try:
                account = prepare_account(fields_row, dry, device)
                secrets.add(account.device)
            except ApiError as error:
                issue = error
        entries.append((account, issue))
    return entries, secrets, jitter, attempts, retry_delay


def parse_signin_args(args):
    check_only = no_delay = False
    only_id = None
    arguments = iter(args)
    for arg in arguments:
        if arg == "--check":
            check_only = True
        elif arg == "--no-delay":
            no_delay = True
        elif arg == "--account" or arg.startswith("--account="):
            value = next(arguments, "") if arg == "--account" else arg.partition("=")[2]
            if only_id is not None or not value.strip() or value.startswith("--"):
                raise ApiError("--account 需要一个明确的旧账号 ID", 1)
            only_id = value.strip()
        else:
            raise ApiError("签到参数仅支持 --check、--no-delay 和 --account", 1)
    return check_only, no_delay, only_id


def read_legacy_config():
    path_setting = os.getenv(ENV_LEGACY_CONFIG, "").strip()
    if not path_setting:
        return None
    try:
        path = Path(path_setting).expanduser()
        if not path.is_file():
            raise ValueError
        with path.open("rb") as file:
            raw = file.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise ValueError
        config = json.loads(raw)
        if not isinstance(config, dict):
            raise ValueError
        config["random_delay_minutes"] = config.get("random_delay_minutes", 15) or 0
        return config
    except (OSError, ValueError, RecursionError, RuntimeError):
        raise ApiError("无法读取指定的旧 Cookie 单账号 JSON 配置", 1) from None


def legacy_int(options, name, default, minimum):
    value = options.get(name, default)
    if type(value) not in (int, str):
        raise ApiError(f"旧账号的 {name} 必须填写整数", 1)
    try:
        return max(minimum, int(value))
    except ValueError:
        raise ApiError(f"旧账号的 {name} 必须填写整数", 1) from None


def prepare_legacy_account(identity, token, options, dry, secrets):
    # 旧配置中的数值形式用户 ID 会转换为文本，其余凭据必须是字符串。
    identity = str(identity).strip() if type(identity) in (str, int) else ""
    token = token.strip() if isinstance(token, str) else ""
    device = options.get("device_id") or ""
    if not isinstance(device, str):
        raise ApiError("旧账号的 device_id 必须填写文本", 1)
    device = device.strip()
    secrets.update(value for value in (identity, token, device) if value)
    account_id = options.get("id", identity)
    enabled = options.get("enabled", True)
    if (type(account_id) not in (str, int) or not str(account_id).strip()
            or not str(account_id).isprintable() or type(enabled) is not bool):
        raise ApiError("旧账号 ID 或自动签到开关无效", 1)
    legacy = LegacyOptions(
        str(account_id).strip(), enabled,
        legacy_int(options, "random_delay_minutes", 15, 0),
        legacy_int(options, "retry_attempts", 6, 1),
        legacy_int(options, "retry_delay", 60, 10),
    )
    try:
        account = prepare_account(("cookie", identity, token), dry, device)
    except ApiError as issue:
        return ScheduledAccount(issue=issue, legacy=legacy)
    secrets.add(account.device)
    return ScheduledAccount(account=account, legacy=legacy)


def load_legacy_accounts(dry):
    rows = nonempty_rows(os.getenv(ENV_LEGACY_ACCOUNTS, ""))
    option_rows = nonempty_rows(os.getenv(ENV_LEGACY_OPTIONS, ""))
    secrets = set()
    entries = []
    misaligned = bool(option_rows) and len(option_rows) != len(rows)
    if misaligned:
        issue = ApiError("旧账号选项行数须与旧 Cookie 账号行数相同", 1)
        entries.extend(ScheduledAccount(issue=issue) for _ in range(len(rows) or 1))
    for index, line in enumerate(rows):
        identity, _, token = line.partition("|")
        secrets.update(value.strip() for value in (identity, token) if value.strip())
        if misaligned:
            continue
        try:
            try:
                options = json.loads(option_rows[index]) if option_rows else {}
            except (ValueError, RecursionError):
                options = None
            if not isinstance(options, dict):
                raise ApiError("旧账号选项每行须为一个 JSON 对象", 1)
            if options.keys() - {"id", "enabled", "device_id", "random_delay_minutes",
                                 "retry_attempts", "retry_delay"}:
                raise ApiError("旧账号选项包含不支持的字段", 1)
            entries.append(prepare_legacy_account(identity, token, options, dry, secrets))
        except ApiError as issue:
            entries.append(ScheduledAccount(issue=issue))
    try:
        config = read_legacy_config()
        if config is not None:
            entries.append(prepare_legacy_account(config.get("model_user_id"), config.get("model_token"),
                                                  config, dry, secrets))
    except ApiError as issue:
        entries.append(ScheduledAccount(issue=issue))
    return entries, secrets


def order_legacy_accounts(entries, dry, check_only, no_delay):
    if dry or check_only or no_delay:
        return entries
    active = [entry for entry in entries if entry.account and entry.legacy.enabled]
    random.shuffle(active)
    ordered = iter(active)
    return [next(ordered) if entry.account and entry.legacy.enabled else entry for entry in entries]


def empty_task_details():
    return {name: dict.fromkeys(STATUS, 0) for name in ALL_TASKS}


STOCK_URL = WEB_ORIGIN + "/api/rest/lottery/eshop/goods/list"
STOCK_PAGE_SIZE = 20
STOCK_MAX_PAGES = 20
STOCK_ID = re.compile(r"[0-9]{1,24}")
STOCK_LABELS = {
    "in_stock": "有货", "out_of_stock": "缺货", "delisted": "已下架",
    "not_listed": "当前完整目录未找到", "unknown": "未知",
}


def selected_goods():
    tokens = re.split(r"[,\s]+", os.getenv("CREALITY_STOCK_GOODS_IDS", "").strip())
    goods = list(dict.fromkeys(tokens))
    if not 1 <= len(goods) <= 25 or any(not STOCK_ID.fullmatch(x) for x in goods):
        raise ApiError("CREALITY_STOCK_GOODS_IDS 须填写 1 至 25 个数字商品 ID", 1)
    return goods


def stock_page(account, page):
    if env_flag("CREALITY_DRY_RUN"):
        raise ApiError("断网预演禁止业务网络请求")
    body = json.dumps({"page": page, "pageSize": STOCK_PAGE_SIZE}).encode("utf-8")
    request = urllib.request.Request(STOCK_URL, data=body, headers=web_headers(account), method="POST")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), SafeRedirect(),
                                         urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    try:
        with opener.open(request, timeout=20) as response:
            if response.status != 200:
                raise ApiError("商城库存查询 HTTP 响应无效")
            raw = response.read(MAX_RESPONSE + 1)
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
        raise ApiError(f"商城库存查询 HTTP 状态异常：{status}") from None
    except (OSError, http.client.HTTPException, ValueError):
        raise ApiError("商城库存查询网络或 TLS 验证失败") from None
    if len(raw) > MAX_RESPONSE:
        raise ApiError("商城库存响应超出大小限制")
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        raise ApiError("商城库存响应格式无效") from None
    if not isinstance(body, dict):
        raise ApiError("商城库存响应格式无效")
    return result_dict(require_ok(body, STOCK_TASK))


def stock_status(row):
    status, quantity = row.get("stockStatus"), row.get("currentQuanity")
    if type(status) is not int:
        return "unknown", None
    if status == 0:
        return "delisted", None
    if status != 1 or (quantity is not None and (type(quantity) is not int or quantity < 0)):
        return "unknown", None
    return ("in_stock" if quantity is None or quantity > 0 else "out_of_stock"), quantity


def query_stock(account, goods):
    found, seen = {}, set()
    wanted = set(goods)
    total = None
    reliable_total = True
    complete = False
    issue = None
    for page in range(1, STOCK_MAX_PAGES + 1):
        try:
            result = stock_page(account, page)
        except ApiError as error:
            issue = error
            break
        rows, count = result.get("list"), result.get("totalCount")
        if not isinstance(rows, list) or len(rows) > STOCK_PAGE_SIZE:
            issue = ApiError("商城商品列表格式无效")
            break
        if type(count) is not int or count < 0 or (total is not None and total != count):
            reliable_total = False
        total = count if type(count) is int and count >= 0 else None
        current = {}
        for row in rows:
            value = row.get("id") if isinstance(row, dict) else None
            key = str(value) if type(value) in (int, str) else ""
            if not STOCK_ID.fullmatch(key) or key in current or key in seen:
                issue = ApiError("商城目录含无效或重复商品，无法确认未找到的商品")
                break
            current[key] = row
        if issue:
            break
        found.update({key: stock_status(current[key]) for key in wanted & current.keys()})
        seen.update(current)
        if wanted <= found.keys():
            break
        if reliable_total and total == len(seen):
            complete = True
            break
        if not rows:
            break
    fallback = "not_listed" if complete else "unknown"
    results = []
    for goods_id in goods:
        status, quantity = found.get(goods_id, (fallback, None))
        results.append({"id": goods_id, "status": status, "quantity": quantity})
    if issue is None and any(row["status"] == "unknown" for row in results):
        issue = ApiError("目录分页或库存状态不完整，未确认的商品标记为未知")
    return results, issue


def stock_main():
    started = time.monotonic()
    start_time = datetime.now(CHINA_TZ).isoformat(timespec="seconds")
    dry, invalid_dry = False, False
    configuration_error = None
    rows = [account_fields(line) for line in load_rows()]
    cookie_count = sum(method == "cookie" for method, _, _ in rows)
    devices = [line.strip() for line in os.getenv("CREALITY_DEVICE_IDS", "").split("\n") if line.strip()]
    try:
        dry = env_flag("CREALITY_DRY_RUN")
    except ApiError as error:
        invalid_dry, configuration_error = True, error
    try:
        if configuration_error:
            raise configuration_error
        if sys.argv[1:] != ["--stock"]:
            raise ApiError("--stock 须独立使用", 1)
        goods = selected_goods()
        if not cookie_count:
            raise ApiError("商城库存模式需要 model_user_id|model_token 格式的 Cookie 账号", 1)
        if devices and len(devices) != cookie_count:
            raise ApiError("CREALITY_DEVICE_IDS 的非空行数须与 Cookie 账号数相同", 1)
    except ApiError as error:
        configuration_error = error
    run_label = "配置无效" if invalid_dry else "离线预演" if dry else "只读查询"
    log(f"========== 创想云商城库存 ========== · 模式：{run_label}")
    log(f"开始时间：{start_time}（北京时间）")
    log(f"账号总数：{len(rows)}")
    task_details = empty_task_details()
    counts = task_details[STOCK_TASK]
    results, details = [], []
    exit_code = 1 if configuration_error else 0
    if configuration_error:
        counts["failed"] += 1
        details.append(f"配置错误：{configuration_error}")
    else:
        devices = iter(devices)
        for index, fields in enumerate(rows, 1):
            began = time.monotonic()
            result = {"account": index, "goods": []}
            status = "skipped" if dry or fields[0] != "cookie" else "success"
            log(f"---------- 账号 {index}/{len(rows)} ----------")
            log(f"账号 {index} · 阶段 1/1 · {STOCK_TASK}")
            try:
                if fields[0] != "cookie":
                    line = "跳过密码账号，商城库存模式只使用现有 Cookie"
                else:
                    account = prepare_account(fields, dry, next(devices, ""))
                    if dry:
                        line = "DRY_RUN_OK：已校验商品及凭据格式，跳过库存请求"
                    else:
                        result["goods"], issue = query_stock(account, goods)
                        line = "；".join(f"商品 {row['id']} {STOCK_LABELS[row['status']]}"
                                       + (f"，数量 {row['quantity']}" if row["quantity"] is not None else "")
                                       for row in result["goods"])
                        if issue:
                            status = "failed"
                            exit_code = max(exit_code, issue.exit_code)
                            line += f"；{issue}"
            except ApiError as error:
                status, line = "failed", str(error)
                exit_code = max(exit_code, error.exit_code)
            result["status"] = status
            results.append(result)
            counts[status] += 1
            icon, label = STATUS[status]
            detail = f"账号 {index} · {label} · {line}"
            details.append(detail)
            elapsed = time.monotonic() - began
            log(f"{icon} {STOCK_TASK} · {detail} · 耗时 {elapsed:.2f} 秒")
            log(f"账号 {index} 统计 · 总任务 1 · {count_text({key: int(key == status) for key in STATUS})}"
                f" · 耗时 {elapsed:.2f} 秒")
    status = ("configuration-error" if configuration_error else
              "partial-failure" if exit_code and counts["success"] else "failure" if exit_code else
              "dry-run" if dry else "success")
    body = [
        f"账号总数 {len(rows)}，成功 {counts['success']}，跳过 {counts['skipped']}，"
        f"失败 {sum(result['status'] == 'failed' for result in results)}",
        *(f"{name} · {count_text(values)}" for name, values in task_details.items()),
        *details,
    ]
    log("---------- 任务统计 ----------")
    for line in body:
        log(line)
    log(f"子任务统计 · 总任务 {sum(counts.values())} · {count_text(counts)}")
    footer, _ = random_text(dry_run=dry or invalid_dry or bool(configuration_error), timeout=3.0)
    delivery = notify("\n".join([*body, footer]), dry or invalid_dry)
    finished = datetime.now(CHINA_TZ).isoformat(timespec="seconds")
    elapsed = round(time.monotonic() - started, 2)
    log(f"完成时间：{finished}（北京时间） · 总耗时 {elapsed:.2f} 秒 · 退出码 {exit_code}")
    log(f"最终状态：{status} · 通知：{delivery}")
    summary = dict(task=LEGACY_TITLE, mode="stock", status=status, dry_run=dry, exit_code=exit_code,
                   accounts_total=len(rows), accounts_success=counts["success"],
                   accounts_failed=sum(result["status"] == "failed" for result in results),
                   accounts_skipped=counts["skipped"],
                   task_details=task_details, results=results, notification=delivery,
                   startTime=start_time, finishTime=finished,
                   elapsedSeconds=elapsed)
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code


def main():
    if "--stock" in sys.argv[1:]:
        return stock_main()
    started = time.monotonic()
    start_time = datetime.now(CHINA_TZ).isoformat(timespec="seconds")
    configuration_error = None
    dry, invalid_dry = False, False
    check_only = no_delay = False
    only_id = None
    try:
        dry = env_flag("CREALITY_DRY_RUN")
    except ApiError as error:
        invalid_dry, configuration_error = True, error
    if configuration_error is None:
        try:
            cli_check, no_delay, only_id = parse_signin_args(sys.argv[1:])
            check_only = env_flag("CREALITY_CHECK_ONLY") or cli_check
        except ApiError as error:
            configuration_error = error

    rows = [] if only_id is not None else load_rows()
    canonical, secrets, jitter, attempts, retry_delay = prepare_rows(rows, dry, configuration_error)
    legacy_entries = []
    if configuration_error is None:
        legacy_entries, legacy_secrets = load_legacy_accounts(dry)
        secrets.update(legacy_secrets)
        if only_id is not None:
            legacy_entries = [entry for entry in legacy_entries
                              if entry.legacy and entry.legacy.account_id == only_id]
            if len(legacy_entries) != 1:
                configuration_error = ApiError("--account 未匹配到唯一的旧 Cookie 账号", 1)
                legacy_entries = []
        elif not canonical and not legacy_entries:
            configuration_error = ApiError("缺少账号，请设置 CREALITY_ACCOUNTS 或迁移旧 Cookie 配置", 1)
    entries = [ScheduledAccount(account, issue) for account, issue in canonical]
    entries.extend(order_legacy_accounts(legacy_entries, dry, check_only, no_delay))

    mode = "dry-run" if dry else "live"
    print(f"========== {TITLE} ==========", flush=True)
    log(f"开始时间：{start_time}（北京时间）")
    label = "配置无效" if invalid_dry else "离线预演" if dry else "正式运行"
    log(f"运行模式：{label} · {'仅查询' if check_only else '查询并签到'}")
    log(f"账号总数：{len(entries)}")
    if configuration_error:
        log(f"❌ 配置错误 · {configuration_error}")
    exit_code = 1 if configuration_error else 0
    task_details = empty_task_details()
    if configuration_error and not entries:
        task_details[PARAMS]["failed"] = 1
    account_counts = {"success": 0, "skipped": 0, "failed": 0}
    summaries, results = [], []
    delayed = set()
    write_attempts = set()
    previews = 0
    only_config_issues = True
    for index, entry in enumerate(entries, 1):
        account, issue, legacy = entry.account, entry.issue, entry.legacy
        report = AccountReport(index)
        log(f"---------- 账号 {index}/{len(entries)} ----------")
        if legacy and not legacy.enabled:
            report.skipped = True
            report.mark(PARAMS, "skipped", "旧 Cookie 账号未启用自动签到")
        elif issue:
            report.mark(PARAMS, "failed", str(issue))
            report.exit_code = 1
        else:
            only_config_issues = False
            method = ("旧 Cookie 账号" if legacy else
                      "密码账号" if account.method == "password" else "Cookie 账号")
            report.mark(PARAMS, "success", f"{method}格式有效")
            try:
                if dry:
                    preview_account(report, account, check_only)
                else:
                    if not check_only and not no_delay:
                        if method not in delayed:
                            seconds = (password_delay() if account.method == "password" else
                                       random.randint(0, (legacy.jitter if legacy else jitter) * 60))
                            wait_to_start(seconds, method, index)
                            delayed.add(method)
                        elif account.method == "password":
                            delay = random.uniform(10, 30)
                            log(f"账号 {index} · 阶段 0 · 密码账号间随机等待 {delay:.1f} 秒")
                            time.sleep(delay)
                        elif legacy:
                            wait_to_start(random.randint(180, 720), "旧 Cookie 账号间错峰", index)
                    if account.method == "password":
                        run_password(report, account, check_only, secrets)
                    else:
                        run_cookie(report, account, check_only, secrets,
                                   legacy.attempts if legacy else attempts,
                                   legacy.retry_delay if legacy else retry_delay, write_attempts)
            except ApiError as error:
                report.exit_code = 1 if account.method == "password" else error.exit_code
                log(f"❌ 账号 {index} · {error}")
            except Exception:
                report.exit_code = 1 if account.method == "password" else 3
                failed_step = next((name for name in TASK_NAMES if name not in report.steps), QUERY)
                report.mark(failed_step, "failed", "运行异常，详情已脱敏")

        exit_code = max(exit_code, report.exit_code)
        account_counts["failed" if report.exit_code else "skipped" if dry or report.skipped else "success"] += 1
        previews += int(report.previewed)
        results.append(report.finish())
        for name, step in report.steps.items():
            task_details[name][step.status] += 1
        summaries.append(f"账号 {index} · " + "；".join(f"{name}：{report.steps[name].detail}" for name in TASK_NAMES))

    if not exit_code and not (previews or account_counts["success"]):
        configuration_error = ApiError("没有已启用的账号可执行，请检查旧账号自动签到开关", 1)
        task_details[PARAMS]["failed"] += 1
        exit_code = 1
    if exit_code:
        status = "configuration-error" if only_config_issues else (
            "partial-failure" if account_counts["success"] or account_counts["skipped"] else "failure"
        )
    else:
        status = "dry-run" if dry else "success"
    status_label = {
        "configuration-error": "账号或运行配置无效", "partial-failure": "部分账号失败",
        "failure": "业务失败", "dry-run": "离线预演通过",
        "success": "已执行账号业务成功" if account_counts["skipped"] else "全部账号业务成功",
    }[status]

    body = [
        f"账号总数 {len(entries)}，成功 {account_counts['success']}，"
        f"跳过 {account_counts['skipped']}，失败 {account_counts['failed']}",
        *(f"{name} · {count_text(counts)}" for name, counts in task_details.items()),
    ]
    if configuration_error:
        body.append(f"配置错误 · {configuration_error}")
    body.extend(summaries)
    counts = {key: sum(task[key] for task in task_details.values()) for key in STATUS}
    log("---------- 任务统计 ----------")
    for line in body:
        log(line)
    log(f"子任务统计 · 总任务 {sum(counts.values())} · {count_text(counts)}")
    footer, _ = random_text(dry_run=dry or invalid_dry or bool(configuration_error), timeout=3.0)
    notification = notify("\n".join([*body, footer]), dry or invalid_dry)
    notification_label = {"disabled": "未启用或脚本未入选", "sent": "已调用",
                          "unavailable": "⚠️ 未找到通知接口", "failed": "⚠️ 通知调用失败"}[notification]
    log(f"通知状态：{'跳过（离线预演）' if dry else notification_label}")
    finish_time = datetime.now(CHINA_TZ).isoformat(timespec="seconds")
    elapsed = round(time.monotonic() - started, 2)
    log(f"完成时间：{finish_time}（北京时间） · 总耗时 {elapsed:.2f} 秒 · 退出码 {exit_code}")
    log(f"最终状态：{status_label}")
    # 原 success 字段在预演时统计通过参数校验的账号，业务统计使用 accounts_success。
    summary = dict(
        task=LEGACY_TITLE, mode=mode, status=status, accounts=len(entries),
        success=account_counts["success"] + previews, failed=account_counts["failed"],
        stages={LEGACY_COUNTS[key]: value for key, value in counts.items()}, results=results,
        startTime=start_time, finishTime=finish_time, elapsedSeconds=elapsed,
        notification=notification, exitCode=exit_code, dry_run=dry, exit_code=exit_code,
        accounts_total=len(entries), task_details=task_details,
        **{f"accounts_{key}": count for key, count in account_counts.items()},
    )
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
