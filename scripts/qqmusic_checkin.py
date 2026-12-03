#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: QQ音乐超级会员福利站签到
# cron: 22 9 * * *
#
# 来源：cbywyz/ha-qqmusic-checkin qqmusic_checkin.py（MIT）
# https://github.com/cbywyz/ha-qqmusic-checkin
# 提交：84511ec5a8b82a453cea8ec28492dfe8a68b0b29
#
# 协议与签名算法出处见上游 THIRD_PARTY_NOTICES.md（LDP924/auto-checkin，
# @jixunmoe/qmweb-sign）。本维护版去掉 Home Assistant 部署依赖、外置通知渠道
# 与默认磁盘凭据落盘，改为青龙环境变量、断网预演、时间轴日志与青龙通知。
#
# SPDX-License-Identifier: MIT
#
# MIT License
#
# Copyright (c) cbywyz / ha-qqmusic-checkin contributors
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
"""QQ音乐「超级会员 / 会员星动福利站」每日签到（青龙独立维护版）。

功能：
  1. 任务中心每日签到（成长值）
  2. 福利站每日签到 + 成长值 / 周·月里程碑提示
  3. 星愿礼券（502 任务）探券池并领取当日可领券
  4. 星愿赛季旅程激励（心愿值达标档位）
  5. 月度里程碑（签满目标天数后领取）
  6. 月度好礼池（有库存才领）
  7. 会员臻享抽奖（有抽奖券时抽至清零，上限 50）

环境变量：
  QM_ACCOUNT     必填（规范）。每行一个账号：uin|qm_keyst
                 只按第一个 | 分割；禁止用 &、@ 分账号。
                 uin 为 QQ 号 / musicid；qm_keyst 以 Q_H_L_ 开头，
                 可从已登录 QQ音乐 Web/App 请求 Cookie 中抓取。
  QM_KEY         可选兼容。多行 qm_keyst；需配合 QM_UIN。
  QM_UIN         可选兼容。单行共用 UIN，或多行与 QM_KEY 一一对应。
  QM_FEATURES    可选。逗号分隔启用模块，缺省全部启用：
                 task_center_sign,vip_station_sign,coupon,incentives,
                 month_milestone,monthly_gift,lottery
  QM_CHECK_ONLY  1/true/yes/on 只查询状态，不执行签到/领取/抽奖
                 （凭证续期仍可能发生；断网预演下不联网）。
  QM_CACHE_DIR   可选。启用时缓存续期后的 musickey（权限 0600）；
                 未设置则不落盘，仅会话内续期。
  QM_TIMEOUT     单次 HTTP 超时秒数，默认 20，范围 5~60。
  QM_RETRY       单次请求失败重试次数，默认 2，范围 0~5。
  QM_DRY_RUN     1/true/yes/on 完全断网预演。
  QINGLONG_NOTIFY / QINGLONG_NOTIFY_SCRIPTS / QINGLONG_NOTIFY_DIR 见通知策略

设计原则（沿用上游）：
  * 先探后做：写操作前先查状态，已签 / 已领不重复写请求
  * 单项隔离：任一模块出错不影响其余模块
  * 不伪造播放、不刷量、不碰补签
  * 绝不打印 qm_keyst / Cookie / Token / 原始响应
"""

from __future__ import annotations

