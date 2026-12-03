#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: Trae 每日签到与积分查询
# cron: 7,23,37 * * * *
# SPDX-License-Identifier: GPL-3.0-only
"""Trae 每日签到与积分查询。

本轮来源：milphia/trae-auto-checkin 的 checkin.py（MIT，
b67b7845308b62ff56522e6dd9b51762f8fbdbe4）。
上游 auto、silent、silent-poll 均为每日状态预检及按需领取；status 只查状态，
claim 直接领取，doctor 自检会话与设备，version/--updates 显示上游版本和分发信息。
上游从本人已登录 Trae CN 的 storage.json 读取会话和设备；脚本无内置签到时刻，
依赖 Windows 计划任务触发。领取、静默日志、失败/恢复通知和跨轮重试有可见副作用。
相关参考：related_1 提供状态预检、网络重试、冷却及奖励汇总，凭据来自其账号库；
related_2/3 从账号 JSON、令牌变量或客户端存储取凭据，建议 00:23，支持签到、
轮签、续期、余额及通知，会写缓存/状态并可能切换设备；related_4 从显式授权文件取
凭据，支持 OAuth 与默认签到，原定时 0 8,20 * * *，会领取、保存授权文件并通知。
同任务 POST 接口、JWT 和设备标识与维护版一致，沿用现有成功码和重试规则。
维护版已覆盖定时、状态、按需领取、积分、会话导入、冷却和通知。新增显式 doctor
只在本地核验本人凭据和设备号；支持显式存储路径及普通桌面会话的标准库解密备用。
该动作只读，预演仅检查占位凭据。沿用维护定时、安全复查、青龙通知和签到状态。

本轮维护来源：wanwuyijian/qinglong-sign-in-Traecode/trae_work_checkin.py（MIT）。
功能盘点：login 浏览器回调/隐藏粘贴登录并保存；checkin 状态预检、领取；
status 查询状态和余额；refresh 手动刷新；all 刷新、签到、余额；schedule 创建 Windows 任务。
参数原从脚本旁 credentials.json 和本机客户端设备存储取得；设备和会话须来自本人同一账号。
原 schedule 为北京时间 09:00、12:30、20:30、22:00；规范默认仍为 7,23,37 * * * *，
这些原检查点可用同一脚本 all 命令配置青龙任务，不创建另一产品脚本。
副作用盘点：领取积分、刷新会话、落盘凭据/日志/限流记录/登录提示、创建系统任务。
维护覆盖对照：已有签到、状态、余额、登录、自动续期、多账号、通知和冷却；
新增显式 refresh（不签到、不查余额、不写签到状态）及 all=checkin 兼容入口。
refresh 沿用同账号网页续期和桌面设备签名/产品线备用链；桌面必须提供 refreshToken。
从本人客户端登录响应取得 refreshToken 与同设备 deviceId，按 TRAE_ACCOUNTS 每行 JSON 配置；
或使用现有显式 authPath，不读取默认 credentials.json、不扫描客户端目录。
不迁移自动重登、随机设备兜底、强制绕过限流、系统任务创建和默认原始响应日志；
保留规范默认单次尝试及冷却，可用 CLAIM_TRIES 显式有限重试；不把 9074 当作设备根因的确证。
相关参考盘点：related_1 提供签到、状态、奖励字段及冷却，依赖私有模块；
related_2 提供 checkin/health/total 与 auths 多账号，依赖私有平台库；
related_3 同时处理另一应用及 Trae，读取客户端、轮换设备与启动辅助进程；
related_4 提供常驻调度、状态服务、--once/--list/--print-config，依赖私有 trae_api/trae_auth。
这些参考均不作为运行依赖，不合入其他应用或常驻服务；仅参考 Trae 同任务协议。
主来源与 related_1/related_3 支持同一 POST status/claim、Cloud-IDE-JWT 及 req_source=1；
主来源 ExchangeToken 的 Result.Token/RefreshToken 与维护链一致，无证据需要改接口。
此前失败为准备阶段硬编码私有路径缺失；本次从隔离输入直接维护并交付 candidate.py，
契约绑定本轮主输入哈希和原规范发布身份，不依赖原私有路径或仓库。
有效许可 GPL-3.0；原来源 MIT 许可与署名保留如下。仅离线验证，未经在线业务验证。

合并许可：GPL-3.0（保留下方全部原 MIT 许可及署名）。
新增来源：ethgan/TraeCN-cloudflare- trae-work-checkin-worker.js（GPL-3.0）。
本合并版本遵循 GNU General Public License version 3；不提供任何担保。
许可全文：https://www.gnu.org/licenses/gpl-3.0.html

本轮同产品合并：edrin09/checkin trae/checkin_trae.py（MIT）。
上游功能清单：每日签到、余额、--status-only、--login、--no-delay；
另有扫描客户端并捕获/监听登录态、列出/删除本机账号库、日志及账号状态文档落盘。
上游参数来自本机 storage.json、设备密钥及 OAuth；没有内置 cron，建议系统计划任务，
启动延时 1 至 15 分钟，单次预算 25 分钟，账号间延时 5 至 15 秒。
上游副作用：领取积分、OAuth、合并/删除账号库、写日志及状态文档；失败重试会随机换设备。
现有维护版覆盖签到、余额、OAuth、显式凭据导入、多账号、续期、通知及错峰；
补齐 status / --status-only：查询官方签到状态及余额，绝不领取；
即使今日未签或活动关闭，只要两项查询成功也视为状态查询成功；未知或错误响应失败闭合。
status 允许原有认证续期及凭据缓存，但不更新签到完成/冷却记录，不受全签/轮签/熔断影响。
--login 兼容 login；--no-delay 仅本次跳过启动、账号间和显式随机等待，不修改环境或默认值。
不引入本机扫描、监听、账号库删除、明文汇总或随机换设备；可用现有显式凭据来源迁移。
保留规范任务标识 71de90498a3a6ded、GPL-3.0、全部原署名、参数、通知及定时。
主来源与 related_1 确认 /checkin_credits/status 与 /claim 的 POST 路径；
related_1 提供状态预检和错误分类，related_2 为依赖私库的钩子，related_4 为容器入口，
后两者不作为依赖；不凭参考中对 9074 的不同推测更改维护版限流语义。
本轮没有失败诊断或被拒绝的在线验证；全部核验离线，不能视为真实业务成功。

功能对照与迁移说明：
原 Worker：签到、已签跳过、只查余额、权益包明细、JWT 到期提示、换行多账号、
WxPusher、断网预演，以及 Cloudflare KV 和远程账号管理网页。
维护版已有签到、余额、网页/桌面续期、多账号、交互登录、通知、预演；
本次补齐权益包明细、旧变量、到期提示和可选 WxPusher，不另建产品任务。
Worker 原建议定时 0 1 * * *（UTC）等于北京时间 0 9 * * *，可用于同一脚本；
维护默认 7,23,37 * * * * 及原有 23 0 * * *、7,37 * * * *、
30 8 * * *、0 8,20 * * * 均保留，不增加默认运行次数。
TRAE_TOKEN 为可选兼容输入，每行 TOKEN#x-device-id#备注；仅其他账号来源均未配置时使用。
从本人官方客户端请求头取 Authorization 的 JWT 与同账号 x-device-id；
支持 Cloud-IDE-JWT 前缀；备注可含 #，不打印令牌、设备号或自由备注。
推荐迁移到必填规范变量 TRAE_ACCOUNTS，每行 JSON，accessToken 与 deviceId 配套。
WXPUSHER_APP_TOKEN 与 WXPUSHER_UID 为可选同一通知接收配置，
从本人 WxPusher 应用后台及本人关注用户信息取得；仅全局通知策略允许才发送。
不迁移共享默认设备号、force 强制重签、默认开放的远程凭据管理、KV 和 HTTP 触发服务；
凭据改由青龙环境变量维护，保留显式本地 OAuth 登录；不自动部署 Worker。
审查同应用参考：related_1_checkin.py、related_2_checkin.py 的官方签到及权益接口一致；
不引入随机设备轮换、忽略失败、原始响应日志和部署辅助文件。

Trae 每日签到（默认）与积分查询（TRAE_TASK=credits）。
原 AI 积分排期使用 checkin --legacy-ai-credit，原只查询用 status --legacy-ai-credit。
该模式仅使用 AICREDIT_ACCOUNTS 中 platform 为 trae 的账号，AICREDIT_DRY_RUN=1 仍为断网预演。
来源：L0NE-6/Trae-AutoCheckin trae_checkin.py，以及 task.json 中同应用 MIT 参考。
合并来源：xz0609/trae-work-checkin-ql trae_work_checkin.py（MIT）；
同应用参考：03_checkin.py、trae_core.py、trae_credit_monitor.py。
原定时：23 0 * * * 主签，7,37 * * * * 补签；可分别创建青龙任务。
Trae Work 原定时 0 8,20 * * * 可继续使用同一脚本 checkin 命令。
TRAE_ACCOUNTS：每个非空行一个 JSON 对象，配套凭据放在同一对象中。
原 AI 打卡机 TraeWork 的 `31 10 * * *` 可运行 `python3 scripts/trae_checkin.py --aidaka-trae`。
沿用 AIDAKA_ACCOUNTS、WPS_AIRSCRIPT_ACCOUNTS、AIDAKA_CHECKIN_ACCOUNTS 或显式 0600 JSONL 文件。
只处理 traework 行及原中国区签到；本人实际 token 和 device_id 保持原配置，旧渠道仍服从通知开关。
字段：accessToken 或 refreshToken，deviceId（同账号官方客户端真实设备号），
deviceKeyPem、devicePubPem、machineId（新版续期需要同设备证明），uid、name 可选。
可从本人已登录官方客户端的登录响应和本地 storage.json 中安全取得这些值，
不要提交、分享或打印凭据；不需要在青龙安装客户端或其他仓库。
兼容旧 JSON 数组、TRAE_REFRESH_TOKEN[_2.._9]、TRAE_ACCESS_TOKEN[_2.._9]。
TRAE_ICUBE_AUTH / TRAE_STORAGE_PATH 仅显式提供时读取，不自动扫描桌面目录。
普通桌面会话可用标准库解密；其他加密格式或超过 64 KiB 的密文需要 cryptography。
兼容 auth 文件：每行可写 {"authPath":"本人上传的 auth-用户.json 路径"}，
或显式设置 TRAE_AUTH_DIR 指向 auths 目录；均不会自动扫描客户端或改写源文件。
文件中的 claimDeviceId 优先于 deviceId，保留同设备 fingerprint 的 brand/type/os。
在本人客户端 storage.json 的 iCubeAuthInfo://icube-dc:<数字> 键取得真实设备号，
配套密钥与 machineId 必须属于同一设备；不要生成设备号或借用其他账号设备。
交互登录：TRAE_DEVICE_ID 配置真实设备号后执行 python candidate.py login，
按终端提示在浏览器打开本地登录入口；自动捕获回调或在本地表单隐藏粘贴完整回调。
登录最长 TRAE_LOGIN_TIMEOUT 秒（默认 300），新会话保存为权限 0600 的 auth 文件。
TRAE_AUTH_DIR 默认为脚本同目录 auths（只用于显式 login 的写入；签到读取须显式配置）。
后续可使用 authPath 或 TRAE_AUTH_DIR；令牌轮换仍写 TRAE_TOKEN_CACHE 而不改源文件。
复制客户端的刷新凭据会共用轮换链，建议交互登录建立单独会话。
上游 RANDOM_SIGNIN/MAX_RANDOM_DELAY 显式设置时兼容每账号随机等待；
未设置时保持规范脚本原有启动及账号间错峰，不增加默认一小时等待。
TRAE_DRY_RUN=1：只验证配置及列出动作；禁止所有联网和文件写入。
通知遵守青龙名单策略：QINGLONG_NOTIFY 默认 auto；设 1 强制启用，0 关闭。
auto 时仅 QINGLONG_NOTIFY_SCRIPTS 匹配本脚本才通知；未配置名单默认不推送。
名单支持目录相对路径、文件名、文件名通配符及目录编号 71de90498a3a6ded；
以逗号、分号或空白分隔，* 全选，显式空名单全关。直接推送也遵守此开关。
QINGLONG_NOTIFY_DIR 可显式指定 notify.py/sendNotify.js 所在目录；失败不改业务退出码。
预演仍向选中的本地通知器提交脱敏摘要，但阻止通知器联网、启动进程及文件写入。
PushPlus 兼容 PLUSPLUS_TOKEN、PLUSHPLUS_TOKEN、PUSHPLUS_TOKEN，按此顺序取首个非空值。
本脚本不会发布帖子、评论或分享。不会自动切换其他账号设备或改写账号源文件。
令牌续期会轮换服务端 refreshToken，并以 0600 权限缓存最新凭据。
兼容上游 JWT 的 exp、TokenExpireAt、tokenExpireAt 到期声明，接受数字或字符串及秒/毫秒。
显式提供 storagePath 时，也读取该设备对应的续期证明；不会探测其他客户端目录。
仅 code=0、9095 或经过核验的当天完成状态算签到成功；冷却及未开放非成功。
上游 d289f0d7 新增 TRAE_ROTATE 默认换号、生成设备号兜底、自动扫描客户端、
回写账号源文件，以及把 9004 当成已签；同应用测试证据表明 9004 为空设备号参数错误，
故继续拒绝换号/扫描/改源文件，并把 9004 记为设备配置失败而非已签成功。
状态查询兼容 credits/extra_credits 展示（不相加）；领取成功积分优先 points，其次 credits/extra_credits。
同设备领取后复查始终执行，不提供可关闭开关。

本轮审查来源：Xinzhikab/Trae-AutoCheckin2 的 trae_checkin.py（MIT，
5378ef3d2b383e5558cee96b760289fccf076a55）。兼容该版桌面设备证明字段，
并在账号签到状态旁展示官方响应明确返回的本设备签到状态。
设备维度状态不改变账号维度的成功判定。保留现有续期接口、回退链和定时。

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
import base64
import datetime
import fcntl
import fnmatch
import hashlib
import hmac
import json
import math
import os
import platform
import random
import re
import subprocess
import secrets
import stat
import sys
import tempfile
import time
import urllib.error
import urllib.request
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from http.cookies import SimpleCookie, CookieError
from pathlib import Path

# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request


_QL_LOG_TITLE = 'Trae 每日签到与积分查询'
_QL_LOG_MODE_VARS = ('TRAE_DRY_RUN',)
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

UgHost = 'https://api.trae.cn'
OAuthHost = 'https://api.trae.com.cn'
ClientID = 'en1oxy7wnw8j9n'
ClientIDIde = os.getenv('TRAE_CLIENT_ID', '').strip() or 'ono9krqynydwx5'
IdeVersion = '1.107.1'
UA = 'Trae/' + IdeVersion
EP_STATUS = UgHost + '/trae/api/v2/ug/checkin_credits/status'
EP_CLAIM = UgHost + '/trae/api/v2/ug/checkin_credits/claim'
EP_ENTITLE = UgHost + '/trae/api/v2/pay/user_current_entitlement_list'
EP_USAGE = UgHost + '/trae/api/v2/pay/ide_user_ent_usage'
EP_WEB_TOKEN = UgHost + '/cloudide/api/v3/common/GetUserToken'
EP_WEB_LOGIN = UgHost + '/cloudide/api/v3/trae/Login'
EP_WEB_USER = UgHost + '/cloudide/api/v3/trae/GetUserInfo'
EP_WEB_USAGE = UgHost + '/trae/api/v2/pay/web_user_ent_usage'
EP_EXCHANGE = OAuthHost + '/cloudide/api/v3/trae/oauth/ExchangeToken'
EP_EXCHANGE_PROOF = UgHost + '/trae/api/v3/oauth/ExchangeToken'
AUTH_FAIL_CODES = (1001, 1002, 401, 403)
RATE_HTTP_CODES = (429, 500, 502, 503, 504)
DISABLED = ('0', 'false', 'no', 'off')
DRY = os.getenv('TRAE_DRY_RUN', '0').lower() not in DISABLED
BJ = datetime.timezone(datetime.timedelta(hours=8))
MAX_RESPONSE = 1024 * 1024


def stamp():
    return datetime.datetime.now(BJ).strftime('%Y-%m-%d %H:%M:%S')


def log(text):
    _ql_log_print('[' + stamp()[11:] + '] ' + text, flush=True)


class TaskError(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def http(url, headers, body, timeout=30, response_headers=None, *, method='POST'):
    if DRY:
        raise TaskError('预演禁止网络请求')
    encoded = None if method == 'GET' else json.dumps(body).encode()
    request = urllib.request.Request(url, data=encoded, headers=headers, method=method)
    try:
        try:
            response = _opener.open(request, timeout=timeout)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            status = response.code
            raw = response.read(MAX_RESPONSE + 1)
            if response_headers is not None:
                response_headers.extend(response.headers.get_all('Set-Cookie', []))
        if len(raw) > MAX_RESPONSE:
            raise TaskError('响应过大')
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise TaskError('响应结构错误')
        return status, data
    except TaskError:
        raise
    except (ValueError, UnicodeError):
        raise TaskError('响应不是有效 JSON') from None
    except Exception:
        raise TaskError('网络连接失败或超时') from None


def numeric(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def code_of(data):
    value = data.get('code')
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, str) and re.fullmatch(r'-?\d{1,8}', value):
        return int(value)
    return None


def root_of(data):
    return data['data'] if isinstance(data.get('data'), dict) else data


def checked_success(status, data):
    return 200 <= status < 300 and code_of(data) == 0


def identity(data):
    for obj in (data, root_of(data), root_of(data).get('user_info', {})):
        if not isinstance(obj, dict):
            continue
        for field in ('nickname', 'username', 'display_name', 'displayName', 'uid', 'userId'):
            value = obj.get(field)
            if isinstance(value, (str, int)) and not isinstance(value, bool) and value != '':
                # 仅展示官方身份字段，过滤手机号、控制字符和可能的凭据反射。
                text = str(value)
                if re.fullmatch(r'(?:\+?86)?1[3-9]\d{9}', text):
                    continue
                if any(secret and secret in text for secret in SECRETS):
                    continue
                log('官方账号身份：' + re.sub(r'[\x00-\x1f\x7f]', ' ', text))
                return


SECRETS = []

def ug_headers(token, device_id, acc=None):
    if acc and acc.get('_aidaka'):
        return {'Authorization': 'Cloud-IDE-JWT ' + token, 'X-User-Region': 'CN',
                'Content-Type': 'application/json', 'Accept': 'application/json',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) TraeWorkCheckin/1.0', 'x-device-id': device_id}
    # 与桌面端 _applyUgDeviceHeaders 对齐：缺这些设备头会被服务端拒成 9074
    headers = {'Authorization': 'Cloud-IDE-JWT ' + token, 'X-User-Region': 'CN',
               'User-Agent': UA, 'Content-Type': 'application/json'}
    if device_id:
        headers['x-device-id'] = device_id
    if acc and acc.get('_legacyWork'):
        if acc.get('_web'):
            return {'Authorization': 'Cloud-IDE-JWT ' + token, 'x-device-id': device_id,
                    'User-Agent': 'TraeCheckin/1.0', 'Content-Type': 'application/json'}
        headers['X-Cloudide-Token'] = token
        headers['x-app-id'] = '6eefa01c-1036-4c7e-9ca5-d891f63bfcd8'
        headers['x-request-id'] = str(uuid.uuid4())
        for field, header in (('uid', 'x-uid'), ('machineId', 'x-machine-id'), ('ideVersion', 'x-ide-version'),
                              ('ideVersionCode', 'x-ide-version-code')):
            if isinstance(value := acc.get(field), (str, int)) and re.fullmatch(r'[A-Za-z0-9._-]{1,128}', str(value)):
                headers[header] = str(value)
    headers['x-device-type'] = platform.system() or 'Windows'
    headers['x-os-version'] = platform.version() or '10.0.19045'
    headers['x-app-version'] = IdeVersion
    brand = os.getenv('TRAE_DEVICE_BRAND', '').strip()
    if brand:
        headers['x-device-brand'] = brand
    # 兼容 Trae Work 登录文件的同设备指纹；不探测或轮换其他设备。
    fingerprint = (acc or {}).get('fingerprint') or {}
    if isinstance(fingerprint, dict):
        for field, header in (('brand', 'x-device-brand'), ('type', 'x-device-type'), ('os', 'x-os-version')):
            if isinstance(fingerprint.get(field), str) and fingerprint[field].strip():
                headers[header] = fingerprint[field].strip()
    return headers


P256_P = 0xffffffff00000001000000000000000000000000ffffffffffffffffffffffff
P256_A = P256_P - 3
P256_N = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551
P256_GX = 0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296
P256_GY = 0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5


def _der_tlv(buf, i):
    tag = buf[i]; i += 1
    ln = buf[i]; i += 1
    if ln & 0x80:
        n = ln & 0x7f
        ln = int.from_bytes(buf[i:i + n], 'big'); i += n
    return tag, buf[i:i + ln], i + ln


def _pem_der(pem):
    body = ''.join(l.strip() for l in pem.splitlines() if '---' not in l)
    return base64.b64decode(body)


def ec_private_scalar(pem):
    """从 PKCS#8 / SEC1 PEM 里取出 P-256 私钥标量。"""
    der = _pem_der(pem)
    try:
        _, body, _ = _der_tlv(der, 0)
        i = 0
        _, _, i = _der_tlv(body, i)
        _, _, i = _der_tlv(body, i)
        _, octs, i = _der_tlv(body, i)
        _, inner, _ = _der_tlv(octs, 0)
        j = 0
        _, _, j = _der_tlv(inner, j)
        _, d, j = _der_tlv(inner, j)
        return int.from_bytes(d, 'big')
    except Exception:
        _, body, _ = _der_tlv(der, 0)
        i = 0
        _, _, i = _der_tlv(body, i)
        _, d, i = _der_tlv(body, i)
        return int.from_bytes(d, 'big')


