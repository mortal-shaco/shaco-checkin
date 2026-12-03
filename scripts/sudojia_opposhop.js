// name: OPPO商城每日签到与任务领奖
// cron: 12,46 0,10 * * *
// SPDX-License-Identifier: MIT
// qinglong-notification-tasks: 会员身份,签到状态与天数,官方任务状态,已符合条件累计奖励
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "OPPO商城每日签到与任务领奖";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["OPPOSHOP_DRY_RUN"] || '') && /^(?:1|true|yes|on)$/i.test(process.env["HEYTAP_DRY_RUN"] || ''));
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

const https = require('node:https');
const {createHash} = require('node:crypto');
const {spawn} = require('node:child_process');
const {existsSync,readFileSync,statSync} = require('node:fs');
const path = require('node:path');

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

const TITLE = 'OPPO商城每日签到与任务领奖';
const CATALOG = '11bf36237211e761';
const ORIGIN = 'https://hd.opposhop.cn';
const HEYTAP_ORIGIN = 'https://store.oppo.com';
const HEYTAP_CENTER = '/cn/oapi/credits/web/credits/show';
const HEYTAP_MEMBER = '/cn/oapi/users/web/member/check';
const API = '/api/cn/oapi/marketing/';
const LANDING = '/bp/b371ce270f7509f0?nightModelEnable=true&us=wode&um=qiandaobanner';
const LOGIN = API + 'task/isLogin';
const MEMBER = '/api/cn/oapi/users/web/member/check';
const DETAIL = API + 'cumulativeSignIn/getSignInDetail';
const TASKS = API + 'task/queryTaskList';
const AWARD = API + 'cumulativeSignIn/drawCumulativeAward';
const READS = new Set([LOGIN, MEMBER, DETAIL, TASKS]);
const HEYTAP_READS = new Set([HEYTAP_CENTER, HEYTAP_MEMBER]);
const RESTRICTIONS = new Set([401, 403, 412, 418, 423, 429, 432, 503, 888888, 999999]);
const FLAGS = ['riskIntercepted', 'needVerify', 'needCaptcha', 'captchaRequired', 'rateLimited'];
const RISK = /验证码|人机验证|风控|访问限制|安全验证|请.{0,4}验证|登录失效|重新登录|未登录|限流|(?:请求|操作|访问)(?:过于|太)?频繁|captcha|challenge|rate[ _-]?limit|verification[ _-]+required|too many requests|access denied/i;
const YES = new Set(['1', 'true', 'yes', 'on']);
const NO = new Set(['0', 'false', 'no', 'off', '']);
const CREDENTIALS = new Set(['OPPOSHOP_ACCOUNTS', 'OPPOSHOP_COOKIE', 'OPPO_USER_AGENT', 'HEYTAP_ACCOUNTS']);
const STATS = ['total', 'success', 'alreadyComplete', 'skipped', 'failed'];
const ICONS = {success:'✅',alreadyComplete:'☑️',skipped:'⏭️',failed:'❌'};
const STAGES = ['账号配置','会员身份','当前活动','签到状态与天数','每日签到','任务状态','已完成任务领奖','累计奖励'];
const HEYTAP_STAGES = ['账号配置','会员身份','旧任务中心','签到与积分状态','旧任务奖励'];
const HEYTAP_TASKS = {browse:'浏览商品',share:'分享商品到微信',push:'点推送消息'};

class TaskError extends Error {}
class ServiceStop extends TaskError {}

function log(text) {
  qinglongReadableLog(`[${new Date().toLocaleTimeString('zh-CN', {hour12:false})}] ${text}`);
}

function enabled(env, key) {
  const option = String(env[key] || '').trim().toLowerCase();
  if (YES.has(option)) return true;
  if (NO.has(option)) return false;
  throw new TaskError(`${key} 须为布尔值`);
}

function decimalId(value) {
  if (typeof value === 'number' && Number.isSafeInteger(value) && value > 0) return String(value);
  if (typeof value === 'string' && /^[1-9]\d{0,29}$/.test(value)) return value;
  return '';
}

function rows(env) {
  const canonical = String(env.OPPOSHOP_ACCOUNTS || '').split(/\r?\n/).map(x=>x.trim()).filter(x=>x && !x.startsWith('#'));
  const legacy = String(env.OPPOSHOP_COOKIE || '').split(/[\r\n&]+/).map(x=>x.trim()).filter(x=>x && !x.startsWith('#'));
  return [...canonical.map(row=>({row})),...legacy.map(cookie=>({cookie, ua:String(env.OPPO_USER_AGENT || '')}))];
}

