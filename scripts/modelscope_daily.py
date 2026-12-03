#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: ModelScope 魔搭每日签到
# cron: 0 9 * * *
# 原 Cookie 入口：北京时间 06:00，使用 --profile cookie；原维护入口使用 --profile canonical。
# qinglong-notification-tasks: 凭据检查,签到前账单回读,登录签到,签到到账核验,查询魔粒余额,查询今日用量
# SPDX-License-Identifier: MIT
# Based on L0NE-6/ModelScope-Daily, modelscope_daily.py (MIT).
# 改编自 yierlingyi/astrbot_plugin_modelscope_daily main.py v1.1.1
# 原始提交：002d8ed697dfd934c71c99216e7c3ce653cc02a7，许可：MIT。
# 原始签到原理参考：https://github.com/L0NE-6/ModelScope-Daily
# 上游提供的 main.py 没有额外版权声明；保留其归属及 MIT 许可如下。
# MIT License: Permission is hereby granted, free of charge, to any person obtaining
# a copy of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights to use,
# copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the
# Software, and to permit persons to whom the Software is furnished to do so, subject
# to the following conditions: The above copyright notice and this permission notice
# shall be included in all copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED,
# INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A
# PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT
# HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
# OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE
# SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""ModelScope 国内站和国际站每日签到。

每行一个账号：MODELSCOPE_ACCOUNTS = cn:备注|m_session_id 或 intl:备注|m_session_id。
旧变量 MODELSCOPE_CN_TOKENS / MODELSCOPE_INTL_TOKENS = 备注|m_session_id。
备注可留空（cn:|会话值）；只在第一个 | 处分割，其余字符属于会话值。国内站与国际站凭据分别配置。
单账号旧变量 MODELSCOPE_CN_TOKEN / MODELSCOPE_INTL_TOKEN 仍可用，且仅在对应多账号变量为空时使用。
登录对应站点后，在浏览器开发者工具的 Cookie 中取得 m_session_id；不要在日志中粘贴该值。
MODELSCOPE_COOKIES 每行一个国内账号。登录 https://www.modelscope.cn，在 F12 的网络面板
打开已登录请求，复制 Cookie 请求头。接受完整 Cookie、Cookie: 前缀、m_session_id=值或裸会话值。
MODELSCOPE_COOKIE 为旧式单账号兼容项，仅在 MODELSCOPE_COOKIES 为空时读取。
两组独立配置、依次执行。Cookie 组只向 www.modelscope.cn 发送本组的完整请求头，
允许任一签到规则的当日到账记录，登录后最多核验三次。MODELSCOPE_TIMEOUT 默认 30 秒，范围 5 至 120，仅用于 Cookie 组。
国内站若同账号当天的两类奖励均已确认到账，使用配置备注标识账号并继续查询余额和用量。
--query 沿用规范组的旧查询流程，调用可能触发签到的登录信息接口；只允许用于规范组。
--read-only 只查询账单、余额和用量，跳过登录接口，适合复查。它和 --query 互斥。
--only N 只运行第 N 个账号；--no-notify 或 MODELSCOPE_NO_NOTIFY=1 关闭推送。
MODELSCOPE_PROXY 配置 HTTP(S) 代理；MODELSCOPE_VERIFY_DELAY 默认为 2 秒。
MODELSCOPE_DRY_RUN=1 只检查配置并展示预演结果，完全不访问网络。
默认运行已配置的两组。要维持各自原调度，在同一个已订阅脚本上绑定两个青龙任务：
每天 09:00 使用 --profile canonical，每天 06:00 使用 --profile cookie，青龙时区设为 Asia/Shanghai。
也可在青龙手动运行，使用 --profile canonical、--profile cookie 或默认的 --profile all。
两组选择同一国内站会话时，只执行规范组一次。不同地区独立运行，两组凭据不混用。
账号只按换行分隔。规范变量非空时优先于四个旧站点变量；不影响 Cookie 组。
Cookie 不是个人中心的 API Token：登录对应站点，按 F12 打开开发者工具，
在应用/存储 → Cookie 中复制该站点的 m_session_id 值，只填值，不填 Cookie 头。
QINGLONG_NOTIFY=auto 使用通知清单；迁移后的 Cookie 组单独运行时沿用原入口默认推送。
包含规范账号的运行默认需显式选择；设为 1 强制启用、0 全局关闭。
QINGLONG_NOTIFY_SCRIPTS 用逗号、分号或空白分隔脚本路径、文件名/通配符或目录编号；
空值禁用全部，* 选择全部。QINGLONG_NOTIFY_DIR 可指定青龙通知模块所在目录。
优先使用 QLAPI.systemNotify；不可用时依次发现 notify.py、sendNotify.js。保留 PLUSPLUS_TOKEN、BARK_URL、
WECOM_WEBHOOK/QYWX_TOKEN、DINGTALK_WEBHOOK 兼容渠道。所有通知服从上述开关。
预演仅生成脱敏通知预览，不调用通知模块或外部推送服务；通知失败不改业务退出码。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import asyncio
import builtins
import contextlib
import datetime as dt
import fnmatch
import http.client
import inspect
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid
from urllib import error, parse, request


