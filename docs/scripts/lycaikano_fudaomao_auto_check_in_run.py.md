# 兰大辅导猫查寝签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/lycaikano_fudaomao_auto_check_in_run.py`
- 青龙命令：`python3 scripts/lycaikano_fudaomao_auto_check_in_run.py`
- 建议 Cron：`10 22 * * *`
- 发布哈希：`d042c5b79f632169cf2cb9cc3aa5d3f53969a1b5d597cf8147232a95957cc421`
- 许可证：`GPL-3.0`

## 脚本功能

- 兰大网关 AES 密码登录与 token 持久化
- 辅导猫 CAS 认证链与会话复用
- 查询当日时段内可签查寝/考勤任务
- 地理围栏内随机选点定位签到
- 支持拍照签到、照片扰动与自然化重编码
- 自动跳过需扫码、IoT 或 NFC 的任务类型
- 多账号独立会话与汇总通知

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `FDM_ACCOUNTS`

- 必填：是（也可同时设置 `FDM_USERNAME` 和 `FDM_PASSWORD`）
- 敏感：是
- 获取或设置：填写兰州大学统一身份认证的校园卡号与密码。每个非空行一个账号：格式为「校园卡号|密码」；可选「备注|校园卡号|密码」。密码中可含竖线（仅在最前面的竖线处分割备注）。登录后 token 与 Cookie 会写入 FDM_STATE_DIR 以降低短信验证频率。
- 填写格式：每行 校园卡号|密码 或 备注|校园卡号|密码

### 可选参数

### `FDM_USERNAME`

- 必填：否
- 敏感：是
- 获取或设置：单账号迁移：与 FDM_PASSWORD 同时设置时可代替 FDM_ACCOUNTS 一行。
- 填写格式：校园卡号字符串

### `FDM_PASSWORD`

- 必填：否
- 敏感：是
- 获取或设置：单账号迁移：与 FDM_USERNAME 同时设置。
- 填写格式：统一身份认证密码

### `FDM_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：设为 1 启用完全断网预演：不发起 HTTP、不读写会话目录、通知标记为预演未发送。
- 填写格式：1/true/yes/on 启用

### `FDM_STATE_DIR`

- 必填：否
- 敏感：否
- 获取或设置：可选，自定义各账号 session.json 与 cookies.txt 的父目录；默认 ~/.cache/fudaomao-checkin/<账号摘要>。
- 填写格式：目录路径

### `FDM_PHOTO_DIR`

- 必填：否
- 敏感：否
- 获取或设置：拍照签到任务需在此目录放置 jpg/png 等图片；默认可使用运行目录下 pic 文件夹。
- 填写格式：目录路径

### `FDM_PHOTO_MODE`

- 必填：否
- 敏感：否
- 获取或设置：照片选取策略：random 随机（默认）、rotate 按日轮换、fixed 固定一张（配合 FDM_PHOTO_FIXED_NAME）。
- 填写格式：random | rotate | fixed

### `FDM_PHOTO_FIXED_NAME`

- 必填：否
- 敏感：否
- 获取或设置：FDM_PHOTO_MODE=fixed 时指定照片文件名（位于 FDM_PHOTO_DIR）。
- 填写格式：文件名

### `FDM_JITTER_MAX_SECONDS`

- 必填：否
- 敏感：否
- 获取或设置：非交互运行时在 0～该值秒之间随机延迟后再签到，默认 0 表示不延迟。
- 填写格式：非负整数

### `FDM_SMS_CAPTCHA`

- 必填：否
- 敏感：是
- 获取或设置：网关 loginV2 要求短信二次认证时，将收到的验证码填入此变量后重跑（定时任务无法交互输入）。
- 填写格式：数字验证码

### `FDM_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：HTTP 请求超时秒数，默认 20，范围 5～120。
- 填写格式：正数秒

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

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

FDM_ACCOUNTS 每个非空行一个独立账号；同一行的校园卡号与密码属于同一账号。各账号使用 FDM_STATE_DIR 下独立子目录持久化会话，互不影响。

## 验证与兼容性

SHA-256 `d042c5b79f632169cf2cb9cc3aa5d3f53969a1b5d597cf8147232a95957cc421`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/3fd5310e42f8bb3b`。

## 副作用与风险

- 向辅导猫提交查寝/考勤签到记录
- 向对象存储上传签到照片（拍照任务）

## 许可证与来源

上游 `LYCaikano/fudaomao-auto-check-in` / `run.py` / `d6821567a09e55556954f3f1c05c8fc43c01358a`。
