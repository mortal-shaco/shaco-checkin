#!/usr/bin/env python3
# name: 百度站点提交
# cron: 36 2 * * *
# 来源: Sitoi/dailycheckin dailycheckin/baidu/main.py
# 上游提交: 135cc236e59ac4f14bcddc44acb3cbb3ed6010b5，许可证: MIT
# 原始文件没有额外版权声明。保留上游署名，改写版本同样采用 MIT 许可证。
# BAIDU: 每行一个 JSON 对象，包含 data_url、submit_url，可选 times（默认 1）。
# 在百度搜索资源平台获取自己站点的 API 提交地址（含 site 和 token），
# 使用 HTTPS 地址；data_url 为自己的公开 UTF-8 文本清单，每行一个站点 URL。
# 默认沿用 02:36；如需使用原聚合 09:41，在青龙修改这条专用任务的 Cron。
# BAIDU_DRY_RUN=1 完全离线预演；QINGLONG_NOTIFY=0 关闭通知。
# 兼容 DAILY_ACCOUNTS 中 BAIDU|JSON 对象。DAILY_DRY_RUN=1 只预演这些迁移账号。
# 迁移账号默认只提交一次。显式次数只用于明确零条成功、未拒绝且剩余配额为正的回执。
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

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = '百度站点提交'
_QL_LOG_MODE_VARS = ('BAIDU_DRY_RUN',)
_QL_LOG_SCHEMA = (('steps',), ('',), ('accounts',))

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
import fnmatch
import http.client
import ipaddress
import json
import os
import posixpath
import re
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request


TITLE = "百度站点提交"
MAX_BYTES = 1024 * 1024
MIGRATED_LIST_MAX_BYTES = 1800000
TIMEOUT = 15
SUBMIT_BATCH = 2000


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


def public_url(value):
    if not isinstance(value, str) or any(c.isspace() for c in value):
        raise ValueError("网址格式错误")
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise ValueError("必须使用无用户信息及片段的 HTTPS 网址")
    if parsed.port not in (None, 443):
        raise ValueError("仅支持 HTTPS 默认端口")
    host = parsed.hostname.lower()
    if host == "localhost" or host.endswith((".local", ".localhost")):
        raise ValueError("不支持本地地址")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        if not address.is_global:
            raise ValueError("不支持非公网地址")
    return parsed


def account_rows():
    for origin in ("BAIDU", "BAIDU_ACCOUNTS", "BAIDU_SUBMIT_ACCOUNTS"):
        data = os.getenv(origin, "").strip()
        if origin == "BAIDU" and data.startswith("["):
            if os.getenv("BAIDU_ACCOUNTS", "").strip():
                continue
            try:
                items = json.loads(data)
            except ValueError:
                yield origin, data
            else:
                yield from ((origin, json.dumps(item)) for item in items)
        else:
            yield from ((origin, line) for line in data.splitlines() if line.strip())
    for line in os.getenv("DAILY_ACCOUNTS", "").split("\n"):
        tag, delimiter, payload = line.strip().partition("|")
        if delimiter and tag.strip().upper() == "BAIDU":
            yield "DAILY_ACCOUNTS", payload.strip()


def migrated_config(item):
    options = json.loads(os.getenv("DAILY_OPTIONS") or "{}")
    if not isinstance(options, dict):
        raise ValueError("DAILY_OPTIONS 必须是对象")
    settings = options.get("BAIDU")
    if settings in (None, False, ""):
        settings = {}
    if not isinstance(settings, dict) or any(re.search(r"cookie|token|password|phone|url", key, re.I) for key in settings):
        raise ValueError("BAIDU 选项不得包含凭据或地址")
    config = {**settings, **item}
    if config.get("proxy") not in (None, False, ""):
        raise ValueError("BAIDU 聚合输入不支持代理")
    name = "max_retries" if "max_retries" in config else "times"
    value = config.get(name, 1)
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,6}", value):
        value = int(value)
    if type(value) is not int or value < (0 if name == "max_retries" else 1):
        raise ValueError("BAIDU 提交次数设置无效")
    config["times"] = min(value + (name == "max_retries"), 5)
    return config


