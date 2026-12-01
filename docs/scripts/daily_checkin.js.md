# 每日积分签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/daily_checkin.js`
- 青龙命令：`node scripts/daily_checkin.js`
- 建议 Cron：`30 11 * * *`
- 发布哈希：`345d96bbfcbf3f8a6b55fd268411827c43b4c3edae4cba855a3b129f5a5ce435`
- 许可证：`MIT`

## 脚本功能

- 支持 WorkBuddy 和 Trae Work CN 的每日签到，每轮可选择一个产品。
- 先查询当日签到状态，已完成时跳过领取。领取结果不明确时复查状态。
- 根据接口返回展示可公开的账号身份、积分及签到进度。
- 独立处理同一产品的多个账号，提供断网预演、时间轴日志和结构化汇总。
- 按开关和名单发送青龙任务通知，可选写入兼容的脱敏状态文件。
- 原每日积分签到的 DuMate 账号合入 scripts/dumate_daily.py。混合产品账号表中原用 --only dumate 定时的任务，将现有 DuMate 调度改为 python3 scripts/dumate_daily.py --include-daily-checkin。
- 输出逐账号进度与每步结果，结束后发送一条含计数和耗时的汇总。

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `DAILY_CHECKIN_ACCOUNTS`

- 必填：是
- 敏感：是
- 获取或设置：使用本人已登录客户端的官方签到请求。WorkBuddy 从 copilot.tencent.com 的签到请求复制 Bearer 后面的值以及 X-User-Id，也可自行查看本人在 Windows 本地应用数据目录中 CodeBuddyExtension/Data/Public/auth/workbuddy-desktop.info 的 auth.accessToken 和 account.uid。Trae Work CN 从 api.trae.cn 的签到请求复制 Cloud-IDE-JWT 后面的值及 x-device-id，设备标识必须是本人客户端已注册的数字标识，也可在本人客户端日志的 ICDRS 设备注册记录中查看。凭据失效时在对应官方客户端重新登录并更新青龙变量。不要将凭据粘贴到日志、群聊或工单。
- 填写格式：每个非空行填写一个账号，以第一个竖线分隔产品标识和单行 JSON 对象。原 dumate 行由专用脚本读取。workbuddy 行填写 uid 和 token。trae 行填写 deviceId 和 token。所有字段值均为字符串。引号和反斜杠按 JSON 规则转义。

### 可选参数

### `DAILY_CHECKIN_PRODUCT`

- 必填：否
- 敏感：否
- 获取或设置：按本次青龙任务使用的产品填写。账号只有一种产品时可留空。也可传入 --only 指定本轮产品。
- 填写格式：workbuddy 或 trae。原 dumate 选择只显示迁移提示。每次运行只执行所选产品。

### `DAILY_CHECKIN_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：需要断网检查账号格式及日志时设置为 1，也可使用 --dry-run。
- 填写格式：1、true、yes 或 on 开启预演。正式运行时留空。

### `CHECKIN_BASE_DIR`

- 必填：否
- 敏感：否
- 获取或设置：需要旧版状态文件供本地工具读取时，填写青龙运行用户可写的目录。
- 填写格式：目录路径。配置后在正式运行结束时写入脱敏 state.json，默认留空。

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
- 获取或设置：青龙通知脚本位于自定义目录时，填写 sendNotify.js 所在目录。
- 填写格式：目录路径。使用青龙默认通知入口时留空。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行填写一个账号。凭据随账号保存在同一行，每轮只执行一个产品的账号。各账号独立校验和执行，任一失败使本轮非零退出。 原 DuMate 行由专用脚本处理。

## 验证与兼容性

SHA-256 `345d96bbfcbf3f8a6b55fd268411827c43b4c3edae4cba855a3b129f5a5ce435`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/6668281a78cdb694`。

## 副作用与风险

- 正式运行时提交所选产品的签到并领取相应积分。
- 正式运行时按全局开关和名单向青龙通知渠道发送一次脱敏汇总。
- 正式运行期间创建产品级临时互斥锁，正常结束后清理。
- 配置 CHECKIN_BASE_DIR 后，正式运行时更新本地脱敏状态文件。

## 许可证与来源

上游 `Wang-JQ77/daily-auto-checkin` / `daily-checkin.js` / `7fab388664acfdfb27b90360791caccae27afc6c`。
