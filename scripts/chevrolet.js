// name: 雪佛兰APP签到
// cron: 55 0 * * *
/*
 * name: 雪佛兰APP签到
 * cron: 0 8 * * *
 * SPDX-License-Identifier: GPL-3.0
 * 原作者及来源：NaroisCool/naro-scripts，chevrolet.js
 * 原始说明：雪佛兰app签到；将抓包里的cpctoken放到xflCookie。
 * 本维护版本按 GPL-3.0 发布，保留上游署名。
 * Node.js >= 18，无第三方业务依赖。
 * CHEVROLET_ACCOUNTS：每行一个 cpctoken；兼容旧变量 xflCookie。
 * 在本人授权设备上抓取雪佛兰 APP 签到请求的 cpctoken 请求头值。
 * 不包含请求头名称，不使用 & 或 @ 分隔账号。签到会改变签到状态。
 * CHEVROLET_DRY_RUN=1：完全断网预演；通知调用也禁止网络。
 * 上游未提供定时配置，本版本建议每天 08:00 执行。
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "雪佛兰APP签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["CHEVROLET_DRY_RUN"] || ''));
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


const https = require('node:https');
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const TITLE = '雪佛兰APP签到';
const dryRun = process.env.CHEVROLET_DRY_RUN === '1';
const started = Date.now();
const stats = { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };
const accountsResult = [];
let credentials = [];
let configurationError = false;

function safe(value) {
  let result = String(value).replace(/[\r\n\u0000-\u001f\u007f]/g, ' ');
  for (const token of credentials) result = result.split(token).join('[凭据已隐藏]');
  return result.replace(/\b1[3-9]\d{9}\b/g, '[手机号已隐藏]');
}
function log(message) {
  qinglongReadableLog(`[${new Date().toTimeString().slice(0, 8)}] ${safe(message)}`);
}

function checkIn(token) {
  if (dryRun) throw new Error('预演禁止业务请求');
  return new Promise((resolve, reject) => {
    let done = false;
    const finish = (error, data) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      if (error) reject(error); else resolve(data);
    };
    const req = https.request('https://ctwx.sgmlink.com/api/check/submit', {
      method: 'POST',
      headers: {
        Accept: 'application/json, text/plain, */*',
        cpctoken: token,
        userType: '1',
        source: '0',
        'Accept-Language': 'zh-CN,zh-Hans;q=0.9',
        'Content-Type': 'application/json;charset=utf-8',
        Origin: 'https://ctwx.sgmlink.com',
        'User-Agent': 'Optional(Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MyChevy/7.20.0) MyChevy/7.20.0',
        Referer: 'https://ctwx.sgmlink.com/portal/',
        'Content-Length': '2'
      }
    }, res => {
      if (res.statusCode !== 200) {
        finish(new Error(`HTTP 状态 ${res.statusCode}，未确认签到成功`));
        res.destroy();
        return;
      }
      const chunks = [];
      let bytes = 0;
      res.on('data', chunk => {
        bytes += chunk.length;
        if (bytes > 65536) {
          finish(new Error('响应超过大小限制'));
          res.destroy();
        } else chunks.push(chunk);
      });
      res.on('error', () => finish(new Error('响应读取失败')));
      res.on('aborted', () => finish(new Error('响应中断')));
      res.on('end', () => {
        if (done) return;
        try { finish(null, JSON.parse(Buffer.concat(chunks).toString('utf8'))); }
        catch { finish(new Error('响应不是有效 JSON')); }
      });
    });
    const timer = setTimeout(() => {
      finish(new Error('请求超过 15 秒时限'));
      req.destroy();
    }, 15000);
    req.on('error', () => finish(new Error('网络请求失败，未确认签到成功')));
    req.end('{}');
  });
}

function verified(response) {
  // 没有可核对的业务码资料，不猜测 0、200 或消息字符串的含义。
  return !!response && typeof response === 'object' && !Array.isArray(response)
    && response.success === true;
}

function identity(response) {
  const candidates = [response, response && response.data,
    response && response.data && response.data.user];
  for (const item of candidates) {
    if (!item || typeof item !== 'object') continue;
    for (const field of ['nickname', 'nickName', 'username', 'displayName', 'publicUid']) {
      if (typeof item[field] === 'string' || typeof item[field] === 'number') {
        if (String(item[field]).trim()) return safe(item[field]);
      }
    }
  }
  return '';
}

async function notify(summary) {
  if (['0', 'false', 'no', 'off'].includes((process.env.QINGLONG_NOTIFY || '1').toLowerCase())) {
    log('⏭️ 通知已按 QINGLONG_NOTIFY 关闭');
    return 'disabled';
  }
  const dirs = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  const file = dirs.map(dir => path.resolve(dir, 'sendNotify.js')).find(p => fs.existsSync(p));
  if (!file) { log('⚠️ 未找到青龙 sendNotify.js，业务退出码保持不变'); return 'unavailable'; }
  // 通知在独立进程运行，屏蔽其原始日志；不把业务凭据传给通知器。
  const code = `
    if (process.env.NOTIFY_DRY_RUN === '1') {
      const denied = () => { throw new Error('dry-run 禁止网络'); };
      for (const name of ['http', 'https', 'http2', 'net', 'tls', 'dgram', 'dns']) {
        const mod = require('node:' + name);
        for (const key of Object.keys(mod)) if (typeof mod[key] === 'function') mod[key] = denied;
      }
      global.fetch = denied;
      const cp = require('node:child_process');
      for (const key of Object.keys(cp)) if (typeof cp[key] === 'function') cp[key] = denied;
    }
    Promise.resolve().then(() => require(process.env.NOTIFY_MODULE).sendNotify(
      process.env.NOTIFY_TITLE, process.env.NOTIFY_BODY
    )).then(() => { process.exit(0); }, () => { process.exit(1); });
  `;
  const env = { PATH: process.env.PATH || '', NOTIFY_MODULE: file,
    NOTIFY_TITLE: TITLE, NOTIFY_BODY: summary, NOTIFY_DRY_RUN: dryRun ? '1' : '0' };
  // 保留青龙通知渠道配置，但移除当前任务凭据及其别名。
  for (const [key, value] of Object.entries(process.env)) {
    if (key === 'CHEVROLET_ACCOUNTS' || key === 'xflCookie') continue;
    if (credentials.some(token => value.includes(token))) continue;
    env[key] = value;
  }
  const sent = await new Promise(resolve => {
    const child = spawn(process.execPath, ['-e', code], { env, stdio: 'ignore' });
    const timer = setTimeout(() => { child.kill('SIGKILL'); resolve(false); }, 10000);
    child.on('error', () => { clearTimeout(timer); resolve(false); });
    child.on('close', status => { clearTimeout(timer); resolve(status === 0); });
  });
  log(sent ? '✅ 通知调用完成' : '⚠️ 通知未送达，业务退出码保持不变');
  return sent ? 'sent' : (dryRun ? 'dry-run-network-blocked' : 'failed');
}