def setting(name, default, minimum, maximum):
    raw = os.getenv(name, str(default)).strip()
    number = int(raw)
    if not minimum <= number <= maximum:
        raise ValueError("数值设置超出范围")
    return number


def parse_account(line, origin):
    item = json.loads(line)
    if not isinstance(item, dict):
        raise ValueError("账号行必须为 JSON 对象")
    item = migrated_config(item) if origin == "DAILY_ACCOUNTS" else item
    public_url(item.get("data_url"))
    item["timeout"] = TIMEOUT
    item["batch_size"] = sys.maxsize
    default_times = 1
    if origin == "BAIDU_SUBMIT_ACCOUNTS":
        site, token = item.get("site"), item.get("token")
        if not isinstance(site, str) or not site.strip() or not isinstance(token, str) or not token.strip():
            raise ValueError("账号配置缺少 site 或 token")
        item["submit_url"] = "https://data.zz.baidu.com/urls?" + urllib.parse.urlencode(
            {"site": site.strip(), "token": token.strip()},
        )
        default_times = setting("BAIDU_SUBMIT_TIMES", 1, 1, 100) if "times" not in item else 1
        item["timeout"] = setting("BAIDU_HTTP_TIMEOUT", TIMEOUT, 3, 60)
        item["batch_size"] = SUBMIT_BATCH
    submit = public_url(item.get("submit_url"))
    if submit.hostname != "data.zz.baidu.com" or submit.path != "/urls":
        raise ValueError("提交地址必须为百度站点提交接口")
    query = urllib.parse.parse_qs(submit.query, keep_blank_values=True)
    if len(query.get("token", [])) != 1 or not query["token"][0] or len(query.get("site", [])) != 1 or not query["site"][0]:
        raise ValueError("提交地址缺少唯一的 site 或 token")
    site = urllib.parse.urlsplit(query["site"][0])
    if (site.scheme not in ("http", "https") or not site.hostname or site.username or site.password
            or site.query or site.fragment or any(char.isspace() for char in query["site"][0])):
        raise ValueError("site 必须为无凭据的站点地址")
    times = item.get("times", default_times)
    if type(times) is not int or not 1 <= times <= 100:
        raise ValueError("times 必须为 1 至 100 的整数")
    item["times"] = times
    item["site_host"] = site.hostname
    site_path = posixpath.normpath("/" + urllib.parse.unquote(site.path).lstrip("/")).rstrip("/")
    item["site_identity"] = (site.scheme, site.hostname, site.port or (443 if site.scheme == "https" else 80), site_path)
    item["migrated"] = origin == "DAILY_ACCOUNTS"
    return item

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def public_source_addresses(host):
    if not host or "." not in host or host.lower().rstrip(".").endswith((".local", ".localhost", ".internal", ".test", ".invalid")):
        raise ValueError("清单地址须使用公开 HTTPS 域名")
    addresses = tuple(dict.fromkeys(row[4][0] for row in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)))
    if not addresses:
        raise ValueError("清单域名没有可用地址")
    for value in addresses:
        address = ipaddress.ip_address(value)
        if not address.is_global or address.is_multicast or address.is_reserved:
            raise ValueError("清单域名包含非公网地址")
    return addresses


