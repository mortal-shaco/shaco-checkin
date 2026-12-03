#!/usr/bin/env python3
# name: 2cycdx自动签到
# cron: 45 0 * * *
# publish-path: scripts/2cycdx.py
# qinglong-notification-tasks: 核验账号配置,论坛签到
# SPDX-License-Identifier: MIT
# Copyright (c) 2024 Tgkkez
# Copyright (c) 2023 Ripple
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""
两个已审查来源按仓库根 MIT 许可分发，保留上游脚本内原始署名及许可声明：
Tgkkez/2cycdx_Autosignin @ 9afc3b1513b1f0c683e0eda992c1c33d627d9996
  Author: Tgkkez
  Author URI: https://github.com/Tgkkez/2cycdx_Autosignin
  Version: 1.0.1
CelestialRipple/2cycd_Autosignin @ 3f63607d36719166c8deb012357d7b8945dc62cc
  Author: Ripple
  Author URI: https://hiripple.com/
  Version: 1.0.0
两份脚本的原始 License: GNU General Public License v3.0
License URI: https://www.gnu.org/licenses/gpl-3.0.html

CYCDX_COOKIE 绑定 2cycdx.com，CYCD_COOKIE 绑定 2cycd.com，每行一个账号。
仅在用 --site 或 CYCD_SITE 选定站点、或用 CYCD_BASE_URL 明确选定旧站时，
允许该站点回退到 cycd_cookie。保持旧站 00:00 窗口可用 --site 2cycd。
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

# qinglong-random-text: begin
_QL_LOG_TITLE = '2cycdx自动签到'
_QL_LOG_MODE_VARS = ('CYCD_DRY_RUN',)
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


import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


TITLE = "二次元虫洞论坛签到"
ACCOUNT_STEPS = ("核验账号配置", "论坛签到")
SUMMARY_LABELS = {"success": "✅ 成功", "already_complete": "☑️ 已完成",
                  "skipped": "⏭️ 跳过", "failed": "❌ 失败"}
PUBLISH_PATH = "scripts/2cycdx.py"
OLD = "2cycd"
NEW = "2cycdx"
DEFAULT_OLD_ORIGIN = "https://www.2cycd.com"
NEW_ORIGIN = "https://www.2cycdx.com"
CREDENTIAL_FIELDS = {OLD: "CYCD_COOKIE", NEW: "CYCDX_COOKIE"}
PAGE_PATH = "/plugin.php?id=dc_signin"
SIGN_PATH = "/plugin.php?id=dc_signin:sign&inajax=1"
DEFAULT_TEXT = "记上一笔，hold住我的快乐！"
OLD_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
)
ON = {"1", "true", "yes", "on"}
OFF = {"0", "false", "no", "off"}
ALREADY = ("您今日已经签过到", "今日已签到", "今日已经签到", "今天已签到", "今天已经签到", "今日已签过到")
DENIED = (
    "签到失败", "未签到成功", "并未签到成功", "没有签到成功", "尚未签到成功", "未能签到成功",
    "签到未成功", "无法签到", "请先登录", "您尚未登录", "您还未登录", "未登录",
)
NOTIFY_ALIASES = (
    "4a0d6e0728deb3f6", "00e71cec355af1fb", PUBLISH_PATH,
    "scripts/2cycd.py", "scripts/2cycdx_signin.py", "2cycdx.py", "2cycd.py", "2cycdx_signin.py",
    "2cycd", "2cycdx", "2cycd 论坛自动签到", "2cycd 自动签到", "2cycdx自动签到",
)

NOTIFY_PROGRAM = """
import importlib.util
import os
from pathlib import Path
import sys

try:
    from notify import send
except ImportError:
    send = None
    roots = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if os.environ.get("QINGLONG_NOTIFY_DIR"):
        roots.insert(0, Path(os.environ["QINGLONG_NOTIFY_DIR"]))
    for root in roots:
        path = root / "notify.py"
        if path.is_file():
            spec = importlib.util.spec_from_file_location("qinglong_local_notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            break
if not callable(send):
    sys.exit(3)
sys.exit(1 if send(sys.argv[1], sys.stdin.read()) is False else 0)
"""


class ConfigError(ValueError):
    pass


class Unconfirmed(ValueError):
    pass


@dataclass(frozen=True)
class Site:
    name: str
    origin: str
    timeout: float
    read_attempts: int
    fallback: str


