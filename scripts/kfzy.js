#!/usr/bin/env node
// name: 夸父资源社签到
// cron: 0 40 11 * * *
/*
 * 夸父资源社签到（独立维护版）
 * 上游来源：unitaryhighs/ql_sign_script/sign/kfzy.js
 * 上游项目标识：ql_sign_script : https://github.com/unitaryhighs/ql_sign_script
 * 许可证：MIT（保留上游署名与许可信息）
 *
 * 必需环境变量：
 *   KFZY_COOKIE_LIST  每行一个账号 Cookie，必须同时包含 bbs_sid 与 bbs_token。
 * 可选环境变量：
 *   KFZY_DRY_RUN=1    完全断网预演，仅校验配置，不执行签到。
 *   QINGLONG_NOTIFY   auto/1/0，默认 auto；设为 0 可关闭通知。
 *   QINGLONG_NOTIFY_SCRIPTS  通知脚本选择器；支持逗号、分号、空白分隔，* 表示全部。
 */

'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "夸父资源社签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["KFZY_DRY_RUN"] || ''));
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

const TASK_NAME = '夸父资源社签到';
const CATALOG_ID = 'ec84855cfbf1a288';
const DRY_RUN_ENV = 'KFZY_DRY_RUN';
const REQUEST_TIMEOUT_MS = 15000;
const MAX_RESPONSE_BYTES = 64 * 1024;
const ENDPOINT = 'https://www.kfzy.net/my-sign.htm';
const startedAt = Date.now();

function now() {
  return new Date().toLocaleTimeString('zh-CN', { hour12: false });
}

function isoNow() {
  return new Date().toISOString();
}

function elapsedText(start) {
  return `${Date.now() - start}ms`;
}

function isEnabled(value) {
  return ['1', 'true', 'yes', 'on'].includes(String(value || '').trim().toLowerCase());
}

function redactText(value) {
  return String(value == null ? '' : value)
    .replace(/(bbs_sid|bbs_token|cookie|token|session|authorization)\s*[=:]\s*[^\s;,]+/gi, '$1=[已隐藏]')
    .replace(/\b1[3-9]\d{9}\b/g, '[手机号已隐藏]')
    .replace(/[\r\n\t]+/g, ' ')
    .replace(/<br\s*\/?>/gi, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 240);
}

function safeIdentity(value, allowNumericUid = false) {
  if (typeof value !== 'string' && typeof value !== 'number') return '';
  const text = String(value).replace(/[\r\n\t]/g, ' ').trim().slice(0, 80);
  if (!text || /@/.test(text)) return '';
  if (!allowNumericUid && /^1[3-9]\d{9}$/.test(text)) return '';
  return text;
}

function findIdentity(payload) {
  const containers = [payload, payload && payload.data, payload && payload.user].filter(Boolean);
  const names = ['nickname', 'nickName', 'username', 'userName', 'displayName'];
  for (const container of containers) {
    if (typeof container !== 'object') continue;
    for (const key of names) {
      const identity = safeIdentity(container[key]);
      if (identity) return identity;
    }
  }
  const uidKeys = ['uid', 'userId', 'user_id'];
  for (const container of containers) {
    if (typeof container !== 'object') continue;
    for (const key of uidKeys) {
      const identity = safeIdentity(container[key], true);
      if (identity) return identity;
    }
  }
  return '';
}

function validCookie(cookie) {
  const fields = new Map();
  for (const part of cookie.split(';')) {
    const index = part.indexOf('=');
    if (index <= 0) continue;
    fields.set(part.slice(0, index).trim(), part.slice(index + 1).trim());
  }
  return Boolean(fields.get('bbs_sid') && fields.get('bbs_token'));
}