def _ec_add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2 and (y1 + y2) % P256_P == 0:
        return None
    if p1 == p2:
        lam = (3 * x1 * x1 + P256_A) * pow(2 * y1, -1, P256_P) % P256_P
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P256_P) % P256_P
    x3 = (lam * lam - x1 - x2) % P256_P
    return x3, (lam * (x1 - x3) - y1) % P256_P


def _ec_mul(k, pt):
    r = None
    while k:
        if k & 1:
            r = _ec_add(r, pt)
        pt = _ec_add(pt, pt)
        k >>= 1
    return r


def _der_sig(r, s):
    def enc(x):
        b = x.to_bytes(32, 'big').lstrip(b'\x00') or b'\x00'
        if b[0] & 0x80:
            b = b'\x00' + b
        return b'\x02' + bytes([len(b)]) + b
    body = enc(r) + enc(s)
    return b'\x30' + bytes([len(body)]) + body


def ec_sign(pem, data):
    """ECDSA P-256 / SHA-256 签名，返回 base64(DER)。低 s 归一化，与客户端一致。"""
    d = ec_private_scalar(pem)
    if not 1 <= d < P256_N:
        raise ValueError("设备私钥不合法")
    z = int.from_bytes(hashlib.sha256(data).digest(), 'big')
    while True:
        k = int.from_bytes(os.urandom(32), 'big') % (P256_N - 1) + 1
        x1, _ = _ec_mul(k, (P256_GX, P256_GY))
        r = x1 % P256_N
        if r == 0:
            continue
        s = (pow(k, -1, P256_N) * (z + r * d)) % P256_N
        if s == 0:
            continue
        if s > P256_N // 2:
            s = P256_N - s
        return base64.b64encode(_der_sig(r, s)).decode('ascii')


def norm_pem(v):
    """把环境变量里字面量的 \\n 还原成真换行（复制粘贴友好）。"""
    v = (v or '').strip()
    if '\\n' in v and '\n' not in v:
        v = v.replace('\\n', '\n')
    return v


def device_proof(path, refresh_token, keys, client_id=None, platform_code='IDE_PC'):
    """构造 (DeviceProof, DeviceInfo)，供新版 ExchangeToken 使用。"""
    ts = int(time.time())
    nonce = os.urandom(16).hex()
    canonical = '\n'.join(['POST', path, client_id or ClientID, refresh_token, str(ts), nonce])
    proof = {'Timestamp': ts, 'Nonce': nonce,
             'Signature': ec_sign(keys['privateKeyPem'], canonical.encode('utf-8'))}
    info = {'DeviceID': keys.get('deviceId') or '', 'MachineID': keys.get('machineId') or '',
            'PlatformCode': platform_code, 'DeviceType': 'PC',
            'DeviceName': os.getenv('TRAE_DEVICE_NAME', '').strip() or platform.node() or 'PC',
            'DeviceModel': os.getenv('TRAE_DEVICE_MODEL', '').strip(),
            'ClientVersion': IdeVersion, 'DevicePublicKey': keys['publicKeyPem'],
            'DeviceBrand': os.getenv('TRAE_DEVICE_BRAND', '').strip(), 'DeviceCPU': '',
            'OSInfo': platform.system() or 'Windows', 'OSVersion': platform.release() or ''}
    return proof, info



def read_json(path):
    if not path.exists():
        return {}
    try:
        with path.open(encoding='utf-8') as handle:
            value = json.load(handle)
        if not isinstance(value, dict):
            raise ValueError()
        return value
    except Exception:
        raise TaskError('本地缓存格式错误，停止以避免丢失轮换凭据') from None


