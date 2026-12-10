# 多合一账号失效检测

- 管理状态：`待检查`（与本地脚本管理一致：待检查 / 已检查 / 上架）
- 脚本路径：`scripts/sudojia_authcheck.js`
- 青龙命令：`node scripts/sudojia_authcheck.js`
- 建议 Cron：`32 12,21 * * *`
- 发布哈希：`1ea219fc6824f27826251f408aa39a1790d4d15fc88f90257d788b47004ec427`
- 许可证：`MIT`

## 脚本功能

- 保留 12:32 与 21:32 原计划。ENABLE_CHECK_TOKEN=true 后使用本人有效会话，按服务运行只读账号核验。
- 按已有的规范脚本统一执行同 App 核验。没有独立入口的原生本人查询在本脚本内保留，贴吧分别统计本人登录与成长账号。
- 统一 AUTH_CHECK_ACCOUNTS 用每行一个账号 JSON。旧单独变量仍可按换行给出本人会话。原配置值内含 & 时按字面保留。
- 厚工坊、海澜之家游戏、老板电器和兴攀农场保留旧配置。设置这些账号时显示未迁移并跳过，断网预演亦明确标出。
- 只读编排复用 25 个规范脚本并保留国乐酱酒和皮皮世界的 2 项独有查询。
- 使用原 QINGLONG_NOTIFY 方式发送脱敏任务和账号统计。终端与通知使用同一句随机尾句。
- 规范只读脚本须与已核验候选或其发布包的 SHA-256 完全一致。脚本版本不匹配时停止，凭据仅传给校验通过的临时副本。

## 环境变量与参数

先配置必选参数再运行；条目注明的兼容变量可以替代规范变量。缺少任一必选参数及其全部兼容变量时任务会失败。敏感值不得写入脚本、订阅地址或公开日志。

### 必选参数

### `AUTH_CHECK_ACCOUNTS`

- 必填：是（也可设置 `GYJ_TOKEN`、`PPX_COOKIE`）
- 敏感：是
- 获取或设置：在相应应用登录后，从下列兼容变量说明指定的原接口请求中获取本人凭据；只在青龙环境变量中保存，不发给他人。也可使用兼容变量代替本变量。
- 填写格式：每行一个 JSON 对象，service 为下列兼容变量名，credential 为该账号完整凭据。同一账号配套字段填写在同一个 credential 中。变量为非空字符串时只读此名单，即便仅有空白也不回退。未设置或为空字符串时，可仅填写 GYJ_TOKEN 或 PPX_COOKIE，对应服务以外的未配置服务不进入检查。正式只读检查仍需开启 ENABLE_CHECK_TOKEN。

### 可选参数

### `ALL_GIRLS_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录所有女生，在本人 https://7.wawo.cc/api/account/wx/member/base 请求中获取authorization 请求头中 bearer 后的 token；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `AMX_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录安慕希，在本人 https://amxshop.yili.com/api/user/getUser 请求中获取accesstoken 请求头；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `BW_TEA_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录霸王茶姬，在本人 https://webapi2.qmai.cn/web/catering2-apiserver/crm/customer-center?appid=wxafec6f8422cb357b 请求中获取qm-user-token 请求头；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号；兼容 token#附加字段，首个 # 前为 token

### `FN_NAS_COOKIE`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录飞牛私有云，在本人 https://club.fnnas.com 请求中获取完整 Cookie 请求头；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `GYJ_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录国乐酱酒，在本人 https://member.guoyuejiu.com/api/user/info 请求中获取Authorization 请求头完整值（保留认证前缀）；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `HGF_COOKIE`

- 必填：否
- 敏感：是
- 获取或设置：旧兼容变量保留。该服务显示未迁移，不会读取线上状态或提交业务操作。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `HLZJ_UNID`

