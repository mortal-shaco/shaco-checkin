// name: 王者营地每日签到
// cron: 59 15 8 * * *
/*
name: 王者营地每日签到
cron: 59 15 8 * * *
SPDX-License-Identifier: GPL-3.0
原作者与来源：NaroisCool/naro-scripts，王者营地.js
来源版本：c2ffa8af2089bd98e1ed623c7a25d49b60ca0fdd
维护版本：独立 Node.js 实现，保留原签到接口、请求参数和定时。

参数获取：在本人已授权的设备上登录王者营地，抓取每日签到时发往
https://kohcamp.qq.com/operation/action/signin 的 POST 请求。
将请求头中的 appid/openid/msdkEncodeParam/sig/userId/source/encode/timestamp/
algorithm/version 等认证字段原样存入 headers，将完整请求体存入 body。
不要粘贴整段 HTTP 报文，不要共享凭据；签名或会话过期后重新抓取，本脚本不生成签名。
WZYD_ACCOUNTS：每个非空行一个 JSON 对象 {"headers":{...},"body":{...}}。
body 保留 cSystem、h5Get、roleId 及实际请求的其他字段；同一行两部分必须属于同一账号。
兼容 WZYD_TOKEN + WZYD_BODY（旧注释中的 WZYY_BODY 也接受）：两个变量的每行
分别为请求头 JSON 和请求体 JSON，按行一一对应；还接受原来的分号分隔格式。
新配置使用换行，禁止用 & 或 @ 分隔账号。WZYD_ACCOUNTS 设置后优先使用。
WZYD_DRY_RUN=1：仅离线校验配置、演示请求阶段与通知摘要，不签到、不发送网络通知。
QINGLONG_NOTIFY=auto|1|0；auto 仅在 QINGLONG_NOTIFY_SCRIPTS 选择本脚本时通知。
选择器支持目录路径、文件名及文件名通配符，逗号、分号或空白分隔，* 表示全部。
通知通过 QINGLONG_NOTIFY_DIR 或青龙标准路径的 sendNotify.js，失败不改变业务退出码。
签到只接受明确数值业务成功码；未识别响应失败退出，不将 HTTP 200 当作签到成功。
*/
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "王者营地每日签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["WZYD_DRY_RUN"] || ''));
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
const TITLE = '王者营地每日签到';
const CATALOG = 'e7937ed1d56e881d';
const START = Date.now();
const DRY = /^(1|true|yes|on)$/i.test(process.env.WZYD_DRY_RUN || '');
const ENDPOINT = 'https://kohcamp.qq.com/operation/action/signin';
const secrets = new Set();
function hide(value) {
  let text = String(value);
  for (const secret of [...secrets].sort((a, b) => b.length - a.length)) {
    if (secret) text = text.split(secret).join('[已隐藏]');
  }
  return text.replace(/[\r\n\x00-\x1f\x7f]/g, ' ').replace(/1[3-9]\d{9}/g, '[手机号已隐藏]');
}
function log(text) { qinglongReadableLog(`[${new Date().toLocaleTimeString('zh-CN', { hour12: false })}] ${hide(text)}`); }
function object(value) { return value && typeof value === 'object' && !Array.isArray(value); }
function remember(value, key = '') {
  if (object(value)) for (const [k, v] of Object.entries(value)) remember(v, k);
  else if (/token|cookie|sig|openid|msdk|userId|roleId|timestamp|device|session|phone/i.test(key)) {
    if (value != null) secrets.add(String(value));
  }
}
function rows(raw) {
  // 原变量的历史分号格式仅作兼容；规范变量始终按行解析。
  return String(raw || '').split(/[\r\n;]+/).map(s => s.trim()).filter(Boolean);
}
function accounts() {
  if (process.env.WZYD_ACCOUNTS !== undefined) {
    const lines = process.env.WZYD_ACCOUNTS.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
    if (!lines.length) throw Error('WZYD_ACCOUNTS 为空，请配置账号');
    return lines.map(line => () => JSON.parse(line));
  }
  const headers = rows(process.env.WZYD_TOKEN);
  const bodies = rows(process.env.WZYD_BODY ?? process.env.WZYY_BODY);
  if (!headers.length && !bodies.length) throw Error('缺少 WZYD_ACCOUNTS 或旧版配套凭据变量');
  return Array.from({ length: Math.max(headers.length, bodies.length) }, (_, i) => () => {
    if (!headers[i] || !bodies[i]) throw Error('旧版请求头和请求体账号数量不匹配');
    return { headers: JSON.parse(headers[i]), body: JSON.parse(bodies[i]) };
  });
}
function validate(account) {
  if (!object(account) || !object(account.headers) || !object(account.body)) throw Error('账号必须包含 headers 和 body 两个 JSON 对象');
  remember(account);
  const headers = {};
  for (const [key, value] of Object.entries(account.headers)) {
    if (!/^[!#$%&'*+.^_`|~0-9a-z-]+$/i.test(key) || !['string', 'number'].includes(typeof value) || /[\r\n]/.test(String(value))) throw Error('请求头格式无效');
    const lower = key.toLowerCase();
    if (Object.hasOwn(headers, lower)) throw Error('请求头存在重复字段');
    // 传输层字段由 HTTP 客户端生成，避免错误主机、长度和压缩设置。
    if (!['host', 'content-length', 'connection', 'transfer-encoding', 'accept-encoding'].includes(lower)) headers[lower] = String(value);
  }
  for (const key of ['appid', 'openid', 'msdkencodeparam', 'sig', 'userid', 'timestamp']) {
    if (!headers[key]?.trim()) throw Error('请求头缺少必要认证字段，请重新抓取完整签到请求');
  }
  if (!['string', 'number'].includes(typeof account.body.roleId) || !String(account.body.roleId).trim()) throw Error('请求体缺少 roleId');
  if (!['string'].includes(typeof account.body.cSystem) || !Object.hasOwn(account.body, 'h5Get')) throw Error('请求体缺少 cSystem 或 h5Get');
  headers['content-type'] = 'application/json';
  headers.accept = 'application/json';
  headers['accept-encoding'] = 'identity';
  return { headers, body: account.body };
}
function request(account) {
  return new Promise((resolve, reject) => {
    const data = Buffer.from(JSON.stringify(account.body));
    let settled = false;
    let timer;
    const done = (error, result) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      error ? reject(error) : resolve(result);
    };
    const req = https.request(ENDPOINT, { method: 'POST', headers: { ...account.headers, 'content-length': data.length } }, res => {
      const chunks = [];
      let size = 0;
      res.on('data', chunk => {
        size += chunk.length;
        if (size > 262144) { done(Error('响应超过大小限制')); res.destroy(); req.destroy(); }
        else chunks.push(chunk);
      });
      res.on('error', () => done(Error('响应读取失败')));
      res.on('aborted', () => done(Error('响应中断')));
      res.on('end', () => {
        if (res.statusCode < 200 || res.statusCode >= 300) return done(Error('HTTP 请求失败'));
        try { done(null, JSON.parse(Buffer.concat(chunks).toString('utf8'))); }
        catch { done(Error('响应不是有效 JSON')); }
      });
    });
    req.on('error', () => done(Error('网络请求失败')));
    timer = setTimeout(() => { done(Error('请求超时（15秒）')); req.destroy(); }, 15000);
    req.end(data);
  });
}
function verify(response) {
  if (!object(response)) throw Error('响应结构无法确认签到成功');
  // 原源码没有响应样例或业务码定义；只接受显式的零值业务码，拒绝冲突及未知值。
  const keys = ['returnCode', 'code', 'ret', 'result'];
  const codes = keys.filter(k => Object.hasOwn(response, k));
  if (!codes.length || codes.some(k => response[k] !== 0)) throw Error('业务码未明确成功，请核对凭据或接口契约');
  if (response.success === false || response.data?.success === false) throw Error('接口明确报告失败');
  return true;
}
function identity(response) {
  const scopes = [response, response.data, response.data?.user, response.data?.userInfo];
  for (const scope of scopes) {
    if (!object(scope)) continue;
    for (const key of ['nickname', 'nickName', 'username', 'displayName', 'publicUid']) {
      if (typeof scope[key] === 'string' && scope[key].trim()) return hide(scope[key]);
    }
  }
  return '';
}
function selected() {
  const control = (process.env.QINGLONG_NOTIFY || 'auto').toLowerCase();
  if (['0', 'false', 'no', 'off'].includes(control)) return false;
  if (['1', 'true', 'yes', 'on'].includes(control)) return true;
  const selectors = (process.env.QINGLONG_NOTIFY_SCRIPTS || '').split(/[,;\s]+/).filter(Boolean);
  const names = [CATALOG, '王者营地.js', path.basename(__filename), __filename.replace(/\\/g, '/')];
  return selectors.some(selector => {
    const escaped = selector.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*').replace(/\?/g, '.');
    const re = new RegExp(`^${escaped}$`);
    return names.some(name => re.test(name) || name.endsWith('/' + selector));
  });
}
async function notify(body) {
  if (DRY) { log(`⏭️ 离线通知摘要：${body}`); return 'dry-run'; }
  if (!selected()) { log('⏭️ 通知未启用或本脚本未被选择'); return 'disabled'; }
  const candidates = [process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'), '/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js'].filter(Boolean);
  const helper = candidates.find(file => fs.existsSync(file));
  if (!helper) { log('⚠️ 未找到青龙 sendNotify.js，保留业务退出码'); return 'unavailable'; }
  // 子进程隔离通知模块的日志、异常和超时，凭据不进入通知子进程环境。
  const worker = `let s='';process.stdin.on('data',c=>s+=c);process.stdin.on('end',async()=>{try{const p=JSON.parse(s);const n=require(process.argv[1]);if(typeof n.sendNotify!=='function')throw Error();await n.sendNotify(p.title,p.body);process.exit(0)}catch{process.exit(1)}});`;
  return new Promise(resolve => {
    const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => !/^WZYD_|^WZYY_/.test(k)));
    const child = spawn(process.execPath, ['-e', worker, helper], { env, stdio: ['pipe', 'ignore', 'ignore'] });
    let finished = false;
    let timer;
    const done = ok => {
      if (finished) return;
      finished = true; clearTimeout(timer);
      log(ok ? '✅ 青龙通知已发送' : '⚠️ 青龙通知失败，保留业务退出码');
      resolve(ok ? 'sent' : 'failed');
    };
    child.on('error', () => done(false));
    child.on('close', code => done(code === 0));
    child.stdin.on('error', () => {});
    timer = setTimeout(() => { child.kill('SIGKILL'); done(false); }, 20000);
    child.stdin.end(JSON.stringify({ title: TITLE, body }));
  });
}
async function main() {
  qinglongReadableLog(`========== ${TITLE} ==========`);
  log(`开始时间：${new Date(START).toISOString()}；模式：${DRY ? '离线预演' : '正式签到'}`);
  log('工具余量未知，无法自动保证 5% 保护');
  log('阶段 0：读取账号配置');
  const results = [];
  let configError = false;
  let loaders = [];
  try { loaders = accounts(); } catch { configError = true; log('❌ 配置错误：请填写规范账号变量或完整的旧版配套变量'); }
  log(`账号数：${loaders.length}`);
  for (const [index, load] of loaders.entries()) {
    const begin = Date.now();
    const stats = { account: index + 1, total: 2, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };
    let stageStart = Date.now();
    let stage = 1;
    try {
      log(`账号 ${index + 1} / 阶段 1：校验账号配置`);
      let account;
      try { account = validate(load()); } catch { throw Error('账号 JSON、配套字段或认证请求头无效，请核对配置说明'); }
      stats.success++;
      log(`✅ 阶段 1 完成，耗时 ${Date.now() - stageStart}ms`);
      stage = 2; stageStart = Date.now();
      log(`账号 ${index + 1} / 阶段 2：${DRY ? '离线演示签到' : '提交每日签到'}`);
      if (DRY) {
        stats.skipped++;
        log('⏭️ DRY_RUN_OK：配置有效；跳过签到请求与网络通知，未验证真实业务结果');
      } else {
        const response = await request(account);
        const name = identity(response);
        if (name) log(`官方账号身份：${name}`);
        verify(response);
        stats.success++;
        log('✅ 签到成功：业务码已校验');
      }
      log(`阶段 2 完成，耗时 ${Date.now() - stageStart}ms`);
    } catch (error) {
      stats.failed++;
      if (stage === 1) { configError = true; stats.skipped++; }
      log(`❌ 阶段 ${stage} 失败：${error.message}；耗时 ${Date.now() - stageStart}ms`);
    }
    stats.elapsedMs = Date.now() - begin;
    results.push(stats);
    log(`账号 ${index + 1} 统计：总任务 ${stats.total}，成功 ${stats.success}，已完成 ${stats.alreadyComplete}，跳过 ${stats.skipped}，失败 ${stats.failed}，耗时 ${stats.elapsedMs}ms`);
  }
  const failed = results.filter(r => r.failed).length;
  const success = results.length - failed;
  const exitCode = configError || failed ? 1 : 0;
  const status = configError ? 'configuration-error' : failed ? (success ? 'partial-failure' : 'failure') : DRY ? 'dry-run' : 'success';
  const body = `状态：${status}；账号总数 ${results.length}，${DRY ? '预演通过' : '成功'} ${success}，失败 ${failed}；配置错误 ${configError ? '有' : '无'}。`;
  log('阶段 3：通知与任务汇总');
  let notification;
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: DRY, timeoutMs: 3000});
  try { notification = await notify((body + '\n' + _qlRunFooter)); } catch { notification = 'failed'; log('⚠️ 通知不可用，保留业务退出码'); }
  const totals = results.reduce((a, r) => { for (const k of Object.keys(a)) a[k] += r[k]; return a; }, { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 });
  qinglongReadableLog('----------------------------------------');
  log(`任务统计：${body}`);
  log(`子任务统计：总数 ${totals.total}，成功 ${totals.success}，已完成 ${totals.alreadyComplete}，跳过 ${totals.skipped}，失败 ${totals.failed}`);
  log(`完成时间：${new Date().toISOString()}；总耗时 ${Date.now() - START}ms；通知状态 ${notification}；最终状态 ${status}`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify({ task: TITLE, mode: DRY ? 'dry-run' : 'live', status, accounts: results.length, success, failed, configurationError: configError, totals, results, notification, elapsedMs: Date.now() - START, exitCode }));
  process.exitCode = exitCode;
  qinglongReadableLog(_qlRunFooter);
}
main().catch(() => { console.error('任务发生未预期错误，未输出敏感详情'); process.exitCode = 1; });
