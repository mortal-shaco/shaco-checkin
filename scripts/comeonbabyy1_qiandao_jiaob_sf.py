#!/usr/bin/env python3
# name: 顺丰快递积分任务
# cron: 56 9 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 核验账号,获取会话,签到礼包,积分任务,领取积分,查询余额,丰蜜,会员日

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = '顺丰快递积分任务'
_QL_LOG_MODE_VARS = ('SF_DRY_RUN',)
_QL_LOG_SCHEMA = (('stages',), ('accountCounts', ''), ('accounts',))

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


from base64 import b64encode
from datetime import datetime, timedelta, timezone
from fnmatch import fnmatchcase
from hashlib import md5
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.parse import parse_qs, unquote, urlencode, urlsplit
from urllib.request import Request, HTTPRedirectHandler, HTTPCookieProcessor, ProxyHandler, build_opener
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

TITLE = '顺丰快递积分任务'
ORIGIN = 'https://mcs-mimp-web.sf-express.com'
APP_UA = 'SFMainland_Store_Pro/9.86.0.5 CFNetwork/3860.200.71 Darwin/25.1.0'
WEB_UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1'
SYSTEM = 'MCS-MIMP-CORE'
SIGN_GIFT = '/mcs-mimp/commonPost/~memberNonactivity~integralTaskSignPlusService~automaticSignFetchPackage'
LIST_DAILY = '/mcs-mimp/commonPost/~memberNonactivity~integralTaskStrategyService~queryPointTaskAndSignFromES'
FINISH_DAILY = '/mcs-mimp/commonPost/~memberEs~taskRecord~finishTask'
REDEEM = '/mcs-mimp/commonNoLoginPost/~memberNonactivity~integralTaskStrategyService~fetchTasksReward'
POINTS = '/mcs-mimp/commonPost/~memberIntegral~userInfoService~personalInfoNew'
SHARE_LOGIN = '/mcs-mimp/share/app/shareLogin'
LOGIN_URL_PATHS = {'/mcs-mimp/share/weChat/shareGiftReceiveRedirect', '/mcs-mimp/share/app/shareRedirect'}
MINI_UA = 'Mozilla/5.0 MicroMessenger/7.0 MiniProgram'
MINI_FINISH = '/mcs-mimp/commonRoutePost/memberEs/taskRecord/finishTask'
MINI_REWARD = '/mcs-mimp/commonPost/~memberNonactivity~integralTaskStrategyService~fetchIntegral'
SKIP_POINT_TITLES = {'用行业模板寄件下单', '去新增一个收件偏好', '参与积分活动'}
SKIP_MEMBER_TYPES = {'SEND_SUCCESS', 'INVITEFRIENDS_PARTAKE_ACTIVITY', 'OPEN_SVIP', 'OPEN_NEW_EXPRESS_CARD',
                     'OPEN_FAMILY_CARD', 'CHARGE_NEW_EXPRESS_CARD', 'INTEGRAL_EXCHANGE', 'OPEN_SUPER_CARD'}
ON = {'1', 'true', 'yes', 'on'}
OFF = {'0', 'false', 'no', 'off'}
STATES = {'success': '✅ 成功', 'alreadyComplete': '☑️ 已完成', 'skipped': '⏭️ 跳过', 'failed': '❌ 失败'}
BEIJING = timezone(timedelta(hours=8))
SELECTORS = ('c1b75e3c541294ce', 'c231dec461782853', '19b2285cc7b8a82e', TITLE, 'sf', 'sf.py', 'scripts/sf.py',
             'sfsu', 'sfsu_checkin.py', 'scripts/sfsu_checkin.py', '顺丰速运签到',
             'comeonbabyy1_qiandao_jiaob_sf.py', 'scripts/comeonbabyy1_qiandao_jiaob_sf.py')


class TaskError(Exception):
    """Public-safe task failure."""


class ServiceStop(TaskError):
    def __init__(self, message, rate_limited=False):
        super().__init__(message)
        self.rate_limited = rate_limited


class RefuseRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class SFLoginRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if valid_sf_url(newurl):
            return super().redirect_request(req, fp, code, msg, headers, newurl)
        return None


def valid_sf_url(value):
    try:
        parts = urlsplit(value)
        return parts.scheme == 'https' and parts.netloc == urlsplit(ORIGIN).netloc and not parts.fragment
    except ValueError:
        return False


def log(message):
    _ql_log_print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


def load_rows(env):
    configured = env.get('SF_ACCOUNTS', '').strip()
    rows = [line for line in configured.splitlines() if line.strip()]
    rows.extend({'login_url': line.strip()} for line in env.get('sfsyUrl', '').splitlines() if line.strip())
    previous_file = env.get('SF_CONFIG', '').strip()
    if not previous_file:
        return rows
    try:
        data = json.loads(Path(previous_file).read_text(encoding='utf-8'))['sf']['accounts']
    except (OSError, KeyError, TypeError, ValueError):
        return [*rows, TaskError('无法读取 SF_CONFIG 中的 sf.accounts')]
    if not isinstance(data, list):
        return [*rows, TaskError('SF_CONFIG 的 sf.accounts 须为数组')]
    return rows + data


