# SouthPlus签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/south.py`
- 青龙命令：`python3 scripts/south.py`
- 建议 Cron：`25 10 * * *`
- 发布哈希：`50d202753e0aee9ad98e7d43e1a2e938f42acf9421eaaa673d5066bdebb1ca8d`
- 许可证：`MIT`

## 脚本功能

- 使用官网已登录完整 Cookie、Cookie JSON 数组或旧 COOKIE 兼容配置。
- 日常与周常任务分别申请、核对处于进行、提交结算和复核账户任务结束页。保留错峰、网站、浏览器标识及超时配置。
- 保留旧账号密码变量，官网需要人工验证时停止，待正常网页登录后配置本人 Cookie。
- 统一输出脱敏账号、模式和逐阶段耗时，分别统计任务与账号；已列入的通知和终端共用尾句。

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `SOUTHPLUS_COOKIE`

- 必填：是（也可设置 `SOUTHPLUS_ACCOUNTS`，或同时设置 `SOUTHPLUS_USERNAME` 和 `SOUTHPLUS_PASSWORD`）
- 敏感：是
- 获取或设置：在所选 SouthPlus 站点登录并完成浏览器验证，在开发者工具网络面板的站内请求中复制 Cookie 请求头。密码登录可用 SOUTHPLUS_ACCOUNTS 替代此规范入口。
- 填写格式：每个非空行一个账号的完整 Cookie；也接受单行浏览器 Cookie 对象 JSON 数组，数组表示一个账号。不以 & 或 @ 分隔账号。 按 SOUTHPLUS_COOKIE、COOKIE、SOUTHPLUS_ACCOUNTS、旧用户名与密码组的顺序合并各来源。同模式内重复配置保留首条，两个模式的账号分别处理。旧用户名和密码必须同时提供，多行配置按行配对。
- 迁移别名
  - `COOKIE`：旧版 Cookie 变量。获取方式同 SOUTHPLUS_COOKIE。新旧配置可合并，不同账号保留，重复 Cookie 优先使用规范变量。 格式：与 SOUTHPLUS_COOKIE 相同。

### 可选参数

### `SOUTHPLUS_ACCOUNTS`

- 必填：否
- 敏感：是
- 获取或设置：兼容本人旧登录名和密码；官网要求人工验证时在浏览器完成后使用 Cookie。
- 填写格式：每个非空行一个用户名|密码，仅在首个 | 分割，保留密码中的后续 |。用户名不能包含 | 或换行。

### `SOUTHPLUS_USERNAME`

- 必填：否
- 敏感：是
- 获取或设置：旧版网页登录入口，填写本人用户名，并同时填写 SOUTHPLUS_PASSWORD。与合并密码名单中同名时保留先读入的合并名单条目。
- 填写格式：可填写一行或多行用户名，多行须与 SOUTHPLUS_PASSWORD 对应。

### `SOUTHPLUS_PASSWORD`

- 必填：否
- 敏感：是
- 获取或设置：与 SOUTHPLUS_USERNAME 配套填写同账号密码。可继续沿用单独的 SOUTHPLUS_ACCOUNTS 合并密码名单。
- 填写格式：可填写一行或多行密码，多行须与 SOUTHPLUS_USERNAME 对应。

### `SOUTHPLUS_SITE`

- 必填：否
- 敏感：否
- 获取或设置：默认 https://www.south-plus.net；仅在确认官方镜像可信后手动设置，Cookie 只发送到此站点，跨站跳转被拒绝。
- 填写格式：HTTPS 站点根地址，不含凭据、路径、查询或片段。

### `SOUTHPLUS_USER_AGENT`

- 必填：否
- 敏感：否
- 获取或设置：从获取 Cookie 的同一个浏览器开发者工具复制 User-Agent 请求头。
- 填写格式：单行浏览器标识；默认沿用上游 Chrome/150 浏览器标识。

### `SOUTHPLUS_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：设置为 1 进行断网预演，包含通知预演，不执行随机等待。
- 填写格式：1/true/yes/on 开启，0/false/no/off 关闭，默认关闭。

### `SOUTHPLUS_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：按网络情况设置，默认 20 秒。
- 填写格式：1 至 120 的整数，控制每次 HTTP 请求超时。

### `RANDOM_SIGNIN`

- 必填：否
- 敏感：否
- 获取或设置：沿用上游随机签到开关，默认 true。
- 填写格式：1/true/yes/on 或 0/false/no/off。

### `MAX_RANDOM_DELAY`

- 必填：否
- 敏感：否
- 获取或设置：沿用上游随机延迟上限，默认 3600 秒；设为 0 可关闭等待。
- 填写格式：0 至 86400 的整数，单位秒。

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
- 获取或设置：可选，填写青龙已配置通知模块所在目录；也会检查标准青龙路径及可导入的 notify 模块。
- 填写格式：包含 notify.py 或 sendNotify.js 的本地目录；模块缺失或发送失败不改变业务退出码。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号。合并密码名单按首个竖线分开用户名与密码。按 SOUTHPLUS_COOKIE、COOKIE、SOUTHPLUS_ACCOUNTS、旧用户名与密码组的顺序合并各来源。同模式内重复配置保留首条，两个模式的账号分别处理。旧用户名和密码必须同时提供，多行配置按行配对。 账号独立执行，任一失败整体非零退出。

## 验证与兼容性

SHA-256 `50d202753e0aee9ad98e7d43e1a2e938f42acf9421eaaa673d5066bdebb1ca8d`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/c346af04eb70ab9b`。

## 副作用与风险

- 密码模式提交登录表单并创建服务端登录会话。
- 申请日常与周常任务，完成任务并结算站内奖励。
- 按通知开关与脚本选择器发送脱敏通知。
- 明确配置用户名密码时，只在官方普通登录页未要求验证时提交本人凭据。

## 许可证与来源

作者自有来源 `candidates/c346af04eb70ab9b/south.py`。
