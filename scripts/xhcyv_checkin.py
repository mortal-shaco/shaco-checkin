# -*- coding: utf-8 -*-
# name: 芯幻签到
# cron: 5 10 * * *
# new Env('芯幻签到');
# 来源 zephyr-xiao/qinglong-script，作者 zephyr_xiao
# 原路径 xhcyv_checkin/xhcyv_checkin.py
# 上游提交 faba139086e3fc0c3f86b0cc9281b126947353e3
# SPDX-License-Identifier: MIT
"""芯幻每日签到。Python 3，青龙 Python 依赖 requests。站点需要验证时，先在官网登录并更新 x_bbs_token。

XHCYV_ACCOUNTS 必填，每个非空行一个账号。账号#密码，也兼容账号:密码、
账号&密码，按最早出现的字段分隔符只切一次，后续密码原样保留。
也可每行直接填写 x_bbs_token（JWT，以 eyJ 开头）。登录 https://xhcyv.com，
在浏览器开发者工具 Application/Cookies 复制本站 x_bbs_token，勿分享凭据。
账号密码来自本人注册信息。验证码或两步验证无法自动完成时可改用 Cookie 凭证。
兼容 XHCYV_TOKEN（每行一个，不再用 & 分账号）、XHCYV_ACCOUNT/XHCYV_PASSWORD。
兼容变量与主变量同时存在时保留上游的追加语义，建议只使用主变量避免重复执行。

XHCYV_DRY_RUN=1 完全断网预演，--check 在线查询凭证和签到状态，不提交签到。
XHCYV_TIMEOUT 默认30秒，XHCYV_PROXY 可配置代理（或标准 HTTPS_PROXY/HTTP_PROXY）。
XHCYV_DEBUG=1 只输出脱敏请求步骤，不输出响应、签名、凭据或验证码。
XHCYV_CACHE=1 显式启用脚本同目录 xhcyv_token.json 缓存，默认不读写磁盘凭据。
XHCYV_NOTIFY 默认 true，XHCYV_NOTIFY_ONLY_FAIL 默认 false，保留失败通知筛选。
QINGLONG_NOTIFY=auto 默认列入通知；0 关闭，1 开启。QINGLONG_NOTIFY_SCRIPTS
设置后替换默认选择，支持目录相对路径、文件名、glob、目录编号及 *。
QINGLONG_NOTIFY_DIR 可指定青龙 notify.py/sendNotify.js 所在目录。
断网预演只模拟通知，不加载或执行外部通知模块。

MIT License
Copyright (c) zephyr_xiao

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

import base64
import fnmatch
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path


_QL_LOG_TITLE = '芯幻签到'
_QL_LOG_MODE_VARS = ('XHCYV_DRY_RUN',)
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



TITLE = '芯幻签到'
CATALOG = '40d0b5035381a2e2'
SITE = 'https://xhcyv.com'
API = 'https://api.xhcyv.com/api/v1'
CACHE = Path(__file__).resolve().with_name('xhcyv_token.json')
requests = None  # 延迟导入，断网预演仅用标准库
SECRETS = []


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


def enabled(name, default=False):
    value = os.getenv(name, '').strip().lower()
    return default if not value else value in ('1', 'true', 'yes', 'on', 'y')


def clean(value):
    text = str(value)
    for secret in sorted(set(SECRETS), key=len, reverse=True):
        if secret:
            text = text.replace(secret, '[已隐藏]')
    text = re.sub(r'\b(?:\+?86[- ]?)?1[3-9]\d{9}\b', '[手机号已隐藏]', text)
    return ''.join(c if c.isprintable() else ' ' for c in text)


def log(text):
    _ql_log_print(f'[{datetime.now():%H:%M:%S}] {clean(text)}', flush=True)


class TaskError(Exception):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


class VerificationStop(TaskError):
    pass


def parse_accounts():
    entries = []
    raw = os.getenv('XHCYV_ACCOUNTS', '')
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith('eyJ') and line.count('.') == 2:
            entries.append({'token': line})
            SECRETS.append(line)
            continue
        delimiters = [(line.index(s), s) for s in ('#', ':', '&') if s in line]
        if not delimiters:
            entries.append({'error': '账号行缺少账号与密码分隔符'})
            SECRETS.append(line)
            continue
        _, delimiter = min(delimiters)
        account, password = line.split(delimiter, 1)
        account = account.strip()
        SECRETS.extend([password, line])
        entries.append({'account': account, 'password': password} if account and password
                       else {'error': '账号或密码为空'})
    single = os.getenv('XHCYV_ACCOUNT', '').strip()
    password = os.getenv('XHCYV_PASSWORD', '')
    if single or password:
        SECRETS.append(password)
        entries.insert(0, {'account': single, 'password': password} if single and password
                       else {'error': '兼容单账号变量缺少账号或密码'})
    tokens = []
    for line in os.getenv('XHCYV_TOKEN', '').splitlines():
        token = line.strip()
        if token:
            SECRETS.append(token)
            tokens.append({'token': token} if '&' not in token else
                          {'error': 'XHCYV_TOKEN 必须每行一个凭据，不能用 & 分账号'})
    unique = {}
    for index,entry in enumerate(tokens + entries):
        key = ('token', entry['token']) if 'token' in entry else (
            ('account',entry['account']) if 'account' in entry else ('invalid',index))
        unique.setdefault(key,entry)
    return list(unique.values())


def token_exp(token):
    try:
        part = token.split('.')[1]
        return int(json.loads(base64.urlsafe_b64decode(part + '=' * (-len(part) % 4))).get('exp', 0))
    except (ValueError, TypeError, IndexError, UnicodeError):
        return 0


def read_cache():
    if not enabled('XHCYV_CACHE'):
        return {}
    try:
        data = json.loads(CACHE.read_text(encoding='utf-8')).get('accounts', {})
        if isinstance(data, dict):
            for entry in data.values():
                if isinstance(entry, dict) and isinstance(entry.get('token'), str):
                    SECRETS.append(entry['token'])
            return data
    except FileNotFoundError:
        pass
    except Exception:
        log('⚠️ 凭据缓存不可读，将重新登录')
    return {}


def save_cache(cache, key, token):
    if token:
        cache[key] = {'token': token, 'exp': token_exp(token)}
    else:
        cache.pop(key, None)
    if not enabled('XHCYV_CACHE'):
        return
    temp_path = None
    try:
        # 锁定跨进程读改写，避免覆盖其他账号最近写入的缓存。
        import fcntl
        lock_fd = os.open(str(CACHE) + '.lock', os.O_CREAT | os.O_RDWR, 0o600)
        with os.fdopen(lock_fd, 'w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            merged = read_cache()
            if token:
                merged[key] = cache[key]
            else:
                merged.pop(key, None)
            fd, temp_path = tempfile.mkstemp(prefix='.xhcyv_token.', dir=str(CACHE.parent))
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                json.dump({'accounts': merged}, handle, ensure_ascii=False)
            os.replace(temp_path, CACHE)
            temp_path = None
    except Exception:
        log('⚠️ 凭据缓存保存失败，本次业务结果保留')
    finally:
        if temp_path:
            os.unlink(temp_path)


class Client:
    def __init__(self, timeout):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 Chrome/131.0.0.0 Safari/537.36',
            'Accept': 'application/json', 'Content-Type': 'application/json',
            'Accept-Language': 'zh-CN,zh;q=0.9', 'Origin': SITE, 'Referer': SITE + '/',
        })
        for name in ('XHCYV_PROXY', 'HTTPS_PROXY', 'https_proxy', 'HTTP_PROXY', 'http_proxy'):
            proxy = os.getenv(name, '').strip()
            if proxy:
                SECRETS.append(proxy)
                self.session.proxies.update({'http': proxy, 'https': proxy})
                break

    def call(self, method, url, token='', body=None):
        headers = {'Authorization': 'Bearer ' + token} if token else {}
        attempts = 3 if method == 'GET' else 1
        for attempt in range(attempts):
            start = time.monotonic()
            if enabled('XHCYV_DEBUG'):
                log(f'请求 {method} {url}')
            try:
                with self.session.request(method, url, headers=headers, json=body,
                                          timeout=self.timeout, allow_redirects=False,
                                          stream=True) as response:
                    if response.status_code == 401:
                        raise TaskError('凭据失效，请更新本站 x_bbs_token', 10002)
                    http_status = response.status_code
                    if http_status in {403,412,418,429,503}:
                        raise VerificationStop('服务要求验证或限制请求，请在官网核对 x_bbs_token', http_status)
                    if http_status >= 500 or 300 <= http_status < 400:
                        raise TaskError(f'HTTP 请求失败（{http_status}）')
                    raw = bytearray()
                    for chunk in response.iter_content(8192):
                        raw.extend(chunk)
                        if len(raw) > 2 * 1024 * 1024:
                            raise TaskError('接口响应超过大小限制')
                    try:
                        payload = json.loads(raw)
                    except (ValueError, UnicodeError):
                        raise TaskError('接口未返回有效 JSON') from None
                break
            except requests.RequestException:
                if attempt + 1 == attempts:
                    raise TaskError('网络、代理或 TLS 请求失败，请检查连接配置') from None
                log(f'⚠️ 读取请求连接失败，等待 {3 * (attempt + 1)} 秒后重试')
                time.sleep(3 * (attempt + 1))
            finally:
                log(f'请求 {method} 完成，耗时 {time.monotonic() - start:.2f} 秒')
        if not isinstance(payload, dict) or type(payload.get('code')) is not int:
            raise TaskError('接口缺少有效业务码')
        code = payload['code']
        message = str(payload.get('message') or payload.get('msg') or '')
        if code in {10006,10007,10008} or re.search(
                r'captcha|验证码|人机验证|安全验证|风控|请求频繁|限流',message,re.I):
            raise VerificationStop('服务要求验证或限制请求，请在官网核对 x_bbs_token',code)
        if code != 0:
            messages = {10002: '凭据失效', 10006: '请求频繁，请稍后重试',
                        10007: '需要图形验证码', 10008: '图形验证码错误',
                        10009: '站点维护中', 11003: '账号或密码错误',
                        11004: '账号被封禁', 11006: '今日已签到', 11008: '邮箱未验证'}
            raise TaskError(messages.get(code, '接口返回未成功的业务码'), code)
        if not 200 <= http_status < 300:
            raise TaskError(f'HTTP 请求失败（{http_status}）')
        data = payload.get('data')
        if data is None:
            return {}
        if not isinstance(data, dict):
            raise TaskError('接口数据结构异常')
        return data

    def login(self, account, password):
        data = self.call('POST', SITE + '/api/session/login',
                         body={'account': account, 'password': password})
        if data.get('two_factor_required'):
            raise VerificationStop('需要两步验证，请在官网登录后提供 x_bbs_token')
        tokens = [cookie.value for cookie in self.session.cookies
                  if cookie.name == 'x_bbs_token' and cookie.value]
        if len(set(tokens)) != 1:
            raise TaskError('登录未返回唯一的 x_bbs_token Cookie')
        token = tokens[0]
        SECRETS.append(token)
        return token, data.get('user') or {}


def show_identity(user):
    if not isinstance(user, dict):
        return
    for key in ('nickname', 'username', 'display_name', 'uid'):
        value = user.get(key)
        if isinstance(value, (str, int)) and str(value):
            log(f'官方身份 {key} {value}')
    details = []
    for key, label in (('points', '当前积分'), ('level_name', '等级')):
        value = user.get(key)
        if key == 'level_name' and isinstance(value, str):
            details.append(f'{label} {value}')
        elif type(value) in (int, float):
            details.append(f'{label} {value}')
    if details:
        log('，'.join(details))


def show_reward(data):
    for key, label in (('points', '签到积分'), ('day_order', '今日名次'), ('streak', '连签天数'),
                       ('bonus', '连签奖励'), ('member_bonus', '会员加成')):
        value = data.get(key)
        if type(value) in (int, float):
            log(f'{label} {value}')


@contextmanager
def stage(stats, number, title):
    start = time.monotonic()
    log(f'阶段 {number} {title} 开始')
    stats['total'] += 1
    completed_before = stats['alreadyComplete'] + stats['skipped']
    try:
        yield
    except Exception:
        stats['failed'] += 1
        log(f'❌ 阶段 {number} {title} 失败，耗时 {time.monotonic() - start:.2f} 秒')
        raise
    else:
        if stats['alreadyComplete'] + stats['skipped'] == completed_before:
            stats['success'] += 1
        log(f'✅ 阶段 {number} {title} 完成，耗时 {time.monotonic() - start:.2f} 秒')


def run_account(entry, cache, timeout, dry, check, stats):
    with stage(stats, 1, '配置检查'):
        if 'error' in entry:
            raise TaskError(entry['error'])
    if dry:
        for number, title in ((2, '正常认证'), (3, '签到状态查询'), (4, '签到提交与积分查询')):
            log(f'⏭️ 阶段 {number} {title} 断网预演跳过，耗时 0.00 秒')
            stats['total'] += 1
            stats['skipped'] += 1
        log('DRY_RUN_OK 配置预演通过，未验证真实业务')
        return 'dry-run'
    client = Client(timeout)
    try:
        with stage(stats, 2, '认证与签到状态查询'):
            key = entry.get('account', '')
            cached = cache.get(key, {})
            token = entry.get('token', '')
            if not token and isinstance(cached, dict):
                token = cached.get('token', '')
                if not isinstance(token, str):
                    token = ''
                expiry = token_exp(token)
                if expiry and expiry < time.time() + 3600:
                    token = ''
            status = None
            if token:
                try:
                    status = client.call('GET', API + '/users/me/signin', token)
                except TaskError as error:
                    if error.code != 10002 or not key:
                        raise
                    save_cache(cache, key, '')
                    token = ''
                    log('凭据失效，重新登录')
            if not token:
                token, user = client.login(entry['account'], entry['password'])
                show_identity(user)
                save_cache(cache, key, token)
                status = client.call('GET', API + '/users/me/signin', token)
            if type(status.get('signed')) is not bool:
                raise TaskError('签到状态缺少布尔字段 signed，停止提交')
            if status['signed']:
                log('☑️ 今日已签到')
                record = status.get('record')
                show_reward(record if isinstance(record, dict) else status)
                stats['alreadyComplete'] += 1
        with stage(stats, 3, '签到处理'):
            if status['signed'] or check:
                log('⏭️ 跳过签到提交' if check else '☑️ 今日已签到，无需重复提交')
                stats['skipped'] += 1
            else:
                try:
                    result = client.call('POST', API + '/users/me/signin', token)
                    log('✅ 签到成功（业务码 0）')
                    show_reward(result)
                except TaskError as error:
                    if error.code != 11006:
                        if error.code == 10002 and key:
                            save_cache(cache, key, '')
                        raise
                    log('☑️ 今日已签到（业务码 11006）')
                    stats['alreadyComplete'] += 1
        with stage(stats, 4, '账号身份与积分查询'):
            try:
                user = client.call('GET', API + '/users/me', token)
                show_identity(user)
            except VerificationStop:
                raise
            except TaskError:
                stats['skipped'] += 1
                log('⚠️ 附加身份与积分查询失败，已验证的签到或自检结果保留')
        log('✅ 自检通过' if check else '✅ 账号签到流程完成')
        return 'success'
    finally:
        client.session.close()


def notification(body, dry, failed):
    switch = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    if switch in ('0', 'false', 'no', 'off') or not enabled('XHCYV_NOTIFY', True):
        return 'disabled'
    if enabled('XHCYV_NOTIFY_ONLY_FAIL') and not failed:
        return 'success-filtered'
    selection = os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    if selection is not None:
        patterns = re.split(r'[,;\s]+', selection.strip())
        selectors = (CATALOG, Path(__file__).name, 'xhcyv_checkin/xhcyv_checkin.py',
                     'xhcyv_checkin.py', 'checkin/xhcyv_checkin.py', 'output/candidate.py')
        if not any(fnmatch.fnmatch(s, p) for p in patterns if p for s in selectors):
            return 'not-selected'
    if dry:
        log('📨 断网预演模拟通知，未调用通知模块')
        return 'dry-run-simulated'
    # 子进程隔离通知输出和超时，通知异常不会覆盖业务退出码。
    python_sender = '''import importlib.util, sys
from pathlib import Path
body = sys.stdin.read()
try:
    from notify import send
except ImportError:
    send = None
    for directory in sys.argv[1:]:
        path = Path(directory) / 'notify.py'
        if path.is_file():
            sys.path.insert(0, str(path.parent))
            spec = importlib.util.spec_from_file_location('qinglong_notify', path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = module.send
            break
if send is None:
    sys.exit(3)
send('芯幻签到', body)
'''
    dirs = [p for p in (os.getenv('QINGLONG_NOTIFY_DIR'), '/ql/data/scripts', '/ql/scripts') if p]
    try:
        result = subprocess.run([sys.executable, '-c', python_sender, *dirs], input=body,
                                text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                timeout=30, check=False)
        if result.returncode == 0:
            return 'sent'
        if result.returncode != 3:
            return 'failed'
        for directory in dirs:
            path = Path(directory) / 'sendNotify.js'
            if path.is_file():
                js = "let b='';process.stdin.setEncoding('utf8');process.stdin.on('data',x=>b+=x);process.stdin.on('end',async()=>{try{await require(process.argv[1]).sendNotify('芯幻签到',b)}catch(e){process.exitCode=1}})"
                result = subprocess.run(['node', '-e', js, str(path)], input=body, text=True,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        timeout=30, check=False)
                return 'sent' if result.returncode == 0 else 'failed'
        return 'unavailable'
    except Exception:
        return 'failed'


def main():
    global requests
    start = time.monotonic()
    dry = enabled('XHCYV_DRY_RUN')
    check = '--check' in sys.argv[1:]
    entries = parse_accounts()
    log('=' * 60)
    log(f'🚀 {TITLE} 开始时间 {datetime.now():%Y-%m-%d %H:%M:%S}')
    log(f'模式 {"断网预演" if dry else "在线自检" if check else "正式签到"}，账号数 {len(entries)}')
    error = None
    try:
        if any(arg != '--check' for arg in sys.argv[1:]):
            raise TaskError('仅支持 --check 参数')
        timeout = int(os.getenv('XHCYV_TIMEOUT', '30'))
        if not 1 <= timeout <= 300:
            raise TaskError('XHCYV_TIMEOUT 必须为 1 至 300 秒')
        if not entries:
            raise TaskError('未配置账号，请设置 XHCYV_ACCOUNTS，每行一个账号#密码或本站凭据')
        if not dry:
            try:
                import requests as requests_module
                requests = requests_module
            except ImportError:
                raise TaskError('缺少公开依赖 requests，请在青龙 Python 依赖管理中安装') from None
    except TaskError as exc:
        error = str(exc)
    except ValueError:
        error = 'XHCYV_TIMEOUT 必须为整数秒'
    results = []
    stopped = False
    if error:
        log(f'❌ 配置错误 {error}')
    else:
        cache = {} if dry else read_cache()
        for index, entry in enumerate(entries, 1):
            begin = time.monotonic()
            stats = dict(total=0, success=0, alreadyComplete=0, skipped=0, failed=0)
            log(f'账号 {index}/{len(entries)} 开始')
            try:
                if stopped:
                    result = 'skipped'
                    stats.update(total=4,skipped=4)
                    log('⏭️ 已有服务验证或限流提示，停止后续账号请求，耗时 0 秒')
                else:
                    result = run_account(entry, cache, timeout, dry, check, stats)
            except VerificationStop as exc:
                stopped = True
                result = 'failure'
                log(f'🛑 账号 {index} {exc}')
            except TaskError as exc:
                result = 'failure'
                log(f'❌ 账号 {index} {exc}')
            except Exception:
                result = 'failure'
                log(f'❌ 账号 {index} 发生异常，详细内容已隐藏')
            elapsed = round(time.monotonic() - begin, 2)
            log(f'账号 {index} 统计 总任务 {stats["total"]}，成功 {stats["success"]}，'
                f'已完成 {stats["alreadyComplete"]}，跳过 {stats["skipped"]}，'
                f'失败 {stats["failed"]}，耗时 {elapsed} 秒，状态 {result}')
            results.append({'account': index, 'status': result, 'tasks': stats, 'seconds': elapsed})
            if not dry and not stopped and index < len(entries):
                time.sleep(1)
    success = sum(r['status'] == 'success' for r in results)
    simulated = sum(r['status'] == 'dry-run' for r in results)
    skipped = sum(row['status']=='skipped' for row in results)
    failed = len(entries) - success - simulated - skipped
    code = 1 if error or failed else 0
    status = ('configuration-error' if error else 'partial-failure' if failed and (success or simulated)
              else 'failure' if failed else 'dry-run' if dry else 'success')
    body = f'{TITLE}，状态 {status}，账号总数 {len(entries)}，成功 {success}，失败 {failed}，预演通过 {simulated}'
    _ql_run_footer, _ = random_text(dry_run=dry or stopped or bool(error), timeout=3.0)
    notify_status = notification((clean(body) + "\n" + _ql_run_footer), dry, bool(code))
    totals = {key: sum(r['tasks'][key] for r in results)
              for key in ('total', 'success', 'alreadyComplete', 'skipped', 'failed')}
    log('-' * 60)
    log(body)
    log(f'子任务统计 {json.dumps(totals, ensure_ascii=False)}')
    log(f'通知状态 {notify_status}，总耗时 {time.monotonic() - start:.2f} 秒')
    log(f'完成时间 {datetime.now():%Y-%m-%d %H:%M:%S}，最终状态 {status}')
    summary = dict(status=status, accounts=len(entries), success=success, failed=failed,
                   dryRunPassed=simulated, skipped=skipped, tasks=totals, results=results,
                   notification=notify_status, exitCode=code)
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return code


if __name__ == '__main__':
    sys.exit(main())
