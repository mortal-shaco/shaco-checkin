#!/usr/bin/env python3
# name: SSL证书检查
# cron: 10 2 * * *
# new Env("SSL证书检查")
# SSL 证书检查脚本
# - 通过 Cloudflare API 自动获取域名 A 记录列表
# - 批量检查多个域名的 SSL 证书状态
# - 获取证书到期时间、剩余天数、颁发者等信息
# - 分类显示正常、警告、过期和检查失败的证书
# 上游：CN-Grace/QinglongScripts，SSL.py；许可证：MIT。
# 原始版本：a40a2b080e0160bd8e0b0b807081115537b87153
# 本维护版本继续采用 MIT 许可证，保留上游署名及说明。
"""SSL_ACCOUNTS 每个非空行为一个 JSON 对象：
{"token":"占位凭据","zone_ids":["区域标识"],"domains":["example.com"]}
或使用 email 和 key 字段代替 token。区域及域名顺序一一对应。
兼容 CF_API_TOKEN，或 CF_API_EMAIL + CF_API_KEY，以及逗号分隔的
CF_ZONE_IDS / CF_DOMAINS。SSL_WARNING_DAYS 默认30；SSL_DRY_RUN=1断网预演。
Token 在 Cloudflare 个人资料/API Tokens 创建，授予指定区域 DNS Read 权限；
Zone ID 在区域概览右侧获取，domains 填区域主域名。Global API Key 在个人资料
获取并配登录邮箱；推荐使用范围受限的 Token。预演不验证凭据或证书。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import json
import math
import os
import re
import socket
import ssl
import sys
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta


_QL_LOG_TITLE = 'SSL证书检查'
_QL_LOG_MODE_VARS = ('SSL_DRY_RUN',)
_QL_LOG_SCHEMA = (('taskStatistics',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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
    if text.startswith(('{', '[')):
        try:
            event = _ql_log_json.loads(text)
        except ValueError:
            event = None
        if isinstance(event, (dict, list)):
            return print(*values, sep=sep, end=end, file=file, flush=flush)
    _ql_human_log.human(text)
# qinglong-human-log: end

def _ql_log_account_entry(values, index):
    if type(values) not in {list, tuple, set, range} or not values:
        return
    _ql_human_log._start()
    if _ql_human_log.total is None:
        _ql_human_log.total = len(values)
        _ql_human_log._line(f'📝 账号数量：{len(values)}')
    if index is None:
        index = (len(_ql_human_log.completed) + (1 if _ql_human_log.current is not None else 0)) + 1
    if type(index) is not int or index < 1 or index == _ql_human_log.current or index in _ql_human_log.completed:
        return
    if _ql_human_log.current is not None:
        _ql_human_log._account_end()
    _ql_human_log.current = index
    _ql_human_log._line(f'==== 账号 {index}/{_ql_human_log.total} 开始 ====')



PORTS = [443, 8443, 4443, 4433, 9443]
TIMEOUT = 10
MAX_BYTES = 2 * 1024 * 1024
DISABLED = {"0", "false", "no", "off"}
TRUE = {"1", "true", "yes", "on"}
TITLE = "SSL证书检查"
TZ = timezone(timedelta(hours=8))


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
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")


def log(message):
    for line in str(message).splitlines():
        _ql_log_print(f"[{stamp()[11:]}] {line}", flush=True)


class TaskError(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise TaskError("API 重定向被拒绝")


def domain_name(value):
    if not isinstance(value, str):
        raise TaskError("域名必须为文本")
    try:
        host = value.strip().rstrip('.').encode('idna').decode('ascii').lower()
    except UnicodeError:
        raise TaskError("域名格式无效") from None
    if len(host) > 253 or not host or any(
        not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
        for part in host.split('.')
    ):
        raise TaskError("域名格式无效")
    return host


def list_value(value):
    if isinstance(value, str):
        value = [s.strip() for s in value.split(',') if s.strip()]
    if not isinstance(value, list) or not value:
        raise TaskError("区域和域名列表不能为空")
    return value


def validate_account(account):
    if not isinstance(account, dict):
        raise TaskError("账号行必须为 JSON 对象")
    token = account.get('token', '')
    email, key = account.get('email', ''), account.get('key', '')
    for item in (token, email, key):
        if not isinstance(item, str) or any(ord(c) < 32 or ord(c) == 127 for c in item):
            raise TaskError("认证字段格式无效")
    if not token.strip() and not (email.strip() and key.strip()):
        raise TaskError("缺少 token 或配套 email/key")
    zones = list_value(account.get('zone_ids'))
    domains = list_value(account.get('domains'))
    if len(zones) != len(domains):
        raise TaskError("区域标识和主域名数量不一致")
    if any(not isinstance(z, str) or not re.fullmatch(r'[a-fA-F0-9]{32}', z) for z in zones):
        raise TaskError("Zone ID 必须为32位十六进制标识")
    return {'token': token, 'email': email, 'key': key,
            'zone_ids': zones, 'domains': [domain_name(d) for d in domains]}


def account_inputs():
    raw = os.environ.get('SSL_ACCOUNTS', '')
    if raw.strip():
        return [line.strip() for line in raw.splitlines() if line.strip()]
    if any(os.environ.get(k, '').strip() for k in ('CF_API_TOKEN', 'CF_API_EMAIL', 'CF_API_KEY')):
        return [json.dumps({'token': os.environ.get('CF_API_TOKEN', ''),
                            'email': os.environ.get('CF_API_EMAIL', ''),
                            'key': os.environ.get('CF_API_KEY', ''),
                            'zone_ids': os.environ.get('CF_ZONE_IDS', ''),
                            'domains': os.environ.get('CF_DOMAINS', '')})]
    raise TaskError("未配置 SSL_ACCOUNTS 或兼容 Cloudflare 认证变量")


def get_cloudflare_a_records(account, zone_id, domain):
    headers = {'Accept': 'application/json', 'Content-Type': 'application/json'}
    if account['token'].strip():
        headers['Authorization'] = 'Bearer ' + account['token']
    else:
        headers['X-Auth-Email'] = account['email']
        headers['X-Auth-Key'] = account['key']
    opener = urllib.request.build_opener(NoRedirect())
    names = set()
    page = 1
    while True:
        query = urllib.parse.urlencode({'type': 'A', 'page': page, 'per_page': 100})
        url = f'https://api.cloudflare.com/client/v4/zones/{zone_id}/dns_records?{query}'
        try:
            with opener.open(urllib.request.Request(url, headers=headers), timeout=30) as response:
                if response.status != 200:
                    raise TaskError("Cloudflare HTTP 状态异常")
                raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise TaskError("Cloudflare 响应超过安全上限")
            data = json.loads(raw)
        except urllib.error.HTTPError as exc:
            raise TaskError(f"Cloudflare HTTP 错误 {exc.code}") from None
        except (urllib.error.URLError, OSError, ValueError):
            raise TaskError("Cloudflare 请求失败、超时或响应不是有效 JSON") from None
        if not isinstance(data, dict) or data.get('success') is not True:
            raise TaskError("Cloudflare 未返回业务成功")
        records = data.get('result')
        info = data.get('result_info')
        if not isinstance(records, list) or not isinstance(info, dict):
            raise TaskError("Cloudflare 响应字段不完整")
        total_pages = info.get('total_pages')
        if (type(total_pages) is not int or total_pages < 0 or total_pages > 10000
                or info.get('page') != page):
            raise TaskError("Cloudflare 分页信息无效")
        if not records and page < total_pages:
            raise TaskError("Cloudflare 分页提前返回空结果")
        for record in records:
            if not isinstance(record, dict) or record.get('type') != 'A':
                raise TaskError("Cloudflare A 记录格式异常")
            name = domain_name(record.get('name'))
            if name != domain and not name.endswith('.' + domain):
                raise TaskError("A 记录不属于配置的区域主域名")
            names.add(name)
        log(f"区域 {domain} 第{page}页：成功读取 {len(records)} 条 A 记录")
        if page >= total_pages:
            break
        page += 1
    return sorted(names)


def get_certificate_info(domain, warning_days):
    host, sep, port_text = domain.partition(':')
    host = domain_name(host)
    if sep:
        if not port_text.isdigit() or not 1 <= int(port_text) <= 65535:
            raise TaskError("HTTPS 端口无效")
        ports = [int(port_text)]
    else:
        ports = PORTS
    expired = False
    for port in ports:
        started = time.monotonic()
        try:
            context = ssl.create_default_context()
            with socket.create_connection((host, port), timeout=TIMEOUT) as sock:
                with context.wrap_socket(sock, server_hostname=host) as tls:
                    cert = tls.getpeercert()
            expiry = datetime.fromtimestamp(ssl.cert_time_to_seconds(cert['notAfter']), timezone.utc)
            seconds = (expiry - datetime.now(timezone.utc)).total_seconds()
            days = math.floor(seconds / 86400)
            issuer = ', '.join(value for rdn in cert.get('issuer', ())
                               for key, value in rdn if key == 'organizationName') or '未知'
            status = 'expired' if seconds <= 0 else ('warning' if days <= warning_days else 'valid')
            log(f"{host}:{port}：{status}，剩余 {days} 天，到期 {expiry.isoformat()}，"
                f"颁发者 {issuer}，耗时 {time.monotonic()-started:.2f}秒")
            return {'domain': host, 'port': port, 'status': status, 'days_left': days,
                    'expiry_date': expiry.isoformat(), 'issuer': issuer}
        except ssl.SSLCertVerificationError as exc:
            is_expired = exc.verify_code == 10
            expired = expired or is_expired
            log(f"{host}:{port}：{'证书已过期' if is_expired else '证书信任或主机名校验失败'}，"
                f"耗时 {time.monotonic()-started:.2f}秒；尝试下一端口")
        except (OSError, ValueError, KeyError):
            log(f"{host}:{port}：连接、握手或证书字段检查失败，"
                f"耗时 {time.monotonic()-started:.2f}秒；尝试下一端口")
    return {'domain': host, 'port': None, 'status': 'expired' if expired else 'error',
            'days_left': None, 'expiry_date': None, 'issuer': None}


def format_certificate_report(results, domains):
    groups = {}
    for result in results:
        host = result['domain']
        root = next((d for d in sorted(domains, key=len, reverse=True)
                     if host == d or host.endswith('.' + d)), '.'.join(host.split('.')[-2:]))
        groups.setdefault(root, []).append(result)
    lines = []
    labels = {'valid': '✅ 正常', 'warning': '⚠️ 即将到期', 'expired': '❌ 已过期', 'error': '❌ 检查失败'}
    for root, certs in groups.items():
        lines.append('主域名：' + root)
        for cert in certs:
            prefix = '@' if cert['domain'] == root else cert['domain'][:-(len(root)+1)]
            days = '' if cert['days_left'] is None else f"，剩余 {cert['days_left']} 天"
            port = str(cert['port']) if cert['port'] else '全部常用端口'
            lines.append(f"{labels[cert['status']]} {prefix} - {port}{days}")
    return '\n'.join(lines)


def send_notification(body, dry_run):
    if os.environ.get('QINGLONG_NOTIFY', '1').strip().lower() in DISABLED:
        log('⏭️ 通知已通过 QINGLONG_NOTIFY 关闭')
        return 'disabled'
    if dry_run:
        log('⏭️ 断网预演：已生成脱敏通知摘要，不调用通知网络通道')
        return 'dry-run-preview'
    # 通知在独立进程执行，屏蔽第三方输出并限制时间，不影响业务退出码。
    code = """