def request(url, data=None, *, timeout=TIMEOUT, public_list=False):
    # 禁止重定向，避免将带 token 的提交地址转发到其他站点。
    headers = {"User-Agent": "Qinglong-Baidu-Submit/1.0"}
    if public_list:
        parsed = public_url(url)
        if data is not None:
            raise ValueError("清单下载只允许 GET")
        address = public_source_addresses(parsed.hostname)[0]
        connection = http.client.HTTPSConnection(parsed.hostname, 443, timeout=timeout)
        # 固定经核验的 IP；HTTPSConnection 仍用原域名校验证书及 SNI。
        connection._create_connection = lambda _, wait, source: socket.create_connection((address, 443), wait, source)
        try:
            route = urllib.parse.urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
            connection.request("GET", route, headers=headers)
            with connection.getresponse() as response:
                if response.status != 200:
                    raise ValueError("清单 HTTP 状态不是 200")
                raw = response.read(MIGRATED_LIST_MAX_BYTES + 1)
                if len(raw) > MIGRATED_LIST_MAX_BYTES:
                    raise ValueError("清单超过大小限制")
                return raw
        finally:
            connection.close()
    opener = urllib.request.build_opener(NoRedirect())
    if data is not None:
        headers["Content-Type"] = "text/plain; charset=utf-8"
    req = urllib.request.Request(url, data=data, headers=headers)
    with opener.open(req, timeout=timeout) as response:
        if response.status != 200:
            raise ValueError("HTTP 状态不是 200")
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("响应超过大小限制")
        return raw


def fetch_payload(item):
    if item["migrated"]:
        raw = request(item["data_url"], timeout=item["timeout"], public_list=True)
    else:
        raw = request(item["data_url"], timeout=item["timeout"])
    urls = [line.strip() for line in raw.decode("utf-8-sig").splitlines() if line.strip()]
    if not urls:
        raise ValueError("URL 清单为空")
    for url in urls:
        parsed = urllib.parse.urlsplit(url)
        if (parsed.scheme not in ("http", "https") or parsed.hostname != item["site_host"]
                or parsed.username or parsed.password or parsed.fragment or "\\" in url or any(c.isspace() for c in url)):
            raise ValueError("清单包含格式错误或非本站 URL")
        if item["migrated"]:
            scheme, _, port, scope = item["site_identity"]
            path = urllib.parse.unquote(parsed.path)
            normalized = posixpath.normpath("/" + path.lstrip("/"))
            if (parsed.scheme != scheme or (parsed.port or (443 if scheme == "https" else 80)) != port
                    or "\\" in path or (scope and normalized != scope and not normalized.startswith(scope + "/"))):
                raise ValueError("清单 URL 超出已配置站点的范围")
    return list(dict.fromkeys(urls))


def submit_once(item, payload, count):
    response = json.loads(request(item["submit_url"], payload, timeout=item["timeout"]))
    if not isinstance(response, dict) or "error" in response:
        raise ValueError("百度接口返回业务错误")
    success, remain = response.get("success"), response.get("remain")
    if type(success) is not int or not 0 <= success <= count or type(remain) is not int or remain < 0:
        raise ValueError("百度响应缺少有效 success 或 remain")
    if (item["migrated"] and success == 0 and remain > 0
            and set(response) <= {"success", "remain", "not_same_site", "not_valid"}
            and all(response.get(key) in (None, []) for key in ("not_same_site", "not_valid"))):
        return 0, remain
    if response.get("not_same_site") or response.get("not_valid") or success != count:
        raise ValueError("百度接口仅接受部分 URL 或拒绝了 URL")
    return success, remain


