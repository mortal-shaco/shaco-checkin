#!/usr/bin/env python3
# name: 影视飓风会员签到
# cron: 3 9 * * *
# License: MIT
# Upstream: Transmigration-zhou/mediastorm-club-checkin, checkin.py
# Commit: d89811f1122aa4d0a441c4cf5340df50a80f15fc
"""影视飓风会员签到（Python 3.9+，仅使用标准库）。

推荐环境变量 MEDIASTORM_ACCOUNTS：每个非空行一个账号，格式 access_token|sid，
仅按第一个 | 分割，sid 后续字符原样保留。兼容单账号 ACCESS_TOKEN + SESSION_ID；
组合变量一旦设置，优先使用且不回退旧参数。兼容脚本同目录 .env 中的凭据，
仅在进程环境未设置对应项时读取，保留上游行尾空格加 # 注释处理。
获取参数：登录微信的影视飓风会员小程序，在本人授权的 HTTPS 抓包工具中查看
checkinV2.json 请求；access_token 在查询参数中，sid 在 Extra-Data JSON 请求头中。
二者须来自同一账号同一次会话，不要使用公开示例或分享抓包；失效时重新登录获取。
原输入未提供 cron，建议每天北京时间 09:00 运行，元数据使用青龙面板时区。
MEDIASTORM_DRY_RUN=1：校验参数和构造请求，不联网、不签到、不调用通知模块。
QINGLONG_NOTIFY=auto 按 QINGLONG_NOTIFY_SCRIPTS 选择；1 强制启用，0 关闭。
选择器支持目录路径、文件名、通配符和目录编号；设置空串关闭全部通知。
可选 QINGLONG_NOTIFY_DIR 指向青龙通知脚本目录；通知失败不改变业务退出码。
此脚本只签到，不写入 .env、不刷新凭据、不更新 GitHub Secrets、不执行安装。

MIT License
Original source and attribution: Transmigration-zhou/mediastorm-club-checkin.
The supplied source files contained no additional copyright notices.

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
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import fnmatch
import json
import os
from pathlib import Path
import random
import re
import shutil
import string
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime


_QL_LOG_TITLE = '影视飓风会员签到'
_QL_LOG_MODE_VARS = ('MEDIASTORM_DRY_RUN',)
_QL_LOG_SCHEMA = (('steps',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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



CHECKIN_URL = "https://h5.youzan.com/wscump/checkin/checkinV2.json"
APP_ID = "wx92782ef90ebc836d"
KDT_ID = "149536603"
CHECKIN_ID = "6287727"
TITLE = "影视飓风会员签到"
CATALOG_ID = "e559f6b278de9d78"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36 "
    "MicroMessenger/7.0.20.1781(0x6700143B) NetType/WIFI "
    "MiniProgramEnv/Mac MacWechat/WMPF MacWechat/3.8.7(0x13080712) "
    "UnifiedPCMacWechat(0xf2641702) XWEB/18788"
)
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
MAX_RESPONSE_BYTES = 262144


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


class TaskError(Exception):
    """仅携带预定义的安全错误文本。"""


def log(message):
    _ql_log_print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def build_extra_data(sid):
    ftime = int(time.time() * 1000)
    uuid = "".join(random.choices(string.ascii_letters, k=15)) + str(ftime)
    return json.dumps({"is_weapp": 1, "sid": sid, "version": "2.226.7.101",
                       "client": "weapp", "bizEnv": "wsc", "uuid": uuid,
                       "ftime": ftime}, separators=(",", ":"), ensure_ascii=True)


def build_headers(sid):
    return {"User-Agent": USER_AGENT, "xweb_xhr": "1",
            "Content-Type": "application/json",
            "Referer": "https://servicewechat.com/wx92782ef90ebc836d/17/page-frame.html",
            "Extra-Data": build_extra_data(sid)}


def build_request(access_token, sid):
    params = {"checkinId": CHECKIN_ID, "app_id": APP_ID, "kdt_id": KDT_ID,
              "access_token": access_token}
    return urllib.request.Request(CHECKIN_URL + "?" + urllib.parse.urlencode(params),
                                  headers=build_headers(sid), method="GET")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 防止查询凭据和会话头随重定向发送至其他目标。
        raise TaskError("拒绝接口重定向，请核对服务端接口")


def request_json(request):
    try:
        opener = urllib.request.build_opener(NoRedirect())
        with opener.open(request, timeout=30) as response:
            if response.status != 200:
                raise TaskError("签到接口 HTTP 状态异常")
            payload = response.read(MAX_RESPONSE_BYTES + 1)
        if len(payload) > MAX_RESPONSE_BYTES:
            raise TaskError("签到响应超过大小限制")
        body = json.loads(payload.decode("utf-8"))
        if not isinstance(body, dict):
            raise TaskError("签到响应结构异常")
        return body
    except TaskError:
        raise
    except urllib.error.HTTPError as exc:
        raise TaskError(f"签到接口 HTTP 错误（{exc.code}），未自动重试") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise TaskError("签到网络失败或超时，结果未核实，未自动重试") from None
    except (ValueError, UnicodeError):
        raise TaskError("签到响应不是有效 JSON") from None


def safe_text(value, secrets):
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return ""
    text = str(value)
    for secret in secrets:
        if secret:
            text = text.replace(secret, "[凭据已隐藏]")
    text = re.sub(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", text)
    # 标题和身份值不接受 Cookie、令牌、会话或设备字段。
    if re.search(r"(?i)(cookie|token|session|device|imei|\bsid\b)\s*[:=]", text):
        return "[敏感字段已隐藏]"
    return " ".join(text.split())


def show_identity(body, secrets):
    data = body.get("data")
    containers = [body]
    if isinstance(data, dict):
        containers.append(data)
        for key in ("user", "userInfo", "user_info"):
            if isinstance(data.get(key), dict):
                containers.append(data[key])
    for item in containers:
        for key in ("nickname", "nickName", "username", "displayName", "display_name", "uid", "public_uid"):
            identity = safe_text(item.get(key), secrets)
            if identity:
                log(f"官方账号身份（{key}）：{identity}")
                return


def do_checkin(access_token, sid, secrets=()):
    body = request_json(build_request(access_token, sid))
    secrets = tuple(secrets) + (access_token, sid)
    show_identity(body, secrets)
    code = body.get("code")
    if type(code) is int and code == 1000030071:
        log("☑️ 今日已签到，跳过")
        return "already_complete"
    data = body.get("data")
    if type(code) is not int or code != 0 or not isinstance(data, dict) or data.get("success") is not True:
        suffix = f"（业务码 {code}）" if type(code) is int else "（业务码缺失或格式异常）"
        raise TaskError("签到失败" + suffix)
    log("✅ 签到成功！")
    awards = data.get("list")
    if isinstance(awards, list):
        for award in awards:
            infos = award.get("infos") if isinstance(award, dict) else None
            title = safe_text(infos.get("title"), secrets) if isinstance(infos, dict) else ""
            log("签到成功！获得: " + (title or "奖励"))
    return "success"


def _load_env(env_file=""):
    path = Path(env_file) if env_file else Path(__file__).resolve().parent / ".env"
    try:
        if not path.exists():
            return
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                if key.strip() in {"MEDIASTORM_ACCOUNTS", "ACCESS_TOKEN", "SESSION_ID"}:
                    os.environ.setdefault(key.strip(), value.split(" #")[0].strip())
    except (OSError, UnicodeError):
        raise TaskError("无法读取本地 .env 凭据文件") from None


def load_accounts():
    if "MEDIASTORM_ACCOUNTS" in os.environ:
        lines = [line.strip() for line in os.environ["MEDIASTORM_ACCOUNTS"].splitlines() if line.strip()]
        if not lines:
            raise TaskError("MEDIASTORM_ACCOUNTS 未包含任何账号")
        return [tuple(line.split("|", 1)) if "|" in line else (line, "") for line in lines]
    token = os.environ.get("ACCESS_TOKEN", "").strip()
    sid = os.environ.get("SESSION_ID", "").strip()
    if not token and not sid:
        raise TaskError("缺少 MEDIASTORM_ACCOUNTS，或旧参数 ACCESS_TOKEN 与 SESSION_ID")
    return [(token, sid)]


def validate_account(account):
    token, sid = account
    if not token or not sid or token != token.strip() or sid != sid.strip():
        raise TaskError("账号格式错误：每行应为同一账号的 access_token|sid，两项均不能为空或带首尾空格")
    if any(ord(c) < 32 or ord(c) == 127 for c in token + sid):
        raise TaskError("账号凭据含不支持的控制字符")


def notification_selected():
    mode = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode in DISABLED:
        return False
    if mode not in ENABLED | {"auto"}:
        return False
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return mode in ENABLED
    path = Path(__file__).resolve()
    aliases = {CATALOG_ID, path.name, "candidate.py", "checkin.py", path.as_posix()}
    for parent in path.parents:
        aliases.add(path.relative_to(parent).as_posix())
    selectors = re.split(r"[,;\s]+", selection.strip())
    return any(selector and any(fnmatch.fnmatchcase(alias, selector) for alias in aliases)
               for selector in selectors)


def send_notification(summary, dry_run, *, _ql_footer=""):
    selected = notification_selected()
    if dry_run:
        log("⏭️ 通知预演：已生成脱敏摘要；断网模式不加载或调用通知模块")
        return "dry-run"
    if not selected:
        log("⏭️ 通知未启用：QINGLONG_NOTIFY 或脚本选择列表未命中")
        return "disabled"
    body = ((f"状态：{summary['status']}；账号总数：{summary['accounts']}；"
            f"成功：{summary['succeeded']}；失败：{summary['failed']}；"
            f"配置错误：{summary['configuration_errors']}；已签到：{summary['already_complete']}" + ("\n" + _ql_footer if _ql_footer else "")))
    # 在独立子进程调用可选青龙通知组件；不传递业务凭据、不输出组件原始日志。
    child_env = {k: v for k, v in os.environ.items()
                 if k not in {"MEDIASTORM_ACCOUNTS", "ACCESS_TOKEN", "SESSION_ID"}}
    roots = []
    if os.environ.get("QINGLONG_NOTIFY_DIR"):
        roots.append(Path(os.environ["QINGLONG_NOTIFY_DIR"]))
    roots.extend([Path("/ql/data/scripts"), Path("/ql/scripts")])
    py_runner = (
        "import importlib.util,os,sys; "
        "sys.path.insert(0,os.path.dirname(os.path.abspath(sys.argv[1]))); "
        "s=importlib.util.spec_from_file_location('ql_notify',sys.argv[1]); "
        "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
        "m.send(sys.argv[2],sys.argv[3])"
    )
    commands = [[sys.executable, "-c",
                 "import sys; sys.path.insert(0,sys.argv[1]); from notify import send; send(sys.argv[2],sys.argv[3])",
                 str(Path(__file__).resolve().parent), TITLE, body]]
    for root in roots:
        if (root / "notify.py").is_file():
            commands.append([sys.executable, "-c", py_runner, str(root / "notify.py"), TITLE, body])
    node = shutil.which("node")
    if node:
        for root in roots:
            if (root / "sendNotify.js").is_file():
                commands.append([node, "-e", "Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>process.exit(1))",
                                 str((root / "sendNotify.js").resolve()), TITLE, body])
    for command in commands:
        try:
            result = subprocess.run(command, env=child_env, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=20, check=False)
            if result.returncode == 0:
                log("✅ 脱敏任务摘要通知已发送")
                return "sent"
        except (OSError, subprocess.TimeoutExpired):
            continue
    log("⚠️ 青龙通知组件不可用或发送失败，保留业务退出码")
    return "unavailable-or-failed"


def main():
    started = time.monotonic()
    dry_run = os.environ.get("MEDIASTORM_DRY_RUN", "0").strip().lower() in ENABLED
    _ql_log_print("=" * 50)
    log(f"任务：{TITLE}；开始时间：{datetime.now().isoformat(timespec='seconds')}")
    log("运行模式：" + ("断网预演" if dry_run else "正式签到"))
    results = []
    config_errors = 0
    accounts = []
    try:
        _load_env()
        accounts = load_accounts()
    except TaskError as exc:
        config_errors = 1
        log(f"❌ 配置错误：{exc}")
    except Exception:
        config_errors = 1
        log("❌ 配置解析异常（详情已隐藏）")
    log(f"账号数量：{len(accounts)}")
    all_secrets = tuple(value for account in accounts for value in account)
    for index, account in enumerate(accounts, 1):
        account_start = time.monotonic()
        steps = {"total": 2, "success": 0, "already_complete": 0, "skipped": 0, "failed": 0}
        stage = 1
        stage_start = time.monotonic()
        status = "failure"
        try:
            log(f"账号 {index} / 阶段 1：参数检查")
            validate_account(account)
            steps["success"] += 1
            log(f"✅ 参数完整；阶段 1 耗时 {time.monotonic() - stage_start:.3f} 秒")
            stage = 2
            stage_start = time.monotonic()
            log(f"账号 {index} / 阶段 2：" + ("构造签到请求" if dry_run else "签到请求"))
            if dry_run:
                build_request(*account)
                steps["skipped"] += 1
                status = "dry-run"
                log("✅ DRY_RUN_OK：请求构造通过，未联网、未执行签到")
            else:
                status = do_checkin(*account, secrets=all_secrets)
                steps["already_complete" if status == "already_complete" else "success"] += 1
        except TaskError as exc:
            steps["failed"] += 1
            if stage == 1:
                steps["skipped"] += 1
            log(f"❌ {exc}")
        except Exception:
            steps["failed"] += 1
            if stage == 1:
                steps["skipped"] += 1
            log("❌ 执行异常，详情已隐藏；账号未通过验证")
        log(f"阶段 {stage} 结束；耗时 {time.monotonic() - stage_start:.3f} 秒")
        elapsed = round(time.monotonic() - account_start, 3)
        log(f"账号 {index} 统计：总任务 {steps['total']}，成功 {steps['success']}，"
            f"已完成 {steps['already_complete']}，跳过 {steps['skipped']}，失败 {steps['failed']}；"
            f"耗时 {elapsed:.3f} 秒；状态 {status}")
        results.append({"account": index, "status": status, "steps": steps, "elapsed_seconds": elapsed})
    failed = sum(result["status"] == "failure" for result in results)
    succeeded = sum(result["status"] in {"success", "already_complete"} for result in results)
    exit_code = int(bool(config_errors or failed))
    status = ("configuration-error" if config_errors else "partial-failure" if failed and failed < len(results)
              else "failure" if failed else "dry-run" if dry_run else "success")
    summary = {"task": TITLE, "status": status, "mode": "dry-run" if dry_run else "live",
               "accounts": len(accounts), "succeeded": succeeded, "failed": failed,
               "already_complete": sum(r["status"] == "already_complete" for r in results),
               "dry_run_accounts": sum(r["status"] == "dry-run" for r in results),
               "configuration_errors": config_errors, "results": results, "exit_code": exit_code}
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        summary["notification"] = send_notification(summary, dry_run, _ql_footer=_ql_run_footer)
    except Exception:
        log("⚠️ 通知处理异常，保留业务退出码")
        summary["notification"] = "unavailable-or-failed"
    summary["elapsed_seconds"] = round(time.monotonic() - started, 3)
    summary["finished_at"] = datetime.now().isoformat(timespec="seconds")
    _ql_log_print("-" * 50)
    totals = {key: sum(r["steps"][key] for r in results)
              for key in ("total", "success", "already_complete", "skipped", "failed")}
    summary["steps"] = totals
    log(f"最终账号统计：总数 {len(accounts)}，成功 {succeeded}，预演 {summary['dry_run_accounts']}，失败 {failed}，配置错误 {config_errors}")
    log(f"子任务统计：总数 {totals['total']}，成功 {totals['success']}，已完成 {totals['already_complete']}，跳过 {totals['skipped']}，失败 {totals['failed']}")
    log(f"总耗时：{summary['elapsed_seconds']:.3f} 秒；完成时间：{summary['finished_at']}；通知状态：{summary['notification']}")
    log(f"最终状态：{status}；退出码：{exit_code}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
