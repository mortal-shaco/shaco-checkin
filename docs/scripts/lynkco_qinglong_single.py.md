# 领克App每日签到分享

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/lynkco_qinglong_single.py`
- 青龙命令：`python3 scripts/lynkco_qinglong_single.py`
- 建议 Cron：`51 9 * * *`
- 发布哈希：`024bc97db8ea1d1d09705ff078849416d479178c88e8b73cd4678dc22804657d`
- 许可证：`MIT`

## 脚本功能

- 合并同一领克 App 签到、连续签到和签到卡、能量体、成长值、签到任务以及可用的分享入口。
- 使用本人正常登录后的令牌和配套实际设备。已授权网关 AppCode 或签名参数显式配置。遇短信、极验、风控或限流时在官方领克 App 继续处理。
- 本人已授权文章或官方分享链接支持普通分享、旧手工链接及已明确配置的分享参与账号。分享积分需要官方回读确认，未知写入结果停止。
- 旧 ql_lynk.py 的账号变量、旧参数、日志、各通知通道和 0600 私有轮换缓存继续兼容。原每日 10:56 改为 `LYNKCO_MODE=legacy python3 scripts/lynkco_qinglong_single.py`。
- 规范每日 09:51 原时间可用 `LYNKCO_MODE=native` 或默认 all；同一账号相同动作只安排一个计划，规范与旧行使用同会话时本轮去重。
- 正式日志和断网预演记录各阶段耗时、业务状态、脱敏账号及最终统计；唯一 TASK_SUMMARY 后的随机文本也用于已启用通知。

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `LYNKCO_ACCOUNTS`

- 必填：是（也可设置 `LYNKCO_TOKEN` 或 `LYNK_ACCOUNTS` 或 `LYNK_REFRESH_TOKEN` 或 `LYNKCO_ENV_FILE`，或同时设置 `LYNKCO_REFRESH_TOKEN` 和 `LYNKCO_DEVICE_ID`）
- 敏感：是
- 获取或设置：本人正常登录领克 App 后取得本人访问令牌或刷新令牌和同账号真实设备。
- 填写格式：每个非空行一个 JSON 对象，含 token 或 refreshToken、deviceId。使用旧 LYNK_ACCOUNTS 同样可兼容。
- 迁移别名
  - `LYNK_ACCOUNTS`：原 ql_lynk.py 本人账号配置，续期与缓存沿用同账号。 格式：每行 refreshToken|deviceId，只在第一个 | 拆分，不同账号只用换行分隔。
  - `LYNK_REFRESH_TOKEN`：原 ql_lynk.py 本人账号配置，续期与缓存沿用同账号。 格式：单个令牌，配套 LYNK_DEVICE_ID；也支持每行 token|deviceId。

### `LYNKCO_APP_SECRETS`

- 必填：是（也可设置 `LYNKCO_ENV_FILE`，或同时设置 （`LYNKCO_NATIVE_APP_KEY` 或 `LYNKCO_CA_KEY` 或 `LYNK_NATIVE_APP_KEY`） 和 （`LYNKCO_NATIVE_APP_SECRET` 或 `LYNKCO_CA_SECRET` 或 `LYNK_NATIVE_APP_SECRET`））
- 敏感：是
- 获取或设置：在规范配置中填写本人可使用的领克网关键和同一授权的密钥。迁移环境变量时从两组名称各选一项。配置文件须包含同一授权的完整网关参数。
- 填写格式：JSON 对象，含 nativeAppKey、nativeAppSecret。按账号及模式选填 nativeAppCode、glDevId、h5AppKey、h5AppSecret。
- 迁移别名
  - `LYNKCO_NATIVE_APP_KEY`：从本人合法获取的App签名配置读取。 格式：非空字符串，对应nativeAppKey。
  - `LYNKCO_NATIVE_APP_SECRET`：从本人合法获取的App签名配置读取。 格式：非空字符串，对应nativeAppSecret。
  - `LYNKCO_CA_KEY`：从本人合法获取的App配置读取。 格式：非空字符串，原生签名键的兼容别名。
  - `LYNKCO_CA_SECRET`：从本人合法获取的App配置读取。 格式：非空字符串，原生签名密钥的兼容别名。
  - `LYNK_NATIVE_APP_KEY`：沿用本人显式获得并允许在同一领克业务使用的授权参数。 格式：完整字符串；默认沿用当前输入源码中的 App 常量。
  - `LYNK_NATIVE_APP_SECRET`：沿用本人显式获得并允许在同一领克业务使用的授权参数。 格式：完整字符串；默认沿用当前输入源码中的 App 常量。

### 可选参数

### `LYNKCO_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容旧输入，从本人App登录响应获取token，优先使用LYNKCO_ACCOUNTS。
- 填写格式：每行一个令牌，按账号行号配对。

