# CordCloud 每日签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/action.py`
- 青龙命令：`python3 scripts/action.py`
- 建议 Cron：`38 8 * * *`
- 发布哈希：`16d42a519be9d8e0a75b0247f9c5701d48ad40fe3ce385bf184cf1365d84b90d`
- 许可证：`MIT`

## 脚本功能

- 按账号检查已完成网页验证的 Cookie 会话，会话失效时使用同账号配置的邮箱和密码尝试登录。
- 支持传统账号格式、兼容单账号凭据、可选 TOTP 和传统配置的多站点回退。
- 依据平台业务结果确认每日签到或今日已签到，识别未知业务结果为失败。
- 查询今日已用、过去已用与剩余流量，传统账号保留流量验证，JSON 账号在站点提供数据时展示流量。
- 按账号和阶段输出脱敏时间轴与任务汇总，保留可机读统计字段，并在官方响应提供可展示身份时显示。
- 提供断网预演及按开关和名单投递的青龙汇总通知。

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `CORDCLOUD_ACCOUNTS`

- 必填：是（也可同时设置 （`CORDCLOUD_EMAIL` 或 `CC_EMAIL`） 和 （`CORDCLOUD_PASSWD` 或 `CC_PASSWD`））
- 敏感：是
- 获取或设置：使用本人 CordCloud 登录邮箱和密码。启用 TOTP 时，从站点安全设置的两步验证绑定流程获取 Base32 密钥。使用 Cookie 时，先在本人账号对应的官方 HTTPS 站点登录并完成站点要求的验证，再从浏览器开发者工具网络面板的 /user 请求头复制完整 Cookie 值。会话失效且站点要求额外验证时，在网页重新验证并更新 Cookie。通过青龙私有环境变量保存凭据。也可使用兼容的单账号环境变量。
- 填写格式：每个非空行一个账号，支持邮箱|密码、邮箱|密码||TOTP密钥和 JSON 对象，允许混用。传统格式在首个 | 分隔邮箱，密码中的后续单个 | 保留，|| 引入密钥。JSON 字段 cookie 为完整 Cookie 请求头值，或成对填写 email 和 password，可同时填写这三项以便会话失效后尝试密码登录。可选 secret 为与邮箱密码配套的 Base32 TOTP 密钥。可选 baseUrl 默认为 https://cordc.net，填写该账号对应的 HTTPS 站点根地址。可选 loginPath 默认为 /auth/login，填写同站点的绝对路径。JSON 中的引号和反斜杠按 JSON 规则转义，Cookie 中的 = 和 ;、密码中的 & 和 @ 按原值填写。

### 可选参数

### `CORDCLOUD_EMAIL`

- 必填：否
- 敏感：是
- 获取或设置：使用本人 CordCloud 登录邮箱。未配置 CORDCLOUD_ACCOUNTS 时，与 CORDCLOUD_PASSWD 一起提供单账号凭据。兼容别名 CC_EMAIL。
- 填写格式：单个邮箱地址，且不含 |
- 迁移别名
  - `CC_EMAIL`：上游单账号配置的兼容别名，使用本人 CordCloud 登录邮箱。优先读取 CORDCLOUD_EMAIL。 格式：单个邮箱地址，且不含 |

### `CORDCLOUD_PASSWD`

- 必填：否
- 敏感：是
- 获取或设置：使用本人 CordCloud 登录密码，与 CORDCLOUD_EMAIL 一起填写。兼容别名 CC_PASSWD。
- 填写格式：登录密码，可含 |
- 迁移别名
  - `CC_PASSWD`：上游单账号配置的兼容别名，使用本人 CordCloud 登录密码。优先读取 CORDCLOUD_PASSWD。 格式：登录密码，可含 |

### `CORDCLOUD_SECRET`

- 必填：否
- 敏感：是
- 获取或设置：兼容单账号模式启用 TOTP 时使用，从 CordCloud 安全设置的两步验证绑定流程获取。兼容别名 CC_SECRET。
- 填写格式：Base32 密钥，允许空格
- 迁移别名
  - `CC_SECRET`：上游单账号配置的兼容别名，从 CordCloud 安全设置的两步验证绑定流程获取。优先读取 CORDCLOUD_SECRET。 格式：Base32 密钥，允许空格

### `CORDCLOUD_HOST`

- 必填：否
- 敏感：否
- 获取或设置：为传统账号行或兼容单账号模式填写经确认的 CordCloud 官方主机名。默认依次使用 cordcloud.us、cordcloud.one、cordcloud.biz、c-cloud.xyz。JSON 账号在对应行用 baseUrl 指定站点。
- 填写格式：用逗号分隔主机名，例如 cordcloud.us,cordcloud.one

### `CORDCLOUD_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：网络较慢时可按需增加单次请求超时。
- 填写格式：5 到 60 秒，支持整数和小数，默认 15 秒

### `CORDCLOUD_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：在青龙环境变量中设为 1，可完全断网验证账号配置。
- 填写格式：1、true、yes、on 启用，0、false、no、off 关闭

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
- 获取或设置：青龙通知模块位于自定义目录时，填写管理员配置的 notify.py 或 sendNotify.js 所在目录。
- 填写格式：本地目录绝对路径

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

CORDCLOUD_ACCOUNTS 中每个非空、非注释行对应一个独立账号。账号的 Cookie、邮箱、密码和可选 TOTP 密钥放在同一 JSON 对象内。各账号独立处理并使用各自的内存会话，单个账号失败后继续处理其余账号，任一账号失败时整体非零退出。

## 验证与兼容性

SHA-256 `16d42a519be9d8e0a75b0247f9c5701d48ad40fe3ce385bf184cf1365d84b90d`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/acd4b880b9d34d61`。

## 副作用与风险

- 正式模式可能通过密码登录建立账号会话，会话保存在本次运行的内存中。
- 正式模式提交每日签到，成功后可能增加 CordCloud 账户流量。
- 正式模式启用通知且适配器可用时，向青龙已配置的渠道投递一次脱敏汇总。

## 许可证与来源

上游 `yanglbme/cordcloud-action` / `app/action.py` / `16b0b61483ac99124b6ea1ced39b4b16d7139a8d`。
