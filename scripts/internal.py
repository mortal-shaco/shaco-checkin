#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 智慧树共享课每日习惯分
# cron: 20 7 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 课程权限核验,本人视频目录,真实学习进度,学习习惯分官方入口
"""读取本人授权共享课的目录和已记录学习进度。

只使用本人通过智慧树正常登录取得的会话。每日学习及习惯分在知到办理。

来源：eplayn/zhihuishu-toolkit，internal/_共享课_每日习惯分.py。

MIT License

Copyright (c) 2026 eplayn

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

_QL_LOG_TITLE = '智慧树共享课每日习惯分'
_QL_LOG_MODE_VARS = ('ZHS_HABIT_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('accounts', ''), ())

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


import base64
from datetime import datetime, timezone
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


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


TITLE = "智慧树共享课每日习惯分"
CATALOG = "887bba5f8efd3762"
ORIGIN = "https://studyservice-api.zhihuishu.com"
LEARNING_PAGE = "https://studyvideoh5.zhihuishu.com"
COURSE = "/gateway/t/v1/learning/queryCourse"
VIDEOS = "/gateway/t/v1/learning/videolist"
STATES = "/gateway/t/v1/learning/queryStuyInfo"
READ_FIELDS = {
    COURSE: {"recruitAndCourseId"},
    VIDEOS: {"recruitAndCourseId"},
    STATES: {"lessonIds", "lessonVideoIds", "recruitId"},
}
TRUE = {"1", "true", "yes", "on"}
FALSE = {"", "0", "false", "no", "off"}
RISK_CODES = {-12, -10, 401, 403, 412, 418, 423, 429, 503}
RISK_CODE_TEXT = {str(value) for value in RISK_CODES}
RISK_FIELDS = ("needCaptcha", "captchaRequired", "needVerify", "needLogin", "rateLimited")
RISK_MESSAGE = re.compile(
    r"验证码|人机验证|滑块|访问限制|多开播放|同时播放多个|请.{0,4}验证|未登录|登录失效|重新登录|风控|限流|"
    r"(?:请求|访问|操作)(?:过于|太)?频繁|captcha|challenge|verification[ _-]+required|rate[ _-]?limit|"
    r"too many requests|not logged in|login required|session[ _-]+expired",
    re.IGNORECASE,
)
LEGACY_WRITE_OPTIONS = ("ZHS_HABIT_CHUNK", "ZHS_HABIT_SPEED", "ZHS_HABIT_FORCE", "ZHS_HABIT_STATE_FILE")
CREDENTIALS = {"ZHS_HABIT_ACCOUNTS", "ZHS_HABIT_COOKIE", "ZHS_HABIT_RAC", "ZHS_HABIT_REMARK"}
STAT_NAMES = ("total", "success", "alreadyComplete", "skipped", "failed")
ICONS = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️", "failed": "❌"}
STAGES = ("账号与课程参数", "课程授权核验", "课程视频目录", "官方学习进度", "学习习惯分")


class TaskError(Exception):
    """One explainable, redacted task failure."""


class ServiceStop(TaskError):
    """The service requires the account owner to act before any further calls."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, status, message, headers, url):
        raise ServiceStop("接口要求跳转，请在智慧树官方页面重新登录或核对验证")


def note(message):
    _ql_log_print(f"[{datetime.now().astimezone().strftime('%H:%M:%S')}] {message}", flush=True)


def timestamp():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def cookie_parts(raw):
    if len(raw) > 32768 or any(not 32 <= ord(char) < 127 for char in raw):
        raise TaskError("Cookie 格式无效，请复制本人同源完整请求头")
    items = []
    for field in raw.rstrip(";").split(";"):
        name, sep, value = field.partition("=")
        name, value = name.strip(), value.strip()
        if not sep or not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]{1,100}", name):
            raise TaskError("Cookie 字段格式无效，请复制本人同源完整请求头")
        items.append((name, value))
    fields = dict(items)
    if not fields.get("jt-cas") or not fields.get("CASLOGC"):
        raise TaskError("Cookie 缺少 jt-cas 或 CASLOGC，请在智慧树正常登录")
    return items, fields


