#!/usr/bin/env python3
# name: 森空岛每日任务
# cron: 33 1 * * *
# SPDX-License-Identifier: GPL-3.0
# publish-path: scripts/skland_daily.py
# 合并作品采用 GPL-3.0；下列原 MIT 许可与署名继续保留。
# 归档来源：CN-Grace/QinglongScripts contributors，skyland.py（MIT）。
# Original attribution: CN-Grace/QinglongScripts contributors.
# 归档来源：f1owkang/QingSkyland，skyland.py（MIT）。
# 归档 GPL 声明原文：
# Derived from nuthx/auto-sign, skland/skland-demo.py and skland/SecuritySm.py.
# Upstream GPL-3.0 attribution retained; original source comments retained below.
# 本文件为自由软件，依据 GNU 通用公共许可证第 3 版分发；不提供任何担保。
# GPL-3.0 许可文本：https://www.gnu.org/licenses/gpl-3.0.html
# 合并来源：AdiEcho/skyland-auto-sign-ql，skyland.py，Author: AdiEcho，Update: 2026/1/29
# 来源提交：2497b43c9b764e054dadd2dd86e354dacaffc840
# 终末地接口交叉参考：e02ed814df52c998、0bde30a1db078051（MIT）。
# 终末地双区来源：Andrewww1228/Python-Endfield-Auto-Sign-In-with-Github，
# Endfield_auto_signin.py，ee4f48341e6e896f257076f4cd6a79d8f0d2bb74（MIT）。
# 合并来源：bwmgd/skyland-auto-sign，skyland.py，Author: Bwmgd，Update: 2024/10/09
# 原始归属：https://github.com/xxyz30/skyland-auto-sign
# 镜像归属：https://gitee.com/FancyCabbage/skyland-auto-sign
# 原始签到调度：0 30 8 * * *（青龙六字段）；仅签到可配置 30 8 * * *。
# 上游：siwuli/skland-daily，skland_daily.py
# 来源提交：c6159b4ca574b4493ae8b94e56a861c7e9e06955
# 原文件未包含版权声明；保留原功能实现及作者归属。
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
"""森空岛每日任务与终末地双区签到。

森空岛的每个版区都有独立的每日检票；版区帖子支持读取及显式点赞。
社区分享需要在本人官方客户端完成。独立终末地模式仅执行游戏角色签到。

既可作为青龙面板的定时任务运行，也可在命令行独立运行。

环境变量及获取方法:
    SKLAND_TOKEN 为规范账号入口，每个非空行一个账号，禁止用分号、逗号、&或@分隔账号。
    兼容 SKYLAND_TOKEN、SKLAND_ACCOUNTS（空时 TOKEN）、SKYLAND_TOKENS；按此顺序追加去重。
    旧组通行证原文以及 JSON token/data.content 始终作为完整通行证换取授权，
    只有规范原文 cred:token 或显式 cred/token JSON 使用直接会话凭据。
    SKLAND_ACTION=sign 显式开启两款游戏；SKLAND_GAMES 筛选，不设置动作仍为社区任务。
    SKLAND_ACTION=send-code 只发送短信；JSON phone/code 用于已有短信码登录。
    SKLAND_REFRESH=1 才刷新；SKYLAND_TOKEN_FILE 同时 SKYLAND_READ_FILE=1 才只读当前目录内文件。
    两个 DRY_RUN 变量或 --dry-run 均断网，预演不读凭据文件、不调用通知模块。
    SKYLAND_MODE、SKYLAND_SILENT_OK、USE_PROXY、NOTIFY_TITLE 保留归档语义。
    EXIT_WHEN_FAIL 为旧配置兼容输入；任何账号失败仍以非零退出。
    完整兼容细则与账号参数说明见随交付的 contract.json。
      登录官方鹰角通行证网页后，在开发者工具中查看本人登录响应里的 token；
      或在森空岛官方客户端抓取本人授权响应的 cred 和 token，写为 cred:token；
      也支持单行 JSON {"cred":"本人凭据","token":"本人签名凭据"}，
      以及官方 web-api 返回的 {"data":{"content":"本人通行证凭据"}}。
      账密登录可使用单行 JSON {"phone":"本人手机号","password":"本人密码"}，
      两项须属于同一个账号；不要将凭据发给他人。
    SKLAND_PHONE / SKLAND_PASSWORD 兼容旧账密输入，必须成对设置。
    SKLAND_TOKEN_N / SKLAND_PHONE_N / SKLAND_PASSWORD_N 兼容旧序号输入。
    SKLAND_DID 为本人官方会话使用的 dId；国际服使用 SKPORT_DID。
    每行 JSON 的 did 优先，缺少对应区服的本人设备标识时，正式运行停止该账号。
    SKLAND_ZONE_IDS 逗号分隔的 gameId，从官方版区列表接口获取；默认全部。
    SKLAND_ACTIONS 默认 checkin,view；显式添加 like 可为已读取帖子点赞；share 保留官方操作提示。
    attendance 为明日方舟绑定角色签到（领取游戏奖励），与社区 checkin 不同。
    SKLAND_ACTIONS=attendance 可只运行原始签到；attendance,checkin,view 可一起运行。
    endfield 为终末地绑定角色签到，必须显式开启，不改变 attendance 的明日方舟语义。
    SKLAND_ACTIONS=attendance,endfield 可以在森空岛原调度运行两款游戏签到。
    终末地自动读取绑定接口中的 roles，无需另配角色凭据；单角色失败继续其余角色。
    原终末地调度使用 --endfield。原 ENDFIELD_ACCOUNTS、SKYLAND_TOKEN、SKPORT_TOKEN 仍可用。
    国服若归并到 SKLAND_TOKEN，使用单行 JSON 并加 scheduledEndfield:true，使该账号也进入 08:35 调度。
    双区分别使用本人鹰角通行证或 GRYPHLINE 会话；签到前按官方当日状态判断是否需要提交。
    SKLAND_ZONE_IDS 只筛选社区版区，不筛选游戏绑定角色。
    SKYLAND_TYPE 仅在旧 SKLAND_ACCOUNTS/TOKEN 输入且未设置 SKLAND_ACTION 时兼容 sign/send-code。
    SKLAND_VIEW_COUNT / SKLAND_LIKE_COUNT / SKLAND_SHARE_COUNT 默认 5/10/1。
    SKLAND_NOTIFY_URL 可选 HTTPS 自有通知服务，发送脱敏 JSON 汇总。
    SKLAND_DRY_RUN=1 完全断网，只校验配置和模拟流程，不登录、不发通知请求。
    QINGLONG_NOTIFY 未设置时按上架状态，0/false/no/off 关闭通知。
    QINGLONG_NOTIFY_DIR 可选，青龙 notify.py 所在目录。

命令行:
    python3 skland_daily.py [--dry-run] [--actions checkin,view] [--zones 1,2]
    python3 skland_daily.py --endfield [--dry-run]
保留森空岛 33 1 * * * 与终末地 35 8 * * * 两个独立调度，沿用面板时区。

退出码:
    0 全部账号成功；1 存在失败或配置错误，便于定时任务判断执行结果。
"""
_QL_LOG_TITLE = '森空岛每日任务'
_QL_LOG_MODE_VARS = ('SKLAND_DRY_RUN',)
_QL_LOG_SCHEMA = (('taskStatistics',), ('accountStatistics',), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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

import argparse
import fcntl
import hashlib
import hmac
import json
import logging
import io
import signal
import importlib.util
import importlib
from pathlib import Path
from contextlib import contextmanager, redirect_stdout, redirect_stderr
import os
import re
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
from urllib.parse import urlencode

from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError, URLError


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


class HttpFailure(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HttpResponse:
    def __init__(self, status, body, headers=None):
        self.status_code = status
        self.body = body
        self.headers = headers or {}

    def json(self):
        return json.loads(self.body.decode("utf-8"))

    def raise_for_status(self):
        if not 200 <= self.status_code < 300:
            raise HttpFailure("HTTP 请求失败")


class HttpClient:
    """标准库 HTTP 实现：TLS 校验、超时、响应大小限制、禁止重定向。"""
    def request(self, method, url, *, params=None, data=None, headers=None,
                timeout=30, allow_redirects=False, json=None):
        if offline_mode():
            raise HttpFailure("预演禁止网络请求")
        if params:
            url += ("&" if "?" in url else "?") + params
        headers = dict(headers or {})
        if json is not None:
            data = compact_json(json)
            headers["content-type"] = "application/json"
        if isinstance(data, str):
            data = data.encode("utf-8")
        request = Request(url, data=data, headers=headers, method=method)
        try:
            try:
                response = build_opener(NoRedirect(), *proxy_handlers()).open(request, timeout=timeout)
            except HTTPError as exc:
                response = exc
            with response:
                body = response.read(2097153)
                if len(body) > 2097152:
                    raise HttpFailure("响应过大")
                return HttpResponse(response.code, body, dict(response.headers))
        except (URLError, OSError, ValueError):
            raise HttpFailure("网络请求失败") from None

    def close(self):
        pass

    @classmethod
    def post(cls, url, **kwargs):
        return cls().request("POST", url, **kwargs)


__version__ = "1.0.0"

# --------------------------------------------------------------- 服务常量 --

ZONAI_BASE = "https://zonai.skland.com"
HYPERGRYPH_BASE = "https://as.hypergryph.com"

#: 森空岛应用标识，用于把鹰角通行证 token 换成授权码
SKLAND_APP_CODE = "4ca99fa6b56cc2ba"

END_FAMILY = {
    "cn": (ZONAI_BASE, HYPERGRYPH_BASE, SKLAND_APP_CODE, "https://game.skland.com"),
    "global": ("https://zonai.skport.com", "https://as.gryphline.com", "6eb76d4e13aa36e6", "https://game.skport.com"),
}
END_ROUTE = "/web/v1/game/endfield/attendance"
BINDING_ROUTE = "/api/v1/game/player/binding"
REGION_NAMES = {"cn": "国服", "global": "国际服"}
END_REGION = {"cn": "cn", "skland": "cn", "国服": "cn", "china": "cn",
              "global": "global", "skport": "global", "国际服": "global", "overseas": "global"}
RESTRICTED_CODES = {401, 403, 412, 418, 423, 429, 451, 503}
RESTRICTED_NOTICE = re.compile(r"验证码|人机验证|安全验证|风控|访问受限|请求频繁|限流|captcha|rate.limit|too many requests", re.I)


PLATFORM = "3"
VERSION_NAME = "1.0.0"

#: 签名时间戳相对服务端的时间补偿（秒）
TIMESTAMP_OFFSET = 2

APP_USER_AGENT = (
    "Mozilla/5.0 (Linux; Android 12; SM-A5560 Build/V417IR; wv) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Version/4.0 Chrome/101.0.4951.61 Safari/537.36; SKLand/1.52.1"
)
WEB_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

DEFAULT_TIMEOUT = 30.0

#: 连续请求之间的间隔，避免对接口造成无谓压力
REQUEST_INTERVAL = 0.3

#: 网络异常与 5xx 的重试次数
REQUEST_RETRIES = 2

#: 点赞动作的接口动作码
ACTION_CODE_LIKE = 12

#: 帖子流使用的分类类型，kind=20 为综合讨论区
POST_CATE_KIND = 20
#: 帖子排序方式，4 表示按最新回复
POST_SORT_TYPE = "4"
POST_PAGE_SIZE = "10"
#: 单页取不满时的最大翻页次数
POST_MAX_PAGES = 3

ACTION_CHECKIN = "checkin"
ACTION_VIEW = "view"
ACTION_LIKE = "like"
ACTION_SHARE = "share"
ACTION_ATTENDANCE = "attendance"
ACTION_ENDFIELD = "endfield"
ALL_ACTIONS = (ACTION_CHECKIN, ACTION_VIEW, ACTION_LIKE, ACTION_SHARE, ACTION_ATTENDANCE, ACTION_ENDFIELD)

#: 服务端提示"今天已经签到过"的文案特征
ALREADY_SIGNED_HINTS = ("重复签到", "已签到", "已检票")

log = logging.getLogger("skland")


# ----------------------------------------------------------------- 异常 --

class SklandError(Exception):
    """脚本可预期的错误：配置、网络或接口返回异常。"""


class ServiceStop(SklandError):
    """需要在本人官方会话中完成人机验证或处理请求限制。"""


class SklandApiError(SklandError):
    """接口返回了业务错误码。"""

    def __init__(self, message: str, code: Optional[int] = None) -> None:
        super().__init__(message)
        self.code = code


# ----------------------------------------------------------------- 签名 --

def compact_json(value: Dict[str, Any]) -> str:
    """按签名要求序列化：无多余空白，保留非 ASCII 字符原样。"""
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


class Signer:
    """森空岛接口签名。

    签名内容由「请求路径 + 查询串 + 请求体 + 时间戳 + 公共头」拼接而成，
    再依次经过 HMAC-SHA256（密钥为签名 token）与 MD5 两级摘要。
    公共头的字段顺序参与签名，构造时不可调整。
    """

    @staticmethod
    def sign(
        path: str,
        *,
        token: str,
        timestamp: str,
        headers: Dict[str, str],
        query: Optional[Dict[str, Any]] = None,
        body: Optional[str] = None,
    ) -> str:
        payload = "{}{}{}{}{}".format(
            path,
            urlencode(query or {}),
            body or "",
            timestamp,
            compact_json(headers),
        )
        digest = hmac.new(
            token.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        return hashlib.md5(digest.encode("utf-8")).hexdigest()

    @classmethod
    def build_headers(
        cls,
        path: str,
        *,
        cred: str,
        token: str,
        did: str,
        query: Optional[Dict[str, Any]] = None,
        body: Optional[str] = None,
        now: Optional[int] = None,
    ) -> Dict[str, str]:
        """生成一次请求所需的完整请求头（含签名）。"""
        timestamp = str((int(time.time()) if now is None else now) - TIMESTAMP_OFFSET)
        common = {
            "platform": PLATFORM,
            "timestamp": timestamp,
            "dId": did,
            "vName": VERSION_NAME,
        }
        headers = {
            "user-agent": APP_USER_AGENT,
            "accept-encoding": "identity",
            "connection": "close",
            "x-requested-with": "com.hypergryph.skland",
            "cred": cred,
            "sign": cls.sign(
                path, token=token, timestamp=timestamp, headers=common, query=query, body=body
            ),
        }
        headers.update(common)
        return headers


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, "").strip() or default


def _split_entries(value: str) -> List[str]:
    return [item.strip() for item in re.split(r"[;,\n]", value) if item.strip()]


def _env_int(name: str, default: int) -> int:
    raw = _env(name)
    if not raw:
        return default
    try:
        value = int(raw)
        if value < 0:
            raise ValueError
        return value
    except ValueError:
        raise SklandError("环境变量 {} 需要是非负整数".format(name))


@dataclass
class Account:
    """一个账号的凭据与运行状态。

    凭据可以是 ``entry``（现成的 token 或 cred:token），也可以是
    ``phone`` 与 ``password``（登录时自动换取），两者取其一。
    """

    configuration_error: str = ""
    region: str = "cn"
    entry: str = ""
    code: str = ""
    device_protocol: str = "current"
    passport_only: bool = False
    phone: str = ""
    password: str = ""
    cred: str = ""
    token: str = ""
    user_id: Optional[str] = None
    did: str = ""

    @property
    def label(self) -> str:
        return REGION_NAMES[self.region]


def _account_indexes() -> List[str]:
    """SKLAND_TOKEN_N / SKLAND_PHONE_N 的序号后缀，无后缀的排在最前。"""
    indexes = [""]
    for key in os.environ:
        match = re.fullmatch(r"SKLAND_(?:TOKEN|PHONE|PASSWORD)_(\d+)", key)
        if match and match.group(1) not in indexes:
            indexes.append(match.group(1))
    return sorted(indexes, key=lambda item: (item != "", int(item or 0)))


def _env_accounts(*, endfield_only=False) -> List[Account]:
    """收集账号：先取直接凭据，再补账密登录，相同序号视为同一个账号。"""
    accounts: List[Account] = []
    seen: Set[str] = set()

    for index in _account_indexes():
        suffix = "_{}".format(index) if index else ""
        for entry in _env("SKLAND_TOKEN" + suffix).splitlines():
            entry = entry.strip()
            if not entry:
                continue
            if endfield_only:
                try:
                    value = json.loads(entry)
                except ValueError:
                    continue
                if not isinstance(value, dict) or value.get("scheduledEndfield") is not True:
                    continue
            if entry not in seen:
                seen.add(entry)
                try:
                    accounts.append(parse_account(entry, community=not endfield_only))
                except SklandError as exc:
                    accounts.append(Account(configuration_error=str(exc)))

        if endfield_only:
            continue
        phone = _env("SKLAND_PHONE" + suffix)
        password = _env("SKLAND_PASSWORD" + suffix)
        if not phone and not password:
            continue
        if not (phone and password):
            accounts.append(Account(configuration_error="SKLAND_PHONE 与 SKLAND_PASSWORD 需要成对设置"))
            continue
        if phone not in seen:
            seen.add(phone)
            accounts.append(Account(phone=phone, password=password))

    return accounts


@dataclass
class Config:
    """运行配置，来自环境变量与命令行参数的合并结果。"""

    accounts: List[Account] = field(default_factory=list)
    did: str = ""
    zone_ids: Set[str] = field(default_factory=set)
    actions: Set[str] = field(default_factory=lambda: {ACTION_CHECKIN, ACTION_VIEW})
    view_count: int = 5
    like_count: int = 10
    share_count: int = 1
    notify_url: str = ""
    endfield_mode: bool = False
    timeout: float = DEFAULT_TIMEOUT

    @classmethod
    def from_env(cls, args: argparse.Namespace) -> "Config":
        if getattr(args, "endfield", False):
            if args.actions or args.zones:
                raise SklandError("--endfield 的独立调度仅支持终末地，不叠加社区任务")
            try:
                timeout = float(_env("ENDFIELD_TIMEOUT", "20"))
            except ValueError:
                raise SklandError("ENDFIELD_TIMEOUT 须为 5 至 60 秒") from None
            if not 5 <= timeout <= 60:
                raise SklandError("ENDFIELD_TIMEOUT 须为 5 至 60 秒")
            return cls(accounts=endfield_accounts(), actions={ACTION_ENDFIELD},
                       endfield_mode=True, timeout=timeout, notify_url=_env("SKLAND_NOTIFY_URL"))
        explicit_action = compatibility_action()
        actions = _split_entries(args.actions) if args.actions else _split_entries(
            _env("SKLAND_ACTIONS", "checkin,view")
        )
        if explicit_action == "send-code":
            if args.actions or _env("SKLAND_ACTIONS"):
                raise SklandError("send-code 不能与 SKLAND_ACTIONS 或 --actions 同时设置")
            actions = ["send-code"]
        elif not args.actions and not _env("SKLAND_ACTIONS") and explicit_action == "sign":
            games = _env("SKLAND_GAMES", "arknights,endfield").split(",")
            if not games or any(g not in ("arknights", "endfield") for g in games):
                raise SklandError("SKLAND_GAMES 只支持 arknights,endfield")
            actions = [a for g, a in (("arknights", ACTION_ATTENDANCE), ("endfield", ACTION_ENDFIELD)) if g in games]
        elif _env("SKLAND_GAMES"):
            games = _env("SKLAND_GAMES").split(",")
            if any(g not in ("arknights", "endfield") for g in games):
                raise SklandError("SKLAND_GAMES 只支持 arknights,endfield")
            actions = [a for a in actions if not (a == ACTION_ATTENDANCE and "arknights" not in games or a == ACTION_ENDFIELD and "endfield" not in games)]
        if _env("SKYLAND_MODE", "auto") not in ("auto", "qinglong", "hermes"):
            raise SklandError("SKYLAND_MODE 只支持 auto、qinglong、hermes")
        flag("SKLAND_REFRESH")
        flag("SKYLAND_READ_FILE")
        unknown = [a for a in actions if a not in ALL_ACTIONS + ("send-code",)]
        if unknown or not actions:
            raise SklandError(
                "SKLAND_ACTIONS 只能是 {} 的组合，当前为 {!r}".format(
                    "/".join(ALL_ACTIONS), "无效动作"
                )
            )

        zone_ids = _split_entries(args.zones) if args.zones else _split_entries(_env("SKLAND_ZONE_IDS"))

        did = _env("SKLAND_DID")
        accounts = compatible_accounts()
        return cls(
            accounts=accounts,
            did=did,
            zone_ids=set(zone_ids),
            actions=set(actions),
            view_count=_env_int("SKLAND_VIEW_COUNT", 5),
            like_count=_env_int("SKLAND_LIKE_COUNT", 10),
            share_count=_env_int("SKLAND_SHARE_COUNT", 1),
            notify_url=_env("SKLAND_NOTIFY_URL"),
        )


# ------------------------------------------------------------- 接口客户端 --

class SklandClient:
    """森空岛接口客户端：负责凭据换取、签名与请求重试。"""

    def __init__(
        self,
        account: Account,
        timeout: float = DEFAULT_TIMEOUT,
        retries: int = REQUEST_RETRIES,
    ) -> None:
        self.account = account
        self.timeout = timeout
        self.retries = retries
        self.session = HttpClient()
        self.stopped = False
        self.zonai, self.passport, self.app_code, self.game_site = END_FAMILY[account.region]

    # -- 鉴权 ------------------------------------------------------------

    def authenticate(self) -> None:
        """换取可用的 cred 与签名 token。重复调用是安全的。"""
        self.require_official_device()
        source = self.account.entry or self._login_by_password()
        entry = self._unwrap(source)
        direct = None if self.account.passport_only else self._direct_credential(entry)
        if direct is None:
            direct = self._exchange_credential(entry)
        self.account.cred, self.account.token, self.account.user_id = direct
        SECRETS.extend(v for v in (self.account.cred, self.account.token, self.account.did) if v)

    def require_official_device(self) -> None:
        if not re.fullmatch(r"[!-~]{1,512}", self.account.did):
            raise SklandError("缺本人官方会话设备标识，请在对应官方站点正常登录并核对配置")

    def _login_by_password(self) -> str:
        """用手机号与密码换取鹰角通行证 token。"""
        use_code = bool(self.account.code and not self.account.password)
        payload = {"phone": self.account.phone, "code" if use_code else "password": self.account.code if use_code else self.account.password}
        data = self._send(
            "POST",
            self.passport + ("/user/auth/v2/token_by_phone_code" if use_code else "/user/auth/v1/token_by_phone_password"),
            headers={"user-agent": APP_USER_AGENT, "content-type": "application/json", "dId": self.account.did},
            body=compact_json(payload),
            action="登录鹰角通行证",
        )
        if type(data.get("status")) is not int or data.get("status") != 0:
            raise SklandError("登录鹰角通行证失败：{}".format("业务状态不为零"))
        token = (data.get("data") or {}).get("token")
        if not isinstance(token, str) or not token:
            raise SklandError("登录鹰角通行证失败：响应中缺少 token")
        return str(token)

    @staticmethod
    def _unwrap(entry: str) -> str:
        """兼容直接粘贴 web-api 接口响应的情况，取出其中的 token 文本。"""
        try:
            parsed = json.loads(entry)
        except ValueError:
            return entry
        if isinstance(parsed, dict):
            data = parsed.get("data")
            if isinstance(data, dict) and data.get("content"):
                return str(data["content"]).strip()
        return entry

    @staticmethod
    def _direct_credential(entry: str) -> Optional[Tuple[str, str, Optional[str]]]:
        """识别 cred/token 直接提供凭据的两种写法。"""
        try:
            parsed = json.loads(entry)
        except ValueError:
            parsed = None
        if isinstance(parsed, dict) and parsed.get("cred") and parsed.get("token"):
            return str(parsed["cred"]), str(parsed["token"]), None

        parts = entry.split(":", 1)
        if len(parts) == 2 and all(part.strip() for part in parts):
            return parts[0].strip(), parts[1].strip(), None
        return None

    def _exchange_credential(self, hypergryph_token: str) -> Tuple[str, str, Optional[str]]:
        did = self.account.did
        code = self._grant_code(hypergryph_token, did)
        return self._generate_cred(code, did)

    def _grant_code(self, hypergryph_token: str, did: str) -> str:
        """用鹰角通行证 token 换取森空岛授权码。"""
        payload = {"appCode": self.app_code, "token": hypergryph_token, "type": 0}
        data = self._send(
            "POST",
            "{}/user/oauth2/v2/grant".format(self.passport),
            headers={
                "user-agent": APP_USER_AGENT,
                "dId": did,
                "content-type": "application/json",
            },
            body=compact_json(payload),
            action="登录鹰角通行证",
        )
        if type(data.get("status")) is not int or data.get("status") != 0:
            raise SklandError("登录鹰角通行证失败：{}".format("业务状态不为零"))
        code = (data.get("data") or {}).get("code")
        if not isinstance(code, str) or not code:
            raise SklandError("登录鹰角通行证失败：响应中缺少授权码")
        return str(code)

    def _generate_cred(self, code: str, did: str) -> Tuple[str, str, Optional[str]]:
        """用授权码换取森空岛 cred 与签名 token。"""
        body = compact_json({"code": code, "kind": 1})
        data = self._send(
            "POST",
            "{}/web/v1/user/auth/generate_cred_by_code".format(self.zonai),
            headers={
                "content-type": "application/json",
                "user-agent": WEB_USER_AGENT,
                "referer": self.game_site + "/",
                "origin": self.game_site,
                "dId": did,
                "platform": PLATFORM,
                "timestamp": str(int(time.time())),
                "vName": VERSION_NAME,
            },
            body=body,
            action="换取森空岛凭据",
        )
        if type(data.get("code")) is not int or data.get("code") != 0:
            raise SklandApiError(
                "换取森空岛凭据失败：{}".format("业务状态不为零"),
                code=data.get("code"),
            )
        result = data.get("data") or {}
        cred, token = result.get("cred"), result.get("token")
        if not all(isinstance(v, str) and v for v in (cred, token)):
            raise SklandError("换取森空岛凭据失败：响应中缺少 cred 或 token")
        user_id = result.get("userId")
        return str(cred), str(token), (str(user_id) if user_id else None)

    # -- 请求 ------------------------------------------------------------

    def _send(
        self,
        method: str,
        url: str,
        *,
        headers: Dict[str, str],
        body: Optional[str] = None,
        params: Optional[str] = None,
        action: str,
    ) -> Dict[str, Any]:
        """发送请求并返回解析后的 JSON，网络异常与 5xx 会自动重试。"""
        if self.stopped:
            raise ServiceStop("服务已要求验证或限制访问，停止后续请求")
        last_error = "{}失败".format(action)
        for attempt in range((self.retries if method == "GET" else 0) + 1):
            try:
                response = self.session.request(
                    method, url, params=params, data=body, headers=headers, timeout=self.timeout,
                    allow_redirects=False
                )
            except HttpFailure as exc:
                last_error = "{}网络异常（未输出响应或凭据）".format(action)
            else:
                if 300 <= response.status_code < 400:
                    self.stop_for_verification("官方接口返回跳转，请在对应官方站点核对会话")
                if response.status_code in RESTRICTED_CODES:
                    self.stop_for_verification()
                try:
                    payload = response.json()
                except ValueError:
                    incoming = response.body[:4096].decode("utf-8", "replace").lstrip()
                    if incoming.startswith("<") and RESTRICTED_NOTICE.search(incoming):
                        self.stop_for_verification()
                    last_error = "{}失败：HTTP {} 响应不是有效 JSON".format(
                        action, response.status_code
                    )
                else:
                    if not isinstance(payload, dict):
                        raise SklandError("{}失败：响应结构无效".format(action))
                    if any(str(payload.get(key)) in {str(code) for code in RESTRICTED_CODES}
                           for key in ("code", "status", "errorCode")) or any(
                        isinstance(payload.get(key), str) and RESTRICTED_NOTICE.search(payload[key][:1024])
                        for key in ("message", "msg", "errorMessage")
                    ):
                        self.stop_for_verification()
                    if response.status_code >= 500:
                        last_error = "{}失败：HTTP {}".format(action, response.status_code)
                    elif not 200 <= response.status_code < 300:
                        raise SklandError(
                            "{}失败：HTTP {} {}".format(
                                action, response.status_code, "业务状态不为零"
                            )
                        )
                    else:
                        remember_response_secrets(payload)
                        stamp("{}：HTTP {}，已解析响应".format(action, response.status_code))
                        return payload

            if method == "GET" and attempt < self.retries:
                time.sleep(1.5 * (attempt + 1))
        raise SklandError(last_error)

    def stop_for_verification(self, message="服务要求验证或限制访问，请在对应官方站点处理") -> None:
        self.stopped = True
        raise ServiceStop(message)

    def request(
        self,
        method: str,
        path: str,
        *,
        query: Optional[Dict[str, Any]] = None,
        json_body: Optional[Dict[str, Any]] = None,
        action: str = "请求接口",
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        """发起带签名的接口请求，返回响应中的 data 字段。"""
        body = compact_json(json_body) if json_body is not None else None
        headers = Signer.build_headers(
            path,
            cred=self.account.cred,
            token=self.account.token,
            did=self.account.did,
            query=query,
            body=body,
            now=int(time.time()),
        )
        if extra_headers:
            # 仅允许游戏角色路由头；签名、凭据和签名公共头不能被覆盖。
            allowed = {"content-type", "sk-game-role", "referer", "origin", "sk-language"}
            if any(key.lower() not in allowed for key in extra_headers):
                raise SklandError("游戏请求包含不允许覆盖的请求头")
            headers.update(extra_headers)
        if body is not None:
            headers["content-type"] = "application/json"

        payload = self._send(
            method,
            self.zonai + path,
            headers=headers,
            body=body,
            params=urlencode(query or {}) or None,
            action=action,
        )
        if type(payload.get("code")) is not int or payload.get("code") != 0:
            raise SklandApiError(
                "{}失败：{}".format(action, "业务状态不为零"),
                code=payload.get("code"),
            )
        result = payload.get("data")
        if result is not None and not isinstance(result, dict):
            raise SklandError("{}失败：data 结构无效".format(action))
        stamp("{}：业务码 0，已确认成功".format(action))
        return result or {}

    def get(self, path: str, **kwargs: Any) -> Any:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> Any:
        return self.request("POST", path, **kwargs)


# --------------------------------------------------------------- 每日任务 --

@dataclass
class Zone:
    """一个版区，对应森空岛里的一款游戏板块。"""

    game_id: int
    name: str
    cate_id: Optional[int] = None


@dataclass
class ZoneReport:
    """单个版区的执行结果。"""

    zone: Zone
    checked: Optional[bool] = None
    already_checked: bool = False
    viewed: int = 0
    liked: int = 0
    note: Optional[str] = None
    failed: bool = False


@dataclass
class AccountReport:
    """单个账号的执行结果。"""

    account: Account
    error: Optional[str] = None
    zones: List[ZoneReport] = field(default_factory=list)
    attendance: List[Dict[str, Any]] = field(default_factory=list)

    manual_share: bool = False

    @property
    def ok(self) -> bool:
        return (self.error is None and not self.manual_share and not any(zone.failed for zone in self.zones)
                and all(item["ok"] for item in self.attendance))


def endfield_roles(binding):
    if not isinstance(binding, dict):
        return []
    if isinstance(binding.get("roles"), list) and binding["roles"]:
        return binding["roles"]
    if isinstance(binding.get("defaultRole"), dict):
        return [binding["defaultRole"]]
    if binding.get("roleId") and binding.get("serverId"):
        return [binding]
    return []


def endfield_rewards(data):
    if not isinstance(data, dict):
        return []
    awards, resources = data.get("awardIds"), data.get("resourceInfoMap")
    if not isinstance(awards, list) or not isinstance(resources, dict):
        return []
    values = []
    for award in awards:
        if not isinstance(award, dict) or "id" not in award:
            continue
        item = resources.get(str(award["id"]))
        if not isinstance(item, dict):
            continue
        name, count = item.get("name"), item.get("count")
        if isinstance(name, str) and name.strip() and re.fullmatch(r"[0-9]+", str(count)):
            values.append("{}×{}".format(name.strip()[:80], count))
    return values


@contextmanager
def endfield_request_lock():
    # 两个原调度通过同一个发布脚本执行，无需把角色信息写入本地。
    try:
        handle = open(__file__, "rb")
    except OSError as error:
        raise SklandError("无法取得终末地签到进程锁，停止本次请求") from error
    with handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise SklandError("另一次终末地签到正在核对，停止并发提交") from error
        yield


class DailyTasks:
    """按配置执行森空岛每日任务。"""

    def __init__(self, client: SklandClient, config: Config, dry_run: bool = False,
                 endfield_attempts=None) -> None:
        self.client = client
        self.config = config
        self.dry_run = dry_run
        self.endfield_attempts = {} if endfield_attempts is None else endfield_attempts

    # -- 版区与检票状态 --------------------------------------------------

    def zones(self) -> List[Zone]:
        """获取账号可见的全部版区，并挑出用于社区任务的帖子版块。"""
        data = self.client.get("/api/v1/game", action="获取版区列表")
        zones: List[Zone] = []
        for item in data.get("list") or []:
            game = item.get("game") or {}
            game_id = game.get("gameId")
            if game_id is None:
                continue
            zones.append(
                Zone(
                    game_id=int(game_id),
                    name=str(game.get("name") or game_id),
                    cate_id=self._pick_post_cate(item.get("cates") or []),
                )
            )
        return zones

    @staticmethod
    def _pick_post_cate(cates: Sequence[Dict[str, Any]]) -> Optional[int]:
        """帖子流需要一个分类 id，优先取综合讨论区。"""
        for cate in cates:
            if cate.get("kind") == POST_CATE_KIND and cate.get("id") is not None:
                return int(cate["id"])
        for cate in cates:
            if cate.get("id") is not None:
                return int(cate["id"])
        return None

    def checked_zones(self) -> Dict[int, bool]:
        """查询各版区今天的检票状态。"""
        data = self.client.get("/api/v1/score/ischeckin", action="查询检票状态")
        result: Dict[int, bool] = {}
        for item in data.get("list") or []:
            game_id = item.get("gameId")
            if game_id is not None:
                result[int(game_id)] = item.get("checked") is True or item.get("checked") == 1
        return result

    # -- 执行 ------------------------------------------------------------

    def run(self) -> AccountReport:
        report = AccountReport(account=self.client.account)
        selected = set(self.config.actions)
        if ACTION_SHARE in selected and self.config.share_count:
            report.manual_share = True
            stamp("⏭️ 社区分享需要在官方客户端实际完成")
        if not self.config.endfield_mode and compatibility_action() == "sign":
            try:
                games = self._binding_data().get("list")
                if not isinstance(games, list):
                    raise SklandError("绑定游戏列表结构异常")
                available = set()
                for game in games:
                    if not isinstance(game, dict):
                        report.attendance.append({"ok": False, "message": "绑定游戏结构异常"})
                        continue
                    if game.get("appCode") in ("arknights", "endfield"):
                        if not isinstance(game.get("bindingList"), list):
                            report.attendance.append({"ok": False, "message": "绑定列表结构异常"})
                        elif game["bindingList"]:
                            available.add(ACTION_ATTENDANCE if game["appCode"] == "arknights" else ACTION_ENDFIELD)
                selected = {a for a in selected if a not in (ACTION_ATTENDANCE, ACTION_ENDFIELD) or a in available}
                if not selected.intersection((ACTION_ATTENDANCE, ACTION_ENDFIELD)):
                    report.attendance.append({"ok": False, "message": "没有所选游戏的可签到角色"})
            except Exception:
                report.attendance.append({"ok": False, "message": "绑定游戏列表结构异常"})
                return report
        if ACTION_ATTENDANCE in selected:
            try:
                with stage("获取绑定角色及明日方舟签到"):
                    self._attendance(report)
            except Exception:
                report.attendance.append({"ok": False, "message": "绑定角色接口或签到结构异常"})
            if self.client.stopped:
                return report
        if ACTION_ENDFIELD in selected:
            try:
                with stage("获取绑定角色及终末地签到"):
                    self._endfield(report)
            except Exception:
                stamp("❌ 终末地绑定角色接口或签到结构异常")
                report.attendance.append({"ok": False, "message": "终末地绑定角色接口或签到结构异常"})
            if self.client.stopped:
                return report
        if not any(self._wants(a) for a in (ACTION_CHECKIN, ACTION_VIEW, ACTION_LIKE)):
            return report

        try:
            with stage("获取版区列表"):
                zones = self.zones()
        except SklandError as exc:
            report.error = str(exc)
            return report

        if self.config.zone_ids:
            zones = [zone for zone in zones if str(zone.game_id) in self.config.zone_ids]
        if not zones:
            report.error = "没有匹配到任何版区，请检查 SKLAND_ZONE_IDS 配置"
            return report

        try:
            with stage("查询检票状态"):
                checked = self.checked_zones() if self._wants(ACTION_CHECKIN) else {}
        except SklandError as exc:
            report.error = str(exc)
            return report

        for zone in zones:
            report.zones.append(self._run_zone(zone, checked))
            if self.client.stopped:
                break
        return report

    def _binding_data(self):
        if not hasattr(self, "_bindings_cache"):
            self._bindings_cache = self.client.get(BINDING_ROUTE, action="获取游戏绑定角色")
        return self._bindings_cache

    def _attendance(self, report: AccountReport) -> None:
        """原始游戏签到：逐角色独立执行，业务码与奖励结构均须有效。"""
        data = self._binding_data()
        games = data.get("list")
        if not isinstance(games, list):
            raise SklandError("绑定角色列表结构无效")
        characters = []
        for game in games:
            if not isinstance(game, dict):
                raise SklandError("绑定游戏结构无效")
            if game.get("appCode") == "arknights":
                bindings = game.get("bindingList")
                if not isinstance(bindings, list):
                    raise SklandError("明日方舟角色列表结构无效")
                parent_game_id = game.get("gameId")
                for binding in bindings:
                    if not isinstance(binding, dict):
                        report.attendance.append({"ok": False, "message": "绑定角色结构无效"})
                        continue
                    item = dict(binding)
                    if item.get("gameId") in (None, "") and parent_game_id not in (None, ""):
                        item["gameId"] = parent_game_id
                    characters.append(item)
        if not characters:
            report.attendance.append({"ok": False, "message": "未绑定明日方舟角色，未执行游戏签到"})
            return
        for index, character in enumerate(characters, 1):
            try:
                with stage("明日方舟角色 {} 签到".format(index)):
                    if not isinstance(character, dict) or not character.get("uid"):
                        raise SklandError("绑定角色缺少公开 UID")
                    game_id = character.get("gameId")
                    if game_id in (None, ""):
                        raise SklandError("绑定角色缺少 gameId")
                    channel = character.get("channelName")
                    stamp("官方角色 {}：绑定状态已核验".format(index))
                    result = self.client.post(
                        "/api/v1/game/attendance",
                        json_body={"gameId": game_id, "uid": character["uid"]},
                        action="明日方舟角色签到")
                    awards = result.get("awards")
                    if not isinstance(awards, list) or (not awards and self.client.account.device_protocol == "current"):
                        raise SklandError("签到响应缺少有效奖励列表，无法核验奖励")
                    rewards = []
                    for award in awards:
                        if not isinstance(award, dict) or not isinstance(award.get("resource"), dict):
                            raise SklandError("签到奖励结构无效")
                        name = award["resource"].get("name")
                        count = award.get("count") or 1
                        if not isinstance(name, str) or not name or not isinstance(count, (int, str)):
                            raise SklandError("签到奖励名称或数量无效")
                        rewards.append("{}×{}".format(name, count))
                    channel_suffix = "（{}）".format(channel) if channel not in (None, "") else ""
                    stamp("✅ 明日方舟签到成功{}，奖励：".format(channel_suffix) + "，".join(rewards))
                    report.attendance.append({
                        "ok": True,
                        "message": "明日方舟签到成功{}".format(channel_suffix),
                    })
            except Exception:
                # 不显示服务端错误文案、请求值或异常详情；继续处理其余角色。
                channel = character.get("channelName") if isinstance(character, dict) else None
                channel_suffix = "（{}）".format(channel) if channel not in (None, "") else ""
                stamp("❌ 角色 {}{} 签到失败，未确认业务成功或奖励结构".format(index, channel_suffix))
                report.attendance.append({"ok": False, "message": "明日方舟签到未通过核验{}".format(channel_suffix)})
                if self.client.stopped:
                    return

    def _endfield(self, report: AccountReport) -> None:
        games = self._binding_data().get("list")
        if not isinstance(games, list):
            raise SklandError("绑定角色列表结构无效")
        attempted = 0
        for game in games:
            if not isinstance(game, dict):
                report.attendance.append({"ok": False, "message": "绑定游戏结构无效"})
                continue
            if game.get("appCode") != "endfield":
                continue
            bindings = game.get("bindingList")
            if not isinstance(bindings, list):
                report.attendance.append({"ok": False, "message": "终末地绑定列表结构无效"})
                continue
            for binding in bindings:
                roles = endfield_roles(binding)
                if not roles:
                    report.attendance.append({"ok": False, "message": "终末地绑定记录缺少角色列表"})
                    continue
                for role in roles:
                    attempted += 1
                    try:
                        with stage("{}终末地角色 {} 签到".format(self.client.account.label, attempted)):
                            result, message = self._sign_endfield_role(role)
                        stamp(("☑️ " if result == "alreadyComplete" else "✅ ") + message)
                        report.attendance.append({"ok": True, "result": result, "message": message})
                    except SklandError as error:
                        stamp("❌ 终末地角色 {}：{}".format(attempted, error))
                        report.attendance.append({"ok": False, "message": "终末地角色签到未确认"})
                        if self.client.stopped:
                            return
        if not attempted:
            stamp("❌ 未找到可签到的终末地角色")
            report.attendance.append({"ok": False, "message": "未绑定可用终末地角色，未执行签到"})

    def _sign_endfield_role(self, role):
        role_id, server_id = (role.get("roleId"), role.get("serverId")) if isinstance(role, dict) else (None, None)
        if not all(re.fullmatch(r"[0-9]+", str(value)) for value in (role_id, server_id)):
            raise SklandError("绑定结果缺少有效角色或服务器编号")
        key = (self.client.account.region, str(role_id), str(server_id))
        previous = self.endfield_attempts.get(key)
        if previous == "checked":
            return "alreadyComplete", "本次运行已核对相同角色"
        if previous == "uncertain":
            raise SklandError("本次运行已有未确认的签到请求，停止重复提交")
        headers = {"content-type": "application/json", "sk-game-role": "3_{}_{}".format(role_id, server_id),
                   "referer": self.client.game_site + "/", "origin": self.client.game_site, "sk-language": "zh-CN"}
        with endfield_request_lock():
            if self._endfield_checked(headers):
                self.endfield_attempts[key] = "checked"
                return "alreadyComplete", "当日状态已签到"
            self.endfield_attempts[key] = "uncertain"
            try:
                reply = self.client.post(END_ROUTE, extra_headers=headers, action="提交终末地角色签到")
            except ServiceStop:
                raise
            except SklandError:
                if self._endfield_checked(headers):
                    self.endfield_attempts[key] = "checked"
                    return "alreadyComplete", "已核对当日签到状态，提交回执未确认"
                raise SklandError("签到回执未确认且状态未更新，停止重复提交") from None
            if not self._endfield_checked(headers):
                raise SklandError("签到后未核对到当日状态更新，停止重复提交")
            self.endfield_attempts[key] = "checked"
            rewards = endfield_rewards(reply)
            return "success", "终末地签到已回读确认" + ("；奖励：" + "，".join(rewards) if rewards else "")

    def _endfield_checked(self, headers):
        state = self.client.get(END_ROUTE, extra_headers=headers, action="核对终末地当日签到")
        checked = state.get("hasToday") if isinstance(state, dict) else None
        if not isinstance(checked, bool):
            raise SklandError("当日签到状态缺少明确回执，请在官方站点核对")
        return checked


    def _run_zone(self, zone: Zone, checked: Dict[int, bool]) -> ZoneReport:
        report = ZoneReport(zone=zone, checked=checked.get(zone.game_id, False))
        report.already_checked = bool(report.checked)

        if self._wants(ACTION_CHECKIN):
            try:
                with stage("版区检票"):
                    self._checkin(zone, report)
            except SklandError as exc:
                report.failed = True
                report.note = str(exc)
                return report

        if not (self._wants(ACTION_VIEW) or self._wants(ACTION_LIKE)):
            return report

        if zone.cate_id is None:
            report.note = "该版区没有可用的帖子版块，无法完成已选择的社区任务"
            report.failed = True
            return report

        if not self.dry_run:
            self._browse(zone, report)
            if not self._browse_done(report):
                report.failed = True
                report.note = report.note or "可用帖子不足，未完成配置数量"
        return report

    def _checkin(self, zone: Zone, report: ZoneReport) -> None:
        """完成版区检票，今天已检票的版区直接跳过。"""
        if report.already_checked or self.dry_run:
            return
        try:
            self.client.post(
                "/api/v1/score/checkin",
                json_body={"gameId": str(zone.game_id)},
                action="版区检票",
            )
        except SklandApiError as exc:
            # 不依赖可能含敏感信息的服务端文案，重新查询官方状态。
            if self.checked_zones().get(zone.game_id) is not True:
                raise
            report.already_checked = True
            return
        report.checked = True

    def _browse(self, zone: Zone, report: ZoneReport) -> None:
        """按配置数量浏览、点赞、分享版区帖子，必要时翻页。"""
        page_token = ""
        for _ in range(POST_MAX_PAGES):
            if self._browse_done(report):
                return
            try:
                data = self.client.get(
                    "/api/v1/home/index",
                    query={
                        "gameId": str(zone.game_id),
                        "cateId": str(zone.cate_id),
                        "sortType": POST_SORT_TYPE,
                        "pageToken": page_token,
                        "pageSize": POST_PAGE_SIZE,
                    },
                    action="获取版区帖子",
                )
            except SklandError as exc:
                report.note = report.note or str(exc)
                report.failed = True
                return

            posts = data.get("list") or []
            if not posts:
                return

            for post in posts:
                if self._browse_done(report):
                    return
                self._handle_post(zone, post, report)
                if self.client.stopped:
                    return

            page_token = str(data.get("pageToken") or "")
            if not data.get("hasMore") or not page_token:
                return

    def _handle_post(self, zone: Zone, post: Dict[str, Any], report: ZoneReport) -> None:
        item = post.get("item") or {}
        post_id = item.get("id")
        if not post_id:
            return

        if self._wants(ACTION_VIEW) and report.viewed < self.config.view_count:
            if self._attempt(
                report,
                lambda: self.client.get(
                    "/api/v1/item/list", query={"ids": str(post_id)}, action="浏览帖子"
                ),
                "浏览",
            ):
                report.viewed += 1
            self._pause()

        liked = bool((post.get("itemRel") or {}).get("like"))
        if self._wants(ACTION_LIKE) and report.liked < self.config.like_count and not liked:
            if str(post_id).isdigit():
                if self._attempt(
                    report,
                    lambda: self.client.post(
                        "/api/v1/action/trigger",
                        json_body={"objectId": int(post_id), "action": ACTION_CODE_LIKE},
                        action="点赞帖子",
                    ),
                    "点赞",
                ):
                    report.liked += 1
                self._pause()

    @staticmethod
    def _attempt(report: ZoneReport, call: Any, action: str) -> bool:
        try:
            with stage(action):
                call()
            return True
        except SklandError as exc:
            report.failed = True
            report.note = report.note or "{}失败：{}".format(action, exc)
            return False

    def _browse_done(self, report: ZoneReport) -> bool:
        return (
            (not self._wants(ACTION_VIEW) or report.viewed >= self.config.view_count)
            and (not self._wants(ACTION_LIKE) or report.liked >= self.config.like_count)
        )

    def _wants(self, action: str) -> bool:
        return action in self.config.actions

    @staticmethod
    def _pause() -> None:
        time.sleep(REQUEST_INTERVAL)


# --------------------------------------------------------------- 结果输出 --

SEPARATOR = "-" * 52


def format_report(reports: Sequence[AccountReport], config: Config, dry_run: bool = False) -> Tuple[str, bool]:
    """把执行结果整理成可读文本，同时返回是否全部成功。"""
    lines = ["森空岛每日任务{}".format("（预演）" if dry_run else ""), SEPARATOR]
    succeeded = 0

    for index, report in enumerate(reports, start=1):
        lines.append("账号 {}/{}  {}".format(index, len(reports), report.account.label))
        for item in report.attendance:
            lines.append("  " + item["message"])
        if report.error:
            lines.append("  [!] {}".format(report.error))
        for zone in report.zones:
            lines.append("  {}".format(_format_zone(zone, config, dry_run)))
        if report.ok:
            succeeded += 1

    lines.append(SEPARATOR)
    lines.append(
        "汇总：{} 个账号，成功 {}，失败 {}".format(len(reports), succeeded, len(reports) - succeeded)
    )
    return "\n".join(lines), succeeded == len(reports) and bool(reports)


def _format_zone(zone_report: ZoneReport, config: Config, dry_run: bool) -> str:
    zone = zone_report.zone
    segments: List[str] = []

    if ACTION_CHECKIN in config.actions:
        if dry_run:
            segments.append("检票 {}".format("今日已检票" if zone_report.already_checked else "待检票"))
        elif zone_report.failed:
            segments.append("检票 失败")
        elif zone_report.already_checked:
            segments.append("检票 今日已检票")
        elif zone_report.checked:
            segments.append("检票 完成")
        else:
            segments.append("检票 未执行")

    if ACTION_VIEW in config.actions:
        segments.append("浏览 {}/{}".format(zone_report.viewed, config.view_count))
    if ACTION_LIKE in config.actions:
        segments.append("点赞 {}/{}".format(zone_report.liked, config.like_count))
    if ACTION_SHARE in config.actions and config.share_count:
        segments.append("分享待在官方客户端办理")

    line = "{}（gameId={}）  {}".format(zone.name, zone.game_id, " | ".join(segments))
    if zone_report.note:
        line += "  [!] {}".format(zone_report.note)
    return line


# ----------------------------------------------------------------- 入口 --

def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="skland_daily.py",
        description="森空岛每日任务：版区检票、浏览、点赞、分享",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="完全断网校验配置并模拟任务，不登录或发送请求",
    )
    parser.add_argument("--actions", help="覆盖 SKLAND_ACTIONS，例如 checkin,view")
    parser.add_argument("--zones", help="覆盖 SKLAND_ZONE_IDS，例如 1,2")
    parser.add_argument("--endfield", action="store_true", help="沿用 08:35 的独立终末地签到调度")
    parser.add_argument("--version", action="version", version="%(prog)s {}".format(__version__))
    return parser.parse_args(argv)


STAGE_NUMBER = 0


def stamp(message: str) -> None:
    _ql_log_print("[{}] {}".format(time.strftime("%H:%M:%S"), safe_text(message)), file=log_stream(), flush=True)


@contextmanager
def stage(name: str):
    global STAGE_NUMBER
    STAGE_NUMBER += 1
    number = STAGE_NUMBER
    started = time.monotonic()
    stamp("阶段 {}：{}".format(number, name))
    try:
        yield
    except Exception:
        stamp("❌ 阶段 {} 失败，耗时 {:.2f} 秒".format(number, time.monotonic() - started))
        raise
    else:
        stamp("✅ 阶段 {} 完成，耗时 {:.2f} 秒".format(number, time.monotonic() - started))


def parse_current_account(entry: str) -> Account:
    if entry.startswith("{"):
        try:
            value = json.loads(entry)
        except ValueError:
            raise SklandError("账号 JSON 无效，请每个账号使用一个完整非空行")
        if not isinstance(value, dict):
            raise SklandError("账号 JSON 必须是对象")
        if "phone" in value or "password" in value:
            if not all(isinstance(value.get(k), str) and value[k].strip() for k in ("phone", "password")):
                raise SklandError("账号手机号和密码必须为非空字符串且成对配置")
            return Account(phone=value["phone"], password=value["password"])
        if not ((isinstance(value.get("cred"), str) and value["cred"] and
                 isinstance(value.get("token"), str) and value["token"]) or
                (isinstance(value.get("data"), dict) and
                 isinstance(value["data"].get("content"), str) and value["data"]["content"])):
            raise SklandError("账号 JSON 缺少 cred/token 或 data.content")
    elif ":" in entry:
        # 只在第一个字段分隔符拆分，后续签名凭据原样保留。
        if not all(part.strip() for part in entry.split(":", 1)):
            raise SklandError("cred:token 两部分必须非空")
    elif any(c in entry for c in ";,&@\t "):
        raise SklandError("账号必须每行一个，不接受分号或逗号分隔")
    return Account(entry=entry)


@contextmanager
def notification_timeout():
    if not hasattr(signal, "SIGALRM"):
        yield
        return
    def expired(signum, frame):
        raise TimeoutError("通知超时")
    old_handler = signal.signal(signal.SIGALRM, expired)
    old_timer = signal.setitimer(signal.ITIMER_REAL, 15)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, *old_timer)
        signal.signal(signal.SIGALRM, old_handler)


def qinglong_notify(content: str, dry_run: bool, url: str = "") -> str:
    if _env("QINGLONG_NOTIFY", "1").lower() in ("0", "false", "no", "off"):
        return "已关闭"
    if dry_run:
        stamp("⏭️ 预演通知摘要已生成，断网模式不调用通知渠道")
        return "预演仅本地摘要"
    delivered = False
    title = safe_text(_env("NOTIFY_TITLE", "森空岛每日任务"))
    if hermes_mode() and not (_env("SKYLAND_SILENT_OK").lower() == "on" and "状态：success；" in content):
        _ql_log_print(title + "\n" + safe_text(content), flush=True)
    for path in notification_files():
        try:
            with notification_timeout(), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                spec = importlib.util.spec_from_file_location("qinglong_notification", path)
                module = importlib.util.module_from_spec(spec)
                old_path = sys.path[:]
                try:
                    sys.path.insert(0, str(path.parent))
                    spec.loader.exec_module(module)
                    module.send(title, safe_text(content))
                finally:
                    sys.path[:] = old_path
            delivered = True
            break
        except Exception:
            stamp("⚠️ 青龙通知失败，继续其他发现位置并保留业务退出码")
    if url:
        try:
            from urllib.parse import urlsplit
            parsed = urlsplit(url)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError
            response = HttpClient.post(url, json={"title": title, "content": safe_text(content)},
                                     timeout=10, allow_redirects=False)
            if not 200 <= response.status_code < 300:
                raise ValueError
            delivered = True
        except Exception:
            stamp("⚠️ 自定义通知失败，保留业务退出码")
    return "已发送" if delivered else "不可用或失败"


def account_stats(report: AccountReport, config: Config) -> Dict[str, int]:
    stats = {"total": 0, "success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0}
    for item in report.attendance:
        stats["total"] += 1
        stats[item.get("result", "success") if item["ok"] else "failed"] += 1
    if report.error:
        stats["total"] += 1
        stats["failed"] += 1
        return stats
    if report.manual_share:
        pending = config.share_count * max(1, len(report.zones))
        stats["total"] += pending
        stats["skipped"] += pending
    for zone in report.zones:
        if ACTION_CHECKIN in config.actions:
            stats["total"] += 1
            key = "alreadyComplete" if zone.already_checked else "success" if zone.checked else "failed"
            stats[key] += 1
        for action, done, count in ((ACTION_VIEW, zone.viewed, config.view_count),
                                    (ACTION_LIKE, zone.liked, config.like_count)):
            if action in config.actions:
                stats["total"] += count
                stats["success"] += done
                stats["failed"] += max(0, count - done)
    return stats


def main(argv: Optional[Sequence[str]] = None) -> int:
    global OFFLINE_OVERRIDE
    OFFLINE_OVERRIDE = False
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    started = time.monotonic()
    dry_run = offline_mode()
    stamp("========== 森空岛每日任务 ==========")
    stamp("🕒 开始时间：" + time.strftime("%Y-%m-%d %H:%M:%S"))
    config = None
    account_results = []
    notify_details = []
    code = 1
    status = "configuration-error"
    count = succeeded = 0
    skipped_accounts = 0
    stopped_regions = set()
    endfield_attempts = {}
    try:
        args = parse_args(argv)
        dry_run = dry_run or args.dry_run or (args.endfield and flag("ENDFIELD_DRY_RUN"))
        OFFLINE_OVERRIDE = dry_run
        stamp("运行模式：{} · {}".format("断网预演" if dry_run else "正式执行",
                                  "终末地独立调度" if args.endfield else "森空岛原调度"))
        with stage("校验配置"):
            config = Config.from_env(args)
            if not config.accounts:
                raise SklandError("未配置此调度的账号，请检查规范变量和兼容项")
        count = len(config.accounts)
        stamp("账号数量：{}".format(count))
        for index, account in enumerate(config.accounts, 1):
            account_start = time.monotonic()
            stamp("账号 {}/{} 开始".format(index, count))
            if account.configuration_error:
                stamp("❌ " + account.configuration_error)
                stats = {"total": 1, "success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 1}
                ok = False
                if config.endfield_mode:
                    notify_details.append("账号 {}：{}".format(index, account.configuration_error))
            elif dry_run:
                with stage("账号配置预演"):
                    stamp("DRY_RUN_OK：已校验账号格式；动作 {}；不访问任何网络".format(
                        ",".join(a for a in ALL_ACTIONS if a in config.actions)))
                    if not account.did:
                        stamp("正式运行前需补充本人官方会话设备标识")
                stats = {"total": len(config.actions), "success": 0, "alreadyComplete": 0,
                         "skipped": len(config.actions), "failed": 0}
                ok = True
            elif account.region in stopped_regions:
                stamp("⏭️ 同一区服已要求验证或限制访问，跳过后续账号")
                stats = {"total": 1, "success": 0, "alreadyComplete": 0, "skipped": 1, "failed": 0}
                skipped_accounts += 1
                ok = False
                if config.endfield_mode:
                    notify_details.append("账号 {}：服务要求验证，已跳过".format(index))
            else:
                client = SklandClient(account, timeout=config.timeout)
                try:
                    with stage("账号登录"):
                        if "send-code" in config.actions:
                            send_phone_code(client)
                        else:
                            client.authenticate()
                            if not config.endfield_mode and flag("SKLAND_REFRESH"):
                                refresh_token(client)
                        stamp("账号 {}：{}".format(index, account.label))
                    report = (AccountReport(account=account, attendance=[{"ok": True, "message": "验证码发送成功"}])
                              if "send-code" in config.actions else
                              DailyTasks(client, config, endfield_attempts=endfield_attempts).run())
                except SklandError as exc:
                    report = AccountReport(account=account, error=str(exc))
                except Exception:
                    report = AccountReport(account=account, error="接口结构或执行异常（未输出敏感数据）")
                finally:
                    client.session.close()
                if client.stopped:
                    stopped_regions.add(account.region)
                if config.endfield_mode:
                    detail = [item["message"] for item in report.attendance]
                    if report.error:
                        detail.append(report.error)
                    if detail:
                        notify_details.append("账号 {}：{}".format(index, "；".join(detail)))
                ok = report.ok
                stats = account_stats(report, config)
                for zone in report.zones:
                    stamp(_format_zone(zone, config, False))
                if report.error:
                    stamp("❌ " + report.error)
            succeeded += int(ok)
            account_results.append({"account": index, "ok": ok, **stats})
            stamp("账号 {} 统计：总任务 {total}，成功 {success}，已完成 {alreadyComplete}，跳过 {skipped}，失败 {failed}；耗时 {:.2f} 秒".format(
                index, time.monotonic() - account_start, **stats))
        code = 0 if succeeded == count else 1
        status = "dry-run" if dry_run and code == 0 else "success" if code == 0 else "partial-failure" if succeeded else "failure"
    except SklandError as exc:
        stamp("❌ 配置错误：" + str(exc))
    except SystemExit as exc:
        code = int(exc.code or 0)
        status = "configuration-error" if code else "skipped"
    except Exception:
        stamp("❌ 执行异常（未输出敏感数据）")
        status = "failure"
    if config is None:
        stamp("账号数量：0")
    failed = count - succeeded - skipped_accounts
    already = sum(row["ok"] and row["alreadyComplete"] > 0 and row["success"] == 0 for row in account_results)
    account_success = 0 if dry_run else succeeded - already
    body = "账号统计：总数 {}，成功 {}，已完成 {}，预演通过 {}，跳过 {}，失败 {}，状态 {}".format(
        count, account_success, already, succeeded if dry_run else 0, skipped_accounts, failed, status)
    if status == "configuration-error":
        body += "；配置错误，未执行账号任务"
    _ql_run_footer, _ = random_text(dry_run=dry_run or bool(stopped_regions), timeout=3.0)
    _ql_run_footer = safe_text(_ql_run_footer)
    notification_body = safe_text("\n".join([body, *notify_details, _ql_run_footer]))
    notification = qinglong_notify(notification_body, dry_run, config.notify_url if config else "")
    stamp(SEPARATOR)
    stamp(body)
    totals = {key: sum(r[key] for r in account_results) for key in
              ("total", "success", "alreadyComplete", "skipped", "failed")}
    stamp("子任务统计：总任务 {total}，成功 {success}，已完成 {alreadyComplete}，跳过 {skipped}，失败 {failed}".format(**totals))
    stamp("通知状态：" + notification)
    stamp("完成时间：{}；总耗时 {:.2f} 秒；最终状态 {}".format(
        time.strftime("%Y-%m-%d %H:%M:%S"), time.monotonic() - started, status))
    _ql_log_print("TASK_SUMMARY=" + compact_json({"status": status, "dryRun": dry_run, "mode": "dry-run" if dry_run else "live",
          "accounts": count, "success": succeeded, "failed": failed, "exitCode": code,
          "accountStatistics": {"total": count, "success": account_success, "alreadyComplete": already,
                                "dryRunPassed": succeeded if dry_run else 0, "skipped": skipped_accounts, "failed": failed},
          "accountResults": account_results, "taskStatistics": totals, "notification": notification}))
    OFFLINE_OVERRIDE = False
    print(_ql_run_footer, flush=True)
    return code


# 兼容规则：规范账号优先处理，随后按旧变量顺序追加并按解析后的凭据去重。
# 旧账号变量本身不选择游戏；显式 SKLAND_ACTION=sign 或 SKLAND_ACTIONS 选择游戏。
# SKYLAND_TYPE 仅在使用 SKLAND_ACCOUNTS/TOKEN 且未设置 SKLAND_ACTION 时解释。
# 文件必须同时指定 SKYLAND_READ_FILE=1，预演从不读取凭据文件。
SECRETS = []
OFFLINE_OVERRIDE = False


def offline_mode():
    return OFFLINE_OVERRIDE or any(_env(k).lower() in ("1", "true", "yes", "on") for k in ("SKLAND_DRY_RUN", "SKYLAND_DRY_RUN")) or "--dry-run" in sys.argv[1:]


def flag(name):
    value = _env(name, "0").lower()
    if value not in ("0", "false", "no", "off", "1", "true", "yes", "on"):
        raise SklandError(name + " 需要布尔开关")
    return value in ("1", "true", "yes", "on")


def proxy_handlers():
    # 当前入口保持原代理行为；旧 Hermes 入口默认关闭系统代理。
    legacy = bool(_env("SKYLAND_TOKENS") or _env("SKYLAND_TOKEN_FILE"))
    if "USE_PROXY" in os.environ or legacy:
        return [] if _env("USE_PROXY").lower() == "on" else [ProxyHandler({})]
    return []


def compatibility_action():
    action = _env("SKLAND_ACTION")
    if not action and (_env("SKLAND_ACCOUNTS") or _env("TOKEN")):
        action = _env("SKYLAND_TYPE")
    if action and action not in ("sign", "send-code"):
        raise SklandError("SKLAND_ACTION / SKYLAND_TYPE 只支持 sign 或 send-code；不写入凭据")
    return action


def parse_account(entry, *, community=True):
    SECRETS.append(entry)
    value = None
    if entry.startswith("{"):
        try:
            value = json.loads(entry)
        except ValueError:
            raise SklandError("账号 JSON 无效，必须每行一个对象") from None
        if not isinstance(value, dict):
            raise SklandError("账号 JSON 必须是对象")
        SECRETS.extend(v for k, v in value.items() if k in ("cred", "token", "phone", "password", "code", "did") and isinstance(v, str))
        did = value.get("did", "")
        if "did" in value and (not isinstance(did, str) or not did.strip() or any(c in did for c in "\r\n")):
            raise SklandError("did 必须是非空单行字符串")
        if "cred" in value and "token" in value:
            account = parse_current_account(entry)
        elif isinstance(value.get("data"), dict):
            token = value["data"].get("content")
            if not isinstance(token, str) or not token.strip():
                raise SklandError("data.content 必须是非空字符串")
            account = Account(entry=token.strip(), passport_only=True)
        elif "token" in value:
            token = value["token"]
            if not isinstance(token, str) or not token.strip():
                raise SklandError("token 必须是非空字符串")
            account = Account(entry=token.strip(), passport_only=True)
        elif community and compatibility_action() == "send-code":
            if not isinstance(value.get("phone"), str) or not value["phone"].strip():
                raise SklandError("send-code 需要同一行 JSON 的 phone")
            account = Account(phone=value["phone"])
        elif "code" in value and "password" not in value:
            if not all(isinstance(value.get(k), str) and value[k].strip() for k in ("phone", "code")):
                raise SklandError("短信登录需要同一行的 phone 与 code")
            account = Account(phone=value["phone"], code=value["code"])
        else:
            account = parse_current_account(entry)
        account.did = did
    else:
        account = parse_current_account(entry)
    if community and compatibility_action() == "send-code" and not account.phone:
        raise SklandError("发送验证码只接受明确手机号，不从 Token 推断")
    SECRETS.extend(v for v in (account.entry, account.phone, account.password, account.code, account.did) if v)
    direct = SklandClient._direct_credential(account.entry)
    if direct:
        SECRETS.extend(direct[:2])
    if any(c in (account.did or _env("SKLAND_DID")) for c in "\r\n"):
        raise SklandError("设备标识必须为单行文本")
    return account


def compatible_accounts():
    accounts = _env_accounts()
    entries = []
    for name, protocol in (("SKYLAND_TOKEN", "legacy0"), ("SKLAND_ACCOUNTS", "legacyd"), ("SKYLAND_TOKENS", "legacye")):
        raw = _env(name)
        if name == "SKLAND_ACCOUNTS" and not raw:
            raw = _env("TOKEN")
        entries.extend((line.strip(), protocol) for line in raw.splitlines() if line.strip())
    filename = _env("SKYLAND_TOKEN_FILE")
    if filename and not flag("SKYLAND_READ_FILE"):
        raise SklandError("凭据文件读取需显式设置 SKYLAND_READ_FILE=1")
    if filename and not offline_mode():
        try:
            path = Path(filename).expanduser().resolve()
            path.relative_to(Path.cwd().resolve())
            if not path.is_file() or path.stat().st_size > 1048576:
                raise ValueError
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, ValueError, UnicodeError):
            raise SklandError("凭据文件必须为当前目录内可读的普通小文件") from None
        entries.extend((line.strip(), "legacye") for line in lines if line.strip() and not line.strip().startswith("#"))
    elif filename:
        # 预演不读真实文件；仅文件输入不能声称已验证账号格式。
        if not accounts and not entries:
            raise SklandError("预演不读取凭据文件，请提供虚构环境账号验证格式")
    for entry, protocol in entries:
        try:
            account = parse_account(entry)
            account.device_protocol = protocol
            if not entry.startswith("{"):
                account.passport_only = True
        except SklandError as exc:
            account = Account(configuration_error=str(exc))
        accounts.append(account)
    return deduplicated_accounts(accounts)


def endfield_accounts():
    accounts = _env_accounts(endfield_only=True)
    scoped = []
    for entry in _env("ENDFIELD_ACCOUNTS").splitlines():
        if not entry.strip() or entry.lstrip().startswith("#"):
            continue
        region, delimiter, token = entry.partition("|")
        key = END_REGION.get(region.strip().lower())
        if not delimiter or not key:
            accounts.append(Account(configuration_error="旧终末地账号须为 cn|Token 或 global|Token"))
        else:
            scoped.append((key, token.strip()))
    for region, name in (("cn", "SKYLAND_TOKEN"), ("global", "SKPORT_TOKEN")):
        scoped.extend((region, line.strip()) for line in _env(name).splitlines()
                      if line.strip() and not line.lstrip().startswith("#"))
    for region, token in scoped:
        try:
            if not token or ";" in token or any(ord(char) < 32 for char in token):
                raise SklandError("旧终末地凭据须每行一个有效账号")
            if token.startswith("{"):
                payload = json.loads(token)
                if isinstance(payload, dict) and isinstance(payload.get("content"), str):
                    payload = {"token": payload["content"], **{key: payload[key] for key in ("did",) if key in payload}}
                    token = compact_json(payload)
                account = parse_account(token, community=False)
            else:
                account = Account(entry=token, passport_only=True)
        except (ValueError, SklandError) as exc:
            message = str(exc) if isinstance(exc, SklandError) else "旧终末地账号 JSON 格式无效"
            account = Account(configuration_error=message)
        account.region = region
        accounts.append(account)

    return deduplicated_accounts(accounts)


def deduplicated_accounts(accounts):
    resolved = []
    by_credential = {}
    for account in accounts:
        device_env = "SKLAND_DID" if account.region == "cn" else "SKPORT_DID"
        account.did = account.did or _env(device_env)
        SECRETS.extend(v for v in (account.phone, account.password, account.code, account.did,
                                    account.entry, _env("SKLAND_NOTIFY_URL")) if v)
        entry = SklandClient._unwrap(account.entry)
        direct = None if account.passport_only else SklandClient._direct_credential(entry)
        key = (account.region, direct[:2] if direct else entry, account.phone, account.password, account.code)
        if account.configuration_error:
            resolved.append(account)
            continue
        preferred = by_credential.get(key)
        if preferred is None:
            resolved.append(account)
            by_credential[key] = account
        elif not preferred.did:
            preferred.did = account.did
    return resolved


def safe_text(value):
    value = str(value)
    for secret in sorted(set(SECRETS), key=len, reverse=True):
        if secret:
            value = value.replace(secret, "[凭据已隐藏]")
    return "".join(c if c.isprintable() or c == "\n" else " " for c in value)


def notification_files():
    paths = []
    if _env("QINGLONG_NOTIFY_DIR"):
        paths.append(Path(_env("QINGLONG_NOTIFY_DIR")) / "notify.py")
    paths.extend([Path(__file__).resolve().parent / "notify.py", Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")])
    try:
        spec = importlib.util.find_spec("notify")
        if spec and spec.origin:
            paths.append(Path(spec.origin))
    except (ImportError, ValueError):
        pass
    return list(dict.fromkeys(p.resolve() for p in paths if p.is_file()))


def hermes_mode():
    mode = _env("SKYLAND_MODE", "auto")
    if mode == "auto":
        # 只在旧 Hermes 输入出现时启用自动判定，保持规范入口日志流。
        return bool(_env("SKYLAND_TOKENS") or _env("SKYLAND_TOKEN_FILE")) and not notification_files()
    return mode == "hermes"


def log_stream():
    return sys.stderr if hermes_mode() else sys.stdout


def send_phone_code(client):
    if not client.account.phone:
        raise SklandError("send-code 需要明确手机号")
    client.require_official_device()
    payload = client._send("POST", client.passport + "/general/v1/send_phone_code",
        headers={"dId": client.account.did, "content-type": "application/json"},
        body=compact_json({"phone": client.account.phone, "type": 2}), action="显式发送短信验证码")
    if type(payload.get("status")) is not int or payload["status"] != 0:
        raise SklandError("发送验证码业务失败")


def refresh_token(client):
    data = client.get("/web/v1/auth/refresh", action="显式刷新签名令牌")
    token = data.get("token")
    if not isinstance(token, str) or not token:
        raise SklandError("刷新响应缺少签名令牌")
    client.account.token = token
    SECRETS.append(token)

def remember_response_secrets(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key in ("cred", "token", "code", "deviceId", "password", "phone", "did", "dId") and isinstance(item, str):
                SECRETS.append(item)
            elif isinstance(item, (dict, list)):
                remember_response_secrets(item)
    elif isinstance(value, list):
        for item in value:
            remember_response_secrets(item)


if __name__ == "__main__":
    sys.exit(main())
