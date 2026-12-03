// name: 三国杀社区签到
// cron: 4 * * * *
/*
name: 三国杀社区签到
cron: 4 * * * *
SPDX-License-Identifier: GPL-3.0
来源：NaroisCool/naro-scripts，原文件：三国杀社区.js（三国社区签到）。
保留原项目 GPL-3.0 许可与来源署名；原文件无其他版权声明。

功能盘点：原脚本每小时第 9 分钟以 Cookie 调用社区签到接口并通知。
原脚本无环境参数说明，含固定 Cookie、固定请求体及远程声明下载；这些已移除。
无相关来源、无已维护功能覆盖，保留同一任务和时间安排。
SGS_COOKIE（必填）：浏览器登录 https://club.sanguosha.com 后，打开开发者工具
网络面板，刷新签到页，复制该站已登录请求的 Cookie 请求头完整值（不含 Cookie:）。
每个非空行一个账号，保留 Cookie 内分号及等号；不要使用 & 或 @ 分隔账号。
SGS_DRY_RUN=1：只验证配置和模拟阶段，不执行 HTTP 或通知模块。
QINGLONG_NOTIFY=auto|1|0；QINGLONG_NOTIFY_SCRIPTS 支持目录路径、文件名、
catalogId、通配符，逗号/分号/空白分隔；显式空值关闭全部。
QINGLONG_NOTIFY_DIR：可选，青龙 sendNotify.js 所在目录。
签到使用页面实际表单字段，禁用自由文本提交；不能确定表单时失败闭合。
无发帖、评论、分享、花费或资料修改功能。仅签到产生状态变化。
*/
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "三国杀社区签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["SGS_DRY_RUN"] || ''));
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
const { performance } = require('node:perf_hooks');
const TITLE = '三国杀社区签到';
const ID = '4c3629330ab7d6a1';
const ORIGIN = 'https://club.sanguosha.com';
const PAGE = '/plugin.php?id=dsu_paulsign:sign';
const ACTION = PAGE + '&operation=qiandao&infloat=1&inajax=1';
const dry = process.env.SGS_DRY_RUN === '1';
const start = new Date();
const started = performance.now();
const results = [];
const secrets = [];
const clock = () => new Date().toLocaleTimeString('zh-CN', { hour12: false });
const log = text => qinglongReadableLog(`[${clock()}] ${text}`);
const seconds = t => Number(((performance.now() - t) / 1000).toFixed(3));
function safeIdentity(value) {
  let s = String(value).replace(/[\r\n\x00-\x1f\x7f]/g, ' ');
  for (const secret of secrets) if (secret) s = s.split(secret).join('[凭据已隐藏]');
  return s.replace(/(?:\+?86[- ]?)?1[3-9]\d{9}/g, '[手机号已隐藏]');
}
function decode(text) {
  return text.replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, '$1')
    .replace(/&amp;/gi, '&').replace(/&quot;/gi, '"').replace(/&#39;|&apos;/gi, "'")
    .replace(/&lt;/gi, '<').replace(/&gt;/gi, '>').replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(Math.min(Number(n), 0x10ffff)));
}
function attrs(tag) {
  const a = {};
  const re = /([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))/g;
  let m;
  while ((m = re.exec(tag))) a[m[1].toLowerCase()] = decode(m[2] ?? m[3] ?? m[4]);
  return a;
}
function plain(html) {
  return decode(html).replace(/<script\b[\s\S]*?<\/script>/gi, '')
    .replace(/<style\b[\s\S]*?<\/style>/gi, '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
}
class ServiceStop extends Error {}
const restrictedStatus = new Set([401, 403, 407, 412, 418, 423, 429, 451]);
const restrictedPage = /cf-chl-|challenge-platform|访问过于频繁|操作过于频繁|请.{0,12}(?:输入验证码|完成验证|重新验证)|安全验证后|too many requests|verification required/i;
const restrictedField = /\b(?:name|id)\s*=\s*(?:["'](?:seccodeverify|secanswer|geetest_validate|captcha|verificationCode)["']|(?:seccodeverify|secanswer|captcha)(?=\s|>))/i;

function protectionError() {
  return new ServiceStop('社区要求验证、限制访问或会话失效，请在本人官方社区处理，已停止后续账号');
}

function request(urlPath, jar, body) {
  return new Promise((resolve, reject) => {
    let done = false;
    const finish = (error, value) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      if (error) reject(error); else resolve(value);
    };
    const headers = {
      Cookie: [...jar].map(([k, v]) => `${k}=${v}`).join('; '),
      'User-Agent': 'Mozilla/5.0 Qinglong-SGS/1.0',
      Accept: 'text/html,application/xml;q=0.9,*/*;q=0.8',
      Referer: ORIGIN + PAGE,
      'Accept-Encoding': 'identity'
    };
    if (body !== undefined) {
      headers['Content-Type'] = 'application/x-www-form-urlencoded';
      headers['Content-Length'] = Buffer.byteLength(body);
    }
    const req = https.request(ORIGIN + urlPath, { method: body === undefined ? 'GET' : 'POST', headers }, res => {
      if (restrictedStatus.has(res.statusCode)) {
        res.resume();
        finish(protectionError());
        return;
      }
      if (res.statusCode !== 200) {
        res.resume();
        finish(new Error(`HTTP 状态异常（${res.statusCode}），未跟随重定向`));
        return;
      }
      for (const item of res.headers['set-cookie'] || []) {
        const pair = item.split(';', 1)[0];
        const split = pair.indexOf('=');
        if (split > 0) {
          const value = pair.slice(split + 1);
          if (value) secrets.push(value);
          jar.set(pair.slice(0, split), value);
        }
      }
      const chunks = [];
      let size = 0;
      res.on('data', chunk => {
        size += chunk.length;
        if (size > 1024 * 1024) {
          finish(new Error('响应超过大小限制'));
          res.destroy();
        } else chunks.push(chunk);
      });
      res.on('error', () => finish(new Error('响应读取失败')));
      res.on('aborted', () => finish(new Error('响应中断')));
      res.on('end', () => {
        try {
          const buffer = Buffer.concat(chunks);
          const type = String(res.headers['content-type'] || '');
          const prefix = buffer.subarray(0, 2048).toString('ascii');
          const charset = /charset\s*=\s*["']?([\w-]+)/i.exec(type + ' ' + prefix)?.[1] || 'utf-8';
          const content = new TextDecoder(charset).decode(buffer);
          if (restrictedPage.test(content)) finish(protectionError());
          else finish(null, content);
        } catch { finish(new Error('无法解码社区响应')); }
      });
    });
    const timer = setTimeout(() => {
      finish(new Error('请求超时（15 秒）'));
      req.destroy();
    }, 15000);
    req.on('error', () => finish(new Error('网络请求失败')));
    req.end(body);
  });
}
const already = text => /(?:您|你)(?:今天|今日)已经签到|(?:今天|今日)(?:已|已经)签到|不能重复签到/.test(text);
function signForm(html) {
  const forms = html.match(/<form\b[^>]*>[\s\S]*?<\/form>/gi) || [];
  const form = forms.find(f => /(?:operation=qiandao|id=["']qiandao|id=["']signform)/i.test(decode(f)));
  if (!form) throw new Error('未找到可核验的签到表单，未提交');
  if ((form.match(/<input\b[^>]*>/gi) || []).some(tag => restrictedField.test(tag))) {
    throw protectionError();
  }
  const fields = new URLSearchParams();
  const inputs = (form.match(/<input\b[^>]*>/gi) || []).map(attrs);
  const hash = inputs.find(a => a.name === 'formhash')?.value;
  if (!hash || !/^[a-zA-Z0-9]+$/.test(hash)) throw new Error('页面缺少有效 formhash，未提交');
  secrets.push(hash);
  // 仅复制签到所需字段，绝不提交页面中未知的附加操作。
  fields.set('formhash', hash);
  const moods = inputs.filter(a => a.name === 'qdxq');
  const mood = moods.find(a => a.value === 'kx')?.value || moods.find(a => a.value)?.value
    || (moods.length && /\bid\s*=\s*["']kx["']/i.test(form) ? 'kx' : null);
  if (!mood) throw new Error('页面缺少可用签到心情字段，未提交');
  fields.set('qdxq', mood);
  // 按页面标签选择“不填写”模式，不能把快速选择文本误认为无文本模式。
  const options = [...form.matchAll(/<select\b([^>]*)>([\s\S]*?)<\/select>/gi)]
    .filter(m => attrs(m[1]).name === 'qdmode')
    .flatMap(m => [...m[2].matchAll(/<option\b([^>]*)>([\s\S]*?)(?:<\/option>|(?=<option)|$)/gi)]
      .map(o => ({ ...attrs(o[1]), label: plain(o[2]) })));
  const noText = options.find(a => a.value && /不想填写|不填写|不想说|无需填写/.test(a.label));
  if (!noText) throw new Error('页面未提供无自由文本签到模式，未提交');
  fields.set('qdmode', noText.value);
  fields.set('todaysay', '');
  return fields.toString();
}
async function stage(account, number, name, action) {
  const t = performance.now();
  log(`账号 ${account.index} · ${number}. ${name} 开始`);
  try {
    const value = await action();
    log(`账号 ${account.index} · ${number}. ${name} ✅（${seconds(t)} 秒）`);
    return value;
  } catch (e) {
    log(`账号 ${account.index} · ${number}. ${name} ❌ ${e.message}（${seconds(t)} 秒）`);
    throw e;
  }
}
async function runAccount(line, index) {
  const t = performance.now();
  const result = { index, total: 1, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };
  try {
    const jar = await stage(result, 1, '验证账号配置', async () => {
      if (/[\x00-\x1f\x7f]/.test(line) || /^Cookie\s*:/i.test(line)) throw new Error('Cookie 格式错误，请仅填写请求头的值');
      const pairs = line.split(';').map(s => s.trim()).filter(Boolean);
      const jar = new Map();
      for (const pair of pairs) {
        const split = pair.indexOf('=');
        if (split <= 0 || !/^[!#$%&'*+.^_`|~0-9A-Za-z-]+$/.test(pair.slice(0, split))) throw new Error('Cookie 字段格式错误');
        const value = pair.slice(split + 1);
        jar.set(pair.slice(0, split), value);
      }
      if (![...jar].some(([k, v]) => /_auth$/.test(k) && v && jar.get(k.slice(0, -5) + '_saltkey'))) throw new Error('Cookie 缺少同一前缀的 auth 或 saltkey');
      return jar;
    });
    if (dry) {
      await stage(result, 2, '预演读取签到页和身份核验', async () => {});
      await stage(result, 3, '预演动态表单签到及结果核验', async () => {});
      result.skipped = 1;
      result.status = 'dry-run';
      log(`账号 ${index} ⏭️ DRY_RUN_OK 配置有效，未执行网络与签到`);
    } else {
      const html = await stage(result, 2, '读取签到页和核验登录身份', async () => {
        const html = await request(PAGE, jar);
        const uid = /\bdiscuz_uid\s*=\s*["']?([1-9]\d*)/.exec(html)?.[1];
        if (!uid && !/member\.php\?[^"'<>]*action=logout/i.test(decode(html))) throw new Error('未核验到登录身份，请重新获取 Cookie');
        if (uid) log(`账号 ${index} · 官方公开 UID：${safeIdentity(uid)}`);
        const username = /<strong[^>]*>\s*<a\b[^>]*href=["'][^"']*(?:space-uid-|mod=space[^"']*uid=)[^"']*["'][^>]*>([\s\S]*?)<\/a>/i.exec(html)?.[1];
        if (username) log(`账号 ${index} · 官方昵称：${safeIdentity(plain(username))}`);
        return html;
      });
      if (already(plain(html))) {
        result.alreadyComplete = 1;
        log(`账号 ${index} ☑️ 今日已签到，未重复提交`);
      } else {
        await stage(result, 3, '提交签到并核验业务结果', async () => {
          const body = signForm(html);
          const response = plain(await request(ACTION, jar, body));
          if (already(response)) result.alreadyComplete = 1;
          else if (/签到成功|恭喜[\s\S]{0,80}签到/.test(response) && !/签到失败|签到未成功|签到不成功/.test(response)) result.success = 1;
          else throw new Error('接口未返回明确签到成功或今日已签到标志，请在社区核对；未自动重试');
        });
      }
      result.status = 'success';
      log(`账号 ${index} ✅ SIGN_IN_OK ${result.alreadyComplete ? '今日已签到' : '签到成功'}`);
    }
  } catch (e) {
    result.failed = 1;
    result.status = e instanceof ServiceStop ? 'service-stopped' : 'failure';
    log(`账号 ${index} ❌ ${e.message}`);
  }
  result.seconds = seconds(t);
  log(`账号 ${index} 统计：任务 ${result.total}，成功 ${result.success}，已完成 ${result.alreadyComplete}，跳过 ${result.skipped}，失败 ${result.failed}，耗时 ${result.seconds} 秒`);
  results.push(result);
  return result.status === 'service-stopped';
}
function notificationEnabled() {
  const mode = (process.env.QINGLONG_NOTIFY || 'auto').toLowerCase();
  if (['0', 'false', 'no', 'off'].includes(mode)) return false;
  if (['1', 'true', 'yes', 'on'].includes(mode)) return true;
  if (mode !== 'auto') return false;
  if (process.env.QINGLONG_NOTIFY_SCRIPTS === undefined) return true;
  const names = [ID, '三国杀社区.js', 'candidate.js', path.basename(__filename), 'checkin/三国杀社区.js'];
  return process.env.QINGLONG_NOTIFY_SCRIPTS.split(/[,;\s]+/).filter(Boolean).some(pattern => {
    const re = new RegExp('^' + pattern.split('*').map(p => p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*') + '$');
    return names.some(name => re.test(name));
  });
}
async function notify(summary, _qlFooter = '') {
  if (!notificationEnabled()) return '已关闭';
  if (dry) return '预演通知（断网模式未加载通知模块）';
  const files = [process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'), '/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js'].filter(Boolean);
  const file = files.find(f => fs.existsSync(f));
  if (!file) { log('⚠️ 未发现青龙 sendNotify.js，保留业务退出码'); return '不可用'; }
  // 隔离通知执行并限制时长，不让通知故障覆盖业务结果。
  const { spawn } = require('node:child_process');
  const body = (`状态：${summary.status}\n账号总数：${summary.accounts}，成功：${summary.succeeded}，失败：${summary.failed}\n子任务：成功 ${summary.tasks.success}，已完成 ${summary.tasks.alreadyComplete}，跳过 ${summary.tasks.skipped}，失败 ${summary.tasks.failed}` + (_qlFooter ? '\n' + _qlFooter : ''));
  return new Promise(resolve => {
    const child = spawn(process.execPath, ['-e', 'Promise.resolve().then(()=>require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>{process.exitCode=1})', file, TITLE, body], { stdio: 'ignore', env: { ...process.env, SGS_COOKIE: '' } });
    const timer = setTimeout(() => { child.kill('SIGKILL'); resolve('通知超时'); }, 20000);
    child.on('error', () => { clearTimeout(timer); resolve('通知失败'); });
    child.on('close', code => { clearTimeout(timer); resolve(code === 0 ? '已发送' : '通知失败'); });
  });
}
async function main() {
  const lines = (process.env.SGS_COOKIE || '').split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  for (const line of lines) {
    secrets.push(line);
    for (const pair of line.split(';')) {
      const split = pair.indexOf('=');
      if (split >= 0 && pair.slice(split + 1).trim()) secrets.push(pair.slice(split + 1).trim());
    }
  }
  log(`========== ${TITLE} ==========`);
  log(`开始时间：${start.toISOString()}；模式：${dry ? '断网预演' : '正式执行'}；账号数：${lines.length}`);
  if (!lines.length) log('❌ 配置错误：缺少 SGS_COOKIE，请每行填写一个已登录账号的完整 Cookie');
  let stopped = false;
  for (let i = 0; i < lines.length; i++) {
    stopped = await runAccount(lines[i], i + 1);
    if (stopped) break;
  }
  const blockedAccounts = lines.length - results.length;
  const failed = results.filter(r => r.failed).length;
  const succeeded = results.filter(r => r.status === 'success').length;
  const tasks = { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };
  for (const r of results) for (const k of Object.keys(tasks)) tasks[k] += r[k];
  const status = stopped ? 'service-stopped' : !lines.length ? 'configuration-error'
    : failed ? (failed < lines.length ? 'partial-failure' : 'failure') : dry ? 'dry-run' : 'success';
  const summary = { status, mode: dry ? 'dry-run' : 'live', accounts: lines.length, succeeded, failed, blockedAccounts, tasks, results };
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dry || stopped, timeoutMs: 3000});
  const notification = await notify(summary, _qlRunFooter);
  summary.notification = notification;
  summary.seconds = seconds(started);
  summary.finishedAt = new Date().toISOString();
  log('----------------------------------------');
  log(`最终状态：${status}；账号总数 ${lines.length}，成功 ${succeeded}，预演 ${results.filter(r => r.status === 'dry-run').length}，失败 ${failed}，未运行 ${blockedAccounts}`);
  log(`子任务统计：总数 ${tasks.total}，成功 ${tasks.success}，已完成 ${tasks.alreadyComplete}，跳过 ${tasks.skipped}，失败 ${tasks.failed}`);
  log(`完成时间：${summary.finishedAt}；总耗时 ${summary.seconds} 秒；通知：${notification}`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify(summary));
  process.exitCode = !lines.length || failed ? 1 : 0;
  qinglongReadableLog(_qlRunFooter);
}
main().catch(() => {
  // 不记录异常对象，以免第三方错误包含请求头或凭据。
  log('❌ 任务执行出现内部错误');
  process.exitCode = 1;
});
