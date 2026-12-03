#!/usr/bin/env python3
# name: 米饭APP日常维护
# cron: 59 0 * * *
# 上游: eggv/MeeFan-DailyCheckIn, mifan_optimized.py
# 来源提交: dd3668c8b870fe172ac97bcf96055ddcfceb6d49; 许可: MIT
# 原文件未包含额外版权或许可声明。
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
"""米饭APP独立维护脚本（Python 3.9+，仅标准库）。
MIFAN_ACCOUNTS 必填：每行 用户名|密码，只在第一个 | 分割。
账号密码在米饭APP/https://mifan.61.com 的本人账户注册或密码设置处获取。
兼容 MIFAN_USER / MIFAN_PASSWORD：逐行对应。归一登录名并按可确认的官方 UID 去重。
MIFAN_TASKS=sign 默认只签到；可选 sign,like,comment,repair，以逗号组合。
ENABLE_REPAIR=true 兼容开启补签（可能消耗资源）；点赞、评论必须显式选择。
MIFAN_DRY_RUN=1 完全断网预演，不加载通知模块、不创建进度文件。
评论保留 MIFAN_LOCAL_TEXT 的明确正文；留空才使用共享随机文案。
旧 AI_PROVIDER、MOONSHOT_API_KEY、DEEPSEEK_API_KEY 不再用于自动发布，避免
额外付费及将动态内容发送第三方；公开评论遵从任务指定的一言/本地策略。
MIFAN_STATE_DIR 默认为脚本旁 .mifan-state，按账号哈希隔离进度。
QINGLONG_NOTIFY 默认 1；设为 0/false/no/off 关闭。通知失败不改变业务退出码。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime


_QL_LOG_TITLE = '米饭APP日常维护'
_QL_LOG_MODE_VARS = ('MIFAN_DRY_RUN',)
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



BASE = 'https://mifan.61.com/api/v1/'
URLS = {'login': 'login', 'logout': 'logout', 'profile': 'profile',
        'sign': 'event/dailysign/', 'feed': 'feed',
        'comment': 'article/comment', 'recent': 'event/dailysign/recent',
        'repair': 'event/dailysign/complement'}
LOCAL = ['不错！', '学习到了！', '给力👍', '有意思！', '太棒了！', '好厉害呀！',
         '赞一个！', '收藏了～', '这个好！', '谢谢分享！', '确实如此！', '学到了！',
         '哈哈不错', '支持一下！']
OFF = {'0', 'false', 'no', 'off'}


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


def enabled(name, default='0'):
    return os.getenv(name, default).strip().lower() not in OFF | {''}


def log(message):
    _ql_log_print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


class TaskError(Exception):
    pass


class ServiceStop(TaskError):
    pass


def protective_status(status):
    return str(status) in {"401", "403", "423", "429", "451"} or str(status) in {
        "301", "302", "303", "307", "308",
    }


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 避免凭据随重定向发往其他地址。
        return None


def http(url, method='POST', headers=None, data=None, timeout=15, limit=1048576):
    if enabled('MIFAN_DRY_RUN'):
        raise TaskError('预演禁止网络请求')
    body = None if data is None else urllib.parse.urlencode(data).encode()
    request = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=timeout) as response:
            if protective_status(response.status):
                raise ServiceStop("服务要求登录、验证或限流，停止后续业务请求")
            if response.status != 200:
                raise TaskError('HTTP 状态异常')
            raw = response.read(limit + 1)
        if len(raw) > limit:
            raise TaskError('响应过大')
        if raw.lstrip().lower().startswith((b"<!doctype html", b"<html")):
            raise ServiceStop("服务返回验证页面，停止后续业务请求")
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise TaskError('响应结构异常')
        message = str(result.get("msg") or result.get("message") or "").lower()
        if protective_status(result.get("code")) or any(marker in message for marker in (
            "请先验证", "安全验证", "请完成验证", "请求过于频繁", "限流", "风控",
            "verification required", "too many requests", "challenge required",
        )):
            raise ServiceStop("服务要求验证或限流，停止后续业务请求")
        return result
    except urllib.error.HTTPError as error:
        if protective_status(error.code):
            raise ServiceStop("服务要求登录、验证或限流，停止后续业务请求") from None
        raise TaskError('HTTP 状态异常') from None
    except TaskError:
        raise
    except Exception:
        # 异常可能含请求地址、服务端内容或认证信息，禁止直接输出。
        raise TaskError('网络、超时或 JSON 解析失败') from None


def verified(result):
    if result.get('code') != 200:
        raise TaskError('业务码未确认成功')
    return result


def normalized(value):
    return re.sub(r'\s+', ' ', value).strip() if isinstance(value, str) else ''


def explicit_comment_text():
    text = os.getenv("MIFAN_LOCAL_TEXT", "")
    if text and (not text.strip() or len(text) > 280):
        raise TaskError("MIFAN_LOCAL_TEXT 需要有正文且最多 280 字")
    return text


def public_text():
    return explicit_comment_text() or random_text(LOCAL)[0]



class Account:
    def __init__(self, index, user, password, tasks, dry):
        self.index, self.user, self.password = index, user, password
        self.tasks, self.dry, self.token = tasks, dry, ''
        self.counts = dict(success=0, alreadyComplete=0, skipped=0, failed=0)
        self.stage_number = 0
        self.service_stopped = False
        self.provider_uid = None
        self.duplicate_account = False
        self.state_path = Path(os.getenv('MIFAN_STATE_DIR', str(Path(__file__).resolve().parent / '.mifan-state'))) / (hashlib.sha256(user.encode()).hexdigest() + '.json')
        self.state = {'liked': [], 'commented': [], 'offset': -1}

    def request(self, action, data=None, method='POST'):
        path = URLS.get(action, action)
        headers = {'User-Agent': 'Mozilla/5.0', 'X-Requested-With': 'XMLHttpRequest',
                   'Referer': 'https://mifan.61.com/dist/', 'Origin': 'https://mifan.61.com',
                   'Content-Type': 'application/x-www-form-urlencoded'}
        if self.token:
            headers['Authorization'] = self.token
        return http(BASE + path, method, headers, data)

    def login(self):
        result = verified(self.request('login', {'gid': 689, 'uid': self.user,
                          'password': hashlib.md5(self.password.encode()).hexdigest(),
                          'tad': '', 'encrypt': 'true'}))
        token = result.get('token')
        if not isinstance(token, str) or not token:
            raise TaskError('登录成功响应缺少 Token')
        self.token = token
        return 'success'

    def profile(self):
        result = self.request('profile')
        # 原接口返回顶层 gold/nickname；出现业务码时仍必须验证。
        if 'code' in result:
            verified(result)
        gold = result.get('gold')
        if isinstance(gold, bool) or not isinstance(gold, (int, float)) or gold < 0:
            raise TaskError('余额响应未确认有效')
        uid = result.get('uid')
        if (type(uid) is int and uid >= 0) or (isinstance(uid, str) and re.fullmatch(r'[A-Za-z0-9_.-]{1,128}', uid)):
            self.provider_uid = str(uid)
            log(f'账号 {self.index}：官方身份已核对')
        log(f'米粒余额：{gold}')
        return 'success'

    def sign(self):
        result = self.request('sign')
        if result.get('data') == '已签到':
            return 'alreadyComplete'
        verified(result)
        return 'success'

    def feed(self, count, offset=-1):
        result = self.request('feed', {'type': 'latest', 'offset': offset, 'count': count,
                                      'start_time': 0, 'end_time': 0, 'tag_id': 'undefined',
                                      'timestamp': int(time.time())})
        if 'code' in result:
            verified(result)
        data = result.get('data')
        if not isinstance(data, dict) or not isinstance(data.get('current_page'), list):
            raise TaskError('动态流响应结构异常')
        items = []
        for item in data['current_page']:
            if not isinstance(item, dict) or item.get('cmd_id') != 7003:
                continue
            entry = item.get('data')
            if not isinstance(entry, dict):
                raise TaskError('文章响应结构异常')
            aid = str(entry.get('article_id', ''))
            if not aid.isdigit() or int(aid) <= 0:
                raise TaskError('文章标识无效')
            items.append((aid, bool(normalized(entry.get('text')))))
        return items, data.get('next_offset', -1)

    def save(self):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.state_path.with_suffix('.tmp')
        temporary.write_text(json.dumps(self.state), encoding='utf-8')
        temporary.replace(self.state_path)

    def like(self):
        items, _ = self.feed(20)
        selected = [aid for aid, _ in items if aid not in self.state['liked']][:20]
        if not selected:
            return 'skipped'
        failures = 0
        for aid in selected:
            try:
                verified(self.request(f'article/likes/{aid}/'))
                self.state['liked'].append(aid)
                self.save()
                log(f'✅ 点赞文章 {aid}，进度已保存')
            except ServiceStop:
                raise
            except (TaskError, OSError):
                failures += 1
                log(f'❌ 点赞文章 {aid} 未确认成功')
            time.sleep(random.uniform(3, 10))
        if failures:
            raise TaskError(f'点赞失败 {failures} 次')
        return 'success'

    def comment(self):
        items, offset = self.feed(15, self.state['offset'])
        selected = [aid for aid, has_text in items if has_text and aid not in self.state['commented']][:10]
        if not selected:
            return 'skipped'
        failures = 0
        for aid in selected:
            try:
                result = verified(self.request('comment', {'comment_article_id': aid,
                                  'post_text': public_text(), 'post_atcount': 0}))
                if not result.get('data'):
                    raise TaskError('评论结果未确认')
                self.state['commented'].append(aid)
                self.save()
                log(f'✅ 评论文章 {aid}，进度已保存')
                if result.get('gold') == -1:
                    log('⏭️ 官方返回无米粒奖励，停止后续评论')
                    break
                time.sleep(random.uniform(30, 60))
            except ServiceStop:
                raise
            except (TaskError, OSError):
                failures += 1
                log(f'❌ 评论文章 {aid} 未确认成功')
        if failures:
            raise TaskError(f'评论失败 {failures} 次；保留游标以便下次重试')
        # 达到数量上限时不跳过当前页剩余文章。
        if len(selected) < 10:
            self.state['offset'] = offset
            self.save()
        return 'success'

    def repair(self):
        result = self.request('recent', method='GET')
        if 'code' in result:
            verified(result)
        days = result.get('data')
        if not isinstance(days, list):
            raise TaskError('补签日期响应结构异常')
        failures, done = 0, 0
        for day in days:
            if not isinstance(day, dict) or len(day) != 1:
                raise TaskError('补签日期结构异常')
            date, status = next(iter(day.items()))
            if status != 0:
                continue
            if not isinstance(date, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
                raise TaskError('补签日期无效')
            try:
                verified(self.request('repair', {'complement_date': date}))
                done += 1
                log(f'✅ 补签 {date}')
            except ServiceStop:
                raise
            except TaskError:
                failures += 1
                log(f'❌ 补签 {date} 未确认成功')
            time.sleep(3)
        if failures:
            raise TaskError(f'补签失败 {failures} 次')
        return 'success' if done else 'alreadyComplete'

    def logout(self):
        verified(self.request('logout'))
        self.token = ''
        return 'success'

    def stage(self, label, function):
        self.stage_number += 1
        start = time.monotonic()
        log(f'账号 {self.index} 阶段 {self.stage_number}：{label}')
        try:
            if self.service_stopped:
                status, detail = 'skipped', '⏭️ 服务保护已触发，未发起请求'
            elif self.dry:
                status, detail = 'success', '预演通过（未发送请求）'
            else:
                status = function()
                detail = {'success': '✅ 成功', 'alreadyComplete': '☑️ 已完成', 'skipped': '⏭️ 无待处理项'}[status]
            self.counts[status] += 1
            log(f'{detail}；耗时 {time.monotonic()-start:.2f}秒')
            return True
        except Exception as exc:
            self.service_stopped = isinstance(exc, ServiceStop)
            self.counts['failed'] += 1
            message = str(exc) if isinstance(exc, TaskError) else '本地进度或响应处理失败'
            log(f'❌ {message}；耗时 {time.monotonic()-start:.2f}秒')
            return False

    def run(self, seen_provider_ids):
        start = time.monotonic()
        if self.dry:
            log(f'账号 {self.index}：凭据格式有效；预演不读写进度，不执行公开操作')
        elif self.state_path.exists():
            try:
                state = json.loads(self.state_path.read_text(encoding='utf-8'))
                if not isinstance(state, dict) or not all(isinstance(state.get(k), list) for k in ('liked', 'commented')):
                    raise ValueError()
                self.state.update(state)
            except Exception:
                self.stage('加载进度', lambda: (_ for _ in ()).throw(TaskError('进度损坏，停止账号以避免重复公开操作')))
                return self.result(start)
        if self.stage('登录', self.login):
            try:
                self.stage('任务前余额与身份', self.profile)
                if self.provider_uid is not None:
                    if self.provider_uid in seen_provider_ids:
                        self.duplicate_account = True
                        self.counts['skipped'] += len(self.tasks)
                        log(f'⏭️ 账号 {self.index} 与已检查的服务账号一致，跳过重复任务')
                    else:
                        seen_provider_ids.add(self.provider_uid)
                if not self.duplicate_account:
                    for action in self.tasks:
                        self.stage({'sign':'每日签到', 'like':'动态点赞', 'comment':'公开评论', 'repair':'补签'}[action], getattr(self, action))
                    self.stage('任务后余额与身份', self.profile)
            finally:
                self.stage('登出', self.logout)
        return self.result(start)

    def result(self, start):
        result = {'account': self.index, 'status': self.counts['failed'] == 0 and not self.duplicate_account,
                  'duplicate': self.duplicate_account and self.counts['failed'] == 0,
                  **self.counts, 'total': sum(self.counts.values()), 'seconds': round(time.monotonic()-start, 2)}
        log(f'账号 {self.index} 统计：总任务 {result["total"]}，成功 {result["success"]}，已完成 {result["alreadyComplete"]}，跳过 {result["skipped"]}，失败 {result["failed"]}，耗时 {result["seconds"]}秒')
        return result


def accounts():
    merged = {}
    for line in os.getenv('MIFAN_ACCOUNTS', '').splitlines():
        if not line.strip():
            continue
        user, separator, password = line.partition('|')
        if not separator or not user.strip() or not password:
            raise TaskError('MIFAN_ACCOUNTS 每行必须为用户名|密码')
        merged.setdefault(user.strip(), password)

    users = [line.strip() for line in os.getenv('MIFAN_USER', '').splitlines() if line.strip()]
    passwords = [line for line in os.getenv('MIFAN_PASSWORD', '').splitlines() if line.strip()]
    if users or passwords:
        if len(users) == len(passwords):
            for name, password in zip(users, passwords):
                merged.setdefault(name, password)
        elif merged:
            log('⚠️ 旧账号变量行数不匹配，已跳过旧配置')
        else:
            raise TaskError('MIFAN_USER 与 MIFAN_PASSWORD 必须逐行对应')

    if not merged:
        raise TaskError('请设置 MIFAN_ACCOUNTS；兼容变量必须每行对应且数量一致')
    return list(merged.items())


def notify(body, dry):
    if not enabled('QINGLONG_NOTIFY', '1'):
        return '已关闭'
    if dry:
        log('通知预演：摘要已准备，不加载通知模块或联网')
        return '预演'
    # 通知模块为可选青龙集成，业务逻辑无外部文件依赖。
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        try:
            from notify import send
            send('米饭APP日常维护', body)
            return '已发送'
        except Exception:
            pass
        roots = [os.getenv('QINGLONG_NOTIFY_DIR', ''), '/ql/data/scripts', '/ql/scripts']
        for root in filter(None, roots):
            path = Path(root) / 'notify.py'
            if path.is_file():
                try:
                    spec = importlib.util.spec_from_file_location('mifan_ql_notify', path)
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    module.send('米饭APP日常维护', body)
                    return '已发送'
                except Exception:
                    pass
            js = Path(root) / 'sendNotify.js'
            if js.is_file():
                try:
                    subprocess.run(['node', '-e', 'require(process.argv[1]).sendNotify(process.argv[2],process.argv[3]).catch(()=>process.exit(1))', str(js), '米饭APP日常维护', body], check=True, timeout=30, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return '已发送'
                except Exception:
                    pass
    return '不可用或发送失败（不影响业务退出码）'


def main():
    start, dry = time.monotonic(), enabled('MIFAN_DRY_RUN')
    log('🍚 米饭APP日常维护')
    log(f'开始时间：{datetime.now():%Y-%m-%d %H:%M:%S}；模式：{"断网预演" if dry else "正式执行"}')
    results, total, config_error = [], 0, False
    service_stopped = False
    try:
        pairs = accounts()
        total = len(pairs)
        tasks = list(dict.fromkeys(x.strip() for x in os.getenv('MIFAN_TASKS', 'sign').split(',') if x.strip()))
        if enabled('ENABLE_REPAIR') and 'repair' not in tasks:
            tasks.append('repair')
        if not tasks or any(x not in {'sign', 'like', 'comment', 'repair'} for x in tasks):
            raise TaskError('MIFAN_TASKS 仅允许 sign,like,comment,repair')
        if 'comment' in tasks:
            explicit_comment_text()
        log(f'账号总数：{total}；任务：{",".join(tasks)}')
        seen_provider_ids = set()
        for index, (user, password) in enumerate(pairs, 1):
            account = Account(index, user, password, tasks, dry)
            results.append(account.run(seen_provider_ids))
            if account.service_stopped:
                service_stopped = True
                log(f'⏭️ 服务保护已触发，跳过剩余 {total - index} 个账号')
                break
    except TaskError as exc:
        config_error = True
        log(f'❌ 配置错误：{exc}')
        log(f'账号总数：{total}')
    success = sum(result['status'] for result in results)
    duplicate_accounts = sum(result['duplicate'] for result in results)
    failed = total if config_error else len(results) - success - duplicate_accounts
    skipped_accounts = 0 if config_error else total - len(results) + duplicate_accounts
    status = 'configuration-error' if config_error else ('dry-run' if dry and not failed else 'success' if not failed else 'partial-failure' if success else 'failure')
    exit_code = 1 if config_error or failed else 0
    body = f'状态：{status}\n账号总数：{total}\n成功：{success}\n失败：{failed}\n跳过：{skipped_accounts}\n配置错误：{int(config_error)}'
    footer, _ = random_text(dry_run=dry or config_error or service_stopped, timeout=3.0)
    notification = notify(f"{body}\n{footer}", dry)
    log('------------------------------------------------')
    log(body.replace('\n', '；'))
    counters = {key: sum(r[key] for r in results) for key in ('total', 'success', 'alreadyComplete', 'skipped', 'failed')}
    log(f'子任务统计：{json.dumps(counters, ensure_ascii=False)}')
    log(f'通知状态：{notification}；总耗时：{time.monotonic()-start:.2f}秒')
    log(f'完成时间：{datetime.now():%Y-%m-%d %H:%M:%S}；最终状态：{status}')
    summary = {'status': status, 'accounts': total, 'success': success, 'failed': failed, 'skippedAccounts': skipped_accounts,
               'configurationError': config_error, 'results': results, 'tasks': counters,
               'notification': notification, 'exitCode': exit_code}
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer, flush=True)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
