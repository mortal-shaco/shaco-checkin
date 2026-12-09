#!/usr/bin/env python3
# name: CodeArts 每日福利领取
# cron: 16 8 * * *
# 上游作者及来源：L0NE-6/CodeArts-Daily，codearts_daily.py
# 许可证：MIT（保留上游署名；所提供源文件无其他版权声明）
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
"""
CodeArts 每日福利领取：每日登录积分与新人一次性注册礼。
CODEARTS_CREDENTIALS：每个非空行一个账号，单行 JSON 或 AK|SK|STS。
从官方 CodeArts 客户端已登录会话取得 access_key_id、secret_access_key、
security_token；不可使用其他应用的永久 AK/SK 替代临时登录凭据。
可在自己设备上查看官方客户端登录态或自己的 HTTPS 登录响应，不分享凭据。
JSON 可含 expiration、domain_id、user_name；续期需 refresh_token 与同次登录的
 oauth_context.pkce_pair.code_verifier、oauth_context.dpop_key_pair.private_key_jwk；
可选 oauth_context.client_id 覆盖默认客户端标识。
保留 camelCase/ak/sk/sts 别名。STS 文本中的 | 不再拆分；不以 &/@ 分隔账号。
续期可选依赖 cryptography（公共 PyPI），不自动安装。
--preview 仅查询，不续期或写台账；--only N 选择原始行序号；--force 显式绕过
本地每日六次、十分钟间隔限制；--no-notify 或 QINGLONG_NOTIFY=0 关闭通知。
CODEARTS_DRY_RUN=1 完全断网，仅内存模拟台账和领取/确认/回读，不发送通知。
QINGLONG_NOTIFY 默认为 auto；本任务列入默认通知名单。QINGLONG_NOTIFY_SCRIPTS
设置后替换名单，支持脚本路径、文件名、文件名通配符、来源目录标识及 *，空值关闭。
QINGLONG_NOTIFY=1 显式开启，=0 显式关闭，--no-notify 优先关闭。
可选 QINGLONG_NOTIFY_DIR 指向已有青龙 notify.py 或 sendNotify.js；不自动安装。
兼容 PUSHPLUS_TOKEN、BARK_URL、WECOM_WEBHOOK、DINGTALK_WEBHOOK、DINGTALK_SECRET
备用通知；仅 HTTPS，永不向通知渠道发送账号凭据。
协议随当前上游更新为 DESKTOP/Host 签名、code=0/200、userBenefitId 确认；
保留版本 2 台账幂等键迁移到版本 3，缺少确认 ID 时拒绝重复领取。
JSON oauth_context.client_id 可覆盖默认 vscode-codebot；续期失败识别 STS5.1806
等终态并落盘，ops 空 200 响应按会话过期处理；续期成功但凭据落盘失败亦标终态。
正常模式保留领取/确认/回读；学生认证、邀请好友不自动领取。
状态保存在脚本目录，原子写入、权限 0600；请勿将凭据状态文件公开上传。
上游未指定 cron，本维护版建议北京时间每日 08:15，面板时区需为亚洲/上海。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = 'CodeArts 每日福利领取'
_QL_LOG_MODE_VARS = ('CODEARTS_DRY_RUN',)
_QL_LOG_SCHEMA = (('tasks',), ('',), ('accountCount',))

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
import json
import os
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

import urllib.request
import urllib.error
import urllib.parse
import importlib.util
import tempfile
import argparse
import uuid
import re
import fnmatch
import subprocess
import contextlib
import io

DRY_RUN = os.environ.get("CODEARTS_DRY_RUN", "").lower() in ("1", "true", "yes", "on")
STATS = None
_DRY_SERVICE = None
_DRY_STATE = {}
_SECRET_VALUES = set()
_PRINTED_IDENTITIES = set()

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


class TaskError(RuntimeError):
    pass


class CredentialStoreError(TaskError):
    """凭据存储写入失败（权限 / 磁盘 / 序列化）。"""


class TerminalCredentialError(TaskError):
    """凭据已终态失效，必须重新登录；调用方不得把它当普通异常重试。"""


class SessionExpiredError(TerminalCredentialError):
    """CodeArts 会话已过期（HTTP 200 + 空 body），必须重新登录。"""


class Response:
    def __init__(self, status, content):
        self.status_code = status
        self.content = content if isinstance(content, (bytes, bytearray)) else (
            b"" if content is None else str(content).encode("utf-8"))

    @property
    def text(self):
        return self.content.decode("utf-8", errors="replace")

    def json(self):
        return json.loads(self.content)


try:
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass

BASE = "https://snap-access.cn-north-4.myhuaweicloud.com"
OPS_CHANNEL = "DESKTOP"
DELIVERY_PATH = "/v1/ops/delivery?channel=" + OPS_CHANNEL
CLAIM_PATH = "/v1/ops/claim"
CONFIRM_PATH = "/v1/ops/confirm"
PACKAGE_CREDIT_PATH = "/snap-manager/v1/statistics/plugin"
TOKEN_URL = "https://sts.cn-north-4.myhuaweicloud.com/v1/oauth2/tokens"
CLIENT_ID = "vscode-codebot"
REFRESH_LEAD_SECONDS = 15 * 60
SIGN_ALGORITHM = "SDK-HMAC-SHA256"
EMPTY_BODY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
STORE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "codearts_credentials.json")
LEDGER_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "codearts_welfare_ledger.json")
LEDGER_VERSION = 3
MAX_ATTEMPTS_PER_DAY = 6
MIN_ATTEMPT_GAP_SECONDS = 10 * 60
BEIJING_OFFSET_SECONDS = 8 * 60 * 60

ONLY = None
PREVIEW_ONLY = False
NO_NOTIFY = False
FORCE = False


def log(msg):
    _ql_log_print("%s %s" % (time.strftime("[%H:%M:%S]"), redact(str(msg))), flush=True)



def redact(text):
    for value in sorted(_SECRET_VALUES, key=len, reverse=True):
        if value:
            text = text.replace(value, "[凭据已隐藏]")
    text = re.sub(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", text)
    return text


def register_secrets(credential):
    for key in ("access_key_id", "secret_access_key", "security_token", "refresh_token", "code_verifier", "domain_id"):
        if isinstance(credential.get(key), str) and credential[key]:
            _SECRET_VALUES.add(credential[key])
    jwk = credential.get("dpop_jwk") or {}
    for key in ("d", "x", "y"):
        if isinstance(jwk.get(key), str) and jwk[key]:
            _SECRET_VALUES.add(jwk[key])


def print_official_identity(credential, *payloads):
    register_secrets(credential)
    candidates = []
    for value in payloads:
        if isinstance(value, dict):
            candidates.append(value)
            candidates.extend(value[k] for k in ("user", "account", "profile") if isinstance(value.get(k), dict))
    for data in candidates:
        for field in ("nickname", "user_name", "userName", "displayName", "username", "uid"):
            value = data.get(field)
            if not isinstance(value, (str, int)) or isinstance(value, bool):
                continue
            identity = str(value)
            if not identity or any(s and s in identity for s in _SECRET_VALUES):
                continue
            if re.search(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", identity):
                continue
            if any(ord(c) < 32 or ord(c) == 127 for c in identity):
                continue
            if identity not in _PRINTED_IDENTITIES:
                log("官方账号身份：%s" % identity)
                _PRINTED_IDENTITIES.add(identity)


class DryRunService:
    """仅内存中的官方协议替身；不持有、发送或输出真实凭据。"""
    def __init__(self):
        self.calls = []
        self.items = [
            dict(campaignId=101, type="USER_LOGIN", title="每日福利", claimable=True,
                 status="AVAILABLE", benefitAmount=10, benefitUnit="CREDIT"),
            dict(campaignId=102, type="NEW_USER_REGISTER", title="新人注册礼", claimable=True,
                 status="AVAILABLE", benefitAmount=20, benefitUnit="CREDIT"),
            dict(campaignId=103, type="STUDENT_CERTIFIED", title="学生认证", claimable=True,
                 status="AVAILABLE", benefitAmount=30, benefitUnit="CREDIT"),
            dict(campaignId=104, type="INVITE_USER", title="邀请好友", claimable=True,
                 status="AVAILABLE", benefitAmount=40, benefitUnit="CREDIT")]
        self.keys = {}

    def respond(self, method, url, headers, body=None, data=None):
        if not (url.startswith(BASE + "/v1/ops/") and headers.get("Authorization")
                and headers.get("Host") == urlsplit(BASE).netloc
                and headers.get("X-Language") == "zh-cn"):
            raise TaskError("预演接口或签名头不符合契约")
        if body is None and data:
            body = json.loads(data)
        self.calls.append((method, url, body))
        if method == "GET" and url == BASE + DELIVERY_PATH:
            answer = {"items": self.items, "nickname": "离线演示账号"}
        elif method == "POST" and url == BASE + CLAIM_PATH:
            if not isinstance(body, dict) or body.get("channel") != OPS_CHANNEL or not body.get("idempotentKey"):
                raise TaskError("预演领取字段不符合契约")
            item = next((x for x in self.items if x["campaignId"] == body.get("campaignId")), None)
            if not item or item["type"] not in ("USER_LOGIN", "NEW_USER_REGISTER"):
                raise TaskError("预演拒绝越界领取")
            key = body["idempotentKey"]
            if key in self.keys and self.keys[key] != item["campaignId"]:
                raise TaskError("预演幂等键冲突")
            self.keys[key] = item["campaignId"]
            item.update(status="CLAIMED", claimable=False, userBenefitId="dry-benefit-%d" % item["campaignId"])
            answer = {"userBenefitId": item["userBenefitId"]}
        elif method == "POST" and url == BASE + CONFIRM_PATH:
            if not isinstance(body, dict) or set(body) != {"userBenefitId"}:
                raise TaskError("预演确认必须使用 userBenefitId")
            item = next((x for x in self.items if x.get("userBenefitId") == body["userBenefitId"]), None)
            if not item:
                raise TaskError("预演确认福利记录不存在")
            item.update(status="CONFIRMED", claimable=False)
            answer = {}
        else:
            raise TaskError("断网预演禁止未知接口")
        return Response(200, json.dumps({"code": 200, "result": answer}).encode("utf-8"))


def split_accounts(raw):
    return [line.strip() for line in (raw or "").splitlines()
            if line.strip() and not line.lstrip().startswith("#")]

def request(method, url, headers=None, body=None, data=None, timeout=20, retries=3):
    if DRY_RUN:
        if _DRY_SERVICE is None:
            raise TaskError("断网预演禁止网络请求：未初始化模拟服务")
        return _DRY_SERVICE.respond(method, url, headers or {}, body, data)
    if not url.startswith("https://"):
        raise TaskError("仅允许 HTTPS 请求")
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    elif isinstance(data, dict):
        data = urllib.parse.urlencode(data).encode("utf-8")
    elif isinstance(data, str):
        data = data.encode("utf-8")
    # No redirect forwarding of credentials; POST is never automatically retried.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    attempts = retries if method.upper() == "GET" else 1
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
            try:
                response = opener.open(req, timeout=timeout)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                content = response.read(2 * 1024 * 1024 + 1)
                if len(content) > 2 * 1024 * 1024:
                    raise TaskError("响应过大，已拒绝")
                return Response(response.code, content)
        except TaskError:
            raise
        except Exception:
            if attempt + 1 >= attempts:
                raise TaskError("网络或 TLS 请求失败，请检查服务与网络") from None
            time.sleep(attempt + 1)

def json_of(response):
    try:
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError()
        return data
    except Exception:
        raise TaskError("接口响应不是有效 JSON 对象") from None

def first_text(*values):
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, (int, float)):
            return str(value)
    return ""


TITLE_BY_TYPE = {
    "DAILY_CLAIM": "每日签到",
    "USER_LOGIN": "用户登录送积分",
    "NEW_USER_REGISTER": "新用户注册礼",
    "STUDENT_CERTIFIED": "学生认证",
    "INVITE_USER": "邀请好友",
}


def display_title(campaign):
    """活动标题按活动类映射中文；认不出的类回退上游原文（再空才回退 type）。"""
    mapped = TITLE_BY_TYPE.get(campaign.get("type") or "")
    if mapped:
        return mapped
    return (campaign.get("title") or campaign.get("type") or "活动").strip()


# ---------- 华为云 SDK-HMAC-SHA256 签名 ----------

def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def hmac_sha256_hex(key, message):
    return hmac.new(key, message.encode("utf-8"), hashlib.sha256).hexdigest()


def encode_component(raw):
    safe = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.!~*'()"
    out = []
    for byte in raw:
        if byte in safe:
            out.append(chr(byte))
        else:
            out.append("%%%02X" % byte)
    return "".join(out)




def unescape(raw, plus_as_space):
    # Go 按字节处理：非 ASCII 字符先展开成 UTF-8 字节再逐个处理
    data = raw.encode("utf-8") if isinstance(raw, str) else raw
    out = bytearray()
    index = 0
    while index < len(data):
        byte = data[index]
        if byte == 0x25:                       # '%'
            if index + 2 >= len(data):
                return None
            try:
                out.append(int(data[index + 1:index + 3].decode("ascii"), 16))
            except ValueError:
                return None
            index += 3
        elif byte == 0x2B and plus_as_space:   # '+'
            out.append(0x20)
            index += 1
        else:
            out.append(byte)
            index += 1
    return bytes(out)


def canonical_uri(path_bytes):
    if not path_bytes:
        return "/"
    segments = [encode_component(segment) for segment in path_bytes.split(b"/")]
    escaped = "/".join(segments)
    if not escaped.endswith("/"):
        escaped += "/"
    return escaped


def query_pairs(raw_query):
    pairs = []
    for part in raw_query.split("&"):
        if not part or ";" in part:
            continue
        key, _, value = part.partition("=")
        key_bytes = unescape(key, True)
        value_bytes = unescape(value, True)
        if key_bytes is None or value_bytes is None:
            continue
        pairs.append((key_bytes, value_bytes))
    return pairs


def canonical_query_string(raw_query):
    pairs = query_pairs(raw_query)
    if not pairs:
        return ""
    pairs.sort(key=lambda item: (encode_component(item[0]), item[1]))
    return "&".join("%s=%s" % (encode_component(key), encode_component(value)) for key, value in pairs)


def sdk_date_now():
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())


def sign_request(method, url, headers, body_bytes, credential, include_host=False):
    """返回应发出去的头集合（含 Authorization），按上游 SDK-HMAC-SHA256 规范签名。"""
    if not credential.get("access_key_id") or not credential.get("secret_access_key"):
        raise RuntimeError("凭据不完整：缺少 access key 或 secret key")

    items = []          # [(name, value)]，同名大小写无关覆盖、位置不变

    def put(name, value):
        lower = name.lower()
        for index, (existing, _) in enumerate(items):
            if existing.lower() == lower:
                items[index] = (existing, value)
                return
        items.append((name, value))

    for name, value in (headers or {}).items():
        put(name, value)
    if credential.get("security_token"):
        put("X-Security-Token", credential["security_token"])
    if credential.get("domain_id"):
        put("X-Domain-Id", credential["domain_id"])
    if not any(name.lower() == "x-sdk-date" for name, _ in items):
        put("X-Sdk-Date", sdk_date_now())

    parsed = urlsplit(url)
    authority = parsed.netloc
    if include_host:
        put("Host", authority)

    date = next(value for name, value in items if name.lower() == "x-sdk-date")
    canonical = sorted(((name.lower(), value.strip()) for name, value in items), key=lambda item: item[0])
    canonical_headers = "".join("%s:%s\n" % (name, value) for name, value in canonical)
    signed_headers = ";".join(name for name, _ in canonical)

    payload_hash = sha256_hex(body_bytes)
    override = next((value for name, value in canonical if name == "x-sdk-content-sha256" and value), None)
    if override:
        payload_hash = override
    elif method.upper() not in ("PUT", "PATCH", "POST"):
        payload_hash = EMPTY_BODY_SHA256

    path_bytes = unescape(parsed.path, False)
    if path_bytes is None:
        raise RuntimeError("URL 路径转义非法")
    canonical_request = "\n".join([
        method.upper(), canonical_uri(path_bytes), canonical_query_string(parsed.query),
        canonical_headers, signed_headers, payload_hash,
    ])
    string_to_sign = "\n".join([SIGN_ALGORITHM, date, sha256_hex(canonical_request.encode("utf-8"))])
    signature = hmac_sha256_hex(credential["secret_access_key"].encode("utf-8"), string_to_sign)
    put("Authorization", "%s Access=%s, SignedHeaders=%s, Signature=%s"
        % (SIGN_ALGORITHM, credential["access_key_id"], signed_headers, signature))

    return {name: value for name, value in items}


# ---------- 凭据解析 / 存储 / 续期 ----------

def normalize_credential(raw):
    oauth = raw.get("oauth_context") if isinstance(raw.get("oauth_context"), dict) else {}
    pkce = oauth.get("pkce_pair") if isinstance(oauth.get("pkce_pair"), dict) else {}
    dpop = oauth.get("dpop_key_pair") if isinstance(oauth.get("dpop_key_pair"), dict) else {}
    jwk = dpop.get("private_key_jwk") if isinstance(dpop.get("private_key_jwk"), dict) else {}
    oauth_client_id = oauth.get("client_id")
    return {
        "access_key_id": first_text(raw.get("access_key_id"), raw.get("accessKeyId"), raw.get("ak")),
        "secret_access_key": first_text(raw.get("secret_access_key"), raw.get("secretAccessKey"), raw.get("sk")),
        "security_token": first_text(raw.get("security_token"), raw.get("securityToken"), raw.get("sts")),
        "expiration": first_text(raw.get("expiration"), raw.get("expires_at"), raw.get("expiresAt")),
        "refresh_token": first_text(raw.get("refresh_token"), raw.get("refreshToken")),
        "domain_id": first_text(raw.get("domain_id"), raw.get("domainId")),
        "user_name": first_text(raw.get("user_name"), raw.get("userName")),
        "code_verifier": first_text(pkce.get("code_verifier"), raw.get("code_verifier")),
        "dpop_jwk": jwk,
        "client_id": oauth_client_id.strip() if isinstance(oauth_client_id, str) and oauth_client_id.strip() else "",
        "note": first_text(raw.get("note")),
    }


def client_id_of(credential):
    value = credential.get("client_id")
    return value.strip() if isinstance(value, str) and value.strip() else CLIENT_ID


def parse_accounts(raw, *, include_store_key=True):
    accounts = []
    for index, line in enumerate(split_accounts(raw), 1):
        try:
            if line.startswith("{"):
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError()
                credential = normalize_credential(value)
            else:
                ak, rest = line.split("|", 1)
                sk, sts = rest.split("|", 1)
                credential = normalize_credential({"ak": ak.strip(), "sk": sk.strip(), "sts": sts.strip()})
            if not all(credential[k] for k in ("access_key_id", "secret_access_key", "security_token")):
                raise ValueError()
            if include_store_key:
                credential["_store_key"] = identity_of(credential)
            accounts.append(credential)
        except Exception:
            accounts.append({"_invalid": True})
    return accounts

def identity_of(credential):
    if credential.get("_store_key"):
        return credential["_store_key"]
    identity = ((credential.get("domain_id", "") + ":" + credential["user_name"])
                if credential.get("user_name") else credential.get("access_key_id"))
    return hashlib.sha256(str(identity).encode("utf-8")).hexdigest()

def load_store():
    return read_state(STORE_FILE)

def save_store(store):
    """原子写入凭据存储；任何写入失败都必须抛给调用方。

    旧实现把异常吞成一行日志：续期接口已经消耗一次性 refresh_token 后，
    新凭据只剩内存引用，进程退出即永久丢失，下一轮继续拿旧 token 兑换。
    """
    try:
        atomic_state(STORE_FILE, store)
    except TaskError as error:
        raise CredentialStoreError("凭据存储写入失败: %s" % error) from error

def apply_store(credential):
    saved = load_store().get(identity_of(credential))
    if not isinstance(saved, dict):
        return False
    for key in ("access_key_id", "secret_access_key", "security_token", "expiration",
                "refresh_token", "domain_id", "user_name", "code_verifier",
                "client_id", "terminal", "terminal_reason"):
        if saved.get(key):
            credential[key] = saved[key]
    if isinstance(saved.get("dpop_jwk"), dict) and saved["dpop_jwk"]:
        credential["dpop_jwk"] = saved["dpop_jwk"]
    return True


def persist(credential):
    store = load_store()
    store[identity_of(credential)] = {key: credential.get(key) for key in (
        "access_key_id", "secret_access_key", "security_token", "expiration",
        "refresh_token", "domain_id", "user_name", "code_verifier",
        "client_id", "terminal", "terminal_reason")}
    store[identity_of(credential)]["dpop_jwk"] = credential.get("dpop_jwk") or {}
    store[identity_of(credential)]["at"] = int(time.time())
    save_store(store)


def expires_within(credential, seconds):
    text = credential.get("expiration", "")
    if not text:
        return True
    for fmt in ("%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S.%f%z",
                "%Y-%m-%dT%H:%M:%S%z"):
        try:
            moment = datetime.strptime(text.replace("+00:00", "Z"), fmt)
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
            return moment.timestamp() - time.time() < seconds
        except ValueError:
            continue
    return True


def b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def b64url_decode(text):
    text += "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text)


def dpop_proof(jwk, method, url):
    try:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    except Exception:
        raise RuntimeError("缺少 cryptography 库，无法生成 DPoP proof（pip install cryptography）")
    scalar = int.from_bytes(b64url_decode(jwk.get("d", "")), "big")
    key = ec.derive_private_key(scalar, ec.SECP256R1())
    numbers = key.public_key().public_numbers()
    x = numbers.x.to_bytes(32, "big")
    y = numbers.y.to_bytes(32, "big")
    header = {"alg": "ES256", "typ": "dpop+jwt",
              "jwk": {"kty": "EC", "crv": "P-256", "x": b64url(x), "y": b64url(y)}}
    payload = {"htm": method.upper(), "htu": url, "iat": int(time.time()),
               "jti": os.urandom(32).hex()}
    signing_input = "%s.%s" % (
        b64url(json.dumps(header, separators=(",", ":"), ensure_ascii=False).encode("utf-8")),
        b64url(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")),
    )
    der = key.sign(signing_input.encode("ascii"), ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    raw = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    return "%s.%s" % (signing_input, b64url(raw))


def refresh_token_terminal(payload, raw_text=""):
    """一次性 refresh_token 的终态判据；返回病因，非终态返回空串。

    STS5.1806 是「token 已被兑换过」的专属错误码；error_code / error_msg 两条
    腿都要认，避免上游只改其中一条时再次把死号当可重试异常。
    """
    text = json.dumps(payload, ensure_ascii=False) if isinstance(payload, dict) else ""
    text = (text + " " + str(raw_text or "")).replace("\\", "").lower()
    if "sts5.1806" in text:
        return "STS5.1806"
    if "refresh token has been used" in text:
        return "refresh_token_used"
    if "expiredrefreshtoken" in text:
        return "invalid_grant"
    if isinstance(payload, dict) and payload.get("error") == "invalid_grant":
        return "invalid_grant"
    return ""


def mark_terminal(credential, reason):
    """把账号标成终态并落盘；写盘失败由调用方转换成终态错误。"""
    credential["terminal"] = True
    credential["terminal_reason"] = reason
    persist(credential)
    return credential


def refresh_credential(credential):
    if not credential.get("refresh_token") or not credential.get("code_verifier"):
        raise RuntimeError("凭据缺少 refresh_token 或 code_verifier，无法续期")
    jwk = credential.get("dpop_jwk") or {}
    if not jwk.get("d"):
        raise RuntimeError("凭据缺少 DPoP 私钥（oauth_context.dpop_key_pair.private_key_jwk）")
    proof = dpop_proof(jwk, "POST", TOKEN_URL)
    form = {
        "client_id": client_id_of(credential),
        "code_verifier": credential["code_verifier"],
        "grant_type": "refresh_token",
        "refresh_token": credential["refresh_token"],
    }
    response = request("POST", TOKEN_URL,
                       headers={"Content-Type": "application/x-www-form-urlencoded",
                                "Accept": "application/json", "DPoP": proof},
                       data=form, timeout=30)
    payload = json_of(response)
    if response.status_code < 200 or response.status_code >= 300:
        detail = first_text(payload.get("error_code"), payload.get("error_msg"),
                            payload.get("error_description"), payload.get("error"),
                            payload.get("message")) or ("HTTP %s" % response.status_code)
        # detail 可能含上游错误码，但不应回显可能夹带的令牌原文；仅保留短业务提示。
        safe_detail = redact(detail)[:120]
        reason = refresh_token_terminal(payload, getattr(response, "text", ""))
        if reason:
            try:
                mark_terminal(credential, reason)
            except Exception as store_error:
                raise TerminalCredentialError(
                    "刷新令牌已失效（%s），需重新登录；终态标记落盘失败：%s"
                    % (reason, store_error)) from store_error
            raise TerminalCredentialError(
                "刷新令牌已失效（%s），需重新登录：%s" % (reason, safe_detail))
        raise TaskError("令牌续期被拒：%s" % safe_detail)
    data = payload.get("credentials") if isinstance(payload.get("credentials"), dict) else payload

    def read(name):
        value = data.get(name)
        if isinstance(value, str):
            return value.strip()
        value = payload.get(name)
        return value.strip() if isinstance(value, str) else ""

    fresh = {
        "access_key_id": read("access_key_id"),
        "secret_access_key": read("secret_access_key"),
        "security_token": read("security_token"),
        "expiration": first_text(read("expiration"), read("expires_at")),
        "refresh_token": read("refresh_token") or credential["refresh_token"],
    }
    if not fresh["access_key_id"] or not fresh["secret_access_key"] or not fresh["security_token"]:
        raise RuntimeError("令牌响应缺少 AK/SK/STS")
    for key in ("domain_id", "user_name", "code_verifier", "dpop_jwk", "note", "_store_key"):
        fresh[key] = credential.get(key, "" if key != "dpop_jwk" else {})
    for key in ("domain_id", "user_name"):
        fresh[key] = read(key) or fresh[key]
    if isinstance(credential.get("client_id"), str) and credential["client_id"].strip():
        fresh["client_id"] = credential["client_id"].strip()
    register_secrets(fresh)
    try:
        persist(fresh)
    except Exception as error:
        # 服务端已消耗旧的一次性 refresh_token；新凭据只存在内存里，
        # 进程退出就永久丢失，下一轮必然拿旧 token 换回 STS5.1806。
        credential["terminal"] = True
        credential["terminal_reason"] = "refresh_persist_failed"
        fresh["terminal"] = True
        fresh["terminal_reason"] = "refresh_persist_failed"
        log("   ⚠️ 续期成功但凭据落盘失败，账号标记为终态")
        raise TerminalCredentialError(
            "续期成功但新凭据落盘失败：refresh_token 已在服务端被消耗，"
            "本地旧 token 已失效，必须重新登录。落盘错误：%s" % error) from error
    print_official_identity(fresh, payload, data)
    log("   🔄 凭据已续期并保存")
    return fresh


def ensure_fresh(credential):
    if credential.get("terminal"):
        raise TerminalCredentialError(
            "凭据已标记终态（%s），需重新登录"
            % (credential.get("terminal_reason") or "unknown"))
    if not expires_within(credential, REFRESH_LEAD_SECONDS):
        return credential
    if credential.get("refresh_token") and credential.get("code_verifier") and (credential.get("dpop_jwk") or {}).get("d"):
        try:
            return refresh_credential(credential)
        except TerminalCredentialError:
            raise
        except Exception:
            raise TaskError("自动续期失败，请重新获取登录凭据") from None
    log("   ⚠️ 凭据已临近到期且未配置完整续期材料，直接尝试（失败请重新登录获取新凭据）")
    return credential


# ---------- 本地台账（幂等键 + 写请求限流） ----------

def beijing_day(now_ms=None):
    """北京时间意义上的「今天」：上游活动周期是 UTC+8 零点。"""
    moment = (now_ms if now_ms is not None else int(time.time() * 1000)) / 1000.0 + BEIJING_OFFSET_SECONDS
    return time.strftime("%Y-%m-%d", time.gmtime(moment))


def load_ledger_store():
    return read_state(LEDGER_FILE)

def save_ledger_store(store):
    atomic_state(LEDGER_FILE, store)
    return True

def fresh_ledger():
    return {"version": LEDGER_VERSION, "day": beijing_day(), "attempts": 0, "lastAttemptMs": 0,
            "accepted": False, "campaigns": {}, "newbieSettled": False}


def ledger_of(store, identity):
    """读台账并归一到北京时间「今天」。

    拒绝无效版本、日期或次数，避免将破损记录当成空台账而丢失幂等键。
    手动强制提交会继续累计次数，因此有效台账可能超过普通运行的每日上限。
    """
    ledger = fresh_ledger()
    entry = (store.get("accounts") or {}).get(identity)
    if entry is None:
        return ledger
    if not isinstance(entry, dict):
        raise TaskError("本地账号台账无效，已停止写操作")
    ledger["newbieSettled"] = entry.get("newbieSettled") is True
    stored = entry.get("ledger")
    if stored is None:
        return ledger
    day = stored.get("day") if isinstance(stored, dict) else None
    attempts = stored.get("attempts") if isinstance(stored, dict) else None
    if (not isinstance(stored, dict) or stored.get("version") not in (2, LEDGER_VERSION)
            or not isinstance(day, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day)
            or type(attempts) is not int or attempts < 0):
        raise RuntimeError("本地领取台账无效，未发送领取请求；请备份并核查记录，勿直接删除幂等记录")
    try:
        datetime.strptime(day, "%Y-%m-%d")
    except ValueError:
        raise TaskError("本地台账日期无效，已停止写操作") from None
    today = beijing_day()
    if day > today:
        raise RuntimeError("系统日期（%s）早于领取记录（%s），先纠正时钟再领取" % (today, day))
    if day < today:
        return ledger
    ledger["day"] = day
    ledger["version"] = LEDGER_VERSION
    ledger["attempts"] = attempts
    ledger["lastAttemptMs"] = stored.get("lastAttemptMs") if isinstance(stored.get("lastAttemptMs"), int) else 0
    ledger["accepted"] = stored.get("accepted") is True
    campaigns = stored.get("campaigns")
    if not isinstance(campaigns, dict) or any(not isinstance(value, dict) for value in campaigns.values()):
        raise TaskError("本地活动幂等记录无效，已停止写操作")
    ledger["campaigns"] = campaigns
    return ledger


def persist_ledger(store, identity, ledger):
    accounts = store.setdefault("accounts", {})
    entry = accounts.get(identity)
    if not isinstance(entry, dict):
        entry = {}
    entry["ledger"] = {key: ledger.get(key) for key in (
        "version", "day", "attempts", "lastAttemptMs", "accepted", "campaigns")}
    entry["newbieSettled"] = ledger.get("newbieSettled") is True
    entry["at"] = int(time.time())
    accounts[identity] = entry
    if not save_ledger_store(store):
        raise RuntimeError("领取台账写入失败，为避免重复领取已中止（检查脚本目录写权限）")


def gap_remaining_seconds(ledger):
    last = ledger.get("lastAttemptMs") or 0
    if not isinstance(last, int) or last <= 0:
        return 0
    elapsed = max(0, int(time.time() * 1000) - last)
    return max(0, MIN_ATTEMPT_GAP_SECONDS - elapsed // 1000)


# ---------- ops 请求与领取流程 ----------

def read_package_credit(credential):
    """Read the provider's package-credit remainder with a single signed GET."""
    url = BASE + PACKAGE_CREDIT_PATH
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Agent-Type": "PromptCenter",
        "X-Language": "zh-cn",
    }
    sts = {key: credential[key] for key in ("access_key_id", "secret_access_key", "security_token")}
    signed = sign_request("GET", url, headers, b"", sts, include_host=True)
    try:
        response = request("GET", url, headers=signed, timeout=20, retries=1)
        if not 200 <= response.status_code < 300:
            return None
        payload = json_of(response)
    except TaskError:
        return None

    code = payload.get("code")
    if type(code) not in (int, str) or str(code) != "0":
        return None
    data = payload.get("data")
    metrics = data.get("metrics") if isinstance(data, dict) else None
    if not isinstance(metrics, list):
        return None
    matching = [record for record in metrics if isinstance(record, dict)
                and record.get("name") == "usageTotalPackageCredit"]
    if len(matching) != 1:
        return None
    value = matching[0].get("package_credit_remain")
    if type(value) not in (int, float, str):
        return None
    if isinstance(value, str) and not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", value):
        return None
    try:
        remaining = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return remaining if remaining.is_finite() and remaining >= 0 else None


