# 龙湖天街签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/longhu.py`
- 青龙命令：`python3 scripts/longhu.py`
- 建议 Cron：`5 8 * * *`
- 发布哈希：`3cfb531ce589e854d1303bded4e9f7c24e35bad1b8a981093892d6d8555cc215`
- 许可证：`MIT`

## 脚本功能

- 合并两个龙湖天街会员入口的同一小程序活动签到。保留 08:05 默认 Python 任务，旧 01:39 迁移到 python3 scripts/longhu.py --legacy-lottery。
- 保留成长值与珑珠查询、APP 独立活动 auto/manual/off。会话过期需在官方入口重新授权。旧 01:39 模式保留小程序活动、自选活动及显式开启的免费抽奖。
- 统一 LONGHU_ACCOUNTS，合并旧 LONG_FOR_TOKEN 和同会员重复记录。兼容原有 token|dx_token 格式，使用本人正常登录会话。
- 读取日历后才提交一次正常签到。遇服务验证、风控、限流或跨域跳转立即停止后续活动，不重放验证字段。
- 保留原通知开关、排期和通知名单别名。输出脱敏账号、每阶段耗时、任务统计及一个 TASK_SUMMARY，通知和终端共享尾句。
- 可使用 --legacy-auth-check 只读核验日月湖本人身份，直接使用 LONGHU_RYH_TOKEN 或沿用原检查的 LONG_FOR_TOKEN。需要客户端凭据时按本人正常官方请求填写 LONGHU_RYH_CLIENT_KEY。

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `LONGHU_ACCOUNTS`

- 必填：是（也可设置 `LONG_FOR_TOKEN`）
- 敏感：是
- 获取或设置：使用本人在龙湖天街官方 App 或小程序正常登录所得的会员会话。
- 填写格式：每个非空行一个本人会员 Token，支持旧 token|dx_token 形态。旧设备字段仅核对配置。
- 迁移别名
  - `LONG_FOR_TOKEN`：兼容本人旧小程序会话，两个变量合并并按 Token 和官网会员身份去重。 格式：每个非空行一个账号凭据，不使用 & 或 @ 分隔；同一值发送为 lmToken 与 X-LF-UserToken。

### 可选参数

### `LONGHU_APP_CHECKIN`

- 必填：否
- 敏感：否
- 获取或设置：此开关控制 08:05 默认调度的 APP 独立活动。
- 填写格式：auto 仅在日历明确显示未签时正常签到，manual 只读状态并提示，off 跳过。遇官方验证停止。

### `LONGHU_BU_CODE`

- 必填：否
- 敏感：否
- 获取或设置：可选：业务线代码，一般保持默认即可；抓包可见 X-LF-Bucode / X-LF-Bu-Code。
- 填写格式：默认 C20400

### `LONGHU_CHANNEL`

- 必填：否
- 敏感：否
- 获取或设置：可选：渠道代码，一般保持默认即可；抓包可见 X-LF-Channel。
- 填写格式：默认 C2

### `LONGHU_UA`

- 必填：否
- 敏感：否
- 获取或设置：可选：自定义 User-Agent；不填则使用维护版默认小程序 UA。
- 填写格式：完整 UA 字符串

### `LONGHU_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：可选：单次 HTTPS 请求超时秒数。
- 填写格式：3 到 120 的数字；默认 20

### `LONGHU_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：开启全部模式的断网预演，包括主任务、旧抽奖和日月湖只读检查。脚本按 LONGHU_DRY_RUN、LONG_FOR_DRY_RUN 顺序读取首个非关闭值。
- 填写格式：1、true、yes、on 开启。留空、0、false、no、off 跳过当前变量。两者均关闭时正式运行，选中的其他值触发配置错误。
- 迁移别名
  - `LONG_FOR_DRY_RUN`：兼容旧预演变量，同样作用于全部模式。 格式：与 LONGHU_DRY_RUN 相同。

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
- 获取或设置：可选指定青龙 notify.py 或 sendNotify.js 所在目录；失败不改变业务退出码。
- 填写格式：目录路径；还会尝试 /ql/data/scripts 与 /ql/scripts

### `LONG_FOR_ENABLE_LOTTERY`

- 必填：否
- 敏感：否
- 获取或设置：旧 01:39 调度迁移到 python3 scripts/longhu.py --legacy-lottery 后生效。
- 填写格式：0 或 1，默认 0

### `LONG_FOR_SIGN_ACTIVITY`

- 必填：否
- 敏感：否
- 获取或设置：旧 01:39 调度迁移到 python3 scripts/longhu.py --legacy-lottery 后生效。
- 填写格式：数字字符串

### `LONG_FOR_LOTTERY_ACTIVITY`

- 必填：否
- 敏感：否
- 获取或设置：旧 01:39 调度迁移到 python3 scripts/longhu.py --legacy-lottery 后生效。
- 填写格式：数字字符串

### `LONGHU_MEMBER_CLIENT_KEY`

- 必填：否
- 敏感：是
- 获取或设置：本人官网正常会话已获分配的 会员查询 客户端标识可填；服务明确要求验证时停止。
- 填写格式：可选，仅发往龙湖官方网关对应接口。

### `LONGHU_TASK_CLIENT_KEY`

- 必填：否
- 敏感：是
- 获取或设置：本人官网正常会话已获分配的 活动 客户端标识可填；服务明确要求验证时停止。
- 填写格式：可选，仅发往龙湖官方网关对应接口。

### `LONGHU_RYH_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：本人日月湖小程序正常登录会话，仅供只读日月湖模式。
- 填写格式：每行一个本人 Token。

### `LONGHU_RYH_CLIENT_KEY`

- 必填：否
- 敏感：是
- 获取或设置：服务要求时填写本人官方日月湖客户端正常请求中的 X-Gaia-Api-Key。
- 填写格式：完整字段值，可留空。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

规范及旧变量按行合并。同一 Token 或可核验的同一会员合并。

## 验证与兼容性

SHA-256 `3cfb531ce589e854d1303bded4e9f7c24e35bad1b8a981093892d6d8555cc215`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/b4130175dc0a855e`。

## 副作用与风险

- 使用本人正常登录的会员会话查询本人资料、成长值、珑珠与签到活动日历。会话过期后在官网重新登录。
- 确认未签到后最多提交一次该活动。仅显式开启旧抽奖时提交抽奖签到，在业务已确认有免费机会后尝试一次。
- 按原有通知开关发送脱敏汇总。断网预演不执行任何真实业务。

## 许可证与来源

作者自有来源 `candidates/b4130175dc0a855e/longhu.py`。
