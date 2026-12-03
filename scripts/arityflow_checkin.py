#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: ArityFlow 独立子站签到
# cron: 9 10 * * *
"""ArityFlow 独立子站签到；Python 3.9+。

来源: yan470777-commits/checkin / arityflow_checkin.py，MIT。
原脚本无版权声明，保留来源署名；本维护版本适用 MIT：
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

AF_ACCOUNTS 每行：HTTPS 子站地址|JSON 对象。用正常登录的 token 或用户名与密码，
并按官方活动说明选填 code。子站开启人机验证、图形验证码或限流时，在该站官网完成；
旧配置中的 cf_token 不读取也不传输。只按首个 | 分隔，账号之间用换行。

兼容原命令行：python candidate.py <子站地址> <用户名> <密码> [签到码]
优先使用环境变量，避免进程参数暴露密码。AF_PROXY 可指定本人可信的 HTTPS
API 转发根地址（将接收凭据）；严格验证 TLS，不再跳过证书校验。
AF_REMOTE 已禁用，避免把整个任务与凭据委托给外部执行器。
依赖 requests。遇图形验证码、安全验证或限流时，请在对应子站官网完成。
原脚本未声明 cron，本版默认每天 09:00，可在青龙调整。
AF_DRY_RUN=1 完全断网，QINGLONG_NOTIFY=0 可关闭通知。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = 'ArityFlow 独立子站签到'
_QL_LOG_MODE_VARS = ('AF_DRY_RUN',)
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


import datetime as dt
import fnmatch
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

TITLE = 'ArityFlow 独立子站签到'
CATALOG = '5acc9f86bbf1003a'
UA = 'ArityFlowCheckin/1.0'
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
TIMEOUT = (10, 30)
MAX_BYTES = 4 * 1024 * 1024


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


class VerificationStop(TaskError):
    pass


def log(message):
    _ql_log_print(f'[{dt.datetime.now():%H:%M:%S}] {message}', flush=True)


def https_url(value):
    try:
        p = urlsplit(value)
        if (p.scheme != 'https' or not p.hostname or p.username or p.password
                or p.query or p.fragment or p.port == 0):
            raise ValueError
    except (ValueError, TypeError):
        raise TaskError('地址必须为不含凭据、查询参数或片段的 HTTPS 地址') from None
    return value.rstrip('/')


def read_accounts():
    raw = os.getenv('AF_ACCOUNTS', '')
    if raw.strip():
        entries = [line.strip() for line in raw.splitlines() if line.strip()]
    elif len(sys.argv) in (4, 5):
        entries = [sys.argv[1] + '|' + json.dumps(dict(
            username=sys.argv[2], password=sys.argv[3],
            code=sys.argv[4] if len(sys.argv) == 5 else ''))]
    else:
        raise TaskError('请配置 AF_ACCOUNTS，每行一个子站地址与账号对象')
    accounts = []
    for line in entries:
        try:
            base, data = line.split('|', 1)
            a = json.loads(data)
            if not isinstance(a, dict):
                raise ValueError
            for field in ('username','password','token'):
                if not isinstance(a.get(field,''),str):
                    raise ValueError
            token = re.sub(r'^Bearer\s+','',a.get('token','').strip(),flags=re.I)
            if token and (not token.isascii() or any(not 33<=ord(char)<=126 for char in token)):
                raise ValueError
            if not token and (not a.get('username','').strip() or not a.get('password','').strip()):
                raise ValueError
            a['token'] = token
            if not isinstance(a.get('code', ''), str):
                raise ValueError
            a.pop('cf_token', None)
            a['base'] = https_url(base.strip())
            accounts.append((a, None))
        except (ValueError, TypeError, TaskError):
            accounts.append((None, '账号配置无效，请检查 HTTPS 地址和账号 JSON 字段'))
    unique = {}
    for index,(account,error) in enumerate(accounts):
        key = (account['base'],account.get('token') or account.get('username')) if account else ('invalid',index)
        unique.setdefault(key,(account,error))
    return list(unique.values())


def request_bytes(method, url, *, token=None, payload=None, proxy=False):
    import requests
    headers = {'User-Agent': UA, 'Accept': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if proxy:
        headers['X-Af-Proxy'] = '1'
    try:
        with requests.request(method, url, headers=headers, json=payload,
                              timeout=TIMEOUT, verify=True, allow_redirects=False,
                              stream=True) as response:
            if response.status_code in {403,412,418,429,503}:
                raise VerificationStop('子站要求验证或限制请求，请在对应官网核对账号')
            chunks = bytearray()
            for chunk in response.iter_content(65536):
                chunks.extend(chunk)
                if len(chunks) > MAX_BYTES:
                    raise TaskError('接口响应超出安全大小限制')
            return response.status_code, bytes(chunks)
    except requests.RequestException:
        raise TaskError('网络请求失败或超时（连接详情已隐藏）') from None


def api(base, path, token=None, payload=None, proxy=False):
    status, raw = request_bytes('POST' if payload is not None else 'GET',
                                base + path, token=token, payload=payload, proxy=proxy)
    try:
        body = json.loads(raw)
    except (ValueError, UnicodeError):
        raise TaskError(f'接口返回非 JSON 数据（HTTP {status}）') from None
    if not isinstance(body, dict):
        raise TaskError('接口数据结构异常')
    message = str(body.get('message') or body.get('detail') or '')
    if re.search(r'captcha|turnstile|验证码|人机验证|风控|请求频繁|限流',message,re.I):
        raise VerificationStop('子站要求验证或限制请求，请在对应官网核对账号')
    return status, body


def status_of(base, token, proxy):
    http, body = api(base, '/api/checkin/status', token, proxy=proxy)
    if http != 200 or body.get('success') is False or type(body.get('checked_today')) is not bool:
        raise TaskError('状态查询失败或缺少明确的 checked_today 状态')
    return body


def identity(user, account):
    if not isinstance(user, dict):
        return
    for key in ('nickname', 'username', 'display_name', 'public_uid', 'uid'):
        value = user.get(key)
        if isinstance(value, (str, int)) and not isinstance(value, bool):
            value = str(value)
            # 只展示官方身份字段；若混入凭据或手机号则抑制。
            secrets = [account.get(k, '') for k in ('password', 'code', 'token')]
            if any(s and s in value for s in secrets) or re.search(r'(?<!\d)1[3-9]\d{9}(?!\d)', value):
                continue
            log('官方账号身份：' + json.dumps(value, ensure_ascii=False))
            return


def check_captcha_policy(base, token, proxy):
    status, raw = request_bytes('GET', base + '/api/captcha', token=token, proxy=proxy)
    if status in (404,410):
        return
    if status == 200:
        try:
            settings = json.loads(raw)
        except (ValueError,UnicodeError):
            settings = None
        if isinstance(settings,dict) and settings.get('enabled') is False:
            return
    raise VerificationStop('子站开启图形验证码或无法确认验证状态，请在对应官网完成签到')


def run_account(a, proxy):
    base = proxy or a['base']
    started = time.monotonic()
    log('阶段 1/3：核对官网会话')
    token = a.get('token')
    if not token:
        http, body = api(base, '/api/auth/login', payload={
            'username': a['username'], 'password': a['password']}, proxy=bool(proxy))
        data = body.get('data') if isinstance(body.get('data'),dict) else {}
        token = body.get('token') or data.get('token')
        if http != 200 or body.get('success') is False or not isinstance(token,str) or not token:
            raise TaskError('登录失败，请在对应官网核对账号')
        identity(body.get('user') or data.get('user'),a)
    log(f'✅ 正常会话准备完成，耗时 {time.monotonic()-started:.2f} 秒')
    started = time.monotonic()
    log('阶段 2/3：查询今日签到状态')
    state = status_of(base, token, bool(proxy))
    log(f'✅ 状态查询完成，耗时 {time.monotonic() - started:.2f} 秒')
    if state['checked_today']:
        log('阶段 3/3：☑️ 今日已签到，跳过提交，耗时 0.00 秒')
        return {'success': True, 'already': True, 'message': '今日已签到',
                'checkin_date': None, 'quota_awarded': None}
    verify = state.get('verify') if isinstance(state.get('verify'), dict) else {}
    if verify.get('enabled'):
        raise VerificationStop('子站要求人机验证，请在对应官网完成签到')
    if state.get('code_enabled') and not a.get('code'):
        raise TaskError('子站要求签到码，请从官方活动说明获取 code')
    started = time.monotonic()
    log('阶段 3/3：核对签到条件并提交一次')
    check_captcha_policy(base,token,bool(proxy))
    try:
        http, result = api(base,'/api/checkin',token,payload={
            'code':a.get('code',''), 'captcha_id':'', 'captcha_answer':'', 'cf_token':''},
            proxy=bool(proxy))
        if http in {401,422}:
            raise VerificationStop('子站要求重新核对登录或验证状态，请在官网查找签到结果')
    except VerificationStop:
        raise
    except TaskError:
        result = {}
    try:
        confirmed = status_of(base,token,bool(proxy))['checked_today']
    except VerificationStop:
        raise
    except TaskError:
        raise TaskError('提交后无法核实结果，请在官网核对签到') from None
    if not confirmed:
        raise TaskError('提交后未核验到今日签到状态，请在官网核对')
    data = result.get('data') if isinstance(result.get('data'),dict) else result
    reward = next((data[k] for k in ('reward','quota_awarded','amount','silver','credits')
                   if data.get(k) is not None),None)
    try:
        reward = int(float(reward)) if reward is not None else None
    except (ValueError,TypeError,OverflowError):
        reward = None
    date = data.get('date') or data.get('checkin_date')
    if not isinstance(date,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',date):
        date = None
    if reward is not None:
        log(f'签到奖励：{reward}')
    if date:
        log(f'签到日期：{date}')
    log(f'✅ 复查确认今日已签到，耗时 {time.monotonic()-started:.2f} 秒')
    return {'success':True,'already':False,'message':'复查确认签到成功',
            'checkin_date':date,'quota_awarded':reward}


def notify(summary, dry, *, _ql_footer=""):
    switch = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    if switch in FALSE:
        return '已关闭'
    if switch not in TRUE and switch != 'auto':
        return '通知开关无效，未发送'
    if switch == 'auto':
        selectors = re.split(r'[,;\s]+', os.getenv('QINGLONG_NOTIFY_SCRIPTS', '').strip())
        names = [CATALOG, 'arityflow_checkin.py', 'candidate.py', Path(__file__).name]
        path = Path(__file__).as_posix()
        if '/scripts/' in path:
            names.append(path.split('/scripts/', 1)[1])
        if not any(s and any(fnmatch.fnmatchcase(n, s) for n in names) for s in selectors):
            return '未在通知名单中'
    body = ((f"模式：{'断网预演' if dry else '正式'}；状态：{summary['status']}；"
            f"账号总数：{summary['accounts']}；成功：{summary['success']}；"
            f"失败：{summary['failure']}；跳过：{summary['skipped']}" + ("\n" + _ql_footer if _ql_footer else "")))
    # 青龙通知为可选集成，不承担业务 HTTP；子进程限时且不输出通知库原始日志。
    worker = r'''
import importlib.util, os, socket, sys
if sys.argv[1] == '1':
    def denied(*a, **kw):
        raise OSError('dry-run: network disabled')
    socket.socket = denied
    socket.create_connection = denied
    socket.getaddrinfo = denied
paths = []
if os.getenv('QINGLONG_NOTIFY_DIR'):
    paths.append(os.path.join(os.environ['QINGLONG_NOTIFY_DIR'], 'notify.py'))
paths += ['/ql/data/scripts/notify.py', '/ql/scripts/notify.py']
try:
    import notify
except ImportError:
    notify = None
    for path in paths:
        if os.path.isfile(path):
            sys.path.insert(0, os.path.dirname(path))
            spec = importlib.util.spec_from_file_location('notify', path)
            notify = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(notify)
            break
if notify is None or not callable(getattr(notify, 'send', None)):
    sys.exit(3)
notify.send(sys.argv[2], sys.argv[3])
'''
    try:
        result = subprocess.run([sys.executable, '-c', worker, '1' if dry else '0', TITLE, body],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                timeout=20, check=False)
        if dry:
            return '已执行断网通知尝试，未发送网络请求'
        return '通知调用完成' if result.returncode == 0 else '通知不可用或调用失败'
    except Exception:
        return '通知不可用或超时'


def main():
    started = time.monotonic()
    dry = os.getenv('AF_DRY_RUN', '').strip().lower() in TRUE
    log(f'========== {TITLE} ==========')
    log(f'🕒 开始时间：{dt.datetime.now():%Y-%m-%d %H:%M:%S}；模式：' + ('断网预演' if dry else '正式'))
    stats = dict(accounts=0, success=0, failure=0, already=0, skipped=0)
    config_error = False
    stopped_sites = set()
    task_count = 0
    try:
        accounts = read_accounts()
        stats['accounts'] = len(accounts)
        log(f'账号数：{len(accounts)}')
        if os.getenv('AF_REMOTE', '').strip():
            raise TaskError('AF_REMOTE 不受支持，请清除此变量并使用直接 HTTP 签到')
        proxy = https_url(os.environ['AF_PROXY'].strip()) if os.getenv('AF_PROXY', '').strip() else ''
        _ql_human_log.account_plan(accounts)
        for index, (a, error) in enumerate(accounts, 1):
            task_count += 1
            before = time.monotonic()
            log(f'账号 {index}/{len(accounts)} 开始')
            result = 'failure'
            already = False
            try:
                if error:
                    config_error = True
                    raise TaskError(error)
                if dry:
                    log('阶段 1/3：✅ 参数检查通过，耗时 0.00 秒')
                    log('阶段 2/3：⏭️ 跳过登录与状态查询，耗时 0.00 秒')
                    log('阶段 3/3：⏭️ 断网跳过条件查询及签到，耗时 0.00 秒')
                    result = 'skipped'
                elif (proxy or a['base']) in stopped_sites:
                    result = 'skipped'
                    log('⏭️ 子站要求验证或限制请求，跳过该站后续账号，耗时 0.00 秒')
                else:
                    account_result = run_account(a, proxy)
                    already = account_result['already']
                    print(account_result)
                    result = 'success'
            except VerificationStop as exc:
                stopped_sites.add(proxy or a['base'])
                log(f'🛑 {exc}')
            except TaskError as exc:
                log(f'❌ {exc}')
            except Exception:
                log('❌ 运行失败，请检查依赖或接口兼容性（异常详情已隐藏）')
            stats[result] += 1
            stats['already'] += int(already)
            log(f'账号 {index} 统计：总任务 1；成功 {int(result == "success" and not already)}；'
                f'已完成 {int(already)}；跳过 {int(result == "skipped")}；'
                f'失败 {int(result == "failure")}；耗时 {time.monotonic() - before:.2f} 秒')
    except TaskError as exc:
        config_error = True
        stats['failure'] = max(stats['failure'], stats['accounts'], 1)
        log(f'❌ 配置错误：{exc}')
    status = ('configuration-error' if config_error else
              'partial-failure' if stats['failure'] and stats['success'] else
              'failure' if stats['failure'] else 'dry-run' if dry else 'success')
    new_success = stats['success'] - stats['already']
    account_stats = dict(total=stats['accounts'], success=new_success, alreadyComplete=stats['already'],
                         skipped=0 if dry else stats['skipped'], dryRunPassed=stats['skipped'] if dry else 0,
                         failed=min(stats['accounts'], stats['failure']))
    task_stats = dict(total=task_count, success=new_success, alreadyComplete=stats['already'],
                      skipped=stats['skipped'], failed=task_count - stats['success'] - stats['skipped'])
    summary = dict(stats, status=status, dryRun=dry, mode='dry-run' if dry else 'live',
                   accountStatistics=account_stats, taskStatistics=task_stats)
    _ql_run_footer, _ = random_text(dry_run=dry or bool(stopped_sites) or config_error, timeout=3.0)
    notification = notify(summary, dry, _ql_footer=_ql_run_footer)
    log('----------------------------------------')
    log(f'账号统计：总数 {account_stats["total"]}；成功 {account_stats["success"]}；'
        f'已完成 {account_stats["alreadyComplete"]}；跳过 {account_stats["skipped"]}；'
        f'预演通过 {account_stats["dryRunPassed"]}；失败 {account_stats["failed"]}')
    log(f'任务统计：总数 {task_stats["total"]}；成功 {task_stats["success"]}；'
        f'已完成 {task_stats["alreadyComplete"]}；跳过 {task_stats["skipped"]}；失败 {task_stats["failed"]}')
    log(f'通知状态：{notification}')
    log(f'完成时间：{dt.datetime.now():%Y-%m-%d %H:%M:%S}；总耗时 {time.monotonic() - started:.2f} 秒；最终状态：{status}')
    # 保留上游命令行结果字典字段，另附唯一的结构化汇总。
    _ql_log_print(dict(success=not stats['failure'] and not dry, message='断网预演完成' if dry else status,
               checkin_date=None, quota_awarded=None))
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return 2 if config_error else 1 if stats['failure'] else 0


if __name__ == '__main__':
    sys.exit(main())
