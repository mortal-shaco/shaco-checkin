#!/usr/bin/env python3
# name: AutoClaw 国内版每日签到
# cron: 15 8 * * *
# 来源: L0NE-6/AutoClaw-Daily, autoclaw_cn_daily.py、autoclaw_intl_daily.py
# 协议和参数获取参考: autoclaw_login.py（MIT）
# 上游许可: MIT；维护版本采用 MIT，保留上游署名。
# MIT License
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
AutoClaw 国内版每日签到（兼容国际版的独立维护版）
功能：每日签到、登录态过期续期（含 agent-refresh 备用接口）、只读任务清单诊断、
北京当天活动积分流水核查；--promotion claim 显式触发登录活跃奖励并复核到账。
AUTOCLAW_PROMOTION 默认 off 保持既有签到行为；read 只读，claim 允许触发；仅续期模式不查活动。
上游新增活动接口与国际版参考一致，签名/每日签到/续期协议未变；无真实接口验证。
活动异常单独统计，不改写签到结论；任何已启用阶段失败仍以非零退出。
原脚本未提供 cron；此处建议每天北京时间 08:15 运行，可在青龙调整。
参数：AUTOCLAW_CN_TOKENS 每个非空行一个账号，禁止用 & 或 @ 分隔账号。
建议每行 JSON 对象：{"access":"登录态","refresh":"续期登录态","device_id":"设备标识"}。
兼容 token、token|refresh_token、token|refresh_token|device_id、备注|token|refresh_token|device_id。
也兼容旧备注|JWT、备注|JWT|refresh_token；不明确时请使用 JSON。
字段逐次仅按第一个 | 分割，最后一字段保留剩余文本；JWT 可带 Bearer 前缀。
获取：在 AutoClaw 国内版官方桌面端自行登录，从自己的登录响应安全提取
access_token、refresh_token 和同次登录的 device_id（不是接口 X-Authorization 的其他产品密钥）。
不要将登录响应发给他人。只有 access_token 时仍可签到，过期后需重新登录。
国际版：--region intl 使用 AUTOCLAW_INTL_TOKENS（同样的逐行格式）；
--region both 同时处理两地区；也可设置 AUTOCLAW_REGION=cn/intl/both。
默认 --region cn 保持国内版既有行为；--only N 使用所选地区列表中的序号，
both 时先国内版再国际版；显式选择的每个地区均须配置账号。
国际版必须使用国际版官方桌面端登录态。可从自己的登录响应提取；
若官方客户端只提供本机配置，在自己的电脑查看 ~/.openclaw-autoclaw/openclaw.json，
定位 models.providers 下 models[].headers 的 X-Authorization，去掉 Bearer 前缀后
填入 AUTOCLAW_INTL_TOKENS。运行脚本不读取、不依赖该文件或桌面端程序。
该来源通常只有 access，无法续期；失效后须重新登录并更新环境变量。
国际版可选 AUTOCLAW_INTL_STORE_FILE 与国内缓存隔离；国际凭据绝不发往国内接口。
AUTOCLAW_INTL_DRY_RUN=1 也启用全任务断网预演。
命令：--refresh-only 只续期；--only N 只运行第 N 个账号；--no-notify 关闭通知。
默认不落盘凭据；如需保存续期结果，显式设置 AUTOCLAW_CN_STORE_FILE 为受保护的
私有绝对路径，文件以 0600 原子写入，必须排除出公开订阅/仓库。续期仅刷新本次内存。
AUTOCLAW_CN_DRY_RUN=1 完全断网预演，既不读写缓存也不发送真实通知。
QINGLONG_NOTIFY 默认 auto（本脚本在默认通知名单中）；显式 1 开启、0 关闭。
QINGLONG_NOTIFY_SCRIPTS 设置后替换默认名单，支持目录相对路径、文件名通配符、目录编号；
以逗号、分号或空白分隔，空值关闭所有自动通知，* 全选；--no-notify 优先关闭。
支持青龙 notify.py/sendNotify.js，并保留青龙 API、PushPlus、Bark、企业微信、钉钉备用链。
定时脚本不发送短信、不登录新账号、不读取桌面配置；登录工具仅用作凭据获取参考。
无需私有仓库或桌面端程序参与执行；仅使用 Python 标准库，无额外运行依赖。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
_QL_LOG_TITLE = 'AutoClaw 国内版每日签到'
_QL_LOG_MODE_VARS = ('AUTOCLAW_CN_DRY_RUN',)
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


