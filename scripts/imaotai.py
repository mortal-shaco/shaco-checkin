#!/usr/bin/env python3
# name: i茅台申购与耐力
# cron: 38 2 * * *
# 来源: Sitoi/dailycheckin, dailycheckin/imaotai/main.py
# 上游许可: MIT；原始输入未包含额外版权声明。
# MIT License
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
"""IMAOTAI_ACCOUNTS: 每行一个 JSON 对象，沿用上游字段 token、userid、
province、city、lat、lng、item_codes、reserve_rule；增加 device_id，来自本人抓包。
mobile 兼容但不使用、不输出。禁止共享默认设备或伪造定位。
默认只领取耐力；IMAOTAI_RESERVE=1 才执行申购；IMAOTAI_ENERGY=0 关闭耐力。
未取得商品/库存或业务成功码均视为失败。申购成功不代表中签或购买成功。
登录参考 imaotai_login.py 为交互配置工具，不合并短信发送和账号文件写入。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = 'i茅台申购与耐力'
_QL_LOG_MODE_VARS = ('IMAOTAI_DRY_RUN',)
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


import base64
import datetime as dt
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import quote, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

TITLE = 'i茅台申购与耐力'
DEFAULT_ITEMS = ['11318', '11319']
APP = 'https://app.moutai519.com.cn'
STATIC = 'https://static.moutai519.com.cn/mt-backend/xhr/front/mall'
H5 = 'https://h5.moutai519.com.cn'
FALSE = {'0', 'false', 'no', 'off'}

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
    pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise TaskError('拒绝重定向，避免凭据跨站传输')

def enabled(name, default='1'):
    return os.getenv(name, default).lower().strip() not in FALSE

def log(text):
    _ql_log_print(f'[{dt.datetime.now():%H:%M:%S}] {text}', flush=True)

def request(url, headers=None, payload=None, codes=None, dry=False):
    if dry:
        raise TaskError('预演禁止网络请求')
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or parsed.hostname not in {
        'app.moutai519.com.cn', 'static.moutai519.com.cn',
        'h5.moutai519.com.cn', 'itunes.apple.com'
    } or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise TaskError('拒绝未获准的接口地址')
    body = None if payload is None else json.dumps(payload).encode('utf-8')
    req = Request(url, data=body, headers=headers or {}, method='GET' if body is None else 'POST')
    try:
        with build_opener(NoRedirect()).open(req, timeout=15) as response:
            if response.status != 200:
                raise TaskError('HTTP 状态异常')
            raw = response.read(4 * 1024 * 1024 + 1)
        if len(raw) > 4 * 1024 * 1024:
            raise TaskError('接口响应过大')
        result = json.loads(raw)
    except TaskError:
        raise
    except Exception:
        raise TaskError('网络请求或响应解析失败') from None
    if not isinstance(result, dict):
        raise TaskError('响应结构异常')
    if codes is not None and result.get('code') not in codes:
        raise TaskError('业务码未确认成功；请核对账号状态和接口')
    return result

def data(result):
    if 'code' in result and result['code'] not in (200, 2000):
        raise TaskError('查询业务码失败')
    value = result.get('data')
    if not isinstance(value, dict):
        raise TaskError('查询缺少有效数据')
    return value

def parse_account(line, reserve):
    try:
        a = json.loads(line)
        if not isinstance(a, dict):
            raise ValueError
        if isinstance(a.get('userid'), int) and not isinstance(a['userid'], bool):
            a['userid'] = str(a['userid'])
        for field in ('token', 'userid', 'device_id'):
            if not isinstance(a.get(field), str) or not a[field].strip() or any(c in a[field] for c in '\r\n'):
                raise ValueError
        a = dict(a)
        if reserve:
            for field in ('province', 'city'):
                if not isinstance(a.get(field), str) or not a[field].strip():
                    raise ValueError
            lat, lng = float(a['lat']), float(a['lng'])
            if not math.isfinite(lat) or not math.isfinite(lng) or not -90 <= lat <= 90 or not -180 <= lng <= 180:
                raise ValueError
            a['lat'], a['lng'] = str(lat), str(lng)
            a['item_codes'] = a.get('item_codes', DEFAULT_ITEMS)
            if not isinstance(a['item_codes'], list) or not a['item_codes'] or any(not isinstance(i, str) or not i.isdigit() for i in a['item_codes']):
                raise ValueError
            if a.get('reserve_rule', 0) not in (0, 1):
                raise ValueError
        return a
    except Exception:
        raise TaskError('账号配置错误：核对 JSON、凭据、设备标识及申购字段') from None

def headers(a, version):
    h = {'Content-Type': 'application/json', 'Accept': 'application/json',
         'MT-Token': a['token'], 'userId': a['userid'], 'MT-Device-ID': a['device_id'],
         'MT-APP-Version': version, 'MT-Bundle-ID': 'com.moutai.mall',
         'MT-Network-Type': 'WIFI', 'MT-User-Tag': '0',
         'User-Agent': 'iOS;16.3;Apple;?unrecognized?',
         'MT-Info': '028e7f96f6369cafe1d105579c5b9377',
         'MT-R': 'clips_OlU6TmFRag5rCXwbNAQ/Tz1SKlN8THcecBp/HGhHdw==',
         'MT-Request-ID': str(time.time_ns()), 'MT-K': str(int(time.time()*1000))}
    for field in ('lat', 'lng'):
        if field in a:
            h['MT-' + field.capitalize()] = str(a[field])
    return h

def identity(result, a):
    d = result.get('data')
    if not isinstance(d, dict):
        return
    for key in ('nickname', 'nickName', 'username', 'displayName', 'userId', 'uid'):
        value = d.get(key)
        if isinstance(value, (str, int)) and str(value):
            text = str(value)
            # 不将凭据、手机号、设备标识混入身份日志。
            for secret in (a.get('token'), a.get('device_id'), a.get('mobile')):
                if secret:
                    text = text.replace(str(secret), '[已脱敏]')
            text = re.sub(r'(?<!\d)1[3-9]\d{9}(?!\d)', '[手机号已脱敏]', text)
            log('官方账号身份：' + text.replace('\n', ' ').replace('\r', ' '))
            return

def choose_shop(a, shops, directory, item):
    available = []
    for shop in shops:
        sid = str(shop.get('shopId', ''))
        info = directory.get(sid, {})
        inventories = [i.get('inventory', 0) for i in shop.get('items', []) if str(i.get('itemId')) == item]
        if not inventories:
            continue
        if a.get('reserve_rule', 0) == 1:
            if info.get('provinceName') != a['province'] or info.get('cityName') != a['city']:
                continue
            count = max(float(n) for n in inventories)
            if count > 0:
                available.append((-count, sid))
        elif info and max(float(n) for n in inventories) > 0:
            distance = (float(a['lat'])-float(info['lat']))**2 + (float(a['lng'])-float(info['lng']))**2
            available.append((distance, sid))
    if not available:
        raise TaskError('当前商品没有可申购门店，不认定业务成功')
    return min(available)[1]

def reservation(a, h, session, shop, item):
    try:
        from Crypto.Cipher import AES
        from Crypto.Util.Padding import pad
    except ImportError:
        raise TaskError('缺少 pycryptodome；请在青龙依赖管理安装') from None
    params = {'itemInfoList': [{'count': 1, 'itemId': item}],
              'sessionId': int(session), 'userId': a['userid'], 'shopId': shop}
    encrypted = AES.new(b'qbhajinldepmucsonaaaccgypwuvcjaa', AES.MODE_CBC, b'2018534749963515').encrypt(pad(json.dumps(params).encode(), 16))
    params['actParam'] = base64.b64encode(encrypted).decode()
    del params['userId']
    return request(APP + '/xhr/front/mall/reservation/add', h, params, codes=(2000,))

def energy(a, h):
    h = dict(h)
    h['Cookie'] = 'MT-Device-ID-Wap=' + quote(a['device_id'], safe='') + '; MT-Token-Wap=' + quote(a['token'], safe='') + '; YX_SUPPORT_WEBP=1'
    return request(H5 + '/game/isolationPage/getUserEnergyAward', h, {}, codes=(200,))

def notify(body, dry):
    if not enabled('QINGLONG_NOTIFY'):
        log('⏭️ 通知：全局开关已关闭')
        return 'disabled'
    if dry:
        log('⏭️ 通知：断网预演仅展示脱敏总结：' + body)
        return 'dry-run-local'
    paths = []
    if os.getenv('QINGLONG_NOTIFY_DIR'):
        paths.append(Path(os.environ['QINGLONG_NOTIFY_DIR']) / 'notify.py')
    paths.extend([Path(__file__).parent / 'notify.py', Path('/ql/data/scripts/notify.py'), Path('/ql/scripts/notify.py')])
    # 在子进程加载青龙通知，超时或失败不影响业务退出码，也不输出通知内部日志。
    code = "import importlib.util,sys; s=importlib.util.spec_from_file_location('notify',sys.argv[1]); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); m.send(sys.argv[2],sys.argv[3])"
    for path in paths:
        if path.is_file():
            try:
                r = subprocess.run([sys.executable, '-c', code, str(path), TITLE, body], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, check=False)
                if r.returncode == 0:
                    log('✅ 通知已提交')
                    return 'sent'
            except Exception:
                pass
    # 标准安装的 notify 模块与 JS 通知兼容路径。
    try:
        spec = importlib.util.find_spec('notify')
        if spec and spec.origin:
            r = subprocess.run([sys.executable, '-c', code, spec.origin, TITLE, body], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
            if r.returncode == 0:
                return 'sent'
    except Exception:
        pass
    dirs = [Path('/ql/data/scripts'), Path('/ql/scripts')]
    if os.getenv('QINGLONG_NOTIFY_DIR'):
        dirs.insert(0, Path(os.environ['QINGLONG_NOTIFY_DIR']))
    for directory in dirs:
        path = directory / 'sendNotify.js'
        if path.is_file():
            try:
                r = subprocess.run(['node', '-e', "Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>process.exit(1))", str(path), TITLE, body], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
                if r.returncode == 0:
                    return 'sent'
            except Exception:
                pass
    log('⚠️ 通知不可用或发送失败；保留业务退出码')
    return 'unavailable'

def main():
    started = time.monotonic()
    dry = enabled('IMAOTAI_DRY_RUN', '0')
    reserve, award = enabled('IMAOTAI_RESERVE', '0'), enabled('IMAOTAI_ENERGY')
    lines = [line.strip() for line in os.getenv('IMAOTAI_ACCOUNTS', '').splitlines() if line.strip()]
    log('========== ' + TITLE + ' ==========')
    log(f'开始时间：{dt.datetime.now():%Y-%m-%d %H:%M:%S}；模式：{"断网预演" if dry else "正式"}；账号数：{len(lines)}')
    totals = {'total': 0, 'success': 0, 'alreadyComplete': 0, 'skipped': 0, 'failed': 0}
    results = []
    config_error = not lines or not (reserve or award)
    if config_error:
        log('❌ 配置错误：需要账号且至少启用一项任务')
    _ql_human_log.account_plan(lines)
    for number, line in enumerate(lines, 1):
        begin = time.monotonic()
        stats = dict.fromkeys(totals, 0)
        stage_number = 0
        def stage(name, action):
            nonlocal stage_number
            stage_number += 1
            clock = time.monotonic()
            stats['total'] += 1
            log(f'账号 {number} 阶段 {stage_number}：{name}')
            try:
                value = action()
                stats['success'] += 1
                log(f'✅ 账号 {number} 阶段 {stage_number}：{name} {"预演通过（未执行）" if dry else "成功"}；耗时 {time.monotonic()-clock:.2f} 秒')
                return value
            except Exception as exc:
                stats['failed'] += 1
                message = str(exc) if isinstance(exc, TaskError) else '结构或运行异常（敏感细节已隐藏）'
                log(f'❌ 账号 {number} 阶段 {stage_number}：{message}；耗时 {time.monotonic()-clock:.2f} 秒')
                return None
        a = stage('解析账号配置', lambda: parse_account(line, reserve))
        if a and not config_error:
            if dry:
                if reserve:
                    stage('查询版本、场次及门店（不联网）', lambda: True)
                    for item in a['item_codes']:
                        stage('商品 ' + item + ' 选店及 AES 申购计划（不提交）', lambda: True)
                        if award:
                            stage('领取耐力计划（不提交）', lambda: True)
                elif award:
                    stage('领取耐力计划（不提交）', lambda: True)
                log('DRY_RUN_OK：仅验证配置和执行计划，不代表真实业务成功')
            else:
                def version_lookup():
                    result = request('https://itunes.apple.com/cn/lookup?id=1600482450')
                    v = result['results'][0]['version']
                    if not isinstance(v, str) or not re.fullmatch(r'\d+(?:\.\d+)+', v):
                        raise TaskError('应用版本数据异常')
                    return v
                version = stage('查询应用版本', version_lookup)
                if version:
                    h = headers(a, version)
                    context = None
                    if reserve:
                        def query():
                            midnight = int(dt.datetime.combine(dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date(), dt.time(), tzinfo=dt.timezone(dt.timedelta(hours=8))).timestamp()*1000)
                            session = data(request(STATIC + f'/index/session/get/{midnight}'))['sessionId']
                            resource_headers = {k: v for k, v in h.items() if k not in ('MT-Token', 'userId', 'current_session_id')}
                            resource_headers.update({'X-Requested-With': 'XMLHttpRequest', 'Referer': H5 + '/gux/game/main?appConfig=2_1_2', 'Origin': H5, 'Client-User-Agent': 'iOS;16.0.1;Apple;iPhone 14 ProMax', 'Accept-Language': 'zh-CN,zh-Hans;q=1'})
                            resource = data(request(STATIC + '/resource/get', resource_headers))['mtshops_pc']['url']
                            directory = request(resource)
                            return session, midnight, directory
                        context = stage('查询场次与门店资源', query)
                    if context:
                        session, midnight, directory = context
                        h['current_session_id'] = str(session)
                        for item in a['item_codes']:
                            def buy(item=item):
                                url = STATIC + '/shop/list/slim/v3/' + '/'.join(quote(str(x), safe='') for x in (session, a['province'], item, midnight))
                                shops = data(request(url))['shops']
                                shop = choose_shop(a, shops, directory, item)
                                result = reservation(a, h, session, shop, item)
                                identity(result, a)
                                return True
                            stage('商品 ' + item + ' 选店与申购（非中签结果）', buy)
                            if award:
                                time.sleep(20)
                                stage('领取耐力', lambda: claim(a, h))
                    elif award:
                        stage('领取耐力', lambda: claim(a, h))
        for key in totals:
            totals[key] += stats[key]
        passed = stats['failed'] == 0 and not config_error
        results.append({'account': number, 'status': 'dry-run' if passed and dry else 'success' if passed else 'failure', **stats})
        log(f'账号 {number} 统计：总任务 {stats["total"]}，成功 {stats["success"]}，已完成 {stats["alreadyComplete"]}，跳过 {stats["skipped"]}，失败 {stats["failed"]}；耗时 {time.monotonic()-begin:.2f} 秒')
    failed = sum(r['status'] == 'failure' for r in results)
    success = len(results) - failed
    exit_code = 1 if config_error or failed else 0
    status = 'configuration-error' if config_error else 'partial-failure' if failed and success else 'failure' if failed else 'dry-run' if dry else 'success'
    body = f'状态：{status}；账号总数 {len(lines)}，成功 {success}，失败 {failed}；子任务成功 {totals["success"]}，失败 {totals["failed"]}'
    log('----------------------------------------')
    log(body)
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    notification = notify((body + "\n" + _ql_run_footer), dry)
    log(f'完成时间：{dt.datetime.now():%Y-%m-%d %H:%M:%S}；总耗时 {time.monotonic()-started:.2f} 秒；最终状态 {status}；通知 {notification}')
    _ql_log_print('TASK_SUMMARY=' + json.dumps({'task': TITLE, 'mode': 'dry-run' if dry else 'live', 'status': status, 'accounts': len(lines), 'success': success, 'failed': failed, 'tasks': totals, 'results': results, 'notification': notification, 'exitCode': exit_code}, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return exit_code

def claim(a, h):
    result = energy(a, h)
    identity(result, a)
    return True

if __name__ == '__main__':
    sys.exit(main())