def welfare_request(credential, method, path, body=None, extra_headers=None):
    label = {DELIVERY_PATH: "读取福利活动", CLAIM_PATH: "领取福利", CONFIRM_PATH: "确认福利"}[path]
    started = time.monotonic()
    if STATS is not None:
        STATS["total"] += 1
        number = STATS["total"]
    else:
        number = 1
    log("阶段 %d：%s 开始%s" % (number, label, "（内存模拟）" if DRY_RUN else ""))
    try:
        url = BASE + path
        headers = {"Content-Type": "application/json", "Agent-Type": "PromptCenter", "X-Language": "zh-cn"}
        if extra_headers:
            headers.update(extra_headers)
        payload = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8") if body is not None else b""
        signed = sign_request(method, url, headers, payload, credential, include_host=True)
        response = request(method, url, headers=signed, data=payload if body is not None else None, timeout=20)
        raw_text = getattr(response, "text", "") or ""
        if not 200 <= response.status_code < 300:
            raise TaskError("福利接口 HTTP %s，未确认成功%s"
                            % (response.status_code, benefit_hint(raw_text[:300])))
        # 实测：CodeArts 会话过期时 ops 接口会返回 HTTP 200 + 空 body（不是 401）。
        # 这不是成功，也不能按普通异常无限重试——必须按终态让用户重新登录。
        if not raw_text.strip():
            raise SessionExpiredError(
                "CodeArts 会话已过期（ops 接口返回 HTTP 200 空响应），需重新登录")
        parsed = json_of(response)
        code = parsed.get("code")
        if isinstance(code, bool) or str(code) not in ("0", "200"):
            hint = benefit_hint(json.dumps(parsed, ensure_ascii=False))
            raise TaskError("福利接口业务状态未确认成功" + hint)
        data_value, result_value = parsed.get("data"), parsed.get("result")
        if isinstance(data_value, (dict, list)) and data_value:
            data = data_value
        elif result_value is not None:
            data = result_value
        elif data_value is not None:
            data = data_value
        else:
            data = {}
        print_official_identity(credential, parsed, data)
        if STATS is not None:
            STATS["success"] += 1
        log("阶段 %d：%s ✅ code=%s；耗时 %.2f 秒" % (number, label, code, time.monotonic()-started))
        return data
    except Exception:
        if STATS is not None:
            STATS["failed"] += 1
        log("阶段 %d：%s ❌；耗时 %.2f 秒" % (number, label, time.monotonic()-started))
        raise

