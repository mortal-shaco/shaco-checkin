# 上海杨浦积分与商城兑换

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/auto_buy.py`
- 青龙命令：`python3 scripts/auto_buy.py`
- 建议 Cron：`0 0 10 * * *`
- 发布哈希：`cdb9ac254856ca45d928a53dd3f0678a66db117a9df7a55a0ad16c86632e92f4`
- 许可证：`MIT`

## 脚本功能

- 在同一入口独立运行明确开启的商城兑换、设备积分、原云媒体积分或原签到与商品查询任务。
- 商城按原 10:00 时段或指定完整日期、时刻、immediate 等待，按显式选择的商品、活动、促销类型、数量兑换。
- 商城每账号仅提交一次。明确成功、拒绝、限流、验证或结果未知分别计入汇总。
- 设备积分默认仅获取总分、今日积分、签到状态和任务列表。显式启用后执行所选阅读、视频、收藏、评论、分享积分和可选取消收藏。
- 原云媒体积分仍默认执行阅读和视频。支持 query、原任务开关、自填评论及分段间隔。
- 原签到与商品查询保持签到、阅读、视频及显式启用的收藏、评论和分享任务，执行后重查进度，并读取限时和虚拟兑换目录。
- 规范账号按任务范围归类，兼容旧名并在同一范围对重复账号去重。日志逐项显示结果和耗时，唯一 TASK_SUMMARY 与通知共用一条尾句。
- 已有 `1 1 1 1 1` 的原积分调度继续执行 `SHYP_TASK=points SHYP_POINTS_MODE=device python3 scripts/auto_buy.py`。
- 原 scripts/shyp.py 的 `49 9 * * *` 执行 `SHYP_TASK=points SHYP_POINTS_MODE=legacy python3 scripts/auto_buy.py`。
- 原 scripts/sudojia_shmedia.js 的 `53 1 * * *` 执行 `SHYP_TASK=points SHYP_POINTS_MODE=media python3 scripts/auto_buy.py`。
- 配置检查及业务阶段显示阶段名称、状态和耗时。

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `SHYP_BUY_ACCOUNTS`

- 必填：是
- 敏感：是
- 获取或设置：仅 buy 模式必填。登录自己的上海杨浦 App，在商城兑换页抓取 mall-api.shmedia.tech/trade-service/trade/carts/buy 请求头 Authorization 和可选 Cookie；不填写请求头名称，不使用积分 token。
- 填写格式：每个非空行 Authorization|Cookie；Cookie 可省略，仅在第一个 | 处分割；换行区分账号

### `SHYP_BUY_SKU_ID`

- 必填：是
- 敏感：否
- 获取或设置：仅 buy 模式必填。从自己选择的商品抢购请求查询参数 sku_id 获取，禁止沿用他人的商品编号。
- 填写格式：数字字符串

### `SHYP_BUY_ACTIVITY_ID`

- 必填：是
- 敏感：否
- 获取或设置：仅 buy 模式必填。从同一商品请求查询参数 activity_id 获取。
- 填写格式：数字字符串

### `SHYP_POINTS_ACCOUNTS`

- 必填：是（也可设置 `SHYP_ACCOUNTS` 或 `SHYP_TOKEN`）
- 敏感：是
- 获取或设置：登录本人的上海杨浦 App，使用对应正常授权请求的字段。device 与 legacy 来自 app.ypmedia.cn，media 取自 ypapi.shmedia.tech。各任务只使用符合自身模式的账号。
- 填写格式：一行一账号。device 使用原 JSON token、device_id，可选 site_id、user_agent。legacy 用相同 JSON 并加 profile=legacy。media 可填裸 token，或 token 和 profile=media 的 JSON。
- 迁移别名
  - `SHYP_ACCOUNTS`：原 shyp.py 账号变量，保留原 JSON 格式，仅 legacy 读取。 格式：每个非空行一个 JSON 对象：必填 token 和 device_id；可选 site_id（默认 310110）、user_agent（默认 okhttp/4.10.0）、account_name（仅兼容保留，不作为官方身份输出）。字段值原样保留，账号以换行分隔，禁止使用 & 或 @ 分隔。
  - `SHYP_TOKEN`：原 sudojia_shmedia.js 账号变量，保留原逐行 Token 格式，仅 media 读取。 格式：每个非空行一个账号的完整 token；仅换行分隔，不使用 & 或 @ 分隔。

### 可选参数

### `SHYP_TASK`

- 必填：否
- 敏感：否
- 获取或设置：在青龙任务环境中选择商城抢购或积分任务；两类任务时间、凭据不同，请分别调度同一脚本。
- 填写格式：buy（默认）或 points；商城计划 0 0 10 * * *，积分的三个配置范围分别设置调度

### `SHYP_POINTS_MODE`

- 必填：否
- 敏感：否
- 获取或设置：积分模式分别保留各自业务和凭据。已有 `1 1 1 1 1` 的原积分调度继续执行 `SHYP_TASK=points SHYP_POINTS_MODE=device python3 scripts/auto_buy.py`。原 scripts/shyp.py 的 `49 9 * * *` 执行 `SHYP_TASK=points SHYP_POINTS_MODE=legacy python3 scripts/auto_buy.py`。原 scripts/sudojia_shmedia.js 的 `53 1 * * *` 执行 `SHYP_TASK=points SHYP_POINTS_MODE=media python3 scripts/auto_buy.py`。
- 填写格式：device（默认，原商城入口的积分模式）、legacy（原 shyp.py）、media（原 sudojia_shmedia.js）

### `SHYP_BUY_NUM`

- 必填：否
- 敏感：否
- 获取或设置：从自己的商品请求 num 获取，按需选择数量。
- 填写格式：1 至 100 的整数，默认 1

### `SHYP_BUY_PROMOTION_TYPE`

- 必填：否
- 敏感：否
- 获取或设置：从自己的商品请求 promotion_type 获取。
- 填写格式：大写字母和下划线，最长 40 字符，默认 EXCHANGE

### `SHYP_BUY_ENABLE`

- 必填：否
- 敏感：否
- 获取或设置：确认商品、数量及费用后显式开启；默认不消费。
- 填写格式：仅 1 允许真实抢购，默认 0

### `SHYP_BUY_TARGET_TIME`

- 必填：否
- 敏感：否
- 获取或设置：按商品开放时间设置，运行环境使用本地时区，建议 Asia/Shanghai。
- 填写格式：默认 10:00:00；支持 YYYY-MM-DD HH:MM:SS 或 immediate；仅时间已过等待次日，完整日期过期拒绝

### `SHYP_BUY_RETRY_TIMES`

- 必填：否
- 敏感：否
- 获取或设置：保留旧配置，商城仅提交一次，旧值不会触发自动重试。
- 填写格式：旧配置可保留，也可移除。

### `SHYP_BUY_RETRY_INTERVAL`

- 必填：否
- 敏感：否
- 获取或设置：保留旧配置，商城仅提交一次，旧值不会触发自动重试。
- 填写格式：旧配置可保留，也可移除。

### `SHYP_BUY_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：按需设置商城 HTTP 超时。
- 填写格式：1 至 60 秒，默认 10

