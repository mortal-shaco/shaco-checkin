#!/usr/bin/env python3
# name: Loomy 每日积分与新手任务
# cron: 54 0 * * *
# 来源: L0NE-6/Loomy-Daily, loomy_daily.py
# 上游提交: 3d0f19b0b6486ff9096507805a5f9d061604058f
# SPDX-License-Identifier: MIT
# 上游提供的两个 Python 源文件没有额外版权或许可证正文。
"""
Loomy 每日积分与新手任务。仅依赖 Python 标准库。
LOOMY_TOKENS 必填，每个非空行一个账号：session 或 备注|session。
仅在第一个 | 处分割；不使用 & 或 @ 分隔账号。
在官方 Loomy 客户端登录，在本人授权的开发者工具/网络请求中获取
loomyad.xunfei.cn 请求的 token 头或 Authorization: Bearer 后的 session。
不要分享凭据。失效后在官方客户端重新登录并更新环境变量。
默认只 POST 每日积分刷新（按天幂等），不虚报八项新手任务完成。
仅在实际完成任务并确认领取时设 LOOMY_ONBOARDING=1 批量领取；
LOOMY_ONBOARDING=0 或 --no-onboarding 禁用批量领取。
--tasks 查询八项进度；--claim KEY 显式单项领取；--refresh 强制查询；
--only N 只运行第 N 个账号；--no-notify 禁用通知。
八项结清后写入脚本旁 loomy_onboarding.json，只存凭据指纹和进度。
LOOMY_DRY_RUN=1 完全断网、无结算文件写入、仅演练通知。
QINGLONG_NOTIFY=0 全局关闭推送。QINGLONG_NOTIFY_DIR 指向青龙通知目录。
保留可选 PUSHPLUS_TOKEN、BARK_URL、WECOM_WEBHOOK、DINGTALK_WEBHOOK、
DINGTALK_SECRET 推送通道；不再通过含 token 的青龙 URL API 推送。
上游未指定 cron，维护版本建议每天 08:00，用户可在青龙修改。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import base64
import hashlib
import hmac
import json
import os
import sys
import time

import urllib.request
import urllib.error
import urllib.parse


_QL_LOG_TITLE = 'Loomy 每日积分与新手任务'
_QL_LOG_MODE_VARS = ('LOOMY_DRY_RUN',)
_QL_LOG_SCHEMA = (('statistics',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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





try:
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass

BASE = "https://loomyad.xunfei.cn"
FIRST_LOGIN_PATH = "/api/v1/points/first-login"
TASKS_PATH = "/api/v1/onboarding/tasks"
COMPLETE_PATH = "/api/v1/onboarding/tasks/complete"
SUCCESS_CODE = "000000"
AUTH_ERROR_CODES = ("020002", "100002")

STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "loomy_onboarding.json")
TOTAL_POINTS = 10000

TASKS = [
    ("初识 Loomy", "first_message", "发送你的第一条消息", 500),
    ("初识 Loomy", "pick_skill", "试试选择一个技能", 1000),
    ("初识 Loomy", "generate_ppt", "生成第一份 PPT", 1500),
    ("打造你的专属 Loomy", "set_schedule", "设置定时任务", 1000),
    ("打造你的专属 Loomy", "install_skill", "在技能广场安装一个技能", 1500),
    ("打造你的专属 Loomy", "configure_remote", "配置远程控制", 1000),
    ("遇见你的 AI 搭子", "create_soul", "创建你的第一个搭子", 1500),
    ("遇见你的 AI 搭子", "share_soul", "把搭子分享给朋友", 2000),
]

ONLY = None
NO_ONBOARDING = False
NO_NOTIFY = False
FORCE_REFRESH = False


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


def log(msg):
    msg = redact(msg)
    _ql_log_print("%s %s" % (time.strftime("[%H:%M:%S]"), msg), flush=True)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Response:
    def __init__(self, status, payload):
        self.status_code = status
        self.payload = payload

    def json(self):
        return self.payload


def http_json(method, url, headers=None, body=None, timeout=20):
    if DRY_RUN:
        raise RuntimeError("预演禁止网络请求")
    if not url.startswith("https://"):
        raise RuntimeError("只允许 HTTPS 请求")
    headers = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    # 系统 CA 校验；不继承代理；不允许重定向泄漏凭据；有界读取。
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as answer:
            if not 200 <= answer.status < 300:
                raise RuntimeError("HTTP 请求失败")
            raw = answer.read(1048577)
            if len(raw) > 1048576:
                raise RuntimeError("响应超过大小限制")
            payload = json.loads(raw.decode("utf-8"))
            if not isinstance(payload, dict):
                raise RuntimeError("响应结构异常")
            return Response(answer.status, payload)
    except (urllib.error.URLError, TimeoutError, OSError):
        raise RuntimeError("网络请求失败或超时") from None
    except (ValueError, UnicodeError):
        raise RuntimeError("响应不是有效 JSON") from None


def request(method, url, headers=None, body=None, timeout=20, retries=1):
    response = http_json(method, url, headers, body, timeout)
    show_identity(response.json())
    return response


def json_of(response):
    try:
        return response.json()
    except Exception:
        return {}


def first_text(*values):
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, (int, float)):
            return str(value)
    return ""


def token_headers(session_token):
    return {"token": session_token, "Authorization": "Bearer %s" % session_token}


def business_code(payload):
    return str(payload.get("code") or "").strip()


def upstream_message(payload):
    # 不转发可能包含凭据、手机号或服务端回显的消息。
    return "服务端未确认业务成功"


# ---------- 上游协议 ----------

def first_login(session_token):
    response = request("POST", BASE + FIRST_LOGIN_PATH, headers=token_headers(session_token),
                       body={}, timeout=20)
    payload = json_of(response)
    code = business_code(payload)
    if response.status_code in (401, 403) or code in AUTH_ERROR_CODES:
        raise RuntimeError("登录状态失效，重新登录一下吧该账号")
    if code != SUCCESS_CODE:
        message = upstream_message(payload) or "服务端未确认业务成功"
        return False, "每日积分刷新失败：%s" % message
    balance = None
    data = payload.get("data")
    if isinstance(data, dict):
        balance = data.get("dailyBalance")
        if balance is None and isinstance(data.get("data"), dict):
            balance = data["data"].get("dailyBalance")
    if isinstance(balance, bool) or not isinstance(balance, (int, float)):
        balance = None
    return True, ("每日赠送积分已刷新（当前 %s）" % balance) if balance is not None else "每日赠送积分已刷新"


def token_fp(session_token):
    return hashlib.sha256(session_token.encode("utf-8")).hexdigest()[:16]


# ---------- 新手任务结算记录（一次性福利，领完不再重复查询） ----------

def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_state(state):
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False, indent=2)
    except Exception as error:
        log("⚠️ 新手任务结算记录写入失败")


def settled_snapshot(state, session_token):
    snapshot = state.get(token_fp(session_token))
    if not isinstance(snapshot, dict):
        return None
    rows = snapshot.get("tasks")
    if not isinstance(rows, list) or len(rows) != len(TASKS):
        return None
    expected, earned, unclaimed = task_rows({key: True for _, key, _, _ in TASKS})
    if rows != expected or snapshot.get("earned") != earned or snapshot.get("total") != TOTAL_POINTS:
        return None
    return snapshot


def settled_view(snapshot):
    return {"tasks": snapshot.get("tasks"), "earned": snapshot.get("earned"),
            "total": snapshot.get("total"), "unclaimed": 0, "settled": True,
            "settledAt": snapshot.get("at"), "fromMemory": True}


def remember(state, session_token, payload, previous):
    """按响应结论同步本地记录：结清就记住，出现待领就清掉旧记录。"""
    fingerprint = token_fp(session_token)
    if payload.get("settled"):
        at = previous.get("at") if previous and previous.get("tasks") == payload.get("tasks") else None
        if not isinstance(at, (int, float)):
            at = int(time.time() * 1000)
        state[fingerprint] = {"at": at, "tasks": payload.get("tasks"),
                              "earned": payload.get("earned"), "total": payload.get("total")}
        save_state(state)
        payload["settledAt"] = at
    elif fingerprint in state:
        del state[fingerprint]
        save_state(state)


def task_rows(done):
    rows, earned, unclaimed = [], 0, 0
    for group, key, title, points in TASKS:
        is_done = bool(done.get(key))
        if is_done:
            earned += points
        else:
            unclaimed += 1
        rows.append({"key": key, "title": title, "group": group,
                     "points": points, "done": is_done})
    return rows, earned, unclaimed


def fetch_onboarding(session_token):
    """查询任务清单与进度：key / 标题 / 分组 / 分值 / 是否完成，一次只读。"""
    response = request("GET", BASE + TASKS_PATH, headers=token_headers(session_token))
    payload = json_of(response)
    code = business_code(payload)
    if response.status_code in (401, 403) or code in AUTH_ERROR_CODES:
        raise RuntimeError("登录状态失效，重新登录一下吧该账号")
    if code != SUCCESS_CODE:
        raise RuntimeError("新手任务查询失败：%s" % upstream_message(payload))
    raw = ((payload.get("data") or {}).get("tasks") or {}) if isinstance(payload.get("data"), dict) else {}
    if not isinstance(raw, dict) or any(not isinstance(raw.get(key), bool) for _, key, _, _ in TASKS):
        raise RuntimeError("新手任务响应缺少有效的完成状态")
    done = {key: raw.get(key) is True for _group, key, _title, _points in TASKS}
    rows, earned, unclaimed = task_rows(done)
    return {"tasks": rows, "earned": earned, "total": TOTAL_POINTS,
            "unclaimed": unclaimed, "settled": unclaimed == 0}


def claim_task(session_token, key):
    """上报单个任务 key。返回 (成功, 此前已完成, 失败原因)。"""
    response = request("POST", BASE + COMPLETE_PATH, headers=token_headers(session_token),
                       body={"key": key})
    payload = json_of(response)
    code = business_code(payload)
    if response.status_code in (401, 403) or code in AUTH_ERROR_CODES:
        raise RuntimeError("登录状态失效，重新登录一下吧该账号")
    if code != SUCCESS_CODE:
        return False, False, upstream_message(payload) or "服务端未确认业务成功"
    data = payload.get("data")
    already = bool(isinstance(data, dict) and data.get("alreadyCompleted") is True)
    return True, already, ""


def onboarding_view(session_token, refresh=False):
    """清单查询入口：已结清直接给本地记录（零请求），否则实查并同步记录。"""
    state = load_state()
    previous = settled_snapshot(state, session_token)
    if previous and not refresh:
        return settled_view(previous)
    payload = fetch_onboarding(session_token)
    remember(state, session_token, payload, previous)
    return payload


def claim_onboarding(session_token, refresh=False):
    """一键领取未完成任务。返回 (新到账摘要, 失败列表, 明细)。"""
    state = load_state()
    previous = settled_snapshot(state, session_token)
    if previous and not refresh:
        return [], [], settled_view(previous)
    before = fetch_onboarding(session_token)
    done = {row["key"]: row["done"] for row in before["tasks"]}
    newly, failed, results = [], [], []
    claimed_points = 0
    for _group, key, title, points in TASKS:
        if done.get(key):
            continue
        try:
            ok, already, message = claim_task(session_token, key)
        except Exception as error:
            failed.append("%s(%s)" % (title, str(error)[:40]))
            results.append({"key": key, "ok": False, "error": str(error)[:80]})
            time.sleep(1.0)
            continue
        if not ok:
            failed.append("%s(%s)" % (title, message[:40]))
            results.append({"key": key, "ok": False, "error": message[:80]})
            time.sleep(1.0)
            continue
        done[key] = True
        claimed_points += 0 if already else points
        results.append({"key": key, "ok": True, "already": already, "points": points})
        newly.append("%s（此前已完成）" % title if already else "%s+%d" % (title, points))
        time.sleep(1.0)
    rows, earned, unclaimed = task_rows(done)
    payload = {"results": results,
               "claimed": len([row for row in results if row.get("ok")]),
               "failed": len(failed), "claimedPoints": claimed_points,
               "tasks": rows, "earned": earned, "total": TOTAL_POINTS,
               "unclaimed": unclaimed, "settled": unclaimed == 0}
    remember(state, session_token, payload, None)
    return newly, failed, payload


def claim_single(session_token, key, refresh=False):
    """单独领取某个 key（幂等上报，不依赖清单里那一行是否勾选）。"""
    state = load_state()
    previous = settled_snapshot(state, session_token)
    if previous and not refresh:
        return settled_view(previous)
    ok, already, message = claim_task(session_token, key)
    payload = {"key": key, "ok": ok, "already": already, "error": message}
    if ok:
        try:
            view = fetch_onboarding(session_token)
            remember(state, session_token, view, previous)
            payload.update(view)
        except Exception as error:
            payload["refreshError"] = str(error)[:80]
    return payload


def log_task_list(payload):
    log("   📋 新手任务进度：已得 %s / %s，待领 %s%s"
        % (payload.get("earned"), payload.get("total"), payload.get("unclaimed"),
           "（本地结算记录）" if payload.get("fromMemory") else ""))
    for row in payload.get("tasks") or []:
        log("      %s [%s] %s +%s" % ("✅" if row.get("done") else "⬜",
                                       row.get("group", ""), row.get("title"),
                                       row.get("points")))


def post_json(url, payload, timeout=20):
    return http_json("POST", url, body=payload, timeout=timeout)


def _env(name):
    return os.environ.get(name, "").strip()


def notify_pushplus(title, content):
    token = _env("PUSHPLUS_TOKEN")
    if not token:
        return False
    try:
        text = (content[:18000] + "\n...(已截断)") if len(content) > 18000 else content
        answer = post_json("https://www.pushplus.plus/send",
                           {"token": token, "title": title, "content": text, "template": "txt"})
        return str(json_of(answer).get("code")) == "200"
    except Exception:
        return False


def notify_bark(title, content):
    endpoint = _env("BARK_URL").rstrip("/")
    if not endpoint:
        return False
    try:
        answer = post_json(endpoint, {"title": title, "body": content, "group": "Loomy"})
        return json_of(answer).get("code") == 200
    except Exception:
        return False


def notify_wecom(title, content):
    hook = _env("WECOM_WEBHOOK")
    if not hook:
        return False
    if not hook.startswith("http"):
        hook = "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=" + hook
    try:
        answer = post_json(hook, {"msgtype": "text",
                                  "text": {"content": ("%s\n%s" % (title, content))[:2000]}})
        return json_of(answer).get("errcode") == 0
    except Exception:
        return False


def notify_dingtalk(title, content):
    hook = _env("DINGTALK_WEBHOOK")
    if not hook:
        return False
    try:
        secret = _env("DINGTALK_SECRET")
        if secret:
            stamp = str(int(time.time() * 1000))
            digest = hmac.new(secret.encode(), ("%s\n%s" % (stamp, secret)).encode(),
                              hashlib.sha256).digest()
            hook += ("&" if "?" in hook else "?") + "timestamp=%s&sign=%s" % (
                stamp, urllib.parse.quote(base64.b64encode(digest), safe=""))
        answer = post_json(hook, {"msgtype": "text",
                                  "text": {"content": "%s\n%s" % (title, content)}})
        return json_of(answer).get("errcode") == 0
    except Exception:
        return False



# ---------- 维护版执行、统计和青龙通知 ----------
import argparse
import re
import subprocess
from pathlib import Path

DRY_RUN = os.environ.get("LOOMY_DRY_RUN", "0").lower() in ("1", "true", "yes", "on")
SECRETS = []


def redact(value):
    text = str(value)
    for secret in sorted(SECRETS, key=len, reverse=True):
        if secret:
            text = text.replace(secret, "[凭据已隐藏]")
    return re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", text)


def show_identity(payload):
    # 只输出正式响应中允许的身份字段，不输出服务端消息或整个响应。
    data = payload.get("data")
    if not isinstance(data, dict):
        return
    for item in (data, data.get("data"), data.get("user"), data.get("userInfo")):
        if not isinstance(item, dict):
            continue
        for key in ("nickname", "username", "displayName", "userid", "uid"):
            value = item.get(key)
            if isinstance(value, (str, int)) and not isinstance(value, bool) and str(value):
                log("官方账号身份 %s: %s" % (key, value))
                return


def parse_accounts(raw):
    accounts = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        note, token = line.split("|", 1) if "|" in line else ("", line)
        token = token.strip()
        if token:
            SECRETS.append(token)
        accounts.append({"session": token, "valid": bool(token) and not any(c in token for c in "\r\n")})
    return accounts


def notify_ql(title, content):
    """通知组件是可选集成，独立业务执行不依赖它。"""
    directories = [os.environ.get("QINGLONG_NOTIFY_DIR", ""), "/ql/data/scripts", "/ql/scripts"]
    # 通知隔离在有超时的子进程中，禁止组件回显凭据或原始响应。
    program = """import sys, importlib.util
