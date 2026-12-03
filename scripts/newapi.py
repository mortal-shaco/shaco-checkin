#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: NewAPI 自动签到
# cron: 18 8 * * *
# qinglong-notification-tasks: checkin,history
# SPDX-License-Identifier: MIT
"""独立 NewAPI 签到（Python 3.9+，仅标准库）。

来源：Jasonliu-0/Newapi-checkin，checkin.py；MIT License。
来源：Night-Days/Newapi-checkin，checkin.py；MIT License。
来源：L0NE-6/NewAPI-Daily，newapi_daily.py；MIT License。
参考 Ginkgoooo/newapi-auto-checkin，chrome-extension - backup/background.js 的逐站开关；MIT License。
参考同仓库 config_helper.py 的认证字段说明。
来源：Tamichyan/tamichyan.github.io，checkin.py，提交 9beb7aa27d5342e035776dd912562055169859c6；MIT License。
原文说明：NewAPI 自动签到脚本，支持多账号签到，通过 GitHub Actions 定时执行。
原文通知补丁：DINGTALK NOTIFICATION PATCH — added to send DingTalk notifications.
来源：alone8198/stunning-potato，checkin.py，提交 20269052c32eb1ea68ba12a6e985363bf4ecb425；MIT License。
原文说明：New API Auto Checkin - Multi-site batch checkin.
Supports one URL per line, username/password aligned by line number.
上游文件未附加版权声明；保留来源与许可，完整 MIT 许可见下文。

NEWAPI_ACCOUNTS：每个非空行一个 JSON 对象，url 为 HTTPS 站点根地址；
session、access_token 至少一个，或同时配置 login_username、login_password。
可选 user_id、name。旧 cf_clearance 字段兼容读取，无需配置。旧 JSON 数组仍兼容，但不使用逗号分隔账号。
本地 JSON 账号可设布尔字段 enabled，默认 true；false 保留账号位置，跳过目标站点请求。
--only 仍按原始序号筛选，遵循停用设置。所选账号全部停用时，正式运行非零退出。
也接受 URL#SESSION 或旧的 URL#SESSION#ACCESS_TOKEN；使用 JSON 可无歧义保存 #。
只有旧两字段配置需要把首个 # 后的全部文本当作 session 时，设置
NEWAPI_SHORTHAND_FORMAT=session；默认 legacy 保留旧三字段格式。
也可使用 站点地址|登录用户名|密码，每行一个账号，密码中的后续竖线和空格原样保留。
兼容 NEWAPI_URLS、NEWAPI_USERNAMES、NEWAPI_PASSWORDS，按原始行号配对，
仅在其余账号来源均未提供配置时读取。两种登录简写均先核对今日状态再提交签到。
在浏览器登录目标站点，从开发者工具 Application/Cookies 取得 session 值，
从个人设置生成系统访问令牌；user_id 从本人 /api/user/self 的 data.id 或
该请求的 new-api-user 头取得，不能从用户名猜测。旧 cf_clearance 字段不会发送。
遇交互验证、服务限制或限流时立即停止该站点，随后由本人在官方页面办理。
NEWAPI_USER_AGENT 仍可设置自定义 HTTP 客户端标识。
CONFIG_URL/CONFIG_AUTH 兼容 HTTPS WebDAV 配置：数组或含 accounts 的对象；
认证为 token:令牌 或 用户名:密码。云端不可用时回退本地 NEWAPI_ACCOUNTS。
NEWAPI_TASKS 可选 checkin、history 或两项。未设置时，原账号格式同时执行两项，
竖线登录简写和三项旧登录变量仅执行签到。
签到前核对今日状态。NEWAPI_VERIFY_CHECKIN=1 再启用领奖后回读；可用
NEWAPI_WAIT_SECONDS 设置回读等待秒数（默认 0.5，最多 30 秒）。
--query / --status 仅查询当前签到状态；--month YYYY-MM 只查指定月份的签到统计。
--only 1,3-4 只执行指定账号。
兼容 NEWAPI_ACCOUNT_FILE / --accounts-file 显式指定的本地文本文件，以及
NEWAPI_BASE_URL、NEWAPI_ACCESS_TOKEN、NEWAPI_USER_ID 单账号配置。
账号文件可沿用 备注|站点地址|令牌 或 备注|站点地址|令牌|数字 UID；
令牌中含分隔符时请使用单行 JSON。
NEWAPI_DOTENV_FILE 可显式指定上游 .env 文件，仅在其他账号来源未提供配置时
读取首个非空 NEWAPI_ACCOUNTS 赋值。请在同一物理行填写 JSON 数组或单账号；
读取时不执行文件内容。脚本不自动寻找或改写凭据文件。
NEWAPI_DRY_RUN=1：只核对配置、打印执行计划，不发出任何网络请求，包括通知。
QINGLONG_NOTIFY=auto：默认仅显式列入 QINGLONG_NOTIFY_SCRIPTS 的脚本推送；
全局 1 强制开启，0 关闭。预演只生成脱敏通知，不调用通知模块。
可选 DINGTALK_WEBHOOK 填本人钉钉群机器人的官方 HTTPS 地址，加签机器人另设
DINGTALK_SECRET。仅当青龙通知接口及通知模块均不可用时，使用钉钉投递一次摘要。
青龙通知模块未配置 Telegram 参数时，兼容 TELEGRAM_TOKEN 与 TELEGRAM_CHAT_ID。
正式执行签到任务时，可向 GitHub Actions 指定的 GITHUB_OUTPUT 追加 checkin_result。

安全范围：不执行 lanxiu 抽奖或 vsllm 翻卡（缺少接口证据且有额外状态变更），
不从云端覆盖通知配置，不输出原始响应。遇到必须浏览器求解的 CF/Turnstile
明确失败，请通过站点正常验证后更新凭据；不降级 TLS 或假定验证已通过。
沿用已发布任务每天 08:18 的调度。

MIT License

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

import argparse
import asyncio
import base64
import builtins
import contextlib
from decimal import Decimal, InvalidOperation
import fnmatch
import hmac
import http.cookiejar
import importlib
import importlib.util
import inspect
import io
from itertools import zip_longest
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime


_QL_LOG_TITLE = 'NewAPI 自动签到'
_QL_LOG_MODE_VARS = ('NEWAPI_DRY_RUN',)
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



TITLE = 'NewAPI 自动签到'
CATALOG = '241e7ff85e417257'
INCOMING_CATALOG = 'c8d41d2566a32c77'
LEGACY_LOGIN_ENV = ('NEWAPI_URLS', 'NEWAPI_USERNAMES', 'NEWAPI_PASSWORDS')
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
TASK_NAMES = ('checkin', 'history')
TASK_LABELS = {'checkin': '签到', 'history': '月度查询'}
OUTCOME_FIELDS = {'success': 'success', 'alreadyComplete': 'already_complete',
                  'skipped': 'skipped', 'failure': 'failed'}
SECRETS = set()
MAX_CONFIG_BYTES = 1048576
NOTIFIER_UNAVAILABLE = 2
JAVASCRIPT_NOTIFIER = """
const [path, title] = process.argv.slice(1);
const message = require('fs').readFileSync(0, 'utf8');
(async () => {
    const {sendNotify} = require(path);
    if (typeof sendNotify !== 'function') { process.exitCode = 2; return; }
    if (await sendNotify(title, message) === false) process.exitCode = 1;
})().catch(() => { process.exitCode = 1; });
"""
CHALLENGE_MARKERS = (
    'turnstile', 'captcha', '验证码', '驗證碼', '人机验证', '人機驗證', '人工验证',
    '身份验证', '安全验证', '二次验证', '双重验证', 'cf-challenge', '__cf_chl_',
    'challenge-platform', 'just a moment', 'challenge_required', 'verification_required',
    'verification required', '2fa_required', 'mfa_required', 'proof of work',
    '工作量证明', '工作量證明',
)
RATE_MARKERS = (
    'rate_limit', 'rate limit', 'too many requests', 'retry later', 'auth_session_limit',
    'auth_session_issuance_limit', '限流', '请求过多', '请求频繁', '操作频繁', '稍后再试',
    '會話數已滿', '会话数已满',
)
STOP_CODES = {'MANUAL_REQUIRED', 'RATE_LIMITED'}
SESSION_COOKIES = ('session', 'session_id')
DISABLED_MARKERS = ('check-in feature is not enabled', '签到功能未启用', '签到功能未开启')
ALREADY_MARKERS = ('已签到', '已经签到', '重复签到', '已簽到', 'already checked in', 'already signed in')
PHONE = re.compile(r'(?<!\w)\+?[0-9](?:[ .()\-]*[0-9]){6,14}(?!\w)')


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
    """只承载预先定义的脱敏错误。"""

    def __init__(self, message, status=0, code='API_ERROR'):
        super().__init__(message)
        self.status = status
        self.code = code


class PasswordAccount(dict):
    """标记由竖线简写或三项旧登录变量解析的账号。"""


def log(message):
    _ql_log_print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


def valid_url(value):
    if (not isinstance(value, str) or '?' in value or '#' in value
            or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value)):
        raise TaskError('地址格式错误，请配置 HTTPS 站点根地址')
    try:
        parsed = urllib.parse.urlsplit(value)
        parsed.port  # 校验端口的格式与范围。
    except ValueError:
        raise TaskError('地址格式错误') from None
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None
            or parsed.password is not None or parsed.query or parsed.fragment):
        raise TaskError('地址必须使用 HTTPS 且不能包含凭据、查询参数或片段')
    return value.rstrip('/')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # 不向其他地址转发认证头或 Cookie。


class SessionCookiePolicy(http.cookiejar.DefaultCookiePolicy):
    def set_ok(self, cookie, request):
        return cookie.name in SESSION_COOKIES and super().set_ok(cookie, request)


class HTTP:
    def __init__(self, dry=False, use_env_proxy=True):
        self.dry = dry
        self.cookies = http.cookiejar.CookieJar(policy=SessionCookiePolicy())
        handlers = [NoRedirect(), urllib.request.HTTPCookieProcessor(self.cookies)]
        if not use_env_proxy:
            handlers.append(urllib.request.ProxyHandler({}))
        self.opener = urllib.request.build_opener(*handlers)

    def request(self, url, method='GET', headers=None, body=None):
        if self.dry:
            raise TaskError('预演禁止网络请求')
        valid_url(url.split('?', 1)[0])
        payload = None if body is None else json.dumps(body).encode('utf-8')
        request = urllib.request.Request(url, data=payload, method=method, headers=headers or {})
        try:
            try:
                response = self.opener.open(request, timeout=30)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                status = response.code
                check_service_stop(status, headers=response.headers)
                if 300 <= status < 400:
                    raise TaskError(f'接口 HTTP {status} 重定向已停止，未转发认证信息', status)
                raw = response.read(1048577)
            if len(raw) > 1048576:
                raise TaskError('响应超过 1 MiB 安全上限', status)
            try:
                data = json.loads(raw)
            except (ValueError, RecursionError):
                lower = raw.decode('utf-8', errors='replace').lower()
                check_service_stop(status, text=lower)
                if status == 401:
                    return status, None
                raise TaskError(f'HTTP {status} 返回非 JSON', status, 'UNCONFIRMED') from None
            check_service_stop(status, data)
            return status, data
        except TaskError:
            raise
        except Exception:
            raise TaskError('网络、TLS 或超时错误；请核对站点与网络，不自动重试状态变更请求') from None


def has_marker(text, markers):
    return any(marker in text for marker in markers)


def check_service_stop(status, data=None, *, headers=None, text=''):
    if status == 429 or (status in (423, 503) and headers and headers.get('Retry-After')):
        raise TaskError('服务已限制请求；已停止该站点，请按站方提示处理', status, 'RATE_LIMITED')
    if (status in (403, 423) or
            (headers and headers.get('cf-mitigated', '').lower() == 'challenge')):
        raise TaskError('站点拒绝访问或要求验证；请在站点按正常流程处理', status, 'MANUAL_REQUIRED')

    fields = []
    if isinstance(data, dict):
        fields = [data, data.get('error'), data.get('data')]
    verification_required = False
    for value in fields:
        if isinstance(value, str):
            text += ' ' + value.lower()
        elif isinstance(value, dict):
            text += ' ' + ' '.join(str(value[k]).lower() for k in
                                  ('message', 'msg', 'detail', 'reason', 'code', 'error_code')
                                  if isinstance(value.get(k), (str, int)))
            if any(value.get(k) is True for k in
                   ('require_2fa', 'require_mfa', 'require_verification', 'captcha_required',
                    'require_captcha', 'require_turnstile', 'pow_required', 'require_pow')):
                verification_required = True
    if has_marker(text, RATE_MARKERS):
        raise TaskError('服务已限制请求；已停止该站点，请按站方提示处理', status, 'RATE_LIMITED')
    if (verification_required or has_marker(text, CHALLENGE_MARKERS) or
            re.search(r'(?<![a-z])pow(?![a-z])', text)):
        raise TaskError('站点要求额外验证；已停止该站点，请按站方提示处理', status, 'MANUAL_REQUIRED')


def site_key(url):
    site = urllib.parse.urlsplit(url)
    return site.hostname, site.port or 443


def business_message(data):
    for fields in (data, data.get('data')):
        if isinstance(fields, dict):
            for key in ('message', 'msg', 'detail', 'reason', 'code'):
                if isinstance(fields.get(key), str) and fields[key]:
                    return fields[key].lower()
    return ''


def password_account(url, username, password):
    return PasswordAccount(url=url.strip(), login_username=username.strip(), login_password=password)


def parse_accounts(raw, shorthand='legacy'):
    if not raw.strip():
        raise TaskError('缺少 NEWAPI_ACCOUNTS；请按说明配置凭据')
    if raw.lstrip().startswith(('[', '{')):
        try:
            values = json.loads(raw)
        except (ValueError, RecursionError):
            if raw.lstrip().startswith('['):
                raise TaskError('旧账号数组不是有效 JSON') from None
        else:
            if isinstance(values, dict):
                values = values.get('accounts', [values])
            if not isinstance(values, list) or not values:
                raise TaskError('账号数组不能为空')
            return values
    values = []
    for raw_line in raw.split('\n'):
        raw_line = raw_line.removesuffix('\r')
        line = raw_line.strip()
        if not line or line.startswith('#'):
            continue
        try:
            if line.startswith('{'):
                values.append(json.loads(line))
            elif line[:8].lower() == 'https://' and line.count('|') >= 2 and '|' in line.split('#', 1)[0]:
                url, credentials = raw_line.split('|', 1)
                username, password = credentials.split('|', 1)
                values.append(password_account(url, username, password))
            elif not line.startswith('https://') and '|' in line:
                label, url, credentials = line.split('|', 2)
                token, marker, uid = credentials.rpartition('|')
                values.append({'baseURL': url.strip(), 'accessToken': token if marker else credentials,
                               'userId': uid.strip() if marker else None, 'name': label})
            else:
                url, credentials = line.split('#', 1)
                if re.search(r',\s*https?://[^#]+#', credentials):
                    raise ValueError  # 拒绝旧逗号拼接配置，避免把第二个账号误作凭据。
                if shorthand == 'session':
                    values.append({'url': url, 'session': credentials})
                else:
                    # 兼容旧三字段格式，访问令牌中的后续 # 原样保留。
                    session, _, token = credentials.partition('#')
                    values.append({'url': url, 'session': session, 'access_token': token})
        except (ValueError, RecursionError):
            values.append(None)  # 无效账号独立失败，不阻止后续账号。
    if not values:
        raise TaskError('未配置有效账号行')
    return values


def validate_account(account):
    if not isinstance(account, dict):
        raise TaskError('账号行不是有效 JSON 对象或旧式单账号配置')
    enabled = account.get('enabled', True)
    if type(enabled) is not bool:
        raise TaskError('enabled 必须是 JSON 布尔值 true 或 false')
    if not enabled:
        return None
    password_input = isinstance(account, PasswordAccount)
    result = PasswordAccount(account) if password_input else dict(account)
    legacy = 'url' not in result
    result['url'] = valid_url(result.get('url', result.get('baseURL') or result.get('base') or result.get('site')))
    if password_input and (not result['url'].isascii() or '\\' in result['url']
                           or urllib.parse.urlsplit(result['url']).port == 0):
        raise TaskError('请配置有效的 HTTPS 站点地址，域名可使用其编码形式')
    if legacy:
        token = result.get('accessToken') or result.get('access_token') or result.get('token') or result.get('key')
        if isinstance(token, str) and token.strip():
            token = token.strip()
            if token.lower().startswith('bearer '):
                token = token[7:].strip()
            if not token or any(char.isspace() for char in token):
                raise TaskError('旧式访问令牌必须为单个令牌，可含 Bearer 前缀')
            result['access_token'] = 'Bearer ' + token
        result['user_id'] = result.get('userId') or result.get('user_id') or result.get('uid') or None
    fields = ('session', 'access_token', 'cf_clearance', 'login_username', 'login_password')
    for key in fields:
        value = result.get(key, '')
        if value is None:
            value = ''
        if not isinstance(value, str) or any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise TaskError('凭据字段必须为不含控制字符的字符串')
        if key in ('session', 'cf_clearance') and ';' in value:
            raise TaskError('Cookie 字段必须填写单项值')
        result[key] = value
        if value and key != 'login_username':
            SECRETS.add(value)
            if key == 'access_token' and value.lower().startswith('bearer '):
                SECRETS.add(value[7:].strip())
    if bool(result['login_username']) != bool(result['login_password']):
        raise TaskError('登录用户名与密码必须配套配置')
    if password_input and not (result['login_username'] and result['login_password']):
        raise TaskError('站点地址、登录用户名和密码均为必填项')
    if not (result['session'] or result['access_token'] or result['login_username']):
        raise TaskError('账号缺少 session、access_token 或配套登录凭据')
    uid = result.get('user_id')
    if uid is not None and not re.fullmatch(r'0*[1-9][0-9]{0,17}', str(uid)):
        raise TaskError('user_id 必须为本人公开数字 UID，不可从用户名推测')
    return result


def remember_secrets(account):
    if isinstance(account, dict):
        for key in ('session', 'access_token', 'accessToken', 'token', 'key', 'cf_clearance', 'login_password'):
            value = account.get(key)
            if isinstance(value, str) and value.strip():
                SECRETS.add(value.strip())
                if value.lower().startswith('bearer '):
                    SECRETS.add(value[7:].strip())


def read_account_file(path):
    try:
        path = Path(path)
        if not path.is_file():
            raise TaskError('账号文件必须是可读的普通文件')
        with path.open('rb') as stream:
            data = stream.read(MAX_CONFIG_BYTES + 1)
        if len(data) > MAX_CONFIG_BYTES:
            raise TaskError('账号文件超过 1 MiB 安全上限')
        return data.decode('utf-8-sig')
    except (OSError, ValueError):
        raise TaskError('账号文件读取失败；请核对文件和 UTF-8 编码') from None


def load_accounts(dry, accounts_file, shorthand='legacy'):
    local = os.environ.get('NEWAPI_ACCOUNTS', '')
    config_url = os.environ.get('CONFIG_URL', '').strip()
    if config_url and dry:
        log('云端配置：预演跳过下载，仅核对本地占位账号')
    elif config_url:
        try:
            config_url = valid_url(config_url)
            auth = os.environ.get('CONFIG_AUTH', '')
            headers = {'Accept': 'application/json'}
            if auth.startswith('token:'):
                headers['Authorization'] = 'Bearer ' + auth[6:]
                SECRETS.add(auth[6:])
            elif ':' in auth:
                headers['Authorization'] = 'Basic ' + base64.b64encode(auth.encode()).decode()
                SECRETS.add(auth.split(':', 1)[1])
            elif auth:
                raise TaskError('CONFIG_AUTH 格式错误')
            status, data = HTTP().request(config_url, headers=headers)
            if status != 200:
                raise TaskError(f'云端配置 HTTP {status}')
            if isinstance(data, dict):
                data = data.get('accounts')
            if not isinstance(data, list) or not data:
                raise TaskError('云端配置缺少非空 accounts 数组')
            log('云端配置读取成功；忽略云端通知与执行选项')
            return [{key: value for key, value in account.items() if key != 'enabled'}
                    if isinstance(account, dict) else account for account in data]
        except TaskError as error:
            if error.code in STOP_CODES:
                raise
            log(f'云端配置失败：{error}；尝试本地账号')
    if local.strip():
        return parse_accounts(local, shorthand)
    path = accounts_file or os.environ.get('NEWAPI_ACCOUNT_FILE', '').strip()
    if path:
        return parse_accounts(read_account_file(path), shorthand)
    base = os.environ.get('NEWAPI_BASE_URL', '')
    token = os.environ.get('NEWAPI_ACCESS_TOKEN', '')
    if base or token or os.environ.get('NEWAPI_USER_ID'):
        return [{'baseURL': base.strip(), 'accessToken': token, 'userId': os.environ.get('NEWAPI_USER_ID', '').strip()}]
    dotenv_file = os.environ.get('NEWAPI_DOTENV_FILE', '').strip()
    if dotenv_file:
        for line in read_account_file(dotenv_file).splitlines():
            key, _, value = line.partition('=')
            if key.strip() == 'NEWAPI_ACCOUNTS' and value.strip():
                return parse_accounts(value, shorthand)
        raise TaskError('指定的 .env 文件缺少非空 NEWAPI_ACCOUNTS 赋值')
    columns = (os.environ.get(name, '').split('\n') for name in LEGACY_LOGIN_ENV)
    legacy_accounts = [password_account(*(item.strip() for item in row))
                       for row in zip_longest(*columns, fillvalue='') if any(item.strip() for item in row)]
    if legacy_accounts:
        return legacy_accounts
    return parse_accounts('')


def payload_ok(status, data):
    return status == 200 and isinstance(data, dict) and data.get('success') is True


def numeric_text(value):
    """仅允许已知额度与计数字段中的有限数字进入日志。"""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)) or len(str(value)) > 64:
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    if not number.is_finite() or abs(number.adjusted()) > 64:
        return None
    result = format(number, 'f')
    return result.rstrip('0').rstrip('.') if '.' in result else result


def public_amount(value):
    number = numeric_text(value)
    return None if str(value) in SECRETS or number in SECRETS else number


def quota_display(value):
    amount = Decimal(value)
    exact = f'{amount:,f} tokens'
    if amount >= 1000000:
        return f'{amount / 1000000:.2f}M，{exact}'
    if amount >= 1000:
        return f'{amount / 1000:.2f}K，{exact}'
    return exact


def history_stats(data):
    stats = data.get('stats')
    if not isinstance(stats, dict):
        raise TaskError('月度记录缺少 stats 字段', code='UNCONFIRMED')
    return stats


def validate_history_month(month):
    if not isinstance(month, str) or not re.fullmatch(r'[0-9]{4}-(0[1-9]|1[0-2])', month):
        raise TaskError('查询月份须为 YYYY-MM')
    return month


class NewAPICheckin:
    def __init__(self, account):
        self.account = account
        self.base_url = account['url']
        self.password_checkin = isinstance(account, PasswordAccount)
        self.http = HTTP(use_env_proxy=not self.password_checkin)
        self.headers = {
            'Accept': 'application/json', 'Content-Type': 'application/json',
            'User-Agent': os.environ.get('NEWAPI_USER_AGENT') or 'Qinglong-NewAPI-Checkin/1',
            'Cache-Control': 'no-store',
        }
        if account['access_token']:
            self.headers['Authorization'] = account['access_token']  # 保留令牌原始格式。
        if account.get('user_id') is not None:
            self.headers['new-api-user'] = str(account['user_id'])
        if account['session']:
            host = urllib.parse.urlsplit(self.base_url).hostname
            self.http.cookies.set_cookie(http.cookiejar.Cookie(
                0, 'session', account['session'], None, False, host, False, False,
                '/', True, True, None, True, None, None, {}, False))
        self.logged_in = False
        self.login_identity = None
        self.last_status = 0
        self.claim_attempted = False

    def send(self, path, method='GET', body=None):
        self.last_status = 0
        status, data = self.http.request(self.base_url + path, method, self.headers, body)
        self.last_status = status
        SECRETS.update(c.value for c in self.http.cookies if c.value)
        check_service_stop(status, data)
        return status, data

    def login(self):
        if self.logged_in or not self.account['login_username']:
            raise TaskError('认证失败；请更新会话／令牌，或配置配套登录凭据', self.last_status, 'AUTH_EXPIRED')
        self.logged_in = True
        for cookie in list(self.http.cookies):
            if cookie.name in ('session', 'session_id'):
                self.http.cookies.clear(cookie.domain, cookie.path, cookie.name)
        status, data = self.send('/api/user/login', 'POST',
                                 {'username': self.account['login_username'],
                                  'password': self.account['login_password']})
        info = data.get('data') if isinstance(data, dict) else None
        if isinstance(info, dict) and info.get('require_2fa') is True:
            raise TaskError('站点要求交互式二次验证，请通过站点正常验证', status, 'MANUAL_REQUIRED')
        if not payload_ok(status, data) or not any(
                c.name in ('session', 'session_id') and c.value for c in self.http.cookies):
            raise TaskError('登录未获业务成功及有效会话；可能需要人工验证', status, 'AUTH_EXPIRED')
        if isinstance(info, dict) and re.fullmatch(r'0*[1-9][0-9]{0,17}', str(info.get('id', ''))):
            self.set_identity(info['id'], status)
        if self.password_checkin and not re.fullmatch(r'0*[1-9][0-9]*', self.headers.get('new-api-user', '')):
            raise TaskError('登录响应缺少有效的公开账号编号', status, 'UNCONFIRMED')
        self.login_identity = info if isinstance(info, dict) else {}
        # 登录续期后优先使用新会话，避免旧令牌继续覆盖有效会话。
        self.headers.pop('Authorization', None)
        log('登录续期成功；新会话仅保存在本次进程内')

    def request(self, path, method='GET'):
        status, data = self.send(path, method)
        if status == 401 and method == 'GET':
            self.login()
            status, data = self.send(path, method)
        if status != 200 or not isinstance(data, dict):
            code = 'AUTH_EXPIRED' if status in (401, 403) else 'UNCONFIRMED' if status == 200 else 'API_ERROR'
            raise TaskError(f'接口 HTTP {status} 或响应结构错误', status, code)
        return data

    def set_identity(self, user_id, status):
        uid = str(user_id)
        configured = self.headers.get('new-api-user')
        if configured and int(configured) != int(uid):
            raise TaskError('服务端身份与配置不一致，已停止操作', status, 'AUTH_EXPIRED')
        self.headers['new-api-user'] = uid

    def get_user_info(self):
        if not self.account['session'] and not self.account['access_token']:
            self.login()
        data = self.request('/api/user/self')
        if data.get('success') is not True or not isinstance(data.get('data'), dict):
            raise TaskError('用户信息业务校验失败；请核对凭据与 user_id')
        user = data['data']
        if re.fullmatch(r'0*[1-9][0-9]{0,17}', str(user.get('id', ''))):
            self.set_identity(user['id'], self.last_status)
        elif not self.headers.get('new-api-user'):
            raise TaskError('用户信息未确认本人数字 UID；暂停该账号', self.last_status, 'UNCONFIRMED')
        return user

    def get_checkin_history(self, month=None):
        if month is None:
            month = datetime.now().strftime('%Y-%m')
        month = validate_history_month(month)
        data = self.request('/api/user/checkin?' + urllib.parse.urlencode({'month': month}))
        if data.get('success') is not True or not isinstance(data.get('data'), dict):
            raise TaskError('月度签到记录业务校验失败')
        return data['data']


    def read_checkin_status(self, allow_legacy=False):
        data = self.request('/api/user/checkin')
        info = data.get('data')
        if data.get('success') is False and has_marker(business_message(data), DISABLED_MARKERS):
            return False, False, {}
        if data.get('success') is not True or not isinstance(info, dict):
            raise TaskError('签到状态业务校验失败', self.last_status, 'UNCONFIRMED')
        stats = info.get('stats')
        stats = stats if isinstance(stats, dict) else {}
        enabled = info.get('enabled')
        checked = stats.get('checked_in_today', info.get('checked_in_today'))
        if allow_legacy and 'enabled' not in info and type(checked) is bool:
            enabled = True  # 旧接口只有今日状态字段。
        if type(enabled) is not bool or (enabled and type(checked) is not bool):
            raise TaskError('签到状态缺少可核验的启用或今日签到字段', self.last_status, 'UNCONFIRMED')
        if type(checked) is bool:
            stats = dict(stats, checked_in_today=checked)
        return enabled, checked is True, stats

    def claim(self):
        self.claim_attempted = True
        return self.request('/api/user/checkin', 'POST')

    def checkin(self, verify, wait_seconds):
        enabled, checked, stats = self.read_checkin_status(allow_legacy=self.password_checkin and not verify)
        if not enabled:
            return 'skipped', {}, stats
        if checked:
            return 'alreadyComplete', {}, stats
        log('签到状态读取成功；站点已启用签到且今日未签')
        data = self.claim()
        if data.get('success') is True:
            info = data.get('data') if isinstance(data.get('data'), dict) else {}
            stats = {}
            if verify:
                reward = numeric_text(info.get('quota_awarded'))
                if reward is None:
                    reward = numeric_text(info.get('reward'))
                if reward is None or Decimal(reward) < 0:
                    raise TaskError('签到响应缺少有效奖励额度', self.last_status, 'UNCONFIRMED')
                if wait_seconds:
                    time.sleep(wait_seconds)
                try:
                    _, checked, stats = self.read_checkin_status()
                except TaskError as error:
                    if error.code in STOP_CODES:
                        raise
                    raise TaskError('签到响应成功，状态回读失败；' + str(error),
                                    error.status, 'UNCONFIRMED') from None
                if not checked:
                    raise TaskError('签到响应成功，但回读未确认今日已签到', self.last_status, 'UNCONFIRMED')
                info = dict(info, quota_awarded=reward)
                log('领奖后回读成功；今日签到状态已确认')
            return 'success', info, stats
        if self.password_checkin and data.get('success') is False:
            # 并发任务可能在预检后已签到，必须再次取得服务端确认。
            enabled, checked, stats = self.read_checkin_status(allow_legacy=not verify)
            if enabled and checked:
                return 'alreadyComplete', {}, stats
        if has_marker(business_message(data), ALREADY_MARKERS):
            history = self.get_checkin_history()
            stats = history.get('stats')
            if isinstance(stats, dict) and stats.get('checked_in_today') is True:
                return 'alreadyComplete', {}, stats
            raise TaskError('响应称已签到，但未取得今日已签记录，不能确认成功', self.last_status, 'UNCONFIRMED')
        raise TaskError('签到业务失败；请核对站点签到开关、凭据和验证要求', self.last_status)


def print_identity(user):
    parts = []
    for key in ('nickname', 'username', 'display_name', 'id', 'uid'):
        value = user.get(key)
        if not isinstance(value, (str, int)) or isinstance(value, bool) or str(value) == '':
            continue
        value = str(value)
        # 官方公开身份按原值显示；控制字符转义，明确的手机号或凭据不输出。
        if (any(secret and secret in value for secret in SECRETS)
                or re.search(r'(?<!\d)1[3-9]\d{9}(?!\d)', value)
                or (key not in ('id', 'uid') and PHONE.search(value))):
            continue
        display = json.dumps(value, ensure_ascii=False)
        display = re.sub(r'[\u007f-\u009f\u2028\u2029\ud800-\udfff]',
                         lambda match: f'\\u{ord(match[0]):04x}', display)
        parts.append(f'{key}={display}')
    log('官方账号身份：' + ('；'.join(parts) if parts else '未提供可公开身份，使用账号序号'))


def notify_enabled():
    switch = os.environ.get('QINGLONG_NOTIFY', 'auto').strip().lower()
    if switch != 'auto':
        return switch in TRUE
    selected = os.environ.get('QINGLONG_NOTIFY_SCRIPTS', '')
    names = (CATALOG, INCOMING_CATALOG, 'newapi.py', 'scripts/newapi.py',
             'task_c8d41d25.py', 'scripts/task_c8d41d25.py',
             Path(__file__).name, 'scripts/' + Path(__file__).name, TITLE)
    return any(fnmatch.fnmatchcase(name, pattern)
               for pattern in re.split(r'[,;\s]+', selected) if pattern for name in names)


def injected_notifier():
    api = globals().get('QLAPI', getattr(builtins, 'QLAPI', None))
    return getattr(api, 'systemNotify', None)


async def await_notification(response):
    return await asyncio.wait_for(response, timeout=20)


def send_system_notification(sender, body):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        response = sender(TITLE, body)
        if inspect.isawaitable(response):
            response = asyncio.run(await_notification(response))
    return response is not False


def notification_locations(filename):
    directory = os.environ.get('QINGLONG_NOTIFY_DIR')
    if directory:
        yield Path(directory) / filename
    yield Path('/ql/data/scripts') / filename
    yield Path('/ql/scripts') / filename


def notification_worker():
    """独立子进程限制通知时间、捕获第三方输出，失败不影响业务。"""
    if os.environ.get('NEWAPI_DRY_RUN', '0').strip().lower() not in FALSE or not notify_enabled():
        return 1
    try:
        message = json.load(sys.stdin)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            system_notify = injected_notifier()
            if not callable(system_notify):
                try:
                    api = importlib.import_module('QLAPI')
                    system_notify = getattr(api, 'systemNotify', None)
                except ModuleNotFoundError as error:
                    if error.name != 'QLAPI':
                        raise
            if callable(system_notify):
                return 0 if send_system_notification(system_notify, message['body']) else 1
            try:
                module = importlib.import_module('notify')
            except ImportError:
                module = None
            if module is not None and callable(getattr(module, 'send', None)):
                return 1 if module.send(TITLE, message['body']) is False else 0
            for path in notification_locations('notify.py'):
                if not path.is_file():
                    continue
                sys.path.insert(0, str(path.resolve().parent))
                spec = importlib.util.spec_from_file_location('qinglong_notify', path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                if callable(getattr(module, 'send', None)):
                    return 1 if module.send(TITLE, message['body']) is False else 0
        return NOTIFIER_UNAVAILABLE
    except BaseException:
        return 1


def dingtalk_url(webhook, secret):
    valid_url(webhook.split('?', 1)[0])
    parsed = urllib.parse.urlsplit(webhook)
    if (parsed.hostname != 'oapi.dingtalk.com' or parsed.path != '/robot/send'
            or parsed.port not in (None, 443) or '#' in webhook
            or any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in webhook)):
        raise TaskError('钉钉机器人地址格式错误')
    query = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
    tokens = query.get('access_token', [])
    if len(tokens) != 1 or not tokens[0].strip() or {'timestamp', 'sign'} & query.keys():
        raise TaskError('钉钉机器人地址缺少令牌或包含预签名参数')
    if not secret:
        return webhook
    stamp = str(int(time.time() * 1000))
    message = (stamp + '\n' + secret).encode('utf-8')
    sign = base64.b64encode(hmac.digest(secret.encode('utf-8'), message, 'sha256')).decode('ascii')
    return webhook + '&' + urllib.parse.urlencode({'timestamp': stamp, 'sign': sign})


def send_dingtalk_notification(webhook, body):
    url = dingtalk_url(webhook, os.environ.get('DINGTALK_SECRET', ''))
    payload = {'msgtype': 'text', 'text': {'content': TITLE + '\n' + body}}
    status, data = HTTP(use_env_proxy=False).request(url, 'POST', {'Content-Type': 'application/json'}, payload)
    if status != 200 or not isinstance(data, dict) or type(data.get('errcode')) is not int or data['errcode'] != 0:
        return '钉钉通知失败；保留业务退出码'
    return '已发送钉钉通知'


def notify(summary, dry, disabled, tasks, *, _ql_footer=""):
    lines = [f"账号总数 {summary['accounts']}，成功 {summary['success']}，"
             f"跳过 {summary['skippedAccounts']}，失败 {summary['failed']}，"
             f"预演通过 {summary['dryRunAccounts']}。状态 {summary['status']}。"]
    if summary['configurationError']:
        lines.append('配置检查失败，请核对账号及运行选项。')
    for task in dict.fromkeys((*tasks, *TASK_NAMES)):
        counts = summary['task_details'][task]
        lines.append(f"{TASK_LABELS[task]}成功 {counts['success']}，已完成 {counts['already_complete']}，"
                     f"跳过 {counts['skipped']}，失败 {counts['failed']}。")
        for result in summary['results']:
            outcome = result['outcomes'].get(task)
            if outcome and outcome['detail']:
                lines.append(f"账号 {result['account']} {outcome['detail']}")
    body = ('\n'.join(lines) + ("\n" + _ql_footer if _ql_footer else ""))
    if not (dry or disabled or not notify_enabled()):
        return deliver_notification(body)
    if dry:
        for line in lines:
            log('脱敏通知预演：' + line)
        return '预演已生成；禁止网络，未投递'
    return '已按任务或脚本选择策略关闭'


def deliver_notification(body):
    try:
        system_notify = injected_notifier()
        if callable(system_notify):
            success = send_system_notification(system_notify, body)
            return '已调用青龙通知' if success else '通知不可用或发送失败；保留业务退出码'
        env = {name: value for name, value in os.environ.items()
               if not name.startswith('NEWAPI_') or name == 'NEWAPI_DRY_RUN'}
        for name in ('CONFIG_URL', 'CONFIG_AUTH', 'DINGTALK_WEBHOOK', 'DINGTALK_SECRET', 'GITHUB_OUTPUT'):
            env.pop(name, None)
        token = env.pop('TELEGRAM_TOKEN', '')
        chat_id = env.pop('TELEGRAM_CHAT_ID', '')
        if token and chat_id and not (env.get('TG_BOT_TOKEN') or env.get('TG_USER_ID')):
            env.update(TG_BOT_TOKEN=token, TG_USER_ID=chat_id)
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--notify-worker'],
                                input=json.dumps({'body': body}), text=True, capture_output=True,
                                timeout=20, check=False, env=env)
        returncode = result.returncode
        if returncode == NOTIFIER_UNAVAILABLE:
            for path in notification_locations('sendNotify.js'):
                if not path.is_file():
                    continue
                try:
                    result = subprocess.run(['node', '-e', JAVASCRIPT_NOTIFIER, str(path.resolve()), TITLE],
                                            input=body, text=True, stdout=subprocess.DEVNULL,
                                            stderr=subprocess.DEVNULL, timeout=20, check=False, env=env)
                except FileNotFoundError:
                    break
                returncode = result.returncode
                if returncode != NOTIFIER_UNAVAILABLE:
                    break
        if returncode == NOTIFIER_UNAVAILABLE:
            webhook = os.environ.get('DINGTALK_WEBHOOK', '')
            if webhook:
                return send_dingtalk_notification(webhook, body)
        return '已调用青龙通知' if returncode == 0 else '通知不可用或发送失败；保留业务退出码'
    except (Exception, SystemExit):
        return '通知异常或超时；保留业务退出码'


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise TaskError('命令行参数无效；请使用 --help 核对选项')


def parse_arguments():
    parser = ArgumentParser(description=TITLE)
    parser.add_argument('--query', '--status', action='store_true', help='仅查询签到状态')
    parser.add_argument('--month', help='仅查询指定月份的签到统计，格式为 YYYY-MM')
    parser.add_argument('--only', default='', help='选择账号序号或范围，例如 1,3-4')
    parser.add_argument('--accounts-file', default='', help='显式指定本地账号文件')
    parser.add_argument('--wait-seconds', help='启用签到回读并设置等待秒数')
    parser.add_argument('--no-notify', action='store_true', help='关闭本次正式运行的通知')
    return parser.parse_args()


def select_accounts(spec, accounts):
    if not spec:
        return list(enumerate(accounts, 1))
    selected = set()
    for part in spec.split(','):
        match = re.fullmatch(r'([0-9]{1,9})(?:-([0-9]{1,9}))?', part.strip())
        if not match:
            raise TaskError('--only 仅允许逗号分隔的账号序号或范围')
        first = int(match[1])
        low, high = sorted((first, int(match[2]) if match[2] else first))
        if low < 1 or high > len(accounts):
            raise TaskError('--only 的账号序号超出配置范围')
        selected.update(range(low, high + 1))
    return [(index, account) for index, account in enumerate(accounts, 1) if index in selected]


def read_wait_seconds(value):
    try:
        seconds = float(value)
    except (ValueError, OverflowError):
        raise TaskError('回读等待时间必须是 0 到 30 秒之间的数字') from None
    if not math.isfinite(seconds) or not 0 <= seconds <= 30:
        raise TaskError('回读等待时间必须是 0 到 30 秒之间的数字')
    return seconds


def report_stats(stats, message):
    safe = {}
    for key in ('checkin_count', 'total_checkins', 'total_quota'):
        value = stats.get(key)
        number = public_amount(value)
        if number is not None:
            safe[key] = value if isinstance(value, (int, float)) else number
    if type(stats.get('checked_in_today')) is bool:
        safe['checked_in_today'] = stats['checked_in_today']
    log(message + json.dumps(safe, ensure_ascii=False))
    return safe


def history_detail(stats):
    parts = []
    if 'checked_in_today' in stats:
        parts.append('今日已签到' if stats['checked_in_today'] else '今日未签到')
    count = stats.get('checkin_count', stats.get('total_checkins'))
    if count is not None:
        parts.append(f'当月签到 {count} 天')
    if 'total_quota' in stats:
        parts.append(f"当月累计额度 {stats['total_quota']}")
    return parts


def run_account(index, ordinal, total, account, tasks, dry, query, verify, wait_seconds,
                month=None, *, stopped_sites=None, completed_accounts=None):
    if stopped_sites is None:
        stopped_sites = set()
    if completed_accounts is None:
        completed_accounts = {}
    begin = time.monotonic()
    counts = {'total': len(tasks), 'success': 0, 'alreadyComplete': 0, 'skipped': 0, 'failure': 0}
    outcomes = {}
    record = {'type': 'account', 'provider': 'newapi', 'index': index, 'label': f'账号 {index}',
              'status': 'DRY_RUN' if dry else 'QUERY', 'message': '预演通过' if dry else '查询完成',
              'http_status': 0, 'reward_amount': None, 'total_count': None, 'total_amount': None,
              'pow_used': False, 'details': []}
    log(f'----- 账号 {index}（本轮 {ordinal}/{total}） -----')
    stages = len(tasks) + 2
    stage = time.monotonic()
    if isinstance(account, TaskError):
        message = str(account)
        log(f'[1/{stages}] ❌ 参数错误：{message}；耗时 {time.monotonic()-stage:.2f}s')
        outcomes = {task: {'state': 'failure', 'detail': message} for task in tasks}
        record.update(status='CONFIG_ERROR', message=message)
    elif account is None:
        message = '已在本地配置中停用，未请求站点'
        log(f'[1/{stages}] ⏭️ {message}；耗时 {time.monotonic()-stage:.2f}s')
        outcomes = {task: {'state': 'skipped', 'detail': message} for task in tasks}
        record.update(status='DISABLED', message=message)
    elif not dry and site_key(account['url']) in stopped_sites:
        message = '服务已要求验证或限制，本轮同一站点不再请求'
        log(f'[1/{stages}] ⏭️ {message}；耗时 {time.monotonic()-stage:.2f}s')
        outcomes = {task: {'state': 'skipped', 'detail': message} for task in tasks}
        record.update(status='SERVICE_STOPPED', message=message)
    else:
        log(f'[1/{stages}] ✅ 参数核对通过；耗时 {time.monotonic()-stage:.2f}s')
        stage = time.monotonic()
        log(f'[2/{stages}] 阶段 核对官方账号身份 开始')
        client = None
        identity_error = None
        completed_tasks = set()
        if dry:
            log('⏭️ 预演跳过用户信息请求')
        else:
            client = NewAPICheckin(account)
            try:
                user = client.get_user_info()
                identity = dict(client.login_identity or {})
                identity.update((key, value) for key, value in user.items() if value not in (None, ''))
                print_identity(identity)
                uid = client.headers.get('new-api-user')
                if uid:
                    key = (site_key(account['url']), urllib.parse.urlsplit(account['url']).path, str(int(uid)))
                    completed_tasks = completed_accounts.setdefault(key, set())
                log('✅ 官方账号身份请求成功')
            except TaskError as error:
                identity_error = error
                if client.login_identity:
                    print_identity(client.login_identity)
                if error.code in STOP_CODES:
                    stopped_sites.add(site_key(account['url']))
                log(f'⚠️ 用户信息读取失败：{error}；已停止该账号')
        log(f'[2/{stages}] 阶段 核对官方账号身份 结束；耗时 {time.monotonic()-stage:.2f}s')
        for number, task in enumerate(tasks, 3):
            stage = time.monotonic()
            detail = []
            stats = {}
            plan = f'{task} {month}' if task == 'history' and month is not None else task
            log(f'[{number}/{stages}] 阶段 {plan} 开始')
            try:
                if dry:
                    state = 'skipped'
                    log(f'⏭️ DRY_RUN_OK：已核对 {plan} 执行计划；未发送请求')
                    detail.append('断网预演，未执行业务请求')
                elif identity_error:
                    raise identity_error
                elif site_key(account['url']) in stopped_sites:
                    state = 'skipped'
                    message = '服务已要求验证或限制，本轮不再请求'
                    detail.append(message)
                    log('⏭️ ' + message)
                elif task in completed_tasks:
                    state = 'skipped'
                    message = '同一站点同一账号的本项任务已确认或已发送写请求'
                    detail.append(message)
                    log('⏭️ ' + message)
                elif task == 'checkin':
                    state, data, stats = client.checkin(verify, wait_seconds)
                    state_code, message = {
                        'success': ('CLAIMED', '✅ 签到业务成功'),
                        'alreadyComplete': ('ALREADY', '☑️ 今日已签到（已核对记录）'),
                        'skipped': ('INACTIVE', '⏭️ 站点未启用签到'),
                    }[state]
                    if not any(outcome['state'] == 'failure' for outcome in outcomes.values()):
                        record.update(status=state_code, message=message, http_status=client.last_status)
                    log(message)
                    detail.append(message)
                    reward = public_amount(data.get('quota_awarded', data.get('reward')))
                    if reward is not None:
                        record['reward_amount'] = reward
                        log(f'签到奖励额度：{reward}（{quota_display(reward)}）')
                        detail.append(f'奖励额度 {reward}')
                    date = data.get('checkin_date')
                    if isinstance(date, str) and date not in SECRETS and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', date):
                        log(f'签到日期：{date}')
                        detail.append(f'签到日期 {date}')
                    if stats:
                        detail.extend(history_detail(report_stats(stats, '已核对签到状态及统计：')))
                else:
                    enabled = True
                    if query and month is None:
                        enabled, checked, stats = client.read_checkin_status(allow_legacy=client.password_checkin)
                        stats = dict(stats, checked_in_today=checked) if enabled else stats
                    else:
                        stats = history_stats(client.get_checkin_history(month))
                    if enabled:
                        state = 'success'
                        safe_stats = report_stats(stats, '✅ 月度统计读取成功：')
                        detail = history_detail(safe_stats)
                        if month is not None:
                            detail.insert(0, f'查询月份 {month}')
                        if 'total_quota' in safe_stats:
                            log(f"当月累计额度：{quota_display(numeric_text(safe_stats['total_quota']))}")
                    else:
                        state = 'skipped'
                        record.update(status='INACTIVE', message='站点未启用签到')
                        log('⏭️ 站点未启用签到')
                        detail.append('站点未启用签到')
                    if record['status'] in ('QUERY', 'INACTIVE'):
                        record['http_status'] = client.last_status
                if not dry:
                    total_count = public_amount(stats.get('checkin_count'))
                    if total_count is None:
                        total_count = public_amount(stats.get('total_checkins'))
                    total_amount = public_amount(stats.get('total_quota'))
                    if total_count is not None:
                        record['total_count'] = total_count
                    if total_amount is not None:
                        record['total_amount'] = total_amount
            except TaskError as error:
                state = 'failure'
                detail = [str(error)]
                if client and error.code in STOP_CODES:
                    stopped_sites.add(site_key(account['url']))
                record.update(status=error.code, message=str(error),
                              http_status=error.status or (client.last_status if client else 0))
                log(f'❌ {error}')
            except Exception:
                state = 'failure'
                message = '未预期响应或执行异常'
                detail = [message]
                record.update(status='API_ERROR', message=message, http_status=0)
                log(f'❌ {message}')
            if state in ('success', 'alreadyComplete') or (task == 'checkin' and client and client.claim_attempted):
                completed_tasks.add(task)
            outcomes[task] = {'state': state, 'detail': '，'.join(detail)}
            log(f'[{number}/{stages}] 阶段 {task} 结束；耗时 {time.monotonic()-stage:.2f}s')
    elapsed = round(time.monotonic() - begin, 2)
    for outcome in outcomes.values():
        counts[outcome['state']] += 1
    record['ok'] = counts['failure'] == 0
    log(f"账号 {index} 统计：总任务 {counts['total']}，成功 {counts['success']}，"
        f"已完成 {counts['alreadyComplete']}，跳过 {counts['skipped']}，失败 {counts['failure']}；耗时 {elapsed}s")
    print(json.dumps(record, ensure_ascii=False), flush=True)
    return {'account': index, 'ok': record['ok'], 'tasks': counts, 'seconds': elapsed,
            'outcomes': outcomes}, record['status']


def write_github_output(counts, total):
    path = os.environ.get('GITHUB_OUTPUT')
    if path:
        try:
            verified = counts['success'] + counts['already_complete']
            with open(path, 'a', encoding='utf-8') as output:
                output.write(f'checkin_result={verified}/{total}\n')
        except (OSError, ValueError):
            log('⚠️ GitHub Actions 汇总写入失败；保留业务退出码')


def main():
    started = time.monotonic()
    SECRETS.clear()
    dry_value = os.environ.get('NEWAPI_DRY_RUN', '0').strip().lower()
    dry = dry_value in TRUE
    valid_mode = dry or dry_value in FALSE
    log('=' * 48)
    log(TITLE + f' | 开始时间 {datetime.now():%Y-%m-%d %H:%M:%S}')
    mode = '断网预演（不证明真实签到成功）' if dry else '正式执行' if valid_mode else '配置无效'
    log('运行模式：' + mode)
    results = []
    statuses = {}
    config_error = False
    service_stopped = False
    no_notify = False
    accounts = []
    tasks = []
    configuration_start = time.monotonic()
    log('[1/1] 全局阶段：读取并核对任务配置')
    try:
        if not valid_mode:
            raise TaskError('NEWAPI_DRY_RUN 取值无效，已停止所有请求')
        args = parse_arguments()
        no_notify = args.no_notify
        if args.month is not None:
            validate_history_month(args.month)
        tasks_from_env = os.environ.get('NEWAPI_TASKS')
        read_only = args.query or args.month is not None
        tasks = ['history'] if read_only else list(dict.fromkeys(
            x.strip() for x in (','.join(TASK_NAMES) if tasks_from_env is None else tasks_from_env).split(',')
            if x.strip()))
        if not tasks or any(x not in TASK_NAMES for x in tasks):
            tasks = []
            raise TaskError('NEWAPI_TASKS 仅允许 checkin、history，至少选择一项')
        verify = args.wait_seconds is not None or os.environ.get('NEWAPI_VERIFY_CHECKIN', '').strip().lower() in TRUE
        wait_seconds = 0
        if verify and 'checkin' in tasks:
            wait_seconds = read_wait_seconds(args.wait_seconds if args.wait_seconds is not None else
                                             os.environ.get('NEWAPI_WAIT_SECONDS', '0.5'))
        shorthand = os.environ.get('NEWAPI_SHORTHAND_FORMAT', 'legacy').strip().lower()
        if shorthand not in ('legacy', 'session'):
            raise TaskError('NEWAPI_SHORTHAND_FORMAT 仅允许 legacy 或 session')
        raw_accounts = load_accounts(dry, args.accounts_file, shorthand)
        for raw in raw_accounts:
            remember_secrets(raw)
        selected = select_accounts(args.only, raw_accounts)
        for index, raw in selected:
            password_input = isinstance(raw, PasswordAccount)
            account_tasks = ['checkin'] if password_input and tasks_from_env is None and not read_only else tasks
            try:
                account = validate_account(raw)
            except TaskError as error:
                account = error
                config_error = True
            accounts.append((index, account, account_tasks))
    except TaskError as error:
        log('❌ 配置错误：' + str(error))
        service_stopped = error.code in STOP_CODES
        config_error = True
    log(f'账号数量：{len(accounts)}')
    log(f'[1/1] 全局配置阶段结束；耗时 {time.monotonic()-configuration_start:.2f}s')
    stopped_sites = set()
    completed_accounts = {}
    for ordinal, (index, account, account_tasks) in enumerate(accounts, 1):
        result, state = run_account(index, ordinal, len(accounts), account, account_tasks, dry,
                                    args.query, verify, wait_seconds, args.month,
                                    stopped_sites=stopped_sites, completed_accounts=completed_accounts)
        results.append(result)
        statuses[state] = statuses.get(state, 0) + 1

    failed = sum(not result['ok'] for result in results)
    disabled_count = statuses.get('DISABLED', 0)
    verified_accounts = sum(result['ok'] and bool(result['tasks']['success'] or
                            result['tasks']['alreadyComplete']) for result in results)
    no_verified_result = not dry and not verified_accounts and not failed and not config_error
    code = int(config_error or failed > 0 or no_verified_result)
    status = ('configuration-error' if config_error else 'partial-failure' if failed and failed < len(results)
              else 'failure' if failed else 'dry-run' if dry else 'skipped' if no_verified_result else 'success')
    aggregate = {key: sum(result['tasks'][key] for result in results)
                 for key in ('total', 'success', 'alreadyComplete', 'skipped', 'failure')}
    task_details = {task: dict.fromkeys(OUTCOME_FIELDS.values(), 0) for task in TASK_NAMES}
    for result in results:
        for task, outcome in result['outcomes'].items():
            task_details[task][OUTCOME_FIELDS[outcome['state']]] += 1
    if valid_mode and not dry and 'checkin' in tasks:
        write_github_output(task_details['checkin'], len(results))
    summary = {'applicationKey': 'newapi', 'status': status, 'dryRun': dry, 'accounts': len(results),
               'success': verified_accounts, 'failed': failed,
               'skippedAccounts': disabled_count if dry else len(results) - failed - verified_accounts,
               'dryRunAccounts': len(results) - failed - disabled_count if dry else 0,
               'configurationError': config_error, 'tasks': aggregate, 'task_details': task_details,
               'results': results, 'exitCode': code}
    _ql_run_footer, _ = random_text(dry_run=dry or service_stopped or bool(stopped_sites), timeout=3.0)
    summary['notification'] = notify(summary, dry, no_notify or not valid_mode, tasks, _ql_footer=_ql_run_footer)
    legacy = {'type': 'SUMMARY', 'provider': 'newapi', 'ok': code == 0, 'accounts': len(results),
              'failed': failed, 'status_counts': statuses}
    for key in ('claimed', 'already', 'query', 'inactive', 'manual_required'):
        legacy[key] = statuses.get(key.upper(), 0)
    if config_error and not results:
        legacy['error'] = '任务配置无效'
    print(json.dumps(legacy, ensure_ascii=False), flush=True)
    summary['seconds'] = round(time.monotonic() - started, 2)
    summary['finishTime'] = datetime.now().isoformat(timespec='seconds')
    log('-' * 48)
    log(f"账号结果：总数 {len(results)}，成功 {summary['success']}，跳过 {summary['skippedAccounts']}，"
        f"失败 {failed}，预演通过 {summary['dryRunAccounts']}")
    log('子任务统计：' + json.dumps(aggregate, ensure_ascii=False))
    for task, counts in task_details.items():
        log(f"{TASK_LABELS[task]}统计：成功 {counts['success']}，已完成 {counts['already_complete']}，"
            f"跳过 {counts['skipped']}，失败 {counts['failed']}")
    log(f"通知状态：{summary['notification']}")
    log(f"总耗时 {summary['seconds']}s；完成时间 {summary['finishTime']}；最终状态 {status}")
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')), flush=True)
    print(_ql_run_footer, flush=True)
    return code


if __name__ == '__main__':
    if sys.argv[1:] == ['--notify-worker']:
        sys.exit(notification_worker())
    sys.exit(main())
