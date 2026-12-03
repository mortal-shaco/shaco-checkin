// name: YBT签到
// cron: 55 1 * * *
/**
 * name: YBT签到
 * cron: 1 0 * * *
 * YBT 签到脚本 for 青龙面板 (缓存版)
 * 原作者: CodeBuddy；上游更新时间: 2025-01-23
 * 来源: fuguang88/qinglong-scripts / ybt_sign.js
 * 许可: MIT
 *
 * YBT_USERS（必填）：在 YBT 注册/个人资料中查看用户名；不是邮箱、Cookie 或 Token。
 * 每个非空行一个账号，原样提交用户名，不使用 & 或 @ 分隔账号。
 * YBT_DRY_RUN=1：完全离线预演，不请求接口、不读写缓存、不调用通知模块。
 * YBT_CACHE_FILE：可选缓存路径，默认脚本目录的 ybt_sign_cache.json。
 * QINGLONG_NOTIFY：auto（默认启用本脚本）、1/true/yes/on、0/false/no/off。
 * QINGLONG_NOTIFY_SCRIPTS：设置后覆盖默认名单，逗号/分号/空白分隔，支持文件名通配符、路径、目录编号。
 * QINGLONG_NOTIFY_DIR：可选，指向青龙 sendNotify.js 所在目录。
 * Node.js >= 16，无第三方业务依赖；只进行签到及本地流量缓存，无发布/消费动作。
 *
 * MIT License
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 * The above copyright notice and this permission notice shall be included in all
 * copies or substantial portions of the Software.
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
 * SOFTWARE.
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "YBT签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["YBT_DRY_RUN"] || ''));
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

const https = require('https');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { execFile } = require('child_process');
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

const TITLE = 'YBT签到';
const CATALOG = '3460aa0a0b9700db';
const API = 'https://api-v2.ybt.one/api/user/sign';
const USER_AGENT = 'Mozilla/5.0 (ScriptCat Smart) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36';
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const stamp = () => new Date().toLocaleTimeString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false });
const log = message => qinglongReadableLog(`[${stamp()}] ${message}`);
const today = () => new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit'
}).format(new Date());
const finite = value => typeof value === 'number' && Number.isFinite(value) && value >= 0;
const cacheKey = username => crypto.createHash('sha256').update(username).digest('hex');
const affirmative = value => ['1', 'true', 'yes', 'on'].includes(String(value).toLowerCase());

class ServiceStop extends Error {}

const LIMIT_STATUS = new Set([403,412,418,429,503]);
const LIMIT_MESSAGE = /验证码|人机验证|安全验证|风控|请求频繁|操作频繁|限流|captcha|too many requests/i;

// 绝不将响应正文、服务器 message 或异常堆栈写入日志。
function requestSign(username) {
    return new Promise((resolve, reject) => {
        let timer;
        let settled = false;
        const finish = (error, result) => {
            if (settled) return;
            settled = true;
            clearTimeout(timer);
            if (error) reject(error); else resolve(result);
        };
        const body = new URLSearchParams({ username }).toString();
        const req = https.request(API, {
            method: 'POST', headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
                Accept: 'application/json, text/plain, */*',
                'User-Agent': USER_AGENT,
                'Content-Length': Buffer.byteLength(body)
            }
        }, res => {
            if (LIMIT_STATUS.has(res.statusCode)) {
                res.resume();
                finish(new ServiceStop('服务要求验证或限制请求，停止后续账号'));
                return;
            }
            const chunks = [];
            let bytes = 0;
            res.on('error', () => finish(new Error('响应读取失败')));
            res.on('aborted', () => finish(new Error('响应中断')));
            res.on('data', chunk => {
                bytes += chunk.length;
                if (bytes > 65536) {
                    finish(new Error('响应超过大小限制'));
                    res.destroy();
                    req.destroy();
                } else chunks.push(chunk);
            });
            res.on('end', () => {
                if (settled) return;
                if (![200, 400].includes(res.statusCode)) {
                    finish(new Error(`HTTP ${res.statusCode}`));
                    return;
                }
                try {
                    const data = JSON.parse(Buffer.concat(chunks).toString('utf8'));
                    if (LIMIT_STATUS.has(Number(data?.code)) || LIMIT_MESSAGE.test(String(data?.message ?? data?.msg ?? ''))) {
                        finish(new ServiceStop('服务要求验证或限制请求，停止后续账号'));
                    } else {
                        finish(null, { status: res.statusCode, data });
                    }
                } catch (_) { finish(new Error('响应不是有效JSON')); }
            });
        });
        timer = setTimeout(() => {
            const error = new Error('请求超时');
            error.retryable = true;
            finish(error);
            req.destroy();
        }, 12000);
        req.on('error', error => {
            const safe = new Error('网络请求失败');
            safe.retryable = ['ECONNRESET', 'ETIMEDOUT', 'ENOTFOUND'].includes(error.code);
            finish(safe);
        });
        req.end(body);
    });
}