import argparse
import base64
import datetime
import fnmatch
import re
import hashlib
import hmac
import importlib.util
import json
import os
import platform as host_platform
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import uuid

import ssl
import urllib.error
import urllib.request
from urllib.parse import quote

USERAPI = "https://autoglm-acceleration-api.zhipuai.cn"
REGION_APIS = {"cn": USERAPI, "intl": "https://autoglm-api.autoglm.ai"}
TASK_COMPLETE_PATH = "/autoclaw-proxy/proxy/autoclaw-task-complete"
TASK_LIST_PATH = "/autoclaw-proxy/proxy/autoclaw-task-list"
REFRESH_PATH = "/userapi/v1/refresh"
REFRESH_FALLBACK_PATH = "/userapi/v1/agent-refresh"
TASK_ID = "daily_signin"
APP_ID = "100003"
APP_KEY = "38d2391985e2369a5fb8227d8e6cd5e5"
CLIENT_VERSION = "1.18.5"
AUTH_EXPIRED_CODES = (410000, 400000)
DRY = any(os.environ.get(name, "").lower() in ("1", "true", "yes", "on")
          for name in ("AUTOCLAW_CN_DRY_RUN", "AUTOCLAW_INTL_DRY_RUN"))
TITLE = "AutoClaw 国内版每日签到"
CATALOG_ID = "3813c988ddc0c592"
LEDGERS_PATH = ("/agent-assetmgr/api/v1/ledgers_std?asset_type=point&wallet_type=all"
                "&cursor=&page_size=50&flow_direction=income")
USER_INFO_PATH = "/userapi/v1/user-info"
ACTIVE_EVENT_TYPE_PREFIXES = ("autoclaw_user_active", "autoclaw_user_signup_day")
ACTIVE_ACTIVITY_PREFIXES = ("autoclaw_user_active_reward", "autoclaw_user_active_bonus",
                            "autoclaw_new_user_day_1_to_7_bonus")
PROMOTION_SETTLE_SECONDS = 1.5
SECRETS = set()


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


def remember_secrets(account):
    for field in ("access", "refresh", "device_id"):
        if account.get(field):
            SECRETS.add(account[field])


def log(message):
    text = str(message)
    for secret in sorted(SECRETS, key=len, reverse=True):
        text = text.replace(secret, "[凭据已隐藏]")
    _ql_log_print(time.strftime("[%H:%M:%S] ") + text, flush=True)


class TaskError(Exception):
    pass


def strip_bearer(value):
    value = str(value or "").strip()
    return value[7:].strip() if value.lower().startswith("bearer ") else value


def first_text(*values):
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Response:
    def __init__(self, status_code, content):
        self.status_code = status_code
        self.content = content

    def json(self):
        return json.loads(self.content.decode("utf-8"))


def request(method, url, headers=None, body=None, timeout=20):
    if DRY:
        raise TaskError("断网预演禁止请求")
    if not url.startswith("https://"):
        raise TaskError("拒绝非 HTTPS 请求")
    # 默认验证 TLS，不使用环境代理、不跟随重定向，不重试状态变更请求。
    request_headers = dict(headers or {})
    data = None if body is None else json.dumps(body).encode("utf-8")
    if data is not None:
        request_headers.setdefault("Content-Type", "application/json")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(),
                                        urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    try:
        req = urllib.request.Request(url, data=data, headers=request_headers, method=method)
        try:
            response = opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            content = response.read(1048577)
            if len(content) > 1048576:
                raise TaskError("接口响应超过大小限制")
            return Response(response.code, content)
    except (urllib.error.URLError, OSError, ValueError):
        raise TaskError("网络请求失败或超时（详情已脱敏）") from None


