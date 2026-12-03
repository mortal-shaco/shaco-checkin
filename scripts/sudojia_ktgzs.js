// name: 开天工作室
// cron: 35 0 * * *
// SPDX-License-Identifier: MIT
'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "开天工作室";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["KTGZS_DRY_RUN"] || ''));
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

async function studioRequest(account, route, method, send) {
  const receipt = await send({route, method, headers: {
    Authorization: account.header, 'Client-Name': 'default', 'Client-Type': 'wechat--miniapp-windows',
    'Content-Type': 'application/json', 'Accept-Encoding': 'identity',
    Referer: 'https://servicewechat.com/wxa1ff7cf5ddff1da2/9/page-frame.html',
  }});
  if (receipt.code !== 0 || !receipt.data || typeof receipt.data !== 'object') throw new Error('工作室未确认业务成功');
  return receipt.data;
}

function points(value) {
  return (typeof value === 'number' && Number.isFinite(value) && value >= 0) ||
    (typeof value === 'string' && /^\d+(\.\d+)?$/.test(value));
}

const task = {
  origin: 'https://api.box.vipinfinity.com', title: '开天工作室', accountEnv: 'KTGZS_TOKEN', dryEnv: 'KTGZS_DRY_RUN',
  acceptAny2xx: true, continueAfterFailure: true,
  selectors: ['开天工作室', '3c1b078ac7332577', 'scripts/sudojia_ktgzs.js', 'sudojia_ktgzs.js'],
  steps: [
    ['验证登录并查询账号', async (account, context, send) => {
      const result = await studioRequest(account, '/user', 'GET', send);
      if (typeof result.user?.name !== 'string' || !result.user.name.trim()) throw new Error('账号身份回执缺失');
      const name = publicIdentity(result.user.name, account);
      context.authenticated = true;
      return ['success', `官方账号 ${name || '登录已确认'}`];
    }],
    ['提交每日签到', async (account, _context, send) => {
      const result = await studioRequest(account, '/sign-in', 'POST', send);
      if (!points(result.continuous_days) || !points(result.award_score)) throw new Error('签到回执缺少奖励或连续天数');
      return ['success', `新增 ${result.award_score} 分 · 连续签到 ${result.continuous_days} 天`];
    }],
    ['查询当前积分', async (account, _context, send) => {
      const result = await studioRequest(account, '/asset-records/score?page=1&per_page=20', 'GET', send);
      if (!Array.isArray(result.list) || !points(result.list[0]?.after)) throw new Error('积分记录未提供当前积分');
      return ['success', `当前积分 ${result.list[0].after}`];
    }],
  ],
};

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

const https = require('node:https');
const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');

const icons = {success: '✅ 成功', alreadyComplete: '☑️ 已完成', skipped: '⏭️ 跳过', failed: '❌ 失败'};
const enabled = new Set(['1', 'true', 'yes', 'on']);
const disabled = new Set(['0', 'false', 'no', 'off']);

function log(message) {
  qinglongReadableLog(`[${new Date().toTimeString().slice(0, 8)}] ${message}`);
}

function splitAccount(raw) {
  if (!task.separator) {
    if (!raw.trim() || /[\x00-\x1f\x7f]/.test(raw)) throw new Error('授权字段格式不正确');
    const header = raw.trim();
    return {header, secrets: [header, header.replace(/^Bearer\s+/i, '')]};
  }
  const first = raw.indexOf(task.separator);
  if (first < 1 || /[\x00-\x1f\x7f]/.test(raw)) throw new Error('账号格式不正确');
  const header = raw.slice(0, first).trim();
  const credential = task.preserveWhitespace ? raw.slice(first + 1) : raw.slice(first + 1).trim();
  if (!header || !credential || task.validate && !task.validate(header, credential)) throw new Error('账号缺少有效的必要字段');
  const secrets = [raw, header, credential, ...header.split(';').map(value => value.trim().split('=').slice(1).join('='))];
  return {header, credential, secrets: secrets.filter(Boolean)};
}

function publicIdentity(value, account) {
  if (typeof value !== 'string') return '';
  let cleaned = value.replace(/[\x00-\x1f\x7f]/g, ' ');
  for (const secret of account.secrets) cleaned = cleaned.split(secret).join('[已隐藏]');
  return cleaned.replace(/(?<!\d)1[3-9]\d{9}(?!\d)/g, '[已隐藏]').trim().slice(0, 120);
}

