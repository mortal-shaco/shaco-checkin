# WorkBuddy 国内版日常维护

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/workbuddy_daily.py`
- 青龙命令：`python3 scripts/workbuddy_daily.py`
- 建议 Cron：`59 7,12 * * *`
- 发布哈希：`b02aa19a575979e3a9c2d544eb40fe4b0b24a15118f7292e0fb2b85e4f50e7f2`
- 许可证：`MIT`

## 脚本功能

- 国内默认任务保持每日签到、已达标成长奖励领取、猫猫旅行、Buddy信息和徽章查询；积分、用量、成长等级、能量、任务状态及两类连签保持可查询。
- 签到先探测开放与当日状态，领取后回读今日已签；旅行到达时提交服务端record_id并验证奖励积分，空闲派遣后回读；未知结构不能冒充成功。
- 国内兼容 --query、--refresh、--no-desktop、--only、--gap、--mp-gap、--tasks、--skip-tasks 和原任务代码；黑白名单控制主动任务，保留既有默认及副作用边界。
- 国内 --credit-report 为独立只读积分日报；--json 保留原脱敏数值数组，周期容量优先、累计容量回退及总用量补全算法保持不变；与刷新、查询及任务筛选互斥。国际版同样支持 --intl --credit-report --json。
- 可选抽奖、盲盒、连登兑换、昨日补签、礼包补偿保持独立任务开关，默认不消耗这些资源；补签按服务端日历选断点并可用 WORKBUDDY_MAKEUP_MAX_PER_RUN 限制张数；礼包与补偿先查状态再按回执积分确认。
- 显式授权的画布、灵感、专家团、应用、主题、资料库、专家、模板、GLM5.2对话、夜猫子及七环成长链保持原有真实对话、桌面事件、小程序事件与网页回退；每项以服务端终态核验，模拟上报不表示真实桌面业务。
- 链式任务第一至六环保留原小程序进度、接受、间隔抖动、回读及领奖；第七环优先PC任务列表、接受和桌面灵感事件，未下发时保留原小程序回退链。
- 新增显式选择的无畏契约拼豆专家及中国电商运营专家、抖音策略师、商家宣传页与海报设计师、直播电商教练；合法任务深链优先专家ID、精确市场查询、静态专家市场及已审核ID回退，保持真实对话与事件回退链。
- 新增显式授权的 daily_activity：事件上报后按热力图计分回读；可配置真实对话回退；不读写上游私有状态路径。
- 国内夜猫子 black_cat 保持北京时间23:00至次日08:00窗口，应单独以30 23 * * *运行并显式选中及授权；默认日常调度沿用发布计划 59 7,12 * * *。
- 国际 --intl 保持独立凭据、活动状态探测、当日领奖与回读；关闭活动仅按已知业务码41000或明确状态处理。
- 国际保活须显式授权；保留四模型及自定义模型回退链，采用参考中5.8.4请求头，每次生成会话与追踪标识，SSE需有效回答及完成标志才成功；保活与领奖分开核验。
- 国际 --intl --trial 保持独立的一次性专家加油包领取，HTTP及业务码核验，14051表示已领；与日报、刷新和保活开关互斥，不加入默认日常任务。
- 国内事件头与桌面指纹对齐官方5.9.3（UA、commit、releaseDate、qimei36）；续期只使用官方HTTPS接口，轮换前检查本人指定0600缓存可写并原子保存；不依赖其他仓库、桌面程序或安装引导。
- 逐行多账号、完全断网预演、有限超时、HTTPS证书验证、禁止重定向、响应大小上限、逐阶段脱敏日志、官方非敏感身份原样显示、账号与任务统计，以及唯一单行TASK_SUMMARY汇总。
- 所有终态及配置错误均生成脱敏通知摘要，遵循全局开关与选择清单，支持青龙notify.py或sendNotify.js；预演模拟发送，通知缺失或失败保留业务退出码。
- 新增独立只读 --status / -s 签到面板，查询官方活动状态；--status --json输出上游账号结果结构，原 --credit-report --json数值数组保持不变。
- 新增活动周期、每日及今日积分、累计积分、奖励节点及距离、周打卡标记和计数、本期打卡日历最近14条、网页入口提示；仅整理已有官方查询字段，不额外执行网页操作。
- 新增逐行WB_ACCESS_TOKEN与WB_ACCESS_TOKENS兼容输入、单账号WB_USER_ID、可选WB_PROXY及只读状态查询WB_RETRY；账号分隔统一为换行。
- 新增独立 --school 开学季入口，默认只读活动期与任务状态；不串联日常签到、国际任务或刷新，保持不同活动窗口与风险边界。
- 开学季显式选择 --school-tasks query,share,report,claim,lottery；已知分享、三次小程序对话事件、桌面对话事件和开学季专家事件保留上游字段，以官方任务终态回读确认；report 另需事件授权，不声称真实桌面操作。
- 开学季奖励仅对已完成任务领取并回读 claimed；抽奖先查余额、使用独立请求标识并核验奖品回执，每轮有次数上限且不重试写请求。学生认证、未知任务和协议由本人处理。
- 开学季专家从官方 BackToSchool 分类查询，缺失时失败闭合，不伪造专家标识；HTTP、业务码、活动期或字段不明确均非成功。
- 开学季显式选择 growth 且授权时处理已知 school_season 小程序成长任务，复用维护版小程序接受、间隔与上报流程，以 claimed 终态核验；未下发或未解锁则跳过，不适配未知任务。
- 合并 Cookie 认证的加油站每日签到；--buddy-cookie 为独立入口，--check 仅查询，保留主题、今日状态、连续天数与累计积分；领取后回读核验，已签跳过。
- 仅配置 BUDDY_COOKIE 且无参数、无原令牌变量时兼容直接运行；同时配置凭据时默认维持原日常任务，Cookie 入口拒绝混入国际、成长或续期参数。
- Cookie 逐行独立账号，内存会话支持服务端轮换、删除和过期；有限超时与响应大小限制、禁重定向、断网预演、脱敏日志及通知；无需浏览器或私有模块。
- 日常保持发布计划 59 7,12 * * *；Cookie 入口可独立以 54 10 * * * 运行；夜猫子及开学季调度保持既有约定。
- 合并每日积分独立入口 --daily-checkin，兼容 --token 与 WB_DAILY_CHECKIN_TOKEN；仅配置此变量时支持无参数执行，与其他凭据同时配置时显式选择。
- 保留用户、组织、租户请求头与可选本人本机登录文件；无需安装客户端，环境凭据即可独立执行。
- 国内签到及新入口按原顺序回退两个官方状态接口；状态未知时停止领取，写请求仅一次并回读今日已签。
- 独立入口保留本次积分、累计积分、余额、连签与活动名称的逐账号 JSON，正确保留数值零；38 9 * * * 可单独调度。
- 新增独立旅行只读详情和到达倒计时、官方目的地选择，以及显式授权的领奖后连续派遣；兼容 travel、--travel-status、--travel-auto、--location、--no-travel、--check-only、--no-notify。
- 按青龙每日调度查询状态后领取 WorkBuddy 每日签到积分；服务端已签到则跳过领取。
- 支持 status 参数只查询今日状态、连续天数、累计积分和签到日期；支持 --json 逐账号结构化结果
- 签到响应须有明确业务码并二次查询确认；状态查询超时和临时 HTTP 错误最多尝试四次
- 多账号隔离执行、旧令牌变量兼容、断网预演、时间轴日志、脱敏通知与单行机器汇总
- 状态查询按来源顺序回退两个官方状态接口和两个官方域名；认证失败停止回退，领取请求仅一次。
- 显式 --verify-wallet 查询真实账户余额，领取前后按资源包比较增长与失效，增长不足时短暂等待后只读复查并失败闭合；status 模式仅查询。
- 兼容 --status 只读入口；沿用维护发布调度每日10:38，可自行配置原每日09:30。
- 新增独立只读 credits / --expire 积分到期入口，按资源汇总提供的包代码查询付费和免费逐笔记录，分页有界、按账号去重并按到期排序；缺字段、业务失败或分页不完整均失败退出。
- 展示逐笔剩余、总量、获取方式、使用状态、到期和周期刷新时间；优先扣减结束时间，再取周期结束和失效时间，兼容秒、毫秒与北京时间字符串。
- 支持 --expiring-days 非负天数筛选和 --html 安全转义片段；以使用中记录为中心展示前后各十笔，--json 保留完整脱敏明细；入口仅查询且独立于签到、余额增长核验。
- 通过 --local-daily 将新积分明细入口合入现有规范脚本；同时配置凭据时默认仍运行原日常任务。
- 显式 --tasks accept 按每批最多20项接取未锁定的待接任务，逐条核对回执并回读 accepted、in_progress、completed 或 claimed；默认不接单，首只 Buddy 协议由本人处理。
- 在现有 --daily-checkin 入口支持明文长效令牌。先向官方插件网关兑换访问令牌，保持短效令牌直用、账号配套字段和既有入口优先级。
- 独立每日积分入口支持 --check-only 只读查看活动与签到状态和余额，并可用 --diagnose 验证凭据和签到状态；保留脱敏逐账号 JSON 和唯一任务汇总。
- 兼容签到活动余额的单复数、嵌套及旧字段，保留零值；并继续独立显示官方资源查询的账户余额。签到请求只发送一次，成功或已签业务回执须通过状态回读核验。
- 独立 --task-scopes 使用国内访问令牌，只读查询桌面、小程序和等级任务视图。分别统计官方返回条数，提示桌面常见每日任务可能轮换或迁移。等级里程碑独立统计。
- 国内日常签到只提交一次领取。若请求期间其他会话已签到，收到 HTTP 200 和已签到业务码 10001 后仍须回读今日已签，才能记为已完成。
- 显式选择国内抽奖时展示可安全显示的官方奖品、实物奖填写地址提示和抽奖前可用次数；可设置单轮抽奖上限。连登兑换展示官方回执提供的实发积分、能量、补签卡和抽奖次数，保留零值。
- 国内签到遇到 HTTP 400 和业务码10001 的明确回执时仍回读官方今日状态，确认已签到才记为已完成。
- 各业务入口使用同一套有序的逐任务统计和脱敏结果。青龙通知启用时优先使用 QLAPI.systemNotify，接口不可用时使用已有通知模块；断网预演中跳过的业务计为跳过。
- 新增 --wb-signin [auto|status|doctor] 签到入口。支持逐行 JSON、旧账号数组和单对象凭据，以及本人私有缓存。
- doctor 完全离线，检查配置并输出凭据剩余有效期。status 仅读取官方签到状态和积分。auto 在明确开放且未签到时提交一次领取，并回读确认今日状态。官方明确关闭或不具备资格时跳过领取。
- JSON 签到仅在访问凭据临期或官方读取返回认证失败且满足配置条件时续期，使用账号标识与认证范围匹配缓存，确认官方回执并原子保存。已拒绝的缓存访问凭据可在读取阶段尝试同一账号的原始访问凭据。
- JSON 签到输出脱敏的逐账号 JSON 和汇总。支持活动名称、今日积分、连签天数、累计积分、连签奖励日和核验后的领取积分。
- 现有 JSON 签到兼容新版 Maquer 与 CPA 的明文 auth/account 和扁平凭据导出。支持区域、组织、有效期和禁用状态，同批处理原格式与导出格式。
- --wb-signin credit 可用同一配置只读查询国内和国际积分日报，输出每个账号已核验的套餐数量、总量、剩余和用量。
- --wb-signin trial 独立领取国际版一次性试用包。--wb-signin refresh 独立续期，可用 --only N 为单个账号执行，不串联签到和领奖。
- 导出凭据按区域使用官方接口和刷新请求头，兼容状态字段的大小写差异。官方确认会话失效时提示重新登录。
- 现有 JSON 签到入口的 auto、status 和 doctor 可读取本人指定的明文 WorkBuddy 或 CodeBuddy 登录文件。可和逐行配置同批检查，各账号独立处理，重复账号按官方认证范围合并。doctor 完全离线。
- 国内日常和 JSON 签到兼容仅带积分的官方领取回执，支持零积分；国内日常也兼容官方 HTTP 200 的 JSON 空值已签回执。均只提交一次领取，并回读确认今日已签到。
- 显式开启国内盲盒任务时，为每个单次开启请求生成独立去重标识，按官方回执验证结果，可显示安全的 Buddy 名称。
- JSON 签到入口支持 --wb-signin --check 只读查询，状态日志、逐账号 JSON 和脱敏汇总展示官方提供的活动截止时间。
- JSON 签到仅在领取回读确认今日已签后报告回执积分，兼容回执的 today_credit 字段与零值；回读未提供连签天数或累计积分时展示已核验回执中的相应字段。
- 国内成长查询接受官方返回的积分数值和数字字符串，保留零值，汇总已验证的积分余额、付费状态及成长任务完成数量。Buddy 查询显示可安全展示的名称、稀有度和性格。
- 国内使用 --query --activity-summary 额外只读统计官方热力图覆盖日期和活跃天数，跳过签到、任务变更及令牌续期。
- 显式选择六项国内专家体验之一时，在该任务接单和对话前核对官方活动起止时间。获得事件授权后，可用 WORKBUDDY_EXPERT_MODEL 指定模型，留空保持既有模型和回退链。
- 现有 --wb-signin 签到和只读查询展示官方响应提供的活动主题、连签奖励积分、本周逐日签到进度和本期完整有效签到日期。逐账号 JSON 包含同一批脱敏展示字段，通知汇总含日历记录数。
- 明文登录文件仅含访问令牌时也可参与现有文件账号签到和自检。有用户标识时沿用配套请求头，缺失时按源脚本的兼容方式处理。
- JSON 签到入口支持逐行指定多份本人明文登录文件，和逐行环境账号及旧版单文件设置同批执行。保留文件账号的官方认证范围与既有只读来源规则，单份无效文件不会阻止其他账号。
- 独立只读任务视图分别统计桌面和小程序任务的完成、待处理、状态未识别及未解锁情况，提示需本人处理的已知任务和未适配数量，并将脱敏结果纳入任务汇总。
- 多份明文凭据在同一官方认证范围内使用完全相同的访问令牌时，即使其中一份缺少用户标识，也只执行一次有副作用的操作。
- 显式 --wb-signin auto --scheduled 在北京时间主签到时间前跳过本轮，在读取认证文件和缓存、处理账号前结束。可用 --start-time HH:MM 调整主签到时间，默认 09:00。--wb-signin --show-status 执行现有只读 status，关闭本轮通知。
- 现有 --wb-signin accounts 完全离线检查账号配置，展示匿名序号、官方主机、凭据来源和禁用状态。--account 可重复按登录文件名选择，--only N 继续按原序号选择。
- 显式 --wb-signin 动作可从 WB_AUTH_DIR 追加逐个明文 .info 文件。按官方令牌签发域、配套域或已知登记名推导受支持的官方主机，保留原凭据输入。目录账号仅查询实际活动状态，国际版在主路径不存在时使用维护版兼容活动接口。
- JSON 签到支持 claim、check、selftest 兼容动作和 --verbose 脱敏请求路径；逐账号状态、日志和摘要显示官方提供且经过校验的活动开始时间与活动期数。
- 旅行中或派遣后回读确认已出发时，依据官方预计到达时间展示北京时间，纳入脱敏汇总。兼容字符串或对象形式的目的地名称，服务端同时返回当前时间时继续显示到达倒计时。
- 使用 --probe 只读查询今日签到状态、活动结束时间、连续签到天数、加油站余额和资源套餐周期剩余额度，两种余额分别显示并保留零值。
- 使用 --streak-status 只读查看连登天数、下一兑换档位、距下一档天数、可兑换档位和补签卡余量。使用 --doctor 同时探测两种余额和连登进度。三种入口均不续期或领积分，可加 --json 输出脱敏逐账号结果。
- 只读探测可逐行追加 GAOREN_ACCESS_TOKEN 账号。仅当访问令牌和有效用户请求头相同时合并重复凭据，其他账号独立查询。
- 使用 --tasks checkin,travel --no-depart 正常签到及领取已到达的旅行奖励，空闲时跳过派遣。要单次抽奖，显式选择 lottery 并设置 WORKBUDDY_LOTTERY_MAX_PER_RUN 为 1。
- 国内成长任务达标领奖后回读服务端状态。领取回执提供实发积分或能量时，在脱敏日志和汇总中显示实际数值，保留零值。
- 使用 --wb-signin 签到或只读查询时，展示官方提供的下一连签奖励节点，并纳入逐账号 JSON 和任务汇总。
- 本人指定的明文登录文件暂不可读时最多尝试三次，仍按原有私有文件权限和明文凭据要求读取。
- 在现有积分到期查询入口使用 --local-daily --expiry-report 生成跨账号榜单。按北京时间最早到期日排序，同日优先显示该批剩余较多的账号。展示有效剩余、最早到期批次、建议提前一天使用的日期及七天内优先使用的账号。
- 积分到期播报保留有效的零余额，提示无到期日或查询失败的账号，并将榜单与临期建议纳入结构化汇总和一次青龙通知。--json 仍可逐账号输出脱敏积分到期明细。
- 可在青龙为 --local-daily --expiry-report 设置独立调度，使用既有逐行账号配置与官方积分接口。--expiring-days 仅筛选逐笔明细，播报使用完整查询结果。
- 旧 `workbuddy.py` 与 `--wb-signin auto` 使用同一国内活动状态和领取接口。将 01:45（45 1 * * *）的命令改为 `python3 scripts/workbuddy_daily.py --wb-signin auto` 并停用旧入口；同一账号只保留一处签到。原日常 07:59、12:59 定时沿用。
- 兼容旧签到的令牌、组织和请求头字段；同一用户和租户作用域按领取动作去重。仅旧 JSON 明确提供刷新凭据时，收到确切访问过期状态可在本轮内存更新一次；验证或限流立即停止该账号。
- 各模式最终打印共享随机文案，通知启用时复用同一句作为末行。
- 原每日积分签到按 11:30（30 11 * * *）运行时，可保留原定时，将命令改为 `python3 scripts/workbuddy_daily.py --wb-signin auto`。混合旧账号名单用 DAILY_CHECKIN_PRODUCT=workbuddy 运行，停用旧 daily_checkin.js 命令。
- 显式配置 CHECKIN_BASE_DIR 时保留每日积分签到的脱敏 lastRun 状态。断网预演不读写旧状态。
- 按原青龙时区保留旧 AI 积分六个时段 `25 8,11,14,17,20,23 * * *`。签到用 `python3 scripts/workbuddy_daily.py --wb-signin auto --legacy-ai-credit`；原只读任务用 `python3 scripts/workbuddy_daily.py --wb-signin status --legacy-ai-credit`。该模式仅处理 AICREDIT_ACCOUNTS 的 WorkBuddy 账号，旧预演开关仍有效。同一账号同一动作只保留一处。
- 旧 AI 积分 WorkBuddy 账号显示官方资源套餐、奖励与购买积分构成；不同官方区域入口分别去重。
- 手工积分到期台账沿用旧文件格式。`--credits list` 查询，`--credits add --type ... --amount ... --expire YYYY-MM-DD` 明确添加，`--credits remove --id ...` 明确删除。支持 `--json`，断网预演只核对参数。
- 使用 `--wb-signin status --remind` 或 `--wb-signin auto --remind` 检查官方活动三天内到期及手工台账七天内到期。旧 WorkBuddy 组合兼容 `--json` 下的脱敏 `WBIPC_RESULT`。
- 旧 WorkBuddy 与 Trae 任务原 11:22（22 11 * * *）可继续运行 `python3 scripts/workbuddy_daily.py --wb-signin auto`；只读选 `--wb-signin status`。同一账号仅保留一个对应写入调度。
- 继续读取已授权的旧 CHECKIN_REFRESH_DIR 私有会话，按同账号续期并在本地回写轮换结果。
- 旧组合签到查询保留 HTTP 404 的官方兼容路径、认证租户、积分查询以及账号凭据到期提示。
- 保留旧 AI IDE WorkBuddy 凭据、国内及国际旧官方域名。WorkBuddy 不通过旧 AI 组合续期。
- 原 AI IDE 11:00 调度迁移使用 `python3 scripts/workbuddy_daily.py --wb-signin auto`，原账号行可沿用。相同账号仅保留一处领取。
- 旧 Buddy 加油站迁移到 `python3 scripts/workbuddy_daily.py --buddy-credits run`，可保留原 08:21、12:21、16:21、20:21 调度（21 8,12,16,20 * * *）。同一账号只留一处签到及成长领奖；独立旅行可使用 `--only travel`。
- Buddy 加油站保留签到、旅行、搭档资料和达标领奖。派遣、等待、接受成长任务都由原独立开关显式开启，保留可核对地点、旧领取回执以及只读 doctor。
- 支持原 JSON、Markdown 及本人指定目录内的最近结果与积分账本。`--buddy-credits notify` 使用旧脱敏摘要并按现有通知设置发送一次。
- 国内、国际和旧兼容路径遇官方验证或限流时停止当前账号。禁止限流后继续执行候补模型或重试写请求。
- 原 AI 打卡机 WorkBuddy 可保留每日 10:31，迁移命令 `python3 scripts/workbuddy_daily.py --aidaka-workbuddy`。原混合名单、超时、账号间隔及已启用的通知渠道可沿用；同一账号只保留同一签到安排。
- 旧名单模式仅执行原签到能力，验证、拒绝、服务繁忙或限流时安全停止。
- 保留独立 AI 积分旧排期时，规范青龙任务可用 `AICREDIT_ACCOUNTS= python3 scripts/workbuddy_daily.py`，仅本任务屏蔽旧账号名单。旧任务使用 --legacy-ai-credit，保留其原排期。
- 到期播报按北京时间汇总每个账号自最早到期日起连续三个自然日将到期的有效积分，并提示两天内有积分到期的账号。
- 七天内有积分到期时列出最早到期日相同的全部账号，按三天内到期积分从多到少提示优先使用，并保留原榜单排序及首选账号字段。
- 到期播报可同批查询规范逐行名单和配齐用户标识的旧单账号配置，仅合并身份与访问令牌均相同的记录。
- 独立每日积分入口兼容逐行国内版桌面登录格式与原有令牌格式。桌面登录凭据已过期或剩余不超过一天时，在发请求前停止该账号并提示重新登录。已有本机文件提供有效期时同样检查，无需安装客户端即可通过环境变量执行。
- 独立每日积分入口在官方状态确认活动开放且今日未签到时才提交一次领取，并回读核验。官方明确关闭时即使未返回今日签到字段也跳过领取，未知状态或官方拒绝、限流时停止当前账号。

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `WORKBUDDY_REFRESH_TOKEN`

- 必填：是（也可设置 `WB_ACCESS_TOKEN` 或 `WB_ACCESS_TOKENS`）
- 敏感：是
- 获取或设置：从本人已登录的官方网页开发者工具网络面板取得请求 Authorization 的 Bearer 值，或本人官方授权登录响应取得明文 accessToken、refreshToken；不复制加密信封，不依赖程序解密，不在日志中公开。
- 填写格式：国内版规范变量。每个非空行一个账号：AT:RT、手机号:AT:RT、手机号:RT 或单个 JWT；仅在首字段与配套字段处各切分一次，后续令牌文本完整保留。--task-scopes 必须有 AT，可使用同一格式或旧访问令牌变量。国际版 --intl、Cookie 加油站与独立每日积分入口使用各自的凭据。
- 迁移别名
  - `WB_ACCESS_TOKEN`：从本人已登录的官方网页开发者工具网络面板取得请求 Authorization 的 Bearer 值，或本人官方授权登录响应取得明文 accessToken、refreshToken；不复制加密信封，不依赖程序解密，不在日志中公开。 旧变量仅在规范变量为空时兼容。 格式：可选旧别名，每行 AT 或 uid:AT，兼容 Bearer 前缀。也可用于显式 --daily-checkin；该入口的配套过期时间可写入 WB_DAILY_CHECKIN_TOKEN 的单行 JSON。
  - `WB_ACCESS_TOKENS`：从本人已登录的官方网页开发者工具网络面板取得请求 Authorization 的 Bearer 值，或本人官方授权登录响应取得明文 accessToken、refreshToken；不复制加密信封，不依赖程序解密，不在日志中公开。 旧变量仅在规范变量为空时兼容。 格式：可选旧别名；每行 AT 或 uid:AT。

### `WORKBUDDY_INTL_TOKENS`

- 必填：是（也可设置 `WORKBUDDY_TOKEN`）
- 敏感：是
- 获取或设置：从本人 www.workbuddy.ai 官方授权登录响应获取明文 AT、可选 RT 和公开 UID；与国内版不通用。
- 填写格式：国际版 --intl 时必填；每个非空行 AT 或 备注|AT|uid|RT；国内版无需设置。 也可用 WORKBUDDY_TOKEN 配置单账号。
- 迁移别名
  - `WORKBUDDY_TOKEN`：从本人国际版官方授权登录响应取得明文 AT。 格式：国际版规范变量未设置时兼容的单账号 AT。也可用于显式 --daily-checkin；仅填写适用于所选入口的本人令牌。

### `BUDDY_COOKIE`

- 必填：是
- 敏感：是
- 获取或设置：浏览器登录 https://www.workbuddy.cn，在开发者工具的网络面板找到 /billing/meter/checkin-status 的 POST 请求，复制请求头 Cookie 的完整值。失效后重新登录获取。仅用于本人账号。
- 填写格式：每个非空行一个账号，填写完整 Cookie 值（名称=值；多项使用英文分号），不包含 Cookie: 前缀，不以 &、@ 或分号分隔账号。等号后的凭据文本保持完整。仅加油站入口必填，同时配置令牌时使用 --buddy-cookie 显式运行。

### `WB_DAILY_CHECKIN_TOKEN`

- 必填：是（也可设置 `WB_REFRESH_TOKEN` 或 `WB_ACCESS_TOKEN` 或 `WORKBUDDY_ACCESS_TOKEN` 或 `WORKBUDDY_TOKEN`）
- 敏感：是
- 获取或设置：在本人已登录的 WorkBuddy 客户端登录信息中读取 auth.accessToken 或 auth.access_token；也可从本人向 https://www.codebuddy.cn 发起的已认证请求中获取 Authorization 的 Bearer 令牌部分。不要分享或公开这些值。macOS 文件位于 ~/Library/Application Support/CodeBuddyExtension/Data/Public/auth/workbuddy-desktop.info；Windows 位于 LOCALAPPDATA 或 APPDATA 下相同相对路径；Linux 位于 XDG_DATA_HOME 或 ~/.local/share 下相同相对路径。可在无客户端的青龙环境直接填写令牌，无需复制客户端或安装额外程序。长效令牌从本人 WorkBuddy 官方授权登录响应获取明文 refreshToken；加密信封不能直接使用。 本人国内版桌面登录信息也可提取 auth.accessToken、auth.expiresAt 和 account.uid 后压成单行 JSON。只保留任务所需字段，勿把登录文件或令牌上传至公开位置。
- 填写格式：独立 --daily-checkin 入口的规范变量。每个非空行填写原始访问令牌、uid+token（仅在第一个加号分割），或单行 JSON。JSON 可用 token 或 refreshToken，均填写明文，二者同时设置时优先兑换长效令牌。可在同一行填写 uid、org、domain（租户请求头字段）和 expiresAt（短效令牌的秒或毫秒时间戳）。支持 --token 优先传入，也可在环境变量均未配置时使用本人本机明文登录文件。 桌面格式为单行 auth/account JSON：auth 包含明文 accessToken 与整数毫秒时间戳 expiresAt，account 可提供 uid 和企业标识。桌面格式仅使用访问令牌。
- 迁移别名
  - `WB_REFRESH_TOKEN`：从本人 WorkBuddy 官方授权登录响应取得明文 refreshToken；勿复制加密信封或公开令牌。 格式：旧版独立签到兼容变量，每个非空行一个长效令牌；优先使用 WB_DAILY_CHECKIN_TOKEN。仅配置此凭据时可直接执行独立每日积分入口。

### `WORKBUDDY_ACCOUNTS`

- 必填：是（也可设置 `WORKBUDDY_ACCESS_TOKEN`）
- 敏感：是
- 获取或设置：在本人已登录的 WorkBuddy 会话开发者工具 Network 中查看 checkin-activity-status 请求，复制 X-User-Id 及 Authorization 的 Bearer 后的访问令牌。无法打开开发者工具时向官方客户端支持查询本人访问令牌的获取方式；不扫描进程，不上传请求。 若迁移上游 JSON 配置，从本人官方请求及授权响应取得同一账号字段，详见 WORKBUDDY_SIGNIN_ACCOUNTS。
- 填写格式：每个非空行一个 uid|accessToken，仅按首个 | 分隔；令牌过期后重新获取。 JSON 是 --wb-signin 的旧版兼容格式；与 --local-daily 的竖线格式分别识别。 使用 --local-daily --expiry-report 时，同一行格式适用于只读积分到期播报。 积分到期播报可同时处理名单和旧单账号变量中的不同账号。
- 迁移别名
  - `WORKBUDDY_ACCESS_TOKEN`：从本人官方请求的 Authorization 中获取 Bearer 后的值。使用 --local-daily 时与同一账号的 WORKBUDDY_UID 配套。 格式：单个访问令牌，不含 Bearer 前缀。在 --local-daily 中须配套 WORKBUDDY_UID；也可用于显式 --daily-checkin。仅配置该变量时保持原自动入口。 积分到期播报同时纳入配齐这两个旧变量的账号，仅合并用户标识及访问令牌均相同的配置。

### `WORKBUDDY_SIGNIN_ACCOUNTS`

- 必填：是（也可设置 `WORKBUDDY_AUTH` 或 `WORKBUDDY_STATE` 或 `WORKBUDDY_STATE_OUT` 或 `WORKBUDDY_AUTH_FILE` 或 `WORKBUDDY_SIGNIN_AUTH_FILES` 或 `WB_AUTH_DIR` 或 `WORKBUDDY_ACCOUNTS` 或 `DAILY_CHECKIN_ACCOUNTS` 或 `AICREDIT_ACCOUNTS` 或 `CHECKIN_ACCOUNTS` 或 `AI_IDE_ACCOUNTS` 或 `AI_CHECKIN_ACCOUNTS` 或 `BUDDY_CREDITS_ACCOUNTS` 或 `BUDDY_CREDITS_AUTH_FILE`）
- 敏感：是
- 获取或设置：从本人已登录的 WorkBuddy 官方网络请求读取 X-User-Id 和 Authorization 中 Bearer 后的明文访问令牌。从本人官方授权响应取得可选明文刷新令牌、访问和刷新有效期及组织字段。凭据只填到青龙环境变量或本人私有缓存。 迁移本人 Maquer 或 CPA 的已有明文导出时，可使用导出的 auth 和 account 字段。若导出缺少 UID 且无法从令牌读取，请从同一账号的官方请求取得。 迁移原 macOS 签到脚本时，从本人已登录的官方签到请求重新取得明文访问令牌和同一会话的用户标识。加密信封不能直接使用。
- 填写格式：仅 --wb-signin 入口需要此项或兼容凭据。每个非空行一个 JSON 对象，填写同一账号的 uid、accessToken。可选 refreshToken、accessExpiresAt、refreshExpiresAt、domain、enterpriseId、endpoint。时间为秒或毫秒时间戳。接口默认为 https://copilot.tencent.com，也支持 https://www.codebuddy.cn 或 https://www.workbuddy.cn。保留单对象以及旧版带 name、state 的数组兼容。 新版可直接填官方明文导出的嵌套对象，auth 内含 accessToken、可选 refreshToken、expiresAt、domain，account 内含 uid、可选 enterpriseId；也可使用同字段的扁平对象，用 expiresAt 标识导出，未知填 0。disabled 可选，须为布尔值。嵌套与扁平均逐行填写，可同批保留原 JSON 账号。导出凭据以官方域名判定区域，国际版填写 workbuddy.ai 或其官方子域。--wb-signin credit、trial、refresh 各自独立运行，支持 --only N 选择原序号。 使用 WorkBuddy 官方网页签到接口时，可将 endpoint 设为 https://www.workbuddy.cn。使用 --wb-signin --check 仅查询签到状态。 旧变量 WORKBUDDY_ACCOUNTS 使用 JSON 形态时也可兼容此入口。 旧 JSON `WORKBUDDY_ACCOUNTS` 与 `WORKBUDDY_AUTH` 可与规范变量一并配置，规范账号优先。 兼容 access_token、refresh_token、enterprise_id 和 user_agent。缺少用户标识时优先从本人令牌读取， 无用户字段的旧访问令牌使用其自身的身份范围。老 JSON 默认访问 https://www.codebuddy.cn。 Buddy 加油站模式沿用 `BUDDY_CREDITS_ACCOUNTS` 或显式私有登录文件；同一国内用户和企业范围保留一种会话，并沿用旧旅行回执所需的请求体。
- 迁移别名
  - `WORKBUDDY_AUTH`：从本人已登录的 WorkBuddy 官方网络请求读取 X-User-Id 和 Authorization 中 Bearer 后的明文访问令牌。从本人官方授权响应取得可选明文刷新令牌、访问和刷新有效期及组织字段。凭据只填到青龙环境变量或本人私有缓存。 格式：接受单个 JSON 对象、旧账号数组或每行一个账号对象；规范变量中的同账号优先。
  - `DAILY_CHECKIN_ACCOUNTS`：保留旧每日积分签到文件所用的账号出入参和本人的登录凭据。 格式：每行使用 `workbuddy|` 或 `trae|` 加单行 JSON；混合名单通过 DAILY_CHECKIN_PRODUCT 显式选择。
  - `AICREDIT_ACCOUNTS`：旧 AI 积分账号可保留本人原授权配置。--legacy-ai-credit 仅读取本变量中的 WorkBuddy 行，省略 platform 时沿用 WorkBuddy 默认值。 格式：每个非空行一个 JSON 对象。platform 选择 workbuddy 或 trae；enabled=false 时停领。
  - `CHECKIN_ACCOUNTS`：保留旧组合入口的 WorkBuddy 登录凭据。 格式：每行 `workbuddy|` 加原 JSON 凭据。
  - `AI_IDE_ACCOUNTS`：保留旧组合入口的 WorkBuddy 登录凭据。 格式：每行 JSON，service 为 workbuddy，尊重原服务筛选。
  - `AI_CHECKIN_ACCOUNTS`：保留旧组合入口的 WorkBuddy 登录凭据。 格式：每行 JSON，service 为 workbuddy，保留原官方 .cn / .com 区域。
  - `BUDDY_CREDITS_ACCOUNTS`：在自己的 WorkBuddy 桌面客户端登录后，从对应会话文件中读取账号的 account.uid 和 auth.accessToken。Windows 上游已验证的路径为 %LOCALAPPDATA%/CodeBuddyExtension/Data/Public/auth/workbuddy-desktop.info。其他系统在登录客户端的应用数据目录查找同名会话文件。含企业账号标识或过期时间时一并填入对应字段。令牌失效后重新登录并更新此项。 格式：每个非空行填写一个账号，使用 uid|accessToken，或填写单行 JSON 对象，内含 account.uid、auth.accessToken 以及可选的 account.enterpriseId、auth.expiresAt。expiresAt 是毫秒级 Unix 时间戳。竖线形式只在第一处切分，后续竖线保留在令牌中。
  - `BUDDY_CREDITS_AUTH_FILE`：单账号兼容入口。从自己的 WorkBuddy 客户端另行保存会话文件，将文件放在脚本可读的私密目录，并填入该文件的完整路径。 格式：一个 JSON 格式的 .info 文件路径，文件包含 account.uid 和 auth.accessToken。可带 account.enterpriseId 和 auth.expiresAt。通过 BUDDY_CREDITS_ACCOUNTS 配置多账号。

### `AIDAKA_ACCOUNTS`

- 必填：是（也可设置 `WPS_AIRSCRIPT_ACCOUNTS` 或 `AIDAKA_CHECKIN_ACCOUNTS` 或 `AIDAKA_ACCOUNTS_FILE`）
- 敏感：是
- 获取或设置：保留本人旧混合名单中的 WorkBuddy 中国区本人 Bearer token 和可选 uid。
- 填写格式：每行一个 JSON 对象或 platform|JSON，旧名单内其他 App 行仍可保留。 此项及其替代项仅用于 --aidaka-workbuddy。
- 迁移别名
  - `WPS_AIRSCRIPT_ACCOUNTS`：旧 AI 打卡机备用账号变量。 格式：与 AIDAKA_ACCOUNTS 格式相同。
  - `AIDAKA_CHECKIN_ACCOUNTS`：旧 AI 打卡机备用账号变量。 格式：与 AIDAKA_ACCOUNTS 格式相同。

### 可选参数

### `WB_USER_ID`

- 必填：否
- 敏感：否
- 获取或设置：从本人官方账号响应取得公开 UID；配合旧别名使用。
- 填写格式：仅限单账号；多账号必须逐行 uid:AT。

### `WORKBUDDY_TOKEN_STORE`

- 必填：否
- 敏感：是
- 获取或设置：本人创建私有可写目录并指定缓存文件，不上传仓库；续期前会检查权限与可写性。
- 填写格式：可选绝对路径；已有文件须普通文件、非符号链接且权限0600。只有 RT、--refresh 或按需轮换时必须设置。

### `WORKBUDDY_INTL_TOKEN_STORE`

- 必填：否
- 敏感：是
- 获取或设置：本人创建私有可写目录并指定国际版令牌缓存文件，不上传仓库。
- 填写格式：可选绝对路径；仅 --intl --refresh 使用，已有文件须普通文件且权限0600。

### `WORKBUDDY_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：在青龙环境变量中自行设置。
- 填写格式：1、true、yes 或 on 开启完全断网预演，包括 --task-scopes 的诊断计划；默认关闭。 同时适用于 JSON 签到入口。
- 迁移别名
  - `DAILY_CHECKIN_DRY_RUN`：未配置规范断网开关时保留旧每日积分签到开关。 格式：1 开启。
  - `AICREDIT_DRY_RUN`：--legacy-ai-credit 遵守旧 AI 积分预演开关，即便规范预演关闭。普通模式在规范预演开关未设置时沿用本开关。 格式：1 启用。
  - `BUDDY_CREDITS_DRY_RUN`：在青龙环境变量中设置。开始使用时，可先配合占位账号校验账号格式和模块计划。 格式：1 开启完全断网预演，0 执行真实任务，默认 0。命令行也可使用 --dry-run。

