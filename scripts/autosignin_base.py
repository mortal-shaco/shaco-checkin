#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 广州信息技术职校微信签到
# cron: 30 7 * * *
#
# 来源：RyrieNorth/AppAutoSignIn AutoSignIn-Base.py（MIT）
# https://github.com/RyrieNorth/AppAutoSignIn
# 提交：29ec0efbeda57629c5ee1a08eaa869b41046f5b6
# 同仓参考：AutoSignIn-Server-v2.py / AutoSignIn-Server.py / autoSignIn-v3.py
#
# MIT License
#
# Copyright (c) RyrieNorth / AppAutoSignIn contributors
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""广州信息技术职业学校学生微信平台（gzsx.qidisoft.cn）每日签到。

功能清点（相对上游 AutoSignIn-Base.py 与同仓参考）：
- 主源仅为 ComApi/PostObject 空模板；参考脚本补齐 gzsxWebApi.DoSignin 载荷。
- 正式模式按账号提交每日签到；以响应 status=success 判定业务成功。
- 移除源码硬编码坐标、原始响应打印、无超时请求与 Server 酱推送。
- 登录取 Token（v3 CLI）不并入定时任务：微信 OAuth/验证码流程不适合青龙调度；
  请在微信端绑定后自行取得 apitoken 与 UserID。
- 多账号、GZSX_DRY_RUN 断网预演、超时、时间轴日志、青龙通知与 TASK_SUMMARY。

