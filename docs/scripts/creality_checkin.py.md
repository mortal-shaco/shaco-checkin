# 创想云签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/creality_checkin.py`
- 青龙命令：`python3 scripts/creality_checkin.py`
- 建议 Cron：`33 11 * * *`
- 发布哈希：`0ed5b9a2d06218d0bb52d2b6c252b603726089c699ecdd5f878252d2293d4be8`
- 许可证：`MIT`

## 脚本功能

- 查询签到状态。按东八区确定业务日期，优先使用服务端状态并支持用最近签到日期判定。
- 每日签到。查询确认当日尚未签到后执行签到，当日已签到时跳过写请求。
- 仅查询模式。使用 --check 或 CREALITY_CHECK_ONLY=1 查询状态。
- 按账号重试状态查询，对正常签到运行应用可配置的随机延迟。签到请求未获成功确认时，后续只复查状态。
- 完全离线预演、按账号和步骤生成脱敏日志，以及单行 TASK_SUMMARY JSON 汇总。
- 全部账号处理完成后按青龙开关一次性发送脱敏汇总，覆盖成功、部分失败、失败及配置错误。

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `CREALITY_ACCOUNTS`

- 必填：是
- 敏感：是
- 获取或设置：在浏览器登录 www.crealitycloud.cn，打开开发者工具，在 Application（应用）下展开 Storage（存储）中的 Cookies，选择创想云站点。分别复制 model_user_id 和 model_token 的值。凭证失效时重新登录并替换对应账号行。
- 填写格式：每行填一个账号，格式为 model_user_id|model_token。空行忽略，从第一个 | 分隔两项。

### 可选参数

### `CREALITY_DEVICE_IDS`

- 必填：否
- 敏感：是
- 获取或设置：可迁移原 config.json 的 device_id，或在浏览器开发者工具 Network（网络）中查看创想云签到相关请求的 __CXY_DUID_ 请求头。也可以留空，由脚本为每次运行生成设备标识。
- 填写格式：每行一个设备标识，行数及顺序与非空账号行一致。

### `CREALITY_CHECK_ONLY`

- 必填：否
- 敏感：否
- 获取或设置：根据运行目的设置。需要仅查询签到状态时设为 1，也可在命令行使用 --check。
- 填写格式：布尔开关，默认关闭。

### `CREALITY_RANDOM_DELAY_MINUTES`

- 必填：否
- 敏感：否
- 获取或设置：按调度需要设置，或迁移原 config.json 的 random_delay_minutes。
- 填写格式：随机延迟窗口，单位为分钟，默认 15，设为 0 时立即执行。查询和离线预演模式无需等待。

### `CREALITY_RETRY_ATTEMPTS`

- 必填：否
- 敏感：否
- 获取或设置：按重试需求设置，或迁移原 config.json 的 retry_attempts。
- 填写格式：每个账号的最大尝试次数，包含首次尝试，默认 6。

### `CREALITY_RETRY_DELAY`

- 必填：否
- 敏感：否
- 获取或设置：按重试需求设置，或迁移原 config.json 的 retry_delay。
- 填写格式：重试间隔，单位为秒，默认 60，下限为 10。

### `CREALITY_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：验证配置与流程时设为 1。离线预演可使用烟雾测试提供的占位值。
- 填写格式：布尔开关，默认关闭。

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
- 获取或设置：使用自定义青龙通知辅助脚本时，填写其 notify.py 所在目录。
- 填写格式：目录路径。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

CREALITY_ACCOUNTS 每行一个账号，填 model_user_id|model_token。使用 CREALITY_DEVICE_IDS 时为每个账号按相同顺序提供一行设备标识。逐个处理各账号，任一账号失败时整体非零退出。

## 验证与兼容性

SHA-256 `0ed5b9a2d06218d0bb52d2b6c252b603726089c699ecdd5f878252d2293d4be8`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/be14b63644299b26`。

## 副作用与风险

- 正常模式下，仅在查询成功并确认账号当日尚未签到后，通过 https://www.crealitycloud.cn/api/cxy/v2/task/checkinV2 更新该账号的当日签到记录。
- 青龙通知已启用且脚本通过选择条件时，通过可发现的青龙通知接口或 notify.py 发送一次脱敏汇总。

## 许可证与来源

上游 `miaomiao-r1/creality-cloud-automation` / `creality_checkin.py` / `d4b4349eb03aa137429a00815c0749d6dff74235`。
