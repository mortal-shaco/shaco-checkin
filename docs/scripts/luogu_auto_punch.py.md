# 洛谷每日打卡

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/luogu_auto_punch.py`
- 青龙命令：`python3 scripts/luogu_auto_punch.py`
- 建议 Cron：`27 11 * * *`
- 发布哈希：`6c995ad9e8a19fcc34a0ea2f532259c4893a01e21ba651d27f34584c2b78dd56`
- 许可证：`GPL-3.0`

## 脚本功能

- 使用洛谷网页会话每日打卡，区分打卡成功、今日已打卡、预演跳过和失败。
- 保留读取首页会话校验字段后提交 POST 的默认流程，以及需要三项 Cookie 和明确业务结果的 GET 兼容方式。
- 使用 LUOGU_ACCOUNTS 时默认用两项 Cookie 直接 GET。HTTP 状态为 200 时验证整数业务码 200 或 201，分别识别打卡成功或今日已打卡。可显式选择 POST，沿用首页校验流程。
- 支持按实际换行配置多账号，兼容带编号的旧变量、COOKIE、三项拆分凭据和两项 Cookie 的旧版账号变量，支持设置每次 HTTPS 请求的超时。
- 时间轴日志显示洛谷官方响应提供的公开账号身份，账号凭据和原始响应均脱敏。支持完全断网的配置预演、机器可读结果和单行 TASK_SUMMARY。
- 在所有账号处理结束后，根据青龙通知开关和名单汇总结果。正式运行发送一次脱敏汇总，预演仅显示本地通知预览。优先调用青龙通知接口，兼容 notify.py 和可用的 sendNotify.js。
- 旧 luogu_auto_check_in.py 用户保留现有完整洛谷网页会话，设置 GET_FULL 后继续直接打卡。整数回执 200 和 201 分别确认成功及今日已完成。
- 保留 11:27 的规范定时。迁移原 07:32 时段时可在青龙唯一作业中改定时，GET_FULL 可配置随机时间窗口及普通同源请求头。
- 每轮对已提交的相同洛谷账号去重。遇登录失效、人机校验或重定向立即停止该账号，遇限流停止本轮后续业务请求。

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `LUOGU_COOKIE`

- 必填：是
- 敏感：是
- 获取或设置：在浏览器登录自己的洛谷账号。打开开发者工具的网络面板，刷新洛谷首页，选择发往 www.luogu.com.cn 的首页请求，在请求标头中复制 Cookie 的完整值。会话过期时重新登录并更新该值。使用下列旧版凭据时可留空。
- 填写格式：每个非空行填写一个账号的完整 Cookie 请求头值，省略标头名。各字段用半角分号分隔，字段名与值按第一个等号分隔。为此变量选择 GET 时，每个账号须包含 __client_id、_uid 和 _C3VK。 可带 Cookie: 前缀。使用完整 Cookie 的 GET_FULL 流程时保留该账号原有全部字段。

### 可选参数

### `COOKIE_1`

- 必填：否
- 敏感：是
- 获取或设置：使用与 LUOGU_COOKIE 相同的网页取值方法。兼容 COOKIE_0 和其他数字编号。LUOGU_COOKIE 未提供账号时读取。
- 填写格式：每个带编号的变量填写一个账号的完整 Cookie 请求头值。跳过空值，按编号升序执行，编号可以不连续。

### `COOKIE`

- 必填：否
- 敏感：是
- 获取或设置：使用与 LUOGU_COOKIE 相同的网页取值方法。LUOGU_COOKIE 和带编号变量均未提供账号时读取。
- 填写格式：每个非空行填写一个账号的完整 Cookie 请求头值。

### `LUOGU_UID`

- 必填：否
- 敏感：是
- 获取或设置：从浏览器中同一洛谷账号的 Cookie 请求头取得 _uid 的值。LUOGU_COOKIE、带编号变量和 COOKIE 均未提供账号时，与 LUOGU_CLIENT_ID 和 LUOGU_C3VK 配套使用。
- 填写格式：单行填写 _uid 的值，三项须同时填写。

### `LUOGU_CLIENT_ID`

- 必填：否
- 敏感：是
- 获取或设置：从浏览器中同一洛谷账号的 Cookie 请求头取得 __client_id 的值。LUOGU_COOKIE、带编号变量和 COOKIE 均未提供账号时，与 LUOGU_UID 和 LUOGU_C3VK 配套使用。
- 填写格式：单行填写 __client_id 的值，三项须同时填写。

### `LUOGU_C3VK`

- 必填：否
- 敏感：是
- 获取或设置：从浏览器中同一洛谷账号的 Cookie 请求头取得 _C3VK 的值。LUOGU_COOKIE、带编号变量和 COOKIE 均未提供账号时，与 LUOGU_UID 和 LUOGU_CLIENT_ID 配套使用。
- 填写格式：单行填写 _C3VK 的值，三项须同时填写。

### `LUOGU_ACCOUNTS`

- 必填：否
- 敏感：是
- 获取或设置：在浏览器登录 www.luogu.com.cn，在开发者工具的网站 Cookie 中复制同一账号的 __client_id 和 _uid。其他凭据变量均为空时读取此变量。
- 填写格式：每个非空行填写一组 __client_id|_uid，按第一个竖线分隔，两段依次为至少八个字符的 __client_id 和纯数字 _uid。也可填写同时含这两个字段的 Cookie 文本，此处只读取这两个字段。账号之间使用实际换行，支持以井号开头的注释行。

### `LUOGU_PUNCH_METHOD`

- 必填：否
- 敏感：否
- 获取或设置：在青龙环境变量中按需指定打卡方式。使用 LUOGU_ACCOUNTS 时默认直接 GET，其他凭据默认先读取首页再 POST。 从 luogu_auto_check_in.py 迁移时填写 GET_FULL，继续使用原完整 Cookie 直接打卡。
- 填写格式：留空沿用相应凭据的默认方式。可填 POST 或 GET。LUOGU_ACCOUNTS 只提供两项 Cookie，如需让 POST 流程使用完整 Cookie，请填写 LUOGU_COOKIE。使用其他凭据时，GET 需要 __client_id、_uid 和 _C3VK。 使用原完整 Cookie 直接 GET 时填写 GET_FULL；此模式不取用 LUOGU_ACCOUNTS 的拆分值。

### `LUOGU_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：在青龙环境变量中按需设置每次 HTTPS 请求的超时秒数。
- 填写格式：填写 5 至 60 之间的有限数字，可包含小数。留空时使用 LUOGU_ACCOUNTS 的任务默认为 15 秒，使用其他凭据的任务默认为 20 秒。 GET_FULL 默认 10 秒。

