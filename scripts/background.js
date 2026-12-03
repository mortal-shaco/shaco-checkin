#!/usr/bin/env node
// name: 薄荷公益站每日签到
// cron: 4 8 * * *
// SPDX-License-Identifier: MIT
// 依据本人网页会话及已核对的公开接口事实独立维护。
'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "薄荷公益站每日签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["BOHE_DRY_RUN"] || ''));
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
const { spawnSync } = require('node:child_process');

const TITLE = '薄荷公益站每日签到';
const CATALOG_ID = '5d8ba0f271781047';
const HOST = 'up.x666.me';
const WEB = 'https://' + HOST;
const SESSION_NAME = 'server_session_58ffd1cb';
const PRIZES = ['一等奖', '二等奖', '三等奖', '四等奖', '五等奖', '六等奖', '七等奖', '八等奖'];
const KEYS = ['total', 'success', 'alreadyComplete', 'skipped', 'failure'];
class BusinessError extends Error {}
class Stop extends BusinessError {}

const log = message => qinglongReadableLog(`[${new Date().toLocaleTimeString('zh-CN', { hour12: false })}] ${message}`);
const active = input => /^(1|true|yes|on)$/i.test(String(input || '').trim());
const off = input => /^(0|false|no|off)$/i.test(String(input || '').trim());

function useAccounts(raw) {
  const result = [];
  const seen = new Set();
  for (const row of String(raw || '').split(/\r?\n/)) {
    if (!row.trim()) continue;
    const split = row.indexOf('|');
    const first = split < 0 ? row : row.slice(0, split);
    const isLabel = split > 0 && !first.includes('=');
    const label = isLabel ? first.trim() : '';
    const cookie = (isLabel ? row.slice(split + 1) : row).trim();
    const fields = new Map(cookie.split(';').map(item => {
      const [key, ...value] = item.trim().split('=');
      return [key.toLowerCase(), value.join('=')];
    }));
    const session = fields.get(SESSION_NAME);
    if (!session || !/^[ -~]+$/.test(cookie) || /\s/.test(session)) {
      result.push({ index: result.length + 1, cookie: '' });
      continue;
    }
    if (seen.has(session)) continue;
    seen.add(session);
    result.push({ index: result.length + 1, cookie, label });
  }
  return result;
}

function guard(code, message = '') {
  if ([401, 403, 429, '401', '403', '429'].includes(code) ||
      /验证码|安全验证|验证失败|(?:访问|请求|操作)(?:过于)?频繁|风控|限流|未登录|请(?:先)?登录|会话失效|captcha|challenge|unauthorized|rate[ _-]?limit|too many requests/i.test(message)) {
    throw new Stop('服务要求重新登录、验证或暂缓访问，请在薄荷公益站确认');
  }
}

function alreadyReceipt(value) {
  return value.success !== true && /^(?:今日|今天)?(?:已经|已)签到(?:[!！。 ]|$)|^already checked in(?:[.! ]|$)/i.test(String(value.message || value.msg || ''));
}

