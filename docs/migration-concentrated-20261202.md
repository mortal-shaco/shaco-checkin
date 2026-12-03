# 青龙定时任务迁移

批次 `concentrated-20261202`。更新订阅后，停用面板里已退役或下架的旧任务。沿用面板原时区。需要沿用旧时段时，为规范脚本设置对应模式和原时段，每个账号的相同动作只留一个排期。产品的独立业务可以按对应模式分别设定。

## 重复入口

- **吾爱破解每日签到** `scripts/52pojie.js`（`8 0 * * *`）迁到 `scripts/52pojie.py`。核对过的模式为 `52pojie.py 兼容旧 Web 配置`。
  规范排期每天 06:25，原 scripts/52pojie.js 改用 scripts/52pojie.py 后可沿用每天 00:08；同一账号只保留一个排期。
- **微博黄婷婷超话每日任务** `scripts/account2_daily.py`（`28 10 * * *`）迁到 `scripts/wb.py`。核对过的模式为 `--campaign`、`--campaign (WEIBO_ACCOUNTS)`。
  对应命令为 `python3 scripts/wb.py --campaign`。
- **AI IDE 每日签到** `scripts/ai_ide.py`（`0 11 * * *`）迁到 `scripts/qoder_airscript.js`、`scripts/workbuddy_daily.py`、`scripts/trae_checkin.py`。核对过的模式为 `Qoder 旧 AI IDE`、`WorkBuddy 旧 AI IDE`、`Trae 旧 AI IDE`。
  对应命令为 `QODER_MODE=ai-ide node scripts/qoder_airscript.js`、`python3 scripts/workbuddy_daily.py --wb-signin auto`、`python3 scripts/trae_checkin.py checkin`。
- **库街区每日签到** `scripts/astrbot_plugin_kuro.py`（`31 7 * * *`）迁到 `scripts/kurobbs_sign.py`。核对过的模式为 `--mode forum`。
  对应命令为 `python3 scripts/kurobbs_sign.py --mode forum`。
- **Buddy 加油站积分助手** `scripts/buddy_credits.py`（`21 8,12,16,20 * * *`）迁到 `scripts/workbuddy_daily.py`。核对过的模式为 `--buddy-credits run`。
  对应命令为 `python3 scripts/workbuddy_daily.py --buddy-credits run`。
- **霸王茶姬签到** `scripts/bwcj.py`（`31 9,18 * * *`）迁到 `scripts/sudojia_bwtea.js`。核对过的模式为 `BWCJ_MODE=sign`。
  原 scripts/bwcj.py 的 `31 9,18 * * *` 调度迁移至 `BWCJ_MODE=sign node scripts/sudojia_bwtea.js`。现有脚本的 `53 0 * * *` 保留 `expiry` 模式。
- **全民K歌每日任务** `scripts/ck_kgqq.py`（`35 2 * * *`）迁到 `scripts/kgqq.py`。核对过的模式为 `default (KGQQ)`、`KGQQ_LOTTERY=1`。
  对应命令为 `python3 scripts/kgqq.py`、`KGQQ_LOTTERY=1 python3 scripts/kgqq.py`。
- **小米运动** `scripts/ck_mimotion.py`（`1 0 * * *`）迁到 `scripts/mimotion.py`。核对过的模式为 `MIMOTION_PROVIDER=huami`。
  旧 `1 0 * * *` 继续沿用面板时区，命令改为 `MIMOTION_PROVIDER=huami python3 scripts/mimotion.py`，保留原 Huami 登录通道。同一账号只保留一个排期。
- **文体未来荟签到与积分查询** `scripts/comeonbabyy1_qiandao_jiaob_wentiweilaihui.py`（`47 9 * * *`）迁到 `scripts/wentiweilaihui.py`。核对过的模式为 `venue`、`--legacy-wtmp`、`--legacy-points`。
  保留场馆默认 31 1 1 1 1。将旧万象星 47 9 * * * 的任务命令改为 python3 scripts/wentiweilaihui.py --legacy-wtmp，沿用面板时区。
- **每日积分签到** `scripts/daily_checkin.js`（`30 11 * * *`）迁到 `scripts/workbuddy_daily.py`、`scripts/trae_checkin.py`。核对过的模式为 `--wb-signin auto`、`checkin`。
  对应命令为 `python3 scripts/workbuddy_daily.py --wb-signin auto`、`python3 scripts/trae_checkin.py checkin`。
