# 小浣熊每日积分

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/raccoon_daily.py`
- 青龙命令：`python3 scripts/raccoon_daily.py`
- 建议 Cron：`2 9 * * *`
- 发布哈希：`81e31ea93f1b320b82ffe96e8933cb1168a2424f8587116fca21d40407dd18cc`
- 许可证：`MIT`

## 脚本功能

- 每日触发小浣熊积分发放并核对北京时间当天的正整数积分账单。保留整数数字、等值整数浮点数和整数字符串；布尔值、非整数或非有限数值无法作为到账凭证。
- 查询今日积分入账；--query 只查询，不触发每日发放、不领取首次登录奖励；必要的认证续期和私密缓存写入仍可能发生。
- 分别领取首次电脑端和手机端登录奖励；保留独立台账及旧版台账兼容，已结算奖励不重复请求，--skip-onboarding 可关闭。
- 支持原有 token 和备注|token 输入，合入配套 refresh_token、可选组织身份 office_identity、临期五分钟自动续期、缓存优先与环境凭据兜底、轮换私密保存及认证失败后一次重试。
- 桌面请求携带官方客户端名 raccoon-work 与版本 v1.1.5；组织账号附加 X-Org-Code，个人账号不发送组织头。
- 换行多账号、独立错误隔离、--only N 按原序号筛选；任一执行账号失败整体非零退出。
- 显示官方返回的非秘密昵称、用户名、显示名或公开 UID；按账号输出带时间戳的编号阶段、耗时、统计和唯一 TASK_SUMMARY 机器记录。
- 青龙全局通知开关与任务名单选择，覆盖成功、部分失败、失败、配置错误和预演；兼容 Python、JavaScript 及原有 PushPlus、Bark、企业微信、钉钉加签、青龙接口后备链，通知异常不改变业务退出码。
- 完全断网且不读写业务文件的预演，通知仅模拟；独立 Python 标准库实现，正常校验 TLS、禁止重定向、限制响应大小和请求超时。
- 在现有开始时间行加任务启动图标，保留运行模式与兼容的日志字段。

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `RACCOON_TOKENS`

- 必填：是
- 敏感：是
- 获取或设置：在 https://xiaohuanxiong.com 完成本人登录后，从开发者工具网络面板中本站已登录请求的 Authorization 获取 access_token；从本人登录或续期响应的 data.access_token、data.refresh_token 以及可选的 data.office_identity/officeIdentity 获取配套值。也可自行查看官方桌面客户端本人 auth.json 的 access_token/accessToken、refresh_token/refreshToken、office_identity/officeIdentity 后私下复制；脚本不读取或依赖该文件、不调用其他登录脚本。不要粘贴 Cookie 或回调地址，不要分享凭据。
- 填写格式：每个非空行一个账号：token、备注|token、备注|token|refresh_token，或组织账号 备注|token|refresh_token|office_identity（无 refresh 时写 备注|token||office_identity）。支持 Bearer 前缀和整行引号，# 开头行忽略。备注、access、refresh、组织身份均只在各自字段首个 | 处拆分；不使用 &、@ 分隔账号。值为 personal 或空的组织身份按个人账号处理。建议配套填入 refresh，access 过期且没有 refresh 时需重新登录。

### 可选参数

### `RACCOON_TOKEN_FILE`

- 必填：否
- 敏感：否
- 获取或设置：可自行指定持久私密路径；默认脚本同目录 raccoon_tokens.json。轮换后的 refresh 仅保存本地，不打印；文件不可公开或提交。
- 填写格式：本地文件路径；原子写入权限 0600；缓存绑定原始配套凭据、组织身份与 HTTPS 站点，修改凭据后不复用旧绑定；不安全的旧序号缓存不跨账号导入。

### `RACCOON_STATE_FILE`

- 必填：否
- 敏感：否
- 获取或设置：可自行指定奖励台账路径；默认脚本同目录 raccoon_onboarding.json，保留已有台账可避免重复请求。
- 填写格式：本地文件路径；保留旧版 access 哈希台账，新增稳定凭据绑定键；损坏文件不覆盖。

### `RACCOON_MAIN_SITE_URL`

- 必填：否
- 敏感：否
- 获取或设置：通常无需配置，默认 https://xiaohuanxiong.com；仅在可信的同服务官方站点变更时手动调整。
- 填写格式：无用户名、密码、查询、片段或业务路径的 HTTPS 站点，可带端口。

### `RACCOON_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：离线验证时设置为 1。
- 填写格式：1 启用断网预演；0、false、no、off 或空值关闭。预演不访问接口、不读取或写入缓存和台账、不加载通知模块。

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
- 获取或设置：可选，指定本人青龙 notify.py 或 sendNotify.js 所在目录；也自动查找青龙标准目录。
- 填写格式：目录路径；优先 Python 通知，兼容 JavaScript 通知。通知缺失、超时或失败保留业务退出码。

