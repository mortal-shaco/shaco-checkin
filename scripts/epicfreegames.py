#!/usr/bin/env python3
# name: Epic免费游戏
# cron: 11 8 * * 6
# new Env("Epic免费游戏")
# 来源: CN-Grace/QinglongScripts, EpicFreeGames.py
# 上游许可及本维护版本许可: MIT
# Copyright (c) CN-Grace/QinglongScripts contributors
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
"""Epic Games 每周免费游戏提醒（不会登录或自动领取游戏）。
EPIC_TG_ACCOUNTS 必填，每个非空行一个机器人令牌|会话编号，只按首个 | 分割。
通过 Telegram 的 BotFather 创建机器人获取令牌；向机器人发送消息后，
在 Telegram 官方 Bot API getUpdates 的 message.chat.id 获取会话编号。
兼容 TG_BOT_TOKEN / TG_USER_ID（仅单账号）；不要使用 & 或 @ 分隔账号。
EPIC_LOCALE=zh-CN, EPIC_COUNTRY=CN；每周六 08:00，按青龙时区调度。
EPIC_FONT_PATH 可选，填写自行安装的中文字体路径；不下载字体。
图像需要公开 PyPI 包 Pillow；无可用中文字体或图像失败则推送完整文字。
EPIC_DRY_RUN=1 完全断网预演，使用本地数据，不实际推送任何通知。
QINGLONG_NOTIFY=0 关闭青龙汇总通知；不影响 Telegram 业务提醒。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = 'Epic免费游戏'
_QL_LOG_MODE_VARS = ('EPIC_DRY_RUN',)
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


import contextlib
import importlib.util
import io
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode, urlparse, quote
from urllib.request import Request, urlopen

TZ = timezone(timedelta(hours=8))
EPIC_URL = 'https://store-site-backend-static-ipv4.ak.epicgames.com/freeGamesPromotions'
DISABLED = {'0', 'false', 'no', 'off'}
DRY = os.getenv('EPIC_DRY_RUN', '0').lower() in {'1', 'true', 'yes', 'on'}
LOCALE = os.getenv('EPIC_LOCALE', 'zh-CN')
COUNTRY = os.getenv('EPIC_COUNTRY', 'CN')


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
    _ql_log_print(f'[{datetime.now(TZ):%H:%M:%S}] {message}', flush=True)


def http(url, payload=None, content_type=None, limit=8 * 1024 * 1024):
    if DRY:
        raise RuntimeError('断网预演禁止 HTTP')
    if urlparse(url).scheme != 'https':
        raise ValueError('只允许 HTTPS')
    headers = {'User-Agent': 'EpicFreeGames/maintained', 'Accept': 'application/json'}
    if content_type:
        headers['Content-Type'] = content_type
    req = Request(url, data=payload, headers=headers)
    with urlopen(req, timeout=30) as response:
        if response.status != 200:
            raise ValueError('HTTP 状态异常')
        body = response.read(limit + 1)
        if len(body) > limit:
            raise ValueError('响应超过大小限制')
        return body


def bj_time(value):
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.tzinfo is None:
        raise ValueError('促销时间缺少时区')
    return parsed.astimezone(TZ).strftime('%m-%d %H:%M')


def dates(blocks):
    result = []
    for block in blocks:
        for offer in block.get('promotionalOffers', []):
            setting = offer.get('discountSetting', {})
            pct = setting.get('discountPercentage') if isinstance(setting, dict) else None
            if isinstance(setting, str):
                match = re.search(r'discountPercentage=(\d+)', setting)
                pct = match.group(1) if match else None
            if str(pct) == '0':
                start, end = offer.get('startDate'), offer.get('endDate')
                if not start or not end:
                    raise ValueError('免费促销缺少时间字段')
                # 校验后按完整日期排序，避免跨年顺序错误。
                bj_time(start)
                bj_time(end)
                result.append((start, end))
    return sorted(result, key=lambda pair: datetime.fromisoformat(pair[1].replace('Z', '+00:00')))


def parse_free_games(data):
    if not isinstance(data, dict) or data.get('errors'):
        raise ValueError('官方业务响应异常')
    elements = data['data']['Catalog']['searchStore']['elements']
    if not isinstance(elements, list):
        raise ValueError('商品列表结构异常')
    current, upcoming = [], []
    for elem in elements:
        if elem.get('offerType') != 'BASE_GAME' or elem.get('status') != 'ACTIVE':
            continue
        promotions = elem.get('promotions')
        if not promotions:
            continue
        price = elem.get('price', {}).get('totalPrice', {})
        slug = elem.get('urlSlug') or elem.get('productSlug', '').replace('/home', '')
        images = elem.get('keyImages', [])
        cover = ''
        for kind in ('DieselStoreFrontWide', 'OfferImageTall', 'Thumbnail', 'OfferImageWide', 'featuredMedia'):
            cover = next((item.get('url', '') for item in images if item.get('type') == kind), '')
            if cover:
                break
        if not cover and images:
            cover = images[0].get('url', '')
        game = {'title': elem.get('title', 'Unknown'), 'image': cover,
                'price': {'original': price.get('fmtPrice', {}).get('originalPrice', 'N/A')},
                'url': f'https://store.epicgames.com/{quote(LOCALE)}/p/{quote(slug)}' if slug else ''}
        now_dates = dates(promotions.get('promotionalOffers', []))
        future_dates = dates(promotions.get('upcomingPromotionalOffers', []))
        if price.get('discountPrice', -1) == 0 and now_dates:
            start, end = now_dates[0]
            current.append(dict(game, free_start=bj_time(start), free_end=bj_time(end)))
        if future_dates and game['title'] not in {g['title'] for g in current}:
            start, end = future_dates[0]
            upcoming.append(dict(game, free_start=bj_time(start), free_end=bj_time(end)))
    return current, upcoming


def build_text_report(current, upcoming):
    lines = ['Epic Games 每周免费游戏', '']
    for games, title in ((current, '本周免费'), (upcoming, '即将免费')):
        if games:
            lines.append(f'[ {title} {len(games)} 款 ]')
            for game in games:
                lines.append(f"{game['title']} (原价 {game['price']['original']}) {game['free_start']} ~ {game['free_end']} 北京时间")
                if game['url']:
                    lines.append(game['url'])
    if not current and not upcoming:
        lines.append('暂无免费游戏')
    lines.append(f'https://store.epicgames.com/{LOCALE}/free-games')
    return '\n'.join(lines)


def build_image(current, upcoming):
    from PIL import Image, ImageDraw, ImageFont
    # 本地公开安装的字体可选；没有中文字体就沿用文字降级，不做安装引导。
    paths = [os.getenv('EPIC_FONT_PATH', ''), '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
             '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc']
    font_path = next((p for p in paths if p and Path(p).is_file()), None)
    if not font_path:
        raise ValueError('缺少本地中文字体')
    large = ImageFont.truetype(font_path, 26)
    small = ImageFont.truetype(font_path, 18)
    sections = [(current, '本周免费', (70, 130, 220)), (upcoming, '即将免费', (220, 160, 60))]
    rows = sum((len(games) + 1) // 2 for games, _, _ in sections)
    if rows > 30:
        raise ValueError('图片内容过多')
    canvas = Image.new('RGB', (800, 100 + rows * 510 + 2 * 65), (22, 22, 28))
    draw = ImageDraw.Draw(canvas)
    draw.text((24, 18), 'Epic Games 免费游戏', font=large, fill='white')
    draw.text((590, 28), f'{datetime.now(TZ):%Y-%m-%d}', font=small, fill='white')
    y = 70
    for games, title, color in sections:
        if not games:
            continue
        draw.rectangle((0, y, 800, y + 55), fill=color)
        draw.text((24, y + 12), f'{title} {len(games)} 款', font=large, fill='white')
        y += 65
        for index in range(0, len(games), 2):
            for col, game in enumerate(games[index:index + 2]):
                x = 24 + col * 390
                draw.rectangle((x, y, x + 350, y + 340), fill=(32, 32, 40))
                try:
                    body = http(game['image'], limit=8 * 1024 * 1024)
                    with Image.open(io.BytesIO(body)) as cover:
                        cover.load()
                        canvas.paste(cover.convert('RGB').resize((350, 340)), (x, y))
                except Exception:
                    log('⚠️ 封面不可用，保留游戏资料卡片')
                # 按像素宽度断行，最多两行。
                remaining = game['title']
                for line in range(2):
                    n = len(remaining)
                    while n and draw.textbbox((0, 0), remaining[:n], font=large)[2] > 350:
                        n -= 1
                    text = remaining[:n]
                    remaining = remaining[n:]
                    if line == 1 and remaining:
                        text = text[:-1] + '…'
                    draw.text((x, y + 350 + line * 32), text, font=large, fill='white')
                draw.text((x, y + 420), f"FREE  原价 {game['price']['original']}", font=small, fill=(80, 200, 120))
                draw.text((x, y + 450), f"{game['free_start']} 起", font=small, fill='white')
                draw.text((x, y + 475), f"{game['free_end']} 截止", font=small, fill='white')
            y += 510
    buffer = io.BytesIO()
    canvas.crop((0, 0, 800, y + 10)).save(buffer, format='JPEG', quality=75)
    result = buffer.getvalue()
    if len(result) > 10 * 1024 * 1024:
        raise ValueError('图片超过 Telegram 限制')
    return result


def telegram(token, chat, action, text, photo=None):
    url = f'https://api.telegram.org/bot{token}/{action}'
    if photo is None:
        body = urlencode({'chat_id': chat, 'text': text}).encode()
        content_type = 'application/x-www-form-urlencoded'
    else:
        boundary = 'EpicFreeGames' + os.urandom(12).hex()
        parts = []
        for key, value in (('chat_id', chat), ('caption', text)):
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode())
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="epic.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode() + photo + b'\r\n')
        body = b''.join(parts) + f'--{boundary}--\r\n'.encode()
        content_type = f'multipart/form-data; boundary={boundary}'
    result = json.loads(http(url, body, content_type, limit=1024 * 1024))
    if result.get('ok') is not True or not isinstance(result.get('result'), dict) or not result['result'].get('message_id'):
        raise ValueError('Telegram 未确认消息成功')
    identity = result['result'].get('from', {})
    if isinstance(identity, dict):
        label = identity.get('username') or identity.get('first_name')
        if isinstance(label, str) and label:
            log(f'Telegram 官方机器人身份：{label}')


def split_messages(text, limit=3500):
    # 限制 UTF-16 长度，适配 Telegram 对非 BMP 字符的计数。
    part, count = '', 0
    for char in text:
        size = len(char.encode('utf-16-le')) // 2
        if count + size > limit:
            yield part
            part, count = '', 0
        part += char
        count += size
    if part:
        yield part


def read_accounts():
    value = os.getenv('EPIC_TG_ACCOUNTS', '')
    if not value.strip():
        token, chat = os.getenv('TG_BOT_TOKEN', ''), os.getenv('TG_USER_ID', '')
        if token or chat:
            value = token + '|' + chat
    return [line.strip() for line in value.splitlines() if line.strip()]


def parse_account(line):
    token, chat = line.split('|', 1)
    token, chat = token.strip(), chat.strip()
    if not re.fullmatch(r'\d+:[A-Za-z0-9_-]+', token) or not re.fullmatch(r'-?\d+|@[A-Za-z0-9_]+', chat):
        raise ValueError('账号参数格式错误')
    return token, chat


def notification_enabled():
    return os.getenv('QINGLONG_NOTIFY', '1').strip().lower() not in DISABLED


def notify_summary(summary, *, _ql_footer=""):
    if not notification_enabled():
        return '已关闭'
    if DRY:
        log('⏭️ 断网预演：青龙通知仅模拟，不加载通知模块')
        return '预演已模拟'
    title = 'Epic免费游戏'
    body = ((f"账号总数 {summary['accounts']}，成功 {summary['success']}，失败 {summary['failed']}\n"
            f"状态 {summary['status']}；本周 {summary['current']} 款，即将 {summary['upcoming']} 款" + ("\n" + _ql_footer if _ql_footer else "")))
    paths = []
    if os.getenv('QINGLONG_NOTIFY_DIR'):
        paths.append(Path(os.environ['QINGLONG_NOTIFY_DIR']) / 'notify.py')
    paths.extend([Path(__file__).parent / 'notify.py', Path('/ql/data/scripts/notify.py'), Path('/ql/scripts/notify.py')])
    # 通知器可能输出包含凭据的底层错误，抑制其输出并仅报告状态。
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            import importlib
            try:
                module = importlib.import_module('notify')
            except ImportError:
                path = next((p for p in paths if p.is_file()), None)
                if path is None:
                    return '不可用（业务退出码保持不变）'
                spec = importlib.util.spec_from_file_location('epic_ql_notify', path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
            result = module.send(title, body)
            if result is False:
                return '失败（业务退出码保持不变）'
        return '已调用青龙通知'
    except Exception:
        return '失败（业务退出码保持不变）'


def fixture():
    def game(title, upcoming=False):
        return {'title': title, 'status': 'ACTIVE', 'offerType': 'BASE_GAME', 'keyImages': [],
                'price': {'totalPrice': {'discountPrice': 100 if upcoming else 0, 'fmtPrice': {'originalPrice': '¥100'}}},
                'promotions': {'upcomingPromotionalOffers' if upcoming else 'promotionalOffers': [{'promotionalOffers': [
                    {'discountSetting': {'discountPercentage': 0}, 'startDate': '2026-10-15T15:00:00Z', 'endDate': '2026-10-22T15:00:00Z'}]}]}}
    return {'data': {'Catalog': {'searchStore': {'elements': [game('本地预演游戏'), game('预演即将免费游戏', True)]}}}}


def main():
    started = time.monotonic()
    lines = read_accounts()
    delivery_enabled = notification_enabled()
    summary = {'accounts': len(lines), 'success': 0, 'failed': 0, 'current': 0, 'upcoming': 0,
               'mode': 'dry-run' if DRY else 'live', 'status': 'failure'}
    log('===== Epic免费游戏 =====')
    log(f"🕒 开始时间 {datetime.now(TZ):%Y-%m-%d %H:%M:%S %z}；模式 {summary['mode']}；账号数 {len(lines)}")
    config_error = not lines
    data_error = False
    current, upcoming, photo = [], [], None
    if not lines:
        log('❌ 阶段 1 参数检查：缺少 EPIC_TG_ACCOUNTS（或兼容的 TG_BOT_TOKEN/TG_USER_ID）')
    else:
        stage = time.monotonic()
        try:
            if not re.fullmatch(r'[A-Za-z]{2}(?:-[A-Za-z]{2})?', LOCALE) or not re.fullmatch(r'[A-Za-z]{2}', COUNTRY):
                config_error = True
                raise ValueError('地区参数错误')
            data = fixture() if DRY else json.loads(http(EPIC_URL + '?' + urlencode({'locale': LOCALE, 'country': COUNTRY, 'allowCountries': COUNTRY})))
            current, upcoming = parse_free_games(data)
            summary.update(current=len(current), upcoming=len(upcoming))
            log(f'✅ 阶段 1 {"本地样例" if DRY else "官方商品"}结构核验：本周 {len(current)} 款，即将 {len(upcoming)} 款；耗时 {time.monotonic()-stage:.2f}s')
        except Exception:
            data_error = True
            log(f'❌ 阶段 1 查询失败或响应契约异常；耗时 {time.monotonic()-stage:.2f}s；不输出原始响应')
        stage = time.monotonic()
        if not data_error and not DRY and delivery_enabled and (current or upcoming):
            try:
                photo = build_image(current, upcoming)
                log('✅ 阶段 2 合成图片成功')
            except Exception:
                log('⚠️ 阶段 2 图片不可用，降级完整文字报告')
        else:
            log('⏭️ 阶段 2 图片处理跳过（断网预演、通知关闭、空列表或查询失败）')
        if not data_error and not DRY and not delivery_enabled:
            log('通知已关闭，以下为本地查询报告：\n' + build_text_report(current, upcoming))
        log(f'阶段 2 耗时 {time.monotonic()-stage:.2f}s')
    _ql_human_log.account_plan(lines)
    for index, line in enumerate(lines, 1):
        stage = time.monotonic()
        ok = False
        try:
            token, chat = parse_account(line)
            if data_error:
                raise ValueError('查询失败')
            log(f'账号 {index} / 阶段 3：参数格式有效；处理查询结果')
            if DRY:
                report = build_text_report(current, upcoming)
                assert '本地预演游戏' in report and '预演即将免费游戏' in report
                log(f'✅ 账号 {index} DRY_RUN_OK：解析本周/即将免费、北京时间、原价；模拟图片及文字推送，不联网')
            elif delivery_enabled:
                delivered = False
                if photo:
                    try:
                        telegram(token, chat, 'sendPhoto', f'🎮 Epic Games 每周免费游戏\n🆓 {len(current)} 款 | ⏳ {len(upcoming)} 款\n{datetime.now(TZ):%Y-%m-%d %H:%M}', photo)
                        delivered = True
                        log(f'✅ 账号 {index} Telegram 图片推送已确认')
                    except Exception:
                        log(f'⚠️ 账号 {index} 图片推送失败，降级文字')
                if not delivered:
                    for chunk in split_messages(build_text_report(current, upcoming)):
                        telegram(token, chat, 'sendMessage', chunk)
                    log(f'✅ 账号 {index} Telegram 文字推送已确认')
            else:
                log(f'⏭️ 账号 {index} 通知已关闭，保留本地查询报告')
            ok = True
        except Exception:
            log(f'❌ 账号 {index} 阶段 3 失败（参数、查询或 Telegram 确认失败）；凭据与响应已隐藏')
        summary['success' if ok else 'failed'] += 1
        log(f"账号 {index} 统计：总任务 1，成功 {int(ok and not DRY)}，已完成 0，跳过 {int(ok and DRY)}，"
            f"失败 {int(not ok)}；阶段 3 耗时 {time.monotonic()-stage:.2f}s")
    if config_error:
        summary['status'] = 'configuration-error'
    elif summary['failed']:
        summary['status'] = 'partial-failure' if summary['success'] else 'failure'
    else:
        summary['status'] = 'dry-run' if DRY else 'success'
    passed = summary['success'] if DRY else 0
    success = summary['success'] - passed
    summary['accountStatistics'] = {'total': summary['accounts'], 'success': success,
                                    'dryRunPassed': passed, 'failed': summary['failed']}
    summary['taskStatistics'] = {'total': summary['accounts'], 'success': success, 'alreadyComplete': 0,
                                 'skipped': passed, 'failed': summary['failed']}
    code = 1 if config_error or data_error or summary['failed'] else 0
    _ql_run_footer, _ = random_text(dry_run=DRY, timeout=3.0)
    summary['notification'] = notify_summary(summary, _ql_footer=_ql_run_footer)
    summary['elapsedSeconds'] = round(time.monotonic() - started, 3)
    summary['exitCode'] = code
    log('----------------------------------------')
    log(f"账号统计：总数 {summary['accounts']}，成功 {success}，预演通过 {passed}，失败 {summary['failed']}")
    log(f"子任务统计：总数 {summary['accounts']}，成功 {success}，已完成 0，跳过 {passed}，失败 {summary['failed']}")
    log(f"通知状态：{summary['notification']}；总耗时 {summary['elapsedSeconds']}s")
    log(f"完成时间 {datetime.now(TZ):%Y-%m-%d %H:%M:%S %z}；最终状态 {summary['status']}")
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return code


if __name__ == '__main__':
    sys.exit(main())