- **豆包天天领额度签到** `scripts/doubao_daily.py`（`23 9 * * *`）迁到 `scripts/doubaowork_daily.py`。核对过的模式为 `--legacy-daily (custom)`、`--legacy-daily (campaign)`。
  对应命令为 `python3 scripts/doubaowork_daily.py --legacy-daily`。
- **终末地签到** `scripts/endfield_auto_signin.py`（`35 8 * * *`）迁到 `scripts/skland_daily.py`。核对过的模式为 `community`、`--endfield`。
  保留森空岛 33 1 * * *。将终末地原 35 8 * * * 的任务命令改为 python3 scripts/skland_daily.py --endfield，沿用其青龙时区。
- **鸿星尔克签到** `scripts/erke.py`（`12 1 1 1 1`）迁到 `scripts/comeonbabyy1_qiandao_jiaob_erke.py`。核对过的模式为 `default`。
  对应命令为 `python3 scripts/comeonbabyy1_qiandao_jiaob_erke.py`。
- **阴阳师官网视频与原画** `scripts/get_yys_cgvideo.py`（`11 9 * * 0`）迁到 `scripts/get_yys_imagelinks.py`。核对过的模式为 `--mode videos --layout legacy`。
  保留原面板时区与视频 `11 9 * * 0`，使用`python3 scripts/get_yys_imagelinks.py --mode videos --layout legacy`。原画 `28 9 * * 0` 用 `python3 scripts/get_yys_imagelinks.py --mode images --layout classic`，绘卷另设显式任务；用三条独立任务替换联合任务时可容许队列晚启动。
- **华润通微信版签到** `scripts/huaruntong_wx.py`（`18 1 1 1 1`）迁到 `scripts/comeonbabyy1_qiandao_jiaob_huaruntong_wx.py`。核对过的模式为 `default`。
  对应命令为 `python3 scripts/comeonbabyy1_qiandao_jiaob_huaruntong_wx.py`。
- **jcqd 多站签到** `scripts/jcqd.py`（`5 1 * * *`）迁到 `scripts/ikuuu_checkin.py`、`scripts/sspanel_multi.py`。核对过的模式为 `IKUUU_MODE=jcqd`、`--jcqd`。
  原脚本每日 01:05。若 JCQD_TASKS 未设置，或显式含 ikuuu，改为 `IKUUU_MODE=jcqd python3 scripts/ikuuu_checkin.py`。若显式含 v2free 或 gw，增加同一排期 `python3 scripts/sspanel_multi.py --jcqd`。两个模式均只执行选中的原站点，已由较早迁移的规范配置覆盖的同站账号会去重。
- **ikuuu 每日签到** `scripts/jihcang_daily.py`（`45 9 * * *`）迁到 `scripts/ikuuu_checkin.py`。核对过的模式为 `IKUUU_MODE=legacy`。
  对应命令为 `IKUUU_MODE=legacy python3 scripts/ikuuu_checkin.py`。
- **库街区社区与游戏签到** `scripts/kurobbs.py`（`43 9 * * *`）迁到 `scripts/kurobbs_sign.py`。核对过的模式为 `--mode all-roles`。
  对应命令为 `python3 scripts/kurobbs_sign.py --mode all-roles`。
- **库街区自动签到** `scripts/kurobbs_c0f8e834c99a.py`（`55 9 * * *`）迁到 `scripts/kurobbs_sign.py`。核对过的模式为 `--mode rewards`。
  对应命令为 `python3 scripts/kurobbs_sign.py --mode rewards`。
- **华润通Ole签到** `scripts/ole.py`（`6 1 1 1 1`）迁到 `scripts/comeonbabyy1_qiandao_jiaob_ole.py`。核对过的模式为 `OLE_ACCOUNT_SOURCE=legacy`。
  对应命令为 `OLE_ACCOUNT_SOURCE=legacy python3 scripts/comeonbabyy1_qiandao_jiaob_ole.py`。
