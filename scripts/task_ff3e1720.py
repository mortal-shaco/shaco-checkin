# -*- coding: utf-8 -*-
# name: 易班打卡
# cron: 29 11 * * *
# SPDX-License-Identifier: Apache-2.0
# https://www.apache.org/licenses/LICENSE-2.0
# 上游：CHENCHENISPIG/yiban-auto，易班打卡.py
# https://github.com/CHENCHENISPIG/yiban-auto/blob/e2d66b7bc276c18575ba7e2e9f47ef807b318f92/易班打卡.py

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import base64
import builtins
import contextlib
import datetime as dt
import fnmatch
import hashlib
import http.cookiejar
import importlib.util
import json
import os
from pathlib import Path
import re
import socket
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, ProxyHandler, Request, build_opener
import uuid


_QL_LOG_TITLE = '易班打卡'
_QL_LOG_MODE_VARS = ('YIBAN_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('accounts',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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




NAME = "易班打卡"
CATALOG_ID = "ff3e1720b1236665"
BEIJING = dt.timezone(dt.timedelta(hours=8))
TIMEOUT = 20
MAX_RESPONSE_BYTES = 1024 * 1024
CSRF = "666666"
LOGIN_URL = "https://m.yiban.cn/api/v4/passport/login"
CERTIFY_URL = "https://f.yiban.cn/iapp/index"
AUTH_URL = "https://api.uyiban.com/base/c/auth/yiban"
LIST_URL = "https://api.uyiban.com/officeTask/client/index/uncompletedList"
DETAIL_URL = "https://api.uyiban.com/officeTask/client/index/detail"
SUBMIT_URL = "https://api.uyiban.com/workFlow/c/my/apply"
REQUEST_HEADERS = {"Origin": "https://c.uyiban.com", "User-Agent": "Yiban", "AppVersion": "5.0"}
LOGIN_PUBLIC_KEY = """-----BEGIN PUBLIC KEY-----
MIICIjANBgkqhkiG9w0BAQEFAAOCAg8AMIICCgKCAgEA6aTDM8BhCS8O0wlx2KzA
Ajffez4G4A/QSnn1ZDuvLRbKBHm0vVBtBhD03QUnnHXvqigsOOwr4onUeNljegIC
XC9h5exLFidQVB58MBjItMA81YVlZKBY9zth1neHeRTWlFTCx+WasvbS0HuYpF8+
KPl7LJPjtI4XAAOLBntQGnPwCX2Ff/LgwqkZbOrHHkN444iLmViCXxNUDUMUR9bP
A9/I5kwfyZ/mM5m8+IPhSXZ0f2uw1WLov1P4aeKkaaKCf5eL3n7/2vgq7kw2qSmR
AGBZzW45PsjOEvygXFOy2n7AXL9nHogDiMdbe4aY2VT70sl0ccc4uvVOvVBMinOp
d2rEpX0/8YE0dRXxukrM7i+r6lWy1lSKbP+0tQxQHNa/Cjg5W3uU+W9YmNUFc1w/
7QT4SZrnRBEo++Xf9D3YNaOCFZXhy63IpY4eTQCJFQcXdnRbTXEdC3CtWNd7SV/h
mfJYekb3GEV+10xLOvpe/+tCTeCDpFDJP6UuzLXBBADL2oV3D56hYlOlscjBokNU
AYYlWgfwA91NjDsWW9mwapm/eLs4FNyH0JcMFTWH9dnl8B7PCUra/Lg/IVv6HkFE
uCL7hVXGMbw2BZuCIC2VG1ZQ6QD64X8g5zL+HDsusQDbEJV2ZtojalTIjpxMksbR
ZRsH+P3+NNOZOEwUdjJUAx8CAwEAAQ==
-----END PUBLIC KEY-----"""
LOGIN_DEVICE = "samsung:SM-G9750"
LOGIN_DEVICE_ID = "010045026872666"
REDIRECTS = (301, 302, 303, 307, 308)
STAT_KEYS = ("success", "alreadyComplete", "skipped", "failure")
TRUE_VALUES = ("1", "true", "yes", "on")
FALSE_VALUES = ("0", "false", "no", "off")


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
    """仅用于传递内置的脱敏错误消息。"""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def parse_json(payload):
    try:
        return json.loads(payload)
    except (ValueError, UnicodeError, RecursionError):
        raise TaskError("无法解析 JSON") from None


def business_data(payload, expected_type):
    result = parse_json(payload)
    if not isinstance(result, dict):
        raise TaskError("业务响应结构不符合预期")
    if "code" in result and (type(result["code"]), result["code"]) not in ((int, 0), (str, "0")):
        raise TaskError("服务未确认业务成功")
    data = result.get("data")
    if not isinstance(data, expected_type):
        raise TaskError("业务响应缺少有效数据")
    return data


def identity_from(data, private_values):
    containers = [data, *(data.get(key) for key in ("user", "userInfo", "user_info"))]
    uid_keys = ("publicUid", "public_uid", "uid", "userid", "user_id", "userId")
    keys = ("nickname", "nickName", "usernick", "displayName", "display_name", "username", "userName", *uid_keys)
    for container in containers:
        if not isinstance(container, dict):
            continue
        for key in keys:
            value = container.get(key)
            if type(value) is int and key in uid_keys:
                value = str(value)
            if not isinstance(value, str) or not value.strip() or not value.isprintable():
                continue
            if re.search(r"(?:\d[ .()+-]*){7,}", value) and not (
                key in uid_keys and value.isdecimal() and not re.fullmatch(r"1[3-9]\d{9}", value)
            ):
                continue
            if any(secret and (value == secret or len(secret) >= 4 and secret in value)
                   for secret in private_values):
                continue
            return value
    return None


class YibanClient:
    def __init__(self):
        self.cookies = http.cookiejar.CookieJar()
        self.opener = build_opener(ProxyHandler({}), HTTPCookieProcessor(self.cookies), NoRedirect())
        for host in ("m.yiban.cn", "f.yiban.cn", "api.uyiban.com"):
            self.set_cookie(host, "csrf_token", CSRF)
        self.private_values = [LOGIN_DEVICE, LOGIN_DEVICE_ID, CSRF]

    def set_cookie(self, host, name, value):
        self.cookies.set_cookie(http.cookiejar.Cookie(
            version=0, name=name, value=value, port=None, port_specified=False,
            domain=host, domain_specified=False, domain_initial_dot=False,
            path="/", path_specified=True, secure=True, expires=None, discard=True,
            comment=None, comment_url=None, rest={}, rfc2109=False,
        ))

    def request(self, url, params=None, form=None, *, verification_redirect=False, session_redirect=False):
        if params:
            url += "?" + urlencode(params)
        body = urlencode(form).encode("ascii") if form is not None else None
        request = Request(url, body, headers=REQUEST_HEADERS, method="POST" if form is not None else "GET")
        try:
            try:
                response = self.opener.open(request, timeout=TIMEOUT)
            except HTTPError as error:
                response = error
            with response:
                status = response.getcode()
                if verification_redirect and status in REDIRECTS:
                    return response.headers.get("Location", "")
                if session_redirect and status in REDIRECTS:
                    return b""
                if not 200 <= status < 300:
                    raise TaskError(f"HTTP 请求失败（状态 {status}）")
                if verification_redirect:
                    raise TaskError("校本化入口未返回认证跳转")
                payload = response.read(MAX_RESPONSE_BYTES + 1)
                if len(payload) > MAX_RESPONSE_BYTES:
                    raise TaskError("服务响应超过大小上限")
                return payload
        except (TimeoutError, socket.timeout):
            raise TaskError("网络请求超时") from None
        except URLError as error:
            if isinstance(error.reason, (TimeoutError, socket.timeout)):
                raise TaskError("网络请求超时") from None
            raise TaskError("无法连接易班服务") from None
        except OSError:
            raise TaskError("无法读取易班服务响应") from None

    def login(self, username, password):
        from Crypto.Cipher import PKCS1_v1_5
        from Crypto.PublicKey import RSA

        cipher = PKCS1_v1_5.new(RSA.import_key(LOGIN_PUBLIC_KEY))
        try:
            encrypted = base64.b64encode(cipher.encrypt(password.encode("utf-8"))).decode("ascii")
        except (ValueError, UnicodeError):
            raise TaskError("密码无法按易班登录协议编码") from None
        signature = hashlib.md5(str(uuid.uuid4()).encode("ascii")).hexdigest()[:16]
        result = parse_json(self.request(LOGIN_URL, form={
            "device": LOGIN_DEVICE, "v": "5.0.8", "password": encrypted, "token": "",
            "mobile": username, "ct": 2, "identify": LOGIN_DEVICE_ID, "sversion": "22",
            "apn": "wifi", "app": "1", "authCode": "", "sig": signature,
        }))
        if not isinstance(result, dict) or type(result.get("response")) is not int or result["response"] != 100:
            raise TaskError("易班未确认登录成功，请核对账号状态和密码")
        data = result.get("data")
        token = data.get("access_token") if isinstance(data, dict) else None
        if not isinstance(token, str) or not re.fullmatch(r"[\x21\x23-\x2B\x2D-\x3A\x3C-\x5B\x5D-\x7E]+", token):
            raise TaskError("登录响应缺少有效会话凭据")
        self.set_cookie("f.yiban.cn", "loginToken", token)
        self.private_values.extend((username, password, encrypted, signature, token))
        return self.official_identity(data)

    def official_identity(self, data):
        cookie_values = [cookie.value for cookie in self.cookies if cookie.value]
        return identity_from(data, self.private_values + cookie_values)

    def certify(self):
        location = self.request(CERTIFY_URL, {"act": "iapp7463"}, verification_redirect=True)
        try:
            parts = urlsplit(location)
            verification = parse_qs(parts.query.replace("+", "%2B"), keep_blank_values=True).get("verify_request", [])
            fragment_query = parts.fragment.split("?", 1)[-1]
            verification += parse_qs(fragment_query.replace("+", "%2B"), keep_blank_values=True).get("verify_request", [])
        except ValueError:
            raise TaskError("校本化认证跳转格式无效") from None
        if len(verification) != 1 or not verification[0].strip():
            raise TaskError("校本化认证跳转缺少唯一凭据")
        self.private_values.append(verification[0])
        payload = self.request(AUTH_URL, {"verifyRequest": verification[0], "CSRF": CSRF}, session_redirect=True)
        result = parse_json(payload) if payload.strip() else {}
        if not isinstance(result, dict):
            raise TaskError("校本化认证响应格式无效")
        if "code" in result:
            if (type(result["code"]), result["code"]) not in ((int, 0), (str, "0")):
                raise TaskError("校本化服务未确认认证成功")
        elif not any(cookie.domain.lstrip(".") in ("api.uyiban.com", "uyiban.com")
                     and cookie.name != "csrf_token" and cookie.value and not cookie.is_expired()
                     for cookie in self.cookies):
            raise TaskError("校本化认证缺少可验证的会话")
        data = result.get("data")
        return self.official_identity(data) if isinstance(data, dict) else None

    def pending(self, today):
        result = self.request(LIST_URL, {
            "StartTime": (today - dt.timedelta(days=14)).isoformat(),
            "EndTime": today.isoformat() + " 23:59", "CSRF": CSRF,
        })
        items = business_data(result, list)
        task_ids = {}
        for item in items:
            if not isinstance(item, dict) or not valid_id(item.get("TaskId")):
                raise TaskError("待办列表含有无法识别的任务标识")
            task_ids.setdefault(str(item["TaskId"]), item["TaskId"])
        return task_ids

    def detail(self, task_id, workflow_id):
        detail = business_data(self.request(DETAIL_URL, {"TaskId": task_id, "CSRF": CSRF}), dict)
        if (not valid_id(detail.get("Id")) or str(detail["Id"]) != str(task_id)
                or not valid_id(detail.get("WFId")) or str(detail["WFId"]) != workflow_id
                or not all(isinstance(detail.get(key), str) for key in ("Title", "PubOrgName", "PubPersonName"))):
            raise TaskError("任务详情与指定任务或工作流不一致")
        return detail

    def submit(self, detail, plan, today):
        from Crypto.Cipher import AES
        from Crypto.Util.Padding import pad

        now = dt.datetime.now(BEIJING)
        if now.date() != today:
            raise TaskError("北京时间日期已变更，已停止提交")
        extend = {"TaskId": detail["Id"], "title": "任务信息", "content": [
            {"label": "任务名称", "value": detail["Title"]},
            {"label": "发布机构", "value": detail["PubOrgName"]},
            {"label": "发布人", "value": detail["PubPersonName"]},
        ]}
        fields = {
            "c77d35b16fb22ec70a1f33c315141dbb": now.strftime("%Y-%m-%d %H:%M"),
            "2d4135d558f849e18a5dcc87b884cce5": plan["temperature"],
            "27a2a4cdf16a8c864daca54a00c4db03": plan["address"],
        }
        body = json.dumps({"WFId": detail["WFId"], "Extend": json.dumps(extend, ensure_ascii=False),
                           "Data": json.dumps(fields, ensure_ascii=False)}, ensure_ascii=False).encode("utf-8")
        # 上游表单协议要求使用固定兼容参数及两层 Base64 编码。
        cipher = AES.new(b"2knV5VGRTScU7pOq", AES.MODE_CBC, b"UmNWaNtM0PUdtFCs")
        encrypted = base64.b64encode(base64.b64encode(cipher.encrypt(pad(body, AES.block_size))))
        result = parse_json(self.request(SUBMIT_URL, {"CSRF": CSRF}, {"Str": encrypted}))
        if not isinstance(result, dict) or type(result.get("code")) is not int or result["code"] != 0:
            raise TaskError("服务未确认提交成功")


def valid_id(value):
    return type(value) is int or (isinstance(value, str) and bool(value.strip()) and value.isprintable())


def optional_switch(name):
    value = os.getenv(name, "").strip().lower()
    if not value or value in FALSE_VALUES:
        return False
    if value in TRUE_VALUES:
        return True
    raise TaskError(f"{name} 须填写 1 或 0")


def read_plans(today, account_lines):
    config = parse_json(os.getenv("YIBAN_CHECKIN_PLAN", ""))
    if not isinstance(config, dict) or config.get("date") != today.isoformat():
        raise TaskError("提交计划必须填写北京时间当天日期")
    plans = config.get("accounts")
    if not isinstance(plans, dict) or not plans:
        raise TaskError("提交计划缺少账号配置")
    configured_accounts = {line.partition("#")[0].strip() for line in account_lines if "#" in line}
    if not plans.keys() <= configured_accounts:
        raise TaskError("提交计划中有账号未配置在 YIBAN_ACCOUNTS")
    return plans


def validate_plan(plan):
    if not isinstance(plan, dict):
        raise TaskError("账号提交计划格式无效")
    temperature = plan.get("temperature")
    if not isinstance(temperature, str) or not re.fullmatch(r"\d{2}(?:\.\d{1,2})?", temperature, re.ASCII):
        raise TaskError("账号提交计划须提供实际体温的数字字符串")
    address = plan.get("address")
    if not isinstance(address, dict) or not all(
        isinstance(address.get(key), str) and address[key].strip() for key in ("name", "location", "address")
    ):
        raise TaskError("账号提交计划缺少实际地址或经纬度")
    tasks = plan.get("tasks")
    if not isinstance(tasks, dict) or not tasks or not all(valid_id(key) and valid_id(value)
                                                           for key, value in tasks.items()):
        raise TaskError("账号提交计划须指定任务标识和对应工作流标识")
    return {"temperature": temperature, "address": {key: address[key] for key in ("name", "location", "address")},
            "tasks": {key: str(value) for key, value in tasks.items()}}


def timeline(message):
    _ql_log_print(f"[{dt.datetime.now(BEIJING):%H:%M:%S}] {message}")


@contextlib.contextmanager
def stage(label, number, title):
    started = time.monotonic()
    name = f"{label} · 阶段 {number} {title}"
    timeline(name)
    try:
        yield
    finally:
        timeline(f"{name} · 耗时 {time.monotonic() - started:.2f} 秒")


def stats_text(stats):
    return (f"总数 {sum(stats.values())}，成功 {stats['success']}，已完成 {stats['alreadyComplete']}，"
            f"跳过 {stats['skipped']}，失败 {stats['failure']}")


def run_account(label, username, password, plan, today, dry_run, stats):
    if dry_run:
        with stage(label, 1, "配置预演"):
            planned_count = len(plan["tasks"]) if plan else 0
            stats["skipped"] += planned_count
            timeline(f"{label} · ✅ 账号格式有效，计划提交 {planned_count} 项")
            timeline(f"{label} · ⏭️ 离线跳过登录、校本化认证、待办查询和表单提交")
        return

    client = YibanClient()
    with stage(label, 1, "易班登录"):
        identity = client.login(username, password)
        if identity is not None:
            timeline(f"{label} · ✅ 登录成功 · 官方身份 {identity}")
        else:
            timeline(f"{label} · ✅ 登录成功")
    with stage(label, 2, "校本化认证"):
        auth_identity = client.certify()
        if auth_identity is not None and auth_identity != identity:
            timeline(f"{label} · ✅ 校本化认证成功 · 官方身份 {auth_identity}")
        else:
            timeline(f"{label} · ✅ 校本化认证成功")
    with stage(label, 3, "查询未完成打卡"):
        pending = client.pending(today)
        timeline(f"{label} · ✅ 已核验待办列表，共 {len(pending)} 项")
    with stage(label, 4, "检查提交范围"):
        selected = plan["tasks"] if plan else {}
        stats["skipped"] = len(pending.keys() - selected.keys())
        if stats["skipped"]:
            timeline(f"{label} · ⏭️ 跳过 {stats['skipped']} 项未指定的待办")
        if not selected:
            timeline(f"{label} · ⏭️ 只读查询完成，未开启该账号的提交")
        for index, (task_id, workflow_id) in enumerate(selected.items(), 1):
            try:
                if task_id not in pending:
                    raise TaskError("指定任务不在未完成列表中，无法确认状态")
                detail = client.detail(pending[task_id], workflow_id)
                timeline(f"{label} · 待办 {index} · ✅ 任务与工作流匹配")
                client.submit(detail, plan, today)
            except TaskError as error:
                stats["failure"] += 1
                timeline(f"{label} · 待办 {index} · ❌ {error}")
            else:
                stats["success"] += 1
                timeline(f"{label} · 待办 {index} · ✅ 服务确认提交成功")


def notification_selected():
    mode = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode in FALSE_VALUES or mode not in ("", "auto", *TRUE_VALUES):
        return False
    selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is None:
        return True
    script = Path(__file__).resolve()
    exact = {CATALOG_ID, script.name}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            exact.add(script.relative_to(root.resolve()).as_posix())
        except ValueError:
            pass
    return any(selector in exact or fnmatch.fnmatchcase(script.name, selector)
               for selector in re.split(r"[,;\s]+", selectors) if selector)


def notification_sender():
    api = globals().get("QLAPI", getattr(builtins, "QLAPI", None))
    send = getattr(api, "systemNotify", None)
    if callable(send):
        return send
    try:
        from notify import send
    except Exception:
        send = None
    if callable(send):
        return send
    paths = [Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")]
    directory = os.getenv("QINGLONG_NOTIFY_DIR")
    if directory:
        paths.insert(0, Path(directory) / "notify.py")
    for path in paths:
        try:
            if not path.is_file():
                continue
            spec = importlib.util.spec_from_file_location("_qinglong_notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            if callable(send):
                return send
        except Exception:
            continue
    return None


def notify_summary(body, dry_run):
    if dry_run:
        return "预演保持断网，未发送"
    try:
        if not notification_selected():
            return "已关闭或未列入通知范围"
        with open(os.devnull, "w", encoding="utf-8") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                send = notification_sender()
                if send is None:
                    return "通知接口不可用"
                delivered = send(NAME, body)
        return "发送失败" if delivered is False else "已发送"
    except (Exception, SystemExit):
        return "发送失败"


def main():
    started = dt.datetime.now(BEIJING)
    start_clock = time.monotonic()
    dry_run = os.getenv("YIBAN_DRY_RUN", "").strip().lower() in TRUE_VALUES
    account_lines = [line.removesuffix("\r") for line in os.getenv("YIBAN_ACCOUNTS", "").split("\n") if line.strip()]
    total = len(account_lines)
    accounts = {"total": total, "success": 0, "failure": 0}
    tasks = dict.fromkeys(STAT_KEYS, 0)
    seen = set()
    mode = "dry-run" if dry_run else "live"
    configuration_error = False
    invalid_accounts = 0
    _ql_log_print(f"========== {NAME} ==========")
    timeline(f"开始时间 {started:%Y-%m-%d %H:%M:%S}（北京时间）")
    timeline(f"运行模式 {'离线预演' if dry_run else '正式运行'}，账号数 {total}")
    with stage("任务", 0, "加载配置"):
        try:
            optional_switch("YIBAN_DRY_RUN")
            if not total:
                raise TaskError("请设置 YIBAN_ACCOUNTS，每个非空行填写易班账号#密码")
            submit_enabled = optional_switch("YIBAN_ENABLE_CHECKIN")
            plans = read_plans(started.date(), account_lines) if submit_enabled else {}
            timeline(f"任务 · ✅ 账号配置已加载，提交开关{'开启' if submit_enabled else '关闭'}")
        except TaskError as error:
            timeline(f"任务 · ❌ {error}")
            configuration_error = True
            accounts["failure"] = total

    if not configuration_error:
        for index, line in enumerate(account_lines, 1):
            label = f"账号 {index}/{total}"
            stats = dict.fromkeys(STAT_KEYS, 0)
            account_started = time.monotonic()
            failed = False
            with stage(label, 0, "核对配置"):
                try:
                    username, delimiter, password = line.partition("#")
                    username = username.strip()
                    if not delimiter or not username or not password:
                        raise TaskError("账号行格式无效，须填写易班账号#密码")
                    if username in seen:
                        raise TaskError("同一账号重复配置")
                    seen.add(username)
                    plan = validate_plan(plans[username]) if username in plans else None
                except TaskError as error:
                    timeline(f"{label} · ❌ {error}")
                    invalid_accounts += 1
                    failed = True
            if not failed:
                try:
                    run_account(label, username, password, plan, started.date(), dry_run, stats)
                except TaskError as error:
                    timeline(f"{label} · ❌ {error}")
                    failed = True
                except ImportError:
                    timeline(f"{label} · ❌ 缺少运行依赖，请在青龙安装 pycryptodome")
                    failed = True
                except Exception:
                    timeline(f"{label} · ❌ 处理账号时出现运行错误")
                    failed = True
            failed = failed or bool(stats["failure"])
            for key in STAT_KEYS:
                tasks[key] += stats[key]
            accounts["failure" if failed else "success"] += 1
            timeline(f"{label} · {'❌ 账号失败' if failed else '✅ 账号通过'} · {stats_text(stats)} · "
                     f"耗时 {time.monotonic() - account_started:.2f} 秒")

    if configuration_error or invalid_accounts == total:
        status, status_text = "configuration-error", "配置错误"
    elif accounts["failure"]:
        partial = bool(accounts["success"] or tasks["success"])
        status, status_text = ("partial-failure", "部分失败") if partial else ("failure", "任务失败")
    elif dry_run:
        status, status_text = "dry-run", "预演通过"
    else:
        status, status_text = "success", "任务成功"
    exit_code = int(configuration_error or bool(accounts["failure"]))
    body = (f"{status_text}\n账号总数 {total}，成功 {accounts['success']}，失败 {accounts['failure']}\n"
            f"子任务{stats_text(tasks)}")
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification = notify_summary((body + "\n" + _ql_run_footer), dry_run)
    finished = dt.datetime.now(BEIJING)
    elapsed = round(time.monotonic() - start_clock, 2)
    _ql_log_print("----------------------------------------")
    timeline(f"账号统计 · 总数 {total}，成功 {accounts['success']}，失败 {accounts['failure']}")
    timeline(f"子任务统计 · {stats_text(tasks)}")
    timeline(f"通知状态 · {notification}")
    timeline(f"完成时间 {finished:%Y-%m-%d %H:%M:%S}（北京时间）· 总耗时 {elapsed:.2f} 秒")
    timeline(f"最终状态 · {status_text}")
    summary = {"status": status, "mode": mode, "accounts": accounts, "tasks": {"total": sum(tasks.values()), **tasks},
               "startedAt": started.isoformat(timespec="seconds"), "finishedAt": finished.isoformat(timespec="seconds"),
               "elapsedSeconds": elapsed, "notification": notification, "exitCode": exit_code}
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
