# AgentRouter签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/agentrouter.py`
- 青龙命令：`python3 scripts/agentrouter.py`
- 建议 Cron：`17 1 * * *`
- 发布哈希：`6e164bbb2a7aa062a6caab801e3a27d2626f3a04d6cbb1520be08145309017c1`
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

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `AGENTROUTER_ACCOUNTS`

- 必填：是（也可设置 `AGENTROUTER_CONFIG`、`AGENTROUTER_USERNAME`）
- 敏感：是
- 获取或设置：GitHub 登录方式：先在浏览器登录 GitHub 并手动完成 AgentRouter 授权，从开发者工具 Application/Cookies/github.com 复制 user_session 值。密码登录方式：从本人 AgentRouter 登录页确认用户名或邮箱，使用本人设置的站点登录密码。可选 cookies 从本站开发者工具 Cookies 获取，user_id 从本人用户信息接口取得。 Cookie 只填写对应站点的值，避免混用 GitHub 和 AgentRouter 的登录态。
- 填写格式：默认每个非空行填写一个 GitHub user_session 值或 JSON 账号对象。GitHub 对象必填 github_session；密码对象必填 username（兼容 email）和 password，密码原样保留。auth_method 可选 github 或 password，默认有 github_session 时使用 GitHub。兼容 account_name、base_url、user_id、proxy、verify；cookies 可选本站 Cookie 字符串或名称到值的对象，用于签到前额度查询。配套字段置于同一对象。旧配置可显式传入 --password-lines，每行填写 标签|用户名|密码，密码中的竖线及首尾空格原样保留。

### 可选参数

### `AGENTROUTER_USERNAME`

- 必填：否
- 敏感：是
- 获取或设置：从本人 AgentRouter 登录页确认用户名或邮箱。仅在账号变量和配置文件均未指定时，与 AGENTROUTER_PASSWORD 配对使用。
- 填写格式：单个账号的用户名或邮箱。

### `AGENTROUTER_PASSWORD`

- 必填：否
- 敏感：是
- 获取或设置：使用本人设置的 AgentRouter 登录密码。仅在账号变量和配置文件均未指定时，与 AGENTROUTER_USERNAME 配对使用。
- 填写格式：同一账号的站点密码，保留首尾空格和竖线。

### `AGENTROUTER_CONFIG`

- 必填：否
- 敏感：是
- 获取或设置：可选兼容输入，显式指定已有的本地账号配置文件。优先使用 AGENTROUTER_ACCOUNTS，两者均未填写时才读取单账号兼容变量。
- 填写格式：本地 JSON 文件路径，结构为 agentrouter.accounts 数组；账号字段与账号变量 JSON 对象相同。可用 --config 指定；verify 仅允许 true 或可信 CA 文件路径。

### `AGENTROUTER_BASE_URL`

- 必填：否
- 敏感：否
- 获取或设置：默认使用上游备用站点；需要时从本人使用的 AgentRouter 站点确认根地址。
- 填写格式：HTTPS 根地址，默认 https://ps.air-outer.com；账号 base_url 优先。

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
- 填写格式：设为 1 完全断网预演，只检查配置并预览通知摘要。

### `QINGLONG_NOTIFY`

- 必填：否
- 敏感：否
- 获取或设置：青龙通知总开关，仅对上架脚本有效。显式设置后覆盖脚本选择列表。
- 填写格式：留空或 auto 按默认和选择列表；1、true、yes、on 开启全部上架脚本；0、false、no、off 关闭全部。

### `QINGLONG_NOTIFY_DIR`

- 必填：否
- 敏感：否
- 获取或设置：可选，指定青龙 notify.py 或 sendNotify.js 所在目录；默认自动查找标准青龙目录。
- 填写格式：本地目录路径，通知失败或不可用不影响业务退出码。

### `QINGLONG_NOTIFY_SCRIPTS`

- 必填：否
- 敏感：否
- 获取或设置：可选脚本选择列表；设置后仅允许匹配的上架脚本推送。
- 填写格式：用逗号、空格、分号或换行分隔 catalog ID、scripts/相对路径、文件名或文件名通配符；* 匹配全部上架脚本，空值关闭全部。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号，默认支持 GitHub user_session 值或 JSON 对象。同账号的密码、Cookie、用户编号等配套字段写在同一对象内。通过 --password-lines 可读取逐行旧格式，使用 --only 可按原顺序选择单个账号。每个账号独立处理，任一账号失败时任务非零退出。

## 验证与兼容性

SHA-256 `6e164bbb2a7aa062a6caab801e3a27d2626f3a04d6cbb1520be08145309017c1`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/81684dd327c48211`。

## 副作用与风险

- 重新登录 AgentRouter，创建登录会话并可能发放当日签到额度。
- 仅显式启用 AGENTROUTER_ALLOW_AUTHORIZE 后可提交 GitHub 首次应用授权。
- 站点可能在旧会话用户信息请求期间发放当日签到额度。
- 正式运行按 QINGLONG_NOTIFY 与任务选择设置发送青龙脱敏通知。

## 许可证与来源

作者自有来源 `candidates/81684dd327c48211/agentrouter.py`。
