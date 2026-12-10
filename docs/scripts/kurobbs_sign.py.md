# 库街区社区与游戏签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/kurobbs_sign.py`
- 青龙命令：`python3 scripts/kurobbs_sign.py`
- 建议 Cron：`16 1 * * *`
- 发布哈希：`d4d2cce13324b43d23f44cbd79c0bb782ec5323b67eaaec3640aae8c90666cb8`
- 许可证：`MIT`

## 脚本功能

- 使用正常登录的本人会话，按官方 UID 和当日动作去重。限流、登录失效或服务验证时停止该账号。
- 兼容库洛币余额、鸣潮和战双角色签到、普通及循环奖励、当日记录回读，以及显式选择的社区互动。
- 默认每天 01:16，执行鸣潮角色签到、社区签到和浏览原任务。所有时间按现有青龙面板时区。
- 原 sudojia_kuro.js 迁至 --mode daily，保留 02:04。原 astrbot_plugin_kuro.py 迁至 --mode forum，保留 07:31。
- 原 kurobbs.py 迁至 --mode all-roles，保留 09:43。原 kurobbs_c0f8e834c99a.py 迁至 --mode rewards，保留 09:55。
- 统一命令为 python3 scripts/kurobbs_sign.py，按需追加模式。可关闭迁移的旧入口，按不同账号或模式保留原计划。
- 断网预演展示账号、模式和各阶段，汇总区分任务与账号，通知与终端共用同一尾句。
- 旧组合在 10:34 运行 python3 scripts/kurobbs_sign.py --mode legacy-combo，各平台读取原 QL_CHECKIN_ACCOUNTS 中自己的对象。
- 旧组合的 kuro 配置保留本人设备、UID 和分别选中的游戏角色补给；独立的社区活动仍按其他模式运行。
- 旧命令 test 对应追加 --verify-only，核对官方会话。共享尾句应用于终端和脱敏通知。
- 可使用 --auth-check 只读核验本人账号，跳过签到、抽奖和其他业务写入。

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `KUROBBS_ACCOUNTS`

- 必填：是（也可设置 `kurobbs` 或 `KURO_ACCOUNTS` 或 `KURO_TOKEN` 或 `TOKEN` 或 `QL_CHECKIN_ACCOUNTS`）
- 敏感：是
- 获取或设置：使用本人从库街区官方 App 或官网正常登录取得的 Token。自带设备字段时填写本人会话的原值。
- 填写格式：每行一个 Token、社区 UID|Token，或 JSON 对象。JSON 可填写 token、uid、devcode、distinct_id、source、version、games。
- 迁移别名
  - `kurobbs`：兼容原鸣潮入口的同一 Token。仅默认模式读取。 格式：一个 Token。
  - `KURO_ACCOUNTS`：旧论坛模式的账号别名。 格式：每行一个 Token 或 JSON 对象。
  - `KURO_TOKEN`：旧全角色、日常奖励及论坛模式配置。 格式：每行一个 Token。
  - `TOKEN`：旧奖励专用入口的变量。仅 --mode rewards 读取。 格式：每行一个 Token。

### 可选参数

### `kuro_uid`

- 必填：否
- 敏感：否
- 获取或设置：与历史 kurobbs 配对的本人社区 UID。
- 填写格式：纯数字，可留空由官方身份接口确认。

### `QL_CHECKIN_ACCOUNTS`

- 必填：否
- 敏感：是
- 获取或设置：旧多应用组合的配置。仅 --mode legacy-combo 读取 kuro 条目和原游戏选择。
- 填写格式：每行一个原有 JSON 账号对象，保留 token、user_id、devcode、distinct_id 和 games。

### `KUROBBS_TASKS`

- 必填：否
- 敏感：否
- 获取或设置：限制任务范围。
- 填写格式：all 默认；community 仅社区；checkin 仅角色签到。

### `KUROBBS_LIKE`

- 必填：否
- 敏感：否
- 获取或设置：允许写入当前未点赞帖子。
- 填写格式：1 开启，默认关闭。

### `KUROBBS_SHARE`

- 必填：否
- 敏感：否
- 获取或设置：允许提交任务分享进度。
- 填写格式：1 开启，默认关闭。

