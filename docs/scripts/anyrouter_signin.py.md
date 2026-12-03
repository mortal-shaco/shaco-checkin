# AnyRouter 每日签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/anyrouter_signin.py`
- 青龙命令：`python3 scripts/anyrouter_signin.py`
- 建议 Cron：`6,42 9 * * *`
- 发布哈希：`8096a6fe09c48be84673c5c33090bc0af63159a3c27d724c4ef513b38e197b0c`
- 许可证：`MIT`

## 脚本功能

- 将两个使用同一 /api/user/sign_in 功能的 AnyRouter 入口合并，保留青龙原 09:06 官方账号及 09:42 旧配置两组排期。
- 拆分手工安排时 6 9 * * * 使用 python3 scripts/anyrouter_signin.py --official，42 9 * * * 使用 python3 scripts/anyrouter_signin.py --legacy。启用两条时移除默认联合任务。
- 官方账号使用 ANYROUTER_ACCOUNTS 或旧 COOKIES，支持普通密码认证与本人官方 Cookie。旧模式兼容 ANYROUTER_COOKIES、ANYROUTER_BASE_URL、ANYROUTER_CONFIG 与相邻 config.json。
- 使用已明确配置的可信 HTTPS 根站点，普通本人会话只发送至配置所属站点。站点、模式、相同 Cookie 或官方 UID 在各自范围内核对去重。
- 旧配置使用同一官方根时，相同规范会话已优先分给 09:06，09:42 跳过该会话；不同站点凭据独立。
- 正常请求验证、限流、重定向、TLS 握手失败时安全结束本轮请求。保留官方可核对的成功及今日已完成两类状态。
- 沿用原通知选择器，官方模式保留青龙及旧 Telegram，旧定时模式保留符合现有开关的 SMTP。各通知及终端共享同一末句，明确阶段和分项统计。

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

当前脚本无需必选参数。

### 可选参数

### `ANYROUTER_ACCOUNTS`

- 必填：否
- 敏感：是
- 获取或设置：密码方式：在 https://anyrouter.top 注册并使用本人的用户名和密码。Cookie 方式：本人登录官方站点后，在浏览器开发者工具的网络面板查看 /api/user/sign_in 请求头 Cookie；如有 new-api-user，将该公开编号填入同一行 uid。会话过期后重新获取，切勿分享。 原 09:06 官方模式使用。
- 填写格式：每个非空行一个账号：用户名|密码，或 JSON 对象，字段 cookie 为完整 Cookie 或 session 值、uid 为可选公开用户编号；密码仅在首个竖线处分割，后续竖线保留；两种方式可逐行混用

### `COOKIES`

- 必填：否
- 敏感：是
- 获取或设置：兼容旧版本人官方 Cookie；与规范变量可同时填写不同账号，重复会话优先规范变量。
- 填写格式：每个非空行一个完整 Cookie 或 session 值；不接受原有的 ||| 账号分隔符

### `ANYROUTER_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：自行设置请求超时，默认 20 秒。
- 填写格式：5 至 60 的有限数字，单位秒

### `ANYROUTER_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：设为 1 执行完全断网预演，仅检查本地配置，不验证凭据或业务成功。
- 填写格式：1、true、yes、on 开启；0、false、no、off 关闭，默认 0

### `BASE_URL`

- 必填：否
- 敏感：否
- 获取或设置：可省略；仅兼容官方地址，不再接受原始默认第三方中转，避免泄露凭据。
- 填写格式：仅 https://anyrouter.top，可带末尾斜线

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
- 获取或设置：可选指定青龙 notify.py 或 sendNotify.js 所在目录；也会查找可导入 notify 模块和青龙标准目录。
- 填写格式：本地通知组件目录路径，通知组件仅用于可选投递，不参与业务请求

### `TG_BOT_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：可选保留原始 Telegram 通知：从 Telegram BotFather 获取本人机器人的令牌，须同时设置 TG_CHAT_ID；受青龙全局通知策略控制。
- 填写格式：机器人令牌，断网预演不会发送

### `TG_CHAT_ID`

- 必填：否
- 敏感：是
- 获取或设置：从本人 Telegram 机器人聊天中获取目标聊天编号；与 TG_BOT_TOKEN 配套设置。
- 填写格式：目标聊天编号，通知只包含脱敏统计

### `ANYROUTER_COOKIES`

- 必填：否
- 敏感：是
- 获取或设置：登录本人 AnyRouter 服务站点，在浏览器开发者工具 Network 中查看 /api/user/sign_in 请求的 Request Headers，复制 Cookie 值；过期后重新登录获取。兼容原 accounts 配置时可由配置文件提供。 原 09:42 或 --legacy 读取。
- 填写格式：每个非空行一个完整 Cookie；不带 Cookie: 前缀；不以 &、@ 或分号拆分账号，Cookie 内等号及分号原样保留。

### `ANYROUTER_BASE_URL`

- 必填：否
- 敏感：否
- 获取或设置：从本人实际登录的服务站点地址栏获取可信 HTTPS 根地址，确认该域名可以接收本人凭据；兼容 config.json 的 base_url。已移除上游默认第三方代理地址。
- 填写格式：https://可信站点域名，可有端口，不含路径、查询、用户名或密码。

### `ANYROUTER_CONFIG`

- 必填：否
- 敏感：否
- 获取或设置：可指定已有 JSON 配置文件；未设置时兼容脚本同目录 config.json，无文件时使用环境变量。不要把含 Cookie 或 SMTP 密码的配置提交到公开仓库。
- 填写格式：JSON 文件路径；accounts 为对象数组，每项含 cookie，可保留 name；base_url 为 HTTPS 根地址；email 可含 enabled、smtp_server、smtp_port、smtp_user、smtp_pass、recipient。同名环境配置优先。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每行一个账号。同一官方 Cookie、密码账号或已确认 UID 去重，不同站点的会话分开。

## 验证与兼容性

SHA-256 `8096a6fe09c48be84673c5c33090bc0af63159a3c27d724c4ef513b38e197b0c`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/71b8e4efd81a4495`。

## 副作用与风险

- 使用本人账号向原 HTTPS 站点登录、提交签到。账号与 Cookie 不跨站转发。
- 按已经批准的 Qinglong 选择器和配置发送脱敏通知。断网预演全部跳过。

## 许可证与来源

上游 `FallingMY/anyrouter-signin` / `anyrouter_signin.py` / `7aef47ae689834e10940a73fdd39f52deb463031`。
