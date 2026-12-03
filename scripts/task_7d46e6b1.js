// name: 云闪付签到
// cron: 59 15 8 * * *
/*
name: 云闪付签到
cron: 59 15 8 * * *
SPDX-License-Identifier: GPL-3.0
来源：NaroisCool/naro-scripts，云闪付签到.js
https://github.com/NaroisCool/naro-scripts
原始版本：c2ffa8af2089bd98e1ed623c7a25d49b60ca0fdd
原始说明：抓包域名https://youhui.95516.com/newsign/api/daily_sign_in
参数Authorization和Cookie分别对应变量名YSF_TOKEN和YSF_COOKIE

Node.js >= 18，无第三方业务依赖。
YSF_ACCOUNTS：每个非空行一个账号，Authorization|Cookie；只在第一个 | 分割。
优先使用 YSF_ACCOUNTS，兼容单账号 YSF_TOKEN + YSF_COOKIE（不可用换行拆分账号）。
在云闪付官方客户端进入签到页，使用本人授权的抓包工具获取上述 POST 请求头，
完整保留 Authorization（含可能的前缀）与 Cookie，不是登录密码，不分享抓包数据。
YSF_DRY_RUN=1：仅检查参数和请求结构，禁止业务及通知联网；输出本地通知预演。
YSF_CITY：可选 x-city 城市编码，默认保留上游 360900。
QINGLONG_NOTIFY=auto|1|0；auto 仅在 QINGLONG_NOTIFY_SCRIPTS 选中本任务时推送。
通知模块：QINGLONG_NOTIFY_DIR/sendNotify.js 或青龙标准 scripts/sendNotify.js。
*/
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "云闪付签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["YSF_DRY_RUN"] || ''));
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

const TITLE = '云闪付签到';
const CATALOG = '7d46e6b18960482b';
const URL = 'https://youhui.95516.com/newsign/api/daily_sign_in';
const started = Date.now();
const dry = /^(1|true|yes|on)$/i.test(process.env.YSF_DRY_RUN || '');
const stats = { accounts: 0, success: 0, failed: 0, tasks: 0, completed: 0, alreadyComplete: 0, skipped: 0, taskFailed: 0 };
const identities = [];
const dayResults = [];
const secrets = [];
let stage = 0;
const timestamp = () => new Date().toLocaleTimeString('zh-CN', { hour12: false });
const log = text => qinglongReadableLog(`[${timestamp()}] ${text}`);
function step(text) { log(`阶段 ${++stage}：${text}`); }

function accounts() {
  if (process.env.YSF_ACCOUNTS !== undefined) {
    return process.env.YSF_ACCOUNTS.split(/\r?\n/).map(x => x.trim()).filter(Boolean).map(line => {
      const at = line.indexOf('|');
      return at < 0 ? { invalid: true } : { token: line.slice(0, at).trim(), cookie: line.slice(at + 1).trim() };
    });
  }
  if (process.env.YSF_TOKEN || process.env.YSF_COOKIE) {
    return [{ token: (process.env.YSF_TOKEN || '').trim(), cookie: (process.env.YSF_COOKIE || '').trim() }];
  }
  return [];
}

function validate(account) {
  if (account.invalid || !account.token || !account.cookie) throw new Error('凭据不完整：需同一账号的 Authorization|Cookie');
  if (/[\r\n\x00-\x1f\x7f]/.test(account.token + account.cookie)) throw new Error('凭据含非法控制字符');
  secrets.push(account.token, account.cookie);
  // 同时保护 Cookie 内单个会话字段与 Authorization 的令牌部分。
  for (const field of account.cookie.split(';')) {
    const index = field.indexOf('=');
    if (index >= 0 && field.slice(index + 1).trim()) secrets.push(field.slice(index + 1).trim());
  }
  const token = account.token.split(/\s+/).pop();
  if (token) secrets.push(token);
}

function requestOptions(account, city) {
  return {
    method: 'POST',
    headers: {
      Host: 'youhui.95516.com', Accept: 'application/json, text/plain, /',
      Authorization: account.token, Cookie: account.cookie,
      'Sec-Fetch-Site': 'same-origin', 'Accept-Language': 'zh-CN,zh-Hans;q=0.9',
      'x-city': city, 'Sec-Fetch-Mode': 'cors', 'Accept-Encoding': 'identity',
      Origin: 'https://youhui.95516.com', 'Content-Length': '2',
      'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148/sa-sdk-ios (com.unionpay.chsp) (cordova 4.5.4) (updebug 0) (version 938) (UnionPay/1.0 CloudPay) (clientVersion 198) (language zh_CN) (upHtml) (walletMode 00)',
      Referer: 'https://youhui.95516.com/newsign/public/app/index.html',
      Connection: 'close', 'Content-Type': 'application/json', 'Sec-Fetch-Dest': 'empty'
    }
  };
}