function legacyRows(env, file) {
  const configured=String(env.HEYTAP_ACCOUNTS||'').trim();
  if (configured) return configured.split(/\r?\n/).filter(row=>row.trim()&&!row.trimStart().startsWith('#')).map(row=>{
    const delimiter=row.indexOf('\t');
    return delimiter<0?{}:{cookie:row.slice(0,delimiter),ua:row.slice(delimiter+1)};
  });
  if (!existsSync(file)) return [];
  try {
    if (statSync(file).size>1_048_576) throw new TaskError('旧 config.json 超出可读取范围');
    const data=JSON.parse(readFileSync(file,'utf8'));
    if (!Array.isArray(data)) throw new TaskError('旧 config.json 需要账号数组');
    return data.map(row=>({cookie:row?.cookies,ua:row?.['User-Agent']}));
  } catch(error) {
    if (error instanceof TaskError) throw error;
    throw new TaskError('旧 config.json 无法读取或格式无效');
  }
}

function parseAccount(item) {
  let {cookie,ua} = item;
  if (item.row !== undefined) {
    const split = item.row.indexOf('|');
    if (split < 1) throw new TaskError('规范账号每行需要 User-Agent|Cookie');
    ua = item.row.slice(0,split);
    cookie = item.row.slice(split+1);
  }
  ua = typeof ua==='string'?ua.trim():'';
  cookie = typeof cookie==='string'?cookie.trim():'';
  if (!ua || !cookie || ua.length > 1024 || cookie.length > 32768 || /[^\x20-\x7e]/.test(ua+cookie)) {
    throw new TaskError('需填本人官方商城 User-Agent 和完整 Cookie');
  }
  const fields = cookie.replace(/;\s*$/,'').split(';').map(fragment=>{
    const [name,...value] = fragment.trim().split('=');
    if (!value.length || !/^[!#$%&'*+.^_`|~0-9A-Za-z-]+$/.test(name.trim())) throw new TaskError('Cookie 字段格式无效');
    return [name.trim(),value.join('=').trim()];
  });
  if (!fields.some(([,value])=>value)) throw new TaskError('Cookie 缺少本人会话字段');
  const fingerprint = createHash('sha256').update(JSON.stringify([...fields].sort(([a],[b])=>a.localeCompare(b)))).digest('hex');
  return {ua,cookie,fingerprint,secretValues:fields.map(([,value])=>value).filter(Boolean)};
}

function restricted(reply) {
  return reply && typeof reply === 'object' && (
    RESTRICTIONS.has(Number(reply.code)) || RESTRICTIONS.has(Number(reply.status)) ||
    FLAGS.some(key=>[true,1,'1','true'].includes(reply[key])) ||
    ['message','msg','error','receiveFailMsg'].some(key=>typeof reply[key]==='string' && RISK.test(reply[key].slice(0,512)))
  );
}

function protectNumbers(raw) {
  return raw.replace(/"(?:[^"\\]|\\.)*"|(:\s*)(-?\d{16,})(?=\s*[,}])/g,
    (whole,prefix,digits)=>digits ? prefix+JSON.stringify(digits) : whole);
}

function decodeReply(raw, legacy=false) {
  if (/^\s*</.test(raw)) throw new ServiceStop('官方页面要求登录或人工验证，请到 OPPO 商城处理');
  let reply;
  try { reply = JSON.parse(protectNumbers(raw)); }
  catch { throw new TaskError('官方业务回执不是有效 JSON'); }
  if (restricted(reply) || restricted(reply?.data) || restricted(reply?.meta)) throw new ServiceStop('OPPO 商城要求本人验证或限制访问');
  const code=legacy?(reply?.code??reply?.meta?.code):reply?.code;
  if (code !== 200 || !Object.hasOwn(reply,'data')) throw new TaskError('官方未确认本次读取或领取');
  return reply.data;
}