- **每日任务聚合** `scripts/polymerization.js`（`41 9 * * *`）迁到 `scripts/smzdm_checkin.js`、`scripts/acfun.py`、`scripts/checkin_baiduwp.py`、`scripts/youdao.py`、`scripts/sudojia_v2ex.js`、`scripts/iqiyi_checkin.py`、`scripts/task_98d86c7c.js`、`scripts/aliyunpan_checkin.py`、`scripts/fnnasclub.py`、`scripts/enshan_checkin.py`、`scripts/bilibili.py`、`scripts/kgqq.py`、`scripts/baidu.py`。核对过的模式为 `SMZDM 旧聚合`、`ACFUN 旧聚合`、`BAIDUWP 旧聚合`、`YOUDAO 旧聚合`、`V2EX 旧聚合`、`IQIYI 旧聚合`、`TIEBA 旧聚合`、`ALIYUN 旧聚合`、`FNNASCLUB 旧聚合`、`ENSHAN 旧聚合`、`BILIBILI 旧聚合`、`KGQQ 旧聚合`、`BAIDU 旧聚合`。
  对应命令为 `SMZDM_ACTION=legacy-combo node scripts/smzdm_checkin.js`、`python3 scripts/acfun.py`、`python3 scripts/checkin_baiduwp.py`、`python3 scripts/youdao.py`、`node scripts/sudojia_v2ex.js`、`python3 scripts/iqiyi_checkin.py`、`node scripts/task_98d86c7c.js`、`python3 scripts/aliyunpan_checkin.py`、`python3 scripts/fnnasclub.py`、`python3 scripts/enshan_checkin.py`、`python3 scripts/bilibili.py`、`python3 scripts/kgqq.py`、`python3 scripts/baidu.py`。
- **领克签到与账户任务** `scripts/ql_lynk.py`（`56 10 * * *`）迁到 `scripts/lynkco_qinglong_single.py`。核对过的模式为 `LYNKCO_MODE=legacy`。
  对应命令为 `LYNKCO_MODE=legacy python3 scripts/lynkco_qinglong_single.py`。
- **Trae Work 每日签到** `scripts/server_checkin.js`（`21 11 * * *`）迁到 `scripts/trae_checkin.py`。核对过的模式为 `checkin`、`status`。
  对应命令为 `python3 scripts/trae_checkin.py checkin`、`python3 scripts/trae_checkin.py status`。
- **顺丰快递积分任务** `scripts/sf.py`（`16 1 1 1 1`）迁到 `scripts/comeonbabyy1_qiandao_jiaob_sf.py`。核对过的模式为 `SF_MODE=points`。
  对应命令为 `SF_MODE=points python3 scripts/comeonbabyy1_qiandao_jiaob_sf.py`。
- **顺丰速运签到** `scripts/sfsu_checkin.py`（`17 0 * * *`）迁到 `scripts/comeonbabyy1_qiandao_jiaob_sf.py`。核对过的模式为 `SF_MODE=activities`、`SF_MODE=all`。
  对应命令为 `SF_MODE=activities python3 scripts/comeonbabyy1_qiandao_jiaob_sf.py`、`SF_MODE=all python3 scripts/comeonbabyy1_qiandao_jiaob_sf.py`。
- **上海云媒体积分任务** `scripts/shyp.py`（`49 9 * * *`）迁到 `scripts/auto_buy.py`。核对过的模式为 `SHYP_TASK=points SHYP_POINTS_MODE=legacy`。
  原 scripts/shyp.py 的 `49 9 * * *` 执行 `SHYP_TASK=points SHYP_POINTS_MODE=legacy python3 scripts/auto_buy.py`。
- **稀土掘金每日签到** `scripts/sudojia_juejin.js`（`43 2 * * *`）迁到 `scripts/auto_juejin.js`。核对过的模式为 `default`。
  对应命令为 `node scripts/auto_juejin.js`。
- **库街区每日签到** `scripts/sudojia_kuro.js`（`4 2 * * *`）迁到 `scripts/kurobbs_sign.py`。核对过的模式为 `--mode daily`。
  对应命令为 `python3 scripts/kurobbs_sign.py --mode daily`。
- **龙湖天街** `scripts/sudojia_longfor.js`（`39 1 * * *`）迁到 `scripts/longhu.py`。核对过的模式为 `--legacy-lottery`。
  对应命令为 `python3 scripts/longhu.py --legacy-lottery`。
- **上海杨浦** `scripts/sudojia_shmedia.js`（`53 1 * * *`）迁到 `scripts/auto_buy.py`。核对过的模式为 `SHYP_TASK=points SHYP_POINTS_MODE=media`。
  原 scripts/sudojia_shmedia.js 的 `53 1 * * *` 执行 `SHYP_TASK=points SHYP_POINTS_MODE=media python3 scripts/auto_buy.py`。
- **SSPANEL面板签到** `scripts/sudojia_sspanel.js`（`34 0 * * *`）迁到 `scripts/sspanel_multi.py`。核对过的模式为 `--site-accounts`。
  原 `scripts/sudojia_sspanel.js` 的 `34 0 * * *` 调度迁移到 `python3 scripts/sspanel_multi.py --site-accounts`，保留 `SITE_ACCOUNTS` 与原站点选项。
