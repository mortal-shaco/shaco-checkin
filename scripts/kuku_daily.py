#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: KukuAI 每日积分
# cron: 0 8 * * *
# License: MIT
# SPDX-License-Identifier: MIT
# 原始项目与作者：L0NE-6/KukuAI-Daily
# https://github.com/L0NE-6/KukuAI-Daily/blob/6912419c6b29365bb7b3172cc3c18bf7b763812d/kuku_daily.py
# 历史合并上游：e39004351be71ad4a3b3a6cd04720f481313cfd8/kuku_daily.py
# 历史合并上游：1f9bb5682a083879c1698ae3e35b535af96a15bf/kuku_daily.py
# 历史合并上游：L0NE-6/KukuAI-Daily c9212f6b2eeca6e2e57949fa25cf83af6bc76a33/kuku_daily.py
# 当前合并上游：L0NE-6/KukuAI-Daily c12d298eb37cfe870b9c8150845a709497314238/kuku_daily.py
"""KukuAI（百度文库 · 库库 AI / GenFlowPro）每日积分，Python 3.8+ 标准库。

每日依次查询积分面板、领取 LOGIN 和 CHAT 奖励；不会实际发送对话、发布文本或消费积分。
KUKU_ACCOUNTS（推荐）：每个非空行一个账号，格式 产品作用域STOKEN|完整Cookie。
只在第一个 | 处分割，Cookie 后续内容完整保留。Cookie 支持请求头、单行编辑器 JSON、
{BDUSS,PTOKEN} 对象。BDUSS 与 genflowpro 作用域 STOKEN 必须来自同一账号。

获取：自行登录官方库库 AI 客户端，在可查看的官方业务请求中复制 kuku.baidu.com 的
Cookie 和产品作用域 STOKEN；网页通行证 STOKEN 不一定可用于该业务。没有该令牌时
可留空第一段并提供 BDUSS、PTOKEN：|BDUSS=…; PTOKEN=…，脚本通过官方 HTTPS
接口纯算法换发，只保存在本次运行内存。BDUSS 和 PTOKEN 可在登录百度账号后的
浏览器开发者工具「应用/存储 → Cookie」或官方请求 Cookie 中取得，务必同一账号。
已有产品 STOKEN 时优先使用，不自动覆盖或重试失效令牌；不要使用第三方获取服务。
不要把凭据粘贴到日志或公开仓库。
旧输入仍支持 KUKU_COOKIES + KUKU_STOKEN（单账号），或 KUKU_TOKENS 多行
备注|BDUSS|PTOKEN[|STOKEN]；不会用 & 分隔账号，也不使用本机令牌缓存或 DLL。
KUKU_PROXY：可选 HTTP/HTTPS 代理；标准库不支持 SOCKS。
KUKU_DRY_RUN=1：仅解析参数并模拟阶段，不访问网络、缓存或客户端文件。
QINGLONG_NOTIFY 默认 auto，仅通知 QINGLONG_NOTIFY_SCRIPTS 选中的脚本；无默认名单。
设 1/true/yes/on 显式开启，0/false/no/off 关闭。若设置通知名单，则替换默认名单，
支持目录相对路径、文件名、文件名通配符、目录 ID，以逗号/分号/空白分隔，* 全选，
空值全部关闭。KUKU_NO_NOTIFY=1 兼容旧关闭开关。通知经青龙 notify.py 或 sendNotify.js，
可用 QINGLONG_NOTIFY_DIR 指定目录；断网预演仅展示拟发送摘要，不导入通知模块。
兼容默认每日积分任务与 0 8 * * * 定时。--legacy-freepoint 显式选择相同积分任务。
--thirty-days：仅运行 30 天活动签到；--all-tasks：同时运行积分与活动任务。
活动须从官方活动页的开发者工具「网络」复制完整 Cookie（含 BDUSS、网页 STOKEN，
以及 PTOKEN、BAIDUID、PANPSC 等原有字段）。网页 STOKEN 留在 Cookie 内，
KUKU_ACCOUNTS 第一段及 KUKU_STOKEN 始终只表示积分业务 STOKEN，不互相替代。
只跑活动时可留空第一段；活动不可用或风控失败时如实失败，不尝试积分接口代替。
--current-thirty-days：显式运行上游现行 30 天活动协议，独立于旧活动风控链路。
该模式要求完整 Cookie 含 BDUSS，以及 PTOKEN 或网页 STOKEN。有 PTOKEN 时优先
向官方换发活动会话，失败直接报告；否则使用 Cookie 内网页 STOKEN。
产品 STOKEN 第一段不替代活动会话。流程为 userreport 获取公开 UID、POST JSON
预读面板、按需签到、POST JSON 复读面板；仅布尔 signed_today=true 确认完成，
10152 及其他动作响应均不能独立判成功。保留 Cookie 内 PTOKEN 及其他会话字段。
KUKU_TOKENS 另兼容 JSON 账号数组、单账号对象及每行单独的完整 Cookie 请求头或
备注|完整Cookie。需要同时提供业务令牌时，请用规范变量或 JSON 的 business_stoken 字段。
python kuku_daily.py --only 1：仅处理第一个账号；--version：查看合并的上游版本。
--token 已安全停用，不输出令牌。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import datetime
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


_QL_LOG_TITLE = 'KukuAI 每日积分'
_QL_LOG_MODE_VARS = ('KUKU_DRY_RUN',)
_QL_LOG_SCHEMA = (('stages',), ('',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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



VERSION = '1.4.1'
BASE_URL = 'https://kuku.baidu.com'
PASSPORT_AUTH_URL = 'https://passport.baidu.com/v3/login/api/auth'
# 上游公开的客户端协议常量，不是用户凭据。
ENGINE_SIGN_KEY = '34868b316de55815273b2616954b0286'
ENGINE_UA = 'genflow;1.6.5;PC;PC-Windows;10.0.26200;GenFlowPro'
CATALOG_ID = '224698e8fa0ac8f6'
WEB_QUERY = 'clienttype=400&app_id=123971023&web=1&channel=chunlei&version=1.4.4'
USER_AGENT = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
              '(KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36')
DAILY_TASKS = (('LOGIN', '每日登录奖励'), ('CHAT', '对话任务奖励'))
ACTIVITY_CONF_URL = BASE_URL + "/act/api/conf?conf_key=kukuSignConf"
ACTIVITY_HOME_URL = BASE_URL + "/act/v2/kukuai30/homepage"
ACTIVITY_TOKEN_URL = BASE_URL + "/operation/activitys/api/getJsToken"
ACTIVITY_SIGN_URL = BASE_URL + "/act/v2/kukuai30/signin"
ACTIVITY_REFERER = ("https://kuku.baidu.com/operation/activitys/"
                    "kukuPcSignAct/main")
USERREPORT_URL = BASE_URL + '/api/genflowpro/common/userreport?' + WEB_QUERY
CLIENT_QUERY = 'app_id=123971023&clienttype=401&version=1.7.3.107&channel=chunlei'
SIGNIN30_TID = '291651792210'
ACT_USER_AGENT = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) KuKuGenFlow/1.6.32 Chrome/146.0.7680.216 '
                  'Electron/41.10.1 Safari/537.36')
ACTIVITY_AID = 15459
ACTIVITY_SIGN_POINT = 10
DISABLED = {'0', 'false', 'no', 'off'}
SECRETS = []


def enabled(name, default='0'):
    return os.getenv(name, default).strip().lower() not in DISABLED | {''}


def stamp():
    return datetime.datetime.now().strftime('%H:%M:%S')


def redact(value):
    text = str(value)
    for secret in sorted(set(SECRETS), key=len, reverse=True):
        if secret:
            text = text.replace(secret, '[凭据已隐藏]')
    return text.replace('\r', ' ').replace('\n', ' ')


def log(text):
    _ql_log_print('[%s] %s' % (stamp(), redact(text)), flush=True)


class TaskError(Exception):
    pass


def parse_cookie(raw):
    raw = raw.strip()
    if raw.startswith(('{', '[')):
        try:
            obj = json.loads(raw)
        except ValueError:
            raise TaskError('Cookie JSON 格式错误')
        if isinstance(obj, dict):
            obj = obj.get('cookies', obj.get('cookie', obj))
        if isinstance(obj, str):
            return parse_cookie(obj)
        if isinstance(obj, dict):
            pairs = list(obj.items())
        elif isinstance(obj, list):
            pairs = [(item.get('name', item.get('Name', '')),
                      item.get('value', item.get('Value', '')))
                     for item in obj if isinstance(item, dict)]
        else:
            raise TaskError('Cookie JSON 必须是对象或数组')
    else:
        pairs = [seg.strip().split('=', 1) for seg in raw.split(';') if '=' in seg]
    result = {}
    for name, value in pairs:
        if not isinstance(name, str) or not isinstance(value, str):
            continue
        name, value = name.strip(), value.strip()
        if not name or not value:
            continue
        SECRETS.append(value)
        if any(ch in name for ch in '\r\n;=') or any(ch in value for ch in '\r\n;'):
            raise TaskError('Cookie 字段包含不允许的控制字符或分隔符')
        result[name.lower()] = (name, value)
    return result


def make_account(cookie, stoken):
    fields = parse_cookie(cookie)
    SECRETS.append(stoken)
    bduss = fields.get('bduss', ('', ''))[1]
    if len(bduss) < 8:
        raise TaskError('缺少完整 BDUSS')
    ptoken = fields.get('ptoken', ('', ''))[1]
    if any(ch in stoken for ch in '\r\n;'):
        raise TaskError('STOKEN 格式错误')
    parts = ['BDUSS=' + bduss, 'STOKEN=' + stoken]
    parts += [name + '=' + value for key, (name, value) in fields.items()
              if key not in {'bduss', 'stoken', 'gfprotpl', 'ptoken'}]
    parts.append('gfprotpl=genflowpro')
    web_stoken = fields.get('stoken', ('', ''))[1]
    web_parts = [name + '=' + value for key, (name, value) in fields.items() if key != 'gfprotpl']
    web_parts.append('gfprotpl=genflowpro')
    return {'cookie': '; '.join(parts), 'bduss': bduss, 'ptoken': ptoken, 'stoken': stoken,
            'web_stoken': web_stoken, 'web_cookie': '; '.join(web_parts)}


def load_accounts():
    accounts = []
    canonical = os.getenv('KUKU_ACCOUNTS', '').strip()
    legacy = os.getenv('KUKU_TOKENS', '').strip()
    if not canonical and legacy.startswith(('[', '{')):
        try:
            items = json.loads(legacy)
            if isinstance(items, dict):
                items = items.get('accounts', [items])
            if not isinstance(items, list):
                raise TaskError('KUKU_TOKENS JSON 必须是账号数组')
        except (ValueError, TaskError):
            return [{'error': 'KUKU_TOKENS JSON 账号配置无效'}]
        for item in items:
            try:
                if isinstance(item, str):
                    account = make_account(item, '')
                elif isinstance(item, dict):
                    cookie = item.get('cookie')
                    if cookie is None:
                        cookie = item.get('cookieHeader')
                    if cookie is None:
                        metadata = {'name', 'remark', 'note', 'business_stoken', 'businessStoken', 'stoken'}
                        cookie = {key: value for key, value in item.items() if key not in metadata}
                    if not isinstance(cookie, str):
                        cookie = json.dumps(cookie, ensure_ascii=False)
                    token = item.get('business_stoken') or item.get('businessStoken') or item.get('stoken') or ''
                    if not isinstance(token, str):
                        raise TaskError('业务 STOKEN 必须是字符串')
                    account = make_account(cookie, token.strip())
                else:
                    raise TaskError('JSON 账号条目必须是 Cookie 字符串或对象')
                accounts.append(account)
            except TaskError as exc:
                accounts.append({'error': str(exc)})
        return accounts
    if canonical or legacy:
        for line in (canonical or legacy).splitlines():
            if not line.strip():
                continue
            try:
                if canonical:
                    if '|' not in line:
                        raise TaskError('应为 STOKEN|Cookie，每行一个账号')
                    stoken, cookie = line.strip().split('|', 1)
                    account = make_account(cookie, stoken.strip())
                else:
                    parts = line.strip().split('|', 3)
                    if len(parts) == 1 and '=' in parts[0]:
                        account = make_account(parts[0], '')
                    elif len(parts) >= 2 and ('=' in parts[1] or ';' in parts[1]):
                        _, cookie_line = line.split('|', 1)
                        account = make_account(cookie_line, '')
                    elif len(parts) in (3, 4):
                        # 备注不作为官方身份输出，避免用户把敏感信息写入备注。
                        SECRETS.extend(parts[1:])
                        account = make_account('BDUSS=' + parts[1].strip() + '; PTOKEN=' + parts[2].strip(),
                                               parts[3].strip() if len(parts) == 4 else '')
                    else:
                        raise TaskError('旧 KUKU_TOKENS 应为完整 Cookie 或 备注|BDUSS|PTOKEN[|STOKEN]，每行一个账号')
                accounts.append(account)
            except TaskError as exc:
                accounts.append({'error': str(exc)})
    elif os.getenv('KUKU_COOKIES', '').strip():
        try:
            accounts.append(make_account(os.environ['KUKU_COOKIES'],
                                         os.getenv('KUKU_STOKEN', '').strip()))
        except TaskError as exc:
            accounts.append({'error': str(exc)})
    return accounts


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 不将带凭据的请求重定向至未知目标。
        raise TaskError('业务接口发生重定向，已停止以保护凭据')


class Client:
    def __init__(self, cookie):
        proxy = os.getenv('KUKU_PROXY', '').strip()
        if proxy:
            try:
                parsed = urllib.parse.urlsplit(proxy)
            except ValueError:
                raise TaskError('KUKU_PROXY 格式错误')
            if parsed.scheme not in {'http', 'https'} or not parsed.hostname:
                raise TaskError('KUKU_PROXY 仅支持有效的 HTTP/HTTPS 代理')
        handler = urllib.request.ProxyHandler({'http': proxy, 'https': proxy} if proxy else {})
        self.opener = urllib.request.build_opener(handler, NoRedirect())
        self.headers = {'Cookie': cookie, 'User-Agent': USER_AGENT,
                        'Referer': BASE_URL + '/genflowpro', 'Origin': BASE_URL,
                        'Accept-Language': 'zh-CN,zh;q=0.9'}

    def json_request(self, req):
        if enabled('KUKU_DRY_RUN'):
            raise TaskError('预演禁止网络访问')
        try:
            with self.opener.open(req, timeout=30) as response:
                if response.status != 200:
                    raise TaskError('HTTP 状态不成功')
                raw = response.read(1048577)
            if len(raw) > 1048576:
                raise TaskError('业务响应超出大小限制')
            value = json.loads(raw.decode('utf-8'))
        except TaskError:
            raise
        except urllib.error.HTTPError as exc:
            exc.close()
            raise TaskError('业务接口 HTTP 状态不成功（HTTP %d）' % exc.code) from None
        except Exception:
            # 不打印异常文本、响应正文或请求 URL，避免带出凭据。
            raise TaskError('网络、HTTP 或 JSON 响应异常')
        if not isinstance(value, dict):
            raise TaskError('业务响应必须是 JSON 对象')
        return value

    def exchange_stoken(self, account):
        # 签名顺序、参数、UA、端点均来自此次上游；表单编码保护字段边界。
        bduss, ptoken = account['bduss'], account['ptoken']
        signed = ('appid=1&bduss=%s&ptoken=%s&return_type=1&tpl=genflowpro'
                  '&tpl_list=genflowpro|netdisk&sign_key=%s' % (bduss, ptoken, ENGINE_SIGN_KEY))
        signature = hashlib.md5(signed.encode('utf-8')).hexdigest()
        SECRETS.append(signature)
        fields = [('appid', '1'), ('bduss', bduss), ('ptoken', ptoken), ('return_type', '1'),
                  ('tpl', 'genflowpro'), ('tpl_list', 'genflowpro|netdisk'), ('sig', signature)]
        headers = {'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
                   'User-Agent': ENGINE_UA, 'Referer': BASE_URL + '/genflowpro',
                   'Origin': BASE_URL, 'Accept-Language': 'zh-CN,zh;q=0.9'}
        req = urllib.request.Request(PASSPORT_AUTH_URL, data=urllib.parse.urlencode(fields).encode('utf-8'),
                                     headers=headers, method='POST')
        value = self.json_request(req)
        codes = [value[key] for key in ('errno', 'error_code') if key in value]
        if not codes or any(type(code) not in (int, str) or str(code) != '0' for code in codes):
            raise TaskError('会话令牌换发未返回明确的成功业务码，请更新同账号 BDUSS/PTOKEN')
        tokens = value.get('stoken_list')
        stoken = tokens.get('genflowpro') if isinstance(tokens, dict) else None
        if not isinstance(stoken, str) or not stoken.strip():
            raise TaskError('换发响应缺少 genflowpro 产品作用域 STOKEN')
        stoken = stoken.strip()
        SECRETS.append(stoken)
        if any(ch in stoken for ch in '\r\n;'):
            raise TaskError('换发响应中的 STOKEN 格式无效')
        # 仅更新本账号内存中的请求头，不改环境变量，不读写缓存。
        self.headers['Cookie'] = make_account(account['cookie'], stoken)['cookie']
        return stoken

    def request(self, path, task=None):
        headers = dict(self.headers)
        body = None
        if task:
            body = urllib.parse.urlencode({'task_type': task}).encode('utf-8')
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        req = urllib.request.Request(BASE_URL + path + '?' + WEB_QUERY,
                                     data=body, headers=headers, method='POST' if task else 'GET')
        value = self.json_request(req)
        if not isinstance(value, dict) or type(value.get('errno')) is not int:
            raise TaskError('响应缺少有效业务状态码')
        if value['errno'] != 0:
            if value['errno'] == -6:
                raise TaskError('业务未登录：请更新同账号产品作用域 STOKEN')
            raise TaskError('业务返回非成功状态码')
        return value


def identity_records(value):
    if not isinstance(value, dict):
        return
    yield value
    for key in ('data', 'user', 'user_info', 'userinfo', 'account'):
        yield from identity_records(value.get(key))


def show_identity(value):
    # 先登记同一响应内的敏感字段，再输出明确的公开身份字段。
    records = list(identity_records(value))
    for record in records:
        for key, field in record.items():
            name = key.replace('_', '').lower()
            if (name in {'cookie', 'bduss', 'bdstoken', 'ptoken', 'stoken', 'token', 'uinfo',
                         'accesstoken', 'refreshtoken', 'session', 'sessionid', 'signature',
                         'sig', 'phone', 'phonenumber', 'mobile', 'mobilenumber',
                         'baiduid', 'deviceid', 'jstoken'}
                    and type(field) in (str, int)):
                SECRETS.append(str(field))
    for record in records:
        for key in ('nickname', 'username', 'display_name', 'displayName', 'uid', 'public_uid'):
            identity = record.get(key)
            if type(identity) in (str, int) and str(identity):
                if key not in {'uid', 'public_uid'} and re.search(r'(?:\+?86[- ]?)?1[3-9]\d{9}', str(identity)):
                    log('官方身份字段为手机号，已隐藏')
                else:
                    log('官方账号身份（%s）：%s' % (key, identity))


def run_freepoint_account(index, account, dry):
    started = time.monotonic()
    counts = dict(total=3, success=0, alreadyComplete=0, skipped=0, failed=0)
    log('账号 %d 开始' % index)
    client = None
    for stage, label in enumerate(('参数与积分面板',) + tuple(x[1] for x in DAILY_TASKS), 1):
        tick = time.monotonic()
        log('账号 %d · 阶段 %d/3 · %s' % (index, stage, label))
        result = 'failure'
        if stage > 1 and client is None:
            counts['skipped'] += 1
            result = 'skipped'
            log('⏭️ 前置检查失败，未发起领取')
        else:
            try:
                if stage == 1:
                    if 'error' in account:
                        raise TaskError(account['error'])
                    if not account['stoken'] and not account['ptoken']:
                        raise TaskError('积分任务缺少产品 STOKEN，且没有同账号 PTOKEN 可用于换发')
                    client = Client(account['cookie'])
                    if dry:
                        log('✅ 预演：凭据格式检查通过；未查询面板')
                        log('⏭️ 预演：' + ('使用已配置产品 STOKEN' if account['stoken'] else
                            '将用同账号 BDUSS/PTOKEN 向官方接口换发 STOKEN') + '；未换发、未写缓存')
                    else:
                        if not account['stoken']:
                            client.exchange_stoken(account)
                            log('✅ 官方会话换发业务状态检查通过，令牌仅保存在本次运行内存')
                        else:
                            log('✅ 使用已配置的产品作用域 STOKEN，不触发换发')
                        show_identity(client.request('/api/genflowpro/freepoint/homenew'))
                        log('✅ 积分面板 HTTP 与业务状态检查通过')
                    counts['success'] += 1
                    result = 'success'
                elif dry:
                    counts['skipped'] += 1
                    result = 'skipped'
                    log('⏭️ 预演：将以 POST 领取 %s 奖励；未执行业务操作' % DAILY_TASKS[stage - 2][0])
                else:
                    value = client.request('/api/genflowpro/freepoint/taskComplete', DAILY_TASKS[stage - 2][0])
                    show_identity(value)
                    data = value.get('data')
                    if not isinstance(data, dict) or str(data.get('complete_status', '')).upper() != 'SUCCESS':
                        raise TaskError('奖励接口没有明确的 SUCCESS 完成状态')
                    reward = data.get('reward_point')
                    if isinstance(reward, str) and reward.isascii() and reward.isdigit():
                        reward = int(reward)
                    if type(reward) is not int or reward < 0:
                        raise TaskError('奖励积分字段缺失或无效')
                    if reward == 0:
                        counts['alreadyComplete'] += 1
                        result = 'alreadyComplete'
                        log('☑️ 已完成，无新增积分（业务状态 SUCCESS）')
                    else:
                        counts['success'] += 1
                        result = 'success'
                        log('✅ 领取成功，积分 +%d' % reward)
            except TaskError as exc:
                counts['failed'] += 1
                log('❌ ' + str(exc))
                if stage == 1:
                    client = None
            except Exception:
                counts['failed'] += 1
                log('❌ 阶段处理异常，已隐藏异常内容；继续独立处理其余任务和账号')
                if stage == 1:
                    client = None
        log('阶段结果：%s；耗时 %.2f 秒' % (result, time.monotonic() - tick))
    counts['seconds'] = round(time.monotonic() - started, 2)
    log(('账号 %d 统计：' % index) + ('总任务 %(total)d，成功 %(success)d，已完成 %(alreadyComplete)d，'
        '跳过 %(skipped)d，失败 %(failed)d，耗时 %(seconds).2f 秒' % counts))
    return counts


def integer(value):
    """只接受 JSON 整数或纯十进制字符串；缺失和布尔值都返回 None。"""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value.strip(), 10)
        except ValueError:
            return None
    return None



def activity_config(value):
    """从活动配置响应中取 (activityTid, signPoint)。"""
    rows = value.get("data")
    if not isinstance(rows, list):
        return None
    for row in rows:
        if not isinstance(row, dict):
            continue
        config = row.get("conf_value")
        if not isinstance(config, dict):
            continue
        tid_value = config.get("activityTid")
        if isinstance(tid_value, bool) or not isinstance(tid_value, (int, str)):
            continue
        tid = str(tid_value).strip()
        if not tid:
            continue
        point = integer(config.get("signPoint"))
        if point is None or point < 0:
            point = ACTIVITY_SIGN_POINT
        return tid, point
    return None


def extract_js_token(raw):
    """从 URL 编码的 JS 片段中取最后一对双引号内的风控 token。"""
    decoded = urllib.parse.unquote(str(raw or ""))
    end = decoded.rfind('"')
    if end < 0:
        return ""
    start = decoded.rfind('"', 0, end)
    if start < 0:
        return ""
    return decoded[start + 1:end]



def activity_request(client, account, url, post=False, allow_already=False):
    headers = dict(client.headers, Cookie=account['web_cookie'], Referer=ACTIVITY_REFERER)
    if post:
        headers['Content-Type'] = 'application/x-www-form-urlencoded;charset=UTF-8'
    req = urllib.request.Request(url, headers=headers, data=b'' if post else None,
                                 method='POST' if post else 'GET')
    value = client.json_request(req)
    code = integer(value.get('errno'))
    if code != 0 and not (allow_already and code == 10152):
        if code in (8001, 8002):
            raise TaskError('活动风控未通过（errno=%d），请重新登录后重试' % code)
        raise TaskError('活动接口未返回成功业务码（errno=%s）' % code)
    show_identity(value)
    return value


def run_activity_account(index, account, dry):
    started = time.monotonic()
    counts = dict(total=4, success=0, alreadyComplete=0, skipped=0, failed=0)
    labels = ('活动参数与配置', '活动签到面板', '活动风控凭证', '活动签到提交')
    ready, already = True, False
    client, tid, point, token = None, '', 0, ''
    for stage, label in enumerate(labels, 1):
        tick = time.monotonic()
        log('账号 %d · 活动阶段 %d/4 · %s' % (index, stage, label))
        result = 'skipped'
        try:
            if not ready or already:
                counts['skipped'] += 1
                log('⏭️ 前置阶段失败或今日已签到，跳过后续操作')
            elif stage == 1:
                if 'error' in account:
                    raise TaskError(account['error'])
                if not account['web_stoken']:
                    raise TaskError('网页 Cookie 缺少 STOKEN，请从官方活动页重新导出完整 Cookie；产品 STOKEN 不能替代')
                client = Client(account['web_cookie'])
                if dry:
                    log('✅ 预演：活动凭据格式检查通过；未查询活动配置')
                else:
                    value = activity_request(client, account, ACTIVITY_CONF_URL)
                    config = activity_config(value)
                    if not config:
                        raise TaskError('活动配置缺少有效 activityTid')
                    tid, point = config
                    log('✅ 活动配置读取成功')
                counts['success'] += 1
                result = 'success'
            elif dry:
                counts['skipped'] += 1
                log('⏭️ 预演：未查询面板、获取风控凭证或提交签到')
            elif stage == 2:
                value = activity_request(client, account, ACTIVITY_HOME_URL + '?' + urllib.parse.urlencode({'tid': tid}))
                data = value.get('data')
                if not isinstance(data, dict):
                    raise TaskError('活动面板缺少有效 data')
                continuous = max(0, integer(data.get('continuous_days')) or 0)
                total = max(0, integer(data.get('total_days')) or 0)
                log('✅ 活动面板读取成功，连续 %d 天，累计 %d 天' % (continuous, total))
                already = data.get('signed_today') is True
                result = 'alreadyComplete' if already else 'success'
                counts[result] += 1
                if already:
                    log('☑️ 今日已签到，面板 signed_today 为布尔 true')
            elif stage == 3:
                value = activity_request(client, account, ACTIVITY_TOKEN_URL)
                data = value.get('data')
                token = extract_js_token(data.get('jsToken')) if isinstance(data, dict) else ''
                if not token:
                    raise TaskError('签到风控凭证缺失或解析失败')
                SECRETS.append(token)
                log('✅ 风控凭证解析成功，仅保存在内存，不执行返回的 JavaScript')
                counts['success'] += 1
                result = 'success'
            else:
                query = urllib.parse.urlencode({'tid': tid, 'jsToken': token, 'aid': str(ACTIVITY_AID)})
                value = activity_request(client, account, ACTIVITY_SIGN_URL + '?' + query,
                                         post=True, allow_already=True)
                if integer(value.get('errno')) == 10152:
                    counts['alreadyComplete'] += 1
                    result = 'alreadyComplete'
                    log('☑️ 今日已签到（errno=10152）')
                else:
                    data = value.get('data')
                    if not isinstance(data, dict) or data.get('signed_today') is not True:
                        raise TaskError('签到未确认成功，signed_today 不是布尔 true')
                    counts['success'] += 1
                    result = 'success'
                    log('✅ 30 天签到成功，配置奖励 %d 积分，signed_today 为布尔 true' % point)
        except TaskError as exc:
            ready = False
            counts['failed'] += 1
            result = 'failure'
            log('❌ ' + str(exc))
        except Exception:
            ready = False
            counts['failed'] += 1
            result = 'failure'
            log('❌ 活动阶段异常，已隐藏异常内容')
        log('活动阶段结果：%s；耗时 %.2f 秒' % (result, time.monotonic() - tick))
    counts['seconds'] = round(time.monotonic() - started, 2)
    log(('账号 %d 活动统计：' % index) + ('总任务 %(total)d，成功 %(success)d，已完成 %(alreadyComplete)d，'
        '跳过 %(skipped)d，失败 %(failed)d，耗时 %(seconds).2f 秒' % counts))
    return counts



def current_activity_request(client, url, post=False, check_code=True):
    req = urllib.request.Request(url, headers=client.headers,
                                 data=b'{}' if post else None,
                                 method='POST' if post else 'GET')
    value = client.json_request(req)
    code = integer(value.get('errno'))
    if check_code and code != 0:
        raise TaskError('现行活动接口未返回成功业务码（errno=%s）' % code)
    show_identity(value)
    return value


def current_activity_panel(client, uk):
    query = urllib.parse.urlencode({'uid': uk, 'tid': SIGNIN30_TID})
    value = current_activity_request(client, ACTIVITY_HOME_URL + '?' + query + '&' + CLIENT_QUERY, True)
    data = value.get('data')
    if not isinstance(data, dict):
        raise TaskError('现行活动面板缺少 data')
    log('活动面板连续 %d 天，累计 %d 天' % (
        max(0, integer(data.get('continuous_days')) or 0),
        max(0, integer(data.get('total_days')) or 0)))
    next_days = integer(data.get('next_reward_days'))
    next_award = data.get('next_reward_award')
    if next_days and isinstance(next_award, str) and next_award.strip():
        log('再签 %d 天可得 %s' % (next_days, next_award))
    return data


def run_current_activity_account(index, account, dry):
    started = time.monotonic()
    labels = ('现行活动会话准备', '官方会话身份', '签到面板预读', '按需提交签到', '签到面板复读确认')
    counts = dict(total=len(labels), success=0, alreadyComplete=0, skipped=0, failed=0)
    ready, already = True, False
    client, uk = None, ''
    action_code = None
    for stage, label in enumerate(labels, 1):
        tick = time.monotonic()
        result = 'skipped'
        log('账号 %d · 现行活动阶段 %d/%d · %s' % (index, stage, len(labels), label))
        try:
            if not ready or already:
                counts['skipped'] += 1
                log('⏭️ 前置检查失败或今日已签到，跳过后续操作')
            elif stage == 1:
                if 'error' in account:
                    raise TaskError(account['error'])
                if not account['ptoken'] and not account['web_stoken']:
                    raise TaskError('现行活动需要 Cookie 内的 PTOKEN 或网页 STOKEN')
                client = Client(account['web_cookie'])
                if dry:
                    log('✅ 预演：会话参数格式检查通过，未换发、未查询、未提交签到')
                else:
                    if account['ptoken']:
                        token = client.exchange_stoken(account)
                        fields = parse_cookie(account['web_cookie'])
                        fields['stoken'] = ('STOKEN', token)
                        client.headers['Cookie'] = '; '.join(name + '=' + value for name, value in fields.values())
                        log('✅ 活动会话官方换发成功，完整 Cookie 其余字段已保留')
                    client.headers.update({'User-Agent': ACT_USER_AGENT, 'Referer': BASE_URL + '/genflowpro',
                                           'Accept': 'application/json', 'Content-Type': 'application/json'})
                counts['success'] += 1
                result = 'success'
            elif dry:
                counts['skipped'] += 1
                log('⏭️ 预演：未调用现行活动接口；正式运行以面板复读确认结果')
            elif stage == 2:
                value = current_activity_request(client, USERREPORT_URL)
                data = value.get('data')
                if not isinstance(data, dict):
                    raise TaskError('会话身份响应缺少 data')
                if not isinstance(data.get('bdstoken'), str) or not data['bdstoken'].strip():
                    raise TaskError('会话身份响应缺少 bdstoken')
                raw_uk = data.get('uk')
                if isinstance(raw_uk, bool) or not isinstance(raw_uk, (str, int)) or not str(raw_uk).strip():
                    raise TaskError('会话身份响应缺少有效 uk')
                uk = str(raw_uk).strip()
                log('✅ 官方账号公开 UID：' + uk)
                counts['success'] += 1
                result = 'success'
            elif stage == 3:
                data = current_activity_panel(client, uk)
                already = data.get('signed_today') is True
                result = 'alreadyComplete' if already else 'success'
                counts[result] += 1
                log('☑️ 今日已签到，面板 signed_today 为布尔 true' if already else '✅ 面板预读完成，尚需签到')
            elif stage == 4:
                query = urllib.parse.urlencode({'uid': uk, 'tid': SIGNIN30_TID})
                # 动作响应即使超时或返回 10152，也必须继续复读，不重试提交。
                try:
                    value = current_activity_request(client, ACTIVITY_SIGN_URL + '?' + query + '&' + CLIENT_QUERY,
                                                     True, check_code=False)
                    action_code = integer(value.get('errno'))
                    log('签到动作业务码 errno=%s，等待面板复读确认' % action_code)
                except TaskError:
                    log('⚠️ 签到动作响应不可确认，继续读取官方面板')
                counts['skipped'] += 1
                log('⏭️ 动作阶段暂不计业务成功，交由复读阶段确认')
            else:
                time.sleep(0.9)
                data = current_activity_panel(client, uk)
                if data.get('signed_today') is not True:
                    if action_code in (8001, 8002):
                        raise TaskError('签到未生效（errno=%d）：活动侧风控拒绝自动签到，'
                                        '请在官方客户端完成当天签到' % action_code)
                    raise TaskError('签到未生效，复读面板 signed_today 不是布尔 true')
                counts['success'] += 1
                result = 'success'
                log('✅ 现行 30 天签到成功，复读面板 signed_today 为布尔 true')
        except TaskError as exc:
            ready = False
            counts['failed'] += 1
            result = 'failure'
            log('❌ ' + str(exc))
        except Exception:
            ready = False
            counts['failed'] += 1
            result = 'failure'
            log('❌ 现行活动阶段异常，已隐藏异常内容')
        log('现行活动阶段结果：%s；耗时 %.2f 秒' % (result, time.monotonic() - tick))
    counts['seconds'] = round(time.monotonic() - started, 2)
    log(('账号 %d 现行活动统计：' % index) + ('总任务 %(total)d，成功 %(success)d，已完成 %(alreadyComplete)d，'
        '跳过 %(skipped)d，失败 %(failed)d，耗时 %(seconds).2f 秒' % counts))
    return counts


def run_account(index, account, dry, mode):
    results = []
    if mode in {'freepoint', 'all'}:
        results.append(run_freepoint_account(index, account, dry))
    if mode in {'activity', 'all'}:
        results.append(run_activity_account(index, account, dry))
    if mode == 'current-activity':
        results.append(run_current_activity_account(index, account, dry))
    totals = {key: sum(item[key] for item in results) for key in results[0]}
    log('账号 %d 汇总：总任务 %d，成功 %d，已完成 %d，跳过 %d，失败 %d，耗时 %.2f 秒' % (
        index, totals['total'], totals['success'], totals['alreadyComplete'],
        totals['skipped'], totals['failed'], totals['seconds']))
    return totals


# 通知在有总超时的子进程中执行，第三方模块输出不进入业务日志。
NOTIFY_WORKER = r"""
import importlib
import importlib.util
import json
import os
import subprocess
import sys