def benefit_hint(text):
    """「无福利档案」类报错给一句人话：官方建档后重试即可。"""
    lowered = (text or "").lower()
    for token in ("4004", "benefit not found", "档案", "不存在"):
        if token in lowered:
            return "（该账号尚未开通福利档案；官方客户端登录/首次使用时会自动建档，稍后重试即可）"
    return ""


def fetch_deliveries(credential):
    data = welfare_request(
        credential, "GET", DELIVERY_PATH,
        extra_headers={"x-snap-traceid": str(uuid.uuid4())})
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise TaskError("福利接口没有返回 items 字段")
    campaigns = []
    for item in items:
        if not isinstance(item, dict):
            continue
        campaigns.append({
            "id": item.get("campaignId"),
            "key": str(item.get("campaignId")) if item.get("campaignId") is not None else "",
            "type": item.get("type") or "",
            "title": item.get("title") or "",
            "claimable": item.get("claimable") is True,
            "status": item.get("status") or "",
            "benefitId": first_text(item.get("userBenefitId"), item.get("user_benefit_id"),
                                    item.get("benefitId"), item.get("benefit_id")),
            "amount": item.get("benefitAmount") or 0,
            "unit": item.get("benefitUnit") or "",
        })
    return campaigns


def is_daily_login(campaign):
    return campaign["type"] == "USER_LOGIN" and campaign["unit"] == "CREDIT" and bool(campaign["key"])