_QL_LOG_TITLE = 'ModelScope 魔搭每日签到'
_QL_LOG_MODE_VARS = ('MODELSCOPE_DRY_RUN',)
_QL_LOG_SCHEMA = (('subtasks',), ('accounts',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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

REGIONS = {
    "cn": {"label": "国内版", "site": "https://modelscope.cn", "many": "MODELSCOPE_CN_TOKENS", "one": "MODELSCOPE_CN_TOKEN"},
    "intl": {"label": "国际版", "site": "https://www.modelscope.ai", "many": "MODELSCOPE_INTL_TOKENS", "one": "MODELSCOPE_INTL_TOKEN"},
}
LOGIN_INFO_PATH = "/api/v1/users/login/info"
BALANCE_PATH = "/openapi/v1/magicubes/balance"
TRANSACTIONS_PATH = "/openapi/v1/magicubes/transactions?page=1&page_size=50"
RATE_LIMIT_PATH = "/api/v1/inference/rate-limit"
DAILY_RULES = ("daily_active", "aliyun_bindlogin")
CATALOG_ID = "2d3c603c8a58ed00"
COOKIE_CATALOG_ID = "7b0e6bc8644c6dfe"
TITLE = "ModelScope 魔搭每日签到"
COOKIE_SITE = "https://www.modelscope.cn"
COOKIE_REFERER = COOKIE_SITE + "/models?filter=inference_type&page=1&tabKey=task"
COOKIE_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/155.0.0.0 Safari/537.36 Edg/155.0.0.0"
)
RULE_LABELS = {"daily_active": "每日活跃", "aliyun_bindlogin": "阿里云绑定登录"}
TRUE = ("1", "true", "yes", "on")
FALSE = ("0", "false", "no", "off")
TASKS = ("凭据检查", "签到前账单回读", "登录签到", "签到到账核验", "查询魔粒余额", "查询今日用量")
CHECK, BEFORE, LOGIN, VERIFY, BALANCE, USAGE = TASKS
OUTCOMES = ("success", "already_complete", "skipped", "failed")
OUTCOME_LABELS = ("成功", "已完成", "跳过", "失败")
OUTCOME_ICONS = dict(zip(OUTCOMES, ("✅", "☑️", "⏭️", "❌")))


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


class ModelScopeError(Exception):
    pass


class ModelScopeAuthError(ModelScopeError):
    """HTTP 401：令牌失效或站点不匹配。"""


class ModelScopeRiskControlError(ModelScopeError):
    """HTTP 403：风控拒绝，不等同于登录失效。"""


def dry_run():
    return os.getenv("MODELSCOPE_DRY_RUN", "").strip().lower() in TRUE


def configured_secrets(jobs):
    values = [os.getenv(key, "") for key in (
        "MODELSCOPE_PROXY", "PLUSPLUS_TOKEN", "BARK_URL", "WECOM_WEBHOOK",
        "QYWX_TOKEN", "DINGTALK_WEBHOOK")]
    for _, account in jobs:
        values.extend((account["token"], account["cookie"]))
        if account["profile"] == "cookie":
            for field in account["cookie"].split(";"):
                values.append(field.partition("=")[2].strip().strip('"'))
    return tuple(sorted(set(value for value in values if value), key=len, reverse=True))


def stamp():
    return dt.datetime.now(BEIJING_TZ).strftime("%H:%M:%S")


def log(text):
    _ql_log_print("[%s] %s" % (stamp(), text), flush=True)


def elapsed(start):
    return "%.2f秒" % (time.monotonic() - start)


def clean_public(value, secrets=(), limit=160):
    text = re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", " ", str(value)).strip()
    for secret in secrets:
        if secret:
            text = text.replace(secret, "[已隐藏]")
    text = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", text)
    return text[:limit] if limit else text


def first_text(record, keys):
    if not isinstance(record, dict):
        return ""
    for key in keys:
        value = record.get(key)
        if type(value) in (str, int) and str(value).strip():
            return str(value)
    return ""


def env_lines(name):
    return [line.strip(" \t\r") for line in os.getenv(name, "").split("\n") if line.strip(" \t\r")]


def account_entry(remark, token, problem=""):
    token = token.strip(" \t")
    if not problem:
        if not token:
            problem = "会话值为空"
        elif ";" in token or not re.fullmatch(r"[ -~]+", token):
            problem = "会话值含分号或无效请求头字符，请只填写 m_session_id 的值"
    return {"profile": "canonical", "remark": remark.strip(), "token": token,
            "cookie": "m_session_id=" + token if token else "", "error": problem}


def parse_accounts(many_env, one_env):
    accounts = []
    for line in env_lines(many_env):
        remark, token = line.split("|", 1) if "|" in line else ("", line)
        accounts.append(account_entry(remark, token))
    if not accounts and os.getenv(one_env, "").strip():
        accounts.append(account_entry("", os.environ[one_env].strip(" \t")))
    return accounts


def canonical_jobs():
    rows = env_lines("MODELSCOPE_ACCOUNTS")
    if rows:
        jobs = []
        for line in rows:
            left, token = line.split("|", 1) if "|" in line else ("", "")
            region, remark = left.split(":", 1) if ":" in left else ("", "")
            region = region.strip().lower()
            bad = "站点应为 cn 或 intl" if region not in REGIONS else ""
            jobs.append((region, account_entry(remark, token, bad)))
        return jobs
    jobs = []
    for region, cfg in REGIONS.items():
        for account in parse_accounts(cfg["many"], cfg["one"]):
            jobs.append((region, account))
    return jobs


def cookie_jobs():
    rows = env_lines("MODELSCOPE_COOKIES") or env_lines("MODELSCOPE_COOKIE")
    jobs = []
    for raw in dict.fromkeys(rows):
        cookie = raw[7:].lstrip(" \t") if raw.lower().startswith("cookie:") else raw
        if "=" not in cookie and ";" not in cookie:
            sessions = [cookie]
            cookie = "m_session_id=" + cookie
        else:
            sessions = re.findall(r"(?:^|;)\s*m_session_id\s*=\s*([^;]*)", cookie)
        token = sessions[0].strip().strip('"').strip() if len(sessions) == 1 else ""
        problem = ""
        if not token or not re.fullmatch(r"[ -~]+", cookie):
            problem = "Cookie 格式无效，需要唯一且非空的 m_session_id 和有效请求头字符"
        jobs.append(("cn", {"profile": "cookie", "remark": "", "token": token,
                            "cookie": cookie, "error": problem}))
    return jobs


def unique_jobs(jobs, timeout_error):
    """Retain the first usable profile for each site and exact session value."""
    seen = set()
    candidates = []
    duplicates = []
    for index, region, account in jobs:
        valid = not account["error"] and not (account["profile"] == "cookie" and timeout_error)
        token = account["token"]
        if len(token) >= 2 and token[0] == token[-1] == '"':
            token = token[1:-1]
        key = (region, token)
        if valid and token and key in seen:
            duplicates.append(index)
            continue
        if valid and token:
            seen.add(key)
        candidates.append((index, region, account))
    return candidates, duplicates


def envelope_data(payload):
    if not isinstance(payload, dict):
        return {}
    value = payload.get("Data")
    if not isinstance(value, dict):
        value = payload.get("data")
    return value if isinstance(value, dict) else {}


def envelope_ok(payload, strict=False):
    if not isinstance(payload, dict):
        return False
    if strict and (any(payload.get(key) is False for key in ("Success", "success"))
                   or any(key in payload and str(payload[key]) != "200" for key in ("Code", "code"))):
        return False
    for key in ("Success", "success"):
        if isinstance(payload.get(key), bool):
            return payload[key]
    code = payload.get("Code", payload.get("code"))
    return str(code) == "200" if code is not None else False


BEIJING_TZ = dt.timezone(dt.timedelta(hours=8))


def today_cn():
    return dt.datetime.now(BEIJING_TZ).date().isoformat()


def daily_records_for_day(records, day):
    return [row for row in records if isinstance(row, dict)
            and str(row.get("type") or "").upper() == "EARN"
            and str(row.get("gmt_created") or "")[:10] == day
            and str(row.get("rule_key") or "").lower() in DAILY_RULES] if isinstance(records, list) else []


def cookie_record_date(record):
    for key in ("gmt_created", "gmt_create", "created_at", "create_time"):
        value = record.get(key)
        if value is not None and str(value).strip():
            break
    else:
        return ""
    if type(value) in (int, float):
        try:
            return dt.datetime.fromtimestamp(value, BEIJING_TZ).date().isoformat()
        except (OverflowError, OSError, ValueError):
            return ""
    text = str(value).strip()
    try:
        moment = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return text[:10]
    if moment.tzinfo is not None:
        moment = moment.astimezone(BEIJING_TZ)
    return moment.date().isoformat()


def cookie_daily_records(records, day):
    return [row for row in records if isinstance(row, dict)
            and str(row.get("type") or "").upper() == "EARN"
            and str(row.get("rule_key") or "").lower() in DAILY_RULES
            and cookie_record_date(row) == day]


def display_amount(amount, *, round_fraction=False):
    if amount.is_integer():
        return str(int(amount))
    return str(round(amount, 2) if round_fraction else amount)


def ledger_credit(rows, cookie):
    amounts = []
    for row in rows:
        raw = row.get("total_amount")
        try:
            if type(raw) is bool:
                raise ValueError()
            amount = float(str(raw).replace(",", "")) if cookie else float(raw)
            if not math.isfinite(amount) or amount <= 0:
                raise ValueError()
        except (ValueError, TypeError, OverflowError):
            raise ModelScopeError("魔粒账单金额格式异常，无法确认到账") from None
        amounts.append(amount)
    total = sum(amounts, 0.0)
    if not math.isfinite(total):
        raise ModelScopeError("魔粒账单金额格式异常，无法确认到账")
    return total


def safe_numeric(value):
    text = str(value).strip()
    if not re.fullmatch(r"[+-]?(?:(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", text):
        return None
    number = float(text.replace(",", ""))
    return text if math.isfinite(number) else None


def reward_ledger_complete(records, day):
    """Require a positive posting for each known daily reward before skipping login."""
    posted_rules = set()
    total = 0.0
    for record in records:
        rule = str(record.get("rule_key") or "").lower()
        if rule not in DAILY_RULES or str(record.get("type") or "").upper() != "EARN":
            return False
        raw_date = record.get("gmt_created")
        raw_amount = record.get("total_amount")
        if (not isinstance(raw_date, str) or isinstance(raw_amount, bool)
                or not re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?)?", raw_date)):
            return False
        try:
            stamp = dt.datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
            if stamp.tzinfo is not None:
                stamp = stamp.astimezone(BEIJING_TZ)
            amount = float(raw_amount)
        except (TypeError, ValueError, OverflowError):
            return False
        if stamp.date().isoformat() != day or not math.isfinite(amount) or amount <= 0:
            return False
        posted_rules.add(rule)
        total += amount
    return posted_rules == set(DAILY_RULES) and math.isfinite(total)


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 不把 Cookie 或推送凭据转发给重定向目的地。
        raise ModelScopeError("拒绝 HTTP 重定向")


def json_http(url, *, headers=None, body=None, proxy=None, timeout=15, exact_status=None):
    if dry_run():
        raise ModelScopeError("无网络预演禁止 HTTP 请求")
    if parse.urlsplit(url).scheme.lower() != "https":
        raise ModelScopeError("请求必须使用 HTTPS")
    handlers = [request.ProxyHandler({"http": proxy, "https": proxy})] if proxy else [request.ProxyHandler()]
    opener = request.build_opener(*handlers, NoRedirect())
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = request.Request(url, data=data, headers=headers or {}, method="POST" if data is not None else "GET")
    try:
        with opener.open(req, timeout=timeout) as response:
            if not 200 <= response.status < 300 or (exact_status is not None and response.status != exact_status):
                raise ModelScopeError("HTTP %s" % response.status)
            raw = response.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise ModelScopeError("响应超过大小限制")
            return json.loads(raw.decode("utf-8"))
    except error.HTTPError as exc:
        exc.close()
        if exc.code == 401:
            raise ModelScopeAuthError("令牌失效或站点不匹配（HTTP 401）") from None
        if exc.code == 403:
            raise ModelScopeRiskControlError("被魔搭风控拒绝（HTTP 403），并非登录失效") from None
        raise ModelScopeError("HTTP %s" % exc.code) from None
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise ModelScopeError("响应 JSON 格式异常") from None
    except (error.URLError, OSError, ValueError, http.client.HTTPException):
        raise ModelScopeError("网络连接失败或超时") from None


class ModelScopeClient:
    def __init__(self, region, account, secrets=(), timeout=30):
        self.region = region
        self.cookie_mode = account["profile"] == "cookie"
        self.cookie = account["cookie"]
        self.site = COOKIE_SITE if self.cookie_mode else REGIONS[region]["site"]
        self.timeout = timeout if self.cookie_mode else 30
        self.secrets = secrets
        self.day = today_cn()

    def get(self, path, label):
        headers = {"Cookie": self.cookie, "Accept": "application/json"}
        proxy = os.getenv("MODELSCOPE_PROXY", "").strip() or None
        if self.cookie_mode:
            proxy = None
            headers.update({
                "Accept": "application/json, text/plain, */*", "Referer": COOKIE_REFERER,
                "User-Agent": COOKIE_USER_AGENT, "x-modelscope-accept-language": "zh_CN",
                "X-Modelscope-Trace-Id": str(uuid.uuid4()),
            })
        try:
            return json_http(self.site + path, headers=headers, proxy=proxy, timeout=self.timeout,
                             exact_status=200 if self.cookie_mode else None)
        except ModelScopeError as exc:
            if isinstance(exc, ModelScopeAuthError):
                raise ModelScopeAuthError("%s失败：%s" % (label, exc)) from None
            if isinstance(exc, ModelScopeRiskControlError):
                raise ModelScopeRiskControlError("%s失败：%s" % (label, exc)) from None
            raise ModelScopeError("%s失败：%s" % (label, exc)) from None

    def login_info(self):
        payload = self.get(LOGIN_INFO_PATH, "每日签到")
        if not envelope_ok(payload, strict=self.cookie_mode):
            raise ModelScopeError("每日签到业务结果未成功")
        return payload

    def balance(self):
        payload = self.get(BALANCE_PATH, "魔粒余额查询")
        if not envelope_ok(payload, strict=self.cookie_mode):
            raise ModelScopeError("魔粒余额查询上游返回失败")
        data = envelope_data(payload)
        if not data:
            raise ModelScopeError("魔粒余额响应缺少 data")
        available = safe_numeric(data.get("available_balance"))
        if available is None:
            raise ModelScopeError("魔粒余额响应缺少有效可用余额")
        return {"available": available, "total": safe_numeric(data.get("total_balance"))}

    def used_today(self):
        payload = self.get(RATE_LIMIT_PATH, "今日用量查询")
        if not envelope_ok(payload):
            raise ModelScopeError("今日用量查询业务结果未成功")
        data = envelope_data(payload)
        usage = safe_numeric(data.get("currentUsagePerDay"))
        if usage is None:
            raise ModelScopeError("今日用量响应缺少有效用量")
        return usage

    def transactions(self):
        payload = self.get(TRANSACTIONS_PATH, "魔粒账单查询")
        if not envelope_ok(payload, strict=self.cookie_mode):
            raise ModelScopeError("魔粒账单查询业务结果未成功")
        data = envelope_data(payload)
        records = data.get("records")
        if self.cookie_mode and records is None:
            records = data.get("Records")
        if not isinstance(records, list):
            raise ModelScopeError("魔粒账单响应缺少记录列表")
        return records

    def daily_earn(self):
        records = self.transactions()
        if self.cookie_mode:
            return cookie_daily_records(records, self.day)
        return daily_records_for_day(records, self.day)

    def run(self, task, *, query=False, read_only=False):
        before = None
        if self.region == "cn":
            before = task.step(BEFORE, self.daily_earn, optional=not read_only,
                               describe=lambda rows: f"找到 {len(rows)} 条当日签到账单")
        else:
            task.record(BEFORE, "skipped", "国际站无账单回读")
        if read_only:
            self.read_only(task, before)
            return

        previous = before or []
        complete = (self.region == "cn" and not self.cookie_mode and not query
                    and reward_ledger_complete(previous, self.day))
        if complete:
            task.record(LOGIN, "skipped", "今日两类奖励均已到账，未调用登录接口")
        else:
            payload = task.step(LOGIN, self.login_info, describe=lambda _: "登录接口业务成功")
            self.log_identity(task, envelope_data(payload))

        if self.region == "cn":
            if self.cookie_mode:
                self.verify_cookie(task, before)
            else:
                self.verify_canonical(task, previous, complete, query)
        else:
            task.record(VERIFY, "success", "登录态有效" if query else "每日签到已触发（国际站无账单回读）")
        self.show_balance(task, optional=True)
        if not self.cookie_mode:
            self.show_usage(task)

    def read_only(self, task, rows):
        task.record(LOGIN, "skipped", "只读模式未调用登录接口")
        if self.region == "cn":
            message = "今日尚未查到签到到账记录"
            if rows:
                credit = ledger_credit(rows, self.cookie_mode)
                amount = display_amount(credit, round_fraction=self.cookie_mode)
                message = f"今日账单合计 {amount} 魔粒{self.reward_titles(rows)}"
            task.record(VERIFY, "success", message)
        else:
            task.record(VERIFY, "skipped", "国际站无账单回读")
        self.show_balance(task, optional=self.region == "cn")
        if not self.cookie_mode:
            self.show_usage(task)

    def log_identity(self, task, data):
        keys = ("NickName", "Name", "nickname", "name", "userName", "username", "displayName",
                "display_name", "uid", "publicUid", "HavanaId")
        identity = first_text(data, keys)
        if (identity and not re.search(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", identity)
                and identity.strip() == clean_public(identity, self.secrets, limit=None)):
            log(f"账号{task.index} 官方账号身份：{identity}")

    def reward_titles(self, rows):
        if self.cookie_mode:
            titles = list(dict.fromkeys(RULE_LABELS[str(row["rule_key"]).lower()] for row in rows))
        else:
            titles = [clean_public(row.get("title") or row["rule_key"], self.secrets) for row in rows]
        return "（" + " + ".join(title for title in titles if title) + "）" if any(titles) else ""

    def verify_canonical(self, task, before, complete, query):
        started = task.begin(VERIFY)
        partial = bool(before) and not query and not complete
        reused = bool(before) and not partial
        if reused:
            rows, error_text = before, ""
        else:
            rows, error_text = self.read_after_login(task, attempts=2, delay=verify_delay(),
                                                     require_both=partial)
        if not rows:
            message = ("签到前账单不完整，签到后仍未确认今日两类奖励均已到账" if partial
                       else "登录已触达，但今日未查到到账记录")
            if error_text:
                message += "（账单查询失败：" + error_text + "）"
            elif not partial:
                message += "（账号可能不在活动范围）"
            task.record(VERIFY, "failed", message, started)
            return
        try:
            credit = ledger_credit(rows, self.cookie_mode)
        except ModelScopeError as exc:
            task.record(VERIFY, "failed", str(exc), started)
            raise
        outcome = "今日已领取" if reused else "签到后账单确认今日合计已到账" if partial else "签到到账"
        task.record(VERIFY, "already_complete" if reused else "success",
                    f"{outcome} {display_amount(credit)} 魔粒{self.reward_titles(rows)}", started)

    def verify_cookie(self, task, before):
        started = task.begin(VERIFY)
        rows, error_text = self.read_after_login(task, attempts=3, delay=3)
        try:
            if not rows:
                message = "未确认今日签到到账；请稍后重新运行复查"
                if error_text:
                    message += "（" + error_text + "）"
                raise ModelScopeError(message)
            credit = ledger_credit(rows, self.cookie_mode)
            previous = ledger_credit(before or [], self.cookie_mode)
        except ModelScopeError as exc:
            task.record(VERIFY, "failed", str(exc), started)
            raise
        amount = display_amount(credit, round_fraction=True)
        total = f"今日合计 +{amount} 魔粒"
        status = "success"
        if before is None:
            message = f"今日到账 +{amount} 魔粒"
        elif not before:
            message = f"本次到账 +{amount} 魔粒"
        elif credit > previous:
            gained = display_amount(credit - previous, round_fraction=True)
            message = f"本次到账 +{gained} 魔粒；{total}"
        else:
            status = "already_complete"
            message = f"今天已签到过，本次无新增到账；{total}"
        task.record(VERIFY, status, message + self.reward_titles(rows), started)

    def read_after_login(self, task, *, attempts, delay, require_both=False):
        error_text = ""
        for attempt in range(1, attempts + 1):
            tick = time.monotonic()
            try:
                rows = self.daily_earn()
            except ModelScopeError as exc:
                error_text = str(exc)
                task.progress(VERIFY, f"第 {attempt}/{attempts} 次回读失败；{error_text}；耗时{elapsed(tick)}")
                if self.cookie_mode and isinstance(exc, (ModelScopeAuthError, ModelScopeRiskControlError)):
                    break
            else:
                error_text = ""
                task.progress(VERIFY, f"第 {attempt}/{attempts} 次回读找到 {len(rows)} 条账单；耗时{elapsed(tick)}")
                if rows and (not require_both or reward_ledger_complete(rows, self.day)):
                    return rows, ""
            if attempt < attempts and delay:
                time.sleep(delay)
        return [], error_text

    def show_balance(self, task, *, optional):
        def describe(wallet):
            def show(value):
                amount = display_amount(float(value.replace(",", "")), round_fraction=True) if self.cookie_mode else value
                return clean_public(amount, self.secrets)

            available = show(wallet["available"])
            message = f"可用魔粒 {available}"
            if wallet["total"] is not None:
                message += "；总计 " + show(wallet["total"])
            return message

        task.step(BALANCE, self.balance, optional=optional, describe=describe)

    def show_usage(self, task):
        task.step(USAGE, self.used_today, optional=True,
                  describe=lambda count: "今日已用 " + clean_public(count, self.secrets) + " 次")


def verify_delay():
    try:
        return max(0, min(30, int(os.getenv("MODELSCOPE_VERIFY_DELAY", "2"))))
    except ValueError:
        return 2


def empty_counts():
    return dict.fromkeys(OUTCOMES, 0)


def describe_counts(counts):
    return "，".join(f"{label}{counts[key]}" for label, key in zip(OUTCOME_LABELS, OUTCOMES))


def legacy_statistics(counts):
    return {"total": sum(counts.values()), "success": counts["success"],
            "alreadyComplete": counts["already_complete"], "skipped": counts["skipped"],
            "failed": counts["failed"]}


class AccountRun:
    def __init__(self, index):
        self.index = index
        self.results = {}
        self.started = time.monotonic()

    def progress(self, name, detail):
        log(f"账号{self.index} [阶段{TASKS.index(name) + 1}/{len(TASKS)}] {name}：{detail}")

    def begin(self, name):
        self.progress(name, "开始")
        return time.monotonic()

    def record(self, name, status, detail, started=None):
        self.results[name] = (status, detail)
        duration = elapsed(started) if started is not None else "0.00秒"
        self.progress(name, f"{OUTCOME_ICONS[status]} {detail}；耗时{duration}")

    def step(self, name, action, *, optional=False, describe):
        started = self.begin(name)
        try:
            value = action()
        except ModelScopeError as exc:
            if name == BEFORE and isinstance(exc, (ModelScopeAuthError, ModelScopeRiskControlError)):
                optional = False
            status = "skipped" if optional else "failed"
            detail = f"非关键查询失败：{exc}" if optional else str(exc)
            self.record(name, status, detail, started)
            if not optional:
                raise
            return None
        self.record(name, "success", describe(value), started)
        return value

    def finish(self, pending):
        counts = empty_counts()
        for name in TASKS:
            if name not in self.results:
                self.record(name, "skipped", pending)
            counts[self.results[name][0]] += 1
        log(f"账号{self.index}统计：总任务{len(TASKS)}，{describe_counts(counts)}；耗时{elapsed(self.started)}")

    def public_result(self, dry):
        failed = any(status == "failed" for status, _ in self.results.values())
        state = "failed" if failed else "dry-run" if dry else "success"
        details = {name: {"status": self.results[name][0], "result": self.results[name][1]} for name in TASKS}
        stats = empty_counts()
        for item in details.values():
            stats[item["status"]] += 1
        relevant = (details[name]["result"] for name in TASKS
                    if details[name]["status"] != "skipped" or details[name]["result"].startswith("非关键查询失败"))
        message = "无网络预演通过，未验证真实业务" if state == "dry-run" else "；".join(relevant)
        return {"account": self.index, "status": state, "summary": message,
                "statistics": legacy_statistics(stats), "tasks": details,
                "elapsedSeconds": round(time.monotonic() - self.started, 2)}



def notification_selected(profiles):
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in FALSE or os.getenv("MODELSCOPE_NO_NOTIFY", "").strip() == "1":
        return False
    if switch in TRUE:
        return True
    selected = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selected is None:
        return profiles == {"cookie"}
    selectors = re.split(r"[,;\s]+", selected.strip())
    script = Path(__file__)
    choices = (CATALOG_ID, script.name, script.as_posix(), "output/candidate.py",
               "modelscope_daily.py", "scripts/modelscope_daily.py")
    if profiles == {"cookie"}:
        choices += (COOKIE_CATALOG_ID, "astrbot_plugin_modelscope.py", "scripts/astrbot_plugin_modelscope.py")
    return any(fnmatch.fnmatchcase(choice, pattern) for pattern in selectors if pattern for choice in choices)


def system_notify(body):
    api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    send = getattr(api, "systemNotify", None)
    if not callable(send):
        return None
    try:
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            result = send(TITLE, body)
            if inspect.isawaitable(result):
                async def wait_for_send():
                    return await asyncio.wait_for(result, timeout=30)

                result = asyncio.run(wait_for_send())
        return result is not False
    except Exception:
        return False


def qinglong_notify(body):
    if dry_run():
        return False
    panel_result = system_notify(body)
    if panel_result is not None:
        return panel_result
    # 在独立进程中限制通知耗时，模块输出全部隐藏，避免第三方模块泄漏凭据。
    worker = r"""
import importlib, importlib.util, json, sys
from pathlib import Path
payload = json.load(sys.stdin)
paths = payload["paths"]
try:
    module = importlib.import_module("notify")
    send = getattr(module, "send", None)
    if callable(send):
        result = send(payload["title"], payload["body"])
        if result is not False:
            sys.exit(0)
except Exception:
    pass
for filename in paths:
    try:
        if not Path(filename).is_file():
            continue
        sys.path.insert(0, str(Path(filename).parent))
        spec = importlib.util.spec_from_file_location("qinglong_task_notify", filename)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        send = getattr(module, "send", None)
        if callable(send) and send(payload["title"], payload["body"]) is not False:
            sys.exit(0)
    except Exception:
        continue
sys.exit(1)
"""
    dirs = []
    custom = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if custom:
        dirs.append(Path(custom))
    dirs.extend((Path("/ql/data/scripts"), Path("/ql/scripts")))
    payload = {"title": TITLE, "body": body, "paths": [str(d / "notify.py") for d in dirs]}
    try:
        result = subprocess.run([sys.executable, "-c", worker], input=json.dumps(payload),
                                text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                timeout=30, check=False)
        if result.returncode == 0:
            return True
    except Exception:
        pass
    node = shutil.which("node")
    if node:
        js_worker = ("const fs=require('fs');const p=JSON.parse(fs.readFileSync(0,'utf8'));"
                     "Promise.resolve().then(()=>require(process.argv[1]).sendNotify(p.title,p.body))"
                     ".then(r=>process.exit(r===false?1:0)).catch(()=>process.exit(1));")
        for directory in dirs:
            path = directory / "sendNotify.js"
            if not path.is_file():
                continue
            try:
                result = subprocess.run([node, "-e", js_worker, str(path.resolve())],
                                        input=json.dumps(payload), text=True,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        timeout=30, check=False)
                if result.returncode == 0:
                    return True
            except Exception:
                continue
    return False


def legacy_notify(body):
    if dry_run():
        return 0
    destinations = []
    if os.getenv("PLUSPLUS_TOKEN", "").strip():
        destinations.append(("https://www.pushplus.plus/send", {"token": os.environ["PLUSPLUS_TOKEN"], "title": TITLE, "content": body, "template": "txt"}))
    if os.getenv("BARK_URL", "").strip():
        destinations.append((os.environ["BARK_URL"].strip().rstrip("/") + "/" + parse.quote(TITLE, safe=""), {"body": body}))
    wecom = os.getenv("WECOM_WEBHOOK", "").strip() or os.getenv("QYWX_TOKEN", "").strip()
    if wecom:
        if "key=" not in wecom and "/send?" not in wecom:
            wecom = "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=" + wecom
        destinations.append((wecom, {"msgtype": "text", "text": {"content": TITLE + "\n" + body}}))
    if os.getenv("DINGTALK_WEBHOOK", "").strip():
        destinations.append((os.environ["DINGTALK_WEBHOOK"].strip(), {"msgtype": "text", "text": {"content": TITLE + "\n" + body}}))
    count = 0
    for url, payload in destinations:
        if not url.startswith("https://"):
            continue
        try:
            response = json_http(url, headers={"Content-Type": "application/json"}, body=payload, timeout=15)
            code = response.get("code") if isinstance(response, dict) else None
            if isinstance(response, dict) and (response.get("errcode") == 0 or str(code) in ("0", "200")):
                count += 1
        except Exception:
            pass
    return count


class TaskArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        # 不输出含用户参数的 argparse 原文。
        raise ModelScopeError("命令行参数错误，请用 --help 查看可用选项")


def load_run(argv):
    parser = TaskArgumentParser(description=TITLE)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--query", action="store_true", help="沿用规范组查询模式，仍可能触发签到")
    mode.add_argument("--read-only", action="store_true", help="只读取状态，跳过登录签到")
    parser.add_argument("--profile", choices=("all", "canonical", "cookie"),
                        help="选择规范组、Cookie 组或两组；默认两组")
    parser.add_argument("--only", type=int, help="只运行所选组内指定序号的账号")
    parser.add_argument("--no-notify", action="store_true", help="关闭通知")
    args = parser.parse_args(argv)
    if args.query and args.profile not in (None, "canonical"):
        raise ModelScopeError("--query 仅适用于原规范组，Cookie 组只读复查请使用 --read-only")
    args.profile = args.profile or ("canonical" if args.query else "all")
    return args


def cookie_timeout():
    try:
        timeout = int(os.getenv("MODELSCOPE_TIMEOUT", "30"))
        if 5 <= timeout <= 120:
            return timeout
    except ValueError:
        pass
    raise ModelScopeError("MODELSCOPE_TIMEOUT 须为 5 至 120 的整数秒")


def run_account(index, region, account, args, dry, secrets, timeout, timeout_error):
    task = AccountRun(index)
    cookie = account["profile"] == "cookie"
    label = "国内站 Cookie 组" if cookie else REGIONS.get(region, {}).get("label", "未知站点")
    remark = clean_public(account["remark"], secrets)
    log(f"----- 账号{index}：{label}" + (f"/{remark}" if remark else "") + " -----")
    problem = account["error"] or (timeout_error if cookie else "")
    if problem:
        task.record(CHECK, "failed", problem)
    elif dry:
        task.record(CHECK, "skipped", "凭据格式通过；预演未验证真实凭据")
    else:
        task.record(CHECK, "success", "凭据格式通过")
        try:
            client = ModelScopeClient(region, account, secrets, timeout)
            client.run(task, query=args.query, read_only=args.read_only)
        except ModelScopeError as exc:
            if not any(status == "failed" for status, _ in task.results.values()):
                pending = next((name for name in TASKS if name not in task.results), TASKS[-1])
                task.record(pending, "failed", str(exc))
        except Exception:
            pending = next((name for name in TASKS if name not in task.results), TASKS[-1])
            task.record(pending, "failed", "步骤处理异常，详情已隐藏")
    task.finish("无网络预演，未执行" if dry and not problem else "本次流程未执行此步骤")
    return task.public_result(dry)


def task_totals(results):
    details = {name: empty_counts() for name in TASKS}
    for account in results:
        for name, item in account["tasks"].items():
            details[name][item["status"]] += 1
    return details


def render_notification(total, succeeded, failed, previewed, status, config_error, details, results):
    lines = [f"账号总数{total}，成功{succeeded}，失败{failed}，预演通过{previewed}；状态：{status}"]
    lines.extend(f"{name}：{describe_counts(counts)}" for name, counts in details.items())
    if config_error:
        lines.append("配置错误：" + config_error)
    lines.extend(f"账号{item['account']}：{item['summary']}" for item in results)
    return lines


def main(argv=None):
    started = time.monotonic()
    start_at = dt.datetime.now(BEIJING_TZ).isoformat(timespec="seconds")
    dry = dry_run()
    log("===== " + TITLE + " =====")
    log(f"🚀 开始时间：{start_at}；模式：{'无网络预演' if dry else '正式运行'}")

    flags = sys.argv[1:] if argv is None else argv
    args = argparse.Namespace(profile="all", query=False, read_only=False, only=None,
                              no_notify="--no-notify" in flags)
    jobs = []
    duplicates = []
    config_error = ""
    timeout, timeout_error = 30, ""
    all_jobs = canonical_jobs() + cookie_jobs()
    try:
        args = load_run(flags)
        jobs = [(index, region, account) for index, (region, account) in
                enumerate((job for job in all_jobs if args.profile in ("all", job[1]["profile"])), 1)]
        if not jobs:
            raise ModelScopeError("未配置所选组的 MODELSCOPE_ACCOUNTS、MODELSCOPE_COOKIES 或兼容凭据变量")
        if args.only is not None:
            if not 1 <= args.only <= len(jobs):
                raise ModelScopeError("--only 账号序号超出范围")
            jobs = [jobs[args.only - 1]]
        dry_value = os.getenv("MODELSCOPE_DRY_RUN", "0").strip().lower() or "0"
        if dry_value not in TRUE + FALSE:
            raise ModelScopeError("MODELSCOPE_DRY_RUN 须为明确的布尔开关，业务未执行")
        if any(account["profile"] == "cookie" for _, _, account in jobs):
            try:
                timeout = cookie_timeout()
            except ModelScopeError as exc:
                timeout_error = str(exc)
                if all(account["profile"] == "cookie" for _, _, account in jobs):
                    raise
    except ModelScopeError as exc:
        config_error = str(exc)

    log(f"账号数量：{len(jobs)}；账号组：{args.profile}" +
        ("；只读查询" if args.read_only else "；旧查询模式" if args.query else ""))
    results = []
    if config_error:
        log(f"[阶段1] ❌ 配置检查：{config_error}；耗时{elapsed(started)}")
    else:
        secrets = configured_secrets(all_jobs)
        jobs, duplicates = unique_jobs(jobs, timeout_error)
        for index in duplicates:
            log(f"账号{index}：同站点会话已配置，本次只保留一次执行")
        for position, (index, region, account) in enumerate(jobs):
            if position and not dry:
                time.sleep(1)
            results.append(run_account(index, region, account, args, dry, secrets, timeout, timeout_error))

    succeeded = sum(item["status"] == "success" for item in results)
    previewed = sum(item["status"] == "dry-run" for item in results)
    failed = sum(item["status"] == "failed" for item in results)
    status = "配置错误" if config_error else (
        ("预演完成" if not failed else "预演部分失败" if previewed else "预演失败") if dry
        else ("成功" if not failed else "部分失败" if succeeded else "失败"))
    profiles = {account["profile"] for _, _, account in jobs}
    if not profiles and args.profile != "all":
        profiles = {args.profile}
    if config_error:
        business_exit = 2 if profiles == {"cookie"} else 1
    else:
        business_exit = int(failed > 0)
    details = task_totals(results)
    substats = legacy_statistics({key: sum(counts[key] for counts in details.values()) for key in OUTCOMES})
    lines = render_notification(len(jobs), succeeded, failed, previewed, status, config_error, details, results)
    body = "\n".join(lines)
    notify_status = "已关闭或未列入通知清单"
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    if dry:
        notify_status = "预演通知摘要已生成（无网络，不调用通知模块）"
    elif not args.no_notify and notification_selected(profiles):
        try:
            ql_ok = qinglong_notify((body + "\n" + _ql_run_footer))
            notify_status = "青龙已发送" if ql_ok else "青龙不可用或发送失败"
            if "canonical" in profiles or not profiles:
                legacy_count = legacy_notify((body[:1800] + "\n" + _ql_run_footer))
                if legacy_count:
                    notify_status += f"；兼容渠道发送{legacy_count}个"
        except Exception:
            notify_status = "通知不可用或发送失败"

    log("===== ModelScope 签到汇总 =====")
    for line in lines:
        log(line)
    log("------------------------------")
    log(f"子任务结果：总数{substats['total']}，成功{substats['success']}，已完成{substats['alreadyComplete']}，"
        f"跳过{substats['skipped']}，失败{substats['failed']}")
    log(f"总耗时：{elapsed(started)}；通知状态：{notify_status}")
    finish_at = dt.datetime.now(BEIJING_TZ).isoformat(timespec="seconds")
    log(f"完成时间：{finish_at}；最终状态：{status}")
    summary = {"task": "modelscope_daily", "mode": "dry-run" if dry else "live", "status": status,
               "accounts": {"total": len(jobs), "success": succeeded, "failed": failed},
               "duplicateAccounts": len(duplicates),
               "subtasks": substats, "notification": notify_status, "exitCode": business_exit,
               "configurationError": bool(config_error), "startedAt": start_at, "finishedAt": finish_at,
               "dryRunPassed": previewed, "task_details": details, "results": results,
               "error": config_error, "elapsedSeconds": round(time.monotonic() - started, 2)}
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return business_exit


if __name__ == "__main__":
    sys.exit(main())