async function performSign(username) {
    for (let attempt = 0; ; attempt++) {
        try { return await requestSign(username); }
        catch (error) {
            if (!error.retryable || attempt >= 3) throw error;
            log(`⚠️ 签到请求暂时失败，2秒后第${attempt + 1}次重试`);
            await sleep(2000);
        }
    }
}

function readCache(filename) {
    try {
        if (!fs.existsSync(filename)) return {};
        if (fs.statSync(filename).size > 1048576) throw new Error();
        const value = JSON.parse(fs.readFileSync(filename, 'utf8'));
        if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error();
        const cache = Object.create(null);
        for (const [key, item] of Object.entries(value)) {
            if (!item || item.date !== today()) continue;
            // 兼容旧缓存用户名键，但后续写入仅使用摘要键及白名单数值。
            cache[/^[a-f0-9]{64}$/.test(key) ? key : cacheKey(key)] = {
                date: item.date, sign_count: finite(item.sign_count) ? item.sign_count : 0,
                get_traffic: finite(item.get_traffic) ? item.get_traffic : undefined,
                total_traffic: finite(item.total_traffic) ? item.total_traffic : undefined
            };
        }
        return cache;
    } catch (_) { log('⚠️ 当日缓存不可用，将以接口结果为准'); return {}; }
}

function writeCache(filename, cache) {
    const temporary = `${filename}.${process.pid}.tmp`;
    try {
        fs.writeFileSync(temporary, JSON.stringify(cache, null, 2), { mode: 0o600, flag: 'wx' });
        fs.renameSync(temporary, filename);
        return true;
    } catch (_) {
        log('⚠️ 流量缓存保存失败，本次签到结果仍有效');
        return false;
    } finally {
        try { fs.unlinkSync(temporary); } catch (_) { /* 不输出本地路径 */ }
    }
}

function identity(data) {
    for (const field of ['nickname', 'username', 'display_name', 'displayName', 'public_uid', 'uid']) {
        const value = data && data[field];
        if (typeof value !== 'string' && typeof value !== 'number') continue;
        const text = String(value);
        // 身份按官方原值显示；手机号、控制字符及会话格式不输出。
        if (!text || text.length > 120 || /[\r\n\x00-\x1f\x7f]|(?:\+?86[- ]?)?1[3-9]\d{9}|(?:token|cookie|session|bearer)[=: ]/i.test(text)) continue;
        return text;
    }
    return null;
}

function processResult(result, username, cache) {
    const data = result.data && result.data.data;
    if (!data || typeof data !== 'object' || data.sign_status !== true) {
        return { success: false, message: result.data && result.data.message === '用户不存在' ? '用户不存在，请检查用户名' : '接口未确认签到成功', dataSource: 'error' };
    }
    const first = result.status === 200 && finite(data.get_traffic) && finite(data.total_traffic);
    const cached = cache[cacheKey(username)];
    const details = first ? data : (cached || data);
    return {
        success: true, isFirstSign: first, identity: identity(data) || identity(result.data),
        message: first ? '签到成功' : '今日已签到',
        dataSource: first ? 'api' : (cached ? 'cache' : 'api_limited'),
        sign_count: finite(details.sign_count) ? details.sign_count : 0,
        get_traffic: finite(details.get_traffic) ? details.get_traffic : undefined,
        total_traffic: finite(details.total_traffic) ? details.total_traffic : undefined
    };
}

