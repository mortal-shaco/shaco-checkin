#!/usr/bin/env python3
# name: 小米运动账号验证与步数上传
# cron: 46 0 * * *
# 上游：Sitoi/dailycheckin dailycheckin/mimotion/main.py，MIT。
# 上游未声明 cron；此处建议每天 20:00，默认只验证登录。
# MIT License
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
"""独立维护版本；无需 dailycheckin 或 config.json。
MIMOTION_ACCOUNTS：每个非空行一个 手机号或邮箱|密码，仅在第一个 | 分割。
也可每行使用 JSON 对象，保留 phone/password/min_step/max_step 字段。
手机号或邮箱及密码在 Zepp Life 中注册、绑定或设置；不是小米账号密码。
MIMOTION_ACTION=login（默认）只验证登录；upload 显式允许修改当天步数。
上传账号必须使用 JSON 行并包含 data_json（本人的当天运动数据数组或其
JSON 字符串）、last_deviceid（本人的设备标识）。从本人 Zepp Life 同步请求的
表单中取得这些字段，URL 编码的 data_json 须先解码；不要分享抓包或凭据。
不提供、不合成固定心率/睡眠/设备数据；保留本人提供的其它字段。
min_step/max_step 默认 10000/19999，均可逐账号覆盖；必须保证其为本人
授权的数据修改范围。只有 summary.stp.ttl 被替换，不伪称真实运动结果。
MIMOTION_DRY_RUN=1 全程断网；QINGLONG_NOTIFY=0 关闭通知。
兼容 MIMOTION 环境变量的原始账号对象数组，不读取私有配置文件。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import contextlib
import datetime
from fnmatch import fnmatchcase
import importlib.util
import io
import json
import os
from pathlib import Path
import random
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid


_QL_LOG_TITLE = '小米运动账号验证与步数上传'
_QL_LOG_MODE_VARS = ('MIMOTION_DRY_RUN',)
_QL_LOG_SCHEMA = (('taskStatistics',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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



TITLE = '小米运动账号验证与步数上传'
FALSE_VALUES = {'0', 'false', 'no', 'off'}
HEADERS = {'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
           'User-Agent': 'MiFit/6.12.0 (MCE16; Android 16; Density/1.5)',
           'app_name': 'com.xiaomi.hm.health'}
TIMEOUT = 15
MAX_BYTES = 1048576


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
    _ql_log_print(f'[{time.strftime("%H:%M:%S")}] {message}', flush=True)


def stamp():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def enabled(name, default='0'):
    return os.environ.get(name, default).strip().lower() not in FALSE_VALUES | {''}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 不把凭据转发给重定向目标。
        return None


def request_json(url, fields=None, headers=None, *, auth_callback=False):
    if enabled('MIMOTION_DRY_RUN'):
        raise TaskError('预演禁止网络请求')
    data = None if fields is None else urllib.parse.urlencode(fields).encode('utf-8')
    request = urllib.request.Request(url, data=data, headers=headers or HEADERS)
    opener = urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            if response.status != 200:
                raise TaskError('HTTP 状态异常')
            raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise TaskError('接口响应过大')
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise TaskError('接口响应结构异常')
        return result
    except urllib.error.HTTPError as exc:
        if auth_callback and exc.code in (301, 302, 303, 307, 308):
            destination = exc.headers.get('Location', '')
            exc.close()
            parsed = urllib.parse.urlsplit(destination)
            if (parsed.scheme == 'https' and parsed.netloc == 's3-us-west-2.amazonaws.com'
                    and parsed.path == '/hm-registration/successsignin.html'):
                arguments = urllib.parse.parse_qs(parsed.query)
                arguments.update(urllib.parse.parse_qs(parsed.fragment))
                if access := arguments.get('access', [''])[0]:
                    return {'access': access}
            raise TaskError('旧登录回执缺少可信的访问凭据') from None
        exc.close()
        if exc.code == 429:
            raise TaskError('请求限流，请稍后重试') from None
        raise TaskError(f'HTTP 请求失败（状态 {exc.code}）') from None
    except (urllib.error.URLError, OSError, ValueError):
        raise TaskError('网络、超时或响应解析失败') from None


def ensure_no_error(result):
    for key in ('code', 'error_code', 'result'):
        if key in result and result[key] not in (0, '0', 'ok', 'success'):
            raise TaskError('接口返回业务失败')
    if result.get('error'):
        raise TaskError('接口返回业务错误')


def identity(result, secrets):
    # 仅展示明确的官方非敏感身份字段，不打印整个响应。
    for obj in (result, result.get('user_info'), result.get('token_info')):
        if not isinstance(obj, dict):
            continue
        for key in ('nickname', 'username', 'display_name', 'user_id'):
            value = obj.get(key)
            if isinstance(value, (str, int)) and str(value):
                text = str(value)
                if any(secret and secret in text for secret in secrets):
                    continue
                if re.search(r'(?:\+?86)?1\d{10}', text):
                    continue
                log(f'官方账号身份 {key}: {json.dumps(text, ensure_ascii=False)}')


def login(account):
    phone = account['phone']
    mobile = phone.removeprefix('+86')
    is_mobile = re.fullmatch(r'1\d{10}', mobile) is not None
    user = '+86' + mobile if is_mobile else phone
    third = 'huami_phone' if is_mobile else 'huami'
    first = request_json('https://api-user.zepp.com/registrations/' +
                         urllib.parse.quote(user, safe='') + '/tokens', {
        'client_id': 'HuaMi', 'country_code': 'CN', 'json_response': 'true',
        'name': user, 'password': account['password'],
        'redirect_uri': 'https://s3-us-west-2.amazonaws.com/hm-registration/successsignin.html',
        'state': 'REDIRECTION', 'token': 'access'})
    ensure_no_error(first)
    access = first.get('access')
    if not isinstance(access, str) or not access:
        raise TaskError('登录未返回有效授权凭据')
    second = request_json('https://account.zepp.com/v2/client/login', {
        'app_name': 'com.xiaomi.hm.health', 'country_code': 'CN', 'code': access,
        'device_id': str(uuid.uuid4()), 'device_model': 'android_phone',
        'app_version': '6.12.0', 'grant_type': 'access_token',
        'allow_registration': 'false',
        'dn': 'account.zepp.com,api-user.zepp.com,api-mifit.zepp.com,api-watch.zepp.com,app-analytics.zepp.com,api-analytics.huami.com,auth.zepp.com',
        'source': 'com.xiaomi.hm.health', 'third_name': third})
    ensure_no_error(second)
    token = second.get('token_info')
    if not isinstance(token, dict) or any(not token.get(k) for k in
                                          ('login_token', 'user_id', 'app_token')):
        raise TaskError('登录未返回完整账号凭据')
    if not isinstance(token['app_token'], str):
        raise TaskError('登录凭据类型异常')
    identity(second, [phone, account['password'], access,
                      str(token['login_token']), token['app_token']])
    return token


def login_huami(account):
    """Translate a legacy HuaMi mobile login into the maintained session shape."""
    mobile = account['phone'].removeprefix('+86')
    agent = {'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
             'User-Agent': 'MiFit/4.6.0 (iPhone; iOS 14.0.1; Scale/2.00)'}
    callback = 'https://s3-us-west-2.amazonaws.com/hm-registration/successsignin.html'
    result = request_json(f'https://api-user.huami.com/registrations/+86{mobile}/tokens',
                          {'client_id': 'HuaMi', 'password': account['password'], 'redirect_uri': callback, 'token': 'access'},
                          headers=agent, auth_callback=True)
    ensure_no_error(result)
    access = result.get('access')
    if not isinstance(access, str) or not access:
        raise TaskError('旧登录回执缺少访问凭据')
    device = account.get('device_id') or str(uuid.uuid4()).upper()
    package = 'com.xiaomi.hm.health'
    session = request_json('https://account.huami.com/v2/client/login', {
        'app_name': package, 'app_version': '5.0.2', 'code': access, 'country_code': 'CN', 'device_id': device,
        'device_model': 'phone', 'grant_type': 'access_token', 'third_name': 'huami_phone',
    }, headers=agent)
    ensure_no_error(session)
    token_info = session.get('token_info')
    if not isinstance(token_info, dict) or not token_info.get('user_id') or not isinstance(token_info.get('login_token'), str) or not token_info['login_token']:
        raise TaskError('旧登录未获有效用户编号和登录令牌')
    login_token = token_info['login_token']
    target = 'https://account-cn.huami.com/v1/client/app_tokens?' + urllib.parse.urlencode({
        'app_name': package, 'dn': 'api-user.huami.com,api-mifit.huami.com,app-analytics.huami.com', 'login_token': login_token,
    })
    response = request_json(target, headers={'User-Agent': 'Dalvik/2.1.0 (Linux; U; Android 9; MI 6 MIUI/20.6.18)'})
    ensure_no_error(response)
    app = response.get('token_info')
    if not isinstance(app, dict) or not isinstance(app.get('app_token'), str) or not app['app_token']:
        raise TaskError('旧登录未获有效应用令牌')
    identity(session, [mobile, account['password'], access, login_token, app['app_token']])
    return {'user_id': token_info['user_id'], 'app_token': app['app_token'], 'provider': 'huami'}


def get_time():
    try:
        value = request_json('https://acs.m.taobao.com/gw/mtop.common.getTimestamp/')['data']['t']
        if not str(value).isdigit():
            raise ValueError()
        log('时间服务获取成功')
        return str(value)
    except (TaskError, KeyError, TypeError, ValueError):
        log('⚠️ 时间服务不可用，使用本地毫秒时间')
        return str(int(time.time() * 1000))


def parse_account(raw):
    if isinstance(raw, dict):
        account = dict(raw)
    elif isinstance(raw, str) and raw.lstrip().startswith('{'):
        try:
            account = json.loads(raw)
        except ValueError:
            raise TaskError('账号 JSON 格式错误') from None
    elif isinstance(raw, str) and '|' in raw:
        phone, password = raw.split('|', 1)
        account = {'phone': phone.strip(), 'password': password}
    else:
        raise TaskError('账号应为手机号或邮箱|密码，或单行 JSON 对象')
    if not isinstance(account, dict) or any(not isinstance(account.get(k), str)
                                          or not account[k].strip()
                                          for k in ('phone', 'password')):
        raise TaskError('缺少有效 phone/password 凭据')
    provider = account.get('provider') or os.getenv('MIMOTION_PROVIDER') or ('huami' if 'band_data' in account else 'zepp')
    if provider not in ('zepp', 'huami'):
        raise TaskError('provider 或 MIMOTION_PROVIDER 只能设置 zepp 或 huami')
    if provider == 'huami' and not re.fullmatch(r'(?:\+86)?1\d{10}', account['phone']):
        raise TaskError('旧 Huami 入口使用中国大陆手机号，请核对账号格式')
    if account.get('device_id') is not None and not isinstance(account['device_id'], str):
        raise TaskError('device_id 须为字符串')
    account['provider'] = provider
    return account


def prepare_upload(account):
    try:
        low = int(account.get('min_step', os.environ.get('MIMOTION_MIN_STEP', '10000')))
        high = int(account.get('max_step', os.environ.get('MIMOTION_MAX_STEP', '19999')))
        if not 0 <= low <= high <= 100000:
            raise ValueError()
    except (ValueError, TypeError, OverflowError):
        raise TaskError('步数范围无效，应满足 0≤最小值≤最大值≤100000') from None
    device = account.get('last_deviceid')
    legacy = account['provider'] == 'huami'
    payload = account.get('data_json') if account.get('data_json') is not None else account.get('band_data')
    if not isinstance(device, str) or not device.strip():
        raise TaskError('上传须提供本人 last_deviceid，禁止使用上游固定设备标识')
    try:
        if isinstance(payload, str):
            payload = json.loads(payload)
        # 复制输入；仅允许一个当天记录，防止把其它日期一并上传。
        payload = json.loads(json.dumps(payload))
        if not isinstance(payload, list) or len(payload) != 1:
            raise ValueError()
        record = payload[0]
        if record['date'] != time.strftime('%Y-%m-%d'):
            raise ValueError()
        if not legacy and (not isinstance(record.get('data'), list) or not record['data']):
            raise ValueError()
        summary = record['summary']
        was_string = isinstance(summary, str)
        if was_string:
            summary = json.loads(summary)
        if type(summary['stp']['ttl']) not in ((int, float) if legacy else (int,)):
            raise ValueError()
        step = random.randint(low, high)
        summary['stp']['ttl'] = step
        record['summary'] = json.dumps(summary, separators=(',', ':')) if was_string else summary
        encoded = json.dumps(payload, separators=(',', ':'))
        if len(encoded.encode('utf-8')) > MAX_BYTES:
            raise ValueError()
    except (ValueError, KeyError, TypeError):
        raise TaskError('data_json 须为本人当天的一条完整运动记录，含 data 和 summary.stp.ttl') from None
    sync_time = account.get('last_sync_data_time', '0') if legacy else '1628256960'
    if type(sync_time) not in (str, int) or not re.fullmatch(r'[0-9]{1,20}', str(sync_time)):
        raise TaskError('last_sync_data_time 须为非负整数')
    return encoded, device, step, sync_time


def upload(token, prepared):
    payload, device, step, sync_time = prepared
    legacy = token.get('provider') == 'huami'
    timestamp = str(time.time_ns() // 1_000_000) if legacy else get_time()
    result = request_json('https://api-mifit-cn.huami.com/v1/data/band_data.json?&t=' + timestamp, {
        'userid': token['user_id'], 'last_sync_data_time': sync_time,
        'device_type': '0', 'last_deviceid': device, 'data_json': payload},
        {'apptoken': token['app_token'], 'Content-Type': 'application/x-www-form-urlencoded'})
    # HTTP 成功不代表业务成功；绝不直接打印接口 message。
    actual = result.get('code')
    if legacy:
        confirmed = result.get('message') == 'ok' and ('code' not in result or type(actual) in (int, str) and str(actual) == '0')
    else:
        confirmed = result.get('message') == 'success' and type(actual) in (int, str) and str(actual) == '0'
    if not confirmed:
        raise TaskError('运动上传未获该登录入口的明确业务回执，请到应用内核对')
    log(f'✅ 服务端确认上传成功，提交步数 {step}（不代表真实运动核验）')


def notify_worker(dry):
    if dry:
        def deny(*args, **kwargs):
            raise OSError('dry-run network disabled')
        socket.socket = deny
        socket.create_connection = deny
        socket.getaddrinfo = deny
    # 通知库输出完全捕获，防止推送配置或请求响应泄漏。
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        try:
            try:
                import notify
            except ImportError:
                paths = []
                if os.environ.get('QINGLONG_NOTIFY_DIR'):
                    paths.append(Path(os.environ['QINGLONG_NOTIFY_DIR']) / 'notify.py')
                paths += [Path('/ql/data/scripts/notify.py'), Path('/ql/scripts/notify.py')]
                path = next((p for p in paths if p.is_file()), None)
                if path is None:
                    return 3
                spec = importlib.util.spec_from_file_location('notify', path)
                notify = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(notify)
            notify.send(TITLE, sys.stdin.read())
            return 0
        except Exception:
            return 4


def send_notification(body, dry):
    if not enabled('QINGLONG_NOTIFY', '1'):
        return '已关闭'
    if os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower() in ('auto', '') and 'QINGLONG_NOTIFY_SCRIPTS' in os.environ:
        selectors = re.split(r'[,;\s]+', os.environ['QINGLONG_NOTIFY_SCRIPTS'])
        names = ('4b7d4969e07369fa', '04e92730d2cbeb73', TITLE, 'mimotion.py', 'ck_mimotion.py',
                 'scripts/mimotion.py', 'scripts/ck_mimotion.py')
        if not any(fnmatchcase(name, item) for name in names for item in selectors if item):
            return '未选中'
    if dry:
        return '断网预演'
    child_env = {k: v for k, v in os.environ.items() if k != 'MIMOTION' and not k.startswith('MIMOTION_')}
    try:
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()),
                                 '--notify-worker', 'live'],
                                input=body, text=True, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=20, env=child_env)
        if result.returncode == 0:
            return '已调用通知模块'
        if result.returncode == 3:
            return '通知模块不可用，已保留业务退出码'
        return '通知发送失败，已保留业务退出码'
    except (OSError, subprocess.TimeoutExpired):
        return '通知不可用或超时，已保留业务退出码'


def main():
    started, start_text = time.monotonic(), stamp()
    dry = enabled('MIMOTION_DRY_RUN')
    action = os.environ.get('MIMOTION_ACTION', 'login').strip().lower()
    log(f'========== {TITLE} ==========')
    log(f'开始时间：{start_text}；模式：{"断网预演" if dry else "正式"}；动作：{action if action in ("login", "upload") else "无效"}')
    results, errors, rows = [], [], []
    raw = os.environ.get('MIMOTION_ACCOUNTS', '')
    if raw.strip():
        rows = [line for line in raw.splitlines() if line.strip()]
    elif os.environ.get('MIMOTION', '').strip():
        try:
            rows = json.loads(os.environ['MIMOTION'])
            if not isinstance(rows, list):
                raise ValueError()
        except ValueError:
            rows = []
            errors.append('兼容 MIMOTION 必须为账号对象数组')
    if not rows:
        errors.append('未配置账号：请设置 MIMOTION_ACCOUNTS')
    if action not in ('login', 'upload'):
        errors.append('MIMOTION_ACTION 仅支持 login 或 upload')
    log(f'账号总数：{len(rows)}')
    for error in errors:
        log(f'❌ 配置错误：{error}')
    seen = set()
    for index, row in enumerate(rows, 1):
        begin = time.monotonic()
        stages = []
        names = ['参数检查', '登录验证'] + (['运动上传'] if action == 'upload' else [])
        log(f'----- 账号 {index} -----')
        account, token, prepared = None, None, None
        failed = False
        duplicate = False
        for number, name in enumerate(names, 1):
            stage_start = time.monotonic()
            status = 'skipped'
            if failed or errors or duplicate:
                reason = '该账号已配置' if duplicate else '前置条件失败'
                log(f'阶段 {number}/{len(names)} {name}：⏭️ {reason}，跳过；耗时 0.00秒')
            else:
                log(f'阶段 {number}/{len(names)} {name}：开始')
                try:
                    if number == 1:
                        account = parse_account(row)
                        login_key = account['phone'].strip().casefold().removeprefix('+86')
                        if login_key in seen:
                            duplicate = True
                            log('⏭️ 同一个账号本轮只处理一次')
                            stages.append('skipped')
                            continue
                        if action == 'upload':
                            prepared = prepare_upload(account)
                        seen.add(login_key)
                    elif dry:
                        log('断网预演：仅验证执行计划，不调用业务接口')
                    elif name == '登录验证':
                        token = login_huami(account) if account['provider'] == 'huami' else login(account)
                    else:
                        upload(token, prepared)
                    status = 'success'
                    log(f'阶段 {number} {name}：✅ {"预演检查通过" if dry else "成功"}；耗时 {time.monotonic()-stage_start:.2f}秒')
                except TaskError as exc:
                    failed, status = True, 'failure'
                    log(f'阶段 {number} {name}：❌ {exc}；耗时 {time.monotonic()-stage_start:.2f}秒')
                except Exception:
                    failed, status = True, 'failure'
                    log(f'阶段 {number} {name}：❌ 未预期的处理错误（详情已脱敏）；耗时 {time.monotonic()-stage_start:.2f}秒')
            stages.append(status)
        counts = {key: stages.count(key) for key in ('success', 'failure', 'skipped')}
        result = {'account': index, 'status': 'failure' if failed or errors else 'skipped' if duplicate else 'success',
                  'tasks': len(stages), **counts, 'alreadyComplete': 0,
                  'durationSeconds': round(time.monotonic()-begin, 3)}
        results.append(result)
        log(f'账号 {index} 统计：总任务 {len(stages)}，成功 {counts["success"]}，已完成 0，跳过 {counts["skipped"]}，失败 {counts["failure"]}，耗时 {result["durationSeconds"]}秒')
        log(f'📊 账号进度 {index}/{len(rows)} ({index / len(rows):.1%})')
    success = sum(item['status'] == 'success' for item in results)
    failure = sum(item['status'] == 'failure' for item in results)
    skipped = len(results) - success - failure
    code = 1 if errors or failure else 0
    status = 'configuration-error' if errors else ('partial-failure' if failure and success else 'failure' if failure else 'dry-run' if dry else 'success')
    body = f'状态：{status}；账号总数 {len(rows)}；成功 {success}；失败 {failure}；重复跳过 {skipped}；配置错误 {len(errors)}。'
    if dry:
        body += '断网预演通过不代表业务成功。'
    _ql_run_footer, _ = random_text(dry_run=dry or bool(errors), timeout=3.0)
    notification = send_notification((body + "\n" + _ql_run_footer), dry)
    finish = stamp()
    log('----------------------------------------')
    log(body)
    totals = {key: sum(item[key] for item in results) for key in ('tasks', 'success', 'failure', 'skipped', 'alreadyComplete')}
    log(f'子任务统计：总数 {totals["tasks"]}，成功 {totals["success"]}，已完成 0，跳过 {totals["skipped"]}，失败 {totals["failure"]}')
    log(f'通知状态：{notification}')
    log(f'完成时间：{finish}；总耗时 {time.monotonic()-started:.2f}秒；最终状态：{status}')
    summary = {'task': TITLE, 'mode': 'dry-run' if dry else 'live', 'status': status,
               'accounts': len(rows), 'success': success, 'failure': failure, 'duplicatesSkipped': skipped,
               'configurationErrors': len(errors), 'accountResults': results,
               'taskStatistics': totals, 'startTime': start_text, 'finishTime': finish,
               'notification': notification, 'exitCode': code}
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return code


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--notify-worker':
        sys.exit(notify_worker(sys.argv[2] == 'dry'))
    sys.exit(main())