def json_of(response):
    try:
        value = response.json()
        if isinstance(value, dict):
            return value
    except (ValueError, TypeError, UnicodeError):
        pass
    raise TaskError("接口未返回有效 JSON 对象")


def accepted(response, payload):
    return response.status_code == 200 and type(payload.get("code")) is int and payload["code"] == 0


def show_identity(payload, account):
    data = payload.get("data")
    if not isinstance(data, dict):
        return
    # 登录/续期返回的新凭据同样不得通过身份字段泄漏。
    for key in ("access_token", "accessToken", "token", "refresh_token", "refreshToken", "device_id"):
        if isinstance(data.get(key), str) and data[key]:
            value = strip_bearer(data[key])
            if value:
                SECRETS.add(value)
    holders = [data]
    for key in ("user", "user_info", "account"):
        if isinstance(data.get(key), dict):
            holders.append(data[key])
    for holder in holders:
        for key in ("nickname", "username", "display_name", "displayName", "public_uid", "uid"):
            value = holder.get(key)
            if isinstance(value, (str, int)) and not isinstance(value, bool) and str(value):
                # 非凭据身份原样展示；手机号或包含凭据的异常字段不展示。
                phone = re.search(r"(?<!\d)(?:\+?86[ -]?)?1[3-9](?:[ -]?\d){9}(?!\d)", str(value))
                if not phone and not any(secret in str(value) for secret in SECRETS):
                    log("官方账号身份 " + key + ": " + json.dumps(value, ensure_ascii=False))


def signed_headers(token):
    timestamp = str(int(time.time()))
    sign = hashlib.md5(("%s&%s&%s" % (APP_ID, timestamp, APP_KEY)).encode("utf-8")).hexdigest()
    headers = {
        "Content-Type": "application/json",
        "Accept": "*/*",
        "X-Version": CLIENT_VERSION,
        "X-Product": "autoclaw",
        "X-Client-Type": "pc",
        "X-Harness-Type": "zcode",
        # 平台标识只认官方桌面端的 win / mac；Linux（容器）回落 win，发 linux 会被部分账号 403
        "X-Tm": "mac" if host_platform.system().lower() == "darwin" else "win",
        "X-Lang": "zh-CN",
        "X-Channel": "official",
        "X-Auth-Appid": APP_ID,
        "X-Auth-TimeStamp": timestamp,
        "X-Auth-Sign": sign,
        "X-Trace-Id": uuid.uuid4().hex,
    }
    if token:
        headers["authorization"] = "Bearer %s" % token
    return headers


def looks_like_token(value):
    return value.startswith(("eyJ", "Bearer ", "bearer ")) or value.count(".") >= 2 or len(value) > 80


def parse_account(line):
    if line.startswith("{"):
        try:
            obj = json.loads(line)
        except ValueError:
            raise TaskError("账号 JSON 格式错误") from None
        if not isinstance(obj, dict) or any(not isinstance(obj.get(k, ""), str) for k in ("access", "refresh", "device_id")):
            raise TaskError("账号 JSON 字段必须为文本")
        account = {k: obj.get(k, "") for k in ("access", "refresh", "device_id")}
    else:
        parts = []
        rest = line
        while "|" in rest and len(parts) < 3:
            value, rest = rest.split("|", 1)
            parts.append(value.strip())
        parts.append(rest.strip())
        access = refresh = device = ""
        if len(parts) == 4:
            _, access, refresh, device = parts
        elif len(parts) == 3:
            if looks_like_token(parts[0]):
                access, refresh, device = parts
            else:
                _, access, refresh = parts
        elif len(parts) == 2:
            if not looks_like_token(parts[0]) and looks_like_token(parts[1]):
                _, access = parts
            else:
                access, refresh = parts
        else:
            access = parts[0]
        account = {"access": access, "refresh": refresh, "device_id": device}
    account["access"] = strip_bearer(account["access"])
    account["refresh"] = strip_bearer(account["refresh"])
    if not account["access"] or any(c in account["access"] for c in "\r\n"):
        raise TaskError("账号缺少有效登录态")
    if "&" in line and not line.startswith("{"):
        raise TaskError("账号必须按换行分隔；含特殊字符的凭据请使用 JSON")
    return account