def log(message: str) -> None:
    _ql_log_print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def normalized(value) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def old_origin(raw: str) -> str:
    if any(ord(char) <= 32 or ord(char) == 127 for char in raw):
        raise ConfigError("CYCD_BASE_URL 必须是旧站的 HTTPS 地址")
    try:
        parsed = urlsplit(raw)
        host = parsed.hostname
        valid = (
            parsed.scheme == "https" and host and re.fullmatch(r"[a-z0-9.-]+", host)
            and (host == "2cycd.com" or host.endswith(".2cycd.com"))
            and parsed.username is None and parsed.password is None
            and parsed.port in (None, 443) and parsed.netloc.lower() in {host, f"{host}:443"}
            and parsed.path in ("", "/") and not parsed.query and not parsed.fragment
        )
    except ValueError:
        valid = False
    if not valid:
        raise ConfigError("CYCD_BASE_URL 必须是 2cycd.com 域内的官方 HTTPS 站点根地址")
    return f"https://{parsed.netloc.lower()}"


def bounded(env, name, convert, default, minimum, maximum):
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = convert(raw)
    except ValueError:
        raise ConfigError(f"{name} 的数字格式无效") from None
    if not minimum <= value <= maximum:
        raise ConfigError(f"{name} 取值必须在 {minimum} 到 {maximum} 之间")
    return value


def cookie_identity(cookie: str) -> tuple[str, ...]:
    return tuple(sorted(part.strip() for part in cookie.split(";") if part.strip()))


def read_accounts(raw: str, field: str) -> dict[tuple[str, ...], str]:
    accounts = {}
    for line in raw.split("\n"):
        cookie = line.removesuffix("\r").strip(" ")
        if not cookie:
            continue
        if any(ord(char) < 32 or ord(char) == 127 for char in cookie) or "=" not in cookie:
            raise ConfigError(f"{field} 每个非空行须为完整 Cookie，且不得包含控制字符")
        accounts.setdefault(cookie_identity(cookie), cookie)
    return accounts


def configured_accounts(env, selected):
    old_url = env.get("CYCD_BASE_URL", "").strip()
    dedicated = {name: env.get(field, "") for name, field in CREDENTIAL_FIELDS.items()}
    legacy = env.get("cycd_cookie", "")
    active = [selected] if selected else [name for name in (NEW, OLD) if dedicated[name].strip()]
    if legacy.strip() and not selected and old_url and not dedicated[OLD].strip():
        active.append(OLD)
    if not active:
        if legacy.strip():
            raise ConfigError("旧变量 cycd_cookie 的站点不明确，请指定 --site、CYCD_SITE，或填写站点专用变量")
        raise ConfigError("请设置 CYCDX_COOKIE 或 CYCD_COOKIE")
    parsed_accounts = {}
    for name in active:
        field = CREDENTIAL_FIELDS[name]
        raw = dedicated[name]
        if not raw.strip():
            if legacy.strip() and (name == OLD or not old_url):
                field, raw = "cycd_cookie", legacy
            else:
                raise ConfigError(f"所选站点暂无明确归属的账号，请设置 {field}")
        parsed_accounts[name] = read_accounts(raw, field)
        if not parsed_accounts[name]:
            raise ConfigError(f"{field} 缺少账号")

    identities = {
        name: set(parsed_accounts[name]) if name in parsed_accounts else {
            cookie_identity(line) for line in dedicated[name].splitlines() if line.strip()
        }
        for name in (OLD, NEW)
    }
    if identities[OLD].intersection(identities[NEW]):
        raise ConfigError("两个站点的账号配置存在相同 Cookie，请改为各自站点的独立会话")
    return {name: list(accounts.values()) for name, accounts in parsed_accounts.items()}


def configurations(env, selected):
    accounts = configured_accounts(env, selected)
    sites = {}
    for name in accounts:
        if name == OLD:
            fallback = normalized(env.get("CYCD_FALLBACK_TEXT"))
            sites[name] = Site(
                OLD, old_origin(env.get("CYCD_BASE_URL", "").strip() or DEFAULT_OLD_ORIGIN),
                bounded(env, "CYCD_TIMEOUT", float, 10.0, 1, 60),
                bounded(env, "CYCD_RETRIES", int, 3, 1, 5),
                fallback if 0 < len(fallback) <= 280 else DEFAULT_TEXT,
            )
        else:
            fallback = normalized(env.get("CYCD_LOCAL_TEXT"))
            if len(fallback) > 280:
                raise ConfigError("CYCD_LOCAL_TEXT 不得超过 280 字")
            sites[name] = Site(NEW, NEW_ORIGIN, 15.0, 1, fallback or DEFAULT_TEXT)
    return [(sites[name], cookies) for name, cookies in accounts.items()]


