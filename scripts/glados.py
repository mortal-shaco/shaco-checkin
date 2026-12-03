#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: GLaDOS每日签到
# cron: 58 0 * * *
# SPDX-License-Identifier: GPL-3.0-only

"""
File: checkin.py(GLaDOS签到)
Author: Hennessey
cron: 58 0 * * *
new Env('GLaDOS每日签到');
Update: 2023/7/27

维护说明：本文件在保留原作者署名、签到和状态查询能力的基础上，增加了
多账号、超时、业务成功校验、完全断网预演、脱敏日志和青龙通知集成。
归档兼容来源：zzguang83325/Glados-Railgun-checkin，checkin.py 与 logging_config.py；
上游提交 97109b0ca9eabb56341fe78454e54a0f6163d9db，GPL-3.0。
Copyright (C) 上游作者及贡献者（zzguang83325/Glados-Railgun-checkin）。
保留归档文件的 GPL 第 3 版或更高版本授权声明及无担保声明；
本合并文件按 GPL-3.0-only 分发，与当前文件授权一致。
GLADOS_RAILGUN_SITES 必须显式指定 glados.cloud、railgun.info（逗号保序去重），
仅使用 GLADOS_COOKIES，每行 Cookie 明确授权用于所列站点，禁止使用默认账号回退。
归档模式与 GLADOS_SITE 不得同时设置；空站点列表拒绝执行。
归档模式保留状态→签到→积分→可选兑换及仅签到决定账号成功的语义。
未声明归档站点时维持规范单站主流程；旧双站默认值因凭据隔离要求不恢复。
GLADOS_RAILGUN_TIMEOUT 为旧超时别名（5..120，空值按 30），
GLADOS_TIMEOUT 优先（1..60），均未设置时规范模式 15，归档模式 30。
GLADOS_RAILGUN_DRY_RUN（含旧 y）与 GLADOS_DRY_RUN 任一开启即全局断网。
同产品参考：jiang7f/checkin-glados，checkin.py，MIT；原来源未附额外版权声明。
可选积分兑换参考：snowfry/Gladoscheckin-GPT-Kimi，glados_checkin.py，GPL-3.0；
上游默认 plan500 自动兑换已改为显式 opt-in（默认 none），避免意外消费积分。
设备平台自适应参考：ilemon666/GLaDOS-Railgun-CheckIn-Script，GLaDOS_Railgun_Checkin.js，MIT；
以及同产品相关源在 device-mismatch 时按 loginDevice 切换 User-Agent 的处理。
合并后本维护文件适用 GPL-3.0，并保留上方原作者署名与各来源声明。

参数获取：在对应 GLaDOS / Railgun 网站登录，在开发者工具「网络」中查看自己
/api/user/status 或 /api/user/checkin 请求的 Cookie 请求头，完整复制到
GR_COOKIE；每个非空行一个账号，不用 & 或 @ 分隔，也无需账号库或浏览器程序。
兼容 GLADOS_COOKIE、GLADOS_COOKIES；或成对的 GLADOS_GLD_SESS/GLADOS_GLD_SESS_SIG、
GLADOS_KOA_SESS/GLADOS_KOA_SESS_SIG（同一账号值来自同一个 Cookie）。
默认保留 glados.rocks、token=glados.one、每日 00:58、15 秒超时及基础阶段。
GLADOS_SITE=cloud 显式改用 glados.cloud、token=glados.cloud；
GLADOS_SITE=railgun 显式改用 railgun.info、token=railgun.info；
不会自动跨域切换、探测多域名或传递 Cookie。GLADOS_POINTS=1 增加积分和连续天数查询，
cloud/railgun 模式默认开启，rocks 模式默认关闭；GLADOS_POINTS=0 可关闭新增查询。
GLADOS_EXCHANGE_PLAN=plan100|plan200|plan500 启用可选积分兑换；默认 none 不兑换。
启用兑换时会查询积分，积分不足则跳过兑换而不计失败。上游默认自动兑换不会恢复。
未显式设置 GLADOS_USER_AGENT 时，若签到返回 device-mismatch，会按 loginDevice
切换平台 UA 重试一次；已手动指定 UA 时不擅自改写。
GLADOS_RETRIES=0..5 仅用于只读网络故障，默认 0。验证、风控或限流停止本站操作。
GLADOS_USER_AGENT 可覆盖浏览器标识；CHECKIN_PROXY_URL 可配置 HTTP(S) 代理。
GLADOS_DRY_RUN=1 完全断网，仅检查配置并生成摘要，不执行通知或签到。
QINGLONG_NOTIFY=off 关闭通知；其余通知选择和发现规则见导入契约。
可选 FEISHU_WEBHOOK 与 FEISHU_SECRET 启用飞书签名通知，遵守相同通知开关。
不会自动登录、读取浏览器凭据、创建账号文件、迁移或删除本地数据。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = 'GLaDOS每日签到'
_QL_LOG_MODE_VARS = ('GLADOS_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('accounts', ''), ())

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


import base64
import hashlib
import hmac
import fnmatch
import math
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


CATALOG_ID = "2d633fe3129937b6"
TASK_NAME = "GLaDOS每日签到"
CHECKIN_TOKEN = "glados.one"
POINTS_URL = "https://glados.rocks/api/user/points"
EXCHANGE_URL = "https://glados.rocks/api/user/exchange"
POINTS_ENABLED = False
EXCHANGE_PLAN = "none"
EXCHANGE_PLANS = {"plan100": 100, "plan200": 200, "plan500": 500}
RETRIES = 0
PROXY_URL = ""
SECRETS: List[str] = []
LEGACY_SITES: List[str] = []
CHECKIN_URL = "https://glados.rocks/api/user/checkin"
STATUS_URL = "https://glados.rocks/api/user/status"
REFERER = "https://glados.rocks/console/checkin"
ORIGIN = "https://glados.rocks"
SITE_KEY = "rocks"
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
)
USER_AGENT = DEFAULT_USER_AGENT
MAX_RESPONSE_BYTES = 1024 * 1024
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}


def now_text() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S%z")


def clock() -> str:
    return datetime.now().astimezone().strftime("%H:%M:%S")


def log(message: str) -> None:
    _ql_log_print("[{}] {}".format(clock(), message), flush=True)


def truthy(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in TRUE_VALUES


def parse_timeout() -> float:
    legacy_timeout = "GLADOS_TIMEOUT" not in os.environ and "GLADOS_RAILGUN_TIMEOUT" in os.environ
    name = "GLADOS_RAILGUN_TIMEOUT" if legacy_timeout else "GLADOS_TIMEOUT"
    default = "30" if LEGACY_SITES or legacy_timeout else "15"
    raw = os.getenv(name, default).strip()
    if legacy_timeout and not raw:
        raw = default
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(name + " 必须是数字秒数") from None
    minimum, maximum = (5, 120) if legacy_timeout else (1, 60)
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError("{} 必须在 {} 到 {} 秒之间".format(name, minimum, maximum))
    return value


def parse_legacy_sites() -> List[str]:
    if "GLADOS_RAILGUN_SITES" not in os.environ:
        return []
    if "GLADOS_SITE" in os.environ:
        raise ValueError("GLADOS_SITE 与 GLADOS_RAILGUN_SITES 不得同时设置")
    sites = []
    for item in os.environ["GLADOS_RAILGUN_SITES"].split(","):
        site = item.strip().lower()
        if not site:
            continue
        if site not in ("glados.cloud", "railgun.info"):
            raise ValueError("GLADOS_RAILGUN_SITES 仅支持 glados.cloud 与 railgun.info")
        if site not in sites:
            sites.append(site)
    if not sites:
        raise ValueError("GLADOS_RAILGUN_SITES 必须显式包含有效站点")
    return sites


def configure() -> None:
    global CHECKIN_URL, STATUS_URL, POINTS_URL, EXCHANGE_URL, REFERER, ORIGIN, SITE_KEY, LEGACY_SITES
    LEGACY_SITES = parse_legacy_sites()
    global CHECKIN_TOKEN, USER_AGENT, POINTS_ENABLED, EXCHANGE_PLAN, RETRIES, PROXY_URL
    site = os.getenv("GLADOS_SITE", "rocks").strip().lower()
    if site not in ("rocks", "cloud", "railgun"):
        raise ValueError("GLADOS_SITE 只能是 rocks、cloud 或 railgun")
    SITE_KEY = site
    if site == "railgun":
        ORIGIN = "https://railgun.info"
        CHECKIN_TOKEN = "railgun.info"
    elif site == "cloud":
        ORIGIN = "https://glados.cloud"
        CHECKIN_TOKEN = "glados.cloud"
    else:
        ORIGIN = "https://glados.rocks"
        CHECKIN_TOKEN = "glados.one"
    CHECKIN_URL = ORIGIN + "/api/user/checkin"
    STATUS_URL = ORIGIN + "/api/user/status"
    POINTS_URL = ORIGIN + "/api/user/points"
    EXCHANGE_URL = ORIGIN + "/api/user/exchange"
    REFERER = ORIGIN + "/console/checkin"
    points_default = "1" if site in ("cloud", "railgun") else "0"
    points = os.getenv("GLADOS_POINTS", points_default).strip().lower()
    if points not in TRUE_VALUES | FALSE_VALUES:
        raise ValueError("GLADOS_POINTS 必须是开关值 1 或 0")
    POINTS_ENABLED = points in TRUE_VALUES
    plan = os.getenv("GLADOS_EXCHANGE_PLAN", "none").strip().lower() or "none"
    if plan in FALSE_VALUES | {"none", ""}:
        EXCHANGE_PLAN = "none"
    elif plan in EXCHANGE_PLANS:
        EXCHANGE_PLAN = plan
    else:
        raise ValueError("GLADOS_EXCHANGE_PLAN 只能是 none、plan100、plan200 或 plan500")
    if EXCHANGE_PLAN != "none":
        # 兑换需要积分余额；显式开启兑换时自动查询积分，不削弱原 GLADOS_POINTS=0 的非兑换路径。
        POINTS_ENABLED = True
    try:
        RETRIES = int(os.getenv("GLADOS_RETRIES", "0"))
    except ValueError:
        raise ValueError("GLADOS_RETRIES 必须是 0 到 5 的整数") from None
    if not 0 <= RETRIES <= 5:
        raise ValueError("GLADOS_RETRIES 必须是 0 到 5 的整数")
    override = os.getenv("GLADOS_USER_AGENT", "").strip()
    USER_AGENT = override or DEFAULT_USER_AGENT
    if any(ord(c) < 32 or ord(c) == 127 for c in USER_AGENT):
        raise ValueError("GLADOS_USER_AGENT 不能包含控制字符")
    PROXY_URL = os.getenv("CHECKIN_PROXY_URL", "").strip()
    if PROXY_URL:
        try:
            proxy = urllib.parse.urlsplit(PROXY_URL)
            if proxy.scheme not in ("http", "https") or not proxy.hostname or not proxy.port:
                raise ValueError
        except ValueError:
            raise ValueError("CHECKIN_PROXY_URL 必须是带端口的 HTTP(S) 代理地址") from None
    for name in ("FEISHU_WEBHOOK", "FEISHU_SECRET", "CHECKIN_PROXY_URL"):
        value = os.getenv(name, "").strip()
        if value:
            SECRETS.append(value)


def credential_lines(name: str) -> List[str]:
    return [line.strip() for line in os.getenv(name, "").splitlines() if line.strip()]


def load_accounts() -> List[str]:
    """每行一个完整 Cookie；Cookie 内的 &、@、=、; 均不会分割账号。"""
    if LEGACY_SITES:
        accounts = credential_lines("GLADOS_COOKIES")
        if not accounts:
            raise ValueError("归档站点必须配置 GLADOS_COOKIES，禁止回退到默认账号")
        for cookie in accounts:
            validate_cookie(cookie)
    else:
        accounts = (
            credential_lines("GR_COOKIE")
            or credential_lines("GLADOS_COOKIE")
            or credential_lines("GLADOS_COOKIES")
        )
    if not accounts and not LEGACY_SITES:
        for prefix, cookie_name in (("GLADOS_GLD", "gld:sess"), ("GLADOS_KOA", "koa:sess")):
            sessions = credential_lines(prefix + "_SESS")
            signatures = credential_lines(prefix + "_SESS_SIG")
            if sessions or signatures:
                if not sessions or len(sessions) != len(signatures):
                    raise ValueError(prefix + "_SESS 与 " + prefix + "_SESS_SIG 必须逐行配对；建议合并为 GR_COOKIE")
                accounts = [cookie_name + "=" + value + "; " + cookie_name + ".sig=" + signature
                            for value, signature in zip(sessions, signatures)]
                break
    if not accounts:
        raise ValueError("未配置 GR_COOKIE；请按每行一个完整 Cookie 填写；兼容 GLADOS_COOKIE、GLADOS_COOKIES 或成对会话变量")
    for cookie in accounts:
        SECRETS.append(cookie)
        for item in cookie.split(";"):
            key, delimiter, value = item.strip().partition("=")
            if delimiter and value:
                SECRETS.append(value)
    return accounts


def validate_cookie(cookie: str) -> None:
    if any(ord(c) < 32 or ord(c) == 127 for c in cookie):
        raise ValueError("Cookie 含控制字符，请重新复制完整请求头")
    if not any(key.strip() and value.strip() for key, sep, value in
               (item.partition("=") for item in cookie.split(";")) if sep):
        raise ValueError("Cookie 格式无效，需要非空的名称=值")


def safe_business_text(value: Any, limit: int = 160) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    for secret in sorted(set(SECRETS), key=len, reverse=True):
        if secret:
            text = text.replace(secret, "[已隐藏]")
    text = re.sub(r"(?i)(cookie|token|session|authorization|signature|device[_-]?id)\s*[:=]\s*[^\s,;]+", "[敏感字段已隐藏]", text)
    text = re.sub(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", text)
    return text[:limit] if text else "未提供业务消息"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ServiceProtection(RuntimeError):
    pass


class ServicePaused(RuntimeError):
    pass


class TransientRead(RuntimeError):
    pass


PROTECTED_DOMAINS = set()


def request_json_once(
    method: str,
    url: str,
    cookie: str,
    timeout: float,
    payload: Optional[Dict[str, Any]] = None,
    user_agent: Optional[str] = None,
    legacy_form: bool = False,
) -> Dict[str, Any]:
    origin = ORIGIN
    referer = REFERER
    host = urllib.parse.urlsplit(url).hostname
    if cookie and host in PROTECTED_DOMAINS:
        raise ServicePaused("站点已停止后续操作")
    if legacy_form:
        parsed = urllib.parse.urlsplit(url)
        if (parsed.scheme != "https" or parsed.netloc not in LEGACY_SITES
                or parsed.path not in ("/api/user/status", "/api/user/checkin", "/api/user/points", "/api/user/exchange")
                or parsed.query or parsed.fragment):
            raise RuntimeError("归档请求超出显式站点与接口边界")
        origin = "https://" + parsed.netloc
        referer = origin + "/"
    elif cookie and not url.startswith(ORIGIN + "/api/user/"):
        raise RuntimeError("请求超出规范站点边界，未发送凭据")
    headers = {
        "Referer": referer,
        "Origin": origin,
        "User-Agent": user_agent or USER_AGENT,
        "Accept": "application/json",
    }
    if cookie:
        headers["Cookie"] = cookie
    data = None
    if payload is not None:
        if legacy_form:
            data = urllib.parse.urlencode(payload).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json;charset=UTF-8"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        # 禁止重定向，避免将 Cookie 或 webhook 签名转发给其他地址。
        handlers = [NoRedirect()]
        if PROXY_URL:
            handlers.append(urllib.request.ProxyHandler({"http": PROXY_URL, "https": PROXY_URL}))
        with urllib.request.build_opener(*handlers).open(request, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            if cookie and response.headers.get("cf-mitigated","").lower() == "challenge":
                PROTECTED_DOMAINS.add(host)
                raise ServiceProtection("站点要求人工验证，请在官网完成")
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        if cookie and (exc.code in {403,412,418,429,451,503} or 300 <= exc.code < 400):
            PROTECTED_DOMAINS.add(host)
            raise ServiceProtection(f"站点限制请求（HTTP {exc.code}），请在官方入口确认") from None
        if exc.code in {408,500,502,503,504}:
            if cookie and (exc.headers or {}).get("cf-mitigated","").lower() == "challenge":
                PROTECTED_DOMAINS.add(host)
                raise ServiceProtection("站点要求人工验证，请在官网完成") from None
            raise TransientRead(f"接口返回 HTTP {exc.code}") from None
        raise RuntimeError("接口返回 HTTP {}".format(exc.code)) from None
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", None)
        reason_name = type(reason).__name__ if reason is not None else "网络错误"
        raise TransientRead("网络请求失败（{}）".format(reason_name)) from None
    except TimeoutError:
        raise TransientRead("网络请求超时") from None

    if status < 200 or status >= 300:
        raise RuntimeError("接口返回 HTTP {}".format(status))
    if len(body) > MAX_RESPONSE_BYTES:
        raise RuntimeError("接口响应超过 1 MiB 安全上限")
    if cookie and body.lstrip().startswith(b"<") and re.search(rb"challenge-platform|cf-chl-|turnstile|just a moment",body,re.I):
        PROTECTED_DOMAINS.add(host)
        raise ServiceProtection("站点要求人工验证，请在官网处理")
    try:
        result = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("接口未返回有效 JSON")
    if not isinstance(result, dict):
        raise RuntimeError("接口 JSON 顶层结构无效")
    message = str(result.get("message") or result.get("msg") or "")
    if cookie and (is_device_mismatch(result) or str(result.get("code")) in {"403","429"}
                   or re.search(r"人机验证|设备验证|访问受限|请求频繁|captcha",message,re.I)):
        PROTECTED_DOMAINS.add(host)
        raise ServiceProtection("站点要求核验登录设备、验证或限制请求，请在官方入口处理")
    return result


def request_json(method, url, cookie, timeout, payload=None, user_agent=None, legacy_form=False):
    attempts = RETRIES + 1 if method == "GET" and cookie else 1
    for attempt in range(attempts):
        try:
            return request_json_once(method,url,cookie,timeout,payload,user_agent,legacy_form)
        except TransientRead as error:
            if attempt + 1 == attempts:
                raise
            log(f"只读请求暂不可用（{error}），等待后重试")
            time.sleep(min(attempt+1,3))


def mask_identity(name):
    name = str(name or "")
    return name[0]+"***" if re.fullmatch(r"[A-Za-z\u3400-\u9fff][A-Za-z0-9 _\u3400-\u9fff]{1,40}",name) else "已确认"


def is_device_mismatch(response: Dict[str, Any]) -> bool:
    code = response.get("code")
    message = str(response.get("message") or response.get("msg") or response.get("error") or "")
    reason = str(response.get("reason") or "")
    return (
        (type(code) in (int, str) and code in (4, "4"))
        or reason == "device-mismatch"
        or "automated check-in detected" in message.casefold()
    )


def classify_checkin(response: Dict[str, Any]) -> Tuple[str, str]:
    code = response.get("code")
    # 仅使用原文判定业务，不将服务器消息或错误原文写入日志。
    message = str(response.get("message") or response.get("msg") or response.get("error") or "")
    folded = message.casefold()
    success_markers = ("checkin! got", "check-in! got", "签到成功")
    already_markers = (
        "checkin repeats", "check-in repeats", "already check", "already signed",
        "try tomorrow", "repeats", "已签到", "重复签到", "已经签到", "今日已签",
        "明天再来", "明天再试", "observation logged", "today's observation logged",
    )
    if type(code) in (int, str) and code in (0, "0"):
        return "success", "签到成功"
    if any(marker in folded for marker in success_markers):
        return "success", "签到成功"
    if any(marker in folded for marker in already_markers) and (
        code is None or (type(code) in (int, str) and code in (1, "1"))
    ):
        return "already", "今日已签到"
    if code in (-2, "-2", 401, "401"):
        raise RuntimeError("登录已过期，请在相应网站重新获取 Cookie")
    if code in (403, "403"):
        raise RuntimeError("访问被拒绝，请检查登录状态与网络")
    if is_device_mismatch(response):
        device = str(response.get("loginDevice") or "未知")
        raise RuntimeError("登录设备不匹配（loginDevice={}），请使用原登录设备的 User-Agent 或重新获取 Cookie".format(device))
    raise RuntimeError("签到业务失败，未取得成功或今日已完成凭证")


def numeric(value: Any, label: str) -> int:
    try:
        if isinstance(value, bool):
            raise ValueError
        number = float(value)
        if not math.isfinite(number):
            raise ValueError
        return int(number)
    except (TypeError, ValueError, OverflowError):
        raise RuntimeError(label + "字段不是有效数字") from None


def parse_status(response: Dict[str, Any]) -> Tuple[str, str]:
    code = response.get("code")
    # 兼容旧规范来源无 code 的状态结构，但显式失败码不能当成成功。
    if code is not None and not (type(code) in (int, str) and code in (0, "0")):
        raise RuntimeError("状态查询业务失败，请检查登录状态")
    data = response.get("data")
    if not isinstance(data, dict):
        raise RuntimeError("状态响应缺少 data")
    identity = (data.get("nickname") or data.get("displayName") or data.get("username")
                or data.get("name") or data.get("email") or data.get("uid"))
    if type(identity) not in (str, int) or not str(identity).strip():
        raise RuntimeError("状态响应缺少账号身份")
    identity = str(identity)
    # 正常官方公开身份原样输出；疑似凭据、手机号或控制字符不进入日志。
    if any(ord(c) < 32 or ord(c) == 127 for c in identity) or safe_business_text(identity, len(identity)) != identity:
        raise RuntimeError("账号身份含敏感内容或控制字符，已禁止输出")
    if data.get("leftDays") is None:
        raise RuntimeError("状态响应缺少剩余天数")
    return mask_identity(identity), str(numeric(data["leftDays"], "剩余天数"))


def parse_points(response: Dict[str, Any]) -> Dict[str, int]:
    if not (type(response.get("code")) in (int, str) and response.get("code") in (0, "0")):
        raise RuntimeError("积分查询业务失败")
    points = response.get("points")
    history = response.get("history")
    if points is None and isinstance(history, list) and history and isinstance(history[0], dict):
        points = history[0].get("balance")
    values = {}
    for key, value, label in (("points", points, "积分"), ("streak", response.get("streak"), "连续天数")):
        if value is not None:
            values[key] = numeric(value, label)
    if not values:
        raise RuntimeError("积分响应缺少积分与连续天数字段")
    return values


def perform_checkin(cookie: str, timeout: float) -> Tuple[str, str, Dict[str, Any]]:
    response = request_json("POST",CHECKIN_URL,cookie,timeout,{"token":CHECKIN_TOKEN},user_agent=USER_AGENT)
    outcome,message = classify_checkin(response)
    return outcome,message,response


def perform_exchange(cookie: str, timeout: float, points_balance: Optional[int]) -> Tuple[str, str]:
    need = EXCHANGE_PLANS[EXCHANGE_PLAN]
    if points_balance is None:
        raise RuntimeError("积分兑换缺少积分余额，无法判定")
    if points_balance < need:
        return "skipped", "积分不足（当前 {}，需要 {}），跳过兑换 {}".format(points_balance, need, EXCHANGE_PLAN)
    response = request_json("POST", EXCHANGE_URL, cookie, timeout, {"planType": EXCHANGE_PLAN})
    code = response.get("code")
    if type(code) in (int, str) and code in (0, "0"):
        return "success", "兑换成功 {}".format(EXCHANGE_PLAN)
    raise RuntimeError("积分兑换业务失败，未取得成功凭证")


def run_account(index: int, cookie: str, timeout: float, dry_run: bool) -> Dict[str, Any]:
    started = time.monotonic()
    stages = ["签到请求", "账号状态查询"]
    if POINTS_ENABLED:
        stages.append("积分与连续签到天数查询")
    if EXCHANGE_PLAN != "none":
        stages.append("积分兑换 {}".format(EXCHANGE_PLAN))
    total = len(stages)
    stats = {"total": total, "success": 0, "already": 0, "skipped": 0, "failed": 0}
    label = "账号{}".format(index)
    errors: List[str] = []
    metrics: Dict[str, int] = {}
    checkin_metrics: Dict[str, int] = {}
    print("\n========== {} ==========".format(label), flush=True)
    try:
        validate_cookie(cookie)
        cookie_valid = True
    except ValueError as exc:
        cookie_valid = False
        log("[{}] ❌ {}".format(label, safe_business_text(exc)))
    for stage, name in enumerate(stages, 1):
        stage_started = time.monotonic()
        prefix = "[账号{}][{}/{}]".format(index, stage, total)
        log("{} {}开始".format(prefix, name))
        try:
            if not cookie_valid:
                raise RuntimeError("账号 Cookie 配置无效，未发起请求")
            if dry_run:
                stats["skipped"] += 1
                log("{} ⏭️ 断网预演：已校验{}配置，未发起网络请求（{:.2f}秒）".format(prefix, name, time.monotonic() - stage_started))
                continue
            outcome = "success"
            if name == "签到请求":
                outcome, message, response = perform_checkin(cookie, timeout)
                for key in ("points", "streak"):
                    if response.get(key) is not None:
                        try:
                            checkin_metrics[key] = numeric(response[key], key)
                        except RuntimeError:
                            pass
            elif name == "账号状态查询":
                identity, left_days = parse_status(request_json("GET", STATUS_URL, cookie, timeout))
                label = identity
                message = "身份：{}；剩余天数：{}".format(identity, left_days)
            elif name.startswith("积分与连续签到天数查询"):
                metrics = parse_points(request_json("GET", POINTS_URL, cookie, timeout))
                metrics = dict(checkin_metrics, **metrics)
                message = "；".join(("积分" if key == "points" else "连续天数") + "：" + str(value) for key, value in metrics.items())
            else:
                outcome, message = perform_exchange(cookie, timeout, metrics.get("points", checkin_metrics.get("points")))
            if outcome == "skipped":
                stats["skipped"] += 1
                log("{} ⏭️ {}（{:.2f}秒）".format(prefix, message, time.monotonic() - stage_started))
            else:
                stats["already" if outcome == "already" else "success"] += 1
                log("{} {} {}（{:.2f}秒）".format(prefix, "☑️" if outcome == "already" else "✅", message, time.monotonic() - stage_started))
        except ServicePaused as error:
            stats["skipped"] += 1
            log(f"{prefix} ⏭️ {error}（{time.monotonic()-stage_started:.2f}秒）")
        except TransientRead as error:
            stats["failed"] += 1
            errors.append(str(error))
            log(f"{prefix} ❌ {error}（{time.monotonic()-stage_started:.2f}秒）")
            if name == "签到请求" and EXCHANGE_PLAN != "none":
                metrics.clear()
                checkin_metrics.clear()
        except Exception as exc:
            stats["failed"] += 1
            # 所有内部异常仅打印已知错误，未知异常不输出原文。
            message = safe_business_text(exc) if isinstance(exc, (RuntimeError, ValueError)) else "处理失败（{}）".format(type(exc).__name__)
            errors.append(message)
            log("{} ❌ {}（{:.2f}秒）".format(prefix, message, time.monotonic() - stage_started))
            if name.startswith("积分与连续签到天数查询") and checkin_metrics:
                metrics = checkin_metrics
                log("{} 签到响应补充统计：{}".format(prefix, json.dumps(metrics, ensure_ascii=False)))
    elapsed = time.monotonic() - started
    ok = stats["failed"] == 0
    log("[账号{}] 结果={}；总任务={}，成功={}，已完成={}，跳过={}，失败={}，耗时={:.2f}秒".format(
        index, "DRY_RUN" if dry_run and ok else ("SUCCESS" if ok else "FAILED"),
        stats["total"], stats["success"], stats["already"], stats["skipped"], stats["failed"], elapsed))
    return {"index": index, "identity": label, "ok": ok, "stats": stats,
            "elapsed": elapsed, "errors": errors, "metrics": metrics}


# 以下兼容分支来源于随任务提供的 GPL-3.0 归档文件。
ICONS = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️", "warning": "⚠️", "failure": "❌"}


def legacy_request_json(method, url, cookie, timeout, form=None, user_agent=None):
    return request_json(method, url, cookie, timeout, form, user_agent, legacy_form=True)


def legacy_extract_identity(data: Dict[str, Any]) -> Optional[str]:
    for key in ("nickname", "displayName", "username", "name", "email", "uid", "id"):
        value = data.get(key)
        if type(value) in (str, int) and str(value).strip():
            identity = str(value).strip()
            if any(ord(c) < 32 or ord(c) == 127 for c in identity):
                continue
            if safe_business_text(identity, len(identity)) != identity:
                continue
            return identity
    return None


def legacy_query_status(domain: str, cookie: str, timeout: float, ua: str) -> Tuple[str, Optional[str]]:
    url = "https://{}/api/user/status".format(domain)
    payload = legacy_request_json("GET", url, cookie, timeout, user_agent=ua)
    code = payload.get("code")
    if code is not None and not (type(code) in (int, str) and code in (0, "0")):
        raise RuntimeError("状态查询业务失败")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise RuntimeError("状态响应缺少 data")
    left = data.get("leftDays")
    if left is None:
        raise RuntimeError("状态响应缺少剩余天数")
    days = numeric(left, "剩余天数")
    return "{} 天".format(days), legacy_extract_identity(data)


def legacy_classify_checkin(payload: Dict[str, Any]) -> Tuple[str, str, str]:
    code = payload.get("code")
    message = str(payload.get("message") or payload.get("msg") or "")
    points = str(numeric(payload.get("points", 0), "签到积分"))
    if type(code) in (int, str) and code in (0, "0"):
        return "success", "签到成功", points
    if type(code) in (int, str) and code in (1, "1"):
        return "alreadyComplete", "重复签到", "0"
    if code in (4, "4") and payload.get("reason") == "device-mismatch":
        device = str(payload.get("loginDevice") or "")
        raise RuntimeError("设备平台不匹配:{}".format(safe_business_text(device or "未知")))
    raise RuntimeError("签到业务失败")


def legacy_perform_checkin(
    domain: str,
    cookie: str,
    timeout: float,
) -> Tuple[str, str, str]:
    url = "https://{}/api/user/checkin".format(domain)
    form = {"token": domain}
    payload = legacy_request_json("POST",url,cookie,timeout,form=form,user_agent=USER_AGENT)
    return legacy_classify_checkin(payload)


def legacy_query_points(domain: str, cookie: str, timeout: float, ua: str) -> str:
    url = "https://{}/api/user/points".format(domain)
    payload = legacy_request_json("GET", url, cookie, timeout, user_agent=ua)
    code = payload.get("code")
    if code is not None and not (type(code) in (int, str) and code in (0, "0")):
        raise RuntimeError("积分查询业务失败")
    points = payload.get("points")
    if points is None:
        raise RuntimeError("积分响应缺少 points")
    value = numeric(points, "积分")
    return "{} 积分".format(value)


def legacy_perform_exchange(
    domain: str,
    cookie: str,
    timeout: float,
    ua: str,
    plan: str,
) -> Tuple[str, str]:
    url = "https://{}/api/user/exchange".format(domain)
    payload = legacy_request_json(
        "POST",
        url,
        cookie,
        timeout,
        form={"planType": plan},
        user_agent=ua,
    )
    code = payload.get("code")
    if type(code) in (int, str) and code in (0, "0"):
        return "success", "兑换成功:{}".format(plan)
    return "failure", "兑换失败"


def legacy_run_stage(
    prefix: str,
    name: str,
    dry_run: bool,
    action,
) -> Tuple[str, str]:
    started = time.monotonic()
    log("{} {}开始".format(prefix, name))
    try:
        if dry_run:
            log(
                "{} {} {}（{:.2f}秒）".format(
                    prefix, ICONS["skipped"], "断网预演：已校验配置，未发起网络请求", time.monotonic() - started
                )
            )
            return "skipped", "断网预演跳过"
        outcome, message = action()
        icon = ICONS.get(outcome, ICONS["success"])
        log("{} {} {}（{:.2f}秒）".format(prefix, icon, message, time.monotonic() - started))
        return outcome, message
    except ServicePaused as exc:
        log("{} {} {}（{:.2f}秒）".format(prefix,ICONS["skipped"],exc,time.monotonic()-started))
        return "skipped",str(exc)
    except RuntimeError as exc:
        message = safe_business_text(exc)
        log("{} {} {}（{:.2f}秒）".format(prefix, ICONS["failure"], message, time.monotonic() - started))
        return "failure", message
    except Exception:
        message = "处理失败"
        log("{} {} {}（{:.2f}秒）".format(prefix, ICONS["failure"], message, time.monotonic() - started))
        return "failure", message


def legacy_run_account(
    index: int,
    cookie: str,
    sites: List[str],
    exchange_plan: str,
    timeout: float,
    dry_run: bool,
) -> Dict[str, Any]:
    started = time.monotonic()
    identity = "账号{}".format(index)
    stats = {"total": 0, "success": 0, "already": 0, "skipped": 0, "failed": 0}
    errors: List[str] = []
    domain_ok = 0
    print("\n========== {} ==========".format(identity), flush=True)

    stages_per_domain = 3 + (1 if exchange_plan != "none" else 0)
    total_stages = len(sites) * stages_per_domain
    stage_no = 0

    for domain in sites:
        current_ua = USER_AGENT
        log("[账号{}] 站点 {} 开始".format(index, domain))

        stage_no += 1
        prefix = "[账号{}][{}/{}]".format(index, stage_no, total_stages)
        stats["total"] += 1

        def status_action(domain=domain, ua=current_ua):
            days, found = legacy_query_status(domain, cookie, timeout, ua)
            nonlocal identity
            if found:
                identity = mask_identity(found)
                return "success", "身份：{}；剩余：{}".format(identity, days)
            return "success", "剩余：{}".format(days)

        outcome, message = legacy_run_stage(prefix, "查询剩余天数", dry_run, status_action)
        if outcome == "skipped":
            stats["skipped"] += 1
        elif outcome == "success":
            stats["success"] += 1
        else:
            stats["failed"] += 1
            errors.append("{}:{}".format(domain, message))
            # 普通状态故障保留后续签到；站点验证由请求层停止。

        stage_no += 1
        prefix = "[账号{}][{}/{}]".format(index, stage_no, total_stages)
        stats["total"] += 1
        checkin_outcome = "failure"

        def checkin_action(domain=domain):
            nonlocal checkin_outcome
            outcome_local, msg, points = legacy_perform_checkin(domain,cookie,timeout)
            checkin_outcome = outcome_local
            detail = msg if points in ("0", "") else "{}，获得 {} 积分".format(msg, points)
            return outcome_local, detail

        outcome, message = legacy_run_stage(prefix, "执行签到", dry_run, checkin_action)
        if outcome == "skipped":
            stats["skipped"] += 1
            if dry_run:
                domain_ok += 1
        elif outcome == "alreadyComplete":
            stats["already"] += 1
            domain_ok += 1
        elif outcome == "success":
            stats["success"] += 1
            domain_ok += 1
        else:
            stats["failed"] += 1
            errors.append("{}:{}".format(domain, message))

        stage_no += 1
        prefix = "[账号{}][{}/{}]".format(index, stage_no, total_stages)
        stats["total"] += 1

        def points_action(domain=domain, ua=current_ua):
            return "success", "总积分：{}".format(legacy_query_points(domain, cookie, timeout, ua))

        outcome, message = legacy_run_stage(prefix, "查询总积分", dry_run, points_action)
        if outcome == "skipped":
            stats["skipped"] += 1
        elif outcome == "success":
            stats["success"] += 1
        else:
            stats["failed"] += 1
            errors.append("{}:{}".format(domain, message))

        if exchange_plan != "none":
            stage_no += 1
            prefix = "[账号{}][{}/{}]".format(index, stage_no, total_stages)
            stats["total"] += 1
            required = EXCHANGE_PLANS[exchange_plan]

            def exchange_action(domain=domain, ua=current_ua, plan=exchange_plan):
                # 仅在签到成功或已签到后尝试兑换；失败计入统计但不否决账号签到结果
                if checkin_outcome not in ("success", "alreadyComplete"):
                    return "skipped", "签到未成功，跳过兑换"
                outcome_local, msg = legacy_perform_exchange(domain, cookie, timeout, ua, plan)
                if outcome_local != "success":
                    return "failure", "{}（需要约 {} 积分）".format(msg, required)
                return "success", msg

            outcome, message = legacy_run_stage(
                prefix,
                "积分兑换 {}".format(exchange_plan),
                dry_run,
                exchange_action,
            )
            if outcome == "skipped":
                stats["skipped"] += 1
            elif outcome == "success":
                stats["success"] += 1
            else:
                stats["failed"] += 1
                errors.append("{}:{}".format(domain, message))
                log(
                    "[账号{}] {} 兑换未成功，不影响签到业务判定".format(
                        index, ICONS["warning"]
                    )
                )

    elapsed = time.monotonic() - started
    # 账号成功：每个配置站点的签到均为成功/重复（或断网预演跳过）；状态/积分/兑换失败不否决
    ok = domain_ok == len(sites)
    if dry_run and ok:
        result = "DRY_RUN"
    elif ok:
        result = "SUCCESS"
    else:
        result = "FAILED"
    log(
        "[账号{}] 身份={}；结果={}；总任务={}，成功={}，已完成={}，跳过={}，失败={}，耗时={:.2f}秒".format(
            index,
            identity,
            result,
            stats["total"],
            stats["success"],
            stats["already"],
            stats["skipped"],
            stats["failed"],
            elapsed,
        )
    )
    return {
        "index": index,
        "identity": identity,
        "ok": ok,
        "stats": stats,
        "elapsed": elapsed,
        "errors": errors,
    }


def notification_selected() -> bool:
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return True
    raw = os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "")
    if not raw.strip():
        return False
    selectors = [part for part in re.split(r"[,;\s]+", raw.strip()) if part]
    script_path = str(Path(__file__).as_posix())
    names = {
        CATALOG_ID, Path(__file__).name, "candidate.py", "checkin.py",
        "glados.py", "glados_checkin.py", "scripts/glados.py", script_path,
        "6c2dc52b4d88710b", "scripts/glados_railgun.py", "glados_railgun.py", "glados_railgun",
    }
    for selector in selectors:
        if selector == "*":
            return True
        if any(fnmatch.fnmatch(name, selector) for name in names):
            return True
    return False


def notification_enabled() -> bool:
    if LEGACY_SITES and "QINGLONG_NOTIFY" not in os.environ and "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return False
    value = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if value in FALSE_VALUES or (LEGACY_SITES and value == "n"):
        return False
    if value not in TRUE_VALUES and value != "auto" and not (LEGACY_SITES and value == "y"):
        log("⚠️ QINGLONG_NOTIFY 值无效，按 auto 处理")
    return notification_selected()


def python_notifier_paths() -> List[Path]:
    paths: List[Path] = []
    notify_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if notify_dir:
        paths.append(Path(notify_dir) / "notify.py")
    paths.extend([Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")])
    return paths


def js_notifier_paths() -> List[Path]:
    paths: List[Path] = []
    notify_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if notify_dir:
        paths.append(Path(notify_dir) / "sendNotify.js")
    paths.extend([Path("/ql/data/scripts/sendNotify.js"), Path("/ql/scripts/sendNotify.js")])
    return paths


def send_notification(title: str, body: str, dry_run: bool) -> str:
    if not notification_enabled():
        log("通知状态：已按 QINGLONG_NOTIFY 或脚本选择规则关闭")
        return "disabled"
    if dry_run:
        log("通知状态：断网预演中仅生成脱敏通知摘要，不调用通知网络")
        return "dry-run"

    python_runner = (
        "import importlib,importlib.util,json,sys;"
        "sys.path.insert(0,sys.argv[2]);"
        "p=sys.argv[1];"
        "s=importlib.util.spec_from_file_location('qinglong_notify',p) if p else None;"
        "m=importlib.util.module_from_spec(s) if s else importlib.import_module('notify');"
        "s.loader.exec_module(m) if s else None;"
        "a=json.load(sys.stdin);m.send(a['title'],a['body'])"
    )
    paths = [None] + [path for path in python_notifier_paths() if path.is_file()]
    for path in paths:
        try:
            completed = subprocess.run(
                [sys.executable, "-c", python_runner, str(path) if path else "", str(Path(__file__).resolve().parent)],
                input=json.dumps({"title": title, "body": body}, ensure_ascii=False),
                text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=30, check=False,
            )
            if completed.returncode == 0:
                log("通知状态：{} 已调用".format("notify.py" if path else "notify.send"))
                return "sent"
        except Exception:
            continue

    node = shutil.which("node")
    if node:
        js_runner = (
            "const n=require(process.argv[1]);"
            "Promise.resolve(n.sendNotify(process.argv[2],process.argv[3]))"
            ".then(()=>process.exit(0)).catch(()=>process.exit(1));"
        )
        for path in js_notifier_paths():
            if not path.is_file():
                continue
            try:
                result = subprocess.run(
                    [node, "-e", js_runner, str(path), title, body],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=30,
                    check=False,
                )
                if result.returncode == 0:
                    log("通知状态：sendNotify.js 已调用")
                    return "sent"
            except Exception:
                continue

    log("⚠️ 通知状态：未找到可用通知器或通知发送失败，不改变业务退出码")
    return "unavailable"


def notify_summary(title: str, body: str, dry_run: bool) -> str:
    state = send_notification(title, body, dry_run)
    if dry_run or not notification_enabled() or not os.getenv("FEISHU_WEBHOOK", "").strip():
        return state
    try:
        webhook = os.environ["FEISHU_WEBHOOK"].strip()
        url = urllib.parse.urlsplit(webhook)
        if (url.scheme != "https" or url.hostname not in ("open.feishu.cn", "open.larksuite.com")
                or not url.path.startswith("/open-apis/bot/v2/hook/") or url.username or url.password
                or url.port not in (None, 443) or url.query or url.fragment):
            raise RuntimeError("飞书 webhook 必须是官方 HTTPS 自定义机器人地址")
        payload = {"msg_type": "text", "content": {"text": title + "\n" + body}}
        secret = os.getenv("FEISHU_SECRET", "").strip()
        if secret:
            timestamp = str(int(time.time()))
            key = (timestamp + "\n" + secret).encode("utf-8")
            payload.update(timestamp=timestamp, sign=base64.b64encode(hmac.new(key, b"", hashlib.sha256).digest()).decode("ascii"))
        response = request_json("POST", webhook, "", 15, payload)
        keys = [key for key in ("StatusCode", "code", "errcode") if key in response]
        if not keys or any(type(response[key]) is not int or response[key] != 0 for key in keys):
            raise RuntimeError("飞书未返回业务成功状态")
        log("通知状态：飞书已发送")
        return state + "+feishu-sent"
    except Exception:
        log("⚠️ 飞书通知失败，不改变业务退出码")
        return state + "+feishu-failed"


def print_summary(summary: Dict[str, Any]) -> None:
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)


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


def main() -> int:
    PROTECTED_DOMAINS.clear()
    overall_started = time.monotonic()
    started_at = now_text()
    dry_run = truthy("GLADOS_DRY_RUN") or os.getenv("GLADOS_RAILGUN_DRY_RUN", "").strip().lower() in TRUE_VALUES | {"y"}
    print("=" * 56)
    _ql_log_print("{} | 独立维护版".format(TASK_NAME))
    _ql_log_print("🚀 开始时间：{}".format(started_at))
    _ql_log_print("运行模式：{}".format("DRY_RUN（完全断网）" if dry_run else "LIVE"))
    print("=" * 56, flush=True)

    try:
        configure()
        timeout = parse_timeout()
        accounts = list(dict.fromkeys(load_accounts()))
    except ValueError as exc:
        log("账号数量：0")
        log("[0/0] ❌ 配置错误：{}".format(safe_business_text(exc)))
        body = "账号总数：0；成功：0；失败：1；状态：配置错误"
        footer, _ = random_text(dry_run=True,timeout=3.0)
        notify_state = notify_summary(TASK_NAME, body + "\n" + footer, dry_run)
        finished_at = now_text()
        print("-" * 56)
        _ql_log_print("账号结果：总数 0，成功 0，失败 1")
        _ql_log_print("子任务结果：总数 0，成功 0，已完成 0，跳过 0，失败 0")
        _ql_log_print("总耗时：{:.2f}秒".format(time.monotonic() - overall_started))
        _ql_log_print("完成时间：{}".format(finished_at))
        _ql_log_print("通知状态：{}".format(notify_state))
        _ql_log_print("最终状态：CONFIG_ERROR")
        print_summary({
            "status": "configuration-error",
            "mode": "dry-run" if dry_run else "live",
            "accounts": {"total": 0, "success": 0, "failed": 1},
            "tasks": {"total": 0, "success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0},
            "notification": notify_state,
            "startedAt": started_at,
            "finishedAt": finished_at,
        })
        print(footer,flush=True)
        return 2

    log("账号数量：{}".format(len(accounts)))
    log("站点：{}；积分查询：{}；兑换计划：{}；超时：{}秒；重试：{}".format(
        ",".join(LEGACY_SITES) if LEGACY_SITES else SITE_KEY,
        "开" if LEGACY_SITES or POINTS_ENABLED else "关",
        EXCHANGE_PLAN,
        int(timeout) if timeout == int(timeout) else timeout,
        RETRIES,
    ))
    if LEGACY_SITES:
        log("归档显式站点：{}；仅使用 GLADOS_COOKIES；按签到结果判定账号".format(",".join(LEGACY_SITES)))
        results = [legacy_run_account(i, cookie, LEGACY_SITES, EXCHANGE_PLAN, timeout, dry_run)
                   for i, cookie in enumerate(accounts, 1)]
    else:
        results = [run_account(i, cookie, timeout, dry_run) for i, cookie in enumerate(accounts, 1)]
    account_skipped = sum(not dry_run and item["stats"]["total"] == item["stats"]["skipped"] for item in results)
    account_success = sum(item["ok"] and (dry_run or item["stats"]["total"] != item["stats"]["skipped"]) for item in results)
    account_failed = len(results) - account_success - account_skipped
    task_stats = {
        key: sum(item["stats"][key] for item in results)
        for key in ("total", "success", "already", "skipped", "failed")
    }
    if dry_run and account_failed == 0:
        status = "dry-run"
        exit_code = 0
    elif account_failed == 0:
        status = "success"
        exit_code = 0
    elif account_success:
        status = "partial-failure"
        exit_code = 1
    else:
        status = "failure"
        exit_code = 1

    body = "账号总数：{}；成功：{}；失败：{}；跳过：{}；状态：{}".format(
        len(results),account_success,account_failed,account_skipped,status)
    footer, _ = random_text(dry_run=dry_run or bool(PROTECTED_DOMAINS),timeout=3.0)
    notify_state = notify_summary(TASK_NAME,body+"\n"+footer,dry_run)
    finished_at = now_text()
    elapsed = time.monotonic() - overall_started
    print("\n" + "-" * 56)
    _ql_log_print("账号结果：总数 {}，成功 {}，失败 {}，跳过 {}".format(len(results),account_success,account_failed,account_skipped))
    _ql_log_print(
        "子任务结果：总数 {total}，成功 {success}，已完成 {already}，跳过 {skipped}，失败 {failed}".format(
            **task_stats
        )
    )
    _ql_log_print("总耗时：{:.2f}秒".format(elapsed))
    _ql_log_print("完成时间：{}".format(finished_at))
    _ql_log_print("通知状态：{}".format(notify_state))
    _ql_log_print("最终状态：{}".format(status.upper()))
    print_summary({
        "status": status,
        "mode": "dry-run" if dry_run else "live",
        "accounts": {"total":len(results),"success":account_success,"failed":account_failed,"skipped":account_skipped},
        "tasks": {
            "total": task_stats["total"],
            "success": task_stats["success"],
            "alreadyComplete": task_stats["already"],
            "skipped": task_stats["skipped"],
            "failed": task_stats["failed"],
        },
        "notification": notify_state,
        "elapsedSeconds": round(elapsed, 3),
        "startedAt": started_at,
        "finishedAt": finished_at,
    })
    print(footer,flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
