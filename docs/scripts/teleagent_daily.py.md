# 星辰超级智能体 TeleAgent 每日任务

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/teleagent_daily.py`
- 青龙命令：`python3 scripts/teleagent_daily.py`
- 建议 Cron：`12,53 10 * * *`
- 发布哈希：`6508393087fc7dac795ff1fb103c5df8384725e667ab401c8017f40f1b0269e6`
- 许可证：`MIT`

## 脚本功能

- 以同一个规范脚本运行中国电信星辰超级智能体的登录奖励和旧控制台。保留原 10:12 控制台和 10:53 登录奖励，联合定时使用青龙时区。
- 原 12 10 * * * 的旧脚本改为 python3 scripts/teleagent_daily.py --console。原 53 10 * * * 可使用 python3 scripts/teleagent_daily.py --reward；采用两条精确任务时移除联合任务。
- --reward 保留 TELEAGENT_CLAIM，默认只读，也可用原 --query、--status、--claim 以及 --only 按原配置序号选账号。
- 登录奖励使用 TELEAGENT_ACCOUNTS 或旧 TELEAGENT_USER_ID、TELEAGENT_OPERATION_TOKEN、TELEAGENT_OPER_TOKEN。查询当日奖励、领取状态和积分，按用户与会话去重。
- 旧控制台使用独立的 TELEAGENT_TOKEN，按同一会话去重，只对本人确认的 TELEAGENT_CLAIM_PATHS 执行操作；先查询资源与活动，然后处理明确配置的路由，再查询官方资源。
- 控制台只在明确的路由不存在或该方法不支持时尝试下一项。任何风控、验证、限流或未确认的领取回执都停止对应后续写入，验证和限流还会停止后续账号。
- 两个入口使用原有的不同权限和凭据。断网预演和分阶段统计共用通知及终端最后一句，兼容原通知选择名称。

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

当前脚本无需必选参数。

### 可选参数

### `TELEAGENT_ACCOUNTS`

- 必填：否
- 敏感：是
- 获取或设置：登录 TeleAgent 网页，在浏览器开发者工具的网络面板刷新奖励页面，找到 checkDayTask 请求。从请求头读取 userId，从 X-Token 请求头或 operationToken Cookie 字段读取 operationToken。如果同一个请求还带有 operToken Cookie 字段，可一并填写。只复制字段值，凭据到期后重新登录获取。 仅登录奖励使用，控制台独立使用 TELEAGENT_TOKEN。
- 填写格式：每个非空行填写一个账号。用第一个竖线分开自定义备注与单行 JSON 对象，对象内填写字符串字段 userId、operationToken，并可附带 operToken。兼容备注|userId|operationToken 和备注|userId|operationToken|operToken。备注可留空，凭据含竖线时使用 JSON 格式。

### `TELEAGENT_USER_ID`

- 必填：否
- 敏感：是
- 获取或设置：未填写 TELEAGENT_ACCOUNTS 时可使用此单账号兼容参数。从已登录网页的 checkDayTask 请求头读取 userId。
- 填写格式：填写单个 userId 字段值，并同时配置 TELEAGENT_OPERATION_TOKEN。

### `TELEAGENT_OPERATION_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：未填写 TELEAGENT_ACCOUNTS 时可使用此单账号兼容参数。从已登录网页的 checkDayTask 请求头读取 X-Token，或从同一请求的 Cookie 取出 operationToken 的值。
- 填写格式：填写单个 operationToken 字段值，并同时配置 TELEAGENT_USER_ID。

### `TELEAGENT_OPER_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：使用单账号兼容参数时，如果同一请求的 Cookie 包含 operToken，可填写对应字段值。
- 填写格式：填写单个 operToken 字段值，字段不存在时留空。

### `TELEAGENT_BASE_URL`

- 必填：否
- 敏感：否
- 获取或设置：默认使用来源脚本的 TeleAgent 官方接口。自有可信部署需要覆盖时，填写其经确认支持相同接口的地址。
- 填写格式：填写包含接口路径前缀的 HTTPS 地址，省略凭据、查询串和片段。

### `TELEAGENT_CLAIM`

- 必填：否
- 敏感：否
- 获取或设置：青龙定时任务需要领取奖励时手动启用。命令行也可使用 --claim 开启领取，或使用 --query、--status 强制只读查询。
- 填写格式：填写 1 开启领取，填写 0 时仅查询奖励状态与积分。默认 0。

### `TELEAGENT_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：需要离线校验配置和查看执行阶段时手动启用。
- 填写格式：填写 1 启用离线预演，填写 0 执行实际请求。默认 0。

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
- 获取或设置：青龙通知模块位于自定义目录时，填写该目录。
- 填写格式：填写包含 notify.py 或 sendNotify.js 的目录路径。

### `TELEAGENT_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：登录官网，在开发者工具存储中取得 console_token，或从已登录请求的 Authorization 提取裸令牌；不得公开。 10:12 或 --console 必填。
- 填写格式：每个非空行一个账号；不使用 & 或 @ 分隔。

### `TELEAGENT_CLAIM_PATHS`

- 必填：否
- 敏感：否
- 获取或设置：在官网网络面板手动领取积分，确认实际同站 POST 空 JSON 对象请求及成功响应后复制路径；接口需要其他参数时须先适配。
- 填写格式：仅控制台使用。逗号分隔本人官方页面确认的 /console/api/ 领取路径，不含域名、查询、转义或片段。

### `TELEAGENT_API_BASE`

- 必填：否
- 敏感：否
- 获取或设置：通常无需设置；为避免凭据外泄仅支持官方 HTTPS 站点。
- 填写格式：https://agent.teleai.com.cn，可含尾部斜线。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每行一个账号。同一登录奖励账号或控制台会话在各自模式去重，两个模式的会话权限独立。

## 验证与兼容性

SHA-256 `6508393087fc7dac795ff1fb103c5df8384725e667ab401c8017f40f1b0269e6`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/5db8e35e0c0f374a`。

## 副作用与风险

- 登录奖励默认只读，须明确开启领取后才触发业务写入，并回读当日领取状态和到账积分。
- 控制台仅使用本人已有官方 console_token。填写账号及官方当前路径后会执行明确指定的奖励申请，并重新读取资源情况。
- 高风险、验证、限流与路由结果不明确时停止。预演不访问官方、无真实账号请求、不触发请求或通知。

## 许可证与来源

上游 `L0NE-6/TeleAgent-Daily` / `teleagent_daily.py` / `803c4225952f897acb06af94489fa5419a46c434`。
