# 完整定时任务表

业务 Cron 已错峰排布。返回 [`目录首页`](README.md)。

<table>
<thead>
<tr>
<th nowrap>任务名称</th>
<th>脚本</th>
<th>青龙命令</th>
<th>建议 Cron</th>
<th nowrap>管理状态</th>
<th>详单</th>
</tr>
</thead>
<tbody>
<tr>
<td nowrap>依赖安装</td>
<td><code>scripts/install_dependencies.sh</code></td>
<td><code>task scripts/install_dependencies.sh</code></td>
<td><code>23 4 * * 1</code></td>
<td nowrap>维护任务</td>
<td>—</td>
</tr>
<tr>
<td nowrap>春风动力签到</td>
<td><code>scripts/cfmoto_checkin.py</code></td>
<td><code>task scripts/cfmoto_checkin.py</code></td>
<td><code>5 0 * * *</code></td>
<td nowrap>上架</td>
<td><a href="../scripts/cfmoto_checkin.py.md">cfmoto_checkin.py.md</a>（<code>docs/scripts/cfmoto_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>快手奖励任务</td>
<td><code>scripts/kuaishou_reward_status.py</code></td>
<td><code>python3 scripts/kuaishou_reward_status.py</code></td>
<td><code>22 8,14,20 * * *</code></td>
<td nowrap>上架</td>
<td><a href="../scripts/kuaishou_reward_status.py.md">kuaishou_reward_status.py.md</a>（<code>docs/scripts/kuaishou_reward_status.py.md</code>）</td>
</tr>
<tr>
<td nowrap>摩托范每日签到</td>
<td><code>scripts/sudojia_moto.js</code></td>
<td><code>node scripts/sudojia_moto.js</code></td>
<td><code>26 0 * * *</code></td>
<td nowrap>上架</td>
<td><a href="../scripts/sudojia_moto.js.md">sudojia_moto.js.md</a>（<code>docs/scripts/sudojia_moto.js.md</code>）</td>
</tr>
<tr>
<td nowrap>中国电信签到与金币查询</td>
<td><code>scripts/10000.js</code></td>
<td><code>node scripts/10000.js</code></td>
<td><code>10 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/10000.js.md">10000.js.md</a>（<code>docs/scripts/10000.js.md</code>）</td>
</tr>
<tr>
<td nowrap>139云盘云朵任务</td>
<td><code>scripts/139_yunduo.py</code></td>
<td><code>python3 scripts/139_yunduo.py</code></td>
<td><code>11 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/139_yunduo.py.md">139_yunduo.py.md</a>（<code>docs/scripts/139_yunduo.py.md</code>）</td>
</tr>
<tr>
<td nowrap>天翼云盘每日签到及抽奖</td>
<td><code>scripts/189.py</code></td>
<td><code>python3 scripts/189.py</code></td>
<td><code>44 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/189.py.md">189.py.md</a>（<code>docs/scripts/189.py.md</code>）</td>
</tr>
<tr>
<td nowrap>2cycd 论坛自动签到</td>
<td><code>scripts/2cycd.py</code></td>
<td><code>python3 scripts/2cycd.py</code></td>
<td><code>0 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/2cycd.py.md">2cycd.py.md</a>（<code>docs/scripts/2cycd.py.md</code>）</td>
</tr>
<tr>
<td nowrap>2cycdx自动签到</td>
<td><code>scripts/2cycdx.py</code></td>
<td><code>python3 scripts/2cycdx.py</code></td>
<td><code>45 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/2cycdx.py.md">2cycdx.py.md</a>（<code>docs/scripts/2cycdx.py.md</code>）</td>
</tr>
<tr>
<td nowrap>51CTO博客每日签到</td>
<td><code>scripts/51cto_sign.js</code></td>
<td><code>node scripts/51cto_sign.js</code></td>
<td><code>17 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/51cto_sign.js.md">51cto_sign.js.md</a>（<code>docs/scripts/51cto_sign.js.md</code>）</td>
</tr>
<tr>
<td nowrap>吾爱破解每日签到</td>
<td><code>scripts/52pojie.js</code></td>
<td><code>node scripts/52pojie.js</code></td>
<td><code>8 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/52pojie.js.md">52pojie.js.md</a>（<code>docs/scripts/52pojie.js.md</code>）</td>
</tr>
<tr>
<td nowrap>吾爱破解每日签到</td>
<td><code>scripts/52pojie.py</code></td>
<td><code>python3 scripts/52pojie.py</code></td>
<td><code>25 6 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/52pojie.py.md">52pojie.py.md</a>（<code>docs/scripts/52pojie.py.md</code>）</td>
</tr>
<tr>
<td nowrap>55188论坛签到</td>
<td><code>scripts/55188auto.py</code></td>
<td><code>python3 scripts/55188auto.py</code></td>
<td><code>27 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/55188auto.py.md">55188auto.py.md</a>（<code>docs/scripts/55188auto.py.md</code>）</td>
</tr>
<tr>
<td nowrap>69云签到</td>
<td><code>scripts/69yun_checkin.py</code></td>
<td><code>python3 scripts/69yun_checkin.py</code></td>
<td><code>20 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/69yun_checkin.py.md">69yun_checkin.py.md</a>（<code>docs/scripts/69yun_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>七日杀中文网每日签到</td>
<td><code>scripts/7risha_checkin.js</code></td>
<td><code>node scripts/7risha_checkin.js</code></td>
<td><code>* * * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/7risha_checkin.js.md">7risha_checkin.js.md</a>（<code>docs/scripts/7risha_checkin.js.md</code>）</td>
</tr>
<tr>
<td nowrap>华润通999答题</td>
<td><code>scripts/999.py</code></td>
<td><code>python3 scripts/999.py</code></td>
<td><code>49 1 1 1 1</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/999.py.md">999.py.md</a>（<code>docs/scripts/999.py.md</code>）</td>
</tr>
<tr>
<td nowrap>爱上ASMR每日签到</td>
<td><code>scripts/a3asmr.js</code></td>
<td><code>node scripts/a3asmr.js</code></td>
<td><code>15 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/a3asmr.js.md">a3asmr.js.md</a>（<code>docs/scripts/a3asmr.js.md</code>）</td>
</tr>
<tr>
<td nowrap>微博黄婷婷超话每日任务</td>
<td><code>scripts/account2_daily.py</code></td>
<td><code>python3 scripts/account2_daily.py</code></td>
<td><code>28 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/account2_daily.py.md">account2_daily.py.md</a>（<code>docs/scripts/account2_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>AcFun每日任务</td>
<td><code>scripts/acfun.py</code></td>
<td><code>python3 scripts/acfun.py</code></td>
<td><code>9 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/acfun.py.md">acfun.py.md</a>（<code>docs/scripts/acfun.py.md</code>）</td>
</tr>
<tr>
<td nowrap>CordCloud 每日签到</td>
<td><code>scripts/action.py</code></td>
<td><code>python3 scripts/action.py</code></td>
<td><code>38 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/action.py.md">action.py.md</a>（<code>docs/scripts/action.py.md</code>）</td>
</tr>
<tr>
<td nowrap>NewAPI 活动中心签到</td>
<td><code>scripts/activity_checkin.py</code></td>
<td><code>python3 scripts/activity_checkin.py</code></td>
<td><code>22 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/activity_checkin.py.md">activity_checkin.py.md</a>（<code>docs/scripts/activity_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>AgentRouter签到</td>
<td><code>scripts/agentrouter.py</code></td>
<td><code>python3 scripts/agentrouter.py</code></td>
<td><code>17 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/agentrouter.py.md">agentrouter.py.md</a>（<code>docs/scripts/agentrouter.py.md</code>）</td>
</tr>
<tr>
<td nowrap>安徽工业大学晚寝签到</td>
<td><code>scripts/ahut.py</code></td>
<td><code>python3 scripts/ahut.py</code></td>
<td><code>20 21 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ahut.py.md">ahut.py.md</a>（<code>docs/scripts/ahut.py.md</code>）</td>
</tr>
<tr>
<td nowrap>AiCheckin 每日签到</td>
<td><code>scripts/ai.py</code></td>
<td><code>python3 scripts/ai.py</code></td>
<td><code>54 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ai.py.md">ai.py.md</a>（<code>docs/scripts/ai.py.md</code>）</td>
</tr>
<tr>
<td nowrap>AI IDE 每日签到</td>
<td><code>scripts/ai_ide.py</code></td>
<td><code>python3 scripts/ai_ide.py</code></td>
<td><code>0 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ai_ide.py.md">ai_ide.py.md</a>（<code>docs/scripts/ai_ide.py.md</code>）</td>
</tr>
<tr>
<td nowrap>机场签到（速鹰666）</td>
<td><code>scripts/airport.py</code></td>
<td><code>python3 scripts/airport.py</code></td>
<td><code>27 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/airport.py.md">airport.py.md</a>（<code>docs/scripts/airport.py.md</code>）</td>
</tr>
<tr>
<td nowrap>机场签到（HTM面板）</td>
<td><code>scripts/airport_8a735e8a8b20.py</code></td>
<td><code>python3 scripts/airport_8a735e8a8b20.py</code></td>
<td><code>22 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/airport_8a735e8a8b20.py.md">airport_8a735e8a8b20.py.md</a>（<code>docs/scripts/airport_8a735e8a8b20.py.md</code>）</td>
</tr>
<tr>
<td nowrap>机场自动登录签到</td>
<td><code>scripts/aitport.js</code></td>
<td><code>node scripts/aitport.js</code></td>
<td><code>1 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/aitport.js.md">aitport.js.md</a>（<code>docs/scripts/aitport.js.md</code>）</td>
</tr>
<tr>
<td nowrap>AkileCloud 签到与保活</td>
<td><code>scripts/akile_checkin.py</code></td>
<td><code>python3 scripts/akile_checkin.py</code></td>
<td><code>44 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/akile_checkin.py.md">akile_checkin.py.md</a>（<code>docs/scripts/akile_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>阿里云社区</td>
<td><code>scripts/aliyun_web.js</code></td>
<td><code>node scripts/aliyun_web.js</code></td>
<td><code>36 7,13 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/aliyun_web.js.md">aliyun_web.js.md</a>（<code>docs/scripts/aliyun_web.js.md</code>）</td>
</tr>
<tr>
<td nowrap>阿里云盘签到</td>
<td><code>scripts/aliyunpan_checkin.py</code></td>
<td><code>python3 scripts/aliyunpan_checkin.py</code></td>
<td><code>47 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/aliyunpan_checkin.py.md">aliyunpan_checkin.py.md</a>（<code>docs/scripts/aliyunpan_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>AnyRouter 每日签到</td>
<td><code>scripts/anyrouter_signin.py</code></td>
<td><code>python3 scripts/anyrouter_signin.py</code></td>
<td><code>6 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/anyrouter_signin.py.md">anyrouter_signin.py.md</a>（<code>docs/scripts/anyrouter_signin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>奥拉星每日任务与积分</td>
<td><code>scripts/aolaxing.py</code></td>
<td><code>python3 scripts/aolaxing.py</code></td>
<td><code>38 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/aolaxing.py.md">aolaxing.py.md</a>（<code>docs/scripts/aolaxing.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Hax 与 Woiden 可开通区域监控</td>
<td><code>scripts/api_hax.py</code></td>
<td><code>python3 scripts/api_hax.py</code></td>
<td><code>44 */6 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/api_hax.py.md">api_hax.py.md</a>（<code>docs/scripts/api_hax.py.md</code>）</td>
</tr>
<tr>
<td nowrap>APICloud每日签到</td>
<td><code>scripts/apicloud.js</code></td>
<td><code>node scripts/apicloud.js</code></td>
<td><code>12 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/apicloud.js.md">apicloud.js.md</a>（<code>docs/scripts/apicloud.js.md</code>）</td>
</tr>
<tr>
<td nowrap>apk.tw每日签到</td>
<td><code>scripts/apktw.py</code></td>
<td><code>python3 scripts/apktw.py</code></td>
<td><code>19 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/apktw.py.md">apktw.py.md</a>（<code>docs/scripts/apktw.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Arctime每日签到</td>
<td><code>scripts/arctime_auto_sign.py</code></td>
<td><code>python3 scripts/arctime_auto_sign.py</code></td>
<td><code>56 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/arctime_auto_sign.py.md">arctime_auto_sign.py.md</a>（<code>docs/scripts/arctime_auto_sign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>ArityFlow 独立子站签到</td>
<td><code>scripts/arityflow_checkin.py</code></td>
<td><code>python3 scripts/arityflow_checkin.py</code></td>
<td><code>9 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/arityflow_checkin.py.md">arityflow_checkin.py.md</a>（<code>docs/scripts/arityflow_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>明日方舟寻访公告</td>
<td><code>scripts/arknightsbanner.py</code></td>
<td><code>python3 scripts/arknightsbanner.py</code></td>
<td><code>29 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/arknightsbanner.py.md">arknightsbanner.py.md</a>（<code>docs/scripts/arknightsbanner.py.md</code>）</td>
</tr>
<tr>
<td nowrap>库街区每日签到</td>
<td><code>scripts/astrbot_plugin_kuro.py</code></td>
<td><code>python3 scripts/astrbot_plugin_kuro.py</code></td>
<td><code>31 7 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/astrbot_plugin_kuro.py.md">astrbot_plugin_kuro.py.md</a>（<code>docs/scripts/astrbot_plugin_kuro.py.md</code>）</td>
</tr>
<tr>
<td nowrap>魔搭社区每日签到</td>
<td><code>scripts/astrbot_plugin_modelscope.py</code></td>
<td><code>python3 scripts/astrbot_plugin_modelscope.py</code></td>
<td><code>0 6 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/astrbot_plugin_modelscope.py.md">astrbot_plugin_modelscope.py.md</a>（<code>docs/scripts/astrbot_plugin_modelscope.py.md</code>）</td>
</tr>
<tr>
<td nowrap>中转站每日签到</td>
<td><code>scripts/astrbot_plugin_relay.py</code></td>
<td><code>python3 scripts/astrbot_plugin_relay.py</code></td>
<td><code>39 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/astrbot_plugin_relay.py.md">astrbot_plugin_relay.py.md</a>（<code>docs/scripts/astrbot_plugin_relay.py.md</code>）</td>
</tr>
<tr>
<td nowrap>AStudio 每日登录积分观测</td>
<td><code>scripts/astudio_daily.py</code></td>
<td><code>python3 scripts/astudio_daily.py</code></td>
<td><code>17 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/astudio_daily.py.md">astudio_daily.py.md</a>（<code>docs/scripts/astudio_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>微助教课堂签到</td>
<td><code>scripts/asynccheckin.py</code></td>
<td><code>python3 scripts/asynccheckin.py</code></td>
<td><code>*/3 7-22 * * 1-5</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/asynccheckin.py.md">asynccheckin.py.md</a>（<code>docs/scripts/asynccheckin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>AtomCode 免费套餐领取</td>
<td><code>scripts/atomcode_daily.py</code></td>
<td><code>python3 scripts/atomcode_daily.py</code></td>
<td><code>3 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/atomcode_daily.py.md">atomcode_daily.py.md</a>（<code>docs/scripts/atomcode_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>hadirIn 群考勤提醒</td>
<td><code>scripts/attendance_bot.py</code></td>
<td><code>python3 scripts/attendance_bot.py</code></td>
<td><code>0,30 * * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/attendance_bot.py.md">attendance_bot.py.md</a>（<code>docs/scripts/attendance_bot.py.md</code>）</td>
</tr>
<tr>
<td nowrap>艾特校园圈</td>
<td><code>scripts/atxyq.py</code></td>
<td><code>python3 scripts/atxyq.py</code></td>
<td><code>21 10,23 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/atxyq.py.md">atxyq.py.md</a>（<code>docs/scripts/atxyq.py.md</code>）</td>
</tr>
<tr>
<td nowrap>上海杨浦商城定时抢购</td>
<td><code>scripts/auto_buy.py</code></td>
<td><code>python3 scripts/auto_buy.py</code></td>
<td><code>0 0 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/auto_buy.py.md">auto_buy.py.md</a>（<code>docs/scripts/auto_buy.py.md</code>）</td>
</tr>
<tr>
<td nowrap>厦门大学畅课自动签到</td>
<td><code>scripts/auto_checkin.py</code></td>
<td><code>python3 scripts/auto_checkin.py</code></td>
<td><code>*/2 8-18 * * 1-5</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/auto_checkin.py.md">auto_checkin.py.md</a>（<code>docs/scripts/auto_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>掘金每日签到</td>
<td><code>scripts/auto_juejin.js</code></td>
<td><code>node scripts/auto_juejin.js</code></td>
<td><code>36 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/auto_juejin.js.md">auto_juejin.js.md</a>（<code>docs/scripts/auto_juejin.js.md</code>）</td>
</tr>
<tr>
<td nowrap>天使动漫签到打工</td>
<td><code>scripts/auto_sign.py</code></td>
<td><code>python3 scripts/auto_sign.py</code></td>
<td><code>31 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/auto_sign.py.md">auto_sign.py.md</a>（<code>docs/scripts/auto_sign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>SakuraFRP每日签到</td>
<td><code>scripts/auto_signin_http.py</code></td>
<td><code>python3 scripts/auto_signin_http.py</code></td>
<td><code>7 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/auto_signin_http.py.md">auto_signin_http.py.md</a>（<code>docs/scripts/auto_signin_http.py.md</code>）</td>
</tr>
<tr>
<td nowrap>旧版面板每日签到</td>
<td><code>scripts/autock3.py</code></td>
<td><code>python3 scripts/autock3.py</code></td>
<td><code>50 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/autock3.py.md">autock3.py.md</a>（<code>docs/scripts/autock3.py.md</code>）</td>
</tr>
<tr>
<td nowrap>AutoClaw 国内版每日签到</td>
<td><code>scripts/autoclaw_cn_daily.py</code></td>
<td><code>python3 scripts/autoclaw_cn_daily.py</code></td>
<td><code>15 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/autoclaw_cn_daily.py.md">autoclaw_cn_daily.py.md</a>（<code>docs/scripts/autoclaw_cn_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>E-Hentai 自动签到</td>
<td><code>scripts/autosignin.py</code></td>
<td><code>python3 scripts/autosignin.py</code></td>
<td><code>18 */6 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/autosignin.py.md">autosignin.py.md</a>（<code>docs/scripts/autosignin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>广州信息技术职校微信签到</td>
<td><code>scripts/autosignin_base.py</code></td>
<td><code>python3 scripts/autosignin_base.py</code></td>
<td><code>30 7 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/autosignin_base.py.md">autosignin_base.py.md</a>（<code>docs/scripts/autosignin_base.py.md</code>）</td>
</tr>
<tr>
<td nowrap>薄荷公益站每日签到</td>
<td><code>scripts/background.js</code></td>
<td><code>node scripts/background.js</code></td>
<td><code>4 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/background.js.md">background.js.md</a>（<code>docs/scripts/background.js.md</code>）</td>
</tr>
<tr>
<td nowrap>巴哈姆特每日签到</td>
<td><code>scripts/bahamutdailybonus.js</code></td>
<td><code>node scripts/bahamutdailybonus.js</code></td>
<td><code>15 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/bahamutdailybonus.js.md">bahamutdailybonus.js.md</a>（<code>docs/scripts/bahamutdailybonus.js.md</code>）</td>
</tr>
<tr>
<td nowrap>百度站点提交</td>
<td><code>scripts/baidu.py</code></td>
<td><code>python3 scripts/baidu.py</code></td>
<td><code>36 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/baidu.py.md">baidu.py.md</a>（<code>docs/scripts/baidu.py.md</code>）</td>
</tr>
<tr>
<td nowrap>百度网盘签到</td>
<td><code>scripts/baiduwangpan_checkin.py</code></td>
<td><code>python3 scripts/baiduwangpan_checkin.py</code></td>
<td><code>27 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/baiduwangpan_checkin.py.md">baiduwangpan_checkin.py.md</a>（<code>docs/scripts/baiduwangpan_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Bailanjo 自动签到</td>
<td><code>scripts/bailanjo_checkin.py</code></td>
<td><code>python3 scripts/bailanjo_checkin.py</code></td>
<td><code>31 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/bailanjo_checkin.py.md">bailanjo_checkin.py.md</a>（<code>docs/scripts/bailanjo_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Baipiao 每日签到</td>
<td><code>scripts/baipiao_daily.py</code></td>
<td><code>python3 scripts/baipiao_daily.py</code></td>
<td><code>11 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/baipiao_daily.py.md">baipiao_daily.py.md</a>（<code>docs/scripts/baipiao_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>BreezeBlue 每日积分签到</td>
<td><code>scripts/bb_checkin.py</code></td>
<td><code>python3 scripts/bb_checkin.py</code></td>
<td><code>2 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/bb_checkin.py.md">bb_checkin.py.md</a>（<code>docs/scripts/bb_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>AcFun Cookie每日任务</td>
<td><code>scripts/beacherz_dailycheckin_plus_acfun.py</code></td>
<td><code>python3 scripts/beacherz_dailycheckin_plus_acfun.py</code></td>
<td><code>21 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/beacherz_dailycheckin_plus_acfun.py.md">beacherz_dailycheckin_plus_acfun.py.md</a>（<code>docs/scripts/beacherz_dailycheckin_plus_acfun.py.md</code>）</td>
</tr>
<tr>
<td nowrap>B站每日任务</td>
<td><code>scripts/bilibili.py</code></td>
<td><code>python3 scripts/bilibili.py</code></td>
<td><code>6 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/bilibili.py.md">bilibili.py.md</a>（<code>docs/scripts/bilibili.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Holmes AI 每日签到</td>
<td><code>scripts/bot.py</code></td>
<td><code>python3 scripts/bot.py</code></td>
<td><code>14 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/bot.py.md">bot.py.md</a>（<code>docs/scripts/bot.py.md</code>）</td>
</tr>
<tr>
<td nowrap>百事乐元抽奖</td>
<td><code>scripts/bsly_draw.py</code></td>
<td><code>python3 scripts/bsly_draw.py</code></td>
<td><code>23 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/bsly_draw.py.md">bsly_draw.py.md</a>（<code>docs/scripts/bsly_draw.py.md</code>）</td>
</tr>
<tr>
<td nowrap>BT吧签到</td>
<td><code>scripts/btbar.py</code></td>
<td><code>python3 scripts/btbar.py</code></td>
<td><code>46 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/btbar.py.md">btbar.py.md</a>（<code>docs/scripts/btbar.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Buddy 加油站积分助手</td>
<td><code>scripts/buddy_credits.py</code></td>
<td><code>python3 scripts/buddy_credits.py</code></td>
<td><code>21 8,12,16,20 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/buddy_credits.py.md">buddy_credits.py.md</a>（<code>docs/scripts/buddy_credits.py.md</code>）</td>
</tr>
<tr>
<td nowrap>布谷TV每日签到</td>
<td><code>scripts/bugutv.py</code></td>
<td><code>python3 scripts/bugutv.py</code></td>
<td><code>12 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/bugutv.py.md">bugutv.py.md</a>（<code>docs/scripts/bugutv.py.md</code>）</td>
</tr>
<tr>
<td nowrap>霸王茶姬签到</td>
<td><code>scripts/bwcj.py</code></td>
<td><code>python3 scripts/bwcj.py</code></td>
<td><code>31 9,18 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/bwcj.py.md">bwcj.py.md</a>（<code>docs/scripts/bwcj.py.md</code>）</td>
</tr>
<tr>
<td nowrap>菜玩社区每日签到</td>
<td><code>scripts/caigamer.js</code></td>
<td><code>node scripts/caigamer.js</code></td>
<td><code>0 20 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/caigamer.js.md">caigamer.js.md</a>（<code>docs/scripts/caigamer.js.md</code>）</td>
</tr>
<tr>
<td nowrap>菜鸟图库图币签到</td>
<td><code>scripts/cainiao.py</code></td>
<td><code>python3 scripts/cainiao.py</code></td>
<td><code>27 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/cainiao.py.md">cainiao.py.md</a>（<code>docs/scripts/cainiao.py.md</code>）</td>
</tr>
<tr>
<td nowrap>成都地铁签到</td>
<td><code>scripts/cdrail.py</code></td>
<td><code>python3 scripts/cdrail.py</code></td>
<td><code>3 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/cdrail.py.md">cdrail.py.md</a>（<code>docs/scripts/cdrail.py.md</code>）</td>
</tr>
<tr>
<td nowrap>机场账号每日签到</td>
<td><code>scripts/cf_workers.js</code></td>
<td><code>node scripts/cf_workers.js</code></td>
<td><code>42 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/cf_workers.js.md">cf_workers.js.md</a>（<code>docs/scripts/cf_workers.js.md</code>）</td>
</tr>
<tr>
<td nowrap>超星学习通巡课签到</td>
<td><code>scripts/chaoxing_assistant.js</code></td>
<td><code>node scripts/chaoxing_assistant.js</code></td>
<td><code>*/10 7-22 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/chaoxing_assistant.js.md">chaoxing_assistant.js.md</a>（<code>docs/scripts/chaoxing_assistant.js.md</code>）</td>
</tr>
<tr>
<td nowrap>智谱清言每日签到</td>
<td><code>scripts/chatglm_daily.py</code></td>
<td><code>python3 scripts/chatglm_daily.py</code></td>
<td><code>23 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/chatglm_daily.py.md">chatglm_daily.py.md</a>（<code>docs/scripts/chatglm_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>VManAPI 每日签到</td>
<td><code>scripts/check_in.py</code></td>
<td><code>python3 scripts/check_in.py</code></td>
<td><code>23 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/check_in.py.md">check_in.py.md</a>（<code>docs/scripts/check_in.py.md</code>）</td>
</tr>
<tr>
<td nowrap>百度网盘签到</td>
<td><code>scripts/checkin_baiduwp.py</code></td>
<td><code>python3 scripts/checkin_baiduwp.py</code></td>
<td><code>1 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/checkin_baiduwp.py.md">checkin_baiduwp.py.md</a>（<code>docs/scripts/checkin_baiduwp.py.md</code>）</td>
</tr>
<tr>
<td nowrap>LaTeX工作室签到</td>
<td><code>scripts/checkin_latex.py</code></td>
<td><code>python3 scripts/checkin_latex.py</code></td>
<td><code>10 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/checkin_latex.py.md">checkin_latex.py.md</a>（<code>docs/scripts/checkin_latex.py.md</code>）</td>
</tr>
<tr>
<td nowrap>人人视频日常</td>
<td><code>scripts/checkin_rrshipin.py</code></td>
<td><code>python3 scripts/checkin_rrshipin.py</code></td>
<td><code>14 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/checkin_rrshipin.py.md">checkin_rrshipin.py.md</a>（<code>docs/scripts/checkin_rrshipin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>西电晨午晚检</td>
<td><code>scripts/chenwujian_every_day.py</code></td>
<td><code>python3 scripts/chenwujian_every_day.py</code></td>
<td><code>1,11,41 6,12,18 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/chenwujian_every_day.py.md">chenwujian_every_day.py.md</a>（<code>docs/scripts/chenwujian_every_day.py.md</code>）</td>
</tr>
<tr>
<td nowrap>雪佛兰APP签到</td>
<td><code>scripts/chevrolet.js</code></td>
<td><code>node scripts/chevrolet.js</code></td>
<td><code>55 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/chevrolet.js.md">chevrolet.js.md</a>（<code>docs/scripts/chevrolet.js.md</code>）</td>
</tr>
<tr>
<td nowrap>词霸每日一句</td>
<td><code>scripts/ciba.js</code></td>
<td><code>node scripts/ciba.js</code></td>
<td><code>0 25 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ciba.js.md">ciba.js.md</a>（<code>docs/scripts/ciba.js.md</code>）</td>
</tr>
<tr>
<td nowrap>魔盒 CityBox 签到</td>
<td><code>scripts/citybox.js</code></td>
<td><code>node scripts/citybox.js</code></td>
<td><code>15 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/citybox.js.md">citybox.js.md</a>（<code>docs/scripts/citybox.js.md</code>）</td>
</tr>
<tr>
<td nowrap>机场签到</td>
<td><code>scripts/ck_airport.py</code></td>
<td><code>python3 scripts/ck_airport.py</code></td>
<td><code>16 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_airport.py.md">ck_airport.py.md</a>（<code>docs/scripts/ck_airport.py.md</code>）</td>
</tr>
<tr>
<td nowrap>爱企查每日任务</td>
<td><code>scripts/ck_aqc.js</code></td>
<td><code>node scripts/ck_aqc.js</code></td>
<td><code>9 0-23/8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_aqc.js.md">ck_aqc.js.md</a>（<code>docs/scripts/ck_aqc.js.md</code>）</td>
</tr>
<tr>
<td nowrap>百度站点提交</td>
<td><code>scripts/ck_baidu.py</code></td>
<td><code>python3 scripts/ck_baidu.py</code></td>
<td><code>6 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_baidu.py.md">ck_baidu.py.md</a>（<code>docs/scripts/ck_baidu.py.md</code>）</td>
</tr>
<tr>
<td nowrap>百度搜索资源平台</td>
<td><code>scripts/ck_baidu_url_submit.py</code></td>
<td><code>python3 scripts/ck_baidu_url_submit.py</code></td>
<td><code>8 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_baidu_url_submit.py.md">ck_baidu_url_submit.py.md</a>（<code>docs/scripts/ck_baidu_url_submit.py.md</code>）</td>
</tr>
<tr>
<td nowrap>CCAVA每日签到</td>
<td><code>scripts/ck_ccava.py</code></td>
<td><code>python3 scripts/ck_ccava.py</code></td>
<td><code>31 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_ccava.py.md">ck_ccava.py.md</a>（<code>docs/scripts/ck_ccava.py.md</code>）</td>
</tr>
<tr>
<td nowrap>CSDN签到与可选抽奖</td>
<td><code>scripts/ck_csdn.py</code></td>
<td><code>python3 scripts/ck_csdn.py</code></td>
<td><code>38 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_csdn.py.md">ck_csdn.py.md</a>（<code>docs/scripts/ck_csdn.py.md</code>）</td>
</tr>
<tr>
<td nowrap>网易蜗牛读书</td>
<td><code>scripts/ck_du163.js</code></td>
<td><code>node scripts/ck_du163.js</code></td>
<td><code>42 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_du163.js.md">ck_du163.js.md</a>（<code>docs/scripts/ck_du163.js.md</code>）</td>
</tr>
<tr>
<td nowrap>EUserv 自动续期</td>
<td><code>scripts/ck_euserv.py</code></td>
<td><code>python3 scripts/ck_euserv.py</code></td>
<td><code>56 10 */7 * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_euserv.py.md">ck_euserv.py.md</a>（<code>docs/scripts/ck_euserv.py.md</code>）</td>
</tr>
<tr>
<td nowrap>时光相册每日签到</td>
<td><code>scripts/ck_everphoto.py</code></td>
<td><code>python3 scripts/ck_everphoto.py</code></td>
<td><code>3 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_everphoto.py.md">ck_everphoto.py.md</a>（<code>docs/scripts/ck_everphoto.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Fa米家每日签到与发米粒查询</td>
<td><code>scripts/ck_fmapp.py</code></td>
<td><code>python3 scripts/ck_fmapp.py</code></td>
<td><code>57 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_fmapp.py.md">ck_fmapp.py.md</a>（<code>docs/scripts/ck_fmapp.py.md</code>）</td>
</tr>
<tr>
<td nowrap>FreeNom 域名续期维护</td>
<td><code>scripts/ck_freenom.py</code></td>
<td><code>python3 scripts/ck_freenom.py</code></td>
<td><code>30 7 */10 * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_freenom.py.md">ck_freenom.py.md</a>（<code>docs/scripts/ck_freenom.py.md</code>）</td>
</tr>
<tr>
<td nowrap>全民K歌每日任务</td>
<td><code>scripts/ck_kgqq.py</code></td>
<td><code>python3 scripts/ck_kgqq.py</code></td>
<td><code>35 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_kgqq.py.md">ck_kgqq.py.md</a>（<code>docs/scripts/ck_kgqq.py.md</code>）</td>
</tr>
<tr>
<td nowrap>魅族社区签到</td>
<td><code>scripts/ck_meizu.py</code></td>
<td><code>python3 scripts/ck_meizu.py</code></td>
<td><code>30 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_meizu.py.md">ck_meizu.py.md</a>（<code>docs/scripts/ck_meizu.py.md</code>）</td>
</tr>
<tr>
<td nowrap>芒果TV每日签到</td>
<td><code>scripts/ck_mgtv.py</code></td>
<td><code>python3 scripts/ck_mgtv.py</code></td>
<td><code>36 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_mgtv.py.md">ck_mgtv.py.md</a>（<code>docs/scripts/ck_mgtv.py.md</code>）</td>
</tr>
<tr>
<td nowrap>小米运动</td>
<td><code>scripts/ck_mimotion.py</code></td>
<td><code>python3 scripts/ck_mimotion.py</code></td>
<td><code>1 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_mimotion.py.md">ck_mimotion.py.md</a>（<code>docs/scripts/ck_mimotion.py.md</code>）</td>
</tr>
<tr>
<td nowrap>一加手机社区官方论坛</td>
<td><code>scripts/ck_oneplusbbs.py</code></td>
<td><code>python3 scripts/ck_oneplusbbs.py</code></td>
<td><code>40 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ck_oneplusbbs.py.md">ck_oneplusbbs.py.md</a>（<code>docs/scripts/ck_oneplusbbs.py.md</code>）</td>
</tr>
<tr>
<td nowrap>中山大学人脸签到</td>
<td><code>scripts/cli.py</code></td>
<td><code>python3 scripts/cli.py</code></td>
<td><code>*/5 7-22 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/cli.py.md">cli.py.md</a>（<code>docs/scripts/cli.py.md</code>）</td>
</tr>
<tr>
<td nowrap>云原神每日签到</td>
<td><code>scripts/cloud_genshin.py</code></td>
<td><code>python3 scripts/cloud_genshin.py</code></td>
<td><code>30 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/cloud_genshin.py.md">cloud_genshin.py.md</a>（<code>docs/scripts/cloud_genshin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>中国移动签到有礼</td>
<td><code>scripts/cmcc_auto.py</code></td>
<td><code>python3 scripts/cmcc_auto.py</code></td>
<td><code>29 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/cmcc_auto.py.md">cmcc_auto.py.md</a>（<code>docs/scripts/cmcc_auto.py.md</code>）</td>
</tr>
<tr>
<td nowrap>科搭每日签到</td>
<td><code>scripts/codar_daily.py</code></td>
<td><code>python3 scripts/codar_daily.py</code></td>
<td><code>17 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/codar_daily.py.md">codar_daily.py.md</a>（<code>docs/scripts/codar_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>CodeArts 每日福利领取</td>
<td><code>scripts/codearts_daily.py</code></td>
<td><code>python3 scripts/codearts_daily.py</code></td>
<td><code>16 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/codearts_daily.py.md">codearts_daily.py.md</a>（<code>docs/scripts/codearts_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>鸿星尔克签到与积分查询</td>
<td><code>scripts/comeonbabyy1_qiandao_jiaob_erke.py</code></td>
<td><code>python3 scripts/comeonbabyy1_qiandao_jiaob_erke.py</code></td>
<td><code>48 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/comeonbabyy1_qiandao_jiaob_erke.py.md">comeonbabyy1_qiandao_jiaob_erke.py.md</a>（<code>docs/scripts/comeonbabyy1_qiandao_jiaob_erke.py.md</code>）</td>
</tr>
<tr>
<td nowrap>华润通微信签到</td>
<td><code>scripts/comeonbabyy1_qiandao_jiaob_huaruntong_wx.py</code></td>
<td><code>python3 scripts/comeonbabyy1_qiandao_jiaob_huaruntong_wx.py</code></td>
<td><code>54 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/comeonbabyy1_qiandao_jiaob_huaruntong_wx.py.md">comeonbabyy1_qiandao_jiaob_huaruntong_wx.py.md</a>（<code>docs/scripts/comeonbabyy1_qiandao_jiaob_huaruntong_wx.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Ole精品超市签到</td>
<td><code>scripts/comeonbabyy1_qiandao_jiaob_ole.py</code></td>
<td><code>python3 scripts/comeonbabyy1_qiandao_jiaob_ole.py</code></td>
<td><code>53 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/comeonbabyy1_qiandao_jiaob_ole.py.md">comeonbabyy1_qiandao_jiaob_ole.py.md</a>（<code>docs/scripts/comeonbabyy1_qiandao_jiaob_ole.py.md</code>）</td>
</tr>
<tr>
<td nowrap>顺丰快递积分任务</td>
<td><code>scripts/comeonbabyy1_qiandao_jiaob_sf.py</code></td>
<td><code>python3 scripts/comeonbabyy1_qiandao_jiaob_sf.py</code></td>
<td><code>56 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/comeonbabyy1_qiandao_jiaob_sf.py.md">comeonbabyy1_qiandao_jiaob_sf.py.md</a>（<code>docs/scripts/comeonbabyy1_qiandao_jiaob_sf.py.md</code>）</td>
</tr>
<tr>
<td nowrap>文体未来荟签到与积分查询</td>
<td><code>scripts/comeonbabyy1_qiandao_jiaob_wentiweilaihui.py</code></td>
<td><code>python3 scripts/comeonbabyy1_qiandao_jiaob_wentiweilaihui.py</code></td>
<td><code>47 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/comeonbabyy1_qiandao_jiaob_wentiweilaihui.py.md">comeonbabyy1_qiandao_jiaob_wentiweilaihui.py.md</a>（<code>docs/scripts/comeonbabyy1_qiandao_jiaob_wentiweilaihui.py.md</code>）</td>
</tr>
<tr>
<td nowrap>ComicAI 每日签到</td>
<td><code>scripts/comicai_ai_cookie.py</code></td>
<td><code>python3 scripts/comicai_ai_cookie.py</code></td>
<td><code>46 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/comicai_ai_cookie.py.md">comicai_ai_cookie.py.md</a>（<code>docs/scripts/comicai_ai_cookie.py.md</code>）</td>
</tr>
<tr>
<td nowrap>魅魔AI每日签到</td>
<td><code>scripts/config.py</code></td>
<td><code>python3 scripts/config.py</code></td>
<td><code>26 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/config.py.md">config.py.md</a>（<code>docs/scripts/config.py.md</code>）</td>
</tr>
<tr>
<td nowrap>智谱清言每日领分与余额</td>
<td><code>scripts/content.js</code></td>
<td><code>node scripts/content.js</code></td>
<td><code>37 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/content.js.md">content.js.md</a>（<code>docs/scripts/content.js.md</code>）</td>
</tr>
<tr>
<td nowrap>创想云签到</td>
<td><code>scripts/creality_checkin.py</code></td>
<td><code>python3 scripts/creality_checkin.py</code></td>
<td><code>33 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/creality_checkin.py.md">creality_checkin.py.md</a>（<code>docs/scripts/creality_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>创想云国内站签到</td>
<td><code>scripts/crealitycloud_checkin.py</code></td>
<td><code>python3 scripts/crealitycloud_checkin.py</code></td>
<td><code>44 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/crealitycloud_checkin.py.md">crealitycloud_checkin.py.md</a>（<code>docs/scripts/crealitycloud_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Croli 每日签到</td>
<td><code>scripts/croli_daily.py</code></td>
<td><code>python3 scripts/croli_daily.py</code></td>
<td><code>15 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/croli_daily.py.md">croli_daily.py.md</a>（<code>docs/scripts/croli_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>加密货币 INR 报价监控</td>
<td><code>scripts/cryptocurrency.py</code></td>
<td><code>python3 scripts/cryptocurrency.py</code></td>
<td><code>*/5 * * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/cryptocurrency.py.md">cryptocurrency.py.md</a>（<code>docs/scripts/cryptocurrency.py.md</code>）</td>
</tr>
<tr>
<td nowrap>携程旅行签到</td>
<td><code>scripts/ctrip.js</code></td>
<td><code>node scripts/ctrip.js</code></td>
<td><code>11 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ctrip.js.md">ctrip.js.md</a>（<code>docs/scripts/ctrip.js.md</code>）</td>
</tr>
<tr>
<td nowrap>大潮App签到阅读</td>
<td><code>scripts/dachao.py</code></td>
<td><code>python3 scripts/dachao.py</code></td>
<td><code>22 10,14,18 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/dachao.py.md">dachao.py.md</a>（<code>docs/scripts/dachao.py.md</code>）</td>
</tr>
<tr>
<td nowrap>大海资源站每日签到</td>
<td><code>scripts/dahai.js</code></td>
<td><code>node scripts/dahai.js</code></td>
<td><code>0 30 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/dahai.js.md">dahai.js.md</a>（<code>docs/scripts/dahai.js.md</code>）</td>
</tr>
<tr>
<td nowrap>WPS天天领福利（可选任务中心）</td>
<td><code>scripts/daily_benefits.py</code></td>
<td><code>python3 scripts/daily_benefits.py</code></td>
<td><code>47 1 1 1 1</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/daily_benefits.py.md">daily_benefits.py.md</a>（<code>docs/scripts/daily_benefits.py.md</code>）</td>
</tr>
<tr>
<td nowrap>每日积分签到</td>
<td><code>scripts/daily_checkin.js</code></td>
<td><code>node scripts/daily_checkin.js</code></td>
<td><code>30 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/daily_checkin.js.md">daily_checkin.js.md</a>（<code>docs/scripts/daily_checkin.js.md</code>）</td>
</tr>
<tr>
<td nowrap>PSY 每日签到</td>
<td><code>scripts/daily_checkin.py</code></td>
<td><code>python3 scripts/daily_checkin.py</code></td>
<td><code>21 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/daily_checkin.py.md">daily_checkin.py.md</a>（<code>docs/scripts/daily_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>京东每日签到领京豆</td>
<td><code>scripts/daily_sign.py</code></td>
<td><code>python3 scripts/daily_sign.py</code></td>
<td><code>40 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/daily_sign.py.md">daily_sign.py.md</a>（<code>docs/scripts/daily_sign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>二重螺旋皎皎角每日任务</td>
<td><code>scripts/daily_tasks.py</code></td>
<td><code>python3 scripts/daily_tasks.py</code></td>
<td><code>3 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/daily_tasks.py.md">daily_tasks.py.md</a>（<code>docs/scripts/daily_tasks.py.md</code>）</td>
</tr>
<tr>
<td nowrap>电子科大返校疫情健康打卡</td>
<td><code>scripts/dailycheck.py</code></td>
<td><code>python3 scripts/dailycheck.py</code></td>
<td><code>33 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/dailycheck.py.md">dailycheck.py.md</a>（<code>docs/scripts/dailycheck.py.md</code>）</td>
</tr>
<tr>
<td nowrap>今日校园信息收集</td>
<td><code>scripts/dailycp.py</code></td>
<td><code>python3 scripts/dailycp.py</code></td>
<td><code>57 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/dailycp.py.md">dailycp.py.md</a>（<code>docs/scripts/dailycp.py.md</code>）</td>
</tr>
<tr>
<td nowrap>中国日报</td>
<td><code>scripts/dailynewscn.js</code></td>
<td><code>node scripts/dailynewscn.js</code></td>
<td><code>0 15 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/dailynewscn.js.md">dailynewscn.js.md</a>（<code>docs/scripts/dailynewscn.js.md</code>）</td>
</tr>
<tr>
<td nowrap>郑州大学健康状况上报</td>
<td><code>scripts/daka.py</code></td>
<td><code>python3 scripts/daka.py</code></td>
<td><code>31 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/daka.py.md">daka.py.md</a>（<code>docs/scripts/daka.py.md</code>）</td>
</tr>
<tr>
<td nowrap>大物是也签到</td>
<td><code>scripts/dawushiye.py</code></td>
<td><code>python3 scripts/dawushiye.py</code></td>
<td><code>7 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/dawushiye.py.md">dawushiye.py.md</a>（<code>docs/scripts/dawushiye.py.md</code>）</td>
</tr>
<tr>
<td nowrap>PHPWind论坛每日任务</td>
<td><code>scripts/day.py</code></td>
<td><code>python3 scripts/day.py</code></td>
<td><code>58 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/day.py.md">day.py.md</a>（<code>docs/scripts/day.py.md</code>）</td>
</tr>
<tr>
<td nowrap>DDNSTO七天免费续费</td>
<td><code>scripts/ddnsto.py</code></td>
<td><code>python3 scripts/ddnsto.py</code></td>
<td><code>32 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ddnsto.py.md">ddnsto.py.md</a>（<code>docs/scripts/ddnsto.py.md</code>）</td>
</tr>
<tr>
<td nowrap>DeepAI Code 每日 Theos 额度</td>
<td><code>scripts/deepaicode_daily.py</code></td>
<td><code>python3 scripts/deepaicode_daily.py</code></td>
<td><code>15 13 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/deepaicode_daily.py.md">deepaicode_daily.py.md</a>（<code>docs/scripts/deepaicode_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>DeepFlood 签到</td>
<td><code>scripts/deepflood_checkin.py</code></td>
<td><code>python3 scripts/deepflood_checkin.py</code></td>
<td><code>0 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/deepflood_checkin.py.md">deepflood_checkin.py.md</a>（<code>docs/scripts/deepflood_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>豆包天天领额度签到</td>
<td><code>scripts/doubao_daily.py</code></td>
<td><code>python3 scripts/doubao_daily.py</code></td>
<td><code>23 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/doubao_daily.py.md">doubao_daily.py.md</a>（<code>docs/scripts/doubao_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>豆包工作每日奖励</td>
<td><code>scripts/doubaowork_daily.py</code></td>
<td><code>python3 scripts/doubaowork_daily.py</code></td>
<td><code>7 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/doubaowork_daily.py.md">doubaowork_daily.py.md</a>（<code>docs/scripts/doubaowork_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Doyoudo每日签到发言</td>
<td><code>scripts/doyoudo_auto_sign.py</code></td>
<td><code>python3 scripts/doyoudo_auto_sign.py</code></td>
<td><code>59 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/doyoudo_auto_sign.py.md">doyoudo_auto_sign.py.md</a>（<code>docs/scripts/doyoudo_auto_sign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>百度 DuMate 每日奖励</td>
<td><code>scripts/dumate_daily.py</code></td>
<td><code>python3 scripts/dumate_daily.py</code></td>
<td><code>6 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/dumate_daily.py.md">dumate_daily.py.md</a>（<code>docs/scripts/dumate_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>百度搭子每日签到</td>
<td><code>scripts/dumate_signin.py</code></td>
<td><code>python3 scripts/dumate_signin.py</code></td>
<td><code>24 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/dumate_signin.py.md">dumate_signin.py.md</a>（<code>docs/scripts/dumate_signin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>杜蕾斯会员中心</td>
<td><code>scripts/durex.py</code></td>
<td><code>python3 scripts/durex.py</code></td>
<td><code>52 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/durex.py.md">durex.py.md</a>（<code>docs/scripts/durex.py.md</code>）</td>
</tr>
<tr>
<td nowrap>神经研究所每日任务</td>
<td><code>scripts/easonfans_daily.py</code></td>
<td><code>python3 scripts/easonfans_daily.py</code></td>
<td><code>0 20 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/easonfans_daily.py.md">easonfans_daily.py.md</a>（<code>docs/scripts/easonfans_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>头歌平台课堂签到</td>
<td><code>scripts/educoder.py</code></td>
<td><code>python3 scripts/educoder.py</code></td>
<td><code>54 8,10,14,16 * * 1-5</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/educoder.py.md">educoder.py.md</a>（<code>docs/scripts/educoder.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Elantran社区签到</td>
<td><code>scripts/elantran_checkin.py</code></td>
<td><code>python3 scripts/elantran_checkin.py</code></td>
<td><code>28 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/elantran_checkin.py.md">elantran_checkin.py.md</a>（<code>docs/scripts/elantran_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>EMOS 每日签到</td>
<td><code>scripts/emos_sign.py</code></td>
<td><code>python3 scripts/emos_sign.py</code></td>
<td><code>30 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/emos_sign.py.md">emos_sign.py.md</a>（<code>docs/scripts/emos_sign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>终末地签到</td>
<td><code>scripts/endfield_auto_signin.py</code></td>
<td><code>python3 scripts/endfield_auto_signin.py</code></td>
<td><code>35 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/endfield_auto_signin.py.md">endfield_auto_signin.py.md</a>（<code>docs/scripts/endfield_auto_signin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>恩山论坛签到</td>
<td><code>scripts/enshan_checkin.py</code></td>
<td><code>python3 scripts/enshan_checkin.py</code></td>
<td><code>59 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/enshan_checkin.py.md">enshan_checkin.py.md</a>（<code>docs/scripts/enshan_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>EOP官网签到</td>
<td><code>scripts/eop.py</code></td>
<td><code>python3 scripts/eop.py</code></td>
<td><code>11 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/eop.py.md">eop.py.md</a>（<code>docs/scripts/eop.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Epic免费游戏</td>
<td><code>scripts/epicfreegames.py</code></td>
<td><code>python3 scripts/epicfreegames.py</code></td>
<td><code>11 8 * * 6</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/epicfreegames.py.md">epicfreegames.py.md</a>（<code>docs/scripts/epicfreegames.py.md</code>）</td>
</tr>
<tr>
<td nowrap>鸿星尔克签到</td>
<td><code>scripts/erke.py</code></td>
<td><code>python3 scripts/erke.py</code></td>
<td><code>12 1 1 1 1</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/erke.py.md">erke.py.md</a>（<code>docs/scripts/erke.py.md</code>）</td>
</tr>
<tr>
<td nowrap>M-SEC 每日签到与积分查询</td>
<td><code>scripts/ez.py</code></td>
<td><code>python3 scripts/ez.py</code></td>
<td><code>44 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ez.py.md">ez.py.md</a>（<code>docs/scripts/ez.py.md</code>）</td>
</tr>
<tr>
<td nowrap>电子科大晚安成电打卡</td>
<td><code>scripts/faq_daily_checkin.py</code></td>
<td><code>python3 scripts/faq_daily_checkin.py</code></td>
<td><code>25 21 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/faq_daily_checkin.py.md">faq_daily_checkin.py.md</a>（<code>docs/scripts/faq_daily_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>今日校园广东海洋大学签到</td>
<td><code>scripts/fcpdaily_2_0.py</code></td>
<td><code>python3 scripts/fcpdaily_2_0.py</code></td>
<td><code>58 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/fcpdaily_2_0.py.md">fcpdaily_2_0.py.md</a>（<code>docs/scripts/fcpdaily_2_0.py.md</code>）</td>
</tr>
<tr>
<td nowrap>威锋网签到</td>
<td><code>scripts/feng.js</code></td>
<td><code>node scripts/feng.js</code></td>
<td><code>16 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/feng.js.md">feng.js.md</a>（<code>docs/scripts/feng.js.md</code>）</td>
</tr>
<tr>
<td nowrap>今日校园同学列表</td>
<td><code>scripts/find_student.py</code></td>
<td><code>python3 scripts/find_student.py</code></td>
<td><code>59 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/find_student.py.md">find_student.py.md</a>（<code>docs/scripts/find_student.py.md</code>）</td>
</tr>
<tr>
<td nowrap>FL 自动登录签到</td>
<td><code>scripts/fl.js</code></td>
<td><code>node scripts/fl.js</code></td>
<td><code>52 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/fl.js.md">fl.js.md</a>（<code>docs/scripts/fl.js.md</code>）</td>
</tr>
<tr>
<td nowrap>飞客茶馆签到</td>
<td><code>scripts/flyertea.js</code></td>
<td><code>node scripts/flyertea.js</code></td>
<td><code>18 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/flyertea.js.md">flyertea.js.md</a>（<code>docs/scripts/flyertea.js.md</code>）</td>
</tr>
<tr>
<td nowrap>飞牛Nas论坛签到</td>
<td><code>scripts/fnnasclub.py</code></td>
<td><code>python3 scripts/fnnasclub.py</code></td>
<td><code>49 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/fnnasclub.py.md">fnnasclub.py.md</a>（<code>docs/scripts/fnnasclub.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Follow 每日签到</td>
<td><code>scripts/follow.js</code></td>
<td><code>node scripts/follow.js</code></td>
<td><code>17 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/follow.js.md">follow.js.md</a>（<code>docs/scripts/follow.js.md</code>）</td>
</tr>
<tr>
<td nowrap>Discuz 论坛日常维护</td>
<td><code>scripts/forum_download.py</code></td>
<td><code>python3 scripts/forum_download.py</code></td>
<td><code>29 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/forum_download.py.md">forum_download.py.md</a>（<code>docs/scripts/forum_download.py.md</code>）</td>
</tr>
<tr>
<td nowrap>废文网签到</td>
<td><code>scripts/fwxs_checkin.js</code></td>
<td><code>node scripts/fwxs_checkin.js</code></td>
<td><code>57 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/fwxs_checkin.js.md">fwxs_checkin.js.md</a>（<code>docs/scripts/fwxs_checkin.js.md</code>）</td>
</tr>
<tr>
<td nowrap>芬享汇每日签到</td>
<td><code>scripts/fxh.js</code></td>
<td><code>node scripts/fxh.js</code></td>
<td><code>18 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/fxh.js.md">fxh.js.md</a>（<code>docs/scripts/fxh.js.md</code>）</td>
</tr>
<tr>
<td nowrap>智汇福大晚点名签到</td>
<td><code>scripts/fzu.py</code></td>
<td><code>python3 scripts/fzu.py</code></td>
<td><code>35 21 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/fzu.py.md">fzu.py.md</a>（<code>docs/scripts/fzu.py.md</code>）</td>
</tr>
<tr>
<td nowrap>吉利汽车签到</td>
<td><code>scripts/geely.js</code></td>
<td><code>node scripts/geely.js</code></td>
<td><code>37 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/geely.js.md">geely.js.md</a>（<code>docs/scripts/geely.js.md</code>）</td>
</tr>
<tr>
<td nowrap>阴阳师官网视频与原画</td>
<td><code>scripts/get_yys_cgvideo.py</code></td>
<td><code>python3 scripts/get_yys_cgvideo.py</code></td>
<td><code>11 9 * * 0</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/get_yys_cgvideo.py.md">get_yys_cgvideo.py.md</a>（<code>docs/scripts/get_yys_cgvideo.py.md</code>）</td>
</tr>
<tr>
<td nowrap>阴阳师官网原画与CG素材</td>
<td><code>scripts/get_yys_imagelinks.py</code></td>
<td><code>python3 scripts/get_yys_imagelinks.py</code></td>
<td><code>28 9 * * 0</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/get_yys_imagelinks.py.md">get_yys_imagelinks.py.md</a>（<code>docs/scripts/get_yys_imagelinks.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Mirror O3 Pro 每日签到</td>
<td><code>scripts/github_actions_checkin.py</code></td>
<td><code>python3 scripts/github_actions_checkin.py</code></td>
<td><code>32 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/github_actions_checkin.py.md">github_actions_checkin.py.md</a>（<code>docs/scripts/github_actions_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>GLaDOS每日签到</td>
<td><code>scripts/glados.py</code></td>
<td><code>python3 scripts/glados.py</code></td>
<td><code>58 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/glados.py.md">glados.py.md</a>（<code>docs/scripts/glados.py.md</code>）</td>
</tr>
<tr>
<td nowrap>GreatSQL论坛签到</td>
<td><code>scripts/greatsql_checkin.py</code></td>
<td><code>python3 scripts/greatsql_checkin.py</code></td>
<td><code>13 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/greatsql_checkin.py.md">greatsql_checkin.py.md</a>（<code>docs/scripts/greatsql_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Discuz 每日签到</td>
<td><code>scripts/guoxpeng_daily_checkin_panel_sites.js</code></td>
<td><code>node scripts/guoxpeng_daily_checkin_panel_sites.js</code></td>
<td><code>46 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/guoxpeng_daily_checkin_panel_sites.js.md">guoxpeng_daily_checkin_panel_sites.js.md</a>（<code>docs/scripts/guoxpeng_daily_checkin_panel_sites.js.md</code>）</td>
</tr>
<tr>
<td nowrap>好豆每日签到</td>
<td><code>scripts/haodou.py</code></td>
<td><code>python3 scripts/haodou.py</code></td>
<td><code>14 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/haodou.py.md">haodou.py.md</a>（<code>docs/scripts/haodou.py.md</code>）</td>
</tr>
<tr>
<td nowrap>heapdump 每日签到</td>
<td><code>scripts/heapdump.js</code></td>
<td><code>node scripts/heapdump.js</code></td>
<td><code>23 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/heapdump.js.md">heapdump.js.md</a>（<code>docs/scripts/heapdump.js.md</code>）</td>
</tr>
<tr>
<td nowrap>HelloGitHub月刊提醒</td>
<td><code>scripts/hellogithub.py</code></td>
<td><code>python3 scripts/hellogithub.py</code></td>
<td><code>31 8 1 * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/hellogithub.py.md">hellogithub.py.md</a>（<code>docs/scripts/hellogithub.py.md</code>）</td>
</tr>
<tr>
<td nowrap>HiFiTi与HiFiHi签到</td>
<td><code>scripts/hifiti_checkin.py</code></td>
<td><code>python3 scripts/hifiti_checkin.py</code></td>
<td><code>14 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/hifiti_checkin.py.md">hifiti_checkin.py.md</a>（<code>docs/scripts/hifiti_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>活力伊利</td>
<td><code>scripts/hlyl.py</code></td>
<td><code>python3 scripts/hlyl.py</code></td>
<td><code>32 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/hlyl.py.md">hlyl.py.md</a>（<code>docs/scripts/hlyl.py.md</code>）</td>
</tr>
<tr>
<td nowrap>HoYoLAB 多游戏每日签到</td>
<td><code>scripts/hoyolab_checkin.py</code></td>
<td><code>python3 scripts/hoyolab_checkin.py</code></td>
<td><code>25 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/hoyolab_checkin.py.md">hoyolab_checkin.py.md</a>（<code>docs/scripts/hoyolab_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>沪上阿姨签到</td>
<td><code>scripts/hsay.py</code></td>
<td><code>python3 scripts/hsay.py</code></td>
<td><code>21 9,18 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/hsay.py.md">hsay.py.md</a>（<code>docs/scripts/hsay.py.md</code>）</td>
</tr>
<tr>
<td nowrap>华润通微信版签到</td>
<td><code>scripts/huaruntong_wx.py</code></td>
<td><code>python3 scripts/huaruntong_wx.py</code></td>
<td><code>18 1 1 1 1</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/huaruntong_wx.py.md">huaruntong_wx.py.md</a>（<code>docs/scripts/huaruntong_wx.py.md</code>）</td>
</tr>
<tr>
<td nowrap>华住会签到</td>
<td><code>scripts/huazhu.py</code></td>
<td><code>python3 scripts/huazhu.py</code></td>
<td><code>5 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/huazhu.py.md">huazhu.py.md</a>（<code>docs/scripts/huazhu.py.md</code>）</td>
</tr>
<tr>
<td nowrap>好游快爆游戏签到</td>
<td><code>scripts/hykb_gamesign.js</code></td>
<td><code>node scripts/hykb_gamesign.js</code></td>
<td><code>50 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/hykb_gamesign.js.md">hykb_gamesign.js.md</a>（<code>docs/scripts/hykb_gamesign.js.md</code>）</td>
</tr>
<tr>
<td nowrap>iamtxt 每日签到</td>
<td><code>scripts/iamtxtsignin.py</code></td>
<td><code>python3 scripts/iamtxtsignin.py</code></td>
<td><code>21 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/iamtxtsignin.py.md">iamtxtsignin.py.md</a>（<code>docs/scripts/iamtxtsignin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>ikuuu 签到</td>
<td><code>scripts/ikuuu_checkin.py</code></td>
<td><code>python3 scripts/ikuuu_checkin.py</code></td>
<td><code>1 21 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ikuuu_checkin.py.md">ikuuu_checkin.py.md</a>（<code>docs/scripts/ikuuu_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>SF轻小说签到</td>
<td><code>scripts/illustar0_sf_autocheckin.py</code></td>
<td><code>python3 scripts/illustar0_sf_autocheckin.py</code></td>
<td><code>16 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/illustar0_sf_autocheckin.py.md">illustar0_sf_autocheckin.py.md</a>（<code>docs/scripts/illustar0_sf_autocheckin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>i茅台申购与耐力</td>
<td><code>scripts/imaotai.py</code></td>
<td><code>python3 scripts/imaotai.py</code></td>
<td><code>38 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/imaotai.py.md">imaotai.py.md</a>（<code>docs/scripts/imaotai.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Pixiv 收藏图片下载</td>
<td><code>scripts/index.js</code></td>
<td><code>node scripts/index.js</code></td>
<td><code>48 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/index.js.md">index.js.md</a>（<code>docs/scripts/index.js.md</code>）</td>
</tr>
<tr>
<td nowrap>微博超话自动签到</td>
<td><code>scripts/index_user.js</code></td>
<td><code>node scripts/index_user.js</code></td>
<td><code>5 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/index_user.js.md">index_user.js.md</a>（<code>docs/scripts/index_user.js.md</code>）</td>
</tr>
<tr>
<td nowrap>Inkstone 每月免费墨点</td>
<td><code>scripts/inkstone_daily.py</code></td>
<td><code>python3 scripts/inkstone_daily.py</code></td>
<td><code>8 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/inkstone_daily.py.md">inkstone_daily.py.md</a>（<code>docs/scripts/inkstone_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>智慧树共享课每日习惯分</td>
<td><code>scripts/internal.py</code></td>
<td><code>python3 scripts/internal.py</code></td>
<td><code>20 7 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/internal.py.md">internal.py.md</a>（<code>docs/scripts/internal.py.md</code>）</td>
</tr>
<tr>
<td nowrap>爱奇艺签到</td>
<td><code>scripts/iqiyi_checkin.py</code></td>
<td><code>python3 scripts/iqiyi_checkin.py</code></td>
<td><code>8 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/iqiyi_checkin.py.md">iqiyi_checkin.py.md</a>（<code>docs/scripts/iqiyi_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>ISVORO 每日签到</td>
<td><code>scripts/isvoro_checkin.py</code></td>
<td><code>python3 scripts/isvoro_checkin.py</code></td>
<td><code>6 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/isvoro_checkin.py.md">isvoro_checkin.py.md</a>（<code>docs/scripts/isvoro_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>IT之家签到</td>
<td><code>scripts/ithome.js</code></td>
<td><code>node scripts/ithome.js</code></td>
<td><code>36 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ithome.js.md">ithome.js.md</a>（<code>docs/scripts/ithome.js.md</code>）</td>
</tr>
<tr>
<td nowrap>机场面板每日签到</td>
<td><code>scripts/jc_checkin.py</code></td>
<td><code>python3 scripts/jc_checkin.py</code></td>
<td><code>45 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/jc_checkin.py.md">jc_checkin.py.md</a>（<code>docs/scripts/jc_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>jcqd 多站签到</td>
<td><code>scripts/jcqd.py</code></td>
<td><code>python3 scripts/jcqd.py</code></td>
<td><code>5 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/jcqd.py.md">jcqd.py.md</a>（<code>docs/scripts/jcqd.py.md</code>）</td>
</tr>
<tr>
<td nowrap>交易猫签到</td>
<td><code>scripts/jiaoyimao.py</code></td>
<td><code>python3 scripts/jiaoyimao.py</code></td>
<td><code>35 6 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/jiaoyimao.py.md">jiaoyimao.py.md</a>（<code>docs/scripts/jiaoyimao.py.md</code>）</td>
</tr>
<tr>
<td nowrap>ikuuu 每日签到</td>
<td><code>scripts/jihcang_daily.py</code></td>
<td><code>python3 scripts/jihcang_daily.py</code></td>
<td><code>45 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/jihcang_daily.py.md">jihcang_daily.py.md</a>（<code>docs/scripts/jihcang_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>精易论坛签到</td>
<td><code>scripts/jingyiluntan_sign.py</code></td>
<td><code>python3 scripts/jingyiluntan_sign.py</code></td>
<td><code>2 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/jingyiluntan_sign.py.md">jingyiluntan_sign.py.md</a>（<code>docs/scripts/jingyiluntan_sign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>技实习自动签到</td>
<td><code>scripts/jishixi.js</code></td>
<td><code>node scripts/jishixi.js</code></td>
<td><code>42 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/jishixi.js.md">jishixi.js.md</a>（<code>docs/scripts/jishixi.js.md</code>）</td>
</tr>
<tr>
<td nowrap>杰士邦安心福利社</td>
<td><code>scripts/jissbon.py</code></td>
<td><code>python3 scripts/jissbon.py</code></td>
<td><code>21 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/jissbon.py.md">jissbon.py.md</a>（<code>docs/scripts/jissbon.py.md</code>）</td>
</tr>
<tr>
<td nowrap>劲友家日常任务</td>
<td><code>scripts/jyj.py</code></td>
<td><code>python3 scripts/jyj.py</code></td>
<td><code>12 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/jyj.py.md">jyj.py.md</a>（<code>docs/scripts/jyj.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Kakou AI 每日签到</td>
<td><code>scripts/kakou_daily.py</code></td>
<td><code>python3 scripts/kakou_daily.py</code></td>
<td><code>16 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/kakou_daily.py.md">kakou_daily.py.md</a>（<code>docs/scripts/kakou_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>看雪论坛签到</td>
<td><code>scripts/kanxue.js</code></td>
<td><code>node scripts/kanxue.js</code></td>
<td><code>0 35 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/kanxue.js.md">kanxue.js.md</a>（<code>docs/scripts/kanxue.js.md</code>）</td>
</tr>
<tr>
<td nowrap>夸父资源社签到</td>
<td><code>scripts/kfzy.js</code></td>
<td><code>node scripts/kfzy.js</code></td>
<td><code>0 40 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/kfzy.js.md">kfzy.js.md</a>（<code>docs/scripts/kfzy.js.md</code>）</td>
</tr>
<tr>
<td nowrap>酷狗概念版 VIP 签到</td>
<td><code>scripts/kgcheckin_user.js</code></td>
<td><code>node scripts/kgcheckin_user.js</code></td>
<td><code>1 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/kgcheckin_user.js.md">kgcheckin_user.js.md</a>（<code>docs/scripts/kgcheckin_user.js.md</code>）</td>
</tr>
<tr>
<td nowrap>全民K歌签到与奖励</td>
<td><code>scripts/kgqq.py</code></td>
<td><code>python3 scripts/kgqq.py</code></td>
<td><code>13 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/kgqq.py.md">kgqq.py.md</a>（<code>docs/scripts/kgqq.py.md</code>）</td>
</tr>
<tr>
<td nowrap>科技玩家签到</td>
<td><code>scripts/kjwj.py</code></td>
<td><code>python3 scripts/kjwj.py</code></td>
<td><code>41 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/kjwj.py.md">kjwj.py.md</a>（<code>docs/scripts/kjwj.py.md</code>）</td>
</tr>
<tr>
<td nowrap>快看漫画签到</td>
<td><code>scripts/kkmh.js</code></td>
<td><code>node scripts/kkmh.js</code></td>
<td><code>19 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/kkmh.js.md">kkmh.js.md</a>（<code>docs/scripts/kkmh.js.md</code>）</td>
</tr>
<tr>
<td nowrap>KukuAI 每日积分</td>
<td><code>scripts/kuku_daily.py</code></td>
<td><code>python3 scripts/kuku_daily.py</code></td>
<td><code>0 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/kuku_daily.py.md">kuku_daily.py.md</a>（<code>docs/scripts/kuku_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>库街区社区与游戏签到</td>
<td><code>scripts/kurobbs.py</code></td>
<td><code>python3 scripts/kurobbs.py</code></td>
<td><code>43 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/kurobbs.py.md">kurobbs.py.md</a>（<code>docs/scripts/kurobbs.py.md</code>）</td>
</tr>
<tr>
<td nowrap>库街区自动签到</td>
<td><code>scripts/kurobbs_c0f8e834c99a.py</code></td>
<td><code>python3 scripts/kurobbs_c0f8e834c99a.py</code></td>
<td><code>55 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/kurobbs_c0f8e834c99a.py.md">kurobbs_c0f8e834c99a.py.md</a>（<code>docs/scripts/kurobbs_c0f8e834c99a.py.md</code>）</td>
</tr>
<tr>
<td nowrap>鸣潮·库街区 每日签到</td>
<td><code>scripts/kurobbs_sign.py</code></td>
<td><code>python3 scripts/kurobbs_sign.py</code></td>
<td><code>16 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/kurobbs_sign.py.md">kurobbs_sign.py.md</a>（<code>docs/scripts/kurobbs_sign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>科学刀论坛打卡签到</td>
<td><code>scripts/kxdao.py</code></td>
<td><code>python3 scripts/kxdao.py</code></td>
<td><code>55 6 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/kxdao.py.md">kxdao.py.md</a>（<code>docs/scripts/kxdao.py.md</code>）</td>
</tr>
<tr>
<td nowrap>LINUX DO 登录与浏览统计</td>
<td><code>scripts/l.py</code></td>
<td><code>python3 scripts/l.py</code></td>
<td><code>37 */5 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/l.py.md">l.py.md</a>（<code>docs/scripts/l.py.md</code>）</td>
</tr>
<tr>
<td nowrap>老王FIP签到</td>
<td><code>scripts/laowangfip_checkin.py</code></td>
<td><code>python3 scripts/laowangfip_checkin.py</code></td>
<td><code>7 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/laowangfip_checkin.py.md">laowangfip_checkin.py.md</a>（<code>docs/scripts/laowangfip_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Leaflow 签到</td>
<td><code>scripts/leaflow_checkin_pyleaflow_checkin.py</code></td>
<td><code>python3 scripts/leaflow_checkin_pyleaflow_checkin.py</code></td>
<td><code>34 18 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/leaflow_checkin_pyleaflow_checkin.py.md">leaflow_checkin_pyleaflow_checkin.py.md</a>（<code>docs/scripts/leaflow_checkin_pyleaflow_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>LeetCode 中文站每日一题自动打卡</td>
<td><code>scripts/leetcode_daily.py</code></td>
<td><code>python3 scripts/leetcode_daily.py</code></td>
<td><code>30 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/leetcode_daily.py.md">leetcode_daily.py.md</a>（<code>docs/scripts/leetcode_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>量界智算签到</td>
<td><code>scripts/liangjie.py</code></td>
<td><code>python3 scripts/liangjie.py</code></td>
<td><code>10 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/liangjie.py.md">liangjie.py.md</a>（<code>docs/scripts/liangjie.py.md</code>）</td>
</tr>
<tr>
<td nowrap>咔叽网单每日签到</td>
<td><code>scripts/littlewuh_qinglongbox_dailycheckin_scripts.py</code></td>
<td><code>python3 scripts/littlewuh_qinglongbox_dailycheckin_scripts.py</code></td>
<td><code>16 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/littlewuh_qinglongbox_dailycheckin_scripts.py.md">littlewuh_qinglongbox_dailycheckin_scripts.py.md</a>（<code>docs/scripts/littlewuh_qinglongbox_dailycheckin_scripts.py.md</code>）</td>
</tr>
<tr>
<td nowrap>LobsterAI 每日签到</td>
<td><code>scripts/lobsterai_checkin.py</code></td>
<td><code>python3 scripts/lobsterai_checkin.py</code></td>
<td><code>27 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/lobsterai_checkin.py.md">lobsterai_checkin.py.md</a>（<code>docs/scripts/lobsterai_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>龙湖天街签到</td>
<td><code>scripts/longhu.py</code></td>
<td><code>python3 scripts/longhu.py</code></td>
<td><code>5 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/longhu.py.md">longhu.py.md</a>（<code>docs/scripts/longhu.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Loomy 每日积分与新手任务</td>
<td><code>scripts/loomy_daily.py</code></td>
<td><code>python3 scripts/loomy_daily.py</code></td>
<td><code>54 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/loomy_daily.py.md">loomy_daily.py.md</a>（<code>docs/scripts/loomy_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>洛谷每日打卡</td>
<td><code>scripts/luogu_auto_punch.py</code></td>
<td><code>python3 scripts/luogu_auto_punch.py</code></td>
<td><code>27 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/luogu_auto_punch.py.md">luogu_auto_punch.py.md</a>（<code>docs/scripts/luogu_auto_punch.py.md</code>）</td>
</tr>
<tr>
<td nowrap>领克App每日签到分享</td>
<td><code>scripts/lynkco_qinglong_single.py</code></td>
<td><code>python3 scripts/lynkco_qinglong_single.py</code></td>
<td><code>51 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/lynkco_qinglong_single.py.md">lynkco_qinglong_single.py.md</a>（<code>docs/scripts/lynkco_qinglong_single.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Wallhaven最新壁纸下载</td>
<td><code>scripts/main.py</code></td>
<td><code>python3 scripts/main.py</code></td>
<td><code>0 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/main.py.md">main.py.md</a>（<code>docs/scripts/main.py.md</code>）</td>
</tr>
<tr>
<td nowrap>影视飓风会员签到</td>
<td><code>scripts/mediastorm_club.py</code></td>
<td><code>python3 scripts/mediastorm_club.py</code></td>
<td><code>3 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/mediastorm_club.py.md">mediastorm_club.py.md</a>（<code>docs/scripts/mediastorm_club.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Meoo（秒悟）每日登录积分</td>
<td><code>scripts/meoo_daily.py</code></td>
<td><code>python3 scripts/meoo_daily.py</code></td>
<td><code>9 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/meoo_daily.py.md">meoo_daily.py.md</a>（<code>docs/scripts/meoo_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>喵御宅每日签到</td>
<td><code>scripts/mfuns_sign.py</code></td>
<td><code>python3 scripts/mfuns_sign.py</code></td>
<td><code>9 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/mfuns_sign.py.md">mfuns_sign.py.md</a>（<code>docs/scripts/mfuns_sign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>HDSky签到</td>
<td><code>scripts/mian.py</code></td>
<td><code>python3 scripts/mian.py</code></td>
<td><code>20 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/mian.py.md">mian.py.md</a>（<code>docs/scripts/mian.py.md</code>）</td>
</tr>
<tr>
<td nowrap>米饭APP日常维护</td>
<td><code>scripts/mifan_optimized.py</code></td>
<td><code>python3 scripts/mifan_optimized.py</code></td>
<td><code>59 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/mifan_optimized.py.md">mifan_optimized.py.md</a>（<code>docs/scripts/mifan_optimized.py.md</code>）</td>
</tr>
<tr>
<td nowrap>小米运动账号验证与步数上传</td>
<td><code>scripts/mimotion.py</code></td>
<td><code>python3 scripts/mimotion.py</code></td>
<td><code>46 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/mimotion.py.md">mimotion.py.md</a>（<code>docs/scripts/mimotion.py.md</code>）</td>
</tr>
<tr>
<td nowrap>MiniMax Code 每日签到</td>
<td><code>scripts/minimax_daily.py</code></td>
<td><code>python3 scripts/minimax_daily.py</code></td>
<td><code>45 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/minimax_daily.py.md">minimax_daily.py.md</a>（<code>docs/scripts/minimax_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Discuz k_misign 每日签到</td>
<td><code>scripts/misign.js</code></td>
<td><code>node scripts/misign.js</code></td>
<td><code>19 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/misign.js.md">misign.js.md</a>（<code>docs/scripts/misign.js.md</code>）</td>
</tr>
<tr>
<td nowrap>米游社游戏签到</td>
<td><code>scripts/miyoushe_sign.py</code></td>
<td><code>python3 scripts/miyoushe_sign.py</code></td>
<td><code>11 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/miyoushe_sign.py.md">miyoushe_sign.py.md</a>（<code>docs/scripts/miyoushe_sign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>MobileClaw 每日额度福利</td>
<td><code>scripts/mobileclaw_daily.py</code></td>
<td><code>python3 scripts/mobileclaw_daily.py</code></td>
<td><code>43 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/mobileclaw_daily.py.md">mobileclaw_daily.py.md</a>（<code>docs/scripts/mobileclaw_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>ModelScope 魔搭每日签到</td>
<td><code>scripts/modelscope_daily.py</code></td>
<td><code>python3 scripts/modelscope_daily.py</code></td>
<td><code>0 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/modelscope_daily.py.md">modelscope_daily.py.md</a>（<code>docs/scripts/modelscope_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>蘑菇钉实习打卡</td>
<td><code>scripts/mogu_2_0.py</code></td>
<td><code>python3 scripts/mogu_2_0.py</code></td>
<td><code>1 18 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/mogu_2_0.py.md">mogu_2_0.py.md</a>（<code>docs/scripts/mogu_2_0.py.md</code>）</td>
</tr>
<tr>
<td nowrap>MonkeyCode 每日签到</td>
<td><code>scripts/monkeycode_daily.py</code></td>
<td><code>python3 scripts/monkeycode_daily.py</code></td>
<td><code>12 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/monkeycode_daily.py.md">monkeycode_daily.py.md</a>（<code>docs/scripts/monkeycode_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>mybt 每日签到与访问积分</td>
<td><code>scripts/mybt.py</code></td>
<td><code>python3 scripts/mybt.py</code></td>
<td><code>2 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/mybt.py.md">mybt.py.md</a>（<code>docs/scripts/mybt.py.md</code>）</td>
</tr>
<tr>
<td nowrap>奶昔论坛签到</td>
<td><code>scripts/naixi_qinglong.py</code></td>
<td><code>python3 scripts/naixi_qinglong.py</code></td>
<td><code>37 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/naixi_qinglong.py.md">naixi_qinglong.py.md</a>（<code>docs/scripts/naixi_qinglong.py.md</code>）</td>
</tr>
<tr>
<td nowrap>NDNU第二课堂签到签退</td>
<td><code>scripts/ndnu.py</code></td>
<td><code>python3 scripts/ndnu.py</code></td>
<td><code>*/5 7-22 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ndnu.py.md">ndnu.py.md</a>（<code>docs/scripts/ndnu.py.md</code>）</td>
</tr>
<tr>
<td nowrap>网易云全能打卡</td>
<td><code>scripts/netease_task.py</code></td>
<td><code>python3 scripts/netease_task.py</code></td>
<td><code>53 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/netease_task.py.md">netease_task.py.md</a>（<code>docs/scripts/netease_task.py.md</code>）</td>
</tr>
<tr>
<td nowrap>NewAPI 自动签到</td>
<td><code>scripts/newapi.py</code></td>
<td><code>python3 scripts/newapi.py</code></td>
<td><code>18 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/newapi.py.md">newapi.py.md</a>（<code>docs/scripts/newapi.py.md</code>）</td>
</tr>
<tr>
<td nowrap>NGA 论坛签到</td>
<td><code>scripts/nga_checkin.py</code></td>
<td><code>python3 scripts/nga_checkin.py</code></td>
<td><code>49 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/nga_checkin.py.md">nga_checkin.py.md</a>（<code>docs/scripts/nga_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>九号出行每日签到</td>
<td><code>scripts/nine_bot_checkin.py</code></td>
<td><code>python3 scripts/nine_bot_checkin.py</code></td>
<td><code>0 7 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/nine_bot_checkin.py.md">nine_bot_checkin.py.md</a>（<code>docs/scripts/nine_bot_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>NodeOJ每日签到</td>
<td><code>scripts/nodeoj.py</code></td>
<td><code>python3 scripts/nodeoj.py</code></td>
<td><code>1 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/nodeoj.py.md">nodeoj.py.md</a>（<code>docs/scripts/nodeoj.py.md</code>）</td>
</tr>
<tr>
<td nowrap>NodeSeek 论坛签到</td>
<td><code>scripts/nodeseek_checkin.py</code></td>
<td><code>python3 scripts/nodeseek_checkin.py</code></td>
<td><code>41 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/nodeseek_checkin.py.md">nodeseek_checkin.py.md</a>（<code>docs/scripts/nodeseek_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>NSSCTF 签到</td>
<td><code>scripts/nssctf_checkin.py</code></td>
<td><code>python3 scripts/nssctf_checkin.py</code></td>
<td><code>8 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/nssctf_checkin.py.md">nssctf_checkin.py.md</a>（<code>docs/scripts/nssctf_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>塔吉多（异环）自动签到</td>
<td><code>scripts/nte.py</code></td>
<td><code>python3 scripts/nte.py</code></td>
<td><code>0 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/nte.py.md">nte.py.md</a>（<code>docs/scripts/nte.py.md</code>）</td>
</tr>
<tr>
<td nowrap>ODDBA社区签到与任务领取</td>
<td><code>scripts/oddba_looter.py</code></td>
<td><code>python3 scripts/oddba_looter.py</code></td>
<td><code>21 0,12 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/oddba_looter.py.md">oddba_looter.py.md</a>（<code>docs/scripts/oddba_looter.py.md</code>）</td>
</tr>
<tr>
<td nowrap>OfficeAce 果办每日奖励</td>
<td><code>scripts/officeace_daily.py</code></td>
<td><code>python3 scripts/officeace_daily.py</code></td>
<td><code>57 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/officeace_daily.py.md">officeace_daily.py.md</a>（<code>docs/scripts/officeace_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>华润通Ole签到</td>
<td><code>scripts/ole.py</code></td>
<td><code>python3 scripts/ole.py</code></td>
<td><code>6 1 1 1 1</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ole.py.md">ole.py.md</a>（<code>docs/scripts/ole.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Oopz每日签到与星辉任务</td>
<td><code>scripts/oopz_sign.py</code></td>
<td><code>python3 scripts/oopz_sign.py</code></td>
<td><code>25 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/oopz_sign.py.md">oopz_sign.py.md</a>（<code>docs/scripts/oopz_sign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>欧文 Soul-Mates 每日签到</td>
<td><code>scripts/ouwen.py</code></td>
<td><code>python3 scripts/ouwen.py</code></td>
<td><code>0 18 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ouwen.py.md">ouwen.py.md</a>（<code>docs/scripts/ouwen.py.md</code>）</td>
</tr>
<tr>
<td nowrap>百果园小程序签到</td>
<td><code>scripts/pagoda.js</code></td>
<td><code>node scripts/pagoda.js</code></td>
<td><code>34 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/pagoda.js.md">pagoda.js.md</a>（<code>docs/scripts/pagoda.js.md</code>）</td>
</tr>
<tr>
<td nowrap>PassNAT 签到</td>
<td><code>scripts/passnat_checkin.py</code></td>
<td><code>python3 scripts/passnat_checkin.py</code></td>
<td><code>13 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/passnat_checkin.py.md">passnat_checkin.py.md</a>（<code>docs/scripts/passnat_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>哔咔漫画每日打卡</td>
<td><code>scripts/pica_punch.py</code></td>
<td><code>python3 scripts/pica_punch.py</code></td>
<td><code>45 5 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/pica_punch.py.md">pica_punch.py.md</a>（<code>docs/scripts/pica_punch.py.md</code>）</td>
</tr>
<tr>
<td nowrap>PingMe签到与可选视频奖励</td>
<td><code>scripts/pingmesignin.js</code></td>
<td><code>node scripts/pingmesignin.js</code></td>
<td><code>0 16 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/pingmesignin.js.md">pingmesignin.js.md</a>（<code>docs/scripts/pingmesignin.js.md</code>）</td>
</tr>
<tr>
<td nowrap>光盘打卡</td>
<td><code>scripts/plate.py</code></td>
<td><code>python3 scripts/plate.py</code></td>
<td><code>29 7,12,18 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/plate.py.md">plate.py.md</a>（<code>docs/scripts/plate.py.md</code>）</td>
</tr>
<tr>
<td nowrap>QQ 群聊每日打卡</td>
<td><code>scripts/plugin.py</code></td>
<td><code>python3 scripts/plugin.py</code></td>
<td><code>26 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/plugin.py.md">plugin.py.md</a>（<code>docs/scripts/plugin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>每日任务聚合</td>
<td><code>scripts/polymerization.js</code></td>
<td><code>node scripts/polymerization.js</code></td>
<td><code>41 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/polymerization.js.md">polymerization.js.md</a>（<code>docs/scripts/polymerization.js.md</code>）</td>
</tr>
<tr>
<td nowrap>PSNINE 每日祈祷</td>
<td><code>scripts/psnine.py</code></td>
<td><code>python3 scripts/psnine.py</code></td>
<td><code>16 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/psnine.py.md">psnine.py.md</a>（<code>docs/scripts/psnine.py.md</code>）</td>
</tr>
<tr>
<td nowrap>PT 多站签到（SafeLine 兼容维护版）</td>
<td><code>scripts/pt_sign_v5.js</code></td>
<td><code>node scripts/pt_sign_v5.js</code></td>
<td><code>46 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/pt_sign_v5.js.md">pt_sign_v5.js.md</a>（<code>docs/scripts/pt_sign_v5.js.md</code>）</td>
</tr>
<tr>
<td nowrap>足下成长打卡</td>
<td><code>scripts/punch.py</code></td>
<td><code>python3 scripts/punch.py</code></td>
<td><code>24 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/punch.py.md">punch.py.md</a>（<code>docs/scripts/punch.py.md</code>）</td>
</tr>
<tr>
<td nowrap>洛谷签到</td>
<td><code>scripts/punch_luogu.py</code></td>
<td><code>python3 scripts/punch_luogu.py</code></td>
<td><code>32 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/punch_luogu.py.md">punch_luogu.py.md</a>（<code>docs/scripts/punch_luogu.py.md</code>）</td>
</tr>
<tr>
<td nowrap>佛山职院企微学工签到</td>
<td><code>scripts/python.py</code></td>
<td><code>python3 scripts/python.py</code></td>
<td><code>*/5 7-22 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/python.py.md">python.py.md</a>（<code>docs/scripts/python.py.md</code>）</td>
</tr>
<tr>
<td nowrap>青瓷签到与会话保活</td>
<td><code>scripts/qc_sign.js</code></td>
<td><code>node scripts/qc_sign.js</code></td>
<td><code>25 * * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/qc_sign.js.md">qc_sign.js.md</a>（<code>docs/scripts/qc_sign.js.md</code>）</td>
</tr>
<tr>
<td nowrap>微微免费电话签到</td>
<td><code>scripts/qiandao.py</code></td>
<td><code>python3 scripts/qiandao.py</code></td>
<td><code>33 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/qiandao.py.md">qiandao.py.md</a>（<code>docs/scripts/qiandao.py.md</code>）</td>
</tr>
<tr>
<td nowrap>领克签到与账户任务</td>
<td><code>scripts/ql_lynk.py</code></td>
<td><code>python3 scripts/ql_lynk.py</code></td>
<td><code>56 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ql_lynk.py.md">ql_lynk.py.md</a>（<code>docs/scripts/ql_lynk.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Qoder每日签到</td>
<td><code>scripts/qoder_airscript.js</code></td>
<td><code>node scripts/qoder_airscript.js</code></td>
<td><code>17 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/qoder_airscript.js.md">qoder_airscript.js.md</a>（<code>docs/scripts/qoder_airscript.js.md</code>）</td>
</tr>
<tr>
<td nowrap>QQ音乐超级会员福利站签到</td>
<td><code>scripts/qqmusic_checkin.py</code></td>
<td><code>python3 scripts/qqmusic_checkin.py</code></td>
<td><code>22 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/qqmusic_checkin.py.md">qqmusic_checkin.py.md</a>（<code>docs/scripts/qqmusic_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>夸克网盘每日签到</td>
<td><code>scripts/quark_signin.py</code></td>
<td><code>python3 scripts/quark_signin.py</code></td>
<td><code>13 18 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/quark_signin.py.md">quark_signin.py.md</a>（<code>docs/scripts/quark_signin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>QuWork 每日奖励</td>
<td><code>scripts/quwork_daily.py</code></td>
<td><code>python3 scripts/quwork_daily.py</code></td>
<td><code>13 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/quwork_daily.py.md">quwork_daily.py.md</a>（<code>docs/scripts/quwork_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>小浣熊每日积分</td>
<td><code>scripts/raccoon_daily.py</code></td>
<td><code>python3 scripts/raccoon_daily.py</code></td>
<td><code>2 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/raccoon_daily.py.md">raccoon_daily.py.md</a>（<code>docs/scripts/raccoon_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>一亩三分地每日签到答题</td>
<td><code>scripts/raw_requests.py</code></td>
<td><code>python3 scripts/raw_requests.py</code></td>
<td><code>51 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/raw_requests.py.md">raw_requests.py.md</a>（<code>docs/scripts/raw_requests.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Readfree 每日签到</td>
<td><code>scripts/readfree.py</code></td>
<td><code>python3 scripts/readfree.py</code></td>
<td><code>26 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/readfree.py.md">readfree.py.md</a>（<code>docs/scripts/readfree.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Relay 中转站每日签到</td>
<td><code>scripts/relay_checkin.py</code></td>
<td><code>python3 scripts/relay_checkin.py</code></td>
<td><code>38 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/relay_checkin.py.md">relay_checkin.py.md</a>（<code>docs/scripts/relay_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Rousi 签到</td>
<td><code>scripts/rousi_checkin.js</code></td>
<td><code>node scripts/rousi_checkin.js</code></td>
<td><code>42 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/rousi_checkin.js.md">rousi_checkin.js.md</a>（<code>docs/scripts/rousi_checkin.js.md</code>）</td>
</tr>
<tr>
<td nowrap>橙光每日任务</td>
<td><code>scripts/rpg66.js</code></td>
<td><code>node scripts/rpg66.js</code></td>
<td><code>20 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/rpg66.js.md">rpg66.js.md</a>（<code>docs/scripts/rpg66.js.md</code>）</td>
</tr>
<tr>
<td nowrap>eatASMR每日签到</td>
<td><code>scripts/scf_eat.py</code></td>
<td><code>python3 scripts/scf_eat.py</code></td>
<td><code>37 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/scf_eat.py.md">scf_eat.py.md</a>（<code>docs/scripts/scf_eat.py.md</code>）</td>
</tr>
<tr>
<td nowrap>ActivityWatch 屏幕时长记录</td>
<td><code>scripts/screen_logger.py</code></td>
<td><code>python3 scripts/screen_logger.py</code></td>
<td><code>49 * * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/screen_logger.py.md">screen_logger.py.md</a>（<code>docs/scripts/screen_logger.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Trae Work 每日签到</td>
<td><code>scripts/server_checkin.js</code></td>
<td><code>node scripts/server_checkin.js</code></td>
<td><code>21 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/server_checkin.js.md">server_checkin.js.md</a>（<code>docs/scripts/server_checkin.js.md</code>）</td>
</tr>
<tr>
<td nowrap>成都大学ISP每日登记</td>
<td><code>scripts/services.js</code></td>
<td><code>node scripts/services.js</code></td>
<td><code>1 7 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/services.js.md">services.js.md</a>（<code>docs/scripts/services.js.md</code>）</td>
</tr>
<tr>
<td nowrap>顺丰快递积分任务</td>
<td><code>scripts/sf.py</code></td>
<td><code>python3 scripts/sf.py</code></td>
<td><code>16 1 1 1 1</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sf.py.md">sf.py.md</a>（<code>docs/scripts/sf.py.md</code>）</td>
</tr>
<tr>
<td nowrap>顺丰速运签到</td>
<td><code>scripts/sfsu_checkin.py</code></td>
<td><code>python3 scripts/sfsu_checkin.py</code></td>
<td><code>17 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sfsu_checkin.py.md">sfsu_checkin.py.md</a>（<code>docs/scripts/sfsu_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>申工社每日任务</td>
<td><code>scripts/sgs.py</code></td>
<td><code>python3 scripts/sgs.py</code></td>
<td><code>43 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sgs.py.md">sgs.py.md</a>（<code>docs/scripts/sgs.py.md</code>）</td>
</tr>
<tr>
<td nowrap>书亦烧仙草签到</td>
<td><code>scripts/shuyi.py</code></td>
<td><code>python3 scripts/shuyi.py</code></td>
<td><code>51 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/shuyi.py.md">shuyi.py.md</a>（<code>docs/scripts/shuyi.py.md</code>）</td>
</tr>
<tr>
<td nowrap>上海云媒体积分任务</td>
<td><code>scripts/shyp.py</code></td>
<td><code>python3 scripts/shyp.py</code></td>
<td><code>49 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/shyp.py.md">shyp.py.md</a>（<code>docs/scripts/shyp.py.md</code>）</td>
</tr>
<tr>
<td nowrap>上马官网每日签到</td>
<td><code>scripts/sign_in.js</code></td>
<td><code>node scripts/sign_in.js</code></td>
<td><code>24 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sign_in.js.md">sign_in.js.md</a>（<code>docs/scripts/sign_in.js.md</code>）</td>
</tr>
<tr>
<td nowrap>森空岛每日任务</td>
<td><code>scripts/skland_daily.py</code></td>
<td><code>python3 scripts/skland_daily.py</code></td>
<td><code>33 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/skland_daily.py.md">skland_daily.py.md</a>（<code>docs/scripts/skland_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>什么值得买签到</td>
<td><code>scripts/smzdm_checkin.js</code></td>
<td><code>node scripts/smzdm_checkin.js</code></td>
<td><code>15 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/smzdm_checkin.js.md">smzdm_checkin.js.md</a>（<code>docs/scripts/smzdm_checkin.js.md</code>）</td>
</tr>
<tr>
<td nowrap>SophNet 签到</td>
<td><code>scripts/sophnet_checkin.py</code></td>
<td><code>python3 scripts/sophnet_checkin.py</code></td>
<td><code>3 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sophnet_checkin.py.md">sophnet_checkin.py.md</a>（<code>docs/scripts/sophnet_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>SouthPlus签到</td>
<td><code>scripts/south.py</code></td>
<td><code>python3 scripts/south.py</code></td>
<td><code>25 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/south.py.md">south.py.md</a>（<code>docs/scripts/south.py.md</code>）</td>
</tr>
<tr>
<td nowrap>SSL证书检查</td>
<td><code>scripts/ssl_cert_check.py</code></td>
<td><code>python3 scripts/ssl_cert_check.py</code></td>
<td><code>10 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ssl_cert_check.py.md">ssl_cert_check.py.md</a>（<code>docs/scripts/ssl_cert_check.py.md</code>）</td>
</tr>
<tr>
<td nowrap>SSPanel 多站点签到</td>
<td><code>scripts/sspanel_multi.py</code></td>
<td><code>python3 scripts/sspanel_multi.py</code></td>
<td><code>41 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sspanel_multi.py.md">sspanel_multi.py.md</a>（<code>docs/scripts/sspanel_multi.py.md</code>）</td>
</tr>
<tr>
<td nowrap>长江雨课堂课堂签到</td>
<td><code>scripts/startup.py</code></td>
<td><code>python3 scripts/startup.py</code></td>
<td><code>*/5 8-18 * * 1-5</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/startup.py.md">startup.py.md</a>（<code>docs/scripts/startup.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Sub2API 每日签到</td>
<td><code>scripts/sub2api_daily.py</code></td>
<td><code>python3 scripts/sub2api_daily.py</code></td>
<td><code>14 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sub2api_daily.py.md">sub2api_daily.py.md</a>（<code>docs/scripts/sub2api_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>33台词每日签到</td>
<td><code>scripts/sudojia_33agilestudio.js</code></td>
<td><code>node scripts/sudojia_33agilestudio.js</code></td>
<td><code>24 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_33agilestudio.js.md">sudojia_33agilestudio.js.md</a>（<code>docs/scripts/sudojia_33agilestudio.js.md</code>）</td>
</tr>
<tr>
<td nowrap>所有女生会员签到</td>
<td><code>scripts/sudojia_allgirls.js</code></td>
<td><code>node scripts/sudojia_allgirls.js</code></td>
<td><code>33 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_allgirls.js.md">sudojia_allgirls.js.md</a>（<code>docs/scripts/sudojia_allgirls.js.md</code>）</td>
</tr>
<tr>
<td nowrap>安慕希每日签到</td>
<td><code>scripts/sudojia_amx.js</code></td>
<td><code>node scripts/sudojia_amx.js</code></td>
<td><code>25 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_amx.js.md">sudojia_amx.js.md</a>（<code>docs/scripts/sudojia_amx.js.md</code>）</td>
</tr>
<tr>
<td nowrap>多合一账号失效检测</td>
<td><code>scripts/sudojia_authcheck.js</code></td>
<td><code>node scripts/sudojia_authcheck.js</code></td>
<td><code>32 12,21 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_authcheck.js.md">sudojia_authcheck.js.md</a>（<code>docs/scripts/sudojia_authcheck.js.md</code>）</td>
</tr>
<tr>
<td nowrap>香蕉视频每日任务</td>
<td><code>scripts/sudojia_bananavideo.js</code></td>
<td><code>node scripts/sudojia_bananavideo.js</code></td>
<td><code>19 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_bananavideo.js.md">sudojia_bananavideo.js.md</a>（<code>docs/scripts/sudojia_bananavideo.js.md</code>）</td>
</tr>
<tr>
<td nowrap>贝因美每日签到</td>
<td><code>scripts/sudojia_beiyinmei.js</code></td>
<td><code>node scripts/sudojia_beiyinmei.js</code></td>
<td><code>25 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_beiyinmei.js.md">sudojia_beiyinmei.js.md</a>（<code>docs/scripts/sudojia_beiyinmei.js.md</code>）</td>
</tr>
<tr>
<td nowrap>植物星球</td>
<td><code>scripts/sudojia_botanystar.js</code></td>
<td><code>node scripts/sudojia_botanystar.js</code></td>
<td><code>33 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_botanystar.js.md">sudojia_botanystar.js.md</a>（<code>docs/scripts/sudojia_botanystar.js.md</code>）</td>
</tr>
<tr>
<td nowrap>霸王茶姬每日签到与积分提醒</td>
<td><code>scripts/sudojia_bwtea.js</code></td>
<td><code>node scripts/sudojia_bwtea.js</code></td>
<td><code>53 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_bwtea.js.md">sudojia_bwtea.js.md</a>（<code>docs/scripts/sudojia_bwtea.js.md</code>）</td>
</tr>
<tr>
<td nowrap>七彩虹商城</td>
<td><code>scripts/sudojia_colorful_mall.js</code></td>
<td><code>node scripts/sudojia_colorful_mall.js</code></td>
<td><code>22 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_colorful_mall.js.md">sudojia_colorful_mall.js.md</a>（<code>docs/scripts/sudojia_colorful_mall.js.md</code>）</td>
</tr>
<tr>
<td nowrap>飞蚂蚁旧衣回收</td>
<td><code>scripts/sudojia_flyant.js</code></td>
<td><code>node scripts/sudojia_flyant.js</code></td>
<td><code>50 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_flyant.js.md">sudojia_flyant.js.md</a>（<code>docs/scripts/sudojia_flyant.js.md</code>）</td>
</tr>
<tr>
<td nowrap>飞牛私有云签到</td>
<td><code>scripts/sudojia_fnnas.js</code></td>
<td><code>node scripts/sudojia_fnnas.js</code></td>
<td><code>54 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_fnnas.js.md">sudojia_fnnas.js.md</a>（<code>docs/scripts/sudojia_fnnas.js.md</code>）</td>
</tr>
<tr>
<td nowrap>厚工坊签到与任务</td>
<td><code>scripts/sudojia_hgf.js</code></td>
<td><code>node scripts/sudojia_hgf.js</code></td>
<td><code>44 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_hgf.js.md">sudojia_hgf.js.md</a>（<code>docs/scripts/sudojia_hgf.js.md</code>）</td>
</tr>
<tr>
<td nowrap>海澜之家-游戏</td>
<td><code>scripts/sudojia_hlzj_game.js</code></td>
<td><code>node scripts/sudojia_hlzj_game.js</code></td>
<td><code>20 8,15,20 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_hlzj_game.js.md">sudojia_hlzj_game.js.md</a>（<code>docs/scripts/sudojia_hlzj_game.js.md</code>）</td>
</tr>
<tr>
<td nowrap>媓钻护肤品</td>
<td><code>scripts/sudojia_hzhfp.js</code></td>
<td><code>node scripts/sudojia_hzhfp.js</code></td>
<td><code>40 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_hzhfp.js.md">sudojia_hzhfp.js.md</a>（<code>docs/scripts/sudojia_hzhfp.js.md</code>）</td>
</tr>
<tr>
<td nowrap>玩拍由我俱乐部</td>
<td><code>scripts/sudojia_instax.js</code></td>
<td><code>node scripts/sudojia_instax.js</code></td>
<td><code>26 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_instax.js.md">sudojia_instax.js.md</a>（<code>docs/scripts/sudojia_instax.js.md</code>）</td>
</tr>
<tr>
<td nowrap>江淮卡友</td>
<td><code>scripts/sudojia_jhcard.js</code></td>
<td><code>node scripts/sudojia_jhcard.js</code></td>
<td><code>7 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_jhcard.js.md">sudojia_jhcard.js.md</a>（<code>docs/scripts/sudojia_jhcard.js.md</code>）</td>
</tr>
<tr>
<td nowrap>多娇江山</td>
<td><code>scripts/sudojia_jiangshan.js</code></td>
<td><code>node scripts/sudojia_jiangshan.js</code></td>
<td><code>20 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_jiangshan.js.md">sudojia_jiangshan.js.md</a>（<code>docs/scripts/sudojia_jiangshan.js.md</code>）</td>
</tr>
<tr>
<td nowrap>金典有机生活+</td>
<td><code>scripts/sudojia_jindian.js</code></td>
<td><code>node scripts/sudojia_jindian.js</code></td>
<td><code>18 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_jindian.js.md">sudojia_jindian.js.md</a>（<code>docs/scripts/sudojia_jindian.js.md</code>）</td>
</tr>
<tr>
<td nowrap>嘉立创硬件开源平台</td>
<td><code>scripts/sudojia_jlc_yj.js</code></td>
<td><code>node scripts/sudojia_jlc_yj.js</code></td>
<td><code>31 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_jlc_yj.js.md">sudojia_jlc_yj.js.md</a>（<code>docs/scripts/sudojia_jlc_yj.js.md</code>）</td>
</tr>
<tr>
<td nowrap>稀土掘金每日签到</td>
<td><code>scripts/sudojia_juejin.js</code></td>
<td><code>node scripts/sudojia_juejin.js</code></td>
<td><code>43 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_juejin.js.md">sudojia_juejin.js.md</a>（<code>docs/scripts/sudojia_juejin.js.md</code>）</td>
</tr>
<tr>
<td nowrap>植白说官方商城</td>
<td><code>scripts/sudojia_kozbs.js</code></td>
<td><code>node scripts/sudojia_kozbs.js</code></td>
<td><code>28 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_kozbs.js.md">sudojia_kozbs.js.md</a>（<code>docs/scripts/sudojia_kozbs.js.md</code>）</td>
</tr>
<tr>
<td nowrap>开天工作室</td>
<td><code>scripts/sudojia_ktgzs.js</code></td>
<td><code>node scripts/sudojia_ktgzs.js</code></td>
<td><code>35 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_ktgzs.js.md">sudojia_ktgzs.js.md</a>（<code>docs/scripts/sudojia_ktgzs.js.md</code>）</td>
</tr>
<tr>
<td nowrap>顾家家居签到</td>
<td><code>scripts/sudojia_kukahome.js</code></td>
<td><code>node scripts/sudojia_kukahome.js</code></td>
<td><code>9 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_kukahome.js.md">sudojia_kukahome.js.md</a>（<code>docs/scripts/sudojia_kukahome.js.md</code>）</td>
</tr>
<tr>
<td nowrap>库街区每日签到</td>
<td><code>scripts/sudojia_kuro.js</code></td>
<td><code>node scripts/sudojia_kuro.js</code></td>
<td><code>4 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_kuro.js.md">sudojia_kuro.js.md</a>（<code>docs/scripts/sudojia_kuro.js.md</code>）</td>
</tr>
<tr>
<td nowrap>老板电器服务微商城</td>
<td><code>scripts/sudojia_laoban.js</code></td>
<td><code>node scripts/sudojia_laoban.js</code></td>
<td><code>6 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_laoban.js.md">sudojia_laoban.js.md</a>（<code>docs/scripts/sudojia_laoban.js.md</code>）</td>
</tr>
<tr>
<td nowrap>龙湖天街</td>
<td><code>scripts/sudojia_longfor.js</code></td>
<td><code>node scripts/sudojia_longfor.js</code></td>
<td><code>39 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_longfor.js.md">sudojia_longfor.js.md</a>（<code>docs/scripts/sudojia_longfor.js.md</code>）</td>
</tr>
<tr>
<td nowrap>欣都龙城每日签到</td>
<td><code>scripts/sudojia_mallcoo.js</code></td>
<td><code>node scripts/sudojia_mallcoo.js</code></td>
<td><code>9 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_mallcoo.js.md">sudojia_mallcoo.js.md</a>（<code>docs/scripts/sudojia_mallcoo.js.md</code>）</td>
</tr>
<tr>
<td nowrap>馬伍旺饮料厂</td>
<td><code>scripts/sudojia_mawuwang.js</code></td>
<td><code>node scripts/sudojia_mawuwang.js</code></td>
<td><code>13 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_mawuwang.js.md">sudojia_mawuwang.js.md</a>（<code>docs/scripts/sudojia_mawuwang.js.md</code>）</td>
</tr>
<tr>
<td nowrap>美的会员</td>
<td><code>scripts/sudojia_midea.js</code></td>
<td><code>node scripts/sudojia_midea.js</code></td>
<td><code>48 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_midea.js.md">sudojia_midea.js.md</a>（<code>docs/scripts/sudojia_midea.js.md</code>）</td>
</tr>
<tr>
<td nowrap>蜜雪冰城每日签到</td>
<td><code>scripts/sudojia_mxbc.js</code></td>
<td><code>node scripts/sudojia_mxbc.js</code></td>
<td><code>22 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_mxbc.js.md">sudojia_mxbc.js.md</a>（<code>docs/scripts/sudojia_mxbc.js.md</code>）</td>
</tr>
<tr>
<td nowrap>奈雪点单</td>
<td><code>scripts/sudojia_naixue.js</code></td>
<td><code>node scripts/sudojia_naixue.js</code></td>
<td><code>32 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_naixue.js.md">sudojia_naixue.js.md</a>（<code>docs/scripts/sudojia_naixue.js.md</code>）</td>
</tr>
<tr>
<td nowrap>雀巢会员</td>
<td><code>scripts/sudojia_nestle.js</code></td>
<td><code>node scripts/sudojia_nestle.js</code></td>
<td><code>30 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_nestle.js.md">sudojia_nestle.js.md</a>（<code>docs/scripts/sudojia_nestle.js.md</code>）</td>
</tr>
<tr>
<td nowrap>南方航空</td>
<td><code>scripts/sudojia_nfhk.js</code></td>
<td><code>node scripts/sudojia_nfhk.js</code></td>
<td><code>26 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_nfhk.js.md">sudojia_nfhk.js.md</a>（<code>docs/scripts/sudojia_nfhk.js.md</code>）</td>
</tr>
<tr>
<td nowrap>OPPO商城每日签到与任务领奖</td>
<td><code>scripts/sudojia_opposhop.js</code></td>
<td><code>node scripts/sudojia_opposhop.js</code></td>
<td><code>12 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_opposhop.js.md">sudojia_opposhop.js.md</a>（<code>docs/scripts/sudojia_opposhop.js.md</code>）</td>
</tr>
<tr>
<td nowrap>胖哥俩肉蟹煲</td>
<td><code>scripts/sudojia_pangge.js</code></td>
<td><code>node scripts/sudojia_pangge.js</code></td>
<td><code>7 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_pangge.js.md">sudojia_pangge.js.md</a>（<code>docs/scripts/sudojia_pangge.js.md</code>）</td>
</tr>
<tr>
<td nowrap>爷爷不泡茶</td>
<td><code>scripts/sudojia_paotea.js</code></td>
<td><code>node scripts/sudojia_paotea.js</code></td>
<td><code>58 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_paotea.js.md">sudojia_paotea.js.md</a>（<code>docs/scripts/sudojia_paotea.js.md</code>）</td>
</tr>
<tr>
<td nowrap>上海杨浦</td>
<td><code>scripts/sudojia_shmedia.js</code></td>
<td><code>node scripts/sudojia_shmedia.js</code></td>
<td><code>53 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_shmedia.js.md">sudojia_shmedia.js.md</a>（<code>docs/scripts/sudojia_shmedia.js.md</code>）</td>
</tr>
<tr>
<td nowrap>水费易签到</td>
<td><code>scripts/sudojia_shuifei.js</code></td>
<td><code>node scripts/sudojia_shuifei.js</code></td>
<td><code>4 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_shuifei.js.md">sudojia_shuifei.js.md</a>（<code>docs/scripts/sudojia_shuifei.js.md</code>）</td>
</tr>
<tr>
<td nowrap>SSPANEL面板签到</td>
<td><code>scripts/sudojia_sspanel.js</code></td>
<td><code>node scripts/sudojia_sspanel.js</code></td>
<td><code>34 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_sspanel.js.md">sudojia_sspanel.js.md</a>（<code>docs/scripts/sudojia_sspanel.js.md</code>）</td>
</tr>
<tr>
<td nowrap>星妈优选</td>
<td><code>scripts/sudojia_starmom.js</code></td>
<td><code>node scripts/sudojia_starmom.js</code></td>
<td><code>42 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_starmom.js.md">sudojia_starmom.js.md</a>（<code>docs/scripts/sudojia_starmom.js.md</code>）</td>
</tr>
<tr>
<td nowrap>特步会员中心</td>
<td><code>scripts/sudojia_tebu.js</code></td>
<td><code>node scripts/sudojia_tebu.js</code></td>
<td><code>37 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_tebu.js.md">sudojia_tebu.js.md</a>（<code>docs/scripts/sudojia_tebu.js.md</code>）</td>
</tr>
<tr>
<td nowrap>TILTA影像城</td>
<td><code>scripts/sudojia_tilta.js</code></td>
<td><code>node scripts/sudojia_tilta.js</code></td>
<td><code>24 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_tilta.js.md">sudojia_tilta.js.md</a>（<code>docs/scripts/sudojia_tilta.js.md</code>）</td>
</tr>
<tr>
<td nowrap>图虫每日签到</td>
<td><code>scripts/sudojia_tuchong.js</code></td>
<td><code>node scripts/sudojia_tuchong.js</code></td>
<td><code>2 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_tuchong.js.md">sudojia_tuchong.js.md</a>（<code>docs/scripts/sudojia_tuchong.js.md</code>）</td>
</tr>
<tr>
<td nowrap>V2EX每日签到</td>
<td><code>scripts/sudojia_v2ex.js</code></td>
<td><code>node scripts/sudojia_v2ex.js</code></td>
<td><code>57 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_v2ex.js.md">sudojia_v2ex.js.md</a>（<code>docs/scripts/sudojia_v2ex.js.md</code>）</td>
</tr>
<tr>
<td nowrap>薇诺娜专柜商城</td>
<td><code>scripts/sudojia_wnna.js</code></td>
<td><code>node scripts/sudojia_wnna.js</code></td>
<td><code>29 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_wnna.js.md">sudojia_wnna.js.md</a>（<code>docs/scripts/sudojia_wnna.js.md</code>）</td>
</tr>
<tr>
<td nowrap>新湖南每日签到</td>
<td><code>scripts/sudojia_xhn.js</code></td>
<td><code>node scripts/sudojia_xhn.js</code></td>
<td><code>51 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_xhn.js.md">sudojia_xhn.js.md</a>（<code>docs/scripts/sudojia_xhn.js.md</code>）</td>
</tr>
<tr>
<td nowrap>享玩游戏APP</td>
<td><code>scripts/sudojia_xiangwan.js</code></td>
<td><code>node scripts/sudojia_xiangwan.js</code></td>
<td><code>15 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_xiangwan.js.md">sudojia_xiangwan.js.md</a>（<code>docs/scripts/sudojia_xiangwan.js.md</code>）</td>
</tr>
<tr>
<td nowrap>小米社区-小程序</td>
<td><code>scripts/sudojia_xiaomi_community.js</code></td>
<td><code>node scripts/sudojia_xiaomi_community.js</code></td>
<td><code>25 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_xiaomi_community.js.md">sudojia_xiaomi_community.js.md</a>（<code>docs/scripts/sudojia_xiaomi_community.js.md</code>）</td>
</tr>
<tr>
<td nowrap>心喜签到</td>
<td><code>scripts/sudojia_xinxi.js</code></td>
<td><code>node scripts/sudojia_xinxi.js</code></td>
<td><code>20 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_xinxi.js.md">sudojia_xinxi.js.md</a>（<code>docs/scripts/sudojia_xinxi.js.md</code>）</td>
</tr>
<tr>
<td nowrap>小牛电动社区任务（安全维护版）</td>
<td><code>scripts/sudojia_xniu.js</code></td>
<td><code>node scripts/sudojia_xniu.js</code></td>
<td><code>40 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_xniu.js.md">sudojia_xniu.js.md</a>（<code>docs/scripts/sudojia_xniu.js.md</code>）</td>
</tr>
<tr>
<td nowrap>兴攀农场</td>
<td><code>scripts/sudojia_xpfarm.js</code></td>
<td><code>node scripts/sudojia_xpfarm.js</code></td>
<td><code>36 11,18 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_xpfarm.js.md">sudojia_xpfarm.js.md</a>（<code>docs/scripts/sudojia_xpfarm.js.md</code>）</td>
</tr>
<tr>
<td nowrap>智能电视签到</td>
<td><code>scripts/sudojia_znds.js</code></td>
<td><code>node scripts/sudojia_znds.js</code></td>
<td><code>31 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_znds.js.md">sudojia_znds.js.md</a>（<code>docs/scripts/sudojia_znds.js.md</code>）</td>
</tr>
<tr>
<td nowrap>甄稀冰淇淋每日签到</td>
<td><code>scripts/sudojia_zxice.js</code></td>
<td><code>node scripts/sudojia_zxice.js</code></td>
<td><code>34 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sudojia_zxice.js.md">sudojia_zxice.js.md</a>（<code>docs/scripts/sudojia_zxice.js.md</code>）</td>
</tr>
<tr>
<td nowrap>微博超话签到</td>
<td><code>scripts/supertopicsign.py</code></td>
<td><code>python3 scripts/supertopicsign.py</code></td>
<td><code>41 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/supertopicsign.py.md">supertopicsign.py.md</a>（<code>docs/scripts/supertopicsign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>尚香书苑签到</td>
<td><code>scripts/sxsy45_checkin.py</code></td>
<td><code>python3 scripts/sxsy45_checkin.py</code></td>
<td><code>4 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/sxsy45_checkin.py.md">sxsy45_checkin.py.md</a>（<code>docs/scripts/sxsy45_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>所有女生会员服务中心积分版</td>
<td><code>scripts/synspoint.py</code></td>
<td><code>python3 scripts/synspoint.py</code></td>
<td><code>16 8,12 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/synspoint.py.md">synspoint.py.md</a>（<code>docs/scripts/synspoint.py.md</code>）</td>
</tr>
<tr>
<td nowrap>T00ls每日签到</td>
<td><code>scripts/t00ls_sign.py</code></td>
<td><code>python3 scripts/t00ls_sign.py</code></td>
<td><code>21 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/t00ls_sign.py.md">t00ls_sign.py.md</a>（<code>docs/scripts/t00ls_sign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Tabbit 国内版每日签到</td>
<td><code>scripts/tabbit_cn_daily.py</code></td>
<td><code>python3 scripts/tabbit_cn_daily.py</code></td>
<td><code>18 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/tabbit_cn_daily.py.md">tabbit_cn_daily.py.md</a>（<code>docs/scripts/tabbit_cn_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Taker每日挖矿</td>
<td><code>scripts/taker.js</code></td>
<td><code>node scripts/taker.js</code></td>
<td><code>26 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/taker.js.md">taker.js.md</a>（<code>docs/scripts/taker.js.md</code>）</td>
</tr>
<tr>
<td nowrap>WorkBuddy 与 Trae 每日签到</td>
<td><code>scripts/task_0120c7e1.py</code></td>
<td><code>python3 scripts/task_0120c7e1.py</code></td>
<td><code>22 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_0120c7e1.py.md">task_0120c7e1.py.md</a>（<code>docs/scripts/task_0120c7e1.py.md</code>）</td>
</tr>
<tr>
<td nowrap>掘金每日签到</td>
<td><code>scripts/task_05d13c6c.js</code></td>
<td><code>node scripts/task_05d13c6c.js</code></td>
<td><code>25 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_05d13c6c.js.md">task_05d13c6c.js.md</a>（<code>docs/scripts/task_05d13c6c.js.md</code>）</td>
</tr>
<tr>
<td nowrap>欢太商城每日任务</td>
<td><code>scripts/task_0b0caa60.py</code></td>
<td><code>python3 scripts/task_0b0caa60.py</code></td>
<td><code>46 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_0b0caa60.py.md">task_0b0caa60.py.md</a>（<code>docs/scripts/task_0b0caa60.py.md</code>）</td>
</tr>
<tr>
<td nowrap>每日打卡签到</td>
<td><code>scripts/task_0c4949f3.py</code></td>
<td><code>python3 scripts/task_0c4949f3.py</code></td>
<td><code>34 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_0c4949f3.py.md">task_0c4949f3.py.md</a>（<code>docs/scripts/task_0c4949f3.py.md</code>）</td>
</tr>
<tr>
<td nowrap>掘金好好生活计划打卡</td>
<td><code>scripts/task_0e52328d.py</code></td>
<td><code>python3 scripts/task_0e52328d.py</code></td>
<td><code>2 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_0e52328d.py.md">task_0e52328d.py.md</a>（<code>docs/scripts/task_0e52328d.py.md</code>）</td>
</tr>
<tr>
<td nowrap>CordCloud 每日签到</td>
<td><code>scripts/task_1007059b.js</code></td>
<td><code>node scripts/task_1007059b.js</code></td>
<td><code>57 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_1007059b.js.md">task_1007059b.js.md</a>（<code>docs/scripts/task_1007059b.js.md</code>）</td>
</tr>
<tr>
<td nowrap>NSSCTF 自动登录签到</td>
<td><code>scripts/task_13284d0d.py</code></td>
<td><code>python3 scripts/task_13284d0d.py</code></td>
<td><code>39 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_13284d0d.py.md">task_13284d0d.py.md</a>（<code>docs/scripts/task_13284d0d.py.md</code>）</td>
</tr>
<tr>
<td nowrap>洛谷签到</td>
<td><code>scripts/task_198bae30.py</code></td>
<td><code>python3 scripts/task_198bae30.py</code></td>
<td><code>0 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_198bae30.py.md">task_198bae30.py.md</a>（<code>docs/scripts/task_198bae30.py.md</code>）</td>
</tr>
<tr>
<td nowrap>OpenLayer每日签到</td>
<td><code>scripts/task_1d90366e.js</code></td>
<td><code>node scripts/task_1d90366e.js</code></td>
<td><code>23 8,20 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_1d90366e.js.md">task_1d90366e.js.md</a>（<code>docs/scripts/task_1d90366e.js.md</code>）</td>
</tr>
<tr>
<td nowrap>联想商城每日签到</td>
<td><code>scripts/task_293255e8.py</code></td>
<td><code>python3 scripts/task_293255e8.py</code></td>
<td><code>22 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_293255e8.py.md">task_293255e8.py.md</a>（<code>docs/scripts/task_293255e8.py.md</code>）</td>
</tr>
<tr>
<td nowrap>eteams 考勤</td>
<td><code>scripts/task_2a146615.py</code></td>
<td><code>python3 scripts/task_2a146615.py</code></td>
<td><code>7 9,18 * * 1-5</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_2a146615.py.md">task_2a146615.py.md</a>（<code>docs/scripts/task_2a146615.py.md</code>）</td>
</tr>
<tr>
<td nowrap>蔚来每日签到</td>
<td><code>scripts/task_2a402fce.py</code></td>
<td><code>python3 scripts/task_2a402fce.py</code></td>
<td><code>38 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_2a402fce.py.md">task_2a402fce.py.md</a>（<code>docs/scripts/task_2a402fce.py.md</code>）</td>
</tr>
<tr>
<td nowrap>NewAPI 自动签到</td>
<td><code>scripts/task_2b8f0895.py</code></td>
<td><code>python3 scripts/task_2b8f0895.py</code></td>
<td><code>55 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_2b8f0895.py.md">task_2b8f0895.py.md</a>（<code>docs/scripts/task_2b8f0895.py.md</code>）</td>
</tr>
<tr>
<td nowrap>HayFrp每日签到</td>
<td><code>scripts/task_2c89474a.js</code></td>
<td><code>node scripts/task_2c89474a.js</code></td>
<td><code>35 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_2c89474a.js.md">task_2c89474a.js.md</a>（<code>docs/scripts/task_2c89474a.js.md</code>）</td>
</tr>
<tr>
<td nowrap>夸克网盘签到</td>
<td><code>scripts/task_352588bd.py</code></td>
<td><code>python3 scripts/task_352588bd.py</code></td>
<td><code>58 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_352588bd.py.md">task_352588bd.py.md</a>（<code>docs/scripts/task_352588bd.py.md</code>）</td>
</tr>
<tr>
<td nowrap>蘑菇钉工学云打卡</td>
<td><code>scripts/task_3827d2e0.js</code></td>
<td><code>node scripts/task_3827d2e0.js</code></td>
<td><code>3 8,18 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_3827d2e0.js.md">task_3827d2e0.js.md</a>（<code>docs/scripts/task_3827d2e0.js.md</code>）</td>
</tr>
<tr>
<td nowrap>雨云签到与安全续费</td>
<td><code>scripts/task_3aae8a25.py</code></td>
<td><code>python3 scripts/task_3aae8a25.py</code></td>
<td><code>47 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_3aae8a25.py.md">task_3aae8a25.py.md</a>（<code>docs/scripts/task_3aae8a25.py.md</code>）</td>
</tr>
<tr>
<td nowrap>表极客每日签到</td>
<td><code>scripts/task_3dbb9600.py</code></td>
<td><code>python3 scripts/task_3dbb9600.py</code></td>
<td><code>28 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_3dbb9600.py.md">task_3dbb9600.py.md</a>（<code>docs/scripts/task_3dbb9600.py.md</code>）</td>
</tr>
<tr>
<td nowrap>赛博鸡蛋中转站签到</td>
<td><code>scripts/task_432db849.js</code></td>
<td><code>node scripts/task_432db849.js</code></td>
<td><code>20 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_432db849.js.md">task_432db849.js.md</a>（<code>docs/scripts/task_432db849.js.md</code>）</td>
</tr>
<tr>
<td nowrap>三国杀社区签到</td>
<td><code>scripts/task_4c362933.js</code></td>
<td><code>node scripts/task_4c362933.js</code></td>
<td><code>4 * * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_4c362933.js.md">task_4c362933.js.md</a>（<code>docs/scripts/task_4c362933.js.md</code>）</td>
</tr>
<tr>
<td nowrap>昆明医科大疫情健康填报</td>
<td><code>scripts/task_4f815667.py</code></td>
<td><code>python3 scripts/task_4f815667.py</code></td>
<td><code>43 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_4f815667.py.md">task_4f815667.py.md</a>（<code>docs/scripts/task_4f815667.py.md</code>）</td>
</tr>
<tr>
<td nowrap>百度知道签到</td>
<td><code>scripts/task_51f65d9b.py</code></td>
<td><code>python3 scripts/task_51f65d9b.py</code></td>
<td><code>30 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_51f65d9b.py.md">task_51f65d9b.py.md</a>（<code>docs/scripts/task_51f65d9b.py.md</code>）</td>
</tr>
<tr>
<td nowrap>阅次元论坛签到</td>
<td><code>scripts/task_5254d901.py</code></td>
<td><code>python3 scripts/task_5254d901.py</code></td>
<td><code>44 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_5254d901.py.md">task_5254d901.py.md</a>（<code>docs/scripts/task_5254d901.py.md</code>）</td>
</tr>
<tr>
<td nowrap>HoYoLAB 多游戏签到</td>
<td><code>scripts/task_54f1f871.py</code></td>
<td><code>python3 scripts/task_54f1f871.py</code></td>
<td><code>35 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_54f1f871.py.md">task_54f1f871.py.md</a>（<code>docs/scripts/task_54f1f871.py.md</code>）</td>
</tr>
<tr>
<td nowrap>OA实习签到</td>
<td><code>scripts/task_62e6cbbd.py</code></td>
<td><code>python3 scripts/task_62e6cbbd.py</code></td>
<td><code>34 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_62e6cbbd.py.md">task_62e6cbbd.py.md</a>（<code>docs/scripts/task_62e6cbbd.py.md</code>）</td>
</tr>
<tr>
<td nowrap>工软校园健康填报</td>
<td><code>scripts/task_64f5e3fd.py</code></td>
<td><code>python3 scripts/task_64f5e3fd.py</code></td>
<td><code>47 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_64f5e3fd.py.md">task_64f5e3fd.py.md</a>（<code>docs/scripts/task_64f5e3fd.py.md</code>）</td>
</tr>
<tr>
<td nowrap>奥波莱大学Moodle作业监控</td>
<td><code>scripts/task_6bed5fef.py</code></td>
<td><code>python3 scripts/task_6bed5fef.py</code></td>
<td><code>*/5 * * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_6bed5fef.py.md">task_6bed5fef.py.md</a>（<code>docs/scripts/task_6bed5fef.py.md</code>）</td>
</tr>
<tr>
<td nowrap>LinkHub 每日签到</td>
<td><code>scripts/task_70123c59.py</code></td>
<td><code>python3 scripts/task_70123c59.py</code></td>
<td><code>54 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_70123c59.py.md">task_70123c59.py.md</a>（<code>docs/scripts/task_70123c59.py.md</code>）</td>
</tr>
<tr>
<td nowrap>hao4k每日签到</td>
<td><code>scripts/task_7a56bf21.py</code></td>
<td><code>python3 scripts/task_7a56bf21.py</code></td>
<td><code>41 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_7a56bf21.py.md">task_7a56bf21.py.md</a>（<code>docs/scripts/task_7a56bf21.py.md</code>）</td>
</tr>
<tr>
<td nowrap>MiniMax Code每日签到</td>
<td><code>scripts/task_7b47bad6.js</code></td>
<td><code>node scripts/task_7b47bad6.js</code></td>
<td><code>27 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_7b47bad6.js.md">task_7b47bad6.js.md</a>（<code>docs/scripts/task_7b47bad6.js.md</code>）</td>
</tr>
<tr>
<td nowrap>班级魔法自动签到</td>
<td><code>scripts/task_7be4b090.py</code></td>
<td><code>python3 scripts/task_7be4b090.py</code></td>
<td><code>44 8 * * 1-5</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_7be4b090.py.md">task_7be4b090.py.md</a>（<code>docs/scripts/task_7be4b090.py.md</code>）</td>
</tr>
<tr>
<td nowrap>AnyRouter 自动签到</td>
<td><code>scripts/task_7d0a3609.py</code></td>
<td><code>python3 scripts/task_7d0a3609.py</code></td>
<td><code>42 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_7d0a3609.py.md">task_7d0a3609.py.md</a>（<code>docs/scripts/task_7d0a3609.py.md</code>）</td>
</tr>
<tr>
<td nowrap>云闪付签到</td>
<td><code>scripts/task_7d46e6b1.js</code></td>
<td><code>node scripts/task_7d46e6b1.js</code></td>
<td><code>59 15 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_7d46e6b1.js.md">task_7d46e6b1.js.md</a>（<code>docs/scripts/task_7d46e6b1.js.md</code>）</td>
</tr>
<tr>
<td nowrap>MiniMax Code 每日签到</td>
<td><code>scripts/task_8282652a.py</code></td>
<td><code>python3 scripts/task_8282652a.py</code></td>
<td><code>1 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_8282652a.py.md">task_8282652a.py.md</a>（<code>docs/scripts/task_8282652a.py.md</code>）</td>
</tr>
<tr>
<td nowrap>草榴社区每日签到</td>
<td><code>scripts/task_845c9306.js</code></td>
<td><code>node scripts/task_845c9306.js</code></td>
<td><code>31 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_845c9306.js.md">task_845c9306.js.md</a>（<code>docs/scripts/task_845c9306.js.md</code>）</td>
</tr>
<tr>
<td nowrap>棕色尘埃2网页商店签到</td>
<td><code>scripts/task_8591af9a.py</code></td>
<td><code>python3 scripts/task_8591af9a.py</code></td>
<td><code>29 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_8591af9a.py.md">task_8591af9a.py.md</a>（<code>docs/scripts/task_8591af9a.py.md</code>）</td>
</tr>
<tr>
<td nowrap>PT站点每日签到</td>
<td><code>scripts/task_874a3b5f.py</code></td>
<td><code>python3 scripts/task_874a3b5f.py</code></td>
<td><code>35 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_874a3b5f.py.md">task_874a3b5f.py.md</a>（<code>docs/scripts/task_874a3b5f.py.md</code>）</td>
</tr>
<tr>
<td nowrap>校趣多健康打卡</td>
<td><code>scripts/task_8f5c26da.py</code></td>
<td><code>python3 scripts/task_8f5c26da.py</code></td>
<td><code>1 6 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_8f5c26da.py.md">task_8f5c26da.py.md</a>（<code>docs/scripts/task_8f5c26da.py.md</code>）</td>
</tr>
<tr>
<td nowrap>昆医大疫情防控填报</td>
<td><code>scripts/task_8f8ad2c5.py</code></td>
<td><code>python3 scripts/task_8f8ad2c5.py</code></td>
<td><code>53 7,15 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_8f8ad2c5.py.md">task_8f8ad2c5.py.md</a>（<code>docs/scripts/task_8f8ad2c5.py.md</code>）</td>
</tr>
<tr>
<td nowrap>百度贴吧关注吧签到</td>
<td><code>scripts/task_98d86c7c.js</code></td>
<td><code>node scripts/task_98d86c7c.js</code></td>
<td><code>48 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_98d86c7c.js.md">task_98d86c7c.js.md</a>（<code>docs/scripts/task_98d86c7c.js.md</code>）</td>
</tr>
<tr>
<td nowrap>MT论坛签到</td>
<td><code>scripts/task_9a14e9eb.py</code></td>
<td><code>python3 scripts/task_9a14e9eb.py</code></td>
<td><code>39 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_9a14e9eb.py.md">task_9a14e9eb.py.md</a>（<code>docs/scripts/task_9a14e9eb.py.md</code>）</td>
</tr>
<tr>
<td nowrap>今日校园问卷</td>
<td><code>scripts/task_9de2360b.py</code></td>
<td><code>python3 scripts/task_9de2360b.py</code></td>
<td><code>36 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_9de2360b.py.md">task_9de2360b.py.md</a>（<code>docs/scripts/task_9de2360b.py.md</code>）</td>
</tr>
<tr>
<td nowrap>FF14石之家签到</td>
<td><code>scripts/task_a4b5c493.py</code></td>
<td><code>python3 scripts/task_a4b5c493.py</code></td>
<td><code>47 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_a4b5c493.py.md">task_a4b5c493.py.md</a>（<code>docs/scripts/task_a4b5c493.py.md</code>）</td>
</tr>
<tr>
<td nowrap>AbyssWorld每日签到</td>
<td><code>scripts/task_ad4c4f3a.js</code></td>
<td><code>node scripts/task_ad4c4f3a.js</code></td>
<td><code>39 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_ad4c4f3a.js.md">task_ad4c4f3a.js.md</a>（<code>docs/scripts/task_ad4c4f3a.js.md</code>）</td>
</tr>
<tr>
<td nowrap>米游社原神自动签到</td>
<td><code>scripts/task_b59e3196.py</code></td>
<td><code>python3 scripts/task_b59e3196.py</code></td>
<td><code>56 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_b59e3196.py.md">task_b59e3196.py.md</a>（<code>docs/scripts/task_b59e3196.py.md</code>）</td>
</tr>
<tr>
<td nowrap>TJUPT每日签到</td>
<td><code>scripts/task_b80894cb.py</code></td>
<td><code>python3 scripts/task_b80894cb.py</code></td>
<td><code>13 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_b80894cb.py.md">task_b80894cb.py.md</a>（<code>docs/scripts/task_b80894cb.py.md</code>）</td>
</tr>
<tr>
<td nowrap>今日校园辅导员签到</td>
<td><code>scripts/task_c04cea4d.py</code></td>
<td><code>python3 scripts/task_c04cea4d.py</code></td>
<td><code>0 21 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_c04cea4d.py.md">task_c04cea4d.py.md</a>（<code>docs/scripts/task_c04cea4d.py.md</code>）</td>
</tr>
<tr>
<td nowrap>掘金签到与可选抽奖</td>
<td><code>scripts/task_c2801fee.py</code></td>
<td><code>python3 scripts/task_c2801fee.py</code></td>
<td><code>40 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_c2801fee.py.md">task_c2801fee.py.md</a>（<code>docs/scripts/task_c2801fee.py.md</code>）</td>
</tr>
<tr>
<td nowrap>New API 多站点每日签到</td>
<td><code>scripts/task_c8d41d25.py</code></td>
<td><code>python3 scripts/task_c8d41d25.py</code></td>
<td><code>23 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_c8d41d25.py.md">task_c8d41d25.py.md</a>（<code>docs/scripts/task_c8d41d25.py.md</code>）</td>
</tr>
<tr>
<td nowrap>又拍云签到与每日任务</td>
<td><code>scripts/task_d09de588.py</code></td>
<td><code>python3 scripts/task_d09de588.py</code></td>
<td><code>45 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_d09de588.py.md">task_d09de588.py.md</a>（<code>docs/scripts/task_d09de588.py.md</code>）</td>
</tr>
<tr>
<td nowrap>爱桌游每日签到</td>
<td><code>scripts/task_d530fa58.py</code></td>
<td><code>python3 scripts/task_d530fa58.py</code></td>
<td><code>0 5 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_d530fa58.py.md">task_d530fa58.py.md</a>（<code>docs/scripts/task_d530fa58.py.md</code>）</td>
</tr>
<tr>
<td nowrap>今日校园东北大学秦皇岛分校签到</td>
<td><code>scripts/task_d941771d.py</code></td>
<td><code>python3 scripts/task_d941771d.py</code></td>
<td><code>47 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_d941771d.py.md">task_d941771d.py.md</a>（<code>docs/scripts/task_d941771d.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Cafe123 每日签到</td>
<td><code>scripts/task_dd37430b.js</code></td>
<td><code>node scripts/task_dd37430b.js</code></td>
<td><code>30 11 14 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_dd37430b.js.md">task_dd37430b.js.md</a>（<code>docs/scripts/task_dd37430b.js.md</code>）</td>
</tr>
<tr>
<td nowrap>93海山云论坛签到</td>
<td><code>scripts/task_df720629.py</code></td>
<td><code>python3 scripts/task_df720629.py</code></td>
<td><code>34 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_df720629.py.md">task_df720629.py.md</a>（<code>docs/scripts/task_df720629.py.md</code>）</td>
</tr>
<tr>
<td nowrap>hao4k每日签到</td>
<td><code>scripts/task_e5c5d07b.py</code></td>
<td><code>python3 scripts/task_e5c5d07b.py</code></td>
<td><code>55 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_e5c5d07b.py.md">task_e5c5d07b.py.md</a>（<code>docs/scripts/task_e5c5d07b.py.md</code>）</td>
</tr>
<tr>
<td nowrap>王者营地每日签到</td>
<td><code>scripts/task_e7937ed1.js</code></td>
<td><code>node scripts/task_e7937ed1.js</code></td>
<td><code>59 15 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_e7937ed1.js.md">task_e7937ed1.js.md</a>（<code>docs/scripts/task_e7937ed1.js.md</code>）</td>
</tr>
<tr>
<td nowrap>FZQOJ每日签到</td>
<td><code>scripts/task_ed4d6d4d.py</code></td>
<td><code>python3 scripts/task_ed4d6d4d.py</code></td>
<td><code>53 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_ed4d6d4d.py.md">task_ed4d6d4d.py.md</a>（<code>docs/scripts/task_ed4d6d4d.py.md</code>）</td>
</tr>
<tr>
<td nowrap>AI 积分签到</td>
<td><code>scripts/task_ed929736.py</code></td>
<td><code>python3 scripts/task_ed929736.py</code></td>
<td><code>25 8,11,14,17,20,23 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_ed929736.py.md">task_ed929736.py.md</a>（<code>docs/scripts/task_ed929736.py.md</code>）</td>
</tr>
<tr>
<td nowrap>昆明医科大学健康登记</td>
<td><code>scripts/task_eddc6997.py</code></td>
<td><code>python3 scripts/task_eddc6997.py</code></td>
<td><code>49 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_eddc6997.py.md">task_eddc6997.py.md</a>（<code>docs/scripts/task_eddc6997.py.md</code>）</td>
</tr>
<tr>
<td nowrap>M-SEC 每日签到</td>
<td><code>scripts/task_f37fb5e9.py</code></td>
<td><code>python3 scripts/task_f37fb5e9.py</code></td>
<td><code>6 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_f37fb5e9.py.md">task_f37fb5e9.py.md</a>（<code>docs/scripts/task_f37fb5e9.py.md</code>）</td>
</tr>
<tr>
<td nowrap>网易云音乐人签到</td>
<td><code>scripts/task_f7e4fa18.py</code></td>
<td><code>python3 scripts/task_f7e4fa18.py</code></td>
<td><code>21 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_f7e4fa18.py.md">task_f7e4fa18.py.md</a>（<code>docs/scripts/task_f7e4fa18.py.md</code>）</td>
</tr>
<tr>
<td nowrap>重庆工程职院顶岗实习</td>
<td><code>scripts/task_f8f6237c.py</code></td>
<td><code>python3 scripts/task_f8f6237c.py</code></td>
<td><code>49 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_f8f6237c.py.md">task_f8f6237c.py.md</a>（<code>docs/scripts/task_f8f6237c.py.md</code>）</td>
</tr>
<tr>
<td nowrap>起点阅读 App 签到</td>
<td><code>scripts/task_fbfb17a0.py</code></td>
<td><code>python3 scripts/task_fbfb17a0.py</code></td>
<td><code>4 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_fbfb17a0.py.md">task_fbfb17a0.py.md</a>（<code>docs/scripts/task_fbfb17a0.py.md</code>）</td>
</tr>
<tr>
<td nowrap>易班打卡</td>
<td><code>scripts/task_ff3e1720.py</code></td>
<td><code>python3 scripts/task_ff3e1720.py</code></td>
<td><code>29 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_ff3e1720.py.md">task_ff3e1720.py.md</a>（<code>docs/scripts/task_ff3e1720.py.md</code>）</td>
</tr>
<tr>
<td nowrap>安徽工业大学晚寝考勤</td>
<td><code>scripts/task_ffb00b6d.py</code></td>
<td><code>python3 scripts/task_ffb00b6d.py</code></td>
<td><code>26 21 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/task_ffb00b6d.py.md">task_ffb00b6d.py.md</a>（<code>docs/scripts/task_ffb00b6d.py.md</code>）</td>
</tr>
<tr>
<td nowrap>塔斯汀每日签到</td>
<td><code>scripts/tastin_checkin.py</code></td>
<td><code>python3 scripts/tastin_checkin.py</code></td>
<td><code>4 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/tastin_checkin.py.md">tastin_checkin.py.md</a>（<code>docs/scripts/tastin_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>塔斯汀每日签到</td>
<td><code>scripts/tastin_sign.py</code></td>
<td><code>python3 scripts/tastin_sign.py</code></td>
<td><code>40 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/tastin_sign.py.md">tastin_sign.py.md</a>（<code>docs/scripts/tastin_sign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>星辰超级智能体签到</td>
<td><code>scripts/teleagent_checkin.py</code></td>
<td><code>python3 scripts/teleagent_checkin.py</code></td>
<td><code>12 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/teleagent_checkin.py.md">teleagent_checkin.py.md</a>（<code>docs/scripts/teleagent_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>TeleAgent 每日登录奖励</td>
<td><code>scripts/teleagent_daily.py</code></td>
<td><code>python3 scripts/teleagent_daily.py</code></td>
<td><code>53 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/teleagent_daily.py.md">teleagent_daily.py.md</a>（<code>docs/scripts/teleagent_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Telegram每日Bot签到</td>
<td><code>scripts/telegram_daily_checkin.py</code></td>
<td><code>python3 scripts/telegram_daily_checkin.py</code></td>
<td><code>33 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/telegram_daily_checkin.py.md">telegram_daily_checkin.py.md</a>（<code>docs/scripts/telegram_daily_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>腾讯视频签到</td>
<td><code>scripts/tencent_video_checkin.py</code></td>
<td><code>python3 scripts/tencent_video_checkin.py</code></td>
<td><code>11 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/tencent_video_checkin.py.md">tencent_video_checkin.py.md</a>（<code>docs/scripts/tencent_video_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>百度贴吧签到</td>
<td><code>scripts/tieba_checkin.py</code></td>
<td><code>python3 scripts/tieba_checkin.py</code></td>
<td><code>52 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/tieba_checkin.py.md">tieba_checkin.py.md</a>（<code>docs/scripts/tieba_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>塔吉多每日任务</td>
<td><code>scripts/tjd_daily.py</code></td>
<td><code>python3 scripts/tjd_daily.py</code></td>
<td><code>24 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/tjd_daily.py.md">tjd_daily.py.md</a>（<code>docs/scripts/tjd_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>同程旅行签到</td>
<td><code>scripts/tongcheng_trip.js</code></td>
<td><code>node scripts/tongcheng_trip.js</code></td>
<td><code>5 12 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/tongcheng_trip.js.md">tongcheng_trip.js.md</a>（<code>docs/scripts/tongcheng_trip.js.md</code>）</td>
</tr>
<tr>
<td nowrap>东方 Portal 每日签到</td>
<td><code>scripts/touhouhelper.py</code></td>
<td><code>python3 scripts/touhouhelper.py</code></td>
<td><code>50 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/touhouhelper.py.md">touhouhelper.py.md</a>（<code>docs/scripts/touhouhelper.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Trae 每日签到与积分查询</td>
<td><code>scripts/trae_checkin.py</code></td>
<td><code>python3 scripts/trae_checkin.py</code></td>
<td><code>7,23,37 * * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/trae_checkin.py.md">trae_checkin.py.md</a>（<code>docs/scripts/trae_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Trustoken 每日签到与奖励</td>
<td><code>scripts/trustoken_daily.py</code></td>
<td><code>python3 scripts/trustoken_daily.py</code></td>
<td><code>10 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/trustoken_daily.py.md">trustoken_daily.py.md</a>（<code>docs/scripts/trustoken_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>塔斯汀汉堡签到</td>
<td><code>scripts/tsthb_checkin.py</code></td>
<td><code>python3 scripts/tsthb_checkin.py</code></td>
<td><code>19 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/tsthb_checkin.py.md">tsthb_checkin.py.md</a>（<code>docs/scripts/tsthb_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>ViewTurbo 每日签到</td>
<td><code>scripts/turbo.py</code></td>
<td><code>python3 scripts/turbo.py</code></td>
<td><code>10 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/turbo.py.md">turbo.py.md</a>（<code>docs/scripts/turbo.py.md</code>）</td>
</tr>
<tr>
<td nowrap>天翼云盘签到</td>
<td><code>scripts/ty_netdisk_checkin.py</code></td>
<td><code>python3 scripts/ty_netdisk_checkin.py</code></td>
<td><code>6 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ty_netdisk_checkin.py.md">ty_netdisk_checkin.py.md</a>（<code>docs/scripts/ty_netdisk_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>V次元论坛签到</td>
<td><code>scripts/tybbs.py</code></td>
<td><code>python3 scripts/tybbs.py</code></td>
<td><code>30 6 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/tybbs.py.md">tybbs.py.md</a>（<code>docs/scripts/tybbs.py.md</code>）</td>
</tr>
<tr>
<td nowrap>统一茄皇集市抽奖</td>
<td><code>scripts/tyqhdraw.py</code></td>
<td><code>python3 scripts/tyqhdraw.py</code></td>
<td><code>0 0 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/tyqhdraw.py.md">tyqhdraw.py.md</a>（<code>docs/scripts/tyqhdraw.py.md</code>）</td>
</tr>
<tr>
<td nowrap>绿联社区自动回复</td>
<td><code>scripts/ugreen_auto_reply.py</code></td>
<td><code>python3 scripts/ugreen_auto_reply.py</code></td>
<td><code>2 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ugreen_auto_reply.py.md">ugreen_auto_reply.py.md</a>（<code>docs/scripts/ugreen_auto_reply.py.md</code>）</td>
</tr>
<tr>
<td nowrap>赛马娘官网每日签到</td>
<td><code>scripts/uma.py</code></td>
<td><code>python3 scripts/uma.py</code></td>
<td><code>8 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/uma.py.md">uma.py.md</a>（<code>docs/scripts/uma.py.md</code>）</td>
</tr>
<tr>
<td nowrap>掌瓦每日商店推送</td>
<td><code>scripts/valorantstore.py</code></td>
<td><code>python3 scripts/valorantstore.py</code></td>
<td><code>10 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/valorantstore.py.md">valorantstore.py.md</a>（<code>docs/scripts/valorantstore.py.md</code>）</td>
</tr>
<tr>
<td nowrap>维咔VikACG签到</td>
<td><code>scripts/vikacg_checkin.py</code></td>
<td><code>python3 scripts/vikacg_checkin.py</code></td>
<td><code>59 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/vikacg_checkin.py.md">vikacg_checkin.py.md</a>（<code>docs/scripts/vikacg_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Vortexa 免费主机检查与领取</td>
<td><code>scripts/vortexa_free_claim.js</code></td>
<td><code>node scripts/vortexa_free_claim.js</code></td>
<td><code>1,11,21,31,41,51 * * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/vortexa_free_claim.js.md">vortexa_free_claim.js.md</a>（<code>docs/scripts/vortexa_free_claim.js.md</code>）</td>
</tr>
<tr>
<td nowrap>万达电影签到与能量查询</td>
<td><code>scripts/wanda.js</code></td>
<td><code>node scripts/wanda.js</code></td>
<td><code>52 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/wanda.js.md">wanda.js.md</a>（<code>docs/scripts/wanda.js.md</code>）</td>
</tr>
<tr>
<td nowrap>望潮阅读有礼</td>
<td><code>scripts/wangchao.py</code></td>
<td><code>python3 scripts/wangchao.py</code></td>
<td><code>11 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/wangchao.py.md">wangchao.py.md</a>（<code>docs/scripts/wangchao.py.md</code>）</td>
</tr>
<tr>
<td nowrap>微博超话关注批量签到</td>
<td><code>scripts/wb.py</code></td>
<td><code>python3 scripts/wb.py</code></td>
<td><code>20 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/wb.py.md">wb.py.md</a>（<code>docs/scripts/wb.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Web3Go每日签到</td>
<td><code>scripts/web3go.js</code></td>
<td><code>node scripts/web3go.js</code></td>
<td><code>48 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/web3go.js.md">web3go.js.md</a>（<code>docs/scripts/web3go.js.md</code>）</td>
</tr>
<tr>
<td nowrap>CC98 WebVPN 每日签到</td>
<td><code>scripts/webvpn_fixed_api.py</code></td>
<td><code>python3 scripts/webvpn_fixed_api.py</code></td>
<td><code>12 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/webvpn_fixed_api.py.md">webvpn_fixed_api.py.md</a>（<code>docs/scripts/webvpn_fixed_api.py.md</code>）</td>
</tr>
<tr>
<td nowrap>微博超话网页签到评论</td>
<td><code>scripts/weibo_checkin.py</code></td>
<td><code>python3 scripts/weibo_checkin.py</code></td>
<td><code>28 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/weibo_checkin.py.md">weibo_checkin.py.md</a>（<code>docs/scripts/weibo_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>微博超话签到</td>
<td><code>scripts/weibo_sign.py</code></td>
<td><code>python3 scripts/weibo_sign.py</code></td>
<td><code>51 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/weibo_sign.py.md">weibo_sign.py.md</a>（<code>docs/scripts/weibo_sign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>蔚来APP每日签到</td>
<td><code>scripts/weilai_auto_checkin.js</code></td>
<td><code>node scripts/weilai_auto_checkin.js</code></td>
<td><code>8 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/weilai_auto_checkin.js.md">weilai_auto_checkin.js.md</a>（<code>docs/scripts/weilai_auto_checkin.js.md</code>）</td>
</tr>
<tr>
<td nowrap>华润通文体未来荟签到</td>
<td><code>scripts/wentiweilaihui.py</code></td>
<td><code>python3 scripts/wentiweilaihui.py</code></td>
<td><code>31 1 1 1 1</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/wentiweilaihui.py.md">wentiweilaihui.py.md</a>（<code>docs/scripts/wentiweilaihui.py.md</code>）</td>
</tr>
<tr>
<td nowrap>网际快车每日签到</td>
<td><code>scripts/wjkc.js</code></td>
<td><code>node scripts/wjkc.js</code></td>
<td><code>4 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/wjkc.js.md">wjkc.js.md</a>（<code>docs/scripts/wjkc.js.md</code>）</td>
</tr>
<tr>
<td nowrap>万能福利吧每日签到</td>
<td><code>scripts/wnflb.js</code></td>
<td><code>node scripts/wnflb.js</code></td>
<td><code>0 45 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/wnflb.js.md">wnflb.js.md</a>（<code>docs/scripts/wnflb.js.md</code>）</td>
</tr>
<tr>
<td nowrap>WorkBuddy签到</td>
<td><code>scripts/workbuddy.py</code></td>
<td><code>python3 scripts/workbuddy.py</code></td>
<td><code>45 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/workbuddy.py.md">workbuddy.py.md</a>（<code>docs/scripts/workbuddy.py.md</code>）</td>
</tr>
<tr>
<td nowrap>WorkBuddy 国内版日常维护</td>
<td><code>scripts/workbuddy_daily.py</code></td>
<td><code>python3 scripts/workbuddy_daily.py</code></td>
<td><code>59 7,12 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/workbuddy_daily.py.md">workbuddy_daily.py.md</a>（<code>docs/scripts/workbuddy_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>科研通 AbleSci 每日签到</td>
<td><code>scripts/worker.js</code></td>
<td><code>node scripts/worker.js</code></td>
<td><code>9 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/worker.js.md">worker.js.md</a>（<code>docs/scripts/worker.js.md</code>）</td>
</tr>
<tr>
<td nowrap>AI打卡机四平台签到</td>
<td><code>scripts/wps_airscript.js</code></td>
<td><code>node scripts/wps_airscript.js</code></td>
<td><code>31 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/wps_airscript.js.md">wps_airscript.js.md</a>（<code>docs/scripts/wps_airscript.js.md</code>）</td>
</tr>
<tr>
<td nowrap>WPS打卡活动信息</td>
<td><code>scripts/wps_clock_in.py</code></td>
<td><code>python3 scripts/wps_clock_in.py</code></td>
<td><code>43 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/wps_clock_in.py.md">wps_clock_in.py.md</a>（<code>docs/scripts/wps_clock_in.py.md</code>）</td>
</tr>
<tr>
<td nowrap>WPS 灵犀每日签到</td>
<td><code>scripts/wpslingxi_daily.py</code></td>
<td><code>python3 scripts/wpslingxi_daily.py</code></td>
<td><code>19 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/wpslingxi_daily.py.md">wpslingxi_daily.py.md</a>（<code>docs/scripts/wpslingxi_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>网易云游戏自动签到</td>
<td><code>scripts/wyycg.py</code></td>
<td><code>python3 scripts/wyycg.py</code></td>
<td><code>42 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/wyycg.py.md">wyycg.py.md</a>（<code>docs/scripts/wyycg.py.md</code>）</td>
</tr>
<tr>
<td nowrap>芯幻签到</td>
<td><code>scripts/xhcyv_checkin.py</code></td>
<td><code>python3 scripts/xhcyv_checkin.py</code></td>
<td><code>5 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/xhcyv_checkin.py.md">xhcyv_checkin.py.md</a>（<code>docs/scripts/xhcyv_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>小米VIP会员签到</td>
<td><code>scripts/xiaomi_sign.py</code></td>
<td><code>python3 scripts/xiaomi_sign.py</code></td>
<td><code>29 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/xiaomi_sign.py.md">xiaomi_sign.py.md</a>（<code>docs/scripts/xiaomi_sign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>星驰每日签到</td>
<td><code>scripts/xingchi_daily.py</code></td>
<td><code>python3 scripts/xingchi_daily.py</code></td>
<td><code>18 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/xingchi_daily.py.md">xingchi_daily.py.md</a>（<code>docs/scripts/xingchi_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>喜马拉雅每日签到</td>
<td><code>scripts/xmly.js</code></td>
<td><code>node scripts/xmly.js</code></td>
<td><code>10 0 12 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/xmly.js.md">xmly.js.md</a>（<code>docs/scripts/xmly.js.md</code>）</td>
</tr>
<tr>
<td nowrap>新南方职培学院签到</td>
<td><code>scripts/xnfedu_checkin.py</code></td>
<td><code>python3 scripts/xnfedu_checkin.py</code></td>
<td><code>13 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/xnfedu_checkin.py.md">xnfedu_checkin.py.md</a>（<code>docs/scripts/xnfedu_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>司机社签到</td>
<td><code>scripts/xsijishe_checkin.py</code></td>
<td><code>python3 scripts/xsijishe_checkin.py</code></td>
<td><code>49 9,20 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/xsijishe_checkin.py.md">xsijishe_checkin.py.md</a>（<code>docs/scripts/xsijishe_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>学姐吧每日签到</td>
<td><code>scripts/xuejieba.js</code></td>
<td><code>node scripts/xuejieba.js</code></td>
<td><code>0 50 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/xuejieba.js.md">xuejieba.js.md</a>（<code>docs/scripts/xuejieba.js.md</code>）</td>
</tr>
<tr>
<td nowrap>吉利汽车签到</td>
<td><code>scripts/xuyan0213_script_geely.js</code></td>
<td><code>node scripts/xuyan0213_script_geely.js</code></td>
<td><code>28 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/xuyan0213_script_geely.js.md">xuyan0213_script_geely.js.md</a>（<code>docs/scripts/xuyan0213_script_geely.js.md</code>）</td>
</tr>
<tr>
<td nowrap>YBT签到</td>
<td><code>scripts/ybt_sign.js</code></td>
<td><code>node scripts/ybt_sign.js</code></td>
<td><code>55 1 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/ybt_sign.js.md">ybt_sign.js.md</a>（<code>docs/scripts/ybt_sign.js.md</code>）</td>
</tr>
<tr>
<td nowrap>益禾堂手机点单</td>
<td><code>scripts/yht.py</code></td>
<td><code>python3 scripts/yht.py</code></td>
<td><code>27 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/yht.py.md">yht.py.md</a>（<code>docs/scripts/yht.py.md</code>）</td>
</tr>
<tr>
<td nowrap>羿文教育积分签到</td>
<td><code>scripts/yiwenjiaoyu.py</code></td>
<td><code>python3 scripts/yiwenjiaoyu.py</code></td>
<td><code>52 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/yiwenjiaoyu.py.md">yiwenjiaoyu.py.md</a>（<code>docs/scripts/yiwenjiaoyu.py.md</code>）</td>
</tr>
<tr>
<td nowrap>有道云笔记每日空间奖励</td>
<td><code>scripts/youdao.py</code></td>
<td><code>python3 scripts/youdao.py</code></td>
<td><code>55 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/youdao.py.md">youdao.py.md</a>（<code>docs/scripts/youdao.py.md</code>）</td>
</tr>
<tr>
<td nowrap>有道云笔记签到</td>
<td><code>scripts/youdaonote.py</code></td>
<td><code>python3 scripts/youdaonote.py</code></td>
<td><code>50 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/youdaonote.py.md">youdaonote.py.md</a>（<code>docs/scripts/youdaonote.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Yurifans 每日签到</td>
<td><code>scripts/yurifans.py</code></td>
<td><code>python3 scripts/yurifans.py</code></td>
<td><code>32 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/yurifans.py.md">yurifans.py.md</a>（<code>docs/scripts/yurifans.py.md</code>）</td>
</tr>
<tr>
<td nowrap>多看阅读</td>
<td><code>scripts/yuxian158_check_duokan.py</code></td>
<td><code>python3 scripts/yuxian158_check_duokan.py</code></td>
<td><code>28 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/yuxian158_check_duokan.py.md">yuxian158_check_duokan.py.md</a>（<code>docs/scripts/yuxian158_check_duokan.py.md</code>）</td>
</tr>
<tr>
<td nowrap>阴阳师绘卷时间获取</td>
<td><code>scripts/yyshuijuantime.py</code></td>
<td><code>python3 scripts/yyshuijuantime.py</code></td>
<td><code>39 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/yyshuijuantime.py.md">yyshuijuantime.py.md</a>（<code>docs/scripts/yyshuijuantime.py.md</code>）</td>
</tr>
<tr>
<td nowrap>ZCode 国内版领套餐</td>
<td><code>scripts/zcode_cn_daily.py</code></td>
<td><code>python3 scripts/zcode_cn_daily.py</code></td>
<td><code>1 9 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/zcode_cn_daily.py.md">zcode_cn_daily.py.md</a>（<code>docs/scripts/zcode_cn_daily.py.md</code>）</td>
</tr>
<tr>
<td nowrap>极核ZEEHO每日签到</td>
<td><code>scripts/zeeho_signin.py</code></td>
<td><code>python3 scripts/zeeho_signin.py</code></td>
<td><code>32 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/zeeho_signin.py.md">zeeho_signin.py.md</a>（<code>docs/scripts/zeeho_signin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>极氪每日签到与奖励领取</td>
<td><code>scripts/zeekr_egern.js</code></td>
<td><code>node scripts/zeekr_egern.js</code></td>
<td><code>14 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/zeekr_egern.js.md">zeekr_egern.js.md</a>（<code>docs/scripts/zeekr_egern.js.md</code>）</td>
</tr>
<tr>
<td nowrap>zhcommerce每日签到</td>
<td><code>scripts/zhcommerce_signin.py</code></td>
<td><code>python3 scripts/zhcommerce_signin.py</code></td>
<td><code>45 7 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/zhcommerce_signin.py.md">zhcommerce_signin.py.md</a>（<code>docs/scripts/zhcommerce_signin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>Zippo会员中心</td>
<td><code>scripts/zippo.py</code></td>
<td><code>python3 scripts/zippo.py</code></td>
<td><code>56 0 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/zippo.py.md">zippo.py.md</a>（<code>docs/scripts/zippo.py.md</code>）</td>
</tr>
<tr>
<td nowrap>知末签到</td>
<td><code>scripts/znzmo.js</code></td>
<td><code>node scripts/znzmo.js</code></td>
<td><code>0 55 11 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/znzmo.js.md">znzmo.js.md</a>（<code>docs/scripts/znzmo.js.md</code>）</td>
</tr>
<tr>
<td nowrap>Zodgame签到与广告任务</td>
<td><code>scripts/zodgame_test.py</code></td>
<td><code>python3 scripts/zodgame_test.py</code></td>
<td><code>35 2 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/zodgame_test.py.md">zodgame_test.py.md</a>（<code>docs/scripts/zodgame_test.py.md</code>）</td>
</tr>
<tr>
<td nowrap>STC国芯论坛签到</td>
<td><code>scripts/zqlj_sign.py</code></td>
<td><code>python3 scripts/zqlj_sign.py</code></td>
<td><code>36 8 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/zqlj_sign.py.md">zqlj_sign.py.md</a>（<code>docs/scripts/zqlj_sign.py.md</code>）</td>
</tr>
<tr>
<td nowrap>掌上飞车签到与商城</td>
<td><code>scripts/zsfc.js</code></td>
<td><code>node scripts/zsfc.js</code></td>
<td><code>51 0,21 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/zsfc.js.md">zsfc.js.md</a>（<code>docs/scripts/zsfc.js.md</code>）</td>
</tr>
<tr>
<td nowrap>智行火车每日签到与积分查询</td>
<td><code>scripts/zxhc.js</code></td>
<td><code>node scripts/zxhc.js</code></td>
<td><code>24 10 * * *</code></td>
<td nowrap>待检查</td>
<td><a href="../scripts/zxhc.js.md">zxhc.js.md</a>（<code>docs/scripts/zxhc.js.md</code>）</td>
</tr>
</tbody>
</table>
