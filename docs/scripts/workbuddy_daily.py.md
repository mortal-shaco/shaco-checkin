# WorkBuddy 国内版日常维护

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/workbuddy_daily.py`
- 青龙命令：`python3 scripts/workbuddy_daily.py`
- 建议 Cron：`59 7,12 * * *`
- 发布哈希：`e03a13bb1e592efea41ddeae87a41c65e6a820dca7532b1400642dd640c38a75`
- 许可证：`MIT`

## 脚本功能

- 按青龙调度为国内版 WorkBuddy 执行每日签到、旅行、达标领奖及信息查询；活动未开放或已签到时跳过写入。
- 独立 --daily-checkin 与 --wb-signin 入口：查询官方活动状态、单次领取、领取后回读核验及 10001 幂等确认；支持本机 Windows/macOS/Linux 明文登录文件与 WORKBUDDY_AUTH_FILE。
- 合并 bearcms-dotcom/workbuddy-daily-credits：独立每日积分领取路径在正式运行时使用跨平台 O_EXCL 单实例锁，避免计划任务重叠领取；并发占用时跳过副作用并以零退出。
- 支持 Cookie 加油站签到、国际版、开学季、积分日报、只读状态面板及多账号断网预演、脱敏日志、TASK_SUMMARY 与青龙通知。

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `WORKBUDDY_REFRESH_TOKEN`

- 必填：是（也可设置 `WB_ACCESS_TOKEN` 或 `WB_ACCESS_TOKENS`）
- 敏感：是
- 获取或设置：从本人已登录的官方网页开发者工具网络面板取得请求 Authorization 的 Bearer 值，或本人官方授权登录响应取得明文 accessToken、refreshToken；不复制加密信封，不依赖程序解密，不在日志中公开。
- 填写格式：国内版规范变量。每个非空行一个账号：AT:RT、手机号:AT:RT、手机号:RT 或单个 JWT；仅在首字段与配套字段处各切分一次，后续令牌文本完整保留。--task-scopes 必须有 AT，可使用同一格式或旧访问令牌变量。国际版 --intl、Cookie 加油站与独立每日积分入口使用各自的凭据。

### `WORKBUDDY_INTL_TOKENS`

- 必填：是（也可设置 `WORKBUDDY_TOKEN`）
- 敏感：是
- 获取或设置：从本人 www.workbuddy.ai 官方授权登录响应获取明文 AT、可选 RT 和公开 UID；与国内版不通用。
- 填写格式：国际版 --intl 时必填；每个非空行 AT 或 备注|AT|uid|RT；国内版无需设置。 也可用 WORKBUDDY_TOKEN 配置单账号。

### `BUDDY_COOKIE`

- 必填：是
- 敏感：是
- 获取或设置：浏览器登录 https://www.workbuddy.cn，在开发者工具的网络面板找到 /billing/meter/checkin-status 的 POST 请求，复制请求头 Cookie 的完整值。失效后重新登录获取。仅用于本人账号。
- 填写格式：每个非空行一个账号，填写完整 Cookie 值（名称=值；多项使用英文分号），不包含 Cookie: 前缀，不以 &、@ 或分号分隔账号。等号后的凭据文本保持完整。仅加油站入口必填，同时配置令牌时使用 --buddy-cookie 显式运行。

### `WB_DAILY_CHECKIN_TOKEN`

- 必填：是（也可设置 `WB_REFRESH_TOKEN` 或 `WB_ACCESS_TOKEN` 或 `WORKBUDDY_ACCESS_TOKEN` 或 `WORKBUDDY_TOKEN`）
- 敏感：是
- 获取或设置：在本人已登录的 WorkBuddy 客户端登录信息中读取 auth.accessToken 或 auth.access_token；也可从本人向 https://www.codebuddy.cn 发起的已认证请求中获取 Authorization 的 Bearer 令牌部分。不要分享或公开这些值。macOS 文件位于 ~/Library/Application Support/CodeBuddyExtension/Data/Public/auth/workbuddy-desktop.info；Windows 位于 LOCALAPPDATA 或 APPDATA 下相同相对路径；Linux 位于 XDG_DATA_HOME 或 ~/.local/share 下相同相对路径。可在无客户端的青龙环境直接填写令牌，无需复制客户端或安装额外程序。长效令牌从本人 WorkBuddy 官方授权登录响应获取明文 refreshToken；加密信封不能直接使用。
- 填写格式：独立 --daily-checkin 入口的规范变量。每个非空行填写原始访问令牌、uid+token（仅在第一个加号分割），或单行 JSON。JSON 可用 token 或 refreshToken，均填写明文，二者同时设置时优先兑换长效令牌。可在同一行填写 uid、org、domain（租户请求头字段）和 expiresAt（短效令牌的秒或毫秒时间戳）。支持 --token 优先传入，也可在环境变量均未配置时使用本人本机明文登录文件。

### `WORKBUDDY_ACCOUNTS`

- 必填：是（也可设置 `WORKBUDDY_ACCESS_TOKEN`）
- 敏感：是
- 获取或设置：在本人已登录的 WorkBuddy 会话开发者工具 Network 中查看 checkin-activity-status 请求，复制 X-User-Id 及 Authorization 的 Bearer 后的访问令牌。无法打开开发者工具时向官方客户端支持查询本人访问令牌的获取方式；不扫描进程，不上传请求。 若迁移上游 JSON 配置，从本人官方请求及授权响应取得同一账号字段，详见 WORKBUDDY_SIGNIN_ACCOUNTS。
- 填写格式：每个非空行一个 uid|accessToken，仅按首个 | 分隔；令牌过期后重新获取。 JSON 是 --wb-signin 的旧版兼容格式；与 --local-daily 的竖线格式分别识别。

### `WORKBUDDY_SIGNIN_ACCOUNTS`

- 必填：是（也可设置 `WORKBUDDY_AUTH` 或 `WORKBUDDY_STATE` 或 `WORKBUDDY_STATE_OUT` 或 `WORKBUDDY_ACCOUNTS` 或 `WORKBUDDY_AUTH_FILE` 或 `WORKBUDDY_SIGNIN_AUTH_FILES` 或 `WB_AUTH_DIR`）
- 敏感：是
- 获取或设置：从本人已登录的 WorkBuddy 官方网络请求读取 X-User-Id 和 Authorization 中 Bearer 后的明文访问令牌。从本人官方授权响应取得可选明文刷新令牌、访问和刷新有效期及组织字段。凭据只填到青龙环境变量或本人私有缓存。 迁移本人 Maquer 或 CPA 的已有明文导出时，可使用导出的 auth 和 account 字段。若导出缺少 UID 且无法从令牌读取，请从同一账号的官方请求取得。 迁移原 macOS 签到脚本时，从本人已登录的官方签到请求重新取得明文访问令牌和同一会话的用户标识。加密信封不能直接使用。
- 填写格式：仅 --wb-signin 入口需要此项或兼容凭据。每个非空行一个 JSON 对象，填写同一账号的 uid、accessToken。可选 refreshToken、accessExpiresAt、refreshExpiresAt、domain、enterpriseId、endpoint。时间为秒或毫秒时间戳。接口默认为 https://copilot.tencent.com，也支持 https://www.codebuddy.cn 或 https://www.workbuddy.cn。保留单对象以及旧版带 name、state 的数组兼容。 新版可直接填官方明文导出的嵌套对象，auth 内含 accessToken、可选 refreshToken、expiresAt、domain，account 内含 uid、可选 enterpriseId；也可使用同字段的扁平对象，用 expiresAt 标识导出，未知填 0。disabled 可选，须为布尔值。嵌套与扁平均逐行填写，可同批保留原 JSON 账号。导出凭据以官方域名判定区域，国际版填写 workbuddy.ai 或其官方子域。--wb-signin credit、trial、refresh 各自独立运行，支持 --only N 选择原序号。 使用 WorkBuddy 官方网页签到接口时，可将 endpoint 设为 https://www.workbuddy.cn。使用 --wb-signin --check 仅查询签到状态。

### 可选参数

### `WB_ACCESS_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从本人已登录的官方网页开发者工具网络面板取得请求 Authorization 的 Bearer 值，或本人官方授权登录响应取得明文 accessToken、refreshToken；不复制加密信封，不依赖程序解密，不在日志中公开。 旧变量仅在规范变量为空时兼容。
- 填写格式：可选旧别名，每行 AT、uid:AT 或 备注:uid:AT，兼容 Bearer 前缀。也可用于显式 --daily-checkin；该入口的配套过期时间可写入 WB_DAILY_CHECKIN_TOKEN 的单行 JSON。