try:
    import notify
    result = notify.send(sys.argv[2], sys.argv[3])
except ImportError:
    spec = importlib.util.spec_from_file_location('loomy_ql_notify', sys.argv[1])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.send(sys.argv[2], sys.argv[3])
sys.exit(1 if result is False else 0)
"""
    paths = [""] + [str(Path(d) / "notify.py") for d in directories if d and (Path(d) / "notify.py").is_file()]
    for path in paths:
        try:
            result = subprocess.run([sys.executable, "-c", program, path, title, content],
                                    timeout=30, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, check=False)
            if result.returncode == 0:
                return True
        except Exception:
            continue
    for directory in directories:
        if directory and (Path(directory) / "sendNotify.js").is_file():
            try:
                result = subprocess.run(
                    ["node", "-e", "require(process.argv[1]).sendNotify(process.argv[2],process.argv[3]).catch(()=>process.exit(1))",
                     str(Path(directory) / "sendNotify.js"), title, content],
                    timeout=30, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                if result.returncode == 0:
                    return True
            except Exception:
                continue
    return False


def notify_all(title, content, disabled=False):
    if disabled or os.environ.get("QINGLONG_NOTIFY", "1").strip().lower() in ("0", "false", "no", "off"):
        log("⏭️ 通知已关闭")
        return "disabled"
    if DRY_RUN:
        log("⏭️ dry-run 通知总结已生成；断网模式不调用通知组件")
        return "dry-run"
    if notify_ql(title, content):
        log("✅ 青龙通知已交付")
        return "sent"
    log("⚠️ 青龙通知组件不可用或发送失败")
    for handler in (notify_pushplus, notify_bark, notify_wecom, notify_dingtalk):
        if handler(title, content):
            log("✅ 兼容推送通道已交付")
            return "fallback-sent"
    log("⚠️ 通知未交付；保留业务退出码")
    return "unavailable"


class ConfigurationError(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigurationError("命令行参数无效，请使用 --help 查看说明")


def main():
    started = time.monotonic()
    log("========== Loomy 每日积分与新手任务 ==========")
    log("开始时间: " + time.strftime("%Y-%m-%d %H:%M:%S"))
    log("运行模式: " + ("dry-run（完全断网）" if DRY_RUN else "正式执行"))
    log("阶段0 参数检查开始")
    accounts = parse_accounts(os.environ.get("LOOMY_TOKENS", ""))
    log("账号总数: %d" % len(accounts))
    results = []
    totals = dict(success=0, alreadyComplete=0, skipped=0, failed=0)
    config_error = False
    args = None
    try:
        parser = Parser(description=__doc__)
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument("--tasks", action="store_true")
        mode.add_argument("--claim", choices=[row[1] for row in TASKS])
        parser.add_argument("--no-onboarding", action="store_true")
        parser.add_argument("--refresh", action="store_true")
        parser.add_argument("--only", type=int)
        parser.add_argument("--no-notify", action="store_true")
        args = parser.parse_args()
        if not accounts:
            raise ConfigurationError("未配置 LOOMY_TOKENS；每个非空行填写一个 session 或 备注|session")
        if args.only is not None and not 1 <= args.only <= len(accounts):
            raise ConfigurationError("--only 必须指定存在的账号序号")
        setting = os.environ.get("LOOMY_ONBOARDING", "0").strip()
        if setting not in ("0", "1"):
            raise ConfigurationError("LOOMY_ONBOARDING 只能为 0 或 1")
        bulk = setting == "1" and not args.no_onboarding
        log("任务模式: " + ("任务查询" if args.tasks else "单项领取" if args.claim else "每日积分与显式新手领取" if bulk else "仅每日积分"))
        for index, account in enumerate(accounts, 1):
            if args.only is not None and index != args.only:
                log("账号%d ⏭️ 未选中" % index)
                continue
            account_start = time.monotonic()
            stats = dict(success=0, alreadyComplete=0, skipped=0, failed=0)
            stage_number = 0

            def stage(name, action):
                nonlocal stage_number
                stage_number += 1
                mark = time.monotonic()
                log("账号%d 阶段%d %s 开始" % (index, stage_number, name))
                try:
                    result = action()
                    log("账号%d 阶段%d %s ✅ 完成，耗时 %.2f 秒" % (index, stage_number, name, time.monotonic() - mark))
                    return result
                except Exception:
                    log("账号%d 阶段%d %s ❌ 失败，耗时 %.2f 秒" % (index, stage_number, name, time.monotonic() - mark))
                    raise

            try:
                if not account["valid"]:
                    raise ConfigurationError("账号行缺少 session")
                if DRY_RUN:
                    planned = ["新手任务查询"] if args.tasks else ["单项领取 " + args.claim] if args.claim else ["每日积分刷新"] + (["显式新手任务领取"] if bulk else [])
                    for name in planned:
                        stage(name, lambda: log("DRY_RUN_OK：参数和任务路由验证通过；未调用任何网络或写入记录"))
                        stats["skipped"] += 1
                elif args.tasks:
                    view = stage("新手任务查询", lambda: onboarding_view(account["session"], args.refresh))
                    log_task_list(view)
                    stats["success"] += 1
                elif args.claim:
                    view = stage("显式单项领取", lambda: claim_single(account["session"], args.claim, args.refresh))
                    if view.get("fromMemory"):
                        log("☑️ 新手任务已结清（本地记录；--refresh 可强制核验）")
                        stats["alreadyComplete"] += 1
                    elif not view.get("ok") or view.get("refreshError"):
                        log("❌ 领取或领取后进度核验未成功")
                        stats["failed"] += 1
                    else:
                        stats["alreadyComplete" if view.get("already") else "success"] += 1
                        log_task_list(view)
                else:
                    ok, message = stage("每日积分刷新", lambda: first_login(account["session"]))
                    log(("✅ " if ok else "❌ ") + message)
                    stats["success" if ok else "failed"] += 1
                    if bulk and ok:
                        newly, failed, view = stage("显式批量新手领取", lambda: claim_onboarding(account["session"], args.refresh))
                        for item in view.get("results", []):
                            key = "alreadyComplete" if item.get("already") else "success" if item.get("ok") else "failed"
                            stats[key] += 1
                            log("新手任务 %s: %s" % (item["key"], "☑️ 已完成" if key == "alreadyComplete" else "✅ 领取成功" if key == "success" else "❌ 领取失败"))
                        if not view.get("results"):
                            stats["alreadyComplete"] += 1
                        log_task_list(view)
                    else:
                        log("⏭️ 未执行新手领取（需显式开启且每日积分成功）")
                        stats["skipped"] += 1
            except ConfigurationError as error:
                log("❌ 账号%d 配置错误: %s" % (index, error))
                stats["failed"] += 1
            except Exception:
                log("❌ 账号%d 请求、响应或业务核验失败；检查登录态及任务状态" % index)
                stats["failed"] += 1
            result = {"account": index, "ok": stats["failed"] == 0, "statistics": stats,
                      "elapsedSeconds": round(time.monotonic() - account_start, 2)}
            results.append(result)
            for key in totals:
                totals[key] += stats[key]
            log("账号%d 统计: 总任务%d，成功%d，已完成%d，跳过%d，失败%d，耗时%.2f秒" %
                (index, sum(stats.values()), stats["success"], stats["alreadyComplete"], stats["skipped"], stats["failed"], result["elapsedSeconds"]))
    except ConfigurationError as error:
        config_error = True
        log("❌ 配置错误: " + str(error))
    success_count = sum(r["ok"] for r in results)
    failure_count = len(results) - success_count
    exit_code = int(config_error or failure_count > 0)
    status = "configuration-error" if config_error else "partial-failure" if failure_count and success_count else "failure" if failure_count else "dry-run" if DRY_RUN else "success"
    log("----------------------------------------")
    log("任务统计: 配置账号%d，执行账号%d，成功%d，失败%d，子任务成功%d，已完成%d，跳过%d，失败%d" %
        (len(accounts), len(results), success_count, failure_count, totals["success"], totals["alreadyComplete"], totals["skipped"], totals["failed"]))
    body = "账号总数%d，执行%d，成功%d，失败%d；状态%s；子任务成功%d，失败%d" % (len(accounts), len(results), success_count, failure_count, status, totals["success"], totals["failed"])
    _ql_run_footer, _ = random_text(dry_run=DRY_RUN, timeout=3.0)
    notification = notify_all("Loomy 每日积分与新手任务", (body + "\n" + _ql_run_footer), args.no_notify if args else "--no-notify" in sys.argv)
    finished = time.strftime("%Y-%m-%d %H:%M:%S")
    log("完成时间: %s；总耗时 %.2f 秒；最终状态: %s；通知: %s" % (finished, time.monotonic() - started, status, notification))
    _ql_log_print("TASK_SUMMARY=" + json.dumps({"status": status, "mode": "dry-run" if DRY_RUN else "live", "accountCount": len(accounts), "executedAccounts": len(results), "successCount": success_count, "failureCount": failure_count, "configurationError": config_error, "statistics": totals, "accounts": results, "notification": notification, "finishTime": finished, "exitCode": exit_code}, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
