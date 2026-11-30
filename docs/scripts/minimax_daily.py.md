# MiniMax Code 每日签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/minimax_daily.py`
- 青龙命令：`python3 scripts/minimax_daily.py`
- 建议 Cron：`45 10 * * *`
- 发布哈希：`8b8c48d00c828033205cd37ff584d3c54b2c19c2279613a66ba4ff7496219e65`
- 许可证：`MIT`

## 脚本功能

- 支持 MiniMax Code 国内版与国际版，保留签名请求、OAuth 访问令牌、旧版 JWT 和已发布的账号配置。
- 兼容同一签到网关的 Bearer 请求、旧版令牌变量、逐账号地区、时区和可选本地备注。
- 先查七日签到面板，再自动领取当日可用积分。识别已签到、不可领及领取回执，展示确认的积分和可计算的连签天数。
- 使用 status 命令只查询签到状态。签名模式保留账号资料查询，显示接口提供的公开账号身份。
- 支持换行多账号、完全断网预演、脱敏时间轴和结构化任务汇总。
- 旧 scripts/task_7b47bad6.js 每天北京时间 09:27 的任务并入 scripts/minimax_daily.py 每天 10:45 的任务。保留旧账号变量，订阅更新后移除旧定时，避免同一账号并行签到。

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `MINIMAX_ACCESS_TOKEN`

- 必填：是（也可设置 `MINIMAX_CODE_TOKEN`、`MINIMAX_MCODE_TOKEN`）
- 敏感：是
- 获取或设置：登录对应站点的 MiniMax Code 桌面端，在用户目录下的 .minimax/auth/<构建环境>/<地区>/mcode-public/auth.json 中找到 records 内自己的 OAuth 记录。构建环境通常为 prod，国内版地区为 cn，国际版地区为 en。手动复制 accessToken 到青龙敏感环境变量。旧版客户端可填写自己的有效 JWT。令牌过期后重新登录并更新。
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
- 获取或设置：根据 MiniMax Code 客户端的登录地区选择签名账号使用的站点。同次运行的签名账号使用同一站点。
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
- 填写格式：设为 1 开启断网预演，默认关闭。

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

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空账号行代表一个独立账号。签名账号使用同一站点，可在令牌前填写配套用户 ID。Bearer 账号可逐行配置地区和时区。先读取首个有值的旧版别名，再读取规范变量，只合并站点和完整令牌均相同的账号。任一账号失败时整体返回非零退出码。

## 验证与兼容性

SHA-256 `8b8c48d00c828033205cd37ff584d3c54b2c19c2279613a66ba4ff7496219e65`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/9edd1c7fd0a8f1fa`。

## 副作用与风险

- 正式自动签到时，向 MiniMax 提交当日签到积分领取，更新对应账号的签到记录和积分。
- 启用青龙通知时，向已配置的通知渠道发送脱敏运行摘要。

## 许可证与来源

上游 `L0NE-6/MiniMax-Daily` / `minimax_daily.py` / `3aaf090123ea433fe1794a40c5aff47ead750738`。
