# -*- coding: utf-8 -*-
# name: Yurifans 每日签到
# cron: 32 10 * * *
# @File         : yurifans.py
# @Time         : 2023/04/25 12:17
# @Author       : Cloudac7, Jckling
# @Deprecated   : 站点接入雷池 WAF 人机验证
# Maintained standalone adaptation of jckling/Daily-Bonus checkin/yurifans.py.
# MIT License
# Copyright notices and attribution from the supplied source are retained above.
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
"""独立签到。YURIFANS_ACCOUNTS 每个非空行是一个 JSON 对象，包含
email、password，可选 cookie、user_agent。旧 YURIFANS_EMAIL/PASSWORD 按行配对。
在 https://yuri.website 正常登录并通过人机验证后，可从浏览器开发者工具
Network 中该站请求取得 Cookie 与 User-Agent，填入对应账号。不要公开这些值。
仅显式配置 YURIFANS_COOKIE_CACHE 时读取旧缓存，不写入或删除缓存。
上游未声明 cron，本版选择每日 08:17。YURIFANS_DRY_RUN=1 完全断网。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import datetime
import fnmatch
import http.cookiejar
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


_QL_LOG_TITLE = 'Yurifans 每日签到'
_QL_LOG_MODE_VARS = ('YURIFANS_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), (), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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



BASE = 'https://yuri.website'
TITLE = 'Yurifans 每日签到'
CATALOG = 'b1ca5d9bad50645c'
TRUE = {'1', 'true', 'yes', 'on'}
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


def log(message):
    _ql_log_print(f'[{datetime.datetime.now():%H:%M:%S}] {message}', flush=True)


def accounts_from_env():
    raw = os.environ.get('YURIFANS_ACCOUNTS', '')
    if raw.strip():
        result = []
        for line in raw.splitlines():
            if not line.strip():
                continue
            try:
                account = json.loads(line)
                valid = isinstance(account, dict) and all(
                    isinstance(account.get(key), str) and account[key].strip()
                    for key in ('email', 'password'))
                valid = valid and all(isinstance(account.get(key, ''), str)
                                      for key in ('cookie', 'user_agent'))
                if not valid:
                    raise ValueError()
                if any(c in account.get('cookie', '') + account.get('user_agent', '')
                       for c in '\r\n'):
                    raise ValueError()
                result.append(account)
            except (ValueError, TypeError):
                result.append(None)
        return result
    emails = [line for line in os.environ.get('YURIFANS_EMAIL', '').splitlines() if line.strip()]
    passwords = [line for line in os.environ.get('YURIFANS_PASSWORD', '').splitlines() if line.strip()]
    if not emails or len(emails) != len(passwords):
        raise TaskError('凭据缺失或旧变量非空行数量不一致，请配置 YURIFANS_ACCOUNTS')
    return [dict(email=email, password=password) for email, password in zip(emails, passwords)]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Keep credentials and authorization on the original HTTPS origin.
        return None


class Client:
    def __init__(self, account):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            NoRedirect(), urllib.request.HTTPCookieProcessor(self.jar))
        self.headers = {
            'Accept': 'application/json, text/plain, */*',
            'Content-Type': 'application/x-www-form-urlencoded',
            'Origin': BASE, 'Referer': BASE + '/',
            'User-Agent': account.get('user_agent') or 'Mozilla/5.0 YurifansCheckin/1.0',
        }
        cookie = account.get('cookie', '')
        cache = os.environ.get('YURIFANS_COOKIE_CACHE', '')
        if cache and not cookie:
            try:
                with open(os.path.expanduser(cache), encoding='utf-8') as handle:
                    data = json.load(handle)
                cookies = data.get('cookies') if isinstance(data, dict) else data
                if isinstance(data, dict) and isinstance(data.get('user_agent'), str):
                    self.headers['User-Agent'] = data['user_agent']
                # A shared legacy cache contributes clearance only, never a login session.
                cookie = '; '.join(f"{item['name']}={item['value']}" for item in cookies
                                   if isinstance(item, dict)
                                   and str(item.get('name', '')).startswith('sl-')
                                   and isinstance(item.get('value'), str))
            except (OSError, ValueError, TypeError, KeyError):
                raise TaskError('旧 Cookie 缓存无法读取，请更新或取消 YURIFANS_COOKIE_CACHE') from None
        if cookie:
            from http.cookies import SimpleCookie
            parsed = SimpleCookie()
            try:
                parsed.load(cookie)
                if not parsed:
                    raise ValueError()
                for name, item in parsed.items():
                    self.jar.set_cookie(http.cookiejar.Cookie(
                        0, name, item.value, None, False, 'yuri.website', False,
                        False, '/', True, True, None, True, None, None, {}))
            except Exception:
                raise TaskError('Cookie 格式无效') from None
        if any('\r' in value or '\n' in value for value in self.headers.values()):
            raise TaskError('请求头格式无效')

    def request(self, path, fields=None, token=None, html=False):
        headers = dict(self.headers)
        if token:
            headers['Authorization'] = 'Bearer ' + token
        body = None if fields is None else urllib.parse.urlencode(fields).encode()
        request = urllib.request.Request(BASE + path, data=body, headers=headers)
        try:
            with self.opener.open(request, timeout=30) as response:
                payload = response.read(1024 * 1024 + 1)
                if response.status != 200 or len(payload) > 1024 * 1024:
                    raise TaskError('接口状态或响应大小异常')
        except urllib.error.HTTPError as error:
            raise TaskError(f'HTTP {error.code}，请核对凭据及 WAF 通行状态') from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise TaskError('网络连接失败或请求超时') from None
        if html:
            text = payload.decode('utf-8', errors='replace')
            if 'SafeLineChallenge' in text or 'wp-content' not in text:
                raise TaskError('站点验证未通过，请在浏览器取得有效通行 Cookie')
            return
        try:
            data = json.loads(payload)
        except (ValueError, UnicodeError):
            raise TaskError('接口未返回有效 JSON，可能需要更新通行 Cookie') from None
        if isinstance(data, dict) and (
                data.get('success') is False or data.get('error')
                or ('code' in data and data['code'] not in (0, 200, '0', '200', 'success'))):
            raise TaskError('接口返回业务错误，请核对凭据和接口状态')
        return data


def identity(data):
    for field in ('name', 'nickname', 'display_name', 'username'):
        value = data.get(field)
        if isinstance(value, str) and value:
            # Phone-like and email values are credential/contact data, not public names.
            if '@' not in value and not re.search(r'\+?\d[\d ()-]{6,}\d', value):
                log('官方账号名称 ' + json.dumps(value, ensure_ascii=False))


def mission_data(data):
    if not isinstance(data, dict) or not isinstance(data.get('mission'), dict):
        raise TaskError('签到状态结构异常')
    mission = data['mission']
    if 'date' not in mission or not isinstance(mission['date'], (str, int, float, type(None))):
        raise TaskError('签到日期字段缺失或异常')
    return mission


def print_points(mission):
    for key, label in (('credit', '今日奖励'), ('my_credit', '当前积分')):
        value = mission.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            log(f'{label} {value} 积分')
        elif isinstance(value, str) and re.fullmatch(r'-?\d+(?:\.\d+)?', value):
            log(f'{label} {value} 积分')


def run_account(account, dry, stats):
    client = None
    token = None
    for stage, title in enumerate(('检查站点与通行状态', '登录并验证账号', '查询每日签到', '执行签到并复核'), 1):
        start = time.monotonic()
        log(f'阶段 {stage}/4 {title}')
        try:
            if dry:
                stats['skipped'] += 1
                log(f'⏭️ 断网预演，阶段耗时 {time.monotonic() - start:.2f} 秒')
                continue
            if stage == 1:
                client = Client(account)
                client.request('/', html=True)
            elif stage == 2:
                # Require a fresh login cookie from this login request.
                for cookie in list(client.jar):
                    if cookie.name == 'b2_token':
                        client.jar.clear(cookie.domain, cookie.path, cookie.name)
                data = client.request('/wp-json/jwt-auth/v1/token',
                                      dict(username=account['email'], password=account['password']))
                if not isinstance(data, dict):
                    raise TaskError('登录响应结构异常')
                tokens = [cookie.value for cookie in client.jar if cookie.name == 'b2_token']
                if not tokens:
                    raise TaskError('登录失败，未取得 b2_token')
                token = tokens[-1]
                identity(data)
                user = client.request('/wp-json/b2/v1/getUserInfo', {'ref': 'null'}, token)
                if not isinstance(user, dict) or not user:
                    raise TaskError('登录态校验失败')
                identity(user)
            elif stage == 3:
                mission = mission_data(client.request('/wp-json/b2/v1/getUserMission',
                                                     {'count': 6, 'paged': 1}, token))
                already = bool(mission['date'])
                print_points(mission)
                if already:
                    log('☑️ 今日已签到')
            elif already:
                stats['alreadyComplete'] += 1
                log(f'☑️ 已完成，无需重复签到，阶段耗时 {time.monotonic() - start:.2f} 秒')
                continue
            else:
                client.request('/wp-json/b2/v1/userMission', {}, token)
                confirmed = mission_data(client.request('/wp-json/b2/v1/getUserMission',
                                                       {'count': 6, 'paged': 1}, token))
                if not confirmed['date']:
                    raise TaskError('签到后未能确认已签到状态')
                print_points(confirmed)
                log('✅ 签到成功，已复核签到状态')
            stats['success'] += 1
            log(f'✅ 阶段完成，耗时 {time.monotonic() - start:.2f} 秒')
        except Exception:
            stats['failure'] += 1
            stats['skipped'] += 4 - stage
            log(f'❌ 阶段失败，耗时 {time.monotonic() - start:.2f} 秒')
            raise


def notify(body, dry):
    switch = os.environ.get('QINGLONG_NOTIFY', 'auto').lower()
    selection = os.environ.get('QINGLONG_NOTIFY_SCRIPTS')
    names = (CATALOG, 'yurifans.py', 'candidate.py', 'scripts/yurifans.py', 'scripts/candidate.py')
    selected = selection is not None and any(
        fnmatch.fnmatch(name, pattern)
        for pattern in re.split(r'[,;\s]+', selection.strip()) if pattern for name in names)
    if switch in FALSE or (switch not in TRUE and not selected):
        return '已关闭或未选中'
    if dry:
        return '断网预演，已生成脱敏通知，跳过外部投递'
    locations = []
    configured = os.environ.get('QINGLONG_NOTIFY_DIR')
    if configured:
        locations.append(Path(configured))
    locations.extend((Path(__file__).resolve().parent, Path('/ql/data/scripts'), Path('/ql/scripts')))
    paths = []
    try:
        spec = importlib.util.find_spec('notify')
        if spec and spec.origin:
            paths.append(Path(spec.origin))
    except (ImportError, ValueError):
        pass
    paths.extend(folder / 'notify.py' for folder in locations)
    code = ('import importlib.util,json,sys; p,t,b=json.load(sys.stdin); '
            's=importlib.util.spec_from_file_location("ql_notification",p); '
            'm=importlib.util.module_from_spec(s); s.loader.exec_module(m); m.send(t,b)')
    for path in dict.fromkeys(paths):
        if path.is_file():
            try:
                subprocess.run([sys.executable, '-c', code],
                               input=json.dumps([str(path), TITLE, body]), text=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=30, check=True)
                return '已发送'
            except (OSError, subprocess.SubprocessError):
                continue
    js = 'const fs=require("fs");const [p,t,b]=JSON.parse(fs.readFileSync(0,"utf8"));Promise.resolve(require(p).sendNotify(t,b)).catch(()=>process.exit(1));'
    for folder in locations:
        path = folder / 'sendNotify.js'
        if path.is_file():
            try:
                subprocess.run(['node', '-e', js], input=json.dumps([str(path), TITLE, body]),
                               text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=30, check=True)
                return '已发送'
            except (OSError, subprocess.SubprocessError):
                continue
    return '通知不可用或投递失败，保留业务退出码'


def main():
    started = time.monotonic()
    dry = os.environ.get('YURIFANS_DRY_RUN', '').lower() in TRUE
    summary = dict(total=0, success=0, failure=0, mode='dry-run' if dry else 'live',
                   tasks=dict(total=0, success=0, alreadyComplete=0, skipped=0, failure=0))
    log('=' * 48)
    log(TITLE)
    log(f'🚀 开始时间 {datetime.datetime.now().isoformat(timespec="seconds")}')
    log('运行模式 ' + ('断网预演' if dry else '正式执行'))
    configuration_error = False
    try:
        accounts = accounts_from_env()
        summary['total'] = len(accounts)
        log(f'账号总数 {len(accounts)}')
        for index, account in enumerate(accounts, 1):
            account_start = time.monotonic()
            stats = dict(total=4, success=0, alreadyComplete=0, skipped=0, failure=0)
            log(f'--- 账号 {index}/{len(accounts)} ---')
            try:
                if account is None:
                    configuration_error = True
                    stats.update(failure=1, skipped=3)
                    raise TaskError('账号配置格式无效，请使用逐行 JSON')
                run_account(account, dry, stats)
                summary['success'] += 1
            except TaskError as error:
                summary['failure'] += 1
                log('❌ ' + str(error))
            except Exception:
                summary['failure'] += 1
                log('❌ 请求或响应处理异常，详情已脱敏')
            for key, value in stats.items():
                summary['tasks'][key] += value
            log(f'账号 {index} 统计 总任务 {stats["total"]} 成功 {stats["success"]} '
                f'已完成 {stats["alreadyComplete"]} 跳过 {stats["skipped"]} '
                f'失败 {stats["failure"]} 耗时 {time.monotonic() - account_start:.2f} 秒')
    except TaskError as error:
        configuration_error = True
        log('账号总数 0')
        log('❌ 配置错误 ' + str(error))
    exit_code = 1 if configuration_error or summary['failure'] else 0
    status = ('configuration-error' if configuration_error else
              'partial-failure' if summary['failure'] and summary['success'] else
              'failure' if summary['failure'] else 'dry-run' if dry else 'success')
    summary.update(status=status, exitCode=exit_code)
    body = (f'状态 {status}\n账号总数 {summary["total"]} 成功 {summary["success"]} '
            f'失败 {summary["failure"]}\n子任务 {json.dumps(summary["tasks"], ensure_ascii=False)}')
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    try:
        notification = notify((body + "\n" + _ql_run_footer), dry)
    except Exception:
        notification = '通知处理失败，保留业务退出码'
    summary.update(notification=notification, durationSeconds=round(time.monotonic() - started, 2),
                   finishTime=datetime.datetime.now().isoformat(timespec='seconds'))
    log('-' * 48)
    log(body)
    log(f'通知状态 {notification}')
    log(f'总耗时 {summary["durationSeconds"]} 秒')
    log(f'完成时间 {summary["finishTime"]} 最终状态 {status}')
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