def notify(summary, dry, *, _ql_footer=""):
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if switch in ("0", "false", "no", "off"):
        return "已关闭"
    if switch in ("", "auto") and selectors is not None:
        names = (
            "ed0673d8c02fc410", "0acdab575fbc0e9e", "cbcac1d0442bb8ef",
            "baidu", "baidu.py", "scripts/baidu.py",
            "ck_baidu", "ck_baidu.py", "scripts/ck_baidu.py",
            "ck_baidu_url_submit", "ck_baidu_url_submit.py", "scripts/ck_baidu_url_submit.py",
        )
        patterns = [item for item in re.split(r"[,;\s]+", selectors.lower()) if item]
        if not any(fnmatch.fnmatchcase(name, pattern) for pattern in patterns for name in names):
            return "已关闭"
    if dry:
        return "离线预演，已生成通知摘要，未调用通知网络"
    body = ((f"状态：{summary['status']}；账号总数：{summary['accounts']}；"
            f"成功：{summary['successfulAccounts']}；失败：{summary['failedAccounts']}；"
            f"子任务成功：{summary['steps']['success']}；失败：{summary['steps']['failed']}" + ("\n" + _ql_footer if _ql_footer else "")))
    # 通知在子进程执行，抑制通知模块输出并限制耗时，保留业务退出码。
    helper = '''import importlib.util, pathlib, sys
title, body, directory = sys.argv[1:]
try:
    from notify import send
except ImportError:
    send = None
    for root in ([directory] if directory else []) + ['/ql/data/scripts', '/ql/scripts']:
        path = pathlib.Path(root) / 'notify.py'
        if path.is_file():
            spec = importlib.util.spec_from_file_location('ql_notify', path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = module.send
            break
if send is None:
    sys.exit(2)
send(title, body)
'''
    try:
        env = os.environ.copy()
        for name in ("BAIDU", "BAIDU_ACCOUNTS", "BAIDU_SUBMIT_ACCOUNTS", "DAILY_ACCOUNTS", "DAILY_OPTIONS"):
            env.pop(name, None)
        result = subprocess.run([sys.executable, "-c", helper, TITLE, body, os.getenv("QINGLONG_NOTIFY_DIR", "")],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, check=False, env=env)
        return "已发送" if result.returncode == 0 else "不可用或发送失败（业务退出码不变）"
    except Exception:
        return "发送失败或超时（业务退出码不变）"


