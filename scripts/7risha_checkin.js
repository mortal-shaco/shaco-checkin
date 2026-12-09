// name: 七日杀中文网每日签到
// cron: * * * * *
// qinglong-notification-tasks: 每日签到
// 来源 Crack22/loon-plugins，loon-7risha/7risha_checkin.js、7risha_cookie.js
// 上游许可 MIT。保留原始署名，原始文件未附其他版权声明。
/*
MIT License
Copyright (c) Crack22
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:
The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.
THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
// RISHA_COOKIE 每个非空行填写一个完整 Cookie，兼容 risha_cookie。
// 浏览器登录 https://www.7risha.com 后打开 /sign，在开发者工具的网络面板
// 找到该站请求，复制请求头 Cookie（包含 wordpress_logged_in_ 登录字段）。
// RISHA_NAME 可填写本地账号备注，兼容 risha_name。按非空 Cookie 行的账号顺序填写，允许留空行。
// 默认每天本地时间 08:30 起一小时内执行，成功后当天不重复执行。
// RISHA_TIME_ENABLED=true，RISHA_TIME_MODE=fixed/random，搭配 RISHA_TIME=09:30
// 或 RISHA_TIME_RANGE=08:00-10:00。兼容同名小写 risha_time_* 变量。
// RISHA_MANUAL_RUN=true 忽略时间窗口和当日完成记录，仍由服务端判断已签到。
// RISHA_DRY_RUN=1 完全断网且不写状态，通知摘要仅本地展示。
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "七日杀中文网每日签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["RISHA_DRY_RUN"] || ''));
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
const { validateHeaderValue } = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { spawn } = require('node:child_process');
const TITLE = '七日杀中文网每日签到';
const TASK = '每日签到';
const SIGN_URL = 'https://www.7risha.com/wp-content/themes/LightSNS/module/action/sign.php';
const SIGN_BODY = 'sign=1';
const NOTIFY_STATES = new Set(['success', 'partial-failure', 'failure', 'configuration-error']);
const OUTCOME_LABEL = { success: '成功', already_complete: '已完成', skipped: '跳过', failed: '失败' };
const OUTCOME_ICON = { success: '✅', already_complete: '☑️', skipped: '⏭️', failed: '❌' };
class TaskError extends Error {}
const env = process.env;
const enabled = value => /^(1|true|yes|on)$/i.test(value || '');
const setting = (name, fallback = '') => env[name] ?? env[name.toLowerCase()] ?? fallback;
const dryRun = enabled(env.RISHA_DRY_RUN);
const start = Date.now();
const mode = dryRun ? 'dry-run' : 'live';
const timestamp = () => new Date().toLocaleTimeString('zh-CN', { hourCycle: 'h23' });
const log = message => qinglongReadableLog(`[${timestamp()}] ${message}`);
const elapsed = since => `${((Date.now() - since) / 1000).toFixed(2)}秒`;
function localDay() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
}
function parseTime(value) {
  const match = /^(\d{1,2}):(\d{1,2})$/.exec(value.trim());
  if (!match || +match[1] > 23 || +match[2] > 59) return null;
  return +match[1] * 60 + +match[2];
}
function targetMinute(day) {
  if (!enabled(setting('RISHA_TIME_ENABLED'))) return 510;
  const mode = setting('RISHA_TIME_MODE').trim();
  if (mode === 'fixed') return parseTime(setting('RISHA_TIME')) ?? 510;
  if (mode === 'random') {
    const range = setting('RISHA_TIME_RANGE').trim();
    const parts = range.split('-');
    if (parts.length === 2) {
      const first = parseTime(parts[0]);
      const last = parseTime(parts[1]);
      if (first !== null && last !== null && last > first) {
        // 当日稳定的伪随机时间，所有账号共用同一时间，重启不会重新选时。
        const hash = crypto.createHash('sha256').update(`${day}|${range}|7risha`).digest();
        return first + hash.readUInt32BE(0) % (last - first + 1);
      }
    }
  }
  log('时间配置无效，使用默认 08:30');
  return 510;
}
function signOptions(cookie) {
  try { validateHeaderValue('Cookie', cookie); }
  catch { throw new TaskError('Cookie 格式无效，请复制完整请求头字段值'); }
  if (/[\x00-\x1f\x7f]/.test(cookie) || !/(?:^|;\s*)wordpress_logged_in_[^=;\s]+=[^;\s]+/.test(cookie)) {
    throw new TaskError('Cookie 格式无效，缺少非空的 WordPress 登录字段');
  }
  return {
    method: 'POST',
    headers: {
      Cookie: cookie,
      'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
      Referer: 'https://www.7risha.com/sign',
      'X-Requested-With': 'XMLHttpRequest',
      'Content-Type': 'application/x-www-form-urlencoded',
      'Content-Length': Buffer.byteLength(SIGN_BODY)
    }
  };
}
function requestSign(options) {
  return new Promise((resolve, reject) => {
    const request = https.request(SIGN_URL, options, response => {
      let size = 0;
      const chunks = [];
      response.on('data', chunk => {
        size += chunk.length;
        if (size > 65536) {
          reject(new TaskError('响应超过大小限制'));
          request.destroy();
        } else {
          chunks.push(chunk);
        }
      });
      response.on('aborted', () => reject(new TaskError('响应传输失败')));
      response.on('error', () => reject(new TaskError('响应传输失败')));
      response.on('end', () => {
        if (response.statusCode !== 200) return reject(new TaskError('HTTP 状态异常，请检查登录态或稍后重试'));
        try { resolve(JSON.parse(Buffer.concat(chunks).toString('utf8'))); }
        catch { reject(new TaskError('响应格式异常，请检查登录态')); }
      });
    });
    const timer = setTimeout(() => {
      reject(new TaskError('签到请求超时，请稍后重试'));
      request.destroy();
    }, 15000);
    request.on('close', () => clearTimeout(timer));
    request.on('error', () => reject(new TaskError('网络请求失败，请稍后重试')));
    request.end(SIGN_BODY);
  });
}
function credentialValues(cookies) {
  const values = new Set();
  for (const cookie of cookies) {
    for (const field of cookie.split(';')) {
      const delimiter = field.indexOf('=');
      const value = field.slice(delimiter + 1).trim();
      if (!value) continue;
      values.add(value);
      let decoded = value;
      try { decoded = decodeURIComponent(value); } catch {}
      values.add(decoded);
      if (field.trimStart().startsWith('wordpress_logged_in_')) {
        const segments = decoded.split('|');
        // WordPress 的首段是用户名。其余字段可用于阻止日志泄露会话片段。
        const protectedParts = segments.length > 1 ? segments.slice(1) : decoded.split(/[&=@]/);
        for (const secret of protectedParts) {
          if (secret) values.add(secret);
        }
      }
    }
  }
  return [...values];
}
function safeIdentity(value, secrets) {
  if (typeof value !== 'string' && typeof value !== 'number') return '';
  const label = String(value);
  if (!label.trim() || label.length > 200 || /[\x00-\x1f\x7f-\x9f\u200e\u200f\u2028-\u202e\u2066-\u2069]|wordpress_logged_in_|\b(?:cookie|token|session|signature|device[_-]?id)\s*[:=]|[^\s@]+@[^\s@]+\.[^\s@]+/i.test(label)) return '';
  const compact = label.replace(/[\s().-]+/g, '');
  if (/(?:^|\D)(?:\+?86)?1[3-9]\d{9}(?!\d)|\+\d{8,15}(?!\d)/.test(compact)) return '';
  if (secrets.some(secret => label === secret || (secret.length >= 6 && label.includes(secret)))) return '';
  return label;
}
function identity(result, secrets) {
  for (const field of ['nickname', 'username', 'display_name', 'public_uid', 'uid']) {
    const label = safeIdentity(result[field] ?? result.data?.[field], secrets);
    if (label) return label;
  }
  return '';
}
function notificationSelected() {
  const setting = (env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase();
  if (/^(0|false|no|off)$/.test(setting)) return false;
  if (env.QINGLONG_NOTIFY_SCRIPTS === undefined) return enabled(setting);
  const names = ['33127dbe2f8bdda2', 'candidate.js', '7risha_checkin.js', 'checkin/7risha_checkin.js', 'scripts/7risha_checkin.js'];
  return env.QINGLONG_NOTIFY_SCRIPTS.split(/[,;\s]+/).filter(Boolean).some(selector => {
    const pattern = selector.split('*').map(part => part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*');
    return names.some(name => new RegExp(`^${pattern}$`).test(name));
  });
}
async function notify(status, body) {
  if (dryRun) return 'dry-run';
  if (!NOTIFY_STATES.has(status) || !notificationSelected()) return 'disabled';
  if (typeof QLAPI !== 'undefined' && typeof QLAPI?.systemNotify === 'function') {
    let timer;
    try {
      const timeout = new Promise((_, reject) => { timer = setTimeout(reject, 15000); });
      const result = await Promise.race([QLAPI.systemNotify(TITLE, body), timeout]);
      const code = result?.code;
      const rejected = result === false || result?.success === false || (typeof code === 'number' && code !== 0 && (code < 200 || code >= 300));
      return rejected ? 'failed' : 'sent';
    } catch {
      return 'failed';
    } finally {
      clearTimeout(timer);
    }
  }
  const directories = [env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  const modulePath = directories.map(dir => path.resolve(dir, 'sendNotify.js')).find(file => fs.existsSync(file));
  if (!modulePath) return 'unavailable';
  const notificationEnv = { ...env };
  for (const name of ['RISHA_COOKIE', 'risha_cookie', 'RISHA_NAME', 'risha_name']) delete notificationEnv[name];
  return new Promise(resolve => {
    // 通过参数传递摘要，不输出通知模块日志或异常，限制通知耗时。
    const child = spawn(process.execPath, [
      '-e', 'Promise.resolve().then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3])).then(value => { if (value === false) process.exitCode = 1; }).catch(() => process.exitCode = 1)',
      modulePath, TITLE, body
    ], { stdio: 'ignore', env: notificationEnv });
    const timer = setTimeout(() => child.kill('SIGKILL'), 15000);
    child.on('error', () => { clearTimeout(timer); resolve('failed'); });
    child.on('close', code => { clearTimeout(timer); resolve(code === 0 ? 'sent' : 'failed'); });
  });
}
function signResult(result) {
  if (!result || typeof result !== 'object' || Array.isArray(result)) throw new TaskError('签到响应无效');
  if (result.code === 8) throw new TaskError('需先在官网绑定手机号');
  if (result.code === 9) throw new TaskError('需先在官网绑定邮箱');
  if (result.code !== 1 && result.code !== 2) throw new TaskError('签到业务失败，请检查登录态并重新获取 Cookie');
  const count = result.sign_c;
  const days = typeof count === 'number' || (typeof count === 'string' && /^\d+$/.test(count.trim())) ? Number(count) : NaN;
  const total = Number.isSafeInteger(days) && days >= 0 ? `，累计签到 ${days} 天` : '';
  return result.code === 1
    ? { outcome: 'success', marker: 'SIGN_SUCCESS', detail: `签到成功${total}` }
    : { outcome: 'already_complete', marker: 'ALREADY_COMPLETE', detail: `今日已签到${total}` };
}
function saveState(state, key, day, stateFile, lockPath) {
  const temporary = path.join(lockPath, 'state.json');
  try {
    fs.writeFileSync(temporary, JSON.stringify({ ...state, [key]: day }), { flag: 'wx', mode: 0o600 });
    fs.renameSync(temporary, stateFile);
    state[key] = day;
    return true;
  } catch {
    return false;
  } finally {
    try { fs.unlinkSync(temporary); } catch {}
  }
}
async function main() {
  qinglongReadableLog(`========== ${TITLE} ==========`);
  log(`开始时间 ${new Date(start).toLocaleString('zh-CN')} | 模式 ${mode}`);
  const cookies = (env.RISHA_COOKIE?.trim() || env.risha_cookie || '').split(/\r?\n/).map(line => line.trim()).filter(Boolean);
  const aliases = setting('RISHA_NAME').split(/\r?\n/);
  const secrets = credentialValues(cookies);
  const results = [];
  log(`账号数量 ${cookies.length}`);
  let lockPath;
  let locked = false;
  let configurationError;
  const configurationStart = Date.now();
  log('阶段 1 参数与调度检查开始');
  try {
    if (!cookies.length) throw new TaskError('配置错误，请设置 RISHA_COOKIE，每个非空行一个账号');
    const stateFile = env.RISHA_STATE_FILE || path.join(__dirname, '.7risha-state.json');
    const state = Object.create(null);
    if (!dryRun) {
      lockPath = `${stateFile}.lock`;
      try { fs.mkdirSync(lockPath, { mode: 0o700 }); locked = true; }
      catch { throw new TaskError('无法获取状态锁，请检查并发任务或异常退出遗留锁'); }
      try {
        const stored = JSON.parse(fs.readFileSync(stateFile, 'utf8'));
        if (!stored || typeof stored !== 'object' || Array.isArray(stored)) throw new Error();
        Object.assign(state, stored);
      } catch (error) {
        if (error.code !== 'ENOENT') throw new TaskError('无法读取签到状态，请检查状态文件');
      }
    }
    const day = localDay();
    const target = targetMinute(day);
    const now = new Date();
    const minute = now.getHours() * 60 + now.getMinutes();
    const manual = enabled(setting('RISHA_MANUAL_RUN')) || enabled(env.manualRun);
    log(`调度目标 ${String(Math.floor(target / 60)).padStart(2, '0')}:${String(target % 60).padStart(2, '0')}，窗口60分钟，手动模式${manual ? '开启' : '关闭'}`);
    log(`阶段 1 参数与调度检查完成，耗时${elapsed(configurationStart)}`);
    const inWindow = minute >= target && minute < target + 60;
    const seenCookies = new Set();
    for (const [index, cookie] of cookies.entries()) {
      const accountStart = Date.now();
      const key = crypto.createHash('sha256').update(cookie).digest('hex');
      const account = `账号 ${index + 1}`;
      const alias = safeIdentity(aliases[index]?.trim(), secrets);
      const stage = `阶段 2.${index + 1} ${account} ${TASK}`;
      let result;
      log(`${stage}开始${alias ? `（备注 ${alias}）` : ''}`);
      try {
        const options = signOptions(cookie);
        const duplicate = seenCookies.has(cookie);
        seenCookies.add(cookie);
        if (duplicate) {
          result = { outcome: 'skipped', detail: '同一 Cookie 已列入本轮，跳过重复行' };
        } else if (dryRun) {
          result = { outcome: 'success', marker: 'DRY_RUN_OK', detail: '签到请求参数预检通过，未发起请求或读写状态' };
        } else if (!manual && (state[key] === day || !inWindow)) {
          result = { outcome: 'skipped', detail: state[key] === day ? '本地已记录今日完成' : '当前处于签到时间窗口外' };
        } else {
          log(`${account} 提交签到请求`);
          const response = await requestSign(options);
          if (response && typeof response === 'object') {
            const label = identity(response, secrets);
            if (label) log(`${account} 官方账号身份 ${label}`);
          }
          result = signResult(response);
          if (!saveState(state, key, day, stateFile, lockPath)) {
            result = { outcome: 'failed', detail: `${result.detail}，本地完成状态保存失败` };
          }
        }
      } catch (error) {
        result = { outcome: 'failed', detail: error instanceof TaskError ? error.message : '账号执行失败，请检查配置或稍后重试' };
      }
      results.push(result);
      const { outcome, marker, detail } = result;
      log(`${account} ${OUTCOME_ICON[outcome]} ${marker ? `${marker} ` : ''}${detail}`);
      const counts = Object.entries(OUTCOME_LABEL).map(([status, label]) => `${label}${Number(outcome === status)}`).join(' ');
      log(`${stage}结束 | 总任务1 ${counts} | 耗时 ${elapsed(accountStart)}`);
    }
  } catch (error) {
    configurationError = error instanceof TaskError ? error.message : '任务配置或本地状态异常';
    log(`❌ 阶段 1 参数与调度检查异常，耗时${elapsed(configurationStart)} | ${configurationError}`);
  } finally {
    if (locked) { try { fs.rmdirSync(lockPath); } catch { log('⚠️ 状态锁清理失败'); } }
  }
  return { accounts: cookies.length, results, configurationError };
}
async function finish(accounts, results, configurationError) {
  const daily = { success: 0, already_complete: 0, skipped: 0, failed: 0 };
  for (const result of results) daily[result.outcome]++;
  const stats = {
    accounts, success: daily.success + daily.already_complete, failed: daily.failed, skipped: daily.skipped,
    tasks: { total: results.length, success: daily.success, alreadyComplete: daily.already_complete, skipped: daily.skipped, failed: daily.failed },
    mode,
    task_details: { [TASK]: daily }
  };
  if (configurationError) stats.configurationError = true;
  const failed = daily.failed > 0 || Boolean(configurationError);
  stats.status = configurationError ? 'configuration-error' : failed ? (stats.success ? 'partial-failure' : 'failure') : dryRun ? 'dry-run' : stats.skipped === accounts ? 'skipped' : 'success';
  const unprocessed = accounts - results.length;
  const lines = [
    `账号总数${accounts}，成功${stats.success}，失败${stats.failed}，跳过${stats.skipped}${unprocessed ? `，未执行${unprocessed}` : ''}`,
    `子任务统计 ${TASK} 总数${results.length} 成功${daily.success} 已完成${daily.already_complete} 跳过${daily.skipped} 失败${daily.failed}`
  ];
  if (configurationError) lines.push(`配置失败：${configurationError}`);
  results.forEach(({ outcome, detail }, index) => lines.push(`账号 ${index + 1} ${OUTCOME_LABEL[outcome]}：${detail}`));
  process.exitCode = failed ? 1 : 0;
  const notificationStart = Date.now();
  log('阶段 3 汇总与通知开始');
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dryRun, timeoutMs: 3000});
  try { stats.notification = await notify(stats.status, (lines.join('\n') + '\n' + _qlRunFooter)); }
  catch { stats.notification = 'failed'; }
  if (stats.notification === 'failed') log('⚠️ 通知发送失败，保留业务退出码');
  if (stats.notification === 'unavailable') log('⚠️ 未发现青龙通知接口或模块，保留业务退出码');
  log(`阶段 3 汇总与通知完成，耗时${elapsed(notificationStart)}`);
  qinglongReadableLog('----------------------------------------');
  for (const line of lines) log(line);
  log(`完成时间 ${new Date().toLocaleString('zh-CN')} | 总耗时 ${elapsed(start)} | 通知 ${stats.notification} | 最终状态 ${stats.status}`);
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify(stats)}`);
  qinglongReadableLog(_qlRunFooter);
}
main().then(
  ({ accounts, results, configurationError }) => finish(accounts, results, configurationError),
  () => finish(0, [], '未预期的运行错误')
);