def verified_session_label(caslogc):
    try:
        data = json.loads(urllib.parse.unquote(caslogc))
    except (ValueError, RecursionError):
        return ""
    uuid = data.get("uuid") if isinstance(data, dict) else None
    if not isinstance(uuid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", uuid):
        return ""
    return hashlib.sha256(uuid.encode()).hexdigest()


def prepare_options(env):
    dry = env.get("ZHS_HABIT_DRY_RUN", "").strip().lower()
    if dry not in TRUE | FALSE:
        raise TaskError("ZHS_HABIT_DRY_RUN 须为布尔值")
    try:
        timeout = float(env.get("ZHS_HABIT_TIMEOUT", "").strip() or "25")
    except ValueError:
        raise TaskError("ZHS_HABIT_TIMEOUT 须为 5 到 120 秒") from None
    if not 5 <= timeout <= 120:
        raise TaskError("ZHS_HABIT_TIMEOUT 须为 5 到 120 秒")
    learning_minutes = None
    if custom := env.get("ZHS_HABIT_MINUTES", "").strip():
        try:
            value = float(custom)
        except ValueError:
            value = 0
        if 1 <= value <= 180:
            learning_minutes = value
    return dry in TRUE, timeout, learning_minutes, any(env.get(key, "").strip() for key in LEGACY_WRITE_OPTIONS)


def load_accounts(env):
    deployed = env.get("ZHS_HABIT_ACCOUNTS", "")
    if deployed.strip():
        accounts = []
        for index, line in enumerate(deployed.splitlines(), 1):
            row = line.strip()
            if not row or row.startswith("#"):
                continue
            fields = [part.strip() for part in row.split("|")]
            if len(fields) == 2:
                cookie, rac = fields
                accounts.append(("", cookie, rac))
            elif len(fields) >= 3:
                accounts.append((fields[0], "|".join(fields[1:-1]), fields[-1]))
            else:
                raise TaskError(f"ZHS_HABIT_ACCOUNTS 第 {index} 行需要 Cookie|recruitAndCourseId")
    else:
        cookie = env.get("ZHS_HABIT_COOKIE", "").strip()
        rac = env.get("ZHS_HABIT_RAC", "").strip()
        accounts = [(env.get("ZHS_HABIT_REMARK", ""), cookie, rac)] if cookie or rac else []
    if not accounts:
        raise TaskError("请设置 ZHS_HABIT_ACCOUNTS 或旧 ZHS_HABIT_COOKIE 与 ZHS_HABIT_RAC")
    return accounts


def prepare_account(account):
    remark, raw, rac = account
    if not raw or not rac or len(rac) > 2048 or not re.fullmatch(r"[!-~]+", rac) or rac.startswith("<") and rac.endswith(">"):
        raise TaskError("课程参数格式无效，请填写本人学习页真实 recruitAndCourseId")
    items, fields = cookie_parts(raw)
    normalized = "; ".join(name + "=" + value for name, value in items)
    canonical = json.dumps(sorted(items, key=lambda item: item[0]))
    fingerprint = hashlib.sha256(canonical.encode()).hexdigest()
    label = remark.strip()
    masked = label[0] + "***" if label and len(label) > 1 and label[0].isalpha() and not any(
        label in value or value in label for value in fields.values() if value
    ) else ""
    return normalized, rac, fingerprint, verified_session_label(fields["CASLOGC"]), masked


def encode_request(fields, stamp):
    try:
        from Crypto.Cipher import AES
    except ImportError:
        raise TaskError("只读请求需要现有 pycryptodome 依赖") from None
    packed = json.dumps({**fields, "dateFormate": stamp}, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    length = AES.block_size - len(packed) % AES.block_size
    padded = packed + bytes([length]) * length
    encrypted = AES.new(b"azp53h0kft7qi78q", AES.MODE_CBC, b"1g3qqdh4jvbskb9x").encrypt(padded)
    return urllib.parse.urlencode({"secretStr": base64.b64encode(encrypted).decode("ascii"),
                                   "dateFormate": str(stamp)}).encode("ascii")


def risk_indicated(part):
    if not isinstance(part, dict):
        return False
    codes = [part.get(key) for key in ("code", "status")]
    return (any(str(code) in RISK_CODE_TEXT for code in codes)
            or any(part.get(key) in (True, 1, "1", "true") for key in RISK_FIELDS)
            or any(isinstance(part.get(key), str) and RISK_MESSAGE.search(part[key][:512])
                   for key in ("message", "msg", "error", "errmsg")))


def parse_reply(raw):
    trimmed = raw.lstrip()
    if trimmed.startswith(b"<"):
        raise ServiceStop("服务返回登录或人工验证页面，请在智慧树官网处理")
    try:
        result = json.loads(trimmed)
    except (ValueError, RecursionError):
        raise TaskError("智慧树没有返回可核验的 JSON 回执") from None
    if not isinstance(result, dict):
        raise TaskError("智慧树业务回执格式无效")
    data = result.get("data")
    if risk_indicated(result) or risk_indicated(data):
        raise ServiceStop("智慧树要求验证或已限制访问，请在知到或智慧树官网处理")
    if type(result.get("code")) is not int or result["code"] != 0:
        if result.get("code") == -9:
            raise TaskError("官方提示课程学习时间已结束，请在知到查看课程")
        raise TaskError("智慧树没有确认该项读取权限或成功状态")
    return data


def request(course_cookie, route, params, timeout, *, opener=None):
    if route not in READ_FIELDS or set(params) != READ_FIELDS[route]:
        raise TaskError("只允许已核验的智慧树课程读取接口和参数")
    form = encode_request(params, int(time.time()) * 1000)
    req = urllib.request.Request(ORIGIN + route, data=form, method="POST", headers={
        "Accept": "application/json",
        "Content-Type": "application/x-www-form-urlencoded",
        "Cookie": course_cookie,
        "Origin": LEARNING_PAGE,
        "Referer": LEARNING_PAGE + "/",
        "User-Agent": "Mozilla/5.0 (Qinglong; Zhihuishu progress reader)",
    })
    client = opener if opener is not None else urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with client.open(req, timeout=timeout) as response:
            status = response.status
            if status in RISK_CODES or 300 <= status < 400:
                raise ServiceStop(f"智慧树返回 HTTP {status}，请在官网核对登录和访问状态")
            if status != 200:
                raise TaskError(f"智慧树返回 HTTP {status}，未确认读取")
            content = response.read(2_097_153)
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
        if status in RISK_CODES or 300 <= status < 400:
            raise ServiceStop(f"智慧树返回 HTTP {status}，请在官网核对登录和访问状态") from None
        raise TaskError(f"智慧树返回 HTTP {status}，未确认读取") from None
    except (OSError, urllib.error.URLError):
        raise TaskError("智慧树读取请求无结果，请核对网络或在官网查看") from None
    if len(content) > 2_097_152:
        raise TaskError("智慧树响应超过可读取范围")
    return parse_reply(content)


def identifier(value):
    if type(value) is int and 0 < value < 10 ** 24:
        return str(value)
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,24}", value) and int(value) > 0:
        return str(int(value))
    return ""


def inspect_course(result):
    if not isinstance(result, dict):
        raise TaskError("官方回执无法确认本人课程权限")
    info = result.get("courseInfo")
    recruit = identifier(result.get("recruitId"))
    course = identifier(info.get("courseId")) if isinstance(info, dict) else ""
    if not recruit or not course:
        raise TaskError("官方回执缺失可核验的课程身份")
    return recruit, course, result.get("hasHabbitScore"), result["recruitId"]


def inspect_videos(result, recruit, course):
    if not isinstance(result, dict) or not isinstance(result.get("videoChapterDtos"), list):
        raise TaskError("官方课程视频目录回执格式无效")
    if ("recruitId" in result and identifier(result["recruitId"]) != recruit
            or "courseId" in result and identifier(result["courseId"]) != course):
        raise TaskError("官方视频目录返回不同课程，已跳过读取")
    chapter_count = len(result["videoChapterDtos"])
    lessons, small_lessons, videos = {}, {}, {}
    for chapter in result["videoChapterDtos"]:
        rows = chapter.get("videoLessons") if isinstance(chapter, dict) else None
        if not isinstance(rows, list):
            raise TaskError("官方目录缺失可核验的章节列表")
        for lesson in rows:
            key = identifier(lesson.get("id")) if isinstance(lesson, dict) else ""
            if not key:
                raise TaskError("官方目录缺失可核验的课节编号")
            lessons[key] = lesson["id"]
            items = lesson.get("videoSmallLessons")
            if items not in (None, []) and not isinstance(items, list):
                raise TaskError("官方目录的小节视频字段无效")
            if items:
                for item in items:
                    sub = identifier(item.get("id")) if isinstance(item, dict) else ""
                    video = identifier(item.get("videoId")) if isinstance(item, dict) else ""
                    if sub and video:
                        small_lessons[sub] = item["id"]
                        videos[("lv", sub)] = True
            elif identifier(lesson.get("videoId")):
                videos[("lesson", key)] = True
    return chapter_count, list(lessons.values()), list(small_lessons.values()), tuple(videos)


def read_progress(result, videos, recruit, course):
    if not isinstance(result, dict):
        raise TaskError("官方学习进度回执格式无效")
    if ("recruitId" in result and identifier(result["recruitId"]) != recruit
            or "courseId" in result and identifier(result["courseId"]) != course):
        raise TaskError("官方学习进度回执与本人所选课程不一致")
    for key in ("lesson", "lv"):
        if key in result and not isinstance(result[key], dict):
            raise TaskError("官方学习进度字段格式无效")
    counts = {"completed": 0, "incomplete": 0, "unknown": 0, "recordedSeconds": 0, "timedVideos": 0}
    for section, identity in videos:
        item = result.get(section, {}).get(identity)
        state = item.get("watchState") if isinstance(item, dict) else None
        if type(state) is int and state == 1 or state == "1":
            counts["completed"] += 1
        elif type(state) is int and state == 0 or state == "0":
            counts["incomplete"] += 1
        else:
            counts["unknown"] += 1
        seconds = item.get("studyTotalTime") if isinstance(item, dict) else None
        if isinstance(seconds, str) and re.fullmatch(r"[0-9]{1,12}", seconds):
            seconds = int(seconds)
        if type(seconds) is int and 0 <= seconds < 10 ** 12:
            counts["recordedSeconds"] += seconds
            counts["timedVideos"] += 1
    return counts


def account_result(index):
    return {"account": index, "status": "", "stages": [],
            "tasks": dict.fromkeys(STAT_NAMES, 0), "stopped": False}


def stage(result, title, action=None, *, skip=""):
    start = time.monotonic()
    index = result["account"]
    note(f"⏳ 账号 {index} · 阶段 {title}开始")
    status, detail, value = "skipped", skip, None
    if result["stopped"]:
        detail = "已按官方验证或访问限制停止"
    elif not skip:
        try:
            status, detail, value = action()
        except TaskError as error:
            result["stopped"] = isinstance(error, ServiceStop)
            status, detail = "failed", str(error)
        except Exception:
            status, detail = "failed", "读取或处理回执失败，详情已脱敏"
    elapsed = round(time.monotonic() - start, 3)
    result["tasks"]["total"] += 1
    result["tasks"][status] += 1
    result["stages"].append({"stage": title, "status": status, "detail": detail, "elapsedSeconds": elapsed})
    note(f"{ICONS[status]} 账号 {index} · 阶段 {title} · {detail} · {elapsed:.3f} 秒")
    return status, value


def read_account(raw, index, config, sessions, verified, reader):
    dry, timeout, goal, legacy_options = config
    result = account_result(index)
    note(f"👤 账号 {index} · 本人授权共享课会话")
    status, prepared = stage(result, STAGES[0],
                             lambda: ("success", "本地 Cookie 和课程参数格式有效", prepare_account(raw)))
    if status == "failed":
        for name in STAGES[1:]:
            stage(result, name, skip="请先核对账号和课程参数")
        result["status"] = "failed"
        return result
    cookie, rac, fingerprint, identity, label = prepared
    if label:
        note(f"👤 账号 {index} · 备注 {label}")
    profile = (fingerprint, rac)
    if profile in sessions:
        for name in STAGES[1:]:
            stage(result, name, skip="重复账号会话与课程已在前序配置")
        result["status"] = "skipped"
        return result
    sessions.add(profile)
    if dry:
        for name in STAGES[1:]:
            stage(result, name, skip="断网预演，未发送智慧树请求")
        result["status"] = "dry-run"
        return result

    def read(name, fields):
        return reader(cookie, name, fields, timeout)

    def course_step():
        recruit, course, habit, raw_recruit = inspect_course(read(COURSE, {"recruitAndCourseId": rac}))
        marker = (identity, recruit, course)
        if identity and marker in verified:
            return "skipped", "官方课程已核验，与前序配置的本人会话和课程重复", None
        if identity:
            verified.add(marker)
        return "success", "官方回执确认本人课程及访问权限", (recruit, course, habit, raw_recruit)

    auth_status, course = stage(result, STAGES[1], course_step)
    if auth_status != "success":
        for name in STAGES[2:]:
            stage(result, name, skip="课程授权未确认或已由前序配置处理")
        result["status"] = "skipped" if auth_status == "skipped" else "failed"
        return result
    recruit, course_id, habit, raw_recruit = course

    def directory_step():
        data = read(VIDEOS, {"recruitAndCourseId": rac})
        chapters, lessons, small_lessons, videos = inspect_videos(data, recruit, course_id)
        return "success", f"官方目录返回 {chapters} 章和 {len(videos)} 个可核验视频", (lessons, small_lessons, videos)

    directory_status, directory = stage(result, STAGES[2], directory_step)

    def progress_step():
        lessons, smalls, videos = directory
        if not videos:
            return "skipped", "官方目录暂无可核验视频", None
        response = read(STATES, {"lessonIds": lessons, "lessonVideoIds": smalls, "recruitId": raw_recruit})
        counts = read_progress(response, videos, recruit, course_id)
        completed, incomplete, unknown = counts["completed"], counts["incomplete"], counts["unknown"]
        duration = (f"；官方记录 {counts['timedVideos']} 项视频历次累计 {counts['recordedSeconds']} 秒"
                    if counts["timedVideos"] else "")
        if not completed and not incomplete:
            return "skipped", f"{unknown} 项未返回明确完成状态，请到知到查看实际进度{duration}", counts
        status = "alreadyComplete" if completed == len(videos) else "success"
        return status, f"已确认完成 {completed} 项，未完成 {incomplete} 项，状态未核验 {unknown} 项{duration}", counts

    _, progress = stage(result, STAGES[3], progress_step,
                        skip="没有对应官方视频目录" if directory_status != "success" else "")
    if progress is not None:
        result["progress"] = progress

    def habit_menu():
        available = habit is True or habit in (1, "1", "true")
        flag = "课程显示学习习惯功能" if available else "请以课程成绩分析显示的内容为准"
        menu = f"{flag}。在知到「学习 → 最近学习 → 成绩分析 → 学习习惯」查看实际计分和完成状况；请在官方课程中学习。"
        if goal is not None:
            menu += f" 个人学习提醒 {goal:g} 分钟。"
        if legacy_options:
            menu += " 已识别旧参数，活动与记录均在官方课程办理。"
        return "skipped", menu, None

    stage(result, STAGES[4], habit_menu)
    result["status"] = "failed" if result["tasks"]["failed"] else "success"
    return result


def notify_enabled(env):
    switch = env.get("QINGLONG_NOTIFY", "").strip().lower()
    if switch in TRUE:
        return True
    if switch in FALSE - {""}:
        return False
    selection = env.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return False
    names = (CATALOG, "internal", "internal.py", "scripts/internal.py", TITLE,
             "zhihuishu_habit_daily.py", "scripts/zhihuishu_habit_daily.py", "zhihuishu-habit-daily")
    return any(fnmatch.fnmatchcase(name.casefold(), selector.casefold())
               for selector in re.split(r"[,;\s]+", selection) if selector for name in names)


def send_notification(title, body, dry_run, env):
    if not notify_enabled(env):
        return "disabled"
    if dry_run:
        return "dry-run"
    local = env.get("QINGLONG_NOTIFY_DIR", "").strip()
    folders = ([Path(local)] if local else []) + [Path("/ql/data/scripts"), Path("/ql/scripts")]
    child_env = {name: value for name, value in env.items() if name not in CREDENTIALS}
    content = json.dumps({"title": title, "body": body}, ensure_ascii=False)
    python_runner = """
import importlib.util
import json
import sys
sys.path.insert(0, sys.argv[2])
path = sys.argv[1]
if path:
    spec = importlib.util.spec_from_file_location('qinglong_notify', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
else:
    import notify as module
payload = json.load(sys.stdin)
if module.send(payload['title'], payload['body']) is False:
    sys.exit(1)
"""
    paths = ["", *(str(folder / "notify.py") for folder in folders if (folder / "notify.py").is_file())]
    for path in dict.fromkeys(paths):
        command = [sys.executable, "-c", python_runner, path, str(Path(__file__).resolve().parent)]
        if deliver(command, content, child_env):
            return "sent"

    node = shutil.which("node", path=env.get("PATH"))
    if node:
        js_runner = (
            "const a=JSON.parse(require('fs').readFileSync(0,'utf8'));"
            "Promise.resolve(require(process.argv[1]).sendNotify(a.title,a.body))"
            ".then(r=>{if(r===false)process.exitCode=1}).catch(()=>process.exitCode=1);"
        )
        where = tuple(dict.fromkeys(folder / "sendNotify.js" for folder in folders))
        for path in where:
            if path.is_file() and deliver([node, "-e", js_runner, str(path)], content, child_env):
                return "sent"
    return "unavailable"


def deliver(command, content, env):
    try:
        proc = subprocess.run(command, input=content, env=env, text=True,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, check=False)
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def main(env=None, reader=None, footer_source=None, notifier=None):
    env = os.environ if env is None else env
    reader = request if reader is None else reader
    footer_source = random_text if footer_source is None else footer_source
    notifier = send_notification if notifier is None else notifier
    started = time.monotonic()
    started_at = timestamp()
    dry = env.get("ZHS_HABIT_DRY_RUN", "").strip().lower() in TRUE
    note(f"🚀 {TITLE} · 开始时间 {started_at} · {'断网预演' if dry else '实跑只读'}")
    results, sessions, verified = [], set(), set()
    service_stopped, config_error = False, ""
    try:
        config = prepare_options(env)
        accounts = load_accounts(env)
        note(f"🧭 共 {len(accounts)} 条账号及课程配置")
        _ql_human_log.account_plan(accounts)
        for index, raw in enumerate(accounts, 1):
            began = time.monotonic()
            if service_stopped:
                result = account_result(index)
                stage(result, STAGES[0], skip="前序账号遭遇官方验证或限流")
                result["status"] = "skipped"
            else:
                result = read_account(raw, index, config, sessions, verified, reader)
                service_stopped = service_stopped or result["stopped"]
            result["elapsedSeconds"] = round(time.monotonic() - began, 3)
            results.append(result)
            tasks = result["tasks"]
            note(f"📋 账号 {index} · 总任务 {tasks['total']} · 成功 {tasks['success']} · "
                 f"已完成 {tasks['alreadyComplete']} · 跳过 {tasks['skipped']} · 失败 {tasks['failed']} · "
                 f"{result['elapsedSeconds']:.3f} 秒")
    except TaskError as error:
        config_error = str(error)
        note(f"❌ 配置错误 · {config_error}")
    tasks = {key: sum(result["tasks"][key] for result in results) for key in STAT_NAMES}
    counts = {"total": len(results), "success": 0, "failed": 0, "skipped": 0, "dryRun": 0}
    for result in results:
        counts["dryRun" if result["status"] == "dry-run" else result["status"]] += 1
    status, exit_code = "success", 0
    if config_error:
        status, exit_code = "configuration-error", 2
    elif counts["failed"]:
        status, exit_code = ("partial-failure" if counts["success"] else "failure"), 1
    elif dry:
        status = "dry-run"
    lines = [
        f"账号 {counts['total']} · 成功 {counts['success']} · 失败 {counts['failed']} · "
        f"跳过 {counts['skipped']} · 预演 {counts['dryRun']}",
        f"任务 {tasks['total']} · 成功 {tasks['success']} · 已完成 {tasks['alreadyComplete']} · "
        f"跳过 {tasks['skipped']} · 失败 {tasks['failed']}",
        f"状态 {status}",
    ]
    detail = [config_error] if config_error else []
    for result in results:
        detail.extend(f"{ICONS[step['status']]} 账号 {result['account']} · {step['stage']} · {step['detail']} · "
                      f"{step['elapsedSeconds']:.3f} 秒" for step in result["stages"])
    text, _ = footer_source(dry_run=dry or service_stopped or bool(config_error), timeout=3)
    notice_started = time.monotonic()
    note("⏳ 通知汇总开始")
    try:
        notification = notifier(TITLE, "\n".join([*lines, *detail, text]), dry, env)
    except Exception:
        notification = "failed"
    note(f"📨 通知 {notification} · {time.monotonic() - notice_started:.3f} 秒")
    note("📊 " + lines[0])
    note("📊 " + lines[1])
    ended_at = timestamp()
    elapsed = round(time.monotonic() - started, 3)
    note(f"🏁 完成时间 {ended_at} · 耗时 {elapsed:.3f} 秒 · 最终状态 {status}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps({
        "status": status, "mode": "dry-run" if dry else "live",
        "accounts": counts, "tasks": tasks, "results": results, "notification": notification,
        "elapsedSeconds": elapsed, "startedAt": started_at, "finishedAt": ended_at, "exitCode": exit_code,
    }, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(text, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
