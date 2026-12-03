#!/usr/bin/env python3
# name: ZCode 套餐领取（国内及国际版）
# cron: 1 9 * * *
# 来源：L0NE-6/ZCode-Daily，zcode_cn_daily.py、zcode_intl_daily.py；登录说明参考 zcode_login.py
# 上游许可：MIT；本维护版本沿用 MIT。
"""
ZCode 国内及国际版套餐状态和领取。保留每日上午 09:01 的青龙计划。
--region cn/intl/all 或 ZCODE_REGION 选择对应授权账号；--only 保留原账号序号。
ZCODE_CN_TOKENS、ZCODE_INTL_TOKENS 每行填写本人的套餐 JWT，可附真实设备值。
旧备注前缀和原验证码尾段仍可解析。旧 ZCODE_CAPTCHA_PARAM 可留原配置。
遇验证码、风控、限流或官方客户端专属套餐时结束该账号的领取步骤，按应用提示操作。
设备值优先使用本人显式配置，兼容脚本旁本人的旧设备文件；缺失时不附设备值。
ZCODE_PLAN_ID 可从已下发的套餐中指定目标。ZCODE_APP_VERSION 用于正常版本协商。
ZCODE_ACTIVATION=1 的旧任务在本地提示打开官方客户端完成活动条件。
ZCODE_MARKETING_RECHECK=0 关闭已领活动位的只读复查。
--preview 只读查询；--no-notify 关闭本轮通知；ZCODE_CN_DRY_RUN 或 ZCODE_INTL_DRY_RUN 完全断网。
QINGLONG_NOTIFY 默认 auto，按通知策略仅通知选中的脚本；未配置选择列表时不推送。
设 1/true/yes/on 开启；0/false/no/off 关闭，--no-notify 优先关闭。
QINGLONG_NOTIFY_SCRIPTS 设置后替换默认选择，空值关闭；逗号、分号或空白分隔，
支持目录相对路径、文件名、文件名通配符及目录编号 a0a7b04503bfb900，* 选择全部。
自动发现青龙 notify.py 或 sendNotify.js；可用 QINGLONG_NOTIFY_DIR 指定目录。
通知失败不改变业务退出码；预演只模拟通知，绝不导入或运行通知模块。
原推送参数 PUSHPLUS_TOKEN/BARK_URL/WECOM_WEBHOOK/DINGTALK_WEBHOOK/
DINGTALK_SECRET 保留，青龙通知不可用时尝试。不得配置非 HTTPS 推送地址。
不自动登录、不安装软件、不发布文本、不重试领取 POST，以避免重复副作用。
已确认领取写入区域台账 zcode_{cn|intl}_claim_ledger.json（仅哈希与套餐标识，保留 90 天）；
预演与 --preview 不写入台账；不创建或改写设备文件。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
# 随任务提供的源码没有额外版权声明；保留来源归属及 MIT 许可。
#
# MIT License
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

import argparse
import base64
import hashlib
import hmac
import fnmatch
import fcntl
import importlib.util
import json
import os
import platform as host_platform
import re
import subprocess
import sys
import tempfile
import time
import stat
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone


_QL_LOG_TITLE = 'ZCode 套餐领取（国内及国际版）'
_QL_LOG_MODE_VARS = ('ZCODE_CN_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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



ORIGIN = "https://zcode.z.ai"
PREVIEW_PATH = "/api/v1/zcode-plan/billing/preview"
CLAIM_PATH = "/api/v1/zcode-plan/billing/claim"
MARKETING_QUERY_PATH = "/api/v1/marketing/touch"
MARKETING_ACTION_PATH = "/api/v1/marketing/touch/action"
DEFAULT_APP_VERSION = "3.18.0"
MARKETING_MIN_APP_VERSION = "3.17.1"
MARKETING_MAX_DEPTH = 12
MARKETING_MAX_NODES = 4096
MARKETING_MAX_DELIVERIES = 32
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
CLAIM_LEDGER_VERSION = 1
CLAIM_LEDGER_RETENTION_SECONDS = 90 * 24 * 60 * 60
BEIJING_TZ = timezone(timedelta(hours=8))
FAILURE_LABELS = {
    1001: "没有这个套餐",
    1002: "活动未开始或已结束",
    1003: "已领取本期套餐",
    1004: "账号或版本不在活动范围",
    1005: "今日次数用完",
    3001: "参数错误，请检查设备参数",
    3007: "官方客户端要求完成验证",
    401: "登录失效，请重新登录",
}
DRY = False
SECRETS = []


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


def log(message):
    _ql_log_print(beijing_now().strftime("[%H:%M:%S] ") + str(message), flush=True)


def safe(value, public_uid=False):
    text = str(value)
    for secret in sorted(set(SECRETS), key=len, reverse=True):
        if secret:
            text = text.replace(secret, "[已脱敏]")
    text = re.sub(r"[\r\n\x00-\x1f\x7f]", " ", text)
    if not public_uid:
        text = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号已脱敏]", text)
    return text


class TaskError(Exception):
    pass


class ServiceStop(TaskError):
    """The service requires account-owner action or has paused requests."""


def service_boundary(status, payload=None, text=''):
    if status == 429:
        raise ServiceStop('官方服务限流，本轮账号停止请求')
    if status in (401, 403, 405, 412, 418, 423):
        raise ServiceStop(f'官方拒绝请求或需要验证（HTTP {status}），请在 ZCode 客户端处理')
    payload = payload if isinstance(payload, dict) else {}
    code = _int_value(payload.get('code'))
    message = ' '.join(value for key in ('message', 'msg', 'error') if isinstance((value := payload.get(key)), str))
    if code in (3001, 3007, 3012, 429, 403) or re.search(
            r'captcha required|invalid captcha|challenge required|verify you are human|<title>\s*just a moment|账号风控|请完成人机验证|需要验证码|验证码(?:无效|未通过)|触发限流',
            message or text, re.I):
        raise ServiceStop('官方要求设备校验、验证或限制了账号，请在 ZCode 客户端处理')


class Response:
    def __init__(self, status, payload, raw_size=0):
        self.status_code = status
        self.payload = payload
        self.raw_size = raw_size

    def json(self):
        return self.payload


def request(method, url, headers=None, body=None, timeout=15, max_bytes=None):
    if DRY:
        raise TaskError("预演禁止网络请求")
    if not url.startswith("https://"):
        raise TaskError("拒绝非 HTTPS 请求")
    product_request = url.startswith(ORIGIN + "/")
    limit = MAX_RESPONSE_BYTES if max_bytes is None else max_bytes

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, hdrs, newurl):
            return None

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    raw = None if body is None else json.dumps(body).encode()
    hdr = dict(headers or {})
    if body is not None:
        hdr.setdefault("Content-Type", "application/json")
    try:
        req = urllib.request.Request(url, data=raw, headers=hdr, method=method)
        try:
            response = opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            status = response.code
            if product_request:
                service_boundary(status)
            data = response.read(limit + 1)
        if len(data) > limit:
            raise TaskError("响应过大")
        if not data:
            return Response(status, {}, 0)
        try:
            payload = json.loads(data)
        except (ValueError, UnicodeError):
            if product_request:
                service_boundary(status, text=data[:65536].decode(errors='replace'))
            raise
        if product_request:
            service_boundary(status, payload)
        if not isinstance(payload, dict):
            raise ValueError()
        return Response(status, payload, len(data))
    except TaskError:
        raise
    except Exception:
        raise TaskError("网络、TLS 或响应格式异常（已隐藏原始内容）") from None


def json_of(response):
    return response.json()


def post_json(url, payload, timeout=20):
    return request("POST", url, body=payload, timeout=timeout)


def beijing_now():
    return datetime.now(BEIJING_TZ)


def first_text(*values):
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, (int, float)):
            return str(value)
    return ""


def app_version():
    return os.environ.get("ZCODE_APP_VERSION", "").strip() or DEFAULT_APP_VERSION


def client_platform():
    system = host_platform.system().lower()
    machine = host_platform.machine().lower()
    if system == "windows":
        return "win32-x64"
    if system == "darwin":
        return "darwin-arm64" if "arm" in machine else "darwin-x64"
    return "linux-arm64" if ("arm" in machine or "aarch64" in machine) else "linux-x64"


def preview(region_jwt, device_mid):
    url = "%s%s?app_version=%s&platform=%s" % (
        ORIGIN,
        PREVIEW_PATH,
        urllib.parse.quote(app_version(), safe=""),
        urllib.parse.quote(client_platform(), safe=""),
    )
    headers = {"X-Device-Mid": device_mid} if device_mid else {}
    if region_jwt:
        headers["Authorization"] = "Bearer %s" % region_jwt
    return request("GET", url, headers=headers)


def claim(jwt, plan_id, device_mid):
    headers = {
        "Authorization": "Bearer %s" % jwt,
        "Content-Type": "application/json",
        "X-ZCode-App-Version": app_version(),
        "X-Platform": client_platform(),
    }
    if device_mid:
        headers["X-Device-Mid"] = device_mid
    return request("POST", ORIGIN + CLAIM_PATH, headers=headers, body={"plan_id": plan_id})


def _env(name):
    return os.environ.get(name, "").strip()


def _int_value(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return None


def _epoch_seconds(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if number > 0 else None


def _safe_identifier(value, limit=256):
    if not isinstance(value, str):
        return ""
    value = value.strip()
    if not value or len(value) > limit or any(ord(char) < 32 for char in value):
        return ""
    return value


def _version_tuple(value):
    text = str(value or "").strip().lower().lstrip("v").split("-", 1)[0]
    if not text:
        return None
    parts = text.split(".")
    numbers = []
    for part in parts[:3]:
        try:
            numbers.append(int(part))
        except (TypeError, ValueError):
            return None
    while len(numbers) < 3:
        numbers.append(0)
    return tuple(numbers)


def _version_at_least(value, minimum):
    current = _version_tuple(value)
    required = _version_tuple(minimum)
    if current is None or required is None:
        return False
    return current >= required


def _parse_entitlements(raw):
    entitlements = []
    if not isinstance(raw, list):
        return entitlements
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        show_name = first_text(entry.get("show_name"), entry.get("showName"), entry.get("name"))
        if not show_name:
            continue
        entitlements.append({
            "name": show_name,
            "unit": first_text(entry.get("unit_type"), entry.get("unitType"), entry.get("unit")),
            "grant": entry.get("grant_units", entry.get("grantUnits", entry.get("grant", 0))),
            "period": first_text(entry.get("period")),
        })
    return entitlements


def _normalize_plan(raw, source, default_priority=0, campaign_ids=None):
    if not isinstance(raw, dict):
        return None
    plan_id = _safe_identifier(first_text(raw.get("plan_id"), raw.get("planId")))
    if not plan_id:
        return None
    priority = _int_value(raw.get("priority"))
    if priority is None:
        priority = default_priority
    campaigns = []
    for campaign in campaign_ids or []:
        campaign = _safe_identifier(campaign)
        if campaign and campaign not in campaigns:
            campaigns.append(campaign)
    return {
        "plan_id": plan_id,
        "name": first_text(raw.get("name")) or plan_id,
        "description": first_text(raw.get("description")),
        "priority": priority,
        "starts_at": _epoch_seconds(raw.get("starts_at", raw.get("startsAt"))),
        "ends_at": _epoch_seconds(raw.get("ends_at", raw.get("endsAt"))),
        "entitlements": _parse_entitlements(raw.get("entitlements")),
        "sources": [source],
        "campaign_ids": campaigns,
    }


def parse_plans(payload):
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    raw = data.get("plans")
    plans = []
    if isinstance(raw, list):
        for item in raw:
            plan = _normalize_plan(item, "billing")
            if plan is not None:
                plans.append(plan)
    return plans


def _merge_plan_into(existing, incoming):
    if not existing.get("name") or existing.get("name") == existing.get("plan_id"):
        existing["name"] = incoming.get("name") or existing.get("name")
    if not existing.get("description"):
        existing["description"] = incoming.get("description", "")
    existing["priority"] = max(existing.get("priority", 0), incoming.get("priority", 0))
    if existing.get("starts_at") is None and incoming.get("starts_at") is not None:
        existing["starts_at"] = incoming["starts_at"]
    if existing.get("ends_at") is None and incoming.get("ends_at") is not None:
        existing["ends_at"] = incoming["ends_at"]
    if not existing.get("entitlements") and incoming.get("entitlements"):
        existing["entitlements"] = [dict(entry) for entry in incoming["entitlements"]]
    for source in incoming.get("sources", []):
        if source not in existing["sources"]:
            existing["sources"].append(source)
    for campaign in incoming.get("campaign_ids", []):
        if campaign not in existing["campaign_ids"]:
            existing["campaign_ids"].append(campaign)


def merge_plan_sources(*groups):
    plans = []
    by_id = {}
    for group in groups:
        for raw in group or []:
            if not isinstance(raw, dict):
                continue
            plan_id = _safe_identifier(raw.get("plan_id"))
            if not plan_id:
                continue
            incoming = {
                "plan_id": plan_id,
                "name": first_text(raw.get("name")) or plan_id,
                "description": first_text(raw.get("description")),
                "priority": _int_value(raw.get("priority")) or 0,
                "starts_at": _epoch_seconds(raw.get("starts_at")),
                "ends_at": _epoch_seconds(raw.get("ends_at")),
                "entitlements": _parse_entitlements(raw.get("entitlements")),
                "sources": list(raw.get("sources") or []),
                "campaign_ids": list(raw.get("campaign_ids") or []),
            }
            existing = by_id.get(plan_id)
            if existing is None:
                by_id[plan_id] = incoming
                plans.append(incoming)
            else:
                _merge_plan_into(existing, incoming)
    return plans


def _marketing_headers(jwt, device_mid):
    headers = {
        "X-Client-Language": "zh-CN",
        "X-ZCode-App-Version": app_version(),
    }
    if jwt:
        headers["Authorization"] = "Bearer %s" % jwt
    if device_mid:
        headers["X-Device-Mid"] = device_mid
    return headers


def _source_result(ok, plans=None, error="", skipped=False, deployed=True, delivery_count=None):
    return {
        "ok": bool(ok),
        "plans": plans or [],
        "error": error,
        "skipped": bool(skipped),
        "deployed": bool(deployed),
        "delivery_count": delivery_count,
    }


def _marketing_plan_metadata(raw, default_priority):
    plan = _normalize_plan(raw, "marketing", default_priority)
    if plan is None:
        plan = _normalize_plan(
            raw.get("zcode_plan") if isinstance(raw, dict) else None,
            "marketing",
            default_priority,
        )
    return plan


def _walk_marketing_delivery(delivery):
    metadata = {}
    action_plan_ids = []
    seen = set()
    budget = [MARKETING_MAX_NODES]
    delivery_priority = _int_value(delivery.get("priority")) or 0

    def remember_plan(plan):
        if plan is None:
            return
        existing = metadata.get(plan["plan_id"])
        if existing is None:
            metadata[plan["plan_id"]] = plan
        else:
            _merge_plan_into(existing, plan)

    def walk(node, depth):
        if depth > MARKETING_MAX_DEPTH or budget[0] <= 0:
            return
        if isinstance(node, (dict, list)):
            marker = id(node)
            if marker in seen:
                return
            seen.add(marker)
        budget[0] -= 1
        if isinstance(node, dict):
            remember_plan(_marketing_plan_metadata(node, delivery_priority))
            nested = node.get("zcode_plan")
            if isinstance(nested, dict):
                remember_plan(_normalize_plan(nested, "marketing", delivery_priority))
            action = node.get("action")
            if isinstance(action, dict) and action.get("type") == "claim_zcode_plan":
                args = action.get("args")
                plan_id = _safe_identifier(args.get("plan_id")) if isinstance(args, dict) else ""
                if plan_id and plan_id not in action_plan_ids:
                    action_plan_ids.append(plan_id)
            for value in node.values():
                walk(value, depth + 1)
        elif isinstance(node, list):
            for value in node:
                walk(value, depth + 1)

    walk(delivery, 0)
    campaign_id = _safe_identifier(delivery.get("campaign_id"))
    found = []
    for plan_id in action_plan_ids:
        plan = metadata.get(plan_id)
        if plan is None:
            plan = {
                "plan_id": plan_id,
                "name": plan_id,
                "description": "",
                "priority": delivery_priority,
                "starts_at": None,
                "ends_at": None,
                "entitlements": [],
                "sources": ["marketing"],
                "campaign_ids": [],
            }
        else:
            plan = dict(plan)
            plan["entitlements"] = [dict(entry) for entry in plan.get("entitlements", [])]
            plan["sources"] = list(plan.get("sources", []))
            plan["campaign_ids"] = list(plan.get("campaign_ids", []))
        if campaign_id and campaign_id not in plan["campaign_ids"]:
            plan["campaign_ids"].append(campaign_id)
        found.append(plan)
    return found


def parse_marketing_plans(payload):
    data = payload.get("data") if isinstance(payload, dict) else None
    deliveries = data.get("deliveries") if isinstance(data, dict) else None
    if not isinstance(deliveries, list):
        return [], "营销套餐查询失败：上游未返回有效活动列表"
    if len(deliveries) > MARKETING_MAX_DELIVERIES:
        return [], "营销套餐查询失败：活动列表超过上限 %d" % MARKETING_MAX_DELIVERIES
    plans = []
    for delivery in deliveries:
        if not isinstance(delivery, dict):
            continue
        plans.extend(_walk_marketing_delivery(delivery))
    return merge_plan_sources(plans), ""


def query_billing_plans(jwt, device_mid):
    try:
        response = preview(jwt, device_mid)
    except ServiceStop:
        raise
    except TaskError as error:
        return _source_result(False, error="套餐预览请求失败: %s" % error)
    if response.status_code == 404:
        return _source_result(False, error="领取接口尚未部署（活动未上线）")
    if response.status_code == 401:
        return _source_result(False, error="登录状态失效，请重新登录")
    payload = json_of(response)
    code = _int_value(payload.get("code"))
    if response.status_code != 200 or code not in (0, None):
        label = FAILURE_LABELS.get(code) if isinstance(code, int) else None
        return _source_result(False, error="套餐预览查询失败: %s" % (label or "业务响应未确认成功"))
    if not isinstance(payload.get("data"), dict):
        return _source_result(False, error="套餐预览响应缺少有效 data")
    log_identities(payload)
    return _source_result(True, plans=parse_plans(payload))


def query_marketing_plans(jwt, device_mid):
    version = app_version()
    if not _version_at_least(version, MARKETING_MIN_APP_VERSION):
        return _source_result(
            False,
            error="营销套餐查询跳过：ZCODE_APP_VERSION=%s 低于 marketing/touch 最低版本 %s"
                  % (version, MARKETING_MIN_APP_VERSION),
            skipped=True,
        )
    try:
        response = request(
            "GET",
            ORIGIN + MARKETING_QUERY_PATH + "?seq=0",
            headers=_marketing_headers(jwt, device_mid),
            timeout=15,
        )
    except ServiceStop:
        raise
    except TaskError as error:
        return _source_result(False, error="营销套餐查询失败: %s" % error)
    if response.status_code == 404:
        return _source_result(True, plans=[], deployed=False)
    payload = json_of(response)
    code = _int_value(payload.get("code"))
    if response.status_code != 200 or code != 0 or payload.get("success") is False:
        label = FAILURE_LABELS.get(code) if isinstance(code, int) else None
        return _source_result(False, error="营销套餐查询失败: %s" % (label or "业务响应未确认成功"))
    plans, error = parse_marketing_plans(payload)
    if error:
        return _source_result(False, error=error)
    data = payload.get("data") if isinstance(payload, dict) else None
    deliveries = data.get("deliveries") if isinstance(data, dict) else None
    return _source_result(True, plans=plans, delivery_count=len(deliveries) if isinstance(deliveries, list) else None)


def source_warning(*sources):
    failures = []
    skipped = []
    for label, result in sources:
        if result.get("ok"):
            continue
        item = "%s: %s" % (label, result.get("error") or "未知错误")
        if result.get("skipped"):
            skipped.append(item)
        else:
            failures.append(item)
    parts = []
    if failures:
        parts.append("部分来源失败: %s" % "；".join(failures))
    if skipped:
        parts.append("来源未查询: %s" % "；".join(skipped))
    return "；" + "；".join(parts) if parts else ""


def confirm_marketing_claim(jwt, device_mid, plan):
    campaign_ids = []
    for campaign in plan.get("campaign_ids") or []:
        campaign = _safe_identifier(campaign)
        if campaign and campaign not in campaign_ids:
            campaign_ids.append(campaign)
    if not campaign_ids:
        return None, ""
    errors = []
    confirmed = 0
    for campaign_id in campaign_ids:
        try:
            response = request(
                "POST",
                ORIGIN + MARKETING_ACTION_PATH,
                headers=_marketing_headers(jwt, device_mid),
                body={"campaign_id": campaign_id, "action_type": "confirm"},
                timeout=15,
            )
        except ServiceStop:
            raise
        except TaskError as error:
            errors.append("%s: %s" % (campaign_id, error))
            continue
        payload = json_of(response)
        code = _int_value(payload.get("code"))
        if 200 <= response.status_code < 300 and code == 0 and payload.get("success") is not False:
            confirmed += 1
        else:
            label = FAILURE_LABELS.get(code) if isinstance(code, int) else None
            errors.append("%s: %s" % (campaign_id, label or "业务响应未确认成功"))
    if errors:
        if confirmed:
            return False, "营销回执部分成功（%d/%d）: %s" % (confirmed, len(campaign_ids), "；".join(errors))
        return False, "营销回执失败: %s" % "；".join(errors)
    return True, "营销回执已确认（%d 个 campaign）" % confirmed


def recheck_marketing_claim(jwt, device_mid, plan):
    if _env("ZCODE_MARKETING_RECHECK") == "0":
        return ""
    result = query_marketing_plans(jwt, device_mid)
    if not result.get("ok"):
        return "；营销复查询失败: %s" % result.get("error")
    if not result.get("deployed", True):
        return "；营销复查询接口未部署，不能作为活动位下线证据"
    delivery_count = result.get("delivery_count")
    if delivery_count == 0:
        return "；营销活动位已下线（正向证据）"
    remaining = any(item.get("plan_id") == plan.get("plan_id") for item in result.get("plans", []))
    if remaining:
        return "；营销活动位仍返回该套餐（不作为失败）"
    if delivery_count is not None:
        return "；营销活动位仍有 %d 条，但未匹配到该套餐（不作为下线证据）" % delivery_count
    return "；营销复查询未返回 deliveries 数量，不能作为活动位下线证据"


def finalize_marketing_claim(account, plan, confirmed_now=False):
    if not plan.get("campaign_ids"):
        return ""
    notes = []
    if confirmed_now:
        confirmed, confirm_note = confirm_marketing_claim(account["jwt"], account["device_mid"], plan)
        if confirmed is True:
            notes.append(confirm_note)
        elif confirmed is False:
            notes.append(confirm_note + "（不影响已确认领取）")
    recheck_note = recheck_marketing_claim(account["jwt"], account["device_mid"], plan)
    if recheck_note:
        notes.append(recheck_note.lstrip("；"))
    return "；" + "；".join(notes) if notes else ""


def ledger_path(region):
    return Path(__file__).with_name("zcode_%s_claim_ledger.json" % region)


def empty_claim_ledger():
    return {"version": CLAIM_LEDGER_VERSION, "claims": []}


def _same_beijing_day(timestamp, now):
    try:
        claimed = datetime.fromtimestamp(int(timestamp), BEIJING_TZ)
    except (TypeError, ValueError, OverflowError, OSError):
        return False
    return claimed.date() == now.astimezone(BEIJING_TZ).date()


def _normalize_claim_ledger(raw, now, region):
    if not isinstance(raw, dict) or raw.get("version") != CLAIM_LEDGER_VERSION:
        return empty_claim_ledger()
    raw_claims = raw.get("claims")
    if not isinstance(raw_claims, list):
        return empty_claim_ledger()
    now_ts = int(now.timestamp())
    cutoff = now_ts - CLAIM_LEDGER_RETENTION_SECONDS
    claims = []
    seen = set()
    for item in raw_claims:
        if not isinstance(item, dict):
            continue
        account_hash = _safe_identifier(item.get("account"), 64)
        item_region = _safe_identifier(item.get("region"), 16)
        plan_id = _safe_identifier(item.get("plan_id"))
        claimed_at = _epoch_seconds(item.get("claimed_at"))
        expiry = _epoch_seconds(item.get("expiry"))
        if len(account_hash) != 64 or any(char not in "0123456789abcdef" for char in account_hash):
            continue
        if item_region != region or not plan_id or claimed_at is None or claimed_at < cutoff:
            continue
        if claimed_at > now_ts + 24 * 60 * 60:
            continue
        claim_item = {
            "account": account_hash,
            "region": region,
            "plan_id": plan_id,
            "claimed_at": claimed_at,
            "expiry": expiry,
        }
        key = (account_hash, plan_id, claimed_at, expiry)
        if key in seen:
            continue
        seen.add(key)
        claims.append(claim_item)
    claims.sort(key=lambda claim: claim["claimed_at"])
    return {"version": CLAIM_LEDGER_VERSION, "claims": claims}


def save_claim_ledger(ledger, region):
    if DRY:
        return False, "预演禁止写入台账"
    path = ledger_path(region)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile('w', dir=path.parent, prefix=f'.{path.name}.', encoding='utf-8', delete=False) as handle:
            temp_path = Path(handle.name)
            json.dump(ledger, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temp_path, path)
        return True, ""
    except Exception as error:
        try:
            if temp_path is not None:
                temp_path.unlink()
        except OSError:
            pass
        return False, safe(error)


def load_claim_ledger(region):
    path = ledger_path(region)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return empty_claim_ledger()
    except Exception:
        log("⚠️ 领取台账不可读，按服务端现状继续")
        return empty_claim_ledger()
    if not isinstance(raw, dict) or raw.get("version") != CLAIM_LEDGER_VERSION or not isinstance(raw.get("claims"), list):
        log("⚠️ 领取台账格式或版本不支持，按服务端现状继续")
        return empty_claim_ledger()
    return _normalize_claim_ledger(raw, beijing_now(), region)


@contextmanager
def claim_ledger_session(region, preview_only):
    if preview_only:
        yield empty_claim_ledger()
        return
    fd = None
    try:
        fd = os.open(str(ledger_path(region)) + '.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield load_claim_ledger(region)
    except OSError:
        raise TaskError('同一区域已有任务，或台账目录不可写；已停止重复提交') from None
    finally:
        if fd is not None:
            os.close(fd)


def stable_account_hash(account):
    user_id = str(account.get("user_id") or "").strip()
    if user_id:
        subject = "user:" + user_id
    else:
        token_hash = hashlib.sha256(str(account.get("jwt") or "").encode("utf-8")).hexdigest()
        subject = "token:" + token_hash
    return hashlib.sha256(("%s:%s" % (account.get("region") or "cn", subject)).encode("utf-8")).hexdigest()


def _claim_matches_plan(claim_item, plan, now):
    if claim_item.get("plan_id") != plan.get("plan_id"):
        return False
    now_ts = int(now.timestamp())
    claim_expiry = _epoch_seconds(claim_item.get("expiry"))
    claimed_at = _epoch_seconds(claim_item.get("claimed_at"))
    plan_expiry = _epoch_seconds(plan.get("ends_at"))
    plan_start = _epoch_seconds(plan.get("starts_at"))
    if claim_expiry is not None and claim_expiry <= now_ts:
        return False
    if claim_expiry is not None and plan_start is not None:
        if plan_start >= claim_expiry:
            return False
        if plan_expiry is not None and claimed_at is not None and plan_expiry <= claimed_at:
            return False
        return True
    if claim_expiry is not None and plan_expiry is not None and claim_expiry == plan_expiry:
        return True
    return _same_beijing_day(claim_item.get("claimed_at"), now)


def find_claimed_plan(ledger, account_hash, plan, now, region):
    for claim_item in ledger.get("claims", []):
        if (
            claim_item.get("account") == account_hash
            and claim_item.get("region") == region
            and _claim_matches_plan(claim_item, plan, now)
        ):
            return claim_item
    return None


def latest_account_claim(ledger, account_hash, now, region, plan_id=""):
    candidates = [
        claim_item
        for claim_item in ledger.get("claims", [])
        if claim_item.get("account") == account_hash
        and claim_item.get("region") == region
        and (not plan_id or claim_item.get("plan_id") == plan_id)
    ]
    same_day = [claim_item for claim_item in candidates if _same_beijing_day(claim_item.get("claimed_at"), now)]
    if same_day:
        return max(same_day, key=lambda claim_item: claim_item["claimed_at"])
    now_ts = int(now.timestamp())
    active = [
        claim_item
        for claim_item in candidates
        if _epoch_seconds(claim_item.get("expiry")) is not None
        and _epoch_seconds(claim_item.get("expiry")) > now_ts
    ]
    if active:
        return max(active, key=lambda claim_item: claim_item["claimed_at"])
    return None


def claim_status_message(claim_item, now):
    plan_id = claim_item.get("plan_id")
    expiry = _epoch_seconds(claim_item.get("expiry"))
    if _same_beijing_day(claim_item.get("claimed_at"), now):
        message = "今日已领取: %s" % plan_id
    else:
        message = "当前无新套餐；最近已领取: %s" % plan_id
    if expiry:
        message += "（有效期至 %s）" % format_time(expiry)
    return message


def record_confirmed_claim(ledger, account_hash, plan, result, now, region):
    expiry = _epoch_seconds(plan.get("ends_at")) or _epoch_seconds(
        result.get("ends_at", result.get("endsAt")) if isinstance(result, dict) else None
    )
    claim_item = {
        "account": account_hash,
        "region": region,
        "plan_id": plan["plan_id"],
        "claimed_at": int(now.timestamp()),
        "expiry": expiry,
    }
    claims = []
    for existing in ledger.get("claims", []):
        same_period = (
            existing.get("account") == account_hash
            and existing.get("region") == region
            and existing.get("plan_id") == claim_item["plan_id"]
            and (
                _epoch_seconds(existing.get("expiry")) == expiry
                or (
                    _epoch_seconds(existing.get("expiry")) is None
                    and expiry is None
                    and _same_beijing_day(existing.get("claimed_at"), now)
                )
            )
        )
        if not same_period:
            claims.append(existing)
    claims.append(claim_item)
    ledger["claims"] = claims
    ledger = _normalize_claim_ledger(ledger, now, region)
    return save_claim_ledger(ledger, region)


def pick_plan(plans):
    wanted = os.environ.get("ZCODE_PLAN_ID", "").strip()
    if wanted:
        for plan in plans:
            if plan["plan_id"] == wanted:
                return plan
        return None
    best = None
    for plan in plans:
        if best is None or plan["priority"] > best["priority"]:
            best = plan
    return best


def _best_plan(plans):
    best = None
    for plan in plans:
        if best is None or plan.get("priority", 0) > best.get("priority", 0):
            best = plan
    return best


def plan_window_state(plan, now):
    now_ts = int(now.timestamp())
    starts_at = _epoch_seconds(plan.get("starts_at"))
    ends_at = _epoch_seconds(plan.get("ends_at"))
    if starts_at is not None and now_ts < starts_at:
        return "future"
    if ends_at is not None and now_ts >= ends_at:
        return "expired"
    return "active"


def format_time(seconds):
    if not seconds:
        return "立即"
    try:
        return datetime.fromtimestamp(int(seconds), BEIJING_TZ).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(seconds)


def describe_plan(plan):
    text = plan["name"]
    if plan.get("entitlements"):
        parts = []
        for entry in plan["entitlements"]:
            unit = entry.get("unit") or ""
            grant = entry.get("grant") or 0
            period = "每日" if entry.get("period") == "daily" else "一次性"
            parts.append("%s %s%s（%s）" % (entry["name"], grant, unit, period))
        text += "：" + "，".join(parts)
    return text


def _plan_sources(plan):
    sources = plan.get("sources") or []
    return "/".join(sources) if sources else "unknown"


def notify_pushplus(title, content):
    token = _env("PUSHPLUS_TOKEN")
    if not token:
        return False
    try:
        text = (content[:18000] + "\n...(已截断)") if len(content) > 18000 else content
        answer = post_json(
            "https://www.pushplus.plus/send",
            {"token": token, "title": title, "content": text, "template": "txt"},
        )
        return answer.status_code == 200 and str(json_of(answer).get("code")) == "200"
    except Exception:
        return False


def notify_bark(title, content):
    endpoint = _env("BARK_URL").rstrip("/")
    if not endpoint:
        return False
    try:
        answer = post_json(endpoint, {"title": title, "body": content, "group": "ZCode"})
        return answer.status_code == 200 and json_of(answer).get("code") == 200
    except Exception:
        return False


def notify_wecom(title, content):
    hook = _env("WECOM_WEBHOOK")
    if not hook:
        return False
    if not hook.startswith("http"):
        hook = "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=" + hook
    try:
        answer = post_json(
            hook,
            {"msgtype": "text", "text": {"content": ("%s\n%s" % (title, content))[:2000]}},
        )
        return answer.status_code == 200 and json_of(answer).get("errcode") == 0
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
            digest = hmac.new(
                secret.encode(),
                ("%s\n%s" % (stamp, secret)).encode(),
                hashlib.sha256,
            ).digest()
            hook += ("&" if "?" in hook else "?") + "timestamp=%s&sign=%s" % (
                stamp,
                urllib.parse.quote(base64.b64encode(digest)),
            )
        answer = post_json(
            hook,
            {"msgtype": "text", "text": {"content": "%s\n%s" % (title, content)}},
        )
        return answer.status_code == 200 and json_of(answer).get("errcode") == 0
    except Exception:
        return False


def looks_like_jwt(value):
    value = (value or "").strip()
    return value.startswith("eyJ") or value.count(".") >= 2


def jwt_user_id(jwt):
    """从 JWT 载荷里取用户标识（激活事件上报用）；取不到返回空串。"""
    try:
        payload = jwt.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload))
    except Exception:
        return ""
    for key in ("user_id", "userId", "uid", "sub", "id"):
        value = claims.get(key) if isinstance(claims, dict) else None
        if isinstance(value, (str, int)) and str(value).strip():
            return str(value).strip()
    data = claims.get("data") if isinstance(claims, dict) else None
    if isinstance(data, dict):
        for key in ("id", "user_id", "uid"):
            value = data.get(key)
            if isinstance(value, (str, int)) and str(value).strip():
                return str(value).strip()
    return ""


def account_lines(raw):
    return [line.strip() for line in raw.splitlines() if line.strip() and not line.lstrip().startswith("#")]


def parse_account(line, region="cn"):
    first, sep, rest = line.partition("|")
    if sep and not looks_like_jwt(first) and looks_like_jwt(rest.partition("|")[0]):
        token, sep, rest = rest.partition("|")
    else:
        token = first
    mid, _, captcha = rest.partition("|") if sep else ("", "", "")
    token, mid = token.strip(), mid.strip()
    captcha = captcha.strip() or _env("ZCODE_CAPTCHA_PARAM")
    SECRETS.extend([token, mid, captcha])
    if not token or not looks_like_jwt(token) or any(c in token for c in "\r\n&@ "):
        raise TaskError("账号格式错误：请每行填写一个套餐 JWT，可附带本人明确取得的设备值")
    if not mid and not DRY:
        filename = Path(__file__).with_name("zcode_%s_devices.json" % region)
        try:
            fd = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, encoding='utf-8') as handle:
                info = os.fstat(handle.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_size > 262144:
                    raise ValueError()
                store = json.load(handle)
            mid = store[hashlib.sha256(token.encode()).hexdigest()[:16]]["mid"]
            if not isinstance(mid, str):
                mid = ""
        except (OSError, ValueError, TypeError, KeyError):
            mid = ""
    if mid and not re.fullmatch(r'[A-Za-z0-9._:-]{1,256}', mid):
        raise TaskError('设备值格式无效，请核对本人客户端授权参数')
    SECRETS.append(mid)
    return {
        "jwt": token,
        "device_mid": mid,
        "verification_configured": bool(captcha),
        "user_id": jwt_user_id(token),
        "region": region,
    }


def log_identities(payload):
    data = payload.get("data")
    if not isinstance(data, dict):
        return
    identities = [data.get("user"), data.get("account"), data]
    for identity in identities:
        if not isinstance(identity, dict):
            continue
        for key in ("nickname", "username", "display_name", "displayName", "public_uid", "user_id", "uid"):
            value = identity.get(key)
            if isinstance(value, (str, int)) and not isinstance(value, bool) and str(value):
                log(
                    "👤 官方账号身份 "
                    + key
                    + ": "
                    + safe(value, public_uid=key in ("public_uid", "user_id", "uid"))
                )


def verify_claim(response, selected):
    """只接受参考源码确认的业务码；不信任远端错误文本。"""
    payload = json_of(response)
    service_boundary(response.status_code, payload)
    code = payload.get("code")
    if response.status_code == 200 and type(code) is int and code == 1003:
        log_identities(payload)
        log("☑️ ALREADY_COMPLETE：官方确认该账号已领取本期套餐")
        return "alreadyComplete", payload
    if response.status_code != 200 or type(code) is not int or code != 0:
        label = FAILURE_LABELS.get(code) if isinstance(code, int) else None
        hints = ""
        if type(code) is int and code == 1005:
            data = payload.get("data")
            plan = data.get("plan") if isinstance(data, dict) else None
            if isinstance(plan, dict):
                ends = plan.get("ends_at", plan.get("endsAt"))
                if isinstance(ends, (int, float)) and not isinstance(ends, bool):
                    try:
                        retry_at = datetime.fromtimestamp(ends, BEIJING_TZ).strftime("%Y-%m-%d %H:%M")
                        hints = "；下轮重试不早于 " + retry_at
                    except (ValueError, OverflowError, OSError):
                        pass
        raise TaskError(
            "套餐领取失败："
            + (label or "业务响应未确认成功")
            + "（HTTP %d）" % response.status_code
            + hints
        )
    log_identities(payload)
    data = payload.get("data")
    if not isinstance(data, dict):
        raise TaskError("领取响应缺少有效 data")
    plan = data.get("plan")
    if not isinstance(plan, dict) or not plan:
        raise TaskError("领取响应缺少有效套餐，未确认成功")
    returned_id = first_text(plan.get("plan_id"), plan.get("planId"))
    if returned_id and returned_id != selected["plan_id"]:
        raise TaskError("返回套餐与目标不一致")
    log(
        "✅ CLAIM_SUCCESS：领取成功；"
        + safe(selected["name"])
        + "（"
        + safe(format_time(plan.get("starts_at", plan.get("startsAt"))))
        + " ~ "
        + safe(format_time(plan.get("ends_at", plan.get("endsAt"))))
        + "）"
    )
    return "success", payload


def run_account(account, args, index):
    stats = {"total": 0, "success": 0, "alreadyComplete": 0, "skipped": 0, "failure": 0}
    started = time.monotonic()

    def stage(number, title, action=None):
        stamp = time.monotonic()
        stats["total"] += 1
        log("账号%d 阶段%d：%s" % (index, number, title))
        try:
            if action is None:
                stats["skipped"] += 1
                log("⏭️ 已跳过；耗时 %.2fs" % (time.monotonic() - stamp))
                return None
            result = action()
            completed = isinstance(result, str) and result == "alreadyComplete"
            stats["alreadyComplete" if completed else "success"] += 1
            log(
                ("☑️ 阶段已完成" if completed else "✅ 阶段完成")
                + "；耗时 %.2fs" % (time.monotonic() - stamp)
            )
            return result
        except Exception as error:
            stats["failure"] += 1
            msg = str(error) if isinstance(error, TaskError) else "处理异常（原始内容已隐藏）"
            log("❌ " + safe(msg) + "；耗时 %.2fs" % (time.monotonic() - stamp))
            raise TaskError(msg) from None

    try:
        if DRY:
            stage(1, "断网参数预演", lambda: log("DRY_RUN_OK：参数已解析，未发送请求或写入设备/台账文件"))
            stage(2, "检查需由官方客户端处理的步骤")
            stage(3, "套餐预览、营销活动位及领取预演（不发送）")
            stage(4, "营销回执与台账预演（不发送）")
        else:
            stage(1, "核对官方会话和已配置的设备字段", lambda: log(
                "👤 %s 本人账号；%s" % (account["region"], "已配置设备值" if account["device_mid"] else "使用账号会话")))
            if _env("ZCODE_ACTIVATION") == "1":
                log("⏭️ 活动需要登录或使用客户端时，请在本人官方 ZCode 客户端完成")

            region = account["region"]
            account_hash = stable_account_hash(account)

            def inspect_and_claim(ledger):
                now = beijing_now()
                billing = query_billing_plans(account["jwt"], account["device_mid"])
                marketing = query_marketing_plans(account["jwt"], account["device_mid"])
                if not billing.get('ok') and not marketing.get('ok'):
                    raise TaskError('套餐来源均未确认，请检查官方会话后重新运行')
                plans = merge_plan_sources(billing.get("plans", []), marketing.get("plans", []))
                warning = source_warning(("billing", billing), ("marketing", marketing))
                for plan in plans:
                    log(
                        "套餐："
                        + safe(describe_plan(plan))
                        + "；来源 "
                        + safe(_plan_sources(plan))
                        + "；有效期 "
                        + safe(format_time(plan["starts_at"]))
                        + " ~ "
                        + safe(format_time(plan["ends_at"]))
                    )
                log(
                    "✅ PREVIEW_SUCCESS：已验证套餐来源；billing=%s marketing=%s 合并套餐数 %d%s"
                    % (
                        "ok" if billing.get("ok") else "fail",
                        "ok" if marketing.get("ok") else ("skip" if marketing.get("skipped") else "fail"),
                        len(plans),
                        safe(warning),
                    )
                )
                if args.preview:
                    return "preview"

                wanted = os.environ.get("ZCODE_PLAN_ID", "").strip()
                if not plans:
                    ledger_claim = latest_account_claim(ledger, account_hash, now, region, wanted)
                    if ledger_claim is None and wanted:
                        ledger_claim = latest_account_claim(ledger, account_hash, now, region)
                    if ledger_claim is not None:
                        log("📒 服务端两来源为空，本地台账确认已有领取记录")
                        log("☑️ ALREADY_COMPLETE：" + safe(claim_status_message(ledger_claim, now)))
                        return "alreadyComplete"
                    if warning:
                        raise TaskError("套餐来源查询未完成且本地台账无命中%s" % warning)
                    raise TaskError("现在没有可领取的套餐，未确认领取成功")

                target = pick_plan(plans)
                if target is None:
                    ledger_claim = latest_account_claim(ledger, account_hash, now, region, wanted)
                    if ledger_claim is not None:
                        log("☑️ ALREADY_COMPLETE：" + safe(claim_status_message(ledger_claim, now)))
                        return "alreadyComplete"
                    if warning:
                        raise TaskError("指定套餐未在完整来源中确认%s" % warning)
                    raise TaskError("指定的 ZCODE_PLAN_ID 不在可领列表")

                target_claim = find_claimed_plan(ledger, account_hash, target, now, region)
                if wanted and target_claim is not None:
                    log("📒 本地台账确认该活动期已领取，跳过重复请求")
                    note = finalize_marketing_claim(account, target)
                    log("☑️ ALREADY_COMPLETE：" + safe(claim_status_message(target_claim, now) + note))
                    return "alreadyComplete"

                candidates = [target] if wanted else plans
                claimed_candidates = []
                available = []
                for candidate in candidates:
                    claim_record = find_claimed_plan(ledger, account_hash, candidate, now, region)
                    if claim_record is None:
                        available.append(candidate)
                    else:
                        claimed_candidates.append((candidate, claim_record))
                if not available:
                    candidate, claim_record = claimed_candidates[0]
                    note = finalize_marketing_claim(account, candidate)
                    log("📒 当前套餐活动期均已在本地台账确认")
                    log("☑️ ALREADY_COMPLETE：" + safe(claim_status_message(claim_record, now) + note))
                    return "alreadyComplete"

                future, active, expired = [], [], []
                for candidate in available:
                    state = plan_window_state(candidate, now)
                    if state == "future":
                        future.append(candidate)
                    elif state == "expired":
                        expired.append(candidate)
                    else:
                        active.append(candidate)
                if not active:
                    if future:
                        plan = min(future, key=lambda item: item.get("starts_at") or 0)
                        raise TaskError(
                            "活动窗口未开启: %s（北京时间 %s 开启）%s"
                            % (plan["name"], format_time(plan.get("starts_at")), warning)
                        )
                    plan = _best_plan(expired)
                    raise TaskError(
                        "活动已结束: %s（北京时间 %s 结束）%s"
                        % (plan["name"], format_time(plan.get("ends_at")), warning)
                    )

                selected = _best_plan(active)
                log(
                    "目标套餐："
                    + safe(describe_plan(selected))
                    + "；来源 "
                    + safe(_plan_sources(selected))
                )
                plan_label = ' '.join(str(selected.get(k, '')) for k in ('plan_id', 'name', 'description')).casefold()
                if account['verification_configured'] or re.search(r'start[ _-]*plan|体验套餐|试用套餐', plan_label):
                    raise ServiceStop('本期套餐需要在官方 ZCode 客户端处理，已停止本轮领取请求')
                response = claim(account['jwt'], selected['plan_id'], account['device_mid'])
                outcome, payload = verify_claim(response, selected)
                result_plan = {}
                data = payload.get("data") if isinstance(payload, dict) else None
                if isinstance(data, dict) and isinstance(data.get("plan"), dict):
                    result_plan = data["plan"]
                saved, save_error = record_confirmed_claim(
                    ledger, account_hash, selected, result_plan, beijing_now(), region
                )
                if not saved:
                    log("⚠️ 本地领取台账保存失败: %s" % save_error)
                note = finalize_marketing_claim(account, selected, confirmed_now=outcome == "success")
                if note:
                    log("营销收尾：" + safe(note.lstrip("；")))
                if warning:
                    log("来源提示：" + safe(warning.lstrip("；")))
                return outcome

            def process_plan():
                with claim_ledger_session(region, args.preview) as ledger:
                    return inspect_and_claim(ledger)

            result = stage(2, "读取 billing/marketing 套餐并领取", process_plan)
            if args.preview or result == "preview":
                stage(3, "只读预览，未领取")
                stage(4, "营销回执与台账（预览跳过）")
            elif result == "alreadyComplete":
                stage(3, "领取已由官方或本地台账确认", lambda: "alreadyComplete")
                stage(4, "营销收尾已在领取阶段处理", lambda: "alreadyComplete")
            else:
                stage(3, "套餐领取已确认", lambda: "ok")
                stage(4, "营销回执与台账已处理", lambda: "ok")
    except TaskError:
        pass
    stats["elapsedSeconds"] = round(time.monotonic() - started, 2)
    log(
        ("账号%d 统计：" % index)
        + (
            "总任务 %(total)d，成功 %(success)d，已完成 %(alreadyComplete)d，跳过 %(skipped)d，失败 %(failure)d；耗时 %(elapsedSeconds).2fs"
            % stats
        )
    )
    return stats


def notification_selected():
    switch = _env("QINGLONG_NOTIFY").lower() or "auto"
    if switch in ("0", "false", "no", "off"):
        return False
    if "QINGLONG_NOTIFY_SCRIPTS" in os.environ:
        selectors = re.split(r"[,;\s]+", _env("QINGLONG_NOTIFY_SCRIPTS"))
        identities = (
            "a0a7b04503bfb900",
            "zcode_cn_daily.py",
            "zcode_intl_daily.py",
            "checkin/zcode_cn_daily.py",
            "checkin/zcode_intl_daily.py",
            "candidates/a0a7b04503bfb900/zcode_cn_daily.py",
            Path(__file__).name,
        )
        return any(
            fnmatch.fnmatchcase(identity, selector)
            for selector in selectors
            if selector
            for identity in identities
        )
    return switch in ("1", "true", "yes", "on")


def deliver_notification(title, content, disabled=False):
    if disabled or not notification_selected():
        log("⏭️ 通知已关闭")
        return "disabled"
    if DRY:
        log("✅ 通知预演：" + content)
        return "simulated"
    dirs = [Path(__file__).parent]
    configured = _env("QINGLONG_NOTIFY_DIR")
    if configured:
        dirs.append(Path(configured))
    dirs += [Path("/ql/data/scripts"), Path("/ql/scripts")]
    candidates = [p / "notify.py" for p in dirs]
    try:
        spec = importlib.util.find_spec("notify")
    except (ImportError, ValueError, AttributeError):
        spec = None
    if spec and spec.origin:
        candidates.insert(0, Path(spec.origin))
    runner = (
        "import importlib.util,json,sys; p,t,c=json.load(sys.stdin); "
        's=importlib.util.spec_from_file_location("notify",p); m=importlib.util.module_from_spec(s); '
        'sys.path.insert(0,str(__import__("pathlib").Path(p).parent)); s.loader.exec_module(m); '
        "r=m.send(t,c); sys.exit(1 if r is False else 0)"
    )
    for path in dict.fromkeys(candidates):
        if not path.is_file():
            continue
        try:
            result = subprocess.run(
                [sys.executable, "-c", runner],
                input=json.dumps([str(path), title, content]),
                text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
            if result.returncode == 0:
                log("✅ 青龙通知已调用")
                return "sent"
        except Exception:
            pass
    js_runner = (
        'const fs=require("fs"); const [p,t,c]=JSON.parse(fs.readFileSync(0,"utf8")); '
        "Promise.resolve().then(()=>require(p).sendNotify(t,c))"
        ".then(r=>{process.exitCode=r===false?1:0}).catch(()=>{process.exitCode=1});"
    )
    for path in dict.fromkeys(p / "sendNotify.js" for p in dirs):
        if not path.is_file():
            continue
        try:
            result = subprocess.run(
                ["node", "-e", js_runner],
                input=json.dumps([str(path.resolve()), title, content]),
                text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
            if result.returncode == 0:
                log("✅ 青龙 JavaScript 通知已调用")
                return "sent"
        except Exception:
            pass
    for handler in (notify_pushplus, notify_bark, notify_wecom, notify_dingtalk):
        if handler(title, content):
            log("✅ 兼容推送已发送")
            return "sent"
    endpoint, token = _env("QL_URL").rstrip("/"), _env("QL_TOKEN")
    if endpoint and token:
        try:
            response = post_json(
                endpoint + "/api/system/notify?" + urllib.parse.urlencode({"token": token}),
                {"title": title, "content": content},
                timeout=15,
            )
            if response.status_code == 200 and str(response.json().get("code")) in ("0", "200"):
                log("✅ 青龙接口通知已发送")
                return "sent"
        except Exception:
            pass
    log("⚠️ 通知不可用或发送失败；保留业务退出码")
    return "unavailable"


def main():
    global DRY
    DRY = any(
        _env(name).lower() in ("1", "true", "yes", "on")
        for name in ("ZCODE_CN_DRY_RUN", "ZCODE_INTL_DRY_RUN")
    )
    started = time.monotonic()
    log("======== 🐉 ZCode 套餐领取（国内及国际版） ========")
    log("开始时间：" + beijing_now().isoformat(timespec="seconds"))
    log("运行模式：" + ("断网预演" if DRY else "实际执行"))
    lines = []
    for name in (
        "ZCODE_CAPTCHA_PARAM",
        "PUSHPLUS_TOKEN",
        "BARK_URL",
        "WECOM_WEBHOOK",
        "DINGTALK_WEBHOOK",
        "DINGTALK_SECRET",
        "QL_TOKEN",
    ):
        SECRETS.append(_env(name))
    results, config_error, no_notify = [], False, "--no-notify" in sys.argv[1:]
    parser = argparse.ArgumentParser(description="ZCode 套餐领取（默认国内版，可显式选择国际版）")
    parser.add_argument("--region", choices=("cn", "intl", "all"), default=_env("ZCODE_REGION") or "cn")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--only", type=int)
    parser.add_argument("--no-notify", action="store_true")
    try:

        class QuietParser(argparse.ArgumentParser):
            def error(self, message):
                raise TaskError(
                    "命令参数错误：支持 --region cn/intl/all、--preview、--only 正整数、--no-notify"
                )

        parser.__class__ = QuietParser
        args = parser.parse_args()
        if args.region not in ("cn", "intl", "all"):
            raise TaskError("ZCODE_REGION 仅支持 cn、intl 或 all")
        regions = ("cn", "intl") if args.region == "all" else (args.region,)
        lines = [
            (region, line)
            for region in regions
            for line in account_lines(os.environ.get("ZCODE_%s_TOKENS" % region.upper(), ""))
        ]
        log("区域：%s；账号总数：%d" % (args.region, len(lines)))
        if not lines:
            raise TaskError(
                "所选区域未配置账号：国内版用 ZCODE_CN_TOKENS，国际版用 ZCODE_INTL_TOKENS，每行一个套餐 JWT"
            )
        if args.only is not None and not 1 <= args.only <= len(lines):
            raise TaskError("--only 超出账号范围")
        if _env("ZCODE_ACTIVATION") not in ("", "0", "1"):
            raise TaskError("ZCODE_ACTIVATION 仅支持 0 或 1")
        if _env("ZCODE_MARKETING_RECHECK") not in ("", "0", "1"):
            raise TaskError("ZCODE_MARKETING_RECHECK 仅支持 0 或 1")
        seen_accounts = set()
        for index, (region, line) in enumerate(lines, 1):
            if args.only is not None and index != args.only:
                continue
            log("-------- 账号%d（%s） --------" % (index, "国内版" if region == "cn" else "国际版"))
            try:
                account = parse_account(line, region)
                keys = {(region, 'credential', account['jwt']), (region, 'account', stable_account_hash(account))}
                if seen_accounts.intersection(keys):
                    log(f'⏭️ 账号{index} 同区域账号已配置，本轮跳过重复请求')
                    stats = {"total":1,"success":0,"alreadyComplete":0,"skipped":1,"failure":0,"elapsedSeconds":0,"duplicate":True}
                else:
                    seen_accounts.update(keys)
                    stats = run_account(account, args, index)
            except Exception as error:
                log("❌ 阶段0：" + (safe(error) if isinstance(error, TaskError) else "参数处理异常"))
                stats = {
                    "total": 1,
                    "success": 0,
                    "alreadyComplete": 0,
                    "skipped": 0,
                    "failure": 1,
                    "elapsedSeconds": 0,
                }
                log("账号%d 统计：总任务1，成功0，已完成0，跳过0，失败1；耗时0s" % index)
            results.append({"account": index, "region": region, **stats})
    except TaskError as error:
        config_error = True
        log("账号总数：%d" % len(lines))
        log("❌ 阶段0：配置检查失败；" + safe(error) + "；耗时 %.2fs" % (time.monotonic() - started))
    failure = sum(r["failure"] > 0 for r in results)
    duplicate = sum(bool(r.get("duplicate")) for r in results)
    success = len(results) - failure - duplicate
    exit_code = 1 if config_error or failure else 0
    status = (
        "configuration-error"
        if config_error
        else (
            "partial-failure"
            if failure and success
            else "failure"
            if failure
            else "dry-run"
            if DRY
            else "success"
        )
    )
    task_stats = {
        key: sum(r[key] for r in results)
        for key in ("total", "success", "alreadyComplete", "skipped", "failure")
    }
    summary = {
        "status": status,
        "mode": "dry-run" if DRY else "live",
        "accountCount": len(lines),
        "processedAccounts": len(results),
        "successAccounts": success,
        "failedAccounts": failure,
        "skippedDuplicateAccounts": duplicate,
        "configurationError": config_error,
        "tasks": task_stats,
        "accounts": results,
        "exitCode": exit_code,
    }
    log("------------------------------------")
    log("任务统计：账号总数 %d，处理 %d，成功 %d，失败 %d，重复跳过 %d" % (len(lines), len(results), success, failure, duplicate))
    log("子任务统计：" + json.dumps(task_stats, ensure_ascii=False))
    content = "账号总数 %d，处理 %d，成功 %d，失败 %d；配置错误 %s；状态 %s" % (
        len(lines),
        len(results),
        success,
        failure,
        "是" if config_error else "否",
        status,
    )
    _ql_run_footer, _ = random_text(dry_run=DRY or bool(config_error), timeout=3.0)
    try:
        summary["notification"] = deliver_notification("ZCode 套餐领取", (content + "\n" + _ql_run_footer), no_notify)
    except Exception:
        summary["notification"] = "unavailable"
        log("⚠️ 通知异常；保留业务退出码")
    summary["elapsedSeconds"] = round(time.monotonic() - started, 2)
    summary["finishedAt"] = beijing_now().isoformat(timespec="seconds")
    log(
        "总耗时 %.2fs；完成时间 %s；通知状态 %s；最终状态 %s"
        % (summary["elapsedSeconds"], summary["finishedAt"], summary["notification"], status)
    )
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