### `WB_ACCESS_TOKENS`

- 必填：否
- 敏感：是
- 获取或设置：从本人已登录的官方网页开发者工具网络面板取得请求 Authorization 的 Bearer 值，或本人官方授权登录响应取得明文 accessToken、refreshToken；不复制加密信封，不依赖程序解密，不在日志中公开。 旧变量仅在规范变量为空时兼容。
- 填写格式：可选旧别名；每行 AT、uid:AT 或 备注:uid:AT，仅换行分隔多账号。

### `WB_USER_ID`

- 必填：否
- 敏感：否
- 获取或设置：从本人官方账号响应取得公开 UID；配合旧别名使用。
- 填写格式：仅限单账号；多账号必须逐行 uid:AT。

### `WORKBUDDY_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从本人国际版官方授权登录响应取得明文 AT。
- 填写格式：国际版规范变量未设置时兼容的单账号 AT。也可用于显式 --daily-checkin；仅填写适用于所选入口的本人令牌。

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

### `WORKBUDDY_ACCESS_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容上游单账号变量，与 WORKBUDDY_UID 配套；从本人官方请求的 Authorization 中获取 Bearer 后的值。合并变量非空时优先使用合并变量。
- 填写格式：单个访问令牌，不含 Bearer 前缀。在 --local-daily 中须配套 WORKBUDDY_UID；也可用于显式 --daily-checkin。仅配置该变量时保持原自动入口。

