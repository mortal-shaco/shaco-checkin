# AgentRouter签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/agentrouter.py`
- 青龙命令：`python3 scripts/agentrouter.py`
- 建议 Cron：`17 1 * * *`
- 发布哈希：`8e4c11b8fa1607bfdbc430cdb510c70facf1bd83eb13bb6ff2dacb4502362ef3`
- 许可证：`MIT`

## 脚本功能

- 通过 GitHub OAuth 重新登录触发每日签到，以服务端 checked_in 严格确认为成功。
- 查询并展示官方账号身份、当前余额美元换算及已用额度。
- 保留站点公开客户端配置、已知客户端编号和额度换算比例兜底。
- 支持每行一个账号、原 JSON 配置格式、账号站点与用户编号配置、代理与可信 CA 证书。
- 支持显式启用首次 GitHub OAuth 授权；默认要求浏览器手动授权。
- 沿用发布计划每天 01:17 运行，多账号间隔五秒。
- 完全断网预演、分阶段日志、账号与子任务统计、单行 TASK_SUMMARY 汇总及青龙脱敏通知。
- 同一维护脚本支持显式选择 GitHub OAuth 或用户名密码登录，邮箱字段兼容 email。
- 可选读取本人旧 Cookie 的签到前额度，仅在前后公开用户编号一致且额度字段有效时展示余额加已用额度的增量，并纳入通知。
- 只读网络请求失败最多重试两次，登录请求保持单次执行，避免重复提交。
- 支持按配置顺序选择单个账号，并兼容上游单账号密码变量和逐行密码配置。
- 输出脱敏的逐账号和批次诊断，区分明确未发放、签到未确认、状态冲突、认证失败和限流。可通过 --strict-readback 将密码登录后的签到状态冲突判为失败。
- 在已授权的站点确认新签到、无新增、待核验或明确状态冲突；同一站点相同凭据只处理一次。
- 首次 OAuth 授权须显式允许，应用号及 state 与本次流程匹配。限流和要求人工验证时停止。
- 终端日志和已选通知使用同一次随机文案作为末行。
- 通过 diagnose 模式单独读取站点公开状态和额度换算单位，无需登录账号。
- 兼容上游密码账号数组、显式 JSON 配置文件及冒号分隔文本，支持可选请求超时和运行预算。
- 终端显示通过校验的官方账号名称或公开编号，发送的通知和机器诊断使用账号序号。
- 同一脚本的 balance 模式使用已有站点会话和公开用户编号查询余额，无需重新登录。核对官方账号、余额和已用额度，并在返回时显示签到状态。可用 --only 按配置序号选择账号。
- 支持通过 --no-notify 关闭当次通知，沿用青龙全局开关和脚本名单。

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `AGENTROUTER_ACCOUNTS`

- 必填：是（也可设置 `AGENTROUTER_CONFIG` 或 `AGENTROUTER_ACCOUNTS_JSON`，或同时设置 `AGENTROUTER_USERNAME` 和 `AGENTROUTER_PASSWORD`）
- 敏感：是
- 获取或设置：GitHub 登录：在浏览器登录 GitHub 并手动完成 AgentRouter 授权后，从开发者工具的 github.com Cookie 复制本人 user_session 的值。密码登录：从本人 AgentRouter 登录页确认用户名或邮箱，使用本人设置的登录密码。余额查询或签到前对照：登录同一 AgentRouter 站点，从开发者工具复制本站 Cookie，从用户信息接口确认本人公开用户编号。请将凭据仅保存在本人管理的青龙面板。
- 填写格式：每个非空行填写一个 GitHub user_session 值或 JSON 账号对象。GitHub 对象填写 github_session，密码对象填写 username（兼容 email）和 password。auth_method 可选 github 或 password，默认有 github_session 时使用 GitHub。兼容 account_name、base_url、user_id、proxy、verify。可将本站 cookies 填写为 Cookie 字符串或名称到值的对象。显式运行 balance 时，同一对象必填含 session 的 cookies 和公开 user_id，可用 auth_method 为 session 的仅查询对象。旧浏览器账号名称须换成本人实际凭据。旧密码文本可用 --password-lines 读取 标签|用户名|密码，或用 --colon-lines 读取 用户名:密码，保留密码中的分隔符与首尾空格。
- 迁移别名
  - `AGENTROUTER_USERNAME`：从本人 AgentRouter 登录页确认用户名或邮箱。仅在账号变量和配置文件均未指定时，与 AGENTROUTER_PASSWORD 配对使用。 格式：单个账号的用户名或邮箱。
  - `AGENTROUTER_PASSWORD`：使用本人设置的 AgentRouter 登录密码。仅在账号变量和配置文件均未指定时，与 AGENTROUTER_USERNAME 配对使用。 格式：同一账号的站点密码，保留首尾空格和竖线。
  - `AGENTROUTER_CONFIG`：可选，从本人已有的账号配置文件取得路径。两个账号列表环境变量均未配置时使用，此输入优先于单账号兼容变量。 格式：本地 JSON 文件路径，可使用 --config 指定。兼容 agentrouter.accounts 数组和上游顶层 accounts 数组；顶层配置可另含 base_url、request_timeout、budget_seconds。文件中的账号字段与逐行 JSON 对象相同。
  - `AGENTROUTER_ACCOUNTS_JSON`：可选迁移输入，从本人上游签到脚本的账号 JSON 设置复制。与逐行设置同时提供时合并处理。 格式：JSON 对象数组；每项填写本人用户名或邮箱及密码，支持逐行 JSON 对象的附加字段。同站点相同凭据优先保留逐行配置。

