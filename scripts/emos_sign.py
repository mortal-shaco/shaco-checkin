# -*- coding: utf-8 -*-
# name: EMOS 每日签到
# cron: 30 8 * * *
# SPDX-License-Identifier: MIT
# 来源：xlzs001/emos-loon-sign，python/emos_sign.py（MIT）
# https://github.com/xlzs001/emos-loon-sign
# 保留上游原始说明：混淆产物 · 源码不在本仓库，请勿手改
# 本维护版已展开实现；上面的说明仅保留为上游归属记录。
"""EMOS 独立签到任务（仅使用 Python 标准库）。

登录 https://emos.best，在浏览器开发者工具的网络面板中查看本人
/api/sign/check 或 /api/user 请求的 Authorization 请求头，复制 Bearer 后的完整
Token，保存到青龙环境变量 EMOS_TOKENS；每个非空行一个账号。不要分享抓包。
兼容单个/换行多账号变量 EMOS_TOKEN，EMOS_TOKENS 非空时优先。
EMOS_DRY_RUN=1：完全断网预演，凭据仅做本地格式检查，不声明真实签到成功。
EMOS_BASE：可选的首选地址，仅接受 https://emos.best 或 https://api.emos.best。
EMOS_LOCAL_TEXT：一言不可用时的本地签到文案（默认随机选择上游签到短句）。
QINGLONG_NOTIFY=auto/1/0：按选择列表通知/强制通知/关闭通知。
QINGLONG_NOTIFY_SCRIPTS：逗号、分号或空白分隔的目录相对路径、文件名通配符或
目录编号；设置为空则关闭自动选择，* 选择全部。默认未列入通知名单。
QINGLONG_NOTIFY_DIR：可选的青龙 notify.py 或 sendNotify.js 所在目录。
预演通知也调用可用的通知适配器，但在子进程中阻止联网和启动外部进程；
投递不可用或被阻止只记通知失败，不改变业务退出码。
上游未声明 cron；本版提供每天 08:30 的建议，可在青龙中按需修改。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = 'EMOS 每日签到'
_QL_LOG_MODE_VARS = ('EMOS_DRY_RUN',)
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


import datetime
import fnmatch
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


TITLE = "EMOS 每日签到"
CATALOG_ID = "8aba65e222e7eb74"
BASES = ("https://emos.best", "https://api.emos.best")
USER_AGENT = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) "
              "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 "
              "Mobile/15E148 Safari/604.1")
LOCAL_TEXTS = (
    "签到", "打卡", "今日份到", "来签个到", "顺手签到", "准点冒泡", "今天也在",
    "醒来签到", "梦里签到", "路过一下", "悄悄签到", "照常营业", "保持热爱",
    "平安喜乐", "万事顺意", "元气在线", "好运敲门", "认真生活", "慢慢变好",
    "继续发光", "今日达成", "任务完成", "签到打卡", "我又来了",
)
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
STATES = ("success", "alreadyComplete", "skipped", "failure")
ICONS = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️", "failure": "❌"}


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


def clock():
    return datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S%z")


def log(text):
    _ql_log_print("[{}] {}".format(time.strftime("%H:%M:%S"), text), flush=True)


def clean_identity(value, tokens):
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return ""
    value = str(value)
    if any(token and token in value for token in tokens):
        return ""
    # 非凭据公开名称完整保留；手机号和控制字符不能进入日志。
    value = re.sub(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", value)
    return "".join(c if c.isprintable() else " " for c in value)


def valid_token(token):
    # 单行只有一个不透明 Token，不猜测或拆分其内部字段。
    return bool(token) and not any(c.isspace() or ord(c) < 32 or ord(c) > 126 for c in token) \
        and not any(c in token for c in ",;")


def get_bases():
    configured = os.environ.get("EMOS_BASE", "").strip().rstrip("/")
    if configured and configured not in BASES:
        raise SafeError("EMOS_BASE 仅允许已知的两个 HTTPS 服务域名，避免向其他地址发送凭据")
    return tuple(dict.fromkeys(((configured,) if configured else ()) + BASES))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 禁止携带 Authorization 跟随跳转，也禁止文本供应商跳转至非 HTTPS 地址。
        return None


class Http:
    def __init__(self, bases, dry_run=False):
        self.bases = bases
        self.dry_run = dry_run
        # 不采纳环境代理，避免凭据被不明代理收集；TLS 保持标准库验证。
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(self, url, method="GET", token=None, timeout=20, limit=65536):
        if self.dry_run:
            raise SafeError("断网预演禁止 HTTP 请求")
        headers = {"Accept": "application/json, text/plain, */*", "User-Agent": USER_AGENT}
        if token is not None:
            parsed = urllib.parse.urlsplit(url)
            if parsed.scheme != "https" or parsed.netloc not in ("emos.best", "api.emos.best"):
                raise SafeError("拒绝向非可信地址发送凭据")
            headers.update({"Authorization": "Bearer " + token, "Referer": "https://emos.best/"})
        request = urllib.request.Request(url, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=timeout) as response:
                status, raw = response.status, response.read(limit + 1)
        except urllib.error.HTTPError as error:
            status = error.code
            # 不读取错误页：服务端可能回显凭据或其他隐私。
            error.close()
            return status, None
        except Exception:
            raise SafeError("网络、超时或 TLS 校验失败") from None
        if len(raw) > limit:
            raise SafeError("响应超过大小限制")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeError):
            payload = None
        return status, payload

    def api(self, method, path, token):
        for index, base in enumerate(self.bases):
            try:
                return self.request(base + path, method=method, token=token)
            except SafeError:
                if method != "GET" or index == len(self.bases) - 1:
                    # 写请求结果不确定时不能盲目重放，调用者随后跨域名复核状态。
                    raise
                log("备用域名：主域名读取失败，尝试下一可信域名")
        raise SafeError("所有可信域名均不可用")


def checked_state(http, token):
    status, payload = http.api("GET", "/api/sign/check", token)
    if status in (401, 403):
        raise SafeError("凭据无效或没有访问权限，请重新获取 Token")
    if status != 200:
        raise SafeError("签到状态查询失败（HTTP {}）".format(status))
    if not isinstance(payload, dict) or type(payload.get("is_sign")) is not bool:
        raise SafeError("签到状态响应缺少布尔字段 is_sign，停止写入")
    if payload.get("success") is False or payload.get("error"):
        raise SafeError("签到状态接口返回业务失败，停止写入")
    return payload["is_sign"]


def published_text(http):
    del http  # 文案请求独立于业务会话
    override = " ".join(os.environ.get("EMOS_LOCAL_TEXT", "").split())
    text, error = random_text([override] if 0 < len(override) <= 280 else LOCAL_TEXTS)
    return text, "一言不可用，使用本地签到文案" if error else "使用一言文案，保留作者和作品署名"



class Account:
    def __init__(self, number):
        self.number = number
        self.started = time.monotonic()
        self.stats = dict.fromkeys(STATES, 0)
        self.status = "failure"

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
            log("账号 {} · 阶段 {} {}：{} {}（{:.2f}秒）".format(
                self.number, number, name, ICONS[state], detail, time.monotonic() - started))

    def skip(self, number, name, reason):
        self.stage(number, name, lambda: ("skipped", reason, None))

    def finish(self):
        log("账号 {} 统计：总任务 {}，成功 {}，已完成 {}，跳过 {}，失败 {}，耗时 {:.2f}秒；状态 {}".format(
            self.number, sum(self.stats.values()), self.stats["success"], self.stats["alreadyComplete"],
            self.stats["skipped"], self.stats["failure"], time.monotonic() - self.started, self.status))


def run_account(account, token, tokens, http, dry_run):
    def parameter_check():
        if not valid_token(token):
            raise SafeError("Token 格式错误；每个非空行只填写一个完整 Token，不加 Bearer 前缀")
        return "success", "凭据本地格式检查通过，内容不输出", None

    account.stage(1, "参数检查", parameter_check)
    if dry_run:
        for number, name in ((2, "公开身份查询"), (3, "签到状态查询"),
                             (4, "获取签到文案"), (5, "执行并复核签到")):
            account.skip(number, name, "断网预演：不请求账号、文本供应商或签到接口")
        account.status = "dry-run"
        log("账号 {}：断网预演通过；未验证真实身份、凭据或业务结果".format(account.number))
        return

    def identity():
        try:
            status, payload = http.api("GET", "/api/user", token)
            if status != 200 or not isinstance(payload, dict):
                return "skipped", "公开身份暂不可用，继续独立核验签到", None
            user = payload.get("data") if isinstance(payload.get("data"), dict) else payload
            for key in ("username", "name", "user_id", "nickname", "display_name", "uid"):
                value = clean_identity(user.get(key), tokens)
                if value:
                    return "success", "公开账号身份：" + value, None
            return "skipped", "接口未提供可显示的公开身份，使用账号序号", None
        except SafeError:
            return "skipped", "公开身份查询不可用，继续独立核验签到", None

    account.stage(2, "公开身份查询", identity)

    def check():
        signed = checked_state(http, token)
        return ("alreadyComplete" if signed else "success",
                "今日已签到（已核实）" if signed else "今日尚未签到，允许执行一次签到", signed)

    signed = account.stage(3, "签到状态查询", check)
    if signed:
        account.skip(4, "获取签到文案", "今日已完成，无需文案")
        account.skip(5, "执行并复核签到", "保留已核实状态，不重复写入")
        account.status = "alreadyComplete"
        return

    def content():
        text, detail = published_text(http)
        return "success", detail, text

    text = account.stage(4, "获取签到文案", content)

    def sign():
        payload, status = None, None
        try:
            status, payload = http.api("PUT", "/api/user/sign?content=" + urllib.parse.quote(text, safe=""), token)
        except SafeError:
            log("账号 {}：签到请求结果不确定，不重放写请求，开始只读复核".format(account.number))
        if status in (401, 403):
            raise SafeError("签到凭据无效或没有访问权限")
        if status is not None:
            log("账号 {}：签到请求 HTTP {}；以状态复核确认业务结果".format(account.number, status))
        # 200、409、429 以及异常结果均不能直接算成功；必须重新读取 is_sign。
        if not checked_state(http, token):
            raise SafeError("签到后复核仍未签到；限流、冲突或 HTTP 200 均不能替代业务成功")
        metrics = []
        if status == 200 and isinstance(payload, dict) and payload.get("success") is not False and not payload.get("error"):
            for key, label in (("earn_point", "获得积分"), ("continuous_days", "连续天数"), ("sign_index", "签到排名")):
                value = payload.get(key)
                # 只输出这些预期的数值字段，永不打印任意响应字符串。
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    if abs(value) < 10 ** 15:
                        metrics.append("{} {}".format(label, value))
                elif isinstance(value, str) and re.fullmatch(r"\d{1,12}(?:\.\d{1,4})?", value):
                    metrics.append("{} {}".format(label, value))
        detail = "签到成功（已复核）" if status == 200 else "今日已签到（已核实）"
        if metrics:
            detail += "；" + "，".join(metrics)
        return "success" if status == 200 else "alreadyComplete", detail, None

    account.stage(5, "执行并复核签到", sign)
    account.status = "success" if account.stats["alreadyComplete"] == 0 else "alreadyComplete"


# 通知在隔离子进程执行，抑制第三方适配器的输出及异常细节。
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
    identities = {CATALOG_ID, script.name, "emos_sign.py", "candidate.py", "python/emos_sign.py"}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            identities.add(script.relative_to(root).as_posix())
        except ValueError:
            pass
    enabled = any(selector and any(fnmatch.fnmatchcase(identity, selector) for identity in identities)
                  for selector in selectors)
    return enabled, "已匹配通知选择列表" if enabled else "默认仅通知名单内脚本，本任务未被选择"


def notify(body, dry_run):
    enabled, reason = notification_enabled()
    if not enabled:
        log("通知：⏭️ " + reason)
        return "disabled"
    specification = {"title": TITLE, "body": body, "dry_run": dry_run,
                     "directory": str(Path(__file__).resolve().parent), "path": None}
    paths = []
    directory = os.environ.get("QINGLONG_NOTIFY_DIR", "").strip()
    if directory:
        paths.append(Path(directory).expanduser())
    paths.extend((Path("/ql/data/scripts"), Path("/ql/scripts")))
    adapters = [("python", None)]
    adapters.extend(("python", directory / "notify.py") for directory in paths if (directory / "notify.py").is_file())
    node = shutil.which("node")
    if node:
        adapters.extend(("javascript", directory / "sendNotify.js") for directory in paths if (directory / "sendNotify.js").is_file())
    for kind, path in adapters:
        specification["path"] = str(path.resolve()) if path is not None else None
        command = [sys.executable, "-c", PY_NOTIFY_RUNNER] if kind == "python" else [node, "-e", JS_NOTIFY_RUNNER]
        try:
            result = subprocess.run(command, input=json.dumps(specification, ensure_ascii=False), text=True,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, check=False)
            if result.returncode == 0:
                log("通知：✅ 脱敏总结已交给青龙适配器" + ("（断网保护启用）" if dry_run else ""))
                return "sent"
        except Exception:
            pass
    log("通知：⚠️ 青龙适配器不可用、投递失败或被断网保护阻止；保留业务退出码")
    return "unavailable-or-failed"


def main():
    started = time.monotonic()
    started_at = clock()
    raw = os.environ.get("EMOS_TOKENS", "")
    if not raw.strip():
        raw = os.environ.get("EMOS_TOKEN", "")
    tokens = list(dict.fromkeys(line.strip() for line in raw.splitlines() if line.strip()))
    dry_setting = os.environ.get("EMOS_DRY_RUN", "0").strip().lower()
    dry_run = dry_setting in TRUE_VALUES
    log("========== {} ==========".format(TITLE))
    log("开始时间：{}；运行模式：{}；账号数：{}".format(started_at, "断网预演" if dry_run else "真实执行", len(tokens)))
    accounts = []
    config_error = None
    try:
        if dry_setting not in TRUE_VALUES | FALSE_VALUES:
            raise SafeError("EMOS_DRY_RUN 配置无效，停止执行")
        if not tokens:
            raise SafeError("未配置 EMOS_TOKENS，请在青龙环境变量中按每个非空行一个账号填写 Token")
        http = Http(get_bases(), dry_run=dry_run)
    except SafeError as error:
        config_error = str(error)
        log("阶段 0 参数配置：❌ " + config_error)
    if config_error is None:
        _ql_human_log.account_plan(tokens)
        for number, token in enumerate(tokens, 1):
            account = Account(number)
            accounts.append(account)
            try:
                run_account(account, token, tokens, http, dry_run)
            except SafeError:
                # 阶段日志已有脱敏原因；不影响后续账号。
                account.status = "failure"
            except Exception:
                account.status = "failure"
                log("账号 {}：❌ 未预期的本地错误，详情已抑制".format(number))
            finally:
                account.finish()
            if not dry_run and number != len(tokens):
                time.sleep(1)
    counts = {state: sum(a.status == state for a in accounts)
              for state in ("success", "alreadyComplete", "failure", "dry-run")}
    succeeded = counts["success"] + counts["alreadyComplete"]
    failed = len(tokens) if config_error else counts["failure"]
    exit_code = 1 if config_error or failed else 0
    status = ("configuration-error" if config_error else "partial-failure" if failed and (succeeded or counts["dry-run"])
              else "failure" if failed else "dry-run" if dry_run else "success")
    tasks = {key: sum(account.stats[key] for account in accounts) for key in STATES}
    body = "状态：{}；账号总数：{}；成功数：{}；失败数：{}；预演数：{}；配置错误：{}。".format(
        status, len(tokens), succeeded, failed, counts["dry-run"], "是" if config_error else "否")
    log("阶段 6 通知：开始")
    notification_started = time.monotonic()
    footer, _ = random_text(dry_run=dry_run or status == "configuration-error", timeout=3.0)
    try:
        notification = notify(f"{body}\n{footer}", dry_run)
    except Exception:
        notification = "unavailable-or-failed"
        log("通知：⚠️ 适配器发现或调用失败；保留业务退出码")
    log("阶段 6 通知：结束（{:.2f}秒）".format(time.monotonic() - notification_started))
    finished_at = clock()
    elapsed = round(time.monotonic() - started, 2)
    log("--------------------------------------------------------")
    log("任务统计：账号 {}，成功 {}（含已完成 {}），失败 {}，预演 {}".format(
        len(tokens), succeeded, counts["alreadyComplete"], failed, counts["dry-run"]))
    log("子任务统计：总数 {}，成功 {}，已完成 {}，跳过 {}，失败 {}".format(
        sum(tasks.values()), tasks["success"], tasks["alreadyComplete"], tasks["skipped"], tasks["failure"]))
    log("完成时间：{}；总耗时 {:.2f}秒；通知状态 {}；最终状态 {}".format(finished_at, elapsed, notification, status))
    _ql_log_print("TASK_SUMMARY=" + json.dumps({
        "task": TITLE, "mode": "dry-run" if dry_run else "live", "status": status,
        "accounts": len(tokens), "success": succeeded, "alreadyComplete": counts["alreadyComplete"],
        "failure": failed, "dryRun": counts["dry-run"], "configurationError": bool(config_error),
        "tasks": tasks, "notification": notification, "startTime": started_at, "finishTime": finished_at,
        "durationSeconds": elapsed, "exitCode": exit_code,
    }, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
