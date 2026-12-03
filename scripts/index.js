// name: Pixiv 收藏图片下载
// cron: 48 1 * * *
/*
name: Pixiv 收藏图片下载
cron: 48 1 * * *
来源：cloudcranes/some_scripts / Download_pixiv/index.js
上游提交：f62b50fe0a961ea8a8707682723b080c0a5d1142；许可：MIT。
合并参考：qluser-alan/some_scripts / Download_pixiv/index.js
参考提交：f62b50fe0a961ea8a8707682723b080c0a5d1142；参考许可：MIT。
维护目标：b4b3175bb52c98a5，保留规范脚本身份、参数和保存路径。
原始源码未附版权声明；保留上游归属，按 MIT 许可维护。
MIT License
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
需要 Node.js >= 18；运行依赖 axios（公开 npm 包）。
PIXIV_ACCOUNTS：每行 用户公开UID|完整Cookie；UID留空时从收藏页面重定向获取。
Cookie 从本人登录 Pixiv 后浏览器开发者工具中 www.pixiv.net 请求的 Cookie 获取。
PIXIV_OUTPUT：明确指定图片保存目录；旧版当前目录 config.json 的 cookie/output/proxy 仍兼容。
PIXIV_DRY_RUN=1 完全断网且不写图片；QINGLONG_NOTIFY=0 关闭通知。
上游无定时声明；此 cron 为每天 03:00 的维护默认值，可在青龙调整。
*/
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "Pixiv 收藏图片下载";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["PIXIV_DRY_RUN"] || ''));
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

