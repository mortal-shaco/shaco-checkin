#!/usr/bin/env node
// name: 学姐吧每日签到
// cron: 0 50 11 * * *
/*
 * name: 学姐吧签到
 * cron: 0 50 11 * * *
 *
 * ql_sign_script : https://github.com/unitaryhighs/ql_sign_script
 * Source: sign/xuejieba.js (MIT License)
 * SPDX-License-Identifier: MIT
 *
 * 必填环境变量：XUEJIEBA_COOKIE_LIST
 * 每行一个账号 Cookie，Cookie 内必须包含 b2_token，例如字段形式为：
 * gg_info=<值>; b2_token=<值>
 * 请登录学姐吧后，从浏览器开发者工具的网络请求标头中复制完整 Cookie。
 * 不要把真实 Cookie 写入脚本、日志或公开仓库。
 *
 * 可选环境变量：
 * XUEJIEBA_DRY_RUN=1       完全断网预演
 * XUEJIEBA_TIMEOUT_MS=10000 请求超时毫秒数（1000~60000）
 * QINGLONG_NOTIFY=auto     通知开关：auto/1/0 等
 * QINGLONG_NOTIFY_SCRIPTS  auto 模式下的脚本选择器列表
 */

'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "学姐吧每日签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["XUEJIEBA_DRY_RUN"] || ''));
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


const https = require('https');
const fs = require('fs');
const path = require('path');

const TASK_NAME = '学姐吧签到';
const CATALOG_ID = '0630d19a6fd1dd0b';
const CREDENTIAL_ENV = 'XUEJIEBA_COOKIE_LIST';
const DRY_RUN_ENV = 'XUEJIEBA_DRY_RUN';
const ENDPOINT = new URL('https://xuejieba2026.com/wp-json/b2/v1/userMission');
const MAX_RESPONSE_BYTES = 64 * 1024;
const DEFAULT_TIMEOUT_MS = 10000;

function nowText(date = new Date()) {
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(date).replaceAll('/', '-');
}

function timeOnly() {
  return nowText().split(' ')[1];
}

function elapsedMs(startedAt) {
  return Date.now() - startedAt;
}

function envEnabled(name) {
  return /^(1|true|yes|on)$/i.test(String(process.env[name] || '').trim());
}

function timeoutMs() {
  const value = Number.parseInt(process.env.XUEJIEBA_TIMEOUT_MS || '', 10);
  return Number.isFinite(value) && value >= 1000 && value <= 60000
    ? value
    : DEFAULT_TIMEOUT_MS;
}

function parseAccounts(raw) {
  return String(raw || '')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
}

function tokenFromCookie(cookie) {
  const match = String(cookie).match(/(?:^|;\s*)b2_token=([^;]+)/i);
  return match ? match[1].trim() : '';
}

function sanitizeMessage(value) {
  if (typeof value !== 'string' && typeof value !== 'number') return '服务未提供可识别的结果说明';
  let text = String(value)
    .replace(/<[^>]*>/g, ' ')
    .replace(/bearer\s+[A-Za-z0-9._~+/=-]+/gi, 'Bearer [已隐藏]')
    .replace(/(?:b2_token|token|cookie|session|device[_-]?id)\s*[=:]\s*[^\s;,]+/gi, '$1=[已隐藏]')
    .replace(/\b1\d{10}\b/g, '[手机号已隐藏]')
    .replace(/[A-Za-z0-9_-]{48,}/g, '[敏感值已隐藏]')
    .replace(/\s+/g, ' ')
    .trim();
  if (!text) text = '服务未提供可识别的结果说明';
  return text.slice(0, 160);
}

function safeNumber(value) {
  if (typeof value === 'number' && Number.isFinite(value)) return String(value);
  if (typeof value === 'string' && /^-?\d+(?:\.\d+)?$/.test(value.trim())) return value.trim();
  return null;
}

