# Fa米家每日签到与发米粒查询

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/ck_fmapp.py`
- 青龙命令：`python3 scripts/ck_fmapp.py`
- 建议 Cron：`57 1 * * *`
- 发布哈希：`9ca736e537598b3eb6fdaa49a9669e719fe5b65129059307e27c088dc92db7b0`
- 许可证：`MIT`

## 脚本功能

- 每日 App 签到并显示下一次及累计签到发米粒奖励信息
- 查询并原样显示官方返回的非敏感账号昵称
- 查询发米粒余额
- 每行一个 JSON 账号，保留上游四个凭据字段及三个可选请求头默认值
- 完全断网预演、分阶段脱敏日志、账号统计及单行 TASK_SUMMARY 结构化结果
- 正式运行调用青龙通知发送器发送脱敏任务总结，支持全局关闭
- 兼容 FMAPP_ACCOUNTS 旧变量和 blackBox、deviceId、fmVersion、userAgent 字段别名
- 支持 FMAPP_TIMEOUT 1 至 60 秒；原 FMAPP 默认 15 秒、旧 FMAPP_ACCOUNTS 默认 10 秒
- 旧 Fa米家脚本 ID 和文件名仍可选择青龙通知
- 识别授权失效、服务验证与限流；验证或限流后停止本轮后续业务请求。
- 归一化后重复的凭据仅运行一次；日志和已上架通知使用同一条汇总尾句。

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `FMAPP`

- 必填：是（也可设置 `FMAPP_ACCOUNTS`）
- 敏感：是
- 获取或设置：在自己的手机登录 Fa米家 App，使用本人授权的抓包工具查看 fmapp.chinafamilymart.com.cn 的 App 请求头。将 token、cookie、blackBox、deviceId 分别填入 token、cookie、blackbox、device_id；可从同一请求头获取 fmVersion、os、User-Agent，分别填入可选字段 fmversion、os、useragent。不要公开或分享抓包内容，登录失效后重新获取。
- 填写格式：每个非空行为一个 JSON 对象，必须包含非空字符串 token、cookie、blackbox、device_id。同一账号的全部凭据合并在该对象中；Cookie 中的分号、&、@ 等字符按 JSON 字符串原样保存，不用于账号分隔。可选字段 fmversion 默认 2.2.3、os 默认 ios、useragent 默认 Fa；字段值不可含换行。
- 迁移别名
  - `FMAPP_ACCOUNTS`：可继续单独使用旧名单。两份名单按 FMAPP、FMAPP_ACCOUNTS 的顺序合并。token、cookie、blackbox、device_id 归一化后四项完全相同时保留首条，其余账号分别执行。 格式：每个非空行一个 JSON 账号对象，兼容 blackBox、deviceId、fmVersion、userAgent 字段别名。

### 可选参数

### `FMAPP_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：在青龙环境变量中手动设置。
- 填写格式：1 启用完全断网预演；默认 0 正式执行。预演校验账号配置和请求构造，不签到、不查询、不实际发送通知，不代表真实业务成功。

### `QINGLONG_NOTIFY`

- 必填：否
- 敏感：否
- 获取或设置：青龙通知总开关，仅对上架脚本有效。显式设置后覆盖脚本选择列表。
- 填写格式：留空或 auto 按默认和选择列表；1、true、yes、on 开启全部上架脚本；0、false、no、off 关闭全部。

### `QINGLONG_NOTIFY_DIR`

- 必填：否
- 敏感：否
- 获取或设置：使用自定义青龙通知模块目录时设置，通常无需配置。
- 填写格式：包含 notify.py 或 sendNotify.js 的本机目录；也会自动检查可导入的 notify 模块及 /ql/data/scripts、/ql/scripts。通知不可用不改变业务退出码。

### `FMAPP_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：在青龙环境变量中按网络情况设置。
- 填写格式：1 至 60 秒；FMAPP 默认 15 秒，旧 FMAPP_ACCOUNTS 默认 10 秒。

### `QINGLONG_NOTIFY_SCRIPTS`

- 必填：否
- 敏感：否
- 获取或设置：可选脚本选择列表；设置后仅允许匹配的上架脚本推送。
- 填写格式：用逗号、空格、分号或换行分隔 catalog ID、scripts/相对路径、文件名或文件名通配符；* 匹配全部上架脚本，空值关闭全部。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行填写一个账号 JSON 对象；账号逐个独立执行，某个账号配置或业务失败不阻止后续账号，任一账号失败时整体非零退出。

## 验证与兼容性

SHA-256 `9ca736e537598b3eb6fdaa49a9669e719fe5b65129059307e27c088dc92db7b0`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/b448219b57620cb7`。

## 副作用与风险

- 向 Fa米家提交每日签到，按服务端规则更新签到记录并发放发米粒

## 许可证与来源

作者自有来源 `candidates/b448219b57620cb7/ck_fmapp.py`。
