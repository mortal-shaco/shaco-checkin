#!/usr/bin/env node
// name: 词霸每日一句
// cron: 0 25 11 * * *
/**
 * name: 词霸每日一句
 * cron: 0 25 11 * * *
 *
 * 原项目：ql_sign_script
 * 原项目地址：https://github.com/unitaryhighs/ql_sign_script
 * 原脚本路径：sign/ciba.js
 * SPDX-License-Identifier: MIT
 *
 * CIBA_LIST（必填，非凭据）：每行一项显示配置。
 * 推荐格式：配置名称|中文开关|英文开关，例如“每日一句|是|是”。
 * 为兼容旧配置，单个非空值默认同时显示中文和英文；字段分隔符也兼容 @。
 * 账号之间不得使用字段分隔符；本服务本身无需账号，多个非空行仅表示多项显示配置。
 *
 * CIBA_DRY_RUN=1 时完全断网，只验证配置、流程、日志和汇总。
 */

'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "词霸每日一句";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["CIBA_DRY_RUN"] || ''));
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


const fs = require('fs');
const path = require('path');
const https = require('https');

const TASK_NAME = '词霸每日一句';
const CATALOG_ID = '5901669d3162577e';
const API_URL = 'https://open.iciba.com/dsapi/';
const REQUEST_TIMEOUT_MS = 10_000;
const MAX_RESPONSE_BYTES = 64 * 1024;
const DRY_RUN_ENV = 'CIBA_DRY_RUN';
const TRUTHY = new Set(['1', 'true', 'yes', 'on', '是', '启用']);
const FALSEY = new Set(['0', 'false', 'no', 'off', '否', '禁用']);

function nowParts() {
  const parts = new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(new Date());
  return Object.fromEntries(parts.filter((part) => part.type !== 'literal').map((part) => [part.type, part.value]));
}

function dateTime() {
  const value = nowParts();
  return `${value.year}-${value.month}-${value.day} ${value.hour}:${value.minute}:${value.second}`;
}

function clock() {
  const value = nowParts();
  return `${value.hour}:${value.minute}:${value.second}`;
}

function elapsedMs(startedAt) {
  return Number(process.hrtime.bigint() - startedAt) / 1e6;
}

function logStage(configIndex, stageIndex, stageTotal, name, message, startedAt, icon = '') {
  const scope = configIndex == null ? '任务' : `配置 ${configIndex}`;
  const duration = startedAt == null ? '' : `，耗时 ${elapsedMs(startedAt).toFixed(0)}ms`;
  qinglongReadableLog(`[${clock()}] [${scope}] [${stageIndex}/${stageTotal}] ${name}：${icon}${message}${duration}`);
}

function isEnabled(value) {
  return TRUTHY.has(String(value || '').trim().toLowerCase());
}

function parseSwitch(value, defaultValue) {
  const normalized = String(value || '').trim().toLowerCase();
  if (!normalized) return defaultValue;
  if (TRUTHY.has(normalized)) return true;
  if (FALSEY.has(normalized)) return false;
  throw new Error('显示开关只能填写“是/否、1/0、true/false、on/off”');
}

function parseConfigurations(rawValue) {
  if (!rawValue || !rawValue.trim()) {
    throw new Error('缺少必填环境变量 CIBA_LIST');
  }

  return rawValue
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line, index) => {
      const delimiter = line.includes('|') ? '|' : line.includes('@') ? '@' : null;
      const fields = delimiter ? line.split(delimiter) : [line];
      const showChinese = parseSwitch(fields[1], true);
      const showEnglish = parseSwitch(fields[2], true);
      if (!showChinese && !showEnglish) {
        throw new Error(`第 ${index + 1} 行至少需要启用中文或英文中的一项`);
      }
      return { index: index + 1, showChinese, showEnglish };
    });
}

function normalizedText(value) {
  return typeof value === 'string' ? value.replace(/\s+/g, ' ').trim() : '';
}

function validateBusinessResponse(payload, config) {
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
    throw new Error('接口返回的 JSON 不是对象');
  }

  const chinese = normalizedText(payload.note);
  const english = normalizedText(payload.content);
  if (config.showChinese && !chinese) throw new Error('接口响应缺少中文释义 note');
  if (config.showEnglish && !english) throw new Error('接口响应缺少英文原文 content');
  return { chinese, english };
}

