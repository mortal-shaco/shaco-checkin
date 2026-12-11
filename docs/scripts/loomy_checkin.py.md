# Loomy 每日积分签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/loomy_checkin.py`
- 青龙命令：`python3 scripts/loomy_checkin.py`
- 建议 Cron：`41 8 * * *`
- 发布哈希：`acd0cffbf3fd845784e9ffac3f8a6018fa9218efe977433ef51c4ce7c23f004b`
- 许可证：`MIT`

## 脚本功能

- 多账号每日积分 first-login 幂等签到
- 按账号隔离的本地日期标记避免同日重复请求
- 断网预演与正式执行分离
- 调用前须显式确认非官方 API 风险
- 脱敏结构化日志、TASK_SUMMARY 与可选青龙通知

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `LOOMY_TOKENS`

- 必填：是
- 敏感：是
- 获取或设置：在官方 Loomy 客户端登录后，通过本人授权的开发者工具或抓包查看发往 loomyad.xunfei.cn 的请求，复制请求头 token 或 Authorization Bearer 后的 session 字符串。每个非空行一个账号，可选「备注|session」格式，仅在第一个竖线处分割。
- 填写格式：每行一个 session；可选备注|session
- 迁移别名
  - `LOOMY_SESSION`：与 LOOMY_TOKENS 相同；支持单行或多行 session，用于从旧变量迁移。 格式：与 LOOMY_TOKENS 相同

### 可选参数

### `LOOMY_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：设为 1 启用完全断网预演：不发起 HTTP、不写本地签到标记、不调用通知组件；用于基础核验与本地自检。
- 填写格式：1/true/yes/on 启用；其余值不启用。

### `LOOMY_SESSION_FILE`

- 必填：否
- 敏感：否
- 获取或设置：当未设置 LOOMY_TOKENS/LOOMY_SESSION 时，可指向本机 auth-session.json；文件 JSON 中需含 session/token 等字段。青龙环境通常应使用 LOOMY_TOKENS。
- 填写格式：可读 JSON 会话文件的绝对或相对路径

### `LOOMY_ACCEPT_UNOFFICIAL_API`

- 必填：否
- 敏感：否
- 获取或设置：正式执行前须设为 1，表示已知 daily first-login 接口非官方公开 API 并自愿调用。
- 填写格式：1/true/yes/on 启用

### `LOOMY_FORCE`

- 必填：否
- 敏感：否
- 获取或设置：设为 1 可忽略同日本地成功标记并再次请求。
- 填写格式：1/true/yes/on 启用

### `LOOMY_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：可选，覆盖 HTTP 超时秒数，默认 15，范围 1–120。
- 填写格式：正数秒

### `LOOMY_CHECKIN_STATE_DIR`

- 必填：否
- 敏感：否
- 获取或设置：可选，自定义仅存日期的本地幂等标记目录。
- 填写格式：目录路径

### `LOOMY_USE_LOCAL_SESSION`

- 必填：否
- 敏感：否
- 获取或设置：设为 1 时在未配置环境变量 session 时尝试读取官方客户端默认会话路径。
- 填写格式：1/true/yes/on 启用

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
- 获取或设置：青龙 notify.py 所在目录，用于 QLAPI 不可用时的推送。
- 填写格式：目录路径

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

在 LOOMY_TOKENS（或迁移别名 LOOMY_SESSION）中每行一个账号 session；备注与 session 仅在第一个 | 处分割。

## 验证与兼容性

SHA-256 `acd0cffbf3fd845784e9ffac3f8a6018fa9218efe977433ef51c4ce7c23f004b`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/9b833f879ad7f2eb`。

## 副作用与风险

- 调用 Loomy 非官方 daily first-login 接口领取或刷新每日积分（自然日幂等）
- 在本地写入仅含日期的签到成功标记（断网预演不写）

## 许可证与来源

上游 `weiguang1017/loomy-daily-checkin` / `scripts/loomy_checkin.py` / `88df0cb23f95d664714fd941e5747da1f570af12`。