### `LYNKCO_REFRESH_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容旧输入，从本人App登录响应获取refreshToken。
- 填写格式：每行一个续期令牌，按行配对deviceId。

### `LYNKCO_DEVICE_ID`

- 必填：否
- 敏感：是
- 获取或设置：兼容旧输入，从本人同账号请求获取deviceId。
- 填写格式：每行一个设备标识，不跨账号广播。

### `LYNKCO_ENV_FILE`

- 必填：否
- 敏感：是
- 获取或设置：可选兼容本人已有配置，脚本本身无需配置文件。
- 填写格式：显式只读JSON文件路径，含secrets及可选单账号user。多账号不读取user，不回写。

### `LYNKCO_NATIVE_APP_CODE`

- 必填：否
- 敏感：是
- 获取或设置：从本人App原生网关Authorization头获取AppCode。
- 填写格式：非空字符串，对应 nativeAppCode。配置包中的 nativeAppCode 优先，其次依次读取 LYNKCO_NATIVE_APP_CODE、LYNKCO_APP_CODE、LYNK_APP_CODE。
- 迁移别名
  - `LYNKCO_APP_CODE`：沿用原生 AppCode 的旧变量。 格式：与 LYNKCO_NATIVE_APP_CODE 相同。
  - `LYNK_APP_CODE`：兼容模式可使用本人已授权的 AppCode。 格式：只填本人授权值。

### `LYNKCO_LOGIN_APP_CODE`

- 必填：否
- 敏感：是
- 获取或设置：原登录兼容字段。需要短信和极验时使用官方 App。
- 填写格式：旧配置可留在私有环境。

### `LYNKCO_NATIVE_GL_DEV_ID`

- 必填：否
- 敏感：是
- 获取或设置：从本人App原生请求的gl_dev_id获取。
- 填写格式：非空字符串，对应glDevId。

### `LYNKCO_SHARE_CODE`

- 必填：否
- 敏感：是
- 获取或设置：本人在领克 App 中生成并可使用的分享码。
- 填写格式：单行分享码，可与本人正式分享地址和真实内容编号对应。

### `LYNKCO_BARK_KEY`

- 必填：否
- 敏感：是
- 获取或设置：可选，从本人Bark客户端获取。
- 填写格式：本人Bark推送键，留空关闭。

### `LYNKCO_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：在青龙环境变量中配置，离线测试设为1。
- 填写格式：1启用完全断网预演，默认0。

### `LYNKCO_TASK_MODE`

- 必填：否
- 敏感：否
- 获取或设置：daily 运行已启用的业务；status 只查询签名会话及任务状态。
- 填写格式：daily（默认）或 status。旧 login/send-sms 指引在官方 App 完成。

### `LYNKCO_DO_SHARE`

- 必填：否
- 敏感：否
- 获取或设置：根据本人是否执行每日分享配置。
- 填写格式：1或0，默认1；0关闭分享，仅签到及查询。

### `LYNKCO_SHARE_MODE`

- 必填：否
- 敏感：否
- 获取或设置：按分享接口需求配置；full必须配套LYNKCO_CONTENT_ID。
- 填写格式：simple或full，默认simple；简化链失败且提供内容编号时回退完整链。

### `LYNKCO_ARTICLE_ID`

- 必填：否
- 敏感：否
- 获取或设置：从领克App文章链接的id字段获取。
- 填写格式：可选文章编号，默认分页查询，查询不可用时使用原有备用文章。

### `LYNKCO_CONTENT_ID`

- 必填：否
- 敏感：否
- 获取或设置：从本人App完整分享请求的contentId获取，不凭空构造。
- 填写格式：可选完整分享链内容编号，full模式必需。

### `LYNKCO_SHARE_URL`

- 必填：否
- 敏感：是
- 获取或设置：从本人App复制分享链接，分享码视为敏感信息。
- 填写格式：可选https://h5.lynkco.com官方分享链接；支持文章、动态、活动、商品、专题；不接受片段或其他域名。