- **小米社区-小程序** `scripts/sudojia_xiaomi_community.js`（`25 1 * * *`）迁到 `scripts/xiaomi_sign.py`。核对过的模式为 `--community`。
  对应命令为 `python3 scripts/xiaomi_sign.py --community`。
- **所有女生会员服务中心积分版** `scripts/synspoint.py`（`16 8,12 * * *`）迁到 `scripts/sudojia_allgirls.js`。核对过的模式为 `--points`。
  对应命令为 `node scripts/sudojia_allgirls.js --points`。
- **WorkBuddy 与 Trae 每日签到** `scripts/task_0120c7e1.py`（`22 11 * * *`）迁到 `scripts/workbuddy_daily.py`、`scripts/trae_checkin.py`。核对过的模式为 `--wb-signin auto`、`checkin`、`--wb-signin status --json --remind`、`status`。
  对应命令为 `python3 scripts/workbuddy_daily.py --wb-signin auto`、`python3 scripts/trae_checkin.py checkin`、`python3 scripts/workbuddy_daily.py --wb-signin status --json --remind`、`python3 scripts/trae_checkin.py status`。
- **欢太商城每日任务** `scripts/task_0b0caa60.py`（`46 10 * * *`）迁到 `scripts/sudojia_opposhop.js`。核对过的模式为 `--heytap`。
  按原面板时区保留原欢太 `46 10 * * *`，使用`node scripts/sudojia_opposhop.js --heytap`。若队列可能晚启动，把积分商城 `12 0 * * *` 也拆为 `node scripts/sudojia_opposhop.js --campaign`，两条独立任务替换联合任务。
- **每日打卡签到** `scripts/task_0c4949f3.py`（`34 10 * * *`）迁到 `scripts/wb.py`、`scripts/miyoushe_sign.py`、`scripts/kurobbs_sign.py`。核对过的模式为 `微博旧组合`、`米游社旧组合`、`库街区旧组合`。
  对应命令为 `python3 scripts/wb.py --legacy-combo`、`python3 scripts/miyoushe_sign.py --mode legacy-combo`、`python3 scripts/kurobbs_sign.py --mode legacy-combo`。
- **掘金好好生活计划打卡** `scripts/task_0e52328d.py`（`2 1 * * *`）迁到 `scripts/auto_juejin.js`。核对过的模式为 `--friends`。
  对应命令为 `node scripts/auto_juejin.js --friends`。
- **网易云音乐每日签到** `scripts/task_2066e906.py`（`41 8 * * *`）迁到 `scripts/netease_task.py`。核对过的模式为 `default (WYY_ACCOUNTS)`。
  对应命令为 `python3 scripts/netease_task.py`。
- **AnyRouter 自动签到** `scripts/task_7d0a3609.py`（`42 9 * * *`）迁到 `scripts/anyrouter_signin.py`。核对过的模式为 `--legacy`。
  对应命令为 `python3 scripts/anyrouter_signin.py --legacy`。
- **米游社原神自动签到** `scripts/task_b59e3196.py`（`56 1 * * *`）迁到 `scripts/miyoushe_sign.py`。核对过的模式为 `--mode role`。
  对应命令为 `python3 scripts/miyoushe_sign.py --mode role`。
- **AI 积分签到** `scripts/task_ed929736.py`（`25 8,11,14,17,20,23 * * *`）迁到 `scripts/workbuddy_daily.py`、`scripts/trae_checkin.py`。核对过的模式为 `--wb-signin auto --legacy-ai-credit`、`checkin --legacy-ai-credit`、`--wb-signin status --legacy-ai-credit`、`status --legacy-ai-credit`。
  原 `25 8,11,14,17,20,23 * * *` 继续沿用面板已有时区。领取采用 `python3 scripts/workbuddy_daily.py --wb-signin auto --legacy-ai-credit` 和 `python3 scripts/trae_checkin.py checkin --legacy-ai-credit`，仅为原选择的平台分别配置。旧只读任务沿用相同时段，以对应的 `--wb-signin status --legacy-ai-credit` 或 `status --legacy-ai-credit` 命令替换领取命令。两个显式模式只读取 `AICREDIT_ACCOUNTS` 中对应平台的账号。拆排时，在原规范任务的命令前加 `AICREDIT_ACCOUNTS=`，仅该规范任务忽略旧名单。
