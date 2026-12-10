# 创想云国内站签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/crealitycloud_checkin.py`
- 青龙命令：`python3 scripts/crealitycloud_checkin.py`
- 建议 Cron：`44 2 * * *`
- 发布哈希：`c5c2c073c4dc362ceee2ca114a68609b8cc680e7ef57acb678001c8fb365dc2a`
- 许可证：`MIT`

## 脚本功能

- 创想云国内站支持手机号或邮箱密码登录及 Cookie 登录，两种凭证可混合配置，手机号自动补 86 区号。
- 密码直接登录态失效时使用 OAuth 授权码换取登录态，保留官方身份、积分、经验和创想币查询。
- 查询北京时间当天的签到状态，已签到时无需重复操作；密码账号展示可取得的连续签到天数、积分及经验奖励。
- 支持仅查询模式；Cookie 账号使用官方网页接口，在确认今日未签到后最多发出一次签到请求，结果未确认时只复查状态。
- 分别保留两种账号的随机延时设置，支持 Cookie 账号按配置复查状态，沿用已发布脚本的每日调度。
- 每行一个账号，隔离各账号的失败，提供断网预演、按阶段脱敏日志和单行 TASK_SUMMARY 结构化汇总。
- 按青龙通知设置在全部账号结束后发送一次脱敏汇总，记录账号统计、按任务排列的结果和安全可展示的业务详情。
- 使用 --stock 与指定 ID 独立查询创想云商城库存，报告有货、缺货、已下架、目录未找到或未知。仅使用原 Cookie 账号，分页不完整时保留未知结果。
- 兼容旧国内站 Cookie 单账号配置文件，支持迁移旧多账号的 ID、自动签到开关、设备标识及复查设置，与规范账号列表独立处理。
- 旧 Cookie 账号保留随机顺序与分账号错峰，支持用 --account 指定唯一旧账号，用 --no-delay 跳过签到前等待并保留状态复查间隔。查询已签到时不重复提交。

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `CREALITY_ACCOUNTS`

- 必填：是（也可设置 `CREALITY_LEGACY_ACCOUNTS`、`CREALITY_LEGACY_CONFIG_PATH`）
- 敏感：是
- 获取或设置：密码登录使用创想云国内站注册或登录时的手机号或邮箱及密码，忘记密码可在官方站点重置。使用 Cookie 时先登录 https://www.crealitycloud.cn，再从浏览器开发者工具的 Application（应用）下 Storage（存储）的站点 Cookie 中复制 model_user_id 和 model_token 的值，失效后重新登录并更新该行。
- 填写格式：每个非空非注释行填写一个账号，支持「手机号或邮箱 空格 密码」和「model_user_id|model_token」混合填写。密码行以首个空白分隔账号与密码，保留密码内部空格及后续竖线。手机号支持 11 位、86 加 11 位或 +86 加 11 位。Cookie 行以首个竖线分隔两个值，建议竖线两侧不留空格。空行和以 # 开头的行忽略；环境变量留空时沿用脚本内 CONFIG_ACCOUNTS。旧 Cookie 账号可独立迁移至兼容项，两种来源同时配置时均处理。

### 可选参数

### `CREALITY_LEGACY_ACCOUNTS`

- 必填：否
- 敏感：是
- 获取或设置：从旧站点账号管理配置复制各国内站 Cookie 账号的 model_user_id 和 model_token。失效后重新登录 https://www.crealitycloud.cn，从浏览器开发者工具的站点 Cookie 中复制新值。仍使用原账号的启用状态和运行设置时，同时迁移 CREALITY_LEGACY_ACCOUNT_OPTIONS。
- 填写格式：每个非空非注释行填写 model_user_id|model_token，只拆分第一个竖线。与 CREALITY_ACCOUNTS 独立配置，可在同一轮执行。商城库存入口沿用原 CREALITY_ACCOUNTS 中的 Cookie 账号。

### `CREALITY_LEGACY_ACCOUNT_OPTIONS`

- 必填：否
- 敏感：是
- 获取或设置：从旧账号管理配置迁移账号 ID、自动签到启用状态、设备标识、延迟和状态复查设置。对原来禁用的账号须将 enabled 设为 false。设备标识也可从登录后的签到请求头 __CXY_DUID_ 复制。
- 填写格式：按 CREALITY_LEGACY_ACCOUNTS 的非空非注释行一一配对填入 JSON 对象，无单独设置时填空对象或整项留空。支持 id、enabled、device_id、random_delay_minutes、retry_attempts、retry_delay。省略 id 时使用 model_user_id。enabled 为布尔值，默认 true。整体延时取首个执行账号的配置，默认为 0 至 15 分钟。账号间错峰为 180 至 720 秒，状态复查默认 6 次、间隔 60 秒。

### `CREALITY_LEGACY_CONFIG_PATH`

