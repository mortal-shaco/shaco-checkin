# AI IDE 每日签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/ai_ide.py`
- 青龙命令：`python3 scripts/ai_ide.py`
- 建议 Cron：`0 11 * * *`
- 发布哈希：`c32fc4b13236534804b598bfc385759492c92c60cc48392a4a85069957fd42f0`
- 许可证：`MIT`

## 脚本功能

- WorkBuddy 签到状态预检、每日幂等签到、积分与连续天数展示及令牌到期提示
- Trae CN 状态预检、读取重试及单次签到领取，附积分余额和最早到期查询
- Qoder 国内版只筛选积分领取类活动，逐项领取、核对幂等回放并汇总已确认奖励
- 两组逐行账号配置并用、旧参数兼容、按账号停领及按来源筛选产品
- Trae 和 Qoder 可按来源显式启用续期，兼容原有私有缓存与锁定写入
- 官方公开账号身份展示、时间轴脱敏日志、断网预演及青龙一次性摘要通知
- 签到或积分领取结果不明时只回读状态，同一账号或活动每轮至多提交一次领取

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `AI_IDE_ACCOUNTS`

- 必填：是（也可设置 `AI_CHECKIN_ACCOUNTS`、`WORKBUDDY_ACCESS_TOKEN`、`TRAE_TOKEN`）
- 敏感：是
- 获取或设置：登录本人官方客户端并在开发者工具的网络面板查看对应请求。WorkBuddy 查看 billing 签到请求并复制 Authorization 中 Bearer 后的值。Trae CN 查看 checkin_credits 签到请求并复制 Authorization 中 Cloud-IDE-JWT 后的值及本人用户编号。Qoder 国内版查看 campaigns 请求并复制 Bearer 后的值及 Cosy-MachineId、Cosy-MachineToken、Cosy-MachineCode、Cosy-MachineType。
- 填写格式：每个非空行一个 JSON 对象。必填 service（workbuddy、trae 或 qoder）和 token。Trae 另填 uid 或 user_id，region 默认 CN。Qoder 另填 machine_id 及 device 对象，内含 machineToken、machineCode、machineType 字符串。可选 refresh_token、expires_at、布尔值 excluded 和渠道标签 channel。可与 AI_CHECKIN_ACCOUNTS 同时配置。 若该行只用于停领，可保留 service、对应服务范围及完全相同的 token，并设置 excluded 为 true。

### 可选参数

### `AI_CHECKIN_ACCOUNTS`

- 必填：否
- 敏感：是
- 获取或设置：在本人已登录客户端的开发者工具网络面板取得对应接口请求凭据。WorkBuddy 取 billing 请求 Authorization 的 Bearer 值；Trae 取 checkin_credits 请求 Cloud-IDE-JWT 值和本人用户 ID；Qoder 取 campaigns 请求 Bearer 及 Cosy-MachineId、Cosy-MachineToken、Cosy-MachineCode、Cosy-MachineType。禁止分享或提交凭据。
- 填写格式：每个非空行一个 JSON 对象。必填 service（workbuddy、trae 或 qoder）和 token。Trae 另填 user_id 或 uid，region 仅支持 CN。Qoder 另填 machine_id 及 device 对象，内含 machineToken、machineCode、machineType。可选布尔值 excluded、refresh_token、带时区的 ISO expires_at 和渠道标签 channel。可与规范账号变量同时配置。 若该行只用于停领，可保留 service、对应服务范围及完全相同的 token，并设置 excluded 为 true。

### `WORKBUDDY_ACCESS_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从 WorkBuddy 官方签到请求头取得访问令牌，兼容旧配置；优先使用 AI_IDE_ACCOUNTS。
- 填写格式：每个非空行一个令牌，去掉 Authorization 的方案前缀。默认仅在两组 JSON 账号变量均为空时读取。可用 AI_IDE_LEGACY_PROFILE 指定归属。

### `WORKBUDDY_UID`

- 必填：否
- 敏感：是
- 获取或设置：从同账号官方资料获得，仅兼容旧配置，不作为日志身份。
- 填写格式：配套用户编号按令牌顺序逐行对应。规范来源要求行数一致。

### `TRAE_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：从 Trae CN 官方请求头取得 Cloud-IDE-JWT 后值，兼容旧配置。
- 填写格式：每个非空行一个令牌，去掉 Authorization 的方案前缀。默认仅在两组 JSON 账号变量均为空时读取。可用 AI_IDE_LEGACY_PROFILE 指定归属。

### `TRAE_USER_ID`

- 必填：否
- 敏感：是
- 获取或设置：从本人 Trae 登录资料取得 userId；未提供时尝试解析令牌用户声明用于请求头，不视为已认证身份。
- 填写格式：配套用户编号按令牌顺序逐行对应。可以从令牌的用户字段补全缺失值。规范来源提供本变量时要求行数一致。

### `TRAE_REGION`

- 必填：否
- 敏感：否
- 获取或设置：按本人 Trae 服务区域设置。
- 填写格式：旧 Trae 令牌配置的区域，默认 CN。旧 AI 签到来源仅支持 CN。

### `WORKBUDDY_DOMAIN`

- 必填：否
- 敏感：否
- 获取或设置：按本人 WorkBuddy 官方账号选择服务域名。规范账号只向官方中国站发送凭据，旧 AI 签到账号保留官方中国站和国际站的选择。
- 填写格式：默认 www.codebuddy.cn。为旧 AI 签到账号可设 www.codebuddy.com。两组并用时此国际站设置只用于旧 AI 签到账号。