function safeIdentityValue(value, allowNumeric) {
  if (typeof value !== 'string' && typeof value !== 'number') return '';
  const text = String(value).replace(/\s+/g, ' ').trim().slice(0, 80);
  if (!text) return '';
  if (!allowNumeric && /^\+?\d[\d -]{6,}$/.test(text)) return '';
  return sanitizeMessage(text);
}

function findIdentity(payload) {
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) return '';
  const containers = [payload, payload.user, payload.data, payload.mission].filter(
    (item) => item && typeof item === 'object' && !Array.isArray(item),
  );
  const nameKeys = ['nickname', 'nick_name', 'username', 'user_name', 'display_name'];
  for (const container of containers) {
    for (const key of nameKeys) {
      const identity = safeIdentityValue(container[key], false);
      if (identity) return `${key}：${identity}`;
    }
  }
  for (const container of containers) {
    for (const key of ['uid', 'user_id']) {
      const identity = safeIdentityValue(container[key], true);
      if (identity) return `${key}：${identity}`;
    }
  }
  return '';
}

function businessResult(statusCode, payload) {
  if (statusCode !== 200) {
    const message = payload && typeof payload === 'object'
      ? payload.message || payload.error
      : undefined;
    return { ok: false, state: 'failure', detail: `HTTP ${statusCode}：${sanitizeMessage(message || '签到请求失败')}` };
  }

  if (
    payload
    && typeof payload === 'object'
    && !Array.isArray(payload)
    && payload.mission
    && typeof payload.mission === 'object'
    && !Array.isArray(payload.mission)
  ) {
    const mission = payload.mission;
    const credit = safeNumber(payload.credit != null ? payload.credit : mission.credit);
    const always = safeNumber(mission.always);
    const totalCredit = safeNumber(mission.my_credit);
    const details = ['签到成功'];
    if (credit !== null) details.push(`积分+${credit}`);
    if (always !== null) details.push(`连续签到${always}天`);
    if (totalCredit !== null) details.push(`当前积分${totalCredit}`);
    return { ok: true, state: 'success', detail: details.join('，') };
  }

  const numeric = safeNumber(payload);
  if (numeric !== null) {
    return { ok: true, state: 'alreadyComplete', detail: `今日已签到（今日积分+${numeric}）` };
  }

  const message = payload && typeof payload === 'object'
    ? payload.message || payload.error
    : undefined;
  const detail = sanitizeMessage(message || '响应缺少可验证的签到成功字段');
  if (/(今日|今天).*(已签到|签到过)|已完成.*签到|请勿重复签到/.test(detail)) {
    return { ok: true, state: 'alreadyComplete', detail };
  }
  return { ok: false, state: 'failure', detail };
}

function networkFailureReason(error) {
  const code = error && typeof error.code === 'string' ? error.code : '';
  const known = {
    ETIMEDOUT: '请求超时',
    ECONNRESET: '连接被重置',
    ECONNREFUSED: '连接被拒绝',
    ENOTFOUND: '域名解析失败',
    EAI_AGAIN: '域名解析暂时失败',
    ERESPONSETOOLARGE: '响应内容超过安全限制',
  };
  return known[code] || '网络请求失败';
}

