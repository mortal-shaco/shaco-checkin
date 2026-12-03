#!/usr/bin/env python3
# name: B站每日任务
# cron: 6 2 * * *
# new Env("B站每日任务")
# 来源: CN-Grace/QinglongScripts / Bilibili.py
# 上游版本: a40a2b080e0160bd8e0b0b807081115537b87153
# SPDX-License-Identifier: MIT
# License: MIT（任务提供的有效许可）；保留上游 Bilibili 每日任务署名。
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
"""独立 Bilibili 每日任务；配置获取和安全开关详见配套 contract.json。
BILIBILI_COOKIE 每个非空行一个完整 Cookie，保留字段值中的等号。
投币默认 0，点赞、分享和银瓜子兑换默认关闭；观看与漫画签到默认开启。
分享仅调用视频分享接口，不发布文字，不适用随机文本提供方。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = 'B站每日任务'
_QL_LOG_MODE_VARS = ('BILIBILI_DRY_RUN',)
_QL_LOG_SCHEMA = (('statistics',), ('',), ('accountCount',))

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


import datetime as dt
from fnmatch import fnmatchcase
import importlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

TITLE = "B站每日任务"
TZ = dt.timezone(dt.timedelta(hours=8))
API = "https://api.bilibili.com"
LIVE = "https://api.live.bilibili.com"
MANGA = "https://manga.bilibili.com"
LIMIT = 2 * 1024 * 1024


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


def stamp():
    return dt.datetime.now(TZ).strftime("%H:%M:%S")


def log(message):
    _ql_log_print(f"[{stamp()}] {message}", flush=True)


def flag(name, default=False):
    value = os.environ.get(name, "1" if default else "0").strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise TaskError(f"{name} 必须是布尔开关")


def integer(name, default, low, high):
    try:
        value = int(os.environ.get(name, str(default)))
    except ValueError:
        raise TaskError(f"{name} 必须是整数") from None
    if not low <= value <= high:
        raise TaskError(f"{name} 超出允许范围 {low} 至 {high}")
    return value


def parse_cookie(line, require_csrf=True):
    if any(ord(c) < 32 or ord(c) == 127 for c in line):
        raise TaskError("Cookie 包含非法控制字符")
    fields = {}
    for field in line.split(";"):
        if not field.strip():
            continue
        key, sep, value = field.strip().partition("=")
        if not sep or not key or not value:
            raise TaskError("Cookie 格式错误，需提供完整请求 Cookie")
        fields[key] = value
    if not fields.get("SESSDATA") or (require_csrf and not fields.get("bili_jct")):
        raise TaskError("Cookie 缺少 SESSDATA 或 bili_jct，请重新获取")
    return fields


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self, fields, dry=False):
        self.fields = fields
        self.dry = dry
        self.opener = urllib.request.build_opener(NoRedirect())

    def call(self, base, path, params=None, post=False, duplicate=False, already_codes=()):
        if self.dry:
            raise TaskError("离线模式禁止 HTTP")
        if base not in {API, LIVE, MANGA} or not path.startswith("/"):
            raise TaskError("禁止访问未授权域名")
        params = dict(params or {})
        if post and (base != MANGA or 'bili_jct' in self.fields):
            params.setdefault("csrf", self.fields["bili_jct"])
        encoded = urllib.parse.urlencode(params).encode()
        url = base + path
        if not post and params:
            url += "?" + encoded.decode()
        req = urllib.request.Request(url, data=encoded if post else None, headers={
            "Cookie": "; ".join(f"{k}={v}" for k, v in self.fields.items()),
            "User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com/",
            "Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded",
        })
        try:
            with self.opener.open(req, timeout=15) as response:
                raw = response.read(LIMIT + 1)
                if len(raw) > LIMIT:
                    raise TaskError("响应超过安全大小限制")
                result = json.loads(raw)
        except urllib.error.HTTPError as exc:
            raise TaskError(f"HTTP 请求失败，状态码 {exc.code}") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise TaskError("网络请求失败或超时") from None
        except (ValueError, UnicodeError):
            raise TaskError("响应不是有效 JSON") from None
        if not isinstance(result, dict) or type(result.get("code")) is not int:
            raise TaskError("响应缺少有效业务状态码")
        if result["code"] in already_codes or (duplicate and result.get("msg") == "clockin clockin is duplicate"):
            return {"already": True}
        if result["code"] != 0:
            raise TaskError(f"接口业务失败，代码 {result['code']}")
        return result.get("data")

    def nav(self):
        data = self.call(API, "/x/web-interface/nav")
        if not isinstance(data, dict) or data.get("isLogin") is not True:
            raise TaskError("登录状态无效，请更新 Cookie")
        if type(data.get("mid")) is not int or data["mid"] <= 0 or not isinstance(data.get("level_info"), dict):
            raise TaskError("账号资料字段缺失")
        if type(data.get("money")) not in (int, float):
            raise TaskError("硬币余额字段异常")
        return data

    def exp(self):
        data = self.call(API, "/x/member/web/exp/log", {"jsonp": "jsonp"})
        if not isinstance(data, dict) or not isinstance(data.get("list"), list):
            raise TaskError("经验记录结构异常")
        today = dt.datetime.now(TZ).strftime("%Y-%m-%d")
        entries = [x for x in data["list"] if isinstance(x, dict) and str(x.get("time", "")).split(" ")[0] == today]
        if any(type(x.get("delta")) not in (int, float) for x in entries):
            raise TaskError("经验记录数值异常")
        return entries

    def popular(self):
        for path, params in [("/x/web-interface/popular", {"pn": 1, "ps": 6}),
                             ("/x/web-interface/ranking/v2", {"rid": 1, "type": "all"})]:
            try:
                data = self.call(API, path, params)
                videos = data.get("list") if isinstance(data, dict) else None
                if not isinstance(videos, list) or not any(isinstance(v, dict) and v.get("aid") for v in videos):
                    raise TaskError("视频列表为空或结构异常")
                log("视频来源请求成功：" + ("热门" if "popular" in path else "排行榜"))
                return [v for v in videos if isinstance(v, dict) and v.get("aid")]
            except TaskError as exc:
                log(f"⚠️ 视频来源失败：{exc}，尝试下一来源")
        raise TaskError("热门和排行榜均未获得有效视频")

    def follow_videos(self, uid, needed):
        data = self.call(API, "/x/relation/followings", {
            "vmid": uid, "pn": 1, "ps": 50, "order": "desc", "order_type": "attention"})
        if not isinstance(data, dict) or not isinstance(data.get("list"), list):
            raise TaskError("关注列表结构异常")
        videos = []
        for user in data["list"]:
            if not isinstance(user, dict) or not user.get("mid"):
                continue
            try:
                result = self.call(API, "/x/space/arc/search", {"mid": user["mid"], "pn": 1, "ps": 30, "tid": 0, "order": "pubdate", "keyword": ""})
                listing = result.get("list", {}).get("vlist") if isinstance(result, dict) else None
                if not isinstance(listing, list):
                    raise TaskError("投稿列表结构异常")
                videos.extend(v for v in listing[:2] if isinstance(v, dict) and v.get("aid"))
                log("关注 UP 主投稿读取成功")
            except TaskError as exc:
                log(f"⚠️ 投稿读取失败：{exc}，继续下一位 UP 主")
            if len(videos) >= needed:
                break
        return videos

    def region_videos(self):
        data = self.call(API, "/x/web-interface/dynamic/region", {"ps": 8, "rid": 1})
        archives = data.get("archives") if isinstance(data, dict) else None
        if not isinstance(archives, list):
            raise TaskError("分区视频回执结构异常")
        return [video for video in archives if isinstance(video, dict) and video.get("aid")]

    def vip_rewards(self, vip_type):
        if type(vip_type) not in (int, str) or not re.fullmatch(r'[0-9]+', str(vip_type)):
            raise TaskError("未能验证会员类型，未提交权益请求")
        data = self.call(API, "/x/vip/privilege/my")
        privileges = data.get("list") if isinstance(data, dict) else None
        if not isinstance(privileges, list) or any(not isinstance(item, dict) for item in privileges):
            raise TaskError("会员权益回执结构异常")
        candidates = {int(item['type']) for item in privileges
                      if type(item.get('state')) in (int, str) and str(item['state']) == '0'
                      and type(item.get('vip_type')) in (int, str) and str(item['vip_type']) == str(vip_type)
                      and type(item.get('type')) in (int, str) and re.fullmatch(r'[0-9]+', str(item['type']))}
        for entitlement in sorted(candidates):
            self.call(API, "/x/vip/privilege/receive", {"type": entitlement}, post=True)
        log(f"🎁 已确认领取 {len(candidates)} 项可用会员权益")
        return {"already": not candidates}


def identity(value):
    # 官方非凭据昵称和公开 UID 按原值显示；去除日志控制字符。
    return "".join(c for c in str(value) if ord(c) >= 32 and ord(c) != 127)


def account(index, line, config, dry):
    started = time.monotonic()
    stats = dict(total=0, success=0, alreadyComplete=0, skipped=0, failed=0)
    state = {}

    def stage(name, fn=None, enabled=True):
        stats["total"] += 1
        number = stats["total"]
        tick = time.monotonic()
        log(f"账号 {index} 阶段 {number}：{name} 开始")
        try:
            if not enabled:
                stats["skipped"] += 1
                log("⏭️ 未启用或前置条件未满足")
                return None
            if dry:
                stats["skipped"] += 1
                log("⏭️ DRY_RUN：离线检查通过，不请求、不变更账户")
                return None
            result = fn()
            already = isinstance(result, dict) and result.get("already") is True
            stats["alreadyComplete" if already else "success"] += 1
            log("☑️ 已完成" if already else "✅ 接口业务结果验证成功")
            return result
        except TaskError as exc:
            stats["failed"] += 1
            log(f"❌ {exc}")
        except Exception:
            stats["failed"] += 1
            log("❌ 返回字段异常或执行失败（已隐藏异常原文）")
        finally:
            log(f"账号 {index} 阶段 {number}：{name} 耗时 {time.monotonic() - tick:.2f} 秒")
        return None

    try:
        needs_csrf = not config["migrated"] or any(config[key] for key in ("watch", "share", "coins", "silver", "vip"))
        fields = parse_cookie(line, require_csrf=needs_csrf)
        client = Client(fields, dry)
    except TaskError as exc:
        stats.update(total=1, failed=1)
        log(f"账号 {index} 配置失败：{exc}")
    else:
        nav = stage("验证登录及账号资料", client.nav)
        ready = dry or nav is not None
        if nav:
            log(f"账号 {index} 昵称：{identity(nav.get('uname', ''))}；UID：{identity(nav['mid'])}；硬币：{nav.get('money', 0)}")
        stage("直播签到", lambda: client.call(LIVE, "/xlive/web-ucenter/v1/sign/DoSign", already_codes=(1011040,)),
              ready and config["live"])
        stage("漫画签到", lambda: client.call(MANGA, "/twirp/activity.v1.Activity/ClockIn", {"platform": "android"}, True, True), ready and config["manga"])
        def selected_videos():
            if config['migrated']:
                if config['coin_type'] == 1:
                    try:
                        preferred = client.follow_videos(nav['mid'], 8)
                        if preferred:
                            return preferred
                    except TaskError:
                        log('⚠️ 关注视频来源不可用，改用分区视频')
                try:
                    if regional := client.region_videos():
                        return regional
                except TaskError:
                    log('⚠️ 分区视频来源不可用，改用热门视频')
            return client.popular()

        videos = stage("查询视频来源", selected_videos, ready and (config["watch"] or config["share"] or config["coins"] > 0))
        entries = stage("今日经验记录", client.exp, ready)
        stage("领取会员权益", lambda: client.vip_rewards(nav.get('vipType')), ready and config["vip"])

        def coins():
            if entries is None or nav is None or videos is None:
                raise TaskError("无法核实已投币数、余额或视频来源，停止支出")
            done = sum(max(0, int(x["delta"] // 10)) for x in entries if x.get("reason") == "视频投币奖励")
            need = max(0, config["coins"] - done)
            log(f"今日已投币 {done}，目标 {config['coins']}，还需 {need}")
            if not need:
                return {"already": True}
            if not isinstance(nav.get("money"), (int, float)) or nav["money"] < need:
                raise TaskError("硬币余额不足，未完成投币目标")
            candidates = list(videos)
            if config["coin_type"] == 1 and not config["migrated"]:
                try:
                    following = client.follow_videos(nav["mid"], need)
                    candidates.extend(following)
                    if not following:
                        log("⚠️ 关注投稿为空，使用热门和排行榜候选")
                except TaskError as exc:
                    log(f"⚠️ 关注来源失败：{exc}，使用热门和排行榜候选")
            seen = set()
            for video in reversed(candidates):
                aid = video.get("aid")
                if not aid or aid in seen:
                    continue
                seen.add(aid)
                try:
                    client.call(API, "/x/web-interface/coin/add", {"aid": aid, "multiply": 1, "select_like": int(config["like"]), "cross_domain": "true"}, True)
                except TaskError as exc:
                    if str(exc) == "接口业务失败，代码 34005":
                        log("☑️ 此视频投币额度已满，继续下一视频")
                        continue
                    raise
                need -= 1
                log(f"✅ 已验证投币 1 个，剩余目标 {need}")
                if not need:
                    return {}
            raise TaskError("候选视频不足，投币目标未完成")

        stage("按目标投币（可选点赞）", coins, ready and config["coins"] > 0)

        def video_action(share=False):
            if not videos:
                raise TaskError("没有可用视频")
            video = videos[0]
            if share:
                return client.call(API, "/x/web-interface/share/add", {"aid": video["aid"]}, True)
            cid = video.get("cid")
            if not cid:
                detail = client.call(API, "/x/web-interface/view", {"aid": video["aid"]})
                cid = detail.get("cid") if isinstance(detail, dict) else None
            if not cid:
                raise TaskError("未获取到有效视频 cid")
            return client.call(API, "/x/v2/history/report", {"aid": video["aid"], "cid": cid, "progres": 300}, True)

        stage("上报视频观看进度 300 秒", video_action, ready and config["watch"])
        stage("分享视频", lambda: video_action(True), ready and config["share"])
        stage("银瓜子兑换硬币", lambda: client.call(LIVE, "/xlive/revenue/v1/wallet/silver2coin", {}, True), ready and config["silver"])

        def balances():
            data = client.call(LIVE, "/pay/v1/Exchange/getStatus")
            if not isinstance(data, dict) or any(type(data.get(k)) not in (int, float, str) for k in ("coin", "gold", "silver")):
                raise TaskError("直播余额结构异常")
            values = {k: float(data[k]) for k in ("coin", "gold", "silver")}
            log(f"直播硬币 {values['coin']}；金瓜子 {values['gold']}；银瓜子 {values['silver']}")
            return values

        stage("查询直播余额", balances, ready)

        def experience():
            fresh = client.nav()
            records = client.exp()
            current = fresh["level_info"].get("current_exp")
            if type(current) not in (int, float):
                raise TaskError("当前经验字段异常")
            today = sum(x["delta"] for x in records)
            days = math.ceil(max(0, 28800 - current) / today) if today > 0 else "未知"
            log(f"今日经验 {today}；当前经验 {current}；预计达到六级还需 {days} 天；硬币 {fresh.get('money', 0)}")
            return {"todayExp": today, "currentExp": current, "upgradeDays": days}

        state = stage("经验及升级天数统计", experience, ready) or {}
    stats["elapsedSeconds"] = round(time.monotonic() - started, 2)
    log(f"账号 {index} 统计：总任务 {stats['total']}，成功 {stats['success']}，已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，失败 {stats['failed']}，耗时 {stats['elapsedSeconds']} 秒")
    return {"index": index, "status": "failed" if stats["failed"] else ("dry-run" if dry else "success"), "statistics": stats, "experience": state}


def notify_summary(body, dry):
    value = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower() or "auto"
    if value in {"0", "false", "no", "off"}:
        return "已关闭"
    if value == 'auto' and 'QINGLONG_NOTIFY_SCRIPTS' in os.environ:
        patterns = re.split(r'[,;\s]+', os.environ['QINGLONG_NOTIFY_SCRIPTS'])
        names = ('ca4e1c75a27952c1', TITLE, 'bilibili.py', 'scripts/bilibili.py',
                 '356ce64d45cd5e6e', 'polymerization.js', 'scripts/polymerization.js')
        if not any(fnmatchcase(name, pattern) for name in names for pattern in patterns if pattern):
            return '未选中'
    if dry:
        # 通知模块也可能联网；离线预演仅生成通知正文，不加载或调用传输。
        log("离线通知摘要：" + body)
        return "离线预演已生成摘要，未发送"
    try:
        try:
            module = importlib.import_module("notify")
        except ImportError:
            paths = []
            if os.environ.get("QINGLONG_NOTIFY_DIR"):
                paths.append(Path(os.environ["QINGLONG_NOTIFY_DIR"]) / "notify.py")
            paths.extend([Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")])
            path = next((p for p in paths if p.is_file()), None)
            if path is None:
                log("⚠️ 未找到青龙 notify.py；保留业务退出码")
                return "不可用"
            spec = importlib.util.spec_from_file_location("qinglong_notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        module.send(TITLE, body)
        return "已发送"
    except Exception:
        log("⚠️ 通知发送失败（隐藏异常原文）；保留业务退出码")
        return "失败"


def legacy_rows():
    for line in os.getenv('DAILY_ACCOUNTS', '').splitlines():
        group, separator, payload = line.partition('|')
        if separator and group.strip().upper() == 'BILIBILI':
            yield payload.strip()


def option_enabled(value):
    return value in (True, 1, '1', '是', 'true')


def optional_coins(value):
    try:
        return min(max(int(float(value)), 0), 5)
    except (ValueError, TypeError, OverflowError):
        return 0


def read_accounts(dedicated, legacy):
    accounts = {}
    for line in os.getenv('BILIBILI_COOKIE', '').splitlines():
        if not line.strip():
            continue
        try:
            token = parse_cookie(line.strip())['SESSDATA']
        except TaskError:
            token = object()
        accounts.setdefault(token, (line.strip(), dedicated.copy()))
    if legacy:
        try:
            options = json.loads(os.getenv('DAILY_OPTIONS') or '{}')
            settings = options.get('BILIBILI', {}) if isinstance(options, dict) else None
            if not isinstance(settings, dict) or any(re.search(r'cookie|token|password|phone|url', key, re.I) for key in settings):
                raise TaskError('旧 B 站选项须为不含凭据的对象')
            for row in legacy:
                account = json.loads(row) if row.startswith('{') else {'cookie': row}
                if not isinstance(account, dict):
                    raise TaskError('旧 B 站账号须为 Cookie 或 JSON 对象')
                values = {**settings, **account}
                if values.get('proxy'):
                    raise TaskError('旧 B 站代理字段未实现，请删除该字段')
                cookie = values.get('cookie')
                if not isinstance(cookie, str):
                    raise TaskError('旧 B 站账号缺少 Cookie')
                token = parse_cookie(cookie, require_csrf=False)['SESSDATA']
                legacy_config = {'manga': True, 'live': True, 'migrated': True, 'like': True,
                                 'watch': option_enabled(values.get('watch')), 'share': option_enabled(values.get('share')),
                                 'silver': option_enabled(values.get('silver2coin')), 'vip': option_enabled(values.get('vip_reward')),
                                 'coins': optional_coins(values.get('coin_num')), 'coin_type': 1 if values.get('coin_type') in (1, '1') else 2}
                if token in accounts:
                    previous_cookie, current = accounts[token]
                    for key in ('watch', 'share', 'silver', 'vip', 'manga', 'live'):
                        current[key] = current[key] or legacy_config[key]
                    if legacy_config['coins'] > current['coins']:
                        current.update(coins=legacy_config['coins'], coin_type=legacy_config['coin_type'], like=legacy_config['like'])
                    elif legacy_config['coins'] and legacy_config['coins'] == current['coins']:
                        current['like'] = True
                    if 'bili_jct' not in parse_cookie(previous_cookie, require_csrf=False) and 'bili_jct' in parse_cookie(cookie, require_csrf=False):
                        accounts[token] = cookie.strip(), current
                else:
                    accounts[token] = cookie.strip(), legacy_config
        except (ValueError, RecursionError):
            raise TaskError('旧 B 站账号或选项 JSON 格式无效') from None
    return list(accounts.values())


def main():
    start = time.monotonic()
    started = dt.datetime.now(TZ).isoformat(timespec="seconds")
    log(f"========== {TITLE} ==========；开始时间 {started}")
    lines = []
    results = []
    dry = False
    config_error = False
    try:
        legacy = list(legacy_rows())
        dry = flag("BILIBILI_DRY_RUN") if "BILIBILI_DRY_RUN" in os.environ else bool(legacy and os.getenv('DAILY_DRY_RUN') == '1')
        config = {
            "coins": integer("BILIBILI_COIN_NUM", 0, 0, 5),
            "coin_type": integer("BILIBILI_COIN_TYPE", 1, 1, 2),
            "manga": flag("BILIBILI_MANGA", True), "watch": flag("BILIBILI_WATCH", True),
            "share": flag("BILIBILI_SHARE"), "like": flag("BILIBILI_SELECT_LIKE"),
            "silver": flag("BILIBILI_SILVER2COIN"),
            "vip": flag("BILIBILI_VIP_REWARD"), "live": flag("BILIBILI_LIVE_SIGN"), "migrated": False,
        }
        lines = read_accounts(config, legacy)
        log(f"运行模式：{'离线预演' if dry else '实际执行'}；账号数量：{len(lines)}")
        if not lines:
            raise TaskError("必须设置 BILIBILI_COOKIE，每个非空行一个账号")
        _ql_human_log.account_plan(lines)
        for index, (line, settings) in enumerate(lines, 1):
            results.append(account(index, line, settings, dry))
            log(f"📊 账号进度 {index}/{len(lines)} ({index / len(lines):.1%})")
    except TaskError as exc:
        config_error = True
        log(f"❌ 配置错误：{exc}")
    failed = sum(r["status"] == "failed" for r in results)
    passed = len(results) - failed
    exit_code = 1 if config_error or failed else 0
    status = "configuration-error" if config_error else ("partial-failure" if failed and passed else "failure" if failed else "dry-run" if dry else "success")
    totals = {k: sum(r["statistics"][k] for r in results) for k in ("total", "success", "alreadyComplete", "skipped", "failed")}
    body = f"状态 {status}；账号总数 {len(lines)}，成功/预演通过 {passed}，失败 {failed}；配置错误 {int(config_error)}；子任务 {json.dumps(totals, ensure_ascii=False)}"
    _ql_run_footer, _ = random_text(dry_run=dry or config_error, timeout=3.0)
    notification = notify_summary((body + "\n" + _ql_run_footer), dry)
    finish = dt.datetime.now(TZ).isoformat(timespec="seconds")
    log("----------------------------------------")
    log(body)
    log(f"总耗时 {time.monotonic() - start:.2f} 秒；完成时间 {finish}；通知状态 {notification}；最终状态 {status}")
    summary = {"task": TITLE, "status": status, "mode": "dry-run" if dry else "live", "accountCount": len(lines), "successCount": passed, "failureCount": failed, "configurationError": config_error, "statistics": totals, "accounts": results, "startedAt": started, "finishedAt": finish, "elapsedSeconds": round(time.monotonic() - start, 2), "notification": notification, "exitCode": exit_code}
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
