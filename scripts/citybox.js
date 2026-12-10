// name: 魔盒 CityBox 签到
// cron: 15 0 * * *
/*
 * name: 魔盒 CityBox 签到
 * cron: 10 0 * * *
 * SPDX-License-Identifier: GPL-3.0-only
 * 来源：chavyleung/scripts，citybox/citybox.js、citybox/citybox.cookie.js。
 * 保留上游作者归属，维护版本遵循 GPL-3.0-only。
 *
 * CITYBOX_ACCOUNTS：每个非空行一个 JSON 对象，格式 {"headers":{请求头字段:值}}。
 * 打开 CityBox 小程序签到页，使用自己授权的抓包工具取得
 * https://api.icitybox.cn/api/user/get_user_info 的请求头；保留认证和签名字段。
 * 可把旧 BoxJS 的 boxapp_citybox_har 值作为一行，或用同名环境变量兼容输入。
 * 不再读写 box.dat，不需要抓包脚本或其他仓库。不要公开请求头。
 * CITYBOX_DRAW=1 显式开启消耗活动机会的抽奖；只在原活动截止日 2026-09-20 前执行。
 * 不延长活动期限；未知剩余次数时不抽奖。每日签到默认执行。
 * CITYBOX_DRY_RUN=1 完全断网预演（含通知），不验证凭据或业务成功。
 * QINGLONG_NOTIFY=auto 默认仅通知 QINGLONG_NOTIFY_SCRIPTS 显式选中的脚本；
 * 设为 1 强制启用、0 关闭。选择器支持目录路径、文件名、catalogId 和文件名通配符。
 * QINGLONG_NOTIFY_DIR 可指定青龙 sendNotify.js 所在目录；失败不改变业务退出码。
 * 仅使用 Node.js 内置模块，建议 Node.js 18 或以上。
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "魔盒 CityBox 签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["CITYBOX_DRY_RUN"] || ''));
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

const https = require('node:https');
const { validateHeaderValue } = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const { execFile } = require('node:child_process');
const TITLE = '魔盒 CityBox 签到';
const ID = '08faf258eda0d905';
const START = Date.now();
const DRY = process.env.CITYBOX_DRY_RUN === '1';
const END = '2026-09-20';
const log = text => qinglongReadableLog(`[${new Date().toLocaleTimeString('zh-CN', {hour12:false})}] ${text}`);
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
const secrets = [];
function safe(value) {
  let text = String(value).replace(/[\r\n\x00-\x1f\x7f]/g, ' ');
  for (const secret of secrets) if (secret.length > 2) text = text.split(secret).join('[凭据已隐藏]');
  return text.replace(/\b1[3-9]\d{9}\b/g, '[手机号已隐藏]');
}
function parseAccount(line, valuesToRedact = secrets) {
  let data;
  try { data = JSON.parse(line); } catch { throw new Error('账号必须是单行 JSON 请求头对象'); }
  if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('账号结构错误');
  const raw = data.headers;
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) throw new Error('账号缺少 headers 对象');
  const headers = {};
  // 不转发传输层字段、代理头或抓包工具头，不改变其余认证/签名字段。
  const removed = /^(content-length|host|connection|transfer-encoding|accept-encoding|proxy-.*|:.*|x-surge-.*)$/i;
  for (const [key, value] of Object.entries(raw)) {
    if (typeof value !== 'string') throw new Error('请求头的值必须为字符串');
    if (value && valuesToRedact) valuesToRedact.push(value);
    if (removed.test(key)) continue;
    if (!/^[!#$%&'*+.^_`|~0-9A-Za-z-]+$/.test(key) || /[\r\n\x00]/.test(value)) throw new Error('请求头格式不合法');
    headers[key.toLowerCase()] = value;
  }
  if (!Object.values(headers).some(Boolean)) throw new Error('账号请求头不能为空');
  return headers;
}
function distinctAccountLines(lines) {
  const seen = new Set();
  return lines.filter(line => {
    let headers;
    try {
      headers = parseAccount(line, null);
      for (const [name, value] of Object.entries(headers)) {
        validateHeaderValue(name, value);
      }
    } catch {
      return true;
    }
    const key = JSON.stringify(Object.keys(headers).sort().map(name => [name, headers[name]]));
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}
function request(endpoint, method, headers) {
  if (DRY) throw new Error('预演禁止网络请求');
  return new Promise((resolve, reject) => {
    let done = false;
    const finish = (error, value) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      error ? reject(error) : resolve(value);
    };
    const req = https.request({hostname:'api.icitybox.cn', path:`/api${endpoint}`, method, headers}, res => {
      const chunks = []; let size = 0;
      res.on('data', chunk => {
        size += chunk.length;
        if (size > 262144) { finish(new Error('响应超过大小限制')); res.destroy(); req.destroy(); }
        else chunks.push(chunk);
      });
      res.on('error', () => finish(new Error('响应读取失败')));
      res.on('aborted', () => finish(new Error('响应中断')));
      res.on('end', () => {
        if (res.statusCode < 200 || res.statusCode >= 300) return finish(new Error(`HTTP 状态异常 ${res.statusCode}`));
        try {
          const data = JSON.parse(Buffer.concat(chunks).toString('utf8'));
          if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error();
          finish(null, data);
        } catch { finish(new Error('响应不是有效业务对象')); }
      });
    });
    const timer = setTimeout(() => { finish(new Error('请求超时')); req.destroy(); }, 15000);
    req.on('error', () => finish(new Error('网络请求失败')));
    // 不重定向、不自动重试状态改变请求，防止跨域泄露凭据和重复消耗。
    req.end();
  });
}
function identity(data) {
  for (const obj of [data, data.user, data.data, data.data?.user]) {
    if (!obj || typeof obj !== 'object') continue;
    for (const field of ['nickname','username','display_name','uid']) {
      if (typeof obj[field] === 'string' || typeof obj[field] === 'number') {
        log(`官方账号身份：${safe(obj[field])}`);
        return;
      }
    }
  }
}
function notifySelected() {
  const mode = (process.env.QINGLONG_NOTIFY || 'auto').toLowerCase();
  if (['0','false','no','off'].includes(mode)) return false;
  if (['1','true','yes','on'].includes(mode)) return true;
  const selectors = (process.env.QINGLONG_NOTIFY_SCRIPTS || '').split(/[,;\s]+/).filter(Boolean);
  const names = [ID, 'citybox.js', 'citybox/citybox.js', 'candidate.js', path.basename(__filename)];
  return selectors.some(pattern => {
    const regex = new RegExp('^' + pattern.split('*').map(s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*') + '$');
    return names.some(name => regex.test(name));
  });
}
async function notify(body) {
  if (!notifySelected()) return '未选中或已关闭';
  if (DRY) return '预演已模拟通知（未联网）';
  const locations = [process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'),
    '/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js'];
  const file = locations.find(p => p && fs.existsSync(p));
  if (!file) return '通知模块不可用，保留业务退出码';
  return new Promise(resolve => {
    execFile(process.execPath, ['-e',
      'Promise.resolve().then(()=>require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).then(()=>process.exit(0)).catch(()=>process.exit(1))',
      file, TITLE, body], {timeout:15000, maxBuffer:4096}, error => resolve(error ? '通知失败，保留业务退出码' : '通知已发送'));
  });
}
async function run() {
  log(`========== ${TITLE} ==========`);
  log(`开始时间：${new Date(START).toISOString()}；模式：${DRY ? '断网预演' : '正式执行'}`);
  const rawLines = (process.env.CITYBOX_ACCOUNTS ?? process.env.boxapp_citybox_har ?? '').split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  const drawOption = process.env.CITYBOX_DRAW || '0';
  const validDrawOption = ['0','1'].includes(drawOption);
  const lines = validDrawOption ? distinctAccountLines(rawLines) : rawLines;
  log(`账号总数：${lines.length}`);
  const accounts = []; let configError = false;
  if (!validDrawOption) { configError = true; log('❌ 配置错误：CITYBOX_DRAW 只能为 0 或 1'); }
  if (!lines.length) { configError = true; log('❌ 配置错误：请设置 CITYBOX_ACCOUNTS，每行一个账号 JSON'); }
  const globalConfigError = configError;
  for (let i = 0; i < lines.length; i++) {
    const started = Date.now();
    const stats = {account:i+1,total:0,success:0,alreadyComplete:0,skipped:0,failed:0,durationMs:0};
    accounts.push(stats);
    async function stage(number, name, action) {
      const at = Date.now(); stats.total++;
      log(`账号 ${i+1} [${number}] ${name} 开始`);
      try {
        const result = await action();
        stats[result || 'success']++;
        log(`账号 ${i+1} [${number}] ${name} ${result === 'skipped' ? '⏭️ 跳过' : result === 'alreadyComplete' ? '☑️ 已完成' : '✅ 成功'}；耗时 ${Date.now()-at}ms`);
        return true;
      } catch (error) {
        stats.failed++;
        log(`账号 ${i+1} [${number}] ${name} ❌ ${safe(error.message)}；耗时 ${Date.now()-at}ms`);
        return false;
      }
    }
    let headers;
    const valid = await stage(1, '参数检查', () => { headers = parseAccount(lines[i]); if (globalConfigError) throw new Error('全局配置错误'); });
    if (!valid) configError = true;
    if (valid) {
      const signed = await stage(2, '每日签到', async () => {
        if (DRY) { log('预演：将 GET /api/user/up_sign，不发送请求'); return 'skipped'; }
        const data = await request('/user/up_sign', 'GET', headers);
        identity(data);
        if (data.status !== false && Number.isInteger(Number(data.signnum)) && Number(data.signnum) > 0) {
          log(`签到成功，累计 ${Number(data.signnum)} 天`); return;
        }
        if (/^(今日已签到|今天已签到|您今天已签到|已经签到|已签到)[！!。.]?$/.test(data.message || '')) return 'alreadyComplete';
        throw new Error('签到未通过业务校验（未返回有效 signnum 或明确的已签到结果），请更新抓包凭据');
      });
      await stage(3, '活动查询及抽奖', async () => {
        const today = new Date().toLocaleDateString('sv-SE', {timeZone:'Asia/Shanghai'});
        if (drawOption !== '1' || today > END || !signed) {
          log(`活动跳过：${!signed ? '签到失败' : today > END ? '原活动已于 2026-09-20 结束' : '未显式开启 CITYBOX_DRAW'}`);
          return 'skipped';
        }
        if (DRY) { log('预演：将查询活动剩余次数并按限流退避抽奖，不发送请求'); return 'skipped'; }
        await wait(800);
        const active = await request('/active/trigger_active_list', 'GET', headers);
        identity(active);
        const total = typeof active.gift_num === 'number' ? active.gift_num :
          typeof active.gift_num === 'string' && /^\d+$/.test(active.gift_num) ? Number(active.gift_num) : NaN;
        if (active.status === false || !Number.isSafeInteger(total) || total < 0) throw new Error('活动剩余次数无法确认，已停止抽奖');
        if (!total) { log('活动剩余次数为 0'); return 'alreadyComplete'; }
        for (let drawn = 0; drawn < total; drawn++) {
          let success = false;
          for (let retry = 0; retry <= 4; retry++) {
            await wait(retry ? Math.min(800 * 2 ** (retry-1), 6400) : 800);
            const data = await request('/active/trigger_draw', 'POST', headers);
            identity(data);
            if (data.status === false) {
              if (/重复提交|频繁|稍后|请稍候|超时/.test(data.message || '') && retry < 4) { log(`抽奖限流，第 ${retry+1}/4 次退避`); continue; }
              throw new Error('抽奖被业务接口拒绝或限流重试耗尽');
            }
            // 上游把任何非 false 都当成功；这里必须有明确结果字段。
            if (data.status !== true || ![true,false,0,1].includes(data.is_win)) throw new Error('抽奖响应缺少明确成功状态或中奖结果，停止重试避免重复消耗');
            log(`抽奖 ${drawn+1}/${total}：${data.is_win ? '中奖' : '未中奖'}`);
            const detail = data.reward?.detail;
            const prize = detail?.open_door_remarks || detail?.card_name || data.reward?.name;
            if (typeof prize === 'string') log(`奖品：${safe(prize)}`);
            success = true; break;
          }
          if (!success) throw new Error('抽奖未确认完成');
        }
      });
    }
    stats.durationMs = Date.now()-started;
    log(`账号 ${i+1} 统计：总任务 ${stats.total}，成功 ${stats.success}，已完成 ${stats.alreadyComplete}，跳过 ${stats.skipped}，失败 ${stats.failed}；耗时 ${stats.durationMs}ms`);
  }
  const failed = accounts.filter(a => a.failed).length;
  const ok = accounts.length - failed;
  const exitCode = configError || failed ? 1 : 0;
  const status = configError ? 'configuration-error' : failed ? (ok ? 'partial-failure' : 'failure') : DRY ? 'dry-run' : 'success';
  const body = `状态：${status}；账号总数 ${lines.length}，${DRY ? '预演通过' : '成功'} ${ok}，失败 ${failed}。${DRY ? '断网预演，不代表真实业务成功。' : ''}`;
  let notification;
  const {text: _qlFooter} = await runSummaryFooter(DRY);
  try { notification = await notify((body + '\n' + _qlFooter)); } catch { notification = '通知失败，保留业务退出码'; }
  log('----------------------------------------');
  log(body);
  const totals = accounts.reduce((sum,a) => { for (const k of ['total','success','alreadyComplete','skipped','failed']) sum[k] += a[k]; return sum; }, {total:0,success:0,alreadyComplete:0,skipped:0,failed:0});
  log(`子任务统计：总数 ${totals.total}，${DRY ? '参数检查通过' : '成功'} ${totals.success}，已完成 ${totals.alreadyComplete}，跳过 ${totals.skipped}，失败 ${totals.failed}`);
  log(`通知状态：${notification}；总耗时 ${Date.now()-START}ms；完成时间：${new Date().toISOString()}；最终状态：${status}`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify({task:TITLE,mode:DRY?'dry-run':'live',status,accountCount:lines.length,success:ok,failed,accounts,totals,
    accountStatistics:{total:lines.length,success:DRY?0:ok,dryRunPassed:DRY?ok:0,failed},
    taskStatistics:{...totals,success:DRY?0:totals.success,dryRunChecks:DRY?totals.success:0},notification,durationMs:Date.now()-START,exitCode}));
  process.exitCode = exitCode;
  qinglongReadableLog(_qlFooter);
}
run().catch(async () => {
  log('❌ 任务内部异常（详情已隐藏）');
  const count = (process.env.CITYBOX_ACCOUNTS ?? process.env.boxapp_citybox_har ?? '').split(/\r?\n/).filter(s => s.trim()).length;
  let notification = '通知失败，保留业务退出码';
  const {text: _qlFooter} = await runSummaryFooter(true);
  try { notification = await notify((`状态：failure；账号总数 ${count}，成功 0，失败 ${count}；任务内部异常，未确认完成。` + '\n' + _qlFooter)); } catch {}
  log('----------------------------------------');
  log(`任务统计：账号总数 ${count}，成功 0，失败 ${count}；通知状态：${notification}`);
  log(`总耗时 ${Date.now()-START}ms；完成时间：${new Date().toISOString()}；最终状态：failure`);
  qinglongReadableLog('TASK_SUMMARY='+JSON.stringify({task:TITLE,status:'failure',accountCount:count,success:0,failed:count,
    accountStatistics:{total:count,success:0,dryRunPassed:0,failed:count},
    taskStatistics:{total:0,success:0,dryRunChecks:0,alreadyComplete:0,skipped:0,failed:0},notification,exitCode:1}));
  process.exitCode = 1;
  qinglongReadableLog(_qlFooter);
});