### 可选参数

### `AGENTROUTER_BASE_URL`

- 必填：否
- 敏感：否
- 获取或设置：默认使用上游备用站点；需要时从本人使用的 AgentRouter 站点确认根地址。
- 填写格式：HTTPS 根地址，默认 https://ps.air-outer.com；账号 base_url 优先，其次为此变量及上游配置文件的站点地址。

### `AGENTROUTER_PROXY`

- 必填：否
- 敏感：是
- 获取或设置：可选，从自己的代理服务取得；账号 proxy 优先。
- 填写格式：HTTP 或 HTTPS 代理地址，可含代理认证；仅用于请求，不输出。

### `HTTPS_PROXY`

- 必填：否
- 敏感：是
- 获取或设置：可选，从自己的代理服务取得；无显式代理时由 requests 使用系统代理环境。
- 填写格式：HTTP 或 HTTPS 代理地址；支持标准小写变量及 NO_PROXY。

### `HTTP_PROXY`

- 必填：否
- 敏感：是
- 获取或设置：可选，从自己的代理服务取得；保留标准 requests 代理环境兼容。
- 填写格式：HTTP 或 HTTPS 代理地址。

### `NO_PROXY`

- 必填：否
- 敏感：否
- 获取或设置：可选，按代理服务要求填写无需代理的主机；沿用 requests 标准行为。
- 填写格式：逗号分隔的主机名或域名规则。

### `AGENTROUTER_CA_BUNDLE`

- 必填：否
- 敏感：否
- 获取或设置：默认使用 Requests 受信任证书，也可填写本人信任的 CA 文件路径。
- 填写格式：本地 CA 文件路径；账号 verify 路径优先，始终开启 TLS 校验。

### `AGENTROUTER_ALLOW_AUTHORIZE`

- 必填：否
- 敏感：否
- 获取或设置：仅在理解 GitHub 应用授权权限后自行启用；默认要求先在浏览器手动授权。
- 填写格式：默认关闭；1、true、yes、on 允许提交首次授权表单，会授予应用权限。

### `AGENTROUTER_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：验证配置时设为 1；也支持 --dry-run。
- 填写格式：设为 1 完全断网预演，只检查本地配置并输出脱敏统计，不投递通知。

### `QINGLONG_NOTIFY`

- 必填：否
- 敏感：否
- 获取或设置：青龙通知总开关，仅对上架脚本有效。显式设置后覆盖脚本选择列表。
- 填写格式：留空或 auto 按默认和选择列表；1、true、yes、on 开启全部上架脚本；0、false、no、off 关闭全部。

### `QINGLONG_NOTIFY_DIR`

- 必填：否
- 敏感：否
- 获取或设置：青龙面板 API 不可用时，可指定 notify.py 或 sendNotify.js 所在目录；默认查找青龙标准目录。
- 填写格式：本地目录路径，通知失败或不可用不影响业务退出码。

### `QINGLONG_NOTIFY_SCRIPTS`

- 必填：否
- 敏感：否
- 获取或设置：可选脚本选择列表；设置后仅允许匹配的上架脚本推送。
- 填写格式：用逗号、空格、分号或换行分隔 catalog ID、scripts/相对路径、文件名或文件名通配符；* 匹配全部上架脚本，空值关闭全部。

### `AGENTROUTER_REQUEST_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：可选，按本人网络状况设置单次 HTTP 连接和读取超时。
- 填写格式：整数秒，默认 25，限制在 5 至 120；可从上游配置的 request_timeout 读取。

### `AGENTROUTER_BUDGET_SECONDS`

- 必填：否
- 敏感：否
- 获取或设置：可选，需要限制账号流程的运行时间时设置。
- 填写格式：整数秒，限制在 30 至 540；可从上游配置的 budget_seconds 读取。默认不设置整轮预算。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号，默认填写 GitHub 登录态值或 JSON 对象；同账号的配套字段写在同一对象内。可用 --password-lines 或 --colon-lines 读取密码文本，可用 --only 按配置顺序选定单个账号。逐行设置与上游 JSON 账号数组合并，去除同站点相同凭据的重复提交。各账号独立核验，遇限流或风控停止继续请求，任一账号失败则整体非零退出。余额查询也支持 --only，按同一站点、公开用户编号和相同站点会话去重。

## 验证与兼容性

SHA-256 `8e4c11b8fa1607bfdbc430cdb510c70facf1bd83eb13bb6ff2dacb4502362ef3`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/81684dd327c48211`。

## 副作用与风险

- 重新登录 AgentRouter，创建登录会话并可能发放当日签到额度。
- 仅显式启用 AGENTROUTER_ALLOW_AUTHORIZE 后可提交 GitHub 首次应用授权。
- 站点可能在读取旧会话用户信息时发放当日签到额度。手动运行 balance 时也会请求此接口。
- 正式运行按 QINGLONG_NOTIFY 与任务选择设置发送青龙脱敏通知。

## 许可证与来源

作者自有来源 `candidates/81684dd327c48211/agentrouter.py`。
