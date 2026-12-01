# OfficeAce 果办每日奖励

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/officeace_daily.py`
- 青龙命令：`python3 scripts/officeace_daily.py`
- 建议 Cron：`57 0 * * *`
- 发布哈希：`6216f70b4d36af3d69b68423742926a39e8088fbf5e39e14c8ee86baa1ae7eb6`
- 许可证：`MIT`

## 脚本功能

- 默认使用 V11-HMAC-SHA256 接口领取每日签到奖励和一次性新人礼，支持配置幂等重试次数。
- 独立读取领取前后账面数据，按活动计算新增积分并展示奖励额度。
- 使用 --query 只读查询奖励额度，使用 --only 序号运行指定账号。
- 支持换行多账号和五个兼容单账号变量，检查配套凭据、网关地址、业务响应和积分字段。
- 在离线预演中验证配置、签名和执行计划，独立处理账号，任一账号失败时非零退出。
- 输出带时间戳的阶段日志、官方非敏感身份、匿名账号统计及 TASK_SUMMARY。
- 集中生成脱敏结果通知，优先走青龙面板配置，兼容企业微信和 PushPlus。通知失败时保留业务退出码。

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `OFFICEACE_TOKENS`

- 必填：是
- 敏感：是
- 获取或设置：登录自己的果办客户端或控制台，从已授权的临时凭据签发结果取得同一账号的 AK、SK 和 security_token，再核对控制面请求的 X-Project-ID 和 HTTPS 网关地址。临时凭据据上游说明约两小时有效，请运行前刷新。桌面 models.json 的 Basic 凭据仅用于模型网关。
- 填写格式：每个非空行填写同一账号的五个非空字段 AK|SK|security_token|project_id|base_url。兼容最前面的备注字段。网关使用 HTTPS 根地址或 /v2，账号之间以换行分隔。

### 可选参数

### `OFFICEACE_AK`

- 必填：否
- 敏感：是
- 获取或设置：登录自己的果办客户端或控制台，从已授权的临时凭据签发结果取得同一账号的 AK、SK 和 security_token，再核对控制面请求的 X-Project-ID 和 HTTPS 网关地址。临时凭据据上游说明约两小时有效，请运行前刷新。桌面 models.json 的 Basic 凭据仅用于模型网关。 OFFICEACE_TOKENS 为空时同时填写全部五个兼容单账号变量。
- 填写格式：临时 AK

### `OFFICEACE_SK`

- 必填：否
- 敏感：是
- 获取或设置：登录自己的果办客户端或控制台，从已授权的临时凭据签发结果取得同一账号的 AK、SK 和 security_token，再核对控制面请求的 X-Project-ID 和 HTTPS 网关地址。临时凭据据上游说明约两小时有效，请运行前刷新。桌面 models.json 的 Basic 凭据仅用于模型网关。 OFFICEACE_TOKENS 为空时同时填写全部五个兼容单账号变量。
- 填写格式：临时 SK

### `OFFICEACE_STS`

- 必填：否
- 敏感：是
- 获取或设置：登录自己的果办客户端或控制台，从已授权的临时凭据签发结果取得同一账号的 AK、SK 和 security_token，再核对控制面请求的 X-Project-ID 和 HTTPS 网关地址。临时凭据据上游说明约两小时有效，请运行前刷新。桌面 models.json 的 Basic 凭据仅用于模型网关。 OFFICEACE_TOKENS 为空时同时填写全部五个兼容单账号变量。
- 填写格式：临时 security_token

### `OFFICEACE_PROJECT_ID`

- 必填：否
- 敏感：是
- 获取或设置：登录自己的果办客户端或控制台，从已授权的临时凭据签发结果取得同一账号的 AK、SK 和 security_token，再核对控制面请求的 X-Project-ID 和 HTTPS 网关地址。临时凭据据上游说明约两小时有效，请运行前刷新。桌面 models.json 的 Basic 凭据仅用于模型网关。 OFFICEACE_TOKENS 为空时同时填写全部五个兼容单账号变量。
- 填写格式：项目 ID

### `OFFICEACE_BASE_URL`

- 必填：否
- 敏感：是
- 获取或设置：登录自己的果办客户端或控制台，从已授权的临时凭据签发结果取得同一账号的 AK、SK 和 security_token，再核对控制面请求的 X-Project-ID 和 HTTPS 网关地址。临时凭据据上游说明约两小时有效，请运行前刷新。桌面 models.json 的 Basic 凭据仅用于模型网关。 OFFICEACE_TOKENS 为空时同时填写全部五个兼容单账号变量。
- 填写格式：网关地址

### `OFFICEACE_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：开启完全离线预演，不调用业务和通知组件。
- 填写格式：1、true、yes、on 开启，默认关闭

### `OFFICEACE_RETRIES`

- 必填：否
- 敏感：否
- 获取或设置：设置幂等奖励请求在首次失败后的额外重试次数。
- 填写格式：0 到 5 的整数，默认 2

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
- 获取或设置：可选指定青龙 notify.py 所在目录，默认使用标准青龙位置或 notify 模块。
- 填写格式：目录路径

### `NO_NOTIFY`

- 必填：否
- 敏感：否
- 获取或设置：沿用旧版通知关闭开关，优先于青龙全局开关和脚本选择列表。
- 填写格式：1、true、yes、on 关闭全部推送

### `QYWX_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从自己的企业微信群机器人配置获取推送密钥。
- 填写格式：机器人密钥或 webhook 地址，优先于 WECHAT_WEBHOOK

### `WECHAT_WEBHOOK`

- 必填：否
- 敏感：是
- 获取或设置：从自己的企业微信群机器人配置获取 webhook，兼容 QYWX_TOKEN。
- 填写格式：机器人密钥或 webhook 地址

### `PLUSPLUS_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从自己的 PushPlus 管理页面获取推送令牌。
- 填写格式：推送令牌，通过 HTTPS 投递

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号，同行包含全部配套凭据。兼容前置备注但不打印。独立处理账号，任一账号失败整体非零退出；--only 序号可选择账号。

## 验证与兼容性

SHA-256 `6216f70b4d36af3d69b68423742926a39e8088fbf5e39e14c8ee86baa1ae7eb6`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/61204ec3f68839fd`。

## 副作用与风险

- 默认领取每日签到奖励和新人礼，可能增加账号积分。
- 实时任务在通知开启且通知组件或兼容推送已配置时发送脱敏汇总。

## 许可证与来源

上游 `L0NE-6/OfficeAce-Daily` / `officeace_daily.py` / `e26b9207bdf0213bb8de256befa69c923b12c760`。