- **M-SEC 每日签到** `scripts/task_f37fb5e9.py`（`6 8 * * *`）迁到 `scripts/ez.py`。核对过的模式为 `--mode msec`。
  对应命令为 `python3 scripts/ez.py --mode msec`。
- **星辰超级智能体签到** `scripts/teleagent_checkin.py`（`12 10 * * *`）迁到 `scripts/teleagent_daily.py`。核对过的模式为 `--console`。
  对应命令为 `python3 scripts/teleagent_daily.py --console`。
- **塔吉多每日任务** `scripts/tjd_daily.py`（`24 2 * * *`）迁到 `scripts/nte.py`。核对过的模式为 `--mode tjd`。
  对应命令为 `python3 scripts/nte.py --mode tjd`。
- **塔斯汀汉堡签到** `scripts/tsthb_checkin.py`（`19 1 * * *`）迁到 `scripts/tastin_checkin.py`。核对过的模式为 `TASTIN_ACCOUNT_SOURCE=legacy`。
  规范排期每天 11:04。原 01:19 脚本迁到同一路径并设 TASTIN_ACCOUNT_SOURCE=legacy；分开保留时 11:04 运行使用 current，同一账号只放一个时段。
- **微博超话网页签到评论** `scripts/weibo_checkin.py`（`28 8 * * *`）迁到 `scripts/wb.py`。核对过的模式为 `--web-topics`。
  对应命令为 `python3 scripts/wb.py --web-topics`。
- **WorkBuddy签到** `scripts/workbuddy.py`（`45 1 * * *`）迁到 `scripts/workbuddy_daily.py`。核对过的模式为 `--wb-signin auto`。
  对应命令为 `python3 scripts/workbuddy_daily.py --wb-signin auto`。
- **WPS打卡活动信息** `scripts/wps_clock_in.py`（`43 1 * * *`）迁到 `scripts/daily_benefits.py`。核对过的模式为 `--clock-info`。
  对应命令为 `python3 scripts/daily_benefits.py --clock-info`。
- **有道云笔记签到** `scripts/youdaonote.py`（`50 9 * * *`）迁到 `scripts/youdao.py`。核对过的模式为 `--sign-only`。
  对应命令为 `python3 scripts/youdao.py --sign-only`。
- **阴阳师绘卷时间获取** `scripts/yyshuijuantime.py`（`39 2 * * *`）迁到 `scripts/get_yys_imagelinks.py`。核对过的模式为 `--mode huijuan`。
  保留原面板时区与绘卷 `39 2 * * *`，使用`python3 scripts/get_yys_imagelinks.py --mode huijuan`。与原画、视频一起分开运行时，停用无参数的联合任务，避免重复。

## 原路径功能调整

- **头歌平台课堂签到** [`scripts/educoder.py`](scripts/educoder.py.md)（`54 8,10,14,16 * * 1-5`）。保留本人正常登录、考勤状态和历史查询。课堂签到和身份核验按课程要求在头歌官方界面完成。
- **沪上阿姨签到** [`scripts/hsay.py`](scripts/hsay.py.md)（`21 9,18 * * *`）。保留本人资料、积分流水和签到统计查询。签到经官方小程序由本人完成。
- **好游快爆游戏签到** [`scripts/hykb_gamesign.js`](scripts/hykb_gamesign.js.md)（`50 1 * * *`）。保留活动查看、本人会话检查、签到及回执。试玩和分享由本人在好游快爆官方 App 完成。
- **塔吉多（异环）自动签到** [`scripts/nte.py`](scripts/nte.py.md)（`0 1 * * *`）。保留已核实的 H5 业务。原生社区和云异环的客户端专用操作由本人在官方界面完成。
- **多合一账号失效检测** [`scripts/sudojia_authcheck.js`](scripts/sudojia_authcheck.js.md)（`32 12,21 * * *`）。保留规范脚本支持的只读账号检查及帮助中的独立查询。厚工坊、海澜之家游戏、老板电器、兴攀农场的旧配置只记录未迁移，请在服务方可核验的官方入口检查。
- **馬伍旺饮料厂** [`scripts/sudojia_mawuwang.js`](scripts/sudojia_mawuwang.js.md)（`13 0 * * *`）。保留本人会话核对、资料、当日签到状态、积分及积分到期查询。签到经官方小程序由本人完成。
- **望潮阅读有礼** [`scripts/wangchao.py`](scripts/wangchao.py.md)（`11 2 * * *`）。保留官方网页的本人状态查询。阅读及抽奖由本人在望潮官方界面完成。

## 下架入口

