#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: AStudio 每日登录积分观测
# cron: 17 9 * * *
"""AStudio（科大讯飞 Astron Studio）每日登录积分观测独立维护版。

来源：L0NE-6/AStudio-Daily（MIT），原路径 astudio_daily.py。
领取协议参照同源 tests/test_astudio_daily.py。
默认模式沿用会员与积分汇总接口触发活跃，并在前后回读余额。
ASTUDIO_TASK=claim 显式启用 AStudio 3.6.0 登录及每日奖励领取协议；只处理
DAILY_REWARD_DIALOG。领取确认和余额增长分别记录。
ASTUDIO_TASK=query 或 --query 只读活动配置和余额；--query 优先于领取模式。
原排程为每天 09:17，青龙按配置的时区解释 cron。

在本人浏览器登录 https://agent.xfyun.cn/xingchen-studio/，从开发者工具的
应用或存储面板复制同一账号的 token、account_id 和可选的 ssoSessionId。
ASTUDIO_COOKIES 每个非空行一个账号，支持完整 Cookie、管道格式
备注|token|account_id[|ssoSessionId]、每行一个 JSON 对象，或整段 JSON 数组。
Cookie 按第一个等号拆分键值；管道格式仅拆前三个竖线。复杂值可使用 JSON。
ASTUDIO_ACCOUNT_FILE 可显式指定同格式的账号文件，不自动查找文件。
ASTUDIO_WAIT_SECONDS、ASTUDIO_TIMEOUT、ASTUDIO_PROXY 分别控制等待、超时与代理。
ASTUDIO_CLIENT_TYPE 可覆盖 3.6.0 领取模式的客户端类型。
ASTUDIO_DRY_RUN=1 仅离线校验配置和列出动作，通知也仅模拟。
青龙通知通过 QINGLONG_NOTIFY 和 QINGLONG_NOTIFY_SCRIPTS 选择；
--no-notify 关闭本轮通知。--only 支持按序号或范围选择账号。

MIT License

Copyright (c) 2026 L0NE-6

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
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = 'AStudio 每日登录积分观测'
_QL_LOG_MODE_VARS = ('ASTUDIO_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('',), ('accountCount',))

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
import datetime
import fnmatch
import json
import math
import os
import re
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from decimal import Decimal, DecimalException
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None  # type: ignore

TITLE = "AStudio 每日登录积分观测"
CATALOG_ID = "56e1597cff520f65"
VERSION = "1.2.0-maintained"
ACCOUNT_API_BASE = "https://agent.xfyun.cn/xingchen-studio/"
PLAN_CONFIG_PATH = "membership/plan-config"
POINTS_BALANCE_PATH = "points/balance"
MEMBERSHIP_ME_PATH = "membership/me"
POINTS_SUMMARY_PATH = "points/summary"
INIT_APP_PATH = "tenant-app/v2/init-app"
PENDING_PATH = "client-popups/pending"
COMPLETE_PATH = "client-popups/complete"
STUDIO_VERSION = "3.6.0"
DEFAULT_TIMEOUT = 20
DEFAULT_WAIT_SECONDS = 2.5
USER_AGENT = "undici"
PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+?86[- ]?)?(1[3-9]\d{9})(?!\d)")
FALSE_FLAGS = {"0", "false", "no", "off", "关闭", "否"}
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
BJ = datetime.timezone(datetime.timedelta(hours=8))


class AStudioError(Exception):
    """AStudio Daily 的受控错误基类。"""


class AccountConfigError(AStudioError):
    """账号配置格式错误。"""


class SessionExpired(AStudioError):
    """网页会话失效，需要重新获取 Cookie。"""


class APIError(AStudioError):
    """HTTP、JSON 信封或业务字段错误。"""


@dataclass(frozen=True)
class Account:
    name: str
    token: str
    account_id: str
    sso_session_id: str = ""

    @property
    def cookie_header(self) -> str:
        parts: List[str] = []
        if self.sso_session_id:
            parts.append("ssoSessionId=%s" % self.sso_session_id)
            parts.append("sso_sessionid=%s" % self.sso_session_id)
        if self.account_id:
            parts.append("account_id=%s" % self.account_id)
        if self.token:
            parts.append("token=%s" % self.token)
        return "; ".join(parts)

    @property
    def fingerprint(self) -> Tuple[str, str]:
        return (self.token, self.account_id)


@dataclass(frozen=True)
class AccountEntry:
    account: Optional[Account] = None
    error: str = ""


@dataclass
class Balance:
    total: Optional[Decimal]
    activity: Optional[Decimal] = None
    activity_next_expire: Optional[str] = None
    spark_total: Optional[Decimal] = None


@dataclass
class StageStat:
    total: int = 0
    success: int = 0
    alreadyComplete: int = 0
    skipped: int = 0
    failure: int = 0


@dataclass
class AccountResult:
    index: int
    identity: str
    status: str
    message: str
    delta: Optional[Decimal] = None
    plan_name: str = ""
    spark_delta: Optional[Decimal] = None
    claimed_rewards: int = 0
    stats: StageStat = field(default_factory=StageStat)
    elapsed_seconds: float = 0.0


def now_bj() -> datetime.datetime:
    return datetime.datetime.now(BJ)


def clock() -> str:
    return now_bj().strftime("%Y-%m-%d %H:%M:%S%z")


def print_safe(text: str) -> None:
    try:
        _ql_log_print(text, flush=True)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
        safe_text = text.encode(encoding, errors="replace").decode(
            encoding, errors="replace"
        )
        _ql_log_print(safe_text, flush=True)


def log(message: str) -> None:
    print_safe("[%s] %s" % (now_bj().strftime("%H:%M:%S"), message))


def env_text(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def public_text(value: Any, account: Account) -> str:
    """Allow public scalar fields while suppressing credential echoes and phones."""
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return ""
    text = str(value)
    if (
        not text.strip()
        or PHONE_PATTERN.search(text)
        or re.search(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", text)
    ):
        return ""
    for secret in (account.token, account.account_id, account.sso_session_id):
        if secret and (secret == text or (len(secret) >= 6 and secret in text)):
            return ""
    if re.search(r"(?i)\b(?:cookie|token|account_id|session|ssosessionid|signature|deviceid)\s*[:=]", text):
        return ""
    return text


def balance_value(value: Any, allow_negative: bool = False) -> Optional[Decimal]:
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        return None
    try:
        number = Decimal(str(value))
    except DecimalException:
        return None
    if not number.is_finite() or (number < 0 and not allow_negative):
        return None
    return number if abs(number.adjusted()) <= 100 else None


def activity_enabled(value: Any) -> bool:
    if value is False or (isinstance(value, (int, float)) and value == 0):
        return False
    return not (isinstance(value, str) and value.strip().lower() in FALSE_FLAGS)


def format_decimal(value: Optional[Decimal]) -> str:
    if value is None:
        return "-"
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def split_account_entries(raw: str) -> List[str]:
    text = (raw or "").strip()
    if not text:
        return []
    if text.startswith("["):
        try:
            payload = json.loads(text)
        except (ValueError, RecursionError):
            raise AccountConfigError("账号 JSON 格式错误") from None
        if not isinstance(payload, list):
            raise AccountConfigError("账号 JSON 顶层必须是数组")
        return [json.dumps(item, ensure_ascii=False) for item in payload]
    entries: List[str] = []
    for line in re.split(r"\r?\n", text):
        entry = line.strip().strip('"').strip("'")
        if entry and not entry.startswith("#"):
            entries.append(entry)
    return entries


def parse_cookie_header(cookie: str, name: str = "") -> Account:
    values: Dict[str, str] = {}
    for part in cookie.split(";"):
        if "=" not in part:
            continue
        key, value = part.split("=", 1)
        normalized = key.strip().lower()
        if normalized in {
            "token",
            "account_id",
            "accountid",
            "sso_sessionid",
            "ssosessionid",
            "sso_session_id",
        }:
            values[normalized] = value.strip()
    token = values.get("token", "")
    account_id = values.get("account_id", "") or values.get("accountid", "")
    sso_session_id = (
        values.get("sso_sessionid", "")
        or values.get("ssosessionid", "")
        or values.get("sso_session_id", "")
    )
    if not token or not account_id:
        raise AccountConfigError("Cookie 必须包含 token 和 account_id")
    return Account(
        name=name.strip(),
        token=token,
        account_id=account_id,
        sso_session_id=sso_session_id,
    )


def account_from_json_object(
    payload: Dict[str, Any], fallback_name: str = ""
) -> Account:
    session = payload.get("session")
    session_value = session if isinstance(session, dict) else {}

    def pick(*keys: str) -> str:
        for key in keys:
            value = payload.get(key)
            if value is None:
                value = session_value.get(key)
            if value is None:
                continue
            text = str(value).strip()
            if text:
                return text
        return ""

    token = pick("token", "sessionToken")
    account_id = pick("accountId", "account_id")
    sso_session_id = pick("ssoSessionId", "sso_sessionid")
    name = pick("name") or fallback_name
    if not token or not account_id:
        raise AccountConfigError(
            "JSON 账号必须包含 token 与 accountId/session.accountId"
        )
    return Account(
        name=name.strip(),
        token=token,
        account_id=account_id,
        sso_session_id=sso_session_id,
    )


def parse_account_entry(entry: str, index: int) -> Account:
    text = entry.strip()
    if text.startswith("{"):
        try:
            payload = json.loads(text)
        except (ValueError, RecursionError):
            raise AccountConfigError("第 %d 个账号 JSON 错误" % index) from None
        if not isinstance(payload, dict):
            raise AccountConfigError("第 %d 个账号 JSON 必须是对象" % index)
        return account_from_json_object(payload)
    if re.match(r"^[^=;|]+=", text):
        try:
            return parse_cookie_header(text)
        except AccountConfigError:
            if "|" not in text:
                raise
    if "|" in text:
        # 仅按前 3 个竖线拆分，保留 sso 字段后续原文
        parts = text.split("|", 3)
        if len(parts) < 3:
            raise AccountConfigError(
                "第 %d 个账号格式应为 备注|token|account_id|sso_session_id" % index
            )
        name = parts[0].strip()
        token = parts[1].strip()
        account_id = parts[2].strip()
        sso_session_id = parts[3].strip() if len(parts) > 3 else ""
        if not token or not account_id:
            raise AccountConfigError("第 %d 个账号缺少 token 或 account_id" % index)
        return Account(
            name=name,
            token=token,
            account_id=account_id,
            sso_session_id=sso_session_id,
        )
    return parse_cookie_header(text)


def parse_accounts(raw: str) -> List[AccountEntry]:
    entries = []
    for index, entry in enumerate(split_account_entries(raw), 1):
        try:
            account = parse_account_entry(entry, index)
            for value in (account.token, account.account_id, account.sso_session_id):
                if re.search(r"[;\x00-\x1f\x7f-\x9f]", value):
                    raise AccountConfigError("凭据包含无效的 Cookie 字符")
                value.encode("latin-1")
        except (AccountConfigError, UnicodeEncodeError):
            entries.append(AccountEntry(error="第 %d 项凭据格式无效，请核对 token 和 account_id" % index))
        else:
            entries.append(AccountEntry(account))
    return entries


def load_accounts() -> List[AccountEntry]:
    entries: List[AccountEntry] = []
    sources = [("ASTUDIO_COOKIES", env_text("ASTUDIO_COOKIES"))]
    configured_path = env_text("ASTUDIO_ACCOUNT_FILE")
    if configured_path:
        try:
            file_text = Path(configured_path).read_text(encoding="utf-8")
        except (OSError, UnicodeError, ValueError):
            entries.append(AccountEntry(error="无法读取 ASTUDIO_ACCOUNT_FILE，请核对文件及编码"))
        else:
            sources.append(("ASTUDIO_ACCOUNT_FILE", file_text))

    seen: Set[Tuple[str, str]] = set()
    for source, raw in sources:
        try:
            parsed = parse_accounts(raw)
        except AccountConfigError:
            entries.append(AccountEntry(error="%s 的账号数组格式无效" % source))
            continue
        for entry in parsed:
            if entry.account is not None:
                fingerprint = entry.account.fingerprint
                if fingerprint in seen:
                    continue
                seen.add(fingerprint)
            entries.append(entry)
    if not entries:
        raise AccountConfigError(
            "未配置账号，请设置 ASTUDIO_COOKIES 或显式设置 ASTUDIO_ACCOUNT_FILE"
        )
    return entries


def parse_only(value: str, account_count: int) -> Set[int]:
    selected: Set[int] = set()
    for chunk in value.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        try:
            if "-" in chunk:
                start, end = sorted(int(part) for part in chunk.split("-", 1))
            else:
                start = end = int(chunk)
        except ValueError:
            raise AccountConfigError("--only 必须使用账号序号或范围") from None
        if start < 1 or end > account_count:
            raise AccountConfigError("--only 超出账号范围 1..%d" % account_count)
        selected.update(range(start, end + 1))
    if not selected:
        raise AccountConfigError("--only 不能为空")
    return selected


class AStudioClient:
    def __init__(
        self,
        proxy: str = "",
        timeout: int = DEFAULT_TIMEOUT,
        wait_seconds: float = DEFAULT_WAIT_SECONDS,
        claim: bool = False,
        client_type: str = "",
    ) -> None:
        if requests is None:
            raise APIError("缺少公开依赖 requests，请在青龙依赖管理中安装")
        self.proxy = proxy
        self.timeout = timeout
        self.wait_seconds = wait_seconds
        self.headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
        if claim:
            self.headers.update({
                "User-Agent": "AStudio/%s" % STUDIO_VERSION,
                "studioVersion": STUDIO_VERSION,
                "clientType": client_type or ("22" if sys.platform == "darwin" else "21"),
            })

    def request(
        self, account: Account, method: str, path: str,
        body: Optional[Dict[str, Any]] = None, allow_null: bool = False,
    ) -> Any:
        headers = {**self.headers, "Cookie": account.cookie_header}
        options: Dict[str, Any] = {}
        if body is not None:
            options["json"] = body
        # Each request starts with only the explicitly configured account cookies.
        try:
            with requests.Session() as session:
                if self.proxy:
                    session.proxies.update({"http": self.proxy, "https": self.proxy})
                response = session.request(
                    method, ACCOUNT_API_BASE + path, headers=headers,
                    timeout=self.timeout, allow_redirects=False, **options,
                )
        except requests.exceptions.Timeout:
            raise APIError("%s 请求超时" % path) from None
        except (requests.RequestException, ValueError, OverflowError):
            raise APIError("%s 网络请求失败" % path) from None

        status = response.status_code
        if status in (401, 403):
            raise SessionExpired("AStudio 会话已失效，请重新获取 Cookie")
        try:
            payload = json.loads(response.text, parse_float=Decimal)
        except (ValueError, TypeError, RecursionError):
            raise APIError("%s 未返回有效 JSON（HTTP %d）" % (path, status)) from None
        if not isinstance(payload, dict):
            raise APIError("%s 返回的 JSON 顶层不是对象（HTTP %d）" % (path, status))

        code = payload.get("code")
        if not (200 <= status < 300 and payload.get("flag") is True and str(code) == "0"):
            relogin = any(
                isinstance(payload.get(key), str) and "重新登录" in payload[key]
                for key in ("desc", "message", "msg")
            )
            if str(code) == "80000" or relogin:
                raise SessionExpired("AStudio 会话已失效，请重新获取 Cookie")
            raise APIError("%s 未通过业务成功校验（HTTP %d）" % (path, status))
        if "data" not in payload or (payload["data"] is None and not allow_null):
            raise APIError("%s 返回的数据不完整" % path)
        return payload["data"]

    def account_object(self, account: Account, path: str, method: str = "GET") -> Dict[str, Any]:
        data = self.request(account, method, path)
        if not isinstance(data, dict):
            raise APIError("%s 返回的数据不是对象" % path)
        return data

    def balance(self, account: Account, require_total: bool) -> Balance:
        data = self.account_object(account, POINTS_BALANCE_PATH)
        total = balance_value(data.get("totalBalance"), allow_negative=require_total)
        spark = balance_value(data.get("sparkTotalBalance"), allow_negative=require_total)
        activity = balance_value(data.get("activityBalance"), allow_negative=require_total)
        if require_total:
            for field_name, number in (
                ("sparkTotalBalance", spark), ("activityBalance", activity)
            ):
                if data.get(field_name) is not None and number is None:
                    raise APIError("%s 不是有效积分余额" % field_name)
        if total is None and (require_total or spark is None):
            raise APIError("points/balance 缺少可读的积分余额")
        expiry = data.get("activityNextExpireTime")
        if isinstance(expiry, str) and re.fullmatch(
            r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?", expiry
        ):
            expiry_text = public_text(expiry, account)
        elif isinstance(expiry, int) and 946684800 <= expiry <= 4102444800000:
            expiry_text = public_text(expiry, account)
        else:
            expiry_text = ""
        return Balance(total, activity, expiry_text, spark)

    def init_app(self, account: Account) -> Dict[str, Any]:
        data = self.account_object(account, INIT_APP_PATH, "POST")
        if data.get("banned") is True:
            raise APIError("AStudio 账号已被封禁，停止领取")
        if data.get("banned") is not False:
            raise APIError("初始化登录缺少明确的账号状态")
        return data

    def pending_rewards(self, account: Account) -> List[Tuple[int, str]]:
        data = self.request(account, "GET", PENDING_PATH)
        items = data.get("popups") if isinstance(data, dict) else data
        if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
            raise APIError("待领取弹窗数据不是有效列表")
        rewards: Dict[Tuple[int, str], None] = {}
        for item in items:
            if item.get("componentType") != "DAILY_REWARD_DIALOG":
                continue
            popup_id = item.get("popupId")
            instance = item.get("instanceKey")
            if isinstance(popup_id, str) and re.fullmatch(r"[0-9]{1,18}", popup_id):
                popup_id = int(popup_id)
            if (
                type(popup_id) is not int
                or popup_id <= 0
                or not isinstance(instance, str)
                or not instance.strip()
            ):
                raise APIError("每日登录奖励缺少有效的领取标识")
            rewards[(popup_id, instance)] = None
        return list(rewards)

    def complete_reward(self, account: Account, popup_id: int, instance: str) -> None:
        self.request(account, "POST", COMPLETE_PATH, {
            "popupId": popup_id, "instanceKey": instance, "completed": True,
        }, allow_null=True)


def balance_detail(balance: Balance) -> str:
    parts = ["通用积分=%s" % format_decimal(balance.total)]
    if balance.activity is not None:
        parts.append("活动积分=%s" % format_decimal(balance.activity))
    if balance.spark_total is not None:
        parts.append("星火积分=%s" % format_decimal(balance.spark_total))
    if balance.activity_next_expire:
        parts.append("活动积分到期=%s" % balance.activity_next_expire)
    return "；".join(parts)


def account_result(index: int) -> AccountResult:
    label = "账号%d" % index
    return AccountResult(index=index, identity=label, status="failure", message="")


def record_identity(result: AccountResult, data: Any, account: Account) -> None:
    if not isinstance(data, dict):
        return
    plan_name = public_text(data.get("planName"), account)
    if plan_name and not result.plan_name:
        result.plan_name = plan_name
        log("  公开套餐名：%s" % plan_name)
    for key in (
        "nickname", "userName", "username", "displayName", "name", "publicUid", "publicUID"
    ):
        identity = public_text(data.get(key), account)
        if identity:
            if result.identity != identity:
                result.identity = identity
                log("  公开身份：%s" % identity)
            break


@contextmanager
def stage(stats: StageStat, label: str):
    log("阶段 %s：开始" % label)
    started = time.monotonic()
    status, detail = "success", "完成"

    def finish(outcome: str, message: str) -> None:
        nonlocal status, detail
        status, detail = outcome, message

    try:
        yield finish
    except (AStudioError, DecimalException) as error:
        finish("failure", str(error) if isinstance(error, AStudioError) else "无法比较积分余额")
        raise
    finally:
        stats.total += 1
        setattr(stats, status, getattr(stats, status) + 1)
        log("阶段 %s：%s %s（%.2f秒）" % (
            label, ICONS[status], detail, time.monotonic() - started,
        ))


def run_account_dry(result: AccountResult, mode: str) -> None:
    with stage(result.stats, "1/2 校验凭据字段") as finish:
        finish("success", "通过")
    with stage(result.stats, "2/2 断网预演动作清单") as finish:
        actions = ["GET " + PLAN_CONFIG_PATH]
        if mode == "query":
            actions.append("GET " + POINTS_BALANCE_PATH + "（仅查询）")
        else:
            actions.append("GET " + POINTS_BALANCE_PATH + "（签到前）")
            if mode == "claim":
                actions.extend([
                    "POST " + INIT_APP_PATH + "（初始化登录）",
                    "GET " + PENDING_PATH + "（读取待领取项）",
                    "POST " + COMPLETE_PATH + "（仅提交每日登录奖励）",
                ])
            else:
                actions.extend(["GET " + MEMBERSHIP_ME_PATH, "GET " + POINTS_SUMMARY_PATH])
            actions.extend(["等待 ASTUDIO_WAIT_SECONDS", "GET " + POINTS_BALANCE_PATH + "（签到后）"])
        for action in actions:
            log("  · %s" % action)
        finish("skipped", "已列出，未发起网络请求")
    result.status = "dry-run"
    result.message = "断网预演通过；未声明业务成功"


def run_account(result: AccountResult, account: Account, client: AStudioClient, mode: str) -> None:
    claim = mode == "claim"
    with stage(result.stats, "1/4 读取活动配置") as finish:
        config = client.account_object(account, PLAN_CONFIG_PATH)
        login_flag = config.get("dailyLoginEnabled")
        enabled = login_flag is not False if claim else activity_enabled(login_flag)
        record_identity(result, config, account)
        finish("success", "每日登录活动=%s" % ("启用" if enabled else "未启用"))

    query = mode == "query"
    with stage(result.stats, "2/4 查询余额" if query else "2/4 读取签到前余额") as finish:
        if query or enabled:
            before = client.balance(account, require_total=mode == "daily")
            finish("success", balance_detail(before))
        else:
            finish("skipped", "活动未启用")

    if query or not enabled:
        reason = "仅查询模式" if query else "活动未启用"
        with stage(result.stats, "3/4 会话活跃或奖励领取") as finish:
            finish("skipped", reason)
        with stage(result.stats, "4/4 余额复查") as finish:
            finish("skipped", reason)
        result.status = "success" if query else "skipped"
        result.message = "查询完成" if query else "当前没有启用每日登录积分活动"
        return

    touch_failures = 0
    claim_failed = False
    with stage(result.stats, "3/4 每日登录与奖励领取" if claim else "3/4 活跃触发") as finish:
        if claim:
            record_identity(result, client.init_app(account), account)
            log("  %s %s 登录初始化成功" % (ICONS["success"], INIT_APP_PATH))
            try:
                rewards = client.pending_rewards(account)
                log("  %s %s 每日奖励待领取 %d 项" % (ICONS["success"], PENDING_PATH, len(rewards)))
                for popup_id, instance in rewards:
                    client.complete_reward(account, popup_id, instance)
                    result.claimed_rewards += 1
                    log("  %s %s 服务端确认领取第 %d 项" % (
                        ICONS["success"], COMPLETE_PATH, result.claimed_rewards,
                    ))
            except APIError as error:
                claim_failed = True
                finish("failure", str(error))
            else:
                if not rewards:
                    finish("alreadyComplete", "未发现待领取的每日登录奖励")
        else:
            for path in (MEMBERSHIP_ME_PATH, POINTS_SUMMARY_PATH):
                try:
                    data = client.request(account, "GET", path)
                except APIError as error:
                    touch_failures += 1
                    log("  %s %s" % (ICONS["warning"], error))
                else:
                    log("  %s %s" % (ICONS["success"], path))
                    if path == MEMBERSHIP_ME_PATH or result.identity == "账号%d" % result.index:
                        record_identity(result, data, account)
            if touch_failures:
                finish("failure" if touch_failures == 2 else "skipped", "部分或全部活跃请求失败")

    time.sleep(client.wait_seconds)
    with stage(result.stats, "4/4 读取签到后余额") as finish:
        after = client.balance(account, require_total=not claim)
        log("  签到后：%s" % balance_detail(after))
        if after.total is not None and before.total is not None:
            result.delta = after.total - before.total
        if after.spark_total is not None and before.spark_total is not None:
            result.spark_delta = after.spark_total - before.spark_total
        if claim and result.delta is None and result.spark_delta is None:
            raise APIError("签到前后没有可成对比较的积分余额")
        growth = []
        if result.delta is not None and result.delta > 0:
            growth.append("通用积分 +" + format_decimal(result.delta))
        if (
            result.spark_delta is not None and result.spark_delta > 0
            and (claim or not touch_failures)
        ):
            growth.append("星火积分 +" + format_decimal(result.spark_delta))

        if claim_failed:
            raise APIError("每日奖励领取失败，已确认 %d 项" % result.claimed_rewards)
        if growth:
            result.status = "success"
            result.message = "观察到余额变化 " + "，".join(growth) + "；发放来源未核实"
        elif claim and result.claimed_rewards:
            result.status = "success"
            result.message = "服务端确认领取 %d 项；暂未观察到余额增长" % result.claimed_rewards
        elif claim:
            result.status = "alreadyComplete"
            result.message = "登录初始化成功，未发现待领取的每日登录奖励"
        elif touch_failures:
            raise APIError("余额未增加，且会员或积分汇总活跃触发不完整")
        else:
            result.status = "skipped"
            if result.delta == 0:
                result.message = "余额无变化；可能今日已签到或积分尚未发放，本次不确认成功"
            else:
                result.message = "余额减少 %s；本次未观测到签到发放" % format_decimal(-result.delta)
        finish(result.status, result.message)


def notification_enabled(disabled: bool = False) -> Tuple[bool, str]:
    if disabled:
        return False, "本轮已关闭通知"
    switch = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in FALSE_VALUES:
        return False, "全局通知已关闭"
    if switch in TRUE_VALUES:
        return True, "全局通知已启用"
    if switch not in {"", "auto"}:
        return False, "通知开关无效，仅允许 auto 或布尔值"
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return False, "默认仅通知名单内脚本，未配置 QINGLONG_NOTIFY_SCRIPTS"
    selectors = re.split(
        r"[,;\s]+", os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "").strip()
    )
    script = Path(__file__).resolve()
    identities = {
        CATALOG_ID,
        script.name,
        "astudio_daily.py",
        "candidate.py",
        "scripts/astudio_daily.py",
        "astudio-daily",
    }
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            identities.add(script.relative_to(root).as_posix())
        except ValueError:
            pass
    enabled = any(
        selector
        and any(fnmatch.fnmatchcase(identity.lower(), selector.lower()) for identity in identities)
        for selector in selectors
    )
    return enabled, "已匹配通知选择列表" if enabled else "默认仅通知名单内脚本，本任务未被选择"


def _notify_via_qinglong(title: str, body: str, dry_run: bool) -> bool:
    if dry_run:
        raise AccountConfigError("预演禁止启动通知进程")
    paths: List[Path] = []
    directory = os.environ.get("QINGLONG_NOTIFY_DIR", "").strip()
    if directory:
        paths.append(Path(directory).expanduser().resolve())
    paths.extend((Path("/ql/data/scripts"), Path("/ql/scripts")))

    py_code = """import sys,json,importlib.util
