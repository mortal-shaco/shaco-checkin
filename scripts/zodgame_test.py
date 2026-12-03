#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: Zodgame签到与广告任务
# cron: 35 2 * * *
"""Zodgame 自动签到 + 广告任务（独立 HTTP 维护版）。
改造自 miaonai/zodgame-ql 的 zodgame-test.py、zodgame.py，原始说明：
 - zodgame.py (青龙签到脚本)
 - zodgame_checkin (GitHub Actions 版，含 Bux 广告任务)
纯 HTTP 实现，无需浏览器依赖。
ZODGAME_COOKIE：浏览器登录 https://zodgame.xyz 后，从开发者工具网络请求
复制该站请求的完整 Cookie 请求头值；每个非空行一个账号，不含 Cookie: 前缀。
ZODGAME_TASKS：all（默认）、sign 或 bux；保留每天 08:00 的签到和广告流程。
ZODGAME_DEBUG：兼容旧变量，仅输出脱敏诊断，绝不输出响应、URL 或 formhash。
ZODGAME_DRY_RUN=1：完全断网预演，通知仅生成摘要，不调用通知传输。
QINGLONG_NOTIFY=0：关闭通知；QINGLONG_NOTIFY_DIR 可指定青龙通知模块目录。

MIT License
Upstream attribution: miaonai/zodgame-ql (MIT).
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
import datetime
import contextlib
import io
import multiprocessing
import html
import importlib.util
import json
import os
import re
import sys
import time

# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request


_QL_LOG_TITLE = 'Zodgame签到与广告任务'
_QL_LOG_MODE_VARS = ('ZODGAME_DRY_RUN',)
_QL_LOG_SCHEMA = (('steps',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from http.cookiejar import Cookie, CookieJar
from pathlib import Path

BASE = 'https://zodgame.xyz'
TITLE = 'Zodgame签到与广告任务'
TIMEOUT = 30
LIMIT = 2 * 1024 * 1024
OFF = {'0', 'false', 'no', 'off'}


class TaskError(Exception):
    pass


def log(message):
    _ql_log_print(f'[{datetime.datetime.now():%H:%M:%S}] {message}', flush=True)


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.inputs, self.links, self.refresh = {}, [], []
        self.anchor = None
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'input' and a.get('name'):
            self.inputs[a['name']] = a.get('value', '')
        if tag == 'strong' and 'vwmy' in a.get('class', '').split():
            self.own_name = True
        if tag == 'a':
            if getattr(self, 'own_name', False):
                a['class'] = a.get('class', '') + ' vwmy'
            self.anchor = [a, '']
        if tag == 'meta' and a.get('http-equiv', '').lower() == 'refresh':
            self.refresh.append(a.get('content', ''))

    def handle_data(self, data):
        if self.anchor is not None:
            self.anchor[1] += data

    def handle_endtag(self, tag):
        if tag == 'strong':
            self.own_name = False
        if tag == 'a' and self.anchor is not None:
            self.links.append(self.anchor)
            self.anchor = None


def safe_url(path, base=BASE + '/'):
    url = urllib.parse.urljoin(base, html.unescape(path))
    p = urllib.parse.urlsplit(url)
    if p.scheme != 'https' or p.hostname != 'zodgame.xyz' or p.port not in (None, 443) or p.username or p.password:
        raise TaskError('拒绝非本站 HTTPS 地址，防止凭据外发')
    return url


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        safe_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def parse_cookie(line):
    values = {}
    for part in line.split(';'):
        part = part.strip()
        if not part:
            continue
        key, sep, value = part.partition('=')
        if not sep or not re.fullmatch(r'[!#$%&\'*+\-.^_`|~0-9a-zA-Z]+', key.strip()) or not value.strip():
            raise TaskError('Cookie 格式错误，请复制完整请求头值')
        if any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise TaskError('Cookie 含非法控制字符')
        values[key.strip()] = value.strip()
    if not values:
        raise TaskError('Cookie 为空')
    return values


class Client:
    def __init__(self, cookies):
        jar = CookieJar()
        for name, value in cookies.items():
            jar.set_cookie(Cookie(0, name, value, None, False, 'zodgame.xyz', False,
                                 False, '/', True, True, None, True, None, None, {}))
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), Redirect())

    def request(self, path, data=None, referer=None):
        if os.getenv('ZODGAME_DRY_RUN', '0').strip().lower() in {'1', 'true', 'yes', 'on'}:
            raise TaskError('断网预演禁止 HTTP')
        url = safe_url(path)
        headers = {'User-Agent': 'Mozilla/5.0 Chrome/131.0.0.0 Safari/537.36',
                   'Accept': 'text/html,application/xhtml+xml,*/*', 'Accept-Language': 'zh-CN,zh;q=0.9'}
        if referer:
            headers['Referer'] = safe_url(referer)
        payload = None
        if data is not None:
            headers.update({'Content-Type': 'application/x-www-form-urlencoded', 'Origin': BASE})
            payload = urllib.parse.urlencode(data).encode()
        try:
            with self.opener.open(urllib.request.Request(url, payload, headers), timeout=TIMEOUT) as response:
                if response.status != 200:
                    raise TaskError(f'HTTP 状态异常：{response.status}')
                raw = response.read(LIMIT + 1)
                if len(raw) > LIMIT:
                    raise TaskError('页面超过大小限制')
                charset = response.headers.get_content_charset() or 'utf-8'
                text = raw.decode(charset, errors='replace')
        except TaskError:
            raise
        except (urllib.error.URLError, OSError, ValueError, LookupError):
            raise TaskError('HTTP 请求失败或超时（已隐藏请求细节）') from None
        if any(s in text for s in ('Just a moment', 'cf-browser-verify', 'cf-challenge')):
            raise TaskError('Cloudflare 验证阻止访问')
        return text


def identity(page):
    for attrs, text in Page(page).links:
        href = attrs.get('href', '')
        if ('mod=space' in href and re.search(r'(?:[?&])uid=\d+', href)
                and ('vwmy' in attrs.get('class', '').split())):
            uid = re.search(r'(?:[?&])uid=(\d+)', href)[1]
            log('官方公开 UID：' + uid)
            name = text.strip()
            if name and not re.search(r'\d{11}', name) and not any(ord(c) < 32 for c in name):
                log('官方用户名：' + name)
            return


def sign(client, formhash):
    text = client.request('/plugin.php?id=dsu_paulsign:sign&operation=qiandao&infloat=1&inajax=1',
                          {'formhash': formhash, 'qdxq': 'shuai'})
    if '恭喜你签到成功' in text:
        return 'success', '签到成功'
    if '您今日已经签到，请明天再来' in text:
        return 'alreadyComplete', '今日已签到'
    raise TaskError('签到未返回已知业务成功提示')


def balance(text):
    for pattern in (r'点币[：:]\s*(\d+)', r'<li[^>]*>[^<]*点币[^<]*(\d+)', r'点币[：:][^<]*?(\d+)'):
        match = re.search(pattern, text)
        if match:
            log('当前点币余额：' + match[1])
            return
    log('⚠️ 页面未提供可识别的点币余额')


def bux_page(client):
    text = client.request('/plugin.php?id=jnbux')
    if not any(x in text for x in ('BUX广告点击赚积分', 'jnbux', '点币')):
        raise TaskError('广告页面不符合上游契约，不能判定已完成')
    return text


def advertisement(client, text, onclick):
    function = re.search(r'(openNewWindow[^\s(]*)\s*\(\s*\)', onclick)
    check = re.search(r"showWindow\(\s*['\"]check['\"]\s*,\s*(['\"])(.*?)\1\s*\)", onclick)
    if not function or not check:
        raise TaskError('广告任务动作结构变化')
    ad = re.search(r'function\s+' + re.escape(function[1]) +
                   r'\s*\(\s*\)\s*\{[^}]*?window\.open\(\s*([\'"])(.*?)\1', text, re.S)
    if not ad:
        raise TaskError('广告跳转地址解析失败')
    ad_url, check_url = safe_url(ad[2]), safe_url(check[2])
    page = client.request(ad_url, referer=BASE + '/plugin.php?id=jnbux')
    refresh = Page(page).refresh
    parsed = next((re.match(r'\s*(\d+)\s*;\s*url\s*=\s*(.+)', x, re.I) for x in refresh), None)
    if not parsed:
        raise TaskError('广告缺少观看完成更新地址')
    delay = int(parsed[1])
    if delay > 120:
        raise TaskError('广告等待时间异常')
    update = safe_url(parsed[2].strip().strip('\'"'), ad_url)
    log('广告页已加载，按服务端读秒等待')
    time.sleep(max(3, delay))
    client.request(update, referer=ad_url)
    log('观看完成更新请求已通过 HTTP 检查，等待奖励核验')
    time.sleep(2)
    for attempt in range(2):
        if attempt:
            time.sleep(3)
            log('重试领取结果核验 1/1')
        try:
            result = client.request(check_url, referer=ad_url)
        except TaskError:
            if not attempt:
                continue
            raise
        if '检查成功' in result or '积分已经加入' in result:
            time.sleep(2)
            return 'success', '广告领取成功'
        if 'BUX广告点击赚积分' not in result:
            break
    raise TaskError('广告奖励未返回已知到账提示')


def deliver_notification(summary, dry, footer):
    if os.getenv('QINGLONG_NOTIFY', '1').strip().lower() in OFF:
        return '已关闭'
    body = f"模式：{summary['mode']}；账号总数：{summary['accounts']}；成功：{summary['success']}；失败：{summary['failed']}；状态：{summary['status']}\n{footer}"
    if dry:
        log('断网预演通知摘要：' + body)
        return '断网预演已生成摘要，未传输'
    try:
        try:
            import notify as module
        except ImportError:
            paths = [Path(os.getenv('QINGLONG_NOTIFY_DIR', '/ql/data/scripts')) / 'notify.py',
                     Path('/ql/data/scripts/notify.py'), Path('/ql/scripts/notify.py')]
            path = next((p for p in paths if p.is_file()), None)
            if path is None:
                return '通知模块不可用'
            spec = importlib.util.spec_from_file_location('qinglong_notify', path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        module.send(TITLE, body)
        return '已发送'
    except Exception:
        return '通知发送失败（业务退出码保持不变）'


def notification_worker(summary, queue, footer):
    # 通知模块自身日志也不进入业务日志，避免第三方模块输出凭据。
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        queue.put(deliver_notification(summary, False, footer))


def notify(summary, dry, footer):
    if dry or os.getenv('QINGLONG_NOTIFY', '1').strip().lower() in OFF:
        return deliver_notification(summary, dry, footer)
    process = None
    try:
        context = multiprocessing.get_context('spawn')
        queue = context.Queue()
        process = context.Process(target=notification_worker, args=(summary, queue, footer))
        process.start()
        process.join(15)
        if process.is_alive():
            process.terminate()
            process.join(2)
            return '通知超时（业务退出码保持不变）'
        try:
            return queue.get(timeout=1)
        except Exception:
            return '通知进程失败（业务退出码保持不变）'
    except Exception:
        if process is not None and process.is_alive():
            process.terminate()
        return '通知不可用（业务退出码保持不变）'


def main():
    started = time.monotonic()
    dry = os.getenv('ZODGAME_DRY_RUN', '0').strip().lower() in {'1', 'true', 'yes', 'on'}
    lines = [s.strip() for s in os.getenv('ZODGAME_COOKIE', '').splitlines() if s.strip()]
    selection = os.getenv('ZODGAME_TASKS', 'all').strip().lower()
    log('=' * 48)
    log(TITLE + f' | 开始时间：{datetime.datetime.now():%Y-%m-%d %H:%M:%S}')
    log(f'模式：{"断网预演" if dry else "正式执行"}；账号数：{len(lines)}')
    summary = {'mode': 'dry-run' if dry else 'live', 'accounts': len(lines), 'success': 0,
               'failed': 0, 'steps': dict(total=0, success=0, alreadyComplete=0, skipped=0, failure=0)}
    configuration_error = not lines or selection not in {'all', 'sign', 'bux'}
    if configuration_error:
        log('❌ 配置错误：需要 ZODGAME_COOKIE，且 ZODGAME_TASKS 必须为 all/sign/bux')
    for index, line in enumerate(lines if not configuration_error else [], 1):
        acc_start = time.monotonic()
        counts = dict(total=0, success=0, alreadyComplete=0, skipped=0, failure=0)
        stage_no = 0
        def stage(label, action):
            nonlocal stage_no
            stage_no += 1
            counts['total'] += 1
            start = time.monotonic()
            log(f'账号 {index} | 阶段 {stage_no}：{label}')
            try:
                status, message = action()
                counts[status] += 1
                log(f'{"☑️" if status == "alreadyComplete" else "✅"} {message}；阶段耗时 {time.monotonic()-start:.2f}s')
                return True
            except Exception as exc:
                counts['failure'] += 1
                message = str(exc) if isinstance(exc, TaskError) else '内部处理失败（已隐藏异常细节）'
                log(f'❌ {message}；阶段耗时 {time.monotonic()-start:.2f}s')
                return False
        client, formhash = None, None
        def prepare():
            nonlocal client, formhash
            cookies = parse_cookie(line)
            if dry:
                return 'success', 'DRY_RUN_OK 参数解析通过，未访问网络'
            client = Client(cookies)
            text = client.request('/')
            identity(text)
            formhash = Page(text).inputs.get('formhash')
            if not formhash:
                raise TaskError('未获取 formhash，请重新登录更新 Cookie')
            return 'success', '会话页面与表单参数获取成功（不输出令牌）'
        ready = stage('参数与会话检查', prepare)
        if ready:
            if selection in {'all', 'sign'}:
                stage('每日签到', lambda: ('success', 'DRY_RUN_OK 签到流程预演，未提交') if dry else sign(client, formhash))
            if selection in {'all', 'bux'}:
                if dry:
                    stage('Bux 加入、观看、更新及领取', lambda: ('success', 'DRY_RUN_OK 广告流程预演，未改变账号状态'))
                    stage('点币余额查询', lambda: ('success', 'DRY_RUN_OK 余额查询预演'))
                else:
                    state = {}
                    def prepare_bux():
                        text = bux_page(client)
                        if '开始参与任务' in text:
                            client.request('/plugin.php?id=jnbux:jnbux&do=join&formhash=' + urllib.parse.quote(formhash), referer=BASE + '/plugin.php?id=jnbux')
                            time.sleep(1)
                            text = bux_page(client)
                            if '开始参与任务' in text:
                                raise TaskError('加入广告任务未得到页面确认')
                            log('首次加入广告任务已确认')
                        tasks = [attrs.get('onclick', '') for attrs, label in Page(text).links if label.strip() == '参与任务']
                        if '参与任务' in text and not tasks:
                            raise TaskError('页面存在任务但结构无法识别，不能判定全部完成')
                        if any(not task for task in tasks):
                            raise TaskError('广告动作缺失，不能判定全部完成')
                        state.update(text=text, tasks=tasks)
                        return ('success', f'发现 {len(tasks)} 个待完成广告任务') if tasks else ('alreadyComplete', '所有广告任务均已完成（有效广告页面无待办）')
                    if stage('Bux 页面及加入状态检查', prepare_bux):
                        for number, onclick in enumerate(state['tasks'], 1):
                            stage(f'广告 {number}/{len(state["tasks"])} 观看与领取', lambda onclick=onclick: advertisement(client, state['text'], onclick))
                    def read_balance():
                        balance(bux_page(client))
                        return 'success', '余额页面查询完成'
                    stage('点币余额查询', read_balance)
        else:
            counts['skipped'] += (2 if selection == 'all' else 1)
            counts['total'] += counts['skipped']
            log('⏭️ 会话准备失败，后续业务阶段跳过')
        failed = counts['failure'] > 0
        summary['failed' if failed else 'success'] += 1
        for key in counts:
            summary['steps'][key] += counts[key]
        log(f'账号 {index} 统计：总任务 {counts["total"]}，成功 {counts["success"]}，已完成 {counts["alreadyComplete"]}，跳过 {counts["skipped"]}，失败 {counts["failure"]}；耗时 {time.monotonic()-acc_start:.2f}s')
    exit_code = 1 if configuration_error or summary['failed'] else 0
    summary['status'] = 'configuration-error' if configuration_error else ('partial-failure' if summary['failed'] and summary['success'] else 'failure' if summary['failed'] else 'dry-run' if dry else 'success')
    footer, _ = random_text(dry_run=dry or configuration_error, timeout=3.0)
    summary['notification'] = notify(summary, dry, footer)
    summary['elapsedSeconds'] = round(time.monotonic() - started, 2)
    summary['finishTime'] = datetime.datetime.now().isoformat(timespec='seconds')
    log('-' * 48)
    log(f'最终任务统计：账号总数 {summary["accounts"]}，成功 {summary["success"]}，失败 {summary["failed"]}；子任务统计：{json.dumps(summary["steps"], ensure_ascii=False)}')
    log(f'完成时间：{summary["finishTime"]}；总耗时：{summary["elapsedSeconds"]}s；通知状态：{summary["notification"]}；最终状态：{summary["status"]}')
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer, flush=True)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