def write_json(path, data):
    if DRY:
        raise TaskError('预演禁止写入')
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix='.trae-', dir=str(path.parent))
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            os.chmod(temporary, 0o600)
            json.dump(data, handle, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        os.chmod(path, 0o600)
    except Exception:
        raise TaskError('安全缓存写入失败；轮换凭据可能需要重新取得') from None
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


def jwt_exp(token):
    try:
        part = token.split('.')[1]
        payload = json.loads(base64.urlsafe_b64decode(part + '=' * (-len(part) % 4)))
        if not isinstance(payload, dict):
            return 0
        for claim in ('exp', 'TokenExpireAt', 'tokenExpireAt'):
            expiry = expiry_seconds(payload.get(claim))
            if expiry:
                return int(expiry)
    except Exception:
        pass
    return 0


def expiry_seconds(value):
    if isinstance(value, str) and 'T' in value:
        try:
            parsed = datetime.datetime.fromisoformat(value.removesuffix('Z') + ('+00:00' if value.endswith('Z') else ''))
            return parsed.timestamp() if parsed.tzinfo else 0
        except (ValueError, OverflowError, OSError):
            return 0
    try:
        value = float(value)
        if not math.isfinite(value) or value <= 0:
            return 0
        return value / 1000 if value > 1e12 else value
    except (TypeError, ValueError):
        return 0


def legacy_duo_session(product, account, *, enabled):
    """Use the old per-account private cache when explicitly configured."""
    import contextlib
    import pathlib
    import stat

    @contextlib.contextmanager
    def stored_session():
        base = os.getenv('CHECKIN_REFRESH_DIR', '').strip()
        access, renew = account.get('accessToken'), account.get('refreshToken')
        if not enabled or not base or not access or not renew:
            yield {}, None
            return
        folder = pathlib.Path(base).expanduser()
        attributes = folder.lstat()
        if not stat.S_ISDIR(attributes.st_mode) or attributes.st_uid != os.getuid() or attributes.st_mode & 0o077:
            raise ValueError('private legacy session directory')
        key = hashlib.sha256(json.dumps([product, access, renew, account.get('deviceId')]).encode()).hexdigest()
        target = folder / f'{key}.json'

        def private(path, mode):
            fd = os.open(path, mode | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                os.close(fd)
                raise ValueError('private legacy session file')
            return os.fdopen(fd, 'rb')

        def save(updated):
            item = {name: updated[name] for name in ('accessToken', 'refreshToken', 'expiresAt')}
            fd, temporary = tempfile.mkstemp(prefix='.checkin-', dir=folder)
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                    json.dump(item, stream)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, target)
                directory_fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            finally:
                pathlib.Path(temporary).unlink(missing_ok=True)

        with private(folder / f'{key}.lock', os.O_RDWR | os.O_CREAT) as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                stream = private(target, os.O_RDONLY)
            except FileNotFoundError:
                saved = {}
            else:
                with stream:
                    payload = stream.read(32769)
                saved = json.loads(payload)
                if (len(payload) > 32768 or not isinstance(saved, dict)
                        or not all(isinstance(saved.get(field), str) and re.fullmatch(r'[A-Za-z0-9._~+/-]+=*', saved[field])
                                   for field in ('accessToken', 'refreshToken'))):
                    raise ValueError('legacy session format')
                saved = {key: saved[key] for key in ('accessToken', 'refreshToken', 'expiresAt') if key in saved}
            yield saved, save

    return stored_session()


def load_old_ai_session(account):
    profile = account.get('_legacyAiProfile')
    if not profile:
        return
    path = os.getenv('CHECKIN_STATE_FILE' if profile == 'canonical' else 'CHECKIN_REFRESH_STATE', '').strip()
    authorized = bool(path) and (profile == 'incoming' or enabled_env('CHECKIN_REFRESH'))
    account['_noRenew'] = not authorized
    if not path:
        return
    original = account.get('accessToken', '')
    if not original:
        return
    material = 'trae\0' + original if profile == 'canonical' else 'trae:' + (account.get('refreshToken') or original)
    key = hashlib.sha256(material.encode()).hexdigest()
    try:
        fd = os.open(Path(path).expanduser(), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return
    with os.fdopen(fd, 'rb') as reader:
        info = os.fstat(reader.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.getuid():
            raise TaskError('旧 AI 登录缓存不是本人权限 0600 的私有文件')
        raw = reader.read(1048577)
    if len(raw) > 1048576:
        raise TaskError('旧 AI 登录缓存超过读取上限')
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise TaskError('旧 AI 登录缓存格式无效')
    if key not in data:
        return
    own = data[key]
    token = own.get('token') if isinstance(own, dict) else None
    refresh = own.get('refresh_token', account.get('refreshToken')) if isinstance(own, dict) else None
    if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9._~+/-]+=*', token):
        raise TaskError('旧 AI 登录缓存缺少对应账号的令牌')
    if refresh and (not isinstance(refresh, str) or not re.fullmatch(r'[A-Za-z0-9._~+/-]+=*', refresh)):
        raise TaskError('旧 AI 登录缓存的刷新凭据格式无效')
    parts = token.split('.')
    claims = {}
    if len(parts) == 3:
        try:
            parsed = json.loads(base64.urlsafe_b64decode(parts[1] + '=' * (-len(parts[1]) % 4)))
            claims = parsed if isinstance(parsed, dict) else {}
        except (ValueError, TypeError, UnicodeError):
            pass
    cached_uid = claims.get('user_id') or claims.get('userId') or claims.get('UserID') or claims.get('uid') or claims.get('sub')
    if cached_uid and str(account.get('uid') or cached_uid) != str(cached_uid):
        raise TaskError('旧 AI 缓存的账号和登录材料不匹配')
    account.update(accessToken=token, refreshToken=refresh or '', expiresAt=own.get('expires_at', 0))
    SECRETS.extend([token, refresh or ''])
    log('已读取本人旧 Trae 登录缓存，后续轮换写入现行私有缓存')


def exchange(acc, cache, cache_path):
    refresh_token = acc.get('refreshToken', '')
    if not refresh_token:
        raise TaskError('缺少 refreshToken，无法续期')
    if acc.get('_noRenew'):
        raise TaskError('此账号未启用凭据续期，请从本人客户端更新现行登录凭据')
    did = acc['deviceId']
    priv = norm_pem(acc.get('deviceKeyPem') or os.getenv('TRAE_DEVICE_KEY_PEM', ''))
    pub = norm_pem(acc.get('devicePubPem') or os.getenv('TRAE_DEVICE_PUB_PEM', ''))
    keys = {'deviceId': did, 'privateKeyPem': priv, 'publicKeyPem': pub,
            'machineId': acc.get('machineId') or os.getenv('TRAE_MACHINE_ID', '')}
    SECRETS.extend([priv, pub, keys['machineId']])
    if bool(priv) != bool(pub):
        raise TaskError('设备私钥和公钥必须配套提供')
    if priv:
        combos = list(dict.fromkeys([(ClientIDIde, 'IDE_PC'), (ClientID, 'IDE_PC'), (ClientID, 'SOLO_PC')]))
    else:
        combos = [(ClientID, None)]
    for cid, platform_code in combos:
        if platform_code:
            try:
                proof, info = device_proof('/trae/api/v3/oauth/ExchangeToken', refresh_token, keys, cid, platform_code)
            except Exception:
                raise TaskError('设备签名失败，请检查同设备的 P-256 密钥') from None
            body = {'ClientID': cid, 'ClientSecret': '', 'RefreshToken': refresh_token,
                    'DeviceInfo': info, 'DeviceProof': proof, 'IDEVersion': IdeVersion}
            url = EP_EXCHANGE_PROOF
            headers = {'Content-Type': 'application/json', 'x-cloudide-token': ''}
        else:
            body = {'ClientID': cid, 'RefreshToken': refresh_token, 'ClientSecret': '-', 'UserID': str(acc.get('uid') or '')}
            url = EP_EXCHANGE
            headers = {'Content-Type': 'application/json', 'Accept': 'application/json', 'User-Agent': UA}
        status, data = http(url, headers, body)
        metadata = data.get('ResponseMetadata')
        error = metadata.get('Error') if isinstance(metadata, dict) else None
        error_code = error.get('Code') if isinstance(error, dict) else None
        if blocked_by_service(status, data) or error_code in (20403, 20405, '20403', '20405'):
            raise ServiceBlocked('官方续期需要同设备验证，请重新登录该账号')
        if error_code in (10101, '10101') and platform_code:
            continue
        if not 200 <= status < 300 or error or ('code' in data and code_of(data) != 0):
            hint = {20405: '需要同设备证明', 20403: '设备与凭据不匹配', 10101: '客户端与凭据不匹配',
                    20101: '刷新凭据已失效'}.get(error_code, '接口未确认成功')
            raise TaskError('令牌续期失败：' + hint)
        result = data.get('Result') or data.get('data')
        token = (result.get('Token') or result.get('AccessToken') or result.get('access_token')) if isinstance(result, dict) else None
        if not isinstance(token, str) or not token:
            raise TaskError('令牌续期响应缺少 Token')
        new_refresh = result.get('RefreshToken') or result.get('refresh_token') or refresh_token
        if not isinstance(new_refresh, str):
            raise TaskError('续期响应的刷新凭据格式错误')
        acc.update(accessToken=token, refreshToken=new_refresh)
        SECRETS.extend([token, new_refresh])
        expiry = expiry_seconds(result.get('TokenExpireAt') or result.get('expiresAt')) or jwt_exp(token)
        if not expiry and acc.get('_duoSave'):
            expiry = time.time() + 3600
        acc['expiresAt'] = expiry
        session = {'accessToken': token, 'refreshToken': new_refresh, 'expiresAt': expiry}
        # Persist a rotated credential before proceeding to a separate business action.
        if legacy_save := acc.get('_duoSave'):
            legacy_save(session)
        else:
            cache[acc['_key']] = session
            write_json(cache_path, cache)
        log('✅ 令牌续期并安全保存成功')
        identity(result)
        return
    raise TaskError('令牌续期失败：参考支持的客户端组合均不匹配')


def request_account(acc, url, body, cache, cache_path, refresh_allowed=True):
    expiry = jwt_exp(acc.get('accessToken', '')) or expiry_seconds(acc.get('expiresAt'))
    legacy_near_expiry = ((acc.get('_legacyWork') and enabled_env('TRAE_WORK_REFRESH_BEFORE_EXPIRY'))
                          or acc.get('_legacyCredit') or acc.get('_duoSave'))
    near_expiry = (legacy_near_expiry and not acc.get('_renewed') and acc.get('refreshToken')
                   and expiry and expiry <= time.time() + 86400)
    if acc.get('_noRenew') and not acc.get('accessToken'):
        raise TaskError('旧组合只读状态需要现行官方访问令牌')
    if not acc.get('_noRenew') and (near_expiry or not acc.get('accessToken') or (expiry and expiry <= time.time() + 60)):
        renew_access(acc, cache, cache_path)
        acc['_renewed'] = True
    if acc.get('_aidaka'):
        timeout = aidaka_milliseconds('AIDAKA_TIMEOUT_MS', 30000, 1000, 120000) / 1000
    else:
        timeout = integer_env('WORKBUDDY_TIMEOUT', 20, 5, 120) if acc.get('_legacyCredit') else 20
    status, data = http(url, ug_headers(acc['accessToken'], acc['deviceId'], acc), body, timeout)
    legacy_refresh = (not acc.get('_legacyWork') or (status == 401 and enabled_env('TRAE_WORK_REFRESH_ON_401'))
                      or (status == 200 and enabled_env('TRAE_WORK_REFRESH_ON_AUTH_CODE')))
    if (refresh_allowed and not acc.get('_noRenew') and url != EP_CLAIM and legacy_refresh and not acc.get('_renewed')
            and expired_auth(status, data) and (acc.get('_web') or acc.get('refreshToken'))):
        renew_access(acc, cache, cache_path, force=True)
        acc['_renewed'] = True
        status, data = http(url, ug_headers(acc['accessToken'], acc['deviceId'], acc), body, timeout)
    log('请求结果：HTTP %d，业务码 %s' % (status, code_of(data) if code_of(data) is not None else '未提供'))
    if checked_success(status, data):
        observe_uid(acc, data)
        identity(data)
    return status, data


def expired_auth(status, data):
    return not blocked_by_service(status, data) and (
        status == 401 or (200 <= status < 300 and code_of(data) in (401, 1001, 1002))
    )


def blocked_by_service(status, data):
    text = ' '.join(data.get(field, '') for field in ('message', 'msg') if isinstance(data.get(field), str))
    return status in (403, 429) or code_of(data) in (403, 9074, 429) or any(
        hint in text for hint in ('频繁', '验证码', '风控', '设备验证', '需要验证')
    )


def observe_uid(account, payload):
    content = root_of(payload)
    for record in (content, content.get('user_info'), payload):
        if not isinstance(record, dict):
            continue
        for field in ('uid', 'UserID', 'userId'):
            value = record.get(field)
            if type(value) in (str, int) and re.fullmatch(r'[A-Za-z0-9_-]{1,80}', str(value)):
                account['_officialUid'] = str(value)
                SECRETS.append(str(value))
                return


class SessionExpired(TaskError):
    """The official endpoint explicitly requires a new login session."""


class ServiceBlocked(TaskError):
    """Stop the current account after a service verification or frequency limit."""


def transport_web_cookie(path, cookie, credential, receive_cookies=None):
    headers = {'Cookie': f'{cookie}={credential}', 'Origin': 'https://www.trae.cn',
               'Referer': 'https://www.trae.cn/', 'Content-Type': 'application/json',
               'Accept': 'application/json, text/plain, */*', 'User-Agent': 'TraeCheckin/1.0'}
    status, payload = http(path, headers, {}, response_headers=receive_cookies)
    if blocked_by_service(status, payload):
        raise ServiceBlocked('官方服务要求验证或暂时限流，当前账号已停止')
    if expired_auth(status, payload):
        raise SessionExpired('网页会话已失效，请使用本人 Trae 登录')
    metadata = payload.get('ResponseMetadata')
    has_error = isinstance(metadata, dict) and metadata.get('Error')
    if status != 200 or has_error or ('code' in payload and code_of(payload) != 0):
        raise TaskError('Trae 未确认网页登录请求成功')
    return payload.get('Result')


def install_web_access(account, cache, cache_path):
    def apply_token(payload):
        token = payload.get('Token') if isinstance(payload, dict) else None
        if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9._~+/-]{1,8192}=*', token):
            raise TaskError('Trae 网页换取令牌的回执缺少有效 Token')
        account['accessToken'] = token
        account['expiresAt'] = expiry_seconds(payload.get('TokenExpireAt')) or jwt_exp(token)
        SECRETS.append(token)
        observe_uid(account, payload)

    if account.get('session'):
        try:
            apply_token(transport_web_cookie(EP_WEB_TOKEN, 'X-Cloudide-Session', account['session']))
        except SessionExpired:
            if not account.get('sessionid'):
                raise
        else:
            save_web_account(account, cache, cache_path)
            return
    if not account.get('sessionid'):
        raise SessionExpired('Trae 网页模式需要本人当前登录会话')
    jar_headers = []
    transport_web_cookie(EP_WEB_LOGIN, 'sessionid', account['sessionid'], jar_headers)
    jar = SimpleCookie()
    for line in jar_headers:
        try:
            jar.load(line)
        except CookieError:
            continue
    renewed = jar.get('X-Cloudide-Session')
    if not renewed or not valid_cookie(renewed.value):
        raise TaskError('官方回执未返回有效的新网页会话')
    account['session'] = renewed.value
    SECRETS.append(renewed.value)
    save_web_account(account, cache, cache_path)
    apply_token(transport_web_cookie(EP_WEB_TOKEN, 'X-Cloudide-Session', account['session']))
    save_web_account(account, cache, cache_path)


def save_web_account(account, cache, cache_path):
    cache[account['_key']] = {key: account[key] for key in ('session', 'accessToken', 'expiresAt') if account.get(key)}
    if account.get('_officialUid'):
        cache[account['_key']]['officialUid'] = account['_officialUid']
    write_json(cache_path, cache)
    log('✅ 官方网页会话状态已安全保存')


def renew_access(account, cache, cache_path, force=False):
    if not account.get('_web'):
        return exchange(account, cache, cache_path)
    try:
        return install_web_access(account, cache, cache_path)
    except SessionExpired:
        if not account.get('_desktopAccessToken') and not account.get('_desktopRefreshToken'):
            raise
    account['_web'] = False
    account['accessToken'] = account.get('_desktopAccessToken', '')
    account['refreshToken'] = account.get('_desktopRefreshToken', '')
    account['expiresAt'] = account.get('_desktopExpiresAt', 0)
    expires = expiry_seconds(account['expiresAt']) or jwt_exp(account['accessToken'])
    log('网页会话已失效，使用本人显式配置的桌面登录凭据')
    if force or not account['accessToken'] or expires and expires <= time.time():
        return exchange(account, cache, cache_path)


def valid_cookie(value):
    return isinstance(value, str) and bool(re.fullmatch(r'[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]+', value))


def parsed_json(value):
    try:
        return json.loads(value)
    except (ValueError, RecursionError):
        return None


def lines(name):
    return [line for line in os.getenv(name, '').splitlines() if line.strip()]


def legacy_ai_credit_rows():
    rows = []
    for line in lines('AICREDIT_ACCOUNTS'):
        row = parsed_json(line)
        if isinstance(row, dict) and row.get('platform') == 'trae':
            rows.append(dict(row, _legacyCredit=True, excluded=row.get('enabled') is False or row.get('excluded') is True))
    return rows


def legacy_trae_rows():
    rows = []
    for line in lines('TRAE_WORK_ACCOUNTS'):
        row = parsed_json(line)
        rows.append(dict(row, _legacyWork=True) if isinstance(row, dict) else None)
    # Daily and combined WorkBuddy/Trae inputs use a per-line product prefix.
    for variable in ('DAILY_CHECKIN_ACCOUNTS', 'CHECKIN_ACCOUNTS'):
        selected = os.getenv('DAILY_CHECKIN_PRODUCT', '').strip().lower() if variable == 'DAILY_CHECKIN_ACCOUNTS' else ''
        if selected and selected != 'trae':
            continue
        entries = [line.partition('|') for line in lines(variable)]
        if variable == 'DAILY_CHECKIN_ACCOUNTS' and not selected and len({
                prefix.strip().lower() for prefix, bar, _ in entries if bar}) > 1:
            continue
        for product, _, body in entries:
            if product.strip().lower() == 'trae':
                row = parsed_json(body)
                if variable == 'DAILY_CHECKIN_ACCOUNTS' and isinstance(row, dict):
                    row['_dailyRoster'] = True
                if variable == 'CHECKIN_ACCOUNTS' and isinstance(row, dict):
                    row['_legacyDuo'] = True
                rows.append(row)
    rows.extend(legacy_ai_credit_rows())
    for profile in ('AI_IDE_ACCOUNTS', 'AI_CHECKIN_ACCOUNTS'):
        selection = os.getenv(profile.removesuffix('_ACCOUNTS') + '_SERVICES', '').strip().lower()
        if selection and 'trae' not in {part.strip() for part in selection.split(',')}:
            continue
        for line in lines(profile):
            row = parsed_json(line)
            if isinstance(row, dict) and row.get('service') == 'trae':
                rows.append(dict(row, _legacyAiProfile='canonical' if profile == 'AI_IDE_ACCOUNTS' else 'incoming'))
    # Preserve both numbered web spellings. Missing numbers are accepted only when requested.
    if not lines('TRAE_WORK_ACCOUNTS') and not lines('TRAE_SESSION') and not lines('TRAE_SESSIONID'):
        indexes = {int(match[1]) for name in os.environ if (match := re.fullmatch(r'TRAE_SESSION_([1-9]\d{0,3})', name))}
        for index in sorted(indexes):
            if index > 2 and index - 1 not in indexes and not enabled_env('TRAE_WORK_LEGACY_SPARSE'):
                break
            suffix = f'_{index}'
            raw = os.getenv('TRAE_SESSION' + suffix, '').strip()
            if raw:
                rows.append({'session': raw, 'deviceId': os.getenv('TRAE_DEVICE_ID' + suffix, '').strip(), '_legacyWork': True,
                             'sessionDate': os.getenv('TRAE_SESSION_DATE' + suffix, '').strip()})
    return rows


def enabled_env(name):
    return os.getenv(name, '').strip().lower() in ('1', 'true', 'yes', 'on')


def aidaka_milliseconds(name, default, minimum, maximum):
    value = re.match(r'^\s*[+-]?\d+', os.getenv(name, ''))
    if not value:
        return default
    try:
        return max(minimum, min(maximum, int(value[0])))
    except ValueError:
        return default


def aidaka_trae_rows():
    path = os.getenv('AIDAKA_ACCOUNTS_FILE', '').strip()
    if path:
        try:
            fd = os.open(Path(path).expanduser(), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, encoding='utf-8-sig') as handle:
                info = os.fstat(handle.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_size > 1048576:
                    raise ValueError()
                raw = handle.read(1048577)
                if len(raw) > 1048576:
                    raise ValueError()
        except (OSError, ValueError, UnicodeError):
            raise TaskError('AI 打卡机账号文件须为本人所有的 0600 普通 JSONL 文件') from None
    else:
        raw = next((value for name in ('AIDAKA_ACCOUNTS', 'WPS_AIRSCRIPT_ACCOUNTS', 'AIDAKA_CHECKIN_ACCOUNTS')
                    if (value := os.getenv(name, '')).strip()), '')
    entries = []
    for line in raw.removeprefix('\ufeff').splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        prefix, separator, body = line.partition('|')
        product = prefix.strip().lower()
        if not separator or product not in ('ima', 'workbuddy', 'qoder', 'traework'):
            product, body = '', line
        if product and product != 'traework':
            continue
        row = parsed_json(body)
        if not isinstance(row, dict):
            raise TaskError('AI 打卡机账号行需要 JSON 对象，请检查配置')
        if (product or str(row.get('platform') or row.get('app') or '').strip().lower()) != 'traework':
            continue
        channels = [str(row.get(key) or row.get(alias) or '').strip()
                    for key, alias in (('serverchan', 'sct'), ('pushplus', 'pp'), ('qywx', 'wx'))]
        SECRETS.extend(channels)
        entries.append({'accessToken': row.get('token'), 'deviceId': row.get('device_id'),
                        'uid': row.get('uid') or '', '_aidaka': True, '_aidakaChannels': tuple(channels)})
    if not entries:
        raise TaskError('AI 打卡机混合名单中没有 TraeWork（traework）账号')
    return entries


def parse_accounts(session_override=None, storage_override=None, *, aidaka=False, legacy_ai_credit=False):
    if legacy_ai_credit:
        entries = legacy_ai_credit_rows()
        if not entries:
            raise TaskError('原 AI 积分模式需要 AICREDIT_ACCOUNTS 中的 Trae 账号（platform 为 trae）')
    elif aidaka:
        entries = aidaka_trae_rows()
    elif storage_override is not None:
        entries = [{'storagePath': storage_override}]
    elif raw := os.getenv('TRAE_ACCOUNTS', '').strip():
        try:
            if raw.startswith('['):
                entries = json.loads(raw)
                if not isinstance(entries, list):
                    raise ValueError()
            else:
                entries = []
                for line in raw.splitlines():
                    if not line.strip():
                        continue
                    try:
                        entries.append(json.loads(line))
                    except ValueError:
                        entries.append(None)
        except Exception:
            raise TaskError('TRAE_ACCOUNTS 配置格式错误') from None
    else:
        entries = []
        for i in range(1, 10):
            suffix = '' if i == 1 else '_' + str(i)
            access = os.getenv('TRAE_ACCESS_TOKEN' + suffix, '').strip()
            refresh = os.getenv('TRAE_REFRESH_TOKEN' + suffix, '').strip()
            if access or refresh:
                entries.append({'accessToken': access, 'refreshToken': refresh,
                                'deviceId': os.getenv('TRAE_DEVICE_ID' + suffix, ''),
                                'uid': os.getenv('TRAE_UID' + suffix, ''),
                                'name': os.getenv('TRAE_NAME' + suffix, '')})
        if not entries and os.getenv('TRAE_ICUBE_AUTH'):
            entries = [{'icubeAuth': os.getenv('TRAE_ICUBE_AUTH'), 'deviceId': os.getenv('TRAE_DEVICE_ID', '')}]
        if not entries and os.getenv('TRAE_STORAGE_PATH'):
            entries = [{'storagePath': os.getenv('TRAE_STORAGE_PATH')}]
        if not entries and os.getenv('TRAE_AUTH_DIR'):
            if DRY:
                raise TaskError('预演不读取 auth 目录，请用 TRAE_ACCOUNTS 提供占位明文凭据')
            directory = Path(os.environ['TRAE_AUTH_DIR'])
            entries = [{'authPath': str(p)} for p in sorted(directory.glob('auth-*.json'))]
    if session_override or not entries:
        primary = (session_override or os.getenv('TRAE_SESSION', '')).splitlines()
        long_sessions = os.getenv('TRAE_SESSIONID', '').splitlines()
        if primary and long_sessions and len(primary) != len(long_sessions):
            raise TaskError('TRAE_SESSION 和 TRAE_SESSIONID 必须按账号逐行对应')
        for offset in range(max(len(primary), len(long_sessions))):
            suffix = f'_{offset + 1}' if offset else ''
            entries.append({'session': primary[offset].strip() if primary else '',
                            'sessionid': long_sessions[offset].strip() if long_sessions else '',
                            'deviceId': os.getenv('TRAE_DEVICE_ID' + suffix, ''),
                            'sessionDate': os.getenv('TRAE_SESSION_DATE' + suffix, '')})
    if not (aidaka or legacy_ai_credit or session_override or storage_override is not None):
        entries.extend(legacy_trae_rows())
    if not entries and os.getenv('TRAE_TOKEN', '').strip():
        legacy_uids = lines('TRAE_USER_ID')
        for index, line in enumerate(lines('TRAE_TOKEN')):
            token, _, rest = line.strip().partition('#')
            device, _, remark = rest.partition('#')
            token = re.sub(r'^cloud-ide-jwt\s*', '', token.strip(), flags=re.I)
            suffix = f'_{index + 1}' if index else ''
            uid = legacy_uids[index].strip() if index < len(legacy_uids) else ''
            values = {'accessToken': token, 'deviceId': device.strip() or os.getenv('TRAE_DEVICE_ID' + suffix, ''),
                      'name': remark.strip(), 'uid': uid, 'region': os.getenv('TRAE_REGION', 'CN')}
            if legacy_uids or os.getenv('CHECKIN_STATE_FILE') or os.getenv('CHECKIN_REFRESH_STATE'):
                values['_legacyAiProfile'] = ('incoming' if os.getenv('CHECKIN_REFRESH_STATE')
                                              and not os.getenv('CHECKIN_STATE_FILE') else 'canonical')
            entries.append(values)
    if not entries:
        raise TaskError('请配置 TRAE_ACCOUNTS：每行一个账号 JSON 对象')
    accounts = []
    for index, raw_account in enumerate(entries, 1):
        acc = dict(raw_account) if isinstance(raw_account, dict) else {'_error': '账号必须是 JSON 对象'}
        acc.pop('_error', None) if isinstance(raw_account, dict) else None
        if acc.get('authPath') and not DRY:
            try:
                with open(acc['authPath'], encoding='utf-8') as handle:
                    stored = json.load(handle)
                if not isinstance(stored, dict):
                    raise ValueError()
                stored.update(acc)
                acc = stored
            except Exception:
                acc['_error'] = '显式 auth 凭据文件无法读取或格式错误'
        acc['_index'] = index
        aliases = {'accessToken': ('token', 'access_token'), 'refreshToken': ('refresh_token',),
                   'deviceId': ('claimDeviceId', 'realDeviceId', 'device_id'),
                   'deviceKeyPem': ('device_key_pem', 'privateKeyPem', 'devicePrivateKeyPEM'),
                   'devicePubPem': ('device_pub_pem', 'publicKeyPem', 'devicePublicKeyPEM'),
                   'machineId': ('machine_id', 'deviceMachineId'),
                   'uid': ('userId', 'user_id'), 'session': ('X-Cloudide-Session',),
                   'name': ('account_name', 'screenName'), 'expiresAt': ('expires_at',)}
        for canonical, alternatives in aliases.items():
            if not acc.get(canonical):
                acc[canonical] = next((acc[k] for k in alternatives if acc.get(k)), '')
        if acc.get('claimDeviceId'):
            acc['deviceId'] = acc['claimDeviceId']
        if not acc.get('name'):
            acc['name'] = acc.get('screenName', '')
        for field in ('accessToken', 'refreshToken', 'deviceId', 'deviceKeyPem', 'devicePubPem', 'machineId'):
            if not isinstance(acc.get(field, ''), str):
                acc['_error'] = '凭据字段必须是字符串'
                acc[field] = ''
            SECRETS.append(acc.get(field, ''))
        if not (legacy_ai_credit or acc.get('_aidaka')) and not acc['deviceId'] and len(entries) == 1:
            acc['deviceId'] = os.getenv('TRAE_DEVICE_ID', '').strip()
            SECRETS.append(acc['deviceId'])
        for credential in ('session', 'sessionid'):
            value = acc.get(credential, '')
            if value and not valid_cookie(value):
                acc['_error'] = '网页授权字段须为本人单个有效 Cookie 值'
            if isinstance(value, str):
                SECRETS.append(value)
        if acc.get('region') not in (None, '', 'CN', 'cn'):
            acc['_error'] = '现行 Trae Work 签到仅使用中国区官方接口，请核对账号区域'
        if acc.get('session') or acc.get('sessionid'):
            acc['_web'] = True
            for field in ('AccessToken', 'RefreshToken', 'ExpiresAt'):
                acc['_desktop' + field] = acc.get(field[0].lower() + field[1:], '')
            acc['accessToken'] = ''
        seed = ('authPath:' + str(acc['authPath'])) if acc.get('authPath') else next(
            (acc[field] for field in ('sessionid', 'session', 'refreshToken', 'accessToken')
             if isinstance(acc.get(field), str) and acc[field]), str(index))
        acc['_key'] = hashlib.sha256(('uid:' + str(acc['uid']) if acc.get('uid') else 'credential:' + seed).encode()).hexdigest()
        if acc.get('_aidaka') and acc.get('accessToken'):
            credential_key = hashlib.sha256(('credential:' + acc['accessToken']).encode()).hexdigest()
            acc['_aidakaCredentialKey'] = credential_key
        accounts.append(acc)
    only = '' if legacy_ai_credit else os.getenv('TRAE_ONLY', '').strip()
    if only:
        accounts = [a for a in accounts if only in (str(a['_index']), str(a.get('uid', '')), str(a.get('name', '')))]
        if not accounts:
            raise TaskError('TRAE_ONLY 未匹配账号，停止以免误操作其他账号')
    return accounts


def parse_hours(spec):
    result = set()
    for part in spec.replace('，', ',').split(','):
        fields = part.split('-')
        try:
            first, last = int(fields[0]), int(fields[-1])
            if len(fields) > 2 or not 0 <= first <= last <= 23:
                raise ValueError()
            result.update(range(first, last + 1))
        except ValueError:
            raise TaskError('TRAE_PEAK_HOURS 格式错误') from None
    return result


def integer_env(name, default, minimum, maximum):
    try:
        value = int(os.getenv(name, str(default)))
        if not minimum <= value <= maximum:
            raise ValueError()
        return value
    except ValueError:
        raise TaskError(name + ' 数值超出允许范围') from None


def reward_credits(payload):
    """状态或领取响应中可展示的积分：credits 优先，否则 extra_credits；两者不相加。"""
    if not isinstance(payload, dict):
        return None
    credits = payload.get('credits')
    extra = payload.get('extra_credits', payload.get('extraCredits'))
    credits = credits if isinstance(credits, int) and not isinstance(credits, bool) else 0
    extra = extra if isinstance(extra, int) and not isinstance(extra, bool) else 0
    if credits > 0:
        return credits
    if extra > 0:
        return extra
    return None


def claim_points(root):
    """领取成功时可展示积分：points → credits → extra_credits。"""
    if not isinstance(root, dict):
        return None
    for field in ('points', 'credits', 'extra_credits', 'extraCredits'):
        value = root.get(field)
        if numeric(value) and value > 0:
            return value
    return None


def pack_details(root):
    """只展示已通过成功核验的响应中明确有效的权益包，不猜测数值。"""
    packs = root.get('user_entitlement_pack_list') or root.get('userEntitlementPackList')
    if not isinstance(packs, list):
        return []
    rows = []
    for pack in packs:
        if not isinstance(pack, dict):
            continue
        base = pack.get('entitlement_base_info') or pack
        if not isinstance(base, dict):
            continue
        quota = base.get('quota') or base
        consumption = pack.get('usage') or {}
        if not isinstance(quota, dict) or not isinstance(consumption, dict):
            continue
        limit = quota.get('credits_limit', quota.get('creditsLimit'))
        used = consumption.get('credits_amount', consumption.get('creditsAmount'))
        if not numeric(limit) or not numeric(used) or limit < 0 or used < 0:
            continue
        extra = base.get('product_extra') or {}
        extra = extra.get('package_extra') if isinstance(extra, dict) else {}
        label = pack.get('display_desc') or (extra.get('package_name') if isinstance(extra, dict) else '')
        # 权益名称不是账号身份；防止响应反射秘密、手机号及伪造日志。
        label = label if isinstance(label, str) else ''
        for secret in SECRETS:
            if secret:
                label = label.replace(secret, '[已隐藏]')
        label = re.sub(r'(?:\+?86)?1[3-9]\d{9}', '[已隐藏]', label)
        label = re.sub(r'[\x00-\x1f\x7f]', ' ', label)[:120] or '权益包%d' % (len(rows) + 1)
        rows.append({'name': label, 'total': limit, 'used': used, 'remain': round(limit - used, 2)})
    return rows


def balance(acc, cache, cache_path):
    for url, body in ((EP_ENTITLE, {'require_usage': True, 'full_data': True}), (EP_USAGE, {})):
        try:
            status, data = request_account(acc, url, body, cache, cache_path)
            if blocked_by_service(status, data):
                raise ServiceBlocked('积分服务需要验证或暂时限流，当前账号已停止')
            if not checked_success(status, data):
                continue
            root = root_of(data)
            usage = root.get('usage_summary') or root.get('usageSummary') or {}
            if isinstance(usage, dict):
                total, used = usage.get('total_amount'), usage.get('consumed_amount')
                if numeric(total) and numeric(used) and total >= 0 and used >= 0:
                    return {'total': total, 'used': used, 'remain': round(total - used, 2), 'packs': pack_details(root)}
            packs = root.get('user_entitlement_pack_list') or root.get('userEntitlementPackList')
            if isinstance(packs, list) and packs:
                total = used = 0
                for pack in packs:
                    if not isinstance(pack, dict):
                        raise ValueError()
                    base = pack.get('entitlement_base_info') or pack
                    quota = base.get('quota') or base
                    limit = quota.get('credits_limit', quota.get('creditsLimit'))
                    consumption = pack.get('usage') or {}
                    amount = consumption.get('credits_amount', consumption.get('creditsAmount'))
                    if not numeric(limit) or not numeric(amount) or limit < 0 or amount < 0:
                        raise ValueError()
                    total += limit
                    used += amount
                return {'total': total, 'used': used, 'remain': round(total - used, 2), 'packs': pack_details(root)}
        except ServiceBlocked:
            raise
        except (TaskError, ValueError, TypeError, AttributeError):
            log('⚠️ 积分查询未通过核验，尝试同应用备用接口')
    raise TaskError('积分余额查询未获得明确成功及有效数值')


def web_profile(acc, cache, cache_path):
    if not acc.get('accessToken'):
        renew_access(acc, cache, cache_path)
    if not acc.get('_web'):
        log('⏭️ 当前账号使用桌面授权，未查询网页资料')
        return
    base_headers = {'Referer': 'https://www.trae.cn/', 'Content-Type': 'application/json',
                    'User-Agent': 'TraeCheckin/1.0'}
    token = acc['accessToken']
    headers = {**base_headers, 'Authorization': 'Cloud-IDE-JWT ' + token,
               'Cookie': 'X-Cloudide-Session=' + acc['session'], 'Origin': 'https://www.trae.cn'}
    for attempt in (0, 1):
        if attempt:
            headers = {**base_headers, 'X-Cloudide-Token': token, 'X-User-Region': 'cn'}
        status, data = http(EP_WEB_USER, headers, {})
        if blocked_by_service(status, data):
            raise ServiceBlocked('官方网页资料要求验证或限流，停止当前账号')
        if status != 401:
            break
    result = data.get('Result')
    metadata = data.get('ResponseMetadata')
    if (status == 200 and isinstance(result, dict) and ('code' not in data or code_of(data) == 0)
            and not (isinstance(metadata, dict) and metadata.get('Error'))):
        observe_uid(acc, result)
        identity(result)
        log('✅ 已确认本人 Trae 网页资料')
    else:
        log('⚠️ 官方资料暂无法确认')


def web_entitlements(acc, cache, cache_path):
    status, data = request_account(acc, EP_WEB_USAGE, {}, cache, cache_path)
    if blocked_by_service(status, data):
        raise ServiceBlocked('官方网页权益包要求验证或限流，停止当前账号')
    if not checked_success(status, data):
        log('⚠️ 官方网页权益包暂无法核验，已保留账户余额')
        return
    groups = {0: 0.0, 1: 0.0}
    received_today = 0.0
    day = datetime.datetime.now(BJ).strftime('%Y%m%d')
    packets = root_of(data).get('user_entitlement_pack_list')
    if not isinstance(packets, list):
        log('⚠️ 官方回执未提供网页权益包列表')
        return
    verified = 0
    for packet in packets:
        if not isinstance(packet, dict):
            continue
        base = packet.get('entitlement_base_info')
        use = packet.get('usage')
        if not isinstance(base, dict) or not isinstance(use, dict):
            continue
        choices = [base.get('quota')]
        extra = base.get('product_extra')
        if isinstance(extra, dict):
            for key in ('package_extra', 'subscription_extra'):
                if isinstance(extra.get(key), dict):
                    choices.append(extra[key].get('quota'))
        limit = next((quota['credits_limit'] for quota in choices if isinstance(quota, dict)
                      and numeric(quota.get('credits_limit')) and quota['credits_limit'] >= 0), None)
        used = use.get('credits_amount')
        group = base.get('available_endpoint')
        if limit is None or not numeric(used) or used < 0 or type(group) is not int or group not in groups:
            continue
        verified += 1
        groups[group] += max(limit - used, 0)
        if group == 0 and str(base.get('entitlement_id', '')).startswith(f'checkin_{day}_'):
            received_today += limit
    if verified:
        log(f'网页权益包：通用 {groups[0]:.2f}，Work 专属 {groups[1]:.2f}，今日签到入账 {received_today:.2f}')
    else:
        log('⚠️ 官网未返回可核验的网页权益包数值')


def notification_enabled(aidaka=False):
    switch = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    if switch in DISABLED:
        return False
    if switch in ('1', 'true', 'yes', 'on'):
        return True
    # 任务没有提供默认入选名单，auto 不擅自向所有用户发送通知。
    selectors = re.split(r'[,;\s]+', os.getenv('QINGLONG_NOTIFY_SCRIPTS', '').strip())
    path = Path(__file__).resolve()
    names = {'71de90498a3a6ded', path.name, 'trae_checkin.py', 'scripts/trae_checkin.py',
             '14ad185aa4ba68dc', 'server_checkin.js', 'scripts/server_checkin.js',
             '6668281a78cdb694', 'daily_checkin.js', 'scripts/daily_checkin.js',
             'ed929736b882170c', 'task_ed929736.py', 'scripts/task_ed929736.py',
             '0120c7e102d3266a', 'task_0120c7e1.py', 'scripts/task_0120c7e1.py'}
    if aidaka:
        names = {'ea3ec6764f1fef21', 'wps_airscript.js', 'scripts/wps_airscript.js'}
        return any(selector and fnmatch.fnmatchcase(name, selector) for selector in selectors for name in names)
    for root in (Path('/ql/data/scripts'), Path('/ql/scripts'), Path.cwd()):
        try:
            names.add(path.relative_to(root).as_posix())
        except ValueError:
            pass
    if 'scripts' in path.parts:
        names.add(Path(*path.parts[path.parts.index('scripts') + 1:]).as_posix())
    return any(selector and fnmatch.fnmatchcase(name, selector)
               for selector in selectors for name in names)


def notification(body, offline=False, aidaka=False):
    if not notification_enabled(aidaka):
        return '已关闭'
    directory = os.getenv('QINGLONG_NOTIFY_DIR', '')
    paths = ([Path(directory) / 'notify.py'] if directory else []) + [Path('/ql/data/scripts/notify.py'), Path('/ql/scripts/notify.py')]
    py_path = next((p for p in paths if p.is_file()), None)
    # 在子进程中导入，限制时长并截获第三方日志，绝不改变业务退出码。
    program = '''import importlib.util, json, os, sys
v=json.loads(sys.stdin.read())
sys.dont_write_bytecode=True
sys.path.insert(0,v['scriptDir'])
if v['dryRun']:
 # 审计钩子覆盖 socket、间接子进程及文件变更，不能仅拦截 urlopen。
 def guard(event,args):
  if (event.startswith(('socket.','subprocess.','ctypes.'))
      or event in ('os.system','os.fork','os.forkpty','os.posix_spawn','os.exec',
                   'os.spawn','os.startfile','os.startfile/2','pty.spawn',
                   'os.remove','os.rename','os.rmdir','os.mkdir','os.chmod',
                   'os.chown','os.truncate','os.link','os.symlink','os.utime',
                   'os.setxattr','os.removexattr')):
   raise RuntimeError('dry-run side effects disabled')
  if event=='open':
   mode=args[1]; flags=args[2]
   writing=isinstance(mode,str) and any(c in mode for c in 'wax+')
   writing=writing or (isinstance(flags,int) and bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND)))
   if writing:
    raise RuntimeError('dry-run file writes disabled')
 sys.addaudithook(guard)
if v['path']:
 s=importlib.util.spec_from_file_location('qinglong_notify', v['path']); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
else:
 import notify as m
m.send(v['title'], v['body'])
'''
    offline = DRY or offline
    payload = {'dryRun': offline, 'path': str(py_path.resolve()) if py_path else '',
               'scriptDir': str(Path(__file__).resolve().parent),
               'title': 'Trae 每日签到与积分查询', 'body': body}
    try:
        result = subprocess.run([sys.executable, '-c', program], input=json.dumps(payload), text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20, env=notification_environment())
        if result.returncode == 0:
            return '已提交断网摘要' if offline and not DRY else '已发送'
    except Exception:
        pass
    if DRY:
        log('⚠️ 已尝试向青龙通知器提交预演摘要；断网保护禁止网络投递')
        return '预演摘要提交；网络投递已阻止或通知器不可用'
    js_paths = ([Path(directory) / 'sendNotify.js'] if directory else []) + [Path('/ql/data/scripts/sendNotify.js'), Path('/ql/scripts/sendNotify.js')]
    js_path = next((p for p in js_paths if p.is_file()), None)
    if js_path:
        program_js = "const fs=require('fs');const p=JSON.parse(fs.readFileSync(0,'utf8'));Promise.resolve(require(p.path).sendNotify(p.title,p.body)).catch(()=>{process.exitCode=1});"
        payload['path'] = str(js_path)
        try:
            result = subprocess.run(['node', '-e', program_js], input=json.dumps(payload), text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20, env=notification_environment())
            if result.returncode == 0:
                return '已提交断网摘要' if offline and not DRY else '已发送'
        except Exception:
            pass
    log('⚠️ 青龙通知不可用或发送失败，保留业务退出码')
    return '不可用或失败'


def notification_environment():
    credentials = {'AI_IDE_ACCOUNTS', 'AI_CHECKIN_ACCOUNTS', 'AICREDIT_ACCOUNTS',
                   'CHECKIN_ACCOUNTS', 'DAILY_CHECKIN_ACCOUNTS', 'AIDAKA_ACCOUNTS', 'AIDAKA_ACCOUNTS_FILE',
                   'WPS_AIRSCRIPT_ACCOUNTS', 'AIDAKA_CHECKIN_ACCOUNTS'}
    return {key: value for key, value in os.environ.items() if not key.startswith('TRAE_') and key not in credentials}


def legacy_channel(kind, address, title, body):
    url = urllib.parse.urlsplit(address)
    if url.scheme != 'https' or not url.hostname or url.username or url.password or url.fragment:
        return False
    if kind == '飞书':
        if (url.hostname not in ('open.feishu.cn', 'open.larksuite.com') or url.port is not None
                or url.query or not re.fullmatch(r'/open-apis/bot/(?:v2/)?hook/[\w-]+', url.path)):
            return False
        status, data = http(address, {'Content-Type': 'application/json'},
                            {'msg_type': 'text', 'content': {'text': f'{title}\n{body}'}}, 8)
        codes = [data[key] for key in ('code', 'StatusCode') if key in data]
        return 200 <= status < 300 and bool(codes) and all(code in (0, '0') for code in codes)
    if kind == 'Bark':
        if url.query or not url.path.rstrip('/'):
            return False
        quote = urllib.parse.quote
        path = f"{url.path.rstrip('/')}/{quote(title, safe='')}/{quote(body, safe='')}"
        status, data = http(urllib.parse.urlunsplit(url._replace(path=path)), {'Accept': 'application/json'},
                            None, 8, method='GET')
        return 200 <= status < 300 and data.get('code') in (200, '200')
    token = urllib.parse.parse_qs(url.query, keep_blank_values=True)
    if (url.hostname != 'oapi.dingtalk.com' or url.port is not None or url.path != '/robot/send'
            or set(token) != {'access_token'} or len(token['access_token']) != 1 or not token['access_token'][0]):
        return False
    params = {'access_token': token['access_token'][0]}
    secret = os.getenv('DINGTALK_SECRET', '').strip()
    if secret:
        timestamp = str(time.time_ns() // 1_000_000)
        signature = hmac.new(secret.encode(), f'{timestamp}\n{secret}'.encode(), hashlib.sha256).digest()
        params.update(timestamp=timestamp, sign=base64.b64encode(signature).decode())
    content = {'msgtype': 'markdown', 'markdown': {'title': title, 'text': body}}
    status, data = http(urllib.parse.urlunsplit(url._replace(query=urllib.parse.urlencode(params))),
                        {'Content-Type': 'application/json'}, content, 8)
    return 200 <= status < 300 and data.get('errcode') in (0, '0')


def direct_push(body):
    if DRY or not notification_enabled():
        return
    for kind, setting in (('飞书', 'FEISHU_WEBHOOK'), ('Bark', 'BARK_URL'), ('钉钉', 'DINGTALK_WEBHOOK')):
        if address := os.getenv(setting, '').strip():
            try:
                delivered = legacy_channel(kind, address, 'Trae 每日签到与积分查询', body)
            except (TaskError, ValueError, TypeError):
                delivered = False
            log(f'{kind}通知' + ('已送达' if delivered else '投递失败'))
    key = os.getenv('QYWX_TOKEN') or os.getenv('WECHAT_WEBHOOK')
    if key:
        # 完整 webhook 仅提取 key，主机固定，避免凭据被转发。
        try:
            if 'key=' in key:
                key = urllib.parse.parse_qs(urllib.parse.urlsplit(key).query).get('key', [''])[0]
            if not key.strip():
                raise ValueError('缺少企业微信通知密钥')
            from urllib.parse import quote
            status, data = http('https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=' + quote(key, safe=''),
                                {'Content-Type': 'application/json'}, {'msgtype': 'text', 'text': {'content': body}}, 8)
            log('企业微信通知：' + ('已发送' if 200 <= status < 300 and data.get('errcode') == 0 else '失败'))
        except Exception:
            log('企业微信通知：失败')
    app_token = os.getenv('WXPUSHER_APP_TOKEN', '').strip()
    recipient = os.getenv('WXPUSHER_UID', '').strip()
    if app_token or recipient:
        if not app_token or not recipient:
            log('WxPusher 通知：配置不完整，保留业务退出码')
        else:
            try:
                status, data = http('https://wxpusher.zjiecode.com/api/send/message',
                                    {'Content-Type': 'application/json'},
                                    {'appToken': app_token, 'uids': [recipient], 'topicIds': [],
                                     'summary': 'Trae 每日签到与积分查询', 'content': body,
                                     'contentType': 1, 'verifyPay': False}, 8)
                log('WxPusher 通知：' + ('已发送' if 200 <= status < 300 and data.get('code') == 1000 else '失败'))
            except Exception:
                log('WxPusher 通知：失败，保留业务退出码')
    token = (os.getenv('PLUSPLUS_TOKEN') or os.getenv('PLUSHPLUS_TOKEN') or os.getenv('PUSHPLUS_TOKEN') or '').strip()
    if token:
        try:
            status, data = http('https://www.pushplus.plus/send', {'Content-Type': 'application/json'},
                                {'token': token, 'title': 'Trae 每日签到与积分查询', 'content': body}, 8)
            log('PushPlus 通知：' + ('已发送' if 200 <= status < 300 and data.get('code') == 200 else '失败'))
        except Exception:
            log('PushPlus 通知：失败')


def aidaka_account_push(rows, footer):
    if DRY or not notification_enabled(aidaka=True):
        return
    title = 'TraeWork 每日签到'
    routes = {}
    for account, status, message in rows:
        for channel, value in enumerate(account.get('_aidakaChannels', ())):
            if value:
                routes.setdefault((channel, value), []).append(f'账号 {account["_index"]}：{status}，{message}')
    for (channel, value), messages in routes.items():
        name = ('Server酱', 'PushPlus', '企业微信')[channel]
        text = '\n'.join([*messages, footer])
        delivered = False
        try:
            if channel == 0 and re.fullmatch(r'[A-Za-z0-9_-]{1,128}', value):
                url = 'https://sctapi.ftqq.com/' + value + '.send'
                payload, expected = {'title': title, 'desp': text}, ('code', 0)
            elif channel == 1 and re.fullmatch(r'[A-Za-z0-9_-]{1,128}', value):
                url = 'https://www.pushplus.plus/send'
                payload, expected = {'token': value, 'title': title, 'content': text}, ('code', 200)
            elif channel == 2:
                hook = urllib.parse.urlsplit(value)
                query = urllib.parse.parse_qs(hook.query, strict_parsing=True)
                key = query.get('key', [''])
                if (hook.scheme != 'https' or hook.netloc != 'qyapi.weixin.qq.com' or hook.fragment
                        or hook.path != '/cgi-bin/webhook/send' or len(query) != 1 or len(key) != 1
                        or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', key[0])):
                    raise ValueError()
                url = 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?' + urllib.parse.urlencode({'key': key[0]})
                payload, expected = {'msgtype': 'text', 'text': {'content': title + '\n' + text}}, ('errcode', 0)
            else:
                raise ValueError()
            code, response = http(url, {'Content-Type': 'application/json'}, payload, 8)
            delivered = 200 <= code < 300 and response.get(expected[0]) in (expected[1], str(expected[1]))
        except (TaskError, TypeError, ValueError):
            pass
        log(name + ('通知已发送' if delivered else '通知失败'))


class AccountRun:
    def __init__(self, number):
        self.number = number
        self.started = time.monotonic()
        self.counts = {'success': 0, 'alreadyComplete': 0, 'skipped': 0, 'failure': 0}
        self.stage_number = 0
        self.claimed = False
        self.awarded = None

    def stage(self, name, action, *, simulated=False):
        self.stage_number += 1
        log('账号%d · 阶段%d：%s' % (self.number, self.stage_number, name))
        started = time.monotonic()
        try:
            result = action()
        except Exception:
            self.counts['failure'] += 1
            log('❌ 阶段失败，耗时 %.2f 秒' % (time.monotonic() - started))
            raise
        self.counts['skipped' if simulated else 'success'] += 1
        log(('⏭️ 断网时未执行' if simulated else '✅ 阶段完成') + '，耗时 %.2f 秒' % (time.monotonic() - started))
        return result


def query_checkin_status(acc, cache, cache_path, state, state_path, options, record_cooldown):
    status, data = request_account(acc, EP_STATUS, {'req_source': 2 if acc.get('_aidaka') else 1}, cache, cache_path)
    if status in RATE_HTTP_CODES or blocked_by_service(status, data):
        if record_cooldown:
            state['cooldown'][acc['_key']] = time.time() + options['cooldown'] * 60
            write_json(state_path, state)
        raise ServiceBlocked('状态服务暂不可用或要求验证，已记录冷却' if record_cooldown
                             else '状态服务暂不可用或要求验证，当前账号已停止')
    if code_of(data) == 9004:
        raise TaskError('签到状态返回 9004：请核对同账号真实 x-device-id，不是今日已签')
    bare_status = (acc.get('_aidaka') and status == 200 and 'code' not in data
                   and type(data.get('checked_in')) is bool and not data.get('error') and data.get('success') is not False)
    if not checked_success(status, data) and not bare_status:
        raise TaskError('签到状态查询未确认成功，不发送领取请求')
    if bare_status:
        observe_uid(acc, data)
        identity(data)
    root = root_of(data)
    checked = root.get('checked_in', root.get('checkedIn'))
    enabled = root.get('enable')
    if enabled is None and (acc.get('_legacyDuo') or acc.get('_aidaka')) and type(checked) is bool:
        enabled = True
    if not isinstance(checked, bool) or not isinstance(enabled, bool):
        raise TaskError('签到状态缺少明确 checked_in 和 enable 布尔字段')
    shown = reward_credits(root) or reward_credits(data)
    device_checked = root.get('did_checked_in', data.get('did_checked_in'))
    device_status = ('，本设备今日已签=%s' % ('是' if device_checked else '否')
                     if isinstance(device_checked, bool) else '')
    log('签到状态：今日已签=%s，开放=%s%s' % (
        '是' if checked else '否', '是' if enabled else '否',
        device_status + (('，状态积分 %s' % shown) if shown is not None else '')))
    return checked, enabled


def run_account(acc, run, task, cache, cache_path, state, state_path, options):
    def validate():
        if acc.get('_error'):
            raise TaskError(acc['_error'])
        if task == 'doctor' and not DRY and (acc.get('icubeAuth') or acc.get('storagePath')):
            load_explicit_credentials(acc, check_device=True)
            if not acc.get('accessToken') and not acc.get('refreshToken'):
                raise TaskError('显式桌面存储没有可用令牌字段')
        elif not acc.get('_web') and not acc.get('accessToken') and not acc.get('refreshToken'):
            if DRY and (acc.get('icubeAuth') or acc.get('storagePath') or acc.get('authPath')):
                raise TaskError('预演请提供占位明文凭据，不读取桌面凭据')
            load_explicit_credentials(acc)
        if not acc.get('_web') and not acc.get('accessToken') and not acc.get('refreshToken'):
            raise TaskError('该账号缺少 accessToken 或 refreshToken')
        device_pattern = r'[A-Za-z0-9._-]{1,128}' if acc.get('_aidaka') else r'\d{12,20}'
        if not re.fullmatch(device_pattern, acc.get('deviceId', '')):
            expected = 'device_id' if acc.get('_aidaka') else 'deviceId（12 至 20 位数字）'
            raise TaskError('缺少同账号官方客户端真实 ' + expected)
        if acc.get('_aidaka') and not re.fullmatch(r'[A-Za-z0-9._~+/-]+=*', acc.get('accessToken', '')):
            raise TaskError('AI 打卡机 TraeWork 需要本人有效的单行访问令牌')
        if acc.get('accessToken') and acc.get('accessToken') == acc.get('refreshToken'):
            raise TaskError('accessToken 与 refreshToken 不应相同')
        if task == 'refresh' and not acc.get('_web') and not acc.get('refreshToken'):
            raise TaskError('refresh 动作需要同账号 refreshToken；仅有 accessToken 无法刷新')
    run.stage('配置核验', validate)
    if acc.get('_web') and (date := acc.get('sessionDate')):
        try:
            session_date = datetime.date.fromisoformat(date) if re.fullmatch(r'\d{4}-\d{2}-\d{2}', date) else None
        except (TypeError, ValueError):
            session_date = None
        today = datetime.datetime.now(BJ).date()
        if not session_date or session_date > today:
            log('⚠️ 未能依据网页会话日期估算有效期')
        else:
            left = 13 - (today - session_date).days
            if left <= 0:
                log('⚠️ 网页会话估计可能已过期，请重新登录获取新会话')
            elif left <= 3:
                log(f'⚠️ 网页会话估计还有 {left} 天，请准备更新')
            else:
                log(f'网页会话估计还有 {left} 天')
    if DRY:
        if acc.get('_web'):
            web_plan = {'checkin': '按需领取后复查', 'refresh': '只刷新凭据', 'status': '查询签到状态及余额',
                        'doctor': '只核验本地配置',
                        'credits': '只查询余额'}
            log('网页预演：本账号会话换令牌、可选长效 Cookie 续期；保留真实设备号；' + web_plan[task])
        plan = {'credits': '查询积分', 'status': '仅查询签到状态和余额、不领取',
                'refresh': '仅刷新凭据并安全保存，不签到、不查询余额',
                'doctor': '只核验本地凭据和设备号，不联网或保存'}
        default = '查询中国区签到状态、按需领取并回读' if acc.get('_aidaka') else '查询状态、按需签到、查询余额'
        run.stage('断网预演', lambda: log('DRY_RUN_OK：配置有效；计划' + plan.get(task, default) + '，未发送请求或写入文件'),
                  simulated=True)
        return 'dry-run'
    if task == 'doctor':
        def diagnose():
            token = acc.get('accessToken', '')
            if token and (len(token) > 4096 or not re.fullmatch(r'[A-Za-z0-9._~+/-]+=*', token)):
                raise TaskError('桌面访问令牌格式错误，请从本人客户端重新获取')
            expires = jwt_exp(token) or expiry_seconds(acc.get('expiresAt'))
            if expires and expires <= time.time():
                if not (acc.get('refreshToken') or acc.get('_web')):
                    raise TaskError('访问令牌已过期且无续期来源，请更新凭据')
                log('⚠️ 访问令牌已过期，配置了可尝试的续期来源')
            log('本地自检通过：凭据结构和设备号有效，服务端有效期及账号绑定未联网验证')
        run.stage('凭据与设备本地自检', diagnose)
        return 'success'
    if task == 'checkin' and not options.get('no_delay') and os.getenv('RANDOM_SIGNIN', 'false').strip().lower() not in DISABLED:
        delay = random.randint(0, integer_env('MAX_RANDOM_DELAY', 3600, 0, 86400))
        if delay:
            def wait_random():
                remaining = delay
                while remaining:
                    log('兼容随机等待：剩余 %d 秒' % remaining)
                    step = min(30, remaining)
                    time.sleep(step)
                    remaining -= step
            run.stage('显式随机错峰', wait_random)
    expires = jwt_exp(acc.get('accessToken', ''))
    if expires:
        days = math.floor((expires - time.time()) / 86400)
        log('令牌有效期：' + ('已过期，将按原有续期链处理' if days < 0 else '剩余约 %d 天' % days))
    saved = {} if acc.get('_aidaka') else cache.get(acc['_key'], {})
    if not saved and acc.get('_legacyAiProfile'):
        run.stage('检查旧 AI 私有登录缓存', lambda: load_old_ai_session(acc))
    if acc.get('_duoSave'):
        saved = acc.get('_duoSaved') or {}
    if isinstance(saved, dict):
        if acc.get('_web'):
            for field in ('session', 'accessToken', 'expiresAt'):
                if saved.get(field):
                    acc[field] = saved[field]
            SECRETS.extend([acc.get('session', ''), acc.get('accessToken', '')])
        elif saved.get('accessToken') and saved.get('refreshToken'):
            acc['accessToken'] = saved['accessToken']
            acc['refreshToken'] = saved['refreshToken']
            acc['expiresAt'] = saved.get('expiresAt', 0)
            SECRETS.extend([acc['accessToken'], acc['refreshToken']])
        if isinstance(saved.get('officialUid'), str):
            acc['_officialUid'] = saved['officialUid']
    key = acc['_key']
    if task == 'refresh':
        run.stage('显式刷新凭据并安全保存', lambda: renew_access(acc, cache, cache_path, force=True))
        return 'success'
    if acc.get('_web') and enabled_env('TRAE_WORK_WEB_PROFILE'):
        run.stage('查询本人网页资料', lambda: web_profile(acc, cache, cache_path))
    before_balance = None
    if task == 'status':
        checked_status, _ = run.stage('仅查询签到状态（不领取）', lambda: query_checkin_status(
            acc, cache, cache_path, state, state_path, options, False))
        if acc.get('_aidaka') or acc.get('_legacyDuo') or acc.get('_legacyCredit') and not checked_status:
            return 'success'
    if task == 'checkin':
        if state['done'].get(key) is True:
            run.counts['alreadyComplete'] += 1
            log('☑️ 当天已核验签到，零请求复用完成状态')
            return 'already-complete'
        if float(state['cooldown'].get(key, 0)) > time.time():
            run.counts['failure'] += 1
            log('❌ 账号限流冷却中，未完成；等待后续定时重试')
            return 'failure'
        def query_status():
            return query_checkin_status(acc, cache, cache_path, state, state_path, options, True)
        checked, enabled = run.stage('查询签到状态', query_status)
        identity_key = acc.get('_officialUid') or str(acc.get('uid', '')).strip() or key
        if checked:
            options['seen'].add(identity_key)
            run.counts['alreadyComplete'] += 1
        elif identity_key in options['seen']:
            run.counts['alreadyComplete'] += 1
            log('☑️ 同一账号的签到动作已核验，本轮无重复领取')
            return 'already-complete'
        elif identity_key in options['attempted']:
            raise TaskError('同账号本轮已提交领取，先在官方页面核对结果')
        elif not enabled:
            raise TaskError('官方接口明确未开放签到，不发送领取请求')
        else:
            if acc.get('_legacyCredit') or acc.get('_legacyWork') and enabled_env('TRAE_WORK_BALANCE'):
                before_balance = run.stage('查询领取前余额', lambda: balance(acc, cache, cache_path))
            def claim():
                run.claimed = True
                options['attempted'].add(identity_key)
                status, data = request_account(acc, EP_CLAIM, {'req_source': 2 if acc.get('_aidaka') else 1}, cache, cache_path, False)
                code = code_of(data)
                if status in RATE_HTTP_CODES or blocked_by_service(status, data):
                    state['cooldown'][key] = time.time() + options['cooldown'] * 60
                    write_json(state_path, state)
                    raise ServiceBlocked('领取受服务限制，已记录冷却，当前账号已停止')
                if code == 9004:
                    raise TaskError('请核对来自本人官方客户端的同账号设备号')
                if not 200 <= status < 300 or code not in (0, 9095):
                    if expired_auth(status, data) and enabled_env('TRAE_WORK_REFRESH_ON_CLAIM_AUTH'):
                        renew_access(acc, cache, cache_path, True)
                        raise TaskError('已续期本人凭据；下次运行检查领取状态')
                    raise TaskError('领取接口未确认业务成功')
                confirmed, _ = query_status()
                if not confirmed:
                    for _ in range(max(options['status_rechecks'], int(bool(acc.get('_legacyCredit'))))):
                        time.sleep(2)
                        confirmed, _ = query_status()
                        if confirmed:
                            break
                if not confirmed:
                    raise TaskError('官方回读未确认今日签到')
                if code == 9095:
                    run.counts['alreadyComplete'] += 1
                    log('☑️ 官方回读确认此账号已签到')
                else:
                    run.awarded = claim_points(root_of(data))
                    log('✅ 官方回读确认今日已签' + ('，领取积分 %s' % run.awarded if run.awarded is not None else ''))
            run.stage('按需领取签到积分', claim)
            options['seen'].add(identity_key)
        state['done'][key] = True
        state['cooldown'].pop(key, None)
        write_json(state_path, state)
    if acc.get('_aidaka'):
        return 'success'
    if task != 'credits' and acc.get('_legacyWork') and not enabled_env('TRAE_WORK_BALANCE'):
        log('⏭️ 沿用旧任务配置，未开启余额核对')
        run.counts['skipped'] += 1
        return 'success'
    values = run.stage('查询真实积分余额', lambda: balance(acc, cache, cache_path))
    if before_balance is not None:
        growth = round(values['remain'] - before_balance['remain'], 2)
        log(f'领取前后余额差额 {growth:.2f}')
        if numeric(run.awarded) and growth < run.awarded:
            log('⚠️ 账户余额暂未体现全部确认奖励')
        if acc.get('_legacyCredit') and growth > 0:
            log(f'本次新增积分（已回读余额） {growth:.2f}')
    log('积分：总额 %s，已用 %s，剩余 %s' % (values['total'], values['used'], values['remain']))
    for row in values.get('packs', []):
        log('权益包 %s：总额 %s，已用 %s，剩余 %s' % (row['name'], row['total'], row['used'], row['remain']))
    if acc.get('_web') and enabled_env('TRAE_WORK_BALANCE'):
        run.stage('查询网页权益包明细', lambda: web_entitlements(acc, cache, cache_path))
    return 'success'

SALT_A = bytes([82, 9, 106, 213, 48, 54, 165, 56, 191, 64, 163, 158, 129, 243, 215, 251,
                124, 227, 57, 130, 155, 47, 255, 135, 52, 142, 67, 68, 196, 222, 233, 203,
                84, 123, 148, 50, 166, 194, 35, 61, 238, 76, 149, 11, 66, 250, 195, 78,
                8, 46, 161, 102, 40, 217, 36, 178, 118, 91, 162, 73, 109, 139, 209, 37])
SALT_B = bytes([31, 221, 168, 51, 136, 7, 199, 49, 177, 18, 16, 89, 39, 128, 236, 95,
                96, 81, 127, 169, 25, 181, 74, 13, 45, 229, 122, 159, 147, 201, 156, 239,
                160, 224, 59, 77, 174, 42, 245, 176, 200, 235, 187, 60, 131, 83, 153, 97,
                23, 43, 4, 126, 186, 119, 214, 38, 225, 105, 20, 99, 85, 33, 12, 125])
SALT_C = bytes([191, 192, 216, 250, 122, 246, 220, 97, 31, 254, 98, 27, 8, 72, 71, 176,
                135, 99, 96, 18, 127, 101, 203, 104, 211, 102, 191, 125, 37, 72, 150, 156,
                51, 229, 121, 35, 17, 153, 141, 177, 110, 131, 150, 128, 172, 255, 254, 6,
                18, 140, 55, 62, 236, 249, 135, 64, 135, 12, 117, 4, 89, 149, 168, 209])
SALT_D = bytes([246, 204, 26, 232, 232, 70, 129, 109, 223, 146, 169, 242, 23, 241, 105, 145,
                50, 196, 165, 42, 254, 120, 3, 54, 244, 207, 209, 85, 53, 6, 138, 106,
                175, 148, 31, 204, 186, 186, 165, 182, 87, 142, 49, 10, 39, 110, 26, 154,
                86, 56, 173, 125, 18, 64, 198, 225, 99, 99, 83, 82, 191, 134, 76, 170])
SALT_AES = bytes(a ^ b for a, b in zip(SALT_A, SALT_B))
SALT_AES_PRIVATE = bytes(a ^ b for a, b in zip(SALT_C, SALT_D))
STORAGE_KEY = 'iCubeAuthInfo://icube.cloudide'


def enc_type_of(header):
    if header[0:6] == bytes([0x74, 0x63, 0x05, 0x10, 0x00, 0x00]):
        return 'AES'
    if header[0:6] == bytes([18, 57, 32, 32, 2, 3]):
        return 'AES_PRIVATE'
    return 'UNKNOWN'


def key_iv_of(random_bytes, enc_type):
    salt = SALT_AES_PRIVATE if enc_type == 'AES_PRIVATE' else SALT_AES
    final_hash = hashlib.sha512(hashlib.sha512(random_bytes).digest() + salt).digest()
    return final_hash[0:16], final_hash[16:32]


# AES-128-CBC 标准库备用实现，来源见文件头。
_SBOX = [
    0x63, 0x7C, 0x77, 0x7B, 0xF2, 0x6B, 0x6F, 0xC5, 0x30, 0x01, 0x67, 0x2B, 0xFE, 0xD7, 0xAB, 0x76,
    0xCA, 0x82, 0xC9, 0x7D, 0xFA, 0x59, 0x47, 0xF0, 0xAD, 0xD4, 0xA2, 0xAF, 0x9C, 0xA4, 0x72, 0xC0,
    0xB7, 0xFD, 0x93, 0x26, 0x36, 0x3F, 0xF7, 0xCC, 0x34, 0xA5, 0xE5, 0xF1, 0x71, 0xD8, 0x31, 0x15,
    0x04, 0xC7, 0x23, 0xC3, 0x18, 0x96, 0x05, 0x9A, 0x07, 0x12, 0x80, 0xE2, 0xEB, 0x27, 0xB2, 0x75,
    0x09, 0x83, 0x2C, 0x1A, 0x1B, 0x6E, 0x5A, 0xA0, 0x52, 0x3B, 0xD6, 0xB3, 0x29, 0xE3, 0x2F, 0x84,
    0x53, 0xD1, 0x00, 0xED, 0x20, 0xFC, 0xB1, 0x5B, 0x6A, 0xCB, 0xBE, 0x39, 0x4A, 0x4C, 0x58, 0xCF,
    0xD0, 0xEF, 0xAA, 0xFB, 0x43, 0x4D, 0x33, 0x85, 0x45, 0xF9, 0x02, 0x7F, 0x50, 0x3C, 0x9F, 0xA8,
    0x51, 0xA3, 0x40, 0x8F, 0x92, 0x9D, 0x38, 0xF5, 0xBC, 0xB6, 0xDA, 0x21, 0x10, 0xFF, 0xF3, 0xD2,
    0xCD, 0x0C, 0x13, 0xEC, 0x5F, 0x97, 0x44, 0x17, 0xC4, 0xA7, 0x7E, 0x3D, 0x64, 0x5D, 0x19, 0x73,
    0x60, 0x81, 0x4F, 0xDC, 0x22, 0x2A, 0x90, 0x88, 0x46, 0xEE, 0xB8, 0x14, 0xDE, 0x5E, 0x0B, 0xDB,
    0xE0, 0x32, 0x3A, 0x0A, 0x49, 0x06, 0x24, 0x5C, 0xC2, 0xD3, 0xAC, 0x62, 0x91, 0x95, 0xE4, 0x79,
    0xE7, 0xC8, 0x37, 0x6D, 0x8D, 0xD5, 0x4E, 0xA9, 0x6C, 0x56, 0xF4, 0xEA, 0x65, 0x7A, 0xAE, 0x08,
    0xBA, 0x78, 0x25, 0x2E, 0x1C, 0xA6, 0xB4, 0xC6, 0xE8, 0xDD, 0x74, 0x1F, 0x4B, 0xBD, 0x8B, 0x8A,
    0x70, 0x3E, 0xB5, 0x66, 0x48, 0x03, 0xF6, 0x0E, 0x61, 0x35, 0x57, 0xB9, 0x86, 0xC1, 0x1D, 0x9E,
    0xE1, 0xF8, 0x98, 0x11, 0x69, 0xD9, 0x8E, 0x94, 0x9B, 0x1E, 0x87, 0xE9, 0xCE, 0x55, 0x28, 0xDF,
    0x8C, 0xA1, 0x89, 0x0D, 0xBF, 0xE6, 0x42, 0x68, 0x41, 0x99, 0x2D, 0x0F, 0xB0, 0x54, 0xBB, 0x16,
]
_INV_SBOX = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i


def _xtime(value: int) -> int:
    return ((value << 1) ^ 0x1B) & 0xFF if value & 0x80 else value << 1


def _mul(left: int, right: int) -> int:
    result = 0
    for _ in range(8):
        if right & 1:
            result ^= left
        left = _xtime(left)
        right >>= 1
    return result


def _expand_aes128_key(key: bytes) -> list[list[int]]:
    words = [list(key[offset:offset + 4]) for offset in range(0, 16, 4)]
    rcon = 1
    for i in range(4, 44):
        temp = list(words[i - 1])
        if i % 4 == 0:
            temp = temp[1:] + temp[:1]
            temp = [_SBOX[b] for b in temp]
            temp[0] ^= rcon
            rcon = _xtime(rcon)
        words.append([words[i - 4][j] ^ temp[j] for j in range(4)])
    return words


def _decrypt_aes128_block(words: list[list[int]], block: bytes) -> bytes:
    state = [[block[r + 4 * c] for c in range(4)] for r in range(4)]

    def add_round_key(rnd: int) -> None:
        for c in range(4):
            for r in range(4):
                state[r][c] ^= words[rnd * 4 + c][r]

    add_round_key(10)
    for rnd in range(9, -1, -1):
        for r in range(4):
            state[r] = [state[r][(c - r) % 4] for c in range(4)]
        for r in range(4):
            for c in range(4):
                state[r][c] = _INV_SBOX[state[r][c]]
        add_round_key(rnd)
        if rnd:
            for c in range(4):
                a = [state[r][c] for r in range(4)]
                state[0][c] = _mul(a[0], 14) ^ _mul(a[1], 11) ^ _mul(a[2], 13) ^ _mul(a[3], 9)
                state[1][c] = _mul(a[0], 9) ^ _mul(a[1], 14) ^ _mul(a[2], 11) ^ _mul(a[3], 13)
                state[2][c] = _mul(a[0], 13) ^ _mul(a[1], 9) ^ _mul(a[2], 14) ^ _mul(a[3], 11)
                state[3][c] = _mul(a[0], 11) ^ _mul(a[1], 13) ^ _mul(a[2], 9) ^ _mul(a[3], 14)
    return bytes(state[r][c] for c in range(4) for r in range(4))


def aes128_cbc_decrypt(key: bytes, iv: bytes, data: bytes) -> bytes:
    if len(key) != 16 or len(iv) != 16 or len(data) % 16:
        raise ValueError('会话密文格式不受支持')
    words = _expand_aes128_key(key)
    out = bytearray()
    previous = iv
    for offset in range(0, len(data), 16):
        block = data[offset:offset + 16]
        decrypted = _decrypt_aes128_block(words, block)
        out += bytes(a ^ b for a, b in zip(decrypted, previous))
        previous = block
    return bytes(out)


def decrypt_storage_value(base64_value):
    buf = base64.b64decode(base64_value)
    enc_type = enc_type_of(buf[0:6])
    if enc_type == 'UNKNOWN':
        raise ValueError('未知的 Trae 加密类型')
    key, iv = key_iv_of(buf[6:38], enc_type)
    ciphertext = buf[38:]
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    except ImportError:
        if enc_type == 'AES_PRIVATE' or len(ciphertext) > 65536:
            raise TaskError('此加密凭据需要公共包 cryptography')
        decrypted = aes128_cbc_decrypt(key, iv, ciphertext)
    else:
        dec = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
        decrypted = dec.update(ciphertext) + dec.finalize()
    stored_hash, plaintext = decrypted[0:64], decrypted[64:]
    # 桌面端写盘用 PKCS7 填充，去掉填充后再校验与解析（旧的非零填充一并兼容）
    pad = plaintext[-1] if plaintext else 0
    if 1 <= pad <= 16:
        plaintext = plaintext[:-pad]
    else:
        plaintext = plaintext.rstrip(b'\x00').rstrip()
    if stored_hash != hashlib.sha512(plaintext).digest():
        raise ValueError('SHA-512 校验失败，解密可能不正确')
    return plaintext.decode('utf-8')


_DEVICE_ID_RE = re.compile(r'^\d{12,20}$')


def is_valid_device_id(d):
    """设备号是否为客户端注册过的那种十进制数字串。

    位数不固定：多数是 16 位，也见过 15 位 —— 16 位只是观察，不是规则。
    服务端认的是「客户端注册过的那串数字」，所以这里只做防呆（12~20 位十进制）。
    """
    return bool(_DEVICE_ID_RE.match(str(d or '').strip()))


def dc_device_id(storage):
    """取客户端真实设备号：storage.json 里 iCubeAuthInfo://icube-dc:<数字> 键。

    也兼容「键名是 iCubeAuthInfo://icube-dc、号写在值里」的写法。
    取不到返回空串（不会回退生成号）。"""
    for k, v in storage.items():
        if k.startswith('iCubeAuthInfo://icube-dc:'):
            d = k[len('iCubeAuthInfo://icube-dc:'):].strip()
            if is_valid_device_id(d):
                return d
        elif k.rstrip(':') == 'iCubeAuthInfo://icube-dc' and is_valid_device_id(v):
            return str(v).strip()
    return ''


def load_explicit_credentials(acc, check_device=False):
    if DRY:
        raise TaskError('预演禁止读取真实凭据文件')
    try:
        if acc.get('icubeAuth'):
            raw = acc['icubeAuth']
        elif acc.get('storagePath'):
            with open(acc['storagePath'], encoding='utf-8') as handle:
                storage = json.load(handle)
            if check_device and acc.get('deviceId') and dc_device_id(storage):
                supplied = acc['deviceId']
                if ('iCubeAuthInfo://icube-dc:' + supplied not in storage
                        and str(storage.get('iCubeAuthInfo://icube-dc', '')) != supplied
                        and str(storage.get('iCubeAuthInfo://icube-dc:', '')) != supplied):
                    raise TaskError('配置设备号与显式存储的注册设备号不符')
            if not acc.get('deviceId'):
                acc['deviceId'] = dc_device_id(storage)
            device_value = storage.get('iCubeAuthInfo://icube-dc:' + acc.get('deviceId', ''))
            if device_value and not (acc.get('deviceKeyPem') and acc.get('devicePubPem')):
                try:
                    device = json.loads(device_value if device_value.startswith('{') else decrypt_storage_value(device_value.strip()))
                    if isinstance(device, dict):
                        for field, upstream in (('deviceKeyPem', 'privateKeyPEM'), ('devicePubPem', 'publicKeyPEM')):
                            if not acc.get(field) and isinstance(device.get(upstream), str):
                                acc[field] = device[upstream]
                        if not acc.get('machineId') and isinstance(storage.get('telemetry.machineId'), str):
                            acc['machineId'] = storage['telemetry.machineId']
                        SECRETS.extend([acc.get('deviceKeyPem', ''), acc.get('devicePubPem', ''), acc.get('machineId', '')])
                except Exception:
                    log('⚠️ 显式存储中的设备证明无法解析；保留已配置证明及原有续期回退链')
            raw = storage.get(STORAGE_KEY, '')
        else:
            return
        data = json.loads(raw if raw.startswith('{') else decrypt_storage_value(raw))
        acc['accessToken'] = data.get('accessToken') or data.get('token') or data.get('access_token') or ''
        acc['refreshToken'] = data.get('refreshToken') or data.get('refresh_token') or ''
        if not isinstance(acc['accessToken'], str) or not isinstance(acc['refreshToken'], str):
            raise ValueError('桌面令牌必须是字符串')
        if not acc.get('deviceId'):
            device_id = data.get('deviceId') or data.get('device_id')
            if is_valid_device_id(device_id):
                acc['deviceId'] = str(device_id).strip()
        SECRETS.extend([acc['accessToken'], acc['refreshToken'], acc.get('deviceId', '')])
    except Exception as exc:
        if check_device and isinstance(exc, TaskError):
            raise
        raise TaskError('显式凭据解密或读取失败，不扫描其他目录') from None


def callback_credentials(url, expected_host, expected_path):
    """只接受本次登录回调；不输出完整地址或异常详情。"""
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != 'http' or parsed.netloc != expected_host or parsed.path != expected_path or len(url) > 65536:
        raise TaskError('回调地址与本次登录会话不匹配')
    query = urllib.parse.parse_qs(parsed.query, max_num_fields=30)
    def one(key):
        return query.get(key, [''])[0]
    def obj(key):
        value = one(key)
        for raw in (value, urllib.parse.unquote(value)):
            try:
                data = json.loads(raw)
                if isinstance(data, dict):
                    return data
            except ValueError:
                pass
        return {}
    info, jwt = obj('userInfo'), obj('userJwt')
    refresh = one('refreshToken') or one('refresh_token') or one('data') or jwt.get('RefreshToken')
    access = jwt.get('Token') or jwt.get('token') or jwt.get('AccessToken') or ''
    if not isinstance(refresh, str) or not refresh or not isinstance(access, str):
        raise TaskError('登录回调缺少有效刷新凭据')
    SECRETS.extend([refresh, access])
    return {'refreshToken': refresh, 'accessToken': access,
            'uid': str(info.get('UserID') or jwt.get('UserID') or ''),
            'screenName': str(info.get('ScreenName') or info.get('screenName') or ''),
            'expiresAt': expiry_seconds(jwt.get('TokenExpireAt'))}


def interactive_login(device_id, timeout):
    """独立 HTTP OAuth 登录，无客户端、仓库或安装引导依赖。"""
    path = '/authorize/' + secrets.token_urlsafe(24)
    machine_id = os.getenv('TRAE_MACHINE_ID', '').strip() or secrets.token_hex(16)
    SECRETS.extend([device_id, machine_id])
    captured = []
    auth_url = ''
    host = ''

    class CallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get('Host') != host:
                self.send_error(400)
                return
            if self.path == '/login':
                self.send_response(302)
                self.send_header('Location', auth_url)
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Referrer-Policy', 'no-referrer')
                self.end_headers()
                return
            if self.path == '/paste':
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                page = ('<!doctype html><meta charset="utf-8"><title>Trae 本地回调</title>'
                        '<p>仅在本机隐藏粘贴本次官方登录的完整回调地址，勿分享。</p>'
                        '<form method="post" action="' + path + '">'
                        '<input type="password" name="callback_url" autocomplete="off" required>'
                        '<button>提交回调</button></form>')
                self.wfile.write(page.encode('utf-8'))
                return
            try:
                cred = callback_credentials('http://' + host + self.path, host, path)
            except (TaskError, ValueError):
                self.send_error(400)
                return
            if not captured:
                captured.append(cred)
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write('授权回调已接收，请回终端查看最终核验结果。'.encode('utf-8'))

        def do_POST(self):
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if self.headers.get('Host') != host or self.path != path or not 0 < length <= 65536:
                    raise ValueError()
                if self.headers.get_content_type() != 'application/x-www-form-urlencoded':
                    raise ValueError()
                fields = urllib.parse.parse_qs(self.rfile.read(length).decode('utf-8'), max_num_fields=1)
                cred = callback_credentials(fields.get('callback_url', [''])[0], host, path)
            except (TaskError, ValueError, UnicodeError):
                self.send_error(400)
                return
            if not captured:
                captured.append(cred)
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write('已接收回调，请回终端查看最终核验结果。'.encode('utf-8'))

        def log_message(self, *args):
            pass

    class BoundedServer(HTTPServer):
        def get_request(self):
            connection, address = super().get_request()
            connection.settimeout(3)
            return connection, address

        def handle_error(self, *args):
            log('⚠️ 本地回调处理失败（详情已脱敏）')

    server = None
    for port in range(18080, 18100):
        try:
            server = BoundedServer(('127.0.0.1', port), CallbackHandler)
            break
        except OSError:
            continue
    if server is None:
        raise TaskError('本地回调端口 18080 至 18099 均不可用')
    server.timeout = 0.5
    host = '127.0.0.1:%d' % server.server_address[1]
    params = {'client_id': ClientID, 'auth_from': 'solo', 'login_channel': 'native_ide',
              'auth_type': 'local', 'x_device_id': device_id, 'login_trace_id': secrets.token_hex(16),
              'plugin_version': '2.3.62834', 'auth_callback_url': 'http://' + host + path,
              'x_app_version': '0.1.52', 'x_app_type': 'stable',
              'device_id': device_id, 'machine_id': machine_id}
    auth_url = 'https://www.trae.cn/authorization?' + urllib.parse.urlencode(params)
    log('请在运行脚本的电脑浏览器打开 http://' + host + '/login ，完成官方授权。')
    log('如需手动粘贴，请打开 http://' + host + '/paste 的隐藏输入表单；请勿分享回调或凭据文件。')
    deadline = time.monotonic() + timeout
    next_report = time.monotonic() + 30
    try:
        while time.monotonic() < deadline and not captured:
            server.handle_request()
            if time.monotonic() >= next_report:
                log('等待官方授权回调，剩余 %d 秒' % max(0, deadline - time.monotonic()))
                next_report = time.monotonic() + 30
        if not captured:
            raise TaskError('交互登录超时，未取得有效回调')
    finally:
        server.server_close()
    acc = captured[0]
    acc.update(deviceId=device_id, claimDeviceId=device_id, machineId=machine_id,
               fingerprint={'brand': os.getenv('TRAE_DEVICE_BRAND', '').strip(),
                            'type': platform.system(), 'os': platform.version()})
    # 文件名不采用未经验证的用户输入，避免目录穿越。
    filename = 'auth-' + hashlib.sha256((acc['uid'] or secrets.token_hex(16)).encode()).hexdigest()[:24] + '.json'
    destination = Path(os.getenv('TRAE_AUTH_DIR') or str(Path(__file__).parent / 'auths')) / filename
    acc['_key'] = hashlib.sha256(('uid:' + acc['uid'] if acc['uid'] else 'credential:authPath:' + str(destination)).encode()).hexdigest()
    # 原始回调不是业务成功证据；使用现有带设备证明的续期链验证并立即缓存轮换值。
    cache_path = Path(os.getenv('TRAE_TOKEN_CACHE') or str(Path(__file__).parent / '.trae_token_cache.json'))
    cache = read_json(cache_path)
    exchange(acc, cache, cache_path)
    identity({'uid': acc['uid'], 'displayName': acc['screenName']})
    saved = {key: value for key, value in acc.items() if not key.startswith('_')}
    write_json(destination, saved)
    log('✅ 登录成功：已通过续期接口核验，凭据已按 0600 权限保存；后续显式配置 authPath 或 TRAE_AUTH_DIR')
    return 'success'


def run_login(run):
    def validate():
        device_id = os.getenv('TRAE_DEVICE_ID', '').strip()
        if not is_valid_device_id(device_id):
            raise TaskError('交互登录请配置 TRAE_DEVICE_ID：同账号官方客户端真实设备号')
        return device_id, integer_env('TRAE_LOGIN_TIMEOUT', 300, 30, 900)
    device_id, timeout = run.stage('登录配置核验', validate)
    if DRY:
        run.stage('断网预演', lambda: log('DRY_RUN_OK：交互登录计划有效；未打开浏览器、监听端口、读取或写入凭据、发送请求'),
                  simulated=True)
        return 'dry-run'
    return run.stage('交互授权、续期核验及安全保存', lambda: interactive_login(device_id, timeout))


def write_daily_roster_state(accounts):
    directory = os.getenv('CHECKIN_BASE_DIR', '').strip()
    if not directory or not accounts:
        return
    folder = Path(directory)
    target = folder / 'state.json'
    temp = None
    try:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (folder / '.daily-checkin-state.lock').open('a') as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            if target.is_symlink() or target.exists() and (not target.is_file() or target.stat().st_size > 262144):
                raise ValueError()
            prior = json.loads(target.read_text(encoding='utf-8')) if target.exists() else {}
            if not isinstance(prior, dict):
                raise ValueError()
            now = datetime.datetime.now(BJ).isoformat(timespec='seconds')
            detail = [{'name': 'Trae Work CN', 'ok': row['status'] in ('already-complete', 'success'), 'msg': row['message']}
                      for row in accounts]
            prior['lastRun'] = {'when': now, 'date': now[:10], 'mode': 'real', 'total': len(detail),
                                'success': sum(row['ok'] for row in detail), 'detail': detail}
            with tempfile.NamedTemporaryFile(mode='w', dir=folder, prefix='.daily-checkin-',
                                             encoding='utf-8', delete=False) as handle:
                temp = Path(handle.name)
                json.dump(prior, handle, ensure_ascii=False, indent=2)
                handle.write('\n')
            os.replace(temp, target)
    except (OSError, ValueError, TypeError):
        log('⚠️ 无法更新旧每日积分状态文件')
    finally:
        if temp:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass


def main():
    global DRY
    args = sys.argv[1:]
    aidaka = '--aidaka-trae' in args
    legacy_ai_credit = '--legacy-ai-credit' in args
    legacy_dry = ('TRAE_WORK_DRY_RUN', 'DAILY_CHECKIN_DRY_RUN', 'AICREDIT_DRY_RUN', 'CHECKIN_DRY_RUN', 'AI_CHECKIN_DRY_RUN')
    if legacy_ai_credit:
        DRY = '--dry-run' in args or enabled_env('AICREDIT_DRY_RUN')
    else:
        DRY = ('--dry-run' in args or (enabled_env('TRAE_DRY_RUN') if 'TRAE_DRY_RUN' in os.environ
                                       else any(enabled_env(name) for name in legacy_dry))
               or aidaka and enabled_env('AIDAKA_DRY_RUN'))
    no_delay = '--no-delay' in args
    args = [arg for arg in args if arg not in ('--dry-run', '--no-delay', '--aidaka-trae', '--legacy-ai-credit')]
    started = time.monotonic()
    start_time = stamp()
    results = []
    aidaka_results = []
    legacy_daily_outcomes = []
    account_count = 0
    config_error = False
    task = None
    lock = None
    log('========== 🐉 Trae 每日签到与积分查询 ==========')
    log('开始时间：' + start_time)
    roster = '，原 AI 积分 Trae 名单' if legacy_ai_credit else '，原 AI 打卡机 TraeWork' if aidaka else ''
    log('运行模式：' + ('断网预演' if DRY else '正式') + roster)
    try:
        cli = {}
        for name in ('--session', '--storage'):
            if name in args:
                index = args.index(name)
                if index + 1 == len(args) or not args[index + 1].strip() or args[index + 1].startswith('--'):
                    raise TaskError(f'{name} 缺少参数值')
                cli[name] = args[index + 1].strip()
                del args[index:index + 2]
        session = cli.get('--session')
        if session and (not valid_cookie(session) or any(lines(name) for name in (
                'TRAE_ACCOUNTS', 'TRAE_TOKEN', 'TRAE_ACCESS_TOKEN', 'TRAE_REFRESH_TOKEN', 'TRAE_WORK_ACCOUNTS'))):
            raise TaskError('使用 --session 时须提供本人网页登录值，并保持单账号模式')
        default = 'checkin'
        if not legacy_ai_credit:
            default = os.getenv('TRAE_TASK', 'status' if enabled_env('TRAE_WORK_STATUS_ONLY') else 'checkin')
        action = (args[0] if args else default).strip().lower()
        action_names = {'all': 'checkin', 'auto': 'checkin', '--status-only': 'status', '--status': 'status', '--login': 'login'}
        task = action_names.get(action, action)
        if len(args) > 1 or task not in ('checkin', 'credits', 'status', 'refresh', 'login', 'doctor'):
            raise TaskError('用法：trae_checkin.py [checkin|credits|status|refresh|login|doctor] [--legacy-ai-credit]')
        storage = cli.get('--storage')
        if legacy_ai_credit and (aidaka or session or storage or task not in ('checkin', 'status')):
            raise TaskError('原 AI 积分模式只支持 checkin 或 status，并仅使用 AICREDIT_ACCOUNTS 中的 Trae 行')
        if aidaka and (session or storage or task not in ('checkin', 'status', 'doctor')):
            raise TaskError('AI 打卡机兼容入口支持 checkin、status、doctor，请用原 TraeWork 账号行')
        if storage and (task != 'doctor' or session is not None):
            raise TaskError('--storage 只用于 doctor 自检')
        if not aidaka and task == 'doctor' and not (storage or session or lines('TRAE_ACCOUNTS')):
            storage = os.getenv('TRAE_STORAGE_FILE', '').strip() or None
        accounts = [{'_index': 1, '_key': 'login'}] if task == 'login' else parse_accounts(
            session, storage, aidaka=aidaka, legacy_ai_credit=legacy_ai_credit)
        account_count = len(accounts)
        log('账号数量：%d' % account_count)
        log('任务动作：' + {'checkin': '每日签到与余额', 'credits': '只查积分余额', 'status': '仅查询签到状态和余额（不领取）', 'refresh': '显式刷新凭据（不签到）', 'login': '显式交互登录', 'doctor': '断网检查本地凭据与设备'}[task])
        peak = datetime.datetime.now(BJ).hour in parse_hours(os.getenv('TRAE_PEAK_HOURS', '0'))
        options = {'cooldown': integer_env('TRAE_PEAK_COOLDOWN_MIN' if peak else 'TRAE_COOLDOWN_MIN', 12 if peak else 55, 1, 1440),
                   'status_rechecks': max(integer_env('CLAIM_TRIES', 1, 1, 5) - 1,
                                          2 if enabled_env('TRAE_WORK_RETRY_CLAIM_STATUS') else 0),
                   'seen': set(), 'attempted': set(), 'no_delay': no_delay or aidaka or legacy_ai_credit}
        if aidaka:
            options['status_rechecks'] = 0
        raw_batch = 'all' if legacy_ai_credit else os.getenv('TRAE_BATCH', 'all').strip().lower()
        size = len(accounts) if raw_batch in ('', 'all', '0') else integer_env('TRAE_BATCH', len(accounts), 1, 9999)
        cache_path = Path(os.getenv('TRAE_TOKEN_CACHE') or str(Path(__file__).parent / '.trae_token_cache.json'))
        state_path = Path(os.getenv('TRAE_STATE_FILE') or str(Path(__file__).parent / '.trae_checkin_state.json'))
        if not DRY and task not in ('login', 'doctor'):
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            lock = os.open(str(cache_path) + '.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise TaskError('另一轮 Trae 任务正在处理同一份会话，稍后由原调度处理') from None
        # 预演完全不接触缓存和凭据文件。
        cache = {} if aidaka or DRY or task in ('login', 'doctor') else read_json(cache_path)
        state = {} if DRY or task in ('login', 'doctor') else read_json(state_path)
        date = stamp()[:10]
        if state.get('date') != date:
            state = {'date': date, 'done': {}, 'cooldown': {}}
        if not isinstance(state.get('done'), dict) or not isinstance(state.get('cooldown'), dict):
            raise TaskError('当天状态文件结构错误')
        pending = [a for a in accounts if state['done'].get(a['_key']) is not True]
        if not DRY and task == 'checkin' and not peak and size < len(pending):
            offset = datetime.datetime.now(BJ).hour % len(pending)
            selected = {a['_index'] for a in (pending[offset:] + pending[:offset])[:size]}
        else:
            selected = {a['_index'] for a in accounts}
        if not DRY and task == 'checkin' and not options['no_delay'] and os.getenv('TRAE_JITTER', '1').lower() not in DISABLED:
            wait = random.randint(0, integer_env('TRAE_JITTER_MAX', 20, 0, 86400))
            log('启动错峰等待 %d 秒' % wait)
            time.sleep(wait)
        circuit = False
        previous_claimed = False
        excluded = set() if legacy_ai_credit else {row['_key'] for row in accounts if row.get('excluded') is True}
        aidaka_seen = set()
        for offset, acc in enumerate(accounts):
            run = AccountRun(acc['_index'])
            log('---------- 账号%d ----------' % acc['_index'])
            message = '官方业务已确认'
            keys = {value for name in ('_key', '_aidakaCredentialKey') if (value := acc.get(name))}
            try:
                if task == 'login':
                    status = run_login(run)
                elif acc.get('excluded') is True or acc['_key'] in excluded:
                    run.counts['skipped'] += 1
                    log('⏭️ 该账号已显式停领，本轮跳过请求')
                    status = 'excluded'
                    message = '该账号已显式停领'
                elif aidaka and aidaka_seen.intersection(keys):
                    run.counts['skipped'] += 1
                    status, message = 'duplicate', '同账号已有配置，本轮跳过重复请求'
                    log('⏭️ ' + message)
                elif circuit or (acc['_index'] not in selected and state['done'].get(acc['_key']) is not True):
                    run.counts['skipped'] += 1
                    status = 'skipped'
                    message = '轮签或暂停限制下本轮跳过'
                    log('⏭️ 显式轮签或熔断设置：本轮未处理，该账号尚未核验成功')
                else:
                    if aidaka:
                        aidaka_seen.update(keys)
                        if offset and not DRY and task != 'doctor' and not no_delay:
                            gap = aidaka_milliseconds('AIDAKA_ACCOUNT_GAP_MS', 1500, 0, 60000)
                            if gap:
                                run.stage('旧账号间隔等待', lambda: time.sleep(gap / 1000))
                    elif previous_claimed and not DRY and not no_delay:
                        gap = random.randint(12, 25)
                        log('账号间错峰等待 %d 秒' % gap)
                        time.sleep(gap)
                    try:
                        with legacy_duo_session('trae', acc, enabled=(not DRY and task == 'checkin'
                                                                       and acc.get('_legacyDuo') is True)) as (saved, save):
                            profile = acc.get('_legacyAiProfile')
                            old_ai_disabled = (profile == 'canonical' and (not enabled_env('CHECKIN_REFRESH')
                                               or not os.getenv('CHECKIN_STATE_FILE')) or profile == 'incoming'
                                               and not os.getenv('CHECKIN_REFRESH_STATE'))
                            acc.update(_duoSaved=saved, _duoSave=save, _noRenew=(aidaka or old_ai_disabled
                                       or acc.get('_legacyDuo') is True and task == 'status'))
                            status = run_account(acc, run, task, cache, cache_path, state, state_path, options)
                    except (OSError, ValueError, RecursionError):
                        raise TaskError('无法安全读取或锁定本人旧组合会话') from None
            except TaskError as error:
                status = 'failure'
                message = str(error)
                if run.counts['failure'] == 0:
                    run.counts['failure'] += 1
                log('❌ 账号%d：%s' % (acc['_index'], error))
            except Exception:
                status = 'failure'
                message = '账号任务失败'
                if run.counts['failure'] == 0:
                    run.counts['failure'] += 1
                log('❌ 账号%d：处理异常（详情已脱敏）' % acc['_index'])
            elapsed = round(time.monotonic() - run.started, 2)
            results.append({'account': acc['_index'], 'status': status, 'tasks': run.counts, 'elapsedSeconds': elapsed})
            if acc.get('_dailyRoster'):
                legacy_daily_outcomes.append({'status': status, 'message': message})
            if aidaka:
                aidaka_results.append((acc, status, message))
            log('账号%d统计：总任务 %d，成功 %d，已完成 %d，跳过 %d，失败 %d，耗时 %.2f 秒' %
                (acc['_index'], sum(run.counts.values()), run.counts['success'], run.counts['alreadyComplete'],
                 run.counts['skipped'], run.counts['failure'], elapsed))
            previous_claimed = run.claimed
            if not DRY and task == 'checkin' and os.getenv('TRAE_CIRCUIT', '0') == '1' and state['cooldown'].get(acc['_key'], 0) > time.time():
                circuit = True
        if not aidaka and not DRY and task == 'checkin':
            write_daily_roster_state(legacy_daily_outcomes)
    except TaskError as error:
        config_error = True
        log('❌ 配置错误：' + str(error))
    except Exception:
        config_error = True
        log('❌ 初始化异常（详情已脱敏）')
    finally:
        if lock is not None:
            os.close(lock)
    good = sum(r['status'] in ('success', 'already-complete', 'dry-run') for r in results)
    skipped = sum(r['status'] in ('skipped', 'excluded', 'duplicate') for r in results)
    failed = sum(r['status'] == 'failure' for r in results)
    exclusions = sum(r['status'] in ('excluded', 'duplicate') for r in results)
    exit_code = int(config_error or bool(failed) or skipped != exclusions or good + exclusions != account_count
                    or legacy_ai_credit and not good)
    final_status = 'configuration-error' if config_error else ('partial-failure' if exit_code and good else 'failure' if exit_code else 'dry-run' if DRY else 'success')
    body = 'Trae 任务：%s；账号总数 %d，成功 %d，失败 %d，跳过 %d。' % (final_status, account_count, good, failed, skipped)
    if config_error:
        body += '配置核验失败。'
    log('通知摘要：' + body)
    footer, _ = random_text(dry_run=DRY or task == 'doctor' or config_error)
    message = body + '\n' + footer
    try:
        notify_status = '断网预演' if DRY or task == 'doctor' else notification(message, aidaka=True) if aidaka else notification(message)
    except Exception:
        notify_status = '不可用或失败'
        log('⚠️ 青龙通知初始化失败，保留业务退出码')
    try:
        if not DRY and task != 'doctor' and aidaka:
            aidaka_account_push(aidaka_results, footer)
        elif not DRY and task != 'doctor':
            direct_push(message)
    except Exception:
        log('⚠️ 可选通知初始化失败，保留业务退出码')
    task_counts = {key: sum(r['tasks'][key] for r in results) for key in ('success', 'alreadyComplete', 'skipped', 'failure')}
    finished = stamp()
    elapsed = round(time.monotonic() - started, 2)
    log('----------------------------------------')
    log('任务统计：账号总数 %d，成功 %d，失败 %d，跳过 %d；总耗时 %.2f 秒' % (account_count, good, failed, skipped, elapsed))
    log('子任务统计：' + json.dumps(task_counts, ensure_ascii=False))
    log('通知状态：' + notify_status)
    log('完成时间：' + finished + '；最终状态：' + final_status)
    summary = {'applicationKey': 'trae', 'mode': 'dry-run' if DRY else 'live', 'status': final_status,
               'accountCount': account_count, 'success': good, 'failure': failed, 'skipped': skipped,
               'configurationError': config_error, 'accounts': results, 'tasks': task_counts,
               'startTime': start_time, 'finishTime': finished, 'elapsedSeconds': elapsed,
               'notification': notify_status, 'exitCode': exit_code}
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer, flush=True)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
