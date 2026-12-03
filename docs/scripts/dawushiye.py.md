# 大物是也签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/dawushiye.py`
- 青龙命令：`python3 scripts/dawushiye.py`
- 建议 Cron：`7 8 * * *`
- 发布哈希：`748d6170b700acea62dc931ffd5e33cd1fb4bb3a95bcecf8b454ee7a2049433c`
- 许可证：`MIT`

## 脚本功能

- 大物是也微信小程序每日签到
- 签到前查询 GetMiniUserSignData 状态，并识别今日已签到
- 官方接口返回昵称等非秘密身份时直接展示以便核对账号
- 多账号按行处理；规范变量 DAWU_TOKEN（每行一个 Authorization）
- 完全断网预演 DAWU_DRY_RUN、HTTPS 超时、业务成功/已签到判定
- 脱敏时间轴日志、账号与任务统计、单行 TASK_SUMMARY 与青龙通知

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `DAWU_TOKEN`

- 必填：是
- 敏感：是
- 获取或设置：打开微信「大物是也」小程序，在开发者工具或抓包中找到 api.dawushiye.com 的签到请求，完整复制请求头 Authorization 的值（通常含 Bearer 前缀的 JWT）。在青龙环境变量中按每行一个账号填写；不要把真实令牌写入公开仓库、日志或通知。
- 填写格式：每行一个账号的 Authorization 原文；账号之间只用换行分隔，不使用 & 或 @

### 可选参数

### `DAWU_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：离线检查时设置；只校验配置并模拟查询/签到阶段，不访问网络、不改动签到状态、不真实发送通知。
- 填写格式：1、true、yes、on 开启完全断网预演；默认关闭

### `DAWU_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：可选：单次 HTTPS 请求超时秒数。
- 填写格式：5 到 60 的数字；默认 15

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

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每行一个 Authorization 令牌；账号独立处理，任一账号失败时整体以非零退出码结束

## 验证与兼容性

SHA-256 `748d6170b700acea62dc931ffd5e33cd1fb4bb3a95bcecf8b454ee7a2049433c`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/e787b4b7d6d30c4b`。

## 副作用与风险

- 向大物是也营销签到接口提交小程序签到，改变当日签到状态并可能增加积分
- 通知已启用且适配器可用时向青龙通知通道发送脱敏任务统计

## 许可证与来源

上游 `Transmigration-zhou/dawushiye-checkin` / `sign.py` / `c3b44d4b77f8e22fb0e16ec2fdea7407de14eda6`。
