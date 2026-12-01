# 洛谷每日打卡

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/luogu_auto_check_in.py`
- 青龙命令：`python3 scripts/luogu_auto_check_in.py`
- 建议 Cron：`32 7 * * *`
- 发布哈希：`ef0a5a912ec389f46a760188ad04fc3bb39aa9bf97d3cb7cc0ea2b9ea8f344c2`
- 许可证：`MIT`

## 脚本功能

- 在青龙设定的每日时段执行洛谷打卡，支持可配置的随机时间窗口。
- 逐个处理多个洛谷账号，区分本次打卡成功、今日已打卡和失败。
- 显示洛谷接口明确返回的安全账号身份，并输出脱敏日志和结构化任务统计。
- 离线预演时核验配置，正式运行可在所有账号处理结束后通过青龙发送一次汇总。

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `LUOGU_COOKIE`

- 必填：是
- 敏感：是
- 获取或设置：登录自己的洛谷账号，在浏览器开发者工具的网络面板刷新洛谷页面，选择发往 www.luogu.com.cn 的已登录请求，复制请求头中的 Cookie 值。迁移旧配置时可直接使用 cookie.json 中的 cookie 字段值。
- 填写格式：每行一个账号，整行填写 Cookie 请求头值。同一账号的多个键值对保留原来的分号，允许整行以 Cookie: 开头。

### 可选参数

### `LUOGU_HEADERS_JSON`

- 必填：否
- 敏感：否
- 获取或设置：默认使用内置请求头。需要兼容旧 header.json 时，仅复制其中的浏览器常规请求头。含登录凭据的字段填写到 LUOGU_COOKIE。
- 填写格式：填写键和值均为字符串的 JSON 对象。支持 Accept、Accept-Language、User-Agent、Origin、Referer、X-Requested-With、Sec-Ch-Ua、Sec-Ch-Ua-Mobile、Sec-Ch-Ua-Platform、Sec-Fetch-Dest、Sec-Fetch-Mode 和 Sec-Fetch-Site。Origin 与 Referer 限洛谷同源地址。

### `LUOGU_JITTER_MINUTES`

- 必填：否
- 敏感：否
- 获取或设置：填写旧 schedule.json 的 x 值，并把青龙定时设为原 hour、minute 指定时刻减去 x 分钟。默认 x 为 30，青龙每天 7:30 触发，打卡时间在 7:30 至 8:30 之间。
- 填写格式：填写 0 至 719 的整数，单位为分钟。填写 0 时在青龙触发后立即打卡。

### `LUOGU_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：需要离线预演时在青龙任务环境中手动启用。离线预演检查配置，跳过等待、请求与通知。
- 填写格式：填写 1 启用，留空或填写 0 时正式运行。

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
- 获取或设置：青龙通知接口不可用且需要从指定目录加载 notify.py 时，填写面板通知脚本所在目录。
- 填写格式：填写目录路径。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

LUOGU_COOKIE 每个非空行填写一个账号的完整 Cookie，按行依次处理。任一账号失败时整次任务返回非零退出码。

## 验证与兼容性

SHA-256 `ef0a5a912ec389f46a760188ad04fc3bb39aa9bf97d3cb7cc0ea2b9ea8f344c2`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/5ca27bc67826bfe2`。

## 副作用与风险

- 正式运行时为配置的洛谷账号执行当日打卡。
- 正式运行且已启用通知时，通过青龙已配置的渠道发送一条脱敏汇总。

## 许可证与来源

上游 `Luogu-Plugins/Luogu-Auto-Check-in` / `Luogu Auto Check-in/main.py` / `fa465365763977dbf3b10b05d84f9bc71df99b2e`。
