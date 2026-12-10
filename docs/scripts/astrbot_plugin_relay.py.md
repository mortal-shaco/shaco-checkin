# 中转站每日签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/astrbot_plugin_relay.py`
- 青龙命令：`python3 scripts/astrbot_plugin_relay.py`
- 建议 Cron：`39 9 * * *`
- 发布哈希：`52f76986e60da78550dce92832d012ce9b7d0c1f454453d3e7a802ed05138fd4`
- 许可证：`MIT`

## 脚本功能

- 通过独立 HTTPS 请求为 New API、Veloera 及同源站执行每日签到，保留系统访问令牌、账号密码和浏览器 Cookie 三种内联认证方式。
- 内联账号先验证身份并查询余额，按 check_in、checkin、clock_in、sign_in 顺序探测签到接口。仅接口不存在或明确返回前端页面时继续探测。自动补全用户 ID，并发送适用的用户请求头。
- 兼容原站点配置和 --config、可重复的 --site、--list、--version、--help、--timeout 及 --dry-run。--list、--version 和 --help 仅展示信息。--timeout 接受大于 0 且不超过 120 的秒数。
- 配置站点的旧账号直接向指定站内接口提交空 JSON 对象，发送完整 Authorization 和 New-Api-User，识别明确的签到成功及已配置的重复签到提示，展示 quota_awarded 奖励。
- query 和 verify 仅对维护版内联账号执行只读验证及余额查询，旧站点账号不发请求。正式内联签到同时读取已用额度、签到后余额和奖励，支持按 quota_per_unit 换算并保留小额精度。
- 保留账号选择、单账号定时开关、正式签到的确定性延迟和有限重试，以及每天 09:39 的青龙签到调度。
- 显示服务端安全返回的身份，识别鉴权错误、站点未启用、人机校验和重复签到，避免在日志中输出凭据及原始响应。
- 支持完全断网预演、分阶段时间轴、账号与任务统计及单行 TASK_SUMMARY。青龙按全局开关和脚本列表发送一次脱敏汇总，先列账号统计，再按执行顺序汇报账号验证与余额查询、每日签到的结果。
- 旧 scripts/relay_checkin.py 每天北京时间 09:38 的任务并入 scripts/astrbot_plugin_relay.py 每天 09:39。保留旧站点文件及环境变量，订阅更新后移除旧计划，避免同一账号并行签到。
- 启动时间加图标，方便查看青龙的每次运行。

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `RELAY_ACCOUNTS`

- 必填：是（也可同时设置 `EXAMPLE_ACCESS_TOKEN` 和 `EXAMPLE_USER_ID`）
- 敏感：是
- 获取或设置：在每个站点的个人安全设置生成系统访问令牌，在同站个人资料查看用户 ID。密码模式填写同站登录用户名和密码。Cookie 模式由本人在浏览器完成站点校验后，从请求头复制完整 Cookie。配置站点的旧行式从本人签到请求获取同账号的 Authorization 和 New-Api-User。请使用系统访问令牌，模型调用密钥无法用于签到。
- 填写格式：每个非空行一个账号。首选 JSON 对象，填写 url，mode 可为 token、password 或 cookie，分别提供 token、username 和 password、cookie。uid 填站点数字用户 ID，留空时尝试自动补全。可选 name、enabled、sched，后两项为布尔值。兼容名称|HTTPS地址|token=令牌|uid=编号及 base/key/id/user/pass 等旧字段。配置站点也支持 站点标识:数字用户编号|Authorization，只分割首个竖线，保留 Bearer 前缀及后续分隔符。此变量为空时，每个选中的配置站点须提供一对旧凭据变量。 不配置账号列表时，凭据项可使用完整的示例站点旧认证对。还须通过 --config、RELAY_SITES_JSON、脚本旁 sites.json，或在前述来源均未提供时用 RELAY_BASE_URL 配好实际选中的 HTTPS 站点。站点配置必须绑定到同一站点、同一账号的两项凭据。

### 可选参数

### `RELAY_SITES_JSON`

- 必填：否
- 敏感：否
- 获取或设置：根据本人签到请求填写地址及接口，或沿用原 sites.json 的内容。站点配置按 --config、RELAY_SITES_JSON、脚本旁 sites.json、RELAY_BASE_URL 的优先顺序读取。
- 填写格式：包含非空 sites 数组的 JSON 对象。每站填写唯一 id、name、homepage、base_url、checkin_path、access_token_env 和 user_id_env，均为字符串。地址使用无凭据、查询或片段的 HTTPS，签到路径使用站内绝对路径。可选 already_checked_in_messages 字符串数组。旧账号环境变量只在 JSON 中填写变量名。

