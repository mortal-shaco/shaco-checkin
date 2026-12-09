# WPS 灵犀每日签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/wpslingxi_daily.py`
- 青龙命令：`python3 scripts/wpslingxi_daily.py`
- 建议 Cron：`19 11 * * *`
- 发布哈希：`85756666fbfb13eea56dca85516fc841e8c11998fc33ba5f382b741b9f329f05`
- 许可证：`MIT`

## 脚本功能

- 查询 WPS 灵犀每日签到任务，识别已完成状态并避免重复提交
- 提交北京时间当日签到，回读任务状态并核验签到前后积分余额
- 主站在提交前返回认证失败或找不到接口时回退至金山文档域名
- 支持静态 Cookie、CookieCloud、本地解密、多账号去重和指定账号序号
- 在官方响应带有公开身份时显示账号身份，以便核对
- 提供完全离线的配置预演、按阶段日志和单行机器可读汇总
- 按配置保存脱敏 JSONL 结果或发送青龙通知

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `WPSLINGXI_COOKIES`

- 必填：是（也可设置 `WPSLINGXI_COOKIE`，或同时设置 `WPSLINGXI_COOKIECLOUD_URL` 和 `WPSLINGXI_COOKIECLOUD_UUID` 和 `WPSLINGXI_COOKIECLOUD_PASSWORD`）
- 敏感：是
- 获取或设置：在浏览器登录 WPS 灵犀，打开开发者工具的网络面板，刷新任务中心，查看灵犀任务接口请求的 Cookie 请求头。复制含有效 wps_sid 的 Cookie，并保留同一请求中已有的 uid。使用 CookieCloud 独立提供凭据时可留空。
- 填写格式：每行一个账号，支持完整 Cookie、备注|完整 Cookie 或单独的 wps_sid 值。兼容备注|会话值|数字 UID。会话值含竖线或类似等号时请显式写成 wps_sid=会话值。
- 迁移别名
  - `WPSLINGXI_COOKIE`：旧版静态凭据变量，获取方法同 WPSLINGXI_COOKIES，主变量为空时生效。 格式：与 WPSLINGXI_COOKIES 相同，每行一个账号。

### 可选参数

### `WPSLINGXI_COOKIECLOUD_PROFILES`

- 必填：否
- 敏感：是
- 获取或设置：从自己已配置的 CookieCloud 浏览器扩展读取服务器地址、用户密钥 UUID 和加密密码，确认 WPS 灵犀登录状态已同步。使用此方式时在青龙安装 pycryptodome。
- 填写格式：每行一个配置，填写备注|服务地址|UUID|加密密码。密码可含竖线。远程地址使用 HTTPS，本机回环地址可用 HTTP。

### `WPSLINGXI_COOKIECLOUD_URL`

- 必填：否
- 敏感：是
- 获取或设置：旧版单配置兼容变量，从自己的 CookieCloud 扩展复制服务地址，与 UUID 和加密密码变量同时提供。
- 填写格式：服务基准地址，允许路径前缀。远程使用 HTTPS，本机回环地址可用 HTTP。

### `WPSLINGXI_COOKIECLOUD_UUID`

- 必填：否
- 敏感：是
- 获取或设置：旧版单配置兼容变量，从自己的 CookieCloud 扩展复制用户密钥。
- 填写格式：由英文字母、数字、下划线或连字符组成。

### `WPSLINGXI_COOKIECLOUD_PASSWORD`

- 必填：否
- 敏感：是
- 获取或设置：旧版单配置兼容变量，使用自己的 CookieCloud 扩展中配置的加密密码。
- 填写格式：单个配置的原始加密密码。

### `WPSLINGXI_JSONL`

- 必填：否
- 敏感：否
- 获取或设置：需要保留账号级机器可读结果时，填写青龙任务可写入的结果文件路径，也可通过 --jsonl 指定。
- 填写格式：文件路径。留空时关闭，离线预演不写文件。

### `WPSLINGXI_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：先设置为 1 预演并校验配置，校验通过后可移除以进行正式签到。
- 填写格式：1、true、yes 或 on 启用。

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
- 获取或设置：通知模块未放在青龙默认脚本目录时，填写其所在目录。
- 填写格式：含 notify.py 或 sendNotify.js 的目录路径。

### `WPSLINGXI_NOTIFY`

- 必填：否
- 敏感：否
- 获取或设置：已有脚本专属通知设置可继续使用，也可在命令行用 --no-notify 关闭本轮通知。
- 填写格式：1 表示启用，0 表示关闭，fail 表示仅失败时发送。仍受青龙全局关闭开关和脚本列表控制。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

静态凭据和 CookieCloud 配置各用一行代表一个账号。两种来源可混用，正式执行按 wps_sid 去重。任何执行账号失败时返回非零，其他账号继续执行。

## 验证与兼容性

SHA-256 `85756666fbfb13eea56dca85516fc841e8c11998fc33ba5f382b741b9f329f05`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/1b9cd877bdf7b93d`。

## 副作用与风险

- 正式执行时为可领取账号提交当日签到，服务端可发放签到积分
- 显式指定结果文件时追加脱敏 JSONL 记录
- 启用通知且青龙通知模块可用时发送脱敏任务汇总

## 许可证与来源

上游 `L0NE-6/WPSLingxi-Daily` / `wpslingxi_daily.py` / `6696a73859057df504ae5b41d768a3f36087e64a`。