function requestDailySentence() {
  return new Promise((resolve, reject) => {
    const target = new URL(API_URL);
    if (target.protocol !== 'https:') {
      reject(new Error('拒绝访问非 HTTPS 接口'));
      return;
    }

    const request = https.get(target, {
      headers: {
        Accept: 'application/json',
        'User-Agent': 'Qinglong-Ciba-Maintained/1.0',
      },
    }, (response) => {
      let receivedBytes = 0;
      const chunks = [];

      response.on('data', (chunk) => {
        receivedBytes += chunk.length;
        if (receivedBytes > MAX_RESPONSE_BYTES) {
          response.destroy(new Error('接口响应超过 64 KiB 安全上限'));
          return;
        }
        chunks.push(chunk);
      });

      response.on('end', () => {
        if (response.statusCode !== 200) {
          reject(new Error(`接口 HTTP 状态码为 ${response.statusCode || '未知'}`));
          return;
        }
        try {
          resolve(JSON.parse(Buffer.concat(chunks).toString('utf8')));
        } catch {
          reject(new Error('接口返回的内容不是有效 JSON'));
        }
      });

      response.on('error', reject);
    });

    request.setTimeout(REQUEST_TIMEOUT_MS, () => {
      request.destroy(new Error(`接口请求超过 ${REQUEST_TIMEOUT_MS / 1000} 秒`));
    });
    request.on('error', reject);
  });
}

function dryRunPayload() {
  return {
    note: '预演中文释义',
    content: 'Dry-run English sentence.',
  };
}

function wildcardMatches(pattern, value) {
  const escaped = pattern.replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*');
  return new RegExp(`^${escaped}$`, 'i').test(value);
}

