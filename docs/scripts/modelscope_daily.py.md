# ModelScope 魔搭每日签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/modelscope_daily.py`
- 青龙命令：`python3 scripts/modelscope_daily.py`
- 建议 Cron：`0 9 * * *`
- 发布哈希：`728e88b985a8dc3a6a6c5b0a1b2ca7d2d818ca143db4cb154a06c7005f6bf841`
- 许可证：`MIT`

## 脚本功能

- 国内站规范组保留每天 09:00 入口。按北京自然日回读签到魔粒账单，两类奖励都有明确正额记录时跳过登录，部分到账时在登录后最多回读两次以核齐每日活跃及阿里云绑定登录奖励。
- 国内站 Cookie 组保留原每天 06:00 的可调度入口。保留完整 Cookie、原站点请求头及独立超时配置，登录后最多回读三次。验收同日每日活跃或阿里云绑定登录任一类签到记录，展示本次新增、今日合计或已签到。
- 两组国内签到回读只匹配当日每日活跃及阿里云绑定登录的 EARN 账单，活动奖励不会误算为签到；支持保留两组各自凭据、运行顺序与验收方式。
- 国际站使用独立会话并按登录接口业务结果确认签到，同时提示无账单回读。规范组查询可用及总魔粒余额和今日推理用量；Cookie 组查询余额。签到成功状态独立于辅助查询。
- 保留 --query、--only N 和 --no-notify。--query 仅用于规范组，仍会调用可能触发签到的登录接口；--read-only 各组均跳过该接口，只查询账单、余额及用量。
- 保留旧变量兼容与分组调度，可用 --profile canonical、--profile cookie 或 --profile all 选择账号组。支持青龙手动执行。
- 显示登录接口返回且可公开的昵称、用户名、显示名称或公开标识。使用只读模式或跳过登录时以账号序号或配置备注标识。
- 请求启用标准库 HTTPS 校验、超时和大小限制，禁止重定向并区分凭据失效和风控。支持完全断网预演、账号隔离、阶段统计和单行 TASK_SUMMARY。
- 按开关生成并发送一次脱敏任务汇总。优先使用青龙系统通知，保留通知模块发现和规范组的 PushPlus、Bark、企业微信、钉钉兼容渠道。通知失败保留业务退出码。
- 补齐已有运行的阶段标签、启动图标或真实任务统计，保留原汇总键和退出码。

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `MODELSCOPE_ACCOUNTS`

- 必填：是（也可设置 `MODELSCOPE_CN_TOKENS` 或 `MODELSCOPE_INTL_TOKENS` 或 `MODELSCOPE_CN_TOKEN` 或 `MODELSCOPE_INTL_TOKEN` 或 `MODELSCOPE_COOKIES` 或 `MODELSCOPE_COOKIE`）
- 敏感：是
- 获取或设置：分别登录国内站 https://modelscope.cn 或国际站 https://www.modelscope.ai，按 F12 在应用或存储的 Cookie 中复制对应站点的 m_session_id 值。国内、国际会话须分别获取。
- 填写格式：每个非空行一个账号，使用 cn:备注|会话值 或 intl:备注|会话值。备注可留空，写作 cn:|会话值。只在首个 | 处分割，后续会话字符保留。此变量优先于四个旧站点变量，可与独立的 Cookie 组同时使用。

### 可选参数

### `MODELSCOPE_CN_TOKENS`

- 必填：否
- 敏感：是
- 获取或设置：兼容旧版：在国内站登录后，从开发者工具的 Cookie 中取得 m_session_id 值。规范配置优先使用 MODELSCOPE_ACCOUNTS。
- 填写格式：每个非空行一个账号，格式为 备注|会话值 或仅会话值；仅在首个 | 处分割，不再使用 & 或 @ 分隔账号。

### `MODELSCOPE_INTL_TOKENS`

- 必填：否
- 敏感：是
- 获取或设置：兼容旧版：在国际站登录后，从开发者工具的 Cookie 中取得 m_session_id 值。规范配置优先使用 MODELSCOPE_ACCOUNTS。
- 填写格式：每个非空行一个账号，格式为 备注|会话值 或仅会话值；仅在首个 | 处分割，不再使用 & 或 @ 分隔账号。

### `MODELSCOPE_CN_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容旧版国内站单账号，获取方式同国内站 Cookie；规范配置优先使用 MODELSCOPE_ACCOUNTS。
- 填写格式：仅填写一个 m_session_id 值；仅在规范变量及对应多账号变量均为空时生效。

### `MODELSCOPE_INTL_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容旧版国际站单账号，获取方式同国际站 Cookie；规范配置优先使用 MODELSCOPE_ACCOUNTS。
- 填写格式：仅填写一个 m_session_id 值；仅在规范变量及对应多账号变量均为空时生效。

### `MODELSCOPE_PROXY`