def is_confirmed(campaign):
    return (not campaign["claimable"]) and campaign["status"] in ("CONFIRMED", "CONSUMED")


def is_newbie_gift(campaign):
    """新人注册礼：一次性奖励，与每日福利共用领取执行体；学生认证 / 邀请好友不自动领。"""
    return campaign["type"] == "NEW_USER_REGISTER" and bool(campaign["key"])


def has_work(campaign):
    """这一条还有活要干吗（能领，或领了没确认）。"""
    return campaign["claimable"] or campaign["status"] == "CLAIMED"


def claim_one(credential, campaign, idempotent_key):
    """领取一笔并返回 confirm 所需的 userBenefitId。"""
    data = welfare_request(credential, "POST", CLAIM_PATH,
                           {"campaignId": campaign["id"], "idempotentKey": idempotent_key,
                            "channel": OPS_CHANNEL})
    if not isinstance(data, dict):
        raise TaskError("领取响应缺少对象数据，未进入确认阶段")
    returned = first_text(data.get("campaignId"), data.get("campaign_id"))
    if returned and returned != campaign["key"]:
        raise TaskError("领取响应活动 ID 不匹配，未进入确认阶段")
    benefit_id = first_text(data.get("userBenefitId"), data.get("user_benefit_id"),
                            data.get("benefitId"), data.get("benefit_id"), data.get("id"))
    if not benefit_id:
        raise TaskError("领取响应缺少 userBenefitId，无法安全确认到账")
    return benefit_id


