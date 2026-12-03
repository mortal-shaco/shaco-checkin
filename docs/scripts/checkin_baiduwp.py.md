# 百度网盘签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/checkin_baiduwp.py`
- 青龙命令：`python3 scripts/checkin_baiduwp.py`
- 建议 Cron：`1 11 * * *`
- 发布哈希：`471db67d4766a27eae49803e51f7bc6499cad2a9be300f0061322259195cecb8`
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
- 显式单独选择 mobile-status 时，只读展示 App 今日签到状态、累计天数、已领份数、达标未领完的档位及下一档；使用本人账号同一行 Cookie 中已有的 BAIDUCUID。
- 旧独立入口 scripts/baiduwangpan_checkin.py 已合并，原 02:27 迁移到现有专用任务。
- 每日任务聚合的 BAIDUWP 网盘功能统一在 scripts/checkin_baiduwp.py 执行。专用任务保留 11:01；如需沿用原网盘 09:41，修改这条专用青龙任务的定时为 41 9 * * *。聚合脚本继续在 09:41 运行其他任务。
- 迁移账号继续执行三个网页任务，专用账号使用 BAIDUWP_TASKS；相同 BDUSS 只执行一次，使用专用账号的选择。
- 签到和答题接口以无冲突的明确回执识别已完成；读取题目确认已回答时无需再次提交。
- 对不明确的接口回执保留失败，并记录请求阶段和固定格式业务码。
- 同一 BDUSS 的专用账号仅含 BDUSS 时，正式迁移行可以提供包含唯一 STOKEN 的完整 Cookie，继续沿用专用账号的任务设置；已有完整专用 Cookie 或迁移仅预演时使用原专用 Cookie。
- 在既有开始时间行显示启动图标，保留旧运行模式、统计字段和退出码。

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `BAIDUWP_COOKIE`

- 必填：是（也可设置 `BAIDU_COOKIE`、`DAILY_ACCOUNTS`）
- 敏感：是
- 获取或设置：在浏览器登录 https://pan.baidu.com，在开发者工具的网络面板选中本人已登录请求，复制完整 Cookie 请求头值，建议保留 BDUSS 和 STOKEN。也兼容仅填 BDUSS 的值，服务端要求额外凭据时需重新获取完整 Cookie。请勿分享凭据。
- 填写格式：每个非空行一个账号，填完整 Cookie 或单个 BDUSS 值。凭据中的等号保留。也可同时设置 BAIDU_COOKIE，两处账号按准确的 BDUSS 值去重。旧 && 账号分隔需迁移为换行。 选择只读 App 状态查询时，必须使用本人同一账号含唯一有效 BAIDUCUID 的完整 Cookie；两行凭据不会拼接。 也可仅保留聚合 DAILY_ACCOUNTS 中的 BAIDUWP 行。

### 可选参数

### `BAIDU_COOKIE`

- 必填：否
- 敏感：是
- 获取或设置：原 02:27 任务使用的完整 Cookie 可直接用于新任务。在本人已登录的百度网盘请求中复制 Cookie 请求头，建议包含 BDUSS 和 STOKEN。
- 填写格式：每个非空行一个账号，每行须包含 BDUSS 字段。与 BAIDUWP_COOKIE 同时使用时保留两处的不同账号；同账号优先使用含 STOKEN、其次含额外 Cookie 字段的凭据，完整程度相同则使用 BAIDU_COOKIE。 选择只读 App 状态查询时，必须使用本人同一账号含唯一有效 BAIDUCUID 的完整 Cookie；两行凭据不会拼接。

### `DAILY_ACCOUNTS`

- 必填：否
- 敏感：是
- 获取或设置：沿用每日任务聚合中本人的百度网盘账号行；使用在百度网盘官方网页登录后取得的完整 Cookie，勿公开。也可以改用 BAIDUWP_COOKIE，再删除相应的聚合配置行。
- 填写格式：每个非空行一项，兼容 BAIDUWP|完整 Cookie 或 BAIDUWP|{"cookie":"完整 Cookie"}。只按第一个 | 分隔，任务名不区分大小写。其他应用行继续由聚合脚本处理。重复 BDUSS 优先使用专用变量，保留不同账号。 同一 BDUSS 的专用账号仅含 BDUSS 时，正式迁移行可以提供包含唯一 STOKEN 的完整 Cookie，继续沿用专用账号的任务设置；已有完整专用 Cookie 或迁移仅预演时使用原专用 Cookie。

### `DAILY_OPTIONS`

- 必填：否
- 敏感：否
- 获取或设置：可沿用原聚合选项，百度网盘使用 BAIDUWP 对象。
- 填写格式：不得在选项中填写账号凭据或启用 proxy。其他应用的选项继续由聚合脚本处理。

### `DAILY_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：沿用每日任务聚合的离线预演开关，原值为 1 时只预演迁移进来的账号。
- 填写格式：仅 1 开启。BAIDUWP_DRY_RUN 或 BAIDUWANGPAN_DRY_RUN 开启时所有账号都预演。

### `BAIDUWP_TASKS`

- 必填：否
- 敏感：否
- 获取或设置：需要限定本轮执行的任务时填写。留空依次执行签到、答题和会员查询。 只查看 App 签到状态及累计奖励时，单独填写 mobile-status。
- 填写格式：逗号、分号或空白分隔，不区分大小写。签到接受 sign、signin、checkin；答题接受 question、quiz、answer；会员查询接受 member、vip、summary、info。重复任务合并，按原顺序执行；未知选项使配置校验失败。 mobile-status 只读，必须单独配置且不执行签到、答题或领奖。 只调整专用变量中的账号，迁移账号仍执行原聚合三项网页任务。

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

每个非空行一个账号，完整 Cookie 同行填写。可用 BAIDUWP_COOKIE、BAIDU_COOKIE 或 DAILY_ACCOUNTS 的 BAIDUWP 行。保留不同的 BDUSS；相同值优先选专用变量，再按 STOKEN、额外字段和旧 BAIDU_COOKIE 的顺序取更完整凭据。 同一 BDUSS 的专用账号仅含 BDUSS 时，正式迁移行可以提供包含唯一 STOKEN 的完整 Cookie，继续沿用专用账号的任务设置；已有完整专用 Cookie 或迁移仅预演时使用原专用 Cookie。

## 验证与兼容性

SHA-256 `471db67d4766a27eae49803e51f7bc6499cad2a9be300f0061322259195cecb8`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/39580db6919e11a5`。

## 副作用与风险

- 提交每日签到，可能增加会员成长值
- 提交每日题目答案，可能增加会员成长值
- 通知开启且处于正式运行时，通过青龙通知模块发送脱敏任务摘要

## 许可证与来源

上游 `f1shQAQ/ql-scripts` / `checkin_baiduwp.py` / `4da5a00e796875916fa2d1275de8ce812bae0d25`。