### `RELAY_BASE_URL`

- 必填：否
- 敏感：否
- 获取或设置：复制本人 New API 签到站点的 HTTPS 地址。
- 填写格式：无凭据、查询或片段的 HTTPS 地址。简易配置生成 example 站点和 /api/user/checkin 接口。

### `EXAMPLE_ACCESS_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从本人 example 站点的签到请求头获取完整 Authorization。自定义站点使用 access_token_env 指定的变量名。
- 填写格式：与同站、同账号的 EXAMPLE_USER_ID 成对填写，保留原 Authorization 的 Bearer 前缀。仅用于 RELAY_ACCOUNTS 为空且实际选中站点映射本变量的旧账号，不补齐内联账号。

### `EXAMPLE_USER_ID`

- 必填：否
- 敏感：是
- 获取或设置：从同一账号签到请求的 New-Api-User 请求头获取。自定义站点使用 user_id_env 指定的变量名。
- 填写格式：填写同站、同账号的数字用户编号，与 EXAMPLE_ACCESS_TOKEN 成对使用。仅用于 RELAY_ACCOUNTS 为空且实际选中站点映射本变量的旧账号。

### `RELAY_ACTION`

- 必填：否
- 敏感：否
- 获取或设置：按运行目的在青龙环境变量中设置。
- 填写格式：默认 checkin。query 和 verify 仅验证内联账号并查询余额，密码模式会登录取得本次会话。旧站点账号明确跳过，不发送查询或签到请求。

### `RELAY_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：配置预演时设为 1，也可传入 --dry-run。
- 填写格式：1、true、yes、on 启用。预演校验配置并输出本地总结，跳过请求、延迟、重试及通知发送。

### `RELAY_SELECT`

- 必填：否
- 敏感：否
- 获取或设置：填写原始账号序号或配置中的账号名称。
- 填写格式：只筛选内联账号。空值处理全部已启用且 sched 不为 false 的内联账号；非空值按序号或名称选择。用 --site 筛选配置站点，内联账号按匹配站点地址纳入。

### `RELAY_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：设置内联账号的单次 HTTP 超时。可用 --timeout 为所选账号显式覆盖。
- 填写格式：维护版内联账号默认 20 秒，可设为 5–120 的整数秒。旧站点账号默认 30 秒，仅由 --timeout 覆盖。HTTP 请求校验 TLS。

### `RELAY_RANDOM_DELAY_MINUTES`

- 必填：否
- 敏感：否
- 获取或设置：按调度需要填写。设为 0 可关闭延迟。
- 填写格式：0–60 的整数分钟。内联账号正式签到默认最多等待 20 分钟，每天按确定性随机值计算。配置站点账号的直接签到默认无延迟。

### `RELAY_RETRY_TIMES`

- 必填：否
- 敏感：否
- 获取或设置：按调度需要设置最多重试次数。
- 填写格式：0–3 的整数。内联账号的暂时只读查询失败默认最多重试 3 次，签到或登录提交后不因结果不明重试整轮。旧站点账号直接签到，不重试。

### `RELAY_RETRY_INTERVAL_MINUTES`

- 必填：否
- 敏感：否
- 获取或设置：按调度需要设置重试间隔。
- 填写格式：1–60 的整数分钟，默认 30。跨天时结束本轮重试。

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
- 获取或设置：按需填写已有青龙通知脚本所在的本地目录。
- 填写格式：首选青龙 QLAPI.systemNotify。该接口不可用时，可使用已有的本地通知助手。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

RELAY_ACCOUNTS 每个非空行一个账号，可混用内联 JSON、简单旧行式或站点配置旧行式。变量为空时读取选中站点的配套旧凭据。各账号使用自己的模式和设置；仅在实际 HTTPS 签到目标、用户编号及完整凭据相同的情况下跳过重复提交。支持站点、内联账号序号或名称筛选，账号失败时整体非零退出。

## 验证与兼容性

SHA-256 `52f76986e60da78550dce92832d012ce9b7d0c1f454453d3e7a802ed05138fd4`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/c7b19578064eea37`。

## 副作用与风险

- 正式签到向站点提交签到请求，可能增加账号额度并写入签到记录。
- 密码模式向站点提交登录请求，建立本次运行所需的服务端会话。
- 通知启用且脚本已选中时，通过青龙通知能力发送一次脱敏任务汇总。

## 许可证与来源

上游 `WFCrush/astrbot_plugin_relay_checkin` / `main.py` / `58b975d00aef1039a8bd9e216b6ddb9f4c960cbe`。
