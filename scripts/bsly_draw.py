#!/usr/bin/env python3
# name: 百事乐元抽奖
# cron: 23 0 * * *
# 来源: cloudcranes/some_scripts/bsly_draw.py
# 合并参考: qluser-alan/some_scripts/bsly_draw.py（同提交、同抽奖功能）
# 规范脚本标识: 28b170786df4dff2；发布路径: scripts/bsly_draw.py
# 上游提交: f62b50fe0a961ea8a8707682723b080c0a5d1142
# 许可: MIT（任务提供的 effectiveLicense；原文件无版权或许可声明）
"""百事乐元独立维护版。
bsly: 每行 token#User-Agent#账号备注；抓包本人授权的微信小程序
wx1a72addb7ee74f67 抽奖请求，读取 token 和 User-Agent 请求头。
备注自填，不能含 #；User-Agent 中的 # 会保留。禁止用 & 分隔账号。
BSLY_DRY_RUN=1: 完全断网预演（通知仅本地模拟）。
BSLY_ENABLE_DRAW=1: 明确允许消耗抽奖机会；默认关闭，关闭的实跑非零退出。
BSLY_MAX_DRAWS: 每账号最多请求次数，默认 1，范围 1..100。
上游没有 cron；维护版保留每天 09:00，用户应根据活动规则调整。
QINGLONG_NOTIFY 默认 1；0/false/no/off 关闭通知。QINGLONG_NOTIFY_DIR 可指定
青龙公共通知目录，支持 notify.py 和 sendNotify.js；失败不改变业务退出码。
参考来源不增加新的抽奖动作；原 GET、Token、User-Agent、Referer 和成功条件保留。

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
原文件及维护候选未提供版权人声明；保留来源归属，不推测版权人。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = '百事乐元抽奖'
_QL_LOG_MODE_VARS = ('BSLY_DRY_RUN',)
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


import importlib.util
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
import socket
import subprocess
import shutil

URL = 'https://pepcoinbhhpre.pepcoinbypepsico.com.cn/mp/draw'
REFERER = 'https://servicewechat.com/wx1a72addb7ee74f67/126/page-frame.html'
TITLE = '百事乐元抽奖'
DISABLED = {'0', 'false', 'no', 'off'}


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
    _ql_log_print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 不将 token 转发给重定向目标，也不重复执行有副作用的 GET。
        return None


def safe_text(value, secrets):
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return ''
    text = str(value)
    for secret in sorted((s for s in secrets if s), key=len, reverse=True):
        text = text.replace(secret, '[已脱敏]')
    text = re.sub(r'https?://\S+', '[链接已隐藏]', text)
    text = re.sub(r'(?i)(cookie|token|session|device|authorization|signature)\s*[:=]\s*\S+', '[敏感字段已隐藏]', text)
    text = re.sub(r'(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)', '[手机号已隐藏]', text)
    text = re.sub(r'[\x00-\x1f\x7f]', ' ', text)
    return text[:200]


def parse_account(line):
    token, remainder = line.split('#', 1)
    agent, label = remainder.rsplit('#', 1)
    if not token.strip() or not agent.strip() or not label.strip():
        raise ValueError('账号字段缺失')
    if any(c in token + agent for c in '\r\n'):
        raise ValueError('请求头格式无效')
    token.encode('latin-1')
    agent.encode('latin-1')
    return token, agent, label


def fetch_draw(token, agent):
    request = Request(URL, headers={'token': token, 'User-Agent': agent,
                                   'Referer': REFERER}, method='GET')
    with build_opener(NoRedirect()).open(request, timeout=15) as response:
        if response.status != 200:
            raise ValueError('HTTP 状态异常')
        payload = response.read(65537)
    if len(payload) > 65536:
        raise ValueError('响应过大')
    result = json.loads(payload)
    if not isinstance(result, dict):
        raise ValueError('响应结构异常')
    return result


def notify_summary(body, dry):
    if os.getenv('QINGLONG_NOTIFY', '1').lower().strip() in DISABLED:
        log('⏭️ 通知：全局开关已关闭')
        return 'disabled'
    if dry:
        log('⏭️ 通知：断网预演仅模拟脱敏摘要，不调用联网通知模块')
        log('通知摘要：' + body)
        return 'dry-run-local'
    # 通知桥接是青龙的可选集成，不是业务 HTTP 实现的依赖。
    python_paths = []
    try:
        found = importlib.util.find_spec('notify')
        if found and found.origin:
            python_paths.append(Path(found.origin))
    except Exception:
        pass
    directories = []
    directory = os.getenv('QINGLONG_NOTIFY_DIR')
    if directory:
        directories.append(Path(directory))
    directories.extend([Path('/ql/data/scripts'), Path('/ql/scripts')])
    python_paths.extend(path / 'notify.py' for path in directories)
    bridge = ('import importlib.util,json,sys; '
              's=importlib.util.spec_from_file_location("ql_notify",sys.argv[1]); '
              'm=importlib.util.module_from_spec(s); s.loader.exec_module(m); '
              'p=json.load(sys.stdin); m.send(p["title"],p["body"])')
    commands = [[sys.executable, '-c', bridge, str(path)]
                for path in dict.fromkeys(python_paths) if path.is_file()]
    node = shutil.which('node')
    if node:
        js_bridge = (
            'let s="";process.stdin.setEncoding("utf8");'
            'process.stdin.on("data",x=>s+=x);'
            'process.stdin.on("end",async()=>{try{'
            'const p=JSON.parse(s);const m=require(process.argv[1]);'
            'await m.sendNotify(p.title,p.body);'
            '}catch(e){process.exitCode=1;}});')
        commands.extend([node, '-e', js_bridge, str(path.resolve())]
                        for path in dict.fromkeys(d / 'sendNotify.js' for d in directories)
                        if path.is_file())
    payload = json.dumps({'title': TITLE, 'body': body})
    for command in commands:
        try:
            subprocess.run(command, input=payload, text=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=30, check=True)
            log('✅ 通知：摘要已提交青龙通知模块')
            return 'sent'
        except Exception:
            log('⚠️ 通知：桥接失败，尝试下一个可用公共通知模块')
    if commands:
        log('⚠️ 通知：发送失败，保留业务退出码')
        return 'failed'
    log('⚠️ 通知：未发现可用 notify.py 或 sendNotify.js，保留业务退出码')
    return 'unavailable'


class BusinessFailure(ValueError):
    """仅携带固定脱敏诊断，不携带服务端消息或原始响应。"""


def official_identity(value, secrets, key):
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return ''
    text = str(value)
    # 公开 UID 按官方值显示；名称字段仍排除手机号和嵌入的凭据。
    for secret in sorted((s for s in secrets if s), key=len, reverse=True):
        text = text.replace(secret, '[已脱敏]')
    if key != 'uid':
        text = re.sub(r'(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)', '[手机号已隐藏]', text)
    text = re.sub(r'(?i)(cookie|token|session|device|authorization|signature)\s*[:=]\s*\S+', '[敏感字段已隐藏]', text)
    return re.sub(r'[\x00-\x1f\x7f]', ' ', text)


def failure_reason(error):
    if isinstance(error, BusinessFailure):
        return str(error)
    if isinstance(error, HTTPError):
        return f'HTTP 状态异常（{error.code}）'
    if isinstance(error, (TimeoutError, socket.timeout)):
        return '请求超时'
    if isinstance(error, URLError):
        return '网络连接失败'
    if isinstance(error, (json.JSONDecodeError, UnicodeError)):
        return '响应不是有效 JSON'
    if isinstance(error, ValueError):
        return '响应结构或大小校验失败'
    return '请求执行异常'


def main():
    started = time.monotonic()
    dry = os.getenv('BSLY_DRY_RUN', '0').strip() == '1'
    lines = [s.strip() for s in os.getenv('bsly', '').splitlines() if s.strip()]
    log(f'========== {TITLE} ==========')
    log(f'开始时间：{datetime.now():%Y-%m-%d %H:%M:%S}；模式：{"断网预演" if dry else "实跑"}；账号数：{len(lines)}')
    config_errors = []
    try:
        limit = int(os.getenv('BSLY_MAX_DRAWS', '1'))
        if not 1 <= limit <= 100:
            raise ValueError()
    except ValueError:
        limit = 1
        config_errors.append('BSLY_MAX_DRAWS 必须为 1 至 100 的整数')
    if not lines:
        config_errors.append('缺少 bsly，每行应为 token#User-Agent#账号备注')
    if not dry and os.getenv('BSLY_ENABLE_DRAW', '0').strip() != '1':
        config_errors.append('抽奖未授权：请显式设置 BSLY_ENABLE_DRAW=1')
    for message in config_errors:
        log(f'❌ 配置错误：{message}')
    totals = dict(total=0, success=0, alreadyComplete=0, skipped=0, failed=0)
    account_success = 0
    _ql_human_log.account_plan(lines)
    for index, line in enumerate(lines, 1):
        account_started = time.monotonic()
        stats = dict(total=0, success=0, alreadyComplete=0, skipped=0, failed=0)
        log(f'账号[{index}] 阶段 1：参数校验')
        stage_started = time.monotonic()
        try:
            token, agent, label = parse_account(line)
        except (ValueError, UnicodeError):
            log(f'❌ 账号[{index}] 参数格式无效；耗时 {time.monotonic()-stage_started:.2f} 秒')
            stats.update(total=1, failed=1)
        else:
            log(f'✅ 账号[{index}] 参数校验通过；耗时 {time.monotonic()-stage_started:.2f} 秒')
            if config_errors:
                stats.update(total=1, failed=1)
                log(f'❌ 账号[{index}] 阶段 2：配置错误，未发送抽奖请求；耗时 0.00 秒')
            elif dry:
                stats.update(total=1, skipped=1)
                log(f'✅ DRY_RUN_OK 账号[{index}] 阶段 2：将最多抽奖 {limit} 次；未发送网络请求；耗时 0.00 秒')
            else:
                for attempt in range(1, limit + 1):
                    stats['total'] += 1
                    stage_started = time.monotonic()
                    log(f'账号[{index}] 阶段 {attempt+1}：抽奖 {attempt}/{limit}')
                    try:
                        result = fetch_draw(token, agent)
                        # 上游仅证明数字 code=0 为成功；500 不可假定为已完成。
                        if type(result.get('code')) is not int or result['code'] != 0:
                            raise BusinessFailure('业务码未确认成功；上游 code=500 也不能视为成功')
                        data = result.get('data')
                        if not isinstance(data, dict) or not isinstance(data.get('name'), str) or not data['name'].strip():
                            raise BusinessFailure('成功响应缺少有效奖品名称')
                        secrets = [token, agent]
                        for container in (result, data):
                            for key in ('nickname', 'username', 'displayName', 'uid'):
                                if container.get(key) is not None:
                                    log(f'账号[{index}] 官方身份 {key}：{official_identity(container[key], secrets, key)}')
                        log(f'✅ 抽奖成功：获得 {safe_text(data["name"], secrets)}；提示：{safe_text(data.get("remark", ""), secrets)}；耗时 {time.monotonic()-stage_started:.2f} 秒')
                        stats['success'] += 1
                    except Exception as error:
                        stats['failed'] += 1
                        log(f'❌ 账号[{index}] {failure_reason(error)}，停止该账号抽奖，不重试有副作用请求；耗时 {time.monotonic()-stage_started:.2f} 秒')
                        break
        account_ok = stats['failed'] == 0
        account_success += int(account_ok)
        for key in totals:
            totals[key] += stats[key]
        log(f'账号[{index}] 统计：总任务 {stats["total"]}，成功 {stats["success"]}，已完成 {stats["alreadyComplete"]}，跳过 {stats["skipped"]}，失败 {stats["failed"]}；耗时 {time.monotonic()-account_started:.2f} 秒')
    failed_accounts = len(lines) - account_success
    exit_code = int(bool(config_errors or failed_accounts))
    status = ('configuration-error' if config_errors else
              'partial-failure' if failed_accounts and account_success else
              'failure' if failed_accounts else 'dry-run' if dry else 'success')
    body = f'账号总数 {len(lines)}，成功数 {account_success}，失败数 {failed_accounts}；状态 {status}；子任务成功 {totals["success"]}，失败 {totals["failed"]}，跳过 {totals["skipped"]}'
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    notification = notify_summary((body + "\n" + _ql_run_footer), dry)
    log('----------------------------------------')
    log(body)
    log(f'子任务总数 {totals["total"]}，已完成 {totals["alreadyComplete"]}；通知状态 {notification}')
    log(f'完成时间：{datetime.now():%Y-%m-%d %H:%M:%S}；总耗时 {time.monotonic()-started:.2f} 秒；最终状态 {status}')
    _ql_log_print('TASK_SUMMARY=' + json.dumps(dict(task=TITLE, mode='dry-run' if dry else 'live',
          accounts=len(lines), success=account_success, failed=failed_accounts,
          tasks=totals, status=status, notification=notification, exitCode=exit_code), ensure_ascii=False))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