function requestSign(cookie) {
  return new Promise((resolve, reject) => {
    let settled = false;
    const finishReject = (error) => {
      if (settled) return;
      settled = true;
      reject(error);
    };
    const request = https.request(ENDPOINT, {
      method: 'POST',
      headers: {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36',
        Cookie: cookie,
        Origin: 'https://www.kfzy.net',
        Referer: 'https://www.kfzy.net/',
        Accept: 'text/plain, */*; q=0.01',
        'X-Requested-With': 'XMLHttpRequest',
        'Content-Length': '0'
      }
    }, (response) => {
      const chunks = [];
      let size = 0;
      response.on('data', (chunk) => {
        size += chunk.length;
        if (size > MAX_RESPONSE_BYTES) {
          response.destroy(new Error('响应体超过安全上限'));
          return;
        }
        chunks.push(chunk);
      });
      response.on('error', finishReject);
      response.on('end', () => {
        if (settled) return;
        settled = true;
        resolve({ statusCode: response.statusCode || 0, body: Buffer.concat(chunks).toString('utf8') });
      });
    });
    request.setTimeout(REQUEST_TIMEOUT_MS, () => request.destroy(new Error('请求超时')));
    request.on('error', finishReject);
    request.end();
  });
}

function evaluateResponse(response) {
  if (response.statusCode !== 200) {
    return { ok: false, state: 'failure', detail: `HTTP ${response.statusCode}` };
  }
  let payload;
  try {
    payload = JSON.parse(response.body);
  } catch (_error) {
    return { ok: false, state: 'failure', detail: '接口返回的不是有效 JSON' };
  }
  const code = payload && payload.code;
  const message = redactText(payload && (payload.message || payload.msg)) || '接口未返回说明';
  const identity = findIdentity(payload);
  if (String(code) === '0') {
    return { ok: true, state: 'success', detail: message, identity };
  }
  if (/(?:已|已经|今日).*签到|签到.*(?:已完成|完成过|重复)/.test(message)) {
    return { ok: true, state: 'alreadyComplete', detail: message, identity };
  }
  return { ok: false, state: 'failure', detail: `业务码 ${redactText(code)}：${message}`, identity };
}

function wildcardMatch(pattern, value) {
  const escaped = pattern.replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*');
  return new RegExp(`^${escaped}$`, 'i').test(value);
}

