# TeleAgent 每日登录奖励

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/teleagent_daily.py`
- 青龙命令：`python3 scripts/teleagent_daily.py`
- 建议 Cron：`53 10 * * *`
- 发布哈希：`4f997e3e8d294bc37af0a2e039a827b99d92f0673be1881a4142677a55409266`
- 许可证：`MIT`

## 脚本功能

- 查询当日登录奖励是否开放、是否已领取、待领取积分、累计领取天数与积分余额。
- 显式开启后领取可用的当日登录奖励。领取后回读当日状态，有应到账积分时校验积分余额增加。
- 支持逐行配置多个账号和按序号筛选，兼容原单账号环境变量及竖线格式。
- 接口提供公开账号身份时显示该身份，输出带时间戳的脱敏结果、机器可读总结与青龙通知，支持离线预演。

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `TELEAGENT_ACCOUNTS`

- 必填：是
- 敏感：是
- 获取或设置：登录 TeleAgent 网页，在浏览器开发者工具的网络面板刷新奖励页面，找到 checkDayTask 请求。从请求头读取 userId，从 X-Token 请求头或 operationToken Cookie 字段读取 operationToken。如果同一个请求还带有 operToken Cookie 字段，可一并填写。只复制字段值，凭据到期后重新登录获取。
- 填写格式：每个非空行填写一个账号。用第一个竖线分开自定义备注与单行 JSON 对象，对象内填写字符串字段 userId、operationToken，并可附带 operToken。兼容备注|userId|operationToken 和备注|userId|operationToken|operToken。备注可留空，凭据含竖线时使用 JSON 格式。

### 可选参数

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

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行对应一个账号，备注与该账号的配套凭据填写在同一行。各账号独立处理，任一账号失败时整个进程返回非零。可用 --only 选择原始配置中从 1 开始的账号序号。

## 验证与兼容性

SHA-256 `4f997e3e8d294bc37af0a2e039a827b99d92f0673be1881a4142677a55409266`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/5db8e35e0c0f374a`。

## 副作用与风险

- 显式启用领取且奖励可用时，将今日登录奖励标记为已领取，符合条件时增加账号积分。
- 选中青龙通知且渠道可用时，向已配置渠道发送脱敏任务总结。

## 许可证与来源

上游 `L0NE-6/TeleAgent-Daily` / `teleagent_daily.py` / `803c4225952f897acb06af94489fa5419a46c434`。