function request(account, endpoint, {params, body} = {}) {
  const legacy=account.workflow==='heytap';
  if (legacy ? !HEYTAP_READS.has(endpoint)||body!==undefined :
      (endpoint !== LANDING && endpoint !== AWARD && !READS.has(endpoint)
        || endpoint === AWARD && !body || endpoint !== AWARD && body !== undefined)) {
    throw new TaskError('拒绝未核验的商城操作');
  }
  if (endpoint===AWARD && (params || Object.keys(body).length!==4 || !decimalId(body.activityId) || !decimalId(body.awardId) ||
      typeof body.creditsAddActionId!=='string' || !/^[a-f0-9]{32}$/i.test(body.creditsAddActionId) ||
      !Number.isSafeInteger(body.business) || body.business<1)) {
    throw new TaskError('累计奖励请求参数超出官方活动回执范围');
  }
  const url = new URL((legacy?HEYTAP_ORIGIN:ORIGIN)+endpoint);
  for (const [name,value] of Object.entries(params || {})) url.searchParams.set(name,value);
  const payload = body ? JSON.stringify(body) : '';
  const headers = {'User-Agent':account.ua,Accept:endpoint===LANDING?'text/html':'application/json'};
  if (endpoint !== LANDING) headers.Cookie = account.cookie;
  if (legacy) headers.Referer=HEYTAP_ORIGIN+'/cn/app/taskList';
  if (payload) {
    headers['Content-Type']='application/json';
    headers['Content-Length']=Buffer.byteLength(payload);
    headers.Origin=ORIGIN;
    headers.Referer=ORIGIN+LANDING;
  }
  return new Promise((resolve,reject)=>{
    let timer, settled=false;
    function finish(error,result) {
      if (settled) return;
      settled=true;
      clearTimeout(timer);
      if (error) reject(error);
      else resolve(result);
    }
    const req=https.request(url,{method:payload?'POST':'GET',headers},response=>{
      const status=response.statusCode;
      if (RESTRICTIONS.has(status) || status>=300&&status<400) {
        finish(new ServiceStop(`商城返回 HTTP ${status}，请在官方页面核对登录或验证`));
        response.destroy();
        return;
      }
      if (status!==200) {
        finish(new TaskError(`商城返回 HTTP ${status}，请求结果未确认`));
        response.destroy();
        return;
      }
      const chunks=[];
      let size=0;
      response.on('data',part=>{
        size+=part.length;
        if (size>2_097_152) {finish(new TaskError('官方响应超出读取上限'));response.destroy();}
        else chunks.push(part);
      });
      response.on('aborted',()=>finish(new TaskError('官方响应中断')));
      response.on('error',()=>finish(new TaskError('官方响应读取失败')));
      response.on('end',()=>{
        try {
          const raw=Buffer.concat(chunks).toString('utf8');
          finish(null,endpoint===LANDING?raw:decodeReply(raw,legacy));
        } catch(error) {finish(error);}
      });
    });
    timer=setTimeout(()=>{finish(new TaskError('商城请求超时，结果请在官方页面核对'));req.destroy();},15000);
    req.on('error',()=>finish(new TaskError('商城网络请求异常')));
    req.end(payload||undefined);
  });
}

function assignment(html, key) {
  const marker = new RegExp('window\\.__'+key+'__\\s*=\\s*\\{');
  const hit=marker.exec(html);
  if (!hit) throw new TaskError('活动页面缺少官方配置');
  const first = hit.index+hit[0].length-1;
  let depth=0, quoted=false, escaped=false;
  for (let i=first;i<html.length;i++) {
    const char=html[i];
    if (quoted) {
      if (escaped) escaped=false;
      else if (char==='\\') escaped=true;
      else if (char==='"') quoted=false;
    } else if (char==='"') quoted=true;
    else if (char==='{') depth++;
    else if (char==='}' && --depth===0) {
      try {return JSON.parse(protectNumbers(html.slice(first,i+1)));}
      catch {throw new TaskError('官方活动配置无法核验');}
    }
  }
  throw new TaskError('官方活动配置不完整');
}