def confirm_one(credential, user_benefit_id):
    """按最新桌面客户端协议确认领取记录。"""
    return welfare_request(credential, "POST", CONFIRM_PATH,
                           {"userBenefitId": user_benefit_id})

def confirm_campaign(credential, campaign, progress):
    """确认一条已领取记录；缺少 userBenefitId 时拒绝猜测或重放 claim。"""
    benefit_id = first_text(progress.get("userBenefitId"))
    if not benefit_id:
        raise TaskError("已领取但台账缺少 userBenefitId；本次不重放 claim，也不用 campaignId 冒充确认 ID")
    confirm_one(credential, benefit_id)
    progress["confirmedRequested"] = True
    return benefit_id

def do_checkin(credential):
    credential = credential if PREVIEW_ONLY or DRY_RUN else ensure_fresh(credential)
    identity = identity_of(credential)
    store = {} if PREVIEW_ONLY else load_ledger_store()
    ledger = fresh_ledger() if PREVIEW_ONLY else ledger_of(store, identity)

    campaigns = fetch_deliveries(credential)
    daily = [item for item in campaigns if is_daily_login(item)]
    newbie = [item for item in campaigns if is_newbie_gift(item)]

    if PREVIEW_ONLY:
        rows = []
        for item in daily:
            rows.append("%s:%s(%s)" % (display_title(item), item["status"] or "可领取", item["amount"]))
        for item in newbie:
            state = "已确认" if is_confirmed(item) else (item["status"] or "可领取")
            rows.append("%s:%s(%s)" % (display_title(item), state, item["amount"]))
        return True, "仅预览（--preview）: " + ("; ".join(rows) if rows else "当前没有福利活动"), credential

    # 新人礼是一次性奖励：结清记本机后不再重查（与每日链共用同一份台账与限流）
    daily_work = [item for item in daily if has_work(item)]
    newbie_work = [] if ledger.get("newbieSettled") else [item for item in newbie if has_work(item)]
    todo = daily_work + newbie_work

    if not todo:
        if daily and all(is_confirmed(item) for item in daily):
            extra = "；新人注册礼已确认" if newbie and all(is_confirmed(item) for item in newbie) else ""
            return True, "今日福利已确认到账" + extra, credential
        if newbie and all(is_confirmed(item) for item in newbie) and not daily:
            return True, "新人注册礼已确认到账", credential
        return False, "当前没有可领取的福利活动，无法验证到账", credential

    now_ms = int(time.time() * 1000)
    if not FORCE:
        if ledger["attempts"] >= MAX_ATTEMPTS_PER_DAY:
            return False, "本地限流：今日已提交 %d 次，跳过本轮（--force 可强制重试）" % ledger["attempts"], credential
        wait = gap_remaining_seconds(ledger)
        if wait > 0:
            return False, "本地限流：距上次提交不足 10 分钟（约 %d 秒后重试，--force 可跳过）" % wait, credential

    ledger["attempts"] += 1
    ledger["lastAttemptMs"] = now_ms
    ledger["accepted"] = False
    persist_ledger(store, identity, ledger)   # 幂等键先落盘再发写请求

    submitted = []
    for item in todo:
        key = item["key"]
        progress = ledger["campaigns"].get(key) or {}
        if item["status"] == "CLAIMED":
            progress["claimed"] = True
            if item.get("benefitId") and not progress.get("userBenefitId"):
                progress["userBenefitId"] = item["benefitId"]
        if not progress.get("claimed") and item["claimable"]:
            if not progress.get("idempotentKey"):
                progress["idempotentKey"] = "claim_%s_%d" % (key, now_ms)
            ledger["campaigns"][key] = progress
            persist_ledger(store, identity, ledger)
            benefit_id = claim_one(credential, item, progress["idempotentKey"])
            progress["claimed"] = True
            progress["userBenefitId"] = benefit_id
            ledger["campaigns"][key] = progress
            persist_ledger(store, identity, ledger)
        if progress.get("claimed"):
            # 已领但未确认：只补 confirm，不重复发 claim
            ledger["campaigns"][key] = progress
            persist_ledger(store, identity, ledger)
            confirm_campaign(credential, item, progress)
            ledger["campaigns"][key] = progress
            persist_ledger(store, identity, ledger)
        submitted.append(item)
        if not DRY_RUN:
            time.sleep(1.0)

    # 回读二次确认：claim / confirm 都只回 code:0，那是「受理」不是「到账」
    verified = fetch_deliveries(credential)
    missing = []
    for item in submitted:
        matched = any(seen["key"] == item["key"] and seen["type"] == item["type"] and is_confirmed(seen)
                      for seen in verified)
        if matched:
            progress = ledger["campaigns"].get(item["key"]) or {}
            progress["confirmed"] = True
            ledger["campaigns"][item["key"]] = progress
        else:
            missing.append(display_title(item))
    if missing:
        persist_ledger(store, identity, ledger)
        return False, "请求已提交，但官方活动列表尚未确认到账：%s（稍后重跑会补确认）" % "、".join(missing), credential

    ledger["accepted"] = True
    verified_newbie = [item for item in verified if is_newbie_gift(item)]
    if verified_newbie and all(is_confirmed(item) for item in verified_newbie):
        ledger["newbieSettled"] = True   # 一次性福利结清后记本机，下次不再重查
    persist_ledger(store, identity, ledger)

    parts = []
    done_daily = [item for item in verified if is_daily_login(item) and is_confirmed(item)]
    if done_daily:
        parts.append("每日福利 %s" % sum(float(item["amount"] or 0) for item in done_daily))
    done_newbie = [item for item in verified_newbie if is_confirmed(item)]
    if done_newbie:
        parts.append("新人注册礼 %s" % sum(float(item["amount"] or 0) for item in done_newbie))
    return True, "福利已确认到账：%s（本次提交 %d 笔）" % ("；".join(parts) or "已确认", len(submitted)), credential



