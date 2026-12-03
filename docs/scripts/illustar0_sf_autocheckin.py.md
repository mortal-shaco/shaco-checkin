# SF轻小说签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/illustar0_sf_autocheckin.py`
- 青龙命令：`python3 scripts/illustar0_sf_autocheckin.py`
- 建议 Cron：`16 9 * * *`
- 发布哈希：`dd0e4e26f4862d900de616c552c9f53d0a8e18032c0f6d56d1aac74aca5e03a1`
- 许可证：`MIT`

## 脚本功能

- 每天 09:16 使用本人菠萝包轻小说 App 会话校验登录，查询火券与 VIP，并依据服务端回执确认每日签到。
- 阅读、听书以及任务 4/5/17 请在菠萝包 App 真实使用后领取。签到仅携带当日信息，阅读秒数为零。
- 本人会话的可选授权和 sfsecurity 按原值传入。遇服务验证、限流、风控或会话无效时结束当前账号。
- 断网预演、脱敏阶段日志与耗时、账号和任务分项统计、唯一 TASK_SUMMARY，以及与通知同句的随机尾句。

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `SFACG_COOKIE`

- 必填：是
- 敏感：是
- 获取或设置：登录 SF轻小说（菠萝包）App，抓包访问 api.sfacg.com 的请求，复制完整 Cookie（至少包含 session_APP 与 .SFCommunity）。多账号时每行一个账号；同一账号若需单独 sfsecurity，写成 Cookie值|sfsecurity完整值（仅按第一个 | 分割）。
- 填写格式：每行一个账号 Cookie；可选 Cookie|sfsecurity

### 可选参数

### `SFACG_AUTHORIZATION`

- 必填：否
- 敏感：是
- 获取或设置：填写本人正常 App 会话实际发出的 Authorization 请求头。
- 填写格式：完整请求头值，旧纯 Basic base64 格式仍可用。

### `SFACG_SFSECURITY`

- 必填：否
- 敏感：是
- 获取或设置：填写本人正常 App 会话实际发出的 sfsecurity 请求头。同一账号可以在 Cookie 行用 | 后缀覆盖。
- 填写格式：完整头值，按原值传递。

### `SFACG_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：设为 1/true/yes/on 开启完全断网预演，不发起任何业务网络请求。
- 填写格式：1/true/yes/on 或 0/false/no/off

### `SFACG_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：可选。单次 HTTP 请求超时秒数，默认 20。
- 填写格式：5 到 60 的整数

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
- 获取或设置：可选。自定义 notify.py / sendNotify.js 所在目录。
- 填写格式：绝对或相对目录路径

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每行一个本人 Cookie，可用首个 | 追加该会话的 sfsecurity；重复会话只执行一次。

## 验证与兼容性

SHA-256 `dd0e4e26f4862d900de616c552c9f53d0a8e18032c0f6d56d1aac74aca5e03a1`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/11d080ed77bec3d2`。

## 副作用与风险

- 正式运行时向菠萝包轻小说提交每日签到，可能改变当日签到状态。
- 已上架且青龙通知选中时发送脱敏汇总。

## 许可证与来源

上游 `Illustar0/SF_AutoCheckIn` / `CheckIn.py` / `0a4af5015e664060003f7ce6f332c884221b9e14`。
