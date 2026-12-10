# WPS天天领福利（可选任务中心）

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/daily_benefits.py`
- 青龙命令：`python3 scripts/daily_benefits.py`
- 建议 Cron：`47 1 1 1 1`
- 发布哈希：`3348746619e3bdf08e3585bea8a0aa102a36a121b8c4c048b9a41d52d9f3cb2f`
- 许可证：`MIT`

## 脚本功能

- WPS 福利中心和 WPS 打卡活动信息使用同一 WPS 会员会话。灵犀产品位于 lingxi.wps.cn，保留单独入口。
- 保留福利中心双营销渠道发现、正常每日签到与状态回读、用户启用的重开系列、试用和抽奖，以及原七日奖励。
- 保留任务中心官方会话、真实本人 ID 核验、用官网公钥生成的一次会话加密、积分和即将过期积分查询。
- 任务中心抽奖需要本人官网当前活动链接，按官方当前可用次数和账号上限尝试。旧来源的固定临时活动参数未迁移。
- 原 01:43 的只读打卡活动迁移到 python3 scripts/daily_benefits.py --clock-info，保留 wps_ck。
- 福利入口沿用 47 1 1 1 1，原默认签到和七日领奖。验证、风控和限流后停止服务处理。

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `WPS_ACCOUNTS`

- 必填：是
- 敏感：是
- 获取或设置：浏览器登录 WPS 后打开福利中心，在开发者工具 Network 中复制 personal-act.wps.cn 的 page_info 或 component_action 请求 Cookie，包含登录会话及 act_csrf_token 或 csrf。启用任务中心时，从同账号官方响应或签到请求获取数字 user_id。不得复制他人账号数据。
- 填写格式：正常登录取得的 Cookie，或本人 user_id|Cookie。旧 JSON 支持 cookies、user_id、user_agent、max_lottery_limit 及本人任务中心当前活动链接 task_center_url。

### 可选参数

### `WPS_TASKS`

- 必填：否
- 敏感：否
- 获取或设置：按需选择任务；默认 checkin,reward。trial 会申请会员试用，lottery 和 task_center_lottery 会消耗抽奖机会，task_center 会执行加密签到及查询积分，需显式启用。
- 填写格式：逗号分隔任务名称：checkin,reward,trial,lottery,task_center,task_center_lottery；账号仍按换行分隔。

### `WPS_RESTART_SERIES`

- 必填：否
- 敏感：否
- 获取或设置：只有愿意在签到系列断签失效后重开时设为 1，默认关闭。
- 填写格式：1 启用；0 关闭。仅对服务端明确返回系列失效重试一次。

### `WPS_USER_AGENT`

- 必填：否
- 敏感：否
- 获取或设置：可从本人浏览器官方请求头获取 User-Agent，默认使用原福利脚本浏览器头；每行 JSON 的 user_agent 优先。
- 填写格式：单行浏览器 User-Agent，不含 Cookie 或凭据。

### `WPS_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：验证配置和任务计划时设为 1，不访问 WPS 或通知网络，不判断凭据有效性。
- 填写格式：1 开启完全断网预演；默认 0。

### `QINGLONG_NOTIFY`

- 必填：否
- 敏感：否
- 获取或设置：青龙通知总开关，仅对上架脚本有效。显式设置后覆盖脚本选择列表。
- 填写格式：留空或 auto 按默认和选择列表；1、true、yes、on 开启全部上架脚本；0、false、no、off 关闭全部。

### `QINGLONG_NOTIFY_DIR`

- 必填：否
- 敏感：否
- 获取或设置：可填写青龙平台 notify.py 或 sendNotify.js 所在目录，默认自动寻找标准通知位置；业务运行不依赖通知模块。
- 填写格式：本机通知模块目录，不填则尝试导入 notify 和 /ql/data/scripts、/ql/scripts。

### `wps_ck`

- 必填：否
- 敏感：是
- 获取或设置：旧打卡活动的独立兼容配置，沿用本人 WPS SID。只在使用 --clock-info 查询打卡活动时读取，可仅填写本项。默认福利任务读取 WPS_ACCOUNTS。
- 填写格式：每个非空行一个本人 wps_sid。

### `QINGLONG_NOTIFY_SCRIPTS`

- 必填：否
- 敏感：否
- 获取或设置：可选脚本选择列表；设置后仅允许匹配的上架脚本推送。
- 填写格式：用逗号、空格、分号或换行分隔 catalog ID、scripts/相对路径、文件名或文件名通配符；* 匹配全部上架脚本，空值关闭全部。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个本人会话。按相同 wps_sid 去重；旧只读变量与规范变量共用。

## 验证与兼容性

SHA-256 `3348746619e3bdf08e3585bea8a0aa102a36a121b8c4c048b9a41d52d9f3cb2f`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/35a9f7fe38bde305`。

## 副作用与风险

- 本人会员会话正常签到及领取、符合条件且明确启用的试用和可用抽奖。
- --clock-info 仅查询。
- 按原通知开关发送脱敏汇总。

## 许可证与来源

作者自有来源 `candidates/35a9f7fe38bde305/daily_benefits.py`。