### `LYNKCO_BUSINESS_NO`

- 必填：否
- 敏感：否
- 获取或设置：从领克分享链接的id、dynamicId、articleId或goodId获取。
- 填写格式：可选目标编号；与链接编号一致；优先于LYNKCO_ARTICLE_ID。

### `LYNKCO_FIRST_CLASSIFICATION`

- 必填：否
- 敏感：否
- 获取或设置：可选，从本人App分享上报的eventData.firstClassification获取；非文章目标需链接。
- 填写格式：文章、动态、活动、商品或专题；默认从链接推断，无链接默认文章。

### `LYNKCO_SECOND_CLASSIFICATION`

- 必填：否
- 敏感：否
- 获取或设置：从本人App分享请求eventData.secondClassification或链接typeCode获取。
- 填写格式：可选二级分类，默认链接的typeCode或空字符串。

### `LYNKCO_SHARE_DELAY_SECONDS`

- 必填：否
- 敏感：否
- 获取或设置：可选设置签到后至分享前的等待时间，保持维护版默认等待行为。
- 填写格式：0至3600秒的有限数值，默认0；仅正式分享前等待。

### `LYNKCO_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：可选设置每次HTTP请求超时。
- 填写格式：大于0且不超过120秒，默认30。

### `LYNKCO_ENERGY_DELAY`

- 必填：否
- 敏感：否
- 获取或设置：可选按服务端积分刷新速度调整。
- 填写格式：0至120秒，默认5；用于积分异步刷新等待。

### `LYNKCO_QUERY_TASKS`

- 必填：否
- 敏感：否
- 获取或设置：可选启用任务列表查询。
- 填写格式：1或0，默认0；status模式自动查询。

### `LYNKCO_QUERY_GROWTH`

- 必填：否
- 敏感：否
- 获取或设置：可选启用成长值查询。
- 填写格式：1或0，默认0；status模式自动查询。

### `LYNKCO_LATEST_ARTICLE_LIMIT`

- 必填：否
- 敏感：否
- 获取或设置：可选限制详情查询数量。
- 填写格式：0至50整数，默认0；正数启用文章详情时间比较。

### `LYNKCO_FETCH_ACCOUNT_NAME`

- 必填：否
- 敏感：否
- 获取或设置：可选查询官方账号身份。
- 填写格式：1或0，默认0。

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
- 获取或设置：指向已有notify.py或sendNotify.js的目录，脚本也会查找标准青龙路径。
- 填写格式：可选青龙通知模块所在目录。

### `LYNKCO_QL_NOTIFY`

- 必填：否
- 敏感：否
- 获取或设置：可选保留旧通知设置。
- 填写格式：1或0，默认1；兼容旧青龙通知开关，仍受全局开关及清单约束。

### `LYNKCO_BARK_ICON`

- 必填：否
- 敏感：否
- 获取或设置：从本人希望使用的图标资源获取，仅发送至Bark。
- 填写格式：可选图标地址。

### `LYNK_DEVICE_ID`

- 必填：否
- 敏感：是
- 获取或设置：从自有领克 App 登录 URL 的 deviceId 参数取得。
- 填写格式：旧版主账号或仅含令牌的分享账号的配套设备 ID，无默认值。

### `LYNK_TOKEN_B`

- 必填：否
- 敏感：是
- 获取或设置：从已授权分享账号的登录响应和请求取得相同字段，仅显式开启自动分享时使用。
- 填写格式：每行 token|deviceId；仅 token 时沿用当前主账号设备 ID；不再支持逗号分隔。

### `LYNK_AUTO_SHARE`

- 必填：否
- 敏感：否
- 获取或设置：需要自动点击文章分享时显式启用，默认关闭。
- 填写格式：1/true/yes/on 开启；其余关闭。

### `LYNK_SHARE_CONTENT_ID`

- 必填：否
- 敏感：否
- 获取或设置：从领克 App 文章链接的 id 参数取得。
- 填写格式：数字编号，默认 2072260486405246976。

### `LYNK_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：预演时设置，不访问业务或通知网络、不读写缓存。
- 填写格式：1/true/yes/on 启用。

### `LYNK_CACHE_DIR`

