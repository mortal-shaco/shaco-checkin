#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 机场签到（HTM面板）
# cron: 22 2 * * *
# publish-path: scripts/airport_sg_checkin.py
# filename: airport_sg_checkin.py
#
# 发布路径（产品专属，解决 release-path-collision / path-rename-required）：
#   scripts/airport_sg_checkin.py
# 禁止占用 scripts/airport.py（已由其他产品 8cd72e9849a3c893 使用）。
# 禁止回退为通用 main.py / airport.py / index.js。
#
# 上游：ternurarl/Airport-Checkin，main.py
# https://github.com/ternurarl/Airport-Checkin
# 提交：766b0c579ae8448f4cdbf0802b092508b91b767c
# 参考：zhjc1124/ssr_autocheckin（上游 README 声明）
# SPDX-License-Identifier: MIT
# effectiveLicense: MIT
#
# MIT License
# Copyright (c) 2022 小草
# Copyright (c) ternurarl/Airport-Checkin contributors
#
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
"""机场 HTM 面板每日签到（user-login.htm / sg_sign.htm）。

功能清点（相对上游 main.py）：
- 打开面板根地址建立会话
- POST /user-login.htm 使用邮箱与密码登录（字段 email/passwd/code）
- POST /sg_sign.htm 每日签到，按明确 ret 或已知成功/已签文案判定结果
- 多账号：AIRPORT_SG_ACCOUNTS 仅按换行分隔，每非空行一个
  面板根地址|邮箱|密码（仅按前两个 | 分割，密码后续 | 保留）；禁止用 &、@ 分账号
- 兼容单账号 EMAIL + PASSWORD + BASE_URL
- 移除 verify=False、无超时请求、Server酱/Telegram URL 直推与打印原始响应
- 单个账号格式错误独立失败；服务端 msg 仅用于结果分类，不原样输出
- 默认通知按清单选择；QINGLONG_NOTIFY=1 强制开启、0 关闭，auto 使用清单
- AIRPORT_SG_DRY_RUN=1 完全断网预演；青龙 notify 脱敏汇总与 TASK_SUMMARY

面板地址取自本人机场官网地址栏（HTTPS 根地址，不含登录路径）。
邮箱与密码为该站注册账号；不支持验证码/二步验证。
建议 Cron：22 2 * * *（上游未声明计划，按每日签到维护）。
发布文件名必须使用 airport_sg_checkin.py，不得占用通用 airport.py。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = '机场签到（HTM面板）'
_QL_LOG_MODE_VARS = ('AIRPORT_SG_DRY_RUN',)
_QL_LOG_SCHEMA = (('stages',), ('',), ('accountCount',))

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


import fnmatch


import http.cookiejar
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

TITLE = "机场签到（HTM面板）"
CATALOG_ID = "8a735e8a8b20c238"
SCRIPT_PATH = "scripts/airport_sg_checkin.py"
ACCOUNTS_ENV = "AIRPORT_SG_ACCOUNTS"
DRY_RUN_ENV = "AIRPORT_SG_DRY_RUN"
DISABLED = {"0", "false", "no", "off"}
ENABLED = {"1", "true", "yes", "on"}
TIMEOUT = 20
MAX_BYTES = 1024 * 1024
ALREADY_MSGS = {
    "您今天已经签到过了",
    "您今天已经签到过了。",
    "您今天已经签到过了...",
    "今天已经签到过了",
    "今天已经签到过了。",
    "今日已签到",
    "今日已签到。",
    "已经签到过了",
    "重复签到",
}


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


def stamp():
    return datetime.now().strftime("%H:%M:%S")


def log(message):
    _ql_log_print(f"[{stamp()}] {message}", flush=True)


def enabled(name, default="0"):
    value = os.getenv(name, default).strip().lower()
    if value == "" and default:
        value = default.strip().lower()
    if value not in ENABLED | DISABLED:
        raise ValueError(f"{name} 必须为 1/0、true/false、yes/no 或 on/off")
    return value in ENABLED


def safe_text(value, secrets):
    text = str(value)
    for secret in sorted((s for s in secrets if s), key=len, reverse=True):
        text = text.replace(secret, "[已隐藏]")
    text = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", text)
    return "".join(c for c in text if c.isprintable() or c in "\n\t")[:240]


def validate_base(url):
    base = (url or "").strip().rstrip("/")
    parsed = urllib.parse.urlsplit(base)
    try:
        parsed.port
    except ValueError as exc:
        raise ValueError("面板地址端口无效") from exc
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or any(c.isspace() for c in base)
    ):
        raise ValueError("面板地址须为不含凭据、查询参数或片段的 HTTPS 根地址")
    return base


def validate_email(email):
    text = (email or "").strip()
    if "@" not in text or text.startswith("@") or text.endswith("@") or " " in text:
        raise ValueError("邮箱格式无效")
    return text


def parse_account_line(line):
    text = line.strip()
    if not text:
        raise ValueError("账号行为空")
    if text.startswith("{"):
        item = json.loads(text)
        if not isinstance(item, dict):
            raise ValueError("账号 JSON 须为对象")
        url = item.get("url") or item.get("base_url") or item.get("BASE_URL")
        email = item.get("email") or item.get("EMAIL")
        password = item.get("password") or item.get("passwd") or item.get("PASSWORD")
        if not all(isinstance(v, str) and v.strip() for v in (url, email, password)):
            raise ValueError("账号 JSON 须含 url、email、password")
        return validate_base(url), validate_email(email), password
    parts = text.split("|", 2)
    if len(parts) != 3 or not parts[0].strip() or not parts[1].strip() or not parts[2]:
        raise ValueError("账号行须为 面板根地址|邮箱|密码，或含 url/email/password 的 JSON")
    return validate_base(parts[0]), validate_email(parts[1]), parts[2]


def load_accounts():
    # 多账号仅允许换行分隔（newline）；同一行内的 | 只用于字段，&/@ 不作账号分隔符。
    raw = os.getenv(ACCOUNTS_ENV, "")
    lines = [line for line in raw.splitlines() if line.strip()]
    accounts = []
    if lines:
        for line in lines:
            try:
                accounts.append(parse_account_line(line))
            except (ValueError, TypeError, AttributeError):
                # 不回显解析异常；JSON 错误可能包含凭据原文。
                accounts.append(None)
        return accounts
    email = os.getenv("EMAIL", "").strip()
    password = os.getenv("PASSWORD", "")
    base = os.getenv("BASE_URL", "").strip()
    if not email and not password and not base:
        raise ValueError(
            f"请设置 {ACCOUNTS_ENV}（每非空行一个账号：面板根地址|邮箱|密码；"
            "仅换行分账号），或兼容单账号 EMAIL、PASSWORD、BASE_URL"
        )
    if not email or not password or not base:
        raise ValueError("兼容单账号时须同时设置 EMAIL、PASSWORD、BASE_URL")
    try:
        return [(validate_base(base), validate_email(email), password)]
    except ValueError:
        return [None]


class SafeError(Exception):
    """仅包含可公开的固定错误信息。"""


class SameOriginRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old = urllib.parse.urlsplit(req.full_url)
        new = urllib.parse.urlsplit(newurl)
        if (old.scheme, old.hostname, old.port) != (new.scheme, new.hostname, new.port):
            raise SafeError("拒绝跨站重定向")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Client:
    def __init__(self, base):
        self.base = base
        jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(jar),
            SameOriginRedirect(),
        )

    def request(self, path="", data=None, referer=None, expect_json=False, method=None):
        url = self.base + path
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/115.0.0.0 Safari/537.36 QinglongAirportSG/1.0"
            )
        }
        body = None
        if data is not None:
            body = urllib.parse.urlencode(data).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
        elif method and method.upper() == "POST":
            # 无表单字段时仍发空 POST，对齐上游 session.post('/sg_sign.htm')。
            body = b""
        if referer:
            headers["Referer"] = referer
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=TIMEOUT) as response:
                if response.status != 200:
                    raise SafeError(f"HTTP 状态异常（{response.status}）")
                raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise SafeError("响应超出大小限制")
            text = raw.decode("utf-8", errors="replace")
            if not expect_json:
                return text
            payload = json.loads(text)
            if not isinstance(payload, dict):
                raise SafeError("接口响应不是 JSON 对象")
            return payload
        except SafeError:
            raise
        except urllib.error.HTTPError as error:
            raise SafeError(f"HTTP 请求失败（状态 {error.code}）") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise SafeError("网络、超时或证书校验失败") from None
        except (ValueError, UnicodeError, json.JSONDecodeError):
            raise SafeError("接口返回无效 JSON") from None


def show_identity(payload, secrets):
    containers = [payload]
    for key in ("user", "data"):
        if isinstance(payload.get(key), dict):
            containers.append(payload[key])
    for container in containers:
        for key in ("nickname", "username", "display_name", "displayName", "uid", "public_uid"):
            value = container.get(key)
            if not isinstance(value, (str, int)) or isinstance(value, bool):
                continue
            value = str(value)
            if (
                not value
                or len(value) > 100
                or "@" in value
                or any(secret and secret in value for secret in secrets)
                or re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", value)
                or any(ord(c) < 32 or ord(c) == 127 for c in value)
            ):
                continue
            log(f"官方账号身份（{key}）：{value}")
            return


def login_ok(payload):
    if not isinstance(payload, dict):
        return False
    if "ret" in payload:
        return payload["ret"] is True or payload["ret"] in (1, "1")
    msg = str(payload.get("msg", "")).strip()
    if any(word in msg for word in ("失败", "错误", "无效", "不正确", "不存在", "验证码", "未登录")):
        return False
    return msg in ("登录成功", "登录成功。", "登陆成功", "登陆成功。") or payload.get("result") in (True, 1, "1", "success")


def classify_checkin(payload):
    msg = str(payload.get("msg", "")).strip()
    ret = payload.get("ret")
    # 禁止把“未获得”“尚未签到”等失败提示当成成功。
    if any(word in msg for word in ("失败", "错误", "无效", "未登录", "尚未", "未获得", "未签到")):
        return "failure", "签到业务未确认成功"
    if msg in ALREADY_MSGS:
        return "alreadyComplete", "今日签到已完成"
    if ret is True or ret in (1, "1"):
        return "success", "签到已验证成功"
    if ret is None and msg in ("签到成功", "签到成功。", "签到完成", "签到完成。"):
        return "success", "签到已验证成功"
    return "failure", "签到业务未确认成功"


def run_account(index, base, email, password, dry):
    started = time.monotonic()
    stats = {
        "total": 3,
        "success": 0,
        "alreadyComplete": 0,
        "skipped": 0,
        "failed": 0,
    }
    secrets = [email, password, base]
    status = "failure"
    log(f"账号 {index} 开始")
    steps = ("初始化面板会话", "登录账号", "每日签到")
    client = None
    for stage, title in enumerate(steps, 1):
        tick = time.monotonic()
        log(f"账号 {index} 阶段 {stage}/3：{title}")
        try:
            if stage == 1:
                if not email or not password:
                    raise SafeError("账号配置无效：须为有效邮箱与非空密码")
                if dry:
                    stats["skipped"] += 1
                    log(f"⏭️ 断网预演：{title}已模拟；耗时 {time.monotonic() - tick:.2f} 秒")
                    continue
                client = Client(base)
                client.request("", expect_json=False)
                stats["success"] += 1
                log(f"✅ {title}成功；耗时 {time.monotonic() - tick:.2f} 秒")
                continue
            if dry:
                stats["skipped"] += 1
                log(f"⏭️ 断网预演：{title}请求已模拟；耗时 {time.monotonic() - tick:.2f} 秒")
                continue
            if stage == 2:
                assert client is not None
                login_url = base + "/user-login.htm"
                # 只发一次登录请求：JSON 则校验 ret/msg；HTML/非 JSON 交给后续签到结果闭合。
                text = client.request(
                    "/user-login.htm",
                    {"email": email, "passwd": password, "code": ""},
                    referer=login_url,
                    expect_json=False,
                )
                payload = None
                stripped = text.lstrip()
                if stripped.startswith("{") or stripped.startswith("["):
                    try:
                        parsed = json.loads(text)
                    except (ValueError, TypeError):
                        parsed = None
                    if not isinstance(parsed, dict):
                        raise SafeError("登录接口返回无效 JSON 对象")
                    if isinstance(parsed, dict):
                        payload = parsed
                        if not login_ok(payload):
                            raise SafeError("登录业务未确认成功")
                        show_identity(payload, secrets)
                if payload is None:
                    log(f"⏭️ 登录响应未提供可验证 JSON，等待签到结果确认；耗时 {time.monotonic() - tick:.2f} 秒")
                    stats["skipped"] += 1
                else:
                    stats["success"] += 1
                    log(f"✅ {title}成功；耗时 {time.monotonic() - tick:.2f} 秒")
                continue
            assert client is not None
            payload = client.request(
                "/sg_sign.htm",
                data=None,
                referer=base + "/user-login.htm",
                expect_json=True,
                method="POST",
            )
            show_identity(payload, secrets)
            outcome, msg = classify_checkin(payload)
            detail = safe_text(msg, secrets) if msg else ""
            if outcome == "success":
                stats["success"] += 1
                log(
                    f"✅ 签到已验证成功"
                    + (f"：{detail}" if detail else "")
                    + f"；耗时 {time.monotonic() - tick:.2f} 秒"
                )
            elif outcome == "alreadyComplete":
                stats["alreadyComplete"] += 1
                log(
                    f"☑️ 今日签到已完成"
                    + (f"：{detail}" if detail else "")
                    + f"；耗时 {time.monotonic() - tick:.2f} 秒"
                )
            else:
                raise SafeError("签到业务未确认成功（ret/msg 未通过校验）")
        except Exception as error:
            stats["failed"] += 1
            remaining = 3 - stage
            stats["skipped"] += remaining
            message = (
                str(error)
                if isinstance(error, (SafeError, ValueError))
                else "请求处理失败，异常详情已隐藏"
            )
            log(f"❌ {message}；耗时 {time.monotonic() - tick:.2f} 秒")
            if remaining:
                log(f"⏭️ 后续 {remaining} 个阶段因前置失败跳过")
            status = "failure"
            break
    else:
        status = "dry-run" if dry else "success"
    stats["seconds"] = round(time.monotonic() - started, 2)
    log(
        f"账号 {index} 统计：总任务 {stats['total']}，成功 {stats['success']}，"
        f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，"
        f"失败 {stats['failed']}，耗时 {stats['seconds']:.2f} 秒；状态 {status}"
    )
    return {"account": index, "status": status, **stats}


def notification_enabled():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in DISABLED:
        return False
    if switch in ENABLED:
        return True
    if switch != "auto":
        log("⚠️ QINGLONG_NOTIFY 值无效，按自动选择处理")
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS", "")
    selectors = [part.lower() for part in re.split(r"[,;\s]+", selection) if part]
    identities = (CATALOG_ID, SCRIPT_PATH, Path(SCRIPT_PATH).name,
                  Path(__file__).name, "output/candidate.py")
    return any(fnmatch.fnmatch(identity.lower(), selector)
               for selector in selectors for identity in identities)


def notify_summary(body, dry):
    if not notification_enabled():
        log("⏭️ 通知已由 QINGLONG_NOTIFY 关闭")
        return "disabled"
    if dry:
        log("通知预演：" + body)
        return "断网预演（未发送）"
    candidates = []
    if os.getenv("QINGLONG_NOTIFY_DIR"):
        candidates.append(Path(os.environ["QINGLONG_NOTIFY_DIR"]) / "notify.py")
    candidates.extend(
        [
            Path(__file__).resolve().parent / "notify.py",
            Path("/ql/data/scripts/notify.py"),
            Path("/ql/scripts/notify.py"),
        ]
    )
    try:
        spec = importlib.util.find_spec("notify")
        if spec and spec.origin:
            candidates.insert(0, Path(spec.origin))
    except (ImportError, ValueError):
        pass
    for path in candidates:
        if not path.is_file():
            continue
        try:
            adapter = (
                "import importlib.util,json,sys;"
                "s=importlib.util.spec_from_file_location('notify',sys.argv[1]);"
                "m=importlib.util.module_from_spec(s); s.loader.exec_module(m);"
                "v=json.load(sys.stdin); m.send(v['title'],v['body'])"
            )
            subprocess.run(
                [sys.executable, "-c", adapter, str(path)],
                input=json.dumps({"title": TITLE, "body": body}, ensure_ascii=False),
                text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=25,
                check=True,
            )
            log("✅ 青龙通知已提交")
            return "已调用青龙通知"
        except (OSError, subprocess.SubprocessError):
            log("⚠️ 青龙通知发送失败，保留业务退出码")
            return "通知失败（不改变业务退出码）"
    log("⚠️ 未找到青龙 notify.py，保留业务退出码")
    return "未找到青龙 notify.py（不改变业务退出码）"


def main():
    started = time.monotonic()
    start = datetime.now().isoformat(timespec="seconds")
    log(f"========== {TITLE} ==========")
    log(f"脚本路径：{SCRIPT_PATH}")
    log(f"🕒 开始时间：{start}")
    dry = False
    accounts = []
    results = []
    config_error = False
    try:
        dry = enabled(DRY_RUN_ENV)
        log("运行模式：断网预演" if dry else "运行模式：正式签到")
        log("阶段 1：校验配置")
        accounts = load_accounts()
        log(f"账号总数：{len(accounts)}")
        _ql_human_log.account_plan(accounts)
        for index, account in enumerate(accounts, 1):
            if account is None:
                log(f"账号 {index} 阶段 1/3：校验账号配置；耗时 0.00 秒")
                log("❌ 账号配置无效：检查 HTTPS 面板地址、邮箱和密码，或 JSON 字段类型；后续两阶段跳过")
                item = {"account": index, "status": "failure", "total": 3,
                        "success": 0, "alreadyComplete": 0, "skipped": 2,
                        "failed": 1, "seconds": 0.0}
                results.append(item)
                log(f"账号 {index} 统计：总任务 3，成功 0，已完成 0，跳过 2，失败 1，耗时 0.00 秒；状态 failure")
                continue
            base, email, password = account
            results.append(run_account(index, base, email, password, dry))
    except Exception as error:
        config_error = True
        message = "配置处理失败，请检查环境变量格式和必填项"
        log(f"❌ 配置错误：{message}")
        log(f"账号总数：{len(accounts)}")
    failed = sum(1 for item in results if item["status"] == "failure")
    passed = len(results) - failed
    status = (
        "configuration-error"
        if config_error
        else "partial-failure"
        if failed and passed
        else "failure"
        if failed
        else "dry-run"
        if dry
        else "success"
    )
    code = 1 if config_error or failed else 0
    body = (
        f"状态：{status}；账号总数：{len(accounts)}；"
        f"成功数：{0 if dry else passed}；失败数：{failed}；"
        f"预演通过数：{passed if dry else 0}；配置错误：{int(config_error)}"
    )
    log("阶段 2：发送脱敏通知")
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    notification = notify_summary((body + "\n" + _ql_run_footer), dry)
    finish = datetime.now().isoformat(timespec="seconds")
    task_stats = {
        key: sum(item[key] for item in results)
        for key in ("total", "success", "alreadyComplete", "skipped", "failed")
    }
    log("----------------------------------------")
    log(body)
    log(
        f"子任务统计：总数 {task_stats['total']}，成功 {task_stats['success']}，"
        f"已完成 {task_stats['alreadyComplete']}，跳过 {task_stats['skipped']}，"
        f"失败 {task_stats['failed']}"
    )
    log(
        f"完成时间：{finish}；总耗时：{time.monotonic() - started:.2f} 秒；"
        f"通知状态：{notification}"
    )
    log(f"最终状态：{status}；退出码：{code}")
    summary = {
        "task": TITLE,
        "catalogId": CATALOG_ID,
        "scriptPath": SCRIPT_PATH,
        "status": status,
        "mode": "dry-run" if dry else "live",
        "accountCount": len(accounts),
        "successCount": 0 if dry else passed,
        "failureCount": failed,
        "dryRunCount": passed if dry else 0,
        "configurationError": config_error,
        "stages": task_stats,
        "accounts": results,
        "notification": notification,
        "startTime": start,
        "finishTime": finish,
        "seconds": round(time.monotonic() - started, 2),
        "exitCode": code,
    }
    _ql_log_print(
        "TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )
    print(_ql_run_footer, flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
