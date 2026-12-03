#!/usr/bin/env node
// name: 喜马拉雅每日签到
// cron: 10 0 12 * * *
/*
 * name: 喜马拉雅每日签到
 * cron: 10 0 12 * * *
 * SPDX-License-Identifier: MIT
 *
 * 上游项目：ql_sign_script
 * 原始来源：https://github.com/unitaryhighs/ql_sign_script
 * 原始标识：ql_sign_script : https://github.com/unitaryhighs/ql_sign_script
 *
 * 环境变量：
 *   XMLY_LIST（必填）：每行一个账号。填写 Cookie；如接口要求 X-Xuid-Fp，
 *     可在同一行首个制表符后填写，即 Cookie<TAB>X-Xuid-Fp。
 *   XMLY_DRY_RUN=1：完全断网预演，不调用签到接口或通知脚本。
 *   XMLY_TIMEOUT_SECONDS：请求超时秒数，默认 12，范围 3～60。
 *   QINGLONG_NOTIFY：auto（默认）、1/true/yes/on 或 0/false/no/off。
 *   QINGLONG_NOTIFY_SCRIPTS：用逗号、分号或空白分隔脚本选择器；支持 *、
 *     catalogId、文件名、相对路径和 * 通配符。未设置时 auto 模式不通知。
 *
 * Cookie 获取：登录喜马拉雅网页或 App，在本人设备的开发者工具/抓包工具中，
 * 找到发往 ximalaya.com 的本人请求并复制完整 Cookie。请勿分享给他人。
 */

'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "喜马拉雅每日签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["XMLY_DRY_RUN"] || ''));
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

const fs = require('fs');
const path = require('path');
const https = require('https');
const { spawnSync } = require('child_process');

const TASK_NAME = '喜马拉雅每日签到';
const CATALOG_ID = '44110e6cc005cbcd';
const ENDPOINT = 'https://hybrid.ximalaya.com/web-activity/signIn/v2/signIn';
const DEFAULT_TIMEOUT_SECONDS = 12;
const MAX_RESPONSE_BYTES = 64 * 1024;
const ENABLED = new Set(['1', 'true', 'yes', 'on']);
const DISABLED = new Set(['0', 'false', 'no', 'off']);
class SessionStop extends Error {}

function guardSession(code, detail = '') {
  if ([401, 403, 429, '401', '403', '429'].includes(code) || /验证码|安全验证|验证后|验证失败|(?:请求|访问|操作)(?:过于)?频繁|风控|限流|未登录|请登录|登录过期|captcha|challenge|rate[ _-]?limit|too many requests/i.test(detail)) {
    throw new SessionStop('服务要求重新登录、验证或稍后操作，请在喜马拉雅检查会话');
  }
}

function now() {
  return new Date().toLocaleTimeString('zh-CN', { hour12: false });
}

function isoNow() {
  return new Date().toISOString();
}

function elapsed(startedAt) {
  return `${Date.now() - startedAt}ms`;
}

function log(message) {
  qinglongReadableLog(`[${now()}] ${message}`);
}

function cleanText(value, maxLength = 160) {
  if (value === undefined || value === null) return '';
  return String(value).replace(/[\u0000-\u001f\u007f]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, maxLength);
}

function envEnabled(name) {
  return ENABLED.has(String(process.env[name] || '').trim().toLowerCase());
}

function timeoutMilliseconds() {
  const raw = Number(process.env.XMLY_TIMEOUT_SECONDS || DEFAULT_TIMEOUT_SECONDS);
  if (!Number.isFinite(raw)) return DEFAULT_TIMEOUT_SECONDS * 1000;
  return Math.min(60, Math.max(3, raw)) * 1000;
}

function parseAccounts(raw) {
  const accounts = [];
  const seen = new Set();
  for (const line of String(raw || '').split(/\r?\n/)) {
    if (!line.trim()) continue;
    const tab = line.indexOf('\t');
    const cookie = (tab === -1 ? line : line.slice(0, tab)).trim();
    const xXuidFp = (tab === -1 ? '' : line.slice(tab + 1)).trim();
    const session = cookie.split(';').map(field => field.trim()).filter(Boolean).sort().join(';');
    const account = { index: accounts.length + 1, cookie, xXuidFp };
    if (!validateAccount(account)) {
      if (seen.has(session)) continue;
      seen.add(session);
    }
    accounts.push(account);
  }
  return accounts;
}