GZSX_ACCOUNTS：每个非空行一个账号，格式 apitoken|userid；仅在第一个竖线处分割。
兼容单账号别名：同时设置 GZSX_APITOKEN 与 GZSX_USERID（仅当 GZSX_ACCOUNTS 为空）。
可选定位：GZSX_LAT / GZSX_LNG / GZSX_ADDRESS / GZSX_DISTANCE / GZSX_ACCURACY；
默认留空，不伪造学校坐标。
GZSX_UA：可选 User-Agent；不填使用微信内置浏览器常见 UA。
GZSX_TIMEOUT：单次请求超时秒数，默认 20，范围 5..60。
GZSX_DRY_RUN=1：完全断网预演，只校验配置，不发起网络请求，不声明业务成功。
建议 Cron：30 7 * * *。不打印 apitoken、原始响应或设备标识。
"""
from __future__ import annotations

_QL_LOG_TITLE = '广州信息技术职校微信签到'
_QL_LOG_MODE_VARS = ('GZSX_DRY_RUN',)
_QL_LOG_SCHEMA = (('taskStatistics',), ('accountStatistics', ''), ('accounts',))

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

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import fnmatch
import importlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TITLE = "广州信息技术职校微信签到"
CATALOG_ID = "36caf0959fcbed55"
APPLICATION_KEY = "app"
SIGNIN_URL = "http://gzsx.qidisoft.cn/WXPlatGZSXStu/ComApi/PostObject"
API_NAME = "gzsxWebApi.DoSignin"
DEFAULT_TIMEOUT = 20
MAX_RESPONSE_BYTES = 65536
DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/81.0.4044.138 Safari/537.36 "
    "NetType/WIFI MicroMessenger/7.0.20.1781(0x6700143B) "
    "WindowsWechat(0x6307001d)"
)
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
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

def mask_account_identity(value):
    """Only expose a short recognizable label from an account identifier."""
    text = "".join(ch for ch in str(value or "").strip() if ch.isprintable())
    if not text:
        return ""
    if "@" in text:
        return text[:1] + "***@***"
    if len(text) < 7:
        return text[:1] + "***"
    return text[:2] + "***" + text[-2:]



class SafeError(Exception):
    """只允许固定的脱敏说明进入日志。"""


def now_text() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def stamp() -> str:
    return time.strftime("%H:%M:%S")


def log(message: str) -> None:
    _ql_log_print("[{}] {}".format(stamp(), message), flush=True)


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def env_flag(name: str, default: str = "0") -> bool:
    return env(name, default).lower() in TRUE_VALUES


def compact(value: Any, limit: int = 160) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:limit]


def resolve_timeout() -> float:
    raw = env("GZSX_TIMEOUT")
    if not raw:
        return float(DEFAULT_TIMEOUT)
    try:
        value = float(raw)
    except ValueError as exc:
        raise SafeError("GZSX_TIMEOUT 须为数字秒数") from exc
    if value < 5 or value > 60:
        raise SafeError("GZSX_TIMEOUT 须在 5 到 60 秒之间")
    return value


def parse_account_line(text: str) -> Dict[str, str]:
    if "|" not in text:
        raise SafeError("账号行缺少分隔符；格式为 apitoken|userid")
    token, userid = text.split("|", 1)
    token = token.strip()
    userid = userid.strip()
    if not token or not userid:
        raise SafeError("apitoken 或 userid 为空")
    if any(ord(ch) < 32 for ch in token) or any(ord(ch) < 32 for ch in userid):
        raise SafeError("账号行含控制字符")
    return {"apitoken": token, "userid": userid}


def parse_accounts(raw: str) -> List[Dict[str, str]]:
    accounts: List[Dict[str, str]] = []
    for line in raw.splitlines():
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        accounts.append(parse_account_line(text))
    return accounts


def load_accounts() -> List[Dict[str, str]]:
    raw = env("GZSX_ACCOUNTS")
    if raw:
        accounts = parse_accounts(raw)
        if not accounts:
            raise SafeError("GZSX_ACCOUNTS 没有有效账号行")
        return accounts
    token = env("GZSX_APITOKEN")
    userid = env("GZSX_USERID")
    if token or userid:
        if not token or not userid:
            raise SafeError(
                "兼容别名需同时提供 GZSX_APITOKEN 与 GZSX_USERID；"
                "推荐改用 GZSX_ACCOUNTS（apitoken|userid）"
            )
        return [{"apitoken": token, "userid": userid}]
    raise SafeError("未配置 GZSX_ACCOUNTS；请按每个非空行 apitoken|userid 填写")


def location_fields() -> Dict[str, str]:
    return {
        "lat": env("GZSX_LAT"),
        "lng": env("GZSX_LNG"),
        "distance": env("GZSX_DISTANCE"),
        "accuracy": env("GZSX_ACCURACY"),
        "address": env("GZSX_ADDRESS"),
    }


def build_payload(userid: str, location: Dict[str, str]) -> Dict[str, Any]:
    return {
        "apiName": API_NAME,
        "UserID": userid,
        "lat": location.get("lat", ""),
        "lng": location.get("lng", ""),
        "distance": location.get("distance", ""),
        "accuracy": location.get("accuracy", ""),
        "address": location.get("address", ""),
        "type": 1,
        "locationStatus": "1",
        "signinStatus": "1",
        "remark": "",
        "fileJson": "[]",
    }


def build_headers(apitoken: str) -> Dict[str, str]:
    return {
        "Host": "gzsx.qidisoft.cn",
        "Connection": "keep-alive",
        "apitoken": apitoken,
        "User-Agent": env("GZSX_UA") or DEFAULT_UA,
        "Content-Type": "application/json;charset=UTF-8",
        "Referer": "http://gzsx.qidisoft.cn/WXPlatGZSXStu/dist/index.html",
        "Accept-Encoding": "gzip, deflate",
        "Accept": "application/json, text/plain, */*",
    }


def http_post_json(
    url: str, headers: Dict[str, str], payload: Dict[str, Any], timeout: float
) -> Dict[str, Any]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise SafeError("响应过大，已中止读取")
            if response.getcode() != 200:
                raise SafeError("HTTP 状态码异常：{}".format(response.getcode()))
    except SafeError:
        raise
    except urllib.error.HTTPError as exc:
        raise SafeError("HTTP 错误：{}".format(exc.code)) from exc
    except urllib.error.URLError as exc:
        raise SafeError("网络错误：{}".format(compact(getattr(exc, "reason", exc)))) from exc
    except Exception as exc:
        raise SafeError("请求失败：{}".format(compact(type(exc).__name__))) from exc
    try:
        data = json.loads(raw.decode("utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        raise SafeError("响应不是合法 JSON") from exc
    if not isinstance(data, dict):
        raise SafeError("响应 JSON 结构异常")
    return data


def extract_identity(data: Dict[str, Any], userid: str) -> str:
    for key in ("name", "nickname", "userName", "username", "displayName", "NickName"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    memo = data.get("memo")
    if isinstance(memo, dict):
        for key in ("name", "nickname", "uid"):
            value = memo.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
            if isinstance(value, (int, float)):
                return str(value)
    return userid


def interpret_signin(data: Dict[str, Any]) -> Tuple[str, str]:
    status = str(data.get("status") or "").strip().lower()
    message = compact(
        data.get("msg")
        or data.get("message")
        or data.get("Message")
        or data.get("error")
        or ""
    )
    if status == "success":
        return "success", message or "签到成功"
    lowered = message.lower()
    if any(token in message for token in ("已签到", "重复签到", "今日已签")) or "already" in lowered:
        return "alreadyComplete", message or "今日已签到"
    return "failure", message or "签到未成功"


def script_selectors() -> List[str]:
    script = Path(__file__).resolve()
    return [
        CATALOG_ID,
        script.name,
        "candidate.py",
        "gzsx_wechat_signin.py",
        "AutoSignIn-Base.py",
        "output/candidate.py",
        "scripts/gzsx_wechat_signin.py",
        script.as_posix(),
    ]


def notification_selected() -> bool:
    switch = env("QINGLONG_NOTIFY", "auto").lower() or "auto"
    if switch in FALSE_VALUES:
        return False
    if switch in TRUE_VALUES:
        return True
    selected = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selected is None:
        return False
    stripped = selected.strip()
    if stripped == "":
        return False
    if stripped == "*":
        return True
    patterns = [part for part in re.split(r"[,;\s]+", stripped) if part]
    choices = script_selectors()
    return any(
        fnmatch.fnmatchcase(choice, pattern)
        for pattern in patterns
        for choice in choices
    )


def discover_notify_paths() -> Tuple[List[Path], List[Path]]:
    dirs: List[Path] = []
    custom = env("QINGLONG_NOTIFY_DIR")
    if custom:
        dirs.append(Path(custom))
    dirs.extend([Path("/ql/data/scripts"), Path("/ql/scripts")])
    py_paths = [directory / "notify.py" for directory in dirs]
    js_paths = [directory / "sendNotify.js" for directory in dirs]
    return py_paths, js_paths


def send_via_python(title: str, body: str, paths: List[Path]) -> bool:
    try:
        module = importlib.import_module("notify")
        sender = getattr(module, "send", None)
        if callable(sender):
            sender(title, body)
            return True
    except Exception:
        pass
    for path in paths:
        try:
            if not path.is_file():
                continue
            spec = importlib.util.spec_from_file_location("qinglong_gzsx_notify", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                sender(title, body)
                return True
        except Exception:
            continue
    return False


def send_via_node(title: str, body: str, paths: List[Path]) -> bool:
    node = None
    for candidate in ("node", "nodejs"):
        from shutil import which

        node = which(candidate)
        if node:
            break
    if not node:
        return False
    payload = json.dumps({"title": title, "body": body}, ensure_ascii=False)
    worker = (
        "const fs=require('fs');const p=JSON.parse(fs.readFileSync(0,'utf8'));"
        "Promise.resolve().then(()=>require(process.argv[1]).sendNotify(p.title,p.body))"
        ".then(r=>process.exit(r===false?1:0)).catch(()=>process.exit(1));"
    )
    for path in paths:
        if not path.is_file():
            continue
        try:
            completed = subprocess.run(
                [node, "-e", worker, str(path.resolve())],
                input=payload,
                text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
                check=False,
            )
            if completed.returncode == 0:
                return True
        except Exception:
            continue
    return False


def notify(summary: str, dry_run: bool) -> str:
    if not notification_selected():
        log("{} 通知：未启用或未命中通知名单".format(ICONS["skipped"]))
        return "disabled"
    if dry_run:
        log("{} 通知预演：{}".format(ICONS["skipped"], summary))
        return "dry-run"
    py_paths, js_paths = discover_notify_paths()
    try:
        if send_via_python(TITLE, summary, py_paths):
            log("{} 通知已通过 notify.py 发送".format(ICONS["success"]))
            return "sent"
        if send_via_node(TITLE, summary, js_paths):
            log("{} 通知已通过 sendNotify.js 发送".format(ICONS["success"]))
            return "sent"
        log("{} 通知工具不可用；保留业务退出码".format(ICONS["warning"]))
        return "unavailable"
    except Exception:
        log("{} 通知发送失败；保留业务退出码".format(ICONS["warning"]))
        return "failed"


def process_account(
    index: int,
    total: int,
    account: Dict[str, str],
    location: Dict[str, str],
    timeout: float,
    dry_run: bool,
) -> Dict[str, Any]:
    account_started = time.monotonic()
    userid = account["userid"]
    result: Dict[str, Any] = {
        "account": index,
        "ok": False,
        "status": "failure",
        "identity": mask_account_identity(userid),
        "message": "",
        "elapsedSeconds": 0.0,
        "tasks": {
            "total": 1,
            "success": 0,
            "alreadyComplete": 0,
            "skipped": 0,
            "failure": 0,
        },
    }
    log("---------- 账号 {}/{} ----------".format(index, total))

    stage1 = time.monotonic()
    log("账号 {} / 阶段 1 参数检查".format(index))
    try:
        if not account["apitoken"] or not userid:
            raise SafeError("凭据不完整")
        log(
            "{} 参数检查通过；脱敏 UID：{}；阶段 1 耗时 {:.2f}秒".format(
                ICONS["success"], result["identity"], time.monotonic() - stage1
            )
        )
    except SafeError as error:
        log("{} {}".format(ICONS["failure"], error))
        result["message"] = str(error)
        result["tasks"]["failure"] = 1
        result["elapsedSeconds"] = round(time.monotonic() - account_started, 3)
        log(
            "账号 {} 统计：总任务 1，成功 0，已完成 0，跳过 0，失败 1，耗时 {:.2f}秒".format(
                index, result["elapsedSeconds"]
            )
        )
        return result

    if dry_run:
        stage2 = time.monotonic()
        log("账号 {} / 阶段 2 每日签到（预演）".format(index))
        log("{} DRY_RUN_OK：已预演 DoSignin，未发送请求、无副作用".format(ICONS["skipped"]))
        log("阶段 2 耗时 {:.2f}秒".format(time.monotonic() - stage2))
        result.update(ok=True, status="skipped", message="DRY_RUN_OK")
        result["tasks"]["skipped"] = 1
        result["elapsedSeconds"] = round(time.monotonic() - account_started, 3)
        log(
            "账号 {}（{}）统计：总任务 1，成功 0，已完成 0，跳过 1，失败 0，耗时 {:.2f}秒".format(
                index, result["identity"], result["elapsedSeconds"]
            )
        )
        return result

    stage2 = time.monotonic()
    log("账号 {} / 阶段 2 每日签到".format(index))
    try:
        data = http_post_json(
            SIGNIN_URL,
            build_headers(account["apitoken"]),
            build_payload(userid, location),
            timeout,
        )
        identity = extract_identity(data, userid)
        result["identity"] = mask_account_identity(identity)
        if identity != userid:
            log("账号 {} 脱敏身份：{}".format(index, result["identity"]))
        status, message = interpret_signin(data)
        icon = ICONS.get(status, ICONS["failure"])
        log(
            "{} {}；阶段 2 耗时 {:.2f}秒".format(
                icon, message, time.monotonic() - stage2
            )
        )
        result["message"] = message
        result["status"] = status
        result["ok"] = status in {"success", "alreadyComplete"}
        if status == "success":
            result["tasks"]["success"] = 1
        elif status == "alreadyComplete":
            result["tasks"]["alreadyComplete"] = 1
        else:
            result["tasks"]["failure"] = 1
    except SafeError as error:
        log(
            "{} {}；阶段 2 耗时 {:.2f}秒".format(
                ICONS["failure"], error, time.monotonic() - stage2
            )
        )
        result["message"] = str(error)
        result["tasks"]["failure"] = 1
    except Exception:
        log(
            "{} 未预期错误；阶段 2 耗时 {:.2f}秒".format(
                ICONS["failure"], time.monotonic() - stage2
            )
        )
        result["message"] = "未预期错误"
        result["tasks"]["failure"] = 1

    result["elapsedSeconds"] = round(time.monotonic() - account_started, 3)
    log(
        "账号 {}（{}）统计：总任务 1，成功 {}，已完成 {}，跳过 {}，失败 {}，耗时 {:.2f}秒".format(
            index,
            result["identity"],
            result["tasks"]["success"],
            result["tasks"]["alreadyComplete"],
            result["tasks"]["skipped"],
            result["tasks"]["failure"],
            result["elapsedSeconds"],
        )
    )
    return result


def main() -> int:
    started = time.monotonic()
    started_at = now_text()
    dry_setting = env("GZSX_DRY_RUN", "0").lower()
    dry_run = dry_setting in TRUE_VALUES
    accounts: List[Dict[str, str]] = []
    timeout = float(DEFAULT_TIMEOUT)
    location = location_fields()
    config_error: Optional[str] = None

    log("========== {} ==========".format(TITLE))
    log(
        "开始时间：{}；模式：{}；账号数：待解析".format(
            started_at, "断网预演" if dry_run else "正式运行"
        )
    )

    try:
        if dry_setting not in TRUE_VALUES | FALSE_VALUES | {""}:
            raise SafeError("GZSX_DRY_RUN 配置无效，停止执行")
        timeout = resolve_timeout()
        accounts = load_accounts()
        log(
            "运行模式：{}；账号数：{}；请求超时：{}秒".format(
                "断网预演" if dry_run else "正式运行",
                len(accounts),
                int(timeout) if timeout.is_integer() else timeout,
            )
        )
        if any(location.values()):
            log("已配置可选定位字段（不打印具体坐标内容）")
        else:
            log("定位字段留空（与上游 Server 版默认一致，不伪造坐标）")
    except SafeError as error:
        config_error = str(error)
        log("{} 阶段 0 参数配置：{}".format(ICONS["failure"], config_error))

    results: List[Dict[str, Any]] = []
    if config_error is None:
        _ql_human_log.account_plan(accounts)
        for index, account in enumerate(accounts, 1):
            results.append(
                process_account(
                    index, len(accounts), account, location, timeout, dry_run
                )
            )

    success = sum(1 for item in results if item["status"] == "success")
    already = sum(1 for item in results if item["status"] == "alreadyComplete")
    skipped = sum(1 for item in results if item["status"] == "skipped")
    failure = sum(1 for item in results if item["status"] == "failure")
    passed = sum(1 for item in results if item["ok"])
    if config_error:
        failed_accounts = max(len(accounts), 1)
        exit_code = 1
        final_status = "configuration-error"
    else:
        failed_accounts = len(results) - passed
        exit_code = 1 if failed_accounts > 0 or not accounts else 0
        if dry_run and exit_code == 0:
            final_status = "dry-run"
        elif exit_code == 0:
            final_status = "success"
        elif passed > 0 and failed_accounts > 0:
            final_status = "partial-failure"
        else:
            final_status = "failure"

    body = "账号总数 {}，成功 {}，已完成 {}，跳过 {}，失败 {}；状态 {}".format(
        len(accounts), success, already, skipped, failure, final_status
    )
    if config_error:
        body += "。配置错误：{}".format(config_error)
    if dry_run:
        body += "。断网预演，未进行真实签到"
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification = notify((body + "\n" + _ql_run_footer), dry_run)

    log("----------------------------------------")
    log("任务统计：" + body)
    log(
        "子任务统计：成功 {}，已完成 {}，跳过 {}，失败 {}；通知状态：{}".format(
            success, already, skipped, failure, notification
        )
    )
    finished_at = now_text()
    log(
        "完成时间：{}；总耗时 {:.2f}秒；最终状态：{}；退出码 {}".format(
            finished_at, time.monotonic() - started, final_status, exit_code
        )
    )
    if dry_run and exit_code == 0:
        print("DRY_RUN_OK", flush=True)
    summary = {
        "applicationKey": APPLICATION_KEY,
        "task": TITLE,
        "catalogId": CATALOG_ID,
        "mode": "dry-run" if dry_run else "live",
        "status": final_status,
        "accounts": len(accounts),
        "accountStatistics": {
            "total": len(accounts), "success": success, "alreadyComplete": already,
            "dryRunPassed": passed if dry_run else 0, "failed": failed_accounts,
        },
        "taskStatistics": {
            "total": sum(item["tasks"]["total"] for item in results), "success": success,
            "alreadyComplete": already, "skipped": skipped, "failed": failure,
        },
        "success": success,
        "alreadyComplete": already,
        "skipped": skipped,
        "failure": failure,
        "passedAccounts": passed,
        "failedAccounts": failed_accounts,
        "configurationError": bool(config_error),
        "dryRun": dry_run,
        "notification": notification,
        "startTime": started_at,
        "finishTime": finished_at,
        "elapsedSeconds": round(time.monotonic() - started, 3),
        "exitCode": exit_code,
        "results": [
            {
                "account": item["account"],
                "ok": item["ok"],
                "status": item["status"],
                "identity": item["identity"],
                "elapsedSeconds": item["elapsedSeconds"],
                "tasks": item["tasks"],
            }
            for item in results
        ],
    }
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
