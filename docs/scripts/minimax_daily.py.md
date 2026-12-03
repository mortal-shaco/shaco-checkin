# MiniMax Code 每日签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/minimax_daily.py`
- 青龙命令：`python3 scripts/minimax_daily.py`
- 建议 Cron：`45 10 * * *`
- 发布哈希：`db5dfd7286c4b34841acfed3463a19c7f932adc21231392f223b614a4712d521`
- 许可证：`MIT`

## 脚本功能

- 支持 MiniMax Code 国内版与国际版，保留签名请求、OAuth 访问令牌、旧版 JWT 和已发布的账号配置。
- 兼容同一签到网关的 Bearer 请求、旧版令牌变量、逐账号地区、时区和可选本地备注。
- 先查七日签到面板，再自动领取当日可用积分。识别已签到、不可领及领取回执，展示确认的积分和可计算的连签天数。
- 使用 status 命令只查询签到状态。签名模式保留账号资料查询，显示接口提供的公开账号身份。
- 支持换行多账号、完全断网预演、脱敏时间轴和结构化任务汇总。
- 同时支持旧国内网页账号和规范账号。保留网页端原始凭据、备用标识和逐行设备字段，按国内固定站点查询面板和领取，回执展示已确认的积分、连签天数及可用的过期时间。
- 显式使用单账号凭据文件时可选择续期。续期失败后，用可用凭据尝试完成后续步骤并报告失败，遇服务拦截或验证挑战时停止该账号请求。
- 规范入口默认调度为 45 10 * * *。可用 --legacy-only 为旧国内账号沿用 1 2 * * *，同时给规范定时加 --canonical-only。明确启用随机时段时可在窗口起点启动，默认北京时间 00:30 至 02:00，支持跨午夜。同一国内账号只配置在一个调度组。
- 旧 scripts/task_7b47bad6.js 每天北京时间 09:27 的任务并入 scripts/minimax_daily.py 每天 10:45 的任务。保留旧账号变量，订阅更新后移除旧定时，避免同一账号并行签到。

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `MINIMAX_ACCESS_TOKEN`

- 必填：是（也可设置 `MINIMAX_CODE_TOKEN`、`MINIMAX_MCODE_TOKEN`、`MINIMAX_ACCOUNTS`、`MINIMAX_TOKEN_FILE`）
- 敏感：是
- 获取或设置：登录对应站点的 MiniMax Code 桌面端，在用户目录下的 .minimax/auth/<构建环境>/<地区>/mcode-public/auth.json 中找到 records 内自己的 OAuth 记录。构建环境通常为 prod，国内版地区为 cn，国际版地区为 en。手动复制 accessToken 到青龙敏感环境变量。旧版客户端可填写自己的有效 JWT。令牌过期后重新登录并更新。 若只运行旧国内网页账号，可改用 MINIMAX_ACCOUNTS 或显式配置 MINIMAX_TOKEN_FILE。
- 填写格式：每个非空行一个账号。默认裸令牌或「用户ID|访问令牌」使用签名接口，「cn|访问令牌」「en|访问令牌」或一行 JSON 使用 Bearer 接口。签名模式支持 mmoat_ 开头的 OAuth 令牌和旧版三段 JWT。只按第一个竖线分隔，令牌本身含竖线时使用明确的前缀。签名用户 ID 恰为 cn 或 en 时，将 MINIMAX_SIGNIN_TRANSPORT 设为 signed。

### 可选参数

### `MINIMAX_CODE_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：旧版 Bearer 账号兼容变量。访问令牌获取方式与 MINIMAX_ACCESS_TOKEN 相同。已配置的不同账号可与规范变量中的账号同时运行。
- 填写格式：每个非空行一个账号。可填写裸令牌、「cn|访问令牌」、「en|访问令牌」，或包含 region、accessToken 及可选 timezone、label 的单行 JSON。只按第一个竖线分隔。以井号开头的行作为备注忽略。