### `WORKBUDDY_INTL_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：在青龙环境变量中自行设置。
- 填写格式：国际版兼容预演开关；1、true、yes 或 on 开启，默认0。

### `WORKBUDDY_TASKS`

- 必填：否
- 敏感：否
- 获取或设置：按需自行选择 --tasks 同名任务；默认只选签到、旅行、已完成任务领奖、Buddy信息和徽章。
- 填写格式：逗号或空白分隔任务名：checkin、travel、claim、buddy_info、badges、lottery、blindbox、redeem、gift、makeup、daily_activity，以及现有成长任务名或任务代码。新增 accept 显式批量接单，可与 checkin、claim、travel 同轮组合；不加入默认任务。

### `WORKBUDDY_ONLY_TASKS`

- 必填：否
- 敏感：否
- 获取或设置：按需自行设置；WORKBUDDY_TASKS 未设置时兼容。
- 填写格式：与 WORKBUDDY_TASKS 相同的可选旧别名。

### `WORKBUDDY_SKIP_TASKS`

- 必填：否
- 敏感：否
- 获取或设置：按需自行设置，或用 --skip-tasks。
- 填写格式：逗号或空白分隔需排除的日常任务名；不用于 --school。

### `WORKBUDDY_ALLOW_REPORT`

- 必填：否
- 敏感：否
- 获取或设置：理解会发送模拟遥测、创建对话或改变主题等行为后自行设置。
- 填写格式：仅精确值1授权已显式选中的成长任务和开学季 report、growth；默认不授权。