- **安徽工业大学晚寝签到** `scripts/ahut.py`（`20 21 * * *`）。晚寝考勤缺少可核实的普通学生外部查询和办理权限。停用原定时任务。从学校指定的安工大学生考勤系统查看并完成当日晚寝考勤。
- **时光相册每日签到** `scripts/ck_everphoto.py`（`3 0 * * *`）。时光相册已停止运营和签到任务。更新订阅后禁用原 00:03 签到，删除本地旧脚本与仅供此任务使用的账号配置。
- **FreeNom 域名续期维护** `scripts/ck_freenom.py`（`30 7 */10 * *`）。Freenom 已宣布退出域名业务，原免费续期流程无法确认。更新订阅后禁用原 07:30 自动续期，在当前注册商或注册局查询本人域名到期日和续期方式。
- **中山大学人脸签到** `scripts/cli.py`（`*/5 7-22 * * *`）。旧入口无法核实本人身份及当前活动查询授权。停用原定时任务。按组织者通知从学校指定的企业微信或官方终端进入当前活动，在现场完成本人身份核验并查阅回执。
- **大潮App签到阅读** `scripts/dachao.py`（`22 10,14,18 * * *`）。旧活动缺少可核实的普通会员授权接口，无法继续自动办理。停用原定时任务。从大潮 App 的活动入口查看签到、阅读及会员积分。
- **二重螺旋皎皎角每日任务** `scripts/daily_tasks.py`（`3 8 * * *`）。旧活动缺少可核实的普通会员授权接口，无法继续自动办理。停用原定时任务。使用《二重螺旋》官方渠道进入皎皎角，由本人查询并完成仍开放的社区任务。
- **电子科大返校疫情健康打卡** `scripts/dailycheck.py`（`33 9 * * *`）。旧返校健康填报的现行要求和可用性无法核实。停用原定时任务。按电子科技大学的新通知从成电智慧学工办理，填报时使用本人实际情况。
- **今日校园信息收集** `scripts/dailycp.py`（`57 8 * * *`）。旧入口的学校租户和本人业务权限无法重新核验。停用原定时任务。从学校统一身份门户进入今日校园，按所在学校和本人身份办理对应任务。
- **电子科大晚安成电打卡** `scripts/faq_daily_checkin.py`（`25 21 * * *`）。未能核实晚安成电的外部本人考勤和回执授权。停用原定时任务。按学校通知从成电智慧学工查看晚安成电任务，在实际地点由本人完成打卡。
- **今日校园广东海洋大学签到** `scripts/fcpdaily_2_0.py`（`58 9 * * *`）。旧入口的学校租户和本人业务权限无法重新核验。停用原定时任务。从学校统一身份门户进入今日校园，按所在学校和本人身份办理对应任务。
- **今日校园同学列表** `scripts/find_student.py`（`59 10 * * *`）。旧入口的学校租户和本人业务权限无法重新核验。停用原定时任务。从学校统一身份门户进入今日校园，按所在学校和本人身份办理对应任务。
- **我在校园日检日报** `scripts/hotococoaco_wozaixiaoyuanpuncher_actions_wzxy.py`（`3 8,12,18 * * *`）。原学生服务域名不可解析，原申报和回执无法核实。停用原定时任务。从学校通知指定的我在校园入口查询当前安排，由本人填写实际情况。
- **咔叽网单每日签到** `scripts/littlewuh_qinglongbox_dailycheckin_scripts.py`（`16 2 * * *`）。新版同品牌入口与旧论坛的会话兼容性无法核实。停用原定时任务。从可核验的当前官方渠道询问账号和论坛签到服务，停用旧会话配置。
- **蘑菇钉实习打卡** `scripts/mogu_2_0.py`（`1 18 * * *`）。工学云旧入口无法核实普通学生的外部考勤和周报授权。停用原定时任务。使用学校指定的蘑菇钉或工学云入口，由本人在实际实习地点完成考勤并填写真实记录。
- **NDNU第二课堂签到签退** `scripts/ndnu.py`（`*/5 7-22 * * *`）。本活动要求现场由本人完成身份核验。停用原定时任务。从宁德师范学院第二课堂成绩单官方微信公众号进入我是学生，按活动要求现场签到签退或核对记录。
- **微微免费电话签到** `scripts/qiandao.py`（`33 10 * * *`）。旧签到与事件上报没有可核实的安全本人授权接口。停用原定时任务。从可核验的微微官方 App 查询服务和签到状态，停用旧事件上报配置。
- **成都大学ISP每日登记** `scripts/services.js`（`1 7 * * *`）。旧入口缺少可核实的当前本人授权及任务回执，无法继续自动办理。停用原定时任务。从成都大学的官方 ISP 入口本人登录、查询并办理当前要求的登记。
- **书亦烧仙草签到** `scripts/shuyi.py`（`51 0 * * *`）。旧签到要求本人完成服务验证。停用原定时任务。从书亦烧仙草官方小程序查询并完成签到。
- **香蕉视频每日任务** `scripts/sudojia_bananavideo.js`（`19 0 * * *`）。旧渠道的运营身份与本人授权无法核实。停用原定时任务。通过服务方可独立核验的官方入口向客服查询账号和活动。
- **七彩虹商城** `scripts/sudojia_colorful_mall.js`（`22 0 * * *`）。旧活动缺少可核实的普通会员授权接口，无法继续自动办理。停用原定时任务。从七彩虹官方商城查看会员签到与积分。社区互动由本人在官方社区完成。
- **飞蚂蚁旧衣回收** `scripts/sudojia_flyant.js`（`50 0 * * *`）。旧活动缺少可核实的普通会员授权接口，无法继续自动办理。停用原定时任务。使用飞蚂蚁官方小程序查看签到、环保豆及仍开放的活动。
- **海澜之家-游戏** `scripts/sudojia_hlzj_game.js`（`20 8,15,20 * * *`）。旧活动缺少可核实的普通会员授权接口，无法继续自动办理。停用原定时任务。使用海澜之家官方会员入口，查看游戏活动是否开放并在端内操作。
- **江淮卡友** `scripts/sudojia_jhcard.js`（`7 0 * * *`）。旧入口没有可核实的安全登录通路。停用原定时任务。使用江淮卡友官方 App 查看积分和可用活动。
- **多娇江山** `scripts/sudojia_jiangshan.js`（`20 2 * * *`）。旧活动缺少可核实的普通会员授权接口，无法继续自动办理。停用原定时任务。在多娇江山官方 App 查看签到、任务中心和阅读活动，并在端内完成本人互动。
- **顾家家居签到** `scripts/sudojia_kukahome.js`（`9 2 * * *`）。旧活动缺少可核实的普通会员授权接口，无法继续自动办理。停用原定时任务。从顾家家居官方会员入口办理签到并查看积分。
- **老板电器服务微商城** `scripts/sudojia_laoban.js`（`6 1 * * *`）。旧活动缺少可核实的安全会话和会员授权。停用原定时任务。使用老板电器官方服务入口询问会员活动、积分和奖励。
- **蜜雪冰城每日签到** `scripts/sudojia_mxbc.js`（`22 1 * * *`）。签到与会员查询均缺少可核实的普通外部授权接口。停用原定时任务。从蜜雪冰城官方小程序手动签到并查看会员状态。
- **奈雪点单** `scripts/sudojia_naixue.js`（`32 1 * * *`）。旧活动缺少可核实的普通会员授权接口，无法继续自动办理。停用原定时任务。从奈雪官方 App 或小程序办理签到并查看奈雪币。
- **星妈优选** `scripts/sudojia_starmom.js`（`42 0 * * *`）。旧活动缺少可核实的普通会员授权接口，无法继续自动办理。停用原定时任务。从飞鹤官网进入星妈会或官方购物入口，以本人会员身份查积分和活动。
- **新湖南每日签到** `scripts/sudojia_xhn.js`（`51 1 * * *`）。旧活动缺少可核实的普通会员授权接口，无法继续自动办理。停用原定时任务。在新湖南客户端「我的」页面完成签到、每日任务并查询积分。
- **享玩游戏APP** `scripts/sudojia_xiangwan.js`（`15 2 * * *`）。旧活动缺少可核实的普通会员授权接口，无法继续自动办理。停用原定时任务。通过可核验的官方 App 查看账号余额及仍开放的签到奖励。
- **兴攀农场** `scripts/sudojia_xpfarm.js`（`36 11,18 * * *`）。旧会员主机无法解析，未核实新的会员入口。停用原定时任务。通过可核验的官方渠道询问会员资格及活动，停用旧主机和配置。
- **蘑菇钉工学云打卡** `scripts/task_3827d2e0.js`（`3 8,18 * * *`）。工学云旧入口无法核实普通学生的外部考勤和周报授权。停用原定时任务。使用学校指定的蘑菇钉或工学云入口，由本人在实际实习地点完成考勤并填写真实记录。
- **职校家园实习签到** `scripts/task_44c372a3.py`（`39 10 * * *`）。旧入口缺少可核实的当前本人授权及任务回执，无法继续自动办理。停用原定时任务。使用学校指定的职校家园 App，由本人查看实习档案并完成现场签到。
- **昆明医科大疫情健康填报** `scripts/task_4f815667.py`（`43 8 * * *`）。旧健康申报服务不可用，现行校方报到使用新的系统。停用原定时任务。如学校发布新的填报通知，从昆明医科大学官网进入通知指定的系统，由本人按实际情况办理。
- **工软校园健康填报** `scripts/task_64f5e3fd.py`（`47 8 * * *`）。旧入口缺少可核实的当前本人授权及任务回执，无法继续自动办理。停用原定时任务。如学校仍有健康填报要求，从学校指定的官方入口本人登录并据实办理。
- **校趣多健康打卡** `scripts/task_8f5c26da.py`（`1 6 * * *`）。旧入口缺少可核实的当前本人授权及任务回执，无法继续自动办理。停用原定时任务。按学校当前通知进入校趣多，由本人据实提交需要的健康打卡并查看回执。
- **昆医大疫情防控填报** `scripts/task_8f8ad2c5.py`（`53 7,15 * * *`）。旧健康申报服务不可用，现行校方报到使用新的系统。停用原定时任务。如学校发布新的填报通知，从昆明医科大学官网进入通知指定的系统，由本人按实际情况办理。
- **今日校园问卷** `scripts/task_9de2360b.py`（`36 9 * * *`）。旧入口的学校租户和本人业务权限无法重新核验。停用原定时任务。从学校统一身份门户进入今日校园，按所在学校和本人身份办理对应任务。
- **TJUPT每日签到** `scripts/task_b80894cb.py`（`13 9 * * *`）。旧签到需要站点验证，外部状态读取授权未核实。停用原定时任务。从 TJUPT 官方页面以本人账号查看和完成签到。
- **今日校园辅导员签到** `scripts/task_c04cea4d.py`（`0 21 * * *`）。旧入口的学校租户和本人业务权限无法重新核验。停用原定时任务。从学校统一身份门户进入今日校园，按所在学校和本人身份办理对应任务。
- **今日校园东北大学秦皇岛分校签到** `scripts/task_d941771d.py`（`47 10 * * *`）。旧入口的学校租户和本人业务权限无法重新核验。停用原定时任务。从学校统一身份门户进入今日校园，按所在学校和本人身份办理对应任务。
- **昆明医科大学健康登记** `scripts/task_eddc6997.py`（`49 10 * * *`）。旧健康申报服务不可用，现行校方报到使用新的系统。停用原定时任务。如学校发布新的填报通知，从昆明医科大学官网进入通知指定的系统，由本人按实际情况办理。
- **重庆工程职院顶岗实习** `scripts/task_f8f6237c.py`（`49 8 * * *`）。旧入口缺少可核实的当前本人授权及任务回执，无法继续自动办理。停用原定时任务。从重庆工程职院指定的官方实习平台完成本人考勤并据实填写报告。
- **安徽工业大学晚寝考勤** `scripts/task_ffb00b6d.py`（`26 21 * * *`）。晚寝考勤缺少可核实的普通学生外部查询和办理权限。停用原定时任务。从学校指定的安工大学生考勤系统查看并完成当日晚寝考勤。
- **统一茄皇集市抽奖** `scripts/tyqhdraw.py`（`0 0 0 * * *`）。旧活动的有效性和会员授权无法核实，抽奖需要本人验证。停用原定时任务。从统一茄皇官方活动渠道核对当前开放活动，并按官方规则参与或查询奖品。
- **我在校园日检日报** `scripts/wzxy_dailyreport.py`（`32 8,12,20 * * *`）。原学生服务域名不可解析，原申报和回执无法核实。停用原定时任务。从学校通知指定的我在校园入口查询当前安排，由本人填写实际情况。
- **极核ZEEHO每日签到** `scripts/zeeho_signin.py`（`32 8 * * *`）。旧活动缺少可核实的普通会员授权接口，无法继续自动办理。停用原定时任务。从极核 ZEEHO 官方 App 查看活动、手动签到和领取本人奖励。
- **极氪每日签到与奖励领取** `scripts/zeekr_egern.js`（`14 0 * * *`）。旧活动缺少可核实的普通会员授权接口，无法继续自动办理。停用原定时任务。在极氪 App 参加签到并查看和领取本人奖励。
