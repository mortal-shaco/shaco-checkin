// name: 同程旅行签到
// cron: 5 12 * * *
/**
 * name: 同程旅行签到
 * cron: 5 12 * * *
 * SPDX-License-Identifier: GPL-3.0-only
 * 来源：chavyleung/scripts，tongcheng-trip/tongcheng-trip.js
 * 上游：https://github.com/chavyleung/scripts（保留原作者归属，按 GPL-3.0-only 分发）
 * 原计划：Surge / QuanX / Loon 均为 5 12 * * *。
 * 原获取方式：打开同程旅行 APP → 领福利，捕获
 * https://app.17u.cn/welfarecenter/index/signIndex 的请求头（含 phone、apptoken、device）。
 *
 * Node.js >= 18，无第三方业务依赖；无需代理脚本或 box.dat。
 * TONGCHENG_TRIP_ACCOUNTS：每个非空行是一个账号的完整请求头 JSON 对象。
 * 同一账号的 phone、apptoken、device 必须来自同一次登录；保留所需版本及 User-Agent 等头。
 * 兼容 tongcheng_trip_signheader（同样格式）；规范变量存在时优先，不拼接两个变量。
 * 不使用 &、@ 分隔账号，不输出凭据。抓包应仅在本人授权设备完成并安全保存。
 * TONGCHENG_TRIP_TASKS=1 才执行浏览任务 start → 等待 → finish → receive。
 * 默认关闭自动模拟浏览/领奖；签到仍默认执行。不涉及发帖、分享、消费或修改个人资料。
 * TONGCHENG_TRIP_DRY_RUN=1：离线模拟全流程，不请求业务、文案或通知网络。
 * QINGLONG_NOTIFY=auto：仅匹配 QINGLONG_NOTIFY_SCRIPTS 时通知；显式 1 强制启用，0 关闭。
 * 通知使用青龙 sendNotify.js；失败不影响业务退出码。离线模式仅显示通知预演。
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "同程旅行签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["TONGCHENG_TRIP_DRY_RUN"] || ''));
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
const { spawn } = require('node:child_process');
const TITLE = '同程旅行签到';
const CATALOG = '0a730847ceb97039';
const started = Date.now();
const dry = /^(1|true|yes|on)$/i.test(process.env.TONGCHENG_TRIP_DRY_RUN || '');
const tasksEnabled = /^(1|true|yes|on)$/i.test(process.env.TONGCHENG_TRIP_TASKS || '0');
const accounts = [];
let configError = false;
const timestamp = () => new Date().toLocaleTimeString('zh-CN', { hour12: false });
const log = text => qinglongReadableLog(`[${timestamp()}] ${text}`);
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
function failure(message) { return new Error(message); }
const safeErrors = new Set(['HTTP 状态异常', '请求超时', '网络请求失败', '响应过大', '响应不是有效 JSON', '业务码不是 2200', '响应字段缺失或类型异常', '签到状态未确认', '请求头格式无效', '缺少 phone、apptoken 或 device', '浏览时长无效或超过安全上限', '任务标识无效', '响应流异常']);
function explain(error) { return safeErrors.has(error.message) ? error.message : '步骤异常，已隐藏错误详情'; }
function parseHeaders(line) {
  let source;
  try { source = JSON.parse(line); } catch { throw failure('请求头格式无效'); }
  if (!source || typeof source !== 'object' || Array.isArray(source)) throw failure('请求头格式无效');
  const headers = Object.create(null);
  const blocked = new Set(['host', 'content-length', 'content-type', 'connection', 'transfer-encoding', 'accept-encoding', 'proxy-authorization', 'proxy-connection', 'upgrade', 'te', 'trailer', 'keep-alive']);
  for (const [key, value] of Object.entries(source)) {
    const k = key.toLowerCase();
    if (key.startsWith(':') || blocked.has(k)) continue;
    if (!/^[!#$%&'*+.^_`|~0-9a-z-]+$/.test(k) || typeof value !== 'string' || !value.trim() || /[\r\n\0]/.test(value)) throw failure('请求头格式无效');
    headers[k] = value;
  }
  if (!['phone', 'apptoken', 'device'].every(k => headers[k])) throw failure('缺少 phone、apptoken 或 device');
  return headers;
}
function requestApi(endpoint, body, headers) {
  if (dry) return Promise.reject(failure('离线模式禁止网络'));
  // 固定来源，禁止重定向、远程代码及接口地址覆盖，凭据只交给同程业务域名。
  return new Promise((resolve, reject) => {
    const payload = JSON.stringify(body);
    let settled = false;
    let timer;
    const done = (error, value) => {
      if (settled) return;
      settled = true; clearTimeout(timer);
      error ? reject(error) : resolve(value);
    };
    const req = https.request({ hostname: 'app.17u.cn', port: 443, path: '/welfarecenter' + endpoint, method: 'POST', headers: { ...headers, 'content-type': 'application/json', 'accept-encoding': 'identity', 'content-length': Buffer.byteLength(payload) } }, res => {
      if (res.statusCode !== 200) { done(failure('HTTP 状态异常')); res.destroy(); return; }
      let size = 0;
      const chunks = [];
      res.on('data', chunk => {
        size += chunk.length;
        if (size > 1048576) { done(failure('响应过大')); res.destroy(); req.destroy(); }
        else chunks.push(chunk);
      });
      res.on('error', () => done(failure('响应流异常')));
      res.on('aborted', () => done(failure('响应流异常')));
      res.on('end', () => {
        try { done(null, JSON.parse(Buffer.concat(chunks).toString('utf8'))); }
        catch { done(failure('响应不是有效 JSON')); }
      });
    });
    timer = setTimeout(() => { done(failure('请求超时')); req.destroy(); }, 15000);
    req.on('error', () => done(failure('网络请求失败')));
    req.end(payload);
  });
}
function business(response) {
  if (!response || response.code !== 2200) throw failure('业务码不是 2200');
  return response.data;
}
function snapshot(data) {
  if (!data || ![true, false, 0, 1].includes(data.todaySign)) throw failure('响应字段缺失或类型异常');
  return data;
}
function isSigned(data) { return data.todaySign === true || data.todaySign === 1; }
function number(value) { return typeof value === 'number' && Number.isFinite(value) && value >= 0; }
function identity(data, headers) {
  // 只显示官方明确命名的公开身份字段，绝不把 phone 或会话字段作为账号名称。
  for (const field of ['nickname', 'nickName', 'username', 'displayName', 'publicUid']) {
    const value = data[field];
    if (typeof value !== 'string' && typeof value !== 'number') continue;
    const text = String(value);
    if (!text || /[\r\n\x00-\x1f]/.test(text) || /(?:\+?86[- ]?)?1[3-9]\d{9}/.test(text)) continue;
    if (Object.entries(headers).some(([k, v]) => /phone|token|cookie|session|device|authorization/i.test(k) && (text.includes(v) || v.includes(text)))) continue;
    log(`官方账号身份（${field}）：${text}`);
    return;
  }
}
async function step(account, title, action) {
  const t = Date.now();
  const n = ++account.total;
  log(`账号 ${account.index} · 阶段 ${n}：${title}`);
  try {
    const result = await action();
    const status = result && result.stepStatus || 'success';
    account[status]++;
    log(`账号 ${account.index} · 阶段 ${n} ${status === 'skipped' ? '⏭️ 跳过' : status === 'alreadyComplete' ? '☑️ 已完成' : '✅ 成功'} · 耗时 ${Date.now() - t}ms`);
    return { ok: true, value: result };
  } catch (error) {
    account.failed++;
    log(`账号 ${account.index} · 阶段 ${n} ❌ ${explain(error)} · 耗时 ${Date.now() - t}ms`);
    return { ok: false };
  }
}
function dateInChina() {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date());
  const get = k => parts.find(p => p.type === k).value;
  return `${get('year')}-${get('month')}-${get('day')}`;
}
async function runAccount(line, index) {
  const a = { index, total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0, durationMs: 0 };
  accounts.push(a);
  const start = Date.now();
  let headers;
  const config = await step(a, '检查账号参数', async () => { headers = parseHeaders(line); });
  if (!config.ok) { configError = true; }
  else {
    let api;
    if (dry) {
      // 本地固定响应仅用于预演；不读取或伪称真实业务状态。
      let signed = false;
      api = async endpoint => {
        log(`离线预演：POST ${endpoint}（不发送请求）`);
        if (endpoint === '/index/signIndex') return { todaySign: signed, cycleSighNum: 1, mileageBalance: { mileage: 10, todayMileage: 1 } };
        if (endpoint === '/index/sign') { signed = true; return {}; }
        if (endpoint.startsWith('/task/taskList')) return [{ state: 1, browserTime: 1, taskCode: 'dry-run-task' }];
        if (endpoint === '/task/start') return 'dry-run-id';
        return {};
      };
    } else api = async (endpoint, body = {}) => business(await requestApi(endpoint, body, headers));
    const initial = await step(a, '查询签到状态与里程', async () => {
      const data = snapshot(await api('/index/signIndex'));
      identity(data, headers);
      log(`今日${isSigned(data) ? '已' : '未'}签到；当前里程：${number(data.mileageBalance?.mileage) ? data.mileageBalance.mileage : '未返回'}`);
      return data;
    });
    if (initial.ok) {
      await step(a, '每日签到', async () => {
        if (isSigned(initial.value)) return { stepStatus: 'alreadyComplete' };
        await api('/index/sign', { type: 1, day: dateInChina() });
        if (!isSigned(snapshot(await api('/index/signIndex')))) throw failure('签到状态未确认');
      });
      const list = await step(a, '获取浏览任务列表', async () => {
        const data = await api('/task/taskList?version=11.0.7');
        if (!Array.isArray(data)) throw failure('响应字段缺失或类型异常');
        log(`返回 ${data.length} 项任务（不输出原始标题或任务标识）`);
        return data;
      });
      if (list.ok) {
        if (!tasksEnabled) await step(a, '浏览与领奖：开关未开启', async () => ({ stepStatus: 'skipped' }));
        else {
          for (let i = 0; i < list.value.length; i++) {
            const task = list.value[i];
            await step(a, `浏览任务 ${i + 1} 与领奖`, async () => {
              if (!task || typeof task !== 'object') throw failure('响应字段缺失或类型异常');
              if (task.state !== 1 || task.browserTime === 0) return { stepStatus: 'skipped' };
              if (!Number.isInteger(task.browserTime) || task.browserTime < 1 || task.browserTime > 300) throw failure('浏览时长无效或超过安全上限');
              if (!['string', 'number'].includes(typeof task.taskCode) || !String(task.taskCode).trim()) throw failure('任务标识无效');
              const id = await api('/task/start', { taskCode: task.taskCode });
              if (!['string', 'number'].includes(typeof id) || !String(id).trim()) throw failure('任务标识无效');
              log(`浏览任务 ${i + 1}：启动业务码确认；等待 ${task.browserTime} 秒${dry ? '（预演跳过等待）' : ''}`);
              if (!dry) await wait(task.browserTime * 1000);
              for (let attempt = 0; attempt < 3; attempt++) {
                try { await api('/task/finish', { id }); break; }
                catch (error) {
                  if (attempt === 2) throw error;
                  log(`浏览任务 ${i + 1}：完成步骤未确认；准备第 ${attempt + 2} 次尝试`);
                  if (!dry) await wait(2000 * (attempt + 1));
                }
              }
              log(`浏览任务 ${i + 1}：完成业务码确认`);
              await api('/task/receive', { id });
              log(`浏览任务 ${i + 1}：领取奖励业务码确认`);
            });
          }
        }
      }
      await step(a, '复核签到与里程汇总', async () => {
        const data = snapshot(await api('/index/signIndex'));
        if (!isSigned(data)) throw failure('签到状态未确认');
        const balance = data.mileageBalance;
        if (!balance || !number(balance.mileage) || !number(balance.todayMileage) || !number(data.cycleSighNum)) throw failure('响应字段缺失或类型异常');
        log(`本月签到 ${data.cycleSighNum} 天；今日里程 ${balance.todayMileage}；当前里程 ${balance.mileage}`);
      });
    }
  }
  a.durationMs = Date.now() - start;
  a.status = a.failed ? 'failure' : dry ? 'dry-run' : 'success';
  log(`账号 ${index} 统计：总任务 ${a.total}，成功 ${a.success}，已完成 ${a.alreadyComplete}，跳过 ${a.skipped}，失败 ${a.failed}，耗时 ${a.durationMs}ms；状态 ${a.status}`);
}
function notificationSelected() {
  const mode = (process.env.QINGLONG_NOTIFY || 'auto').toLowerCase();
  if (/^(0|false|no|off)$/.test(mode)) return false;
  if (/^(1|true|yes|on)$/.test(mode)) return true;
  const selection = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (selection === undefined) return false; // 策略为 listed-only，本任务无预设入选名单。
  const scriptPath = __filename.replace(/\\/g, '/');
  const names = [CATALOG, scriptPath, path.basename(__filename), 'tongcheng-trip.js', 'checkin/tongcheng-trip.js', 'scripts/tongcheng-trip.js'];
  return selection.split(/[,;\s]+/).filter(Boolean).some(pattern => {
    const regex = new RegExp('^' + pattern.split('*').map(part => part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*') + '$');
    return names.some(name => regex.test(name) || scriptPath.endsWith('/' + pattern));
  });
}
async function notify(body) {
  if (!notificationSelected()) { log('通知：未入选或已关闭'); return 'disabled'; }
  if (dry) { log('通知：离线预演，摘要已生成，不调用通知网络'); return 'dry-run'; }
  const candidates = [process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'), '/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js'].filter(Boolean);
  const file = candidates.find(p => fs.existsSync(p));
  if (!file) { log('⚠️ 通知组件不可用，保留业务退出码'); return 'unavailable'; }
  // 子进程隔离通知模块的输出和异常；硬超时，不把账号凭据传给通知进程。
  return new Promise(resolve => {
    const env = { ...process.env };
    delete env.TONGCHENG_TRIP_ACCOUNTS; delete env.tongcheng_trip_signheader;
    const child = spawn(process.execPath, ['-e', `let s='';process.stdin.on('data',c=>s+=c);process.stdin.on('end',async()=>{try{const v=JSON.parse(s);const n=require(v.file);if(typeof n.sendNotify!=='function')throw Error();await n.sendNotify(v.title,v.body);process.exit(0)}catch{process.exit(1)}});`], { env, stdio: ['pipe', 'ignore', 'ignore'] });
    let settled = false;
    const done = state => { if (settled) return; settled = true; clearTimeout(timer); log(`通知：${state === 'sent' ? '已发送' : '发送失败，保留业务退出码'}`); resolve(state); };
    const timer = setTimeout(() => { child.kill('SIGKILL'); done('failed'); }, 20000);
    child.on('error', () => done('failed'));
    child.on('exit', code => done(code === 0 ? 'sent' : 'failed'));
    child.stdin.on('error', () => {});
    child.stdin.end(JSON.stringify({ file, title: TITLE, body }));
  });
}
async function main() {
  log(`========== ${TITLE} ==========`);
  log(`开始时间：${new Date(started).toISOString()}；模式：${dry ? '离线预演' : '正式执行'}；浏览任务：${tasksEnabled ? '开启' : '关闭'}`);
  const raw = process.env.TONGCHENG_TRIP_ACCOUNTS !== undefined ? process.env.TONGCHENG_TRIP_ACCOUNTS : process.env.tongcheng_trip_signheader || '';
  const lines = raw.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  log(`账号数：${lines.length}`);
  if (!lines.length) { configError = true; log('❌ 配置错误：请设置 TONGCHENG_TRIP_ACCOUNTS，每行一个请求头 JSON'); }
  for (let i = 0; i < lines.length; i++) await runAccount(lines[i], i + 1);
}
async function finish() {
  const failed = accounts.filter(a => a.failed).length;
  const success = accounts.length - failed;
  const exitCode = configError || failed ? 1 : 0;
  const status = configError ? 'configuration-error' : failed ? success ? 'partial-failure' : 'failure' : dry ? 'dry-run' : 'success';
  const steps = { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };
  for (const a of accounts) for (const k of Object.keys(steps)) steps[k] += a[k];
  const body = `状态：${status}；模式：${dry ? '离线预演（非真实业务成功）' : '正式执行'}；账号总数 ${accounts.length}，成功 ${success}，失败 ${failed}；子任务总数 ${steps.total}，成功 ${steps.success}，已完成 ${steps.alreadyComplete}，跳过 ${steps.skipped}，失败 ${steps.failed}`;
  log('----------------------------------------');
  log(body);
  let notification;
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dry, timeoutMs: 3000});
  try { notification = await notify((body + '\n' + _qlRunFooter)); } catch { notification = 'failed'; log('⚠️ 通知异常，保留业务退出码'); }
  const finishedAt = new Date().toISOString();
  log(`完成时间：${finishedAt}；总耗时 ${Date.now() - started}ms；通知 ${notification}；最终状态 ${status}`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify({ task: TITLE, mode: dry ? 'dry-run' : 'live', status, accountCount: accounts.length, success, failed, configError, steps, accounts, notification, startedAt: new Date(started).toISOString(), finishedAt, durationMs: Date.now() - started, exitCode }));
  process.exitCode = exitCode;
  qinglongReadableLog(_qlRunFooter);
}
main().catch(() => { configError = true; log('❌ 执行异常，详情已隐藏'); }).then(finish);