### `WORKBUDDY_ACTIVITY_CHAT_FALLBACK`

- 必填：否
- 敏感：否
- 获取或设置：按需自行设置。
- 填写格式：daily_activity 热力图未计分时的真实对话回退；默认开启，0、false、no 或 off 关闭。

### `WORKBUDDY_MP_GAP`

- 必填：否
- 敏感：否
- 获取或设置：按需自行设置或用 --mp-gap。
- 填写格式：小程序对话间隔秒数，默认45，有限非负数。

### `WORKBUDDY_MAKEUP_MAX_PER_RUN`

- 必填：否
- 敏感：否
- 获取或设置：按需自行设置。
- 填写格式：每轮最多补签张数，默认1，范围1至10。

### `WORKBUDDY_INTL_KEEPALIVE`

- 必填：否
- 敏感：否
- 获取或设置：理解模型调用可能消耗积分后自行设置；也可用 --keepalive，--no-keepalive 优先关闭。
- 填写格式：1、true、yes 或 on 开启；默认0。

### `WORKBUDDY_INTL_MODELS`

- 必填：否
- 敏感：否
- 获取或设置：按需从官方当前支持模型中自行选择；未设置时保留维护版四模型回退链。
- 填写格式：可选逗号分隔模型名，依次回退。

### `WB_PROXY`

