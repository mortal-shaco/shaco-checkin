#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: NewAPI 活动中心签到
# cron: 22 8 * * *
# SPDX-License-Identifier: MIT
"""NewAPI fork「活动中心 / 星河 / 晚晚舟」独立签到（仅标准库）。

来源：yan470777-commits/checkin，activity_checkin.py；MIT License。
上游适配部分深度定制 new-api fork：传统 POST /api/user/checkin 被替换为
活动中心白银签到、星河每日领取或晚晚舟 /api/v1 签到。系统访问令牌(nap_)只读，
写操作需账号密码登录获取 JWT。本维护版转为青龙可调度独立任务，不依赖私有
仓库、上游模块或外部可执行文件。

上游相对旧版新增：登录会话数已满（AUTH_SESSION_LIMIT）可操作说明；活动中心
签到命令超时后只读复查；服务端返回「已签到/已领取」时按已完成处理。

ACTIVITY_CHECKIN_ACCOUNTS：每个非空行一个账号。推荐 JSON：
{"url":"https://站点根","username":"用户名","password":"密码"}；
可选 user_id、site_hint（activity_center / xingya / wanwanzhou / auto）。
也支持「站点|用户名|密码」；仅拆前两个竖线，密码可含竖线。若密码后仍有
「|数字用户ID」或「|site_hint」字段，可再追加；site_hint 须为上述关键字。
在浏览器登录本人站点，使用自己的用户名与密码；user_id 可从 /api/user/self
的 data.id 或请求头 New-Api-User 取得，不能凭用户名猜测。
auto 只在明确识别活动中心状态后执行白银签到；星河与晚晚舟分别显式选择
xingya 或 wanwanzhou。活动中心接口不存在时显示配置指引。站点需要验证或限流时
立即停止该站点。旧明文站点以及跨站跳转需改用本人查证的官方 HTTPS 入口。
ACTIVITY_CHECKIN_TIMEOUT：单次请求超时秒数，默认 30，范围 5..120。
ACTIVITY_CHECKIN_DRY_RUN=1：完全断网预演，只校验配置，不声明业务成功。
QINGLONG_NOTIFY=auto/1/0；QINGLONG_NOTIFY_SCRIPTS 与 QINGLONG_NOTIFY_DIR 见契约。
上游未声明 cron；本版建议每天 08:22。不打印密码、JWT、原始响应。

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
"""
_QL_LOG_TITLE = 'NewAPI 活动中心签到'
_QL_LOG_MODE_VARS = ('ACTIVITY_CHECKIN_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('',), ('accounts',))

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

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import datetime
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

TITLE = "NewAPI 活动中心签到"
CATALOG_ID = "1e2ace06c33b3dec"
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
SITE_HINTS = {"activity_center", "xingya", "wanwanzhou", "auto"}
STATES = ("success", "alreadyComplete", "skipped", "failure")
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
USER_AGENT = "Qinglong-NewAPI-Activities/1"
MAX_RESPONSE_BYTES = 1024 * 1024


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
    """只允许固定的脱敏说明进入日志。"""


class ServiceStop(SafeError):
    """该站点要求交互或明确限制访问。"""


class UncertainResponse(SafeError):
    """网络或响应中断，无法确定服务端写入状态。"""


class DuplicateAction(SafeError):
    """该业务在此次运行已发送一次写请求。"""


def clock():
    return datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S%z")


def log(text):
    _ql_log_print("[{}] {}".format(time.strftime("%H:%M:%S"), text), flush=True)


def redact_text(value, secrets):
    text = str(value)
    for secret in secrets:
        if secret and secret in text:
            text = text.replace(secret, "[已隐藏]")
    text = re.sub(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", text)
    return "".join(c if c.isprintable() else " " for c in text)


def clean_identity(value, secrets):
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return ""
    text = str(value).strip()
    if not text or any(secret and secret in text for secret in secrets):
        return ""
    if re.fullmatch(r"(?i)bearer\s+\S+", text):
        return ""
    return redact_text(text, secrets)


def normalize_base_url(raw):
    if not isinstance(raw, str):
        raise SafeError("站点地址必须是字符串")
    value = raw.strip().rstrip("/")
    if not value or any(c.isspace() for c in value):
        raise SafeError("站点地址格式错误")
    try:
        parsed = urllib.parse.urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise SafeError("站点地址无法解析") from exc
    if (parsed.scheme != "https" or not parsed.hostname or port == 0 or "\\" in value
            or not value.isascii() or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise SafeError("站点地址须为本人确认的 HTTPS 根地址")
    if parsed.username is not None or parsed.password is not None or "?" in value or "#" in value:
        raise SafeError("站点地址不能包含嵌入凭据、查询参数或片段")
    if parsed.path not in ("", "/"):
        raise SafeError("请填写站点根地址，不要带业务路径")
    return "{}://{}".format(parsed.scheme, parsed.netloc)


def parse_timeout():
    raw = os.environ.get("ACTIVITY_CHECKIN_TIMEOUT", "30").strip() or "30"
    try:
        value = int(raw)
    except ValueError as exc:
        raise SafeError("ACTIVITY_CHECKIN_TIMEOUT 必须是整数秒") from exc
    if value < 5 or value > 120:
        raise SafeError("ACTIVITY_CHECKIN_TIMEOUT 允许范围 5..120")
    return value


def parse_account_line(line, index):
    text = line.strip()
    if not text:
        raise SafeError("账号 {} 为空行".format(index))
    data = None
    if text.startswith("{"):
        try:
            payload = json.loads(text)
        except ValueError as exc:
            raise SafeError("账号 {} JSON 无法解析".format(index)) from exc
        if not isinstance(payload, dict):
            raise SafeError("账号 {} JSON 必须是对象".format(index))
        data = payload
    else:
        parts = text.split("|", 2)
        if len(parts) < 3:
            raise SafeError(
                "账号 {} 格式错误；请使用 JSON 或「站点|用户名|密码」".format(index)
            )
        url, username, rest = parts[0].strip(), parts[1].strip(), parts[2]
        user_id = None
        site_hint = "auto"
        password = rest
        # 从右侧剥离已知 site_hint，再剥离纯数字 user_id；保留密码中的竖线。
        trail = rest
        while True:
            if "|" not in trail:
                password = trail
                break
            left, right = trail.rsplit("|", 1)
            right = right.strip()
            if right.lower() in SITE_HINTS:
                site_hint = right.lower()
                trail = left
                continue
            if re.fullmatch(r"\d{1,18}", right):
                user_id = right
                trail = left
                continue
            password = trail
            break
        data = {
            "url": url,
            "username": username,
            "password": password,
            "user_id": user_id,
            "site_hint": site_hint,
        }

    url = normalize_base_url(data.get("url") or data.get("base_url") or "")
    username = data.get("username") or data.get("email") or ""
    password = data.get("password") or ""
    if not isinstance(username, str) or not username.strip():
        raise SafeError("账号 {} 缺少用户名".format(index))
    if not isinstance(password, str) or not password:
        raise SafeError("账号 {} 缺少密码".format(index))
    if any(c in username for c in "\r\n") or any(c in password for c in "\r\n"):
        raise SafeError("账号 {} 用户名或密码不能跨行".format(index))
    user_id = data.get("user_id")
    if user_id is None or user_id == "":
        user_id = None
    else:
        user_id = str(user_id).strip()
        if not re.fullmatch(r"\d{1,18}", user_id):
            raise SafeError("账号 {} 的 user_id 须为数字".format(index))
    site_hint = str(data.get("site_hint") or data.get("mode") or "auto").strip().lower()
    if site_hint not in SITE_HINTS:
        raise SafeError(
            "账号 {} 的 site_hint 仅允许 activity_center/xingya/wanwanzhou/auto".format(
                index
            )
        )
    return {
        "url": url,
        "username": username.strip(),
        "password": password,
        "user_id": user_id,
        "site_hint": site_hint,
    }


def load_accounts():
    raw = os.environ.get("ACTIVITY_CHECKIN_ACCOUNTS", "")
    lines = [line for line in raw.splitlines() if line.strip()]
    if not lines:
        raise SafeError(
            "未配置 ACTIVITY_CHECKIN_ACCOUNTS；每个非空行一个账号（JSON 或 站点|用户名|密码）"
        )
    return [parse_account_line(line, index) for index, line in enumerate(lines, 1)]


def site_key(url):
    parsed = urllib.parse.urlsplit(url)
    return parsed.hostname, parsed.port or 443


def check_service_stop(status, headers=None, payload=None, text=""):
    if status in (403, 409, 423, 429) or (status == 503 and headers and headers.get("Retry-After")):
        raise ServiceStop("站点拒绝访问、会话已满或限制请求；请在站点本人处理")
    if headers and headers.get("cf-mitigated", "").lower() == "challenge":
        raise ServiceStop("站点要求交互验证；请在站点本人处理")
    fields = [payload]
    if isinstance(payload, dict):
        fields.extend((payload.get("error"), payload.get("data")))
    for field in fields:
        if isinstance(field, str):
            text += " " + field.lower()
        if isinstance(field, dict):
            text += " " + " ".join(str(field[key]).lower() for key in
                                   ("message", "msg", "code", "detail", "reason", "error_code")
                                   if isinstance(field.get(key), (str, int)))
            if any(field.get(key) is True for key in
                   ("require_2fa", "require_mfa", "require_captcha", "require_verification",
                    "requires_verification", "captcha_required", "require_pow", "pow_required")):
                raise ServiceStop("站点要求交互验证；请在站点本人处理")
    markers = ("captcha", "turnstile", "cf-challenge", "challenge-platform", "just a moment",
               "proof of work", "工作量证明", "challenge_required", "verification_required",
               "verification required", "mfa_required", "2fa_required", "人机验证", "验证码",
               "人工验证", "二次验证", "安全验证", "身份验证", "限流", "请求频繁", "操作频繁",
               "稍后再试", "会话数已满", "rate limit", "rate_limit", "too many requests",
               "auth_session_limit", "auth_session_issuance_limit", "login session limit")
    if any(marker in text for marker in markers) or re.search(r"(?<![a-z])pow(?![a-z])", text):
        raise ServiceStop("站点要求验证或限制请求；请在站点本人处理")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HttpClient:
    def __init__(self, timeout, dry_run=False):
        self.timeout = timeout
        self.dry_run = dry_run
        self.sent_actions = set()
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirect()
        )

    def request(self, url, method="GET", headers=None, body=None, allow_redirect_location=False):
        if self.dry_run:
            raise SafeError("断网预演禁止 HTTP 请求")
        payload = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
        request_headers = {
            "Accept": "application/json, text/plain, */*",
            "User-Agent": USER_AGENT,
        }
        if headers:
            request_headers.update(headers)
        if payload is not None and "Content-Type" not in request_headers:
            request_headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            url, data=payload, headers=request_headers, method=method
        )
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                status = response.getcode()
                raw = response.read(MAX_RESPONSE_BYTES + 1)
                location = response.headers.get("Location", "")
                response_headers = response.headers
        except urllib.error.HTTPError as error:
            status = error.code
            response_headers = error.headers
            location = response_headers.get("Location", "") if response_headers else ""
            try:
                raw = error.read(MAX_RESPONSE_BYTES + 1)
            except Exception:
                raw = b""
            finally:
                error.close()
        except Exception as exc:
            raise UncertainResponse("网络、超时或 TLS 校验失败") from exc
        check_service_stop(status, headers=response_headers)
        if 300 <= status < 400:
            if allow_redirect_location and status in (307, 308):
                return status, None, location
            raise ServiceStop("站点登录或业务发生非授权重定向；请在站点本人处理")
        if len(raw) > MAX_RESPONSE_BYTES:
            raise SafeError("响应超过大小限制")
        if not raw:
            return status, None, location
        try:
            text = raw.decode("utf-8")
            data = json.loads(text)
        except (UnicodeError, ValueError, RecursionError):
            data = None
            check_service_stop(status, text=raw.decode("utf-8", errors="replace").lower())
        check_service_stop(status, payload=data)
        return status, data, location

    def claim_once(self, url, headers, body=None):
        account = headers["New-Api-User"]
        if not re.fullmatch(r"0*[1-9][0-9]{0,17}", account):
            raise SafeError("缺少可核实的本人数字 UID，暂未提交")
        key = (site_key(url), int(account), urllib.parse.urlsplit(url).path)
        if key in self.sent_actions:
            raise DuplicateAction("同一站点和账号本轮已发送此项写请求")
        self.sent_actions.add(key)
        return self.request(url, method="POST", headers=headers, body=body)


def auth_headers(base_url, jwt, user_id, referer_path="/activities/checkin"):
    return {
        "Authorization": "Bearer {}".format(jwt),
        "New-Api-User": str(user_id or ""),
        "Origin": base_url,
        "Referer": "{}{}".format(base_url, referer_path),
        "Content-Type": "application/json",
    }


def extract_message(payload):
    if not isinstance(payload, dict):
        return "响应不是 JSON 对象"
    message = payload.get("message")
    if isinstance(message, str) and message.strip():
        return message.strip()[:160]
    error = payload.get("error")
    if isinstance(error, dict):
        nested = error.get("message")
        if isinstance(nested, str) and nested.strip():
            return nested.strip()[:160]
    return "业务失败"


def is_session_limit_message(code, message):
    code_text = str(code or "")
    msg = str(message or "")
    low = msg.lower()
    return (
        code_text == "AUTH_SESSION_LIMIT"
        or "session limit" in low
        or "active login sessions" in low
        or "登录会话数已满" in msg
        or "会话数已满" in msg
    )


def jwt_login(http, base_url, username, password):
    status, data, _ = http.request(
        "{}/api/user/login".format(base_url),
        method="POST",
        body={"username": username, "password": password},
    )
    if status in (401, 403):
        raise SafeError("登录凭据无效")
    if status == 200 and isinstance(data, dict):
        token = (
            (data.get("data") or {}).get("access_token")
            if isinstance(data.get("data"), dict)
            else None
        )
        if not reported_failure(data) and isinstance(token, str) and token and token.isascii() and not any(
                char.isspace() or ord(char) < 32 or ord(char) == 127 for char in token):
            user = (data.get("data") or {}).get("user") if isinstance(data.get("data"), dict) else {}
            if not isinstance(user, dict):
                user = {}
            return token, user
        message = extract_message(data)
        if is_session_limit_message(data.get("code"), message):
            raise ServiceStop("登录会话数已满，请在已登录设备查看「登录会话」")
        raise SafeError("登录业务失败，请核对官方会话或账号")
    if status != 200 or not isinstance(data, dict):
        raise SafeError("登录失败（HTTP {}）".format(status))
    raise SafeError("登录失败：未返回 JWT")


def identity_from_user(user, secrets):
    if not isinstance(user, dict):
        return ""
    for key in ("display_name", "displayName", "nickname", "username", "name", "id", "uid"):
        value = clean_identity(user.get(key), secrets)
        if value:
            return value
    return ""


def activity_data(status, payload):
    if (status != 200 or not isinstance(payload, dict) or reported_failure(payload)
            or not isinstance(payload.get("data"), dict)):
        raise SafeError("活动中心未确认有效签到状态")
    data = payload["data"]
    checkin = data.get("checkin")
    today = data.get("today")
    if (not isinstance(checkin, dict) or not isinstance(checkin.get("calendar"), list)
            or not isinstance(today, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", today)):
        raise SafeError("活动中心今日日期或签到日历缺少有效状态")
    return data


def activity_today(data, expected_day=None):
    if expected_day is not None and data["today"] != expected_day:
        raise SafeError("签到状态复查时服务端日期已改变")
    for item in data["checkin"]["calendar"]:
        if isinstance(item, dict) and item.get("day") == data["today"]:
            silver = item.get("silver")
            return True, silver if type(silver) is int and silver >= 0 else None
    return False, None


def query_activity_today(http, base_url, headers, today):
    status, payload, _ = http.request(f"{base_url}/api/user/activities/status", headers=headers)
    return activity_today(activity_data(status, payload), expected_day=today)


def silver_detail(state, silver):
    return f"{state}（+{silver} 白银）" if silver is not None else state


def looks_like_already_done(message):
    text = str(message or "").strip().lower()
    return any(marker in text for marker in
               ("今日已签到", "今天已签到", "已完成今日签到", "今日已领取", "今天已领取",
                "already checked in", "already signed in", "already claimed"))


def checkin_activity_center(http, base_url, headers, data):
    checked, silver = activity_today(data)
    if checked:
        return "alreadyComplete", silver_detail("今日已签到", silver)
    config = data.get("config")
    if data.get("paused") or (isinstance(config, dict) and config.get("enabled") is False):
        return "skipped", "活动中心签到未启用或已暂停"

    try:
        status, result, _ = http.claim_once(
            f"{base_url}/api/user/activities/command", headers,
            {"kind": "checkin", "target": None, "request_id": str(uuid.uuid4())},
        )
    except UncertainResponse:
        time.sleep(2)
        checked, silver = query_activity_today(http, base_url, headers, data["today"])
        if checked:
            return "alreadyComplete", silver_detail("写请求响应不明，复查确认今日已签到", silver)
        raise SafeError("签到写请求结果未确认；本轮停止，未重发") from None

    if status != 200 or not isinstance(result, dict):
        raise SafeError("活动中心签到未确认有效回执")
    success = result.get("success") is True
    if not success and not looks_like_already_done(extract_message(result)):
        raise SafeError("活动中心签到业务失败")
    checked, silver = query_activity_today(http, base_url, headers, data["today"])
    if not checked:
        raise SafeError("签到回执未得到今日状态复查确认")
    state = "success" if success else "alreadyComplete"
    detail = "签到成功" if success else "今日已签到"
    return state, silver_detail(detail, silver)


def checkin_xingya(http, base_url, jwt, user_id):
    headers = auth_headers(base_url, jwt, user_id, referer_path="/personal")
    status, result, _ = http.claim_once(f"{base_url}/api/user/xingya-daily-claim", headers)
    if status != 200 or not isinstance(result, dict):
        raise SafeError("星河领取未确认有效回执")
    data = result.get("data") if isinstance(result.get("data"), dict) else {}
    if reported_failure(result):
        if looks_like_already_done(extract_message(result)) and result.get("success") is False:
            return "alreadyComplete", "今日已领取"
        raise SafeError("星河领取业务失败")
    if data.get("already_claimed") is True:
        return "alreadyComplete", "今日已领取"
    quota = data.get("quota_awarded")
    if type(quota) is not int or quota < 0:
        raise SafeError("星河领取回执缺少有效的奖励额度")
    if result.get("success") is not True and data.get("already_claimed") is not False:
        raise SafeError("星河领取回执缺少明确业务结果")
    return "success", f"签到成功（+{quota} 额度）"




def checkin_wanwanzhou(http, base_url, username, password, expected_uid):
    login_body = {"username": username, "email": username, "password": password}
    headers = {"Content-Type": "application/json"}
    login_path = "/api/v1/auth/login"
    login_url = base_url + login_path
    status, data, location = http.request(
        login_url, method="POST", headers=headers, body=login_body, allow_redirect_location=True,
    )
    if status in (307, 308):
        if not location:
            raise ServiceStop("晚晚舟登录重定向缺少目标")
        target = urllib.parse.urljoin(login_url, location)
        try:
            parsed = urllib.parse.urlsplit(target)
            safe = parsed.scheme == "https" and site_key(target) == site_key(base_url)
        except ValueError:
            safe = False
        if (not safe or parsed.path != login_path + "/" or parsed.username is not None
                or parsed.password is not None or "?" in target or "#" in target
                or "\\" in target or any(char.isspace() for char in target)):
            raise ServiceStop("晚晚舟登录跳转离开本人站点的认证入口；已停止")
        status, data, _ = http.request(target, method="POST", headers=headers, body=login_body)
    if status != 200 or reported_failure(data):
        raise SafeError("晚晚舟登录失败，未确认本人会话")
    details = data.get("data") if isinstance(data.get("data"), dict) else {}
    token = details.get("access_token")
    if not isinstance(token, str) or not token or not token.isascii() or any(
            char.isspace() or ord(char) < 32 or ord(char) == 127 for char in token):
        raise SafeError("晚晚舟登录回执缺少有效会话")
    user = details.get("user") if isinstance(details.get("user"), dict) else {}
    user_id = resolve_user_id(expected_uid, user.get("id"))
    auth = {
        "Authorization": f"Bearer {token}",
        "New-Api-User": user_id,
        "Content-Type": "application/json",
    }
    url = base_url + "/api/v1/user/checkin"
    status, status_payload, _ = http.request(url, headers=auth)
    if status != 200 or reported_failure(status_payload) or not isinstance(status_payload.get("data"), dict):
        raise SafeError("晚晚舟未确认有效签到状态")
    sdata = status_payload["data"]
    checked = sdata.get("checked_in_today")
    if type(checked) is not bool:
        raise SafeError("晚晚舟未确认今日签到标记")
    identity = identity_from_user(user, [password, token, username])
    if checked:
        return "alreadyComplete", "今日已签到", identity
    if sdata.get("unlocked") is not True:
        need = sdata.get("invites_needed")
        if type(need) is int and need > 0:
            raise SafeError(f"晚晚舟签到未解锁，站点显示还需邀请 {need} 人")
        raise SafeError("晚晚舟未确认签到已解锁")
    status, result, _ = http.claim_once(url, auth)
    if status != 200 or not wanwanzhou_ok(result):
        raise SafeError("晚晚舟签到业务失败或回执未确认")
    rdata = result.get("data") if isinstance(result.get("data"), dict) else {}
    if rdata.get("already_checked_in") is True:
        return "alreadyComplete", "今日已签到", identity
    status, confirmed, _ = http.request(url, headers=auth)
    if (status != 200 or reported_failure(confirmed) or not isinstance(confirmed.get("data"), dict)
            or confirmed["data"].get("checked_in_today") is not True):
        raise SafeError("晚晚舟写回执未得到今日状态复查确认")
    return "success", "签到成功", identity


def reported_failure(payload):
    if not isinstance(payload, dict) or payload.get("success") is False:
        return True
    code = payload.get("code")
    return code is not None and not (type(code) is int and code in (0, 200) or code in ("0", "200"))


def wanwanzhou_ok(payload):
    if reported_failure(payload):
        return False
    return payload.get("success") is True or type(payload.get("code")) is int and payload["code"] == 0


def resolve_user_id(expected, observed):
    expected = str(expected or "")
    observed = str(observed or "")
    valid = r"0*[1-9][0-9]{0,17}"
    if re.fullmatch(valid, observed):
        if expected and (not re.fullmatch(valid, expected) or int(expected) != int(observed)):
            raise SafeError("登录返回的本人 UID 和配置不一致")
        return observed
    if re.fullmatch(valid, expected):
        return expected
    raise SafeError("登录未返回可核实的本人数字 UID")


def run_activity_flow(http, account, jwt, user_id):
    base_url, hint = account["url"], account["site_hint"]
    if hint == "xingya":
        return checkin_xingya(http, base_url, jwt, user_id)
    headers = auth_headers(base_url, jwt, user_id)
    status, payload, _ = http.request(f"{base_url}/api/user/activities/status", headers=headers)
    if status == 404 and hint == "auto":
        raise SafeError("站点未提供活动中心状态；查明官网业务后显式设置 site_hint")
    return checkin_activity_center(http, base_url, headers, activity_data(status, payload))


class AccountRunner:
    def __init__(self, number):
        self.number = number
        self.started = time.monotonic()
        self.stats = dict.fromkeys(STATES, 0)
        self.status = "failure"
        self.identity = ""

    def stage(self, number, name, operation):
        started = time.monotonic()
        log("账号 {} · 阶段 {} {}：开始".format(self.number, number, name))
        state, detail = "failure", "操作未完成"
        try:
            state, detail, result = operation()
            return result
        except SafeError as error:
            detail = str(error)
            raise
        except Exception:
            detail = "内部处理失败，已抑制异常详情"
            raise SafeError(detail) from None
        finally:
            self.stats[state] += 1
            log(
                "账号 {} · 阶段 {} {}：{} {}（{:.2f}秒）".format(
                    self.number,
                    number,
                    name,
                    ICONS.get(state, ICONS["failure"]),
                    detail,
                    time.monotonic() - started,
                )
            )

    def skip(self, number, name, reason):
        self.stage(number, name, lambda: ("skipped", reason, None))

    def finish(self):
        label = self.identity or "账号{}".format(self.number)
        log(
            "账号 {}（{}）统计：总任务 {}，成功 {}，已完成 {}，跳过 {}，失败 {}，耗时 {:.2f}秒；状态 {}".format(
                self.number,
                label,
                sum(self.stats.values()),
                self.stats["success"],
                self.stats["alreadyComplete"],
                self.stats["skipped"],
                self.stats["failure"],
                time.monotonic() - self.started,
                self.status,
            )
        )


def run_account(runner, account, http, dry_run):
    secrets = [account["password"], account["username"]]

    def parameter_check():
        normalize_base_url(account["url"])
        if account["site_hint"] not in SITE_HINTS:
            raise SafeError("site_hint 无效")
        return "success", "凭据与站点本地格式检查通过，内容不输出", None

    runner.stage(1, "参数检查", parameter_check)
    if dry_run:
        for number, name in (
            (2, "账号密码登录"),
            (3, "公开身份提取"),
            (4, "识别站点并签到"),
        ):
            runner.skip(number, name, "断网预演：不请求登录或签到接口")
        runner.status = "dry-run"
        log("账号 {}：断网预演通过；未验证真实身份、凭据或业务结果".format(runner.number))
        return

    if account["site_hint"] == "wanwanzhou":
        def wanwanzhou():
            try:
                state, detail, identity = checkin_wanwanzhou(
                    http, account["url"], account["username"], account["password"], account["user_id"]
                )
            except DuplicateAction as error:
                state, detail, identity = "skipped", str(error), ""
            return state, detail, (state, identity)

        runner.skip(2, "账号密码登录", "晚晚舟流程内嵌登录，随后统一提取公开身份")
        state, identity = runner.stage(3, "识别站点并签到", wanwanzhou)
        if identity:
            runner.identity = identity
            runner.stage(
                4,
                "公开身份提取",
                lambda: ("success", "公开账号身份：" + identity, None),
            )
        else:
            runner.skip(4, "公开身份提取", "登录响应未提供可显示公开身份，使用账号序号")
        runner.status = state
        return

    def login():
        token, user = jwt_login(http, account["url"], account["username"], account["password"])
        secrets.append(token)
        identity = identity_from_user(user, secrets)
        return "success", "JWT 登录成功", (token, user, identity)

    token, user, identity = runner.stage(2, "账号密码登录", login)
    secrets.append(token)
    if identity:
        runner.identity = identity
        runner.stage(
            3,
            "公开身份提取",
            lambda: ("success", "公开账号身份：" + identity, None),
        )
    else:
        runner.skip(3, "公开身份提取", "登录响应未提供可显示公开身份，使用账号序号")

    def checkin():
        uid = resolve_user_id(account["user_id"], user.get("id"))
        try:
            state, detail = run_activity_flow(http, account, token, uid)
        except DuplicateAction as error:
            state, detail = "skipped", str(error)
        return state, detail, state

    runner.status = runner.stage(4, "识别站点并签到", checkin)


PY_NOTIFY_RUNNER = r'''
import importlib, importlib.util, json, os, socket, subprocess, sys
specification = json.loads(sys.stdin.read())
if specification["dry_run"]:
    def denied(*args, **kwargs):
        raise RuntimeError("dry-run forbids network and external processes")
    class OfflineSocket(socket.socket):
        connect = denied
        connect_ex = denied
        sendto = denied
        sendmsg = denied
    socket.socket = OfflineSocket
    socket.create_connection = denied
    socket.getaddrinfo = denied
    subprocess.Popen = denied
    os.system = denied
    os.popen = denied
    for name in dir(os):
        if name.startswith(("exec", "spawn")) or name in ("fork", "forkpty", "posix_spawn", "posix_spawnp"):
            setattr(os, name, denied)
sys.path.insert(0, specification["directory"])
module = None
if specification["path"] is None:
    try:
        module = importlib.import_module("notify")
    except ModuleNotFoundError as error:
        sys.exit(3 if error.name == "notify" else 1)
else:
    spec = importlib.util.spec_from_file_location("qinglong_notify_adapter", specification["path"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
sender = getattr(module, "send", None)
if not callable(sender):
    sys.exit(3)
result = sender(specification["title"], specification["body"])
sys.exit(1 if result is False else 0)
'''

JS_NOTIFY_RUNNER = r'''
const fs = require('fs');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
if (input.dry_run) {
  const denied = () => { throw new Error('dry-run forbids network and external processes'); };
  require('net').Socket.prototype.connect = denied;
  require('dgram').createSocket = denied;
  for (const name of ['http', 'https']) {
    require(name).request = denied;
    require(name).get = denied;
  }
  require('tls').connect = denied;
  require('http2').connect = denied;
  const dns = require('dns');
  for (const key of Object.keys(dns)) if (typeof dns[key] === 'function') dns[key] = denied;
  for (const key of Object.keys(dns.promises)) if (typeof dns.promises[key] === 'function') dns.promises[key] = denied;
  const cp = require('child_process');
  for (const key of ['spawn', 'spawnSync', 'exec', 'execSync', 'execFile', 'execFileSync', 'fork']) cp[key] = denied;
  require('worker_threads').Worker = denied;
  globalThis.fetch = denied;
}
Promise.resolve().then(() => require(input.path).sendNotify(input.title, input.body))
  .then(result => process.exit(result === false ? 1 : 0))
  .catch(() => process.exit(1));
'''


def notification_enabled():
    switch = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in FALSE_VALUES:
        return False, "全局通知已关闭"
    if switch in TRUE_VALUES:
        return True, "全局通知已启用"
    if switch != "auto":
        return False, "通知开关无效，仅允许 auto 或布尔值"
    selectors = re.split(r"[,;\s]+", os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "").strip())
    script = Path(__file__).resolve()
    identities = {
        CATALOG_ID,
        script.name,
        "activity_checkin.py",
        "candidate.py",
        "scripts/activity_checkin.py",
    }
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            identities.add(script.relative_to(root).as_posix())
        except ValueError:
            pass
    enabled = any(
        selector
        and any(fnmatch.fnmatchcase(identity, selector) for identity in identities)
        for selector in selectors
    )
    return enabled, "已匹配通知选择列表" if enabled else "默认仅通知名单内脚本，本任务未被选择"


def notify(body, dry_run):
    enabled, reason = notification_enabled()
    if not enabled:
        log("通知：⏭️ " + reason)
        return "disabled"
    specification = {
        "title": TITLE,
        "body": body,
        "dry_run": dry_run,
        "directory": str(Path(__file__).resolve().parent),
        "path": None,
    }
    paths = []
    directory = os.environ.get("QINGLONG_NOTIFY_DIR", "").strip()
    if directory:
        paths.append(Path(directory).expanduser())
    paths.extend((Path("/ql/data/scripts"), Path("/ql/scripts")))
    adapters = [("python", None)]
    adapters.extend(
        ("python", directory / "notify.py")
        for directory in paths
        if (directory / "notify.py").is_file()
    )
    node = shutil.which("node")
    if node:
        adapters.extend(
            ("javascript", directory / "sendNotify.js")
            for directory in paths
            if (directory / "sendNotify.js").is_file()
        )
    for kind, path in adapters:
        specification["path"] = str(path.resolve()) if path is not None else None
        command = (
            [sys.executable, "-c", PY_NOTIFY_RUNNER]
            if kind == "python"
            else [node, "-e", JS_NOTIFY_RUNNER]
        )
        try:
            result = subprocess.run(
                command,
                input=json.dumps(specification, ensure_ascii=False),
                text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
                check=False,
            )
            if result.returncode == 0:
                log(
                    "通知：✅ 脱敏总结已交给青龙适配器"
                    + ("（断网保护启用）" if dry_run else "")
                )
                return "sent"
        except Exception:
            pass
    log("通知：⚠️ 青龙适配器不可用、投递失败或被断网保护阻止；保留业务退出码")
    return "unavailable-or-failed"


def main():
    started = time.monotonic()
    started_at = clock()
    dry_setting = os.environ.get("ACTIVITY_CHECKIN_DRY_RUN", "0").strip().lower()
    dry_run = dry_setting in TRUE_VALUES
    accounts = []
    parsed = []
    config_error = None
    stopped_sites = set()
    processed_accounts = set()
    log("========== {} ==========".format(TITLE))
    try:
        if dry_setting not in TRUE_VALUES | FALSE_VALUES:
            raise SafeError("ACTIVITY_CHECKIN_DRY_RUN 配置无效，停止执行")
        timeout = parse_timeout()
        parsed = load_accounts()
        http = HttpClient(timeout=timeout, dry_run=dry_run)
    except SafeError as error:
        config_error = str(error)
        log("开始时间：{}；运行模式：{}；账号数：0".format(
            started_at, "断网预演" if dry_run else "真实执行"
        ))
        log("阶段 0 参数配置：❌ " + config_error)
    else:
        log(
            "开始时间：{}；运行模式：{}；账号数：{}".format(
                started_at, "断网预演" if dry_run else "真实执行", len(parsed)
            )
        )
        for number, account in enumerate(parsed, 1):
            runner = AccountRunner(number)
            accounts.append(runner)
            site = site_key(account["url"])
            identity = (site, account["username"], account["site_hint"])
            try:
                if not dry_run and (site in stopped_sites or identity in processed_accounts):
                    runner.status = "skipped"
                    reason = ("站点先前要求验证或限制请求，已停止该站点" if site in stopped_sites
                              else "此次运行已处理相同站点、账号和业务模式")
                    runner.skip(1, "核对站点和账号", reason)
                else:
                    processed_accounts.add(identity)
                    run_account(runner, account, http, dry_run)
            except ServiceStop:
                stopped_sites.add(site)
                runner.status = "failure"
            except SafeError:
                runner.status = "failure"
            except Exception:
                runner.status = "failure"
                log("账号 {}：❌ 未预期的本地错误，详情已抑制".format(number))
            finally:
                runner.finish()
            if not dry_run and number != len(parsed):
                time.sleep(1)

    counts = {
        state: sum(item.status == state for item in accounts)
        for state in ("success", "alreadyComplete", "failure", "skipped", "dry-run")
    }
    account_total = len(parsed) if not config_error else 0
    succeeded = counts["success"] + counts["alreadyComplete"]
    failed = account_total if config_error else counts["failure"]
    if config_error and not parsed:
        # 配置阶段失败时仍按「至少一次失败」闭合退出。
        failed = max(failed, 1)
    exit_code = 1 if config_error or failed else 0
    status = (
        "configuration-error"
        if config_error
        else "partial-failure"
        if failed and (succeeded or counts["dry-run"])
        else "failure"
        if failed
        else "dry-run"
        if dry_run
        else "skipped"
        if not succeeded and counts["skipped"]
        else "success"
    )
    tasks = {key: sum(account.stats[key] for account in accounts) for key in STATES}
    body = "状态：{}；账号总数：{}；成功数：{}；失败数：{}；预演数：{}；配置错误：{}。".format(
        status,
        account_total if not config_error else 0,
        succeeded,
        failed,
        counts["dry-run"],
        "是" if config_error else "否",
    )
    body += "跳过账号 {}。阶段任务总数 {}，成功 {}，已完成 {}，跳过 {}，失败 {}。".format(
        counts["skipped"], sum(tasks.values()), tasks["success"], tasks["alreadyComplete"],
        tasks["skipped"], tasks["failure"],
    )
    log("阶段 5 通知：开始")
    notification_started = time.monotonic()
    _ql_run_footer, _ = random_text(dry_run=dry_run or bool(stopped_sites), timeout=3.0)
    try:
        notification = notify((body + "\n" + _ql_run_footer), dry_run)
    except Exception:
        notification = "unavailable-or-failed"
        log("通知：⚠️ 适配器发现或调用失败；保留业务退出码")
    log("阶段 5 通知：结束（{:.2f}秒）".format(time.monotonic() - notification_started))
    finished_at = clock()
    elapsed = round(time.monotonic() - started, 2)
    log("--------------------------------------------------------")
    log(
        "任务统计：账号 {}，成功 {}（含已完成 {}），失败 {}，预演 {}，跳过 {}".format(
            account_total if not config_error else 0,
            succeeded,
            counts["alreadyComplete"],
            failed,
            counts["dry-run"],
            counts["skipped"],
        )
    )
    log(
        "子任务统计：总数 {}，成功 {}，已完成 {}，跳过 {}，失败 {}".format(
            sum(tasks.values()),
            tasks["success"],
            tasks["alreadyComplete"],
            tasks["skipped"],
            tasks["failure"],
        )
    )
    log(
        "完成时间：{}；总耗时 {:.2f}秒；通知状态 {}；最终状态 {}".format(
            finished_at, elapsed, notification, status
        )
    )
    _ql_log_print(
        "TASK_SUMMARY="
        + json.dumps(
            {
                "task": TITLE,
                "catalogId": CATALOG_ID,
                "mode": "dry-run" if dry_run else "live",
                "status": status,
                "accounts": account_total if not config_error else 0,
                "success": succeeded,
                "alreadyComplete": counts["alreadyComplete"],
                "failure": failed,
                "dryRun": counts["dry-run"],
                "skippedAccounts": counts["skipped"],
                "configurationError": bool(config_error),
                "tasks": tasks,
                "notification": notification,
                "startTime": started_at,
                "finishTime": finished_at,
                "durationSeconds": elapsed,
                "exitCode": exit_code,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        flush=True,
    )
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
