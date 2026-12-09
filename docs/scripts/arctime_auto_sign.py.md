# Arctime每日签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/arctime_auto_sign.py`
- 青龙命令：`python3 scripts/arctime_auto_sign.py`
- 建议 Cron：`56 8 * * *`
- 发布哈希：`ee5bb6b603aba808a4494a121f9e4eebee13b88898eec330d071f3a6d9b2db5e`
- 许可证：`MIT`

## 脚本功能

- 使用用户名密码登录 Arctime 移动站个人中心
- 查询当前积分并执行每日签到领取积分
- 识别今日已签到状态并视为业务完成
- 多账号逐行独立处理与失败汇总
- 完全断网预演、时间轴日志与单行 TASK_SUMMARY
- 青龙脱敏通知及全局通知开关
- 账号进度、最终汇总、通知与结构化记录只使用脱敏账号身份，保留原账号选择和接口参数。
- Arctime 登录、积分签到及会话仅通过官方同源 HTTPS 访问，拒绝跳往其他站点或明文地址。

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `ARCTIME_ACCOUNTS`

- 必填：是（也可同时设置 `ARCTIME_USERNAME` 和 `ARCTIME_PASSWORD`）
- 敏感：是
- 获取或设置：使用本人 Arctime（https://m.arctime.cn）注册账号的用户名与登录密码。规范变量值为空或只有空白时，可同时填写 ARCTIME_USERNAME 与 ARCTIME_PASSWORD。切勿将凭据写入公开仓库或日志。
- 填写格式：每个非空行一个账号：用户名|密码；仅按第一个竖线分割，密码中后续竖线原样保留；支持空行与 # 注释；不要用 & 或 @ 分隔账号

### 可选参数

### `ARCTIME_USERNAME`

- 必填：否
- 敏感：是
- 获取或设置：兼容单账号别名：填写 Arctime 登录用户名；仅当 ARCTIME_ACCOUNTS 为空且同时提供 ARCTIME_PASSWORD 时生效。
- 填写格式：单个用户名字符串

### `ARCTIME_PASSWORD`

- 必填：否
- 敏感：是
- 获取或设置：兼容单账号别名：填写对应登录密码；仅当 ARCTIME_ACCOUNTS 为空且同时提供 ARCTIME_USERNAME 时生效。
- 填写格式：单个密码字符串

### `ARCTIME_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：自定义单次 HTTP 请求超时秒数
- 填写格式：5 到 60 的数字秒，默认 20

### `ARCTIME_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：需要完全断网预演、只校验配置时手动设置为 1
- 填写格式：1/true/yes/on 启用预演；默认实际执行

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
- 获取或设置：仅当青龙通知脚本不在默认路径时，设为 notify.py 或 sendNotify.js 所在目录
- 填写格式：本地目录绝对路径

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

ARCTIME_ACCOUNTS 中每个非空行是一个独立账号，格式为 用户名|密码（仅按第一个竖线分割）；各账号独立登录与签到，任一账号失败时进程整体非零退出

## 验证与兼容性

SHA-256 `ee5bb6b603aba808a4494a121f9e4eebee13b88898eec330d071f3a6d9b2db5e`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/3c8ee1df1aee7324`。

## 副作用与风险

- 实际执行时向 Arctime 建立登录会话（仅内存，不落盘）
- 实际执行时触发每日签到，可能增加账户积分并改变当日签到状态
- 启用青龙通知时会向已配置渠道发送脱敏任务汇总

## 许可证与来源

上游 `TYHH1323/zdqd` / `arctime_auto_sign.py` / `196288112544bb4fcc969cbd186ec9cfcd0c4dfc`。
