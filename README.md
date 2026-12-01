# shaco-checkin

通用签到类青龙脚本发布仓库。脚本经来源、许可证和基础检查后自动发布；真实账号人工核验后标记为已检查或上架。公开说明与本地「脚本管理」使用同一套状态：`上架` / `已检查` / `待检查`。

当前公开脚本 **465** 个：上架 **4** · 已检查 **2** · 待检查 **459**。

本页保留上架/已检查全表与待检查预览；全部脚本请用 [脚本目录索引](docs/catalog/README.md)（字母 / 分类）浏览，详单在 [`docs/scripts/`](docs/scripts/)。
待检查脚本尚未验证真实账号业务，基础核验通过不代表业务成功。

## 脚本状态总览

| 管理状态 | 数量 | 含义 |
| --- | --- | --- |
| 上架 | 4 | 维护者确认保留的当前版本 |
| 已检查 | 2 | 必填参数齐备且已有当前版本本地运行记录，尚未点击上架 |
| 待检查 | 459 | 已发布，但尚未完成当前版本的参数配置与本地运行核验 |

### 上架脚本

<table>
<thead>
<tr>
<th nowrap>任务名称</th>
<th>脚本</th>
<th>青龙命令</th>
<th nowrap>建议 Cron</th>
<th nowrap>管理状态</th>
<th>详单</th>
</tr>
</thead>
<tbody>
<tr>
<td nowrap>春风动力签到</td>
<td><code>scripts/cfmoto_checkin.py</code></td>
<td><code>task scripts/cfmoto_checkin.py</code></td>
<td nowrap>5 0 * * *</td>
<td nowrap>上架</td>
<td><a href="docs/scripts/cfmoto_checkin.py.md">cfmoto_checkin.py.md</a>（<code>docs/scripts/cfmoto_checkin.py.md</code>）</td>
</tr>
<tr>
<td nowrap>快手奖励任务</td>
<td><code>scripts/kuaishou_reward_status.py</code></td>
<td><code>python3 scripts/kuaishou_reward_status.py</code></td>
<td nowrap>22 8,14,20 * * *</td>
<td nowrap>上架</td>
<td><a href="docs/scripts/kuaishou_reward_status.py.md">kuaishou_reward_status.py.md</a>（<code>docs/scripts/kuaishou_reward_status.py.md</code>）</td>
</tr>
<tr>
<td nowrap>摩托范每日签到</td>
<td><code>scripts/sudojia_moto.js</code></td>
<td><code>node scripts/sudojia_moto.js</code></td>
<td nowrap>26 0 * * *</td>
<td nowrap>上架</td>
<td><a href="docs/scripts/sudojia_moto.js.md">sudojia_moto.js.md</a>（<code>docs/scripts/sudojia_moto.js.md</code>）</td>
</tr>
<tr>
<td nowrap>百度贴吧每日签到</td>
<td><code>scripts/task_98d86c7c.js</code></td>
<td><code>node scripts/task_98d86c7c.js</code></td>
<td nowrap>48 10 * * *</td>
<td nowrap>上架</td>
<td><a href="docs/scripts/task_98d86c7c.js.md">task_98d86c7c.js.md</a>（<code>docs/scripts/task_98d86c7c.js.md</code>）</td>
</tr>
</tbody>
</table>

### 已检查脚本

<table>
<thead>
<tr>
<th nowrap>任务名称</th>
<th>脚本</th>
<th>青龙命令</th>
<th nowrap>建议 Cron</th>
<th nowrap>管理状态</th>
<th>详单</th>
</tr>
</thead>
<tbody>
<tr>
<td nowrap>百度网盘签到</td>
<td><code>scripts/checkin_baiduwp.py</code></td>
<td><code>python3 scripts/checkin_baiduwp.py</code></td>
<td nowrap>1 11 * * *</td>
<td nowrap>已检查</td>
<td><a href="docs/scripts/checkin_baiduwp.py.md">checkin_baiduwp.py.md</a>（<code>docs/scripts/checkin_baiduwp.py.md</code>）</td>
</tr>
<tr>
<td nowrap>什么值得买签到</td>
<td><code>scripts/smzdm_checkin.js</code></td>
<td><code>node scripts/smzdm_checkin.js</code></td>
<td nowrap>15 1 * * *</td>
<td nowrap>已检查</td>
<td><a href="docs/scripts/smzdm_checkin.js.md">smzdm_checkin.js.md</a>（<code>docs/scripts/smzdm_checkin.js.md</code>）</td>
</tr>
</tbody>
</table>

