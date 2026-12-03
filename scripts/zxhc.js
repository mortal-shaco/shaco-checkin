// name: 智行火车每日签到与积分查询
// cron: 24 10 * * *
/*
 * name: 智行火车
 * cron: 0 8 * * *
 * SPDX-License-Identifier: GPL-3.0-only
 * 原始来源：chavyleung/scripts，zxhc/zxhc.js、zxhc/zxhc.cookie.js。
 * 保留上游归属，维护版本按 GPL-3.0-only 分发。
 * Node.js >= 18，无第三方业务依赖。
 * ZXHC_ACCOUNTS：每个非空行一个 JSON 对象：{"headers":{...},"body":"原始请求体"}。
 * 在本人设备登录智行火车，使用本人信任的 HTTPS 调试工具，打开签到页并手动签到，
 * 捕获 m.suanya.cn/restapi/soa2/18903/attendanceDay 的请求头和完整请求体。
 * 将请求头对象与原始 body 合并为上述 JSON；不要分享抓包内容，不要复制响应到日志。
 * 兼容 senku_signheader_zxhc 与 senku_signbody_zxhc（逐行一一对应），不读取 box.dat。
 * ZXHC_DRY_RUN=1：只检查配置和阶段，不发网络请求，也不执行可能联网的通知助手。
 * 默认依次签到、查询积分和优惠券；不发帖、不消费，不重试签到，不自动改版本号。
 * 原文件未提供 cron，维护版采用每日 08:00，可在青龙任务中调整。
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "智行火车每日签到与积分查询";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["ZXHC_DRY_RUN"] || ''));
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
const { spawn } = require('node:child_process');
const NAME = '智行火车';
const SIGN = 'https://m.suanya.cn/restapi/soa2/18903/attendanceDay';
const CREDIT = 'https://m.suanya.cn/restapi/soa2/17679/get2020ZtripIntergrationDailyAttendanceInfo';
const yes = v => /^(1|true|yes|on)$/i.test(v || '');
const no = v => /^(0|false|no|off)$/i.test(v || '');
const lines = v => (v || '').split(/\r?\n/).filter(v => v.trim());
const object = v => v !== null && typeof v === 'object' && !Array.isArray(v);
const started = Date.now();
const dry = yes(process.env.ZXHC_DRY_RUN);
const stamp = () => new Date().toTimeString().slice(0, 8);
const log = text => qinglongReadableLog(`[${stamp()}] ${text}`);
const elapsed = t => Number(((Date.now() - t) / 1000).toFixed(3));
const secrets = new Set();
function remember(value) {
  if (typeof value === 'string' && value.length >= 4) secrets.add(value);
  else if (object(value) || Array.isArray(value)) Object.values(value).forEach(remember);
}
function rememberCredentials(value) {
  if (!object(value) && !Array.isArray(value)) return;
  for (const [key, item] of Object.entries(value)) {
    if (/token|cookie|session|password|secret|signature|authorization|auth|phone|mobile|device|imei|imsi|^sign$/i.test(key)) remember(item);
    else rememberCredentials(item);
  }
}
function identity(res) {
  for (const obj of [res, res.data, res.user, res.data && res.data.user]) {
    if (!object(obj)) continue;
    for (const key of ['nickname', 'nickName', 'username', 'userName', 'displayName', 'publicUid']) {
      const v = obj[key];
      if (typeof v !== 'string' && typeof v !== 'number') continue;
      const text = String(v);
      // 身份字段原样展示，但排除手机号、控制字符和已知凭据内容。
      if (!text || text.length > 120 || /[\r\n\x00-\x1f\x7f]|(?:\+?86[- ]?)?1[3-9]\d{9}/.test(text)) continue;
      if ([...secrets].some(s => text.includes(s))) continue;
      log(`官方账号身份：${text}`);
      return;
    }
  }
}
function parseAccount(raw) {
  let val;
  try { val = JSON.parse(raw); } catch { throw new Error('账号 JSON 无效'); }
  if (!object(val) || !object(val.headers) || !Object.keys(val.headers).length) throw new Error('缺少请求头对象');
  remember(val.headers);
  const body = typeof val.body === 'string' ? val.body : object(val.body) ? JSON.stringify(val.body) : '';
  if (!body.trim()) throw new Error('缺少完整请求体');
  remember(body);
  try { rememberCredentials(JSON.parse(body)); }
  catch { for (const [key, value] of new URLSearchParams(body)) rememberCredentials({ [key]: value }); }
  const headers = Object.create(null);
  const ignored = new Set(['host', 'content-length', 'connection', 'transfer-encoding', 'accept-encoding', 'proxy-connection']);
  for (const [name, value] of Object.entries(val.headers)) {
    if (name.startsWith(':')) continue;
    const key = name.toLowerCase();
    if (!/^[!#$%&'*+.^_`|~0-9a-z-]+$/.test(key) || typeof value !== 'string' || /[\r\n]/.test(value)) throw new Error('请求头格式无效');
    if (ignored.has(key)) continue;
    if (Object.hasOwn(headers, key)) throw new Error('请求头大小写重复');
    headers[key] = value;
  }
  if (!Object.keys(headers).length) throw new Error('缺少有效请求头');
  headers['content-type'] ||= 'application/x-www-form-urlencoded';
  headers['accept-encoding'] = 'identity';
  headers['content-length'] = String(Buffer.byteLength(body));
  return { headers, body };
}
function accountLines() {
  if ((process.env.ZXHC_ACCOUNTS || '').trim()) return lines(process.env.ZXHC_ACCOUNTS);
  const h = lines(process.env.senku_signheader_zxhc);
  const b = lines(process.env.senku_signbody_zxhc);
  if (h.length !== b.length) throw new Error('兼容变量的请求头与请求体行数必须一致');
  return h.map((header, i) => {
    // 将单账号格式错误保留到账号循环，避免阻断其他账号。
    try { return JSON.stringify({ headers: JSON.parse(header), body: b[i] }); }
    catch { return '{}'; }
  });
}
function post(url, account) {
  if (dry) throw new Error('预演禁止网络请求');
  return new Promise((resolve, reject) => {
    let done = false;
    let req;
    const timer = setTimeout(() => {
      finish(new Error('请求超时'));
      if (req) req.destroy();
    }, 15000);
    function finish(err, value) {
      if (done) return;
      done = true;
      clearTimeout(timer);
      err ? reject(err) : resolve(value);
    }
    try {
      req = https.request(url, { method: 'POST', headers: account.headers }, res => {
        const parts = [];
        let size = 0;
        res.on('data', part => {
          size += part.length;
          if (size > 1024 * 1024) {
            finish(new Error('响应超过大小限制'));
            res.destroy();
          } else parts.push(part);
        });
        res.on('error', () => finish(new Error('响应传输失败')));
        res.on('aborted', () => finish(new Error('响应中断')));
        res.on('end', () => {
          if (done) return;
          if (res.statusCode < 200 || res.statusCode >= 300) return finish(new Error(`HTTP 状态异常 ${res.statusCode}`));
          try {
            const value = JSON.parse(Buffer.concat(parts).toString('utf8'));
            if (!object(value)) throw new Error();
            finish(null, value);
          } catch { finish(new Error('响应不是有效 JSON 对象')); }
        });
      });
      req.on('error', () => finish(new Error('网络请求失败')));
      req.end(account.body);
    } catch { finish(new Error('无法构造请求')); }
  });
}
function signResult(res) {
  // 参考源码仅明确 resultMessage；不臆造 resultCode 的含义。
  // 未知状态一律失败，避免把 HTTP 200 或任意业务提示误判为成功。
  if (res.success === false || res.isSuccess === false) throw new Error('签到接口明确返回失败');
  const msg = typeof res.resultMessage === 'string' ? res.resultMessage.trim() : '';
  if (/^(?:签到成功|今日签到成功|今日已签到|今天已签到|已签到|您今日已签到|您今天已签到)[！!。.]?$/.test(msg)) {
    return msg.includes('已签到') ? 'alreadyComplete' : 'success';
  }
  throw new Error('签到未得到明确成功或今日已签到确认，请检查凭据及接口契约');
}
function creditResult(res) {
  if (res.success === false || res.isSuccess === false) throw new Error('余额查询接口明确返回失败');
  const parts = [];
  for (const [key, label] of [['credit', '积分'], ['coupon', '优惠券']]) {
    const value = res[key];
    if (value === undefined || value === null) continue;
    if (!['number', 'string'].includes(typeof value) || !/^\d+(?:\.\d+)?$/.test(String(value)) || !Number.isFinite(Number(value))) throw new Error('余额字段格式发生变化');
    parts.push(`${label}: ${value}`);
  }
  if (!parts.length) throw new Error('未返回可验证的积分或优惠券字段');
  return parts.join(' ');
}
function selection() {
  const global = process.env.QINGLONG_NOTIFY || 'auto';
  if (no(global)) return false;
  if (yes(global)) return true;
  const configured = process.env.QINGLONG_NOTIFY_SCRIPTS;
  // 策略为 listed-only；没有指定名单时，本脚本不默认入选。
  if (configured === undefined) return false;
  const names = ['38a2ed952649bfb6', 'zxhc/zxhc.js', 'zxhc.js', path.basename(__filename), path.basename(path.dirname(__filename)) + '/' + path.basename(__filename)];
  return configured.split(/[,;\s]+/).filter(Boolean).some(pattern => {
    const re = new RegExp('^' + pattern.split('*').map(v => v.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*') + '$');
    return names.some(n => re.test(n));
  });
}
async function notify(summary, _qlFooter = '') {
  if (!selection()) return '未入选或全局关闭';
  if (dry) return '预演已生成通知摘要（断网模式不执行通知助手）';
  const paths = [process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'), '/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js'].filter(Boolean);
  const helper = paths.find(p => fs.existsSync(p));
  if (!helper) return '通知助手不可用，保留业务退出码';
  const body = (`模式：${summary.mode}；状态：${summary.status}；账号总数：${summary.accounts}；成功：${summary.success}；失败：${summary.failed}；子任务成功：${summary.tasks.success}；已完成：${summary.tasks.alreadyComplete}；跳过：${summary.tasks.skipped}；失败：${summary.tasks.failed}` + (_qlFooter ? '\n' + _qlFooter : ''));
  // 隔离助手输出与异常，防止助手日志携带凭据，超时不会修改业务结果。
  return new Promise(resolve => {
    let child;
    let timer;
    let settled = false;
    const finish = value => { if (!settled) { settled = true; clearTimeout(timer); resolve(value); } };
    try {
      child = spawn(process.execPath, ['-e', 'Promise.resolve().then(()=>require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).then(()=>process.exit(0),()=>process.exit(1))', helper, NAME, body], { stdio: 'ignore' });
      timer = setTimeout(() => { child.kill('SIGKILL'); finish('通知超时，保留业务退出码'); }, 15000);
      child.on('error', () => finish('通知启动失败，保留业务退出码'));
      child.on('close', code => finish(code === 0 ? '已发送' : '通知失败，保留业务退出码'));
    } catch { finish('通知启动失败，保留业务退出码'); }
  });
}
async function main() {
  qinglongReadableLog(`========== ${NAME} ==========`);
  log(`开始时间：${new Date(started).toISOString()}；模式：${dry ? '断网预演' : '正式执行'}`);
  const summary = { task: NAME, mode: dry ? 'dry-run' : 'live', accounts: 0, success: 0, failed: 0, configurationErrors: 0, tasks: { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 }, results: [] };
  let rows = [];
  try {
    rows = accountLines();
    if (!rows.length) throw new Error('请配置 ZXHC_ACCOUNTS，每个非空行一个账号');
  } catch (err) { summary.configurationErrors++; log(`❌ 配置错误：${err.message}`); }
  summary.accounts = rows.length;
  log(`账号数量：${rows.length}`);
  for (let i = 0; i < rows.length; i++) {
    const begin = Date.now();
    const stats = { account: i + 1, total: 3, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };
    let account;
    log(`账号 ${i + 1} 开始`);
    const stage = async (number, title, action) => {
      const t = Date.now();
      log(`账号 ${i + 1} 阶段 ${number}/3 ${title} 开始`);
      try {
        const result = await action();
        stats[result]++;
        log(`${result === 'skipped' ? '⏭️' : result === 'alreadyComplete' ? '☑️' : '✅'} 账号 ${i + 1} 阶段 ${number}/3 ${title} ${result === 'skipped' ? '预演跳过请求' : result === 'alreadyComplete' ? '今日已完成' : '成功'}；耗时 ${elapsed(t)} 秒`);
      } catch (err) {
        stats.failed++;
        log(`❌ 账号 ${i + 1} 阶段 ${number}/3 ${title}：${err.message}；耗时 ${elapsed(t)} 秒`);
      }
    };
    await stage(1, '校验账号配置', async () => {
      account = parseAccount(rows[i]);
      return 'success';
    });
    if (!account) {
      summary.configurationErrors++;
      stats.skipped += 2;
      log(`⏭️ 账号 ${i + 1} 阶段 2/3 每日签到、阶段 3/3 积分与优惠券查询：配置无效，跳过；耗时 0 秒`);
    } else {
      await stage(2, '每日签到', async () => {
        if (dry) return 'skipped';
        const res = await post(SIGN, account);
        identity(res);
        return signResult(res);
      });
      await stage(3, '积分与优惠券查询', async () => {
        if (dry) return 'skipped';
        const res = await post(CREDIT, account);
        identity(res);
        log(creditResult(res));
        return 'success';
      });
    }
    if (stats.failed) summary.failed++; else summary.success++;
    stats.elapsedSeconds = elapsed(begin);
    summary.results.push(stats);
    for (const key of Object.keys(summary.tasks)) summary.tasks[key] += stats[key];
    log(`账号 ${i + 1} 统计：总任务 ${stats.total}；成功 ${stats.success}；已完成 ${stats.alreadyComplete}；跳过 ${stats.skipped}；失败 ${stats.failed}；耗时 ${stats.elapsedSeconds} 秒`);
  }
  const failed = summary.failed > 0 || summary.configurationErrors > 0;
  summary.status = summary.configurationErrors ? 'configuration-error' : failed ? (summary.success ? 'partial-failure' : 'failure') : dry ? 'dry-run' : 'success';
  process.exitCode = failed ? 1 : 0;
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dry, timeoutMs: 3000});
  try { summary.notification = await notify(summary, _qlRunFooter); } catch { summary.notification = '通知失败，保留业务退出码'; }
  summary.elapsedSeconds = elapsed(started);
  summary.finishedAt = new Date().toISOString();
  qinglongReadableLog('----------------------------------------');
  log(`账号统计：总数 ${summary.accounts}；成功 ${summary.success}；失败 ${summary.failed}；配置错误 ${summary.configurationErrors}`);
  log(`子任务统计：总数 ${summary.tasks.total}；成功 ${summary.tasks.success}；已完成 ${summary.tasks.alreadyComplete}；跳过 ${summary.tasks.skipped}；失败 ${summary.tasks.failed}`);
  log(`通知状态：${summary.notification}`);
  log(`完成时间：${summary.finishedAt}；总耗时 ${summary.elapsedSeconds} 秒；最终状态：${summary.status}`);
  if (dry && !failed) log('DRY_RUN_OK：配置有效，未发起网络请求');
  if (!dry && !failed) log('ZXHC_SUCCESS：所有账号签到和余额查询均已验证');
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify(summary));
  qinglongReadableLog(_qlRunFooter);
}
main().catch(() => { process.exitCode = 1; console.error('任务异常结束，未输出原始异常以保护凭据'); });