function readApi(account, endpoint, method, timeout) {
  return new Promise((resolve, reject) => {
    const headers = { Accept:'application/json', Cookie:account.cookie, Origin:WEB, Referer:WEB + '/' };
    const body = method === 'POST' ? '{}' : undefined;
    if (body) {
      headers['Content-Type'] = 'application/json';
      headers['Content-Length'] = Buffer.byteLength(body);
    }
    let settled = false;
    let timer;
    const finish = (error, value) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (error) reject(error);
      else resolve(value);
    };
    const req = https.request({ hostname: HOST, path: endpoint, method, headers }, response => {
      const chunks = [];
      let size = 0;
      response.on('data', item => {
        size += item.length;
        if (size > 1_048_576) {
          finish(new BusinessError('接口响应超过安全上限'));
          response.destroy();
        } else chunks.push(item);
      });
      response.on('error', () => finish(new BusinessError('接口响应中断')));
      response.on('aborted', () => finish(new BusinessError('接口响应中断')));
      response.on('end', () => {
        const text = Buffer.concat(chunks).toString('utf8');
        try {
          guard(response.statusCode);
          if (response.statusCode >= 300 && response.statusCode < 400) throw new Stop('接口要求跳转，请在薄荷公益站检查登录');
          const httpOk = response.statusCode === 200;
          const possibleAlready = endpoint === '/api/checkin/spin' && [400, 409].includes(response.statusCode);
          if (!httpOk && !possibleAlready) throw new BusinessError(`接口 HTTP ${response.statusCode}`);
          if (/^\s*</.test(text)) throw new Stop('接口返回网页，请到薄荷公益站检查登录或验证');
          let value;
          try { value = JSON.parse(text); }
          catch {
            guard(undefined, text.slice(0, 180));
            throw new BusinessError('接口未返回有效 JSON');
          }
          if (!value || typeof value !== 'object' || Array.isArray(value)) throw new BusinessError('接口响应结构无效');
          for (const part of [value, value.data]) {
            if (!part || typeof part !== 'object' || Array.isArray(part)) continue;
            guard(part.code, String(part.message || part.msg || ''));
            if (part.captcha_required === true || part.requires_verification === true) throw new Stop('服务要求验证，请在薄荷公益站确认');
          }
          if (!httpOk && !alreadyReceipt(value)) throw new BusinessError(`接口 HTTP ${response.statusCode}，未确认签到回执`);
          finish(null, value);
        } catch (error) { finish(error); }
      });
    });
    timer = setTimeout(() => {
      finish(new BusinessError('请求超时，未确认业务结果'));
      req.destroy();
    }, timeout);
    req.on('error', () => finish(new BusinessError('连接中断，未确认业务结果')));
    req.end(body);
  });
}

function verified(value, purpose) {
  if (value.success !== true) throw new BusinessError(`${purpose}缺少明确成功回执`);
  return value;
}

function count(value) {
  if (typeof value !== 'number' && !(typeof value === 'string' && /^\d+$/.test(value))) return null;
  const n = Number(value);
  return Number.isSafeInteger(n) && n >= 0 ? n : null;
}

function amount(value) {
  const n = count(value);
  return n === null ? '未知' : String(Math.floor(n / 500));
}

function masked(value) {
  const text = typeof value === 'string' ? value.trim() : '';
  return /^\p{L}/u.test(text) ? Array.from(text)[0] + '***' : '';
}

function streakFrom(records, now = Date.now()) {
  const DAY = 86_400_000;
  const display = new Intl.DateTimeFormat('en-CA', { timeZone:'Asia/Shanghai', year:'numeric', month:'2-digit', day:'2-digit' });
  const dayKey = date => {
    const items = Object.fromEntries(display.formatToParts(date).map(item => [item.type, item.value]));
    return `${items.year}-${items.month}-${items.day}`;
  };
  const dates = new Set(records.map(row => String(row?.spin_date || '').slice(0, 10)).filter(key => /^\d{4}-\d{2}-\d{2}$/.test(key)));
  let date = dates.has(dayKey(now)) ? now : now - DAY;
  let streak = 0;
  while (dates.has(dayKey(date))) {
    streak++;
    date -= DAY;
  }
  return streak;
}

function finitePrize(value) {
  return PRIZES[count(value.prize_level) - 1] || (PRIZES.includes(value.label) ? value.label : '已确认奖项');
}