### `LUOGU_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：需要离线检查配置时在青龙中启用。预演只校验配置，允许通知时在本地日志中显示脱敏预览。
- 填写格式：填 1、true、yes 或 on 启用离线预演。填 0、false、no、off 或留空用于正式运行。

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
- 获取或设置：使用自定义青龙通知模块时，指定模块所在目录。也会查找 /ql/data/scripts 和 /ql/scripts。
- 填写格式：填写包含 notify.py 或 sendNotify.js 的目录路径。仅在青龙通知接口和 Python 通知入口均不可用，而且环境具备 Node.js 时使用 sendNotify.js。

### `LUOGU_HEADERS_JSON`

- 必填：否
- 敏感：否
- 获取或设置：仅 GET_FULL 模式使用。迁移旧 header.json 时可填常规请求头，实际登录值留在 LUOGU_COOKIE。
- 填写格式：键值均为字符串的 JSON 对象。支持 Accept、Accept-Language、同源 Origin 和 Referer、X-Requested-With。可保留旧浏览器设备提示字段用于迁移，这些字段不会发送。

### `LUOGU_JITTER_MINUTES`

- 必填：否
- 敏感：否
- 获取或设置：仅 GET_FULL 模式使用。触发后会在 0 至该设置两倍的分钟范围内随机等待。若继续使用旧时段，在唯一作业中填写 32 7 * * *。
- 填写格式：填写 0 至 719 的整数分钟，默认 30，填 0 则立即打卡。离线预演不会等待。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

依次读取 LUOGU_COOKIE、带编号的 COOKIE_0 等变量、COOKIE、三项拆分凭据、LUOGU_ACCOUNTS。使用首组提供账号或拆分凭据的配置。LUOGU_COOKIE、COOKIE 和 LUOGU_ACCOUNTS 按实际换行配置，带编号变量各填一个账号，三项拆分凭据合配一个账号。逐账号独立执行，任一账号失败时整体以非零退出码结束。

## 验证与兼容性

SHA-256 `6c995ad9e8a19fcc34a0ea2f532259c4893a01e21ba651d27f34584c2b78dd56`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/8defabeea1bc6845`。

## 副作用与风险

- 正式运行会向洛谷提交每日打卡，可能更新账号当天的打卡记录。
- 正式运行时，通知已启用且入口可用后，通过青龙配置的渠道发送一条脱敏汇总。

## 许可证与来源

上游 `Vectg/Luogu-Sign` / `luogu-auto-punch.py` / `817c7eace818b9b9ff3409b5e4bb4de86016775c`。
