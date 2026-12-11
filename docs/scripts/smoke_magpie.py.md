# 星驰自动签到抽奖

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/smoke_magpie.py`
- 青龙命令：`python3 scripts/smoke_magpie.py`
- 建议 Cron：`7,37 * * * *`
- 发布哈希：`943c18aff30a2b1b87f180643f040aeae096a6a6b37288e667cc32d0c8f893ba`
- 许可证：`MIT`

## 脚本功能

- 使用网页会话令牌访问星驰面板固定任务接口，支持 refresh_token 自动续期。
- 每日签到：先查当天状态，未领取才 POST 领取，并校验领取凭证。
- 抽奖与盲盒：优先开盲盒，否则抽一次转盘；3 分钟动作冷却、30 分钟空闲冷却，状态持久化。
- 多账号、断网预演、脱敏汇总通知、随机页脚文案与 TASK_SUMMARY 机器可读输出。

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `XINGCHI_AUTOSIGN_ACCOUNTS`

- 必填：是
- 敏感：是
- 获取或设置：在 https://xingchiapi.com 正常登录后，于该站点页面开发者工具控制台执行 copy(JSON.stringify({access_token:localStorage.getItem('auth_token'),refresh_token:localStorage.getItem('refresh_token')}))，将 JSON 粘贴到青龙变量。也可只填 access_token，但缺少 refresh_token 时过期后需重新导入。不要粘贴 sk- 开头的 API Key。
- 填写格式：每个非空行一个账号；可为整行 JSON（含 access_token/auth_token 与可选 refresh_token），或在首个竖线后写 JSON/令牌，竖线后内容完整保留。

### 可选参数

### `XINGCHI_AUTOSIGN_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：设为 1 时完全断网，只校验凭据格式与任务配置，不请求星驰面板、不写状态文件、不请求一言文案。
- 填写格式：1/true/yes/on 启用断网预演；0 或留空为正式执行。

### `XINGCHI_AUTOSIGN_TASKS`

- 必填：否
- 敏感：否
- 获取或设置：按需选择签到或抽奖盲盒；默认两项都执行。
- 填写格式：逗号或空白分隔 checkin、lottery（或中文任务名）。

### `XINGCHI_AUTOSIGN_AUTO_LOTTERY`

- 必填：否
- 敏感：否
- 获取或设置：与上游 Magpie 插件 autoLottery 一致；设为 0 时只查询抽奖状态，不提交抽奖。
- 填写格式：默认 1（启用）；0/false 关闭自动抽奖。

### `XINGCHI_AUTOSIGN_AUTO_BLIND_BOX`

- 必填：否
- 敏感：否
- 获取或设置：与上游 autoBlindBox 一致；盲盒优先于转盘，设为 0 时不自动开盒。
- 填写格式：默认 1（启用）；0/false 关闭自动开盲盒。

### `XINGCHI_AUTOSIGN_STATE_DIR`

- 必填：否
- 敏感：否
- 获取或设置：抽奖冷却与摘要状态需持久化；留空时使用脚本所在目录下的 xingchi-autosign-state/。
- 填写格式：填写可写的本地目录绝对路径。

### `XINGCHI_AUTOSIGN_PROXY`

- 必填：否
- 敏感：否
- 获取或设置：面板请求需经 HTTP 代理时配置。
- 填写格式：http 或 https 代理 URL。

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
- 获取或设置：自定义 notify.py 所在目录。
- 填写格式：目录路径。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行是独立账号凭据；仅在第一个竖线处拆分备注与凭据。各行独立执行，任一行失败时进程非零退出。

## 验证与兼容性

SHA-256 `943c18aff30a2b1b87f180643f040aeae096a6a6b37288e667cc32d0c8f893ba`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/649d9c42276862b3`。

## 副作用与风险

- 正式运行时向星驰面板提交签到、转盘抽奖或盲盒开盒请求。
- 正式运行时在本地 xingchi-autosign-state 目录读写账号冷却与抽奖摘要状态。
- 会话续期成功后仅在内存中使用新令牌（需用户自行更新青龙变量以持久保存新 refresh_token）。
- 启用青龙通知时发送一次脱敏任务汇总。

## 许可证与来源

上游 `originalFactor/magpie-xingchi-autosign` / `scripts/smoke-magpie.py` / `2dd48c173d5827f7fddea71adab19458e3caee31`。