- 必填：否
- 敏感：是
- 获取或设置：旧兼容变量保留。该服务显示未迁移，不会读取线上状态或提交业务操作。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `HZHFP_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录媓钻护肤品，在本人 https://servicewechat.com/wx3df7476c42cace5d/377/page-frame.html 请求中获取Authorization 请求头 Bearer 后的 token；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `INSTAX_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录玩拍由我俱乐部，在本人 https://instax.app.xcxd.net.cn/api/me 请求中获取Authorization 请求头 Bearer 后的 token；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号；兼容 token#附加字段，首个 # 前为 token

### `JINDIAN_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录金典有机生活+，在本人 https://msmarket.msx.digitalyili.com/gateway/api/auth/account/user/info 请求中获取access-token 请求头；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `JLC_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录嘉立创，在本人 https://m.jlc.com/api/appPlatform/center/setting/selectPersonalInfo 请求中获取x-jlc-accesstoken 请求头；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `KOZBS_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录植白说官方商城，在本人 https://www.kozbs.com/demo/wx/user/getUserIntegral 请求中获取x-dts-token 请求头；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `KTGZS_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录开天工作室，在本人 https://api.box.vipinfinity.com/user 请求中获取Authorization 请求头完整值；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `KURO_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录库街区，在本人 https://api.kurobbs.com/gamer/widget/game3/refresh 请求中获取token 请求头；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `LAOBAN_OPENID`

- 必填：否
- 敏感：是
- 获取或设置：旧兼容变量保留。该服务显示未迁移，不会读取线上状态或提交业务操作。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `LONG_FOR_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录龙湖天街，在本人 https://gw2c-hw-open.longfor.com/riyuehu-miniapp-prod/service/ryh/user/info 请求中获取token 请求头；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `MALLCOO_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录欣都龙城，在本人 https://m.mallcoo.cn/api/user/user/GetUserAndMallCard 请求中获取JSON 请求体 Header.Token；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `MAWUW_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录馬伍旺饮料厂，在本人 https://webapi.qmai.cn/web/catering/crm/customer-center?appid=wxc1381dc6f2213b72 请求中获取qm-user-token 请求头；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号；兼容 token#附加字段，首个 # 前为 token

### `MIDEA_COOKIE`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录美的会员，在本人 https://mvip.midea.cn/next/mucuserinfo/getmucuserinfo 请求中获取完整 Cookie 请求头；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `MOTO_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：本人摩托范 APP 正常登录、能量账户使用的 Token#UID。
- 填写格式：token#uid，只在首个 # 分割

### `NFHK_COOKIE`

- 必填：否
- 敏感：是
- 获取或设置：本人南航 APP 正常登录、原有里程会话内的 Token。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `PANG_GE_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录胖哥俩肉蟹煲，在本人 https://servicewechat.com/wxe61905cae01a6c7d/67/page-frame.html 请求中获取token 请求头；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `PPX_COOKIE`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录皮皮世界，在本人 https://api.pipix.com/bds/user/user_profile/ 请求中获取Cookie 中 sessionid 的值；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `SHUI_FEI_COOKIE`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录水费易签到，在本人 https://m.ipaiyun.cn/PersonalCenter/PersonalCenter/GetShopMemberDetail 请求中获取请求头 Cookie 与请求体 memberId；通过授权抓包或浏览器开发者工具查看，勿分享凭据。
- 填写格式：Cookie#memberId，只在首个 # 分割

### `TEBU_JSON`

- 必填：否
- 敏感：是
- 获取或设置：本人特步小程序旧会员模式正常登录取得的原驿氪六项授权字段。
- 填写格式：每行一个 JSON，含 ezr-cop-id、ezr-vuid、ezr-userid、ezr-sv、ezr-st、ezr-ss。

### `TIE_BA_COOKIE`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录贴吧签到，在本人 https://tieba.baidu.com/dc/common/tbs 请求中获取完整 Cookie（普通接口也接受单独 BDUSS；任务接口需要 CUID）；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `V2EX_COOKIE`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录V2EX每日签到，在本人 https://www.v2ex.com 请求中获取完整 Cookie 请求头；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `XINXI_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录心喜，在本人 https://api.xinc818.com/mini/user 请求中获取sso 请求头；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `XPFARM_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：旧兼容变量保留。该服务显示未迁移，不会读取线上状态或提交业务操作。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `ZNDS_COOKIE`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录智能电视，在本人 https://www.znds.com/ 请求中获取完整 Cookie 请求头；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `ZX_ICE_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：兼容输入：登录甄稀冰淇淋，在本人 https://msmarket.msx.digitalyili.com/gateway/api/auth/account/user/info 请求中获取access-token 请求头；使用本人授权抓包或开发者工具查看，不分享凭据。
- 填写格式：每行一个账号的完整凭据，不使用 & 或 @ 分隔账号