function currentActivity(html, now) {
  if (typeof html !== 'string') throw new TaskError('官方活动页面回执格式无效');
  if (!html.includes('window.__DSL__') && RISK.test(html.slice(0,4096))) {
    throw new ServiceStop('官方活动页面提示需要人工验证');
  }
  const dsl=assignment(html,'DSL');
  if (!Number.isSafeInteger(dsl.startTime) || !Number.isSafeInteger(dsl.endTime) || now<dsl.startTime || now>=dsl.endTime) {
    throw new TaskError('未确认当前时段有可执行的商城活动，请在官方页面查看');
  }
  const components=Object.values(dsl.byId||{});
  const sign=components.filter(c=>c?.type==='SignIn');
  const tasks=components.filter(c=>c?.type==='Task');
  const signId=sign.length===1?decimalId(sign[0].attr?.activityInfo?.activityId):'';
  const taskId=tasks.length===1?decimalId(tasks[0].attr?.taskActivityInfo?.activityId):'';
  if (!signId) throw new TaskError('当前未能唯一核验官方签到活动');
  let context;
  try {
    const app=assignment(html,'APP');
    const key=app.scoreId?.creditsAddActionId;
    if (decimalId(app.activityId) && decimalId(app.activityId)===decimalId(dsl.activityId) &&
        typeof key==='string' && /^[a-f0-9]{32}$/i.test(key) &&
        Number.isSafeInteger(app.business) && app.business>0) context={creditsAddActionId:key,business:app.business};
  } catch (error) {if (!(error instanceof TaskError)) throw error;}
  return {signId,taskId,context};
}

function readDetail(data) {
  if (!data || typeof data.todaySignIn!=='boolean' || !Number.isSafeInteger(data.signInDayNum) || data.signInDayNum<0) {
    throw new TaskError('官方未返回明确的今日状态和签到天数');
  }
  return data;
}

function memberIdentity(member, account) {
  const label=member?.name??member?.nickname??member?.nickName??member?.displayName;
  if (!member || typeof label!=='string' || !label.trim()) throw new ServiceStop('官方未确认本人会员，请在 OPPO 商城登录');
  const stable = decimalId(member.memberId??member.userId??member.uid??member.id);
  const name=label.trim();
  const masked = /[\x00-\x1f\x7f@]|\d{7,}|token|cookie|session/i.test(name) ||
    account.secretValues.some(value=>name.includes(value)) ? '' : Array.from(name)[0]+'***';
  return {stable,masked};
}

function makeRecord(account) {
  return {account,status:'',tasks:Object.fromEntries(STATS.map(key=>[key,0])),stages:[],stopped:false};
}

async function step(row,name,act) {
  const since=Date.now();
  log(`⏳ 账号 ${row.account} · 阶段 ${name}开始`);
  let result;
  try {
    result=row.stopped?{status:'skipped',detail:'已按官方验证或限流停止'}:await act();
  } catch(error) {
    if (error instanceof ServiceStop) row.stopped=true;
    result={status:'failed',detail:error instanceof TaskError?error.message:'操作回执未确认，详情已脱敏'};
  }
  const elapsedMs=Date.now()-since;
  row.tasks.total++;
  row.tasks[result.status]++;
  row.stages.push({stage:name,status:result.status,detail:result.detail,elapsedMs});
  log(`${ICONS[result.status]} 账号 ${row.account} · 阶段 ${name} · ${result.detail} · ${elapsedMs}ms`);
  return result;
}

const skip = detail => ({status:'skipped',detail});
const success = (detail,value) => ({status:'success',detail,value});