function signIn(options) {
  if (dry) throw new Error('预演模式禁止网络请求');
  return new Promise((resolve, reject) => {
    let done = false;
    const finish = (error, data) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      error ? reject(error) : resolve(data);
    };
    const req = https.request(URL, options, res => {
      let size = 0;
      const chunks = [];
      res.on('data', chunk => {
        size += chunk.length;
        if (size > 262144) {
          finish(new Error('响应超出大小限制'));
          res.destroy(); req.destroy();
        } else chunks.push(chunk);
      });
      res.on('error', () => finish(new Error('响应读取失败')));
      res.on('aborted', () => finish(new Error('响应中断')));
      res.on('end', () => {
        if (done) return;
        if (res.statusCode < 200 || res.statusCode >= 300) return finish(new Error(`HTTP 状态 ${res.statusCode}，未验证成功`));
        if (res.headers['content-encoding'] && res.headers['content-encoding'] !== 'identity') return finish(new Error('服务返回不支持的压缩格式'));
        let data;
        try { data = JSON.parse(Buffer.concat(chunks).toString('utf8')); }
        catch { return finish(new Error('响应不是有效 JSON')); }
        if (!data || typeof data !== 'object' || Array.isArray(data)) return finish(new Error('响应结构无效'));
        finish(null, data);
      });
    });
    const timer = setTimeout(() => { finish(new Error('请求超过 15 秒')); req.destroy(); }, 15000);
    req.on('error', () => finish(new Error('网络或 TLS 请求失败')));
    req.end('{}');
  });
}

function identity(data) {
  // 只读取明确的公开身份字段，绝不输出任意响应对象或服务端错误消息。
  for (const object of [data, data.userInfo, data.user]) {
    if (!object || typeof object !== 'object') continue;
    for (const key of ['nickname', 'nickName', 'username', 'displayName', 'publicUid', 'uid']) {
      const value = object[key];
      if (typeof value !== 'string' && typeof value !== 'number') continue;
      const text = String(value);
      if (!text || text.length > 128 || /[\r\n\x00-\x1f\x7f]|1[3-9]\d{9}/.test(text)) continue;
      if (secrets.some(secret => secret && text.includes(secret))) continue;
      return text;
    }
  }
  return '';
}
function days(value) { return Number.isSafeInteger(value) && value >= 0 ? String(value) : '未返回有效天数'; }