### `SHYP_POINTS_ENABLE`

- 必填：否
- 敏感：否
- 获取或设置：仅 device 模式使用。默认查询，显式设置 1 可执行所选积分操作。
- 填写格式：仅 1 开启，默认 0

### `SHYP_POINTS_ACTIONS`

- 必填：否
- 敏感：否
- 获取或设置：按需选择积分动作，执行顺序按配置保留；不包含商城抢购。
- 填写格式：逗号分隔 read、video、favor、comment、share。device 默认五项且保留配置顺序；legacy 默认 read,video，也支持独立 query。
- 迁移别名
  - `SHYP_TASKS`：原 shyp.py 的积分动作别名，仅 legacy 读取。 格式：逗号分隔 read、video、favor、comment、share；默认 read,video。query 单独使用时仅查询积分、签到状态与任务。

### `SHYP_POINTS_UNFAVOR`

- 必填：否
- 敏感：否
- 获取或设置：device 和 legacy 可选；显式设置 1 后，收藏成功时再请求取消收藏。
- 填写格式：仅 1 开启，默认 0
- 迁移别名
  - `SHYP_UNFAVOR`：原 shyp.py 的取消收藏别名，仅 legacy 读取。 格式：默认 0；1 启用；必须同时选择 favor。支持 true/false、yes/no、on/off。

