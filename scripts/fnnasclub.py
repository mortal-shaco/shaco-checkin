#!/usr/bin/env python3
# name: 飞牛Nas论坛签到
# cron: 49 1 * * *
# publish-path: scripts/fnnasclub.py
# SPDX-License-Identifier: MIT
"""独立维护版本，来源 Sitoi/dailycheckin dailycheckin/fnnasclub/main.py。
上游提交：135cc236e59ac4f14bcddc44acb3cbb3ed6010b5；许可：MIT。
FNNASCLUB_COOKIE：登录 https://club.fnnas.com 后，从浏览器开发者工具的
网络面板复制该站已登录请求的 Cookie 请求头值。每个账号独占一行，保留分号。
FNNASCLUB_DRY_RUN=1 完全断网预演。签到会改变论坛签到记录及相关奖励。
兼容 DAILY_ACCOUNTS 的 FNNASCLUB|Cookie 和 FNNASCLUB|{"cookie":"Cookie"}。
DAILY_DRY_RUN=1 只预演迁移账号；FNNASCLUB_DRY_RUN=1 预演全部账号。
青龙保留专用任务 01:49。若需沿用旧聚合的 09:41，修改该专用任务。
旧 01:54 的 FN_NAS_COOKIE、FN_NAS_DRY_RUN 可迁移，同一账号仅保留一条定时。

MIT License
Copyright (c) 2021 Sitoi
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

_QL_LOG_TITLE = '飞牛Nas论坛签到'
_QL_LOG_MODE_VARS = ('FNNASCLUB_DRY_RUN',)
_QL_LOG_SCHEMA = (('statistics',), ('',), ('accounts',))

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


import contextlib
import datetime
import fnmatch
import html
import json
import os
import re
import sys
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from pathlib import Path
from dataclasses import dataclass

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

TITLE = "飞牛Nas论坛签到"
BASE = "https://club.fnnas.com/"
PAGE = BASE + "plugin.php?id=zqlj_sign"
PROFILE_PAGE = BASE + "home.php?mod=space&uid={uid}&do=profile&from=space"
UID_PATTERN = r"[1-9][0-9]{0,15}"
DISABLED = {"0", "false", "no", "off"}
ENABLED = {"1", "true", "yes", "on"}
AUTH_COOKIE_FIELDS = ("pvRK_2132_auth", "pvRK_2132_saltkey")
RESTRICTION = re.compile(
    r"验证码|人机验证|安全验证|访问受限|频率限制|请求过于频繁|您尚未登录|您还未登录|您需要先登录|"
    r"请(?:先|重新)登录|登录后才能打卡|captcha|risk.control|too many requests|login required",
    re.I,
)
ALREADY_TEXT = {"今日已打卡", "今日已签到", "今天已经打过卡了，请勿重复操作！"}
SIGN_SUCCESS_TEXT = {"恭喜您，打卡成功！", "打卡成功", "打卡成功！"}
SIGN_NEGATIVE_TEXT = re.compile(r"打卡失败|签到失败|不能打卡|未打卡成功|操作失败")
PROFILE_FIELDS = ("积分", "牛值", "飞牛币", "登录天数")


class TaskError(Exception):
    pass


class AccessRestricted(TaskError):
    pass


@dataclass
class Account:
    cookie: str
    source: str
    dry: bool
    extra_stats: bool = False
    error: str = ""


def log(message):
    _ql_log_print(f"[{datetime.datetime.now():%H:%M:%S}] {message}", flush=True)


def plain(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", "", value)).split())


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.anchors = []
        self.active = None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.active = [dict(attrs).get("href", ""), ""]

    def handle_data(self, data):
        if self.active is not None:
            self.active[1] += data

    def handle_endtag(self, tag):
        if tag == "a" and self.active is not None:
            self.anchors.append(self.active)
            self.active = None


class VisibleText(HTMLParser):
    def __init__(self, page):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = None
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        if self.hidden is None and tag in {"head", "script", "style", "template"}:
            self.hidden = tag
        elif self.hidden is None and tag in {"li", "br", "p", "div", "dt", "dd", "tr", "td"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag == self.hidden:
            self.hidden = None
        elif self.hidden is None and tag in {"li", "p", "div", "dt", "dd", "tr", "td"}:
            self.parts.append(" ")

    def handle_data(self, data):
        if self.hidden is None:
            self.parts.append(data)

    @property
    def contents(self):
        return " ".join("".join(self.parts).split())


def authorized_path(url):
    try:
        target = urllib.parse.urlsplit(url)
        if target.scheme != "https" or target.netloc != "club.fnnas.com" or target.fragment:
            return ""
        query = urllib.parse.parse_qs(target.query, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        return ""
    if target.path == "/" and not query:
        return "home"
    ids = query.get("uid", [])
    if (target.path == "/home.php" and len(ids) == 1 and re.fullmatch(UID_PATTERN, ids[0])
            and query == {"mod": ["space"], "uid": ids, "do": ["profile"], "from": ["space"]}):
        return "profile"
    if target.path == "/plugin.php" and query.get("id") == ["zqlj_sign"]:
        if set(query) == {"id"}:
            return "sign-page"
        if set(query) == {"id", "sign"} and len(query["sign"]) == 1 and re.fullmatch(r"[0-9a-fA-F]{1,128}", query["sign"][0]):
            return "sign-once"
    return ""


class LocalRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        origin = authorized_path(req.full_url)
        if origin not in {"sign-page", "profile"} or newurl != req.full_url:
            raise AccessRestricted("官方论坛要求处理重定向或重新登录")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Client:
    def __init__(self, cookie):
        self.cookie = cookie
        self.opener = urllib.request.build_opener(
            LocalRedirect(), urllib.request.HTTPCookieProcessor(CookieJar()))

    def get(self, url):
        if not authorized_path(url):
            raise TaskError("请求超出已核验的飞牛官网范围")
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0", "Accept": "text/html",
            "Cache-Control": "no-cache", "Referer": BASE + "portal.php", "Cookie": self.cookie})
        try:
            with self.opener.open(req, timeout=15) as response:
                if response.status != 200:
                    raise TaskError("HTTP 状态未确认")
                data = response.read(2 * 1024 * 1024 + 1)
                if len(data) > 2 * 1024 * 1024:
                    raise TaskError("响应超过安全限制")
                page = data.decode(response.headers.get_content_charset() or "utf-8", errors="replace")
        except urllib.error.HTTPError as error:
            with contextlib.suppress(OSError, KeyError):
                error.close()
            if error.code in {401, 403, 418, 429, 451} or 300 <= error.code < 400:
                raise AccessRestricted("官方要求登录、验证或暂时限制了访问") from None
            raise TaskError("官方请求未确认") from None
        except (OSError, urllib.error.URLError):
            raise TaskError("官方请求失败或超时") from None
        if RESTRICTION.search(VisibleText(page).contents):
            raise AccessRestricted("官方要求登录、验证或暂时限制了访问")
        return page


def identity(page, cookie):
    # Use only the authenticated Discuz owner navigation block.
    match = re.search(r'<div\b[^>]*\s+id=["\']um["\'][^>]*>(.*?)</div>', page, re.S)
    if not match:
        return "", ""
    parser = PageParser()
    parser.feed(match.group(1))
    for href, label in parser.anchors:
        link = urllib.parse.urlsplit(urllib.parse.urljoin(BASE, href))
        query = urllib.parse.parse_qs(link.query)
        ids = query.get("uid", [])
        if (link.scheme == "https" and link.netloc == "club.fnnas.com" and link.path == "/home.php"
                and query.get("mod") == ["space"] and len(ids) == 1 and re.fullmatch(UID_PATTERN, ids[0])):
            name = plain(label)
            sensitive = [pair.partition("=")[2].strip() for pair in cookie.split(";") if "=" in pair]
            if (not name or re.search(r"\d{11}|cookie|token|session|@|https?://", name, re.I)
                    or any(secret and (name == secret or (len(secret) >= 4 and secret in name)) for secret in sensitive)):
                name = ""
            return name, ids[0]
    return "", ""


def sign_link(page, migrated=False):
    parser = PageParser()
    parser.feed(page)
    direct, legacy = set(), set()
    for href, label in parser.anchors:
        url = urllib.parse.urljoin(BASE, href)
        route = authorized_path(url)
        text = plain(label)
        if route in {"sign-page", "sign-once"} and text in ALREADY_TEXT:
            return None, True
        if route != "sign-once":
            continue
        if text == "点击打卡":
            direct.add(url)
        legacy.add(url)
    if migrated and VisibleText(page).contents in ALREADY_TEXT:
        return None, True
    targets = direct or (legacy if migrated else set())
    if len(targets) == 1:
        url = next(iter(targets))
        return PAGE + "&" + urllib.parse.urlencode({"sign": urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["sign"][0]}), False
    raise TaskError("官方页面没有唯一可核验的签到按钮")


def receipt_kind(page):
    text = VisibleText(page).contents
    if SIGN_NEGATIVE_TEXT.search(text):
        return ""
    if any(message in text for message in ALREADY_TEXT):
        return "already"
    if text in SIGN_SUCCESS_TEXT or "恭喜您，打卡成功！" in text:
        return "success"
    return ""


def info(page, cookie):
    block = re.search(r"<strong>\s*我的打卡动态\s*</strong>.*?<div[^>]*class=[\"']bm_c[\"'][^>]*>(.*?)</div>", page, re.S)
    if not block:
        raise ValueError("未找到我的打卡动态")
    rows = []
    for row in re.split(r"</li\s*>", block.group(1)):
        text = plain(row)
        parts = re.split(r"[：:]", text, maxsplit=1)
        if len(parts) != 2:
            continue
        key, value = parts
        if re.search(r"cookie|token|session|手机|电话|设备|签名|密码", key, re.I):
            continue
        # 保留上游所有动态字段，同时脱敏凭据、手机号及长令牌。
        for pair in cookie.split(";"):
            secret = pair.partition("=")[2].strip()
            if len(secret) >= 4:
                value = value.replace(secret, "[已脱敏]")
                key = key.replace(secret, "[已脱敏]")
        value = re.sub(r"(?<!\d)1\d{10}(?!\d)|[A-Za-z0-9_+/=-]{24,}", "[已脱敏]", value)
        rows.append({"name": key, "value": value})
    if not rows:
        raise ValueError("打卡动态未包含可核验的安全统计字段")
    return rows


def notify(body, dry):
    mode = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    selected = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    names = ("b5b4289ee7ca4222", "fnnasclub", "fnnasclub.py", "scripts/fnnasclub.py", "candidate.py",
             "bab33a90ea57e852", "sudojia_fnnas", "sudojia_fnnas.js", "scripts/sudojia_fnnas.js")
    if mode in DISABLED or (mode == "auto" and selected is not None and not any(
        fnmatch.fnmatchcase(name, pattern)
        for pattern in re.split(r"[,;\s]+", selected) if pattern for name in names
    )):
        return "已关闭"
    if dry:
        log("通知摘要已生成；断网预演禁止执行可能联网的通知模块")
        return "断网预演已跳过发送"
    paths = []
    if os.getenv("QINGLONG_NOTIFY_DIR"):
        paths.append(Path(os.environ["QINGLONG_NOTIFY_DIR"]) / "notify.py")
    paths.extend([Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")])
    runner = """import importlib.util, json, sys