- 必填：否
- 敏感：是
- 获取或设置：按需配置本人的可用代理；不会继承其他代理环境变量。
- 填写格式：可选 HTTP 或 HTTPS 代理地址；可能包含敏感认证信息，禁止公开。

### `WB_RETRY`

- 必填：否
- 敏感：否
- 获取或设置：按需自行设置，仅独立 --status 使用。
- 填写格式：只读状态重试次数，默认2，整数0至5；不重试领取写请求。

### `WORKBUDDY_BUDGET_SECONDS`

- 必填：否
- 敏感：否
- 获取或设置：按需自行设置；此变量仅用于独立 --school 入口。
- 填写格式：每账号开学季请求预算秒数，默认900，有限数值1至3600；不改变原日常执行器。

### `WORKBUDDY_SCHOOL_MAX_DRAWS`

- 必填：否
- 敏感：否
- 获取或设置：显式选择 --school --school-tasks lottery 时按需设置。
- 填写格式：每轮每账号开学季抽奖上限，默认1，整数1至20；默认日常不抽奖。

### `QINGLONG_NOTIFY`

- 必填：否
- 敏感：否
- 获取或设置：青龙通知总开关，仅对上架脚本有效。显式设置后覆盖脚本选择列表。
- 填写格式：留空或 auto 按默认和选择列表；1、true、yes、on 开启全部上架脚本；0、false、no、off 关闭全部。