### `SHYP_POINTS_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：按需设置积分服务 HTTP 超时。
- 填写格式：1 至 60 秒；device 和 legacy 默认 30，media 默认 15。

### `SHYP_POINTS_LOCAL_TEXT`

- 必填：否
- 敏感：否
- 获取或设置：显式设置后原文用于评论。未配置时使用共享随机文本方法。
- 填写格式：最长 280 字，保留原空格与换行。
- 迁移别名
  - `SHYP_LOCAL_TEXT`：旧自填评论文本别名，仅 legacy 读取。 格式：最长 280 字，保留原空格与换行。
  - `SHYP_COMMENT_TEXT`：旧自填评论文本别名，仅 media 读取。 格式：最长 280 字，保留原空格与换行。

### `QINGLONG_NOTIFY`

- 必填：否
- 敏感：否
- 获取或设置：青龙通知总开关，仅对上架脚本有效。显式设置后覆盖脚本选择列表。
- 填写格式：留空或 auto 按默认和选择列表；1、true、yes、on 开启全部上架脚本；0、false、no、off 关闭全部。

### `QINGLONG_NOTIFY_DIR`

- 必填：否
- 敏感：否
- 获取或设置：如青龙 notify.py 不在默认位置，可配置通知模块所在目录；通知不可用保留业务退出码。
- 填写格式：可填写现有 notify.py 或 sendNotify.js 所在目录，保留青龙标准路径。

### `SHYP_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：统一断网预演开关。任一个预演开关开启均不等待及不发业务、文本或通知请求。
- 填写格式：默认 0；1 启用；支持 true/false、yes/no、on/off。
- 迁移别名
  - `SHYP_BUY_DRY_RUN`：旧断网预演开关，兼容原值。 格式：1、true、yes、on 开启，默认 0
  - `SHYP_POINTS_DRY_RUN`：旧断网预演开关，兼容原值。 格式：1、true、yes、on 开启，默认 0

### `SHYP_ENABLE_FAVOR`

- 必填：否
- 敏感：否
- 获取或设置：仅 media 模式执行。按需手动设置；收藏文章并获取积分，默认关闭。
- 填写格式：0 或 1；默认 0

### `SHYP_ENABLE_COMMENT`

- 必填：否
- 敏感：否
- 获取或设置：仅 media 模式执行。按需手动设置；公开发表评论并获取积分，默认关闭。
- 填写格式：0 或 1；默认 0

### `SHYP_ENABLE_SHARE`

- 必填：否
- 敏感：否
- 获取或设置：仅 media 模式执行。按需手动设置；调用分享积分接口，默认关闭。
- 填写格式：0 或 1；默认 0

### `QINGLONG_NOTIFY_SCRIPTS`

- 必填：否
- 敏感：否
- 获取或设置：可选脚本选择列表；设置后仅允许匹配的上架脚本推送。
- 填写格式：用逗号、空格、分号或换行分隔 catalog ID、scripts/相对路径、文件名或文件名通配符；* 匹配全部上架脚本，空值关闭全部。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

同一账号按任务模式归类，积分与商城凭据独立。规范账号和适用的旧别名并存时，保留不同账号，重复账号取规范值。一行一个账号。

## 验证与兼容性

SHA-256 `cdb9ac254856ca45d928a53dd3f0678a66db117a9df7a55a0ad16c86632e92f4`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/0196c3c6c89dc959`。

## 副作用与风险

- 仅在商城模式显式启用后按所选参数提交一次兑换，可能消费积分或生成订单。
- 在启用的积分模式按选择写入签到、阅读计数、视频、分享或积分任务状态。
- 显式开启选定操作才发布评论或添加收藏；另行授权时可能取消收藏。
- 符合已上架通知开关和选择名单时发送脱敏任务摘要。

## 许可证与来源

作者自有来源 `candidates/0196c3c6c89dc959/auto_buy.py`。
