# -*- coding: utf-8 -*-
# name: 尚香书苑签到
# cron: 4 10 * * *
# SPDX-License-Identifier: MIT
# 上游作者 zephyr_xiao，来源 zephyr-xiao/qinglong-script，保留原始署名。
"""
new Env('尚香书苑签到');
cron: 4 10 * * *

使用本人在尚香书苑正常登录后的 Cookie，读取 k_misign 签到状态与积分。
站点要求登录、签到人工验证或限制访问时停止，请在官网完成。
保留官网域名变更提示、旧账号会话缓存和已配置的通知方式。

环境变量：
  SXSY_COOKIE           每个非空行填写一个本人官网完整 Cookie
  SXSY_COOKIE_DOMAIN    这些 Cookie 所属官网域名，默认 sxsy33.com
  SXSY_ACCOUNTS         旧配置，每行一个 Cookie 或用户名#密码。账密仅用于查找
                         本脚本原已存在的本人缓存会话，缺失或失效时请在官网重新登录。
  SXSY_DRY_RUN           true/false 断网预演，默认 false
  QINGLONG_NOTIFY        auto 按名单、true 全开、false 全关
  QINGLONG_NOTIFY_SCRIPTS 逗号、分号或空白分隔的通知名单
  SXSY_NOTIFY            true/false 兼容通知开关，默认 true（受全局策略约束）
  SXSY_NOTIFY_ONLY_FAIL  true/false 仅失败时推送，默认 false
  SXSY_TIMEOUT           秒    请求超时，默认 30
  SXSY_DEBUG             true/false 调试模式，默认 false
  SXSY_PROXY             HTTP 代理（可选）；**默认直连**，不读全局 HTTPS_PROXY。
                         填 URL 走代理，填 direct/none/off 同样强制直连
依赖：requests（断网预演只用标准库）
作者: zephyr_xiao
"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import json
import os
import re
import sys
import time
import fnmatch
import contextlib
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit, urljoin


_QL_LOG_TITLE = '尚香书苑签到'
_QL_LOG_MODE_VARS = ('SXSY_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
# qinglong-human-log: begin
import builtins as _ql_log_builtins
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
        _ql_log_builtins.print(f"[{stamp}] {message}", flush=True)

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
        return _ql_log_builtins.print(*values, sep=sep, end=end, file=file, flush=flush)
    text = (" " if sep is None else sep).join(values)
    if text.startswith("TASK_SUMMARY="):
        try:
            data = _ql_log_json.loads(text.removeprefix("TASK_SUMMARY="))
        except (ValueError, TypeError):
            data = None
        if isinstance(data, dict):
            _ql_human_log.summary(data)
        return _ql_log_builtins.print(*values, sep=sep, end=end, file=file, flush=flush)
    _ql_human_log.human(text)
# qinglong-human-log: end



try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

try:
    import requests
except ImportError:
    requests = None  # 断网预演仅使用标准库，实跑缺依赖时仍输出完整汇总。


# ---------------- 站点常量（均为 2026-10-30 实测） ----------------
# 站点主域名会不定期更换：旧域名 301 到一个纯 JS 的"最新地址"导航页（不是新站），
# 跟随重定向只会拿到导航页。所以 BASE 仅作默认值，运行时由 resolve_base() 探测后覆盖。
DEFAULT_BASE = "https://sxsy33.com"
NAV_URL = "https://sxsy.pw"     # "最新地址"导航页：旧域名 301 的落点，页面内写着当前主域名
BASE = DEFAULT_BASE
SITE_NAME = "尚香书苑"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
SIGN_URL = f"{BASE}/plugin.php?id=k_misign:sign"

FORUM_URL = f"{BASE}/forum.php"

# 命名须匹配仓库 .gitignore 的 *_cookie.json 规则（含真实凭证，严禁入库）
COOKIE_CACHE = Path(__file__).resolve().parent / "sxsy45_cookie.json"
# 站点间歇性返回 Cloudflare 522（回源超时）等错误页，属于瞬时故障：
# 必须退避重试，不能当成"Cookie 失效"或"站点改版"，否则会白白丢掉有效会话。
_SITE_ERROR_STATUS = frozenset({408, 425, 500, 502, 503, 504,
                                520, 521, 522, 523, 524, 525, 526})
HTTP_TRIES = 3                  # 单个 GET 请求最大尝试次数（含首次）
HTTP_BACKOFF = (5, 15)          # 各次重试前等待秒数，末项复用

# Cloudflare 托管质询（403 "Just a moment..." / 503 challenge-platform）：
# 收到验证页面时停止本站请求。
CF_CHALLENGE_TITLE_MARKERS = ("Just a moment", "Attention Required",
                              "Checking your browser", "Verify you are human")
_PROTECTED_HTTP = {403, 412, 418, 429}


class VerificationStop(RuntimeError):
    pass


class AccountFailure(RuntimeError):
    pass


# ---------------- 通用工具 ----------------
def env_bool(name: str, default: bool) -> bool:
    v = os.getenv(name)
    if v is None or v == "":
        return default
    return v.strip().lower() in ("1", "true", "yes", "y", "on")


def parse_credentials(env_value: str):
    """每个非空行保留一个账号，密码仅按第一个 # 分割。"""
    accounts = []
    for raw in env_value.splitlines():
        raw = raw.strip()
        if not raw:
            continue
        if "#" in raw and "=" not in raw.partition("#")[0]:
            user, password = raw.split("#", 1)
            accounts.append((user.strip(), password))
        else:
            accounts.append(raw)
    return accounts


