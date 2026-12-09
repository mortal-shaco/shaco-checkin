# Qoder每日签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/qoder_airscript.js`
- 青龙命令：`node scripts/qoder_airscript.js`
- 建议 Cron：`17 8 * * *`
- 发布哈希：`abf3958d35d80008543e11acb8acd33e41ce620ad37d4971fb4d204359646477`
- 许可证：`MIT`

## 脚本功能

- 规范 JSON 行多账号，兼容两套令牌字段命名、原账号开关及旧令牌环境变量，支持中国区、国际区及逐账号不同地区
- 中国区 Pro 活动及最多五项普通候选奖励面值只读核验；识别 Pro 后回读领取前后总剩余额度，区分领取确认与实际到账；额外非普通 Pro 活动必须明确启用
- 可选在北京时间 10:00 至 10:30 有界等待活动下发，保留原计划和默认单轮运行
- 保留仅刷新令牌、指定账号及关闭通知的环境变量和命令行方式
- 显式私有账号文件原子写回轮换令牌，未设置文件时只保存在内存，不自动写缓存或设备文件
- 保留 Server酱、PushPlus、企业微信账号接收地址通知，兼容全局 PushPlus、Bark、企业微信、钉钉通知，按名单策略发送青龙脱敏汇总；通知失败保留业务退出码
- 输出官方提供的非敏感身份，分阶段时间轴日志、逐账号及最终统计，保留原机器字段和全部处理完成标记，并且仅输出一条 TASK_SUMMARY
- 标准 Node.js 自行实现 HTTPS，校验证书、超时、响应大小限制、脱敏日志及完全断网预演，不依赖私有仓库、应用可执行文件或下载安装过程
- 新增 QODER_ACTION=status 和 --status，只读显示活动状态、奖励面值和有效窗口，成功仅表示查询完成；不领取、续期或写回令牌
- 兼容 QODER_CLAIM_TOKEN、--token、--from-file、官方地址 --base-url、--once、--dry-run 和脱敏 --json 结果；规范账号配置和原默认计划保留
- 支持中国区 PAT 换取短期任务令牌后领取全部活动；兼容两种兑换字段，仅字段错误时尝试备用字段，保留原领取及幂等成功标记
- PAT 账号无须设备头或本机客户端；保持规范 JSON 行账号及 QODER_PAT 兼容入口，默认不兑换、不领取，不隐式读取凭据文件
- PAT 活动支持秒、毫秒及日期文本有效窗口；成功收据需明确领取状态、明确幂等结果或正数奖励面值，未知结果失败退出
- 兼容旧 JSON 数组、accounts 包装、token 与 expires_at 别名，以及显式配置文件中的设备字段，保持规范 JSON 行和原文件优先级
- 显式设置 QODER_EMPTY_RETRY 或 QODER_EMPTY_WAIT 时，仅无普通活动才在本轮重查；--once 禁用等待，未设置时保留规范版单轮默认
- 可选临期刷新，解析秒、毫秒、ISO 过期时间及访问令牌到期字段；刷新失败仅沿用未过期令牌
- 兼容 silent、poll、silent-poll 调用，可选追加脱敏 JSON 行记录及企业微信、PushPlus、HTTPS Webhook 汇总通知
- 兼容中国区纯访问令牌账号及裸令牌行，显式启用后领取 Credits，无需桌面文件或设备头
- 领取后回查奖励状态，只有明确 CLAIMED 才显示奖励确认，面值不冒充到账
- 兼容 data 数组活动包装和官方 user.name 身份，异常项目失败闭合
- 在官方服务确认额度耗尽、每日计费次数上限或设备风控拒绝时，停止该账号本轮请求并继续其他账号。
- 可选北京时间10:00至11:00的上游等待策略，保持原默认单轮及10:30策略；到窗口末尾停止重查。
- 可显式在规范配置后追加独立旧双区账号，兼容备注加访问令牌格式，保留各自授权，可靠匹配时合并等效配置。
- 按业务任务统一生成结构化统计和脱敏通知，支持青龙面板接口及兼容通知通道。
- 同一轮内，同一区域的相同凭据只向同一活动提交一次领取请求，重复项记录为跳过。
- 兼容 QODER_TOKEN 逐行导入中国区访问令牌和来源的 auto、status 命令，可显式与现有账号同时运行。
- 提供 doctor 本地诊断，检查显式账号配置和已知令牌有效期，支持结构化输出。
- 兼容原 qoder.js 的 QODER_ACCOUNTS 区域竖线 PAT 行。每账号仅兑换相应区域令牌，处理首个有效的每日签到活动。
- 旧地区入口的国内区域为 cn，国际区域为 intl。JSON 账号继续沿用原格式和各自任务开关。
- 每个通知接收地址在所有账号完成后只发一次；按地址归并对应账号的结果。账号和运行完成时的统计分行显示。
- 本人 Qoder 账号可用中国区或国际区设备令牌、纯访问令牌或 PAT。兼容 AI IDE 和 AI 打卡机的旧帐号来源与已明确启用的私有缓存。按区域和账号身份去重。
- 身份失效经正常续期流程刷新一次。遇服务验证、风控、HTTP 403 或 429 直接结束该账号任务，请在官方客户端处理。明确已领不重复提交。
- 原 Qoder 每日 08:17 使用 `QODER_MODE=native node scripts/qoder_airscript.js`。原 11:00 AI IDE 及 10:54 旧 AI 签到使用 `QODER_MODE=ai-ide node scripts/qoder_airscript.js`。原 10:31 AI 打卡机的 Qoder 使用 `QODER_MODE=aidaka node scripts/qoder_airscript.js`。同一账号只保留一个相同动作的调度。
- 用统一时间线输出账号、阶段、时长及收据状态。任务尾句和所有已选通知使用同一句随机文本。

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `QODER_ACCOUNTS`

