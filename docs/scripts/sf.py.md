# 顺丰快递积分任务

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/sf.py`
- 青龙命令：`python3 scripts/sf.py`
- 建议 Cron：`16 1 1 1 1`
- 发布哈希：`c0bece2b2c42ef3ea2dc47013e8ede823ebec366e7dfd28dcab21840bab94e2d`
- 许可证：`MIT`

## 脚本功能

- 使用分享登录凭据获取账号会话并显示官方返回的昵称、用户名或公开用户编号
- 自动签到、统计连续签到天数并显示签到礼包名称与有效期
- 查询积分任务列表并解析直接任务代码或跳转链接内任务编号
- 执行明确允许的日常积分任务，跳过非日常任务及已完成任务
- 领取已执行任务的积分奖励并统计获得积分
- 查询当前可用积分
- 支持换行多账号、旧账号字段及显式旧配置文件输入
- 完全断网预演、分阶段脱敏日志、账号统计及单行结构化任务汇总
- 正式运行向青龙通知模块提交脱敏汇总，通知失败保持业务退出码

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `SF_ACCOUNTS`

- 必填：是
- 敏感：是
- 获取或设置：在自己顺丰 App 打开积分福利页面，通过自己的抓包工具读取 /mcs-mimp/share/app/shareLogin 请求的 sign 查询参数；读取后续积分请求头 channel、deviceid 和可选 User-Agent。填入 sign、channel、device_id、user_agent 字段。凭据到期后重新获取，勿分享原始请求。
- 填写格式：每个非空行一个 JSON 对象，必填字符串字段 sign、channel、device_id；可选字符串字段 user_agent、account_name。账号只按换行分隔，字段内容完整保留。

### 可选参数

### `SF_CONFIG`

- 必填：否
- 敏感：是
- 获取或设置：可选兼容输入：显式填写自己旧 token.json 文件的位置，不依赖上游项目目录；SF_ACCOUNTS 非空时优先使用。
- 填写格式：文件路径，文件结构为 sf.accounts 数组，沿用 sign、channel、device_id、user_agent、account_name 字段。

### `SF_TASK_CODES`

- 必填：否
- 敏感：否
- 获取或设置：在自己的积分任务列表响应 taskTitleLevels 中读取 taskCode，或从 buttonRedirect 的 _ug_view_param 中读取 taskId。先确认任务仅为允许的日常积分动作；不可加入花费积分、下单、修改资料或发布内容任务。
- 填写格式：逗号分隔任务代码，默认空；空时仅签到、任务查询和积分查询。非日常任务始终跳过。

### `SF_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：青龙环境变量中设为 1 启用断网预演。
- 填写格式：1 启用；0、false、no、off 或空值关闭。

### `QINGLONG_NOTIFY`

- 必填：否
- 敏感：否
- 获取或设置：青龙通知总开关，仅对上架脚本有效。显式设置后覆盖脚本选择列表。
- 填写格式：留空或 auto 按默认和选择列表；1、true、yes、on 开启全部上架脚本；0、false、no、off 关闭全部。

### `QINGLONG_NOTIFY_DIR`

- 必填：否
- 敏感：否
- 获取或设置：可选指定青龙 notify.py 所在目录；否则尝试导入 notify，再检查 /ql/data/scripts 和 /ql/scripts。
- 填写格式：本地目录路径；通知缺失或失败不改变业务退出码。

### `QINGLONG_NOTIFY_SCRIPTS`

- 必填：否
- 敏感：否
- 获取或设置：可选脚本选择列表；设置后仅允许匹配的上架脚本推送。
- 填写格式：用逗号、空格、分号或换行分隔 catalog ID、scripts/相对路径、文件名或文件名通配符；* 匹配全部上架脚本，空值关闭全部。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号 JSON 对象；同账号配套 sign、channel、device_id 放在同一行。各账号独立处理，任一账号失败则整体非零退出。旧配置数组按元素独立处理。

## 验证与兼容性

SHA-256 `c0bece2b2c42ef3ea2dc47013e8ede823ebec366e7dfd28dcab21840bab94e2d`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/c231dec461782853`。

## 副作用与风险

- 分享登录创建账号会话
- 签到并领取签到礼包
- 按显式任务代码允许清单提交日常任务完成记录
- 领取任务积分奖励
- 正式运行发送青龙汇总通知

## 许可证与来源

上游 `Cat-zaizai/ZaiZaiCat-Checkin` / `script/sf/main.py` / `d6a334e43d0a0c8f41b039cd410be33593efc35b`。
