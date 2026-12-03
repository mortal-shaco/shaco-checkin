# Leaflow 签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/leaflow_checkin_pyleaflow_checkin.py`
- 青龙命令：`python3 scripts/leaflow_checkin_pyleaflow_checkin.py`
- 建议 Cron：`34 18 * * *`
- 发布哈希：`e085c6c5750badf44edaddf08a46df6c77b6a03eda76e682de4db23764585618`
- 许可证：`MIT`

## 脚本功能

- 保留本人 Leaflow 签到站 Cookie、Authorization 和旧 JSON 配置。规范变量及旧变量合并并按会话去重。
- 核对官网今天的状态，仅在确定是本站普通签到表单时尝试一次，取得明确回执或读取确认。
- 保留独立本人主站 dashboard_cookie，查询余额时只发送主站 Cookie。
- 保留 18:34 调度、原随机窗口、超时和已签到通知选项，只重试暂时失效的只读请求。
- 验证、风控或限流停止后续业务。终端和通知共享尾句，保留旧机器汇总字段。

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `LEAFLOW_COOKIE`

- 必填：是（也可设置 `LEAFLOW_ACCOUNTS`、`LEAFLOW_COOKIES`）
- 敏感：是
- 获取或设置：从本人 Leaflow 签到站正常登录后取得同源 Cookie 或 Authorization。主站余额使用单独的主站 Cookie。
- 填写格式：每个非空行一份会话。完整 Cookie 或兼容 JSON 的 cookie、authorization、token_data、dashboard_cookie。

### 可选参数

### `LEAFLOW_ACCOUNTS`

- 必填：否
- 敏感：是
- 获取或设置：可选结构化账号兼容输入，获取方法同 LEAFLOW_COOKIE；仅在未设置 LEAFLOW_COOKIE 时读取。
- 填写格式：与 LEAFLOW_COOKIE 相同，每行一个账号原浏览器脚本的邮箱和密码输入需改为签到站请求凭据。

### `LEAFLOW_COOKIES`

- 必填：否
- 敏感：是
- 获取或设置：兼容上游 Cookie 提取工具的输入名，获取方法同 LEAFLOW_COOKIE；仅在前两个变量均未设置时读取。
- 填写格式：与 LEAFLOW_COOKIE 相同，每行一个账号

### `LEAFLOW_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：预演时手动设置为 1，正式运行删除或设置为 0。
- 填写格式：1 启用完全断网预演；不调用任何通知模块，不读取凭据配置文件预演校验选填的主站 Cookie，并在启用通知时输出本地通知汇总。

### `LEAFLOW_BASE`

- 必填：否
- 敏感：否
- 获取或设置：一般无需设置，默认 https://checkin.leaflow.net；仅在确认服务迁移且信任新站点时设置。
- 填写格式：不含路径、查询、片段或内嵌凭据的 HTTPS 源地址

### `LEAFLOW_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：可选手动设置，默认 20。
- 填写格式：1 至 120 的整数，单位秒

### `LEAFLOW_RETRIES`

- 必填：否
- 敏感：否
- 获取或设置：只重试暂时故障的读取。遇风控或限流停止。
- 填写格式：1 至 5 次。签到提交尝试一次。

### `LEAFLOW_RETRY_DELAY`

- 必填：否
- 敏感：否
- 获取或设置：可选手动设置，默认 3。
- 填写格式：0 至 60 的整数，单位秒

### `LEAFLOW_MAX_DELAY`

- 必填：否
- 敏感：否
- 获取或设置：可选手动设置，默认 0。
- 填写格式：0 至 3600 的整数，单位秒，为各账号随机窗口

### `LEAFFLOW_BASE`

- 必填：否
- 敏感：否
- 获取或设置：兼容上游变量名，仅在未设置 LEAFLOW_BASE 时读取。
- 填写格式：同 LEAFLOW_BASE

### `TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：兼容上游参数，仅在未设置 LEAFLOW_TIMEOUT 时读取。
- 填写格式：1 至 120 的整数，单位秒

### `RETRY_TIMES`

- 必填：否
- 敏感：否
- 获取或设置：兼容上游参数，仅在未设置 LEAFLOW_RETRIES 时读取。
- 填写格式：1 至 5 的整数

### `RETRY_DELAY`

- 必填：否
- 敏感：否
- 获取或设置：兼容上游参数，仅在未设置 LEAFLOW_RETRY_DELAY 时读取。
- 填写格式：0 至 60 的整数，单位秒

### `RANDOM_SIGNIN`

- 必填：否
- 敏感：否
- 获取或设置：兼容上游随机签到开关；仅在未设置 LEAFLOW_MAX_DELAY 时生效。
- 填写格式：true 开启随机窗口，其他值关闭

### `MAX_RANDOM_DELAY`

- 必填：否
- 敏感：否
- 获取或设置：兼容上游随机窗口设置；开启 RANDOM_SIGNIN 且未设置维护版窗口时默认 3600。
- 填写格式：0 至 3600 的整数，单位秒

### `NOTIFY_ON_ALREADY`

- 必填：否
- 敏感：否
- 获取或设置：可选控制已签到账号的通知明细，默认 true；不影响汇总。
- 填写格式：true 显示已签到明细，其他值省略

### `DEBUG_MODE`

- 必填：否
- 敏感：否
- 获取或设置：兼容参数；仅保留脱敏阶段日志，不保存响应或凭据。
- 填写格式：不改变业务行为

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
- 获取或设置：可选填写本人青龙 notify.py 所在目录；否则发现 notify.send 和青龙标准目录。
- 填写格式：本地目录路径

### `HTTP_PROXY`

- 必填：否
- 敏感：是
- 获取或设置：如需代理由本人在运行环境配置；通过标准库使用，日志不输出地址。
- 填写格式：代理地址，可包含敏感认证信息

### `HTTPS_PROXY`

- 必填：否
- 敏感：是
- 获取或设置：如需代理由本人在运行环境配置；通过标准库使用，日志不输出地址。
- 填写格式：代理地址，可包含敏感认证信息

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

规范和旧会话按行合并并去重；主站只接收单独配置的同源 Cookie。

## 验证与兼容性

SHA-256 `e085c6c5750badf44edaddf08a46df6c77b6a03eda76e682de4db23764585618`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/12e44eccee922041`。

## 副作用与风险

- 使用本人官网授权签到、读取奖励和可选的本人主站余额。
- 按原通知开关发送脱敏汇总。

## 许可证与来源

作者自有来源 `candidates/12e44eccee922041/leaflow_checkin_pyleaflow_checkin.py`。