### `KURO_ENABLE_FORUM_TASKS`

- 必填：否
- 敏感：否
- 获取或设置：兼容旧论坛的浏览、点赞和分享开关。
- 填写格式：1 开启，默认关闭。

### `KURO_ENABLE_WUWA`

- 必填：否
- 敏感：否
- 获取或设置：兼容旧论坛模式的任务开关。
- 填写格式：1 默认开启，0 关闭。

### `KURO_ENABLE_PGR`

- 必填：否
- 敏感：否
- 获取或设置：兼容旧论坛模式的任务开关。
- 填写格式：1 默认开启，0 关闭。

### `KURO_ENABLE_FORUM_SIGN`

- 必填：否
- 敏感：否
- 获取或设置：兼容旧论坛模式的任务开关。
- 填写格式：1 默认开启，0 关闭。

### `KURO_TYPE`

- 必填：否
- 敏感：否
- 获取或设置：兼容旧人工添加账号选项。
- 填写格式：sign 或 add_account。后者须在人工终端运行。

### `KURO_DEVICE_CODE`

- 必填：否
- 敏感：是
- 获取或设置：人工短信登录时使用本人实际设备字段。
- 填写格式：正常登录所用的 devCode，不填写时可用已登录 Token。

### `KUROBBS_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：统一断网预演开关。
- 填写格式：1 开启。
- 迁移别名
  - `KURO_DRY_RUN`：兼容历史断网预演值。 格式：1 开启。
  - `QL_CHECKIN_DRY_RUN`：沿用旧组合模式的断网开关。 格式：1 开启。

### `KUROBBS_STATE_DIR`

- 必填：否
- 敏感：否
- 获取或设置：调整签到状态目录。
- 填写格式：绝对路径，默认使用青龙 config 下 kurobbs-state；仅保存不含凭据的当日执行状态。

### `QINGLONG_NOTIFY`

- 必填：否
- 敏感：否
- 获取或设置：青龙通知总开关，仅对上架脚本有效。显式设置后覆盖脚本选择列表。
- 填写格式：留空或 auto 按默认和选择列表；1、true、yes、on 开启全部上架脚本；0、false、no、off 关闭全部。

### `QINGLONG_NOTIFY_DIR`

- 必填：否
- 敏感：否
- 获取或设置：可选：青龙现有 notify.py 所在目录；未配置时尝试导入 notify 和青龙标准目录，不需私人仓库。
- 填写格式：通知模块目录路径

### `BARK_SERVER_URL`

- 必填：否
- 敏感：否
- 获取或设置：旧奖励模式的 Bark HTTPS 服务地址。
- 填写格式：HTTPS URL。

### `BARK_DEVICE_KEY`

- 必填：否
- 敏感：是
- 获取或设置：旧奖励模式的本人 Bark 通知设备密钥。
- 填写格式：完整设备密钥。

### `SERVER3_SEND_KEY`

- 必填：否
- 敏感：是
- 获取或设置：旧奖励模式的 Server酱3 通知密钥。
- 填写格式：完整 SendKey，可选依赖 serverchan-sdk。

### `QINGLONG_NOTIFY_SCRIPTS`

- 必填：否
- 敏感：否
- 获取或设置：可选脚本选择列表；设置后仅允许匹配的上架脚本推送。
- 填写格式：用逗号、空格、分号或换行分隔 catalog ID、scripts/相对路径、文件名或文件名通配符；* 匹配全部上架脚本，空值关闭全部。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每行一个账号；兼容旧变量；相同社区身份按动作去重。

## 验证与兼容性

SHA-256 `d4d2cce13324b43d23f44cbd79c0bb782ec5323b67eaaec3640aae8c90666cb8`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/7f6af4cafcff2aaf`。

## 副作用与风险

- 正式模式按选择写入社区签到和官方角色签到。
- 显式启用的点赞或分享模式可写入社区任务进度。
- 人工添加账号才可发送本人登录短信或写入权限为 0600 的本地账号文件。
- 按照原开关和已上架任务选择向青龙或奖励模式的兼容渠道发送脱敏通知。

## 许可证与来源

作者自有来源 `candidates/7f6af4cafcff2aaf/kurobbs_sign.py`。
