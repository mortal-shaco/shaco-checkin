# HDSky签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/mian.py`
- 青龙命令：`python3 scripts/mian.py`
- 建议 Cron：`20 9 * * *`
- 发布哈希：`80a4d4209f815ccea71daf732af7555a45a24b90595be7b1d7b6572eac082f89`
- 许可证：`MIT`

## 脚本功能

- 读取本人 HDSky 首页，核对登录与可确认的今日签到状态。
- 论坛签到要求人工验证码，请在官网完成。兼容 HDSKY_COOKIE、HDSKY_COOKIES 与原浏览器 Cookie 对象。
- 按时段输出脱敏账号、阶段耗时、失败原因和独立账号及任务统计，通知与终端同尾句。

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `HDSKY_COOKIE`

- 必填：是（也可设置 `HDSKY_COOKIES`）
- 敏感：是
- 获取或设置：浏览器登录 https://hdsky.me 后，打开开发者工具网络面板，刷新任意站内页面，复制发往 hdsky.me 的请求 Cookie 完整值（通常含 c_secure_uid、c_secure_pass、c_secure_login 等）。每个非空行填写一个账号。也可填写一行上游风格的 JSON 对象（含 cookies 字段或直接为 c_secure_* 映射）。不要把真实 Cookie 写入公开仓库、日志或通知。
- 填写格式：每行一个 Cookie 字符串（内部分号分隔键值对）或一行 JSON；账号之间只用换行分隔，不使用 & 或 @

### 可选参数

### `HDSKY_COOKIES`

- 必填：否
- 敏感：是
- 获取或设置：兼容别名：仅当 HDSKY_COOKIE 为空时生效，格式与规范变量相同。
- 填写格式：每行一个 Cookie 或 JSON；与 HDSKY_COOKIE 二选一

### `HDSKY_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：离线检查时设置；只校验配置并模拟签到阶段，不访问网络、不改动签到状态、不真实发送通知。
- 填写格式：1、true、yes、on 开启完全断网预演；默认关闭

### `HDSKY_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：可选：单次 HTTPS 请求超时秒数。
- 填写格式：5 到 60 的数字；默认 20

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

每个非空行一个本人浏览器 Cookie；相同会话合并。

## 验证与兼容性

SHA-256 `80a4d4209f815ccea71daf732af7555a45a24b90595be7b1d7b6572eac082f89`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/71c961d59b5546a3`。

## 副作用与风险

- 正式任务使用官网正常会话读取个人状态。
- 按原青龙通知设置发送脱敏状态汇总。

## 许可证与来源

上游 `xxlgenius/hdsky-auto-sign-in` / `mian.py` / `643376edc2e6914ebc1f575edf4c5d0f8b2c9913`。