- 必填：是（也可设置 `QODER_ACCOUNTS_FILE` 或 `QODER_TOKENS` 或 `QODER_GLOBAL_TOKENS` 或 `QODER_CLAIM_TOKEN` 或 `QODER_PAT` 或 `QODER_TOKEN` 或 `AI_IDE_ACCOUNTS` 或 `AI_CHECKIN_ACCOUNTS` 或 `AIDAKA_ACCOUNTS` 或 `WPS_AIRSCRIPT_ACCOUNTS` 或 `AIDAKA_CHECKIN_ACCOUNTS` 或 `AIDAKA_ACCOUNTS_FILE`）
- 敏感：是
- 获取或设置：在本人已登录的 Qoder 客户端授权请求中取得 Authorization 访问令牌及 Cosy-* 设备头，刷新令牌从本人登录凭据取得。仅处理本人账号，避免上传凭据。兼容原取号工具 JSON，但运行不依赖该工具。 PAT 也可在 https://qoder.cn/account/integrations 创建本人个人访问令牌，放在同一账号 JSON 的 personalToken 字段。
- 填写格式：每非空行一个 JSON 对象。设备令牌模式：accessToken/access_token 与 refreshToken/refresh_token 至少一项，device 的 clientType、machineOS、machineHostname、machineId、machineToken、machineCode、machineType、version 八项非空单行字符串必填。PAT 模式：personalToken（兼容 pat/personal_token），仅中国区且不需要 device。enabled=true 或 qiandao=是 才执行兑换、领取或刷新。region 为 cn/global；可选 name、uid、serverchan、pushplus、qywx。只读及仅刷新使用原设备令牌模式。 兼容旧 JSON 数组、accounts 包装及 token、expires_at 别名；device 字段可由环境变量及显式配置补齐，仍须八项完整。可选 expiresAt 为秒、毫秒或 ISO 日期。 中国区纯访问令牌支持 authMode=credits 与 token，enabled=true 后仅领取 Credits，无需设备且不续期；也兼容每非空行一个裸 Token，须 QODER_ENABLED=1。 兼容旧 qoder.js 的 cn|本人 PAT 或 intl|本人 PAT；每行只处理首个符合原规则的每日活动。
- 迁移别名
  - `AI_IDE_ACCOUNTS`：保留本人旧 AI IDE 配置中的 Qoder 行。 格式：每行 JSON，service=qoder。沿用 token、machine_id、device、refresh_token、expires_at、excluded。
  - `AI_CHECKIN_ACCOUNTS`：保留旧 AI 签到 Qoder 账号。 格式：每行 service=qoder 的 JSON；使用旧独立状态文件和筛选。
  - `AIDAKA_ACCOUNTS`：保留本人旧 AI 打卡机的 Qoder 账号。 格式：每行 JSON 或 qoder|{JSON}。其余平台账号原样保留。
  - `WPS_AIRSCRIPT_ACCOUNTS`：AI 打卡机的旧账号别名。 格式：每行 JSON 或 qoder|{JSON}；AIDAKA_ACCOUNTS 优先。
  - `AIDAKA_CHECKIN_ACCOUNTS`：AI 打卡机的旧账号别名。 格式：每行 JSON 或 qoder|{JSON}；AIDAKA_ACCOUNTS 优先。
  - `AIDAKA_ACCOUNTS_FILE`：保留显式配置的本人旧 AI 打卡机账号文件。 格式：当前用户所有、0600 的 JSONL 文件。设置后优先于相关变量，续期原子写回选中账号行。