### `CHECKIN_REFRESH`

- 必填：否
- 敏感：否
- 获取或设置：需要续期时手动启用并在账号提供 refresh_token。避免与运行中的客户端共用刷新会话，以免轮换影响客户端登录。
- 填写格式：仅作用于规范账号来源。默认关闭，设为 1、true、yes 或 on 启用。Trae 剩余不超过 24 小时、Qoder 不超过 72 小时或有效期未知时尝试续期。

### `CHECKIN_STATE_FILE`

- 必填：否
- 敏感：是
- 获取或设置：指定自行管理的专用凭据缓存，父目录应私有，不得指向客户端登录态或共享文件。
- 填写格式：仅规范账号来源读取。与 CHECKIN_REFRESH 一起显式配置才允许续期写入，文件须归当前用户所有且仅本人可访问，创建权限为 0600。预演不读写。

### `CHECKIN_HTTP_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：可选，按网络状况手动设置。
- 填写格式：整数 1 至 120，默认 30 秒。

### `CHECKIN_MAX_RETRY`

- 必填：否
- 敏感：否
- 获取或设置：可选，按网络状况手动设置。
- 填写格式：WorkBuddy 请求次数为 1 至 20 的整数，默认 14。

### `CHECKIN_TRAE_MAX_RETRY`

- 必填：否
- 敏感：否
- 获取或设置：可选，按网络状况手动设置。
- 填写格式：Trae 签到领取请求次数为 1 至 20 的整数，默认 4。

### `CHECKIN_RETRY_WAIT_MIN`

- 必填：否
- 敏感：否
- 获取或设置：可选，按网络状况手动设置。
- 填写格式：整数 0 至 300，默认 15 秒。下限不得大于上限。旧 AI 签到账号保留业务限流时的递增等待。

### `CHECKIN_RETRY_WAIT_MAX`

- 必填：否
- 敏感：否
- 获取或设置：可选，按网络状况手动设置。
- 填写格式：整数 0 至 300，默认 30 秒。下限不得大于上限。旧 AI 签到账号保留业务限流时的递增等待。

### `CHECKIN_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：本地检查参数和执行计划时设置。
- 填写格式：1、true、yes、on 启用；默认正式运行。预演不调用网络、通知通道，也不读写缓存。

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
- 获取或设置：可选，指定青龙 notify.py 所在目录；默认尝试导入 notify.send 和青龙标准路径。
- 填写格式：可选的青龙通知组件目录。优先调用 QLAPI.systemNotify，接口不可用时再尝试青龙通知模块。投递问题保留业务退出码。

### `CHECKIN_REFRESH_STATE`

- 必填：否
- 敏感：是
- 获取或设置：自行指定专用私有状态文件位置；启用后才允许刷新令牌及安全持久化。文件应仅供本任务访问，勿提交或放入订阅目录。
- 填写格式：仅作用于旧 AI 签到账号来源。路径非空且账号有 refresh_token 才允许续期。父目录须已存在，文件须归当前用户所有且仅本人可访问，创建权限为 0600。保存采用文件锁和原子替换，预演不读写。

### `AI_CHECKIN_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：离线验证时设为 1。
- 填写格式：与 CHECKIN_DRY_RUN 等效，设为 1、true、yes 或 on 时，所有账号断网预演且不读写缓存。

### `AI_IDE_SERVICES`

- 必填：否
- 敏感：否
- 获取或设置：迁移时按原规范任务的筛选设置填写，仅作用于规范账号来源。
- 填写格式：逗号分隔的 workbuddy、trae、qoder 列表，默认运行已配置的产品。全局命令行筛选仍生效。

### `AI_CHECKIN_SERVICES`

- 必填：否
- 敏感：否
- 获取或设置：迁移时按旧 AI 签到任务的筛选设置填写，仅作用于旧 AI 签到账号来源。
- 填写格式：逗号分隔的 workbuddy、trae、qoder 列表，默认运行已配置的产品。全局命令行筛选仍生效。

### `AI_IDE_LEGACY_PROFILE`

- 必填：否
- 敏感：否
- 获取或设置：两份旧任务的令牌别名共用同名环境变量。若仍使用独立的旧别名，请手动指定这些别名属于哪个来源。
- 填写格式：可设 ai-ide 或 ai-checkin。仅当所选来源无 JSON 账号时读取别名。未指定时两组 JSON 均空才读取，通常归规范来源，只有旧 AI 签到设置生效时归旧来源。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号，两套设置各用自己的凭据和续期权限。同一服务范围内，对可确认的重复账号先检查明确停领，任一行停领则整组跳过。多条凭据均可用时优先规范来源，已有有效凭据时跳过过期重复配置。任一账号失败整体非零退出。

## 验证与兼容性

SHA-256 `c32fc4b13236534804b598bfc385759492c92c60cc48392a4a85069957fd42f0`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/81e41cede93b9ced`。

## 副作用与风险

- 正式执行时领取 WorkBuddy 每日签到积分
- 正式执行时领取 Trae CN 每日签到积分
- 正式执行时领取 Qoder 可领取的积分活动权益，跳过订阅优惠
- 本账号来源显式启用续期时轮换 Trae 或 Qoder 会话并更新其指定的私有缓存
- 启用青龙通知时投递一次脱敏摘要

## 许可证与来源

上游 `LiSeafood/ai-ide-checkin` / `checkin.py` / `2c7c9eaff484c45e539dd15288551b4166604032`。
