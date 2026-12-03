#!/usr/bin/env python3
# name: 爱奇艺签到
# cron: 8 1 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 会员状态,自然月签到,积分签到,抽奖,成长任务

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = '爱奇艺签到'
_QL_LOG_MODE_VARS = ('IQIYI_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('',), ('accountCount',))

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


from datetime import datetime
from fnmatch import fnmatchcase
from hashlib import md5
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import quote, urlencode, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import uuid4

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

TITLE = '爱奇艺签到'
USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36'
USER_STATUS = 'https://serv.vip.iqiyi.com/vipgrowth/query.action'
MONTH_SIGN = 'https://community.iqiyi.com/openApi/task/execute'
SCORE_SIGN = 'https://community.iqiyi.com/openApi/score/add'
VIP_TASKS = 'https://tc.vip.iqiyi.com/taskCenter/task/'
DRAW = 'https://iface2.iqiyi.com/aggregate/3.0/lottery_activity'
SHAKE = 'https://act.vip.iqiyi.com/shake-api/lottery'
RIGHT = 'https://act.vip.iqiyi.com/level-right/receive'
LOTTO = 'https://pcell.iqiyi.com/lotto/'
PLATINUM_ACTIVITY = 'bcf9d354bc9f677c'
ON = {'1', 'true', 'yes', 'on'}
OFF = {'0', 'false', 'no', 'off'}
STATES = {'success': '✅ 成功', 'alreadyComplete': '☑️ 已完成', 'skipped': '⏭️ 跳过', 'failure': '❌ 失败'}
LABELS = {'queryUserTask': '查询任务', 'joinTask': '加入任务', 'notify': '通知完成', 'getTaskRewards': '领取奖励'}
ALREADY = {'今日已签到', '今天已签到', '已经签到', '已签到', '您今日已签到', '您今天已经签到过了'}
SELECTORS = ('7701c083c0ca06d5', TITLE, 'iqiyi_checkin.py', 'scripts/iqiyi_checkin.py', '356ce64d45cd5e6e',
             'polymerization.js', 'scripts/polymerization.js')


class TaskError(Exception):
    """A fixed diagnostic safe to put in published logs."""


class Offline(Exception):
    """A constructed request was skipped before transport."""


class RefuseRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def log(message):
    _ql_log_print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


def option(env, key, default=False):
    raw = env.get(key, '1' if default else '0').strip().lower()
    if raw not in ON | OFF:
        raise TaskError(f'{key} 须为布尔开关')
    return raw in ON


def read_cookie(raw):
    fields = {}
    for piece in raw.strip().strip("'\"").split(';'):
        name, equal, value = piece.strip().partition('=')
        if equal and name and value:
            fields.setdefault(name, value)
    return fields


def legacy_rows(env):
    for row in env.get('DAILY_ACCOUNTS', '').splitlines():
        group, prefix, data = row.partition('|')
        if prefix and group.strip().upper() == 'IQIYI':
            yield data.strip()


def old_options(env):
    try:
        main = json.loads(env.get('DAILY_OPTIONS') or '{}')
    except (ValueError, RecursionError):
        raise TaskError('DAILY_OPTIONS 不是有效的 JSON') from None
    section = main.get('IQIYI', {}) if isinstance(main, dict) else None
    if not isinstance(section, dict) or any(re.search(r'cookie|token|password|phone|url', key, re.I) for key in section):
        raise TaskError('DAILY_OPTIONS.IQIYI 须为不含凭据的对象')
    return section


def load_accounts(env, legacy):
    direct = env.get('IQIYI_COOKIES', '').strip() or env.get('IQIYI_COOKIE', '').strip()
    unique = {}
    for line in direct.splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        fields = read_cookie(line)
        token = fields.get('P00001')
        key = token if token and fields.get('P00003') else object()
        unique.setdefault(key, {'fields': fields, 'direct': True, 'old_rewards': False, 'old_limit': 10})
    if not legacy:
        return list(unique.values())
    defaults = old_options(env)
    for row in legacy:
        try:
            parsed = json.loads(row) if row.startswith('{') else {'cookie': row}
        except (ValueError, RecursionError):
            raise TaskError('旧聚合爱奇艺行不是有效 JSON') from None
        if not isinstance(parsed, dict) or not isinstance(parsed.get('cookie'), str):
            raise TaskError('旧爱奇艺行须为 Cookie 或含 cookie 的对象')
        config = {**defaults, **parsed}
        if config.get('proxy'):
            raise TaskError('请移除旧爱奇艺代理字段')
        fields = read_cookie(config['cookie'])
        token = fields.get('P00001')
        if not token:
            raise TaskError('旧爱奇艺行缺少 P00001')
        rewards = config.get('rewards') in (True, 1, '1', 'true', '是')
        try:
            limit = min(10, max(1, int(float(config.get('shake_limit', 10)))))
        except (TypeError, ValueError, OverflowError):
            limit = 10
        if token in unique:
            if rewards and not unique[token]['old_rewards']:
                unique[token].update(old_rewards=True, old_limit=limit)
        else:
            unique[token] = {'fields': fields, 'direct': False, 'old_rewards': rewards, 'old_limit': limit}
    return list(unique.values())


def public(value, secrets):
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return ''
    text = ' '.join(str(value).split())
    for secret in sorted(secrets, key=len, reverse=True):
        if secret:
            text = text.replace(secret, '[已隐藏]').replace(unquote(secret), '[已隐藏]')
    return re.sub(r'(?<!\d)1[3-9]\d{9}(?!\d)', '[已隐藏]', text)[:150]


def display_identity(data, secrets):
    for key in ('nickname', 'username', 'user_name', 'displayName', 'uid', 'userId'):
        if value := public(data.get(key), secrets):
            log(f'👤 官方账号 · {value}')
            return


def millis():
    return str(time.time_ns() // 1_000_000)


def signed(params, key):
    material = '|'.join(f'{item}={params[item]}' for item in sorted(params)) + '|' + key
    return {**params, 'sign': md5(material.encode()).hexdigest()}


class Transport:
    def __init__(self, dry):
        self.dry = dry
        self.opener = None if dry else build_opener(ProxyHandler({}), RefuseRedirect())

    def request(self, endpoint, query=None, *, form=None, payload=None):
        parsed = urlsplit(endpoint)
        if parsed.scheme != 'https' or parsed.username or parsed.password:
            raise TaskError('请求目标无效')
        headers = {'User-Agent': USER_AGENT, 'Accept': 'application/json',
                   'Origin': 'https://www.iqiyi.com', 'Referer': 'https://www.iqiyi.com/'}
        data = None
        if form is not None:
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
            data = urlencode(form).encode()
        elif payload is not None:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(payload).encode()
        url = endpoint + ('?' + urlencode(query, quote_via=quote) if query else '')
        request = Request(url, data=data, headers=headers, method='POST' if data is not None else 'GET')
        if self.dry:
            raise Offline
        try:
            with self.opener.open(request, timeout=15) as response:
                raw = response.read(1_048_577)
                if response.status != 200 or len(raw) > 1_048_576:
                    raise TaskError('HTTP 状态或回执大小异常')
                result = json.loads(raw)
        except (OSError, ValueError, RecursionError):
            raise TaskError('请求或回执解析失败') from None
        if not isinstance(result, dict):
            raise TaskError('接口回执不是 JSON 对象')
        return result


def success_data(receipt):
    if receipt.get('code') != 'A00000':
        raise TaskError('服务端未确认业务成功')
    return receipt.get('data')


def integer(value):
    if type(value) in (int, str) and re.fullmatch(r'[0-9]{1,15}', str(value)):
        return int(value)
    return None


class Iqiyi:
    def __init__(self, account, transport, notification_secrets):
        self.http = transport
        credentials = account['fields']
        self.token = credentials['P00001']
        self.uid = credentials.get('P00003', '')
        self.device = (credentials.get('__dfp') or credentials.get('dfp', '')).split('@', 1)[0]
        self.secrets = {value for key, value in credentials.items() if key != 'P00003'} | notification_secrets
        self.vip_profile = None

    def vip_status(self):
        values = success_data(self.http.request(USER_STATUS, {'P00001': self.token}))
        if not isinstance(values, dict) or not values:
            raise TaskError('会员信息回执缺少账号数据')
        self.vip_profile = values
        display_identity(values, self.secrets)
        labels = {'level': '会员等级', 'vipLevel': '会员等级', 'vipDeadline': '到期时间', 'expireTime': '到期时间',
                  'deadline': '到期时间', 'growthvalue': '当前成长', 'todayGrowthValue': '今日成长', 'distance': '升级还需'}
        details = dict((label, public(values.get(key), self.secrets)) for key, label in labels.items() if key in values)
        return 'success', '；'.join(f'{label} {value}' for label, value in details.items() if value) or '官方会员查询成功'

    def natural_month(self):
        device = uuid4().hex
        query = {'agentType': 1, 'agentversion': '1.0', 'appKey': 'basic_pcw', 'authCookie': self.token,
                 'qyid': device, 'task_code': 'natural_month_sign', 'timestamp': millis(),
                 'typeCode': 'point', 'userId': self.uid}
        payload = {'natural_month_sign': {'agentType': '1', 'agentversion': '1', 'authCookie': self.token,
                                         'qyid': device, 'taskCode': 'iQIYI_mofhr', 'verticalCode': 'iQIYI'}}
        data = success_data(self.http.request(MONTH_SIGN, signed(query, 'UKobMjDMsDoScuWOfp6F'), payload=payload))
        if not isinstance(data, dict):
            raise TaskError('自然月签到缺少业务回执')
        if data.get('code') == 'A0000':
            display_identity(data, self.secrets)
            days = integer(data.get('signDays'))
            return 'success', f'自然月签到成功，连续 {days} 天' if days is not None else '自然月签到成功'
        if str(data.get('msg', '')).strip() in ALREADY:
            return 'alreadyComplete', '官方已确认今日签到'
        raise TaskError('自然月签到未获成功或已签到回执')

    def score(self):
        query = {'agenttype': '1', 'agentversion': '0', 'appKey': 'basic_pca', 'appver': '0', 'authCookie': self.token,
                 'channelCode': 'sign_pcw', 'dfp': self.device, 'scoreType': '1', 'srcplatform': '1', 'typeCode': 'point',
                 'userId': self.uid, 'user_agent': USER_AGENT, 'verticalCode': 'iQIYI'}
        rows = success_data(self.http.request(SCORE_SIGN, signed(query, 'DO58SzN6ip9nbJ4QkM8H')))
        if not isinstance(rows, list) or not rows or any(not isinstance(row, dict) for row in rows):
            raise TaskError('积分签到缺少逐项回执')
        states = []
        for row in rows:
            if row.get('code') == 'A0000':
                display_identity(row, self.secrets)
                states.append('success')
            elif str(row.get('message', '')).strip() in ALREADY:
                states.append('alreadyComplete')
            else:
                raise TaskError('积分签到存在未确认结果')
        if 'alreadyComplete' in states:
            return 'alreadyComplete', '官方已确认今日积分签到'
        return 'success', '各项积分签到均已确认'

    def lottery(self, number=None, chances=False):
        params = {'app_k': 'b398b8ccbaeacca840073a7ee9b7e7e6', 'app_v': '11.6.5', 'platform_id': 10,
                  'dev_os': '8.0.0', 'dev_ua': 'FRD-AL10', 'net_sts': 1, 'qyid': uuid4().hex,
                  'psp_uid': self.uid, 'psp_cki': self.token, 'psp_status': 3, 'secure_v': 1,
                  'secure_p': 'GPhone', 'req_sn': millis()}
        if chances:
            params['lottery_chance'] = 1
        receipt = self.http.request(DRAW, params)
        code = receipt.get('code')
        if code is not None and (type(code) not in (int, str) or str(code) != '0'):
            raise TaskError('普通抽奖未获成功回执')
        if chances:
            left = integer(receipt.get('daysurpluschance'))
            if left is None:
                raise TaskError('剩余抽奖次数无效')
            return left
        result = receipt.get('data') if isinstance(receipt.get('data'), dict) else receipt
        prize = next((public(result.get(key), self.secrets) for key in ('prizeName', 'prize_name', 'awardName') if result.get(key)), '')
        if not prize and (code is None or result is receipt):
            raise TaskError('普通抽奖未返回有效结果')
        display_identity(result, self.secrets)
        label = f'第 {number} 次' if number is not None else ''
        return 'success', f'{label}普通抽奖已确认' + (f' · {prize}' if prize else '')

    def chances(self):
        return 'success', f'剩余普通抽奖 {self.lottery(chances=True)} 次'

    def draw_all(self, old_limit=None):
        size = self.lottery(chances=True)
        if old_limit is not None:
            size = min(size, old_limit)
        elif size > 20:
            raise TaskError('剩余抽奖次数超过单轮上限')
        for number in range(1, size + 1):
            _, result = self.lottery(number)
            log('✅ ' + result)
            time.sleep(1)
        return 'success', f'普通抽奖已确认 {size} 次'

    def shake_once(self, allow_exhausted=False):
        bundle = {'appIds': 'iqiyi_pt_vip_iphone_video_autorenew_12m_348yuan_v2', 'supportSk2Identity': True,
                  'testMode': '0', 'iosSystemVersion': '17.4', 'bundleId': 'com.qiyi.iphone'}
        receipt = self.http.request(SHAKE, {'P00001': self.token, 'deviceID': uuid4().hex, 'version': '15.3.0',
                                           'platform': uuid4().hex[:16], 'lotteryType': 0,
                                           'actCode': '0k9GkUcjqqj4tne8', 'extendParams': json.dumps(bundle)})
        if allow_exhausted and receipt.get('msg') == '抽奖次数用完':
            return 'alreadyComplete', '官方确认摇一摇机会已用完'
        result = success_data(receipt)
        if not isinstance(result, dict):
            raise TaskError('摇一摇回执缺少奖品结果')
        prize = public(result.get('prizeName') or result.get('prize_name') or result.get('title'), self.secrets)
        return 'success', '摇一摇已确认' + (f' · {prize}' if prize else '')

    def shake_all(self, old_limit=None):
        for number in range(1, (old_limit if old_limit is not None else 20) + 1):
            state, result = self.shake_once(allow_exhausted=True)
            log(f'{STATES[state]} · 摇一摇 {number} · {result}')
            if state == 'alreadyComplete':
                return state, result
            time.sleep(3)
        if old_limit is not None:
            return 'success', f'已完成旧配置指定的 {old_limit} 次摇一摇'
        raise TaskError('达到摇一摇上限，尚未收到机会用完回执')

    def platinum_chances(self):
        for number, task in enumerate(('browseWeb', 'browseWeb', 'bookingMovie'), 1):
            success_data(self.http.request(LOTTO + 'giveTimes', {'actCode': PLATINUM_ACTIVITY, 'timesCode': task,
                                                               'P00001': self.token}))
            log(f'✅ 白金次数第 {number} 项已确认')
            time.sleep(0.5)
        return 'success', '已确认全部三项白金任务次数'

    def platinum_draw(self):
        for number in range(1, 6):
            data = success_data(self.http.request(LOTTO + 'lottery', {'actCode': PLATINUM_ACTIVITY, 'P00001': self.token}))
            if not isinstance(data, dict) or not isinstance(data.get('giftName'), str) or not data['giftName']:
                raise TaskError('白金抽奖缺少明确结果')
            log(f'✅ 白金抽奖 {number}/5 · {public(data["giftName"], self.secrets)}')
            time.sleep(1)
        return 'success', '已确认五次白金抽奖结果'

    def right(self, legacy_only=False):
        if legacy_only and self.vip_profile is not None and self.vip_profile.get('deadline') in (None, '', '非 VIP 用户'):
            return 'skipped', '官方状态无可申请的旧会员权益'
        if legacy_only and self.vip_profile is None and not self.http.dry:
            raise TaskError('未能确认旧会员账号权益，未递交请求')
        success_data(self.http.request(RIGHT, form={'code': 'k8sj74234c683f', 'P00001': self.token}))
        return 'success', '官方确认星钻等级权益请求'

    def vip_request(self, action='queryUserTask', **extra):
        data = success_data(self.http.request(VIP_TASKS + action, {'P00001': self.token, **extra}))
        if isinstance(data, dict) and 'code' in data and data['code'] not in ('A00000', 'A0000'):
            raise TaskError('会员成长任务的内层业务未获确认')
        return data

    def vip_month(self):
        data = self.vip_request(autoSign='yes')
        reward = integer(data.get('monthlyGrowthReward')) if isinstance(data, dict) else None
        if reward is None:
            raise TaskError('会员签到未返回当月成长值')
        return 'success', f'会员自动签到已确认 · 当月累计成长 {reward}'

    def pending_tasks(self):
        payload = self.vip_request()
        group = payload.get('tasks') if isinstance(payload, dict) else None
        result = group.get('daily') if isinstance(group, dict) else None
        if not isinstance(result, list):
            raise TaskError('缺少每日成长任务列表')
        items = {}
        for entry in result:
            if not isinstance(entry, dict) or not isinstance(entry.get('taskCode'), str) or not entry['taskCode'].strip():
                raise TaskError('每日成长任务缺少编号')
            name = entry['taskCode']
            if name in items or type(entry.get('status')) is not int or entry['status'] not in {0, 1, 2, 4}:
                raise TaskError('每日任务状态未知或编号重复，已停止')
            items[name] = entry
        return items

    def daily(self):
        known = set()
        for attempt in range(1, 8):
            tasks = self.pending_tasks()
            if not known.issubset(tasks):
                raise TaskError('回执丢失已跟踪的每日任务')
            known.update(tasks)
            pending = {code: row for code, row in tasks.items() if row['status'] != 1}
            log(f'📊 成长任务第 {attempt} 轮 · 全部 {len(tasks)} 项 · 待处理 {len(pending)} 项')
            if not pending:
                return 'success', f'官方确认 {len(tasks)} 项成长任务全部完成'
            if attempt == 7:
                break
            for code, row in pending.items():
                label = public(row.get('name'), self.secrets) or '成长任务'
                actions = {0: ('getTaskRewards',), 2: ('joinTask',), 4: ('notify', 'getTaskRewards')}[row['status']]
                for action in actions:
                    self.vip_request(action, taskCode=code, platform='bb136ff4276771f3', lang='zh_CN')
                    updated = self.pending_tasks()
                    if code not in updated:
                        raise TaskError('任务动作后无法查到该任务的官方状态')
                    log(f'✅ {label} · {LABELS[action]} · 官方状态 {updated[code]["status"]}')
                    if updated[code]['status'] == 1:
                        break
                time.sleep(1)
            time.sleep(10)
        raise TaskError('达到六轮处理上限，仍有未确认的成长任务')


def steps_for(service, config, account):
    direct = account['direct']
    rewards = account['old_rewards']
    direct_draw_all = direct and config['LOTTERY_ALL']
    direct_shake_all = direct and config['SHAKE_ALL']
    draw_args = () if direct_draw_all else (10,)
    shake_args = () if direct_shake_all else (account['old_limit'],)
    direct_right = direct and config['V7']
    return [
        ('查询 VIP 信息', True, service.vip_status, ()),
        ('自然月签到', direct, service.natural_month, ()),
        ('网页积分签到', direct, service.score, ()),
        ('查询抽奖次数', direct and config['CHANCES'], service.chances, ()),
        ('普通会员抽奖', direct_draw_all or direct and config['LOTTERY'] or rewards and bool(service.uid),
         service.draw_all if direct_draw_all or rewards else service.lottery, draw_args if direct_draw_all or rewards else ()),
        ('摇一摇', direct_shake_all or direct and config['SHAKE'] or rewards,
         service.shake_all if direct_shake_all or rewards else service.shake_once, shake_args if direct_shake_all or rewards else ()),
        ('领取白金抽奖次数', direct and config['GIVE_TIMES'] or rewards, service.platinum_chances, ()),
        ('白金抽奖', direct and config['PLATINUM'] or rewards, service.platinum_draw, ()),
        ('申请星钻会员权益', direct_right or rewards, service.right, (not direct_right,)),
        ('VIP 自动签到', direct and config['VIP_SIGN'], service.vip_month, ()),
        ('领取每日成长任务奖励', direct and config['DAILY_TASKS'], service.daily, ()),
        ('复核 VIP 信息', direct and (config['PLATINUM'] or config['V7']), service.vip_status, ()),
    ]


def run_account(index, size, account, dry, config, secrets):
    started = time.monotonic()
    totals = dict.fromkeys(STATES, 0)
    log(f'👤 账号 {index}/{size} · {"独立签到" if account["direct"] else "兼容旧聚合任务"}')
    fields = account['fields']
    names = ('P00001', 'P00003') if account['direct'] else ('P00001',)
    if any(not fields.get(name) for name in names):
        totals['failure'] = 1
        log(f'❌ 账号 {index} 阶段 1 · 核验 Cookie · 缺少必要凭据')
    else:
        transport = Transport(dry)
        service = Iqiyi(account, transport, secrets)
        phases = steps_for(service, config, account)
        log(f'✅ 账号 {index} 阶段 1/{len(phases) + 1} · 核验 Cookie · 参数有效')
        for phase, (label, active, action, args) in enumerate(phases, 2):
            at = time.monotonic()
            if not active:
                outcome, detail = 'skipped', '未启用该任务'
            else:
                try:
                    if not dry and phase > 2:
                        time.sleep(1)
                    outcome, detail = action(*args)
                except Offline:
                    outcome, detail = 'skipped', 'DRY_RUN_OK · 只构造请求，未联网'
                except TaskError as error:
                    outcome, detail = 'failure', str(error)
            totals[outcome] += 1
            log(f'{STATES[outcome]} · 账号 {index} · 阶段 {phase}/{len(phases) + 1} {label} · {detail} · 耗时 {time.monotonic() - at:.2f} 秒')
    duration = round(time.monotonic() - started, 3)
    log(f'📊 账号 {index} 汇总 · 阶段 {sum(totals.values())} · 耗时 {duration:.2f} 秒')
    log(' · '.join(f'{STATES[key]} {value}' for key, value in totals.items()))
    return {'account': index, 'ok': not totals['failure'], 'tasks': {'total': sum(totals.values()), **totals},
            'elapsedSeconds': duration}


PYTHON_NOTIFY = '''import importlib.util
from pathlib import Path
import sys
file, title = sys.argv[1:]
if file:
    sys.path.insert(0, str(Path(file).parent))
    spec = importlib.util.spec_from_file_location("ql_iqiyi_notify", file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    send = module.send
else:
    try:
        from notify import send
    except ImportError:
        raise SystemExit(3)
raise SystemExit(1 if send(title, sys.stdin.read()) is False else 0)
'''
JS_NOTIFY = '''
const {sendNotify} = require(process.argv[1]);
const body = require('node:fs').readFileSync(0, 'utf8');
Promise.resolve().then(() => sendNotify(process.argv[2], body))
  .then(result => { if (result === false) process.exitCode = 1; })
  .catch(() => { process.exitCode = 1; });
'''


def panel_notify(env, body):
    directories = [Path('/ql/data/scripts'), Path('/ql/scripts'), Path(__file__).resolve().parent]
    if custom := env.get('QINGLONG_NOTIFY_DIR'):
        directories.insert(0, Path(custom))
    py_files = [str(folder / 'notify.py') for folder in directories if (folder / 'notify.py').is_file()] + ['']
    js_files = [str(folder / 'sendNotify.js') for folder in directories if (folder / 'sendNotify.js').is_file()]
    hidden = {'DAILY_ACCOUNTS', 'IQIYI_COOKIES', 'IQIYI_COOKIE', 'PUSHPLUS_TOKEN', 'SENDKEY'}
    child_env = {key: value for key, value in env.items() if key not in hidden}
    calls = [[sys.executable, '-c', PYTHON_NOTIFY, file, TITLE] for file in py_files]
    calls += [['node', '-e', JS_NOTIFY, file, TITLE] for file in js_files]
    for call in calls:
        try:
            result = subprocess.run(call, env=child_env, input=body, text=True, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=20, check=False)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if result.returncode == 0:
            return True
    return False


def send_notice(env, body, dry):
    switch = env.get('QINGLONG_NOTIFY', 'auto').strip().lower() or 'auto'
    if switch not in ON | {'auto'}:
        return '未启用'
    if switch == 'auto' and 'QINGLONG_NOTIFY_SCRIPTS' in env:
        patterns = re.split(r'[,;\s]+', env['QINGLONG_NOTIFY_SCRIPTS'])
        if not any(fnmatchcase(name, pattern) for name in SELECTORS for pattern in patterns if pattern):
            return '未选中'
    if dry:
        return '断网预演'
    if panel_notify(env, body):
        return '已发送青龙通知'
    transport = Transport(False)
    if token := env.get('PUSHPLUS_TOKEN', '').strip():
        try:
            receipt = transport.request('https://www.pushplus.plus/send', payload={'token': token, 'title': TITLE, 'content': body})
            if type(receipt.get('code')) is int and receipt['code'] == 200:
                return '已发送 PushPlus'
        except TaskError:
            pass
    if key := env.get('SENDKEY', '').strip():
        try:
            receipt = transport.request('https://sctapi.ftqq.com/' + quote(key, safe='') + '.send', form={'title': TITLE, 'desp': body})
            if type(receipt.get('code')) is int and receipt['code'] == 0:
                return '已发送 Server酱'
        except TaskError:
            pass
    return '通知不可用或失败'


def main(env=None):
    env = os.environ if env is None else env
    at = time.monotonic()
    started = datetime.now().isoformat(timespec='seconds')
    keys = ('LOTTERY', 'SHAKE', 'CHANCES', 'LOTTERY_ALL', 'SHAKE_ALL', 'GIVE_TIMES', 'PLATINUM', 'V7', 'VIP_SIGN', 'DAILY_TASKS')
    results = []
    accounts = []
    error = ''
    dry = 'IQIYI_DRY_RUN' in env and env['IQIYI_DRY_RUN'].strip().lower() not in OFF
    try:
        legacy = list(legacy_rows(env))
        dry = option(env, 'IQIYI_DRY_RUN') if 'IQIYI_DRY_RUN' in env else bool(legacy and env.get('DAILY_DRY_RUN') == '1')
        config = {key: option(env, f'IQIYI_{key}') for key in keys}
        accounts = load_accounts(env, legacy)
        if not accounts:
            raise TaskError('请设置 IQIYI_COOKIES 或兼容账号变量')
    except TaskError as failure:
        error = str(failure)
    log(f'📋 {TITLE} · 开始时间 {started} · {"断网预演" if dry else "正式执行"} · 账号数 {len(accounts)}')
    if error:
        log('❌ 配置 · ' + error)
    else:
        secrets = {env.get(key, '') for key in ('PUSHPLUS_TOKEN', 'SENDKEY')}
        _ql_human_log.account_plan(accounts)
        for index, account in enumerate(accounts, 1):
            if not dry and index > 1:
                time.sleep(2)
            results.append(run_account(index, len(accounts), account, dry, config, secrets))
            log(f'📊 账号进度 {index}/{len(accounts)} ({index / len(accounts):.1%})')
    passed = sum(row['ok'] for row in results)
    failed = len(accounts) - passed
    totals = {key: sum(row['tasks'][key] for row in results) for key in ('total', *STATES.keys())}
    if error:
        status = 'configuration-error'
    elif failed:
        status = 'partial-failure' if passed else 'failure'
    else:
        status = 'dry-run' if dry else 'success'
    succeeded, preview = (0, passed) if dry else (passed, 0)
    lines = [f'📊 {TITLE} · {status} · 账号 {len(accounts)} · 成功 {succeeded} · 失败 {failed} · 预演 {preview}',
             f'阶段总数 {totals["total"]} · ' + ' · '.join(f'{STATES[key]} {totals[key]}' for key in STATES)]
    footer, _ = random_text(dry_run=dry or bool(error), timeout=3.0)
    delivered = send_notice(env, '\n'.join([*lines, footer]), dry)
    for line in lines:
        log(line)
    duration = round(time.monotonic() - at, 3)
    log(f'🏁 完成 · 耗时 {duration:.2f} 秒 · 通知 {delivered}')
    code = int(bool(error or failed))
    summary = {'task': TITLE, 'status': status, 'dryRun': dry, 'accountCount': len(accounts), 'successCount': succeeded,
               'failureCount': failed, 'dryRunPassedCount': preview, 'accounts': results, 'tasks': totals,
               'notification': delivered, 'elapsedSeconds': duration, 'finishTime': datetime.now().isoformat(timespec='seconds'),
               'exitCode': code}
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')), flush=True)
    print(footer, flush=True)
    return code


if __name__ == '__main__':
    sys.exit(main())