### 可选参数

### `QODER_ACCOUNTS_FILE`

- 必填：否
- 敏感：是
- 获取或设置：自行建立私有 JSON 行账号文件并显式指定路径，格式同 QODER_ACCOUNTS。该方式或旧变量可替代规范账号变量。
- 填写格式：文件路径，优先于环境账号；刷新后原子写回并设置权限0600，预演不写回。--from-file 则只读取单个 JSON 对象且不写回。 兼容 JSON 数组及 accounts 包装，写回保留原容器结构。

### `QODER_TOKENS`

- 必填：否
- 敏感：是
- 获取或设置：兼容旧配置，从本人授权请求或登录凭据取得令牌。默认仅在未配置规范账号变量及账号文件时使用。可显式开启 QODER_USE_LEGACY_ACCOUNTS 以追加独立账号。
- 填写格式：中国区每非空行依原格式填写访问令牌、访问令牌|刷新令牌、备注|访问令牌，或备注|访问令牌|刷新令牌，可在四段格式中填公开 UID。按首个分隔符拆分并保留其后文本，含竖线的配套凭据请使用规范 JSON 行。领取须 QODER_ENABLED=1，并提供本人设备头。

### `QODER_GLOBAL_TOKENS`

- 必填：否
- 敏感：是
- 获取或设置：兼容旧配置，从本人授权请求或登录凭据取得令牌。默认仅在未配置规范账号变量及账号文件时使用。可显式开启 QODER_USE_LEGACY_ACCOUNTS 以追加独立账号。
- 填写格式：国际区每非空行依原格式填写访问令牌、访问令牌|刷新令牌、备注|访问令牌，或备注|访问令牌|刷新令牌，可在四段格式中填公开 UID。按首个分隔符拆分并保留其后文本，含竖线的配套凭据请使用规范 JSON 行。领取须 QODER_ENABLED=1，并提供本人设备头。

### `QODER_CLAIM_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容主来源，从本人授权请求 Authorization 中取得访问令牌。规范及旧账号变量均未配置时使用。--token 可显式提供单账号令牌。
- 填写格式：每非空行一个访问令牌，配合 QODER_COSY_* 设备头；领取须 QODER_ENABLED=1。

### `QODER_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从本人已登录的 Qoder 中国区客户端授权请求中取得 Authorization 头中 Bearer 之后的访问令牌。
- 填写格式：每非空行一个中国区访问令牌，填写令牌本身。原有账号入口均未配置时使用，也可用 QODER_USE_LEGACY_ACCOUNTS=1 追加。领取须 QODER_ENABLED=1，无需设备头，不续期、不重放、不开启 Pro。

### `QODER_PAT`

- 必填：否
- 敏感：是
- 获取或设置：在 https://qoder.cn/account/integrations 创建本人 PAT；兼容主来源环境变量，推荐使用规范 QODER_ACCOUNTS 的 personalToken 字段。
- 填写格式：每非空行一个 PAT，仅其他账号入口均未配置时使用；仅中国区，须 QODER_ENABLED=1 才兑换并领取。不会隐式读取 qoder_pat.txt；私有文件请使用 QODER_ACCOUNTS_FILE 的 JSON 行。

### `QODER_ENABLED`