from pathlib import Path
payload=json.load(sys.stdin)
if len(sys.argv)>1:
    path=Path(sys.argv[1])
    sys.path.insert(0,str(path.parent))
    spec=importlib.util.spec_from_file_location('qinglong_notify', path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    send=module.send
else:
    from notify import send
result=send(payload['title'], payload['body'])
sys.exit(1 if result is False else 0)
"""
    js_code = """const fs=require('fs');
const p=JSON.parse(fs.readFileSync(0,'utf8'));
Promise.resolve(require(process.argv[1]).sendNotify(p.title,p.body))
.then(r=>{process.exitCode=r===false?1:0;}).catch(()=>{process.exitCode=1;});
"""
    payload = json.dumps({"title": title, "body": body}, ensure_ascii=False)
    attempts: List[Tuple[List[str], Optional[Path]]] = [([sys.executable, "-c", py_code], None)]
    for folder in paths:
        notify_py = folder / "notify.py"
        if notify_py.is_file():
            attempts.append(([sys.executable, "-c", py_code, str(notify_py)], notify_py))
    node = None
    try:
        import shutil

        node = shutil.which("node")
    except Exception:
        node = None
    if node:
        for folder in paths:
            send_js = folder / "sendNotify.js"
            if send_js.is_file():
                attempts.append(([node, "-e", js_code, str(send_js)], send_js))

    child_env = os.environ.copy()
    for name in ("ASTUDIO_COOKIES", "ASTUDIO_ACCOUNT_FILE", "ASTUDIO_PROXY"):
        child_env.pop(name, None)
    for command, _path in attempts:
        try:
            result = subprocess.run(
                command,
                input=payload,
                env=child_env,
                encoding="utf-8",
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
                check=False,
            )
            if result.returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            continue
    return False


def notify_summary(body: str, disabled: bool, dry_run: bool) -> str:
    enabled, reason = notification_enabled(disabled)
    if not enabled:
        log("通知：%s %s" % (ICONS["skipped"], reason))
        return "disabled"
    if dry_run:
        log("通知：%s 预演模拟：%s" % (ICONS["skipped"], body))
        return "dry-run-simulated"
    try:
        if _notify_via_qinglong(TITLE, body, dry_run=False):
            log("通知：%s 脱敏总结已交给青龙适配器" % ICONS["success"])
            return "sent"
    except Exception:
        pass
    log("通知：%s 青龙适配器不可用或投递失败；保留业务退出码" % ICONS["warning"])
    return "unavailable-or-failed"


class TaskArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise AccountConfigError("命令行参数无效，请使用 --help 核对参数")


def build_parser() -> argparse.ArgumentParser:
    parser = TaskArgumentParser(description=TITLE)
    parser.add_argument(
        "--query",
        action="store_true",
        help="只查询活动配置与余额，不调用已识别的活跃触发接口",
    )
    parser.add_argument(
        "--only",
        metavar="N[,N|A-B]",
        help="只运行指定账号序号，例如 1、1,3、1-3",
    )
    parser.add_argument("--no-notify", action="store_true", help="关闭本轮推送")
    parser.add_argument("--version", action="version", version=VERSION)
    return parser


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


def main(argv: Optional[Sequence[str]] = None) -> int:
    started = time.monotonic()
    started_at = clock()
    dry_setting = env_text("ASTUDIO_DRY_RUN", "0").lower()
    dry_run = dry_setting in TRUE_VALUES
    setting = env_text("ASTUDIO_TASK").lower()
    mode = "daily"
    if setting in {"query", "credits", "balance"}:
        mode = "query"
    elif setting == "claim":
        mode = "claim"

    config_error = False
    no_notify = False
    entries: List[AccountEntry] = []
    selected: Set[int] = set()
    results: List[AccountResult] = []

    log("========== %s ==========" % TITLE)
    log("版本：%s；目录编号：%s" % (VERSION, CATALOG_ID))
    log("开始时间：%s" % started_at)
    try:
        args = build_parser().parse_args(argv)
        no_notify = args.no_notify
        if args.query:
            mode = "query"
        if dry_setting and dry_setting not in TRUE_VALUES | FALSE_VALUES:
            raise AccountConfigError("ASTUDIO_DRY_RUN 配置无效，停止执行")
        try:
            wait_seconds = float(env_text("ASTUDIO_WAIT_SECONDS") or DEFAULT_WAIT_SECONDS)
        except ValueError:
            raise AccountConfigError("ASTUDIO_WAIT_SECONDS 不是有效数字") from None
        if not math.isfinite(wait_seconds) or wait_seconds < 0:
            raise AccountConfigError("ASTUDIO_WAIT_SECONDS 必须是非负有限数字")
        try:
            timeout = int(env_text("ASTUDIO_TIMEOUT") or DEFAULT_TIMEOUT)
        except ValueError:
            raise AccountConfigError("ASTUDIO_TIMEOUT 不是有效整数") from None
        if timeout <= 0:
            raise AccountConfigError("ASTUDIO_TIMEOUT 必须大于 0")
        client_type = env_text("ASTUDIO_CLIENT_TYPE") if mode == "claim" else ""
        if client_type and not re.fullmatch(r"[1-9][0-9]{0,8}", client_type):
            raise AccountConfigError("ASTUDIO_CLIENT_TYPE 必须是正整数")
        entries = load_accounts()
        selected = (
            parse_only(args.only, len(entries))
            if args.only is not None
            else set(range(1, len(entries) + 1))
        )
    except AccountConfigError as error:
        config_error = True
        log("%s 配置错误：%s" % (ICONS["failure"], error))

    mode_text = {"daily": "每日登录积分观测", "query": "仅查询", "claim": "每日登录奖励领取"}[mode]
    log("运行模式：%s%s" % ("断网预演 / " if dry_run else "", mode_text))
    log("账号数：配置%d，本次%d" % (len(entries), len(selected)))

    client: Optional[AStudioClient] = None
    if not config_error and not dry_run and any(entries[i - 1].account for i in selected):
        try:
            client = AStudioClient(
                proxy=env_text("ASTUDIO_PROXY"), timeout=timeout, wait_seconds=wait_seconds,
                claim=mode == "claim", client_type=client_type,
            )
        except APIError as error:
            config_error = True
            log("%s 配置错误：%s" % (ICONS["failure"], error))

    if not config_error:
        for index in sorted(selected):
            entry = entries[index - 1]
            result = account_result(index)
            remark = public_text(entry.account.name, entry.account) if entry.account else ""
            log("---------- 账号%d%s ----------" % (index, " · " + remark if remark else ""))
            account_started = time.monotonic()
            try:
                if entry.error:
                    with stage(result.stats, "1/1 校验账号配置"):
                        raise AccountConfigError(entry.error)
                elif dry_run:
                    run_account_dry(result, mode)
                else:
                    assert entry.account is not None and client is not None
                    run_account(result, entry.account, client, mode)
            except AStudioError as error:
                result.status = "failure"
                result.message = str(error)
            except DecimalException:
                result.status = "failure"
                result.message = "无法比较积分余额"
            result.elapsed_seconds = round(time.monotonic() - account_started, 2)
            results.append(result)
            icon = ICONS["skipped" if result.status == "dry-run" else result.status]
            log("%s 账号%d %s：%s" % (icon, index, result.identity, result.message))
            log("账号%d统计：任务%d 成功%d 已完成%d 跳过%d 失败%d 耗时%.2f秒" % (
                index, result.stats.total, result.stats.success, result.stats.alreadyComplete,
                result.stats.skipped, result.stats.failure, result.elapsed_seconds,
            ))
        config_error = bool(selected) and all(entries[i - 1].error for i in selected)

    counts = {status: sum(item.status == status for item in results) for status in (
        "success", "alreadyComplete", "skipped", "dry-run", "failure",
    )}
    failed_count = counts["failure"] or int(config_error)
    if config_error:
        status, exit_code = "configuration-error", 2
    elif failed_count:
        status = "partial-failure" if failed_count < len(results) else "failure"
        exit_code = 1
    elif dry_run:
        status, exit_code = "dry-run", 0
    else:
        # Verified inactive plans and completed observations retain their neutral account status.
        status, exit_code = "success", 0

    totals = {key: sum(getattr(item.stats, key) for item in results) for key in asdict(StageStat())}
    body = "状态 %s；账号总数%d，成功%d，已完成%d，跳过%d，失败%d，预演%d" % (
        status, len(results), counts["success"], counts["alreadyComplete"],
        counts["skipped"], failed_count, counts["dry-run"],
    )
    print_safe("--------------------------------------------------------")
    log(body)
    log("子任务统计：总数%d，成功%d，已完成%d，跳过%d，失败%d" % (
        totals["total"], totals["success"], totals["alreadyComplete"],
        totals["skipped"], totals["failure"],
    ))
    footer, _ = random_text(dry_run=dry_run or bool(config_error), timeout=3.0)
    try:
        notification = notify_summary(f"{body}\n{footer}", no_notify, dry_run)
    except Exception:
        notification = "unavailable-or-failed"
        log("通知：%s 适配器异常，保留业务退出码" % ICONS["warning"])

    finished_at = clock()
    elapsed = round(time.monotonic() - started, 2)
    log("通知状态：%s" % notification)
    log("完成时间：%s；总耗时 %.2f秒；最终状态：%s" % (finished_at, elapsed, status))
    summary = {
        "task": TITLE,
        "catalogId": CATALOG_ID,
        "mode": "dry-run" if dry_run else ("query" if mode == "query" else "live"),
        "taskMode": mode,
        "status": status,
        "accountCount": len(results),
        "successCount": counts["success"],
        "alreadyCompleteCount": counts["alreadyComplete"],
        "skippedCount": counts["skipped"],
        "failureCount": failed_count,
        "dryRunCount": counts["dry-run"],
        "configurationError": config_error,
        "accounts": [
            {
                "index": item.index,
                "identity": item.identity,
                "status": item.status,
                "message": item.message,
                "planName": item.plan_name,
                "delta": format_decimal(item.delta) if item.delta is not None else None,
                "sparkDelta": format_decimal(item.spark_delta) if item.spark_delta is not None else None,
                "claimedRewards": item.claimed_rewards,
                "stats": asdict(item.stats),
                "elapsedSeconds": item.elapsed_seconds,
            }
            for item in results
        ],
        "tasks": totals,
        "notification": notification,
        "startTime": started_at,
        "finishTime": finished_at,
        "durationSeconds": elapsed,
        "exitCode": exit_code,
    }
    print_safe("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