### `QINGLONG_NOTIFY_SCRIPTS`

- 必填：否
- 敏感：否
- 获取或设置：可选脚本选择列表；设置后仅允许匹配的上架脚本推送。
- 填写格式：用逗号、空格、分号或换行分隔 catalog ID、scripts/相对路径、文件名或文件名通配符；* 匹配全部上架脚本，空值关闭全部。

### `QINGLONG_NOTIFY_DIR`

- 必填：否
- 敏感：否
- 获取或设置：本人已有青龙通知模块所在目录；也会自动发现标准目录或 import notify.send。
- 填写格式：可选通知模块目录，仅在青龙 QLAPI.systemNotify 不可用时查找 notify.py 或 sendNotify.js。通知故障不改变业务退出码。

### `BUDDY_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：自行设置为 1 可进行完全断网预演，默认 0。预演仅检查配置并模拟阶段与通知。
- 填写格式：1/0、true/false、yes/no 或 on/off；仅作用于 Cookie 加油站入口，该入口也支持 WORKBUDDY_DRY_RUN。

### `WB_DAILY_CHECKIN_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：设置为 1 开启完全断网预演；正式运行取消设置。
- 填写格式：1、true、yes、on 表示启用，默认关闭；预演仍需占位账号参数。

### `WORKBUDDY_UID`