- 必填：否
- 敏感：是
- 获取或设置：使用旧单账号脚本时，显式填入原本地 config.json 的路径。请保留文件内的 model_user_id、model_token 和已有设备及延迟配置。
- 填写格式：本地 JSON 文件路径。只读取该文件，不改写或自动查找。文件内的 model_user_id 和 model_token 必填，可沿用 device_id、random_delay_minutes、retry_attempts、retry_delay，也可填写 id 和 enabled。与环境变量中的账号列表可以并存。

### `CREALITY_DEVICE_IDS`

- 必填：否
- 敏感：是
- 获取或设置：可从原 config.json 迁移 device_id，或在浏览器开发者工具的 Network（网络）中查看创想云签到请求头的 __CXY_DUID_。整项留空时由脚本生成设备标识。
- 填写格式：每行一个设备标识。提供时按 Cookie 账号行的顺序对应，非空行数须与 Cookie 账号行数相同，密码账号行无须配对。旧 Cookie 账号的设备标识使用旧配置中的 device_id。

### `CREALITY_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：验证配置与流程时手动设为 1，可以使用烟雾测试中的占位值。
- 填写格式：1、true、yes、on 开启断网预演，默认关闭。预演只校验本地配置并演示流程，不等待、不访问接口、不调用通知。

### `CREALITY_CHECK_ONLY`

- 必填：否
- 敏感：否
- 获取或设置：只查签到状态时设为 1，或在命令行传入 --check。
- 填写格式：1、true、yes、on 开启，默认关闭。密码账号仍需登录且支持查询用户资料。两种账号均跳过签到与随机等待。

### `RANDOM_SIGNIN`

- 必填：否
- 敏感：否
- 获取或设置：按需设置密码账号的整体随机延时开关。
- 填写格式：默认 true，其他值关闭整体随机延时。仅密码账号的正常签到运行使用该配置。

### `MAX_RANDOM_DELAY`

- 必填：否
- 敏感：否
- 获取或设置：按需设置密码账号的整体随机延时上限。
- 填写格式：整数秒，默认 3600，非正数关闭整体延时，非法值使用默认值。正常运行时各密码账号之间另有 10 至 30 秒随机间隔。

### `CREALITY_RANDOM_DELAY_MINUTES`

- 必填：否
- 敏感：否
- 获取或设置：按需设置 Cookie 账号的整体随机延时上限，或迁移原 config.json 的 random_delay_minutes。
- 填写格式：非负整数，单位为分钟，默认 15，设为 0 关闭整体延时。仅 Cookie 账号的正常签到运行使用该配置。

### `CREALITY_RETRY_ATTEMPTS`

- 必填：否
- 敏感：否
- 获取或设置：按需设置 Cookie 账号的状态查询次数，或迁移原 config.json 的 retry_attempts。
- 填写格式：每个 Cookie 账号的状态查询次数上限，包含首次查询。整数，默认 6，下限为 1。

### `CREALITY_RETRY_DELAY`

- 必填：否
- 敏感：否
- 获取或设置：按需设置 Cookie 账号的状态复查间隔，或迁移原 config.json 的 retry_delay。
- 填写格式：整数秒，默认 60，下限为 10。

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
- 获取或设置：仅在需要使用自定义青龙通知辅助脚本时填写 notify.py 所在目录。优先使用青龙面板的通知接口。
- 填写格式：可选本地目录，还可从脚本目录、/ql/data/scripts 或 /ql/scripts 查找 notify.py。

### `CREALITY_STOCK_GOODS_IDS`

- 必填：否
- 敏感：否
- 获取或设置：仅使用 --stock 独立查库存时设置。填入本人在创想云商城商品链接或浏览器开发者工具商品列表响应中确认的商品 ID。可按需要在青龙另建每 5 分钟执行的只读任务，命令为 python3 scripts/crealitycloud_checkin.py --stock。
- 填写格式：以英文逗号、换行或空格分隔 1 至 25 个数字 ID，每个最长 24 位。常规定时签到无需设置。该入口跳过密码账号，复用现有 Cookie 账号及设备配置。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空非注释行一个账号，可混用手机号或邮箱加密码和 model_user_id|model_token 两种格式。可选设备标识按 Cookie 账号行配对。各账号按填写顺序独立处理，格式或业务失败计入对应账号，任一账号失败则进程以非零状态退出。可同时迁移独立的旧 Cookie 列表和旧单账号配置。旧多账号选项按行配对，未启用的账号跳过。运行内同一 Cookie 用户的签到结果未确认时仅复查，不再发出签到请求。

## 验证与兼容性

SHA-256 `c5c2c073c4dc362ceee2ca114a68609b8cc680e7ef57acb678001c8fb365dc2a`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/f9739e4f6c54dce7`。

## 副作用与风险

- 密码登录和 OAuth 授权换取会话会在官方服务端建立登录态。
- 正常签到模式确认今日未签到后更新该账号的当日签到记录并领取可用的签到奖励。
- 青龙通知开启且脚本符合选择条件时，向青龙已配置的渠道发送一次脱敏任务汇总。

## 许可证与来源

上游 `xz0609/crealitycloud-checkin-ql` / `crealitycloud_checkin.py` / `ba2872b75372f62157b1f0cdcdf57ed59f9bd1fb`。
