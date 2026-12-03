#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: Elantran社区签到
# cron: 28 9 * * *
# SPDX-License-Identifier: MIT
"""Elantran 小程序社区签到与互动（青龙维护版）。

Upstream: https://github.com/wangjin0601/ensign
Original path: elantran_checkin.py
Branch: main
Reviewed upstream commit: a374da23ea09df33c3ed24f7da4acdb1dcd3642d
License: MIT

Copyright (c) 2025 wongcw / wangjin0601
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
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.

本轮来源核对：上游签到、积分、帖子、点赞和评论路径及 code=0 成功约定未变。
相关登录工具使用 nversion=196，但不是签到接口变更证据，保留签到的 169。
上游新增 content_engine、可选图片上传及本地 Token 文件回退；这些不在维护版
已有功能中，未提供内容引擎与上传契约，不引入私有依赖或本地凭据文件要求。
交互式短信登录会发送短信并保存凭据，与定时签到运行边界不同，不合并。
保留每日 09:28 调度、原有环境参数、周五/周末互动及一言署名回退链。
ELANTRAN_AUTH：在 Elantran 小程序业务请求 Authorization 头中获取 JWT；
每个非空行一个账号，可带 Bearer 前缀。不要公开凭据。
ELANTRAN_SKIP_SOCIAL=1 可跳过所有社区互动，其他时间安排保持不变。
通知通过本地青龙 notify.py；断网预演也尝试通知，但子进程禁止网络连接，
网络通知无法发送时记录失败并保留业务退出码。

功能清点（相对上游 elantran_checkin.py）：
- 每日签到（查状态 /home/bbs/sign_today_user_status，执行 /home/bbs/sign）
- 查询签到明细明日积分、用户总积分
- 周五：点赞最多 3 个未赞帖子 + 发帖 + 评论
- 周六/周日：发帖 + 评论；周一至周四仅签到
- JWT 解码展示公开昵称（name）与公开 UID（id），不打印 Token
- 多账号：ELANTRAN_AUTH 每行一个 Bearer Token（不再使用 & 分隔）
- 公开发帖/评论文案：优先一言 HTTPS，失败回退本地文案；dry-run 不请求一言
- 移除私有 content_engine / AI 配图依赖与 verify=False；标准库 urllib 实现 HTTP
- 移除默认 0–10 分钟启动抖动、60–600 秒互动间隔与账号间 10 分钟硬等待
- ELANTRAN_DRY_RUN 完全断网预演、时间轴日志、青龙通知、TASK_SUMMARY
- 任一账号失败整体非零退出；不打印 Cookie/Token/原始响应

ELANTRAN_DRY_RUN=1：完全断网预演，不发起任何网络请求。
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = 'Elantran社区签到'
_QL_LOG_MODE_VARS = ('ELANTRAN_DRY_RUN',)
_QL_LOG_SCHEMA = (('taskStatistics',), ('accountStatistics', ''), ('accountsTotal',))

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


import fnmatch as _ql_notify_fnmatch


import base64
import html
import importlib.util
import json
import os
import random
import re
import ssl
import sys
import time
import subprocess
import contextlib
import io
import socket
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

CATALOG_ID = "734c839033d16d32"
SCRIPT_NAME = "Elantran社区签到"
SCRIPT_FILENAME = "candidate.py"
SCRIPT_IDENTITIES = (
    CATALOG_ID,
    SCRIPT_FILENAME,
    "output/candidate.py",
    "elantran_checkin.py",
    "scripts/elantran_checkin.py",
    "elantran",
    SCRIPT_NAME,
)

AUTH_ENV = "ELANTRAN_AUTH"
DRY_RUN_ENV = "ELANTRAN_DRY_RUN"
TIMEOUT_ENV = "ELANTRAN_TIMEOUT"
LOCAL_TEXT_ENV = "ELANTRAN_LOCAL_TEXT"
SKIP_SOCIAL_ENV = "ELANTRAN_SKIP_SOCIAL"
ACTION_DELAY_ENV = "ELANTRAN_ACTION_DELAY_SEC"
ACCOUNT_DELAY_ENV = "ELANTRAN_ACCOUNT_DELAY_SEC"

BASE_URL = "https://elantran.vintro.cn"
API_HOST = "elantran.vintro.cn"
FORUM_ID = "e51bcafdf3f8b55bae08b4bcb816faa9"
HTTP_TIMEOUT = 30
MAX_RESPONSE_BYTES = 512 * 1024
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 "
    "MicroMessenger/7.0.20.1781(0x6700143B) NetType/WIFI "
    "MiniProgramEnv/Windows WindowsWechat/WMPF"
)

TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}

STATUS_ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}

LOCAL_FALLBACK_TEXTS = [
    "今天也来社区冒个泡，祝大家开车平安、心情愉快。",
    "路过打个卡，分享一下今日好心情。",
    "支持一下好内容，感谢分享。",
    "周末愉快，记得按时保养爱车。",
    "来签个到，顺便看看大家最近都在聊什么。",
]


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
    """仅携带可安全打印的说明。"""


def _now() -> datetime:
    return datetime.now().astimezone()


def _clock() -> str:
    return _now().strftime("%H:%M:%S")


def _full_ts() -> str:
    return _now().strftime("%Y-%m-%d %H:%M:%S")


def redact(value: Any) -> str:
    text = str(value)
    for line in env_raw(AUTH_ENV).splitlines():
        secret = line.strip()
        if secret:
            text = text.replace(secret, "[凭据已隐藏]")
            if secret.lower().startswith("bearer "):
                text = text.replace(secret[7:].strip(), "[凭据已隐藏]")
    text = re.sub(r"(?i)bearer\s+[^\s]+", "[凭据已隐藏]", text)
    text = re.sub(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", "[凭据已隐藏]", text)
    text = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", text)
    return "".join(ch if ord(ch) >= 32 and ord(ch) != 127 else " " for ch in text)


def log(msg: str = "") -> None:
    if msg:
        _ql_log_print(f"[{_clock()}] {redact(msg)}", flush=True)
    else:
        print(flush=True)


def env_raw(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    if value is None:
        return default
    return value


def env_truthy(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or str(raw).strip() == "":
        return default
    text = str(raw).strip().lower()
    if text in TRUE_VALUES:
        return True
    if text in FALSE_VALUES:
        return False
    return default


def compact(text: str, limit: int = 160) -> str:
    cleaned = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: max(0, limit - 1)] + "…"


def parse_accounts(raw: str) -> List[str]:
    """每个非空行一个 Token；账号之间只用换行分隔。"""
    accounts: List[str] = []
    for line_no, line in enumerate(raw.splitlines(), start=1):
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        if text.lower().startswith("bearer "):
            text = text[7:].strip()
        accounts.append(text)
    return accounts


def decode_jwt_payload(token: str) -> Optional[Dict[str, Any]]:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        payload = parts[1]
        payload += "=" * ((4 - len(payload) % 4) % 4)
        decoded = base64.urlsafe_b64decode(payload.encode("ascii"))
        data = json.loads(decoded.decode("utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def identity_from_token(token: str) -> Tuple[str, str]:
    data = decode_jwt_payload(token) or {}
    name = str(data.get("name") or "").strip()
    uid = str(data.get("id") or "").strip()
    return name, uid


def check_token_local(token: str) -> Tuple[bool, str, str, str]:
    if not token:
        return False, "未配置认证 Token", "", ""
    if any(ord(ch) < 32 for ch in token):
        return False, "凭据含非法控制字符", "", ""
    data = decode_jwt_payload(token)
    if not data:
        return False, "Token 格式无效", "", ""
    name = str(data.get("name") or "").strip()
    uid = str(data.get("id") or "").strip()
    exp = data.get("exp", 0)
    try:
        exp_num = int(exp)
    except (TypeError, ValueError):
        exp_num = 0
    if exp_num > 0:
        # 上游按毫秒时间戳处理
        exp_sec = exp_num / 1000.0 if exp_num > 10_000_000_000 else float(exp_num)
        if time.time() >= exp_sec:
            return False, "Token 已过期", name, uid
    return True, "Token 结构有效", name, uid


def int_env(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = env_raw(name).strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise SafeError(f"{name} 须为整数") from exc
    if value < minimum or value > maximum:
        raise SafeError(f"{name} 须在 {minimum} 到 {maximum} 之间")
    return value


def http_json(
    url: str,
    *,
    method: str = "POST",
    headers: Optional[Dict[str, str]] = None,
    body: Any = None,
    timeout: float = HTTP_TIMEOUT,
    dry_run: bool = False,
    allow_hosts: Tuple[str, ...] = (API_HOST,),
    max_bytes: int = MAX_RESPONSE_BYTES,
) -> Dict[str, Any]:
    if dry_run:
        raise SafeError("断网预演禁止 HTTP 请求")
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or ""
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in (None, 443) or host not in allow_hosts:
        raise SafeError("拒绝访问非白名单主机")
    request_headers = {
        "User-Agent": UA,
        "Accept": "*/*",
        "Host": host,
    }
    if headers:
        request_headers.update(headers)
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        request_headers.setdefault("Content-Type", "application/json")
    request = urllib.request.Request(url, data=data, headers=request_headers, method=method)
    context = ssl.create_default_context()
    try:
        # 不跟随重定向，防止 Authorization 被转发给其他站点。
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None
        opener = urllib.request.build_opener(
            NoRedirect(), urllib.request.HTTPSHandler(context=context)
        )
        with opener.open(request, timeout=timeout) as response:
            status = int(response.getcode())
            raw = response.read(max_bytes + 1)
    except urllib.error.HTTPError as error:
        status = int(error.code)
        try:
            raw = error.read(max_bytes + 1)
        except Exception:
            raw = b""
        finally:
            try:
                error.close()
            except Exception:
                pass
    except Exception:
        raise SafeError("网络请求失败：请求异常") from None
    if len(raw) > max_bytes:
        raise SafeError("响应过大，已中止解析")
    text = raw.decode("utf-8", errors="replace")
    payload: Any = None
    if text.strip():
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            payload = None
    return {"status": status, "json": payload}


def business_message(payload: Any) -> str:
    # 服务端自由文本可能回显凭据，仅报告数值业务码。
    code = payload.get("code") if isinstance(payload, dict) else None
    if type(code) is int:
        return f"业务码 {code}"
    return "业务响应格式无效"




def configured_text() -> str:
    value = env_raw(LOCAL_TEXT_ENV)
    if not value.strip():
        return ""
    if len(value) > 280 or any(ord(char) < 32 and char not in "\r\n\t" for char in value):
        raise SafeError("ELANTRAN_LOCAL_TEXT 需要有效文字，不超过 280 字")
    return value


def fetch_public_text(*, dry_run: bool, timeout: float) -> Tuple[str, str]:
    configured = configured_text()
    if configured:
        return configured, "显式配置"
    text, error = random_text(LOCAL_FALLBACK_TEXTS, dry_run=dry_run, timeout=min(timeout, 8.0))
    return text, "dry-run-local" if dry_run else "local-fallback" if error else "一言"



def render_post_payload(title: str, content: str) -> Dict[str, Any]:
    title = (title or "").strip()[:30] or "来冒个泡"
    paragraphs = (content or "冒个泡").split("\n")
    html_parts = []
    ops: List[Any] = []
    for para in paragraphs:
        html_parts.append(f"<p>{html.escape(para)}</p>")
        ops.append({"insert": f"{para}\n"})
    html_parts.append("<p><br></p>")
    return {
        "forum_id": FORUM_ID,
        "topic_id": "",
        "title": title,
        "content": "".join(html_parts),
        "content_origin": json.dumps({"ops": ops}, ensure_ascii=False),
        "cover": "",
    }


def weekday_plan(skip_social: bool) -> Dict[str, bool]:
    """按上游星期逻辑决定互动动作。"""
    if skip_social:
        return {"like": False, "post": False, "comment": False}
    weekday = _now().weekday()  # 0=周一
    if weekday in (5, 6):
        return {"like": False, "post": True, "comment": True}
    if weekday == 4:
        return {"like": True, "post": True, "comment": True}
    return {"like": False, "post": False, "comment": False}


def weekday_name() -> str:
    return ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][_now().weekday()]


# ---------------------------------------------------------------------------
# notify
# ---------------------------------------------------------------------------


def _notify_global_mode() -> str:
    raw = env_raw("QINGLONG_NOTIFY", "auto").strip().lower()
    if raw in {"", "auto"}:
        return "auto"
    if raw in TRUE_VALUES:
        return "enabled"
    if raw in FALSE_VALUES:
        return "disabled"
    return "auto"


def _script_selectors() -> Optional[List[str]]:
    raw = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if raw is None:
        return None
    if raw.strip() == "":
        return []
    parts = re.split(r"[\s,;]+", raw.strip())
    return [p for p in parts if p]


def _selector_match(selector: str) -> bool:
    sel = selector.strip()
    if not sel:
        return False
    if sel == "*":
        return True
    candidates = {c.lower() for c in SCRIPT_IDENTITIES}
    sel_l = sel.lower()
    if sel_l in candidates:
        return True
    for identity in SCRIPT_IDENTITIES:
        if _ql_notify_fnmatch.fnmatch(identity.lower(), sel_l):
            return True
    return False


def _should_notify() -> bool:
    mode = _notify_global_mode()
    if mode == "disabled":
        return False
    if mode == "enabled":
        return True
    selectors = _script_selectors()
    if selectors is None:
        return False
    if not selectors:
        return False
    return any(_selector_match(s) for s in selectors)


def _load_notify_send():
    try:
        from notify import send as notify_send  # type: ignore

        return notify_send
    except Exception:
        pass
    candidates: List[str] = []
    custom = env_raw("QINGLONG_NOTIFY_DIR").strip()
    if custom:
        candidates.append(os.path.join(custom, "notify.py"))
    candidates.extend(
        [
            "/ql/data/scripts/notify.py",
            "/ql/scripts/notify.py",
        ]
    )
    for path in candidates:
        try:
            if not os.path.isfile(path):
                continue
            spec = importlib.util.spec_from_file_location("ql_notify_mod", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            if callable(send):
                return send
        except Exception:
            continue
    return None


def notification_worker() -> int:
    # 子进程限时，通知组件的输出不进入业务日志；预演时连通知也不能联网。
    if env_truthy(DRY_RUN_ENV):
        def deny_network(*args, **kwargs):
            raise OSError("断网预演禁止网络")
        socket.socket.connect = deny_network
        socket.socket.connect_ex = deny_network
        socket.create_connection = deny_network
        socket.getaddrinfo = deny_network
    try:
        data = json.loads(sys.stdin.read())
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            send = _load_notify_send()
            if send is None:
                return 3
            result = send(data["title"], data["content"])
            return 1 if result is False else 0
    except Exception:
        return 1


def send_notification(title: str, content: str) -> str:
    if not _should_notify():
        return "skipped"
    try:
        completed = subprocess.run(
            [sys.executable, os.path.abspath(__file__), "--notify-worker"],
            input=json.dumps({"title": redact(title), "content": redact(content)}, ensure_ascii=False),
            text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=20, check=False,
        )
        status = {0: "sent", 3: "unavailable"}.get(completed.returncode, "failed")
    except subprocess.TimeoutExpired:
        status = "timeout"
    except Exception:
        status = "failed"
    if status != "sent":
        log(f"⚠️ 通知状态 {status}，保留业务退出码（预演禁止通知组件联网）")
    return status


# ---------------------------------------------------------------------------
# client
# ---------------------------------------------------------------------------


class ElantranClient:
    def __init__(self, token: str, timeout: float, dry_run: bool = False):
        self.token = token
        self.timeout = timeout
        self.dry_run = dry_run
        self.headers = {
            "Host": API_HOST,
            "xweb_xhr": "1",
            "nversion": "169",
            "authorization": f"Bearer {token}",
            "user-agent": UA,
            "content-type": "application/json",
            "accept": "*/*",
            "accept-language": "zh-CN,zh;q=0.9",
        }

    def api(self, path: str, body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        url = f"{BASE_URL}{path}"
        result = http_json(
            url,
            method="POST",
            headers=self.headers,
            body={} if body is None else body,
            timeout=self.timeout,
            dry_run=self.dry_run,
            allow_hosts=(API_HOST,),
        )
        payload = result.get("json")
        code = payload.get("code") if isinstance(payload, dict) else None
        code_text = str(code) if type(code) is int else "格式无效"
        log(f"请求 {path}：HTTP {result['status']}，业务码 {code_text}")
        if isinstance(payload, dict) and code == 0 and isinstance(payload.get("data"), dict):
            data = payload["data"]
            user = data.get("user") if isinstance(data.get("user"), dict) else {}
            if path == "/home/user/get_my_stat_info":
                user = user or data
            for key in ("nickname", "name", "username", "display_name", "uid", "id"):
                value = user.get(key)
                if isinstance(value, (str, int)) and value != "":
                    log(f"公开身份 {key}: {value}")
        return result

    def sign_status(self) -> Tuple[str, str]:
        result = self.api("/home/bbs/sign_today_user_status", {})
        payload = result["json"]
        if result["status"] != 200 or not isinstance(payload, dict):
            raise SafeError(f"签到状态请求失败 HTTP {result['status']}")
        code = payload.get("code", -1)
        if code == 403:
            raise SafeError("认证已失效，请重新获取 ELANTRAN_AUTH")
        if code != 0:
            raise SafeError(f"签到状态检查失败：{business_message(payload) or '未知错误'}")
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        status = str(data.get("status") or "UNKNOWN")
        if status == "IS":
            return "alreadyComplete", "今日已签到"
        if status == "NOT":
            return "pending", "今日未签到"
        raise SafeError("签到状态未知，未执行签到")

    def sign(self) -> Tuple[str, str]:
        result = self.api("/home/bbs/sign", {})
        payload = result["json"]
        if result["status"] != 200 or not isinstance(payload, dict):
            raise SafeError(f"签到请求失败 HTTP {result['status']}")
        code = payload.get("code", -1)
        if code == 403:
            raise SafeError("认证已失效，请重新获取 ELANTRAN_AUTH")
        if code != 0:
            raise SafeError(f"签到失败：{business_message(payload) or '未知错误'}")
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        return "success", "签到成功（业务码 0）"


    def sign_detail_tomorrow(self) -> Optional[int]:
        today = _now().strftime("%Y-%m-%d")
        result = self.api("/home/bbs/sign_detail", {"day_type": "WEEK", "day": today})
        payload = result["json"]
        if result["status"] != 200 or not isinstance(payload, dict):
            return None
        if payload.get("code") != 0:
            return None
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        point = data.get("tomorrow_point")
        try:
            return int(point)
        except (TypeError, ValueError):
            return None

    def total_point(self) -> Optional[int]:
        result = self.api("/home/user/get_my_stat_info", {})
        payload = result["json"]
        if result["status"] != 200 or not isinstance(payload, dict):
            return None
        if payload.get("code") != 0:
            return None
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        point = data.get("total_point")
        try:
            return int(point)
        except (TypeError, ValueError):
            return None

    def get_post_list(self, page: int = 1) -> List[Dict[str, Any]]:
        result = self.api(
            "/home/bbs/get_post_list",
            {"is_choice": "IS", "page": page, "limit": 10},
        )
        payload = result["json"]
        if result["status"] != 200 or not isinstance(payload, dict):
            raise SafeError(f"获取帖子列表失败 HTTP {result['status']}")
        if payload.get("code") != 0:
            raise SafeError(f"获取帖子列表失败：{business_message(payload) or '未知错误'}")
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        posts = data.get("list")
        if not isinstance(posts, list):
            return []
        return [p for p in posts if isinstance(p, dict)]

    def like_post(self, post_id: Any) -> None:
        result = self.api("/home/bbs/like_post", {"id": post_id})
        payload = result["json"]
        if result["status"] != 200 or not isinstance(payload, dict):
            raise SafeError(f"点赞失败 HTTP {result['status']}")
        if payload.get("code") != 0:
            raise SafeError(f"点赞失败：{business_message(payload) or '未知错误'}")

    def create_post(self, title: str, content: str) -> None:
        result = self.api("/home/bbs/save_post_info", render_post_payload(title, content))
        payload = result["json"]
        if result["status"] != 200 or not isinstance(payload, dict):
            raise SafeError(f"发帖失败 HTTP {result['status']}")
        if payload.get("code") != 0:
            raise SafeError(f"发帖失败：{business_message(payload) or '未知错误'}")

    def get_post_detail(self, post_id: Any) -> Dict[str, Any]:
        result = self.api("/home/bbs/get_post_detail", {"id": post_id})
        payload = result["json"]
        if result["status"] != 200 or not isinstance(payload, dict):
            raise SafeError(f"获取帖子详情失败 HTTP {result['status']}")
        if payload.get("code") != 0:
            raise SafeError(f"获取帖子详情失败：{business_message(payload) or '未知错误'}")
        data = payload.get("data")
        return data if isinstance(data, dict) else {}

    def comment_post(self, post_id: Any, comment: str) -> None:
        body = {
            "post_id": post_id,
            "comment_id": "",
            "content": f"<p>{html.escape(comment)}<br></p>",
            "content_origin": json.dumps(
                {"ops": [{"insert": f"{comment}\n"}]}, ensure_ascii=False
            ),
            "at_uid": "",
        }
        result = self.api("/home/bbs/save_post_comment_info", body)
        payload = result["json"]
        if result["status"] != 200 or not isinstance(payload, dict):
            raise SafeError(f"评论失败 HTTP {result['status']}")
        if payload.get("code") != 0:
            raise SafeError(f"评论失败：{business_message(payload) or '未知错误'}")


def action_delay(seconds: float, dry_run: bool) -> None:
    if dry_run or seconds <= 0:
        return
    time.sleep(seconds)


def run_account_dry(
    index: int,
    total: int,
    token: str,
    plan: Dict[str, bool],
) -> Dict[str, Any]:
    started = time.monotonic()
    ok_token, token_msg, _, _ = check_token_local(token)
    identity = f"账号{index}"
    log(f"—— 账号 {index}/{total}（{identity}）——")
    stats = {
        "success": 0,
        "alreadyComplete": 0,
        "skipped": 0,
        "failed": 0,
    }
    stages: List[str] = []

    previous_stage_time = time.monotonic()

    def stage(num: int, title: str, state: str, detail: str) -> None:
        icon = STATUS_ICONS.get(state, STATUS_ICONS["failure"])
        nonlocal previous_stage_time
        duration = time.monotonic() - previous_stage_time
        previous_stage_time = time.monotonic()
        if "耗时" not in detail:
            detail += f"（耗时 {duration:.2f}秒）"
        log(f"阶段{num} {title}：{icon} {detail}")
        stages.append(f"{num}:{title}:{state}")
        if state == "success":
            stats["success"] += 1
        elif state == "alreadyComplete":
            stats["alreadyComplete"] += 1
        elif state == "skipped":
            stats["skipped"] += 1
        else:
            stats["failed"] += 1

    stage(1, "校验Token", "success" if ok_token else "failure", token_msg)
    if not ok_token:
        elapsed = time.monotonic() - started
        log(
            f"账号统计：总任务 {sum(stats.values())}，成功 {stats['success']}，"
            f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，"
            f"失败 {stats['failed']}，耗时 {elapsed:.2f}秒"
        )
        return {
            "ok": False,
            "identity": identity,
            "status": "failure",
            "message": token_msg,
            "stats": stats,
        }

    stage(2, "签到状态", "success", "dry-run 跳过真实查询")
    stage(3, "执行签到", "success", "dry-run 模拟签到成功")
    if plan["like"]:
        stage(4, "点赞互动", "success", "dry-run 模拟点赞")
    else:
        stage(4, "点赞互动", "skipped", f"{weekday_name()}不执行点赞")
    if plan["post"]:
        _, source = fetch_public_text(dry_run=True, timeout=HTTP_TIMEOUT)
        stage(5, "发帖", "success", f"dry-run 使用{source}文案，未提交")
    else:
        stage(5, "发帖", "skipped", f"{weekday_name()}不执行发帖")
    if plan["comment"]:
        _, source = fetch_public_text(dry_run=True, timeout=HTTP_TIMEOUT)
        stage(6, "评论", "success", f"dry-run 使用{source}文案，未提交")
    else:
        stage(6, "评论", "skipped", f"{weekday_name()}不执行评论")
    stage(7, "积分查询", "skipped", "dry-run 不查询积分")

    elapsed = time.monotonic() - started
    log(
        f"账号统计：总任务 {sum(stats.values())}，成功 {stats['success']}，"
        f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，"
        f"失败 {stats['failed']}，耗时 {elapsed:.2f}秒"
    )
    return {
        "ok": True,
        "identity": identity,
        "status": "dry-run-success",
        "message": "断网预演通过",
        "stats": stats,
    }


def run_account_live(
    index: int,
    total: int,
    token: str,
    *,
    timeout: float,
    plan: Dict[str, bool],
    action_delay_sec: float,
) -> Dict[str, Any]:
    started = time.monotonic()
    ok_token, token_msg, name, uid = check_token_local(token)
    identity = name or (f"UID:{uid}" if uid else f"账号{index}")
    log(f"—— 账号 {index}/{total}（{identity}）——")
    stats = {
        "success": 0,
        "alreadyComplete": 0,
        "skipped": 0,
        "failed": 0,
    }
    messages: List[str] = []
    account_ok = True

    def mark(state: str) -> None:
        if state == "success":
            stats["success"] += 1
        elif state == "alreadyComplete":
            stats["alreadyComplete"] += 1
        elif state == "skipped":
            stats["skipped"] += 1
        else:
            stats["failed"] += 1

    previous_stage_time = time.monotonic()

    def stage(num: int, title: str, state: str, detail: str) -> None:
        icon = STATUS_ICONS.get(state, STATUS_ICONS["failure"])
        nonlocal previous_stage_time
        duration = time.monotonic() - previous_stage_time
        previous_stage_time = time.monotonic()
        if "耗时" not in detail:
            detail += f"（耗时 {duration:.2f}秒）"
        log(f"阶段{num} {title}：{icon} {detail}")
        mark(state)
        messages.append(f"{title}:{detail}")

    stage_t0 = time.monotonic()
    if not ok_token:
        stage(1, "校验Token", "failure", token_msg)
        elapsed = time.monotonic() - started
        log(
            f"账号统计：总任务 {sum(stats.values())}，成功 {stats['success']}，"
            f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，"
            f"失败 {stats['failed']}，耗时 {elapsed:.2f}秒"
        )
        return {
            "ok": False,
            "identity": identity,
            "status": "failure",
            "message": token_msg,
            "stats": stats,
        }
    stage(1, "校验Token", "success", f"{token_msg}（耗时 {time.monotonic() - stage_t0:.2f}秒）")
    if name:
        log(f"公开身份: {name}" + (f" / UID {uid}" if uid else ""))
        identity = name
    elif uid:
        log(f"公开身份: UID {uid}")
        identity = f"UID:{uid}"

    client = ElantranClient(token, timeout=timeout, dry_run=False)

    try:
        stage_t0 = time.monotonic()
        status_state, status_detail = client.sign_status()
        if status_state == "alreadyComplete":
            stage(
                2,
                "签到状态",
                "alreadyComplete",
                f"{status_detail}（耗时 {time.monotonic() - stage_t0:.2f}秒）",
            )
            stage(3, "执行签到", "alreadyComplete", "今日已签到，跳过重复签到")
        else:
            stage(
                2,
                "签到状态",
                "success",
                f"{status_detail}（耗时 {time.monotonic() - stage_t0:.2f}秒）",
            )
            stage_t0 = time.monotonic()
            sign_state, sign_detail = client.sign()
            tomorrow = client.sign_detail_tomorrow()
            if tomorrow is not None:
                sign_detail = f"{sign_detail}；明日可获 {tomorrow} 积分"
            stage(
                3,
                "执行签到",
                sign_state,
                f"{sign_detail}（耗时 {time.monotonic() - stage_t0:.2f}秒）",
            )
    except SafeError as exc:
        account_ok = False
        stage(2, "签到", "failure", str(exc))
        elapsed = time.monotonic() - started
        log(
            f"账号统计：总任务 {sum(stats.values())}，成功 {stats['success']}，"
            f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，"
            f"失败 {stats['failed']}，耗时 {elapsed:.2f}秒"
        )
        return {
            "ok": False,
            "identity": identity,
            "status": "failure",
            "message": str(exc),
            "stats": stats,
        }

    posts: List[Dict[str, Any]] = []
    if plan["like"]:
        stage_t0 = time.monotonic()
        try:
            unliked: List[Dict[str, Any]] = []
            page = 1
            while len(unliked) < 3 and page <= 5:
                batch = client.get_post_list(page=page)
                if not batch:
                    break
                posts.extend(batch)
                for post in batch:
                    if post.get("has_like") == "NOT":
                        unliked.append(post)
                page += 1
                action_delay(min(action_delay_sec, 1.5), False)
            liked = 0
            for post in unliked[:3]:
                client.like_post(post.get("id"))
                liked += 1
                action_delay(action_delay_sec, False)
            if liked == 0:
                stage(
                    4,
                    "点赞互动",
                    "skipped",
                    f"无可点赞帖子（耗时 {time.monotonic() - stage_t0:.2f}秒）",
                )
            else:
                stage(
                    4,
                    "点赞互动",
                    "success",
                    f"点赞 {liked} 个帖子（耗时 {time.monotonic() - stage_t0:.2f}秒）",
                )
        except SafeError as exc:
            account_ok = False
            stage(4, "点赞互动", "failure", str(exc))
    else:
        stage(4, "点赞互动", "skipped", f"{weekday_name()}不执行点赞")

    if plan["post"]:
        stage_t0 = time.monotonic()
        try:
            if not posts:
                try:
                    posts = client.get_post_list(page=1)
                except SafeError:
                    posts = []
            text, source = fetch_public_text(dry_run=False, timeout=timeout)
            title = compact(text, 28) or "来冒个泡"
            client.create_post(title, text)
            stage(
                5,
                "发帖",
                "success",
                f"发布成功（文案来源 {source}，耗时 {time.monotonic() - stage_t0:.2f}秒）",
            )
            action_delay(action_delay_sec, False)
        except SafeError as exc:
            account_ok = False
            stage(5, "发帖", "failure", str(exc))
    else:
        stage(5, "发帖", "skipped", f"{weekday_name()}不执行发帖")

    if plan["comment"]:
        stage_t0 = time.monotonic()
        try:
            if not posts:
                posts = client.get_post_list(page=1)
            if not posts:
                stage(6, "评论", "skipped", "没有可评论的帖子")
            else:
                target = random.choice(posts)
                post_id = target.get("id")
                try:
                    client.get_post_detail(post_id)
                except SafeError:
                    pass
                text, source = fetch_public_text(dry_run=False, timeout=timeout)
                reply = text  # 保留完整署名；fetch_public_text 已限制为 280 字
                client.comment_post(post_id, reply)
                stage(
                    6,
                    "评论",
                    "success",
                    f"评论成功（文案来源 {source}，耗时 {time.monotonic() - stage_t0:.2f}秒）",
                )
                action_delay(action_delay_sec, False)
        except SafeError as exc:
            account_ok = False
            stage(6, "评论", "failure", str(exc))
    else:
        stage(6, "评论", "skipped", f"{weekday_name()}不执行评论")

    try:
        stage_t0 = time.monotonic()
        point = client.total_point()
        if point is None:
            stage(7, "积分查询", "skipped", "未获取到积分")
        else:
            stage(
                7,
                "积分查询",
                "success",
                f"当前总积分 {point}（耗时 {time.monotonic() - stage_t0:.2f}秒）",
            )
    except SafeError as exc:
        stage(7, "积分查询", "skipped", str(exc))

    elapsed = time.monotonic() - started
    log(
        f"账号统计：总任务 {sum(stats.values())}，成功 {stats['success']}，"
        f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，"
        f"失败 {stats['failed']}，耗时 {elapsed:.2f}秒"
    )
    status = "success" if account_ok and stats["failed"] == 0 else "failure"
    return {
        "ok": account_ok and stats["failed"] == 0,
        "identity": identity,
        "status": status,
        "message": "；".join(messages)[:240],
        "stats": stats,
    }


def main() -> int:
    task_start = _now()
    dry = env_truthy(DRY_RUN_ENV, False)
    mode = "dry-run" if dry else "live"

    print("=" * 56, flush=True)
    log(f"任务: {SCRIPT_NAME}")
    log(f"开始时间: {task_start.strftime('%Y-%m-%d %H:%M:%S')}")
    log(f"运行模式: {mode}")
    log(f"目录 ID: {CATALOG_ID}")
    log(f"今日: {weekday_name()}")

    notify_status = "pending"
    exit_code = 0
    account_results: List[Dict[str, Any]] = []
    config_error = False
    summary_status = "success"

    try:
        timeout = float(int_env(TIMEOUT_ENV, HTTP_TIMEOUT, 5, 90))
        action_delay_sec = float(int_env(ACTION_DELAY_ENV, 2, 0, 120))
        account_delay_sec = float(int_env(ACCOUNT_DELAY_ENV, 3, 0, 600))
        skip_social = env_truthy(SKIP_SOCIAL_ENV, False)
        plan = weekday_plan(skip_social)
        if plan["post"] or plan["comment"]:
            configured_text()
        log(
            "互动计划: "
            f"点赞={'开' if plan['like'] else '关'} / "
            f"发帖={'开' if plan['post'] else '关'} / "
            f"评论={'开' if plan['comment'] else '关'}"
            + ("（已强制跳过社区互动）" if skip_social else "")
        )

        raw = env_raw(AUTH_ENV)
        if not raw.strip():
            config_error = True
            exit_code = 2
            summary_status = "configuration-error"
            log(f"{STATUS_ICONS['failure']} 未配置必填环境变量 {AUTH_ENV}")
            log(
                "获取方式: 打开 Elantran 微信小程序，抓包任意业务请求，复制 "
                "Authorization: Bearer 后的 JWT，写入青龙环境变量 ELANTRAN_AUTH；"
                "每行一个账号。"
            )
            log("账号数量: 0")
        else:
            accounts = parse_accounts(raw)
            log(f"账号数量: {len(accounts)}")
            if not accounts:
                config_error = True
                exit_code = 2
                summary_status = "configuration-error"
                log(f"{STATUS_ICONS['failure']} 未解析到任何有效账号")
            else:
                total = len(accounts)
                _ql_human_log.account_plan(accounts)
                for idx, token in enumerate(accounts, start=1):
                    try:
                        if dry:
                            ar = run_account_dry(idx, total, token, plan)
                        else:
                            ar = run_account_live(
                                idx, total, token, timeout=timeout, plan=plan,
                                action_delay_sec=action_delay_sec,
                            )
                    except Exception:
                        log(f"账号{idx}：❌ 执行异常，继续处理后续账号")
                        log("账号统计：总任务 1，成功 0，已完成 0，跳过 0，失败 1")
                        ar = {"ok": False, "identity": f"账号{idx}", "status": "failure",
                              "message": "执行异常", "stats": {"failed": 1}}
                    account_results.append(ar)
                    if idx < total and account_delay_sec > 0 and not dry:
                        log(f"账号间隔等待 {account_delay_sec:.0f} 秒")
                        time.sleep(account_delay_sec)

                failed = [a for a in account_results if not a.get("ok")]
                succeeded = [a for a in account_results if a.get("ok")]
                if failed and succeeded:
                    summary_status = "partial-failure"
                    exit_code = 1
                elif failed:
                    summary_status = "failure"
                    exit_code = 1
                else:
                    summary_status = "dry-run" if dry else "success"
                    exit_code = 0
    except SafeError as exc:
        config_error = True
        exit_code = 2
        summary_status = "configuration-error"
        log(f"{STATUS_ICONS['failure']} 配置错误: {exc}")
    except Exception as exc:
        config_error = True
        exit_code = 2
        summary_status = "configuration-error"
        log(f"{STATUS_ICONS['failure']} 未处理异常: {type(exc).__name__}")
        # 不打印异常堆栈或局部值，防止凭据被异常回显。

    task_end = _now()
    elapsed_ms = int((task_end - task_start).total_seconds() * 1000)
    ok_count = sum(1 for a in account_results if a.get("ok"))
    fail_count = sum(1 for a in account_results if not a.get("ok"))
    total_accounts = len(account_results)

    print("-" * 56, flush=True)
    log("任务统计")
    log(f"  账号结果: 总数={total_accounts} {'预演通过' if dry else '成功'}={ok_count} 失败={fail_count}")
    sub_success = sum(int((a.get("stats") or {}).get("success") or 0) for a in account_results)
    sub_fail = sum(int((a.get("stats") or {}).get("failed") or 0) for a in account_results)
    sub_skip = sum(int((a.get("stats") or {}).get("skipped") or 0) for a in account_results)
    sub_done = sum(
        int((a.get("stats") or {}).get("alreadyComplete") or 0) for a in account_results
    )
    log(
        f"  子任务结果: {'预演校验' if dry else '成功'}={sub_success} 已完成={sub_done} "
        f"跳过={sub_skip} 失败={sub_fail}"
    )
    log(f"  总耗时: {elapsed_ms}ms")
    log(f"  完成时间: {task_end.strftime('%Y-%m-%d %H:%M:%S')}")

    if dry and not config_error and not fail_count:
        event = "dry-run"
    elif config_error:
        event = "configuration-error"
    elif fail_count and ok_count:
        event = "partial-failure"
    elif fail_count:
        event = "failure"
    else:
        event = "success"

    lines = [
        f"任务: {SCRIPT_NAME}",
        f"模式: {mode}",
        f"事件: {event}",
        f"账号总数: {total_accounts if not config_error else 0}",
        f"{'预演通过' if dry else '成功'}: {ok_count}",
        f"失败: {fail_count}",
        f"状态: {summary_status}",
    ]
    for a in account_results:
        lines.append(
            f"- {redact(a.get('identity'))}: {a.get('status')} / {redact(compact(str(a.get('message', '')), 120))}"
        )
    footer, _ = random_text(dry_run=dry or summary_status == "configuration-error", timeout=3.0)
    notify_status = send_notification(SCRIPT_NAME, "\n".join([*lines, footer]))
    log(f"通知状态: {notify_status}")

    final_status = summary_status
    if exit_code == 0 and dry and not config_error:
        print("DRY_RUN_OK", flush=True)
        final_status = "dry-run-success"
        log(f"{STATUS_ICONS['success']} 最终状态: dry-run-success")
    elif exit_code == 0:
        log(f"{STATUS_ICONS['success']} 最终状态: success")
    elif config_error:
        log(f"{STATUS_ICONS['failure']} 最终状态: configuration-error")
    else:
        log(f"{STATUS_ICONS['failure']} 最终状态: {summary_status}")

    task_summary = {
        "accountStatistics": {"total": total_accounts, "success": 0 if dry else ok_count,
                              "dryRunPassed": ok_count if dry else 0, "failed": fail_count},
        "taskStatistics": {"total": sub_success + sub_done + sub_skip + sub_fail,
                           "success": 0 if dry else sub_success, "dryRunChecks": sub_success if dry else 0,
                           "alreadyComplete": sub_done, "skipped": sub_skip, "failed": sub_fail},
        "catalogId": CATALOG_ID,
        "script": SCRIPT_FILENAME,
        "task": SCRIPT_NAME,
        "mode": mode,
        "status": final_status if exit_code == 0 else summary_status,
        "exitCode": exit_code,
        "accountsTotal": total_accounts if not config_error else 0,
        "accountsSucceeded": ok_count,
        "accountsFailed": fail_count,
        "elapsedMs": elapsed_ms,
        "notifyStatus": notify_status,
        "finishedAt": task_end.strftime("%Y-%m-%d %H:%M:%S"),
    }
    _ql_log_print(
        "TASK_SUMMARY="
        + json.dumps(task_summary, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(notification_worker() if sys.argv[1:] == ["--notify-worker"] else main())