_QL_LOG_TITLE = 'QQ音乐超级会员福利站签到'
_QL_LOG_MODE_VARS = ('QM_DRY_RUN',)
_QL_LOG_SCHEMA = (('taskStatistics', 'tasks'), ('accountStatistics', 'accounts'), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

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

import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from base64 import b64encode
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from hashlib import sha1
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CATALOG_ID = "1560f1e922d139e6"
TASK_NAME = "QQ音乐超级会员福利站签到"
PUBLISH_PATH = "scripts/qqmusic_checkin.py"
PUBLISH_FILENAME = "qqmusic_checkin.py"
API_URL = "https://u6.y.qq.com/cgi-bin/musics.fcg"
UA = "QQMusic 20090008(android 15)"
CN_TZ = timezone(timedelta(hours=8))

CODE_OK = 0
CODE_ALREADY_SIGNED = 14822150
CODE_COUPON_CLAIMED = 14816772
CODE_LOGIN_EXPIRED = 2000

SENSITIVE_RE = re.compile(r"Q_H_L_[A-Za-z0-9_\-=+/]{6,}")
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
DEFAULT_FEATURES = {
    "task_center_sign": True,
    "vip_station_sign": True,
    "coupon": True,
    "incentives": True,
    "month_milestone": True,
    "monthly_gift": True,
    "lottery": True,
}
FEATURE_ORDER = [
    ("task_center_sign", "任务中心签到"),
    ("vip_station_sign", "福利站签到"),
    ("coupon", "星愿礼券"),
    ("incentives", "旅程激励"),
    ("month_milestone", "月里程碑"),
    ("monthly_gift", "月度好礼"),
    ("lottery", "臻享抽奖"),
]
SECRETS: List[str] = []


def now_cn() -> datetime:
    return datetime.now(CN_TZ)


def now_text() -> str:
    return now_cn().strftime("%Y-%m-%d %H:%M:%S%z")


def clock() -> str:
    return now_cn().strftime("%H:%M:%S")


def log(message: str) -> None:
    _ql_log_print("[{}] {}".format(clock(), message), flush=True)


def truthy(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in TRUE_VALUES


def remember_secret(value: str) -> None:
    value = (value or "").strip()
    if not value:
        return
    SECRETS.append(value)
    if len(value) >= 8:
        SECRETS.append(value)
    for part in re.split(r"[;&]", value):
        part = part.strip()
        if "=" in part:
            _, rhs = part.split("=", 1)
            rhs = rhs.strip()
            if len(rhs) >= 4:
                SECRETS.append(rhs)
        elif len(part) >= 8:
            SECRETS.append(part)


def redact(text: Any, limit: int = 220) -> str:
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    value = SENSITIVE_RE.sub("Q_H_L_***REDACTED***", value)
    for secret in sorted({item for item in SECRETS if item}, key=len, reverse=True):
        if secret and secret in value:
            value = value.replace(secret, "[已隐藏]")
    value = re.sub(
        r"(?i)(cookie|token|authorization|qm_keyst|musickey|access_token|openid)\s*[:=]\s*[^\s,;|&]+",
        "[敏感字段已隐藏]",
        value,
    )
    value = re.sub(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", value)
    return value[:limit] if value else "未提供业务消息"


def parse_timeout() -> float:
    raw = os.getenv("QM_TIMEOUT", "20").strip() or "20"
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError("QM_TIMEOUT 必须是 5 到 60 的整数") from exc
    if value < 5 or value > 60:
        raise ValueError("QM_TIMEOUT 必须是 5 到 60 的整数")
    return float(value)


def parse_retry() -> int:
    raw = os.getenv("QM_RETRY", "2").strip() or "2"
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError("QM_RETRY 必须是 0 到 5 的整数") from exc
    if value < 0 or value > 5:
        raise ValueError("QM_RETRY 必须是 0 到 5 的整数")
    return value


def parse_features() -> Dict[str, bool]:
    raw = os.getenv("QM_FEATURES", "").strip()
    features = dict(DEFAULT_FEATURES)
    if not raw:
        return features
    enabled = {part.strip() for part in raw.split(",") if part.strip()}
    unknown = enabled - set(DEFAULT_FEATURES)
    if unknown:
        raise ValueError("QM_FEATURES 含未知模块：" + ",".join(sorted(unknown)))
    for key in features:
        features[key] = key in enabled
    if not any(features.values()):
        raise ValueError("QM_FEATURES 至少需要启用一个模块")
    return features


def first_account_by_uin(accounts):
    selected = {}
    for account in accounts:
        selected.setdefault(account['uin'],account)
    return list(selected.values())


def load_accounts() -> List[Dict[str, str]]:
    accounts: List[Dict[str, str]] = []
    primary = os.getenv("QM_ACCOUNT", "")
    if primary.strip():
        for line_no, line in enumerate(primary.splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "|" not in line:
                raise ValueError(
                    "QM_ACCOUNT 第 {} 行格式无效，应为 uin|qm_keyst（只按首个 | 分割）".format(
                        line_no
                    )
                )
            uin, key = line.split("|", 1)
            uin = uin.strip()
            key = key.strip()
            if not uin.isdigit() or len(uin) < 5:
                raise ValueError("QM_ACCOUNT 第 {} 行 UIN 无效".format(line_no))
            if not key.startswith("Q_H_L_") or len(key) < 16:
                raise ValueError(
                    "QM_ACCOUNT 第 {} 行 qm_keyst 无效（应以 Q_H_L_ 开头）".format(line_no)
                )
            remember_secret(key)
            accounts.append({"uin": uin, "qm_keyst": key, "source": "QM_ACCOUNT"})
        if accounts:
            return first_account_by_uin(accounts)
        raise ValueError("QM_ACCOUNT 已设置但没有有效账号行")

    keys = [k.strip() for k in (os.getenv("QM_KEY") or "").splitlines() if k.strip()]
    uin_raw = (os.getenv("QM_UIN") or "").strip()
    if keys and uin_raw:
        uins = [u.strip() for u in uin_raw.splitlines() if u.strip()]
        if len(uins) == 1:
            pairs = [(uins[0], k) for k in keys]
        elif len(uins) == len(keys):
            pairs = list(zip(uins, keys))
        else:
            raise ValueError("兼容模式要求 QM_UIN 单行共用，或与 QM_KEY 行数一致")
        for idx, (uin, key) in enumerate(pairs, 1):
            if not uin.isdigit() or len(uin) < 5:
                raise ValueError("QM_UIN 第 {} 个 UIN 无效".format(idx))
            if not key.startswith("Q_H_L_") or len(key) < 16:
                raise ValueError("QM_KEY 第 {} 行 qm_keyst 无效".format(idx))
            remember_secret(key)
            accounts.append({"uin": uin, "qm_keyst": key, "source": "QM_KEY+QM_UIN"})
        return first_account_by_uin(accounts)

    raise ValueError(
        "未配置凭证：请设置 QM_ACCOUNT（每行 uin|qm_keyst），"
        "或兼容别名 QM_KEY + QM_UIN"
    )


def time33(s: str) -> int:
    h = 5381
    for c in s:
        h += (h << 5) + ord(c)
        h &= 0xFFFFFFFF
    return h & 0x7FFFFFFF


def zzc(payload: str) -> str:
    h = sha1(payload.encode()).hexdigest().upper()
    p1 = "".join(h[i] for i in (23, 14, 6, 36, 16, 7, 19))
    p2 = "".join(h[i] for i in (16, 1, 32, 12, 19, 27, 8, 5))
    p3 = bytes(
        v ^ int(h[i * 2 : i * 2 + 2], 16)
        for i, v in enumerate(
            (
                89,
                39,
                179,
                150,
                218,
                82,
                58,
                252,
                177,
                52,
                186,
                123,
                120,
                64,
                242,
                133,
                143,
                161,
                121,
                179,
            )
        )
    )
    return "zzc{}{}{}".format(
        p1, re.sub(rb"[\\/+=]", b"", b64encode(p3)).decode(), p2
    ).lower()


@dataclass
class StepResult:
    key: str
    name: str
    ok: bool
    detail: str
    state: str = "success"
    gained: int = 0


@dataclass
class AccountResult:
    index: int
    identity: str
    ok: bool
    steps: List[StepResult] = field(default_factory=list)
    elapsed: float = 0.0
    errors: List[str] = field(default_factory=list)

    @property
    def stats(self) -> Dict[str, int]:
        stats = {
            "total": len(self.steps),
            "success": 0,
            "already": 0,
            "skipped": 0,
            "failed": 0,
        }
        for step in self.steps:
            if step.state == "alreadyComplete":
                stats["already"] += 1
            elif step.state == "skipped":
                stats["skipped"] += 1
            elif step.ok:
                stats["success"] += 1
            else:
                stats["failed"] += 1
        return stats


class ServiceStop(RuntimeError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class QMClient:
    def __init__(
        self,
        key: str,
        uin: str,
        timeout: float,
        retry: int,
        cache_dir: Optional[str] = None,
    ):
        self.uin = str(uin).strip()
        self.key = str(key).strip()
        self.timeout = timeout
        self.retry = retry
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.cache = (
            self.cache_dir / "qmkey_{}.txt".format(self.uin) if self.cache_dir else None
        )
        self.rescue: Dict[str, str] = {}
        if self.cache:
            cached = self._read_cache()
            if cached:
                self.key, self.rescue = cached
                remember_secret(self.key)

    def _read_cache(self) -> Optional[Tuple[str, Dict[str, str]]]:
        if not self.cache:
            return None
        try:
            lines = self.cache.read_text(encoding="utf-8").splitlines()
            if lines and lines[0].strip().startswith("Q_H_L_"):
                rescue: Dict[str, str] = {}
                if len(lines) > 1:
                    try:
                        data = json.loads(lines[1])
                        if data.get("openid") and data.get("access_token"):
                            rescue = {
                                "openid": str(data["openid"]),
                                "access_token": str(data["access_token"]),
                            }
                            remember_secret(rescue["access_token"])
                            remember_secret(rescue["openid"])
                    except (ValueError, TypeError):
                        pass
                return lines[0].strip(), rescue
        except OSError:
            pass
        return None

    def _save_cache(self, rescue: Optional[Dict[str, str]] = None) -> None:
        if not self.cache or not self.cache_dir:
            return
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            extra = (
                json.dumps(rescue or {}, separators=(",", ":")) if rescue else ""
            )
            self.cache.write_text(
                self.key + ("\n" + extra if extra else ""), encoding="utf-8"
            )
            try:
                os.chmod(self.cache, 0o600)
            except OSError:
                pass
        except OSError as exc:
            log("{} 凭证缓存写入失败（不影响本次）：{}".format(ICONS["warning"], redact(exc)))

    def _cookie(self) -> str:
        return "qm_keyst={k}; qqmusic_key={k}; p_lskey={k}; uin=o{u}".format(
            k=self.key, u=self.uin
        )

    def _open(self, url: str, data: Optional[bytes], headers: Dict[str, str], tag: str) -> str:
        last: Optional[BaseException] = None
        retries = self.retry if re.match(r'^(?:Get|Query|List)',tag) else 0
        for i in range(retries + 1):
            try:
                req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
                with urllib.request.build_opener(NoRedirect()).open(req, timeout=self.timeout) as resp:
                    raw = resp.read(512 * 1024).decode("utf-8", "replace")
                return raw
            except urllib.error.HTTPError as error:
                with error:
                    if error.code in (301,302,303,307,308,401,403,412,429):
                        raise ServiceStop(f'官方要求登录、人工验证或降低频率（HTTP {error.code}）') from None
                last = error
            except (OSError, ValueError) as exc:
                last = exc
            if i < retries:
                    log(
                        "{} {} 第 {} 次请求失败，稍后重试".format(
                            ICONS["warning"], tag, i + 1
                        )
                    )
                    time.sleep(min(2 * (i + 1), 6))
        raise RuntimeError("{} 请求失败：{}".format(tag, redact(last)))

    def api(self, module: str, method: str, param: Dict[str, Any], comm: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        body = json.dumps(
            {
                "comm": comm
                or {
                    "g_tk": time33(self.key),
                    "uin": int(self.uin),
                    "format": "json",
                    "inCharset": "utf-8",
                    "outCharset": "utf-8",
                    "notice": 0,
                    "platform": "h5",
                    "needNewCode": 1,
                    "ct": 23,
                    "cv": 0,
                },
                "req_0": {"module": module, "method": method, "param": param},
            },
            separators=(",", ":"),
        )
        url = "{}?_={}&sign={}".format(API_URL, int(time.time() * 1000), zzc(body))
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Cookie": self._cookie(),
            "Referer": "https://y.qq.com/",
            "Origin": "https://y.qq.com",
            "User-Agent": UA,
        }
        raw = self._open(url, body.encode(), headers, method)
        try:
            payload = json.loads(raw).get("req_0", {}) or {}
        except ValueError as exc:
            raise RuntimeError("{} 响应不是 JSON".format(method)) from exc
        if str(payload.get('code')) in ('403','412','429') or any(isinstance(payload.get(key),str) and
                re.search(r'验证码|风控|安全验证|操作频繁|captcha', payload[key], re.I) for key in ('msg','message')):
            raise ServiceStop('官方要求人工验证或降低频率')
        if payload.get("code") == CODE_LOGIN_EXPIRED:
            raise RuntimeError("登录态失效（code 2000）：请重新抓包更新 qm_keyst")
        return payload

    def _qq_login(self, param: Dict[str, Any], tag: str = "refresh") -> Dict[str, Any]:
        ds = json.dumps(
            {
                "req1": {
                    "module": "QQConnectLogin.LoginServer",
                    "method": "QQLogin",
                    "param": param,
                }
            },
            separators=(",", ":"),
        )
        url = "{}?sign={}&format=json&inCharset=utf8&outCharset=utf-8&data={}".format(
            API_URL, zzc(ds), urllib.parse.quote(ds)
        )
        headers = {
            "Cookie": self._cookie(),
            "Referer": "https://y.qq.com/",
            "Origin": "https://y.qq.com",
            "User-Agent": UA,
        }
        try:
            raw = self._open(url, None, headers, "QQLogin/" + tag)
            return json.loads(raw).get("req1", {}).get("data", {}) or {}
        except ServiceStop:
            raise
        except Exception as exc:  # noqa: BLE001
            log("{} 续期 {} 异常，沿用当前 key：{}".format(ICONS["warning"], tag, redact(exc)))
            return {}

    def refresh(self) -> None:
        param = {
            "expired_in": 7776000,
            "musicid": int(self.uin),
            "musickey": self.key,
        }
        result = self._qq_login(param)
        new = result.get("musickey", "")
        rescue = {
            "openid": result.get("openid", ""),
            "access_token": result.get("access_token", ""),
        }
        if (not new or new == self.key) and self.rescue:
            param2 = dict(
                param,
                openid=self.rescue["openid"],
                access_token=self.rescue["access_token"],
            )
            result = self._qq_login(param2, tag="rescue")
            new = result.get("musickey", "")
            rescue = {
                "openid": result.get("openid", "") or self.rescue["openid"],
                "access_token": result.get("access_token", "")
                or self.rescue["access_token"],
            }
        if new and new != self.key:
            remember_secret(str(new))
            self.key = str(new)
            if rescue.get("openid") and rescue.get("access_token"):
                remember_secret(str(rescue["access_token"]))
                remember_secret(str(rescue["openid"]))
                self.rescue = {
                    "openid": str(rescue["openid"]),
                    "access_token": str(rescue["access_token"]),
                }
            else:
                self.rescue = {}
            self._save_cache(self.rescue)
            log("{} 凭证续期成功（会话内已更新）".format(ICONS["success"]))
        else:
            log("凭证续期：未取得新 key，沿用当前 key")


class VipStationSigner(QMClient):
    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self._season_value: Optional[int] = None
        self._task_list: List[Dict[str, Any]] = []

    def _season(self) -> int:
        if self._season_value is None:
            data = self.api(
                "music.vipcgi.StarWishTaskCgi",
                "ListStarWishTask",
                {"source": "renewalplay_station"},
            )
            season = (data.get("data") or {}) or {}
            self._season_value = season.get("seasonID") or 7
            self._task_list = season.get("tasks") or []
        return int(self._season_value)

    def module_task_center_sign(self, check_only: bool = False) -> StepResult:
        data = self.api(
            "music.lvz.MuFest13TaskSvr", "EveryDaySignLvzScore", {"Cmd": "qry"}
        )
        ret = (data.get("data") or {}).get("Ret")
        if ret == 20019:
            return StepResult(
                "task_center_sign",
                "任务中心签到",
                True,
                "今日已签到",
                "alreadyComplete",
            )
        if check_only:
            return StepResult(
                "task_center_sign",
                "任务中心签到",
                True,
                "今日未签到（Ret={}）".format(ret),
                "skipped",
            )
        result = self.api(
            "music.lvz.MuFest13TaskSvr", "EveryDaySignLvzScore", {"Cmd": "get"}
        )
        body = result.get("data") or {}
        if body.get("Ret") == 0:
            got = body.get("Total") if isinstance(body.get("Total"), int) else 0
            detail = (
                "签到成功 成长值+{}".format(got)
                if got
                else "签到成功（数值见 App 明细）"
            )
            return StepResult(
                "task_center_sign", "任务中心签到", True, detail, "success", got
            )
        return StepResult(
            "task_center_sign",
            "任务中心签到",
            False,
            "Ret={} {}".format(body.get("Ret"), body.get("Msg", "")),
            "failure",
        )

    def module_vip_sign(self, check_only: bool = False) -> StepResult:
        month = int(now_cn().strftime("%Y%m"))
        data = self.api(
            "music.vipcgi.RenewalPlaySignInCgi",
            "GetMonthSignInData",
            {"month": month},
        )
        body = data.get("data") or {}
        days = {x.get("day"): x.get("signInStatus") for x in (body.get("days") or [])}
        month_days = body.get("signInDays") or sum(1 for v in days.values() if v == 2)
        today = int(now_cn().strftime("%d"))
        if days.get(today) == 2:
            return StepResult(
                "vip_station_sign",
                "福利站签到",
                True,
                "今日已签（本月 {} 天）".format(month_days),
                "alreadyComplete",
            )
        if check_only:
            return StepResult(
                "vip_station_sign",
                "福利站签到",
                True,
                "今日未签（本月 {} 天）".format(month_days),
                "skipped",
            )
        result = self.api(
            "music.vipcgi.RenewalPlaySignInCgi", "RenewalPlaySignIn", {}
        )
        code = result.get("code")
        if code == CODE_OK:
            rd = result.get("data") or {}
            name = ((rd.get("todayIncentive") or {}).get("incentiveName")) or "奖励"
            gained = 0
            match = re.match(r"(\d+)成长值", name)
            if match:
                gained = int(match.group(1))
            extras = []
            for mk, label in (
                ("weekMilestoneIncentive", "周里程碑"),
                ("monthMilestoneIncentive", "月里程碑"),
            ):
                inc = rd.get(mk) or {}
                if inc.get("incentiveName"):
                    extras.append("{}达成：{}".format(label, inc["incentiveName"]))
            detail = "签到成功 {}（本月 {} 天）".format(name, int(month_days or 0) + 1)
            if extras:
                detail += "；" + "；".join(extras)
            return StepResult(
                "vip_station_sign", "福利站签到", True, detail, "success", gained
            )
        if code == CODE_ALREADY_SIGNED:
            return StepResult(
                "vip_station_sign",
                "福利站签到",
                True,
                "今日已签（幂等，本月 {} 天）".format(month_days),
                "alreadyComplete",
            )
        return StepResult(
            "vip_station_sign",
            "福利站签到",
            False,
            "code={}".format(code),
            "failure",
        )

    def module_coupon(self, check_only: bool = False) -> StepResult:
        self._season()
        t502 = next(
            (t for t in (self._task_list or []) if t.get("taskType") == 502), None
        )
        if t502 and t502.get("taskStatus") == 2:
            return StepResult(
                "coupon", "星愿礼券", True, "今日已完成", "alreadyComplete"
            )
        pool = self.api(
            "music.vipcgi.VipRenewalCouponCgi", "QueryVipRenewCouponInfo", {}
        )
        infos = ((pool.get("data") or {}).get("couponInfos")) or []
        ok = [c for c in infos if c.get("status") == 1]
        if check_only:
            return StepResult(
                "coupon",
                "星愿礼券",
                True,
                "可领 {} 张 / 券池共 {} 张".format(len(ok), len(infos)),
                "skipped",
            )
        if not ok:
            return StepResult(
                "coupon",
                "星愿礼券",
                True,
                "券池今日无可领（{} 张全非可领态）".format(len(infos)),
                "skipped",
            )
        pick = ok[int(now_cn().strftime("%d")) % len(ok)]
        result = self.api(
            "music.vipcgi.VipRenewalCouponCgi",
            "ClaimVipRenewCoupon",
            {"couponID": pick.get("couponID")},
        )
        code = result.get("code")
        if code == CODE_OK:
            reward = (t502 or {}).get("taskReward") or 10
            return StepResult(
                "coupon",
                "星愿礼券",
                True,
                "{} 领取成功 +{} 心愿值".format(
                    pick.get("couponName") or "星愿礼券", reward
                ),
                "success",
            )
        if code == CODE_COUPON_CLAIMED:
            return StepResult(
                "coupon", "星愿礼券", True, "今日已领取", "alreadyComplete"
            )
        return StepResult(
            "coupon", "星愿礼券", False, "code={}".format(code), "failure"
        )

    def module_incentives(self, check_only: bool = False) -> StepResult:
        season = self._season()
        data = self.api(
            "music.vipcgi.StarWishLotteryCgi",
            "GetIncentives",
            {"seasonID": season},
        )
        idata = data.get("data") or {}
        score = idata.get("currentScore") or 0
        unlock = [x for x in (idata.get("incentives") or []) if x.get("status") == 1]
        nxt = next(
            (x for x in (idata.get("incentives") or []) if x.get("status") == 5), None
        )
        if check_only:
            return StepResult(
                "incentives",
                "旅程激励",
                True,
                "心愿值 {}，可领档位 {} 个".format(score, len(unlock)),
                "skipped",
            )
        if unlock:
            result = self.api(
                "music.vipcgi.StarWishLotteryCgi",
                "ClaimIncentives",
                {"seasonID": season},
            )
            if result.get("code") == CODE_OK:
                names = "、".join(
                    "{}({}分)".format(x.get("name"), x.get("score")) for x in unlock
                )
                return StepResult(
                    "incentives",
                    "旅程激励",
                    True,
                    "领取成功：{}".format(names),
                    "success",
                )
            return StepResult(
                "incentives",
                "旅程激励",
                False,
                "code={}".format(result.get("code")),
                "failure",
            )
        if nxt:
            return StepResult(
                "incentives",
                "旅程激励",
                True,
                "心愿值 {}/{}（下档 {}）".format(
                    score, nxt.get("score"), nxt.get("name")
                ),
                "skipped",
            )
        return StepResult(
            "incentives",
            "旅程激励",
            True,
            "心愿值 {}，暂无可领档位".format(score),
            "skipped",
        )

    def module_milestone(self, check_only: bool = False) -> StepResult:
        month = int(now_cn().strftime("%Y%m"))
        data = self.api(
            "music.vipcgi.RenewalPlaySignInCgi",
            "GetMonthSignInMilestoneIncentive",
            {"month": month},
        )
        ms = ((data.get("data") or {}).get("incentives")) or []
        if not ms:
            return StepResult(
                "month_milestone", "月里程碑", True, "本月无里程碑配置", "skipped"
            )
        target = ms[0]
        need = target.get("signInDay") or 28
        status = target.get("incentiveStatus")
        md = self.api(
            "music.vipcgi.RenewalPlaySignInCgi",
            "GetMonthSignInData",
            {"month": month},
        )
        mdata = md.get("data") or {}
        days = {x.get("day"): x.get("signInStatus") for x in (mdata.get("days") or [])}
        signed_cnt = mdata.get("signInDays") or sum(1 for v in days.values() if v == 2)
        label = target.get("incentiveName") or "月度奖励"
        if signed_cnt < need and status not in (2, 3):
            return StepResult(
                "month_milestone",
                "月里程碑",
                True,
                "{}/{} 天（{}）".format(signed_cnt, need, label),
                "skipped",
            )
        if check_only:
            return StepResult(
                "month_milestone",
                "月里程碑",
                True,
                "已达标 {}/{} 天（{}）".format(signed_cnt, need, label),
                "skipped",
            )
        result = self.api(
            "music.vipcgi.RenewalPlaySignInCgi",
            "ClaimMilestoneIncentive",
            {"month": month},
        )
        if result.get("code") == CODE_OK:
            return StepResult(
                "month_milestone",
                "月里程碑",
                True,
                "领取：{}".format(label),
                "success",
            )
        return StepResult(
            "month_milestone",
            "月里程碑",
            False,
            "code={}（{}/{} 天达标待领）".format(
                result.get("code"), signed_cnt, need
            ),
            "failure",
        )

    def module_monthly_gift(self, check_only: bool = False) -> StepResult:
        data = self.api(
            "music.vipcgi.VipRenewalMonthGiftCgi",
            "QueryVipRenewalMonthlyGiftPool",
            {},
        )
        pools = (data.get("data") or {}).get("giftPools") or []
        notes: List[str] = []
        claimed: List[str] = []
        for pool in pools:
            gift = pool.get("gift") or {}
            name = gift.get("giftName") or "月度好礼"
            stock = gift.get("availableStock") or 0
            if pool.get("poolStatus") != 3:
                continue
            if stock <= 0:
                ts = gift.get("nextStockRefreshTime") or 0
                nxt = (
                    datetime.fromtimestamp(ts, CN_TZ).strftime("%H:%M")
                    if ts
                    else "未知"
                )
                notes.append("{} 库存0（{} 补货）".format(name, nxt))
                continue
            if check_only:
                notes.append("{} 可领（库存 {}）".format(name, stock))
                continue
            result = self.api(
                "music.vipcgi.VipRenewalMonthGiftCgi",
                "ReceiveVipRenewalMonthlyGift",
                {"giftPoolType": pool.get("poolType"), "tab": "cjhy"},
            )
            if result.get("code") == CODE_OK:
                claimed.append(name)
            else:
                notes.append("{} code={}".format(name, result.get("code")))
        if claimed:
            detail = "领取：" + "、".join(claimed)
            if notes:
                detail += "；" + "；".join(notes)
            return StepResult(
                "monthly_gift", "月度好礼", True, detail, "success"
            )
        detail = "；".join(notes) if notes else "今日无可领好礼"
        return StepResult("monthly_gift", "月度好礼", True, detail, "skipped")

    def module_lottery(self, check_only: bool = False) -> StepResult:
        data = self.api(
            "music.vipcgi.VipRenewalLotteryCgi", "QueryVipRenewDrawInfo", {}
        )
        draws = (data.get("data") or {}).get("lotteryCount") or 0
        if check_only:
            return StepResult(
                "lottery",
                "臻享抽奖",
                True,
                "可用抽奖券 {} 张".format(draws),
                "skipped",
            )
        if not draws:
            return StepResult("lottery", "臻享抽奖", True, "暂无抽奖券", "skipped")
        prizes: List[str] = []
        for _ in range(min(int(draws), 50)):
            result = self.api(
                "music.vipcgi.VipRenewalLotteryCgi",
                "DrawVipRenewActivity",
                {"lotteryPageType": 1},
            )
            if result.get("code") != CODE_OK:
                return StepResult(
                    "lottery",
                    "臻享抽奖",
                    False,
                    "抽奖中断 code={}；已出：{}".format(
                        result.get("code"), "、".join(prizes) or "无"
                    ),
                    "failure",
                )
            prize = ((result.get("data") or {}).get("prize") or {}).get("prizeName")
            prizes.append(prize or "未具名奖品")
            time.sleep(1)
        return StepResult(
            "lottery",
            "臻享抽奖",
            True,
            "抽 {} 次：{}".format(len(prizes), "、".join(prizes)),
            "success",
        )

    def run_modules(
        self, features: Dict[str, bool], check_only: bool
    ) -> List[StepResult]:
        self.refresh()
        handlers = {
            "task_center_sign": self.module_task_center_sign,
            "vip_station_sign": self.module_vip_sign,
            "coupon": self.module_coupon,
            "incentives": self.module_incentives,
            "month_milestone": self.module_milestone,
            "monthly_gift": self.module_monthly_gift,
            "lottery": self.module_lottery,
        }
        results: List[StepResult] = []
        enabled = [(k, n) for k, n in FEATURE_ORDER if features.get(k, True)]
        total = len(enabled)
        blocked = False
        for index, (key, label) in enumerate(enabled, 1):
            stage_started = time.monotonic()
            log("[阶段 {}/{}] 开始：{}".format(index, total, label))
            try:
                step = (StepResult(key,label,True,'账号已安全停止','skipped') if blocked else
                        handlers[key](check_only=check_only))
            except ServiceStop as error:
                blocked = True
                step = StepResult(key,label,False,redact(error),'failure')
            except Exception as exc:  # noqa: BLE001
                step = StepResult(
                    key, label, False, "异常：{}".format(redact(exc)), "failure"
                )
            elapsed = time.monotonic() - stage_started
            icon = ICONS.get(step.state, ICONS["success" if step.ok else "failure"])
            log(
                "[阶段 {}/{}] {} {}：{}（耗时 {:.2f}s）".format(
                    index, total, icon, step.name, step.detail, elapsed
                )
            )
            results.append(step)
        return results


def dry_run_modules(features: Dict[str, bool], check_only: bool) -> List[StepResult]:
    mode = "体检预演" if check_only else "签到预演"
    results: List[StepResult] = []
    enabled = [(k, n) for k, n in FEATURE_ORDER if features.get(k, True)]
    total = len(enabled)
    for index, (key, label) in enumerate(enabled, 1):
        stage_started = time.monotonic()
        log("[阶段 {}/{}] 开始：{}".format(index, total, label))
        detail = "DRY_RUN {}：跳过真实请求，假定配置可解析".format(mode)
        step = StepResult(key, label, True, detail, "skipped")
        elapsed = time.monotonic() - stage_started
        log(
            "[阶段 {}/{}] {} {}：{}（耗时 {:.2f}s）".format(
                index, total, ICONS["skipped"], step.name, step.detail, elapsed
            )
        )
        results.append(step)
    return results


def notification_selected() -> bool:
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return True
    raw = os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "")
    if not raw.strip():
        return False
    selectors = [part for part in re.split(r"[,;\s]+", raw.strip()) if part]
    script_path = str(Path(__file__).as_posix())
    names = {
        CATALOG_ID,
        Path(__file__).name,
        "candidate.py",
        "qqmusic_checkin.py",
        PUBLISH_FILENAME,
        PUBLISH_PATH,
        script_path,
    }
    for selector in selectors:
        if selector == "*":
            return True
        if any(fnmatch.fnmatch(name, selector) for name in names):
            return True
    return False


def notification_enabled() -> bool:
    value = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if value in FALSE_VALUES:
        return False
    if value in TRUE_VALUES:
        return notification_selected()
    if value not in {"", "auto"}:
        log("{} QINGLONG_NOTIFY 值无效，按 auto 处理".format(ICONS["warning"]))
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
    paths.extend(
        [Path("/ql/data/scripts/sendNotify.js"), Path("/ql/scripts/sendNotify.js")]
    )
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
    paths: List[Optional[Path]] = [None] + [
        path for path in python_notifier_paths() if path.is_file()
    ]
    for path in paths:
        try:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    python_runner,
                    str(path) if path else "",
                    str(Path(__file__).resolve().parent),
                ],
                input=json.dumps({"title": title, "body": body}, ensure_ascii=False),
                text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
                check=False,
            )
            if completed.returncode == 0:
                log(
                    "通知状态：{} 已调用".format(
                        "notify.py" if path else "notify.send"
                    )
                )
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

    log(
        "{} 通知状态：未找到可用通知器或通知发送失败，不改变业务退出码".format(
            ICONS["warning"]
        )
    )
    return "unavailable"


def print_summary(summary: Dict[str, Any]) -> None:
    accounts = summary["accounts"]
    status = summary["status"]
    summary["accountStatistics"] = {
        "total": accounts["total"],
        "success": accounts["success"],
        "alreadyComplete": accounts.get("alreadyComplete", 0),
        "skipped": 0 if status == "dry-run" else accounts.get("skipped", 0),
        "dryRunPassed": accounts.get("skipped", 0) if status == "dry-run" else 0,
        "failed": accounts["failed"] if status != "configuration-error" else 0,
    }
    summary["taskStatistics"] = summary["tasks"]
    _ql_log_print(
        "TASK_SUMMARY="
        + json.dumps(summary, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )


def finish_config_error(
    started_at: str, overall_started: float, dry_run: bool, message: str
) -> int:
    log("账号数量：0")
    log("[0/0] {} 配置错误：{}".format(ICONS["failure"], message))
    body = "账号总数：0；成功：0；失败：1；状态：配置错误"
    footer, _ = random_text(dry_run=True, timeout=3)
    notify_state = send_notification(TASK_NAME, body + '\n' + footer, dry_run)
    finished_at = now_text()
    _ql_log_print("-" * 56, flush=True)
    _ql_log_print("账号统计：总数 0，成功 0，失败 0；配置失败 1", flush=True)
    _ql_log_print("任务统计：总数 0，成功 0，已完成 0，跳过 0，失败 0", flush=True)
    _ql_log_print("总耗时：{:.2f}秒".format(time.monotonic() - overall_started), flush=True)
    _ql_log_print("完成时间：{}".format(finished_at), flush=True)
    _ql_log_print("通知状态：{}".format(notify_state), flush=True)
    _ql_log_print("最终状态：CONFIG_ERROR", flush=True)
    print_summary(
        {
            "status": "configuration-error",
            "mode": "dry-run" if dry_run else "live",
            "accounts": {"total": 0, "success": 0, "failed": 1},
            "tasks": {
                "total": 0,
                "success": 0,
                "alreadyComplete": 0,
                "skipped": 0,
                "failed": 0,
            },
            "notification": notify_state,
            "startedAt": started_at,
            "finishedAt": finished_at,
        }
    )
    print(footer, flush=True)
    return 1


def main() -> int:
    overall_started = time.monotonic()
    started_at = now_text()
    dry_run = truthy("QM_DRY_RUN")
    check_only = truthy("QM_CHECK_ONLY")

    _ql_log_print("=" * 56, flush=True)
    _ql_log_print("{} | 独立维护版".format(TASK_NAME), flush=True)
    _ql_log_print("🕒 开始时间：{}".format(started_at), flush=True)
    if dry_run:
        mode_text = "DRY_RUN（完全断网）"
    elif check_only:
        mode_text = "LIVE / CHECK_ONLY（只查不领）"
    else:
        mode_text = "LIVE"
    _ql_log_print("运行模式：{}".format(mode_text), flush=True)
    _ql_log_print("=" * 56, flush=True)

    try:
        timeout = parse_timeout()
        retry = parse_retry()
        features = parse_features()
        accounts = load_accounts()
    except ValueError as exc:
        return finish_config_error(started_at, overall_started, dry_run, str(exc))

    cache_dir = os.getenv("QM_CACHE_DIR", "").strip() or None
    enabled_names = [name for key, name in FEATURE_ORDER if features.get(key, True)]
    log("账号数量：{}".format(len(accounts)))
    log("启用模块：" + "、".join(enabled_names))
    if cache_dir:
        log("凭证缓存目录已启用（仅写入续期后的 musickey）")
    else:
        log("凭证缓存：未启用 QM_CACHE_DIR（不落盘）")

    results: List[AccountResult] = []
    for index, account in enumerate(accounts, 1):
        started = time.monotonic()
        identity = "QQ 尾号 " + account["uin"][-4:]
        log("════ 账号 {}/{} · {} ════".format(index, len(accounts), identity))
        log("账号身份：{}".format(identity))
        if dry_run:
            steps = dry_run_modules(features, check_only)
            item = AccountResult(
                index=index,
                identity=identity,
                ok=True,
                steps=steps,
                elapsed=time.monotonic() - started,
            )
        else:
            try:
                signer = VipStationSigner(
                    account["qm_keyst"],
                    account["uin"],
                    timeout=timeout,
                    retry=retry,
                    cache_dir=cache_dir,
                )
                steps = signer.run_modules(features, check_only)
                ok = all(step.ok for step in steps)
                errors = [step.detail for step in steps if not step.ok]
                item = AccountResult(
                    index=index,
                    identity=identity,
                    ok=ok,
                    steps=steps,
                    elapsed=time.monotonic() - started,
                    errors=errors,
                )
            except Exception as exc:  # noqa: BLE001
                err = redact(exc)
                log("{} 账号运行失败：{}".format(ICONS["failure"], err))
                item = AccountResult(
                    index=index,
                    identity=identity,
                    ok=False,
                    steps=[StepResult("overall", "整体", False, err, "failure")],
                    elapsed=time.monotonic() - started,
                    errors=[err],
                )
        stats = item.stats
        log(
            "账号统计：总任务 {}，成功 {}，已完成 {}，跳过 {}，失败 {}，耗时 {:.2f}s".format(
                stats["total"],
                stats["success"],
                stats["already"],
                stats["skipped"],
                stats["failed"],
                item.elapsed,
            )
        )
        results.append(item)
        log(f"📊 账号进度 {index}/{len(accounts)} ({index/len(accounts):.1%})")

    good = sum(1 for item in results if item.ok)
    already_accounts = sum(item.ok and item.stats['already'] > 0 and not item.stats['success'] for item in results)
    skipped_accounts = good if dry_run else sum(item.ok and not (item.stats['already'] or item.stats['success']) for item in results)
    success_accounts = good - already_accounts - skipped_accounts
    failed_accounts = len(results) - good
    task_totals = {"total": 0, "success": 0, "already": 0, "skipped": 0, "failed": 0}
    for item in results:
        for key in task_totals:
            task_totals[key] += item.stats[key]

    if dry_run:
        final_status = "DRY-RUN"
        summary_status = "dry-run"
        exit_code = 0 if failed_accounts == 0 else 1
        print("DRY_RUN_OK", flush=True)
    elif failed_accounts == 0:
        final_status = "SUCCESS"
        summary_status = "success"
        exit_code = 0
    elif good == 0:
        final_status = "FAILURE"
        summary_status = "failure"
        exit_code = 1
    else:
        final_status = "PARTIAL_FAILURE"
        summary_status = "partial-failure"
        exit_code = 1

    body = (f"账号总数 {len(results)} · 成功 {success_accounts} · 已完成 {already_accounts} · 跳过 {skipped_accounts} · 失败 {failed_accounts} · {final_status}"
            f"\n任务总数 {task_totals['total']} · 成功 {task_totals['success']} · 已完成 {task_totals['already']} · 跳过 {task_totals['skipped']} · 失败 {task_totals['failed']}")
    footer, _ = random_text(dry_run=dry_run, timeout=3)
    notify_state = send_notification(TASK_NAME, body + '\n' + footer, dry_run)
    finished_at = now_text()

    _ql_log_print("-" * 56, flush=True)
    _ql_log_print(
        "账号统计：总数 {}，成功 {}，已完成 {}，跳过 {}，预演通过 {}，失败 {}".format(
            len(results), success_accounts, already_accounts, 0 if dry_run else skipped_accounts,
            skipped_accounts if dry_run else 0, failed_accounts
        ),
        flush=True,
    )
    _ql_log_print(
        "任务统计：总数 {}，成功 {}，已完成 {}，跳过 {}，失败 {}".format(
            task_totals["total"],
            task_totals["success"],
            task_totals["already"],
            task_totals["skipped"],
            task_totals["failed"],
        ),
        flush=True,
    )
    _ql_log_print("总耗时：{:.2f}秒".format(time.monotonic() - overall_started), flush=True)
    _ql_log_print("完成时间：{}".format(finished_at), flush=True)
    _ql_log_print("通知状态：{}".format(notify_state), flush=True)
    _ql_log_print("最终状态：{}".format(final_status), flush=True)
    print_summary(
        {
            "status": summary_status,
            "mode": "dry-run" if dry_run else "live",
            "accounts": {
                "total": len(results),
                "success": success_accounts,
                "alreadyComplete": already_accounts,
                "skipped": skipped_accounts,
                "failed": failed_accounts,
            },
            "tasks": {
                "total": task_totals["total"],
                "success": task_totals["success"],
                "alreadyComplete": task_totals["already"],
                "skipped": task_totals["skipped"],
                "failed": task_totals["failed"],
            },
            "notification": notify_state,
            "startedAt": started_at,
            "finishedAt": finished_at,
        }
    )
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
