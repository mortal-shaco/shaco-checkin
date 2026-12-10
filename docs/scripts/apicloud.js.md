# APICloud每日签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/apicloud.js`
- 青龙命令：`node scripts/apicloud.js`
- 建议 Cron：`12 9 * * *`
- 发布哈希：`64271ec40b578194d90a914b35940daf5dd0aae1cceb0044ee45efe00cacd50d`
- 许可证：`MIT`

## 脚本功能

- 使用 APICloud 登录 Cookie 提交每日签到（POST /api/user/checkin）。
- 识别签到成功与今日已签到；展示官方返回的非敏感昵称/用户名/公开 UID（若有）。
- 支持每行一个 Cookie 多账号，兼容上游 COOKIE 变量名。
- 可选自定义签到 URL 与请求超时。
- 按青龙全局开关与脚本名单发送脱敏通知，通知失败保留业务退出码。
- 完全断网预演：校验 Cookie 格式、模拟阶段与通知摘要，不发起业务或通知网络请求。
- 提供中文时间轴日志、编号阶段、耗时、逐账号与全局统计，以及唯一单行 TASK_SUMMARY JSON。

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `APICLOUD_COOKIE`

- 必填：是
- 敏感：是
- 获取或设置：浏览器登录 https://www.apicloud.com 后，打开开发者工具 Network，找到发往 www.apicloud.com 的已登录请求，复制完整 Cookie 请求头值（通常含 ul_token、connect.sid）。勿使用他人 Cookie，勿写入公开仓库、日志或通知。
- 填写格式：每个非空行一个账号 Cookie。可不含 Cookie: 前缀。可选「备注|cookie」，只在首个竖线处拆分。不使用 & 或 @ 分隔账号。去除行首尾空白和 Cookie: 前缀后，完全相同的有效 Cookie 仅处理首次出现的账号，重复行记为跳过。
- 迁移别名
  - `COOKIE`：兼容上游配置字段名。仅在 APICLOUD_COOKIE 为空或全为空白时读取，沿用原值即可。 格式：每行一个完整 Cookie，规则同 APICLOUD_COOKIE。

### 可选参数

### `APICLOUD_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：需要断网验证配置时手动设置；正式执行时删除或设为 0。
- 填写格式：1、true、yes、on 表示完全断网预演；其他值或未设置表示正式执行。预演不访问 APICloud、不签到、不投递真实通知。

### `APICLOUD_TIMEOUT_MS`

- 必填：否
- 敏感：否
- 获取或设置：需要调整单次 HTTP 超时时间时手动设置。
- 填写格式：1000 至 60000 的整数毫秒；缺省或非法值使用 15000。

### `APICLOUD_CHECKIN_URL`

- 必填：否
- 敏感：否
- 获取或设置：官方签到地址变更时手动覆盖；一般可留空。
- 填写格式：完整 HTTPS URL；缺省为 https://www.apicloud.com/api/user/checkin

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

APICLOUD_COOKIE（或兼容 COOKIE）每个非空行一个账号 Cookie；可选备注仅按第一个竖线分割。账号逐个独立签到，任一账号失败则整体非零退出，其余账号继续执行。有效且完全相同的规范化 Cookie 只处理首次出现的账号；重复行保留原备注及序号并记为跳过。

## 验证与兼容性

SHA-256 `64271ec40b578194d90a914b35940daf5dd0aae1cceb0044ee45efe00cacd50d`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/5abd6992fd7b03aa`。

## 副作用与风险

- 正式运行时向 APICloud checkin 接口提交每日签到，可能更新账号签到状态或积分。
- 启用通知且非预演时，通过青龙 notify 发送脱敏账号统计。

## 许可证与来源

上游 `fstg0504/apicloudsignin` / `app.js` / `4b091e769a333bf18f904cc2950a60fde760a278`。