### `WORKBUDDY_UID`

- 必填：否
- 敏感：是
- 获取或设置：兼容单账号配套字段，从同一账号官方请求的 X-User-Id 获取。
- 填写格式：单个账号标识，须与令牌属于同一账号。

### `WORKBUDDY_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：按需设置请求超时秒数。
- 填写格式：1 至 120 的数值，默认 15。

### `WORKBUDDY_MAX_ATTEMPTS`

- 必填：否
- 敏感：否
- 获取或设置：按需设置状态查询最大尝试次数；领取请求不自动重试。
- 填写格式：1 至 4 的整数，默认 4；等待间隔为 5、15、45 秒。

### `WB_REFRESH_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从本人 WorkBuddy 官方授权登录响应取得明文 refreshToken；勿复制加密信封或公开令牌。
- 填写格式：旧版独立签到兼容变量，每个非空行一个长效令牌；优先使用 WB_DAILY_CHECKIN_TOKEN。仅配置此凭据时可直接执行独立每日积分入口。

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

### `WORKBUDDY_AUTH`

- 必填：否
- 敏感：是
- 获取或设置：从本人已登录的 WorkBuddy 官方网络请求读取 X-User-Id 和 Authorization 中 Bearer 后的明文访问令牌。从本人官方授权响应取得可选明文刷新令牌、访问和刷新有效期及组织字段。凭据只填到青龙环境变量或本人私有缓存。
- 填写格式：上游签到凭据兼容变量，接受单个 JSON 对象、旧账号数组或每行一个账号对象。规范变量优先，其次是旧版 JSON 格式 WORKBUDDY_ACCOUNTS。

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

### `WORKBUDDY_API_BASE`

- 必填：否
- 敏感：否
- 获取或设置：一般无需设置；若本人官方桌面会话的签到请求不使用默认 copilot.tencent.com，可填写与其一致的 HTTPS 根地址。
- 填写格式：须为 www.codebuddy.cn、www.workbuddy.cn 或 copilot.tencent.com；与 WB_DOMAIN 系列并存时本变量优先。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号；配套 AT/RT 写入同一行并按首分隔符切分；禁止用 &、@ 或逗号分列账号。任一账号失败则进程非零退出。

## 验证与兼容性

SHA-256 `e03a13bb1e592efea41ddeae87a41c65e6a820dca7532b1400642dd640c38a75`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/132c582ed57df40f`。

## 副作用与风险

- 国内默认任务可能每日签到、领取已完成成长任务奖励、领取已到达旅行奖励或派遣空闲 Buddy 旅行。
- 独立每日积分入口与 JSON 签到在条件满足时提交一次领取并回读核验。
- 正式运行且入选通知策略时发送脱敏任务汇总。

## 许可证与来源

上游 `L0NE-6/WorkBuddy-Daily` / `workbuddy_daily.py` / `e030ebde37411a90e0a3e35b88993e5686c7e1dd`。