def cache_keys(account):
    return [hashlib.sha256(v.encode()).hexdigest() for v in (account.get("refresh"), account["access"]) if v]


def store_path(account):
    variable = "AUTOCLAW_INTL_STORE_FILE" if account.get("region") == "intl" else "AUTOCLAW_CN_STORE_FILE"
    value = os.environ.get(variable, "").strip()
    if not value:
        return None
    path = Path(value)
    if not path.is_absolute() or path.is_symlink():
        raise TaskError("缓存路径必须为非符号链接的私有绝对路径")
    return path


def read_store(path):
    if not path.exists():
        return {}
    if path.stat().st_mode & 0o077:
        raise TaskError("凭据缓存权限不安全，须设为 0600")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(value, dict):
            return value
    except (OSError, ValueError):
        pass
    raise TaskError("凭据缓存读取失败")


def apply_store(account):
    path = store_path(account)
    if not path:
        return
    store = read_store(path)
    for key in cache_keys(account):
        saved = store.get(key)
        if isinstance(saved, dict) and saved.get("access"):
            for field in ("access", "refresh", "device_id"):
                if not isinstance(saved.get(field, ""), str):
                    raise TaskError("凭据缓存字段无效")
            account.update({field: saved.get(field) or account[field] for field in ("access", "refresh", "device_id")})
            remember_secrets(account)
            log("使用显式配置的私有凭据缓存")
            return


