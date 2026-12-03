# -*- coding: utf-8 -*-
# name: zhcommerce每日签到
# cron: 45 7 * * *
# SPDX-License-Identifier: MIT
# 来源: guopenglong/automation-scripts，zhcommerce/zhcommerce_signin.py
# 参考: 同仓库 zhcommerce/notification.py（MIT）
# 上游未在这两个文件中提供额外版权声明。
"""独立维护版；仅使用 Python 标准库。

ZH_ACCOUNTS：每个非空行是一个 JSON 对象，字段为 accessToken、deviceId、
appUid、sid、lat、lon，可选 mallId（默认 201）。从本人已登录的 zhcommerce
微信小程序签到请求中获取查询参数和 JSON 请求体，勿分享请求或凭据。
兼容单账号 ZH_ACCESS_TOKEN、ZH_DEVICE_ID、ZH_APP_UID、ZH_SID、ZH_LAT、
ZH_LON、ZH_MALL_ID；不再使用上游硬编码的账号、会话及经纬度。
ZH_DRY_RUN=1 完全断网，验证配置和签名构造，不代表真实签到成功。

MIT License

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

QINGLONG_NOTIFY 控制通知；QINGLONG_NOTIFY_SCRIPTS 支持目录路径、文件名、
文件名通配符及目录编号，以逗号、分号或空白分隔，空值禁用全部。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import fnmatch
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import string
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote
from urllib.request import Request, build_opener, HTTPRedirectHandler


_QL_LOG_TITLE = 'zhcommerce每日签到'
_QL_LOG_MODE_VARS = ('ZH_DRY_RUN',)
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




TITLE = "zhcommerce每日签到"
CATALOG_ID = "cc47f2a2bfb54455"
WAP_KEYS = [
    "N94QKAZD289GQARELPOJQGZM8", "GFNCV79W9U1CYFEXQ904OI6BB",
    "C1BOEMXCP1A5KUBVQIXKGBH51", "0RU2DV7E67T7ZMPQXWAVD99MY",
    "EPOJKLVKIQQMGG9XWT9C28F5C", "8GTBBWEADC6RG237EUEC7KZFU",
    "1XP3TLH0BZMZS7TT3TF7JD500", "TNFVOH7WHTC4NCD6SI9QZ3W5N",
    "ZZNEL2ULF9TPAC9NU3493GL7I", "8SABWT2MB1JOHOM02QVN36TGI",
]
API_BASE = "https://m.zhcommerce.com/api/v3"
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 26_4 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 "
    "MicroMessenger/8.0.70(0x18004634) NetType/WIFI Language/zh_CN"
)
TRUE = {"1", "true", "yes", "on"}
FALSE = {"0", "false", "no", "off"}
REQUIRED = ("accessToken", "deviceId", "appUid", "sid", "lat", "lon")
LEGACY = dict(zip(REQUIRED, (
    "ZH_ACCESS_TOKEN", "ZH_DEVICE_ID", "ZH_APP_UID", "ZH_SID", "ZH_LAT", "ZH_LON"
)))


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
    """只携带可公开的固定错误说明。"""


def log(text):
    _ql_log_print(f"[{time.strftime('%H:%M:%S')}] {text}", flush=True)


def env(name, default=""):
    return os.environ.get(name, default).strip()


def load_lines():
    if "ZH_ACCOUNTS" in os.environ:
        lines = [s.strip() for s in os.environ["ZH_ACCOUNTS"].splitlines() if s.strip()]
        if not lines:
            raise TaskError("ZH_ACCOUNTS 不能为空；每行填写一个账号 JSON")
        return lines
    if any(env(v) for v in LEGACY.values()):
        data = {k: env(v) for k, v in LEGACY.items()}
        data["mallId"] = env("ZH_MALL_ID", "201")
        return [json.dumps(data)]
    raise TaskError("缺少 ZH_ACCOUNTS；也可使用完整的旧版单账号变量")


def parse_account(line):
    try:
        account = json.loads(line)
    except (ValueError, TypeError):
        raise TaskError("账号格式错误，须为单行 JSON 对象") from None
    if not isinstance(account, dict):
        raise TaskError("账号须为 JSON 对象")
    for key in REQUIRED:
        value = account.get(key)
        if isinstance(value, bool) or not isinstance(value, (str, int, float)) or str(value).strip() == "":
            raise TaskError(f"账号缺少有效字段 {key}")
    for key in ("accessToken", "deviceId", "appUid", "sid"):
        if not isinstance(account[key], str) or any(ord(c) < 32 for c in account[key]):
            raise TaskError(f"账号字段 {key} 必须是无控制字符的字符串")
    for key, bound in (("lat", 90), ("lon", 180)):
        try:
            value = float(account[key])
        except (ValueError, TypeError, OverflowError):
            raise TaskError(f"账号字段 {key} 必须是数字") from None
        if not math.isfinite(value) or abs(value) > bound:
            raise TaskError(f"账号字段 {key} 超出有效范围")
        account[key] = value
    mall = account.get("mallId", "201")
    if isinstance(mall, bool) or not isinstance(mall, (str, int)) or not str(mall).isdigit():
        raise TaskError("mallId 必须是商场编号")
    account["mallId"] = str(mall)
    return account


def build_request_config(account):
    timestamp = int(time.time())
    body = {k: account[k] for k in ("lat", "lon", "mallId")}
    body_json = json.dumps(body, separators=(",", ":"), ensure_ascii=False)
    params = {
        "currentPageType": "user", "clientType": "mini_weixin", "appVersion": "3.2.73",
        "customVersion": "9", "osVersion": "iOS 26.4", "model": "iPhone 15 pro max<iPhone16,2>",
        "clientAppName": "memberClient", "rnd": "".join(random.SystemRandom().choices(
            string.digits + string.ascii_uppercase + string.ascii_lowercase, k=30)),
        "appKey": "OW5OGNWC", "sid": account["sid"], "appUid": account["appUid"],
        "deviceId": account["deviceId"], "sdkVersion": "3.15.2", "programVersion": "8.0.70",
        "sceneValue": "1104", "mallId": account["mallId"], "timestamp": timestamp,
        "accessToken": account["accessToken"],
    }
    sign_params = dict(params, body=body_json)
    source = "&".join(f"{k}={sign_params[k]}" for k in sorted(sign_params)
                      if sign_params[k] not in ("", None)) + WAP_KEYS[timestamp % 10]
    params["sign"] = hashlib.sha256(source.encode("utf-8")).hexdigest()
    params["signType"] = "sha"
    url = f"{API_BASE}/member/{quote(account['appUid'], safe='')}/signs?{urlencode(params)}"
    headers = {
        "Content-Type": "application/json", "EncryptBody": "false", "Mobcb-Encrypt": "true",
        "User-Agent": DEFAULT_USER_AGENT,
        "Referer": "https://servicewechat.com/wxd4680abecbc3f014/339/page-frame.html",
    }
    return Request(url, data=body_json.encode("utf-8"), headers=headers, method="POST")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def perform_request(request):
    # 签到是写操作：不自动重试，禁止跟随跳转，避免凭据泄漏或重复请求。
    try:
        with build_opener(NoRedirect()).open(request, timeout=30) as response:
            if response.status != 200:
                raise TaskError("HTTP 状态异常，签到未确认")
            data = response.read(1024 * 1024 + 1)
    except HTTPError as exc:
        status = exc.code
        exc.close()
        raise TaskError(f"HTTP {status}，签到未确认") from None
    except (URLError, TimeoutError, OSError, ValueError):
        raise TaskError("网络请求失败或超时，签到未确认；请稍后检查签到状态") from None
    if len(data) > 1024 * 1024:
        raise TaskError("响应过大，签到未确认")
    try:
        result = json.loads(data)
    except (ValueError, UnicodeError):
        raise TaskError("响应不是有效 JSON，签到未确认") from None
    if not isinstance(result, dict):
        raise TaskError("响应结构异常，签到未确认")
    return result


def display_identity(result, secrets):
    body = result.get("body")
    containers = [result]
    if isinstance(body, dict):
        containers.insert(0, body)
        for key in ("member", "user", "userInfo", "memberInfo"):
            if isinstance(body.get(key), dict):
                containers.append(body[key])
    for data in containers:
        for key in ("nickname", "nickName", "username", "userName", "displayName", "publicUid", "uid"):
            value = data.get(key)
            if not isinstance(value, (str, int)) or isinstance(value, bool):
                continue
            text = str(value)
            # 官方公开身份原样展示；疑似手机号、凭据及控制字符则不输出。
            if (not text or any(ord(c) < 32 for c in text)
                    or re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", text)
                    or re.search(r"cookie|token|session|bearer", text, re.I)
                    or any(secret and secret in text for secret in secrets)):
                continue
            log(f"账号身份（{key}）：{text}")
            return


def safe_number(value):
    if isinstance(value, bool):
        return "未提供"
    if isinstance(value, (str, int, float)) and re.fullmatch(r"\d{1,12}(?:\.\d{1,4})?", str(value)):
        return str(value)
    return "未提供"


def notification_selected():
    switch = env("QINGLONG_NOTIFY", "auto").lower()
    if switch in FALSE:
        return False
    if switch in TRUE:
        return True
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return True  # 此维护任务列入默认通知名单。
    selectors = re.split(r"[,;\s]+", os.environ["QINGLONG_NOTIFY_SCRIPTS"].strip())
    names = (CATALOG_ID, "zhcommerce/zhcommerce_signin.py", "zhcommerce_signin.py",
             "candidate.py", Path(__file__).name, str(Path(__file__).resolve()))
    return any(fnmatch.fnmatchcase(name, selector) for selector in selectors if selector for name in names)


def notify_summary(body, dry):
    if not notification_selected():
        return "已禁用"
    if dry:
        log("通知：断网预演，仅生成脱敏摘要，不加载或调用通知模块")
        return "预演未发送"
    # 通知适配器在子进程中执行，隔离其日志/异常；失败不改变业务退出码。
    python_code = '''
import importlib.util,json,sys
title,body,path=json.loads(sys.stdin.read())
if path:
    spec=importlib.util.spec_from_file_location("ql_notice",path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
else:
    import notify as module
module.send(title,body)
'''
    js_code = '''let s='';process.stdin.on('data',x=>s+=x);process.stdin.on('end',async()=>{
try {let [title,body,path]=JSON.parse(s);await require(path).sendNotify(title,body);}
catch(e){process.exitCode=1;}});'''
    roots = ([Path(env("QINGLONG_NOTIFY_DIR"))] if env("QINGLONG_NOTIFY_DIR") else [])
    roots += [Path("/ql/data/scripts"), Path("/ql/scripts")]
    attempts = [([sys.executable, "-c", python_code], "")]
    for root in roots:
        if (root / "notify.py").is_file():
            attempts.append(([sys.executable, "-c", python_code], str((root / "notify.py").resolve())))
    for root in roots:
        if (root / "sendNotify.js").is_file():
            attempts.append((["node", "-e", js_code], str((root / "sendNotify.js").resolve())))
    for command, path in attempts:
        try:
            outcome = subprocess.run(command, input=json.dumps([TITLE, body, path]), text=True,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            if outcome.returncode == 0:
                return "已发送"
        except (OSError, subprocess.TimeoutExpired):
            pass
    log("⚠️ 通知适配器不可用或发送失败，保留业务退出码")
    return "不可用或失败"


def main():
    start = time.monotonic()
    start_time = time.strftime("%Y-%m-%d %H:%M:%S %z")
    dry = env("ZH_DRY_RUN").lower() in TRUE
    log(f"========== {TITLE} ==========")
    log(f"开始时间：{start_time}；模式：{'断网预演' if dry else '正式签到'}")
    accounts = []
    config_error = False
    try:
        lines = load_lines()
    except TaskError as exc:
        lines = []
        config_error = True
        log(f"❌ 阶段 1 配置检查：{exc}")
    log(f"账号数量：{len(lines)}")
    # 提前收集所有账号敏感值，仅用于防止身份字段意外回显凭据。
    secrets = [env(v) for v in LEGACY.values() if env(v)]
    for line in lines:
        try:
            data = json.loads(line)
            if isinstance(data, dict):
                secrets.extend(str(data[k]) for k in ("accessToken", "deviceId", "appUid", "sid") if data.get(k))
        except (ValueError, TypeError):
            pass
    for index, line in enumerate(lines, 1):
        began = time.monotonic()
        status = "failure"
        log(f"--- 账号 {index} ---")
        try:
            stage = time.monotonic()
            account = parse_account(line)
            request = build_request_config(account)
            log(f"阶段 1 参数与签名构造：✅ 完成，耗时 {time.monotonic()-stage:.3f} 秒")
            stage = time.monotonic()
            if dry:
                status = "dry-run"
                log("阶段 2 签到：⏭️ DRY_RUN_OK 配置有效；未请求业务接口或通知服务")
            else:
                result = perform_request(request)
                display_identity(result, secrets)
                code = result.get("errorCode")
                if code == "PUB-00000":
                    status = "success"
                    body = result.get("body")
                    body = body if isinstance(body, dict) else {}
                    log("阶段 2 签到：✅ 签到成功")
                    log(f"奖励积分：{safe_number(body.get('signInCreditValue', 0))}；连续签到：{safe_number(body.get('continuousDays'))} 天")
                elif code == "MBR-00029":
                    status = "already-complete"
                    log("阶段 2 签到：☑️ 今天已签到")
                else:
                    raise TaskError("接口未返回已知签到成功码或已签到码")
            log(f"阶段 2 完成，耗时 {time.monotonic()-stage:.3f} 秒")
        except TaskError as exc:
            log(f"❌ 账号 {index}：{exc}；阶段耗时 {time.monotonic()-stage:.3f} 秒")
        except Exception:
            log(f"❌ 账号 {index}：内部处理失败；已抑制异常详情；阶段耗时 {time.monotonic()-stage:.3f} 秒")
        row = {"account": index, "status": status, "total": 1,
               "success": int(status == "success"), "alreadyComplete": int(status == "already-complete"),
               "skipped": int(status == "dry-run"), "failed": int(status == "failure"),
               "elapsedSeconds": round(time.monotonic()-began, 3)}
        accounts.append(row)
        log(f"账号 {index} 统计：总任务 1；成功 {row['success']}；已完成 {row['alreadyComplete']}；跳过 {row['skipped']}；失败 {row['failed']}；耗时 {row['elapsedSeconds']} 秒")
    failed = sum(a["failed"] for a in accounts)
    successful = sum(a["status"] in ("success", "already-complete") for a in accounts)
    exit_code = int(config_error or failed > 0)
    status = ("configuration-error" if config_error else "partial-failure" if failed and failed < len(accounts)
              else "failure" if failed else "dry-run" if dry else "success")
    message = (f"{TITLE}；状态：{status}；账号总数 {len(accounts)}，成功 {successful}，"
               f"失败 {failed}，预演 {sum(a['skipped'] for a in accounts)}；配置错误 {int(config_error)}")
    log("阶段 3 通知汇总")
    notice_start = time.monotonic()
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    try:
        notification = notify_summary((message + "\n" + _ql_run_footer), dry)
    except Exception:
        notification = "不可用或失败"
        log("⚠️ 通知处理失败，保留业务退出码")
    log(f"阶段 3 完成，耗时 {time.monotonic()-notice_start:.3f} 秒")
    log("----------------------------------------")
    log(message)
    totals = {key: sum(a[key] for a in accounts) for key in ("total", "success", "alreadyComplete", "skipped", "failed")}
    log(f"子任务统计：总数 {totals['total']}；成功 {totals['success']}；已完成 {totals['alreadyComplete']}；跳过 {totals['skipped']}；失败 {totals['failed']}")
    log(f"通知状态：{notification}；总耗时：{time.monotonic()-start:.3f} 秒")
    finish = time.strftime("%Y-%m-%d %H:%M:%S %z")
    log(f"完成时间：{finish}；最终状态：{status}；退出码：{exit_code}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps({"task": TITLE, "status": status, "dryRun": dry,
          "accountCount": len(accounts), "successfulAccounts": successful, "failedAccounts": failed,
          "configurationError": config_error, "accounts": accounts, "tasks": totals,
          "notification": notification, "startedAt": start_time, "finishedAt": finish,
          "elapsedSeconds": round(time.monotonic()-start, 3), "exitCode": exit_code}, ensure_ascii=False))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