const fs = require('node:fs');
const path = require('node:path');
const { pipeline } = require('node:stream/promises');
const { Transform } = require('node:stream');
const { fork } = require('node:child_process');
const started = Date.now();
const dry = process.env.PIXIV_DRY_RUN === '1';
const stats = { accounts: 0, success: 0, failed: 0, tasks: 0, downloaded: 0, skipped: 0, taskFailed: 0 };
function log(message) { qinglongReadableLog(`[${new Date().toTimeString().slice(0, 8)}] ${message}`); }
function safeTitle(value) { return String(value || '未命名').replace(/[\x00-\x1f\x7f/\\?%*:|"<>]/g, '_').replace(/^\.+$/, '_').slice(0, 100).trim() || '未命名'; }
// 两个独立阶段各最多三个并发任务，不依赖 p-queue 的模块版本。
function concurrencyQueue(limit) {
  const pending = []; let active = 0;
  function pump() {
    while (active < limit && pending.length) {
      const { task, resolve, reject } = pending.shift(); active++;
      Promise.resolve().then(task).then(resolve, reject).finally(() => { active--; pump(); });
    }
  }
  return task => new Promise((resolve, reject) => { pending.push({ task, resolve, reject }); pump(); });
}
function imageHeader(buffer) {
  return (buffer[0] === 0xff && buffer[1] === 0xd8 && buffer[2] === 0xff) ||
    buffer.subarray(0, 8).equals(Buffer.from([137,80,78,71,13,10,26,10])) ||
    ['GIF87a', 'GIF89a'].includes(buffer.subarray(0, 6).toString()) ||
    (buffer.subarray(0, 4).toString() === 'RIFF' && buffer.subarray(8, 12).toString() === 'WEBP');
}
async function validFile(file) {
  let handle;
  try { handle = await fs.promises.open(file, 'r'); const info = await handle.stat(); const b = Buffer.alloc(12); await handle.read(b, 0, 12, 0); return info.isFile() && info.size >= 12 && imageHeader(b); }
  catch { return false; } finally { if (handle) await handle.close(); }
}
// 通知隔离到子进程，防止通知组件改变业务退出码或留下定时器。
// 预演仍调用青龙通知入口，但阻断子进程全部网络与派生进程。
function notificationWorker() {
  if (dry) {
    const deny = () => { throw new Error('断网预演禁止外部通信'); };
    for (const [moduleName, names] of [
      ['node:http', ['request', 'get']], ['node:https', ['request', 'get']],
      ['node:http2', ['connect']], ['node:net', ['connect', 'createConnection']],
      ['node:tls', ['connect']], ['node:dgram', ['createSocket']],
      ['node:dns', ['lookup', 'resolve', 'resolve4', 'resolve6']],
      ['node:child_process', ['spawn', 'fork', 'exec', 'execFile', 'spawnSync', 'execSync', 'execFileSync']]
    ]) {
      const module = require(moduleName); for (const name of names) module[name] = deny;
    }
    require('node:net').Socket.prototype.connect = deny;
    const dnsPromises = require('node:dns').promises;
    for (const name of Object.keys(dnsPromises)) if (typeof dnsPromises[name] === 'function') dnsPromises[name] = deny;
    globalThis.fetch = deny;
    if (globalThis.WebSocket) globalThis.WebSocket = deny;
    require('node:module').syncBuiltinESMExports();
  }
  process.once('message', async ({ file, body }) => {
    let result = '通知模块不可用';
    try {
      const module = require(file);
      if (typeof module.sendNotify === 'function') {
        await module.sendNotify('Pixiv 收藏图片下载', body);
        result = dry ? '预演通知入口已调用（网络已阻断）' : '已发送';
      }
    } catch { result = dry ? '预演通知入口已调用，外部投递被阻断或组件失败' : '投递失败'; }
    if (process.send) process.send(result, () => process.exit(0)); else process.exit(0);
  });
}
async function notify(body) {
  if (/^(0|false|no|off)$/i.test(process.env.QINGLONG_NOTIFY || '1')) return '已关闭';
  if (dry) log(`预演本地通知：${body}`);
  const locations = [process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'), '/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js'].filter(Boolean);
  for (const file of locations) {
    if (!fs.existsSync(file)) continue;
    const result = await new Promise(resolve => {
      let worker, timer, finished = false;
      const finish = value => { if (finished) return; finished = true; clearTimeout(timer); if (worker) worker.kill(); resolve(value); };
      try {
        // 账号凭据无须传入通知组件。
        const env = { ...process.env }; delete env.PIXIV_ACCOUNTS;
        delete env.NODE_OPTIONS;
        worker = fork(__filename, ['--notification-worker'], { env, stdio: ['ignore', 'ignore', 'ignore', 'ipc'], execArgv: [] });
        worker.on('message', finish);
        worker.on('error', () => finish('投递失败'));
        worker.on('exit', () => finish('投递失败'));
        timer = setTimeout(() => finish('通知超时'), 10000);
        worker.send({ file: path.resolve(file), body });
      } catch { finish('投递失败'); }
    });
    if (result === '通知模块不可用') continue;
    log(`通知状态：${result}`); return result;
  }
  log('⚠️ 未找到青龙 sendNotify.js；保留业务退出码'); return '通知模块不可用';
}
async function run() {
  log('========== Pixiv 收藏图片下载 ==========');
  log(`🚀 开始时间：${new Date(started).toISOString()}；模式：${dry ? '断网预演' : '正式下载'}`);
  let status = 'failure';
  try {
    log('阶段 1：参数检查');
    let config = {};
    if (fs.existsSync('config.json')) { try { config = JSON.parse(fs.readFileSync('config.json', 'utf8')); } catch { throw new Error('旧版 config.json 无法解析'); } }
    const raw = process.env.PIXIV_ACCOUNTS || (config.cookie ? `|${config.cookie}` : '');
    const accounts = raw.split(/\r?\n/).map(line => line.trim()).filter(Boolean).map(line => {
      const i = line.indexOf('|');
      if (i < 0) return { uid: '', cookie: '', invalid: true };
      const uid = line.slice(0, i).trim(); const cookie = line.slice(i + 1).trim();
      return { uid, cookie };
    });
    stats.accounts = accounts.length;
    log(`账号数量：${stats.accounts}；阶段 1 耗时：${Date.now() - started}ms`);
    if (!accounts.length) throw new Error('请配置 PIXIV_ACCOUNTS');
    const destination = process.env.PIXIV_OUTPUT || config.output;
    if (!destination && !dry) throw new Error('请明确配置 PIXIV_OUTPUT 或旧版 output');
    const root = path.resolve(destination || 'pixiv-dry-run');
    const proxy = config.proxy?.host ? config.proxy : false;
    let axios;
    if (!dry) { try { axios = require('axios'); } catch { throw new Error('缺少公开依赖 axios，请通过青龙依赖管理安装'); } }
    for (let index = 0; index < accounts.length; index++) {
      const accountStarted = Date.now(); const local = { tasks: 0, success: 0, skipped: 0, failed: 0 }; const account = accounts[index];
      log(`账号 ${index + 1} / 阶段 2：收藏读取`);
      try {
        if (account.invalid || (account.uid && !/^\d+$/.test(account.uid)) || !account.cookie || /[\r\n\x00]/.test(account.cookie)) throw new Error('账号 UID 或 Cookie 格式无效');
        if (dry) {
          log(`账号 ${index + 1}：参数有效；将分页读取公开收藏、以两个并发数为 3 的阶段获取全部图片页并校验下载；未发起网络请求或文件写入`);
          log(`账号 ${index + 1} / 阶段 3：下载流程预演通过；耗时 ${Date.now() - accountStarted}ms`);
        } else {
          const api = axios.create({ timeout: 20000, maxRedirects: 0, proxy, maxContentLength: 8 * 1024 * 1024, headers: { Cookie: account.cookie, Referer: 'https://www.pixiv.net/', 'User-Agent': 'Mozilla/5.0' }, validateStatus: () => true });
          async function request(url, extra = {}) { const r = await api.get(url, { ...extra, signal: AbortSignal.timeout(25000) }); return r; }
          let uid = account.uid;
          if (!uid) {
            const r = await request('https://www.pixiv.net/bookmark.php');
            if (![301, 302, 303, 307, 308].includes(r.status) || !r.headers.location) throw new Error('收藏身份重定向无效，请提供公开 UID');
            const target = new URL(r.headers.location, 'https://www.pixiv.net/');
            const match = target.pathname.match(/^\/users\/(\d+)(?:\/|$)/);
            if (target.origin !== 'https://www.pixiv.net' || !match) throw new Error('收藏身份无法核验，请提供公开 UID');
            uid = match[1]; log(`官方收藏重定向返回公开 UID：${uid}`);
          }
          const seen = new Set(); let offset = 0; let expectedTotal;
          const queuePages = concurrencyQueue(3); const queueDownloads = concurrencyQueue(3);
          const collectionStarted = Date.now();
          while (true) {
            const response = await request(`https://www.pixiv.net/ajax/user/${uid}/illusts/bookmarks`, { params: { tag: '', offset, limit: 100, rest: 'show', lang: 'zh' } });
            const data = response.data;
            if (response.status !== 200 || data?.error !== false || !Array.isArray(data.body?.works) || !Number.isSafeInteger(data.body.total) || data.body.total < 0) throw new Error('收藏接口未返回明确业务成功');
            const works = data.body.works;
            if (expectedTotal === undefined) expectedTotal = data.body.total;
            if (data.body.total !== expectedTotal || works.length > 100 || offset + works.length > expectedTotal) throw new Error('收藏分页总数变化或超出声明范围，请重试');
            log(`账号 ${index + 1} / 阶段 2：偏移 ${offset}，获取 ${works.length} 条；耗时 ${Date.now() - accountStarted}ms`);
            // 先验证整个分页，避免抛错后遗留仍在写入的队列任务。
            for (const work of works) {
              const id = String(work.id);
              if (!/^\d+$/.test(id) || seen.has(id)) throw new Error('收藏分页返回无效或重复作品');
              seen.add(id);
            }
            await Promise.all(works.map(work => queuePages(async () => {
              const id = String(work.id);
              const workStarted = Date.now();
              try {
                const pagesResponse = await request(`https://www.pixiv.net/ajax/illust/${id}/pages?lang=zh`);
                if (pagesResponse.status !== 200 || pagesResponse.data?.error !== false || !Array.isArray(pagesResponse.data.body) || !pagesResponse.data.body.length) throw new Error('图片页接口业务失败');
                const title = safeTitle(work.title); const folder = path.join(root, `${title}_${id}`);
                log(`账号 ${index + 1} / 阶段 3：作品 ${id}，${pagesResponse.data.body.length} 页`);
                await Promise.all(pagesResponse.data.body.map((page, pageIndex) => queueDownloads(async () => {
                  local.tasks++; stats.tasks++;
                  try {
                    const url = new URL(page.urls.original);
                    if (url.protocol !== 'https:' || !(url.hostname === 'pximg.net' || url.hostname.endsWith('.pximg.net')) || url.port || url.username || url.password) throw new Error('不允许的图片地址');
                    const extension = path.extname(url.pathname).toLowerCase();
                    if (!['.jpg', '.jpeg', '.png', '.gif', '.webp'].includes(extension)) throw new Error('不支持的图片类型');
                    const file = path.join(folder, `${title}_${pageIndex + 1}${extension}`);
                    const legacy = path.join(root, title, `${title}_${pageIndex + 1}${extension}`);
                    if (await validFile(file) || await validFile(legacy)) { local.skipped++; stats.skipped++; log(`账号 ${index + 1}：作品 ${id} 第 ${pageIndex + 1} 页已有有效图片，跳过；阶段 3 耗时 ${Date.now() - workStarted}ms`); return; }
                    await fs.promises.mkdir(folder, { recursive: true });
                    if ((await fs.promises.lstat(folder)).isSymbolicLink()) throw new Error('图片目录不能是符号链接');
                    const temp = `${file}.${process.pid}.part`;
                    try {
                      // 图片域不携带账户 Cookie，且禁止重定向。
                      const r = await axios.get(url.href, { responseType: 'stream', timeout: 20000, signal: AbortSignal.timeout(120000), maxRedirects: 0, proxy, headers: { Referer: 'https://www.pixiv.net/', 'User-Agent': 'Mozilla/5.0' }, validateStatus: () => true });
                      if (r.status !== 200 || !/^image\//i.test(r.headers['content-type'] || '')) { r.data.destroy(); throw new Error('图片 HTTP 状态或类型无效'); }
                      let size = 0;
                      const limiter = new Transform({ transform(chunk, encoding, callback) { size += chunk.length; callback(size > 100 * 1024 * 1024 ? new Error('图片超过大小限制') : null, chunk); } });
                      await pipeline(r.data, limiter, fs.createWriteStream(temp, { flags: 'wx' }));
                      const expected = r.headers['content-length'];
                      if ((expected !== undefined && Number(expected) !== size) || !await validFile(temp)) throw new Error('图片内容校验失败');
                      // 原子创建最终文件，避免与另一运行实例竞争时覆盖有效文件。
                      // 无效既有图片继续保持原来的修复能力；符号链接不能跟随写入。
                      try {
                        const existing = await fs.promises.lstat(file);
                        if (existing.isSymbolicLink() || !existing.isFile()) throw new Error('目标不是普通图片文件');
                        if (await validFile(file)) {
                          local.skipped++; stats.skipped++; log(`账号 ${index + 1}：作品 ${id} 第 ${pageIndex + 1} 页另一任务已完成，跳过`); return;
                        }
                        await fs.promises.unlink(file);
                      } catch (error) { if (error.code !== 'ENOENT') throw error; }
                      await fs.promises.link(temp, file);
                      local.success++; stats.downloaded++; log(`账号 ${index + 1}：作品 ${id} 第 ${pageIndex + 1} 页下载校验成功；阶段 3 耗时 ${Date.now() - workStarted}ms`);
                    } finally { await fs.promises.rm(temp, { force: true }); }
                  } catch { local.failed++; stats.taskFailed++; log(`❌ 账号 ${index + 1}：作品 ${id} 第 ${pageIndex + 1} 页下载失败（已脱敏）`); }
                })));
              } catch { local.tasks++; stats.tasks++; local.failed++; stats.taskFailed++; log(`❌ 账号 ${index + 1}：作品 ${id} 图片页读取失败（已脱敏）`); }
            })));
            offset += works.length;
            if (offset >= data.body.total) break;
            if (!works.length) throw new Error('收藏分页提前结束');
          }
          log(`账号 ${index + 1} / 阶段 2、3 完成；总耗时 ${Date.now() - collectionStarted}ms`);
          if (seen.size !== expectedTotal) throw new Error('收藏分页不完整');
          if (local.failed) throw new Error('存在失败子任务');
          log(`获取收藏成功，共 ${seen.size} 条；所有图片下载已完成或已存在有效文件`);
        }
        stats.success++;
      } catch { stats.failed++; log(`❌ 账号 ${index + 1} 失败：参数、依赖或业务检查未通过（详细响应不输出）`); }
      log(`账号 ${index + 1} 统计：总任务 ${local.tasks}，成功 ${local.success}，已完成 0，跳过 ${local.skipped}，失败 ${local.failed}；耗时 ${Date.now() - accountStarted}ms`);
    }
    status = stats.failed ? (stats.success ? 'partial-failure' : 'failure') : (dry ? 'dry-run' : 'success');
    process.exitCode = stats.failed ? 1 : 0;
  } catch (error) {
    status = 'configuration-error'; process.exitCode = 1;
    // 仅输出由本脚本构造的配置提示，不输出第三方异常。
    log(`❌ 配置检查失败：${error.message}`);
  }
  const body = `模式：${dry ? '断网预演' : '正式'}；状态：${status}；账号总数 ${stats.accounts}，成功 ${stats.success}，失败 ${stats.failed}；下载 ${stats.downloaded}，跳过 ${stats.skipped}，失败子任务 ${stats.taskFailed}`;
  const businessExitCode = process.exitCode || 0;
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dry, timeoutMs: 3000});
  const notification = await notify((body + '\n' + _qlRunFooter));
  log('----------------------------------------'); log(body);
  log(`完成时间：${new Date().toISOString()}；总耗时：${Date.now() - started}ms；通知：${notification}；最终状态：${status}`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify({ ...stats, mode: dry ? 'dry-run' : 'live', status, notification, durationMs: Date.now() - started }));
  await new Promise(resolve => process.stdout.write(_qlRunFooter + '\n', resolve));
  // 通知模块不得改变业务退出码；也避免其遗留定时器使任务挂起。
  process.exit(businessExitCode);
}
if (process.argv.includes('--notification-worker')) notificationWorker();
else run().catch(() => { log('❌ 未预期运行错误（已脱敏）'); process.exit(1); });