class ForumRedirects(HTTPRedirectHandler):
    def __init__(self, allow_same_origin_get: bool):
        self.allow_same_origin_get = allow_same_origin_get

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urlsplit(req.full_url), urlsplit(newurl)
        if (
            not self.allow_same_origin_get or req.get_method() != "GET"
            or new.scheme != "https" or new.netloc.lower() != old.netloc.lower()
        ):
            raise HTTPError(req.full_url, code, "拒绝切换站点或重定向提交", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def request_text(url, *, headers, timeout, limit=1048576, data=None, charset="utf-8", redirects=False):
    request = Request(url, headers=headers, data=data)
    with build_opener(ForumRedirects(redirects)).open(request, timeout=timeout) as response:
        payload = response.read(limit + 1)
        if len(payload) > limit:
            raise Unconfirmed("响应超过安全大小限制")
        declared = response.headers.get_content_charset()
        meta = re.search(br"charset\s*=\s*[\"']?([\w-]+)", payload[:8192], re.I)
        candidates = [declared, meta.group(1).decode("ascii") if meta else None, charset, "utf-8", "gb18030"]
        for encoding in candidates:
            if not encoding:
                continue
            if encoding.lower() in {"gbk", "gb2312"}:
                encoding = "gb18030"
            try:
                return payload.decode(encoding), encoding
            except (LookupError, UnicodeDecodeError):
                continue
    raise Unconfirmed("响应字符编码无法识别")


class ForumPage(HTMLParser):
    def __init__(self, raw):
        super().__init__(convert_charrefs=True)
        self.formhash = None
        self.text = []
        self.identity = []
        self.in_identity = False
        self.identity_container = False
        self.hidden_tag = None
        self.feed(re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", raw, flags=re.S))

    def handle_starttag(self, tag, attrs):
        if self.hidden_tag:
            return
        if tag in {"script", "style", "template", "head"}:
            self.hidden_tag = tag
            return
        attrs = dict(attrs)
        if tag == "input" and attrs.get("name") == "formhash":
            self.formhash = attrs.get("value")
        if "vwmy" in (attrs.get("class") or "").split():
            self.identity_container = True
        if tag == "a" and self.identity_container:
            self.in_identity = True

    def handle_endtag(self, tag):
        if self.hidden_tag:
            if tag == self.hidden_tag:
                self.hidden_tag = None
            return
        if tag == "a":
            self.in_identity = False
            self.identity_container = False
        elif tag == "strong":
            self.identity_container = False

    def handle_data(self, data):
        if not self.hidden_tag:
            self.text.append(data)
            if self.in_identity:
                self.identity.append(data)

    def result(self, *, submitted):
        text = re.sub(r"\s+", "", "".join(self.text))
        denied = any(marker in text for marker in DENIED)
        if submitted and ("登录后" in text or "本次未签到" in text):
            denied = True
        if denied or re.search(r"(请|尚|仍|并)?未(?:能)?签到成功", text):
            return "failed"
        if any(marker in text for marker in ALREADY):
            return "already"
        if submitted and ("签到成功" in text or text.strip("。，！!") == "已经签到"):
            return "already" if text.strip("。，！!") == "已经签到" else "success"
        return "unconfirmed"


def forum_request(site, cookie, data=None, charset="utf-8"):
    page = site.origin + PAGE_PATH
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "*/*", "Cookie": cookie, "Referer": page}
    if site.name == OLD:
        headers.update({
            "User-Agent": OLD_USER_AGENT, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9", "Cache-Control": "no-cache",
            "Pragma": "no-cache", "Host": urlsplit(site.origin).netloc,
        })
    url = page
    if data is not None:
        url = site.origin + SIGN_PATH
        headers.update({"Content-Type": "application/x-www-form-urlencoded", "Origin": site.origin})
        data = urlencode(data, encoding=charset).encode("ascii")
    raw, encoding = request_text(
        url, headers=headers, timeout=site.timeout, data=data, charset=charset,
        redirects=site.name == NEW and data is None,
    )
    return ForumPage(raw), encoding


def signin_text(site):
    text, _ = random_text([site.fallback], timeout=min(site.timeout, 8.0))
    return text


def preflight(site, cookie):
    for attempt in range(site.read_attempts):
        try:
            page, encoding = forum_request(site, cookie)
            outcome = page.result(submitted=False)
            if outcome == "already":
                return page, encoding, outcome
            if outcome == "failed":
                raise ConfigError("页面要求重新登录或明确拒绝签到")
            pattern = r"[A-Za-z0-9_-]{1,256}" if site.name == OLD else r"[A-Za-z0-9]+"
            if not re.fullmatch(pattern, (page.formhash or "").strip()):
                raise Unconfirmed("签到页面未提供有效表单参数")
            return page, encoding, outcome
        except (URLError, OSError, Unconfirmed):
            if attempt + 1 == site.read_attempts:
                raise
            time.sleep(min(2 ** attempt, 4))


def sign_account(site, cookie):
    content = signin_text(site) if site.name == OLD else None
    page, encoding, outcome = preflight(site, cookie)
    identity = normalized("".join(page.identity))
    if (
        site.name == NEW and identity and len(identity) <= 80
        and not re.search(r"1[3-9]\d{9}|@|=", identity) and identity not in cookie
    ):
        log(f"官方用户名 {identity}")
    if outcome == "already":
        return "already", "当前页面确认今日已签到"
    if content is None:
        content = signin_text(site)
    form = {
        "formhash": page.formhash.strip(), "signsubmit": "yes", "handlekey": "signin",
        "emotid": "11", "referer": site.origin + PAGE_PATH, "content": content,
    }
    form_encoding = "utf-8" if site.name == OLD else encoding
    try:
        response, _ = forum_request(site, cookie, form, form_encoding)
        outcome = response.result(submitted=True)
        if outcome == "success":
            return "success", "服务端确认签到成功"
        if outcome == "already":
            return "already", "服务端确认今日已签到"
        if outcome == "failed":
            return "failed", "服务端拒绝签到"
    except (UnicodeError, LookupError):
        return "failed", "签到文案无法用该站点的表单编码提交"
    except (URLError, OSError, Unconfirmed):
        pass
    # The POST may already have committed. Only read for confirmation, even on error.
    try:
        confirmation, _ = forum_request(site, cookie)
        if confirmation.result(submitted=False) == "already":
            return "already", "提交响应未确认，回读页面确认今日已签到"
    except (URLError, OSError, Unconfirmed):
        pass
    return "failed", "签到提交结果未确认，已停止重复提交"


def notify(env, dry, body):
    switch = env.get("QINGLONG_NOTIFY", "auto").strip().lower()
    aliases = tuple(alias.lower() for alias in NOTIFY_ALIASES)
    selectors = re.split(r"[,;\s]+", env.get("QINGLONG_NOTIFY_SCRIPTS", "").strip().lower())
    selected = any(fnmatch.fnmatchcase(alias, selector) for selector in selectors for alias in aliases)
    if switch not in ON and (switch not in {"", "auto"} or not selected):
        return "skipped"
    if dry:
        return "preview"
    safe_env = {
        key: value for key, value in env.items()
        if key not in {"cycd_cookie", "CYCD_COOKIE", "CYCDX_COOKIE", "PYTHONINSPECT", "PYTHONPATH"}
    }
    try:
        result = subprocess.run(
            [sys.executable, "-c", NOTIFY_PROGRAM, TITLE], env=safe_env, input=body, text=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, timeout=20,
            cwd=Path(__file__).resolve().parent,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "failed"
    return {0: "sent", 3: "unavailable"}.get(result.returncode, "failed")


def main(argv=None, env=None):
    env = os.environ if env is None else env
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument("--site", metavar="{2cycd,2cycdx}", help="只执行明确指定的站点")
    args = parser.parse_args(argv)
    selected = args.site if args.site is not None else env.get("CYCD_SITE", "").strip()
    dry = env.get("CYCD_DRY_RUN", "").strip().lower() in ON
    started = time.monotonic()
    log(f"========== {TITLE} ==========")
    log(f"🕐 开始时间 {datetime.now():%Y-%m-%d %H:%M:%S} · 运行模式 {'断网预演' if dry else '正式运行'}")
    success = already = skipped = failed = 0
    tasks = {step: dict.fromkeys(SUMMARY_LABELS, 0) for step in ACCOUNT_STEPS}
    account_results = []
    try:
        if selected and selected not in CREDENTIAL_FIELDS:
            raise ConfigError("站点只能设置为 2cycd 或 2cycdx")
        groups = configurations(env, selected)
    except ConfigError as exc:
        log(f"❌ 配置错误 · {exc}")
        groups = []
    account_count = sum(len(accounts) for _, accounts in groups)
    log(f"📋 账号总数 {account_count}")
    processed = 0
    for site, accounts in groups:
        _ql_human_log.account_plan(accounts)
        for index, cookie in enumerate(accounts, 1):
            processed += 1
            label = f"{site.name} 账号 {index}"
            account_started = time.monotonic()
            log(f"==== 账号 {processed}/{account_count} 开始 · {label} ====")
            log(f"{label} · 阶段 1/2 {ACCOUNT_STEPS[0]} · ✅ 站点与凭据归属已核验 · "
                f"耗时 {time.monotonic() - account_started:.2f} 秒")
            tasks[ACCOUNT_STEPS[0]]["success"] += 1
            phase_started = time.monotonic()
            log(f"{label} · 阶段 2/2 {ACCOUNT_STEPS[1]} · 开始")
            if dry:
                outcome, detail = "skipped", "预演通过，未请求网络"
            else:
                try:
                    outcome, detail = sign_account(site, cookie)
                except ConfigError as exc:
                    outcome, detail = "failed", str(exc)
                except (URLError, OSError, Unconfirmed):
                    outcome, detail = "failed", "网络或签到页面异常"
            success += outcome == "success"
            already += outcome == "already"
            skipped += outcome == "skipped"
            failed += outcome == "failed"
            state = "already_complete" if outcome == "already" else outcome
            tasks[ACCOUNT_STEPS[1]][state] += 1
            elapsed = time.monotonic() - account_started
            log(f"{label} · 阶段 2/2 {ACCOUNT_STEPS[1]} · {SUMMARY_LABELS[state]} · {detail} · "
                f"耗时 {time.monotonic() - phase_started:.2f} 秒")
            account_results.append({"index": processed, "site": site.name, "status": state, "elapsedSeconds": round(elapsed, 3)})
            log(f"📊 {label} · 签到统计 · {SUMMARY_LABELS[state]}")
            log(f"==== 账号 {processed} 结束 · 耗时 {elapsed:.2f} 秒 ====")
            log(f"📊 账号进度 {processed}/{account_count} ({100 * processed / account_count:.1f}%)")

    total = success + already + skipped + failed
    status = "configuration-error" if not groups else (
        "partial-failure" if failed and failed < total else "failure" if failed else "dry-run" if dry else "success"
    )
    code = 2 if not groups else int(failed > 0)
    totals = (success, already, skipped, failed)
    body_lines = [f"📋 共 {total} 个账号 · 状态 {status}",
                  *(f"{label} {count}" for label, count in zip(SUMMARY_LABELS.values(), totals)),
                  *(step + " · " + "，".join(f"{SUMMARY_LABELS[state]} {count}" for state, count in counts.items())
                    for step, counts in tasks.items()),
                  *(f"账号 {row['index']} · {row['site']} · {SUMMARY_LABELS[row['status']]} · 耗时 {row['elapsedSeconds']:.2f} 秒"
                    for row in account_results)]
    body = "\n".join(body_lines)
    footer, _ = random_text(dry_run=dry or not groups, timeout=3.0)
    delivery = notify(env, dry, f"{body}\n{footer}")
    log("========== 签到统计汇总 ==========")
    for line in body_lines:
        log(line)
    log(f"完成时间 {datetime.now():%Y-%m-%d %H:%M:%S} · 通知 {delivery} · 耗时 {time.monotonic() - started:.2f} 秒")
    summary = {
        "task": TITLE, "mode": "dry-run" if dry else "live", "status": status, "accounts": total,
        "success": success + already, "failed": failed,
        "tasks": {"total": total, "success": success, "alreadyComplete": already, "skipped": skipped, "failed": failed},
        "accountResults": account_results, "task_details": tasks, "notification": delivery, "exitCode": code,
    }
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(footer)
    return code


if __name__ == "__main__":
    sys.exit(main())
