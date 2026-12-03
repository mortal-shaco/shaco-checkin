#!/usr/bin/env python3
# name: 百度网盘签到
# cron: 1 11 * * *
# new Env('百度网盘签到')
# qinglong-notification-tasks: 每日签到, 每日答题, 会员信息查询, App 签到与累计奖励状态查询
"""百度网盘每日签到、每日答题及会员等级和成长值查询。

来源 f1shQAQ/ql-scripts/checkin_baiduwp.py，许可 MIT。
原始接口参考 Sitoi/dailycheckin 的 baiduwp 模块（MIT）。
保留原来源署名，维护版本使用 Python 标准库独立实现 HTTP。
App 状态参考 awakaze/cf-netdisk-signin 的 src/core.js（MIT），
在独立青龙入口内仅复用只读数据约定。

BAIDUWP_COOKIE 每个非空行一个账号，可填完整 Cookie 或 BDUSS 值。
登录 https://pan.baidu.com，使用浏览器开发者工具的网络面板，查看本人
已登录请求的 Cookie 请求头并复制完整值，建议保留 BDUSS 与 STOKEN。
请勿分享该值。仅 BDUSS 的兼容输入可能因服务端要求 STOKEN 而失败。
账号之间仅支持换行，旧的 && 分隔需迁移为换行。同时配置 BAIDUWP_COOKIE
和旧 BAIDU_COOKIE 时，两处的不同账号都会执行，同一 BDUSS 只执行一次。
重复账号优先使用含 STOKEN 或其他 Cookie 字段的凭据，完整程度相同时使用
BAIDU_COOKIE。无效行单独报错，其他账号继续执行。
兼容每日任务聚合的 DAILY_ACCOUNTS 中 BAIDUWP|完整 Cookie 或
BAIDUWP|{"cookie":"完整 Cookie"} 行。其他任务仍由聚合脚本运行。
同一 BDUSS 优先使用专用变量中的配置，不同账号继续执行。DAILY_DRY_RUN=1
只预演从 DAILY_ACCOUNTS 迁移的账号，BAIDUWP_DRY_RUN=1 预演全部账号。
专用变量仅含 BDUSS 时，可优先使用相同账号的迁移完整 Cookie（需包含 STOKEN），
仍执行专用账号选定的任务。迁移账号设为仅预演时，专用账号继续使用原 Cookie。
迁移账号保留原聚合的三项网页任务，BAIDUWP_TASKS 仅调整专用变量中的账号。
青龙默认沿用本任务 11:01。要沿用原聚合里的百度网盘 09:41，请只修改本任务
的定时为 41 9 * * *。聚合脚本的其他任务继续原定时，无需新建网盘任务。
原 baiduwangpan_checkin.py 的 02:27 任务迁移至本脚本的 11:01 任务。
BAIDUWP_TASKS 默认执行签到 sign、答题 question 和会员查询 member。
单独选择 mobile-status 时，只查询 App 签到和累计奖励状态。
该查询要求同一账号完整 Cookie 自带唯一的 BAIDUCUID，不合并两行凭据。
BAIDUWP_DRY_RUN 或 BAIDUWANGPAN_DRY_RUN 为真时完全离线预演。
BAIDUWP_DELAY_MAX 或旧 BAIDUWANGPAN_DELAY_MAX 可设置正式运行前的随机等待上限。
QINGLONG_NOTIFY=1 强制尝试青龙通知，0 关闭，默认 auto 仅通知选择器命中的脚本。
QINGLONG_NOTIFY_SCRIPTS 可用目录相对路径、文件名、glob 或目录编号匹配，
支持逗号、分号和空白分隔，* 代表全部，未配置名单时默认名单为空。
QINGLONG_NOTIFY_DIR 可指定含 notify.py 或 sendNotify.js 的青龙通知目录。
通知失败不会覆盖业务退出码，配置错误或任一账号失败均非零退出。

MIT License

Copyright (c) 2026 awakaze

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
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

_QL_LOG_TITLE = '百度网盘签到'
_QL_LOG_MODE_VARS = ('BAIDUWP_DRY_RUN',)
_QL_LOG_SCHEMA = (('steps',), ('',), ('accounts',))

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


import datetime as dt
import fnmatch
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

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

TITLE = "百度网盘签到"
CATALOG_ID = "39580db6919e11a5"
API = "https://pan.baidu.com"
COMMON = {"app_id": "250528", "web": "5"}
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
MAX_RESPONSE = 1024 * 1024
MAX_SCHEDULE_DELAY = 300
ACTION_INTERVAL = 3
MOBILE_STATUS = "mobile-status"
TASK_ALIASES = {
    "sign": "sign", "signin": "sign", "checkin": "sign",
    "question": "question", "quiz": "question", "answer": "question",
    "member": "member", "vip": "member", "summary": "member", "info": "member",
    MOBILE_STATUS: MOBILE_STATUS,
}
DETAIL_STATES = {
    "success": "success", "alreadyComplete": "already_complete", "skipped": "skipped", "failure": "failed",
}
ICONS = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️", "failure": "❌"}
BUSINESS_CODE_FIELDS = ("errno", "err_no", "error_code", "code")
MESSAGE_FIELDS = ("show_msg", "error_msg", "errmsg", "message", "msg")
RESPONSE_CONTAINERS = ("data", "result")
COMPLETION_FIELDS = {
    *BUSINESS_CODE_FIELDS, *MESSAGE_FIELDS, *RESPONSE_CONTAINERS,
    "request_id", "requestId", "server_time", "serverTime",
}
SIGN_PHASE = "每日签到"
QUESTION_PHASE = "读取每日题目"
ANSWER_PHASE = "提交每日答案"
REQUEST_PHASES = {
    "/rest/2.0/membership/level": SIGN_PHASE,
    "/act/v2/membergrowv2/getdailyquestion": QUESTION_PHASE,
    "/act/v2/membergrowv2/answerquestion": ANSWER_PHASE,
    "/rest/2.0/membership/user": "会员信息查询",
    "/coins/taskcenter/signinlist": "App 签到状态查询",
}
SIGN_COMPLETED = {"今日已签到", "今天已签到", "已经签到", "已签到", "重复签到"}
QUESTION_COMPLETED = {"今日已答题", "今天已答题", "已经答过", "已答题", "已回答"}
COMPLETION_MESSAGES = {SIGN_PHASE: SIGN_COMPLETED, QUESTION_PHASE: QUESTION_COMPLETED, ANSWER_PHASE: QUESTION_COMPLETED}


class TaskError(Exception):
    """只携带本地生成的脱敏错误。"""


class BusinessCodeError(TaskError):
    """官方接口返回了非零业务码。"""


class AlreadyComplete(TaskError):
    """指定任务的官方接口明确返回已完成。"""


def log(message):
    _ql_log_print(f"[{dt.datetime.now():%H:%M:%S}] {message}", flush=True)


def find_key(value, key):
    if isinstance(value, dict):
        if key in value:
            return value[key]
        for child in value.values():
            result = find_key(child, key)
            if result is not None:
                return result
    elif isinstance(value, list):
        for child in value:
            result = find_key(child, key)
            if result is not None:
                return result
    return None


def numeric_business_code(value):
    if type(value) in (int, str) and re.fullmatch(r"[+-]?[0-9]{1,6}", str(value)):
        return int(value)
    return None


def check_codes(data, phase):
    if not isinstance(data, dict):
        raise TaskError(f"{phase}接口 JSON 结构无效")
    for key in BUSINESS_CODE_FIELDS:
        code = data.get(key)
        if code is not None and (isinstance(code, bool) or str(code) != "0"):
            number = numeric_business_code(code)
            detail = f"（{key}={number}）" if number is not None else "（业务码格式异常）"
            raise BusinessCodeError(f"{phase}接口返回非成功业务码{detail}，请检查登录状态或服务接口")
    for key in RESPONSE_CONTAINERS:
        if isinstance(data.get(key), dict):
            check_codes(data[key], phase)


def confirmed_completion(data, phase):
    allowed_messages = COMPLETION_MESSAGES.get(phase)
    if not allowed_messages:
        return False
    pending = [data]
    codes = set()
    messages = set()
    while pending:
        node = pending.pop()
        if set(node) - COMPLETION_FIELDS:
            return False
        for key in BUSINESS_CODE_FIELDS:
            if node.get(key) is not None:
                code = numeric_business_code(node[key])
                if code is None or code in {-6, -7} or 400 <= abs(code) < 600:
                    return False
                codes.add(code)
        for key in MESSAGE_FIELDS:
            message = node.get(key)
            if message not in (None, ""):
                if not isinstance(message, str):
                    return False
                messages.add(message.strip().rstrip("。！!").strip())
        for key in RESPONSE_CONTAINERS:
            child = node.get(key)
            if isinstance(child, dict):
                pending.append(child)
            elif child is not None:
                return False
    # 只有同一明确业务码、同一任务的无冲突完成回执可覆盖非零错误。
    return len(codes) == 1 and 0 not in codes and bool(messages) and messages <= allowed_messages


def number(value):
    if isinstance(value, bool) or value is None:
        raise TaskError("接口缺少有效数值字段")
    if not re.fullmatch(r"\d+(?:\.\d+)?", str(value)):
        raise TaskError("接口数值字段格式异常")
    return str(value)


def parse_cookie(value, *, allow_bare_bduss=True, require_unambiguous_bduss=False):
    if "&&" in value:
        raise TaskError("账号请使用换行分隔，请将旧的 && 分隔迁移为换行")
    if allow_bare_bduss and not value.startswith("BDUSS=") and re.fullmatch(r"[A-Za-z0-9~._%+/-]+={0,2}", value):
        value = "BDUSS=" + value
    if any(ord(char) < 32 or ord(char) > 255 for char in value):
        raise TaskError("Cookie 含不支持的字符")
    fields = {}
    for item in value.split(";"):
        if not item.strip():
            continue
        key, delimiter, credential = item.strip().partition("=")
        if not delimiter or not key or not credential:
            raise TaskError("Cookie 格式错误")
        if require_unambiguous_bduss and key == "BDUSS" and key in fields and fields[key] != credential:
            raise TaskError("Cookie 包含冲突的 BDUSS 字段")
        fields[key] = credential
    if not fields.get("BDUSS"):
        raise TaskError("Cookie 缺少 BDUSS")
    return value, fields


def daily_options():
    try:
        options = json.loads(os.getenv("DAILY_OPTIONS") or "{}")
    except (ValueError, RecursionError):
        raise TaskError("DAILY_OPTIONS 必须是有效的 JSON 对象") from None
    if not isinstance(options, dict):
        raise TaskError("DAILY_OPTIONS 必须是有效的 JSON 对象")
    settings = options.get("BAIDUWP")
    if settings in (None, False, ""):
        return {}
    if not isinstance(settings, dict) or any(re.search(r"cookie|token|password|phone|url", key, re.I) for key in settings):
        raise TaskError("DAILY_OPTIONS 的 BAIDUWP 选项必须是对象，且不得含凭据")
    return settings


def daily_cookie(payload):
    settings = daily_options()
    if payload.startswith("{"):
        try:
            original = json.loads(payload)
        except (ValueError, RecursionError):
            raise TaskError("BAIDUWP 账号行的 JSON 无效") from None
        if not isinstance(original, dict):
            raise TaskError("BAIDUWP 账号行的 JSON 必须是对象")
    else:
        original = {"cookie": payload}
    config = {**settings, **original}
    # JavaScript treats objects and arrays as true when reading the old proxy option.
    if config.get("proxy") not in (None, False, ""):
        raise TaskError("BAIDUWP 账号行不支持 proxy，请删除此选项")
    cookie = config.get("cookie")
    if not isinstance(cookie, str) or not cookie.strip():
        raise TaskError("BAIDUWP 账号行缺少 Cookie 字符串")
    return cookie.strip()


def daily_account_lines():
    for line in os.getenv("DAILY_ACCOUNTS", "").split("\n"):
        name, delimiter, payload = line.strip().partition("|")
        if delimiter and name.strip().upper() == "BAIDUWP":
            yield payload.strip()


def load_accounts():
    legacy = [line.strip() for line in os.getenv("BAIDU_COOKIE", "").splitlines() if line.strip()]
    primary = [line.strip() for line in os.getenv("BAIDUWP_COOKIE", "").splitlines() if line.strip()]
    allow_daily_upgrade = os.getenv("DAILY_DRY_RUN") != "1"
    accounts = []
    identities = {}
    for lines, source in ((legacy, "legacy"), (primary, "primary"), (daily_account_lines(), "daily")):
        is_daily = source == "daily"
        for line in lines:
            try:
                cookie, fields = parse_cookie(
                    daily_cookie(line) if is_daily else line,
                    allow_bare_bduss=source == "primary", require_unambiguous_bduss=True,
                )
            except TaskError as exc:
                accounts.append((None, str(exc), is_daily))
                continue
            bduss = fields["BDUSS"]
            has_stoken = bool(fields.get("STOKEN"))
            has_extra_fields = len(fields) > 1
            rank = (not is_daily, has_stoken, has_extra_fields, source == "legacy")
            if bduss not in identities:
                identities[bduss] = (len(accounts), rank)
                accounts.append((cookie, "", is_daily))
                continue
            index, previous_rank = identities[bduss]
            dedicated, _, had_extra_fields, prefers_old_variable = previous_rank
            if rank > previous_rank:
                identities[bduss] = (index, rank)
                accounts[index] = (cookie, "", is_daily)
            elif is_daily and allow_daily_upgrade and dedicated and not had_extra_fields and has_stoken:
                if sum(item.strip().partition("=")[0] == "STOKEN" for item in cookie.split(";")) == 1:
                    identities[bduss] = (index, (True, has_stoken, has_extra_fields, prefers_old_variable))
                    accounts[index] = (cookie, "", False)
    return accounts


def account_mobile_cuid(cookie):
    fields = [item.strip().partition("=") for item in cookie.split(";")]
    values = [value for key, _, value in fields if key == "BAIDUCUID"]
    if len(values) != 1 or not values[0] or any(char.isspace() for char in values[0]):
        raise TaskError("App 状态查询需要本人同一账号完整 Cookie 中唯一有效的 BAIDUCUID")
    return values[0]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise TaskError("接口发生重定向，已停止该请求以保护凭据")


class Client:
    def __init__(self, cookie):
        self.cookie = cookie
        self.opener = urllib.request.build_opener(NoRedirect())

    def get(self, path, **params):
        return self._get_json(path, {**COMMON, **params}, {
            "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36",
            "Referer": API + "/wap/svip/growth/task",
            "Accept": "application/json, text/plain, */*",
            "X-Requested-With": "XMLHttpRequest",
        })

    def get_mobile_status(self, cuid):
        data = self._get_json("/coins/taskcenter/signinlist", {"cuid": cuid}, {"Accept": "application/json"})
        code = data.get("errno", data.get("error_code"))
        if type(code) is not int or code != 0:
            raise TaskError("App 状态接口未返回明确成功码")
        return data.get("data")

    def _get_json(self, path, params, headers):
        phase = REQUEST_PHASES[path]
        query = urllib.parse.urlencode(params, doseq=True)
        request = urllib.request.Request(API + path + "?" + query, headers={
            **headers,
            "Cookie": self.cookie,
        })
        try:
            with self.opener.open(request, timeout=15) as response:
                if response.status != 200:
                    raise TaskError(f"{phase}接口 HTTP 状态异常")
                raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                raise TaskError(f"{phase}接口响应超过大小限制")
            data = json.loads(raw.decode("utf-8-sig"))
        except TaskError:
            raise
        except urllib.error.HTTPError as exc:
            status = exc.code
            if type(status) is int and 100 <= status < 600:
                raise TaskError(f"{phase}接口 HTTP {status}") from None
            raise TaskError(f"{phase}接口 HTTP 状态异常") from None
        except Exception:
            raise TaskError(f"{phase}接口请求失败、超时或 JSON 无效") from None
        try:
            check_codes(data, phase)
        except BusinessCodeError:
            if confirmed_completion(data, phase):
                raise AlreadyComplete from None
            raise
        return data


def already_complete(data, phrases):
    # 缺少数值字段时，必须同时有显式成功码及明确的已完成提示。
    code_present = any(str(data.get(key)) == "0" for key in ("errno", "err_no", "error_code", "code"))
    message = find_key(data, "show_msg") or find_key(data, "error_msg") or ""
    return code_present and isinstance(message, str) and any(phrase in message for phrase in phrases)


def signin(client):
    try:
        data = client.get("/rest/2.0/membership/level", method="signin")
    except AlreadyComplete:
        return "alreadyComplete", "今日已签到"
    points = find_key(data, "points")
    if points is not None:
        return "success", "签到成功，成长值 +" + number(points)
    if already_complete(data, ("今日已签到", "今天已签到", "已经签到", "已签到")):
        return "alreadyComplete", "今日已签到"
    raise TaskError("签到未返回成长值或可验证的已完成结果")


def answer_question(client):
    try:
        data = client.get("/act/v2/membergrowv2/getdailyquestion")
    except AlreadyComplete:
        return "alreadyComplete", "今日已答题"
    ask_id = find_key(data, "ask_id")
    answer = find_key(data, "answer")
    if ask_id is None or answer is None:
        if already_complete(data, ("今日已答题", "今天已答题", "已经答过", "已答题")):
            return "alreadyComplete", "今日已答题"
        raise TaskError("每日题目缺少题号或答案，无法确认任务完成")
    if isinstance(ask_id, bool) or not isinstance(ask_id, (str, int)) or not str(ask_id):
        raise TaskError("每日题目题号格式异常")
    answers = answer if isinstance(answer, list) else [answer]
    if not answers or any(isinstance(item, bool) or not isinstance(item, (str, int)) or not str(item) for item in answers):
        raise TaskError("每日题目答案格式异常")
    time.sleep(2)
    try:
        data = client.get("/act/v2/membergrowv2/answerquestion", ask_id=ask_id, answer=answer)
    except AlreadyComplete:
        return "alreadyComplete", "今日已答题"
    score = find_key(data, "score")
    if score is not None:
        return "success", "答题成功，成长值 +" + number(score)
    if already_complete(data, ("今日已答题", "今天已答题", "已经答过", "已答题")):
        return "alreadyComplete", "今日已答题"
    raise TaskError("答题未返回得分或可验证的已完成结果")


def user_info(client):
    data = client.get("/rest/2.0/membership/user", method="query")
    level = number(find_key(data, "current_level"))
    value = number(find_key(data, "current_value"))
    for key in ("nickname", "username", "display_name", "uname", "uk", "public_uid"):
        identity = find_key(data, key)
        if isinstance(identity, (str, int)) and not isinstance(identity, bool) and str(identity):
            identity = str(identity)
            credentials = [item.partition("=")[2] for item in client.cookie.split(";")]
            if any(secret and secret in identity for secret in credentials) or re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", identity):
                continue
            # JSON 转义控制字符，保留官方非敏感身份的文本内容。
            log("账号身份 " + json.dumps(identity, ensure_ascii=False))
            break
    return "success", f"会员等级 {level}，成长值 {value}"


def mobile_status(client):
    data = client.get_mobile_status(account_mobile_cuid(client.cookie))
    if not isinstance(data, dict):
        raise TaskError("App 签到状态响应结构异常")
    signed = data.get("signed_today")
    days = data.get("signin_days")
    rewards = data.get("reward_list")
    if type(signed) is not int or signed not in {0, 1} or type(days) is not int or days < 0:
        raise TaskError("App 签到状态或累计天数无效")
    if not isinstance(rewards, list):
        raise TaskError("累计奖励状态响应结构异常")

    tiers = {}
    for reward in rewards:
        if not isinstance(reward, dict):
            raise TaskError("累计奖励档位格式异常")
        day = reward.get("day")
        received = reward.get("received")
        prizes = reward.get("prize")
        if type(day) is not int or day < 1 or day in tiers:
            raise TaskError("累计奖励档位天数无效或重复")
        if not isinstance(prizes, list) or not prizes or type(received) is not int or not 0 <= received <= len(prizes):
            raise TaskError("累计奖励领取状态无效")
        tiers[day] = (received, len(prizes))

    outstanding = [day for day, (received, total) in tiers.items() if received < total]
    claimable = sum(day <= days for day in outstanding)
    claimed = sum(received for received, _ in tiers.values())
    next_day = min(outstanding, default=None)
    progress = (
        f"；下一未领完档位 {next_day} 天"
        f"，还需 {max(0, next_day - days)} 天"
        if next_day is not None else "；当前无未领完档位"
    )
    return (
        "success",
        f"App 今日{'已签到' if signed else '未签到'}，累计签到 {days} 天；"
        f"服务器记录已领 {claimed} 份奖励，已达标未领完 {claimable} 档{progress}",
    )


STAGES = (
    ("sign", "每日签到", signin),
    ("question", "每日答题", answer_question),
    ("member", "会员信息查询", user_info),
)
MOBILE_STAGE = (MOBILE_STATUS, "App 签到与累计奖励状态查询", mobile_status)


def selected_tasks():
    raw = os.getenv("BAIDUWP_TASKS", "").strip().lower()
    if not raw:
        return [name for name, _, _ in STAGES]
    aliases = {item for item in re.split(r"[,;\s]+", raw) if item}
    if not aliases or aliases - TASK_ALIASES.keys():
        raise TaskError("BAIDUWP_TASKS 支持签到 sign、答题 question、会员查询 member 和只读 mobile-status")
    tasks = {TASK_ALIASES[item] for item in aliases}
    if MOBILE_STATUS in tasks:
        if len(tasks) != 1:
            raise TaskError("只读 mobile-status 必须单独选择")
        return [MOBILE_STATUS]
    return [name for name, _, _ in STAGES if name in tasks]


def schedule_delay():
    raw = os.getenv("BAIDUWP_DELAY_MAX", "").strip() or os.getenv("BAIDUWANGPAN_DELAY_MAX", "").strip() or "0"
    if not re.fullmatch(r"[0-9]{1,3}", raw) or int(raw) > MAX_SCHEDULE_DELAY:
        raise TaskError(f"BAIDUWP_DELAY_MAX 或 BAIDUWANGPAN_DELAY_MAX 须为 0 至 {MAX_SCHEDULE_DELAY} 秒的整数")
    return int(raw)


def notify_enabled():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in FALSE_VALUES:
        return False
    if switch in TRUE_VALUES:
        return True
    selectors = re.split(r"[,;\s]+", os.getenv("QINGLONG_NOTIFY_SCRIPTS", "").strip().lower())
    names = (
        CATALOG_ID, "candidate.py", "checkin_baiduwp.py", "checkin_baiduwp", "scripts/checkin_baiduwp.py",
        "checkin/candidate.py", "checkin/checkin_baiduwp.py", Path(__file__).name.lower(), Path(__file__).as_posix().lower(),
        "d9230b69d9462c7c", "scripts/baiduwangpan_checkin.py", "baiduwangpan_checkin.py", "baiduwangpan_checkin",
    )
    return any(selector and any(fnmatch.fnmatchcase(name, selector) for name in names) for selector in selectors)


def send_notification(body, dry_run):
    if not notify_enabled():
        return "未命中通知名单或全局关闭"
    if dry_run:
        return "离线预演已生成通知摘要，未外发"
    paths = []
    directory = os.getenv("QINGLONG_NOTIFY_DIR")
    if directory:
        paths.append(Path(directory))
    paths.extend((Path("/ql/data/scripts"), Path("/ql/scripts")))
    # 在子进程内加载通知模块，屏蔽模块输出，并限制等待时间。
    python_code = """import importlib.util, json, sys
