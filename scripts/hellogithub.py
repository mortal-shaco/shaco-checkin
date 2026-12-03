#!/usr/bin/env python3
# name: HelloGitHub月刊提醒
# cron: 31 8 1 * *
# new Env("HelloGitHub月刊提醒")
# HelloGitHub 月刊更新提醒
# 每月运行一次，检查并发送最新月刊内容。
# 支持分多条消息发送完整内容，基于字符长度分段。
# 来源：CN-Grace/QinglongScripts / HelloGithub.py
# 上游提交：a40a2b080e0160bd8e0b0b807081115537b87153
# 许可：MIT。保留上游署名；上游文件未包含独立版权声明。
# MIT License
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
"""公开月刊提醒，无需 HelloGitHub 账号或凭据。
必填 HELLOGITHUB_STATE_FILE：持久化 JSON 文件的绝对路径，可沿用旧版
脚本目录/config/.hellogithub_bot_state.json（保留 last_sent_volume）。
分段提醒中断后，使用同一状态文件保存的公开正文从未提交的页继续。
青龙通知渠道在 notify.py 中配置；QINGLONG_NOTIFY_DIR 可指定其所在目录。
HELLOGITHUB_DRY_RUN=1：仅使用内置公开模拟数据，不联网、不发通知、不写状态。
QINGLONG_NOTIFY=0：禁用通知；有新刊时无法完成提醒，退出非零且不推进期号。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = 'HelloGitHub月刊提醒'
_QL_LOG_MODE_VARS = ('HELLOGITHUB_DRY_RUN',)
_QL_LOG_SCHEMA = (('steps',), ('',), ('accounts',))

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


from contextlib import contextmanager
import fcntl
import hashlib
import importlib.util
import json
import os
import re
import sys
import tempfile
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List
from urllib.request import Request, urlopen

PERIODICAL_API = "https://abroad.hellogithub.com/v1/periodical/"
PERIODICAL_PAGE_URL = "https://hellogithub.com/periodical"
MAX_MESSAGE_LENGTH = 3900
SOURCE_SHA256 = "5dda3eca4213ee9669c3436dd206a270fe1484a39f74e010af37d1f96f150abd"
CHECKPOINT_VERSION = 1
DRY = os.environ.get("HELLOGITHUB_DRY_RUN", "0").lower() in {"1", "true", "yes", "on"}

def now():
    return datetime.now(timezone(timedelta(hours=8)))

def log(message):
    _ql_log_print(f"[{now():%H:%M:%S}] {message}", flush=True)

def log_info(message):
    log(message)

class TaskError(Exception):
    pass

def fetch(url, as_json=True):
    if DRY:
        raise TaskError("预演禁止 HTTP 请求")
    try:
        req = Request(url, headers={"User-Agent": "HelloGitHub-Qinglong/1.0", "Accept": "application/json" if as_json else "text/html"})
        with urlopen(req, timeout=10) as resp:
            if resp.status != 200 or not resp.geturl().startswith("https://"):
                raise TaskError("HTTP 状态或重定向不符合要求")
            body = resp.read(4 * 1024 * 1024 + 1)
        if len(body) > 4 * 1024 * 1024:
            raise TaskError("响应超过大小限制")
        text = body.decode("utf-8")
        return json.loads(text) if as_json else text
    except TaskError:
        raise
    except Exception:
        raise TaskError("HTTP 请求失败或响应格式无效") from None

def latest_info():
    data = fetch(PERIODICAL_API)
    try:
        if data.get("success") is not True:
            raise ValueError()
        latest = data["volumes"][0]
        num = latest["num"]
        lastmod = latest["lastmod"]
        if type(num) is not int or num <= 0 or not isinstance(lastmod, str) or not lastmod:
            raise ValueError()
        return num, lastmod
    except Exception:
        raise TaskError("月刊接口未明确成功或期号字段无效") from None

def get_content(num):
    html = fetch(PERIODICAL_PAGE_URL, False)
    match = re.search(r'<script\b(?=[^>]*\bid=[\'"]__NEXT_DATA__[\'"])[^>]*>(.*?)</script>', html, re.S)
    try:
        build_id = json.loads(match.group(1))["buildId"] if match else None
        if not isinstance(build_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", build_id):
            raise ValueError()
        data = fetch(f"https://hellogithub.com/_next/data/{build_id}/zh/periodical/volume/{num}.json")
        props = data["pageProps"]
        volume = props.get("volumeData") or props.get("volume")
        categories = []
        for cat in volume["data"]:
            items = []
            for item in cat["items"]:
                project = {"full_name": item.get("full_name", "未知项目"), "description": item.get("description", "暂无描述"),
                           "github_url": item.get("github_url", ""), "language": item.get("lang", ""), "homepage": item.get("homepage", "")}
                for key in ("stars", "forks", "watch"):
                    project[key] = int(item.get(key, 0) or 0)
                if any(not isinstance(value, str) for key, value in project.items() if key not in {"stars", "forks", "watch"}):
                    raise ValueError()
                items.append(project)
            if items:
                categories.append({"category_name": cat.get("category_name", "未分类"), "items": items})
        if not categories:
            raise ValueError()
        return {"title": volume.get("title", f"HelloGitHub 第 {num} 期"), "description": volume.get("desc", ""),
                "categories": categories, "total_items": sum(len(cat["items"]) for cat in categories), "volume_num": num}
    except TaskError:
        raise
    except Exception:
        raise TaskError("月刊页面或项目内容字段无效，未更新状态") from None

def format_project_info(project: Dict, project_num: int, total_projects: int) -> str:
    name = project["full_name"]
    desc = project["description"]
    stars, forks, watch = project["stars"], project["forks"], project["watch"]
    lang = project["language"]
    github_url = project["github_url"]
    lines = [f"  {project_num}/{total_projects}. 【{name}】"]
    if lang:
        lines.append(f"     语言: {lang}")
    lines.append(f"     描述: {desc}")
    stats = []
    if stars > 0: stats.append(f"⭐ {stars}")
    if forks > 0: stats.append(f"🔀 {forks}")
    if watch > 0: stats.append(f"👀 {watch}")
    if stats:
        lines.append(f"     数据: {' | '.join(stats)}")
    if github_url:
        lines.append(f"     链接: {github_url}")
    lines.append("")
    return "\n".join(lines)


def format_category_header(category: Dict, category_num: int, total_categories: int) -> str:
    category_name = category["category_name"]
    items = category["items"]
    return f"\n🎯 {category_num}/{total_categories}. {category_name} ({len(items)} 个项目)\n"


def calculate_message_count(total_chars: int, max_length: int = MAX_MESSAGE_LENGTH) -> int:
    """计算消息条数：向上取整，小数位>0.7则+1"""
    ratio = total_chars / max_length
    integer_part = int(ratio)
    decimal_part = ratio - integer_part

    if decimal_part == 0:
        return integer_part
    elif decimal_part > 0.7:
        return integer_part + 2  # 向上取整 + 1
    else:
        return integer_part + 1  # 向上取整


def build_header(title: str, desc: str, volume_num: int, total_items: int, total_categories: int, pub_date: str) -> str:
    """构建月刊信息"""
    header = f"🚀 {title}\n"
    if desc:
        header += f"📝 {desc}\n"
    header += f"📅 发布时间: {pub_date}\n🔢 期号: 第 {volume_num} 期\n📚 项目总数: {total_items} 个\n🏷️ 分类数量: {total_categories} 个\n{'─' * 40}"
    return header


def build_project_parts(categories: List[Dict], total_items: int, total_categories: int) -> List[str]:
    """构建项目详情列表"""
    parts = []
    cat_num = 1
    for cat in categories:
        parts.append(format_category_header(cat, cat_num, total_categories))
        items = cat["items"]
        for i, item in enumerate(items):
            proj_num = sum(len(c["items"]) for c in categories[:cat_num - 1]) + i + 1
            text = format_project_info(item, proj_num, total_items)
            # 如果是分类最后一个项目，添加分割线
            if i == len(items) - 1:
                text += f"{'─' * 40}"
            parts.append(text)
        cat_num += 1
    return parts


def build_footer(volume_num: int) -> str:
    """构建月刊总结"""
    read_more = f"https://hellogithub.com/zh/periodical/volume/{volume_num}/"
    return f"\n🔗 在线阅读: {read_more}\n🌟 GitHub: https://github.com/521xueweihan/HelloGitHub"


def create_report_pages(content, lastmod):
    categories = content["categories"]
    text = build_header(content["title"], content["description"], content["volume_num"], content["total_items"], len(categories), lastmod[:10])
    text += "".join(build_project_parts(categories, content["total_items"], len(categories)))
    text += build_footer(content["volume_num"])
    # 保留全部正文；超长单项目也按字符硬分段，保证每条消息有界。
    return [text[i:i + MAX_MESSAGE_LENGTH] for i in range(0, len(text), MAX_MESSAGE_LENGTH)]

def state_path():
    value = os.environ.get("HELLOGITHUB_STATE_FILE", "").strip()
    if not value or not Path(value).is_absolute():
        raise TaskError("配置错误：HELLOGITHUB_STATE_FILE 必须是持久化 JSON 文件的绝对路径")
    return Path(value)

@contextmanager
def state_lock(path):
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(path.with_name(path.name + ".lock"), os.O_CREAT | os.O_RDWR, 0o600)
    except OSError:
        raise TaskError("无法建立月刊状态锁，未发送通知") from None
    with os.fdopen(descriptor, "rb") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX)
        except OSError:
            raise TaskError("无法锁定月刊状态文件，未发送通知") from None
        yield

def digest(value):
    return hashlib.sha256(json.dumps(value, separators=(",", ":")).encode("utf-8")).hexdigest()

def load_state(path):
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        volume = document["last_sent_volume"]
        if type(volume) is not int or volume < 0:
            raise ValueError()
        pending = document.get("pending")
        if pending is not None:
            if not isinstance(pending, dict) or pending.keys() != {
                "version", "volume", "delivery_config", "pages_hash", "pages", "submitted_pages",
            }:
                raise ValueError()
            version, issue, pages, submitted = (pending[key] for key in ("version", "volume", "pages", "submitted_pages"))
            if (type(version) is not int or version != CHECKPOINT_VERSION
                    or type(issue) is not int or issue <= volume
                    or not isinstance(pages, list) or any(not isinstance(page, str) or not 0 < len(page) <= MAX_MESSAGE_LENGTH for page in pages)
                    or type(submitted) is not int or not 0 < submitted < len(pages)
                    or pending["pages_hash"] != digest(pages)
                    or not isinstance(pending["delivery_config"], str) or not re.fullmatch(r"[a-f0-9]{64}", pending["delivery_config"])):
                raise ValueError()
        return volume, pending
    except FileNotFoundError:
        return 0, None
    except Exception:
        raise TaskError("历史状态损坏或无法读取，停止以避免重复通知") from None

def save_state(path, num, pending=None):
    name = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            name = stream.name
            timestamp = now()
            document = {"last_sent_volume": num, "updated_at": timestamp.isoformat(), "last_run": timestamp.strftime("%Y-%m-%d %H:%M:%S")}
            if pending is not None:
                document["pending"] = pending
            json.dump(document, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    except Exception:
        raise TaskError("状态保存失败，下次可能重复提醒") from None
    finally:
        if name and Path(name).exists():
            Path(name).unlink()

def notifier_paths():
    directory = os.environ.get("QINGLONG_NOTIFY_DIR")
    paths = [Path(directory) / "notify.py"] if directory else []
    return paths + [Path(__file__).parent / "notify.py", Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")]

def delivery_config():
    switches = [os.environ.get("QINGLONG_NOTIFY", "1"), os.environ.get("QINGLONG_NOTIFY_SCRIPTS", ""),
                os.environ.get("QINGLONG_NOTIFY_DIR", "")]
    adapter = next((path for path in notifier_paths() if path.is_file()), None)
    if adapter is None:
        try:
            spec = importlib.util.find_spec("notify")
        except (ImportError, ValueError):
            spec = None
        if spec and spec.origin and Path(spec.origin).is_file():
            adapter = Path(spec.origin)
    if adapter is None:
        signature = None
    else:
        information = adapter.stat()
        signature = (str(adapter.resolve()), information.st_size, information.st_mtime_ns)
    return digest((SOURCE_SHA256, CHECKPOINT_VERSION, switches, signature))

def notify(title, body):
    if DRY:
        return "预演跳过（不联网）"
    if os.environ.get("QINGLONG_NOTIFY", "1").lower() in {"0", "false", "no", "off"}:
        return "已禁用"
    try:
        # 助手导入和发送阶段的输出均可能包含渠道配置，禁止透传。
        import contextlib
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            module = None
            for path in notifier_paths():
                if path.is_file():
                    spec = importlib.util.spec_from_file_location("qinglong_notify", path)
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    break
            if module is None:
                import notify as module
            result = module.send(title, body)
        if result is False:
            return "失败"
        return "已提交通知助手"
    except Exception:
        return "不可用或失败"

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


def main():
    started = time.monotonic()
    log("🗂️ HelloGitHub 月刊提醒")
    log(f"开始时间：{now():%Y-%m-%d %H:%M:%S %z}；模式：{'断网预演' if DRY else '正式'}；账号数：0（公开月刊任务）")
    count = {"total": 0, "success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0}
    status, code, volume, pages_count = "success", 0, None, 0
    stage = 0
    def run(label, action):
        nonlocal stage
        stage += 1
        count["total"] += 1
        begin = time.monotonic()
        log(f"🔹 阶段 {stage}｜{label}")
        try:
            value = action()
            count["success"] += 1
            log(f"✅ 阶段 {stage} 成功，耗时 {time.monotonic() - begin:.2f} 秒")
            return value
        except Exception:
            count["failed"] += 1
            log(f"❌ 阶段 {stage} 失败，耗时 {time.monotonic() - begin:.2f} 秒")
            raise
    try:
        path = run("检查配置", state_path)
        if DRY:
            sample = {"title": "HelloGitHub 预演月刊", "description": "公开模拟内容", "volume_num": 1, "total_items": 1,
                      "categories": [{"category_name": "示例分类", "items": [{"full_name": "HelloGitHub", "description": "开源项目介绍", "language": "Python", "stars": 1, "forks": 1, "watch": 1, "github_url": "https://github.com/521xueweihan/HelloGitHub"}]}]}
            pages = run("模拟内容格式与分段", lambda: create_report_pages(sample, "2026-01-01"))
            if not pages or any(len(page) > MAX_MESSAGE_LENGTH for page in pages):
                raise TaskError("预演分段验证失败")
            pages_count = len(pages)
            volume = 1
            log(f"DRY_RUN_OK：模拟生成 {pages_count} 条月刊消息；HTTP、通知、状态写入均未执行")
            status = "dry-run"
        else:
            with state_lock(path):
                last, pending = run("读取历史状态", lambda: load_state(path))
                volume, lastmod = run("查询最新期号", latest_info)
                log(f"最新期号：{volume}；已提醒期号：{last}")
                if pending and volume < pending["volume"]:
                    raise TaskError("月刊接口返回的期号早于待续发记录，保留已提交进度")
                if volume <= last:
                    count["alreadyComplete"] += 1
                    log("☑️ 没有新刊发布")
                else:
                    config = delivery_config()
                    if pending and pending["volume"] == volume:
                        if pending["delivery_config"] != config:
                            raise TaskError("来源或通知配置已变更，无法安全续发；保留已提交进度")
                        pages = pending["pages"]
                        submitted = pending["submitted_pages"]
                        log(f"从已保存的月刊正文恢复，跳过已提交的 {submitted} 条")
                    else:
                        content = run("获取完整月刊", lambda: get_content(volume))
                        pages = run("生成全部项目分段报告", lambda: create_report_pages(content, lastmod))
                        submitted = 0
                        pending = {"version": CHECKPOINT_VERSION, "volume": volume, "delivery_config": config,
                                   "pages_hash": digest(pages), "pages": pages, "submitted_pages": 0}
                    pages_count = len(pages)
                    for index, page in enumerate(pages[submitted:], submitted + 1):
                        def send_page():
                            result = notify(f"HelloGitHub 第 {volume} 期 ({index}/{pages_count})", page)
                            if result != "已提交通知助手":
                                raise TaskError("月刊通知未提交，保留原有期号和已提交进度")
                            if index < pages_count:
                                save_state(path, last, {**pending, "submitted_pages": index})
                            log(f"第 {index}/{pages_count} 条：{len(page)} 字符，已提交通知助手（不代表渠道已送达）")
                        run(f"发送月刊 {index}/{pages_count}", send_page)
                        if index < pages_count:
                            time.sleep(2)
                    run("保存已发送期号", lambda: save_state(path, volume))
            log("HELLOGITHUB_SUCCESS：公开月刊检查完成")
    except TaskError as error:
        log(f"❌ {error}")
        status = "configuration-error" if stage == 1 else "failure"
        code = 1
    except Exception:
        log("❌ 处理失败，错误详情已隐藏")
        status, code = "failure", 1
    summary_body = f"状态：{status}；账号总数：0；成功账号：0；失败账号：0；成功步骤：{count['success']}；失败步骤：{count['failed']}；消息数：{pages_count}"
    footer, _ = random_text(dry_run=DRY, timeout=3.0)
    notification = notify("HelloGitHub月刊任务总结", summary_body + "\n" + footer)
    log("----------------------------------------")
    log("📊 运行汇总｜" + summary_body)
    log(f"子任务统计：{json.dumps(count, ensure_ascii=False)}；总耗时：{time.monotonic() - started:.2f} 秒")
    log(f"完成时间：{now():%Y-%m-%d %H:%M:%S %z}；通知状态：{notification}；最终状态：{status}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps({"task": "HelloGitHub月刊", "status": status, "accounts": 0, "successAccounts": 0, "failedAccounts": 0, "steps": count, "volume": volume, "pages": pages_count, "notification": notification, "exitCode": code}, ensure_ascii=False, separators=(",", ":")))
    print(footer, flush=True)
    return code

if __name__ == "__main__":
    sys.exit(main())
