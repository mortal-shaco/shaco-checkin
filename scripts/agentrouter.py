#!/usr/bin/env python3
# name: AgentRouter签到
# cron: 17 1 * * *
# SPDX-License-Identifier: MIT

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = 'AgentRouter签到'
_QL_LOG_MODE_VARS = ('AGENTROUTER_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('accountStatistics', ''), ('total',))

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


from importlib import import_module, util
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from datetime import datetime
import fnmatch
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

class CheckinError(Exception):
    """A fixed diagnostic that is safe to show in logs."""


ENABLED = {"1", "true", "on", "yes"}
DISABLED = {"", "0", "false", "off", "no"}
def notify_checkin(title, body, dry_run):
    if dry_run:
        return "dry-run"
    if os.getenv("QINGLONG_NOTIFY", "0").strip().lower() not in ENABLED:
        return "disabled"
    roots = []
    if directory := os.getenv("QINGLONG_NOTIFY_DIR"):
        roots.append(Path(directory))
    roots.extend(Path(path) for path in ("/ql/data/scripts", "/ql/scripts", "/ql/data/config"))
    installed = False
    for root in roots:
        path = root / "notify.py"
        if not path.is_file():
            continue
        installed = True
        try:
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                spec = util.spec_from_file_location("_checkin_local_notify", path)
                notifier = util.module_from_spec(spec)
                spec.loader.exec_module(notifier)
                if notifier.send(title, body) is not False:
                    return "sent"
        except Exception:
            continue
    try:
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            notifier = import_module("notify")
            installed = True
            if notifier.send(title, body) is not False:
                return "sent"
    except ModuleNotFoundError:
        pass
    except Exception:
        installed = True
    for root in roots:
        path = root / "sendNotify.js"
        if not path.is_file():
            continue
        installed = True
        code = "async function send() { const [module, title, body] = process.argv.slice(1); return await require(module).sendNotify(title, body); } send().then(x => { if (x === false) process.exitCode = 1; }).catch(() => { process.exitCode = 1; });"
        try:
            result = subprocess.run(["node", "-e", code, str(path.resolve()), title, body], timeout=30,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            if result.returncode == 0:
                return "sent"
        except (OSError, subprocess.TimeoutExpired):
            continue
    return "failed" if installed else "unavailable"


def stamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def log(message):
    _ql_log_print(f"[{stamp()}] {message}", flush=True)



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


import argparse
from contextlib import ExitStack
from dataclasses import dataclass,field
from html.parser import HTMLParser
import hashlib
import hmac
import math
from urllib.parse import parse_qs,urljoin,urlsplit

TITLE='AgentRouter签到'
ID='81684dd327c48211'
DEFAULT='https://ps.air-outer.com'
OFFICIAL_HOSTS={'agentrouter.org','ps.air-outer.com'}
AUTHORIZE='https://github.com/login/oauth/authorize'
DEFAULT_APP='Ov23lidtiR4LeVZvVRNL'
RISK=re.compile(r'captcha|turnstile|too many requests|banned|suspended|验证码|风控|访问受限|封禁|请求频繁|人工验证',re.I)


class TaskError(CheckinError):
    def __init__(self,description,result='INVALID_RESPONSE',http_status=None):
        super().__init__(description)
        self.result=result
        self.http_status=http_status


class RiskStop(TaskError):
    pass


class SafeParser(argparse.ArgumentParser):
    def error(self,message):
        raise TaskError('命令行选项无效','CONFIG_ERROR')


@dataclass
class Account:
    base: str
    method: str
    label: str=''
    login: str=field(default='',repr=False)
    secret: str=field(default='',repr=False)
    github: str=field(default='',repr=False)
    extra: dict=field(default_factory=dict,repr=False)
    uid: str=''
    proxy: str=field(default='',repr=False)
    ca: str=''

    def key(self):
        identity=self.login.casefold() if self.method=='password' else self.github
        return self.base,self.method,hashlib.sha256(identity.encode()).hexdigest()


def base_url(value, *, proxy=False):
    if not isinstance(value,str) or not value.isascii() or re.search(r'[\s\x00-\x1f\x7f]',value):
        raise TaskError('站点或代理地址格式无效','CONFIG_ERROR')
    try:
        address=urlsplit(value)
        _=address.port
    except ValueError:
        raise TaskError('站点或代理地址格式无效','CONFIG_ERROR') from None
    schemes={'https','http'} if proxy else {'https'}
    if address.scheme not in schemes or not address.hostname or (not proxy and (
            address.username or address.password or address.path not in ('','/') or address.query or address.fragment)):
        raise TaskError('站点须为 HTTPS 根地址，代理须为 HTTP 或 HTTPS','CONFIG_ERROR')
    return value.rstrip('/') if proxy else f'https://{address.netloc.lower()}'


def valid_text(item, limit=4096):
    return isinstance(item,str) and 0<len(item)<=limit and not re.search(r'[\x00-\x1f\x7f]',item)


def public_uid(value):
    if type(value) in (str,int) and re.fullmatch(r'[A-Za-z0-9_-]{1,64}',str(value)) and str(value) != '0':
        return str(value)
    return ''


def cookie_fields(value):
    if isinstance(value,str):
        parts=[part.strip().partition('=') for part in value.split(';') if part.strip()]
        if any(not sep or not key.strip() for key,sep,_ in parts):
            raise TaskError('站点 Cookie 格式错误','CONFIG_ERROR')
        value={key.strip():token.strip() for key,_,token in parts}
    if not isinstance(value,dict) or any(not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,160}',key) or
           not isinstance(item,str) or re.search(r'[;\x00-\x1f\x7f]',item) for key,item in value.items()):
        raise TaskError('站点 Cookie 格式错误','CONFIG_ERROR')
    return value


def configured_account(raw,pwd_lines=False):
    if isinstance(raw,str):
        raw=raw.strip()
        if pwd_lines:
            chunks=raw.split('|',2)
            if len(chunks)!=3:
                raise TaskError('旧密码行须为 标签|账号|密码','CONFIG_ERROR')
            raw=dict(zip(('account_name','username','password'),chunks))
        elif raw.startswith('{'):
            try:
                raw=json.loads(raw)
            except (ValueError,RecursionError):
                raise TaskError('每个非空账号行须为登录态值或 JSON 对象','CONFIG_ERROR') from None
        else:
            raw={'github_session':raw}
    if not isinstance(raw,dict):
        raise TaskError('账号输入须为对象或现有 GitHub 登录态','CONFIG_ERROR')
    method=raw.get('auth_method') or ('github' if raw.get('github_session') else 'password')
    site=base_url(raw.get('base_url') or os.getenv('AGENTROUTER_BASE_URL') or DEFAULT)
    proxy=raw.get('proxy') or os.getenv('AGENTROUTER_PROXY','')
    if proxy:
        proxy=base_url(proxy,proxy=True)
    ca=raw.get('verify',True)
    if ca is False or (ca is not True and not isinstance(ca,str)):
        raise TaskError('请保留 TLS 证书验证','CONFIG_ERROR')
    trust=ca if isinstance(ca,str) else os.getenv('AGENTROUTER_CA_BUNDLE','')
    if trust and not Path(trust).is_file():
        raise TaskError('可信 CA 配置未指向本地文件','CONFIG_ERROR')
    uid=public_uid(raw.get('user_id'))
    if raw.get('user_id') and not uid:
        raise TaskError('user_id 须为站点公开账号编号','CONFIG_ERROR')
    extra=cookie_fields(raw.get('cookies',{}))
    label=raw.get('account_name') if isinstance(raw.get('account_name'),str) else ''
    if method=='github':
        session=raw.get('github_session')
        if not valid_text(session) or re.search(r'[\s;]',session):
            raise TaskError('请填写本人 GitHub user_session 单独值','CONFIG_ERROR')
        return Account(site,method,label,github=session,extra=extra,uid=uid,proxy=proxy,ca=trust)
    if method=='password':
        login,secret=raw.get('username') or raw.get('email'),raw.get('password')
        if not valid_text(login,512) or not valid_text(secret) or not login.strip():
            raise TaskError('普通登录需要本人账号与密码','CONFIG_ERROR')
        return Account(site,method,label,login=login.strip(),secret=secret,extra=extra,uid=uid,proxy=proxy,ca=trust)
    raise TaskError('auth_method 须为 github 或 password','CONFIG_ERROR')


def account_sources(args):
    lines=os.getenv('AGENTROUTER_ACCOUNTS','').splitlines()
    accounts=[(value,args.password_lines) for value in lines if value.strip()]
    if accounts:
        return accounts
    if args.config:
        try:
            data=json.loads(Path(args.config).read_text(encoding='utf-8'))['agentrouter']['accounts']
        except (OSError,ValueError,KeyError,TypeError):
            raise TaskError('原 JSON 文件缺少 agentrouter.accounts 数组','CONFIG_ERROR') from None
        if not isinstance(data,list):
            raise TaskError('原 JSON 文件缺少 agentrouter.accounts 数组','CONFIG_ERROR')
        return [(value,False) for value in data]
    user,password=os.getenv('AGENTROUTER_USERNAME',''),os.getenv('AGENTROUTER_PASSWORD','')
    if user or password:
        return [({'username':user,'password':password},False)]
    return []


class ConsentForm(HTMLParser):
    def __init__(self,html):
        super().__init__(convert_charrefs=True)
        self.forms=[]
        self.current=None
        self.feed(html)

    def handle_starttag(self,tag,attrs):
        data=dict(attrs)
        if tag=='form':
            self.current=(data,{})
            self.forms.append(self.current)
        elif tag=='input' and self.current is not None and data.get('name') and data.get('type')=='hidden':
            self.current[1][data['name']]=data.get('value') or ''

    def handle_endtag(self,tag):
        if tag=='form':
            self.current=None


class Client:
    def __init__(self,account,stack):
        import requests
        self.network=requests
        self.account=account
        self.site=stack.enter_context(requests.Session())
        self.github=stack.enter_context(requests.Session()) if account.method=='github' else None
        for session in [self.site,self.github]:
            if session is None:
                continue
            session.verify=account.ca or True
            session.headers.update({'User-Agent':'Mozilla/5.0 AgentRouter-checkin','Accept':'application/json, text/html'})
        host=urlsplit(account.base).hostname
        for key,value in account.extra.items():
            self.site.cookies.set(key,value,domain=host,path='/',secure=True)
        if account.uid:
            self.site.headers['new-api-user']=account.uid
        if self.github:
            for name,value in [('user_session',account.github),('__Host-user_session_same_site',account.github),('logged_in','yes')]:
                self.github.cookies.set(name,value,domain='github.com',path='/',secure=True)
        self.unit=500000
        self.session_received=False
        self.login_status=None

    def request(self,session,url,method='GET',*,git_page=False,attempts=1,**options):
        expected='github.com' if git_page else urlsplit(self.account.base).netloc
        address=urlsplit(url)
        if address.scheme!='https' or address.netloc!=expected or address.username or address.password:
            raise TaskError('请求目标超出当前账号的授权域','AUTH_REJECTED')
        if self.account.proxy:
            options['proxies']={'https':self.account.proxy,'http':self.account.proxy}
        for index in range(attempts):
            try:
                reply=session.request(method,url,timeout=25,verify=self.account.ca or True,
                                      allow_redirects=False,**options)
            except self.network.exceptions.RequestException:
                if index+1<attempts:
                    time.sleep(1)
                    continue
                raise TaskError('网络请求失败或超时','NETWORK_ERROR') from None
            status=reply.status_code
            if status in (403,412,429) or (status==503 and RISK.search(reply.text[:4000])):
                reply.close()
                raise RiskStop(f'官方要求人工验证或降低频率（HTTP {status}）','RATE_LIMITED' if status==429 else 'BLOCKED',status)
            if status==401:
                reply.close()
                raise TaskError('站点要求正常登录更新会话','AUTH_REJECTED',status)
            if status not in (200,301,302,303,307,308):
                reply.close()
                if status in (500,502,503,504) and index+1<attempts:
                    time.sleep(1)
                    continue
                raise TaskError(f'官方接口 HTTP {status}','HTTP_ERROR',status)
            return reply
        raise TaskError('未取得官方响应','NETWORK_ERROR')

    def api(self,route,method='GET',*,retry=False,**params):
        reply=self.request(self.site,self.account.base+route,method,attempts=3 if retry else 1,**params)
        status=reply.status_code
        try:
            if status!=200:
                raise TaskError('站点接口要求正常登录或验证','AUTH_REJECTED',status)
            if len(reply.content)>1_048_576:
                raise TaskError('官方回执超过 1 MiB','INVALID_RESPONSE',status)
            try:
                result=reply.json()
            except ValueError:
                if RISK.search(reply.text[:4000]) or re.search(r'<!doctype|<html',reply.text[:500],re.I):
                    raise RiskStop('官方要求在浏览器登录或验证','BLOCKED',status) from None
                raise TaskError('站点未返回有效 JSON','INVALID_JSON',status) from None
        finally:
            reply.close()
        if not isinstance(result,dict):
            raise TaskError('业务回执字段缺失','INVALID_RESPONSE',status)
        if any(isinstance(result.get(k),str) and RISK.search(result[k]) for k in ('message','msg','detail','error')):
            raise RiskStop('官方要求在浏览器登录或验证','BLOCKED',status)
        if result.get('success') is not True:
            raise TaskError('站点没有确认业务成功','BUSINESS_ERROR',status)
        if route in ('/api/user/login','/api/oauth/github'):
            self.login_status=status
            self.session_received=any(cookie.name=='session' for cookie in self.site.cookies)
        return result.get('data')

    def configure(self):
        client=''
        try:
            options=self.api('/api/status',retry=True)
        except RiskStop:
            raise
        except TaskError:
            options={}
        if isinstance(options,dict):
            value=options.get('github_client_id')
            if isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9_-]{8,128}',value):
                client=value
            candidate=quota(options.get('quota_per_unit'))
            if candidate and candidate>0:
                self.unit=candidate
        if not client and urlsplit(self.account.base).hostname in OFFICIAL_HOSTS:
            client=DEFAULT_APP
        return client

    def callback(self,reply,state):
        if reply.status_code not in (301,302,303):
            return ''
        target=urlsplit(urljoin(AUTHORIZE,reply.headers.get('Location','')))
        allowed={urlsplit(self.account.base).hostname}
        if allowed & OFFICIAL_HOSTS:
            allowed|=OFFICIAL_HOSTS
        if target.scheme!='https' or target.username or target.password or target.hostname not in allowed or target.path not in (
                '/oauth/github','/api/oauth/github'):
            raise TaskError('GitHub 回调域或路径与官方授权配置不符','AUTH_REJECTED')
        query=parse_qs(target.query)
        code=query.get('code',[])
        received=query.get('state',[])
        if len(code)!=1 or not valid_text(code[0],1024) or len(received)!=1 or not hmac.compare_digest(received[0],state):
            raise TaskError('GitHub 回调没有匹配本次授权请求','AUTH_REJECTED')
        return code[0]

    def login(self,client):
        self.site.cookies.clear()
        if self.account.method=='password':
            return self.api('/api/user/login','POST',params={'turnstile':''},
                            json={'username':self.account.login,'password':self.account.secret})
        if not client:
            raise TaskError('站点未公开有效 GitHub 应用编号，请在浏览器正常登录','AUTH_REJECTED')
        state=self.api('/api/oauth/state')
        if not valid_text(state,1024) or not state.isascii():
            raise TaskError('站点未返回有效 OAuth state','AUTH_REJECTED')
        received=self.request(self.github,AUTHORIZE,git_page=True,params={'client_id':client,'state':state,'scope':'user:email'})
        try:
            code=self.callback(received,state)
            if not code:
                text=received.text
                challenge=(re.search(r'<title[^>]*>[^<]*(?:verify|验证|captcha)',text[:8000],re.I) or
                           re.search(r'<input[^>]*\bname=[\x22\x27](?:captcha|turnstile|webauthn)',text,re.I))
                if challenge or not auth_enabled():
                    raise RiskStop('请先在 GitHub 浏览器中完成应用授权或人工验证','AUTH_REJECTED')
                if len(text)>1_048_576:
                    raise TaskError('GitHub 授权响应超过大小限制','AUTH_REJECTED')
                forms=[fields for attrs,fields in ConsentForm(text).forms if attrs.get('method','').lower()=='post' and
                       urljoin(AUTHORIZE,attrs.get('action',''))==AUTHORIZE and fields.get('authenticity_token') and
                       fields.get('client_id')==client and fields.get('state')==state]
                if len(forms)!=1:
                    raise TaskError('GitHub 未呈现本次应用的明确授权表单，请在浏览器处理','AUTH_REJECTED')
                with self.request(self.github,AUTHORIZE,'POST',git_page=True,data={**forms[0],'authorize':'1'},
                                  headers={'Referer':AUTHORIZE}) as approved:
                    code=self.callback(approved,state)
            if not code:
                raise TaskError('GitHub 未确认授权，请在浏览器处理','AUTH_REJECTED')
        finally:
            received.close()
        return self.api('/api/oauth/github',params={'code':code,'state':state,'mode':'login'})