- 必填：否
- 敏感：否
- 获取或设置：可指定受保护的持久缓存目录，轮换令牌只写入独立的 0600 缓存，不改写青龙环境文件。
- 填写格式：目录路径，默认运行用户主目录下 .cache/lynk-sign；清缓存会丢失轮换凭据。

### `LYNK_USE_QL_NOTIFY`

- 必填：否
- 敏感：否
- 获取或设置：旧版兼容开关，仅 QINGLONG_NOTIFY=auto 时生效。
- 填写格式：默认 1；0/false/no/off 关闭。

### `LYNK_H5_APP_KEY`

- 必填：否
- 敏感：否
- 获取或设置：沿用本人显式获得并允许在同一领克业务使用的授权参数。
- 填写格式：完整字符串；默认沿用当前输入源码中的 App 常量。

### `LYNK_H5_APP_SECRET`

- 必填：否
- 敏感：是
- 获取或设置：沿用本人显式获得并允许在同一领克业务使用的授权参数。
- 填写格式：完整字符串；默认沿用当前输入源码中的 App 常量。

### `PUSH_WECOM_WEBHOOK`

- 必填：否
- 敏感：是
- 获取或设置：从自己的通知服务配置取得企业微信机器人 HTTPS webhook；可选额外渠道，同样遵守全局开关。
- 填写格式：完整配置值，留空不启用，仅发送脱敏统计。

### `PUSH_DINGTALK_WEBHOOK`

- 必填：否
- 敏感：是
- 获取或设置：从自己的通知服务配置取得钉钉机器人 HTTPS webhook；可选额外渠道，同样遵守全局开关。
- 填写格式：完整配置值，留空不启用，仅发送脱敏统计。

### `PUSH_FEISHU_WEBHOOK`

- 必填：否
- 敏感：是
- 获取或设置：从自己的通知服务配置取得飞书机器人 HTTPS webhook；可选额外渠道，同样遵守全局开关。
- 填写格式：完整配置值，留空不启用，仅发送脱敏统计。

### `PUSH_TG_BOT_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从自己的通知服务配置取得Telegram 机器人管理配置中的令牌；可选额外渠道，同样遵守全局开关。
- 填写格式：完整配置值，留空不启用，仅发送脱敏统计。

### `PUSH_TG_CHAT_ID`

- 必填：否
- 敏感：是
- 获取或设置：从自己的通知服务配置取得Telegram 接收会话编号，与机器人令牌配套；可选额外渠道，同样遵守全局开关。
- 填写格式：完整配置值，留空不启用，仅发送脱敏统计。

### `PUSH_SERVERCHAN_KEY`

- 必填：否
- 敏感：是
- 获取或设置：从自己的通知服务配置取得Server酱配置中的 SendKey；可选额外渠道，同样遵守全局开关。
- 填写格式：完整配置值，留空不启用，仅发送脱敏统计。

### `PUSH_PUSHPLUS_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从自己的通知服务配置取得PushPlus 配置中的令牌；可选额外渠道，同样遵守全局开关。
- 填写格式：完整配置值，留空不启用，仅发送脱敏统计。

### `PUSH_BARK_URL`

- 必填：否
- 敏感：是
- 获取或设置：从自己的通知服务配置取得Bark 客户端中的 HTTPS 推送 URL 或设备码；可选额外渠道，同样遵守全局开关。
- 填写格式：完整配置值，留空不启用，仅发送脱敏统计。

### `LYNKCO_MODE`

- 必填：否
- 敏感：否
- 获取或设置：为规范及原 10:56 两个计划指定账号来源。
- 填写格式：all（默认）、native、legacy。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行填写一个账号JSON对象。同账号续期令牌与设备标识放在同一对象中，账号独立处理，任一账号失败时整体非零退出；兼容旧变量按行配对。

## 验证与兼容性

SHA-256 `024bc97db8ea1d1d09705ff078849416d479178c88e8b73cd4678dc22804657d`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/c087eb48daa78349`。

## 副作用与风险

- 普通模式使用本人授权会话提交签到及明确选择的领克分享，并通过官方查询核验。
- 旧兼容模式成功续期时原子更新本人私有轮换缓存文件。
- 仅在原通知开关和已上架规则允许时投递脱敏摘要。

## 许可证与来源

上游 `zhaosongbing/LynkCoHelper-QingLong` / `qinglong/lynkco_qinglong_single.py` / `7b9330aeae5e458f00de92b46bbd31bbf99c95aa`。