- 必填：否
- 敏感：否
- 获取或设置：自行选择旧变量及命令行单账号的领取或刷新授权。
- 填写格式：1/true/yes/on 启用，默认关闭；规范 JSON 行仍使用各自 enabled/qiandao。只读模式忽略领取开关。 QODER_TOKEN 也使用此开关，关闭时仍可单独运行只读查询或本地诊断。

### `QODER_COSY_CLIENT_TYPE`

- 必填：否
- 敏感：否
- 获取或设置：旧变量或命令行导入缺少 device 时，从本人授权请求的 Cosy-ClientType 头取得。
- 填写格式：非空单行字符串；仅 CLIENT_TYPE 默认10，其余必须提供，不生成设备身份。 优先账号 device，其次环境变量，再其次 QODER_CONFIG_FILE 的 device。

### `QODER_COSY_MACHINE_OS`

- 必填：否
- 敏感：是
- 获取或设置：旧变量或命令行导入缺少 device 时，从本人授权请求的 Cosy-MachineOS 头取得。
- 填写格式：非空单行字符串；仅 CLIENT_TYPE 默认10，其余必须提供，不生成设备身份。 优先账号 device，其次环境变量，再其次 QODER_CONFIG_FILE 的 device。

### `QODER_COSY_MACHINE_HOSTNAME`

- 必填：否
- 敏感：是
- 获取或设置：旧变量或命令行导入缺少 device 时，从本人授权请求的 Cosy-MachineHostname 头取得。
- 填写格式：非空单行字符串；仅 CLIENT_TYPE 默认10，其余必须提供，不生成设备身份。 优先账号 device，其次环境变量，再其次 QODER_CONFIG_FILE 的 device。

### `QODER_COSY_MACHINE_ID`

- 必填：否
- 敏感：是
- 获取或设置：旧变量或命令行导入缺少 device 时，从本人授权请求的 Cosy-MachineId 头取得。
- 填写格式：非空单行字符串；仅 CLIENT_TYPE 默认10，其余必须提供，不生成设备身份。 优先账号 device，其次环境变量，再其次 QODER_CONFIG_FILE 的 device。

### `QODER_COSY_MACHINE_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：旧变量或命令行导入缺少 device 时，从本人授权请求的 Cosy-MachineToken 头取得。
- 填写格式：非空单行字符串；仅 CLIENT_TYPE 默认10，其余必须提供，不生成设备身份。 优先账号 device，其次环境变量，再其次 QODER_CONFIG_FILE 的 device。

### `QODER_COSY_MACHINE_CODE`

- 必填：否
- 敏感：是
- 获取或设置：旧变量或命令行导入缺少 device 时，从本人授权请求的 Cosy-MachineCode 头取得。
- 填写格式：非空单行字符串；仅 CLIENT_TYPE 默认10，其余必须提供，不生成设备身份。 优先账号 device，其次环境变量，再其次 QODER_CONFIG_FILE 的 device。

### `QODER_COSY_MACHINE_TYPE`

- 必填：否
- 敏感：是
- 获取或设置：旧变量或命令行导入缺少 device 时，从本人授权请求的 Cosy-MachineType 头取得。
- 填写格式：非空单行字符串；仅 CLIENT_TYPE 默认10，其余必须提供，不生成设备身份。 优先账号 device，其次环境变量，再其次 QODER_CONFIG_FILE 的 device。

### `QODER_COSY_VERSION`

- 必填：否
- 敏感：否
- 获取或设置：旧变量或命令行导入缺少 device 时，从本人授权请求的 Cosy-Version 头取得。
- 填写格式：非空单行字符串；仅 CLIENT_TYPE 默认10，其余必须提供，不生成设备身份。 优先账号 device，其次环境变量，再其次 QODER_CONFIG_FILE 的 device。

### `QODER_MACHINE_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从本人授权请求的对应 Cosy-Machine 设备头取得，兼容旧参数名。
- 填写格式：非空单行字符串；优先使用对应 QODER_COSY_MACHINE_TOKEN。

### `QODER_MACHINE_CODE`

- 必填：否
- 敏感：是
- 获取或设置：从本人授权请求的对应 Cosy-Machine 设备头取得，兼容旧参数名。
- 填写格式：非空单行字符串；优先使用对应 QODER_COSY_MACHINE_CODE。

