# -*- coding: utf-8 -*-
# name: 奶昔论坛签到
# cron: 37 10 * * *
# SPDX-License-Identifier: GPL-3.0
# Derived from icebergOcean/clockin, naixi_qinglong.py
# Upstream commit: 459a86bf5f8929559e57f527471eaddf089bda06
"""奶昔论坛每日签到。登录 https://forum.naixi.net 后，在浏览器开发者工具
网络面板复制本站已登录请求的完整 Cookie 请求头值，写入 NAIXI_COOKIE。
每个非空行一个账号，Cookie 内分号和等号原样保留，不使用 @ 或 & 分账号。
兼容 NAIXI_COOKIE1、NAIXI_COOKIE2 等编号变量（连续编号优先）。
依赖 curl_cffi，可从公共 PyPI 安装。NAIXI_DRY_RUN=1 完全断网预演。
CLOCKIN_RANDOM_DELAY 默认启用，CLOCKIN_RANDOM_DELAY_MAX 默认 3600 秒。
QINGLONG_NOTIFY 支持 auto、1、0，auto 默认选中本任务，可由
QINGLONG_NOTIFY_SCRIPTS 替换选择列表。预演仅记录通知摘要，禁止通知联网。
CLOCKIN_NOTIFY_ONLY_FAILURE 作为旧配置保留说明，通知时机由统一策略接管。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import fnmatch
import html
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time
from datetime import datetime
from html.parser import HTMLParser


_QL_LOG_TITLE = '奶昔论坛签到'
_QL_LOG_MODE_VARS = ('NAIXI_DRY_RUN',)
_QL_LOG_SCHEMA = (('subtasks',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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



BASE_URL = 'https://forum.naixi.net'
SIGN_PAGE_URL = BASE_URL + '/plugin.php?id=k_misign:sign'
SIGN_API = SIGN_PAGE_URL + '&operation=qiandao&format=empty&inajax=1&ajaxtarget=JD_sign'
TIMEOUT_SECONDS = 20
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
CATALOG_ID = '53811af369a269c5'
TITLE = '奶昔论坛签到'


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


TRUE_VALUES = {'1', 'true', 'yes', 'y', 'on'}


def log(message):
    _ql_log_print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


def collect_cookies():
    cookies = []
    index = 1
    while os.getenv(f'NAIXI_COOKIE{index}', '').strip():
        cookies.extend(os.environ[f'NAIXI_COOKIE{index}'].replace('\\n', '\n').splitlines())
        index += 1
    if not cookies:
        cookies = os.getenv('NAIXI_COOKIE', '').replace('\\n', '\n').splitlines()
    return [value.strip() for value in cookies if value.strip()]


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.fields = {}
        self.text = []
        self.identity = ''
        self.in_user = False
        self.in_anchor = False
        self.user_text = []
        self.ignored = 0

    def handle_starttag(self, tag, attrs):
        if tag in {'script', 'style'}:
            self.ignored += 1
        attrs = dict(attrs)
        if tag == 'input':
            key = attrs.get('id') or attrs.get('name')
            self.fields[key] = attrs.get('value', '').strip()
        if tag == 'strong' and 'vwmy' in attrs.get('class', '').split():
            self.in_user = True
        if self.in_user and tag == 'a':
            self.in_anchor = True
            self.user_text = []

    def handle_endtag(self, tag):
        if tag in {'script', 'style'}:
            self.ignored = max(0, self.ignored - 1)
        if tag == 'a' and self.in_anchor:
            self.identity = ''.join(self.user_text).strip()
            self.in_anchor = False
        if tag == 'strong':
            self.in_user = False

    def handle_data(self, data):
        if self.ignored:
            return
        self.text.append(data)
        if self.in_anchor:
            self.user_text.append(data)


def parse_page(content):
    parser = PageParser()
    parser.feed(content)
    return parser


def safe_identity(value, cookies):
    # 身份保留官方显示值，仅清除日志控制字符及敏感字段。
    value = ''.join(char for char in value if char.isprintable())
    for cookie in cookies:
        value = value.replace(cookie, '[已隐藏]')
        for item in cookie.split(';'):
            if '=' in item:
                secret = item.split('=', 1)[1].strip()
                if secret:
                    value = value.replace(secret, '[已隐藏]')
    value = re.sub(r'(?<!\d)1[3-9]\d{9}(?!\d)', '[手机号已隐藏]', value)
    if re.search(r'(?i)(cookie|token|session|device|authorization)\s*[:=]', value):
        return '[敏感身份字段已隐藏]'
    return value


def stats_from(page):
    parts = []
    for key, label in [('lxdays', '连续签到天数'), ('lxtdays', '累计签到天数'),
                       ('lxreward', '今日奖励')]:
        value = page.fields.get(key, '')
        if re.fullmatch(r'\d+(?:\.\d+)?', value):
            parts.append(f'{label} {value}')
    return '，'.join(parts)


def fetch(session, cookie, url, ajax=False):
    headers = {
        'Accept': '*/*' if ajax else 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        'Referer': SIGN_PAGE_URL,
        'Cookie': cookie,
    }
    if ajax:
        headers['X-Requested-With'] = 'XMLHttpRequest'
    response = session.get(url, headers=headers, timeout=TIMEOUT_SECONDS,
                           allow_redirects=False)
    if response.status_code != 200:
        raise TaskError(f'HTTP {response.status_code}，请求未通过')
    if len(response.content) > MAX_RESPONSE_BYTES:
        raise TaskError('响应体过大，停止处理')
    return response.text


def confirmed(page):
    text = ''.join(page.text)
    return '今日已签' in text and not re.search(r'今日(?:还|尚)?未签', text)


def stage(index, name, action):
    start = time.monotonic()
    log(f'阶段 {index} · {name} 开始')
    try:
        result = action()
    except Exception:
        log(f'阶段 {index} · {name} ❌ 失败，耗时 {time.monotonic() - start:.2f} 秒')
        raise
    log(f'阶段 {index} · {name} ✅ 完成，耗时 {time.monotonic() - start:.2f} 秒')
    return result


def sign(cookie, cookies, session):
    page_html = stage(1, '获取签到页', lambda: fetch(session, cookie, SIGN_PAGE_URL))
    page = parse_page(page_html)
    if page.identity:
        log('官方账号身份 ' + safe_identity(page.identity, cookies))
    if confirmed(page):
        log('☑️ 今日已签到 ' + stats_from(page))
        return 'already-complete'
    formhash = page.fields.get('formhash', '')
    if not re.fullmatch(r'[a-fA-F0-9]{8,}', formhash):
        match = re.search(r'formhash=([a-fA-F0-9]{8,})', html.unescape(page_html))
        formhash = match.group(1) if match else ''
    if not formhash:
        raise TaskError('未找到有效 formhash，请检查登录 Cookie 或页面结构')
    # 保留上游协议，空 CDATA 也必须复查页面，不输出服务端原始消息。
    stage(2, '提交每日签到', lambda: fetch(session, cookie, SIGN_API + '&formhash=' + formhash, True))
    verification = stage(3, '复查签到状态', lambda: fetch(session, cookie, SIGN_PAGE_URL))
    verified = parse_page(verification)
    if verified.identity and verified.identity != page.identity:
        log('官方账号身份 ' + safe_identity(verified.identity, cookies))
    if not confirmed(verified):
        raise TaskError('签到后页面未确认今日已签到')
    log('✅ 签到成功 ' + stats_from(verified))
    return 'success'


def random_delay():
    if os.getenv('CLOCKIN_RANDOM_DELAY', '1').lower().strip() not in TRUE_VALUES:
        log('随机延迟已关闭')
        return
    raw = os.getenv('CLOCKIN_RANDOM_DELAY_MAX', '3600').strip()
    try:
        maximum = max(0, int(raw))
    except ValueError:
        maximum = 3600
        log('CLOCKIN_RANDOM_DELAY_MAX 格式无效，采用默认 3600 秒')
    delay = random.randint(0, maximum)
    log(f'随机延迟 {delay} 秒')
    while delay:
        step = min(delay, 60)
        time.sleep(step)
        delay -= step
        if delay:
            log(f'随机延迟剩余 {delay} 秒')


def notify(summary, dry_run):
    switch = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    if switch in {'0', 'false', 'no', 'off'}:
        return 'disabled'
    if switch not in TRUE_VALUES | {'auto'}:
        log('⚠️ QINGLONG_NOTIFY 无效，通知跳过')
        return 'invalid-setting'
    if switch == 'auto':
        selection = os.getenv('QINGLONG_NOTIFY_SCRIPTS')
        names = [CATALOG_ID, Path(__file__).name, str(Path(__file__)), 'naixi_qinglong.py',
                 'clockin/naixi_qinglong.py', 'scripts/naixi_qinglong.py']
        if selection is not None and not any(
            fnmatch.fnmatch(name, pattern) for pattern in re.split(r'[,;\s]+', selection.strip())
            if pattern for name in names
        ):
            return 'not-selected'
    if dry_run:
        log('⏭️ 断网预演通知摘要 ' + summary)
        return 'dry-run-simulated'
    # 在独立进程中调用青龙通知，限制耗时并丢弃通知模块输出。
    code = '''import importlib.util, json, sys
kind, target, title, body = json.loads(sys.stdin.read())
if kind == 'module':
    from notify import send
else:
    spec = importlib.util.spec_from_file_location('qinglong_notification', target)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    send = module.send
send(title, body)
'''
    locations = []
    directory = os.getenv('QINGLONG_NOTIFY_DIR')
    if directory:
        locations.append(Path(directory))
    locations.extend([Path('/ql/data/scripts'), Path('/ql/scripts')])
    options = [('module', '')]
    options.extend(('file', str(path / 'notify.py')) for path in locations if (path / 'notify.py').is_file())
    for kind, target in options:
        try:
            result = subprocess.run([sys.executable, '-c', code],
                                    input=json.dumps([kind, target, TITLE, summary]),
                                    text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    timeout=30, check=False)
            if result.returncode == 0:
                return 'sent'
        except (OSError, subprocess.TimeoutExpired):
            pass
    for directory in locations:
        path = directory / 'sendNotify.js'
        if not path.is_file():
            continue
        javascript = 'let s="";process.stdin.on("data",d=>s+=d);process.stdin.on("end",async()=>{try{const p=JSON.parse(s);await require(p[0]).sendNotify(p[1],p[2]);}catch(e){process.exitCode=1;}});'
        try:
            result = subprocess.run(['node', '-e', javascript],
                                    input=json.dumps([str(path), TITLE, summary]), text=True,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    timeout=30, check=False)
            if result.returncode == 0:
                return 'sent'
        except (OSError, subprocess.TimeoutExpired):
            pass
    log('⚠️ 青龙通知不可用或发送失败，保留业务退出码')
    return 'unavailable-or-failed'


def main():
    started = time.monotonic()
    dry_run = os.getenv('NAIXI_DRY_RUN', '0').lower().strip() in TRUE_VALUES
    cookies = collect_cookies()
    log('========== 奶昔论坛签到 ==========')
    log(f'开始时间 {datetime.now():%Y-%m-%d %H:%M:%S}')
    log(f'运行模式 {"断网预演" if dry_run else "正式执行"}，账号数 {len(cookies)}')
    results = []
    config_start = time.monotonic()
    log('阶段 0 · 配置检查 开始')
    failure_reason = ''
    session_class = None
    if not cookies:
        failure_reason = '未找到 Cookie，请配置 NAIXI_COOKIE，每行一个账号'
    elif not dry_run:
        try:
            from curl_cffi import Session
            session_class = Session
        except ImportError:
            failure_reason = '缺少 curl_cffi，请通过青龙依赖管理从公共 PyPI 安装'
    if failure_reason:
        log('❌ ' + failure_reason)
    config_status = '❌ 失败' if failure_reason else '✅ 完成'
    log(f'阶段 0 · 配置检查 {config_status}，耗时 {time.monotonic() - config_start:.2f} 秒')
    if cookies and not failure_reason and not dry_run:
        stage(0, '随机延迟', random_delay)
    for index, cookie in enumerate(cookies, 1):
        account_start = time.monotonic()
        log(f'---- 账号 {index} ----')
        status = 'failure'
        try:
            if '\r' in cookie or any(ord(char) < 32 for char in cookie) or '=' not in cookie:
                raise TaskError('Cookie 格式无效，应填写完整 Cookie 请求头值')
            if failure_reason:
                raise TaskError(failure_reason)
            if dry_run:
                stage(1, '预演参数检查', lambda: None)
                log('⏭️ DRY_RUN_OK 已验证账号配置，签到、等待和网络请求均跳过')
                status = 'dry-run'
            else:
                with session_class(impersonate='chrome') as session:
                    status = sign(cookie, cookies, session)
        except TaskError as exc:
            # 只输出本脚本构造的固定诊断，第三方异常禁止直接输出。
            log('❌ ' + str(exc))
        except Exception:
            log('❌ 请求或解析异常，未确认签到成功，请检查网络、依赖及服务状态')
        record = {'account': index, 'status': status, 'total': 1,
                  'success': int(status == 'success'),
                  'alreadyComplete': int(status == 'already-complete'),
                  'skipped': int(status == 'dry-run'), 'failed': int(status == 'failure'),
                  'seconds': round(time.monotonic() - account_start, 2)}
        results.append(record)
        log(f'账号 {index} 统计 总任务 1，成功 {record["success"]}，已完成 {record["alreadyComplete"]}，跳过 {record["skipped"]}，失败 {record["failed"]}，耗时 {record["seconds"]} 秒')
        if not dry_run and index < len(cookies) and not failure_reason:
            time.sleep(random.randint(3, 8))
    failed = sum(item['failed'] for item in results)
    successful = sum(item['status'] in {'success', 'already-complete', 'dry-run'} for item in results)
    exit_code = int(bool(failure_reason or failed))
    status = 'configuration-error' if failure_reason else ('partial-failure' if failed and successful else 'failure' if failed else 'dry-run' if dry_run else 'success')
    body = f'状态 {status}，账号总数 {len(cookies)}，成功数 {successful}，失败数 {failed}，预演数 {sum(item["skipped"] for item in results)}'
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification = notify((body + "\n" + _ql_run_footer), dry_run)
    log('----------------------------------------')
    log(body)
    totals = {key: sum(item[key] for item in results) for key in ['total', 'success', 'alreadyComplete', 'skipped', 'failed']}
    log(f'子任务统计 总数 {totals["total"]}，成功 {totals["success"]}，已完成 {totals["alreadyComplete"]}，跳过 {totals["skipped"]}，失败 {totals["failed"]}')
    elapsed = round(time.monotonic() - started, 2)
    log(f'完成时间 {datetime.now():%Y-%m-%d %H:%M:%S}，总耗时 {elapsed} 秒，通知状态 {notification}，最终状态 {status}')
    _ql_log_print('TASK_SUMMARY=' + json.dumps({'task': TITLE, 'status': status, 'dryRun': dry_run,
          'accounts': len(cookies), 'successful': successful, 'failed': failed,
          'subtasks': totals, 'results': results, 'notification': notification,
          'seconds': elapsed, 'exitCode': exit_code}, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