function validateAccount(account) {
  if (!account.cookie) return 'Cookie 为空';
  if (!/^[ -~]+$/.test(account.cookie) || (account.xXuidFp && !/^[ -~]+$/.test(account.xXuidFp))) return '会话请求头含无效字符';
  if (!account.cookie.split(';').some(field => /[^=\s;]+=\S/.test(field))) return 'Cookie 缺少会话字段';
  return '';
}

function requestJson(urlString, payload, headers, timeoutMs) {
  return new Promise((resolve, reject) => {
    const url = new URL(urlString);
    const body = Buffer.from(JSON.stringify(payload), 'utf8');
    let settled = false;

    const finish = (error, value) => {
      if (settled) return;
      settled = true;
      if (error) reject(error);
      else resolve(value);
    };

    const request = https.request({
      protocol: url.protocol,
      hostname: url.hostname,
      port: url.port || 443,
      path: `${url.pathname}${url.search}`,
      method: 'POST',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
        'Content-Length': body.length,
        'User-Agent': 'Qinglong-Ximalaya-Checkin/1.0',
        ...headers,
      },
    }, (response) => {
      const chunks = [];
      let size = 0;

      response.on('data', (chunk) => {
        size += chunk.length;
        if (size > MAX_RESPONSE_BYTES) {
          response.destroy();
          finish(new Error('响应体超过 64 KiB 安全上限'));
          return;
        }
        chunks.push(chunk);
      });

      response.on('error', () => finish(new Error('响应读取失败')));
      response.on('end', () => {
        if (settled) return;
        const text = Buffer.concat(chunks).toString('utf8');
        let data;
        try {
          guardSession(response.statusCode);
          if (response.statusCode >= 300 && response.statusCode < 400) throw new SessionStop('接口要求跳转，请在喜马拉雅检查登录');
          if (/^\s*</.test(text)) throw new SessionStop('接口返回网页，请在喜马拉雅检查登录和验证');
          data = JSON.parse(text);
        } catch (error) {
          if (error instanceof SessionStop) return finish(error);
          try { guardSession(undefined, text.trim().slice(0, 160)); }
          catch (restriction) { return finish(restriction); }
          finish(new Error(`接口返回非 JSON（HTTP ${response.statusCode || 0}）`));
          return;
        }
        finish(null, { statusCode: response.statusCode || 0, data });
      });
    });

    request.setTimeout(timeoutMs, () => request.destroy(new Error(`请求超过 ${Math.round(timeoutMs / 1000)} 秒`)));
    request.on('error', () => finish(new Error('网络请求失败或超时')));
    request.end(body);
  });
}

function firstValue(object, paths) {
  for (const keys of paths) {
    let value = object;
    for (const key of keys) value = value && typeof value === 'object' ? value[key] : undefined;
    if (value !== undefined && value !== null) return value;
  }
  return undefined;
}

function extractIdentity(body) {
  const value = firstValue(body, [
    ['data', 'nickname'], ['data', 'nickName'], ['data', 'username'], ['data', 'userName'],
    ['data', 'displayName'], ['data', 'uid'], ['data', 'userId'],
    ['nickname'], ['username'], ['displayName'], ['uid'],
  ]);
  const text = typeof value === 'string' ? cleanText(value, 80) : '';
  return /^[\p{L}]/u.test(text) ? text[0] + '***' : '';
}

