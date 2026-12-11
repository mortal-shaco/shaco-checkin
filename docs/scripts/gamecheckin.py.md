# 米哈游国服游戏签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/gamecheckin.py`
- 青龙命令：`python3 scripts/gamecheckin.py`
- 建议 Cron：`6 8 * * *`
- 发布哈希：`a7003d649a906121d9e7f77749e7405631f61c2585407f3abb2b7e39d5eb64b8`
- 许可证：`MIT`

## 脚本功能

- 使用 Cookie 或 stoken 准备国服网页签到凭证（可会话内刷新 cookie_token）
- 查询米游社绑定的国服游戏角色并展示昵称等公开身份
- 为已绑定角色执行崩坏学园2 / 崩坏3 / 未定事件簿 / 原神 / 崩坏：星穹铁道 / 绝区零月卡签到
- 默认仅开启原神，可通过 MIHOYOBBS_GAMES 选择游戏或 all
- 支持按游戏 UID 黑名单跳过角色
- 可选打码平台协助处理签到验证码
- 不做云游戏签到与社区米游币任务（凭据与调度不同，保持独立）

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `MIHOYOBBS_COOKIE`

- 必填：是（也可设置 `MIHOYO_COOKIE`）
- 敏感：是
- 获取或设置：在本人设备浏览器登录 act.mihoyo.com 或 user.mihoyo.com，从开发者工具复制含 account_id 与 cookie_token（或 cookie_token_v2）的 Cookie；也可使用米游社 App 扫码得到的含 stoken、stuid/ltuid、mid 的 Cookie。不要把 Cookie 发到公开仓库。
- 填写格式：每个非空行一个账号的完整 Cookie（字段用分号连接）。同一账号的 cookie_token/stoken/device_id 写在同一行；仅按换行分隔账号，不使用 &、@、逗号分隔账号。# 开头行忽略。
- 迁移别名
  - `MIHOYO_COOKIE`：兼容旧名，获取方式同 MIHOYOBBS_COOKIE；建议迁移到规范名。 格式：与 MIHOYOBBS_COOKIE 相同，每行一个账号。

### 可选参数

### `MIHOYOBBS_GAMES`

- 必填：否
- 敏感：否
- 获取或设置：按需要选择要签到的国服游戏。未设置时仅开启原神，与上游默认配置一致。
- 填写格式：逗号、分号或空白分隔：genshin、honkai2、honkai3rd、tears_of_themis、honkai_sr、zzz；也可填 all。兼容代号 ys/bh2/bh3/tot/sr/nap 等。

### `MIHOYOBBS_BLACKLIST`

- 必填：否
- 敏感：否
- 获取或设置：跳过不想签到的游戏角色 UID。
- 填写格式：逗号、分号或空白分隔的游戏 UID 列表。

### `MIHOYOBBS_DEVICE_ID`

- 必填：否
- 敏感：是
- 获取或设置：可选。Cookie 行内已含 device_id 时优先用 Cookie 内值；未设置时由脚本按 Cookie 派生临时设备 ID。
- 填写格式：字母数字字符串，不输出到日志。

### `MIHOYOBBS_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：按网络情况调整单次 HTTP 超时。
- 填写格式：3–120 之间的整数秒，默认 15。

### `MIHOYOBBS_RETRIES`

- 必填：否
- 敏感：否
- 获取或设置：触发验证码时的最大重试次数；需配合打码平台密钥才可能自动通过。
- 填写格式：1–8 之间的整数，默认 3。

### `MIHOYOBBS_CAPTCHA_TYPE`

- 必填：否
- 敏感：否
- 获取或设置：可选。配置本人打码平台类型以自动处理游戏签到验证码。
- 填写格式：rrocr 或 yescaptcha，默认 rrocr。

### `MIHOYOBBS_CAPTCHA_KEY`

- 必填：否
- 敏感：是
- 获取或设置：在本人打码平台控制台获取密钥；不配置则遇验证码记为失败，不会写入本地配置或清空 Cookie。
- 填写格式：平台密钥字符串。

### `MIHOYOBBS_CAPTCHA_API`

- 必填：否
- 敏感：否
- 获取或设置：可选。覆盖打码平台接口地址；留空使用类型默认地址。
- 填写格式：HTTPS URL。

### `MIHOYOBBS_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：离线校验配置时设置为 1。
- 填写格式：1、true、yes、on 启用完全断网预演；0、false、no、off 或空值关闭。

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
- 获取或设置：可选，指定本人青龙 notify.py 所在目录；也自动查找青龙标准目录。
- 填写格式：目录路径；优先 QLAPI.systemNotify，其次 notify.py。通知缺失或失败保留业务退出码。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号 Cookie。同一账号的 cookie_token、stoken、stuid、mid、device_id 写在同一行并用分号连接；仅按换行分隔账号。账号独立处理，任一失败则进程非零退出。

## 验证与兼容性

SHA-256 `a7003d649a906121d9e7f77749e7405631f61c2585407f3abb2b7e39d5eb64b8`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/dbde2f1e4b7395ba`。

## 副作用与风险

- 提交国服游戏每日签到领奖（按启用的游戏与绑定角色）
- 在使用 stoken 时向通行证接口换取新的 cookie_token（仅会话内使用，不写本地文件）
- 可选调用第三方打码平台解题（仅当配置了打码密钥）

## 许可证与来源

上游 `nekwken/MihoyoBBSAutoSigner` / `engine/MihoyoBBSTools/gamecheckin.py` / `7c6c9c84e086646b644eb86dd48f123b9cffcc60`。
