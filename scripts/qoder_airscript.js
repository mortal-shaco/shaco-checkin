// name: Qoder每日签到
// cron: 17 8 * * *
// qinglong-notification-tasks: 参数校验,刷新令牌,PAT兑换,查询活动,领取活动,奖励核验,额度核验
// Qoder 每日自动签到 · 金山文档 AirScript 版（修复版）
// 独立 Node.js 维护版本；上游：wallechfox/qoder-checkin
// 合并来源：spirodelazz/ide-daily-checkin/scripts/qoder_checkin.py，MIT 授权。
// 合并来源：L0NE-6/Qoder-Daily/qoder_daily.py，MIT 授权。
// 合并来源：sunp-1/qoder-checkin/qoder_claim.py，MIT 授权。
// 合并来源：wzhu22750-lang/qoder_checkin/qoder_checkin_local.py，MIT 授权。
// 本次参考：l11hh3/workbuddy-auto-signin-multiaccount/qoder_signin.py，作者 88lin，
// 原仓库 https://github.com/88lin/workbuddy-auto-signin，MIT 授权。
// 与 Python 版 qoder_core.py 对齐：优先用 accessToken，查活动 401 时才用
// refreshToken 续期，不再一上来就强制刷新。
// 上游授权：MIT。原文件没有单独的版权声明。
// MIT License
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
// The above copyright notice and this permission notice shall be included in
// all copies or substantial portions of the Software.
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
// IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
// FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
// AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
// LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
// OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
// THE SOFTWARE.
/*
Node.js >=18，无第三方业务依赖。每天一次，沿用上游建议避开整点。
QODER_ACCOUNTS：每个非空行一个 JSON 对象，不用 & 或 @ 分隔账号。
字段：accessToken/access_token、refreshToken/refresh_token（至少一项），
device 的 clientType、machineOS、machineHostname、machineId、machineToken、
machineCode、machineType、version 八项均必填。原账号 name、uid 保留。
取得参数：在本人已登录的 Qoder 客户端查看本人授权请求的 Authorization
及 Cosy-* 头；按上述八项与对应头名称复制。刷新令牌从本人客户端登录凭据
中取得；不要上传给第三方。原 qoder_gettoken.py 导出的整行 JSON 也兼容，
本脚本不依赖该工具。中国区默认，国际区 QODER_REGION=global。
签到开关：账号 enabled=true 或 qiandao="是" 才领取，默认跳过（对应原 B 列）。
每账号可选 serverchan、pushplus、qywx 对应原 C/D/E 列；填本人通道令牌。
QODER_ACCOUNTS_FILE：可选显式指定的私有 JSONL 文件，优先于环境变量；
令牌刷新后原子写回此文件（权限 0600），相当于原 A 列写回。
仅使用环境变量时不写凭据，刷新令牌轮换后可能需要重新取得账号参数。
结果以日志及 TASK_SUMMARY 输出，代替原 F 列；不依赖金山文档应用。
QODER_DRY_RUN=1 完全断网且不写回：校验参数并模拟流程及通知。
QODER_ACTION=checkin（默认）或 refresh；也支持 --refresh-only。
QODER_ONLY 或 --only 指定从 1 开始的账号序号；--no-notify 关闭全部通知。
账号 region 可为 cn/global，未填沿用 QODER_REGION；不改变默认 cron。
国际区活动窗口北京时间 10:00 开启，可自行调整任务时间，不自动改动计划。
不查找本机组件、不下载软件、不自动生成设备身份；device 必须由本人取得。
功能清单与覆盖核对：原维护能力全部保留；强制刷新列表、仅刷新令牌、
指定账号、混合区域、通知链及幂等识别不变，仍逐项领取全部 CLAIM_BENEFIT。
本次来源核对：AirScript/core 使用同一活动及领取接口、设备头和刷新接口；
当前 qoder_daily.py 提供业务码 105、10019901001 的鉴权失效续期，Pro /reward
只读查面值及 /api/v2/quota/usage 额度前后回读。保留既有 forceRefresh=true；
奖励面值和额度差额仅辅助核验，不能代替明确 CLAIMED 领取结果。
QODER_PRO_VERIFY=1 默认启用只读核验，可设 0 关闭；不减少既有领取能力。
QODER_PRO_UPGRADE=1 才额外领取列表中非 CLAIM_BENEFIT 的明确 Pro 活动，
默认 0 不扩大原候选的领取边界。不猜活动 ID，不打印兑换券或服务端原文。
QODER_WINDOW_RETRY=1 可启用北京时间 10:00-10:30 暂无活动时刷新列表，
默认 0 保持原候选单轮查询；QODER_WINDOW_RETRY_MAX 默认16、范围1至16，
QODER_WINDOW_RETRY_GAP 默认90秒、范围1至300秒，不重试领取请求。
兼容 QODER_TOKENS（中国区）和 QODER_GLOBAL_TOKENS（国际区），仅在未设
QODER_ACCOUNTS/私有文件时使用，每行 access 或 access|refresh 或
备注|access|refresh 或 备注|access|refresh|uid，绝不用 & 分账号。
拆分首个字段分隔符后保留剩余字段；含 | 的令牌请用规范 JSON 行避免歧义。
旧变量需 QODER_ENABLED=1 显式启用；device 从 QODER_COSY_CLIENT_TYPE、
QODER_COSY_MACHINE_OS/HOSTNAME/ID/TOKEN/CODE/TYPE、QODER_COSY_VERSION
取得，三项风控头还兼容 QODER_MACHINE_TOKEN/CODE/TYPE；不生成设备参数。
可选 PUSHPLUS_TOKEN、BARK_URL、WECOM_WEBHOOK、DINGTALK_WEBHOOK/SECRET
用于全局汇总通知，保留逐账号原有三种通知，全部服从总开关。
不将任意 409 当作成功，仅接受可核验 ALREADY_CLAIMED/replayed 业务结果。
取号脚本是 Windows 参数获取工具，02_checkin 是依赖入口，不另行发布。
QINGLONG_NOTIFY 默认 auto，本维护任务默认在通知名单内；1/true/yes/on
开启名单内通知，0/false/no/off 关闭所有通知。QINGLONG_NOTIFY_SCRIPTS
设置后替换默认名单，支持目录相对路径、文件名、catalogId、文件名通配符，
逗号、分号或空白分隔，* 全选，空值全关；dry-run 只模拟通知以保证断网。
QINGLONG_NOTIFY_DIR 可指定含 sendNotify.js 的青龙通知目录。
本轮功能盘点及来源差异核对（仅使用随任务提供的离线源码）：
qoder_claim.py 为每日活动任务，无内置 cron；提供只读 --status、领取全部奖励、
窗口内已领识别、最多20次间隔60秒重试、--once、--json；访问令牌来自
QODER_CLAIM_TOKEN/--token/--from-file 或 Windows 登录态。副作用为领取与续期。
其活动及刷新 URL、方法和 Cosy-ClientType 头与维护版相同，未发现需更换接口
的证据。维护版已覆盖领取、续期、窗口识别、混合地区及有界等待；合并缺少的
只读入口和参数兼容，默认单轮及原 cron 保留。只读模式不刷新、不领取、不写回。
QODER_ACTION=status 或 --status 查询已验证的活动状态、奖励及窗口，成功仅代表
查询完成。该模式需要有效访问令牌，忽略签到开关但保留 --only 账号选择。
--once 禁用可选开窗重试；--dry-run 等同 QODER_DRY_RUN=1，完全断网。
--json 额外保留原 verdict/detail/date/endpoint/campaigns 脱敏 JSON 字段，
日志及唯一 TASK_SUMMARY 仍输出；新增查询返回值不暴露原始响应。
QODER_CLAIM_TOKEN 可作为旧访问令牌变量，每非空行一个账号；配套设备参数
用 QODER_COSY_*，领取仍须 QODER_ENABLED=1。规范 QODER_ACCOUNTS 优先。
--token 显式提供单账号令牌；--from-file 显式读取本人导出的 JSON
{token,refreshToken,device,enabled,region}，token 兼容 accessToken；仅读不回写。
--base-url 仅接受两个官方 HTTPS 根地址并转换为地区，未指定时沿用维护版
中国区默认，不自动向另一地区转发凭据。Windows 解密/组件调用不适用于
独立维护脚本，凭据及设备头改为本人从已授权请求手工取得。
相关 local 脚本是10:05运行的 PAT 换 job token 后领取；本轮合入独立 PAT 凭据入口，
沿用现有账号的设备令牌链，PAT 账号仅在中国区使用来源中的最小鉴权头。daily 是同一每日领取/Pro 工作流，维护版已有
完整兼容功能及通知链，保留原开关。AirScript 是每日表格领取，原 A/B/C/D/E/F
行为已有 JSON 行、启用开关、三通知及结果输出替代。gettoken 是 Windows
参数获取工具，会打印并写 tokens.txt，不作为计划任务引入。
保留维护版 cron 17 8 * * *；活动开窗说明不自动变更现有计划。
本轮主来源功能：从 QODER_PAT 或隐式 qoder_pat.txt 取得 PAT，POST
/api/v1/jobToken/exchange 换任务令牌，兼容 personal_token/personal_access_token；
GET 活动、按有效窗口选择 CLAIM_BENEFIT、POST 领取、识别 replayed/CLAIMED；
建议北京时间每天10:05，暂未下发最多三轮等待。副作用为换令牌及领取。
维护版已有每日领取、窗口识别、显式有界等待，缺少 PAT 换令牌能力，故合入原任务。
参数：在 https://qoder.cn/account/integrations 创建本人 PAT（pt- 前缀），
规范 QODER_ACCOUNTS 每行可写 {"personalToken":"本人PAT","enabled":true,"region":"cn"}，
同一行可用 pat 或 personal_token 别名；无需设备头，不读取应用文件、不执行组件。
兼容 QODER_PAT：每非空行一个 PAT；仅在其他账号入口均未配置时使用，
须 QODER_ENABLED=1 授权兑换及领取。不要与同账号访问令牌重复配置。
不再隐式读取 qoder_pat.txt，私有文件请显式使用 QODER_ACCOUNTS_FILE 的 JSON 行。
PAT 模式只支持签到，status/refresh 请改用现有访问/刷新令牌模式，避免只读时兑换。
PAT 的第二字段仅在 HTTP 400/422 时尝试；鉴权拒绝及瞬时故障不反复提交 PAT。
PAT 领取只接受明确 CLAIMED、明确幂等结果或含正数 benefit.amount 的成功收据；
未知响应不再打印 OK。主来源原 OK claimed/OK already-claimed 标记保留。
默认计划仍为17 8 * * *，PAT 活动可将同一任务手动改至北京时间5 10 * * *；
--once 及 QODER_WINDOW_RETRY 的原语义不变，不静默增加等待或改动计划。
所有业务请求均自行通过 Node.js HTTPS 发出，凭据不发往其他地区或文本服务。
上次准备失败为引用不存在的私有上游路径；本次仅用提供的 input 源码，运行不依赖该路径。
*/
/*
本轮离线盘点：qoder_checkin.py 与 incoming_candidate.py 均查询全部普通活动、
领取 Credits、续期、空表最多3轮间隔20秒重查；支持 expiresAt 秒/毫秒/ISO、
JSON 账号及设备配置、企业微信/PushPlus/Webhook、silent/poll/silent-poll。
主来源本身无 cron；主控建议10:20主跑、15:00及20:30兜底，incoming 为11:06。
本规范脚本保留17 8 * * *，额外兜底可复用同一文件设置独立计划，不另发产品脚本。
同任务接口比对：活动 GET /sash/api/v1/me/campaigns、领取 POST .../{id}/claim、
刷新 POST /api/v1/deviceToken/refresh 与规范版相同，无更换接口的证据。
extract 只获取凭据并依赖 Windows 组件，不合入；signin/probe 为 WorkBuddy，
run_all 为跨应用调度，不合入。维护版原 PAT、双区、Pro、通知链、命令行全部保留。
QODER_EMPTY_RETRY/WAIT 显式配置才启用空表重查，默认保持规范版单轮；
次数至少1、等待至少0，非法整数使用来源默认3/20；--once 禁用所有等待重查。
QODER_CONFIG_FILE 显式指定 JSON 可含 device、refreshMarginH、notify，
不隐式读取本机文件。device 优先账号字段，其次环境变量，再其次显式配置。
QODER_ACCOUNTS 支持旧 JSON 数组、accounts 包装及 token/expires_at 别名；
显式账号文件继续优先并安全写回（兼容数组/包装），不自动写缓存或设备文件。
QODER_REFRESH_MARGIN_H 或显式配置 refreshMarginH 可开启临期刷新；
未配置时保持规范版优先访问令牌、鉴权失效才刷新的默认，失败可沿用未过期令牌。
QODER_LOG_FILE 显式指定时追加脱敏机器记录，不默认写文件；预演不写。
QYWX_TOKEN、PLUSPLUS_TOKEN、QODER_WEBHOOK 兼容新来源全局通知；
全局开关及断网预演始终生效。自定义通知仅接受 HTTPS，无重定向。
基址覆盖 QODER_BASE_URL/配置 baseUrls 仅允许同区域官方根地址，拒绝任意
凭据转发；保留原 --base-url 和逐账号区域，无客户端依赖或下载引导。
QODER_CACHE_FILE 不合入：规范版已有显式账号文件原子写回，避免并行持久化
覆盖轮换令牌；使用 QODER_ACCOUNTS_FILE 保存同账号全部配套参数。
*/
/*
合并来源：875778261/qoder-daily-claim/skills/qoder-daily-claim/scripts/claim.js，MIT。
Copyright holders: original upstream contributors.
本轮功能盘点：主来源提供 Credits 查询、按窗口领取、幂等重放、领取后奖励回查，
北京时间10点切换的可选记录；原版依赖 Windows DPAPI、应用文件与更新模块。
来稿建议10:53、注释10:05；上述每日动作与规范任务兼容，保留规范17 8 * * *。
对照 related_1/2/3：GET campaigns、POST {id}/claim、GET {id}/reward 一致；
device/jobToken 刷新与 PAT 兑换协议不变，没有修改接口地址或成功码的证据。
规范版原双区、设备、PAT、只读/刷新、Pro 前后额度、重试及所有通知链保留。
补入：领取后只读奖励回查（不将奖励面值当到账）；data 数组列表包装；
官方 user.name；显式 QODER_FORCE=1 / --force 用于强制读取当前活动列表，默认关闭。
已领取活动以官方状态报告，缺少活动编号或窗口状态异常时停止领取。
QODER_ACCOUNTS 继续推荐 JSON 行。中国区纯访问令牌可用
{ "authMode":"credits", "token":"本人访问令牌", "enabled":true }，无需 device，
只运行 Credits 活动，不续期、不换 PAT、不运行 Pro 额度探测；status 可只读。
兼容来稿每行一个裸 Token，须 QODER_ENABLED=1 才领取；不自动启用账号。
原 JSON 账号设备校验与授权保持，国际区或自动续期请继续使用完整 device。
取得令牌：本人客户端授权请求 openapi.qoder.com.cn/sash/api/v1/me/campaigns
的 Authorization Bearer 后的值；可选 expiresAt 为秒、毫秒或 ISO 日期。
QODER_CHECKIN_DIR / --checkin-dir 显式开启按账号序号与活动日保存脱敏结果，
QODER_CHECKIN_LOG_DIR 显式追加脱敏统计日志，默认均不写，记录不参与跳过请求。
--verbose 兼容但不输出原始响应；--data-dir 明确拒绝，--help 显示说明。
不自动读取客户端文件、执行 PowerShell、检查更新或下载任何组件。
完全断网预演不会发业务/文本/通知请求，也不写记录；通知只模拟本地脱敏摘要。
*/
/*
当前 qoder_daily.py 的账户领取、续期、Pro 及推送沿用上述维护入口。该来源
无固定 cron，普通活动窗口为北京时间 10 点，相关 PAT 来源建议 10:05，
AirScript 来源建议每日避开整点，取号工具无计划。保留本任务原 cron。
接口比对：当前源与相关脚本沿用 GET campaigns、POST {id}/claim、
GET {id}/reward 和设备令牌刷新；主来源额外支持任务令牌续期及额度回读，
维护版已有对应 URL、鉴权头、字段及成功判定，保留 forceRefresh=true。
新差异为额度错误 112 / pricingUrl、110 / 每日计费上限，
以及延长未下发重查至 11:00。识别额度错误后结束该账号本轮操作，提示
何时可再次运行，继续其他账号。重查维持默认关闭，可用
QODER_WINDOW_RETRY=1 配合 QODER_WINDOW_RETRY_PROFILE=upstream 启用
10:00–11:00 的来源窗口，默认最多重查6次，间隔600秒。
QODER_USE_LEGACY_ACCOUNTS=1 可在规范账号后追加独立的旧双区账号。
旧账号的领取授权只取 QODER_ENABLED，规范账号仍用各自开关。
旧账号追加模式不继承额外 Pro 领取开关，也不会写入规范账号文件。
旧双区变量也支持 备注|access，带分隔符的凭据推荐使用 JSON 行。
设备信息由本人提供，不自动生成，不读取桌面凭据或下载安装设备组件。
省去主来源的隐式令牌落盘，轮换后可通过原显式私有账号文件安全保存。
*/
/*
当前 qoder_signin.py 是中国区每日 Credits 领取、只读状态查询及本地诊断。
它与规范任务及旧 claim.js/qoder_checkin.py 使用同一官方 GET 活动列表和
POST 活动领取接口，同为 CLAIM_BENEFIT；新来源没有内置 cron，活动北京时间
10:00 刷新。原规范计划仍为 17 8 * * *，无需另建任务。
对照随附来源：local 版使用中国区 PAT 兑换，daily 版覆盖双区设备账号、
普通活动和 Pro，checkin 版覆盖设备刷新及兜底重查，均已有维护入口。
gettoken 仅供取参且会输出凭据。独立脚本只接受本人授权请求中取得的访问令牌
及显式配置，不接入桌面登录态、钥匙串、设备组件或隐式签到日志。
QODER_TOKEN 兼容当前来源，每非空行填一个中国区访问令牌，不带 Bearer 前缀，
原账号入口均未配置时使用；也可用 QODER_USE_LEGACY_ACCOUNTS=1 追加。
QODER_ENABLED=1 授权该入口的 Credits 领取，使用来源的 Qoder/claim 客户端头。
仅此入口的活动查询在传输故障或 5xx 时按 5/15/30 秒有界重试。
遇 HTTP 403、429、服务验证或设备限制时停止该账号；请在官方客户端处理。
--once 禁用，领取请求不重试。原账号协议及默认查询次数保留。
auto、status、doctor 兼容来源命令，doctor 只校验显式账号参数及已知有效期，
不联网、不通知、不写文件。silent 可配合已支持的 QODER_LOG_FILE 指定脱敏日志。

统一入口：QODER_ACCOUNTS 为规范名，默认 QODER_MODE=all 按同区域同凭据去重。
保留 17 8 * * * 时使用 QODER_MODE=native，原 AI IDE 0 11 * * * 或 54 10 * * *
迁移为 QODER_MODE=ai-ide，原 AI 打卡机的 Qoder 31 10 * * * 迁移为 QODER_MODE=aidaka。
所有计划运行本文件；同一账号的相同操作只保留一个计划。
沿用 AI_IDE_ACCOUNTS、AI_CHECKIN_ACCOUNTS 的 Qoder 行、停领、筛选和私有缓存。
沿用 AIDAKA_ACCOUNTS、WPS_AIRSCRIPT_ACCOUNTS、AIDAKA_CHECKIN_ACCOUNTS 中的 Qoder 行；
AIDAKA_ACCOUNTS_FILE 设置后只写回已续期的 Qoder 行，保留其他 App 及注释原文。
遇服务验证或限流结束本轮账号任务；--force 强制刷新读取活动状态，已领取活动仅回报状态。
*/
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "Qoder每日签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["QODER_DRY_RUN"] || ''));
  let started = false;
  let ended = false;
  let active = 0;
  let planned = null;
  let visibleMode = null;
  const visited = new Set();
  const completed = new Set();
  const accountDigests = new Set();
  let lastProgress = 0;
  const buffer = [];
  const time = (date, full = false) => {
    const part = n => String(n).padStart(2, '0');
    const clock = [date.getHours(), date.getMinutes(), date.getSeconds()].map(part).join(':');
    return full ? `${date.getFullYear()}-${part(date.getMonth() + 1)}-${part(date.getDate())} ${clock}` : clock;
  };
  const line = (body, date = new Date()) => console.log(`[${time(date)}] ${body}`);
  const isDry = s => /\bdry[_ -]?run\b|(?:断网|离线|无网络)(?:预演|演练|试跑)/i.test(s);
  const count = (...values) => values.find(v => Number.isSafeInteger(v) && v >= 0) ?? null;
  const dictionary = value => value && typeof value === 'object' && !Array.isArray(value) ? value : {};
  const details = value => {
    const rows = Object.values(dictionary(value)).filter(v => v && typeof v === 'object');
    if (!rows.length) return {};
    const fields = ['success', 'already_complete', 'skipped', 'failed'];
    if (!rows.every(r => fields.every(key => count(r[key]) !== null))) return {};
    return Object.fromEntries(fields.map(k => [k, rows.reduce((n, row) => n + row[k], 0)]));
  };
  const accountCounts = s => {
    const a = dictionary(s.accountStatistics || s.account_stats || s.account_counts || s.account_results || s.accounts);
    const total = count(a.total, a.accounts, s.accountCount, s.accountTotal, s.totalAccounts, s.accounts_total, s.account_total,
      s.accounts, Array.isArray(s.accounts) ? s.accounts.length : null, planned);
    return {total, success: count(a.success, a.succeeded, s.accounts_success, s.successfulAccounts, s.accountSuccess,
      s.successAccounts, s.successCount, s.succeeded, s.success),
      failed: count(a.failed, a.failure, s.accounts_failed, s.failedAccounts, s.accountFailure, s.failureCount, s.failed, s.failure),
      preview: count(a.dryRunPassed, a.dryRun, a.preview, s.dryRunPassedAccounts, s.dryRunAccounts, s.dryRunPassed, s.rehearsed, s.simulated, s.dryRunCount, isDry(String(s.mode)) ? s.passedAccounts : null),
      skip: count(a.skipped, s.skippedAccounts, s.accounts_skipped)};
  };
  const taskCounts = s => {
    const t = dictionary(s.taskStatistics || s.tasks || s.subtasks || s.steps || s.statistics || s.totals);
    const d = details(s.task_details);
    const success = count(t.success, t.succeeded, t.completed, s.tasks_success, s.succeededTasks, s.subtaskSucceeded, s.taskSuccess, s.completed, s.downloaded, s.firstSign, d.success);
    const already = count(t.alreadyComplete, t.already_completed, t.already_complete, t.already, s.tasks_already,
      s.alreadyCompletedTasks, s.subtaskAlreadyComplete, d.already_complete, typeof s.tasks === 'number' ? s.alreadyComplete : null);
    const skip = count(t.skipped, s.tasks_skipped, s.skippedTasks, s.subtaskSkipped, d.skipped, typeof s.tasks === 'number' ? s.skipped : null);
    const failed = count(t.failed, t.failure, t.fail, s.tasks_failed, s.failedTasks, s.subtaskFailed, s.taskFailed, d.failed);
    const preview = count(t.dryRunChecks, t.preview);
    const measured = [success, already, skip, failed];
    const total = count(t.total, t.tasks, s.tasks_total, s.totalTasks, s.subtaskTotal, s.tasks,
      measured.every(n => n !== null) ? measured.reduce((a, b) => a + b, preview ?? 0) : null);
    return {total, success, already, skip, failed, preview};
  };
  const displayCount = value => value === null ? '未记录' : value;
  const printCounts = counts => {
    line(`✅ 成功：${displayCount(counts.success)}`);
    line(`☑️ 已完成：${displayCount(counts.already)}`);
    line(`⏭️ 跳过：${displayCount(counts.skip)}`);
    line(`❌ 失败：${displayCount(counts.failed)}`);
    if (counts.preview !== null && counts.preview !== undefined && counts.preview > 0) line(`🧪 预演：${counts.preview}`);
  };
  const minutes = text => text.replace(/((?:耗时|用时|时长)\s*[:：]?\s*)(\d+(?:\.\d+)?)\s*(?:ms\b|毫秒)/gi,
    (_, label, value) => `${label}${(Number(value) / 1000).toFixed(3)} 秒`);
  const extract = (value, pattern) => {
    const matched = value.match(pattern);
    return matched ? count(Number(matched[1])) : null;
  };
  const opening = text => extract(text, /(?:账号|帐户|账户)(?:总数|总计|数量|数)\s*[:：=]?\s*(\d+)/)
    ?? extract(text, /共(?:配置|读取|发现|加载|读取到)?\s*(\d+)\s*(?:个|条)\s*(?:账号|帐户|账户)/)
    ?? extract(text, /^(?:[📝📋👥 ]+)?(\d+)\s*个(?:账号|帐户|账户)\s*$/u)
    ?? extract(text, /(?:开始时间|运行模式|断网预演|配置).{0,160}?(\d+)\s*个账号/u);
  const nicknameLine = /^[-─━=╭╰ ]*(?:👤\s*)?账号\s*(\d+)(?:\s*[/／]\s*(\d+))?(?:\D|$)/u;
  const accountNumber = text => text.match(nicknameLine)
    || text.match(/^(?:◆\s*|阶段\s*\d+(?:\.\d+)?[ ：:｜·]+)账号\s*(\d+)(?:\s*[/／]\s*(\d+))?(?:\D|$)/u)
    || text.match(/^.{0,30}?[⏭✅❌]\uFE0F?[^\n]*?账号\s*(\d+)(?:\s*[/／]\s*(\d+))?\s*[|｜·]/u);
  const start = (date = new Date()) => {
    if (started) return;
    started = true;
    line(`==== ${title} 开始 ====`, launched);
    line(`🕐 开始时间：${time(launched, true)}`, launched);
    line(`🎯 运行模式：${visibleMode || (defaultDry() ? '断网预演' : '正式执行')}`, launched);
    line(`📝 账号数量：${displayCount(planned)}`, date);
    for (const [pendingText, when] of buffer.splice(0)) render(pendingText, when);
  };
  const progress = (i, total) => total > 0 ? `${i}/${total} (${(i / total * 100).toFixed(1)}%)` : `${i}/${total}`;
  const showProgress = (done, total, date) => {
    if (total <= 0 || done <= lastProgress || done > total) return;
    lastProgress = done;
    line(`📊 账号进度：${progress(done, total)}`, date);
  };
  const closeAccount = (index, date, {show = true} = {}) => {
    if (!index || !visited.has(index) || completed.has(index)) return;
    completed.add(index);
    line(`==== 账号 ${index}/${planned} 完成 ====`, date);
    if (show) showProgress(completed.size, planned, date);
    if (active === index) active = 0;
  };
  const digestAccount = (index, body, date) => {
    if (!index || !visited.has(index) || accountDigests.has(index)) return false;
    accountDigests.add(index);
    line(`📊 === 账号 ${index}/${planned} 任务统计 ===`, date);
    const counts = {success: extract(body, /成功\s*[:：=]?\s*(\d+)/), already: extract(body, /已完成\s*[:：=]?\s*(\d+)/),
      skip: extract(body, /跳过\s*[:：=]?\s*(\d+)/), failed: extract(body, /失败\s*[:：=]?\s*(\d+)/)};
    if (Object.values(counts).every(n => n !== null)) {
      const total = extract(body, /(?:总任务|总数|任务)\s*[:：=]?\s*(\d+)/);
      if (total !== null) line(`📋 总数：${total}`, date);
      printCounts(counts);
      const timing = body.match(/(?:耗时|用时|时长)\s*[:：]?\s*\d+(?:\.\d+)?\s*(?:ms|毫秒|秒)/i);
      if (timing) line(minutes(timing[0]), date);
    }
    return true;
  };
  function render(body, date) {
    const account = accountNumber(body);
    const index = account ? Number(account[1]) : 0;
    if (index && planned !== null && index <= planned) {
      active = index;
      if (!visited.has(index)) {
        visited.add(index);
        line(`==== 账号 ${index}/${planned} 开始 ====`, date);
      }
    }
    const accountOnly = /^[-─━=╭╰ 👤]*账号\s*(\d+)(?:\s*[/／]\s*\d+)?(?:\s*(开始(?:处理|签到)?|完成|结束))?\s*[-─━=╮╯]*$/u;
    const header = body.match(accountOnly);
    if (header) {
      if (header[2] === '完成' || header[2] === '结束') closeAccount(Number(header[1]), date);
      return;
    }
    if (/^(?:📊\s*)?账号(?:批次)?进度[:： ]/.test(body)) {
      const match = body.match(/(\d+)\s*[/／]\s*(\d+)/);
      if (!match) { line(body, date); return; }
      // Numeric completion explicitly supplied by the existing progress log is authoritative.
      showProgress(Number(match[1]), Number(match[2]), date);
      return;
    }
    const explicitDigest = body.match(/账号\s*(\d+)(?!\d)(?:[^0-9]{0,45})(?:统计|汇总|小计|结束|完成)/u)
      || body.match(/^(?:📊.{0,22}|[└─ ]*)账号\s*(\d+)(?!\d)[ ：:|｜·]+(?:总任务|任务)\s*[:：=]?\s*\d+/u);
    const hasCounters = ['成功', '已完成', '跳过', '失败'].every(label =>
      new RegExp(`${label}\\s*[:：=]?\\s*\\d+`, 'u').test(body));
    if (explicitDigest && !hasCounters && /^📊.{0,22}账号.+任务\s*\d+.+成功\s*\d+.+失败\s*\d+/u.test(body)) {
      digestAccount(Number(explicitDigest[1]), body, date);
    }
    if (explicitDigest && hasCounters) {
      const number = Number(explicitDigest[1]);
      if (digestAccount(number, body, date)) {
        // A line with a business reason or source label still belongs in the readable output.
        const extra = body
          .replace(/^.*?账号\s*\d+(?:\s*[/／]\s*\d+)?[^0-9]{0,45}?(?:统计|汇总|小计|结束|完成)/u, '')
          .replace(/(?:总任务|总数|任务|成功|已完成|跳过|失败)\s*[:：=]?\s*\d+/gu, '')
          .replace(/(?:耗时|用时|时长)\s*[:：=]?\s*\d+(?:\.\d+)?\s*(?:ms|毫秒|秒)/giu, '')
          .replace(/[\p{Extended_Pictographic}\uFE0F\s+=，,：:；;|｜·()（）]/gu, '');
        if (extra) line(minutes(body), date);
        closeAccount(number, date);
        return;
      }
    }
    const stage = body.match(/(?:阶段|步骤)\s*(\d+)(?:\s*[/／]\s*(\d+)|\.(\d+))?/u)
      || body.match(/\[(\d+)(?:\s*[/／]\s*(\d+))?\]/u)
      || body.match(/(?:^|[·｜| ]+)\s*(\d+)(?:[.、])\s+(?=\S)/u)
      || body.match(/账号\s*\d+\s*[·｜|：:]\s*(\d+)\s*[/／]\s*(\d+)\s/u);
    if (stage && !/(?:总任务|阶段总数|阶段耗时)/u.test(body)) {
      const rest = body.replace(stage[0], '').replace(/^[◆◇╭╰][─━ ]*/u, '')
        .replace(/^账号\s*\d+(?:\s*[/／]\s*\d+)?\s*[:：|｜·/]?\s*/u, '').replace(/^[：:\s·｜|]+/u, '');
      const outcome = rest.match(/[✅☑⏭❌]\uFE0F?/u)?.[0] || '📌';
      const content = rest.replace(/^[✅☑⏭❌]\uFE0F?\s*/u, '').replace(/^[，,：:·\s|｜]+/u, '').replace(/ {2,}/g, ' ');
      const label = stage[2] ? `${stage[1]}/${stage[2]}` : stage[3] ? `${stage[1]}.${stage[3]}` : stage[1];
      line(`${outcome} [${label}] ${minutes(content)}`, date);
    } else {
      line(minutes(body), date);
    }
  }
  const metadata = body => {
    // Replace legacy header lines only if the entire line is a start/date/mode/count presentation.
    if (body === title || body === `【${title}】` || body.replace(/^[=─━\s]+|[=─━\s]+$/g, '') === title) return true;
    if (/^[=─━—-]{5,}$/.test(body)) return true;
    if (/^(?:[📝📋👥 ]+)?(?:共)?(?:账号|帐户|账户)(?:总数|总计|数量|数)\s*[:：=]?\s*\d+\s*(?:个|条)?\s*$/u.test(body)) return true;
    if (/^(?:[🎯🧪🚀 ]+)?(?:运行)?模式\s*[:：｜| ]\s*(?:DRY[_ -]?RUN|LIVE|断网预演|离线预演|真实签到|正式执行)(?:（完全断网）)?\s*$/iu.test(body)) return true;
    if (/开始时间/.test(body)) {
      let rest = body.replace(title, '')
        .replace(/开始时间\s*[:：｜| ]*\s*\d{4}[-/]\d{1,2}[-/]\d{1,2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?/u, '')
        .replace(/(?:运行)?模式\s*[:：｜| ]*\s*(?:DRY[_ -]?RUN|LIVE|断网预演|离线预演|离线演练|无网络预演|真实签到|正式执行)(?:（完全断网）)?/giu, '')
        .replace(/(?:账号|帐户|账户)(?:总数|总计|数量|数)?\s*[:：=]?\s*\d+\s*(?:个|条)?/gu, '')
        .replace(/\d+\s*个账号/gu, '').replace(/(?:断网|离线|无网络)预演/gu, '');
      rest = rest.replace(/[\p{Extended_Pictographic}\uFE0F;；，,：:｜|·—\-=\s]/gu, '');
      return !rest;
    }
    return false;
  };
  const oldTotals = body => {
    // Suppress only legacy aggregate rows made entirely of counters. Keep business detail.
    if (/^(?:[✅☑⏭❌]\uFE0F?\s*)?子任务(?:成功|已完成|失败|跳过|预演校验)\s*[:：]?\s*\d+\s*$/u.test(body)) return true;
    const row = body.match(/^(?:[📊📋📝🔥 ]+)?(?:最终统计|总任务统计|全局统计|任务汇总|汇总统计|子任务统计|任务统计)\s*[:：｜|·]\s*(.*)$/u);
    return Boolean(row && /^(?:(?:(?:[✅☑⏭❌]\uFE0F?\s*)?(?:账号(?:总数)?|总任务|任务|总数|预演通过|成功|已完成|失败|跳过|预演)\s*[:：]?\s*\d+)[，,；;｜|· ]*)+$/u.test(row[1]));
  };
  const finish = (summary, now) => {
    const person = accountCounts(summary), tasks = taskCounts(summary);
    if (planned === null) planned = person.total;
    if (visibleMode === null && (summary.dry_run === true || summary.dryRun === true || isDry(`${summary.mode} ${summary.status}`))) visibleMode = '断网预演';
    start(now);
    const rows = [summary.accounts, summary.results, summary.accountResults, summary.account_results].filter(Array.isArray).flat();
    for (const row of rows) {
      if (!row || typeof row !== 'object') continue;
      const index = count(row.account, row.index, row.accountIndex, row.accountNumber);
      const stable = /^(?:success|failed?|failure|skipped|dry[_ -]?run(?:-success)?|already[_ -]?(?:complete|done)|partial(?:-failure|-success)?|ok)$/i;
      const mark = typeof row.status === 'string' && stable.test(row.status);
      const totals = dictionary(row.totals || row.statistics || row.steps || row.tasks || row);
      const counters = {success: count(totals.success), already: count(totals.alreadyComplete, totals.already_complete, totals.already),
        skip: count(totals.skipped), failed: count(totals.failed, totals.failure)};
      if (index && visited.has(index) && (mark || Object.values(counters).every(v => v !== null))) {
        if (!accountDigests.has(index) && Object.values(counters).every(v => v !== null)) {
          accountDigests.add(index);
          line(`📊 === 账号 ${index}/${planned} 任务统计 ===`, now);
          if (count(totals.total) !== null) line(`📋 总数：${totals.total}`, now);
          printCounts(counters);
        }
        closeAccount(index, now);
      }
    }
    line(section, now);
    line('📊 === 汇总统计 ===', now);
    line(`📋 任务统计 · 总数：${displayCount(tasks.total)}`, now);
    printCounts(tasks);
    line(`👥 账号统计 · 总数：${displayCount(person.total)}`, now);
    line(`✅ 成功：${displayCount(person.success)}`, now);
    line(`❌ 失败：${displayCount(person.failed)}`, now);
    if (person.skip !== null) line(`⏭️ 跳过：${person.skip}`, now);
    if (person.preview !== null && person.preview > 0) line(`🧪 预演：${person.preview}`, now);
    if (count(summary.passedAccounts) !== null && person.success === null && !isDry(String(summary.mode))) line(`通过：${summary.passedAccounts}`, now);
    if (typeof summary.notification === 'string' && summary.notification && summary.notification.length <= 80) {
      const notices = {disabled:'已关闭', sent:'已发送', failed:'失败', unavailable:'不可用', skipped:'已跳过', 'not-sent':'未发送'};
      const notice = notices[summary.notification] ?? (/^(?:已|未|断网|离线|Dry|无法|通知|配置|脚本|跳过|失败|投递|不发送|不通知|disabled)[^\r\n]*$/u.test(summary.notification) ? summary.notification : null);
      if (notice) line(`📢 通知状态：${notice}`, now);
    }
    const milliseconds = count(summary.durationMs, summary.elapsedMs, summary.duration_ms, summary.elapsed_ms, summary.durationMillis);
    const seconds = milliseconds === null ? (summary.durationSeconds ?? summary.elapsedSeconds ?? summary.elapsed_seconds ?? summary.seconds) : milliseconds / 1000;
    const spent = typeof seconds === 'number' && Number.isFinite(seconds) && seconds >= 0 ? seconds : (now - launched) / 1000;
    line(`⏱️ 总耗时：${spent.toFixed(3)} 秒`, now);
    line(`🕐 完成时间：${time(now, true)}`, now);
    const known = {success:'成功', ok:'成功', failure:'失败', failed:'失败', 'partial-failure':'部分失败', partial:'部分失败',
      'partial-success':'部分成功', 'configuration-error':'配置错误', 'config-error':'配置错误', 'schedule-skip':'调度跳过', skipped:'已跳过'};
    const status = visibleMode === '断网预演' && !(summary.configurationError || summary.configError || /fail|error/i.test(summary.status ?? ''))
      ? '断网预演' : (known[summary.status] ?? (isDry(String(summary.status ?? '')) ? '断网预演' : summary.status ?? '执行结束'));
    line(`🎉 最终状态：${status}`, now);
    line(`==== ${title} 完成 ====`, now);
  };
  return (...args) => {
    if (ended || args.length !== 1 || typeof args[0] !== 'string') return console.log(...args);
    const raw = args[0];
    if (raw.startsWith('TASK_SUMMARY=')) {
      try { finish(JSON.parse(raw.slice('TASK_SUMMARY='.length)), new Date()); } catch { /* keep legacy receipt and exit semantics */ }
      ended = true;
      return console.log(raw);
    }
    if (/^(?:[A-Z][A-Z0-9_]{2,}=\s*[\[{]|DRY_RUN_OK(?:[ :：]|$))/u.test(raw)) return console.log(raw);
    if (/^[\[{]/u.test(raw)) {
      try {
        const record = JSON.parse(raw);
        if (record !== null && typeof record === 'object') return console.log(raw);
      } catch { /* ordinary human-readable line */ }
    }
    const now = new Date();
    for (const message of raw.split('\n')) {
      const body = message.replace(/^\s*\[(?:\d{2}:\d{2}:\d{2}|\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z)\]\s*/u, '')
        .replace(/^\d{2}:\d{2}:\d{2}\s+/u, '').trim();
      if (!body) continue;
      if (!started && isDry(body)) visibleMode = '断网预演';
      if (planned === null) {
          const firstAccount = accountNumber(body);
          const observed = opening(body) ?? (firstAccount?.[2] ? Number(firstAccount[2]) : null);
          if (observed !== null) {
            planned = observed;
            if (started) line(`📝 账号数量：${planned}`, now);
          }
      }
      const discard = metadata(body) || oldTotals(body);
      if (started) {
        if (!discard) render(body, now);
      } else if (planned !== null) {
        start(now);
        if (!discard) render(body, now);
      } else if (!discard) {
        buffer.push([body, now]);
        if (buffer.length >= 32) start(now);
      }
    }
  };
})();
// qinglong-readable-log: end

const fs = require('node:fs');
const path = require('node:path');
const https = require('node:https');
const crypto = require('node:crypto');
const {spawn} = require('node:child_process');
// qinglong-random-text: begin
async function qinglongRandomText({fallbacks = [], dryRun = false, timeoutMs = 8000, maxLength = 280} = {}) {
  const local = [
    '保持热爱，奔赴山海。',
    '一路向前，沿途都是风景。',
    '今天也是元气满满的一天。',
    '心中有方向，脚下有力量。',
    '享受旅程，也享受抵达。',
  ];
  const oneLine = value => typeof value === 'string'
    ? value.replace(/[\s\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]+/g, ' ').trim() : '';
  const length = value => Array.from(value).length;
  const fallback = error => {
    const custom = fallbacks.map(oneLine).filter(value => value && length(value) <= maxLength && !value.startsWith('TASK_SUMMARY='));
    const values = custom.length ? custom : local.map(value => Array.from(value).slice(0, maxLength).join(''));
    return {text: values[Math.floor(Math.random() * values.length)], error};
  };
  if (dryRun) return fallback('断网预演');

  try {
    const https = typeof require === 'function' ? require('node:https') : await import('node:https');
    const payload = await new Promise((resolve, reject) => {
      let timer;
      const fail = error => {
        clearTimeout(timer);
        reject(error);
      };
      const req = https.get('https://v1.hitokoto.cn/?encode=json', {
        headers: {'Accept': 'application/json', 'User-Agent': 'qinglong-random-text/1.0'},
      }, response => {
        if (response.statusCode !== 200) {
          fail(new Error('HTTP ' + response.statusCode));
          response.destroy();
          return;
        }
        const chunks = [];
        let size = 0;
        response.on('data', chunk => {
          size += chunk.length;
          if (size <= 16384) {
            chunks.push(chunk);
          } else {
            fail(new Error('文案接口响应超过 16 KiB'));
            response.destroy();
          }
        });
        response.on('end', () => {
          clearTimeout(timer);
          try {
            resolve(JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(Buffer.concat(chunks))));
          } catch {
            reject(new Error('文案接口未返回有效 JSON'));
          }
        });
        response.on('error', () => fail(new Error('文案网络请求失败')));
        response.on('aborted', () => fail(new Error('文案响应中断')));
      });
      req.on('error', () => fail(new Error('文案网络请求失败')));
      timer = setTimeout(() => {
        fail(new Error('文案请求超时'));
        req.destroy();
      }, timeoutMs);
    });
    const text = oneLine(payload?.hitokoto);
    if (!text || text.startsWith('TASK_SUMMARY=')) return fallback('接口未返回有效文案');
    const author = oneLine(payload.from_who);
    const source = oneLine(payload.from);
    const attributed = author && source ? `${text} —— ${author}《${source}》`
      : source ? `${text} ——《${source}》` : author ? `${text} —— ${author}` : text;
    if (length(attributed) > maxLength) return fallback(`接口文案超过 ${maxLength} 字`);
    return {text: attributed, error: null};
  } catch (error) {
    return fallback(error instanceof Error && !('code' in error) ? error.message : '文案网络请求失败');
  }
}
// qinglong-random-text: end
const enabled = x => /^(1|true|yes|on)$/i.test(x || '');
const disabled = x => /^(0|false|no|off)$/i.test(x || '');
const scheduleMode=process.env.QODER_MODE || 'all';
const dry=process.argv.includes('--dry-run') || enabled(process.env.QODER_DRY_RUN) ||
  (['all','ai-ide'].includes(scheduleMode) && ['CHECKIN_DRY_RUN','AI_CHECKIN_DRY_RUN'].some(k=>enabled(process.env[k]))) ||
  (['all','aidaka'].includes(scheduleMode) && enabled(process.env.AIDAKA_DRY_RUN));
function notificationSelected() {
  if (process.argv.includes('--no-notify') || disabled(process.env.QINGLONG_NOTIFY)) return false;
  if (process.env.QINGLONG_NOTIFY_SCRIPTS === undefined) return true;
  const names=['914f52282cf5f911','claim.js','scripts/claim.js','9cceef808f4e3500','scripts/qoder_checkin.py','qoder_checkin.py','2303ec2803cf2832','e034e75509550071','7dae37fb02629e65','d94f5f76e5dd357b','scripts/qoder_airscript.js','qoder_airscript.js',path.basename(__filename),
    'a8ea8e2e1bae9397','scripts/qoder.js','qoder.js'];
  if (['all','ai-ide'].includes(scheduleMode)) names.push('81e41cede93b9ced','scripts/ai_ide.py','ai_ide.py','89bf4d992b4beaa3','scripts/ai.py','ai.py');
  if (['all','aidaka'].includes(scheduleMode)) names.push('ea3ec6764f1fef21','scripts/wps_airscript.js','wps_airscript.js');
  return process.env.QINGLONG_NOTIFY_SCRIPTS.split(/[,;\s]+/).filter(Boolean).some(s=>{
    const pattern='^'+s.split('*').map(p=>p.split('?').map(t=>t.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('.')).join('.*')+'$';
    return names.some(n=>new RegExp(pattern).test(n));
  });
}
const notifyEnabled = notificationSelected();
let action=process.argv[2]==='doctor' || process.env.QODER_ACTION==='doctor' ? 'doctor' : 'checkin';
let only=0, tokenArg, inputFile='', regionArg='', onceOnly=false;
const started = Date.now();
const fields = ['clientType','machineOS','machineHostname','machineId','machineToken','machineCode','machineType','version'];
const results = [];
let accounts = [], lines = [], file = '', base, configFailure = false;
let retryMax=16, retryGap=90, retryEndMinute=30, emptyTimes=1, emptyWait=20, refreshMargin=null;
let importedConfig={}, accountFileShape='lines';
let force=enabled(process.env.QODER_FORCE), checkinDir=process.env.QODER_CHECKIN_DIR || '', help=false;
const appendedLegacyAccounts = new WeakSet();
const sourceTokenAccounts = new WeakSet();
const migratedAccounts = new WeakMap();
const suppressedAccounts = new WeakMap();
const renewedAccounts = new WeakSet();
const verifiedAccountKeys = new WeakMap();
const legacyRegionalPat = Symbol('legacyRegionalPat');
const claimAttempts = new Set();
const restrictedCredentials = new Set();
let requestTimeout = 30000;
const sourceQueryRetryDelays = [5000,15000,30000];
const sourceQueryBudget = 240000;
const taskNames = ['参数校验','刷新令牌','PAT兑换','查询活动','领取活动','奖励核验','额度核验'];
const taskDetails = Object.fromEntries(taskNames.map(name=>
  [name,{success:0,already_complete:0,skipped:0,failed:0}]));
let reportStarted=false;
const creditsOnly = a => a.authMode==='credits';
const accountBase = a => a?.region==='global' ? 'https://openapi.qoder.sh' : a?.region==='cn' ? 'https://openapi.qoder.com.cn' : base;
const payload = d => d && typeof d.data==='object' && d.data && !Array.isArray(d.data) ? d.data : d;
const now = () => new Date().toLocaleTimeString('zh-CN', {hour12:false});
const log = s => qinglongReadableLog(`[${now()}] ${s}`);
const stamp = () => new Date().toISOString();
const nonempty = x => typeof x === 'string' && x.trim() && !/[\x00-\x1f\x7f]/.test(x);
class TransientRequestError extends Error {
  constructor(message, retryAfter=0) {
    super(message);
    this.retryAfter=retryAfter;
  }
}
const transientStatus = status => status>=500 && status<600;
function retryAfterDelay(value) {
  if (typeof value!=='string') return 0;
  const delay=/^\d+$/.test(value) ? Number(value)*1000 : Date.parse(value)-Date.now();
  return delay>0 ? delay : 0;
}
function request(url, method, headers, body, allowSchemaError=false) {
  if (dry || action==='doctor') throw new Error('离线模式禁止网络请求');
  const origin = new URL(url).origin;
  const official = origin === 'https://openapi.qoder.com.cn' || origin === 'https://openapi.qoder.sh';
  return new Promise((resolve, reject) => {
    const bytes = body === undefined ? null : Buffer.from(JSON.stringify(body));
    let retryAfter=0;
    const req = https.request(url, {method, headers: {...headers, ...(bytes ? {'Content-Length':bytes.length} : {})}}, res => {
      const status=res.statusCode;
      if (official && [403,412,418,423,429].includes(status)) {
        reject(new ProviderRestrictionError(status===429 ? '触发服务限流（HTTP 429），结束本轮账号任务' :
          `服务拒绝或要求验证（HTTP ${status}），请在官方客户端处理`));
        res.resume();
        return;
      }
      retryAfter=transientStatus(status) ? retryAfterDelay(res.headers['retry-after']) : 0;
      let size=0, chunks=[];
      res.on('data', chunk => {
        size += chunk.length;
        if (size > 1048576) { reject(new Error('响应超出大小限制')); req.destroy(); }
        else chunks.push(chunk);
      });
      res.on('error', () => reject(new TransientRequestError('响应读取失败',retryAfter)));
      res.on('end', () => {
        const raw=Buffer.concat(chunks).toString('utf8');
        let data;
        try { data=JSON.parse(raw); }
        catch {
          const restriction = official && providerRestriction(raw);
          if (restriction) { reject(restriction); return; }
          if (status===401 || allowSchemaError && [400,422].includes(status)) {
            resolve({status,data:null}); return;
          }
          const message=`HTTP ${status}：响应不是有效 JSON`;
          reject(transientStatus(status) ? new TransientRequestError(message,retryAfter) : new Error(message)); return;
        }
        const restriction = official && providerRestriction(data);
        if (restriction) { reject(restriction); return; }
        resolve({status,data,retryAfter});
      });
    });
    const timer = setTimeout(() => {reject(new TransientRequestError('请求超时',retryAfter)); req.destroy();},requestTimeout);
    req.on('close', () => clearTimeout(timer));
    req.on('error', () => reject(new TransientRequestError('网络请求失败',retryAfter)));
    if (bytes) req.write(bytes);
    req.end();
  });
}
const patOf = a => a.personalToken || a.pat || a.personal_token;
function headers(a, token) {
  if (patOf(a) || creditsOnly(a)) return {'Accept':'application/json','Cosy-ClientType':'10',
    'User-Agent':sourceTokenAccounts.has(a) ? 'Qoder/claim' : 'Qoder',...(token ? {Authorization:`Bearer ${token}`} : {})};
  const h = {'Accept':'application/json','Content-Type':'application/json','User-Agent':'Qoder/claim'};
  for (const f of fields) if (nonempty(a.device[f])) h[`Cosy-${f[0].toUpperCase()}${f.slice(1)}`] = a.device[f];
  if (token) h.Authorization = `Bearer ${token}`;
  return h;
}
function businessOK(d) {
  return d && typeof d === 'object' && !Array.isArray(d) &&
    ['code','Code'].every(k=>!Object.hasOwn(d,k) || [0,200,'0','200'].includes(d[k])) && d.success !== false && d.ok !== false;
}
function identity(d, a, priorCredentials=[]) {
  const objects = [d, d && d.user, d && d.account];
  const secrets = [a,...accounts].filter(x=>x && typeof x==='object').flatMap(x=>
    [x.token,x.personalToken,x.pat,x.personal_token,x.accessToken,x.access_token,x.refreshToken,x.refresh_token,
      x.device?.machineToken,x.device?.machineCode,x.device?.machineId,x.device?.machineHostname,x.device?.machineType,x.serverchan,x.pushplus,x.qywx]);
  secrets.push(...priorCredentials,d?.redemptionCode);
  secrets.push(...['PUSHPLUS_TOKEN','BARK_URL','WECOM_WEBHOOK','DINGTALK_WEBHOOK','DINGTALK_SECRET','QYWX_TOKEN','PLUSPLUS_TOKEN','QODER_WEBHOOK'].map(k=>process.env[k]));
  secrets.push(...Object.values(importedConfig.device || {}),...Object.values(importedConfig.notify || {}));
  const protectedValues=secrets.filter(nonempty);
  for (const obj of objects) {
    if (!obj || typeof obj !== 'object') continue;
    const uid=obj.uid ?? obj.publicUid;
    if (['string','number'].includes(typeof uid) && /^[\w.-]{1,100}$/.test(String(uid))) {
      const key=crypto.createHash('sha256').update(accountBase(a)).update('\0uid\0').update(String(uid)).digest('hex');
      verifiedAccountKeys.set(a,key);
    }
    for (const key of ['nickname','name','username','userName','displayName','display_name','uid','publicUid']) {
      if (!['string','number'].includes(typeof obj[key])) continue;
      const v=String(obj[key]);
      // 官方非敏感身份原样显示；疑似手机号或凭据、控制字符不进入日志。
      const compact=v.replace(/[ ()-]/g,'');
      const phone=/(?:^|\D)(?:\+?86)?1[3-9]\d{9}(?!\d)|\+\d{7,15}(?!\d)/.test(compact);
      if (v && !/[\x00-\x1f\x7f]/.test(v) && !phone &&
          !protectedValues.some(s=>s===v || s.length>=6 && v.includes(s))) log(`官方${key}：${v}`);
    }
  }
}
function outcome(r,task,key) {
  if (task) taskDetails[task][key]++;
  r[key==='already_complete' ? 'alreadyComplete' : key]++;
}
async function stage(r, title, action, task) {
  const t=Date.now(); r.total++;
  log(`账号${r.account} 阶段${r.total} ${title} 开始`);
  try {
    const value=await action();
    const already=task==='领取活动' && value==='already';
    outcome(r,task,already ? 'already_complete' : 'success');
    log(`${already?'☑️':'✅'} 账号${r.account} ${title} ${already?'已完成':'完成'}，耗时${Date.now()-t}毫秒`);
    return value;
  } catch (e) {
    outcome(r,task,'failed');
    if (e instanceof QuotaLimitError) r.cooldown={seconds:e.seconds,reason:e.message};
    const message=e instanceof ProviderRestrictionError || e instanceof TransientRequestError || e?.constructor===Error && !e.code ? e.message : '请求或参数处理失败';
    log(`❌ 账号${r.account} ${title}：${message}，耗时${Date.now()-t}毫秒`);
    throw e;
  }
}
function persist(index,a) {
  if (!file || index>=lines.length) {log('⚠️ 刷新令牌仅在本次内存中使用；该账号未配置文件写回'); return;}
  const updated=lines.slice(); updated[index]=JSON.stringify(a);
  const temp=`${file}.${process.pid}.tmp`;
  const doc=accountFileShape==='array' ? updated.map(JSON.parse) : accountFileShape==='wrapped' ? {...importedConfig.accountDocument,accounts:updated.map(JSON.parse)} : null;
  try {fs.writeFileSync(temp,doc ? JSON.stringify(doc)+'\n' : updated.join('\n')+'\n',{mode:0o600,flag:'wx'}); fs.renameSync(temp,file); lines=updated;}
  catch {try {fs.unlinkSync(temp);} catch {} throw new Error('私有账号文件写回失败');}
  log('刷新令牌已写回指定私有账号文件');
}
async function exchangePat(a) {
  // 仅依据提供的主来源兼容两种字段，不把网络或鉴权错误当字段错误重试。
  const pat=patOf(a);
  const fields=a[legacyRegionalPat] ? ['personal_token'] : ['personal_token','personal_access_token'];
  const clientHeaders=a[legacyRegionalPat]
    ? {'Cosy-ClientType':'5','Cosy-Version':'1.0.1','User-Agent':'Qoder'}
    : {'User-Agent':'qoder/1.1.47'};
  for (const field of fields) {
    const q=await request(accountBase(a)+'/api/v1/jobToken/exchange','POST',
      {'Content-Type':'application/json','Accept':'application/json',...clientHeaders}, {[field]:pat},true);
    log(`PAT 兑换任务令牌 HTTP ${q.status}`);
    if ([400,422].includes(q.status) && field==='personal_token') continue;
    const d=payload(q.data);
    if (q.status!==200 || !businessOK(q.data) || !businessOK(d)) throw new Error(`PAT 兑换失败：HTTP ${q.status} 或业务拒绝；请在官方集成页面检查本人 PAT`);
    const token=d.token || d.job_token || d.jobToken;
    if (!nonempty(token) || token===pat || [q.data,d].some(b=>b.failureCode || b.errorCode)) throw new Error('PAT 兑换响应缺少有效任务令牌或业务拒绝');
    const previous=a.accessToken;
    a.accessToken=token; // 短期令牌仅在内存中使用，不写回 PAT 文件。
    identity(q.data,a,[previous]); if (d!==q.data) identity(d,a,[previous]);
    return token;
  }
  throw new Error('PAT 兑换字段不被接口接受');
}
function epochSeconds(v) {
  if (typeof v==='boolean') return null;
  if (v==null || v==='') return null;
  const n=typeof v==='number' || /^\d+(?:\.\d+)?$/.test(v) ? Number(v) : Date.parse(v)/1000;
  if (!Number.isFinite(n) || n<0) return null;
  return n>=1e12 ? n/1000 : n;
}
function tokenExpiry(token) {
  try {return epochSeconds(JSON.parse(Buffer.from(String(token).split('.')[1],'base64url').toString()).exp);} catch {return null;}
}
function parseAccounts(raw) {
  raw=raw.replace(/^\uFEFF/,'').trim();
  let doc; try {doc=JSON.parse(raw);} catch {}
  if (Array.isArray(doc)) {accountFileShape='array'; return doc;}
  if (doc && Array.isArray(doc.accounts)) {accountFileShape='wrapped'; importedConfig.accountDocument=doc; return doc.accounts;}
  return raw.split(/\r?\n/).filter(x=>x.trim()).map(line=>{
    const regional=/^\s*(cn|intl)\s*\|([^\r\n]*)$/.exec(line);
    if (regional) return {region:regional[1]==='intl'?'global':'cn', personalToken:regional[2].trim(),
      enabled:true, [legacyRegionalPat]:true};
    try {return JSON.parse(line);}
    catch {
      const token=line.trim();
      return token.startsWith('{') || token.startsWith('[') ? null : {
        token, authMode:'credits', enabled:enabled(process.env.QODER_ENABLED),
      };
    }
  });
}
function normalizeAccount(a) {
  if (!a || typeof a!=='object' || Array.isArray(a)) return a;
  return {...a,accessToken:a.accessToken || a.access_token || a.token,
    refreshToken:a.refreshToken || a.refresh_token,expiresAt:a.expiresAt ?? a.expires_at,
    device:{...legacyDevice(),...(a.device || {})}};
}
function readPrivate(filePath, missingAllowed=false) {
  let fd;
  try {
    fd=fs.openSync(filePath,fs.constants.O_RDONLY | fs.constants.O_NOFOLLOW | fs.constants.O_NONBLOCK);
    const info=fs.fstatSync(fd);
    if (!info.isFile() || (info.mode & 0o077) || info.uid!==process.getuid() || info.size>1048576) throw new Error();
    return fs.readFileSync(fd,'utf8');
  } catch (error) {
    if (missingAllowed && error.code==='ENOENT') return null;
    throw new Error('无法安全读取本人私有文件；请检查文件类型、所有者和 0600 权限');
  } finally {if (fd!==undefined) fs.closeSync(fd);}
}
function legacyFileLocation(value) {
  if (typeof value!=='string' || !value.trim()) return '';
  return value.startsWith('~/') ? path.join(require('node:os').homedir(),value.slice(2)) : value;
}
function sourceLines(raw) {
  return (raw || '').replace(/^\uFEFF/,'').split(/\r?\n/).map(line=>line.trim()).filter(Boolean);
}
function legacyIdeRows(cliServices) {
  const outputs=[];
  for (const variable of ['AI_IDE_ACCOUNTS','AI_CHECKIN_ACCOUNTS']) {
    const incoming=variable==='AI_CHECKIN_ACCOUNTS';
    const selected=cliServices ?? process.env[incoming ? 'AI_CHECKIN_SERVICES' : 'AI_IDE_SERVICES'];
    if (selected!==undefined && !selected.toLowerCase().split(',').map(x=>x.trim()).includes('qoder')) continue;
    const stateFile=legacyFileLocation(process.env[incoming ? 'CHECKIN_REFRESH_STATE' : 'CHECKIN_STATE_FILE']);
    const state={stage:'ai-ide',stateFile,allowRefresh:incoming ? Boolean(stateFile) : enabled(process.env.CHECKIN_REFRESH)};
    for (const line of sourceLines(process.env[variable])) {
      const row=JSON.parse(line);
      if (row?.service!=='qoder') continue;
      if (row.excluded!==undefined && typeof row.excluded!=='boolean') throw new Error('excluded 必须为布尔值');
      const a=normalizeAccount({...row, region:'cn', enabled:row.excluded!==true,
        device:{...row.device,machineId:row.machine_id || row.device?.machineId || ''}});
      const key=crypto.createHash('sha256').update(incoming ? `qoder:${a.refreshToken || a.accessToken || ''}` : `qoder\0${a.accessToken || ''}`).digest('hex');
      migratedAccounts.set(a,{...state,key});
      outputs.push(a);
    }
  }
  return outputs;
}
function aidakaRow(line) {
  const normalized=line.trim();
  if (!normalized || normalized[0]==='#') return null;
  const prefixed=/^(ima|workbuddy|qoder|traework)\s*\|\s*(.*)$/i.exec(normalized);
  const row=JSON.parse(prefixed ? prefixed[2] : normalized);
  return (prefixed?.[1] || row?.platform || row?.app)?.toLowerCase()==='qoder' ? row : null;
}
function legacyAidakaRows() {
  const filePath=legacyFileLocation(process.env.AIDAKA_ACCOUNTS_FILE);
  const raw=filePath ? readPrivate(filePath) :
    ['AIDAKA_ACCOUNTS','WPS_AIRSCRIPT_ACCOUNTS','AIDAKA_CHECKIN_ACCOUNTS'].map(k=>process.env[k]).find(value=>value?.trim());
  return (raw || '').replace(/^\uFEFF/,'').split(/\r?\n/).flatMap((original,index)=>{
    const row=aidakaRow(original);
    if (!row) return [];
    if (row.base && row.base.replace(/\/+$/,'')!=='https://openapi.qoder.com.cn') throw new Error('AI 打卡机 Qoder 仅支持中国区官方接口');
    const a=normalizeAccount({...row, region:'cn', enabled:true,
      serverchan:row.serverchan || row.sct, pushplus:row.pushplus || row.pp, qywx:row.qywx || row.wx});
    migratedAccounts.set(a,{stage:'aidaka',stateFile:filePath,index,original,allowRefresh:true});
    return [a];
  });
}
function mayRefresh(a) {
  return !patOf(a) && !creditsOnly(a) && (migratedAccounts.get(a)?.allowRefresh ?? true);
}
function mergeEquivalentAccounts() {
  const groups=[];
  for (const a of accounts) {
    if (!a || typeof a!=='object') continue;
    const keys=accountCredentialKeys(a);
    if (!keys.length) continue;
    const overlap=groups.filter(group=>keys.some(key=>group.keys.has(key)));
    const members=[...overlap.flatMap(group=>group.members),a];
    for (const group of overlap) groups.splice(groups.indexOf(group),1);
    groups.push({keys:new Set([...keys,...overlap.flatMap(group=>[...group.keys])]),members});
  }
  for (const {members} of groups) {
    if (action==='checkin' && members.some(a=>a.excluded===true)) {
      for (const a of members) suppressedAccounts.set(a,'同一账号已显式停领');
      continue;
    }
    if (only) continue;
    const runnable=members.filter(a=>action==='doctor' || action==='status' || a.enabled===true || a.qiandao==='是');
    const first=runnable.find(a=>!migratedAccounts.has(a)) || runnable.find(a=>migratedAccounts.get(a)?.stateFile) || runnable[0];
    for (const a of runnable) if (a!==first) suppressedAccounts.set(a,'同一区域相同凭据已选用配置优先的账号');
  }
}
function retryInteger(name,fallback,min) {
  const raw=process.env[name];
  return Math.max(min,/^[+-]?\d+$/.test(raw || '') && Number.isSafeInteger(Number(raw)) ? Number(raw) : fallback);
}
function normalizePatCampaign(c) {
  if (!c || typeof c!=='object' || Array.isArray(c)) throw new Error('PAT 活动项目契约不符');
  const start=epochSeconds(c.startAt ?? c.beginAt), end=epochSeconds(c.endAt);
  const active=(start===null || start<=Date.now()/1000) && (end===null || Date.now()/1000<=end);
  const invalid=[c.startAt ?? c.beginAt,c.endAt].some(v=>v!=null && epochSeconds(v)===null);
  return {...c, startAt:start, endAt:end,
    claimStatus:!active || invalid ? 'EXPIRED' : c.claimStatus || (c.actionType==='CLAIM_BENEFIT' ? 'CLAIMABLE' : 'UNKNOWN')};
}
function migratedState(a) {
  const settings=migratedAccounts.get(a);
  if (!settings?.stateFile) return null;
  const raw=readPrivate(settings.stateFile,settings.stage==='ai-ide');
  if (settings.stage==='aidaka') {
    const original=raw.replace(/^\uFEFF/,'').split(/\r?\n/);
    const row=aidakaRow(original[settings.index] || '');
    if (!row) throw new Error('旧 AI 打卡机账号文件已改动，请重新启动本轮任务');
    const previous=aidakaRow(settings.original);
    const readIdentity=value=>JSON.stringify([value.uid,value.device?.machineToken,value.device?.machineId]);
    if (readIdentity(previous)!==readIdentity(row) || !previous.uid && !previous.device?.machineId &&
        original[settings.index]!==settings.original) throw new Error('旧 AI 打卡机账号文件对应行已改动');
    const {refreshToken,accessToken,expiresAt}=normalizeAccount(row);
    return {refreshToken,accessToken,expiresAt, render:()=>{
      const updated={...row, accessToken:a.accessToken, refreshToken:a.refreshToken};
      delete updated.access_token; delete updated.refresh_token;
      const prefix=/^\s*qoder\s*\|\s*/i.exec(original[settings.index])?.[0] || '';
      original[settings.index]=prefix+JSON.stringify(updated);
      return (raw.startsWith('\uFEFF')?'\uFEFF':'')+original.join(raw.includes('\r\n')?'\r\n':'\n');
    }};
  }
  const cache=raw===null ? {} : JSON.parse(raw);
  if (!cache || typeof cache!=='object' || Array.isArray(cache)) throw new Error('旧 AI 签到凭据缓存格式错误');
  const old=cache[settings.key] || {};
  if (cache[settings.key] && (!nonempty(old.token) || old.refresh_token!==undefined && !nonempty(old.refresh_token))) {
    throw new Error('旧 AI 签到本人缓存中的凭据格式错误');
  }
  return {accessToken:old.token,refreshToken:old.refresh_token,expiresAt:old.expires_at,render:()=>{
    cache[settings.key]={token:a.accessToken,refresh_token:a.refreshToken,
      expires_at:a.expiresAt ? new Date(a.expiresAt*1000).toISOString() : ''};
    return JSON.stringify(cache)+'\n';
  }};
}
function applyMigratedState(a,state) {
  if (!state) return false;
  const changed=Boolean(nonempty(state.accessToken) && state.accessToken!==a.accessToken ||
    nonempty(state.refreshToken) && state.refreshToken!==a.refreshToken);
  if (nonempty(state.accessToken)) a.accessToken=state.accessToken;
  if (nonempty(state.refreshToken)) a.refreshToken=state.refreshToken;
  if (state.expiresAt) a.expiresAt=state.expiresAt;
  return changed;
}
async function refresh(a,index) {
  if (!mayRefresh(a)) throw new Error('续期未启用，请在本人客户端更新访问令牌');
  if (renewedAccounts.has(a)) throw new Error('本轮已尝试续期，请在本人客户端更新访问令牌');
  renewedAccounts.add(a);
  const settings=migratedAccounts.get(a);
  if (!settings) return refreshToken(a,index);
  if (!settings.stateFile) {
    if (settings.stage==='ai-ide') throw new Error('AI IDE 续期需要指定旧私有凭据缓存');
    return refreshToken(a,index);
  }
  const lock=settings.stateFile+'.lock';
  const temporary=settings.stateFile+'.'+process.pid+'.tmp';
  let locked, fd;
  try {
    locked=fs.openSync(lock,'wx',0o600);
    const state=migratedState(a);
    if (applyMigratedState(a,state) && nonempty(a.accessToken)) return a.accessToken;
    fd=fs.openSync(temporary,'wx',0o600);
    const token=await refreshToken(a,index);
    fs.writeFileSync(fd,state.render());
    fs.fsyncSync(fd);
    fs.renameSync(temporary,settings.stateFile);
    log('轮换令牌已写回原私有文件');
    return token;
  } catch (error) {
    if (error.code) throw new Error('旧凭据文件锁定或写回失败，请检查原私有文件权限');
    throw error;
  } finally {
    if (fd!==undefined) {fs.closeSync(fd); fs.rmSync(temporary,{force:true});}
    if (locked!==undefined) {fs.closeSync(locked); fs.rmSync(lock,{force:true});}
  }
}
async function refreshToken(a,index) {
  const rt=a.refreshToken || a.refresh_token;
  if (!rt) throw new Error('缺少刷新令牌，请重新登录取得参数');
  const ep=rt.startsWith('jrt-') ? '/api/v1/jobToken/refresh' : '/api/v1/deviceToken/refresh';
  const q=await request(accountBase(a)+ep,'POST',headers(a,''),{refresh_token:rt});
  if (q.status!==200 || !businessOK(q.data)) throw new Error(`刷新失败：HTTP ${q.status} 或业务拒绝`);
  const d=payload(q.data);
  if (!businessOK(d)) throw new Error('刷新业务拒绝');
  const token=d.token || d.accessToken || d.access_token || d.device_token || d.deviceToken;
  if (!nonempty(token)) throw new Error('刷新响应缺少有效访问令牌');
  const rtNew=d.refreshToken || d.refresh_token || rt;
  if (!nonempty(rtNew)) throw new Error('刷新响应令牌格式无效');
  const previous=[a.accessToken,rt];
  a.expiresAt=epochSeconds(d.expiresAt ?? d.expires_at) || tokenExpiry(token);
  a.accessToken=token; a.refreshToken=rtNew; delete a.access_token; delete a.refresh_token;
  identity(q.data,a,previous); if (d!==q.data) identity(d,a,previous);
  if (!migratedAccounts.has(a)) persist(index,a);
  else if (!migratedAccounts.get(a).stateFile) log('⚠️ 轮换令牌仅在内存中使用；旧账号未配置文件写回');
  return token;
}
const campaignId = c => c.campaignId || c.id || c.campaignKey;
const validCampaignId = id => typeof id==='number' ? Number.isSafeInteger(id) && id>0 :
  typeof id==='string' && nonempty(id) && !['.','..'].includes(id);
function activeWindow(c) {
  const start=epochSeconds(c.startAt), end=epochSeconds(c.endAt), current=Date.now()/1000;
  return ![c.startAt,c.endAt].some(v=>v!=null && v!=='' && epochSeconds(v)===null) &&
    (start===null || start<=current) && (end===null || current<end);
}
function campaignBody(q) {
  if (q.status!==200 || !businessOK(q.data) || !businessOK(payload(q.data))) return null;
  // 已有标准及 data 包装均兼容；不把未知响应形状当作成功空表。
  if (Array.isArray(q.data.data)) {
    if (q.data.data.some(c=>!c || typeof c!=='object' || Array.isArray(c))) return null;
    return {...q.data,campaigns:q.data.data};
  }
  for (const d of [payload(q.data),q.data]) {
    if (Array.isArray(d?.campaigns)) return d.campaigns.some(c=>!c || typeof c!=='object' || Array.isArray(c)) ? null : {...d,campaigns:d.campaigns};
    if (d?.showCampaign===false && d.campaigns==null) return {...d,campaigns:[]};
  }
  return null;
}
function quotaLimit(body) {
  let daily=false;
  const pending=[body];
  while (pending.length) {
    const value=pending.pop();
    if (typeof value==='string') {
      const text=value.replace(/\\+"/g,'"');
      if (/"pricingUrl"\s*:/i.test(text) || /"code"\s*:\s*(?:"112"|112)(?=\s*(?:[,}\]]|$))/i.test(text)) return 'exhausted';
      if (/Billing daily count exceeded/i.test(text) || /"code"\s*:\s*(?:"110"|110)(?=\s*(?:[,}\]]|$))/i.test(text)) daily=true;
    } else if (value && typeof value==='object') {
      for (const [key,field] of Object.entries(value)) {
        if (key.toLowerCase()==='code') {
          if ([112,'112'].includes(field)) return 'exhausted';
          if ([110,'110'].includes(field)) daily=true;
        } else if (key==='pricingUrl' && nonempty(field)) return 'exhausted';
        else if (typeof field==='object' || ['message','msg','detail','error'].includes(key)) pending.push(field);
      }
    }
  }
  return daily ? 'daily' : '';
}
const riskRestrictions = {
  RISK_BLOCKED: '设备风控未通过，请检查本人设备设置',
  RISK_DEPENDENCY_UNAVAILABLE: '设备风控依赖暂不可用',
  VERIFY_REQUIRED: '服务要求在官方客户端完成验证',
  CAPTCHA_REQUIRED: '服务要求在官方客户端完成验证',
  RATE_LIMITED: '触发服务限流，结束本轮账号任务',
  TOO_MANY_REQUESTS: '触发服务限流，结束本轮账号任务',
  DEVICE_LIMIT: '服务限制设备，请在官方客户端处理',
  DEVICE_LIMIT_EXCEEDED: '服务限制设备，请在官方客户端处理',
};
class ProviderRestrictionError extends Error {}
class QuotaLimitError extends ProviderRestrictionError {
  constructor(kind, time=Date.now()) {
    const target=new Date(time);
    target.setHours(24,0,0,0);
    const exhausted=kind==='exhausted';
    const seconds=exhausted ? 1800 : Math.max(60,Math.min(21600,Math.floor((target.getTime()-time)/1000)));
    super(exhausted ? '额度已耗尽（112），建议30分钟后重试' : `每日计费次数已达上限（110），建议${seconds}秒后重试`);
    this.seconds=seconds;
  }
}
function providerRestriction(body) {
  const limit = quotaLimit(body);
  if (limit) return new QuotaLimitError(limit);
  const pending = [body];
  while (pending.length) {
    const value = pending.pop();
    if (typeof value === 'string') {
      const code = /"(?:failureCode|errorCode|code)"\s*:\s*"([A-Z_]+)"/i
        .exec(value.replace(/\\+"/g, '"'))?.[1]?.toUpperCase();
      if (Object.hasOwn(riskRestrictions,code)) return new ProviderRestrictionError(riskRestrictions[code]);
      if (/captcha|challenge required|verify you are human|安全验证|设备上限|请求过于频繁/i.test(value)) {
        return new ProviderRestrictionError('服务要求验证或限制账号请求，请在官方客户端处理');
      }
    } else if (value && typeof value === 'object') {
      for (const [key, field] of Object.entries(value)) {
        if (typeof field === 'string' && /^(?:failureCode|errorCode|code)$/i.test(key)
            && Object.hasOwn(riskRestrictions, field.toUpperCase())) {
          return new ProviderRestrictionError(riskRestrictions[field.toUpperCase()]);
        }
        if (typeof field === 'object' || /^(?:message|msg|detail|error)$/i.test(key)) pending.push(field);
      }
    }
  }
  return null;
}
function authDead(q) {
  return q.status===401 || [q.data,payload(q.data)].some(d=>
    d && [d.code,d.Code].some(code=>['105','10019901001'].includes(String(code))));
}
function minimalHeaders(a,token) {
  if (patOf(a) || sourceTokenAccounts.has(a)) return {...headers(a,token),'Content-Type':'application/json'};
  return {'Authorization':`Bearer ${token}`,'Cosy-ClientType':a.device.clientType,'User-Agent':'Qoder','Content-Type':'application/json'};
}
async function campaignList(a,token,r) {
  const url=accountBase(a)+'/sash/api/v1/me/campaigns'+(!force && (migratedAccounts.has(a) || patOf(a) || creditsOnly(a))?'':'?forceRefresh=true');
  const get=()=>request(url,'GET',headers(a,token));
  if (onceOnly || !sourceTokenAccounts.has(a)) return get();
  for (let attempt=0;;attempt++) {
    let reply, failure;
    try {
      reply=await get();
      if (!transientStatus(reply.status) || authDead(reply)) return reply;
    } catch (error) {
      if (!(error instanceof TransientRequestError)) throw error;
      failure=error;
    }
    const delay=Math.max(sourceQueryRetryDelays[attempt] ?? Infinity,reply?.retryAfter ?? failure?.retryAfter ?? 0);
    if (Date.now()-started+delay+requestTimeout>sourceQueryBudget) {
      if (failure) throw failure;
      return reply;
    }
    log(`⚠️ 账号${r.account} 活动查询${reply ? ' HTTP '+reply.status : '传输失败'}，${Math.ceil(delay/1000)}秒后只读重查`);
    await sleep(delay);
  }
}
async function queryCampaigns(a,index,r,allowRefresh=true) {
  let token=a.accessToken || a.access_token;
  const once=async()=>{
    const q=await campaignList(a,token,r);
    log(`账号${r.account} 活动查询 HTTP ${q.status}`);
    return q;
  };
  let q=await once();
  if (allowRefresh && mayRefresh(a) && authDead(q) && (a.refreshToken || a.refresh_token)) {
    log(`账号${r.account} HTTP 或已知业务码表示鉴权失效，续期后仅重试一次`);
    token=await stage(r,'鉴权失效续期',()=>refresh(a,index),'刷新令牌'); q=await once();
  }
  const d=campaignBody(q);
  if (!d) throw new Error(`活动查询失败或响应契约不符（HTTP ${q.status}）`);
  identity(q.data,a); if(d!==q.data) identity(d,a);
  log(`账号${r.account} 返回活动${d.campaigns.length}项`);
  return {...q,data:patOf(a) ? {...d,campaigns:d.campaigns.map(normalizePatCampaign)} : d};
}
function windowRemaining(time=Date.now()) {
  const bj=new Date(time+8*3600000);
  if (bj.getUTCHours()!==10) return 0;
  return Math.max(0,(retryEndMinute-bj.getUTCMinutes())*60000-bj.getUTCSeconds()*1000-bj.getUTCMilliseconds());
}
const sleep = ms => new Promise(resolve=>setTimeout(resolve,ms));
function looksPro(c) {
  return ['campaignKey','actionType','title','name','campaignName'].some(k=>/pro|upgrade/i.test(String(c[k] || ''))) ||
    (String(c.benefit?.kind).toUpperCase()==='CREDITS' && Number(c.benefit.amount)>=1000);
}
async function diagnostic(r,title,fn,task) {
  const t=Date.now(); r.total++;
  log(`账号${r.account} 阶段${r.total} ${title} 开始`);
  try {const value=await fn(); outcome(r,task,'success'); log(`✅ 账号${r.account} ${title} 完成，耗时${Date.now()-t}毫秒`); return value;}
  catch (e) {
    if (e instanceof ProviderRestrictionError) {
      outcome(r,task,'failed');
      if (e instanceof QuotaLimitError) r.cooldown={seconds:e.seconds,reason:e.message};
      log(`❌ 账号${r.account} ${title}：${e.message}，耗时${Date.now()-t}毫秒`);
      throw e;
    }
    outcome(r,task,'skipped');
    log(`⚠️ 账号${r.account} ${title} 不可用，耗时${Date.now()-t}毫秒`);
    return null;
  }
}
async function rewardOf(a,c,token,statusOnly=false) {
  const id=campaignId(c);
  if (!validCampaignId(id)) throw new Error('缺少有效活动标识');
  // 奖励页只读接口按来源仅用鉴权及客户端头，不发送设备身份。
  const q=await request(accountBase(a)+'/sash/api/v1/me/campaigns/'+encodeURIComponent(String(id))+'/reward','GET',
    {...minimalHeaders(a,token),Accept:'application/json','Accept-Language':'zh-CN',Origin:accountBase(a)});
  const d=payload(q.data);
  if (q.status!==200 || !businessOK(q.data) || !businessOK(d)) throw new Error('奖励查询失败');
  identity(q.data,a); if(d!==q.data) identity(d,a);
  if (statusOnly) return {status:d.status==='CLAIMED'?'CLAIMED':'UNCONFIRMED'};
  const b=d.benefit && typeof d.benefit==='object' ? d.benefit : d;
  const amount=Number(b.amount);
  if (b.amount==null || !Number.isFinite(amount) || amount<0) throw new Error('奖励面值未知');
  return {kind:String(d.kind || b.kind || '').toUpperCase(),amount,status:d.status==='CLAIMED'?'CLAIMED':'UNCONFIRMED'};
}
async function quotaRemaining(a,token) {
  const q=await request(accountBase(a)+'/api/v2/quota/usage','GET',headers(a,token));
  const d=payload(q.data);
  if (q.status!==200 || !businessOK(q.data) || !businessOK(d)) throw new Error('额度查询失败');
  identity(q.data,a); if(d!==q.data) identity(d,a);
  const pools=[d.userQuota,d.addOnQuota,d.orgResourcePackage,...(Array.isArray(d.dedicatedResourcePackages)?d.dedicatedResourcePackages:[])];
  const values=pools.filter(p=>p && p.remaining!=null).map(p=>Number(p.remaining));
  if (!values.length || values.some(n=>!Number.isFinite(n))) throw new Error('额度响应契约不符');
  return values.reduce((n,v)=>n+v,0);
}
const claimFailures={
  REDEMPTION_CODE_OUT_OF_STOCK:'今日名额已发完', SAME_PERSON_ALREADY_CLAIMED:'同一设备身份下其他账号已领取',
  CAMPAIGN_NOT_ACTIVE:'活动尚未开放或已结束', ACHIEVEMENT_NOT_COMPLETED:'活动条件尚未完成'
};
function claimVerdict(q, patMode=false) {
  const d=payload(q.data);
  const bodies=[d,q.data].filter(x=>x && typeof x==='object');
  const replay=bodies.some(b=>b.replayed===true || ['ALREADY_CLAIMED','REPLAYED'].includes(b.result) ||
    ['ALREADY_CLAIMED','REPLAYED'].includes(b.status) ||
    ['ALREADY_CLAIMED','REPLAYED'].includes(b.failureCode) || ['ALREADY_CLAIMED','REPLAYED'].includes(b.errorCode));
  if ([200,201,409].includes(q.status) && replay && (q.status===409 || businessOK(q.data) && businessOK(d))) return 'already';
  const failure=bodies.some(b=>b.failureCode || b.errorCode);
  const reason=bodies.flatMap(b=>[b.failureCode,b.errorCode]).find(code=>typeof code==='string' && Object.hasOwn(claimFailures,code));
  const explanation=claimFailures[reason];
  if (failure) throw new Error(explanation || `领取业务拒绝：HTTP ${q.status}`);
  if ([200,201].includes(q.status) && businessOK(q.data) && businessOK(d) && (d.status==='CLAIMED' || patMode && d.status==null && d.benefit && Number.isFinite(Number(d.benefit.amount)) && Number(d.benefit.amount)>0)) return 'claimed';
  throw new Error(`领取未确认：HTTP ${q.status}`);
}
function legacyDevice() {
  const suffix={clientType:'CLIENT_TYPE',machineOS:'MACHINE_OS',machineHostname:'MACHINE_HOSTNAME',machineId:'MACHINE_ID',machineToken:'MACHINE_TOKEN',machineCode:'MACHINE_CODE',machineType:'MACHINE_TYPE',version:'VERSION'};
  return Object.fromEntries(fields.map(f=>[f,process.env['QODER_COSY_'+suffix[f]] ||
    (['machineToken','machineCode','machineType'].includes(f) ? process.env['QODER_'+suffix[f]] : '') || importedConfig.device?.[f] || (f==='clientType'?'10':'')]));
}
function legacyAccounts(raw,region) {
  const first=s=>{const i=s.indexOf('|'); return i<0?[s,'',false]:[s.slice(0,i),s.slice(i+1),true];};
  const isToken=s=>/^(dt-|drt-|jt-|jrt-|eyJ)/.test(s) || s.length>80 || s.split('.').length>=3;
  return (raw || '').split(/\r?\n/).map(s=>s.trim()).filter(s=>s && !s.startsWith('#')).map(line=>{
    if (/^["']/.test(line) && line.at(-1)===line[0]) line=line.slice(1,-1);
    let [head,tail,has]=first(line), name='', accessToken=head, refreshToken='', uid='';
    if (has) {
      if (isToken(head) || !tail.includes('|') && !isToken(tail)) refreshToken=tail;
      else {name=head; const parts=first(tail); accessToken=parts[0]; refreshToken=parts[1];
        // 旧四字段格式明确规定最后一项为公开 UID；含分隔符凭据请改用 JSON。
        if (parts[2] && refreshToken.includes('|')) [refreshToken,uid]=first(refreshToken);
      }
    }
    return {name,accessToken,refreshToken,uid,region,device:legacyDevice(),enabled:enabled(process.env.QODER_ENABLED)};
  });
}
function legacyInputs() {
  return [...legacyAccounts(process.env.QODER_TOKENS,'cn'),...legacyAccounts(process.env.QODER_GLOBAL_TOKENS,'global')];
}
function appendSourceTokenInputs() {
  const tokens=(process.env.QODER_TOKEN || '').split(/\r?\n/).map(line=>line.trim()).filter(Boolean);
  for (const token of tokens) {
    const account=normalizeAccount({token,authMode:'credits',region:'cn',enabled:enabled(process.env.QODER_ENABLED)});
    accounts.push(account);
    sourceTokenAccounts.add(account);
  }
}
function sameAccountSettings(a,b) {
  return a && (a.region || (base==='https://openapi.qoder.sh'?'global':'cn'))===b.region &&
    !creditsOnly(a) && !patOf(a) && !a.serverchan && !a.pushplus && !a.qywx &&
    !force && !enabled(process.env.QODER_PRO_UPGRADE) &&
    a.expiresAt==null && (a.enabled===true || a.qiandao==='是')===b.enabled &&
    (nonempty(a.accessToken) || nonempty(a.refreshToken)) &&
    a.accessToken===b.accessToken && (a.refreshToken || '')===b.refreshToken &&
    fields.every(key=>a.device[key]===b.device[key]);
}
function accountCredentialKeys(a) {
  const origin = accountBase(a);
  const keys=[['pat',patOf(a)],['access',a.accessToken || a.access_token],['refresh',a.refreshToken || a.refresh_token]]
    .filter(([,value]) => nonempty(value))
    .map(([kind,value]) => crypto.createHash('sha256').update(origin).update('\0')
      .update(kind).update('\0').update(value).digest('hex'));
  const verified=verifiedAccountKeys.get(a);
  if (verified) keys.push(verified);
  return keys;
}
async function claimRegionalPat(a, index, r, credentialKeys) {
  const token=await stage(r,'按账号区域兑换任务令牌',()=>exchangePat(a),'PAT兑换');
  for (const key of accountCredentialKeys(a)) credentialKeys.add(key);
  const activity=await stage(r,'查询本区每日签到活动',async()=>{
    const q=await queryCampaigns(a,index,r,false);
    r.activityCount=q.data.campaigns.length;
    const first=q.data.campaigns.find(c=>c?.actionType==='CLAIM_BENEFIT' && c.claimStatus!=='EXPIRED');
    if (!first) throw new Error('当前没有有效的每日签到活动');
    return first;
  },'查询活动');
  for (const key of accountCredentialKeys(a)) credentialKeys.add(key);
  if (activity.claimStatus==='CLAIMED') {
    await stage(r,'确认每日积分状态',async()=> 'already','领取活动');
    r.status='already-complete';
    return;
  }
  const id=campaignId(activity);
  const validId=validCampaignId(id);
  const markers=validId ? [...credentialKeys].map(key=>`${key}:${id}`) : [];
  if (markers.some(marker=>claimAttempts.has(marker))) {
    r.total++;
    outcome(r,'领取活动','skipped');
    r.status='skipped';
    log(`⏭️ 账号${r.account} 同一区域和凭据已提交该活动的领取`);
    return;
  }
  const result=await stage(r,'领取一项每日签到积分',async()=>{
    if (!validId || activity.claimStatus!=='CLAIMABLE') throw new Error('活动缺少有效领取状态或编号');
    for (const marker of markers) claimAttempts.add(marker);
    const url=accountBase(a)+'/sash/api/v1/me/campaigns/'+encodeURIComponent(String(id))+'/claim';
    const reply=await request(url,'POST',{...headers(a,token),'Content-Type':'application/json'},{});
    const receipt=payload(reply.data);
    if (reply.status!==200 || !businessOK(reply.data) || !businessOK(receipt)) {
      throw new Error(`领取未通过业务校验（HTTP ${reply.status}）`);
    }
    if (receipt.replayed===true) return 'already';
    if (receipt.status!=='CLAIMED' && receipt.success!==true) throw new Error('官方未确认领取结果');
    const amount=Number(receipt.benefit?.amount ?? reply.data.benefit?.amount);
    if (Number.isFinite(amount) && amount>0) {
      r.credits=amount;
      r.receiptCredits=amount;
      log(`账号${r.account} 确认领取 ${amount} Credits`);
    }
    return 'claimed';
  },'领取活动');
  r.status=result==='already'?'already-complete':'success';
}
async function one(a,index) {
  const t=Date.now(); const r={account:index+1,total:0,success:0,alreadyComplete:0,skipped:0,failed:0,status:'failure',credits:0}; results.push(r);
  const migration=migratedAccounts.get(a);
  const timeout=Number.parseInt(process.env.AIDAKA_TIMEOUT_MS || '',10);
  const aiTimeout=Number.parseInt(process.env.CHECKIN_HTTP_TIMEOUT || '',10)*1000;
  if (migration?.stage==='aidaka' && Number.isFinite(timeout)) requestTimeout=Math.min(120000,Math.max(1000,timeout));
  if (migration?.stage==='ai-ide' && Number.isFinite(aiTimeout)) requestTimeout=Math.min(120000,Math.max(1000,aiTimeout));
  log(`==== 账号 ${r.account}/${accounts.length} 开始处理 ====`);
  const primaryTask=action==='doctor' ? '参数校验' : action==='refresh' ? '刷新令牌' : action==='status' ? '查询活动' : '领取活动';
  const skipPrimary=()=>{r.total++; outcome(r,primaryTask,'skipped');};
  const credentialKeys = new Set();
  try {
    await stage(r,'参数校验',async()=>{
      if (!a || typeof a!=='object' || Array.isArray(a)) throw new Error('账号行必须是 JSON 对象');
      if (suppressedAccounts.has(a)) return;
      if (a.region!==undefined && !['cn','global'].includes(a.region)) throw new Error('账号区域必须为 cn 或 global');
      if (a.authMode!==undefined && !creditsOnly(a)) throw new Error('authMode 仅支持 credits；设备账号请省略此字段');
      if (creditsOnly(a)) {
        if (accountBase(a)!=='https://openapi.qoder.com.cn' || patOf(a) || a.refreshToken || a.refresh_token) throw new Error('纯访问令牌模式仅中国区且不能混入 PAT 或刷新令牌');
        if (!nonempty(a.accessToken) || /\s/.test(a.accessToken)) throw new Error('纯访问令牌必须为不带 Bearer 前缀的非空单行值');
        if (a.expiresAt!==undefined && (epochSeconds(a.expiresAt)===null || epochSeconds(a.expiresAt)<=Date.now()/1000)) throw new Error('访问令牌有效期无效或已过期');
      }
      if (a[legacyRegionalPat] && !/^[\x21-\x7e]+$/.test(patOf(a)||'')) throw new Error('地区 PAT 需要单行可打印授权值');
      if (patOf(a) && !a[legacyRegionalPat] && accountBase(a)!=='https://openapi.qoder.com.cn') throw new Error('规范 PAT 来源仅支持中国区');
      const legacy=migratedAccounts.get(a);
      const required=legacy?.stage==='ai-ide' ? ['machineId','machineToken','machineCode','machineType'] :
        legacy?.stage==='aidaka' ? ['machineToken'] : fields;
      if (!a.excluded && !patOf(a) && !creditsOnly(a) && (!a.device || required.some(f=>!nonempty(a.device[f])))) throw new Error('缺少本人账号配套的 Cosy 设备请求头');
      if (!nonempty(patOf(a)) && !nonempty(a.accessToken || a.access_token) && !nonempty(a.refreshToken || a.refresh_token)) throw new Error('至少提供一项有效访问或刷新令牌');
      for (const k of ['personalToken','pat','personal_token','accessToken','access_token','refreshToken','refresh_token','serverchan','pushplus','qywx']) if (a[k]!==undefined && a[k]!=='' && !nonempty(a[k])) throw new Error('凭据必须为单行字符串');
      if (action==='doctor' && !patOf(a)) {
        const expiry=a.expiresAt==null ? tokenExpiry(a.accessToken) : epochSeconds(a.expiresAt);
        if (a.expiresAt!=null && expiry===null) throw new Error('访问令牌有效期格式无效');
        if (expiry!==null && expiry<=Date.now()/1000) throw new Error('访问令牌已过期，请核对本人授权参数');
        log(expiry===null ? '本地参数通过，有效期未知' : '本地参数通过，访问令牌在已知有效期内');
      }
    },'参数校验');
    if (a.excluded===true || suppressedAccounts.has(a)) {skipPrimary(); r.status='skipped';
      log(`⏭️ 账号${r.account} ${suppressedAccounts.get(a) || '已配置停领'}`); return;}
    if (only && index+1!==only) {skipPrimary(); r.status='skipped'; log(`⏭️ 账号${index+1} 不在指定执行范围`); return;}
    if (action==='doctor') {r.status=dry?'dry-run':'success'; return;}
    if (action!=='status' && a.enabled!==true && a.qiandao!=='是') {skipPrimary(); r.status='skipped'; log(`⏭️ 账号${index+1} 签到未启用`); return;}
    if (patOf(a) && action!=='checkin') await stage(r,'PAT 动作校验',async()=>{throw new Error('PAT 仅支持签到；只读或仅刷新请使用访问或刷新令牌账号');},'参数校验');
    if (migration?.stateFile && !dry && action!=='doctor') await stage(r,'读取本人旧凭据文件',async()=>applyMigratedState(a,migratedState(a)));
    if (action==='refresh' && !nonempty(a.refreshToken || a.refresh_token)) {await stage(r,'刷新参数校验',async()=>{throw new Error('仅刷新模式必须提供刷新令牌');},'参数校验');}
    if (action==='status' && !nonempty(a.accessToken || a.access_token)) {await stage(r,'只读参数校验',async()=>{throw new Error('只读模式必须提供有效访问令牌，不执行刷新');},'参数校验');}
    if (creditsOnly(a) && action==='refresh') await stage(r,'动作校验',async()=>{throw new Error('纯访问令牌不支持续期，请配置完整设备账号');},'参数校验');
    if (dry) {
      if (a[legacyRegionalPat]) {
        await stage(r,'断网流程预演',async()=>log('将按指定区域处理一项每日活动；本次未发请求、未写回'));
        for (const task of ['PAT兑换','查询活动','领取活动']) {r.total++; outcome(r,task,'skipped');}
        r.status='dry-run';
        return;
      }
      await stage(r,'断网流程预演',async()=>log(patOf(a) ? '将用 PAT 兑换任务令牌并领取中国区活动；本次未发请求、未读取隐式凭据文件、未写回' : action==='status' ? '将只读查询活动状态、奖励和窗口；本次未发请求、未刷新、未领取、未写回' : action==='refresh' ? '将仅刷新令牌；本次未发请求、未写回' : creditsOnly(a) ? '将查询中国区 Credits、校验窗口、领取并回查奖励；本次未发请求、未写回' : '将优先使用访问令牌，必要时刷新，强制刷新活动；中国区空表补取，逐项领取，Pro 只读核验；本次未发请求、未写回'));
      const simulated=[primaryTask];
      if (action==='checkin') simulated.push('查询活动','奖励核验');
      if (patOf(a)) simulated.push('PAT兑换');
      if (action==='checkin' && !patOf(a) && !a.accessToken) simulated.push('刷新令牌');
      for (const task of simulated) {r.total++; outcome(r,task,'skipped');}
      r.status='dry-run'; return;
    }
    for (const key of accountCredentialKeys(a)) credentialKeys.add(key);
    if ([...credentialKeys].some(key => restrictedCredentials.has(key))) {
      skipPrimary();
      r.status='skipped';
      log(`⏭️ 账号${r.account} 同一区域相同凭据已收到官方限制，本轮跳过`);
      return;
    }
    if (a[legacyRegionalPat]) {
      await claimRegionalPat(a,index,r,credentialKeys);
      return;
    }
    if (action==='status') {
      const q=await stage(r,'只读查询活动',()=>queryCampaigns(a,index,r,false),'查询活动');
      r.activityCount=q.data.campaigns.length;
      await stage(r,'整理活动状态',async()=>{
        r.campaigns=q.data.campaigns.map((c,i)=>{
          if (!c || typeof c!=='object') throw new Error('活动项目契约不符');
          const status=['CLAIMABLE','CLAIMED','PENDING','EXPIRED'].includes(c.claimStatus) ? c.claimStatus : 'UNKNOWN';
          const amount=Number(c.benefit?.amount);
          const time=v=>{const n=epochSeconds(v);return n!==null && n>0 && n<8640000000000 ? new Date(n*1000).toISOString() : null;};
          return {index:i+1,status,amount:c.benefit?.amount!=null && Number.isFinite(amount) && amount>=0 ? amount : null,startAt:time(c.startAt),endAt:time(c.endAt)};
        });
        for (const c of r.campaigns) log(`账号${r.account} 活动${c.index} 状态${c.status} 奖励${c.amount ?? '未知'} Credits 窗口${c.startAt || '未知'} 至 ${c.endAt || '未知'}`);
      });
      r.status='success'; return;
    }
    if (action==='refresh') {await stage(r,'仅刷新令牌',()=>refresh(a,index),'刷新令牌'); r.status='success'; return;}
    let token=a.accessToken || a.access_token;
    if (patOf(a)) token=await stage(r,'PAT 兑换任务令牌',()=>exchangePat(a),'PAT兑换');
    else if (!token) token=await stage(r,'获取访问令牌',()=>refresh(a,index),'刷新令牌');
    else if ((refreshMargin!==null || migration?.stage==='ai-ide') && mayRefresh(a) && (a.refreshToken || a.refresh_token)) {
      const expires=epochSeconds(a.expiresAt) || tokenExpiry(token);
      if (expires && expires-Date.now()/1000<=(refreshMargin ?? 72)*3600) {
        const refreshed=await diagnostic(r,'临期续期',()=>refresh(a,index),'刷新令牌');
        if (refreshed) token=refreshed;
        else if (expires<=Date.now()/1000) await stage(r,'过期令牌检查',async()=>{throw new Error('访问令牌过期且刷新失败，请重新获取本人凭据');});
        else log(`账号${r.account} 刷新失败，沿用未过期访问令牌`);
      }
    }
    let q=await stage(r,'查询活动',()=>queryCampaigns(a,index,r),'查询活动');
    for (let attempt=1; !migration && !onceOnly && attempt<emptyTimes && !q.data.campaigns.some(c=>c?.actionType==='CLAIM_BENEFIT'); attempt++) {
      await stage(r,'空活动等待',async()=>{log(`账号${r.account} 无普通活动，第${attempt+1}/${emptyTimes}轮，等待${emptyWait}秒`); await sleep(emptyWait*1000);});
      q=await stage(r,'空活动重新查询',()=>queryCampaigns(a,index,r),'查询活动');
    }
    const independentLegacy=migration || appendedLegacyAccounts.has(a) || sourceTokenAccounts.has(a);
    const extraPro=!independentLegacy && accountBase(a)==='https://openapi.qoder.com.cn' && enabled(process.env.QODER_PRO_UPGRADE);
    const eligible=c=>c && (!(migration || creditsOnly(a)) || c.benefit?.kind==='CREDITS') &&
      (c.actionType==='CLAIM_BENEFIT' || migration?.stage==='aidaka' && !c.actionType || extraPro && looksPro(c));
    for (let attempt=0; !migration && !onceOnly && enabled(process.env.QODER_WINDOW_RETRY) && attempt<retryMax && windowRemaining()>0 &&
      !q.data.campaigns.some(c=>eligible(c) && ['CLAIMABLE','CLAIMED'].includes(c.claimStatus)); attempt++) {
      await stage(r,'等待活动开窗',async()=>{
        const delay=Math.min(retryGap*1000,windowRemaining());
        log(`账号${r.account} 暂未下发，等待${Math.ceil(delay/1000)}秒`); await sleep(delay);
      });
      if (!windowRemaining()) break;
      q=await stage(r,'开窗重新查询',()=>queryCampaigns(a,index,r),'查询活动');
    }
    token=a.accessToken || a.access_token;
    const benefits=q.data.campaigns.filter(eligible);
    const claimable=benefits.filter(c=>c.claimStatus==='CLAIMABLE' || migration?.stage==='aidaka' &&
      ['', 'UNCLAIMED','NOT_CLAIMED','PENDING','AVAILABLE'].includes(c.claimStatus || ''));
    r.activityCount=q.data.campaigns.length;
    const verify=!migration && !creditsOnly(a) && !disabled(process.env.QODER_PRO_VERIFY) && accountBase(a)==='https://openapi.qoder.com.cn';
    for (const key of accountCredentialKeys(a)) credentialKeys.add(key);
    let probes=0;
    let duplicateClaims=0;
    for (const c of claimable) {
      const cid=campaignId(c);
      const validId=validCampaignId(cid);
      const attemptKeys=validId ? [...credentialKeys].map(key => `${key}:${String(cid)}`) : [];
      if (attemptKeys.some(key => claimAttempts.has(key))) {
        duplicateClaims++;
        skipPrimary();
        log(`⏭️ 账号${r.account} 同一凭据和活动已提交过领取请求，跳过重复项`);
        continue;
      }
      try {await stage(r,'领取活动',async()=>{
        if (!activeWindow(c)) throw new Error('活动窗口无效或未开放，已停止领取');
        if (!validId) throw new Error('活动缺少标识');
        let pro=looksPro(c);
        if (verify && (pro || probes<5)) {
          probes++;
          const reward=await diagnostic(r,'只读核验奖励面值',()=>rewardOf(a,c,token),'奖励核验');
          if (reward) {pro=pro || reward.kind==='CREDITS' && reward.amount>=1000; log(`账号${r.account} 奖励面值${reward.amount}，${pro?'识别为 Pro 升级候选':'普通活动'}`);}
        }
        const before=verify && pro ? await diagnostic(r,'领取前回读总剩余额度',()=>quotaRemaining(a,token),'额度核验') : null;
        for (const key of attemptKeys) claimAttempts.add(key);
        const cr=await request(accountBase(a)+'/sash/api/v1/me/campaigns/'+encodeURIComponent(String(cid))+'/claim','POST',{...headers(a,token),Origin:accountBase(a)},patOf(a) || sourceTokenAccounts.has(a) ? undefined : {});
        log(`账号${r.account} 领取 HTTP ${cr.status}`);
        if (cr.status===401) throw new ProviderRestrictionError('领取时访问令牌被拒绝（HTTP 401），请重新取得本人令牌');
        let verdict;
        try {verdict=claimVerdict(cr,!!patOf(a));}
        catch (error) {
          if (!migration || cr.status!==200 && !transientStatus(cr.status)) throw error;
          const checked=await queryCampaigns(a,index,r,false);
          if (!checked.data.campaigns.some(row=>validCampaignId(campaignId(row)) && String(campaignId(row))===String(cid) && row.claimStatus==='CLAIMED')) throw error;
          verdict='already';
        }
        const d=payload(cr.data);
        identity(cr.data,a,[d?.redemptionCode]); if(d!==cr.data) identity(d,a,[cr.data?.redemptionCode]);
        const checked=migration ? null : await diagnostic(r,'领取后回查奖励',()=>rewardOf(a,c,token,true),'奖励核验');
        if (checked?.status==='CLAIMED') r.rewardConfirmed=(r.rewardConfirmed || 0)+1;
        log(checked?.status==='CLAIMED' ? `账号${r.account} 奖励回查：官方返回 CLAIMED` : `账号${r.account} 领取已确认，奖励到账状态待核验`);
        if (verdict==='already') {if(patOf(a)) log('OK already-claimed'); log('☑️ 服务端确认活动已领取，未重复计入 Credits'); return verdict;}
        if (verify && pro) {
          const after=await diagnostic(r,'领取后回读总剩余额度',async()=>{await sleep(2000); return quotaRemaining(a,token);},'额度核验');
          if (after!==null) r.quotaRemaining=after;
          if (before!==null && after!==null) {const delta=after-before; log(delta>0 ? `账号${r.account} Pro 额度回读增加 ${delta}` : `账号${r.account} Pro 领取已确认，额度暂未增加，待到账核验`);}
          else log(`账号${r.account} Pro 领取已确认，额度回读不可用，到账待核验`);
        }
        const amount=Number(d.benefit?.amount ?? c.benefit?.amount ?? 0);
        if (Number.isFinite(amount)) r.credits+=amount;
        const kind=d.benefit?.kind ?? c.benefit?.kind;
        if (d.benefit?.amount!=null && (kind==null || kind==='CREDITS') && Number.isFinite(amount) && amount>0) {
          r.receiptCredits=(r.receiptCredits || 0)+amount;
        }
        if (patOf(a)) log(`OK claimed +${Number.isFinite(amount) ? amount : 0} credits`);
        log(`领取已确认，回执注明 ${r.receiptCredits || 0} Credits`);
        const days=Number(d.benefit?.validity?.days);
        if(Number.isFinite(days) && days>0) log(`奖励有效期 ${days} 天`);
      },'领取活动');} catch (e) {
        if (e instanceof ProviderRestrictionError) throw e;
      }
    }
    if (r.failed) r.status='failure';
    else if (claimable.length && duplicateClaims===claimable.length) r.status='skipped';
    else if (claimable.length) r.status=r.alreadyComplete===claimable.length-duplicateClaims ? 'already-complete' : 'success';
    else {
      if (benefits.some(b=>b.claimStatus==='CLAIMED' && activeWindow(b))) {r.total++; outcome(r,'领取活动','already_complete'); r.status='already-complete'; if(patOf(a)) log('OK already-claimed'); log('☑️ 今日已领取');}
      else {skipPrimary(); r.status='unavailable'; if ((a.region || process.env.QODER_REGION)==='global') log('国际区活动窗口北京时间 10:00 开启，暂未下发不视为领取成功'); log(benefits.length ? '⏭️ 活动待下发，等下轮' : '⏭️ 活动未开放');}
    }
  } catch (error) {
    if (error instanceof ProviderRestrictionError) {
      for (const key of accountCredentialKeys(a)) credentialKeys.add(key);
      for (const key of credentialKeys) restrictedCredentials.add(key);
    }
    r.status='failure';
  }
  finally {
    requestTimeout=30000;
    r.elapsedMs=Date.now()-t;
    saveCheckinRecord(r);
    logAccountCounts(`账号 ${r.account}/${accounts.length} 统计汇总`,r);
    log(`==== 账号 ${r.account} 处理结束 · 耗时 ${r.elapsedMs} 毫秒 · 状态 ${r.status} ====`);
  }
}
function logAccountCounts(heading,r) {
  log('='.repeat(60));
  log(`📊 === ${heading} ===`);
  log(`📋 总数 ${r.total}`);
  log(`✅ 成功 ${r.success}`);
  log(`☑️ 已完成 ${r.alreadyComplete}`);
  log(`⏭️ 跳过 ${r.skipped}`);
  log(`❌ 失败 ${r.failed}`);
  log('='.repeat(60));
}
function saveCheckinRecord(r) {
  if (dry || action==='doctor' || (!checkinDir && !process.env.QODER_CHECKIN_LOG_DIR)) return;
  // 仅序号与统计，不保存身份、活动 ID、凭据及其哈希；绝不读取记录以跳过核验。
  const day=new Date(Date.now()-2*3600000).toISOString().slice(0,10);
  const record={account:r.account,status:r.status,credits:r.credits,total:r.total,success:r.success,
    alreadyComplete:r.alreadyComplete,skipped:r.skipped,failed:r.failed,elapsedMs:r.elapsedMs,checkedAt:stamp()};
  try {
    if (checkinDir) {
      fs.mkdirSync(checkinDir,{recursive:true,mode:0o700});
      const dest=path.join(checkinDir,`${day}-account-${r.account}.json`), temp=`${dest}.${process.pid}.tmp`;
      try {fs.writeFileSync(temp,JSON.stringify(record)+'\n',{mode:0o600,flag:'wx'});fs.renameSync(temp,dest);}
      finally {try {fs.unlinkSync(temp);} catch {}}
    }
    if (process.env.QODER_CHECKIN_LOG_DIR) {
      fs.mkdirSync(process.env.QODER_CHECKIN_LOG_DIR,{recursive:true,mode:0o700});
      const dest=path.join(process.env.QODER_CHECKIN_LOG_DIR,`claim-${day}.log`);
      fs.appendFileSync(dest,JSON.stringify(record)+'\n',{mode:0o600});fs.chmodSync(dest,0o600);
    }
  } catch {log('⚠️ 可选脱敏记录写入失败，保留业务退出码');}
}
function sendQinglong(modulePath,title,body) {
  if (dry) throw new Error('预演禁止调用通知模块');
  // 使用同一 Node.js 运行时隔离可选青龙模块的输出，防止它打印配置或响应。
  const program=`let raw='';process.stdin.setEncoding('utf8');process.stdin.on('data',c=>raw+=c);process.stdin.on('end',async()=>{try{const p=JSON.parse(raw),m=require(process.argv[1]);if(typeof m.sendNotify!=='function')throw Error();const r=await m.sendNotify(p.title,p.body);process.exit(r===false?1:0);}catch{process.exit(1);}});`;
  return new Promise((resolve,reject)=>{
    const child=spawn(process.execPath,['-e',program,path.resolve(modulePath)],{stdio:['pipe','ignore','ignore']});
    const timer=setTimeout(()=>{child.kill('SIGKILL');reject(new Error('通知超时'));},30000);
    child.on('error',()=>{clearTimeout(timer);reject(new Error('通知执行失败'));});
    child.on('close',code=>{clearTimeout(timer);if(code===0) resolve();else reject(new Error('通知发送失败'));});
    child.stdin.on('error',()=>{});
    child.stdin.end(JSON.stringify({title,body}));
  });
}
async function sendPanelNotification(title,body) {
  if (typeof globalThis.QLAPI?.systemNotify==='function') {
    let timer;
    try {
      const reply=await Promise.race([globalThis.QLAPI.systemNotify({title,content:body}),
        new Promise((_,reject)=>{timer=setTimeout(()=>reject(new Error('青龙通知超时')),30000);})]);
      return reply!==false && reply?.success!==false &&
        (reply?.code==null || [0,200,'0','200'].includes(reply.code));
    } catch {return false;}
    finally {clearTimeout(timer);}
  }
  const paths=[process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR,'sendNotify.js'),'/ql/data/scripts/sendNotify.js','/ql/scripts/sendNotify.js'].filter(Boolean);
  for (const found of [...new Set(paths)].filter(p=>fs.existsSync(p))) {
    try {await sendQinglong(found,title,body); return true;} catch {}
  }
  return false;
}
const accountStatuses={
  success:'成功', 'already-complete':'已完成', 'dry-run':'断网预演',
  failure:'失败', skipped:'已跳过', unavailable:'未确认领取'
};
function accountReport(r) {
  const fields=[accountStatuses[r.status]];
  if (r.activityCount!==undefined) fields.push(`查询到 ${r.activityCount} 项活动`);
  if (r.campaigns) {
    const labels={CLAIMABLE:'可领取',CLAIMED:'已领取',PENDING:'待下发',EXPIRED:'已过期',UNKNOWN:'未知'};
    for (const [status,label] of Object.entries(labels)) {
      const count=r.campaigns.filter(c=>c.status===status).length;
      if (count) fields.push(`${label} ${count} 项`);
    }
  }
  if (r.receiptCredits!==undefined) fields.push(`领取回执 ${r.receiptCredits} Credits`);
  if (r.rewardConfirmed) fields.push(`奖励回查确认 ${r.rewardConfirmed} 项`);
  if (r.quotaRemaining!==undefined) fields.push(`回读总剩余额度 ${r.quotaRemaining}`);
  if (r.cooldown) fields.push(r.cooldown.reason);
  return `账号${r.account}：${fields.join('，')}`;
}
function reportLines(summary) {
  return [
    `账号总数 ${summary.accounts}，${dry?'预演通过':action==='doctor'?'检查通过':'成功'} ${summary.succeeded}，失败 ${summary.failed}，跳过 ${summary.skipped}，未确认领取 ${summary.unverified}`,
    ...Object.entries(summary.task_details).map(([name,counts])=>
      `${name}：成功 ${counts.success}，已完成 ${counts.already_complete}，跳过 ${counts.skipped}，失败 ${counts.failed}`)
  ];
}
async function notifications(summary,footer) {
  const title='Qoder每日签到';
  const overview=reportLines(summary);
  const lines=[...overview,...results.map(accountReport)];
  const body=[...lines,footer].join('\n');
  log('脱敏汇总');
  for (const line of lines) log(line);
  if (action==='doctor') {log('⏭️ 本地诊断不投递通知'); return 'disabled';}
  if (!notifyEnabled) {log('⏭️ 通知已关闭'); return 'disabled';}
  if (dry) {log('⏭️ 断网预演：青龙及账号通知仅模拟'); return 'dry-run';}
  if (help && !configFailure) {log('⏭️ 参数帮助不投递通知'); return 'disabled';}
  const delivered=await sendPanelNotification(title,body);
  let failure=!delivered;
  log(delivered ? '✅ 青龙通知已发送' : '⚠️ 青龙通知不可用或发送失败，保留业务退出码');
  const accountChannels=new Map();
  const channelKey=(url,data)=>JSON.stringify([url,data.token || '']);
  for (let i=0;i<accounts.length;i++) {
    const a=accounts[i]; if (!a || typeof a!=='object' || (a.enabled!==true && a.qiandao!=='是') || (only && i+1!==only)) continue;
    const channels=[];
    if (nonempty(a.serverchan)) channels.push(['Server酱',`https://sctapi.ftqq.com/${encodeURIComponent(a.serverchan)}.send`,{},text=>({title,desp:text}),d=>d.code===0]);
    if (nonempty(a.pushplus)) channels.push(['PushPlus','https://www.pushplus.plus/send',{token:a.pushplus},
      text=>({token:a.pushplus,title,content:text,channel:'wechat',template:'txt'}),d=>d.code===200]);
    if (nonempty(a.qywx)) {
      const key=a.qywx.split('key=').pop();
      channels.push(['企业微信',`https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=${encodeURIComponent(key)}`,{},
        text=>({msgtype:'text',text:{content:text}}),d=>d.errcode===0]);
    }
    for (const [name,url,credentials,bodyFor,ok] of channels) {
      const key=channelKey(url,credentials);
      if (!accountChannels.has(key)) accountChannels.set(key,{name,url,bodyFor,ok,rows:[]});
      const result=results.find(row=>row.account===i+1);
      accountChannels.get(key).rows.push(result ? accountReport(result) : `账号${i+1}：未执行`);
    }
  }
  const globalChannels=[];
  const incomingNotify=importedConfig.notify || {};
  const plus=process.env.PLUSPLUS_TOKEN || incomingNotify.plusplusToken;
  const wecom=process.env.QYWX_TOKEN || incomingNotify.qywxToken;
  const hook=process.env.QODER_WEBHOOK || incomingNotify.webhook;
  if (nonempty(plus)) globalChannels.push(['兼容 PushPlus','https://www.pushplus.plus/send',{token:plus,title,content:body,template:'txt'},d=>d.code===200]);
  if (nonempty(wecom)) globalChannels.push(['兼容企业微信','https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key='+encodeURIComponent(wecom.split('key=').pop()),{msgtype:'text',text:{content:body}},d=>d.errcode===0]);
  if (nonempty(hook)) globalChannels.push(['兼容 Webhook',hook,{title,content:body},d=>d.success===true || d.code===0 || d.code===200]);
  if (nonempty(process.env.PUSHPLUS_TOKEN)) globalChannels.push(['全局 PushPlus','https://www.pushplus.plus/send',
    {token:process.env.PUSHPLUS_TOKEN,title,content:body,template:'txt'},d=>d.code===200]);
  if (nonempty(process.env.BARK_URL)) globalChannels.push(['Bark',process.env.BARK_URL.replace(/\/+$/,''),{title,body,group:'Qoder'},d=>d.code===200]);
  if (nonempty(process.env.WECOM_WEBHOOK)) {
    const value=process.env.WECOM_WEBHOOK;
    const url=value.startsWith('https://') ? value : 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key='+encodeURIComponent(value);
    globalChannels.push(['全局企业微信',url,{msgtype:'text',text:{content:`${title}\n${body}`}},d=>d.errcode===0]);
  }
  if (nonempty(process.env.DINGTALK_WEBHOOK)) {
    try {
      const url=new URL(process.env.DINGTALK_WEBHOOK), secret=process.env.DINGTALK_SECRET;
      if (secret) {const timestamp=String(Date.now()); url.searchParams.set('timestamp',timestamp);
        url.searchParams.set('sign',crypto.createHmac('sha256',secret).update(`${timestamp}\n${secret}`).digest('base64'));}
      globalChannels.push(['钉钉',url.toString(),{msgtype:'text',text:{content:`${title}\n${body}`}},d=>d.errcode===0]);
    } catch {failure=true; log('⚠️ 钉钉通知地址配置无效');}
  }
  const routes=new Map([...accountChannels].map(([key,{name,url,bodyFor,ok,rows}])=>
    [key,[name,url,bodyFor([...overview,...rows,footer].join('\n')),ok]]));
  for (const channel of globalChannels) routes.set(channelKey(channel[1],channel[2]),channel);
  for (const [name,url,data,ok] of routes.values()) {
    try {const target=new URL(url); if (target.protocol!=='https:' || target.username || target.password) throw new Error();
      const q=await request(target,'POST',{'Content-Type':'application/json'},data);
      if (q.status!==200 || !ok(q.data)) throw new Error(); log(`✅ ${name}汇总通知成功`);
    } catch {failure=true; log(`⚠️ ${name}汇总通知失败`);}
  }
  return failure ? 'unavailable-or-failed' : 'sent';
}
async function main() {
  log('========== 🐉 Qoder每日签到 =========='); log(`开始时间 ${stamp()}`);
  const configStarted=Date.now();
  log('阶段1 加载任务配置 开始');
  try {
    const args=process.argv.slice(2);
    const actionArgs={auto:'checkin',status:'status','--status':'status',doctor:'doctor','--refresh-only':'refresh'};
    let cliAction, cliServices;
    if (!['all','native','ai-ide','aidaka'].includes(scheduleMode)) throw new Error();
    for(let j=0;j<args.length;j++) {
      if(Object.hasOwn(actionArgs,args[j])) {
        const requested=actionArgs[args[j]];
        if (requested==='doctor') action='doctor';
        if (cliAction && cliAction!==requested) throw new Error();
        cliAction=requested;
      }
      else if(args[j]==='--force') force=true;
      else if(args[j]==='--help' || args[j]==='-h') help=true;
      else if(args[j]==='--verbose') {}
      else if(args[j]==='--no-qoder') cliServices='';
      else if(args[j]==='--no-trae') {}
      else if(args[j].startsWith('--services=')) cliServices=args[j].slice('--services='.length);
      else if(args[j]==='--checkin-dir') {checkinDir=args[++j];if(!nonempty(checkinDir)) throw new Error();}
      else if(args[j]==='--data-dir') {log('已移除桌面凭据读取，请配置 QODER_ACCOUNTS');throw new Error();}
      else if(args[j]==='--only') {if(!args[j+1] || !/^[1-9]\d*$/.test(args[j+1])) throw new Error(); only=Number(args[++j]);}
      else if (['--token','--from-file','--base-url'].includes(args[j])) {
        const flag=args[j], value=args[++j];
        if (!nonempty(value)) throw new Error();
        if (flag==='--token') tokenArg=value;
        if (flag==='--from-file') inputFile=value;
        if (flag==='--base-url') {
          const regions={'https://openapi.qoder.sh':'global','https://openapi.qoder.com.cn':'cn'};
          regionArg=regions[value.replace(/\/+$/,'')]; if (!regionArg) throw new Error();
        }
      }
      else if(!['--no-notify','--once','--dry-run','--json','silent','poll','silent-poll'].includes(args[j])) throw new Error();
    }
    if(!only && process.env.QODER_ONLY) {if(!/^[1-9]\d*$/.test(process.env.QODER_ONLY)) throw new Error(); only=Number(process.env.QODER_ONLY);}
    action=cliAction || process.env.QODER_ACTION || 'checkin';
    if(!['checkin','refresh','status','doctor'].includes(action)) throw new Error();
    if (process.env.QODER_CONFIG_FILE) {
      importedConfig=JSON.parse(fs.readFileSync(process.env.QODER_CONFIG_FILE,'utf8').replace(/^\uFEFF/,''));
      if (!importedConfig || typeof importedConfig!=='object' || Array.isArray(importedConfig)) throw new Error();
    }
    const margin=process.env.QODER_REFRESH_MARGIN_H ?? importedConfig.refreshMarginH;
    if (margin!==undefined) {if(!/^\d+$/.test(String(margin)) || !Number.isSafeInteger(Number(margin))) throw new Error(); refreshMargin=Number(margin);}
    if (process.env.QODER_EMPTY_RETRY!==undefined || process.env.QODER_EMPTY_WAIT!==undefined) {
      emptyTimes=retryInteger('QODER_EMPTY_RETRY',3,1); emptyWait=retryInteger('QODER_EMPTY_WAIT',20,0);
    }
    onceOnly=args.includes('--once');
    const profile=process.env.QODER_WINDOW_RETRY_PROFILE || 'maintained';
    if (!['maintained','upstream'].includes(profile)) throw new Error();
    const upstreamWindow=profile==='upstream';
    retryEndMinute=upstreamWindow ? 60 : 30;
    for (const [key,min,max] of [['QODER_WINDOW_RETRY_MAX',1,upstreamWindow?6:16],['QODER_WINDOW_RETRY_GAP',1,upstreamWindow?3600:300]]) {
      if (process.env[key]!==undefined && (!/^\d+$/.test(process.env[key]) || Number(process.env[key])<min || Number(process.env[key])>max)) throw new Error();
    }
    retryMax=Number(process.env.QODER_WINDOW_RETRY_MAX || (upstreamWindow ? 6 : 16));
    retryGap=Number(process.env.QODER_WINDOW_RETRY_GAP || (upstreamWindow ? 600 : 90));
    const region=regionArg || process.env.QODER_REGION || 'cn';
    if (!['cn','global'].includes(region)) throw new Error();
    base=region==='global' ? 'https://openapi.qoder.sh' : 'https://openapi.qoder.com.cn';
    file=process.env.QODER_ACCOUNTS_FILE || '';
    if (tokenArg!==undefined || inputFile) {
      const imported=tokenArg!==undefined ? {accessToken:tokenArg} : JSON.parse(fs.readFileSync(inputFile,'utf8'));
      if (!imported || typeof imported!=='object' || Array.isArray(imported)) throw new Error();
      accounts=[{...imported,accessToken:imported.accessToken || imported.access_token || imported.token,
        device:imported.device || legacyDevice(),region:regionArg || imported.region || region,
        enabled:imported.enabled===true || enabled(process.env.QODER_ENABLED)}];
      file='';
    } else if (['all','native'].includes(scheduleMode) && (file || process.env.QODER_ACCOUNTS!==undefined)) {
      const raw=file ? fs.readFileSync(file,'utf8') : process.env.QODER_ACCOUNTS;
      accounts=parseAccounts(raw); lines=accounts.map(a=>JSON.stringify(a));
    } else {
      accounts=legacyInputs();
      if (!accounts.length && process.env.QODER_CLAIM_TOKEN) accounts=process.env.QODER_CLAIM_TOKEN.split(/\r?\n/).map(s=>s.trim()).filter(Boolean).map(accessToken=>({accessToken,region,device:legacyDevice(),enabled:enabled(process.env.QODER_ENABLED)}));
    }
    if (!accounts.length && !file && process.env.QODER_ACCOUNTS===undefined && tokenArg===undefined && !inputFile && process.env.QODER_PAT) accounts=process.env.QODER_PAT.split(/\r?\n/).map(s=>s.trim()).filter(Boolean).map(personalToken=>({personalToken,region,enabled:enabled(process.env.QODER_ENABLED)}));
    accounts=accounts.map(normalizeAccount);
    const extendLegacy=tokenArg===undefined && !inputFile && enabled(process.env.QODER_USE_LEGACY_ACCOUNTS);
    const hasCanonical=file || process.env.QODER_ACCOUNTS!==undefined;
    if (extendLegacy && hasCanonical) {
      const canonicalAccounts=accounts.slice();
      for (const a of legacyInputs()) {
        if (canonicalAccounts.some(existing=>sameAccountSettings(existing,a))) {
          log('☑️ 已识别同区域、凭据及配置一致的旧入口账号，沿用规范账号');
          continue;
        }
        accounts.push(a);
        appendedLegacyAccounts.add(a);
      }
    }
    if (extendLegacy || !accounts.length && !hasCanonical && tokenArg===undefined && !inputFile) appendSourceTokenInputs();
    if (!['all','native'].includes(scheduleMode)) {accounts=[]; file='';}
    if (tokenArg===undefined && !inputFile && ['all','ai-ide'].includes(scheduleMode)) accounts.push(...legacyIdeRows(cliServices));
    if (tokenArg===undefined && !inputFile && ['all','aidaka'].includes(scheduleMode)) accounts.push(...legacyAidakaRows());
    mergeEquivalentAccounts();
    const configuredBases=process.env.QODER_BASE_URL ? process.env.QODER_BASE_URL.split(',') : importedConfig.baseUrls;
    if (configuredBases!==undefined) {
      if (!Array.isArray(configuredBases) || !configuredBases.length || configuredBases.some(u=>typeof u!=='string' || u.trim().replace(/\/+$/,'')!==base)) throw new Error();
    }
    if (help) log('参数说明见文件顶部：QODER_ACCOUNTS JSON行、QODER_TOKEN 中国区访问令牌；--status/--refresh-only/--only/--once/--force/--checkin-dir/--dry-run/--json/--no-notify；doctor 本地校验；QODER_USE_LEGACY_ACCOUNTS 可追加独立账号；写操作须启用账号');
    if (!accounts.length && !help) throw new Error();
    if(only>accounts.length || !Number.isSafeInteger(only)) throw new Error();
    log(`✅ 阶段1 配置加载完成，耗时${Date.now()-configStarted}毫秒`);
  } catch {
    configFailure=true;
    taskDetails['参数校验'].failed++;
    log(`❌ 阶段1 配置错误：请检查账号变量、私有文件及运行设置，耗时${Date.now()-configStarted}毫秒`);
  }
  log(`运行模式 ${dry?'断网预演':action==='doctor'?'本地诊断':'正式运行'}；来源 ${scheduleMode}；账号数量 ${accounts.length}`);
  log(`任务动作 ${action==='doctor'?'本地参数校验':action==='status'?'只读活动查询':action==='refresh'?'仅刷新令牌':'签到'}；范围 ${only ? '账号'+only : '全部账号'}`);
  if(!configFailure && !help) {
    const oldGap=Number.parseInt(process.env.AIDAKA_ACCOUNT_GAP_MS || '',10);
    const gap=Number.isFinite(oldGap) ? Math.min(60000,Math.max(0,oldGap)) : 1500;
    for(let i=0;i<accounts.length;i++) {
      await one(accounts[i],i);
      if(!dry && action!=='doctor' && i+1<accounts.length && migratedAccounts.get(accounts[i])?.stage==='aidaka') await sleep(gap);
    }
  }
  await finish();
}
async function finish() {
  reportStarted=true;
  const failed=results.filter(r=>r.status==='failure').length;
  const skipped=results.filter(r=>['skipped','unavailable'].includes(r.status)).length;
  const succeeded=results.filter(r=>['success','already-complete','dry-run'].includes(r.status)).length;
  // 活动未开放/关闭账号不是签到成功，不将它们当成成功退出。
  const unverified=results.filter(r=>r.status==='unavailable').length;
  const exitCode=configFailure || failed || unverified || !succeeded && !help ? 1 : 0;
  const summary={task:'Qoder每日签到',mode:dry?'dry-run':action==='doctor'?'doctor':'live',action,accounts:accounts.length,succeeded,failed,skipped,unverified,status:configFailure?'configuration-error':failed || unverified?(succeeded?'partial-failure':'failure'):exitCode?'no-verified-success':dry?'dry-run':'success',exitCode,results,task_details:taskDetails};
  const {text:footer}=await qinglongRandomText({dryRun:dry || action==='doctor' || help || configFailure});
  try {summary.notification=await notifications(summary,footer);} catch {summary.notification='unavailable-or-failed'; log('⚠️ 通知处理失败，保留业务退出码');}
  if (!dry && action!=='doctor' && process.env.QODER_LOG_FILE) {
    try {
      const rec={time:stamp(),script:'qoder_checkin',trigger:process.argv.some(x=>x==='poll' || x==='silent-poll')?'poll':'checkin',
        result:summary.status,summary:{claimed:results.filter(r=>r.status==='success').length,already:results.filter(r=>r.status==='already-complete').length,pending:unverified,failed},results};
      fs.appendFileSync(process.env.QODER_LOG_FILE,JSON.stringify(rec)+'\n',{mode:0o600});
    } catch {log('⚠️ 脱敏日志写入失败，保留业务退出码');}
  }
  summary.elapsedMs=Date.now()-started; summary.finishedAt=stamp();
  log('--------------------------------');
  const totals=Object.fromEntries(['total','success','alreadyComplete','skipped','failed']
    .map(field=>[field,results.reduce((sum,row)=>sum+row[field],0)]));
  log(`📋 账号总数 ${summary.accounts}，${dry?'预演通过':action==='doctor'?'检查通过':'成功'} ${succeeded}，失败 ${failed}，跳过 ${skipped}`);
  logAccountCounts('全任务统计汇总',totals);
  log(`完成时间 ${summary.finishedAt}；最终状态 ${summary.status}；通知 ${summary.notification}`);
  qinglongReadableLog('全部处理完成');
  if (!exitCode && !help) log(dry ? 'DRY_RUN_OK' : action==='doctor' ? 'DOCTOR_OK' : 'TASK_SUCCESS');
  if (process.argv.includes('--json')) {
    for (const r of results) qinglongReadableLog(JSON.stringify({account:r.account,verdict:r.status==='dry-run'?'done':r.status==='success'?(action==='checkin'?'claimed':'done'):r.status==='already-complete'?'done':r.status==='unavailable'?'pending':'error',detail:action==='status'?(r.status==='success'?'只读查询完成，未执行领取或续期':r.status==='dry-run'?'只读查询断网预演':'只读查询未成功'):r.status,date:new Date(Date.now()+8*3600000).toISOString().slice(0,10),endpoint:accountBase(accounts[r.account-1]),...(r.campaigns?{http:200,campaigns:r.campaigns}:{})}));
    if (configFailure) qinglongReadableLog(JSON.stringify({verdict:'error',detail:'配置错误',date:new Date(Date.now()+8*3600000).toISOString().slice(0,10),endpoint:null}));
  }
  qinglongReadableLog('TASK_SUMMARY='+JSON.stringify(summary));
  qinglongReadableLog(footer);
  process.exitCode=exitCode;
}
main().catch(async()=>{
  log('❌ 任务内部错误');
  process.exitCode=1;
  if (!reportStarted) {configFailure=true; taskDetails['参数校验'].failed++; await finish();}
});