function requestMission(cookie, token) {
  return new Promise((resolve, reject) => {
    let settled = false;
    const finishReject = (error) => {
      if (settled) return;
      settled = true;
      reject(error);
    };
    const request = https.request({
      protocol: ENDPOINT.protocol,
      hostname: ENDPOINT.hostname,
      port: ENDPOINT.port || 443,
      path: `${ENDPOINT.pathname}${ENDPOINT.search}`,
      method: 'POST',
      headers: {
        'User-Agent': 'Mozilla/5.0 (Linux; Qinglong) AppleWebKit/537.36 Chrome/150.0.0.0 Safari/537.36',
        Cookie: cookie,
        Authorization: `Bearer ${token}`,
        Origin: 'https://xuejieba2026.com',
        Referer: 'https://xuejieba2026.com/bbs',
        Accept: 'application/json, text/plain, */*',
        'Content-Length': '0',
      },
      timeout: timeoutMs(),
    }, (response) => {
      const chunks = [];
      let bytes = 0;
      response.on('data', (chunk) => {
        bytes += chunk.length;
        if (bytes > MAX_RESPONSE_BYTES) {
          const error = new Error('response too large');
          error.code = 'ERESPONSETOOLARGE';
          response.destroy(error);
          return;
        }
        chunks.push(chunk);
      });
      response.on('error', finishReject);
      response.on('end', () => {
        if (settled) return;
        const body = Buffer.concat(chunks).toString('utf8').replace(/^\uFEFF/, '');
        let payload;
        try {
          payload = JSON.parse(body);
        } catch {
          settled = true;
          resolve({ statusCode: response.statusCode || 0, invalidJson: true, payload: null });
          return;
        }
        settled = true;
        resolve({ statusCode: response.statusCode || 0, invalidJson: false, payload });
      });
    });
    request.on('timeout', () => {
      const error = new Error('timeout');
      error.code = 'ETIMEDOUT';
      request.destroy(error);
    });
    request.on('error', finishReject);
    request.end();
  });
}

function stage(accountNumber, stageNumber, name, detail, icon = '✅', startedAt = Date.now()) {
  qinglongReadableLog(`[${timeOnly()}] 账号${accountNumber}｜阶段${stageNumber} ${name}｜${icon} ${detail}｜耗时 ${elapsedMs(startedAt)}ms`);
}

async function runAccount(cookie, index, dryRun) {
  const accountStartedAt = Date.now();
  const stats = { total: 1, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };
  qinglongReadableLog(`\n[${timeOnly()}] ── 账号${index}开始 ──`);

  const validationStartedAt = Date.now();
  const token = tokenFromCookie(cookie);
  if (!token) {
    stats.failed = 1;
    stage(index, 1, '参数检查', 'Cookie 缺少 b2_token 字段', '❌', validationStartedAt);
    qinglongReadableLog(`[${timeOnly()}] 账号${index}统计｜总任务 1｜成功 0｜已完成 0｜跳过 0｜失败 1｜耗时 ${elapsedMs(accountStartedAt)}ms`);
    return { ok: false, state: 'failure', stats, identity: '' };
  }
  stage(index, 1, '参数检查', 'Cookie 格式检查通过（敏感值未输出）', '✅', validationStartedAt);

  if (dryRun) {
    const dryStartedAt = Date.now();
    stats.skipped = 1;
    stage(index, 2, '断网预演', '已验证请求配置；未发起网络请求、未执行签到', '⏭️', dryStartedAt);
    qinglongReadableLog(`[${timeOnly()}] 账号${index}统计｜总任务 1｜成功 0｜已完成 0｜跳过 1｜失败 0｜耗时 ${elapsedMs(accountStartedAt)}ms`);
    return { ok: true, state: 'dryRun', stats, identity: '' };
  }

  const requestStartedAt = Date.now();
  try {
    const response = await requestMission(cookie, token);
    if (response.invalidJson) {
      stats.failed = 1;
      stage(index, 2, '执行签到', '服务响应不是有效 JSON，无法验证业务成功', '❌', requestStartedAt);
      qinglongReadableLog(`[${timeOnly()}] 账号${index}统计｜总任务 1｜成功 0｜已完成 0｜跳过 0｜失败 1｜耗时 ${elapsedMs(accountStartedAt)}ms`);
      return { ok: false, state: 'failure', stats, identity: '' };
    }
    const result = businessResult(response.statusCode, response.payload);
    const identity = findIdentity(response.payload);
    if (identity) qinglongReadableLog(`[${timeOnly()}] 账号${index}身份｜${identity}`);
    if (result.ok && result.state === 'success') stats.success = 1;
    else if (result.ok) stats.alreadyComplete = 1;
    else stats.failed = 1;
    stage(index, 2, '执行签到', result.detail, result.ok ? (result.state === 'success' ? '✅' : '☑️') : '❌', requestStartedAt);
    qinglongReadableLog(`[${timeOnly()}] 账号${index}统计｜总任务 1｜成功 ${stats.success}｜已完成 ${stats.alreadyComplete}｜跳过 0｜失败 ${stats.failed}｜耗时 ${elapsedMs(accountStartedAt)}ms`);
    return { ok: result.ok, state: result.state, stats, identity };
  } catch (error) {
    stats.failed = 1;
    stage(index, 2, '执行签到', networkFailureReason(error), '❌', requestStartedAt);
    qinglongReadableLog(`[${timeOnly()}] 账号${index}统计｜总任务 1｜成功 0｜已完成 0｜跳过 0｜失败 1｜耗时 ${elapsedMs(accountStartedAt)}ms`);
    return { ok: false, state: 'failure', stats, identity: '' };
  }
}