function notificationEnabled() {
  const switchValue = String(process.env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase();
  if (['0', 'false', 'no', 'off'].includes(switchValue)) return { enabled: false, reason: '全局开关关闭' };
  if (switchValue !== 'auto' && !['1', 'true', 'yes', 'on'].includes(switchValue)) {
    qinglongReadableLog(`[${now()}] ⚠️ 未识别的 QINGLONG_NOTIFY 值，按 auto 处理`);
  }
  if (Object.prototype.hasOwnProperty.call(process.env, 'QINGLONG_NOTIFY_SCRIPTS')) {
    const raw = String(process.env.QINGLONG_NOTIFY_SCRIPTS || '').trim();
    if (!raw) return { enabled: false, reason: '脚本选择器为空' };
    const selectors = raw.split(/[,;\s]+/).filter(Boolean);
    const identities = [CATALOG_ID, 'sign/kfzy.js', 'kfzy.js', path.basename(__filename)];
    const matched = selectors.some((selector) => selector === '*' || identities.some((id) => wildcardMatch(selector, id)));
    if (!matched) return { enabled: false, reason: '脚本未被通知选择器选中' };
  }
  return { enabled: true, reason: '' };
}

async function sendNotification(body) {
  const policy = notificationEnabled();
  if (!policy.enabled) return { status: 'skipped', detail: policy.reason };
  const candidates = [];
  if (process.env.QINGLONG_NOTIFY_DIR) {
    candidates.push(path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'));
  }
  candidates.push('/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js');
  for (const candidate of [...new Set(candidates)]) {
    if (!fs.existsSync(candidate)) continue;
    try {
      const moduleValue = require(candidate);
      const sender = typeof moduleValue === 'function'
        ? moduleValue
        : moduleValue.sendNotify || moduleValue.default;
      if (typeof sender !== 'function') continue;
      await sender(TASK_NAME, body);
      return { status: 'sent', detail: '通知已发送' };
    } catch (error) {
      return { status: 'failed', detail: `通知发送失败：${redactText(error.message)}` };
    }
  }
  return { status: 'unavailable', detail: '未发现 Qinglong sendNotify.js，业务退出码保持不变' };
}

function printAccountStats(index, stats, accountStart) {
  qinglongReadableLog(`[${now()}] 账号 ${index} 统计：总任务=${stats.total}，成功=${stats.success}，已完成=${stats.alreadyComplete}，跳过=${stats.skipped}，失败=${stats.failure}，耗时=${elapsedText(accountStart)}`);
}

async function main() {
  const dryRun = isEnabled(process.env[DRY_RUN_ENV]);
  const rawAccounts = String(process.env.KFZY_COOKIE_LIST || '');
  const accounts = rawAccounts.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  const totals = { accounts: accounts.length, accountSuccess: 0, accountFailure: 0, total: 0, success: 0, alreadyComplete: 0, skipped: 0, failure: 0 };

  qinglongReadableLog('========================================');
  qinglongReadableLog(`【${TASK_NAME}】`);
  qinglongReadableLog(`开始时间：${isoNow()}`);
  qinglongReadableLog(`运行模式：${dryRun ? 'DRY-RUN（完全断网）' : 'LIVE'}`);
  qinglongReadableLog(`账号数量：${accounts.length}`);
  qinglongReadableLog('========================================');

  if (accounts.length === 0) {
    qinglongReadableLog(`[${now()}] ❌ 配置错误：缺少 KFZY_COOKIE_LIST，每行应填写一个账号 Cookie`);
    totals.accountFailure = 1;
    totals.failure = 1;
  } else {
    for (let offset = 0; offset < accounts.length; offset += 1) {
      const index = offset + 1;
      const accountStart = Date.now();
      const stats = { total: 1, success: 0, alreadyComplete: 0, skipped: 0, failure: 0 };
      totals.total += 1;
      qinglongReadableLog(`\n[${now()}] —— 账号 ${index}/${accounts.length} ——`);
      const stageStart = Date.now();
      qinglongReadableLog(`[${now()}] [1/2] 校验账号参数`);
      if (!validCookie(accounts[offset])) {
        stats.failure = 1;
        totals.failure += 1;
        totals.accountFailure += 1;
        qinglongReadableLog(`[${now()}] ❌ 参数无效：Cookie 必须包含非空的 bbs_sid 和 bbs_token（耗时 ${elapsedText(stageStart)}）`);
        qinglongReadableLog(`[${now()}] [2/2] ⏭️ 跳过签到请求`);
        printAccountStats(index, stats, accountStart);
        continue;
      }
      qinglongReadableLog(`[${now()}] ✅ 参数格式有效（耗时 ${elapsedText(stageStart)}）`);
      const requestStart = Date.now();
      qinglongReadableLog(`[${now()}] [2/2] ${dryRun ? '预演签到' : '执行签到请求'}`);
      if (dryRun) {
        stats.skipped = 1;
        totals.skipped += 1;
        totals.accountSuccess += 1;
        qinglongReadableLog(`[${now()}] ⏭️ DRY-RUN 校验通过，未发起任何网络请求或签到（耗时 ${elapsedText(requestStart)}）`);
        printAccountStats(index, stats, accountStart);
        continue;
      }
      try {
        const response = await requestSign(accounts[offset]);
        const result = evaluateResponse(response);
        const label = result.identity ? `（官方身份：${result.identity}）` : '';
        if (result.ok && result.state === 'success') {
          stats.success = 1;
          totals.success += 1;
          totals.accountSuccess += 1;
          qinglongReadableLog(`[${now()}] ✅ 签到成功${label}：${result.detail}（耗时 ${elapsedText(requestStart)}）`);
        } else if (result.ok) {
          stats.alreadyComplete = 1;
          totals.alreadyComplete += 1;
          totals.accountSuccess += 1;
          qinglongReadableLog(`[${now()}] ☑️ 今日已完成${label}：${result.detail}（耗时 ${elapsedText(requestStart)}）`);
        } else {
          stats.failure = 1;
          totals.failure += 1;
          totals.accountFailure += 1;
          qinglongReadableLog(`[${now()}] ❌ 签到失败${label}：${result.detail}（耗时 ${elapsedText(requestStart)}）`);
        }
      } catch (error) {
        stats.failure = 1;
        totals.failure += 1;
        totals.accountFailure += 1;
        qinglongReadableLog(`[${now()}] ❌ 请求失败：${redactText(error.message)}（耗时 ${elapsedText(requestStart)}）`);
      }
      printAccountStats(index, stats, accountStart);
    }
  }

  const businessExitCode = totals.accountFailure > 0 ? 1 : 0;
  const modeLabel = dryRun ? 'DRY-RUN' : 'LIVE';
  const notificationBody = `${modeLabel}：账号总数 ${totals.accounts}，成功 ${totals.accountSuccess}，失败 ${totals.accountFailure}；子任务成功 ${totals.success}，已完成 ${totals.alreadyComplete}，跳过 ${totals.skipped}，失败 ${totals.failure}。`;
  qinglongReadableLog(`\n[${now()}] [通知] 发送脱敏任务总结`);
  const {text: _qlFooter} = await runSummaryFooter(dryRun);
  const notification = await sendNotification((notificationBody + '\n' + _qlFooter));
  const notifyIcon = notification.status === 'sent' ? '✅' : notification.status === 'skipped' ? '⏭️' : '⚠️';
  qinglongReadableLog(`[${now()}] ${notifyIcon} ${notification.detail}`);

  const finalStatus = businessExitCode === 0 ? (dryRun ? 'dry-run-success' : 'success') : (totals.accountSuccess > 0 ? 'partial-failure' : 'failure');
  const summary = {
    task: TASK_NAME,
    mode: modeLabel,
    accounts: totals.accounts,
    accountSuccess: totals.accountSuccess,
    accountFailure: totals.accountFailure,
    tasks: { total: totals.total, success: totals.success, alreadyComplete: totals.alreadyComplete, skipped: totals.skipped, failure: totals.failure },
    notification: notification.status,
    status: finalStatus,
    exitCode: businessExitCode,
    durationMs: Date.now() - startedAt,
    finishedAt: isoNow()
  };
  qinglongReadableLog('\n========================================');
  qinglongReadableLog(`账号结果：总数=${totals.accounts}，成功=${totals.accountSuccess}，失败=${totals.accountFailure}`);
  qinglongReadableLog(`子任务结果：总数=${totals.total}，成功=${totals.success}，已完成=${totals.alreadyComplete}，跳过=${totals.skipped}，失败=${totals.failure}`);
  qinglongReadableLog(`总耗时：${summary.durationMs}ms`);
  qinglongReadableLog(`完成时间：${summary.finishedAt}`);
  qinglongReadableLog(`通知状态：${notification.status}`);
  qinglongReadableLog(`最终状态：${finalStatus}`);
  qinglongReadableLog('========================================');
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify(summary)}`);
  process.exitCode = businessExitCode;
  qinglongReadableLog(_qlFooter);
}

main().catch(async (error) => {
  const detail = redactText(error && error.message) || '未知异常';
  console.error(`[${now()}] ❌ 未处理异常：${detail}`);
  const {text: _qlFooter} = await runSummaryFooter(true);
  const notification = await sendNotification(('任务异常终止：账号总数 0，成功 0，失败 1。' + '\n' + _qlFooter));
  const summary = {
    task: TASK_NAME,
    mode: isEnabled(process.env[DRY_RUN_ENV]) ? 'DRY-RUN' : 'LIVE',
    accounts: 0,
    accountSuccess: 0,
    accountFailure: 1,
    tasks: { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failure: 1 },
    notification: notification.status,
    status: 'failure',
    exitCode: 1,
    durationMs: Date.now() - startedAt,
    finishedAt: isoNow()
  };
  qinglongReadableLog(`完成时间：${summary.finishedAt}`);
  qinglongReadableLog('最终状态：failure');
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify(summary)}`);
  process.exitCode = 1;
  qinglongReadableLog(_qlFooter);
});
