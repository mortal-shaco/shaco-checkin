#!/usr/bin/env python3
# name: 机场面板每日签到
# cron: 45 2 * * *
# 上游：kerncoola/JC_CheckIn，JC_CheckIn.py
# 原始提交：71362b20abdad2711ddc2e4321ef33b3ebcc64c5；许可证：MIT
# 原始文件未附版权声明或许可证正文。保留上述来源及许可证归属。
# MIT License
# Copyright (c) kerncoola/JC_CheckIn contributors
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
"""独立 SSPanel 风格机场签到脚本（Python 标准库，无需安装依赖）。

BASE_URL：自己使用的机场面板 HTTPS 根地址，不含 /auth/login 或 /user。
JC_ACCOUNTS：每个非空行一个 邮箱|密码，仅按首个 | 分割，密码中的 | 保留。
凭据取自本人注册的账号；仅支持邮箱及密码登录，验证码/二步验证会失败。
单账号兼容 EMAIL、PASSWORD；JC_ACCOUNTS 设置后优先使用，禁止混合分隔账号。
JC_DRY_RUN=1：断网预演，不登录、不签到、不推送，青龙通知在禁网子进程中尝试。
QINGLONG_NOTIFY 默认 1；0/false/no/off 关闭通知。QINGLONG_NOTIFY_DIR 可指定
notify.py 所在目录。JC_PUSHPLUS=1 且 SCKEY 非空时额外发送 HTTPS PushPlus 通知，
SCKEY 为本人 PushPlus 控制台 token；默认关闭，避免未经选择向第三方发送内容。
推荐每天 08:00 执行一次；原始源码没有 cron，用户可调整面板定时规则。
仅 ret=1（或 JSON true）视为成功；未知/已签到但 ret 非成功均失败闭合。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = '机场面板每日签到'
_QL_LOG_MODE_VARS = ('JC_DRY_RUN',)
_QL_LOG_SCHEMA = (('stages',), ('',), ('accountCount',))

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
import http.cookiejar
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

TITLE = "机场面板每日签到"
DISABLED = {"0", "false", "no", "off"}
ENABLED = {"1", "true", "yes", "on"}
TIMEOUT = 15
MAX_BYTES = 1024 * 1024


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


def stamp():
    return datetime.now().strftime("%H:%M:%S")


def log(message):
    _ql_log_print(f"[{stamp()}] {message}", flush=True)


def enabled(name, default="0"):
    value = os.getenv(name, default).strip().lower()
    if value not in ENABLED | DISABLED:
        raise ValueError(f"{name} 必须为 1/0、true/false、yes/no 或 on/off")
    return value in ENABLED


def configuration():
    base = os.getenv("BASE_URL", "").strip().rstrip("/")
    parsed = urllib.parse.urlsplit(base)
    try:
        parsed.port
    except ValueError:
        raise ValueError("BASE_URL 端口无效") from None
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username
            or parsed.password or parsed.query or parsed.fragment
            or any(c.isspace() for c in base)):
        raise ValueError("BASE_URL 必须是无凭据、查询参数或片段的 HTTPS 面板根地址")
    lines = [s for s in os.getenv("JC_ACCOUNTS", "").splitlines() if s.strip()]
    accounts = []
    if lines:
        for index, line in enumerate(lines, 1):
            email, sep, password = line.partition("|")
            accounts.append((email.strip(), password if sep else ""))
    else:
        email, password = os.getenv("EMAIL", "").strip(), os.getenv("PASSWORD", "")
        if not email or not password:
            raise ValueError("请设置 JC_ACCOUNTS，或兼容单账号 EMAIL 和 PASSWORD")
        accounts.append((email, password))
    pushplus = enabled("JC_PUSHPLUS")
    if pushplus and not os.getenv("SCKEY", "").strip():
        raise ValueError("开启 JC_PUSHPLUS 时必须设置 SCKEY")
    return base, accounts, pushplus


class SafeError(Exception):
    """仅包含可公开的固定错误信息。"""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise SafeError("接口发生重定向，请核对面板根地址；未向重定向地址发送凭据")


class HTTP:
    def __init__(self):
        jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(jar), NoRedirect())

    def request(self, url, fields=None, referer=None, expect_json=True):
        headers = {"User-Agent": "Mozilla/5.0 Qinglong-JC-CheckIn/1.0"}
        data = None
        if fields is not None:
            data = urllib.parse.urlencode(fields).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
        if referer:
            headers["Referer"] = referer
        req = urllib.request.Request(url, data=data, headers=headers)
        try:
            with self.opener.open(req, timeout=TIMEOUT) as response:
                if response.status != 200:
                    raise SafeError("HTTP 状态不符合预期")
                raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise SafeError("响应超出大小限制")
            if not expect_json:
                return None
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise SafeError("接口响应不是 JSON 对象")
            return payload
        except SafeError:
            raise
        except urllib.error.HTTPError as error:
            raise SafeError(f"HTTP 请求失败（状态 {error.code}）") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise SafeError("网络、超时或证书校验失败") from None
        except (ValueError, UnicodeError):
            raise SafeError("接口返回无效 JSON") from None


def verify(payload, stage):
    # 上游 checkin 接口属于 SSPanel 的 ret/msg 契约；不凭文案或 HTTP 200 判成功。
    result = payload.get("ret")
    if result is True or type(result) is int and result == 1:
        return
    raise SafeError(f"{stage}业务未确认成功（ret 非 1/true）；请核对凭据及面板接口")


def show_identity(payload, credentials):
    # 只读白名单字段；不打印 msg、响应、手机号、邮箱或会话字段。
    containers = [payload]
    for key in ("user", "data"):
        if isinstance(payload.get(key), dict):
            containers.append(payload[key])
    for container in containers:
        for key in ("nickname", "username", "display_name", "displayName", "uid"):
            value = container.get(key)
            if not isinstance(value, (str, int)) or isinstance(value, bool):
                continue
            value = str(value)
            if (not value or any(secret and secret in value for secret in credentials)
                    or "@" in value or re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", value)
                    or any(ord(c) < 32 or ord(c) == 127 for c in value)):
                continue
            log(f"官方账号身份（{key}）：{value}")
            return


def run_account(index, base, credentials, dry):
    started = time.monotonic()
    stats = {"total": 3, "success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0}
    log(f"账号 {index} 开始")
    client = None
    steps = ("初始化面板会话", "登录账号", "每日签到")
    for stage, title in enumerate(steps, 1):
        tick = time.monotonic()
        log(f"账号 {index} 阶段 {stage}/3：{title}")
        try:
            if stage == 1:
                if (not re.fullmatch(r"[^\s@]+@[^\s@]+", credentials[0])
                        or not credentials[1]):
                    raise SafeError("账号配置无效：每行须为有效邮箱|非空密码；其他账号继续执行")
                if not dry:
                    client = HTTP()
            if dry:
                stats["skipped"] += 1
                log(f"⏭️ 断网预演：{title}请求已模拟；耗时 {time.monotonic() - tick:.2f} 秒")
                continue
            if stage == 1:
                client.request(base, expect_json=False)
            elif stage == 2:
                payload = client.request(base + "/auth/login", {
                    "email": credentials[0], "passwd": credentials[1], "code": ""})
                verify(payload, "登录")
                show_identity(payload, credentials)
            else:
                payload = client.request(base + "/user/checkin", {}, base + "/user")
                verify(payload, "签到")
                show_identity(payload, credentials)
            stats["success"] += 1
            log(f"✅ {title}成功；耗时 {time.monotonic() - tick:.2f} 秒")
        except Exception as error:
            stats["failed"] += 1
            stats["skipped"] += 3 - stage
            message = str(error) if isinstance(error, SafeError) else "请求处理失败，异常详情已隐藏"
            log(f"❌ {message}；耗时 {time.monotonic() - tick:.2f} 秒")
            if stage < 3:
                log(f"⏭️ 后续 {3 - stage} 个阶段因前置失败跳过")
            break
    stats["seconds"] = round(time.monotonic() - started, 2)
    log(f"账号 {index} 统计：总任务 {stats['total']}，成功 {stats['success']}，"
        f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，"
        f"失败 {stats['failed']}，耗时 {stats['seconds']:.2f} 秒")
    return stats


def notification_worker():
    """隔离第三方通知输出；断网模式同时禁用套接字及外部程序启动。"""
    title, body, dry = json.loads(sys.stdin.read())
    if dry:
        import socket
        def deny(*args, **kwargs):
            raise RuntimeError("断网预演禁止网络和外部程序")
        socket.socket = deny
        socket.create_connection = deny
        for key in ("getaddrinfo", "gethostbyname", "gethostbyname_ex", "gethostbyaddr"):
            setattr(socket, key, deny)
        subprocess.Popen = deny
        os.system = deny
        for key in ("posix_spawn", "posix_spawnp", "fork", "execv", "execve", "spawnv", "spawnve"):
            if hasattr(os, key):
                setattr(os, key, deny)
    paths = []
    directory = os.getenv("QINGLONG_NOTIFY_DIR", "")
    if directory:
        paths.append(os.path.join(directory, "notify.py"))
    paths.extend(["/ql/data/scripts/notify.py", "/ql/scripts/notify.py"])
    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
        try:
            spec = importlib.util.find_spec("notify")
            if spec is None:
                path = next((p for p in paths if os.path.isfile(p)), None)
                if path:
                    spec = importlib.util.spec_from_file_location("notify", path)
            if spec is None or spec.loader is None:
                return 2
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.send(title, body)
            return 0
        except BaseException:
            return 3


def notify(body, dry, pushplus):
    if os.getenv("QINGLONG_NOTIFY", "1").strip().lower() in DISABLED:
        log("⏭️ 通知已由 QINGLONG_NOTIFY 关闭")
        return "disabled"
    result = "unavailable"
    try:
        worker = subprocess.run([sys.executable, os.path.abspath(__file__), "--notify-worker"],
                                input=json.dumps([TITLE, body, dry]), text=True,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=12)
        result = "sent" if worker.returncode == 0 else "unavailable"
    except (OSError, subprocess.TimeoutExpired):
        result = "failed"
    log("✅ 青龙通知已提交" if result == "sent" else
        "⚠️ 青龙通知不可用或发送失败，保留业务退出码" + ("（预演禁网）" if dry else ""))
    if pushplus:
        if dry:
            log("⏭️ 断网预演：HTTPS PushPlus 推送已模拟")
        else:
            try:
                payload = HTTP().request("https://www.pushplus.plus/send", {
                    "token": os.environ["SCKEY"], "title": TITLE, "content": body})
                if type(payload.get("code")) is not int or payload["code"] != 200:
                    raise SafeError("推送业务未确认成功")
                log("✅ HTTPS PushPlus 推送已提交")
            except Exception:
                log("⚠️ HTTPS PushPlus 推送失败，保留业务退出码")
    return result


def main():
    started = time.monotonic()
    start = datetime.now().isoformat(timespec="seconds")
    log(f"========== {TITLE} ==========")
    log(f"🚀 开始时间：{start}")
    dry = False
    accounts = []
    results = []
    pushplus = False
    config_error = False
    try:
        dry = enabled("JC_DRY_RUN")
        log("运行模式：断网预演" if dry else "运行模式：正式签到")
        log("阶段 1：校验配置")
        base, accounts, pushplus = configuration()
        log(f"账号总数：{len(accounts)}")
        _ql_human_log.account_plan(accounts)
        for index, credentials in enumerate(accounts, 1):
            results.append(run_account(index, base, credentials, dry))
    except Exception as error:
        config_error = True
        log("❌ 配置错误：" + (str(error) if isinstance(error, ValueError) else "配置处理失败"))
        log(f"账号总数：{len(accounts)}")
    failures = sum(bool(item["failed"]) for item in results)
    successes = len(results) - failures
    status = ("configuration-error" if config_error else "partial-failure" if failures and successes
              else "failure" if failures else "dry-run" if dry else "success")
    code = 1 if config_error or failures else 0
    body = (f"状态：{status}；账号总数：{len(accounts)}；"
            f"成功数：{0 if dry else successes}；失败数：{failures}；"
            f"预演账号数：{successes if dry else 0}；配置错误：{int(config_error)}")
    log("阶段 2：发送脱敏通知")
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    notification = notify((body + "\n" + _ql_run_footer), dry, pushplus)
    finish = datetime.now().isoformat(timespec="seconds")
    task_stats = {key: sum(item[key] for item in results)
                  for key in ("total", "success", "alreadyComplete", "skipped", "failed")}
    log("----------------------------------------")
    log(body)
    log(f"子任务统计：总数 {task_stats['total']}，成功 {task_stats['success']}，"
        f"已完成 {task_stats['alreadyComplete']}，跳过 {task_stats['skipped']}，失败 {task_stats['failed']}")
    log(f"完成时间：{finish}；总耗时：{time.monotonic() - started:.2f} 秒；通知状态：{notification}")
    log(f"最终状态：{status}；退出码：{code}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps({
        "task": TITLE, "status": status, "mode": "dry-run" if dry else "live",
        "accountCount": len(accounts), "successCount": 0 if dry else successes,
        "failureCount": failures, "dryRunCount": successes if dry else 0,
        "configurationError": config_error, "stages": task_stats,
        "accounts": results, "notification": notification, "startTime": start,
        "finishTime": finish, "seconds": round(time.monotonic() - started, 2),
        "exitCode": code}, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return code


if __name__ == "__main__":
    if sys.argv[1:] == ["--notify-worker"]:
        sys.exit(notification_worker())
    sys.exit(main())