payload = json.load(sys.stdin)
sys.path.insert(0, payload['script_dir'])
paths = ['/ql/data/scripts/notify.py', '/ql/scripts/notify.py']
directory = os.getenv('QINGLONG_NOTIFY_DIR', '').strip()
if directory:
    paths.insert(0, os.path.join(directory, 'notify.py'))
modules = ['notify'] + paths
found = False
for item in modules:
    if item != 'notify' and not os.path.isfile(item):
        continue
    try:
        if item == 'notify':
            module = importlib.import_module(item)
        else:
            spec = importlib.util.spec_from_file_location('_qinglong_notify', item)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        sender = getattr(module, 'send', None)
        if callable(sender):
            found = True
            result = sender(payload['title'], payload['body'])
            if result is not False:
                sys.exit(0)
    except SystemExit as exc:
        if exc.code == 0:
            raise
        found = True
    except Exception:
        continue
js_paths = [os.path.join(os.path.dirname(path), 'sendNotify.js') for path in paths]
js_code = "const fs=require('fs');const p=JSON.parse(fs.readFileSync(0,'utf8'));Promise.resolve().then(()=>require(p.path).sendNotify(p.title,p.body)).then(r=>process.exit(r===false?1:0)).catch(()=>process.exit(1));"
for path in js_paths:
    if not os.path.isfile(path):
        continue
    found = True
    try:
        data = dict(payload, path=os.path.abspath(path))
        result = subprocess.run(['node', '-e', js_code], input=json.dumps(data),
                                text=True, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=15)
        if result.returncode == 0:
            sys.exit(0)
    except Exception:
        continue
