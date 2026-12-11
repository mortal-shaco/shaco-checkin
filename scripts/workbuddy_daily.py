#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: WorkBuddy 国内版日常维护
# cron: 59 7,12 * * *
# qinglong-notification-tasks: 配置检查,凭据检查与按需续期,凭据检查与显式续期,检查凭据及按需兑换访问令牌,检查账号参数,只读旅行状态与目的地,独立猫猫旅行,独立开学季 query,独立开学季 share,独立开学季 report,独立开学季 growth,独立开学季 claim,独立开学季 lottery,只读签到状态面板,桌面成长任务,小程序成长任务,等级里程碑,只读积分日报,只读国际版积分日报,独立领取一次性专家加油包,活动探测、每日奖励领取与回读,独立模型保活,账号身份、积分、用量、成长及任务查询,每日签到,批量接取待接任务,达标领奖,猫猫旅行,Buddy信息,徽章查询,抽奖,盲盒,礼包补偿,昨日补签,每日活跃,连登兑换,设计创意模式,召唤3次专家团,发现应用,和平精英主题,体验资料库,召唤5次专家,使用5个模板,GLM-5.2模型对话,夜猫子活动,腾讯轻量云专家,小程序对话,小程序专家对话,小程序对话5次,小程序定时任务,小程序GLM5.2,小程序对话10次,PC灵感功能,无畏契约拼豆专家,中国电商运营专家,抖音策略师,商家宣传页与海报设计师,直播电商教练,成长任务最终领奖,加油站状态查询,加油站每日领取,查询签到状态（双接口兜底）,领取每日积分,刷新活动及积分,查询账户余额,查询积分发放与到期记录,查询今日状态,读取真实余额基准,领取每日签到积分,核验服务端签到状态,核验真实资源包增长,检查 JSON 凭据有效期,查询 JSON 账号签到状态,领取并核验 JSON 账号签到积分,查询 JSON 账号积分日报,领取 JSON 账号国际试用包,显式续期 JSON 账号,只读成长热力图统计,只读加油站余额,只读资源周期额度,只读连登兑换进度,生成积分到期播报
# SPDX-License-Identifier: MIT
# 积分到期播报参考：Ku1u1u/workbuddy-checkin-public 的 scripts/daily_report.py（MIT）。
# 三天到期额和并列账号提醒参考：caiping527/workbuddy-checkin-public，scripts/daily_report.py（MIT）。
# --local-daily --expiry-report 只读查询并按北京日期跨账号排序，提示优先使用的临期积分。
# 复用 WORKBUDDY_ACCOUNTS 和青龙通知，可独立调度。
# 只读探测、连登进度与旅行领奖开关参考：gaoren（MIT），
# gaoren7716-lab/gaoren-workbuddy-checkin，scripts/wb_auto_checkin.py。
# --probe 查询加油站余额和资源周期额度；--doctor 同时查询连登兑换进度。
# --streak-status 只查询连登兑换进度。这些入口均不续期，可加 --json。
# GAOREN_ACCESS_TOKEN 仅供上述只读入口，每个非空行是本人官方请求的明文访问令牌。
# --tasks checkin,travel --no-depart 可执行签到和到达领奖，空闲时不派遣。
# 旅行预计归来时间参考：codeDDW/workbuddy-points-automation，wb_daily.py（MIT）。
# 只执行上游同类日常动作可选 --tasks checkin,travel --location 1；地点须由官方配置提供。
# 本地签到与账号清单参考：leoc114119/workbuddy-checkin（MIT）。
# --wb-signin accounts 离线列出账号序号和官方主机；--account 可按登录文件名筛选。
# 显式使用 --wb-signin 并选择动作时，WB_AUTH_DIR 可指向本人私有目录中的明文 .info 文件。
# 从本人官方授权会话取得明文访问令牌；登录文件只读打开，权限须为 0600。
# 定时补跑与只读参数参考：ZlaxeyX/workbuddy-auto-checkin，checkin.py（MIT）。
# 合并参考：lerxagentic/workbuddy-automation，workbuddy/client.py（MIT）；沿用标准库 HTTPS 客户端确认的
# checkin-activity-status、daily-checkin、旅行与资源查询路径；WB_ACCESS 逐行凭据兼容 备注:uid:AT，
# 多账号仅换行分隔，不写请求自动重试，401 不盲目回退。
# 合并参考：badbyeseason/workbuddy-auto-checkin，scripts/checkin.py（MIT）；保留同源 POST
# checkin-activity-status / daily-checkin、官方域名白名单与禁重定向请求；青龙独立版使用环境明文凭据，
# 不扫描客户端进程内存、不依赖桌面程序运行或 DPAPI/vscdb 自动取令牌；--wb-signin doctor/status/auto 对应 --doctor/--status-only。
# --wb-signin auto --scheduled 在北京时间主签到时间之前跳过本轮，可用 --start-time HH:MM。
# --wb-signin --show-status 只读查询并关闭本轮通知；发布主调度保持原值。
# 合并参考：xz0609/workbuddy-checkin-ql，ql 分支 workbuddy_checkin.py（MIT）。
# WORKBUDDY_SIGNIN_AUTH_FILES 每行一个本人明文登录文件路径，可与逐行 JSON 账号同批运行。
# 在私有目录保存本人官方授权提供的 auth/account 明文 JSON，各文件权限为 0600。
# 仅签到、只读状态和自检使用文件；源文件不会被改写，需另行配置才能执行成长或活动任务。
# 来源调度 3 0,8,16 * * * 可用于独立 --wb-signin auto；发布主调度保持原值。
# 补充来源：HAO202012/workbuddy-auto-sign，clean-template 分支 daily.py（MIT）。
# --query --activity-summary 只读显示成长热力图所覆盖范围内的活跃天数，不续期。
# WORKBUDDY_EXPERT_MODEL 可为六项显式授权的专家体验指定模型；缺省继续使用原模型配置。
# 合并来源：ArkURL/workbuddy-daily-sign，wb_signin.py（MIT）。
# --wb-signin [auto|status|doctor] 使用每行一个 WorkBuddy 凭据 JSON。
# WORKBUDDY_SIGNIN_ACCOUNTS 是规范变量，兼容旧 WORKBUDDY_AUTH 和 JSON 格式 WORKBUDDY_ACCOUNTS。
# status 只查询，doctor 离线检查。仅 auto 在需要续期时写入本人指定的私有缓存。
# 在本人已登录的官方 WorkBuddy 网络请求取得 X-User-Id 与 Bearer 后的值。
# 可从本人官方授权响应取得明文 refreshToken、有效期和配套组织字段。
# 作者：88lin，https://github.com/88lin/workbuddy-auto-signin（MIT）。
# 同应用参考：bm-panda/workbuddycheck，signin.py（88lin，MIT）。
# 同应用参考：Retr0-Zhang/workbuddy-signin-pack，signin.py（作者 88lin，MIT）。
# 达标领奖在回读确认后展示官方实发积分及能量；JSON 签到展示下一连签奖励节点。
# --wb-signin auto/status/doctor 可用 WORKBUDDY_AUTH_FILE 读取本人明文登录文件。
# 合并参考：77cinc/workbuddy-daily-checkin，workbuddy_daily_checkin.py（MIT）。
# JSON 签到展示活动主题、每周进度和完整签到日期；明文登录文件兼容无 UID 的访问凭据。
# 成长任务仍由现有 --tasks 入口调度；兑换、补签、抽奖及盲盒只在显式选择后执行。
# 本次合并参考：135790135790a/WorkBuddy- 的 signin.py（MIT），保留奖品与实发奖励展示。
# 显式选中 lottery 时可设 WORKBUDDY_LOTTERY_MAX_PER_RUN=1，按来源每轮最多抽一次。
# 合并参考：HonorC05/workbuddy-auto-checkin，wb_engine.py 三套成长任务查询（MIT）。
# --task-scopes 独立只读检查桌面、小程序和等级任务视图，使用国内 AT，不续期。
# 合并参考：123qwe-jl/workbuddy-checkin，scripts/workbuddy_checkin.py（MIT）。
# 同应用接口与回执参考：libaiabcd/workbuddy-credit-keeper，buddy-checkin.js（MIT）。
# --wb-signin --check 只读查询；活动截止时间及领取回执字段沿用该入口的脱敏输出。
# --daily-checkin 支持长效令牌、--check-only 只读状态和 --diagnose 凭据及状态自检。
# 合并参考：95junminhuang/workbuddy-daily-credits，scripts/claim_daily_credit.py（MIT）。
# 合并参考：bearcms-dotcom/workbuddy-daily-credits，claim_daily_credit.py（MIT）；Windows 路径与跨平台 O_EXCL 单实例锁并入独立 --daily-checkin 领取路径。
# 兼容 WORKBUDDY_API_BASE；登录回退优先 WORKBUDDY_AUTH_FILE 与最近更新的 CodeBuddyExtension *.info。
# 本人从官方授权登录响应取得明文 refreshToken；加密信封不可直接作为凭据。
# WB_DAILY_CHECKIN_TOKEN 每行 JSON 可传 refreshToken、token、expiresAt 及配套身份字段；
# 兼容 WB_REFRESH_TOKEN，每个非空行一个长效令牌。只配置该旧变量时可直接运行。
# 换取的令牌仅用于本轮，不写入客户端文件；需要自动持久轮换时使用维护版私有缓存入口。
# 独立签到仍可沿用 38 9 * * *，使用青龙通知。
# 合并参考：zhuoyanzhe/workbuddy-checkin-skill，scripts/workbuddy_checkin.py（MIT）。
# 青龙版不依赖 Electron 解密、WORKBUDDY_EXE 或桌面端子进程；daily/status/claim 对应 --wb-signin auto/status 与 claim 别名。
# 本机登录文件候选路径沿用上游 CodeBuddyExtension、WorkBuddyExtension、WorkBuddy 与 ~/.workbuddy/auth；加密信封须改用途文明文凭据。
# 合并来源：88lin/workbuddy-auto-signin，firlsy/ql_scripts-AI_auto_sign/get_token/signin.py（MIT）。
# 合并来源：MUOUKK/workbuddy-auto-signin，signin.py（88lin，MIT），catalogId 12e6413ead100ae5。
# 合并来源：aixiu/workbuddy-auto-signin，signin.py（88lin，MIT），catalogId 82ff82b646e7996e。
# 并入领取接口 HTTP 429 且业务码 10001「处理中」时的短暂等待与状态回读，不重复提交领取。
# 沿用上游 Linux CodeBuddy CLI 凭据路径、补登竞争态识别与明文凭据读取重试，不依赖 Electron 解密或 WORKBUDDY_EXE。
# --tasks accept 显式批量接取服务端未锁定的待接任务，逐批回读确认，仅接单，不上报事件或同意协议。
# first_buddy 的前置协议仍需本人处理；不因接单自动领取首只 Buddy。
# 可用 --tasks checkin,accept,claim,travel,buddy_info,badges 组合运行，默认任务保持原有集合。
# 原上游 auto/silent/silent-poll/silent-growth 的签到、成长查询和奖励由现有任务覆盖。
# 原上游 status 对应 --status，growth 对应显式任务筛选，doctor 可用断网预演检查凭据。
# 原每四小时维护发布计划 51 0,4,8,12,16,20 * * * 可在青龙为上述显式组合单独配置。
# 不导入上游客户端解密助手；本人从官方请求获取明文凭据，沿用维护版变量和获取方式。
# 合并来源：Peng-Can/local-daily-checkin，checkin.py（MIT）。
# --local-daily [run|status|credits] 为独立入口，兼容 run/status/credits 位置参数。
# --verify-wallet 核验签到资源包增长；credits / --expire 查询逐笔到期，--expiring-days N、--html、--json 可选。
# WORKBUDDY_ACCOUNTS 每行 uid|accessToken，只分割首个 |；兼容 WORKBUDDY_ACCESS_TOKEN + WORKBUDDY_UID。
# 凭据取自本人官方会话 Network 中的 X-User-Id 和 Authorization Bearer 值。
# 新入口可沿用 38 10 * * * 或来源 30 9 * * *，原入口调度保持发布计划 59 7,12 * * *。
# 仅配置新凭据且无参数时执行新入口；与原凭据并存时显式选择 --local-daily。
# =================================================================================
#  WorkBuddy 积分自动化引擎 (wb_engine.py)  ——  第三方逆向脚本（派生作品 / Derivative Work）
#
#  本文件派生自以下开源项目（均基于 MIT 许可证）：
#    · xz0609/workbuddy-checkin-ql   https://github.com/xz0609/workbuddy-checkin-ql
#        （该项目本身基于 L0NE-6/WorkBuddy-Daily，
#          https://github.com/L0NE-6/WorkBuddy-Daily）
#    · L0NE-6/WorkBuddy-Daily        https://github.com/L0NE-6/WorkBuddy-Daily
#
#  本仓库沿用 MIT 许可证，保留原作者版权声明；本仓库的修改与新增部分版权归
#  HonorC05 (workbuddy-auto-checkin) 所有。完整许可文本见仓库根目录 LICENSE；
#  第三方来源与版权归属
#  见 NOTICE。
#
#  免责声明：本脚本为第三方逆向实现，与 WorkBuddy / 腾讯官方无关；接口可能随时
#            失效，仅供个人学习与研究使用，请遵守相关平台规则与当地法律法规。
# =================================================================================
# 来源：L0NE-6/WorkBuddy-Daily，workbuddy_daily.py v3.36，MIT
# 合并参考：xmgzxmgz/workbuddy-checkin-qinglong，workbuddy_checkin.py（MIT）。
# 合并参考：Maquer/workbuddy-checkin，workbuddy_checkin.py，MIT
# 兼容 Maquer/workbuddy-checkin 的明文 auth/account 与扁平凭据导出（MIT）。
# 从本人官方授权响应取得明文 AT、可选 RT 和过期时间，从官方请求取得配套 UID。
# 每个非空行一个 JSON 对象填入 WORKBUDDY_SIGNIN_ACCOUNTS；可与原 JSON 账号同批运行。
# --wb-signin credit 只读查询两区余额；trial 仅领取国际试用包；refresh 仅显式轮换。
# --only N 可选择该入口的第 N 个账号。原 signin 定时时间可在青龙另设，命令使用 --wb-signin auto。
# 同应用参考：scripts/workbuddy_checkin.py、signin.py（MIT）；不合并 Qoder 或日志转发基础设施
"""合并参考：yellowcat-ai/ai-daily-checkin，workbuddy/scripts/workbuddy_checkin.py（MIT）。
新增 travel 独立入口默认只读；travel --travel-auto 才领取并派遣。
--travel-status 只读旅行详情；--location N 仅选择服务端提供的地点；--travel-auto 显式允许领奖后继续派遣。
不传新参数时保留维护版默认任务和先领奖、下轮再派遣的边界。
--check-only 兼容只读成长查询；--no-travel 跳过旅行；--no-notify 关闭青龙通知。
上游客户端内存扫描、DPAPI、DLL和私有推送模块不作为运行依赖；凭据获取沿用以下官方明文方式。
独立维护版。凭据：WORKBUDDY_REFRESH_TOKEN，每行 手机号:AT:RT、AT:RT、手机号:RT 或单个 JWT。
明文凭据可在本人已登录客户端认证信息中读取；加密信封不可使用，改从官方登录请求响应获取。
默认只执行签到、查询、已完成任务领奖及旅行；消耗资源、同意协议与模拟成长事件均需显式选择。
WORKBUDDY_TASKS / --tasks：逗号或空格分隔任务名；WORKBUDDY_SKIP_TASKS / --skip-tasks：排除。
WORKBUDDY_ALLOW_REPORT=1 才能执行成长事件任务；不表示真实桌面业务成功。
每日活跃 daily_activity 也需显式选择及 WORKBUDDY_ALLOW_REPORT=1；
WORKBUDDY_ACTIVITY_CHAT_FALLBACK=0 可关闭热力图未计分时的一次真实对话回退。
新增专家通过 WorkBuddy_Valorant、expert_use_maidehao、expert_use_douyinyin、
expert_use_shangjia_xuanchuan、expert_use_bowangwang 显式选择，均不加入默认任务。
默认任务保持 checkin、travel、claim、buddy_info、badges；第七环优先PC，保留小程序回退。
国内事件头与桌面指纹对齐官方 5.9.3（UA/commit/releaseDate/qimei36）。
国际版用 --intl，可单独沿用 0 7,12 * * * 调度，WORKBUDDY_INTL_TOKENS 每行 AT 或 备注|AT|uid|RT。
国际版与国内版凭据不通用；国际版仅配置 WORKBUDDY_TOKEN 时兼容单账号。
国际版默认探测及领奖；--keepalive 或 WORKBUDDY_INTL_KEEPALIVE=1 显式允许一次模型调用（可能消耗积分）。
--no-keepalive 优先关闭；WORKBUDDY_INTL_MODELS 逗号分隔模型链，保留上游四模型回退。
国际版 --refresh 显式轮换，WORKBUDDY_INTL_TOKEN_STORE 指向本人0600缓存，续期前检查可写。
WORKBUDDY_INTL_DRY_RUN=1 或 WORKBUDDY_DRY_RUN=1 完全断网预演。
国际版 AT/RT 从本人 www.workbuddy.ai 官方授权登录响应获取，不依赖登录脚本或本地应用执行。
夜猫子 black_cat 需单独按 30 23 * * * 调度。国际版凭据不通用；手动登录不合并。
新增 --school 为独立开学季入口，不串联日常任务，默认只查询服务端活动期与任务。
--school-tasks 可选 query、share、report、growth、claim、lottery，逗号分隔；未选择的动作绝不执行。
report 与 growth 另需 WORKBUDDY_ALLOW_REPORT=1；growth 仅处理已知 school_season 成长任务并领奖。
lottery 每轮最多 WORKBUDDY_SCHOOL_MAX_DRAWS 次（默认1，最多20）。
活动仅服务端 in_period=true 时执行；学生认证、协议确认和未知任务均留给本人。
开学季按原上游 3 0,8,16 * * * 单独建立 --school 调度；保留日常原定时。
凭据仍用国内版逐行变量；无桌面程序解密、本机导入或私有 auths 文件依赖。
WORKBUDDY_DRY_RUN=1：完全断网，不轮换令牌、不写文件、不发送实际通知。
续期令牌仅保存至本人指定 WORKBUDDY_TOKEN_STORE（0600）；默认不轮换尚有效的 AT。
--refresh 或只有 RT 时必须配置此路径，以免新 RT 丢失。不要将此文件上传公开仓库。
仅需 Python 标准库；无需桌面程序、登录脚本或私有仓库。
--credit-report：独立只读积分日报，支持国内版及 --intl；--json 输出脱敏套餐数值数组。
新增日报保留上游周期容量优先、累计容量回退、总用量补全算法，未知结构失败闭合。
--intl --trial：独立的一次性专家加油包领取，不执行每日奖励或模型保活，不加入默认定时任务。
trial 仅依据 HTTP 200 且业务码0确认领取；业务码14051确认此前已领取。
新增操作不接受 --refresh、--query 或显式任务/保活开关组合，避免意外串联变更。
原上游凭据目录、内置常驻 cron 与 Bark 专属推送不作为运行依赖：
凭据使用现有逐行变量，定时使用青龙，通知使用 notify.py；不打印令牌片段或自动禁用账号。
取得明文 AT/RT 后国内版使用 AT:RT；国际版使用 备注|AT|uid|RT 或单个 AT。
JSON 日报仅包含账号序号与数值，不输出服务端原始数据或套餐自由文本。
WORKBUDDY_MAKEUP_MAX_PER_RUN：可选，每轮最多补签几张（默认1，最多10）。
礼包/补偿先查 active/claimed/credit_num，再按回执 credit 或 already_claimed 确认；不写本地防重文件。
新增状态面板参考：xmgzxmgz/workbuddy-checkin-qinglong and its contributors（MIT）。
--status / -s：独立只读签到面板，--status --json 同时保留上游逐账号JSON结果。
面板显示奖励节点、周进度、最近14次打卡、积分、活动周期和网页操作提示。
兼容 WB_ACCESS_TOKENS / WB_ACCESS_TOKEN，每行 AT、uid:AT 或 备注:uid:AT，拒绝逗号分隔账号。
WB_USER_ID 仅用于单账号旧凭据；多个账号请逐行 uid:AT，避免混用身份。
AT 从本人官方网页开发者工具中签到请求的 Authorization Bearer 头取得，只复制值。
WB_PROXY 为可选本人代理地址；WB_RETRY 仅用于独立只读状态查询，默认2，范围0至5。
上游重复重试签到写请求的行为已移除，领取结果继续按维护版服务端回读核验。
新增参考归属：Maquer/workbuddy-checkin and its contributors（MIT）。


合并来源 Xriou/buddy-checkin/checkin.py（MIT），保留独立 Cookie 加油站签到。
--buddy-cookie 执行签到，--buddy-cookie --check 或 --check 仅查询。
BUDDY_COOKIE 每个非空行一个账号，填写完整 Cookie 值，不含 Cookie: 前缀。
本人登录 https://www.workbuddy.cn 后，从开发者工具 Network 中
POST /billing/meter/checkin-status 请求头复制 Cookie；失效后重新登录更新。
仅配置 Cookie 且无参数、无国内外令牌变量时兼容直接运行。
同时配置凭据时默认仍运行原日常入口，Cookie 入口须显式选择。
BUDDY_DRY_RUN=1 或 WORKBUDDY_DRY_RUN=1 使 Cookie 入口完全断网。
Cookie 入口可单独沿用 incoming 发布计划 54 10 * * *，不串联其他任务。
原 --login 改为本人手动取得 Cookie，无浏览器及 state.json 运行依赖。

MIT License
Attribution: L0NE-6/WorkBuddy-Daily and its contributors.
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
import sys, os, re, json, time, uuid, base64, hashlib, hmac
import argparse, datetime, pathlib, tempfile, fnmatch, math, random
import asyncio, builtins, contextlib, inspect, io
import fcntl
from urllib.parse import parse_qs, urlparse
# Standard-library HTTP compatibility layer: TLS verification, no redirects,
# bounded JSON/SSE responses, no inherited proxies, no external runtime dependency.
import urllib.request, urllib.error, urllib.parse, types


_QL_LOG_TITLE = 'WorkBuddy 国内版日常维护'
_QL_LOG_MODE_VARS = ('WORKBUDDY_DRY_RUN',)
_QL_LOG_SCHEMA = (('steps',), ('dailyAccountOutcomes', ''), ('accounts', 'accountCount', 'accountsTotal', 'accounts_total', 'accountTotal', 'account_count', 'configuredAccounts', 'totalAccounts'))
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
        if "skippedAccounts" in account_stats and "taskSuccess" in account_stats:
            account_stats = {
                "succeeded": account_stats["succeeded"], "alreadyComplete": 0,
                "skipped": account_stats["skippedAccounts"], "failed": account_stats["failed"],
            }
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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None
class _Response:
    def __init__(self, raw, streaming=False):
        self.raw = raw
        self.status_code = raw.code
        self.headers = raw.headers
        self.content = b''
        if not streaming:
            try:
                self.content = raw.read(4 * 1024 * 1024 + 1)
                if len(self.content) > 4 * 1024 * 1024:
                    raise RuntimeError('响应过大')
            finally:
                raw.close()
    def json(self):
        return json.loads(self.content.decode('utf-8'))
    def iter_lines(self, decode_unicode=False):
        size = 0
        started = time.monotonic()
        while True:
            if time.monotonic() - started > 90:
                raise RuntimeError('流式响应超时')
            line = self.raw.readline(1024 * 1024 + 1)
            if not line:
                break
            size += len(line)
            if size > 4 * 1024 * 1024 or len(line) > 1024 * 1024:
                raise RuntimeError('流式响应过大')
            line = line.rstrip(b'\r\n')
            yield line.decode('utf-8') if decode_unicode else line
    def __enter__(self):
        return self
    def __exit__(self, *args):
        self.raw.close()
class _Session:
    def __init__(self):
        self.headers = {}
        self.trust_env = False
    def request(self, method, url, **kwargs):
        if globals().get('DRY', False):
            raise SafeError('断网预演禁止 HTTP')
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != 'https' or parsed.username or parsed.password:
            raise SafeError('仅允许 HTTPS 官方接口')
        headers = dict(self.headers)
        headers.update(kwargs.get('headers') or {})
        if kwargs.get('params'):
            url += ('&' if '?' in url else '?') + urllib.parse.urlencode(kwargs['params'])
        data = None
        if kwargs.get('json') is not None:
            data = json.dumps(kwargs['json'], ensure_ascii=False).encode('utf-8')
            headers.setdefault('Content-Type','application/json')
        req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
        proxy = os.getenv('WB_PROXY', '').strip()
        proxy_map = {}
        if proxy:
            parsed_proxy = urllib.parse.urlparse(proxy)
            if parsed_proxy.scheme not in ('http', 'https') or not parsed_proxy.hostname:
                raise SafeError('WB_PROXY 必须为有效的 HTTP 或 HTTPS 代理地址')
            proxy_map = {'http': proxy, 'https': proxy}
        opener = urllib.request.build_opener(urllib.request.ProxyHandler(proxy_map), _NoRedirect())
        try:
            raw = opener.open(req, timeout=kwargs.get('timeout',25))
        except urllib.error.HTTPError as e:
            raw = e
        return _Response(raw, kwargs.get('stream',False))
    def get(self, url, **kwargs):
        return self.request('GET',url,**kwargs)
    def post(self, url, **kwargs):
        return self.request('POST',url,**kwargs)
requests = types.SimpleNamespace(Session=_Session, utils=types.SimpleNamespace(quote=urllib.parse.quote))
_expert_cache = None

TASK_ONLY = set()
TASK_SKIP = set()
class TransientError(RuntimeError):
    """网络/5xx 可重试错误。"""

BASE = "https://www.workbuddy.cn"

CBDOMAIN = "https://www.codebuddy.cn"

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) WorkBuddy/5.5.4 Chrome/138.0.7204.251 Electron/37.10.3 Safari/537.36"

TASK_NAME_CN = {
    "create_canvas": "设计创意模式",
    "playbook_prompt": "探索优秀灵感",
    "RichMeow_Chat": "桌面端对话",
    "Library_read": "体验资料库",
    "Expert_lighthouse": "腾讯轻量云专家",
    "Expert_Philanthropy": "公益专家",
    "Hp_Appearance": "和平精英主题",
    "Buddy_App": "发现应用",
    "Buddy_App_QQ": "企鹅教师助手",
    "Model_chat_GLM5.2": "GLM-5.2模型对话",
    "black_cat": "夜猫子活动",
    "Expert_team_use_3": "召唤3次专家团",
    "first_buddy": "领取Buddy",
    "chat_5": "和AI聊天5次",
    "skill_1": "尝鲜热门技能",
    "expert_5": "召唤5次专家",
    "template_5": "使用5个模板",
    "automation_1": "设置自动化任务",
    "workstation_expert": "工作台搭建师",
    "wb_wechat_oa_subscribe_task": "关注公众号",
    "Sequential_Tasks_1": "小程序对话",
    "Sequential_Tasks_2": "小程序专家对话",
    "Sequential_Tasks_3": "小程序对话5次",
    "Sequential_Tasks_4": "小程序定时任务",
    "Sequential_Tasks_5": "小程序GLM5.2",
    "Sequential_Tasks_6": "小程序对话10次",
    "Sequential_Tasks_7": "PC灵感功能",
    "school_season": "校园日活动",
}

def task_cn(code):
    return TASK_NAME_CN.get(code, code)

QQ_TPL = "cb_y5Dy46tPQGGWtueMxXbe"

EXPERT_MARKETPLACE_URL = "https://acc-1258344699.cos.accelerate.myqcloud.com/workbuddy/expert-marketplace/expert_center.json"

def _extract_name(val):
    if isinstance(val, dict):
        return val.get("zh", val.get("en", str(val)))
    return str(val)

def fetch_expert_marketplace():
    """拉取专家市场配置（带缓存）"""
    global _expert_cache
    if _expert_cache is not None:
        return _expert_cache
    try:
        s = requests.Session()
        s.trust_env = False
        s.headers.update({"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        r = s.get(EXPERT_MARKETPLACE_URL, timeout=15, verify=True)
        if r.status_code == 200:
            _expert_cache = r.json()
            return _expert_cache
    except Exception:
        pass
    return None

def get_team_experts(count=5):
    """专家团列表"""
    data = fetch_expert_marketplace()
    if not data:
        return []
    team = []
    for e in data.get("experts", []):
        meta = e.get("_meta", {})
        if meta.get("expertType") == "team" or e.get("expertType") == "team":
            team.append({"id": e["id"], "name": _extract_name(e.get("displayName", e.get("name", {}))),
                         "industryId": meta.get("industryId", e.get("industryId", "")),
                         "profession": _extract_name(e.get("profession", "")),
                         "defaultInitPrompt": _extract_name(e.get("defaultInitPrompt", ""))})
    return team[:count]

def get_normal_experts(count=10):
    """普通专家列表"""
    data = fetch_expert_marketplace()
    if not data:
        return []
    normal = []
    for e in data.get("experts", []):
        meta = e.get("_meta", {})
        if meta.get("expertType", e.get("expertType", "")) == "agent":
            normal.append({"id": e["id"], "name": _extract_name(e.get("displayName", e.get("name", {}))),
                           "industryId": meta.get("industryId", e.get("industryId", "")),
                           "profession": _extract_name(e.get("profession", "")),
                           "defaultInitPrompt": _extract_name(e.get("defaultInitPrompt", ""))})
    return normal[:count]

def get_template_scenes(count=5):
    """模板场景列表（失败时用内置兜底）"""
    data = fetch_expert_marketplace()
    fallback = [{"id": "01-ProductDesign", "name": "产品设计"}, {"id": "02-Marketing", "name": "营销文案"},
                {"id": "03-DataAnalysis", "name": "数据分析"}, {"id": "04-CodeReview", "name": "代码审查"},
                {"id": "05-Report", "name": "报告撰写"}]
    if not data:
        return fallback[:count]
    scenes = [{"id": c["id"], "name": _extract_name(c.get("name", {}))} for c in data.get("categories", [])[:count]]
    return scenes or fallback[:count]

THEME_KEY = "theme-tkmw7j"

LIB_DOC_URL = "https://www.workbuddy.cn/space/d/o0KWYeynteVv06UnAZqIFm"

SKILL_NAME = "algorithmic-trading"

SKILL_FALLBACK = ("skill_2097350077599879168", "润泽小馆·日报撰写")

REFRESH_URL = "https://copilot.tencent.com/v2/plugin/auth/token/refresh"

def _jwt_claims(tok):
    """本地解 JWT payload（不验签）：返回 dict；失败返回 {}。

    自包含（不依赖文件后面定义的辅助函数）——自举 _bootstrap_store() 在模块加载早期
    就会调到它。
    """
    try:
        seg = (tok or "").split(".")
        if len(seg) != 3:
            return {}
        s = seg[1]; s += "=" * (4 - len(s) % 4)
        d = json.loads(base64.urlsafe_b64decode(s))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}

def _token_kind(tok):
    """按 JWT 的 typ 判定类型：'AT'（typ=Bearer）/ 'RT'（typ=Offline）/ ''（未知）。

    实测 CN 站：AT=Bearer、RT=Offline——用户只粘一个 token 时靠它自动归位。
    """
    return {"Bearer": "AT", "Offline": "RT"}.get(str(_jwt_claims(tok).get("typ", "")), "")

def _token_user(tok):
    """从 token 的 preferred_username 取手机号（AT:RT 没写手机号时用）；取不到返回 ''。"""
    return str(_jwt_claims(tok).get("preferred_username") or "").strip()

def _jwt_payload_local(tok):
    """本地解 JWT payload（不验签，仅用于体检与取名）。失败返回 {}。"""
    try:
        seg = tok.split(".")
        if len(seg) != 3:
            return {}
        s = seg[1]; s += "=" * (4 - len(s) % 4)
        d = json.loads(base64.urlsafe_b64decode(s))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}

def _token_sanity(rt, at):
    """凭据本地体检：把 RT/AT 的结构问题翻译成可执行的排障提示（不联网）。

    合法 CN WorkBuddy 凭据（实测 2026-09-28）：
      · AT：RS256 JWT，typ=Bearer，iss=https://www.codebuddy.cn/auth/realms/copilot
      · RT：HS512 JWT，typ=Offline，iss/aud 同为上述 realm，azp=console
    服务端对不合规凭据只回一句 12153 ... token format error，这里提前说清楚是哪一种。
    """
    tips = []
    for name, tok in (("RT", rt), ("AT", at)):
        tok = (tok or "").strip()
        if not tok:
            continue
        if "$wbEncrypted" in tok or '"envelope"' in tok:
            tips.append("%s 是 WorkBuddy 5.6.2+ 的 AtRestEncryption 加密信封（不是明文 JWT）——密钥只驻留" 
                        "客户端进程内存，无法直接使用；请用 python workbuddy_login.py（短信登录）获取明文凭据" % name)
            continue
        if not tok.startswith("eyJ") or tok.count(".") != 2:
            tips.append("%s 不是 eyJ 开头的三段式 JWT（长度 %d）——被截断、带了引号/空格，或粘错了字段" % (name, len(tok)))
            continue
        pl = _jwt_payload_local(tok)
        typ = str(pl.get("typ", ""))
        iss = str(pl.get("iss", ""))
        if name == "RT" and typ and typ != "Offline":
            tips.append("RT 的 typ=%s（应为 Offline）——%s" % (
                typ, "很可能把 AT 粘到了 RT 位置，正确顺序是 手机号:AT:RT" if typ == "Bearer" else "字段粘错了"))
        if name == "AT" and typ and typ != "Bearer":
            tips.append("AT 的 typ=%s（应为 Bearer）——AT/RT 可能写反了" % typ)
        if iss and ("codebuddy.cn" not in iss):
            tips.append("%s 的签发域是 %s，不是 CN 站（www.codebuddy.cn/auth/realms/copilot）——国际版/其他应用的 token 在 CN 刷不了" % (name, iss[:70]))
    return tips

def jwt_user(tok):
    try:
        pay = tok.split(".")[1]; pay += "=" * (4 - len(pay) % 4)
        return json.loads(base64.urlsafe_b64decode(pay)).get("preferred_username", "?")
    except Exception:
        return "?"

def refresh_one(rt):
    """刷新单个RT，返回 (新AT, 新RT) 或 (None, 错误信息)"""
    s = requests.Session(); s.trust_env = False
    r = s.post(REFRESH_URL, json={}, timeout=20, verify=True,
               headers={"X-Refresh-Token": rt, "X-Auth-Refresh-Source": "plugin",
                        "Content-Type": "application/json"})
    d = r.json()
    inner = d.get("data") or {}
    if d.get("code") == 0 and inner.get("accessToken"):
        return inner["accessToken"], inner.get("refreshToken") or rt
    return None, str(d.get("msg", ""))[:120]

WRITE_GAP = 1.5

MP_CHAT_GAP = 45.0

def _parse_task_filter(raw):
    """解析子任务过滤串：逗号/顿号/空格分隔，大小写不敏感。"""
    return {x.strip().lower() for x in re.split(r"[,\uff0c\u3001\s]+", raw or "") if x.strip()}

def want(*codes):
    """子任务开关：WORKBUDDY_TASKS（白名单）/ WORKBUDDY_SKIP_TASKS（黑名单）。

    · 黑名单命中即跳过；白名单非空时未列出的也跳过（两者可叠加）
    · 代号大小写不敏感；常用别名：checkin 每日签到 / travel 旅行 / lottery 抽奖 /
      redeem 连登兑换 / gift 礼包补偿 / makeup 补签 / badges 徽章 / blindbox 盲盒 /
      buddy_info Buddy 信息 / desktop 桌面任务
    · 只影响「主动执行」：accept、领奖、前置补救（first_buddy）不受影响，
      因此被跳过的任务不会被完成，也就不会被领奖计入积分
    """
    if not TASK_ONLY and not TASK_SKIP:
        return True
    names = {str(c).strip().lower() for c in codes}
    if names & TASK_SKIP:
        return False
    if TASK_ONLY and not (names & TASK_ONLY):
        return False
    return True

def new_api(tok):
    s = requests.Session(); s.trust_env = False
    _uid = uid_of(tok)
    s.headers.update({"Authorization": "Bearer " + tok, "Content-Type": "application/json",
                      "Accept": "application/json, text/plain, */*", "Origin": BASE,
                      "Referer": BASE + "/profile/growth-center", "User-Agent": UA,
                      "X-User-Id": _uid})
    return s

def api_retry(s, method, url, body=None, retries=3, gap=1.0, **kw):
    """带指数退避重试的 API 请求：网络错误/5xx 自动重试，4xx 不重试。"""
    last_err = None
    for i in range(1, retries + 1):
        try:
            if method == "GET":
                r = s.get(url, timeout=25, verify=True, **kw)
            else:
                r = s.post(url, json=body, timeout=25, verify=True, **kw)
            if 500 <= r.status_code < 600 and i < retries:
                last_err = RuntimeError("http %s" % r.status_code)
                time.sleep(gap * i)
                continue
            return r
        except AccountRestricted:
            raise
        except Exception as e:
            last_err = e
            if i < retries:
                time.sleep(gap * i)
            continue
    if last_err:
        raise last_err
    return r

def interpret_failure(st, r_json):
    """结构化错误分类：返回 (描述, 是否应跳过该账号)。"""
    code = r_json.get("code") if isinstance(r_json, dict) else None
    msg = str(r_json.get("msg", "") or r_json.get("message", ""))[:120] if isinstance(r_json, dict) else str(r_json)[:80]
    if st == 401 or code in (401, "401", 40100, "40100"):
        return "401/40100 Token 失效或未绑定", True
    if st == 403:
        return "403 禁止访问", True
    if code in (41000, "41000"):
        return "41000 活动未开始或已结束", False
    if code in (40901, "40901"):
        return "40901 任务暂不可领取", False
    return "http=%s code=%s %s" % (st, code, msg), False

def uid_of(tok):
    try:
        return json.loads(base64.urlsafe_b64decode(tok.split(".")[1] + "==")).get("sub", "")
    except Exception:
        return ""

def nickname_of(tok):
    try:
        return json.loads(base64.urlsafe_b64decode(tok.split(".")[1] + "==")).get("nickname", "") or "用户"
    except Exception:
        return "用户"

def prog(s, code):
    try:
        r = s.get(BASE + "/v2/activity/growth/tasks", timeout=25, verify=True).json()
        for t in r.get("data", {}).get("tasks", []):
            if t.get("task_code") == code:
                pr = t.get("progress") or {}
                return t.get("accept_status", ""), pr.get("current"), pr.get("target")
    except Exception:
        pass
    return None, None, None

def _claim_response_ok(response, payload):
    """领取回执是否确认已处理（成功、幂等已领或明确 already claimed）。"""
    code = payload.get("code") if isinstance(payload, dict) else None
    data = payload.get("data") if isinstance(payload, dict) else None
    data = data if isinstance(data, dict) else {}
    message = str(payload.get("msg") or "").lower() if isinstance(payload, dict) else ""
    success = 200 <= response.status_code < 300 and _api_code_ok(code)
    already = (200 <= response.status_code < 300 and (
        bool(data.get("already_claimed"))
        or any(marker in message for marker in ("already", "已领取", "已领过"))))
    return success or already, data, message


def _claim_task_receipt(s, code):
    """M15 领奖：chat 域 400 时自动降级 web 域（x-client-platform: web）。"""
    r = s.post(BASE + "/activity/growth/tasks/%s/claim" % code, json={}, timeout=20, verify=True)
    if r.status_code == 400:
        # 降级 web 域
        r = s.post(BASE + "/activity/growth/tasks/%s/claim" % code, json={},
                   timeout=20, verify=True,
                   headers={"Origin": BASE, "Referer": BASE + "/profile/growth-center",
                            "x-client-platform": "web"})
    try:
        payload = r.json() or {}
    except Exception:
        payload = {}
    ok, data, message = _claim_response_ok(r, payload)
    already = bool(data.get("already_claimed")) or any(
        marker in message for marker in ("already", "已领取", "已领过"))
    return r.status_code, ok, already, data

def claim(s, code, log):
    http, ok, already, data = _claim_task_receipt(s, code)
    if already:
        log("   🎁领奖[%s]: 已领过" % code)
    elif ok and data.get("credit") is not None:
        log("   🎁领奖[%s]: +%s积分+%s能量" % (code, data.get("credit"), data.get("energy")))
    elif ok:
        log("   🎁领奖[%s]: 已处理，回执未提供实际到账额" % code)
    else:
        log("   领奖[%s]: 失败 HTTP %s" % (code, http))
    return ok

def report(s, uid, nick, events, base=None, headers=None):
    """events: list of dict；自动补全信封"""
    mid = derive_id(uid, "machine")   # 稳定指纹：同账号每次相同
    out = []
    for e in events:
        env = {"timestamp": int(time.time() * 1000), "reportDelay": 0,
               "userId": uid, "userNickname": nick,
               "ideName": "WorkBuddy", "ideType": "WorkBuddy",
               "ideVersion": DESKTOP_VERSION_CN,
               "machineId": mid, "sessionId": derive_id(uid, "session"),
               "mode": "CLOUD", "userAgent": WORKBUDDY_UA_CN, "os": "Win32", "arch": "x64",
               "osVersion": "10.0.28000", "timezone": "Asia/Shanghai",
               "product": "SaaS", "releaseDate": DESKTOP_RELEASE_CN,
               "commit": DESKTOP_COMMIT_CN, "qimei36": derive_id(uid, "qimei"),
               "extName": "workbuddy-desktop", "extVersion": DESKTOP_VERSION_CN,
               "cpuModel": "11th Gen Intel(R) Core(TM) i5-11320H @ 3.20GHz",
               "cpuCores": 8, "memorySize": 16}
        env.update(e)
        out.append(env)
    try:
        r = s.post((base or BASE) + "/v2/report", json=out, timeout=15,
                   headers=headers, verify=True)
        return r.status_code
    except Exception:
        return 0

def webchat2(s, conv_name, prompt, meta=None, model="glm-5.2"):
    """真实对话：返回 (conversationId, 回复正文, 服务端消息id)。

    服务端消息 id 取 SSE 首块的 "id"（形如 cmb-<32hex>）——上游 panel 实测：专家/技能类
    任务的 requestId / messageId 必须是真实会话的服务端 id，自造 uuid 不计数。
    """
    conv = s.post(BASE + "/console/webchat/conversations", json={"name": conv_name + "-" + str(uuid.uuid4())[:8]},
                  timeout=20, verify=True).json()
    conv_id = conv.get("data", {}).get("conversationId", "")
    if not isinstance(conv_id,str) or not conv_id:
        raise SafeError('服务端未返回有效会话标识')
    payload = {"messages": [{"role": "user", "content": prompt}], "model": model, "stream": True,
               "conversationId": conv_id}
    if meta:
        payload["_meta"] = meta
    headers = dict(s.headers); headers["Accept"] = "text/event-stream"
    txt = ""; srv_mid = ""
    try:
        with s.post(BASE + "/console/chat/completions", json=payload, timeout=90, verify=True,
                    stream=True, headers=headers) as r:
            for line in r.iter_lines(decode_unicode=True):
                if line and line.startswith("data: "):
                    d = line[6:]
                    if d.strip() in ("[DONE]", "[完成]", "[✅完成]"):
                        break
                    try:
                        jj = json.loads(d)
                        if not srv_mid and jj.get("id"):
                            srv_mid = str(jj["id"])
                        for c in jj.get("choices", []):
                            cp = c.get("delta", {}).get("content", "")
                            if cp:
                                txt += cp
                    except Exception:
                        pass
    except Exception:
        pass
    finally:
        # Stop this invocation's conversation; never touch other user sessions.
        s.post(BASE + '/console/webchat/conversations/' + urllib.parse.quote(conv_id,safe='') + '/stop',
               json={}, timeout=15, verify=True)
    return conv_id, txt, srv_mid

def webchat(s, conv_name, prompt, meta=None, model="glm-5.2"):
    """真实对话（兼容包装）：返回 (conversationId, 回复正文)。"""
    conv_id, txt, _ = webchat2(s, conv_name, prompt, meta=meta, model=model)
    return conv_id, txt

def chat_request_events(uid, nick, conv_id, prompt, txt, mode="craft"):
    now = int(time.time() * 1000)
    rid = "cmb-" + str(uuid.uuid4())
    common = {"userId": uid, "userNickname": nick, "ideName": "web-Agents", "ideType": "web-Agents",
              "machineId": derive_id(uid, "machine"), "mode": "CLOUD", "userAgent": UA, "os": "Win32",
              "timezone": "Asia/Shanghai"}
    return [
        {"eventCode": "chat_request_send", "timestamp": now, "reportDelay": 0, **common,
         "mode": mode,
         "conversationId": conv_id, "requestId": rid, "requestModelId": "glm-5.2",
         "requestModelName": "GLM-5.2", "inputLength": len(prompt), "customAgentName": ""},
        {"eventCode": "chat_request_response", "timestamp": now + 100, "reportDelay": 0, **common,
         "conversationId": conv_id, "requestId": rid, "requestModelId": "glm-5.2",
         "requestModelName": "GLM-5.2", "toolCallCount": 0, "inputToken": max(1, len(prompt) // 4),
         "outputToken": max(1, len(txt) // 4), "totalToken": max(2, (len(prompt) + len(txt)) // 4)},
        {"eventCode": "chat_message_send", "timestamp": now + 50, "reportDelay": 0, **common,
         "conversationId": conv_id, "requestId": rid, "messageId": "cmb-" + str(uuid.uuid4()),
         "requestModelId": "glm-5.2", "requestModelName": "GLM-5.2", "historyCount": 1,
         "isContextTruncated": False, "currentStepCount": 1, "traceId": rid, "rootRequestId": rid,
         "parentConversationId": conv_id, "agentName": "cli", "agentType": "main"}], rid

def _json_or_empty(r):
    """容错取 JSON：非 JSON 响应（401/403 空体、HTML 错误页）返回 {}，不抛异常。

    背景（issue #12/#13）：AT/RT 失效时上游返回非 JSON，旧代码直接 .json() 会把
    JSONDecodeError 抛出 run_account，整个运行崩掉、后续账号全部丢失。
    """
    try:
        d = r.json()
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}

def _clean_num(v):
    """把数值清理成简洁显示：整数去小数点；非整数最多 2 位小数，去掉尾 0。
    （API 返回值可能是 str/float，且带浮点二进制噪声如 390.67000198 → 390.67）"""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    r = round(f, 2)
    if r == int(r):
        return str(int(r))
    return ("%.2f" % r).rstrip("0").rstrip(".")

def mask_phone(s):
    """手机号脱敏：隐藏中间 7 位，保留前 2 后 2（如 13800138000 → 13*******00）。
    非 11 位数字原样返回（如账号名"账号1"、昵称等不受影响）。"""
    s = str(s).strip()
    if len(s) == 11 and s.isdigit():
        return s[:2] + "*******" + s[-2:]
    return s

def queryCredits(s):
    """积分查询：剩余积分合计 + 各套餐明细（对齐客户端 App 顶部显示的剩余积分）。

    App 顶部"剩余积分"= 所有套餐 CycleRemainCapacity 之和（如 2425.4 = 主套餐1925.4
    + 加量包1 500 + 加量包2 0），脚本改为合计在前、明细在后，避免"看着不匹配"。
    """
    try:
        # 瞬时错误（网络/5xx）有界重试：2s/4s 退避，业务错误不重试（上游 panel 同款口径）
        r = api_retry(s, "POST", BASE + "/billing/meter/get-user-resource-summary", body={},
                      retries=3, gap=2.0).json()
        pkgs = r.get("data", {}).get("Packages", [])
        paid = r.get("data", {}).get("IsPaidUser")
        total_remain = 0.0
        out = []
        for i, p in enumerate(pkgs):
            remain_f = float(p.get("CycleRemainCapacity", 0) or 0)
            total_f = float(p.get("CycleTotalCapacity", 0) or 0)
            used_f = float(p.get("CycleUsedCapacity", 0) or 0)
            total_remain += remain_f
            pkg_name = "主套餐" if i == 0 else "加量包%d" % i
            out.append("%s剩余%s(共%s,已用%s)" % (pkg_name,
                       _clean_num(remain_f), _clean_num(total_f), _clean_num(used_f)))
        if not out:
            return "暂无套餐", paid
        return ("剩余积分合计%s（%s）" % (_clean_num(total_remain), "；".join(out))), paid
    except Exception as e:
        return "查询失败:" + str(e)[:40], False

def queryUsage(s):
    """用量查询：资源总数/总用量"""
    try:
        r = api_retry(s, "POST", BASE + "/billing/meter/get-user-resource", body={},
                      retries=3, gap=2.0).json()
        resp = r.get("data", {}).get("Response", {}).get("Data", {}) or {}
        return "共%d类资源，本月已使用%s次" % (resp.get("TotalCount", "?"), resp.get("TotalDosage", "?"))
    except Exception:
        return "用量数据延迟2-3小时"

def _checkin_activity_warn(sd):
    """签到活动到期预警（只读判断，对齐上游 checkin_activity.go 口径）。

    CN 字段：active / end_time（"YYYY-MM-DD HH:MM:SS" CST）/ activity_name。
    距 end_time 不足 7 天、或活动已关闭时给出提示，避免“活动结束才发现收入断档”。
    """
    import datetime
    name = sd.get("activity_name") or "签到活动"
    if sd.get("active") is False:
        return "⚠️%s已结束" % name
    raw = str(sd.get("end_time") or "")
    if len(raw) < 19:
        return ""
    try:
        end = datetime.datetime.strptime(raw[:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return ""
    days = (end - beijing_now().replace(tzinfo=None)).total_seconds() / 86400.0
    if days < 0:
        return "⚠️%s已到期" % name
    if days <= 7:
        # 当日用「今日」，其余直接给日期（天数四舍五入容易歧义）
        when = "今日" if end.date() == beijing_today() else "%d-%d" % (end.month, end.day)
        return "⚠️%s%s结束" % (name, when)
    return ""

def _checkin_status(s):
    """签到活动读数（只读）：streak_days / total_credits / is_streak_day / next_streak_day / end_time。

    与成长中心的「活跃连签」（/v2/activity/growth/streak，热力墙/使用事件驱动）是两套
    完全不同的指标——日志/推送里一律写作「签到连签」以免混淆（issue #21）。
    """
    try:
        return (s.post(BASE + "/v2/billing/meter/checkin-activity-status", json={}, timeout=20,
                       verify=True).json().get("data") or {})
    except Exception:
        return {}

def _checkin_tail(s):
    """签到活动读数尾注：签到连签 / 累计积分 / 连签奖励日 / 到期预警（只读，失败返回空串）。

    上游多仓共用口径：POST /v2/billing/meter/checkin-activity-status 返回
    today_checked_in / streak_days / total_credits / is_streak_day / next_streak_day。
    """
    try:
        sd = _checkin_status(s)
        parts = []
        if sd.get("streak_days") is not None:
            parts.append("签到连签%s天" % sd["streak_days"])
        if sd.get("total_credits") is not None:
            parts.append("累计%s" % sd["total_credits"])
        if sd.get("is_streak_day"):
            parts.append("🎉今日为连签奖励日")
        elif sd.get("next_streak_day"):
            parts.append("距下一连签奖励 %s 天" % sd["next_streak_day"])
        warn = _checkin_activity_warn(sd)
        if warn:
            parts.append(warn)
        return "（%s）" % "，".join(parts) if parts else ""
    except Exception:
        return ""

def t_sign(s, uid, nick, log):
    """每日签到 + 签到活动读数（连签天数 / 累计积分 / 连签奖励日）

    daily-checkin 对瞬时错误（网络/5xx）有界重试 2 次（2s/4s）——上游 panel 口径：
    业务错误（今天已签到/4xx）不重试，避免把幂等拒绝当成失败反复打上游。
    """
    credit = None; msg = ""
    try:
        d = api_retry(s, "POST", BASE + "/v2/billing/meter/daily-checkin", body={},
                      retries=3, gap=2.0).json()
        if d.get("code") in (0, 200):
            credit = (d.get("data") or {}).get("credit")
        msg = (d.get("msg") or "")[:40]
    except Exception:
        msg = "签到请求失败（网络/5xx 重试后仍失败）"
    tail = _checkin_tail(s)
    if credit is not None:
        log("   ✅签到成功 +%s积分%s" % (credit, tail))
    else:
        log("   ✅签到: %s%s" % (msg or "今天已签到，请明天再来", tail))

def t_team_3(s, uid, nick, log):
    """召唤3次专家团：真实团队对话+全字段遥测"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    teams = get_team_experts(10)
    if not teams:
        return
    for rd in range(3):
        st, cur, tgt = prog(s, "Expert_team_use_3")
        if st in ("completed", "claimed") or (cur or 0) >= (tgt or 3):
            break
        team = teams[rd % len(teams)]
        prompt = "你好，请简单介绍一下你们团队能帮我做什么，回答OK即可"
        req_id = str(uuid.uuid4()); msg_id = "cmb-" + str(uuid.uuid4())
        ge = [{"eventCode": "ExpertActualUse", "id": team["id"],
               "extra": {"name": team["name"], "expertTitle": team.get("profession", ""),
                         "type": team.get("industryId", "") or "", "expertType": "team",
                         "source": "builtin", "version": "", "cost": 8, "characterCount": len(prompt),
                         "requestId": req_id, "messageId": msg_id,
                         "requestModelId": "glm-5.2", "requestModelName": "GLM-5.2"},
               "expertType": "team"}]
        meta = {"codebuddy.ai": {"growthEvent": json.dumps(ge, ensure_ascii=False), "promptRequestId": req_id,
                                 "clientSendTime": int(time.time() * 1000), "userId": uid,
                                 "mode": "craft", "model": "glm-5.2", "expertId": team["id"],
                                 "expert": {"id": team["id"], "name": team["name"],
                                            "profession": team.get("profession", ""), "prompt": prompt[:50]},
                                 "tags": ["expert:" + team["id"]]}}
        conv_id, txt = webchat(s, "team", prompt, meta)
        report(s, uid, nick, [{"eventCode": "expert_actual_use", "id": team["id"], "name": team["name"],
                               "expertTitle": team.get("profession", ""), "type": team.get("industryId", "") or "",
                               "expertType": "team", "source": "builtin", "version": "", "cost": 8,
                               "characterCount": len(prompt), "conversationId": conv_id, "requestId": req_id,
                               "messageId": msg_id, "requestModelId": "glm-5.2", "requestModelName": "GLM-5.2"}])
        time.sleep(5)
    st, cur, tgt = prog(s, "Expert_team_use_3")
    log("   召唤3次专家团: %s %s/%s" % (st, cur, tgt))

def t_buddy_apps(s, uid, nick, log):
    """发现应用/企鹅教师助手：desktop_buddy5_sequence + report_desktop_events"""
    for task in ("Buddy_App", "Buddy_App_QQ"):
        st, cur, tgt = prog(s, task)
        if st in ("completed", "claimed"):
            continue
        buddy_id = QQ_TPL if "QQ" in task else "buddy-app-default"
        buddy_name = "企鹅教师助手" if "QQ" in task else "发现应用"
        evs = desktop_buddy5_sequence(uid, nick, buddy_id, buddy_name)
        try:
            report_desktop_events(s, uid, nick, evs)
            log("   %s: buddyapp 五连 OK" % task)
            time.sleep(WRITE_GAP)
        except Exception as e:
            log("   %s: buddyapp failed %s" % (task, str(e)[:60]))
    log("   发现应用/企鹅教师助手: %s / %s" % (prog(s, "Buddy_App")[0], prog(s, "Buddy_App_QQ")[0]))

def _fetch_hp_theme(s):
    """appearance/resources 目录里找和平精英主题 → (resource_key, meta)；失败回落内置表。

    上游多仓共用口径：POST /v2/operation-platform/appearance/resources
    {platform:client, kind:theme, version, lang} → resources[] 含 id/name/vip_level/series。
    """
    try:
        d = s.post(BASE + "/v2/operation-platform/appearance/resources",
                   json={"platform": "client", "kind": "theme", "version": "5.5.6", "lang": "zh-CN"},
                   timeout=20, verify=True).json()
        for x in ((d.get("data") or {}).get("resources") or []):
            nm = x.get("name") or ""
            if "和平精英" in nm or "pubg" in (x.get("id") or "").lower():
                return x.get("id") or THEME_KEY, {"name": nm,
                                                      "vipLevel": x.get("vip_level", "free"),
                                                      "series": x.get("series", "craft")}
    except Exception:
        pass
    return THEME_KEY, {"name": "和平精英激战金秋", "vipLevel": "free", "series": "craft"}

def t_theme(s, uid, nick, log):
    """和平精英主题（Hp_Appearance）：主题目录取真 resource_key + meta，set 后补 skin_apply 事件"""
    st, cur, tgt = prog(s, "Hp_Appearance")
    if st is None:
        log("   和平精英主题: 不在任务列表，跳过")
        return
    if st in ("completed", "claimed"):
        log("   和平精英主题: 已 %s" % st)
        return
    key, meta = _fetch_hp_theme(s)
    r = s.post(BASE + "/portal/user-asset/appearance/set", json={"kind": "theme", "resource_key": key},
               timeout=20, verify=True)
    if r.json().get("code") == 0:
        time.sleep(2)
        report(s, uid, nick, [{"eventCode": "appearance_skin_apply", "action": "apply",
                               "source": "settings_close", "id": key,
                               "vipLevel": meta["vipLevel"], "series": meta["series"],
                               "type": "personal"}])
        time.sleep(6)
    log("   和平精英主题: %s" % prog(s, "Hp_Appearance")[0])

def t_library(s, uid, nick, log):
    st, cur, tgt = prog(s, "Library_read")
    if st is None:
        log("   体验资料库: 不在任务列表，跳过")
        return
    if st in ("completed", "claimed"):
        log("   体验资料库: 已 %s" % st)
        return
    report_web_event(s, uid, nick, "web_element_click", LIB_DOC_URL,
                     "library_doc_intro_click", "WorkBuddy资料库介绍")
    time.sleep(6)
    log("   体验资料库: %s" % prog(s, "Library_read")[0])

def t_chat_n(s, uid, nick, log, code, n, prompts):
    """通用聊天任务: chat_5 / Model_chat_GLM5.2"""
    for i in range(n):
        st, cur, tgt = prog(s, code)
        if st in ("completed", "claimed") or (cur or 0) >= (tgt or n):
            break
        conv_id, txt = webchat(s, code, prompts[i % len(prompts)])
        if txt:
            evs, _ = chat_request_events(uid, nick, conv_id, prompts[i % len(prompts)], txt)
            report(s, uid, nick, evs)
        time.sleep(4)
    st, cur, tgt = prog(s, code)
    log("   %s: %s %s/%s" % (code, st, cur, tgt))

def t_black_cat(s, uid, nick, log):
    st, cur, tgt = prog(s, "black_cat")
    if st in ("completed", "claimed"):
        log("   夜猫子: 已 %s %s/%s" % (st, cur, tgt))
        return
    if not within_night_window():
        # 显式用北京时间：GitHub Actions runner 是 UTC，localtime() 会误导排查
        log("   夜猫子: 仅23:00-08:00计数（CST），当前北京时间%d点，跳过" % beijing_now().hour)
        return
    prompts = ["今天天气怎么样？", "1+1等于几？", "讲个笑话"]
    # 官方规则：每天完成 1 次对话、累计满 3 天（≠ 一晚聊 3 次）。
    # 因此有响应即 break（当日计数已完成），首次失败最多重试 2 次（合计 3 次尝试）。
    for attempt in range(3):
        conv_id, txt = webchat(s, "night", prompts[attempt % len(prompts)])
        if txt:
            evs, _ = chat_request_events(uid, nick, conv_id, "聊天", txt, mode="night")
            report(s, uid, nick, evs)
            log("   夜猫子: 第%d次对话 ✅（回复%d字）——当日计数完成" % (attempt + 1, len(txt)))
            break
        log("   夜猫子: 第%d次对话 ❌（无回复，%s）" % (
            attempt + 1, "将重试" if attempt < 2 else "已达重试上限"))
        time.sleep(5)
    st, cur, tgt = prog(s, "black_cat")
    log("   夜猫子: %s %s/%s（每日1次×累计3天）" % (st, cur, tgt))

def t_expert_5(s, uid, nick, log):
    """召唤5次专家：普通专家遥测"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    experts = get_normal_experts(20)
    st0, cur0, tgt0 = prog(s, "expert_5")
    need = max(0, (tgt0 or 5) - (cur0 or 0))
    if st0 in ("completed", "claimed"):
        need = 0
    for i in range(need):
        st, cur, tgt = prog(s, "expert_5")
        if st in ("completed", "claimed") or (cur or 0) >= (tgt or 5):
            break
        e = experts[i % len(experts)] if experts else {"id": "expert-" + str(uuid.uuid4())[:8], "name": "Expert", "profession": ""}
        report(s, uid, nick, [
            {"eventCode": "expert_summoned", "id": e["id"], "name": e["name"], "type": "agent",
             "expertTitle": e.get("profession", ""), "expertType": "agent"},
            {"eventCode": "expert_actual_use", "id": e["id"], "name": e["name"], "type": e.get("industryId", "") or "",
             "expertType": "agent", "source": "builtin", "version": "", "cost": 0, "characterCount": 12,
             "conversationId": "conv-" + str(uuid.uuid4()), "requestId": str(uuid.uuid4()),
             "messageId": "msg-" + str(uuid.uuid4()),
             "requestModelId": "deepseek-v4-flash", "requestModelName": "DeepSeek V4 Flash"}])
        time.sleep(3)
    st, cur, tgt = prog(s, "expert_5")
    log("   召唤5次专家: %s %s/%s" % (st, cur, tgt))

def _fetch_scenes(s):
    """GET /console/as/support/scenes → [(id, name)]；拉不到则用内置表（实测线上 id）。"""
    try:
        r = s.get(BASE + "/console/as/support/scenes?locale=zh-CN", timeout=20, verify=True).json()
        out = [(str(x["id"]), x.get("name") or "")
               for x in ((r.get("data") or {}).get("scenes") or []) if x.get("id") is not None]
        if out:
            return out
    except Exception:
        pass
    return [("0", "幻灯片"), ("4", "深度研究"), ("8", "数据分析"), ("16", "设计"), ("20", "日常开发")]

def t_template_5(s, uid, nick, log):
    """使用5个模板：真实场景 id（/console/as/support/scenes）+ 事件组上报

    上游实测：一组 agent_task_created_with_template + template_used 计 1/5 进度；
    template_id 服务端不校验真实性，但用真实场景 id 更稳（旧版写死的 01-ProductDesign
    形态并不存在于线上场景表）。
    """
    scenes = _fetch_scenes(s)[:5]
    for tid, tname in scenes:
        st, cur, tgt = prog(s, "template_5")
        if st in ("completed", "claimed") or (cur or 0) >= (tgt or 5):
            break
        rid = "wb2api-tpl-%d-%s" % (int(time.time() * 1000), tid)
        report(s, uid, nick, [
            {"eventCode": "agent_task_created", "source": "CLOUD", "name": "", "mode": "craft",
             "requestModelId": "default", "action": tid, "has_template": True, "template_id": tid,
             "template_name": tname, "requestId": rid},
            {"eventCode": "agent_task_created_with_template", "templateId": tid, "templateName": tname,
             "template_id": tid, "mode": "working", "isCustomModel": True, "id": tid, "name": tname,
             "requestId": rid},
            {"eventCode": "template_used", "template_id": tid, "templateId": tid,
             "templateName": tname, "task_mode": "working", "id": tid, "name": tname,
             "source": "growth-center"},
            {"eventCode": "playbook_prompt_send", "ext1": str(uuid.uuid4()), "requestId": rid,
             "id": tid, "name": tname, "type": "other", "promptLength": 30, "isOfficial": 1,
             "source": "growth-center"}])
        time.sleep(2)
    st, cur, tgt = prog(s, "template_5")
    log("   使用5个模板: %s %s/%s" % (st, cur, tgt))

PLAYBOOK_CASE = {"id": "01-ProductDesign", "name": "产品设计", "type": "document"}

def _desktop_run(s, uid, nick, conv_name, prompt, extra_events):
    """真实对话 + 6 连桌面链 + 追加事件（桌面域上报）；返回是否已发出。"""
    try:
        cid, _t, mid = webchat2(s, conv_name, prompt)
        if not (cid and mid):
            return False
        evs = desktop_chat_sequence(uid, nick, cid, mid, mid)
        evs.extend(extra_events(cid, mid))
        report_desktop_events(s, uid, nick, evs)
        time.sleep(3)
        return True
    except Exception:
        return False

def t_canvas_automation(s, uid, nick, log):
    """设计创意模式 + 自动化任务 + 优秀灵感

    画布 / 灵感优先走「真实对话 + 桌面链 + 专属事件组」：上游 task-auto / task_runner 实测形状
    为 wbx_design_canvas_task_create(+open) 与 playbook_cta_click/playbook_prompt_send 挂在真实
    conversationId/requestId 上；未点亮时回落旧的 web 域裸事件。自动化任务用真实 rrule 对象形状。
    """
    if prog(s, "create_canvas")[0] not in ("completed", "claimed"):
        def _canvas_evs(cid, mid):
            return [{"eventCode": "wbx_design_canvas_task_create", "conversationId": cid, "requestId": mid,
                     "source": "summon_keyword", "isCustomModel": False, "name": "", "inputLength": 12,
                     "id": "wbx-canvas-%d" % int(time.time() * 1000), "cost": 0, "isSuccessful": True},
                    {"eventCode": "wbx_design_canvas_open", "conversationId": cid, "requestId": mid,
                     "id": "ardot-file-" + mid[-8:], "source": "summon_keyword", "type": "page",
                     "cost": 13000, "isSuccessful": True}]
        if not _desktop_run(s, uid, nick, "canvas", "帮我在设计创意画布里做一张活动海报", _canvas_evs) \
                or prog(s, "create_canvas")[0] not in ("completed", "claimed"):
            report(s, uid, nick, [{"eventCode": "agent_task_created", "source": "CLOUD", "name": "", "mode": "craft",
                                   "requestModelId": "default", "task_mode": "design"},
                                  {"eventCode": "wbx_design_canvas_task_create"}])
            time.sleep(3)
    st, cur, tgt = prog(s, "automation_1")
    if st not in ("completed", "claimed"):
        report(s, uid, nick, [{"eventCode": "agent_task_created", "source": "CLOUD", "name": "", "mode": "craft",
                               "requestModelId": "default", "task_mode": "automation",
                               "isAutomationBackground": True},
                              {"eventCode": "automated_task_create_suc", "action": "create",
                               "name": "每周五自动生成周报", "source": "manually",
                               "modelId": "deepseek-v4-flash", "modelIsThinking": False,
                               "expertId": "", "expertMarketplace": "", "connectorIds": "",
                               "connectorCount": 0, "skills": "", "skillCount": 0,
                               "scheduleType": "recurring", "pushToWeChat": False,
                               "pushToWecomBot": False,
                               "schedule": {"type": "recurring",
                                            "rrule": "FREQ=WEEKLY;BYDAY=FR;BYHOUR=9;BYMINUTE=0"},
                               "prompt": "每周五自动整理本周工作，生成一份周报。"},
                              {"eventCode": "automated_task_execute", "action": "execute"}])
        time.sleep(3)
    if prog(s, "playbook_prompt")[0] not in ("completed", "claimed"):
        def _pb_evs(cid, mid):
            payload = {"id": PLAYBOOK_CASE["id"], "name": PLAYBOOK_CASE["name"],
                       "type": PLAYBOOK_CASE["type"], "categoryId": "", "categoryName": ""}
            ev1 = {"eventCode": "web_element_click", "pageName": "playbook_detail",
                   "elementId": "playbook_ctaClick", "elementName": PLAYBOOK_CASE["name"],
                   "source": "discover"}
            ev2 = dict(payload); ev2.update({"eventCode": "playbook_cta_click", "source": "discover",
                                            "position": 0})
            ev3 = dict(payload); ev3.update({"eventCode": "playbook_prompt_send", "conversationId": cid,
                                            "requestId": mid, "promptLength": 30, "isOfficial": 1,
                                            "skills": "", "skillNames": "", "expertId": "",
                                            "expertName": "", "query": "", "source": "discover",
                                            "ext1": "discover"})
            return [ev1, ev2, ev3]
        if not _desktop_run(s, uid, nick, "playbook", "用这个案例帮我做一个同款", _pb_evs) \
                or prog(s, "playbook_prompt")[0] not in ("completed", "claimed"):
            report(s, uid, nick, [{"eventCode": "playbook_prompt_send", "ext1": str(uuid.uuid4()),
                                   "requestId": str(uuid.uuid4()), "id": PLAYBOOK_CASE["id"],
                                   "name": PLAYBOOK_CASE["name"],
                                   "type": "other", "promptLength": 30, "isOfficial": 1,
                                   "source": "growth-center"}])
            time.sleep(3)
    log("   设计/自动化/灵感: %s / %s / %s" % (prog(s, "create_canvas")[0], prog(s, "automation_1")[0],
                                             prog(s, "playbook_prompt")[0]))

def t_glm52(s, uid, nick, log):
    t_chat_n(s, uid, nick, log, "Model_chat_GLM5.2", 1, ["你好，请介绍一下你自己"])
    t_chat_n(s, uid, nick, log, "chat_5", 5, ["你好", "今天天气怎么样？", "1+1等于几？", "Python是什么？", "推荐一本好书"])

def t_lottery(s, uid, nick, log):
    """抽奖：查剩余次数并全部抽完"""
    try:
        r = s.get(BASE + "/v2/activity/growth/lottery/chances", timeout=20, verify=True).json()
        cd = r.get("data", {})
        chances = cd.get("balance", cd.get("chances", cd.get("remaining", 0)))
        if not chances:   # 备用口径：/lottery/summary 的 chances
            try:
                sd = s.get(BASE + "/v2/activity/growth/lottery/summary", timeout=20,
                         verify=True).json().get("data") or {}
                chances = sd.get("chances", sd.get("balance", 0))
            except Exception:
                chances = 0
        if not chances or chances <= 0:
            log("   🎰抽奖: 无次数")
            return
        won = []
        for i in range(int(chances)):
            if i > 0:
                time.sleep(2)
            rr = s.post(BASE + "/v2/activity/growth/lottery/draw",
                        json={"client_token": "draw-" + str(uuid.uuid4())}, timeout=20, verify=True).json()
            if rr.get("code") == 0:
                dd = rr.get("data", {})
                prize = str(dd.get("prize_name", dd.get("name", "?")))
                if dd.get("prize_type") == "physical":
                    prize += "（实物奖，需在成长中心填写收货地址）"
                won.append(prize)
            else:
                log("   🎰抽奖失败: %s" % str(rr.get("msg", ""))[:40])
                break
        log("   🎰抽奖: %s" % ("、".join(won) if won else "无结果"))
    except Exception as e:
        log("   🎰抽奖异常: %s" % str(e)[:50])

def t_blindbox(s, uid, nick, log):
    """盲盒：能量足够就开（每次10能量，最多开5次）"""
    try:
        q = s.get(BASE + "/v2/activity/growth/buddy/quota", timeout=20, verify=True).json()
        qd = q.get("data", {})
        affordable = qd.get("affordable", 0)
        if not affordable or affordable <= 0:
            log("   📦盲盒: 能量不足 (%s/10)" % qd.get("balance", "?"))
            return
        n = min(affordable, 5)
        got = []
        for _ in range(n):
            rr = s.post(BASE + "/v2/activity/growth/buddy/open", json={"count": 1}, timeout=20, verify=True).json()
            if rr.get("code") == 0:
                results = rr.get("data", {}).get("results", [])
                if results:
                    it = results[0]
                    ins = it.get("instance", {}); tpl = it.get("template", {})
                    got.append("%s(%s)" % (ins.get("name", tpl.get("name", "?")), ins.get("rarity", tpl.get("rarity", ""))))
            else:
                break
            time.sleep(1.5)
        log("   📦盲盒: %s" % ("、".join(got) if got else "开启失败"))
    except Exception as e:
        log("   📦盲盒异常: %s" % str(e)[:50])

def t_buddy_info(s, uid, nick, log):
    """Buddy 信息"""
    try:
        r = s.get(BASE + "/v2/activity/growth/buddy/info", timeout=20, verify=True).json()
        if r.get("code") == 0:
            b = r.get("data", {}).get("buddy", r.get("data", {}))
            log("   🐱Buddy: %s (%s)%s" % (b.get("name", "?"), b.get("rarity", ""),
                                           ", " + b.get("personality") if b.get("personality") else ""))
    except Exception:
        pass

def t_redeem(s, uid, nick, log, streak_days=None):
    """连登奖励兑换（7d/14d/28d 三档）

    以服务端 `redemption_status` 为准（上游 panel 实测：tier_7d/14d/28d_status =
    available / claimed / locked），已领取的档位不再发请求；本地连签天数仅作兜底。
    每次都必须用新的 client_token——复用旧键会被幂等去重吞掉本次领取。
    """
    tiers = [("7d", 7, "入门"), ("14d", 14, "进阶"), ("28d", 28, "巅峰")]
    status = {}
    try:
        stt = s.get(BASE + "/v2/activity/growth/streak", timeout=20, verify=True).json().get("data") or {}
        rs = stt.get("redemption_status") or {}
        status = {"7d": rs.get("tier_7d_status", ""), "14d": rs.get("tier_14d_status", ""),
                  "28d": rs.get("tier_28d_status", "")}
    except Exception:
        pass
    if not any(status.values()):   # 备用口径：/redeem/summary 的 starter/advanced/legendary_status
        try:
            rm = s.get(BASE + "/v2/activity/growth/redeem/summary", timeout=20,
                     verify=True).json().get("data") or {}
            for tier, key in (("7d", "starter"), ("14d", "advanced"), ("28d", "legendary")):
                if rm.get(key + "_status"):
                    status[tier] = rm[key + "_status"]
        except Exception:
            pass
    for tier, need, label in tiers:
        tst = status.get(tier, "")
        if tst == "claimed":
            log("   🎁兑换%s档: 已兑换过" % label)
            continue
        if tst == "locked" or (streak_days is not None and streak_days < need):
            continue
        rr = s.post(BASE + "/v2/activity/growth/redeem",
                    json={"tier": tier, "client_token": "redeem-" + tier + "-" + str(uuid.uuid4())},
                    timeout=20, verify=True).json()
        code = rr.get("code", -1)
        if code == 0:
            d = rr.get("data", {})
            extra = " +%s补签卡" % d["cards_granted"] if d.get("cards_granted") else ""
            log("   🎁兑换%s档: +%s积分 +%s能量 +%s抽奖%s" % (label, d.get("credit_granted", 0),
                                                        d.get("energy_granted", 0),
                                                        d.get("chances_granted", 0), extra))
        elif code == 409:
            log("   🎁兑换%s档: 已兑换过" % label)

def t_badges(s, uid, nick, log):
    try:
        r = s.get(BASE + "/v2/activity/growth/badges", timeout=20, verify=True).json()
        badges = r.get("data", {}).get("badges", r.get("data", {}).get("list", []))
        earned = sum(1 for b in badges if isinstance(b, dict) and b.get("earned"))
        log("   🏅徽章: %s个" % earned)
    except Exception:
        pass

def t_gift_compensation(s, uid, nick, log):
    """礼包(每号一次) + 补偿领取(活动开启时)"""
    try:
        r = s.post(BASE + "/billing/meter/claim-gift", json={}, timeout=15, verify=True).json()
        if r.get("code") == 0:
            log("   🎊新手礼包: +%s积分" % r.get("data", {}).get("credit", "?"))
    except Exception:
        pass
    try:
        r = s.post(BASE + "/billing/meter/claim-compensation", json={}, timeout=15, verify=True).json()
        if r.get("code") == 0:
            log("   🎊补偿领取: +%s积分" % r.get("data", {}).get("credit", "?"))
    except Exception:
        pass

def t_makeup(s, uid, nick, log):
    """补签卡：热力图检测昨日漏签则自动补签（保住连签）"""
    import datetime
    try:
        hm = s.get(BASE + "/v2/activity/growth/heatmap", timeout=20, verify=True).json()
        cells = hm.get("data", {}).get("cells", [])
        bal = s.get(BASE + "/v2/activity/growth/streak", timeout=20, verify=True).json().get("data", {}).get("makeup_cards", {}).get("balance", 0)
        yesterday = (beijing_today() - datetime.timedelta(days=1)).isoformat()
        missed = None
        for c in cells:
            d = str(c.get("date", ""))[:10]
            if d == yesterday and not c.get("score", 0):
                missed = yesterday
                break
        if missed and bal > 0:
            r = s.post(BASE + "/v2/activity/growth/makeup-cards/use", json={"target_date": missed},
                       timeout=20, verify=True).json()
            log("   🩹补签%s: %s" % (missed, "成功，连签保住" if r.get("code") == 0 else str(r.get("msg", ""))[:40]))
        elif missed:
            log("   🩹昨日(%s)漏签但无补签卡" % missed)
        else:
            log("   🩹无漏签，无需补签")
    except Exception as e:
        log("   🩹补签检查异常: %s" % str(e)[:50])

def has_buddy(s):
    """服务端是否已存在 Buddy 实例（旅行 / 其他任务 accept 的真实前置判据）。

    返回 True / False / None（None = 查询失败，状态未知）。
    """
    try:
        v = s.get(BASE + "/v2/activity/growth/buddy/visible", timeout=20, verify=True).json()
        d = v.get("data") or {}
        if "has_buddy" in d:
            return bool(d.get("has_buddy"))
        info = s.get(BASE + "/v2/activity/growth/buddy/info", timeout=20, verify=True).json()
        return bool((info.get("data") or {}).get("buddy"))
    except Exception:
        return None

LIGHTHOUSE_EXPERT = {"id": "ex_2cvvUZQhDyeJ", "name": "腾讯轻量云专家", "version": "1.0.2"}

def expert_chat_models():
    configured = os.getenv("WORKBUDDY_EXPERT_MODEL", "").strip()
    if configured and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,95}", configured):
        raise SafeError('WORKBUDDY_EXPERT_MODEL 须为有效的模型名称')
    return configured or "glm-5.2", configured or "fast-model"


def t_lighthouse(s, uid, nick, log):
    """腾讯轻量云专家：真实对话 + 桌面链（has_expert）+ actual_use(LOCAL)，失败回落伪造链。

    上游 panel 实测（2026-09-12 三账号点亮）：
      · 专家 id 固定 ex_2cvvUZQhDyeJ（version 1.0.2），不是随便挑一个专家
      · chat 链的 agent_task_created 需带 has_expert:true + expert_id/expert_name
      · expert_actual_use 的 mode 为 LOCAL（不是 craft），type 留空、cost=0
      · requestId / messageId 必须是真实会话的服务端 id（自造 uuid 不计数）
    """
    st, cur, tgt = prog(s, "Expert_lighthouse")
    if st is None:
        log("   腾讯轻量云专家: 不在当前任务列表，跳过")
        return
    if st in ("completed", "claimed"):
        log("   腾讯轻量云专家: %s %s/%s" % (st, cur, tgt))
        return
    lh = dict(LIGHTHOUSE_EXPERT)
    try:  # 市场列表命中则以服务端信息为准（version 等）
        for e in get_normal_experts(20):
            if (e.get("id") or "") == lh["id"] or "轻量" in (e.get("name") or ""):
                lh["id"] = e.get("id") or lh["id"]
                lh["name"] = e.get("name") or lh["name"]
                lh["version"] = e.get("version") or lh["version"]
                break
    except Exception:
        pass
    prompt = "你好，请简单介绍一下你能帮我做什么，回答OK即可"
    chat_model, report_model = expert_chat_models()
    conv_id = ""; mid = ""
    try:
        ge = [{"eventCode": "ExpertActualUse", "id": lh["id"],
               "extra": {"name": lh["name"], "expertTitle": lh["name"], "expertType": "agent",
                         "source": "builtin", "version": lh["version"], "cost": 0,
                         "characterCount": len(prompt)},
               "expertType": "agent"}]
        meta = {"codebuddy.ai": {"growthEvent": json.dumps(ge, ensure_ascii=False),
                                 "promptRequestId": str(uuid.uuid4()),
                                 "clientSendTime": int(time.time() * 1000), "userId": uid,
                                 "mode": "LOCAL", "model": report_model, "expertId": lh["id"],
                                 "expert": {"id": lh["id"], "name": lh["name"], "prompt": prompt[:50]},
                                 "tags": ["expert:" + lh["id"]]}}
        conv_id, _txt, mid = webchat2(s, "lh", prompt, meta, model=chat_model)
    except Exception as e:
        log("   腾讯轻量云专家: 对话异常 %s" % str(e)[:50])
    if conv_id and mid:
        summon = [
            {"eventCode": "expert_summon_click", "id": lh["id"], "name": lh["name"],
             "expertTitle": lh["name"], "type": "agent", "expertType": "agent",
             "source": "builtin", "mode": "LOCAL"},
            {"eventCode": "expert_summoned", "id": lh["id"], "name": lh["name"],
             "expertTitle": lh["name"], "type": "agent", "expertType": "agent",
             "source": "builtin", "version": lh["version"], "mode": "LOCAL"}]
        chain = desktop_chat_sequence(uid, nick, conv_id, mid, mid, report_model, report_model)
        for ev in chain:
            if ev.get("eventCode") == "agent_task_created":
                ev.update({"has_expert": True, "expert_id": lh["id"], "expert_name": lh["name"],
                           "expert_industry_id": ""})
        chain.append({"eventCode": "expert_actual_use", "id": lh["id"], "name": lh["name"],
                      "expertTitle": lh["name"], "type": "", "expertType": "agent",
                      "source": "builtin", "version": lh["version"], "cost": 0,
                      "characterCount": len(prompt), "mode": "LOCAL",
                      "conversationId": conv_id, "requestId": mid, "messageId": mid,
                      "requestModelId": report_model, "requestModelName": report_model})
        try:
            report_desktop_events(s, uid, nick, summon + chain)
        except Exception as e:
            log("   腾讯轻量云专家: 桌面链上报失败 %s" % str(e)[:50])
        time.sleep(4)
        if prog(s, "Expert_lighthouse")[0] in ("completed", "claimed"):
            st, cur, tgt = prog(s, "Expert_lighthouse")
            log("   腾讯轻量云专家: %s %s/%s" % (st, cur, tgt))
            return
    # 回落：web 域伪造链（真实对话不可用，或桌面链未点亮时）
    try:
        rid = mid or str(uuid.uuid4()); cid = conv_id or ("conv-" + str(uuid.uuid4()))
        report(s, uid, nick, [{
            "eventCode": "expert_summoned", "id": lh["id"], "name": lh["name"],
            "type": "agent", "expertTitle": lh["name"], "expertType": "agent",
            "source": "builtin", "timestamp": int(time.time() * 1000)},
            {"eventCode": "expert_actual_use", "id": lh["id"], "name": lh["name"],
             "expertTitle": lh["name"], "type": "agent", "expertType": "agent",
             "source": "builtin", "version": lh["version"], "cost": 0, "characterCount": len(prompt),
             "conversationId": cid, "requestId": rid, "messageId": rid,
             "requestModelId": report_model, "requestModelName": report_model,
             "userId": uid}])
        time.sleep(3)
    except Exception as e:
        log("   腾讯轻量云专家: 失败 %s" % str(e)[:60])
    st, cur, tgt = prog(s, "Expert_lighthouse")
    log("   腾讯轻量云专家: %s %s/%s" % (st, cur, tgt))

MP_HEADER = {"X-Client-Platform": "miniprogram",
             "User-Agent": "Mozilla/5.0 (Linux; Android 14; MicroMessenger/8.0.49 WeChat/0.8.0 "
                           "MiniProgramEnv/android; wkbrowser xweb)"}

MP_REPORT_HEADERS = {
    "Content-Type": "application/json", "Accept": "application/json",
    "X-Client-Product": "workbuddy-mp", "X-Client-Version": "2.4.0",
    "X-Client-Platform": "mp-weixin", "X-Platform": "wechatmp",
}

def mp_machine_id(uid):
    """小程序 machineId（UUID 形态，按 uid 稳定派生——避免多账号共用同一设备号）。"""
    h = hashlib.md5(("mp:%s" % uid).encode()).hexdigest()
    return "%s-%s-%s-%s-%s" % (h[:8], h[8:12], h[12:16], h[16:20], h[20:32])

def mp_base(uid, nick):
    """小程序埋点公共指纹（对齐官方源码 module 22015 的 wQ()+Ao()）。

    源码常量（module 25439）：ideVersion/extVersion = 小程序包版本 2.2.8（恒定值，不是
    SaaS 状态）；os/osVersion/arch 取 getDeviceInfo() 运行值——这里固定成一份真实安卓机
    指纹（android 14 / arm64），与 mp_mini_expert_event、上游 task_runner 同口径。
    """
    now = int(time.time() * 1000)
    return {"timestamp": now, "ideType": "WorkBuddy_MP", "ideVersion": "2.2.8",
            "extName": "workbuddy-mp", "extVersion": "2.2.8", "product": "SaaS",
            "ideName": "wx_app_cloud", "platform": "mini_program",
            "source": "mini_program",   # 官方源码口径：mp 身份 = wx_app_cloud + WorkBuddy_MP + source
            "os": "android", "osVersion": "14", "arch": "arm64",
            "machineId": mp_machine_id(uid), "timezone": "Asia/Shanghai",
            "userId": uid, "userNickname": nick}

def mp_chat_event(uid, nick, conv_id, activity_id=None):
    """小程序 chat_request_send 事件（chat_3_times / school_season / Sequential_Tasks_1 判据）。"""
    # 官方源码（growth 模块 86692）：conversationId / requestId / traceId 同值传递
    rid = conv_id
    ev = {"eventCode": "chat_request_send", "mode": "chat", "inputLength": 12, "isPlan": False,
          "isAutoExecuteTerminal": False, "isAutoModify": False, "codebaseEnable": False,
          "maxToken": 0, "maxSteps": 500, "temperature": 0, "maxRetries": 0,
          "mentionContexts": [], "knowledgeId": [], "knowledgeName": [],
          "codebaseId": "", "mentionContextCount": 0, "command": "",
          "recommendId": "", "skillId": "", "skillCount": 0, "totalCount": 0,
          "requestId": rid, "traceId": rid, "rootRequestId": rid,
          "parentConversationId": conv_id, "conversationId": conv_id,
          "messageId": "msg-" + rid[-8:], "agentName": "mp", "agentType": "main",
          "codebuddy.session_id": conv_id,
          "codebuddy.conversation_request_id": rid}
    if activity_id:
        ev["activityId"] = activity_id
    return ev

def mp_expert_use_events(uid, nick, expert_id, expert_name, conv_id, activity_id=None):
    """专家召唤+对话 4 事件链（expert_use / Sequential_Tasks_2 判据，上游三账号实测）。

    链：expert_summon_click → expert_summoned → expert_actual_use → chat_request_send
    """
    rid = "wb2api-" + str(uuid.uuid4())
    cat = MP_EXPERT_CATEGORY
    evs = [
        {"eventCode": "expert_summon_click", "id": expert_id, "name": expert_id,
         "expertTitle": expert_name, "type": cat, "position": 0},
        {"eventCode": "expert_summoned", "id": expert_id, "name": expert_id,
         "expertTitle": expert_name},
        {"eventCode": "expert_actual_use", "id": expert_id, "name": expert_id,
         "expertTitle": expert_name, "type": cat, "characterCount": 14,
         "expertType": "builtin"},
        {"eventCode": "chat_request_send", "inputLength": 14, "isPlan": False,
         "isAutoExecuteTerminal": False, "isAutoModify": False, "codebaseEnable": False,
         "maxToken": 0, "maxSteps": 500, "temperature": 0, "maxRetries": 0,
         "mentionContexts": [], "knowledgeId": [], "knowledgeName": [],
         "codebaseId": "", "mentionContextCount": 0, "command": "",
         "recommendId": "", "skillId": "", "skillCount": 0, "totalCount": 0,
         "traceId": rid, "rootRequestId": rid,
         "parentConversationId": conv_id, "conversationId": conv_id,
         "messageId": "msg-" + rid[-8:], "agentName": "mp", "agentType": "main",
         "expertId": expert_id, "expertName": expert_name,
         "codebuddy.session_id": conv_id,
         "codebuddy.conversation_request_id": rid},
    ]
    if activity_id:
        for e in evs:
            e["activityId"] = activity_id
    return evs

def mp_model_chat_event(uid, nick, conv_id, model_id="glm-5.2", model_name="GLM-5.2"):
    """Sequential_Tasks_5 判据：mini chat_request_send + 模型字段（上游 mpsrc 实测形状）。"""
    ev = mp_chat_event(uid, nick, conv_id)
    ev["requestModelId"] = model_id
    ev["requestModelName"] = model_name
    return ev

def mp_playbook_events(uid, nick, case_id="01-ProductDesign", case_name="产品设计"):
    """Sequential_Tasks_7 判据：mp 指纹 playbook_cta_click + playbook_prompt_send。"""
    conv = "wb2api-mp-pb-" + str(uuid.uuid4())
    base = {"id": case_id, "name": case_name, "type": "document",
            "categoryId": "", "categoryName": "", "skills": "", "skillNames": ""}
    cta = dict(base, eventCode="playbook_cta_click", source="discover", position=1, extVersion="2.2.8")
    send = dict(base, eventCode="playbook_prompt_send", source="discover", promptLength=96,
                isOfficial=1, conversationId=conv, extVersion="2.2.8")
    return [cta, send]

def mp_mini_expert_event(uid, nick, expert_id, expert_name):
    """Sequential_Tasks_2 判据：mp 指纹 expert_actual_use（上游小程序源码实测形状）。

    ⚠️ 与 school 域 expert 事件的区别（勿混用）：
      · 不带 activityId / conversationId —— 真实小程序事件就是两者都没有
      · extVersion 用小程序自身版本 2.2.8（school 段是 "SaaS"，另一口径）
      · type 固定 "send_message"
    上游实测：上报即 completed，claim 入账 200c+5e。
    """
    return {"eventCode": "expert_actual_use", "timestamp": int(time.time() * 1000),
            "reportDelay": 0, "ideName": "wx_app_cloud", "ideType": "WorkBuddy_MP",
            "extName": "workbuddy-mp", "extVersion": "2.2.8", "product": "SaaS",
            "source": "mini_program", "os": "android", "osVersion": "14",
            "arch": "arm64", "timezone": "Asia/Shanghai",
            "machineId": mp_machine_id(uid), "userId": uid,
            "id": expert_id, "name": expert_id, "expertTitle": expert_name,
            "type": "send_message", "characterCount": 12, "expertType": "agent"}

def mp_report(s, uid, nick, events):
    """以小程序指纹向 www.codebuddy.cn/v2/report 批量上报（上游 ReportMPEvent 同款）。"""
    base = mp_base(uid, nick)
    arr = []
    for e in events:
        m = dict(base)
        m.update(e)
        arr.append(m)
    s2 = requests.Session(); s2.trust_env = False
    hdr = dict(MP_REPORT_HEADERS)
    hdr["Authorization"] = s.headers.get("Authorization", "")
    if uid:
        hdr["X-User-Id"] = uid
    try:
        r = s2.post("https://www.codebuddy.cn/v2/report", json=arr,
                    headers=hdr, timeout=20, verify=True)
        return r.status_code
    except Exception:
        return 0

MP_EXPERT_CATEGORY = "16-BackToSchool"

MP_EXPERT_FALLBACK = {"WorkspaceBuilder": {"id": "WorkspaceBuilder", "name": "工作台搭建师"}}

def _mp_pick_expert(s):
    """取一个真实专家 id/name（mp 专家类任务判据用）。

    优先拉线上专家列表（use_count 倒序，字段名 expert_id —— 不是 id）；
    拉不到时回落内置兜底 id，保证判据事件仍带真实专家身份。
    """
    body = {"edition_mode": "all,domestic", "page": 1, "page_size": 20,
            "sort_by": "use_count", "sort_order": "desc",
            "categories": [MP_EXPERT_CATEGORY], "expert_type": "agent"}
    try:
        r = api_retry(s, "POST", CBDOMAIN + "/v2/operation-platform/market/expert/list", body=body)
        for e in ((r.json().get("data") or {}).get("experts") or []):
            eid = e.get("expert_id")
            if not eid:
                continue
            dn = e.get("display_name_zh") or {}
            name = (dn.get("zh") if isinstance(dn, dict) else dn) or eid
            return eid, name
    except Exception:
        pass
    for eid, info in MP_EXPERT_FALLBACK.items():
        return eid, info["name"]
    return "", ""

def _mp_prog(s, code):
    """小程序口径查询任务（需 X-Client-Platform: miniprogram，否则任务不下发）。"""
    try:
        r = s.get(BASE + "/v2/activity/growth/tasks", timeout=25, verify=True, headers=MP_HEADER)
        for t in r.json().get("data", {}).get("tasks", []):
            if t.get("task_code") == code:
                pr = t.get("progress") or {}
                return t.get("accept_status", ""), pr.get("current"), pr.get("target")
    except Exception:
        pass
    return None, None, None

def _mp_accept_res(s, code):
    """小程序口径 accept，返回 (ok, status, message)。缺 mp 头会返回 task not found。"""
    try:
        r = s.post(BASE + "/v2/activity/growth/tasks/accept", json={"task_codes": [code]},
                   timeout=20, verify=True, headers=MP_HEADER)
        d = r.json()
        results = (d.get("data") or {}).get("results") or []
        status = (results[0].get("status") or "") if results else (d.get("msg") or "")
        msg = (results[0].get("message") or "") if results else ""
        return (r.status_code == 200 and status == "accepted"), status, msg
    except Exception as e:
        return False, "", str(e)[:80]

def _mp_accept(s, code, log=None):
    """小程序口径接受任务，失败时打印服务端原因（保留 bool 返回的兼容包装）。"""
    ok, status, msg = _mp_accept_res(s, code)
    if not ok and log:
        log("      ✗ accept %s: %s %s" % (code, status or "无返回", msg[:50]))
    return ok

def _mp_locked_hint(log, label, msg, indent="   "):
    """链式任务未解锁时输出人类可读提示（含解锁日期）。命中返回 True。"""
    m = re.search(r"locked until (\d{4}-\d{2}-\d{2})", msg or "")
    if not m:
        return False
    log("%s%s: 今日未解锁（链式任务每日零点解锁下一环，%s 零点自动解锁，下次运行自动推进）"
        % (indent, label, m.group(1)))
    return True

def _mp_claim(s, code, log):
    """小程序口径领奖（缺头会 400）。"""
    try:
        r = s.post(BASE + "/activity/growth/tasks/%s/claim" % code, json={},
                   timeout=20, verify=True, headers=MP_HEADER)
        d = r.json().get("data", {})
        log("   🎁领奖[%s]: %s" % (code, "已领过" if d.get("already_claimed")
                                   else "+%s积分+%s能量" % (d.get("credit"), d.get("energy"))))
        return r.status_code == 200
    except Exception as e:
        log("   🎁领奖[%s]: 失败 %s" % (code, str(e)[:50]))
        return False

def _mp_task_row(s, code):
    """mp 口径任务原始行（含 locked / valid_start / reward_* 等字段）；未下发返回 None。

    服务端每个任务行都带 locked；locked=true 表示未到上线时间（accept 会报
    "task locked until <日期>"），此时上报与领奖都无意义且会被判无效。
    """
    try:
        r = s.get(BASE + "/v2/activity/growth/tasks", timeout=25, verify=True, headers=MP_HEADER)
        for t in r.json().get("data", {}).get("tasks", []):
            if t.get("task_code") == code:
                return t
    except Exception:
        pass
    return None

def _mp_do_task(s, uid, nick, code, log, events_fn, label, target=1, pace=False):
    """小程序任务通用流程：mp 查询 → accept → 判据上报 → 回读 → claim。

    target：任务的进度目标（未 accept 时 progress 为 null，调用方需提供兜底值）。
    pace  ：对话类判据（chat_request_send）按“真人节奏”上报。上游对 Sequential 系列
            有反作弊校验：数秒级连发先计入进度（回读满进度），随后被整体判无效回滚
            （claim 返回 400 task not completed）。上游实测 45s 间隔逐条上报全存活 →
            claim 成功，故每条前等 MP_CHAT_GAP(45s)+0~10s 抖动，首条也等（上一轮被
            回滚的残留进度，立即重报同样无效）；--mp-gap / WORKBUDDY_MP_GAP 可调。
    """
    row = _mp_task_row(s, code)
    if row is None:
        log("   %s: mp 口径未下发该任务，跳过" % label)
        return
    if row.get("locked"):
        log("   %s: 未到上线时间（解锁 %s），跳过" % (label, str(row.get("valid_start") or "见任务页")[:10]))
        return
    st = row.get("accept_status", "")
    _pr = row.get("progress") or {}
    cur, tgt = _pr.get("current"), _pr.get("target")
    if st in ("completed", "claimed"):
        if st == "completed":
            _mp_claim(s, code, log)
        else:
            log("   %s: 已领取，跳过" % label)
        return
    if st == "not_accepted":
        ok, a_status, a_msg = _mp_accept_res(s, code)
        if not ok:
            log("      ✗ accept %s: %s %s" % (code, a_status or "无返回", a_msg[:50]))
            if not _mp_locked_hint(log, label, a_msg):
                log("   %s: accept 失败，跳过" % label)
            return
        time.sleep(WRITE_GAP)
        # accept 后回读真实进度：accept 前 progress 为 null（target 下发 0），仅用
        # 兜底 target 会少报 → 误判达标 → claim 400（上游 Tasks_6 首轮实测）
        st, cur, tgt = _mp_prog(s, code)
        if st in ("completed", "claimed"):
            if st == "completed":
                _mp_claim(s, code, log)
            else:
                log("   %s: 已领取，跳过" % label)
            return
    # 缺口计算：cur 可能为 None（未激活时 progress 全空）→ 用 target 兜底
    cur = cur or 0
    tgt = tgt or target
    need = max(1, tgt - cur)
    try:
        sent = 0
        for i in range(need):
            if pace and MP_CHAT_GAP > 0:
                import random
                # 抖动：默认 45s 档对应 0~10s；小间隔时按比例缩小，便于自测/提速
                time.sleep(MP_CHAT_GAP + random.uniform(0, min(10.0, MP_CHAT_GAP * 0.25)))
            evs = events_fn(i)
            st_code = mp_report(s, uid, nick, evs)
            sent += len(evs)
            if i < need - 1 and not pace:
                time.sleep(WRITE_GAP)
        log("   %s: 判据已上报（%d 次 / %d 个事件，目标 %s）" % (label, need, sent, tgt))
        time.sleep(2.5)
        st2, cur2, tgt2 = _mp_prog(s, code)
        if st2 in ("completed", "claimed"):
            log("   %s: ✅ 已完成 %s/%s" % (label, cur2, tgt2))
            if st2 == "completed":
                _mp_claim(s, code, log)
        else:
            log("   %s: %s %s/%s（服务端暂未关联）" % (label, st2, cur2, tgt2))
    except Exception as e:
        log("   %s: 失败 %s" % (label, str(e)[:60]))

def _mp_chat_evs(uid, nick, prefix, activity_id=None):
    """返回一个 events_fn(i)：每次产出一条 mini 对话事件（独立 conversationId）。"""
    def _fn(i):
        return [mp_chat_event(uid, nick, "%s-%s-%d" % (prefix, uuid.uuid4(), i),
                              activity_id=activity_id)]
    return _fn

def t_sequential_tasks(s, uid, nick, log):
    """小程序成长任务 Sequential_Tasks_1：完成 1 次对话（+100c+5e）"""
    _mp_do_task(s, uid, nick, "Sequential_Tasks_1", log,
                _mp_chat_evs(uid, nick, "wbmp"), "小程序对话任务", target=1, pace=True)

def t_sequential_tasks_2(s, uid, nick, log):
    """小程序成长任务 Sequential_Tasks_2：选中专家并完成对话（+200c+5e）

    判据 = 单条 mp 指纹 expert_actual_use（不带 activityId/conversationId）。
    """
    def _evs(i):
        eid, ename = _mp_pick_expert(s)
        if not eid:
            eid, ename = "WorkspaceBuilder", "专家"
        return [mp_mini_expert_event(uid, nick, eid, ename)]
    _mp_do_task(s, uid, nick, "Sequential_Tasks_2", log, _evs, "小程序专家对话", target=1)

def t_sequential_tasks_3(s, uid, nick, log):
    """小程序成长任务 Sequential_Tasks_3：完成 5 次对话（+300c+5e）

    判据与 Tasks_1 同形状（mini chat_request_send 无 activityId），按上报条数累加。
    """
    _mp_do_task(s, uid, nick, "Sequential_Tasks_3", log,
                _mp_chat_evs(uid, nick, "wbmp3"), "小程序对话×5", target=5, pace=True)

def t_sequential_tasks_4(s, uid, nick, log):
    """小程序成长任务 Sequential_Tasks_4：创建 1 个定时任务（+100c+5e）

    官方小程序源码快照口径（HanawaBanana 同步 ithtelab 官方包内 upstream/ 快照）：判据是
    **mp 指纹** automated_task_create_suc —— ideName=wx_app_cloud + mode=CLOUD，
    **不带** schedule/rrule 对象（桌面 automation_1 的 rrule 虚拟对象是另一域口径，
    照抄会失去 mp 关联），走小程序上报通道。未点亮时回落桌面域事件（旧口径）。
    """
    def _evs(i):
        # 官方源码形状（dynamic-common appservice TaskFormSheet 创建成功）：不带
        # schedule/rrule 对象，也没有 modelId/connector/pushTo* 等桌面字段；
        # scheduleType 取小程序表单频率枚举（daily/interval/once）
        return [{"eventCode": "automated_task_create_suc", "mode": "CLOUD",
                 "name": "每日读书提醒", "source": "manually",
                 "skills": "", "skillCount": 0,
                 "scheduleType": "daily"}]
    _mp_do_task(s, uid, nick, "Sequential_Tasks_4", log, _evs, "小程序定时任务", target=1)
    if _mp_prog(s, "Sequential_Tasks_4")[0] in ("completed", "claimed"):
        return
    st2, cur2, tgt2 = None, None, None
    # 回落：桌面域 automation 事件（旧口径，实测同样能点亮）
    try:
        report_desktop_events(s, uid, nick, [{
            "eventCode": "automated_task_create_suc", "name": "wb2api 定时任务",
            "source": "manually", "modelId": "fast-model", "modelIsThinking": True,
            "connectorCount": 0, "skills": "", "skillCount": 0,
            "scheduleType": "once", "mode": "LOCAL"}])
        time.sleep(2.5)
        st2, cur2, tgt2 = _mp_prog(s, "Sequential_Tasks_4")
    except Exception:
        pass
    if st2 in ("completed", "claimed"):
        log("   小程序定时任务: ✅ 已完成（桌面域回落） %s/%s" % (cur2, tgt2))
        if st2 == "completed":
            _mp_claim(s, "Sequential_Tasks_4", log)
    else:
        log("   小程序定时任务: %s %s/%s（服务端暂未关联）" % (st2, cur2, tgt2))

def t_sequential_tasks_5(s, uid, nick, log):
    """小程序成长任务 Sequential_Tasks_5：使用 1 次 GLM5.2 模型（+100c+5e）"""
    def _evs(i):
        return [mp_model_chat_event(uid, nick, "wbmp5-%s-%d" % (uuid.uuid4(), i))]
    _mp_do_task(s, uid, nick, "Sequential_Tasks_5", log, _evs, "小程序GLM5.2", target=1, pace=True)

def t_sequential_tasks_6(s, uid, nick, log):
    """小程序成长任务 Sequential_Tasks_6：完成 10 次对话（target 以服务端下发为准）"""
    _mp_do_task(s, uid, nick, "Sequential_Tasks_6", log,
                _mp_chat_evs(uid, nick, "wbmp6"), "小程序对话×10", target=10, pace=True)

def _legacy_mp_sequential_7(s, uid, nick, log):
    """小程序成长任务 Sequential_Tasks_7：体验灵感功能"""
    def _evs(i):
        evs = mp_playbook_events(uid, nick)
        report_desktop_events(s, uid, nick, evs)   # PC 口径补一发（判据疑 PC/mp 双侧）
        return evs
    _mp_do_task(s, uid, nick, "Sequential_Tasks_7", log, _evs, "小程序灵感功能", target=1)

def t_sequential_tasks_7(s, uid, nick, log):
    """Sequential_Tasks_7：PC 限定灵感任务（默认列表/accept/桌面事件/Web 领奖）。"""
    code = "Sequential_Tasks_7"
    row = _growth_task_row(s, code)
    if row is None:
        timeline("PC列表未下发第七环，尝试既有小程序回退链")
        return _legacy_mp_sequential_7(s, uid, nick, log)
    if row.get("locked"):
        log("   PC灵感功能: 未到上线时间（解锁 %s），跳过" % (
            str(row.get("valid_start") or "见任务页")[:10]))
        return
    status = row.get("accept_status") or row.get("status") or ""
    if status == "claimed":
        log("   PC灵感功能: 已领取，跳过")
        return
    progress = row.get("progress") or {}
    current = _as_int(progress.get("current"))
    target = _as_int(progress.get("target")) or 1
    if current >= target:
        claim(s, code, log)
        return
    if status in ("", "not_accepted") and not _accept_with_verify(s, code, log):
        log("   PC灵感功能: 接受任务失败，跳过")
        return
    try:
        events = desktop_playbook_events(uid, nick)
        report_desktop_events(s, uid, nick, events)
        time.sleep(4)
    except Exception as exc:
        log("   PC灵感功能: 桌面事件上报失败 %s" % str(exc)[:60])
        return
    status, current, target = prog(s, code)
    if status not in ("completed", "claimed"):
        log("   PC灵感功能: 已上报但进度未点亮 %s/%s，不领奖" % (
            current, target))
        return
    if status == "completed":
        claim(s, code, log)
    log("   PC灵感功能: %s %s/%s" % (status, current, target))

def t_unknown_tasks(s, uid, nick, log):
    """任务列表体检：未覆盖的新任务提示 + 未完成任务的有效期预警

    服务端任务行带 valid_start / valid_end（如 Buddy_App_QQ 至 2026-10-10）——
    过期后就领不到了，所以对「未完成且 7 天内到期 / 已过期」的任务给出 ⏰ 提示。
    """
    known = {"create_canvas", "playbook_prompt", "RichMeow_Chat", "Library_read", "Expert_lighthouse",
             "Expert_Philanthropy", "Hp_Appearance", "Buddy_App", "Buddy_App_QQ", "Model_chat_GLM5.2",
             "black_cat", "Expert_team_use_3", "first_buddy", "chat_5", "skill_1", "expert_5",
             "template_5", "automation_1", "workstation_expert", "WorkBuddy_Valorant",
             "expert_use_maidehao", "expert_use_douyinyin",
             "expert_use_shangjia_xuanchuan", "expert_use_bowangwang",
             "Sequential_Tasks_1", "Sequential_Tasks_2", "Sequential_Tasks_3",
             "Sequential_Tasks_4", "Sequential_Tasks_5",
             "Sequential_Tasks_6", "Sequential_Tasks_7"}
    r = s.get(BASE + "/v2/activity/growth/tasks", timeout=25, verify=True).json()
    rows = r.get("data", {}).get("tasks", [])
    for t in rows:
        if not isinstance(t, dict):
            continue
        code = t.get("task_code", "")
        st = t.get("accept_status", "")
        if (code in known or str(code).startswith("expert_use_")
                or st in ("claimed", "completed")):
            continue
        desc = t.get("task_desc", "")[:50]
        if "subscribe" in code.lower() or "公众号" in (t.get("title", "") + desc):
            log("   ⚠️新任务需手动: %s %s (%s) — 需微信扫码关注公众号" % (code, t.get("title", ""), desc))
        elif "donat" in code.lower() or "捐款" in desc or "公益" in t.get("title", ""):
            log("   ⚠️新任务需手动: %s %s (%s) — 涉及真实捐款" % (code, t.get("title", ""), desc))
        else:
            log("   ⚠️未覆盖新任务: %s %s (%s) — 请反馈更新脚本" % (code, t.get("title", ""), desc))
    # 有效期预警：未完成但即将过期（或已过期）的任务
    import datetime
    today = beijing_today()
    soon = []
    for t in rows:
        if not isinstance(t, dict) or t.get("accept_status") in ("claimed", "completed"):
            continue
        ve = str(t.get("valid_end") or "")[:10]
        if len(ve) < 10:
            continue
        try:
            d = datetime.date(*[int(x) for x in ve.split("-")])
        except Exception:
            continue
        left = (d - today).days
        if left < 0:
            soon.append((t.get("task_code", ""), ve, "已过期"))
        elif left <= 7:
            soon.append((t.get("task_code", ""), ve, "%d 天后到期" % left))
    if soon:
        log("   ⏰ 任务有效期提醒（未完成）:")
        for code, ve, when in soon[:6]:
            log("      · %s %s（%s）" % (code, ve, when))

def derive_id(uid, salt):
    """由 uid 稳定派生 36 位 hex 设备标识（sha256[:18]，对齐上游 deriveID，幂等）。"""
    return hashlib.sha256(("%s:%s" % (salt, uid)).encode()).hexdigest()[:36]

def desktop_fingerprint(uid, nick):
    """公共桌面指纹（注入每个桌面事件，覆盖同名业务键）。"""
    now = int(time.time() * 1000)
    return {
        "timezone": "Asia/Shanghai", "reportDelay": 2000,
        "userId": uid, "username": nick, "userNickname": nick,
        "product": "SaaS", "releaseDate": DESKTOP_RELEASE_CN,
        "commit": DESKTOP_COMMIT_CN, "qimei36": derive_id(uid, "qimei"),
        "ideName": "WorkBuddy", "ideType": "WorkBuddy",
        "ideVersion": DESKTOP_VERSION_CN,
        "machineId": derive_id(uid, "machine"), "sessionId": derive_id(uid, "session"),
        "extName": "workbuddy-desktop", "extVersion": DESKTOP_VERSION_CN,
        "os": "win32", "arch": "x64", "osVersion": "10.0.28000",
        "cpuModel": "11th Gen Intel(R) Core(TM) i5-11320H @ 3.20GHz",
        "cpuCores": 8, "memorySize": 16,
        "timestamp": now, "presentAt": now,
    }

def within_night_window():
    """CST 夜猫窗口 23:00 - 次日 08:00"""
    try:
        return beijing_now().hour >= 23 or beijing_now().hour < 8
    except Exception:
        return None

def beijing_now():
    """北京时间（UTC+8）。不依赖系统 TZ：Actions runner 是 UTC，直接用会算错日期。"""
    import datetime as _dt
    return _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=8)))

def beijing_today():
    """北京日期（date 对象）。补签等日期逻辑必须用它，不能用 date.today()。"""
    return beijing_now().date()

def desktop_chat_sequence(uid, nick, conversation_id, request_id, message_id,
                          model_id="fast-model", model_name="fast-model"):
    """6 连「桌面端成功对话」事件链（点亮 RichMeow_Chat）。"""
    now = int(time.time() * 1000)
    ev = []
    def mk(code, extra):
        e = {"eventCode": code}
        e.update(extra)
        ev.append(e)
    mk("agent_task_created", {
        "source": "LOCAL", "name": "working", "task_target": "local", "mode": "craft",
        "requestModelId": model_id, "requestModelName": model_name,
        "has_repo": False, "repo_type": "none", "workspace_type": "empty",
        "has_connector": False, "connector_types": [],
        "has_mention": False, "mention_types": [],
        "has_template": False, "action": "", "template_name": "",
        "has_expert": False, "expert_id": "", "expert_name": "", "expert_industry_id": "",
        "has_skill": False, "skill_names": [],
        "conversationId": conversation_id, "messageId": message_id,
        "buddyId": "", "buddyName": ""})
    mk("chat_message_send", {
        "messageId": message_id + "-assistant", "historyCount": 0,
        "isContextTruncated": False, "currentStepCount": 1,
        "traceId": request_id, "rootRequestId": request_id,
        "parentConversationId": conversation_id,
        "agentName": "cli", "agentType": "main"})
    mk("chat_request_send", {
        "inputLength": 24, "isPlan": False, "isAutoExecuteTerminal": False,
        "isAutoModify": False, "codebaseEnable": False, "maxToken": 0,
        "maxSteps": 500, "temperature": 0, "maxRetries": 0,
        "mentionContexts": [], "knowledgeId": [], "knowledgeName": [],
        "codebaseId": "", "mentionContextCount": 0, "command": "",
        "recommendId": "", "skillId": "", "skillCount": 0, "totalCount": 0,
        "traceId": request_id, "rootRequestId": request_id,
        "parentConversationId": conversation_id,
        "agentName": "cli", "agentType": "main"})
    mk("chat_message_response", {
        "messageId": message_id + "-assistant", "responseModelId": model_id,
        "inputToken": 120, "outputToken": 80, "totalToken": 200,
        "cachedTokens": 0, "cachedWriteTokens": 0, "cachedMissTokens": 0,
        "isSuccessful": True, "messageErrorCode": "", "finishReason": "stop",
        "firstTokenAt": now, "traceId": request_id,
        "conversationId": conversation_id,
        "rootRequestId": request_id, "parentConversationId": conversation_id,
        "agentName": "cli", "agentType": "main"})
    mk("chat_message_status", {
        "messageId": message_id + "-assistant", "messageErrorCode": "0",
        "traceId": request_id, "rootRequestId": request_id,
        "parentConversationId": conversation_id,
        "agentName": "cli", "agentType": "main"})
    mk("chat_request_response", {
        "mode": "craft", "toolCallCount": 0,
        "inputToken": 120, "outputToken": 80, "totalToken": 200,
        "cachedTokens": 0, "cachedWriteTokens": 0, "cachedMissTokens": 0,
        "isSuccessful": True, "messageErrorCode": "", "finishReason": "stop",
        "rootRequestId": request_id, "parentConversationId": conversation_id,
        "agentName": "cli", "agentType": "main"})
    return ev

def desktop_buddy5_sequence(uid, nick, buddy_id, buddy_name):
    """五连「进入 Buddy 应用」事件（点亮 Buddy_App/_QQ）。"""
    ev = []
    def mk(code, extra):
        e = {"eventCode": code, "mode": "LOCAL",
             "buddyId": buddy_id, "buddyName": buddy_name}
        e.update(extra)
        ev.append(e)
    mk("buddyapp_discover_click", {})
    mk("buddyapp_show", {"elementId": buddy_id, "elementName": buddy_name, "position": 2})
    mk("buddyapp_enter_click",
       {"elementId": buddy_id, "elementName": buddy_name, "position": 2, "isFirstPage": "1"})
    mk("buddyapp_auth_confirm_click", {"elementId": buddy_id, "elementName": buddy_name})
    mk("buddyapp_bindaccount_skip_click", {"elementId": buddy_id, "elementName": buddy_name})
    return ev

DESKTOP_UA = "WorkBuddy/5.5.6 WorkBuddy/5.5.6 CLI/2.137.1"

DESKTOP_BASE = "https://copilot.tencent.com"

def report_desktop_events(s, uid, nick, events):
    """桌面指纹上报：copilot.tencent.com/v2/report，**裸数组** + 桌面头族。

    对齐上游 ReportDesktopEvent：desktopBase=chatBase(copilot 域)、body 为裸数组、
    头含 X-Domain/X-Product/X-Request-ID/X-User-Id + 桌面 UA。
    """
    fp = desktop_fingerprint(uid, nick)
    arr = []
    for e in events:
        m = dict(fp)          # 先铺指纹
        m.update(e)           # 业务字段优先（可覆盖同名设备键）
        arr.append(m)
    hdr = {"Authorization": s.headers.get("Authorization", ""),
           "Accept": "application/json, text/plain, */*",
           "Content-Type": "application/json;charset=UTF-8",
           "User-Agent": DESKTOP_UA,
           "X-Domain": "copilot.tencent.com", "X-Product": "SaaS",
           "X-Request-ID": _new_message_id()}
    if uid:
        hdr["X-User-Id"] = uid
    s2 = requests.Session(); s2.trust_env = False
    try:
        r = s2.post(DESKTOP_BASE + "/v2/report", json=arr, headers=hdr,
                    timeout=20, verify=True)
        return r.status_code
    except Exception:
        return 0

def report_web_event(s, uid, nick, event_code, page_url, element_id, element_name):
    """以 web 域指纹上报单事件（Library_read）。"""
    now = int(time.time() * 1000)
    ev = {"eventCode": event_code, "timestamp": now, "reportDelay": 0,
          "pageURL": page_url, "elementId": element_id, "elementName": element_name,
          "os": "Win32", "arch": "", "osVersion": "10.0",
          "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
          "machineId": derive_id(uid, "webmachine"), "userId": uid, "userNickname": nick}
    return api_retry(s, "POST", BASE + "/v2/report", body={"common": {
        "userId": uid, "userNickname": nick, "ideName": "web",
        "ideType": "web", "machineId": derive_id(uid, "webmachine"),
        "mode": "CLOUD", "userAgent": "Mozilla/5.0", "os": "Win32",
        "timezone": "Asia/Shanghai"}, "events": [ev]})

def _accept_with_verify(s, code, log):
    """accept 并验证登记生效（读 results[].status + 回读 accept_status）。"""
    for attempt in (1, 2):
        r = s.post(BASE + "/v2/activity/growth/tasks/accept", json={"task_codes": [code]},
                   timeout=20, verify=True)
        status = ""
        try:
            d = r.json()
            results = (d.get("data") or {}).get("results") or []
            status = (results[0].get("status") or "") if results else (d.get("msg") or "")
        except Exception:
            pass
        t = prog(s, code)
        ast = t[0] if t else "not_accepted"
        ok = (r.status_code == 200 and status == "accepted" and ast != "not_accepted")
        if ok:
            return True
        if attempt > 1:
            log("      ✗ %s: accept %s 回读=%s" % (code, status or "无返回", ast))
        time.sleep(WRITE_GAP)
    return False

EXPERT_TASK_SPECS = {
    "expert_use_maidehao": {
        "id": "ex_GDl31WahyIH0",
        "name": "卖得好",
        "profession": "中国电商运营专家",
        "version": "1.0.1",
        "slug": "maidehao",
    },
    "expert_use_douyinyin": {
        "id": "ex_FbY5nlWTqDod",
        "name": "斗音音",
        "profession": "抖音策略师",
        "version": "1.0.2",
        "slug": "douyinyin",
    },
    "expert_use_shangjia_xuanchuan": {
        "id": "ex_Weo3x2EZuSDm",
        "name": "商家宣传设计师",
        "profession": "商家宣传页与海报设计师",
        "version": "1.6.0",
        "slug": "shangjia-xuanchuan",
    },
    "expert_use_bowangwang": {
        "id": "ex_WZY136wV5aMt",
        "name": "播旺旺",
        "profession": "直播电商教练",
        "version": "1.0.2",
        "slug": "bowangwang",
    },
}
DESKTOP_ONLY_TASK_CODES = frozenset(EXPERT_TASK_SPECS) | {
    "Expert_lighthouse", "WorkBuddy_Valorant",
}
LEVEL_TASK_CODES = {
    "first_chat", "skill_installed", "wechat_linked",
    "expert_summoned", "template_used",
}
_EXPERT_ID_RE = re.compile(r"^ex_[A-Za-z0-9]{6,64}$")
_TRUSTED_JUMP_HOST_SUFFIXES = ("workbuddy.cn", "codebuddy.cn", "tencent.com")


# 5.9.3.42398134-d4692421 官方安装包对应的构建号与 releaseDate；
# 不要用第三方仓库里抄错的 5.8.x 旧值冒充 5.9.3 指纹。
WORKBUDDY_UA_CN = "WorkBuddy/5.9.3 WorkBuddy/5.9.3 CLI/2.165.0"
DESKTOP_VERSION_CN = "5.9.3"
DESKTOP_COMMIT_CN = "d46924219e79332f49c37ccebf27292f87001b19"
DESKTOP_RELEASE_CN = 1793093056315
UA = WORKBUDDY_UA_CN
DESKTOP_UA = WORKBUDDY_UA_CN
VALORANT_EXPERT = {"id": "ex_xQHHD1u5Jkua", "name": "无畏契约拼豆专家", "version": "1.2.1"}


def _parse_expert_deeplink(value):
    """只接受 workbuddy://experts?expertId=ex_xxx 这一种专家深链。"""
    try:
        parsed = urlparse(value)
        if parsed.scheme.lower() != "workbuddy":
            return ""
        if parsed.netloc.lower() != "experts" or parsed.path not in ("", "/"):
            return ""
        if parsed.fragment:
            return ""
        ids = parse_qs(parsed.query, keep_blank_values=True).get("expertId", [])
        unique = {item.strip() for item in ids if item.strip()}
        if len(ids) != 1 or len(unique) != 1:
            return ""
        expert_id = unique.pop()
        return expert_id if _EXPERT_ID_RE.fullmatch(expert_id) else ""
    except (TypeError, ValueError):
        return ""

def _expert_id_from_jump_url(jump_url):
    """从任务 jump_url 的 deeplink 参数提取专家 ID，不接受任意 URL 内嵌值。"""
    if not isinstance(jump_url, str):
        return ""
    raw = jump_url.strip()
    if not raw:
        return ""
    direct = _parse_expert_deeplink(raw)
    if direct:
        return direct
    if raw.lower().startswith("deeplink="):
        deeplinks = parse_qs(raw, keep_blank_values=True).get("deeplink", [])
        if len(deeplinks) == 1:
            return _parse_expert_deeplink(deeplinks[0])
        return ""
    try:
        outer = urlparse(raw)
        if outer.scheme.lower() not in ("http", "https", "workbuddy") or outer.fragment:
            return ""
        if outer.scheme.lower() in ("http", "https"):
            host = (outer.hostname or "").rstrip(".").lower()
            if not any(host == suffix or host.endswith("." + suffix)
                       for suffix in _TRUSTED_JUMP_HOST_SUFFIXES):
                return ""
        deeplinks = parse_qs(outer.query, keep_blank_values=True).get("deeplink", [])
        if len(deeplinks) != 1:
            return ""
        return _parse_expert_deeplink(deeplinks[0])
    except (TypeError, ValueError):
        return ""

def _as_int(value, default=0):
    """把接口里可能为字符串/浮点的数字安全转成 int。"""
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        pass
    try:
        return int(float(value))
    except (TypeError, ValueError, OverflowError):
        return default

def _new_conversation_id():
    """官方会话级 ID：UUID v4（36 字符，带横线）。"""
    return str(uuid.uuid4())

def _new_message_id():
    """官方消息/请求级 ID：32 hex，前 48 bit 为毫秒时间戳。"""
    return "%012x%s" % (int(time.time() * 1000), uuid.uuid4().hex[:20])

def _api_code_ok(code):
    """常见成功业务码：0 / 200，兼容字符串形态。"""
    return code in (0, 200, "0", "200")

def _dig(obj, key):
    """在 data/result/response 等常见信封里递归查找字段。"""
    if isinstance(obj, dict):
        if key in obj and obj[key] is not None:
            return obj[key]
        for wrapper in ("data", "result", "resp", "response"):
            nested = obj.get(wrapper)
            if isinstance(nested, dict):
                found = _dig(nested, key)
                if found is not None:
                    return found
    return None

def _env_enabled(name, default=True):
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() not in ("0", "false", "no", "off", "")

def _growth_task_rows(s, headers=None, path="/v2/activity/growth/tasks"):
    """读取一份成长任务原始行；单源失败返回空列表。"""
    try:
        payload = s.get(BASE + path, timeout=25,
                        verify=True, headers=headers).json() or {}
        rows = (payload.get("data") or {}).get("tasks", [])
        return [task for task in rows if isinstance(task, dict)]
    except Exception:
        return []

def _growth_task_row(s, code):
    """桌面成长任务原始行（含 jump_url / valid_end 等字段）；未下发返回 None。"""
    for task in _growth_task_rows(s):
        if task.get("task_code") == code or task.get("code") == code:
            return task
    return None

def _expert_spec_for_task(s, code):
    """返回内置专家定义；合法任务 jump_url 中的新 ID 优先于静态兜底。"""
    stored = EXPERT_TASK_SPECS.get(code)
    if not stored and not str(code).startswith("expert_use_"):
        return {}
    row = _growth_task_row(s, code) or {}
    title = str(
        row.get("title") or row.get("task_title") or row.get("task_name")
        or TASK_NAME_CN.get(code) or code)
    spec = dict(stored or {
        "id": "",
        "name": "",
        "profession": title,
        "version": "",
        "slug": str(code),
    })
    dynamic_id = _expert_id_from_jump_url(row.get("jump_url"))
    if dynamic_id:
        spec["id"] = dynamic_id
    return spec

def _market_expert_by_id(s, keyword, expected_id):
    """分页搜索专家市场，按 expert_id 精确落位；无 ID 时只接受唯一同名结果。"""
    keyword = str(keyword or "").strip()
    expected_id = str(expected_id or "").strip()
    if not keyword:
        return None
    if expected_id and not _EXPERT_ID_RE.fullmatch(expected_id):
        return None
    candidates = {}
    for page in range(1, 4):
        try:
            response = api_retry(
                s, "POST", CBDOMAIN + "/v2/operation-platform/market/expert/list",
                body={"page": page, "page_size": 20, "keyword": keyword},
            )
            data = response.json().get("data") or {}
            rows = data.get("experts") or data.get("items") or []
        except Exception:
            break
        if not rows:
            break
        for row in rows:
            if not isinstance(row, dict):
                continue
            expert_id = str(
                row.get("expert_id") or row.get("source_id") or row.get("id") or "")
            if not _EXPERT_ID_RE.fullmatch(expert_id):
                continue
            display = _extract_name(
                row.get("display_name_zh") or row.get("displayName")
                or row.get("name") or "")
            profession = _extract_name(
                row.get("profession_zh") or row.get("profession") or "")
            version = row.get("version")
            if not version:
                meta = row.get("_meta") or {}
                version = meta.get("version") if isinstance(meta, dict) else ""
            candidate = {
                "id": expert_id,
                "name": display or expert_id,
                "profession": profession or keyword,
                "version": str(version or ""),
            }
            if expected_id and expert_id == expected_id:
                return candidate
            if not expected_id and keyword in (display, profession):
                candidates[expert_id] = candidate
        if len(rows) < 20:
            break
    if not expected_id and len(candidates) == 1:
        return next(iter(candidates.values()))
    return None

def _run_local_expert_task(s, uid, nick, log, task_code, expert, conv_name="expert"):
    """LOCAL 专家任务共用链：真实对话 + 召唤 + actual_use(mode:LOCAL)。"""
    label = expert.get("profession") or expert.get("name") or task_code
    st, cur, tgt = prog(s, task_code)
    if st is None:
        log("   %s: 不在当前任务列表，跳过" % label)
        return
    if st in ("completed", "claimed"):
        log("   %s: %s %s/%s" % (label, st, cur, tgt))
        return
    expert = dict(expert)
    if expert.get("id") and not _EXPERT_ID_RE.fullmatch(str(expert.get("id") or "")):
        log("   %s: 专家 ID 格式无效，跳过" % label)
        return
    profession = expert.get("profession") or expert.get("name") or task_code
    try:
        market = _market_expert_by_id(s, profession, expert.get("id", ""))
        if market:
            expert.update(market)
        else:
            for item in get_normal_experts(100):
                if (item.get("id") or "") == expert["id"]:
                    expert["id"] = item.get("id") or expert["id"]
                    expert["name"] = item.get("name") or expert["name"]
                    expert["profession"] = (
                        item.get("profession") or expert.get("profession") or profession)
                    expert["version"] = item.get("version") or expert["version"]
                    break
    except Exception:
        pass
    if not _EXPERT_ID_RE.fullmatch(str(expert.get("id") or "")):
        log("   %s: 专家市场返回了无效 ID，跳过" % label)
        return
    display_name = expert.get("name") or expert["id"]
    expert_title = expert.get("profession") or profession
    label = expert_title
    prompt = "你好，请简单介绍一下%s，回答OK即可" % expert_title
    chat_model, report_model = expert_chat_models()
    conv_id = ""
    mid = ""
    try:
        growth_events = [{
            "eventCode": "ExpertActualUse", "id": expert["id"],
            "extra": {"name": display_name, "expertTitle": expert_title,
                      "expertType": "agent", "source": "builtin",
                      "version": expert["version"], "cost": 0,
                      "characterCount": len(prompt)},
            "expertType": "agent",
        }]
        meta = {"codebuddy.ai": {
            "growthEvent": json.dumps(growth_events, ensure_ascii=False),
            "promptRequestId": str(uuid.uuid4()),
            "clientSendTime": int(time.time() * 1000), "userId": uid,
            "mode": "LOCAL", "model": report_model, "expertId": expert["id"],
            "expert": {"id": expert["id"], "name": display_name, "prompt": prompt[:50]},
            "tags": ["expert:" + expert["id"]],
        }}
        conv_id, _txt, mid = webchat2(s, conv_name, prompt, meta, model=chat_model)
    except Exception as exc:
        log("   %s: 对话异常 %s" % (label, str(exc)[:50]))
    if conv_id and mid:
        summon = [
            {"eventCode": "expert_summon_click", "id": expert["id"], "name": display_name,
             "expertTitle": expert_title, "type": "agent", "expertType": "agent",
             "source": "builtin", "mode": "LOCAL"},
            {"eventCode": "expert_summoned", "id": expert["id"], "name": display_name,
             "expertTitle": expert_title, "type": "agent", "expertType": "agent",
             "source": "builtin", "version": expert["version"], "mode": "LOCAL"},
        ]
        chain = desktop_chat_sequence(uid, nick, conv_id, mid, mid, report_model, report_model)
        for event in chain:
            if event.get("eventCode") == "agent_task_created":
                event.update({"has_expert": True, "expert_id": expert["id"],
                              "expert_name": display_name, "expert_industry_id": ""})
        chain.append({
            "eventCode": "expert_actual_use", "id": expert["id"], "name": display_name,
            "expertTitle": expert_title, "type": "", "expertType": "agent",
            "source": "builtin", "version": expert["version"], "cost": 0,
            "characterCount": len(prompt), "mode": "LOCAL",
            "conversationId": conv_id, "requestId": mid, "messageId": mid,
            "requestModelId": report_model, "requestModelName": report_model,
        })
        try:
            report_desktop_events(s, uid, nick, summon + chain)
        except Exception as exc:
            log("   %s: 桌面链上报失败 %s" % (label, str(exc)[:50]))
        time.sleep(4)
        status = prog(s, task_code)[0]
        if status in ("completed", "claimed"):
            st, cur, tgt = prog(s, task_code)
            log("   %s: %s %s/%s" % (label, st, cur, tgt))
            return
    try:
        request_id = mid or _new_message_id()
        conversation_id = conv_id or _new_conversation_id()
        report(s, uid, nick, [
            {"eventCode": "expert_summoned", "id": expert["id"], "name": display_name,
             "type": "agent", "expertTitle": expert_title, "expertType": "agent",
             "source": "builtin", "timestamp": int(time.time() * 1000)},
            {"eventCode": "expert_actual_use", "id": expert["id"], "name": display_name,
             "expertTitle": expert_title, "type": "", "expertType": "agent",
             "source": "builtin", "version": expert["version"], "cost": 0,
             "characterCount": len(prompt), "mode": "LOCAL",
             "conversationId": conversation_id,
             "requestId": request_id, "messageId": request_id,
             "requestModelId": report_model, "requestModelName": report_model,
             "userId": uid},
        ])
        time.sleep(3)
    except Exception as exc:
        log("   %s: 失败 %s" % (label, str(exc)[:60]))
    st, cur, tgt = prog(s, task_code)
    log("   %s: %s %s/%s" % (label, st, cur, tgt))

def t_valorant(s, uid, nick, log):
    """无畏契约拼豆专家：真实对话 + 专家召唤/使用桌面链。"""
    expert = dict(VALORANT_EXPERT)
    _run_local_expert_task(
        s, uid, nick, log, "WorkBuddy_Valorant", expert, conv_name="valorant")

def t_expert_use_task(s, uid, nick, log, task_code):
    """新增 expert_use 任务：内置 ID 兜底，任务 jump_url 可安全覆盖专家 ID。"""
    expert = _expert_spec_for_task(s, task_code)
    if not expert:
        log("   %s: 缺少专家任务配置，跳过" % task_code)
        return
    _run_local_expert_task(
        s, uid, nick, log, task_code, expert,
        conv_name="expert-" + str(expert.get("slug") or "task"))

def desktop_playbook_events(uid, nick, case_id="01-ProductDesign", case_name="产品设计"):
    """Sequential_Tasks_7 的 PC 口径：桌面对话链 + 灵感点击/提示事件。"""
    conversation_id = _new_conversation_id()
    request_id = _new_message_id()
    message_id = "msg-" + request_id[-8:]
    events = desktop_chat_sequence(
        uid, nick, conversation_id, request_id, message_id)
    payload = {
        "id": case_id, "name": case_name, "type": "document",
        "categoryId": "", "categoryName": "",
    }
    cta = dict(payload)
    cta.update({
        "eventCode": "playbook_cta_click", "source": "discover",
        "position": 0, "conversationId": conversation_id,
        "requestId": request_id, "messageId": message_id,
    })
    send = dict(payload)
    send.update({
        "eventCode": "playbook_prompt_send", "source": "discover",
        "promptLength": 30, "isOfficial": 1,
        "conversationId": conversation_id, "requestId": request_id,
        "messageId": message_id, "skills": "", "skillNames": "",
    })
    events.extend([cta, send])
    return events

TASK_NAME_CN.update({'accept': '批量接取待接任务', 'Sequential_Tasks_7': 'PC灵感功能', 'WorkBuddy_Valorant': '无畏契约拼豆专家', 'expert_use_maidehao': '中国电商运营专家', 'expert_use_douyinyin': '抖音策略师', 'expert_use_shangjia_xuanchuan': '商家宣传页与海报设计师', 'expert_use_bowangwang': '直播电商教练', 'daily_activity': '每日活跃', 'checkin': '每日签到', 'travel': '猫猫旅行', 'claim': '达标领奖', 'buddy_info': 'Buddy信息', 'badges': '徽章查询', 'lottery': '抽奖', 'blindbox': '盲盒', 'redeem': '连登兑换', 'makeup': '昨日补签', 'gift': '礼包补偿'})

# ---------- 独立维护边界与执行器 ----------
DRY = False
ERRORS = []
REQUEST_COUNT = 0
SECRETS = []
ACTIVE_TAG = '任务'
RealSession = requests.Session

TASK_NAMES = (
    '配置检查', '凭据检查与按需续期', '凭据检查与显式续期', '检查凭据及按需兑换访问令牌',
    '检查账号参数', '只读旅行状态与目的地', '独立猫猫旅行', '独立开学季 query',
    '独立开学季 share', '独立开学季 report', '独立开学季 growth', '独立开学季 claim',
    '独立开学季 lottery', '只读签到状态面板', '桌面成长任务', '小程序成长任务',
    '等级里程碑', '只读积分日报', '只读国际版积分日报', '独立领取一次性专家加油包',
    '活动探测、每日奖励领取与回读', '独立模型保活', '账号身份、积分、用量、成长及任务查询', '每日签到',
    '批量接取待接任务', '达标领奖', '猫猫旅行', 'Buddy信息',
    '徽章查询', '抽奖', '盲盒', '礼包补偿',
    '昨日补签', '每日活跃', '连登兑换', '设计创意模式',
    '召唤3次专家团', '发现应用', '和平精英主题', '体验资料库',
    '召唤5次专家', '使用5个模板', 'GLM-5.2模型对话', '夜猫子活动',
    '腾讯轻量云专家', '小程序对话', '小程序专家对话', '小程序对话5次',
    '小程序定时任务', '小程序GLM5.2', '小程序对话10次', 'PC灵感功能',
    '无畏契约拼豆专家', '中国电商运营专家', '抖音策略师', '商家宣传页与海报设计师',
    '直播电商教练', '成长任务最终领奖', '加油站状态查询', '加油站每日领取',
    '查询签到状态（双接口兜底）', '领取每日积分', '刷新活动及积分', '查询账户余额',
    '查询积分发放与到期记录', '查询今日状态', '读取真实余额基准', '领取每日签到积分',
    '核验服务端签到状态', '核验真实资源包增长',
    '检查 JSON 凭据有效期', '查询 JSON 账号签到状态', '领取并核验 JSON 账号签到积分',
    '查询 JSON 账号积分日报', '领取 JSON 账号国际试用包', '显式续期 JSON 账号',
    '只读成长热力图统计', '只读加油站余额', '只读资源周期额度', '只读连登兑换进度',
    '生成积分到期播报',
)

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


class TaskResults:
    def __init__(self):
        self.details = {name: dict.fromkeys(('success', 'already_complete', 'skipped', 'failed'), 0)
                        for name in TASK_NAMES}
        self.business = {}
        self.account = 0
        self.name = '配置检查'
        self.footer = ''

    def begin(self, account, name):
        self.account, self.name = account, name

    def note(self, value):
        values = self.business.setdefault(self.account, {}).setdefault(self.name, [])
        if len(values) < 12 and value not in values:
            values.append(value)

    def record(self, outcome):
        outcome = 'already_complete' if outcome in ('already', 'alreadyComplete') else outcome
        self.details[self.name][outcome] += 1

    def attach(self, summary, dry, title, *, disabled=False, default_listed=True, selectors=(),
               extra_lines=()):
        if summary['status'] == 'configuration-error':
            self.begin(0, '配置检查')
            self.record('failed')
            self.note('请核对本入口的凭据与运行参数')
        summary['task_details'] = self.details
        summary['business_results'] = {str(key): value for key, value in self.business.items()}
        daily_outcomes = summary.get('dailyAccountOutcomes')
        if daily_outcomes is not None:
            body = ['账号总数%d，成功%d，已完成%d，跳过%d，失败%d，预演通过%d' % (
                summary['accounts'], daily_outcomes['success'], daily_outcomes['already'],
                daily_outcomes['skipped'], daily_outcomes['failed'], daily_outcomes['dryRunPassed'])]
        else:
            body = ['账号总数%d，成功%d，失败%d；%s' % (
                summary['accounts'], summary.get('succeeded', summary.get('success', 0)),
                summary['failed'], summary['status'])]
            if 'skippedAccounts' in summary:
                body[0] += '；跳过%d' % summary['skippedAccounts']
        for name, counts in self.details.items():
            if not any(counts.values()):
                continue
            body.append('%s：成功%d，已完成%d，跳过%d，失败%d' % (
                name, counts['success'], counts['already_complete'], counts['skipped'], counts['failed']))
            for account, outcomes in self.business.items():
                if name in outcomes:
                    label = '配置' if account == 0 else '账号%d' % account
                    body.append('  %s：%s' % (label, '；'.join(outcomes[name])))
        body.extend(extra_lines)
        self.footer, _ = random_text(dry_run=dry or summary['status'] in ('help', 'configuration-error'))
        try:
            return '已关闭' if disabled else notify_summary(
                title, '\n'.join([*body, self.footer]), dry, default_listed, selectors)
        except Exception:
            return '通知失败（保留业务退出码）'


TASK_RESULTS = TaskResults()

def business_result(message):
    """记录经过字段白名单提取的业务结果，同时写入阶段日志。"""
    TASK_RESULTS.note(message)
    timeline(message)

def business_values(**values):
    # 只记录调用方选出的有限数值和布尔状态，不接受服务端自由文本。
    fields = []
    for label, value in values.items():
        if type(value) is bool:
            fields.append('%s%s' % (label, '是' if value else '否'))
        elif type(value) is int or (type(value) is float and math.isfinite(value)):
            fields.append('%s%s' % (label, value))
    if fields:
        TASK_RESULTS.note('，'.join(fields))


def timeline(text):
    _ql_log_print('[%s][%s] %s' % (time.strftime('%H:%M:%S'), ACTIVE_TAG, text), flush=True)

class SafeError(RuntimeError):
    pass


class AccountRestricted(SafeError):
    """Stop work after an official verification or frequency restriction."""


class ClaimDeferred(SafeError):
    """Claim accepted by server but not yet visible in status; wait for next run."""


SIGNIN_CLAIM_IN_FLIGHT_WAIT = 3.0


def checkin_claim_in_flight(http_status, payload):
    if http_status != 429 or not isinstance(payload, dict):
        return False
    if str(payload.get('code')) not in ('10001', 10001):
        return False
    msg = payload.get('msg')
    return isinstance(msg, str) and msg.strip() in ('请求处理中', '请求处理中，请勿重复操作')


def checkin_receipt_already(http_status, body):
    if checkin_claim_in_flight(http_status, body):
        return False
    if body is None:
        return 200 <= http_status < 300
    if not isinstance(body, dict):
        return False
    if str(body.get('code')) in ('10001', '409', 10001, 409):
        return True
    msg = body.get('msg')
    if isinstance(msg, str) and re.match(
            r'^(?:您|你)?(?:今日|今天)?(?:已经|已)(?:签到(?:过)?|签过|打卡(?:过)?)(?:了)?(?:$|[。！!，,；;\s])',
            msg.strip(),
    ) is not None:
        return True
    return False


def workbuddy_restricted(http_status, payload=None):
    if http_status in (403, 429):
        return True
    if not isinstance(payload, dict):
        return False
    message = ' '.join(payload.get(key, '') for key in ('msg', 'message') if isinstance(payload.get(key), str))
    return str(payload.get('code')) in ('403', '429') or any(
        text in message for text in ('验证码', '需要验证', '风控', '请求频繁', '限流')
    )


def plain_checkin_credit(body):
    if not isinstance(body, dict) or body.keys() & {
            'code', 'msg', 'error', 'message', 'data', 'result', 'resp', 'response'}:
        return None
    if body.get('success', True) is not True:
        return None
    credit = body.get('credit')
    if type(credit) is int and credit >= 0:
        return credit
    if type(credit) is float and math.isfinite(credit) and credit >= 0:
        return credit
    return None


class SafeSession(RealSession):
    def request(self, method, url, **kwargs):
        global REQUEST_COUNT
        checkin_receipt = kwargs.pop('checkin_receipt', False)
        if DRY:
            raise SafeError('断网预演禁止 HTTP')
        if getattr(self, '_account_restricted', False):
            raise AccountRestricted('当前账号已因官方限制停止请求')
        from urllib.parse import urlparse
        host = urlparse(url).hostname
        if host not in {'www.workbuddy.cn', 'www.codebuddy.cn', 'copilot.tencent.com',
                        'acc-1258344699.cos.accelerate.myqcloud.com'}:
            ERRORS.append(((method,url),'非许可接口'))
            raise SafeError('非许可接口')
        kwargs['verify'] = True
        kwargs['timeout'] = kwargs.get('timeout') or 25
        kwargs['allow_redirects'] = False
        REQUEST_COUNT += 1
        try:
            r = super().request(method, url, **kwargs)
            if (checkin_receipt and method == 'POST' and r.status_code == 429
                    and url == BASE + '/v2/billing/meter/daily-checkin'):
                try:
                    inflight_body = r.json()
                except (ValueError, UnicodeError, RecursionError):
                    inflight_body = None
                if checkin_claim_in_flight(r.status_code, inflight_body):
                    timeline('签到接口返回处理中，继续回读今日状态')
                    return r
            if workbuddy_restricted(r.status_code):
                raise AccountRestricted('官方服务要求验证或请求已限流')
            if (checkin_receipt and method == 'POST' and r.status_code == 400
                    and url == BASE + '/v2/billing/meter/daily-checkin'):
                data = r.json()
                if isinstance(data, dict) and daily_already(data):
                    timeline('签到接口返回 HTTP 400 和业务码10001，继续回读今日状态')
                    return r
            if r.status_code == 400 and '/activity/growth/tasks/' in url and url.endswith('/claim') and not (kwargs.get('headers') or {}).get('x-client-platform'):
                return r
            if r.status_code < 200 or r.status_code >= 300:
                raise SafeError('HTTP %d' % r.status_code)
            if not kwargs.get('stream'):
                d = r.json()
                if workbuddy_restricted(r.status_code, d):
                    raise AccountRestricted('官方服务要求验证或请求已限流')
                # 无账号认证的专家市场 JSON 不使用业务 code。
                if host != 'acc-1258344699.cos.accelerate.myqcloud.com':
                    if (checkin_receipt and method == 'POST' and r.status_code == 200
                            and url == BASE + '/v2/billing/meter/daily-checkin'):
                        if d is None or (isinstance(d, dict) and daily_already(d)):
                            timeline('签到接口返回已签到回执，继续回读今日状态')
                            return r
                        if plain_checkin_credit(d) is not None:
                            timeline('签到接口返回积分回执，继续回读今日状态')
                            identity(d)
                            return r
                    if not isinstance(d, dict) or type(d.get('code')) not in (int,str) or d.get('code') not in (0, 200, '0', '200'):
                        raise SafeError('业务码缺失或失败')
                    if not isinstance(d.get('data'), dict):
                        raise SafeError('业务数据结构变化')
            if not kwargs.get('stream') and host != 'acc-1258344699.cos.accelerate.myqcloud.com':
                identity(d['data'])
            ERRORS[:] = [item for item in ERRORS if item[0] != (method,url)]
            timeline('%s 请求：HTTP %d，业务响应已校验' % (method.upper(), r.status_code))
            return r
        except AccountRestricted:
            self._account_restricted = True
            raise
        except Exception as e:
            reason = str(e) if isinstance(e, SafeError) else '网络或响应解析失败'
            ERRORS.append(((method,url),reason))
            timeline('❌ ' + reason)
            raise SafeError(reason) from None

requests.Session = SafeSession

def _parse_env_tokens(raw):
    items = []
    for line in raw.splitlines():
        line = line.strip().strip('"').strip("'")
        if not line:
            continue
        # 先取首字段；配套 AT/RT 再仅切一次，保留 RT 后面的完整文本。
        first, sep, tail = line.partition(':')
        if sep and not first.startswith('eyJ'):
            at, sep2, rt = tail.partition(':')
            items.append((first, at if sep2 else '', rt if sep2 else at))
        elif sep:
            items.append(('', first, tail))
        else:
            items.append(('', '' if _token_kind(line) == 'RT' else line,
                          line if _token_kind(line) == 'RT' else ''))
    return items

def safe_number(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return '?'

def credit_number(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            value = float(value)
        except ValueError:
            return None
    if isinstance(value, float) and math.isfinite(value):
        return int(value) if value.is_integer() else value
    return None

def identity(data):
    for key in ('nickname', 'display_name', 'displayName', 'username', 'uid'):
        value = data.get(key)
        if isinstance(value, (str, int)) and str(value):
            value = str(value)
            if any(s and s in value for s in SECRETS) or re.search(r'(?<!\d)1[3-9]\d{9}(?!\d)', value):
                continue
            if re.search(r'(?i)(?:bearer\s+\S+|(?:token|cookie|session|authorization|device[_-]?id)\s*[:=]\s*\S+|eyJ[\w-]+\.[\w-]+\.[\w-]+)', value):
                continue
            timeline('账号身份：' + value.replace('\n', ' ').replace('\r', ' '))
            return

# upstream recipes' free-form server messages are intentionally not printed.
# Every request and final state is logged by the maintained executor instead.
def recipe_log(_message):
    pass

def ensure_first_buddy(s, uid, nick, log):
    # Never consent implicitly as an accept prerequisite.
    if has_buddy(s) is True:
        return True
    raise SafeError('请本人在官方客户端阅读并同意领养协议')

def _heatmap_today_score(s):
    """读取成长热力图今日 score；未找到或查询失败返回 None。"""
    try:
        payload = s.get(
            BASE + "/v2/activity/growth/heatmap",
            timeout=20, verify=True).json() or {}
        data = payload.get("data") or {}
        today_value = data.get("today")
        if isinstance(today_value, dict):
            today = str(today_value.get("date") or "")[:10]
        else:
            today = str(today_value or "")[:10]
        if not today:
            today = beijing_today().isoformat()
        for cell in data.get("cells") or []:
            if not isinstance(cell, dict):
                continue
            if str(cell.get("date") or "")[:10] != today:
                continue
            score = cell.get("score")
            if type(score) in (int, float):
                return score
        return None
    except Exception:
        return None

def t_daily_activity(s, uid, nick, log):
    if os.getenv('WORKBUDDY_ALLOW_REPORT','0') != '1':
        raise SafeError('每日活跃需显式 WORKBUDDY_ALLOW_REPORT=1')
    score = _heatmap_today_score(s)
    if score is None or not math.isfinite(score) or score < 0:
        raise SafeError('今日活跃读数未知，未上报事件')
    if score > 0:
        timeline('☑️ 今日热力图已点亮')
        return 'alreadyComplete'
    now = int(time.time() * 1000)
    conv_id = _new_conversation_id()
    request_id = _new_message_id()
    event = {
        "eventCode": "chat_request_send",
        "timestamp": now,
        "reportDelay": 0,
        "mode": "craft",
        "conversationId": conv_id,
        "requestId": request_id,
        "inputLength": 12,
        "requestModelId": "deepseek-v4-flash",
        "requestModelName": "DeepSeek V4 Flash",
        "isPlan": False,
        "isAutoExecuteTerminal": False,
        "isAutoModify": False,
        "codebaseEnable": False,
        "maxToken": 0,
        "maxSteps": 0,
        "temperature": 0,
        "maxRetries": 0,
        "mentionContexts": [],
        "knowledgeId": [],
        "knowledgeName": [],
        "codebaseId": "",
        "mentionContextCount": 0,
        "command": "",
        "expertId": "",
        "recommendId": "",
        "skillId": "",
        "skillCount": 0,
        "totalCount": 0,
        "fileUri": "",
        "presentAt": now,
        "traceId": "",
        "rootRequestId": request_id,
        "parentConversationId": conv_id,
        "agentName": "default",
        "agentType": "conversation",
        "userId": uid,
    }
    status = report(s,uid,nick,[event],base=CBDOMAIN,
                    headers={'Origin':CBDOMAIN,'Referer':CBDOMAIN+'/',
                             'User-Agent':WORKBUDDY_UA_CN,'X-User-Id':uid,
                             'X-Domain':'copilot.tencent.com'})
    if status not in (200,201):
        raise SafeError('活跃事件未通过业务校验')
    score = _heatmap_today_score(s)
    if score == 0 and _env_enabled('WORKBUDDY_ACTIVITY_CHAT_FALLBACK', True):
        timeline('活跃事件未计分，按配置补一次真实模型对话（可能消耗积分）')
        conv, reply, mid = webchat2(s,'activity','你好，回答OK即可')
        if conv and reply:
            time.sleep(3)
            score = _heatmap_today_score(s)
    if score is None or score <= 0:
        raise SafeError('今日活跃未通过热力图回读核验')
    timeline('✅ 今日热力图计分已回读确认；不代表真实桌面业务完成')
    return 'success'


GROWTH = [
    ('canvas', ['create_canvas','automation_1','playbook_prompt'], t_canvas_automation),
    ('team_3', ['Expert_team_use_3'], t_team_3),
    ('apps', ['Buddy_App','Buddy_App_QQ'], t_buddy_apps),
    ('theme', ['Hp_Appearance'], t_theme),
    ('library', ['Library_read'], t_library),
    ('expert_5', ['expert_5'], t_expert_5),
    ('template_5', ['template_5'], t_template_5),
    ('chat_5', ['Model_chat_GLM5.2','chat_5'], t_glm52),
    ('black_cat', ['black_cat'], t_black_cat),
    ('Expert_lighthouse', ['Expert_lighthouse'], t_lighthouse),
] + [('Sequential_Tasks_%d' % i, ['Sequential_Tasks_%d' % i], globals()['t_sequential_tasks' + ('' if i == 1 else '_%d' % i)]) for i in range(1,8)]

for _expert_code in ['WorkBuddy_Valorant', *EXPERT_TASK_SPECS]:
    def _expert_action(s, uid, nick, log, code=_expert_code):
        if code == 'WorkBuddy_Valorant':
            return t_valorant(s,uid,nick,log)
        return t_expert_use_task(s,uid,nick,log,code)
    GROWTH.append((_expert_code, [_expert_code], _expert_action))

# Stage selection is fail-closed: misspelled or unsupported names are config errors.
DEFAULT_TASKS = {'checkin', 'travel', 'claim', 'buddy_info', 'badges'}
ALLOWED = DEFAULT_TASKS | {'lottery','blindbox','redeem','gift','makeup','daily_activity','accept'}
for alias, codes, fn in GROWTH:
    ALLOWED.add(alias.lower())
    ALLOWED.update(c.lower() for c in codes)

def read_data(s, path, method='GET', body=None, headers=None):
    r = s.request(method, BASE + path, json=body if method != 'GET' else None, headers=headers)
    return r.json()['data']


def legacy_accounts():
    """旧变量只按行读取；uid:AT 与 备注:uid:AT 仅在前段切分，令牌文本完整保留。"""
    rows = []
    for raw in (os.getenv('WB_ACCESS_TOKENS', ''), os.getenv('WB_ACCESS_TOKEN', '')):
        rows.extend(line.strip() for line in raw.splitlines() if line.strip())
    shared_uid = os.getenv('WB_USER_ID', '').strip()
    if shared_uid and len(rows) > 1:
        raise SafeError('WB_USER_ID 仅支持单账号；多账号请逐行使用 uid:AT')
    accounts = []
    for line in rows:
        line = line.strip('"\'`')
        uid = shared_uid
        if line.lower().startswith('bearer '):
            line = line[7:].strip()
        else:
            parts = line.split(':')
            if len(parts) >= 3 and not line.startswith('eyJ'):
                uid = parts[1].strip()
                line = ':'.join(parts[2:]).strip()
            elif len(parts) == 2 and not line.startswith('eyJ'):
                uid, line = parts[0].strip(), parts[1].strip()
            elif ':' in line:
                uid, _, line = line.partition(':')
                uid = uid.strip()
                line = line.strip()
        # 旧输入错误在对应账号阶段拦截，不妨碍其余账号。
        accounts.append((uid.strip() if uid else '', line.strip(), ''))
    return accounts


def probe_accounts(accounts, *, legacy):
    def account_key(note, token):
        uid = note if legacy and note else uid_of(token)
        return (uid, token) if type(uid) in (str, int) else None

    seen = {account_key(note, at) for note, at, _ in accounts if at}
    for line in os.getenv('GAOREN_ACCESS_TOKEN', '').splitlines():
        token = line.strip()
        if not token:
            continue
        if token.lower().startswith('bearer '):
            token = token[7:].strip()
        key = account_key('', token)
        if key is None or key not in seen:
            accounts.append(('', token, ''))
            seen.add(key)
    return accounts


def panel_text(value):
    """展示白名单字段，排除凭据和手机号，禁止控制字符干扰日志。"""
    if not isinstance(value, str):
        return ''
    if any(secret and secret in value for secret in SECRETS):
        return ''
    if re.search(r'(?<!\d)1[3-9]\d{9}(?!\d)', value):
        return ''
    if re.search(r'(?i)bearer|token|cookie|eyJ[A-Za-z0-9_-]+\.', value):
        return ''
    return ' '.join(value.split())[:280]


def checkin_panel(data):
    """只整理官方状态字段，缺失可选展示字段不会推断业务成功。"""
    lines = []
    activity = panel_text(data.get('activity_name'))
    if activity:
        lines.append('活动 ' + activity)
    period = []
    for key in ('start_time', 'end_time'):
        value = data.get(key)
        if isinstance(value, str):
            value = value.strip()[:19]
            period.append(value if re.fullmatch(r'\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}:\d{2})?', value) else '?')
        elif type(value) in (int, float) and math.isfinite(value) and 0 < value < 1e14:
            try:
                stamp = value / 1000 if value > 1e11 else value
                period.append(datetime.datetime.fromtimestamp(stamp, datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d'))
            except (OverflowError, OSError, ValueError):
                period.append('?')
        else:
            period.append('?')
    if period != ['?', '?']:
        lines.append('活动周期 %s 至 %s' % tuple(period))
    for key, label in (('streak_days', '连续签到天数'), ('daily_credit', '每日基础积分'),
                       ('today_credit', '今日积分'), ('total_credits', '累计积分'),
                       ('streak_bonus_credit', '连签奖励积分')):
        value = data.get(key)
        if type(value) in (int, float) and math.isfinite(value):
            lines.append('%s %s' % (label, value))
    checked = data.get('today_checked_in')
    lines.append('今日状态 ' + ('已签到' if checked is True else '未签到' if checked is False else '未知'))
    bonus = data.get('streak_bonus_days')
    bonus = bonus if isinstance(bonus, list) else [bonus]
    nodes = set()
    for value in bonus:
        if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) < 6:
            value = int(value)
        if type(value) is int and value > 0:
            nodes.add(value)
    nodes = sorted(nodes)
    if nodes:
        lines.append('连签奖励节点 ' + ' / '.join('%d天' % v for v in nodes))
    streak = data.get('streak_days')
    next_day = next((v for v in nodes if type(streak) is int and v > streak), data.get('next_streak_day'))
    if type(next_day) is int and next_day > 0:
        lines.append('下一奖励节点 %d天' % next_day)
        if type(streak) is int:
            lines.append('距下一节点 %d天' % max(0, next_day - streak))
    week = data.get('week_progress')
    if isinstance(week, list) and week and all(type(v) is bool for v in week[:7]):
        marks = ['●' if v else '○' for v in week[:7]]
        today_index = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).weekday()
        if today_index < len(marks):
            marks[today_index] = '[' + marks[today_index] + ']'
        lines.append('本周打卡 %s（%d/%d）' % (' '.join(marks), sum(week[:7]), len(marks)))
    dates = data.get('checkin_dates')
    if isinstance(dates, list):
        normalized = []
        for value in dates:
            if isinstance(value, dict):
                value = value.get('date') or value.get('day') or value.get('ds')
            if isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
                normalized.append(value)
        if normalized:
            lines.append('本期打卡%d天；最近记录 %s' % (len(normalized), ' '.join(sorted(normalized)[-14:])))
    actions = []
    for key in ('action_button', 'claim_button_text'):
        value = data.get(key)
        if isinstance(value, dict):
            value = '' if value.get('show') is False else next((value.get(k) for k in ('text', 'label', 'title', 'name') if value.get(k)), '')
        text = panel_text(value)
        if text:
            actions.append(text)
    if actions:
        lines.append('网页端操作提示 ' + '、'.join(actions) + '（请在官方网页操作）')
    return lines


def show_checkin_panel(data):
    for line in checkin_panel(data):
        timeline(line)


def status_panel(s, index, reports, retries):
    if DRY:
        lines = ['断网预演，仅验证状态查询流程']
    else:
        data = None
        for attempt in range(retries + 1):
            try:
                data = read_checkin_status(s)
                break
            except SafeError as exc:
                # 仅网络异常及5xx重试只读查询，认证及业务错误立即失败。
                if attempt == retries or not (str(exc) == '网络或响应解析失败' or re.fullmatch(r'HTTP 5\d\d', str(exc))):
                    raise
                time.sleep(2 ** attempt)
        if type(data.get('active')) is not bool or type(data.get('today_checked_in')) is not bool:
            raise SafeError('签到状态字段缺失或类型变化')
        lines = checkin_panel(data)
        business_values(今日已签=data['today_checked_in'], 活动开放=data['active'],
                        今日积分=data.get('today_credit'), 累计积分=data.get('total_credits'),
                        连签天数=data.get('streak_days'))
    for line in lines:
        timeline(line)
    reports.append({'account': '账号%d' % index, 'uid': '', 'ok': True, 'lines': lines})
    return 'success'


# 每日重复任务用于诊断下发差异，独立于接单和领奖规则。
CORE_DAILY_CODES = frozenset({
    'create_canvas', 'playbook_prompt', 'automation_1', 'Expert_team_use_3',
    'chat_5', 'expert_5', 'template_5', 'Model_chat_GLM5.2', 'skill_1',
    'Buddy_App', 'Buddy_App_QQ', 'black_cat', 'Hp_Appearance', 'Expert_lighthouse',
    'workstation_expert',
})
TASK_SCOPE_VIEWS = (
    ('桌面成长任务', '/v2/activity/growth/tasks', None, 'task_code'),
    ('小程序成长任务', '/v2/activity/growth/tasks', MP_HEADER, 'task_code'),
    ('等级里程碑', '/activity/growth/tasks', None, 'code'),
)
MANUAL_GROWTH_TASKS = frozenset({'first_buddy', 'Expert_Philanthropy',
                                 'wb_wechat_oa_subscribe_task', 'workstation_expert'})
GROWTH_VIEW_AUTOMATED = frozenset(code for _, codes, _ in GROWTH for code in codes) | {'school_season'}


def task_scope_pending(rows):
    counts = dict.fromkeys(('done', 'pending', 'unknown', 'locked', 'manual', 'unsupported'), 0)
    manual = set()
    for row in rows:
        code, state = row['task_code'], row.get('accept_status')
        if state in ('completed', 'claimed'):
            counts['done'] += 1
            continue
        if state not in ('not_accepted', 'accepted', 'in_progress'):
            counts['unknown'] += 1
            continue
        counts['pending'] += 1
        if row.get('locked') is True:
            counts['locked'] += 1
        elif code in MANUAL_GROWTH_TASKS:
            counts['manual'] += 1
            manual.add(code)
        elif code not in GROWTH_VIEW_AUTOMATED:
            counts['unsupported'] += 1
    business_result('已完成或已领奖%d项，待处理%d项，状态未识别%d项' %
                    (counts['done'], counts['pending'], counts['unknown']))
    business_result('待处理中未解锁%d项，需本人处理%d项，未适配%d项' %
                    (counts['locked'], counts['manual'], counts['unsupported']))
    if manual:
        business_result('需本人处理：' + '、'.join(task_cn(code) for code in sorted(manual)))


def task_scope(s, label, path, headers, code_field):
    rows = read_data(s, path, headers=headers).get('tasks')
    if not isinstance(rows, list) or any(
        not isinstance(row, dict) or not isinstance(row.get(code_field), str)
        or not row[code_field].strip() for row in rows
    ):
        raise SafeError('任务视图缺少有效列表或任务代码')
    business_result('%s：官方返回%d项' % (label, len(rows)))
    if label == '桌面成长任务':
        codes = {row[code_field] for row in rows}
        hits = len(codes & CORE_DAILY_CODES)
        total = len(CORE_DAILY_CODES)
        timeline('桌面视图每日核心任务命中%d/%d' % (hits, total))
        if hits * 4 <= total and len(rows) <= 8:
            timeline('⚠️ 桌面视图仅下发少量常见每日任务，可能存在轮换或迁移')
    if code_field == 'task_code':
        task_scope_pending(rows)
    return 'success'


def resource_cycle_balance(s, *, show_packages=False):
    credits = read_data(s, '/billing/meter/get-user-resource-summary', 'POST', {})
    pkgs = credits.get('Packages')
    if not isinstance(pkgs, list):
        raise SafeError('积分套餐字段缺失')
    total = 0
    for i, package in enumerate(pkgs, 1):
        if not isinstance(package, dict):
            raise SafeError('积分套餐记录结构无效')
        remain = credit_number(package.get('CycleRemainCapacity'))
        if remain is None:
            raise SafeError('积分余额字段缺失')
        total += remain
        if show_packages:
            timeline('套餐%d：剩余%s，总量%s，已用%s' % (i, safe_number(remain),
                     safe_number(credit_number(package.get('CycleTotalCapacity'))),
                     safe_number(credit_number(package.get('CycleUsedCapacity')))))
    if type(total) is float and not math.isfinite(total):
        raise SafeError('积分余额合计超出范围')
    return total, credits


def query_all(s):
    p = read_data(s, '/v2/activity/growth/profile')
    identity(p)
    total, credits = resource_cycle_balance(s, show_packages=True)
    business_result('剩余积分合计：' + safe_number(total))
    if type(credits.get('IsPaidUser')) is bool:
        business_values(付费账号=credits['IsPaidUser'])
    usage = read_data(s, '/billing/meter/get-user-resource', 'POST', {})
    u = usage.get('Response', {}).get('Data')
    if not isinstance(u, dict):
        raise SafeError('用量字段缺失')
    timeline('用量：资源种类%s，本月使用%s次' % (safe_number(u.get('TotalCount')), safe_number(u.get('TotalDosage'))))
    energy = read_data(s, '/v2/activity/growth/energy')
    streak = read_data(s, '/v2/activity/growth/streak')
    ck = read_checkin_status(s)
    timeline('成长：等级%s，能量%s，签到连签%s天，活跃连签%s天' %
             (safe_number(p.get('level')), safe_number(energy.get('balance')),
              safe_number(ck.get('streak_days')), safe_number(streak.get('streak', {}).get('days'))))
    show_checkin_panel(ck)
    if ck.get('active') is False:
        timeline('⚠️ 签到活动已关闭')
    elif _checkin_activity_warn(ck):
        timeline('⚠️ 签到活动即将或已经到期，请查看官方活动页')
    tasks = read_data(s, '/v2/activity/growth/tasks')
    if not isinstance(tasks.get('tasks'), list):
        raise SafeError('成长任务字段缺失')
    completed = 0
    for row in tasks['tasks']:
        if not isinstance(row,dict):
            raise SafeError('任务行结构变化')
        code = row.get('task_code','')
        if not isinstance(code,str) or not re.fullmatch(r'[A-Za-z0-9_.-]+',code):
            raise SafeError('任务代码字段缺失')
        state = row.get('accept_status')
        completed += state in ('completed', 'claimed')
        label = state if state in ('not_accepted','accepted','in_progress','completed','claimed') else '未知状态'
        timeline('任务%s：%s%s' % (task_cn(code), label, '；尚未解锁' if row.get('locked') else ''))
        if code == 'wb_wechat_oa_subscribe_task':
            timeline('公众号关注需本人扫码满24小时，脚本不代为确认')
    business_result('成长任务：官方下发%d项，已完成或已领奖%d项' % (len(tasks['tasks']), completed))
    return 'success'


def activity_summary(s):
    cells = read_data(s, '/v2/activity/growth/heatmap').get('cells')
    if not isinstance(cells, list):
        raise SafeError('成长热力图缺少日期记录')
    scores = {}
    for cell in cells:
        if not isinstance(cell, dict):
            raise SafeError('成长热力图日期记录格式无效')
        date = cell.get('date')
        score = cell.get('score')
        if (not isinstance(date, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date[:10])
                or type(score) not in (int, float) or (type(score) is float and not math.isfinite(score))
                or score < 0):
            raise SafeError('成长热力图日期或分数无效')
        try:
            day = (datetime.date.fromisoformat(date) if len(date) == 10
                   else datetime.datetime.fromisoformat(date.replace('Z', '+00:00')).date())
        except ValueError:
            raise SafeError('成长热力图日期无效') from None
        if day in scores and scores[day] != score:
            raise SafeError('成长热力图同一日期的分数冲突')
        scores[day] = score
    business_result('热力图已记录%d天，其中活跃%d天' % (len(scores), sum(score > 0 for score in scores.values())))
    return 'success'


def read_checkin_status(s, *, allow_closed=False):
    paths = ('/v2/billing/meter/checkin-activity-status', '/v2/billing/meter/checkin-status')
    for path in paths:
        try:
            data = read_data(s, path, 'POST', {})
            flag = daily_checked(data)
            if flag is None and not (allow_closed and data.get('active') is False):
                continue
            # Normalize only the supported legacy flag alias for existing callers.
            data = dict(data, today_checked_in=flag)
            ERRORS[:] = [entry for entry in ERRORS if entry[0][1] not in {BASE + p for p in paths}]
            return data
        except SafeError:
            continue
    raise SafeError('两个官方签到状态接口均未通过核验，停止领取')


def probe_activity(s, report):
    data = read_checkin_status(s, allow_closed=True)
    balance = credit_number(daily_activity_balance(data))
    active = data.get('active')
    if balance is None and active is not False:
        raise SafeError('官方加油站余额字段缺失')
    end_time = data.get('end_time')
    if isinstance(end_time, str):
        if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}(?:[ T][0-9]{2}:[0-9]{2}:[0-9]{2}(?:Z|[+-][0-9]{2}:[0-9]{2})?)?', end_time):
            end_time = None
    elif not (type(end_time) in (int, float) and 0 < end_time < 1e14):
        end_time = None
    report.update(checkin_balance=balance, active=active if type(active) is bool else None,
                  today_checked_in=data['today_checked_in'], end_time=end_time,
                  streak_days=credit_number(data.get('streak_days')))
    show_checkin_panel(data)
    if type(report['today_checked_in']) is bool:
        business_result('今日已签到' if report['today_checked_in'] else '今日未签到')
    if type(active) is bool:
        business_result('活动开放' if active else '活动已关闭')
    if balance is not None:
        business_result('加油站余额：%s' % safe_number(balance))
    business_values(连续签到天数=report['streak_days'])


def probe_resources(s, report):
    total, _ = resource_cycle_balance(s)
    report['resource_credits'] = round(total, 2)
    business_result('资源周期剩余额度：%s' % safe_number(report['resource_credits']))


def probe_streak(s, report):
    data = read_data(s, '/v2/activity/growth/streak')
    streak = data.get('streak')
    if not isinstance(streak, dict) or type(streak.get('days')) is not int or streak['days'] < 0:
        raise SafeError('官方连登天数字段缺失或无效')
    result = {'days': streak['days']}
    business_result('连续登录：%d 天' % streak['days'])
    tier = streak.get('next_tier')
    if (isinstance(tier, str) and tier in ('7d', '14d', '28d', 'starter', 'advanced', 'legendary')
            or type(tier) is int and tier in (7, 14, 28)):
        result['next_tier'] = tier
        business_result('下一兑换档位：%s' % tier)
    cards = data.get('makeup_cards')
    for key, value, label in (
        ('remaining', streak.get('next_tier_remaining'), '距下一档天数'),
        ('makeup_cards', cards.get('balance') if isinstance(cards, dict) else None, '补签卡余量'),
    ):
        if type(value) is int and value >= 0:
            result[key] = value
            business_result('%s：%d' % (label, value))
    statuses = data.get('redemption_status')
    if isinstance(statuses, dict):
        tiers = ('7d', '14d', '28d')
        states = tuple(statuses.get('tier_%s_status' % tier) for tier in tiers)
        counts = tuple(statuses.get('tier_%s_count' % tier, 0) for tier in tiers)
        if any(state == 'available' and (type(count) is not int or count < 0)
               for state, count in zip(states, counts)):
            raise SafeError('官方连登兑换次数无效')
        ready = [tier for tier, state, count in zip(tiers, states, counts)
                 if state == 'available' and count == 0]
        all_known = all(state in ('available', 'claimed', 'locked') for state in states)
        if ready or all_known:
            result['redeemable'] = ready
            label = '可兑换档位：' if all_known else '已确认可兑换档位：'
            business_result(label + ('、'.join(ready) if ready else '无'))
    report['streak'] = result


def checkin(s):
    before = read_checkin_status(s)
    if before.get('today_checked_in') is True:
        business_result('官方状态确认今日已签到')
        business_values(今日积分=before.get('today_credit'), 累计积分=before.get('total_credits'))
        return 'alreadyComplete'
    if before.get('active') is False:
        business_result('官方签到活动已关闭')
        return 'skipped'
    if before.get('active') is not True or before.get('today_checked_in') is not False:
        raise SafeError('签到状态字段缺失')
    receipt = s.post(BASE + '/v2/billing/meter/daily-checkin', json={}, checkin_receipt=True)
    claim_body = receipt.json()
    if receipt.status_code == 429 and checkin_claim_in_flight(receipt.status_code, claim_body):
        timeline('领取接口返回处理中，等待后回读今日状态')
        time.sleep(SIGNIN_CLAIM_IN_FLIGHT_WAIT)
        after = read_checkin_status(s)
        if after.get('today_checked_in') is True:
            show_checkin_panel(after)
            business_values(今日已签=True, 领取积分=None, 今日积分=after.get('today_credit'),
                            累计积分=after.get('total_credits'), 连签天数=after.get('streak_days'))
            return 'alreadyComplete'
        if after.get('today_checked_in') is False:
            business_result('服务端正在处理同一笔领取，回查时仍未签到，留到下一轮确认')
            return 'skipped'
        raise SafeError('回查签到状态缺失或无法识别，等待下一轮确认')
    already = claim_body is None or daily_already(claim_body) or checkin_receipt_already(receipt.status_code, claim_body)
    after = read_checkin_status(s)
    if after.get('today_checked_in') is not True:
        raise SafeError('签到未通过回读核验')
    show_checkin_panel(after)
    business_values(今日已签=True, 领取积分=_dig(claim_body, 'credit') if not already else None,
                    今日积分=after.get('today_credit'),
                    累计积分=after.get('total_credits'), 连签天数=after.get('streak_days'))
    timeline('签到连签%s天，累计积分%s' % (safe_number(after.get('streak_days')), safe_number(after.get('total_credits'))))
    return 'alreadyComplete' if already else 'success'

def accept_pending(s):
    """显式批量接单，以逐条回执及官方任务状态回读共同确认。"""
    path = '/v2/activity/growth/tasks'
    tasks = read_data(s, path).get('tasks')
    if not isinstance(tasks, list) or any(not isinstance(row, dict) for row in tasks):
        raise SafeError('待接任务列表结构无效')
    pending = []
    for row in tasks:
        if row.get('locked') or row.get('accept_status') != 'not_accepted':
            continue
        code = row.get('task_code')
        if not isinstance(code, str) or not re.fullmatch(r'[A-Za-z0-9_.-]+', code):
            raise SafeError('待接任务代码格式无效')
        if code == 'first_buddy':
            timeline('首只 Buddy 前置协议需本人处理，跳过批量接单')
            continue
        if code not in pending:
            pending.append(code)
    accepted = 0
    for start in range(0, len(pending), 20):
        batch = pending[start:start + 20]
        reply = read_data(s, path + '/accept', 'POST', {'task_codes': batch})
        results = reply.get('results')
        if not isinstance(results, list) or len(results) != len(batch):
            raise SafeError('接单回执数量或结构无效，停止后续写入')
        seen = set()
        for row in results:
            if not isinstance(row, dict):
                raise SafeError('接单回执条目无效')
            code = row.get('task_code')
            if not isinstance(code, str) or code not in batch or code in seen:
                raise SafeError('接单回执任务不匹配')
            if row.get('status') not in ('ok', 'success', 'accepted'):
                raise SafeError('服务端拒绝接单，前置条件需本人核对')
            seen.add(code)
        rows = read_data(s, path).get('tasks')
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise SafeError('接单后任务列表无效')
        for code in batch:
            matching = [row for row in rows if row.get('task_code') == code]
            if len(matching) != 1 or matching[0].get('accept_status') not in (
                    'accepted', 'in_progress', 'completed', 'claimed'):
                raise SafeError('接单未通过服务端状态回读')
            timeline('任务%s：已回读确认接单' % code)
            accepted += 1
        if start + 20 < len(pending):
            time.sleep(WRITE_GAP)
    business_result('批量接单确认%d项；未执行任务事件、对话或协议确认' % accepted)
    return 'success' if accepted else 'alreadyComplete'


def claim_ready(s):
    tasks = read_data(s, '/v2/activity/growth/tasks').get('tasks')
    if not isinstance(tasks, list):
        raise SafeError('任务字段缺失')
    n = 0
    for row in tasks:
        if row.get('accept_status') == 'completed':
            code = row.get('task_code', '')
            if not re.fullmatch(r'[A-Za-z0-9_.-]+', code):
                raise SafeError('任务代码格式变化')
            _, ok, already, receipt = _claim_task_receipt(s, code)
            if prog(s, code)[0] != 'claimed':
                raise SafeError('领奖未落账')
            n += 1
            if ok and not already:
                amounts = []
                for field, label in (('credit', '实发积分'), ('energy', '实发能量')):
                    raw = _dig(receipt, field)
                    value = credit_number(raw)
                    if value is not None and value >= 0 and panel_text(str(raw)) and panel_text(str(value)):
                        amounts.append(f'{label} {value}')
                if amounts:
                    business_result(f'第 {n} 项成长任务奖励：' + '，'.join(amounts))
    business_result('已回读确认领取%d项奖励' % n)
    return 'success' if n else 'alreadyComplete'

def expert_outside_window(row, now):
    """沿用上游活动时间语义，日期格式的结束值包含北京时间当天。"""
    for field, end in (('valid_start', False), ('valid_end', True)):
        raw = row.get(field)
        if raw is None or raw == '':
            continue
        try:
            value = str(raw).strip()
            if type(raw) in (int, float) or re.fullmatch(r'\d+(?:\.\d+)?', value):
                timestamp = float(raw)
                if not math.isfinite(timestamp):
                    raise ValueError
                if timestamp <= 0:
                    continue
                if timestamp > 1e11:
                    timestamp /= 1000
            else:
                date = datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))
                if date.tzinfo is None:
                    date = date.replace(tzinfo=now.tzinfo)
                if end and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
                    date += datetime.timedelta(days=1)
                timestamp = date.timestamp()
        except (ValueError, TypeError, OverflowError, OSError):
            raise SafeError('专家活动时间无法核验，停止接单和对话') from None
        if not end and now.timestamp() < timestamp:
            return '专家活动尚未开放'
        if end and now.timestamp() >= timestamp:
            return '专家活动已结束'
    return ''


def growth_run(s, uid, nick, codes, fn):
    rows = []
    mp = codes[0].startswith('Sequential_')
    if codes == ['Sequential_Tasks_7'] and _growth_task_row(s,codes[0]) is not None:
        mp = False
    for code in codes:
        row = _mp_task_row(s, code) if mp else next((x for x in read_data(s, '/v2/activity/growth/tasks')['tasks'] if x.get('task_code') == code), None)
        if row is None or row.get('locked'):
            continue
        if code in DESKTOP_ONLY_TASK_CODES and row.get('accept_status') not in ('completed', 'claimed'):
            reason = expert_outside_window(row, beijing_now())
            if reason:
                business_result(reason)
                continue
        rows.append(code)
        if not mp and row.get('accept_status') == 'not_accepted':
            result = read_data(s, '/v2/activity/growth/tasks/accept', 'POST', {'task_codes':[code]})
            if not any(x.get('task_code') == code and x.get('status') == 'accepted' for x in result.get('results', [])):
                raise SafeError('任务接受失败；前置协议需本人完成')
    if not rows:
        return 'skipped'
    fn(s, uid, nick, recipe_log)
    for code in rows:
        state = (_mp_prog if mp else prog)(s, code)[0]
        timeline('成长任务%s：%s' % (code, state if state in ('completed','claimed') else '尚未达标'))
        if state not in ('completed','claimed'):
            raise SafeError('成长任务未通过服务端终态核验')
    return 'success'

def token_cache_entry(previous, at, new_rt, old_rt):
    source = hashlib.sha256(old_rt.encode()).hexdigest()
    if isinstance(previous,dict) and previous.get('refresh_token') == old_rt:
        original = previous.get('source_hash')
        if isinstance(original,str) and re.fullmatch(r'[0-9a-f]{64}',original):
            source = original
    return {'access_token':at,'refresh_token':new_rt,'updated':time.time(),'source_hash':source}


def rotate(idx, at, rt, path, cache):
    if not rt or not path:
        raise SafeError('续期需 RT 和 WORKBUDDY_TOKEN_STORE；未执行轮换')
    # Preflight an owner-only destination BEFORE rotating a credential.
    target = pathlib.Path(path).expanduser()
    if target.is_symlink() or (target.exists() and (not target.is_file() or target.stat().st_mode & 0o077)):
        raise SafeError('令牌保存文件必须为本人专用的普通文件，权限0600')
    if not target.parent.is_dir():
        raise SafeError('令牌保存目录不存在')
    fd, temp = tempfile.mkstemp(prefix='.wb-', dir=str(target.parent))
    try:
        os.fchmod(fd, 0o600)
        new_at, new_rt = refresh_one(rt)
        if not new_at:
            raise SafeError('续期失败')
        SECRETS.extend([new_at, new_rt])
        cache[str(idx)] = token_cache_entry(cache.get(str(idx)),new_at,new_rt,rt)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            fd = None
            json.dump(cache, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, target)
        timeline('令牌续期已验证并保存至私有文件')
        return new_at, new_rt
    finally:
        if fd is not None:
            os.close(fd)
        if os.path.exists(temp):
            os.unlink(temp)

def notify_summary(title, body, dry, default_listed, selectors, *, private_env=()):
    switch = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    if switch in ('0', 'false', 'no', 'off'):
        return '已关闭'
    if switch not in ('auto', '1', 'true', 'yes', 'on'):
        return '通知开关无效，已跳过'
    selection = os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    if selection is None:
        selected = default_listed
    else:
        names = ('132c582ed57df40f', '409769d33539842a', '27115853c207b226', 'workbuddy_daily.py', 'candidate.py',
                 'scripts/workbuddy_daily.py', 'checkin/workbuddy_daily.py',
                 'scripts/checkin/workbuddy_daily.py', pathlib.Path(__file__).name, *selectors)
        patterns = [pattern for pattern in re.split(r'[,;\s]+', selection) if pattern]
        selected = any(fnmatch.fnmatchcase(name, pattern) for name in names for pattern in patterns)
    if not selected:
        return '未被通知清单选中'
    if dry:
        return '断网预演已模拟'

    # 环境内注入的青龙 API 优先，调用失败后不改用其他渠道重复发送。
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        api = globals().get('QLAPI', getattr(builtins, 'QLAPI', None))
        if api is None:
            try:
                import QLAPI as api
            except ImportError:
                api = None
        send = api.get('systemNotify') if isinstance(api, dict) else getattr(api, 'systemNotify', None)
        if callable(send):
            payload = {'title': title, 'content': body}
            try:
                signature = inspect.signature(send)
            except (TypeError, ValueError):
                signature = None
            if signature is None:
                result = send(payload)
            else:
                try:
                    signature.bind(payload)
                except TypeError:
                    result = send(title, body)
                else:
                    result = send(payload)
            if inspect.isawaitable(result):
                async def wait_for_delivery():
                    return await asyncio.wait_for(result, timeout=15)
                result = asyncio.run(wait_for_delivery())
            if result is False:
                return '通知失败（保留业务退出码）'
            return '已发送'

    import subprocess
    runner = r'''
import importlib.util, json, os, pathlib, subprocess, sys
title, body = json.load(sys.stdin)
try:
    import notify
except ImportError:
    notify = None
send = getattr(notify, 'send', None)
if callable(send):
    send(title, body)
    sys.exit(0)
directories = (os.getenv('QINGLONG_NOTIFY_DIR', ''), '/ql/data/scripts', '/ql/scripts')
for directory in filter(None, directories):
    path = pathlib.Path(directory) / 'notify.py'
    if path.is_file():
        spec = importlib.util.spec_from_file_location('ql_notify', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if callable(getattr(module, 'send', None)):
            module.send(title, body)
            sys.exit(0)
for directory in filter(None, directories):
    path = pathlib.Path(directory) / 'sendNotify.js'
    if path.is_file():
        script = "const p=JSON.parse(require('fs').readFileSync(0,'utf8'));Promise.resolve(require(process.argv[1]).sendNotify(...p)).catch(()=>process.exit(1));"
        sys.exit(subprocess.run(['node','-e',script,str(path.resolve())], input=json.dumps([title, body]), text=True, timeout=15).returncode)
sys.exit(2)
'''
    child_env = {key: value for key, value in os.environ.items() if key not in private_env} if private_env else None
    result = subprocess.run([sys.executable, '-c', runner], input=json.dumps([title, body]), text=True, env=child_env,
                            timeout=20, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    if result.returncode == 0:
        return '已发送'
    return '通知模块不可用' if result.returncode == 2 else '通知失败（保留业务退出码）'


NOTIFY_SIGNIN = ('51413af773dd1c9a', 'get_token/signin.py', 'signin.py')
NOTIFY_LOCAL = ('022a9a680ac352c1', 'local_daily.py', 'scripts/local_daily.py')
NOTIFY_DAILY = ('8c708da8ec0eff30', 'cdf18dad86c644b6', '437220302cb75855',
                'a704149a605c799a', 'legacy/wb_daily_checkin.py',
                'scripts/workbuddy_checkin.py', 'workbuddy_checkin.py',
                'scripts/wb_daily_checkin.py', 'wb_daily_checkin.py')


# Replacements for upstream recipes that swallowed errors or guessed state.
def t_buddy_info(s, uid, nick, log):
    d = read_data(s, '/v2/activity/growth/buddy/info')
    buddy = d.get('buddy',d)
    if not isinstance(buddy,dict):
        raise SafeError('Buddy 字段缺失')
    for field, label in (('name', '名称'), ('rarity', '稀有度'), ('personality', '性格')):
        value = re.sub(r'[\x00-\x1f\x7f-\x9f]', ' ', panel_text(buddy.get(field))).strip()
        if value:
            timeline('Buddy%s：%s' % (label, value))
    timeline('Buddy 信息查询已验证')
    return 'success'

def t_badges(s, uid, nick, log):
    d = read_data(s, '/v2/activity/growth/badges')
    items = d.get('badges', d.get('list'))
    if not isinstance(items,list):
        raise SafeError('徽章字段缺失')
    business_result('已获得徽章%d个' % sum(1 for b in items if isinstance(b,dict) and b.get('earned')))
    return 'success'

TRAVEL_LOCATION = None
TRAVEL_REDEPART = False

def travel_details(status, config=None):
    state = status.get('state')
    labels = {'idle':'空闲','traveling':'旅行中','arrived':'已到达待领奖'}
    if state not in labels:
        raise SafeError('旅行状态未知，未发送写请求')
    business_result('旅行状态：' + labels[state])
    loc = status.get('location')
    name = panel_text(loc.get('name') if isinstance(loc, dict) else loc)
    if name:
        timeline('目的地：' + name)
    arrive, now = status.get('arrive_at'), status.get('server_now')
    if state == 'traveling' and type(arrive) in (int, float):
        if arrive > 0:
            try:
                arrival_time = datetime.datetime.fromtimestamp(
                    arrive, datetime.timezone(datetime.timedelta(hours=8)))
            except (ValueError, OverflowError, OSError):
                pass
            else:
                business_result(f'预计归来（北京时间）：{arrival_time:%Y-%m-%d %H:%M:%S}')
        if type(now) in (int, float):
            try:
                remaining = arrive - now
                if math.isfinite(arrive) and math.isfinite(now) and math.isfinite(remaining):
                    timeline('距离到达：%d秒' % max(0, remaining))
            except OverflowError:
                pass
    if isinstance(config,dict) and isinstance(config.get('locations'),list):
        for row in config['locations']:
            if isinstance(row,dict):
                timeline('可选目的地：%s；%s' % (safe_number(row.get('id')),panel_text(row.get('name','未命名地点'))))
    if isinstance(status.get('daily_limit_reached'),bool):
        timeline('今日旅行上限：' + ('已达上限' if status['daily_limit_reached'] else '尚未达到'))

def travel_readonly(s):
    status = read_data(s, '/v2/activity/growth/buddy/travel/status')
    config = read_data(s, '/v2/activity/growth/buddy/travel/config')
    travel_details(status,config)
    return 'success'

def t_travel(s, uid, nick, log, *, allow_depart=True):
    visible = read_data(s, '/v2/activity/growth/buddy/visible')
    if visible.get('buddy_visible') is False or visible.get('has_buddy') is False:
        timeline('⏭️ 无可旅行 Buddy')
        return 'skipped'
    status = read_data(s, '/v2/activity/growth/buddy/travel/status')
    travel_details(status)
    state = status.get('state')
    if state == 'traveling':
        timeline('☑️ 正在旅行')
        return 'alreadyComplete'
    claimed = False
    if state == 'arrived':
        record = status.get('record_id')
        if not isinstance(record,(str,int)) or isinstance(record,bool) or record in ('',0):
            raise SafeError('已到达但缺少旅行记录，未发送领奖请求')
        reward = read_data(s, '/v2/activity/growth/buddy/travel/claim', 'POST', {'record_id':record})
        credit = _dig(reward,'reward_credit')
        if not isinstance(credit,(int,float)) or isinstance(credit,bool) or not math.isfinite(credit) or credit < 0:
            raise SafeError('旅行领奖缺少有效积分回执，不能确认到账')
        business_result('旅行奖励已确认，积分%s' % safe_number(credit))
        if not TRAVEL_REDEPART or not allow_depart:
            return 'success'
        claimed = True
        status = read_data(s, '/v2/activity/growth/buddy/travel/status')
        travel_details(status)
        state = status.get('state')
        if state == 'traveling':
            return 'success'
        if state != 'idle':
            raise SafeError('领奖后未确认空闲，停止派遣且不重复领奖')
    if not allow_depart:
        business_result('本轮仅领取已到达奖励，空闲时跳过派遣')
        return 'skipped'
    if status.get('daily_limit_reached') is True:
        timeline('☑️ 今日旅行次数已用尽')
        return 'success' if claimed else 'alreadyComplete'
    if state != 'idle':
        raise SafeError('旅行状态未知，未派遣')
    if status.get('daily_limit_reached') is not False:
        raise SafeError('每日旅行上限状态未知，未派遣')
    cfg = read_data(s, '/v2/activity/growth/buddy/travel/config')
    locations = cfg.get('locations')
    if not isinstance(locations,list) or not locations or not isinstance(locations[0],dict) or not locations[0].get('id'):
        raise SafeError('旅行目的地缺失')
    chosen = locations[0]['id']
    if TRAVEL_LOCATION is not None:
        matches = [row for row in locations if isinstance(row,dict) and str(row.get('id')) == str(TRAVEL_LOCATION)]
        if not matches:
            raise SafeError('指定目的地不在官方可选列表，未派遣')
        chosen = matches[0]['id']
    read_data(s, '/v2/activity/growth/buddy/travel/depart','POST',{'location_id':chosen})
    departed = read_data(s, '/v2/activity/growth/buddy/travel/status')
    if departed.get('state') != 'traveling':
        raise SafeError('旅行出发未落账')
    timeline('✅ 已回读确认出发')
    travel_details(departed)
    return 'success'


def lottery_limit():
    raw_limit = os.getenv('WORKBUDDY_LOTTERY_MAX_PER_RUN', '').strip()
    if not raw_limit:
        return 100
    if not re.fullmatch(r'[0-9]{1,3}', raw_limit) or not 1 <= int(raw_limit) <= 100:
        raise SafeError('WORKBUDDY_LOTTERY_MAX_PER_RUN 须为1至100的整数')
    return int(raw_limit)


def t_lottery(s, uid, nick, log):
    limit = lottery_limit()
    d = read_data(s, '/v2/activity/growth/lottery/chances')
    n = d.get('balance',d.get('chances',d.get('remaining')))
    if not n:
        d = read_data(s, '/v2/activity/growth/lottery/summary')
        n = d.get('chances',d.get('balance'))
    if not isinstance(n,int) or isinstance(n,bool) or not 0 <= n <= 100:
        raise SafeError('抽奖次数缺失或超出安全范围')
    business_result('抽奖前可用次数%d，本轮上限%d' % (n, limit))
    for draw in range(1, min(n, limit) + 1):
        result = read_data(s, '/v2/activity/growth/lottery/draw', 'POST',
                           {'client_token': 'draw-' + str(uuid.uuid4())})
        prize = _dig(result, 'prize_name') or result.get('name') or _dig(result, 'prize')
        label = re.sub(r'[\x00-\x1f\x7f-\x9f]', ' ', panel_text(prize)).strip()
        if not (result.get('prize_name') or result.get('name') or label):
            raise SafeError('抽奖结果字段缺失')
        message = '第%d次抽奖：%s' % (draw, label or '官方奖品回执已验证')
        if (_dig(result, 'need_address') is True or _dig(result, 'require_address') is True):
            message += '；实物奖励请到官方成长中心填写收件信息'
        else:
            message += '；实物奖励请在官方页面确认'
        business_result(message)
        time.sleep(WRITE_GAP)
    if n > limit:
        business_result('按单轮上限执行，部分抽奖次数留待下轮')
    return 'success' if n else 'alreadyComplete'

def t_blindbox(s, uid, nick, log):
    d = read_data(s, '/v2/activity/growth/buddy/quota')
    n = d.get('affordable')
    if not isinstance(n,int) or isinstance(n,bool) or n < 0:
        raise SafeError('盲盒可用额度字段缺失')
    for _ in range(min(n,5)):
        result = read_data(s, '/v2/activity/growth/buddy/open', 'POST',
                           {'count': 1, 'client_token': 'u-' + str(uuid.uuid4())})
        results = result.get('results')
        buddies = result.get('buddies')
        candidates = [result.get('buddy'), result.get('name')]
        if isinstance(buddies, list):
            candidates.extend(buddies)
        names = [item.get('name') if isinstance(item, dict) else item for item in candidates]
        names = [name for name in names if isinstance(name, str) and name.strip()]
        if not ((isinstance(results, list) and results) or (names and result.get('success', True) is True)):
            raise SafeError('盲盒开启结果缺失')
        name = panel_text(names[0]) if names else ''
        business_result('盲盒开启成功（消耗能量）' + ('，获得 ' + name if name else ''))
        time.sleep(WRITE_GAP)
    return 'success' if n else 'skipped'

def t_redeem(s, uid, nick, log, streak_days=None):
    d = read_data(s, '/v2/activity/growth/streak')
    rs = d.get('redemption_status') or {}
    statuses = {t:rs.get('tier_'+t+'_status') for t in ('7d','14d','28d')}
    if not any(statuses.values()):
        fallback = read_data(s, '/v2/activity/growth/redeem/summary')
        statuses = {t:fallback.get(k+'_status') for t,k in [('7d','starter'),('14d','advanced'),('28d','legendary')]}
    n = 0
    for tier,state in statuses.items():
        if state in ('locked','claimed'):
            continue
        if state != 'available':
            raise SafeError('连签兑换状态缺失，未尝试兑换')
        receipt = read_data(s, '/v2/activity/growth/redeem', 'POST',
                            {'tier': tier, 'client_token': 'redeem-' + tier + '-' + str(uuid.uuid4())})
        business_result('连签%s档奖励领取已验证' % tier)
        amounts = {label: _dig(receipt, key) for key, label in (
            ('credit_granted', '实发积分'), ('energy_granted', '实发能量'),
            ('cards_granted', '实发补签卡'), ('chances_granted', '实发抽奖次数'))}
        reported = ['%s%s' % (label, value) for label, value in amounts.items()
                    if type(value) is int or (type(value) is float and math.isfinite(value))]
        if reported:
            business_result('实发奖励：' + '，'.join(reported))
        n+=1
    return 'success' if n else 'alreadyComplete'

def _makeup_candidates(streak_body, heatmap_body):
    """从服务端日历选出可补日期；已补过的 makeup_dates 不再提交。"""
    def parse_date(value):
        if isinstance(value, dict):
            value = value.get('date')
        if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value[:10]):
            raise SafeError('补签日期格式无效')
        return datetime.date.fromisoformat(value[:10])

    today = parse_date(_dig(heatmap_body, 'today') or beijing_today().isoformat())
    launch_value = _dig(streak_body, 'launch_date')
    launch = parse_date(launch_value) if launch_value else datetime.date(2026, 6, 17)
    start = max(today.replace(day=1), launch, datetime.date(2026, 6, 17))
    streak = _dig(streak_body, 'streak')
    if not isinstance(streak, dict):
        raise SafeError('连登状态缺少 streak')
    made_up_raw = streak.get('makeup_dates', [])
    if not isinstance(made_up_raw, list):
        raise SafeError('makeup_dates 格式无效')
    made_up = {parse_date(value) for value in made_up_raw}
    cells = _dig(heatmap_body, 'cells')
    if not isinstance(cells, list):
        raise SafeError('活跃日历缺少 cells')
    scores = {}
    for cell in cells:
        if not isinstance(cell, dict):
            raise SafeError('活跃日历记录格式无效')
        day = parse_date(cell.get('date'))
        score = cell.get('score')
        if type(score) not in (int, float) or not math.isfinite(score) or score < 0:
            raise SafeError('活跃日历分数无效')
        if day in scores and scores[day] != score:
            raise SafeError('活跃日历同一日期记录冲突')
        scores[day] = score
    return sorted(
        (day.isoformat() for day, score in scores.items()
         if start <= day < today and score == 0 and day not in made_up),
        reverse=True)


def t_makeup(s, uid, nick, log):
    """补签卡：按服务端日历选断点，每轮默认只补最近一张。"""
    streak = read_data(s, '/v2/activity/growth/streak')
    hm = read_data(s, '/v2/activity/growth/heatmap')
    cards = streak.get('makeup_cards')
    if isinstance(cards, dict):
        bal = _as_int(cards.get('balance'))
    elif isinstance(cards, (int, float, str)):
        bal = _as_int(cards)
    else:
        bal = _as_int(streak.get('makeup_card_count'))
    candidates = _makeup_candidates(streak, hm)
    if not candidates:
        timeline('无漏签，无需补签')
        return 'alreadyComplete'
    if bal <= 0:
        timeline('发现%d个可补日期，但无补签卡' % len(candidates))
        return 'skipped'
    max_per_run = min(10, max(1, _as_int(os.environ.get('WORKBUDDY_MAKEUP_MAX_PER_RUN', '1'), 1)))
    use_count = min(bal, max_per_run, len(candidates))
    repaired = 0
    for target_date in candidates[:use_count]:
        r = api_retry(s, 'POST', BASE + '/v2/activity/growth/makeup-cards/use',
                      {'target_date': target_date})
        payload = r.json() if r is not None else {}
        if not isinstance(payload, dict):
            raise SafeError('补登接口响应格式无效')
        code = payload.get('code')
        ok = 200 <= r.status_code < 300 and code in (0, 200, '0', '200', None)
        if not ok:
            msg = str(payload.get('msg') or payload.get('message') or '')
            if (r.status_code == 400
                    and msg.strip().lower() == 'date is not broken, no makeup needed'):
                timeline('%s 已活跃或已补登，无需再次补登' % target_date)
                break
            raise SafeError('补登 %s 失败：%s' % (target_date, msg or ('HTTP %d' % r.status_code)))
        timeline('补签%s成功（消耗一张补签卡）' % target_date)
        repaired += 1
        time.sleep(WRITE_GAP)
    return 'success' if repaired else 'skipped'


def _benefit_post(s, path, body=None):
    """礼包/补偿走 codebuddy 计费域（上游 v3.36 口径），禁止跟随代理重定向。"""
    r = s.post(CBDOMAIN + path, json=body or {}, timeout=20, verify=True,
               headers={'Origin': CBDOMAIN, 'Referer': CBDOMAIN + '/'})
    try:
        payload = r.json() or {}
    except Exception:
        raise SafeError('福利接口响应不是有效 JSON') from None
    if not isinstance(payload, dict):
        raise SafeError('福利接口结构变化')
    code = payload.get('code')
    if not (200 <= r.status_code < 300) or not _api_code_ok(code):
        message = str(payload.get('msg') or payload.get('message') or '')
        if any(marker in message for marker in ('企业', 'enterprise', '不支持')):
            raise SafeError('企业版账号不支持该福利')
        raise SafeError('福利接口未通过业务校验')
    data = payload.get('data')
    return data if isinstance(data, dict) else {}


def _benefit_claim_once(s, status_path, claim_path, label):
    current = _benefit_post(s, status_path)
    if current.get('active') is False:
        timeline('%s：活动未开放' % label)
        return 'skipped'
    if current.get('claimed') is True:
        timeline('☑️ %s：此前已领取' % label)
        return 'alreadyComplete'
    if current.get('active') is not True or current.get('claimed') is not False:
        raise SafeError('%s状态字段缺失，未提交领取' % label)
    credit_num = _as_int(current.get('credit_num'))
    if credit_num <= 0:
        timeline('%s：无可领积分' % label)
        return 'skipped'
    result = _benefit_post(s, claim_path)
    actual = result.get('credit')
    if isinstance(actual, (int, float)) and not isinstance(actual, bool) and actual > 0:
        timeline('✅ %s：已确认到账积分%s' % (label, safe_number(actual)))
        return 'success'
    if result.get('already_claimed'):
        timeline('☑️ %s：回执确认已领取' % label)
        return 'alreadyComplete'
    raise SafeError('%s领取回执缺少有效积分，不能确认到账' % label)


def t_gift_compensation(s, uid, nick, log):
    """礼包 + 活动补偿：先查状态再领取，按回执 credit / already_claimed 确认。"""
    gift = _benefit_claim_once(
        s, '/billing/meter/check-gift-claimed', '/billing/meter/claim-gift', '新手礼包')
    compensation = _benefit_claim_once(
        s, '/billing/meter/compensation-status', '/billing/meter/claim-compensation', '活动补偿')
    results = {gift, compensation}
    if 'failed' in results:
        raise SafeError('礼包或补偿领取失败')
    if results == {'skipped'} or results <= {'skipped', 'alreadyComplete'}:
        return 'alreadyComplete' if 'alreadyComplete' in results else 'skipped'
    if 'success' in results:
        return 'success'
    return 'alreadyComplete'



# 开学季隔离入口：HonorC05/workbuddy-auto-checkin wb_engine.py（MIT）。
# 与日常任务分开选择和调度，禁止自动扩大未知任务的副作用。
SCHOOL_DOMAIN = 'https://www.codebuddy.cn'
SCHOOL_BASE = SCHOOL_DOMAIN + '/portal/activity/school'
SCHOOL_ACTIVITY_ID = 'school_open_day_2026'
SCHOOL_UA = ('Mozilla/5.0 (Linux; Android 14; MicroMessenger/8.0.49 '
             'WeChat/0.8.0 MiniProgramEnv/android; wkbrowser xweb)')
SCHOOL_TASK_MODES = {
    'task_student_verify': 'manual', 'share_invite': 'share',
    'chat_3_times': 'mini_chat', 'desktop_chat_1_time': 'desktop_seq',
    'expert_use': 'expert',
}

def _school_mini_chat_event(uid, conv_id):
    """开学季小程序对话事件（带 activityId）。"""
    rid = str(uuid.uuid4())
    return [{"eventCode": "chat_request_send", "timestamp": int(time.time() * 1000),
             "reportDelay": 0, "source": "mini_program", "ideName": "wx_app_cloud",
             "ideType": "WorkBuddy_MP", "extName": "workbuddy-mp", "extVersion": "2.4.0",
             "mode": "chat", "activityId": SCHOOL_ACTIVITY_ID,
             "conversationId": conv_id, "requestId": conv_id, "messageId": "msg-" + rid,
             "requestModelId": "glm-5.2", "requestModelName": "GLM-5.2",
             "inputLength": 12, "mentionContexts": [], "mentionContextCount": 0,
             "isPlan": False, "codebaseEnable": False, "maxToken": 0, "maxSteps": 0,
             "temperature": 0, "agentName": "default", "agentType": "conversation",
             "userId": uid}]

def _school_desktop_seq_events(uid, nick, conv_id):
    """开学季桌面对话：6 连指纹事件 + activityId。"""
    evs = desktop_chat_sequence(uid, nick, conv_id, conv_id, conv_id)
    fp = desktop_fingerprint(uid, nick)
    out = []
    for e in evs:
        m = dict(e)
        m.update(fp)
        m["activityId"] = SCHOOL_ACTIVITY_ID
        out.append(m)
    return out

def _school_expert_events(uid, expert_id, expert_name, conv_id):
    """开学季专家召唤 + 实际使用事件。"""
    rid = str(uuid.uuid4())
    mid_msg = "msg-" + rid
    now = int(time.time() * 1000)
    return [
        {"eventCode": "expert_summoned", "id": expert_id, "name": expert_name,
         "type": "agent", "expertType": "agent", "source": "builtin",
         "version": "", "reportDelay": 0, "timestamp": now,
         "activityId": SCHOOL_ACTIVITY_ID, "userId": uid},
        {"eventCode": "expert_actual_use", "id": expert_id, "name": expert_name,
         "expertTitle": expert_name, "type": "agent", "expertType": "agent", "source": "builtin",
         "version": "", "cost": 0, "characterCount": 12, "reportDelay": 0,
         "requestId": rid, "messageId": mid_msg, "conversationId": conv_id,
         "requestModelId": "deepseek-v4-flash", "requestModelName": "DeepSeek V4 Flash",
         "timestamp": now, "activityId": SCHOOL_ACTIVITY_ID, "userId": uid}]

class SchoolClient:
    def __init__(self, session, seconds):
        self.session = session
        self.deadline = time.monotonic() + seconds

    def request(self, path, body=None, method='GET', desktop=False):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise SafeError('开学季账号请求预算已耗尽')
        domain = 'https://copilot.tencent.com' if desktop else SCHOOL_DOMAIN
        headers = {'User-Agent': SCHOOL_UA, 'Referer': SCHOOL_DOMAIN+'/',
                   'Accept': 'application/json'}
        if desktop:
            headers = {'X-Product': 'SaaS'}
        # 基础 HTTP 层保持 TLS 验证、禁止重定向、响应上限；写请求从不重试。
        response = RealSession.request(self.session, method, domain+path,
                                       json=body, headers=headers,
                                       timeout=min(25,remaining), allow_redirects=False)
        try:
            envelope = response.json()
        except Exception:
            raise SafeError('开学季响应不是有效 JSON') from None
        if not isinstance(envelope,dict):
            raise SafeError('开学季响应结构变化')
        if response.status_code != 200 or type(envelope.get('code')) is not int or envelope['code'] != 0:
            raise SafeError('开学季 HTTP 或业务码未通过核验')
        data = envelope.get('data')
        if isinstance(data,dict):
            identity(data)
        timeline('开学季 %s 请求：HTTP 200，业务码0已校验' % method)
        return data

    def tasks(self):
        data = self.request('/portal/activity/school/tasks')
        if not isinstance(data,dict) or type(data.get('in_period')) is not bool or not isinstance(data.get('tasks'),list):
            raise SafeError('开学季活动期或任务列表字段缺失')
        for row in data['tasks']:
            if not isinstance(row,dict) or not re.fullmatch(r'[A-Za-z0-9_.-]+', str(row.get('task_code',''))):
                raise SafeError('开学季任务结构变化')
        return data

    def row(self, code):
        data = self.tasks()
        if not data['in_period']:
            raise SafeError('开学季活动期在执行中关闭，停止变更')
        row = next((x for x in data['tasks'] if x['task_code']==code),None)
        if row is None:
            raise SafeError('开学季任务在回读中缺失')
        return row


def school_query(client):
    data = client.tasks()
    business_result('开学季活动：%s；下发任务%d项' % ('进行中' if data['in_period'] else '非进行期',len(data['tasks'])))
    for row in data['tasks']:
        code = row['task_code']
        state = row.get('status')
        timeline('开学季任务%s：%s%s' % (panel_text(code), state if state in ('pending','not_started','in_progress','completed','claimed') else '未知状态',
                 '；仅人工处理' if SCHOOL_TASK_MODES.get(code) in (None,'manual') else ''))
    return 'success'


def school_report(client, uid, nick, events, desktop=False):
    if not uid:
        raise SafeError('开学季事件需要有效公开 UID')
    common = {'userId':uid,'userNickname':nick,'ideName':'web-Agents',
              'ideType':'web-Agents','machineId':derive_id(uid,'machine'),
              'mode':'CLOUD','userAgent':SCHOOL_UA,'os':'Android','timezone':'Asia/Shanghai'}
    if desktop:
        common.update(ideName='WorkBuddy',ideType='WorkBuddy',mode='LOCAL',os='win32')
        common['userAgent'] = WORKBUDDY_UA_CN
    client.request('/v2/report', {'common':common,'events':events}, 'POST', desktop)


def school_action(client, action, uid, nick, draw_limit):
    data = client.tasks()
    if not data['in_period']:
        timeline('⏭️ 开学季非进行期，未执行任何变更')
        return 'skipped'
    if action == 'growth':
        if os.getenv('WORKBUDDY_ALLOW_REPORT','0') != '1':
            raise SafeError('校园日成长任务需显式 WORKBUDDY_ALLOW_REPORT=1')
        if not uid:
            raise SafeError('校园日成长任务需要有效公开 UID')
        row = _mp_task_row(client.session,'school_season')
        if row is None or row.get('locked'):
            return 'skipped'
        if row.get('accept_status') == 'claimed':
            return 'alreadyComplete'
        _mp_do_task(client.session,uid,nick,'school_season',recipe_log,
                    _mp_chat_evs(uid,nick,'mini-ss',activity_id=SCHOOL_ACTIVITY_ID),
                    '参与校园日活动',target=1,pace=True)
        if _mp_prog(client.session,'school_season')[0] != 'claimed':
            raise SafeError('校园日成长任务领奖未通过服务端回读')
        timeline('✅ 校园日成长任务：服务端已领奖；不表示真实小程序操作')
        return 'success'
    if action == 'lottery':
        count = 0
        for _ in range(draw_limit):
            config = client.request('/portal/activity/school/config')
            balance = (config.get('chance') or {}).get('balance') if isinstance(config,dict) else None
            if type(balance) is not int or balance < 0:
                raise SafeError('开学季抽奖余额字段缺失')
            if not balance:
                break
            receipt = client.request('/portal/activity/school/wheel/draw', {'draw_uuid':str(uuid.uuid4())},'POST')
            if not isinstance(receipt,dict) or not isinstance(receipt.get('prize_code'),str) or not receipt['prize_code']:
                raise SafeError('开学季抽奖回执缺少奖品，不自动重试')
            count += 1
            timeline('✅ 开学季抽奖%d：已收到官方奖品回执；实物奖请到官方活动页核对' % count)
            time.sleep(WRITE_GAP)
        business_result('本轮开学季已验证抽奖%d次' % count)
        return 'success' if count else 'alreadyComplete'
    if action == 'report' and os.getenv('WORKBUDDY_ALLOW_REPORT','0') != '1':
        raise SafeError('开学季事件需显式 WORKBUDDY_ALLOW_REPORT=1，不表示真实桌面业务')
    changed = 0
    for original in data['tasks']:
        code = original['task_code']
        kind = SCHOOL_TASK_MODES.get(code)
        if kind in (None,'manual'):
            continue
        row = client.row(code)
        state = row.get('status')
        if state == 'claimed':
            continue
        if action == 'claim':
            if state != 'completed':
                continue
            client.request('/portal/activity/school/tasks/%s/claim' % code, {}, 'POST')
            if client.row(code).get('status') != 'claimed':
                raise SafeError('开学季领奖未通过服务端回读')
            changed += 1
            timeline('✅ 开学季任务%s：奖励已回读确认' % code)
            continue
        if state == 'completed' or (action == 'share') != (kind == 'share'):
            continue
        client.request('/portal/activity/school/tasks/%s/viewed' % code, {}, 'POST')
        time.sleep(WRITE_GAP)
        conv = 'conv-'+str(uuid.uuid4())
        if kind == 'share':
            client.request('/portal/activity/school/tasks/share-complete', {'channel':'wechat'}, 'POST')
        elif kind == 'mini_chat':
            for _ in range(3):
                school_report(client,uid,nick,_school_mini_chat_event(uid,conv))
                time.sleep(WRITE_GAP)
        elif kind == 'desktop_seq':
            school_report(client,uid,nick,_school_desktop_seq_events(uid,nick,conv),True)
        elif kind == 'expert':
            market = client.request('/v2/operation-platform/market/expert/list',
                    {'page':1,'page_size':10,'categories':['16-BackToSchool'],'expert_type':'agent'},'POST')
            experts = market.get('experts') if isinstance(market,dict) else None
            if not isinstance(experts,list) or not experts or not isinstance(experts[0],dict) or not experts[0].get('id'):
                raise SafeError('开学季专家缺失；不伪造专家 ID')
            expert = experts[0]
            name = _extract_name(expert.get('displayName',expert.get('name','开学季专家')))
            school_report(client,uid,nick,_school_expert_events(uid,expert['id'],name,conv))
        for _ in range(5):
            time.sleep(2)
            if client.row(code).get('status') in ('completed','claimed'):
                break
        else:
            raise SafeError('开学季任务未通过服务端终态回读')
        timeline('✅ 开学季任务%s：服务端已完成；模拟上报不代表真实桌面业务' % code)
        changed += 1
    return 'success' if changed else 'alreadyComplete'


def main():
    global DRY, TASK_ONLY, TASK_SKIP, WRITE_GAP, MP_CHAT_GAP, ACTIVE_TAG, TRAVEL_LOCATION, TRAVEL_REDEPART
    DRY = os.getenv('WORKBUDDY_DRY_RUN','0').strip().lower() in ('1','true','yes','on')
    started = time.monotonic()
    stats = {'accounts':0, 'success':0, 'failed':0, 'steps':{'success':0,'alreadyComplete':0,'skipped':0,'failed':0}, 'dryRun':DRY}
    status = 'configuration-error'
    timeline('🌱 WorkBuddy 国内版日常维护 | 开始时间：' + datetime.datetime.now().isoformat(timespec='seconds'))
    timeline('模式：' + ('断网预演' if DRY else '实际执行'))
    try:
        parser = RedactedArgumentParser()
        parser.add_argument('--credit-report', action='store_true', help='独立只读积分日报')
        parser.add_argument('--json', action='store_true', help='配合 --credit-report 输出脱敏数值数组')
        parser.add_argument('--school', action='store_true', help='独立开学季入口，默认只读查询')
        parser.add_argument('--school-tasks', default='', help='独立开学季动作：query,share,report,growth,claim,lottery')
        parser.add_argument('action', nargs='?', choices=['travel'], help='独立旅行入口，默认只读')
        parser.add_argument('--travel-status', action='store_true', help='独立只读旅行详情')
        parser.add_argument('--travel-auto', action='store_true', help='允许旅行领奖后继续派遣')
        parser.add_argument('--location', type=int, help='旅行目的地，必须在服务端可选列表')
        parser.add_argument('--no-travel', action='store_true', help='跳过旅行')
        parser.add_argument('--no-depart', action='store_true', help='日常旅行仅领取已到达奖励，空闲时不派遣')
        parser.add_argument('--check-only', action='store_true', help='兼容只读查询')
        parser.add_argument('--no-notify', action='store_true', help='关闭青龙通知')
        parser.add_argument('--query', action='store_true')
        parser.add_argument('--activity-summary', action='store_true', help='配合 --query 只读统计热力图活跃天数')
        parser.add_argument('--status', '-s', action='store_true', help='独立只读签到状态面板')
        diagnostics = parser.add_mutually_exclusive_group()
        diagnostics.add_argument('--probe', action='store_true', help='只读查询加油站余额及资源周期额度')
        diagnostics.add_argument('--doctor', action='store_true', help='只读探测并查询连登兑换进度')
        diagnostics.add_argument('--streak-status', action='store_true', help='只读查询连登兑换进度')
        parser.add_argument('--task-scopes', action='store_true', help='独立只读诊断桌面、小程序和等级任务视图')
        parser.add_argument('--refresh', action='store_true')
        parser.add_argument('--no-desktop', action='store_true', help='兼容旧参数；桌面程序依赖已移除')
        parser.add_argument('--only', type=int)
        parser.add_argument('--gap', type=float, default=1.5)
        parser.add_argument('--mp-gap', type=float, default=float(os.getenv('WORKBUDDY_MP_GAP','45')))
        parser.add_argument('--tasks', default=os.getenv('WORKBUDDY_TASKS',os.getenv('WORKBUDDY_ONLY_TASKS','')))
        parser.add_argument('--skip-tasks', default=os.getenv('WORKBUDDY_SKIP_TASKS',''))
        args = parser.parse_args()
        if args.no_notify:
            os.environ['QINGLONG_NOTIFY'] = '0'
        travel_entry = bool(args.action == 'travel' or args.travel_status)
        travel_read = bool(args.travel_status or (args.action == 'travel' and not args.travel_auto) or (travel_entry and args.check_only))
        probe_mode = args.probe or args.doctor or args.streak_status
        if probe_mode and (travel_entry or args.school or args.status or args.credit_report
                           or args.query or args.check_only or args.refresh or args.task_scopes
                           or args.activity_summary or args.no_travel or args.travel_auto
                           or args.location is not None or args.no_depart):
            raise SafeError('余额探测和连登进度是独立只读入口，不能混用其他模式或旅行选项')
        if args.no_depart and (travel_entry or args.travel_auto or args.location is not None
                               or args.no_travel or args.query or args.check_only or args.school
                               or args.status or args.credit_report or args.refresh or args.task_scopes):
            raise SafeError('--no-depart 仅用于日常旅行，不能与派遣或独立查询选项混用')
        if travel_entry and (args.school or args.status or args.credit_report or args.refresh or args.query or args.tasks or args.skip_tasks or args.no_travel):
            raise SafeError('独立旅行入口不能混用其他任务或查询参数')
        if args.travel_status and args.travel_auto:
            raise SafeError('只读旅行入口不能允许派遣')
        if args.check_only and not travel_entry:
            args.query = True
        if args.activity_summary and (not args.query or args.refresh):
            raise SafeError('--activity-summary 需配合 --query 或 --check-only，不能续期')
        if args.task_scopes and (travel_entry or args.travel_auto or args.location is not None
                                 or args.no_travel or args.school or args.status or args.query
                                 or args.credit_report or args.refresh or args.tasks or args.skip_tasks):
            raise SafeError('--task-scopes 必须独立运行，不能混用其他查询、变更或筛选参数')
        if (args.query or args.status or args.school or args.credit_report or args.refresh or args.no_travel or travel_read) and (args.travel_auto or args.location is not None):
            raise SafeError('只读、跳过旅行或其他独立入口不能指定派遣选项')
        TRAVEL_LOCATION = args.location
        TRAVEL_REDEPART = args.travel_auto
        if travel_entry:
            args.tasks = 'travel'
        if args.no_travel:
            args.skip_tasks = (args.skip_tasks + ',travel').strip(',')
        if args.school_tasks and not args.school:
            raise SafeError('--school-tasks 只能配合 --school')
        if args.school and (args.query or args.status or args.credit_report or args.refresh or args.json or args.tasks or args.skip_tasks):
            raise SafeError('开学季必须独立运行，不能与日常任务、刷新或只读面板混用')
        school_tasks = _parse_task_filter(args.school_tasks) or {'query'}
        if school_tasks - {'query','share','report','growth','claim','lottery'}:
            raise SafeError('未知开学季动作')
        school_draws = int(os.getenv('WORKBUDDY_SCHOOL_MAX_DRAWS','1')) if args.school else 1
        school_budget = float(os.getenv('WORKBUDDY_BUDGET_SECONDS','900')) if args.school else 900
        if not 1 <= school_draws <= 20 or not math.isfinite(school_budget) or not 1 <= school_budget <= 3600:
            raise SafeError('开学季抽奖上限须1至20，请求预算须1至3600秒')
        if args.json and not (args.credit_report or args.status or probe_mode):
            raise SafeError('--json 仅能配合签到状态、积分日报或只读探测入口')
        if args.status and (args.credit_report or args.query or args.refresh or args.tasks or args.skip_tasks):
            raise SafeError('只读签到面板必须独立运行')
        status_retries = int(os.getenv('WB_RETRY', '2') or '2') if args.status else 0
        if not 0 <= status_retries <= 5:
            raise SafeError('WB_RETRY 必须为0至5的整数')
        if args.credit_report and (args.query or args.refresh or args.tasks or args.skip_tasks):
            raise SafeError('积分日报不能与刷新、成长查询或任务筛选同时使用')
        reports = []
        TASK_ONLY = set() if probe_mode else _parse_task_filter(args.tasks)
        TASK_SKIP = set() if probe_mode else _parse_task_filter(args.skip_tasks)
        if (TASK_ONLY | TASK_SKIP) - ALLOWED:
            raise SafeError('未知或已移除任务名；桌面换血/自动同意协议不可执行')
        WRITE_GAP = max(1.0, args.gap)
        MP_CHAT_GAP = max(0, args.mp_gap)
        if not all(__import__('math').isfinite(x) for x in (WRITE_GAP,MP_CHAT_GAP)):
            raise SafeError('间隔必须为有限数值')
        canonical = os.getenv('WORKBUDDY_REFRESH_TOKEN', '').strip()
        legacy = not canonical
        accounts = _parse_env_tokens(canonical) if canonical else legacy_accounts()
        if probe_mode:
            accounts = probe_accounts(accounts, legacy=legacy)
            stats['skippedAccounts'] = 0
        if not accounts:
            raise SafeError('缺少访问令牌；请逐行配置 WORKBUDDY_REFRESH_TOKEN 或 GAOREN_ACCESS_TOKEN'
                            if probe_mode else '缺少 WORKBUDDY_REFRESH_TOKEN；每行一个账号')
        selected = list(enumerate(accounts,1))
        if args.only is not None:
            if not 1 <= args.only <= len(accounts):
                raise SafeError('--only 超出账号范围')
            selected = [selected[args.only-1]]
        if probe_mode:
            for _, (_, access, refresh) in selected:
                SECRETS.extend([access, refresh])
        stats['accounts'] = len(selected)
        timeline('账号数：%d' % len(selected))
        chosen = (TASK_ONLY or DEFAULT_TASKS) - TASK_SKIP
        if not chosen and not (args.query or args.refresh or args.credit_report or args.status or args.task_scopes):
            raise SafeError('没有选中的任务')
        if not (args.query or args.refresh) and chosen & {code.lower() for code in DESKTOP_ONLY_TASK_CODES}:
            expert_chat_models()
        cache = {}
        store = os.getenv('WORKBUDDY_TOKEN_STORE','')
        if store and not (DRY or probe_mode) and pathlib.Path(store).exists():
            if pathlib.Path(store).is_symlink() or not pathlib.Path(store).is_file() or pathlib.Path(store).stat().st_mode & 0o077:
                raise SafeError('令牌缓存权限不安全；要求0600')
            cache = json.loads(pathlib.Path(store).read_text())
            if not isinstance(cache,dict):
                raise SafeError('令牌缓存结构错误')
        for idx, (note, at, rt) in selected:
            ACTIVE_TAG = '账号%d' % idx
            account_start = time.monotonic()
            counts = dict.fromkeys(stats['steps'],0)
            if not probe_mode:
                SECRETS.extend([at,rt])

            def stage(number, name, callback):
                mark = time.monotonic()
                ERRORS.clear()
                before = 0
                TASK_RESULTS.begin(idx, name)
                timeline('阶段%d：%s' % (number,name))
                try:
                    if DRY and number != 1:
                        if name == '抽奖':
                            lottery_limit()
                        if (args.credit_report or args.status) and number == 2:
                            callback()  # 保留只读入口的原预演 JSON。
                        result = 'skipped'
                    else:
                        result = callback() or 'success'
                    if len(ERRORS) != before:
                        raise SafeError('存在未确认请求；本阶段失败闭合')
                    if result not in counts:
                        raise SafeError('阶段结果无效')
                except Exception as e:
                    result = 'failed'
                    business_result('❌ ' + (str(e) if isinstance(e,SafeError) else '执行失败，详情已脱敏'))
                TASK_RESULTS.record(result)
                counts[result] += 1
                stats['steps'][result] += 1
                timeline('阶段%d结果：%s；耗时%.2f秒%s' % (number,result,time.monotonic()-mark,'（仅本地预演，无业务成功断言）' if DRY else ''))
                return result != 'failed'
            def authenticate():
                nonlocal at, rt
                if any(c in (at + rt + note) for c in ('@','&',',')):
                    raise SafeError('账号只能按换行分隔；凭据格式错误')
                if not at and not rt:
                    raise SafeError('凭据为空')
                if probe_mode and (not at or not at.isascii() or not at.isprintable()
                                   or any(ch.isspace() for ch in at)):
                    raise SafeError('只读探测需要有效的明文访问令牌')
                if args.task_scopes and not at:
                    raise SafeError('任务视图诊断需要国内版访问令牌 AT；请先单独续期')
                if DRY:
                    return 'success'
                if _token_sanity(rt,at):
                    raise SafeError('凭据格式或签发域不符，请重新获取国内版明文 AT/RT')
                cached = cache.get(str(idx),{})
                if rt and cached.get('source_hash') == hashlib.sha256(rt.encode()).hexdigest():
                    at = cached.get('access_token', at)
                    rt = cached.get('refresh_token', rt)
                    SECRETS.extend([at,rt])
                exp = _jwt_claims(at).get('exp',0)
                due = bool(rt and store and (time.time()-cached.get('updated',0)>10*86400 or (exp and exp-time.time()<7*86400)))
                require_at = (probe_mode or args.credit_report or args.status or args.school or args.task_scopes
                              or travel_read or args.activity_summary)
                if require_at and not at:
                    raise SafeError('只读查询需要有效 AT；请先单独 --refresh')
                if args.refresh or (not require_at and (not at or due)):
                    at, rt = rotate(idx, at, rt, store, cache)
                elif exp and exp <= time.time():
                    raise SafeError('AT 已过期；配置私有缓存和 RT 后续期')
                return 'success'
            if probe_mode:
                mode = 'probe' if args.probe else 'doctor' if args.doctor else 'streak_status'
                report = {'mode': mode, 'account': idx, 'ok': False, 'channel': 'https', 'dryRun': DRY}
                if stage(1, '检查账号参数', authenticate):
                    s = new_api(at)
                    if legacy and note:
                        s.headers['X-User-Id'] = note
                    number = 2
                    if args.probe or args.doctor:
                        stage(number, '只读加油站余额', lambda:probe_activity(s, report))
                        stage(number + 1, '只读资源周期额度', lambda:probe_resources(s, report))
                        number += 2
                    if args.doctor or args.streak_status:
                        stage(number, '只读连登兑换进度', lambda:probe_streak(s, report))
                report['ok'] = not DRY and not counts['failed']
                if args.json:
                    print(json.dumps(report, ensure_ascii=False, separators=(',', ':')))
            elif stage(1,'凭据检查与按需续期',authenticate) and not args.refresh:
                s = new_api(at)
                uid,nick = uid_of(at),nickname_of(at)
                if legacy and note:
                    s.headers['X-User-Id'] = note
                if travel_read:
                    stage(2,'只读旅行状态与目的地',lambda:travel_readonly(s))
                elif args.action == 'travel':
                    stage(2,'独立猫猫旅行',lambda:t_travel(s,uid,nick,recipe_log))
                elif args.school:
                    if legacy and note:
                        uid = note
                    client = SchoolClient(s,school_budget)
                    for number,action in enumerate(('query','share','report','growth','claim','lottery'),2):
                        if action in school_tasks:
                            stage(number,'独立开学季 '+action,lambda action=action:school_query(client) if action=='query' else school_action(client,action,uid,nick,school_draws))
                elif args.status:
                    stage(2,'只读签到状态面板',lambda:status_panel(s,idx,reports,status_retries))
                elif args.task_scopes:
                    for number, view in enumerate(TASK_SCOPE_VIEWS, 2):
                        stage(number, view[0], lambda view=view: task_scope(s, *view))
                elif args.credit_report:
                    stage(2,'只读积分日报',lambda:credit_report(billing_report_headers(at,uid),False,idx,reports))
                elif args.activity_summary:
                    if stage(2,'账号身份、积分、用量、成长及任务查询',lambda:query_all(s)):
                        stage(3,'只读成长热力图统计',lambda:activity_summary(s))
                elif stage(2,'账号身份、积分、用量、成长及任务查询',lambda:query_all(s)) and not args.query:
                    actions = [('checkin',lambda:checkin(s)), ('accept',lambda:accept_pending(s)), ('claim',lambda:claim_ready(s))]
                    actions.append(('travel', lambda:t_travel(s, uid, nick, recipe_log, allow_depart=not args.no_depart)))
                    for key, fn in [('buddy_info',t_buddy_info),('badges',t_badges),('lottery',t_lottery),('blindbox',t_blindbox),('gift',t_gift_compensation),('makeup',t_makeup),('daily_activity',t_daily_activity)]:
                        actions.append((key,lambda fn=fn:fn(s,uid,nick,recipe_log)))
                    actions.append(('redeem',lambda:t_redeem(s,uid,nick,recipe_log)))
                    n=2
                    for key, callback in actions:
                        if key in chosen:
                            n+=1
                            stage(n,task_cn(key),callback)
                    for alias,codes,fn in GROWTH:
                        if chosen & {alias.lower(),*(c.lower() for c in codes)} and not TASK_SKIP & {alias.lower(),*(c.lower() for c in codes)}:
                            n+=1
                            def run_growth(codes=codes,fn=fn):
                                if os.getenv('WORKBUDDY_ALLOW_REPORT','0') != '1':
                                    raise SafeError('成长任务会发送模拟事件，需显式 WORKBUDDY_ALLOW_REPORT=1')
                                if codes == ['black_cat'] and not within_night_window():
                                    return 'skipped'
                                return growth_run(s,uid,nick,codes,fn)
                            stage(n,task_cn(codes[0]),run_growth)
                    if 'claim' in chosen and any(chosen & {a.lower(),*(c.lower() for c in cs)} for a,cs,f in GROWTH):
                        n+=1
                        stage(n,'成长任务最终领奖',lambda:claim_ready(s))
            failed = counts['failed']>0
            if args.status and failed:
                reports.append({'account': '账号%d' % idx, 'uid': '', 'ok': False,
                                'lines': ['状态查询或凭据检查失败，详情见脱敏阶段日志']})
            if failed:
                stats['failed'] += 1
            elif probe_mode and DRY:
                stats['skippedAccounts'] += 1
            else:
                stats['success'] += 1
            timeline('账号统计：总任务%d，成功%d，已完成%d，跳过%d，失败%d，耗时%.2f秒' %
                     (sum(counts.values()),counts['success'],counts['alreadyComplete'],counts['skipped'],counts['failed'],time.monotonic()-account_start))
        if args.json and not probe_mode:
            payload = reports
            if args.status:
                payload = {'ok':stats['success'], 'fail':stats['failed'], 'total':stats['accounts'], 'accounts':reports}
            print(json.dumps(payload,ensure_ascii=False,separators=(',',':')))
        status = 'failure' if stats['failed']==stats['accounts'] else ('partial-failure' if stats['failed'] else ('dry-run' if DRY else 'success'))
    except (Exception,SystemExit) as e:
        timeline('❌ 配置错误：' + (str(e) if isinstance(e,SafeError) else '参数或缓存无效'))
    ACTIVE_TAG = '任务'
    code = 0 if status in ('success','dry-run') else 1
    body = '状态：%s；账号总数%d，成功%d，失败%d；子任务成功%d，已完成%d，跳过%d，失败%d' % (status,stats['accounts'],stats['success'],stats['failed'],stats['steps']['success'],stats['steps']['alreadyComplete'],stats['steps']['skipped'],stats['steps']['failed'])
    if 'skippedAccounts' in stats:
        body += '；预演账号%d' % stats['skippedAccounts']
    stats.update(status=status, exitCode=code)
    stats['notification'] = TASK_RESULTS.attach(stats, DRY, 'WorkBuddy 国内版日常维护', selectors=NOTIFY_SIGNIN + NOTIFY_LOCAL + NOTIFY_DAILY)
    stats['durationSeconds'] = round(time.monotonic()-started,2)
    timeline('----------------------------------------')
    if not stats['accounts']:
        timeline('账号数：0')
    timeline(body+'；总耗时%.2f秒' % stats['durationSeconds'])
    timeline('通知状态：'+stats['notification'])
    timeline('结束时间：'+datetime.datetime.now().isoformat(timespec='seconds')+'；最终状态：'+status)
    _ql_log_print('TASK_SUMMARY='+json.dumps(stats,ensure_ascii=False,separators=(',',':')))
    print(TASK_RESULTS.footer, flush=True)
    return code


# 国际版接口来源：L0NE-6/WorkBuddy-Daily/workbuddy_intl_daily.py，MIT。
# 续期头 X-Domain / Authorization 参考同源 workbuddy_intl_login.py。
INTL_BASE = 'https://www.workbuddy.ai'
INTL_MODELS = ('deepseek-v4.1-flash', 'hy3', 'hy4-preview', 'hy4-preview-f')

def intl_accounts(raw):
    accounts = []
    for line in raw.splitlines():
        line = line.strip().strip('"').strip("'")
        if not line or line.startswith('#'):
            continue
        first, sep, tail = line.partition('|')
        if not sep:
            note, at, uid, rt = '', first, '', ''
        else:
            note = first
            at, sep, tail = tail.partition('|')
            uid, _, rt = tail.partition('|') if sep else ('', '', '')
        accounts.append((note, at, uid, rt))
    return accounts

def intl_headers(at, uid):
    h = {'Accept':'application/json', 'Content-Type':'application/json',
         'Authorization':'Bearer '+at,
         'User-Agent':'WorkBuddy/5.5.2 WorkBuddy AI/5.5.2 CLI/2.137.1',
         'X-IDE-Type':'WorkBuddy', 'X-IDE-Name':'WorkBuddy AI',
         'X-IDE-Version':'5.5.2', 'X-Product':'WorkBuddy AI'}
    if uid:
        h['X-User-Id'] = uid
    return h

def intl_post(path, headers, body=None, stream=False):
    global REQUEST_COUNT
    if DRY:
        raise SafeError('断网预演禁止 HTTP')
    if path not in {'/billing/meter/checkin-activity-status', '/v2/billing/meter/daily-checkin',
                    '/v2/chat/completions', '/v2/plugin/auth/token/refresh'}:
        raise SafeError('非许可国际版接口')
    REQUEST_COUNT += 1
    try:
        r = RealSession().post(INTL_BASE+path, headers=headers, json=body or {},
                               timeout=25, stream=stream)
        timeline('POST 请求：HTTP %d' % r.status_code)
        if workbuddy_restricted(r.status_code):
            raise AccountRestricted('国际版服务需要验证或请求已限流')
        return r
    except AccountRestricted:
        raise
    except Exception:
        raise SafeError('国际版网络请求失败，详情已脱敏') from None

def intl_json(path, headers):
    r = intl_post(path, headers)
    try:
        d = r.json()
    except Exception:
        raise SafeError('国际版响应不是有效JSON') from None
    if workbuddy_restricted(r.status_code, d):
        raise AccountRestricted('国际版服务需要验证或请求已限流')
    if not isinstance(d, dict) or type(d.get('code')) is not int:
        raise SafeError('国际版响应结构或业务码类型变化')
    return r.status_code, d

def intl_status(headers):
    http, d = intl_json('/billing/meter/checkin-activity-status', headers)
    # 41000 的关闭含义由国际版原始业务码表支持；认证/未知失败不可冒充关闭。
    if http in (200,400,409) and d.get('code') == 41000:
        timeline('⏭️ 官方业务码41000：活动未开始或已结束')
        return False, False
    data = d.get('data')
    if http != 200 or d.get('code') != 0 or not isinstance(data, dict):
        raise SafeError('活动探测失败，不能确认活动关闭')
    identity(data)
    active = data.get('active')
    checked = data.get('today_checked_in', data.get('todayCheckedIn'))
    if not isinstance(active,bool) or (active and not isinstance(checked,bool)):
        raise SafeError('活动状态字段缺失或类型变化')
    business_result('活动状态：' + ('已关闭' if not active else ('今日已领取' if checked else '开放，今日未领取')))
    return active, checked

def intl_daily(headers):
    active, checked = intl_status(headers)
    if not active:
        return 'skipped'
    if checked:
        return 'alreadyComplete'
    http, d = intl_json('/v2/billing/meter/daily-checkin', headers)
    message = d.get('msg', d.get('message',''))
    duplicate = isinstance(message,str) and any(x in message.lower() for x in ('已签','已领','already'))
    if not (http == 200 and d.get('code') == 0) and not (http in (400,409) and duplicate):
        raise SafeError('每日奖励领取未通过业务校验')
    active, checked = intl_status(headers)
    if not checked:
        raise SafeError('领取后未回读到今日已领取状态')
    business_result('✅ 每日奖励领取与服务端回读均已验证')
    return 'alreadyComplete' if duplicate else 'success'

def intl_chat_headers(token, uid):
    """对话链路请求头 —— 对齐国际版客户端 5.8.4 的会话头族与链路头族（渠道校验 11-128 的判据）。

    会话 / 消息 id 每次请求现生成（官方不拿它们存历史，补的是「有」而不是「稳定」）；
    不再发 X-Session-ID —— 官方对话请求不带它，旧的恒定派生值本身是一处网关特征。
    """
    conversation_id = str(uuid.uuid4())
    request_id = uuid.uuid4().hex
    message_id = uuid.uuid4().hex
    trace_id = uuid.uuid4().hex
    span_id = uuid.uuid4().hex[:16]
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "User-Agent": "WorkBuddy/5.8.4 workbuddy-ai/5.8.4 CLI/2.161.0",
        "X-IDE-Type": "WorkBuddy",
        "X-IDE-Name": "WorkBuddy",
        "X-IDE-Version": "5.8.4",
        "X-Product": "SaaS",
        "X-Agent-Intent": "craft",
        "X-Agent-Purpose": "conversation",
        "X-Agent-Type": "main",
        "X-Private-Data": "true",
        "X-Conversation-ID": conversation_id,
        "X-Conversation-Request-ID": request_id,
        "X-Root-Request-ID": request_id,
        "X-Conversation-Message-ID": message_id,
        "X-Request-ID": message_id,
        "X-Trace-ID": trace_id,
        "traceparent": "00-%s-%s-01" % (trace_id, span_id),
        "b3": "%s-%s-1" % (trace_id, span_id),
        "X-B3-TraceId": trace_id,
        "X-B3-SpanId": span_id,
        "X-B3-Sampled": "1",
        "Accept-Language": "en-US",
        "X-Requested-With": "XMLHttpRequest",
        "X-CodeBuddy-Request": "1",
        "Origin": INTL_BASE,
        "Referer": INTL_BASE + "/",
        "X-Domain": "www.workbuddy.ai",
        "Authorization": "Bearer %s" % token,
    }
    if uid:
        headers["X-User-Id"] = uid
    return headers

def intl_keepalive(headers):
    models = [v.strip() for v in os.getenv('WORKBUDDY_INTL_MODELS','').split(',') if v.strip()] or list(INTL_MODELS)
    for index, model in enumerate(models,1):
        timeline('免费模型链尝试 %d/%d（可能消耗积分）' % (index,len(models)))
        bearer = headers.get('Authorization','')
        h = intl_chat_headers(bearer[7:] if bearer.startswith('Bearer ') else bearer, headers.get('X-User-Id',''))
        body = {'model':model,'stream':True,'max_tokens':16,'messages':[
            {'role':'system','content':'You are a helpful assistant.'},{'role':'user','content':'hi'}]}
        try:
            with intl_post('/v2/chat/completions',h,body,stream=True) as r:
                if r.status_code != 200:
                    raise SafeError('模型HTTP失败')
                content = False
                finished = False
                for line in r.iter_lines(decode_unicode=True):
                    if not line.startswith('data:'):
                        continue
                    value = line[5:].strip()
                    if value == '[DONE]':
                        finished = True
                        break
                    event = json.loads(value)
                    if workbuddy_restricted(r.status_code, event):
                        raise AccountRestricted('国际版模型服务需要验证或请求已限流')
                    if not isinstance(event,dict) or event.get('error') or type(event.get('code',0)) is not int or event.get('code',0) not in (0,200):
                        raise SafeError('模型返回业务错误')
                    for choice in event.get('choices',[]):
                        delta = choice.get('delta') or {}
                        if isinstance(delta.get('content'),str) and delta['content'].strip():
                            content = True
                        if choice.get('finish_reason') in ('stop','length'):
                            finished = True
                if not content or not finished:
                    raise SafeError('模型流未包含有效回答与完成标志')
            timeline('✅ 模型调用已验证；保活不等于签到成功')
            return 'success'
        except AccountRestricted:
            raise
        except Exception:
            timeline('⚠️ 当前模型未通过流式业务核验，继续下一模型（响应不输出）')
    raise SafeError('全部模型调用失败或未确认完成')

def intl_rotate(idx, at, rt, path, cache):
    if not rt or not path:
        raise SafeError('国际版续期需RT和 WORKBUDDY_INTL_TOKEN_STORE')
    target = pathlib.Path(path).expanduser()
    if target.is_symlink() or (target.exists() and (not target.is_file() or target.stat().st_mode & 0o077)):
        raise SafeError('国际版缓存必须为本人专用普通文件，权限0600')
    if not target.parent.is_dir():
        raise SafeError('缓存目录不存在')
    fd, temp = tempfile.mkstemp(prefix='.wb-intl-', dir=str(target.parent))
    try:
        os.fchmod(fd,0o600)
        h = {'User-Agent':'WorkBuddy/5.4.2','Accept':'application/json','Content-Type':'application/json',
             'X-Refresh-Token':rt,'X-Auth-Refresh-Source':'plugin',
             'X-Domain':'www.workbuddy.ai','Authorization':'Bearer '+at}
        http, d = intl_json('/v2/plugin/auth/token/refresh',h)
        data = d.get('data')
        if http != 200 or d.get('code') != 0 or not isinstance(data,dict):
            raise SafeError('国际版续期业务失败')
        new_at = data.get('accessToken',data.get('access_token'))
        new_rt = data.get('refreshToken',data.get('refresh_token',rt))
        if not isinstance(new_at,str) or not new_at or not isinstance(new_rt,str) or not new_rt:
            raise SafeError('国际版续期响应缺少令牌')
        SECRETS.extend([new_at,new_rt])
        cache[str(idx)] = token_cache_entry(cache.get(str(idx)),new_at,new_rt,rt)
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            fd = None
            json.dump(cache,f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp,target)
        timeline('✅ 国际版令牌已续期并保存至私有缓存')
        return new_at,new_rt
    finally:
        if fd is not None:
            os.close(fd)
        if os.path.exists(temp):
            os.unlink(temp)

def intl_main():
    global DRY, ACTIVE_TAG
    truth = ('1','true','yes','on')
    DRY = any(os.getenv(k,'0').strip().lower() in truth for k in ('WORKBUDDY_DRY_RUN','WORKBUDDY_INTL_DRY_RUN'))
    started = time.monotonic()
    stats = {'accounts':0,'success':0,'failed':0,'steps':dict.fromkeys(('success','alreadyComplete','skipped','failed'),0),'dryRun':DRY}
    status = 'configuration-error'
    timeline('WorkBuddy 国际版日常维护 | 开始时间：'+datetime.datetime.now().isoformat(timespec='seconds'))
    timeline('模式：'+('断网预演' if DRY else '实际执行'))
    try:
        parser = RedactedArgumentParser()
        parser.add_argument('--credit-report', action='store_true', help='独立只读积分日报')
        parser.add_argument('--json', action='store_true', help='配合 --credit-report 输出脱敏数值数组')
        parser.add_argument('--intl',action='store_true')
        parser.add_argument('--trial',action='store_true',help='独立领取一次性专家加油包')
        parser.add_argument('--only',type=int)
        parser.add_argument('--refresh',action='store_true')
        parser.add_argument('--keepalive',action='store_true')
        parser.add_argument('--no-keepalive',action='store_true')
        args = parser.parse_args()
        if args.json and not args.credit_report:
            raise SafeError('--json 仅能配合 --credit-report')
        if (args.credit_report or args.trial) and (args.refresh or args.keepalive or args.no_keepalive or
                (args.credit_report and args.trial) or os.getenv('WORKBUDDY_INTL_KEEPALIVE','0').lower() in truth):
            raise SafeError('日报或一次性加油包必须独立运行，不能与续期或模型保活组合')
        reports = []
        accounts = intl_accounts(os.getenv('WORKBUDDY_INTL_TOKENS','').strip() or os.getenv('WORKBUDDY_TOKEN',''))
        if not accounts:
            raise SafeError('缺少 WORKBUDDY_INTL_TOKENS；每行一个国际版账号')
        selected = list(enumerate(accounts,1))
        if args.only is not None:
            if not 1 <= args.only <= len(accounts):
                raise SafeError('--only 超出账号范围')
            selected = [selected[args.only-1]]
        stats['accounts'] = len(selected)
        timeline('账号数：%d' % len(selected))
        enabled = (args.keepalive or os.getenv('WORKBUDDY_INTL_KEEPALIVE','0').lower() in truth) and not args.no_keepalive
        path = os.getenv('WORKBUDDY_INTL_TOKEN_STORE','')
        cache = {}
        if path and not DRY and pathlib.Path(path).exists():
            p = pathlib.Path(path)
            if p.is_symlink() or not p.is_file() or p.stat().st_mode & 0o077:
                raise SafeError('国际版缓存必须为权限0600的普通文件')
            cache = json.loads(p.read_text())
            if not isinstance(cache,dict):
                raise SafeError('国际版缓存结构错误')
        for idx,(note,at,uid,rt) in selected:
            ACTIVE_TAG = '国际账号%d' % idx
            mark = time.monotonic()
            counts = dict.fromkeys(stats['steps'],0)
            restricted = False
            SECRETS.extend([at,rt])
            def stage(n,label,fn):
                nonlocal restricted
                t = time.monotonic()
                TASK_RESULTS.begin(idx, label)
                timeline('阶段%d：%s' % (n,label))
                try:
                    if DRY and n != 1:
                        if args.credit_report:
                            fn()  # 保留积分日报的原预演 JSON。
                        result = 'skipped'
                    else:
                        result = fn()
                    if result not in counts:
                        raise SafeError('阶段结果无效')
                except AccountRestricted as error:
                    restricted = True
                    result = 'failed'
                    timeline('❌ ' + str(error))
                except Exception as e:
                    result = 'failed'
                    timeline('❌ '+(str(e) if isinstance(e,SafeError) else '执行失败，详情已脱敏'))
                TASK_RESULTS.record(result)
                counts[result] += 1
                stats['steps'][result] += 1
                timeline('阶段%d结果：%s；耗时%.2f秒%s' % (n,result,time.monotonic()-t,'（仅本地预演，无业务成功断言）' if DRY else ''))
                return result != 'failed'
            def auth():
                nonlocal at,rt,uid
                if not at or any(c in at+uid+rt for c in ('&','@','\r','\n')):
                    raise SafeError('国际版凭据格式错误；账号只能换行分隔')
                if DRY:
                    return 'success'
                cached = cache.get(str(idx),{})
                if rt and cached.get('source_hash') == hashlib.sha256(rt.encode()).hexdigest():
                    at,rt = cached.get('access_token',at),cached.get('refresh_token',rt)
                    SECRETS.extend([at,rt])
                if args.refresh:
                    at,rt = intl_rotate(idx,at,rt,path,cache)
                elif _jwt_claims(at).get('exp',time.time()+60) <= time.time():
                    raise SafeError('国际版AT已过期，请显式 --refresh 并配置私有缓存')
                uid = uid or str(_jwt_claims(at).get('sub') or '')
                return 'success'
            if stage(1,'凭据检查与显式续期',auth) and not args.refresh:
                h = intl_headers(at,uid)
                if args.credit_report:
                    stage(2,'只读国际版积分日报',lambda:credit_report(h,True,idx,reports))
                elif args.trial:
                    stage(2,'独立领取一次性专家加油包',lambda:intl_trial(h))
                else:
                    stage(2,'活动探测、每日奖励领取与回读',lambda:intl_daily(h))
                    stage(3,'独立模型保活',lambda:intl_keepalive(h) if enabled and not restricted else 'skipped')
            failed = counts['failed'] > 0
            stats['failed' if failed else 'success'] += 1
            timeline('账号统计：总任务%d，成功%d，已完成%d，跳过%d，失败%d，耗时%.2f秒' %
                     (sum(counts.values()),counts['success'],counts['alreadyComplete'],counts['skipped'],counts['failed'],time.monotonic()-mark))
        if args.json:
            print(json.dumps(reports,ensure_ascii=False,separators=(',',':')))
        status = ('failure' if stats['failed']==stats['accounts'] else 'partial-failure') if stats['failed'] else ('dry-run' if DRY else 'success')
    except (Exception,SystemExit) as e:
        timeline('❌ 配置错误：'+(str(e) if isinstance(e,SafeError) else '参数或缓存无效'))
    ACTIVE_TAG = '任务'
    if not stats['accounts']:
        timeline('账号数：0')
    code = 0 if status in ('success','dry-run') else 1
    body = '状态：%s；账号总数%d，成功%d，失败%d；子任务成功%d，已完成%d，跳过%d，失败%d' % (status,stats['accounts'],stats['success'],stats['failed'],stats['steps']['success'],stats['steps']['alreadyComplete'],stats['steps']['skipped'],stats['steps']['failed'])
    stats.update(status=status, exitCode=code)
    stats['notification'] = TASK_RESULTS.attach(stats, DRY, 'WorkBuddy 国际版日常维护',
                                               selectors=NOTIFY_SIGNIN + NOTIFY_LOCAL + NOTIFY_DAILY)
    stats['durationSeconds'] = round(time.monotonic()-started,2)
    timeline('----------------------------------------')
    timeline(body+'；总耗时%.2f秒' % stats['durationSeconds'])
    timeline('通知状态：'+stats['notification'])
    timeline('结束时间：'+datetime.datetime.now().isoformat(timespec='seconds')+'；最终状态：'+status)
    _ql_log_print('TASK_SUMMARY='+json.dumps(stats,ensure_ascii=False,separators=(',',':')))
    print(TASK_RESULTS.footer, flush=True)
    return code


class RedactedArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise SafeError('命令参数无效；请使用 --help 查看用法')


def billing_report_headers(at, uid):
    # 来源：Maquer/workbuddy-checkin billingHeaders（仅传输至官方业务域）。
    headers = {'Authorization':'Bearer '+at, 'Accept':'application/json',
               'Content-Type':'application/json', 'User-Agent':'CLI/2.63.2 CodeBuddy/2.63.2'}
    if uid:
        headers['X-User-Id'] = uid
    headers['X-Domain'] = 'codebuddy.cn'
    return headers


def billing_request(path, headers, body, international):
    global REQUEST_COUNT
    if DRY:
        raise SafeError('断网预演禁止 HTTP')
    if path not in {'/v2/billing/meter/get-user-resource','/billing/ide/trial'}:
        raise SafeError('非许可积分接口')
    if path == '/billing/ide/trial' and not international:
        raise SafeError('加油包仅支持国际版')
    REQUEST_COUNT += 1
    base = INTL_BASE if international else CBDOMAIN
    try:
        response = RealSession().post(base+path, headers=headers, json=body, timeout=30)
        data = response.json()
    except Exception:
        raise SafeError('积分接口网络或解析失败，详情已脱敏') from None
    timeline('POST 请求：HTTP %d' % response.status_code)
    if not isinstance(data,dict) or not isinstance(data.get('code'),int) or isinstance(data.get('code'),bool):
        raise SafeError('积分接口业务码缺失或类型变化')
    return response.status_code, data


def package_capacity(package):
    # 保留上游 _package_remain_used 的周期/累计计算；禁止将未知数值当成余额0。
    keys = ('CycleCapacitySize','CycleCapacityRemain','CycleCapacityUsed',
            'CapacitySize','CapacityRemain','CapacityUsed')
    if not any(key in package for key in keys):
        raise SafeError('套餐容量字段缺失')
    values = {}
    for key in keys:
        value = package.get(key,0)
        if not isinstance(value,(int,float)) or isinstance(value,bool) or not __import__('math').isfinite(value):
            raise SafeError('套餐容量字段不是有限数值')
        values[key] = value
    size = values['CycleCapacitySize']
    if size > 0:
        remain = min(max(values['CycleCapacityRemain'],0),size)
        used = size-remain
        if values['CycleCapacityUsed'] > used:
            used = values['CycleCapacityUsed']
            if size >= used:
                remain = size-used
        return remain,used,size
    remain,used = values['CycleCapacityRemain'],values['CycleCapacityUsed']
    if remain > 0 or used > 0:
        remain,used = max(remain,0),max(used,0)
        size = remain+used
        if values['CapacitySize'] > size:
            size = values['CapacitySize']
            used = size-remain
        return remain,used,size
    remain,used = max(values['CapacityRemain'],0),max(values['CapacityUsed'],0)
    size = values['CapacitySize']
    if size <= 0:
        size = remain+used
    if used == 0 and size > remain:
        used = size-remain
    return remain,used,size


def credit_report(headers, international, index, reports, show_identity=identity):
    if DRY:
        timeline('积分日报：仅验证参数与流程，不请求接口、不断言真实积分')
        reports.append({'account':index,'region':'global' if international else 'cn','dryRun':True})
        return 'success'
    body = {'PageNumber':1,'PageSize':100,'ProductCode':'p_tcaca','Status':[0,3],
            'PackageEndTimeRangeBegin':datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'PackageEndTimeRangeEnd':'2126-12-31 23:59:59'}
    http, envelope = billing_request('/v2/billing/meter/get-user-resource',headers,body,international)
    data = envelope.get('data')
    if http != 200 or envelope['code'] != 0 or not isinstance(data,dict):
        raise SafeError('积分日报未通过业务校验')
    show_identity(data)
    response = data.get('Response',data)
    values = response.get('Data') if isinstance(response,dict) else None
    if not isinstance(values,dict) or not isinstance(values.get('Accounts'),list):
        raise SafeError('积分日报套餐字段缺失，不能将未知余额当成0')
    # 上游只读第一页：若服务端明确还有数据，失败闭合，避免报告残缺总额。
    packages = values['Accounts']
    count = values.get('TotalCount',len(packages))
    if not isinstance(count,(int,float)) or isinstance(count,bool) or count > len(packages):
        raise SafeError('积分日报分页未完整，不能确认总余额')
    safe_packages = []
    for package in packages:
        if not isinstance(package,dict):
            raise SafeError('积分套餐行结构变化')
        remain,used,size = package_capacity(package)
        safe_packages.append({'remain':remain,'used':used,'size':size})
    remain = sum(p['remain'] for p in safe_packages)
    used = sum(p['used'] for p in safe_packages)
    size = sum(p['size'] for p in safe_packages)
    if size > 0:
        used = max(used,size-remain,0)
    dosage = values.get('TotalDosage',0)
    if not isinstance(dosage,(int,float)) or isinstance(dosage,bool) or not __import__('math').isfinite(dosage):
        raise SafeError('积分总用量字段无效')
    if dosage > size:
        size = dosage
        used = max(used,size-remain,0)
    report = {'account':index,'region':'global' if international else 'cn',
              'total_remain':remain,'total_used':used,'total_size':size,
              'pack_count':len(safe_packages),'packages':safe_packages}
    reports.append(report)
    business_result('积分日报：剩余%s，总量%s，已用%s，套餐数%d' % (remain,size,used,len(safe_packages)))
    for n,p in enumerate(safe_packages,1):
        timeline('套餐%d：剩余%s，总量%s，已用%s' % (n,p['remain'],p['size'],p['used']))
    return 'success'


def intl_trial(headers, show_identity=identity):
    # 主来源明确记载14051为已领取；不依据模糊消息文本判成功。
    http, envelope = billing_request('/billing/ide/trial',headers,{},True)
    if http in (200,400,409) and envelope['code'] == 14051:
        timeline('☑️ 官方业务码14051：此前已领取一次性专家加油包')
        return 'alreadyComplete'
    if http != 200 or envelope['code'] != 0 or not isinstance(envelope.get('data'),dict):
        raise SafeError('一次性专家加油包领取未通过业务校验')
    show_identity(envelope['data'])
    timeline('✅ 一次性专家加油包领取：HTTP及官方业务码已验证')
    return 'success'


# ---------- 独立 Cookie 加油站入口（MIT） ----------
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WorkBuddy Buddy加油站，每日签到。来源 Xriou/buddy-checkin/checkin.py。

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

配置 BUDDY_COOKIE，每个非空行填写一个账号的完整 Cookie 请求头值。
在浏览器登录 https://www.workbuddy.cn，开发者工具 Network 中找到
/billing/meter/checkin-status 的 POST 请求，复制 Request Headers 的 Cookie 值。
Cookie 会过期，遇到认证失败时重新登录并更新。禁止分享凭据。
不拆分 Cookie 中的分号、等号、& 或 @。不读取或写入 state.json。
默认执行每日签到，--check 仅查询状态。原 --login 改为上述手动获取方式。
BUDDY_DRY_RUN=1 完全离线验证配置和流程，通知也仅模拟。
网络接口沿用上游路径、POST、空 JSON 请求体及 Cookie 会话认证。
上游未提供 cron，沿用 incoming 发布计划每日 10:54。仅使用 Python 标准库。
"""

import http.cookiejar
import json
import os
import re
import sys
import time
from datetime import datetime as BuddyCookieDatetime
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener, ProxyHandler

buddy_cookie_TITLE = "WorkBuddy 加油站每日签到"
buddy_cookie_CATALOG = "f02d352e0599ff52"
buddy_cookie_BASE = "https://www.workbuddy.cn"
buddy_cookie_STATUS_URL = "/billing/meter/checkin-status"
buddy_cookie_CLAIM_URL = "/billing/meter/daily-checkin"
buddy_cookie_TRUE = {"1", "true", "yes", "on"}
buddy_cookie_FALSE = {"0", "false", "no", "off"}


def buddy_cookie_log(message):
    _ql_log_print(f"[{BuddyCookieDatetime.now():%H:%M:%S}] {message}", flush=True)


class buddy_cookie_TaskError(Exception):
    """仅包含可安全展示的固定诊断信息。"""


class buddy_cookie_NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def buddy_cookie_validate_cookie(cookie):
    # 不重组凭据，保留第一等号之后的所有内容。
    if any(ord(char) < 32 or ord(char) == 127 for char in cookie):
        raise buddy_cookie_TaskError("Cookie 含控制字符，请重新复制请求头值")
    try:
        cookie.encode("latin-1")
    except UnicodeEncodeError:
        raise buddy_cookie_TaskError("Cookie 请求头编码无效") from None
    if cookie.lower().startswith("cookie:"):
        raise buddy_cookie_TaskError("仅填写 Cookie 值，不包含请求头名称")
    parts = cookie.split(";")
    if not all("=" in part and part.split("=", 1)[0].strip() for part in parts if part.strip()):
        raise buddy_cookie_TaskError("Cookie 格式无效，应为名称=值，多项以分号连接")
    if "=" not in cookie or not cookie.split("=", 1)[1].strip():
        raise buddy_cookie_TaskError("Cookie 内容为空或格式无效")


class buddy_cookie_Client:
    def __init__(self, cookie):
        # CookieJar applies rotation, deletion and expiry to each isolated account.
        jar = http.cookiejar.CookieJar()
        for part in cookie.split(";"):
            if not part.strip():
                continue
            name, value = part.strip().split("=", 1)
            jar.set_cookie(http.cookiejar.Cookie(
                version=0, name=name.strip(), value=value,
                port=None, port_specified=False, domain="www.workbuddy.cn",
                domain_specified=False, domain_initial_dot=False,
                path="/", path_specified=True, secure=True, expires=None,
                discard=True, comment=None, comment_url=None, rest={}, rfc2109=False))
        self.opener = build_opener(ProxyHandler({}), buddy_cookie_NoRedirect(),
                                   HTTPCookieProcessor(jar))

    def post(self, path):
        headers = {"Accept": "application/json", "Content-Type": "application/json",
                   "Origin": buddy_cookie_BASE, "Referer": buddy_cookie_BASE + "/", "User-Agent": "Mozilla/5.0"}
        request = Request(buddy_cookie_BASE + path, data=b"{}", headers=headers, method="POST")
        try:
            with self.opener.open(request, timeout=20) as response:
                if response.status != 200:
                    raise buddy_cookie_TaskError("接口 HTTP 状态异常")
                raw = response.read(1048577)
        except HTTPError as error:
            code = error.code
            error.close()
            if code in (301, 302, 303, 307, 308, 401, 403):
                raise buddy_cookie_TaskError("认证失效或发生重定向，请重新获取 Cookie") from None
            raise buddy_cookie_TaskError(f"接口 HTTP {code}，未确认业务成功") from None
        except (URLError, TimeoutError, OSError, ValueError):
            raise buddy_cookie_TaskError("接口网络、超时或请求失败，未确认业务成功") from None
        if len(raw) > 1048576:
            raise buddy_cookie_TaskError("接口响应超过大小限制")
        try:
            body = json.loads(raw)
        except (ValueError, UnicodeError):
            raise buddy_cookie_TaskError("接口未返回有效 JSON") from None
        if not isinstance(body, dict):
            raise buddy_cookie_TaskError("接口响应结构无效")
        buddy_cookie_print_identity(body)
        if isinstance(body.get("data"), dict):
            buddy_cookie_print_identity(body["data"])
        return body


def buddy_cookie_business_code(body):
    code = body.get("code")
    if type(code) is not int:
        raise buddy_cookie_TaskError("接口缺少有效业务码")
    return code


def buddy_cookie_print_identity(data):
    # 仅输出明确的公开身份字段，不输出整个 data 或任意服务端消息。
    for key in ("nickname", "username", "display_name", "displayName", "uid"):
        value = data.get(key)
        if isinstance(value, (str, int)) and not isinstance(value, bool) and str(value):
            if any(secret and secret in str(value) for secret in SECRETS) or re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", str(value)):
                continue
            # 使用 JSON 转义控制字符，避免伪造日志行。
            buddy_cookie_log("官方账号身份 " + json.dumps(value, ensure_ascii=False))
            break


def buddy_cookie_status_data(body):
    if buddy_cookie_business_code(body) != 0:
        raise buddy_cookie_TaskError("查询业务失败，请检查登录态或活动状态")
    data = body.get("data")
    if not isinstance(data, dict) or type(data.get("today_checked_in")) is not bool:
        raise buddy_cookie_TaskError("查询缺少明确的今日签到状态，停止领取")
    buddy_cookie_print_identity(data)
    theme = data.get("theme_name")
    theme_text = json.dumps(panel_text(theme), ensure_ascii=False) if isinstance(theme, str) else "未开始"
    if any(secret and secret in theme_text for secret in SECRETS):
        theme_text = "已隐藏敏感字段"
    stats = []
    for key, label in (("streak_days", "连签天数"), ("total_credits", "累计积分")):
        value = data.get(key)
        stats.append(f"{label}={value if type(value) in (int, float) else '未返回'}")
    buddy_cookie_log(f"[状态] 本期主题={theme_text} | 今日已签={data['today_checked_in']} | " + " | ".join(stats))
    return data


def buddy_cookie_run_account(index, cookie, dry, check_only, stats):
    started = time.monotonic()
    TASK_RESULTS.begin(index, "加油站状态查询")
    buddy_cookie_log("阶段 1/2 配置与状态查询")
    buddy_cookie_validate_cookie(cookie)
    SECRETS.extend(part.split("=", 1)[1].strip() for part in cookie.split(";") if "=" in part)
    if dry:
        stats["skipped"] += 2
        TASK_RESULTS.record("skipped")
        TASK_RESULTS.begin(index, "加油站每日领取")
        TASK_RESULTS.record("skipped")
        buddy_cookie_log(f"阶段 1/2 ⏭️ DRY_RUN 配置有效，跳过网络查询，耗时 {time.monotonic() - started:.2f} 秒")
        buddy_cookie_log("阶段 2/2 ⏭️ DRY_RUN 跳过领取与复查，耗时 0.00 秒")
        return
    client = buddy_cookie_Client(cookie)
    data = buddy_cookie_status_data(client.post(buddy_cookie_STATUS_URL))
    business_values(今日已签=data["today_checked_in"], 连签天数=data.get("streak_days"), 累计积分=data.get("total_credits"))
    TASK_RESULTS.record("success")
    stats["success"] += 1
    buddy_cookie_log(f"阶段 1/2 ✅ 状态查询完成，耗时 {time.monotonic() - started:.2f} 秒")
    stage_started = time.monotonic()
    TASK_RESULTS.begin(index, "加油站每日领取")
    buddy_cookie_log("阶段 2/2 每日领取")
    if data["today_checked_in"]:
        TASK_RESULTS.record("alreadyComplete")
        stats["alreadyComplete"] += 1
        buddy_cookie_log("[OK] 今日已签到，无需重复领取")
    elif check_only:
        TASK_RESULTS.record("skipped")
        stats["skipped"] += 1
        buddy_cookie_log("⏭️ 仅查询模式，今日尚未签到")
    else:
        body = client.post(buddy_cookie_CLAIM_URL)
        code = buddy_cookie_business_code(body)
        if code not in (0, 10001):
            raise buddy_cookie_TaskError("领取业务失败，服务端未确认签到")
        # 防止过期或异常响应误报成功，领取后再次查询官方状态。
        confirmed = buddy_cookie_status_data(client.post(buddy_cookie_STATUS_URL))
        if not confirmed["today_checked_in"]:
            raise buddy_cookie_TaskError("领取后复查未确认今日签到")
        business_values(今日已签=True, 连签天数=confirmed.get("streak_days"),
                        累计积分=confirmed.get("total_credits"))
        TASK_RESULTS.record("alreadyComplete" if code == 10001 else "success")
        if code == 10001:
            stats["alreadyComplete"] += 1
            buddy_cookie_log("[OK] 今日已签到(服务端确认)")
        else:
            stats["success"] += 1
            buddy_cookie_log("[DONE] 签到成功，官方状态复查通过")
    buddy_cookie_log(f"阶段 2/2 ✅ 完成，耗时 {time.monotonic() - stage_started:.2f} 秒")


def buddy_cookie_main():
    start = time.monotonic()
    started_at = BuddyCookieDatetime.now().isoformat(timespec="seconds")
    dry_value = os.getenv("BUDDY_DRY_RUN", "0").strip().lower()
    canonical_dry = os.getenv("WORKBUDDY_DRY_RUN", "0").strip().lower() in buddy_cookie_TRUE
    dry = dry_value in buddy_cookie_TRUE or canonical_dry
    check_only = "--check" in sys.argv[1:]
    lines = [line.strip() for line in os.getenv("BUDDY_COOKIE", "").splitlines() if line.strip()]
    buddy_cookie_log(f"===== {buddy_cookie_TITLE} =====")
    buddy_cookie_log(f"开始时间 {started_at} | 模式 {'离线预演' if dry else '仅查询' if check_only else '正式签到'} | 账号数 {len(lines)}")
    results = []
    error = ""
    if dry_value not in buddy_cookie_TRUE | buddy_cookie_FALSE:
        error = "BUDDY_DRY_RUN 仅支持 1/0、true/false、yes/no、on/off"
    if any(arg not in ("--check", "--buddy-cookie") for arg in sys.argv[1:]):
        error = "参数无效，加油站仅支持 --buddy-cookie 与 --check。登录请在官网完成后复制 Cookie 到 BUDDY_COOKIE"
    if not lines:
        error = "缺少 BUDDY_COOKIE，请从官网登录后的签到状态请求头获取，每行一个账号"
    if error:
        buddy_cookie_log("❌ 配置错误 " + error)
    else:
        for index, cookie in enumerate(lines, 1):
            account_start = time.monotonic()
            stats = {"total": 2, "success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0}
            buddy_cookie_log(f"----- 账号 {index}/{len(lines)} -----")
            try:
                buddy_cookie_run_account(index, cookie, dry, check_only, stats)
            except buddy_cookie_TaskError as exc:
                stats["failed"] += 1
                buddy_cookie_log("❌ " + str(exc))
            except Exception:
                stats["failed"] += 1
                buddy_cookie_log("❌ 未预期的账号处理异常，已隐藏异常内容")
            if stats["failed"]:
                TASK_RESULTS.record("failed")
            unstarted = stats["total"] - sum(stats[key] for key in ("success", "alreadyComplete", "skipped", "failed"))
            if unstarted:
                TASK_RESULTS.begin(index, "加油站每日领取")
                TASK_RESULTS.record("skipped")
                stats["skipped"] += unstarted
            stats["durationSeconds"] = round(time.monotonic() - account_start, 2)
            stats["account"] = index
            buddy_cookie_log("账号统计 " + json.dumps(stats, ensure_ascii=False))
            results.append(stats)
    failed = sum(item["failed"] > 0 for item in results)
    succeeded = len(results) - failed
    status = ("configuration-error" if error else "partial-failure" if failed and succeeded
              else "failure" if failed else "dry-run" if dry else "success")
    summary = {"status": status, "accounts": len(lines), "succeeded": succeeded,
               "failed": len(lines) if error else failed, "results": results,
               "startedAt": started_at, "durationSeconds": round(time.monotonic() - start, 2)}
    summary["notification"] = TASK_RESULTS.attach(
        summary, dry, buddy_cookie_TITLE, selectors=(buddy_cookie_CATALOG, "checkin.py",
                                                     "scripts/" + pathlib.Path(__file__).name))
    summary["finishedAt"] = BuddyCookieDatetime.now().isoformat(timespec="seconds")
    summary["durationSeconds"] = round(time.monotonic() - start, 2)
    buddy_cookie_log("----------------------------------------")
    buddy_cookie_log(f"任务统计 账号总数={len(lines)} 成功={succeeded} 失败={summary['failed']}")
    totals = {key: sum(item[key] for item in results) for key in ("total", "success", "alreadyComplete", "skipped", "failed")}
    buddy_cookie_log("子任务统计 " + json.dumps(totals, ensure_ascii=False))
    buddy_cookie_log(f"完成时间 {summary['finishedAt']} | 总耗时 {summary['durationSeconds']} 秒 | 最终状态 {status}")
    buddy_cookie_log("通知状态 " + summary["notification"])
    _ql_log_print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(TASK_RESULTS.footer, flush=True)
    return 2 if error else 1 if failed else 0



# 合并来源：Keefe-Hu/WB-daily-checkin，scripts/wb_daily_checkin.py（MIT）。
# 桌面登录有效期保护参考：Guyzn/workbuddy-daily-checkin，legacy/wb_daily_checkin.py（MIT）。
# --daily-checkin 为独立积分入口，兼容 --token 与 WB_DAILY_CHECKIN_TOKEN。
# 每行原始令牌、uid+token（仅首个+分割）或含 token/uid/org/domain 的单行 JSON。
# 令牌从本人官方请求 Authorization Bearer 或客户端 auth.accessToken/access_token 获取。
# 可选本机登录文件位于 CodeBuddyExtension、WorkBuddyExtension 或 WorkBuddy 下的 Data/Public/auth/，以及 ~/.workbuddy/auth/。
# macOS 为 ~/Library/Application Support；Windows 为 LOCALAPPDATA/APPDATA；
# Linux 为 XDG_DATA_HOME 或 ~/.local/share；文件名 workbuddy-desktop.info。
# 也可逐行传入国内版明文 auth/account JSON。该格式只使用访问凭据，临期一天停止该账号。
# 环境变量凭据足以独立执行，无需本机客户端。断网预演仍需占位凭据。
# 此入口可沿用来源发布计划 38 9 * * *；主日常仍为 59 7,12 * * *。
# WB_DAILY_CHECKIN_DRY_RUN=1 或 WORKBUDDY_DRY_RUN=1 完全断网。
"""独立标准库任务。优先设置 WB_DAILY_CHECKIN_TOKEN，每行一个账号。
每行可为原始 token、uid+token，或 JSON 对象：
{"token":"占位令牌","uid":"公开用户标识","org":"组织标识","domain":"租户域"}。
配套身份字段请从本人客户端登录信息的 account/auth 字段获取，禁止分享凭据。
--token 保持兼容；未设置凭据时兼容读取本人 WorkBuddy 登录文件。
WB_DAILY_CHECKIN_DRY_RUN=1 完全断网；QINGLONG_NOTIFY 控制青龙通知。

MIT License
Copyright (c) Keefe-Hu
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
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
"""
import argparse as daily_argparse
import json as daily_json
import math as daily_math
import os as daily_os
import re as daily_re
import stat as daily_stat
import sys as daily_sys
import time as daily_time
from datetime import datetime as daily_datetime
from pathlib import Path as daily_Path
from urllib.error import HTTPError as daily_HTTPError, URLError as daily_URLError
from urllib.request import Request as daily_Request, build_opener as daily_build_opener, HTTPRedirectHandler as daily_HTTPRedirectHandler, ProxyHandler as daily_ProxyHandler
daily_HOST = 'https://www.codebuddy.cn'
daily_SIGN_URL = daily_HOST + '/v2/billing/meter/daily-checkin'
daily_STATUS_URLS = (daily_HOST + '/v2/billing/meter/checkin-activity-status', daily_HOST + '/v2/billing/meter/checkin-status')
daily_BALANCE_URL = daily_HOST + '/v2/billing/meter/get-user-resource'
DAILY_COMPAT_HOSTS = {'www.codebuddy.cn', 'www.workbuddy.cn', 'copilot.tencent.com'}
daily_TITLE = 'WorkBuddy 每日积分签到'
daily_TRUE = {'1', 'true', 'yes', 'on'}
daily_FALSE = {'0', 'false', 'no', 'off'}
daily_SECRETS = []

class daily_NoRedirect(daily_HTTPRedirectHandler):

    def redirect_request(self, *args, **kwargs):
        return None
daily__NO_REDIRECT = daily_NoRedirect()

class DailyAccountRestricted(ValueError):
    def __init__(self):
        super().__init__('官方拒绝访问或限流，请核对凭据和官方状态')

def daily__login_path(home=None, platform=daily_sys.platform):
    home = daily_Path.home() if home is None else daily_Path(home)
    if platform == 'darwin':
        bases = [home / 'Library/Application Support']
    elif platform == 'win32':
        local = daily_os.environ.get('LOCALAPPDATA')
        roaming = daily_os.environ.get('APPDATA')
        bases = [daily_Path(p) for p in (local, roaming) if p]
        bases += [home / 'AppData' / 'Local', home / 'AppData' / 'Roaming']
    else:
        xdg = daily_os.environ.get('XDG_DATA_HOME')
        bases = [daily_Path(xdg)] if xdg else [home / '.local' / 'share']
        bases.append(home / '.config')
    rel = 'Data/Public/auth/workbuddy-desktop.info'
    cli_rel = 'CodeBuddyExtension/Data/Public/auth/Tencent-Cloud.coding-copilot.info'
    prefixes = ('CodeBuddyExtension', 'WorkBuddyExtension', 'WorkBuddy')
    paths = []
    for base in bases:
        for prefix in prefixes:
            paths.append(base / prefix / rel)
        if daily_sys.platform != 'win32' and daily_sys.platform != 'darwin':
            paths.append(base / cli_rel)
    paths.append(home / '.workbuddy' / 'auth' / 'workbuddy-desktop.info')
    return paths

def daily__candidate_auth_files():
    seen = set()
    override = daily_os.environ.get('WORKBUDDY_AUTH_FILE', '').strip()
    if override:
        path = daily_Path(override).expanduser()
        seen.add(path)
        yield path
    for path in daily__login_path():
        if path in seen:
            continue
        seen.add(path)
        yield path
    if daily_sys.platform == 'darwin':
        glob_root = daily_Path.home() / 'Library/Application Support/CodeBuddyExtension/Data/Public/auth'
        if glob_root.is_dir():
            candidates = []
            for path in glob_root.glob('*.info'):
                if path in seen:
                    continue
                try:
                    candidates.append((path.stat().st_mtime, path))
                except OSError:
                    continue
            for _, path in sorted(candidates, key=lambda item: item[0], reverse=True):
                seen.add(path)
                yield path

def daily__read_token(path):
    if path.is_symlink():
        raise ValueError('登录文件不能是符号链接')
    try:
        info = path.stat()
    except FileNotFoundError:
        raise ValueError(f'未找到登录文件：{path}')
    if not daily_stat.S_ISREG(info.st_mode):
        raise ValueError('登录路径不是普通文件')
    if hasattr(daily_os, 'getuid') and info.st_uid != daily_os.getuid():
        raise ValueError('登录文件属于其他用户')
    if daily_os.name != 'nt' and info.st_mode & 18:
        raise ValueError('登录文件权限过于开放')
    try:
        if info.st_size > 1048576:
            raise ValueError('登录文件超过大小限制')
        data = daily_json.loads(path.read_text(encoding='utf-8'))
    except daily_json.JSONDecodeError as exc:
        raise ValueError('登录文件不是有效 JSON') from exc
    if not isinstance(data, dict) or not isinstance(data.get('auth'), dict):
        raise ValueError('登录文件缺少 auth 字段')
    return data

def daily_local_login():
    data = None
    for path in daily__candidate_auth_files():
        if path.is_symlink():
            continue
        if daily_Path(f'{path}.logged-out').exists():
            raise ValueError('已退出登录，请先在客户端登录')
        if not path.exists():
            continue
        try:
            data = daily__read_token(path)
        except ValueError:
            continue
        break
    if data is None:
        tried = []
        for path in daily__candidate_auth_files():
            label = str(path)
            if label not in tried:
                tried.append(label)
        raise ValueError(f'未找到登录文件，已尝试：{" | ".join(tried)}')
    return data


def daily_desktop_credentials(data, *, from_local_file):
    auth = data.get('auth') if isinstance(data.get('auth'), dict) else {}
    account = data.get('account') if isinstance(data.get('account'), dict) else {}
    if data.get('disabled') is True or data.get('excluded') is True or data.get('enabled') is False:
        raise ValueError('桌面账号配置为禁用')
    if not from_local_file:
        region = str(account.get('region') or data.get('region') or '').strip().lower()
        domain = str(auth.get('domain') or account.get('domain') or data.get('domain') or '')
        if region not in ('', 'cn', 'mainland') or re.search(r'(?:codebuddy\.com|workbuddy\.ai)(?:[/:]|$)', domain, re.I):
            raise ValueError('每日积分入口的桌面凭据仅支持国内版')
    raw = auth.get('accessToken') or auth.get('access_token') or ''
    if not isinstance(raw, str):
        raise ValueError('登录文件令牌必须为字符串')
    raw = raw.strip()
    uid = str(account.get('uid') or account.get('id') or '').strip()
    if from_local_file:
        prefix, separator, tail = raw.partition('+')
        if separator and (not uid or prefix.strip() == uid):
            uid, raw = prefix.strip(), tail.strip()
    if not raw:
        raise ValueError('登录文件缺少 access token')
    cred = {'token': raw, 'uid': uid,
            'org': str(account.get('enterpriseId') or account.get('enterprise_id') or '').strip(),
            'domain': str(auth.get('domain') or data.get('domain') or '').strip()}
    if not from_local_file or 'expiresAt' in auth:
        expiry = auth.get('expiresAt')
        if type(expiry) is not int or not 10**11 <= expiry <= 253402300799000:
            raise ValueError('桌面登录的 auth.expiresAt 必须是有效的毫秒时间戳')
        cred['desktop_expiry'] = expiry / 1000
    return cred

def daily__headers(cred):
    head = {'Authorization': f"Bearer {cred['token']}", 'Accept': 'application/json', 'Content-Type': 'application/json'}
    for (key, names) in (('uid', ('X-User-Id',)), ('org', ('X-Enterprise-Id', 'X-Tenant-Id')), ('domain', ('X-Domain',))):
        if cred[key]:
            for name in names:
                head[name] = cred[key]
    return head

def daily_log(text):
    _ql_log_print(f'[{daily_datetime.now():%H:%M:%S}] {text}', flush=True)

def daily_safe_text(value):
    text = daily_re.sub('\\s+', ' ', str(value)).strip()
    for secret in sorted(daily_SECRETS, key=len, reverse=True):
        if secret:
            text = text.replace(secret, '[已隐藏]')
    text = daily_re.sub('(?i)(?:bearer\\s+\\S+|(?:token|cookie|session|authorization|device[_-]?id)\\s*[:=]\\s*\\S+)', '[已隐藏]', text)
    return daily_re.sub('(?<!\\d)(?:\\+?86[- ]?)?1[3-9]\\d{9}(?!\\d)', '[手机号已隐藏]', text)

def daily_credentials(line, *, from_local_file=False):
    if from_local_file or line.lstrip().startswith('{'):
        try:
            value = line if from_local_file else daily_json.loads(line)
        except ValueError:
            raise ValueError('账号 JSON 格式错误') from None
        if not isinstance(value, dict):
            raise ValueError('账号必须为 JSON 对象')
        if from_local_file or ('auth' in value and not (value.get('token') or value.get('refreshToken'))):
            cred = daily_desktop_credentials(value, from_local_file=from_local_file)
        else:
            cred = {key: value.get(key, '') for key in ('token', 'uid', 'org', 'domain')}
            if not all((isinstance(v, str) for v in cred.values())):
                raise ValueError('账号字段必须是字符串')
            cred = {key: v.strip() for (key, v) in cred.items()}
            if 'refreshToken' in value or 'expiresAt' in value:
                refresh = value.get('refreshToken', '')
                expires = value.get('expiresAt')
                if not isinstance(refresh, str):
                    raise ValueError('长效令牌必须是字符串')
                if expires is not None and type(expires) not in (str, int):
                    raise ValueError('过期时间必须为秒或毫秒时间戳')
                cred.update(refresh=refresh.strip(), expires=expires)
    else:
        cred = {'token': line.strip(), 'uid': '', 'org': '', 'domain': ''}
        if '+' in cred['token']:
            (cred['uid'], cred['token']) = (v.strip() for v in cred['token'].split('+', 1))
    credentials = (cred['token'], cred.get('refresh', ''))
    if any(any(ord(c) < 32 or ord(c) == 127 for c in v)
           for v in (*credentials, cred['uid'], cred['org'], cred['domain'])):
        raise ValueError('账号字段含控制字符')
    if any(v.startswith('{') and '$wbEncrypted' in v for v in credentials):
        raise ValueError('请使用本人官方授权响应中的明文令牌，加密信封不可用')
    if cred['token'].lower().startswith('bearer '):
        cred['token'] = cred['token'][7:].strip()
    if not cred['token'] and not cred.get('refresh'):
        raise ValueError('令牌为空')
    daily_SECRETS.extend(cred[k] for k in ('token', 'refresh', 'org', 'domain') if cred.get(k))
    return cred

def daily_host_from_desktop(data):
    auth = data.get('auth') if isinstance(data.get('auth'), dict) else {}
    endpoint = str(auth.get('endpoint') or '').strip().rstrip('/')
    if endpoint:
        return daily_compat_base(default=endpoint)
    api_base = daily_os.environ.get('WORKBUDDY_API_BASE', '').strip().rstrip('/')
    if api_base:
        return daily_compat_base(default=api_base)
    return daily_compat_base(default='https://copilot.tencent.com')

def daily_post(url, headers, readonly=False, allow_already=False):
    if any((daily_os.getenv(key, '').strip().lower() in daily_TRUE for key in ('WB_DAILY_CHECKIN_DRY_RUN', 'WORKBUDDY_DRY_RUN'))):
        raise ValueError('断网预演禁止 HTTP 请求')
    for attempt in range(3 if readonly else 1):
        try:
            request = daily_Request(url, data=b'{}', headers=headers, method='POST')
            with daily_build_opener(daily_ProxyHandler({}), daily__NO_REDIRECT).open(request, timeout=30) as response:
                raw = response.read(1048577)
            if len(raw) > 1048576:
                raise ValueError('响应超过大小限制')
            body = daily_json.loads(raw)
            if not isinstance(body, dict):
                raise ValueError('响应必须是 JSON 对象')
            if workbuddy_restricted(200, body) or str(body.get('code')) == '401':
                raise DailyAccountRestricted()
            return body
        except daily_HTTPError as exc:
            with exc:
                if exc.code in (401, 403, 429):
                    raise DailyAccountRestricted() from None
                if allow_already and exc.code in (400, 409):
                    raw = exc.read(1048577)
                    try:
                        body = daily_json.loads(raw) if len(raw) <= 1048576 else None
                    except ValueError:
                        body = None
                    if isinstance(body, dict) and daily_already(body):
                        return body
            raise ValueError(f'HTTP {exc.code}，未输出响应正文') from None
        except (daily_URLError, TimeoutError, OSError):
            if readonly and attempt < 2:
                daily_time.sleep(1 + attempt)
                continue
            raise ValueError('网络连接失败或超时；写请求结果不确定时请稍后查询状态') from None
        except (UnicodeError, daily_json.JSONDecodeError):
            raise ValueError('响应不是有效 JSON') from None

def daily_code_ok(body):
    return type(body.get('code')) is int and body['code'] == 0

def daily_already(body):
    code = body.get('code')
    return type(code) in (int, str) and code in (10001, '10001')

def daily_compat_code_ok(body):
    code = body.get('code')
    return type(code) in (int, str) and code in (0, '0', 200, '200')

def daily_checked(data):
    value = data.get('today_checked_in', data.get('todayCheckedIn'))
    if value is True or (type(value) is int and value == 1) or (isinstance(value, str) and value.strip().lower() in {'true', '1'}):
        return True
    if value is False or (type(value) is int and value == 0) or (isinstance(value, str) and value.strip().lower() in {'false', '0'}):
        return False
    return None

def daily_identity(payload):
    if not isinstance(payload, dict):
        return
    for key in ('nickname', 'username', 'displayName', 'display_name', 'uid'):
        value = payload.get(key)
        if type(value) not in (str, int) or not str(value):
            continue
        name = str(value)
        if (any(secret and secret in name for secret in daily_SECRETS)
                or daily_re.search(r'(?<!\d)1[3-9]\d{9}(?!\d)', name)
                or daily_re.search(r'(?i)(?:bearer\s+\S+|(?:token|cookie|session|authorization|device[_-]?id)\s*[:=]\s*\S+|eyJ[\w-]+\.[\w-]+\.[\w-]+)', name)
                or not name.isprintable()):
            continue
        daily_log(f'账号身份 {key}：{name}')
    for key in ('user', 'account', 'userInfo', 'Response', 'Data'):
        if isinstance(payload.get(key), dict):
            daily_identity(payload[key])

def daily_probe(headers, host=None):
    urls = daily_STATUS_URLS if host is None else tuple(
        host + url[len(daily_HOST):] for url in daily_STATUS_URLS)
    for (index, url) in enumerate(urls, 1):
        try:
            body = daily_post(url, headers, readonly=True, allow_already=host is not None)
            data = body.get('data')
            if host is not None:
                if daily_already(body):
                    daily_identity(body)
                    daily_identity(data)
                    daily_log(f'状态接口 {index}：已签到业务码已核验')
                    return {'today_checked_in': True}
                if daily_compat_code_ok(body):
                    fields = dict(body, **data) if isinstance(data, dict) else body.copy()
                    if daily_checked(fields) is not None or fields.get('active') is False:
                        daily_identity(body)
                        daily_identity(data)
                        daily_log(f'状态接口 {index}：查询成功')
                        return fields
                daily_log(f'状态接口 {index}：业务码或签到状态字段无效，继续兜底')
                continue
            if (daily_code_ok(body) and isinstance(data, dict)
                    and (daily_checked(data) is not None or data.get('active') is False)):
                daily_identity(body)
                daily_identity(data)
                daily_log(f'状态接口 {index}：查询成功')
                return data
            daily_log(f'状态接口 {index}：业务码或签到状态字段无效，继续兜底')
        except DailyAccountRestricted:
            raise
        except ValueError as exc:
            daily_log(f'状态接口 {index}：{exc}，继续兜底')
    return None

def daily_number(*values):
    for value in values:
        if isinstance(value, (int, float)) and (not isinstance(value, bool)) and daily_math.isfinite(value):
            return value
        if isinstance(value, str) and daily_re.fullmatch('-?\\d+(?:\\.\\d+)?', value):
            return value
    return '-'

def daily_compat_base(default=daily_HOST):
    configured = next((os.getenv(key, '').strip() for key in
                       ('WORKBUDDY_API_BASE', 'WB_DOMAIN', 'WORKBUDDY_DOMAIN', 'WORKBUDDY_AUTH_DOMAIN')
                       if os.getenv(key, '').strip()), '')
    if not configured:
        return default
    parsed = urlparse(configured if '://' in configured else 'https://' + configured)
    if (parsed.scheme not in ('https', 'http') or parsed.netloc.lower() not in DAILY_COMPAT_HOSTS
            or parsed.path not in ('', '/') or parsed.query or parsed.fragment):
        raise ValueError('接口域名须为受支持的官方域名')
    return 'https://' + parsed.netloc.lower()

def daily_compat_authenticate(cred, dry):
    if 'desktop_expiry' in cred and not dry:
        seconds_left = cred['desktop_expiry'] - daily_time.time()
        business_values(桌面凭据剩余秒数=max(0, int(seconds_left)))
        if seconds_left <= 86400:
            raise ValueError('桌面访问凭据已过期或将在一天内到期，请重新登录后更新凭据')
    refresh = cred.get('refresh')
    if not refresh:
        try:
            expires = int(cred.get('expires'))
        except (ValueError, TypeError):
            return
        if expires > 10 ** 11:
            expires /= 1000
        if not dry and expires <= time.time():
            raise ValueError('短效令牌已过期，请更新本人凭据')
        return
    if dry:
        return
    body = daily_post(REFRESH_URL, {
        'X-Refresh-Token': refresh,
        'X-Auth-Refresh-Source': 'plugin',
        'X-Domain': 'copilot.tencent.com',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'User-Agent': 'WorkBuddy-Checkin-Script/2.1',
    })
    data = body.get('data')
    token = data.get('accessToken') if isinstance(data, dict) else None
    if (not daily_code_ok(body) or not isinstance(token, str) or not token or token.startswith('{')
            or any(not ch.isascii() or ch.isspace() or not ch.isprintable() for ch in token)):
        raise ValueError('令牌续期缺少已核验的访问令牌')
    daily_SECRETS.append(token)
    rotated = data.get('refreshToken')
    if isinstance(rotated, str) and rotated:
        daily_SECRETS.append(rotated)
    cred['rotated'] = bool(isinstance(rotated, str) and rotated and rotated != refresh)
    cred['token'] = token
    daily_log('✅ 长效令牌兑换成功，本轮在内存中使用新访问令牌')
    if cred['rotated']:
        daily_log('⚠️ 服务端返回轮换后的长效令牌；需要持续保存轮换结果时，请使用维护版私有缓存入口')

def daily_activity_balance(*responses):
    keys = ('total_credits', 'total_credit', 'total_credit_balance', 'credits',
            'total_points', 'points_balance', 'credit_balance', 'balance',
            'remain_credit', 'remain_credits', 'remain', 'score', 'integral',
            'totalCredits', 'totalCredit', 'pointsBalance', 'balanceCredit')
    for response in responses:
        # 状态和领取响应已将官方 data 字段合入顶层，另支持 result 包装。
        wrapped = response.get('result')
        for data in (response, wrapped):
            if isinstance(data, dict):
                balance = daily_number(*(data.get(key) for key in keys))
                if balance != '-':
                    return balance
    return None

def daily_account_run(cred, index, dry, host=None, check_only=False, diagnose=False, source_output=False):
    started = daily_time.monotonic()
    steps = ('查询签到状态（双接口兜底）', '领取每日积分', '刷新活动及积分', '查询账户余额')
    checks_credentials = host is not None or 'desktop_expiry' in cred or 'expires' in cred
    if checks_credentials:
        steps = ('检查凭据及按需兑换访问令牌',) + steps
    counts = dict(total=len(steps), success=0, already=0, skipped=0, failed=0)
    status = None
    sign_data = {}
    activity = {}
    balance = None
    failed = False
    headers = daily__headers(cred)
    claim = daily_SIGN_URL if host is None else host + daily_SIGN_URL[len(daily_HOST):]
    wallet = daily_BALANCE_URL if host is None else host + daily_BALANCE_URL[len(daily_HOST):]
    action = 'failed'
    for stage, name in enumerate(steps, 1):
        step = stage - int(checks_credentials)
        tick = daily_time.monotonic()
        TASK_RESULTS.begin(index, name)
        daily_log(f'账号 {index} 阶段 {stage}/{len(steps)}：{name}')
        outcome = 'success'
        try:
            if step == 0:
                daily_compat_authenticate(cred, dry)
                if not dry:
                    headers = daily__headers(cred)
                else:
                    daily_log('⏭️ 断网预演：仅检查凭据配置')
                    outcome = 'skipped'
            elif dry:
                outcome = 'skipped'
                daily_log('⏭️ 断网预演：检查参数和执行计划，不发起 HTTP，不领取积分')
            elif failed:
                outcome = 'skipped'
                daily_log('⏭️ 前置核验未通过')
            elif step == 1:
                status = daily_probe(headers, host)
                if status is None:
                    raise ValueError('状态不可用，停止领取')
                business_values(今日已签=daily_checked(status), 活动开放=status.get('active'),
                                累计积分=status.get('total_credits'))
                if host is not None:
                    show_checkin_panel(dict(status, today_checked_in=daily_checked(status)))
            elif step == 2:
                if check_only:
                    activity = status
                    action = 'skip_check_only'
                    outcome = 'skipped'
                    daily_log('⏭️ 只读模式，跳过领取')
                elif status is not None and daily_checked(status) is True:
                    sign_data = status
                    activity = status
                    action = 'skip_already_signed'
                    outcome = 'already'
                    daily_log('☑️ 今天已签到过（官方状态已核验）')
                elif status is None:
                    raise ValueError('缺少已核验的签到状态，停止领取')
                elif status.get('active') is False:
                    activity = status
                    action = 'skip_inactive'
                    outcome = 'skipped'
                    business_result('官方活动已关闭，停止领取')
                elif status.get('active') is not True or daily_checked(status) is not False:
                    raise ValueError('活动状态未知，停止领取')
                else:
                    body = daily_post(claim, headers, allow_already=host is not None)
                    data = body.get('data')
                    already = host is not None and daily_already(body)
                    accepted = daily_code_ok(body) and isinstance(data, dict)
                    if host is not None and not already:
                        accepted = daily_compat_code_ok(body)
                        if accepted:
                            daily_identity(body)
                            data = dict(body, **data) if isinstance(data, dict) else body.copy()
                    if not (accepted or already):
                        raise ValueError('签到业务码非零或缺少 data')
                    if not already:
                        daily_identity(data)
                    explicit = None if already else data.get('success')
                    if explicit is False or (explicit is not None and explicit is not True):
                        raise ValueError('签到未返回明确成功状态')
                    verification = daily_probe(headers, host)
                    if verification is None or daily_checked(verification) is not True:
                        raise ValueError('签到无法通过今日状态回读核验')
                    activity = verification
                    sign_data = {} if already else data
                    action = 'skip_already_signed' if already else 'clicked'
                    outcome = 'already' if already else 'success'
                    business_values(今日已签=True, 本次积分=daily_number(sign_data.get('credit')),
                                    累计积分=activity.get('total_credits'))
                    daily_log('☑️ 今日已签到（回读已核验）' if already else '✅ 签到完成（业务成功已核验）')
            elif step == 3:
                if not activity:
                    activity = daily_probe(headers, host) or {}
                if not activity:
                    outcome = 'skipped'
                    daily_log('⚠️ 活动信息暂不可用')
                else:
                    business_values(今日积分=activity.get('today_credit'), 累计积分=activity.get('total_credits'),
                                    连签天数=activity.get('streak_days'))
                    daily_log('✅ 活动与积分字段已读取')
            elif diagnose:
                outcome = 'skipped'
                daily_log('⏭️ 凭据和状态自检仅验证签到接口')
            else:
                body = daily_post(wallet, headers, readonly=True)
                data = body.get('data')
                if not daily_code_ok(body) or not isinstance(data, dict):
                    raise ValueError('余额业务码非零或缺少 data')
                response = data.get('Response')
                if not isinstance(response, dict) or response.get('Error'):
                    raise ValueError('余额响应结构异常或包含错误')
                detail = response.get('Data')
                if not isinstance(detail, dict):
                    raise ValueError('余额响应缺少 Data')
                daily_identity(data)
                balance = daily_number(detail.get('TotalDosage'))
                if balance == '-':
                    raise ValueError('余额缺少有效数值')
                business_values(当前余额=balance)
                daily_log(f'✅ 当前余额：{balance} 积分')
        except (ValueError, OSError, TypeError) as exc:
            if step in (0, 1, 2):
                outcome = 'failed'
                failed = True
                if isinstance(exc, ValueError) and str(exc) in (
                        '桌面访问凭据已过期或将在一天内到期，请重新登录后更新凭据',
                        '短效令牌已过期，请更新本人凭据', '令牌续期缺少已核验的访问令牌',
                        '官方拒绝访问或限流，请核对凭据和官方状态', '活动状态未知，停止领取'):
                    business_result(str(exc))
                else:
                    daily_log('❌ 凭据、活动或签到结果未通过核验')
            else:
                outcome = 'skipped'
                daily_log('⚠️ 辅助查询失败，结果标为不可用')
        TASK_RESULTS.record(outcome)
        counts[outcome] += 1
        icon, label = {'success': ('✅', '成功'), 'already': ('☑️', '已完成'),
                       'skipped': ('⏭️', '跳过'), 'failed': ('❌', '失败')}[outcome]
        daily_log(f'{icon} 阶段 {stage}/{len(steps)}：{label}，耗时 {daily_time.monotonic() - tick:.2f} 秒')
    today = daily_number(activity.get('today_credit'), activity.get('todayCredit'), activity.get('daily_credit'), sign_data.get('credit'), sign_data.get('today_credit'))
    total = daily_number(activity.get('total_credits'), activity.get('totalCredits'), activity.get('total_credit'))
    streak = daily_number(sign_data.get('streak_days'), sign_data.get('streakDays'), activity.get('streak_days'), activity.get('streakDays'))
    act = daily_safe_text(activity.get('activity_name') or '-')
    account_status = ('failed' if failed else 'dry-run' if dry else 'already' if counts['already']
                      else 'skipped' if action == 'skip_inactive' else 'success')
    result = dict(status=account_status, success=account_status in ('success', 'already'), today_credit=today, total_credits=total, balance=daily_number(balance), streak_days=streak, activity_name=act)
    if host is not None:
        activity_balance = daily_activity_balance(sign_data, activity)
        if activity_balance is not None:
            daily_log(f'签到活动积分字段：{activity_balance}')
        points = daily_number(*(sign_data.get(key) for key in ('credit', 'daily_credit', 'today_credit')))
        checkin_result = {
            'status': 'dry-run' if dry else 'error' if failed else 'ok',
            'action': None if dry else action,
            'points': None if points == '-' or action != 'clicked' else points,
            'balance': activity_balance,
            'msg': '断网预演' if dry else '核验失败' if failed else '核验通过',
            'detail': {'today_signed': daily_checked(activity), 'streak_days': None if streak == '-' else streak,
                       'account_balance': balance, 'rt_rotated': cred.get('rotated', False)},
        }
        if source_output:
            result = checkin_result
        else:
            result['checkin'] = checkin_result
    daily_log(f'本次获得：{today} 积分；累计获得：{total} 积分；连续天数：{streak} 天；当前活动：{act}')
    _ql_log_print('---')
    _ql_log_print(daily_json.dumps(result, ensure_ascii=False))
    daily_log(f"账号 {index} 统计：总任务 {len(steps)}，成功 {counts['success']}，已完成 {counts['already']}，跳过 {counts['skipped']}，失败 {counts['failed']}，耗时 {daily_time.monotonic() - started:.2f} 秒")
    return account_status, counts

_DAILY_CREDITS_LOCK = daily_Path.home() / '.workbuddy' / 'daily-credits.lock'
_DAILY_CREDITS_LOCK_STALE_SECONDS = 15 * 60


def daily_acquire_credits_lock():
    _DAILY_CREDITS_LOCK.parent.mkdir(parents=True, exist_ok=True)
    if _DAILY_CREDITS_LOCK.exists():
        try:
            age = daily_time.time() - _DAILY_CREDITS_LOCK.stat().st_mtime
        except OSError:
            age = 0
        if age > _DAILY_CREDITS_LOCK_STALE_SECONDS:
            try:
                _DAILY_CREDITS_LOCK.unlink()
            except OSError:
                pass
    try:
        fd = daily_os.open(str(_DAILY_CREDITS_LOCK), daily_os.O_CREAT | daily_os.O_EXCL | daily_os.O_WRONLY)
    except FileExistsError:
        return None, True
    return fd, False


def daily_release_credits_lock(fd):
    if fd is None:
        return
    try:
        daily_os.close(fd)
    except OSError:
        pass
    try:
        _DAILY_CREDITS_LOCK.unlink()
    except OSError:
        pass


def daily_run():
    started = daily_time.monotonic()
    dry = any((daily_os.getenv(key, '').strip().lower() in daily_TRUE for key in ('WB_DAILY_CHECKIN_DRY_RUN', 'WORKBUDDY_DRY_RUN')))
    daily_log(f"开始时间：{daily_datetime.now():%Y-%m-%d %H:%M:%S}；模式：{('断网预演' if dry else '正式运行')}")
    parser = daily_argparse.ArgumentParser(description=daily_TITLE)
    parser.add_argument('--daily-checkin', action='store_true', help='独立每日积分入口')
    parser.add_argument('--token', help='兼容令牌输入；多账号推荐环境变量每行一个账号')
    parser.add_argument('--check-only', action='store_true', help='只读查询签到状态和余额')
    parser.add_argument('--diagnose', action='store_true', help='自检凭据及官方签到状态；不领取积分')
    parser.add_argument('--no-notify', action='store_true', help='关闭青龙通知')
    parser.exit = lambda status=0, message=None: (_ for _ in ()).throw(ValueError('命令行参数错误'))
    parser.error = lambda message: (_ for _ in ()).throw(ValueError('命令行参数错误'))
    rows = []
    from_local_file = False
    config_error = False
    started_config = daily_time.monotonic()
    no_notify = '--no-notify' in sys.argv[1:]
    try:
        args = parser.parse_args()
        check_only = args.check_only or args.diagnose
        source_output = check_only
        host = daily_compat_base() if check_only else None
        if not dry:
            daily_log('执行方式：' + ('凭据及状态自检' if args.diagnose else '只读查询' if check_only else '查询后按需领取'))
        raw = args.token or daily_os.getenv('WB_DAILY_CHECKIN_TOKEN', '').strip()
        rows = [line.strip() for line in raw.splitlines() if line.strip()]
        if not rows and (args.daily_checkin or check_only or os.getenv('WB_REFRESH_TOKEN', '').strip()):
            for name in ('WB_REFRESH_TOKEN', 'WB_ACCESS_TOKEN', 'WORKBUDDY_ACCESS_TOKEN', 'WORKBUDDY_TOKEN'):
                tokens = [line.strip() for line in os.getenv(name, '').splitlines() if line.strip()]
                if not tokens:
                    continue
                if name == 'WB_REFRESH_TOKEN':
                    rows = [daily_json.dumps({'refreshToken': token}) for token in tokens]
                else:
                    expiry = os.getenv('WB_EXPIRES_AT', '').strip()
                    shared_uid = os.getenv('WB_USER_ID' if name == 'WB_ACCESS_TOKEN' else
                                           'WORKBUDDY_UID', '').strip() if name != 'WORKBUDDY_TOKEN' else ''
                    if (expiry or shared_uid) and len(tokens) != 1:
                        raise ValueError('配套旧变量仅用于单账号；多个账号请逐行设置 uid 和 expiresAt')
                    for token in tokens:
                        uid = shared_uid
                        if name == 'WB_ACCESS_TOKEN' and not token.lower().startswith('bearer '):
                            first, sep, tail = token.partition(':')
                            if sep:
                                uid, token = first, tail
                        rows.append(daily_json.dumps({'token': token, 'uid': uid, 'expiresAt': expiry}))
                host = daily_compat_base()
                source_output = True
                break
        if not rows and (not dry):
            try:
                session_data = daily_local_login()
                rows = [session_data]
                from_local_file = True
                host = daily_host_from_desktop(session_data)
            except (ValueError, OSError):
                raise ValueError('请设置 WB_DAILY_CHECKIN_TOKEN；本机兼容登录文件不可用') from None
        if not rows:
            raise ValueError('请设置 WB_DAILY_CHECKIN_TOKEN，每行一个账号')
    except (ValueError, OSError):
        daily_log(f'❌ 配置错误：检查凭据、官方域名或命令行参数；耗时 {daily_time.monotonic() - started_config:.2f} 秒')
        config_error = True
    accounts = []
    scopes = {}
    if not config_error:
        for line in rows:
            try:
                cred = daily_credentials(line, from_local_file=from_local_file)
                account_host = host
                if not from_local_file and 'desktop_expiry' in cred:
                    account_host = daily_compat_base(default=BASE)
                elif 'refresh' in cred or 'expires' in cred:
                    account_host = daily_compat_base()
            except (ValueError, OSError, RecursionError):
                accounts.append((None, None))
                continue
            scope = (account_host or daily_HOST, *(cred.get(field) or '' for field in
                     ('token', 'refresh', 'uid', 'org', 'domain')))
            if scope in scopes:
                existing = scopes[scope]
                for field in ('desktop_expiry', 'expires'):
                    if field not in existing and field in cred:
                        existing[field] = cred[field]
                if 'desktop_expiry' in cred:
                    existing['desktop_expiry'] = min(existing['desktop_expiry'], cred['desktop_expiry'])
                continue
            scopes[scope] = cred
            accounts.append((cred, account_host))
    daily_log(f'账号数量：{len(accounts)}')
    outcomes = dict.fromkeys(('success', 'already', 'skipped', 'failed', 'dryRunPassed'), 0)
    totals = dict(total=0, success=0, already=0, skipped=0, failed=0)
    daily_SECRETS[:] = list(dict.fromkeys(daily_SECRETS))
    lock_fd = None
    try:
        if not config_error and not dry and not (args.check_only or args.diagnose):
            lock_fd, lock_busy = daily_acquire_credits_lock()
            if lock_busy:
                daily_log('⏭️ 另一个每日积分领取进程正在运行，本轮跳过领取副作用')
                for index in range(1, len(accounts) + 1):
                    outcomes['skipped'] += 1
                    totals['total'] += 1
                    totals['skipped'] += 1
                state = 'skipped'
                code = 0
                summary = dict(status=state, accounts=len(accounts), success=0, failed=0, subtasks=totals,
                               mode='live', exitCode=code, dailyAccountOutcomes=outcomes, concurrentSkip=True)
                summary['notification'] = TASK_RESULTS.attach(summary, False, daily_TITLE, disabled=no_notify,
                                                              default_listed=False, selectors=NOTIFY_DAILY)
                delivery = summary['notification']
                summary['notification'] = {
                    '已发送': 'sent', '断网预演已模拟': 'dry-run', '已关闭': 'disabled',
                    '未被通知清单选中': 'disabled', '通知开关无效，已跳过': 'disabled',
                }.get(delivery, 'unavailable')
                summary['elapsedSeconds'] = round(daily_time.monotonic() - started, 2)
                _ql_log_print('TASK_SUMMARY=' + daily_json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
                print(TASK_RESULTS.footer, flush=True)
                return code
        for index, (cred, account_host) in enumerate(accounts, 1):
            account_start = daily_time.monotonic()
            daily_log(f'账号 {index}/{len(accounts)} 开始')
            try:
                if cred is None:
                    raise ValueError('凭据格式无效')
                status, counts = daily_account_run(cred, index, dry, account_host, check_only, args.diagnose, source_output)
                outcomes['dryRunPassed' if status == 'dry-run' else status] += 1
                for key in totals:
                    totals[key] += counts[key]
            except Exception:
                TASK_RESULTS.begin(index, '检查凭据及按需兑换访问令牌')
                TASK_RESULTS.record('failed')
                outcomes['failed'] += 1
                totals['total'] += 1
                totals['failed'] += 1
                daily_log(f'❌ 账号 {index} 阶段 1（凭据检查）或执行失败，详细输入已隐藏')
                daily_log(f'账号 {index} 统计：总任务 1，成功 0，已完成 0，跳过 0，失败 1，耗时 {daily_time.monotonic() - account_start:.2f} 秒')
    finally:
        daily_release_credits_lock(lock_fd)
    bad = outcomes['failed']
    good = outcomes['success'] + outcomes['already']
    code = 1 if config_error or bad else 0
    state = ('configuration-error' if config_error else 'partial-failure' if bad and (good or outcomes['dryRunPassed'])
             else 'failure' if bad else 'dry-run' if dry else 'success' if outcomes['success']
             else 'already-complete' if outcomes['already'] else 'skipped')
    summary = dict(status=state, accounts=len(accounts), success=good, failed=bad, subtasks=totals,
                   mode='dry-run' if dry else 'live', exitCode=code, dailyAccountOutcomes=outcomes)
    summary['notification'] = TASK_RESULTS.attach(summary, dry, daily_TITLE, disabled=no_notify,
                                                  default_listed=False, selectors=NOTIFY_DAILY)
    delivery = summary['notification']
    summary['notification'] = {
        '已发送': 'sent', '断网预演已模拟': 'dry-run', '已关闭': 'disabled',
        '未被通知清单选中': 'disabled', '通知开关无效，已跳过': 'disabled',
    }.get(delivery, 'unavailable')
    summary['elapsedSeconds'] = round(daily_time.monotonic() - started, 2)
    _ql_log_print('TASK_SUMMARY=' + daily_json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(TASK_RESULTS.footer, flush=True)
    return code


def selected_main():
    args = sys.argv[1:]
    original_credentials = any(os.getenv(name, '').strip() for name in
        ('WORKBUDDY_REFRESH_TOKEN', 'WB_ACCESS_TOKEN', 'WB_ACCESS_TOKENS',
         'WORKBUDDY_INTL_TOKENS', 'WORKBUDDY_TOKEN', 'BUDDY_COOKIE'))
    daily_only = (not args and bool(os.getenv('WB_DAILY_CHECKIN_TOKEN', '').strip())
                  and not original_credentials)
    refresh_only = (
        bool(os.getenv('WB_REFRESH_TOKEN', '').strip())
        and not original_credentials
        and not os.getenv('WORKBUDDY_ACCESS_TOKEN', '').strip()
        and (not os.getenv('WORKBUDDY_ACCOUNTS', '').strip() or signin_legacy_accounts())
        and all(arg in ('--check-only', '--no-notify') for arg in args)
    )
    if ('--daily-checkin' in args or '--diagnose' in args or '--token' in args
            or any(arg.startswith('--token=') for arg in args) or daily_only or refresh_only):
        return daily_run()
    cookie_only = (not args and bool(os.getenv('BUDDY_COOKIE', '').strip()) and
                   not any(os.getenv(name, '').strip() for name in
                           ('WORKBUDDY_REFRESH_TOKEN', 'WB_ACCESS_TOKEN', 'WB_ACCESS_TOKENS',
                            'WORKBUDDY_INTL_TOKENS', 'WORKBUDDY_TOKEN')))
    if '--buddy-cookie' in args or '--check' in args or cookie_only:
        return buddy_cookie_main()
    return intl_main() if '--intl' in args else main()



def local_daily_main():
    #!/usr/bin/env python3
    # -*- coding: utf-8 -*-
    # 原签到调度 30 9 * * * 仍可由青龙独立配置。
    # 合并来源：suows/workbuddy-auto-checkin scripts/checkin.py，MIT。
    # 合并来源：JackieZheng/xueren-workbuddy-checkin scripts/workbuddy_checkin.py，MIT。
    # SPDX-License-Identifier: MIT
    # 来源：Peng-Can/local-daily-checkin，checkin.py，MIT。
    'WorkBuddy 每日签到，Python 标准库独立实现。\n\nWORKBUDDY_ACCOUNTS：每个非空行一个账号，格式 uid|accessToken，仅分割首个 |。\n在本人 WorkBuddy 已登录会话的开发者工具 Network 中查看签到状态请求，\n复制 X-User-Id 和 Authorization 中 Bearer 后的值；不要分享请求或凭据。\n兼容单账号 WORKBUDDY_ACCESS_TOKEN + WORKBUDDY_UID；优先使用合并变量。\n默认执行 run；status 仅查询；--json 保留逐账号 JSON 输出。\nWORKBUDDY_DRY_RUN=1 完全断网预演。调度由青龙负责，沿用维护版本发布计划每日 10:38，亦兼容原每日 09:30。\n--status 等价于 status；--verify-wallet 显式启用真实余额与本次资源包增长核验。\n该开关在 status 模式只读余额，run 模式领取后确认增长，余额读取失败即失败。\ncredits（或 --expire）只读查询逐笔积分到期；--expiring-days N 筛选临期，--html 输出安全 HTML。\n该入口按上游依次查询资源汇总及付费、免费发放记录，时间统一为北京时间。\n余额快照仅保留在内存中。成长、补登、兑换和模型对话由已有维护脚本提供。\n不扫描进程、不读客户端文件、不安装自启动、不改代理、不落盘凭据。\n\nMIT License\nPermission is hereby granted, free of charge, to any person obtaining a copy\nof this software and associated documentation files (the "Software"), to deal\nin the Software without restriction, including without limitation the rights\nto use, copy, modify, merge, publish, distribute, sublicense, and/or sell\ncopies of the Software, and to permit persons to whom the Software is\nfurnished to do so, subject to the following conditions:\nThe above copyright notice and this permission notice shall be included in\nall copies or substantial portions of the Software.\nTHE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR\nIMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,\nFITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE\nAUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER\nLIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,\nOUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN\nTHE SOFTWARE.\n'

    import argparse
    import json
    import hashlib
    import html
    import math
    from typing import Any
    import os
    from pathlib import Path
    import re
    import sys
    import time
    import urllib.error
    import urllib.request
    from datetime import datetime, timezone, timedelta

    TITLE = 'WorkBuddy 国内版日常维护 · 每日签到与积分明细'
    CATALOG_ID = '132c582ed57df40f'
    BASES = ('https://www.codebuddy.cn/v2/billing/meter/',
             'https://copilot.tencent.com/v2/billing/meter/')
    WALLET_PAGE_SIZE = 100
    TRUE = {'1', 'true', 'yes', 'on'}
    FALSE = {'0', 'false', 'no', 'off'}


    class TaskError(Exception):
        def __init__(self, message, retryable=False, fallback=False):
            super().__init__(message)
            self.retryable = retryable
            self.fallback = fallback


    def log(message):
        _ql_log_print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


    def field(data, *names):
        for name in names:
            if name in data:
                return data[name]
        return None


    def describe(payload):
        if not isinstance(payload, dict):
            raise TaskError('接口结构异常')
        code = field(payload, 'code', 'Code', 'retcode')
        if type(code) not in (int, str) or code not in (0, '0', 200, '200', 10001, '10001'):
            raise TaskError('业务状态失败或缺少明确成功码')
        data = payload.get('data', payload)
        if not isinstance(data, dict):
            raise TaskError('业务数据结构异常')
        checked = field(data, 'today_checked_in', 'todayCheckedIn', 'today_checked')
        if type(checked) is bool:
            pass
        elif type(checked) in (str, int) and checked in (0, 1, '0', '1', 'true', 'false'):
            checked = checked in (1, '1', 'true')
        else:
            checked = None
        def integer(*names):
            value = field(data, *names)
            return value if type(value) is int else None
        return {
            'code': code, 'checked_in': checked,
            'reward': integer('today_credit', 'credit', 'points', 'reward', 'amount', 'credits', 'todayCredit', 'daily_credit'),
            'streak_days': integer('streak_days', 'streakDays', 'continuousDays'),
            'total_credits': integer('total_credits', 'totalCredits', 'total_credit', 'accumulated_credit'),
            'streak_bonus': integer('streak_bonus_credit', 'streakBonusCredit'),
            'checked_dates': [v for v in (field(data, 'checkin_dates', 'checkinDates') or [])
                              if isinstance(v, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', v)]
                             if isinstance(field(data, 'checkin_dates', 'checkinDates'), list) else [],
            'active': field(data, 'active'),
            'identity': field(data, 'nickname', 'username', 'displayName', 'display_name', 'uid'),
        }


    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            # 不允许重定向把凭据带往另一个入口。
            return None


    class ApiClient:
        def __init__(self, uid, token, timeout):
            self.uid, self.token, self.timeout = uid, token, timeout
            self.base = BASES[0]
            self.opener = urllib.request.build_opener(NoRedirect())

        def request(self, action, base, payload=None):
            request = urllib.request.Request(base + action,
                data=json.dumps({} if payload is None else payload).encode('utf-8'),
                method='POST', headers={
                    'Authorization': 'Bearer ' + self.token, 'X-User-Id': self.uid,
                    'Content-Type': 'application/json', 'Accept': 'application/json',
                    'User-Agent': 'WorkBuddy-LocalCheckin/1.0.0',
                })
            try:
                with self.opener.open(request, timeout=self.timeout) as response:
                    if response.status != 200:
                        raise TaskError('HTTP 状态异常')
                    raw = response.read(1048577)
                    if len(raw) > 1048576:
                        raise TaskError('响应超过大小限制')
                    body = json.loads(raw)
            except urllib.error.HTTPError as exc:
                code = exc.code
                exc.close()
                retryable = code in (408, 500, 502, 503, 504)
                raise TaskError(f'HTTP {code} 请求失败', retryable,
                                retryable or code in (404, 405)) from None
            except (urllib.error.URLError, TimeoutError, OSError):
                raise TaskError('网络连接失败或超时', True, True) from None
            except (ValueError, UnicodeError):
                raise TaskError('接口未返回有效 JSON', fallback=True) from None
            if not isinstance(body, dict):
                raise TaskError('接口结构异常', fallback=True)
            return body

        def post(self, action):
            return describe(self.request(action, self.base))

        def status(self, attempts):
            for attempt in range(attempts):
                last_error = None
                for base in BASES:
                    for path in ('checkin-activity-status', 'checkin-status'):
                        try:
                            info = describe(self.request(path, base))
                            if info['code'] in (10001, '10001') or info['checked_in'] is None:
                                raise TaskError('状态接口缺少有效的今日签到状态', fallback=True)
                            self.base = base
                            return info
                        except TaskError as exc:
                            if not exc.fallback:
                                raise
                            # 保留本轮临时错误，以便在全部只读入口失败时有限重试。
                            if last_error is None or exc.retryable:
                                last_error = exc
                if not last_error.retryable or attempt + 1 == attempts:
                    raise last_error
                delay = (5, 15, 45)[attempt]
                log(f'状态查询临时失败，{delay} 秒后重试（{attempt + 1}/{attempts}）')
                time.sleep(delay)

        def wallet(self):
            payload = {'PageNumber': 1, 'PageSize': WALLET_PAGE_SIZE,
                       'ProductCode': 'p_tcaca', 'Status': [0, 3], 'OnlyValidPeriod': True}
            for base in BASES:
                try:
                    body = self.request('get-user-resource', base, payload)
                    code = body.get('code')
                    if type(code) not in (str, int) or code not in (0, '0', 200, '200'):
                        raise TaskError('余额接口缺少明确成功码或业务失败')
                    return parse_wallet_body(body)
                except TaskError as exc:
                    if not exc.fallback or base == BASES[-1]:
                        raise



        def credit_packages(self):
            # 上游逐笔接口位于根路径，不能复用余额接口的 /v2 前缀。
            roots = tuple(base.replace('/v2/billing/', '/billing/') for base in BASES)
            for base in roots:
                try:
                    return read_credit_packages(self, base)
                except TaskError as exc:
                    if not exc.fallback or base == roots[-1]:
                        raise


    def add_credit(left: 'int | float', right: 'int | float') -> 'int | float':
        total = left + right
        if isinstance(total, float) and total.is_integer():
            return int(total)
        return total


    def sub_credit(after: 'int | float', before: 'int | float') -> 'int | float':
        return add_credit(after, -before)


    def _walk_path(body: 'dict[str, Any]', path: 'tuple[str, ...]') -> 'tuple[Any, dict[str, Any] | None]':
        node: 'Any' = body
        parent: 'dict[str, Any] | None' = None
        for key in path:
            if not isinstance(node, dict) or key not in node:
                return None, None
            parent = node
            node = node[key]
        return node, parent


    def extract_wallet_accounts(body: 'dict[str, Any]') -> 'tuple[list[Any] | None, int | float | None]':
        paths = (
            ("data", "Response", "Data", "Accounts"),
            ("data", "data", "Response", "Data", "Accounts"),
            ("Response", "Data", "Accounts"),
            ("data", "resources"),
            ("data", "data", "resources"),
            ("resources",),
        )
        for path in paths:
            node, parent = _walk_path(body, path)
            if not isinstance(node, list):
                continue
            total_count = None
            if isinstance(parent, dict):
                total_count = credit_number(
                    parent.get("TotalCount") if parent.get("TotalCount") is not None else parent.get("totalCount")
                )
            return node, total_count
        return None, None


    def parse_wallet_body(body: 'dict[str, Any]') -> 'dict[str, Any]':
        """把 get-user-resource 的有效资源包剩余额度加总。用过的包（Status=3）不算进当前总额。"""
        accounts, total_count = extract_wallet_accounts(body)
        if accounts is None:
            raise TaskError(
                "get-user-resource 响应里没有资源包列表，不能把签到接口的本期累计当成账户总额",
                False,
            )
        if len(accounts) >= WALLET_PAGE_SIZE and (total_count is None or total_count > len(accounts)):
            raise TaskError(
                "真实余额资源包超过一页，没有把残缺合计当成当前总额",
                False,
            )
        total: 'int | float' = 0
        packages = 0
        items: 'list[dict[str, Any]]' = []
        for item in accounts:
            if not isinstance(item, dict):
                raise TaskError("真实余额的资源包格式无效", False)
            status = credit_number(item.get("Status") if item.get("Status") is not None else item.get("status"))
            if status not in (None, 0):
                continue
            size = credit_number(
                item.get("CycleCapacitySizePrecise")
                if item.get("CycleCapacitySizePrecise") is not None
                else item.get("CycleCapacitySize")
                if item.get("CycleCapacitySize") is not None
                else item.get("CapacitySizePrecise")
                if item.get("CapacitySizePrecise") is not None
                else item.get("CapacitySize")
                if item.get("CapacitySize") is not None
                else item.get("total")
                if item.get("total") is not None
                else item.get("limitNum")
                if item.get("limitNum") is not None
                else item.get("limit_num")
            )
            remain = credit_number(
                item.get("CycleCapacityRemainPrecise")
                if item.get("CycleCapacityRemainPrecise") is not None
                else item.get("CycleCapacityRemain")
                if item.get("CycleCapacityRemain") is not None
                else item.get("CapacityRemainPrecise")
                if item.get("CapacityRemainPrecise") is not None
                else item.get("CapacityRemain")
                if item.get("CapacityRemain") is not None
                else item.get("remaining")
                if item.get("remaining") is not None
                else item.get("remain")
            )
            if size is None or remain is None or size < 0 or remain < 0:
                raise TaskError(
                    "真实余额里有无法使用的资源包读数，没有用残缺合计当成当前总额",
                    False,
                )
            total = add_credit(total, remain)
            packages += 1
            items.append(_package_view(item, size, remain))
        return {"total": total, "packages": packages, "items": items}


    def _short_hash(*parts: str) -> 'str':
        digest = hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()
        return digest[:16]


    def _first_text(item: 'dict[str, Any]', *fields: str) -> 'str':
        for field in fields:
            value = item.get(field)
            if isinstance(value, str) and value.strip():
                return value.strip()
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return str(value)
        return ""


    def _norm_time(value: 'str') -> 'str':
        text = value.strip().replace("T", " ")
        if "." in text:
            text = text.split(".", 1)[0]
        if text.endswith("Z"):
            text = text[:-1]
        return text


    def _package_view(item: 'dict[str, Any]', size: 'int | float', remain: 'int | float') -> 'dict[str, Any]':
        """资源包只留比对用的键和额度。账号类原始编号只做哈希，不进账本。"""
        identity = ""
        for field in ("ResourceId", "resourceId", "PkgId", "PackageId", "packageId", "DealName", "dealName"):
            identity = _first_text(item, field)
            if identity:
                key = "id:" + _short_hash(field, identity)
                break
        else:
            for field in ("AccountId", "accountId"):
                identity = _first_text(item, field)
                if identity:
                    key = "acct:" + _short_hash(identity)
                    break
            else:
                code = _first_text(item, "PackageCode", "packageCode", "package_code")
                start = _norm_time(
                    _first_text(item, "DeductionStartTime", "PackageStartTime", "CycleStartTime", "BeginTime")
                )
                end = _norm_time(
                    _first_text(
                        item,
                        "DeductionEndTime",
                        "PackageEndTime",
                        "ExpiredTime",
                        "CycleEndTime",
                    )
                )
                key = "pkg:" + _short_hash(code, start, end) if code or start or end else "anon"
        end = _norm_time(
            _first_text(
                item,
                "DeductionEndTime",
                "PackageEndTime",
                "ExpiredTime",
                "CycleEndTime",
                "end",
            )
        )
        return {"key": key, "size": size, "remain": remain, "end": end}


    def _package_groups(items: 'list[dict[str, Any]]') -> 'dict[str, list[dict[str, Any]]]':
        grouped: 'dict[str, list[dict[str, Any]]]' = {}
        for item in items:
            if not isinstance(item, dict) or not item.get("key"):
                continue
            grouped.setdefault(str(item["key"]), []).append(item)
        for group in grouped.values():
            group.sort(key=lambda row: (credit_number(row.get("size")) or 0, credit_number(row.get("remain")) or 0, str(row.get("end") or "")))
        return grouped


    def _pair_package_delta(before: 'dict[str, Any]', after: 'dict[str, Any]') -> 'tuple[int | float, int | float]':
        """同一资源包上，新增额度算增长，缩掉或换期留下的剩余算失效，花掉的不算。"""
        before_size = credit_number(before.get("size")) or 0
        after_size = credit_number(after.get("size")) or 0
        before_remain = credit_number(before.get("remain")) or 0
        after_remain = credit_number(after.get("remain")) or 0
        before_end = str(before.get("end") or "")
        after_end = str(after.get("end") or "")
        if before_end and after_end and before_end != after_end:
            return after_size, before_remain
        growth: 'int | float' = 0
        expired: 'int | float' = 0
        if after_size > before_size:
            growth = sub_credit(after_size, before_size)
        elif after_size < before_size and before_remain > after_remain:
            shrink = sub_credit(before_size, after_size)
            remain_drop = sub_credit(before_remain, after_remain)
            expired = shrink if shrink < remain_drop else remain_drop
        return growth, expired


    def diff_packages(
        before_items: 'list[dict[str, Any]]',
        after_items: 'list[dict[str, Any]]',
    ) -> 'tuple[int | float, int | float]':
        """增长额是新出现或变大的额度。消失的剩余额度记为失效，不从增长额里扣掉。"""
        before_groups = _package_groups(before_items)
        after_groups = _package_groups(after_items)
        growth: 'int | float' = 0
        expired: 'int | float' = 0
        for key in set(before_groups) | set(after_groups):
            previous = before_groups.get(key, [])
            current = after_groups.get(key, [])
            paired = min(len(previous), len(current))
            for index in range(paired):
                gained, lapsed = _pair_package_delta(previous[index], current[index])
                growth = add_credit(growth, gained)
                expired = add_credit(expired, lapsed)
            for extra in current[paired:]:
                growth = add_credit(growth, credit_number(extra.get("size")) or 0)
            for missing in previous[paired:]:
                expired = add_credit(expired, credit_number(missing.get("remain")) or 0)
        return growth, expired



    BEIJING = timezone(timedelta(hours=8))


    def package_time(value):
        """官方无时区时间按北京时间解析，兼容秒、毫秒和 ISO 时间。"""
        number = credit_number(value)
        if number is not None:
            timestamp = number / 1000 if number > 100000000000 else number
            try:
                datetime.fromtimestamp(timestamp, BEIJING)
                return timestamp
            except (ValueError, OverflowError, OSError):
                return None
        if not isinstance(value, str) or not value.strip():
            return None
        try:
            parsed = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=BEIJING)
            return parsed.timestamp()
        except (ValueError, OverflowError, OSError):
            return None


    def format_package_time(value):
        return datetime.fromtimestamp(value, BEIJING).strftime('%Y-%m-%d %H:%M:%S') if value is not None else None


    def credit_data(body):
        if type(body.get('code')) not in (int, str) or body['code'] not in (0, '0'):
            raise TaskError('积分到期接口业务失败或缺少明确成功码')
        data = body.get('data')
        if not isinstance(data, dict):
            raise TaskError('积分到期接口缺少有效数据')
        return data


    def safe_credit_text(value, client):
        if not isinstance(value, str):
            return ''
        value = value.replace(client.token, '[凭据已隐藏]').replace(client.uid, '[账号字段已隐藏]')
        value = re.sub(r'(?i)bearer\s+\S+|eyJ[\w.=-]+|(?:\+?86)?1[3-9]\d{9}', '[敏感内容已隐藏]', value)
        return re.sub(r'[\x00-\x1f\x7f]', ' ', value)[:160]


    def read_credit_packages(client, base):
        data = credit_data(client.request('get-user-resource-summary', base))
        identity({'identity': field(data, 'nickname', 'username', 'displayName', 'display_name', 'uid')}, client.uid, client.token)
        packages = data.get('Packages')
        if not isinstance(packages, list):
            raise TaskError('资源汇总缺少包代码列表')
        codes = []
        for package in packages:
            if not isinstance(package, dict) or not isinstance(package.get('PackageCode'), str) or not package['PackageCode']:
                raise TaskError('资源包代码格式异常')
            if package['PackageCode'] not in codes:
                codes.append(package['PackageCode'])
        rows, seen = [], set()
        now = time.time()
        # 两类记录都读完才报告完整成功，分页有界，超限时失败闭合。
        for action in ('get-user-resource-paid-packages', 'get-user-resource-free-packages') if codes else ():
            endpoint_seen = set()
            for page in range(1, 51):
                payload = dict(PageNumber=page, PageSize=200, PackageCodes=codes,
                               Status=[0, 3], IsDisplayTotalInfo=True)
                data = credit_data(client.request(action, base, payload))
                accounts = data.get('Accounts')
                count = credit_number(data.get('TotalCount'))
                if not isinstance(accounts, list) or len(accounts) > 200:
                    raise TaskError('逐笔资源包列表无效')
                if count is not None and (count < 0 or count != int(count)):
                    raise TaskError('逐笔资源包总数无效')
                for item in accounts:
                    if not isinstance(item, dict):
                        raise TaskError('逐笔资源包结构异常')
                    key = tuple(_first_text(item, name) for name in ('AccountId', 'PackageCode', 'CycleStartTime'))
                    if not key[0] or not key[1]:
                        raise TaskError('逐笔资源包缺少去重标识')
                    if key in endpoint_seen:
                        raise TaskError('逐笔资源包分页重复，无法确认完整结果')
                    endpoint_seen.add(key)
                    if key in seen:
                        continue
                    seen.add(key)
                    remain = credit_number(field(item, 'CycleCapacityRemainPrecise', 'CycleCapacityRemain'))
                    total = credit_number(field(item, 'CycleCapacitySizePrecise', 'CycleCapacitySize'))
                    status = credit_number(item.get('Status'))
                    if remain is None or total is None or remain < 0 or total < 0 or status not in (0, 3):
                        raise TaskError('逐笔资源包额度或状态无效')
                    expiry = None
                    expiry_source = None
                    for name in ('DeductionEndTime', 'CycleEndTime', 'ExpiredTime'):
                        expiry = package_time(item.get(name))
                        if expiry is not None:
                            expiry_source = name
                            break
                    refresh = package_time(item.get('CycleEndTime'))
                    source = {}
                    for attribute in item.get('AccountAttributes') or []:
                        if isinstance(attribute, dict) and attribute.get('Key') in ('grantReason', 'grantSource'):
                            source[attribute['Key']] = safe_credit_text(attribute.get('Value'), client)
                    state = '已用完' if status == 3 or remain == 0 else '使用中' if remain < total else '未使用'
                    rows.append(dict(remain=remain, total=total, status=status, state=state,
                                     source=source.get('grantReason') or source.get('grantSource') or '未知来源',
                                     expire_ts=expiry, expire_at=format_package_time(expiry),
                                     expire_source=expiry_source, refresh_at=format_package_time(refresh),
                                     expire_kind='周期刷新' if refresh is not None and expiry is not None and refresh < expiry else '到期失效',
                                     days_left=math.floor((expiry - now) / 86400) if expiry is not None else None))
                received = (page - 1) * 200 + len(accounts)
                if count is not None and received > count:
                    raise TaskError('逐笔资源包总数与分页不一致')
                if len(accounts) < 200:
                    if count is not None and received < count:
                        raise TaskError('逐笔资源包分页不完整')
                    break
                if count is not None and received == count:
                    break
            else:
                raise TaskError('逐笔资源包超出分页上限')
        rows.sort(key=lambda row: (row['expire_ts'] is None, row['expire_ts'] or 0, -row['remain']))
        return rows


    def active_credit_rows(rows, now):
        return [row for row in rows if row['status'] == 0 and row['remain'] > 0
                and (row['expire_ts'] is None or row['expire_ts'] > now)]


    def credits_report(rows, days):
        live = active_credit_rows(rows, time.time())
        soon = [row for row in live if row['days_left'] is not None and 0 <= row['days_left'] <= days] if days is not None else []
        displayed = soon if days is not None else rows
        anchor = next((i for i, row in enumerate(displayed) if row['state'] == '使用中'), None)
        if anchor is None:
            anchor = next((i for i, row in enumerate(displayed) if row['state'] == '未使用'), 0)
        start, end = max(0, anchor - 10), min(len(displayed), anchor + 11)
        return dict(packages=rows, total_remaining=sum(row['remain'] for row in live),
                    expiring_days=days, expiring_soon=soon,
                    window=dict(records=displayed[start:end], anchor=anchor, start=start, end=end,
                                truncated=len(displayed) > end - start))


    def expiry_broadcast(records, now):
        today = datetime.fromtimestamp(now, BEIJING).date()
        ranking, unavailable = [], []
        for record in records:
            if record['status'] != 'success':
                unavailable.append(record['account'])
                continue
            active = active_credit_rows(record['credits']['packages'], now)
            dated = [(row['expire_ts'], row['remain']) for row in active if row['expire_ts'] is not None]
            earliest = min((timestamp for timestamp, _ in dated), default=None)
            expiry_date = datetime.fromtimestamp(earliest, BEIJING).date() if earliest is not None else None
            three_day_remaining = 0
            if expiry_date is not None:
                three_day_remaining = round(sum(
                    remaining for timestamp, remaining in dated
                    if (datetime.fromtimestamp(timestamp, BEIJING).date() - expiry_date).days <= 2
                ), 2)
            ranking.append(dict(
                account=record['account'], total_remaining=sum(row['remain'] for row in active),
                earliest_date=expiry_date.isoformat() if expiry_date else None,
                days_left=(expiry_date - today).days if expiry_date else None,
                earliest_remaining=sum(remaining for timestamp, remaining in dated if timestamp == earliest),
                use_by=(expiry_date - timedelta(days=1)).isoformat() if expiry_date else None,
                three_day_remaining=three_day_remaining,
            ))
        ranking.sort(key=lambda row: (row['earliest_date'] is None, row['earliest_date'] or '',
                                      -row['earliest_remaining'], -row['total_remaining'], row['account']))
        priority = next((row for row in ranking
                         if row['days_left'] is not None and row['days_left'] <= 7), None)
        preferred = sorted(
            (row for row in ranking if priority and row['earliest_date'] == priority['earliest_date']),
            key=lambda row: -row['three_day_remaining'],
        )
        near_expiry = [row for row in ranking if row['days_left'] is not None and row['days_left'] <= 2]
        lines = [f'积分到期播报（北京时间 {today}），已核验 {len(ranking)} 个账号，未取到 {len(unavailable)} 个']
        for position, row in enumerate(ranking, 1):
            line = f'第 {position} 名，账号 {row["account"]}，有效剩余 {row["total_remaining"]} 分'
            if row['earliest_date']:
                advice = '建议今天用完' if row['days_left'] <= 1 else f'建议 {row["use_by"]} 前用完'
                line += (f'，最早到期日 {row["earliest_date"]}，剩 {row["days_left"]} 天，'
                         f'该批 {row["earliest_remaining"]} 分，自该日起三天内到期 '
                         f'{row["three_day_remaining"]} 分，{advice}')
            elif row['total_remaining']:
                line += '，有效记录未标注到期日'
            lines.append(line)
        lines.extend(f'账号 {index} 积分查询失败' for index in unavailable)
        if near_expiry:
            labels = '、'.join(f'账号 {row["account"]}（{row["earliest_date"]}）' for row in near_expiry)
            lines.append(f'两天内有积分到期：{labels}')
        priority_accounts = [row['account'] for row in preferred]
        if priority_accounts:
            labels = '、'.join(f'账号 {index}' for index in priority_accounts)
            total = round(sum(row['three_day_remaining'] for row in preferred), 2)
            lines.append(f'七天内有积分到期，建议优先使用 {labels} 的临期积分。'
                         f'最早到期日 {priority["earliest_date"]}，自该日起三天内共 {total} 分到期')
        elif ranking:
            lines.append('已核验结果中，七天内没有已知到期的积分')
        return dict(ranking=ranking, unavailable_accounts=unavailable,
                    priority_account=priority['account'] if priority else None,
                    priority_accounts=priority_accounts,
                    expiring_within_two_days=[row['account'] for row in near_expiry]), lines


    def print_credits(report, as_html=False):
        rows = report['window']['records']
        log(f"积分到期查询完成，有效剩余 {report['total_remaining']}，记录 {len(report['packages'])}，展示 {len(rows)}")
        if as_html:
            cells = ''.join('<tr>' + ''.join('<td>' + html.escape(str(value)) + '</td>' for value in
                            (row['source'], row['state'], row['remain'], row['total'], row['expire_at'] or '未知', row['expire_kind'], row['refresh_at'] or '未知')) + '</tr>' for row in rows)
            _ql_log_print('<section><h2>积分到期明细（北京时间）</h2><table><thead><tr><th>获取方式</th><th>状态</th><th>剩余</th><th>总量</th><th>到期时间</th><th>类型</th><th>周期结束</th></tr></thead><tbody>' + cells + '</tbody></table></section>')
        else:
            for index, row in enumerate(rows, 1):
                started = time.monotonic()
                detail = (f"{row['source']}，{row['state']}，剩余 {row['remain']}/{row['total']}，"
                          f"到期 {row['expire_at'] or '未知'}，{row['expire_kind']}，周期结束 {row['refresh_at'] or '未知'}")
                log(f'✅ 积分明细 {index}/{len(rows)}，{detail}，耗时 {time.monotonic() - started:.2f} 秒')
                if index % 10 == 0 or index == len(rows):
                    log(f'积分明细进度：{index}/{len(rows)}')


    def identity(info, uid, token):
        value = info.get('identity')
        if not isinstance(value, (str, int)) or not str(value):
            return
        value = str(value)
        if token in value or re.search(r'(?i)bearer|eyJ|[\r\n\x00-\x1f]|(?:\+?86)?1[3-9]\d{9}', value):
            return
        log('官方账号身份：' + value)


    def stage(number, title, action=None):
        started = time.monotonic()
        log(f'阶段 {number}：{title}')
        if action is None:
            log(f'⏭️ 阶段 {number}：断网预演，耗时 {time.monotonic() - started:.2f} 秒')
            return
        try:
            result = action()
        except Exception:
            log(f'❌ 阶段 {number}：失败，耗时 {time.monotonic() - started:.2f} 秒')
            raise
        log(f'✅ 阶段 {number}：完成，耗时 {time.monotonic() - started:.2f} 秒')
        return result


    def account(index, line, mode, dry, timeout, attempts, verify_wallet=False, expiring_days=None,
                as_html=False, expiry_report=False):
        start = time.monotonic()
        record = dict(account=index, status='failed', action=mode, tasks=0, success=0,
                      alreadyComplete=0, skipped=0, failed=0, reward=0)
        def credentials():
            uid, delimiter, token = line.partition('|')
            uid, token = uid.strip(), token.strip()
            if not delimiter or not uid or not token or any(ord(c) < 32 or ord(c) == 127 for c in uid + token):
                raise TaskError('账号格式错误，需要 uid|accessToken')
            if len(uid) > 256 or len(token) > 32768:
                raise TaskError('凭据长度超出限制')
            return uid, token
        def execute(number, title, action):
            record['tasks'] += 1
            TASK_RESULTS.begin(index, title)
            value = stage(number, title, action)
            if title != '领取每日签到积分':
                TASK_RESULTS.record('success')
            record['success'] += 1
            return value
        log(f'账号 {index} 开始')
        try:
            uid, token = execute(1, '检查账号参数', credentials)
            if dry:
                log('DRY_RUN_OK：参数有效，未发送请求、未修改任何状态')
                record.update(status='dry-run', action='dry-run')
                if expiry_report:
                    TASK_RESULTS.begin(index, '查询积分发放与到期记录')
                    stage(2, '查询积分发放与到期记录')
                    TASK_RESULTS.record('skipped')
                    record['tasks'] += 1
                    record['skipped'] += 1
            elif mode == 'credits':
                client = ApiClient(uid, token, timeout)
                rows = execute(2, '查询积分发放与到期记录', client.credit_packages)
                report = credits_report(rows, expiring_days)
                business_values(已查询积分记录=len(rows), 有效剩余积分=report['total_remaining'])
                print_credits(report, as_html)
                record.update(status='success', credits=report)
                log('业务核验成功')
            else:
                client = ApiClient(uid, token, timeout)
                info = execute(2, '查询今日状态', lambda: client.status(attempts))
                identity(info, uid, token)
                business_values(今日已签=info['checked_in'], 连签天数=info['streak_days'], 累计积分=info['total_credits'])
                before = None
                if verify_wallet:
                    before = execute(3, '读取真实余额基准', client.wallet)
                    log(f"有效资源包 {before['packages']}，真实余额 {before['total']}")
                    business_values(真实余额=before['total'], 有效资源包=before['packages'])
                    record['wallet'] = dict(total=before['total'], packages=before['packages'])
                log(f"今日已签到={info['checked_in']}，连续天数={info['streak_days']}，累计积分={info['total_credits']}")
                if mode == 'run' and not info['checked_in']:
                    if info['active'] is False:
                        raise TaskError('签到活动未开启，停止领取')
                    # 写请求不自动重试；避免响应丢失时重复领取。下次运行先查服务端状态。
                    ck = execute(4 if verify_wallet else 3, '领取每日签到积分', lambda: client.post('daily-checkin'))
                    after = execute(5 if verify_wallet else 4, '核验服务端签到状态', lambda: client.status(attempts))
                    if not after['checked_in']:
                        record['tasks'] += 1
                        raise TaskError('二次查询未确认已签到')
                    TASK_RESULTS.begin(index, '领取每日签到积分')
                    TASK_RESULTS.record('success')
                    business_values(今日已签=True, 本次积分=ck.get('reward'), 累计积分=after['total_credits'])
                    if verify_wallet:
                        def verify_balance():
                            snapshot = client.wallet()
                            growth, expired = diff_packages(before['items'], snapshot['items'])
                            expected = ck['reward'] if ck['reward'] and ck['reward'] > 0 else 100
                            if growth < expected:
                                time.sleep(2)
                                snapshot = client.wallet()
                                growth, expired = diff_packages(before['items'], snapshot['items'])
                            record['wallet'] = dict(total=snapshot['total'], packages=snapshot['packages'],
                                                    growth=growth, expired=expired, baseline=before['total'])
                            log(f"真实余额 {snapshot['total']}，增长 {growth}，失效 {expired}")
                            if growth < expected:
                                raise TaskError('真实资源包增长未达到本次签到奖励，停止并保留失败状态')
                            business_values(真实余额=snapshot['total'], 积分增长=growth, 积分失效=expired)
                        execute(6, '核验真实资源包增长', verify_balance)
                    info = after
                    record['reward'] = ck['reward'] or 0
                    record['streak_bonus'] = ck['streak_bonus']
                elif mode == 'run':
                    TASK_RESULTS.begin(index, '领取每日签到积分')
                    TASK_RESULTS.record('alreadyComplete')
                    business_values(今日已签=True)
                    record['alreadyComplete'] = 1
                    log('服务端确认今天已签到，跳过领取')
                record.update(status='success', streak_days=info['streak_days'],
                              total_credits=info['total_credits'], checked_dates=info['checked_dates'])
                log('业务核验成功')
        except TaskError as exc:
            TASK_RESULTS.record('failed')
            record['failed'] += 1
            record['message'] = str(exc)
            log('❌ ' + str(exc))
        except Exception:
            TASK_RESULTS.record('failed')
            record['failed'] += 1
            record['message'] = '执行异常（详细内容已隐藏）'
            log('❌ 执行异常（详细内容已隐藏）')
        record['elapsedSeconds'] = round(time.monotonic() - start, 3)
        log(f"账号 {index} 统计：总任务 {record['tasks']}，成功 {record['success']}，已完成 {record['alreadyComplete']}，跳过 {record['skipped']}，失败 {record['failed']}，耗时 {record['elapsedSeconds']} 秒")
        return record


    class TaskParser(argparse.ArgumentParser):
        def error(self, message):
            raise TaskError('命令参数无效，请使用 --help 查看用法')


    def main():
        start = time.monotonic()
        parser = TaskParser(description=local_daily_main.__doc__)
        parser.add_argument('action', nargs='?', choices=['run', 'status', 'credits'])
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--json', action='store_true')
        parser.add_argument('--status', action='store_true', help='只查询今日状态')
        parser.add_argument('--verify-wallet', action='store_true', help='显式核验真实余额及资源包增长')
        parser.add_argument('--expire', action='store_true', help='只读积分到期查询')
        parser.add_argument('--expiry-report', action='store_true', help='只读积分到期查询，汇总所有账号的临期顺序')
        parser.add_argument('--expiring-days', type=int, help='仅展示指定天数内到期的有效记录')
        parser.add_argument('--html', action='store_true', help='积分到期明细以 HTML 片段输出')
        parser.add_argument('--no-notify', action='store_true', help='关闭本轮青龙通知')
        argument_error = None
        try:
            args = parser.parse_args()
        except SystemExit as exc:
            if exc.code != 0:
                raise
            log('========== ' + TITLE + ' ==========')
            log(f'开始时间：{datetime.now():%Y-%m-%d %H:%M:%S}；模式：帮助；账号数：0')
            summary = dict(accounts=0, succeeded=0, failed=0, status='help')
            summary['notification'] = TASK_RESULTS.attach(summary, True, TITLE, disabled=True)
            summary['finishTime'] = datetime.now().isoformat(timespec='seconds')
            log(f'任务统计：账号 0；完成时间：{summary["finishTime"]}；最终状态：帮助')
            _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
            print(TASK_RESULTS.footer, flush=True)
            return 0
        except TaskError as exc:
            argument_error = str(exc)
            args = argparse.Namespace(action='run', dry_run=False, json=False,
                                      status=False, verify_wallet=False, expire=False, expiring_days=None,
                                      html=False, expiry_report=False, no_notify='--no-notify' in sys.argv[1:])
        if args.expiry_report and (args.status or args.action not in (None, 'credits')):
            argument_error = '积分到期播报只能配合只读积分到期查询'
        args.action = args.action or 'run'
        if args.expire or args.expiry_report:
            args.action = 'credits'
        if args.status:
            if args.action == 'credits':
                argument_error = '积分到期入口与签到状态入口不能同时选择'
            args.action = 'status'
        if (args.expiring_days is not None or args.html) and args.action != 'credits':
            argument_error = '临期筛选和 HTML 输出仅适用于 credits'
        if args.expiring_days is not None and args.expiring_days < 0:
            argument_error = '临期天数须为非负整数'
        if args.action == 'credits' and args.verify_wallet:
            argument_error = 'credits 与 --verify-wallet 须分别运行'
        dry = args.dry_run or os.getenv('WORKBUDDY_DRY_RUN', '').strip().lower() in TRUE
        if dry:
            def deny_network(event, arguments):
                if event.startswith('socket.'):
                    raise OSError('断网预演禁止网络')
            sys.addaudithook(deny_network)
        raw = '' if signin_legacy_accounts() else os.getenv('WORKBUDDY_ACCOUNTS', '')
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        legacy_token = os.getenv('WORKBUDDY_ACCESS_TOKEN', '').strip()
        legacy_uid = os.getenv('WORKBUDDY_UID', '').strip()
        if legacy_token and (not lines or (args.expiry_report and legacy_uid)):
            lines.append(f'{legacy_uid}|{legacy_token}')
        if args.expiry_report:
            # Only identical UID/token pairs can be merged. Keep invalid rows for validation.
            seen = set()
            unique = []
            for line in lines:
                uid, delimiter, token = line.partition('|')
                key = (uid.strip(), token.strip())
                if delimiter and all(key):
                    if key in seen:
                        continue
                    seen.add(key)
                unique.append(line)
            lines = unique
        title = 'WorkBuddy 积分到期播报' if args.expiry_report else TITLE
        log('========== ' + title + ' ==========')
        log(f'运行模式：{"断网预演" if dry else "正式执行"}')
        log(f'账号数量：{len(lines)}')
        records = []
        config_error = argument_error
        try:
            timeout = float(os.getenv('WORKBUDDY_TIMEOUT', '15'))
            attempts = int(os.getenv('WORKBUDDY_MAX_ATTEMPTS', '4'))
            if not 1 <= timeout <= 120 or not 1 <= attempts <= 4:
                raise ValueError()
            if not lines:
                config_error = '缺少 WORKBUDDY_ACCOUNTS（兼容输入需同时提供 Token 与 UID）'
        except ValueError:
            config_error = '超时应为 1 至 120 秒，查询尝试次数应为 1 至 4'
        if config_error:
            log('❌ 配置错误：' + config_error)
        else:
            for index, line in enumerate(lines, 1):
                records.append(account(index, line, args.action, dry, timeout, attempts, args.verify_wallet,
                                       args.expiring_days, args.html, args.expiry_report))
        report, report_lines, report_outcome = None, [], None
        if args.expiry_report and not config_error:
            report_task = '生成积分到期播报'
            TASK_RESULTS.begin(0, report_task)
            if dry:
                stage(3, report_task)
                report_outcome = 'skipped'
            else:
                report, report_lines = stage(3, report_task, lambda: expiry_broadcast(records, time.time()))
                for line in report_lines:
                    log(line)
                report_outcome = 'success' if report['ranking'] else 'failed'
            TASK_RESULTS.record(report_outcome)
        failed = sum(r['status'] == 'failed' for r in records)
        skipped_accounts = sum(r['status'] == 'dry-run' for r in records) if args.expiry_report else 0
        succeeded = len(records) - failed - skipped_accounts
        status = ('configuration-error' if config_error else 'partial-failure' if failed and succeeded
                  else 'failure' if failed else 'dry-run' if dry else 'success')
        summary = dict(accounts=len(lines), succeeded=succeeded, failed=failed, status=status,
                       tasks=sum(r['tasks'] for r in records),
                       taskSuccess=sum(r['success'] for r in records),
                       taskFailed=sum(r['failed'] for r in records),
                       alreadyComplete=sum(r['alreadyComplete'] for r in records),
                       skipped=sum(r['skipped'] for r in records))
        if args.expiry_report:
            summary['skippedAccounts'] = skipped_accounts
        if report is not None:
            summary['expiry_report'] = report
        if report_outcome:
            summary['tasks'] += 1
            summary[{'success': 'taskSuccess', 'failed': 'taskFailed', 'skipped': 'skipped'}[report_outcome]] += 1
        summary['notification'] = TASK_RESULTS.attach(summary, dry, title, disabled=args.no_notify,
                                                      selectors=NOTIFY_SIGNIN + NOTIFY_LOCAL + NOTIFY_DAILY,
                                                      extra_lines=report_lines)
        summary['elapsedSeconds'] = round(time.monotonic() - start, 3)
        summary['finishTime'] = datetime.now().isoformat(timespec='seconds')
        log(f'通知状态：{summary["notification"]}')
        if args.json:
            for record in records:
                print(json.dumps(record, ensure_ascii=False))
        _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
        print(TASK_RESULTS.footer, flush=True)
        return 1 if config_error or failed else 0



    return main()


SIGNIN_TITLE = 'WorkBuddy 每日签到与凭据自检'
SIGNIN_SELECTORS = ('bdde845f8a0569dc', 'wb_signin.py', '67cfcdcca45c59e8', 'workbuddy_checkin.py',
                    'e11cb51f5b22f132', '12e6413ead100ae5', '82ff82b646e7996e',
                    '22a7d03aa5378b13', 'signin.py', 'ff4873678b05ed91', 'buddy-checkin.js')
SIGNIN_SELECTORS += ('6668281a78cdb694', 'daily_checkin.js', 'scripts/daily_checkin.js',
                     'ed929736b882170c', 'task_ed929736.py', 'scripts/task_ed929736.py',
                     '0120c7e102d3266a', 'task_0120c7e1.py', 'scripts/task_0120c7e1.py')
SIGNIN_PATHS = ('/v2/billing/meter/checkin-activity-status', '/v2/billing/meter/checkin-status')
SIGNIN_CLAIM = '/v2/billing/meter/daily-checkin'
SIGNIN_REFRESH = '/v2/plugin/auth/token/refresh'
SIGNIN_STAGES = ('检查 JSON 凭据有效期', '查询 JSON 账号签到状态', '领取并核验 JSON 账号签到积分')
SIGNIN_EXTRA_STAGES = {
    'credit': '查询 JSON 账号积分日报',
    'trial': '领取 JSON 账号国际试用包',
    'refresh': '显式续期 JSON 账号',
}
SIGNIN_EXPORT_UA = 'CLI/2.63.2 CodeBuddy/2.63.2'
SIGNIN_ACTION_ALIASES = {'claim': 'auto', 'check': 'status', 'selftest': 'doctor'}
SIGNIN_VERBOSE = False


def signin_international_domain(domain):
    return isinstance(domain, str) and re.fullmatch(r'(?:[a-z0-9-]+\.)*workbuddy\.ai', domain.lower()) is not None


def signin_token(value):
    return (isinstance(value, str) and 0 < len(value) <= 32768
            and re.fullmatch(r'[A-Za-z0-9._~+/-]+=*', value) is not None)


def signin_rows(raw):
    if not raw.strip():
        return []
    try:
        value = json.loads(raw)
    except (ValueError, RecursionError):
        return [line for line in raw.splitlines() if line.strip()]
    return value if isinstance(value, list) else [value]


def signin_state(row, *, auth_file=False, desktop_auth=False, legacy_standalone=False):
    if isinstance(row, str):
        try:
            row = json.loads(row)
        except (ValueError, RecursionError):
            raise SafeError('凭据行不是有效的 JSON 对象') from None
    legacy_name = None
    if isinstance(row, dict) and 'state' in row:
        legacy_name = row.get('name')
        row = row['state']
    if not isinstance(row, dict):
        raise SafeError('凭据须为 JSON 对象')
    row = dict(row)
    combined = row.get('_workbuddyCombined')
    for name, aliases in {
        'accessToken': ('access_token', 'token'), 'refreshToken': ('refresh_token',),
        'enterpriseId': ('enterprise_id',), 'userAgent': ('user_agent',),
    }.items():
        if not row.get(name):
            value = next((row[key] for key in aliases if row.get(key)), None)
            if value is not None:
                row[name] = value
    exported = ('auth' in row or row.get('_cpa') is True or
                ('endpoint' not in row and (signin_international_domain(row.get('domain'))
                                            or any(key in row for key in ('expiresAt', 'disabled')))))
    if 'auth' in row:
        auth, account = row.get('auth'), row.get('account', {})
        if not isinstance(auth, dict) or not isinstance(account, dict):
            raise SafeError('导出凭据的 auth 和 account 必须为对象')
        row = {
            **{key: auth.get(key) for key in ('accessToken', 'refreshToken', 'expiresAt', 'domain')},
            **{key: account.get(key) for key in ('uid', 'enterpriseId')},
            'disabled': row.get('disabled', False),
        }
    if not signin_token(row.get('accessToken')):
        raise SafeError('凭据缺少有效的明文 accessToken')
    state = {key: '' if row.get(key) is None else row[key]
             for key in ('uid', 'domain', 'enterpriseId', 'tenantId', 'refreshToken')}
    if not state['uid']:
        uid = _jwt_claims(row['accessToken']).get('sub')
        if type(uid) in (str, int):
            state['uid'] = str(uid)
    if any(
            not isinstance(value, str) or len(value) > 512
            or any(not c.isascii() or not c.isprintable() for c in value)
            for key, value in state.items() if key != 'refreshToken'):
        raise SafeError('用户、域或企业请求头字段无效')
    if state['refreshToken'] != '' and not signin_token(state['refreshToken']):
        raise SafeError('凭据中的明文 refreshToken 无效')
    agent = row.get('userAgent') or ''
    if not isinstance(agent, str) or len(agent) > 512 or any(not c.isascii() or not c.isprintable() for c in agent):
        raise SafeError('User-Agent 须为有效的官方客户端请求头')
    state['userAgent'] = agent
    if exported:
        domain = state['domain'].lower()
        international = signin_international_domain(domain)
        if domain and not (international or domain in DAILY_COMPAT_HOSTS or domain in ('codebuddy.cn', 'workbuddy.cn')):
            raise SafeError('导出凭据的域名须属于 WorkBuddy 官方服务')
        disabled = row.get('disabled', False)
        if type(disabled) is not bool:
            raise SafeError('导出凭据的 disabled 须为布尔值')
        endpoint = INTL_BASE if international else CBDOMAIN
        state.update(_cpa=True, disabled=disabled)
    else:
        endpoint = row.get('endpoint') or (CBDOMAIN if legacy_standalone else 'https://copilot.tencent.com')
        endpoints = {'https://' + host for host in DAILY_COMPAT_HOSTS}
        if combined == 'ai':
            endpoints.add('https://www.codebuddy.com')
        if desktop_auth:
            endpoints.add(INTL_BASE)
            state['_desktop_auth'] = True
        if not isinstance(endpoint, str) or endpoint.rstrip('/') not in endpoints:
            raise SafeError('endpoint 须为受支持的 WorkBuddy 官方 HTTPS 根地址')
    state.update(accessToken=row['accessToken'], endpoint=endpoint.rstrip('/'))
    if combined in ('ai', 'credit', 'duo'):
        state['_workbuddyCombined'] = combined
    if row.get('_disabledByRoster') is True:
        state['disabled'] = True
    if legacy_standalone and state['endpoint'] == CBDOMAIN:
        state['_legacy_standalone'] = True
    if legacy_name is None:
        legacy_name = row.get('_legacy_name', 'workbuddy')
    if isinstance(legacy_name, str) and legacy_name and len(legacy_name) <= 256:
        state['_legacy_name'] = legacy_name
    for key in ('accessExpiresAt', 'refreshExpiresAt'):
        value = row.get(key)
        if key == 'accessExpiresAt' and value is None and (exported or combined == 'duo'):
            value = row.get('expiresAt')
            if type(value) in (int, float) and value == 0:
                value = None
        if value is None:
            continue
        if type(value) not in (int, float) or not 0 < value < 10 ** 14:
            raise SafeError('有效期须为秒或毫秒时间戳')
        state[key] = value / 1000 if value >= 10 ** 11 else value
    return state


def signin_key(state):
    # Without a UID, only the same bearer in the same scope identifies a duplicate.
    identity = state['uid'] or hashlib.sha256(state['accessToken'].encode('ascii')).digest()
    return identity, state['endpoint'], state['domain'], state['enterpriseId'], state.get('tenantId', '')


def signin_account_scope(state):
    endpoint = state['endpoint']
    if urlparse(endpoint).hostname in DAILY_COMPAT_HOSTS:
        endpoint = CBDOMAIN
    return ('sign-in', endpoint, state['domain'], state['enterpriseId'], state.get('tenantId', ''),
            state['uid'] or signin_key(state)[0])


def signin_mutation_keys(state, action, now):
    # Two fixed CN hosts can represent the same login. The cache continues
    # to use the configured endpoint. Only equivalent scoped credentials
    # match here, where they can lead to the same remote mutation.
    endpoint = state['endpoint']
    if endpoint == 'https://copilot.tencent.com':
        endpoint = CBDOMAIN
    scope = ('credential', state['uid'], endpoint, state['domain'], (state['enterpriseId'], state.get('tenantId', '')))
    keys = set()
    if action in ('auto', 'trial'):
        keys.add(scope + ('access', hashlib.sha256(state['accessToken'].encode('ascii')).digest()))
    refresh = state['refreshToken']
    if action in ('auto', 'refresh') and refresh and state.get('refreshExpiresAt', math.inf) > now:
        keys.add(scope + ('refresh', hashlib.sha256(refresh.encode('ascii')).digest()))
    return keys


def signin_mutation_keys_to_record(keys, seen):
    if keys & seen:
        return None
    recorded = set(keys)
    for _, uid, endpoint, domain, enterprise_id, kind, digest in keys:
        if kind != 'access':
            continue
        bearer = ('scoped-access', endpoint, domain, enterprise_id, digest)
        without_uid = ('scoped-access-without-uid', endpoint, domain, enterprise_id, digest)
        if (without_uid if uid else bearer) in seen:
            return None
        recorded.add(bearer)
        if not uid:
            recorded.add(without_uid)
    return recorded


def signin_billing_headers(state):
    headers = {'Accept': 'application/json', 'Content-Type': 'application/json',
               'User-Agent': state.get('userAgent') or (SIGNIN_EXPORT_UA if state.get('_cpa') else 'WorkBuddy'),
               'Authorization': 'Bearer ' + state['accessToken']}
    if state['uid']:
        headers['X-User-Id'] = state['uid']
    if state['domain']:
        headers['X-Domain'] = state['domain']
    if state['enterpriseId']:
        headers['X-Enterprise-Id'] = headers['X-Tenant-Id'] = state['enterpriseId']
    if state.get('tenantId'):
        headers['X-Tenant-Id'] = state['tenantId']
    return headers


def signin_private_open(path, flags):
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if (not daily_stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or daily_stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1):
            raise SafeError('凭据缓存及锁须为本人拥有的 0600 普通文件')
        return fd
    except BaseException:
        os.close(fd)
        raise


def signin_read_private_json(fd):
    with os.fdopen(fd, 'rb') as handle:
        raw = handle.read(1048577)
    try:
        if len(raw) > 1048576:
            raise ValueError()
        return json.loads(raw)
    except (ValueError, UnicodeError, RecursionError):
        raise SafeError('私有凭据文件不是有效的有限大小 JSON 文件') from None


def signin_desktop_endpoint(path, auth):
    hosts = DAILY_COMPAT_HOSTS | {'www.workbuddy.ai'}
    aliases = {'codebuddy.cn': 'www.codebuddy.cn', 'workbuddy.cn': 'www.workbuddy.cn',
               'workbuddy.ai': 'www.workbuddy.ai'}

    def official_host(value):
        if not isinstance(value, str) or not value:
            return None
        try:
            parsed = urlparse(value if '://' in value else 'https://' + value)
            host = parsed.hostname
            if parsed.scheme != 'https' or parsed.username or parsed.password or parsed.port is not None:
                return None
        except ValueError:
            return None
        host = aliases.get(host, host)
        return host if host in hosts else None

    if auth.get('endpoint'):
        # Preserve the explicit root endpoint accepted by the existing file input.
        endpoint = auth['endpoint']
        if not isinstance(endpoint, str) or endpoint.rstrip('/') not in {'https://' + host for host in hosts}:
            raise SafeError('登录文件的 endpoint 须为受支持的 WorkBuddy 官方 HTTPS 根地址')
        return endpoint.rstrip('/')
    claims = _jwt_claims(auth['accessToken']) if signin_token(auth.get('accessToken')) else {}
    for field in ('iss', 'domain', 'aud'):
        values = claims.get(field)
        for value in values if isinstance(values, list) else (values,):
            host = official_host(value)
            if host:
                return 'https://' + host
    domain = auth.get('domain')
    if domain:
        host = official_host(domain)
        if host is None:
            raise SafeError('登录文件的域名须属于受支持的 WorkBuddy 官方服务')
        return 'https://' + host
    return INTL_BASE if path.stem == 'workbuddy-desktop-ai' else CBDOMAIN


def signin_auth_file(path, *, desktop_auth=False):
    try:
        path = path.expanduser()
        for attempt in range(3):
            try:
                row = signin_read_private_json(signin_private_open(path, os.O_RDONLY))
                break
            except PermissionError:
                if attempt == 2:
                    raise
                timeline('明文登录文件暂不可读，短暂等待后重试')
                time.sleep(2)
    except SafeError:
        raise
    except (OSError, RuntimeError, ValueError):
        raise SafeError('无法读取本人指定的明文登录文件，请核对文件是否存在且权限为 0600') from None
    auth = row.get('auth') if isinstance(row, dict) else None
    account = row.get('account') if isinstance(row, dict) else None
    if account is None:
        account = {}
    if not isinstance(auth, dict) or not isinstance(account, dict):
        raise SafeError('明文登录文件缺少 auth 或 account 对象')
    if isinstance(auth.get('accessToken'), dict):
        raise SafeError('此登录文件使用加密信封，请从本人官方授权会话获取明文凭据')
    expires = auth.get('expiresAt')
    return {
        'accessToken': auth.get('accessToken'),
        'endpoint': signin_desktop_endpoint(path, auth) if desktop_auth else auth.get('endpoint'),
        'domain': auth.get('domain'),
        'accessExpiresAt': expires if type(expires) in (int, float) and 0 < expires < 10 ** 14 else None,
        'uid': account.get('uid'), 'enterpriseId': account.get('enterpriseId'),
    }


def signin_cache_read(path):
    if path is None:
        return {}
    try:
        fd = signin_private_open(path, os.O_RDONLY)
    except FileNotFoundError:
        return {}
    value = signin_read_private_json(fd)
    states = {}
    for row in value if isinstance(value, list) else [value]:
        state = signin_state(row)
        key = signin_key(state)
        if key in states:
            raise SafeError('私有凭据缓存含重复账号')
        states[key] = state
    return states


def signin_fields(body):
    if not isinstance(body, dict):
        return {}
    fields = {}
    current = body
    errors = set()
    for _ in range(8):
        if current.get('code') is not None:
            code = current['code']
            if type(code) not in (int, str):
                raise SafeError('服务端业务码格式异常')
            if not _api_code_ok(code):
                errors.add(str(code))
        fields.update((key, value) for key, value in current.items() if key != 'code' or value is not None)
        child = next((current[key] for key in ('data', 'result', 'resp', 'response')
                      if isinstance(current.get(key), dict)), None)
        if child is None:
            break
        current = child
    if len(errors) > 1:
        raise SafeError('服务端返回互相冲突的业务码')
    if errors:
        fields['code'] = errors.pop()
    return fields


def signin_request(state, path, *, readonly=False, payload=None):
    if DRY:
        raise SafeError('断网预演禁止 HTTP')
    exported = state.get('_cpa', False)
    endpoint = state['endpoint']
    headers = signin_billing_headers(state)
    if path == SIGNIN_REFRESH:
        headers['X-Refresh-Token'] = state['refreshToken']
        if not state.get('_legacy_standalone'):
            headers.pop('Authorization', None)
            headers.pop('X-User-Id', None)
            headers['X-Auth-Refresh-Source'] = 'workbuddy' if exported else 'plugin'
            if exported:
                headers.pop('X-Domain', None)
                headers.pop('X-Tenant-Id', None)
                endpoint = INTL_BASE if endpoint == INTL_BASE else 'https://copilot.tencent.com'
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    request = urllib.request.Request(endpoint + path, headers=headers, method='POST',
                                     data=json.dumps(payload).encode() if payload is not None else
                                     b'{}' if exported or state.get('_desktop_auth') or state.get('_legacy_standalone')
                                     or path == SIGNIN_REFRESH or not state['uid'] else None)
    delays = (5, 15, None) if readonly else (None,)
    if readonly and state.get('_workbuddyCombined') == 'credit':
        try:
            configured_retries = int(os.getenv('WORKBUDDY_RETRIES', '2'))
        except ValueError:
            raise SafeError('WORKBUDDY_RETRIES 须为 0 至 5 的整数') from None
        if not 0 <= configured_retries <= 5:
            raise SafeError('WORKBUDDY_RETRIES 须为 0 至 5 的整数')
        delays = tuple(range(1, configured_retries + 1)) + (None,)
    try:
        timeout = int(os.getenv('WORKBUDDY_TIMEOUT', '30'))
    except ValueError:
        raise SafeError('WORKBUDDY_TIMEOUT 须为 1 至 120 秒的整数') from None
    if not 1 <= timeout <= 120:
        raise SafeError('WORKBUDDY_TIMEOUT 须为 1 至 120 秒的整数')
    for delay in delays:
        try:
            if SIGNIN_VERBOSE:
                timeline(f'官方请求 POST {path}')
            try:
                response = opener.open(request, timeout=timeout)
            except urllib.error.HTTPError as exc:
                response = exc
            with response:
                http = response.code
                timeline(f'官方接口返回 HTTP {http}')
                if http == 429:
                    raw = response.read(1048577)
                    if len(raw) > 1048576:
                        raise SafeError('服务端响应超过大小限制')
                    try:
                        inflight = json.loads(raw) if raw else {}
                    except (ValueError, UnicodeError, RecursionError):
                        inflight = {}
                    if path == SIGNIN_CLAIM and checkin_claim_in_flight(http, inflight):
                        return http, inflight
                    raise SafeError('官方服务限流，停止本账号的请求')
                if ((http in (401, 403, 404) and not (exported and http == 401))
                        or (delay is None and http >= 500)):
                    return http, {}
                if http < 500 or delay is None:
                    raw = response.read(1048577)
                    if len(raw) > 1048576:
                        raise SafeError('服务端响应超过大小限制')
                    try:
                        payload = json.loads(raw)
                    except (ValueError, UnicodeError, RecursionError):
                        if not 200 <= http < 300:
                            return http, {}
                        raise SafeError('服务端响应不是有效 JSON') from None
                    if workbuddy_restricted(http, payload):
                        raise AccountRestricted('官方服务要求验证或请求已限流')
                    return http, payload
        except (OSError, TimeoutError, ValueError, UnicodeError):
            if delay is None:
                raise SafeError('网络或请求失败，写入结果不明确时请先查询状态') from None
        if delay is not None:
            timeline('官方只读请求暂时失败，稍后重试')
            time.sleep(delay)
    raise SafeError('请求未返回可核验结果')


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


def signin_refresh(state, target, expected):
    if not state['refreshToken'] or state.get('refreshExpiresAt', math.inf) <= time.time():
        raise SafeError('缺少有效 refreshToken，请从本人会话重新获取凭据')
    if target is None:
        if legacy_save := state.get('_duoSave'):
            code, body = signin_request(state, SIGNIN_REFRESH, payload={'refreshToken': state['refreshToken']})
            fields = signin_fields(body)
            access = fields.get('accessToken') or fields.get('access_token')
            refresh = fields.get('refreshToken') or fields.get('refresh_token') or state['refreshToken']
            if code != 200 or not _api_code_ok(fields.get('code')) or not signin_token(access) or not signin_token(refresh):
                raise SafeError('官方未确认旧组合账号续期，请更新本人凭据')
            uid = fields.get('uid') or _jwt_claims(access).get('sub')
            if uid and state['uid'] and str(uid) != state['uid']:
                raise SafeError('官方续期返回了不同账号，已停止')
            lifetime = fields.get('expiresIn') or fields.get('expires_in')
            if type(lifetime) not in (int, float) or not 0 < lifetime <= 10 * 365 * 86400:
                lifetime = 7 * 86400
            expires = _jwt_claims(access).get('exp')
            if type(expires) not in (int, float) or expires <= time.time():
                expires = time.time() + lifetime
            legacy_save({'accessToken': access, 'refreshToken': refresh, 'expiresAt': expires})
            timeline('已将官方续期结果保存到旧组合账号自己的会话文件')
            return dict(state, accessToken=access, refreshToken=refresh, accessExpiresAt=expires)
        if state.get('_legacy_standalone'):
            http, body = signin_request(state, SIGNIN_REFRESH)
            fields = signin_fields(body)
            access = fields.get('accessToken') or fields.get('access_token')
            refresh = fields.get('refreshToken') or fields.get('refresh_token') or state['refreshToken']
            if (http != 200 or fields.get('code') not in (0, '0') or not signin_token(access)
                    or not signin_token(refresh)):
                raise SafeError('官方接口未确认旧账号续期，请重新登录获取本人凭据')
            returned_uid = fields.get('uid') or _jwt_claims(access).get('sub')
            if returned_uid and state['uid'] and str(returned_uid) != state['uid']:
                raise SafeError('续期回执的账号与配置不一致')
            timeline('已在本轮内存更新访问凭据。后续任务需要时请更新本人配置。')
            return dict(state, accessToken=access, refreshToken=refresh)
        raise SafeError('续期前须配置本人专用的 WORKBUDDY_STATE 或 WORKBUDDY_STATE_OUT')
    import fcntl
    parent = target.parent.stat()
    if parent.st_uid != os.getuid() or parent.st_mode & 0o022:
        raise SafeError('缓存目录须由本人拥有且不可由其他用户写入')
    lock = signin_private_open(target.with_name(target.name + '.lock'), os.O_CREAT | os.O_RDWR)
    with os.fdopen(lock, 'rb') as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SafeError('另一进程正在更新凭据缓存，请稍后重试') from None
        current = signin_cache_read(target)
        key = signin_key(state)
        if current.get(key) != expected.get(key):
            raise SafeError('本账号的凭据缓存已更新，请重新查询')
        fd, temporary = tempfile.mkstemp(prefix='.wb-signin-', dir=target.parent)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as output:
                http, body = signin_request(state, SIGNIN_REFRESH)
                fields = signin_fields(body)
                if state.get('_cpa') and http == 401 and fields.get('code') == '12153':
                    raise SafeError('官方确认会话失效，请重新登录获取本人凭据')
                if (not 200 <= http < 300 or fields.get('code') not in (0, '0')
                        or not signin_token(fields.get('accessToken'))):
                    raise SafeError('官方接口未确认续期，请检查本人会话')
                if fields.get('uid') is not None and str(fields['uid']) != state['uid']:
                    raise SafeError('续期回执的账号与配置不一致')
                updated = dict(state, accessToken=fields['accessToken'])
                new_refresh = fields.get('refreshToken')
                if new_refresh and not signin_token(new_refresh):
                    raise SafeError('官方回执的轮换凭据格式异常')
                if new_refresh and new_refresh != state['refreshToken']:
                    updated['refreshToken'] = new_refresh
                    updated.pop('refreshExpiresAt', None)
                updated.pop('accessExpiresAt', None)
                for duration, expiry in (('expiresIn', 'accessExpiresAt'), ('refreshExpiresIn', 'refreshExpiresAt')):
                    value = fields.get(duration)
                    if type(value) in (int, float) and 0 < value < 10 * 365 * 86400:
                        updated[expiry] = time.time() + value
                current[key] = updated
                roster = [{'name': item.get('_legacy_name', 'workbuddy'),
                           'state': {field: value for field, value in item.items() if field != '_legacy_name'}}
                          for item in current.values()]
                json.dump(roster, output, ensure_ascii=False)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, target)
            timeline('官方续期已核验，已原子保存至私有缓存')
            return updated
        finally:
            pathlib.Path(temporary).unlink(missing_ok=True)


def signin_status(state):
    paths = SIGNIN_PATHS
    if state.get('_workbuddyCombined') == 'ai':
        paths = SIGNIN_PATHS[1:]
    if state.get('_workbuddyCombined') == 'duo':
        paths = (SIGNIN_PATHS[0], '/billing/meter/checkin-activity-status')
    if state.get('_desktop_auth'):
        # This input identifies the activity endpoint as authoritative. The
        # older general status endpoint can return an inactive placeholder.
        paths = SIGNIN_PATHS[:1]
        if state['endpoint'] == INTL_BASE:
            paths += ('/billing/meter/checkin-activity-status',)
    for path in paths:
        http, body = signin_request(state, path, readonly=True)
        if http == 403:
            raise SafeError('官方服务要求验证，停止本账号的请求')
        if http == 401:
            if state.get('_cpa') and http == 401 and signin_fields(body).get('code') == '12153':
                raise SafeError('官方确认会话失效，请重新登录获取本人凭据')
            return http, None
        if http == 404:
            continue
        fields = signin_fields(body)
        code = fields.get('code')
        if (state.get('_desktop_auth') and state['endpoint'] == INTL_BASE
                and http in (200, 400, 409) and code == '41000'):
            return http, {'active': False, 'today_checked_in': None}
        if 200 <= http < 300 and code in ('1002', '1003'):
            return http, {'active': False, 'today_checked_in': None}
        if not 200 <= http < 300 or not _api_code_ok(code):
            raise SafeError('签到状态未通过 HTTP 或业务码校验')
        for key, alias in (
                ('active', 'Active'), ('streak_days', 'streakDays'), ('daily_credit', 'dailyCredit'),
                ('today_credit', 'todayCredit'), ('total_credits', 'totalCredits'),
                ('week_checkin_days', 'weekCheckinDays'), ('activity_name', 'activityName'),
        ):
            if key not in fields and alias in fields:
                fields[key] = fields[alias]
        active = fields.get('active')
        if type(active) in (str, int) and str(active).strip().lower() in ('0', '1', 'true', 'false'):
            fields['active'] = str(active).strip().lower() in ('1', 'true')
        checked = daily_checked(fields)
        if (state.get('_workbuddyCombined') == 'ai' and checked is not None and 'active' not in fields):
            fields['active'] = True
        if checked is None and fields.get('active') is not False:
            raise SafeError('缺少明确的今日签到状态')
        daily_identity(fields)
        return http, dict(fields, today_checked_in=checked)
    raise SafeError('未找到官方签到状态接口')


def signin_public_status(fields):
    result = {key: fields[key] for key in ('active', 'today_checked_in', 'is_streak_day')
              if type(fields.get(key)) is bool}
    for key in ('today_credit', 'daily_credit', 'streak_days', 'total_credits', 'week_checkin_days',
                'streak_bonus_credit'):
        value = daily_number(fields.get(key))
        if value != '-':
            result[key] = value
    next_day = fields.get('next_streak_day')
    if isinstance(next_day, str) and re.fullmatch(r'[0-9]{1,6}', next_day):
        next_day = int(next_day)
    if type(next_day) is int and 0 < next_day <= 999999:
        result['next_streak_day'] = next_day
    raw_name = fields.get('activity_name')
    name = daily_safe_text(raw_name)[:160] if isinstance(raw_name, str) else ''
    if name:
        result['activity_name'] = name
    raw_theme = fields.get('theme_name')
    if isinstance(raw_theme, str) and daily_safe_text(raw_theme) == ' '.join(raw_theme.split()):
        theme = panel_text(raw_theme)
        if theme:
            result['theme_name'] = theme
    week = fields.get('week_progress')
    if isinstance(week, list) and 1 <= len(week) <= 7 and all(type(day) is bool for day in week):
        result['week_progress'] = week
    dates = fields.get('checkin_dates')
    if isinstance(dates, list):
        calendar = []
        for day in dates:
            if (not isinstance(day, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', day)
                    or daily_safe_text(day) != day):
                continue
            try:
                datetime.date.fromisoformat(day)
            except ValueError:
                continue
            calendar.append(day)
        result['checkin_dates'] = calendar
    season = fields.get('season')
    if type(season) is int and 0 <= season <= 999999:
        result['season'] = season
    for key in ('start_time', 'end_time'):
        value = fields.get(key)
        if (not isinstance(value, str) or value != daily_safe_text(value)
                or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}(?:[ T][0-9]{2}:[0-9]{2}:[0-9]{2})?', value)):
            continue
        try:
            datetime.datetime.fromisoformat(value)
        except ValueError:
            continue
        result[key] = value
    return result


def signin_credit_breakdown(state):
    def get(route, payload):
        http, raw = signin_request(state, '/billing/meter/get-user-resource-' + route, readonly=True, payload=payload)
        if http in (401, 403, 429):
            raise SafeError('资源包查询需要本人会话或服务验证，停止该账号')
        fields = signin_fields(raw)
        if http != 200 or not _api_code_ok(fields.get('code')):
            return {}
        return fields

    def amount(value):
        if (isinstance(value, str) and re.fullmatch(r'\d{1,12}(?:\.\d{1,6})?', value)
                or type(value) in (float, int) and 0 <= value <= 10 ** 15):
            return float(value)
        return None

    packages = get('summary', {}).get('Packages')
    if not isinstance(packages, list):
        return None
    values = [amount(row.get('CycleRemainCapacity')) for row in packages if isinstance(row, dict)]
    if not values or None in values:
        return None
    total = sum(values)
    codes = [row['PackageCode'] for row in packages if isinstance(row, dict) and isinstance(row.get('PackageCode'), str)]
    if not codes:
        return {'total': total}
    if len(codes) > 100:
        return {'total': total}
    query = {'PageNumber': 1, 'PageSize': 100, 'PackageCodes': codes, 'Status': [0, 3]}

    def contribution(route, data, bonus=False):
        rows = get(route, data).get('Accounts')
        if not isinstance(rows, list) or len(rows) >= 100:
            return None
        selected = [row for row in rows if isinstance(row, dict) and (not bonus or 'bonus_pack' in str(row.get('SubProductCode', '')).lower())]
        selected_values = [amount(row.get('CycleCapacityRemainPrecise', row.get('CycleCapacityRemain'))) for row in selected]
        return sum(selected_values) if None not in selected_values else None

    reward = contribution('free-packages', query, bonus=True)
    purchased = contribution('paid-packages', {**query, 'NeedRenewInfo': True})
    if reward is None or purchased is None or total < reward + purchased:
        return {'total': total}
    return {'total': total, 'plan': total - reward - purchased, 'reward': reward, 'purchased': purchased}


def signin_duo_points(state):
    code, payload = signin_request(state, '/v2/billing/meter/get-user-resource', readonly=True, payload={})
    if code in (403, 429):
        raise SafeError('官方积分查询需要验证或暂时限流，停止此账号请求')
    fields = signin_fields(payload)
    if code != 200 or not _api_code_ok(fields.get('code')):
        raise SafeError('官方未确认积分查询成功')
    data = payload.get('data') if isinstance(payload, dict) else None
    response = data.get('Response') if isinstance(data, dict) else None
    credit_info = response.get('Data') if isinstance(response, dict) else None
    amount = daily_number(credit_info.get('TotalDosage') if isinstance(credit_info, dict) else None)
    if amount == '-':
        keys = ('credits', 'totalCredits', 'balance', 'TotalCount')
        amount = next((value for key in keys if (value := daily_number(fields.get(key))) != '-'), '-')
    if amount == '-':
        raise SafeError('官方响应缺少可核验的积分余额')
    return amount


def signin_claim(state):
    http, body = signin_request(state, SIGNIN_CLAIM)
    if checkin_claim_in_flight(http, body):
        timeline('领取接口返回处理中，等待后回读今日状态')
        time.sleep(SIGNIN_CLAIM_IN_FLIGHT_WAIT)
        _, after = signin_status(state)
        if after is not None and after.get('today_checked_in') is True:
            info = signin_public_status(after)
            daily_identity(after)
            points = daily_number(info.get('today_credit'), '-')
            return True, info, points
        if after is not None and after.get('today_checked_in') is False:
            raise ClaimDeferred('服务端正在处理同一笔领取，回查时仍未签到，留到下一轮确认')
        raise SafeError('回查签到状态缺失或无法识别，等待下一轮确认')
    fields = signin_fields(body)
    code = fields.get('code')
    already = checkin_receipt_already(http, body) or (http in (200, 400, 409) and code in ('10001', '409')) or (http == 200 and body is None)
    success = fields.get('success')
    accepted = ((200 <= http < 300 and _api_code_ok(code) and (success is None or success is True))
                or (http == 200 and plain_checkin_credit(body) is not None))
    if not (already or accepted):
        raise SafeError('领取回执未通过核验，本轮不重复提交')
    daily_identity(fields)
    _, after = signin_status(state)
    if after is None or after.get('today_checked_in') is not True:
        raise SafeError('领取后未能回读确认今日已签到')
    info = signin_public_status(after)
    points = daily_number(fields.get('credit'), None if already else fields.get('today_credit'))
    if not already:
        for key in ('streak_days', 'total_credits'):
            value = daily_number(fields.get(key))
            if value != '-':
                info.setdefault(key, value)
    return already, info, points


def signin_business_fields(info, points=None):
    def number(key):
        value = info.get(key)
        if isinstance(value, str):
            try:
                return float(value)
            except (ValueError, OverflowError):
                return None
        return value
    today = number('today_credit')
    business_values(活动开放=info.get('active'), 今日已签=info.get('today_checked_in'),
                    领取积分=points, 今日积分=number('daily_credit') if today is None else today,
                    累计积分=number('total_credits'), 连签天数=number('streak_days'),
                    本周签到天数=number('week_checkin_days'), 连签奖励日=info.get('is_streak_day'),
                    连签奖励积分=number('streak_bonus_credit'), 活动期数=info.get('season'))
    if 'activity_name' in info:
        business_result('活动名称：' + info['activity_name'])
    if 'next_streak_day' in info:
        business_result(f'下一连签奖励节点：第 {info["next_streak_day"]} 天')
    if 'season' in info:
        timeline(f'活动期数：{info["season"]}')
    if 'theme_name' in info:
        business_result('活动主题：' + info['theme_name'])
    if 'week_progress' in info:
        week = info['week_progress']
        marks = ' '.join('●' if day else '○' for day in week)
        business_result(f'本周签到：{marks}（{sum(week)}/{len(week)}）')
    if 'checkin_dates' in info:
        dates = info['checkin_dates']
        business_values(活动日历记录数=len(dates))
        if dates:
            timeline('已签日期：' + '、'.join(dates))
    if 'start_time' in info:
        business_result('活动开始：' + info['start_time'])
    if 'end_time' in info:
        business_result('活动截止：' + info['end_time'])


def signin_account(index, row, action, dry, cache, target, expected, seen, *, desktop_auth=False, legacy_standalone=False,
                   duo_session=None):
    started = time.monotonic()
    auth_file = isinstance(row, pathlib.Path)
    mode_steps = {
        'auto': SIGNIN_STAGES, 'status': SIGNIN_STAGES[:2],
        'doctor': SIGNIN_STAGES[:1], 'accounts': SIGNIN_STAGES[:1],
        **{mode: (SIGNIN_STAGES[0], label) for mode, label in SIGNIN_EXTRA_STAGES.items()},
    }[action]
    counts = dict.fromkeys(('success', 'already_complete', 'skipped', 'failed'), 0)
    local_only = action in ('doctor', 'accounts')
    result = {'account': index, 'result': 'DRY_RUN' if dry and not local_only else 'READY',
              'needs_attention': False, 'report': '凭据格式及有效期已检查'}
    for step, name in enumerate(mode_steps, 1):
        tick = time.monotonic()
        TASK_RESULTS.begin(index, name)
        timeline(f'账号 {index} 阶段 {step}/{len(mode_steps)}：{name}')
        outcome = 'success'
        try:
            if step > 1 and result['result'] == 'DUPLICATE':
                outcome = 'skipped'
                timeline('同一认证范围内的账号已处理，跳过请求')
            elif step == 1:
                if isinstance(row, SafeError):
                    raise row
                seed = signin_state(signin_auth_file(row, desktop_auth=desktop_auth) if auth_file else row,
                                    auth_file=auth_file, desktop_auth=desktop_auth, legacy_standalone=legacy_standalone)
                key = signin_key(seed)
                state = seed if auth_file else cache.get(key, seed)
                if duo_session and duo_session[1]:
                    saved, push = duo_session
                    state = {**state, **{name: saved[name] for name in ('accessToken', 'refreshToken') if name in saved}, '_duoSave': push}
                    expires = saved.get('expiresAt')
                    if type(expires) in (int, float) and 0 < expires < 10 ** 14:
                        state['accessExpiresAt'] = expires / 1000 if expires >= 10 ** 11 else expires
                account_scope = signin_account_scope(state)
                disabled = (seed.get('disabled', False) or state.get('disabled', False)
                            or ('excluded', *account_scope) in seen)
                international = state['endpoint'] == INTL_BASE
                now = time.time()
                can_mutate = ((action == 'auto' and (not international or desktop_auth))
                              or (action == 'trial' and international)
                              or (action == 'refresh' and target is not None))
                duplicate_identity = action == 'auto' and state['uid'] and account_scope in seen
                auth_keys = signin_mutation_keys(state, action, now) if can_mutate and not disabled else set()
                if auth_keys and action == 'auto' and state is not seed:
                    # A rejected cache can fall back to this exact configured account.
                    auth_keys.update(signin_mutation_keys(seed, action, now))
                # The same bearer and scope still identify the same login when one file omits its UID.
                auth_keys = signin_mutation_keys_to_record(auth_keys, seen)
                if key in seen or auth_keys is None or duplicate_identity:
                    report = '该账号已配置，沿用先出现的同范围凭据'
                    result.update(result='DUPLICATE', report=report)
                    business_result(report)
                    TASK_RESULTS.record('skipped')
                    counts['skipped'] += 1
                    timeline(f'账号 {index} 阶段 {step} 结果：skipped，耗时 {time.monotonic() - tick:.2f} 秒')
                    continue
                seen.add(key)
                if can_mutate and not disabled and state['uid']:
                    seen.add(account_scope)
                seen.update(auth_keys)
                daily_SECRETS[:] = [value for item in (seed, state)
                                    for field in ('accessToken', 'refreshToken', 'enterpriseId', 'tenantId', 'domain')
                                    if (value := item[field])]
                result.update(has_refresh_token=bool(state['refreshToken']), online_checked=False)
                for field, output in (('accessExpiresAt', 'access_seconds_left'), ('refreshExpiresAt', 'refresh_seconds_left')):
                    result[output] = int(state[field] - now) if field in state else None
                business_values(访问凭据剩余秒数=result['access_seconds_left'],
                                刷新凭据剩余秒数=result['refresh_seconds_left'])
                if state.get('_workbuddyCombined') == 'duo':
                    expires = _jwt_claims(state['refreshToken']).get('exp')
                    if type(expires) in (int, float) and 0 < expires < 253402300799:
                        left = int((expires - now) // 86400)
                        if left < 7:
                            deadline = datetime.datetime.fromtimestamp(expires, beijing_now().tzinfo).date()
                            business_result(f'本人刷新凭据有效期至 {deadline}，请核对续期需要')
                if auth_file:
                    result['credential_format'] = 'plaintext'
                source = '明文登录文件' if auth_file else '私有缓存' if state is not seed else '已配置凭据'
                timeline('凭据格式已核验，来源为' + source)
                if action == 'accounts':
                    host = urlparse(state['endpoint']).hostname
                    result.update(host=host, source=source, disabled=disabled)
                    timeline(f'账号 {index} 官方主机：{host}，来源：{source}，禁用：{"是" if disabled else "否"}')
                if dry and not local_only:
                    timeline('DRY_RUN_OK：配置已核验，跳过联网及写入')
                if (action == 'refresh' and not disabled
                        and (target is None or not state['refreshToken']
                             or state.get('refreshExpiresAt', math.inf) <= now)):
                    raise SafeError('显式续期须配置有效明文刷新凭据及本人私有缓存')
            elif dry or counts['failed']:
                outcome = 'skipped'
                timeline('断网预演，跳过请求' if dry else '前置阶段失败，跳过请求')
            elif (disabled or (international and not desktop_auth and action in ('auto', 'status'))
                  or (action == 'trial' and not international)):
                outcome = 'skipped'
                message = ('账号配置为禁用' if disabled else '国际版请使用独立国际活动入口'
                           if international else '试用包仅适用于国际版')
                result.update(result='INACTIVE', report=message)
                business_result(message)
            elif action == 'credit':
                reports = []
                credit_report(signin_billing_headers(state), international, index, reports, daily_identity)
                result.update(result='CREDIT', credits=reports[0], online_checked=True,
                              report='已核验积分日报')
            elif action == 'trial':
                already = intl_trial(signin_billing_headers(state), daily_identity) == 'alreadyComplete'
                outcome = 'already_complete' if already else 'success'
                message = '官方确认此前已领取试用包' if already else '已核验试用包领取回执'
                result.update(result='ALREADY' if already else 'CLAIMED', online_checked=True, report=message)
                business_result(message)
            elif action == 'refresh':
                signin_refresh(state, target, expected)
                result.update(result='REFRESHED', online_checked=True, report='已核验并保存官方续期回执')
                business_result(result['report'])
            elif step == 2:
                renewed = (not auth_file and action == 'auto'
                           and state.get('accessExpiresAt', math.inf) <= time.time() + (86400 if state.get('_duoSave') else 120))
                if renewed:
                    state = signin_refresh(state, target, expected)
                    daily_SECRETS.extend((state['accessToken'], state['refreshToken']))
                http, fields = signin_status(state)
                refresh_state = state
                if http == 401 and not renewed and state is not seed and state['accessToken'] != seed['accessToken']:
                    timeline('缓存访问凭据被拒绝，尝试同一账号的原始凭据')
                    state = seed
                    http, fields = signin_status(state)
                if http == 401 and action == 'auto' and not (renewed or auth_file):
                    if refresh_state.get('refreshExpiresAt', math.inf) <= time.time() or not refresh_state['refreshToken']:
                        refresh_state = state
                    state = signin_refresh(refresh_state, target, expected)
                    daily_SECRETS.extend((state['accessToken'], state['refreshToken']))
                    _, fields = signin_status(state)
                if fields is None:
                    raise SafeError('官方状态接口拒绝认证，请检查本人会话')
                info = signin_public_status(fields)
                result.update(result='STATUS', status=info, online_checked=True,
                              report=('今日已签到' if fields['today_checked_in'] is True else
                                      '签到活动未开放或账号不可参与' if fields.get('active') is False else '今日未签到'))
                signin_business_fields(info)
                timeline(result['report'])
            elif fields['today_checked_in'] is True:
                outcome = 'already_complete'
                result.update(result='ALREADY', report='官方状态确认今日已签到')
                timeline(result['report'])
            elif fields.get('active') is False:
                outcome = 'skipped'
                result.update(result='INACTIVE', report='官方活动关闭或账号不可参与，已跳过领取')
                timeline(result['report'])
            elif fields.get('active') is not True:
                raise SafeError('缺少明确的活动开放状态，停止领取')
            else:
                already, info, points = signin_claim(state)
                for field in ('start_time', 'end_time', 'season'):
                    if field in result['status']:
                        info.setdefault(field, result['status'][field])
                outcome = 'already_complete' if already else 'success'
                result.update(result='ALREADY' if already else 'CLAIMED', status=info,
                              credit=None if points == '-' else points, streak_days=info.get('streak_days'),
                              total_credits=info.get('total_credits'), report='回读确认今日已签到')
                signin_business_fields(info, float(points) if isinstance(points, str) and points != '-' else points)
                timeline(result['report'])
            if step > 1 and state.get('_workbuddyCombined') == 'credit' and (result['result'] in ('ALREADY', 'CLAIMED')
                    or action == 'status' and result.get('status', {}).get('today_checked_in') is True):
                breakdown = None
                try:
                    breakdown = signin_credit_breakdown(state)
                except SafeError as error:
                    business_result(str(error))
                if breakdown:
                    result['balanceBreakdown'] = breakdown
                    business_values(**{'积分余额': breakdown['total'], **{name: breakdown[key] for name, key in (
                        ('套餐', 'plan'), ('奖励', 'reward'), ('购买', 'purchased')) if key in breakdown}})
            if step > 1 and action == 'auto' and state.get('_workbuddyCombined') == 'duo' and result['result'] in ('ALREADY', 'CLAIMED'):
                points = signin_duo_points(state)
                result['balance'] = points
                business_result(f'当前积分：{points}')
        except ClaimDeferred as exc:
            outcome = 'skipped'
            message = str(exc)
            result.update(result='DEFERRED', report=message)
            business_result(message)
        except Exception as exc:
            outcome = 'failed'
            message = str(exc) if isinstance(exc, SafeError) else '请求或私有缓存操作失败'
            result.update(result='ERROR', needs_attention=True, report=message)
            business_result(message)
        TASK_RESULTS.record(outcome)
        counts[outcome] += 1
        timeline(f'账号 {index} 阶段 {step} 结果：{outcome}，耗时 {time.monotonic() - tick:.2f} 秒')
    print(json.dumps(result, ensure_ascii=False), flush=True)
    timeline(f'账号 {index} 统计：总任务 {len(mode_steps)}，成功 {counts["success"]}，'
             f'已完成 {counts["already_complete"]}，跳过 {counts["skipped"]}，失败 {counts["failed"]}，'
             f'耗时 {time.monotonic() - started:.2f} 秒')
    return result


def signin_legacy_accounts():
    value = os.getenv('WORKBUDDY_ACCOUNTS', '')
    return value if value.lstrip().startswith(('{', '[')) else ''


def workbuddy_combined_rows(*, legacy_ai_credit=False):
    rows = []
    profiles = (('AICREDIT_ACCOUNTS', 'platform', 'credit'),)
    if not legacy_ai_credit:
        profiles += (('AI_IDE_ACCOUNTS', 'service', 'ai'), ('AI_CHECKIN_ACCOUNTS', 'service', 'ai'),
                     ('CHECKIN_ACCOUNTS', 'prefix', 'duo'))
    for name, product_field, profile in profiles:
        products = os.getenv(name.removesuffix('_ACCOUNTS') + '_SERVICES', '').strip().lower()
        if profile == 'ai' and products and 'workbuddy' not in {part.strip() for part in products.split(',')}:
            continue
        for line in os.getenv(name, '').splitlines():
            if not line.strip():
                continue
            if product_field == 'prefix':
                prefix, separator, line = line.partition('|')
                if not separator or prefix.strip().lower() != 'workbuddy':
                    continue
            try:
                record = json.loads(line)
            except (ValueError, RecursionError):
                if legacy_ai_credit:
                    rows.append(SafeError('旧 AI 积分账号必须为 JSON 对象'))
                elif product_field == 'prefix':
                    rows.append(SafeError('旧 WorkBuddy 组合凭据必须为 JSON'))
                continue
            if legacy_ai_credit and (not isinstance(record, dict)
                    or record.get('platform', 'workbuddy') not in ('workbuddy', 'trae')):
                rows.append(SafeError('旧 AI 积分账号须为对象，platform 只支持 workbuddy 或 trae'))
                continue
            if not isinstance(record, dict) or (product_field != 'prefix'
                    and record.get(product_field, 'workbuddy' if profile == 'credit' else '') != 'workbuddy'):
                continue
            endpoint = 'https://www.workbuddy.cn' if profile == 'duo' else CBDOMAIN
            if name == 'AI_CHECKIN_ACCOUNTS' and os.getenv('WORKBUDDY_DOMAIN', '').strip() == 'www.codebuddy.com':
                endpoint = 'https://www.codebuddy.com'
            if profile == 'credit' and (prior := record.get('api_base')):
                if not isinstance(prior, str):
                    rows.append(SafeError('旧 AI 积分账号地址无效'))
                    continue
                known = prior if '://' in prior else 'https://' + prior
                if known.rstrip('/') not in {'https://' + host for host in DAILY_COMPAT_HOSTS}:
                    rows.append(SafeError('旧 AI 积分账号需填写 WorkBuddy 官方兼容根地址'))
                    continue
                endpoint = known.rstrip('/')
            if profile == 'duo':
                record = {**record, 'userAgent': SIGNIN_EXPORT_UA}
                for field in ('uid', 'enterpriseId', 'tenantId'):
                    if type(record.get(field)) is int:
                        record[field] = str(record[field])
            elif profile == 'ai':
                # The old AI IDE WorkBuddy branch never refreshed the credentials.
                record.pop('refresh_token', None)
                record.pop('refreshToken', None)
            rows.append({**record, 'endpoint': endpoint, '_workbuddyCombined': profile,
                         '_disabledByRoster': record.get('excluded') is True or record.get('enabled') is False})
    if not rows and not legacy_ai_credit:
        raw_tokens = [line.strip() for line in os.getenv('WORKBUDDY_ACCESS_TOKEN', '').splitlines() if line.strip()]
        user_ids = os.getenv('WORKBUDDY_UID', '').splitlines()
        if raw_tokens and user_ids and len(raw_tokens) != len(user_ids):
            return [SafeError('旧 WORKBUDDY_UID 的行数须和访问令牌一致')]
        old_domain = os.getenv('WORKBUDDY_DOMAIN', '').strip()
        endpoint = 'https://www.codebuddy.com' if old_domain == 'www.codebuddy.com' else CBDOMAIN
        rows.extend({'accessToken': token, 'uid': user_ids[index].strip() if index < len(user_ids) else '',
                     'endpoint': endpoint, '_workbuddyCombined': 'ai'} for index, token in enumerate(raw_tokens))
    return rows


def standalone_daily_workbuddy_rows():
    product = os.getenv('DAILY_CHECKIN_PRODUCT', '').strip().lower()
    if product and product != 'workbuddy':
        return []
    candidates = [line.partition('|') for line in os.getenv('DAILY_CHECKIN_ACCOUNTS', '').splitlines() if line.strip()]
    if not product and len({prefix.strip().lower() for prefix, bar, _ in candidates if bar}) > 1:
        return []
    rows = []
    for prefix, bar, contents in candidates:
        if bar and prefix.strip().lower() == 'workbuddy':
            try:
                record = json.loads(contents)
            except (ValueError, RecursionError):
                record = None
            if not isinstance(record, dict):
                rows.append(SafeError('旧每日积分签到账号必须为单行 JSON'))
                continue
            rows.append({**record, 'endpoint': CBDOMAIN, 'userAgent': 'WorkBuddy/5.3.13'})
    return rows


def write_daily_roster_state(rows):
    directory = os.getenv('CHECKIN_BASE_DIR', '').strip()
    if not directory or not rows:
        return
    folder = pathlib.Path(directory)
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
            today = beijing_now().isoformat(timespec='seconds')
            detail = [{'name': 'WorkBuddy', 'ok': row['result'] in ('ALREADY', 'CLAIMED'), 'msg': row['report']}
                      for row in rows]
            prior['lastRun'] = {'when': today, 'date': today[:10], 'mode': 'real', 'total': len(detail),
                                'success': sum(row['ok'] for row in detail), 'detail': detail}
            with tempfile.NamedTemporaryFile(mode='w', dir=folder, prefix='.daily-checkin-',
                                             encoding='utf-8', delete=False) as handle:
                temp = pathlib.Path(handle.name)
                json.dump(prior, handle, ensure_ascii=False, indent=2)
                handle.write('\n')
            os.replace(temp, target)
    except (OSError, ValueError, TypeError):
        timeline('⚠️ 无法更新旧每日积分状态文件')
    finally:
        if temp:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass


def signin_auth_paths():
    legacy = os.getenv('WORKBUDDY_AUTH_FILE', '').strip()
    paths = [pathlib.Path(line.strip()) for line in
             os.getenv('WORKBUDDY_SIGNIN_AUTH_FILES', '').splitlines() if line.strip()]
    if legacy:
        paths.insert(0, pathlib.Path(legacy))
    return paths


def signin_desktop_paths(directory):
    try:
        root = pathlib.Path(directory).expanduser()
        files = sorted(path for path in root.iterdir() if path.suffix == '.info')
    except (OSError, RuntimeError, ValueError):
        raise SafeError('无法读取 WB_AUTH_DIR 指定的目录') from None
    if not files:
        raise SafeError('WB_AUTH_DIR 指定的目录未发现 .info 登录文件')
    return files


LEDGER_MAX_BYTES = 262144
LEDGER_STAGE = '积分到期台账'


def workbuddy_ledger_date(value):
    if not isinstance(value, str) or not re.match(r'^\d{4}-\d{2}-\d{2}', value):
        return None
    try:
        stamp = datetime.datetime.fromisoformat(value.removesuffix('Z') + ('+00:00' if value.endswith('Z') else ''))
    except ValueError:
        return None
    return stamp.astimezone(beijing_now().tzinfo).date() if stamp.tzinfo else stamp.date()


def workbuddy_ledger_path():
    raw = os.getenv('WORKBUDDY_STATE_DIR', '').strip()
    if not raw:
        raise SafeError('手工台账需要本人私有 WORKBUDDY_STATE_DIR')
    path = pathlib.Path(raw).expanduser()
    attributes = path.lstat()
    if not daily_stat.S_ISDIR(attributes.st_mode) or attributes.st_uid != os.getuid() or attributes.st_mode & 0o077:
        raise SafeError('台账目录须为本人拥有、权限 0700 的目录')
    return path / 'credits_expiry.json'


def read_workbuddy_ledger(path):
    try:
        file = signin_private_open(path, os.O_RDONLY)
    except FileNotFoundError:
        return []
    with os.fdopen(file, 'rb') as stream:
        raw = stream.read(LEDGER_MAX_BYTES + 1)
    if len(raw) > LEDGER_MAX_BYTES:
        raise SafeError('台账超过大小上限')
    entries = json.loads(raw)
    if not isinstance(entries, list):
        raise SafeError('台账记录须为数组')
    identifiers = set()
    for item in entries:
        if (not isinstance(item, dict) or type(item.get('id')) is not int or not 0 < item['id'] < 10 ** 15
                or item['id'] in identifiers or type(item.get('amount')) is not int or not 0 <= item['amount'] < 10 ** 15
                or workbuddy_ledger_date(item.get('expire_date')) is None):
            raise SafeError('台账存在无效条目或重复编号')
        identifiers.add(item['id'])
    return entries


def write_workbuddy_ledger(path, entries):
    payload = json.dumps(entries, ensure_ascii=False, indent=2).encode()
    if len(payload) > LEDGER_MAX_BYTES:
        raise SafeError('台账超过大小上限')
    descriptor, temp = tempfile.mkstemp(dir=path.parent, prefix='.credits-')
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        pathlib.Path(temp).unlink(missing_ok=True)


def ledger_due(entries):
    today = beijing_today()
    upcoming = sorted((item for item in entries if 0 <= (workbuddy_ledger_date(item['expire_date']) - today).days <= 7),
                      key=lambda item: workbuddy_ledger_date(item['expire_date']))
    prefix = f'近 7 天到期 {len(upcoming)} 笔，合计 {sum(item["amount"] for item in upcoming)} 积分'
    details = [f'#{item["id"]} {item["amount"]} 积分 · {workbuddy_ledger_date(item["expire_date"])} 到期'
               for item in upcoming[:5]]
    return '；'.join([prefix, *details])


def ledger_display(entries, as_json):
    def clean(text):
        if (not isinstance(text, str) or len(text) > 80 or not re.fullmatch(r'[\w .·（）()\-]*', text)
                or re.search(r'[A-Za-z0-9_-]{20,}|(?:\d[ -]?){8,}|eyJ|token|cookie|session|bearer|device', text, re.I)):
            return ''
        return text

    content = []
    for item in entries:
        row = {'id': item['id'], 'amount': item['amount'], 'expire_date': str(workbuddy_ledger_date(item['expire_date'])),
               'type': clean(item.get('type')), 'source': clean(item.get('source'))}
        if created := workbuddy_ledger_date(item.get('created')):
            row['created'] = created.isoformat()
        content.append(row)
    if as_json:
        print(json.dumps(content, ensure_ascii=False, separators=(',', ':')))
        return
    for row in content:
        timeline(f'台账 #{row["id"]} · {row["type"]} · {row["amount"]} 积分 · {row["expire_date"]}')


def workbuddy_ledger_command(args, dry):
    supplied_add = any(value is not None for value in (args.type, args.amount, args.expire, args.source))
    if args.credits == 'add':
        if (args.id is not None or not args.type or type(args.amount) is not int or not 0 <= args.amount < 10 ** 15
                or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', args.expire or '') or workbuddy_ledger_date(args.expire) is None
                or any(len(value) > 80 or not value.isprintable() for value in (args.type, args.source or ' '))):
            raise SafeError('添加须提供类型、有效日期和非负积分，请核对原台账参数')
    elif supplied_add or (args.credits == 'remove' and not (args.id and 0 < args.id < 10 ** 15)) or (
            args.credits == 'list' and args.id is not None):
        raise SafeError('台账命令选项无效')
    if not os.getenv('WORKBUDDY_STATE_DIR', '').strip():
        raise SafeError('手工台账需要本人私有 WORKBUDDY_STATE_DIR')
    if dry:
        return 'skipped', '断网预演，已校验台账命令参数'
    path = workbuddy_ledger_path()
    if args.credits == 'list':
        entries = read_workbuddy_ledger(path)
        ledger_display(entries, args.json)
        return 'success', f'已查询 {len(entries)} 条台账记录；{ledger_due(entries)}'
    lock = signin_private_open(path.with_suffix('.lock'), os.O_RDWR | os.O_CREAT)
    with os.fdopen(lock, 'rb') as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SafeError('另一进程正在修改手工台账') from None
        entries = read_workbuddy_ledger(path)
        if args.credits == 'add':
            ident = max((item['id'] for item in entries), default=0) + 1
            if ident >= 10 ** 15:
                raise SafeError('台账已达编号上限')
            item = {'id': ident, 'type': args.type, 'amount': args.amount, 'expire_date': args.expire,
                    'source': args.source or '', 'created': beijing_today().isoformat()}
            write_workbuddy_ledger(path, [*entries, item])
            if args.json:
                ledger_display([item], True)
            return 'success', f'已添加编号 {ident} · {args.amount} 积分'
        remaining = [item for item in entries if item['id'] != args.id]
        if len(remaining) == len(entries):
            raise SafeError('未找到该台账编号')
        write_workbuddy_ledger(path, remaining)
        return 'success', f'已删除编号 {args.id}'


def workbuddy_ledger_main(argv):
    parser = RedactedArgumentParser(description='WorkBuddy 手工积分到期台账')
    parser.add_argument('--credits', required=True, choices=('list', 'add', 'remove'))
    parser.add_argument('--type')
    parser.add_argument('--amount', type=int)
    parser.add_argument('--expire')
    parser.add_argument('--source')
    parser.add_argument('--id', type=int)
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--no-notify', action='store_true')
    began = time.monotonic()
    dry = '--dry-run' in argv or any(os.getenv(name, '').strip().lower() in daily_TRUE
                                   for name in ('WORKBUDDY_DRY_RUN', 'CHECKIN_DRY_RUN'))
    timeline('📋 手工积分到期台账 · ' + ('断网预演' if dry else '本地运行'))
    timeline('开始时间：' + beijing_now().isoformat(timespec='seconds'))
    TASK_RESULTS.details.setdefault(LEDGER_STAGE, dict.fromkeys(('success', 'already_complete', 'skipped', 'failed'), 0))
    TASK_RESULTS.begin(0, LEDGER_STAGE)
    try:
        result, note = workbuddy_ledger_command(parser.parse_args(argv), dry)
    except (SafeError, OSError, ValueError, RecursionError):
        result, note = 'failed', '台账操作未通过参数、资料或权限核验'
    failed = int(result == 'failed')
    status = 'failure' if failed else 'dry-run' if dry else 'success'
    TASK_RESULTS.record(result)
    business_result(note)
    summary = {'accounts': 0, 'failed': failed, 'status': status}
    summary['notification'] = TASK_RESULTS.attach(summary, dry, 'WorkBuddy 积分到期台账',
                                                  disabled='--no-notify' in argv, selectors=SIGNIN_SELECTORS)
    summary['elapsedSeconds'] = round(time.monotonic() - began, 3)
    timeline(f'🏁 完成 · 耗时 {summary["elapsedSeconds"]} 秒 · {status}')
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(TASK_RESULTS.footer, flush=True)
    return failed


def wbipc_compatible_result(result):
    status = result.get('status') or {}
    state = {'CLAIMED': 'success', 'ALREADY': 'already', 'INACTIVE': 'inactive',
             'DRY_RUN': 'dry-run', 'ERROR': 'failed', 'DUPLICATE': 'skipped'}.get(result['result'])
    if state is None:
        state = 'already' if status.get('today_checked_in') is True else 'inactive' if status.get('active') is False else 'pending'
    legacy = {'state': state, 'account': result['account']}
    legacy.update({key: status[key] for key in ('today_checked_in', 'streak_days', 'total_credits', 'checkin_dates') if key in status})
    if state in ('success', 'already'):
        received = result.get('credit')
        if received is None:
            received = status.get('today_credit')
        if isinstance(received, (int, float, str)) and re.fullmatch(r'\d+(?:\.\d+)?', str(received)):
            legacy['credit'] = float(received) if '.' in str(received) else int(received)
    if state == 'success':
        legacy['is_streak_day'] = status.get('is_streak_day') is True
    return legacy


def signin_main(argv, *, include_directory=False):
    global DRY, SIGNIN_VERBOSE
    started = time.monotonic()
    legacy_ai_credit = '--legacy-ai-credit' in argv
    legacy_daily_rows = [] if legacy_ai_credit else standalone_daily_workbuddy_rows()
    combined = workbuddy_combined_rows(legacy_ai_credit=legacy_ai_credit)
    dry = any(os.getenv(name, '').strip().lower() in daily_TRUE
              for name in ('WORKBUDDY_DRY_RUN', 'WORKBUDDY_SIGNIN_DRY_RUN')) or '--dry-run' in argv or (
                  bool(legacy_daily_rows) and 'WORKBUDDY_DRY_RUN' not in os.environ
                  and os.getenv('DAILY_CHECKIN_DRY_RUN', '').strip().lower() in daily_TRUE)
    if legacy_ai_credit:
        dry = dry or os.getenv('AICREDIT_DRY_RUN', '').strip().lower() in daily_TRUE
    elif not dry and combined and 'WORKBUDDY_DRY_RUN' not in os.environ:
        dry = any(os.getenv(name, '').strip().lower() in daily_TRUE for name in (
            'AICREDIT_DRY_RUN', 'CHECKIN_DRY_RUN', 'AI_CHECKIN_DRY_RUN',
        ))
    DRY = dry
    timeline(f'========== {SIGNIN_TITLE} ==========')
    timeline('开始时间：' + datetime.datetime.now().isoformat(timespec='seconds'))
    parser = RedactedArgumentParser(description=SIGNIN_TITLE)
    parser.add_argument('action', nargs='?',
                        choices=('auto', 'status', 'doctor', 'accounts', *SIGNIN_EXTRA_STAGES, *SIGNIN_ACTION_ALIASES),
                        help='签到、只读状态、离线自检、离线账号清单、只读积分日报、国际试用包或显式续期')
    parser.add_argument('--legacy-ai-credit', action='store_true', help='只处理 AICREDIT_ACCOUNTS 的旧 WorkBuddy 账号')
    parser.add_argument('--check', action='store_true', help='只读查询，与 status 等价')
    reminders = parser.add_mutually_exclusive_group()
    reminders.add_argument('--remind', action='store_true', help='显示近期活动和手工积分台账到期日期')
    reminders.add_argument('--no-remind', action='store_false', dest='remind', help='跳过到期提醒（默认）')
    parser.set_defaults(remind=False)
    parser.add_argument('--show-status', action='store_true', help='查询签到状态，不发送通知')
    parser.add_argument('--scheduled', action='store_true', help='按北京时间主签到时间保护补跑')
    parser.add_argument('--start-time', metavar='HH:MM', help='配合 --scheduled 指定主签到时间，默认 09:00')
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--only', type=int, metavar='N', help='仅处理第 N 个账号')
    selection.add_argument('--account', action='append', metavar='NAME',
                           help='仅处理指定的登录文件名，省略后缀，可重复指定')
    parser.add_argument('--json', action='store_true', help='兼容原参数，逐账号 JSON 始终输出')
    parser.add_argument('-v', '--verbose', action='store_true', help='显示脱敏官方请求路径')
    parser.add_argument('--no-notify', action='store_true', help='关闭本轮青龙通知')
    parser.add_argument('--dry-run', action='store_true', help='开启完全断网预演')
    status = None
    schedule_wait = status_alias = False
    rows, results = [], []
    offline = dry or '-h' in argv or '--help' in argv
    args = None
    reminder_info = []
    try:
        args = parser.parse_args(argv)
        SIGNIN_VERBOSE = args.verbose
        status_alias = args.show_status
        check = args.check or status_alias
        requested = SIGNIN_ACTION_ALIASES.get(args.action, args.action)
        offline = offline or requested in ('doctor', 'accounts')
        timeline('模式：' + ('断网预演' if dry else '离线检查' if offline else '正式运行'))
        if check and requested not in (None, 'status'):
            raise SafeError('状态查询参数只用于签到状态查询')
        action = 'status' if check else requested or 'auto'
        if legacy_ai_credit and action not in ('auto', 'status'):
            raise SafeError('--legacy-ai-credit 仅用于 auto 或 status')
        if args.start_time is not None and not args.scheduled:
            raise SafeError('--start-time 需配合 --scheduled')
        if args.scheduled:
            if action != 'auto':
                raise SafeError('--scheduled 仅用于 auto 签到')
            start_time = args.start_time if args.start_time is not None else '09:00'
            if not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', start_time):
                raise SafeError('主签到时间须采用有效的 HH:MM 格式')
            schedule_wait = beijing_now().strftime('%H:%M') < start_time
        if schedule_wait:
            status = 'dry-run' if dry else 'skipped'
            timeline(f'北京时间未到主签到时间 {start_time}，跳过本轮补跑')
        else:
            canonical_rows = [] if legacy_ai_credit else signin_rows(os.getenv('WORKBUDDY_SIGNIN_ACCOUNTS', ''))
            legacy_rows = [] if legacy_ai_credit else signin_rows(signin_legacy_accounts())
            legacy_range = range(len(canonical_rows) + 1, len(canonical_rows) + len(legacy_rows) + 1)
            rows = [*canonical_rows, *legacy_rows]
            if not legacy_ai_credit:
                rows.extend(signin_rows(os.getenv('WORKBUDDY_AUTH', '')))
            daily_range = range(len(rows) + 1, len(rows) + len(legacy_daily_rows) + 1)
            rows.extend(legacy_daily_rows)
            combo_base = len(rows) + 1
            rows.extend(combined)
            duo_indexes = {index for index, row in enumerate(combined, combo_base)
                           if isinstance(row, dict) and row.get('_workbuddyCombined') == 'duo'}
            source_setting = '' if legacy_ai_credit else os.getenv('WORKBUDDY_STATE', '').strip()
            target_setting = '' if legacy_ai_credit else os.getenv('WORKBUDDY_STATE_OUT', '').strip()
            source = pathlib.Path(source_setting).expanduser() if source_setting else None
            target = pathlib.Path(target_setting).expanduser() if target_setting else source
            cache = signin_cache_read(source)
            expected = cache if target == source else signin_cache_read(target)
            cache = {**cache, **expected}
            if not rows:
                rows = list(cache.values())
            desktop_paths = set()
            if not legacy_ai_credit and action in ('auto', 'status', 'doctor', 'accounts'):
                explicit_paths = signin_auth_paths()
                rows.extend(explicit_paths)
                directory = os.getenv('WB_AUTH_DIR', '').strip() if include_directory and (requested or check) else ''
                if directory:
                    try:
                        discovered = signin_desktop_paths(directory)
                    except SafeError as exc:
                        if args.account:
                            raise
                        rows.append(exc)
                    else:
                        explicit = {path.expanduser().absolute() for path in explicit_paths}
                        new_paths = [path for path in discovered if path.absolute() not in explicit]
                        rows.extend(new_paths)
                        desktop_paths.update(new_paths)
            if not rows:
                if legacy_ai_credit:
                    raise SafeError('AICREDIT_ACCOUNTS 中未配置旧 WorkBuddy 账号')
                raise SafeError('请配置 WORKBUDDY_SIGNIN_ACCOUNTS，每个非空行一个账号 JSON；也可提供本人的明文登录文件')
            selected = list(enumerate(rows, 1))
            if args.only is not None:
                if not 1 <= args.only <= len(selected):
                    raise SafeError('--only 超出账号范围')
                selected = [selected[args.only - 1]]
                rows = [selected[0][1]]
            if args.account:
                names = set(args.account)
                selected = [(index, row) for index, row in selected
                            if isinstance(row, pathlib.Path) and row.stem in names]
                if {row.stem for _, row in selected} != names:
                    raise SafeError('未找到全部指定的登录文件账号，请核对文件名')
                if len({row.stem for _, row in selected}) != len(selected):
                    raise SafeError('登录文件名对应多个账号，请改用 --only 指定账号序号')
                rows = [row for _, row in selected]
            timeline(f'账号数量：{len(selected)}')
            if action == 'auto' and not dry and not canonical_rows and legacy_rows:
                try:
                    limit = int(os.getenv('WORKBUDDY_JITTER_MAX', '600'))
                except ValueError:
                    raise SafeError('WORKBUDDY_JITTER_MAX 须为 0 至 3600 的整数秒数') from None
                if not 0 <= limit <= 3600:
                    raise SafeError('WORKBUDDY_JITTER_MAX 须为 0 至 3600 的整数秒数')
                if limit:
                    wait = random.uniform(0, limit)
                    timeline(f'⏳ 旧账号错峰等待 {wait:.1f} 秒')
                    time.sleep(wait)
            seen = set()
            for row in combined:
                if isinstance(row, dict) and row.get('_disabledByRoster') is True:
                    try:
                        seen.add(('excluded', *signin_account_scope(signin_state(row))))
                    except SafeError:
                        continue
            for index, row in selected:
                desktop_auth = isinstance(row, pathlib.Path) and row in desktop_paths
                try:
                    with legacy_duo_session('workbuddy', row if isinstance(row, dict) else {}, enabled=(
                            index in duo_indexes and not dry and action == 'auto' and target is None)) as duo_session:
                        results.append(signin_account(index, row, action, dry, cache, target, expected, seen,
                                                      desktop_auth=desktop_auth, legacy_standalone=index in legacy_range,
                                                      duo_session=duo_session))
                except (OSError, ValueError, RecursionError):
                    invalid = SafeError('无法读取或锁定此账号的旧组合私有会话')
                    results.append(signin_account(index, invalid, action, dry, cache, target, expected, seen))
                if index in duo_indexes and args.json and action in ('auto', 'status'):
                    _ql_log_print('WBIPC_RESULT:' + json.dumps(wbipc_compatible_result(results[-1]),
                          ensure_ascii=False, separators=(',', ':')), flush=True)
            if not dry and action == 'auto':
                write_daily_roster_state([row for row in results if row['account'] in daily_range])
            if args.remind:
                today = beijing_today()
                for row in results:
                    expiry = workbuddy_ledger_date((row.get('status') or {}).get('end_time'))
                    if expiry and 0 <= (expiry - today).days <= 3:
                        reminder_info.append(f'账号 {row["account"]} · 加油站活动截止 {expiry}，还有 {(expiry - today).days} 天')
                if dry:
                    reminder_info.append('断网预演，跳过读取手工到期台账')
                elif os.getenv('WORKBUDDY_STATE_DIR', '').strip():
                    try:
                        reminder_info.append(ledger_due(read_workbuddy_ledger(workbuddy_ledger_path())))
                    except (SafeError, OSError, ValueError, RecursionError):
                        reminder_info.append('无法读取手工到期台账')
                for note in reminder_info:
                    timeline(note)
    except SystemExit:
        timeline('模式：' + ('断网预演' if dry else '帮助'))
        status = 'help'
    except (SafeError, OSError, ValueError, AttributeError) as exc:
        if args is None:
            timeline('模式：' + ('断网预演' if dry else '正式运行'))
        status = 'configuration-error'
        message = str(exc) if isinstance(exc, SafeError) else '本人配置的私有缓存无法安全读取'
        TASK_RESULTS.begin(0, '配置检查')
        business_result(message)
        print(json.dumps({'result': 'NO_AUTH', 'needs_attention': True, 'report': message}, ensure_ascii=False))
    if not results:
        timeline(f'账号数量：{len(rows)}')
    failed = sum(result['needs_attention'] for result in results)
    skipped = sum(result['result'] in ('DRY_RUN', 'INACTIVE', 'DUPLICATE') for result in results)
    good = len(results) - failed - skipped
    status = status or ('partial-failure' if failed and failed < len(results) else 'failure' if failed else
                        'dry-run' if dry else 'skipped' if skipped == len(results) else 'success')
    code = int(bool(failed or status == 'configuration-error' or
                    (status == 'skipped' and action in SIGNIN_EXTRA_STAGES)))
    summary = dict(accounts=len(rows), succeeded=good, failed=failed, skippedAccounts=skipped,
                   dryRun=dry, status=status, exitCode=code)
    if schedule_wait:
        summary['scheduleDeferred'] = True
    delivery = TASK_RESULTS.attach(summary, offline, SIGNIN_TITLE,
                                   disabled=schedule_wait or status_alias or '--no-notify' in argv,
                                   selectors=SIGNIN_SELECTORS, extra_lines=reminder_info)
    summary['notification'] = delivery
    summary['durationSeconds'] = round(time.monotonic() - started, 2)
    summary['finishTime'] = datetime.datetime.now().isoformat(timespec='seconds')
    totals = {key: sum(detail[key] for detail in TASK_RESULTS.details.values())
              for key in ('success', 'already_complete', 'skipped', 'failed')}
    if results:
        print(json.dumps({'result': 'SUMMARY', 'needs_attention': bool(failed), 'accounts': results,
                          'report': f'账号总数 {len(rows)}，成功 {good}，跳过 {skipped}，失败 {failed}'}, ensure_ascii=False))
    timeline('--------------------------------------------------')
    timeline(f'任务统计：账号 {len(rows)}，成功 {good}，跳过 {skipped}，失败 {failed}；'
             f'子任务 {sum(totals.values())}，成功 {totals["success"]}，已完成 {totals["already_complete"]}，'
             f'跳过 {totals["skipped"]}，失败 {totals["failed"]}')
    timeline(f'完成时间：{summary["finishTime"]}；耗时 {summary["durationSeconds"]} 秒；通知：{delivery}；最终状态：{status}')
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(TASK_RESULTS.footer, flush=True)
    return code




import http.client
import stat
from collections.abc import Mapping
from pathlib import Path

BUDDY_TRAVEL_ROOT = '/v2/activity/growth/buddy/travel'
BUDDY_TRAVEL_STATES = {'idle': '空闲', 'traveling': '旅行中', 'arrived': '已到达'}
BUDDY_MODULES = {'checkin': '每日签到', 'travel': 'Buddy 旅行', 'buddy': '搭档信息', 'tasks': '成长计划'}
BUDDY_RUN_SECONDS = 6 * 3600
BUDDY_LEG_SECONDS = 4 * 3600
BUDDY_POLLS_PER_LEG = 3
BUDDY_WRITES_PER_RUN = 8
BUDDY_STATE_MAX_BYTES = 256 * 1024
BUDDY_CST = datetime.timezone(datetime.timedelta(hours=8))
BUDDY_STATUS_TEXT = {'success': '成功', 'partial-failure': '部分失败', 'failure': '失败',
                     'configuration-error': '配置错误'}


class BuddyCompatError(Exception):
    """Safe diagnostic for a single authenticated account operation."""

    def __init__(self, message, *, halted=False, ambiguous=False, code=None):
        super().__init__(message)
        self.halted = halted
        self.ambiguous = ambiguous
        self.code = code


def buddy_uint(value):
    if isinstance(value, str) and re.fullmatch(r'[0-9]{1,18}', value):
        value = int(value)
    if type(value) is not int or not 0 <= value <= 10 ** 18:
        raise BuddyCompatError('服务端积分或计数格式无效')
    return value


def buddy_time(value):
    if type(value) not in (int, float) or not 0 <= value <= 10 ** 18:
        raise BuddyCompatError('服务端旅行时间格式无效')
    return value


def buddy_text(value, private=()):
    if not isinstance(value, str):
        return ''
    value = re.sub(r'https?://\S+', '[链接已隐藏]', value, flags=re.I)
    value = re.sub(r'\b(?:bearer\s+\S+|(?:cookie|token|session|signature|device[_-]?id|phone|mobile)\s*[:=]\s*\S+)',
                   '[已隐藏]', value, flags=re.I)
    value = re.sub(r'(?<!\d)1[3-9]\d{9}(?!\d)|\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b',
                   '[已隐藏]', value, flags=re.I)
    for secret in sorted((item for item in private if isinstance(item, str) and item), key=len, reverse=True):
        value = value.replace(secret, '[已隐藏]')
    return ''.join(character if character.isprintable() else ' ' for character in value).strip()[:160]


def buddy_travel_state(data):
    if (not isinstance(data, Mapping) or not isinstance(data.get('state'), str)
            or data['state'] not in BUDDY_TRAVEL_STATES):
        raise BuddyCompatError('旅行状态响应缺少有效状态')
    value = data.get('daily_limit_reached')
    if value is not None and type(value) is not bool and not (type(value) is int and value in (0, 1)):
        raise BuddyCompatError('旅行次数上限标记格式无效')
    for tick in ('arrive_at', 'server_now'):
        if data.get(tick) is not None:
            buddy_time(data[tick])
    return data


def buddy_travel_locations(data, clean):
    if not isinstance(data, Mapping) or not isinstance(data.get('locations'), list):
        raise BuddyCompatError('服务端未返回旅行地点列表')
    options = []
    for row in data['locations']:
        if not isinstance(row, Mapping):
            raise BuddyCompatError('目的地响应格式无效')
        identifier = buddy_uint(row.get('id'))
        if identifier == 0:
            raise BuddyCompatError('目的地编号无效')
        options.append({'id': identifier, 'name': clean(row.get('name')), 'code': clean(row.get('code')),
                        'reward_credit_max': buddy_uint(row.get('reward_credit_max') or 0),
                        'duration_hours_min': buddy_time(row.get('duration_hours_min') or 0)})
    return options


def buddy_travel_pick(options, strategy, choice):
    if not options:
        raise BuddyCompatError('服务端未返回可出发的目的地')
    if strategy == 'max_reward':
        return max(options, key=lambda row: (row['reward_credit_max'], -row['duration_hours_min']))
    if strategy == 'random':
        return choice(options)
    if not isinstance(strategy, str) or not re.fullmatch(r'fixed:[1-9][0-9]{0,11}', strategy):
        raise BuddyCompatError('旅行地点策略无效')
    chosen = next((row for row in options if row['id'] == int(strategy[6:])), None)
    if chosen is None:
        raise BuddyCompatError('指定目的地不在官方可选列表')
    return chosen


def buddy_travel_run(request, *, depart=False, wait=False, strategy='max_reward', claim_scope='legacy',
                     dry_run=False, emit=None, clean=buddy_text, permitted=lambda: True,
                     monotonic=time.monotonic, wall_time=time.time, sleep=time.sleep, choice=random.choice):
    """Run one account's legacy travel stage, returning its public report block.

    request(path, method, body) returns checked service data. It raises BuddyCompatError
    for API failures. For verification, authorization, or rate limits use halted=True.
    Only a transport error with an unknown write result may set ambiguous=True.
    permitted() can enforce a host-wide deadline or budget; it is checked around waits.
    The claim_scope is fixed when the caller selects the authenticated account mode.
    """
    result = {'module': 'travel', 'rounds': [], 'credits_gained': 0, 'letters': [],
              'state': '', 'waiting_for': None, 'locations': []}
    if dry_run:
        return {**result, 'outcome': 'skipped', 'message': '离线预演，跳过旅行网络请求与等待', 'dry_run': True}

    if emit is None:
        emit = lambda message, status='success': None
    if claim_scope not in ('legacy', 'record'):
        raise BuddyCompatError('旅行领奖模式需要由账号入口确定')

    def guard():
        if not permitted():
            raise BuddyCompatError('运行时限或额度已到，停止旅行阶段', halted=True)

    def call(route, method='GET', body=None):
        guard()
        return request(f'{BUDDY_TRAVEL_ROOT}/{route}', method, body)

    def status():
        data = buddy_travel_state(call('status'))
        emit('旅行状态查询成功 · ' + BUDDY_TRAVEL_STATES[data['state']])
        return data

    def location_name(data):
        row = data.get('location')
        return clean(row.get('name') if isinstance(row, Mapping) else row)

    def claim(data):
        body = {}
        if claim_scope == 'record':
            record = data.get('record_id')
            if type(record) not in (str, int) or record in ('', 0):
                raise BuddyCompatError('已到达但缺少本次旅行记录，停止领奖')
            body['record_id'] = record
        receipt = call('claim', 'POST', body)
        if not isinstance(receipt, Mapping):
            raise BuddyCompatError('缺少旅行奖励回执')
        credit = buddy_uint(receipt.get('reward_credit'))
        name = location_name(data)
        result['credits_gained'] += credit
        result['rounds'].append({'action': 'claim', 'credit': credit, 'location': name})
        result['waiting_for'] = None
        if isinstance(receipt.get('state'), str) and receipt['state'] in BUDDY_TRAVEL_STATES:
            result['state'] = receipt['state']
        emit(f'确认领取旅行奖励 · {name or "旅行地点"} · +{credit} 积分')
        letter = receipt.get('letter')
        if isinstance(letter, Mapping):
            public = {'location': name, 'text': clean(letter.get('text')), 'guide_text': clean(letter.get('guide_text'))}
            if public['text'] or public['guide_text']:
                result['letters'].append(public)
                emit(f'明信片 · {(public["text"] or public["guide_text"])[:80]}')

    outcome = 'skipped'
    message = '达到本轮旅行处理上限'
    overall_deadline = monotonic() + BUDDY_RUN_SECONDS
    waiting_deadline = None
    polls = 0
    departures_blocked = False
    try:
        data = status()
        config_error = None
        locations = []
        try:
            locations = buddy_travel_locations(call('config'), clean)
            result['locations'] = [{key: row[key] for key in ('id', 'name', 'code')} for row in locations]
            emit(f'旅行地点配置查询成功 · {len(locations)} 个地点')
        except BuddyCompatError as error:
            if error.halted:
                raise
            config_error = error
            emit('旅行地点配置未确认', 'warning')

        while len(result['rounds']) < BUDDY_WRITES_PER_RUN and monotonic() < overall_deadline:
            guard()
            state = result['state'] = data['state']
            if state == 'arrived':
                claim(data)
                outcome = 'success'
                message = f'旅行奖励已领取，共获得 {result["credits_gained"]} 积分'
                if not depart or departures_blocked or len(result['rounds']) >= BUDDY_WRITES_PER_RUN:
                    break
                data = status()
                result['state'] = data['state']
                if data['state'] == 'arrived':
                    message = '领奖回读仍显示已到达，本轮停止后续操作'
                    emit(message, 'warning')
                    break
                waiting_deadline, polls = None, 0
                continue

            if state == 'traveling':
                arrive = data.get('arrive_at')
                server_now = data.get('server_now') or wall_time()
                remain = max(0, int(arrive - server_now)) if arrive else None
                name = location_name(data) or '途中'
                result['waiting_for'] = {'remain_seconds': remain, 'location': name}
                message = f'Buddy 正在「{name}」旅行'
                if remain is None:
                    if wait:
                        raise BuddyCompatError('缺少有效到达时间，无法等待')
                    break
                message += f'，预计 {remain} 秒后到达'
                if not wait:
                    break
                if waiting_deadline is None:
                    waiting_deadline = min(overall_deadline, monotonic() + BUDDY_LEG_SECONDS)
                pause = remain + 3
                if pause > waiting_deadline - monotonic() or polls >= BUDDY_POLLS_PER_LEG:
                    message += '，达到本轮等待限制'
                    break
                emit(f'等待旅行到达 · {pause} 秒', 'warning')
                # Check an external budget during a long optional wait. The server is
                # still queried at the old arrival cadence, at most three times per leg.
                until = monotonic() + pause
                while True:
                    guard()
                    remaining = until - monotonic()
                    if remaining <= 0:
                        break
                    sleep(min(remaining, 30))
                data = status()
                polls += 1
                continue

            result['waiting_for'] = None
            if data.get('daily_limit_reached') in (True, 1):
                outcome = 'already' if outcome == 'skipped' else outcome
                message = '今日旅行次数已达上限'
                break
            if not depart or departures_blocked:
                message = '旅行空闲，未启用新的出发操作' if not depart else '已经过回读，本轮不重复发车'
                break
            if data.get('daily_limit_reached') not in (False, 0):
                raise BuddyCompatError('今日旅行次数标记未知，停止派遣')
            if config_error:
                raise config_error
            destination = buddy_travel_pick(locations, strategy, choice)
            try:
                data = buddy_travel_state(call('depart', 'POST', {'location_id': destination['id']}))
            except BuddyCompatError as error:
                if error.halted or not error.ambiguous:
                    raise
                observed = status()
                if observed['state'] in ('traveling', 'arrived') or observed.get('daily_limit_reached') in (True, 1):
                    data = observed
                    departures_blocked = True
                    outcome = 'already' if outcome == 'skipped' else outcome
                    emit('回读确认旅行或今日旅行上限，停止重复派遣', 'already')
                    continue
                raise error
            if data['state'] not in ('traveling', 'arrived'):
                raise BuddyCompatError('出发回执未确认，停止重复派遣')
            name = location_name(data) or destination['name'] or '指定地点'
            duration = data.get('duration_hours')
            result['rounds'].append({'action': 'depart', 'location': name,
                                     'duration_hours': buddy_time(duration) if duration is not None else None})
            result['state'] = data['state']
            outcome = 'success'
            emit(f'已派 Buddy 前往「{name}」')
    except BuddyCompatError as error:
        reason = clean(str(error)) or '旅行操作未确认'
        return {**result, 'outcome': 'failure', 'message': f'旅行处理失败 · {reason}', 'error': reason,
                'exit_code': 1, 'stop_account': error.halted}
    return {**result, 'outcome': outcome, 'message': message}


def buddy_legacy_report(number, modules, seconds, *, dry_run=False, public_uid='', nickname='', clean=buddy_text, now=None):
    """Rebuild the previously emitted JSON report from controlled public module results."""
    def sanitize(value):
        if isinstance(value, str):
            return clean(value)
        if isinstance(value, Mapping):
            return {key: sanitize(item) for key, item in value.items()
                    if isinstance(key, str) and not re.search(r'token|cookie|secret|authorization|device.?id|proxy', key, re.I)}
        if isinstance(value, (list, tuple)):
            return [sanitize(item) for item in value]
        return value

    when = datetime.datetime.now(BUDDY_CST) if now is None else now.astimezone(BUDDY_CST)
    modules = tuple(sanitize(row) for row in modules)
    items = {row['module']: row for row in modules}
    checkin = items.get('checkin', {})
    tasks = items.get('tasks', {})
    todos = [f'{clean(row.get("title"))}（{clean(row.get("progress"))}） +{buddy_uint(row.get("credit", 0))}'
             for row in tasks.get('in_progress', [])]
    todos.extend(f'{clean(row.get("title"))} 未接受 +{buddy_uint(row.get("credit", 0))}'
                 for row in tasks.get('pending_accept', [])[:3])
    return {'skill': 'buddy-credits', 'version': '1.1.0', 'date': when.strftime('%Y-%m-%d'),
            'generated_at': when.strftime('%Y-%m-%d %H:%M:%S'), 'duration_seconds': seconds, 'dry_run': dry_run,
            'account': {'uid': clean(str(public_uid)) if type(public_uid) in (str, int) else '',
                        'nickname': clean(nickname)}, 'account_number': number,
            **{name: items.get(name, {}) for name in ('checkin', 'travel', 'tasks', 'buddy')},
            'summary': {'credits_gained_today': sum(buddy_uint(row.get('credits_gained', 0)) for row in modules),
                        'total_checkin_credits': buddy_uint(checkin.get('total_credits', 0)),
                        'streak_days': buddy_uint(checkin.get('streak_days', 0)),
                        'errors': [clean(row.get('error', row.get('message', '子任务失败')))
                                   for row in modules if row.get('outcome') == 'failure'], 'todos': todos}}


def buddy_report_markdown(report):
    lines = [f'## Buddy 加油站日报 · {report["date"]} · 账号 {report["account_number"]}', '']
    if report['dry_run']:
        lines.append('离线预演')
    for module, label in BUDDY_MODULES.items():
        result = report[module]
        if result:
            lines.append(f'- {label} · {result.get("message", "")} · +{result.get("credits_gained", 0)} 积分')
    lines.append(f'- 本次获得 {report["summary"]["credits_gained_today"]} 积分')
    lines.extend(f'- 待办 · {item}' for item in report['summary']['todos'][:8])
    return '\n'.join(lines)


def buddy_private_open(path, flags):
    descriptor = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    info = os.fstat(descriptor)
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        os.close(descriptor)
        raise BuddyCompatError('Buddy 状态文件须为本人私有普通文件')
    return descriptor


def buddy_saved_counts(directory):
    if not directory:
        raise BuddyCompatError('需要设置 BUDDY_CREDITS_STATE_DIR 并先运行任务')
    try:
        with os.fdopen(buddy_private_open(Path(directory) / 'last-report.json', os.O_RDONLY), 'rb') as handle:
            raw = handle.read(BUDDY_STATE_MAX_BYTES + 1)
        if len(raw) > BUDDY_STATE_MAX_BYTES:
            raise ValueError
        stored = json.loads(raw)
        counts = {name: stored[name] for name in ('accounts_total', 'accounts_success', 'accounts_failed')}
        if (any(type(value) is not int or value < 0 for value in counts.values())
                or counts['accounts_total'] != counts['accounts_success'] + counts['accounts_failed']):
            raise ValueError
        counts['status_text'] = BUDDY_STATUS_TEXT[stored['status']]
        if (result := stored.get('account_results')) is not None:
            result = {key: result[key] for key in ('success', 'already', 'skipped', 'failure')}
            if (any(type(value) is not int or value < 0 for value in result.values())
                    or sum(result.values()) != counts['accounts_total'] or result['failure'] != counts['accounts_failed']):
                raise ValueError
            counts['account_results'] = result
    except (OSError, TypeError, ValueError, KeyError, RecursionError):
        raise BuddyCompatError('没有可重发的有效账号摘要') from None
    return counts


def buddy_save_reports(directory, summary, reports):
    """Write the old report and ledger filenames with their numeric/state schemas."""
    if not directory or not reports or summary.get('dry_run') or any(row['dry_run'] for row in reports):
        return
    path = Path(directory)
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
        raise BuddyCompatError('Buddy 状态目录须由本人拥有且其他用户不可写入')
    count_keys = ('accounts_total', 'accounts_success', 'accounts_failed', 'credits_gained', 'exit_code')
    stored = {key: buddy_uint(summary[key]) for key in count_keys}
    stored.update({'application_key': 'wh930303/buddy-credits::buddy', 'status': summary['status'],
                   'status_text': BUDDY_STATUS_TEXT[summary['status']], 'dry_run': False})
    stored['tasks'] = {key: buddy_uint(summary.get('tasks', {}).get(key, 0))
                       for key in ('total', 'success', 'already', 'skipped', 'failure')}
    if (result := summary.get('account_results')) is not None:
        stored['account_results'] = {key: buddy_uint(result[key]) for key in ('success', 'already', 'skipped', 'failure')}
    ledger = [{'date': report['date'], 'at': report['generated_at'],
               'gained': buddy_uint(report['summary']['credits_gained_today']),
               **{label: buddy_uint(report[label].get('credits_gained', 0)) for label in ('checkin', 'travel', 'tasks')},
               'dry_run': False} for report in reports]
    if not all(isinstance(line['date'], str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', line['date'])
               and isinstance(line['at'], str) and re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}', line['at'])
               for line in ledger):
        raise BuddyCompatError('Buddy 状态时间须为规范脱敏日期')
    report_path = path / 'last-report.json'
    ledger_path = path / 'ledger.jsonl'
    lock_path = path / '.buddy-credits-state.lock'
    with os.fdopen(buddy_private_open(lock_path, os.O_RDWR | os.O_CREAT), 'a') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        if report_path.exists() or report_path.is_symlink():
            os.close(buddy_private_open(report_path, os.O_RDONLY))
        fd, temporary = tempfile.mkstemp(prefix='.buddy-credits-report-', dir=path)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                json.dump(stored, handle, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            with os.fdopen(buddy_private_open(ledger_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND), 'a', encoding='utf-8') as handle:
                handle.write(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in ledger))
            os.replace(temporary, report_path)
        finally:
            Path(temporary).unlink(missing_ok=True)


BUDDY_CREDITS_DISPLAY = 'Buddy 加油站积分助手'
BUDDY_CREDITS_SELECTORS = ('b9568e36a63bbfb0', 'buddy_credits.py', 'scripts/buddy_credits.py')
BUDDY_CREDITS_ORIGINS = ('https://copilot.tencent.com', 'https://www.codebuddy.cn')
BUDDY_CHECKIN_STATUS = '/v2/billing/meter/checkin-activity-status'
BUDDY_CHECKIN_CLAIM = '/v2/billing/meter/daily-checkin'
BUDDY_PROFILE = '/v2/activity/growth/buddy/info'
BUDDY_TASKS = '/v2/activity/growth/tasks'
BUDDY_TASK_ACCEPT = BUDDY_TASKS + '/accept'
BUDDY_READ_ROUTES = {BUDDY_CHECKIN_STATUS: 'POST', BUDDY_PROFILE: 'GET', BUDDY_TASKS: 'GET',
                     BUDDY_TRAVEL_ROOT + '/status': 'GET', BUDDY_TRAVEL_ROOT + '/config': 'GET'}
BUDDY_WRITE_ROUTES = {BUDDY_CHECKIN_CLAIM, BUDDY_TASK_ACCEPT,
                      BUDDY_TRAVEL_ROOT + '/depart', BUDDY_TRAVEL_ROOT + '/claim'}
BUDDY_TASK_CLAIM_PATTERN = re.compile(re.escape(BUDDY_TASKS) + r'/[a-zA-Z0-9_.-]{1,128}/claim\Z')
BUDDY_CREDITS_STAGES = ('configuration', *BUDDY_MODULES)
BUDDY_CREDITS_ICONS = {'success': '✅', 'already': '☑️', 'skipped': '⏭️', 'warning': '⚠️', 'failure': '❌'}


class BuddyArgParser(argparse.ArgumentParser):
    def error(self, message):
        raise BuddyCompatError('Buddy 命令行参数无效，请核对 --help')


class BuddyNoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def buddy_credits_flag(env, name):
    raw = env.get(name, '0').strip().lower()
    if raw not in ('', '0', 'false', 'no', 'off', '1', 'true', 'yes', 'on'):
        raise BuddyCompatError(f'{name} 不是有效开关')
    return raw in ('1', 'true', 'yes', 'on')


def buddy_credits_arguments(argv, env):
    parser = BuddyArgParser(description=BUDDY_CREDITS_DISPLAY, allow_abbrev=False)
    parser.add_argument('command', nargs='?', choices=('run', 'doctor', 'notify'), default='run')
    parser.add_argument('--version', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--only')
    parser.add_argument('--location')
    parser.add_argument('--depart', action='store_true', default=None)
    parser.add_argument('--wait', action='store_true', default=None)
    tasks = parser.add_mutually_exclusive_group()
    tasks.add_argument('--accept-tasks', action='store_true', default=None)
    tasks.add_argument('--no-accept-tasks', dest='accept_tasks', action='store_false')
    parser.add_argument('--notify', action='store_true')
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument('--json', action='store_true')
    formats.add_argument('--markdown', action='store_true')
    parser.add_argument('-v', '--verbose', action='store_true')
    args = parser.parse_args(argv)
    args.dry_run = args.dry_run or buddy_credits_flag(env, 'BUDDY_CREDITS_DRY_RUN') or buddy_credits_flag(env, 'WORKBUDDY_DRY_RUN')
    if args.version or args.command in ('doctor', 'notify'):
        args.modules = tuple(BUDDY_MODULES)
        return args
    only = (args.only if args.only is not None else env.get('BUDDY_CREDITS_ONLY', '')).strip().lower()
    only = {'signin': 'checkin', '签到': 'checkin', '旅行': 'travel', 'task': 'tasks', '任务': 'tasks'}.get(only, only)
    if only and only not in BUDDY_MODULES:
        raise BuddyCompatError('Buddy 指定模块不受支持')
    args.modules = (only,) if only else tuple(BUDDY_MODULES)
    args.location = args.location if args.location is not None else env.get('BUDDY_CREDITS_LOCATION', 'max_reward')
    if args.location not in ('max_reward', 'random') and not re.fullmatch(r'fixed:[1-9][0-9]{0,11}', args.location):
        raise BuddyCompatError('Buddy 出发地点策略无效')
    for field, variable in (('depart', 'BUDDY_CREDITS_DEPART'), ('wait', 'BUDDY_CREDITS_WAIT'),
                            ('accept_tasks', 'BUDDY_CREDITS_ACCEPT_TASKS')):
        if getattr(args, field) is None:
            setattr(args, field, buddy_credits_flag(env, variable))
    return args


def buddy_session_field(value):
    if type(value) is int:
        value = str(value)
    if not isinstance(value, str) or not value or any(not 33 <= ord(character) <= 126 for character in value):
        raise BuddyCompatError('Buddy 会话凭据格式无效')
    return value


def buddy_credits_session(raw, *, source):
    if isinstance(raw, str):
        if raw.startswith('{'):
            try:
                raw = json.loads(raw)
            except (ValueError, RecursionError):
                raise BuddyCompatError('Buddy 会话 JSON 无法解析') from None
        elif source == 'legacy':
            uid, separator, token = raw.partition('|')
            if separator:
                return {'uid': buddy_session_field(uid.strip()), 'token': buddy_session_field(token),
                        'enterprise': '', 'expiry': 0, 'claim_scope': 'legacy'}
    if not isinstance(raw, Mapping):
        raise BuddyCompatError('Buddy 账号须为单行 JSON 或 uid|accessToken')
    if 'auth' in raw or 'account' in raw:
        auth, account = raw.get('auth'), raw.get('account')
        if not isinstance(auth, Mapping) or not isinstance(account, Mapping):
            raise BuddyCompatError('Buddy 会话 JSON 须有 account 和 auth')
    elif source == 'canonical':
        auth, account = raw, raw
    else:
        raise BuddyCompatError('旧 Buddy 会话 JSON 须有 account 和 auth')
    domain = auth.get('domain') or account.get('domain') or ''
    region = account.get('region') or raw.get('region') or ''
    if (not isinstance(domain, str) or not isinstance(region, str) or domain.lower().endswith(('.codebuddy.com', '.ai'))
            or isinstance(domain, str) and domain.lower() in ('codebuddy.com', 'workbuddy.ai')
            or region.strip().lower() not in ('', 'cn', 'mainland')):
        raise BuddyCompatError('Buddy 加油站需要本人国内版会话')
    inactive = raw.get('disabled') is True or raw.get('excluded') is True or raw.get('enabled') is False
    expiry = auth.get('expiresAt') or 0
    if type(expiry) is not int or expiry < 0:
        raise BuddyCompatError('Buddy 会话过期时间须为毫秒时间戳')
    if source == 'canonical' and 0 < expiry < 10 ** 11:
        expiry *= 1000
    tenant = account.get('enterpriseId') or account.get('enterprise_id')
    return {'uid': buddy_session_field(account.get('uid') or account.get('userId')),
            'token': buddy_session_field(auth.get('accessToken') or auth.get('access_token')),
            'enterprise': buddy_session_field(tenant) if tenant not in (None, '') else '', 'expiry': expiry,
            'claim_scope': 'legacy' if source in ('legacy', 'file') else 'record', 'inactive': inactive}


def buddy_credits_inputs(env, dry_run):
    canonical = [(value.strip(), 'canonical') for value in env.get('WORKBUDDY_SIGNIN_ACCOUNTS', '').splitlines() if value.strip()]
    legacy = [(value.strip(), 'legacy') for value in env.get('BUDDY_CREDITS_ACCOUNTS', '').splitlines() if value.strip()]
    directory = env.get('BUDDY_CREDITS_AUTH_FILE', '').strip()
    if not legacy and directory and not canonical:
        if dry_run:
            raise BuddyCompatError('预演请提供占位 Buddy 会话，跳过读取真实会话文件')
        try:
            with os.fdopen(buddy_private_open(Path(directory).expanduser(), os.O_RDONLY), 'rb') as handle:
                body = handle.read(32769)
            if len(body) > 32768:
                raise ValueError
            legacy.append((json.loads(body), 'file'))
        except (OSError, ValueError, RecursionError):
            raise BuddyCompatError('Buddy 会话文件无法安全读取') from None
    if not canonical and not legacy:
        raise BuddyCompatError('请配置本人 WorkBuddy 或 Buddy 加油站会话')
    return canonical + legacy


def buddy_service_denied(code, payload):
    if code in (401, 403, 429):
        return True
    if not isinstance(payload, Mapping):
        return False
    notes = ' '.join(value for key in ('message', 'msg', 'errorMessage') if isinstance(value := payload.get(key), str))
    return bool(re.search(r'验证码|安全验证|设备验证|风控|频繁|限流|captcha|rate.limit|verification required', notes, re.I))


def buddy_credits_transport(session, env, emit=None):
    """The legacy domestic API allowlist with no write retry or verification fallback."""
    proxy = env.get('HTTPS_PROXY') or env.get('https_proxy')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({'https': proxy} if proxy else {}), BuddyNoRedirect())
    headers = {'Authorization': 'Bearer ' + session['token'], 'X-User-Id': session['uid'],
               'Content-Type': 'application/json', 'Accept': 'application/json', 'User-Agent': 'buddy-credits/1.1.0'}
    if session['enterprise']:
        headers.update({'X-Enterprise-Id': session['enterprise'], 'X-Tenant-Id': session['enterprise']})

    def request(path, method, body):
        reading = BUDDY_READ_ROUTES.get(path) == method
        writing = method == 'POST' and (path in BUDDY_WRITE_ROUTES or BUDDY_TASK_CLAIM_PATTERN.fullmatch(path))
        if not reading and not writing:
            raise BuddyCompatError('Buddy 请求未匹配已核对的业务路径', halted=True)
        if writing and '/tasks/' in path and path.split('/')[-2] in ('.', '..'):
            raise BuddyCompatError('Buddy 任务编号无效', halted=True)
        if body is not None and not isinstance(body, Mapping):
            raise BuddyCompatError('Buddy 请求参数须为 JSON 对象')
        encoded = json.dumps({} if body is None else body).encode()
        origins = ('https://www.workbuddy.cn',) if session['claim_scope'] == 'record' else BUDDY_CREDITS_ORIGINS
        domains = origins if reading else origins[:1]
        for index, base in enumerate(domains, 1):
            if emit:
                emit(f'官方请求 {method} · 服务 {index}')
            try:
                word = urllib.request.Request(base + path, data=encoded, method=method, headers=headers)
                with opener.open(word, timeout=20) as response:
                    status = response.status
                    raw = response.read(1048577)
            except urllib.error.HTTPError as error:
                status = error.code
                if status in (401, 403, 429):
                    if error.fp is not None:
                        error.close()
                    raise BuddyCompatError(f'官方会话或访问受限 · HTTP {status}', halted=True, code=status) from None
                with error:
                    raw = error.read(1048577)
                if status == 404 and reading and index == 1:
                    continue
            except (OSError, http.client.HTTPException):
                if reading and index == 1:
                    continue
                raise BuddyCompatError('服务暂时不可达' if reading else '请求中断，写入结果未确认',
                                       ambiguous=bool(writing)) from None
            if status in (401, 403, 429):
                raise BuddyCompatError(f'官方会话或访问受限 · HTTP {status}', halted=True, code=status)
            if len(raw) > 1048576:
                raise BuddyCompatError('Buddy 响应超出大小限制')
            try:
                envelope = json.loads(raw)
            except (ValueError, RecursionError):
                raise BuddyCompatError('Buddy 未返回有效 JSON', ambiguous=bool(writing and 200 <= status < 300)) from None
            if not isinstance(envelope, Mapping):
                raise BuddyCompatError('Buddy 响应格式无效')
            code = envelope.get('code')
            if isinstance(code, str) and re.fullmatch(r'[0-9]{1,10}', code):
                code = int(code)
            if not 200 <= status < 300 or type(code) is not int or code not in (0, 200):
                raise BuddyCompatError('Buddy 服务未确认业务成功', halted=buddy_service_denied(code, envelope), code=code)
            payload = envelope.get('data')
            if not isinstance(payload, Mapping):
                raise BuddyCompatError('Buddy 成功响应缺少数据')
            return payload
        raise BuddyCompatError('暂未取得可用的 Buddy 官方服务入口')

    return request


def buddy_required_object(value, label):
    if not isinstance(value, Mapping):
        raise BuddyCompatError(f'{label}回执数据不完整')
    return value


def buddy_state_bit(value, *, default=None):
    if value is None:
        return default
    if type(value) is bool or type(value) is int and value in (0, 1):
        return bool(value)
    raise BuddyCompatError('服务端布尔状态格式无效')


def buddy_credits_amount(data, *fields):
    for field in fields:
        if data.get(field) is not None:
            return buddy_uint(data[field])
    raise BuddyCompatError('服务端未提供可核对的积分')


def buddy_credits_checkin(request, emit, clean, *, read_only=False):
    def status():
        record = buddy_required_object(request(BUDDY_CHECKIN_STATUS, 'POST', {}), '签到状态')
        active = buddy_state_bit(record.get('active'))
        checked = buddy_state_bit(record.get('today_checked_in'), default=False if active is False else None)
        if active is None or checked is None:
            raise BuddyCompatError('签到状态缺少官方标记')
        data = {'module': 'checkin', 'active': active, 'already_checked': checked, 'credits_gained': 0, 'action': 'skipped',
                'theme_name': clean(record.get('theme_name')), 'season': clean(record['season']) if isinstance(record.get('season'), str) else record.get('season')}
        for key in ('streak_days', 'daily_credit', 'today_credit', 'total_credits', 'week_checkin_days', 'streak_bonus_credit'):
            data[key] = buddy_uint(record.get(key) or 0)
        emit(f'签到状态查询成功 · 连签 {data["streak_days"]} 天 · 累计 {data["total_credits"]} 积分')
        return data

    record = status()
    if read_only:
        return {**record, 'outcome': 'success', 'message': '只读自检通过'}
    if record['already_checked']:
        return {**record, 'outcome': 'already', 'message': '官方确认今日已签到'}
    if not record['active']:
        return {**record, 'outcome': 'skipped', 'message': '签到活动未开启'}
    try:
        receipt = buddy_required_object(request(BUDDY_CHECKIN_CLAIM, 'POST', {}), '签到')
        if buddy_state_bit(receipt.get('today_checked_in')) is False:
            raise BuddyCompatError('签到响应未明确确认今日签到', ambiguous=True)
        amount = buddy_credits_amount(receipt, 'credit', 'credits', 'reward_credit')
    except BuddyCompatError as error:
        if error.halted or not (error.ambiguous or error.code == 10001):
            raise
        emit('签到结果待确认，回读一次官方状态', 'warning')
        record = status()
        if record['already_checked']:
            return {**record, 'outcome': 'already', 'message': '回读确认今日已签到'}
        raise BuddyCompatError('回读未确认签到，停止重复领取') from None
    return {**record, 'action': 'claimed', 'already_checked': True, 'credits_gained': amount,
            'streak_days': buddy_uint(receipt.get('streak_days', record['streak_days'] + 1)),
            'total_credits': buddy_uint(receipt.get('total_credits', record['total_credits'])),
            'outcome': 'success', 'message': f'签到成功，获得 {amount} 积分'}


def buddy_credits_profile(request, emit, clean, *, read_only=False):
    data = buddy_required_object(request(BUDDY_PROFILE, 'GET', None), 'Buddy 资料')
    buddy = buddy_required_object(data.get('buddy'), 'Buddy 资料')
    public = {key: clean(buddy.get(key)) for key in ('name', 'personality', 'rarity', 'soul_desc')}
    if not any(public.values()):
        raise BuddyCompatError('Buddy 未返回可核对资料')
    public['soul_desc'] = public['soul_desc'][:80]
    message = ' · '.join(value for field in ('name', 'rarity', 'personality') if (value := public[field]))
    return {'module': 'buddy', 'ok': True, 'outcome': 'success', **public,
            'message': '只读自检通过' if read_only else f'Buddy 资料查询成功{(" · " + message) if message else ""}'}


def buddy_valid_task_code(value):
    if not isinstance(value, str) or value in ('.', '..') or not re.fullmatch(r'[A-Za-z0-9_.-]{1,128}', value):
        raise BuddyCompatError('Buddy 任务编号格式无效')
    return value


def buddy_read_tasks(request):
    payload = buddy_required_object(request(BUDDY_TASKS, 'GET', None), '任务列表')
    rows = payload.get('tasks')
    if not isinstance(rows, list):
        raise BuddyCompatError('服务端未返回成长任务列表')
    return rows


def buddy_accepted_tasks(request, requested, emit):
    confirmed = set()
    accepted_states = {'accepted', 'in_progress', 'completed', 'claimed'}
    try:
        data = request(BUDDY_TASK_ACCEPT, 'POST', {'task_codes': requested})
    except BuddyCompatError as error:
        if error.halted or not error.ambiguous:
            raise
        data = {}
    if isinstance(data, Mapping) and isinstance(data.get('results'), list):
        seen = set()
        duplicates = set()
        for row in data['results']:
            if not isinstance(row, Mapping) or not isinstance(value := row.get('task_code'), str) or value not in requested:
                continue
            if value in seen:
                duplicates.add(value)
            seen.add(value)
            state, ok, code = row.get('accept_status'), row.get('ok', row.get('success')), row.get('code')
            if (ok is not None and ok is not True) or (code is not None and code not in (0, '0')):
                continue
            if (state is None or isinstance(state, str) and state in accepted_states) and (
                    ok is True or code in (0, '0') or isinstance(state, str) and state in accepted_states):
                confirmed.add(value)
        confirmed.difference_update(duplicates)
    if len(confirmed) < len(requested):
        emit('接受回执待确认，回读一次官方任务列表', 'warning')
        for row in buddy_read_tasks(request):
            if isinstance(row, Mapping) and isinstance(code := row.get('task_code'), str) and code in requested:
                state = row.get('accept_status')
                if isinstance(state, str) and state in accepted_states:
                    confirmed.add(code)
    return confirmed


def buddy_credits_tasks(request, emit, clean, *, accept_tasks=False, read_only=False):
    rows = buddy_read_tasks(request)
    result = {'module': 'tasks', 'total': len(rows), 'claimed': [], 'pending_accept': [], 'in_progress': [],
              'claimable_credits': 0, 'credits_gained': 0, 'accepted': [], 'errors': []}
    if read_only:
        return {**result, 'outcome': 'success', 'message': f'只读自检通过 · {len(rows)} 项任务'}
    seen = {}
    for row in rows:
        try:
            task = buddy_required_object(row, '成长任务')
            code = buddy_valid_task_code(task.get('task_code'))
        except BuddyCompatError as exc:
            result['errors'].append({'task_code': '', 'msg': str(exc)})
            continue
        if code in seen:
            result['errors'].append({'task_code': clean(code), 'msg': '重复编号，已跳过所有同编号任务'})
            seen[code] = None
        else:
            seen[code] = task
    to_accept = []
    to_claim = []
    for code, row in seen.items():
        if row is None:
            continue
        try:
            info = {'task_code': clean(code), 'title': clean(row.get('title')), 'credit': buddy_uint(row.get('reward_credit') or 0)}
            status = row.get('accept_status')
            if status == 'claimed':
                result['claimed'].append(info)
            elif status == 'not_accepted':
                result['pending_accept'].append(info)
                if not buddy_state_bit(row.get('locked'), default=False):
                    to_accept.append(code)
            elif status in ('accepted', 'in_progress', 'completed'):
                progress = buddy_required_object(row.get('progress') or {}, '成长任务进度')
                current, target = [buddy_uint(progress.get(field, 0)) for field in ('current', 'target')]
                if status == 'completed' or target > 0 and current >= target:
                    to_claim.append((code, info))
                    result['claimable_credits'] += info['credit']
                else:
                    result['in_progress'].append({**info, 'progress': f'{current}/{target}'})
            else:
                raise BuddyCompatError('服务端任务状态未知，跳过该动作')
        except BuddyCompatError as exc:
            result['errors'].append({'task_code': clean(code), 'msg': str(exc)})

    def failure(code, error):
        result['errors'].append({'task_code': clean(code), 'msg': clean(str(error))})
        emit(clean(str(error)), 'failure')
        return {**result, 'outcome': 'failure', 'message': '成长计划服务请求停止', 'stop_account': True}

    if accept_tasks and to_accept:
        try:
            accepted = buddy_accepted_tasks(request, to_accept, emit)
        except BuddyCompatError as error:
            if error.halted or error.ambiguous:
                return failure('', error)
            result['errors'].append({'task_code': '', 'msg': clean(str(error))})
        else:
            result['accepted'] = [clean(code) for code in to_accept if code in accepted]
            if len(accepted) != len(to_accept):
                result['errors'].append({'task_code': '', 'msg': '部分任务接受回执未确认'})
            if accepted:
                emit(f'确认接受 {len(accepted)} 个任务')
    elif to_accept:
        emit(f'{len(to_accept)} 个任务可接受，本轮未授权接受', 'skipped')

    paid = 0
    for code, row in to_claim:
        try:
            payload = buddy_required_object(request(f'{BUDDY_TASKS}/{code}/claim', 'POST', {}), '成长奖励')
            credit = buddy_credits_amount(payload, 'credit', 'reward_credit', 'credits')
        except BuddyCompatError as error:
            if error.halted or error.ambiguous:
                return failure(code, error)
            result['errors'].append({'task_code': clean(code), 'msg': clean(str(error))})
            continue
        paid += 1
        result['claimed'].append({**row, 'credit': credit})
        result['credits_gained'] += credit
        emit(f'确认领取成长奖励 · {row["title"] or row["task_code"]} · +{credit} 积分')
    outcome = ('failure' if result['errors'] else 'success' if paid or result['accepted']
               else 'already' if result['claimed'] else 'skipped')
    return {**result, 'outcome': outcome,
            'message': f'成长计划 · 本轮确认领取 {paid} 项 · 获得 {result["credits_gained"]} 积分'}


def buddy_public_identity(data, clean):
    if not isinstance(data, Mapping):
        return '', ''
    rows = [data]
    if isinstance(account := data.get('account'), Mapping):
        rows.insert(0, account)
    uid = nickname = ''
    for row in rows:
        for key in ('public_uid', 'publicUid', 'publicUID'):
            value = row.get(key)
            if not uid and type(value) in (str, int):
                uid = clean(str(value))
        for key in ('nickname', 'display_name', 'displayName', 'username', 'userName'):
            if not nickname:
                nickname = clean(row.get(key))
    return uid, nickname


def buddy_credits_main(argv=None, *, env=None, request_factory=buddy_credits_transport,
                       notify=None, footer_from=None, permitted=lambda: True, operations=None,
                       stdout=None, stderr=None, monotonic=time.monotonic, wall_time=time.time, sleep=time.sleep):
    """Compatibility main. WorkBuddy may inject its existing transport and stage adapters.

    `notify(title, body, dry, default_listed, selectors)` is the canonical delivery
    function, and `footer_from(dry_run=...)` is the shared random_text function.
    `operations` can override checkin, buddy, and tasks using the callback signatures
    above. Implement result blocks under the old report keys, keeping stop_account.
    """
    if footer_from is None:
        footer_from = globals().get('random_text')
    if not callable(footer_from):
        raise BuddyCompatError('Buddy 入口需要 WorkBuddy 的共享汇总文案方法')
    argv = sys.argv[1:] if argv is None else list(argv)
    env = os.environ if env is None else env
    stdout = sys.stdout if stdout is None else stdout
    stderr = sys.stderr if stderr is None else stderr
    begin = monotonic()
    started = datetime.datetime.now(BUDDY_CST)
    args = None
    parse_error = ''
    help_requested = False
    try:
        args = buddy_credits_arguments(argv, env)
    except SystemExit as error:
        help_requested = error.code == 0
        if not help_requested:
            parse_error = 'Buddy 命令行参数无效'
    except BuddyCompatError as error:
        parse_error = str(error)
    stream = stderr if args and (args.json or args.markdown) else stdout
    dry = bool(args and args.dry_run) or '--dry-run' in argv or env.get('BUDDY_CREDITS_DRY_RUN', '').strip().lower() in ('1', 'true', 'yes', 'on')
    command = args.command if args else 'run'
    report_directory = env.get('BUDDY_CREDITS_STATE_DIR', '').strip()

    def log(message):
        _ql_log_print(f'[{datetime.datetime.now(BUDDY_CST):%H:%M:%S}] {message}', file=stream, flush=True)

    log(f'========== {BUDDY_CREDITS_DISPLAY} ==========')
    log(f'开始时间 {started:%Y-%m-%d %H:%M:%S}（北京时间）')
    log('运行模式 ' + ('离线预演' if dry else {'run': '正式执行', 'doctor': '只读自检', 'notify': '重发摘要'}[command]))
    if args and args.version:
        _ql_log_print('buddy-credits 1.1.0', file=stdout)
        help_requested = True

    counts = dict.fromkeys(('total', 'success', 'already', 'skipped', 'failure'), 0)
    account_results = dict.fromkeys(('success', 'already', 'skipped', 'failure'), 0)
    dry_validated = 0
    operations = {'checkin': buddy_credits_checkin, 'buddy': buddy_credits_profile, 'tasks': buddy_credits_tasks,
                  **(operations or {})}
    rows = []
    reports = []
    report_failures = 0
    successes = failures = total = 0
    saved = None
    if not help_requested and not parse_error:
        try:
            if command == 'notify':
                if not dry:
                    saved = buddy_saved_counts(report_directory)
                    total, successes, failures = [saved[key] for key in ('accounts_total', 'accounts_success', 'accounts_failed')]
                    account_results.update(saved.get('account_results', {'success': successes, 'failure': failures}))
            else:
                rows = buddy_credits_inputs(env, dry)
                total = len(rows)
        except BuddyCompatError as error:
            parse_error = str(error)
    log(f'账号总数 {total}')

    seen = set()
    inactive = set()
    legacy_scopes = set()
    for row, source in rows:
        try:
            session = buddy_credits_session(row, source=source)
        except BuddyCompatError:
            continue
        scope = (session['uid'], session['enterprise'])
        if session['claim_scope'] == 'legacy':
            legacy_scopes.add(scope)
        if session.get('inactive'):
            inactive.add(scope)
    for account, (line, source) in enumerate(rows, 1):
        allowance = True
        results = []
        uid = nickname = ''
        clock = monotonic()
        clean = buddy_text
        log(f'处理账号 {account}/{total}')

        def do_stage(number, name, callback):
            tick = monotonic()
            log(f'账号 {account} · 第 {number} 阶段 · {name}开始')
            try:
                record = callback()
            except BuddyCompatError as error:
                message = clean(str(error)) or '服务未确认业务结果'
                record = {'outcome': 'failure', 'message': message, 'error': message, 'stop_account': error.halted or error.ambiguous}
            duration = monotonic() - tick
            state = record['outcome']
            log(f'{BUDDY_CREDITS_ICONS[state]} 账号 {account} · 第 {number} 阶段 · {name} · {record["message"]}，耗时 {duration:.2f} 秒')
            return record

        def configuration():
            nonlocal session, clean, allowance, duplicate
            session = buddy_credits_session(line, source=source)
            def remove_private(value):
                text = buddy_text(value, (session['token'], session['enterprise']))
                return re.sub(r'(?<!\w)' + re.escape(session['uid']) + r'(?!\w)', '[已隐藏]', text)

            clean = remove_private
            identity = (session['uid'], session['enterprise'])
            if identity in legacy_scopes:
                # Select the old protocol independently from the winning credential.
                session['claim_scope'] = 'legacy'
            if identity in inactive:
                allowance = False
                return {'outcome': 'skipped', 'message': '同一账号与企业范围已停用'}
            if not dry and session['expiry'] and session['expiry'] <= wall_time() * 1000:
                raise BuddyCompatError('Buddy 会话已过期，请重新登录后更新')
            if identity in seen:
                duplicate = True
                allowance = False
                return {'outcome': 'skipped', 'message': '同一国内账号及企业范围已配置'}
            seen.add(identity)
            return {'outcome': 'success', 'message': '凭据格式校验通过'}

        duplicate = False
        session = None
        auth = do_stage(1, '凭据校验', configuration)
        if auth['outcome'] == 'failure':
            report_failures += 1
            results.append({'module': 'configuration', **auth})
            allowance = False
        if auth['outcome'] == 'skipped':
            results.append({'module': 'configuration', **auth})
        real = None
        if session and not dry and allowance:
            try:
                real = request_factory(session, env, log if args.verbose else None)
            except (BuddyCompatError, OSError, ValueError, TypeError):
                message = 'Buddy 请求环境校验未通过'
                log(f'❌ 账号 {account} · {message}')
                results.append({'module': 'configuration', 'outcome': 'failure', 'message': message})
                allowance = False

        def request(path, method, body):
            nonlocal uid, nickname
            if not permitted():
                raise BuddyCompatError('运行时限或额度已到，停止后续官方请求', halted=True)
            payload = real(path, method, body)
            public_uid, public_nickname = buddy_public_identity(payload, clean)
            uid, nickname = uid or public_uid, nickname or public_nickname
            return payload

        for stage, module in enumerate(args.modules, 2):
            if not allowance:
                break

            def emit(message, status='success'):
                log(f'{BUDDY_CREDITS_ICONS[status]} 账号 {account} · 第 {stage} 阶段 · {clean(message)}')

            def run_module():
                if not permitted():
                    raise BuddyCompatError('运行时限或额度已到，停止后续阶段', halted=True)
                if dry:
                    plan = {'checkin': '查询签到状态', 'travel': '查询旅行状态', 'buddy': '读取搭档资料', 'tasks': '读取成长进度'}[module]
                    if command == 'run':
                        if module == 'checkin':
                            plan += '，未签到时领取'
                        if module == 'travel':
                            plan += '，抵达时领取' + ('，可派遣' if args.depart else '') + ('，可等待' if args.wait else '')
                        if module == 'tasks':
                            plan += '，领取已达标奖励' + ('，可接受新任务' if args.accept_tasks else '')
                    return {'outcome': 'skipped', 'message': '离线预演 · ' + plan, 'dry_run': True}
                if module == 'travel':
                    if command == 'doctor':
                        request(BUDDY_TRAVEL_ROOT + '/status', 'GET', None)
                        return {'outcome': 'success', 'message': '只读自检通过'}
                    return buddy_travel_run(request, depart=args.depart, wait=args.wait, strategy=args.location,
                                            claim_scope=session['claim_scope'], emit=emit, clean=clean, permitted=permitted,
                                            monotonic=monotonic, wall_time=wall_time, sleep=sleep)
                operation = operations[module]
                options = {'read_only': command == 'doctor'}
                if module == 'tasks':
                    options['accept_tasks'] = command == 'run' and args.accept_tasks
                return operation(request, emit, clean, **options)

            result = {'module': module, **do_stage(stage, BUDDY_MODULES[module], run_module)}
            results.append(result)
            allowance = not result.get('stop_account', False)
        recorded = {result['outcome'] for result in results}
        failed = 'failure' in recorded
        account_outcome = ('failure' if failed else 'skipped' if dry or auth['outcome'] == 'skipped'
                           else 'success' if 'success' in recorded else 'already' if 'already' in recorded else 'skipped')
        account_results[account_outcome] += 1
        dry_validated += int(dry and auth['outcome'] == 'success' and not failed)
        failures += failed
        successes += not failed
        for item in results:
            counts['total'] += 1
            counts[item['outcome']] += 1
        reports.append(buddy_legacy_report(account, results, round(monotonic() - clock, 2), dry_run=dry,
                                           public_uid=uid, nickname=nickname, clean=clean))
        account_label = {'success': '业务成功', 'already': '已完成', 'skipped': '跳过', 'failure': '失败'}[account_outcome]
        if dry and auth['outcome'] == 'success' and not failed:
            account_label = '预演已校验'
        elif duplicate:
            account_label = '重复账号跳过'
        log(f'{BUDDY_CREDITS_ICONS[account_outcome]} 账号 {account}结果 · {account_label} · 耗时 {monotonic() - clock:.2f} 秒')

    if parse_error or report_failures and report_failures == total:
        status, exit_code = 'configuration-error', 2
    elif help_requested:
        status, exit_code = 'help', 0
    elif failures and command != 'notify':
        status, exit_code = ('partial-failure' if successes else 'failure'), 1
    else:
        status, exit_code = ('dry-run' if dry else 'success'), 0
    label = BUDDY_STATUS_TEXT.get(status, {'dry-run': '断网预演完成', 'help': '帮助'}.get(status, '已结束'))
    if parse_error:
        log('❌ 配置校验 · ' + parse_error)
    if args and args.json and reports:
        print(json.dumps(reports[0] if len(reports) == 1 else reports, ensure_ascii=False, indent=2), file=stdout)
    elif args and args.markdown and reports:
        _ql_log_print('\n\n'.join(buddy_report_markdown(report) for report in reports), file=stdout)

    summary = {'application_key': 'wh930303/buddy-credits::buddy', 'status': status, 'status_text': label, 'dry_run': dry,
               'accounts_total': total, 'accounts_success': successes, 'accounts_failed': failures, 'tasks': counts,
               'account_results': account_results, 'accounts_dry_run_verified': dry_validated,
               'credits_gained': sum(report['summary']['credits_gained_today'] for report in reports), 'exit_code': exit_code}
    if reports and command == 'run' and report_directory and not dry:
        try:
            buddy_save_reports(report_directory, summary, reports)
        except (OSError, ValueError, BuddyCompatError):
            log('⚠️ 未能保存 Buddy 摘要或积分账本')
    delivery = '已关闭' if not dry else '断网预演跳过投递'
    text_result = footer_from(dry_run=dry or help_requested or bool(parse_error))
    footer = text_result[0] if isinstance(text_result, tuple) else text_result
    account_lines = [f'账号{item} {account_results[key]}' for key, item in
                     (('success', '成功'), ('already', '已完成'), ('skipped', '跳过'), ('failure', '失败'))]
    if dry:
        account_lines.append(f'账号断网预演已校验 {dry_validated}')
    if notify and not dry and not help_requested:
        body = '\n'.join([f'账号总数 {total} · {saved["status_text"] if saved else label}', *account_lines, footer])
        explicit_notify = env.get('QINGLONG_NOTIFY', '').strip().lower() in ('1', 'true', 'yes', 'on')
        try:
            delivery = notify(BUDDY_CREDITS_DISPLAY, body, False, explicit_notify, BUDDY_CREDITS_SELECTORS)
        except (OSError, ValueError, RuntimeError):
            delivery = '通知失败（保留业务退出码）'
    finished = datetime.datetime.now(BUDDY_CST)
    summary.update(notification=delivery, duration_seconds=round(monotonic() - begin, 2), finished_at=finished.isoformat(timespec='seconds'))
    for line in account_lines:
        log(line)
    for key, name in (('success', '成功'), ('already', '已完成'), ('skipped', '跳过'), ('failure', '失败')):
        log(f'任务{name} {counts[key]}')
    log(f'完成时间 {finished:%Y-%m-%d %H:%M:%S}（北京时间） · 耗时 {summary["duration_seconds"]} 秒 · {label}')
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')), file=stream, flush=True)
    print(footer, file=stream, flush=True)
    return exit_code



# AIDAKA WorkBuddy compatibility, separate from the other products in its roster.
# Copyright (c) a1007479270 / aidaka contributors (MIT).
# Protocol source: wps-airscript/checkin.js at 7bf15f9330e7ce7114aa519880b4bc71b11c4275.
AIDAKA_TITLE = 'WorkBuddy 国内版签到'
AIDAKA_ENV = ('AIDAKA_ACCOUNTS', 'WPS_AIRSCRIPT_ACCOUNTS', 'AIDAKA_CHECKIN_ACCOUNTS')
AIDAKA_PRODUCTS = {'ima', 'workbuddy', 'qoder', 'traework'}
AIDAKA_SELECTORS = ('ea3ec6764f1fef21', 'aidaka', 'aidaka_checkin.js', 'scripts/aidaka_checkin.js',
                    'wps_airscript.js', 'scripts/wps_airscript.js')
AIDAKA_HOST = 'https://www.codebuddy.cn'
AIDAKA_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) WorkBuddyCheckin/1.0'
AIDAKA_RESPONSE_MAX = 512 * 1024
AIDAKA_ALREADY = re.compile(
    r'(?:(?:您[，,]?\s*)?(?:今天|今日)?(?:已经|已)签到(?:过)?(?:了)?'
    r'(?:[，,。！!；;\s]*(?:明天再来|请明天再来))?|明天再来|请明天再来'
    r'|(?:you (?:have )?)?already (?:checked(?:[ -]in)?|signed(?:[ -]in)?)(?: today)?)[。．.!！]*', re.I)
AIDAKA_SUCCESS = re.compile(
    r'(?:OK|SUCCESS|(?:今日|每日|今日积分)?(?:签到|领取)成功(?:[，,\s]*获得\s*\d+(?:\.\d+)?\s*(?:积分|Credits?))?)[。．.!！]*', re.I)
AIDAKA_RESTRICTED = re.compile(
    r'captcha|verification required|too many requests|rate[ _-]?limit|verify you are human|cf-chl-|challenge-platform|'
    r'unauthorized|session expired|log in again|risk[ _-]?control|'
    r'访问受限|访问过于频繁|请.{0,8}验证|频率过高|登录过期|请重新登录|重新授权', re.I)


def aidaka_switch(value):
    return str(value).strip().lower() in {'1', 'true', 'yes', 'on'}


def aidaka_milliseconds(name, default, low, high):
    match = re.match(r'^\s*([+-]?\d{1,10})(?!\d)', os.getenv(name, ''))
    value = int(match[1]) if match else default
    return (value if low <= value <= high else default) / 1000


def aidaka_input():
    path = os.getenv('AIDAKA_ACCOUNTS_FILE', '').strip()
    if path:
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            with os.fdopen(fd, 'rb') as handle:
                if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                    raise OSError
                content = handle.read(8 * 1024 * 1024 + 1)
                if len(content) > 8 * 1024 * 1024:
                    raise OSError
            text = content.decode('utf-8-sig')
        except (OSError, UnicodeError, ValueError):
            raise SafeError('AIDAKA_ACCOUNTS_FILE 无法安全读取为 UTF-8 账号文件') from None
        if text.strip():
            return text, '旧账号文件'
    for name in AIDAKA_ENV:
        raw = os.getenv(name, '').strip()
        if raw:
            return raw, name
    raise SafeError('请填写 AIDAKA_ACCOUNTS、兼容变量或旧账号文件')


def aidaka_credential_rows(raw):
    rows = []
    indexes = 0
    for raw_line in raw.splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#'):
            continue
        indexes += 1
        left, sep, contents = line.partition('|')
        prefix = left.strip().lower() if sep and left.strip().lower() in AIDAKA_PRODUCTS else ''
        if prefix and prefix != 'workbuddy':
            continue
        try:
            row = json.loads(contents if prefix else line)
        except (ValueError, RecursionError):
            raise SafeError(f'旧账号第 {indexes} 行的 JSON 格式无效') from None
        if not isinstance(row, dict):
            raise SafeError(f'旧账号第 {indexes} 行须为 JSON 对象')
        product = prefix or str(row.get('platform') or row.get('app') or '').strip().lower()
        if product not in AIDAKA_PRODUCTS:
            raise SafeError(f'旧账号第 {indexes} 行的平台未识别')
        if product == 'workbuddy':
            if not signin_token(row.get('token')):
                raise SafeError(f'旧 WorkBuddy 账号第 {indexes} 行缺少有效访问令牌')
            rows.append((indexes, row))
    return rows, indexes


def aidaka_uid(uid, token):
    if type(uid) is int:
        uid = str(uid)
    if not uid:
        hint = _jwt_claims(token).get('sub')
        uid = str(hint) if type(hint) in (str, int) else ''
    return uid if isinstance(uid, str) and re.fullmatch(r'[\w.@+-]{1,512}', uid, re.ASCII) else ''


def aidaka_keys(uid, token):
    user = aidaka_uid(uid, token)
    keys = {('bearer', hashlib.sha256(token.encode('ascii')).digest())}
    if user:
        keys.add(('uid', user))
    return keys


def aidaka_canonical_accounts():
    # Only settings with a verifiable domestic personal credential participate in deduplication.
    rows = []
    for name in ('WORKBUDDY_SIGNIN_ACCOUNTS', 'WORKBUDDY_AUTH'):
        rows.extend(signin_rows(os.getenv(name, '')))
    rows.extend(signin_rows(signin_legacy_accounts()))
    try:
        rows.extend({'token': token, 'uid': uid, 'endpoint': AIDAKA_HOST}
                    for uid, token, _ in legacy_accounts() if signin_token(token))
    except SafeError:
        pass
    for line in os.getenv('WB_DAILY_CHECKIN_TOKEN', '').splitlines():
        if not line.strip():
            continue
        if line.lstrip().startswith('{'):
            rows.append(line)
        elif signin_token(line.strip()):
            rows.append({'token': line.strip(), 'endpoint': AIDAKA_HOST})
    for line in os.getenv('WORKBUDDY_ACCOUNTS', '').splitlines():
        if not line.lstrip().startswith(('{', '[')):
            uid, sep, token = line.strip().partition('|')
            if sep and signin_token(token):
                rows.append({'token': token, 'uid': uid, 'endpoint': AIDAKA_HOST})
    if os.getenv('WORKBUDDY_DOMAIN', '').strip() != 'www.codebuddy.com':
        tokens = [token.strip() for token in os.getenv('WORKBUDDY_ACCESS_TOKEN', '').splitlines() if token.strip()]
        uids = os.getenv('WORKBUDDY_UID', '').splitlines()
        if not uids or len(uids) == len(tokens):
            rows.extend({'token': token, 'uid': uids[index].strip() if uids else '', 'endpoint': AIDAKA_HOST}
                        for index, token in enumerate(tokens))
    reserved = set()
    for row in rows:
        try:
            state = signin_state(row)
        except SafeError:
            continue
        expires = _jwt_claims(state['accessToken']).get('exp')
        if (state['endpoint'] != AIDAKA_HOST and urlparse(state['endpoint']).hostname not in DAILY_COMPAT_HOSTS
                or state.get('disabled') or state['enterpriseId'] or state.get('tenantId')
                or signin_international_domain(state['domain'])
                or state.get('accessExpiresAt', math.inf) <= time.time()
                or type(expires) in (int, float) and expires <= time.time()
                or _token_kind(state['accessToken']) == 'RT'):
            continue
        reserved.update(aidaka_keys(state['uid'], state['accessToken']))
    return reserved


def aidaka_transport(url, *, data, headers, timeout):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    request = urllib.request.Request(url, headers=headers, data=data, method='POST')
    try:
        try:
            response = opener.open(request, timeout=timeout)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            status = response.code
            if status in {401, 403, 418, 423, 429}:
                return status, {}
            if 300 <= status < 400:
                raise AccountRestricted('官方接口返回重定向，本轮已停止后续账号签到')
            raw = response.read(AIDAKA_RESPONSE_MAX + 1)
            if len(raw) > AIDAKA_RESPONSE_MAX:
                raise SafeError('官方响应超过大小限制')
    except (OSError, TimeoutError):
        raise SafeError('网络错误或超时，写入结果待在官网核对') from None
    try:
        return status, json.loads(raw)
    except (UnicodeError, ValueError, RecursionError):
        if AIDAKA_RESTRICTED.search(raw[:32768].decode('utf-8', 'ignore')):
            raise AccountRestricted('服务返回访问验证，本轮已停止后续账号签到') from None
        raise SafeError(f'HTTP {status} 未返回可核验的 JSON 回执') from None


def aidaka_receipt(status, payload):
    if status in {401, 403, 418, 423, 429}:
        raise AccountRestricted('服务要求登录验证或已限制访问，本轮已停止后续账号签到')
    messages = []
    current = payload
    for _ in range(8):
        if not isinstance(current, dict):
            break
        cues = [value.strip() for key in ('msg', 'message', 'error', 'phase')
                if isinstance((value := current.get(key)), str)]
        if workbuddy_restricted(status, current) or any(AIDAKA_RESTRICTED.search(message[:512]) for message in cues):
            raise AccountRestricted('服务要求登录验证或已限制访问，本轮已停止后续账号签到')
        messages.extend(cues)
        current = next((current[key] for key in ('data', 'result', 'resp', 'response')
                        if isinstance(current.get(key), dict)), None)
    fields = signin_fields(payload)
    code = fields.get('code')
    if (status in (200, 400, 409)
            and (daily_already(fields) or code in (409, '409')
                 or any(AIDAKA_ALREADY.fullmatch(message[:512]) for message in messages))):
        return 'alreadyComplete', '今日已签到', None
    if not 200 <= status < 300:
        raise SafeError(f'HTTP {status} 未确认签到结果，本轮不重复提交')
    if not isinstance(payload, dict) or fields.get('success') is False:
        raise SafeError('签到回执未确认成功，本轮不重复提交')
    explicit_success = type(code) in (str, int) and _api_code_ok(code)
    legacy_success = code is None and any(AIDAKA_SUCCESS.fullmatch(message[:512]) for message in messages)
    if not (explicit_success or legacy_success or plain_checkin_credit(payload) is not None):
        raise SafeError('签到回执未确认成功，本轮不重复提交')
    for field in ('credit', 'points', 'point', 'reward'):
        value = fields.get(field)
        if isinstance(value, str) and re.fullmatch(r'\d{1,9}(?:\.\d{1,6})?', value):
            value = float(value) if '.' in value else int(value)
        if type(value) in (int, float) and 0 <= value <= 10 ** 9:
            return 'success', '签到成功', value
    return 'success', '签到成功', None


def aidaka_claim(row, timeout, send=aidaka_transport):
    headers = {'Authorization': 'Bearer ' + row['token'], 'Content-Type': 'application/json',
               'User-Agent': AIDAKA_AGENT, 'Accept': 'application/json, text/plain, */*',
               'Origin': AIDAKA_HOST, 'Referer': AIDAKA_HOST + '/'}
    status, payload = send(AIDAKA_HOST + SIGNIN_CLAIM, data=b'{}', headers=headers, timeout=timeout)
    return aidaka_receipt(status, payload)


def aidaka_notice_selected():
    switch = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    if switch != 'auto' and not aidaka_switch(switch):
        return False
    selection = os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    if selection is None:
        return aidaka_switch(switch)
    names = (*AIDAKA_SELECTORS, '132c582ed57df40f', 'scripts/workbuddy_daily.py', 'workbuddy_daily.py')
    rules = re.split(r'[,;\s]+', selection)
    return any(fnmatch.fnmatchcase(name, rule) for name in names for rule in rules if rule)


def aidaka_channels(row):
    from urllib.parse import parse_qs
    result = []
    for provider, names in {
        'Server酱': ('serverchan', 'sct'), 'PushPlus': ('pushplus', 'pp'), '企业微信': ('qywx', 'wx'),
    }.items():
        value = next((row[key] for key in names if isinstance(row.get(key), str) and row[key].strip()), '')
        value = value.strip()
        if not value:
            continue
        if provider == '企业微信':
            try:
                parsed = urlparse(value)
                keys = parse_qs(parsed.query, strict_parsing=True)
                valid = (parsed.scheme == 'https' and parsed.netloc.lower() == 'qyapi.weixin.qq.com'
                         and parsed.path == '/cgi-bin/webhook/send' and not parsed.fragment and set(keys) == {'key'}
                         and len(keys['key']) == 1 and re.fullmatch(r'[A-Za-z0-9_-]{1,128}', keys['key'][0]))
            except (TypeError, ValueError):
                valid = False
        else:
            valid = re.fullmatch(r'[A-Za-z0-9_-]{1,128}', value)
        if valid:
            result.append((provider, value))
        else:
            timeline(f'⚠️ 旧 {provider} 通知配置未通过格式校验')
    return result


def aidaka_notify_legacy(provider, selector, title, body, *, timeout):
    import urllib.parse
    headers = {'Content-Type': 'application/json'}
    if provider == 'Server酱':
        url, expected, field = f'https://sctapi.ftqq.com/{selector}.send', 0, 'code'
        data = urllib.parse.urlencode({'title': title, 'desp': body}).encode()
        headers['Content-Type'] = 'application/x-www-form-urlencoded'
    elif provider == 'PushPlus':
        url, expected, field = 'https://www.pushplus.plus/send', 200, 'code'
        data = json.dumps({'token': selector, 'title': title, 'content': body}, ensure_ascii=False).encode()
    else:
        url, expected, field = selector, 0, 'errcode'
        data = json.dumps({'msgtype': 'text', 'text': {'content': title + '\n' + body}}, ensure_ascii=False).encode()
    try:
        http, payload = aidaka_transport(url, data=data, headers=headers, timeout=timeout)
        return 200 <= http < 300 and isinstance(payload, dict) and type(payload.get(field)) is int and payload[field] == expected
    except (SafeError, OSError, ValueError, TypeError):
        return False


def aidaka_identity(index, row, private):
    value = row.get('name') or row.get('remark') or ''
    if not isinstance(value, str):
        value = ''
    value = value.strip()
    if (not value or len(value) > 64 or not value.isprintable()
            or re.search(r'@|\d{7,}|bearer|token|https?://|[\x00-\x1f]', value, re.I)
            or any(secret and secret in value for secret in private)):
        return f'账号 {index}'
    return f'账号 {index} · {value}'


def aidaka_panel_notify(title, body, dry, default_listed, selectors):
    return notify_summary(title, body, dry, default_listed, selectors, private_env=(*AIDAKA_ENV, 'AIDAKA_ACCOUNTS_FILE'))


def aidaka_workbuddy_main(argv, *, claim=aidaka_claim, notify=aidaka_panel_notify, footer_from=random_text,
                         legacy_notify=aidaka_notify_legacy):
    started = time.monotonic()
    stamp = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    dry = '--dry-run' in argv or any(aidaka_switch(os.getenv(name, '')) for name in (
        'AIDAKA_DRY_RUN', 'WORKBUDDY_DRY_RUN', 'WORKBUDDY_SIGNIN_DRY_RUN'))
    help_requested = set(argv) <= {'--help', '-h'} and bool(argv)
    invalid = set(argv) - {'--no-notify', '--dry-run', '--help', '-h'}
    timeout = aidaka_milliseconds('AIDAKA_TIMEOUT_MS', 30000, 1000, 120000)
    gap = aidaka_milliseconds('AIDAKA_ACCOUNT_GAP_MS', 1500, 0, 60000)
    timeline(f'🚀 {AIDAKA_TITLE} · 开始时间 {stamp}')
    timeline('🧭 模式 ' + ('断网预演' if dry else 'AIDAKA 旧调度正式运行'))
    config_started = time.monotonic()
    timeline('⏳ 阶段 1/3 配置检查')
    rows, total_input, config_error, reserved = [], 0, '', set()
    try:
        if invalid:
            raise SafeError('AIDAKA 兼容模式支持 --dry-run、--no-notify、--help')
        if help_requested:
            timeline('用法 python3 scripts/workbuddy_daily.py --aidaka-workbuddy [--dry-run] [--no-notify]')
        else:
            raw, source = aidaka_input()
            rows, total_input = aidaka_credential_rows(raw)
            reserved = aidaka_canonical_accounts()
            timeline(f'👥 配置来源 {source} · WorkBuddy {len(rows)} 行 · 其他平台 {total_input - len(rows)} 行')
    except SafeError as error:
        config_error = str(error)
    except (OSError, ValueError, TypeError, RecursionError):
        config_error = '无法安全解析账号配置'
    timeline(f'{"❌ " + config_error if config_error else "✅ 配置阶段完成"} · {time.monotonic()-config_started:.2f} 秒')
    results, destinations = [], {}
    private = {str(row.get(key, '')) for _, row in rows for key in (
        'token', 'uid', 'serverchan', 'sct', 'pushplus', 'pp', 'qywx', 'wx')}
    counts = dict(success=0, alreadyComplete=0, skipped=0, failure=0)
    dry_verified, service_stopped = 0, False
    timeline('⏳ 阶段 2/3 WorkBuddy 国内版签到')
    for i, (index, row) in enumerate(rows if not config_error else []):
        tick = time.monotonic()
        label = aidaka_identity(index, row, private)
        timeline(f'👤 {label} · 第 {i + 1}/{len(rows)} 个 WorkBuddy 账号 · 本人访问令牌')
        timeline(f'⏳ {label} 每日签到开始')
        keys = aidaka_keys(row.get('uid'), row['token'])
        points = None
        if service_stopped:
            state, message = 'skipped', '前序账号需要验证或已限流'
        elif reserved & keys:
            state, message = 'skipped', '同一账号已有规范配置或已处理'
            reserved.update(keys)
        else:
            reserved.update(keys)
            if dry:
                state, message = 'skipped', 'DRY_RUN_OK · 凭据格式与官方请求计划已校验'
                dry_verified += 1
            else:
                try:
                    state, message, points = claim(row, timeout)
                except AccountRestricted as error:
                    service_stopped = True
                    state, message = 'failure', str(error)
                except SafeError as error:
                    state, message = 'failure', str(error)
                except Exception:
                    state, message = 'failure', '签到请求或回执处理失败'
        counts[state] += 1
        icon = {'success': '✅', 'alreadyComplete': '☑️', 'skipped': '⏭️', 'failure': '❌'}[state]
        if points is not None:
            message += f' · 官方积分 {points}'
        elapsed = round(time.monotonic() - tick, 3)
        timeline(f'{icon} {label} {message} · {elapsed:.3f} 秒')
        timeline(f'📊 账号 {index} 任务 1 | 成功 {state == "success":d} | 已完成 {state == "alreadyComplete":d} '
                 f'| 跳过 {state == "skipped":d} | 失败 {state == "failure":d}')
        results.append({'account': index, 'status': state, 'message': message, 'elapsedSeconds': elapsed})
        if not dry and '--no-notify' not in argv and aidaka_notice_selected():
            for channel in aidaka_channels(row):
                destinations.setdefault(channel, []).append(f'账号 {index} · {message}')
        if not dry and not service_stopped and gap and i < len(rows) - 1:
            time.sleep(gap)

    failed = counts['failure']
    completed = counts['success'] + counts['alreadyComplete']
    status = ('configuration-error' if config_error else 'help' if help_requested else
              'partial-failure' if failed and completed else 'failure' if failed else
              'dry-run' if dry else 'skipped' if counts['skipped'] == len(rows) else 'success')
    exit_code = int(bool(config_error or failed))
    totals = {**counts, 'total': sum(counts.values())}
    summary = {
        'task': AIDAKA_TITLE, 'catalogId': '132c582ed57df40f', 'mode': 'dry-run' if dry else 'live',
        'compatibility': 'aidaka-workbuddy', 'accounts': len(rows), 'successfulAccounts': completed,
        'failedAccounts': failed, 'skippedAccounts': counts['skipped'], 'dryRunAccounts': dry_verified,
        'successfulTaskAccounts': counts['success'], 'alreadyCompleteAccounts': counts['alreadyComplete'],
        'otherPlatformRows': total_input - len(rows), 'tasks': totals, 'results': results,
        'status': status, 'exitCode': exit_code, 'startedAt': stamp,
    }
    if config_error:
        summary['configurationError'] = config_error
    footer, _ = footer_from(dry_run=dry or bool(config_error) or help_requested or service_stopped, timeout=3)
    notice = (f"账号 {len(rows)} | 成功 {counts['success']} | 已完成 {counts['alreadyComplete']} | "
              f"跳过 {counts['skipped']} | 失败 {failed} | 预演通过 {dry_verified}")
    lines = [f'最终状态 {status}', notice]
    if config_error:
        lines.append(config_error)
    lines.extend(f"账号 {result['account']} · {result['message']}" for result in results)
    timeline('⏳ 阶段 3/3 通知汇总')
    notify_started = time.monotonic()
    delivery, legacy = '已关闭', {}
    if '--no-notify' not in argv and not help_requested and aidaka_notice_selected():
        try:
            delivery = notify(AIDAKA_TITLE, '\n'.join([*lines, footer]),
                              dry, aidaka_switch(os.getenv('QINGLONG_NOTIFY', '')), AIDAKA_SELECTORS)
        except Exception:
            delivery = '通知失败（保留业务退出码）'
        title = 'ai自动签到 ' + beijing_now().date().isoformat()
        for (provider, selector), messages in destinations.items():
            try:
                sent = legacy_notify(provider, selector, title, '\n'.join([*messages, footer]), timeout=timeout)
            except Exception:
                sent = False
            detail = legacy.setdefault(provider, {'sent': 0, 'failed': 0})
            detail['sent' if sent else 'failed'] += 1
        for provider, counts_for_provider in legacy.items():
            timeline(f'📨 兼容 {provider} 投递 {counts_for_provider["sent"]} · 失败 {counts_for_provider["failed"]}')
    elapsed = round(time.monotonic() - started, 3)
    finished = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    timeline(f'📨 通知 {delivery} · {time.monotonic() - notify_started:.2f} 秒')
    timeline('📊 账号分项 ' + notice)
    timeline(f"📊 任务总计 {totals['total']} | 成功 {totals['success']} | 已完成 {totals['alreadyComplete']} "
             f"| 跳过 {totals['skipped']} | 失败 {totals['failure']}")
    timeline(f'🏁 完成时间 {finished} · 总耗时 {elapsed:.3f} 秒 · 最终状态 {status}')
    summary.update(notification=delivery, legacyNotification=legacy, durationMs=round(elapsed * 1000), finishedAt=finished)
    _ql_log_print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer, flush=True)
    return exit_code



def merged_main():
    args = sys.argv[1:]
    if '--wb-signin' in args and '--legacy-ai-credit' in args:
        return signin_main([arg for arg in args if arg != '--wb-signin'])
    if '--aidaka-workbuddy' in args:
        return aidaka_workbuddy_main([arg for arg in args if arg != '--aidaka-workbuddy'])
    if '--buddy-credits' in args:
        return buddy_credits_main([arg for arg in args if arg != '--buddy-credits'],
                                  notify=notify_summary, footer_from=random_text)
    if any(arg == '--credits' or arg.startswith('--credits=') for arg in args):
        return workbuddy_ledger_main([arg for arg in args if arg != '--wb-signin'])
    canonical_credentials = any(os.getenv(name, '').strip() for name in
        ('WORKBUDDY_REFRESH_TOKEN', 'WB_ACCESS_TOKEN', 'WB_ACCESS_TOKENS',
         'WORKBUDDY_INTL_TOKENS', 'WORKBUDDY_TOKEN', 'BUDDY_COOKIE', 'WB_DAILY_CHECKIN_TOKEN'))
    signin_configured = bool(signin_legacy_accounts() or standalone_daily_workbuddy_rows() or workbuddy_combined_rows() or any(os.getenv(name, '').strip() for name in
        ('WORKBUDDY_SIGNIN_ACCOUNTS', 'WORKBUDDY_AUTH', 'WORKBUDDY_STATE', 'WORKBUDDY_STATE_OUT',
         'WORKBUDDY_AUTH_FILE', 'WORKBUDDY_SIGNIN_AUTH_FILES')))
    local_configured = bool(os.getenv('WORKBUDDY_ACCESS_TOKEN', '').strip() or
                            (os.getenv('WORKBUDDY_ACCOUNTS', '').strip() and not signin_legacy_accounts()))
    signin_only = signin_configured and not (canonical_credentials or local_configured or os.getenv('WB_REFRESH_TOKEN', '').strip())
    buddy_configured = any(os.getenv(name, '').strip() for name in ('BUDDY_CREDITS_ACCOUNTS', 'BUDDY_CREDITS_AUTH_FILE'))
    if buddy_configured and not (canonical_credentials or signin_configured or local_configured or args):
        return buddy_credits_main([], notify=notify_summary, footer_from=random_text)
    explicit_signin = '--wb-signin' in args
    if (explicit_signin or (args and args[0] in ('auto', 'doctor'))
            or (signin_only and (not args or args[0] == 'status' or set(args) <= {'--no-notify', '--dry-run'}))):
        return signin_main([arg for arg in args if arg != '--wb-signin'], include_directory=explicit_signin)
    incoming_only = (not canonical_credentials and
                     local_configured and
                     all(arg in ('--status', '--json', '--dry-run', '--help', '-h') for arg in args))
    incoming_flags = ('--local-daily', '--verify-wallet', '--expire', '--expiry-report', '--expiring-days', '--html')
    incoming_selected = (incoming_only or bool(args and args[0] in ('run', 'status', 'credits')) or
        any(arg == flag or arg.startswith(flag + '=') for arg in args for flag in incoming_flags))
    if incoming_selected:
        original_argv = sys.argv[:]
        sys.argv = [sys.argv[0]] + [arg for arg in args if arg != '--local-daily']
        try:
            return local_daily_main()
        finally:
            sys.argv = original_argv
    return selected_main()


if __name__ == '__main__':
    sys.exit(merged_main())
