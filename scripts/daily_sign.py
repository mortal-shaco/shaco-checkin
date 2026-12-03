#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 京东每日签到领京豆
# cron: 40 8 * * *
# 上游：tech-shrimp/GithubActionSample，daily_sign.py
# 来源提交：4176ae42863fb06898226000d5419bd41766eb99
# SPDX-License-Identifier: MIT
# Copyright (c) 2024 TechShrimp技术爬爬虾
#
# MIT License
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
"""京东每日签到领取京豆。

JD_COOKIE：登录京东网页后，在浏览器开发者工具网络面板复制完整 Cookie
（需含 pt_key 与 pt_pin），每个非空行一个账号；勿公开、勿写入日志。
账号仅按换行分隔，不使用 & 或 @。
JD_BEAN_SIGN_DRY_RUN=1 完全断网预演，不访问京东接口、不发送外部通知。
定时对应上游 UTC 00:00（北京时间 08:00）。
QINGLONG_NOTIFY 未设置时按上架/脚本选择列表决定；1 强制开启，0 强制关闭。
通知失败不改变业务退出码。
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = '京东每日签到领京豆'
_QL_LOG_MODE_VARS = ('JD_BEAN_SIGN_DRY_RUN',)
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


import fnmatch
import importlib
import importlib.util
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

TITLE = "京东每日签到领京豆"
CATALOG_ID = "e0697a36d583ab53"
SIGN_URL = "https://api.m.jd.com/client.action"
SIGN_BODY = (
    '{"fp":"-1","shshshfp":"-1","shshshfpa":"-1","referUrl":"-1",'
    '"userAgent":"-1","jda":"-1","rnVersion":"3.9"}'
)
# 与上游样例保持一致的客户端占位字段；不来自账号凭据。
CLIENT_QUERY = {
    "functionId": "signBeanAct",
    "appid": "ld",
    "client": "apple",
    "clientVersion": "10.0.4",
    "networkType": "wifi",
    "osVersion": "14.8.1",
    "uuid": "3acd1f6361f86fc0a1bc23971b2e7bbe6197afb6",
    "openudid": "3acd1f6361f86fc0a1bc23971b2e7bbe6197afb6",
}
USER_AGENT = "okhttp/3.12.1;jdmall;android;version/10.3.4;build/92451;"
HTTP_TIMEOUT = 20
MAX_RESPONSE_BYTES = 1048576
ON = {"1", "true", "yes", "on"}
OFF = {"0", "false", "no", "off"}
TZ_CN = timezone(timedelta(hours=8))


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
    """仅携带已脱敏的固定说明。"""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise TaskError("接口重定向已拒绝，防止凭据发送到其他地址")


def now_cn():
    return datetime.now(TZ_CN)


def stamp():
    return now_cn().strftime("%H:%M:%S")


def log(message):
    _ql_log_print("[%s] %s" % (stamp(), message), flush=True)


def env_on(name, default="0"):
    return os.getenv(name, default).strip().lower() in ON


def dry_run_enabled():
    return env_on("JD_BEAN_SIGN_DRY_RUN")


def parse_accounts():
    raw = os.getenv("JD_COOKIE", "")
    return [line.strip() for line in raw.splitlines() if line.strip()]


def cookie_secrets(cookie):
    secrets = [cookie]
    for part in cookie.split(";"):
        part = part.strip()
        if "=" not in part:
            continue
        value = part.split("=", 1)[1].strip()
        if value:
            secrets.append(value)
    return secrets


def clean_public(value, secrets=(), limit=160):
    text = re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", str(value)).strip()
    for secret in sorted({s for s in secrets if s}, key=len, reverse=True):
        text = text.replace(secret, "[已隐藏]")
    text = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", text)
    return text[:limit]


def identity_from_payload(payload, secrets):
    sources = []
    if isinstance(payload, dict):
        sources.append(payload)
        data = payload.get("data")
        if isinstance(data, dict):
            sources.append(data)
            for key in ("userInfo", "user", "customerInfo"):
                nested = data.get(key)
                if isinstance(nested, dict):
                    sources.append(nested)
    for source in sources:
        for field in ("nickname", "nickName", "username", "userName", "displayName", "uid", "pin"):
            value = source.get(field)
            if isinstance(value, (str, int)) and not isinstance(value, bool):
                text = str(value).strip()
                if not text:
                    continue
                if any(secret and secret in text for secret in secrets):
                    continue
                if re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", text):
                    continue
                return clean_public(text, secrets, limit=80)
    return None


def parse_json_payload(raw_text):
    text = raw_text.strip()
    if not text:
        raise TaskError("接口响应为空")
    # 兼容上游 URL 曾带 jsonp 参数时的包装响应。
    if text[0] not in "{[":
        match = re.match(r"^[^(]+\((.*)\)\s*;?\s*$", text, re.S)
        if not match:
            raise TaskError("接口响应不是可解析 JSON")
        text = match.group(1)
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise TaskError("接口响应 JSON 解析失败") from exc
    if not isinstance(payload, dict):
        raise TaskError("接口响应结构无效")
    return payload


def sign_bean(cookie):
    query = dict(CLIENT_QUERY)
    query["body"] = SIGN_BODY
    url = SIGN_URL + "?" + urllib.parse.urlencode(query)
    headers = {
        "Connection": "keep-alive",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "Cache-Control": "no-cache",
        "User-Agent": USER_AGENT,
        "Accept": "application/json, text/plain, */*",
        "Accept-Encoding": "gzip, deflate",
        "Cookie": cookie,
    }
    request = urllib.request.Request(url, data=b"", headers=headers, method="POST")
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=HTTP_TIMEOUT) as response:
            if response.status != 200:
                raise TaskError("HTTP %s，签到未确认" % response.status)
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except TaskError:
        raise
    except urllib.error.HTTPError as exc:
        raise TaskError("HTTP %s，签到未确认" % exc.code) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise TaskError("网络连接失败或超时") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise TaskError("响应超过大小限制")
    try:
        text = raw.decode("utf-8")
    except UnicodeError as exc:
        raise TaskError("响应编码异常") from exc
    payload = parse_json_payload(text)
    secrets = cookie_secrets(cookie)
    who = identity_from_payload(payload, secrets)
    code = payload.get("code", payload.get("errorCode"))
    code_text = "" if code is None else str(code).strip()
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    status = data.get("status")
    bean_count = data.get("beanCount")
    if code_text in {"3", "1001"}:
        return False, "failure", "凭据失效或未登录", who
    if code_text not in {"0", "200", ""}:
        return False, "failure", "业务码未确认成功", who
    if status == 1 or status == "1":
        detail = "签到成功"
        if bean_count is not None and str(bean_count).strip() != "":
            detail += "，获得京豆 %s" % clean_public(bean_count, secrets, limit=32)
        return True, "success", detail, who
    if status == 2 or status == "2":
        return True, "already", "今日已签到", who
    # 部分返回仅有成功文案而无 status。
    message = payload.get("errorMessage") or payload.get("message") or data.get("msg")
    if isinstance(message, str):
        lowered = message.lower()
        if "已签" in message or "已经签" in message:
            return True, "already", "今日已签到", who
        if "login" in lowered or "登录" in message or "未登录" in message:
            return False, "failure", "凭据失效或未登录", who
    return False, "failure", "接口未明确确认签到成功", who


def script_identities():
    script = Path(__file__).resolve()
    names = [
        CATALOG_ID,
        script.name,
        script.stem,
        "candidate.py",
        "output/candidate.py",
        "daily_sign.py",
        "scripts/daily_sign.py",
        "jd_bean_sign.py",
        "scripts/jd_bean_sign.py",
    ]
    return tuple(dict.fromkeys(item.lower() for item in names if item))


def notify_enabled():
    if "QINGLONG_NOTIFY" in os.environ:
        switch = os.environ.get("QINGLONG_NOTIFY", "").strip().lower()
        if switch in OFF:
            return False
        if switch in ON:
            return True
        # auto / 其他值：继续看选择列表
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        # 候选默认未上架：未显式开启时不推送外部渠道。
        if "QINGLONG_NOTIFY" not in os.environ:
            return False
        switch = os.environ.get("QINGLONG_NOTIFY", "").strip().lower()
        return switch not in OFF and switch not in {"", "auto"}
    selectors = [item.lower() for item in re.split(r"[,;\s]+", selection.strip()) if item]
    if not selectors:
        return False
    if "*" in selectors:
        return True
    identities = script_identities()
    return any(
        fnmatch.fnmatchcase(identity, selector)
        for selector in selectors
        for identity in identities
    )


def send_notify(body, dry_run):
    if not notify_enabled():
        log("阶段 3 通知 ⏭️ 未启用或未列入通知清单")
        return "disabled"
    if dry_run:
        log("阶段 3 通知 ⏭️ 断网预演：通知摘要已生成，跳过外部发送")
        print(body, flush=True)
        return "dry-run"
    candidates = []
    directory = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if directory:
        candidates.append(Path(directory) / "notify.py")
    candidates.extend(
        [
            Path("/ql/data/scripts/notify.py"),
            Path("/ql/scripts/notify.py"),
        ]
    )
    # 优先可导入的 notify 模块，再尝试青龙路径。
    try:
        module = importlib.import_module("notify")
        sender = getattr(module, "send", None)
        if callable(sender):
            sender(TITLE, body)
            log("阶段 3 通知 ✅ 通知助手调用完成")
            return "sent"
    except Exception:
        pass
    for path in candidates:
        try:
            if not path.is_file():
                continue
            spec = importlib.util.spec_from_file_location("qinglong_notify_adapter", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if not callable(sender):
                continue
            sender(TITLE, body)
            log("阶段 3 通知 ✅ 通知助手调用完成")
            return "sent"
        except Exception:
            continue
    log("阶段 3 通知 ⚠️ 青龙 notify.py 不可用或发送失败，保留业务退出码")
    return "unavailable"


def main():
    started = time.monotonic()
    start_at = now_cn().isoformat(timespec="seconds")
    dry = dry_run_enabled()
    accounts = parse_accounts()
    print("══════════ %s ══════════" % TITLE)
    log(
        "🚀 开始时间 %s；模式 %s；账号数 %d"
        % (start_at, "断网预演" if dry else "正式运行", len(accounts))
    )
    results = []
    if not accounts:
        log("阶段 1 配置 ❌ 未配置必填 JD_COOKIE；每个非空行一个账号 Cookie")

    _ql_human_log.account_plan(accounts)
    for index, cookie in enumerate(accounts, 1):
        account_started = time.monotonic()
        log("账号 %d 阶段 1 凭据已读取（隐藏）" % index)
        who = None
        if dry:
            log("账号 %d 阶段 2 ⏭️ 跳过 HTTP 请求与签到副作用" % index)
            ok, status, message = True, "skipped", "DRY_RUN_OK：配置预演通过，未验证真实签到"
        else:
            request_started = time.monotonic()
            try:
                ok, status, message, who = sign_bean(cookie)
            except TaskError as exc:
                ok, status, message, who = False, "failure", str(exc), None
            except Exception:
                ok, status, message, who = False, "failure", "请求或解析异常；未确认签到成功", None
            icon = "✅" if ok else "❌"
            if status == "already":
                icon = "☑️"
            log(
                "账号 %d 阶段 2 %s %s；耗时 %.2fs"
                % (index, icon, message, time.monotonic() - request_started)
            )
        if who:
            log("账号 %d 身份 %s" % (index, who))
        if dry:
            log("账号 %d 预演 %s" % (index, message))
        counts = {
            "success": int(status == "success"),
            "already": int(status == "already"),
            "skipped": int(status == "skipped"),
            "failure": int(not ok),
        }
        elapsed = time.monotonic() - account_started
        log(
            "账号 %d 统计 总任务 1；成功 %d；已完成 %d；跳过 %d；失败 %d；耗时 %.2fs"
            % (index, counts["success"], counts["already"], counts["skipped"], counts["failure"], elapsed)
        )
        results.append(
            {
                "account": index,
                "ok": ok,
                "status": status,
                "identity": who,
                "tasks": counts,
                "elapsedSeconds": round(elapsed, 3),
            }
        )

    passed = sum(1 for item in results if item["ok"])
    failed = len(results) - passed
    exit_code = 0 if accounts and failed == 0 else 1
    if not accounts:
        final_status = "configuration-error"
    elif dry:
        final_status = "dry-run"
    elif failed == 0:
        final_status = "success"
    elif passed:
        final_status = "partial-failure"
    else:
        final_status = "failure"
    totals = {
        key: sum(item["tasks"][key] for item in results)
        for key in ("success", "already", "skipped", "failure")
    }
    body = (
        "状态：%s；账号总数：%d；成功数：%d；失败数：%d。"
        "子任务：成功 %d，已完成 %d，跳过 %d，失败 %d。"
        % (
            final_status,
            len(accounts),
            passed,
            failed,
            totals["success"],
            totals["already"],
            totals["skipped"],
            totals["failure"],
        )
    )
    if not accounts:
        body += " 配置错误：缺少 JD_COOKIE。"
    if dry:
        body += " 断网预演，未进行真实签到。"
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    notification = send_notify((body + "\n" + _ql_run_footer), dry)
    _ql_log_print("────────────────────────────────")
    log("最终统计 %s；总耗时 %.2fs" % (body, time.monotonic() - started))
    finish_at = now_cn().isoformat(timespec="seconds")
    log(
        "任务结束 完成时间 %s；通知状态 %s；最终状态 %s；退出码 %d"
        % (finish_at, notification, final_status, exit_code)
    )
    summary = {
        "task": TITLE,
        "catalogId": CATALOG_ID,
        "mode": "dry-run" if dry else "live",
        "status": final_status,
        "accounts": len(accounts),
        "success": passed,
        "failure": failed,
        "tasks": totals,
        "results": results,
        "notification": notification,
        "elapsedSeconds": round(time.monotonic() - started, 3),
        "exitCode": exit_code,
        "startedAt": start_at,
        "finishedAt": finish_at,
    }
    _ql_log_print(
        "TASK_SUMMARY="
        + json.dumps(summary, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