def parse_cookie_str(s: str) -> dict:
    """'a=1; b=2' -> {'a':'1','b':'2'}"""
    jar = {}
    for part in s.split(";"):
        part = part.strip()
        if not part or "=" not in part:
            continue
        k, v = part.split("=", 1)
        jar[k.strip()] = v.strip()
    return jar


def fetch_sign_stats(html: str) -> str:
    """从签到页提取统计（连续天数/等级/奖励/累计天数），无统计返回空串。"""
    parts = []
    m = re.search(r'id="lxdays"\s+value="(\d+)"', html)
    if m:
        parts.append(f"连续 {m.group(1)} 天")
    m = re.search(r'id="lxlevel"\s+value="(\d+)"', html)
    if m:
        parts.append(f"Lv.{m.group(1)}")
    m = re.search(r'id="lxreward"\s+value="(\d+)"', html)
    if m:
        parts.append(f"积分+{m.group(1)}")
    m = re.search(r'id="lxtdays"\s+value="(\d+)"', html)
    if m:
        parts.append(f"累计 {m.group(1)} 天")
    return "  │  ".join(parts)


# 本站国内可直连；走境外代理反而会被 Cloudflare 当成数据中心 IP 发人机质询，
# 所以默认直连。需要代理时显式设 SXSY_PROXY=<url>，或设 SXSY_PROXY=direct 强制直连。
DIRECT_PROXY_VALUES = ("direct", "none", "off", "0", "false", "-")

def resolve_proxy() -> tuple:
    """解析网络出口，返回 (代理地址, 来源说明)；地址为空表示直连。

    与通用约定的差异：**默认直连，不回退全局 HTTPS_PROXY**。原因是本站套 Cloudflare，
    经境外代理节点访问会被判为可疑数据中心 IP 而返回 403 质询（2026-10-28 实测），
    直连家庭宽带出口才稳定。
    """
    value = (os.getenv("SXSY_PROXY") or "").strip()
    if value:
        if value.lower() in DIRECT_PROXY_VALUES:
            return "", "SXSY_PROXY=直连"
        return value, "SXSY_PROXY"
    ignored = next(
        (name for name in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy",
                           "ALL_PROXY", "all_proxy")
         if (os.getenv(name) or "").strip()),
        "",
    )
    return "", (f"默认直连，已忽略 {ignored}" if ignored else "默认直连")


def trusted_url(url):
    try:
        parsed = urlsplit(url)
        return (parsed.scheme == "https" and not parsed.username and not parsed.password
                and parsed.port in (None, 443)
                and bool(re.fullmatch(r"sxsy(?:[0-9]+\.com|\.pw)", parsed.hostname or "")))
    except ValueError:
        return False


