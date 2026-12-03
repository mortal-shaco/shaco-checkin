// name: 赛博鸡蛋中转站签到
// cron: 20 11 * * *
// SPDX-License-Identifier: MIT
// 签到接口源自 WOchovy233/dsh-cyber-egg 的 index.js（a375896f1a11f4d15583eaf963cf845afb776d22）。

'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "赛博鸡蛋中转站签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["CYBER_EGG_CHECKIN_DRY_RUN"] || '') && /^(?:1|true|yes|on)$/i.test(process.env["QINGLONG_NOTIFY"] || ''));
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

const { spawn } = require('node:child_process');
const { existsSync } = require('node:fs');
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

const TITLE = '赛博鸡蛋中转站签到';
const CATALOG_ID = '432db84938ad0b58';
const ACCOUNTS_ENV = 'CYBER_EGG_CHECKIN_ACCOUNTS';
const TRUE_VALUES = new Set(['1', 'true', 'yes', 'on']);
const FALSE_VALUES = new Set(['0', 'false', 'no', 'off']);
const METHODS = new Set(['GET', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS']);
const RESERVED_HEADERS = new Set([
  'authorization', 'new-api-user', 'host', 'connection', 'content-length',
  'transfer-encoding', 'proxy-authorization', 'upgrade',
]);
const DONE_MESSAGE = /^(?:您|你)?(?:今天|今日)?(?:已签到|已经签到|重复签到|已完成签到|已经完成签到)(?:过)?[。！!！.]?$/u;
const ICON = { success: '✅', alreadyComplete: '☑️', skipped: '⏭️', failure: '❌' };
const STATUS_LABELS = {
  success: '成功', 'dry-run': '断网预演通过', failure: '失败',
  'partial-failure': '部分失败', 'configuration-error': '配置错误',
};

class ConfigurationError extends Error {}

function log(message) {
  qinglongReadableLog(`[${new Date().toTimeString().slice(0, 8)}] ${message}`);
}

function invalid(message) {
  throw new ConfigurationError(message);
}

function parseCustomHeaders(raw) {
  if (typeof raw === 'string') {
    const source = raw.trim();
    if (!source) return [];
    if (source.startsWith('{')) return parseCustomHeaders(JSON.parse(source));
    return source.split(/\r?\n/).map(line => {
      const colon = line.indexOf(':');
      if (colon <= 0) invalid('自定义请求头格式错误');
      return [line.slice(0, colon).trim(), line.slice(colon + 1).trim()];
    });
  }
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) invalid('自定义请求头格式错误');
  return Object.entries(raw);
}

function parseAccount(line) {
  const separator = line.indexOf('|');
  if (separator < 1) invalid('应填写站点地址和账号配置，并用竖线分隔');
  let base;
  let config;
  try {
    base = new URL(line.slice(0, separator).trim());
    config = JSON.parse(line.slice(separator + 1));
  } catch {
    invalid('站点地址或账号配置格式错误');
  }
  if (base.protocol !== 'https:' || base.username || base.password || base.search || base.hash) {
    invalid('站点地址必须使用 HTTPS，且只填写站点根地址或部署路径');
  }
  if (!config || typeof config !== 'object' || Array.isArray(config)) invalid('账号配置应为 JSON 对象');
  if (config.enabled !== undefined && typeof config.enabled !== 'boolean') invalid('账号启用状态应为布尔值');
  if (config.enabled === false) return { enabled: false };

  const token = typeof config.token === 'string' ? config.token.trim().replace(/^Bearer\s+/i, '') : '';
  if (!token || !/^[\x21-\x7e]+$/.test(token)) invalid('缺少口令，或口令格式错误');
  const userId = config.userId;
  if (userId !== undefined &&
      !((typeof userId === 'string' && /^[\x21-\x7e]+$/.test(userId)) ||
        (Number.isSafeInteger(userId) && userId >= 0))) {
    invalid('用户编号格式错误');
  }
  const auth = new Headers({ accept: 'application/json', authorization: `Bearer ${token}` });
  if (userId !== undefined) auth.set('new-api-user', String(userId));

  const protocol = config.protocol ?? 'newapi';
  if (protocol !== 'newapi' && protocol !== 'custom') invalid('签到协议应为 newapi 或 custom');
  const custom = protocol === 'custom';
  const method = custom ? String(config.method ?? 'POST').toUpperCase() : 'POST';
  if (!METHODS.has(method)) invalid('自定义签到请求方法不受支持');
  const requestPath = custom ? config.requestPath : '/api/user/checkin';
  if (typeof requestPath !== 'string' || !requestPath.trim()) invalid('自定义签到需要明确指定请求路径');

  const root = base.href.replace(/\/+$/, '');
  let url;
  try {
    const requested = requestPath.trim();
    url = new URL(/^https?:\/\//i.test(requested) ? requested : `${root}/${requested.replace(/^\/+/, '')}`);
  } catch {
    invalid('签到路径格式错误');
  }
  if (url.origin !== base.origin || url.username || url.password || url.hash) {
    invalid('签到地址必须与配置的站点同源，且不得包含账号口令或片段');
  }

  const headers = new Headers(auth);
  const sensitive = [token];
  if (custom && config.headers !== undefined) {
    try {
      for (const [key, value] of parseCustomHeaders(config.headers)) {
        if (RESERVED_HEADERS.has(key.toLowerCase().trim()) || typeof value !== 'string') {
          invalid('不支持的自定义请求头');
        }
        headers.set(key, value);
        if (/cookie|auth|key|token|session|sign|phone|device/i.test(key) && value.trim()) {
          sensitive.push(value.trim());
          for (const part of value.split(/;\s*/)) {
            const equals = part.indexOf('=');
            if (equals >= 0 && part.slice(equals + 1).trim()) sensitive.push(part.slice(equals + 1).trim());
          }
        }
      }
    } catch {
      invalid('自定义请求头格式错误，或尝试覆盖保留请求头');
    }
  } else if (!custom) {
    headers.set('content-type', 'application/json');
  }

  const successKeyword = custom ? config.successKeyword ?? '' : '';
  if (typeof successKeyword !== 'string') invalid('成功关键词应为文本');
  const body = custom ? config.body : '{}';
  if (body !== undefined && typeof body !== 'string') invalid('自定义请求体应为文本');
  return {
    enabled: true,
    protocol,
    self: { url: new URL(`${root}/api/user/self`), method: 'GET', headers: auth },
    claim: { url, method, headers, body: method === 'GET' || method === 'HEAD' ? undefined : body },
    successKeyword: successKeyword.trim(),
    sensitive,
  };
}

async function request({ url, method, headers, body }, timeoutMs) {
  const signal = AbortSignal.timeout(timeoutMs);
  try {
    const response = await fetch(url, { method, headers, body, signal, redirect: 'manual' });
    if (!response.ok) {
      await response.body?.cancel();
      return { error: `站点返回 HTTP ${response.status}` };
    }
    const chunks = [];
    let size = 0;
    for await (const chunk of response.body ?? []) {
      size += chunk.byteLength;
      if (size > 65536) return { error: '响应体超过 64 千字节' };
      chunks.push(chunk);
    }
    const text = Buffer.concat(chunks).toString('utf8');
    let payload;
    try {
      payload = JSON.parse(text);
    } catch {
      // 自定义签到可使用用户明确配置的文本成功关键词。
    }
    return { text, payload };
  } catch {
    return { error: signal.aborted ? '请求超时' : '网络请求失败' };
  }
}

function identityOf(payload, sensitive) {
  const data = payload?.data;
  for (const object of [data, payload]) {
    for (const key of ['nickname', 'username', 'display_name', 'displayName', 'public_uid', 'publicUid']) {
      const value = object?.[key];
      const text = typeof value === 'string' ? value : Number.isSafeInteger(value) ? String(value) : '';
      if (!text.trim() || /[\p{Cc}\p{Cf}]/u.test(text) || text.length > 160) continue;
      if (/^\s*(?:\+?\d[ .()-]*){7,15}\s*$/.test(text) && !/^public/i.test(key)) continue;
      if (sensitive.some(secret => text.includes(secret))) continue;
      return text;
    }
  }
  return '';
}

function detailOf(payload, sensitive) {
  const data = payload?.data ?? payload;
  const rawQuota = data?.quota ?? data?.balance ?? data?.remain_quota;
  const quota = typeof rawQuota === 'number' ||
    (typeof rawQuota === 'string' && /^-?\d+(?:\.\d+)?$/.test(rawQuota)) ? Number(rawQuota) : NaN;
  const identity = identityOf(payload, sensitive);
  const account = identity ? `，站点账号 ${identity}` : '';
  const quotaDetail = Number.isFinite(quota) && !sensitive.some(secret => String(quota).includes(secret))
    ? `，可用额度 ${quota}` : '';
  return { text: account + quotaDetail, identity };
}

async function verifyAccount(account, sensitive) {
  const { error, payload } = await request(account.self, 15000);
  if (error) return { kind: 'failure', message: error };
  if (payload?.success !== true) return { kind: 'failure', message: '站点未明确确认账号验证成功' };
  const detail = detailOf(payload, sensitive);
  return { kind: 'success', message: `账号验证成功${detail.text}` };
}

async function checkIn(account, sensitive) {
  const { error, text, payload } = await request(account.claim, 20000);
  if (error) return { kind: 'failure', message: error };
  const businessMessage = payload?.message ?? payload?.msg ?? payload?.data?.message;
  const detail = detailOf(payload, sensitive);
  if (typeof businessMessage === 'string' && DONE_MESSAGE.test(businessMessage.trim())) {
    return { kind: 'alreadyComplete', message: `今日已签到${detail.text}`, identity: detail.identity };
  }
  if (payload?.success === false) return { kind: 'failure', message: '站点拒绝签到' };
  const verified = account.successKeyword ? text.includes(account.successKeyword) : payload?.success === true;
  if (!verified) return { kind: 'failure', message: '响应缺少明确的签到成功标志' };
  return { kind: 'success', message: `签到成功${detail.text}`, identity: detail.identity };
}

function counts() {
  return { success: 0, alreadyComplete: 0, skipped: 0, failure: 0 };
}

function totals(stats) {
  const total = stats.success + stats.alreadyComplete + stats.skipped + stats.failure;
  return `共 ${total} 项，成功 ${stats.success}，已完成 ${stats.alreadyComplete}，跳过 ${stats.skipped}，失败 ${stats.failure}`;
}

async function runAccount(entry, dryRun, mode, sensitive) {
  const started = Date.now();
  const stats = counts();
  let number = 0;
  const stage = async (name, action) => {
    number += 1;
    const stageStart = Date.now();
    log(`账号 ${entry.number} · 阶段 ${number} ${name}`);
    let result;
    try {
      result = await action();
    } catch {
      result = { kind: 'failure', message: '该阶段发生异常' };
    }
    stats[result.kind] += 1;
    log(`${result.warning ? '⚠️' : ICON[result.kind]} ${result.message}（${Date.now() - stageStart} 毫秒）`);
    return result;
  };

  const setup = await stage('检查配置', () => {
    if (entry.error) return { kind: 'failure', message: entry.error };
    if (!entry.account.enabled) return { kind: 'skipped', message: '该账号已暂停' };
    return { kind: 'success', message: '账号配置有效' };
  });
  let result = setup.kind;
  if (result === 'success') {
    const name = mode === 'verify' ? '验证账号' : '提交签到';
    if (dryRun) {
      await stage(name, () => ({ kind: 'skipped', message: '断网预演，未发送请求' }));
    } else if (mode === 'verify') {
      result = (await stage(name, () => verifyAccount(entry.account, sensitive))).kind;
    } else {
      const claim = await stage(name, () => checkIn(entry.account, sensitive));
      result = claim.kind;
      if (claim.kind !== 'failure' && !claim.identity && entry.account.protocol === 'newapi') {
        const lookupResult = await stage('核对账号身份', async () => {
          const lookup = await verifyAccount(entry.account, sensitive);
          if (lookup.kind === 'success') return lookup;
          return { kind: 'skipped', warning: true, message: `未能读取账号身份（${lookup.message}）` };
        });
        if (lookupResult.kind === 'failure') result = 'failure';
      }
    }
  }
  log(`账号 ${entry.number} 统计 · ${totals(stats)}，耗时 ${Date.now() - started} 毫秒`);
  return { result, stats };
}

function selectedForNotification() {
  const setting = (process.env.QINGLONG_NOTIFY ?? 'auto').trim().toLowerCase();
  if (TRUE_VALUES.has(setting)) return true;
  if (FALSE_VALUES.has(setting)) return false;

  const filename = path.basename(__filename);
  const relative = __filename.replace(/^\/ql\/(?:data\/)?scripts\//, '');
  const selectors = (process.env.QINGLONG_NOTIFY_SCRIPTS ?? '').split(/[,;\s]+/).filter(Boolean);
  return selectors.some(selector => {
    if ([CATALOG_ID, filename, relative].includes(selector)) return true;
    const glob = selector.replace(/[|\\{}()[\]^$+.]/g, '\\$&').replace(/\*/g, '.*').replace(/\?/g, '.');
    return new RegExp(`^${glob}$`).test(filename);
  });
}

async function notify(summary, dryRun, footer) {
  try {
    if (!selectedForNotification()) return '已关闭或未列入通知名单';
    if (dryRun) return '断网预演，跳过外部通知';
    const notifyPath = [
      process.env.QINGLONG_NOTIFY_DIR && path.join(path.resolve(process.env.QINGLONG_NOTIFY_DIR), 'sendNotify.js'),
      '/ql/data/scripts/sendNotify.js',
      '/ql/scripts/sendNotify.js',
    ].find(file => file && existsSync(file));
    if (!notifyPath) return '未找到青龙通知模块';
    const env = { ...process.env };
    delete env[ACCOUNTS_ENV];
    const body = `任务${STATUS_LABELS[summary.status]}。账号总数 ${summary.accounts}，成功 ${summary.succeeded}，失败 ${summary.failed}，跳过 ${summary.skipped}。\n${footer}`;
    const code = `
      const [file, title, body] = process.argv.slice(1);
      Promise.resolve().then(async () => {
        const { sendNotify } = require(file);
        if (typeof sendNotify !== 'function') throw new Error();
        await sendNotify(title, body);
      }).catch(() => { process.exitCode = 1; });
    `;
    return await new Promise(resolve => {
      const child = spawn(process.execPath, ['-e', code, notifyPath, TITLE, body], {
        env, stdio: 'ignore', timeout: 10000, killSignal: 'SIGKILL',
      });
      child.once('error', () => resolve('通知发送失败'));
      child.once('close', exitCode => resolve(exitCode === 0 ? '通知模块已处理' : '通知发送失败或超时'));
    });
  } catch {
    return '通知发送失败';
  }
}

async function main() {
  const started = Date.now();
  const dryRun = TRUE_VALUES.has((process.env.CYBER_EGG_CHECKIN_DRY_RUN ?? '').trim().toLowerCase());
  const mode = process.env.CYBER_EGG_CHECKIN_MODE?.trim() || 'claim';
  const selection = process.env.CYBER_EGG_CHECKIN_ACCOUNT?.trim();
  const lines = (process.env[ACCOUNTS_ENV] ?? '').split(/\r?\n/).filter(line => line.trim());
  const steps = counts();
  const summary = { mode: dryRun ? 'dry-run' : mode === 'verify' ? 'verify' : 'claim', accounts: 0,
    succeeded: 0, failed: 0, skipped: 0, steps, status: 'configuration-error' };

  log(`========== ${TITLE} ==========`);
  log(`🕒 开始时间 ${new Date(started).toISOString()}`);
  log(`运行模式 ${dryRun ? '断网预演 · ' : ''}${mode === 'verify' ? '账号验证' : '每日签到'}`);

  const entries = lines.map((line, index) => ({ number: index + 1, line }))
    .filter(entry => !selection || String(entry.number) === selection);
  summary.accounts = entries.length;
  log(`账号数量 ${summary.accounts}`);

  if (!['claim', 'verify'].includes(mode)) {
    log('❌ 运行方式配置错误');
  } else if (!lines.length) {
    log(`❌ 未配置 ${ACCOUNTS_ENV}`);
  } else if (!entries.length) {
    log('❌ 所选账号序号不存在');
  } else {
    for (const entry of entries) {
      try {
        entry.account = parseAccount(entry.line);
      } catch (error) {
        entry.error = error instanceof ConfigurationError ? error.message : '账号配置无法读取';
      }
    }
    const sensitive = entries.flatMap(entry => entry.account?.sensitive ?? []);
    for (const entry of entries) {
      const { result, stats } = await runAccount(entry, dryRun, mode, sensitive);
      for (const kind of Object.keys(steps)) steps[kind] += stats[kind];
      if (result === 'failure') summary.failed += 1;
      else if (result === 'skipped') summary.skipped += 1;
      else summary.succeeded += 1;
    }
    if (summary.failed) {
      summary.status = summary.succeeded ? 'partial-failure'
        : entries.every(entry => entry.error || !entry.account?.enabled) ? 'configuration-error' : 'failure';
    } else if (summary.succeeded) {
      summary.status = dryRun ? 'dry-run' : 'success';
    } else {
      log('❌ 所有选定账号均已暂停');
    }
  }

  const success = summary.status === 'success' || summary.status === 'dry-run';
  process.exitCode = success ? 0 : 1;
  const {text: footer} = await qinglongRandomText({dryRun: dryRun || summary.status === 'configuration-error', timeoutMs: 3000});
  summary.notification = await notify(summary, dryRun, footer);
  summary.durationMs = Date.now() - started;
  summary.finishedAt = new Date().toISOString();
  log('----------------------------------------');
  log(`任务统计 · 共 ${summary.accounts} 个账号，成功 ${summary.succeeded}，失败 ${summary.failed}，跳过 ${summary.skipped}`);
  log(`子任务统计 · ${totals(steps)}`);
  log(`通知状态 ${summary.notification}`);
  log(`完成时间 ${summary.finishedAt}，总耗时 ${summary.durationMs} 毫秒`);
  log(`最终状态 ${STATUS_LABELS[summary.status]}`);
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify(summary)}`);
  qinglongReadableLog(footer);
}

void main();