async function runAccount(account, dry, timeout) {
  const start = Date.now();
  const counts = Object.fromEntries(KEYS.map(key => [key, key === 'total' ? 4 : 0]));
  let authorized = false;
  let stopped = false;
  let identity = masked(account.label);
  let eligibility;
  let series = 0;
  const request = (endpoint, method = 'GET') => readApi(account, endpoint, method, timeout);

  const stages = [
    ['会话核验', async () => {
      const user = verified(await request('/api/user/info'), '登录核验');
      identity = masked(user.username || user.data?.username) || identity;
      authorized = true;
      return ['success', identity ? '会话有效，身份 ' + identity : '会话有效'];
    }],
    ['签到状态', async () => {
      eligibility = verified(await request('/api/checkin/status'), '签到状态');
      series = count(eligibility.streak_days) ?? 0;
      return ['success', `当前余额 ${amount(eligibility.current_quota)} 次额度，连续 ${series} 天`];
    }],
    ['签到历史', async () => {
      try {
        const history = verified(await request('/api/checkin/history'), '签到历史');
        const rows = Array.isArray(history.data) ? history.data : history.records;
        if (!Array.isArray(rows)) throw new BusinessError('签到历史列表未确认');
        series = streakFrom(rows) || series;
        const sum = rows.reduce((total, row) => total + (count(row?.quota_amount) ?? 0), 0);
        return ['success', `历史累计 ${amount(sum)} 次额度，连续 ${series} 天`];
      } catch (error) {
        if (error instanceof Stop) throw error;
        return ['skipped', '历史查询未取得可读回执'];
      }
    }],
    ['每日抽奖签到', async () => {
      if (!eligibility) throw new BusinessError('没有经核对的签到资格');
      const record = eligibility.today_record;
      if (record && typeof record === 'object' && [record.prize_level, record.quota_amount, record.spin_date].some(value => value != null)) {
        return ['alreadyComplete', `今日已签到，${finitePrize(record)}，获得 ${amount(record.quota_amount)} 次额度`];
      }
      if ([false, 0, '0'].includes(eligibility.can_spin)) return ['skipped', '站点当前未提供签到机会'];
      if (![true, 1, '1'].includes(eligibility.can_spin)) throw new BusinessError('没有明确的可签到资格');
      const result = await request('/api/checkin/spin', 'POST');
      if (alreadyReceipt(result)) {
        return ['alreadyComplete', '今日已签到'];
      }
      verified(result, '抽奖签到');
      const streak = count(result.streak_days) ?? series;
      const rank = count(result.today_rank);
      return ['success', `签到成功，${finitePrize(result)}，获得 ${amount(result.quota)} 次额度，余额 ${amount(result.new_balance)} 次额度，排名 ${rank ?? '未知'}，连续 ${streak} 天`];
    }],
  ];

  log(`👤 账号 ${account.index} 开始${identity ? ' · ' + identity : ''}`);
  for (const [offset, [name, perform]] of stages.entries()) {
    const began = Date.now();
    const label = `账号 ${account.index} · 阶段 ${offset + 1}/${stages.length} ${name}`;
    log(`🔹 ${label} 开始`);
    let state, detail;
    try {
      if (!account.cookie && offset === 0) throw new BusinessError('需要本人完整会话 Cookie');
      if (stopped || offset > 0 && !authorized && !dry) [state, detail] = ['skipped', '当前账号未通过会话核验或已停止'];
      else if (dry) [state, detail] = ['skipped', '断网预演'];
      else [state, detail] = await perform();
    } catch (error) {
      state = 'failure';
      detail = error instanceof BusinessError ? error.message : '处理失败，详情已脱敏';
      stopped = error instanceof Stop;
    }
    counts[state]++;
    const icon = {success:'✅',alreadyComplete:'☑️',skipped:'⏭️',failure:'❌'}[state];
    log(`${icon} ${label} ${detail}，耗时 ${Date.now()-began}ms`);
  }
  log(`账号 ${account.index} 统计：总任务 ${counts.total}，成功 ${counts.success}，已完成 ${counts.alreadyComplete}，跳过 ${counts.skipped}，失败 ${counts.failure}，耗时 ${Date.now()-start}ms`);
  return { counts, stopped };
}

function notifierSelected() {
  const switchValue = process.env.QINGLONG_NOTIFY || 'auto';
  if (off(switchValue)) return false;
  if (active(switchValue)) return true;
  const selection = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (selection === undefined) return true;
  const selectors = selection.split(/[,;\s]+/).filter(Boolean);
  const names = [CATALOG_ID, 'background.js', 'scripts/background.js', 'candidate.js', path.basename(__filename)];
  return selectors.some(pattern => {
    const escaped = pattern.replace(/[.+^$${}()|[\]\\]/g, '\\$&').replaceAll('*', '.*').replaceAll('?', '.');
    return names.some(name => new RegExp('^' + escaped + '$', 'i').test(name));
  });
}