function serviceStopped(message) {
  return Object.assign(new Error(message), {stop: true});
}

function request({route, headers, payload, method = payload === undefined ? 'GET' : 'POST'}) {
  const url = new URL(route, task.origin);
  if (url.origin !== task.origin || url.username || url.password) return Promise.reject(new Error('请求地址与站点不符'));
  const outgoing = {'User-Agent': 'Mozilla/5.0', Accept: 'application/json', ...headers};
  if (payload !== undefined) outgoing['Content-Length'] = Buffer.byteLength(payload);
  return new Promise((resolve, reject) => {
    const send = https.request(url, {method, headers: outgoing}, response => {
      const successful = task.acceptAny2xx ? response.statusCode >= 200 && response.statusCode < 300 : response.statusCode === 200;
      if (!successful) {
        response.resume();
        reject([403, 412, 418, 429, 503].includes(response.statusCode)
          ? serviceStopped('服务要求验证或暂缓请求，请在官网核对') : new Error(`HTTP 状态 ${response.statusCode}，未确认业务完成`));
        return;
      }
      let size = 0;
      const chunks = [];
      response.on('error', () => reject(new Error('读取回执失败')));
      response.on('data', chunk => {
        size += chunk.length;
        if (size > 1_048_576) {
          response.destroy();
          reject(new Error('回执超过大小限制'));
        } else {
          chunks.push(chunk);
        }
      });
      response.on('end', () => {
        try {
          const value = JSON.parse(Buffer.concat(chunks).toString('utf8'));
          if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error();
          if (/验证码|人机验证|安全验证|风控|限流|请求频繁|too many requests|captcha/i.test(String(value.message || value.msg || ''))) {
            throw serviceStopped('服务要求验证或暂缓请求，请在官网核对');
          }
          resolve(value);
        } catch (error) {
          reject(error.stop ? error : new Error('回执格式不正确'));
        }
      });
    });
    const deadline = setTimeout(() => send.destroy(), 15000);
    send.on('close', () => clearTimeout(deadline));
    send.on('error', () => reject(new Error('HTTPS 请求失败或超时')));
    send.end(payload);
  });
}

async function runAccount(raw, index, size, dry, transport, authOnly, blocked) {
  const start = Date.now();
  const counts = {success: 0, alreadyComplete: 0, skipped: 0, failed: 0};
  log(`👤 账号 ${index}/${size}`);
  let account;
  try {
    account = splitAccount(raw);
  } catch (error) {
    counts.failed = 1;
    log('❌ 账号字段 · ' + error.message);
  }
  const context = {};
  const details = [];
  const steps = authOnly ? task.steps.slice(0, 1) : task.steps;
  for (const [index, [label, action]] of steps.entries()) {
    const time = Date.now();
    let outcome, message;
    const stop = counts.failed && (!task.continueAfterFailure || !context.authenticated);
    if (blocked || context.stop || stop || dry) {
      outcome = 'skipped';
      message = blocked || context.stop ? '服务已停止后续请求' : stop ? '前置步骤未通过' : '断网预演，未请求业务接口';
    } else {
      try {
        if (index && task.delayMs) await new Promise(resolve => setTimeout(resolve, task.delayMs));
        [outcome, message] = await action(account, context, transport);
      } catch (error) {
        outcome = 'failed';
        context.stop = Boolean(error.stop);
        message = error.message;
      }
    }
    counts[outcome]++;
    if (outcome === 'success' || outcome === 'alreadyComplete') details.push(message);
    log(`${icons[outcome]} · 阶段 ${index + 1}/${steps.length} ${label} · ${message} · 耗时 ${Date.now() - time}ms`);
  }
  log(`📊 账号 ${index} 汇总 · 耗时 ${Date.now() - start}ms`);
  log(Object.entries(counts).map(([state, value]) => `${icons[state]} ${value}`).join(' · '));
  return {account: index, details, ...counts, stopped: Boolean(context.stop), blocked,
    ok: Boolean(counts.success && !counts.failed), status: counts.failed ? 'failed' : counts.success ? 'success' : 'skipped'};
}

