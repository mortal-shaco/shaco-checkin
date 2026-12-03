# 鸿星尔克签到与积分查询

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/comeonbabyy1_qiandao_jiaob_erke.py`
- 青龙命令：`python3 scripts/comeonbabyy1_qiandao_jiaob_erke.py`
- 建议 Cron：`48 9 * * *`
- 发布哈希：`83d869ce3ad451795dffcfda44697ae61662d4c230dd4596adee9424048745f2`
- 许可证：`MIT`

## 脚本功能

- 合并两个鸿星尔克小程序入口，保留积分查询、会员签到、已签到识别和通知。
- 现有 ERKE_ACCOUNTS 和账号字段继续兼容。同一企业中的同一会员只签到一次。
- 按账号与步骤展示进度、结果和耗时，汇总日志及推送正文追加同一句随机文案。
- 建议沿用每日规范调度。原定时可迁到同一脚本路径，青龙保留一条同账号任务即可。

## 环境变量与参数

先配置必选参数再运行；缺少任一必选参数时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `ERKE_ACCOUNTS`

- 必填：是
- 敏感：是
- 获取或设置：登录自己的鸿星尔克微信小程序，在合法授权的网络调试中查看 integral_record.json 或 sign/member_sign.json 请求体。将 memberId、enterpriseId、unionid、openid、wxOpenid 分别填入 member_id、enterprise_id、unionid、openid、wx_openid；值须来自同一账号，不要分享抓包内容。
- 填写格式：每个非空行一个紧凑 JSON 对象；上述五个字段为非空字符串。可选 account_name（仅兼容保存，不作为可信官方身份输出）、user_agent（自定义请求头）。保留上游字段名，替代原私有 config/token.json 的 erke.accounts 配置；不使用 & 或 @ 分隔账号。

### 可选参数

### `ERKE_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：手动设置；开启后不发送业务请求或通知。
- 填写格式：1/true/yes/on 开启；0/false/no/off 关闭，默认 0；其他值按配置错误失败且不联网。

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
- 获取或设置：可选，填写青龙已有 notify.py 所在目录；不要求安装私有项目。
- 填写格式：本地通知模块目录。依次尝试 import notify.send、此目录、/ql/data/scripts、/ql/scripts；通知输出被捕获，最多每次等待 20 秒，失败不改变业务退出码。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号 JSON 对象，配套凭据放在同一对象内；逐账号独立运行，任一账号配置、查询或签到失败则整体非零退出。

## 验证与兼容性

SHA-256 `83d869ce3ad451795dffcfda44697ae61662d4c230dd4596adee9424048745f2`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/8f2a9a5ae3fed5d4`。

## 副作用与风险

- 正式运行时执行会员签到，可能增加积分及签到记录
- 通知启用时发送脱敏任务结果

## 许可证与来源

作者自有来源 `candidates/8f2a9a5ae3fed5d4/erke.py`。
