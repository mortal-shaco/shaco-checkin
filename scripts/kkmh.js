// name: 快看漫画签到
// cron: 19 10 * * *
/*
 * name: 快看漫画签到
 * cron: 0 9 * * *
 * SPDX-License-Identifier: GPL-3.0-only
 * 上游：NobyDa/Script — KuaiKan-DailyBonus/KKMH.js，更新时间 2022.06.18
 * 原作者电报频道：@NobyDa；问题反馈：@NobyDa_bot
 * 原兼容层署名：Compatible code from https://github.com/chavyleung/scripts/blob/master/Env.min.js
 * 本维护版使用 Node.js 内置 HTTPS 实现请求，不再使用上述兼容层。
 * 本脚本依 GPL-3.0-only 分发：https://www.gnu.org/licenses/gpl-3.0.html
 *
 * 功能盘点：每日签到；今日可领时领取连签礼包；显示积分、KK 币与礼包奖励；可选 Bark 通知。
 * 原移动代理抓取 Cookie 功能改为配置说明，不在定时任务中安装抓包规则或写入明文凭据文件。
 * 当前任务 maintainedFeatureCoverage 为空，无相关脚本或维护目标，不存在重复覆盖。
 * 保持原 GET 地址、请求头、业务码 200 与每日 9:00 计划；未联网确认服务现状。
 *
 * 参数获取：在自己设备上抓取快看漫画 App（中国区）“我的”页面请求，
 * 查找 api.kkmh.com 下的 passport/user 请求，复制请求头 Cookie 的完整值。
 * 在青龙环境变量 KKMH_COOKIE 中填写，每个非空行一个账号，包含 session= 字段。
 * 不要按 &、@ 或分号分割账号；分号属于 Cookie，值内的等号按原样保留。
 * 抓取完成后关闭抓包并移除 MITM 主机名。不要分享 Cookie 或写入脚本。
 * KKMH_DRY_RUN=1：完全离线，验证配置并模拟签到、礼包与通知，不代表实际业务成功。
 * KKMH_GIFT_PACK=0 可关闭礼包领取，默认 1，保持原签到后自动领取行为。
 * BARK_KEY：可选 Bark 推送密钥，留空不发送；仅发送脱敏统计，无原始响应。
 * QINGLONG_NOTIFY=auto|1|0：青龙通知开关，默认 auto，对本脚本默认启用。
 * QINGLONG_NOTIFY_SCRIPTS：设置后替换默认选择，逗号、分号或空白分隔，空值禁用全部。
 * 支持目录、文件名、文件名通配符、catalogId 或 *；QINGLONG_NOTIFY_DIR 可指定通知目录。
 * 通知缺失或发送失败不改变业务退出码；离线预演仅模拟通知，不加载外部通知代码。
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "快看漫画签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["KKMH_DRY_RUN"] || ''));
  let started = false;
  let ended = false;
  let active = 0;
  let planned = null;
  let visibleMode = null;
  const visited = new Set();
  const completed = new Set();
  const accountDigests = new Set();
  let lastProgress = 0;
  const buffer = [];
  const time = (date, full = false) => {
    const part = n => String(n).padStart(2, '0');
    const clock = [date.getHours(), date.getMinutes(), date.getSeconds()].map(part).join(':');
    return full ? `${date.getFullYear()}-${part(date.getMonth() + 1)}-${part(date.getDate())} ${clock}` : clock;
  };
  const line = (body, date = new Date()) => console.log(`[${time(date)}] ${body}`);
  const isDry = s => /\bdry[_ -]?run\b|(?:断网|离线|无网络)(?:预演|演练|试跑)/i.test(s);
  const count = (...values) => values.find(v => Number.isSafeInteger(v) && v >= 0) ?? null;
  const dictionary = value => value && typeof value === 'object' && !Array.isArray(value) ? value : {};
  const details = value => {
    const rows = Object.values(dictionary(value)).filter(v => v && typeof v === 'object');
    if (!rows.length) return {};
    const fields = ['success', 'already_complete', 'skipped', 'failed'];
    if (!rows.every(r => fields.every(key => count(r[key]) !== null))) return {};
    return Object.fromEntries(fields.map(k => [k, rows.reduce((n, row) => n + row[k], 0)]));
  };
  const accountCounts = s => {
    const a = dictionary(s.accountStatistics || s.account_stats || s.account_counts || s.account_results || s.accounts);
    const total = count(a.total, a.accounts, s.accountCount, s.accountTotal, s.totalAccounts, s.accounts_total, s.account_total,
      s.accounts, Array.isArray(s.accounts) ? s.accounts.length : null, planned);
    return {total, success: count(a.success, a.succeeded, s.accounts_success, s.successfulAccounts, s.accountSuccess,
      s.successAccounts, s.successCount, s.succeeded, s.success),
      failed: count(a.failed, a.failure, s.accounts_failed, s.failedAccounts, s.accountFailure, s.failureCount, s.failed, s.failure),
      preview: count(a.dryRunPassed, a.dryRun, a.preview, s.dryRunPassedAccounts, s.dryRunAccounts, s.dryRunPassed, s.rehearsed, s.simulated, s.dryRunCount, isDry(String(s.mode)) ? s.passedAccounts : null),
      skip: count(a.skipped, s.skippedAccounts, s.accounts_skipped)};
  };
  const taskCounts = s => {
    const t = dictionary(s.taskStatistics || s.tasks || s.subtasks || s.steps || s.statistics || s.totals);
    const d = details(s.task_details);
    const success = count(t.success, t.succeeded, t.completed, s.tasks_success, s.succeededTasks, s.subtaskSucceeded, s.taskSuccess, s.completed, s.downloaded, s.firstSign, d.success);
    const already = count(t.alreadyComplete, t.already_completed, t.already_complete, t.already, s.tasks_already,
      s.alreadyCompletedTasks, s.subtaskAlreadyComplete, d.already_complete, typeof s.tasks === 'number' ? s.alreadyComplete : null);
    const skip = count(t.skipped, s.tasks_skipped, s.skippedTasks, s.subtaskSkipped, d.skipped, typeof s.tasks === 'number' ? s.skipped : null);
    const failed = count(t.failed, t.failure, t.fail, s.tasks_failed, s.failedTasks, s.subtaskFailed, s.taskFailed, d.failed);
    const preview = count(t.dryRunChecks, t.preview);
    const measured = [success, already, skip, failed];
    const total = count(t.total, t.tasks, s.tasks_total, s.totalTasks, s.subtaskTotal, s.tasks,
      measured.every(n => n !== null) ? measured.reduce((a, b) => a + b, preview ?? 0) : null);
    return {total, success, already, skip, failed, preview};
  };
  const displayCount = value => value === null ? '未记录' : value;
  const printCounts = counts => {
    line(`✅ 成功：${displayCount(counts.success)}`);
    line(`☑️ 已完成：${displayCount(counts.already)}`);
    line(`⏭️ 跳过：${displayCount(counts.skip)}`);
    line(`❌ 失败：${displayCount(counts.failed)}`);
    if (counts.preview !== null && counts.preview !== undefined && counts.preview > 0) line(`🧪 预演：${counts.preview}`);
  };
  const minutes = text => text.replace(/((?:耗时|用时|时长)\s*[:：]?\s*)(\d+(?:\.\d+)?)\s*(?:ms\b|毫秒)/gi,
    (_, label, value) => `${label}${(Number(value) / 1000).toFixed(3)} 秒`);
  const extract = (value, pattern) => {
    const matched = value.match(pattern);
    return matched ? count(Number(matched[1])) : null;
  };
  const opening = text => extract(text, /(?:账号|帐户|账户)(?:总数|总计|数量|数)\s*[:：=]?\s*(\d+)/)
    ?? extract(text, /共(?:配置|读取|发现|加载|读取到)?\s*(\d+)\s*(?:个|条)\s*(?:账号|帐户|账户)/)
    ?? extract(text, /^(?:[📝📋👥 ]+)?(\d+)\s*个(?:账号|帐户|账户)\s*$/u)
    ?? extract(text, /(?:开始时间|运行模式|断网预演|配置).{0,160}?(\d+)\s*个账号/u);
  const nicknameLine = /^[-─━=╭╰ ]*(?:👤\s*)?账号\s*(\d+)(?:\s*[/／]\s*(\d+))?(?:\D|$)/u;
  const accountNumber = text => text.match(nicknameLine)
    || text.match(/^(?:◆\s*|阶段\s*\d+(?:\.\d+)?[ ：:｜·]+)账号\s*(\d+)(?:\s*[/／]\s*(\d+))?(?:\D|$)/u)
    || text.match(/^.{0,30}?[⏭✅❌]\uFE0F?[^\n]*?账号\s*(\d+)(?:\s*[/／]\s*(\d+))?\s*[|｜·]/u);
  const start = (date = new Date()) => {
    if (started) return;
    started = true;
    line(`==== ${title} 开始 ====`, launched);
    line(`🕐 开始时间：${time(launched, true)}`, launched);
    line(`🎯 运行模式：${visibleMode || (defaultDry() ? '断网预演' : '正式执行')}`, launched);
    line(`📝 账号数量：${displayCount(planned)}`, date);
    for (const [pendingText, when] of buffer.splice(0)) render(pendingText, when);
  };
  const progress = (i, total) => total > 0 ? `${i}/${total} (${(i / total * 100).toFixed(1)}%)` : `${i}/${total}`;
  const showProgress = (done, total, date) => {
    if (total <= 0 || done <= lastProgress || done > total) return;
    lastProgress = done;
    line(`📊 账号进度：${progress(done, total)}`, date);
  };
  const closeAccount = (index, date, {show = true} = {}) => {
    if (!index || !visited.has(index) || completed.has(index)) return;
    completed.add(index);
    line(`==== 账号 ${index}/${planned} 完成 ====`, date);
    if (show) showProgress(completed.size, planned, date);
    if (active === index) active = 0;
  };
  const digestAccount = (index, body, date) => {
    if (!index || !visited.has(index) || accountDigests.has(index)) return false;
    accountDigests.add(index);
    line(`📊 === 账号 ${index}/${planned} 任务统计 ===`, date);
    const counts = {success: extract(body, /成功\s*[:：=]?\s*(\d+)/), already: extract(body, /已完成\s*[:：=]?\s*(\d+)/),
      skip: extract(body, /跳过\s*[:：=]?\s*(\d+)/), failed: extract(body, /失败\s*[:：=]?\s*(\d+)/)};
    if (Object.values(counts).every(n => n !== null)) {
      const total = extract(body, /(?:总任务|总数|任务)\s*[:：=]?\s*(\d+)/);
      if (total !== null) line(`📋 总数：${total}`, date);
      printCounts(counts);
      const timing = body.match(/(?:耗时|用时|时长)\s*[:：]?\s*\d+(?:\.\d+)?\s*(?:ms|毫秒|秒)/i);
      if (timing) line(minutes(timing[0]), date);
    }
    return true;
  };
  function render(body, date) {
    const account = accountNumber(body);
    const index = account ? Number(account[1]) : 0;
    if (index && planned !== null && index <= planned) {
      active = index;
      if (!visited.has(index)) {
        visited.add(index);
        line(`==== 账号 ${index}/${planned} 开始 ====`, date);
      }
    }
    const accountOnly = /^[-─━=╭╰ 👤]*账号\s*(\d+)(?:\s*[/／]\s*\d+)?(?:\s*(开始(?:处理|签到)?|完成|结束))?\s*[-─━=╮╯]*$/u;
    const header = body.match(accountOnly);
    if (header) {
      if (header[2] === '完成' || header[2] === '结束') closeAccount(Number(header[1]), date);
      return;
    }
    if (/^(?:📊\s*)?账号(?:批次)?进度[:： ]/.test(body)) {
      const match = body.match(/(\d+)\s*[/／]\s*(\d+)/);
      if (!match) { line(body, date); return; }
      // Numeric completion explicitly supplied by the existing progress log is authoritative.
      showProgress(Number(match[1]), Number(match[2]), date);
      return;
    }
    const explicitDigest = body.match(/账号\s*(\d+)(?!\d)(?:[^0-9]{0,45})(?:统计|汇总|小计|结束|完成)/u)
      || body.match(/^(?:📊.{0,22}|[└─ ]*)账号\s*(\d+)(?!\d)[ ：:|｜·]+(?:总任务|任务)\s*[:：=]?\s*\d+/u);
    const hasCounters = ['成功', '已完成', '跳过', '失败'].every(label =>
      new RegExp(`${label}\\s*[:：=]?\\s*\\d+`, 'u').test(body));
    if (explicitDigest && !hasCounters && /^📊.{0,22}账号.+任务\s*\d+.+成功\s*\d+.+失败\s*\d+/u.test(body)) {
      digestAccount(Number(explicitDigest[1]), body, date);
    }
    if (explicitDigest && hasCounters) {
      const number = Number(explicitDigest[1]);
      if (digestAccount(number, body, date)) {
        // A line with a business reason or source label still belongs in the readable output.
        const extra = body
          .replace(/^.*?账号\s*\d+(?:\s*[/／]\s*\d+)?[^0-9]{0,45}?(?:统计|汇总|小计|结束|完成)/u, '')
          .replace(/(?:总任务|总数|任务|成功|已完成|跳过|失败)\s*[:：=]?\s*\d+/gu, '')
          .replace(/(?:耗时|用时|时长)\s*[:：=]?\s*\d+(?:\.\d+)?\s*(?:ms|毫秒|秒)/giu, '')
          .replace(/[\p{Extended_Pictographic}\uFE0F\s+=，,：:；;|｜·()（）]/gu, '');
        if (extra) line(minutes(body), date);
        closeAccount(number, date);
        return;
      }
    }
    const stage = body.match(/(?:阶段|步骤)\s*(\d+)(?:\s*[/／]\s*(\d+)|\.(\d+))?/u)
      || body.match(/\[(\d+)(?:\s*[/／]\s*(\d+))?\]/u)
      || body.match(/(?:^|[·｜| ]+)\s*(\d+)(?:[.、])\s+(?=\S)/u)
      || body.match(/账号\s*\d+\s*[·｜|：:]\s*(\d+)\s*[/／]\s*(\d+)\s/u);
    if (stage && !/(?:总任务|阶段总数|阶段耗时)/u.test(body)) {
      const rest = body.replace(stage[0], '').replace(/^[◆◇╭╰][─━ ]*/u, '')
        .replace(/^账号\s*\d+(?:\s*[/／]\s*\d+)?\s*[:：|｜·/]?\s*/u, '').replace(/^[：:\s·｜|]+/u, '');
      const outcome = rest.match(/[✅☑⏭❌]\uFE0F?/u)?.[0] || '📌';
      const content = rest.replace(/^[✅☑⏭❌]\uFE0F?\s*/u, '').replace(/^[，,：:·\s|｜]+/u, '').replace(/ {2,}/g, ' ');
      const label = stage[2] ? `${stage[1]}/${stage[2]}` : stage[3] ? `${stage[1]}.${stage[3]}` : stage[1];
      line(`${outcome} [${label}] ${minutes(content)}`, date);
    } else {
      line(minutes(body), date);
    }
  }
  const metadata = body => {
    // Replace legacy header lines only if the entire line is a start/date/mode/count presentation.
    if (body === title || body === `【${title}】` || body.replace(/^[=─━\s]+|[=─━\s]+$/g, '') === title) return true;
    if (/^[=─━—-]{5,}$/.test(body)) return true;
    if (/^(?:[📝📋👥 ]+)?(?:共)?(?:账号|帐户|账户)(?:总数|总计|数量|数)\s*[:：=]?\s*\d+\s*(?:个|条)?\s*$/u.test(body)) return true;
    if (/^(?:[🎯🧪🚀 ]+)?(?:运行)?模式\s*[:：｜| ]\s*(?:DRY[_ -]?RUN|LIVE|断网预演|离线预演|真实签到|正式执行)(?:（完全断网）)?\s*$/iu.test(body)) return true;
    if (/开始时间/.test(body)) {
      let rest = body.replace(title, '')
        .replace(/开始时间\s*[:：｜| ]*\s*\d{4}[-/]\d{1,2}[-/]\d{1,2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?/u, '')
        .replace(/(?:运行)?模式\s*[:：｜| ]*\s*(?:DRY[_ -]?RUN|LIVE|断网预演|离线预演|离线演练|无网络预演|真实签到|正式执行)(?:（完全断网）)?/giu, '')
        .replace(/(?:账号|帐户|账户)(?:总数|总计|数量|数)?\s*[:：=]?\s*\d+\s*(?:个|条)?/gu, '')
        .replace(/\d+\s*个账号/gu, '').replace(/(?:断网|离线|无网络)预演/gu, '');
      rest = rest.replace(/[\p{Extended_Pictographic}\uFE0F;；，,：:｜|·—\-=\s]/gu, '');
      return !rest;
    }
    return false;
  };
  const oldTotals = body => {
    // Suppress only legacy aggregate rows made entirely of counters. Keep business detail.
    if (/^(?:[✅☑⏭❌]\uFE0F?\s*)?子任务(?:成功|已完成|失败|跳过|预演校验)\s*[:：]?\s*\d+\s*$/u.test(body)) return true;
    const row = body.match(/^(?:[📊📋📝🔥 ]+)?(?:最终统计|总任务统计|全局统计|任务汇总|汇总统计|子任务统计|任务统计)\s*[:：｜|·]\s*(.*)$/u);
    return Boolean(row && /^(?:(?:(?:[✅☑⏭❌]\uFE0F?\s*)?(?:账号(?:总数)?|总任务|任务|总数|预演通过|成功|已完成|失败|跳过|预演)\s*[:：]?\s*\d+)[，,；;｜|· ]*)+$/u.test(row[1]));
  };
  const finish = (summary, now) => {
    const person = accountCounts(summary), tasks = taskCounts(summary);
    if (planned === null) planned = person.total;
    if (visibleMode === null && (summary.dry_run === true || summary.dryRun === true || isDry(`${summary.mode} ${summary.status}`))) visibleMode = '断网预演';
    start(now);
    const rows = [summary.accounts, summary.results, summary.accountResults, summary.account_results].filter(Array.isArray).flat();
    for (const row of rows) {
      if (!row || typeof row !== 'object') continue;
      const index = count(row.account, row.index, row.accountIndex, row.accountNumber);
      const stable = /^(?:success|failed?|failure|skipped|dry[_ -]?run(?:-success)?|already[_ -]?(?:complete|done)|partial(?:-failure|-success)?|ok)$/i;
      const mark = typeof row.status === 'string' && stable.test(row.status);
      const totals = dictionary(row.totals || row.statistics || row.steps || row.tasks || row);
      const counters = {success: count(totals.success), already: count(totals.alreadyComplete, totals.already_complete, totals.already),
        skip: count(totals.skipped), failed: count(totals.failed, totals.failure)};
      if (index && visited.has(index) && (mark || Object.values(counters).every(v => v !== null))) {
        if (!accountDigests.has(index) && Object.values(counters).every(v => v !== null)) {
          accountDigests.add(index);
          line(`📊 === 账号 ${index}/${planned} 任务统计 ===`, now);
          if (count(totals.total) !== null) line(`📋 总数：${totals.total}`, now);
          printCounts(counters);
        }
        closeAccount(index, now);
      }
    }
    line(section, now);
    line('📊 === 汇总统计 ===', now);
    line(`📋 任务统计 · 总数：${displayCount(tasks.total)}`, now);
    printCounts(tasks);
    line(`👥 账号统计 · 总数：${displayCount(person.total)}`, now);
    line(`✅ 成功：${displayCount(person.success)}`, now);
    line(`❌ 失败：${displayCount(person.failed)}`, now);
    if (person.skip !== null) line(`⏭️ 跳过：${person.skip}`, now);
    if (person.preview !== null && person.preview > 0) line(`🧪 预演：${person.preview}`, now);
    if (count(summary.passedAccounts) !== null && person.success === null && !isDry(String(summary.mode))) line(`通过：${summary.passedAccounts}`, now);
    if (typeof summary.notification === 'string' && summary.notification && summary.notification.length <= 80) {
      const notices = {disabled:'已关闭', sent:'已发送', failed:'失败', unavailable:'不可用', skipped:'已跳过', 'not-sent':'未发送'};
      const notice = notices[summary.notification] ?? (/^(?:已|未|断网|离线|Dry|无法|通知|配置|脚本|跳过|失败|投递|不发送|不通知|disabled)[^\r\n]*$/u.test(summary.notification) ? summary.notification : null);
      if (notice) line(`📢 通知状态：${notice}`, now);
    }
    const milliseconds = count(summary.durationMs, summary.elapsedMs, summary.duration_ms, summary.elapsed_ms, summary.durationMillis);
    const seconds = milliseconds === null ? (summary.durationSeconds ?? summary.elapsedSeconds ?? summary.elapsed_seconds ?? summary.seconds) : milliseconds / 1000;
    const spent = typeof seconds === 'number' && Number.isFinite(seconds) && seconds >= 0 ? seconds : (now - launched) / 1000;
    line(`⏱️ 总耗时：${spent.toFixed(3)} 秒`, now);
    line(`🕐 完成时间：${time(now, true)}`, now);
    const known = {success:'成功', ok:'成功', failure:'失败', failed:'失败', 'partial-failure':'部分失败', partial:'部分失败',
      'partial-success':'部分成功', 'configuration-error':'配置错误', 'config-error':'配置错误', 'schedule-skip':'调度跳过', skipped:'已跳过'};
    const status = visibleMode === '断网预演' && !(summary.configurationError || summary.configError || /fail|error/i.test(summary.status ?? ''))
      ? '断网预演' : (known[summary.status] ?? (isDry(String(summary.status ?? '')) ? '断网预演' : summary.status ?? '执行结束'));
    line(`🎉 最终状态：${status}`, now);
    line(`==== ${title} 完成 ====`, now);
  };
  return (...args) => {
    if (ended || args.length !== 1 || typeof args[0] !== 'string') return console.log(...args);
    const raw = args[0];
    if (raw.startsWith('TASK_SUMMARY=')) {
      try { finish(JSON.parse(raw.slice('TASK_SUMMARY='.length)), new Date()); } catch { /* keep legacy receipt and exit semantics */ }
      ended = true;
      return console.log(raw);
    }
    if (/^(?:[A-Z][A-Z0-9_]{2,}=\s*[\[{]|DRY_RUN_OK(?:[ :：]|$))/u.test(raw)) return console.log(raw);
    if (/^[\[{]/u.test(raw)) {
      try {
        const record = JSON.parse(raw);
        if (record !== null && typeof record === 'object') return console.log(raw);
      } catch { /* ordinary human-readable line */ }
    }
    const now = new Date();
    for (const message of raw.split('\n')) {
      const body = message.replace(/^\s*\[(?:\d{2}:\d{2}:\d{2}|\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z)\]\s*/u, '')
        .replace(/^\d{2}:\d{2}:\d{2}\s+/u, '').trim();
      if (!body) continue;
      if (!started && isDry(body)) visibleMode = '断网预演';
      if (planned === null) {
          const firstAccount = accountNumber(body);
          const observed = opening(body) ?? (firstAccount?.[2] ? Number(firstAccount[2]) : null);
          if (observed !== null) {
            planned = observed;
            if (started) line(`📝 账号数量：${planned}`, now);
          }
      }
      const discard = metadata(body) || oldTotals(body);
      if (started) {
        if (!discard) render(body, now);
      } else if (planned !== null) {
        start(now);
        if (!discard) render(body, now);
      } else if (!discard) {
        buffer.push([body, now]);
        if (buffer.length >= 32) start(now);
      }
    }
  };
})();
// qinglong-readable-log: end

// qinglong-random-text: begin
async function qinglongRandomText({fallbacks = [], dryRun = false, timeoutMs = 8000, maxLength = 280} = {}) {
  const local = [
    '保持热爱，奔赴山海。',
    '一路向前，沿途都是风景。',
    '今天也是元气满满的一天。',
    '心中有方向，脚下有力量。',
    '享受旅程，也享受抵达。',
  ];
  const oneLine = value => typeof value === 'string'
    ? value.replace(/[\s\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]+/g, ' ').trim() : '';
  const length = value => Array.from(value).length;
  const fallback = error => {
    const custom = fallbacks.map(oneLine).filter(value => value && length(value) <= maxLength && !value.startsWith('TASK_SUMMARY='));
    const values = custom.length ? custom : local.map(value => Array.from(value).slice(0, maxLength).join(''));
    return {text: values[Math.floor(Math.random() * values.length)], error};
  };
  if (dryRun) return fallback('断网预演');

  try {
    const https = typeof require === 'function' ? require('node:https') : await import('node:https');
    const payload = await new Promise((resolve, reject) => {
      let timer;
      const fail = error => {
        clearTimeout(timer);
        reject(error);
      };
      const req = https.get('https://v1.hitokoto.cn/?encode=json', {
        headers: {'Accept': 'application/json', 'User-Agent': 'qinglong-random-text/1.0'},
      }, response => {
        if (response.statusCode !== 200) {
          fail(new Error('HTTP ' + response.statusCode));
          response.destroy();
          return;
        }
        const chunks = [];
        let size = 0;
        response.on('data', chunk => {
          size += chunk.length;
          if (size <= 16384) {
            chunks.push(chunk);
          } else {
            fail(new Error('文案接口响应超过 16 KiB'));
            response.destroy();
          }
        });
        response.on('end', () => {
          clearTimeout(timer);
          try {
            resolve(JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(Buffer.concat(chunks))));
          } catch {
            reject(new Error('文案接口未返回有效 JSON'));
          }
        });
        response.on('error', () => fail(new Error('文案网络请求失败')));
        response.on('aborted', () => fail(new Error('文案响应中断')));
      });
      req.on('error', () => fail(new Error('文案网络请求失败')));
      timer = setTimeout(() => {
        fail(new Error('文案请求超时'));
        req.destroy();
      }, timeoutMs);
    });
    const text = oneLine(payload?.hitokoto);
    if (!text || text.startsWith('TASK_SUMMARY=')) return fallback('接口未返回有效文案');
    const author = oneLine(payload.from_who);
    const source = oneLine(payload.from);
    const attributed = author && source ? `${text} —— ${author}《${source}》`
      : source ? `${text} ——《${source}》` : author ? `${text} —— ${author}` : text;
    if (length(attributed) > maxLength) return fallback(`接口文案超过 ${maxLength} 字`);
    return {text: attributed, error: null};
  } catch (error) {
    return fallback(error instanceof Error && !('code' in error) ? error.message : '文案网络请求失败');
  }
}
// qinglong-random-text: end

let summaryFooterPromise;
function runSummaryFooter(dryRun) {
  if (!summaryFooterPromise) summaryFooterPromise = qinglongRandomText({dryRun, timeoutMs: 3000});
  return summaryFooterPromise;
}


const https = require('node:https');
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const NAME = '快看漫画签到';
const CATALOG = '6240bc42b411cdf6';
const ROOT = 'https://h5.kuaikanmanhua.com';
const CHECKIN = '/v2/checkin/task_center/checkin';
const GIFT = '/v1/checkin/api/check/open_gift_bag';
const started = Date.now();
const dryRun = process.env.KKMH_DRY_RUN === '1';
const lines = (process.env.KKMH_COOKIE || '').split(/\r?\n/).map(x => x.trim()).filter(Boolean);
const secrets = lines.flatMap(x => [x, ...x.split(';').map(p => p.slice(p.indexOf('=') + 1).trim())])
  .concat(process.env.BARK_KEY || '').filter(x => x.length >= 4);
const accounts = [];
let stageNumber = 0;

function clean(value) {
  let s = String(value).replace(/[\r\n\x00-\x1f\x7f]/g, ' ');
  for (const secret of secrets) s = s.split(secret).join('[已隐藏]');
  return s.replace(/(?:\+?86[- ]?)?1[3-9]\d{9}/g, '[手机号已隐藏]');
}
function log(text) { qinglongReadableLog(`[${new Date().toTimeString().slice(0, 8)}] ${clean(text)}`); }
function fail(message) { return new Error(message); }
function object(value) { return value !== null && typeof value === 'object' && !Array.isArray(value); }
function numeric(value) { return (typeof value === 'number' || typeof value === 'string') && String(value).trim() !== '' && Number.isFinite(Number(value)); }
function amount(value) { return numeric(value) ? String(value) : '未返回'; }
function validateCookie(cookie) {
  if (/[\x00-\x1f\x7f]/.test(cookie) || !/(?:^|;)\s*session=[^;\s]+/.test(cookie)) {
    throw fail('配置错误：Cookie 需包含非空 session 字段且不得包含控制字符');
  }
}
function business(json, needsHome) {
  if (!object(json) || ![200, '200'].includes(json.code)) {
    throw fail(json && [401, '401'].includes(json.code) ? 'Cookie 已失效（业务码 401）' : '接口未确认业务成功');
  }
  if (!object(json.data) || (needsHome && !object(json.data.check_in_home_info))) {
    throw fail('响应结构变化：缺少业务数据');
  }
  return json.data;
}

// 固定目标，不自动跳转，不自动重试有状态请求；总时限覆盖 DNS、连接和响应读取。
function request(url, headers, body) {
  if (dryRun) return Promise.reject(fail('离线保护：禁止网络请求'));
  return new Promise((resolve, reject) => {
    let done = false;
    let req;
    const finish = (error, result) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      error ? reject(error) : resolve(result);
    };
    const timer = setTimeout(() => { finish(fail('请求超时')); if (req) req.destroy(); }, 15000);
    try {
      req = https.request(url, { method: body ? 'POST' : 'GET', headers }, res => {
        const chunks = [];
        let size = 0;
        res.on('error', () => finish(fail('响应读取失败')));
        res.on('aborted', () => finish(fail('响应中断')));
        res.on('data', chunk => {
          size += chunk.length;
          if (size > 262144) { finish(fail('响应超过大小限制')); res.destroy(); req.destroy(); }
          else chunks.push(chunk);
        });
        res.on('end', () => {
          if (res.statusCode < 200 || res.statusCode >= 300) return finish(fail('HTTP 状态异常'));
          try { finish(null, JSON.parse(Buffer.concat(chunks).toString('utf8'))); }
          catch { finish(fail('响应不是有效 JSON')); }
        });
      });
      req.on('error', () => finish(fail('网络连接失败')));
      req.end(body);
    } catch { finish(fail('请求配置无效')); if (req) req.destroy(); }
  });
}
function api(endpoint, cookie) {
  return request(ROOT + endpoint, {
    Cookie: cookie,
    'User-Agent': 'Kuaikan/5.75.0/575000(iPhone;Scale/3.00) (iPhone; CPU)',
    'X-Device': '0'
  });
}
function showIdentity(data, index) {
  // 仅使用官方返回的公开身份；不从 Cookie 的 uid 或 session 推断身份。
  for (const user of [data.user, data.user_info, data.userInfo, data, data.check_in_home_info]) {
    if (!object(user)) continue;
    for (const key of ['nickname', 'username', 'display_name', 'displayName', 'public_uid', 'uid']) {
      if ((typeof user[key] === 'string' || typeof user[key] === 'number') && String(user[key]).trim()) {
        log(`账号 ${index} 官方身份：${user[key]}`);
        return;
      }
    }
  }
}
async function stage(account, title, action) {
  const now = Date.now();
  const number = ++stageNumber;
  log(`账号 ${account.index} · 阶段 ${number} ${title} 开始`);
  account.total++;
  try {
    const result = await action();
    if (result === 'skipped') account.skipped++; else account.success++;
    log(`账号 ${account.index} · 阶段 ${number} ${result === 'skipped' ? '⏭️ 跳过' : dryRun ? '✅ 模拟通过' : '✅ 成功'} · ${Date.now() - now} 毫秒`);
    return result;
  } catch (error) {
    account.failed++;
    log(`账号 ${account.index} · 阶段 ${number} ❌ ${error.message} · ${Date.now() - now} 毫秒`);
    throw error;
  }
}
async function runAccount(cookie, index, giftEnabled) {
  const now = Date.now();
  const a = { index, total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0, status: 'failure' };
  accounts.push(a);
  try {
    await stage(a, '参数检查', async () => validateCookie(cookie));
    const data = await stage(a, '每日签到', async () => {
      const json = dryRun ? { code: 200, data: { check_in_home_info: {
        check_in_title: '今日可领', user_score: 0, user_kkb: 0
      } } } : await api(CHECKIN, cookie);
      const result = business(json, true);
      if (typeof result.check_in_home_info.check_in_title !== 'string') throw fail('响应结构变化：缺少签到标题');
      showIdentity(result, index);
      for (const key of ['pop_title', 'check_in_bubble_text', 'check_in_title']) {
        if (typeof result.check_in_home_info[key] === 'string') log(`账号 ${index} 签到提示：${result.check_in_home_info[key]}`);
      }
      log(`账号 ${index} ${dryRun ? '预演余额' : '签到确认，余额'}：${amount(result.check_in_home_info.user_score)}积分，${amount(result.check_in_home_info.user_kkb)} KK币`);
      return result;
    });
    await stage(a, '连签礼包', async () => {
      if (!giftEnabled || !/今(日|天)可领/.test(data.check_in_home_info.check_in_title)) {
        log(`账号 ${index} ${giftEnabled ? '今日没有可领取礼包' : '已显式关闭礼包领取'}`);
        return 'skipped';
      }
      const result = business(dryRun ? { code: 200, data: { score: 0, kkb: 0, giftBagScore: 0, giftBagKkb: 0 } } : await api(GIFT, cookie), false);
      if (!numeric(result.score) || !numeric(result.kkb)) throw fail('响应结构变化：礼包未返回有效余额');
      const kkb = Number(result.kkb) + (numeric(result.giftBagKkb) ? Number(result.giftBagKkb) : 0);
      log(`账号 ${index} ${dryRun ? '礼包预演' : '领取连签礼包成功'}：现有${amount(result.score)}积分，${kkb} KK币；奖励积分 ${amount(result.giftBagScore)}，KK币 ${amount(result.giftBagKkb)}`);
      if (result.giftBagSupplement) log(`账号 ${index} 奖励：补签胶囊`);
      if (result.giftBagCardCoupon) log(`账号 ${index} 奖励：卡券${object(result.cardCoupon) && typeof result.cardCoupon.title === 'string' ? ' ' + result.cardCoupon.title : ''}`);
      if (result.giftBagYouzanCoupon) log(`账号 ${index} 奖励：有赞优惠券${object(result.youzanCoupon) && typeof result.youzanCoupon.title === 'string' ? ' ' + result.youzanCoupon.title : ''}`);
    });
    a.status = dryRun ? 'dry-run' : 'success';
  } catch { /* 单个账号失败后继续处理后续账号；阶段已记录安全错误。 */ }
  a.durationMs = Date.now() - now;
  log(`账号 ${index} 统计：总任务 ${a.total}，成功 ${a.success}，已完成 ${a.alreadyComplete}，跳过 ${a.skipped}，失败 ${a.failed}，耗时 ${a.durationMs} 毫秒，状态 ${a.status}`);
}

function notificationEnabled() {
  const mode = (process.env.QINGLONG_NOTIFY || 'auto').toLowerCase();
  if (['0', 'false', 'no', 'off'].includes(mode)) return false;
  if (['1', 'true', 'yes', 'on'].includes(mode)) return true;
  if (!Object.hasOwn(process.env, 'QINGLONG_NOTIFY_SCRIPTS')) return true;
  const full = __filename.replace(/\\/g, '/');
  const targets = [CATALOG, 'KKMH.js', path.basename(__filename), full, full.split('/scripts/').pop()];
  return process.env.QINGLONG_NOTIFY_SCRIPTS.split(/[,;\s]+/).filter(Boolean).some(selector => {
    const escaped = selector.split('*').map(s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*');
    const pattern = new RegExp(`^${escaped}$`);
    return targets.some(t => pattern.test(t));
  });
}
async function notify(body) {
  if (!notificationEnabled()) { log('青龙通知：已关闭'); return 'disabled'; }
  if (dryRun) { log('青龙通知：已离线模拟脱敏汇总，未调用外部模块'); return 'dry-run'; }
  const dirs = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  const file = dirs.map(d => path.join(d, 'sendNotify.js')).find(f => fs.existsSync(f));
  if (!file) { log('⚠️ 青龙通知：未找到 sendNotify.js，保留业务退出码'); return 'unavailable'; }
  // 隔离通知模块，禁止把模块输出（可能含推送密钥）写入任务日志；超时不影响业务结果。
  const code = 'Promise.resolve().then(()=>require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).then(()=>process.exit(0),()=>process.exit(1))';
  return new Promise(resolve => {
    let child;
    let settled = false;
    const finish = ok => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      log(ok ? '青龙通知：已发送' : '⚠️ 青龙通知：发送失败或超时，保留业务退出码');
      resolve(ok ? 'sent' : 'failed');
    };
    const timer = setTimeout(() => { if (child) child.kill('SIGKILL'); finish(false); }, 15000);
    try {
      child = spawn(process.execPath, ['-e', code, file, NAME, body], { stdio: 'ignore' });
      child.on('error', () => finish(false));
      child.on('exit', exitCode => finish(exitCode === 0));
    } catch { finish(false); }
  });
}
async function main() {
  log(`========== ${NAME} ==========`);
  log(`开始时间：${new Date(started).toISOString()}；模式：${dryRun ? '完全离线预演' : '正式运行'}；账号数：${lines.length}`);
  const giftSetting = process.env.KKMH_GIFT_PACK || '1';
  let configurationError = false;
  if (!lines.length || !['0', '1'].includes(giftSetting) || !['auto', '1', 'true', 'yes', 'on', '0', 'false', 'no', 'off'].includes((process.env.QINGLONG_NOTIFY || 'auto').toLowerCase()) || !['0', '1'].includes(process.env.KKMH_DRY_RUN || '0')) {
    log('❌ 配置错误：必须设置 KKMH_COOKIE；预演和礼包开关仅允许 0 或 1，通知开关需使用文档列出的值');
    configurationError = true;
  } else {
    for (const [i, cookie] of lines.entries()) await runAccount(cookie, i + 1, giftSetting === '1');
  }
  const failed = configurationError ? lines.length : accounts.filter(a => a.status === 'failure').length;
  const success = accounts.length - accounts.filter(a => a.status === 'failure').length;
  const exitCode = configurationError || failed ? 1 : 0;
  const status = configurationError ? 'configuration-error' : failed ? success ? 'partial-failure' : 'failure' : dryRun ? 'dry-run' : 'success';
  const body = `${NAME}\n模式：${dryRun ? '离线预演（非业务成功）' : '正式运行'}\n账号总数 ${lines.length}，成功 ${success}，失败 ${failed}，状态 ${status}`;
  const {text: _qlFooter} = await runSummaryFooter(dryRun);
  const notification = await notify((body + '\n' + _qlFooter));
  let bark = 'disabled';
  if (process.env.BARK_KEY && notificationEnabled()) {
    if (dryRun) { bark = 'dry-run'; log('Bark 通知：已离线模拟'); }
    else {
      try {
        const result = await request('https://api.day.app/push', { 'Content-Type': 'application/json' }, JSON.stringify({ title: NAME, body, device_key: process.env.BARK_KEY, ext_params: { group: NAME } }));
        if (!result || ![200, '200'].includes(result.code)) throw fail('Bark 未确认成功');
        bark = 'sent'; log('Bark 通知：已发送');
      } catch { bark = 'failed'; log('⚠️ Bark 通知失败，保留业务退出码'); }
    }
  }
  const tasks = accounts.reduce((s, a) => {
    for (const k of ['total', 'success', 'alreadyComplete', 'skipped', 'failed']) s[k] += a[k];
    return s;
  }, { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 });
  log('----------------------------------------');
  log(`任务统计：账号总数 ${lines.length}，成功 ${success}，失败 ${failed}；子任务总数 ${tasks.total}，成功 ${tasks.success}，已完成 ${tasks.alreadyComplete}，跳过 ${tasks.skipped}，失败 ${tasks.failed}`);
  log(`完成时间：${new Date().toISOString()}；总耗时 ${Date.now() - started} 毫秒；通知 ${notification}；Bark ${bark}；最终状态 ${status}`);
  if (!exitCode) log(dryRun ? 'DRY_RUN_OK：仅确认离线预演通过' : 'KKMH_SUCCESS：全部账号签到与启用的礼包任务已验证成功');
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify({ schemaVersion: 1, name: NAME, mode: dryRun ? 'dry-run' : 'live', status, verified: !dryRun && exitCode === 0, accountCount: lines.length, success, failed, tasks, accounts, notification, bark, durationMs: Date.now() - started, exitCode }));
  process.exitCode = exitCode;
  qinglongReadableLog(_qlFooter);
}
main().catch(async () => {
  log('❌ 任务内部错误，未确认业务成功');
  let notification = 'failed';
  const {text: _qlFooter} = await runSummaryFooter(true);
  try { notification = await notify((`${NAME}：账号总数 ${lines.length}，成功 0，失败 ${lines.length}，任务内部错误` + '\n' + _qlFooter)); } catch { log('⚠️ 青龙通知不可用'); }
  log(`完成时间：${new Date().toISOString()}；总耗时 ${Date.now() - started} 毫秒；最终状态 failure`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify({ schemaVersion: 1, name: NAME, mode: dryRun ? 'dry-run' : 'live', status: 'failure', verified: false, accountCount: lines.length, success: 0, failed: lines.length, accounts, notification, durationMs: Date.now() - started, exitCode: 1 }));
  process.exitCode = 1;
  qinglongReadableLog(_qlFooter);
});