function selected() {
  const setting = (process.env.QINGLONG_NOTIFY || 'auto').toLowerCase();
  if (['0', 'false', 'no', 'off'].includes(setting)) return false;
  const selection = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (selection === undefined) return ['1', 'true', 'yes', 'on'].includes(setting);
  const names = [CATALOG, '云闪付签到.js', 'candidate.js', path.basename(__filename), __filename.replace(/\\/g, '/')];
  const scriptsAt = __filename.replace(/\\/g, '/').lastIndexOf('/scripts/');
  if (scriptsAt >= 0) names.push(__filename.replace(/\\/g, '/').slice(scriptsAt + 9));
  return selection.split(/[,;\s]+/).filter(Boolean).some(pattern => {
    const regex = new RegExp('^' + pattern.split('*').map(part => part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*') + '$');
    return names.some(name => regex.test(name));
  });
}

async function notify(body) {
  if (!selected()) { log('⏭️ 通知未启用或未选中本任务'); return 'disabled'; }
  if (dry) { log(`通知预演（不联网）：${body.replace(/\n/g, '；')}`); return 'dry-run'; }
  const files = [
    process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'),
    path.join(__dirname, 'sendNotify.js'), '/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js'
  ].filter(Boolean);
  const file = files.find(p => { try { return fs.statSync(p).isFile(); } catch { return false; } });
  if (!file) { log('⚠️ 未找到青龙 sendNotify.js，保留业务退出码'); return 'unavailable'; }
  // 隔离模块的输出与凭据环境，防止通知器打印凭据；通知失败不影响业务结果。
  return new Promise(resolve => {
    const env = { ...process.env };
    for (const key of ['YSF_ACCOUNTS', 'YSF_TOKEN', 'YSF_COOKIE']) delete env[key];
    const worker = spawn(process.execPath, ['-e', `
      let input=''; process.stdin.on('data', c=>input+=c);
      process.stdin.on('end', async()=>{try {
        const p=JSON.parse(input); const n=require(p.file);
        if(typeof n.sendNotify !== 'function') process.exit(1);
        await n.sendNotify(p.title,p.body); process.exit(0);
      } catch {process.exit(1);}});
    `], { env, stdio: ['pipe', 'ignore', 'ignore'] });
    let settled = false;
    const finish = status => { if (!settled) { settled = true; clearTimeout(timer); log(status === 'sent' ? '✅ 汇总通知已发送' : '⚠️ 通知失败，保留业务退出码'); resolve(status); } };
    const timer = setTimeout(() => { worker.kill('SIGKILL'); finish('failed'); }, 15000);
    worker.on('error', () => finish('failed'));
    worker.on('close', code => finish(code === 0 ? 'sent' : 'failed'));
    worker.stdin.on('error', () => finish('failed'));
    worker.stdin.end(JSON.stringify({ file: path.resolve(file), title: TITLE, body }));
  });
}

async function main() {
  qinglongReadableLog(`========== ${TITLE} ==========`);
  log(`🚀 开始时间：${new Date(started).toISOString()}；模式：${dry ? '断网预演' : '正式签到'}`);
  step('读取账号与公共参数');
  const list = accounts();
  stats.accounts = list.length;
  log(`账号总数：${list.length}`);
  const city = process.env.YSF_CITY || '360900';
  let configurationError = false;
  log(`参数读取阶段耗时：${Date.now() - started}ms`);
  if (!list.length || !/^\d{6}$/.test(city)) {
    configurationError = true;
    log('❌ 配置错误：请填写 YSF_ACCOUNTS（或单账号 YSF_TOKEN 与 YSF_COOKIE），YSF_CITY 必须为六位城市编码');
  } else {
    // 先登记全部凭据，避免公开身份恰好包含其他账号凭据时泄漏。
    for (const account of list) { try { validate(account); } catch { /* 在对应账号阶段独立报告 */ } }
    for (let i = 0; i < list.length; i++) {
      const begin = Date.now();
      let ok = false;
      step(`账号 ${i + 1}：验证凭据并执行签到`);
      stats.tasks++;
      try {
        validate(list[i]);
        const options = requestOptions(list[i], city);
        if (dry) {
          log(`⏭️ 账号 ${i + 1}：DRY_RUN_OK，POST、请求头与空 JSON 请求体已构造；未发出请求`);
          stats.skipped++;
        } else {
          const data = await signIn(options);
          const name = identity(data);
          if (name) { log(`账号 ${i + 1} 身份：${name}`); identities.push(`账号 ${i + 1}：${name}`); }
          if (data.signedIn !== true) throw new Error('接口未返回 signedIn=true，签到未验证成功；请在官方客户端核对凭据或活动状态');
          stats.completed++;
          log(`✅ 账号 ${i + 1}：签到成功`);
          log(`目前连续签到天数为：${days(data.signInDays?.days)}`);
          log(`这个月连续签到天数：${days(data.signInDays?.current?.days)}`);
          dayResults.push(`账号 ${i + 1} 连续签到天数：${days(data.signInDays?.days)}；当月连续签到天数：${days(data.signInDays?.current?.days)}`);
        }
        stats.success++; ok = true;
      } catch (error) {
        stats.failed++; stats.taskFailed++;
        // 此处消息全部由本脚本生成，库异常统一处理，不打印请求配置或响应。
        const message = error instanceof Error && /^(凭据|响应|HTTP 状态|服务返回|请求超过|网络或 TLS|接口未返回)/.test(error.message) ? error.message : '执行失败，请检查参数格式';
        log(`❌ 账号 ${i + 1}：${message}`);
      }
      log(`账号 ${i + 1} 统计：总任务 1；成功 ${ok && !dry ? 1 : 0}；已完成 0；跳过 ${ok && dry ? 1 : 0}；失败 ${ok ? 0 : 1}；耗时 ${Date.now() - begin}ms`);
    }
  }
  const exitCode = configurationError || stats.failed ? 1 : 0;
  const status = configurationError ? 'configuration-error' : stats.failed ? (stats.success ? 'partial-failure' : 'failure') : dry ? 'dry-run' : 'success';
  const body = `状态：${status}\n账号总数：${stats.accounts}；成功：${stats.success}；失败：${stats.failed}\n子任务：${stats.tasks}；签到成功：${stats.completed}；跳过：${stats.skipped}；失败：${stats.taskFailed}${identities.length ? '\n' + identities.join('\n') : ''}${dayResults.length ? '\n' + dayResults.join('\n') : ''}`;
  step('汇总及通知');
  const notificationStarted = Date.now();
  let notification;
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dry, timeoutMs: 3000});
  try { notification = await notify((body + '\n' + _qlRunFooter)); } catch { notification = 'failed'; log('⚠️ 通知异常，保留业务退出码'); }
  log(`汇总及通知阶段耗时：${Date.now() - notificationStarted}ms`);
  qinglongReadableLog('----------------------------------------');
  log(body.replace(/\n/g, '；'));
  const finished = new Date().toISOString();
  log(`完成时间：${finished}；总耗时：${Date.now() - started}ms；通知：${notification}；最终状态：${status}`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify({ task: TITLE, mode: dry ? 'dry-run' : 'live', status, ...stats, notification, startedAt: new Date(started).toISOString(), finishedAt: finished, durationMs: Date.now() - started, exitCode }));
  process.exitCode = exitCode;
  qinglongReadableLog(_qlRunFooter);
}

main().catch(() => { log('❌ 未预期的执行器错误'); process.exitCode = 1; });