def parse_account(raw):
    if isinstance(raw, TaskError):
        raise raw
    try:
        account = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        raise TaskError('每个账号须为单行 JSON 对象') from None
    if not isinstance(account, dict):
        raise TaskError('每个账号须为 JSON 对象')
    fields = {}
    for key in ('cookies', 'user_id', 'sign', 'channel', 'device_id', 'user_agent', 'login_url'):
        value = account.get(key)
        if value is None:
            value = ''
        if not isinstance(value, str) or any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise TaskError(f'{key} 必须为无控制字符的文本')
        if key not in {'sign', 'user_id'} and not all(ord(char) <= 255 for char in value):
            raise TaskError(f'{key} 须使用原始 HTTP 请求字段')
        fields[key] = value.strip()
    if url := fields['login_url']:
        if not url.startswith('https://'):
            url = unquote(url)
        if (any(ord(char) <= 32 or ord(char) == 127 for char in url) or not valid_sf_url(url)
                or urlsplit(url).path not in LOGIN_URL_PATHS or not urlsplit(url).query):
            raise TaskError('login_url 须为顺丰官方登录分享地址')
        fields['login_url'] = url
        return fields, False
    if fields['cookies'] and fields['user_id']:
        return fields, False
    if all(fields[key] for key in ('sign', 'channel', 'device_id')):
        return fields, True
    raise TaskError('请提供 cookies 与 user_id、分享登录的 sign、channel 与 device_id，或 login_url')


def request_signature(timestamp, mini=False):
    prefix = 'token=' if mini else ''
    material = f'{prefix}wwesldfs29aniversaryvdld29&timestamp={timestamp}&sysCode={SYSTEM}'
    return md5(material.encode()).hexdigest()


def trace_header(route):
    trace = (str(uuid4()), str(uuid4()), None, 'fb40817085be4e398e0b6f4b08177746', 'web', '/n/ryqq/toplist/4', route)
    return '-'.join(['1', *(b64encode(part.encode()).decode() if part is not None else '0' for part in trace)])


def non_negative(value):
    if isinstance(value, (str, int)) and not isinstance(value, bool) and re.fullmatch(r'\d{1,15}', str(value)):
        return int(value)
    return None


def verified_points(value):
    amount = non_negative(value)
    if amount is None:
        raise TaskError('积分回执缺少有效数值')
    return amount