async function runAccount(item,index,config,execution,reader) {
  const row=makeRecord(index);
  log(`👤 账号 ${index} · 本人 OPPO 商城会话`);
  const prepared=await step(row,STAGES[0],async()=>{
    const account=parseAccount(item);
    if (execution.cookies.has(account.fingerprint)) return skip('同一本人 Cookie 已配置');
    execution.cookies.add(account.fingerprint);
    return success('本人账号配置格式已核验',account);
  });
  if (config.dry || prepared.status!=='success') {
    for (const name of STAGES.slice(1)) await step(row,name,async()=>skip(config.dry?'断网预演，未发送业务请求':'账号格式无效或已去重'));
    row.status=prepared.status==='failed'?'failed':prepared.status==='skipped'?'skipped':'dry-run';
    return row;
  }
  const account=prepared.value;
  const call=(endpoint,options)=>reader(account,endpoint,options);
  const user=await step(row,STAGES[1],async()=>{
    const login=await call(LOGIN);
    if (login===false || login?.isLogin===false || login?.login===false) {
      throw new ServiceStop('官方会话未登录，请在 OPPO 商城正常登录');
    }
    const member=memberIdentity(await call(MEMBER,{params:{unpaid:0}}),account);
    if (member.stable && execution.identities.has(member.stable)) return skip('官方确认同一会员，已跳过重复账号');
    if (member.stable) execution.identities.add(member.stable);
    return success('官方确认本人会员'+(member.masked?' '+member.masked:''));
  });
  if (user.status!=='success') {
    for (const name of STAGES.slice(2)) await step(row,name,async()=>skip('未确认独立本人会员权限'));
    row.status=user.status==='skipped'?'skipped':'failed';
    return row;
  }
  const found=await step(row,STAGES[2],async()=>{
    execution.activity ||= currentActivity(await call(LANDING),config.now);
    return success('已核验当前积分商城的实际活动',execution.activity);
  });
  const activity=found.value;
  const current=await step(row,STAGES[3],async()=>{
    if (!activity) return skip('当前官方签到活动未核验');
    const data=readDetail(await call(DETAIL,{params:{activityId:activity.signId}}));
    return success(`今日${data.todaySignIn?'已':'未'}签到，官方签到天数 ${data.signInDayNum}`,data);
  });
  const state=current.value;
  row.signinStatus=state ? (state.todaySignIn?'already-completed':'manual-required') : 'not-verified';
  await step(row,STAGES[4],async()=>{
    if (state?.todaySignIn) return {status:'alreadyComplete',detail:'官方确认今天已签到'};
    return skip('如今天尚未签到，请在 OPPO 商城官方活动页完成验证及签到');
  });
  const taskRead=await step(row,STAGES[5],async()=>{
    if (!activity?.taskId) return skip('当前未核验适用任务活动');
    const {taskDTOList}=await call(TASKS,{params:{activityId:activity.taskId,source:'c'}})||{};
    if (!Array.isArray(taskDTOList)) throw new TaskError('官方任务列表结构异常');
    const unique = new Map();
    for (const item of taskDTOList) {
      const key=decimalId(item?.taskId);
      if (key && decimalId(item.activityId)===activity.taskId && !unique.has(key)) unique.set(key,item);
    }
    const considered=[...unique].filter(([id])=>!config.taskIds.size||config.taskIds.has(id)).map(([,item])=>item);
    const claimable=considered.filter(item=>item.taskStatus===2).length;
    return success(`读取 ${considered.length} 项匹配任务，官方显示 ${claimable} 项已完成待领`,claimable);
  });
  row.taskAwardStatus=taskRead.value ? 'manual-required' : taskRead.status==='success'?'none-listed':'not-verified';
  await step(row,STAGES[6],async()=>skip(taskRead.value?
    '已完成的任务奖励请在 OPPO 商城官方任务中心领取并核对服务验证' :
    '当前未核验到匹配的任务奖励，请在 OPPO 商城查看'));
  await step(row,STAGES[7],async()=>{
    if (!config.rewards) return skip('累计奖励开关未启用');
    if (!state || !activity?.context) return skip('未核验当前累计领奖条件及页面参数，请在官方活动页办理');
    if (!Array.isArray(state.cumulativeAwards)) return skip('官方未提供当前累计奖励状态，请在活动页查看');
    const option=state.cumulativeAwards.find(item=>item?.status===2);
    if (!option) return skip('官方当前没有明确可领取的累计奖励');
    const awardId=decimalId(option.awardId);
    if (!awardId || !Number.isSafeInteger(option.signDayNum) || option.signDayNum<1 || option.signDayNum>state.signInDayNum ||
        (option.activityId!==undefined && decimalId(option.activityId)!==activity.signId)) {
      throw new TaskError('官方首个累计奖励与本人当前活动或资格不一致，请在活动页核对');
    }
    const receipt=await call(AWARD,{body:{activityId:activity.signId,awardId,...activity.context}});
    if (receipt?.receiveStatus!==true) throw new TaskError('累计奖励未取得明确领取回执，请在官方活动页查看');
    if (receipt.awardId!==undefined && decimalId(receipt.awardId)!==awardId) throw new TaskError('累计奖励回执指向不同奖励，请在官方活动页核对');
    const confirmed=readDetail(await call(DETAIL,{params:{activityId:activity.signId}}));
    if (!Array.isArray(confirmed.cumulativeAwards) ||
        !confirmed.cumulativeAwards.some(item=>decimalId(item?.awardId)===awardId&&item.status===1)) {
      throw new TaskError('累计奖励结果未获官方状态回读，请在活动页核对');
    }
    return success(`官方确认领取累计 ${option.signDayNum} 天奖励`);
  });
  row.status=row.tasks.failed?'failed':'success';
  return row;
}