async function main() {
  log(`========== ${TITLE} ==========`);
  log(`开始时间：${new Date(started).toISOString()}；模式：${dryRun ? '断网预演' : '实际签到'}`);
  const input = process.env.CHEVROLET_ACCOUNTS !== undefined
    ? process.env.CHEVROLET_ACCOUNTS : (process.env.xflCookie || '');
  credentials = input.split(/\r?\n/).map(line => line.trim()).filter(Boolean);
  log(`账号总数：${credentials.length}`);
  if (!credentials.length) {
    configurationError = true;
    log('❌ 阶段 1 参数检查：缺少 CHEVROLET_ACCOUNTS（兼容 xflCookie）');
  }
  for (let i = 0; i < credentials.length; i++) {
    const begin = Date.now();
    const result = { account: i + 1, total: 1, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };
    stats.total++;
    log(`账号 ${i + 1} / 阶段 1：凭据格式检查`);
    try {
      // 不限制 token 中的分隔字符，仅拒绝 HTTP 请求头不允许的字符。
      if (/[^\x20-\x7e\x80-\xff]/.test(credentials[i])) throw new Error('凭据包含非法请求头字符');
      log(`✅ 参数检查通过；阶段耗时 ${Date.now() - begin} 毫秒`);
      const stageStart = Date.now();
      log(`账号 ${i + 1} / 阶段 2：${dryRun ? '模拟签到' : '提交签到'}`);
      if (dryRun) {
        result.skipped = 1;
        stats.skipped++;
        log(`✅ DRY_RUN_OK 账号 ${i + 1}：参数有效，未发送业务请求；阶段耗时 ${Date.now() - stageStart} 毫秒`);
      } else {
        const response = await checkIn(credentials[i]);
        const name = identity(response);
        if (name) log(`账号 ${i + 1} 官方身份：${name}`);
        if (!verified(response)) throw new Error('业务响应未含 success=true，未确认签到成功');
        result.success = 1;
        stats.success++;
        log(`✅ CHECKIN_SUCCESS 账号 ${i + 1}：签到成功；阶段耗时 ${Date.now() - stageStart} 毫秒`);
      }
    } catch (error) {
      result.failed = 1;
      stats.failed++;
      log(`❌ 账号 ${i + 1} 阶段失败：${error.message}；账号耗时 ${Date.now() - begin} 毫秒`);
    }
    result.elapsedMs = Date.now() - begin;
    accountsResult.push(result);
    log(`账号 ${i + 1} 统计：总任务 ${result.total}，成功 ${result.success}，已完成 ${result.alreadyComplete}，跳过 ${result.skipped}，失败 ${result.failed}；耗时 ${result.elapsedMs} 毫秒`);
  }
  const failed = accountsResult.filter(a => a.failed).length;
  const successful = accountsResult.length - failed;
  const status = configurationError ? 'configuration-error' : failed
    ? (successful ? 'partial-failure' : 'failure') : dryRun ? 'dry-run' : 'success';
  process.exitCode = configurationError || failed ? 1 : 0;
  log('----------------------------------------');
  const body = `状态：${status}；模式：${dryRun ? '断网预演（未验证业务成功）' : '实际签到'}；账号总数 ${credentials.length}，成功数 ${dryRun ? 0 : successful}，失败数 ${failed}；预演通过数 ${dryRun ? successful : 0}；子任务成功 ${stats.success}，跳过 ${stats.skipped}，失败 ${stats.failed}`;
  log(body);
  let notification;
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dryRun, timeoutMs: 3000});
  try { notification = await notify((body + '\n' + _qlRunFooter)); }
  catch { notification = 'failed'; log('⚠️ 通知异常，业务退出码保持不变'); }
  const finishTime = new Date().toISOString();
  log(`完成时间：${finishTime}；总耗时 ${Date.now() - started} 毫秒；最终状态 ${status}；通知 ${notification}`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify({ task: TITLE, mode: dryRun ? 'dry-run' : 'live',
    status, accountCount: credentials.length, successfulAccounts: dryRun ? 0 : successful,
    dryRunPassedAccounts: dryRun ? successful : 0, failedAccounts: failed,
    configurationError, tasks: stats, accounts: accountsResult, notification,
    elapsedMs: Date.now() - started, finishTime, exitCode: process.exitCode }));
  qinglongReadableLog(_qlRunFooter);
}

main().catch(() => { process.exitCode = 1; console.error('❌ 任务执行器异常，未确认业务成功'); });