function notificationEnabled() {
    const flag = (process.env.QINGLONG_NOTIFY || 'auto').toLowerCase();
    if (['0', 'false', 'no', 'off'].includes(flag)) return false;
    if (affirmative(flag)) return true;
    const selection = process.env.QINGLONG_NOTIFY_SCRIPTS;
    if (selection === undefined) return true; // 上游已通知的脚本保留默认通知
    const names = [CATALOG, 'ybt_sign.js', 'candidate.js', __filename, path.basename(__filename)];
    return selection.split(/[,;\s]+/).filter(Boolean).some(pattern => {
        const regex = new RegExp('^' + pattern.split('*').map(part => part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*') + '$');
        return names.some(name => regex.test(name) || name.endsWith('/' + pattern));
    });
}

async function notify(summary, results, dry, footer) {
    if (!notificationEnabled()) return '已关闭';
    const body = `账号总数：${summary.accounts}，成功：${summary.success}，失败：${summary.failed}\n状态：${summary.status}\n` +
        results.map((r, i) => `账号${i + 1}${r.identity ? '（' + r.identity + '）' : ''}：${r.message}` +
            (r.success && !r.skipped ? `；累计签到${r.sign_count}天；获得流量${r.get_traffic === undefined ? '需首次签到获取' : r.get_traffic + ' MB'}；总流量${r.total_traffic === undefined ? '需首次签到获取' : r.total_traffic + ' MB'}；数据来源${r.dataSource}` : '')).join('\n') + '\n' + footer;
    if (dry) { log(`⏭️ 离线通知预演：${body.replace(/\n/g, ' | ')}；不调用通知模块`); return '预演'; }
    const dirs = [process.env.QINGLONG_NOTIFY_DIR, __dirname, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
    for (const directory of [...new Set(dirs)]) {
        const filename = path.join(directory, 'sendNotify.js');
        if (!fs.existsSync(filename)) continue;
        // 子进程隔离通知模块的输出/超时，避免泄漏模块调试信息及改变业务退出码。
        const code = 'Promise.resolve().then(()=>require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).then(()=>process.exit(0)).catch(()=>process.exit(1))';
        const ok = await new Promise(resolve => execFile(process.execPath, ['-e', code, filename, TITLE, body],
            { timeout: 15000, maxBuffer: 65536 }, error => resolve(!error)));
        if (ok) return '已发送';
    }
    log('⚠️ 通知模块不可用或发送失败，保留业务退出码');
    return '不可用或失败';
}

async function main() {
    const started = Date.now();
    const dry = affirmative(process.env.YBT_DRY_RUN);
    const users = [...new Set((process.env.YBT_USERS || '').split(/\r?\n/).map(user => user.trim()).filter(Boolean))];
    const results = [];
    log(`========== ${TITLE} ==========`);
    log(`🚀 开始时间：${new Date(started).toISOString()}；模式：${dry ? '离线预演' : '正式签到'}；账号数：${users.length}`);
    log('阶段1 配置检查');
    if (!users.length) log('❌ 配置错误：请设置 YBT_USERS，每个非空行一个用户名');
    const filename = process.env.YBT_CACHE_FILE || path.join(__dirname, 'ybt_sign_cache.json');
    const cache = !dry && users.length ? readCache(filename) : {};
    log(`阶段1结束：配置${users.length ? '有效' : '缺失'}；耗时${Date.now() - started}毫秒`);
    let serviceStopped = false;
    for (let index = 0; index < users.length; index++) {
        const accountStarted = Date.now();
        log(`账号${index + 1} / 阶段2 ${dry ? '预演签到' : '请求签到'}`);
        let result;
        try {
            if (serviceStopped) {
                result = { success: true, skipped: true, message: '服务限制，未请求此账号', dataSource: 'service-stop' };
            } else if (dry) {
                result = { success: true, skipped: true, message: '离线预演通过', dataSource: 'dry-run' };
                log('⏭️ 将使用POST表单提交用户名；跳过网络、重试等待及缓存写入');
            } else {
                result = processResult(await performSign(users[index]), users[index], cache);
                if (result.isFirstSign) {
                    cache[cacheKey(users[index])] = { date: today(), sign_count: result.sign_count,
                        get_traffic: result.get_traffic, total_traffic: result.total_traffic };
                    writeCache(filename, cache);
                }
            }
        } catch (error) {
            serviceStopped = error instanceof ServiceStop;
            const message = serviceStopped ? error.message : '签到失败：网络异常、超时或响应无效';
            result = { success: false, message, dataSource: 'error' };
        }
        results.push(result);
        if (result.identity) log(`官方账号身份：${result.identity}`);
        log(`${result.success ? (result.skipped ? '⏭️' : '✅') : '❌'} ${result.message}；数据来源：${result.dataSource}`);
        if (!dry && result.success && !result.skipped) {
            log(`累计签到：${result.sign_count}天；获得流量：${result.get_traffic === undefined ? '需首次签到获取' : result.get_traffic + ' MB'}；总流量：${result.total_traffic === undefined ? '需首次签到获取' : result.total_traffic + ' MB'}`);
        }
        log(`账号${index + 1}统计：总任务1，成功${result.success && !result.skipped && result.isFirstSign ? 1 : 0}，已完成${result.success && !result.skipped && !result.isFirstSign ? 1 : 0}，跳过${result.skipped ? 1 : 0}，失败${result.success ? 0 : 1}；阶段2耗时${Date.now() - accountStarted}毫秒`);
        if (!dry && !serviceStopped && index < users.length - 1) await sleep(1000);
    }
    const failed = results.filter(result => !result.success).length;
    const exitCode = users.length ? (failed ? 1 : 0) : 1;
    const summary = { task: TITLE, mode: dry ? 'dry-run' : 'live', accounts: users.length,
        success: results.filter(row => row.success && row.dataSource !== 'service-stop').length, failed, tasks: results.length,
        firstSign: results.filter(r => r.isFirstSign).length,
        alreadyComplete: results.filter(r => r.success && !r.skipped && !r.isFirstSign).length,
        cached: results.filter(r => r.dataSource === 'cache').length,
        skipped: results.filter(r => r.skipped).length,
        status: !users.length ? 'configuration-error' : failed ? (results.some(row => row.success && !row.skipped) ? 'partial-failure' : 'failure') : dry ? 'dry-run' : 'success', exitCode };
    const notifyStarted = Date.now();
    log('阶段3 汇总与通知');
    const {text: footer} = await qinglongRandomText({dryRun: dry || serviceStopped || !users.length, timeoutMs: 3000});
    try { summary.notification = await notify(summary, results, dry, footer); }
    catch (_) { summary.notification = '不可用或失败'; log('⚠️ 通知失败，保留业务退出码'); }
    log(`阶段3结束：通知${summary.notification}；耗时${Date.now() - notifyStarted}毫秒`);
    summary.durationMs = Date.now() - started;
    summary.finishedAt = new Date().toISOString();
    log('----------------------------------------');
    log(`账号结果：总数${summary.accounts}，成功${summary.success}，失败${summary.failed}`);
    log(`子任务结果：总数${summary.tasks}，成功${summary.firstSign}，已完成${summary.alreadyComplete}，跳过${summary.skipped}，失败${summary.failed}；缓存${summary.cached}`);
    log(`总耗时：${summary.durationMs}毫秒；完成时间：${summary.finishedAt}；通知：${summary.notification}；最终状态：${summary.status}`);
    qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify(summary));
    qinglongReadableLog(footer);
    process.exitCode = exitCode;
    return summary;
}
if (require.main === module) main().catch(() => { process.exitCode = 1; });
module.exports = { main };