### `PUSHPLUS_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：可选，在本人 PushPlus 控制台获取推送令牌；青龙通知不可用时依次尝试兼容渠道。
- 填写格式：本人推送令牌。

### `BARK_URL`

- 必填：否
- 敏感：是
- 获取或设置：可选，从本人 Bark 客户端复制推送地址。
- 填写格式：完整 HTTPS 推送地址，含个人推送密钥，不得公开。

### `WECOM_WEBHOOK`

- 必填：否
- 敏感：是
- 获取或设置：可选，在企业微信群机器人配置中复制地址或 key。
- 填写格式：HTTPS 机器人地址或机器人 key。

### `DINGTALK_WEBHOOK`

- 必填：否
- 敏感：是
- 获取或设置：可选，在钉钉群机器人配置中复制 Webhook。
- 填写格式：完整 HTTPS 机器人地址，含个人访问令牌。

### `DINGTALK_SECRET`

- 必填：否
- 敏感：是
- 获取或设置：可选，在同一个钉钉机器人配置中获取加签密钥；与 DINGTALK_WEBHOOK 配套。
- 填写格式：同一机器人加签密钥；未启用加签时留空。

### `QL_URL`

- 必填：否
- 敏感：否
- 获取或设置：可选，配置本人青龙的 HTTPS 地址；青龙通知模块不可用时兼容旧 HTTP 通知接口。
- 填写格式：HTTPS 面板地址；与 QL_TOKEN 配套。HTTP 明文地址会被拒绝。

### `QL_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：可选，从本人青龙授权配置中获取通知接口访问令牌；优先使用青龙通知模块。
- 填写格式：本人青龙接口令牌；与 QL_URL 配套，仅用于通知，不用于小浣熊认证。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号，支持 token、备注|token、备注|token|refresh_token、备注|token|refresh_token|office_identity；各字段只拆首个 |，保留后续内容。支持 Bearer 前缀；忽略 # 注释行，不使用 & 或 @ 分隔账号。各账号独立执行，任一账号失败则整体非零退出。

## 验证与兼容性

SHA-256 `81e31ea93f1b320b82ffe96e8933cb1168a2424f8587116fca21d40407dd18cc`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/d4bfc257a45d9e8d`。

## 副作用与风险

- 正常执行访问每日触发接口，可能发放当日积分。
- 正常执行分别请求电脑端、手机端首次登录奖励，可能增加账号积分；可用 --skip-onboarding 关闭。
- 需要续期时轮换登录凭据并将私密缓存原子写入本地；查询模式也可能发生此变更。
- 奖励核验后写入本地结算台账，避免重复领取请求。
- 通知选中且非预演时，向已配置的本人通知渠道发送脱敏统计。

## 许可证与来源

上游 `L0NE-6/Raccoon-Daily` / `raccoon_daily.py` / `1f74049b1273c8471efb410a23146f90a2d672a8`。