def auth_enabled():
    return os.getenv('AGENTROUTER_ALLOW_AUTHORIZE','0').strip().lower() in ENABLED


def quota(value):
    if type(value) in (int,float) and math.isfinite(value) and value>=0:
        return value
    return None


def owner(profile):
    return next((public_uid(profile.get(name)) for name in ('id','user_id','uid') if public_uid(profile.get(name))), '') if isinstance(profile,dict) else ''


def read_quota(profile):
    if not isinstance(profile,dict):
        return None,None
    return quota(profile.get('quota')),quota(profile.get('used_quota'))


def checkin(account,number,total,client_factory,options,first_known):
    begin=time.monotonic()
    stages=[]
    diagnostic={'account':f'account_{number}','provider':'agentrouter','result':'INVALID_RESPONSE','ok':False,
                'http_status':None,'login_accepted':False,'session_received':False,'claimed':False,'checked_in':None,
                'before_state':{},'after_state':{}}
    balance=reward=None
    blocked=False
    icons={'success':'✅','alreadyComplete':'☑️','skipped':'⏭️','failed':'❌'}

    def stage(name,work=None,why='前置阶段未完成',*,local=False):
        nonlocal blocked
        started=time.monotonic()
        log(f'🔄 账号 {number} · 阶段 {len(stages)+1} · {name}')
        outcome,detail,data='skipped',why,None
        if work is not None:
            if options.dry and not local:
                detail='断网预演，未发出请求'
            else:
                try:
                    outcome,detail,data=work()
                except (TaskError,OSError,ValueError) as error:
                    outcome='failed'
                    blocked=True
                    detail=str(error) if isinstance(error,TaskError) else '请求或本地配置异常'
                    diagnostic.update(result=error.result if isinstance(error,TaskError) else 'UNEXPECTED_ERROR', message=detail,
                                      http_status=error.http_status if isinstance(error,TaskError) else None)
        seconds=round(time.monotonic()-started,3)
        stages.append({'name':name,'outcome':outcome,'detail':detail,'elapsedSeconds':seconds})
        log(f'{icons[outcome]} {name} · {detail} · 耗时 {seconds:.3f} 秒')
        return data

    def completed(outcome,detail,value=None):
        return outcome,detail,value

    def exposed(profile):
        amount,used=read_quota(profile)
        flag=profile.get('checked_in') if isinstance(profile,dict) else None
        return {'checked_in':flag if type(flag) is bool else None,'quota':amount,'used_quota':used}

    def fallback_claim(client,app):
        result=client.login(app)
        identity=owner(result)
        diagnostic.update(login_accepted=isinstance(result,dict),http_status=client.login_status,session_received=client.session_received)
        if not identity:
            raise TaskError('授权回执未确认官方账号','INVALID_RESPONSE')
        if account.uid and identity!=account.uid:
            raise TaskError('官方账号与配置的用户编号不同','STATE_CONFLICT')
        diagnostic['after_state']=exposed(result)
        client.site.headers['new-api-user']=identity
        flag=result.get('checked_in')
        diagnostic.update(checked_in=flag if type(flag) is bool else None,claimed=flag is True)
        if flag is False:
            raise TaskError('登录成功，官方明确未发放本次签到额度','NO_NEW_GRANT')
        if flag is not True:
            raise TaskError('登录成功但官方未明确确认签到','CHECKIN_UNCONFIRMED')
        first_known.add((account.base,identity))
        return completed('success','官方确认签到已发放',identity)

    log(f'════ 账号 {number}/{total} · {"GitHub OAuth" if account.method=="github" else "用户名密码"} · 凭据已隐藏 ════')
    stage('检查账号配置',lambda:completed('success','本地凭据格式通过'),local=True)
    if options.dry:
        stage('读取站点公开配置和现有额度',lambda: None)
        stage('正常登录并核对签到',lambda: None)
        stage('回读验收和余额变化',lambda: None)
        diagnostic.update(result='DRY_RUN',ok=True,message='断网预演通过')
    else:
        try:
            with ExitStack() as stack:
                client=client_factory(account,stack)
                app=stage('读取站点公开配置',lambda:completed('success','公开配置或同站兼容设置已就绪',client.configure()))
                before=None
                if not blocked and account.extra and account.uid:
                    def prior():
                        try:
                            person=client.api('/api/user/self',retry=True)
                        except RiskStop:
                            raise
                        except TaskError:
                            return completed('skipped','旧会话余额不可用，按普通登录执行')
                        if owner(person)!=account.uid:
                            raise TaskError('旧会话与配置账号身份不一致','STATE_CONFLICT')
                        diagnostic['before_state']=exposed(person)
                        return completed('success','官方账号尾号 '+account.uid[-4:],person)
                    before=stage('读取现有额度及身份',prior)
                else:
                    stage('读取现有额度及身份',why='未配置同账号的旧站点会话')
                already=bool(before and before.get('checked_in') is True)
                if already:
                    first_known.add((account.base,account.uid))
                known=bool(account.uid and (account.base,account.uid) in first_known)
                def action():
                    if already or known:
                        return completed('alreadyComplete','服务已确认同账号今日签到，或本轮已处理',account.uid)
                    return fallback_claim(client,app)
                confirmed=stage('正常登录并核对签到',action if not blocked else None)

                def after():
                    nonlocal balance,reward
                    if known and not already:
                        return completed('skipped','避免重复登录，沿用本轮已确认的账号')
                    person=before if already else client.api('/api/user/self',retry=True)
                    if owner(person)!=confirmed:
                        raise TaskError('登录与额度查询返回的账户不同','STATE_CONFLICT')
                    diagnostic['after_state']=exposed(person)
                    if not already and account.method=='password' and person.get('checked_in') is False:
                        warning='登录回执与用户侧状态冲突，已保留核验结果'
                        diagnostic['readback_warning']=warning
                        if options.strict_readback:
                            raise TaskError(warning,'STATE_CONFLICT')
                        log('⚠️ '+warning)
                    amount,used=read_quota(person)
                    if amount is None:
                        raise TaskError('官方余额字段无法核对','INVALID_RESPONSE')
                    balance=round(amount/client.unit,2)
                    previous_charge,previous_used=read_quota(before)
                    if before and amount is not None and used is not None and previous_charge is not None and previous_used is not None:
                        reward=round(max(0,amount+used-previous_charge-previous_used)/client.unit,2)
                    description=f'账号尾号 {confirmed[-4:]} · 余额 ${balance:.2f}'
                    if used is not None:
                        description+=f' · 已使用额度 {used:g}'
                    if reward is not None:
                        description+=f' · 签到额度增量 ${reward:.2f}'
                    return completed('success',description)
                stage('回读验收和余额变化',after if not blocked and confirmed else None)
                if not blocked:
                    diagnostic.update(result='ALREADY' if already or known else 'CLAIMED',ok=True,
                                      message='当日签到与可用额度已核对')
        except (ImportError,OSError,ValueError):
            diagnostic.update(result='UNEXPECTED_ERROR',message='运行依赖、代理或受信任 CA 配置不可用')
            stages.append({'name':'建立官方会话','outcome':'failed','detail':diagnostic['message'],'elapsedSeconds':0})
            log('❌ '+diagnostic['message'])
    counts={state:sum(item['outcome']==state for item in stages) for state in icons}
    outcome='failed' if counts['failed'] else 'skipped' if options.dry else 'alreadyComplete' if counts['alreadyComplete'] else 'success'
    seconds=round(time.monotonic()-begin,3)
    log(f"{icons[outcome]} 账号 {number} · 总任务 {len(stages)} · 成功 {counts['success']} · 已完成 {counts['alreadyComplete']} · 跳过 {counts['skipped']} · 失败 {counts['failed']} · 耗时 {seconds:.3f} 秒")
    return {'account':number,'outcome':outcome,'success':outcome!='failed','tasks':counts,'stages':stages,
            'elapsedSeconds':seconds,'balanceUsd':balance,'rewardUsd':reward},diagnostic


