// name: 威锋网签到
// cron: 16 10 * * *
// SPDX-License-Identifier: GPL-3.0-only
// 来源：chavyleung/scripts，feng/feng.js、feng/feng.cookie.js
// 上游版本：bfab3c906f3d5d126e9094f15730e025f7f32128。保留原作者署名及 GPL-3.0-only 许可。
/*
 * Node.js >= 18，无第三方业务依赖。定时表达式为每日 08:00（上游未提供）。
 * FENG_ACCOUNTS：每个非空行一个 JSON 对象：{"body":"原始登录请求体","headers":{"X-Running-Env":"原值"}}
 * 在本人威锋 App 登录时，通过本人授权的抓包工具获取
 * POST https://api.wfdata.club/v1/auth/signin 的原始请求体及 X-Running-Env。
 * body 必须原样保留为字符串，不拆分其中的 &、@ 或其他字符。
 * 不需要复制 Cookie、X-Request-Id、X-Access-Token；签名及临时令牌由脚本处理。
 * 兼容环境变量 chavy_login_feng 中原会话 JSON，不读取 box.dat 或私有文件。
 * FENG_DRY_RUN=1：只校验参数、生成本地签名，不调用业务接口。
 * 通知遵循 QINGLONG_NOTIFY / QINGLONG_NOTIFY_SCRIPTS；预演通知在禁止联网的子进程尝试。
 * 默认仅执行登录与签到，不发布内容、不修改其他资料、不缓存凭据。
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "威锋网签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["FENG_DRY_RUN"] || ''));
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
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const TITLE = '威锋网签到';
const CATALOG = 'a4a2af6a3c46bf58';
const dryRun = process.env.FENG_DRY_RUN === '1';
const started = Date.now();
const rows = (process.env.FENG_ACCOUNTS || process.env.chavy_login_feng || '').split(/\r?\n/).filter(s => s.trim());
const secrets = [];
const results = [];
const now = () => new Date().toTimeString().slice(0, 8);
const log = text => qinglongReadableLog(`[${now()}] ${text}`);
const elapsed = start => `${((Date.now() - start) / 1000).toFixed(2)}秒`;
function fail(message) { const e = new Error(message); e.safe = true; throw e; }
function parseAccount(line) {
  let data;
  try { data = JSON.parse(line); } catch { fail('账号行必须是完整 JSON 对象'); }
  if (!data || Array.isArray(data) || typeof data !== 'object') fail('账号行必须是 JSON 对象');
  if (typeof data.body !== 'string' || !data.body.trim()) fail('缺少原始登录请求体 body');
  const headers = data.headers;
  if (!headers || typeof headers !== 'object' || Array.isArray(headers)) fail('缺少请求头 headers');
  const entry = Object.entries(headers).find(([k]) => k.toLowerCase() === 'x-running-env');
  const env = entry && entry[1];
  if (typeof env !== 'string' || !env.trim() || /[\r\n\x00-\x1f\x7f]/.test(env) || env.length > 8192) fail('X-Running-Env 缺失或格式无效');
  // 不采用捕获的 URL、签名、Cookie 或其他任意请求头。
  secrets.push(data.body, env);
  try {
    for (const [key, value] of new URLSearchParams(data.body)) if (value && /password|passwd|token|session|cookie|secret|device|phone|mobile/i.test(key)) secrets.push(value);
    const body = JSON.parse(data.body);
    if (body && typeof body === 'object') for (const [key, value] of Object.entries(body)) if (typeof value === 'string' && /password|passwd|token|session|cookie|secret|device|phone|mobile/i.test(key)) secrets.push(value);
  } catch { /* 原始请求体无需是 JSON。 */ }
  return { body: data.body, env };
}
function signature(endpoint, time = Date.now()) {
  // 与上游 CryptoJS AES-CBC / PKCS7 的原始密钥模式一致，非口令派生模式。
  const key = Buffer.from('aaf82c19ea3b090b', 'utf8');
  const cipher = crypto.createCipheriv('aes-128-cbc', key, key);
  return Buffer.concat([cipher.update(`url=${endpoint}$time=${time}`, 'utf8'), cipher.final()]).toString('base64');
}
function request(endpoint, account, token) {
  if (dryRun) fail('预演模式禁止业务网络请求');
  const body = token ? '' : account.body;
  const headers = {
    'Content-Type': 'application/x-www-form-urlencoded',
    'X-Request-Id': signature(endpoint),
    'X-Running-Env': account.env,
    'Content-Length': Buffer.byteLength(body)
  };
  if (token) {
    headers['X-Access-Token'] = token;
    headers['User-Agent'] = 'fengapp/6.4 (com.feng.New.WPForumClient; build:21.03.14; iOS 14.4.1) Alamofire/4.9.1';
  }
  return new Promise((resolve, reject) => {
    let timer;
    const error = text => { const e = new Error(text); e.safe = true; return e; };
    const req = https.request({ hostname: 'api.wfdata.club', path: endpoint, method: 'POST', headers }, res => {
      const chunks = []; let size = 0;
      res.on('data', chunk => {
        size += chunk.length;
        if (size > 1024 * 1024) req.destroy(error('响应超过大小限制'));
        else chunks.push(chunk);
      });
      res.on('error', () => req.destroy(error('响应读取失败')));
      res.on('aborted', () => req.destroy(error('响应中断')));
      res.on('end', () => {
        clearTimeout(timer);
        if (res.statusCode < 200 || res.statusCode >= 300) return reject(error(`HTTP 状态异常（${res.statusCode}），未跟随重定向`));
        try { resolve(JSON.parse(Buffer.concat(chunks).toString('utf8'))); }
        catch { reject(error('响应不是有效 JSON')); }
      });
    });
    timer = setTimeout(() => req.destroy(error('请求超时（15秒）')), 15000);
    req.on('error', e => { clearTimeout(timer); reject(e.safe ? e : error('网络请求失败（详情已脱敏）')); });
    req.end(body);
  });
}
function businessCode(response) {
  const code = response && response.status && response.status.code;
  if (typeof code !== 'number' || !Number.isInteger(code)) fail('响应缺少明确的业务状态码');
  return code;
}
function identity(data) {
  for (const obj of [data, data && data.user, data && data.userInfo]) {
    if (!obj || typeof obj !== 'object') continue;
    for (const key of ['nickname', 'nickName', 'username', 'displayName', 'uid']) {
      const value = obj[key];
      if (typeof value !== 'string' && typeof value !== 'number') continue;
      const text = String(value);
      if (!text || /(?:\+?86[- ]?)?1[3-9]\d{9}/.test(text) || secrets.some(secret => secret && text.includes(secret))) continue;
      log(`官方账号身份 ${key}: ${JSON.stringify(value)}`);
    }
  }
}
async function runAccount(line, index) {
  const start = Date.now();
  const stats = { account: index, total: 3, success: 0, alreadyComplete: 0, skipped: 0, failed: 0, status: 'failure' };
  let completed = 0;
  async function stage(number, title, action) {
    const begin = Date.now(); log(`账号${index} 阶段${number}/3 ${title}：开始`);
    try {
      const result = await action(); completed++;
      const state = result && result.state || 'success';
      stats[state]++;
      log(`账号${index} 阶段${number}/3 ${title}：${state === 'skipped' ? '⏭️ 预演跳过网络操作' : state === 'alreadyComplete' ? '☑️ 已签到' : '✅ 成功'}，耗时${elapsed(begin)}`);
      return result;
    } catch (e) {
      stats.failed++; completed++;
      log(`账号${index} 阶段${number}/3 ${title}：❌ ${e.safe ? e.message : '执行异常（详情已脱敏）'}，耗时${elapsed(begin)}`);
      throw e;
    }
  }
  try {
    const account = await stage(1, '校验会话参数', () => parseAccount(line));
    let token;
    await stage(2, '登录', async () => {
      if (dryRun) { signature('/v1/auth/signin'); return { state: 'skipped' }; }
      const response = await request('/v1/auth/signin', account);
      const code = businessCode(response);
      if (code !== 0) fail(`登录业务失败（代码${code}）`);
      token = response.data && response.data.accessToken;
      if (typeof token !== 'string' || !token.trim() || /[\r\n\x00-\x1f\x7f]/.test(token)) fail('登录成功响应缺少有效 accessToken');
      secrets.push(token); identity(response.data);
    });
    await stage(3, '每日签到', async () => {
      if (dryRun) { signature('/v1/attendance/userSignIn'); return { state: 'skipped' }; }
      const response = await request('/v1/attendance/userSignIn', account, token);
      const code = businessCode(response);
      if (code === 1021) return { state: 'alreadyComplete' };
      if (code !== 0) fail(`签到业务失败（代码${code}）`);
    });
    stats.status = dryRun ? 'dry-run' : 'success';
  } catch { stats.skipped += stats.total - completed; }
  stats.durationMs = Date.now() - start;
  log(`账号${index}统计：总任务${stats.total}，成功${stats.success}，已完成${stats.alreadyComplete}，跳过${stats.skipped}，失败${stats.failed}，耗时${elapsed(start)}，状态${stats.status}`);
  return stats;
}
function globMatch(pattern, value) {
  const regex = pattern.split('*').map(s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*');
  return new RegExp(`^${regex}$`).test(value);
}
async function notify(summary, _qlFooter = '') {
  const mode = (process.env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase();
  if (['0', 'false', 'no', 'off'].includes(mode)) return '已关闭';
  const enabled = ['1', 'true', 'yes', 'on'].includes(mode);
  const selectors = process.env.QINGLONG_NOTIFY_SCRIPTS;
  const names = [CATALOG, 'feng/feng.js', 'feng.js', 'candidate.js', path.basename(__filename), __filename.replace(/\\/g, '/')];
  if (selectors !== undefined) {
    if (!selectors.split(/[,;\s]+/).filter(Boolean).some(s => names.some(n => globMatch(s, n)))) return '未选中';
  } else if (!enabled) return '未选中（默认仅通知清单内脚本）';
  const candidates = [process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'), '/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js'];
  const file = candidates.find(p => p && fs.existsSync(p));
  if (!file) return '不可用（未找到 sendNotify.js，业务退出码保持不变）';
  const body = (`模式：${dryRun ? '断网预演' : '正式'}；状态：${summary.status}；账号总数${summary.accounts}，成功${summary.succeeded}，失败${summary.failed}；子任务成功${summary.steps.success}，已完成${summary.steps.alreadyComplete}，跳过${summary.steps.skipped}，失败${summary.steps.failed}` + (_qlFooter ? '\n' + _qlFooter : ''));
  // 通知库在独立进程运行，禁止其输出泄露环境变量；超时或失败不覆盖业务状态。
  // 预演仍调用本地通知入口，但封锁网络和启动外部程序的能力。
  const code = `
    if (process.env.FENG_DRY_RUN === '1') {
      const deny = () => { throw new Error('预演禁止网络和外部程序'); };
      for (const mod of ['http','https']) for (const key of ['request','get']) require(mod)[key] = deny;
      const net = require('net'); net.Socket.prototype.connect = deny; net.connect = deny; net.createConnection = deny;
      require('tls').connect = deny; require('dgram').createSocket = deny; require('http2').connect = deny;
      for (const obj of [require('dns'), require('dns').promises])
        for (const key of Object.keys(obj)) if (/^(lookup|resolve|reverse)/.test(key)) obj[key] = deny;
      const cp = require('child_process');
      for (const key of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork']) cp[key] = deny;
      global.fetch = deny; global.WebSocket = deny;
    }
    Promise.resolve().then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3]))
      .then(() => process.exit(0), () => process.exit(1));
  `;
  return new Promise(resolve => {
    let done = false;
    const child = spawn(process.execPath, ['-e', code, file, TITLE, body], { stdio: 'ignore', env: process.env });
    const timer = setTimeout(() => { child.kill('SIGKILL'); finish('失败（通知超时，业务退出码保持不变）'); }, 10000);
    function finish(value) { if (!done) { done = true; clearTimeout(timer); resolve(value); } }
    child.on('error', () => finish('失败（通知不可用，业务退出码保持不变）'));
    child.on('close', code => finish(code === 0 ? (dryRun ? '已调用本地通知（网络已禁止）' : '已发送') : '失败（业务退出码保持不变）'));
  });
}
async function main() {
  log(`========== ${TITLE} ==========`);
  log(`开始时间：${new Date(started).toISOString()}；模式：${dryRun ? '断网预演' : '正式'}；账号数量：${rows.length}`);
  if (!rows.length) log('❌ 配置错误：请设置 FENG_ACCOUNTS（兼容 chavy_login_feng），每个非空行一个会话 JSON');
  for (let i = 0; i < rows.length; i++) results.push(await runAccount(rows[i], i + 1));
  const failed = results.filter(r => r.status === 'failure').length;
  const status = !rows.length ? 'configuration-error' : failed ? (failed === rows.length ? 'failure' : 'partial-failure') : dryRun ? 'dry-run' : 'success';
  const summary = {
    task: TITLE, mode: dryRun ? 'dry-run' : 'live', status, accounts: rows.length,
    succeeded: results.length - failed, failed,
    steps: results.reduce((a, r) => { for (const k of Object.keys(a)) a[k] += r[k]; return a; }, { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 }),
    results
  };
  const exitCode = !rows.length || failed ? 1 : 0;
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dryRun, timeoutMs: 3000});
  try { summary.notification = await notify(summary, _qlRunFooter); }
  catch { summary.notification = '失败（业务退出码保持不变）'; }
  summary.durationMs = Date.now() - started;
  summary.finishedAt = new Date().toISOString();
  log('----------------------------------------');
  log(`任务统计：账号总数${summary.accounts}，成功${summary.succeeded}，失败${failed}；子任务总数${summary.steps.total}，成功${summary.steps.success}，已完成${summary.steps.alreadyComplete}，跳过${summary.steps.skipped}，失败${summary.steps.failed}`);
  log(`通知状态：${summary.notification}；总耗时：${elapsed(started)}；完成时间：${summary.finishedAt}；最终状态：${status}`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify(summary));
  process.exitCode = exitCode;
  qinglongReadableLog(_qlRunFooter);
}
main();