def build_session(proxy: str, timeout: int, *, follow_site_redirects: bool = False):
    if requests is None:
        raise RuntimeError("缺少 requests，请在青龙 Python 依赖中安装")

    class SiteSession(requests.Session):
        def request(self, method, url, **kwargs):
            if not trusted_url(url):
                raise ValueError("拒绝非站点 HTTPS 地址")
            kwargs.setdefault("timeout", timeout)
            return super().request(method, url, **kwargs)

        def get_redirect_target(self, response):
            target = super().get_redirect_target(response)
            if target:
                url = urljoin(response.url, target)
                if not trusted_url(url) or (not follow_site_redirects and urlsplit(url).hostname != urlsplit(response.url).hostname):
                    raise VerificationStop("站点会话跳转到其他域名，请在官网重新登录")
            return target

    s = SiteSession()
    s.headers.update({"User-Agent": UA, "Referer": BASE + "/",
                      "Accept-Language": "zh-CN,zh;q=0.9"})
    s.trust_env = False
    if proxy:
        s.proxies.update({"http": proxy, "https": proxy})
    s._timeout = timeout
    return s


def confirmed_user(html):
    match = re.search(r"""discuz_uid\s*=\s*['"]([1-9][0-9]*)['"]""", html)
    return match.group(1) if match else ""


# ---------------- HTTP 重试层 ----------------
def page_title(html: str) -> str:
    """提取页面标题（用于错误诊断，截断避免刷屏）。"""
    m = re.search(r"<title>(.*?)</title>", html or "", re.S | re.I)
    return m.group(1).strip()[:60] if m else ""


def is_site_error(resp) -> bool:
    """是否为 CDN/源站临时错误页。

    Cloudflare 回源超时会返回 520~526（本站实测 522），状态码是首要判据；
    个别 CDN 用 200 包装错误页，再按标题兜底识别。
    """
    if resp.status_code in _SITE_ERROR_STATUS:
        return True
    return bool(re.search(
        r"\b5\d{2}:\s*(Connection timed out|Web server is down|Origin is unreachable)",
        page_title(resp.text), re.I))


def is_cf_challenge(resp) -> bool:
    """是否为 Cloudflare 人机质询页（出口 IP 被风控）。

    质询页既没有 formhash 也没有 discuz_uid，若当成正常页面处理，会被误读成
    "Cookie 失效/站点改版"，进而清掉有效缓存去登录，而登录同样会被拦。
    """
    if resp is None:
        return False
    headers = getattr(resp, "headers", None) or {}
    if str(headers.get("cf-mitigated") or "").lower() == "challenge":
        return True
    if any(mark in page_title(resp.text) for mark in CF_CHALLENGE_TITLE_MARKERS):
        return True
    return "challenge-platform" in (resp.text or "")


def stop_if_protected(response):
    if (is_cf_challenge(response) or response.status_code in _PROTECTED_HTTP
            or re.search(r"请求频繁|访问受限|人机验证", page_title(response.text))):
        raise VerificationStop(f"站点要求验证或限制访问（HTTP {response.status_code}），请在官网处理")


def get_retry(session, url, headers=None, debug=False, label="请求", tries=HTTP_TRIES):
    """仅对读取和瞬时服务错误重试；写操作明确传入一次尝试。"""
    last_error = ""
    for attempt in range(1, tries + 1):
        try:
            response = session.get(url, timeout=session._timeout, headers=headers)
        except VerificationStop:
            raise
        except Exception as error:
            last_error = f"网络异常（{type(error).__name__}）"
        else:
            stop_if_protected(response)
            if not is_site_error(response) and 200 <= response.status_code < 300:
                return response, ""
            last_error = f"HTTP {response.status_code}"
            if not is_site_error(response):
                return None, last_error
        if attempt < tries:
            delay = HTTP_BACKOFF[min(attempt - 1, len(HTTP_BACKOFF) - 1)]
            print(f"⏳ {label} 暂不可用（{last_error}），{delay}s 后重试")
            time.sleep(delay)
    return None, last_error


