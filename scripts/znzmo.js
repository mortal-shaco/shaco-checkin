#!/usr/bin/env node
// name: 知末签到
// cron: 0 55 11 * * *
// 原始项目: ql_sign_script https://github.com/unitaryhighs/ql_sign_script
// 原始文件: sign/znzmo.js，MIT License
// SPDX-License-Identifier: MIT

'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "知末签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["ZNZMO_DRY_RUN"] || ''));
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

const https = require('https');
const path = require('path');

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

const TASK_NAME = '知末签到';
const CATALOG_ID = '43ad6c3466e9d02c';
const COOKIE_ENV = 'ZNZMO_COOKIE_LIST';
const DRY_RUN_ENV = 'ZNZMO_DRY_RUN';
const SIGN_URL = new URL('https://api.znzmo.com/member/sign/doSign');
const REQUEST_TIMEOUT_MS = 10_000;
const MAX_RESPONSE_BYTES = 256 * 1024;

function now() {
  return new Date().toLocaleTimeString('zh-CN', {
    hour12: false,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

function elapsed(startedAt) {
  return `${Date.now() - startedAt}ms`;
}

function isEnabled(value) {
  return ['1', 'true', 'yes', 'on'].includes(String(value || '').trim().toLowerCase());
}

function logStage(accountNumber, stageNumber, title, detail, startedAt) {
  const suffix = startedAt === undefined ? '' : `，耗时 ${elapsed(startedAt)}`;
  qinglongReadableLog(`[${now()}] [账号 ${accountNumber}] 阶段 ${stageNumber}：${title} - ${detail}${suffix}`);
}

function parseAccounts(rawValue) {
  return String(rawValue || '')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
}

function validateCookie(cookie) {
  if (/[\r\n]/.test(cookie)) return 'Cookie 不能包含换行符';
  if (!cookie.includes('=')) return 'Cookie 格式无效，应为名称=值形式';
  return '';
}

function safeCode(value) {
  const code = String(value === undefined || value === null ? '' : value);
  return /^[A-Za-z0-9_.-]{1,32}$/.test(code) ? code : '未知';
}

function cleanIdentity(value) {
  if (typeof value !== 'string' && typeof value !== 'number') return '';
  return String(value).replace(/[\u0000-\u001f\u007f]/g, ' ').trim().slice(0, 120);
}

function findPublicIdentity(payload) {
  const identityKeys = ['nickname', 'nickName', 'username', 'userName', 'displayName', 'uid', 'publicUid'];
  const containers = [payload && payload.data, payload && payload.data && payload.data.userInfo, payload && payload.data && payload.data.member];
  for (const container of containers) {
    if (!container || typeof container !== 'object' || Array.isArray(container)) continue;
    for (const key of identityKeys) {
      const value = cleanIdentity(container[key]);
      if (value) return { key, value };
    }
  }
  return null;
}

function requestSign(cookie) {
  return new Promise((resolve, reject) => {
    const request = https.request(
      SIGN_URL,
      {
        method: 'POST',
        headers: {
          Accept: 'application/json, text/plain, */*',
          'Content-Length': '0',
          Cookie: cookie,
          Origin: 'https://www.znzmo.com',
          Referer: 'https://www.znzmo.com/',
          'User-Agent': 'Mozilla/5.0 (compatible; Qinglong-ZNZMO/1.0)',
        },
        timeout: REQUEST_TIMEOUT_MS,
      },
      (response) => {
        const chunks = [];
        let size = 0;
        response.on('error', reject);
        response.on('data', (chunk) => {
          size += chunk.length;
          if (size > MAX_RESPONSE_BYTES) {
            request.destroy(new Error('响应超过大小限制'));
            return;
          }
          chunks.push(chunk);
        });
        response.on('end', () => {
          resolve({
            statusCode: response.statusCode || 0,
            body: Buffer.concat(chunks).toString('utf8'),
          });
        });
      },
    );

    request.setTimeout(REQUEST_TIMEOUT_MS, () => {
      request.destroy(new Error(`请求超时（${REQUEST_TIMEOUT_MS / 1000} 秒）`));
    });
    request.on('error', reject);
    request.end();
  });
}

function evaluateResponse(response) {
  if (response.statusCode !== 200) {
    return { ok: false, alreadyComplete: false, detail: `HTTP 状态码 ${response.statusCode}` };
  }

  let payload;
  try {
    payload = JSON.parse(response.body);
  } catch {
    return { ok: false, alreadyComplete: false, detail: '接口未返回有效 JSON' };
  }
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
    return { ok: false, alreadyComplete: false, detail: '接口响应结构无效' };
  }

  const error = payload.error && typeof payload.error === 'object' ? payload.error : {};
  const errorCode = String(error.errorCode === undefined || error.errorCode === null ? '' : error.errorCode);
  const errorMessage = typeof error.errorMsg === 'string' ? error.errorMsg : '';
  const identity = findPublicIdentity(payload);

  if (errorCode === '0') {
    const integralValue = payload.data && payload.data.integralValue;
    const reward = typeof integralValue === 'number' || (typeof integralValue === 'string' && integralValue.length <= 32 && /^[-+]?\d+(?:\.\d+)?$/.test(integralValue.trim()))
      ? `，积分奖励 ${String(integralValue).replace(/^\+/, '')}`
      : '';
    return { ok: true, alreadyComplete: false, detail: `签到成功${reward}`, identity };
  }

  if (/(?:今天)?已(?:经)?签到|重复签到/.test(errorMessage)) {
    return { ok: true, alreadyComplete: true, detail: '今天已经签到', identity };
  }

  const detail = /登录|未登录|过期|失效/.test(errorMessage)
    ? '登录状态无效，请更新 Cookie'
    : `接口返回业务失败（错误码 ${safeCode(errorCode)}）`;
  return { ok: false, alreadyComplete: false, detail, identity };
}

function selectorMatches(pattern, candidate) {
  const escaped = pattern.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*').replace(/\?/g, '.');
  return new RegExp(`^${escaped}$`, 'i').test(candidate);
}

function shouldNotify() {
  const switchValue = String(process.env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase();
  if (['0', 'false', 'no', 'off'].includes(switchValue)) return { enabled: false, reason: '全局通知开关已关闭' };

  if (Object.prototype.hasOwnProperty.call(process.env, 'QINGLONG_NOTIFY_SCRIPTS')) {
    const raw = process.env.QINGLONG_NOTIFY_SCRIPTS || '';
    const selectors = raw.split(/[,;\s]+/).filter(Boolean);
    if (selectors.length === 0) return { enabled: false, reason: '通知脚本列表为空' };
    const candidates = [CATALOG_ID, 'znzmo.js', path.basename(process.argv[1] || 'candidate.js')];
    const selected = selectors.includes('*') || selectors.some((selector) => candidates.some((candidate) => selectorMatches(selector, candidate)));
    if (!selected) return { enabled: false, reason: '当前脚本未被通知列表选中' };
  }

  return { enabled: true, reason: '' };
}

function notifierCandidates() {
  const candidates = [];
  if (process.env.QINGLONG_NOTIFY_DIR) {
    candidates.push(path.resolve(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'));
  }
  candidates.push('/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js');
  return [...new Set(candidates)];
}

async function sendSummaryNotification(body, dryRun) {
  const decision = shouldNotify();
  if (!decision.enabled) return { status: 'disabled', detail: decision.reason };
  if (dryRun) return { status: 'skipped-dry-run', detail: '断网预演不调用通知网络' };

  for (const candidate of notifierCandidates()) {
    let loaded;
    try {
      loaded = require(candidate);
    } catch (error) {
      if (error && error.code === 'MODULE_NOT_FOUND') continue;
      qinglongReadableLog(`[${now()}] ⚠️ 通知模块加载失败：${path.basename(candidate)}`);
      continue;
    }
    const sendNotify = typeof loaded === 'function'
      ? loaded
      : loaded && typeof loaded.sendNotify === 'function'
        ? loaded.sendNotify
        : loaded && typeof loaded.default === 'function'
          ? loaded.default
          : null;
    if (!sendNotify) continue;
    try {
      await Promise.resolve(sendNotify(TASK_NAME, body));
      return { status: 'sent', detail: `已通过 ${path.basename(candidate)} 发送` };
    } catch {
      return { status: 'failed', detail: '通知发送失败，业务退出码保持不变' };
    }
  }
  return { status: 'unavailable', detail: '未找到可用的 sendNotify.js，业务退出码保持不变' };
}

async function runAccount(cookie, accountNumber, dryRun) {
  const accountStartedAt = Date.now();
  qinglongReadableLog(`\n[${now()}] ===== 账号 ${accountNumber} 开始 =====`);

  let stageStartedAt = Date.now();
  const validationError = validateCookie(cookie);
  if (validationError) {
    logStage(accountNumber, 1, '参数校验', `❌ ${validationError}`, stageStartedAt);
    qinglongReadableLog(`[${now()}] [账号 ${accountNumber}] 结果：❌ 配置无效`);
    qinglongReadableLog(`[${now()}] [账号 ${accountNumber}] 统计：总任务 1，成功 0，已完成 0，跳过 0，失败 1，耗时 ${elapsed(accountStartedAt)}`);
    return {
      ok: false,
      stats: { total: 1, success: 0, alreadyComplete: 0, skipped: 0, failed: 1 },
      durationMs: Date.now() - accountStartedAt,
    };
  }
  logStage(accountNumber, 1, '参数校验', '✅ Cookie 结构有效（内容已隐藏）', stageStartedAt);

  if (dryRun) {
    stageStartedAt = Date.now();
    logStage(accountNumber, 2, '断网预演', `⏭️ 将向 ${SIGN_URL.hostname}${SIGN_URL.pathname} 发起空请求体 POST；未发起网络请求`, stageStartedAt);
    qinglongReadableLog(`[${now()}] [账号 ${accountNumber}] 结果：✅ 预演通过`);
    qinglongReadableLog(`[${now()}] [账号 ${accountNumber}] 统计：总任务 1，成功 0，已完成 0，跳过 1，失败 0，耗时 ${elapsed(accountStartedAt)}`);
    return {
      ok: true,
      stats: { total: 1, success: 0, alreadyComplete: 0, skipped: 1, failed: 0 },
      durationMs: Date.now() - accountStartedAt,
    };
  }

  stageStartedAt = Date.now();
  logStage(accountNumber, 2, '签到请求', '开始调用官方签到接口', undefined);
  let response;
  try {
    response = await requestSign(cookie);
    logStage(accountNumber, 2, '签到请求', `✅ 请求完成，HTTP ${response.statusCode}`, stageStartedAt);
  } catch (error) {
    const detail = error && error.message === '响应超过大小限制'
      ? '响应超过大小限制'
      : error && /超时/.test(error.message)
        ? error.message
        : '网络请求失败';
    logStage(accountNumber, 2, '签到请求', `❌ ${detail}`, stageStartedAt);
    qinglongReadableLog(`[${now()}] [账号 ${accountNumber}] 统计：总任务 1，成功 0，已完成 0，跳过 0，失败 1，耗时 ${elapsed(accountStartedAt)}`);
    return {
      ok: false,
      stats: { total: 1, success: 0, alreadyComplete: 0, skipped: 0, failed: 1 },
      durationMs: Date.now() - accountStartedAt,
    };
  }

  stageStartedAt = Date.now();
  const result = evaluateResponse(response);
  if (result.identity) {
    qinglongReadableLog(`[${now()}] [账号 ${accountNumber}] 官方账号身份（${result.identity.key}）：${result.identity.value}`);
  }
  const icon = result.ok ? (result.alreadyComplete ? '☑️' : '✅') : '❌';
  logStage(accountNumber, 3, '业务校验', `${icon} ${result.detail}`, stageStartedAt);

  const stats = {
    total: 1,
    success: result.ok && !result.alreadyComplete ? 1 : 0,
    alreadyComplete: result.alreadyComplete ? 1 : 0,
    skipped: 0,
    failed: result.ok ? 0 : 1,
  };
  qinglongReadableLog(`[${now()}] [账号 ${accountNumber}] 结果：${icon} ${result.ok ? '执行完成' : '执行失败'}`);
  qinglongReadableLog(`[${now()}] [账号 ${accountNumber}] 统计：总任务 1，成功 ${stats.success}，已完成 ${stats.alreadyComplete}，跳过 0，失败 ${stats.failed}，耗时 ${elapsed(accountStartedAt)}`);
  return { ok: result.ok, stats, durationMs: Date.now() - accountStartedAt };
}

function addStats(target, source) {
  for (const key of ['total', 'success', 'alreadyComplete', 'skipped', 'failed']) {
    target[key] += source[key];
  }
}

async function main() {
  const taskStartedAt = Date.now();
  const startedAt = new Date().toISOString();
  const dryRun = isEnabled(process.env[DRY_RUN_ENV]);
  const accounts = parseAccounts(process.env[COOKIE_ENV]);
  const accountStats = { total: accounts.length, success: 0, failed: 0 };
  const taskStats = { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };

  qinglongReadableLog(`========== ${TASK_NAME} ==========`);
  qinglongReadableLog(`开始时间：${startedAt}`);
  qinglongReadableLog(`运行模式：${dryRun ? 'DRY_RUN（完全断网预演）' : 'LIVE（真实签到）'}`);
  qinglongReadableLog(`账号数量：${accounts.length}`);

  let configurationError = false;
  if (accounts.length === 0) {
    configurationError = true;
    qinglongReadableLog(`[${now()}] 阶段 1：配置检查 - ❌ 缺少必填环境变量 ${COOKIE_ENV}，每行应填写一个账号 Cookie`);
  } else {
    for (let index = 0; index < accounts.length; index += 1) {
      const result = await runAccount(accounts[index], index + 1, dryRun);
      addStats(taskStats, result.stats);
      if (result.ok) accountStats.success += 1;
      else accountStats.failed += 1;
    }
  }

  let finalStatus;
  if (configurationError) finalStatus = 'configuration-error';
  else if (dryRun && accountStats.failed === 0) finalStatus = 'dry-run';
  else if (accountStats.failed === 0) finalStatus = 'success';
  else if (accountStats.success > 0) finalStatus = 'partial-failure';
  else finalStatus = 'failure';

  const notificationBody = [
    `状态：${finalStatus}`,
    `账号总数：${accountStats.total}`,
    `成功账号：${accountStats.success}`,
    `失败账号：${accountStats.failed}`,
    `子任务成功：${taskStats.success + taskStats.alreadyComplete}`,
    `子任务失败：${taskStats.failed}`,
  ].join('\n');
  const {text: footer} = await qinglongRandomText({dryRun: dryRun || configurationError, timeoutMs: 3000});
  const notification = await sendSummaryNotification(notificationBody + '\n' + footer, dryRun);
  qinglongReadableLog(`[${now()}] 通知状态：${notification.status}（${notification.detail}）`);

  const finishedAt = new Date().toISOString();
  const durationMs = Date.now() - taskStartedAt;
  qinglongReadableLog('\n----------------------------------------');
  qinglongReadableLog(`账号统计：总数 ${accountStats.total}，成功 ${accountStats.success}，失败 ${accountStats.failed}`);
  qinglongReadableLog(`子任务统计：总数 ${taskStats.total}，成功 ${taskStats.success}，已完成 ${taskStats.alreadyComplete}，跳过 ${taskStats.skipped}，失败 ${taskStats.failed}`);
  qinglongReadableLog(`总耗时：${durationMs}ms`);
  qinglongReadableLog(`完成时间：${finishedAt}`);
  qinglongReadableLog(`通知状态：${notification.status}`);
  qinglongReadableLog(`最终状态：${finalStatus.toUpperCase()}`);

  const machineSummary = {
    task: 'znzmo',
    status: finalStatus,
    dryRun,
    accounts: accountStats,
    subtasks: taskStats,
    notification: notification.status,
    startedAt,
    finishedAt,
    durationMs,
  };
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify(machineSummary)}`);
  qinglongReadableLog(footer);
  process.exitCode = configurationError || accountStats.failed > 0 ? 1 : 0;
}

main().catch(async (error) => {
  const finishedAt = new Date().toISOString();
  console.error(`[${now()}] ❌ 未预期的内部错误：${error && error.name ? error.name : 'Error'}`);
  qinglongReadableLog(`完成时间：${finishedAt}`);
  qinglongReadableLog('最终状态：FAILURE');
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify({
    task: 'znzmo',
    status: 'failure',
    dryRun: isEnabled(process.env[DRY_RUN_ENV]),
    accounts: { total: 0, success: 0, failed: 1 },
    subtasks: { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 1 },
    notification: 'not-attempted',
    finishedAt,
  })}`);
  const {text: footer} = await qinglongRandomText({dryRun: true});
  qinglongReadableLog(footer);
  process.exitCode = 1;
});