sys.exit(1 if found else 3)
"""


def notification_enabled():
    switch = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    if switch in DISABLED or os.getenv('KUKU_NO_NOTIFY', '').strip() == '1':
        return False
    if 'QINGLONG_NOTIFY_SCRIPTS' in os.environ:
        selectors = re.split(r'[,;\s]+', os.environ['QINGLONG_NOTIFY_SCRIPTS'].strip())
        identities = {CATALOG_ID, 'kuku_daily.py', 'scripts/kuku_daily.py',
                      'candidates/' + CATALOG_ID + '/kuku_daily.py',
                      os.path.basename(__file__), os.path.abspath(__file__)}
        # 接受脚本目录相对路径；仅文件名选择器支持通配符。
        script_path = os.path.abspath(__file__).replace(os.sep, '/')
        matched = any(selector and (selector in identities or
                      ('/' in selector and script_path.endswith('/' + selector)) or
                      ('/' not in selector and any(fnmatch.fnmatchcase(os.path.basename(item), selector)
                                                  for item in identities)))
                      for selector in selectors)
        return matched
    # 策略未给默认名单；auto 不扩大通知范围，显式开关仍可启用。
    return switch in {'1', 'true', 'yes', 'on'}


def notify_summary(body, dry):
    selected = notification_enabled()
    if dry:
        log('通知：断网预演，拟发送摘要：' + body)
        log('通知：' + ('已选中；正式运行将通过青龙发送' if selected else '未选中或已关闭') +
            '；预演不导入通知模块、不启动通知进程')
        return 'dry-run' if selected else 'disabled'
    if not selected:
        log('通知：已按全局开关、脚本名单或兼容开关关闭')
        return 'disabled'
    payload = {'title': 'KukuAI 每日积分', 'body': redact(body),
               'script_dir': os.path.dirname(os.path.abspath(__file__))}
    # 通知提供方仅接收统计摘要，不继承本任务账号凭据或代理地址。
    child_env = {key: value for key, value in os.environ.items() if not key.startswith('KUKU_')}
    try:
        result = subprocess.run([sys.executable, '-c', NOTIFY_WORKER], input=json.dumps(payload),
                                text=True, env=child_env, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=25)
        status = 'sent' if result.returncode == 0 else 'unavailable' if result.returncode == 3 else 'failed'
    except subprocess.TimeoutExpired:
        status = 'timeout'
    except Exception:
        status = 'failed'
    log('通知状态：%s（保留业务退出码）' % status)
    return status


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


def main():
    args = sys.argv[1:]
    if args == ['--version']:
        print('KukuAI Daily v' + VERSION, flush=True)
        return 0
    start = time.monotonic()
    dry = enabled('KUKU_DRY_RUN')
    log('🗓️ KukuAI 每日积分')
    log('开始时间：' + datetime.datetime.now().isoformat(timespec='seconds'))
    log('运行模式：' + ('断网预演' if dry else '正式领取'))
    accounts = load_accounts()
    selected = list(enumerate(accounts, 1))
    error = ''
    mode = 'freepoint'
    switches = [arg for arg in args if arg in {'--legacy-freepoint', '--thirty-days', '--all-tasks', '--current-thirty-days'}]
    if switches:
        if len(switches) != 1:
            error = '任务开关只能选择一个'
        mode = {'--legacy-freepoint': 'freepoint', '--thirty-days': 'activity',
                '--all-tasks': 'all', '--current-thirty-days': 'current-activity'}[switches[0]]
        args = [arg for arg in args if arg not in switches]
    log('任务选择：' + {'freepoint': '每日积分', 'activity': '30 天签到', 'all': '每日积分及 30 天签到', 'current-activity': '现行 30 天签到（复读确认）'}[mode])
    if args:
        index = integer(args[1]) if len(args) == 2 and args[0] == '--only' and args[1].isdigit() else None
        if index is not None and 1 <= index <= len(accounts):
            selected = [(index, accounts[index - 1])]
        else:
            error = ('--token 令牌输出已停用；可配置 STOKEN 或留空以在任务内安全换发' if '--token' in args
                     else '参数错误：支持任务开关及 --only 有效账号序号')
    if not accounts:
        error = '未配置 KUKU_ACCOUNTS 或兼容凭据输入'
    log('账号数量：配置 %d，本次选择 %d' % (len(accounts), len(selected)))
    results = []
    if error:
        log('❌ 配置错误：' + error)
    else:
        for index, account in selected:
            _ql_log_account_entry(selected, index)
            results.append(run_account(index, account, dry, mode))
    failed = sum(item['failed'] > 0 for item in results)
    success = len(results) - failed
    code = 1 if error or failed else 0
    status = ('configuration-error' if error else 'partial-failure' if failed and success
              else 'failure' if failed else 'dry-run' if dry else 'success')
    totals = {key: sum(item[key] for item in results)
              for key in ('total', 'success', 'alreadyComplete', 'skipped', 'failed')}
    body = '状态：%s；账号总数 %d，成功 %d，失败 %d；子任务成功 %d，已完成 %d，跳过 %d，失败 %d' % (
        status, len(selected), success, failed + (len(selected) if error else 0), totals['success'],
        totals['alreadyComplete'], totals['skipped'], totals['failed'])
    footer, _ = random_text(dry_run=dry, timeout=3.0)
    notification = notify_summary(body + "\n" + footer, dry)
    finish = datetime.datetime.now().isoformat(timespec='seconds')
    log('----------------------------------------')
    log('📊 运行汇总｜' + body)
    log('总耗时：%.2f 秒；完成时间：%s；通知状态：%s；最终状态：%s' % (
        time.monotonic() - start, finish, notification, status))
    summary = {'task': 'kukuai', 'status': status, 'mode': 'dry-run' if dry else 'live',
               'accounts': len(selected), 'success': success,
               'failed': failed + (len(selected) if error else 0), 'configurationError': bool(error),
               'stages': totals, 'notification': notification, 'exitCode': code,
               'seconds': round(time.monotonic() - start, 2), 'finishedAt': finish}
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')), flush=True)
    print(footer, flush=True)
    return code


if __name__ == '__main__':
    sys.exit(main())