# ---------------- 域名发现 ----------------
# 站点换域名时旧域名会 301 到"最新地址"导航页：HTTP 200、标题正常，但没有 formhash。
# requests 默认跟随重定向，于是登录流程拿到的是导航页，报出来是"登录页无 formhash"，
# 看着像改版或风控，实际只是域名换了。运行前先探测可用域名，避免整轮签到白跑。
def apply_base(base: str) -> None:
    """切换站点根地址，并同步所有派生 URL。"""
    global BASE, SIGN_URL, FORUM_URL
    BASE = base.rstrip("/")
    SIGN_URL = f"{BASE}/plugin.php?id=k_misign:sign"

    FORUM_URL = f"{BASE}/forum.php"


_PROBE_TIMEOUT = 15             # 域名探测超时上限（秒）：站点响应不稳，探测不必等满用户配置


def _login_page_probe(session: requests.Session, base: str,
                      debug: bool = False) -> tuple:
    """探测 base 是否为可用站点，返回 (状态, 说明, 页面文本)。

    状态语义：True 可用；False 不可用。遇访问限制抛出停止信号。
    只对网络异常重试一次（本站偶发读超时很常见）；HTTP 层结果不重试，
    4xx/5xx 的语义要原样保留，且逐个别重试比单点长等更快出结果。
    """
    url = f"{base.rstrip('/')}/member.php?mod=logging&action=login"
    timeout = min(session._timeout, _PROBE_TIMEOUT)
    r, last_err = None, ""
    for attempt in (1, 2):
        try:
            r = session.get(url, timeout=timeout)
            break
        except VerificationStop:
            raise
        except Exception as e:
            last_err = f"网络异常（{type(e).__name__}）"
            if debug:
                print(f"    [debug] 探测 {base} 第 {attempt} 次异常: {last_err}")
            if attempt == 1:
                time.sleep(2)
    if r is None:
        return False, last_err, ""
    stop_if_protected(r)
    if r.status_code >= 400:
        return False, f"HTTP {r.status_code}", ""
    if (urlsplit(getattr(r, "url", url)).hostname == urlsplit(base).hostname
            and re.search(r'name="formhash"\s+value="[a-f0-9]+"', r.text)):
        return True, f"HTTP {r.status_code}", r.text
    return False, f"HTTP {r.status_code} 无 formhash", r.text


def _domain_from_nav(html: str) -> str:
    """从"最新地址"导航页解析站点当前主域名（站点自己维护的 CONFIG）。"""
    m = (re.search(r'websiteUrl\s*:\s*"([^"]+)"', html or "")
         or re.search(r'latestDomain\s*:\s*"([^"]+)"', html or ""))
    if not m:
        return ""
    url = m.group(1).strip().rstrip("/")
    url = url if url.startswith("http") else "https://" + url
    return f"https://{urlsplit(url).hostname}" if trusted_url(url) else ""


def resolve_base(session: requests.Session, cookie_base: str, debug: bool = False) -> tuple:
    """会话只发送给配置域名。公开探测仅用于确认官网地址。"""
    available, note, html = _login_page_probe(session, cookie_base, debug)
    if available:
        return cookie_base, note
    alternative, _ = get_retry(session, NAV_URL, debug=debug, label="官网地址页", tries=1)
    latest = _domain_from_nav(alternative.text if alternative is not None else html)
    if latest and latest != cookie_base:
        return "", "官网显示已迁移，请重新登录并更新 SXSY_COOKIE 和 SXSY_COOKIE_DOMAIN"
    return "", f"Cookie 所属官网未能确认（{note}）"


# 兼容旧账密配置已保存的本人会话，仅执行原子缓存的读操作。
def read_cookie_cache() -> dict:
    try:
        data = json.loads(COOKIE_CACHE.read_text(encoding="utf-8"))
        accounts = data.get("accounts", {})
        return accounts if isinstance(accounts, dict) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def check_cookie_valid(session, debug=False):
    response, error = get_retry(session, FORUM_URL, debug=debug, label="论坛首页")
    if response is None:
        raise AccountFailure(f"论坛首页读取失败（{error}）")
    uid = confirmed_user(response.text)
    if not uid:
        raise AccountFailure("登录态未经确认，请在官网重新登录并更新 SXSY_COOKIE")
    return uid


