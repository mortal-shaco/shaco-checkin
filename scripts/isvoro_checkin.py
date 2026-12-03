#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: ISVORO 每日签到
# cron: 6 10 * * *
"""
ISVORO 每日签到。Python 3.10+，仅使用 Python 标准库。
来源 GGBondHere/QingLongScripts scripts/isvoro_checkin.py，MIT 许可。
原始版本由 daily_all.py 每日调用，未提供独立 cron。此版本独立任务建议每天 09:00。
功能清单：签到、连签/奖励/积分余额/累计积分查询、登录态刷新、可选面板回写、合集结果。
任务无已维护功能和相关来源，不存在重复覆盖或同产品待合并功能。

ISVORO_COOKIE 必填，每个非空行一个账号，保留完整 Cookie，不使用 & 或 @ 分账号。
登录 https://isvoro.com/checkin，开发者工具→网络→刷新→/api/v1/auth/me，
复制请求头 Cookie，必须包含 pmt_access、pmt_refresh、pmt_csrf。
每个 Cookie 字段仅在首个等号处分割，值中的等号得到保留。
ISVORO_DRY_RUN=1 完全断网预演，仍验证凭据字段，不发送签到、刷新、回写或通知请求。
ISVORO_WRITEBACK=1 显式开启面板回写，默认关闭以避免自动更改环境变量。
开启时 CLIENT_ID、CLIENT_SECRET 均必填，在青龙系统设置→应用设置创建有环境变量权限的应用。
仅在刷新后业务查询验证成功时更新当前进程 Cookie。所有账号结束后，按原始完整变量值
精确匹配一条面板记录，一次回写合并值，保留其他账号行。回写失败整体非零退出。
DAILY_ALL_CHILD=1 保留 __DAILY_ALL_RESULT__= 兼容输出。
DAILY_ALL_DISABLED 中 isvoro 或 isvoro_checkin 可停用业务，停用不代表验证成功。
QINGLONG_NOTIFY=auto 默认仅按 QINGLONG_NOTIFY_SCRIPTS 选择的脚本通知。
QINGLONG_NOTIFY=1 强制开启，0 关闭。选择列表支持目录路径、文件名、通配符或目录编号，
用逗号、分号、空白分隔；显式空列表禁用全部。QINGLONG_NOTIFY_DIR 可指定通知模块目录。
通知依次发现 notify.send、青龙 notify.py、sendNotify.js，通知失败不改变业务退出码。
断网预演只打印脱敏通知摘要，不运行可能联网的通知模块。
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = 'ISVORO 每日签到'
_QL_LOG_MODE_VARS = ('ISVORO_DRY_RUN',)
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


import json
import json as json_codec
import fnmatch
import subprocess
from pathlib import Path
import os
import re
import sys
import time
from dataclasses import dataclass, field
from typing import Any

# 运行配置

import urllib.request
import urllib.error
import urllib.parse
from http.cookies import SimpleCookie
from types import SimpleNamespace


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


def configure_utf8_output() -> None:
    """确保 Windows 本地终端可输出中文和状态符号。"""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, TypeError, ValueError):
                pass


# 配置与数据模型

BASE = "https://isvoro.com/api/v1"
QL_OPEN_BASE = "http://127.0.0.1:5700/open"
COOKIE_ENV_NAME = "ISVORO_COOKIE"
DAILY_RESULT_PREFIX = "__DAILY_ALL_RESULT__="
TIMEOUT = 20
LOCAL_REQUEST_TIMEOUT = 10
GET_RETRY_COUNT = 2


# 环境变量与凭证解析

@dataclass
class CookieState:
    original_raw: str
    values: dict[str, str]
    order: list[str]

    @classmethod
    def from_header(cls, raw: str) -> "CookieState":
        original = (raw or "").strip()

        values: dict[str, str] = {}
        order: list[str] = []
        for part in original.split(";"):
            part = part.strip()
            if not part or "=" not in part:
                continue
            name, value = part.split("=", 1)
            name = name.strip()
            if not name:
                continue
            if name not in values:
                order.append(name)
            values[name] = value.strip()
        return cls(original, values, order)

    def get(self, name: str) -> str:
        return self.values.get(name, "")

    def as_header(self) -> str:
        return "; ".join(
            f"{name}={self.values[name]}"
            for name in self.order
            if name in self.values
        )

    def apply_response(self, response: Any) -> set[str]:
        changed: set[str] = set()
        for cookie in getattr(response, "cookies", ()):
            name = str(getattr(cookie, "name", "") or "").strip()
            if not name:
                continue
            value = str(getattr(cookie, "value", "") or "")
            if name not in self.values:
                self.order.append(name)
            if self.values.get(name) != value:
                changed.add(name)
            self.values[name] = value
        return changed


@dataclass
class WritebackResult:
    enabled: bool
    attempted: bool
    ok: bool
    message: str


def _safe_json(response):
    try:
        data = response.json()
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HttpResponse:
    def __init__(self, response):
        self.status_code = response.code
        content = response.read(1024 * 1024 + 1)
        if len(content) > 1024 * 1024:
            raise RuntimeError("响应超过安全大小限制")
        self.text = content.decode("utf-8")
        self.cookies = []
        for value in response.headers.get_all("Set-Cookie", []):
            parsed = SimpleCookie()
            parsed.load(value)
            self.cookies.extend(SimpleNamespace(name=name, value=item.value) for name, item in parsed.items())

    def json(self):
        return json.loads(self.text)


class HttpSession:
    """自行实现 HTTP 请求，禁止跳转，只有只读请求可重试。"""
    def __init__(self, retries=0):
        self.headers = {}
        self.retries = retries
        self.trust_env = False
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(self, method, url, headers=None, timeout=20, params=None, json=None, allow_redirects=False):
        if allow_redirects:
            raise ValueError("禁止自动跳转")
        method = method.upper()
        if params:
            url += "?" + urllib.parse.urlencode(params)
        merged_headers = dict(self.headers)
        merged_headers.update(headers or {})
        payload = None
        if json is not None:
            payload = json_codec.dumps(json).encode("utf-8")
            merged_headers.setdefault("Content-Type", "application/json")
        request = urllib.request.Request(url, data=payload, headers=merged_headers, method=method)
        attempts = 1 + (self.retries if method in {"GET", "HEAD"} else 0)
        for attempt in range(attempts):
            try:
                try:
                    response = self.opener.open(request, timeout=timeout)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    result = HttpResponse(response)
                if result.status_code not in (429, 500, 502, 503, 504) or attempt + 1 == attempts:
                    return result
            except (urllib.error.URLError, TimeoutError, OSError):
                if attempt + 1 == attempts:
                    raise
            time.sleep(0.8 * (attempt + 1))
        raise RuntimeError("请求未获得有效响应")

    def get(self, url, **kwargs):
        return self.request("GET", url, **kwargs)

    def put(self, url, **kwargs):
        return self.request("PUT", url, **kwargs)

    def close(self):
        pass


def create_http_session():
    return HttpSession(retries=GET_RETRY_COUNT)


def _ql_response_ok(response, data):
    status_code = int(getattr(response, "status_code", 0) or 0)
    api_code = data.get("code")
    return (
        200 <= status_code < 300
        and (not isinstance(api_code, bool) and str(api_code) in {"0", "200"})
    )


def _ql_message(data, fallback):
    return fallback  # 服务端消息可能包含会话凭据，不输出原文。


class QinglongOpenAPI:
    """保存青龙中的 ISVORO_COOKIE。"""

    def __init__(self, client_id, client_secret, session=None):
        self.client_id = (client_id or "").strip()
        self.client_secret = (client_secret or "").strip()
        self.session = session or HttpSession()
        if session is None and hasattr(self.session, "trust_env"):
            self.session.trust_env = False

    def _get_token(self):
        try:
            response = self.session.get(
                f"{QL_OPEN_BASE}/auth/token",
                params={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                },
                timeout=LOCAL_REQUEST_TIMEOUT,
                allow_redirects=False,
            )
            data = _safe_json(response)
        except Exception as error:
            return False, f"青龙认证请求异常（{type(error).__name__}）"

        token = (
            (data.get("data") or {}).get("token")
            if isinstance(data.get("data"), dict)
            else ""
        )
        if not _ql_response_ok(response, data) or not token:
            return False, f"青龙认证失败：{_ql_message(data, '未返回访问令牌')}"
        return True, str(token)

    @staticmethod
    def _extract_env_records(data):
        records = data.get("data") if isinstance(data, dict) else None
        if isinstance(records, dict):
            for key in ("data", "items", "rows", "list"):
                if isinstance(records.get(key), list):
                    records = records[key]
                    break
        if not isinstance(records, list):
            return []
        return [item for item in records if isinstance(item, dict)]

    def update_environment(self, original_value, new_value):
        token_ok, token_or_error = self._get_token()
        if not token_ok:
            return WritebackResult(True, True, False, token_or_error)

        headers = {
            "Authorization": f"Bearer {token_or_error}",
            "Content-Type": "application/json",
        }
        try:
            response = self.session.get(
                f"{QL_OPEN_BASE}/envs",
                params={"searchValue": COOKIE_ENV_NAME},
                headers=headers,
                timeout=LOCAL_REQUEST_TIMEOUT,
                allow_redirects=False,
            )
            data = _safe_json(response)
        except Exception as error:
            return WritebackResult(
                True,
                True,
                False,
                f"查询青龙环境变量请求异常（{type(error).__name__}）",
            )

        if not _ql_response_ok(response, data):
            return WritebackResult(
                True,
                True,
                False,
                "查询青龙环境变量失败："
                + _ql_message(data, "接口返回异常"),
            )

        matches = [
            item
            for item in self._extract_env_records(data)
            if item.get("name") == COOKIE_ENV_NAME
            and item.get("value") == original_value
        ]
        if len(matches) != 1:
            return WritebackResult(
                True,
                True,
                False,
                "未能唯一确定 ISVORO_COOKIE，已拒绝回写",
            )

        target = matches[0]
        payload = {
            "name": COOKIE_ENV_NAME,
            "value": new_value,
        }
        if "id" in target:
            payload["id"] = target["id"]
        elif "_id" in target:
            payload["_id"] = target["_id"]
        else:
            return WritebackResult(
                True,
                True,
                False,
                "目标环境变量缺少 ID，已拒绝回写",
            )
        for key in ("remarks", "labels"):
            if key in target and target[key] is not None:
                payload[key] = target[key]

        try:
            response = self.session.put(
                f"{QL_OPEN_BASE}/envs",
                json=payload,
                headers=headers,
                timeout=LOCAL_REQUEST_TIMEOUT,
                allow_redirects=False,
            )
            data = _safe_json(response)
        except Exception as error:
            return WritebackResult(
                True,
                True,
                False,
                f"ISVORO_COOKIE 回写请求异常（{type(error).__name__}）",
            )

        if not _ql_response_ok(response, data):
            return WritebackResult(
                True,
                True,
                False,
                "ISVORO_COOKIE 回写失败："
                + _ql_message(data, "接口返回异常"),
            )
        return WritebackResult(
            True,
            True,
            True,
            "ISVORO_COOKIE 已自动回写",
        )


def write_back_cookie(
    original_value,
    new_value,
    client_id="",
    client_secret="",
    session=None,
):
    """刷新被业务请求验证后，按原值精确回写青龙环境变量。"""
    clean_id = (client_id or "").strip()
    clean_secret = (client_secret or "").strip()

    if original_value == new_value:
        return WritebackResult(
            bool(clean_id or clean_secret),
            False,
            True,
            "ISVORO_COOKIE 无变化",
        )
    if not clean_id and not clean_secret:
        return WritebackResult(
            False,
            False,
            False,
            "登录态已刷新，但未配置 CLIENT_ID/CLIENT_SECRET",
        )
    if not clean_id or not clean_secret:
        return WritebackResult(
            True,
            False,
            False,
            "CLIENT_ID 与 CLIENT_SECRET 必须同时配置",
        )

    api = QinglongOpenAPI(clean_id, clean_secret, session=session)
    return api.update_environment(original_value, new_value)


class IsvoroClient:
    SAFE_RETRY_METHODS = {"GET", "HEAD"}
    WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

    def __init__(
        self,
        cookie_header,
        session=None,
        writeback_func=None,
        client_id="",
        client_secret="",
    ):
        self.cookies = CookieState.from_header(cookie_header)
        self.session = session or create_http_session()
        self.writeback_func = writeback_func
        self.client_id = client_id or ""
        self.client_secret = client_secret or ""
        self.identity = ""
        self.refresh_attempted = False
        self.refreshed = False
        self.writeback_result = None

        self.session.headers.update({
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.5",
            "Origin": "https://isvoro.com",
            "Referer": "https://isvoro.com/checkin",
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/151.0.0.0 Safari/537.36"
            ),
            "Cache-Control": "no-cache",
        })

    def _request_once(self, method, path, allow_empty_json=False):
        method = method.upper()
        headers = {"Cookie": self.cookies.as_header()}

        if method in self.WRITE_METHODS:
            csrf = self.cookies.get("pmt_csrf")
            if not csrf:
                raise RuntimeError(
                    "缺少 pmt_csrf Cookie，为避免无效提交，本次没有发送请求"
                )
            headers["X-CSRF-Token"] = csrf

        response = self.session.request(
            method,
            BASE + path,
            headers=headers,
            timeout=TIMEOUT,
            allow_redirects=False,
        )

        try:
            body = response.json()
        except Exception:
            if response.status_code == 401 or (allow_empty_json and not (getattr(response, "text", "") or "").strip()):
                body = {}
            else:
                raise RuntimeError(
                    f"{method} {path} 返回非 JSON："
                    f"HTTP {response.status_code}"
                )

        if not isinstance(body, dict):
            raise RuntimeError(f"{method} {path} 返回格式异常")
        return response, body

    def _refresh_once(self):
        if self.refresh_attempted:
            raise RuntimeError("本进程已经尝试刷新登录凭证，不再重复刷新")
        self.refresh_attempted = True

        if not self.cookies.get("pmt_refresh"):
            raise RuntimeError("缺少 pmt_refresh Cookie，无法自动刷新登录凭证")
        if not self.cookies.get("pmt_csrf"):
            raise RuntimeError("缺少 pmt_csrf Cookie，无法自动刷新登录凭证")

        response, body = self._request_once(
            "POST",
            "/auth/refresh",
            allow_empty_json=True,
        )

        if not 200 <= response.status_code < 300:
            raise RuntimeError(
                f"登录凭证刷新失败：HTTP {response.status_code}，"
                "服务端拒绝刷新"
            )
        if body.get("code") not in (0, None):
            raise RuntimeError(
                "登录凭证刷新失败，"
                "服务端拒绝刷新"
            )

        candidate = CookieState(
            original_raw=self.cookies.original_raw,
            values=dict(self.cookies.values),
            order=list(self.cookies.order),
        )
        changed = candidate.apply_response(response)
        if "pmt_access" not in changed or not candidate.get("pmt_access"):
            raise RuntimeError("登录凭证刷新响应未下发新的 pmt_access")

        self.cookies = candidate
        self.refreshed = True

    def _persist_verified_cookie(self):
        if self.writeback_result is not None:
            return self.writeback_result

        if self.writeback_func is None:
            result = WritebackResult(
                enabled=False,
                attempted=False,
                ok=False,
                message="登录态已刷新，但没有可用的青龙回写函数",
            )
        else:
            try:
                result = self.writeback_func(
                    self.cookies.original_raw,
                    self.cookies.as_header(),
                    self.client_id,
                    self.client_secret,
                )
                if not isinstance(result, WritebackResult):
                    result = WritebackResult(
                        enabled=True,
                        attempted=True,
                        ok=False,
                        message="登录态已刷新，但青龙回写结果格式异常",
                    )
            except Exception as error:
                result = WritebackResult(
                    enabled=True,
                    attempted=True,
                    ok=False,
                    message=(
                        "登录态已刷新，但青龙回写异常"
                        f"（{type(error).__name__}）"
                    ),
                )

        self.writeback_result = result
        return result

    def call(self, method, path):
        method = method.upper()
        response, body = self._request_once(method, path)

        if response.status_code == 401 and method in self.SAFE_RETRY_METHODS:
            self._refresh_once()
            response, body = self._request_once(method, path)

        self.identity = response_identity(body, self.cookies) or self.identity
        return response.status_code, body


@dataclass
class CheckinResult:
    status: str
    sign_status: str
    streak: Any = "?"
    earned_now: Any = "?"
    balance: Any = "?"
    total_earned: Any = "?"
    credential: str = ""
    warnings: list[str] = field(default_factory=list)
    error: str = ""


# 网络请求与业务逻辑
def get_data(body, name):
    if not isinstance(body, dict):
        raise RuntimeError(f"{name}返回格式异常")
    code = body.get("code")
    if code not in (0, None):
        raise RuntimeError(f"{name}业务状态失败")
    data = body.get("data")
    if not isinstance(data, dict):
        raise RuntimeError(f"{name}缺少 data")
    return data


def get_status(client):
    http, body = client.call("GET", "/points/checkin/status")
    if http in (401, 403):
        raise RuntimeError(f"登录态无效（HTTP {http}）")
    if not 200 <= http < 300:
        raise RuntimeError(f"查询签到状态失败（HTTP {http}）")
    data = get_data(body, "查询签到状态")
    if not isinstance(data.get("checked_in"), bool):
        raise RuntimeError("签到状态缺少 checked_in 布尔值")
    if client.refreshed:
        client._persist_verified_cookie()
    return data


def get_points(client):
    http, body = client.call("GET", "/points")
    if not 200 <= http < 300:
        raise RuntimeError(f"查询积分失败（HTTP {http}）")
    data = get_data(body, "查询积分")
    for key in ("balance", "total_earned"):
        value = data.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise RuntimeError("积分查询缺少有效数值")
    if client.refreshed:
        client._persist_verified_cookie()
    return data


def safe_get_points(client):
    try:
        return get_points(client)
    except Exception:
        return None


def friendly_error(error):
    text = str(error)
    lowered = text.lower()
    if "登录态无效" in text or "401" in lowered:
        return "登录状态已过期，请重新登录网站并更新 ISVORO_COOKIE"
    if "csrf" in lowered or "pmt_csrf" in lowered:
        return "登录校验信息不完整，请重新抓取完整 ISVORO_COOKIE"
    if "can_checkin" in lowered:
        return "服务端当前不允许签到，请稍后再运行"
    if any(word in lowered for word in ("timeout", "timed out", "connection", "network")):
        return "网络请求异常，请稍后再运行"
    return "请求或业务校验失败，请检查登录态及服务可用性"


def verify_checkin(client, points_before=None):
    time.sleep(1)
    status = get_status(client)
    if status.get("checked_in") is not True:
        raise RuntimeError("复查仍未签到；为避免重复提交，不进行第二次 POST")

    points_after = safe_get_points(client)
    result = CheckinResult(status="success", sign_status="签到成功", streak=status.get("streak", "?"))
    if points_after:
        result.balance = points_after.get("balance", "?")
        result.total_earned = points_after.get("total_earned", "?")
        if points_before:
            before_balance = points_before.get("balance")
            after_balance = points_after.get("balance")
            if isinstance(before_balance, (int, float)) and isinstance(after_balance, (int, float)):
                result.earned_now = after_balance - before_balance
    else:
        result.warnings.append("签到已确认，但积分信息查询失败")
    return result


# 独立执行、日志与通知
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
CATALOG_ID = "1459eae4ec890c40"
TITLE = "ISVORO 每日签到"


def enabled(name):
    return os.getenv(name, "").strip().lower() in TRUE_VALUES


def log(message):
    _ql_log_print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def response_identity(body, cookies):
    """仅输出官方明确的非秘密身份字段，不打印响应或凭据。"""
    containers = [body]
    if isinstance(body.get("data"), dict):
        containers.append(body["data"])
        if isinstance(body["data"].get("user"), dict):
            containers.append(body["data"]["user"])
    for container in containers:
        for key in ("nickname", "username", "display_name", "displayName", "public_uid", "uid"):
            value = container.get(key)
            if not isinstance(value, (str, int)) or isinstance(value, bool):
                continue
            text = str(value)
            if not text or any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
                continue
            if re.search(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", text):
                continue
            if any(secret and secret in text for secret in cookies.values.values()):
                continue
            return text
    return ""


def metric(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value) if abs(value) < 1e18 else "未返回"
    return "未返回"


class Stages:
    def __init__(self, number):
        self.number = number
        self.started = time.monotonic()
        self.counts = {"total": 0, "success": 0, "alreadyComplete": 0, "skipped": 0, "failure": 0}

    def run(self, name, action, outcome="success"):
        self.counts["total"] += 1
        start = time.monotonic()
        prefix = f"账号 {self.number} 阶段 {self.counts['total']} {name}"
        log(prefix + " 开始")
        try:
            value = action()
        except Exception:
            self.counts["failure"] += 1
            log(f"❌ {prefix} 失败，耗时 {time.monotonic() - start:.2f} 秒")
            raise
        self.counts[outcome] += 1
        icon = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️"}[outcome]
        log(f"{icon} {prefix} 完成，耗时 {time.monotonic() - start:.2f} 秒")
        return value

    def finish(self, ok):
        stats = self.counts
        log(f"账号 {self.number} 统计 总任务 {stats['total']}，成功 {stats['success']}，"
            f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，失败 {stats['failure']}，"
            f"耗时 {time.monotonic() - self.started:.2f} 秒，结果 {'成功' if ok else '失败'}")


def validate_cookie(raw):
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise ValueError("Cookie 存在控制字符")
    cookie = CookieState.from_header(raw)
    if any(not cookie.get(key) for key in ("pmt_access", "pmt_refresh", "pmt_csrf")):
        raise ValueError("Cookie 缺少必要字段")
    # HTTP 头仅支持 Latin-1，提前验证以保证逐账号隔离。
    cookie.as_header().encode("latin-1")
    return cookie


def run_account(raw, number, dry_run, disabled, updated, line_index):
    stages = Stages(number)
    client = None
    result = CheckinResult("fail", "未完成")
    try:
        stages.run("校验 Cookie 必要字段", lambda: validate_cookie(raw))
        if dry_run or disabled:
            reason = "断网预演" if dry_run else "显式停用"
            for name in ("查询签到与积分", "必要时刷新登录态", "签到及复查", "可选回写"):
                stages.run(f"{name}（{reason}，未执行）", lambda: None, "skipped")
            result = CheckinResult("dry-run" if dry_run else "skip", reason)
        else:
            def retain_verified(original, new, *_):
                updated[line_index] = new
                return WritebackResult(False, False, True, "已在内存更新，经显式开启后统一回写")

            client = IsvoroClient(raw, writeback_func=retain_verified)
            status = stages.run("查询签到状态（必要时安全刷新）", lambda: get_status(client))
            before = stages.run("查询签到前积分（辅助查询）", lambda: safe_get_points(client))
            if before is None:
                log(f"⚠️ 账号 {number} 签到前积分未获取，继续签到核验")
            if status.get("checked_in") is True:
                stages.run("今日已签到，跳过提交", lambda: None, "alreadyComplete")
                if before is None:
                    before = stages.run("重查已签到账号积分", lambda: get_points(client))
                result = CheckinResult("success", "今日已签到", streak=status.get("streak"),
                                       balance=before.get("balance"), total_earned=before.get("total_earned"))
            else:
                if status.get("checked_in") is not False or status.get("can_checkin") is not True:
                    raise RuntimeError("签到状态异常或当前禁止签到")

                def submit_and_verify():
                    # POST 从不自动重试。即使超时，也只通过 GET 复查实际状态。
                    try:
                        http, body = client.call("POST", "/points/checkin")
                        if not 200 <= http < 300 or body.get("code") not in (0, None):
                            log(f"账号 {number} 签到响应未确认成功，将执行只读复查")
                    except Exception:
                        log(f"账号 {number} 签到响应异常，将执行只读复查")
                    return verify_checkin(client, before)

                result = stages.run("单次签到并复查 checked_in", submit_and_verify)
                if result.warnings:
                    points = stages.run("签到后积分查询", lambda: get_points(client))
                    result.balance = points.get("balance")
                    result.total_earned = points.get("total_earned")
                    result.warnings.clear()
            if client.identity:
                log(f"账号 {number} 官方身份 {client.identity}")
            log(f"账号 {number} {result.sign_status}，连签 {metric(result.streak)} 天，"
                f"本次奖励 {metric(result.earned_now)}，余额 {metric(result.balance)}，累计 {metric(result.total_earned)}")
    except Exception:
        if not stages.counts["failure"]:
            stages.counts["total"] += 1
            stages.counts["failure"] += 1
        result = CheckinResult("fail", "未完成", error="凭据配置、网络或业务核验失败，请检查 Cookie 完整性及服务状态")
        log(f"❌ 账号 {number} {result.error}")
        if client and client.identity:
            log(f"账号 {number} 官方身份 {client.identity}")
    finally:
        if client:
            client.session.close()
    stages.finish(result.status != "fail")
    return result, stages.counts


def notification_selected():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in FALSE_VALUES:
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is not None:
        identifiers = [CATALOG_ID, "isvoro_checkin.py", "scripts/isvoro_checkin.py", "checkin/isvoro_checkin.py", Path(__file__).name]
        for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
            try:
                identifiers.append(Path(__file__).resolve().relative_to(root).as_posix())
            except ValueError:
                pass
        return any(fnmatch.fnmatchcase(value, pattern)
                   for pattern in re.split(r"[,;\s]+", selection.strip()) if pattern
                   for value in identifiers)
    return switch in TRUE_VALUES


def send_notification(body, dry_run):
    if not notification_selected():
        return "⏭️ 通知开关或选择列表未启用"
    if dry_run:
        log("断网预演通知摘要 " + body.replace("\n", " | "))
        return "⏭️ 断网预演已生成摘要，通知模块未执行"
    # 子进程隔离通知模块的输出和异常，防止通知失败改变业务状态或泄漏配置。
    runner = '''import importlib, importlib.util, sys
kind, path, title, body = sys.argv[1:]
if kind == "module":
    try:
        module = importlib.import_module("notify")
    except ModuleNotFoundError as exc:
        sys.exit(3 if exc.name == "notify" else 1)
else:
    spec = importlib.util.spec_from_file_location("notify", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
send = getattr(module, "send", None)
if not callable(send):
    sys.exit(3)
send(title, body)
'''
    commands = [[sys.executable, "-c", runner, "module", "", TITLE, body]]
    directories = []
    if os.getenv("QINGLONG_NOTIFY_DIR"):
        directories.append(Path(os.environ["QINGLONG_NOTIFY_DIR"]))
    directories.extend([Path("/ql/data/scripts"), Path("/ql/scripts")])
    for directory in directories:
        path = directory / "notify.py"
        if path.is_file():
            commands.append([sys.executable, "-c", runner, "file", str(path), TITLE, body])
    for directory in directories:
        path = directory / "sendNotify.js"
        if path.is_file():
            commands.append(["node", "-e", "Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>process.exit(1))", str(path.resolve()), TITLE, body])
    for command in commands:
        try:
            completed = subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, check=False)
        except FileNotFoundError:
            continue
        except Exception:
            return "⚠️ 通知执行异常，保留业务退出码"
        if completed.returncode == 3:
            continue
        return "✅ 通知已发送" if completed.returncode == 0 else "⚠️ 通知发送失败，保留业务退出码"
    return "⚠️ 未发现可用的青龙通知模块，保留业务退出码"


def main():
    configure_utf8_output()
    started = time.monotonic()
    dry_run = enabled("ISVORO_DRY_RUN")
    raw = os.getenv(COOKIE_ENV_NAME, "")
    lines = raw.splitlines(keepends=True)
    accounts = [(index, line.strip()) for index, line in enumerate(lines) if line.strip()]
    disabled_items = {part.strip().casefold() for part in re.split(r"[,;|&\n]+", os.getenv("DAILY_ALL_DISABLED", ""))}
    disabled = bool(disabled_items.intersection({"isvoro", "isvoro_checkin"}))
    log("========== ISVORO 每日签到 ==========")
    log(f"开始时间 {time.strftime('%Y-%m-%d %H:%M:%S')}，模式 {'断网预演' if dry_run else '正式'}，账号数 {len(accounts)}")
    results = []
    totals = {"total": 0, "success": 0, "alreadyComplete": 0, "skipped": 0, "failure": 0}
    updated = {}
    configuration_error = not accounts
    writeback_failed = False
    if configuration_error:
        log("❌ 配置错误，ISVORO_COOKIE 至少需要一个账号")
    _ql_human_log.account_plan(accounts)
    for number, (index, cookie) in enumerate(accounts, 1):
        result, counts = run_account(cookie, number, dry_run, disabled, updated, index)
        results.append(result)
        for key in totals:
            totals[key] += counts[key]
    if not dry_run and not disabled and enabled("ISVORO_WRITEBACK"):
        begin = time.monotonic()
        log("任务阶段 1 合并已验证 Cookie 并精确回写 开始")
        client_id, client_secret = os.getenv("CLIENT_ID", ""), os.getenv("CLIENT_SECRET", "")
        if not client_id.strip() or not client_secret.strip():
            writeback_failed = configuration_error = True
            log("❌ 已开启回写但缺少配套青龙应用凭据")
        elif updated:
            new_lines = list(lines)
            for index, value in updated.items():
                ending = "\r\n" if lines[index].endswith("\r\n") else "\n" if lines[index].endswith("\n") else ""
                new_lines[index] = value + ending
            result = write_back_cookie(raw, "".join(new_lines), client_id, client_secret)
            writeback_failed = not result.ok
            log(("✅ " if result.ok else "❌ ") + result.message)
        else:
            log("⏭️ 无需回写 Cookie")
        log(f"任务阶段 1 结束，耗时 {time.monotonic() - begin:.2f} 秒")
    elif updated:
        log("⏭️ Cookie 已安全刷新至内存，面板回写未开启；后续可能需要手动更新凭据")
    failed = sum(result.status == "fail" for result in results)
    succeeded = sum(result.status == "success" for result in results)
    exit_code = 1 if configuration_error or failed or writeback_failed else 0
    status = ("configuration-error" if configuration_error else
              "partial-failure" if exit_code and succeeded else
              "failure" if exit_code else "dry-run" if dry_run else
              "skipped" if disabled else "success")
    body = f"账号总数 {len(accounts)}，成功 {succeeded}，失败 {failed}，跳过/预演 {len(accounts) - succeeded - failed}\n最终状态 {status}，回写失败 {int(writeback_failed)}"
    account_details = []
    for number, result in enumerate(results, 1):
        detail = f"账号 {number} {result.sign_status}"
        if result.status == "success":
            detail += (f"，连签 {metric(result.streak)} 天，本次奖励 {metric(result.earned_now)}，"
                       f"余额 {metric(result.balance)}，累计 {metric(result.total_earned)}")
        elif result.error:
            detail += "，" + result.error
        account_details.append(detail)
    if account_details:
        body += "\n" + "\n".join(account_details)
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification = send_notification((body + "\n" + _ql_run_footer), dry_run)
    if os.getenv("DAILY_ALL_CHILD", "").strip() == "1":
        daily_status = "fail" if exit_code else "skip" if dry_run or disabled else "success"
        print(DAILY_RESULT_PREFIX + json.dumps({"version": 1, "status": daily_status, "details": body.splitlines()}, ensure_ascii=False, separators=(",", ":")))
    log("----------------------------------------")
    log(body.replace("\n", "；"))
    log(f"子任务统计 {json.dumps(totals, ensure_ascii=False)}")
    log(f"通知状态 {notification}")
    finished = time.strftime("%Y-%m-%d %H:%M:%S")
    elapsed = round(time.monotonic() - started, 3)
    log(f"完成时间 {finished}，总耗时 {elapsed} 秒，最终状态 {status}")
    summary = {"status": status, "mode": "dry-run" if dry_run else "live", "accounts": len(accounts),
               "success": succeeded, "failure": failed, "skipped": len(accounts) - succeeded - failed,
               "tasks": totals, "writebackFailure": writeback_failed, "notification": notification,
               "finishedAt": finished, "elapsedSeconds": elapsed, "exitCode": exit_code}
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

# MIT License
# 上游来源与归属：GGBondHere/QingLongScripts，scripts/isvoro_checkin.py。
# 原输入文件未附独立版权行，保留上游来源并沿用任务指定的 MIT 许可。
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
