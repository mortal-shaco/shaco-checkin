# 百度网盘签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/checkin_baiduwp.py`
- 青龙命令：`python3 scripts/checkin_baiduwp.py`
- 建议 Cron：`1 11 * * *`
- 发布哈希：`a6edeb9639387c68c3b8f961c6eadb9f615629be61eaec05b08c09dd2a00058a`
- 许可证：`MIT`

## 脚本功能

- 每日会员成长值签到
- 每日获取题目并提交接口提供的答案
- 查询会员等级与当前成长值
- 保留完整 Cookie 与单个 BDUSS 两种凭据输入，支持逐行多账号
- 离线配置检查和任务预演
- 逐阶段脱敏日志、账号统计和单行 TASK_SUMMARY 结构化汇总
- 按全局开关及脚本名单调用青龙通知，通知故障保留业务退出码
- 接口提供非敏感昵称、用户名或公开 UID 时显示账号身份
- 用 BAIDUWP_TASKS 选择签到、答题或会员查询，默认仅执行这三项网页任务
- 识别旧订阅的 Cookie、预演开关和随机延迟设置
- 在通知摘要和 TASK_SUMMARY 中报告每项任务的结果与实际查询值
- 旧独立入口 scripts/baiduwangpan_checkin.py 已合并。原 02:27 的任务迁移到 scripts/checkin_baiduwp.py，并只保留一条青龙任务。若使用每日任务聚合的 BAIDUWP 账号行，可取出 Cookie 填入 BAIDUWP_COOKIE，并移除聚合配置中该账号的 BAIDUWP 行，避免重复执行。
- 两套 Cookie 环境变量同时配置时合并不同账号，按解析出的 BDUSS 值去重。相同账号优先使用含 STOKEN、其次含额外 Cookie 字段的凭据，完整程度相同时优先使用旧环境变量。
- 显式单独选择 mobile-status 时，只读展示 App 今日签到状态、累计天数、已领份数、达标未领完的档位及下一档；使用本人账号同一行 Cookie 中已有的 BAIDUCUID。

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `BAIDUWP_COOKIE`

- 必填：是（也可设置 `BAIDU_COOKIE`）
- 敏感：是
- 获取或设置：在浏览器登录 https://pan.baidu.com，在开发者工具的网络面板选中本人已登录请求，复制完整 Cookie 请求头值，建议保留 BDUSS 和 STOKEN。也兼容仅填 BDUSS 的值，服务端要求额外凭据时需重新获取完整 Cookie。请勿分享凭据。
- 填写格式：每个非空行一个账号，填完整 Cookie 或单个 BDUSS 值。凭据中的等号保留。也可同时设置 BAIDU_COOKIE，两处账号按准确的 BDUSS 值去重。旧 && 账号分隔需迁移为换行。 选择只读 App 状态查询时，必须使用本人同一账号含唯一有效 BAIDUCUID 的完整 Cookie；两行凭据不会拼接。

### 可选参数

### `BAIDU_COOKIE`

- 必填：否
- 敏感：是
- 获取或设置：原 02:27 任务使用的完整 Cookie 可直接用于新任务。在本人已登录的百度网盘请求中复制 Cookie 请求头，建议包含 BDUSS 和 STOKEN。
- 填写格式：每个非空行一个账号，每行须包含 BDUSS 字段。与 BAIDUWP_COOKIE 同时使用时保留两处的不同账号；同账号优先使用含 STOKEN、其次含额外 Cookie 字段的凭据，完整程度相同则使用 BAIDU_COOKIE。 选择只读 App 状态查询时，必须使用本人同一账号含唯一有效 BAIDUCUID 的完整 Cookie；两行凭据不会拼接。

### `BAIDUWP_TASKS`

- 必填：否
- 敏感：否
- 获取或设置：需要限定本轮执行的任务时填写。留空依次执行签到、答题和会员查询。 只查看 App 签到状态及累计奖励时，单独填写 mobile-status。
- 填写格式：逗号、分号或空白分隔，不区分大小写。签到接受 sign、signin、checkin；答题接受 question、quiz、answer；会员查询接受 member、vip、summary。重复任务合并，按原顺序执行；未知选项使配置校验失败。 mobile-status 只读，必须单独配置且不执行签到、答题或领奖。

### `BAIDUWP_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：离线校验时手动设置为 1，正式运行时删除或设置为 0。
- 填写格式：1、true、yes、on 开启离线预演；0、false、no、off 或留空随旧开关决定是否正式执行。任一预演开关开启时运行保持离线，且不等待。其他值使配置校验失败。

### `BAIDUWANGPAN_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：兼容旧任务的离线预演开关。
- 填写格式：接受与 BAIDUWP_DRY_RUN 相同的值，任一开关开启即离线预演。

### `BAIDUWP_DELAY_MAX`

- 必填：否
- 敏感：否
- 获取或设置：若需要为正式任务增加启动错峰，填写最大等待秒数。
- 填写格式：0 至 300 的整数，默认 0。首次业务操作前随机等待 0 至该上限的整数秒，预演跳过等待。无有效账号时无需等待。

### `BAIDUWANGPAN_DELAY_MAX`

- 必填：否
- 敏感：否
- 获取或设置：兼容旧任务的最大启动延迟。
- 填写格式：单位为秒，范围与 BAIDUWP_DELAY_MAX 相同。新版变量非空时优先使用新版值。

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
- 获取或设置：使用青龙自带通知模块时无需设置，自定义通知模块位置时填写其目录。
- 填写格式：包含 notify.py 或 sendNotify.js 的目录。依次尝试导入 notify.send、自定义目录及 /ql/data/scripts、/ql/scripts。JavaScript 通知需要青龙已安装 Node.js，业务请求仅依赖 Python 标准库。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号，同一账号的 Cookie 字段置于同一行。BAIDUWP_COOKIE 接受完整 Cookie 或单个 BDUSS 值，BAIDU_COOKIE 填完整 Cookie。两处同时配置时按 BDUSS 合并重复账号，优先使用含 STOKEN、其次含额外 Cookie 字段的凭据，完整程度相同则使用 BAIDU_COOKIE。无效行单独报错，其他账号继续执行。

## 验证与兼容性

SHA-256 `a6edeb9639387c68c3b8f961c6eadb9f615629be61eaec05b08c09dd2a00058a`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/39580db6919e11a5`。

## 副作用与风险

- 提交每日签到，可能增加会员成长值
- 提交每日题目答案，可能增加会员成长值
- 通知开启且处于正式运行时，通过青龙通知模块发送脱敏任务摘要

## 许可证与来源

上游 `f1shQAQ/ql-scripts` / `checkin_baiduwp.py` / `4da5a00e796875916fa2d1275de8ce812bae0d25`。