def notification(body,dry):
    switch=os.getenv('QINGLONG_NOTIFY','auto').lower().strip()
    if switch in {'0','false','no','off'}:
        return '已关闭'
    if dry:
        return '离线预演'
    selected=os.getenv('QINGLONG_NOTIFY_SCRIPTS','')
    values={ID,'scripts/agentrouter.py','agentrouter.py',Path(__file__).name}
    if switch not in ENABLED and not any(fnmatch.fnmatchcase(value,pattern) for pattern in re.split(r'[,;\s]+',selected)
                                         if pattern for value in values):
        return '未选中'
    original=os.environ.get('QINGLONG_NOTIFY')
    try:
        os.environ['QINGLONG_NOTIFY']='1'
        return notify_checkin(TITLE,body,False)
    finally:
        if original is None:
            os.environ.pop('QINGLONG_NOTIFY',None)
        else:
            os.environ['QINGLONG_NOTIFY']=original


def main(argv=None):
    begin=time.monotonic()
    start=stamp()
    descriptors=[]
    rows=[]
    problem=None
    accounts=[]
    opts=SafeParser(description=TITLE)
    opts.add_argument('--dry-run',action='store_true')
    opts.add_argument('--config',default=os.getenv('AGENTROUTER_CONFIG',''))
    opts.add_argument('--password-lines',action='store_true')
    opts.add_argument('--only',type=int,default=0)
    opts.add_argument('--strict-readback',action='store_true')
    dry=os.getenv('AGENTROUTER_DRY_RUN','').lower().strip() in ENABLED or '--dry-run' in (sys.argv[1:] if argv is None else argv)
    log(f'🔑 {TITLE} · 开始时间 {start} · 运行模式 {"断网预演" if dry else "正式执行"}')
    try:
        args=opts.parse_args(argv)
        args.dry=dry
        for name in ('AGENTROUTER_DRY_RUN','AGENTROUTER_ALLOW_AUTHORIZE'):
            if os.getenv(name,'').lower().strip() not in ENABLED|DISABLED:
                raise TaskError(f'{name} 须填写 1 或 0','CONFIG_ERROR')
        pending=list(enumerate(account_sources(args),1))
        if not pending or not 0<=args.only<=len(pending):
            raise TaskError('需要配置本人账号，并选择范围内的账号序号','CONFIG_ERROR')
        accounts=pending if args.only==0 else [pending[args.only-1]]
    except TaskError as error:
        problem=str(error)
        log('❌ '+problem)
    log(f'📋 账号数量 {len(accounts)}')
    credentials=set()
    first_known=set()
    _ql_human_log.account_plan(accounts)
    for position,(number,(raw,legacy)) in enumerate(accounts,1):
        before=time.monotonic()
        try:
            account=configured_account(raw,legacy)
            if account.key() in credentials:
                row={'account':number,'outcome':'skipped','success':True,'tasks':{'skipped':1},'elapsedSeconds':0,
                     'balanceUsd':None,'rewardUsd':None,'stages':[{'name':'核验账号配置','outcome':'skipped',
                         'detail':'同一站点和凭据已处理','elapsedSeconds':0}]}
                diag={'account':f'account_{number}','provider':'agentrouter','result':'DUPLICATE','ok':True,'claimed':False}
                log(f'⏭️ 账号 {number} · 重复凭据已跳过')
            else:
                credentials.add(account.key())
                row,diag=checkin(account,number,len(accounts),Client,args,first_known)
        except TaskError as error:
            row={'account':number,'outcome':'failed','success':False,'tasks':{'failed':1},'elapsedSeconds':round(time.monotonic()-before,3),
                 'balanceUsd':None,'rewardUsd':None,'stages':[{'name':'核验账号配置','outcome':'failed','detail':str(error),'elapsedSeconds':0}]}
            diag={'account':f'account_{number}','provider':'agentrouter','result':error.result,'ok':False,'message':str(error),'claimed':False}
            log(f'❌ 账号 {number} · {error}')
        rows.append(row)
        descriptors.append(diag)
        print(json.dumps(diag,ensure_ascii=False,separators=(',',':')),flush=True)
        log(f'📊 账号进度 {position}/{len(accounts)} ({position/len(accounts):.1%})')
        if not dry and position<len(accounts) and diag.get('result') not in {'RATE_LIMITED','BLOCKED'}:
            time.sleep(5)
    states=('success','alreadyComplete','skipped','failed')
    account_stats={key:sum(row['outcome']==key for row in rows) for key in states}
    tasks={key:sum(row['tasks'].get(key,0) for row in rows) for key in states}
    fail=account_stats['failed']
    status=('configuration-error' if problem else 'partial-failure' if fail and fail<len(rows) else 'failure' if fail else 'dry-run' if dry else 'success')
    finish=stamp()
    lines=[f'📊 账号统计 · 总数 {len(rows)} · 成功 {account_stats["success"]} · 已完成 {account_stats["alreadyComplete"]} · 跳过 {account_stats["skipped"]} · 失败 {fail}',
           f'📊 任务统计 · 总数 {sum(tasks.values())} · 成功 {tasks["success"]} · 已完成 {tasks["alreadyComplete"]} · 跳过 {tasks["skipped"]} · 失败 {tasks["failed"]}']
    for row in rows:
        lines.extend(f'账号 {row["account"]} · {stage["name"]} · {stage["detail"]} · 耗时 {stage["elapsedSeconds"]:.3f} 秒' for stage in row['stages'])
    footer,_=random_text(dry_run=dry or bool(problem),timeout=3)
    notified=notification('\n'.join([*lines,footer]),dry or bool(problem))
    for line in lines[:2]:
        log(line)
    elapsed=round(time.monotonic()-begin,3)
    log(f'🏁 完成时间 {finish} · 最终状态 {status} · 耗时 {elapsed:.3f} 秒 · 通知 {notified}')
    print(json.dumps({'provider':'agentrouter','accounts':len(rows),'success':len(rows)-fail,'failed':fail,
             'claimed_now':sum(row.get('claimed',False) for row in descriptors),
             'no_new_grant':sum(row.get('result')=='NO_NEW_GRANT' for row in descriptors),
             'unconfirmed':sum(row.get('result')=='CHECKIN_UNCONFIRMED' for row in descriptors),'results':descriptors},ensure_ascii=False),flush=True)
    if dry and not (problem or fail):
        print('DRY_RUN_OK: no network requests or file writes')
    _ql_log_print('TASK_SUMMARY='+json.dumps({'status':status,'dryRun':dry,'total':len(rows),'success':len(rows)-fail,'failed':fail,
        'configurationError':bool(problem),'tasks':dict(total=sum(tasks.values()),**tasks),'accountStatistics':account_stats,
        'accounts':rows,'notification':notified,'startTime':start,'finishTime':finish,'elapsedSeconds':elapsed},ensure_ascii=False,separators=(',',':')),flush=True)
    print(footer,flush=True)
    return int(bool(problem or fail))


if __name__=='__main__':
    raise SystemExit(main())