def main():
    begin = time.monotonic()
    global_dry = os.getenv("BAIDU_DRY_RUN", "0").lower() in ("1", "true", "yes", "on")
    daily_dry = os.getenv("DAILY_DRY_RUN") == "1"
    lines = list(account_rows())
    dry = global_dry or (daily_dry and bool(lines) and all(origin == "DAILY_ACCOUNTS" for origin, _ in lines))
    seen_lists = set()
    seen_urls = {}
    log(f"========== {TITLE} ==========")
    log(f"开始时间：{datetime.datetime.now().isoformat(timespec='seconds')}；模式：{'离线预演' if dry else '实际提交'}；账号数：{len(lines)}")
    summary = {"accounts": len(lines), "successfulAccounts": 0, "failedAccounts": 0, "configurationErrors": 0, "duplicateConfigurations": 0,
               "dryRun": dry, "steps": {"total": 0, "success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0}}
    if not lines:
        log("❌ 配置错误：请设置 BAIDU、BAIDU_ACCOUNTS、BAIDU_SUBMIT_ACCOUNTS 或 DAILY_ACCOUNTS 的 BAIDU 行")
    _ql_human_log.account_plan(lines)
    for index, (origin, line) in enumerate(lines, 1):
        account_dry = global_dry or (origin == "DAILY_ACCOUNTS" and daily_dry)
        account_start = time.monotonic()
        stats = {"total": 1, "success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0}
        stage = time.monotonic()
        log(f"账号 {index} / 阶段 1：校验参数")
        good = True
        try:
            item = parse_account(line, origin)
            log(f"站点地址：{item['site_host']}")
            log(f"✅ 参数校验完成；耗时 {time.monotonic()-stage:.2f} 秒")
            list_identity = (item["site_identity"], item["data_url"])
            if list_identity in seen_lists:
                summary["duplicateConfigurations"] += 1
                summary["steps"]["total"] += 1
                summary["steps"]["skipped"] += 1
                log(f"账号 {index}：同站点同清单已由前一条配置处理")
                continue
            seen_lists.add(list_identity)
        except Exception:
            log(f"❌ 参数无效：检查 JSON、HTTPS 接口、site、token 和 times；耗时 {time.monotonic()-stage:.2f} 秒")
            stats["failed"] += 1
            summary["configurationErrors"] += 1
            good = False
        if good:
            stats["success"] += 1
            stage = time.monotonic()
            stats["total"] += 1
            log(f"账号 {index} / 阶段 2：读取本站 URL 清单")
            try:
                if account_dry:
                    log("⏭️ 离线预演：不读取清单、不调用百度、不消耗配额")
                    stats["skipped"] += 1
                else:
                    urls = fetch_payload(item)
                    previous = seen_urls.setdefault(item["site_identity"], set())
                    urls = [url for url in urls if url not in previous]
                    previous.update(urls)
                    log(f"✅ 清单校验完成：本轮未处理 URL {len(urls)} 条")
                    stats["success"] += 1
            except Exception:
                log("❌ 清单获取或校验失败（未输出地址、凭据或原始响应）")
                stats["failed"] += 1
                good = False
            log(f"阶段 2 耗时：{time.monotonic()-stage:.2f} 秒")
        if good:
            total_success, remain, submit_successes, submit_failures = 0, None, 0, 0
            for attempt in range(item["times"]):
                stage = time.monotonic()
                stats["total"] += 1
                log(f"账号 {index} / 阶段 {attempt+3}：提交 {attempt+1}/{item['times']}")
                if account_dry:
                    stats["skipped"] += 1
                    log("⏭️ DRY_RUN_OK：提交阶段已离线预演")
                else:
                    try:
                        if not urls:
                            stats["skipped"] += 1
                            log("⏭️ 清单 URL 本轮已处理")
                            continue
                        for offset in range(0, len(urls), item["batch_size"]):
                            batch = urls[offset:offset + item["batch_size"]]
                            accepted, remain = submit_once(item, "\n".join(batch).encode("utf-8"), len(batch))
                            total_success += accepted
                            if accepted:
                                log(f"✅ 百度确认提交成功：{accepted} 条；剩余条数：{remain}")
                        if item["migrated"] and not total_success:
                            if attempt + 1 < item["times"]:
                                stats["skipped"] += 1
                                log("⏭️ 百度明确确认零条入库，配额仍可用，允许下一次尝试")
                                time.sleep(1)
                                continue
                            raise ValueError("百度未确认任何 URL 入库")
                        submit_successes += 1
                        stats["success"] += 1
                    except Exception:
                        submit_failures += 1
                        stats["failed"] += 1
                        good = False
                        log("❌ 提交失败或业务结果未完整确认；停止本站后续重复提交，避免重复副作用")
                log(f"阶段 {attempt+3} 耗时：{time.monotonic()-stage:.2f} 秒")
                if not good or (item["migrated"] and not account_dry and total_success):
                    remaining = item["times"] - attempt - 1
                    stats["total"] += remaining
                    stats["skipped"] += remaining
                    break
            log(f"账号 {index}：成功条数 {total_success}；剩余条数 {remain if remain is not None else '未查询'}；成功次数 {submit_successes}；失败次数 {submit_failures}")
        summary["successfulAccounts" if good else "failedAccounts"] += 1
        for key in stats:
            summary["steps"][key] += stats[key]
        log(f"账号 {index} 统计：总任务 {stats['total']}，成功 {stats['success']}，已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，失败 {stats['failed']}；耗时 {time.monotonic()-account_start:.2f} 秒")
    failed = not lines or summary["failedAccounts"] > 0
    summary["status"] = "configuration-error" if not lines or summary["configurationErrors"] == len(lines) else ("partial-failure" if failed and summary["successfulAccounts"] else "failure" if failed else "dry-run" if dry else "success")
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    summary["notification"] = notify(summary, dry, _ql_footer=_ql_run_footer)
    summary["durationSeconds"] = round(time.monotonic() - begin, 2)
    summary["finishedAt"] = datetime.datetime.now().isoformat(timespec="seconds")
    log("----------------------------------------")
    log(f"任务统计：账号 {summary['accounts']}；成功 {summary['successfulAccounts']}；失败 {summary['failedAccounts']}；子任务 {json.dumps(summary['steps'], ensure_ascii=False)}")
    log(f"完成时间：{summary['finishedAt']}；总耗时 {summary['durationSeconds']} 秒；通知：{summary['notification']}；最终状态：{summary['status']}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
