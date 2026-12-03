#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 华住会签到
# cron: 5 9 * * *
# Copyright (C) 2026  Dimlitter
# Licensed under the GNU General Public License v3.0
#
# 维护说明：本文件基于 Dimlitter/huazhu-auto-checkin 的 checkin.py（GPL-3.0）
# 独立维护。保留纯 HTTP 签到、签到状态摘要、只读查询重试与青龙元信息；
# 移除 & 多账号分隔、内置 PushPlus、默认长时间随机错峰、常驻 --loop、
# 以及可选 token 文件自动覆写。账号仅按换行分隔；通知遵循青龙策略。
"""
华住会签到（独立维护版）

功能：
  - 使用 userToken Cookie 调用华住会签到接口完成每日签到
  - 查询签到头信息（积分、今年累计签到天数）；若返回公开身份则原样打印
  - 支持多账号（每行一个 token）、完全断网预演、时间轴日志与青龙通知

参数获取：
  打开华住会 App 或网页并登录，抓包任意发往 appgw.huazhu.com / *.huazhu.com
  的请求，复制 Cookie 中的 userToken 值到环境变量 HZ_TOKEN。
  每个非空行一个账号；不要用 & 或 @ 分隔账号。

环境变量：
  HZ_TOKEN           必填。userToken；每行一个账号
  HZ_DRY_RUN         1/true/yes/on 开启完全断网预演
  HZ_TIMEOUT         单次请求超时秒数，默认 25，范围 1~60
  HZ_RETRY_TIMES     遇 429/5xx/网络异常的额外重试次数，默认 3，范围 0~5
  HZ_RETRY_DELAY     重试基础间隔秒数（线性递增），默认 5，范围 0~120
  HZ_ACCOUNT_GAP     多账号间隔秒数，默认 2，范围 0~30
  QINGLONG_NOTIFY / QINGLONG_NOTIFY_SCRIPTS / QINGLONG_NOTIFY_DIR 见通知策略
"""