payload = json.load(sys.stdin)
if len(sys.argv) > 1:
    spec = importlib.util.spec_from_file_location('ql_notify_bridge', sys.argv[1])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
else:
    import notify as module
module.send(payload['title'], payload['body'])
"""
    commands = [[sys.executable, "-c", python_code]]
    for path in paths:
        if (path / "notify.py").is_file():
            commands.append([sys.executable, "-c", python_code, str(path / "notify.py")])
        if (path / "sendNotify.js").is_file():
            js = "let s='';process.stdin.on('data',c=>s+=c);process.stdin.on('end',async()=>{try{const p=JSON.parse(s);await require(process.argv[1]).sendNotify(p.title,p.body)}catch(e){process.exitCode=1}})"
            commands.append(["node", "-e", js, str(path / "sendNotify.js")])
    payload = json.dumps({"title": TITLE, "body": body}, ensure_ascii=False)
    env = os.environ.copy()
    for name in ("BAIDUWP_COOKIE", "BAIDU_COOKIE", "DAILY_ACCOUNTS", "DAILY_OPTIONS"):
        env.pop(name, None)
    for command in commands:
        try:
            result = subprocess.run(command, input=payload, text=True, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=25, check=False, env=env)
            if result.returncode == 0:
                return "已调用青龙通知"
        except (OSError, subprocess.TimeoutExpired):
            continue
    return "通知不可用或发送失败，保留业务退出码"


def main():
    started = time.monotonic()
    dry_switches = {
        name: os.getenv(name, "").strip().lower()
        for name in ("BAIDUWP_DRY_RUN", "BAIDUWANGPAN_DRY_RUN")
    }
    all_accounts_dry_run = any(value in TRUE_VALUES for value in dry_switches.values())
    daily_dry_run = os.getenv("DAILY_DRY_RUN") == "1"
    accounts = load_accounts()
    dry_run = all_accounts_dry_run or (daily_dry_run and bool(accounts) and all(row[2] for row in accounts))
    log(f"========== {TITLE} ==========")
    log(f"🚀 开始时间 {dt.datetime.now():%Y-%m-%d %H:%M:%S}，模式 {'离线预演' if dry_run else '正式执行'}，账号数 {len(accounts)}")
    dedicated_tasks = []
    daily_tasks = [name for name, _, _ in STAGES] if any(row[2] for row in accounts) else []
    has_dedicated = any(not row[2] for row in accounts)
    settings_error = ""
    dedicated_error = ""
    try:
        for name, value in dry_switches.items():
            if value and value not in TRUE_VALUES | FALSE_VALUES:
                raise TaskError(f"{name} 需设置为 1 或 0 等布尔值")
        delay_max = schedule_delay()
    except TaskError as exc:
        settings_error = str(exc)
        log(f"❌ 配置错误，{settings_error}")
    if has_dedicated or not accounts:
        try:
            dedicated_tasks = selected_tasks()
        except TaskError as exc:
            dedicated_error = str(exc)
            log(f"❌ 专用账号配置错误，{dedicated_error}")
    if not accounts:
        log("❌ 配置错误，请设置 BAIDUWP_COOKIE、BAIDU_COOKIE 或 DAILY_ACCOUNTS 中的 BAIDUWP 行")

    dedicated_stages = (MOBILE_STAGE,) if MOBILE_STATUS in dedicated_tasks else STAGES
    report_stages = (*STAGES, MOBILE_STAGE) if daily_tasks and MOBILE_STATUS in dedicated_tasks else dedicated_stages
    tasks = list(dict.fromkeys([*dedicated_tasks, *daily_tasks]))
    totals = dict.fromkeys(DETAIL_STATES, 0)
    task_details = {label: dict.fromkeys(DETAIL_STATES.values(), 0) for _, label, _ in report_stages}
    results = []
    configuration_errors = int(bool(settings_error)) + int(bool(dedicated_error)) + int(not accounts)
    has_run_action = False
    _ql_human_log.account_plan(accounts)
    for index, (cookie, input_error, is_daily) in enumerate(accounts, 1):
        account_start = time.monotonic()
        stats = dict.fromkeys(totals, 0)
        outcomes = {}
        client = None
        account_settings_error = settings_error or ("" if is_daily else dedicated_error)
        account_error = account_settings_error or input_error
        account_dry_run = all_accounts_dry_run or (is_daily and daily_dry_run)
        run_stages = STAGES if is_daily else dedicated_stages
        account_tasks = daily_tasks if is_daily else dedicated_tasks
        stage_count = len(run_stages)
        log(f"账号 {index} 开始")
        if input_error and not account_settings_error:
            configuration_errors += 1
        if account_error:
            stats["failure"] = 1
            log(f"❌ 账号 {index} 配置检查失败，{account_error}")
        for stage_index, (name, label, action) in enumerate(run_stages, 1):
            stage_start = time.monotonic()
            log(f"账号 {index} 阶段 {stage_index}/{stage_count} {label} 开始")
            try:
                if account_error:
                    state, message = "skipped", "配置检查失败"
                elif name not in account_tasks:
                    state, message = "skipped", "未选择此任务"
                elif is_daily and stats["failure"]:
                    state, message = "skipped", "旧聚合账号的前置任务失败"
                elif account_dry_run:
                    if name == MOBILE_STATUS:
                        account_mobile_cuid(cookie)
                    state, message = "skipped", "DRY_RUN_OK 配置有效，离线预演，未调用接口"
                else:
                    if client is None:
                        client = Client(cookie)
                    if has_run_action:
                        time.sleep(ACTION_INTERVAL)
                    elif delay_max:
                        delay = random.randint(0, delay_max)
                        log(f"正式执行前随机等待 {delay} 秒")
                        time.sleep(delay)
                    has_run_action = True
                    state, message = action(client)
            except TaskError as exc:
                state, message = "failure", str(exc)
            except Exception:
                state, message = "failure", "执行异常，详细信息已隐藏以保护凭据"
            stats[state] += 1
            task_details[label][DETAIL_STATES[state]] += 1
            outcomes[label] = {"status": DETAIL_STATES[state], "message": message}
            log(f"{ICONS[state]} 账号 {index} 阶段 {stage_index}/{stage_count} {label}，{message}，耗时 {time.monotonic() - stage_start:.2f} 秒")
        for key in totals:
            totals[key] += stats[key]
        passed = stats["failure"] == 0
        result = {"account": index, "ok": passed, **stats, "tasks": outcomes}
        if account_error:
            result["configurationError"] = account_error
        results.append(result)
        log(f"账号 {index} 统计，总任务 {stage_count}，成功 {stats['success']}，已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，失败 {stats['failure'] - int(bool(account_error))}，耗时 {time.monotonic() - account_start:.2f} 秒")
    succeeded = sum(item["ok"] for item in results)
    failed = len(accounts) - succeeded
    exit_code = 0 if accounts and not failed else 1
    if settings_error or not accounts or (dedicated_error and not daily_tasks):
        status = "configuration-error"
    elif failed:
        status = "partial-failure" if succeeded else "failure"
    else:
        status = "dry-run" if dry_run else "success"
    summary = {
        "task": TITLE, "status": status, "mode": "dry-run" if dry_run else "live", "accounts": len(accounts),
        "success": succeeded, "failure": failed, "configurationErrors": configuration_errors, "steps": totals,
        "selectedTasks": tasks, "task_details": task_details, "results": results, "exitCode": exit_code,
    }
    body = f"{TITLE}\n状态 {status}\n账号总数 {len(accounts)}，通过 {succeeded}，失败 {failed}\n配置错误 {configuration_errors}"
    for label, counts in task_details.items():
        body += f"\n{label}，成功 {counts['success']}，已完成 {counts['already_complete']}，跳过 {counts['skipped']}，失败 {counts['failed']}"
    for result in results:
        outcomes = "；".join(f"{label}：{detail['message']}" for label, detail in result["tasks"].items())
        account_error = result.get("configurationError")
        if account_error:
            outcomes = f"配置错误：{account_error}；{outcomes}"
        body += f"\n账号 {result['account']}：{outcomes}"
    no_notice = settings_error or (dedicated_error and not daily_tasks)
    footer, _ = random_text(dry_run=dry_run or status == "configuration-error", timeout=3.0)
    notification = "运行设置无效，已跳过通知" if no_notice else send_notification(f"{body}\n{footer}", dry_run)
    summary["notification"] = notification
    log("----------------------------------------")
    for line in body.splitlines():
        log(line)
    log(f"通知状态 {notification}")
    log(f"总耗时 {time.monotonic() - started:.2f} 秒，完成时间 {dt.datetime.now():%Y-%m-%d %H:%M:%S}，最终状态 {status}")
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