function classifyBusinessResult(statusCode, body) {
  if (statusCode < 200 || statusCode >= 300) {
    return { ok: false, status: 'failed', detail: `HTTP 状态码 ${statusCode}` };
  }
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    return { ok: false, status: 'failed', detail: '响应不是有效业务对象' };
  }

  const message = cleanText(firstValue(body, [
    ['data', 'msg'], ['data', 'message'], ['msg'], ['message'],
  ]));
  const code = firstValue(body, [
    ['ret'], ['code'], ['status'], ['data', 'code'], ['data', 'status'],
  ]);
  const successFlag = firstValue(body, [['success'], ['data', 'success']]);
  for (const container of [body, body.data]) {
    if (!container || typeof container !== 'object') continue;
    for (const field of [container.ret, container.code, container.status]) guardSession(field);
    guardSession(undefined, cleanText(container.msg ?? container.message));
  }
  const already = /已签到|已经签到|重复签到|已经签过/.test(message);
  const failedMessage = /失败|错误|无效|过期|未登录|请登录|异常|拒绝|风控/.test(message);
  const successfulMessage = /签到成功|成功签到/.test(message) || /^success$/i.test(message);
  const normalizedCode = typeof code === 'string' ? code.trim().toLowerCase() : code;
  const successfulCode = [0, 200, true, '0', '200', 'success', 'ok'].includes(normalizedCode);
  const hasCode = code !== undefined;

  if (already && !failedMessage) return { ok: true, status: 'already_complete', detail: '今日已签到' };
  if (successFlag === false || failedMessage) {
    return { ok: false, status: 'failed', detail: '接口明确返回失败，请在喜马拉雅确认' };
  }
  if (hasCode && !successfulCode) {
    return { ok: false, status: 'failed', detail: '未识别到明确成功的业务码' };
  }
  if (successFlag === true || successfulCode || successfulMessage) {
    return { ok: true, status: 'success', detail: '签到成功' };
  }
  return { ok: false, status: 'failed', detail: '响应缺少可验证的成功业务码或成功信息' };
}

async function runAccount(account, dryRun, timeoutMs) {
  const startedAt = Date.now();
  const label = `账号 ${account.index}`;
  log(`── ${label} ──`);
  log(`[1/2] ${label} 参数检查`);
  const configStarted = Date.now();
  const invalidReason = validateAccount(account);
  if (invalidReason) {
    log(`❌ ${label} 参数无效：${invalidReason}，耗时 ${elapsed(configStarted)}`);
    return { account: account.index, status: 'failed', tasks: 1, success: 0, already: 0, skipped: 0, failed: 1, durationMs: Date.now() - startedAt };
  }
  log(`✅ ${label} 已检查 Cookie${account.xXuidFp ? '及同账号 X-Xuid-Fp' : ''}，耗时 ${elapsed(configStarted)}`);

  log(`[2/2] ${label} ${dryRun ? '断网预演' : '执行签到'}`);
  const signStarted = Date.now();
  if (dryRun) {
    log(`⏭️ ${label} 预演成功：请求参数有效，耗时 ${elapsed(signStarted)}`);
    return { account: account.index, status: 'dry_run', tasks: 1, success: 0, already: 0, skipped: 1, failed: 0, durationMs: Date.now() - startedAt };
  }

  try {
    const headers = { Cookie: account.cookie };
    if (account.xXuidFp) headers['X-Xuid-Fp'] = account.xXuidFp;
    const response = await requestJson(ENDPOINT, { aid: 87 }, headers, timeoutMs);
    const identity = extractIdentity(response.data);
    if (identity) log(`👤 ${label} 官方身份：${identity}`);
    const result = classifyBusinessResult(response.statusCode, response.data);
    if (!result.ok) {
      log(`❌ ${label} 签到失败：${result.detail}，耗时 ${elapsed(signStarted)}`);
      return { account: account.index, identity, status: 'failed', tasks: 1, success: 0, already: 0, skipped: 0, failed: 1, durationMs: Date.now() - startedAt };
    }
    const icon = result.status === 'already_complete' ? '☑️' : '✅';
    log(`${icon} ${label} ${result.detail}，耗时 ${elapsed(signStarted)}`);
    return {
      account: account.index, identity, status: result.status, tasks: 1,
      success: result.status === 'success' ? 1 : 0,
      already: result.status === 'already_complete' ? 1 : 0,
      skipped: 0, failed: 0, durationMs: Date.now() - startedAt,
    };
  } catch (error) {
    log(`❌ ${label} 请求失败：${cleanText(error.message)}，耗时 ${elapsed(signStarted)}`);
    return { account: account.index, status: 'failed', tasks: 1, success: 0, already: 0, skipped: 0, failed: 1, stopped: error instanceof SessionStop, durationMs: Date.now() - startedAt };
  }
}

function wildcardMatches(pattern, value) {
  const escaped = pattern.replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*');
  return new RegExp(`^${escaped}$`, 'i').test(value);
}

