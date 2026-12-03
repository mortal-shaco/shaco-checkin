#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 中国移动签到有礼
# cron: 29 10 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 签到,豆苗登录与活动查询,豆苗签到,豆苗浏览与分享,豆苗阳光领取,豆苗阳光值查询,App 签到状态查询,App 签到,App 累计奖励
"""中国移动微信签到、移动爱购豆苗和 App 签到；使用 Python 3 标准库。

来源：jian1098/cmcc_auto_checkin / cmcc_auto.py
微信来源提交：0a568c516ea675fdd928289c5e65d7ef46bb684e，许可 MIT。
App 来源提交：151eaf8e4ad10291b57bee9224ca10de23171466，许可 MIT。
App 活动接口沿用上游对 cmcc-auto-checkin 项目的移植与归属。
提供的原始文件没有额外版权或许可证正文；保留原作者归属。
豆苗活动来源：yuriyoung997/cmcc-auto-signin / cmcc_doumi.py
上游提交：9990567c2e00b8cadfef730e89ceccfd889aa827，许可 MIT。

CMCC_COOKIE 必填：在微信打开中国移动官方“签到有礼”并登录，使用本人
授权的浏览器开发者工具或 HTTPS 抓包工具，找到 wx.10086.cn 的
/qwhdhub/api/mark/do/mark 请求，复制完整 Cookie 请求头值（不含 Cookie:）。
每个非空行一个账号，Cookie 内的分号、&、@ 原样保留；不要分享凭据。
CMCC_DRY_RUN=1：只验证配置并模拟执行，不联网、不写结果文件、不发送通知。
FEISHU_WEBHOOK 可选：飞书自定义机器人 HTTPS Webhook；沿用原版无需签名的
卡片推送接口，不支持需要签名的机器人。地址作为秘密保存，不输出。
RESULT_FILE 可选：指定本机摘要文件；仅显式配置时覆盖写入，请使用专用文件。
QINGLONG_NOTIFY=auto|1|0：自动选择、强制开启或关闭青龙通知；auto 默认选择
本任务，QINGLONG_NOTIFY_SCRIPTS 设置后替换选择列表，支持目录相对路径、
文件名、通配符或目录编号，逗号/分号/空白分隔，空串禁用全部。
QINGLONG_NOTIFY_DIR 可选：青龙 notify.py 或 sendNotify.js 所在目录。
沿用发布时刻，每天北京时间 10:29。CMCC_TASKS 默认 sign，doumi 只执行豆苗，
both 执行微信和豆苗，app 只执行 App，all 按微信、豆苗、App 的顺序执行。
豆苗凭据 CMCC_APP_TOKEN 来自本人中国移动 App 的 appTokenLogin 请求体 token
字段，每个非空行一个完整值。命令行 --config 可显式读取单个上游配置的 app_token。
豆苗模式会签到和领取待领阳光值；CMCC_DOUMI_REPORT_TASKS=1 才上报浏览与
分享任务，--no-tasks 可关闭上报。CMCC_DOUMI_QUERY_ONLY=1 只查询活动。
App 签到的 CMCC_ACCOUNTS 每个非空行填写一个 appTokenLogin 请求体 JSON 对象，
须含 token 与 userCheckId，也接受 app_token 与 phone。也兼容单个对象、数组、
含 accounts 数组的对象及显式配置文件。App 单独模式兼容 CMCC_APP_TOKEN 与
CMCC_PHONE 组合。CMCC_APP_QUERY_ONLY=1 只查 App 状态；显式设置
CMCC_APP_CLAIM_AWARDS=1 或 --claim 才领取 App 奖励，--no-claim 可关闭。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = '中国移动签到有礼'
_QL_LOG_MODE_VARS = ('CMCC_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('',), ('accounts',))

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
import asyncio
import builtins
import contextlib
from datetime import datetime, timedelta, timezone
import fnmatch
from http.client import HTTPException
from http.cookiejar import CookieJar
import inspect
import json
import os
from pathlib import Path
import random
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

TITLE = '中国移动签到有礼'
CATALOG_ID = 'c4106d0130339343'
SIGN_URL = 'https://wx.10086.cn/qwhdhub/api/mark/do/mark'
TIMEOUT = 15
MAX_BYTES = 131072
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
WECHAT_TASKS = ('签到',)
DOUMI_TASKS = (
    '豆苗登录与活动查询', '豆苗签到', '豆苗浏览与分享', '豆苗阳光领取', '豆苗阳光值查询',
)
APP_TASKS = ('App 签到状态查询', 'App 签到', 'App 累计奖励')
TASKS = WECHAT_TASKS + DOUMI_TASKS + APP_TASKS
CAMPAIGN_TASKS = {'sign': WECHAT_TASKS, 'doumi': DOUMI_TASKS, 'app': APP_TASKS}
OUTCOMES = ('success', 'already_complete', 'skipped', 'failed')
OUTCOME_ICONS = dict(zip(OUTCOMES, ('✅', '☑️', '⏭️', '❌')))


def stamp():
    return time.strftime('%Y-%m-%d %H:%M:%S')


def log(message):
    _ql_log_print('[%s] %s' % (time.strftime('%H:%M:%S'), message), flush=True)


def load_cookies(raw):
    return [line.strip() for line in raw.splitlines() if line.strip()]


def account_secrets(*credentials):
    secrets = set(filter(None, credentials))
    for credential in credentials:
        secrets.update(
            part.split('=', 1)[1].strip().strip('"')
            for part in credential.split(';') if '=' in part
        )
    secrets.discard('')
    return sorted(secrets, key=len, reverse=True)


def safe_text(value, secrets):
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        return ''
    text = str(value)
    for secret in secrets:
        if len(secret) >= 4:
            text = text.replace(secret, '[已脱敏]')
        else:
            text = re.sub(r'(?<!\w)' + re.escape(secret) + r'(?!\w)', '[已脱敏]', text)
    text = re.sub(
        r'(?i)\b[\w-]*(?:cookie|token|session[ _-]?id|session|authorization|device[ _-]?id|'
        r'phone|mobile|signature|ticket|imei|imsi|oaid|android[ _-]?id|jsid|jwt|\bsid)[\w-]*\s*[:=]\s*'
        r'(?:bearer\s+)?[^\s;,]+', '[已脱敏]', text,
    )
    text = re.sub(r'(?i)\bBearer\s+\S+', '[已脱敏]', text)
    text = re.sub(r'(?<!\d)(?:\+?86[- ]?)?1[3-9]\d(?:\d{4}|\*{4})\d{4}(?!\d)', '[手机号已隐藏]', text)
    return ''.join(c for c in text if c.isprintable())


def log_identities(body, secrets):
    data = body.get('data')
    profiles = (data.get('userinfo'), data.get('userInfo')) if isinstance(data, dict) else ()
    seen = set()
    for obj in (body, data, *profiles):
        if not isinstance(obj, dict):
            continue
        for field in ('nickname', 'nickName', 'username', 'userName', 'displayName', 'publicUid', 'uid'):
            identity = safe_text(obj.get(field), secrets)
            if identity and identity not in seen:
                log('官方账号身份：%s' % identity)
                seen.add(identity)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def https_opener(*handlers):
    # 登录态绝不转发到跳转地址；证书校验始终开启。
    return urllib.request.build_opener(
        NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context()), *handlers,
    )


def post_json(url, headers, payload=None, *, opener=None, attempts=3, timeout=TIMEOUT):
    if opener is None:
        opener = https_opener()
    data = json.dumps(payload or {}, ensure_ascii=False).encode('utf-8')
    for attempt in range(1, attempts + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=headers, method='POST')
            with opener.open(req, timeout=timeout) as resp:
                content = resp.read(MAX_BYTES + 1)
                if len(content) > MAX_BYTES:
                    return resp.status, None, '响应超出大小限制'
                try:
                    body = json.loads(content.decode('utf-8'))
                except (ValueError, UnicodeError):
                    return resp.status, None, '响应不是有效 JSON'
                if not isinstance(body, dict):
                    return resp.status, None, '响应结构异常'
                return resp.status, body, ''
        except urllib.error.HTTPError as exc:
            status = exc.code
            exc.close()
            if status < 500 or attempt == attempts:
                return status, None, 'HTTP 请求失败'
            log('请求返回 HTTP %d，准备第 %d 次尝试' % (status, attempt + 1))
        except (OSError, ValueError, HTTPException):
            if attempt == attempts:
                return -1, None, '网络或请求异常'
            log('网络或请求异常，准备第 %d 次尝试' % (attempt + 1))
        time.sleep(attempt * 2)
    return -1, None, '重试耗尽'


def sign_headers(cookie):
    return {
        'Cookie': cookie,
        'Content-Type': 'application/json',
        'User-Agent': ('Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 '
                       '(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36 MicroMessenger/8.0.47'),
        'Referer': 'https://wx.10086.cn/',
        'Origin': 'https://wx.10086.cn',
    }


def do_sign(cookie, secrets):
    status, body, error = post_json(SIGN_URL, sign_headers(cookie))
    if status != 200 or body is None:
        return 'failed', '%s（HTTP %s）' % (error or '请求失败', status)
    data = body.get('data')
    data = data if isinstance(data, dict) else {}
    log_identities(body, secrets)
    if body.get('success') is True:
        cat = data.get('categoryOverview')
        cat = cat if isinstance(cat, dict) else {}
        prize = safe_text(data.get('prizeName'), secrets) or '未返回奖品'
        total = (safe_text(cat.get('valueDesc'), secrets)
                 or (safe_text(cat.get('totalValue'), secrets) + safe_text(cat.get('unit'), secrets))
                 or '未返回累计')
        return 'success', '签到成功，获得「%s」，本月累计 %s' % (prize, total)
    if body.get('code') == 'TODAY_MARKED':
        return 'already_complete', '今日已签到（官方重复签到状态）'
    if body.get('code') == 'ALL_MARKED':
        return 'failed', '官方返回 ALL_MARKED，名额领完不能证明本账号今日签到成功'
    # 未知 code/msg 可能回显凭据，不输出原始响应或业务消息。
    return 'failed', '官方未确认签到成功；请检查本人登录状态或接口契约'


COC = 'https://dev.coc.10086.cn'
PAGE_SLUG = '2026dmycj'
ACTIVITY_ID = 17692
SIGN_TASK_ID = 3115
CH_ACTIVITY = 'P00000050508'
CH_TASK = 'P00000153856'
CREDITS_API = '/coc3/coc3-market-activity/api/activity/slgCredits/'
TASK_API = '/coc3/coc3-market-activity/cmpp-manage/task/'
ALREADY_SIGNED = re.compile(
    r'(?:您)?(?:今日|今天)(?:已经|已)签到(?:过|成功)?[！!。.]?|请勿重复签到[！!。.]?'
)


class StepError(Exception):
    """可显示且由脚本定义的错误。"""


class DoumiSession:
    def __init__(self, ticket, secrets):
        self.ticket = ticket
        self.secrets = secrets
        self.opener = https_opener(
            urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(CookieJar()),
        )
        self.headers = {
            'User-Agent': ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) '
                           'AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148/wkwebview '
                           'leadeon/12.5.2/CMCCIT'),
            'Accept': 'application/json, text/plain, */*',
            'Content-Type': 'application/json;charset=utf-8',
            'Origin': COC,
            'Referer': f'{COC}/coc3/canvas/rightsmarket-h5-canvas/online/{PAGE_SLUG}',
        }

    def call(self, path, payload, *, read_only=False):
        status, reply, error = post_json(
            COC + path, self.headers, payload, opener=self.opener,
            attempts=2 if read_only else 1, timeout=25,
        )
        if status != 200 or reply is None:
            raise StepError('%s（HTTP %s）' % (error or '请求失败', status))
        return reply

    def login(self):
        reply = self.call('/coc3/gr/login/ssoRights/userLoginV2', {
            'ticket': self.ticket, 'jsid': self.ticket, 'ticketType': 11,
            'businessType': 'RIGHTS_MARKET',
            **dict.fromkeys(('wxoaType', 'm1', 'm2', 's1', 's2', 'from'), ''),
        })
        data = reply.get('data')
        phone_token = data.get('token') if isinstance(data, dict) else None
        if not zero_code(reply.get('code')) or not valid_credential(phone_token):
            raise StepError('豆苗登录未获确认，请更新本人 App 票据或检查活动是否开放')
        self.headers['phone'] = phone_token
        self.secrets = account_secrets(*self.secrets, phone_token)
        log_identities(reply, self.secrets)

    def growth(self):
        reply = self.call(CREDITS_API + 'queryGrowthValue', {'activityId': ACTIVITY_ID}, read_only=True)
        data = checked_data(reply, dict, '阳光值查询')
        log_identities(reply, self.secrets)
        value = data.get('growthValue')
        if (not isinstance(value, bool) and isinstance(value, (int, str))
                and re.fullmatch(r'[0-9]{1,18}', str(value))
                and safe_text(str(int(value)), self.secrets) == str(int(value))):
            return int(value)
        raise StepError('官方未返回可核对的阳光值')

    def home(self):
        reply = self.call(CREDITS_API + 'getSlgCreditsHomePage', {'activityId': ACTIVITY_ID}, read_only=True)
        data = checked_data(reply, dict, '豆苗活动首页')
        log_identities(reply, self.secrets)
        if not {'slgTaskListId', 'unreceivedCreditsVOList'}.intersection(data):
            raise StepError('活动首页缺少任务列表和待领取字段')
        pending = data.get('unreceivedCreditsVOList')
        if pending is not None and not isinstance(pending, list):
            raise StepError('待领取列表格式异常')
        return data.get('slgTaskListId') or 55, pending or []

    def sign(self):
        info = self.call(TASK_API + 'getTaskSignInfo', {
            'taskId': SIGN_TASK_ID, 'needQyCredits': 1, 'needLimit': 0,
        }, read_only=True)
        if not zero_code(info.get('resultCode', info.get('code'))):
            raise StepError('豆苗签到状态查询未获官方确认')
        jsessionid = re.search(r'(?:^|;\s*)JSESSIONID=([^;]+)', self.ticket)
        reply = self.call(TASK_API + 'accumulateSign', {
            'taskId': SIGN_TASK_ID, 'channelCode': CH_ACTIVITY, 'needLimit': 0,
            'wtAc': CH_ACTIVITY + '_', 'wtAcId': jsessionid.group(1) if jsessionid else '',
        })
        data = reply.get('data')
        if zero_code(reply.get('resultCode', reply.get('code'))) and isinstance(data, list) and data:
            if all(isinstance(award, dict) and award for award in data):
                names = [safe_text(award.get('awardName'), self.secrets) for award in data]
                return 'success', '豆苗签到成功，奖励 %s' % ('、'.join(filter(None, names)) or '已获确认')
        if any(isinstance(value, str) and ALREADY_SIGNED.fullmatch(value.strip())
               for value in (reply.get('msg'), reply.get('message'), data)):
            return 'already_complete', '豆苗今日已签到（官方重复签到提示）'
        raise StepError('官方未确认豆苗签到完成')

    def report_tasks(self, task_list_id, preview=False):
        if not valid_id(task_list_id):
            raise StepError('活动任务列表编号格式异常')
        reply = self.call(TASK_API + 'getGrowthTaskList', {'taskListId': task_list_id}, read_only=True)
        tasks = checked_data(reply, list, '豆苗任务列表')
        if not tasks:
            yield 'success' if preview else 'skipped', '官方任务列表为空'
        for index, task in enumerate(tasks, 1):
            if not isinstance(task, dict) or isinstance(task.get('taskType'), bool):
                yield 'failed', f'任务 {index} 格式异常'
                continue
            name = safe_text(task.get('taskName'), self.secrets) or f'任务 {index}'
            kind = str(task.get('taskType'))
            if str(task.get('isFinish')) == '1':
                yield 'success' if preview else 'already_complete', f'{name}：官方标记已完成'
                continue
            if kind not in ('1', '2'):
                yield 'skipped', f'{name}：付费、真实操作或未支持类型'
                continue
            if not valid_id(task.get('taskId')) or str(task.get('isFinish')) != '0':
                yield 'failed', f'{name}：任务编号或完成状态无法核对'
                continue
            action = '浏览' if kind == '1' else '分享'
            if preview:
                yield 'success', f'{name}：{action}待办'
                continue
            try:
                self.report_action(task, action)
            except StepError as error:
                yield 'failed', f'{action} {name}：{error}'
            else:
                yield 'success', f'{action} {name}：官方确认上报'
            time.sleep(random.uniform(1.2, 2.5))

    def report_action(self, task, action):
        slug = PAGE_SLUG
        channel = CH_ACTIVITY
        endpoint = 'share'
        if action == '浏览':
            redirect = task.get('unfinishRedirectUrl')
            match = re.search(r'/online/([A-Za-z0-9_-]+)(?=[?/#]|$)', redirect or '') if isinstance(redirect, str) else None
            slug = match.group(1) if match else PAGE_SLUG
            channel, endpoint = CH_TASK, 'visit'
        payload = {'channelCode': channel, 'visitUrl': slug, 'taskId': task['taskId']}
        for attempt in range(2):
            reply = self.call(TASK_API + endpoint, payload)
            if zero_code(reply.get('resultCode')) and reply.get('data') is None:
                return
            if attempt or not any(isinstance(value, str) and '频繁' in value
                                  for value in (reply.get('data'), reply.get('msg'))):
                break
            time.sleep(3)
        raise StepError('官方未确认任务上报完成')

    def claim(self):
        _, pending = self.home()  # 签到或上报可产生新的待领取记录。
        if not pending:
            yield 'already_complete', '官方列表没有待领取阳光值'
        seen = set()
        for index, entry in enumerate(pending, 1):
            record_id = entry.get('recordId') if isinstance(entry, dict) else None
            if not valid_id(record_id):
                yield 'failed', f'记录 {index} 缺少有效领取编号'
                continue
            if str(record_id) in seen:
                yield 'skipped', f'记录 {index} 在本轮列表中重复'
                continue
            seen.add(str(record_id))
            try:
                reply = self.call(CREDITS_API + 'getGrowthBubble', {
                    'activityId': ACTIVITY_ID, 'creditsRecordId': record_id,
                    'referer': PAGE_SLUG, 'channelNo': CH_ACTIVITY,
                })
                if not zero_code(reply.get('resultCode')):
                    raise StepError('官方未确认领取完成')
            except StepError as error:
                yield 'failed', f'记录 {index}：{error}'
            else:
                name = safe_text(entry.get('showName'), self.secrets) or f'记录 {index}'
                amount = safe_text(entry.get('showNum'), self.secrets)
                yield 'success', f'已领取 {name}' + (f'，阳光值 {amount}' if amount else '')
            time.sleep(random.uniform(0.6, 1.2))


def valid_credential(value):
    return isinstance(value, str) and bool(value) and all(32 <= ord(c) < 127 for c in value)


def valid_id(value):
    return type(value) in (str, int) and bool(re.fullmatch(r'[A-Za-z0-9_-]{1,128}', str(value)))


def zero_code(value):
    return type(value) in (int, str) and str(value) == '0'


def checked_data(reply, data_type, label):
    data = reply.get('data')
    if not zero_code(reply.get('resultCode', reply.get('code'))) or not isinstance(data, data_type):
        raise StepError(f'{label}未获官方确认或响应结构异常')
    return data


APP_BASE = 'https://wx.10086.cn'
APP_MARK = APP_BASE + '/qwhdhub/api/mark/mark31/'
APP_UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) '
          'AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148/wkwebview leadeon/12.5.2/CMCCIT')


def capture_value(config, name, capture_key):
    value = config.get(name)
    return config.get(capture_key) if value is None or value == '' else value


class AppAccount:
    def __init__(self, config):
        if not isinstance(config, dict):
            raise StepError('App 账号须为 JSON 对象')
        self.ticket = capture_value(config, 'app_token', 'token')
        phone = config.get('phone')
        if phone is None or phone == '':
            check_id = config.get('userCheckId')
            if type(check_id) in (str, int) and re.fullmatch(r'(?:0[xX])?[a-fA-F0-9]{1,16}', str(check_id)):
                phone = int(str(check_id), 16)
        if not valid_credential(self.ticket) or not self.ticket.strip():
            raise StepError('App 账号缺少有效 token 或 app_token')
        if type(phone) not in (str, int) or not re.fullmatch(r'1[0-9]{10}', str(phone)):
            raise StepError('App 账号缺少有效 userCheckId 或 phone')
        self.phone = str(phone)
        self.region = {
            'provinceCode': self.field(config, 'province_code', 'provinceCode', os.getenv('CMCC_PROVINCE_CODE', '731')),
            'cityCode': self.field(config, 'city_code', 'cityCode', os.getenv('CMCC_CITY_CODE', '0731')),
            'carrierOperator': self.field(config, 'carrier_operator', 'carrierOperator',
                                          os.getenv('CMCC_CARRIER_OPERATOR', '002')),
            'appVersionCode': self.field(config, 'app_version_code', 'appVersionCode',
                                         os.getenv('CMCC_APP_VERSION_CODE', '12.5.2')),
        }
        activity = self.field(config, 'activity_id', 'activityId', os.getenv('CMCC_ACTIVITY_ID', '1021122301'))
        channel = self.field(config, 'channel_id', 'channelId', os.getenv('CMCC_CHANNEL_ID', 'P00000109876'))
        self.activity_url = f'{APP_BASE}/qwhdhub/qwhdmark/{activity}?channelId={channel}'

    @staticmethod
    def field(config, name, capture_key, default):
        value = capture_value(config, name, capture_key)
        if value is None or value == '':
            value = default
        if type(value) not in (str, int) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', str(value)) or value in ('.', '..'):
            raise StepError(f'App 账号的 {name} 字段格式错误')
        return str(value)

    def secrets(self):
        return self.ticket, self.phone, format(int(self.phone), 'x')


def parse_app_accounts(raw):
    try:
        data = json.loads(raw)
    except ValueError:
        # 单行错误交给对应账号处理，其他有效行仍可继续。
        rows = []
        for line in load_cookies(raw):
            try:
                rows.append(json.loads(line))
            except ValueError:
                rows.append(None)
        return rows
    if isinstance(data, dict) and 'accounts' in data:
        data = data['accounts']
        if not isinstance(data, list):
            return [None]
    return data if isinstance(data, list) else [data]


def load_app_accounts(config_path, app_only):
    if config_path is not None:
        try:
            with open(config_path, 'rb') as handle:
                content = handle.read(MAX_BYTES + 1)
            if len(content) <= MAX_BYTES:
                return parse_app_accounts(content.decode('utf-8-sig'))
        except (OSError, ValueError):
            pass
        raise StepError('App 配置文件无法读取、编码不正确或超出大小限制')
    raw = os.getenv('CMCC_ACCOUNTS', '')
    if raw.strip():
        return parse_app_accounts(raw)
    if app_only and (os.getenv('CMCC_PHONE') or os.getenv('CMCC_APP_TOKEN')):
        return [{'app_token': os.getenv('CMCC_APP_TOKEN', '').strip(), 'phone': os.getenv('CMCC_PHONE', '').strip()}]
    return []


def official_activity_url(value):
    if not isinstance(value, str) or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value):
        return False
    try:
        parts = urllib.parse.urlsplit(value)
    except ValueError:
        return False
    return (parts.scheme == 'https' and parts.netloc in ('wx.10086.cn', 'wx.10086.cn:443')
            and parts.path.startswith('/qwhdhub/') and not parts.fragment)


class AppSession:
    def __init__(self, account, secrets):
        self.account = account
        self.secrets = secrets
        self.cookies = CookieJar()
        self.opener = https_opener(
            urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(self.cookies),
        )
        self.headers = {'User-Agent': APP_UA, 'Accept-Language': 'zh-CN,zh-Hans;q=0.9'}

    def login(self):
        self.cookies.clear()
        query = urllib.parse.urlencode({'dlwmh': 'true', 'actUrl': self.account.activity_url})
        entry = APP_BASE + '/qwhdsso/login?' + query
        try:
            page = self.get_page(entry)
        except urllib.error.URLError as error:
            if isinstance(error.reason, ssl.SSLCertVerificationError):
                raise StepError('App 登录页证书校验失败') from None
            if isinstance(error.reason, ssl.SSLError):
                raise StepError('App 登录页 TLS 握手失败') from None
            raise StepError('App 登录页网络请求失败') from None
        match = re.search(r"""loginPath\s*=\s*['"](/appTokenLogin\?[^'"<>\s]+)['"]""", page)
        if not match:
            raise StepError('官方 App 登录页未提供有效的会话入口')
        login_path = match.group(1)
        sids = urllib.parse.parse_qs(urllib.parse.urlsplit(login_path).query).get('sid')
        if not sids:
            raise StepError('官方 App 登录页未提供有效的会话入口')
        self.secrets = account_secrets(*self.secrets, *sids)
        payload = {
            **self.account.region, 'userCheckId': format(int(self.account.phone), 'x'),
            'took': random.randint(120, 900), 'jwtToken': None, 'token': self.account.ticket,
        }
        status, body, error = post_json(
            APP_BASE + '/qwhdsso' + login_path, {**self.headers, 'Content-Type': 'application/json'},
            payload, opener=self.opener, attempts=1, timeout=30,
        )
        if status != 200 or body is None:
            raise StepError(f'App 登录未完成（{error or "请求失败"}，HTTP {status}）')
        data = body.get('data')
        if body.get('code') != 'SUCCESS' or not isinstance(data, dict):
            raise StepError('官方未确认 App 登录，请检查本人票据和地区配置')
        url = data.get('url')
        if not official_activity_url(url):
            raise StepError('App 登录未返回有效的官方活动地址')
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        tokens = [data.get('jwt'), *(value for values in query.values() for value in values)]
        self.secrets = account_secrets(*self.secrets, url, *(token for token in tokens if isinstance(token, str)))
        try:
            self.get_page(url, entry_only=True)
        except urllib.error.URLError:
            raise StepError('App 活动页网络请求失败') from None
        session = [cookie.value for cookie in self.cookies
                   if cookie.name == 'QWHD_SESSION_TOKEN' and cookie.value and not cookie.is_expired()]
        if not session:
            raise StepError('官网未签发 App 签到会话')
        self.secrets = account_secrets(*self.secrets, *session)
        log_identities(body, self.secrets)
        self.api_headers = {
            **self.headers, 'Accept': '*/*', 'Content-Type': 'application/json;charset=UTF-8',
            'Origin': APP_BASE, 'Referer': url, 'Login-Check': '1', 'X-Requested-With': 'XMLHttpRequest',
        }

    def get_page(self, url, *, entry_only=False):
        req = urllib.request.Request(url, headers=self.headers, method='GET')
        try:
            with self.opener.open(req, timeout=30) as response:
                if entry_only:
                    return ''
                content = response.read(MAX_BYTES + 1)
        except urllib.error.HTTPError as error:
            error.close()
            if entry_only and error.code in (301, 302, 303, 307, 308):
                return ''  # Cookie 已由处理器接收，禁止跟随跳转。
            raise StepError(f'App 页面请求失败（HTTP {error.code}）') from None
        except urllib.error.URLError:
            raise
        except (OSError, HTTPException, ValueError):
            raise StepError('App 页面请求失败') from None
        if len(content) > MAX_BYTES:
            raise StepError('App 登录页超出响应大小限制')
        return content.decode('utf-8', errors='replace')

    def call(self, endpoint, payload, *, read_only=False):
        return post_json(APP_MARK + endpoint, self.api_headers, payload, opener=self.opener,
                         attempts=2 if read_only else 1, timeout=30)

    def status(self):
        for attempt in (1, 2):
            status, body, error = self.call('markstatus', {}, read_only=True)
            if status == 200 and body is not None and body.get('code') == 'SUCCESS':
                data = body.get('data')
                if not isinstance(data, dict) or not isinstance(data.get('markstatus'), list):
                    raise StepError('官方 App 签到状态格式异常')
                log_identities(body, self.secrets)
                return data
            if attempt == 1 and (status in (401, 403) or status == 200 and body is not None):
                log('App 签到状态未获确认，重新建立会话后查询一次')
                self.login()
                continue
            raise StepError(f'App 签到状态未获官方确认（{error or "业务校验失败"}，HTTP {status}）')

    def sign(self, today):
        status, body, error = self.call('domark', {'date': today})
        if status != 200 or body is None:
            raise StepError(f'App 签到请求失败（{error or "请求失败"}，HTTP {status}）')
        log_identities(body, self.secrets)
        if 'HAVE_MARKED' in (body.get('code'), body.get('status')):
            return 'already_complete', 'App 今日已签到（官方重复签到状态）'
        if body.get('code') != 'SUCCESS':
            raise StepError('官方未确认 App 签到成功')
        data = body.get('data')
        prize = data.get('markPrize') if isinstance(data, dict) else None
        prize_name = safe_text(prize.get('name'), self.secrets) if isinstance(prize, dict) else ''
        if prize_name:
            return 'success', f'App 签到成功，获得「{prize_name}」' + self.prize_amount(prize)
        if body.get('status') == 'PRIZE_NO_CONFIG':
            return 'success', 'App 签到成功，今日无单日奖品'
        return 'success', 'App 签到成功，官方未返回奖品名称'

    def claim(self, chances):
        if not isinstance(chances, list):
            raise StepError('官方未返回可核对的 App 待领取奖励列表')
        if not chances:
            yield 'already_complete', '官方列表没有待领取 App 累计奖励'
        seen = set()
        for index, chance in enumerate(chances, 1):
            item = chance.get('id') if isinstance(chance, dict) else None
            if not valid_id(item):
                yield 'failed', f'App 奖励 {index} 缺少有效编号'
                continue
            if str(item) in seen:
                yield 'skipped', f'App 奖励 {index} 在本轮列表中重复'
                continue
            if seen:
                time.sleep(random.uniform(1, 2))
            seen.add(str(item))
            status, body, _ = self.call('taskAward/' + str(item), {})
            data = body.get('data') if body else None
            prize = data.get('prizeName') if isinstance(data, dict) else None
            if (status != 200 or not isinstance(prize, str) or not prize.strip()
                    or body.get('success') is False or body.get('code') not in (None, 'SUCCESS')):
                yield 'failed', f'官方未确认 App 奖励 {index} 领取成功（HTTP {status}）'
                continue
            log_identities(body, self.secrets)
            name = safe_text(prize, self.secrets) or '官方已确认'
            yield 'success', f'已领取 App 奖励「{name}」' + self.prize_amount(data)

    def prize_amount(self, data):
        amount = safe_text(data.get('prizeValue'), self.secrets)
        category = data.get('prizeCategory')
        unit = 'MB' if category == 'FLOW' else '元' if category == 'FEE' else ''
        return f'（{amount}{unit}）' if amount else ''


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


def push_feishu(webhook, sections, overall_ok, footer=''):
    parsed = urllib.parse.urlsplit(webhook)
    if (parsed.scheme != 'https' or parsed.hostname != 'open.feishu.cn'
            or parsed.username or parsed.password or parsed.port not in (None, 443)
            or not parsed.path.startswith('/open-apis/bot/v2/hook/')):
        return False
    lines = ['**%s**\n%s' % (name, line.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))
             for name, line in sections]
    if footer:
        lines.append(footer.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))
    payload = {'msg_type': 'interactive', 'card': {
        'config': {'wide_screen_mode': True},
        'header': {'template': 'green' if overall_ok else 'red',
                   'title': {'tag': 'plain_text', 'content': TITLE + (' · 成功' if overall_ok else ' · 有失败项')}},
        'elements': [{'tag': 'div', 'text': {'tag': 'lark_md', 'content': '\n\n'.join(lines)}}]}}
    status, body, _ = post_json(webhook, {'Content-Type': 'application/json'}, payload, attempts=1)
    return status == 200 and isinstance(body, dict) and type(body.get('code')) is int and body['code'] == 0


def notification_selected():
    mode = os.environ.get('QINGLONG_NOTIFY', 'auto').strip().lower()
    if mode in FALSE:
        return False
    if mode in TRUE:
        return True
    if 'QINGLONG_NOTIFY_SCRIPTS' not in os.environ:
        return True
    selectors = re.split(r'[,;\s]+', os.environ['QINGLONG_NOTIFY_SCRIPTS'].strip())
    path = Path(__file__).as_posix()
    names = {CATALOG_ID, Path(__file__).name, 'cmcc_auto.py', 'scripts/cmcc_auto.py', 'candidate.py', path}
    if '/scripts/' in path:
        names.add(path.split('/scripts/', 1)[1])
    return any(s and any(fnmatch.fnmatchcase(n, s) for n in names) for s in selectors)


def call_system_notify(send, title, body):
    choices = [(({'title': title, 'content': body},), {}), ((title, body), {}), ((), {'title': title, 'content': body})]
    try:
        signature = inspect.signature(send)
    except (TypeError, ValueError):
        args, kwargs = choices[0]
    else:
        for args, kwargs in choices:
            try:
                signature.bind(*args, **kwargs)
            except TypeError:
                continue
            break
        else:
            return False
    result = send(*args, **kwargs)
    if inspect.isawaitable(result):
        async def wait_result():
            return await asyncio.wait_for(result, timeout=25)
        result = asyncio.run(wait_result())
    return result is not False and (not isinstance(result, dict) or result.get('code', 200) in (0, 200))


# 仅在适配器尚不可调用时继续查找，避免一次运行发出重复通知。
NOTIFY_CODE = r'''
import importlib, importlib.util, pathlib, runpy, sys
kind, path, title, body = sys.argv[1:]
if kind == 'system':
    sys.path.insert(0, str(pathlib.Path(path).parent))
    for name in ('QLAPI', 'ql'):
        try:
            module = importlib.import_module(name)
        except ImportError:
            continue
        api = getattr(module, 'QLAPI', module)
        send = getattr(api, 'systemNotify', None)
        if callable(send):
            call = runpy.run_path(path)['call_system_notify']
            sys.exit(0 if call(send, title, body) else 1)
    sys.exit(75)
try:
    if path:
        sys.path.insert(0, str(pathlib.Path(path).parent))
        spec = importlib.util.spec_from_file_location('ql_notify_adapter', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    else:
        module = importlib.import_module('notify')
except ImportError:
    sys.exit(75)
send = getattr(module, 'send', None)
if not callable(send):
    sys.exit(75)
sys.exit(1 if send(title, body) is False else 0)
'''
JS_NOTIFY_CODE = r'''
const adapter = require(process.argv[1]);
if (typeof adapter.sendNotify !== 'function') process.exit(75);
Promise.resolve(adapter.sendNotify(process.argv[2], process.argv[3]))
  .then(result => { if (result === false) process.exitCode = 1; })
  .catch(() => { process.exitCode = 1; });
'''


def notify(body):
    panel = globals().get('QLAPI') or getattr(builtins, 'QLAPI', None)
    send = getattr(panel, 'systemNotify', None)
    if callable(send):
        with open(os.devnull, 'w', encoding='utf-8') as quiet:
            with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
                return '发送成功' if call_system_notify(send, TITLE, body) else '发送失败'
    script = Path(__file__).resolve()
    directories = [script.parent, Path('/ql/data/scripts'), Path('/ql/scripts')]
    if os.environ.get('QINGLONG_NOTIFY_DIR'):
        directories.insert(0, Path(os.environ['QINGLONG_NOTIFY_DIR']).resolve())
    commands = [
        [sys.executable, '-B', '-c', NOTIFY_CODE, 'system', str(script), TITLE, body],
        [sys.executable, '-B', '-c', NOTIFY_CODE, 'python', '', TITLE, body],
    ]
    for directory in dict.fromkeys(directories):
        path = directory / 'notify.py'
        if path.is_file():
            commands.append([sys.executable, '-B', '-c', NOTIFY_CODE, 'python', str(path), TITLE, body])
    for directory in dict.fromkeys(directories):
        path = directory / 'sendNotify.js'
        if path.is_file():
            commands.append(['node', '-e', JS_NOTIFY_CODE, str(path), TITLE, body])
    environment = os.environ.copy()
    for key in ('CMCC_COOKIE', 'CMCC_APP_TOKEN', 'CMCC_ACCOUNTS', 'CMCC_PHONE', 'CMCC_CONFIG', 'FEISHU_WEBHOOK'):
        environment.pop(key, None)
    for command in commands:
        try:
            result = subprocess.run(command, env=environment, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=30, check=False)
        except FileNotFoundError:
            continue
        except (OSError, subprocess.TimeoutExpired):
            return '发送失败（保留业务退出码）'
        if result.returncode != 75:
            return '发送成功' if result.returncode == 0 else '发送失败（保留业务退出码）'
    return '通知渠道不可用（保留业务退出码）'


def counts():
    return dict.fromkeys(OUTCOMES, 0)


def count_text(totals):
    return '总任务 %d，成功 %d，已完成 %d，跳过 %d，失败 %d' % (sum(totals.values()), *totals.values())


class AccountReport:
    def __init__(self, index, campaign, task_names):
        self.index = index
        self.campaign = campaign
        self.label = '账号 %d' % index
        self.task_names = task_names
        self.started = time.monotonic()
        self.events = []
        self.totals = counts()
        self.metrics = {}

    def step(self, task, action):
        started = time.monotonic()
        number = self.task_names.index(task) + 1
        caption = f'{self.label} 阶段 {number}/{len(self.task_names)} {task}'
        log(f'{caption}开始')
        start_failures = self.totals['failed']
        try:
            for outcome, message in action():
                self.record(task, outcome, message)
        except StepError as error:
            self.record(task, 'failed', str(error))
        except Exception:
            self.record(task, 'failed', '处理异常（详情已抑制，继续后续步骤）')
        log(f'{caption}结束；耗时 {time.monotonic() - started:.2f} 秒')
        return self.totals['failed'] == start_failures

    def record(self, task, outcome, message):
        self.totals[outcome] += 1
        self.events.append((task, outcome, message))
        log(f'{OUTCOME_ICONS[outcome]} {self.label} {task}：{message}')

    def skip(self, task, message):
        self.step(task, lambda: [('skipped', message)])

    def finish(self):
        log(f'{self.label} 统计：{count_text(self.totals)}；耗时 {time.monotonic() - self.started:.2f} 秒')

    def status(self):
        if self.totals['failed']:
            return 'failed'
        if self.totals['success'] or self.totals['already_complete']:
            return 'succeeded'
        return 'skipped'


def run_doumi(report, ticket, secrets, report_enabled, query_only):
    preflight, sign, tasks, claim, growth = DOUMI_TASKS
    session, initial, task_list_id = None, None, None

    def prepare():
        nonlocal session, initial, task_list_id
        session = DoumiSession(ticket, secrets)
        session.login()
        initial = session.growth()
        task_list_id, pending = session.home()
        report.metrics['growth_before'] = initial
        report.metrics['unreceived'] = len(pending)
        return [('success', f'当前阳光值 {initial}，待领取 {len(pending)} 条')]

    if not report.step(preflight, prepare):
        for task in (sign, tasks, claim, growth):
            report.skip(task, '活动预检未通过')
        return
    if query_only:
        report.skip(sign, '仅查询模式未提交签到')
    else:
        report.metrics['signed'] = report.step(sign, lambda: [session.sign()])
    if report_enabled or query_only:
        report.step(tasks, lambda: session.report_tasks(task_list_id, preview=query_only))
        if not query_only:
            report.metrics['tasks_done'] = sum(
                task == tasks and outcome == 'success' for task, outcome, _ in report.events
            )
    else:
        report.skip(tasks, '未开启浏览与分享上报')
    if query_only:
        report.skip(claim, '仅查询模式未领取阳光值')
    else:
        report.step(claim, session.claim)
        report.metrics['credits_claimed'] = sum(
            task == claim and outcome == 'success' for task, outcome, _ in report.events
        )

    def read_final_growth():
        value = session.growth()
        report.metrics['growth'] = value
        return [('success', f'阳光值 {initial} → {value}（变化 {value - initial:+d}）')]

    report.step(growth, read_final_growth)


def run_app(report, account, secrets, query_only, claim_enabled):
    preflight, sign, claim = APP_TASKS
    today = datetime.now(timezone(timedelta(hours=8))).strftime('%Y%m%d')
    session = None
    data = None
    signed_today = False

    def prepare():
        nonlocal session, data, signed_today
        session = AppSession(account, secrets)
        session.login()
        data = session.status()
        for row in data['markstatus']:
            if not isinstance(row, dict):
                raise StepError('官方 App 签到记录格式异常')
            if str(row.get('date')) == today:
                if type(row.get('status')) not in (str, int) or str(row.get('status')) not in ('0', '1'):
                    raise StepError('今日 App 签到状态无法核对')
                signed_today |= str(row['status']) == '1'
        report.metrics['signed_before'] = signed_today
        user = data.get('userinfo') or data.get('userInfo')
        days = safe_text(user.get('accumulateTimes'), session.secrets) if isinstance(user, dict) else ''
        chances = data.get('taskAwardChance')
        if isinstance(chances, list):
            report.metrics['awards_available'] = len(chances)
        return [('success', f'App 今日{"已签到" if signed_today else "未签到"}，'
                            f'累计 {days or "未返回"} 天，'
                            f'待领取奖励 {len(chances) if isinstance(chances, list) else "未返回"} 项')]

    if not report.step(preflight, prepare):
        report.skip(sign, 'App 签到状态查询未通过')
        report.skip(claim, 'App 签到状态查询未通过')
        return
    if query_only:
        report.skip(sign, 'App 仅查询模式未提交签到')
        report.skip(claim, 'App 仅查询模式未领取奖励')
        return

    def sign_today():
        if signed_today:
            return [('already_complete', 'App 今日已签到（官方签到记录）')]
        return [session.sign(today)]

    signed = report.step(sign, sign_today)
    report.metrics['signed'] = signed
    if not claim_enabled or not signed:
        report.skip(claim, '未开启 App 累计奖励领取' if signed else 'App 签到未获确认')
        return

    def claim_latest():
        latest = data if signed_today else session.status()
        return session.claim(latest.get('taskAwardChance'))

    report.step(claim, claim_latest)
    report.metrics['awards_claimed'] = sum(task == claim and outcome == 'success'
                                         for task, outcome, _ in report.events)


def run_account(index, campaign, credential, secrets, dry_run, options):
    names = CAMPAIGN_TASKS[campaign]
    report = AccountReport(index, campaign, names)
    if campaign == 'app':
        valid = isinstance(credential, AppAccount)
    elif campaign == 'sign':
        valid = '=' in credential and all(ord(char) >= 32 and ord(char) != 127 for char in credential)
    else:
        valid = valid_credential(credential)
    if not valid:
        name = 'CMCC_COOKIE' if campaign == 'sign' else 'CMCC_APP_TOKEN'
        message = str(credential) if campaign == 'app' else f'{name} 格式错误，请填写本人完整凭据'
        report.step(names[0], lambda: [('failed', message)])
        for task in names[1:]:
            report.skip(task, '凭据检查未通过')
    elif dry_run:
        for task in names:
            report.skip(task, 'DRY_RUN_OK 配置可解析，未发送请求')
    elif campaign == 'sign':
        report.step(names[0], lambda: [do_sign(credential, secrets)])
    elif campaign == 'app':
        run_app(report, credential, secrets, options['app_query_only'], options['app_claim'])
    else:
        run_doumi(report, credential, secrets, options['doumi_report'], options['doumi_query_only'])
    report.finish()
    return report


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise StepError('命令行参数无效，使用 --help 查看支持的选项')


def load_token_file(config_path):
    try:
        with open(config_path, 'rb') as config_file:
            content = config_file.read(MAX_BYTES + 1)
        config = json.loads(content.decode('utf-8-sig')) if len(content) <= MAX_BYTES else None
        value = config.get('app_token') if isinstance(config, dict) else None
        if isinstance(value, str) and valid_credential(value.strip()):
            return value.strip()
    except (OSError, ValueError, RecursionError):
        pass
    raise StepError('指定配置无法读取或缺少有效 app_token')


def selected_accounts(args):
    mode = os.environ.get('CMCC_TASKS', '').strip().lower()
    if not mode:
        mode = 'doumi' if args.config is not None else 'app' if args.app_config is not None else 'sign'
    errors = []
    accounts = []
    if mode not in ('sign', 'doumi', 'both', 'app', 'all'):
        return accounts, ['CMCC_TASKS 只接受 sign、doumi、both、app 或 all']
    if mode in ('sign', 'both', 'all'):
        cookies = load_cookies(os.environ.get('CMCC_COOKIE', ''))
        if not cookies:
            errors.append('缺少 CMCC_COOKIE：每个非空行填写一个账号的完整 Cookie')
        accounts.extend(('sign', cookie) for cookie in cookies)
    if mode in ('doumi', 'both', 'all'):
        try:
            tickets = ([load_token_file(args.config)] if args.config is not None else
                       load_cookies(os.environ.get('CMCC_APP_TOKEN', '')))
        except StepError as error:
            errors.append(str(error))
        else:
            if not tickets:
                errors.append('缺少 CMCC_APP_TOKEN：每个非空行填写一个账号的完整 App 票据')
            accounts.extend(('doumi', ticket) for ticket in tickets)
    elif args.config is not None and mode != 'app':
        errors.append('--config 需要启用豆苗活动或单独的 App 签到模式')
    if mode in ('app', 'all'):
        if mode == 'app' and args.app_config is not None and args.config is not None:
            errors.append('App 单独模式仅接受一个配置文件选项')
            return accounts, errors
        path = args.app_config if args.app_config is not None else args.config if mode == 'app' else None
        if path is None:
            path = os.getenv('CMCC_CONFIG', '').strip() or None
        try:
            raw_accounts = load_app_accounts(path, mode == 'app')
        except (StepError, RecursionError) as error:
            errors.append(str(error) if isinstance(error, StepError) else 'App 配置 JSON 嵌套过深')
        else:
            if not raw_accounts:
                errors.append('缺少 CMCC_ACCOUNTS：每个非空行填写一个 App 签到账号 JSON 对象')
            for raw in raw_accounts:
                try:
                    account = AppAccount(raw)
                except StepError as error:
                    account = error
                accounts.append(('app', account))
    elif args.app_config is not None:
        errors.append('--app-config 需要启用 App 签到')
    return accounts, errors


def collect_summary(reports, errors, dry_run):
    details = {task: counts() for task in TASKS}
    account_counts = dict.fromkeys(('succeeded', 'skipped', 'failed'), 0)
    results = []
    for report in reports:
        status = report.status()
        account_counts[status] += 1
        results.append({'account': report.index, 'task': report.campaign, 'status': status, **report.metrics})
        for task, outcome, _ in report.events:
            details[task][outcome] += 1
    succeeded, skipped, failed = account_counts.values()
    totals = {key: sum(task[key] for task in details.values()) for key in OUTCOMES}
    exit_code = 1 if errors else 2 if failed else 0
    if errors:
        status = 'configuration-error'
    elif failed:
        status = 'partial-failure' if succeeded else 'failure'
    else:
        status = 'dry-run' if dry_run else 'success'
    return {
        'status': status, 'mode': 'dry-run' if dry_run else 'live', 'accounts': len(reports),
        'succeeded': succeeded, 'failed': failed, 'account_skipped': skipped,
        'tasks': {
            'success': totals['success'], 'alreadyComplete': totals['already_complete'],
            'skipped': totals['skipped'], 'failed': totals['failed'],
        },
        'exitCode': exit_code, 'task_details': details, 'account_results': results,
    }


def account_statistics(summary):
    return '账号统计：总数 %(accounts)d，成功 %(succeeded)d，失败 %(failed)d，跳过 %(account_skipped)d' % summary


def finish_run(summary, reports, errors, dry_run, footer):
    sections = [('配置检查', message) for message in errors]
    sections.extend((report.label, '；'.join(message for _, _, message in report.events)) for report in reports)
    lines = [account_statistics(summary)]
    for name, totals in summary['task_details'].items():
        lines.append(f'{name}：{count_text(totals)}')
    body = '\n'.join([*lines, *(f'{label}：{message}' for label, message in sections), footer])
    result_file = os.environ.get('RESULT_FILE', '').strip()
    if result_file and not dry_run:
        try:
            with open(result_file, 'w', encoding='utf-8') as handle:
                for name, line in sections:
                    handle.write(f'- {name}：{line}\n')
            log('摘要文件写入成功')
        except (OSError, ValueError):
            log('摘要文件写入失败（保留业务退出码）')
    webhook = os.environ.get('FEISHU_WEBHOOK', '').strip()
    feishu = '未配置' if not webhook else '演练跳过' if dry_run else '通知已关闭'
    if dry_run:
        notification = '演练跳过（未联网）'
    elif not notification_selected():
        notification = '配置关闭'
    else:
        try:
            notification = notify(body)
        except Exception:
            notification = '通知异常（保留业务退出码）'
        if webhook:
            try:
                card_sections = [('任务统计', '\n'.join(lines)), *sections]
                feishu = '发送成功' if push_feishu(webhook, card_sections, summary['exitCode'] == 0, footer) else '发送失败'
            except Exception:
                feishu = '发送失败'
    return notification, feishu


def main(argv=None):
    started = time.monotonic()
    started_at = stamp()
    if argv is None:
        argv = sys.argv[1:]
    dry_run = os.environ.get('CMCC_DRY_RUN', '').strip().lower() in TRUE or '--dry-run' in argv
    parser = ArgumentParser(description=TITLE)
    parser.add_argument('--dry-run', action='store_true', help='断网演练')
    parser.add_argument('--config', help='读取单账号豆苗 JSON；App 单独模式中兼容上游 App 配置文件')
    parser.add_argument('--app-config', help='显式读取 App 签到账号配置')
    parser.add_argument('--no-tasks', action='store_true', help='关闭豆苗浏览与分享上报')
    parser.add_argument('--claim', dest='app_claim', action='store_true', default=None, help='领取 App 累计奖励')
    parser.add_argument('--no-claim', dest='app_claim', action='store_false', help='关闭 App 累计奖励领取')
    parser.add_argument('--delay', type=int, default=0, help='App 签到前随机等待秒数的上限')
    stage = time.monotonic()
    options = {}
    delay = 0
    try:
        args = parser.parse_args(argv)
        dry_run = dry_run or args.dry_run
        if not 0 <= args.delay <= 86400:
            raise StepError('--delay 需为 0 至 86400 之间的整数秒')
        accounts, errors = selected_accounts(args)
        delay = args.delay
        options = {
            'doumi_report': not args.no_tasks and os.getenv('CMCC_DOUMI_REPORT_TASKS', '').strip().lower() in TRUE,
            'doumi_query_only': os.getenv('CMCC_DOUMI_QUERY_ONLY', '').strip().lower() in TRUE,
            'app_query_only': os.getenv('CMCC_APP_QUERY_ONLY', '').strip().lower() in TRUE,
            'app_claim': (os.getenv('CMCC_APP_CLAIM_AWARDS', '').strip().lower() in TRUE
                          if args.app_claim is None else args.app_claim),
        }
    except StepError as error:
        accounts, errors = [], [str(error)]
    log(f'========== {TITLE} ==========')
    log(f'开始时间：{started_at}；模式：{"断网演练" if dry_run else "正式执行"}；账号数：{len(accounts)}')
    log('阶段 1/3 配置检查')
    for message in errors:
        log('❌ ' + message)
    log(f'阶段 1/3 配置检查结束；耗时 {time.monotonic() - stage:.2f} 秒')
    stage = time.monotonic()
    log('阶段 2/3 逐账号执行')
    credentials = [credential for campaign, credential in accounts if campaign != 'app']
    for campaign, account in accounts:
        if campaign == 'app' and isinstance(account, AppAccount):
            credentials.extend(account.secrets())
    secrets = account_secrets(
        *credentials,
        *load_cookies(os.environ.get('CMCC_COOKIE', '')),
        *load_cookies(os.environ.get('CMCC_APP_TOKEN', '')),
        os.environ.get('FEISHU_WEBHOOK', '').strip(),
    )
    reports = []
    _ql_human_log.account_plan(accounts)
    for index, (campaign, credential) in enumerate(accounts, 1):
        if campaign == 'app' and isinstance(credential, AppAccount) and delay and not dry_run:
            wait = random.uniform(0, delay)
            log(f'App 签到前随机等待 {wait:.2f} 秒')
            time.sleep(wait)
            delay = 0
        reports.append(run_account(index, campaign, credential, secrets, dry_run, options))
        log(f'📊 账号进度 {index}/{len(accounts)} ({index / len(accounts):.1%})')
    log(f'阶段 2/3 逐账号执行结束；耗时 {time.monotonic() - stage:.2f} 秒')
    stage = time.monotonic()
    log('阶段 3/3 汇总及通知')
    summary = collect_summary(reports, errors, dry_run)
    footer, _ = random_text(dry_run=dry_run or not accounts, timeout=3.0)
    notification, feishu = finish_run(summary, reports, errors, dry_run, footer)
    summary.update(notification=notification, feishu=feishu, durationSeconds=round(time.monotonic() - started, 2),
                   finishTime=stamp())
    log(f'阶段 3/3 汇总及通知结束；耗时 {time.monotonic() - stage:.2f} 秒')
    log('----------------------------------------')
    log(account_statistics(summary))
    log('子任务统计：' + count_text({key: sum(task[key] for task in summary['task_details'].values())
                                    for key in OUTCOMES}))
    for name, totals in summary['task_details'].items():
        log(f'{name}：{count_text(totals)}')
    log(f'青龙通知：{notification}；飞书通知：{feishu}')
    log('结束时间：%(finishTime)s；总耗时 %(durationSeconds).2f 秒；最终状态：%(status)s；退出码 %(exitCode)d' % summary)
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')), flush=True)
    print(footer, flush=True)
    return summary['exitCode']


if __name__ == '__main__':
    sys.exit(main())
