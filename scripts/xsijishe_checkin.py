# -*- coding: utf-8 -*-
# name: 司机社签到
# cron: 49 9,20 * * *
# new Env('司机社签到');
# 上游作者: zephyr_xiao
# 来源: zephyr-xiao/qinglong-script / xsijishe_checkin/xsijishe_checkin.py
# MIT License
# Copyright (c) zephyr_xiao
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
"""
司机社签到，Python 3.10+，依赖 requests。遇官网验证或限流时停止该站请求。
SIJISHE_ACCOUNTS 必填，每个非空行一个账号，可混用以下格式。
邮箱&密码（仅在第一个 & 处分割，密码中的 &、=、; 均保留），或浏览器完整 Cookie。
从司机社登录页面取得自己的注册邮箱和密码，或登录后在开发者工具网络面板
查看本人站内请求的 Cookie 请求头。Cookie 只用于已配置域名或默认首个域名。
SIJISHE_HOST 可锁定经本人核实的镜像裸域名。默认依次尝试内置镜像，全部失败后
以独立无凭据 HTTP 请求读取发布页 47447.net 的普通链接。无法解析挑战页时失败，
请从发布页人工核实后设置 SIJISHE_HOST。脚本不安装或调用浏览器。
SIJISHE_PROXY 可设置 HTTP(S) 代理。TLS 始终校验，禁止跨域重定向传递凭据。
SIJISHE_DRY_RUN=1 完全断网，仅校验参数、打印计划，不读写 Cookie 缓存。
缓存默认使用脚本旁 xsijishe_cookie.json，兼容原缓存格式，权限 0600、锁定及原子更新。
SIJISHE_CACHE_FILE 可调整缓存位置。该文件含凭据，请存放于私人目录。
SIJISHE_DEBUG=true 仅增加脱敏统计。保留 SIJISHE_NOTIFY 和
SIJISHE_NOTIFY_ONLY_FAIL 开关。QINGLONG_NOTIFY 显式开关优先，auto 按
QINGLONG_NOTIFY_SCRIPTS 清单选择；未设置清单时沿用本脚本默认通知。
通知器不可用不会改变业务退出码。预演仅准备通知摘要，保证不联网。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import fnmatch
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime
from html import unescape
from urllib.parse import urlsplit, urljoin


_QL_LOG_TITLE = '司机社签到'
_QL_LOG_MODE_VARS = ('SIJISHE_DRY_RUN',)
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



TITLE = '司机社签到'
CATALOG_ID = '43434889ab5f9361'
KNOWN_HOSTS = ['xsijishe.net', 'dlsjs.net', 'sjs96.com', 'dlsjs.com',
               'sjs66.net', 'xsijishe.com', 'sjs66.com']
GUIDE_URL = 'https://47447.net/'
LOGIN_PAGE = '/member.php?mod=logging&action=login&infloat=yes&frommessage&inajax=1&ajaxtarget=messagelogin'
SIGN_PAGE = '/k_misign-sign.html'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36'
TRUE = {'1', 'true', 'yes', 'y', 'on'}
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


class SafeError(Exception):
    """仅携带可公开的固定错误信息。"""


class MirrorError(SafeError):
    pass


class LoginError(SafeError):
    pass


class VerificationStop(SafeError):
    pass


def enabled(name, default=False):
    value = os.getenv(name, '').strip().lower()
    return default if not value else value in TRUE


def log(message):
    _ql_log_print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


def parse_accounts(raw):
    accounts = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        # 邮箱字段在首个 & 之前。先识别邮箱，避免密码含 = 或 ; 时误判为 Cookie。
        first, sep, rest = line.partition('&')
        if sep and re.fullmatch(r'[^\s@=;]+@[^\s@=;]+', first.strip()):
            accounts.append({'type': 'credential', 'email': first.strip(),
                             'password': rest, 'valid': bool(rest)})
        else:
            cookie = line.strip()
            pieces = [part.strip() for part in cookie.split(';') if part.strip()]
            valid = bool(pieces) and all(re.fullmatch(r'[^\s=;]+=[^\r\n]*', p) for p in pieces)
            accounts.append({'type': 'cookie', 'cookie': cookie, 'valid': valid})
    records = {}
    for index,record in enumerate(accounts):
        if not record['valid']:
            key = ('invalid',index)
        elif record['type']=='credential':
            key = ('credential',record['email'].casefold())
        else:
            fields = [field.strip() for field in record['cookie'].split(';') if field.strip()]
            names = [field.partition('=')[0] for field in fields]
            key = ('cookie',tuple(sorted(fields) if len(names)==len(set(names)) else fields))
        records.setdefault(key,record)
    return list(records.values())


def host_name(value):
    value = value.strip().lower()
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?', value) or '.' not in value:
        raise SafeError('域名格式错误，请填写裸域名')
    if any(not label or label.startswith('-') or label.endswith('-') for label in value.split('.')):
        raise SafeError('域名格式错误')
    return value


def http(session, host, path, method='GET', *, follow_redirects=True, **kwargs):
    """自有 HTTP 实现，限制响应大小、超时和重定向，凭据仅发送到当前镜像。"""
    url = f'https://{host}{path}'
    for _ in range(4):
        try:
            with session.request(method, url, timeout=(10, 15), allow_redirects=False,
                                 stream=True, **kwargs) as response:
                if response.is_redirect:
                    target = urljoin(url, response.headers.get('Location', ''))
                    parsed = urlsplit(target)
                    if parsed.scheme != 'https' or parsed.netloc != host:
                        raise MirrorError('拒绝跨域或非 HTTPS 重定向')
                    if method != 'GET' or not follow_redirects:
                        raise MirrorError('登录提交重定向未获确认')
                    url = target
                    continue
                if response.status_code in {403,412,418,429,503}:
                    raise VerificationStop('站点要求验证或限制请求，请在该域官网完成')
                if not 200 <= response.status_code < 300:
                    raise MirrorError(f'接口 HTTP {response.status_code}')
                content = bytearray()
                for chunk in response.iter_content(16384):
                    content.extend(chunk)
                    if len(content) > 2 * 1024 * 1024:
                        raise MirrorError('响应超出安全大小限制')
                encoding = response.encoding or 'utf-8'
                if encoding.lower() == 'iso-8859-1':
                    encoding = 'utf-8'
                text = bytes(content).decode(encoding,errors='replace')
                if re.search(r'cf-chl-|cf-turnstile|challenge-platform|请先完成人机验证|请求频繁|访问受限',text,re.I):
                    raise VerificationStop('站点要求验证或限制请求，请在该域官网完成')
                return bytes(content),text
        except SafeError:
            raise
        except Exception:
            raise MirrorError('网络请求失败，请检查网络、代理或站点证书') from None
    raise MirrorError('重定向次数超限')


def session_for(host, proxy):
    import requests
    session = requests.Session()
    session.trust_env = False
    session.verify = True
    session.headers.update({'User-Agent': UA, 'Referer': f'https://{host}/',
                            'X-Requested-With': 'XMLHttpRequest'})
    if proxy:
        session.proxies.update({'http': proxy, 'https': proxy})
    return session


def apply_cookies(session, cookie, host):
    session.cookies.clear()
    for part in cookie.split(';'):
        if '=' in part:
            key, value = part.strip().split('=', 1)
            session.cookies.set(key, value, domain=host, path='/', secure=True)


def cache_path():
    return Path(os.getenv('SIJISHE_CACHE_FILE') or Path(__file__).with_name('xsijishe_cookie.json'))


@contextmanager
def cache_locked():
    # 青龙为 Linux。使用系统文件锁避免不同定时实例覆盖缓存。
    import fcntl
    path = cache_path()
    if path.is_symlink():
        raise SafeError('缓存路径不能为符号链接')
    fd = os.open(str(path) + '.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'r+') as lock:
        deadline = time.monotonic() + 5
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise SafeError('缓存锁等待超时')
                time.sleep(0.1)
        try:
            data = {'accounts': {}}
            if path.exists():
                os.chmod(path, 0o600)
                data = json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(data, dict) or not isinstance(data.get('accounts'), dict):
                raise SafeError('缓存格式错误')
            yield path, data
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def cached_cookie(email, default_host):
    try:
        with cache_locked() as (_, data):
            entry = data['accounts'].get(email, {})
            if not isinstance(entry,dict):
                return '',default_host
            stored = entry.get('host')
            host = stored if isinstance(stored,str) and stored else default_host
            return entry.get('cookies',''),host
    except Exception:
        log('⚠️ 缓存读取不可用，将使用邮箱密码登录')
        return '',default_host


def update_cache(email, cookie, host=''):
    try:
        with cache_locked() as (path, data):
            if cookie:
                data['accounts'][email] = {'cookies':cookie,'host':host,'update_time':datetime.now().isoformat()}
            else:
                data['accounts'].pop(email, None)
            data.update(site='司机社', update_time=datetime.now().isoformat())
            fd, temp = tempfile.mkstemp(dir=path.parent, prefix='.sijishe-')
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                    json.dump(data, stream, ensure_ascii=False)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temp, path)
            finally:
                if os.path.exists(temp):
                    os.unlink(temp)
        log('Cookie 缓存已安全更新')
    except Exception:
        log('⚠️ 缓存更新失败，本次业务结果保持不变')


def extract(pattern, text):
    match = re.search(pattern, text, re.S | re.I)
    return match.group(1) if match else None


def show_identity(text):
    # 只提取上游确认的欢迎语身份或 Discuz 用户链接，绝不回显响应片段。
    name = extract(r'欢迎您回来[，,]\s*(?:<font[^>]*>.*?</font>\s*)?([^<，,\r\n]+)', text)
    if not name:
        name = extract(r'<a\b[^>]*href=["\'][^"\']*(?:home\.php\?mod=space&amp;uid=\d+|space-uid-\d+)[^"\']*["\'][^>]*>([^<>]+)</a>', text)
    if name:
        name = unescape(name).strip()
        # 手机号、邮箱和会话值不能作为身份打印。
        if name and not re.search(r'\d{11}|@|[\x00-\x1f]|(?:token|cookie|session)\s*[=:]', name, re.I):
            log(f'站点身份 {name}')


def is_authenticated(text):
    if '请先登录' in text or '欢迎您回来' not in text and not re.search(r'(?:退出|退出登录|action=logout)', text):
        return False
    show_identity(text)
    return True


def login(session, host, account):
    _, page = http(session, host, LOGIN_PAGE)
    formhash = extract(r'name=["\']formhash["\']\s+value=["\']([a-z0-9]{8})', page)
    formhash = formhash or extract(r'formhash["\']?\s*[=:]\s*["\']?([a-z0-9]{8})', page)
    loginhash = extract(r'main_messaqge_([a-z0-9]{5})', page)
    loginhash = loginhash or extract(r'loginhash["\']?\s*[=:]\s*["\']?([a-z0-9]{5,8})', page)
    if not formhash or not loginhash:
        raise MirrorError('登录页缺少必要参数，可能为挑战页')
    seccode = extract(r'seccode_([a-z0-9]{5,8})', page)
    payload = {'formhash': formhash, 'referer': f'https://{host}/home.php?mod=spacecp&ac=credit&showcredit=1',
               'loginfield': 'email', 'username': account['email'], 'password': account['password'],
               'questionid': '0', 'answer': '', 'cookietime': '2592000'}
    if seccode:
        raise VerificationStop('登录要求验证码，请在当前镜像官网登录后提供同域 Cookie')
    _, text = http(session, host, f'/member.php?mod=logging&action=login&loginsubmit=yes&loginhash={loginhash}&inajax=1',
                   method='POST', data=payload)
    if re.search(r'(?:请输入|必填|错误|不正确).{0,8}验证码|验证码.{0,8}(?:错误|不正确|必填)',text):
        raise VerificationStop('登录要求验证码，请在当前镜像官网完成')
    if '欢迎您回来' not in text:
        raise LoginError('登录未获明确成功，请核对凭据或验证码')
    show_identity(text)
    log('✅ 登录成功')
    cookies = '; '.join(f'{c.name}={c.value}' for c in session.cookies if host == c.domain.lstrip('.') or host.endswith(c.domain))
    if cookies:
        update_cache(account['email'], cookies, host)


def signin(session, host):
    _, text = http(session, host, SIGN_PAGE)
    if '请先登录' in text:
        raise SafeError('签到页提示未登录，请更新凭据')
    formhash = extract(r'formhash=([a-z0-9]{8})', text)
    if not formhash:
        raise MirrorError('签到页缺少 formhash，可能为挑战页')
    try:
        _, response = http(session, host, SIGN_PAGE, follow_redirects=False, params={'operation':'qiandao','format':'button',
                           'formhash':formhash,'inajax':'1','ajaxtarget':'midaben_sign'})
    except MirrorError:
        raise SafeError('已尝试提交签到，结果未知，请在当前域官网核对') from None
    # 仅保留上游已有明确业务标记。未知响应失败闭合，不将 HTTP 200 当成成功。
    inner = extract(r'<!\[CDATA\[(.*?)\]\]>', response) or response
    if '签到成功' in inner and not re.search(r'(?:未|没有|尚未)签到成功', inner):
        status = 'success'
        log('✅ 签到成功')
        reward = re.search(r'获得随机奖励\s*(\d+)\s*车票\s*和\s*(\d+)\s*([^<。\s]{1,8})', inner)
        if reward:
            log(f'奖励 车票 {reward.group(1)}，附加奖励 {reward.group(2)}')
    elif '今日已签' in inner:
        status = 'already'
        log('☑️ 今日已签到')
    else:
        raise SafeError('签到接口未返回已知成功标记，需人工核对站点响应协议')
    try:
        _, stats = http(session, host, SIGN_PAGE)
        for field, label in [('lxdays', '连续天数'), ('lxlevel', '签到等级'),
                             ('lxreward', '积分奖励'), ('lxtdays', '累计天数')]:
            value = extract(r'id=["\']' + field + r'["\']\s+value=["\'](\d+)', stats)
            if value:
                log(f'{label} {value}')
    except VerificationStop:
        raise
    except SafeError:
        log('⚠️ 附加签到统计暂不可用')
    return status


class Stages:
    def __init__(self):
        self.counts = dict(total=0, success=0, already=0, skipped=0, failed=0)

    def run(self, title, action):
        self.counts['total'] += 1
        number = self.counts['total']
        start = time.monotonic()
        log(f'阶段 {number} 开始 {title}')
        try:
            result = action()
        except Exception:
            self.counts['failed'] += 1
            log(f'阶段 {number} ❌ 失败，耗时 {time.monotonic() - start:.2f} 秒')
            raise
        outcome = result if result in ('already', 'skipped') else 'success'
        self.counts[outcome] += 1
        log(f'阶段 {number} {outcome}，耗时 {time.monotonic() - start:.2f} 秒')
        return result


def discover_hosts(proxy):
    log('内置镜像全部失败，尝试无凭据 HTTP 发布页发现')
    try:
        with session_for('47447.net', proxy) as session:
            _, text = http(session, '47447.net', '/')
        found = []
        for link in re.findall(r'href=["\'](https://[^"\']+)["\']', text, re.I):
            parsed = urlsplit(unescape(link))
            host = host_name(parsed.netloc)
            # 仅接受上游已知同产品域名，避免发布页外链收到账号凭据。
            if host in KNOWN_HOSTS and host not in found:
                found.append(host)
        return found
    except Exception:
        log('⚠️ 发布页无法通过 HTTP 验证，请人工核实 SIJISHE_HOST')
        return []


def run_account(account, hosts, state, proxy, stages):
    if not account['valid']:
        raise SafeError('账号格式无效，请使用邮箱&密码或完整 Cookie')
    failures = 0
    user_cookie = account['type']=='cookie'
    cached,cache_host = (account['cookie'],hosts[0]) if user_cookie else cached_cookie(account['email'],hosts[0])
    ordered = [cache_host] if user_cookie else list(hosts)
    preferred = state.get('preferred')
    if preferred in ordered:
        ordered.remove(preferred)
        ordered.insert(0, preferred)
    index = 0
    while index < len(ordered):
        host = ordered[index]
        index += 1
        log(f'尝试镜像 {host}')
        try:
            with session_for(host, proxy) as session:
                if cached and host==cache_host:
                    apply_cookies(session, cached, host)
                    def validate():
                        _, text = http(session, host, '/home.php?mod=space')
                        return is_authenticated(text)
                    authenticated = stages.run('检查 Cookie 登录状态', validate)
                    log('Cookie 身份已确认' if authenticated else 'Cookie 身份未获确认')
                    if not authenticated:
                        if account['type'] == 'cookie':
                            raise SafeError('Cookie 失效或身份未获确认，请重新获取')
                        cached = ''
                        update_cache(account['email'], '')
                        session.cookies.clear()
                else:
                    authenticated = False
                if not authenticated:
                    stages.run('官网普通邮箱密码登录', lambda: login(session, host, account))
                status = stages.run('签到并读取统计', lambda: signin(session, host))
                state['preferred'] = host
                return status
        except LoginError as error:
            failures += 1
            log(str(error))
            if failures >= 2:
                raise SafeError('连续两次登录失败，停止该账号以减少锁号风险') from None
        except MirrorError as error:
            log(f'⚠️ {error}，尝试下一镜像')
        if index == len(ordered) and not user_cookie and not state['manual'] and not state.get('discovered'):
            state['discovered'] = True
            ordered.extend(h for h in discover_hosts(proxy) if h not in ordered)
    raise SafeError('全部镜像均未完成签到')


def notify_summary(body, dry, failed):
    switch = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    if switch in FALSE:
        return '全局关闭'
    selected = enabled('SIJISHE_NOTIFY', True)
    listing = os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    if listing is not None:
        selectors = re.split(r'[,;\s]+', listing.strip())
        names = [CATALOG_ID, Path(__file__).name, 'xsijishe_checkin.py',
                 'xsijishe_checkin/xsijishe_checkin.py', 'scripts/checkin/xsijishe_checkin.py']
        selected = any(fnmatch.fnmatch(name, selector) for selector in selectors if selector for name in names)
    if switch in TRUE:
        selected = True
    if not selected:
        return '未选中或脚本关闭'
    if switch not in TRUE and enabled('SIJISHE_NOTIFY_ONLY_FAIL') and not failed and not dry:
        return '仅失败通知，成功静默'
    if dry:
        log('通知摘要已准备，预演模式禁止网络投递')
        return '预演摘要已准备'
    # 子进程隔离通知器日志与异常，限制通知耗时，不改变业务结果。
    code = '''import importlib.util, os, sys
sys.path.insert(0, sys.argv[2])
try:
 from notify import send
except Exception:
 send = None
 for folder in [os.getenv("QINGLONG_NOTIFY_DIR", ""), "/ql/data/scripts", "/ql/scripts"]:
  path = os.path.join(folder, "notify.py") if folder else ""
  if path and os.path.isfile(path):
   spec = importlib.util.spec_from_file_location("ql_notify", path)
   module = importlib.util.module_from_spec(spec)
   spec.loader.exec_module(module)
   send = module.send
   break
if send is None:
 sys.exit(2)
send(sys.argv[1], sys.stdin.read())
'''
    try:
        result = subprocess.run([sys.executable, '-c', code, TITLE, str(Path(__file__).resolve().parent)], input=body, text=True,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        return '已发送' if result.returncode == 0 else '通知不可用或失败'
    except Exception:
        return '通知失败或超时'


def main():
    start = time.monotonic()
    dry = enabled('SIJISHE_DRY_RUN')
    log('=' * 50)
    log(f'🚀 {TITLE} 开始时间 {datetime.now():%Y-%m-%d %H:%M:%S}')
    log('运行模式 ' + ('断网预演' if dry else '正式执行'))
    accounts = parse_accounts(os.getenv('SIJISHE_ACCOUNTS', ''))
    log(f'账号总数 {len(accounts)}')
    results = []
    stopped = False
    config_error = False
    totals = dict(total=0, success=0, already=0, skipped=0, failed=0)
    config_start = time.monotonic()
    log('阶段 0 开始 运行配置与依赖检查')
    try:
        if not accounts:
            raise SafeError('未配置必填变量 SIJISHE_ACCOUNTS')
        manual = os.getenv('SIJISHE_HOST', '').strip()
        hosts = [host_name(manual)] if manual else list(KNOWN_HOSTS)
        proxy = os.getenv('SIJISHE_PROXY', '').strip()
        if proxy and urlsplit(proxy).scheme not in ('http', 'https'):
            raise SafeError('SIJISHE_PROXY 需为 HTTP 或 HTTPS 代理地址')
        if not dry:
            try:
                import requests
            except ImportError:
                raise SafeError('缺少 requests，请在青龙 Python 依赖中安装') from None
        log(f'阶段 0 配置检查通过，耗时 {time.monotonic() - config_start:.2f} 秒')
        state = {'manual': bool(manual), 'discovered': False}
        for index, account in enumerate(accounts, 1):
            before = time.monotonic()
            stages = Stages()
            log(f'--- 账号 {index} 开始，类型 {account["type"]} ---')
            try:
                if stopped:
                    stages.run('检查服务状态',lambda:'skipped')
                    status = 'skipped'
                elif dry:
                    def preview():
                        if not account['valid']:
                            raise SafeError('账号格式无效')
                        log('参数校验通过，计划检查身份、按需登录、签到和读取统计；预演不发请求、不写缓存')
                        return 'skipped'
                    stages.run('断网参数与执行计划检查', preview)
                    status = 'dry-run'
                else:
                    status = run_account(account, hosts, state, proxy, stages)
                results.append({'account':index,'status':status,'success':status!='skipped'})
            except VerificationStop as error:
                stopped = True
                log(f'🛑 账号 {index} {error}')
                results.append({'account':index,'status':'failure','success':False})
            except Exception as error:
                message = str(error) if isinstance(error, SafeError) else '执行异常，已隐藏可能含凭据的错误详情'
                log(f'❌ 账号 {index} {message}')
                results.append({'account': index, 'status': 'failure', 'success': False})
            for key in totals:
                totals[key] += stages.counts[key]
            log(f'账号 {index} 统计 {json.dumps(stages.counts, ensure_ascii=False)}，耗时 {time.monotonic() - before:.2f} 秒')
            if not dry and not stopped and index < len(accounts):
                time.sleep(random.uniform(2, 6))
    except Exception as error:
        config_error = True
        log(f'阶段 0 ❌ 配置检查失败，耗时 {time.monotonic() - config_start:.2f} 秒')
        log(str(error) if isinstance(error, SafeError) else '配置检查失败，详情已脱敏')
    success = sum(r['success'] for r in results)
    skipped = sum(row['status']=='skipped' for row in results)
    failed = len(accounts)-success-skipped
    if config_error:
        status = 'configuration-error'
    elif failed:
        status = 'partial-failure' if success else 'failure'
    else:
        status = 'dry-run' if dry else 'success'
    body = f'{TITLE}\n状态 {status}\n账号总数 {len(accounts)}，成功 {success}，失败 {failed}\n预演 {dry}'
    _ql_run_footer, _ = random_text(dry_run=dry or stopped or config_error, timeout=3.0)
    notification = notify_summary((body + "\n" + _ql_run_footer), dry, config_error or bool(failed))
    log('-' * 50)
    log(body.replace('\n', ' | '))
    log(f'子任务统计 {json.dumps(totals, ensure_ascii=False)}')
    log(f'通知状态 {notification}')
    log(f'完成时间 {datetime.now():%Y-%m-%d %H:%M:%S}，总耗时 {time.monotonic() - start:.2f} 秒，最终状态 {status}')
    _ql_log_print('TASK_SUMMARY=' + json.dumps({'task': TITLE, 'status': status, 'dryRun': dry,
          'accounts': len(accounts), 'success': success, 'failed': failed, 'skipped': skipped,
          'configurationError': config_error, 'results': results, 'steps': totals,
          'notification': notification}, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return 1 if config_error or failed else 0


if __name__ == '__main__':
    sys.exit(main())
