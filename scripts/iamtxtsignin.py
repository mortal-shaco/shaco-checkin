#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: iamtxt 每日签到
# cron: 21 10 * * *
# SPDX-License-Identifier: GPL-3.0
# 来源：yjnu/iamtxt-signin，iamtxtsignin.py
# 上游提交：5e8909a5689f33bbc6dc17c1bbd031dba98e0773；保留 GPL-3.0 授权。
"""iamtxt 独立签到脚本（Python 3，仅标准库）。

IAMTXT_COOKIE：登录 https://www.iamtxt.com/ 后，在浏览器开发者工具的
网络面板中查看本站请求，复制请求头 Cookie 的完整值（不含 Cookie:）。
每个非空行一个账号，Cookie 内的分号、&、@ 均原样保留；兼容旧变量 COOKIE。
IAMTXT_DRY_RUN=1：完全断网，校验配置并模拟任务，不验证登录或签到。
SENDKEY：可选，兼容原脚本的 Server酱推送密钥，从其官方控制台获取。
QINGLONG_NOTIFY：auto（默认）/1 开启，0 关闭；QINGLONG_NOTIFY_SCRIPTS
可用逗号、分号或空白分隔脚本选择器，支持 catalogId、路径和文件名通配符，
设置为空禁用全部。此脚本默认列入通知；通知失败不改变业务退出码。
QINGLONG_NOTIFY_DIR：可选，青龙 notify.py 或 sendNotify.js 所在目录。
每日运行一次；仅签到改变账号状态，无发帖、评论、消费或账号资料修改。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = 'iamtxt 每日签到'
_QL_LOG_MODE_VARS = ('IAMTXT_DRY_RUN',)
_QL_LOG_SCHEMA = (('taskStatistics',), ('accountStatistics', ''), ('accounts',))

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
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

TITLE = "iamtxt 每日签到"
CATALOG_ID = "e1245908d22b3902"
URL = "https://www.iamtxt.com/e/extend/signin.php"
TIMEOUT = 15
MAX_BYTES = 65536
TRUE = {"1", "true", "yes", "on"}
FALSE = {"0", "false", "no", "off"}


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


def log(message):
    _ql_log_print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 不向重定向目标转发 Cookie 或推送密钥。
        return None


def http_post(url, data, headers):
    opener = urllib.request.build_opener(NoRedirect())
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with opener.open(request, timeout=TIMEOUT) as response:
        if response.status != 200:
            raise ValueError("接口状态异常")
        body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError("接口响应过大")
        return body.decode("utf-8-sig", errors="strict").strip()


def valid_cookie(cookie):
    return "=" in cookie and not any(ord(char) < 32 or ord(char) == 127 for char in cookie)


def sign(cookie):
    if not valid_cookie(cookie):
        return "failure", "Cookie 格式错误，请重新复制本站请求头"
    try:
        text = http_post(URL, b"userid=0", {
            "Accept": "*/*",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "Cookie": cookie,
            "Origin": "https://www.iamtxt.com",
            "Referer": "https://www.iamtxt.com/",
            "X-Requested-With": "XMLHttpRequest",
            "User-Agent": "Mozilla/5.0",
        })
        # 仅识别上游已证实的正文协议，未知正文不视为成功也不打印。
        if text.startswith("阅读愉快"):
            return "success", "签到成功（已核验官方业务响应）"
        if re.match(r"^今天已(?:经)?签", text):
            return "alreadyComplete", "今天已签到（已核验官方业务响应）"
        return "failure", "未收到已知成功标志，请检查 Cookie 或接口是否变更"
    except urllib.error.HTTPError as error:
        return "failure", f"签到 HTTP 状态异常：{error.code}"
    except Exception:
        return "failure", "签到请求失败或响应格式异常（详细响应已抑制）"


def notify_enabled():
    switch = os.environ.get("QINGLONG_NOTIFY", "auto").lower().strip()
    if switch in FALSE:
        return False
    if switch in TRUE:
        return True
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return True  # 本维护脚本在默认通知列表中。
    selectors = re.split(r"[,;\s]+", os.environ["QINGLONG_NOTIFY_SCRIPTS"].strip())
    path = Path(__file__)
    names = [CATALOG_ID, path.name, "iamtxtsignin.py", "scripts/iamtxtsignin.py"]
    for parent in path.parents:
        if parent.name == "scripts":
            names.append(path.relative_to(parent).as_posix())
            break
    return any(fnmatch.fnmatchcase(name, pattern) for name in names
               for pattern in selectors if pattern)


def qinglong_notify(body):
    """在独立子进程调用宿主通知，隔离其输出并限制执行时间。"""
    paths = []
    custom = os.environ.get("QINGLONG_NOTIFY_DIR")
    if custom:
        paths.append(Path(custom))
    paths.extend([Path("/ql/data/scripts"), Path("/ql/scripts")])
    targets = []
    try:
        spec = importlib.util.find_spec("notify")
        if spec and spec.origin:
            targets.append(("python", Path(spec.origin)))
    except (ImportError, ValueError, AttributeError):
        pass
    targets.extend(("python", folder / "notify.py") for folder in paths)
    targets.extend(("node", folder / "sendNotify.js") for folder in paths)
    seen = set()
    for runtime, path in targets:
        if not path.is_file() or str(path) in seen:
            continue
        seen.add(str(path))
        if runtime == "python":
            code = (
                "import importlib.util,json,sys; p=json.load(sys.stdin); "
                "sys.path.insert(0,str(__import__('pathlib').Path(sys.argv[1]).parent)); "
                "s=importlib.util.spec_from_file_location('ql_notify',sys.argv[1]); "
                "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
                "r=m.send(p['title'],p['body']); sys.exit(1 if r is False else 0)"
            )
            command = [sys.executable, "-c", code, str(path)]
        else:
            code = (
                "const fs=require('fs');const p=JSON.parse(fs.readFileSync(0,'utf8'));"
                "Promise.resolve(require(process.argv[1]).sendNotify(p.title,p.body))"
                ".then(r=>{if(r===false)process.exitCode=1}).catch(()=>{process.exitCode=1});"
            )
            command = ["node", "-e", code, str(path)]
        try:
            result = subprocess.run(command, input=json.dumps({"title": TITLE, "body": body}),
                                    text=True, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=30, check=False)
            if result.returncode == 0:
                return "已调用青龙通知"
        except (OSError, subprocess.TimeoutExpired):
            pass
    return "青龙通知不可用或发送失败"


def serverchan_notify(body, key):
    # 保留 SENDKEY 功能，不再上传原始接口响应。
    if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
        return "Server酱密钥格式错误"
    if key.startswith("sctp"):
        match = re.match(r"sctp(\d+)t", key)
        if not match:
            return "Server酱密钥格式错误"
        url = f"https://{match.group(1)}.push.ft07.com/send/{key}.send"
    else:
        url = f"https://sctapi.ftqq.com/{key}.send"
    try:
        result = json.loads(http_post(url, json.dumps({"title": TITLE, "desp": body}).encode(),
                                     {"Content-Type": "application/json;charset=utf-8"}))
        code = result.get("code") if isinstance(result, dict) else None
        if type(code) in (int, str) and str(code) == "0":
            return "Server酱发送成功"
    except Exception:
        pass
    return "Server酱发送失败"


def main():
    started = time.monotonic()
    start_time = time.strftime("%Y-%m-%d %H:%M:%S")
    dry_value = os.environ.get("IAMTXT_DRY_RUN", "0").lower().strip()
    dry = dry_value in TRUE
    value = os.environ.get("IAMTXT_COOKIE") or os.environ.get("COOKIE", "")
    accounts = []
    seen_cookies = set()
    for row in value.splitlines():
        cookie = row.strip()
        if not cookie:
            continue
        if valid_cookie(cookie):
            if cookie in seen_cookies:
                continue
            seen_cookies.add(cookie)
        accounts.append(cookie)
    errors = []
    if dry_value not in TRUE | FALSE:
        errors.append("IAMTXT_DRY_RUN 必须是 1 或 0 等布尔值")
    if not accounts:
        errors.append("未配置 IAMTXT_COOKIE（兼容 COOKIE），每个非空行一个账号")
    notify_switch = os.environ.get("QINGLONG_NOTIFY", "auto").lower().strip()
    if notify_switch not in TRUE | FALSE | {"auto"}:
        errors.append("QINGLONG_NOTIFY 必须是 auto 或布尔值")
    log(f"========== {TITLE} ==========")
    log(f"🚀 开始时间：{start_time} | 模式：{'断网预演' if dry else '正式执行'} | 账号数：{len(accounts)}")
    log("阶段 1/3 配置检查")
    for error in errors:
        log(f"❌ {error}")
    log(f"阶段 1/3 配置检查结束：{'失败' if errors else '通过'} | 耗时 {time.monotonic() - started:.3f} 秒")
    results = []
    if not errors:
        _ql_human_log.account_plan(accounts)
        for number, cookie in enumerate(accounts, 1):
            tick = time.monotonic()
            log(f"账号 {number} | 阶段 2/3 每日签到 开始")
            if not valid_cookie(cookie):
                state, message = "failure", "Cookie 格式错误"
            elif dry:
                state, message = "skipped", "DRY_RUN_OK：已校验配置，未发送任何网络请求，未验证签到"
            else:
                state, message = sign(cookie)
            elapsed = round(time.monotonic() - tick, 3)
            results.append({"account": number, "status": state, "durationSeconds": elapsed})
            log(f"账号 {number} | {message} | 阶段耗时 {elapsed} 秒")
            counts = {key: int(state == key) for key in ("success", "alreadyComplete", "skipped", "failure")}
            log(f"账号 {number} 统计：总任务 1，成功 {counts['success']}，已完成 {counts['alreadyComplete']}，"
                f"跳过 {counts['skipped']}，失败 {counts['failure']}，耗时 {elapsed} 秒")
    failed = sum(row["status"] == "failure" for row in results)
    verified = sum(row["status"] in ("success", "alreadyComplete") for row in results)
    skipped = sum(row["status"] == "skipped" for row in results)
    status = ("configuration-error" if errors else "partial-failure" if failed and (verified or skipped)
              else "failure" if failed else "dry-run" if dry else "success")
    exit_code = 2 if errors else 1 if failed else 0
    body = (f"{TITLE}：{status}；账号总数 {len(accounts)}，成功 {verified}，"
            f"失败 {failed}，跳过 {skipped}，配置错误 {len(errors)}。")
    log("阶段 3/3 脱敏汇总与通知")
    notify_started = time.monotonic()
    notifications = []
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    if dry:
        notifications.append("断网预演：已生成脱敏通知，跳过外部发送")
    elif not notify_enabled():
        notifications.append("通知已由全局开关或选择器关闭")
    else:
        try:
            notifications.append(qinglong_notify((body + "\n" + _ql_run_footer)))
        except Exception:
            notifications.append("青龙通知异常（已抑制详细输出）")
        key = os.environ.get("SENDKEY", "").strip()
        if key:
            notifications.append(serverchan_notify((body + "\n" + _ql_run_footer), key))
    log(f"阶段 3/3 脱敏汇总与通知结束 | 耗时 {time.monotonic() - notify_started:.3f} 秒")
    log("----------------------------------------")
    log(body)
    log(f"子任务统计：成功 {sum(r['status'] == 'success' for r in results)}，"
        f"已完成 {sum(r['status'] == 'alreadyComplete' for r in results)}，跳过 {skipped}，失败 {failed}")
    log("通知状态：" + "；".join(notifications))
    log(f"完成时间：{time.strftime('%Y-%m-%d %H:%M:%S')} | 总耗时 {time.monotonic() - started:.3f} 秒 | 最终状态：{status}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps({
        "task": "iamtxt", "status": status, "mode": "dry-run" if dry else "live",
        "accounts": len(accounts), "success": verified, "failure": failed, "skipped": skipped,
        "accountStatistics": {"total": len(accounts), "success": verified, "dryRunPassed": skipped if dry else 0,
                              "failed": failed},
        "taskStatistics": {"total": len(results), "success": sum(r["status"] == "success" for r in results),
                           "alreadyComplete": sum(r["status"] == "alreadyComplete" for r in results),
                           "skipped": skipped, "failed": failed},
        "configurationErrors": len(errors), "results": results, "notifications": notifications,
        "exitCode": exit_code, "durationSeconds": round(time.monotonic() - started, 3),
    }, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