function send(body, dry) {
  if (!notifierSelected() || dry) return dry ? '断网预演' : '通知已关闭';
  const dirs = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  const js = dirs.map(dir => path.resolve(dir, 'sendNotify.js')).find(file => fs.existsSync(file));
  const py = js ? null : dirs.map(dir => path.resolve(dir, 'notify.py')).find(file => fs.existsSync(file));
  if (!js && !py) return '通知组件不可用';
  const code = js
    ? 'Promise.resolve().then(() => {const m=require(process.argv[1]);return (m.sendNotify||m.default||m)(process.argv[2],process.argv[3])}).catch(()=>{process.exitCode=1})'
    : 'import runpy,sys; runpy.run_path(sys.argv[1])["send"](sys.argv[2],sys.argv[3])';
  const result = spawnSync(js ? process.execPath : 'python3', [js ? '-e' : '-c', code, js || py, TITLE, body],
    { stdio:'ignore', timeout:15_000 });
  return result.status === 0 ? '通知已发送' : '通知发送失败';
}

async function main() {
  const start = Date.now();
  const startText = new Date(start).toISOString();
  const dry = active(process.env.BOHE_DRY_RUN);
  const rawTimeout = Number(process.env.BOHE_TIMEOUT_MS || 20_000);
  const timeout = Number.isInteger(rawTimeout) && rawTimeout >= 1000 && rawTimeout <= 60_000 ? rawTimeout : 20_000;
  const accounts = useAccounts(process.env.BOHE_COOKIE);
  const tasks = Object.fromEntries(KEYS.map(key => [key,0]));
  let successfulAccounts = 0;
  let failedAccounts = 0;
  let skippedAccounts = 0;
  let dryRunPassed = 0;
  let stopped = false;
  log(`🍃 ${TITLE} 开始时间 ${startText}，运行模式 ${dry ? '断网预演' : '正式执行'}，账号数 ${accounts.length}`);
  if (!accounts.length) log('❌ 请填写本人 BOHE_COOKIE');
  for (const account of accounts) {
    if (stopped) {
      skippedAccounts++;
      log(`⏭️ 账号 ${account.index} 服务要求验证或限流，停止后续请求`);
      continue;
    }
    const result = await runAccount(account, dry, timeout);
    for (const key of KEYS) tasks[key] += result.counts[key];
    stopped = result.stopped;
    if (result.counts.failure) failedAccounts++;
    else if (dry) dryRunPassed++;
    else successfulAccounts++;
  }
  const status = !accounts.length ? 'configuration-error' :
    failedAccounts ? (successfulAccounts ? 'partial-failure' : 'failure') : dry ? 'dry-run' : 'success';
  const { text:footer } = await qinglongRandomText({ dryRun:dry || stopped });
  const accountText = `账号 ${accounts.length}，成功 ${successfulAccounts}，失败 ${failedAccounts}，预演 ${dryRunPassed}，跳过 ${skippedAccounts}`;
  const taskText = `任务 ${tasks.total}，成功 ${tasks.success}，已完成 ${tasks.alreadyComplete}，跳过 ${tasks.skipped}，失败 ${tasks.failure}`;
  const notification = send(`状态 ${status}\n${accountText}\n${taskText}\n${footer}`,dry);
  const finishedAt = new Date().toISOString();
  log(accountText);
  log(taskText);
  log(`⏱️ 完成时间 ${finishedAt}，总耗时 ${Date.now()-start}ms，${notification}，最终状态 ${status}`);
  const summary = {task:TITLE,catalogId:CATALOG_ID,mode:dry?'dry-run':'live',accounts:accounts.length,
    successfulAccounts,failedAccounts,skippedAccounts,dryRunPassed,tasks,status,notification,
    startedAt:startText,finishedAt,durationMs:Date.now()-start};
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify(summary));
  qinglongReadableLog(footer);
  process.exitCode = !accounts.length ? 2 : failedAccounts ? 1 : 0;
}

main().catch(async () => {
  log('❌ 执行异常，详情已脱敏');
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify({ task:TITLE, catalogId:CATALOG_ID, status:'failure', finishedAt:new Date().toISOString() }));
  qinglongReadableLog((await qinglongRandomText({ dryRun:true })).text);
  process.exitCode = 1;
});