### 待检查脚本

以下脚本可订阅，但维护者尚未完成人工核验；使用前请自行确认参数与风险。本页仅预览前 8 条。

<table>
<thead>
<tr>
<th nowrap>任务名称</th>
<th>脚本</th>
<th>青龙命令</th>
<th nowrap>建议 Cron</th>
<th nowrap>管理状态</th>
<th>详单</th>
</tr>
</thead>
<tbody>
<tr>
<td nowrap>中国电信签到与金币查询</td>
<td><code>scripts/10000.js</code></td>
<td><code>node scripts/10000.js</code></td>
<td nowrap>10 10 * * *</td>
<td nowrap>待检查</td>
<td><a href="docs/scripts/10000.js.md">10000.js.md</a>（<code>docs/scripts/10000.js.md</code>）</td>
</tr>
<tr>
<td nowrap>139云盘云朵任务</td>
<td><code>scripts/139_yunduo.py</code></td>
<td><code>python3 scripts/139_yunduo.py</code></td>
<td nowrap>11 0 * * *</td>
<td nowrap>待检查</td>
<td><a href="docs/scripts/139_yunduo.py.md">139_yunduo.py.md</a>（<code>docs/scripts/139_yunduo.py.md</code>）</td>
</tr>
<tr>
<td nowrap>天翼云盘每日签到及抽奖</td>
<td><code>scripts/189.py</code></td>
<td><code>python3 scripts/189.py</code></td>
<td nowrap>44 10 * * *</td>
<td nowrap>待检查</td>
<td><a href="docs/scripts/189.py.md">189.py.md</a>（<code>docs/scripts/189.py.md</code>）</td>
</tr>
<tr>
<td nowrap>2cycdx自动签到</td>
<td><code>scripts/2cycdx.py</code></td>
<td><code>python3 scripts/2cycdx.py</code></td>
<td nowrap>45 0 * * *</td>
<td nowrap>待检查</td>
<td><a href="docs/scripts/2cycdx.py.md">2cycdx.py.md</a>（<code>docs/scripts/2cycdx.py.md</code>）</td>
</tr>
<tr>
<td nowrap>51CTO博客每日签到</td>
<td><code>scripts/51cto_sign.js</code></td>
<td><code>node scripts/51cto_sign.js</code></td>
<td nowrap>17 2 * * *</td>
<td nowrap>待检查</td>
<td><a href="docs/scripts/51cto_sign.js.md">51cto_sign.js.md</a>（<code>docs/scripts/51cto_sign.js.md</code>）</td>
</tr>
<tr>
<td nowrap>吾爱破解每日签到</td>
<td><code>scripts/52pojie.js</code></td>
<td><code>node scripts/52pojie.js</code></td>
<td nowrap>8 0 * * *</td>
<td nowrap>待检查</td>
<td><a href="docs/scripts/52pojie.js.md">52pojie.js.md</a>（<code>docs/scripts/52pojie.js.md</code>）</td>
</tr>
<tr>
<td nowrap>吾爱破解每日签到</td>
<td><code>scripts/52pojie.py</code></td>
<td><code>python3 scripts/52pojie.py</code></td>
<td nowrap>25 6 * * *</td>
<td nowrap>待检查</td>
<td><a href="docs/scripts/52pojie.py.md">52pojie.py.md</a>（<code>docs/scripts/52pojie.py.md</code>）</td>
</tr>
<tr>
<td nowrap>55188论坛签到</td>
<td><code>scripts/55188auto.py</code></td>
<td><code>python3 scripts/55188auto.py</code></td>
<td nowrap>27 8 * * *</td>
<td nowrap>待检查</td>
<td><a href="docs/scripts/55188auto.py.md">55188auto.py.md</a>（<code>docs/scripts/55188auto.py.md</code>）</td>
</tr>
</tbody>
</table>

其余 **451** 个待检查脚本请打开 [脚本目录索引](docs/catalog/README.md)，按字母或分类查看全部。

## 青龙面板安装

进入青龙面板 → 订阅管理 → 新建订阅，按下方“订阅配置”填写，开启“自动添加任务”和“自动删除任务”，再手工运行一次订阅。青龙会根据每个脚本顶部的 `name:` / `cron:` 元数据自动创建业务任务和“本仓库依赖安装”任务；首次订阅后先运行一次依赖安装任务。也可以在脚本管理中按原路径上传单个脚本，再按“定时任务”表创建任务。

## 订阅配置