- 必填：否
- 敏感：是
- 获取或设置：兼容单账号配套字段，从同一账号官方请求的 X-User-Id 获取。
- 填写格式：单个账号标识，须与令牌属于同一账号。

### `WORKBUDDY_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：按需设置请求超时秒数。
- 填写格式：1 至 120 的数值，默认 15。 JSON 签到模式默认 30 秒，范围 1 至 120 秒。

### `WORKBUDDY_MAX_ATTEMPTS`

- 必填：否
- 敏感：否
- 获取或设置：按需设置状态查询最大尝试次数；领取请求不自动重试。
- 填写格式：1 至 4 的整数，默认 4；等待间隔为 5、15、45 秒。

### `WB_EXPIRES_AT`

- 必填：否
- 敏感：否
- 获取或设置：从本人同一份官方授权登录响应取得短效令牌的 expiresAt 字段。
- 填写格式：独立签到旧版单账号短效令牌的秒或毫秒时间戳；多账号请将 expiresAt 分别写在规范凭据变量的单行 JSON 中。

### `WB_DOMAIN`

- 必填：否
- 敏感：否
- 获取或设置：查看本人 WorkBuddy 官方会话中签到请求使用的主机名。旧版兼容配置，无需设置即可使用默认官方接口。
- 填写格式：仅用于兼容签到和自检，按 WB_DOMAIN、WORKBUDDY_DOMAIN、WORKBUDDY_AUTH_DOMAIN 顺序读取。填 www.codebuddy.cn、www.workbuddy.cn 或 copilot.tencent.com，可带协议前缀；实际请求始终使用 HTTPS。

### `WORKBUDDY_DOMAIN`

- 必填：否
- 敏感：否
- 获取或设置：查看本人 WorkBuddy 官方会话中签到请求使用的主机名。旧版兼容配置，无需设置即可使用默认官方接口。
- 填写格式：仅用于兼容签到和自检，按 WB_DOMAIN、WORKBUDDY_DOMAIN、WORKBUDDY_AUTH_DOMAIN 顺序读取。填 www.codebuddy.cn、www.workbuddy.cn 或 copilot.tencent.com，可带协议前缀；实际请求始终使用 HTTPS。

### `WORKBUDDY_AUTH_DOMAIN`

- 必填：否
- 敏感：否
- 获取或设置：查看本人 WorkBuddy 官方会话中签到请求使用的主机名。旧版兼容配置，无需设置即可使用默认官方接口。
- 填写格式：仅用于兼容签到和自检，按 WB_DOMAIN、WORKBUDDY_DOMAIN、WORKBUDDY_AUTH_DOMAIN 顺序读取。填 www.codebuddy.cn、www.workbuddy.cn 或 copilot.tencent.com，可带协议前缀；实际请求始终使用 HTTPS。

### `WORKBUDDY_LOTTERY_MAX_PER_RUN`

- 必填：否
- 敏感：否
- 获取或设置：显式选择国内成长任务 lottery 后，在青龙环境变量中按需设置。
- 填写格式：单轮、单账号的抽奖次数上限，整数1至100；设置为1可沿用来源单轮抽一次的方式。留空保持维护版原有抽奖行为。

### `WORKBUDDY_STATE`