- 必填：否
- 敏感：是
- 获取或设置：可选，使用自己维护的可信代理地址，仅供规范组使用。未配置时沿用系统代理设置，Cookie 组始终沿用系统代理设置。
- 填写格式：HTTP 或 HTTPS 代理地址，可含代理认证信息，不会输出到日志。

### `MODELSCOPE_VERIFY_DELAY`

- 必填：否
- 敏感：否
- 获取或设置：自行设置规范组国内站两次到账回读之间的等待时间。
- 填写格式：整数秒，默认 2；范围限制为 0 至 30，非整数回退为 2。

### `MODELSCOPE_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：用于首次配置检查与完全断网预演；不代表真实业务成功。
- 填写格式：1、true、yes 或 on 启用。0、false、no 或 off 关闭。预演仅校验配置，不访问业务、通知或文本服务。

### `MODELSCOPE_NO_NOTIFY`

- 必填：否
- 敏感：否
- 获取或设置：需要关闭本脚本全部推送时设置；也可传入 --no-notify。
- 填写格式：1 关闭；覆盖青龙通知与全部兼容渠道。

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
- 获取或设置：可选，指定已安装的青龙通知模块目录。首选 QLAPI.systemNotify，未提供时查找可导入的 notify.send、指定目录、/ql/data/scripts 和 /ql/scripts。
- 填写格式：目录路径，包含 notify.py 或 sendNotify.js；JavaScript 通知仅在青龙已有 Node.js 时使用，业务脚本本身不依赖 Node.js。

### `PLUSPLUS_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：可选兼容渠道：登录 PushPlus 后在个人页面复制自己的推送令牌。
- 填写格式：仅填写令牌；受统一通知开关控制。

### `BARK_URL`

- 必填：否
- 敏感：是
- 获取或设置：可选兼容渠道：从自己的 Bark 客户端复制推送地址，含设备推送密钥。
- 填写格式：完整 HTTPS 推送基础地址；受统一通知开关控制。

### `WECOM_WEBHOOK`

- 必填：否
- 敏感：是
- 获取或设置：可选兼容渠道：在自己管理的企业微信群机器人设置中复制 Webhook。
- 填写格式：完整 HTTPS Webhook，或仅机器人 key；优先于 QYWX_TOKEN，受统一通知开关控制。

### `QYWX_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容企业微信旧参数，获取方式同群机器人 Webhook。
- 填写格式：完整 HTTPS Webhook 或机器人 key，仅在 WECOM_WEBHOOK 未配置时使用。

### `DINGTALK_WEBHOOK`

- 必填：否
- 敏感：是
- 获取或设置：可选兼容渠道：在自己管理的钉钉群机器人设置中复制 Webhook；仅支持原有无额外签名配置的机器人。
- 填写格式：完整 HTTPS Webhook；受统一通知开关控制。

### `MODELSCOPE_COOKIES`

- 必填：否
- 敏感：是
- 获取或设置：浏览器登录 https://www.modelscope.cn，在开发者工具网络面板选择本站已登录请求，复制包含 m_session_id 的 Cookie 请求头。不要使用模型调用 API Key；会话失效后重新登录获取。
- 填写格式：每个非空行一个国内账号。支持完整 Cookie、Cookie: 前缀、m_session_id=会话值或裸会话值。保留本行的其它 Cookie 字段。两组同时选择同一国内会话时仅执行规范组。仅当该变量没有非空行时，才读取旧变量 MODELSCOPE_COOKIE。
- 迁移别名
  - `MODELSCOPE_COOKIE`：旧版国内站 Cookie 输入，获取方式与 MODELSCOPE_COOKIES 相同。仅当规范 Cookie 变量没有非空行时读取。 格式：与 MODELSCOPE_COOKIES 使用同一格式，每个非空行填写一个账号。

### `MODELSCOPE_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：可选，默认 30；按网络状况设置单次网络操作超时。
- 填写格式：5 至 120 的整数秒，默认 30，仅用于 Cookie 组的业务请求。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号，规范组依原顺序运行，随后运行国内站 Cookie 组。相同地区和实际会话值仅执行一次；两组同时配置时以规范组优先，凭据字段各自独立。规范组使用 cn:备注|会话值 或 intl:备注|会话值，保留首个 | 后的凭据内容；Cookie 组支持完整请求头。任一账号失败则整体非零退出。--only N 按所选组的原始配置顺序选取账号。

## 验证与兼容性

SHA-256 `728e88b985a8dc3a6a6c5b0a1b2ca7d2d818ca143db4cb154a06c7005f6bf841`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/2d3c603c8a58ed00`。

## 副作用与风险

- 签到及旧查询模式所用的登录信息接口可能触发当日签到和领取魔粒；国内规范组普通签到在两类奖励均已到账时跳过此请求。
- 通知开启时向青龙或已配置的兼容渠道发送脱敏任务汇总。

## 许可证与来源

上游 `L0NE-6/ModelScope-Daily` / `modelscope_daily.py` / `19f2c88f26f16aab074f91877cd0820ae12b8007`。
