#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: HoYoLAB 多游戏每日签到
# cron: 25 8 * * *
# SPDX-License-Identifier: MIT
# Source: Jesewe/HoYoLAB-Auto-Check-In, main.py
# https://github.com/Jesewe/HoYoLAB-Auto-Check-In
# Upstream revision: f28e2860265afa9b7457b836590b2fa68f7b6687
# MIT License (upstream attribution retained above; input contains no copyright notice).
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
# qinglong-notification-tasks: 校验账号配置,查询公开角色身份,原神,崩坏：星穹铁道,崩坏3,绝区零,未定事件簿,星布谷地
"""HoYoLAB 国际服多游戏每日签到，使用 Python 标准库。

来源：oratis/gameclaw，gameclaw_skill/scripts/hoyolab_checkin.py。
角色查询参考同仓 account_status.py。奖励、完整 Cookie 和旧配置参考
Jesewe/HoYoLAB-Auto-Check-In。

登录 https://www.hoyolab.com ，在开发者工具的 Cookie 面板复制 ltoken_v2
和 ltuid_v2，或从本人签到请求复制完整 Cookie。HOYOLAB_ACCOUNTS 每个非空行
一个账号，支持 Cookie 片段、完整 Cookie 或「ltuid|ltoken」。
兼容 LTOKEN_V2 和 LTUID_V2，也可回退读取当前目录的 config.json。
HOYOLAB_GAMES 接受 all 或以空格、逗号或分号分隔的游戏：
genshin、starrail、honkai3rd、zzz、tears，兼容 gi、hsr、hi3、tot。
显式选择 planet 可运行星布谷地，也可与原有游戏混选。all 仍选择原有五款。
原有账号默认全部游戏。通过 config.json 或仅使用完整 Cookie（无凭据对）
配置时，请明确选择游戏。--games 优先，--accounts 使用从零开始的索引。
HOYOLAB_INFO_ONLY=1 或 --info-only 只查询。HOYOLAB_DRY_RUN=1 完全断网。
通知默认使用青龙。显式设置 HOYOLAB_NOTIFY_CHANNEL=discord 后，可使用
旧配置中的 Discord webhook，同样受 QINGLONG_NOTIFY 和脚本名单控制。

MIT License

Copyright (c) oratis/gameclaw contributors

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

_QL_LOG_TITLE = 'HoYoLAB 多游戏每日签到'
_QL_LOG_MODE_VARS = ('HOYOLAB_DRY_RUN',)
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
import datetime
import fnmatch
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

TITLE = "HoYoLAB 多游戏每日签到"
CATALOG_ID = "a79010908be3c115"
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
MAX_RESPONSE_BYTES = 1024 * 1024
GAME_ROLES_URL = "https://api-os-takumi.mihoyo.com/binding/api/getUserGameRolesByCookie"

GAMES = {
    "genshin": {
        "name": "原神",
        "act_id": "e202102251931481",
        "sign_url": "https://sg-hk4e-api.hoyolab.com/event/sol/sign",
        "info_url": "https://sg-hk4e-api.hoyolab.com/event/sol/info",
    },
    "starrail": {
        "name": "崩坏：星穹铁道",
        "act_id": "e202303301540311",
        "sign_url": "https://sg-public-api.hoyolab.com/event/luna/os/sign",
        "info_url": "https://sg-public-api.hoyolab.com/event/luna/os/info",
    },
    "honkai3rd": {
        "name": "崩坏3",
        "act_id": "e202110291205111",
        "sign_url": "https://sg-public-api.hoyolab.com/event/mani/sign",
        "info_url": "https://sg-public-api.hoyolab.com/event/mani/info",
    },
    "zzz": {
        "name": "绝区零",
        "act_id": "e202406031448091",
        "sign_url": "https://sg-act-nap-api.hoyolab.com/event/luna/zzz/os/sign",
        "info_url": "https://sg-act-nap-api.hoyolab.com/event/luna/zzz/os/info",
    },
    "tears": {
        "name": "未定事件簿",
        "act_id": "e202202281857121",
        "sign_url": "https://sg-public-api.hoyolab.com/event/luna/os/sign",
        "info_url": "https://sg-public-api.hoyolab.com/event/luna/os/info",
    },
}
DEFAULT_GAMES = tuple(GAMES)
GAMES['planet'] = {
    'name': '星布谷地',
    'act_id': 'e202611201450041',
    'sign_url': 'https://sg-act-public-api.hoyolab.com/event/luna/hyg/os/sign',
    'info_url': 'https://sg-act-public-api.hoyolab.com/event/luna/hyg/os/info',
}

BASE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Origin": "https://act.hoyolab.com",
    "Referer": "https://act.hoyolab.com/",
    "x-rpc-app_version": "2.34.1",
    "x-rpc-client_type": "4",
    "x-rpc-language": "zh-cn",
}


GAME_ALIASES = {**dict(zip(DEFAULT_GAMES, ("gi", "hsr", "hi3", "zzz", "tot"))), "planet": "hyg"}
GAME_SLUGS = {GAME_ALIASES[slug]: slug for slug in DEFAULT_GAMES}
CONFIG_TASK = "校验账号配置"
ROLES_TASK = "查询公开角色身份"
TASK_NAMES = (CONFIG_TASK, ROLES_TASK, *(game["name"] for game in GAMES.values()))
LEGACY_STATES = {
    "success": "success", "already_complete": "alreadyComplete",
    "skipped": "skipped", "failed": "failure",
}
COOKIE_KEYS = set(("ltoken_v2", "ltoken", "ltuid_v2", "ltuid", "account_id_v2", "account_id"))
CONFIG_PATH = Path("config.json")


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
    """仅用于固定的脱敏错误说明。"""


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise SafeError("命令行参数错误，请使用 --help 查看说明")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HttpClient:
    def __init__(self, timeout, dry_run):
        self.timeout = timeout
        self.dry_run = dry_run
        self.opener = None

    def request(self, method, url, headers=None, body=None, expect_json=True):
        if self.dry_run:
            raise SafeError("断网预演禁止发起网络请求")
        request_headers = dict(headers or {})
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            request_headers.setdefault("Content-Type", "application/json;charset=UTF-8")
        try:
            request = urllib.request.Request(url, data=data, headers=request_headers, method=method)
            if self.opener is None:
                self.opener = urllib.request.build_opener(NoRedirect())
            with self.opener.open(request, timeout=self.timeout) as response:
                status = response.getcode()
                if not 200 <= status < 300:
                    raise SafeError(f"HTTP 请求失败，状态 {status}")
                if not expect_json:
                    return status, None
                raw = response.read(MAX_RESPONSE_BYTES + 1)
                charset = response.headers.get_content_charset() or "utf-8"
        except urllib.error.HTTPError as error:
            error.close()
            raise SafeError(f"HTTP 请求失败，状态 {error.code}") from None
        except (OSError, ValueError):
            raise SafeError("网络请求失败或超时") from None
        if len(raw) > MAX_RESPONSE_BYTES:
            raise SafeError("响应体过大，已中止解析")
        try:
            payload = json.loads(raw.decode(charset))
        except (ValueError, LookupError, RecursionError):
            raise SafeError("响应不是有效 JSON") from None
        if not isinstance(payload, dict):
            raise SafeError("响应 JSON 结构异常")
        return status, payload


def clock():
    return datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S%z")


def log(text):
    _ql_log_print(f"[{time.strftime('%H:%M:%S')}] {text}", flush=True)


def truthy(name):
    return os.environ.get(name, "").strip().lower() in TRUE_VALUES


def printable(value):
    return "".join(c if c.isprintable() else " " for c in value)


def clean_identity(value, secrets, public_uid=False):
    if type(value) not in (str, int):
        return ""
    text = str(value)
    if not text.strip() or re.match(r"(?i)\s*bearer\s+", text):
        return ""
    # 已知凭据仍需隐藏，即使服务端把它写进了公开身份字段。
    if any(secret in text for secret in secrets if len(secret) >= 5) or text in secrets:
        return ""
    if not public_uid and re.search(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", text):
        return ""
    return printable(text)


def clean_reward(value, secrets):
    if not isinstance(value, str):
        return ""
    text = value
    for secret in secrets:
        if secret and (len(secret) >= 5 or text == secret):
            text = text.replace(secret, "[已隐藏]")
    text = re.sub(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", text)
    return printable(text).strip()[:100]


def parse_timeout():
    raw = os.environ.get("HOYOLAB_TIMEOUT", "30").strip() or "30"
    try:
        value = int(raw)
    except ValueError:
        raise SafeError("HOYOLAB_TIMEOUT 必须是整数秒") from None
    if not 5 <= value <= 120:
        raise SafeError("HOYOLAB_TIMEOUT 允许范围 5..120")
    return value


def parse_games(value):
    if isinstance(value, str):
        value = [part for part in re.split(r"[,;\s]+", value.strip()) if part]
    if not isinstance(value, list) or not value:
        raise SafeError("缺少游戏选择，请填写 HOYOLAB_GAMES、--games 或配置中的 games")
    if len(value) == 1 and isinstance(value[0], str) and value[0].lower() == "all":
        return list(DEFAULT_GAMES)
    selected = []
    for item in value:
        slug = item.lower() if isinstance(item, str) else ""
        slug = GAME_SLUGS.get(slug, slug)
        if slug not in GAMES:
            raise SafeError("游戏代号无效，可使用 genshin、starrail、honkai3rd、zzz、tears、planet 或 all")
        if slug not in selected:
            selected.append(slug)
    return selected


def read_config():
    try:
        with CONFIG_PATH.open(encoding="utf-8") as file:
            config = json.load(file)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError):
        raise SafeError("config.json 无法读取或不是有效 JSON") from None
    if not isinstance(config, dict):
        raise SafeError("config.json 顶层必须是对象")
    return config


def credential_parts(value):
    if not isinstance(value, str):
        return set()
    text = value.strip()
    parts = {text}
    if "|" in text and "=" not in text.split("|", 1)[0]:
        parts.update(part.strip() for part in text.split("|", 1))
    else:
        parts.update(item.split("=", 1)[1].strip() for item in text.split(";") if "=" in item)
    parts.discard("")
    return parts


def account_credentials(value):
    if not isinstance(value, str):
        raise SafeError("账号 Cookie 缺失或格式无效")
    text = value.strip()
    if not text or not text.isascii() or any(not c.isprintable() for c in text):
        raise SafeError("账号 Cookie 缺失或包含非法字符")
    if "|" in text and "=" not in text.split("|", 1)[0]:
        uid, token = (part.strip() for part in text.split("|", 1))
        if not re.fullmatch(r"[0-9]{5,20}", uid) or len(token) < 8 or ";" in token:
            raise SafeError("账号凭据格式无效，请检查 ltuid 与 ltoken")
        pair = f"ltoken_v2={token}; ltuid_v2={uid}"
        return pair, pair
    jar = {}
    for item in text.split(";"):
        if not item.strip():
            continue
        key, sep, val = item.strip().partition("=")
        if not sep or not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", key.strip()):
            raise SafeError("账号 Cookie 格式无效，请复制完整的 Cookie 值")
        jar[key.strip().lower()] = val.strip()
    if not any(jar.values()):
        raise SafeError("账号 Cookie 缺少有效字段")
    token = jar.get("ltoken_v2") or jar.get("ltoken", "")
    uid = next((jar[key] for key in ("ltuid_v2", "ltuid", "account_id_v2", "account_id")
                if jar.get(key)), "")
    pair = None
    if len(token) >= 8 and re.fullmatch(r"[0-9]{5,20}", uid):
        pair = f"ltoken_v2={token}; ltuid_v2={uid}"
    if jar.keys() <= COOKIE_KEYS:
        if not pair:
            raise SafeError("账号缺少有效 ltoken_v2 或 ltuid_v2")
        return pair, pair
    return text, pair


def load_accounts(lines, ltoken, ltuid, config):
    if lines:
        return [{"cookie": line} for line in lines], False
    if ltoken or ltuid:
        if not ltoken or not ltuid:
            raise SafeError("兼容别名需同时提供 LTOKEN_V2 与 LTUID_V2")
        return [{"cookie": f"{ltuid}|{ltoken}"}], False
    accounts = config.get("accounts")
    if not isinstance(accounts, list) or not accounts:
        raise SafeError("未配置 HOYOLAB_ACCOUNTS、兼容别名或 config.json 账号")
    return accounts, True


def build_headers(cookie, game_slug=None):
    headers = dict(BASE_HEADERS)
    headers["Cookie"] = cookie
    if game_slug:
        headers["x-rpc-signgame"] = GAME_ALIASES[game_slug]
    return headers


def business_code(payload):
    code = payload.get("retcode")
    if type(code) is not int:
        raise SafeError("响应缺少有效业务状态码")
    return code


def business_error(code):
    if code in (-100, -10001):
        return SafeError("Cookie 无效或已过期")
    if code == -10002:
        return SafeError("账号未开通此游戏")
    if code in (-1002, -1071):
        return SafeError("触发频率限制，请稍后重试")
    if -99999 <= code <= 99999:
        return SafeError(f"接口返回非成功业务状态（业务码 {code}）")
    return SafeError("接口返回非成功业务状态")


def business_data(payload):
    code = business_code(payload)
    if code != 0:
        raise business_error(code)
    data = payload.get("data")
    if not isinstance(data, dict):
        raise SafeError("响应缺少有效业务数据")
    return data


def fetch_roles(http, pair, secrets):
    _, payload = http.request("GET", GAME_ROLES_URL, headers=build_headers(pair))
    code = business_code(payload)
    if code != 0:
        raise business_error(code)
    data = payload.get("data")
    if data is not None and not isinstance(data, dict):
        raise SafeError("角色数据结构异常")
    roles = (data or {}).get("list")
    if roles is None:
        return ""
    if not isinstance(roles, list):
        raise SafeError("角色列表字段缺失或异常")
    identities = []
    for role in roles:
        if not isinstance(role, dict):
            continue
        nickname = clean_identity(role.get("nickname") or role.get("display_name")
                                  or role.get("username"), secrets)
        uid = clean_identity(role.get("game_uid") or role.get("uid"), secrets, public_uid=True)
        region = clean_identity(role.get("region_name") or role.get("region"), secrets)
        parts = [item for item in (nickname, f"UID={uid}" if uid else "", region) if item]
        if type(role.get("level")) is int:
            parts.append(f"Lv.{role['level']}")
        if parts:
            identities.append("/".join(parts))
    return "；".join(identities)


def count_label(value):
    if type(value) is int and 0 <= value <= 999999999:
        return str(value)
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,9}", value):
        return value
    return "未返回"


def check_planet_response(payload, data):
    for fields in (payload, data):
        if not isinstance(fields, dict):
            continue
        if any(fields.get(key) for key in ("is_risk", "gt", "challenge")):
            raise SafeError("星布谷地服务要求验证，请在官方页面处理")
        if "first_bind" in fields and fields["first_bind"] is not False:
            raise SafeError("星布谷地首次绑定未确认，请在官方页面核对")


def get_info(http, slug, headers, params, secrets, number, stage, phase):
    game = GAMES[slug]
    _, payload = http.request(
        "GET", game["info_url"] + "?" + urllib.parse.urlencode(params),
        headers=headers,
    )
    data = business_data(payload)
    if slug == "planet":
        check_planet_response(payload, data)
    signed = data.get("is_sign")
    if type(signed) is not bool:
        raise SafeError("签到状态字段缺失或异常")
    identities = []
    if slug != "planet":
        for key, name in (("nickname", "昵称"), ("username", "用户名"),
                          ("display_name", "显示名称"), ("uid", "UID"), ("game_uid", "游戏 UID")):
            identity = clean_identity(data.get(key), secrets, public_uid=key in ("uid", "game_uid"))
            if identity:
                identities.append(f"{name}={identity}")
    prefix = f"账号 {number} · 阶段 {stage} {game['name']} · {phase}"
    if identities:
        log(f"{prefix} · 官方账号 {' / '.join(identities)}")
    signed_label = "已签到" if signed else "未签到"
    detail = (f"今日{signed_label}，累计 {count_label(data.get('total_sign_day'))} 天，"
              f"漏签 {count_label(data.get('sign_cnt_missed'))} 天")
    today = data.get("today")
    if isinstance(today, str) and re.fullmatch(r"[0-9]{4}[-/][0-9]{2}[-/][0-9]{2}", today):
        detail += f"，日期 {today}"
    else:
        detail += "，日期未知"
    awards = data.get("awards") or data.get("rewards")
    if isinstance(awards, list):
        rewards = []
        for award in awards:
            if not isinstance(award, dict):
                continue
            name = clean_reward(award.get("name"), secrets)
            count = count_label(award.get("cnt", award.get("count")))
            if name and count != "未返回":
                rewards.append(f"{name} × {count}")
        if rewards:
            detail += "，奖励 " + "、".join(rewards)
    log(f"{prefix}：{detail}")
    return signed, detail


def checkin_game(http, slug, cookie, full_profile, secrets, number, stage, info_only):
    game = GAMES[slug]
    planet = slug == "planet"
    headers = build_headers(cookie, slug if full_profile or planet else None)
    params = {"act_id": game["act_id"]}
    if planet:
        params["lang"] = "zh-cn"
    elif full_profile:
        params["lang"] = "en-us"
        headers["x-rpc-language"] = "en-us"
    signed, detail = get_info(http, slug, headers, params, secrets, number, stage, "查询状态")
    if signed:
        return "already_complete", detail
    if info_only:
        return "success", detail
    # 星布谷地的正式活动使用语言查询参数和独立 JSON 活动编号。
    query, body = ({"lang": params["lang"]}, {"act_id": params["act_id"]}) if planet else (params, params)
    _, payload = http.request(
        "POST", game["sign_url"] + "?" + urllib.parse.urlencode(query),
        headers=headers, body=body,
    )
    code = business_code(payload)
    if code not in (0, -5003):
        raise business_error(code)
    data = payload.get("data")
    if planet:
        check_planet_response(payload, data)
    if data is not None:
        if not isinstance(data, dict):
            raise SafeError("签到业务数据异常")
        success = data.get("success")
        if planet and "success" in data and not (success is True or type(success) is int and success == 0):
            raise SafeError("星布谷地签到回执未确认")
        if data.get("is_risk") or data.get("gt") or data.get("challenge") or success is False or success not in (None, 0, True):
            raise SafeError("签到触发验证或风险检查，请在官方页面处理")
    result = "接口确认今日已签到" if code == -5003 else "接口已受理，开始复核"
    log(f"账号 {number} · 阶段 {stage} {game['name']} · 提交签到：{result}")
    signed, verified = get_info(http, slug, headers, params, secrets, number, stage, "签到复核")
    if not signed:
        raise SafeError("签到后复核未签到，无法确认业务成功")
    if code == -5003:
        return "already_complete", verified
    return "success", "签到成功，" + verified


class AccountRunner:
    def __init__(self, number):
        self.number = number
        self.identity = ""
        self.status = "failure"
        self.planet_selected = False
        self.stop_business = False
        self.results = []
        self.started = time.monotonic()

    def stage(self, number, task, action, execute):
        prefix = f"账号 {self.number} · 阶段 {number} {action}"
        log(f"{prefix}：开始")
        started = time.monotonic()
        try:
            state, detail = execute()
        except SafeError as error:
            state, detail = "failed", str(error)
        except Exception:
            state, detail = "failed", "未预期的本地错误，详情已隐藏"
        self.results.append((task, state, detail))
        icon = ICONS[LEGACY_STATES[state]]
        log(f"{prefix}：{icon} {detail}（{time.monotonic() - started:.2f} 秒）")
        return state

    def finish(self):
        stats = dict.fromkeys(LEGACY_STATES, 0)
        for _, state, _ in self.results:
            stats[state] += 1
        label = f"（{self.identity}）" if self.identity else ""
        log(
            f"账号 {self.number}{label} 统计：总任务 {len(self.results)}，"
            f"成功 {stats['success']}，已完成 {stats['already_complete']}，"
            f"跳过 {stats['skipped']}，失败 {stats['failed']}，"
            f"耗时 {time.monotonic() - self.started:.2f} 秒；状态 {self.status}"
        )


def run_account(runner, account, config_accounts, http, game_override, info_only, secrets):
    def configure():
        nonlocal cookie, pair, selected_games
        if not isinstance(account, dict):
            raise SafeError("账号索引无效或账号配置格式错误")
        cookie, pair = account_credentials(account.get("cookie"))
        if game_override is not None:
            selected_games = game_override
        elif config_accounts:
            selected_games = parse_games(account.get("games"))
        elif pair:
            selected_games = list(DEFAULT_GAMES)
        else:
            raise SafeError("完整 Cookie 未包含凭据对，请明确选择要执行的游戏")
        runner.planet_selected = "planet" in selected_games
        return "success", "凭据格式与游戏选择已校验"

    def roles():
        if http.dry_run:
            return "skipped", "断网预演，跳过角色请求"
        if selected_games == ["planet"]:
            return "skipped", "星布谷地只查询游戏签到状态"
        if not pair:
            return "skipped", "未提供角色查询所需的 ltoken_v2 与 ltuid_v2"
        runner.identity = fetch_roles(http, pair, secrets)
        if runner.identity:
            log(f"账号 {runner.number} · 阶段 2 官方角色：{runner.identity}")
            return "success", "已查询公开角色"
        return "success", "未返回公开角色信息"

    cookie, pair, selected_games = None, None, []
    if runner.stage(1, CONFIG_TASK, CONFIG_TASK, configure) == "failed":
        return

    roles_state = runner.stage(2, ROLES_TASK, ROLES_TASK, roles)
    if runner.planet_selected and roles_state == "failed":
        runner.stop_business = True
        return
    full_profile = config_accounts or cookie != pair
    outcomes = []
    for number, slug in enumerate(selected_games, 3):
        name = GAMES[slug]["name"]
        action = "查询签到信息" if info_only else "每日签到"

        def game_task():
            if http.dry_run:
                return "skipped", "断网预演，跳过 HoYoLAB 请求"
            if roles_state == "failed":
                return "skipped", "角色查询失败，本账号停止业务请求"
            return checkin_game(http, slug, cookie, full_profile, secrets, runner.number,
                                number, info_only)

        outcome = runner.stage(number, name, f"{name} · {action}", game_task)
        outcomes.append(outcome)
        if runner.planet_selected and outcome == "failed":
            runner.stop_business = True
            if number != len(selected_games) + 2:
                log(f"账号 {runner.number} 当前签到未核实，停止后续游戏查询")
            break
        if not http.dry_run and roles_state != "failed" and number != len(selected_games) + 2:
            time.sleep(1.5)

    if roles_state == "failed" or "failed" in outcomes:
        return
    if http.dry_run:
        runner.status = "dry-run"
    elif all(outcome == "already_complete" for outcome in outcomes):
        runner.status = "alreadyComplete"
    else:
        runner.status = "success"


def selected_accounts(accounts, indices):
    if not indices:
        return list(enumerate(accounts))
    # 同一账号索引只执行一次，避免重复提交签到。
    return [(index, accounts[index] if 0 <= index < len(accounts) else None)
            for index in dict.fromkeys(indices)]


def task_totals(runners, configuration_error):
    tasks = {name: dict.fromkeys(LEGACY_STATES, 0) for name in TASK_NAMES}
    if configuration_error:
        tasks[CONFIG_TASK]["failed"] += 1
    for runner in runners:
        for name, state, _ in runner.results:
            tasks[name][state] += 1
    return tasks


def task_line(name, counts):
    return (f"{name}：成功 {counts['success']}，已完成 {counts['already_complete']}，"
            f"跳过 {counts['skipped']}，失败 {counts['failed']}")


def notification_body(account_line, config_error, tasks, runners):
    lines = [account_line]
    if config_error:
        lines.append("配置错误：" + config_error)
    lines.extend(task_line(name, counts) for name, counts in tasks.items())
    for runner in runners:
        lines.extend(f"账号 {runner.number} · {name}：{detail}"
                     for name, state, detail in runner.results
                     if state == "failed" or
                     (name not in (CONFIG_TASK, ROLES_TASK) and state != "skipped"))
    return "\n".join(lines)


PY_NOTIFY_RUNNER = r'''
import asyncio
import importlib
import importlib.util
import inspect
import json
import sys
from pathlib import Path

input_data = json.load(sys.stdin)
path = input_data["path"]
sys.path.insert(0, str(Path(path).parent) if path else input_data["directory"])
try:
    if path:
        spec = importlib.util.spec_from_file_location("qinglong_notify_adapter", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    else:
        module = importlib.import_module("notify")
    sender = getattr(module, "send", None)
except (Exception, SystemExit):
    sys.exit(3)
if not callable(sender):
    sys.exit(3)
try:
    result = sender(input_data["title"], input_data["body"])
    if inspect.isawaitable(result):
        result = asyncio.run(asyncio.wait_for(result, timeout=15))
except (Exception, SystemExit):
    sys.exit(1)
sys.exit(1 if result is False else 0)
'''

JS_NOTIFY_RUNNER = r'''
const fs = require('fs');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
let adapter, sender;
try {
  adapter = require(input.path);
  sender = typeof adapter === 'function' ? adapter : (adapter.sendNotify || adapter.send);
} catch (_) {
  process.exit(3);
}
if (typeof sender !== 'function') process.exit(3);
Promise.resolve()
  .then(() => sender.call(adapter, input.title, input.body))
  .then(result => process.exit(result === false ? 1 : 0))
  .catch(() => process.exit(1));
'''


def notification_enabled():
    switch = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower() or "auto"
    if switch in FALSE_VALUES:
        return False
    if switch not in TRUE_VALUES and switch != "auto":
        return False
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in TRUE_VALUES

    script = Path(__file__).resolve()
    identities = {
        CATALOG_ID,
        "hoyolab_checkin",
        "hoyolab_checkin.py",
        "scripts/hoyolab_checkin.py",
        "candidate.py",
        "54f1f8710298d67d",
        "task_54f1f871",
        "task_54f1f871.py",
        "scripts/task_54f1f871.py",
        script.name.lower(),
        "scripts/" + script.name.lower(),
    }
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            relative = script.relative_to(root).as_posix().lower()
        except ValueError:
            continue
        identities.update({relative, "scripts/" + relative})
    return any(
        fnmatch.fnmatchcase(identity, selector)
        for selector in re.split(r"[,;\s]+", selection.lower().strip())
        if selector
        for identity in identities
    )


def notify_via_panel(body):
    message = {"title": TITLE, "content": body}
    with open(os.devnull, "w") as sink, redirect_stdout(sink), redirect_stderr(sink):
        api = globals().get("QLAPI")
        if api is None:
            api = getattr(builtins, "QLAPI", None)
        sender = getattr(api, "systemNotify", None)
        if not callable(sender):
            return "unavailable"
        # Determine the supported call shape before invoking the sender once.
        try:
            signature = inspect.signature(sender)
        except (ValueError, TypeError):
            result = sender(message)
        else:
            for args, kwargs in (((), message), ((message,), {}), ((TITLE, body), {})):
                try:
                    signature.bind(*args, **kwargs)
                except TypeError:
                    continue
                result = sender(*args, **kwargs)
                break
            else:
                return "unavailable"
        if inspect.isawaitable(result):
            result = asyncio.run(asyncio.wait_for(result, timeout=15))
    return "failed" if result is False else "sent"


def notification_paths(filename):
    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    configured = os.environ.get("QINGLONG_NOTIFY_DIR", "").strip()
    if configured:
        directories.insert(0, Path(configured))
    seen = set()
    for directory in directories:
        try:
            path = (directory.expanduser() / filename).resolve()
            if path not in seen and path.is_file():
                seen.add(path)
                yield str(path)
        except (OSError, RuntimeError, ValueError):
            continue


def run_notify_adapter(command, path, body):
    input_data = {
        "directory": str(Path(__file__).resolve().parent),
        "path": path,
        "title": TITLE,
        "body": body,
    }
    env = {
        name: value for name, value in os.environ.items()
        if not name.startswith("HOYOLAB_") and name not in {"LTOKEN_V2", "LTUID_V2"}
    }
    try:
        result = subprocess.run(
            command,
            input=json.dumps(input_data, ensure_ascii=False),
            encoding="utf-8",
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
            timeout=20,
            check=False,
        )
    except (OSError, ValueError):
        return "unavailable"
    except subprocess.SubprocessError:
        return "failed"
    return {0: "sent", 3: "unavailable"}.get(result.returncode, "failed")


def notify_via_adapter(body):
    python_command = [sys.executable, "-B", "-c", PY_NOTIFY_RUNNER]
    for path in (None, *notification_paths("notify.py")):
        result = run_notify_adapter(python_command, path, body)
        if result != "unavailable":
            return result
    node = shutil.which("node")
    if node:
        for path in notification_paths("sendNotify.js"):
            result = run_notify_adapter([node, "-e", JS_NOTIFY_RUNNER], path, body)
            if result != "unavailable":
                return result
    return "unavailable"


def notify_via_discord(body, http, discord):
    webhook = discord.get("webhook_url") if isinstance(discord, dict) else None
    if not isinstance(webhook, str) or not re.fullmatch(
        r"https://discord\.com/api/webhooks/[0-9]{1,25}/[A-Za-z0-9_-]+", webhook
    ):
        return "unavailable"
    user_id = discord.get("user_id", "")
    if type(user_id) is int:
        user_id = str(user_id)
    users = [user_id] if isinstance(user_id, str) and re.fullmatch(r"[0-9]{1,25}", user_id) else []
    prefix = f"<@{users[0]}>\n" if users else ""
    limit = 2000 - len(prefix)
    if len(body) > limit:
        body = body[:limit - 1].rstrip() + "…"
    status, _ = http.request(
        "POST",
        webhook,
        body={"content": prefix + body, "allowed_mentions": {"parse": [], "users": users}},
        expect_json=False,
    )
    return "sent" if 200 <= status < 300 else "failed"


def deliver_notification(body, dry_run, http, channel, discord):
    try:
        if not notification_enabled():
            log("通知：⏭️ 全局关闭或本任务未被选择")
            return "disabled"
        if dry_run:
            log("通知：⏭️ 断网预演已生成脱敏总结")
            return "dry-run-skipped"
        if channel == "discord":
            result = notify_via_discord(body, http, discord)
        elif channel in ("qinglong", "panel", ""):
            result = notify_via_panel(body)
            if result == "unavailable":
                result = notify_via_adapter(body)
        else:
            result = "unavailable"
    except (Exception, SystemExit):
        result = "failed"
    if result == "sent":
        log("通知：✅ 脱敏总结已交给通知渠道")
        return "sent"
    log("通知：⚠️ 通知渠道不可用或投递失败，保留业务退出码")
    return "unavailable-or-failed"



def main():
    started, started_at = time.monotonic(), clock()
    dry_setting = os.environ.get("HOYOLAB_DRY_RUN", "0").strip().lower()
    dry_run = dry_setting in TRUE_VALUES
    dry_setting_valid = not dry_setting or dry_setting in TRUE_VALUES | FALSE_VALUES
    info_only = truthy("HOYOLAB_INFO_ONLY")
    channel = os.environ.get("HOYOLAB_NOTIFY_CHANNEL", "qinglong").strip().lower() or "qinglong"
    discord = {}
    http = HttpClient(timeout=30, dry_run=dry_run)
    config_error = None
    runners = []
    games = []
    unqueried_accounts = 0
    help_requested = False
    log(f"========== {TITLE} ==========")
    log(f"开始时间：{started_at}")
    log("阶段 0 参数配置：开始")
    try:
        if not dry_setting_valid:
            raise SafeError("HOYOLAB_DRY_RUN 配置无效，停止执行")
        parser = Parser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                        add_help=False)
        parser.add_argument("-h", "--help", action="store_true", help="显示使用说明")
        parser.add_argument("--accounts", type=int, nargs="*", help="从零开始的账号索引")
        parser.add_argument("--games", nargs="*", help="覆盖游戏选择，可用空格分隔")
        parser.add_argument("--info-only", action="store_true", help="仅查询签到信息")
        args = parser.parse_args()
        if args.help:
            parser.print_help()
            help_requested = True
        else:
            info_only = info_only or args.info_only
            lines = [line for line in os.environ.get("HOYOLAB_ACCOUNTS", "").splitlines()
                     if line.strip()]
            ltoken = os.environ.get("LTOKEN_V2", "").strip()
            ltuid = os.environ.get("LTUID_V2", "").strip()
            use_config_accounts = not (lines or ltoken or ltuid)
            config = {}
            if use_config_accounts or channel == "discord":
                try:
                    config = read_config()
                except SafeError:
                    if use_config_accounts:
                        raise
                    log("Discord 配置无法读取，业务继续")
            discord = config.get("discord", {})
            http.timeout = parse_timeout()
            env_games = os.environ.get("HOYOLAB_GAMES", "").strip()
            game_selection = " ".join(args.games) if args.games else env_games
            game_override = parse_games(game_selection) if game_selection else None
            accounts, config_accounts = load_accounts(lines, ltoken, ltuid, config)
            selections = selected_accounts(accounts, args.accounts)
            secrets = {ltoken, ltuid} - {""}
            for account in accounts:
                if isinstance(account, dict):
                    secrets.update(credential_parts(account.get("cookie")))
            if isinstance(discord, dict):
                webhook = discord.get("webhook_url")
                if isinstance(webhook, str) and webhook:
                    secrets.update((webhook, webhook.rsplit("/", 1)[-1]))
                    secrets.discard("")
            secrets = sorted(secrets, key=len, reverse=True)
    except SafeError as error:
        config_error = str(error)
    except Exception:
        config_error = "无法解析配置，详情已隐藏"

    mode = ("预演开关无效" if not dry_setting_valid else "断网预演" if dry_run
            else "仅查询信息" if info_only else "真实签到")
    account_total = 0 if config_error or help_requested else len(selections)
    log(f"运行模式：{mode}；账号数：{account_total}")
    if config_error:
        log(f"阶段 0 参数配置：❌ {config_error}（{time.monotonic() - started:.2f} 秒）")
    else:
        log(f"阶段 0 参数配置：✅ 完成（{time.monotonic() - started:.2f} 秒）")
    if account_total:
        for position, (index, account) in enumerate(selections, 1):
            runner = AccountRunner(position)
            runners.append(runner)
            index_label = f"（配置索引 {index}）" if account is not None else ""
            log(f"账号 {position}{index_label}：开始")
            run_account(runner, account, config_accounts, http, game_override, info_only, secrets)
            runner.finish()
            if runner.stop_business:
                unqueried_accounts = account_total - position
                if unqueried_accounts:
                    log(f"星布谷地当前账号未核实，停止后续 {unqueried_accounts} 个账号")
                break
            if not dry_run and position != account_total:
                time.sleep(1)
        completed_names = {name for runner in runners for name, _, _ in runner.results}
        games = game_override or [slug for slug in GAMES if GAMES[slug]["name"] in completed_names]

    counts = {state: sum(runner.status == state for runner in runners)
              for state in ("success", "alreadyComplete", "failure", "dry-run")}
    succeeded = counts["success"] + counts["alreadyComplete"]
    failed = 1 if config_error else counts["failure"]
    status = (
        "configuration-error" if config_error
        else "help" if help_requested
        else "partial-failure" if failed and (succeeded or counts["dry-run"])
        else "failure" if failed
        else "dry-run" if dry_run
        else "success"
    )
    task_details = task_totals(runners, config_error)
    tasks = {legacy: sum(counts_by_task[state] for counts_by_task in task_details.values())
             for state, legacy in LEGACY_STATES.items()}
    tasks.update(total=sum(tasks.values()), failed=tasks["failure"])
    account_line = (f"任务统计：账号 {account_total}，成功 {succeeded}（含已完成 {counts['alreadyComplete']}），"
                    f"失败 {failed}，预演 {counts['dry-run']}；最终状态 {status}")
    body = notification_body(account_line, config_error, task_details, runners)
    notification = "disabled"
    use_local_footer = dry_run or any(runner.planet_selected for runner in runners)
    _ql_run_footer, _ = random_text(dry_run=use_local_footer, timeout=3.0)
    if not help_requested:
        notify_stage = len(DEFAULT_GAMES) + 3
        log(f"阶段 {notify_stage} 通知：开始")
        notification_started = time.monotonic()
        try:
            if dry_setting_valid:
                notification = deliver_notification((body + "\n" + _ql_run_footer), dry_run, http, channel, discord)
            else:
                log("通知：⏭️ 预演开关无效，跳过投递")
        except Exception:
            notification = "unavailable-or-failed"
            log("通知：⚠️ 适配器发现或调用失败，保留业务退出码")
        log(f"阶段 {notify_stage} 通知：结束（{time.monotonic() - notification_started:.2f} 秒）")

    finished_at = clock()
    elapsed = round(time.monotonic() - started, 2)
    log("--------------------------------------------------------")
    log(account_line)
    log(task_line("子任务统计", {
        "success": tasks["success"], "already_complete": tasks["alreadyComplete"],
        "skipped": tasks["skipped"], "failed": tasks["failure"],
    }) + f"，总数 {tasks['total']}")
    log(f"完成时间：{finished_at}；总耗时 {elapsed:.2f} 秒；通知状态 {notification}；最终状态 {status}")
    if status == "dry-run":
        log("DRY_RUN_OK：断网预演通过，凭据格式已检查，未执行网络请求或签到")
    elif status == "success":
        log("业务验证通过")
    exit_code = int(bool(failed))
    summary = {
        "task": TITLE, "catalogId": CATALOG_ID, "mode": "dry-run" if dry_run else "live",
        "status": status, "accounts": account_total, "success": succeeded,
        "alreadyComplete": counts["alreadyComplete"], "failure": failed, "failed": failed,
        "dryRun": counts["dry-run"], "configurationError": bool(config_error), "infoOnly": info_only,
        "games": games, "tasks": tasks, "task_details": task_details,
        "notification": notification, "startTime": started_at, "finishTime": finished_at,
        "durationSeconds": elapsed, "elapsedSeconds": elapsed, "exitCode": exit_code,
    }
    if unqueried_accounts:
        summary["unqueriedAccounts"] = unqueried_accounts
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