async function runLegacy(item,index,config,execution,reader) {
  const row=makeRecord(index);
  log(`👤 账号 ${index} · 本人 OPPO 商城旧任务中心会话`);
  const prepared=await step(row,HEYTAP_STAGES[0],async()=>{
    const account={...parseAccount(item),workflow:'heytap'};
    if (execution.cookies.has(account.fingerprint)) return skip('同一本人 Cookie 已配置');
    execution.cookies.add(account.fingerprint);
    return success('旧通道本人账号配置格式已核验',account);
  });
  if (config.dry || prepared.status!=='success') {
    for (const name of HEYTAP_STAGES.slice(1)) await step(row,name,async()=>skip(config.dry?'断网预演，未发送业务请求':'账号配置无效或已去重'));
    row.status=prepared.status==='failed'?'failed':prepared.status==='skipped'?'skipped':'dry-run';
    return row;
  }
  const call=(endpoint,options)=>reader(prepared.value,endpoint,options);
  const user=await step(row,HEYTAP_STAGES[1],async()=>{
    const member=memberIdentity(await call(HEYTAP_MEMBER,{params:{unpaid:0}}),prepared.value);
    if (member.stable && execution.identities.has(member.stable)) return skip('已核验同一商城会员，跳过重复旧通道账号');
    if (member.stable) execution.identities.add(member.stable);
    return success('官方旧任务中心确认本人会员'+(member.masked?' '+member.masked:''));
  });
  if (user.status!=='success') {
    for (const name of HEYTAP_STAGES.slice(2)) await step(row,name,async()=>skip('未确认独立本人会员权限'));
    row.status=user.status==='skipped'?'skipped':'failed';
    return row;
  }
  const center=await step(row,HEYTAP_STAGES[2],async()=>{
    const data=await call(HEYTAP_CENTER);
    if (!data || typeof data!=='object' || Array.isArray(data)) throw new TaskError('官方旧任务中心回执格式无效');
    return success('已读取本人旧任务中心',data);
  });
  const state=center.value;
  await step(row,HEYTAP_STAGES[3],async()=>{
    if (!state) return skip('旧任务中心状态不可核验');
    const signed=state.userReportInfoForm?.status;
    if (![true,false,0,1].includes(signed)) throw new TaskError('官方未返回明确的旧通道签到状态');
    const credits=state.userCredits;
    const balance=typeof credits==='number' && Number.isSafeInteger(credits) && credits>=0 ||
                  typeof credits==='string' && /^\d{1,18}$/.test(credits) ? `，本人积分 ${credits}` : '';
    row.signinStatus=signed?'already-completed':config.selected.has('sign')?'manual-required':'not-selected';
    if (signed) return {status:'alreadyComplete',detail:'官方旧任务中心确认今日已签到'+balance};
    return success('官方旧任务中心显示今日未签到'+balance+
      (config.selected.has('sign')?'。请在 OPPO 商城任务中心完成官方验证及签到':''));
  });
  await step(row,HEYTAP_STAGES[4],async()=>{
    if (!state || !Array.isArray(state.everydayList)) return skip('旧任务中心任务奖励状态未获核验');
    const names=new Set([...config.selected].map(key=>HEYTAP_TASKS[key]).filter(Boolean));
    if (!names.size) return skip('本轮未选择查看旧任务奖励');
    const pending=new Set(state.everydayList.filter(task=>names.has(task?.name)&&task.completeStatus===1).map(task=>task.name));
    row.taskAwardStatus=pending.size?'manual-required':'none-listed';
    return success(`本人所选旧任务有 ${pending.size} 项由官方标明待领。请在任务中心按当前状态自行办理。`);
  });
  row.status=row.tasks.failed?'failed':'success';
  return row;
}

function scheduleMode(now) {
  const date=new Date(now);
  const time=date.getHours()*60+date.getMinutes();
  return time===12?'campaign':time===646?'heytap':'';
}