class Session:
    def __init__(self, fields, share):
        self.fields = fields
        self.share = share
        self.mini = bool(fields['login_url'])
        self.user_id = '' if share or self.mini else fields['user_id']
        self.jar = CookieJar()
        self.http = build_opener(ProxyHandler({}), RefuseRedirect(), HTTPCookieProcessor(self.jar))
        self.secrets = {fields[key] for key in ('cookies', 'sign', 'device_id', 'user_id', 'login_url') if fields[key]}
        self.secrets.update(part.split('=', 1)[1].strip() for part in fields['cookies'].split(';') if '=' in part)

    def safe(self, data):
        if not isinstance(data, (str, int)):
            return ''
        value = str(data)
        for secret in sorted(self.secrets, key=len, reverse=True):
            if secret:
                value = value.replace(secret, '[已隐藏]')
        value = re.sub(r'(?<!\d)1[3-9]\d{9}(?!\d)', '[已隐藏]', value)
        value = re.sub(r'https?://\S+|\bTASK_SUMMARY=', '[已隐藏]', value)
        value = re.sub(r'(?i)\b(?:cookie|token|sign(?:ature)?|authorization)\s*[:=]\s*\S+', '[已隐藏]', value)
        return ' '.join(value.split())[:140]

    def remember_private_fields(self, obj):
        for key in ('nickname', 'nickName', 'username', 'userName', 'displayName', 'userId'):
            if isinstance(value := obj.get(key), (str, int)) and str(value).strip():
                self.secrets.add(str(value).strip())

    def fetch(self, route, headers, payload=None):
        body = None if payload is None else json.dumps(payload).encode()
        request = Request(ORIGIN + route, data=body, headers=headers, method='POST' if body is not None else 'GET')
        try:
            with self.http.open(request, timeout=30) as response:
                raw = response.read(1_048_577)
                if response.status != 200 or len(raw) > 1_048_576:
                    raise TaskError('HTTP 状态或回执大小异常')
                result = json.loads(raw)
        except HTTPError as error:
            code = error.code
            if error.fp is not None:
                error.close()
            if code == 429:
                raise ServiceStop('服务限流（HTTP 429），本轮停止请求', rate_limited=True) from None
            if code in (401, 403, 412):
                raise ServiceStop(f'服务要求登录或验证（HTTP {code}），停止此账号') from None
            raise TaskError(f'请求失败（HTTP {code}）') from None
        except (OSError, ValueError):
            raise TaskError('请求或回执解析失败') from None
        self.secrets.update(cookie.value for cookie in self.jar)
        if not isinstance(result, dict):
            raise TaskError('回执格式异常')
        if result.get('success') is not True:
            message = self.safe(result.get('errorMessage'))
            code = str(result.get('errorCode', ''))
            if code == '429' or any(text in message for text in ('频繁', '请求过多', '限流')):
                raise ServiceStop('服务提示请求过于频繁，本轮停止请求', rate_limited=True)
            if code in {'401', '403', '412'} or any(text in message for text in ('风控', '验证码', '验证后', '重新登录', '没有资格参与活动')):
                raise ServiceStop('服务需要登录、验证或活动资格，停止此账号')
            raise TaskError(message or '接口未确认业务成功')
        obj = result.get('obj')
        if isinstance(obj, dict):
            if isinstance(obj.get('token'), str):
                self.secrets.add(obj['token'])
            self.remember_private_fields(obj)
        return obj

    def open_session(self):
        if self.mini:
            return self.open_login_url()
        if not self.share:
            return 'success', '复用已配置的账户 Cookie'
        params = urlencode({'bizCode': '622', 'source': 'SFAPP', 'sign': unquote(self.fields['sign'])})
        obj = self.fetch(f'{SHARE_LOGIN}?{params}', {
            'User-Agent': self.fields['user_agent'] or APP_UA, 'Accept-Language': 'zh-CN,zh-Hans;q=0.9',
            'Content-Type': 'application/json', 'priority': 'u=3, i',
        })
        identity = obj.get('userId') if isinstance(obj, dict) else None
        if not isinstance(identity, (int, str)) or not str(identity).strip() or not list(self.jar):
            raise TaskError('分享登录未返回用户编号和有效会话')
        self.user_id = str(identity).strip()
        self.secrets.add(self.user_id)
        return 'success', '分享登录已确认'

    def open_login_url(self):
        opener = build_opener(ProxyHandler({}), SFLoginRedirect(), HTTPCookieProcessor(self.jar))
        req = Request(self.fields['login_url'], headers={'User-Agent': self.fields['user_agent'] or MINI_UA,
                                                         'platform': 'MINI_PROGRAM'})
        try:
            with opener.open(req, timeout=30):
                pass
        except HTTPError as error:
            code = error.code
            if error.fp is not None:
                error.close()
            if code == 429:
                raise ServiceStop('顺丰登录限流，本轮停止请求', rate_limited=True) from None
            if code in (401, 403, 412):
                raise ServiceStop('顺丰登录要求验证，停止此账号') from None
            raise TaskError(f'登录分享地址未完成（HTTP {code}）') from None
        except (OSError, ValueError):
            raise TaskError('登录分享地址失败，请从本人顺丰账号重新获取') from None
        cookies = {cookie.name: cookie.value for cookie in self.jar if cookie.domain.lstrip('.') in {
            'mcs-mimp-web.sf-express.com', 'sf-express.com',
        }}
        self.user_id = cookies.get('_login_user_id_', '').strip()
        if not self.user_id or not cookies.get('_login_mobile_'):
            raise TaskError('顺丰分享地址未返回完整登录会话')
        self.secrets.update(cookies.values())
        return 'success', '已确认微信小程序会话'

    def post(self, route, body, *, activity=False):
        if self.mini:
            timestamp = str(time.time_ns() // 1_000_000)
            headers = {'User-Agent': self.fields['user_agent'] or MINI_UA, 'Accept': 'application/json, text/plain, */*',
                       'Content-Type': 'application/json;charset=UTF-8', 'platform': 'MINI_PROGRAM',
                       'sysCode': SYSTEM, 'timestamp': timestamp, 'signature': request_signature(timestamp, mini=True)}
            if activity:
                headers['channel'] = 'wxwdsj'
            return self.fetch(route, headers, body)
        referer = '/superWelfare?citycode=&cityname=&tab=0'
        if route == SIGN_GIFT:
            referer = '/superWelfare?' + urlencode({'userId': self.user_id, 'path': '/superWelfare',
                                                    'supportShare': 'YES', 'from': 'appIndex', 'tab': '1'})
        elif route == FINISH_DAILY:
            referer = '/home?from=qqjrwzx515&WC_AC_ID=111&WC_REPORT=111'
        elif route == POINTS:
            referer = '/home?' + urlencode({'redirectUri': '/myPoints', 'userId': self.user_id, 'from': 'appqiandao'})
        timestamp = str(time.time_ns() // 1_000_000)
        headers = {'User-Agent': self.fields['user_agent'] or WEB_UA, 'Content-Type': 'application/json',
                   'Accept': 'application/json, text/plain, */*', 'Accept-Encoding': 'identity',
                   'timestamp': timestamp, 'signature': request_signature(timestamp), 'sw8': trace_header(route),
                   'syscode': SYSTEM, 'platform': 'SFAPP', 'Origin': ORIGIN, 'Referer': ORIGIN + referer,
                   'Cache-Control': 'no-cache', 'Accept-Language': 'zh-CN,zh;q=0.9', 'Pragma': 'no-cache'}
        if not self.share:
            headers['Cookie'] = self.fields['cookies']
        if channel := ('appqiandao' if route == POINTS else self.fields['channel']):
            headers['channel'] = channel
        if route in (SIGN_GIFT, POINTS) and self.fields['device_id']:
            headers['deviceid'] = self.fields['device_id']
        return self.fetch(route, headers, body)

    def task_fields(self):
        return {'channelType': '1', 'deviceId': self.fields['device_id'] or None}


def daily_code(task):
    direct = task.get('taskCode')
    if isinstance(direct, (int, str)) and str(direct):
        return str(direct)
    redirect = task.get('buttonRedirect')
    if not isinstance(redirect, str):
        return ''
    for candidate in (redirect, unquote(redirect)):
        try:
            params = parse_qs(urlsplit(candidate).query)
        except ValueError:
            continue
        encoded = params.get('_ug_view_param', [''])[0]
        if not encoded:
            _, _, encoded = candidate.partition('_ug_view_param=')
        raw = unquote(encoded)
        try:
            data = json.loads(raw)
            if isinstance(data, dict) and isinstance(data.get('taskId'), (int, str)):
                return str(data['taskId'])
        except ValueError:
            match = re.search(r'"taskId"\s*:\s*"([^"\r\n]+)"', raw)
            if match:
                return match[1]
    return ''


class Report:
    def __init__(self, account_index, total_accounts):
        self.index = account_index
        self.started = time.monotonic()
        self.counts = dict.fromkeys(STATES, 0)
        self.points = 0
        self.balance = None
        self.streak = 0
        self.stopped = False
        self.rate_limited = False
        self.duplicate = False
        self.results = []
        log(f'👤 开始账号 {account_index}/{total_accounts}')

    def step(self, label, operation):
        started = time.monotonic()
        number = sum(self.counts.values()) + 1
        log(f'▶️ 账号 {self.index} · 阶段 {number} · {label}')
        if self.stopped:
            flag, detail = 'skipped', '服务限制后已停止请求'
        else:
            try:
                flag, detail = operation()
            except ServiceStop as error:
                self.stopped = True
                self.rate_limited = error.rate_limited
                flag, detail = 'failed', str(error)
            except TaskError as error:
                flag, detail = 'failed', str(error)
        self.counts[flag] += 1
        elapsed = round(time.monotonic() - started, 3)
        self.results.append({'stage': label, 'status': flag, 'detail': detail, 'durationSeconds': elapsed})
        log(f'{STATES[flag]} · {detail} · 耗时 {elapsed:.2f} 秒')
        return flag != 'failed'

    def summary(self):
        phases = sum(self.counts.values())
        log(f'📊 账号 {self.index} 统计 · 阶段共 {phases} · 连续签到 {self.streak} 天 · 新增积分 {self.points}')
        for status, count in self.counts.items():
            log(f'{STATES[status]} {count}')
        return {'account': self.index, 'total': phases, **self.counts, 'streakDays': self.streak,
                'earnedPoints': self.points, 'balance': self.balance, 'duplicate': self.duplicate,
                'stages': self.results,
                'durationSeconds': round(time.monotonic() - self.started, 3)}


def run_steps(report, row, dry, processed, allowed, scope, coupon):
    def parse():
        nonlocal fields, share
        fields, share = parse_account(row)
        if fields['login_url']:
            return 'success', '使用微信小程序登录分享地址'
        return 'success', '使用分享登录凭据' if share else '使用 Cookie 和用户编号'

    fields, share = None, False
    if not report.step('核验账号配置', parse):
        return
    identity = (fields['login_url'], unquote(fields['sign']), fields['user_id'], fields['cookies'])
    if identity in processed['credentials']:
        report.duplicate = True
        report.step('同凭据去重', lambda: ('skipped', '本轮已处理相同凭据'))
        return
    processed['credentials'].add(identity)
    if scope == 'activities' and not fields['login_url']:
        report.duplicate = True
        report.step('选择功能', lambda: ('skipped', '该账号无微信小程序活动凭据'))
        return
    if dry:
        preview = ['签到礼包、积分任务与查询'] if scope != 'activities' else []
        if share and preview:
            preview.append('含分享登录及查询余额')
        if fields['login_url'] and scope != 'points':
            preview.extend(('丰蜜任务及领取', '每月 26 至 28 日会员日任务'))
            if coupon:
                preview.append('已显式允许生活特权免费券')
        for label in preview:
            report.step(label, lambda: ('skipped', f'DRY_RUN_OK {label}，未联网'))
        return
    session = Session(fields, share)
    if not report.step('建立登录会话', session.open_session):
        return
    plan = {
        'points': scope != 'activities',
        'activities': scope != 'points' and session.mini,
        'balance': scope != 'activities' and (session.mini or share),
    }
    active = [kind for kind, enabled in plan.items() if enabled and session.user_id not in processed[kind]]
    if not active:
        report.duplicate = True
        report.step('同账号去重', lambda: ('skipped', '本轮已覆盖此账号的相同功能'))
        return
    for kind in active:
        processed[kind].add(session.user_id)
    if 'points' in active:
        run_points(report, session, allowed)
    if 'balance' in active and not report.stopped:
        def balance():
            obj = session.post(LIST_DAILY, session.task_fields()) if session.mini else session.post(POINTS, {})
            field = 'totalPoint' if session.mini else 'availablePoints'
            report.balance = verified_points(obj.get(field) if isinstance(obj, dict) else None)
            return 'success', f'当前积分余额 {report.balance}'
        report.step('查询当前积分余额', balance)
    if 'activities' in active and not report.stopped:
        run_honey(report, session, coupon)
        if not report.stopped:
            run_member_day(report, session)


def run_points(report, session, allowed):

    def sign():
        obj = session.post(SIGN_GIFT, {'comeFrom': 'vioin', 'channelFrom': 'WEIXIN' if session.mini else 'SFAPP'})
        if not isinstance(obj, dict):
            raise TaskError('签到回执缺少结果对象')
        packages = obj.get('integralTaskSignPackageVOList', [])
        if not isinstance(packages, list) or any(not isinstance(pack, dict) for pack in packages):
            raise TaskError('签到礼包回执格式异常')
        report.streak = non_negative(obj.get('countDay')) or 0
        for pack in packages:
            name = session.safe(pack.get('commodityName')) or '未提供'
            expiry = session.safe(pack.get('invalidDate')) or '未提供'
            log(f'🎁 签到礼包 {name} · 有效期 {expiry}')
        if session.mini:
            report.streak += 1
        flag = 'alreadyComplete' if obj.get('hasFinishSign') == 1 or (session.mini and not packages) else 'success'
        return flag, f'官方签到回执已确认 · 连续 {report.streak} 天 · 礼包 {len(packages)} 个'

    def list_daily():
        obj = session.post(LIST_DAILY, session.task_fields())
        tasks = obj.get('taskTitleLevels') if isinstance(obj, dict) else None
        if not isinstance(tasks, list) or any(not isinstance(task, dict) for task in tasks):
            raise TaskError('每日积分任务回执结构异常')
        items.extend(tasks)
        if session.mini:
            return 'success', f'查到 {len(tasks)} 项积分任务 · 当前积分 {verified_points(obj.get("totalPoint"))}'
        return 'success', f'查到 {len(tasks)} 项积分任务'

    def finish(code):
        session.post(MINI_FINISH if session.mini else FINISH_DAILY, {'taskCode': code})
        return 'success', '官方确认完成允许的每日任务'

    def reward():
        obj = session.post(REDEEM, session.task_fields())
        if not isinstance(obj, list) or any(not isinstance(row, dict) for row in obj):
            raise TaskError('积分领取回执格式异常')
        report.points = sum(verified_points(row.get('point', 0)) for row in obj)
        return 'success', f'官方确认领取 {report.points} 积分'

    def mini_reward(task, code):
        task_id, strategy = task.get('taskId'), task.get('strategyId')
        if not code or not task_id or not strategy:
            raise TaskError('积分奖励回执缺少任务与策略编号')
        session.post(MINI_REWARD, {'taskCode': code, 'taskId': task_id, 'strategyId': strategy,
                                   'deviceId': session.fields['device_id'] or None})
        return 'success', '官方确认积分领取'

    def invalid_daily():
        raise TaskError('每日任务状态或编号与约定不符')

    report.step('签到并领取礼包', sign)
    if report.stopped:
        return
    time.sleep(random.uniform(2, 5))
    items = []
    needed = False
    submitted = set()
    if report.step('查询每日积分任务', list_daily):
        for task in items:
            if report.stopped:
                return
            title = session.safe(task.get('title')) or '未命名任务'
            status = task.get('status')
            code = daily_code(task)
            if (not session.mini and task.get('taskPeriod') != 'D') or (session.mini and title in SKIP_POINT_TITLES):
                report.step(title, lambda: ('skipped', '非日常任务'))
            elif type(status) is not int:
                report.step(title, invalid_daily)
            elif status == 3:
                report.step(title, lambda: ('alreadyComplete', '任务及奖励已完成'))
            elif status == 2:
                if session.mini:
                    report.step(title, lambda: mini_reward(task, code))
                else:
                    needed = True
                    report.step(title, lambda: ('alreadyComplete', '任务已完成，等待领取'))
            elif status != 1 or not code:
                report.step(title, invalid_daily)
            elif code not in allowed or code in submitted:
                report.step(title, lambda: ('skipped', '不在允许清单或本轮已执行'))
            else:
                submitted.add(code)
                time.sleep(random.uniform(10, 15))
                if report.step(title, lambda: finish(code)):
                    if session.mini:
                        report.step(title + '奖励', lambda: mini_reward(task, code))
                    else:
                        needed = True
        if session.mini:
            return
        if needed:
            report.step('领取已完成任务积分', reward)
        else:
            report.step('领取已完成任务积分', lambda: ('skipped', '没有已确认可领取的奖励'))


def activity_route(service, action):
    return f'/mcs-mimp/commonPost/~memberNonactivity~{service}~{action}'


def require_records(value, label):
    if isinstance(value, list) and all(isinstance(row, dict) for row in value):
        return value
    raise TaskError(f'{label}回执格式异常')


def require_object(value, label):
    if isinstance(value, dict):
        return value
    raise TaskError(f'{label}回执格式异常')


def confirmed(session, route, payload, label):
    obj = session.post(route, payload, activity=True)
    product = session.safe(obj.get('productName')) if isinstance(obj, dict) else ''
    return 'success', f'{label} · {product}' if product else label


def run_honey(report, session, coupon):
    service = 'receiveExchangeIndexService'
    index = activity_route(service, 'indexData')
    tasks = []
    rewards = []

    def list_honey():
        obj = require_object(session.post(activity_route(service, 'taskDetail'), {}, activity=True), '丰蜜任务')
        tasks.extend(require_records(obj.get('list', []), '丰蜜任务'))
        return 'success', f'查到 {len(tasks)} 项丰蜜任务'

    def read_honey(collect=False):
        obj = require_object(session.post(index, {'inviteUserId': ''}, activity=True), '丰蜜首页')
        amount = verified_points(obj.get('usableHoney'))
        if collect:
            rewards.extend(require_records(obj.get('taskDetail', []), '丰蜜奖励'))
        deadline = session.safe(obj.get('activityEndTime'))
        return 'success', f'当前丰蜜 {amount}' + (f' · 活动截止 {deadline}' if deadline else '')

    def receive(kind):
        route = activity_route(service, 'receiveHoney')
        try:
            return confirmed(session, route, {'taskType': kind}, '已领取丰蜜奖励')
        except ServiceStop:
            raise
        except TaskError as error:
            if str(error) in {'已领取', '该任务已领取', '奖励已领取', '任务奖励已领取'}:
                return 'alreadyComplete', '官方回执显示已领取丰蜜'
            raise

    if report.step('查询丰蜜任务', list_honey):
        submitted = set()
        for item in tasks:
            if report.stopped:
                return
            kind = item.get('taskType')
            code = item.get('taskCode')
            label = '丰蜜 · ' + (session.safe(kind) or '未命名任务')
            if item.get('status') == 3:
                report.step(label, lambda: ('alreadyComplete', '任务已完成'))
            elif kind == 'BEES_GAME_TASK_TYPE':
                report.step(label, lambda: ('skipped', '请在顺丰客户端完成大冒险，脚本领取服务端已确认的奖励'))
            elif kind == 'DAILY_VIP_TASK_TYPE' and coupon:
                report.step(label, lambda: take_coupon(session, code))
            elif kind == 'DAILY_VIP_TASK_TYPE':
                report.step(label, lambda: ('skipped', '生活特权券未授权（SF_AUTO_COUPON=1）'))
            elif isinstance(code, (str, int)) and code and code not in submitted:
                submitted.add(code)
                report.step(label, lambda: confirmed(session, FINISH_DAILY, {'taskCode': code}, '已完成丰蜜任务'))
            else:
                report.step(label, lambda: ('skipped', '无可用任务编号或已提交'))
    if report.stopped:
        return
    if report.step('查询当前丰蜜及可领取奖励', lambda: read_honey(True)):
        for kind in dict.fromkeys(item['type'] for item in rewards if isinstance(item.get('type'), str) and item['type']):
            if report.stopped:
                return
            report.step('领取丰蜜 · ' + session.safe(kind), lambda: receive(kind))
        if rewards and not report.stopped:
            report.step('复核丰蜜余额', read_honey)


def take_coupon(session, code):
    if not isinstance(code, (str, int)) or not code:
        raise TaskError('生活特权券缺少任务编号')
    route = '/mcs-mimp/commonPost/~memberGoods~mallGoodsLifeService~list'
    query = {'memGrade': 2, 'categoryCode': 'SHTQ', 'showCode': 'SHTQWNTJ'}
    groups = require_records(session.post(route, query, activity=True), '生活特权券列表')
    for group in groups:
        for item in require_records(group.get('goodsList', []), '生活特权券'):
            left = non_negative(item.get('exchangeTimesLimit')) or 0
            cost = non_negative(item.get('exchangePoints'))
            if left and cost == 0 and item.get('goodsNo'):
                order = {'from': 'Point_Mall', 'orderSource': 'POINT_MALL_EXCHANGE', 'goodsNo': item['goodsNo'],
                         'quantity': 1, 'taskCode': code}
                return confirmed(session, '/mcs-mimp/commonPost/~memberGoods~pointMallService~createOrder', order,
                                 '免费生活特权券领取成功')
    return 'skipped', '没有能确认需零积分的生活特权券'


def run_member_day(report, session):
    if not 26 <= datetime.now(BEIJING).day <= 28:
        report.step('会员日日期', lambda: ('skipped', '北京时间每月 26 至 28 日执行'))
        return
    info = {}
    tasks = []
    index = 'memberDayIndexService'
    activity = 'activityTaskService'
    context = {'activityCode': 'MEMBER_DAY', 'channelType': 'MINI_PROGRAM'}

    def read_index():
        obj = session.post(activity_route(index, 'index'), {'inviteUserId': ''}, activity=True)
        info.update(require_object(obj, '会员日活动'))
        return 'success', '会员日活动可用'

    def task_list():
        rows = session.post(activity_route(activity, 'taskList'), context, activity=True)
        tasks.extend(require_records(rows, '会员日任务'))
        return 'success', f'查到 {len(tasks)} 项会员日任务'

    if not report.step('查询会员日', read_index):
        return
    if info.get('canReceiveInviteAward') is True:
        report.step('领取会员日可用邀请奖励', lambda: confirmed(session, activity_route(index, 'receiveInviteAward'),
                                                         {'inviteUserId': ''}, '已领取会员日邀请奖励'))
    draws = non_negative(info.get('lotteryNum')) or 0
    for number in range(min(draws, 100)):
        if report.stopped or not report.step(f'会员日抽奖 {number + 1}/{draws}', lambda: confirmed(
                session, activity_route('memberDayLotteryService', 'lottery'), {}, '会员日抽奖完成')):
            break
    if report.step('查询会员日任务', task_list):
        for task in tasks:
            if report.stopped:
                return
            run_member_task(report, session, task, context)
    if not report.stopped:
        run_member_packets(report, session)


def run_member_task(report, session, task, context):
    title = '会员日 · ' + (session.safe(task.get('taskName')) or '未命名任务')
    kind = task.get('taskType')
    state = task.get('status')
    if not isinstance(kind, str) or not kind or kind in SKIP_MEMBER_TYPES:
        report.step(title, lambda: ('skipped', '缺少任务类型或需真实消费/邀请'))
        return
    if state not in (1, 2):
        report.step(title, lambda: ('alreadyComplete', '该任务当前无需执行或领取'))
        return
    repeats = (non_negative(task.get('restFinishTime')) or 0) if state == 2 else 0
    code = task.get('taskCode') or kind
    for index in range(min(repeats, 100)):
        if not report.step(f'{title} {index + 1}/{repeats}', lambda: confirmed(
                session, FINISH_DAILY, {'taskCode': code}, '会员日任务已完成')):
            return
    report.step(title + '奖励', lambda: confirmed(session, activity_route('activityTaskService', 'fetchMixTaskReward'),
                                            {**context, 'taskType': kind}, '会员日任务奖励已领取'))


def run_member_packets(report, session):
    service = 'memberDayPacketService'
    counts = {}

    def read_packets():
        obj = session.post(activity_route(service, 'redPacketStatus'), {}, activity=True)
        packets = require_records(require_object(obj, '会员日红包').get('packetList', []), '会员日红包')
        for packet in packets:
            level, count = non_negative(packet.get('level')), non_negative(packet.get('count'))
            if level is None or not 1 <= level <= 8 or count is None or count > 256:
                raise TaskError('会员日红包级别或数量异常')
            counts[level] = count
        return 'success', '红包余额 ' + ('、'.join(f'{k} 级 {v} 个' for k, v in sorted(counts.items())) or '无')

    if not report.step('查询会员日红包', read_packets):
        return
    for level in range(1, 8):
        while counts.get(level, 0) >= 2:
            if report.stopped or not report.step(f'合成会员日 {level} 级红包', lambda: confirmed(
                    session, activity_route(service, 'redPacketMerge'), {'level': level, 'num': 2}, '红包已合成')):
                break
            counts[level] -= 2
            counts[level + 1] = counts.get(level + 1, 0) + 1
    if report.stopped:
        return
    if counts.get(8, 0):
        report.step('提取会员日 8 级红包', lambda: confirmed(session, activity_route(service, 'redPacketDraw'),
                                                     {'level': '8'}, '已提取会员日红包'))
    else:
        report.step('提取会员日 8 级红包', lambda: ('skipped', '暂无 8 级红包可提取'))


PYTHON_NOTIFICATION = '''import importlib.util
from pathlib import Path
import sys
file, title = sys.argv[1:]
if file:
    sys.path.insert(0, str(Path(file).parent))
    spec = importlib.util.spec_from_file_location("ql_sf_notify", file)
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
JS_NOTIFICATION = '''
const {sendNotify} = require(process.argv[1]);
const body = require('node:fs').readFileSync(0, 'utf8');
Promise.resolve().then(() => sendNotify(process.argv[2], body))
  .then(result => { if (result === false) process.exitCode = 1; })
  .catch(() => { process.exitCode = 1; });
'''


def send_summary(env, body, dry):
    mode = env.get('QINGLONG_NOTIFY', 'auto').strip().lower() or 'auto'
    if mode in OFF:
        return '已关闭'
    if mode not in ON | {'auto'}:
        return '通知开关无效'
    if mode == 'auto' and 'QINGLONG_NOTIFY_SCRIPTS' in env:
        selectors = re.split(r'[,;\s]+', env['QINGLONG_NOTIFY_SCRIPTS'])
        if not any(fnmatchcase(name, selector) for name in SELECTORS for selector in selectors if selector):
            return '未选中'
    if dry:
        return '断网预演'
    return qinglong_push(env, body)


def qinglong_push(env, body):
    directories = [Path('/ql/data/scripts'), Path('/ql/scripts'), Path(__file__).resolve().parent]
    if custom := env.get('QINGLONG_NOTIFY_DIR'):
        directories.insert(0, Path(custom))
    py_files = [str(folder / 'notify.py') for folder in directories if (folder / 'notify.py').is_file()] + ['']
    js_files = [str(folder / 'sendNotify.js') for folder in directories if (folder / 'sendNotify.js').is_file()]
    child_env = {key: value for key, value in env.items() if not key.startswith('SF_') and key != 'sfsyUrl'}
    jobs = [[sys.executable, '-c', PYTHON_NOTIFICATION, path, TITLE] for path in py_files]
    jobs += [['node', '-e', JS_NOTIFICATION, path, TITLE] for path in js_files]
    for job in jobs:
        try:
            proc = subprocess.run(job, env=child_env, input=body, text=True, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, timeout=20, check=False)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if proc.returncode == 0:
            return '已发送'
    return '不可用或失败'


def main(env=None):
    env = os.environ if env is None else env
    started = time.monotonic()
    started_at = datetime.now(BEIJING).isoformat(timespec='seconds')
    mode = env.get('SF_DRY_RUN', env.get('SFSU_DRY_RUN', '0')).strip().lower()
    dry = mode in ON
    coupon = env.get('SF_AUTO_COUPON', '0').strip().lower() in ON
    scope = env.get('SF_MODE', 'all').strip().lower()
    allowed = {code.strip() for code in env.get('SF_TASK_CODES', '').split(',') if code.strip()}
    problem = ''
    rows = load_rows(env)
    try:
        delay_max = max(0, min(int(env.get('SF_RANDOM_DELAY_MAX', '0').strip() or '0'), 86400))
    except ValueError:
        delay_max, problem = 0, 'SF_RANDOM_DELAY_MAX 须为整数秒数'
    if not problem and not rows:
        problem = '请填写 SF_ACCOUNTS，或提供旧配置 SF_CONFIG / sfsyUrl'
    if mode not in ON | OFF:
        problem = 'SF_DRY_RUN 须为布尔开关'
    if scope not in {'all', 'points', 'activities'}:
        problem = 'SF_MODE 须为 all、points 或 activities'
    log(f'📋 {TITLE} · {"断网预演" if dry else "正式执行"} · 功能 {scope if not problem else "配置待核对"} · 配置账号 {len(rows)}')
    log(f'🕒 开始时间 {started_at}')
    outcomes = []
    processed = {key: set() for key in ('credentials', 'points', 'activities', 'balance')}
    rate_limited = False
    if problem:
        log(f'❌ 配置 · {problem}')
    else:
        if delay_max and not dry:
            delay = random.randint(0, delay_max)
            log(f'⏳ 启动随机延迟 {delay} 秒')
            time.sleep(delay)
        _ql_human_log.account_plan(rows)
        for index, row in enumerate(rows, 1):
            report = Report(index, len(rows))
            if rate_limited:
                report.duplicate = True
                report.step('安全停止', lambda: ('skipped', '顺丰服务限流，后续账号本轮跳过'))
            else:
                run_steps(report, row, dry, processed, allowed, scope, coupon)
                rate_limited = report.rate_limited
            outcomes.append(report.summary())
    failed = sum(bool(outcome['failed']) for outcome in outcomes)
    skipped = sum(not outcome['failed'] and outcome['duplicate'] for outcome in outcomes)
    already = sum(not outcome['failed'] and not outcome['duplicate'] and bool(outcome['alreadyComplete'])
                  and all(item['status'] in {'skipped', 'alreadyComplete'} for item in outcome['stages'][2:])
                  for outcome in outcomes)
    succeeded = len(outcomes) - failed - skipped - already
    if problem:
        status = 'configuration-error'
    elif failed:
        status = 'partial-failure' if succeeded or already else 'failure'
    else:
        status = 'dry-run' if dry else 'success'
    phases = {key: sum(outcome[key] for outcome in outcomes) for key in STATES}
    points = sum(outcome['earnedPoints'] for outcome in outcomes)
    account_outcome = '预演通过' if dry else '成功'
    lines = [f'📊 {TITLE} · {status} · 账号 {len(rows)}', f'🕒 开始时间 {started_at}',
             f'账号统计 · ✅ {account_outcome} {succeeded} · ☑️ 已完成 {already} · ⏭️ 跳过 {skipped} · ❌ 失败 {failed}',
             f'任务统计 · 阶段共 {sum(phases.values())}', *[f'任务 · {STATES[key]} {value}' for key, value in phases.items()],
             f'本轮新增积分 {points}']
    for result in outcomes:
        if result['balance'] is not None:
            lines.append(f'账号 {result["account"]} · 当前积分 {result["balance"]}')
        for item in result['stages']:
            if item['status'] == 'failed':
                lines.append(f'账号 {result["account"]} · {item["stage"]} · {item["detail"]}')
    if problem:
        lines.append(f'配置 · {problem}')
    footer, _ = random_text(dry_run=dry or bool(problem) or rate_limited)
    notified = send_summary(env, '\n'.join([*lines, footer]), dry or bool(problem))
    for line in lines:
        log(line)
    elapsed = round(time.monotonic() - started, 3)
    log(f'🏁 完成 · 耗时 {elapsed:.2f} 秒 · 通知 {notified}')
    record = {'task': TITLE, 'mode': 'dry-run' if dry else 'live', 'status': status, 'accounts': len(rows),
              'failedAccounts': failed, 'accountCounts': {'success': succeeded, 'alreadyComplete': already,
                                                         'skipped': skipped, 'failed': failed},
              'configurationErrors': int(bool(problem)), 'stages': phases,
              'accountResults': outcomes, 'earnedPoints': points, 'notification': notified, 'durationSeconds': elapsed}
    _ql_log_print('TASK_SUMMARY=' + json.dumps(record, ensure_ascii=False, separators=(',', ':')), flush=True)
    print(footer, flush=True)
    return int(bool(problem or failed))


if __name__ == '__main__':
    sys.exit(main())
