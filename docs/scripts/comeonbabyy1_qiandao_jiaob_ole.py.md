# Ole精品超市签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/comeonbabyy1_qiandao_jiaob_ole.py`
- 青龙命令：`python3 scripts/ole.py`
- 建议 Cron：`53 9 * * *`
- 发布哈希：`f09bb018a54c3db4068eb1cbf2380c89c2413759b6756ffd3d8ee933139917cf`
- 许可证：`MIT`

## 脚本功能

- 保留 Ole 小程序签到与官方业务回执判断。
- 新旧输入归一化后，按账号、门店和城市合并签到。
- 记录各阶段结果和耗时，结束后生成一份脱敏统计。

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `OLE_ACCOUNTS`

- 必填：是（也可设置 `OLE_CONFIG_JSON`）
- 敏感：是
- 获取或设置：登录自己的 Ole 微信小程序，通过本机授权抓包查看签到请求 /vgdt_app_api/v1/vgdt-fea-app-member/front_api/member_sign。将请求头 sessionId、Device-Name、unique、oleWxOpenId 分别填入 session_id、device_name、unique、ole_wx_open_id。shopCode、cityId、User-Agent 可填入对应可选字段。会话失效后重新登录获取，不要分享抓包记录。
- 填写格式：每个非空行一个 JSON 对象，必填 session_id、device_name、unique、ole_wx_open_id；可填 shop_code、city_id、user_agent。相同账号、门店和城市只签到一次。
- 迁移别名
  - `OLE_CONFIG_JSON`：如果保留旧 token.json 配置，可继续把本人旧 JSON 放进此变量。 格式：读取 huaruntong.ole.accounts 数组。保留旧值即可。

### 可选参数

### `OLE_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：手动设为 1 启用断网预演。
- 填写格式：1、true、yes、on 启用；默认实际签到。预演仅验证配置，不证明真实业务成功，通知只生成汇总并模拟投递。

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
- 获取或设置：仅当青龙通知文件不在标准位置时设置其所在目录。
- 填写格式：包含 notify.py 或 sendNotify.js 的目录；同时支持导入 notify.send 以及 /ql/data/scripts、/ql/scripts 标准位置。通知失败不改变业务退出码。

### `OLE_ACCOUNT_SOURCE`

- 必填：否
- 敏感：否
- 获取或设置：默认合并读取两种账号格式。分开执行时，规范 53 9 * * * 设 canonical，仅用 OLE_ACCOUNTS；旧 6 1 1 1 1 设 legacy，仅用 OLE_CONFIG_JSON。合并调度和同一账号各只保留一份。
- 填写格式：all / canonical / legacy
- 默认值：`all`

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号。兼容旧账号数组，相同账号、门店和城市仅执行一次。

## 验证与兼容性

SHA-256 `f09bb018a54c3db4068eb1cbf2380c89c2413759b6756ffd3d8ee933139917cf`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/298cb5cdd1a60602`。

## 副作用与风险

- 正常执行对本人 Ole 小程序账号的指定门店提交一次签到。

## 许可证与来源

作者自有来源 `candidates/298cb5cdd1a60602/ole.py`。
