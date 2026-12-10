# HiFiTi与HiFiHi签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/hifiti_checkin.py`
- 青龙命令：`python3 scripts/hifiti_checkin.py`
- 建议 Cron：`14 1 * * *`
- 发布哈希：`8149d87e7c4a0b8e42c1e3a1edd87dc33deb86b5ebac4c94b77143426fea5b50`
- 许可证：`MIT`

## 脚本功能

- HiFiTi 每日签到与明确业务结果核验
- HiFiHi 每日签到与明确业务结果核验
- 兼容原凭据参数和旧版值格式，完整 Cookie 不截断
- 每行一个账号，两个站点与不同账号之间隔离会话
- 保留每天 06:30 的计划、随机启动等待和同站点账号间等待
- 读取官方非敏感昵称、用户名或公开身份字段并显示，禁止凭据片段充当身份
- 完全断网预演、配置检查、按账号阶段日志与单行结构化任务汇总
- 成功、部分失败、失败、配置错误和预演均生成脱敏通知摘要，真实模式通过可用青龙通知模块发送，预演仅模拟发送
- 同一登录账号归一化后只执行一次，日志和已上架通知汇总使用相同尾句。

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `HIFITI_COOKIE`

- 必填：是（也可设置 `HiFiTi_COOKIE` 或 `HIFIHI_COOKIE`）
- 敏感：是
- 获取或设置：用于 HiFiTi。登录本人 https://www.hifiti.com/ 账号后复制该站点的 Cookie。也可只填旧名 HiFiTi_COOKIE。两者同时填写时先读取规范名，再读取旧名，同站重复凭据保留首条。只运行 HiFiHi 时，可仅设置 HIFIHI_COOKIE。
- 填写格式：每个非空行一个账号；填写完整 Cookie（字段之间使用分号），兼容旧版仅填写 cloudmusic.net 的值；字段值中的等号完整保留。
- 迁移别名
  - `HiFiTi_COOKIE`：HiFiTi 入口旧参数，保留原行格式。 格式：每个非空行一个账号；填写完整 Cookie（字段之间使用分号），兼容旧版仅填写 cloudmusic.net 的值；字段值中的等号完整保留。

### 可选参数

### `HIFIHI_COOKIE`

- 必填：否
- 敏感：是
- 获取或设置：用于 HiFiHi。在浏览器登录本人 https://hifihi.com/ 账号，从该站点已登录请求复制完整 Cookie。只运行 HiFiHi 时仅设置此项即可。两站同时运行时，各站使用自己的 Cookie。
- 填写格式：每个非空行一个账号；完整 Cookie 或旧版 cloudmusic.net 的值，不使用 & 或 @ 分隔账号。

### `HIFITI_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：青龙环境变量中设置为 1 开启断网预演。
- 填写格式：1/0、true/false、yes/no 或 on/off；默认 0。预演不请求站点或通知服务，不等待。

### `RANDOM_SIGNIN`

- 必填：否
- 敏感：否
- 获取或设置：在青龙环境变量中按需配置随机启动等待；默认保留上游 true。
- 填写格式：1/0、true/false、yes/no 或 on/off；多个账号时生效。

### `MAX_RANDOM_DELAY`

- 必填：否
- 敏感：否
- 获取或设置：青龙环境变量中设置随机启动等待上限，默认 3600 秒。
- 填写格式：非负整数，实际最大等待 3600 秒；设置 0 关闭启动等待。

### `QINGLONG_NOTIFY`

- 必填：否
- 敏感：否
- 获取或设置：青龙通知总开关，仅对上架脚本有效。显式设置后覆盖脚本选择列表。
- 填写格式：留空或 auto 按默认和选择列表；1、true、yes、on 开启全部上架脚本；0、false、no、off 关闭全部。

### `QINGLONG_NOTIFY_DIR`

- 必填：否
- 敏感：否
- 获取或设置：若面板通知模块不在默认脚本目录，可设置其所在目录；独立运行无需配置。
- 填写格式：包含 notify.py 或 sendNotify.js 的目录路径，仅用于可选青龙通知。

### `QINGLONG_NOTIFY_SCRIPTS`

- 必填：否
- 敏感：否
- 获取或设置：可选脚本选择列表；设置后仅允许匹配的上架脚本推送。
- 填写格式：用逗号、空格、分号或换行分隔 catalog ID、scripts/相对路径、文件名或文件名通配符；* 匹配全部上架脚本，空值关闭全部。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

HiFiTi 使用 HIFITI_COOKIE，兼容 HiFiTi_COOKIE。HiFiHi 使用独立的 HIFIHI_COOKIE。两个站点均一行一个账号，同站内相同 Cookie 只执行一次。

## 验证与兼容性

SHA-256 `8149d87e7c4a0b8e42c1e3a1edd87dc33deb86b5ebac4c94b77143426fea5b50`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/7e9bef2404a0d5b3`。

## 副作用与风险

- 向 HiFiTi 提交每日签到
- 向 HiFiHi 提交每日签到
- 真实模式按全局通知开关向青龙配置的渠道发送脱敏任务通知

## 许可证与来源

作者自有来源 `candidates/7e9bef2404a0d5b3/hifiti_checkin.py`。