function noticeSelected(env) {
  const mode=String(env.QINGLONG_NOTIFY||'auto').trim().toLowerCase();
  if (YES.has(mode)) return true;
  if (mode!=='auto') return false;
  const names=[CATALOG,TITLE,'sudojia_opposhop','sudojia_opposhop.js','scripts/sudojia_opposhop.js',
    '0b0caa60f0060df6','task_0b0caa60.py','scripts/task_0b0caa60.py'];
  return String(env.QINGLONG_NOTIFY_SCRIPTS||'').split(/[,;\s]+/).filter(Boolean).some(rule=>{
    const reg=new RegExp('^'+rule.split('*').map(text=>text.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('.*')+'$','i');
    return names.some(name=>reg.test(name));
  });
}

async function notice(env,body,dry) {
  if (!noticeSelected(env)) return 'disabled';
  if (dry) return 'dry-run';
  const directories=[env.QINGLONG_NOTIFY_DIR,'/ql/data/scripts','/ql/scripts'].filter(Boolean);
  const location=directories.map(dir=>path.resolve(dir,'sendNotify.js')).find(existsSync);
  if (!location) return 'unavailable';
  const childEnv=Object.fromEntries(Object.entries(env).filter(([name])=>!CREDENTIALS.has(name.toUpperCase())));
  const payload=JSON.stringify({title:TITLE,body});
  const send="const data=JSON.parse(require('fs').readFileSync(0,'utf8'));Promise.resolve(require(process.argv[1]).sendNotify(data.title,data.body)).then(ok=>{if(ok===false)process.exitCode=1}).catch(()=>process.exitCode=1);";
  return new Promise(resolve=>{
    const child=spawn(process.execPath,['-e',send,location],{env:childEnv,stdio:['pipe','ignore','ignore']});
    let settled=false;
    function finish(value) {
      if (settled) return;
      settled=true;
      clearTimeout(timer);
      resolve(value);
    }
    const timer=setTimeout(()=>{finish('timeout');child.kill('SIGKILL');},15000);
    child.on('error',()=>finish('failed'));
    child.on('exit',code=>finish(code===0?'sent':'failed'));
    child.stdin.on('error',()=>finish('failed'));
    child.stdin.end(payload);
  });
}

async function main(env=process.env,deps={}) {
  const started=Date.now();
  const startedAt=new Date(started).toISOString();
  let inputs=[];
  const execution={cookies:new Set(),identities:new Set()};
  const config={dry:false, now:deps.now??started};
  const results=[];
  let stopped=false,configError='',workflow='',scheduledSkip='';
  log(`🚀 ${TITLE} · 开始时间 ${startedAt}`);
  try {
    const flags=deps.argv??process.argv?.slice(2)??[];
    const legacyFile=deps.legacyFile??path.resolve('config.json');
    if (flags.length>1 || (flags.length && !['--campaign','--heytap'].includes(flags[0]))) {
      throw new TaskError('运行参数请填写 --campaign 或 --heytap');
    }
    const campaignRows=rows(env);
    const legacyConfigured=Boolean(String(env.HEYTAP_ACCOUNTS||'').trim())||existsSync(legacyFile);
    workflow=flags[0]?.slice(2)||scheduleMode(config.now);
    if (!workflow) {
      const campaignDry=YES.has(String(env.OPPOSHOP_DRY_RUN||'').trim().toLowerCase());
      const legacyDry=YES.has(String(env.HEYTAP_DRY_RUN||'').trim().toLowerCase());
      if (campaignDry && (campaignRows.length || !legacyDry)) workflow='campaign';
      else if (legacyDry) workflow='heytap';
    }
    if (!workflow) scheduledSkip='当前时段未匹配原 00:12 积分商城或 10:46 旧任务中心';
    else if (!flags.length && (workflow==='campaign'?!campaignRows.length:!legacyConfigured)) {
      scheduledSkip='当前时点的对应本人账号未配置';
    }
    if (workflow==='heytap' && !scheduledSkip) {
      config.dry=enabled(env,'HEYTAP_DRY_RUN');
      inputs=legacyRows(env,legacyFile);
      config.selected=new Set(String(env.HEYTAP_TASKS||'sign,browse').split(',').map(item=>item.trim()));
      if ([...config.selected].some(key=>!['sign','browse','share','push'].includes(key))) {
        throw new TaskError('HEYTAP_TASKS 须为 sign、browse、share 或 push');
      }
      if (!inputs.length) throw new TaskError('请填旧 HEYTAP_ACCOUNTS 或本人本机 config.json');
    } else if (workflow==='campaign' && !scheduledSkip) {
      config.dry=enabled(env,'OPPOSHOP_DRY_RUN');
      config.rewards=enabled(env,'OPPOSHOP_CUMULATIVE_REWARDS');
      const names=String(env.OPPOSHOP_TASK_IDS||'').trim();
      config.taskIds=new Set(names?names.split(',').map(id=>id.trim()):[]);
      if ([...config.taskIds].some(id=>!decimalId(id))) throw new TaskError('OPPOSHOP_TASK_IDS 需要逗号分隔的数字任务编号');
      inputs=campaignRows;
      if (!inputs.length) throw new TaskError('请配置 OPPOSHOP_ACCOUNTS 或旧 OPPOSHOP_COOKIE 与 OPPO_USER_AGENT');
    }
    const modeName=workflow==='heytap'?'旧任务中心':'积分商城';
    log(`🧭 ${scheduledSkip?'调度跳过':config.dry?'断网预演':'正式执行'} · ${modeName} · 账号 ${inputs.length}`);
    if (scheduledSkip) log('⏭️ '+scheduledSkip);
    for (const [offset,input] of inputs.entries()) {
      const begin=Date.now();
      let row;
      if (stopped) {
        row=makeRecord(offset+1);
        row.status='skipped';
        await step(row,STAGES[0],async()=>skip('前序会员遇到官方验证或限流，已停止剩余账号'));
      } else {
        const run=workflow==='heytap'?runLegacy:runAccount;
        row=await run(input,offset+1,config,execution,deps.request||request);
        stopped=stopped||row.stopped;
      }
      row.durationMs=Date.now()-begin;
      results.push(row);
      const {total,success,alreadyComplete,skipped,failed}=row.tasks;
      log(`📋 账号 ${row.account} · 任务 ${total} · 成功 ${success} · 已完成 ${alreadyComplete} · 跳过 ${skipped} · 失败 ${failed} · ${row.durationMs}ms`);
    }
  } catch(error) {
    configError=error instanceof TaskError?error.message:'本地配置解析失败';
    log('❌ '+configError);
  }
  const count=status=>results.filter(row=>row.status===status).length;
  const failed=count('failed'), succeeded=count('success'), dryRun=count('dry-run'), skippedAccounts=count('skipped');
  const status=configError?'configuration-error':failed?(succeeded?'partial-failure':'failure'):
    scheduledSkip?'schedule-skip':config.dry?'dry-run':'success';
  const tasks=Object.fromEntries(STATS.map(key=>[key,results.reduce((sum,row)=>sum+row.tasks[key],0)]));
  const totals=[
    `账号 ${inputs.length} · 成功 ${succeeded} · 失败 ${failed} · 跳过 ${skippedAccounts} · 预演 ${dryRun}`,
    `任务 ${tasks.total} · 成功 ${tasks.success} · 已完成 ${tasks.alreadyComplete} · 跳过 ${tasks.skipped} · 失败 ${tasks.failed}`,
    `状态 ${status}`,
  ];
  const items=results.flatMap(row=>row.stages.map(item=>`${ICONS[item.status]} 账号 ${row.account} · ${item.stage} · ${item.detail} · ${item.elapsedMs}ms`));
  if (configError) items.unshift(configError);
  const {text:footer}=await (deps.footer||qinglongRandomText)({dryRun:config.dry||stopped||Boolean(configError||scheduledSkip)});
  const noticeStarted=Date.now();
  log('⏳ 通知汇总开始');
  let notification='failed';
  try {notification=scheduledSkip?'schedule-skip':await (deps.notice||notice)(env,[...totals,...items,footer].join('\n'),config.dry);}
  catch {}
  log(`📨 通知 ${notification} · ${Date.now()-noticeStarted}ms`);
  log('📊 '+totals[0]);
  log('📊 '+totals[1]);
  const finishedAt=new Date().toISOString(), durationMs=Date.now()-started;
  log(`🏁 完成时间 ${finishedAt} · 耗时 ${durationMs}ms · 最终状态 ${status}`);
  qinglongReadableLog('TASK_SUMMARY='+JSON.stringify({status,workflow,mode:scheduledSkip?'schedule-skip':config.dry?'dry-run':'live',accounts:inputs.length,success:succeeded,failed,
    skippedAccounts,dryRun,configurationError:Boolean(configError),tasks,results,notification,durationMs,startedAt,finishedAt,
    automaticSignin:false,automaticTaskAward:false,
    manualSigninPending:results.filter(row=>row.signinStatus==='manual-required').length,
    manualTaskAwardPending:results.filter(row=>row.taskAwardStatus==='manual-required').length,
    exitCode:configError||failed?1:0}));
  qinglongReadableLog(footer);
  return configError||failed?1:0;
}

module.exports={main,request,decodeReply,currentActivity,scheduleMode,ServiceStop};
if (require.main===module) main().then(code=>{process.exitCode=code;}).catch(()=>{
  console.error('OPPO 商城任务异常，详情已脱敏');
  process.exitCode=1;
});