- 必填：否
- 敏感：是
- 获取或设置：指定本人私有目录内的 JSON 凭据缓存路径。可以沿用上游状态文件，先确认文件由本人拥有、权限为 0600。
- 填写格式：可选。仅用于 JSON 签到。已有缓存可独立提供账号。若同时有环境账号，按账号标识、官方域名、企业和租户匹配后选用缓存凭据。未配置输出路径时也是续期保存位置。 也用于显式 --wb-signin refresh。原导出仅作为逐行配置输入，续期写入此处或指定的输出缓存。

### `WORKBUDDY_STATE_OUT`

- 必填：否
- 敏感：是
- 获取或设置：指定本人私有目录中的 JSON 续期输出路径。目录必须已存在且只能由本人写入。
- 填写格式：可选。已有缓存可独立提供账号，也是优先使用的续期输出位置。已有文件必须为本人拥有的 0600 普通文件。仅确需续期时保存令牌并使用同目录的私有锁，适用于青龙的类 Unix 环境。 也可用于 --wb-signin refresh 的显式续期。

### `WORKBUDDY_SIGNIN_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：在青龙环境变量中自行设置，也可用 --wb-signin --dry-run。
- 填写格式：1、true、yes 或 on 开启完全断网预演，默认关闭。预演读取明确指定的凭据并验证格式，跳过续期、签到和真实通知。 也适用于 credit、trial 和 refresh；预演 refresh 时仍需有效格式的刷新凭据及私有缓存路径。

### `WORKBUDDY_AUTH_FILE`

- 必填：否
- 敏感：是
- 获取或设置：从本人已登录的 WorkBuddy 或 CodeBuddy 客户端导出明文登录信息。在系统应用数据目录的 CodeBuddyExtension/Data/Public/auth 子目录查找 workbuddy-desktop.info 或 Tencent-Cloud.coding-copilot.info，或使用本人官方授权会话提供的同格式明文信息。由本人在青龙可访问的私有目录保存一份权限为 0600 的副本并填写路径。遇到加密信封请改用本人官方会话提供的明文变量。
- 填写格式：本人拥有的 0600 普通 JSON 文件路径。必填 auth.accessToken，可选 account.uid、auth.endpoint、auth.domain、auth.expiresAt 及 account.enterpriseId。未填 account.uid 时优先读取令牌中的用户标识，仍缺失时省略用户请求头。仅用于 --wb-signin auto、status 或 doctor，可和逐行配置在同一轮运行中使用。脚本只读打开文件，文件账号不会续期或写入私有缓存。 多文件使用 WORKBUDDY_SIGNIN_AUTH_FILES。 也可用于 --wb-signin accounts 离线清单和 --account 文件名筛选。

### `WORKBUDDY_EXPERT_MODEL`

- 必填：否
- 敏感：否
- 获取或设置：如需自定义模型，从本人账号可用的 WorkBuddy 官方模型列表选择名称。只影响已显式选中并授权的六项专家体验任务，模型调用可能消耗积分。
- 填写格式：单个模型名称，以英文字母或数字开头，可含英文字母、数字、点号、下划线、冒号、斜杠或连字符，最多九十六个字符。留空沿用原模型配置。

### `WORKBUDDY_SIGNIN_AUTH_FILES`

- 必填：否
- 敏感：是
- 获取或设置：从本人 WorkBuddy 官方已授权会话取得明文登录信息，在本人私有目录保存权限为 0600 的副本。已有明文 auths 账号文件可逐个指定。遇到加密信封时从官方会话重新取得明文凭据。
- 填写格式：每个非空行写一个文件路径。文件内容为含 auth 和可选 account 的 JSON，auth.accessToken 必填。文件与逐行 JSON 凭据、旧版单文件路径可同时配置。仅用于 --wb-signin auto、status、doctor，按明确的认证范围合并重复账号。仅配置这一变量时可直接运行，也可用 --wb-signin status 只读查询。 也可用于 --wb-signin accounts 离线清单和 --account 文件名筛选。

### `WB_AUTH_DIR`

- 必填：否
- 敏感：是
- 获取或设置：从本人已登录的 WorkBuddy 官方请求或授权响应取得明文访问令牌及同一账号的用户和租户字段。将每个账号的明文登录信息保存为本人私有目录中的独立 .info 文件，权限设为 0600；填写该目录路径。加密信封请改用从官方会话重新获取的明文凭据。
- 填写格式：一个本人指定的目录路径。每个 .info 文件为 JSON 对象，必填 auth.accessToken，可选 auth.domain、auth.endpoint、auth.expiresAt 及 account.uid、account.enterpriseId。只在显式使用 --wb-signin 并选择签到、状态、自检或清单时读取；与已有逐行账号和显式文件同批处理。目录文件只读且不续期，主机限定为受支持的官方 HTTPS 接口。

### `GAOREN_ACCESS_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从本人已登录的 WorkBuddy 国内版官方请求中取得 Authorization 的 Bearer 访问令牌。令牌失效后重新登录获取。
- 填写格式：仅用于 --probe、--doctor 和 --streak-status。每个非空行一个国内版明文访问令牌，可带 Bearer 前缀；不得填写刷新令牌或加密信封。与维护版国内凭据可同批查询。

### `WORKBUDDY_JITTER_MAX`

- 必填：否
- 敏感：否
- 获取或设置：保留旧 workbuddy.py 启动错峰设置。
- 填写格式：0 至 3600 秒；仅使用旧 WORKBUDDY_ACCOUNTS 的 JSON 签到默认 600 秒，断网预演不等待。

### `DAILY_CHECKIN_PRODUCT`

- 必填：否
- 敏感：否
- 获取或设置：沿用旧每日积分签到的产品筛选。
- 填写格式：workbuddy 或 trae；只影响 Daily 旧账号行。

### `CHECKIN_BASE_DIR`

- 必填：否
- 敏感：否
- 获取或设置：如原来配置了每日积分签到本地状态目录，可继续使用。
- 填写格式：本人指定目录，正式签到更新脱敏 state.json 的 lastRun，保留其他数据。

### `WORKBUDDY_RETRIES`

- 必填：否
- 敏感：否
- 获取或设置：保留旧 AI 积分的查询重试配置。
- 填写格式：0 至 5 次，默认 2；仅用于只读请求，限流和验证停止。

### `WORKBUDDY_STATE_DIR`

- 必填：否
- 敏感：否
- 获取或设置：仅使用手工台账或到期提醒时配置。沿用旧 WorkBuddy 与 Trae 任务指定的本人目录。
- 填写格式：本人拥有且权限为 0700 的目录，台账文件仍为 credits_expiry.json。

### `CHECKIN_REFRESH_DIR`

- 必填：否
- 敏感：否
- 获取或设置：保留旧 WorkBuddy 与 Trae 任务显式指定的本人后台会话缓存目录。
- 填写格式：本人拥有且权限为 0700 的原目录；沿用原按账号分文件、0600 和并发锁。只读模式不刷新。

### `BUDDY_CREDITS_ONLY`

- 必填：否
- 敏感：否
- 获取或设置：需要只运行某个模块时设置，等效于命令行参数 --only。
- 填写格式：checkin 为签到，travel 为旅行，buddy 为 Buddy 信息，tasks 为成长任务。留空运行全部模块。

### `BUDDY_CREDITS_DEPART`

- 必填：否
- 敏感：否
- 获取或设置：需要在 Buddy 空闲且还有旅行次数时自动派出旅行，可设置此项或传入 --depart。
- 填写格式：1 开启自动出发，0 关闭，默认 0。

### `BUDDY_CREDITS_ACCEPT_TASKS`

- 必填：否
- 敏感：否
- 获取或设置：需要自动接受成长计划中的可接任务时设置，也可传入 --accept-tasks 或 --no-accept-tasks。
- 填写格式：1 开启自动接受任务，0 关闭，默认 0。

### `BUDDY_CREDITS_WAIT`

- 必填：否
- 敏感：否
- 获取或设置：本轮需要等待正在旅行的 Buddy 到达时设置，也可传入 --wait。青龙定时运行建议使用默认值。
- 填写格式：1 开启有时间限制的等待，0 关闭，默认 0。单次等待最多 4 小时，每个账号的旅行模块等待窗口最多 6 小时。