payload = json.load(sys.stdin)
if len(sys.argv) > 1:
    spec = importlib.util.spec_from_file_location('qinglong_notify', sys.argv[1])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
else:
    import notify as module
module.send(payload['title'], payload['body'])
"""
    commands = [[sys.executable, "-c", runner]]
    for path in paths:
        if path.is_file():
            commands.append([sys.executable, "-c", runner, str(path)])
        js_path = path.with_name("sendNotify.js")
        if js_path.is_file():
            js = "let s='';process.stdin.on('data',c=>s+=c);process.stdin.on('end',async()=>{try{const p=JSON.parse(s);await require(process.argv[1]).sendNotify(p.title,p.body)}catch{process.exitCode=1}})"
            commands.append(["node", "-e", js, str(js_path)])
    protected = {"FNNASCLUB_COOKIE", "FN_NAS_COOKIE", "DAILY_ACCOUNTS", "DAILY_OPTIONS"}
    child_env = {key: value for key, value in os.environ.items() if key not in protected}
    payload = json.dumps({"title": TITLE, "body": body}, ensure_ascii=False)
    for command in commands:
        try:
            result = subprocess.run(command, input=payload, text=True, capture_output=True, timeout=20, env=child_env)
            if result.returncode == 0:
                return "已发送"
        except (OSError, subprocess.TimeoutExpired):
            continue
    return "通知发送失败或不可用（业务退出码保留）"


def migrated_cookie(raw):
    options = json.loads(os.getenv("DAILY_OPTIONS") or "{}")
    if not isinstance(options, dict):
        raise ValueError("DAILY_OPTIONS 必须是对象")
    settings = options.get("FNNASCLUB")
    if settings in (None, False, ""):
        settings = {}
    if not isinstance(settings, dict) or any(re.search(r"cookie|token|password|phone|url", key, re.I) for key in settings):
        raise ValueError("选项不得包含凭据")
    original = json.loads(raw) if raw.startswith("{") else {"cookie": raw}
    if not isinstance(original, dict):
        raise ValueError("凭据必须是对象")
    config = {**settings, **original}
    if config.get("proxy") not in (None, False, ""):
        raise ValueError("FNNASCLUB 账号行不支持代理")
    cookie = config.get("cookie")
    if not isinstance(cookie, str) or not cookie.strip():
        raise ValueError("缺少 Cookie")
    return cookie.strip()


def cookie_parts(cookie):
    if not cookie or re.search(r"[^\x20-\xff]|\x7f", cookie):
        raise TaskError("Cookie 必须为同一行内可安全发送的键值")
    fields = {}
    for pair in cookie.rstrip(";").split(";"):
        name, delimiter, value = pair.strip().partition("=")
        if not delimiter or name in fields or not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name):
            raise TaskError("Cookie 键值不完整或名称重复")
        fields[name] = value
    return fields


def cookie_identity(fields):
    if all(fields.get(name) for name in AUTH_COOKIE_FIELDS):
        return tuple((name, fields[name]) for name in AUTH_COOKIE_FIELDS)
    return tuple(sorted(fields.items()))


def load_accounts(global_dry, daily_dry, old_dry):
    def lines(value):
        return [line.removesuffix("\r").strip(" ") for line in value.split("\n") if line.strip()]

    dedicated = [(raw, "dedicated") for raw in lines(os.getenv("FNNASCLUB_COOKIE", ""))]
    old = [(raw, "old") for raw in lines(os.getenv("FN_NAS_COOKIE", ""))]
    migrated = []
    for line in lines(os.getenv("DAILY_ACCOUNTS", "")):
        name, delimiter, raw = line.partition("|")
        if delimiter and name.strip().upper() == "FNNASCLUB":
            migrated.append((raw.strip(" "), "migrated"))
    accounts = []
    seen = {}
    for raw, source in dedicated + old + migrated:
        dry = global_dry or (source == "old" and old_dry) or (source == "migrated" and daily_dry)
        try:
            cookie = migrated_cookie(raw) if source == "migrated" else raw
            fields = cookie_parts(cookie)
            if source == "old" and not all(fields.get(name) for name in AUTH_COOKIE_FIELDS):
                raise TaskError("旧飞牛账号需提供当前会话的两个认证 Cookie 字段")
        except (TaskError, ValueError, RecursionError):
            accounts.append(Account("", source, dry, error="Cookie 格式无效或缺少旧账号认证字段"))
            continue
        key = cookie_identity(fields)
        existing = seen.get(key)
        if existing is not None:
            if existing.dry and not dry:
                existing.cookie = cookie
                existing.source = source
                existing.dry = False
                existing.extra_stats = source == "old"
            elif source == "old" and not dry:
                existing.extra_stats = True
            continue
        account = Account(cookie, source, dry, extra_stats=source == "old")
        seen[key] = account
        accounts.append(account)
    return accounts


def profile_stats(client, uid):
    if not re.fullmatch(UID_PATTERN, uid):
        return []
    text = VisibleText(client.get(PROFILE_PAGE.format(uid=uid))).contents
    mappings = {
        "积分": ("积分", "总积分"),
        "牛值": ("牛值",),
        "飞牛币": ("飞牛币",),
        "登录天数": ("登录天数", "登陆天数"),
    }
    rows = []
    for category in PROFILE_FIELDS:
        labels = "|".join(map(re.escape, mappings[category]))
        pattern = rf"(?:^|\s)(?:{labels})\s*[：:]?\s*([0-9]{{1,15}})(?![0-9.,])"
        values = {str(int(value)) for value in re.findall(pattern, text)}
        if len(values) == 1:
            rows.append({"name": category, "value": values.pop()})
    return rows


def run_account(index, count, account, owners, auth_only=False, blocked=False):
    cookie = account.cookie
    stage_names = ["读取签到页及账号身份", "签到并读回结果", "读取我的打卡动态"]
    if account.extra_stats:
        stage_names.append("查询额外社区统计")
    if auth_only:
        stage_names = ["读取飞牛论坛本人登录状态"]
    stats = {"success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0}
    messages = []
    stage = 0
    begin = time.monotonic()
    tick = begin
    stopped = False
    log(f"开始处理账号 {index}/{count}；{'断网预演' if account.dry else '正式运行'}")
    try:
        if account.error:
            stage = 1
            raise TaskError(account.error)
        for stage, name in enumerate(stage_names, 1):
            tick = time.monotonic()
            log(f"账号 {index} 阶段 {stage}/{len(stage_names)}：{name}")
            outcome = "success"
            if blocked:
                outcome = "skipped"
                log("⏭️ 官网已停止后续请求")
            elif account.dry:
                outcome = "skipped"
                log("⏭️ 参数及流程有效，未发送请求")
            elif stage == 1:
                client = Client(cookie)
                page = client.get(BASE if auth_only else PAGE)
                nickname, uid = identity(page, cookie)
                if auth_only and not uid:
                    raise TaskError("官方页面没有确认本人登录 UID")
                if auth_only and uid in owners:
                    outcome = "skipped"
                    log("⏭️ 本轮已核对同一官方 UID")
                if auth_only:
                    owners.add(uid)
                if nickname:
                    log(f"账号 {index} 官方昵称：{nickname}")
                if account.extra_stats and uid:
                    log(f"账号 {index} 公开 UID：{uid}")
                if not auth_only:
                    route, already = sign_link(page, account.source == "migrated")
            elif stage == 2:
                if already:
                    outcome = "alreadyComplete"
                    if uid:
                        owners.add(uid)
                    messages.append({"name": "签到结果", "value": "页面确认今日已打卡"})
                elif uid and uid in owners:
                    outcome = "skipped"
                    messages.append({"name": "签到结果", "value": "本轮已处理同一官方 UID，避免重复签到"})
                else:
                    if uid:
                        owners.add(uid)
                    try:
                        receipt = receipt_kind(client.get(route))
                    except AccessRestricted:
                        raise
                    except TaskError:
                        receipt = ""
                    page = client.get(PAGE)
                    confirmed_page = sign_link(page, True)[1]
                    if not confirmed_page:
                        raise TaskError("回读未确认今日签到，本轮不再提交")
                    if receipt == "success":
                        messages.append({"name": "签到结果", "value": "签到成功，已通过官方页面回读"})
                    else:
                        outcome = "alreadyComplete"
                        messages.append({"name": "签到结果", "value": "官方页面回读确认今日已打卡"})
            elif stage == 3:
                try:
                    messages.extend(info(page, cookie))
                except ValueError:
                    if account.source == "dedicated":
                        raise TaskError("官方页面未提供可识别的打卡动态") from None
                    outcome = "skipped"
                    log("⏭️ 页面未提供可识别的打卡动态")
            else:
                extra = profile_stats(client, uid)
                messages.extend(extra)
                returned = {row["name"] for row in extra}
                absent = [label for label in PROFILE_FIELDS if label not in returned]
                if absent:
                    outcome = "skipped"
                    log("⏭️ 官网积分详情未返回已确认字段：" + "、".join(absent))
            stats[outcome] += 1
            icon = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️"}[outcome]
            log(f"{icon} 阶段完成；耗时 {time.monotonic()-tick:.2f} 秒")
    except Exception as error:
        stopped = isinstance(error, AccessRestricted)
        stats["failed"] += 1
        stats["skipped"] += len(stage_names) - stage
        log(f"❌ 账号 {index} 阶段 {stage}/{len(stage_names)} 失败；耗时 {time.monotonic()-tick:.2f} 秒；请核对登录状态和官网页面")
    for item in messages:
        log(f"{item['name']}: {item['value']}")
    log(f"账号 {index}/{count} 处理结束：总任务 {len(stage_names)}，成功 {stats['success']}，已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，失败 {stats['failed']}，耗时 {time.monotonic()-begin:.2f} 秒")
    return {"account": index, "ok": not (stats["failed"] or blocked), "stopped": stopped,
            "status": "failed" if stats["failed"] else "success" if stats["success"] else "skipped", **stats}


class StatusRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise AccessRestricted("官网要求跳转，已停止只读查询")


class StatusClient(Client):
    def __init__(self, cookie):
        self.cookie = cookie
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), StatusRedirect())

    def read(self):
        return self.get(PAGE)


def read_status_view(page, cookie):
    sections = re.findall(r'<div\b[^>]*\s+id=["\']um["\'][^>]*>(.*?)</div>', page, re.S)
    if len(sections) != 1:
        raise TaskError("未确认签到页的本人登录身份")

    owner_links = PageParser()
    owner_links.feed(sections[0])
    owners = set()
    for href, _ in owner_links.anchors:
        link = urllib.parse.urlsplit(urllib.parse.urljoin(BASE, href))
        query = urllib.parse.parse_qs(link.query)
        uid = query.get("uid", [])
        if (link.scheme == "https" and link.netloc == "club.fnnas.com" and link.path == "/home.php"
                and query.get("mod") == ["space"] and len(uid) == 1 and re.fullmatch(UID_PATTERN, uid[0])):
            owners.add(uid[0])
    if len(owners) != 1:
        raise TaskError("签到页缺少唯一的本人登录身份")

    if len(re.findall(r"<strong>\s*我的打卡动态\s*</strong>", page)) != 1:
        raise TaskError("签到页没有唯一的本人打卡动态区块")
    links = PageParser()
    links.feed(page)
    states = set()
    for href, label in links.anchors:
        route = authorized_path(urllib.parse.urljoin(BASE, href))
        text = plain(label)
        if route in {"sign-page", "sign-once"} and text in ALREADY_TEXT:
            states.add("signed")
        elif route == "sign-once" and text == "点击打卡":
            states.add("unsigned")
    if len(states) != 1:
        raise TaskError("签到页没有唯一的今日打卡状态")
    return next(iter(owners)), next(iter(states)), info(page, cookie)


def run_status_account(index, account, owners, blocked):
    counts = {"success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0}
    status_detail = None
    stopped = False
    if blocked:
        outcome = "skipped"
        log(f"⏭️ 账号 {index} 官网已停止后续请求")
    elif account.error:
        outcome = "failed"
        log(f"❌ 账号 {index} Cookie 配置无效")
    elif account.dry:
        outcome = "skipped"
        log(f"⏭️ 账号 {index} 断网预演通过，未查询")
    else:
        try:
            page = StatusClient(account.cookie).read()
            uid, state, rows = read_status_view(page, account.cookie)
        except (TaskError, ValueError):
            outcome = "failed"
            stopped = True
            log(f"❌ 账号 {index} 本人签到状态未核实，已停止后续查询")
        else:
            if uid in owners:
                outcome = "skipped"
                log(f"⏭️ 账号 {index} 本轮已查询同一官方 UID")
            else:
                owners.add(uid)
                outcome = "success"
                status_detail = state
                today = "今日已打卡" if state == "signed" else "今日尚未打卡"
                log(f"✅ 账号 {index}：{today}")
                for row in rows:
                    log(f"{row['name']}: {row['value']}")
    counts[outcome] += 1
    result = {"account": index, "ok": outcome != "failed" and not blocked, "stopped": stopped,
              "status": outcome, **counts}
    if status_detail is not None:
        result["checkinStatus"] = status_detail
    return result


def main(argv=None):
    started = time.monotonic()
    args = sys.argv[1:] if argv is None else argv
    auth_only = "--auth-check" in args
    status_only = "--status-only" in args
    incompatible = auth_only and status_only
    global_dry = os.getenv("FNNASCLUB_DRY_RUN", "0").strip().lower() in ENABLED
    daily_dry = os.getenv("DAILY_DRY_RUN") == "1"
    old_dry = os.getenv("FN_NAS_DRY_RUN") == "1"
    accounts = [] if incompatible else load_accounts(global_dry, daily_dry, old_dry)
    dry = global_dry or (bool(accounts) and all(account.dry for account in accounts))
    log(f"========== {TITLE} ==========")
    mode = "断网预演" if dry else "只读签到状态" if status_only else "只读账号检查" if auth_only else "正式运行"
    log(f"🚀 开始时间：{datetime.datetime.now().isoformat(timespec='seconds')}；模式：{mode}；账号数：{len(accounts)}")
    if incompatible:
        log("❌ 配置错误：--status-only 与 --auth-check 不能同时使用")
    elif not accounts:
        log("❌ 配置错误：请设置 FNNASCLUB_COOKIE、FN_NAS_COOKIE，或沿用 DAILY_ACCOUNTS 的飞牛行")
    owners = set()
    results = []
    stopped = False
    _ql_human_log.account_plan(accounts)
    for index, account in enumerate(accounts, 1):
        if status_only:
            result = run_status_account(index, account, owners, stopped)
        else:
            result = run_account(index, len(accounts), account, owners, auth_only, stopped)
        stopped = stopped or result["stopped"]
        results.append(result)
    succeeded = sum(result["ok"] for result in results)
    failed = len(accounts) - succeeded
    status = ("configuration-error" if not accounts else "failure" if failed == len(accounts)
              else "partial-failure" if failed else "dry-run" if dry else "success")
    code = 1 if failed or not accounts else 0
    totals = {key: sum(result[key] for result in results) for key in ("success", "alreadyComplete", "skipped", "failed")}
    mode = "断网预演" if dry else "只读签到状态" if status_only else "正式运行"
    complete = "预演通过" if dry else "正常完成"
    body = (f"{mode} · 账号 {len(results)}/{len(accounts)}，{complete} {succeeded}，失败 {failed}\n"
            f"子任务 {sum(totals.values())} · 成功 {totals['success']}，已完成 {totals['alreadyComplete']}，"
            f"跳过 {totals['skipped']}，失败 {totals['failed']}\n"
            f"业务耗时 {time.monotonic()-started:.2f} 秒 · 最终状态 {status}")
    footer, _ = random_text(dry_run=dry or stopped or not accounts or status_only, timeout=3.0)
    delivery = "已关闭" if status_only else notify(f"{body}\n{footer}", dry)
    log("----------------------------------------")
    log(body)
    log(f"完成时间：{datetime.datetime.now().isoformat(timespec='seconds')}；总耗时 {time.monotonic()-started:.2f} 秒；通知状态：{delivery}；最终状态：{status}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps({"task": TITLE, "catalogId": "b5b4289ee7ca4222", "mode": "dry-run" if dry else "status-only" if status_only else "live",
          "status": status, "accounts": len(accounts), "success": succeeded, "failed": failed, "statistics": totals,
          "results": results, "notification": delivery, "exitCode": code}, ensure_ascii=False, separators=(",", ":")))
    print(footer, flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
