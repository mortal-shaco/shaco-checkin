#!/usr/bin/env python3
# name: 北邮健康打卡
# cron: 6 0 * * *
# qinglong-notification-tasks: 统一认证, 查询填报记录, 提交健康打卡
# SPDX-License-Identifier: MIT
# 来源：https://github.com/Chaunhewie/BUPT-nCov-Hitcarder/blob/32b90f6424efcf6623c9f6abfdeac70ed3a162af/daka.py
#
# MIT License
#
# Copyright (c) 2020 chaunhewie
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

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = '北邮健康打卡'
_QL_LOG_MODE_VARS = ('BUPT_NCOV_DRY_RUN',)
_QL_LOG_SCHEMA = ((), ('accounts', ''), ())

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
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from http.client import HTTPException
from http.cookiejar import CookieJar
import importlib
import importlib.util
import inspect
import json
import os
from pathlib import Path
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener


TITLE = "北邮健康打卡"
TASKS = ("统一认证", "查询填报记录", "提交健康打卡")
OUTCOMES = {
    "success": ("✅", "成功"),
    "already_complete": ("☑️", "已完成"),
    "skipped": ("⏭️", "跳过"),
    "failed": ("❌", "失败"),
}
CHINA_TIME = timezone(timedelta(hours=8))
HOME_URL = "https://app.bupt.edu.cn/ncov/wap/default/index"
LOGIN_URL = "https://app.bupt.edu.cn/uc/wap/login?" + urlencode({"redirect": HOME_URL})
AUTH_URL = "https://auth.bupt.edu.cn/authserver/login"
SAVE_URL = "https://app.bupt.edu.cn/ncov/wap/default/save"
OFFICIAL_HOSTS = {"app.bupt.edu.cn", "auth.bupt.edu.cn"}
SERVER_FIELDS = {"name", "number", "date", "created"}
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"", "0", "false", "no", "off"}
REQUEST_TIMEOUT = 15
MAX_RESPONSE_BYTES = 2 * 1024 * 1024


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
    """消息仅包含可记录的诊断信息。"""


class OfficialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        if (
            req.full_url == SAVE_URL
            or target.scheme != "https"
            or target.netloc.lower() not in OFFICIAL_HOSTS
        ):
            raise TaskError("校方接口返回了不允许的重定向")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class LoginFields(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.in_form = False
        self.hidden_inputs = {}
        self.hidden_groups = []
        self.div_stack = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.in_form = attrs.get("id") == "loginForm"
            self.div_stack.clear()
        if not self.in_form:
            return
        if tag == "div":
            style = re.sub(r"\s+", "", attrs.get("style") or "").lower()
            group = None
            if "display:none" in style.split(";"):
                group = {}
                self.hidden_groups.append(group)
            self.div_stack.append(group)
        if tag == "input" and attrs.get("name") and attrs.get("value") is not None:
            name, value = attrs["name"], attrs["value"]
            if (attrs.get("type") or "").lower() == "hidden":
                self.hidden_inputs[name] = value
            for group in self.div_stack:
                if group is not None:
                    group[name] = value

    def handle_endtag(self, tag):
        if tag == "form":
            self.in_form = False
            self.div_stack.clear()
        if tag == "div" and self.div_stack:
            self.div_stack.pop()

    def fields(self):
        fields = self.hidden_inputs.copy()
        if self.hidden_groups:
            fields.update(self.hidden_groups[-1])
        return fields


def page_property(html, name):
    match = re.search(r"(?<![\w$])" + name + r"\s*:\s*", html)
    return match.end() if match else None


def parse_history(html):
    start = page_property(html, "oldInfo")
    if start is None:
        raise TaskError("填报页面缺少历史记录字段")
    try:
        history, end = json.JSONDecoder().raw_decode(html, start)
    except ValueError:
        raise TaskError("历史填报记录格式无法识别") from None
    if html[end:].lstrip()[:1] not in {",", "}", ";"}:
        raise TaskError("历史填报记录格式无法识别")
    if history is not None and not isinstance(history, dict):
        raise TaskError("历史填报记录格式无法识别")
    name, number = "", ""
    name_start = page_property(html, "realname")
    if name_start is not None:
        try:
            value, _ = json.JSONDecoder().raw_decode(html, name_start)
            if isinstance(value, str):
                name = value
        except ValueError:
            pass
    number_start = page_property(html, "number")
    if number_start is not None:
        match = re.match(r"""(['"])([^'"\\\r\n]+)\1""", html[number_start:])
        if match:
            number = match[2]
    return history, name, number


class BUPTClient:
    def __init__(self):
        self.opener = build_opener(OfficialRedirect(), HTTPCookieProcessor(CookieJar()))

    def request(self, url, form=None):
        data = urlencode(form).encode("ascii") if form is not None else None
        try:
            with self.opener.open(Request(url, data=data), timeout=REQUEST_TIMEOUT) as response:
                if response.status != 200:
                    raise TaskError(f"校方接口返回 HTTP {response.status}")
                body = response.read(MAX_RESPONSE_BYTES + 1)
                if len(body) > MAX_RESPONSE_BYTES:
                    raise TaskError("校方接口响应超过大小限制")
                return response.geturl(), body.decode("utf-8")
        except HTTPError as error:
            error.close()
            raise TaskError(f"校方接口返回 HTTP {error.code}") from None
        except (OSError, ValueError, HTTPException):
            raise TaskError("校方接口连接失败、超时或响应无法解码") from None

    def login(self, username, password):
        _, html = self.request(LOGIN_URL)
        fields = LoginFields(html).fields()
        if not fields:
            raise TaskError("统一认证页面缺少登录表单参数")
        fields.update(username=username, password=password, submit="登录")
        url, _ = self.request(AUTH_URL, fields)
        if urlsplit(url)._replace(query="", fragment="").geturl() != HOME_URL:
            raise TaskError("统一认证未进入健康打卡页面")

    def history(self):
        url, html = self.request(HOME_URL)
        if urlsplit(url)._replace(query="", fragment="").geturl() != HOME_URL:
            raise TaskError("填报页面未确认会话有效")
        return parse_history(html)

    def submit(self, form):
        _, body = self.request(SAVE_URL, form)
        try:
            result = json.loads(body)
        except ValueError:
            raise TaskError("提交结果无法确认，请在校方页面核对") from None
        code = result.get("e") if isinstance(result, dict) else None
        if type(code) is not int or code != 0:
            raise TaskError("校方未确认提交成功，请在校方页面核对")


def parse_account(line):
    username, delimiter, password = line.partition("|")
    if not delimiter or not username.strip() or not password.strip():
        raise TaskError("账号须填写用户名和密码，并以竖线分隔")
    return username.strip(), password


def strict_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("重复的 JSON 字段")
    return result


def reject_constant(_value):
    raise ValueError("无效的 JSON 数值")


def load_reports(accounts):
    switch = os.getenv("BUPT_NCOV_SUBMIT", "").strip().lower()
    if switch in FALSE_VALUES:
        return {}
    if switch not in TRUE_VALUES:
        raise TaskError("BUPT_NCOV_SUBMIT 开关格式无效")
    try:
        reports = json.loads(
            os.getenv("BUPT_NCOV_REPORTS", ""), object_pairs_hook=strict_object,
            parse_constant=reject_constant,
        )
    except (ValueError, RecursionError):
        raise TaskError("BUPT_NCOV_REPORTS 须填写有效的账号表单 JSON") from None
    if not isinstance(reports, dict) or not reports or reports.keys() - accounts:
        raise TaskError("BUPT_NCOV_REPORTS 须按已配置的账号提供填报数据")
    return reports


def confirmed_form(report, now):
    if (
        not isinstance(report, dict)
        or report.get("confirmed") is not True
        or report.get("date") != now.date().isoformat()
    ):
        raise TaskError("提交须提供已人工核对的北京时间当天填报")
    form = report.get("form")
    if (
        not isinstance(form, dict)
        or not form
        or SERVER_FIELDS.intersection(form)
        or any(not key.strip() or type(value) not in {str, int} for key, value in form.items())
    ):
        raise TaskError("当天填报须提供完整表单字段，值须为字符串或整数")
    return form


def history_date(history):
    value = str(history.get("date", "")) if history else ""
    if re.fullmatch(r"[0-9]{8}", value):
        try:
            return datetime.strptime(value, "%Y%m%d").date()
        except ValueError:
            pass
    return None


def timestamp():
    return datetime.now(CHINA_TIME).strftime("%H:%M:%S")


def counts(results):
    totals = dict.fromkeys(OUTCOMES, 0)
    for status, _ in results:
        totals[status] += 1
    return totals


def count_text(statistics):
    return "，".join(f"{label}{statistics[key]}" for key, (_, label) in OUTCOMES.items())


def run_account(index, account, configuration_error, reports, dry_run):
    started = time.monotonic()
    _ql_log_print(f"[{timestamp()}] ── 账号 {index} ──")
    client = None
    history, name, number = None, "", ""
    last_date = None

    def login():
        nonlocal client
        if isinstance(account, TaskError):
            raise account
        if configuration_error:
            raise TaskError(configuration_error)
        if dry_run:
            return "skipped", "账号格式已核对，断网预演未连接统一认证"
        client = BUPTClient()
        client.login(*account)
        return "success", "统一认证已进入校方健康打卡页面"

    def query():
        nonlocal history, name, number, last_date
        if dry_run:
            return "skipped", "断网预演未查询校方记录"
        history, name, number = client.history()
        last_date = history_date(history)
        if last_date:
            return "success", f"历史填报日期 {last_date.isoformat()}"
        if history:
            return "success", "存在历史填报记录，页面未提供可识别日期"
        return "success", "校方页面无历史填报记录"

    def submit():
        username, _ = account
        if username not in reports:
            return "skipped", "未配置本账号当天填报，保持只查询"
        now = datetime.now(CHINA_TIME)
        form = confirmed_form(reports[username], now)
        if dry_run:
            return "skipped", "当天填报配置格式已核对，断网预演未提交"
        if last_date == now.date():
            return "skipped", "历史记录已显示当天日期，跳过重复提交"
        if (
            not last_date or last_date > now.date() or not name or not number
            or form.keys() != history.keys() - SERVER_FIELDS
        ):
            raise TaskError("无法核对当天填报与校方表单的完整字段，请在校方页面填写")
        payload = dict(form, name=name, number=number, date=now.strftime("%Y%m%d"),
                       created=round(now.timestamp()))
        client.submit(payload)
        return "success", "校方已确认健康打卡提交成功"

    results = []
    for stage, (task, action) in enumerate(zip(TASKS, (login, query, submit)), 1):
        stage_started = time.monotonic()
        _ql_log_print(f"[{timestamp()}] 阶段 {stage}/{len(TASKS)} · {task}")
        if any(status == "failed" for status, _ in results):
            status, detail = "skipped", "前置阶段失败"
        else:
            try:
                status, detail = action()
            except TaskError as error:
                status, detail = "failed", str(error)
            except Exception:
                status, detail = "failed", "处理接口或数据时发生异常"
        results.append((status, detail))
        icon, label = OUTCOMES[status]
        _ql_log_print(f"[{timestamp()}] {icon} {label} · {detail} · 耗时 {time.monotonic() - stage_started:.2f} 秒")
    _ql_log_print(f"[{timestamp()}] 账号 {index} · 总任务 {len(TASKS)}，{count_text(counts(results))}"
          f" · 耗时 {time.monotonic() - started:.2f} 秒")
    return results


def call_system_notify(send, title, body):
    payload = {"title": title, "content": body}
    try:
        signature = inspect.signature(send)
    except (ValueError, TypeError):
        return send(payload)
    for args, kwargs in (((payload,), {}), ((title, body), {}), ((), payload)):
        try:
            signature.bind(*args, **kwargs)
        except TypeError:
            continue
        return send(*args, **kwargs)
    return False


def system_notify():
    api = globals().get("QLAPI", getattr(builtins, "QLAPI", None))
    send = getattr(api, "systemNotify", None)
    if callable(send):
        return send
    for name in ("QLAPI", "ql"):
        try:
            module = importlib.import_module(name)
        except ImportError:
            continue
        send = getattr(getattr(module, "QLAPI", module), "systemNotify", None)
        if callable(send):
            return send
    return None


def notification_sender():
    panel_sender = system_notify()
    if panel_sender:
        return lambda title, body: call_system_notify(panel_sender, title, body)
    try:
        module = importlib.import_module("notify")
    except ModuleNotFoundError as error:
        if error.name != "notify":
            raise
    else:
        if callable(getattr(module, "send", None)):
            return module.send

    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    configured = os.getenv("QINGLONG_NOTIFY_DIR")
    if configured:
        directories.insert(0, Path(configured))
    for directory in directories:
        path = directory / "notify.py"
        if path.is_file():
            spec = importlib.util.spec_from_file_location("_bupt_ql_notify", path)
            if spec is not None and spec.loader is not None:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                if callable(getattr(module, "send", None)):
                    return module.send
    return None


async def resolve_notification(result):
    return await asyncio.wait_for(result, timeout=REQUEST_TIMEOUT)


def notify_summary(dry_run, body):
    if dry_run:
        return "断网预演，未投递"
    # 上架打包逻辑先处理名单，再将 QINGLONG_NOTIFY 设为明确的开关值。
    if os.getenv("QINGLONG_NOTIFY", "").strip().lower() not in TRUE_VALUES:
        return "未启用"
    try:
        with open(os.devnull, "w", encoding="utf-8") as quiet:
            with redirect_stdout(quiet), redirect_stderr(quiet):
                sender = notification_sender()
                if sender is None:
                    return "通知组件不可用"
                result = sender(TITLE, body)
                if inspect.isawaitable(result):
                    result = asyncio.run(resolve_notification(result))
                if result is False or (
                    isinstance(result, dict) and result.get("code", 200) not in (0, 200)
                ):
                    return "通知发送失败"
    except (Exception, SystemExit):
        return "通知发送失败"
    return "已调用青龙通知"


def main():
    started = time.monotonic()
    dry_run_switch = os.getenv("BUPT_NCOV_DRY_RUN", "").strip().lower()
    dry_run = dry_run_switch not in FALSE_VALUES
    accounts = []
    names = set()
    for line in os.getenv("BUPT_NCOV_ACCOUNTS", "").split("\n"):
        if not line.strip():
            continue
        try:
            account = parse_account(line[:-1] if line.endswith("\r") else line)
            if account[0] in names:
                raise TaskError("账号重复，已跳过重复执行")
            names.add(account[0])
        except TaskError as error:
            account = error
        accounts.append(account)

    configuration_error = ""
    reports = {}
    try:
        if dry_run and dry_run_switch not in TRUE_VALUES:
            raise TaskError("BUPT_NCOV_DRY_RUN 开关格式无效")
        if not accounts:
            raise TaskError("请配置 BUPT_NCOV_ACCOUNTS")
        reports = load_reports(names)
    except TaskError as error:
        configuration_error = str(error)

    print(f"========== {TITLE} ==========")
    _ql_log_print(f"🚀 开始时间（北京时间）：{datetime.now(CHINA_TIME):%Y-%m-%d %H:%M:%S}")
    _ql_log_print(f"运行模式：{'断网预演' if dry_run else '正式运行'}")
    _ql_log_print(f"账号数量：{len(accounts)}")
    if configuration_error:
        print(f"[{timestamp()}] ❌ {configuration_error}")

    results = [run_account(i, account, configuration_error, reports, dry_run)
               for i, account in enumerate(accounts, 1)]
    failed = sum(any(status == "failed" for status, _ in row) for row in results)
    total = len(accounts)
    passed = total - failed
    details = {task: counts(row[i] for row in results) for i, task in enumerate(TASKS)}
    if configuration_error:
        status, final_label = "configuration-error", "配置错误"
    elif failed:
        status = "partial-failure" if passed else "failure"
        final_label = "部分失败" if passed else "运行失败"
    elif dry_run:
        status, final_label = "dry-run", "断网预演通过"
    else:
        status, final_label = "success", "业务校验通过"

    account_label = "通过预演配置检查" if dry_run else "已验证且无失败"
    lines = [f"账号总数 {total}，{account_label} {passed}，有失败 {failed}"]
    if configuration_error:
        lines.append(configuration_error)
    for task_index, task in enumerate(TASKS):
        lines.append(f"{task_index + 1}. {task} · {count_text(details[task])}")
        for index, row in enumerate(results, 1):
            outcome, detail = row[task_index]
            lines.append(f"  账号 {index} · {OUTCOMES[outcome][1]} · {detail}")
    lines.append(f"最终状态：{final_label}")
    body = "\n".join(lines)

    _ql_log_print("---------- 任务汇总 ----------")
    print(body)
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification = notify_summary(dry_run, (body + "\n" + _ql_run_footer))
    _ql_log_print(f"总耗时：{time.monotonic() - started:.2f} 秒")
    _ql_log_print(f"完成时间（北京时间）：{datetime.now(CHINA_TIME):%Y-%m-%d %H:%M:%S}")
    _ql_log_print(f"通知状态：{notification}")
    summary = {
        "status": status,
        "mode": "dry-run" if dry_run else "live",
        "accounts": {
            "total": total,
            "success": 0 if dry_run else passed,
            "failed": failed,
            "skipped": passed if dry_run else 0,
        },
        "task_details": details,
        "notification": notification,
    }
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return int(bool(configuration_error or failed))


if __name__ == "__main__":
    raise SystemExit(main())