function panelNotify(env, body, dry) {
  const mode = (env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase();
  if (!enabled.has(mode) && mode !== 'auto') return '已关闭';
  if (mode === 'auto' && 'QINGLONG_NOTIFY_SCRIPTS' in env) {
    const selectors = env.QINGLONG_NOTIFY_SCRIPTS.split(/[,;\s]+/).filter(Boolean);
    const selected = selectors.some(selector => {
      const expression = selector.split('*').map(part => part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*');
      return task.selectors.some(name => new RegExp(`^${expression}$`).test(name));
    });
    if (!selected) return '未选中';
  }
  if (dry) return '断网预演';
  const paths = [env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts', __dirname].filter(Boolean);
  const candidates = paths.map(directory => path.resolve(directory, 'sendNotify.js'));
  const code = `
    const body = require('node:fs').readFileSync(0, 'utf8');
    Promise.resolve().then(() => require(process.argv[1]).sendNotify(process.argv[2], body))
      .then(value => { if (value === false) process.exitCode = 1; })
      .catch(() => { process.exitCode = 1; });`;
  const childEnv = Object.fromEntries(Object.entries(env).filter(([key]) => key !== task.accountEnv));
  for (const file of new Set(candidates)) {
    if (!fs.existsSync(file)) continue;
    const result = spawnSync(process.execPath, ['-e', code, file, task.title], {
      input: body, stdio: ['pipe', 'ignore', 'ignore'], timeout: 20000, env: childEnv,
    });
    return result.status === 0 ? '已发送' : '通知发送失败';
  }
  return '通知模块不可用';
}

async function main(env = process.env, transport = request, notify = panelNotify, random = qinglongRandomText,
                    authOnly = process.argv.includes('--auth-check')) {
  const at = Date.now();
  const flag = (env[task.dryEnv] || '0').trim().toLowerCase();
  const dry = enabled.has(flag);
  const rows = (env[task.accountEnv] || '').split(/\r?\n/).filter(row => row.trim());
  const configurationError = !rows.length || !dry && !disabled.has(flag);
  const results = [];
  log(`📋 ${task.title} · 开始时间 ${new Date(at).toISOString()} · ${dry ? '断网预演' : authOnly ? '只读账号检查' : '正式执行'} · 账号数 ${rows.length}`);
  if (configurationError) {
    log(`❌ 配置 · 请检查 ${task.accountEnv} 和 ${task.dryEnv}`);
  } else {
    let stopped = false;
    for (const [index, row] of rows.entries()) {
      const result = await runAccount(row, index + 1, rows.length, dry, transport, authOnly, stopped);
      stopped ||= result.stopped;
      results.push(result);
      log(`📊 账号进度 ${index + 1}/${rows.length} (${(100 * (index + 1) / rows.length).toFixed(1)}%)`);
    }
  }
  const failed = results.filter(row => row.failed > 0 || row.blocked).length;
  const passed = results.length - failed;
  const totals = Object.fromEntries(Object.keys(icons).map(key => [key, results.reduce((sum, row) => sum + row[key], 0)]));
  const status = configurationError ? 'configuration-error' : failed ? (passed ? 'partial-failure' : 'failure') : dry ? 'dry-run' : 'success';
  const success = dry ? 0 : passed;
  const rehearsed = dry ? passed : 0;
  const exitCode = configurationError || failed ? 1 : 0;
  const content = [`📊 ${task.title} · ${status} · 账号 ${rows.length} · 成功 ${success} · 失败 ${failed} · 预演 ${rehearsed}`,
    `阶段总数 ${Object.values(totals).reduce((sum, value) => sum + value, 0)} · ` +
    Object.entries(totals).map(([key, value]) => `${icons[key]} ${value}`).join(' · '),
    ...results.filter(row => row.details.length).map(row => `账号 ${row.account} · ${row.details.join(' · ')}`)];
  const {text: footer} = await random({dryRun: dry || configurationError, timeoutMs: 3000});
  const notification = await notify(env, [...content, footer].join('\n'), dry || !disabled.has(flag) && !enabled.has(flag));
  for (const line of content) log(line);
  const elapsedMs = Date.now() - at;
  log(`🏁 完成 · 耗时 ${elapsedMs}ms · 通知 ${notification}`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify({status, catalogId: '3c1b078ac7332577', mode: dry ? 'dry-run' : 'live', accounts: rows.length,
    success, failed, rehearsed, configurationError, tasks: totals, results, notification, exitCode, elapsedMs}));
  qinglongReadableLog(footer);
  return exitCode;
}

if (require.main === module) {
  main().then(code => { process.exitCode = code; }).catch(() => { process.exitCode = 1; });
}
module.exports = {main};