# ---------------- 签到层 ----------------
def _get_sign_page(session: requests.Session, debug: bool = False) -> tuple:
    """GET 签到页，返回 (HTML, 错误描述)；成功时错误描述为空串。"""
    r, err = get_retry(session, SIGN_URL, headers={"Referer": FORUM_URL},
                       debug=debug, label="签到页")
    if r is None:
        print(f"⚠️ 签到页请求失败: {err}")
        return "", err
    if debug:
        print(f"    [debug] 签到页 HTTP {r.status_code}, {len(r.text)}B")
    return r.text, ""


def do_signin(session: requests.Session, uid: str, debug: bool = False) -> dict:
    """读取签到状态，正常流程只尝试一次；遇官网验证停止。"""
    html, err = _get_sign_page(session, debug)
    if not html:
        return {"state": "failed", "message": f"签到页请求失败：{err}", "stats": ""}

    if confirmed_user(html) != uid:
        return {"state": "failed", "message": "登录态失效（签到页未登录）", "stats": ""}

    if re.search(r"签到验证|需要验证码|请先验证", html):
        raise VerificationStop("签到需要官网验证，请在签到页面完成")

    if 'id="JD_sign"' not in html:
        # 无签到按钮：区分「已签」与「Cookie 失效被踢回登录页」
        if re.search(r'id="lxdays"\s+value="\d+"', html):
            return {"state": "signed_today", "message": "今日已签到", "stats": fetch_sign_stats(html)}
        if "member.php?mod=logging" in html or re.search(r"discuz_uid\s*=\s*'0'", html):
            return {"state": "failed", "message": "登录态失效（签到页被跳转登录）", "stats": ""}
        return {"state": "failed", "message": "签到页无签到按钮且无统计信息（页面结构可能变化）", "stats": ""}

    m = re.search(
        r'id="JD_sign"\s+href="plugin\.php\?id=k_misign:sign&operation=qiandao'
        r'&formhash=([a-f0-9]+)&format=text"', html)
    if not m:
        return {"state": "failed", "message": "未解析到 JD_sign 签到链接", "stats": ""}
    formhash = m.group(1)

    sign_headers = {"Referer": SIGN_URL, "X-Requested-With": "XMLHttpRequest"}
    response, error = get_retry(
        session, f"{SIGN_URL}&operation=qiandao&formhash={formhash}&format=text",
        headers=sign_headers, debug=debug, label="签到接口", tries=1)
    if response is None:
        return {"state": "failed", "message": f"签到结果未知，请在官网核对（{error}）", "stats": ""}
    if re.search(r'var q\s*=|签到验证|需要验证码|请先验证', response.text, re.I):
        raise VerificationStop("签到需要官网验证，请在签到页面完成")

    # 普通签到以回查或明确业务回执确认。
    cdata = re.search(r"<!\[CDATA\[(.*?)\]\]>", response.text, re.S)
    result_text = cdata.group(1).strip() if cdata else response.text
    confirmed = bool(re.search(r"^(?:今日)?(?:您)?(?:已经|已)?签到成功[！!。.]?$|^(?:您)?(?:今日|今天)?已(?:经)?签到[！!。.]?$", result_text.strip()))
    page, recheck_err = _get_sign_page(session, debug)
    if page:
        if confirmed_user(page) != uid:
            return {"state": "failed", "message": "回查无法确认原会话", "stats": ""}
        if 'id="JD_sign"' not in page and re.search(r'id="lxdays"\s+value="\d+"', page):
            return {"state": "success", "message": "签到成功（回查已确认）", "stats": fetch_sign_stats(page)}
        return {"state": "failed", "message": "签到未生效或回查页面结构变化", "stats": ""}
    if confirmed:
        return {"state": "success", "message": "签到成功（接口明确确认，回查暂不可用）", "stats": ""}
    return {"state": "failed", "message": f"签到结果未确认；{recheck_err}", "stats": ""}


