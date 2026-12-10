# 爱桌游每日签到

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/task_d530fa58.py`
- 青龙命令：`python3 scripts/task_d530fa58.py`
- 建议 Cron：`0 5 * * *`
- 发布哈希：`0b2c58a41670b96086a71db6116f59f388c630fe0d5b220078c9ad85563a8d41`
- 许可证：`GPL-3.0`

## 脚本功能

- 使用站点 Cookie 对爱桌游（www.lovezhuoyou.com）执行每日签到。
- 按官方 JSON 的 status / msg 判定签到成功或今日已签到。
- 若响应或用户页提供昵称、用户名或公开 UID，直接显示以便核对账号。
- 支持逐行多账号与单账号 Cookie 别名，完全断网预演、超时控制、时间轴日志与单行 TASK_SUMMARY。
- 通过青龙 notify.py 或 sendNotify.js 发送脱敏任务汇总，遵守全局开关与脚本清单。

## 环境变量与参数

每项必选配置可使用条目列出的任一种填写方式，成组变量须一并填写。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `LOVEZHUOYOU_COOKIE`

- 必填：是（也可设置 `LOVEZHUOYOU_COOKIE_STR`）
- 敏感：是
- 获取或设置：浏览器登录 https://www.lovezhuoyou.com/ 后，打开开发者工具 Network，复制任意同站请求的 Cookie 请求头完整值。勿把真实 Cookie 写入仓库或示例。
- 填写格式：每个非空行一个账号的完整 Cookie；以 # 开头的行视为注释。 去掉每行首尾空白后，完全相同的完整 Cookie 只保留首条，Cookie 字段顺序原样保留。规范值为空或全为空白时可只填写 LOVEZHUOYOU_COOKIE_STR。
- 迁移别名
  - `LOVEZHUOYOU_COOKIE_STR`：兼容上游单账号写法。仅当 LOVEZHUOYOU_COOKIE 未设置、为空或全为空白时读取，规范账号列表与旧值均有内容时采用规范账号列表。 格式：填写单个完整 Cookie，不含 Cookie: 前缀。

### 可选参数

### `LOVEZHUOYOU_TIMEOUT`

- 必填：否
- 敏感：否
- 获取或设置：自行设置单次 HTTPS 请求超时；默认 15 秒。
- 填写格式：数字秒，范围 5 到 60。

### `LOVEZHUOYOU_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：用于首次配置检查与完全断网预演；不代表真实业务成功。
- 填写格式：1、true、yes 或 on 启用；不访问业务接口。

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
- 获取或设置：可选：指定已安装青龙通知模块所在目录，否则依次发现可导入的 notify、/ql/data/scripts、/ql/scripts。
- 填写格式：目录路径，包含 notify.py 或 sendNotify.js。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每个非空行一个账号 Cookie；各账号独立执行，任一账号失败时整体非零退出。 去掉每行首尾空白后，完全相同的完整 Cookie 保留首条，其余账号按原顺序处理；规范值为空时可用旧单账号变量。

## 验证与兼容性

SHA-256 `0b2c58a41670b96086a71db6116f59f388c630fe0d5b220078c9ad85563a8d41`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/d530fa5843da0143`。

## 副作用与风险

- 正式执行时向爱桌游提交每日签到，可能更新账户签到状态或积分。
- 通知启用且助手可用时发送脱敏任务汇总；无网络预演不投递外部通知。

## 许可证与来源

上游 `nix18/LovezhuoyouAutoCheck` / `index.py` / `79899de771327e1976a3f8ab76a457fc2010ef6d`。