import importlib.util, json, os, sys
from pathlib import Path
title, body = json.load(sys.stdin)
try:
    import notify
except ImportError:
    notify = None
if notify is None or not callable(getattr(notify, 'send', None)):
    paths = []
    if os.environ.get('QINGLONG_NOTIFY_DIR'):
        paths.append(Path(os.environ['QINGLONG_NOTIFY_DIR']) / 'notify.py')
    paths.extend([Path('/ql/data/scripts/notify.py'), Path('/ql/scripts/notify.py')])
    for path in paths:
        if path.is_file():
            spec = importlib.util.spec_from_file_location('qinglong_notify', path)
            notify = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(notify)
            break
if notify is None or not callable(getattr(notify, 'send', None)):
    sys.exit(3)
notify.send(title, body)
"""
    try:
        result = subprocess.run([sys.executable, '-c', code],
                                input=json.dumps([TITLE, body]), text=True,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                timeout=30, check=False)
        if result.returncode == 0:
            log('✅ 通知发送完成')
            return 'sent'
        if result.returncode == 3:
            log('⚠️ 未找到青龙 notify.py，保留业务退出码')
            return 'unavailable'
        log('⚠️ 通知发送失败，保留业务退出码')
        return 'failed'
    except Exception:
        log('⚠️ 通知发送失败或超时，保留业务退出码')
        return 'failed'


def main():
    started = time.monotonic()
    dry = os.environ.get('SSL_DRY_RUN', '').strip().lower() in TRUE
    log('=' * 50)
    log(f'{TITLE} | 开始时间 {stamp()} | 模式 {"断网预演" if dry else "实际检查"}')
    counts = {'valid': 0, 'warning': 0, 'expired': 0, 'error': 0}
    total = success = failed = 0
    reports = []
    task_counts = dict.fromkeys(('total','success','failure','skipped','dryRunPassed'), 0)
    config_error = False
    try:
        log('阶段1：参数检查')
        inputs = account_inputs()
        total = len(inputs)
        warning = int(os.environ.get('SSL_WARNING_DAYS', '30'))
        if warning < 0:
            raise TaskError('SSL_WARNING_DAYS 必须为非负整数')
    except (TaskError, ValueError) as exc:
        # 不输出转换异常，避免无效参数中夹带敏感值。
        log('❌ 配置错误：' + (str(exc) if isinstance(exc, TaskError) else 'SSL_WARNING_DAYS 必须为非负整数'))
        inputs = []
        failed = total
        config_error = True
    log(f'账号总数：{total}')
    for index, raw in enumerate(inputs, 1):
        start = time.monotonic()
        account_failed = False
        results = []
        errors = 0
        skipped = 0
        log(f'账号{index} / 阶段1：校验账号配置')
        try:
            try:
                account = validate_account(json.loads(raw))
            except (ValueError, TypeError):
                raise TaskError('账号 JSON 格式无效') from None
            log(f'账号{index} / 阶段1完成，耗时 {time.monotonic()-start:.2f}秒')
            stage = time.monotonic()
            log(f'账号{index} / 阶段2：分页获取 A 记录')
            names = set()
            for zone, domain in zip(account['zone_ids'], account['domains']):
                if dry:
                    log(f'⏭️ 区域 {domain}：预演跳过 API 请求')
                    skipped += 1
                    continue
                try:
                    records = get_cloudflare_a_records(account, zone, domain)
                    names.update(records)
                    if not records:
                        raise TaskError('区域未返回任何 A 记录，无法完成证书检查')
                except TaskError as exc:
                    errors += 1
                    account_failed = True
                    log(f'❌ 区域 {domain}：{exc}')
            log(f'账号{index} / 阶段2完成：{len(names)}个不重复域名，耗时 {time.monotonic()-stage:.2f}秒')
            stage = time.monotonic()
            log(f'账号{index} / 阶段3：SSL 证书检查')
            if dry:
                log('✅ DRY_RUN_OK：账号参数检查通过，API、DNS、TLS、通知网络调用均未执行')
                skipped += 1
            else:
                for name in sorted(names):
                    result = get_certificate_info(name, warning)
                    results.append(result)
                    counts[result['status']] += 1
                    if result['status'] in ('error', 'expired'):
                        account_failed = True
                report = format_certificate_report(results, account['domains'])
                if report:
                    log(report)
                    reports.append(f'账号{index}\n' + report)
            log(f'账号{index} / 阶段3完成，耗时 {time.monotonic()-stage:.2f}秒')
        except TaskError as exc:
            account_failed = True
            errors += 1
            log(f'❌ 账号{index}：{exc}')
        except Exception:
            account_failed = True
            errors += 1
            log(f'❌ 账号{index}：处理异常，已隐藏异常内容')
        if account_failed:
            failed += 1
        else:
            success += 1
        good = sum(r['status'] in ('valid', 'warning') for r in results)
        bad = sum(r['status'] in ('expired', 'error') for r in results) + errors
        task_counts['total'] += len(results) + errors + skipped
        task_counts['success'] += 0 if dry else good
        task_counts['failure'] += bad
        task_counts['skipped'] += skipped
        task_counts['dryRunPassed'] += good if dry else 0
        log(f'账号{index}统计：总任务 {len(results)+errors+skipped}，成功 {0 if dry else good}，已完成 0，'
            f'跳过 {skipped}，失败 {bad}，耗时 {time.monotonic()-start:.2f}秒，'
            f'结果 {"失败" if account_failed else "预演通过" if dry else "成功"}')
    exit_code = 1 if config_error or failed else 0
    status = ('configuration-error' if config_error else 'partial-failure' if failed and success
              else 'failure' if failed else 'dry-run' if dry else 'success')
    body = f'状态：{status}\n账号总数：{total}，成功：{success}，失败：{failed}\n' + (
        '预演仅验证配置，没有验证业务成功。' if dry else
        f"正常：{counts['valid']}，警告：{counts['warning']}，过期：{counts['expired']}，检查失败：{counts['error']}")
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    notification = send_notification((body + ('\n' + '\n'.join(reports) if reports else '') + "\n" + _ql_run_footer), dry)
    log('─' * 50)
    log(body)
    log(f'任务统计：总数 {task_counts["total"]}，成功 {task_counts["success"]}，失败 {task_counts["failure"]}，'
        f'跳过 {task_counts["skipped"]}，预演通过 {task_counts["dryRunPassed"]}')
    log(f'完成时间：{stamp()} | 总耗时：{time.monotonic()-started:.2f}秒 | 通知：{notification} | 最终状态：{status}')
    _ql_log_print('TASK_SUMMARY=' + json.dumps({'task': TITLE, 'status': status, 'dryRun': dry,
          'accounts': total, 'success': success, 'failed': failed, 'certificates': counts, 'taskStatistics': task_counts,
          'notification': notification, 'exitCode': exit_code}, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
