#!/usr/bin/env python3
# name: 天翼云盘每日签到及抽奖
# cron: 44 10 * * *
# 来源: jing207/189Checkin, checkin.py (MIT)
# SPDX-License-Identifier: GPL-3.0
# 合并来源：jemii/tyy checkin.py，提交 70ef55dee1fb8dfbfeace0c529dd4b8fb3844403（GPL-3.0）。
# 合并维护版本采用 GPL-3.0，以下原有 MIT 版权和许可声明继续保留。
# 本程序为自由软件，可依据 GNU 通用公共许可证第 3 版再分发和修改。
# 本程序不提供任何担保，包括适销性或特定用途适用性的默示担保。
# 许可证全文：https://www.gnu.org/licenses/gpl-3.0.html
# 合并来源：lijialei888/cloundqiandao / checkin.py (MIT)，提交 4d1990494ef90cbbbf878a8f5fa232bf11a89f09
# 合并来源: gitlab.com/live2364li/189checkin / checkin.py (MIT)
# 兼容参考: task catalog a239bc381f7989b5、6fe18a28ecf03c21 (MIT)。
# 原 MIT 上游文件未含额外版权声明，保留原许可和来源如下。
# MIT License
# Copyright (c) jing207/189Checkin contributors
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
"""天翼云盘账号任务。

189_ACCOUNTS: 每个非空行是 账号|密码，仅在第一个 | 分割，密码可含 |。
请在天翼云盘官网或官方客户端注册账号并设置登录密码，无需抓包。
兼容 --username / --password 单账号参数（优先于环境变量，但不推荐暴露于进程参数）。
189_DRY_RUN=1 完全断网预演，包含通知模拟，不会校验真实凭据。
189_DRAW_SIGNIN / 189_DRAW_PHOTOS=0 可关闭对应抽奖，默认均开启。
TY189_TASKS 默认 sign,draw,photos，可用逗号选择子集，顺序固定为签到和两类抽奖。
抽奖同时受原有 189_DRAW_SIGNIN / 189_DRAW_PHOTOS 开关约束，任一关闭即跳过。
抽奖回执有明确失败提示时不报中奖，哪怕响应也带有奖品名称。
沿用已发布计划每日 10:44 运行；原始来源没有 cron。
兼容 TY189_ACCOUNTS / TY189_DRY_RUN；对应 189_* 变量存在时优先，空值也不回退。
兼容 CLOUD189_ACCOUNTS / CLOUD189_DRY_RUN；优先级为 189_*、TY189_*、CLOUD189_*。
同名规范变量即使为空也优先，不回退到旧变量。
TY_ACCOUNTS 可另填迁移账号，同样只在首个 | 处分割，默认只签到。
TY_DRAW_SIGNIN / TY_DRAW_PHOTOS 仅作用于迁移账号，默认关闭。
合并后建议只保留 10:44 一份作业。如保留 01:06，把两份作业分别用 --profile 189 和 --profile ty，并配置不同账号。
任一断网预演开关启用时，整个命令断网；重复账号的抽奖只执行两个来源均允许的动作。
依赖: 公共 PyPI requests、rsa；预演无需安装它们。不会上传照片或开启相册备份。
验证码拦截须自行在官方客户端处理，不自动改密或绕过验证。
通知遵循 QINGLONG_NOTIFY 和 QINGLONG_NOTIFY_SCRIPTS 选择；未配置选择时不默认推送。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = '天翼云盘每日签到及抽奖'
_QL_LOG_MODE_VARS = ('189_DRY_RUN',)
_QL_LOG_SCHEMA = (('taskStatistics',), ('',), ('accounts',))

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


import argparse
import datetime as dt
import fnmatch
import html
import importlib.util
import json
import multiprocessing as mp
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time
from urllib.parse import urljoin, urlsplit

TITLE = '天翼云盘每日签到及抽奖'
CATALOG = 'e9e87f29cf49ea77'
LEGACY_CATALOG = '70f2505a78eb7276'
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
HOSTS = {'cloud.189.cn', 'open.e.189.cn', 'api.cloud.189.cn', 'm.cloud.189.cn'}
LOGIN = ('https://cloud.189.cn/api/portal/loginUrl.action?'
         'redirectURL=https://cloud.189.cn/web/redirect.html?returnURL=/main.action')
SUBMIT = 'https://open.e.189.cn/api/logbox/oauth2/loginSubmit.do'
SIGN = 'https://api.cloud.189.cn/mkt/userSign.action'
DRAW = 'https://m.cloud.189.cn/v2/drawPrizeMarketDetails.action'
UA = 'Qinglong-189-account-task/1.0'
SIGN_PAGE = 'https://m.cloud.189.cn/zhuanti/2016/sign/index.jsp'
DRAW_FAILURE = re.compile(
    r'(?:^|[：:，,。；;！!（(]|但(?:是)?|不过|然而)\s*(?:(?:今日|今天|本次|当前|您|该账号)\s*)*'
    r'(?:失败|(?:抽奖|签到|领奖|领取(?:奖品)?|请求)(?:失败|未成功|异常|超时)|'
    r'(?:没有|暂无|无)(?:可用的?)?抽奖(?:资格|机会)|'
    r'(?:抽奖)?资格不足|(?:抽奖)?次数(?:不足|已用完|已耗尽)|'
    r'(?:已|已经)(?:抽奖|抽取)|(?:请先|尚未|未)登录|登录(?:失效|过期)|凭据失效|'
    r'活动(?:未开始|已(?:经)?结束)|功能暂不可用|服务繁忙)(?=$|[\s：:，,。；;！!？?）)])'
)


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
    """只允许使用固定的脱敏错误描述。"""


class AccountAccessError(TaskError):
    """遇到登录或验证限制时，停止该账号的后续操作。"""


class RateLimited(AccountAccessError):
    """遇到明确限流时，本轮停止所有后续业务请求。"""


def log(message):
    _ql_log_print(f'[{dt.datetime.now():%H:%M:%S}] {message}', flush=True)


def setting(name, default=''):
    aliases = {'189_ACCOUNTS': ('TY189_ACCOUNTS', 'CLOUD189_ACCOUNTS'),
               '189_DRY_RUN': ('TY189_DRY_RUN', 'CLOUD189_DRY_RUN')}
    for key in (name, *aliases.get(name, ())):
        if key in os.environ:
            return os.environ[key]
    return default


def switch(name, default):
    value = setting(name, str(int(default))).strip().lower()
    if value not in TRUE | FALSE:
        raise TaskError(f'{name} 必须为 1/0、true/false、yes/no 或 on/off')
    return value in TRUE


def trusted_url(url):
    try:
        parsed = urlsplit(url)
        valid = (parsed.scheme == 'https' and parsed.hostname in HOSTS
                 and parsed.port in (None, 443) and not parsed.username and not parsed.password)
    except ValueError:
        valid = False
    if not valid:
        raise TaskError('接口返回了不受信任的跳转地址，已停止')
    return url


class Client:
    def __init__(self, username, password):
        try:
            import requests
            import rsa
        except ImportError:
            raise TaskError('缺少公共依赖，请在青龙 Python 依赖中安装 requests 和 rsa') from None
        self.rsa = rsa
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.headers.update({'User-Agent': UA})
        self.username, self.password = username, password
        self.secrets = [username, password]

    def close(self):
        self.session.close()

    def request(self, method, url, *, state_change=False, **kwargs):
        # 手动处理跳转，防止携带登录数据或会话头跳转到非官方域名。
        trusted_url(url)
        for _ in range(8):
            try:
                response = self.session.request(method, url, timeout=(10, 25),
                                                allow_redirects=False, **kwargs)
            except Exception:
                raise TaskError('网络请求失败或超时（未输出敏感异常）') from None
            if response.status_code == 429:
                raise RateLimited('接口限制请求频率，本轮停止，请稍后再试')
            if response.status_code in (401, 403):
                raise AccountAccessError('接口拒绝授权，请在官方客户端检查登录或验证状态')
            if response.is_redirect:
                if state_change or method != 'GET':
                    raise AccountAccessError('业务写入或登录提交遇到非预期跳转，已停止且不重试')
                target = trusted_url(urljoin(url, response.headers.get('Location', '')))
                url = target
                kwargs.pop('params', None)
                continue
            if not 200 <= response.status_code < 300:
                raise TaskError('接口 HTTP 状态异常')
            if len(response.content) > 2 * 1024 * 1024:
                raise TaskError('接口响应超过大小限制')
            return response
        raise TaskError('接口跳转次数超限')

    def json(self, method, url, **kwargs):
        try:
            data = self.request(method, url, **kwargs).json()
        except TaskError:
            raise
        except Exception:
            raise AccountAccessError('接口未返回有效 JSON，已停止该账号，请在官方客户端检查状态') from None
        if not isinstance(data, dict):
            raise AccountAccessError('接口响应结构发生变化，已停止该账号')
        self.check_access(data)
        # 收集已知敏感字段，仅用于本地日志过滤，绝不输出。
        for key in ('token', 'accessToken', 'refreshToken', 'sessionKey', 'sessionId',
                    'cookie', 'Cookie', 'toUrl', 'phone', 'mobile', 'deviceId'):
            value = data.get(key)
            if isinstance(value, str) and value:
                self.secrets.append(value)
        self.secrets.extend(str(cookie.value) for cookie in self.session.cookies if cookie.value)
        return data

    @staticmethod
    def check_access(data):
        messages = ' '.join(value for key in ('msg', 'message', 'errorMessage')
                            if isinstance(value := data.get(key), str))
        codes = {str(data.get(key)) for key in ('status', 'code', 'errorCode', 'result', 'res_code')}
        if ('429' in codes
                or re.search(r'频率(?:限制|过高)|操作过于频繁|请求过于频繁|too many requests|rate.limit', messages, re.I)):
            raise RateLimited('接口限制请求频率，本轮停止，请稍后再试')
        if (codes.intersection({'401', '403'})
                or any(str(data.get(key)).lower() in {'true', '1'}
                for key in ('needCaptcha', 'captchaRequired', 'needVerify', 'verificationRequired'))
                or re.search(r'验证码|安全验证|请先登录|登录(?:过期|失效)|captcha|unauthorized', messages, re.I)):
            raise AccountAccessError('需要本人在官方客户端完成登录或安全验证，已停止该账号')

    def public_prize(self, value):
        text = value
        for secret in sorted(set(self.secrets), key=len, reverse=True):
            if secret:
                text = text.replace(secret, '[凭据已隐藏]')
        text = re.sub(r'(?<!\d)(?:\+?86[- ]?)?1[3-9](?:[- ]?\d){9}(?!\d)',
                      '[手机号已隐藏]', text)
        text = ''.join(c if c.isprintable() else ' ' for c in text)
        return text[:160]

    def identity(self, data):
        # 仅展示官方身份字段，过滤密码、会话字段、手机号和控制字符。
        for key in ('nickname', 'nickName', 'displayName', 'username', 'userName', 'publicUid'):
            value = data.get(key)
            if isinstance(value, bool) or not isinstance(value, (str, int)):
                continue
            text = str(value)
            if (not text or any(secret and secret in text for secret in self.secrets[1:])
                    or re.search(r'(?<!\d)(?:\+?86[- ]?)?1[3-9](?:[- ]?\d){9}(?!\d)', text)
                    or not text.isprintable()):
                continue
            log(f'官方账号身份：{text}')

    @staticmethod
    def extract(page, name, input_field=False):
        if input_field:
            tags = re.findall(r'<input\b[^>]*>', page, re.I)
            for tag in tags:
                attrs = dict(re.findall(r'''([\w-]+)\s*=\s*["']([^"']*)["']''', tag))
                if attrs.get('id') == name or attrs.get('name') == name:
                    value = attrs.get('value')
                    if value:
                        return html.unescape(value)
        else:
            match = re.search(r'''\b''' + re.escape(name) + r'''\s*=\s*["']([^"']+)["']''', page)
            if match:
                return html.unescape(match.group(1))
        raise TaskError('登录页面缺少必要字段，需核验接口或在官方客户端处理验证码')

    def login(self):
        page = self.request('GET', LOGIN).text
        fields = {
            'captchaToken': self.extract(page, 'captchaToken', True),
            'lt': self.extract(page, 'lt'),
            'returnUrl': self.extract(page, 'returnUrl'),
            'paramId': self.extract(page, 'paramId'),
            'key': self.extract(page, 'j_rsaKey', True),
        }
        self.secrets.extend(fields.values())
        try:
            public_key = self.rsa.PublicKey.load_pkcs1_openssl_pem(
                ('-----BEGIN PUBLIC KEY-----\n' + fields['key'] + '\n-----END PUBLIC KEY-----').encode())
            def encrypt(value):
                return '{RSA}' + self.rsa.encrypt(value.encode(), public_key).hex()
            data = {'appKey': 'cloud', 'accountType': '01', 'userName': encrypt(self.username),
                    'password': encrypt(self.password), 'validateCode': '',
                    'captchaToken': fields['captchaToken'], 'returnUrl': fields['returnUrl'],
                    'mailSuffix': '@189.cn', 'paramId': fields['paramId']}
        except Exception:
            raise TaskError('登录加密失败，检查依赖和官方登录页') from None
        result = self.json('POST', SUBMIT, data=data, headers={'lt': fields['lt'], 'Referer': 'https://open.e.189.cn/'})
        if str(result.get('result')) != '0':
            raise AccountAccessError('登录业务失败，请检查账号密码及官方客户端登录状态')
        redirect = result.get('toUrl')
        if not isinstance(redirect, str) or not redirect:
            raise TaskError('登录未返回会话跳转地址')
        self.request('GET', trusted_url(redirect))
        self.identity(result)
        return 'success', '登录业务校验通过，已建立独立会话'

    @staticmethod
    def check_business_codes(data):
        # 兼容参考中的显式拒绝码，仍要求每个动作自己的完成字段。
        for key in ('res_code', 'result', 'code'):
            if key in data and (isinstance(data[key], bool) or data[key] not in (0, '0')):
                raise TaskError('接口业务码拒绝操作，响应内容已隐藏')

    def sign(self):
        data = self.json('GET', SIGN, state_change=True, params={'rand': str(round(time.time() * 1000))},
                         headers={'Referer': SIGN_PAGE})
        self.check_business_codes(data)
        flag, bonus = data.get('isSign'), data.get('netdiskBonus')
        if ('errorCode' in data or str(flag).lower() not in {'true', 'false'}
                or isinstance(bonus, bool) or not re.fullmatch(r'\d+(?:\.\d+)?', str(bonus))):
            raise TaskError('签到未取得明确业务成功字段')
        self.identity(data)
        if str(flag).lower() == 'true':
            return 'already', f'今日已经签到，空间奖励 {bonus}M'
        return 'success', f'签到成功，获得 {bonus}M 空间'

    def draw(self, task):
        data = self.json('GET', DRAW, params={'taskId': task, 'activityId': 'ACT_SIGNIN'},
                         state_change=True, headers={'Referer': SIGN_PAGE})
        self.check_business_codes(data)
        # prizeName 与 description 均可承载奖品，但不能覆盖同一回执的明确拒绝。
        if ('errorCode' in data or data.get('success') is False or data.get('ok') is False
                or any(isinstance(value, str) and DRAW_FAILURE.search(value.strip())
                       for value in (data.get(key) for key in ('msg', 'message', 'description', 'prizeName')))):
            raise TaskError('抽奖接口返回错误，未确认中奖')
        prize = data.get('prizeName')
        if not isinstance(prize, str) or not prize.strip():
            prize = data.get('description')
        if not isinstance(prize, str) or not prize.strip():
            raise TaskError('抽奖未取得明确奖品结果，可能已抽取、资格不足或接口变化')
        self.identity(data)
        return 'success', '抽奖成功，已确认奖品结果：' + self.public_prize(prize)


def send_python_notification(module_path, title, body):
    """在隔离子进程内使用青龙标准 notify.py 接口。"""
    sys.path.insert(0, str(Path(module_path).resolve().parent))
    from notify import send
    send(title, body)


def summary_body(summary):
    records = summary['results']
    totals = summary['taskStatistics']

    def describe(values):
        return (f'共 {values["total"]} 项，成功 {values["success"]}，已完成 {values["already"]}，'
                f'跳过 {values["skipped"]}，失败 {values["failure"]}')

    lines = [
        f"模式 {summary['mode']}，最终状态 {summary['status']}，账号总数 {summary['accounts']}，"
        f"成功 {summary['succeeded']}，失败 {summary['failed']}，受限跳过 {summary.get('blockedAccounts', 0)}，"
        f"配置错误 {summary['configurationErrors']}",
        f'子任务总计：{describe(totals)}',
    ]
    lines.extend(f'账号 {row["account"]}：{describe(row)}，耗时 {row["seconds"]} 秒' for row in records)
    if 'seconds' in summary:
        lines.append(f'业务耗时 {summary["seconds"]} 秒，完成时间 {summary["finishedAt"]}')
    return '\n'.join(lines)


def notify(summary, dry, *, _ql_footer=""):
    value = os.environ.get('QINGLONG_NOTIFY', 'auto').strip().lower() or 'auto'
    if value in FALSE:
        return '已关闭'
    if value not in TRUE | {'auto'}:
        log('⚠️ 通知开关无效，不影响业务退出码')
        return '配置无效'
    selected = value in TRUE
    if value == 'auto' and 'QINGLONG_NOTIFY_SCRIPTS' in os.environ:
        patterns = re.split(r'[,;\s]+', os.environ['QINGLONG_NOTIFY_SCRIPTS'].strip())
        names = [CATALOG, '9973f7e502796463', 'ae1f0152f66bcc03',
                 'a239bc381f7989b5', '6fe18a28ecf03c21',
                 LEGACY_CATALOG, 'ty_netdisk_checkin.py', 'scripts/ty_netdisk_checkin.py',
                 'task_ae1f0152.py', 'scripts/task_ae1f0152.py', Path(__file__).name,
                 'scripts/' + Path(__file__).name, '189.py', 'scripts/189.py',
                 'task_9973f7e5.py', 'scripts/task_9973f7e5.py']
        # 允许匹配安装后的 scripts 相对路径。
        parts = Path(__file__).parts
        if 'scripts' in parts:
            names.append('/'.join(parts[parts.index('scripts') + 1:]))
        selected = any(p and fnmatch.fnmatch(n, p) for p in patterns for n in names)
    if not selected:
        return '未选中推送'
    if dry:
        log('通知预演：已生成脱敏摘要；断网模式不调用通知传输')
        return '断网模拟'
    body = (summary_body(summary) + ("\n" + _ql_footer if _ql_footer else ""))
    dirs = [Path(p) for p in [os.environ.get('QINGLONG_NOTIFY_DIR', ''),
                             str(Path(__file__).resolve().parent),
                             '/ql/data/scripts', '/ql/scripts'] if p]
    # 子进程隔离通知输出和超时；只传递固定标题与脱敏计数。
    python_code = ('import runpy,sys; '
                   'runpy.run_path(sys.argv[1])["send_python_notification"](*sys.argv[2:])')
    def python_command(path):
        return [sys.executable, '-c', python_code, str(Path(__file__).resolve()),
                str(Path(path).resolve()), TITLE, body]
    commands = []
    try:
        spec = importlib.util.find_spec('notify')
        if spec and spec.origin:
            commands.append(python_command(spec.origin))
    except Exception:
        pass
    for directory in dirs:
        if (directory / 'notify.py').is_file():
            commands.append(python_command(directory / 'notify.py'))
        if (directory / 'sendNotify.js').is_file():
            commands.append(['node', '-e', 'Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>process.exit(1))',
                             str(directory / 'sendNotify.js'), TITLE, body])
    account_names = {'189_ACCOUNTS', 'TY189_ACCOUNTS', 'CLOUD189_ACCOUNTS', 'TY_ACCOUNTS',
                     'TY_USERNAME', 'TY_PASSWORD'}
    notify_env = {key: value for key, value in os.environ.items() if key not in account_names}
    for command in commands:
        try:
            result = subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    timeout=30, check=False, env=notify_env)
            if result.returncode == 0:
                return '已发送'
        except Exception:
            pass
    log('⚠️ 通知模块不可用或发送失败，保留业务退出码')
    return '不可用或发送失败'


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise TaskError('命令行参数无效，请配套使用 --username 和 --password')


def boolean_tasks(legacy=False):
    if legacy:
        return (True, switch('TY_DRAW_SIGNIN', False), switch('TY_DRAW_PHOTOS', False))
    tasks = {value.strip() for value in os.environ.get('TY189_TASKS', 'sign,draw,photos').split(',')}
    if not tasks or not tasks <= {'sign', 'draw', 'photos'}:
        raise TaskError('TY189_TASKS 仅接受 sign,draw,photos 的非空逗号分隔子集')
    return ('sign' in tasks, switch('189_DRAW_SIGNIN', True) and 'draw' in tasks,
            switch('189_DRAW_PHOTOS', True) and 'photos' in tasks)


def account_lines(value, variable):
    rows = []
    for line in value.splitlines():
        if line.strip():
            user, sep, password = line.partition('|')
            rows.append((user, password) if sep and user.strip() and password else None)
    if not rows:
        raise TaskError(f'缺少 {variable}：每个非空行填写 账号|密码')
    return rows


def parse_duration(name, default, minimum, maximum):
    value = os.environ.get(name, str(default)).strip()
    if not re.fullmatch('[0-9]{1,5}', value) or not minimum <= int(value) <= maximum:
        raise TaskError(f'{name} 必须为 {minimum} 至 {maximum} 的整数秒')
    return int(value)


def build_jobs(args):
    grouped = []
    canonical = setting('189_ACCOUNTS', None)
    legacy = os.environ.get('TY_ACCOUNTS')
    cli_account = args.username is not None or args.password is not None
    if cli_account:
        if args.profile == 'ty' or not args.username or not args.password:
            raise TaskError('命令行账号密码必须同时非空，且用于 189 模式')
        grouped.append(([(args.username, args.password)], boolean_tasks(), False))
    elif args.profile != 'ty' and (canonical is not None or args.profile == '189'):
        grouped.append((account_lines(canonical or '', '189_ACCOUNTS'), boolean_tasks(), False))
    if not cli_account and args.profile != '189' and (legacy is not None or args.profile == 'ty'):
        grouped.append((account_lines(legacy or '', 'TY_ACCOUNTS'), boolean_tasks(True), True))
    elif not cli_account and args.profile != '189' and ('TY_USERNAME' in os.environ or 'TY_PASSWORD' in os.environ):
        log('旧单账号变量已停用，请按行迁移到 TY_ACCOUNTS')
    if not grouped:
        raise TaskError('缺少 189_ACCOUNTS 或 TY_ACCOUNTS：每个非空行填写 账号|密码')
    if args.profile != 'all':
        other_rows = (legacy if args.profile == '189' else canonical) or ''
        other_names = {line.partition('|')[0] for line in other_rows.splitlines() if '|' in line}
        if other_names.intersection(credential[0] for credential in grouped[0][0] if credential is not None):
            raise TaskError('保留两个定时作业时，两个账号组必须不同；重复账号请改用同一份作业')

    jobs, by_user = [], {}
    for rows, tasks, legacy_mode in grouped:
        for credential in rows:
            if credential is None or credential[0] not in by_user:
                job = {'credential': credential, 'tasks': tasks, 'legacy': legacy_mode, 'conflict': False}
                jobs.append(job)
                if credential is not None:
                    by_user[credential[0]] = job
                continue
            job = by_user[credential[0]]
            job['legacy'] = job['legacy'] or legacy_mode
            if job['credential'] != credential:
                job.update(credential=None, conflict=True)
            else:
                sign, sign_draw, photos_draw = job['tasks']
                job['tasks'] = (sign or tasks[0], sign_draw and tasks[1], photos_draw and tasks[2])
            log('重复账号配置已合并；抽奖仅保留两份配置均启用的项目')
    return jobs


def run_account(number, job, dry, blocked):
    began = time.monotonic()
    counts = dict(success=0, already=0, skipped=0, failure=0)
    client, halted = None, False
    rate_limited = False
    sign_verified = False
    credential = job['credential']
    labels = ('登录', '每日签到', '签到抽奖', '相册签到抽奖')
    for stage, (label, enabled) in enumerate(zip(labels, (True, *job['tasks'])), 1):
        step_start = time.monotonic()
        log(f'账号 {number} / 阶段 {stage}/4：{label}')
        try:
            if credential is None:
                if stage == 1:
                    raise TaskError('同账号提供了不同密码，请保留一组配置' if job['conflict']
                                    else '账号行格式错误，应为 账号|密码')
                status, detail = 'skipped', '账号配置错误，跳过后续任务'
            elif blocked or halted:
                status, detail = 'skipped', '当前账号或本轮遇到授权限制，已停止'
            elif not enabled:
                status, detail = 'skipped', '已通过任务开关关闭'
            elif dry:
                status, detail = 'skipped', 'DRY_RUN_OK：仅检查配置，不请求网络、不变更账号'
            elif stage > 2 and job['tasks'][0] and not sign_verified:
                status, detail = 'skipped', '签到状态未确认，停止后续抽奖'
            elif stage == 1:
                client = Client(*credential)
                status, detail = client.login()
            elif stage == 2:
                status, detail = client.sign()
                sign_verified = status in {'success', 'already'}
            else:
                status, detail = client.draw('TASK_SIGNIN' if stage == 3 else 'TASK_SIGNIN_PHOTOS')
        except TaskError as exc:
            status, detail = 'failure', str(exc)
            halted = stage == 1 or isinstance(exc, AccountAccessError)
            rate_limited = isinstance(exc, RateLimited)
        except Exception:
            status, detail = 'failure', '任务异常，未输出可能含凭据的错误详情'
            halted = stage == 1
        counts[status] += 1
        icon = {'success': '✅', 'already': '☑️', 'skipped': '⏭️', 'failure': '❌'}[status]
        log(f'账号 {number} / 阶段 {stage}/4：{icon} {detail}；耗时 {time.monotonic()-step_start:.2f} 秒')
    if client:
        try:
            client.close()
        except Exception:
            log('⚠️ 会话关闭异常，保留已核验的业务结果')
    return {'account': number, 'total': 4, **counts, 'blocked': blocked,
            'seconds': round(time.monotonic()-began, 2)}, rate_limited


def send_account_result(connection, number, job):
    with connection:
        connection.send(run_account(number, job, False, False))


def run_timed_account(number, job, seconds):
    # 子进程时限覆盖 DNS、连接和响应读取；超时不重复提交任何业务操作。
    began = time.monotonic()
    context = mp.get_context('spawn')
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=send_account_result, args=(sender, number, job))
    with receiver, sender:
        process.start()
        sender.close()
        try:
            if receiver.poll(seconds):
                try:
                    return receiver.recv()
                except EOFError:
                    log('账号进程提前结束，未取得可验证回执')
            else:
                log('账号总时限已到，未确认的操作不会重试')
        finally:
            process.join(max(0, seconds - (time.monotonic() - began)))
            if process.is_alive():
                process.terminate()
                process.join(1)
            if process.is_alive():
                process.kill()
                process.join()
            process.close()
    record = dict(account=number, total=4, success=0, already=0, skipped=3,
                  failure=1, seconds=round(time.monotonic()-began, 2))
    return record, False


def main():
    started = time.monotonic()
    log(f'========== {TITLE} ==========')
    log(f'🚀 开始时间：{dt.datetime.now().isoformat(timespec="seconds")}')
    dry = True
    records, config_errors = [], 0
    jobs = []
    try:
        canonical_dry = switch('189_DRY_RUN', False)
        legacy_dry = switch('TY_DRY_RUN', False)
        dry = canonical_dry or legacy_dry
        parser = Parser(description=__doc__)
        parser.add_argument('--username')
        parser.add_argument('--password')
        parser.add_argument('--profile', choices=('all', '189', 'ty'), default='all')
        args = parser.parse_args()
        jobs = build_jobs(args)
        uses_legacy = any(job['legacy'] for job in jobs)
        if uses_legacy:
            timeout = parse_duration('TY_ACCOUNT_TIMEOUT', 60, 10, 600)
            max_delay = parse_duration('MAX_RANDOM_DELAY', 3600, 0, 86400)
            random_delay = switch('RANDOM_SIGNIN', True)
    except TaskError as exc:
        config_errors += 1
        log(f'❌ 配置错误：{exc}')
    log(f'运行模式：{"断网预演" if dry else "正式执行"}；账号数量：{len(jobs)}')
    blocked = False
    if not config_errors:
        if uses_legacy and not dry and random_delay and max_delay and any(
            job['legacy'] and job['credential'] for job in jobs
        ):
            delay = random.randint(0, max_delay)
            log(f'按迁移任务设置等待 {delay} 秒')
            time.sleep(delay)
        seen_legacy = False
        _ql_human_log.account_plan(jobs)
        for number, job in enumerate(jobs, 1):
            log(f'账号 {number}/{len(jobs)} 开始')
            if job['legacy'] and job['credential'] and not blocked and not dry:
                if seen_legacy:
                    time.sleep(random.randint(10, 30))
                record, limited = run_timed_account(number, job, timeout)
                seen_legacy = True
            else:
                record, limited = run_account(number, job, dry, blocked)
            blocked = blocked or limited
            records.append(record)
            log(f'账号 {number} 统计：总任务 4，成功 {record["success"]}，已完成 {record["already"]}，'
                f'跳过 {record["skipped"]}，失败 {record["failure"]}，耗时 {record["seconds"]} 秒')
    failed = sum(r['failure'] > 0 for r in records)
    blocked_accounts = sum(r.get('blocked', False) and not r['failure'] for r in records)
    ok = len(records) - failed - blocked_accounts
    exit_code = 1 if failed or config_errors or blocked else 0
    status = ('configuration-error' if config_errors else 'partial-failure' if failed and ok
              else 'failure' if failed or blocked else 'dry-run' if dry else 'success')
    summary = {'applicationKey': '189', 'mode': 'dry-run' if dry else 'live', 'status': status,
               'accounts': len(jobs), 'succeeded': ok, 'failed': failed, 'blockedAccounts': blocked_accounts,
               'configurationErrors': config_errors, 'results': records, 'exitCode': exit_code}
    task_keys = ('total', 'success', 'already', 'skipped', 'failure')
    summary['taskStatistics'] = {key: sum(record[key] for record in records) for key in task_keys}
    summary['seconds'] = round(time.monotonic()-started, 2)
    summary['finishedAt'] = dt.datetime.now().isoformat(timespec='seconds')
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    try:
        summary['notification'] = notify(summary, dry, _ql_footer=_ql_run_footer)
    except Exception:
        log('⚠️ 通知执行异常，保留业务退出码')
        summary['notification'] = '发送失败'
    summary['seconds'] = round(time.monotonic()-started, 2)
    summary['finishedAt'] = dt.datetime.now().isoformat(timespec='seconds')
    log('----------------------------------------')
    for line in summary_body(summary).splitlines():
        log(line)
    log(f'总耗时：{summary["seconds"]} 秒；完成时间：{summary["finishedAt"]}')
    log(f'通知状态：{summary["notification"]}；最终状态：{status}；退出码：{exit_code}')
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
