#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 活力伊利
# cron: 32 0 * * *
# -------------------
# @Author: cloudcranes
# @Time: 2024/06/03 16:54
# const $ = new Env("活力伊利")
# 来源: cloudcranes/some_scripts, hlyl.py
# 原提交: f62b50fe0a961ea8a8707682723b080c0a5d1142
# SPDX-License-Identifier: MIT
# Copyright (c) cloudcranes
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
"""活力伊利每日任务（Python 3，仅标准库）。

在本人授权设备登录活力伊利微信小程序，查看发往
https://msmarket.msx.digitalyili.com 的请求头 access-token。
hlylck 每个非空行一个账号，格式 access-token 或 access-token#备注。
仅首个 # 分隔字段；备注保留后续 #，不用于请求、不打印。不可用 & 或 @ 分隔账号。
HLYL_DRY_RUN=1 完全断网预演，使用占位凭据即可，不代表真实业务成功。
默认仅查询、签到、查询积分；HLYL_LOTTERY_ATTEMPTS=1..10 显式开启抽奖，
可能消耗活动次数或积分。HLYL_LOTTERY_ACTIVITY_ID 默认使用上游活动编号，
活动可能已结束，须从本人小程序该活动请求核对，不自动寻找新活动。
上游未声明计划；推荐每天北京时间 08:00，面板时区须自行核对。
QINGLONG_NOTIFY=0 关闭通知；通知失败不改变业务退出码。
断网预演也尝试 Python 通知，但封锁套接字，远程投递不可用时仅记录状态。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = '活力伊利'
_QL_LOG_MODE_VARS = ('HLYL_DRY_RUN', 'QINGLONG_NOTIFY')
_QL_LOG_SCHEMA = (('stages',), ('',), ('accounts',))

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


import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

HOST = "https://msmarket.msx.digitalyili.com"
FALSE = {"0", "false", "no", "off"}
TRUE = {"1", "true", "yes", "on"}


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
    _ql_log_print(f"[{datetime.datetime.now():%H:%M:%S}] {message}", flush=True)


class TaskError(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise TaskError("接口发生重定向，已阻止凭据转发")


class Client:
    def __init__(self, token, dry):
        self.token, self.dry = token, dry
        self.opener = urllib.request.build_opener(NoRedirect())

    def request(self, path, method="GET"):
        if self.dry:
            raise TaskError("断网预演禁止业务请求")
        headers = {
            "Referer": "https://servicewechat.com/wx06af0ef532292cd3/459/page-frame.html",
            "Content-Type": "application/json",
            "access-token": self.token,
        }
        req = urllib.request.Request(HOST + path, headers=headers, method=method,
                                     data=b"{}" if method == "POST" else None)
        try:
            with self.opener.open(req, timeout=30) as response:
                raw = response.read(262145)
                if len(raw) > 262144:
                    raise TaskError("接口响应过大")
                value = json.loads(raw)
        except urllib.error.HTTPError as exc:
            raise TaskError(f"HTTP 状态异常：{exc.code}") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise TaskError("网络连接失败或超时") from None
        except (ValueError, UnicodeError):
            raise TaskError("接口未返回有效 JSON") from None
        if not isinstance(value, dict):
            raise TaskError("接口响应结构异常")
        return value

    def data(self, path):
        value = self.request(path)
        if value.get("status") is not True or "data" not in value:
            raise TaskError("接口未确认业务成功；请核对登录凭据和活动状态")
        return value["data"]


def public_identity(data, token):
    if not isinstance(data, dict):
        return None
    for key in ("nickname", "nickName", "displayName", "username", "userName", "publicUid", "uid"):
        value = data.get(key)
        if isinstance(value, (str, int)) and not isinstance(value, bool):
            text = str(value)
            # username 也可能是手机号；不得把手机号、会话或控制字符带入日志。
            phone_like = key not in ("publicUid", "uid") and re.search(r"\d{11}", text)
            if text and len(text) <= 120 and token not in text and not phone_like and not any(ord(c) < 32 for c in text):
                return text
    return None


def numeric(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def progress(data):
    if not isinstance(data, dict) or not isinstance(data.get("signed"), bool):
        raise TaskError("签到状态字段缺失或格式异常")
    pieces = []
    for key, label in (("signedDays", "已签天数"), ("taskDays", "周任务天数"), ("monthSignDays", "月签天数")):
        if numeric(data.get(key)):
            pieces.append(f"{label}：{data[key]}")
    if pieces:
        log("；".join(pieces))
    return data["signed"]


def run_account(index, line, dry, attempts, activity):
    start = time.monotonic()
    stats = {"success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0}
    token = line.partition("#")[0].strip()
    valid = bool(token) and not any(c.isspace() or ord(c) < 32 for c in token) and "&" not in token
    client = Client(token, dry)
    signed = None
    log(f"账号 {index} 开始")

    def stage(number, title, action):
        began = time.monotonic()
        log(f"账号 {index} 阶段 {number}/5：{title}")
        try:
            if not valid:
                raise TaskError("账号参数格式错误，请按每行一个 Token 或 Token#备注填写")
            if dry:
                result = "skipped"
                log("⏭️ 断网预演：参数已校验，未发送请求、未改变账号状态")
            else:
                result = action() or "success"
                log({"success": "✅ 阶段成功", "alreadyComplete": "☑️ 已完成", "skipped": "⏭️ 已跳过"}[result])
            stats[result] += 1
        except TaskError as exc:
            stats["failed"] += 1
            log(f"❌ {exc}")
        except Exception:
            stats["failed"] += 1
            log("❌ 阶段处理异常（未输出异常内容，以保护凭据）")
        log(f"账号 {index} 阶段 {number} 耗时 {time.monotonic() - began:.2f} 秒")

    def info():
        data = client.data("/gateway/api/auth/account/user/info")
        if not isinstance(data, dict):
            raise TaskError("账号信息结构异常")
        identity = public_identity(data, token)
        log(f"账号身份：{identity}" if identity else "账号信息查询成功；无可安全展示的公开身份")

    def status():
        nonlocal signed
        signed = progress(client.data("/gateway/api/member/sign/status"))
        log("今天已经签到" if signed else "今天未签到")

    def sign():
        if signed is None:
            raise TaskError("签到状态未确认，未执行签到")
        if signed:
            return "alreadyComplete"
        value = client.request("/gateway/api/member/daily/sign", "POST")
        # 上游签到接口 error 使用字符串 null；兼容真正的 JSON null。
        if value.get("status") is False or not (value.get("status") is True or ("error" in value and value["error"] in (None, "null"))):
            raise TaskError("签到接口未确认业务成功")
        if not progress(client.data("/gateway/api/member/sign/status")):
            raise TaskError("签到后复查仍未签到")
        log("签到成功（已复查签到状态）")
        data = value.get("data")
        reward = data.get("dailySign") if isinstance(data, dict) else None
        rewards = reward if isinstance(reward, list) else [reward]
        for item in rewards:
            if isinstance(item, dict):
                for key, label in (("bonusPoint", "获得积分"), ("bonusGrowth", "成长积分")):
                    if numeric(item.get(key)):
                        log(f"{label}：{item[key]}")

    def lottery():
        if not attempts:
            log("抽奖默认关闭；需显式设置 HLYL_LOTTERY_ATTEMPTS")
            return "skipped"
        for turn in range(attempts):
            data = client.data("/gateway/api/upgrade/lottery/luckDraw?activityId=" + activity)
            if not isinstance(data, dict) or not isinstance(data.get("name"), str) or not data["name"].strip():
                raise TaskError("抽奖响应缺少奖品字段，停止后续抽奖")
            # 仅展示已验证的奖品名称，拒绝潜在凭据及手机号。
            prize = data["name"]
            if token in prize or re.search(r"\d{11}", prize) or len(prize) > 120 or any(ord(c) < 32 for c in prize):
                log(f"抽奖 {turn + 1}/{attempts} 成功；奖品名称因敏感信息规则未显示")
            else:
                log(f"抽奖 {turn + 1}/{attempts} 成功，获得：{prize}")

    def points():
        data = client.data("/gateway/api/member/point")
        if numeric(data):
            log(f"积分：{data}")
            return
        if isinstance(data, dict):
            for key in ("point", "points", "totalPoint", "availablePoint", "balance"):
                if numeric(data.get(key)):
                    log(f"积分：{data[key]}")
                    return
        raise TaskError("积分响应缺少可确认的数值字段")

    for number, title, action in ((1, "查询账号信息", info), (2, "查询签到进度", status),
                                  (3, "每日签到及复查", sign), (4, "活动抽奖", lottery), (5, "查询积分", points)):
        stage(number, title, action)
    elapsed = round(time.monotonic() - start, 2)
    log(f"账号 {index} 统计：总任务 5，成功 {stats['success']}，已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，失败 {stats['failed']}，耗时 {elapsed} 秒")
    return {"account": index, "ok": not stats["failed"], "stages": stats, "seconds": elapsed}


def notification(title, body, dry):
    if os.getenv("QINGLONG_NOTIFY", "1").strip().lower() in FALSE:
        return "已按 QINGLONG_NOTIFY 关闭"
    # 隔离通知输出，防止通知组件打印配置、密钥或响应；设置总体超时。
    worker = r'''
import contextlib, importlib.util, io, json, os, pathlib, socket, sys
title, body, dry = json.loads(sys.stdin.read())
if dry:
    def deny(*args, **kwargs):
        raise OSError("dry-run forbids networking")
    socket.socket = deny
    socket.create_connection = deny
    socket.getaddrinfo = deny
    socket.gethostbyname = deny
    socket.gethostbyname_ex = deny
paths = []
if os.getenv("QINGLONG_NOTIFY_DIR"):
    paths.append(pathlib.Path(os.environ["QINGLONG_NOTIFY_DIR"]) / "notify.py")
paths.extend([pathlib.Path("/ql/data/scripts/notify.py"), pathlib.Path("/ql/scripts/notify.py")])
try:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        module = None
        try:
            import notify
            module = notify
        except ImportError:
            pass
        if module is None:
            for path in paths:
                if path.is_file():
                    spec = importlib.util.spec_from_file_location("qinglong_notify", path)
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    break
        if module is None or not callable(getattr(module, "send", None)):
            sys.exit(3)
        module.send(title, body)
except BaseException as exc:
    if isinstance(exc, SystemExit):
        raise
    sys.exit(2)
'''
    try:
        result = subprocess.run([sys.executable, "-c", worker], input=json.dumps([title, body, dry]),
                                text=True, capture_output=True, timeout=20)
        if result.returncode == 0:
            return "Python 通知函数已调用（不代表远端确认送达）"
        if dry:
            return "断网预演：通知不可用或远程投递被禁止"
        paths = []
        if os.getenv("QINGLONG_NOTIFY_DIR"):
            paths.append(Path(os.environ["QINGLONG_NOTIFY_DIR"]) / "sendNotify.js")
        paths.extend([Path("/ql/data/scripts/sendNotify.js"), Path("/ql/scripts/sendNotify.js")])
        for path in paths:
            if path.is_file():
                js = "const fs=require('fs');const [p,t,b]=JSON.parse(fs.readFileSync(0,'utf8'));Promise.resolve(require(p).sendNotify(t,b)).catch(()=>process.exit(2));"
                r = subprocess.run(["node", "-e", js], input=json.dumps([str(path.resolve()), title, body]),
                                   text=True, capture_output=True, timeout=20)
                if r.returncode == 0:
                    return "JavaScript 通知函数已调用（不代表远端确认送达）"
        return "通知不可用或失败；业务退出码保持不变"
    except Exception:
        return "通知失败或超时；业务退出码保持不变"


def main():
    started = time.monotonic()
    dry = os.getenv("HLYL_DRY_RUN", "0").strip().lower() in TRUE
    lines = [line.strip() for line in os.getenv("hlylck", "").splitlines() if line.strip()]
    log("========== 活力伊利 ==========")
    log(f"🚀 开始时间：{datetime.datetime.now().astimezone():%Y-%m-%d %H:%M:%S %z}")
    log(f"运行模式：{'断网预演' if dry else '正式运行'}；账号总数：{len(lines)}")
    results = []
    configuration_error = False
    try:
        attempts = int(os.getenv("HLYL_LOTTERY_ATTEMPTS", "0"))
        if not 0 <= attempts <= 10:
            raise ValueError
        activity = os.getenv("HLYL_LOTTERY_ACTIVITY_ID", "1796131190130262018").strip()
        if not re.fullmatch(r"[0-9]{1,30}", activity):
            raise ValueError
        if not lines:
            raise ValueError
    except ValueError:
        configuration_error = True
        log("❌ 配置错误：hlylck 不能为空；抽奖次数须为 0..10；活动编号须为数字")
    if not configuration_error:
        _ql_human_log.account_plan(lines)
        for index, line in enumerate(lines, 1):
            results.append(run_account(index, line, dry, attempts, activity))
    good = sum(r["ok"] for r in results)
    bad = len(lines) - good
    exit_code = 1 if configuration_error or bad else 0
    state = "configuration-error" if configuration_error else ("partial-failure" if bad and good else "failure" if bad else "dry-run" if dry else "success")
    totals = {key: sum(r["stages"][key] for r in results) for key in ("success", "alreadyComplete", "skipped", "failed")}
    body = f"模式：{'断网预演（非真实业务成功）' if dry else '正式运行'}；账号总数 {len(lines)}，{'预演通过' if dry else '成功'} {good}，失败 {bad}；状态 {state}；子任务统计 {json.dumps(totals, ensure_ascii=False)}"
    log("----------------------------------------")
    log(body)
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    delivery = notification("活力伊利", (body + "\n" + _ql_run_footer), dry)
    log(f"通知状态：{delivery}")
    elapsed = round(time.monotonic() - started, 2)
    log(f"总耗时：{elapsed} 秒；完成时间：{datetime.datetime.now().astimezone():%Y-%m-%d %H:%M:%S %z}")
    log(f"最终状态：{state}")
    if exit_code == 0:
        log("DRY_RUN_OK：断网预演完成" if dry else "活力伊利任务成功：所有账号业务已核验")
    summary = {"applicationKey": "hlyl", "mode": "dry-run" if dry else "live", "status": state,
               "accounts": len(lines), "successfulAccounts": good if not dry else 0,
               "dryRunAccounts": good if dry else 0, "failedAccounts": bad,
               "configurationError": configuration_error, "stages": totals,
               "results": results, "seconds": elapsed, "notification": delivery, "exitCode": exit_code}
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
