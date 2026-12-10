# QuWork 每日奖励

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/quwork_daily.py`
- 青龙命令：`python3 scripts/quwork_daily.py`
- 建议 Cron：`13 11 * * *`
- 发布哈希：`b05a114d4c4ac057f34dab4d3e263046a03e2e883547432130567d12fb35496a`
- 许可证：`MIT`

## 脚本功能

- 查询每日奖励是否已领取、是否可领取、积分和连续天数
- 领取每日奖励并核对同一奖励周期的官方状态
- 按周期保护重复领取，保留结果不明的记录供下次回查
- 登录失效后续期并继续查询，兼容旧版账号配置
- 手机号码和凭据脱敏，展示官方返回的可公开账号身份
- 断网预演、多账号统计和青龙通知

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `QUWORK_ACCOUNTS`

- 必填：是（也可设置 `QUWORK_ACCESS_TOKEN`）
- 敏感：是
- 获取或设置：在自己的设备登录 QuWork 官方客户端。使用本地 SQLite 查看工具以只读模式打开 qurwork-desktop.sqlite，查看 auth_session 表中 id=1 且 schema_version=2 的 session_json，从中提取 accessToken、access_token 或 token。Windows 的数据库通常位于 %APPDATA%/qurwork-desktop/，macOS 位于 ~/Library/Application Support/qurwork-desktop/，Linux 位于 $XDG_CONFIG_HOME/qurwork-desktop/ 或 ~/.config/qurwork-desktop/。仅将访问凭据填入青龙环境变量，避免复制整个会话或其中的模型密钥。
- 填写格式：每个非空行填写一个账号的访问凭据，可带 Bearer 前缀。需要按账号指定代理时，每行可填一个含 accessToken 和 proxy 的 JSON 对象。兼容旧版会话对象、账号数组或含 accounts 的导出对象。优先使用此变量。只有此变量未设置或只含空白时，才读取旧版 QUWORK_ACCESS_TOKEN。非空的空账号数组和格式错误的规范变量均会阻止回退。

### 可选参数

### `QUWORK_ACCESS_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：按 QUWORK_ACCOUNTS 的步骤获取 QuWork 访问凭据。此旧变量在 QUWORK_ACCOUNTS 为空时生效。
- 填写格式：每个非空行填写一个访问凭据，可带 Bearer 前缀。旧变量逐行按文本读取。JSON 账号对象、数组和账号专属代理请继续放在 QUWORK_ACCOUNTS。

### `QUWORK_QUERY_ONLY`

- 必填：否
- 敏感：否
- 获取或设置：只需查询奖励状态时设为 1，也可通过脚本参数 --query 启用。
- 填写格式：默认 0，设为 1、true、yes 或 on 时仅查询。凭据失效时仍可续期。

### `QUWORK_PROXY`

- 必填：否
- 敏感：是
- 获取或设置：有代理需求时填入自己控制或信任的代理地址。账号对象中的 proxy 优先。
- 填写格式：一个 HTTP 或 HTTPS 代理地址，可含代理认证信息。

### `QUWORK_STATE_DIR`

- 必填：否
- 敏感：否
- 获取或设置：需要保存在独立位置时，指定青龙任务运行用户独享且可写的持久目录。同一组账号应持续使用同一目录。
- 填写格式：本地目录路径，默认使用脚本所在目录。状态文件包含续期后的访问凭据，权限应为仅当前用户可读写。

### `QUWORK_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：验证变量和运行计划时设为 1，可使用占位凭据。
- 填写格式：默认 0，设为 1、true、yes 或 on 时启用断网预演。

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
- 获取或设置：通知工具位于自定义目录时，指定青龙的 notify.py 或 sendNotify.js 所在目录。
- 填写格式：本地目录路径。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号，账号独立执行。重复的账号或凭据只执行一次。任一账号失败或领取结果待确认时，整体返回非零。

## 验证与兼容性

SHA-256 `b05a114d4c4ac057f34dab4d3e263046a03e2e883547432130567d12fb35496a`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/10eace6dbc68fc46`。

## 副作用与风险

- 领取符合条件的每日奖励，增加账号积分
- 凭据失效时调用 QuWork 登录续期接口，并将新凭据缓存到本地
- 在本地维护以奖励周期为单位的防重记录及文件锁
- 启用青龙通知后发送脱敏任务摘要

## 许可证与来源

上游 `L0NE-6/QuWork-Daily` / `quwork_daily.py` / `507a249294dd694291fa3d300e782ff3aa36cc89`。