def read_state(path):
    if DRY_RUN:
        return json.loads(json.dumps(_DRY_STATE.get(path, {})))
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            raise ValueError()
        return data
    except FileNotFoundError:
        return {}
    except Exception:
        raise TaskError("本地状态文件损坏或无法读取，已停止写操作") from None


def atomic_state(path, data):
    if DRY_RUN:
        _DRY_STATE[path] = json.loads(json.dumps(data))
        return
    temp = None
    try:
        fd, temp = tempfile.mkstemp(prefix=".codearts-", dir=os.path.dirname(path))
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    except Exception:
        raise TaskError("本地状态保存失败，已停止写操作") from None
    finally:
        if temp and os.path.exists(temp):
            os.unlink(temp)


def post_json(url, payload, timeout=20):
    return request("POST", url, body=payload, headers={"Content-Type": "application/json"}, timeout=timeout)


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
    if not endpoint or not endpoint.startswith("https://"):
        return False
    try:
        answer = post_json(endpoint, {"title": title, "body": content, "group": "CodeArts"})
        return json_of(answer).get("code") == 200
    except Exception:
        return False


def notify_wecom(title, content):
    hook = _env("WECOM_WEBHOOK")
    if not hook:
        return False
    if not hook.startswith("https://") and not hook.startswith("http://"):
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
                stamp, urllib.parse.quote(base64.b64encode(digest)))
        answer = post_json(hook, {"msgtype": "text",
                                  "text": {"content": "%s\n%s" % (title, content)}})
        return json_of(answer).get("errcode") == 0
    except Exception:
        return False