### `MINIMAX_MCODE_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：旧版 Bearer 账号兼容别名。当 MINIMAX_CODE_TOKEN 为空时读取。访问令牌获取方式与规范变量相同。
- 填写格式：每个非空行一个账号。可填写裸令牌、「cn|访问令牌」、「en|访问令牌」，或包含 region、accessToken 及可选 timezone、label 的单行 JSON。只按第一个竖线分隔。以井号开头的行作为备注忽略。

### `MINIMAX_SIGNIN_TRANSPORT`

- 必填：否
- 敏感：否
- 获取或设置：通常保留默认自动识别。同一账号行可按需要用签名模式或 Bearer 模式解释，两个旧版变量始终使用 Bearer 接口。
- 填写格式：auto 为默认，按规范变量每行的格式识别。signed 将规范变量解释为签名格式，bearer 将其解释为 Bearer 格式。

### `MINIMAX_SITE`

- 必填：否
- 敏感：否
- 获取或设置：根据 MiniMax Code 客户端的登录地区选择签名账号使用的站点。同次运行的签名账号使用同一站点。 旧网页账号固定使用国内站。
- 填写格式：国内版填 cn，默认使用国内版。国际版填 global，兼容 intl、international、en、io。

### `MINIMAX_REAL_USER_ID`

- 必填：否
- 敏感：是
- 获取或设置：单账号签名模式可兼容旧配置中的 user.realUserID。多账号请将对应用户 ID 与令牌放在同一行。省略时尝试从账号资料接口获取。
- 填写格式：用户 ID 使用字母、数字、连字符或下划线。逐行显式配置优先。

### `MINIMAX_DESKTOP_VERSION`

- 必填：否
- 敏感：否
- 获取或设置：在桌面客户端的关于页面查看版本。通常沿用默认版本。
- 填写格式：使用点分数字版本，默认 3.1.6。

### `MINIMAX_CODE_REGION`

- 必填：否
- 敏感：否
- 获取或设置：设置 Bearer 账号未在账号行指定地区时使用的地区。
- 填写格式：国内版填写 cn，国际版填写 en，默认 cn。

### `MINIMAX_CODE_TIMEZONE`

- 必填：否
- 敏感：否
- 获取或设置：按签到活动时区设置 Bearer 账号的默认时区。账号行 JSON 中可单独设置 timezone。
- 填写格式：填写 IANA 时区名，例如 Asia/Shanghai。默认使用可识别的运行环境时区，缺省时使用 Asia/Shanghai。

### `MINIMAX_CODE_TIMEOUT_MS`

- 必填：否
- 敏感：否
- 获取或设置：需要调整 Bearer 接口单次请求的等待时间时设置。签名模式沿用 20 秒超时，不受此变量影响。
- 填写格式：填写 1000 至 120000 的整数毫秒，缺省或无效时使用 20000。

### `MINIMAX_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：在青龙环境变量中开启，检查站点、凭据格式和账号拆分。
- 填写格式：填 1、true、yes 或 on 开启断网预演，默认关闭。

### `MINIMAX_CODE_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：旧版断网预演兼容开关。与 MINIMAX_DRY_RUN 任一开启即进入断网预演。
- 填写格式：填写 1、true、yes 或 on 开启，填写 0、false、no 或 off 关闭。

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
- 获取或设置：仅当青龙通知组件安装在自定义位置时，填写组件所在目录。
- 填写格式：填写包含 notify.py 或 sendNotify.js 的目录路径。

### `MINIMAX_ACCOUNTS`

- 必填：否
- 敏感：是
- 获取或设置：登录本人 MiniMax 国内站网页。打开浏览器开发者工具的网络面板并刷新，找到发往 agent.minimax.cn 的 /v1/api/user/info 或签到请求，从请求头复制 token 的值。如果要手动配置备用账号标识，从同一账号的账号信息响应读取 data.userInfo.realUserID。需要设备参数时，从同一请求的查询参数复制 uuid 和 device_id。在青龙环境变量中保存，不要分享请求或响应。
- 填写格式：每个非空行填写一个账号。默认只填原始 token。需要备用标识时填 realUserID|原始 token。也可在竖线前填只含 user_id、uuid、device_id 的单行 JSON 对象。脚本只在首个竖线处拆分。

