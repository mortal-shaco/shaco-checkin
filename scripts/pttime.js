// name: PTTime 每日签到
// cron: 27 9 * * *
/**
 * name: PTTime 每日签到
 * cron: 27 9 * * *
 * qinglong-notification-tasks: 每日签到
 * SPDX-License-Identifier: MIT
 * 改编自 nashaofu/qinglong 的 src/pttime.ts（4f65180970baad2667aaab6f809cb4300ac12d68）。
 * 签到统计字段参考 xqy0213/script 的 pttime.js（64301325a938956d92d40ea631f4439956d159ca）。
 * 作者：xuyan（2023-12-19）
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "PTTime 每日签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["PTTIME_DRY_RUN"] || ''));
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
const path = require('node:path');
const fs = require('node:fs');

const TITLE = 'PTTime 每日签到';
const TASK = '每日签到';
const CATALOG_ID = 'df72de6eea6dab90';
const ATTENDANCE_URL = 'https://www.pttime.org/attendance.php';
const LOGIN_EXPIRED = '登录已过期，请更新 PTTIME_COOKIE';
const ENABLED = new Set(['1', 'true', 'yes', 'on']);
const ICON = { success: '✅', already_complete: '☑️', skipped: '⏭️', failed: '❌' };
const RESULT_EXCLUDED = new Set(['script', 'style', 'template', 'noscript', 'aside', 'nav', 'header', 'footer', 'blockquote', 'dialog']);
const VOID_HTML = new Set(['area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr']);
const STATISTIC_LABELS = {
  totalSignIns: '累计签到次数',
  consecutiveDays: '连续签到天数',
  firstSignIn: '首次签到时间',
  todaySignIn: '今日签到时间',
  todayReward: '今日签到魔力值',
  bonusBalance: '总魔力值',
  totalLevel: '总签到等级',
  consecutiveLevel: '连续签到等级',
};

function log(message) {
  qinglongReadableLog(`[${new Date().toTimeString().slice(0, 8)}] ${message}`);
}

function isSiteLoginPath(value) {
  if (!value) return false;
  try {
    const url = new URL(value, ATTENDANCE_URL);
    return url.origin === new URL(ATTENDANCE_URL).origin && !url.username && !url.password &&
      /^\/(?:login|takelogin)\.php$/i.test(url.pathname);
  } catch {
    return false;
  }
}

function readPage(cookie) {
  return new Promise((resolve) => {
    const finish = (result) => {
      clearTimeout(deadline);
      resolve(result);
    };
    // 使用完整请求时限，避免连接或慢速响应一直占用任务。
    const deadline = setTimeout(() => {
      finish({ error: '请求超时' });
      request.destroy();
    }, 15000);
    let request;
    try {
      request = https.get(ATTENDANCE_URL, {
        headers: { Cookie: cookie, Accept: 'text/html', 'Accept-Encoding': 'identity' },
      }, (response) => {
        response.on('error', () => finish({ error: '响应读取失败' }));
        response.on('aborted', () => finish({ error: '响应中断' }));
        // 不跟随跳转，也不重试可能已生效的签到请求。
        if (response.statusCode !== 200) {
          const login = response.statusCode >= 300 && response.statusCode < 400 &&
            isSiteLoginPath(response.headers?.location);
          finish({ error: login ? LOGIN_EXPIRED : `站点返回 HTTP ${response.statusCode}` });
          response.destroy();
          return;
        }
        const chunks = [];
        let size = 0;
        response.on('data', (chunk) => {
          size += chunk.length;
          if (size > 1024 * 1024) {
            finish({ error: '站点响应过大' });
            response.destroy();
            return;
          }
          chunks.push(chunk);
        });
        response.on('end', () => finish({ html: Buffer.concat(chunks).toString('utf8') }));
      });
      request.on('error', () => finish({ error: '无法完成站点请求' }));
    } catch {
      finish({ error: '无法建立站点请求' });
    }
  });
}

function decodeHtml(text) {
  const named = new Map([['amp', '&'], ['lt', '<'], ['gt', '>'], ['quot', '"'], ['apos', "'"], ['nbsp', ' ']]);
  return text.replace(/&(#x[0-9a-f]+|#\d+|amp|lt|gt|quot|apos|nbsp);/gi, (entity, value) => {
    const key = value.toLowerCase();
    if (key[0] !== '#') return named.get(key);
    const code = key[1] === 'x' ? Number.parseInt(key.slice(2), 16) : Number(key.slice(1));
    return code <= 0x10ffff ? String.fromCodePoint(code) : entity;
  });
}

function textOf(html) {
  return decodeHtml(html.replace(/<[^>]*>/g, '')).replace(/\s+/g, ' ').trim();
}

function tagAttributes(tag) {
  const attrs = new Map();
  for (const field of tag.matchAll(/([^\s=<>/]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g)) {
    attrs.set(field[1].toLowerCase(), decodeHtml(field[2] ?? field[3] ?? field[4] ?? ''));
  }
  return attrs;
}

function visibleResultMarkup(html) {
  const output = [];
  const excluded = [];
  let offset = 0;
  const tokens = /<!--[\s\S]*?(?:-->|$)|<(\/?)([a-z][a-z0-9:-]*)\b((?:[^'"<>]|"[^"]*"|'[^']*')*)>/gi;
  for (const token of html.matchAll(tokens)) {
    if (!excluded.length) output.push(html.slice(offset, token.index));
    offset = token.index + token[0].length;
    if (!token[2]) continue;
    const tag = token[2].toLowerCase();
    if (token[1]) {
      if (!excluded.length) output.push(token[0]);
      else {
        const index = excluded.lastIndexOf(tag);
        if (index !== -1) excluded.length = index;
      }
      continue;
    }
    const attrs = tagAttributes(token[3]);
    const hidden = RESULT_EXCLUDED.has(tag) || attrs.has('hidden') ||
      (tag === 'details' && !attrs.has('open')) ||
      attrs.get('aria-hidden')?.trim().toLowerCase() === 'true' ||
      /\b(?:display\s*:\s*none|visibility\s*:\s*(?:hidden|collapse))\b/i.test(attrs.get('style') ?? '') ||
      /(?:^|\s)(?:hidden|invisible|d-none|sr-only)(?:\s|$)/i.test(attrs.get('class') ?? '');
    if (!excluded.length && !hidden) output.push(token[0]);
    // 在 HTML 中，尾随斜线不关闭 div 等非空元素。
    if ((hidden || excluded.length) && !VOID_HTML.has(tag)) excluded.push(tag);
  }
  if (!excluded.length) output.push(html.slice(offset));
  return output.join('');
}

function hasLoginForm(page) {
  const forms = page.matchAll(/<form\b([^>]*)>([\s\S]*?)<\/form\s*>/gi);
  for (const [, form, body] of forms) {
    if (!isSiteLoginPath(tagAttributes(form).get('action'))) continue;
    if ([...body.matchAll(/<input\b([^>]*)>/gi)].some(([, input]) =>
      tagAttributes(input).get('type')?.toLowerCase() === 'password')) return true;
  }
  return false;
}

function attendanceResult(page) {
  // NexusPHP 的结果消息位于结果标题紧接的表格文本单元格中。不要使用导航、公告或孤立标题。
  const results = [];
  for (const heading of page.matchAll(/<h2\b[^>]*>([\s\S]*?)<\/h2\s*>/gi)) {
    const label = textOf(heading[1]);
    if (label !== '签到成功' && label !== '抱歉') continue;
    const next = page.slice(heading.index + heading[0].length);
    const table = next.match(/^\s*<table\b[^>]*>([\s\S]*?)<\/table\s*>/i)?.[1];
    if (table === undefined) return null;
    const cells = [...table.matchAll(/<td\b([^>]*)>([\s\S]*?)<\/td\s*>/gi)]
      .filter(([, attrs]) => tagAttributes(attrs).get('class')?.split(/\s+/).includes('text'));
    if (cells.length !== 1) return null;
    const details = textOf(cells[0][2]);
    if (label === '签到成功') {
      const receipt = details.match(/^(?:这是您的第\s*(\d{1,9})\s*次签到[，,。 ]+)?(?:已连续签到\s*(\d{1,9})\s*天[，,。 ]+)?本次签到获得\s*(\d{1,9}(?:\.\d{1,4})?)\s*(?:个|点)?\s*魔力值[。！!]?$/);
      if (!receipt) return null;
      const [, totalSignIns, consecutiveDays, reward] = receipt;
      results.push({ status: 'success', message: `签到成功，获得 ${reward} 魔力值`, details: { totalSignIns, consecutiveDays } });
    } else if (/^您今天已经签到过了(?:[，,]\s*请勿重复刷新)?[。！!]?$/u.test(details)) {
      results.push({ status: 'already_complete', message: '站点确认今日已签到' });
    } else return null;
  }
  return results.length === 1 ? results[0] : null;
}

function accountInfo(page) {
  return page.match(/<(td|div)\b[^>]*\bid\s*=\s*(?:"info_block"|'info_block')[^>]*>([\s\S]*?)<\/\1\s*>/i)?.[2] ?? '';
}

function accountName(info) {
  // 只读取登录信息栏中明确指向当前账号的个人资料链接。
  const profiles = [...info.matchAll(/<a\b[^>]*\bhref\s*=\s*(["'])(?:\/|https:\/\/www\.pttime\.org\/)?userdetails\.php\?id=\d+\1[^>]*>([\s\S]*?)<\/a\s*>/gi)];
  if (profiles.length !== 1) return undefined;
  const name = decodeHtml(profiles[0][2].replace(/<[^>]*>/g, '')).trim();
  if (!name || /[\x00-\x1f\x7f\u2028\u2029]|(?:^|\D)1[3-9]\d{9}(?:\D|$)/u.test(name)) return undefined;
  return name;
}

function uniqueCapture(text, pattern) {
  const values = new Set([...text.matchAll(pattern)].map((match) => match[1].trim()));
  return values.size === 1 ? values.values().next().value : undefined;
}

function attendanceStatistics(page, info, result) {
  // 只在已确认的签到页面读取明确标注的数值和等级。缺失或相互冲突的字段不作推断。
  const tier = String.raw`\p{Script=Han}{1,20}(?: ?\d{1,4})?`;
  const validTier = new RegExp(`^${tier}$`, 'u');
  const boldWithTitle = page.replace(/((?:总签到等级|连续等级)\s*[:：]\s*)<b\b((?:[^'"<>]|"[^"]*"|'[^']*')*)>[\s\S]*?<\/b\s*>/gi,
    (markup, label, attrs) => {
      const title = tagAttributes(attrs).get('title')?.trim();
      return title && validTier.test(title) ? label + title : markup;
    });
  const text = decodeHtml(boldWithTitle.replace(/<\/?[a-z][a-z0-9:-]*\b(?:[^'"<>]|"[^"]*"|'[^']*')*>/gi, (tag) =>
    /^<\/?(?:br|td|tr|div|p|li|h[1-6])\b/i.test(tag) ? '\n' : '')).replace(/[^\S\n]+/g, ' ');
  const read = (label, value, unit = '') => uniqueCapture(text,
    new RegExp(String.raw`(?:^|[\s，。；])(?:${label})\s*[：:]\s*(${value})${unit}(?=\s*(?:$|\n|[。；，]))`, 'gu'));
  const date = String.raw`\d{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01]) (?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d`;
  const todaySignIn = read('(?:今日)?签到时间', date) ?? uniqueCapture(text,
    new RegExp(String.raw`(?:^|[\s，。；])时间\s*[：:]\s*(${date})(?=[\s，。；]*(?:获得魔力值|连续天数)\s*[：:])`, 'gu'));
  const bonus = /^(?:\d{1,3}(?:,\d{3}){1,3}|\d{1,12})(?:\.\d{1,4})?$/;
  const balances = [];
  for (const [, label, value] of info.matchAll(/\[\s*<a\b[^>]*>([\s\S]*?)<\/a\s*>\s*\]\s*[:：]([^[]*)/gi)) {
    if (textOf(label) !== '使用&说明') continue;
    const balance = textOf(value.replace(/<a\b[^>]*>[\s\S]*?<\/a\s*>/gi, ''));
    if (bonus.test(balance)) balances.push(balance);
  }
  const fields = {
    ...result.details,
    consecutiveDays: result.details?.consecutiveDays ?? read('连续天数', String.raw`\d{1,9}`, String.raw`(?:[^\S\n]*天)?`),
    firstSignIn: read('第一次签到', date),
    todaySignIn,
    todayReward: result.status === 'already_complete' ? read('获得魔力值', String.raw`\d{1,9}(?:\.\d{1,4})?`) : undefined,
    bonusBalance: new Set(balances).size === 1 ? balances[0] : undefined,
    totalLevel: read('总签到等级', tier),
    consecutiveLevel: read('连续等级', tier),
  };
  return Object.fromEntries(Object.entries(fields).filter(([, value]) => value !== undefined));
}

function checkPage(html) {
  const visible = visibleResultMarkup(html);
  const head = visible.match(/<head\b[^>]*>([\s\S]*?)<\/head\s*>/i);
  const title = textOf(head?.[1].match(/<title\s*>([^<]*)<\/title\s*>/i)?.[1] ?? '');
  const page = head ? visible.slice(head.index + head[0].length) : visible;
  if (html.trim() === 'err cookie' || /^PTT\s*::\s*(?:登录|登入)(?:\s*[-–—]\s*.*)?$/u.test(title) || hasLoginForm(page)) {
    return { status: 'failed', message: LOGIN_EXPIRED };
  }
  if (!/^PTT\s*::\s*签到(?:\s*[-–—]\s*.*)?$/u.test(title)) {
    return { status: 'failed', message: '站点返回了无法识别的签到页面' };
  }

  const info = accountInfo(page);
  const identity = accountName(info);
  const errorHeading = [...page.matchAll(/<h[1-6]\b[^>]*>([\s\S]*?)<\/h[1-6]\s*>/gi)]
    .some(([, heading]) => /^(?:签到失败|请先登录|请登录后签到|服务(?:暂时?)?不可用|访问受限|403\b|404\b|5\d\d\b)/u.test(textOf(heading)));
  if (errorHeading) return { status: 'failed', message: '站点返回登录或服务错误', identity };
  const result = attendanceResult(page);
  if (!result) return { status: 'failed', message: '签到结果未获明确确认', identity };
  const details = attendanceStatistics(page, info, result);
  return { ...result, identity, details };
}

async function attend(cookie, dryRun) {
  if (!/^[!#$%&'*+\-.^_`|~\w]+=/u.test(cookie) || /[^\x20-\x7e\x80-\xff]/u.test(cookie)) {
    return { status: 'failed', message: 'Cookie 格式错误，请粘贴请求的 Cookie 值' };
  }
  if (dryRun) return { status: 'skipped', message: '离线预演已验证 Cookie 格式，跳过站点签到' };
  const page = await readPage(cookie);
  if (page.error) return { status: 'failed', message: page.error };
  return checkPage(page.html);
}

function notificationEnabled() {
  const gate = (process.env.QINGLONG_NOTIFY ?? 'auto').trim().toLowerCase();
  if (gate !== 'auto' && !ENABLED.has(gate)) return false;

  const rawSelection = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (rawSelection === undefined) return ENABLED.has(gate);
  const filename = path.basename(__filename);
  const marker = `${path.sep}scripts${path.sep}`;
  const scriptsIndex = __filename.lastIndexOf(marker);
  const relative = scriptsIndex < 0 ? filename : __filename.slice(scriptsIndex + marker.length);
  return rawSelection.split(/[,;\s]+/).some((selector) => {
    if (['*', CATALOG_ID, filename, relative].includes(selector)) return true;
    if (!selector) return false;
    if (typeof path.matchesGlob === 'function') return path.matchesGlob(filename, selector);
    if (!/[*?]/.test(selector)) return false;
    const pattern = selector.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*+/g, '.*').replace(/\?/g, '.');
    return new RegExp(`^${pattern}$`, 'u').test(filename);
  });
}

async function notify(body, dryRun) {
  if (dryRun) return '离线预演，未发送';
  let deadline;
  try {
    if (!notificationEnabled()) return '未启用';
    let send;
    if (typeof globalThis.QLAPI?.systemNotify === 'function') {
      send = () => globalThis.QLAPI.systemNotify({ title: TITLE, content: body });
    } else {
      const dirs = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'];
      for (const directory of dirs.filter(Boolean)) {
        const file = path.resolve(directory, 'sendNotify.js');
        if (!fs.existsSync(file)) continue;
        const notifier = require(file);
        const sendNotify = typeof notifier === 'function' ? notifier : notifier?.sendNotify;
        if (typeof sendNotify !== 'function') continue;
        send = () => sendNotify(TITLE, body);
        break;
      }
    }
    if (!send) return '通知接口不可用';
    const timeout = new Promise((_, reject) => {
      deadline = setTimeout(reject, 8000);
    });
    const delivery = await Promise.race([send(), timeout]);
    if (delivery === false || (delivery?.code !== undefined && Number(delivery.code) !== 200)) {
      return '发送失败';
    }
    return '已发送';
  } catch {
    return '发送失败';
  } finally {
    clearTimeout(deadline);
  }
}

function statistics(counts) {
  return `成功 ${counts.success}，已完成 ${counts.already_complete}，跳过 ${counts.skipped}，失败 ${counts.failed}`;
}

function resultLine({ message, details }) {
  const fields = Object.entries(details ?? {}).map(([key, value]) => `${STATISTIC_LABELS[key]} ${value}`);
  return [message, ...fields].join('｜');
}

async function main() {
  const started = new Date();
  const dryRun = ENABLED.has((process.env.PTTIME_DRY_RUN ?? '').trim().toLowerCase());
  const cookies = (process.env.PTTIME_COOKIE ?? '').split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  const counts = { success: 0, already_complete: 0, skipped: 0, failed: 0 };
  const results = [];

  qinglongReadableLog(`========== ${TITLE} ==========`);
  log(`🚀 开始时间 ${started.toLocaleString('zh-CN', { hour12: false })}｜模式 ${dryRun ? '离线预演' : '正式运行'}`);
  log(`阶段 1/3 检查配置｜账号 ${cookies.length} 个`);
  const configError = cookies.length === 0;
  if (configError) log('❌ 缺少 PTTIME_COOKIE，请每行填写一个账号的 Cookie');
  const executionStarted = Date.now();
  log(`阶段 1/3 检查配置完成｜耗时 ${executionStarted - started} 毫秒`);
  log('阶段 2/3 逐账号执行');
  for (const [index, cookie] of cookies.entries()) {
    const account = index + 1;
    const accountStarted = Date.now();
    log(`账号 ${account}/${cookies.length}｜步骤 1/1 ${TASK}`);
    const { status, message, identity, details } = await attend(cookie, dryRun);
    counts[status]++;
    const result = { account, status, message };
    if (details && Object.keys(details).length) result.details = details;
    results.push(result);
    log(`${ICON[status]} 账号 ${account}${identity ? `（${identity}）` : ''}｜${TASK}｜${resultLine(result)}｜耗时 ${Date.now() - accountStarted} 毫秒`);
    const accountCounts = { success: 0, already_complete: 0, skipped: 0, failed: 0, [status]: 1 };
    log(`账号 ${account} 统计｜总任务 1，${statistics(accountCounts)}｜耗时 ${Date.now() - accountStarted} 毫秒`);
  }
  const summaryStarted = Date.now();
  log(`阶段 2/3 逐账号执行完成｜耗时 ${summaryStarted - executionStarted} 毫秒`);
  log('阶段 3/3 汇总结果');

  const accounts = { total: cookies.length, success: counts.success + counts.already_complete, skipped: counts.skipped, failed: counts.failed };
  const accountLine = `账号共 ${accounts.total} 个，成功 ${accounts.success}，跳过 ${accounts.skipped}，失败 ${accounts.failed}`;
  const taskLine = `${TASK}｜${statistics(counts)}`;
  const lines = [accountLine, taskLine, ...results.map((result) => `账号 ${result.account}｜${resultLine(result)}`)];
  if (configError) lines.push('配置错误，请设置 PTTIME_COOKIE');

  const failed = configError || counts.failed > 0;
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dryRun, timeoutMs: 3000});
  const notification = await notify((lines.join('\n') + '\n' + _qlRunFooter), dryRun);
  process.exitCode = failed ? 1 : 0;
  const finished = new Date();
  const status = configError ? 'configuration-error' : failed ? (accounts.success ? 'partial-failure' : 'failure') : dryRun ? 'dry-run' : 'success';
  qinglongReadableLog('----------------------------------------');
  log(accountLine);
  log(taskLine);
  log(`阶段 3/3 汇总结果完成｜耗时 ${finished - summaryStarted} 毫秒`);
  log(`结束时间 ${finished.toLocaleString('zh-CN', { hour12: false })}｜总耗时 ${finished - started} 毫秒｜通知 ${notification}`);
  log(`最终状态 ${failed ? '失败' : dryRun ? '离线预演完成' : '成功'}`);
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify({ status, mode: dryRun ? 'dry-run' : 'live', accounts, task_details: { [TASK]: counts }, results, notification })}`);
  qinglongReadableLog(_qlRunFooter);
}

main();