### `QODER_MACHINE_TYPE`

- 必填：否
- 敏感：是
- 获取或设置：从本人授权请求的对应 Cosy-Machine 设备头取得，兼容旧参数名。
- 填写格式：非空单行字符串；优先使用对应 QODER_COSY_MACHINE_TYPE。

### `QODER_REGION`

- 必填：否
- 敏感：否
- 获取或设置：由账号所有者自行配置。
- 填写格式：cn 或 global，默认 cn；账号 region 可覆盖。--base-url 仅接受两个官方 HTTPS 根地址，不自动跨区转发凭据。

### `QODER_ACTION`

- 必填：否
- 敏感：否
- 获取或设置：由账号所有者自行配置。
- 填写格式：checkin 默认签到，refresh 仅续期，status 只读查询活动状态、奖励及窗口，doctor 仅在本地校验显式账号配置及已知有效期。命令行 auto、--refresh-only、status、--status 或 doctor 可覆盖。诊断不联网、不投递通知、不写文件。

### `QODER_ONLY`

- 必填：否
- 敏感：否
- 获取或设置：由账号所有者自行配置。
- 填写格式：从1开始的账号序号，可用 --only 指定。

### `QODER_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：由账号所有者自行配置。
- 填写格式：1/true/yes/on 完全断网预演，不写凭据、不运行通知模块；--dry-run 等效。

### `QODER_PRO_VERIFY`

- 必填：否
- 敏感：否
- 获取或设置：由账号所有者自行配置。
- 填写格式：默认1，中国区只读核验 Pro 奖励与额度，可设0关闭；辅助检查不替代明确领取结果。

### `QODER_PRO_UPGRADE`

- 必填：否
- 敏感：否
- 获取或设置：由账号所有者自行配置。
- 填写格式：默认0，明确设1后才额外领取列表中非 CLAIM_BENEFIT 的 Pro 活动。 同时运行独立旧账号时，此额外领取开关只作用于规范账号。

### `QODER_WINDOW_RETRY`

- 必填：否
- 敏感：否
- 获取或设置：由账号所有者自行配置。
- 填写格式：默认关闭。设为1可启用北京时间10:00至10:30内的活动重查；可另选来源窗口。--once 禁用等待重查。

### `QODER_WINDOW_RETRY_MAX`

- 必填：否
- 敏感：否
- 获取或设置：由账号所有者自行配置。
- 填写格式：默认16，允许1至16；来源窗口默认6，允许1至6。仅统计额外查询次数。

### `QODER_WINDOW_RETRY_GAP`

- 必填：否
- 敏感：否
- 获取或设置：由账号所有者自行配置。
- 填写格式：默认90秒，允许1至300秒；来源窗口默认600秒，允许1至3600秒。到窗口末尾停止派发。

### `PUSHPLUS_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从本人 PushPlus 通道取得。
- 填写格式：非空单行通道令牌。

### `BARK_URL`

- 必填：否
- 敏感：是
- 获取或设置：从本人 Bark 应用取得。
- 填写格式：完整 HTTPS 推送地址。

### `WECOM_WEBHOOK`

- 必填：否
- 敏感：是
- 获取或设置：从本人企业微信群机器人取得。
- 填写格式：HTTPS webhook 或机器人 key。

### `DINGTALK_WEBHOOK`

- 必填：否
- 敏感：是
- 获取或设置：从本人钉钉群机器人取得。
- 填写格式：完整 HTTPS webhook。

### `DINGTALK_SECRET`

- 必填：否
- 敏感：是
- 获取或设置：从本人钉钉机器人安全设置取得。
- 填写格式：可选加签密钥。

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
- 获取或设置：使用青龙已配置的通知模块目录。
- 填写格式：含 sendNotify.js 的目录；面板 QLAPI.systemNotify 不可用时也查找 /ql/data/scripts 和 /ql/scripts。通知失败保留业务退出码。

### `QODER_EMPTY_RETRY`

- 必填：否
- 敏感：否
- 获取或设置：可选，自行设置活动未下发时本轮查询次数。
- 填写格式：显式配置才开启；整数至少1，非法值使用3。未配置两个重查变量时保持原规范脚本单轮；--once 禁用等待重查。