```text
名称：mortal-shaco 通用签到
类型：公开仓库
地址：https://github.com/mortal-shaco/shaco-checkin.git
分支：main
定时类型：crontab
定时规则：17 4 * * *
白名单：^scripts/.*\.(js|py|sh)$
黑名单：(^|/)(tests?|docs?|validation|shared|__pycache__)(/|$)|(^|/)(README|CHANGELOG|LICENSE)(\.|$)|(^|/)[._]
```

## 建议订阅周期

建议每天北京时间 04:17 同步：`17 4 * * *`。订阅更新与业务任务执行是两套 Cron；业务时间见下方任务表。

## 黑白名单设置

采用固定的目录级规则，不再逐个枚举脚本：白名单只同步 `scripts/` 下的 `js`、`py`、`sh` 文件，因此以后新增业务脚本无需修改订阅。黑名单进一步排除文档、测试、脱敏验证材料、`shared/` 公共组件、缓存、隐藏文件和下划线开头的辅助文件。非任务组件必须放入 `shared/`，不得放在 `scripts/`；`scripts/` 中的任务必须带青龙可识别的 `name:` / `cron:` 元数据。若面板显示“文件后缀”，填写 `js py sh`。`docs/` 仅供阅读，不会进入青龙任务同步。

## 通知策略

只有“上架”脚本可以调用青龙通知渠道，默认开启。“已检查”和“待检查”脚本照常执行业务，通知始终关闭。支持面板接口的脚本使用青龙「系统设置」里的通知配置，旧版环境可使用内置通知文件。通知内容保持脱敏，通知失败不改变业务退出码。

一轮脚本运行完成全部账号和连续任务后推送一条汇总，包含账号统计、各项任务的成功、已完成、跳过及失败结果，以及实际取得且可安全展示的查询结果。上架前使用当前版本的实跑记录核对逐项汇总。

- `QINGLONG_NOTIFY_SCRIPTS`：可选的上架脚本选择列表。用逗号、分号、空格或换行分隔 catalog ID、`scripts/` 相对路径、文件名或通配符；例如 `kuaishou_reward_status.py,scripts/cfmoto_*.py`。`*` 匹配全部上架脚本，空值表示全部关闭。
- `QINGLONG_NOTIFY=1` 开启全部上架脚本的通知，`QINGLONG_NOTIFY=0` 关闭全部。显式总开关优先于选择列表。

## 定时任务

业务 Cron 已错峰排布，尽量避免整点扎堆。依赖安装任务固定每周一 04:23。

<table>
<thead>
<tr>
<th nowrap>任务名称</th>
<th>脚本</th>
<th>青龙命令</th>
<th nowrap>建议 Cron</th>
<th nowrap>管理状态</th>
<th>详单</th>
</tr>
</thead>
<tbody>
<tr>
<td nowrap>依赖安装</td>
<td><code>scripts/install_dependencies.sh</code></td>
<td><code>task scripts/install_dependencies.sh</code></td>
<td nowrap>23 4 * * 1</td>
<td nowrap>维护任务</td>
<td>—</td>
</tr>
</tbody>
</table>

完整业务任务时间表见 [`docs/catalog/schedule.md`](docs/catalog/schedule.md)；也可按字母/分类从 [脚本目录索引](docs/catalog/README.md) 进入。

依赖安装任务会读取本仓库的 `requirements.txt`、`package-lock.json` 或 `package.json`；没有额外依赖时安全退出，不会执行远程安装脚本。

## 脚本功能

完整功能列表写在各脚本详单。本页仅摘要上架/已检查脚本；其余请通过目录索引打开详单。