def persist(account, old_keys):
    path = store_path(account)
    if not path:
        log("续期成功，仅更新本次内存；未启用凭据落盘")
        return
    temporary = None
    try:
        store = read_store(path)
        for key in set(old_keys + cache_keys(account)):
            store[key] = dict(account)
        with tempfile.NamedTemporaryFile(mode="w", dir=str(path.parent), delete=False, encoding="utf-8") as handle:
            temporary = handle.name
            os.chmod(temporary, 0o600)
            json.dump(store, handle, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        log("续期结果已保存至私有缓存（0600）")
    except OSError:
        raise TaskError("私有凭据缓存保存失败") from None
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


def refresh_account(account):
    if not account.get("refresh"):
        raise TaskError("账号没有 refresh_token，无法续期；请在官方客户端重新登录")
    old_keys = cache_keys(account)
    for path in (REFRESH_PATH, REFRESH_FALLBACK_PATH):
        log("续期请求：" + ("主接口" if path == REFRESH_PATH else "agent-refresh 备用接口"))
        body = {"refresh_token": account["refresh"], "source_id": "autoclaw"}
        if account.get("device_id"):
            body["device_id"] = account["device_id"]
        response = request("POST", REGION_APIS[account.get("region", "cn")] + path, signed_headers(account["access"]), body)
        payload = json_of(response)
        if payload.get("code") == 400002 and path == REFRESH_PATH:
            log("主接口签名校验未通过，尝试上游支持的备用接口")
            continue
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        access = strip_bearer(first_text(data.get("access_token"), data.get("accessToken"), data.get("token")))
        if not accepted(response, payload) or not access:
            raise TaskError("续期未通过业务校验；请重新获取该账号登录态")
        show_identity(payload, account)
        account["access"] = access
        account["refresh"] = strip_bearer(first_text(data.get("refresh_token"), data.get("refreshToken"))) or account["refresh"]
        remember_secrets(account)
        persist(account, old_keys)
        return
    raise TaskError("两个续期接口均未通过")


def task_list_hint(account):
    log("阶段诊断：读取任务清单（只读）")
    response = request("GET", REGION_APIS[account.get("region", "cn")] + TASK_LIST_PATH, signed_headers(account["access"]))
    payload = json_of(response)
    if not accepted(response, payload):
        raise TaskError("任务清单未通过业务校验")
    show_identity(payload, account)
    rows = payload.get("data")
    if isinstance(rows, list):
        for row in rows:
            if isinstance(row, dict) and row.get("task_id") == TASK_ID and row.get("completed") is True:
                log("任务清单显示今日已完成；未证明本次领取奖励")
                return
    log("任务清单未确认今日已完成")


def do_checkin(account):
    def complete():
        response = request("POST", REGION_APIS[account.get("region", "cn")] + TASK_COMPLETE_PATH, signed_headers(account["access"]), {"task_id": TASK_ID})
        return response, {} if response.status_code == 401 else json_of(response)
    log("提交每日签到任务")
    response, payload = complete()
    if response.status_code == 401 or payload.get("code") in AUTH_EXPIRED_CODES:
        refresh_account(account)
        log("续期后重新提交签到")
        response, payload = complete()
    if not accepted(response, payload):
        raise TaskError("签到接口未通过 HTTP 或业务码校验")
    show_identity(payload, account)
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    reward = data.get("reward_points", 0)
    try:
        reward = int(reward) if not isinstance(reward, bool) else 0
    except (ValueError, TypeError, OverflowError):
        reward = 0
    if data.get("success") is False:
        raise TaskError("接口明确返回签到失败")
    if reward > 0 or (data.get("success") is True and data.get("already_completed") is not True):
        log("✅ 签到成功，获得 %d 积分" % reward)
        return "success"
    if data.get("already_completed") is True:
        log("☑️ 今天已签到（接口明确确认）")
        return "alreadyComplete"
    task_list_hint(account)
    raise TaskError("上游未返回签到成功或已完成标记")


def today_key():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y-%m-%d")


def _promotion_entry(entry, today):
    if not isinstance(entry, dict):
        return None
    meta = entry.get("metadata") if isinstance(entry.get("metadata"), dict) else {}
    if str(meta.get("grant_date") or "") != today:
        return None
    event = str(meta.get("event_type") or "")
    activity = str(meta.get("activity_id") or "")
    if not (event.startswith(ACTIVE_EVENT_TYPE_PREFIXES)
            or activity.startswith(ACTIVE_ACTIVITY_PREFIXES)):
        return None
    value = entry.get("amount")
    try:
        points = int(value) if not isinstance(value, bool) else 0
    except (TypeError, ValueError, OverflowError):
        points = 0
    if points <= 0:
        raise TaskError("活动流水命中，但缺少有效正积分，无法确认到账")
    # 保留逐笔明细和合计能力，不输出服务端自由文本。
    return {"points": points, "date": today}


def promotion_status(account):
    log("只读查询北京当天活动积分流水（最近 50 笔收入）")
    response = request("GET", REGION_APIS[account.get("region", "cn")] + LEDGERS_PATH,
                       signed_headers(account["access"]))
    payload = json_of(response)
    if not accepted(response, payload):
        raise TaskError("活动流水未通过 HTTP 或业务码校验")
    show_identity(payload, account)
    data = payload.get("data")
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise TaskError("活动流水缺少有效 entries 列表")
    today = today_key()
    matched = [item for item in (_promotion_entry(entry, today) for entry in entries) if item]
    return {"granted": bool(matched), "points": sum(item["points"] for item in matched),
            "entries": matched}


def trigger_login_active(account):
    log("显式授权：调用登录活跃接口触发活动奖励，不主动轮换 refresh_token")
    response = request("POST", REGION_APIS[account.get("region", "cn")] + USER_INFO_PATH,
                       signed_headers(account["access"]),
                       {"source_id": "autoclaw", "device_id": account.get("device_id", "")})
    payload = json_of(response)
    if not accepted(response, payload):
        raise TaskError("登录活跃触发未通过 HTTP 或业务码校验")
    show_identity(payload, account)
    log("✅ 活跃接口已受理，等待流水复核；尚不视为奖励到账")


def do_promotion(account, mode):
    if mode == "off":
        log("⏭️ 活动福利已关闭")
        return "skipped"
    status = promotion_status(account)
    if not status["granted"] and mode == "claim":
        trigger_login_active(account)
        time.sleep(PROMOTION_SETTLE_SECONDS)
        status = promotion_status(account)
    if status["granted"]:
        for number, item in enumerate(status["entries"], 1):
            log("活动入账第 %d 笔：北京日期 %s，+%d 积分" % (number, item["date"], item["points"]))
        log("✅ 活动福利 +%d 已到账，共 %d 笔" % (status["points"], len(status["entries"])))
        return "success"
    if mode == "claim":
        raise TaskError("活跃触发后流水仍未确认当天奖励，可能未处于活动期或存在延迟；不宣称到账")
    log("☑️ 流水查询通过，最近 50 笔未发现当天活动入账；只读模式不触发奖励")
    return "success"


def post_json(url, payload, timeout=20):
    return request("POST", url, body=payload, timeout=timeout)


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
        return answer.status_code == 200 and str(json_of(answer).get("code")) == "200"
    except Exception:
        return False


def notify_bark(title, content):
    endpoint = _env("BARK_URL").rstrip("/")
    if not endpoint:
        return False
    try:
        answer = post_json(endpoint, {"title": title, "body": content, "group": "AutoClaw"})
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
        answer = post_json(hook, {"msgtype": "text",
                                  "text": {"content": ("%s\n%s" % (title, content))[:2000]}})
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
            digest = hmac.new(secret.encode(), ("%s\n%s" % (stamp, secret)).encode(),
                              hashlib.sha256).digest()
            hook += ("&" if "?" in hook else "?") + "timestamp=%s&sign=%s" % (
                stamp, quote(base64.b64encode(digest)))
        answer = post_json(hook, {"msgtype": "text",
                                  "text": {"content": "%s\n%s" % (title, content)}})
        return answer.status_code == 200 and json_of(answer).get("errcode") == 0
    except Exception:
        return False


def notify_ql(title, content):
    # 在独立子进程中加载青龙通知组件；捕获组件输出，防止第三方日志泄漏。
    candidates = []
    directory = os.environ.get("QINGLONG_NOTIFY_DIR", "")
    if directory:
        candidates.append(Path(directory) / "notify.py")
    try:
        spec = importlib.util.find_spec("notify")
        if spec and spec.origin:
            candidates.append(Path(spec.origin))
    except (ImportError, ValueError):
        pass
    candidates += [Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")]
    for path in dict.fromkeys(candidates):
        if not path.is_file():
            continue
        code = "import importlib.util,json,sys; s=importlib.util.spec_from_file_location('notify',sys.argv[1]); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); a=json.load(sys.stdin); m.send(*a)"
        try:
            result = subprocess.run([sys.executable, "-c", code, str(path)], input=json.dumps([title, content]), text=True, capture_output=True, timeout=30)
            if result.returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            pass
    js_paths = ([Path(directory) / "sendNotify.js"] if directory else []) + [Path("/ql/data/scripts/sendNotify.js"), Path("/ql/scripts/sendNotify.js")]
    for path in js_paths:
        if path.is_file():
            code = "let x='';process.stdin.on('data',d=>x+=d);process.stdin.on('end',async()=>{try{await require(process.argv[1]).sendNotify(...JSON.parse(x));}catch(e){process.exitCode=1;}});"
            try:
                result = subprocess.run(["node", "-e", code, str(path)], input=json.dumps([title, content]), text=True, capture_output=True, timeout=30)
                if result.returncode == 0:
                    return True
            except (OSError, subprocess.TimeoutExpired):
                pass
    # 保留上游显式配置的青龙 API 推送备用通道。
    endpoint, token = _env("QL_URL").rstrip("/"), _env("QL_TOKEN")
    if endpoint and token:
        try:
            response = post_json(endpoint + "/api/system/notify?token=" + quote(token, safe=""), {"title": title, "content": content}, timeout=15)
            return response.status_code == 200 and str(json_of(response).get("code")) in ("0", "200")
        except Exception:
            pass
    return False


def notification_enabled(disabled):
    switch = _env("QINGLONG_NOTIFY").lower()
    if disabled or switch in ("0", "false", "no", "off"):
        return False
    if switch in ("1", "true", "yes", "on"):
        return True
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return True  # 本维护任务是默认通知名单成员。
    selectors = [s for s in re.split(r"[,;\s]+", os.environ["QINGLONG_NOTIFY_SCRIPTS"]) if s]
    names = {CATALOG_ID, Path(__file__).name, "autoclaw_cn_daily.py",
             "checkin/autoclaw_cn_daily.py", "scripts/checkin/autoclaw_cn_daily.py",
             "candidates/3813c988ddc0c592/autoclaw_cn_daily.py"}
    # 同时支持脚本实际位于青龙 scripts 目录中的相对路径。
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            names.add(Path(__file__).absolute().relative_to(root).as_posix())
        except ValueError:
            pass
    return any(fnmatch.fnmatchcase(name, selector) for selector in selectors for name in names)


def notify_all(content, disabled):
    if not notification_enabled(disabled):
        log("⏭️ 通知已关闭")
        return "disabled"
    if DRY:
        log("⏭️ 断网预演：模拟通知，摘要：" + content)
        return "dry-run"
    delivered = notify_ql(TITLE, content)
    if not delivered:
        for handler in (notify_pushplus, notify_bark, notify_wecom, notify_dingtalk):
            if handler(TITLE, content):
                delivered = True
                break
    log("✅ 脱敏通知已发送" if delivered else "⚠️ 通知不可用或发送失败，保留业务退出码")
    return "sent" if delivered else "unavailable"


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        raise TaskError("命令参数无效；支持 --region cn/intl/both、--only 正整数、--refresh-only、--promotion off/read/claim、--no-notify")


def main():
    started = time.monotonic()
    log("========== " + TITLE + " ==========")
    log("开始时间：" + time.strftime("%Y-%m-%d %H:%M:%S"))
    log("运行模式：" + ("断网预演" if DRY else "真实运行"))
    lines = []
    results = []
    configuration_error = False
    disabled = "--no-notify" in sys.argv
    try:
        parser = SafeParser(description=TITLE)
        parser.add_argument("--region", choices=("cn", "intl", "both"), default=_env("AUTOCLAW_REGION") or "cn")
        parser.add_argument("--promotion", choices=("off", "read", "claim"), default=_env("AUTOCLAW_PROMOTION") or "off")
        parser.add_argument("--only", type=int)
        parser.add_argument("--refresh-only", action="store_true")
        parser.add_argument("--no-notify", action="store_true")
        args = parser.parse_args()
        disabled = args.no_notify
        if args.region not in ("cn", "intl", "both"):
            raise TaskError("AUTOCLAW_REGION 只能为 cn、intl 或 both")
        if args.promotion not in ("off", "read", "claim"):
            raise TaskError("AUTOCLAW_PROMOTION 只能为 off、read 或 claim")
        regions = ("cn", "intl") if args.region == "both" else (args.region,)
        missing = []
        for region in regions:
            variable = "AUTOCLAW_CN_TOKENS" if region == "cn" else "AUTOCLAW_INTL_TOKENS"
            entries = [line.strip() for line in _env(variable).splitlines()
                       if line.strip() and not line.strip().startswith("#")]
            if not entries:
                missing.append(variable)
            lines.extend((region, line) for line in entries)
        log("地区模式：" + args.region + "；配置账号数：%d" % len(lines))
        if missing:
            log("❌ 缺少所选地区凭据：" + "、".join(missing))
            configuration_error = True
        if not lines:
            raise TaskError("所选地区未配置账号；请按每个非空行一个账号填写")
        if args.only is not None and not 1 <= args.only <= len(lines):
            raise TaskError("--only 必须指定存在的账号序号")
        _ql_human_log.account_plan(lines)
        for index, (region, line) in enumerate(lines, 1):
            if args.only is not None and index != args.only:
                continue
            account_start = time.monotonic()
            stats = {"total": 0, "success": 0, "alreadyComplete": 0, "skipped": 0, "failure": 0}
            failed = False
            log("----- 账号 %d（%s）-----" % (index, "国际版" if region == "intl" else "国内版"))
            stages = [("参数校验", None), ("凭据缓存", None), ("仅续期" if args.refresh_only else "每日签到", None)]
            if not args.refresh_only:
                stages.append(("活动福利（%s）" % args.promotion, None))
            account = None
            for number, (name, _) in enumerate(stages, 1):
                stage_start = time.monotonic()
                stats["total"] += 1
                log("阶段 %d/%d：%s" % (number, len(stages), name))
                outcome = "success"
                try:
                    if failed:
                        outcome = "skipped"
                        log("⏭️ 前置阶段失败，跳过")
                    elif number == 1:
                        account = parse_account(line)
                        account["region"] = region
                        remember_secrets(account)
                        log("✅ 参数校验通过（凭据不显示）")
                    elif DRY:
                        outcome = "skipped"
                        log("⏭️ DRY_RUN_OK：模拟阶段，不联网、不读写凭据")
                    elif number == 2:
                        apply_store(account)
                        log("✅ 缓存阶段完成")
                    elif number == 4:
                        outcome = do_promotion(account, args.promotion)
                    elif args.refresh_only:
                        refresh_account(account)
                        log("✅ token 续期成功")
                    else:
                        outcome = do_checkin(account)
                except TaskError as error:
                    log("❌ " + str(error))
                    outcome, failed = "failure", True
                except Exception:
                    log("❌ 阶段异常（已隐藏原始异常及响应）")
                    outcome, failed = "failure", True
                stats[outcome] += 1
                log("阶段 %d 耗时 %.2f 秒" % (number, time.monotonic() - stage_start))
            log("账号 %d 统计：总任务 %d，成功 %d，已完成 %d，跳过 %d，失败 %d，耗时 %.2f 秒" % (index, stats["total"], stats["success"], stats["alreadyComplete"], stats["skipped"], stats["failure"], time.monotonic() - account_start))
            results.append({"account": index, "region": region, "status": "failure" if failed else ("dry-run" if DRY else "success"), "tasks": stats})
    except TaskError as error:
        log("配置账号数：%d" % len(lines))
        log("❌ 配置错误：" + str(error))
        configuration_error = True
    failures = sum(r["status"] == "failure" for r in results)
    successes = len(results) - failures
    exit_code = 1 if configuration_error or failures else 0
    status = "configuration-error" if configuration_error else ("partial-failure" if failures and successes else "failure" if failures else "dry-run" if DRY else "success")
    count = len(results) if results else len(lines)
    configuration_failures = len(missing) if configuration_error and "missing" in locals() and missing else (1 if configuration_error else 0)
    reported_failures = failures
    content = "账号总数 %d，成功数 %d，失败数 %d；状态 %s" % (count, successes, reported_failures, status)
    content += "；配置错误数 %d" % configuration_failures
    log("汇总阶段 1/1：任务汇总与通知")
    notification_start = time.monotonic()
    _ql_run_footer, _ = random_text(dry_run=DRY, timeout=3.0)
    try:
        notification = notify_all((content + "\n" + _ql_run_footer), disabled)
    except Exception:
        log("⚠️ 通知组件异常，保留业务退出码（详情已脱敏）")
        notification = "unavailable"
    log("汇总阶段 1 耗时 %.2f 秒" % (time.monotonic() - notification_start))
    totals = {key: sum(r["tasks"][key] for r in results) for key in ("total", "success", "alreadyComplete", "skipped", "failure")}
    log("----------------------------------------")
    log(content)
    log("子任务统计：" + json.dumps(totals, ensure_ascii=False))
    log("总耗时：%.2f 秒" % (time.monotonic() - started))
    log("完成时间：" + time.strftime("%Y-%m-%d %H:%M:%S"))
    log("最终状态：" + status + "；通知状态：" + notification)
    _ql_log_print("TASK_SUMMARY=" + json.dumps({"status": status, "mode": "dry-run" if DRY else "live", "accountCount": count, "successCount": successes, "failureCount": reported_failures, "accounts": results, "tasks": totals, "notification": notification, "exitCode": exit_code, "configurationFailureCount": configuration_failures}, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
