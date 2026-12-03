// name: FL 自动登录签到
// cron: 52 10 * * *
/**
 * name: FL 自动登录签到
 * cron: 0 9 * * *
 * SPDX-License-Identifier: GPL-3.0
 * 上游：xpsu/fl-checkin，checkin.ts
 * https://github.com/xpsu/fl-checkin/tree/f2256b8f8c864722831e6bff88f1ee607b2ba7da
 * 原始说明：优雅的自动登录+签到脚本 (TypeScript 版)
 * 原始运行说明：npm start (需要 Node.js 24+)；维护版使用 Node.js 18+ 直接运行。
 * FL_ACCOUNTS：每行 邮箱|密码，仅按第一个 | 分割，密码中的后续 | 原样保留。
 * 在 https://flzt.org 注册或使用现有登录邮箱和密码，无需抓包。
 * 兼容 USER_EMAIL / USER_PASSWORD，同为多行时按行配对；优先 FL_ACCOUNTS。
 * FL_DRY_RUN=1 完全断网预演（包括通知）；QINGLONG_NOTIFY=0 关闭通知。
 * PUSHPLUS_TOKEN：可选，在 PushPlus 官网个人中心获取，仅用于脱敏签到结果推送。
 * 原源码未提供 cron；此处建议每天 09:00，青龙中可调整。
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "FL 自动登录签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["FL_DRY_RUN"] || ''));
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

const path = require('node:path');
const fs = require('node:fs');
const { execFile } = require('node:child_process');
const TITLE = 'FL 自动登录签到';
const CATALOG = '669a029282a2f49e';
const BASE = 'https://flzt.org';
const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.7727.117 Safari/537.36';
const dry = process.env.FL_DRY_RUN === '1';
const started = Date.now();
const log = text => qinglongReadableLog(`[${new Date().toLocaleTimeString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false })}] ${text}`);
const lines = value => (value || '').split(/\r?\n/).filter(x => x.trim() !== '');
const stats = () => ({ total: 2, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 });

function accounts() {
  if (process.env.FL_ACCOUNTS !== undefined) {
    return lines(process.env.FL_ACCOUNTS).map(line => {
      const pos = line.indexOf('|');
      return pos < 1 ? { invalid: true } : { email: line.slice(0, pos).trim(), password: line.slice(pos + 1) };
    });
  }
  const emails = lines(process.env.USER_EMAIL);
  const passwords = lines(process.env.USER_PASSWORD);
  return Array.from({ length: Math.max(emails.length, passwords.length) }, (_, i) => ({ email: emails[i]?.trim(), password: passwords[i] }));
}

// 独立实现 HTTP；超时涵盖响应体，限制体积，禁止携带凭据跟随重定向。
async function request(url, options, retries = 0) {
  for (let attempt = 0; ; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 10000);
    try {
      const res = await fetch(url, { ...options, redirect: 'error', signal: controller.signal });
      if ((res.status === 429 || res.status >= 500) && attempt < retries) {
        await res.body?.cancel();
        log('⚠️ 登录暂时不可用，进行一次重试');
        continue;
      }
      if (res.status >= 500 || res.status === 429) throw new Error(`HTTP ${res.status}`);
      let size = 0;
      const chunks = [];
      for await (const chunk of res.body || []) {
        size += chunk.length;
        if (size > 262144) { controller.abort(); throw new Error('响应体超出限制'); }
        chunks.push(Buffer.from(chunk));
      }
      let json;
      try { json = JSON.parse(Buffer.concat(chunks).toString('utf8')); }
      catch { throw new Error('接口响应不是有效 JSON'); }
      if (!json || typeof json !== 'object' || Array.isArray(json)) throw new Error('接口响应结构无效');
      return { ok: res.ok, status: res.status, json };
    } catch (error) {
      if (attempt < retries) { log('⚠️ 登录请求异常，进行一次重试'); continue; }
      // 不传播网络库异常、响应或请求参数，避免意外回显凭据。
      if (controller.signal.aborted) throw new Error('请求超时或响应体超限');
      if (/^(HTTP \d{3}|响应体超出限制|接口响应不是有效 JSON|接口响应结构无效)$/.test(error.message)) throw error;
      throw new Error('网络请求失败');
    } finally { clearTimeout(timer); }
  }
}

function identity(data, account, token = '') {
  if (!data || typeof data !== 'object') return;
  const item = ['nickname', 'username', 'display_name', 'public_uid', 'uid'].find(key => typeof data[key] === 'string' || typeof data[key] === 'number');
  if (!item) return;
  const value = String(data[item]);
  // 不输出手机号、邮箱、设备标识或凭据；非敏感官方身份按原值展示。
  if (value.includes('@') || /(?:\+?86[- ]?)?1[3-9]\d{9}/.test(value) || /[\r\n\x00-\x1f]/.test(value) ||
      [account.email, account.password, token, data.token].some(secret => secret && value.includes(secret))) return;
  log(`账号身份（${item}）：${value}`);
}

async function runAccount(account, index) {
  const begin = Date.now();
  const result = { account: index + 1, status: 'failure', ...stats() };
  let stage = 1;
  let stageStart = Date.now();
  log(`账号 ${index + 1} / 阶段 1：校验参数并登录`);
  try {
    if (account.invalid || !account.email || !account.password || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(account.email)) throw new Error('账号配置无效，请检查邮箱及密码配对');
    if (dry) {
      result.skipped = 2;
      result.status = 'dry-run';
      log(`⏭️ 阶段 1 校验通过，跳过登录（${Date.now() - stageStart}ms）`);
      log('⏭️ 阶段 2：跳过签到；DRY_RUN_OK，无网络请求');
      return result;
    }
    const login = await request(`${BASE}/api/v1/passport/auth/login`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'User-Agent': UA },
      body: JSON.stringify({ email: account.email, password: account.password })
    }, 1);
    const auth = login.json.data?.auth_data;
    if (!login.ok || login.json.status !== 'success' || typeof auth !== 'string' || !auth.trim() || /[\r\n]/.test(auth)) throw new Error('登录未获业务成功或有效授权，请检查凭据');
    result.success++;
    log(`✅ 阶段 1 登录成功（${Date.now() - stageStart}ms）`);
    identity(login.json.data, account, auth);
    stage = 2;
    stageStart = Date.now();
    log('阶段 2：执行签到');
    // 签到改变状态，不自动重放请求，避免响应丢失时重复变更。
    const response = await request(`${BASE}/api/v1/user/checkIn`, { headers: { authorization: auth, 'User-Agent': UA } });
    const json = response.json;
    const data = json.data;
    if (response.ok && json.status === 'success' && data &&
        ['string', 'number'].includes(typeof data.reward_mb) && String(data.reward_mb).trim() !== '' && Number.isFinite(Number(data.reward_mb)) && Number(data.reward_mb) >= 0 &&
        typeof data.total_checkin_traffic === 'number' && Number.isFinite(data.total_checkin_traffic) && data.total_checkin_traffic >= 0) {
      result.success++;
      result.status = 'success';
      result.rewardMB = Number(data.reward_mb);
      result.totalGB = (data.total_checkin_traffic / 1024 ** 3).toFixed(2);
      log(`✅ 阶段 2 签到成功：获得 ${result.rewardMB} MB，累计签到流量 ${result.totalGB} GB（${Date.now() - stageStart}ms）`);
      identity(data, account, auth);
    } else if ((response.ok || response.status === 400) && json.status === 'fail' && typeof json.message === 'string' && json.message.toLowerCase().includes('already checked in')) {
      result.alreadyComplete++;
      result.status = 'already-complete';
      log(`☑️ 阶段 2 今日已签到（${Date.now() - stageStart}ms）`);
    } else throw new Error('签到未获明确业务成功，请检查服务状态或凭据');
  } catch (error) {
    result.failed++;
    result.skipped = 2 - result.success - result.alreadyComplete - result.failed;
    result.status = stage === 1 && (account.invalid || !account.email || !account.password || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(account.email)) ? 'configuration-error' : 'failure';
    log(`❌ 阶段 ${stage}：${error.message}（${Date.now() - stageStart}ms）`);
  } finally {
    result.durationMs = Date.now() - begin;
    log(`账号 ${index + 1} 统计：总任务 ${result.total}，成功 ${result.success}，已完成 ${result.alreadyComplete}，跳过 ${result.skipped}，失败 ${result.failed}，耗时 ${result.durationMs}ms`);
  }
  return result;
}

function notifyEnabled() {
  const mode = (process.env.QINGLONG_NOTIFY || 'auto').toLowerCase();
  if (['0', 'false', 'no', 'off'].includes(mode)) return false;
  if (['1', 'true', 'yes', 'on'].includes(mode)) return true;
  const selection = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (selection === undefined) return false; // listed-only；当前来源没有内置通知名单。
  const filename = path.basename(__filename);
  const relative = __filename.replace(/^.*\/scripts\//, '').replaceAll(path.sep, '/');
  return selection.split(/[,;\s]+/).filter(Boolean).some(selector => {
    const re = new RegExp('^' + selector.split('*').map(s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*') + '$');
    return [CATALOG, filename, relative].some(value => re.test(value));
  });
}

function child(command, args) {
  return new Promise(resolve => execFile(command, args, { timeout: 15000, maxBuffer: 65536 }, error => resolve(!error)));
}

async function notify(body) {
  if (dry) { log('⏭️ 通知：断网预演，仅本地生成脱敏摘要'); return 'dry-run'; }
  let ql = 'disabled';
  if (notifyEnabled()) {
    ql = 'unavailable';
    const dirs = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
    for (const dir of dirs) {
      const js = path.join(dir, 'sendNotify.js');
      const py = path.join(dir, 'notify.py');
      if (fs.existsSync(js)) {
        const code = 'Promise.resolve().then(()=>require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).then(()=>process.exit(0)).catch(()=>process.exit(1))';
        if (await child(process.execPath, ['-e', code, js, TITLE, body])) { ql = 'sent'; break; }
        ql = 'failed';
      }
      if (fs.existsSync(py)) {
        const code = 'import sys; sys.path.insert(0,sys.argv[1]); import notify; notify.send(sys.argv[2],sys.argv[3])';
        if (await child('python3', ['-c', code, dir, TITLE, body])) { ql = 'sent'; break; }
        ql = 'failed';
      }
    }
    log(`${ql === 'sent' ? '✅' : '⚠️'} 青龙通知：${ql}，不影响业务退出码`);
  } else log('⏭️ 青龙通知：未启用或未在通知名单中');
  let pushplus = 'disabled';
  if (process.env.PUSHPLUS_TOKEN && !['0', 'false', 'no', 'off'].includes((process.env.QINGLONG_NOTIFY || '').toLowerCase())) {
    try {
      const response = await request('https://www.pushplus.plus/send', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token: process.env.PUSHPLUS_TOKEN, title: TITLE, content: body, template: 'txt' })
      });
      pushplus = response.ok && response.json.code === 200 ? 'sent' : 'failed';
    } catch { pushplus = 'failed'; }
    log(`${pushplus === 'sent' ? '✅' : '⚠️'} PushPlus 通知：${pushplus}，不影响业务退出码`);
  }
  return { qinglong: ql, pushplus };
}

async function main() {
  const all = accounts();
  log(`========== ${TITLE} ==========`);
  log(`🚀 开始时间：${new Date(started).toISOString()}；模式：${dry ? '断网预演' : '正式执行'}；账号数：${all.length}`);
  const results = [];
  if (!all.length) log('❌ 配置错误：请设置 FL_ACCOUNTS，或兼容的 USER_EMAIL / USER_PASSWORD');
  for (let i = 0; i < all.length; i++) results.push(await runAccount(all[i], i));
  const failed = results.filter(r => ['failure', 'configuration-error'].includes(r.status)).length;
  const succeeded = results.length - failed;
  const exitCode = failed || !all.length ? 1 : 0;
  process.exitCode = exitCode;
  const status = !all.length ? 'configuration-error' : failed ? (succeeded ? 'partial-failure' : 'failure') : dry ? 'dry-run' : 'success';
  const subtasks = results.reduce((total, row) => {
    for (const key of Object.keys(total)) total[key] += row[key];
    return total;
  }, { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 });
  const body = `账号总数 ${all.length}，成功 ${succeeded}，失败 ${failed}；状态 ${status}。\n` + results.map(r => `账号 ${r.account}：${r.status}${r.rewardMB !== undefined ? `，奖励 ${r.rewardMB} MB，累计 ${r.totalGB} GB` : ''}`).join('\n');
  let notification;
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dry, timeoutMs: 3000});
  try { notification = await notify((body + '\n' + _qlRunFooter)); } catch { notification = 'failed'; log('⚠️ 通知不可用，保留业务退出码'); }
  log('----------------------------------------');
  log(body);
  log(`子任务统计：总数 ${subtasks.total}，成功 ${subtasks.success}，已完成 ${subtasks.alreadyComplete}，跳过 ${subtasks.skipped}，失败 ${subtasks.failed}`);
  log(`完成时间：${new Date().toISOString()}；总耗时：${Date.now() - started}ms；最终状态：${status}；通知状态：${JSON.stringify(notification)}`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify({ applicationKey: 'fl', mode: dry ? 'dry-run' : 'live', status, accounts: all.length, succeeded, failed, subtasks, results, notification, durationMs: Date.now() - started, exitCode }));
  qinglongReadableLog(_qlRunFooter);
}
main().catch(() => {
  process.exitCode = 1;
  log('❌ 任务发生本地执行异常');
});