- `scripts/cfmoto_checkin.py`（上架）：执行每日签到；发帖和评论优先使用接口随机文本，返回出处时拼接作者与作品信息，接口异常时使用本地文案兜底；按配置发布帖子、评论、点赞并完成分享积分任务。完整说明见 [cfmoto_checkin.py.md](docs/scripts/cfmoto_checkin.py.md)。
- `scripts/kuaishou_reward_status.py`（上架）：只读查询快手收益与任务状态；按白名单输出非敏感状态字段；换行多账号独立执行并汇总。完整说明见 [kuaishou_reward_status.py.md](docs/scripts/kuaishou_reward_status.py.md)。
- `scripts/sudojia_moto.js`（上架）：查询账号信息并显示官方昵称，刷新当前运行中的会话凭据；提交每日签到，严格根据签到接口数字业务码 0 确认成功；按明确要求暂停签到状态查询及二次核验；查询当前能量。完整说明见 [sudojia_moto.js.md](docs/scripts/sudojia_moto.js.md)。
- `scripts/task_98d86c7c.js`（上架）：网页模式从贴吧官方关注列表同一会话读取登录状态与 tbs 或 itb_tbs；支持输入完整网页 Cookie。；读取官方接口返回的关注贴吧列表并逐吧签到，默认每次签到前等待五秒，可配置网页和客户端节流；确认网页或客户端返回的明确业务状态。已签到跳过，遇验证码、限流或访问被拒绝时停止当前账号。。完整说明见 [task_98d86c7c.js.md](docs/scripts/task_98d86c7c.js.md)。
- `scripts/checkin_baiduwp.py`（已检查）：每日会员成长值签到；每日获取题目并提交接口提供的答案；查询会员等级与当前成长值。完整说明见 [checkin_baiduwp.py.md](docs/scripts/checkin_baiduwp.py.md)。
- `scripts/smzdm_checkin.js`（已检查）：校验同一账号的 sk 与 sess 配套凭据，并兼容旧环境变量；签到前先请求签到卡片以贴近客户端流程，卡片失败不阻断签到；执行什么值得买每日客户端签到并识别今日已签到状态。完整说明见 [smzdm_checkin.js.md](docs/scripts/smzdm_checkin.js.md)。

## 环境变量与参数

先配置“必选参数”再运行脚本；缺少任一必选参数时任务会失败。可选参数只用于调整行为，不影响首次配置。敏感值不得写入脚本、订阅地址或日志。

多账号统一规则：每行一个账号；需要多个凭据变量时按相同非空行号配对，行数必须一致。

### 必选参数（优先配置）

各脚本必选变量名称如下；格式、默认值与示例见对应详单。

- `scripts/cfmoto_checkin.py`：必选 `CFMOTO_COOKIE`；详见 [cfmoto_checkin.py.md](docs/scripts/cfmoto_checkin.py.md)。
- `scripts/kuaishou_reward_status.py`：必选 `KUAISHOU_COOKIE`；详见 [kuaishou_reward_status.py.md](docs/scripts/kuaishou_reward_status.py.md)。
- `scripts/sudojia_moto.js`：必选 `MOTO_TOKEN`；详见 [sudojia_moto.js.md](docs/scripts/sudojia_moto.js.md)。
- `scripts/task_98d86c7c.js`：必选 `BDUSS`；详见 [task_98d86c7c.js.md](docs/scripts/task_98d86c7c.js.md)。
- `scripts/checkin_baiduwp.py`：必选 `BAIDUWP_COOKIE`；详见 [checkin_baiduwp.py.md](docs/scripts/checkin_baiduwp.py.md)。
- `scripts/smzdm_checkin.js`：必选 `SMZDM_ACCOUNT`；详见 [smzdm_checkin.js.md](docs/scripts/smzdm_checkin.js.md)。

### 可选参数

可选变量同样写在各脚本详单中，不需要自定义行为时可先不配置。

## 参数获取方法

每个脚本的参数获取步骤写在对应详单的「环境变量与参数」中。待检查脚本请先打开 [脚本目录索引](docs/catalog/README.md) 定位后再配置。

## 验证与兼容性

- `scripts/cfmoto_checkin.py`（上架）：SHA-256 `f07997caca62402d12f10d311f58a2b60d5fe2417e794ef5d125cb7cc8a679aa`；含 live 业务证据。详见 [cfmoto_checkin.py.md](docs/scripts/cfmoto_checkin.py.md)。
- `scripts/kuaishou_reward_status.py`（上架）：SHA-256 `2cba8db4a3d1257c1ebc83e8928285588b5cca81e7d9a88876fea439b40543cb`；含 live 业务证据。详见 [kuaishou_reward_status.py.md](docs/scripts/kuaishou_reward_status.py.md)。
- `scripts/sudojia_moto.js`（上架）：SHA-256 `9c857549753c20a80ba938f51f01cfe5c403aedf7408e8cce07b40efd3399c66`；基础核验通过，业务待检查。详见 [sudojia_moto.js.md](docs/scripts/sudojia_moto.js.md)。
- `scripts/task_98d86c7c.js`（上架）：SHA-256 `92f0a18bf6b1449df22d7ae08934f80d3fc345b162d4c799b7a2016856e25824`；基础核验通过，业务待检查。详见 [task_98d86c7c.js.md](docs/scripts/task_98d86c7c.js.md)。
- `scripts/checkin_baiduwp.py`（已检查）：SHA-256 `16d18332593e20f948870fb5b66473467fa80da3134c15a5e652c6848c136eb5`；基础核验通过，业务待检查。详见 [checkin_baiduwp.py.md](docs/scripts/checkin_baiduwp.py.md)。
- `scripts/smzdm_checkin.js`（已检查）：SHA-256 `9a9e05dff85214a004a7a9178d1325f658bc589af58a01fdad3842c8949ed454`；基础核验通过，业务待检查。详见 [smzdm_checkin.js.md](docs/scripts/smzdm_checkin.js.md)。