### `QODER_EMPTY_WAIT`

- 必填：否
- 敏感：否
- 获取或设置：可选，自行设置空活动重查的等待秒数。
- 填写格式：显式配置才开启；整数秒至少0，非法值使用20。任一重查变量存在时次数默认3、间隔默认20秒；预演不等待。

### `QYWX_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从本人企业微信机器人设置取得 webhook 的 key，兼容配置 notify.qywxToken。
- 填写格式：机器人 key 或含 key= 的完整地址；受全局通知开关控制。

### `PLUSPLUS_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从本人 PushPlus 取得推送令牌，兼容配置 notify.plusplusToken。
- 填写格式：推送令牌；受全局通知开关控制。

### `QODER_WEBHOOK`

- 必填：否
- 敏感：是
- 获取或设置：指定本人信任的 HTTPS 通知接收端，兼容配置 notify.webhook。
- 填写格式：HTTPS 地址，仅发送中文标题和脱敏统计；受全局通知开关控制。 成功须 HTTP 200 且 success=true 或 code 为0或200；失败不改变业务退出码。

### `QODER_CONFIG_FILE`

- 必填：否
- 敏感：否
- 获取或设置：自行创建私有配置 JSON 并显式指定路径，无须运行提取器。
- 填写格式：不默认读取文件；支持 device、refreshMarginH、notify、baseUrls。device 字段低于账号及环境变量优先级。notify 支持 qywxToken、plusplusToken、webhook。

### `QODER_REFRESH_MARGIN_H`

- 必填：否
- 敏感：否
- 获取或设置：自行选择临期续期窗口。
- 填写格式：非负整数小时；优先于显式配置 refreshMarginH。未配置时保持优先使用访问令牌，鉴权失效才刷新。

### `QODER_LOG_FILE`

- 必填：否
- 敏感：否
- 获取或设置：自行指定可写的脱敏日志路径。
- 填写格式：默认关闭文件日志，显式启用后追加脱敏 JSON 行。预演和本地诊断不写。

### `QODER_BASE_URL`

- 必填：否
- 敏感：否
- 获取或设置：仅从官方请求核对同区域基址；一般无需配置。
- 填写格式：逗号分隔的官方根地址，仅允许与当前区域相同的 https://openapi.qoder.com.cn 或 https://openapi.qoder.sh；不向任意地址或其他地区转发凭据。 QODER_TOKEN 固定使用中国区官方接口。

### `QODER_FORCE`

- 必填：否
- 敏感：否
- 获取或设置：可选强制刷新活动读取，等价于 --force。
- 填写格式：1 表示开启；已确认领取项目只显示状态。

### `QODER_CHECKIN_DIR`

- 必填：否
- 敏感：否
- 获取或设置：自行指定可写目录；等价于 --checkin-dir。
- 填写格式：目录路径，默认不写；按账号序号及北京时间10点切换的活动日保存脱敏统计，不读取记录跳过核验。

### `QODER_CHECKIN_LOG_DIR`

- 必填：否
- 敏感：否
- 获取或设置：自行指定可写目录。
- 填写格式：目录路径，默认不写；逐账号追加脱敏统计，预演不写。

### `QODER_USE_LEGACY_ACCOUNTS`

- 必填：否
- 敏感：否
- 获取或设置：规范入口、旧双区入口或 QODER_TOKEN 含有独立账号时，可按需启用并在本地预演核对。
- 填写格式：默认关闭并保留原优先级。设为 1 后可在规范账号后追加旧双区账号，并将 QODER_TOKEN 追加到已加载的账号列表。旧入口以 QODER_ENABLED 授权，不继承规范账号的额外领取、重放或文件写回。

### `QODER_WINDOW_RETRY_PROFILE`

- 必填：否
- 敏感：否
- 获取或设置：仅需要复用主来源的较长重查窗口时自行设置，并另行启用 QODER_WINDOW_RETRY。
- 填写格式：默认 maintained，使用北京时间10:00至10:30；可选 upstream，使用10:00至11:00，最多额外查询6次，默认间隔600秒。保留原计划及默认单轮运行。

### `QODER_MODE`