### `ENABLE_CHECK_TOKEN`

- 必填：否
- 敏感：否
- 获取或设置：手动设置为 true 才进行在线检查；预演无需开启
- 填写格式：true 开启；默认关闭

### `AUTH_CHECK_DRY_RUN`

- 必填：否
- 敏感：否
- 获取或设置：手动设置为 1
- 填写格式：1 为断网预演；默认关闭

### `AUTH_CHECK_ALLOW_MUTATIONS`

- 必填：否
- 敏感：否
- 获取或设置：旧兼容配置可留存，调整为只读后此开关不再触发写入。
- 填写格式：忽略旧值，所有检查均仅走只读接口。

### `QINGLONG_NOTIFY`

- 必填：否
- 敏感：否
- 获取或设置：青龙通知总开关，仅对上架脚本有效。显式设置后覆盖脚本选择列表。
- 填写格式：留空或 auto 按默认和选择列表；1、true、yes、on 开启全部上架脚本；0、false、no、off 关闭全部。

### `QINGLONG_NOTIFY_DIR`

- 必填：否
- 敏感：否
- 获取或设置：可选，使用青龙已有通知模块所在目录，不安装或下载模块
- 填写格式：含 sendNotify.js 的本地目录

### `AMX_LEGACY_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：本人从安慕希旧会员中心正常登录后的会话。
- 填写格式：每行一个旧 Token，优先于用于原组合的 AMX_TOKEN。

### `LONGHU_RYH_TOKEN`

- 必填：否
- 敏感：是
- 获取或设置：本人从龙湖日月湖小程序正常登录后的会话。
- 填写格式：每行一个日月湖 Token，优先于用于原组合的 LONG_FOR_TOKEN。

### `LONGHU_RYH_CLIENT_KEY`

- 必填：否
- 敏感：是
- 获取或设置：本人正常日月湖会话需要客户端字段时填官方请求头原值。
- 填写格式：X-Gaia-Api-Key 的完整值，可留空；只交给日月湖模式。

### `QINGLONG_NOTIFY_SCRIPTS`

- 必填：否
- 敏感：否
- 获取或设置：可选脚本选择列表；设置后仅允许匹配的上架脚本推送。
- 填写格式：用逗号、空格、分号或换行分隔 catalog ID、scripts/相对路径、文件名或文件名通配符；* 匹配全部上架脚本，空值关闭全部。

## 参数获取方法

完整获取说明已写在上方各变量条目中。禁止使用来源不明的第三方提取页，或把凭据粘贴到聊天、Issue 与公开日志。

## 多账号

每行一个账号。统一变量为一行一个 JSON 对象，配套凭据在同一个 credential 字段中；也兼容原变量按行输入。贴吧同一账号分别检查两种接口，统计按账号检查项计数。

## 验证与兼容性

SHA-256 `1ea219fc6824f27826251f408aa39a1790d4d15fc88f90257d788b47004ec427`；基础核验通过，尚未验证真实账号业务；基础证据位于 `projects/checkin/validation/505cfecf6964c372`。

## 副作用与风险

- 只读访问配置账号的本人身份、资料或已授权余额，不执行签到、会话刷新、同步或活动参与。
- 已有的账号验证或风控应在官方入口处理。旧 AUTH_CHECK_ALLOW_MUTATIONS 不再触发有副作用的操作。
- 按原通知开关发送一次脱敏汇总。断网预演禁用网络访问和通知发送。

## 许可证与来源

作者自有来源 `candidates/505cfecf6964c372/sudojia_authcheck.js`。