# ---------------- 单账号执行 ----------------
def run_one_account(credential, proxy, timeout, debug, identities):
    if isinstance(credential, tuple):
        username, _ = credential
        profile = read_cookie_cache().get(username, {})
        cookie = profile.get("cookies", "") if isinstance(profile, dict) else ""
        if not cookie:
            return {"success": False, "message": "旧账号没有官网会话，请登录官网并设置 SXSY_COOKIE"}
    else:
        cookie = credential
    validate_credential(cookie)
    with build_session(proxy, timeout) as session:
        for name, value in parse_cookie_str(cookie).items():
            session.cookies.set(name, value, domain=urlsplit(BASE).hostname, path="/", secure=True)
        uid = check_cookie_valid(session, debug)
        if uid in identities:
            return {"success": True, "state": "duplicate", "message": "同一官网账号已处理，合并重复配置"}
        identities.add(uid)
        result = do_signin(session, uid, debug)
    success = result["state"] in ("success", "signed_today")
    icon = "✅" if success else "❌"
    message = f"{icon} {result['message']}"
    if result.get("stats"):
        message += f"\n      📊 {result['stats']}"
    return {"success": success, "state": result["state"], "message": message}


# ---------------- 时间轴、通知与主流程 ----------------
import builtins
import subprocess


def print(*values, **kwargs):
    text = " ".join(str(value) for value in values)
    for line in text.splitlines() or [""]:
        _ql_log_print(f"[{datetime.now():%H:%M:%S}] {line}", **kwargs)


_stage_number = 0


@contextlib.contextmanager
def stage(name):
    global _stage_number
    _stage_number += 1
    number = _stage_number
    started = time.monotonic()
    print(f"阶段 {number} · {name} · 开始")
    try:
        yield
    finally:
        print(f"阶段 {number} · {name} · 结束，耗时 {time.monotonic() - started:.2f} 秒")


def timed_action(name, action):
    def run(*args, **kwargs):
        with stage(name):
            return action(*args, **kwargs)
    return run


resolve_base = timed_action("候选域名及导航页探测", resolve_base)
check_cookie_valid = timed_action("官网会话与账号检查", check_cookie_valid)
do_signin = timed_action("签到状态、普通签到与回执", do_signin)


def notify_summary(body, dry_run, status):
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in ("0", "false", "no", "off"):
        return "全局关闭"
    forced = switch in ("1", "true", "yes", "on")
    selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    identities = ("fccba94cf57739f4", Path(__file__).name,
                  "sxsy45_checkin.py", "sxsy45_checkin/sxsy45_checkin.py",
                  "scripts/sxsy45_checkin.py")
    selected = selectors is not None and any(
        fnmatch.fnmatchcase(identity, pattern)
        for pattern in re.split(r"[,;\s]+", selectors.strip()) if pattern
        for identity in identities)
    if not forced and not selected:
        return "按名单关闭"
    if not forced and not env_bool("SXSY_NOTIFY", True):
        return "兼容开关关闭"
    if not forced and env_bool("SXSY_NOTIFY_ONLY_FAIL", False) and status == "success":
        return "兼容仅失败通知"
    if dry_run:
        print("通知预演 · 已生成脱敏摘要，断网模式模拟发送")
        return "预演模拟发送"
    title = "尚香书苑签到"
    # 子进程隔离第三方模块输出并限定通知时长，不改变业务退出码。
    code = """
import importlib.util, pathlib, sys
try:
    if sys.argv[1]:
        spec = importlib.util.spec_from_file_location('_sxsy_notify', sys.argv[1])
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    else:
        import notify as module
    sender = getattr(module, 'send', None)
    if not callable(sender):
        sys.exit(3)
except Exception:
    sys.exit(3)
try:
    sender(sys.argv[2], sys.argv[3])
except Exception:
    sys.exit(1)
"""
    directories = [os.getenv("QINGLONG_NOTIFY_DIR", ""),
                   "/ql/data/scripts", "/ql/scripts"]
    candidates = [""] + [str(Path(directory) / "notify.py") for directory in directories
                          if directory and (Path(directory) / "notify.py").is_file()]
    try:
        for path in candidates:
            result = subprocess.run([sys.executable, "-c", code, path, title, body],
                                    capture_output=True, timeout=30, check=False)
            if result.returncode == 0:
                return "已调用 notify.py"
            if result.returncode != 3:
                return "发送失败"
        for directory in directories:
            path = Path(directory) / "sendNotify.js" if directory else None
            if path and path.is_file():
                result = subprocess.run(
                    ["node", "-e", "Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2], process.argv[3])).catch(()=>process.exit(1))",
                     str(path), title, body], capture_output=True, timeout=30, check=False)
                return "已调用 sendNotify.js" if result.returncode == 0 else "发送失败"
        return "通知模块不可用"
    except Exception:
        return "发送失败或超时"


