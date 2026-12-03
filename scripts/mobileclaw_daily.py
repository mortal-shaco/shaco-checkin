#!/usr/bin/env python3
# name: MobileClaw 每日额度福利
# cron: 43 10 * * *
# SPDX-License-Identifier: MIT
# 上游来源：L0NE-6/MobileClaw-Daily（mobileclaw_daily.py）
"""查询并领取 MobileClaw 每日额度。使用 --status 或 status 只查询。

登录官方客户端，在开发者工具的网络面板查看福利请求的授权请求头。
将自己的 Authorization 或 Cookie 请求头复制到 MOBILECLAW_TOKENS，
每个非空行一个账号，例如使用 Authorization: 或 Cookie: 前缀保留头的类型。
旧版 MOBILECLAW_TOKEN 在主变量为空时生效。
MOBILECLAW_DRY_RUN=1 仅核验本地配置，不发出网络请求。
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from fnmatch import fnmatchcase
from importlib import import_module, util
import json
import os
from pathlib import Path
import re
import sys
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


_QL_LOG_TITLE = 'MobileClaw 每日额度福利'
_QL_LOG_MODE_VARS = ('MOBILECLAW_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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




NAME = "MobileClaw 每日额度福利"
PROVIDER = "mobileclaw"
CATALOG_ID = "b3544e22472e1ab2"
DEFAULT_BASE_URL = "https://zhenze-huhehaote.cmecloud.cn"
BASE_URL_ENV = "MOBILECLAW_BASE_URL"
TOKENS_ENV = "MOBILECLAW_TOKENS"
TOKEN_ENV = "MOBILECLAW_TOKEN"
DRY_RUN_ENV = "MOBILECLAW_DRY_RUN"
ACTIVITY_CODE = "1003"
STATUS_PATH = "/desktop/manager/token-welfare/status"
CLAIM_PATH = "/desktop/manager/token-welfare/claim"
CREDITS_PATH = "/credits/v2/exp-credit"
REQUEST_TIMEOUT = 20
MAX_RESPONSE_BYTES = 1024 * 1024
SERVICE_VERSION = "2.6.1"
BASE_HEADERS = {
    "Accept": "application/json",
    "Content-Type": "application/json",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "MobileClaw/1.9.8 Chrome/136.0.7103.177 "
        "Electron/36.9.5 Safari/537.36"
    ),
    "service-version": SERVICE_VERSION,
}
INELIGIBLE_CODES = {
    "C404003": "当前用户未注册，请先在移动云完成注册",
    "C403001": "当前用户未完成实名认证",
    "C401003": "实名认证审核中，审核通过后才能领取",
}
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failed": "❌"}


class ConfigError(ValueError):
    """本地配置错误。"""


class APIError(RuntimeError):
    def __init__(self, result, message, http_status=None, *, already=False):
        super().__init__(message)
        self.result = result
        self.http_status = http_status
        self.already = already


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class APIResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self.body = body

    def json(self):
        return json.loads(self.body)


class HTTPSession:
    def __init__(self):
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def _request(self, method, url, headers, timeout, body=None):
        request = Request(url, data=body, headers=headers, method=method)
        try:
            response = self.opener.open(request, timeout=timeout)
        except HTTPError as exc:
            response = exc
        with response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise APIError("RESPONSE_TOO_LARGE", "接口响应超过大小限制", response.code)
            return APIResponse(response.code, body)

    def get(self, url, *, headers, timeout, allow_redirects):
        return self._request("GET", url, headers, timeout)

    def post(self, url, *, headers, json, timeout, allow_redirects):
        body = encode_json(json).encode("utf-8")
        return self._request("POST", url, headers, timeout, body)


def make_session():
    return HTTPSession()


def encode_json(payload):
    return json.dumps(payload, ensure_ascii=False, sort_keys=True)


def emit(payload):
    print(encode_json(payload), flush=True)


def _normalize_base_url(value):
    try:
        value = value.strip().rstrip("/")
        parts = urlsplit(value)
        valid = (
            parts.scheme == "https" and parts.hostname and parts.username is None
            and not parts.path and not parts.query and not parts.fragment
            and not re.search(r"[\s\\?#]", value)
        )
        if valid:
            parts.port
            return value
    except ValueError:
        pass
    raise ConfigError("MOBILECLAW_BASE_URL 必须是无凭据、路径或查询参数的 HTTPS 服务地址")


def resolve_base_url(env=None):
    settings = os.environ if env is None else env
    return _normalize_base_url(settings.get(BASE_URL_ENV, "").strip() or DEFAULT_BASE_URL)


def load_accounts(env=None):
    settings = os.environ if env is None else env
    raw = settings.get(TOKENS_ENV, "").strip() or settings.get(TOKEN_ENV, "").strip()
    if not raw:
        raise ConfigError("请配置 MOBILECLAW_TOKENS 或兼容变量 MOBILECLAW_TOKEN")
    accounts = []
    for line in re.split(r"\r\n|\n|\r", raw):
        line = line.strip()
        if not line:
            continue
        prefix, delimiter, tail = line.partition(":")
        prefix = prefix.lower().strip()
        if delimiter and prefix in {"authorization", "cookie"}:
            kind = "bearer" if prefix == "authorization" else "cookie"
            value = tail.strip()
        elif re.match(r"bearer(?:\s|$)", line, re.I):
            kind, value = "bearer", line
        else:
            kind, value = ("cookie" if "=" in line else "bearer"), line
        accounts.append({"note": f"account_{len(accounts) + 1}", "kind": kind, "value": value})
    return accounts


def _auth_headers(account, base_url):
    kind = account.get("kind")
    value = account.get("value") or account.get("cookie") or account.get("token") or account.get("authorization") or ""
    value = value.strip()
    if not value or re.search(r"[\x00-\x1f\x7f-\x9f]|[^\x00-\xff]", value):
        raise ConfigError("凭据为空或包含请求头不允许的字符")
    headers = {**BASE_HEADERS, "Origin": base_url, "Referer": base_url + "/"}
    if kind == "cookie" or (kind is None and account.get("cookie")):
        name, delimiter, _ = value.partition("=")
        if not delimiter or not name.strip():
            raise ConfigError("Cookie 凭据须包含字段名和值")
        headers["Cookie"] = value
    else:
        if value.lower().startswith("bearer "):
            value = value[7:].lstrip()
        if not re.fullmatch(r"[A-Za-z0-9._~+/\-]+=*", value) or value.lower() == "bearer":
            raise ConfigError("Authorization 凭据须包含有效格式的 Bearer 令牌")
        headers["Authorization"] = "Bearer " + value
    return headers


def _secret_values(headers):
    bearer = headers.get("Authorization", "")[7:]
    cookie = headers.get("Cookie", "")
    values = [bearer, cookie]
    values.extend(part.partition("=")[2].strip().strip('"') for part in cookie.split(";"))
    return tuple(value for value in values if value)


def _payload_message(payload):
    if isinstance(payload, dict):
        for key in ("message", "msg", "detail", "errorMessage", "error"):
            value = payload.get(key)
            if isinstance(value, dict):
                value = _payload_message(value)
            if isinstance(value, str) and value:
                return value
    return ""


def _already_message(payload):
    return bool(re.search(
        r"\balready (?:been )?(?:claimed|received)\b|已领取|领取过|重复领取",
        _payload_message(payload), re.I,
    ))


def _business_failure(payload):
    if not isinstance(payload, dict):
        return None
    code = next(
        (str(payload[key]) for key in ("code", "errno", "errorCode", "error_code")
         if key in payload and payload[key] is not None and payload[key] != ""),
        "",
    )
    if code in INELIGIBLE_CODES:
        return "INELIGIBLE", INELIGIBLE_CODES[code]
    if code in {"401", "403"}:
        return "AUTH_EXPIRED", "凭据无效或已过期"
    if code == "429":
        return "RATE_LIMITED", "接口限制了请求频率"
    if (code not in {"", "0", "200"} or payload.get("success") is False
            or str(payload.get("status", "")).strip().lower() in {"error", "failed", "failure"}
            or payload.get("error") not in (None, "", False, {}, [])):
        error = payload.get("error")
        if isinstance(error, dict) and error:
            nested = _business_failure(error)
            if nested:
                return nested
        return "BUSINESS_ERROR", "接口返回业务失败"
    return None


def _call_api(session, method, url, headers, body=None):
    options = {"headers": headers, "timeout": REQUEST_TIMEOUT, "allow_redirects": False}
    try:
        response = session.get(url, **options) if method == "GET" else session.post(url, json=body, **options)
    except (URLError, OSError) as exc:
        raise APIError("NETWORK_ERROR", "网络请求失败或超时") from exc
    status = response.status_code
    if status in {401, 403}:
        raise APIError("AUTH_EXPIRED", "凭据无效或已过期", status)
    if status == 429:
        raise APIError("RATE_LIMITED", "接口限制了请求频率", status)
    if 300 <= status < 400:
        raise APIError("REDIRECT", "接口返回重定向，已拒绝跟随", status)

    try:
        payload = response.json()
    except (ValueError, RecursionError):
        payload = None
    already = url.endswith(CLAIM_PATH) and _already_message(payload)
    failure = _business_failure(payload)
    if failure and failure[0] == "INELIGIBLE":
        raise APIError(*failure, status)
    if not 200 <= status < 300:
        raise APIError("HTTP_ERROR", f"接口请求失败（HTTP {status}）", status, already=already and status == 409)
    if not isinstance(payload, (dict, list)):
        raise APIError("INVALID_JSON", "接口未返回可识别的 JSON 对象或数组", status)
    if failure:
        raise APIError(*failure, status, already=already)
    if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        data = payload["data"]
        if data.get("success") is False or any(key in data for key in ("code", "errorCode", "errno", "error")):
            failure = _business_failure(data)
            if failure:
                raise APIError(*failure, status, already=already or _already_message(data))
    return payload, status


def _key(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def _walk_dicts(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk_dicts(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_dicts(child)


def _activity_scope(payload):
    matches = []
    identified = False

    def find(value):
        nonlocal identified
        if isinstance(value, list):
            for item in value:
                find(item)
            return
        if not isinstance(value, dict):
            return
        declared = _declared_activities(value)
        if declared:
            identified = True
            if declared == {ACTIVITY_CODE}:
                matches.append(value)
            return
        coded = {key: record for key, record in value.items() if key.isdecimal() and isinstance(record, dict)}
        if coded:
            identified = True
            target = coded.get(ACTIVITY_CODE)
            if target is not None and _declared_activities(target) <= {ACTIVITY_CODE}:
                matches.append(target)
            return
        for child in value.values():
            find(child)

    find(payload)
    if identified:
        return (matches[0], True) if len(matches) == 1 else ({}, False)
    data = payload.get("data", payload) if isinstance(payload, dict) else payload
    if isinstance(data, dict):
        for key in ("activities", "activityList", "welfareList", "records"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
    if isinstance(data, list):
        data = data[0] if len(data) == 1 else {}
    return data, False


def _declared_activities(record):
    return {str(record[key]) for key in ("activityCode", "activity_code") if key in record}


def _status_records(value, root=True):
    if isinstance(value, dict):
        if not root and _declared_activities(value):
            return
        yield value
        for key, child in value.items():
            if not key.isdecimal():
                yield from _status_records(child, root=False)
    elif isinstance(value, list):
        for child in value:
            yield from _status_records(child, root=False)


def _flag(value):
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "y"}:
        return True
    if text in {"false", "0", "no", "n"}:
        return False
    return None


CLAIMED_FLAGS = {
    "claimed", "isclaimed", "received", "isreceived", "hasclaimed", "hasreceived",
    "claimedtoday", "isclaimedtoday", "receivedtoday",
}
CLAIMABLE_FLAGS = {
    "claimable", "isclaimable", "canclaim", "iscanclaim", "available", "isavailable",
    "canreceive", "iscanreceive",
}
ALREADY_FLAGS = {"alreadyclaimed", "isalreadyclaimed", "alreadyreceived", "isalreadyreceived"}
STATUS_KEYS = {"claimstatus", "status", "state", "receivestatus", "welfarestatus", "activitystatus"}
CLAIMED_STATES = {
    "alreadyclaimed", "alreadyreceived", "claimed", "received", "finished", "done",
    "已领取", "已领", "领取成功", "已完成",
}
CLAIMABLE_STATES = {
    "claimable", "available", "unclaimed", "notclaimed", "notreceived", "canclaim",
    "toclaim", "可领取", "待领取", "未领取",
}
UNAVAILABLE_STATES = {
    "unavailable", "notclaimable", "notavailable", "cannotclaim", "expired", "ineligible",
    "不可领取", "无法领取", "已过期", "不符合条件",
}


def _status_state(payload):
    scope, bound_to_activity = _activity_scope(payload)
    claimed = claimable = denies_claim = denies_claimed = False
    for record in _status_records(scope):
        for key, value in record.items():
            name = _key(key)
            if name in CLAIMED_FLAGS | ALREADY_FLAGS:
                flag = _flag(value)
                claimed |= flag is True
                denies_claimed |= flag is False and name in CLAIMED_FLAGS
            elif name in CLAIMABLE_FLAGS:
                flag = _flag(value)
                claimable |= flag is True
                denies_claim |= flag is False
            elif name in STATUS_KEYS:
                state = re.sub(r"[\s_-]+", "", str(value).lower())
                claimed |= state in CLAIMED_STATES
                claimable |= state in CLAIMABLE_STATES
                denies_claim |= state in UNAVAILABLE_STATES
                if name in {"claimstatus", "receivestatus"}:
                    claimed |= state in {"1", "2"}
                    claimable |= state == "0"
                elif bound_to_activity and name in {"status", "state", "activitystatus"}:
                    claimed |= state in {"2", "3"}
                    claimable |= state == "0"
    if claimed and not (denies_claimed or claimable):
        return "claimed"
    if claimable and not (claimed or denies_claim):
        return "claimable"
    return "unknown"


def _claim_already(payload):
    scope, _ = _activity_scope(payload)
    return any(
        _key(key) in ALREADY_FLAGS and _flag(value) is True
        for record in _status_records(scope) for key, value in record.items()
    ) or _already_message(payload) or _already_message(scope)


def parse_credits(payload):
    priority = (
        "remaintokens", "balance", "credits", "credit", "expcredit", "expcredits",
        "available", "availablecredits", "remaining", "remainingcredits", "total",
        "totalcredits", "amount",
    )
    fields = [(_key(key), value) for record in _walk_dicts(payload) for key, value in record.items()]
    data = payload.get("data") if isinstance(payload, dict) else None
    for wanted in (*priority, "scalar"):
        candidates = (value for key, value in fields if key == wanted) if wanted != "scalar" else (data,)
        for value in candidates:
            if isinstance(value, bool):
                continue
            try:
                if isinstance(value, int) or (isinstance(value, str) and re.fullmatch(r"\s*[+-]?[0-9]+\s*", value)):
                    return int(value)
                number = float(value)
            except (TypeError, ValueError, OverflowError):
                continue
            if float("-inf") < number < float("inf"):
                return int(number) if number.is_integer() else number
    return None


def _identity(payload, secrets):
    for record in _walk_dicts(payload):
        for key, value in record.items():
            if _key(key) not in {"nickname", "username", "displayname", "publicuid"}:
                continue
            if not isinstance(value, (str, int)) or isinstance(value, bool):
                continue
            value = str(value)
            if (value.strip() and value.isprintable()
                    and not any(secret in value for secret in secrets)
                    and not re.search(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)|\+\d{8,15}\b", value)):
                return value
    return ""


def _now():
    return datetime.now().astimezone()


def _line(message):
    _ql_log_print(f"[{_now():%H:%M:%S}] {message}", flush=True)


class Timeline:
    def __init__(self, account="", enabled=False):
        self.account = account
        self.enabled = enabled
        self.started = monotonic()
        self.counts = dict.fromkeys(ICONS, 0)
        self.active = None
        self.identity = ""

    def begin(self, label):
        number = sum(self.counts.values()) + 1
        self.active = (number, label, monotonic())
        if self.enabled:
            _line(f"{self.account} 阶段 {number:02d} · {label}")

    def finish(self, status, detail):
        number, label, started = self.active
        self.active = None
        self.counts[status] += 1
        if self.enabled:
            _line(f"{self.account} 阶段 {number:02d} · {label} · {ICONS[status]} {detail} · {monotonic() - started:.2f} 秒")

    def name_account(self, payload, secrets):
        if not self.identity:
            self.identity = _identity(payload, secrets)
            if self.enabled and self.identity:
                _line(f"{self.account} 官方账号 {self.identity}")

    def report(self):
        if self.enabled:
            identity = f"（{self.identity}）" if self.identity else ""
            _line(f"{self.account}{identity} · {_statistics(self.counts)} · 耗时 {monotonic() - self.started:.2f} 秒")


def _statistics(counts):
    return (
        f"子任务统计：共 {sum(counts.values())}，成功 {counts['success']}，"
        f"已完成 {counts['already']}，跳过 {counts['skipped']}，失败 {counts['failed']}"
    )


def _result(account, result, ok, message, *, http_status=None,
            claimed=False, credits=None, before_state="", after_state=""):
    return {
        "account": account["note"], "provider": PROVIDER, "result": result, "ok": ok,
        "message": message, "http_status": http_status, "activity_code": ACTIVITY_CODE,
        "claimed": claimed, "credits": credits, "before_state": before_state,
        "after_state": after_state,
    }


def check_account(account, *, mode="claim", base_url=None, session_factory=make_session,
                  timeline=None, dry_run=False):
    timeline = Timeline(account["note"]) if timeline is None else timeline
    before = after = ""
    session = None
    try:
        timeline.begin("校验账号配置")
        base_url = _normalize_base_url(base_url or resolve_base_url())
        headers = _auth_headers(account, base_url)
        timeline.finish("success", "凭据格式和服务地址有效")
        if dry_run:
            timeline.begin("断网预演")
            timeline.finish("skipped", "跳过状态查询、福利领取和余额查询")
            return _result(account, "DRY_RUN_OK", True, "通过本地预演校验")

        session = session_factory()
        secrets = _secret_values(headers)

        def request(method, path, body=None):
            payload, status = _call_api(session, method, base_url + path, headers, body)
            timeline.name_account(payload, secrets)
            return payload, status

        def read_status():
            payload, status = request("POST", STATUS_PATH, {"activityCodes": [ACTIVITY_CODE]})
            return _status_state(payload), status

        timeline.begin("查询福利状态")
        before, status = read_status()
        after = before
        if before == "unknown":
            raise APIError("STATUS_UNRECOGNIZED", "福利状态未知或冲突，已停止领取", status)
        timeline.finish("already" if before == "claimed" else "success",
                        f"HTTP {status}，" + ("已领取" if before == "claimed" else "可领取"))

        result = "ALREADY_CLAIMED" if before == "claimed" else "AVAILABLE"
        message = "今日福利已领取" if before == "claimed" else "今日福利可领取"
        timeline.begin("领取今日福利")
        if before == "claimed" or mode == "status":
            timeline.finish("skipped", "今日已领取" if before == "claimed" else "当前为只读模式")
        else:
            receipt = {}
            try:
                receipt, claim_status = request("POST", CLAIM_PATH, {"activityCode": ACTIVITY_CODE})
                already = _claim_already(receipt)
            except APIError as exc:
                if not exc.already:
                    raise
                already = True
                claim_status = exc.http_status
            timeline.finish("already" if already else "success", f"HTTP {claim_status}，等待复核")

            timeline.begin("复核领取结果")
            after, status = read_status()
            if after == "claimed":
                result = "ALREADY_CLAIMED" if already else "CLAIMED"
                message = "今日福利已领取" if already else "今日福利领取成功"
                timeline.finish("already" if already else "success", f"HTTP {status}，已核验领取状态")
            elif not already and _status_state(receipt) == "claimed":
                result = "CLAIMED"
                message = "claim receipt confirmed（领取回执已确认）"
                timeline.finish("success", f"HTTP {status}，状态查询尚未确认，领取回执已确认")
            else:
                if already:
                    result, message = "CLAIM_CONFLICT", "领取接口提示已领取，但查询未确认"
                elif after == "claimable":
                    result, message = "CLAIM_NOT_APPLIED", "领取后仍显示可领取"
                else:
                    result, message = "READBACK_UNCONFIRMED", "领取状态无法核实"
                timeline.finish("failed", f"HTTP {status}，{message}")

        timeline.begin("查询剩余额度")
        payload, credits_status = request("GET", CREDITS_PATH)
        credits = parse_credits(payload)
        if credits is None:
            raise APIError("CREDITS_UNRECOGNIZED", "余额响应缺少可识别的数值", credits_status)
        timeline.finish("success", f"HTTP {credits_status}，剩余额度 {credits}")
        claimed = result in {"CLAIMED", "ALREADY_CLAIMED"}
        ok = claimed or result == "AVAILABLE"
        return _result(account, result, ok, f"{message}；剩余额度 {credits}", http_status=status,
                       claimed=claimed, credits=credits, before_state=before, after_state=after)
    except (APIError, ConfigError) as exc:
        result = exc.result if isinstance(exc, APIError) else "CONFIG_ERROR"
        status = exc.http_status if isinstance(exc, APIError) else None
        detail = f"{exc}（HTTP {status}）" if status else str(exc)
    except Exception:
        result, status, detail = "UNEXPECTED_ERROR", None, "处理账号时发生未预期错误"
    finally:
        close = getattr(session, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                if timeline.enabled:
                    _line(f"{timeline.account} ⚠️ 会话关闭失败")
    if timeline.active is None:
        timeline.begin("建立账号会话")
    timeline.finish("failed", detail)
    return _result(account, result, False, detail, http_status=status, before_state=before, after_state=after)


def run_accounts(accounts, *, mode="claim", base_url=None, session_factory=make_session,
                 output=emit, dry_run=False, timelines=None):
    results = []
    for account in accounts:
        _ql_log_account_entry(accounts, None)
        timeline = Timeline(account["note"], enabled=timelines is not None and output is emit)
        if timelines is not None:
            timelines.append(timeline)
        result = check_account(account, mode=mode, base_url=base_url, session_factory=session_factory,
                               timeline=timeline, dry_run=dry_run)
        timeline.report()
        results.append(result)
        output(result)
    return results


def build_summary(results):
    success = sum(result["ok"] is True for result in results)
    return {
        "provider": PROVIDER, "accounts": len(results), "success": success,
        "failed": len(results) - success, "results": results,
    }


def _notify_selected(env):
    switch = env.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in DISABLED:
        return False
    selection = env.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in ENABLED
    script = Path(__file__).resolve()
    targets = {CATALOG_ID}
    for parent in script.parents:
        if parent.name == "scripts":
            targets.add(script.relative_to(parent).as_posix())
    selectors = re.split(r"[,;\s]+", selection.strip())
    return any(selector in targets or fnmatchcase(script.name, selector) for selector in selectors)


def _notify_helper(env):
    try:
        send = getattr(import_module("notify"), "send", None)
    except Exception:
        send = None
    if callable(send):
        return send

    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if env.get("QINGLONG_NOTIFY_DIR"):
        directories.insert(0, Path(env["QINGLONG_NOTIFY_DIR"]))
    for directory in directories:
        path = directory / "notify.py"
        if not path.is_file():
            continue
        spec = util.spec_from_file_location("qinglong_notify", path)
        if spec is None or spec.loader is None:
            continue
        try:
            module = util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except Exception:
            continue
        send = getattr(module, "send", None)
        if callable(send):
            return send
    return None


def _notify(env, body, dry_run):
    # 预演可以调用本地通知入口，但禁止入口使用网络或启动外部命令。
    guard_active = dry_run
    denied = False

    def guard(event, args):
        nonlocal denied
        if not guard_active:
            return
        if event.startswith(("socket.", "subprocess.", "ctypes.")) or event in {
            "os.system", "os.exec", "os.spawn", "os.posix_spawn", "pty.spawn",
        }:
            denied = True
            raise PermissionError("断网预演禁止外部连接")

    try:
        if not _notify_selected(env):
            return "未启用"
        if dry_run:
            sys.addaudithook(guard)
        with open(os.devnull, "w", encoding="utf-8") as sink, redirect_stdout(sink), redirect_stderr(sink):
            send = _notify_helper(env)
            delivered = send(NAME, body) if send is not None else None
        if denied:
            return "预演已阻止联网"
        if send is None:
            return "未找到通知模块"
        return "发送失败" if delivered is False else ("已调用本地通知入口" if dry_run else "已调用通知入口")
    except (Exception, SystemExit):
        return "预演已阻止联网" if denied else "发送失败"
    finally:
        guard_active = False


class TaskParser(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigError("命令行参数无效，可使用 --status 或 status")


def build_parser():
    parser = TaskParser(description=NAME)
    parser.add_argument("--status", action="store_true", help="仅查询状态和余额")
    parser.add_argument("action", nargs="?", choices=("status",), help=argparse.SUPPRESS)
    return parser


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


def main(argv=None, *, env=None, session_factory=make_session, output=emit):
    settings = os.environ if env is None else env
    dry_run = settings.get(DRY_RUN_ENV, "").strip().lower() in ENABLED
    started_at = _now()
    started = monotonic()
    verbose = output is emit
    mode = "claim"
    accounts = []
    timelines = []
    if verbose:
        _ql_log_print(f"========== {NAME} ==========", flush=True)
        _line(f"开始时间 {started_at:%Y-%m-%d %H:%M:%S %z}")
    try:
        args = build_parser().parse_args(argv)
        mode = "status" if args.status or args.action == "status" else "claim"
        accounts = load_accounts(settings)
        base_url = resolve_base_url(settings)
    except ConfigError as exc:
        if verbose:
            _line(f"运行模式 {'断网预演' if dry_run else '正式运行'} · 账号数 {len(accounts)}")
        config_timeline = Timeline("任务", verbose)
        config_timeline.begin("校验任务配置")
        config_timeline.finish("failed", str(exc))
        timelines.append(config_timeline)
        result = _result({"note": "config"}, "CONFIG_ERROR", False, str(exc))
        output(result)
        results = [result]
        total, success, failed = len(accounts), 0, len(accounts)
        exit_code, status, label = 2, "configuration-error", "配置错误"
    else:
        if verbose:
            action = "查询" if mode == "status" else "领取"
            _line(f"运行模式 {'断网预演' if dry_run else '正式运行'} · {action} · 账号数 {len(accounts)}")
        results = run_accounts(accounts, mode=mode, base_url=base_url, session_factory=session_factory,
                               output=output, dry_run=dry_run, timelines=timelines)
        total = len(accounts)
        success = sum(result["ok"] is True for result in results)
        failed = total - success
        if failed:
            exit_code = 1
            status, label = ("partial-failure", "部分失败") if success else ("failure", "失败")
        elif dry_run:
            exit_code, status, label = 0, "dry-run", "预演成功"
        else:
            exit_code, status, label = 0, "success", "成功"

    counts = {key: sum(timeline.counts[key] for timeline in timelines) for key in ICONS}
    account_outcome = "预演通过" if dry_run else "成功"
    account_stats = f"账号统计：共 {total}，{account_outcome} {success}，失败 {failed}"
    body = f"{label}。{'断网预演。' if dry_run else ''}{account_stats}。{_statistics(counts)}。"
    footer, _ = random_text(dry_run=dry_run or not accounts, timeout=3.0)
    notification = _notify(settings, f"{body}\n{footer}", dry_run)
    finished = _now()
    elapsed = round(monotonic() - started, 2)
    if verbose:
        _ql_log_print("----------------------------------------", flush=True)
        _line(account_stats)
        _line(_statistics(counts))
        _line(f"总耗时 {elapsed:.2f} 秒 · 通知状态 {notification}")
        _line(f"完成时间 {finished:%Y-%m-%d %H:%M:%S %z} · 任务状态 {label}")
        summary = {
            "provider": PROVIDER, "mode": "dry-run" if dry_run else "live", "action": mode,
            "status": status, "accounts": total, "success": success, "failed": failed,
            "tasks": {"total": sum(counts.values()), **counts}, "notification": notification,
            "startedAt": started_at.isoformat(timespec="seconds"),
            "finishedAt": finished.isoformat(timespec="seconds"), "elapsedSeconds": elapsed,
            "exitCode": exit_code,
        }
        _ql_log_print("TASK_SUMMARY=" + encode_json(summary), flush=True)
    output(build_summary(results))
    if verbose:
        print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
