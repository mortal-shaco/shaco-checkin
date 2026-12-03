#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 微博超话关注批量签到
# cron: 20 8 * * *
# publish-path: scripts/wb.py
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 登录态校验,关注超话列表,超话签到
"""微博超话关注批量签到（青龙维护版）。

作者: emper0r
仓库: https://github.com/imhuimie/WeiBo
原路径: wb.py
协议: MIT
维护版有效许可证: MIT（依据导入任务 effectiveLicense）

合并来源: deus，Deuscx/WB_SIGN_EXT，dist/index.user.js，2.0.3
仓库: https://github.com/Deuscx/WB_SIGN_EXT
支持: https://github.com/Deuscx/WB_SIGN_EXT/issues

合并来源: Hellager/weibo_supertopic_sign，supertopicsign.py，MIT
仓库: https://github.com/Hellager/weibo_supertopic_sign
原始文件无单独版权声明。

保留上游网页版契约：
  超话列表 GET https://weibo.com/ajax/profile/topicContent
  超话签到 GET https://weibo.com/p/aj/general/button
             （api=http://i.huati.weibo.com/aj/super/checkin）
  登录体检 GET https://weibo.com/ajax/setting/getPrivacy
  账号身份 GET https://weibo.com/ajax/profile/info

国际版使用 api.weibo.cn 的关注卡片接口校验登录态和读取身份，通过关注卡片的签到按钮签到。
保留 scripts/wb.py 每天 08:20 的订阅计划，替代 index_user.js 的 11:05
及原 scripts/supertopicsign.py 的 01:41 计划。若需要保留国际版 01:41，
可为同一文件另设 41 1 * * *，命令分别指定 WEIBO_ACCOUNT_GROUP=APP 和 WEB。

环境变量：
  登录 weibo.com，在浏览器开发者工具的网络面板复制本人同站请求的 Cookie 值。
  WEIBO_COOKIE   每个非空行一个账号，可选「备注|Cookie」，仅拆首个字段分隔符。
  WEIBO_COOKIES 是 WEIBO_COOKIE 的备用别名。WB_COOKIE 是独立的旧入口账号组。
  完全相同的有效 Cookie 只运行一次，优先沿用维护版账号的处理方式。
  WB_AUTO_SIGN=0 只读取旧入口账号的关注列表。WB_INTERVAL_MS 仅设置这组账号的签到间隔。
  WEIBO_FOLLOW_DRY_RUN=1 或 WEIBO_DRY_RUN=1 让整次运行断网预演。
  WB_DRY_RUN=1 只对旧入口账号预演。
  在已登录的微博国际版打开关注超话页，通过自己设备上已授权的 HTTPS 抓包工具
  复制 api.weibo.cn/2/cardlist 的完整 HTTPS URL 或查询字符串，保留全部字段。
  WEIBO_SUPERTOPIC_ACCOUNTS 每个非空行一份，兼容 ROW_URL，旧分号换行。
  IS_SORT=NONE/INCREASE/DECREASE 设置国际版签到顺序，默认保持接口顺序。
  SIGN_ONCE_COUNT 默认 0（不限），仅限制国际版各账号本次签到请求数。
  WEIBO_SUPERTOPIC_AUTO_SIGN=0 只读取国际版关注列表及已签到状态。
  WEIBO_SUPERTOPIC_DRY_RUN=1 只对国际版账号断网预演。
  WEIBO_ACCOUNT_GROUP=ALL/WEB/APP 选择账号组，默认 ALL。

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

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import asyncio
import builtins
import contextlib
import fnmatch
import http.client
import http.cookiejar
import importlib
import importlib.util
import inspect
import json
import os
import random
import re
import shutil
import signal
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional


_QL_LOG_TITLE = '微博超话关注批量签到'
_QL_LOG_MODE_VARS = ('WEIBO_FOLLOW_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('accounts',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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



# ---------------------------------------------------------------------------
# constants
# ---------------------------------------------------------------------------

CATALOG_ID = "74a9aa8b41b5634c"
TASK_NAME = "微博超话关注批量签到"
# Feeeenng/weibo_auto_sign, weibo_sign.py, ab80aefbb5db436a7fb19586360226cb23ac777f
# @author: FenG, 2018/7/7. Copyright (c) 2018 Feng. MIT (license text above).
LOGIN_TASK, TOPIC_TASK, SIGN_TASK = "登录态校验", "关注超话列表", "超话签到"
TASKS = (LOGIN_TASK, TOPIC_TASK, SIGN_TASK)
SCRIPT_IDENTITIES = (
    CATALOG_ID,
    "candidate.py",
    "output/candidate.py",
    "wb.py",
    "scripts/wb.py",
    "weibo_follow_checkin.py",
    "scripts/weibo_follow_checkin.py",
    "3e7e9390a09ade1f",
    "index_user.js",
    "scripts/index_user.js",
    "index_user",
    "index.user.js",
    "dist/index.user.js",
    "a5e811acce266569",
    "supertopicsign.py",
    "scripts/supertopicsign.py",
    "4e0d6792d68f2033",
    "weibo_sign.py",
    "scripts/weibo_sign.py",
    "weibo_sign",
)

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
TOPIC_LIST_URL = "https://weibo.com/ajax/profile/topicContent"
CHECKIN_URL = "https://weibo.com/p/aj/general/button"
CHECKIN_API = "http://i.huati.weibo.com/aj/super/checkin"
PRIVACY_URL = "https://weibo.com/ajax/setting/getPrivacy"
PROFILE_INFO_URL = "https://weibo.com/ajax/profile/info"
APP_ORIGIN = "https://api.weibo.cn"
APP_LIST_PATH = "/2/cardlist"
APP_SIGN_PATH = re.compile(
    r"/2/(?:page/button|(?:(?:page|cardlist|statuses|super|supertopic)/)?"
    r"(?:checkin|check_in|sign|signin|sign_in))(?:\.json)?"
)
APP_SIGN_TARGET = re.compile(
    r"(?:^|/)(?:checkin|check_in|sign|signin|sign_in)(?:\.json)?$", re.IGNORECASE
)
APP_AUTH_FIELDS = ("gsid", "s", "containerid")
APP_PUBLIC_PARAMS = {"uid", "id", "idstr", "page", "v_f", "v_p"}
APP_MAX_PAGES = 100
APP_TIMEOUT = 20.0
WEB, LEGACY, APP, PASSWORD = "web", "legacy", "app", "password"
ACCOUNT_GROUPS = {
    "ALL": {WEB, LEGACY, APP}, "WEB": {WEB, LEGACY}, "APP": {APP},
    "LOGIN": {PASSWORD}, "ALL_WITH_LOGIN": {WEB, LEGACY, APP, PASSWORD},
}
LOGIN_ACCOUNTS = "WEIBO_ACCOUNTS"
PASSWORD_LOGIN_URL = "https://passport.weibo.cn/sso/login"
PASSWORD_LOGIN_REFERER = "https://passport.weibo.cn/signin/login?entry=mweibo&r=https%3A%2F%2Fm.weibo.cn"
PASSWORD_TOPICS_URL = "https://m.weibo.cn/api/container/getIndex"
PASSWORD_SYNC_HOSTS = {"weibo.com", "weibo.cn", "m.weibo.cn", "passport.weibo.cn", "passport.weibo.com", "login.sina.com.cn"}
PASSWORD_SYNC_PATH = re.compile(r"/(?:sso|wbsso)/(?:crossdomain|login|ssosetlogin|sync)(?:\.php)?/?")

MAX_RESPONSE_BYTES = 1_048_576
MAX_TOPIC_PAGES = 1000
HTTP_TIMEOUT_DEFAULT = 15.0
SIGN_INTERVAL_DEFAULT = 1.5
ACCOUNT_INTERVAL_DEFAULT = 10.0

SUCCESS_CODES = {"100000", "382004", "382010"}
ALREADY_CODE = "382004"

TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
DRY_RUN_NAMES = ("WEIBO_FOLLOW_DRY_RUN", "WEIBO_DRY_RUN")
COOKIE_NAMES = ("WEIBO_COOKIE", "WEIBO_COOKIES", "WB_COOKIE")
APP_ACCOUNT_NAMES = ("WEIBO_SUPERTOPIC_ACCOUNTS", "ROW_URL")
IDENTITY_FIELDS = (
    "screen_name", "name", "nickname", "username", "display_name", "idstr", "id", "uid",
)
UNSAFE_PUBLIC_TEXT = re.compile(
    r"[\x00-\x1f\x7f-\x9f\u2028\u2029]|(?<!\d)1[3-9]\d{9}(?!\d)|"
    r"(?:cookie|token|session|gsid|signature|device_?id|imei|phone|手机号|设备标识|签名)\s*[:=：]",
    re.IGNORECASE,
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


class TaskError(Exception):
    """Error with a fixed message suitable for logs and notifications."""


class AccessRestricted(TaskError):
    """The account owner must handle verification in an official client."""


ACCESS_HINT = "请在微博官网或官方客户端完成验证或处理访问限制后再运行"
ACCESS_MARKERS = re.compile(
    r"验证码|人机验证|安全验证|访问受限|访问限制|访问频繁|频率限制|请求过于频繁|"
    r"captcha|verifycode|too many requests|rate.limit|access.denied|security verification|risk.control",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# logging helpers
# ---------------------------------------------------------------------------


def now_text() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


def clock_text() -> str:
    return datetime.now().astimezone().strftime("%H:%M:%S")


def log(message: str) -> None:
    _ql_log_print(f"[{clock_text()}] {message}", flush=True)


def full_dry_run_requested() -> bool:
    return any(os.getenv(name, "").strip().lower() in TRUE_VALUES for name in DRY_RUN_NAMES)


def boolean_setting(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value not in TRUE_VALUES | FALSE_VALUES:
        raise ValueError(f"{name} 必须是布尔开关")
    return value in TRUE_VALUES


def bounded_float(name: str, default: float, minimum: float, maximum: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} 必须是数字") from exc
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} 必须在 {minimum:g} 到 {maximum:g} 之间")
    return value


def cookie_values(cookie: str) -> tuple[str, ...]:
    return tuple(
        value.strip()
        for part in cookie.split(";")
        for _, _, value in [part.partition("=")]
        if value.strip()
    )


def safe_public_text(value: Any, cookie: str) -> Optional[str]:
    return public_text(value, (cookie, *cookie_values(cookie)))


def public_text(value: Any, secrets: tuple[str, ...]) -> Optional[str]:
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return None
    text = str(value)
    if not text.strip() or UNSAFE_PUBLIC_TEXT.search(text):
        return None
    if any(
        text == secret or (len(secret) >= 3 and secret in text)
        for secret in secrets if secret
    ):
        return None
    return text


def profile_identity(user: Any, cookie: str) -> Optional[str]:
    return public_identity(user, (cookie, *cookie_values(cookie)))


def public_identity(user: Any, secrets: tuple[str, ...]) -> Optional[str]:
    if isinstance(user, dict):
        for key in IDENTITY_FIELDS:
            identity = public_text(user.get(key), secrets)
            if identity is not None:
                return identity
    return None


# ---------------------------------------------------------------------------
# config / accounts
# ---------------------------------------------------------------------------


@dataclass
class Account:
    index: int
    label: str
    cookie: str
    group: str
    configuration_error: str = ""
    app_params: dict[str, str] = field(default_factory=dict)
    login_pair: Optional[tuple[str, str]] = field(default=None, repr=False)
    verified_uid: str = field(default="", repr=False)


@dataclass
class Settings:
    dry_run: bool
    timeout: float
    sign_interval: float
    account_interval: float
    auto_sign: bool
    interval_ms: Optional[int]
    sort: str = "NONE"
    sign_limit: int = 0


def cookie_field(cookie: str, name: str) -> str:
    for part in cookie.split(";"):
        key, _, value = part.strip().partition("=")
        if key == name:
            return value
    return ""


def parse_account_line(index: int, line: str, *, group: str) -> Account:
    if group == PASSWORD:
        username, separator, password = line.partition("|")
        if (not separator or not username.strip() or not password.strip()
                or re.search(r"[\x00-\x1f\x7f]", username + password)):
            raise ValueError("WEIBO_ACCOUNTS 每个非空行须使用 登录账号|登录密码")
        return Account(index, "", "", group, login_pair=(username, password))
    if group == APP:
        return Account(index, "", "", group, app_params=parse_app_line(line.strip()))
    prefix, delimiter, tail = line.partition("|")
    if delimiter and "=" not in prefix:
        label = prefix.strip()
        cookie = tail.strip(" ")
    else:
        label = ""
        cookie = line.strip(" ")
    if not cookie.isascii() or re.search(r"[\x00-\x1f\x7f]", cookie):
        raise ValueError("Cookie 必须为浏览器提供的 ASCII 请求头值，且不含控制字符")
    pairs = cookie.rstrip(";").split(";")
    if not all(re.fullmatch(r"\s*[^=;\s]+=[^;]*", part) for part in pairs):
        raise ValueError("Cookie 格式无效，请复制浏览器请求头中完整的键值对")
    return Account(index, label, cookie, group)


def parse_app_line(line: str) -> dict[str, str]:
    try:
        if re.search(r"[\x00-\x1f\x7f]|%(?![0-9A-Fa-f]{2})", line):
            raise ValueError
        if line.startswith(("http://", "https://")):
            url = urllib.parse.urlsplit(line)
            if (
                url.scheme != "https" or url.netloc.lower() != "api.weibo.cn"
                or url.path != APP_LIST_PATH or url.fragment
            ):
                raise ValueError
            line = url.query
        pairs = urllib.parse.parse_qsl(
            line[1:] if line.startswith("?") else line,
            keep_blank_values=True, strict_parsing=True, errors="strict",
        )
    except ValueError as exc:
        raise ValueError("国际版需要官方 HTTPS /2/cardlist 请求或其完整查询参数") from exc
    params = dict(pairs)
    if len(params) != len(pairs) or "" in params:
        raise ValueError("国际版抓包参数含重复或空字段，请复制完整请求")
    if not all(params.get(key, "").strip() for key in APP_AUTH_FIELDS):
        raise ValueError("国际版缺少 gsid、s 或 containerid，请重新获取关注超话请求")
    return params


def load_accounts(selected_groups: set[str]) -> list[Account]:
    canonical = os.getenv("WEIBO_COOKIE", "")
    if not canonical.strip():
        canonical = os.getenv("WEIBO_COOKIES", "")
    app = os.getenv(APP_ACCOUNT_NAMES[0], "")
    if not app.strip():
        app = os.getenv(APP_ACCOUNT_NAMES[1], "")
    groups = ((WEB, canonical), (LEGACY, os.getenv("WB_COOKIE", "")), (APP, app),
              (PASSWORD, os.getenv(LOGIN_ACCOUNTS, "")))
    accounts = []
    seen_sessions: set[tuple] = set()
    for group, raw in groups:
        if group not in selected_groups:
            continue
        for line in raw.split("\n"):
            if not line.strip():
                continue
            index = len(accounts) + 1
            try:
                account = parse_account_line(index, line.rstrip("\r"), group=group)
            except ValueError as exc:
                accounts.append(Account(index, "", "", group, str(exc)))
                continue
            if group == APP:
                session = (APP, tuple(sorted((key, value) for key, value in account.app_params.items()
                                             if key not in ("v_f", "since_id"))))
            elif group == PASSWORD:
                session = (PASSWORD, account.login_pair)
            else:
                session = (WEB, account.cookie)
            if session not in seen_sessions:
                seen_sessions.add(session)
                accounts.append(account)
    return accounts


def group_dry_run(group: str) -> bool:
    if group == APP:
        return os.getenv("WEIBO_SUPERTOPIC_DRY_RUN", "0").lower() not in FALSE_VALUES
    return group == LEGACY and os.getenv("WB_DRY_RUN", "").strip().lower() in TRUE_VALUES


def load_settings(*, group: str, full_dry_run: bool) -> Settings:
    if group == PASSWORD:
        return Settings(full_dry_run, 15.0, 1.5, 0.0, True, None)
    if group == APP:
        sort = os.getenv("IS_SORT", "NONE").strip().upper()
        if sort not in {"NONE", "INCREASE", "DECREASE"}:
            raise ValueError("IS_SORT 必须是 NONE、INCREASE 或 DECREASE")
        try:
            limit = int(os.getenv("SIGN_ONCE_COUNT", "0"))
        except ValueError as exc:
            raise ValueError("SIGN_ONCE_COUNT 必须是非负整数") from exc
        if limit < 0:
            raise ValueError("SIGN_ONCE_COUNT 必须是非负整数")
        return Settings(
            dry_run=full_dry_run or group_dry_run(APP),
            timeout=APP_TIMEOUT,
            sign_interval=0.0,
            account_interval=0.0,
            auto_sign=boolean_setting("WEIBO_SUPERTOPIC_AUTO_SIGN", True),
            interval_ms=None,
            sort=sort,
            sign_limit=limit,
        )
    if group == LEGACY:
        raw_ms = os.getenv("WB_INTERVAL_MS", "500").strip()
        if not re.fullmatch(r"[0-9]{1,5}", raw_ms) or not 500 <= int(raw_ms) <= 60000:
            raise ValueError("WB_INTERVAL_MS 必须是 500 至 60000 的整数")
        legacy_dry_run = boolean_setting("WB_DRY_RUN")
        return Settings(
            dry_run=full_dry_run or legacy_dry_run,
            timeout=5.0,
            sign_interval=0.0,
            account_interval=0.0,
            auto_sign=boolean_setting("WB_AUTO_SIGN", True),
            interval_ms=int(raw_ms),
        )
    return Settings(
        dry_run=full_dry_run,
        timeout=bounded_float("WEIBO_TIMEOUT", HTTP_TIMEOUT_DEFAULT, 5.0, 60.0),
        sign_interval=bounded_float("WEIBO_SIGN_INTERVAL", SIGN_INTERVAL_DEFAULT, 0.0, 60.0),
        account_interval=bounded_float(
            "WEIBO_ACCOUNT_INTERVAL", ACCOUNT_INTERVAL_DEFAULT, 0.0, 300.0,
        ),
        auto_sign=True,
        interval_ms=None,
    )


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------


def read_limited(response: Any, limit: int) -> bytes:
    payload = response.read(limit + 1)
    if len(payload) > limit:
        raise TaskError("响应体超过安全大小限制")
    return payload


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http_get(
    url: str,
    *,
    cookie: str,
    params: Optional[dict[str, Any]] = None,
    referer: str = "https://weibo.com/",
    timeout: float,
) -> tuple[int, str]:
    if full_dry_run_requested():
        raise TaskError("预演禁止网络请求")
    if url not in (TOPIC_LIST_URL, CHECKIN_URL, PRIVACY_URL, PROFILE_INFO_URL):
        raise TaskError("拒绝未识别的微博请求地址")
    if params:
        query = urllib.parse.urlencode(params)
        url = f"{url}{'&' if '?' in url else '?'}{query}"
    xsrf = cookie_field(cookie, "XSRF-TOKEN")
    headers = {
        "User-Agent": UA,
        "Cookie": cookie,
        "Referer": referer,
        "X-Requested-With": "XMLHttpRequest",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Connection": "keep-alive",
    }
    if xsrf:
        headers["X-XSRF-TOKEN"] = xsrf
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        opener = urllib.request.build_opener(
            NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context())
        )
        with opener.open(req, timeout=timeout) as resp:
            raw = read_limited(resp, MAX_RESPONSE_BYTES)
            return resp.status, raw.decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        exc.close()
        return exc.code, ""
    except (OSError, http.client.HTTPException) as exc:
        raise TaskError("微博网络请求失败或超时") from exc


def parse_json_body(body: str) -> dict[str, Any]:
    try:
        data = json.loads(body)
    except ValueError as exc:
        if ACCESS_MARKERS.search(body):
            raise AccessRestricted(ACCESS_HINT) from None
        raise TaskError("响应不是合法 JSON") from exc
    if not isinstance(data, dict):
        raise TaskError("响应 JSON 根节点不是对象")
    return data


def check_access(status: int, data: Optional[dict[str, Any]] = None) -> None:
    if 300 <= status < 400 or status in {401, 403, 418, 429, 451}:
        raise AccessRestricted(f"HTTP {status}｜{ACCESS_HINT}")
    if data and any(
        isinstance(data.get(key), str) and ACCESS_MARKERS.search(data[key])
        for key in ("msg", "message", "errmsg", "error", "error_description")
    ):
        raise AccessRestricted(ACCESS_HINT)


# ---------------------------------------------------------------------------
# Weibo API
# ---------------------------------------------------------------------------


def verified_owner_uid(*objects: Any) -> str:
    values = {
        str(value) for obj in objects if isinstance(obj, dict)
        for key in ("uid", "idstr", "id") if (value := obj.get(key)) is not None
        and type(value) in (int, str) and re.fullmatch(r"[1-9][0-9]{3,19}", str(value))
    }
    return next(iter(values)) if len(values) == 1 else ""


def reserve_owner(result, account: Account, seen_owners: Optional[set[str]]) -> bool:
    uid = account.verified_uid
    if not uid or seen_owners is None:
        return True
    if uid in seen_owners:
        result.count("skipped")
        log(f"账号 {account.index}｜☑️ 本轮已处理官方确认的同一账号，跳过重复签到")
        return False
    seen_owners.add(uid)
    return True


def password_sync_url(url: Any) -> bool:
    if not isinstance(url, str) or not url.isascii() or re.search(r"[\x00-\x20\x7f]", url):
        return False
    try:
        parsed = urllib.parse.urlsplit(url)
        return (parsed.scheme == "https" and parsed.netloc.lower() in PASSWORD_SYNC_HOSTS
                and not parsed.fragment and PASSWORD_SYNC_PATH.fullmatch(parsed.path) is not None)
    except ValueError:
        return False


class PasswordRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if req.get_method() != "GET" or not password_sync_url(req.full_url) or not password_sync_url(newurl):
            raise AccessRestricted(ACCESS_HINT)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class PasswordSession:
    def __init__(self, timeout: float):
        self.timeout = timeout
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), PasswordRedirect(),
        )

    def request(self, url: str, form: Optional[dict[str, str]] = None, *, sync=False) -> dict[str, Any]:
        if sync:
            if form is not None or not password_sync_url(url):
                raise AccessRestricted(ACCESS_HINT)
        elif form is not None:
            if url != PASSWORD_LOGIN_URL:
                raise AccessRestricted(ACCESS_HINT)
        elif url.split("?", 1)[0] not in (PASSWORD_TOPICS_URL, CHECKIN_URL):
            raise AccessRestricted(ACCESS_HINT)
        headers = {"User-Agent": UA, "Accept": "application/json"}
        payload = None
        if form is not None:
            payload = urllib.parse.urlencode(form).encode("ascii")
            headers.update({"Content-Type": "application/x-www-form-urlencoded", "Referer": PASSWORD_LOGIN_REFERER})
        request = urllib.request.Request(url, data=payload)
        for name, value in headers.items():
            request.add_header(name, value)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                check_access(response.status)
                if response.status != 200:
                    raise TaskError("官方接口未返回可确认的状态")
                body = read_limited(response, MAX_RESPONSE_BYTES).decode("utf-8")
        except urllib.error.HTTPError as exc:
            with contextlib.closing(exc):
                check_access(exc.code)
            raise TaskError("官方接口请求失败") from None
        except (urllib.error.URLError, OSError, UnicodeError, http.client.HTTPException):
            raise TaskError("官方请求未确认且本轮不会重试") from None
        if sync:
            if ACCESS_MARKERS.search(body):
                raise AccessRestricted(ACCESS_HINT)
            return {}
        decoded = parse_json_body(body)
        check_access(200, decoded)
        return decoded

    def login(self, pair: tuple[str, str]) -> dict[str, Any]:
        result = self.request(PASSWORD_LOGIN_URL, {"username": pair[0], "password": pair[1]})
        data = result.get("data")
        if str(result.get("retcode")) != "20000000" or not isinstance(data, dict):
            raise AccessRestricted("官方未确认登录，请在微博官网或官方客户端核对登录状态")
        check_access(200, data)
        if any(data.get(key) for key in ("captcha", "captcha_url", "need_verify", "need_captcha", "verify_url")):
            raise AccessRestricted(ACCESS_HINT)
        sources = data.get("crossdomainlist", {})
        urls = list(sources.values()) if isinstance(sources, dict) else sources
        if not isinstance(urls, list) or len(urls) > 8 or not all(map(password_sync_url, urls)):
            raise AccessRestricted("官方会话同步地址不在支持范围，请在官方客户端完成登录")
        for url in urls:
            self.request(url, sync=True)
        return data

    def topics(self, secrets: tuple[str, ...]) -> list[dict[str, str]]:
        query = {"containerid": "100803_-_page_my_follow_super"}
        topics, cursors = {}, set()
        for _ in range(100):
            result = self.request(PASSWORD_TOPICS_URL + "?" + urllib.parse.urlencode(query))
            body = result.get("data")
            if type(result.get("ok")) not in (int, str) or str(result["ok"]) != "1" or not isinstance(body, dict):
                raise TaskError("官方未确认关注超话列表")
            cards = body.get("cards")
            if not isinstance(cards, list):
                raise TaskError("关注超话列表结构无法确认")
            found = self.topic_cards(cards, secrets)
            if cards and not found and not topics:
                raise TaskError("关注列表有卡片但没有可核验的超话")
            for topic in found:
                topics.setdefault(topic["id"], topic)
            page = body.get("pageInfo", {})
            if not isinstance(page, dict):
                raise TaskError("关注超话分页结构无法确认")
            cursor = page.get("since_id")
            if cursor in (None, ""):
                return list(topics.values())
            if type(cursor) not in (int, str) or len(str(cursor)) > 1024 or str(cursor) in cursors:
                raise TaskError("关注超话分页游标无效或重复")
            query["since_id"] = str(cursor)
            cursors.add(str(cursor))
        raise TaskError("超话列表超过分页安全上限")

    @staticmethod
    def topic_cards(cards: list, secrets: tuple[str, ...], depth=0) -> list[dict[str, str]]:
        if depth > 12:
            raise TaskError("关注超话卡片层级异常")
        topics = []
        for card in cards:
            if not isinstance(card, dict):
                raise TaskError("关注超话卡片结构无效")
            if isinstance(card.get("card_group"), list):
                topics.extend(PasswordSession.topic_cards(card["card_group"], secrets, depth + 1))
            if not card.get("title_sub") or not card.get("scheme"):
                continue
            try:
                scheme = urllib.parse.urlsplit(card["scheme"])
                ids = urllib.parse.parse_qs(scheme.query).get("containerid", [])
            except (ValueError, TypeError, AttributeError):
                raise TaskError("关注超话卡片标识无效") from None
            if len(ids) != 1 or not re.fullmatch(r"100808[A-Za-z0-9_-]{1,88}", ids[0]):
                raise TaskError("关注超话卡片标识未获确认")
            topics.append({
                "id": ids[0], "name": public_text(card["title_sub"], secrets) or "",
                "level": public_text(card.get("desc1"), secrets) or "",
            })
        return topics

    def sign(self, topic_id: str) -> str:
        checked = self.request(CHECKIN_URL + "?" + urllib.parse.urlencode({"api": CHECKIN_API, "id": topic_id}))
        code = checked.get("code")
        if checked.get("success") is False or checked.get("error"):
            raise TaskError("超话签到回执未确认成功")
        if str(code) == ALREADY_CODE:
            return "already_complete"
        if str(code) == "100000":
            return "success"
        raise TaskError("超话签到回执未确认成功")


def check_login(cookie: str, timeout: float) -> bool:
    status, body = http_get(PRIVACY_URL, cookie=cookie, timeout=timeout)
    check_access(status)
    try:
        data = parse_json_body(body)
    except AccessRestricted:
        raise
    except TaskError:
        return False
    check_access(status, data)
    privacy = data.get("data")
    return (
        status == 200
        and str(data.get("ok")) != "-100"
        and isinstance(privacy, dict)
        and privacy.get("privacy") is not None
    )


def fetch_profile_identity(cookie: str, timeout: float, account: Optional[Account] = None) -> Optional[str]:
    status, body = http_get(PROFILE_INFO_URL, cookie=cookie, timeout=timeout)
    check_access(status)
    if status != 200:
        return None
    try:
        data = parse_json_body(body)
    except AccessRestricted:
        raise
    except TaskError:
        return None
    check_access(status, data)
    nested = data.get("data")
    user = nested.get("user") if isinstance(nested, dict) else None
    if account is not None and str(data.get("ok")) == "1":
        account.verified_uid = verified_owner_uid(user, data.get("user"))
    return profile_identity(user, cookie) or profile_identity(data.get("user"), cookie)


def fetch_chaohua_page(
    cookie: str, page: int, timeout: float
) -> tuple[list[dict[str, str]], int, Optional[str]]:
    status, body = http_get(
        TOPIC_LIST_URL,
        cookie=cookie,
        params={"tabid": "231093_-_chaohua", "page": page},
        timeout=timeout,
    )
    check_access(status)
    if status != 200:
        raise TaskError(f"超话列表 HTTP {status}")
    data = parse_json_body(body)
    check_access(status, data)
    if type(data.get("ok")) is not int or data["ok"] != 1:
        raise TaskError("关注超话列表业务校验失败，请检查登录状态或接口变化")
    api_data = data.get("data")
    if not isinstance(api_data, dict):
        raise TaskError("超话列表 data 字段无效")
    items = api_data.get("list")
    if not isinstance(items, list):
        raise TaskError("超话列表 list 字段无效")
    raw_max = api_data.get("max_page")
    if not (
        type(raw_max) is int
        or (isinstance(raw_max, str) and re.fullmatch(r"[0-9]{1,4}", raw_max))
    ):
        raise TaskError("超话列表分页字段无效")
    max_page = int(raw_max)
    if not 0 <= max_page <= MAX_TOPIC_PAGES:
        raise TaskError("超话列表分页超出安全范围")
    collected: list[dict[str, str]] = []
    for item in items:
        oid = item.get("oid") if isinstance(item, dict) else None
        if not isinstance(oid, str) or ":" not in oid:
            raise TaskError("超话列表项目的标识无效")
        if not oid.startswith("1022:"):
            continue
        chaohua_id = oid[5:]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", chaohua_id):
            raise TaskError("超话标识格式异常")
        label = safe_public_text(item.get("topic_name"), cookie)
        collected.append({"id": chaohua_id, "name": label or ""})
    identity = profile_identity(data.get("user"), cookie) or profile_identity(
        api_data.get("user"), cookie
    )
    return collected, max(1, max_page), identity


def fetch_all_chaohua(
    cookie: str, timeout: float, account_index: int, identity: Optional[str]
) -> list[dict[str, str]]:
    collected: list[dict[str, str]] = []
    seen: set[str] = set()
    max_page = 1
    page = 1
    while page <= max_page:
        batch, reported_max, page_identity = fetch_chaohua_page(cookie, page, timeout)
        if page == 1:
            max_page = reported_max
            if not identity and page_identity:
                log(f"账号 {account_index}｜官方账号身份：{page_identity}")
        elif reported_max != max_page:
            raise TaskError("关注超话分页总数变化，请稍后重试")
        log(f"账号 {account_index}｜阶段 3/4 第 {page}/{max_page} 页已校验｜超话 {len(batch)} 项")
        for item in batch:
            if item["id"] in seen:
                continue
            seen.add(item["id"])
            collected.append(item)
        if page >= max_page:
            break
        page += 1
        time.sleep(0.8)
    return collected


def safe_reward(data: dict[str, Any], cookie: str) -> Optional[int]:
    nested = data.get("data")
    alert_title = nested.get("alert_title") if isinstance(nested, dict) else None
    for value in (alert_title, data.get("msg")):
        value = safe_public_text(value, cookie)
        if value:
            match = re.search(r"(?:获得|增加)\s*([0-9]{1,5})\s*(?:点)?(?:经验值|经验)", value)
            if match:
                return int(match[1])
    return None


def claim_topic_stage(uid, topic_id, action):
    """Share a day/owner/topic receipt across the official sign-in modes."""
    import hashlib
    import tempfile
    from datetime import timedelta, timezone

    if not re.fullmatch(r'[1-9]\d{3,19}', str(uid)) or not re.fullmatch(r'100808[0-9a-f]{28,40}', str(topic_id), re.I):
        return action()
    configured = os.getenv('WEIBO_TOPIC_STATE_DIR')
    base = Path(configured).expanduser() if configured else Path(os.getenv('QL_DIR', '/ql/data')) / 'config' / 'weibo-topic-state'
    if not base.is_absolute():
        raise TaskError('WEIBO_TOPIC_STATE_DIR 须为绝对路径')
    day = datetime.now(timezone(timedelta(hours=8))).date().isoformat()
    current = base / day
    identity = hashlib.sha256(f'{uid}|{str(topic_id).lower()}'.encode()).hexdigest()
    record = current / identity
    try:
        current.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(record, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        try:
            verified = record.read_text(encoding='ascii') == 'confirmed\n'
        except (OSError, UnicodeError):
            verified = False
        return ('already_complete', '同账号同日已确认签到', None) if verified else (
            'skipped', '此前签到仍待核验，未重复提交', None)
    except OSError:
        raise TaskError('无法保存私有签到去重记录，未发送请求') from None
    else:
        with os.fdopen(fd, 'w', encoding='ascii') as stream:
            stream.write('pending\n')
            stream.flush()
            os.fsync(stream.fileno())
    outcome, detail, reward = action()
    if outcome in {'success', 'already_complete'}:
        temporary = ''
        try:
            with tempfile.NamedTemporaryFile('w', encoding='ascii', dir=current, delete=False) as stream:
                temporary = stream.name
                stream.write('confirmed\n')
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, record)
        except OSError:
            detail += ' · 私人去重记录尚未确认'
        finally:
            if temporary:
                try:
                    os.unlink(temporary)
                except OSError:
                    pass
    return outcome, detail, reward


def sign_chaohua(
    cookie: str, chaohua_id: str, timeout: float
) -> tuple[str, str, Optional[int]]:
    params = {
        "api": CHECKIN_API,
        "id": chaohua_id,
        "location": "page_100808_super_index",
        "__rnd": int(time.time() * 1000),
    }
    status, body = http_get(
        CHECKIN_URL,
        cookie=cookie,
        params=params,
        referer=f"https://weibo.com/p/{chaohua_id}/super_index",
        timeout=timeout,
    )
    check_access(status)
    if status != 200:
        return "failed", f"签到 HTTP 错误 {status}", None
    try:
        data = parse_json_body(body)
    except AccessRestricted:
        raise
    except TaskError:
        return "failed", "签到响应非 JSON", None
    check_access(status, data)
    code = str(data.get("code", ""))
    if code == ALREADY_CODE:
        return "already_complete", "今日已签到", None
    if code in SUCCESS_CODES:
        return "success", f"签到成功（业务码 {code}）", safe_reward(data, cookie)
    if re.fullmatch(r"[0-9]{6}", code) and safe_public_text(code, cookie):
        return "failed", f"签到业务校验失败（业务码 {code}）", None
    return "failed", "签到业务校验失败，未确认签到", None


# ---------------------------------------------------------------------------
# Weibo international app API
# ---------------------------------------------------------------------------


class AppCredentialError(TaskError):
    """The app API has rejected the current authorization."""


def app_sign_url(action: str) -> str:
    # Consider only the explicit sign button returned by the official follow API.
    # A general-purpose update endpoint must never receive captured credentials.
    error = "拒绝非官方签到动作，请在微博国际版手动签到"
    if re.search(r"[\x00-\x20\x7f\\]", action):
        raise TaskError(error)
    try:
        parsed = urllib.parse.urlsplit(action)
    except ValueError:
        raise TaskError(error) from None
    if (
        parsed.scheme or parsed.netloc or parsed.fragment
        or not APP_SIGN_PATH.fullmatch(parsed.path) or "//" in parsed.path
    ):
        raise TaskError(error)
    for key, target in urllib.parse.parse_qsl(parsed.query, keep_blank_values=True):
        if key.lower() not in {"api", "action", "request_url"} or not target:
            continue
        try:
            route = urllib.parse.urlsplit(target)
        except ValueError:
            raise TaskError(error) from None
        host = route.hostname
        official_host = host and (host == "weibo.com" or host.endswith((".weibo.com", ".weibo.cn")))
        if (
            not APP_SIGN_TARGET.search(route.path)
            or route.netloc and (not official_host or route.username is not None)
            or route.scheme and (route.scheme not in {"http", "https"} or not official_host)
        ):
            raise TaskError(error)
    return APP_ORIGIN + action


def app_request(
    path: str, params: dict[str, str], timeout: float, *, method: str = "GET",
) -> dict[str, Any]:
    if full_dry_run_requested() or group_dry_run(APP):
        raise TaskError("预演禁止网络请求")
    if method == "GET" and path == APP_LIST_PATH:
        url = APP_ORIGIN + path + "?" + urllib.parse.urlencode(params)
        body = None
    elif method == "POST":
        url = app_sign_url(path)
        body = urllib.parse.urlencode(params).encode("utf-8")
    else:
        raise TaskError("拒绝未识别的国际版请求")
    headers = {
        "Accept": "*/*",
        "Accept-Language": "zh-Hans-CN;q=1, en-CN;q=0.9",
        "User-Agent": "WeiboOverseas/4.4.1 (iPhone; iOS 14.7.1; Scale/3.00)",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        opener = urllib.request.build_opener(
            NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context())
        )
        with opener.open(request, timeout=timeout) as response:
            check_access(response.status)
            if response.status != 200:
                raise TaskError(f"国际版接口 HTTP {response.status}")
            raw = read_limited(response, 2 * MAX_RESPONSE_BYTES)
    except urllib.error.HTTPError as exc:
        exc.close()
        check_access(exc.code)
        raise TaskError(f"国际版接口 HTTP {exc.code}") from None
    except (OSError, http.client.HTTPException):
        raise TaskError("国际版网络请求失败或超时") from None

    try:
        data = parse_json_body(raw.decode("utf-8-sig"))
    except UnicodeError:
        raise TaskError("国际版接口响应编码无效") from None
    check_access(200, data)
    for key in ("errno", "error_code"):
        code = data.get(key)
        if str(code) == "-100":
            raise AppCredentialError("国际版登录保护或凭据失效，请在官方客户端处理后重新获取参数")
        if str(code) == "-200":
            raise AppCredentialError("国际版缺少校验参数，请重新获取完整关注超话请求")
        if key in data and not (code is None or (type(code) is int and code == 0) or code == "0"):
            raise TaskError("国际版业务校验失败，请检查登录状态和接口参数")
    return data


def app_secrets(params: dict[str, str]) -> tuple[str, ...]:
    return tuple(
        secret
        for key, value in params.items() if key.lower() not in APP_PUBLIC_PARAMS and value
        for secret in (value, urllib.parse.quote(value, safe=""), urllib.parse.quote_plus(value))
    )


@dataclass
class AppTopic:
    name: str
    status: str
    level: int
    action: str = ""
    page: str = ""
    cursor: str = ""


def app_cards(cards: Any):
    if not isinstance(cards, list):
        raise TaskError("国际版超话列表 cards 结构错误")
    for card in cards:
        if not isinstance(card, dict):
            raise TaskError("国际版超话卡片结构错误")
        if str(card.get("card_type")) == "8":
            yield card
        if "card_group" in card:
            yield from app_cards(card["card_group"])


def app_topic(card: dict[str, Any], page: str, cursor: str, secrets: tuple[str, ...]):
    buttons = card.get("buttons")
    if not isinstance(buttons, list) or not buttons or not isinstance(buttons[0], dict):
        raise TaskError("国际版超话签到按钮缺失")
    button = buttons[0]
    status = button.get("name")
    if status not in ("签到", "已签", "已签到"):
        raise TaskError("国际版超话签到状态未知，无法确认列表")
    fields = button.get("params")
    action = fields.get("action", "") if isinstance(fields, dict) else ""
    if status == "签到" and (not isinstance(action, str) or not action):
        raise TaskError("国际版超话签到动作缺失")
    key = card.get("itemid") or action or card.get("title_sub")
    if not isinstance(key, (str, int)) or not key:
        raise TaskError("国际版超话标识缺失")
    level = re.search(r"LV\.?\s*([0-9]{1,6})", str(card.get("desc1", "")), re.IGNORECASE)
    item_page = re.search(r"super_follow_(\d+)", str(card.get("itemid", "")))
    topic = AppTopic(
        name=public_text(card.get("title_sub"), secrets) or "",
        status=status,
        level=int(level[1]) if level else 0,
        action=action if isinstance(action, str) else "",
        page=item_page[1] if item_page else page,
        cursor=cursor,
    )
    return key, topic


def fetch_app_topics(account: Account, timeout: float) -> list[AppTopic]:
    params = account.app_params
    secrets = app_secrets(params)
    topics = []
    seen_topics = set()
    seen_cursors = set()
    page, cursor, identity = "1", "", None
    for _ in range(APP_MAX_PAGES):
        data = app_request(APP_LIST_PATH, dict(params, v_f=page, since_id=cursor), timeout)
        info = data.get("cardlistInfo")
        if "cards" not in data or not isinstance(info, dict) or "since_id" not in info:
            raise TaskError("国际版缺少列表或分页字段，无法确认关注列表完整性")
        next_cursor = info["since_id"]
        if type(next_cursor) not in (str, int):
            raise TaskError("国际版分页游标格式错误")
        next_cursor = str(next_cursor)
        if len(seen_cursors) == 0:
            confirmed_self = [
                value for value in (data.get("userInfo"), data.get("user"))
                if isinstance(value, dict) and (value.get("is_self") is True or value.get("is_login_user") is True)
            ]
            account.verified_uid = verified_owner_uid(data.get("current_user"), *confirmed_self)
        if not identity:
            identity = public_identity(data.get("userInfo"), secrets) or public_identity(
                data.get("user"), secrets
            )
            if identity:
                log(f"账号 {account.index}｜官方账号身份：{identity}")
        for card in app_cards(data["cards"]):
            key, topic = app_topic(card, page, next_cursor, secrets)
            if key not in seen_topics:
                topics.append(topic)
                seen_topics.add(key)
        # Response-derived cursors and page values must never reach the log.
        log(f"账号 {account.index}｜阶段 3/4 第 {len(seen_cursors) + 1} 页已校验｜累计超话 {len(topics)} 项")
        if not next_cursor:
            return topics
        if next_cursor in seen_cursors:
            raise TaskError("国际版分页游标重复，未确认列表完整性")
        seen_cursors.add(next_cursor)
        cursor = next_cursor
        try:
            next_page = int(json.loads(cursor)["page"])
        except (ValueError, TypeError, KeyError, OverflowError):
            next_page = int(page) + 1
        page = str(next_page)
        if len(seen_cursors) < APP_MAX_PAGES:
            time.sleep(random.randint(5, 10))
    raise TaskError("国际版列表超过 100 页，未确认列表完整性")


# ---------------------------------------------------------------------------
# account runner
# ---------------------------------------------------------------------------


OUTCOMES = ("success", "already_complete", "skipped", "failed")
ICONS = ("✅", "☑️", "⏭️", "❌")


def empty_counts() -> dict[str, int]:
    return dict.fromkeys(OUTCOMES, 0)


@dataclass
class AccountResult:
    index: int
    dry_run: bool = False
    task_details: dict[str, dict[str, int]] = field(
        default_factory=lambda: {name: empty_counts() for name in TASKS}
    )
    failures: list[str] = field(default_factory=list)
    active_task: str = LOGIN_TASK
    configuration_error: bool = False
    followed_topics: Optional[int] = None
    reward: Optional[int] = None
    incomplete: Optional[str] = None
    duration: float = 0.0

    def count(self, outcome: str, detail: str = "") -> None:
        self.task_details[self.active_task][outcome] += 1
        if outcome == "failed" and detail and detail not in self.failures:
            if len(self.failures) < 3:
                self.failures.append(detail)

    def finish(self, started: float) -> None:
        for counts in self.task_details.values():
            if not any(counts.values()):
                counts["skipped"] = 1
        self.duration = time.monotonic() - started
        counts = {
            outcome: sum(task[outcome] for task in self.task_details.values())
            for outcome in OUTCOMES
        }
        log(
            f"账号 {self.index} 统计｜总任务 {sum(counts.values())}｜"
            f"{format_counts(counts)}｜耗时 {self.duration:.2f} 秒"
        )

    @property
    def failed(self) -> bool:
        return self.incomplete is not None or any(
            counts["failed"] for counts in self.task_details.values()
        )

    def public_results(self) -> list[str]:
        facts = []
        if self.followed_topics is not None:
            facts.append(f"关注超话 {self.followed_topics} 个")
        if self.reward is not None:
            facts.append(f"已确认签到经验 {self.reward} 点")
        if self.incomplete:
            facts.append(self.incomplete)
        facts.extend(self.failures)
        return facts


def format_counts(counts: dict[str, int]) -> str:
    return (
        f"成功 {counts['success']}｜已完成 {counts['already_complete']}｜"
        f"跳过 {counts['skipped']}｜失败 {counts['failed']}"
    )


@contextlib.contextmanager
def stage(account: int, number: int, name: str):
    started = time.monotonic()
    log(f"账号 {account}｜阶段 {number}/4：{name}")
    try:
        yield
    finally:
        log(f"账号 {account}｜阶段 {number}/4 耗时 {time.monotonic() - started:.2f} 秒")


def run_account(result: AccountResult, account: Account, settings: Settings, seen_owners: Optional[set[str]] = None) -> None:
    index = result.index
    with stage(index, 1, "校验 Cookie 参数"):
        if account.configuration_error:
            result.configuration_error = True
            result.count("failed", account.configuration_error)
            log(f"账号 {index}｜❌ {account.configuration_error}")
            return
        cookie = account.cookie
        label = safe_public_text(account.label, cookie)
        if label:
            log(f"账号 {index}｜备注：{label}")
        if cookie_field(cookie, "SUB") or cookie_field(cookie, "XSRF-TOKEN"):
            log(f"账号 {index}｜✅ Cookie 格式检查通过")
        else:
            log(f"账号 {index}｜⚠️ Cookie 中未检出 SUB/XSRF-TOKEN，继续校验登录态")

    identity = None
    with stage(index, 2, "登录态校验"):
        if settings.dry_run:
            result.count("skipped")
            log(f"账号 {index}｜⏭️ dry-run 跳过真实登录与身份请求")
        else:
            if not check_login(cookie, settings.timeout):
                detail = "Cookie 登录态无效，请重新获取"
                result.count("failed", detail)
                log(f"账号 {index}｜❌ {detail}")
                return
            result.count("success")
            log(f"账号 {index}｜✅ 登录态有效")
            try:
                identity = fetch_profile_identity(cookie, settings.timeout, account)
            except AccessRestricted:
                raise
            except TaskError:
                log(f"账号 {index}｜⚠️ 官方资料暂不可用，尝试从关注列表读取身份")
            if identity:
                log(f"账号 {index}｜官方账号身份：{identity}")

    result.active_task = TOPIC_TASK
    with stage(index, 3, "拉取关注超话列表"):
        if settings.dry_run:
            topics = [{"id": "dry-run-topic", "name": "预演超话"}]
            result.count("skipped")
            log(f"账号 {index}｜⏭️ dry-run 模拟关注超话 1 个")
        else:
            topics = fetch_all_chaohua(cookie, settings.timeout, index, identity)
            result.followed_topics = len(topics)
            result.count("success")
            log(f"账号 {index}｜✅ 已获取 {len(topics)} 个关注超话")

    result.active_task = SIGN_TASK
    with stage(index, 4, "超话签到"):
        if not topics:
            result.count("skipped")
            log(f"账号 {index}｜⏭️ 当前账号无关注超话，跳过签到")
            return
        if not settings.auto_sign or settings.dry_run:
            result.task_details[SIGN_TASK]["skipped"] += len(topics)
            if settings.auto_sign:
                log(f"账号 {index}｜⏭️ dry-run 模拟签到 {len(topics)} 项")
            else:
                log(f"账号 {index}｜⏭️ 只读模式，跳过签到 {len(topics)} 项")
            return
        if not reserve_owner(result, account, seen_owners):
            return
        for number, topic in enumerate(topics, 1):
            if number > 1:
                delay = (
                    settings.interval_ms / 1000
                    if settings.interval_ms is not None
                    else settings.sign_interval + random.uniform(0.5, 1.0)
                )
                time.sleep(delay)
            try:
                outcome, detail, reward = claim_topic_stage(account.verified_uid, topic["id"],
                    lambda: sign_chaohua(cookie, topic["id"], settings.timeout))
            except AccessRestricted:
                raise
            except TaskError as exc:
                outcome, detail, reward = "failed", str(exc), None
            except Exception:
                outcome, detail, reward = "failed", "签到请求发生意外错误", None
            result.count(outcome, detail)
            if reward is not None:
                result.reward = (result.reward or 0) + reward
                detail += f"｜获得 {reward} 点经验"
            name = f"「{topic['name']}」" if topic["name"] else ""
            icon = ICONS[OUTCOMES.index(outcome)]
            log(f"账号 {index}｜{icon} ({number}/{len(topics)}) {name} {detail}")


def run_password_account(result: AccountResult, account: Account, settings: Settings, seen_owners: set[str]) -> None:
    index = account.index
    with stage(index, 1, "校验微博账号密码参数"):
        if account.configuration_error or account.login_pair is None:
            result.configuration_error = True
            result.count("failed", account.configuration_error or "缺少此组登录配置")
            return
        log(f"账号 {index}｜✅ 账号参数格式通过")
    with stage(index, 2, "微博官网登录"):
        if settings.dry_run:
            result.count("skipped")
            result.active_task = TOPIC_TASK
            result.count("skipped")
            result.active_task = SIGN_TASK
            result.count("skipped")
            log(f"账号 {index}｜⏭️ dry-run 跳过密码登录、查询和超话签到")
            return
        client = PasswordSession(settings.timeout)
        identity = client.login(account.login_pair)
        account.verified_uid = verified_owner_uid(identity, identity.get("user"))
        secrets = account.login_pair
        name = public_identity(identity, secrets)
        if name:
            log(f"账号 {index}｜官方账号身份：{name}")
        result.count("success")
    result.active_task = TOPIC_TASK
    with stage(index, 3, "分页读取密码登录账号的关注超话"):
        if account.verified_uid and account.verified_uid in seen_owners:
            result.count("skipped")
            result.active_task = SIGN_TASK
            reserve_owner(result, account, seen_owners)
            return
        topics = client.topics(secrets)
        result.followed_topics = len(topics)
        result.count("success")
    result.active_task = SIGN_TASK
    with stage(index, 4, "关注超话签到"):
        if not topics:
            result.count("skipped")
            return
        if not reserve_owner(result, account, seen_owners):
            return
        for number, topic in enumerate(topics, 1):
            if number > 1:
                time.sleep(settings.sign_interval)
            def request_password_sign():
                outcome = client.sign(topic['id'])
                return outcome, '今日已签到' if outcome == 'already_complete' else '签到成功', None
            outcome, detail, _ = claim_topic_stage(account.verified_uid, topic['id'], request_password_sign)
            result.count(outcome, detail)
            label = "｜".join(part for part in (topic["name"], topic["level"]) if part)
            log(f"账号 {index}｜超话 {number}/{len(topics)}｜{label}｜{detail}")


def run_app_account(result: AccountResult, account: Account, settings: Settings, seen_owners: Optional[set[str]] = None) -> None:
    index = account.index
    with stage(index, 1, "校验微博国际版抓包参数"):
        if account.configuration_error:
            result.configuration_error = True
            result.count("failed", account.configuration_error)
            log(f"账号 {index}｜❌ {account.configuration_error}")
            return
        log(f"账号 {index}｜✅ 国际版参数格式通过")
    with stage(index, 2, "准备国际版登录态校验"):
        log(f"账号 {index}｜通过关注列表验证登录态与读取身份")
    with stage(index, 3, "分页读取国际版关注超话"):
        if settings.dry_run:
            topics = [AppTopic("预演超话甲", "已签", 2), AppTopic("预演超话乙", "签到", 1)]
            result.count("skipped")
            result.active_task = TOPIC_TASK
            result.count("skipped")
            log(f"账号 {index}｜⏭️ dry-run 模拟关注超话 {len(topics)} 个")
        else:
            result.active_task = TOPIC_TASK
            try:
                topics = fetch_app_topics(account, settings.timeout)
            except (AccessRestricted, AppCredentialError):
                result.active_task = LOGIN_TASK
                raise
            result.active_task = LOGIN_TASK
            result.count("success")
            result.active_task = TOPIC_TASK
            result.count("success")
            result.followed_topics = len(topics)
            log(f"账号 {index}｜✅ 国际版登录态有效，关注超话 {len(topics)} 项")
        if settings.sort != "NONE":
            topics.sort(key=lambda topic: topic.level, reverse=settings.sort == "DECREASE")
        log(f"账号 {index}｜国际版签到排序 {settings.sort}｜单账号请求上限 {settings.sign_limit or '不限'}")
    result.active_task = SIGN_TASK
    with stage(index, 4, "国际版超话签到"):
        if (topics and settings.auto_sign and not settings.dry_run
                and not reserve_owner(result, account, seen_owners)):
            return
        process_app_signs(result, account, settings, topics)


def process_app_signs(
    result: AccountResult, account: Account, settings: Settings, topics: list[AppTopic],
) -> None:
    index = account.index
    if not topics:
        result.count("skipped")
        log(f"账号 {index}｜⏭️ 当前账号无关注超话，跳过签到")
        return
    attempted = 0
    account_blocked = False
    for number, topic in enumerate(topics, 1):
        label = f"「{topic.name}」" if topic.name else "超话"
        prefix = f"账号 {index}｜({number}/{len(topics)}) {label}｜等级 {topic.level}"
        if topic.status != "签到":
            outcome = "skipped" if settings.dry_run else "already_complete"
            detail = "dry-run 模拟已签到" if settings.dry_run else "关注列表显示今日已签到"
        elif not settings.auto_sign:
            outcome, detail = "skipped", "只读模式，关注列表显示待签到"
        elif account_blocked:
            outcome, detail = "skipped", "账号认证或访问受限，待官方客户端处理"
        elif settings.sign_limit and attempted >= settings.sign_limit:
            outcome, detail = "skipped", "达到签到请求上限，尚有待签到超话"
            result.incomplete = detail
        elif settings.dry_run:
            attempted += 1
            outcome, detail = "skipped", "dry-run 模拟待签到"
        else:
            try:
                app_sign_url(topic.action)
                match = re.search(r'100808[0-9a-f]{28,40}', urllib.parse.unquote(topic.action), re.I)
                topic_id = match[0] if match else ''

                def request_international_sign():
                    nonlocal attempted
                    time.sleep(random.randint(15, 30))
                    attempted += 1
                    data = app_request(topic.action, dict(account.app_params, v_f=topic.page, since_id=topic.cursor),
                                       settings.timeout, method='POST')
                    if data.get('msg') != '已签到':
                        raise TaskError('未返回已签到确认，签到结果未验证')
                    return 'success', '签到成功，已收到官方确认', None

                outcome, detail, _ = claim_topic_stage(account.verified_uid, topic_id, request_international_sign)
            except (AccessRestricted, AppCredentialError) as exc:
                account_blocked = True
                outcome, detail = "failed", str(exc)
            except TaskError as exc:
                outcome, detail = "failed", str(exc)
            except Exception:
                outcome, detail = "failed", "国际版签到请求发生意外错误"
        result.count(outcome, detail)
        log(f"{prefix}｜{ICONS[OUTCOMES.index(outcome)]} {detail}")


# ---------------------------------------------------------------------------
# notification
# ---------------------------------------------------------------------------


def notification_selected() -> tuple[bool, str]:
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower() or "auto"
    if switch in FALSE_VALUES:
        return False, "QINGLONG_NOTIFY 已关闭"
    if switch in TRUE_VALUES:
        return True, "QINGLONG_NOTIFY 已开启"
    if switch != "auto":
        return False, "QINGLONG_NOTIFY 值无效"
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return False, "未配置脚本选择器"
    if not selection.strip():
        return False, "脚本选择列表为空"
    path = Path(__file__).resolve()
    identities = {*SCRIPT_IDENTITIES, path.name}
    ql_dir = os.getenv("QL_DIR")
    roots = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if ql_dir:
        roots.extend((Path(ql_dir) / "scripts", Path(ql_dir) / "data" / "scripts"))
    for root in roots:
        try:
            relative = path.relative_to(root.resolve()).as_posix()
        except ValueError:
            continue
        identities.update((relative, f"scripts/{relative}"))
    selected = any(
        fnmatch.fnmatchcase(identity.lower(), pattern)
        for pattern in re.split(r"[,;\s]+", selection.lower())
        if pattern
        for identity in identities
    )
    return selected, "当前脚本未被选择"


def load_qlapi_sender() -> Optional[Callable[..., Any]]:
    for api in (globals().get("QLAPI"), getattr(builtins, "QLAPI", None)):
        sender = getattr(api, "systemNotify", None)
        if callable(sender):
            return sender
    for module_name in ("qinglong", "QLAPI"):
        try:
            module = importlib.import_module(module_name)
        except Exception:
            continue
        sender = getattr(getattr(module, "QLAPI", module), "systemNotify", None)
        if callable(sender):
            return sender
    return None


def notification_dirs() -> list[Path]:
    paths = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    ql_dir = os.getenv("QL_DIR", "").strip()
    if ql_dir:
        paths.extend((Path(ql_dir) / "scripts", Path(ql_dir) / "data" / "scripts"))
    notify_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if notify_dir:
        paths.insert(0, Path(notify_dir))
    return paths


def load_notify_sender() -> Optional[Callable[[str, str], Any]]:
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
        if callable(sender):
            return sender
    except Exception:
        pass
    for directory in notification_dirs():
        path = directory / "notify.py"
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("qinglong_local_notify", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                return sender
        except Exception:
            continue
    return None


def send_legacy_notification(body: str) -> Optional[bool]:
    node = shutil.which("node")
    if not node:
        return None
    for directory in notification_dirs():
        helper = directory / "sendNotify.js"
        if not helper.is_file():
            continue
        command = (
            "Promise.resolve().then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3]))"
            ".then(value => { if (value === false) process.exitCode = 1; }, () => { process.exitCode = 1; });"
        )
        environment = {
            name: value for name, value in os.environ.items()
            if name not in COOKIE_NAMES + APP_ACCOUNT_NAMES + (LOGIN_ACCOUNTS,)
        }
        result = subprocess.run(
            [node, "-e", command, str(helper.resolve()), TASK_NAME, body],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=environment, timeout=15,
        )
        return result.returncode == 0
    return None


def call_qlapi(sender: Callable[..., Any], body: str) -> Any:
    payload = {"title": TASK_NAME, "content": body}
    try:
        signature = inspect.signature(sender)
    except (TypeError, ValueError):
        return sender(payload)
    mapping_call = (((payload,), {}),)
    named_calls = (((), payload), ((TASK_NAME, body), {}))
    parameters = signature.parameters
    options = named_calls + mapping_call if "title" in parameters else mapping_call + named_calls
    for args, kwargs in options:
        try:
            signature.bind(*args, **kwargs)
        except TypeError:
            continue
        return sender(*args, **kwargs)
    raise TypeError("不支持的通知参数格式")


async def wait_for_notification(delivery):
    return await asyncio.wait_for(delivery, timeout=15)


class NotificationTimeout(BaseException):
    """Interrupt a synchronous Qinglong notification without affecting task status."""


def interrupt_notification(signum, frame):
    raise NotificationTimeout


@contextlib.contextmanager
def notification_timeout():
    if not hasattr(signal, "setitimer"):
        yield
        return
    previous_handler = signal.signal(signal.SIGALRM, interrupt_notification)
    previous_timer = signal.setitimer(signal.ITIMER_REAL, 15)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_handler)
        if previous_timer[0]:
            signal.setitimer(signal.ITIMER_REAL, *previous_timer)


def send_notification(body: str, *, dry_run: bool) -> str:
    login_credentials = None
    try:
        selected, reason = notification_selected()
        if not selected:
            log(f"通知｜⏭️ {reason}")
            return "skipped"
        if dry_run:
            log("通知｜⏭️ dry-run 仅生成摘要，未调用通知接口")
            return "dry-run-simulated"
        login_credentials = os.environ.pop(LOGIN_ACCOUNTS, None)
        with open(os.devnull, "w", encoding="utf-8") as quiet, notification_timeout():
            with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
                sender = load_qlapi_sender()
                if sender is not None:
                    delivery = call_qlapi(sender, body)
                else:
                    sender = load_notify_sender()
                    delivery = sender(TASK_NAME, body) if sender is not None else send_legacy_notification(body)
                    if sender is None and delivery is None:
                        return "unavailable"
                if inspect.isawaitable(delivery):
                    delivery = asyncio.run(wait_for_notification(delivery))
                if delivery is False or (
                    isinstance(delivery, dict)
                    and ("code" in delivery and str(delivery["code"]) not in {"0", "200"})
                ):
                    raise TaskError("通知接口返回失败")
        log("通知｜✅ 已发送脱敏任务总结")
        return "sent"
    except NotificationTimeout:
        log("通知｜⚠️ 投递超过 15 秒，保留业务退出码")
        return "failed"
    except (Exception, SystemExit, KeyboardInterrupt):
        log("通知｜⚠️ 投递失败，保留业务退出码")
        return "failed"
    finally:
        if login_credentials is not None:
            os.environ[LOGIN_ACCOUNTS] = login_credentials


# ---------------------------------------------------------------------------
# Final reporting and entry point
# ---------------------------------------------------------------------------


def emit_final(
    started_wall: str,
    started_mono: float,
    mode: str,
    account_count: int,
    results: list[AccountResult],
    configuration_error: Optional[str] = None,
    interrupted: bool = False,
) -> int:
    failed = sum(item.failed for item in results)
    success = sum(not item.failed and not item.dry_run for item in results)
    skipped = account_count - success - failed
    details = {name: empty_counts() for name in TASKS}
    legacy = empty_counts()
    for item in results:
        for name in TASKS:
            for outcome in OUTCOMES:
                details[name][outcome] += item.task_details[name][outcome]
        upstream_failures = (
            item.task_details[LOGIN_TASK]["failed"] + item.task_details[TOPIC_TASK]["failed"]
        )
        if upstream_failures:
            legacy["failed"] += upstream_failures
        else:
            for outcome in OUTCOMES:
                legacy[outcome] += item.task_details[SIGN_TASK][outcome]

    if interrupted:
        business_exit, final_status = 130, "interrupted"
    elif configuration_error or (results and all(item.configuration_error for item in results)):
        business_exit, final_status = 2, "configuration-error"
    elif failed:
        business_exit = 1
        final_status = "partial-failure" if failed < account_count else "failure"
    else:
        business_exit = 0
        final_status = "dry-run" if mode == "dry-run" else "success"

    account_line = f"账号总数 {account_count}｜成功 {success}｜跳过 {skipped}｜失败 {failed}"
    mode_label = "断网预演" if mode == "dry-run" else "正式执行"
    status_label = {
        "success": "已核验成功",
        "dry-run": "预演完成",
        "configuration-error": "配置错误",
        "partial-failure": "部分账号失败",
        "failure": "账号任务失败",
        "interrupted": "任务已中断",
    }[final_status]
    summary_lines = [account_line, f"模式：{mode_label}｜最终状态：{status_label}"]
    summary_lines.extend(f"{name}｜{format_counts(details[name])}" for name in TASKS)
    account_details = []
    if configuration_error:
        summary_lines.append(f"配置错误：{configuration_error}")
    for item in results:
        facts = item.public_results()
        if facts:
            summary_lines.append(f"账号 {item.index}｜" + "｜".join(facts))
        record = {"account": item.index, "mode": "dry-run" if item.dry_run else "live",
                  "task_details": item.task_details}
        if item.followed_topics is not None:
            record["followedTopics"] = item.followed_topics
        if item.reward is not None:
            record["confirmedExperience"] = item.reward
        if item.failures:
            record["failureReasons"] = item.failures
        if item.incomplete:
            record["incompleteReason"] = item.incomplete
        account_details.append(record)

    _ql_run_footer, _ = random_text(dry_run=mode == 'dry-run', timeout=3.0)
    notify_status = (
        "skipped" if interrupted else send_notification(("\n".join(summary_lines) + "\n" + _ql_run_footer), dry_run=mode == "dry-run")
    )
    if notify_status == "unavailable":
        log("通知｜⚠️ 青龙通知接口、notify.py 与 sendNotify.js 均不可用，保留业务退出码")
    finished = now_text()
    duration = time.monotonic() - started_mono

    _ql_log_print("=" * 56)
    log(f"任务统计｜{account_line}")
    for name in TASKS:
        log(f"{name}｜{format_counts(details[name])}")
    log(f"总耗时｜{duration:.2f} 秒")
    log(f"开始时间｜{started_wall}")
    log(f"完成时间｜{finished}")
    log(f"通知状态｜{notify_status}")
    icon = "❌" if business_exit else "⏭️" if mode == "dry-run" else "✅"
    log(f"最终状态｜{icon} {status_label}（{final_status}）")
    _ql_log_print("=" * 56)
    if business_exit == 0 and mode == "dry-run":
        print("DRY_RUN_OK", flush=True)
    summary = {
        "task": CATALOG_ID,
        "name": TASK_NAME,
        "mode": mode,
        "accounts": {
            "total": account_count, "success": success, "failed": failed, "skipped": skipped,
        },
        "tasks": {
            "total": sum(legacy.values()),
            "success": legacy["success"],
            "alreadyComplete": legacy["already_complete"],
            "skipped": legacy["skipped"],
            "failed": legacy["failed"],
        },
        "task_details": details,
        "account_details": account_details,
        "status": final_status,
        "notification": notify_status,
        "startedAt": started_wall,
        "finishedAt": finished,
        "durationSeconds": round(duration, 3),
        "exitCode": business_exit,
    }
    if configuration_error:
        summary["configurationError"] = configuration_error
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return business_exit


def resolve_account_group(command_group: Optional[str]) -> str:
    configured = os.getenv("WEIBO_ACCOUNT_GROUP")
    if configured is not None:
        return configured.strip().upper()
    if command_group is not None:
        return command_group
    if any(os.getenv(name, "").strip() for name in COOKIE_NAMES + APP_ACCOUNT_NAMES):
        return "ALL"
    lines = [line.rstrip("\r") for line in os.getenv(LOGIN_ACCOUNTS, "").split("\n") if line.strip()]
    if lines:
        try:
            for index, line in enumerate(lines, 1):
                parse_account_line(index, line, group=PASSWORD)
        except ValueError:
            return "ALL"
        return "LOGIN"
    return "ALL"


def main() -> int:
    started_mono = time.monotonic()
    started_wall = now_text()
    _ql_log_print("=" * 56)
    _ql_log_print(f"{TASK_NAME}｜维护版", flush=True)
    _ql_log_print("=" * 56)
    log(f"开始时间｜{started_wall}")
    full_dry_run = full_dry_run_requested()
    parser = argparse.ArgumentParser(description=TASK_NAME)
    parser.add_argument("--account-group", type=str.upper, choices=tuple(ACCOUNT_GROUPS),
                        help="选择账号组。LOGIN 是密码登录，ALL_WITH_LOGIN 是显式混合运行。")
    args = parser.parse_args()
    selection = resolve_account_group(args.account_group)
    selected_groups = ACCOUNT_GROUPS.get(selection, set())
    accounts = load_accounts(selected_groups)
    if accounts:
        local_dry_run = all(group_dry_run(account.group) for account in accounts)
    else:
        local_dry_run = any(group_dry_run(group) for group in selected_groups or {APP, LEGACY})
    mode = "dry-run" if full_dry_run or local_dry_run else "live"
    log(f"运行模式｜{mode}")
    log(f"账号数量｜{len(accounts)}")
    try:
        for name in DRY_RUN_NAMES:
            boolean_setting(name)
        if not selected_groups:
            raise ValueError("WEIBO_ACCOUNT_GROUP 必须是 ALL、WEB、APP、LOGIN 或 ALL_WITH_LOGIN")
        if not accounts:
            raise ValueError(
                "当前账号组未配置凭据。可设置 WEIBO_COOKIE、WEIBO_SUPERTOPIC_ACCOUNTS，"
                "或者在选定密码组后填写 WEIBO_ACCOUNTS，每行一个账号"
            )
    except ValueError as exc:
        log(f"❌ 配置错误：{exc}")
        return emit_final(started_wall, started_mono, mode, len(accounts), [], str(exc))

    group_settings = {}
    for group in dict.fromkeys(account.group for account in accounts):
        try:
            group_settings[group] = load_settings(group=group, full_dry_run=full_dry_run)
        except ValueError as exc:
            group_settings[group] = exc

    results: list[AccountResult] = []
    seen_owners: set[str] = set()
    access_restricted = False
    try:
        for position, account in enumerate(accounts):
            _ql_log_account_entry(accounts, position + 1)
            _ql_log_print("-" * 56)
            started = time.monotonic()
            settings = group_settings[account.group]
            result = AccountResult(account.index, dry_run=full_dry_run or group_dry_run(account.group))
            group_label = {WEB: "网页", LEGACY: "旧网页入口", APP: "国际版", PASSWORD: "账号密码登录"}[account.group]
            log(f"账号 {account.index}｜{group_label}｜{'断网预演' if result.dry_run else '正式执行'}")
            try:
                if isinstance(settings, ValueError):
                    with stage(account.index, 1, "校验账号组设置"):
                        result.configuration_error = True
                        result.count("failed", str(settings))
                        log(f"账号 {account.index}｜❌ 配置错误：{settings}")
                else:
                    runner = {APP: run_app_account, PASSWORD: run_password_account}.get(account.group, run_account)
                    if account.group == PASSWORD and access_restricted and not result.dry_run:
                        result.count("skipped")
                        log(f"账号 {account.index}｜⏭️ 本轮已出现访问受限，停止后续密码登录")
                    else:
                        runner(result, account, settings, seen_owners)
            except TaskError as exc:
                if isinstance(exc, AccessRestricted):
                    access_restricted = True
                detail = f"{result.active_task}失败：{exc}"
                result.count("failed", detail)
                log(f"账号 {account.index}｜❌ {detail}")
            except Exception:
                detail = f"{result.active_task}发生意外错误"
                result.count("failed", detail)
                log(f"账号 {account.index}｜❌ {detail}")
            except KeyboardInterrupt:
                result.count("failed", "任务已中断")
                raise
            finally:
                result.finish(started)
                results.append(result)
            if (isinstance(settings, Settings) and not settings.dry_run and settings.account_interval
                    and position + 1 < len(accounts) and accounts[position + 1].group == account.group):
                log(f"⏱️ 等待 {settings.account_interval:g} 秒后处理下一账号")
                time.sleep(settings.account_interval)
    except KeyboardInterrupt:
        return emit_final(started_wall, started_mono, mode, len(accounts), results, interrupted=True)
    return emit_final(started_wall, started_mono, mode, len(accounts), results)



def run_web_topics(WebIdentity=Account):
    # Licensed source: 88lin/weibo-checkin, MIT.
    #!/usr/bin/env python3
    # -*- coding: utf-8 -*-
    # SPDX-License-Identifier: MIT
    """微博超话网页签到 + 可选评论（青龙维护版）。

    作者：88lin
    仓库：https://github.com/88lin/weibo-checkin
    协议：MIT
    维护版有效许可证：MIT（依据导入任务 effectiveLicense）

    保留上游接口契约（weibo.com 网页版，需登录态 Cookie）：
      签到  POST https://weibo.com/ajax_proxy/chaohua/page/checkin
      评论  POST https://weibo.com/ajax/comments/create
      评论列表 GET https://weibo.com/ajax/statuses/buildComments
      超话解析 GET https://s.weibo.com/weibo?q=<名字>超话
      最新帖  GET https://weibo.com/ajax_proxy/chaohua/page?flowId=<超话id>
      登录体检 GET https://weibo.com/ajax/setting/getPrivacy

    与已发布「微博超话签到」(api.weibo.cn / gsid 抓包) 凭据模型与评论副作用不同，
    本脚本面向网页 Cookie 账号，默认仅签到；评论需显式开启。

    环境变量见契约；WEIBO_WEB_DRY_RUN=1 完全断网预演。
    """

    import fnmatch
    import importlib
    import importlib.util
    import json
    import os
    import platform
    import random
    import re
    import ssl
    import sys
    import time
    import urllib.error
    import urllib.parse
    import urllib.request
    from dataclasses import dataclass, field
    from datetime import datetime
    from pathlib import Path
    from typing import Any, Callable, Optional

    # ---------------------------------------------------------------------------
    # constants
    # ---------------------------------------------------------------------------

    CATALOG_ID = "8484f065335f8ea3"
    TASK_NAME = "微博超话网页签到评论"
    SCRIPT_IDENTITIES = (
        CATALOG_ID,
        "candidate.py",
        "output/candidate.py",
        "weibo_web_checkin.py",
        "scripts/weibo_web_checkin.py",
        "scripts/wb.py",
        "74a9aa8b41b5634c",
    )

    UA = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
    DEFAULT_FALLBACK_TEXT = "今日超话打卡，继续加油。"
    MAX_RESPONSE_BYTES = 1_048_576
    HTTP_TIMEOUT_DEFAULT = 25.0

    TRUE_VALUES = {"1", "true", "yes", "on"}
    FALSE_VALUES = {"0", "false", "no", "off"}

    CHECKIN_OK = 100000
    CHECKIN_ALREADY = 382004


    # ---------------------------------------------------------------------------
    # logging helpers
    # ---------------------------------------------------------------------------


    def now_text() -> str:
        return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


    def clock_text() -> str:
        return datetime.now().astimezone().strftime("%H:%M:%S")


    def log(message: str) -> None:
        _ql_log_print(f"[{clock_text()}] {message}", flush=True)


    def env_flag(name: str, default: bool = False) -> bool:
        raw = os.getenv(name)
        if raw is None:
            return default
        return raw.strip().lower() in TRUE_VALUES


    def bounded_int(name: str, default: int, minimum: int, maximum: int) -> int:
        raw = os.getenv(name, "").strip()
        if not raw:
            return default
        try:
            value = int(raw)
        except ValueError as exc:
            raise ValueError(f"{name} 必须是整数") from exc
        if not minimum <= value <= maximum:
            raise ValueError(f"{name} 必须在 {minimum} 到 {maximum} 之间")
        return value


    def bounded_float(name: str, default: float, minimum: float, maximum: float) -> float:
        raw = os.getenv(name, "").strip()
        if not raw:
            return default
        try:
            value = float(raw)
        except ValueError as exc:
            raise ValueError(f"{name} 必须是数字") from exc
        if not minimum <= value <= maximum:
            raise ValueError(f"{name} 必须在 {minimum:g} 到 {maximum:g} 之间")
        return value


    def safe_identity(value: Any, secrets: list[str]) -> Optional[str]:
        if not isinstance(value, (str, int)) or isinstance(value, bool):
            return None
        text = str(value).strip()
        if not text or len(text) > 120 or re.search(r"[\r\n\x00-\x1f]|1[3-9]\d{9}", text):
            return None
        if any(secret and secret in text for secret in secrets):
            return None
        return text


    # ---------------------------------------------------------------------------
    # config / accounts
    # ---------------------------------------------------------------------------


    @dataclass
    class Account:
        index: int
        label: str
        cookie: str


    @dataclass
    class Settings:
        dry_run: bool
        topics: list[str]
        enable_comment: bool
        comment_count: int
        reply_mode: str
        delay_min: float
        delay_max: float
        jitter_minutes: float
        retries: int
        retry_backoff: float
        timeout: float
        fallback_text: str


    def parse_account_line(index: int, line: str) -> Account:
        if "|" in line:
            label, cookie = line.split("|", 1)
            label = label.strip() or f"账号{index}"
            cookie = cookie.strip()
        else:
            label = f"账号{index}"
            cookie = line.strip()
        if not cookie or "粘贴" in cookie:
            raise ValueError(f"账号 {index} Cookie 无效")
        if "=" not in cookie:
            raise ValueError(f"账号 {index} Cookie 应为浏览器请求头中的完整 key=value 内容")
        if any(ord(ch) < 32 for ch in cookie):
            raise ValueError(f"账号 {index} Cookie 不得包含控制字符")
        return Account(index=index, label=label, cookie=cookie)


    def load_accounts() -> list[Account]:
        raw = os.getenv("WEIBO_COOKIE", "")
        if not raw.strip():
            raw = os.getenv("WEIBO_WEB_COOKIE", "")
        lines = list(dict.fromkeys(line.strip() for line in raw.splitlines() if line.strip()))
        if not lines:
            raise ValueError("未配置 WEIBO_COOKIE（兼容 WEIBO_WEB_COOKIE）；每行一个账号 Cookie")
        return [parse_account_line(i, line) for i, line in enumerate(lines, start=1)]


    def load_topics() -> list[str]:
        raw = os.getenv("WEIBO_SUPERTOPICS", "").strip()
        if not raw:
            raise ValueError("未配置 WEIBO_SUPERTOPICS；填写要签到的超话名称，逗号或换行分隔")
        parts = re.split(r"[,，\n]+", raw)
        topics = [item.strip() for item in parts if item.strip()]
        if not topics:
            raise ValueError("WEIBO_SUPERTOPICS 解析后为空")
        return list(dict.fromkeys(topics))


    def load_settings() -> Settings:
        for name in ('WEIBO_DRY_RUN', 'WEIBO_WEB_DRY_RUN'):
            value = os.getenv(name, '').strip().casefold()
            if value and value not in {'1', '0', 'true', 'false', 'yes', 'no', 'on', 'off'}:
                raise ValueError(f'{name} 应使用有效的布尔开关')
        reply_mode = os.getenv("WEIBO_REPLY_MODE", "new").strip().lower() or "new"
        if reply_mode not in ("new", "reply", "mixed"):
            raise ValueError("WEIBO_REPLY_MODE 只能是 new/reply/mixed")
        fallback = " ".join(os.getenv("WEIBO_FALLBACK_TEXT", DEFAULT_FALLBACK_TEXT).split()).strip()
        if not fallback or len(fallback) > 280:
            fallback = DEFAULT_FALLBACK_TEXT
        delay_min = bounded_float("WEIBO_DELAY_MIN", 5.0, 0.0, 120.0)
        delay_max = bounded_float("WEIBO_DELAY_MAX", 15.0, 0.0, 300.0)
        if delay_min > delay_max:
            raise ValueError("WEIBO_DELAY_MIN 不能大于 WEIBO_DELAY_MAX")
        return Settings(
            dry_run=env_flag("WEIBO_WEB_DRY_RUN") or env_flag("WEIBO_DRY_RUN"),
            topics=load_topics(),
            enable_comment=env_flag("WEIBO_ENABLE_COMMENT", False),
            comment_count=bounded_int("WEIBO_COMMENT_COUNT", 1, 1, 5),
            reply_mode=reply_mode,
            delay_min=delay_min,
            delay_max=delay_max,
            jitter_minutes=bounded_float("WEIBO_JITTER_MINUTES", 0.0, 0.0, 60.0),
            retries=bounded_int("WEIBO_RETRIES", 3, 1, 5),
            retry_backoff=bounded_float("WEIBO_RETRY_BACKOFF", 4.0, 1.0, 60.0),
            timeout=bounded_float("WEIBO_TIMEOUT", HTTP_TIMEOUT_DEFAULT, 5.0, 60.0),
            fallback_text=fallback,
        )


    def cookie_field(cookie: str, name: str) -> str:
        for part in cookie.split(";"):
            key, _, value = part.strip().partition("=")
            if key == name:
                return value
        return ""


    def cookie_expiry(cookie: str) -> Optional[datetime]:
        raw = cookie_field(cookie, "ALF")
        match = re.search(r"(\d{10})", raw)
        if match and int(match.group(1)) > 10**9:
            return datetime.fromtimestamp(int(match.group(1)))
        return None


    # ---------------------------------------------------------------------------
    # HTTP
    # ---------------------------------------------------------------------------


    def read_limited(response: Any, limit: int) -> bytes:
        payload = response.read(limit + 1)
        if len(payload) > limit:
            raise RuntimeError("响应体超过安全大小限制")
        return payload


    class NoTopicRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None


    def http_request(url, *, cookie, data=None, referer='https://weibo.com/', timeout, retries, backoff):
        location = urllib.parse.urlsplit(url)
        if location.scheme != 'https' or location.netloc not in {'weibo.com', 's.weibo.com'}:
            raise TaskError('拒绝转发会话到非微博 HTTPS 域名')
        headers = {'User-Agent': UA, 'Cookie': cookie, 'Referer': referer, 'X-Requested-With': 'XMLHttpRequest',
                   'Accept': 'application/json, text/plain, */*'}
        xsrf = cookie_field(cookie, 'XSRF-TOKEN')
        if xsrf:
            headers['X-Xsrf-Token'] = xsrf
        raw_data = None
        if data is not None:
            raw_data = urllib.parse.urlencode(data).encode('utf-8')
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        opener = urllib.request.build_opener(NoTopicRedirect())
        attempts = min(retries, 5) if data is None else 1
        for index in range(attempts):
            req = urllib.request.Request(url, data=raw_data, headers=headers)
            try:
                with opener.open(req, timeout=timeout) as response:
                    status, raw = response.status, read_limited(response, MAX_RESPONSE_BYTES)
            except urllib.error.HTTPError as exc:
                with exc:
                    check_access(exc.code)
                    return exc.code, ''
            except OSError:
                if index == attempts - 1:
                    raise TaskError('微博请求未确认，本轮未重复提交写入') from None
                sleep_jitter(backoff * (2**index), dry_run=False)
                continue
            text = raw.decode('utf-8', 'replace')
            try:
                parsed = json.loads(text)
            except ValueError:
                if ACCESS_MARKERS.search(text) or 'retcode=6102' in text:
                    raise AccessRestricted(ACCESS_HINT) from None
                parsed = None
            if isinstance(parsed, dict) and (parsed.get('ok') == -100 or str(parsed.get('code')) in {'401','403','429'}):
                raise AccessRestricted(ACCESS_HINT)
            check_access(status, parsed if isinstance(parsed, dict) else None)
            return status, text
        raise TaskError('微博请求未确认')


    def sleep_jitter(seconds: float, *, dry_run: bool) -> None:
        if dry_run or seconds <= 0:
            return
        log(f"… 随机间隔 {seconds:.0f}s（请求间隔）")
        time.sleep(seconds)


    # ---------------------------------------------------------------------------
    # public text (一言)
    # ---------------------------------------------------------------------------


    def fetch_public_texts(count, *, fallback, timeout, dry_run):
        explicit = os.getenv('WEIBO_FALLBACK_TEXT')
        if explicit is not None and explicit.strip():
            if len(explicit) > 280:
                raise ValueError('WEIBO_FALLBACK_TEXT 不能超过 280 字')
            return [explicit] * count, '显式正文'
        texts = [random_text((fallback,), dry_run=dry_run, timeout=min(timeout, 3), max_length=280)[0]
                 for _ in range(count)]
        return texts, '共享随机文案'


    # ---------------------------------------------------------------------------
    # Weibo API
    # ---------------------------------------------------------------------------


    def check_cookie(cookie: str, settings: Settings) -> bool:
        status, body = http_request(
            "https://weibo.com/ajax/setting/getPrivacy",
            cookie=cookie,
            timeout=settings.timeout,
            retries=settings.retries,
            backoff=settings.retry_backoff,
        )
        try:
            data = json.loads(body)
        except ValueError:
            return False
        if status == 200 and data.get("ok") == -100:
            return False
        return status == 200 and (data.get("data") or {}).get("privacy") is not None


    def search_topic(name: str, cookie: str, settings: Settings, cache: dict[str, str]) -> Optional[str]:
        if name in cache:
            return cache[name]
        query = urllib.parse.quote(f"{name}超话")
        status, body = http_request(
            f"https://s.weibo.com/weibo?q={query}",
            cookie=cookie,
            referer="https://s.weibo.com/",
            timeout=settings.timeout,
            retries=settings.retries,
            backoff=settings.retry_backoff,
        )
        if status != 200:
            log(f"  搜索页 HTTP {status}，可能触发风控")
            return None
        if "login.sina.com.cn" in body or "retcode=6102" in body:
            log("  搜索被重定向到登录页 → Cookie 已失效")
            return None
        ids = list(dict.fromkeys(re.findall(r"100808[0-9a-f]{28,}", body)))
        if not ids:
            return None
        for cid in ids:
            idx = body.find(cid)
            ctx = re.sub(r"<[^>]+>", "", body[max(0, idx - 300) : idx])
            if f"{name}超话" in ctx or f"#{name}#" in ctx:
                cache[name] = cid
                return cid
        log("  搜索结果未精确匹配指定超话")
        return None


    def do_checkin(page_id: str, cookie: str, settings: Settings) -> tuple[str, str]:
        """Return (status, detail) where status in success|already|failed."""
        _, body = http_request(
            "https://weibo.com/ajax_proxy/chaohua/page/checkin",
            cookie=cookie,
            data={
                "scene_id": "pc_checkin",
                "page_id": page_id,
                "timezone": "Asia/Shanghai",
                "lang": "zh-cn",
                "plat": platform.platform(),
                "ua": UA,
            },
            timeout=settings.timeout,
            retries=settings.retries,
            backoff=settings.retry_backoff,
        )
        try:
            data = json.loads(body)
        except ValueError:
            return "failed", "签到响应非 JSON"
        code = data.get("code")
        if code == CHECKIN_OK:
            title = str(data.get("title") or "")
            sub = str(data.get("sub_title") or "")
            detail = "签到成功"
            extra = "，".join(part for part in (title, sub) if part)
            if extra:
                detail = f"{detail}（{extra}）"
            return "success", detail
        if code == CHECKIN_ALREADY:
            return "already", "今日已签"
        return "failed", f"签到失败 code={code}"


    def latest_post(page_id: str, cookie: str, settings: Settings) -> Optional[tuple[str, str, str]]:
        _, body = http_request(
            f"https://weibo.com/ajax_proxy/chaohua/page?flowId={page_id}",
            cookie=cookie,
            timeout=settings.timeout,
            retries=settings.retries,
            backoff=settings.retry_backoff,
        )
        try:
            data = json.loads(body)
        except ValueError:
            return None
        items = data.get("items") or (data.get("data") or {}).get("items") or []
        for item in items:
            feed = item.get("data") or {}
            mid = feed.get("mid") or feed.get("id")
            if mid and str(mid).isdigit() and len(str(mid)) >= 15:
                text = re.sub(r"\s+", " ", feed.get("text_raw") or feed.get("text") or "")[:40]
                uid = str((feed.get("user") or {}).get("id") or "")
                return str(mid), text, uid
        return None


    def list_comments(mid: str, cookie: str, settings: Settings, count: int = 20) -> list[dict[str, str]]:
        status, body = http_request(
            "https://weibo.com/ajax/statuses/buildComments?is_reload=1"
            f"&id={mid}&is_show_bulletin=3&is_mix=0&count={count}&fetch_level=0&locale=en-US",
            cookie=cookie,
            timeout=settings.timeout,
            retries=settings.retries,
            backoff=settings.retry_backoff,
        )
        try:
            data = json.loads(body)
        except ValueError:
            return []
        if status >= 400 and data.get("ok") == 0:
            return []
        out: list[dict[str, str]] = []
        for item in data.get("data") or []:
            if item.get("id"):
                out.append(
                    {
                        "id": str(item["id"]),
                        "user_id": str((item.get("user") or {}).get("id") or ""),
                    }
                )
        return out


    def do_comment(
        mid: str,
        text: str,
        cookie: str,
        settings: Settings,
        *,
        reply_to: Optional[str] = None,
        author_uid: str = "",
        my_uid_box: dict[str, str],
    ) -> tuple[str, str]:
        payload = {
            "id": mid,
            "comment": text,
            "pic_id": "",
            "is_repost": "0",
            "comment_ori": "0",
            "is_comment": "0",
            "fp": "",
        }
        if reply_to:
            payload["rootid"] = reply_to
        if author_uid:
            payload["uid"] = author_uid
        status, body = http_request(
            "https://weibo.com/ajax/comments/create",
            cookie=cookie,
            data=payload,
            timeout=settings.timeout,
            retries=settings.retries,
            backoff=settings.retry_backoff,
        )
        try:
            data = json.loads(body)
        except ValueError:
            return "failed", f"评论响应非 JSON（HTTP {status}）"
        if data.get("ok") == 1:
            user = (data.get("data") or {}).get("user") or {}
            my = str(user.get("id") or "")
            if my:
                my_uid_box["uid"] = my
            for key in ("screen_name", "name", "idstr", "id"):
                ident = safe_identity(user.get(key), [cookie])
                if ident:
                    my_uid_box["identity"] = ident
                    break
            where = "楼中楼" if reply_to else "主楼"
            return "success", f"评论成功[{where}]"
        if data.get("ok") == -100:
            return "failed", "评论失败：登录态失效"
        return "failed", f"评论失败 ok={data.get('ok')}"


    # ---------------------------------------------------------------------------
    # account runner
    # ---------------------------------------------------------------------------


    @dataclass
    class AccountStats:
        total: int = 0
        success: int = 0
        already: int = 0
        skipped: int = 0
        failed: int = 0


    @dataclass
    class AccountResult:
        index: int
        label: str
        identity: Optional[str]
        ok: bool
        detail: str
        duration: float
        stats: AccountStats = field(default_factory=AccountStats)


    def run_account(account: Account, settings: Settings, seen_owner_ids) -> AccountResult:
        started = time.monotonic()
        stats = AccountStats()
        identity: Optional[str] = None
        cache: dict[str, str] = {}
        my_uid_box: dict[str, str] = {}
        display = f"账号{account.index}"

        log(f"账号 {account.index}（{display}）｜阶段 1/4：校验 Cookie 参数")
        expiry = cookie_expiry(account.cookie)
        if expiry:
            days = (expiry - datetime.now()).days
            if days < 0 and not settings.dry_run:
                stats.failed += 1
                stats.total += 1
                duration = time.monotonic() - started
                log(f"账号 {account.index}｜❌ Cookie 已过期（ALF）")
                log(
                    f"账号 {account.index} 统计｜总任务 {stats.total}｜成功 {stats.success}｜"
                    f"已完成 {stats.already}｜跳过 {stats.skipped}｜失败 {stats.failed}｜耗时 {duration:.2f} 秒"
                )
                return AccountResult(account.index, display, None, False, "Cookie 已过期", duration, stats)
            if days <= 7:
                log(f"账号 {account.index}｜⚠️ Cookie 将于 {expiry:%m-%d} 过期（约 {days} 天）")
        log(f"账号 {account.index}｜✅ Cookie 格式有效，未输出凭据")

        if settings.jitter_minutes > 0 and not settings.dry_run:
            wait = random.uniform(0, settings.jitter_minutes * 60)
            log(f"账号 {account.index}｜启动抖动 {wait / 60:.1f} 分钟…")
            time.sleep(wait)

        log(f"账号 {account.index}｜阶段 2/4：{'预演登录体检' if settings.dry_run else '登录态体检'}")
        stage2 = time.monotonic()
        if settings.dry_run:
            log(f"账号 {account.index}｜⏭️ dry-run 跳过真实登录请求｜阶段耗时 {time.monotonic() - stage2:.2f} 秒")
        else:
            if not check_cookie(account.cookie, settings):
                stats.failed += 1
                stats.total += 1
                duration = time.monotonic() - started
                log(f"账号 {account.index}｜❌ Cookie 登录态无效")
                log(
                    f"账号 {account.index} 统计｜总任务 {stats.total}｜成功 {stats.success}｜"
                    f"已完成 {stats.already}｜跳过 {stats.skipped}｜失败 {stats.failed}｜耗时 {duration:.2f} 秒"
                )
                return AccountResult(account.index, display, None, False, "登录态无效", duration, stats)
            official = WebIdentity(account.index, '', account.cookie, WEB)
            identity = fetch_profile_identity(account.cookie, settings.timeout, official)
            if not official.verified_uid:
                raise TaskError('未能确认官方账号编号，未提交签到或评论')
            if official.verified_uid in seen_owner_ids:
                stats.skipped += 1
                stats.total += 1
                return AccountResult(account.index, display, None, True, '同一官方账号已处理', time.monotonic() - started, stats)
            seen_owner_ids.add(official.verified_uid)
            my_uid_box['uid'] = official.verified_uid
            if identity:
                log(f'账号 {account.index}｜官方账号 {identity}')
            log(f"账号 {account.index}｜✅ 登录态有效｜阶段耗时 {time.monotonic() - stage2:.2f} 秒")

        log(f"账号 {account.index}｜阶段 3/4：准备评论公开内容")
        comment_texts: list[str] = []
        content_source = "未启用评论"
        if settings.enable_comment:
            comment_texts, content_source = fetch_public_texts(
                settings.comment_count,
                fallback=settings.fallback_text,
                timeout=settings.timeout,
                dry_run=settings.dry_run,
            )
            log(
                f"账号 {account.index}｜✅ 评论内容已准备，来源：{content_source}，"
                f"条数：{len(comment_texts)}"
            )
        else:
            log(f"账号 {account.index}｜⏭️ 未开启 WEIBO_ENABLE_COMMENT，仅签到")

        log(f"账号 {account.index}｜阶段 4/4：{'预演' if settings.dry_run else '执行'}超话签到"
            f"{'与评论' if settings.enable_comment else ''}")
        topics = list(settings.topics)
        if not settings.dry_run:
            random.shuffle(topics)

        for idx, name in enumerate(topics):
            if idx:
                sleep_jitter(random.uniform(settings.delay_min, settings.delay_max), dry_run=settings.dry_run)
            log(f"账号 {account.index}｜▶ 超话「{name}」")
            stats.total += 1
            try:
                if settings.dry_run:
                    stats.skipped += 1
                    log(f"账号 {account.index}｜⏭️ 预演：将解析并签到「{name}」（未执行）")
                    if settings.enable_comment:
                        stats.total += 1
                        stats.skipped += 1
                        log(f"账号 {account.index}｜⏭️ 预演：将发表评论（未执行，未访问一言）")
                    continue

                cid = search_topic(name, account.cookie, settings, cache)
                if not cid:
                    stats.failed += 1
                    log(f"账号 {account.index}｜❌ 未解析到超话「{name}」")
                    continue
                def sign_request():
                    result, message = do_checkin(cid, account.cookie, settings)
                    return ('already_complete' if result == 'already' else result), message, None
                status, detail, _ = claim_topic_stage(my_uid_box['uid'], cid, sign_request)
                if status == "success":
                    stats.success += 1
                    log(f"账号 {account.index}｜✅ {detail}")
                elif status == "already_complete":
                    stats.already += 1
                    log(f"账号 {account.index}｜☑️ {detail}")
                elif status == 'skipped':
                    stats.skipped += 1
                    log(f"账号 {account.index}｜⏭️ {detail}")
                    continue
                else:
                    stats.failed += 1
                    log(f"账号 {account.index}｜❌ {detail}")
                    continue

                if not settings.enable_comment:
                    continue

                sleep_jitter(
                    random.uniform(max(settings.delay_min, 3), max(settings.delay_max, 8)),
                    dry_run=False,
                )
                post = latest_post(cid, account.cookie, settings)
                if not post:
                    stats.total += 1
                    stats.skipped += 1
                    log(f"账号 {account.index}｜⏭️ 未取到最新帖，跳过评论")
                    continue
                mid, preview, author_uid = post
                log(f"账号 {account.index}｜已定位最新帖，正文已隐藏")
                targets: Optional[list[dict[str, str]]] = None
                if settings.reply_mode in ("reply", "mixed"):
                    my_uid = my_uid_box.get("uid", "")
                    all_c = list_comments(mid, account.cookie, settings, 20)
                    targets = [c for c in all_c if not my_uid or c["user_id"] != my_uid]
                    if not targets and all_c:
                        log(f"账号 {account.index}｜⚠️ 无法排除自身评论，回退主楼")

                for i, text in enumerate(comment_texts):
                    if any(len(secret) >= 4 and secret in text for secret in cookie_values(account.cookie)):
                        raise TaskError('评论文案含账号凭据，已停止发布')
                    stats.total += 1
                    reply_to = None
                    if settings.reply_mode == "reply" or (settings.reply_mode == "mixed" and i % 2 == 1):
                        if targets:
                            chosen = random.choice(targets)
                            targets.remove(chosen)
                            reply_to = chosen["id"]
                    c_status, c_detail = do_comment(
                        mid,
                        text,
                        account.cookie,
                        settings,
                        reply_to=reply_to,
                        author_uid=author_uid,
                        my_uid_box=my_uid_box,
                    )
                    if c_status == "success":
                        stats.success += 1
                        if my_uid_box.get("identity") and not identity:
                            identity = my_uid_box["identity"]
                            display = identity
                            log(f"账号 {account.index}｜官方账号身份：{identity}")
                        log(f"账号 {account.index}｜✅ {c_detail}")
                    else:
                        stats.failed += 1
                        log(f"账号 {account.index}｜❌ {c_detail}")
                    if i < len(comment_texts) - 1:
                        sleep_jitter(
                            random.uniform(max(settings.delay_min, 8), max(settings.delay_max, 20)),
                            dry_run=False,
                        )
            except AccessRestricted:
                raise
            except Exception as exc:
                stats.failed += 1
                log(f"账号 {account.index}｜❌ 超话异常：{type(exc).__name__}")

        duration = time.monotonic() - started
        ok = stats.failed == 0
        detail = (
            f"超话 {len(topics)}；成功 {stats.success}；已完成 {stats.already}；"
            f"跳过 {stats.skipped}；失败 {stats.failed}"
        )
        log(
            f"账号 {account.index} 统计｜总任务 {stats.total}｜成功 {stats.success}｜"
            f"已完成 {stats.already}｜跳过 {stats.skipped}｜失败 {stats.failed}｜耗时 {duration:.2f} 秒"
        )
        return AccountResult(account.index, display, identity, ok, detail, duration, stats)


    # ---------------------------------------------------------------------------
    # notify
    # ---------------------------------------------------------------------------


    def notification_selected() -> tuple[bool, str]:
        switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower() or "auto"
        if switch in FALSE_VALUES:
            return False, "QINGLONG_NOTIFY 已关闭"
        if switch in TRUE_VALUES:
            return True, "全局开关已启用"
        if switch != "auto":
            return False, "QINGLONG_NOTIFY 值无效，已安全跳过"
        if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
            return True, "auto 默认对本维护任务启用"
        raw = os.getenv("QINGLONG_NOTIFY_SCRIPTS", "")
        if not raw.strip():
            return False, "脚本选择列表为空"
        selectors = [item for item in re.split(r"[,;\s]+", raw) if item]
        for selector in selectors:
            if selector == "*" or any(fnmatch.fnmatch(ident, selector) for ident in SCRIPT_IDENTITIES):
                return True, f"脚本选择器 {selector} 已匹配"
        return False, "当前脚本未被选择"


    def load_notify_sender() -> Optional[Callable[[str, str], Any]]:
        try:
            module = importlib.import_module("notify")
            sender = getattr(module, "send", None)
            if callable(sender):
                return sender
        except Exception:
            pass
        paths: list[Path] = []
        notify_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
        if notify_dir:
            paths.append(Path(notify_dir) / "notify.py")
        paths.extend([Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")])
        for path in paths:
            if not path.is_file():
                continue
            try:
                spec = importlib.util.spec_from_file_location("qinglong_local_notify", path)
                if spec is None or spec.loader is None:
                    continue
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                sender = getattr(module, "send", None)
                if callable(sender):
                    return sender
            except Exception:
                continue
        return None


    def send_notification(body: str, *, dry_run: bool) -> str:
        selected, reason = notification_selected()
        if not selected:
            log(f"通知｜⏭️ {reason}")
            return "skipped"
        if dry_run:
            log("通知｜⏭️ dry-run 仅生成摘要，不调用可能联网的通知模块")
            return "dry-run-simulated"
        sender = load_notify_sender()
        if sender is None:
            log("通知｜⚠️ 未找到青龙 notify.py；业务退出码保持不变")
            return "unavailable"
        try:
            sender(TASK_NAME, body)
            log("通知｜✅ 已发送脱敏任务总结")
            return "sent"
        except Exception as exc:  # noqa: BLE001
            log(f"通知｜⚠️ 发送失败：{type(exc).__name__}；业务退出码保持不变")
            return "failed"


    # ---------------------------------------------------------------------------
    # main
    # ---------------------------------------------------------------------------


    def emit_final(
        *,
        started_wall: str,
        started_mono: float,
        mode: str,
        results: list[AccountResult],
        configuration_error: Optional[str] = None,
        dry_run: bool = False,
    ) -> int:
        total = len(results)
        success = sum(1 for item in results if item.ok)
        failed = sum(1 for item in results if not item.ok)
        task_total = sum(item.stats.total for item in results)
        task_success = sum(item.stats.success for item in results)
        task_already = sum(item.stats.already for item in results)
        task_skipped = sum(item.stats.skipped for item in results)
        task_failed = sum(item.stats.failed for item in results)

        if configuration_error:
            business_exit = 2
            final_status = "configuration-error"
        elif failed:
            business_exit = 1
            final_status = "partial-failure" if success else "failure"
        else:
            business_exit = 0
            final_status = "dry-run" if mode == "dry-run" else "success"

        notification_body = (
            f"模式：{mode}\n账号总数：{total}\n成功账号：{success}\n失败账号：{failed}\n"
            f"最终状态：{final_status}"
        )
        if configuration_error:
            notification_body += "\n配置检查：失败"
        footer, _ = random_text(dry_run=dry_run or bool(configuration_error), timeout=3.0)
        notify_status = send_notification(f"{notification_body}\n{footer}", dry_run=dry_run)
        finished = now_text()
        duration = time.monotonic() - started_mono

        _ql_log_print("=" * 56)
        log(f"任务统计｜账号总数 {total}｜成功账号 {success}｜失败账号 {failed}")
        log(
            "子任务统计｜"
            f"总任务 {task_total}｜成功 {task_success}｜已完成 {task_already}｜"
            f"跳过 {task_skipped}｜失败 {task_failed}"
        )
        log(f"总耗时｜{duration:.2f} 秒")
        log(f"开始时间｜{started_wall}")
        log(f"完成时间｜{finished}")
        log(f"通知状态｜{notify_status}")
        log(f"最终状态｜{'✅' if business_exit == 0 else '❌'} {final_status}")
        _ql_log_print("=" * 56)
        summary = {
            "task": CATALOG_ID,
            "name": TASK_NAME,
            "mode": mode,
            "accounts": {"total": total, "success": success, "failed": failed},
            "tasks": {
                "total": task_total,
                "success": task_success,
                "alreadyComplete": task_already,
                "skipped": task_skipped,
                "failed": task_failed,
            },
            "status": final_status,
            "notification": notify_status,
            "startedAt": started_wall,
            "finishedAt": finished,
            "durationSeconds": round(duration, 3),
            "exitCode": business_exit,
        }
        _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
        if business_exit == 0 and mode == "dry-run":
            print("DRY_RUN_OK", flush=True)
        print(footer, flush=True)
        return business_exit


    def main() -> int:
        started_mono = time.monotonic()
        started_wall = now_text()
        _ql_log_print("=" * 56)
        _ql_log_print(f"{TASK_NAME}｜维护版", flush=True)
        _ql_log_print("=" * 56)
        log(f"开始时间｜{started_wall}")

        try:
            settings = load_settings()
            accounts = load_accounts()
        except ValueError as exc:
            mode = "dry-run" if (env_flag("WEIBO_WEB_DRY_RUN") or env_flag("WEIBO_DRY_RUN")) else "live"
            log(f"运行模式｜{mode}")
            log("账号数量｜0")
            log(f"❌ 配置错误：{exc}")
            return emit_final(
                started_wall=started_wall,
                started_mono=started_mono,
                mode=mode,
                results=[],
                configuration_error=str(exc),
                dry_run=mode == "dry-run",
            )

        mode = "dry-run" if settings.dry_run else "live"
        log(f"运行模式｜{mode}")
        log(f"账号数量｜{len(accounts)}")
        log(
            f"超话数量｜{len(settings.topics)}；评论｜"
            f"{'开启/' + settings.reply_mode + '/' + str(settings.comment_count) if settings.enable_comment else '关闭'}"
        )

        results: list[AccountResult] = []
        seen_owner_ids = set()
        for index, account in enumerate(accounts, 1):
            _ql_log_account_entry(accounts, index)
            _ql_log_print(f"════ 账号 {index}/{len(accounts)} 开始 ════")
            try:
                results.append(run_account(account, settings, seen_owner_ids))
            except Exception as exc:  # noqa: BLE001
                duration = time.monotonic() - started_mono
                log(f"账号 {account.index}｜❌ 未处理异常：{type(exc).__name__}")
                log(
                    f"账号 {account.index} 统计｜总任务 1｜成功 0｜已完成 0｜跳过 0｜失败 1｜耗时 {duration:.2f} 秒"
                )
                results.append(
                    AccountResult(
                        account.index,
                        f"账号{account.index}",
                        None,
                        False,
                        type(exc).__name__,
                        duration,
                        AccountStats(total=1, failed=1),
                    )
                )

            log(f"════ 账号 {index} 结束 ════")
            log(f"📊 账号进度 {index}/{len(accounts)} ({index / len(accounts):.1%})")
        return emit_final(
            started_wall=started_wall,
            started_mono=started_mono,
            mode=mode,
            results=results,
            dry_run=settings.dry_run,
        )
    return main()


def run_campaign(arguments):
    # Licensed source: qqqqqqiu0804/weibo-chaohua-checkin, MIT.
    #!/usr/bin/env python3
    # 上游归属: qqqqqqiu0804/weibo-chaohua-checkin，account2_daily.py
    # 上游提交: b59b2220eb25a77c0c65f2d106015bfb891b9ddc
    # 许可证: MIT，沿用上游许可。输入源码未包含独立版权声明。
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
    """
    微博黄婷婷超话签到，以及显式启用的评论、带标签转发，发布后保留。
    每天默认北京时间 08:15 执行，计划为维护版新增，可在青龙修改。

    配置 WEIBO_ACCOUNTS，每个非空行一个 m.weibo.cn 的完整 Cookie。
    浏览器登录 https://m.weibo.cn 后，在开发者工具的网络面板复制该站请求的
    Cookie 请求头值。保留其中分号、等号，切勿提供给第三方或写入仓库。
    默认仅签到。WEIBO_TASKS=checkin,comment,repost 显式开启公开互动，
    默认每日评论 4 条、转发 2 条，均保留、不删除。内容先取一言并署名，失败
    使用本地模板。WEIBO_TAG 或 --tag 可覆盖 #黄婷婷[超话]#。
    WEIBO_DRY_RUN=1 或 --dry-run 完全断网，不修改任何本地状态。
    --force 忽略当日已完成配额，但仍拒绝重试结果不确定的公开发布。

    可选 --data-dir / WEIBO_DATA_DIR 指定原 data-htt2 目录，单账号时兼容
    session.json（version 2 cookies）、config.json、state.json（version 4 history）。
    仅在未配置 WEIBO_ACCOUNTS 时读取指定目录的 session.json，不调用 weibo-exp。
    config.json 支持 comment_limit、repost_limit、comment_templates、max_feed_pages、
    max_posts_per_topic。多账号按 Cookie 摘要隔离存储，每次请求后原子保存续期 Cookie。
    状态以官方 UID 绑定，并按天保留七天记录。状态目录应保留，以避免重复公开发布。
    发布前写入待确认记录。超时、响应不明或中断后须人工核对网页与 state.json 的
    pending 字段，确认是否发布成功再恢复，--force 不绕过该保护。
    """

    import argparse
    import contextlib
    import datetime
    import fnmatch
    import hashlib
    import html
    import http.cookiejar
    import http.client
    import json
    import os
    import pathlib
    import random
    import re
    import subprocess
    import sys
    import tempfile
    import time
    import urllib.error
    import urllib.parse
    import urllib.request
    import fcntl

    legacy_combo = "--legacy-combo" in arguments
    arguments = [item for item in arguments if item != "--legacy-combo"]
    BASE = "https://m.weibo.cn"
    TOPIC_ID = "100808b0cbb89cb1591ec01a568798e0d788ed"
    DEFAULT_TAG = "#黄婷婷[超话]#"
    TITLE = "微博移动网页关注超话签到" if legacy_combo else "微博黄婷婷超话每日任务"
    CATALOG = "60bd73f06f55fa82"
    UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1"
    ENABLED = {"1", "true", "yes", "on"}
    DISABLED = {"0", "false", "no", "off"}




    class TaskError(Exception):
        pass


    def log(message):
        _ql_log_print("[%s] %s" % (datetime.datetime.now().strftime("%H:%M:%S"), message), flush=True)


    def load_json(path, default):
        if not path.exists():
            return default
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(value, dict):
                raise ValueError()
            return value
        except (OSError, ValueError):
            raise TaskError("本地配置或进度文件无效，请人工核对") from None


    def save_json(path, value):
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".weibo-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(value, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)


    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None


    def parse_cookie_line(line):
        if "\r" in line or "\n" in line:
            raise TaskError("Cookie 不得包含换行")
        cookies = []
        for part in line.split(";"):
            if not part.strip():
                continue
            name, separator, value = part.strip().partition("=")
            if not separator or not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name) or not value:
                raise TaskError("Cookie 格式无效，应为完整请求头值")
            cookies.append({"name": name, "value": value, "domain": "m.weibo.cn", "path": "/", "secure": True, "host_only": True})
        if not cookies:
            raise TaskError("账号 Cookie 为空")
        return cookies


    class Weibo:
        def __init__(self, cookies, session_path, session):
            self.jar = http.cookiejar.CookieJar()
            self.path = session_path
            self.session = session
            for item in cookies:
                domain = item.get("domain", "").lower()
                if domain.lstrip(".") not in {"m.weibo.cn", "weibo.cn"}:
                    continue
                self.jar.set_cookie(http.cookiejar.Cookie(
                    0, item["name"], item["value"], None, False, domain,
                    not item.get("host_only", False), domain.startswith("."),
                    item.get("path") or "/", True, bool(item.get("secure", False)),
                    item.get("expires"), False, None, None, {}, False))
            self.opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPCookieProcessor(self.jar))

        def persist(self):
            if self.path is None:
                return
            self.session["cookies"] = [
                {"name": c.name, "value": c.value, "domain": c.domain, "path": c.path,
                 "host_only": not c.domain_specified, "secure": c.secure, "expires": c.expires}
                for c in self.jar]
            self.session["updated_at"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
            save_json(self.path, self.session)

        def request(self, method, target, form=None, button=False):
            url = urllib.parse.urljoin(BASE + "/", target)
            parsed = urllib.parse.urlsplit(url)
            if parsed.scheme != "https" or parsed.netloc != "m.weibo.cn" or parsed.username:
                raise TaskError("接口地址不在允许的微博 HTTPS 域名内")
            data = urllib.parse.urlencode(form).encode() if form is not None else None
            req = urllib.request.Request(url, data=data, method=method, headers={
                "User-Agent": UA, "Accept": "application/json", "Referer": BASE + "/",
                "X-Requested-With": "XMLHttpRequest",
                "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
            xsrf = next((cookie.value for cookie in self.jar if cookie.name == 'XSRF-TOKEN'), '')
            if xsrf and re.fullmatch(r'[!#-~]{1,4096}', xsrf):
                req.add_header('X-XSRF-TOKEN',xsrf)
            try:
                with self.opener.open(req, timeout=30) as response:
                    raw = response.read(2097153)
                self.persist()
            except urllib.error.HTTPError as error:
                with error:
                    if error.code in (301,302,303,307,308,401,403,412,429):
                        raise AccessRestricted('微博要求登录、人工验证或降低频率') from None
                raise TaskError('微博返回无效 HTTP 状态') from None
            except (urllib.error.URLError, OSError, http.client.HTTPException, ValueError):
                raise TaskError("微博请求失败或超时，未输出响应或凭据") from None
            if len(raw) > 2097152:
                raise TaskError("微博响应超过安全大小")
            try:
                payload = json.loads(raw)
            except (ValueError, UnicodeError):
                raise TaskError("微博未返回有效 JSON，可能需要重新登录") from None
            if isinstance(payload,dict):
                fields = (payload.get('errno'),payload.get('code'))
                descriptions = [payload.get('msg'),payload.get('message')]
                if isinstance(payload.get('data'),dict):
                    descriptions.extend(payload['data'].get(key) for key in ('msg','tipMessage'))
                if any(str(value) in {'100015','100027','429','403'} for value in fields) or any(
                      isinstance(value,str) and re.search(r'验签|验证码|安全验证|访问受限|登录失效|请求频繁|captcha',value,re.I)
                      for value in descriptions):
                    raise AccessRestricted('微博要求登录、人工验证或降低频率')
                if button and str(payload.get('code')) in {'100000','382010','382004'}:
                    return {}
            if not isinstance(payload, dict) or type(payload.get("ok")) is not int or payload["ok"] != 1:
                raise TaskError("微博业务未明确成功，请核对登录状态和接口")
            result = payload.get("data", payload)
            if not isinstance(result, dict):
                raise TaskError("微博业务响应结构不符合预期")
            return result

        def get(self, target, button=False):
            return self.request("GET", target, button=button)

        def post(self, target, form):
            return self.request("POST", target, form)


    def sval(v):
        if v is None:
            return ""
        if isinstance(v, bool):
            return "true" if v else ""
        if isinstance(v, (int, float)):
            return "" if v == 0 else str(int(v))
        return str(v)


    def parse_topics(data):
        out = []
        seen = set()

        def visit(card):
            for nested in card.get("card_group") or []:
                if isinstance(nested, dict):
                    visit(nested)
            title = sval(card.get("title_sub") or (card.get("title") if legacy_combo else ""))
            if not title:
                return
            itemid = sval(card.get("itemid"))
            scheme = sval(card.get("scheme"))
            references = (scheme,itemid,sval(card.get('oid')),sval(card.get('topic_id')),sval(card.get('id')))
            m = re.search(r"100808[0-9a-z]{32}", " ".join(references if legacy_combo else references[:2]), re.I)
            if not m:
                return
            tid = m.group(0)
            if tid in seen:
                return
            btn_name, btn_url = "", ""
            for b in card.get("buttons") or []:
                n, u = sval(b.get("name")), sval(b.get("scheme"))
                if not btn_name:
                    btn_name, btn_url = n, u
                if "签到" in n or "已签" in n or (legacy_combo and n == "明日再来"):
                    btn_name, btn_url = n, u
                    break
            if not (itemid.startswith("follow_super_follow_") or "签到" in btn_name or "已签" in btn_name or (legacy_combo and btn_name == "明日再来")):
                return
            seen.add(tid)
            out.append({
                "id": tid, "name": title, "button": btn_name, "url": btn_url,
                "signed": "已签" in btn_name,
                "can_checkin": "签到" in btn_name and "已签" not in btn_name,
            })

        for c in data.get("cards") or []:
            if isinstance(c, dict):
                visit(c)
        return out


    def parse_posts(data, self_uid):
        out = []
        seen = set()

        def visit(card):
            for nested in card.get("card_group") or []:
                if isinstance(nested, dict):
                    visit(nested)
            mb = card.get("mblog")
            if not isinstance(mb, dict):
                return
            mid = sval(mb.get("mid")) or sval(mb.get("id"))
            if not mid or mid in seen:
                return
            seen.add(mid)
            uid = sval((mb.get("user") or {}).get("id"))
            out.append({"mid": mid, "is_self": bool(self_uid) and uid == self_uid})

        for c in data.get("cards") or []:
            if isinstance(c, dict):
                visit(c)
        return out


    def created_id(data):
        if not isinstance(data, dict):
            return ""
        dm = data.get("data") if isinstance(data.get("data"), dict) else {}
        cands = [dm.get("idstr"), dm.get("id"), dm.get("mid")]
        for key in ("comment", "status"):
            sub = data.get(key) or dm.get(key)
            if isinstance(sub, dict):
                cands += [sub.get("idstr"), sub.get("id"), sub.get("mid")]
        cands += [data.get("idstr"), data.get("id"), data.get("mid")]
        for c in cands:
            v = sval(c)
            if v:
                return v
        return ""


    @contextlib.contextmanager
    def stage(number, name):
        start = time.monotonic()
        log("阶段 %d · %s · 开始" % (number, name))
        try:
            yield
        finally:
            log("阶段 %d · %s · 耗时 %.2f 秒" % (number, name, time.monotonic() - start))


    def integer(config, name, default, minimum, maximum):
        value = config.get(name, default)
        if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
            raise TaskError("配置 %s 必须为 %d 至 %d 的整数" % (name, minimum, maximum))
        return value


    def run_account(account, index, args, tasks, dry, stats, owners):
        raw_cookie, directory, legacy = account
        with stage(1, "读取账号与任务配置"):
            config = load_json(directory / "config.json", {})
            comments = integer(config, "comment_limit", 4, 0, 100)
            reposts = integer(config, "repost_limit", 2, 0, 100)
            page_limit = integer(config, "max_feed_pages", 8, 1, 100)
            post_limit = max(integer(config, "max_posts_per_topic", 80, 1, 1000), comments + reposts)
            templates = config.get("comment_templates") or ["打卡"]
            if os.environ.get("WEIBO_LOCAL_TEXT"):
                templates = [os.environ["WEIBO_LOCAL_TEXT"]]
            if not isinstance(templates, list) or not all(isinstance(x, str) and x.strip() for x in templates):
                raise TaskError("comment_templates 必须为非空中文案字符串列表")
            if not args.tag.strip() or len(args.tag) > 200 or "\n" in args.tag or "\r" in args.tag:
                raise TaskError("超话标签为空、过长或包含换行")
            session_path = directory / "session.json"
            session = load_json(session_path, {"version": 2, "cookies": []})
            cookies = session.get("cookies") if legacy else parse_cookie_line(raw_cookie)
            if not legacy:
                credential_hash = hashlib.sha256(raw_cookie.encode()).hexdigest()
                if session.get("credential_sha256") == credential_hash and session.get("cookies"):
                    cookies = session["cookies"]
                session["credential_sha256"] = credential_hash
            if not isinstance(cookies, list) or not cookies or not all(
                    isinstance(c, dict) and isinstance(c.get("name"), str) and isinstance(c.get("value"), str)
                    for c in cookies):
                raise TaskError("会话缺少有效 cookies，需从浏览器重新获取")
            stats["total"] = (1 if "checkin" in tasks else 0) + (comments if "comment" in tasks else 0) + (reposts if "repost" in tasks else 0)
            if dry:
                stats["skipped"] = stats["total"]
                with stage(2, "断网预演"):
                    log("DRY_RUN_OK：账号 %d 参数校验通过；签到=%s，评论配额=%d，转发配额=%d" % (
                        index, "checkin" in tasks, comments if "comment" in tasks else 0, reposts if "repost" in tasks else 0))
                    log("不发出微博、一言或通知网络请求，不创建进度文件；公开互动需显式选择")
                return

        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (directory / "account.lock").open("a") as lock:
            os.chmod(directory / "account.lock", 0o600)
            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise TaskError("同一账号正在执行，停止以避免重复互动") from None
            state_path = directory / "state.json"
            state = load_json(state_path, {"version": 4, "history": {}, "uid": ""})
            wb = Weibo(cookies, session_path, session)
            with stage(2, "验证官方登录状态"):
                conf = wb.get("/api/config")
                if conf.get("login") is not True or not sval(conf.get("uid")) or not sval(conf.get("st")):
                    raise TaskError("登录状态未验证或缺少 UID、st，请更新 Cookie")
                uid, st = sval(conf['uid']), sval(conf['st'])
                if uid in owners:
                    stats['skipped'] = stats['total']
                    log('同一官方账号已执行，跳过重复签到和公开互动')
                    return
                owners.add(uid)
                if state.get("uid") and str(state["uid"]) != uid:
                    raise TaskError("进度文件绑定了其他账号，拒绝跨账号写入")
                state["uid"] = uid
                identity = (conf.get("user") or {}).get("screen_name") if isinstance(conf.get("user"), dict) else None
                log("官方账号编号尾号 %s" % uid[-4:])
                if state.get("pending"):
                    raise TaskError("存在待核对的发布记录，请人工确认结果后处理 pending，禁止自动重发")
                today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date().isoformat()
                cutoff = (datetime.date.fromisoformat(today) - datetime.timedelta(days=6)).isoformat()
                history = state.setdefault("history", {})
                if not isinstance(history, dict):
                    raise TaskError("历史进度结构无效")
                state["history"] = {day: value for day, value in history.items() if day >= cutoff}
                day = state["history"].setdefault(today, {})
                if args.force:
                    day.pop(TOPIC_ID, None)
                record = day.setdefault(TOPIC_ID, {"comments": [], "reposts": []})
                for key in ("comments", "reposts"):
                    record.setdefault(key, [])
                    if not isinstance(record[key], list):
                        raise TaskError("互动进度结构无效")
                save_json(state_path, state)

            with stage(3, "检查关注超话与签到"):
                topics = parse_topics(wb.get("/api/container/getIndex?containerid=100803_-_followsuper"))
                topic = next((t for t in topics if t["id"] == TOPIC_ID), None)
                if topic is None:
                    raise TaskError("关注列表未找到黄婷婷超话，请先用该账号关注")
                if "checkin" not in tasks:
                    log("⏭️ 未选择签到任务")
                elif topic["signed"]:
                    stats["alreadyComplete"] += 1
                    log("☑️ 官方关注列表确认今日已签到")
                elif topic["can_checkin"] and topic["url"]:
                    def sign_request():
                        wb.get(topic['url'])
                        refreshed = parse_topics(wb.get('/api/container/getIndex?containerid=100803_-_followsuper'))
                        if not any(t['id'] == TOPIC_ID and t['signed'] for t in refreshed):
                            return 'failed', '签到请求后未确认已签到状态', None
                        return 'success', '签到成功，已回读确认', None
                    status, detail, _ = claim_topic_stage(uid, TOPIC_ID, sign_request)
                    if status == 'failed':
                        raise TaskError(detail)
                    stats[{'success':'success', 'already_complete':'alreadyComplete', 'skipped':'skipped'}[status]] += 1
                    log(detail)
                else:
                    raise TaskError("签到无有效入口，不能确认为成功")

            needed = {}
            for task, key, limit in (("comment", "comments", comments), ("repost", "reposts", reposts)):
                if task in tasks:
                    completed = min(limit, len(record[key]))
                    stats["alreadyComplete"] += completed
                    needed[key] = limit - completed
            if not sum(needed.values()):
                log("☑️ 所选互动配额已完成或未启用")
                return
            with stage(4, "分页筛选帖子"):
                posts, seen, cursors, cursor = [], set(record["comments"]) | set(record["reposts"]), set(), ""
                for _ in range(page_limit):
                    path = "/api/container/getIndex?" + urllib.parse.urlencode({"containerid": TOPIC_ID, "since_id": cursor})
                    data = wb.get(path)
                    for post in parse_posts(data, uid):
                        if not post["is_self"] and post["mid"] not in seen:
                            seen.add(post["mid"])
                            posts.append(post["mid"])
                    next_cursor = sval((data.get("cardlistInfo") or {}).get("since_id"))
                    if len(posts) >= post_limit or not next_cursor or next_cursor in cursors:
                        break
                    cursors.add(next_cursor)
                    cursor = next_cursor
                log("候选帖子 %d 条，已排除本人、重复帖子与当日已互动帖子" % len(posts))
            insufficient = len(posts) < sum(needed.values())
            offset = 0
            for stage_num, task, key in ((5, "comment", "comments"), (6, "repost", "reposts")):
                count = needed.get(key, 0)
                if not count:
                    continue
                targets = posts[offset:offset + count]
                offset += len(targets)
                with stage(stage_num, "发布并保留评论" if task == "comment" else "发布并回读带标签转发"):
                    for number, mid in enumerate(targets, 1):
                        explicit = os.getenv('WEIBO_LOCAL_TEXT')
                        fixed = explicit if explicit is not None and explicit.strip() else None
                        if fixed is None and config.get('comment_templates'):
                            slot = int(hashlib.sha256((today + mid).encode()).hexdigest(), 16) % len(templates)
                            fixed = templates[slot]
                        body = fixed if fixed is not None else random_text(tuple(templates), timeout=3)[0]
                        if any(c.value in body for c in wb.jar if len(c.value) >= 4):
                            raise TaskError('显式文案含账号凭据，未发送公开互动')
                        content = ' '.join(part for part in (args.tag if task == 'repost' else '', body) if part)
                        state["pending"] = {"date": today, "action": task, "mid": mid}
                        save_json(state_path, state)
                        if task == "comment":
                            result = wb.post("/api/comments/create", {"content": content, "mid": mid, "st": st})
                        else:
                            result = wb.post("/api/statuses/repost", {"id": mid, "mid": mid, "content": content, "dualPost": "0", "st": st})
                        new_id = created_id(result)
                        if not new_id:
                            raise TaskError("发布响应没有新内容 ID，保留待核对记录，禁止自动重试")
                        state["pending"]["created_id"] = new_id
                        save_json(state_path, state)
                        if task == "repost":
                            detail = wb.get("/api/statuses/show?" + urllib.parse.urlencode({"id": new_id}))
                            if args.tag not in html.unescape(re.sub(r"<[^>]+>", "", sval(detail.get("text")))):
                                raise TaskError("转发已发布但标签回读未通过，保留待核对记录")
                        record[key].append(mid)
                        state.pop("pending", None)
                        save_json(state_path, state)
                        stats["success"] += 1
                        log("✅ %s %d/%d，官方返回新内容 ID 并确认成功，内容保留" % ("评论" if task == "comment" else "转发", number, len(targets)))
                        time.sleep(random.uniform(8, 14))
            if insufficient:
                raise TaskError("可用帖子不足，尚未达到所选每日互动配额")


    def old_combo_cookies():
        for line in os.environ.get('QL_CHECKIN_ACCOUNTS','').splitlines():
            if not line.strip():
                continue
            try:
                setting = json.loads(line)
            except (ValueError,RecursionError):
                raise TaskError('旧组合配置须为每行一个 JSON 对象') from None
            if not isinstance(setting,dict):
                raise TaskError('旧组合行不是 JSON 对象')
            weibo = setting.get('weibo')
            if weibo is None:
                continue
            if not isinstance(weibo,dict) or type(weibo.get('enabled',True)) is not bool:
                raise TaskError('旧组合的微博配置或开关无效')
            if not weibo.get('enabled',True):
                continue
            text = weibo.get('cookie','')
            if not isinstance(text,str) or re.search(r'[\x00-\x1f\x7f]',text):
                raise TaskError('旧组合的微博 Cookie 格式无效')
            text = re.sub(r'^\s*cookie\s*:\s*','',text,flags=re.I).strip()
            if not cookie_field(text,'SUB'):
                raise TaskError('旧组合的微博 Cookie 缺少 SUB')
            yield text


    def list_followed(client):
        entries, cursor, cursors = {}, '', set()
        for _ in range(100):
            search = {'containerid':'100803_-_followsuper'}
            if cursor:
                search['since_id'] = cursor
            url = '/api/container/getIndex?' + urllib.parse.urlencode(search)
            page = client.get(url)
            if not isinstance(page.get('cards'),list):
                raise TaskError('移动网页超话列表未确认')
            for topic in parse_topics(page):
                entries.setdefault(topic['id'],(topic,url))
            value = sval((page.get('cardlistInfo') or {}).get('since_id'))
            if not value:
                return entries
            if value in cursors or len(value) > 256 or any(ord(letter) < 32 for letter in value):
                raise TaskError('移动网页超话列表游标重复或无法核对')
            cursors.add(value)
            cursor = value
        raise TaskError('移动网页超话列表未在分页范围内完成')


    def run_old_combo(account, index, args, dry, stats, owners):
        raw, _, _ = account
        with stage(1,'校验旧组合中的微博 Cookie'):
            cookies = parse_cookie_line(raw)
            stats['total'] = 1
        if dry:
            with stage(2,'断网预演'):
                log(f'⏭️ 账号 {index} DRY_RUN_OK · 移动网页登录和关注超话任务已规划')
                stats['skipped'] = 1
            return
        client = Weibo(cookies,None,{})
        with stage(2,'核对官方移动网页身份'):
            conf = client.get('/api/config')
            uid = sval(conf.get('uid'))
            if conf.get('login') not in (True,1,'1') or not re.fullmatch(r'[1-9]\d{1,23}',uid):
                raise AccessRestricted('官方移动网页未确认登录身份')
            if uid in owners:
                stats['skipped'] = 1
                log('⏭️ 同一官方账号已处理')
                return
            owners.add(uid)
            log('✅ 官方账号尾号 ' + uid[-4:])
        with stage(3,'查询关注超话及签到状态'):
            topics = list_followed(client)
            log(f'✅ 核对 {len(topics)} 个已关注超话')
        if args.verify_only or not topics:
            stats['skipped'] = 1
            return
        with stage(4,'提交有明确入口的签到并核对回执'):
            stats['total'] = len(topics)
            for number,(tid,(topic,page)) in enumerate(topics.items(),1):
                began = time.monotonic()
                if topic['signed'] or topic['button'] == '明日再来':
                    status, detail = 'already_complete', '官网确认今日已签到'
                else:
                    target = urllib.parse.urlsplit(topic['url'])
                    if not topic['can_checkin'] or not topic['url'] or target.scheme or target.netloc or target.fragment or target.path != '/api/container/button':
                        status, detail = 'failed', '缺少来自关注列表的有效签到入口'
                    else:
                        if number > 1:
                            time.sleep(random.uniform(2,5))
                        def submit():
                            client.get(topic['url'],button=True)
                            fresh = parse_topics(client.get(page))
                            if any(row['id'] == tid and (row['signed'] or row['button'] == '明日再来') for row in fresh):
                                return 'success','回读确认已签到',None
                            return 'failed','签到回读未确认',None
                        try:
                            status,detail,_ = claim_topic_stage(uid,tid,submit)
                        except TaskError:
                            status,detail = 'failed','移动网页未确认签到，保留待核验状态'
                found = {'success':'success','already_complete':'alreadyComplete','skipped':'skipped','failed':'failure'}[status]
                stats[found] += 1
                icon = {'success':'✅','alreadyComplete':'☑️','skipped':'⏭️','failure':'❌'}[found]
                log(f'{icon} 账号 {index} · 超话 {number}/{len(topics)} · {detail} · 耗时 {time.monotonic()-began:.2f} 秒')
        if stats['failure']:
            raise TaskError('部分关注超话未获有效签到回执')


    def notify(summary, dry, footer):
        switch = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
        if switch in DISABLED:
            return "已关闭"
        selectors = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
        if selectors is not None:
            names = [CATALOG, "account2_daily.py", "candidate.py", pathlib.Path(__file__).name,
                     "scripts/account2_daily.py", "74a9aa8b41b5634c", "scripts/wb.py"]
            if legacy_combo:
                names += ['0c4949f3b1b01793','task_0c4949f3.py','scripts/task_0c4949f3.py']
            selected = any(fnmatch.fnmatch(name, pattern) for pattern in re.split(r"[,;\s]+", selectors.strip()) if pattern for name in names)
        else:
            selected = False  # listed-only：此任务不在输入提供的默认清单中
        if switch not in ENABLED and not selected:
            return "未列入通知清单"
        if dry:
            log("通知摘要已生成；断网预演仅本地显示，不调用可能联网的通知模块")
            return "断网预演仅本地显示"
        body = "账号总数 {accounts}，成功 {success}，已完成 {alreadyComplete}，跳过 {skipped}，失败 {failure}，状态 {status}".format(**summary)
        body += "\n" + footer
        # 隔离通知模块的输出和异常，避免第三方实现泄露配置，也不影响业务退出码。
        code = '''import importlib.util, sys
    path, title, body = sys.argv[1:]
    if path:
        spec = importlib.util.spec_from_file_location("qinglong_notify", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    else:
        import notify as module
    module.send(title, body)
    '''
        paths = [None]
        if os.environ.get("QINGLONG_NOTIFY_DIR"):
            paths.append(pathlib.Path(os.environ["QINGLONG_NOTIFY_DIR"]) / "notify.py")
        paths += [pathlib.Path("/ql/data/scripts/notify.py"), pathlib.Path("/ql/scripts/notify.py")]
        for path in paths:
            if path is not None and not path.is_file():
                continue
            try:
                result = subprocess.run([sys.executable, "-c", code, str(path) if path else "", TITLE, body],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, check=False)
                if result.returncode == 0:
                    return "已发送"
                # 已发现模块但发送失败时可能已投递，不继续其他渠道以免重复通知。
                if path is not None:
                    return "投递失败，业务退出码保持"
            except (OSError, subprocess.TimeoutExpired):
                return "投递不可用，业务退出码保持"
        return "未找到可用 notify.py，业务退出码保持"


    def main(arguments):
        start = time.monotonic()
        log("========== %s ==========" % TITLE)
        log("开始时间 %s" % datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--force", action="store_true")
        parser.add_argument("--verify-only", action="store_true")
        parser.add_argument("--tag", default=os.environ.get("WEIBO_TAG", DEFAULT_TAG))
        parser.add_argument("--data-dir", default=os.environ.get("WEIBO_DATA_DIR"))
        dry_names = ('WEIBO_DRY_RUN','QL_CHECKIN_DRY_RUN') if legacy_combo else ('WEIBO_DRY_RUN','WEIBO_CAMPAIGN_DRY_RUN')
        dry = any(os.environ.get(name,'').strip().lower() in ENABLED for name in dry_names) or '--dry-run' in arguments
        summary = {"accounts": 0, "success": 0, "alreadyComplete": 0, "skipped": 0, "failure": 0, "status": "configuration-error", "mode": "dry-run" if dry else "live"}
        totals = {"total": 0, "success": 0, "alreadyComplete": 0, "skipped": 0, "failure": 0}
        code = 2
        try:
            try:
                args = parser.parse_args(arguments)
            except SystemExit as exc:
                if exc.code == 0:
                    summary["status"] = "help"
                    code = 0
                    return code
                raise TaskError("命令行参数无效") from None
            for name in dry_names:
                value = os.getenv(name, '').strip().lower()
                if value and value not in ENABLED | DISABLED:
                    raise TaskError(f'{name} 应使用有效的布尔开关')
            tasks = {'checkin'} if legacy_combo else set(os.environ.get('WEIBO_TASKS', 'checkin').split(','))
            tasks = {task.strip() for task in tasks}
            if not tasks or not tasks <= {"checkin", "comment", "repost"}:
                raise TaskError("WEIBO_TASKS 仅允许 checkin、comment、repost，以逗号组合")
            base = pathlib.Path(args.data_dir).expanduser() if args.data_dir else pathlib.Path(__file__).resolve().parent / "data-htt2"
            lines = [line.strip() for line in (os.environ.get("WEIBO_CAMPAIGN_COOKIE") or os.environ.get("WEIBO_ACCOUNTS") or os.environ.get("WEIBO_COOKIE", "")).splitlines() if line.strip()]
            lines = list(dict.fromkeys(old_combo_cookies() if legacy_combo else lines))
            accounts = []
            for line in lines:
                directory = base if len(lines) == 1 else base / hashlib.sha256(line.encode()).hexdigest()
                accounts.append((line, directory, False))
            if not accounts and args.data_dir and not legacy_combo:
                accounts = [(None, base, True)]
            summary["accounts"] = len(accounts)
            log("运行模式 %s；账号数 %d；任务 %s" % (summary["mode"], len(accounts), ",".join(sorted(tasks))))
            if not accounts:
                raise TaskError("请配置 WEIBO_ACCOUNTS，每个非空行填写一个账号的 Cookie")
            owners = set()
            for index, account in enumerate(accounts, 1):
                _ql_log_account_entry(accounts, index)
                account_start = time.monotonic()
                stats = dict.fromkeys(totals, 0)
                log("---------- 账号 %d/%d ----------" % (index, len(accounts)))
                try:
                    if legacy_combo:
                        run_old_combo(account,index,args,dry,stats,owners)
                    else:
                        run_account(account, index, args, tasks, dry, stats, owners)
                    state = 'success' if stats['success'] else 'alreadyComplete' if stats['alreadyComplete'] else 'skipped'
                    summary[state] += 1
                except Exception as exc:
                    stats["failure"] = max(1, stats["total"] - stats["success"] - stats["alreadyComplete"] - stats["skipped"])
                    summary["failure"] += 1
                    stats["total"] = max(stats["total"], stats["success"] + stats["alreadyComplete"] + stats["skipped"] + stats["failure"])
                    log("❌ " + (str(exc) if isinstance(exc, (TaskError,AccessRestricted)) else "账号处理异常，详情已抑制以保护凭据"))
                for key in totals:
                    totals[key] += stats[key]
                log(f"📊 账号进度 {index}/{len(accounts)} ({index / len(accounts):.1%})")
                log("账号 %d 统计：总任务 %d，成功 %d，已完成 %d，跳过 %d，失败 %d，耗时 %.2f 秒" % (
                    index, stats["total"], stats["success"], stats["alreadyComplete"], stats["skipped"], stats["failure"], time.monotonic() - account_start))
            code = 1 if summary["failure"] else 0
            summary["status"] = ("partial-failure" if summary["success"] or summary["alreadyComplete"] else "failure") if code else ("dry-run" if dry else "success")
        except Exception as exc:
            log("❌ " + (str(exc) if isinstance(exc, TaskError) else "配置处理异常，详情已抑制以保护凭据"))
        finally:
            footer, _ = random_text(dry_run=dry or summary["status"] in {"configuration-error", "help"}, timeout=3.0)
            try:
                notification = notify(summary, dry, footer)
            except Exception:
                notification = "通知异常，业务退出码保持"
            summary["tasks"] = totals
            summary["notification"] = notification
            summary["elapsedSeconds"] = round(time.monotonic() - start, 2)
            log("----------------------------------------")
            log("账号统计：总数 %(accounts)d，成功 %(success)d，已完成 %(alreadyComplete)d，跳过 %(skipped)d，失败 %(failure)d" % summary)
            log("子任务统计：总数 %(total)d，成功 %(success)d，已完成 %(alreadyComplete)d，跳过 %(skipped)d，失败 %(failure)d" % totals)
            log("通知状态：%s" % notification)
            log("完成时间 %s；总耗时 %.2f 秒；最终状态 %s" % (datetime.datetime.now().astimezone().isoformat(timespec="seconds"), time.monotonic() - start, summary["status"]))
            _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
            print(footer, flush=True)
        return code
    return main(arguments)


if __name__ == '__main__':
    args = sys.argv[1:]
    if '--web-topics' in args:
        raise SystemExit(run_web_topics())
    if '--campaign' in args or '--legacy-combo' in args:
        raise SystemExit(run_campaign([item for item in args if item != '--campaign']))
    raise SystemExit(main())