_QL_LOG_TITLE = '华住会签到'
_QL_LOG_MODE_VARS = ('HZ_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('accounts', ''), ())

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

import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CATALOG_ID = "e2926d00ddd5ce46"
TASK_NAME = "华住会签到"
API_BASE = "https://appgw.huazhu.com"
SIGN_IN_PATH = "/game/sign_in"
SIGN_HEADER_PATH = "/game/sign_header"
REFERER = "https://cdn.huazhu.com/hzapp-signinfe/"
ORIGIN = "https://cdn.huazhu.com"
USER_AGENT = (
    "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Version/4.0 Chrome/114 Mobile Safari/537.36"
)
MAX_RESPONSE_BYTES = 256 * 1024
RETRY_HTTP_CODES = {500, 502, 503, 504}
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
SECRETS: List[str] = []


def now_text() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S%z")


def clock() -> str:
    return datetime.now().astimezone().strftime("%H:%M:%S")


def log(message: str) -> None:
    _ql_log_print("[{}] {}".format(clock(), message), flush=True)


def truthy(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in TRUE_VALUES


def parse_int_env(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name, str(default)).strip() or str(default)
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError("{} 必须是 {} 到 {} 的整数".format(name, minimum, maximum)) from exc
    if value < minimum or value > maximum:
        raise ValueError("{} 必须是 {} 到 {} 的整数".format(name, minimum, maximum))
    return value


def redact(text: Any, limit: int = 200) -> str:
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    for secret in sorted({item for item in SECRETS if item}, key=len, reverse=True):
        if secret and secret in value:
            value = value.replace(secret, "[已隐藏]")
    value = re.sub(
        r"(?i)(cookie|token|userToken|authorization|session|signature|device[_-]?id)\s*[:=]\s*[^\s,;]+",
        "[敏感字段已隐藏]",
        value,
    )
    value = re.sub(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", value)
    return value[:limit] if value else "未提供业务消息"


def load_accounts() -> List[str]:
    """每行一个 userToken；token 内若含 & 或 @ 不作为账号分隔符。"""
    raw = os.getenv("HZ_TOKEN", "")
    accounts = [line.strip() for line in raw.splitlines() if line.strip()]
    if not accounts:
        raise ValueError("未配置 HZ_TOKEN；请按每行一个 userToken 填写")
    for token in accounts:
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in token):
            raise ValueError("HZ_TOKEN 含控制字符，请重新复制 userToken")
        if len(token) < 8:
            raise ValueError("HZ_TOKEN 长度过短，请确认复制了完整 userToken")
        SECRETS.append(token)
    return list(dict.fromkeys(accounts))


def extract_public_identity(content: Dict[str, Any]) -> Optional[str]:
    for key in (
        "nickName",
        "nickname",
        "userName",
        "username",
        "displayName",
        "memberName",
        "name",
        "uid",
        "userId",
        "memberId",
    ):
        value = content.get(key)
        if value is None:
            continue
        text = str(value).strip()
        if not text:
            continue
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
            continue
        if redact(text, len(text)) != text:
            continue
        return text[:1] + "***"
    return None


class ServiceStop(RuntimeError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ServiceStop("接口要求跳转，请在华住会检查登录")


def require_normal_session(code: Any, message: str = "") -> None:
    if str(code) in {"401", "403", "429"} or re.search(
        r"验证码|安全验证|验证后|验证失败|访问频繁|风控|频率限制|限流|登录过期|未登录|captcha|challenge|rate limit",
        message,
        re.IGNORECASE,
    ):
        raise ServiceStop("服务要求重新登录、验证或暂缓访问，请在华住会确认")


def http_get_json(path: str, token: str, timeout: float, retries: int, retry_delay: int) -> Dict[str, Any]:
    url = API_BASE + path
    headers = {
        "Cookie": "userToken=" + token,
        "User-Agent": USER_AGENT,
        "Referer": REFERER,
        "Origin": ORIGIN,
        "Accept": "application/json, text/plain, */*",
    }
    request = urllib.request.Request(url, headers=headers, method="GET")
    last_error: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            opener = urllib.request.build_opener(NoRedirect())
            with opener.open(request, timeout=timeout) as response:
                status = getattr(response, "status", 200)
                body = response.read(MAX_RESPONSE_BYTES + 1)
            require_normal_session(status)
            if status < 200 or status >= 300:
                raise RuntimeError("接口返回 HTTP {}".format(status))
            if len(body) > MAX_RESPONSE_BYTES:
                raise RuntimeError("接口响应超过安全上限")
            if body.lstrip().startswith(b"<"):
                raise ServiceStop("接口返回网页，请在华住会确认登录及验证状态")
            try:
                payload = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise RuntimeError("接口未返回有效 JSON") from exc
            if not isinstance(payload, dict):
                raise RuntimeError("接口 JSON 顶层结构无效")
            require_normal_session(payload.get("code"), str(payload.get("message") or payload.get("msg") or ""))
            return payload
        except urllib.error.HTTPError as exc:
            require_normal_session(exc.code)
            last_error = RuntimeError("接口返回 HTTP {}".format(exc.code))
            if exc.code in RETRY_HTTP_CODES and attempt < retries:
                wait = retry_delay * (attempt + 1)
                log(
                    "{} 请求 {} 返回 HTTP {}，{} 秒后重试（{}/{}）".format(
                        ICONS["warning"], path.split("?", 1)[0], exc.code, wait, attempt + 1, retries
                    )
                )
                if wait > 0:
                    time.sleep(wait)
                continue
            raise last_error from exc
        except urllib.error.URLError as exc:
            reason = getattr(exc, "reason", None)
            reason_name = type(reason).__name__ if reason is not None else "网络错误"
            last_error = RuntimeError("网络请求失败（{}）".format(reason_name))
            if attempt < retries:
                wait = retry_delay * (attempt + 1)
                log(
                    "{} 请求 {} 网络异常，{} 秒后重试（{}/{}）".format(
                        ICONS["warning"], path.split("?", 1)[0], wait, attempt + 1, retries
                    )
                )
                if wait > 0:
                    time.sleep(wait)
                continue
            raise last_error from exc
        except TimeoutError as exc:
            last_error = RuntimeError("网络请求超时")
            if attempt < retries:
                wait = retry_delay * (attempt + 1)
                log(
                    "{} 请求 {} 超时，{} 秒后重试（{}/{}）".format(
                        ICONS["warning"], path.split("?", 1)[0], wait, attempt + 1, retries
                    )
                )
                if wait > 0:
                    time.sleep(wait)
                continue
            raise last_error from exc
    if last_error:
        raise last_error
    raise RuntimeError("请求未取得结果")


def classify_sign(payload: Dict[str, Any]) -> Tuple[str, str]:
    code = payload.get("code")
    message = str(payload.get("message") or payload.get("msg") or "").strip()
    if code == 200 or code == "200":
        return "success", "签到成功"
    if code == 5004 or code == "5004":
        return "already", "今日已签到"
    if code in (401, "401", 403, "403"):
        raise RuntimeError("鉴权失败，可能 userToken 已过期，请更新 HZ_TOKEN")
    hint = redact(message, 80) if message else "可能 userToken 已过期，请更新 HZ_TOKEN"
    raise RuntimeError("签到业务失败（code={}）：{}".format(code, hint))


def format_header_summary(payload: Dict[str, Any]) -> Tuple[Optional[str], str]:
    if payload.get("code") not in (200, "200", 0, "0", None):
        # 部分响应仅返回 content；有明确失败码时拒绝当作成功
        if payload.get("content") is None:
            raise RuntimeError("签到状态查询业务失败（code={}）".format(payload.get("code")))
    content = payload.get("content")
    if not isinstance(content, dict):
        raise RuntimeError("签到状态响应缺少 content")
    identity = extract_public_identity(content)
    parts = []
    point = content.get("memberPoint")
    year_count = content.get("yearSignInCount")
    if point is not None:
        parts.append("积分{}".format(point))
    if year_count is not None:
        parts.append("今年累计签到{}天".format(year_count))
    if not parts:
        raise RuntimeError("签到状态响应缺少积分或累计签到天数字段")
    return identity, " ".join(parts)


def run_account(
    index: int,
    token: str,
    dry_run: bool,
    timeout: float,
    retries: int,
    retry_delay: int,
) -> Dict[str, Any]:
    started = time.monotonic()
    stages = ["每日签到", "签到状态查询"]
    total = len(stages)
    stats = {"total": total, "success": 0, "already": 0, "skipped": 0, "failed": 0}
    identity = "账号{}".format(index)
    errors: List[str] = []
    stopped = False
    print("\n========== {} ==========".format(identity), flush=True)

    for stage_no, stage_name in enumerate(stages, 1):
        stage_started = time.monotonic()
        prefix = "[账号{}][{}/{}]".format(index, stage_no, total)
        log("🔹 {} {}开始".format(prefix, stage_name))
        try:
            if stopped:
                stats["skipped"] += 1
                log("{} {} 验证或限流后停止（{:.2f}秒）".format(
                    prefix, ICONS["skipped"], time.monotonic() - stage_started
                ))
                continue
            if dry_run:
                stats["skipped"] += 1
                log(
                    "{} {} {}：已校验 userToken 配置，未发起网络请求（{:.2f}秒）".format(
                        prefix, ICONS["skipped"], stage_name, time.monotonic() - stage_started
                    )
                )
                continue
            if stage_no == 1:
                path = "{}?date={}".format(SIGN_IN_PATH, int(time.time()))
                payload = http_get_json(path, token, timeout, 0, retry_delay)
                outcome, message = classify_sign(payload)
                if outcome == "already":
                    stats["already"] += 1
                    icon = ICONS["alreadyComplete"]
                else:
                    stats["success"] += 1
                    icon = ICONS["success"]
                log(
                    "{} {} {}（{:.2f}秒）".format(
                        prefix, icon, message, time.monotonic() - stage_started
                    )
                )
            else:
                payload = http_get_json(SIGN_HEADER_PATH, token, timeout, retries, retry_delay)
                found_identity, summary = format_header_summary(payload)
                if found_identity:
                    identity = found_identity
                    log("{} 公开身份：{}".format(prefix, found_identity))
                stats["success"] += 1
                log(
                    "{} {} {}（{:.2f}秒）".format(
                        prefix, ICONS["success"], summary, time.monotonic() - stage_started
                    )
                )
        except Exception as exc:
            stopped = isinstance(exc, ServiceStop)
            stats["failed"] += 1
            if isinstance(exc, (RuntimeError, ValueError)):
                message = redact(exc)
            else:
                message = "处理失败（{}）".format(type(exc).__name__)
            errors.append(message)
            log(
                "{} {} {}（{:.2f}秒）".format(
                    prefix, ICONS["failure"], message, time.monotonic() - stage_started
                )
            )

    elapsed = time.monotonic() - started
    ok = stats["failed"] == 0
    result_label = "DRY_RUN" if dry_run and ok else ("SUCCESS" if ok else "FAILED")
    log(
        "[账号{}] 结果={}；身份={}；总任务={}，成功={}，已完成={}，跳过={}，失败={}，耗时={:.2f}秒".format(
            index,
            result_label,
            identity,
            stats["total"],
            stats["success"],
            stats["already"],
            stats["skipped"],
            stats["failed"],
            elapsed,
        )
    )
    return {
        "index": index,
        "identity": identity,
        "ok": ok,
        "stats": stats,
        "elapsed": elapsed,
        "errors": errors,
    }


def notification_selected() -> bool:
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return True
    raw = os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "")
    if not raw.strip():
        return False
    selectors = [part for part in re.split(r"[,;\s]+", raw.strip()) if part]
    script_path = str(Path(__file__).as_posix())
    names = {
        CATALOG_ID,
        Path(__file__).name,
        "candidate.py",
        "checkin.py",
        "huazhu_checkin.py",
        "scripts/huazhu_checkin.py",
        script_path,
    }
    for selector in selectors:
        if selector == "*":
            return True
        if any(fnmatch.fnmatch(name, selector) for name in names):
            return True
    return False


def notification_enabled() -> bool:
    value = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if value in FALSE_VALUES:
        return False
    if value not in TRUE_VALUES and value != "auto":
        log("{} QINGLONG_NOTIFY 值无效，按 auto 处理".format(ICONS["warning"]))
    return notification_selected()


def python_notifier_paths() -> List[Path]:
    paths: List[Path] = []
    notify_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if notify_dir:
        paths.append(Path(notify_dir) / "notify.py")
    paths.extend([Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")])
    return paths


def js_notifier_paths() -> List[Path]:
    paths: List[Path] = []
    notify_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if notify_dir:
        paths.append(Path(notify_dir) / "sendNotify.js")
    paths.extend([Path("/ql/data/scripts/sendNotify.js"), Path("/ql/scripts/sendNotify.js")])
    return paths


def send_notification(title: str, body: str, dry_run: bool) -> str:
    if not notification_enabled():
        log("通知状态：已按 QINGLONG_NOTIFY 或脚本选择规则关闭")
        return "disabled"
    if dry_run:
        log("通知状态：断网预演中仅生成脱敏通知摘要，不调用通知网络")
        return "dry-run"

    python_runner = (
        "import importlib,importlib.util,json,sys;"
        "sys.path.insert(0,sys.argv[2]);"
        "p=sys.argv[1];"
        "s=importlib.util.spec_from_file_location('qinglong_notify',p) if p else None;"
        "m=importlib.util.module_from_spec(s) if s else importlib.import_module('notify');"
        "s.loader.exec_module(m) if s else None;"
        "a=json.load(sys.stdin);m.send(a['title'],a['body'])"
    )
    paths = [None] + [path for path in python_notifier_paths() if path.is_file()]
    for path in paths:
        try:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    python_runner,
                    str(path) if path else "",
                    str(Path(__file__).resolve().parent),
                ],
                input=json.dumps({"title": title, "body": body}, ensure_ascii=False),
                text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
                check=False,
            )
            if completed.returncode == 0:
                log("通知状态：{} 已调用".format("notify.py" if path else "notify.send"))
                return "sent"
        except Exception:
            continue

    node = shutil.which("node")
    if node:
        js_runner = (
            "const n=require(process.argv[1]);"
            "Promise.resolve(n.sendNotify(process.argv[2],process.argv[3]))"
            ".then(()=>process.exit(0)).catch(()=>process.exit(1));"
        )
        for path in js_notifier_paths():
            if not path.is_file():
                continue
            try:
                result = subprocess.run(
                    [node, "-e", js_runner, str(path), title, body],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=30,
                    check=False,
                )
                if result.returncode == 0:
                    log("通知状态：sendNotify.js 已调用")
                    return "sent"
            except Exception:
                continue

    log("{} 通知状态：未找到可用通知器或通知发送失败，不改变业务退出码".format(ICONS["warning"]))
    return "unavailable"


def print_summary(summary: Dict[str, Any]) -> None:
    _ql_log_print(
        "TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )


def finish_config_error(started_at: str, overall_started: float, dry_run: bool, message: str) -> int:
    log("账号数量：0")
    log("[0/0] {} 配置错误：{}".format(ICONS["failure"], message))
    body = "账号总数：0；成功：0；失败：1；状态：配置错误"
    footer, _ = random_text(dry_run=dry_run)
    notify_state = send_notification(TASK_NAME, f"{body}\n{footer}", dry_run)
    finished_at = now_text()
    print("-" * 56)
    print("账号结果：总数 0，成功 0，失败 1")
    print("子任务结果：总数 0，成功 0，已完成 0，跳过 0，失败 0")
    print("总耗时：{:.2f}秒".format(time.monotonic() - overall_started))
    print("完成时间：{}".format(finished_at))
    print("通知状态：{}".format(notify_state))
    print("最终状态：CONFIG_ERROR")
    print_summary(
        {
            "status": "configuration-error",
            "mode": "dry-run" if dry_run else "live",
            "accounts": {"total": 0, "success": 0, "failed": 1},
            "tasks": {
                "total": 0,
                "success": 0,
                "alreadyComplete": 0,
                "skipped": 0,
                "failed": 0,
            },
            "notification": notify_state,
            "startedAt": started_at,
            "finishedAt": finished_at,
        }
    )
    print(footer)
    return 2


def main() -> int:
    overall_started = time.monotonic()
    started_at = now_text()
    dry_run = truthy("HZ_DRY_RUN")
    print("=" * 56)
    _ql_log_print("🏨 {} | 独立维护版".format(TASK_NAME))
    _ql_log_print("开始时间：{}".format(started_at))
    _ql_log_print("运行模式：{}".format("DRY_RUN（完全断网）" if dry_run else "LIVE"))
    print("=" * 56, flush=True)

    try:
        timeout = float(parse_int_env("HZ_TIMEOUT", 25, 1, 60))
        retries = parse_int_env("HZ_RETRY_TIMES", 3, 0, 5)
        retry_delay = parse_int_env("HZ_RETRY_DELAY", 5, 0, 120)
        account_gap = parse_int_env("HZ_ACCOUNT_GAP", 2, 0, 30)
        accounts = load_accounts()
    except ValueError as exc:
        return finish_config_error(started_at, overall_started, dry_run, redact(exc))

    log("账号数量：{}".format(len(accounts)))
    results: List[Dict[str, Any]] = []
    _ql_human_log.account_plan(accounts)
    for index, token in enumerate(accounts, 1):
        results.append(run_account(index, token, dry_run, timeout, retries, retry_delay))
        if not dry_run and index < len(accounts) and account_gap > 0:
            time.sleep(account_gap)

    account_success = sum(1 for item in results if item["ok"])
    account_failed = len(results) - account_success
    task_stats = {
        key: sum(item["stats"][key] for item in results)
        for key in ("total", "success", "already", "skipped", "failed")
    }
    if dry_run and account_failed == 0:
        status = "dry-run"
        exit_code = 0
    elif account_failed == 0:
        status = "success"
        exit_code = 0
    elif account_success:
        status = "partial-failure"
        exit_code = 1
    else:
        status = "failure"
        exit_code = 1

    body = "账号总数：{}；成功：{}；失败：{}；状态：{}".format(
        len(results), account_success, account_failed, status
    )
    footer, _ = random_text(dry_run=dry_run)
    notify_state = send_notification(TASK_NAME, f"{body}\n{footer}", dry_run)
    finished_at = now_text()
    elapsed = time.monotonic() - overall_started
    print("\n" + "-" * 56)
    _ql_log_print("账号结果：总数 {}，成功 {}，失败 {}".format(len(results), account_success, account_failed))
    _ql_log_print(
        "子任务结果：总数 {total}，成功 {success}，已完成 {already}，跳过 {skipped}，失败 {failed}".format(
            **task_stats
        )
    )
    _ql_log_print("总耗时：{:.2f}秒".format(elapsed))
    _ql_log_print("完成时间：{}".format(finished_at))
    _ql_log_print("通知状态：{}".format(notify_state))
    final_status = {
        "dry-run": "DRY-RUN",
        "success": "SUCCESS",
        "partial-failure": "PARTIAL-FAILURE",
        "failure": "FAILURE",
    }.get(status, status.upper())
    _ql_log_print("最终状态：{}".format(final_status))
    print_summary(
        {
            "status": status,
            "mode": "dry-run" if dry_run else "live",
            "accounts": {
                "total": len(results),
                "success": account_success,
                "failed": account_failed,
            },
            "tasks": {
                "total": task_stats["total"],
                "success": task_stats["success"],
                "alreadyComplete": task_stats["already"],
                "skipped": task_stats["skipped"],
                "failed": task_stats["failed"],
            },
            "notification": notify_state,
            "elapsedSeconds": round(elapsed, 3),
            "startedAt": started_at,
            "finishedAt": finished_at,
        }
    )
    print(footer)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