def notification_enabled():
    switch = _env("QINGLONG_NOTIFY").lower() or "auto"
    if NO_NOTIFY or switch in ("0", "false", "no", "off"):
        return False
    if switch in ("1", "true", "yes", "on"):
        return True
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        # This task is one of the explicitly maintained listed defaults.
        return True
    selectors = [x for x in re.split(r"[,;\s]+", os.environ["QINGLONG_NOTIFY_SCRIPTS"]) if x]
    aliases = ("b896028c3fdcd52d", "candidate.py", "codearts_daily.py",
               "checkin/codearts_daily.py", "scripts/codearts_daily.py",
               "scripts/checkin/codearts_daily.py", "candidates/b896028c3fdcd52d/codearts_daily.py")
    return any(fnmatch.fnmatchcase(alias, selector) for selector in selectors for alias in aliases)


def notify_summary(content):
    if not notification_enabled():
        return "已关闭"
    if DRY_RUN:
        log("通知预演（未发送）：" + content)
        return "断网预演"
    content = redact(content)
    title = "CodeArts 每日福利领取"
    candidates = []
    js_candidates = []
    directory = os.environ.get("QINGLONG_NOTIFY_DIR", "")
    for root in ([directory] if directory else []) + ["/ql/data/scripts", "/ql/scripts"]:
        candidates.append(os.path.join(root, "notify.py"))
        js_candidates.append(os.path.join(root, "sendNotify.js"))
    # Panel modules may print provider errors containing URLs/tokens. Suppress their raw output.
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            from notify import send
            result = send(title, content)
        if result is not False:
            return "已发送"
    except Exception:
        pass
    for path in candidates:
        if not os.path.isfile(path):
            continue
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                spec = importlib.util.spec_from_file_location("codearts_ql_notify", path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                result = module.send(title, content)
            if result is not False:
                return "已发送"
        except Exception:
            continue
    js_code = "Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).then(r=>{if(r===false)process.exitCode=1}).catch(()=>{process.exitCode=1})"
    for path in js_candidates:
        if not os.path.isfile(path):
            continue
        try:
            answer = subprocess.run(["node", "-e", js_code, path, title, content],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, check=False)
            if answer.returncode == 0:
                return "已发送"
        except Exception:
            continue
    delivered = [handler(title, content) for handler in
                 (notify_pushplus, notify_bark, notify_wecom, notify_dingtalk)]
    if any(delivered):
        log("⚠️ 青龙通知不可用；备用渠道已发送，保留业务退出码")
        return "备用渠道已发送"
    log("⚠️ 青龙通知不可用或发送失败，保留业务退出码")
    return "不可用或失败"


def main():
    global PREVIEW_ONLY, NO_NOTIFY, FORCE, STATS, _DRY_SERVICE, _DRY_STATE, _PRINTED_IDENTITIES
    started = time.monotonic()
    log("========== CodeArts 每日福利领取 ==========")
    log("开始时间：" + time.strftime("%Y-%m-%d %H:%M:%S"))
    results = []
    config_error = False
    PREVIEW_ONLY = FORCE = False
    NO_NOTIFY = "--no-notify" in sys.argv[1:]
    quota_only = "--quota-only" in sys.argv[1:]
    class SafeParser(argparse.ArgumentParser):
        def error(self, message):
            raise TaskError("命令参数无效")
    parser = SafeParser(description="CodeArts 每日福利领取", exit_on_error=False)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--only", type=int)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--no-notify", action="store_true")
    parser.add_argument("--quota-only", action="store_true", help="只查询本人积分包余量")
    try:
        args = parser.parse_args()
    except (Exception, SystemExit):
        args = None
    if args is not None:
        PREVIEW_ONLY, NO_NOTIFY, FORCE = args.preview, args.no_notify, args.force
        quota_only = args.quota_only
    accounts = parse_accounts(os.environ.get("CODEARTS_CREDENTIALS", ""), include_store_key=not quota_only)
    for credential in accounts:
        register_secrets(credential)
    if args is None or not accounts or (args.only is not None and not 1 <= args.only <= len(accounts)):
        config_error = True
        log("❌ 配置错误：检查参数及 CODEARTS_CREDENTIALS，每行需完整 AK/SK/STS")
    elif quota_only and (PREVIEW_ONLY or FORCE):
        config_error = True
        log("❌ 配置错误：--quota-only 须独立于 --preview 和 --force")
    mode = "quota-only" if quota_only else ("preview" if PREVIEW_ONLY else "live")
    labels = {"quota-only": "只读额度", "preview": "只读预览", "live": "福利领取"}
    log("模式：%s；账号数：%d" % ("断网预演" if DRY_RUN else labels[mode], len(accounts)))
    if not config_error:
        _ql_human_log.account_plan(accounts)
        for index, credential in enumerate(accounts, 1):
            if args.only is not None and index != args.only:
                continue
            moment = time.monotonic()
            _PRINTED_IDENTITIES = set()
            STATS = dict(total=0, success=0, alreadyComplete=0, skipped=0, failed=0)
            log("账号 %d 开始" % index)
            success = False
            try:
                if credential.get("_invalid"):
                    raise TaskError("账号配置无效：需单行 JSON 或 AK|SK|STS")
                register_secrets(credential)
                if quota_only:
                    if DRY_RUN:
                        STATS["skipped"] += 1
                        success = True
                        message = "DRY_RUN_OK：只读额度参数核验通过；未查询实际额度"
                    else:
                        remaining = read_package_credit(credential)
                        success = remaining is not None
                        STATS["success" if success else "failed"] += 1
                        message = "积分包剩余额度：%s" % (remaining if success else "未知")
                    STATS["total"] += 1
                else:
                    if DRY_RUN:
                        _DRY_SERVICE = DryRunService()
                        _DRY_STATE = {}
                    apply_store(credential)
                    register_secrets(credential)
                    success, message, _ = do_checkin(credential)
                    if "已确认到账" in message and "本次提交" not in message:
                        STATS["total"] += 1
                        STATS["alreadyComplete"] += 1
                    if not success:
                        STATS["failed"] += 1
                        STATS["total"] += 1
                    if DRY_RUN:
                        message = ("DRY_RUN_OK：内存协议模拟通过，未验证真实业务" if success
                                   else "断网预演失败：" + message)
                log(("✅ " if success else "❌ ") + message)
            except Exception as error:
                success = False
                if STATS["failed"] == 0:
                    STATS["failed"] += 1
                    STATS["total"] += 1
                # Only locally defined safe errors are displayed; never print arbitrary exceptions.
                message = str(error) if isinstance(error, TaskError) else "执行失败：检查凭据、接口契约或本地状态"
                log("❌ " + message)
            elapsed = round(time.monotonic()-moment, 3)
            results.append(dict(account=index, success=success, tasks=dict(STATS), durationSeconds=elapsed))
            log("账号 %d 统计：总任务 %d；成功 %d；已完成 %d；跳过 %d；失败 %d；耗时 %.2f 秒" %
                (index, STATS["total"], STATS["success"], STATS["alreadyComplete"], STATS["skipped"], STATS["failed"], elapsed))
    good = sum(r["success"] for r in results)
    bad = len(results)-good
    code = 1 if config_error or bad or not results else 0
    status = "configuration-error" if config_error else ("dry-run" if DRY_RUN and code==0 else ("success" if code==0 else ("partial-failure" if good else "failure")))
    body = "账号总数 %d，执行 %d，成功 %d，失败 %d；状态 %s" % (len(accounts), len(results), good, bad, status)
    _ql_run_footer, _ = random_text(dry_run=DRY_RUN or quota_only, timeout=3.0)
    notification = "已关闭"
    if not quota_only:
        try:
            notification = notify_summary((body + "\n" + _ql_run_footer))
        except Exception:
            notification = "不可用或失败"
            log("⚠️ 通知失败，保留业务退出码")
    log("----------------------------------------")
    log("任务统计：" + body)
    totals = {key: sum(r["tasks"][key] for r in results) for key in ("total", "success", "alreadyComplete", "skipped", "failed")}
    log("子任务统计：总数 %(total)d；成功 %(success)d；已完成 %(alreadyComplete)d；跳过 %(skipped)d；失败 %(failed)d" % totals)
    finish = time.strftime("%Y-%m-%d %H:%M:%S")
    log("完成时间：%s；总耗时 %.2f 秒；通知：%s；最终状态：%s" % (finish, time.monotonic()-started, notification, status))
    _ql_log_print("TASK_SUMMARY=" + json.dumps(dict(application="codearts", mode="dry-run" if DRY_RUN else mode, status=status, accountCount=len(accounts), processed=len(results), succeeded=good, failed=bad, configurationError=config_error, accounts=results, tasks=totals, notification=notification, finishTime=finish, durationSeconds=round(time.monotonic()-started,3), exitCode=code), ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