def validate_credential(credential):
    if isinstance(credential, tuple):
        if not credential[0] or not credential[1]:
            raise ValueError("账密格式错误，需要非空用户名#密码")
        return
    fields = [part.strip().partition("=") for part in credential.split(";") if part.strip()]
    if not fields or any(not separator or not re.fullmatch(r"[A-Za-z0-9_.-]+", name)
                         or not value or any(ord(char) < 32 or ord(char) >= 127 for char in value)
                         for name, separator, value in fields):
        raise ValueError("Cookie 格式错误，需要完整请求 Cookie")


def account_configuration():
    options = [line.strip() for line in os.getenv("SXSY_COOKIE", "").splitlines() if line.strip()]
    options += parse_credentials(os.getenv("SXSY_ACCOUNTS", ""))
    accounts = {}
    for number, account in enumerate(options, 1):
        try:
            validate_credential(account)
        except ValueError:
            key = ("invalid", number)
        else:
            key = ("login", account[0].casefold()) if isinstance(account, tuple) else ("cookie", tuple(sorted(parse_cookie_str(account).items())))
        accounts.setdefault(key, account)
    return list(accounts.values())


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
    dry_run = env_bool("SXSY_DRY_RUN", False)
    accounts = account_configuration()
    print("=" * 60)
    print("📚 尚香书苑签到")
    print(f"开始时间 {datetime.now():%Y-%m-%d %H:%M:%S}")
    print(f"运行模式 {'断网预演' if dry_run else '正式执行'} · 账号数 {len(accounts)}")
    results = []
    config_error = ""
    try:
        with stage("配置检查"):
            if not accounts:
                raise ValueError("缺少 SXSY_ACCOUNTS，每个非空行配置用户名#密码或 Cookie")
            try:
                timeout = int(os.getenv("SXSY_TIMEOUT", "30"))
            except ValueError:
                raise ValueError("SXSY_TIMEOUT 必须为整数") from None
            if not 1 <= timeout <= 300:
                raise ValueError("SXSY_TIMEOUT 需在 1 至 300 秒之间")
            domain = os.getenv("SXSY_COOKIE_DOMAIN", urlsplit(DEFAULT_BASE).hostname).strip().lower()
            if not re.fullmatch(r"sxsy[0-9]+\.com", domain):
                raise ValueError("SXSY_COOKIE_DOMAIN 需要本人当前登录的书苑官网域名")
            cookie_base = f"https://{domain}"
            proxy, _ = resolve_proxy()
            try:
                valid_proxy = not proxy or (urlsplit(proxy).scheme in ("http", "https")
                                            and bool(urlsplit(proxy).hostname))
            except ValueError:
                valid_proxy = False
            if not valid_proxy:
                raise ValueError("SXSY_PROXY 需要有效 HTTP 或 HTTPS 代理地址")
            print(f"网络出口 {'显式代理（隐藏地址）' if proxy else '直连'}")
            print("配置检查完成")
    except ValueError as exc:
        config_error = str(exc)
        print(f"❌ {config_error}")
    debug = env_bool("SXSY_DEBUG", False)
    domain_error = False
    stopped = False
    identities = set()
    if not config_error and not dry_run:
        try:
            with build_session(proxy, timeout, follow_site_redirects=True) as probe:
                base, note = resolve_base(probe, cookie_base, debug)
            if not base:
                print(f"❌ {note}，停止账号请求")
                domain_error = True
            else:
                apply_base(base)
                print(f"站点 {BASE} · 已完成域名探测")
        except VerificationStop as error:
            print(f"🛑 {error}")
            stopped = True
            domain_error = True
        except Exception as exc:
            print(f"❌ 域名探测失败（{type(exc).__name__}）")
            domain_error = True
    if not config_error:
        for index, credential in enumerate(accounts, 1):
            account_started = time.monotonic()
            print(f"👤 账号 {index}/{len(accounts)} · 开始（身份已隐藏）")
            try:
                with stage("账号参数验证"):
                    validate_credential(credential)
                    print("账号格式有效，不输出凭据")
                if dry_run:
                    with stage("断网预演"):
                        print("DRY_RUN_OK · 已验证配置，模拟域名探测、登录、签到与回查；无网络和缓存写入")
                    result = {"success": True, "state": "dry-run", "message": "断网预演通过"}
                elif stopped and (not domain_error or index > 1):
                    result = {"success": False, "state": "skipped", "message": "服务已停止请求，跳过"}
                elif domain_error:
                    result = {"success": False, "state": "failed", "message": "域名或运行依赖不可用"}
                else:
                    result = run_one_account(credential, proxy, timeout, debug, identities)
            except VerificationStop as error:
                stopped = True
                result = {"success": False, "state": "failed", "message": str(error)}
            except AccountFailure as error:
                result = {"success": False, "state": "failed", "message": str(error)}
            except ValueError:
                result = {"success": False, "state": "failed", "message": "账号参数格式错误"}
            except Exception as exc:
                result = {"success": False, "state": "failed", "message": f"执行异常（{type(exc).__name__}）"}
            elapsed = round(time.monotonic() - account_started, 2)
            state = result.get("state", "success" if result["success"] else "failed")
            counts = {"total": 1, "success": int(state == "success"),
                      "alreadyComplete": int(state == "signed_today"),
                      "skipped": int(state in ("dry-run", "duplicate", "skipped")),
                      "failed": int(state == "failed")}
            print(result["message"])
            print(f"账号 {index} 统计 · 总任务 1，成功 {counts['success']}，已完成 {counts['alreadyComplete']}，"
                  f"跳过 {counts['skipped']}，失败 {counts['failed']}，耗时 {elapsed:.2f} 秒")
            results.append({"account": index, "success": result["success"], "state": state,
                            "reason": result["message"], "tasks": counts, "elapsedSeconds": elapsed})
            if not dry_run and not stopped and not domain_error and index < len(accounts):
                time.sleep(2)
    success = sum(item["success"] and item["state"] != "duplicate" for item in results)
    skipped = sum(item["state"] in ("skipped", "duplicate") for item in results)
    failed = sum(item["state"] == "failed" for item in results)
    if config_error:
        status, exit_code = "configuration-error", 2
    elif failed:
        status, exit_code = ("partial-failure" if success else "failure"), 1
    else:
        status, exit_code = ("dry-run" if dry_run else "success"), 0
    task_counts = {key: sum(item["tasks"][key] for item in results)
                   for key in ("total", "success", "alreadyComplete", "skipped", "failed")}
    report = (f"尚香书苑签到 · 状态 {status}\n账号总数 {len(accounts)}，成功 {success}，跳过 {skipped}，失败 {failed}\n"
              f"子任务总数 {task_counts['total']}，成功 {task_counts['success']}，已完成 {task_counts['alreadyComplete']}，"
              f"跳过 {task_counts['skipped']}，失败 {task_counts['failed']}")
    footer, _ = random_text(dry_run=dry_run or stopped or bool(config_error), timeout=3.0)
    notification = notify_summary(f"{report}\n{footer}", dry_run, status)
    print("-" * 60)
    print(report)
    print(f"通知状态 {notification}")
    finished = datetime.now().isoformat(timespec="seconds")
    elapsed = round(time.monotonic() - started, 2)
    print(f"完成时间 {finished} · 总耗时 {elapsed:.2f} 秒 · 最终状态 {status}")
    summary = {"status": status, "mode": "dry-run" if dry_run else "live", "accounts": len(accounts),
               "success": success, "failed": failed, "skipped": skipped, "tasks": task_counts, "results": results,
               "notification": notification, "elapsedSeconds": elapsed, "finishedAt": finished,
               "exitCode": exit_code}
    # 单行机器记录不附加时间戳。
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    builtins.print(footer)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())

# MIT License (effectiveLicense supplied by source catalog)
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