function notificationSelected() {
  const mode = String(process.env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase();
  if (DISABLED.has(mode)) return false;

  const hasSelection = Object.prototype.hasOwnProperty.call(process.env, 'QINGLONG_NOTIFY_SCRIPTS');
  if (hasSelection) {
    const selectors = String(process.env.QINGLONG_NOTIFY_SCRIPTS || '').split(/[,;\s]+/).filter(Boolean);
    if (!selectors.length) return false;
    const filename = path.basename(__filename);
    const normalizedPath = __filename.replace(/\\/g, '/');
    const matched = selectors.some((selector) => {
      if (selector === '*') return true;
      return wildcardMatches(selector, CATALOG_ID)
        || wildcardMatches(selector, filename)
        || wildcardMatches(selector.replace(/\\/g, '/'), normalizedPath)
        || normalizedPath.endsWith(`/${selector.replace(/\\/g, '/')}`);
    });
    if (!matched) return false;
  }

  if (ENABLED.has(mode)) return true;
  return hasSelection;
}

function notifyPython(title, body) {
  const directories = [];
  if (process.env.QINGLONG_NOTIFY_DIR) directories.push(process.env.QINGLONG_NOTIFY_DIR);
  directories.push('/ql/data/scripts', '/ql/scripts');
  const files = directories.map((directory) => path.join(directory, 'notify.py')).filter((file) => fs.existsSync(file));
  const attempts = [
    'from notify import send; import os; send(os.environ["QL_SAFE_NOTIFY_TITLE"], os.environ["QL_SAFE_NOTIFY_BODY"])',
    ...files.map((file) => `import importlib.util,os; s=importlib.util.spec_from_file_location("ql_notify",${JSON.stringify(file)}); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); m.send(os.environ["QL_SAFE_NOTIFY_TITLE"],os.environ["QL_SAFE_NOTIFY_BODY"])`),
  ];
  for (const command of ['python3', 'python']) {
    for (const code of attempts) {
      const result = spawnSync(command, ['-c', code], {
        env: { ...process.env, QL_SAFE_NOTIFY_TITLE: title, QL_SAFE_NOTIFY_BODY: body },
        stdio: 'ignore', timeout: 15000,
      });
      if (!result.error && result.status === 0) return true;
    }
  }
  return false;
}

async function sendNotification(title, body, dryRun) {
  if (dryRun) return 'dry-run-skipped';
  if (!notificationSelected()) return 'not-selected';

  const candidates = [];
  if (process.env.QINGLONG_NOTIFY_DIR) candidates.push(path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'));
  candidates.push('/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js');
  for (const file of candidates) {
    if (!fs.existsSync(file)) continue;
    try {
      const moduleValue = require(file);
      const sender = typeof moduleValue === 'function' ? moduleValue : moduleValue.sendNotify || moduleValue.default;
      if (typeof sender !== 'function') continue;
      await Promise.resolve(sender(title, body));
      return 'sent';
    } catch (error) {
      log('⚠️ JavaScript 通知组件不可用');
    }
  }

  if (notifyPython(title, body)) return 'sent';
  return 'unavailable';
}

function printAccountStats(result) {
  const identity = result.identity ? `，身份：${result.identity}` : '';
  log(`账号 ${result.account} 统计：总任务 ${result.tasks}，成功 ${result.success}，已完成 ${result.already}，跳过 ${result.skipped}，失败 ${result.failed}，耗时 ${result.durationMs}ms${identity}`);
}

async function main() {
  const taskStartedAt = Date.now();
  const startedAt = isoNow();
  const dryRun = envEnabled('XMLY_DRY_RUN');
  const accounts = parseAccounts(process.env.XMLY_LIST);
  const results = [];

  qinglongReadableLog('========================================');
  qinglongReadableLog(`【${TASK_NAME}】`);
  qinglongReadableLog(`开始时间：${startedAt}`);
  qinglongReadableLog(`运行模式：${dryRun ? '断网预演' : '正式执行'}`);
  qinglongReadableLog(`账号数量：${accounts.length}`);
  qinglongReadableLog('========================================');

  log('[1/3] 读取并检查任务配置');
  let configurationError = '';
  if (!accounts.length) {
    configurationError = '缺少必填环境变量 XMLY_LIST，或变量中没有非空账号行';
    log(`❌ 配置错误：${configurationError}`);
  } else {
    log(`✅ 已读取 ${accounts.length} 个账号；账号按行独立处理`);
  }

  log('[2/3] 处理账号任务');
  let stopped = false;
  for (const account of accounts) {
    if (stopped) {
      const result = { account: account.index, status: 'skipped_service', tasks: 1, success: 0, already: 0, skipped: 1, failed: 0, durationMs: 0 };
      results.push(result);
      log(`⏭️ 账号 ${account.index} 服务要求验证或限流，停止后续请求`);
      printAccountStats(result);
      continue;
    }
    const result = await runAccount(account, dryRun, timeoutMilliseconds());
    results.push(result);
    stopped = result.stopped === true;
    printAccountStats(result);
  }

  const accountFailed = results.filter((item) => item.failed > 0).length;
  const accountSuccess = results.filter(item => ['success', 'already_complete'].includes(item.status)).length;
  const dryRunPassed = results.filter(item => item.status === 'dry_run').length;
  const skippedAccounts = results.filter(item => item.status === 'skipped_service').length;
  const totals = results.reduce((sum, item) => ({
    tasks: sum.tasks + item.tasks,
    success: sum.success + item.success,
    already: sum.already + item.already,
    skipped: sum.skipped + item.skipped,
    failed: sum.failed + item.failed,
  }), { tasks: 0, success: 0, already: 0, skipped: 0, failed: 0 });

  let finalStatus;
  let exitCode;
  if (configurationError) {
    finalStatus = 'configuration_error';
    exitCode = 2;
  } else if (accountFailed > 0) {
    finalStatus = accountSuccess > 0 ? 'partial_failure' : 'failure';
    exitCode = 1;
  } else if (dryRun) {
    finalStatus = 'dry_run';
    exitCode = 0;
  } else {
    finalStatus = 'success';
    exitCode = 0;
  }

  log('[3/3] 处理青龙通知');
  const { text: footer } = await qinglongRandomText({ dryRun: dryRun || stopped });
  const notifyBody = `账号总数 ${accounts.length}，成功 ${accountSuccess}，失败 ${accountFailed}，预演 ${dryRunPassed}，跳过 ${skippedAccounts}\n` +
    `任务总数 ${totals.tasks}，成功 ${totals.success}，已完成 ${totals.already}，跳过 ${totals.skipped}，失败 ${totals.failed}\n任务状态 ${finalStatus}\n${footer}`;
  const notification = await sendNotification(TASK_NAME, notifyBody, dryRun);
  if (notification === 'sent') log('✅ 青龙通知已发送');
  else if (notification === 'dry-run-skipped') log('⏭️ 断网预演：通知摘要已生成，但未调用通知脚本');
  else if (notification === 'not-selected') log('⏭️ 当前脚本未被通知策略选中');
  else log('⚠️ 未找到可用通知组件；业务退出码保持不变');

  const finishedAt = isoNow();
  const durationMs = Date.now() - taskStartedAt;
  qinglongReadableLog('========================================');
  qinglongReadableLog(`账号统计：总数 ${accounts.length}，成功 ${accountSuccess}，失败 ${accountFailed}，预演 ${dryRunPassed}，跳过 ${skippedAccounts}`);
  qinglongReadableLog(`子任务统计：总数 ${totals.tasks}，成功 ${totals.success}，已完成 ${totals.already}，跳过 ${totals.skipped}，失败 ${totals.failed}`);
  qinglongReadableLog(`总耗时：${elapsed(taskStartedAt)}`);
  qinglongReadableLog(`完成时间：${finishedAt}`);
  qinglongReadableLog(`通知状态：${notification}`);
  qinglongReadableLog(`最终状态：${finalStatus}`);
  qinglongReadableLog('========================================');
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify({
    task: TASK_NAME,
    catalogId: CATALOG_ID,
    mode: dryRun ? 'dry-run' : 'live',
    status: finalStatus,
    accounts: { total: accounts.length, success: accountSuccess, failed: accountFailed, dryRunPassed, skipped: skippedAccounts },
    subtasks: totals,
    notification,
    startedAt,
    finishedAt,
    durationMs,
  })}`);
  qinglongReadableLog(footer);

  process.exitCode = exitCode;
}

main().catch(async () => {
  const finishedAt = isoNow();
  log('❌ 执行异常，详情已脱敏');
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify({
    task: TASK_NAME,
    catalogId: CATALOG_ID,
    mode: envEnabled('XMLY_DRY_RUN') ? 'dry-run' : 'live',
    status: 'failure',
    accounts: { total: 0, success: 0, failed: 0 },
    subtasks: { tasks: 0, success: 0, already: 0, skipped: 0, failed: 1 },
    notification: 'not-attempted',
    finishedAt,
  })}`);
  qinglongReadableLog((await qinglongRandomText({ dryRun: true })).text);
  process.exitCode = 1;
});
