# 米游社游戏签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/miyoushe_sign.py`
- 青龙命令：`python3 scripts/miyoushe_sign.py`
- 建议 Cron：`11 8 * * *`
- 发布哈希：`dfa8f39bb580c16d17094541d3c3afbd2ceb9e8d9f2e25568d6c7a7bed90bd2d`
- 许可证：`MIT`

## 脚本功能

- 使用 Cookie 或 stoken 准备网页签到凭证（可自动刷新 cookie_token）
- 查询账号绑定的原神 / 崩坏:星穹铁道 / 绝区零角色
- 为已绑定角色执行游戏月卡签到并展示奖励
- 可选按 game_biz 过滤仅签指定游戏
- 返回角色昵称等公开身份便于核对账号
- 不做社区米游币签到（上游已说明第三方社区签到接口不可用）
- 旧组合在 10:34 运行 python3 scripts/miyoushe_sign.py --mode legacy-combo，各平台读取原 QL_CHECKIN_ACCOUNTS 中自己的对象。
- 旧组合的 mihoyo 配置保留米游币分区、四款游戏和显式续期；原神指定角色模式保留 bbs_sign_reward 旧活动与独立时段。
- 旧命令 test 对应追加 --verify-only，核对官方会话。共享尾句应用于终端和脱敏通知。
- 规范入口保留 08:11；旧原神 UID 入口迁到 --mode role，保留 01:56 与原活动编号。自定义旧活动仍使用相应的原接口。
- 按角色、活动、协议及分区核对同日记录，回执不确定时仅等待人工核验。
- 原组合中米游币打卡只执行用户选择的分区，登录或限流保护中止后续动作。

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `MIYOUSHE_COOKIE`

- 必填：是（也可设置 `MIYOUSHE_ROLE_ACCOUNTS`、`MYS_ACCOUNTS`、`QL_CHECKIN_ACCOUNTS`）
- 敏感：是
- 获取或设置：在本人设备本地运行同仓 miyoushe_qr_login.py，使用米游社 App 扫码登录后，将生成的 Cookie 整串复制到青龙环境变量；也可从浏览器登录 user.mihoyo.com / act.mihoyo.com 后导出含 account_id 与 cookie_token（或 cookie_token_v2 系列）的 Cookie。不要把 Cookie 提交到公开仓库。stoken 形态可自动刷新 cookie_token。
- 填写格式：每个非空行一个账号的完整 Cookie 字符串（字段用分号分隔）。支持 account_id+cookie_token、account_id+cookie_token_v2 或含 stoken 的扫码 Cookie；可把 device_id=... 写进同一行。仅按换行分隔账号，不使用 &、@ 或逗号分隔账号。# 开头行忽略。

### 可选参数

### `MIYOUSHE_DEVICE_ID`

- 必填：否
- 敏感：是
- 获取或设置：可选。扫码登录时绑定的设备 ID；Cookie 行内已含 device_id 时优先用 Cookie 内值。混用设备 ID 可能导致登录失效。兼容旧名 DEVICE_ID。
- 填写格式：字母数字字符串；未设置且 Cookie 也无 device_id 时由脚本临时生成（仅适合网页 cookie_token 形态）。

### `MIYOUSHE_ONLY`

- 必填：否
- 敏感：否
- 获取或设置：可选。只签指定游戏，避免未使用游戏的请求。
- 填写格式：game_biz 列表，逗号分隔：hk4e_cn（原神）、hkrpg_cn（崩坏:星穹铁道）、nap_cn（绝区零）。留空表示签全部已绑定角色。

### `MIYOUSHE_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：可选。单次 HTTP 超时秒数。
- 填写格式：3–120 之间的整数，默认 15。

### `MIYOUSHE_GAME_GAP`

- 必填：否
- 敏感：否
- 获取或设置：可选。同一账号多个游戏签到之间的间隔，降低触发风控概率。
- 填写格式：0–30 之间的整数秒，默认 3；断网预演不睡眠。

### `MIYOUSHE_ACCOUNT_GAP`

- 必填：否
- 敏感：否
- 获取或设置：可选。多账号之间的间隔。
- 填写格式：0–60 之间的整数秒，默认 2；断网预演不睡眠。

### `MIYOUSHE_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：离线验证配置时设置为 1。
- 填写格式：1、true、yes、on 启用完全断网预演；0、false、no、off 或空值关闭。
- 迁移别名
  - `MYS_DRY_RUN`：旧角色入口断网预演。 格式：1 开启。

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

### `QL_CHECKIN_ACCOUNTS`

- 必填：否
- 敏感：是
- 获取或设置：本人旧组合的 米游社 授权配置；仅在组合迁移模式读取。
- 填写格式：每行一个旧 JSON 对象，保留 mihoyo 子对象和 enabled。

### `QL_CHECKIN_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：旧组合断网预演开关，仅作用于该兼容模式。
- 填写格式：1 开启。

### `MIYOUSHE_ROLE_ACCOUNTS`

- 必填：否
- 敏感：是
- 获取或设置：原神指定角色模式本人网页 Cookie 及官方角色编号。
- 填写格式：每行 UID,区服|完整 Cookie，国服区服默认 cn_gf01。
- 迁移别名
  - `MYS_ACCOUNTS`：旧角色入口兼容配置。 格式：同 MIYOUSHE_ROLE_ACCOUNTS。

### `MYS_ACT_ID`

- 必填：否
- 敏感：否
- 获取或设置：旧角色入口的本人官方活动编号。
- 填写格式：默认 e202009291139501，使用旧活动接口。

### `MIYOUSHE_COMMUNITY`

- 必填：否
- 敏感：否
- 获取或设置：仅在准备好本人 App 会话并希望打卡时开启米游币分区功能。
- 填写格式：1 开启，默认关闭。

### `MIYOUSHE_BBS_GIDS`

- 必填：否
- 敏感：否
- 获取或设置：选择米游币打卡分区。
- 填写格式：逗号分隔官方分区编号，默认 2,6,8。

### `MIYOUSHE_STATE_DIR`

- 必填：否
- 敏感：否
- 获取或设置：任务状态目录，用于同账号和同活动的去重。
- 填写格式：绝对路径，默认青龙 config/miyoushe-state。

### `QL_CHECKIN_REFRESH_AUTH`

- 必填：否
- 敏感：否
- 获取或设置：仅为旧组合米游社启用凭据轮换；更新可能使旧会话失效。
- 填写格式：1 开启。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号 Cookie。同一账号的 stoken/cookie_token/device_id 等字段写在同一行，用分号连接；仅按换行分隔账号。账号独立处理，任一失败则进程非零退出。

## 验证与兼容性

SHA-256 `dfa8f39bb580c16d17094541d3c3afbd2ceb9e8d9f2e25568d6c7a7bed90bd2d`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/132658a551b47b61`。

## 副作用与风险

- 提交原神每日签到领奖
- 提交崩坏:星穹铁道每日签到领奖
- 提交绝区零每日签到领奖
- 在使用 stoken 时向通行证接口换取新的 cookie_token（仅会话内使用，不写本地文件）
- 显式启用米游币后可写入本人社区分区打卡。
- 旧组合只有授权凭据续期后才会更新网页 Cookie。

## 许可证与来源

上游 `zyhqwq/sign-myself` / `mihoyo/miyoushe_sign.py` / `35c8def73338135c4bf72ad10fd939d2dea541d7`。
