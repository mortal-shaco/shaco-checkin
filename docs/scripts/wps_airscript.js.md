# 腾讯 ima 签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/wps_airscript.js`
- 青龙命令：`node scripts/wps_airscript.js`
- 建议 Cron：`31 10 * * *`
- 发布哈希：`b9d36e0fef62d55fb0c2ee258af55d70cfff0c08a1772d92c3704c4306c2ecad`
- 许可证：`MIT`

## 脚本功能

- 本人腾讯 ima 账号刷新登录、查询今日活动、提交每日签到，并领取官方明确显示可领的满签奖励。
- 保留原 AI 打卡机每日 10:31（31 10 * * *）和账号环境变量。旧混合账号名单中，腾讯 ima 继续用本文件，其余产品行显示迁移提示。
- 同一份配置的 ima UID 或访问会话一致时跳过重复操作。遇服务验证、HTTP 403 或 HTTP 429 停止后续步骤。
- 原 WorkBuddy 命令迁为 `python3 scripts/workbuddy_daily.py --aidaka-workbuddy`，TraeWork 迁为 `python3 scripts/trae_checkin.py --aidaka-trae`，Qoder 迁为 `QODER_MODE=aidaka node scripts/qoder_airscript.js`。各账号可沿用原 10:31 调度和私有名单。
- 登录会话、活动查询、每日签到、满签奖励各自输出进度、耗时和结果。脱敏通知和终端最后一行使用同一句随机文本。

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `AIDAKA_ACCOUNTS`

- 必填：是
- 敏感：是
- 获取或设置：本人已登录腾讯 ima 客户端，取得本人的 ima_uid、ima_guid、refresh_token，uid_type 可选。
- 填写格式：逐行填写 platform=ima JSON 或 ima|JSON；兼容三个旧平台行显示迁移提示。保留可选 Server酱、PushPlus、企业微信机器人。

### 可选参数

### `WPS_AIRSCRIPT_ACCOUNTS`

- 必填：否
- 敏感：是
- 获取或设置：兼容别名：仅当未设置 AIDAKA_ACCOUNTS 且未使用账号文件时读取；获取方式与 AIDAKA_ACCOUNTS 相同。
- 填写格式：与 AIDAKA_ACCOUNTS 相同。

### `AIDAKA_CHECKIN_ACCOUNTS`

- 必填：否
- 敏感：是
- 获取或设置：兼容别名：仅当 AIDAKA_ACCOUNTS 与 WPS_AIRSCRIPT_ACCOUNTS 皆为空且未使用账号文件时读取。
- 填写格式：与 AIDAKA_ACCOUNTS 相同。

### `AIDAKA_ACCOUNTS_FILE`

- 必填：否
- 敏感：是
- 获取或设置：使用本人私有 JSONL 文件。设置后优先于环境变量，共享给 Qoder 规范入口时使用 0600 权限。
- 填写格式：本地私有文件路径；每行一个账号 JSON（含 platform）或 platform|{json}。

### `AIDAKA_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：需要断网验证配置时手动设置；正式执行时删除或设为 0。
- 填写格式：1、true、yes、on 表示完全断网预演；其他值或未设置表示正式执行。预演不访问业务接口、不写回账号文件、不投递真实通知。

### `AIDAKA_TIMEOUT_MS`

- 必填：否
- 敏感：否
- 获取或设置：需要调整单次 HTTP 超时时间时手动设置。
- 填写格式：1000 至 120000 的整数毫秒；缺省或非法值使用 30000。

### `AIDAKA_ACCOUNT_GAP_MS`

- 必填：否
- 敏感：否
- 获取或设置：需要调整账号间间隔时手动设置；对应上游账号间隔以降低风控。
- 填写格式：0 至 60000 的整数毫秒；缺省 1500。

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
- 获取或设置：青龙通知工具不在默认目录时，填写本机 sendNotify.js 或 notify.py 所在目录。
- 填写格式：本地目录路径。依次尝试指定目录与 /ql/data/scripts、/ql/scripts 下的 sendNotify.js，再尝试 notify.py；通知失败只记录脱敏状态。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每行一个腾讯 ima 账号；支持 JSON 对象及 ima|JSON，保留旧混合名单中其他产品的迁移提示。

## 验证与兼容性

SHA-256 `b9d36e0fef62d55fb0c2ee258af55d70cfff0c08a1772d92c3704c4306c2ecad`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/ea3ec6764f1fef21`。

## 副作用与风险

- 向 ima.qq.com 刷新本人已授权会话，提交可确认的每日签到及满签奖励领取。
- 仅在任务上架且原通知开关允许时发送脱敏结果。

## 许可证与来源

上游 `a1007479270/aidaka` / `wps-airscript/checkin.js` / `7bf15f9330e7ce7114aa519880b4bc71b11c4275`。
