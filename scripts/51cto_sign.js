// name: 51CTO博客每日签到
// cron: 17 2 * * *
/**
 * name: 51CTO博客每日签到
 * cron: 0 8 * * *
 * 51CTO博客每日签到脚本（青龙面板专用）
 * 纯HTTP请求实现，无需Puppeteer/Chromium
 * 来源：huwangkeji/51cto_sign_authed，51cto_sign.js
 * 许可证：GPL-3.0（依据来源许可证，保留上游署名）。
 * Node.js >= 18，仅使用标准库。上游未声明计划，此处建议每日北京时间08:00。
 * ICTO_BLOG_ACCOUNTS（必填）：每个非空行一个账号，推荐 用户名|密码。
 * 从 https://home.51cto.com/ 注册或已有账号取得登录用户名和密码。
 * 兼容每行 用户名@密码；只在第一个分隔符拆分，密码中的后续分隔符保留。
 * 重复用户名仅执行首次定义的账号，后续重复行在日志中标为跳过。
 * 邮箱用户名必须使用 |；不再用 & 或 @ 分隔账号。密码不去除首尾空格。
 * ICTO_BLOG_DRY_RUN=1：完全断网预演，不登录、不签到、不调用通知模块。
 * QINGLONG_NOTIFY 默认1，0/false/no/off关闭；QINGLONG_NOTIFY_DIR可指定通知模块目录。
 * 仅登录和签到，不发布文章、评论、分享，不持久化凭据；验证码登录不能绕过。
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "51CTO博客每日签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["ICTO_BLOG_DRY_RUN"] || ''));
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
const DRY = process.env.ICTO_BLOG_DRY_RUN === '1';
const LOGIN = 'https://home.51cto.com/index';
const PAGE = 'https://blog.51cto.com/user/sign';
const API = 'https://api-blog.51cto.com/sign/run';
const TITLE = '51CTO博客每日签到';
const STAGES = ['校验账号参数', '登录及会话同步', '获取签到凭据', '查询签到状态', '按需签到并复查'];
const started = Date.now();
const secrets = [];
const results = [];
const clock = () => new Date().toLocaleTimeString('zh-CN', {hour12:false});
function redact(value) {
  let text = String(value).replace(/[\r\n\u0000-\u001f\u007f]/g, ' ');
  for (const secret of [...secrets].sort((a,b)=>b.length-a.length)) {
    if (secret) text = text.split(secret).join('[已隐藏]');
  }
  return text.replace(/\b1[3-9]\d{9}\b/g, '[手机号已隐藏]');
}
function log(text) { qinglongReadableLog(`[${clock()}] ${redact(text)}`); }
class TaskError extends Error {}
function fail(message) { throw new TaskError(message); }
function parseAccount(line) {
  const delimiter = line.includes('|') ? '|' : '@';
  const at = line.indexOf(delimiter);
  if (at < 1 || !line.slice(at+1)) fail('账号格式错误：每行使用 用户名|密码');
  const username = line.slice(0, at).trim();
  const password = line.slice(at+1);
  if (!username || /[\r\n\u0000]/.test(password)) fail('账号格式错误');
  secrets.push(password);
  return {username, password};
}
// 按域、路径和安全属性保存会话，禁止向其他站点泄漏凭据。
class CookieJar {
  constructor() { this.items = new Map(); }
  add(headers, url) {
    const u = new URL(url);
    for (const header of headers || []) {
      const parts = header.split(';');
      const at = parts[0].indexOf('=');
      if (at < 1) continue;
      const name = parts[0].slice(0, at).trim(), value = parts[0].slice(at+1);
      const attrs = {};
      for (const p of parts.slice(1)) {
        const n = p.indexOf('=');
        attrs[(n<0?p:p.slice(0,n)).trim().toLowerCase()] = n<0?true:p.slice(n+1).trim();
      }
      const domain = String(attrs.domain || u.hostname).replace(/^\./,'').toLowerCase();
      if (!(u.hostname === domain || u.hostname.endsWith('.'+domain)) || !(domain === '51cto.com' || domain.endsWith('.51cto.com'))) continue;
      const cookiePath = typeof attrs.path === 'string' && attrs.path.startsWith('/') ? attrs.path : u.pathname.slice(0,u.pathname.lastIndexOf('/')+1) || '/';
      let expires = attrs.expires ? Date.parse(attrs.expires) : Infinity;
      if ('max-age' in attrs && /^-?\d+$/.test(attrs['max-age'])) expires = Date.now()+Number(attrs['max-age'])*1000;
      const key = `${domain}|${cookiePath}|${name}`;
      if (value === 'deleted' || expires <= Date.now()) this.items.delete(key);
      else {
        this.items.set(key, {name,value,domain,path:cookiePath,hostOnly:!attrs.domain,secure:!!attrs.secure,expires});
        secrets.push(value);
      }
    }
  }
  header(url) {
    const u = new URL(url);
    return [...this.items.values()].filter(c => c.expires > Date.now() &&
      (c.hostOnly ? c.domain === u.hostname : u.hostname === c.domain || u.hostname.endsWith('.'+c.domain)) &&
      (u.pathname === c.path || u.pathname.startsWith(c.path.endsWith('/')?c.path:c.path+'/')) &&
      (!c.secure || u.protocol === 'https:')).sort((a,b)=>b.path.length-a.path.length).map(c=>`${c.name}=${c.value}`).join('; ');
  }
}
async function request(url, jar, opts={}, redirects=0) {
  if (DRY) fail('断网预演禁止HTTP请求');
  const u = new URL(url);
  if (u.protocol !== 'https:' || !['home.51cto.com','blog.51cto.com','api-blog.51cto.com'].includes(u.hostname) || (u.port && u.port !== '443') || u.username || u.password) fail('拒绝非白名单请求');
  const response = await new Promise((resolve,reject)=> {
    const req = https.request(u, {method:opts.method || 'GET', headers:{
      'User-Agent':'Mozilla/5.0 Chrome/120.0.0.0 Safari/537.36',
      'Accept':'application/json, text/html;q=0.9, */*;q=0.8',
      'Accept-Encoding':'identity', 'Cookie':jar.header(u),
      'Referer':opts.referer || PAGE,
      ...(opts.body ? {'Content-Type':opts.type || 'application/json','Origin':'https://blog.51cto.com'} : {})
    }}, res=> {
      const chunks=[]; let size=0;
      res.on('data',chunk=> {size+=chunk.length; if(size>2097152) req.destroy(new Error('响应超过大小限制')); else chunks.push(chunk);});
      res.on('end',()=>resolve({status:res.statusCode, headers:res.headers,body:Buffer.concat(chunks).toString('utf8')}));
      res.on('error',()=>reject(new Error('响应接收失败')));
      res.on('aborted',()=>reject(new Error('响应中断')));
    });
    const timer=setTimeout(()=>req.destroy(new Error('请求超时')),15000);
    req.on('close',()=>clearTimeout(timer));
    req.on('error',()=>reject(new Error('网络请求失败或超时')));
    if(opts.body) req.write(opts.body);
    req.end();
  });
  jar.add(response.headers['set-cookie'],u);
  if(response.status>=300 && response.status<400) {
    if(!response.headers.location || redirects>=5) fail('重定向异常或次数超限');
    const next=new URL(response.headers.location,u);
    // 永不把登录表单重发给不同源。
    if(opts.body && next.origin !== u.origin && ![301,302,303].includes(response.status)) fail('拒绝跨源转发登录数据');
    const switchGet=response.status===303 || ([301,302].includes(response.status) && opts.method==='POST');
    return request(next,jar,switchGet?{referer:opts.referer}:opts,redirects+1);
  }
  if(response.status<200 || response.status>=300) fail(`HTTP请求失败（状态${response.status}）`);
  return response.body;
}
const md5 = x=>crypto.createHash('md5').update(String(x)).digest('hex');
function signed(token) {
  const timestamp=Math.floor(Date.now()/1000);
  const sign=md5(md5('sign/run')+md5('token,timestamp,sign'+md5(token)+md5(timestamp)));
  secrets.push(sign);
  return {token,timestamp,sign};
}
function decodeHTML(s) {
  return s.replace(/&quot;/g,'"').replace(/&#39;|&apos;/g,"'").replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&amp;/g,'&');
}
function csrfFrom(html) {
  const tags=html.match(/<input\b[^>]*>/gi)||[];
  for(const tag of tags) {
    const attrs={};
    for(const m of tag.matchAll(/([\w-]+)\s*=\s*(["'])(.*?)\2/g)) attrs[m[1].toLowerCase()]=decodeHTML(m[3]);
    if(attrs.name==='_csrf' && attrs.value) return attrs.value;
  }
  fail('登录页缺少CSRF；可能需要人工处理验证码或接口已变化');
}
async function api(jar,token,post=false) {
  const data=signed(token);
  const body=await request(post?API:API+'?'+new URLSearchParams(data),jar,post?{method:'POST',body:JSON.stringify(data)}:{});
  let json; try {json=JSON.parse(body);} catch {fail('签到接口不是有效JSON');}
  if(!json || json.code!==0 || !json.data || ![0,1].includes(json.data.alert)) fail('签到业务状态不明确或失败；请检查凭据及接口');
  // 只采用官方返回的身份字段，遮盖具体值。
  for(const key of ['nickname','username','displayName','uid']) {
    const value=json.data[key];
    if ((typeof value !== 'string' && typeof value !== 'number') || !String(value).trim()) continue;
    const chars = [...redact(String(value).trim())];
    const name = chars.length > 3 ? `${chars[0]}***${chars.at(-1)}` : '***';
    log(`👤 官方账号标识：${name}`);
    break;
  }
  return json.data.alert;
}
async function stage(record, number, fn) {
  const name = STAGES[number - 1];
  const label = `账号 ${record.account} · 阶段 ${number}/${STAGES.length} · ${name}`;
  const begin = Date.now();
  log(`▶️ ${label} 开始`);
  let result;
  try {
    const value=await fn();
    const state = value === 'already' ? 'alreadyComplete' : ['skipped', 'duplicate'].includes(value) ? 'skipped' : 'success';
    record[state]++;
    result = {
      already: '☑️ 已完成',
      skipped: '⏭️ 预演跳过网络',
      duplicate: '⏭️ 重复账号已处理',
    }[typeof value === 'string' ? value : ''] || '✅ 成功';
    return value;
  } catch (error) {
    record.failure++;
    const reason = error instanceof TaskError ? error.message : '阶段执行异常';
    result = `❌ ${reason}`;
    throw new TaskError(`${name}：${reason}`);
  } finally {
    log(`${result} · ${label} · 耗时 ${Date.now()-begin}ms · 进度 ${number}/${STAGES.length} (${Math.floor(number * 100 / STAGES.length)}%)`);
  }
}
async function accountTask(account, record, duplicate) {
  if (DRY || duplicate) {
    const outcome = duplicate ? 'duplicate' : 'skipped';
    for (let number = 2; number <= STAGES.length; number++) await stage(record, number, async () => outcome);
    if (!duplicate) log(`账号${record.account} DRY_RUN_OK 参数有效，未进行业务请求`);
    return;
  }
  const jar=new CookieJar();
  await stage(record,2,async()=> {
    const url=LOGIN+'?reback='+encodeURIComponent(PAGE);
    const csrf=csrfFrom(await request(url,jar)); secrets.push(csrf);
    const body=new URLSearchParams({'_csrf':csrf,'LoginForm[username]':account.username,'LoginForm[password]':account.password,agree:'1'}).toString();
    const html=await request(url,jar,{method:'POST',body,type:'application/x-www-form-urlencoded',referer:LOGIN});
    if(/id=["']errorMsg["'][^>]*>\s*[^<\s]/.test(html)) fail('登录失败；请检查密码或人工处理验证码');
    await request('https://blog.51cto.com/',jar);
  });
  let token;
  await stage(record,3,async()=> {
    const html=await request(PAGE,jar);
    const nuxt=html.match(/window\.__NUXT__\s*=\s*(.+?);?\s*<\/script>/s);
    const match=nuxt && nuxt[1].match(/token["']?\s*[:=]\s*["']([^"']+)/);
    if(!match) fail('未取得签到Token；登录未验证或页面接口已变化');
    token=match[1]; secrets.push(token);
  });
  let already=false;
  await stage(record,4,async()=> { already=(await api(jar,token))===1; return already?'already':undefined; });
  await stage(record,5,async()=> {
    if(already) {log('今日已签到，无需重复签到'); return 'already';}
    await api(jar,token,true);
    if(await api(jar,token)!==1) fail('签到后复查未确认完成，不标记业务成功');
    log('签到成功（已复查）');
  });
}
async function notify(body) {
  if(/^(0|false|no|off)$/i.test(process.env.QINGLONG_NOTIFY||'1')) {log('通知已关闭'); return 'disabled';}
  if(DRY) {log(`通知预演（未联网）：${body}`); return 'dry-run';}
  const paths=[process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR,'sendNotify.js'),'/ql/data/scripts/sendNotify.js','/ql/scripts/sendNotify.js',path.join(__dirname,'sendNotify.js')].filter(Boolean);
  const modulePath=paths.find(p=>fs.existsSync(p));
  if(!modulePath) {log('⚠️ 未找到青龙sendNotify.js，保留业务退出码'); return 'unavailable';}
  let timer;
  try {
    await Promise.race([Promise.resolve().then(()=> {
      const mod=require(modulePath);
      if(typeof mod.sendNotify!=='function') fail('通知模块契约错误');
      return mod.sendNotify(TITLE,body);
    }),new Promise((_,reject)=> {timer=setTimeout(()=>reject(new Error('通知超时')),15000);})]);
    log('通知发送成功'); return 'sent';
  } catch {log('⚠️ 通知失败，保留业务退出码'); return 'failed';}
  finally {clearTimeout(timer);}
}
async function main() {
  log(`🎯 ${TITLE}`);
  log(`开始时间：${new Date(started).toISOString()}；模式：${DRY?'断网预演':'真实签到'}`);
  const lines=(process.env.ICTO_BLOG_ACCOUNTS||'').split(/\r?\n/).filter(s=>s.trim());
  log(`账号数量：${lines.length}`);
  const configurationError = lines.length ? '' : '缺少必填 ICTO_BLOG_ACCOUNTS';
  if (configurationError) log(`❌ 配置错误：${configurationError}`);
  const accountDetails = [];
  const seen = new Set();
  for(const [index,line] of lines.entries()) {
    const begin=Date.now();
    const record={account:index+1,success:0,alreadyComplete:0,skipped:0,failure:0,status:'success'};
    results.push(record);
    log(`╭─ 👤 账号 ${record.account}/${lines.length} 开始`);
    let reason = '';
    let duplicate = false;
    try {
      const account=await stage(record,1,async()=>parseAccount(line));
      duplicate = seen.has(account.username);
      seen.add(account.username);
      await accountTask(account, record, duplicate);
    } catch (error) {
      record.status = 'failure';
      reason = error instanceof TaskError ? error.message : '账号执行异常';
    }
    record.durationMs=Date.now()-begin;
    const counted = record.success + record.alreadyComplete + record.skipped + record.failure;
    const label = reason ? `❌ ${reason}` : duplicate ? '⏭️ 重复账号' : DRY ? '⏭️ 断网预演通过' : '✅ 完成';
    const detail = `${label} · 账号 ${record.account} · 阶段 ${counted}/${STAGES.length} · 成功 ${record.success} · 已完成 ${record.alreadyComplete} · 跳过 ${record.skipped} · 失败 ${record.failure} · 耗时 ${record.durationMs}ms`;
    log(`╰─ ${detail}`);
    accountDetails.push(detail);
  }
  const failed=results.filter(r=>r.status==='failure').length;
  const succeeded=results.length-failed;
  const exitCode=!lines.length||failed?1:0;
  const status=!lines.length?'configuration-error':failed?(succeeded?'partial-failure':'failure'):DRY?'dry-run':'success';
  const body=`模式${DRY?'断网预演':'真实签到'}；账号总数${lines.length}，${DRY?'预演通过':'成功'}${succeeded}，失败${failed}；状态${status}`;
  const totals={success:0,alreadyComplete:0,skipped:0,failure:0};
  for(const r of results) for(const key of Object.keys(totals)) totals[key]+=r[key];
  const statistics = [
    `📋 最终统计：${body}`,
    `✅ 子任务${DRY?'预演校验':'成功'} ${totals.success}`,
    `☑️ 子任务已完成 ${totals.alreadyComplete}`,
    `⏭️ 子任务跳过 ${totals.skipped}`,
    `❌ 子任务失败 ${totals.failure}`,
    ...(configurationError ? [`❌ ${configurationError}`] : accountDetails),
  ];
  const {text} = await qinglongRandomText({dryRun: DRY, timeoutMs: 3000});
  const footer = redact(text);
  const notification = await notify([...statistics.map(redact), footer].join('\n'));
  log('----------------------------------------');
  for (const line of statistics) log(line);
  log(`完成时间：${new Date().toISOString()}；总耗时${Date.now()-started}ms；通知状态${notification}；最终状态${status}`);
  qinglongReadableLog('TASK_SUMMARY='+JSON.stringify({task:TITLE,mode:DRY?'dry-run':'live',status,accounts:lines.length,succeeded,failed,totals,results,
    accountStatistics:{total:lines.length,success:DRY?0:succeeded,dryRunPassed:DRY?succeeded:0,failed},
    taskStatistics:{total:totals.success+totals.alreadyComplete+totals.skipped+totals.failure,
      success:DRY?0:totals.success,dryRunChecks:DRY?totals.success:0,alreadyComplete:totals.alreadyComplete,
      skipped:totals.skipped,failed:totals.failure},notification,durationMs:Date.now()-started,exitCode}));
  await new Promise(resolve => process.stdout.write(footer + '\n', resolve));
  // 通知扩展可能保留连接：业务结束后按原脚本语义退出。
  process.exit(exitCode);
}
if(require.main===module) main().catch(()=> {log('❌ 运行器异常'); process.exit(1);});
module.exports={parseAccount,signed,CookieJar,csrfFrom};
