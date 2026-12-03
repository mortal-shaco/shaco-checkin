// name: 百果园小程序签到
// cron: 34 1 * * *
// SPDX-License-Identifier: GPL-3.0-only
// 来源：chavyleung/scripts，pagoda/pagoda.js、pagoda/pagoda.cookie.js。
// 原始作者归属与许可证保留；本维护版按 GPL-3.0-only 发布。
/**
 * 功能：重放百果园小程序签到 GET；0 为成功，35702 为已签到。
 * 原关联脚本只采集请求，不是额外账号任务；原计划为每日 00:10。
 * PAGODA_ACCOUNTS：每个非空行是一个 JSON 对象，包含 url、headers。
 * 获取：在自己设备受信任的抓包工具中，打开百果园小程序签到页，
 * 找到 https://wx-mini.pagoda.com.cn/api/v1/wxmini/signIn/customer
 * 请求，完整复制 URL（保留查询参数）和请求头，组成单行 JSON。
 * 不预设或猜测鉴权字段；保留实际请求中的 Cookie、Token 等鉴权头。
 * 也接受原 chavy_sign_pagoda 的相同 JSON；主变量设置时优先使用主变量。
 * 不读取 box.dat、不采集他人凭据、不保存会话；会话失效时重新采集。
 * PAGODA_DRY_RUN=1：只校验配置，不发出任何网络请求（包括通知）。
 * Node.js >=18，无第三方依赖。正式运行只产生签到副作用，不自动重试。
 * QINGLONG_NOTIFY=auto 默认仅通知选中脚本；1 强制开启，0 关闭。
 * QINGLONG_NOTIFY_SCRIPTS 可用目录路径、文件名、目录编号或文件名通配符，
 * 以逗号、分号或空白分隔；设置为空表示全部关闭，* 表示全部选中。
 * 通知模块为可选的青龙 sendNotify.js；缺失或失败不改变业务退出码。
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "百果园小程序签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["PAGODA_DRY_RUN"] || ''));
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
const TITLE = '百果园小程序签到';
const ENDPOINT = '/api/v1/wxmini/signIn/customer';
const START = Date.now();
const dryRun = process.env.PAGODA_DRY_RUN === '1';
const sensitiveValues = new Set();
const clock = () => new Date().toTimeString().slice(0, 8);
const log = s => qinglongReadableLog(`[${clock()}] ${s}`);
const duration = start => `${((Date.now() - start) / 1000).toFixed(2)}秒`;
class TaskError extends Error {}
class ServiceStop extends TaskError {}
const RESTRICTED_STATUS = new Set([401, 403, 412, 418, 423, 429, 451, 503]);
const RESTRICTED_NOTICE = /验证码|人机验证|安全验证|风控|访问受限|限流|请求频繁|请先登录|captcha|risk.control|rate.limit|too many requests|verify.{0,16}human/i;

function parseAccount(line) {
  let account;
  try { account = JSON.parse(line); } catch { throw new TaskError('账号 JSON 格式错误'); }
  if (!account || typeof account !== 'object' || Array.isArray(account) || typeof account.url !== 'string') {
    throw new TaskError('账号必须包含完整 url 和 headers');
  }
  let url;
  try { url = new URL(account.url); } catch { throw new TaskError('签到 URL 格式错误'); }
  if (url.protocol !== 'https:' || url.hostname !== 'wx-mini.pagoda.com.cn' ||
      (url.port && url.port !== '443') || url.pathname !== ENDPOINT || url.username || url.password || url.hash) {
    throw new TaskError('签到 URL 必须是原百果园 HTTPS 签到接口');
  }
  if (account.method && String(account.method).toUpperCase() !== 'GET') {
    throw new TaskError('参考源码仅支持签到 GET 请求');
  }
  if (!account.headers || typeof account.headers !== 'object' || Array.isArray(account.headers) || !Object.keys(account.headers).length) {
    throw new TaskError('缺少实际采集的签到请求头');
  }
  const headers = {};
  for (const [key, value] of Object.entries(account.headers)) {
    if (typeof value !== 'string' || !/^[!#$%&'*+.^_`|~0-9A-Za-z-]+$/.test(key) || /[^\t\x20-\xff]/.test(value)) {
      throw new TaskError('请求头格式错误');
    }
    sensitiveValues.add(value);
    // Host 由固定 URL 生成，禁止用户控制代理或请求分帧。
    if (/^(host|content-length|content-type|connection|transfer-encoding|accept-encoding|proxy-.*)$/i.test(key)) continue;
    headers[key.toLowerCase()] = value;
  }
  for (const value of url.searchParams.values()) if (value) sensitiveValues.add(value);
  headers['accept-encoding'] = 'identity';
  return { url, headers };
}

function requestSign(account) {
  if (dryRun) throw new TaskError('预演禁止网络请求');
  return new Promise((resolve, reject) => {
    let finished = false;
    let timer;
    const finish = (error, value) => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      error ? reject(error) : resolve(value);
    };
    const req = https.request(account.url, { method: 'GET', headers: account.headers }, res => {
      if (RESTRICTED_STATUS.has(res.statusCode)) {
        finish(new ServiceStop(`百果园要求验证或限制访问（HTTP ${res.statusCode}），请在官方小程序核对`));
        res.destroy();
        return;
      }
      if (res.statusCode < 200 || res.statusCode >= 300) {
        finish(new TaskError(`签到 HTTP 状态异常（${res.statusCode}），未跟随重定向`));
        res.destroy();
        return;
      }
      let size = 0;
      const chunks = [];
      res.on('data', chunk => {
        size += chunk.length;
        if (size > 1024 * 1024) {
          finish(new TaskError('签到响应超出大小限制'));
          res.destroy();
        } else chunks.push(chunk);
      });
      res.on('error', () => finish(new TaskError('签到响应读取失败')));
      res.on('aborted', () => finish(new TaskError('签到响应中断')));
      res.on('end', () => {
        if (finished) return;
        const text = Buffer.concat(chunks).toString('utf8');
        let value;
        try { value = JSON.parse(text); }
        catch {
          const error = RESTRICTED_NOTICE.test(text.slice(0, 4096))
            ? new ServiceStop('百果园要求验证或限制访问，请在官方小程序核对')
            : new TaskError('签到响应不是有效 JSON');
          finish(error);
          return;
        }
        if (!value || typeof value !== 'object' || Array.isArray(value)) {
          finish(new TaskError('签到响应结构不符合约定')); return;
        }
        if (RESTRICTED_STATUS.has(Number(value.errorCode)) ||
            [value.msg, value.message, value.errorMessage].some(item =>
              typeof item === 'string' && RESTRICTED_NOTICE.test(item.slice(0, 1024)))) {
          finish(new ServiceStop('百果园要求验证或限制访问，请在官方小程序核对'));
          return;
        }
        finish(null, value);
      });
    });
    timer = setTimeout(() => { finish(new TaskError('签到请求超时（15秒）')); req.destroy(); }, 15000);
    req.on('error', () => finish(new TaskError('签到网络或 TLS 请求失败')));
    req.end();
  });
}

function showIdentity(response) {
  const containers = [response, response.data, response.data?.customer, response.data?.user];
  for (const obj of containers) {
    if (!obj || typeof obj !== 'object') continue;
    for (const key of ['nickname', 'nickName', 'username', 'userName', 'displayName', 'publicUid']) {
      const value = obj[key];
      if (typeof value !== 'string' && typeof value !== 'number') continue;
      const identity = String(value);
      // 只展示明确的非凭据身份字段，不推测 token、手机号或设备 ID 为身份。
      if (!identity || /[\r\n\x00-\x1f\x7f]/.test(identity) || /(?:\+?86)?1[3-9]\d{9}/.test(identity) ||
          [...sensitiveValues].some(secret => secret && identity.includes(secret))) continue;
      log(`账号身份：${identity}`);
      return;
    }
  }
}

function notificationSelected() {
  const setting = (process.env.QINGLONG_NOTIFY || 'auto').toLowerCase();
  if (['0', 'false', 'no', 'off'].includes(setting)) return false;
  const selection = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (selection !== undefined) {
    const candidates = ['93a6cb1dedb6401b', 'pagoda.js', 'pagoda/pagoda.js', 'candidate.js', path.basename(__filename)];
    return selection.split(/[,;\s]+/).filter(Boolean).some(pattern => {
      const escaped = pattern.replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*');
      return candidates.some(name => new RegExp(`^${escaped}$`).test(name));
    });
  }
  return ['1', 'true', 'yes', 'on'].includes(setting);
}

async function notify(summary, _qlFooter = '') {
  if (dryRun) return '预演跳过，未调用通知模块';
  if (!notificationSelected()) return '未选中或已关闭';
  const files = [
    process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'),
    '/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js'
  ].filter(Boolean);
  const file = files.find(f => fs.existsSync(f));
  if (!file) return '通知模块不可用，保留业务退出码';
  const body = (`状态：${summary.status}\n账号总数：${summary.accounts}，成功：${summary.success}，失败：${summary.failed}\n已签到：${summary.alreadyComplete}，跳过：${summary.skipped}` + (_qlFooter ? '\n' + _qlFooter : ''));
  return new Promise(resolve => {
    let settled = false;
    let timer;
    const finish = message => { if (!settled) { settled = true; clearTimeout(timer); resolve(message); } };
    const code = 'Promise.resolve().then(()=>{const m=require(process.argv[1]);if(typeof m.sendNotify!=="function")throw Error();return m.sendNotify(process.argv[2],process.argv[3]);}).then(()=>process.exit(0),()=>process.exit(1));';
    const child = spawn(process.execPath, ['-e', code, file, TITLE, body], { stdio: 'ignore', shell: false });
    timer = setTimeout(() => { child.kill('SIGKILL'); finish('通知超时，保留业务退出码'); }, 15000);
    child.on('error', () => finish('通知启动失败，保留业务退出码'));
    child.on('close', code => finish(code === 0 ? '通知已发送' : '通知失败，保留业务退出码'));
  });
}

async function main() {
  const raw = process.env.PAGODA_ACCOUNTS !== undefined ? process.env.PAGODA_ACCOUNTS : (process.env.chavy_sign_pagoda || '');
  const lines = raw.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  const summary = { task: TITLE, mode: dryRun ? 'dry-run' : 'live', accounts: lines.length,
    success: 0, failed: 0, alreadyComplete: 0, skipped: 0, configurationErrors: 0, results: [] };
  let stopped = false;
  log(`========== ${TITLE} ==========`);
  log(`🕒 开始时间：${new Date(START).toISOString()}；模式：${dryRun ? '断网预演' : '正式签到'}；账号数：${lines.length}`);
  log('阶段 1 配置检查：每个非空行独立处理，不输出请求或凭据');
  if (!lines.length) {
    summary.configurationErrors++;
    log('❌ 配置错误：请设置 PAGODA_ACCOUNTS（兼容 chavy_sign_pagoda）');
  }
  for (let i = 0; i < lines.length; i++) {
    const start = Date.now();
    const result = { account: i + 1, total: 1, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };
    log(`账号 ${i + 1} / 阶段 1 参数校验开始`);
    let account;
    try {
      account = parseAccount(lines[i]);
      log(`账号 ${i + 1} / 阶段 1 ✅ 参数校验通过；耗时 ${duration(start)}`);
    } catch (e) {
      summary.configurationErrors++;
      result.failed++;
      log(`账号 ${i + 1} / 阶段 1 ❌ ${e instanceof TaskError ? e.message : '参数校验失败'}；耗时 ${duration(start)}`);
    }
    if (account) {
      const stageStart = Date.now();
      log(`账号 ${i + 1} / 阶段 2 小程序签到开始`);
      try {
        if (dryRun) {
          result.skipped++;
          log(`账号 ${i + 1} / 阶段 2 ⏭️ DRY_RUN_OK：配置有效，未发送签到请求；耗时 ${duration(stageStart)}`);
        } else if (stopped) {
          result.skipped++;
          log(`账号 ${i + 1} / 阶段 2 ⏭️ 同一服务已要求验证或限制访问，本账号未发送请求；耗时 ${duration(stageStart)}`);
        } else {
          const response = await requestSign(account);
          showIdentity(response);
          if (response.errorCode === 0) {
            result.success++;
            log(`账号 ${i + 1} / 阶段 2 ✅ 签到成功（errorCode=0）；耗时 ${duration(stageStart)}`);
          } else if (response.errorCode === 35702) {
            result.alreadyComplete++;
            log(`账号 ${i + 1} / 阶段 2 ☑️ 已签到（errorCode=35702）；耗时 ${duration(stageStart)}`);
          } else throw new TaskError('签到未通过业务成功检查，请更新会话或人工核对');
        }
      } catch (e) {
        if (e instanceof ServiceStop) stopped = true;
        result.failed++;
        log(`账号 ${i + 1} / 阶段 2 ❌ ${e instanceof TaskError ? e.message : '签到处理失败'}；耗时 ${duration(stageStart)}`);
      }
    }
    if (result.failed) summary.failed++;
    else if (result.skipped) summary.skipped++;
    else summary.success++;
    summary.alreadyComplete += result.alreadyComplete;
    result.durationMs = Date.now() - start;
    summary.results.push(result);
    log(`账号 ${i + 1} 统计：总任务 ${result.total}，成功 ${result.success}，已完成 ${result.alreadyComplete}，跳过 ${result.skipped}，失败 ${result.failed}；耗时 ${duration(start)}`);
  }
  const exitCode = summary.configurationErrors || summary.failed ? 1 : 0;
  const partialSuccess = summary.success || (dryRun && summary.skipped);
  summary.status = summary.configurationErrors ? 'configuration-error' : summary.failed ? (partialSuccess ? 'partial-failure' : 'failure') : dryRun ? 'dry-run' : 'success';
  summary.accountStatistics = {
    total: summary.accounts,
    success: summary.success - summary.alreadyComplete,
    alreadyComplete: summary.alreadyComplete,
    skipped: dryRun ? 0 : summary.skipped,
    dryRunPassed: dryRun ? summary.skipped : 0,
    failed: summary.failed,
  };
  summary.taskStatistics = summary.results.reduce((total, account) => {
    for (const key of Object.keys(total)) total[key] += account[key];
    return total;
  }, {total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0});
  process.exitCode = exitCode;
  const notifyStart = Date.now();
  log('阶段 3 脱敏总结通知开始');
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dryRun || stopped, timeoutMs: 3000});
  try { summary.notification = await notify(summary, _qlRunFooter); }
  catch { summary.notification = '通知失败，保留业务退出码'; }
  log(`阶段 3 ${summary.notification}；耗时 ${duration(notifyStart)}`);
  summary.durationMs = Date.now() - START;
  summary.finishedAt = new Date().toISOString();
  log('----------------------------------------');
  const accounts = summary.accountStatistics;
  const tasks = summary.taskStatistics;
  log(`账号统计：总数 ${accounts.total}，成功 ${accounts.success}，已签到 ${accounts.alreadyComplete}，失败 ${accounts.failed}，跳过 ${accounts.skipped}，预演通过 ${accounts.dryRunPassed}；配置错误 ${summary.configurationErrors}`);
  log(`子任务统计：总数 ${tasks.total}，成功 ${tasks.success}，已完成 ${tasks.alreadyComplete}，跳过 ${tasks.skipped}，失败 ${tasks.failed}`);
  log(`完成时间：${summary.finishedAt}；总耗时：${duration(START)}；最终状态：${summary.status}；退出码：${exitCode}`);
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify(summary)}`);
  qinglongReadableLog(_qlRunFooter);
}

main().catch(() => {
  process.exitCode = 1;
  // 正常业务和配置错误均在 main 中收敛；此处只处理意外运行时故障。
  log('❌ 运行时异常，未输出原始错误或凭据');
});