### `BUDDY_CREDITS_LOCATION`

- 必填：否
- 敏感：否
- 获取或设置：需要指定出发地点时设置，也可传入 --location。固定策略使用旅行地点列表中服务端给出的地点编号。
- 填写格式：max_reward 为最高奖励上限策略，random 为随机地点，fixed:数字编号 为固定地点。默认 max_reward。

### `BUDDY_CREDITS_STATE_DIR`

- 必填：否
- 敏感：否
- 获取或设置：需要保留和重发最近脱敏报告时，填写由本人控制的可写目录，例如青龙持久卷中的私密目录。
- 填写格式：目录路径。真实运行时保存最近脱敏摘要和积分账本，供 notify 命令读取摘要。留空时关闭落盘。

### `HTTPS_PROXY`

- 必填：否
- 敏感：是
- 获取或设置：只有青龙环境需要经可信代理访问服务时，才配置自己的代理地址。
- 填写格式：标准代理地址；未配置时直接访问，兼容小写的 https_proxy。

### `AIDAKA_ACCOUNTS_FILE`

- 必填：否
- 敏感：是
- 获取或设置：显式提供本人原混合名单文件，优先于三个账号变量。
- 填写格式：当前用户拥有的 0600 私有 JSONL 文件。

### `AIDAKA_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：沿用原 AI 打卡机断网预演开关。
- 填写格式：1 表示启用。

### `AIDAKA_TIMEOUT_MS`

- 必填：否
- 敏感：否
- 获取或设置：沿用原单请求超时。
- 填写格式：1000 至 120000 毫秒，默认 30000。

### `AIDAKA_ACCOUNT_GAP_MS`

- 必填：否
- 敏感：否
- 获取或设置：沿用原账号间隔。
- 填写格式：0 至 60000 毫秒，默认 1500。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号；国内配套 AT/RT 放入 WORKBUDDY_REFRESH_TOKEN 同一行，按首字段分隔保留后续令牌；国际凭据独立逐行配置。账号依次独立处理，任一账号或阶段失败整体非零退出；禁止用 &、@ 或逗号分隔账号。Cookie 入口 BUDDY_COOKIE 每个非空行一个账号，整行请求头值保留，分号及等号属于同一账号的 Cookie 字段。每日积分入口每行原始令牌、uid+token 或同一账号的单行 JSON，仅首个+分割，保留后续令牌文本。--local-daily 入口使用 WORKBUDDY_ACCOUNTS，每个非空行 uid|accessToken，仅分割首个 |，账号独立执行，任一失败进程非零退出。独立每日积分入口可将明文长效令牌、访问令牌和配套字段写入同一行 JSON；旧变量 WB_REFRESH_TOKEN 每行填写一个长效令牌。 JSON 签到入口的 WORKBUDDY_SIGNIN_ACCOUNTS 每个非空行一个账号对象，旧版 JSON 对象和带 state 的账号数组继续可读。不同凭据入口可同时配置，部署时用 --wb-signin 选择 JSON 签到账号，使用各自的任务设置。 上游明文导出同样每个非空行一个对象，可和原 JSON 对象同时放在规范变量中；仅依据账号标识、官方接口、域和企业字段确认同一账号。导出账号沿用该入口的运行开关，国内日常、国际日常及其他入口仍按各自凭据和调度运行。显式配置 WORKBUDDY_AUTH_FILE 时，--wb-signin 的签到、状态查询和自检会在已有配置之后处理该文件中的账号。仅当账号标识、官方接口、域和企业字段均相符时合并，文件账号按自身凭据工作。 WORKBUDDY_SIGNIN_AUTH_FILES 接受逐行文件路径，与逐行 JSON 和旧版单文件账号依次合批，仅在账号标识或同一访问凭据及官方认证范围可确认相同时合并。 显式启用目录登录文件时，每份 .info 文件对应一个账号，按文件名排序后追加；按匿名序号或登录文件名可选择特定账号。同一官方认证范围内有可靠凭据匹配时合并重复账号。 只读探测可追加 GAOREN_ACCESS_TOKEN，每个非空行一个访问令牌。只读模式不使用日常任务选择或开启兑换和抽奖；仅按相同访问令牌和相同用户请求头合并重复凭据。 到期播报将配齐用户标识和令牌的旧单账号与逐行名单一并处理，仅合并用户标识和访问令牌均相同的账号。 每日积分入口可同批读取桌面 auth/account 对象和原有格式；只有官方请求主机、身份请求头和明文凭据相同才合并，其他账号独立处理。

## 验证与兼容性

SHA-256 `b02aa19a575979e3a9c2d544eb40fe4b0b24a15118f7292e0fb2b85e4f50e7f2`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/132c582ed57df40f`。

## 副作用与风险

- 国内默认任务可能每日签到、领取已完成成长任务奖励、领取已到达旅行奖励或派遣空闲 Buddy 旅行。
- 国内版按既有续期条件和私有缓存设置轮换令牌并原子保存；国际版仅显式 --refresh 时轮换。
- 显式选择 lottery、blindbox、redeem、makeup 或 gift 时，分别消耗抽奖次数、消耗能量、兑换连登奖励、消耗补签卡或领取礼包与补偿。
- 显式选择成长任务并授权事件时，可以接取任务、上报事件、创建并停止本次对话、安装热门技能、更改主题或领取奖励；模型对话可能消耗积分。
- 显式选择 daily_activity 并授权时发送活跃事件，按配置可能调用一次模型对话。
- 国际版在活动开放时领取当日奖励；显式保活可能消耗模型积分，--trial 可能领取一次性专家加油包。
- 正式运行且入选通知策略时，通过现有青龙通知模块发送脱敏任务汇总。
- 显式选择开学季 share 时激活已知分享任务并提交微信分享完成状态。
- 显式选择开学季 report 并授权时，激活已知任务、提交小程序或桌面遥测并更新活动进度。
- 显式选择开学季 claim 领取已完成活动奖励，选择 lottery 消耗指定上限以内的抽奖机会。
- 显式选择开学季 growth 并授权时接取已知成长任务、发送小程序事件并领取达标奖励。
- 加油站入口为未签到的账号领取每日奖励；服务端轮换 Cookie 时更新本轮内存会话。
- 每日积分入口仅对官方确认活动开放且今日未签到的账号提交一次领取。
- 显式 --travel-auto 在已到达旅行领奖后满足派遣条件时可派遣下一次旅行。
- 仅 --local-daily run 且服务端确认尚未签到时领取每日积分。
- 仅显式选择 accept 时批量接取待接成长任务，改变任务接受状态。
- 独立每日积分入口配置明文长效令牌时向官方插件网关申请访问令牌，服务端可能同时轮换长效令牌；新凭据仅保存在本轮进程内存。
- 显式选择 JSON 签到或仅配置该入口凭据时，auto 可为确认符合条件的账号领取每日积分。确需续期且已指定私有缓存时请求轮换访问凭据并原子写入缓存及使用私有锁文件。
- 显式执行 --wb-signin refresh 时可能轮换所选账号的官方认证凭据，并将核验结果原子保存到本人指定的私有缓存。
- 显式执行 --wb-signin trial 时可能领取符合条件的国际版账号的一次性试用包。
- 显式使用 --wb-signin auto 或 claim 时，可为目录中官方确认活动开放且今日未签到的账号提交一次每日积分领取，领取后回读核验。
- 显式执行手工台账 add 或 remove 时修改本人指定目录中的旧台账文件。
- Buddy 加油站可按原开关派遣旅行、领取已到达奖励，或接受可接取的成长任务。
- 仅在设置了 BUDDY_CREDITS_STATE_DIR 时更新原脱敏最近日报及积分账本。

## 许可证与来源

上游 `L0NE-6/WorkBuddy-Daily` / `workbuddy_daily.py` / `e030ebde37411a90e0a3e35b88993e5686c7e1dd`。