### `MINIMAX_TOKEN_FILE`

- 必填：否
- 敏感：是
- 获取或设置：沿用旧版 token.txt 时，将该文件保存在青龙可读的受保护位置，并填写其路径。只在 MINIMAX_ACCOUNTS 没有配置内容时读取此文件。文件内容按 MINIMAX_ACCOUNTS 的方式获取。
- 填写格式：填写文件路径，文件中只有一个账号的原始凭据。启用续期时使用常规文件，其所在目录须可写，凭据文件和配置文件须分开存放。

### `MINIMAX_CONFIG_FILE`

- 必填：否
- 敏感：是
- 获取或设置：沿用旧版 config.json 时显式填入其路径。设备参数和备用账号标识按 MINIMAX_ACCOUNTS 的说明从本人请求获取。多个账号的专属字段分别填写在各账号行中。
- 填写格式：JSON 文件路径。单账号可读取 user_id、uuid、device_id，所有账号可读取 timezone_offset 秒数。随机窗口可读取 timezone、sign_window_start、sign_window_end。host 如设置须为 agent.minimax.cn。

### `MINIMAX_RENEW_TOKEN`

- 必填：否
- 敏感：否
- 获取或设置：使用 MINIMAX_TOKEN_FILE 且希望自动续期并安全写回同一文件时设为 1。仅作用于旧国内账号，旧版仅查询开关须关闭。
- 填写格式：布尔开关，1 开启，0 关闭。默认关闭。

### `MINIMAX_STATUS_ONLY`

- 必填：否
- 敏感：否
- 获取或设置：设为 1 时旧国内网页账号只查询，规范账号仍按原命令执行。把命令设为 status 可让所选各类账号都只查询，并关闭续期。
- 填写格式：布尔开关，1 仅查询，0 按已验证的面板状态签到。默认关闭。

### `MINIMAX_RANDOM_WINDOW`

- 必填：否
- 敏感：否
- 获取或设置：要在旧版窗口内随机执行旧国内网页账号时设置。规范账号按启动时刻执行。若在青龙单独调度旧账号，可为同一脚本加 --legacy-only 并把 Cron 设在窗口起点。
- 填写格式：布尔开关，1 开启，0 关闭。默认关闭。开启时默认北京时间 00:30 至 02:00，可通过旧版配置自定义窗口并支持跨午夜。窗口外启动会立即执行。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空账号行代表一个账号。规范账号先读取首个有值的 Bearer 兼容变量，再读取 MINIMAX_ACCESS_TOKEN；旧账号读取 MINIMAX_ACCOUNTS，留空时可显式指定单账号文件。同地区同一完整令牌只执行一次；相容时优先规范组，账号标识、传输或显式动作发生冲突时停止处理该会话。不同地区各自执行，凭据字段各自独立。任一账号失败时整体返回非零退出码。

## 验证与兼容性

SHA-256 `db5dfd7286c4b34841acfed3463a19c7f932adc21231392f223b614a4712d521`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/9edd1c7fd0a8f1fa`。

## 副作用与风险

- 正式自动签到时，向 MiniMax 提交当日签到积分领取，更新对应账号的签到记录和积分。
- 旧版单账号显式启用续期时，向国内站提交凭据续期请求，使用同目录锁文件协调，并原子写回指定的凭据文件。
- 真实运行且符合青龙通知开关与名单时，向已配置渠道发送一次脱敏汇总。

## 许可证与来源

上游 `L0NE-6/MiniMax-Daily` / `minimax_daily.py` / `3aaf090123ea433fe1794a40c5aff47ead750738`。
