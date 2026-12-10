# AStudio 每日登录积分观测

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/astudio_daily.py`
- 青龙命令：`python3 scripts/astudio_daily.py`
- 建议 Cron：`17 9 * * *`
- 发布哈希：`82c1603a60add976b77f969c0b465d3112e7d9da3edba06adf637a603273a19e`
- 许可证：`MIT`

## 脚本功能

- 默认按原定时读取每日登录活动配置、通过会员与积分汇总接口触发网页会话活跃，并前后比较通用积分。
- 使用 ASTUDIO_TASK=claim 可显式启用登录初始化与每日奖励领取，同时核对通用和星火积分。分别报告余额增长、服务端确认领取及无待领取奖励。
- 支持只读查询，显示每日登录活动、可用积分和活动积分到期时间。查询模式跳过全部活跃和领取接口。
- 支持多账号、显式账号文件、按序号或范围筛选、可选代理与请求超时。
- 显示接口提供的公开昵称、用户名、显示名称或公开 UID，提供断网预演、分阶段统计、单行 TASK_SUMMARY 和青龙通知。
- 每日登录观测使用已有两次余额查询识别通用积分或星火积分增长，摘要保留发放来源未核实说明。

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `ASTUDIO_COOKIES`

- 必填：是（也可设置 `ASTUDIO_ACCOUNT_FILE`）
- 敏感：是
- 获取或设置：在本人浏览器登录 https://agent.xfyun.cn/xingchen-studio/ ，打开开发者工具 → 应用/存储 → Cookie，复制同一账号下的 token、account_id，以及可选的 ssoSessionId。不要把 Cookie 发给他人或提交到公开仓库。 推荐用本变量填写账号。已有本地私有名单时，可单独使用 ASTUDIO_ACCOUNT_FILE。两处同时配置时合并名单，同一 token 和 account_id 优先保留环境变量中的账号。
- 填写格式：每个非空行一个账号。支持完整 Cookie（token=…；account_id=…；可选 ssoSessionId=…，实际 Cookie 使用半角分号）、管道格式「备注|token|account_id|ssoSessionId」（可省略可选末段，只拆前三个竖线）、每行一个 JSON 对象或整段 JSON 数组。凭据内有分隔符时使用 Cookie 或 JSON 格式。

### 可选参数

### `ASTUDIO_ACCOUNT_FILE`

- 必填：否
- 敏感：是
- 获取或设置：显式指定本人本地账号文件，可独立提供账号，也可追加到 ASTUDIO_COOKIES 的名单。文件只读。配置不可读文件时会报告该项失败。
- 填写格式：本地文件路径；每行一个账号或 JSON 数组。

### `ASTUDIO_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：验证配置时设为 1，不发起任何网络请求。
- 填写格式：1/true/yes/on 开启断网预演；0/false/no/off 真实执行。默认 0。

### `ASTUDIO_TASK`

- 必填：否
- 敏感：否
- 获取或设置：留空时沿用每日登录积分观测。设为 claim 时启用 AStudio 3.6.0 初始化登录和每日登录奖励领取。设为 query 时只查询活动和积分。也可用命令行 --query 优先执行只读查询。
- 填写格式：留空（默认观测）、claim（主动领取）、query（只读查询）。兼容查询别名 credits 和 balance。

### `ASTUDIO_CLIENT_TYPE`

- 必填：否
- 敏感：否
- 获取或设置：仅在主动领取模式下读取，一般无需配置。需要覆盖时，使用适用的 AStudio 客户端类型编号。
- 填写格式：正整数。macOS 默认 22，Windows 和 Linux 默认 21。

### `ASTUDIO_WAIT_SECONDS`

- 必填：否
- 敏感：否
- 获取或设置：活跃触发后等待再回读余额；网络较慢时可适当增大。
- 填写格式：非负秒数，默认 2.5。

### `ASTUDIO_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：单次 HTTP 超时；网络较慢时可适当增大。
- 填写格式：正整数秒，默认 20。

### `ASTUDIO_PROXY`

- 必填：否
- 敏感：是
- 获取或设置：可选 HTTP(S) 代理；一般无需设置。
- 填写格式：代理 URL，例如 http://127.0.0.1:7890。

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
- 获取或设置：自定义 notify.py / sendNotify.js 所在目录；默认搜索 /ql/data/scripts 与 /ql/scripts。
- 填写格式：本地目录路径。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号，同一账号的配套 Cookie 字段写在同一行。支持完整 Cookie、管道格式、每行一个 JSON 对象及整段 JSON 数组。按 token 与 account_id 去重。单个账号失败时继续处理其余账号，并以非零状态退出。

## 验证与兼容性

SHA-256 `82c1603a60add976b77f969c0b465d3112e7d9da3edba06adf637a603273a19e`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/56e1597cff520f65`。

## 副作用与风险

- 默认调用 membership/me 和 points/summary 触发网页会话活跃，可能促使服务端发放当日登录积分。
- 显式开启领取后，初始化登录会记录当日登录，完成每日奖励弹窗可能发放积分并将该奖励标记为完成。
- 启用青龙通知时通过其配置的渠道发送脱敏汇总。

## 许可证与来源

上游 `L0NE-6/AStudio-Daily` / `astudio_daily.py` / `a4191f0871a0ff6038860b49b6562537f721941d`。