function notificationEnabled() {
  const globalSwitch = String(process.env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase();
  if (FALSEY.has(globalSwitch)) return { enabled: false, reason: '已由 QINGLONG_NOTIFY 关闭' };
  if (globalSwitch !== 'auto' && !TRUTHY.has(globalSwitch)) {
    qinglongReadableLog(`[${clock()}] ⚠️ QINGLONG_NOTIFY 值无法识别，按 auto 处理`);
  }

  if (Object.prototype.hasOwnProperty.call(process.env, 'QINGLONG_NOTIFY_SCRIPTS')) {
    const rawSelection = process.env.QINGLONG_NOTIFY_SCRIPTS.trim();
    if (!rawSelection) return { enabled: false, reason: 'QINGLONG_NOTIFY_SCRIPTS 为空' };
    const selectors = rawSelection.split(/[,;\s]+/).filter(Boolean);
    const identities = [CATALOG_ID, 'output/candidate.js', 'candidate.js'];
    const selected = selectors.some((selector) => selector === '*' || identities.some((identity) => wildcardMatches(selector, identity)));
    return selected
      ? { enabled: true, reason: '已被 QINGLONG_NOTIFY_SCRIPTS 选中' }
      : { enabled: false, reason: '未被 QINGLONG_NOTIFY_SCRIPTS 选中' };
  }

  return { enabled: true, reason: '计划任务默认启用' };
}

function notifierCandidates() {
  const candidates = [];
  if (process.env.QINGLONG_NOTIFY_DIR) {
    candidates.push(path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'));
  }
  candidates.push('/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js');
  return [...new Set(candidates)];
}

async function sendNotification(body, dryRun) {
  const selection = notificationEnabled();
  if (!selection.enabled) {
    qinglongReadableLog(`[${clock()}] ⏭️ 通知：${selection.reason}`);
    return 'disabled';
  }
  if (dryRun) {
    qinglongReadableLog(`[${clock()}] ⏭️ 通知：断网预演不调用外部通知通道`);
    return 'dry-run-skipped';
  }

  for (const candidate of notifierCandidates()) {
    if (!fs.existsSync(candidate)) continue;
    try {
      const loaded = require(candidate);
      const send = typeof loaded === 'function'
        ? loaded
        : typeof loaded.sendNotify === 'function'
          ? loaded.sendNotify
          : typeof loaded.default === 'function'
            ? loaded.default
            : null;
      if (!send) continue;
      await Promise.resolve(send(TASK_NAME, body));
      qinglongReadableLog(`[${clock()}] ✅ 通知：已通过 sendNotify.js 提交`);
      return 'sent';
    } catch (error) {
      qinglongReadableLog(`[${clock()}] ⚠️ 通知失败：${error instanceof Error ? error.message : '未知错误'}`);
      return 'failed';
    }
  }

  qinglongReadableLog(`[${clock()}] ⚠️ 通知不可用：未找到 sendNotify.js，业务退出码保持不变`);
  return 'unavailable';
}

async function runConfiguration(config, dryRun) {
  const configStartedAt = process.hrtime.bigint();
  const stats = { total: 2, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };

  let stageStartedAt = process.hrtime.bigint();
  logStage(config.index, 1, 2, '检查显示配置', `中文=${config.showChinese ? '是' : '否'}，英文=${config.showEnglish ? '是' : '否'}`, stageStartedAt, '✅ ');
  stats.success += 1;

  stageStartedAt = process.hrtime.bigint();
  try {
    const payload = dryRun ? dryRunPayload() : await requestDailySentence();
    const result = validateBusinessResponse(payload, config);
    logStage(config.index, 2, 2, dryRun ? '验证模拟响应' : '请求词霸接口', dryRun ? '断网模拟响应通过业务校验' : 'HTTP 200 且业务字段完整', stageStartedAt, '✅ ');
    if (config.showEnglish) qinglongReadableLog(`[${clock()}] [配置 ${config.index}] 英文：${result.english}`);
    if (config.showChinese) qinglongReadableLog(`[${clock()}] [配置 ${config.index}] 中文：${result.chinese}`);
    stats.success += 1;
    qinglongReadableLog(`[${clock()}] [配置 ${config.index}] 结果：✅ ${dryRun ? '断网模拟验证通过' : '词霸每日一句获取成功'}`);
  } catch (error) {
    stats.failed += 1;
    logStage(config.index, 2, 2, dryRun ? '验证模拟响应' : '请求词霸接口', error instanceof Error ? error.message : '未知错误', stageStartedAt, '❌ ');
    qinglongReadableLog(`[${clock()}] [配置 ${config.index}] 结果：❌ 失败`);
  }

  qinglongReadableLog(`[${clock()}] [配置 ${config.index}] 统计：总任务 ${stats.total}，成功 ${stats.success}，已完成 ${stats.alreadyComplete}，跳过 ${stats.skipped}，失败 ${stats.failed}，耗时 ${elapsedMs(configStartedAt).toFixed(0)}ms`);
  return stats;
}

async function main() {
  const runStartedAt = process.hrtime.bigint();
  const startTime = dateTime();
  const dryRun = isEnabled(process.env[DRY_RUN_ENV]);
  let configurations = [];
  let configurationError = null;

  try {
    configurations = parseConfigurations(process.env.CIBA_LIST || '');
  } catch (error) {
    configurationError = error instanceof Error ? error.message : '配置解析失败';
  }

  qinglongReadableLog('========================================');
  qinglongReadableLog(`任务名称: ${TASK_NAME}`);
  qinglongReadableLog(`开始时间: ${startTime}`);
  qinglongReadableLog(`运行模式: ${dryRun ? 'DRY-RUN（完全断网）' : 'LIVE'}`);
  qinglongReadableLog('账号数量: 0（词霸公开接口无需账号）');
  qinglongReadableLog(`配置数量: ${configurations.length}`);
  qinglongReadableLog('========================================');

  const totals = { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };
  let succeededConfigurations = 0;
  let failedConfigurations = 0;

  if (configurationError) {
    logStage(null, 1, 1, '检查任务配置', configurationError, runStartedAt, '❌ ');
    failedConfigurations = 1;
    totals.total = 1;
    totals.failed = 1;
  } else {
    for (const config of configurations) {
      const stats = await runConfiguration(config, dryRun);
      totals.total += stats.total;
      totals.success += stats.success;
      totals.alreadyComplete += stats.alreadyComplete;
      totals.skipped += stats.skipped;
      totals.failed += stats.failed;
      if (stats.failed > 0) failedConfigurations += 1;
      else succeededConfigurations += 1;
    }
  }

  const businessSucceeded = !configurationError && failedConfigurations === 0 && succeededConfigurations === configurations.length;
  const preliminaryStatus = businessSucceeded ? (dryRun ? '预演通过' : '成功') : succeededConfigurations > 0 ? '部分失败' : '失败';
  const notificationBody = `状态：${preliminaryStatus}\n账号总数：0（无需账号）\n配置总数：${configurations.length}\n成功配置：${succeededConfigurations}\n失败配置：${failedConfigurations}`;
  const {text: _qlFooter} = await runSummaryFooter(dryRun);
  const notification = await sendNotification((notificationBody + '\n' + _qlFooter), dryRun);
  const finishTime = dateTime();
  const duration = elapsedMs(runStartedAt);

  qinglongReadableLog('----------------------------------------');
  qinglongReadableLog('账号结果: 本任务无需账号');
  qinglongReadableLog(`配置结果: 总数 ${configurations.length}，成功 ${succeededConfigurations}，失败 ${failedConfigurations}`);
  qinglongReadableLog(`子任务结果: 总数 ${totals.total}，成功 ${totals.success}，已完成 ${totals.alreadyComplete}，跳过 ${totals.skipped}，失败 ${totals.failed}`);
  qinglongReadableLog(`总耗时: ${duration.toFixed(0)}ms`);
  qinglongReadableLog(`完成时间: ${finishTime}`);
  qinglongReadableLog(`通知状态: ${notification}`);
  qinglongReadableLog(`最终状态: ${businessSucceeded ? (dryRun ? '✅ 预演通过' : '✅ 成功') : succeededConfigurations > 0 ? '⚠️ 部分失败' : '❌ 失败'}`);
  qinglongReadableLog('----------------------------------------');

  const summary = {
    task: TASK_NAME,
    catalogId: CATALOG_ID,
    mode: dryRun ? 'dry-run' : 'live',
    accountTotal: 0,
    configurationTotal: configurations.length,
    configurationSucceeded: succeededConfigurations,
    configurationFailed: failedConfigurations,
    subtaskTotal: totals.total,
    subtaskSucceeded: totals.success,
    subtaskAlreadyComplete: totals.alreadyComplete,
    subtaskSkipped: totals.skipped,
    subtaskFailed: totals.failed,
    accountStatistics: {total: 0, success: 0, dryRunPassed: 0, failed: 0},
    taskStatistics: {...totals, success: dryRun ? 0 : totals.success, dryRunChecks: dryRun ? totals.success : 0},
    notification,
    durationMs: Math.round(duration),
    finishTime,
    status: businessSucceeded ? (dryRun ? 'dry-run' : 'success') : succeededConfigurations > 0 ? 'partial-failure' : configurationError ? 'configuration-error' : 'failure',
  };
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify(summary)}`);
  if (dryRun && businessSucceeded) qinglongReadableLog("DRY_RUN_OK：模拟响应验证通过");
  process.exitCode = businessSucceeded ? 0 : 1;
  qinglongReadableLog(_qlFooter);
}

main().catch(async (error) => {
  const message = error instanceof Error ? error.message : '未知致命错误';
  const finishTime = dateTime();
  qinglongReadableLog(`[${clock()}] ❌ 致命错误：${message}`);
  const {text: _qlFooter} = await runSummaryFooter(true);
  const notification = await sendNotification(('状态：失败\n账号总数：0（无需账号）\n成功配置：0\n失败配置：1' + '\n' + _qlFooter), isEnabled(process.env[DRY_RUN_ENV]));
  qinglongReadableLog(`最终状态: ❌ 失败`);
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify({ task: TASK_NAME, catalogId: CATALOG_ID, mode: isEnabled(process.env[DRY_RUN_ENV]) ? 'dry-run' : 'live', accountTotal: 0, configurationTotal: 0, configurationSucceeded: 0, configurationFailed: 1,
    accountStatistics: {total: 0, success: 0, dryRunPassed: 0, failed: 0},
    taskStatistics: {total: 1, success: 0, dryRunChecks: 0, alreadyComplete: 0, skipped: 0, failed: 1}, notification, finishTime, status: 'failure' })}`);
  process.exitCode = 1;
  qinglongReadableLog(_qlFooter);
});
