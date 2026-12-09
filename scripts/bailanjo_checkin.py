#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: Bailanjo 自动签到
# cron: 31 2 * * *
"""Bailanjo 自动签到维护版。

上游来源：https://github.com/LinVireo/bailanjo-auto-check-in
上游文件：bailanjo_checkin.py、ql_bailanjo.sh
许可证：MIT（保留上游项目归属与许可声明）

本文件不使用 Playwright、Chromium 或安装脚本。它通过 HTTPS 获取页面、保留
Cookie 和隐藏表单字段，并提交账号查询与签到表单。若站点改为仅能由 JavaScript
执行且页面不再暴露表单、链接或 fetch 端点，本脚本会明确失败，不会把未知响应
误报为签到成功。

账号配置：
  BAILANJO_ACCOUNTS（必填）：每个非空行一个账号，格式为“账号|密码”。只在第一
  个竖线处分割，因此密码中后续的竖线会被保留。不要用 & 或 @ 分隔账号。

兼容配置：
  BAILANJO_ACCOUNT 与 BAILANJO_PASSWORD 可继续提供单账号；命令行
  --account/--password 也保留。新配置应优先使用 BAILANJO_ACCOUNTS。

离线预演：
  BAILANJO_DRY_RUN=1。预演不会访问业务站点、推送服务或青龙通知脚本。
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = 'Bailanjo 自动签到'
_QL_LOG_MODE_VARS = ('BAILANJO_DRY_RUN',)
_QL_LOG_SCHEMA = (('taskStatistics',), ('',), ('accounts',))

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


import argparse
import fnmatch
import http.cookiejar
import importlib.util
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
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


TASK_NAME = "Bailanjo 自动签到"
CATALOG_ID = "e052c233e8ebcd95"
ACCOUNT_HOST = "bailanjo.top"
USER_URL = f"https://{ACCOUNT_HOST}/user"
DEFAULT_TIMEOUT = 15.0
MAX_RESPONSE_BYTES = 512 * 1024
DRY_RUN_ENV = "BAILANJO_DRY_RUN"
ACCOUNT_ENV = "BAILANJO_ACCOUNTS"
BEIJING = timezone(timedelta(hours=8))

TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
FAILURE_WORDS = (
    "账号或密码错误",
    "密码错误",
    "账号不存在",
    "登录失败",
    "查询失败",
    "签到失败",
    "操作失败",
)
SIGN_SUCCESS_WORDS = ("签到成功", "余额增加", "签到完成")
SIGN_ALREADY_WORDS = ("已签到", "已经签到", "重复签到", "今日签过")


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


def now_text() -> str:
    return datetime.now(BEIJING).strftime("%Y-%m-%d %H:%M:%S")


def clock_text() -> str:
    return datetime.now(BEIJING).strftime("%H:%M:%S")


def elapsed_text(started: float) -> str:
    return f"{time.monotonic() - started:.2f}s"


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    lowered = value.strip().lower()
    if lowered in TRUE_VALUES:
        return True
    if lowered in FALSE_VALUES:
        return False
    return default


def safe_timeout() -> float:
    raw = os.getenv("BAILANJO_TIMEOUT", "").strip()
    if not raw:
        return DEFAULT_TIMEOUT
    try:
        return min(60.0, max(3.0, float(raw)))
    except ValueError:
        return DEFAULT_TIMEOUT


def compact_text(value: Any, limit: int = 240) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:limit]


def redact_text(value: Any, secrets: Sequence[str] = ()) -> str:
    text = compact_text(value)
    for secret in secrets:
        if secret:
            text = text.replace(secret, "[凭据已隐藏]")
    text = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", text)
    text = re.sub(
        r"(?i)\b(cookie|token|session|authorization|device[_ -]?id)\s*[:=]\s*[^\s,，;；]+",
        lambda match: f"{match.group(1)}=[凭据已隐藏]",
        text,
    )
    return text


def safe_error(exc: BaseException) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    if isinstance(exc, urllib.error.URLError):
        reason = getattr(exc, "reason", None)
        return f"网络错误（{type(reason).__name__ if reason else '连接失败'}）"
    if isinstance(exc, TimeoutError):
        return "请求超时"
    return compact_text(type(exc).__name__, 80)


def strip_html(source: str) -> str:
    source = re.sub(r"(?is)<script\b.*?</script>", " ", source)
    source = re.sub(r"(?is)<style\b.*?</style>", " ", source)
    return compact_text(unescape(re.sub(r"(?s)<[^>]+>", " ", source)), 20000)


def first_mapping_value(data: Any, keys: Iterable[str]) -> str:
    if isinstance(data, dict):
        for key in keys:
            value = data.get(key)
            if isinstance(value, (str, int, float)) and str(value).strip():
                return compact_text(value)
        for value in data.values():
            found = first_mapping_value(value, keys)
            if found:
                return found
    elif isinstance(data, list):
        for value in data:
            found = first_mapping_value(value, keys)
            if found:
                return found
    return ""


@dataclass(frozen=True)
class Account:
    username: str
    password: str


@dataclass
class FormControl:
    name: str
    value: str = ""
    kind: str = "text"
    placeholder: str = ""


@dataclass
class FormInfo:
    action: str
    method: str
    controls: List[FormControl] = field(default_factory=list)
    labels: List[str] = field(default_factory=list)

    @property
    def description(self) -> str:
        return " ".join(self.labels + [item.placeholder for item in self.controls])


@dataclass
class LinkInfo:
    href: str
    text: str


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.forms: List[FormInfo] = []
        self.links: List[LinkInfo] = []
        self.loose_controls: List[FormControl] = []
        self._form: Optional[FormInfo] = None
        self._button_text: Optional[List[str]] = None
        self._link_href: Optional[str] = None
        self._link_text: List[str] = []

    def handle_starttag(self, tag: str, attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        values = {key.lower(): value or "" for key, value in attrs}
        tag = tag.lower()
        if tag == "form":
            self._form = FormInfo(values.get("action", ""), values.get("method", "get").lower())
            self.forms.append(self._form)
        elif tag == "input":
            control = FormControl(
                name=values.get("name", ""),
                value=values.get("value", ""),
                kind=values.get("type", "text").lower(),
                placeholder=values.get("placeholder", ""),
            )
            if self._form is not None:
                self._form.controls.append(control)
            else:
                self.loose_controls.append(control)
        elif tag == "button":
            self._button_text = []
            if self._form is not None and values.get("value"):
                self._form.labels.append(values["value"])
        elif tag == "a":
            self._link_href = values.get("href", "")
            self._link_text = []

    def handle_data(self, data: str) -> None:
        if self._button_text is not None:
            self._button_text.append(data)
        if self._link_href is not None:
            self._link_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "button" and self._button_text is not None:
            label = compact_text(" ".join(self._button_text), 100)
            if label and self._form is not None:
                self._form.labels.append(label)
            self._button_text = None
        elif tag == "a" and self._link_href is not None:
            self.links.append(LinkInfo(self._link_href, compact_text(" ".join(self._link_text), 100)))
            self._link_href = None
            self._link_text = []
        elif tag == "form":
            self._form = None


@dataclass
class HttpResult:
    status: int
    url: str
    body: str
    content_type: str


def bailanjo_account_url_allowed(url: str) -> bool:
    if any(ord(char) <= 32 or ord(char) == 127 for char in url):
        return False
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return False
    return parts.scheme == "https" and parts.netloc.lower() in {
        ACCOUNT_HOST, f"{ACCOUNT_HOST}:443",
    }


class BailanjoAccountRedirect(urllib.request.HTTPRedirectHandler):
    def http_error_302(self, req, fp, code, msg, headers):
        # urllib can reject malformed Location values before calling redirect_request.
        location = headers.get("location", headers.get("uri"))
        if location is not None:
            try:
                target = (
                    urllib.parse.urljoin(req.full_url, location)
                    if location and not any(ord(char) <= 32 or ord(char) == 127 for char in location)
                    else ""
                )
            except ValueError:
                target = ""
            if not bailanjo_account_url_allowed(target):
                fp.close()
                raise RuntimeError("拒绝跳转到非 Bailanjo 官方 HTTPS 地址")
        return super().http_error_302(req, fp, code, msg, headers)

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not bailanjo_account_url_allowed(newurl):
            fp.close()
            raise RuntimeError("拒绝跳转到非 Bailanjo 官方 HTTPS 地址")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class HttpClient:
    def __init__(self, timeout: float, *, account_only: bool = False) -> None:
        self.timeout = timeout
        self.account_only = account_only
        handlers = [urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())]
        if account_only:
            handlers.append(BailanjoAccountRedirect())
        self.opener = urllib.request.build_opener(*handlers)

    def request(
        self,
        url: str,
        method: str = "GET",
        fields: Optional[Dict[str, str]] = None,
        json_body: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        max_bytes: int = MAX_RESPONSE_BYTES,
    ) -> HttpResult:
        if self.account_only and not bailanjo_account_url_allowed(url):
            raise RuntimeError("Bailanjo 账号请求仅允许访问官方 HTTPS 地址")
        if urllib.parse.urlsplit(url).scheme.lower() != "https":
            raise RuntimeError("拒绝非 HTTPS 请求")
        request_headers = {
            "User-Agent": "Mozilla/5.0 (Qinglong Bailanjo Maintained Script)",
            "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
        }
        request_headers.update(headers or {})
        payload: Optional[bytes] = None
        method = method.upper()
        if json_body is not None:
            payload = json.dumps(json_body, ensure_ascii=False).encode("utf-8")
            request_headers["Content-Type"] = "application/json"
        elif fields is not None:
            encoded = urllib.parse.urlencode(fields).encode("utf-8")
            if method == "GET":
                separator = "&" if urllib.parse.urlsplit(url).query else "?"
                url = url + separator + encoded.decode("ascii")
            else:
                payload = encoded
                request_headers["Content-Type"] = "application/x-www-form-urlencoded"
        request = urllib.request.Request(url, data=payload, headers=request_headers, method=method)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                final_url = response.geturl()
                if urllib.parse.urlsplit(final_url).scheme.lower() != "https":
                    raise RuntimeError("服务器重定向到非 HTTPS 地址")
                raw = response.read(max_bytes + 1)
                if len(raw) > max_bytes:
                    raise RuntimeError("响应内容超过安全上限")
                charset = response.headers.get_content_charset() or "utf-8"
                body = raw.decode(charset, errors="replace")
                return HttpResult(
                    status=int(getattr(response, "status", 200)),
                    url=final_url,
                    body=body,
                    content_type=response.headers.get("Content-Type", ""),
                )
        except urllib.error.HTTPError:
            raise


def parse_page(source: str) -> PageParser:
    parser = PageParser()
    parser.feed(source)
    parser.close()
    return parser


def choose_control(controls: Sequence[FormControl], password: bool) -> Optional[FormControl]:
    if password:
        for item in controls:
            marker = f"{item.name} {item.placeholder}".lower()
            if item.kind == "password" or any(word in marker for word in ("password", "passwd", "pwd", "密码")):
                return item
        return None
    for item in controls:
        marker = f"{item.name} {item.placeholder}".lower()
        if item.kind in {"text", "email", "tel"} and any(
            word in marker for word in ("account", "username", "user", "email", "账号", "用户")
        ):
            return item
    for item in controls:
        if item.kind in {"text", "email", "tel"}:
            return item
    return None


def form_payload(form: FormInfo) -> Dict[str, str]:
    payload: Dict[str, str] = {}
    for item in form.controls:
        if item.name and item.kind not in {"submit", "button", "reset", "file"}:
            payload[item.name] = item.value
    return payload


def find_query_form(page: PageParser, base_url: str) -> Tuple[FormInfo, FormControl, FormControl]:
    candidates = list(page.forms)
    if page.loose_controls:
        candidates.append(FormInfo(base_url, "post", page.loose_controls, ["查询"]))
    ranked: List[Tuple[int, FormInfo, FormControl, FormControl]] = []
    for form in candidates:
        password = choose_control(form.controls, password=True)
        account = choose_control(form.controls, password=False)
        if not account or not password or not account.name or not password.name:
            continue
        desc = form.description.lower()
        score = 10 + (4 if "查询" in desc else 0) + (2 if "登录" in desc else 0)
        ranked.append((score, form, account, password))
    if not ranked:
        raise RuntimeError("页面未暴露可提交的账号密码表单")
    _, form, account, password = max(ranked, key=lambda item: item[0])
    return form, account, password


def submit_form(
    client: HttpClient,
    base_url: str,
    form: FormInfo,
    updates: Dict[str, str],
    require_post: bool = False,
) -> HttpResult:
    payload = form_payload(form)
    payload.update(updates)
    target = urllib.parse.urljoin(base_url, form.action or base_url)
    method = form.method.upper()
    if method not in {"GET", "POST"}:
        raise RuntimeError(f"不支持的表单方法 {method}")
    if require_post and method != "POST":
        raise RuntimeError("账号密码表单不是 POST，已拒绝把凭据放入 URL")
    return client.request(target, method=method, fields=payload, headers={"Referer": base_url})


def response_json(result: HttpResult) -> Any:
    body = result.body.lstrip()
    if "json" not in result.content_type.lower() and not body.startswith(("{", "[")):
        return None
    try:
        return json.loads(result.body)
    except (TypeError, ValueError):
        return None


def response_message(result: HttpResult) -> str:
    data = response_json(result)
    if data is not None:
        message = first_mapping_value(data, ("message", "msg", "detail", "notice", "toast"))
        if message:
            return message
    alert = re.search(r"(?is)alert\s*\(\s*['\"](.{1,240}?)['\"]\s*\)", result.body)
    if alert:
        return compact_text(unescape(alert.group(1)))
    return strip_html(result.body)


def extract_user_info(result: HttpResult) -> Dict[str, str]:
    data = response_json(result)
    text = strip_html(result.body)
    info = {"uid": "", "balance": "", "diamonds": ""}
    if data is not None:
        info["uid"] = first_mapping_value(data, ("uid", "userId", "user_id", "publicUid"))
        info["balance"] = first_mapping_value(data, ("balance", "money", "amount"))
        info["diamonds"] = first_mapping_value(data, ("diamonds", "diamond", "diamondCount"))
    patterns = {
        "uid": r"(?i)\bUID\s*[:：]\s*([^\s<,，;；]{1,80})",
        "balance": r"余额\s*[:：]\s*([0-9]+(?:\.[0-9]+)?)",
        "diamonds": r"(?:累计获得的)?钻石(?:数量)?\s*[:：]\s*([0-9]+(?:\.[0-9]+)?)",
    }
    for key, pattern in patterns.items():
        if not info[key]:
            match = re.search(pattern, text)
            if match:
                info[key] = compact_text(match.group(1), 80)
    return info


def parse_added_amount(message: str) -> str:
    match = re.search(r"余额(?:增加|加)[^\d]*([0-9]+(?:\.[0-9]+)?)元", message or "")
    return match.group(1) if match else ""


def query_is_verified(result: HttpResult, info: Dict[str, str]) -> bool:
    message = response_message(result)
    if any(word in message for word in FAILURE_WORDS):
        return False
    if any(info.values()):
        return True
    data = response_json(result)
    if isinstance(data, dict):
        code = data.get("code", data.get("status"))
        return code in (0, 200, "0", "200", True, "success")
    return False


def discover_sign_action(result: HttpResult) -> Tuple[str, str, Optional[FormInfo]]:
    page = parse_page(result.body)
    for form in page.forms:
        if "签到" in form.description:
            return "form", result.url, form
    for link in page.links:
        if "签到" in link.text and link.href and not link.href.lower().startswith("javascript:"):
            return "get", urllib.parse.urljoin(result.url, link.href), None

    # 兼容页面通过简单 fetch('/path', {method: 'POST'}) 触发签到的情况；只接受
    # 页面自身公开、同源、HTTPS 的固定字符串端点，不执行或解释任意 JavaScript。
    for match in re.finditer(r"(?is)fetch\s*\(\s*['\"]([^'\"]+)['\"]\s*(?:,\s*\{(.{0,600}?)\})?\s*\)", result.body):
        before = result.body[max(0, match.start() - 400) : match.end() + 200]
        if "签到" not in before:
            continue
        url = urllib.parse.urljoin(result.url, match.group(1))
        if urllib.parse.urlsplit(url).netloc != urllib.parse.urlsplit(result.url).netloc:
            continue
        options = match.group(2) or ""
        method_match = re.search(r"(?i)method\s*:\s*['\"](GET|POST)['\"]", options)
        return (method_match.group(1).lower() if method_match else "get"), url, None
    raise RuntimeError("查询成功，但页面未暴露可验证的签到表单或端点")


def sign_is_verified(result: HttpResult) -> Tuple[bool, bool, str]:
    message = response_message(result)
    if any(word in message for word in FAILURE_WORDS):
        return False, False, compact_text(message)
    if any(word in message for word in SIGN_ALREADY_WORDS):
        return True, True, compact_text(message)
    if any(word in message for word in SIGN_SUCCESS_WORDS):
        return True, False, compact_text(message)
    data = response_json(result)
    if isinstance(data, dict):
        code = data.get("code", data.get("status"))
        explicit = first_mapping_value(data, ("signed", "checkin", "checkedIn", "success"))
        if code in (0, 200, "0", "200", True, "success") and str(explicit).lower() in TRUE_VALUES:
            return True, False, "接口明确返回签到成功"
    return False, False, "响应未包含可验证的签到成功状态"


def execute_account(account: Account, timeout: float) -> Dict[str, Any]:
    client = HttpClient(timeout, account_only=True)
    initial = client.request(USER_URL)
    if initial.status < 200 or initial.status >= 300:
        raise RuntimeError(f"用户页返回 HTTP {initial.status}")
    page = parse_page(initial.body)
    form, account_control, password_control = find_query_form(page, initial.url)
    queried = submit_form(
        client,
        initial.url,
        form,
        {account_control.name: account.username, password_control.name: account.password},
        require_post=True,
    )
    info_before = extract_user_info(queried)
    if not query_is_verified(queried, info_before):
        raise RuntimeError("账号查询响应未通过业务成功校验")
    action, target, sign_form = discover_sign_action(queried)
    if action == "form" and sign_form is not None:
        signed = submit_form(client, queried.url, sign_form, {})
    else:
        signed = client.request(target, method=action.upper(), headers={"Referer": queried.url})
    ok, already, message = sign_is_verified(signed)
    message = redact_text(message, (account.username, account.password))
    if not ok:
        raise RuntimeError(message)
    info_after = extract_user_info(signed)
    info = {key: info_after.get(key) or info_before.get(key) or "" for key in ("uid", "balance", "diamonds")}
    return {
        "ok": True,
        "already": already,
        "signed": not already,
        "message": message,
        "added": parse_added_amount(message),
        **info,
    }


def parse_accounts(args: argparse.Namespace) -> List[Account]:
    canonical = os.getenv(ACCOUNT_ENV, "")
    accounts: List[Account] = []
    errors: List[str] = []
    if canonical.strip():
        for number, raw_line in enumerate(canonical.splitlines(), start=1):
            if not raw_line.strip():
                continue
            if "|" not in raw_line:
                errors.append(f"第 {number} 个非空行缺少字段分隔符 |")
                continue
            username, password = raw_line.split("|", 1)
            if not username.strip() or not password:
                errors.append(f"第 {number} 个非空行的账号或密码为空")
                continue
            accounts.append(Account(username.strip(), password))
    else:
        username = args.account or os.getenv("BAILANJO_ACCOUNT", "")
        password = args.password or os.getenv("BAILANJO_PASSWORD", "")
        if username or password:
            if not username or not password:
                errors.append("兼容变量 BAILANJO_ACCOUNT 与 BAILANJO_PASSWORD 必须同时提供")
            else:
                accounts.append(Account(username, password))
    if errors:
        raise ValueError("；".join(errors))
    if not accounts:
        raise ValueError(f"未配置 {ACCOUNT_ENV}，每行应为 账号|密码")
    return accounts


def public_identity(result: Dict[str, Any], index: int) -> str:
    uid = compact_text(result.get("uid"), 80)
    return f"UID {uid}" if uid else f"账号 {index}"


def machine_account_record(index: int, result: Dict[str, Any]) -> Dict[str, Any]:
    # 延续上游逐账号 JSON 输出，但只保留非凭据字段。
    return {
        "index": index,
        "ok": bool(result.get("ok")),
        "message": redact_text(result.get("message")),
        "balance": compact_text(result.get("balance"), 80),
        "uid": compact_text(result.get("uid"), 80),
        "diamonds": compact_text(result.get("diamonds"), 80),
        "added": compact_text(result.get("added"), 80),
        "signed": bool(result.get("signed")),
        "already": bool(result.get("already")),
    }


def notification_selected() -> bool:
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in FALSE_VALUES:
        return False
    if switch not in TRUE_VALUES | {"auto", ""}:
        print(f"[{clock_text()}] ⚠️ QINGLONG_NOTIFY 值无法识别，按关闭处理")
        return False
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return True
    raw = os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "")
    if not raw.strip():
        return False
    selectors = [item for item in re.split(r"[,;\s]+", raw) if item]
    identities = (
        CATALOG_ID,
        "candidate.py",
        "bailanjo_checkin.py",
        "checkin/bailanjo_checkin.py",
    )
    return any(selector == "*" or any(fnmatch.fnmatch(identity, selector) for identity in identities) for selector in selectors)


def discover_notify_python() -> List[Path]:
    candidates: List[Path] = []
    custom = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if custom:
        candidates.append(Path(custom) / "notify.py")
    candidates.extend((Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")))
    return candidates


def send_qinglong_notification(title: str, body: str, dry_run: bool) -> str:
    if not notification_selected():
        return "已关闭"
    if dry_run:
        # no-network dry-run 的优先级高于所有通知配置。
        return "预演模式离线跳过"
    try:
        import notify  # type: ignore

        sender = getattr(notify, "send", None)
        if callable(sender):
            sender(title, body)
            return "notify.py 已调用"
    except (ImportError, AttributeError):
        pass
    except Exception as exc:
        return f"notify.py 失败（{safe_error(exc)}）"

    for path in discover_notify_python():
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("bailanjo_ql_notify", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                sender(title, body)
                return f"{path.name} 已调用"
        except Exception as exc:
            return f"notify.py 失败（{safe_error(exc)}）"

    js_candidates: List[Path] = []
    custom = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if custom:
        js_candidates.append(Path(custom) / "sendNotify.js")
    js_candidates.extend((Path("/ql/data/scripts/sendNotify.js"), Path("/ql/scripts/sendNotify.js")))
    node = shutil.which("node")
    if node:
        for path in js_candidates:
            if not path.is_file():
                continue
            try:
                completed = subprocess.run(
                    [node, str(path), title, body],
                    check=False,
                    timeout=30,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return "sendNotify.js 已调用" if completed.returncode == 0 else "sendNotify.js 调用失败"
            except Exception as exc:
                return f"sendNotify.js 失败（{safe_error(exc)}）"
    return "未发现青龙通知组件"


def push_response_ok(channel: str, result: HttpResult) -> bool:
    if channel == "Discord":
        return result.status in (200, 204)
    data = response_json(result)
    if channel == "Telegram":
        return isinstance(data, dict) and data.get("ok") is True
    if channel == "Server酱":
        return result.status == 200 and (not isinstance(data, dict) or data.get("code", 0) in (0, "0"))
    if channel == "PushPlus":
        return isinstance(data, dict) and data.get("code") in (200, "200")
    if channel == "Bark":
        return result.status == 200 and (not isinstance(data, dict) or data.get("code", 200) in (200, "200"))
    if channel == "飞书":
        return isinstance(data, dict) and data.get("code", data.get("StatusCode")) in (0, "0")
    if channel in {"钉钉", "企业微信"}:
        return isinstance(data, dict) and data.get("errcode") in (0, "0")
    return False


def send_legacy_pushes(title: str, body: str, timeout: float, dry_run: bool) -> Tuple[int, int]:
    if dry_run or not notification_selected():
        return 0, 0
    configs: List[Tuple[str, str, str, Optional[Dict[str, str]], Optional[Dict[str, Any]]]] = []
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "") or os.getenv("TG_BOT_TOKEN", "")
    tg_chat = os.getenv("TELEGRAM_CHAT_ID", "") or os.getenv("TG_USER_ID", "") or os.getenv("TG_CHAT_ID", "")
    if tg_token and tg_chat:
        configs.append(("Telegram", f"https://api.telegram.org/bot{tg_token}/sendMessage", "POST", {"chat_id": tg_chat, "text": body}, None))
    server_key = os.getenv("SERVERCHAN_SENDKEY", "")
    if server_key:
        configs.append(("Server酱", f"https://sctapi.ftqq.com/{server_key}.send", "POST", {"title": title, "desp": body}, None))
    pushplus = os.getenv("PUSHPLUS_TOKEN", "")
    if pushplus:
        configs.append(("PushPlus", "https://www.pushplus.plus/send", "POST", {"token": pushplus, "title": title, "content": body, "template": "markdown"}, None))
    bark = os.getenv("BARK_URL", "").rstrip("/")
    if bark:
        configs.append(("Bark", f"{bark}/{urllib.parse.quote(title, safe='')}/{urllib.parse.quote(body, safe='')}", "GET", None, None))
    webhook_payloads = (
        ("Discord", "DISCORD_WEBHOOK_URL", {"content": body}),
        ("飞书", "FEISHU_WEBHOOK_URL", {"msg_type": "text", "content": {"text": body}}),
        ("钉钉", "DINGTALK_WEBHOOK_URL", {"msgtype": "markdown", "markdown": {"title": title, "text": body}}),
        ("企业微信", "WECHAT_WORK_WEBHOOK_URL", {"msgtype": "markdown", "markdown": {"content": body}}),
    )
    for name, env_name, payload in webhook_payloads:
        url = os.getenv(env_name, "")
        if url:
            configs.append((name, url, "POST", None, payload))
    succeeded = 0
    for name, url, method, fields, payload in configs:
        try:
            client = HttpClient(timeout)
            result = client.request(url, method=method, fields=fields, json_body=payload, max_bytes=64 * 1024)
            ok = push_response_ok(name, result)
        except Exception:
            ok = False
        succeeded += int(ok)
        icon = "✅" if ok else "❌"
        print(f"[{clock_text()}] {icon} {name} 通知{'成功' if ok else '失败'}")
    return succeeded, len(configs)


def build_notification(results: Sequence[Dict[str, Any]], dry_run: bool) -> str:
    success = sum(1 for item in results if item.get("ok"))
    failed = len(results) - success
    already = sum(1 for item in results if item.get("already"))
    mode = "离线预演" if dry_run else "正式执行"
    details: List[str] = []
    for index, item in enumerate(results, start=1):
        identity = public_identity(item, index)
        state = "已签到" if item.get("already") else ("成功" if item.get("ok") else "失败")
        fields = [f"{identity}={state}"]
        if item.get("balance"):
            fields.append(f"余额 {compact_text(item['balance'], 80)}")
        if item.get("added"):
            fields.append(f"增加 {compact_text(item['added'], 80)} 元")
        details.append("、".join(fields))
    suffix = f"；明细：{'；'.join(details)}" if details else ""
    return f"模式：{mode}；账号总数：{len(results)}；成功：{success}；已签到：{already}；失败：{failed}{suffix}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Bailanjo 自动签到（纯 HTTP 维护版）")
    parser.add_argument("--account", default="", help="兼容单账号输入，推荐改用 BAILANJO_ACCOUNTS")
    parser.add_argument("--password", default="", help="兼容单账号密码输入，推荐改用 BAILANJO_ACCOUNTS")
    parser.add_argument("--headless", action="store_true", help="兼容旧参数；纯 HTTP 版本无需浏览器")
    parser.add_argument("--headed", action="store_true", help="兼容旧参数；纯 HTTP 版本无需浏览器")
    args = parser.parse_args()

    task_started = time.monotonic()
    started_at = now_text()
    dry_run = env_bool(DRY_RUN_ENV)
    timeout = safe_timeout()
    print("=" * 64)
    _ql_log_print(f"{TASK_NAME} | 维护版")
    _ql_log_print(f"开始时间：{started_at}")
    _ql_log_print(f"运行模式：{'离线预演' if dry_run else '正式执行'}")
    print("=" * 64)

    config_error = ""
    try:
        accounts = parse_accounts(args)
    except ValueError as exc:
        accounts = []
        config_error = compact_text(exc)
    _ql_log_print(f"账号数量：{len(accounts)}")

    results: List[Dict[str, Any]] = []
    tasks = dict.fromkeys(("total", "success", "already", "skipped", "failed", "dryRunPassed"), 0)
    if config_error:
        _ql_log_print(f"[{clock_text()}] ❌ 配置错误：{config_error}")
    else:
        _ql_human_log.account_plan(accounts)
        for index, account in enumerate(accounts, start=1):
            account_started = time.monotonic()
            stats = {"total": 2, "success": 0, "already": 0, "skipped": 0, "failed": 0}
            _ql_log_print(f"\n--- 账号 {index}/{len(accounts)} ---")
            stage = time.monotonic()
            _ql_log_print(f"[{clock_text()}] [1/2] 校验配置与建立会话")
            if dry_run:
                _ql_log_print(f"[{clock_text()}] ✅ 配置格式有效；离线预演不建立网络会话（耗时 {elapsed_text(stage)}）")
                stats["success"] += 1
                stage = time.monotonic()
                _ql_log_print(f"[{clock_text()}] [2/2] 模拟账号查询与签到")
                result = {
                    "ok": True,
                    "already": False,
                    "signed": False,
                    "message": "DRY_RUN_OK：已验证参数和执行路径，未发出网络请求",
                    "balance": "",
                    "uid": "",
                    "diamonds": "",
                    "added": "",
                }
                stats["skipped"] += 1
                _ql_log_print(f"[{clock_text()}] ⏭️ DRY_RUN_OK：业务请求与所有通知均已离线跳过（耗时 {elapsed_text(stage)}）")
            else:
                _ql_log_print(f"[{clock_text()}] ✅ 配置格式有效，准备访问 Bailanjo（耗时 {elapsed_text(stage)}）")
                stats["success"] += 1
                stage = time.monotonic()
                _ql_log_print(f"[{clock_text()}] [2/2] 查询账号并执行签到")
                try:
                    result = execute_account(account, timeout)
                    identity = public_identity(result, index)
                    state = "今日已经签到" if result.get("already") else "签到成功"
                    _ql_log_print(f"[{clock_text()}] {'☑️' if result.get('already') else '✅'} {identity}：{state}（耗时 {elapsed_text(stage)}）")
                    details = []
                    for label, key in (("余额", "balance"), ("累计钻石", "diamonds"), ("本次增加", "added")):
                        if result.get(key):
                            details.append(f"{label}={compact_text(result[key], 80)}")
                    if details:
                        _ql_log_print(f"[{clock_text()}] 结果明细：{'；'.join(details)}")
                    stats["already" if result.get("already") else "success"] += 1
                except Exception as exc:
                    result = {
                        "ok": False,
                        "already": False,
                        "signed": False,
                        "message": safe_error(exc) if not isinstance(exc, RuntimeError) else compact_text(exc),
                        "balance": "",
                        "uid": "",
                        "diamonds": "",
                        "added": "",
                    }
                    stats["failed"] += 1
                    _ql_log_print(f"[{clock_text()}] ❌ 账号 {index} 签到失败：{result['message']}（耗时 {elapsed_text(stage)}）")
            if dry_run:
                tasks["dryRunPassed"] += stats["success"]
                stats["success"] = 0
            for key, count in stats.items():
                tasks[key] += count
            results.append(result)
            print(json.dumps(machine_account_record(index, result), ensure_ascii=False, separators=(",", ":")))
            _ql_log_print(
                f"[{clock_text()}] 账号统计：总任务={stats['total']} 成功={stats['success']} "
                f"已完成={stats['already']} 跳过={stats['skipped']} 失败={stats['failed']} "
                f"耗时={elapsed_text(account_started)}"
            )

    succeeded = sum(1 for item in results if item.get("ok"))
    failed = len(results) - succeeded
    if config_error:
        failed = 1
    body = build_notification(results, dry_run) if not config_error else f"配置错误；账号总数：0；成功：0；失败：1；原因：{config_error}"
    _ql_run_footer, _ = random_text(dry_run=dry_run or bool(config_error), timeout=3.0)
    notification_body = body + "\n" + _ql_run_footer
    legacy_ok, legacy_total = send_legacy_pushes(TASK_NAME, notification_body, timeout, dry_run)
    notify_status = send_qinglong_notification(TASK_NAME, notification_body, dry_run)
    business_ok = not config_error and bool(results) and failed == 0
    final_status = "DRY_RUN" if dry_run and business_ok else ("SUCCESS" if business_ok else "FAILURE")
    exit_code = 0 if business_ok else (2 if config_error else 1)
    finished_at = now_text()

    print("\n" + "=" * 64)
    _ql_log_print(f"账号统计：总数={len(results)} 成功={0 if dry_run else succeeded} "
          f"失败={failed} 预演通过={succeeded if dry_run else 0}")
    _ql_log_print(f"子任务统计：总数={tasks['total']} 成功={tasks['success']} 已完成={tasks['already']} "
          f"跳过={tasks['skipped']} 失败={tasks['failed']} 预演通过={tasks['dryRunPassed']} "
          f"自定义通知={legacy_ok}/{legacy_total}")
    _ql_log_print(f"总耗时：{elapsed_text(task_started)}")
    _ql_log_print(f"完成时间：{finished_at}")
    _ql_log_print(f"通知状态：{notify_status}")
    _ql_log_print(f"最终状态：{final_status}")
    print("=" * 64)
    summary = {
        "task": "bailanjo_checkin",
        "status": final_status,
        "mode": "dry-run" if dry_run else "live",
        "accounts": len(results),
        "success": succeeded,
        "failed": failed,
        "taskStatistics": tasks,
        "notification": notify_status,
        "exitCode": exit_code,
        "finishedAt": finished_at,
    }
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