发布清单中的验证只对应所列哈希；脚本、依赖或接口逻辑变化后必须重新进行 live 业务验证。`待检查` 不代表业务失败，只表示维护者尚未完成当前版本人工核验。

## 副作用与风险

- `scripts/cfmoto_checkin.py`：改变账号的当日签到和积分状态；最多发布三个公开帖子并留下可见内容。完整说明见 [cfmoto_checkin.py.md](docs/scripts/cfmoto_checkin.py.md)。
- `scripts/kuaishou_reward_status.py`：见详单。完整说明见 [kuaishou_reward_status.py.md](docs/scripts/kuaishou_reward_status.py.md)。
- `scripts/sudojia_moto.js`：正式运行提交每日签到，可能获得能量奖励；不自动重试提交；正式运行时通过青龙通知模块发送脱敏任务摘要（可关闭）。完整说明见 [sudojia_moto.js.md](docs/scripts/sudojia_moto.js.md)。
- `scripts/task_98d86c7c.js`：正式运行时对签到范围内的贴吧提交每日签到，更新对应账号的签到记录并可能获得经验值。；显式启用指定关注后，正式运行可能添加已列明的贴吧关注。。完整说明见 [task_98d86c7c.js.md](docs/scripts/task_98d86c7c.js.md)。
- `scripts/checkin_baiduwp.py`：提交每日签到，可能增加会员成长值；提交每日题目答案，可能增加会员成长值。完整说明见 [checkin_baiduwp.py.md](docs/scripts/checkin_baiduwp.py.md)。
- `scripts/smzdm_checkin.js`：在什么值得买账号上执行每日签到并改变当日签到状态；满足条件时领取连续签到额外奖励并改变账号奖励状态。完整说明见 [smzdm_checkin.js.md](docs/scripts/smzdm_checkin.js.md)。

使用测试账号先行验证。停止使用时应禁用任务、删除订阅和敏感环境变量；怀疑凭据泄漏时立即在对应平台撤销会话。

## 许可证与来源

仓库发布许可证：`GPL-3.0-only`。每个脚本仍保留准确来源：

- `scripts/cfmoto_checkin.py`：作者自有来源 `shaco_autowork/cf_sign.py`。 详见 [cfmoto_checkin.py.md](docs/scripts/cfmoto_checkin.py.md)。
- `scripts/kuaishou_reward_status.py`：洁净室独立实现 `candidates/ks_cleanroom_v1/kuaishou_reward_status.py`；行为规格 `specs/kuaishou-reward-status.md`；隔离证据 `reviews/clean-room/kuaishou-reward-status.md`。 详见 [kuaishou_reward_status.py.md](docs/scripts/kuaishou_reward_status.py.md)。
- `scripts/sudojia_moto.js`：上游 `sudojia/AutoTaskScript` / `src/client/sudojia_moto.js` / `4a55327baed0321bdf95802a75cc8363cae118b0`。 详见 [sudojia_moto.js.md](docs/scripts/sudojia_moto.js.md)。
- `scripts/task_98d86c7c.js`：上游 `xdmjun/tbautosign` / `index.js` / `fec5a92235b2e12799ea539808851c83cfce634f`。 详见 [task_98d86c7c.js.md](docs/scripts/task_98d86c7c.js.md)。
- `scripts/checkin_baiduwp.py`：上游 `f1shQAQ/ql-scripts` / `checkin_baiduwp.py` / `4da5a00e796875916fa2d1275de8ce812bae0d25`。 详见 [checkin_baiduwp.py.md](docs/scripts/checkin_baiduwp.py.md)。
- `scripts/smzdm_checkin.js`：上游 `ump45nose/smzdm-checkin-ql` / `checkin.js` / `6b9eaced964c348efb46d2c13a45ab5c66caaea8`。 详见 [smzdm_checkin.js.md](docs/scripts/smzdm_checkin.js.md)。