function globMatches(pattern, value) {
  const escaped = pattern.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*').replace(/\?/g, '.');
  return new RegExp(`^${escaped}$`, 'i').test(value);
}

function notificationDecision() {
  const rawSwitch = String(process.env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase();
  if (['0', 'false', 'no', 'off'].includes(rawSwitch)) return { enabled: false, reason: '全局开关已关闭' };
  if (['1', 'true', 'yes', 'on'].includes(rawSwitch)) return { enabled: true, reason: '全局开关已开启' };
  if (rawSwitch !== '' && rawSwitch !== 'auto') return { enabled: false, reason: '全局开关值无效，按 auto 处理且未启用' };

  if (!Object.prototype.hasOwnProperty.call(process.env, 'QINGLONG_NOTIFY_SCRIPTS')) {
    return { enabled: false, reason: 'auto 模式仅通知已列出的脚本' };
  }
  const selection = String(process.env.QINGLONG_NOTIFY_SCRIPTS || '').trim();
  if (!selection) return { enabled: false, reason: '脚本选择器为空' };
  const selectors = selection.split(/[,;\s]+/).filter(Boolean);
  const currentFilename = path.basename(process.argv[1] || 'candidate.js');
  const identities = [CATALOG_ID, 'sign/xuejieba.js', 'xuejieba.js', 'candidate.js', currentFilename];
  const matched = selectors.some((selector) => selector === '*' || identities.some((identity) => globMatches(selector, identity)));
  return { enabled: matched, reason: matched ? '脚本选择器匹配' : '脚本选择器未匹配' };
}

function notificationCandidates() {
  const candidates = [];
  if (process.env.QINGLONG_NOTIFY_DIR) {
    candidates.push(path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'));
  }
  candidates.push('/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js');
  return [...new Set(candidates)];
}

async function sendNotification(body) {
  const decision = notificationDecision();
  if (!decision.enabled) return `未启用（${decision.reason}）`;
  for (const candidate of notificationCandidates()) {
    try {
      if (!fs.existsSync(candidate)) continue;
      const moduleValue = require(candidate);
      const sender = typeof moduleValue === 'function'
        ? moduleValue
        : moduleValue && (moduleValue.sendNotify || moduleValue.default);
      if (typeof sender !== 'function') continue;
      await sender(TASK_NAME, body);
      return '发送成功';
    } catch {
      return '发送失败（不影响业务退出码）';
    }
  }
  return '通知组件不可用（不影响业务退出码）';
}

function totalStats(results) {
  return results.reduce((totals, result) => {
    totals.total += result.stats.total;
    totals.success += result.stats.success;
    totals.alreadyComplete += result.stats.alreadyComplete;
    totals.skipped += result.stats.skipped;
    totals.failed += result.stats.failed;
    return totals;
  }, { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 });
}

async function main() {
  const startedAt = Date.now();
  const startedText = nowText(new Date(startedAt));
  const dryRun = envEnabled(DRY_RUN_ENV);
  const accounts = parseAccounts(process.env[CREDENTIAL_ENV]);

  qinglongReadableLog('========================================');
  qinglongReadableLog(`【${TASK_NAME}】`);
  qinglongReadableLog(`开始时间：${startedText}`);
  qinglongReadableLog(`运行模式：${dryRun ? 'DRY_RUN（完全断网）' : 'LIVE'}`);
  qinglongReadableLog(`账号数量：${accounts.length}`);
  qinglongReadableLog('========================================');

  let results = [];
  let businessExitCode = 0;
  let finalStatus;

  if (accounts.length === 0) {
    businessExitCode = 2;
    finalStatus = 'CONFIGURATION_ERROR';
    qinglongReadableLog(`[${timeOnly()}] 阶段1 配置检查｜❌ 缺少必填环境变量 ${CREDENTIAL_ENV}，需每行填写一个账号 Cookie`);
  } else {
    for (let index = 0; index < accounts.length; index += 1) {
      // 顺序执行，避免多个账号同时触发签到接口。
      results.push(await runAccount(accounts[index], index + 1, dryRun));
    }
    const failedAccounts = results.filter((item) => !item.ok).length;
    businessExitCode = failedAccounts > 0 ? 1 : 0;
    finalStatus = dryRun
      ? (businessExitCode === 0 ? 'DRY_RUN' : 'FAILURE')
      : (businessExitCode === 0 ? 'SUCCESS' : (failedAccounts < accounts.length ? 'PARTIAL_FAILURE' : 'FAILURE'));
  }

  const totals = totalStats(results);
  const successfulAccounts = results.filter((item) => item.ok).length;
  const failedAccounts = accounts.length - successfulAccounts;
  const notificationBody = `模式：${dryRun ? '断网预演' : '正式运行'}\n账号总数：${accounts.length}\n成功账号：${successfulAccounts}\n失败账号：${failedAccounts}\n最终状态：${finalStatus}`;
  const {text: _qlFooter} = await runSummaryFooter(dryRun);
  const notificationStatus = await sendNotification((notificationBody + '\n' + _qlFooter));
  const finishedText = nowText();

  qinglongReadableLog('\n----------------------------------------');
  qinglongReadableLog(`账号结果：总数 ${accounts.length}｜成功 ${successfulAccounts}｜失败 ${failedAccounts}`);
  qinglongReadableLog(`子任务结果：总数 ${totals.total}｜成功 ${totals.success}｜已完成 ${totals.alreadyComplete}｜跳过 ${totals.skipped}｜失败 ${totals.failed}`);
  qinglongReadableLog(`总耗时：${elapsedMs(startedAt)}ms`);
  qinglongReadableLog(`完成时间：${finishedText}`);
  qinglongReadableLog(`通知状态：${notificationStatus}`);
  qinglongReadableLog(`最终状态：${finalStatus}`);
  qinglongReadableLog('----------------------------------------');

  const summary = {
    task: 'xuejieba',
    mode: dryRun ? 'dry-run' : 'live',
    status: finalStatus.toLowerCase().replaceAll('_', '-'),
    accounts: { total: accounts.length, success: successfulAccounts, failed: failedAccounts },
    subtasks: totals,
    notification: notificationStatus.startsWith('发送成功') ? 'sent' : (notificationStatus.startsWith('未启用') ? 'disabled' : 'unavailable'),
    exitCode: businessExitCode,
  };
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify(summary)}`);
  process.exitCode = businessExitCode;
  qinglongReadableLog(_qlFooter);
}

main().catch(async () => {
  const {text: _qlFooter} = await runSummaryFooter(true);
  const notificationStatus = await sendNotification(('账号总数：0\n成功账号：0\n失败账号：0\n最终状态：FAILURE' + '\n' + _qlFooter));
  qinglongReadableLog(`通知状态：${notificationStatus}`);
  qinglongReadableLog('最终状态：FAILURE');
  qinglongReadableLog('TASK_SUMMARY={"task":"xuejieba","mode":"unknown","status":"failure","accounts":{"total":0,"success":0,"failed":0},"subtasks":{"total":0,"success":0,"alreadyComplete":0,"skipped":0,"failed":0},"notification":"unavailable","exitCode":1}');
  process.exitCode = 1;
  qinglongReadableLog(_qlFooter);
});