- 必填：否
- 敏感：否
- 获取或设置：在命令中为不同的原有调度指定凭据来源。
- 填写格式：all（默认）、native、ai-ide、aidaka。

### `AI_IDE_SERVICES`

- 必填：否
- 敏感：否
- 获取或设置：保留原 AI IDE 产品筛选。
- 填写格式：逗号分隔，含 qoder 代表选中。

### `AI_CHECKIN_SERVICES`

- 必填：否
- 敏感：否
- 获取或设置：保留旧 AI 签到的产品筛选。
- 填写格式：逗号分隔，含 qoder 代表选中。

### `CHECKIN_REFRESH`

- 必填：否
- 敏感：否
- 获取或设置：保留旧 AI IDE 续期授权。
- 填写格式：1 与本人私有 CHECKIN_STATE_FILE 一起启用续期。

### `CHECKIN_STATE_FILE`

- 必填：否
- 敏感：否
- 获取或设置：原 AI IDE 的本人私有缓存。
- 填写格式：当前用户所有、0600 的文件。

### `CHECKIN_REFRESH_STATE`

- 必填：否
- 敏感：否
- 获取或设置：原旧 AI 签到的本人私有缓存。
- 填写格式：当前用户所有、0600 的文件，沿用启用续期选项。

### `CHECKIN_HTTP_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：保留原 AI IDE 接口超时设置。
- 填写格式：单次请求超时 1 至 120 秒。

### `CHECKIN_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：保留原 AI IDE 的离线预演。
- 填写格式：1 表示启用，或设置 QODER_DRY_RUN=1。

### `AI_CHECKIN_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：保留原旧 AI 签到的离线预演。
- 填写格式：1 表示启用，或设置 QODER_DRY_RUN=1。

### `AIDAKA_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：保留原 AI 打卡机断网预演。
- 填写格式：1 表示启用，或设置 QODER_DRY_RUN=1。

### `AIDAKA_TIMEOUT_MS`

- 必填：否
- 敏感：否
- 获取或设置：保留原 AI 打卡机网络超时配置。
- 填写格式：1000 至 120000 毫秒。

### `AIDAKA_ACCOUNT_GAP_MS`

- 必填：否
- 敏感：否
- 获取或设置：保留原 AI 打卡机账号分隔延迟。
- 填写格式：0 至 60000 毫秒，默认 1500。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每非空行一个 JSON 账号对象；同账号令牌及设备头放在同一对象，不用 & 或 @ 分隔账号。逐账号独立执行，任一失败均非零退出。规范变量为必填凭据入口，兼容旧变量、显式文件及命令行输入可替代。 可显式追加独立旧双区账号，分别保留各自的领取授权；只合并能够从地区、凭据和运行配置确定一致的账号。 QODER_TOKEN 同样使用每非空行一个账号，可显式追加并独立设置领取授权。

## 验证与兼容性

SHA-256 `abf3958d35d80008543e11acb8acd33e41ce620ad37d4971fb4d204359646477`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/e034e75509550071`。

## 副作用与风险

- 显式启用账号后领取可领活动奖励，可能消耗同设备活动领取资格；额外非 CLAIM_BENEFIT 的中国区 Pro 活动仅在明确打开对应开关后领取
- 必要时或仅刷新模式下刷新令牌，可能使旧刷新令牌轮换失效
- 显式配置私有账号文件时将轮换后的令牌原子写回该文件
- 通知启用且非预演时向青龙通知渠道及配置的账号或全局渠道投递脱敏汇总
- 显式启用的中国区 PAT 账号向官方兑换短期任务令牌，随后领取有效活动奖励；短期令牌仅存内存
- 显式设置 QODER_LOG_FILE 且非预演时追加脱敏 JSON 行日志
- 显式设置 QODER_CHECKIN_DIR 或 QODER_CHECKIN_LOG_DIR 时写入脱敏统计文件
- 启用本人私有缓存的旧 AI IDE 会话和 AI 打卡机的显式私有账号文件续期后原子更新对应的账号记录。

## 许可证与来源

上游 `wallechfox/qoder-checkin` / `qoder-checkin-金山云文档/Qoder签到-金山文档AirScript.js` / `19ab6365c1f0759bb424a3d69e7de8dca89bf75d`。
