#!/usr/bin/env node
// name: Discuz k_misign 每日签到
// cron: 19 8 * * *
// qinglong-notification-tasks: 签到
/**
 * Discuz k_misign 签到插件 · 青龙独立维护版
 * 上游：lwhx/daily-checkin-panel · src/sites/misign.js
 * 仓库：https://github.com/lwhx/daily-checkin-panel.git
 * 分支：master · 提交：1ff7daeefbdfa2d444ab5bad989e4ad0ad4d9db5
 * 上游：guoxpeng/daily-checkin-panel · src/sites/misign.js
 * 仓库：https://github.com/guoxpeng/daily-checkin-panel.git
 * 分支：master · 提交：37584baa09f78577e4782654a3d2c5e6cdef80b6
 * Upstream attribution: guoxpeng/daily-checkin-panel contributors.
 * Input source contains no separate copyright notice; original attribution retained above.
 * 授权：MIT
 *
 * MIT License
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in all
 * copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
 * SOFTWARE.
 *
 * 浏览器登录目标论坛，必要时先完成人机验证。在 F12 网络面板打开本站
 * plugin.php?id=k_misign:sign 请求，复制请求头 Cookie 的值；地址填论坛安装首页。
 * MISIGN_ACCOUNT 每行填「论坛地址|完整 Cookie」，仅拆第一个竖线。
 * MISIGN_ACCOUNTS 也接受该简写或单行 JSON（base_url、cookie、可选 user_agent）。
 * 无协议补 HTTPS；旧 MISIGN_ACCOUNT 兼容显式 HTTP，勿在不受信任网络使用。
 * MISIGN_USER_AGENT 可设全局浏览器标识，账号 JSON 的 user_agent 优先。
 * MISIGN_TIMEOUT_MS 可指定 1000～60000 毫秒；旧入口默认 20000，兼容入口默认 15000。
 * MISIGN_DRY_RUN=1 完全断网预演。QINGLONG_NOTIFY 控制正式汇总投递。
 * 已发布调度每天 08:19；合并来源原调度每天 09:46，输入文件旧示例为 08:15。
 */
'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "Discuz k_misign 每日签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["MISIGN_DRY_RUN"] || ''));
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

const http = require('http');
const https = require('https');
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const { execFile } = require('child_process');
const { TextDecoder } = require('util');

const TITLE = 'Discuz k_misign 每日签到';
const TASK_NAME = '签到';
const CATALOG_ID = 'a4947a6ba0940e49';
const INCOMING_ID = '08bb0c214d8ab765';
const DEFAULT_UA =
  'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36';
const PROFILES = {
  MISIGN_ACCOUNT: { timeout: 20000, bytes: 1024 * 1024, redirects: 5 },
  MISIGN_ACCOUNTS: { timeout: 15000, bytes: 2 * 1024 * 1024, redirects: 3 },
};
const REDIRECTS = new Set([301, 302, 303, 307, 308]);
const COUNTS = ['success', 'already_complete', 'skipped', 'failed'];
const ICONS = { success: '✅', already_complete: '☑️', skipped: '⏭️', failed: '❌' };
const env = process.env;
const enabled = (value) => /^(1|true|yes|on)$/i.test(value || '');
const disabled = (value) => /^(0|false|no|off)$/i.test(value || '');
const log = (message) => qinglongReadableLog(`[${new Date().toTimeString().slice(0, 8)}] ${message}`);

class TaskError extends Error {}
function fail(message) {
  throw new TaskError(message);
}

function errorText(error) {
  return error instanceof TaskError ? error.message : '执行异常，未确认签到成功';
}

function decodeEntities(value) {
  return String(value || '').replace(/&(#x[0-9a-f]+|#\d+|amp|quot|apos|lt|gt|nbsp);/gi, (entity, name) => {
    const named = { amp: '&', quot: '"', apos: "'", lt: '<', gt: '>', nbsp: ' ' };
    name = name.toLowerCase();
    if (Object.hasOwn(named, name)) return named[name];
    const code = name.startsWith('#x') ? parseInt(name.slice(2), 16) : Number(name.slice(1));
    return code > 0 && code <= 0x10ffff ? String.fromCodePoint(code) : '';
  });
}

function markup(html) {
  return html.replace(/<!--[\s\S]*?-->|<(script|style|template)\b[^>]*>[\s\S]*?<\/\1\s*>/gi, '');
}

function visibleText(html) {
  return decodeEntities(markup(html).replace(/<[^>]*>/g, '')).trim();
}

function attributes(tag) {
  const fields = Object.create(null);
  const body = tag.replace(/^<[\w:-]+\b/, '');
  for (const match of body.matchAll(/([^\s"'<>/=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'<>\x60]+)))?/g)) {
    const key = match[1].toLowerCase();
    if (!(key in fields)) fields[key] = decodeEntities(match[2] ?? match[3] ?? match[4] ?? '');
  }
  return fields;
}

function selectTags(html, tag) {
  return [...html.matchAll(new RegExp(`<${tag}(?=[\\s/>])(?:[^>"']|"[^"]*"|'[^']*')*>`, 'gi'))]
    .map((match) => attributes(match[0]));
}

function normBase(raw, httpsOnly = false) {
  if (typeof raw !== 'string' || !raw.trim()) fail('论坛地址未配置');
  let value = raw.trim().replace(/\/+$/, '');
  if (!/^[a-z][a-z\d+.-]*:\/\//i.test(value)) value = 'https://' + value;
  let url;
  try {
    url = new URL(value);
  } catch {
    fail('论坛地址无效');
  }
  if (url.username || url.password || !/^https?:$/.test(url.protocol)) {
    fail('论坛地址须为不含内嵌凭据的 HTTP 或 HTTPS 站点首页');
  }
  if (httpsOnly && (url.protocol !== 'https:' || /[?#]/.test(value))) {
    fail('MISIGN_ACCOUNTS 须使用不含查询和片段的 HTTPS 站点首页');
  }
  return url.origin + url.pathname.replace(/\/+$/, '');
}

function cookieLooksValid(cookie) {
  return !!cookie && !/[\x00-\x1f\x7f]/.test(cookie) && /^[^=;\s]+=\S/.test(cookie);
}

function readFields(line, jsonAllowed) {
  if (jsonAllowed && line.startsWith('{')) {
    let fields;
    try {
      fields = JSON.parse(line);
    } catch {
      fail('账号 JSON 无效，请检查字段和引号');
    }
    if (!fields || Array.isArray(fields) || typeof fields !== 'object') fail('账号须填写 JSON 对象');
    return fields;
  }
  const pipe = line.indexOf('|');
  if (pipe < 1 || pipe === line.length - 1) fail('账号须填写「论坛地址|Cookie」，兼容入口也支持单行 JSON');
  return { base_url: line.slice(0, pipe), cookie: line.slice(pipe + 1) };
}

function accountLines(raw) {
  return String(raw || '').split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
}

// 保留维护版已导出的简写账号解析接口。
function parseAccounts(raw) {
  return accountLines(raw).map((line, index) => {
    const account = { index: index + 1, base: '', cookie: '', configurationError: 'format' };
    try {
      const fields = readFields(line, false);
      account.cookie = fields.cookie.trim();
      account.configurationError = 'base';
      account.base = normBase(fields.base_url);
      account.configurationError = null;
    } catch {
      // 兼容原接口，逐行返回配置错误。
    }
    return account;
  });
}

function protectSecret(value, secrets) {
  if (typeof value === 'string' && value) secrets.add(value);
}

function redactBusinessText(value, secrets, publicUid = false) {
  const text = String(value || '').trim();
  if (!text || /[\x00-\x1f\x7f\u2028\u2029]/.test(text)) return '';
  if (!publicUid && /(?:\+?86[ -]?)?1[3-9]\d{9}/.test(text)) return '';
  if (/(?:cookie|token|session(?:id)?|formhash|authorization|password|(?:device|machine)[_-]?id|imei|(?:signature|sign))\s*[:=：]/i.test(text)) return '';
  for (const secret of secrets) {
    if (text === secret || (secret.length >= 4 && text.includes(secret))) return '';
  }
  return text;
}

function configuredAccounts(timeout, secrets) {
  const accounts = [];
  const knownSessions = new Map();
  for (const source of Object.keys(PROFILES)) {
    const incoming = source === 'MISIGN_ACCOUNTS';
    for (const line of accountLines(env[source])) {
      const account = { index: accounts.length + 1, sources: new Set([source]) };
      try {
        const fields = readFields(line, incoming);
        const cookie = typeof fields.cookie === 'string' ? fields.cookie.trim() : '';
        protectSecret(cookie, secrets);
        for (const part of cookie.split(';')) {
          const equals = part.indexOf('=');
          if (equals >= 0) protectSecret(part.slice(equals + 1).trim().replace(/^"(.*)"$/, '$1'), secrets);
        }
        const validCookie = incoming
          ? cookie.includes('=') && !/[\x00-\x1f\x7f]/.test(cookie)
          : cookieLooksValid(cookie);
        if (!validCookie) fail('Cookie 格式无效，请复制浏览器请求头的完整值');
        const base = new URL(normBase(fields.base_url, incoming) + '/');
        const ua = (incoming ? fields.user_agent || env.MISIGN_USER_AGENT : env.MISIGN_USER_AGENT?.trim()) || DEFAULT_UA;
        const invalidUa = incoming ? /[^\x20-\x7e]/ : /[^\t\x20-\x7e\x80-\xff]/;
        if (typeof ua !== 'string' || invalidUa.test(ua)) fail('User-Agent 须为有效的单行请求头值');
        const key = JSON.stringify([base.href, cookie]);
        const existing = knownSessions.get(key);
        if (existing) {
          existing.sources.add(source);
          continue;
        }
        const profile = PROFILES[source];
        Object.assign(account, { cookie, ua, base, incoming, profile, timeout: timeout ?? profile.timeout });
        account.sign = new URL('plugin.php?id=k_misign:sign', base);
        knownSessions.set(key, account);
      } catch (error) {
        account.configurationError = errorText(error);
      }
      accounts.push(account);
    }
  }
  return accounts;
}

function looksLikeLoginPage(html) {
  const page = markup(html);
  const login = selectTags(page, 'form').some(({ id, action }) =>
    /^loginform/i.test(id || '') || isLoginLink(action)
  ) || (/<input\b[^>]*name=["']?password\b/i.test(page) && /<input\b[^>]*name=["']?username\b/i.test(page));
  return login && !/action=logout|退出登录/i.test(page);
}

function isLoginLink(href) {
  return /(?:[?&]mod=logging\b|[?&]action=login\b)/i.test(href || '');
}

function ensureAccess(html) {
  if (/cf-chl-|challenge-platform|cf-turnstile|Please enable JavaScript and refresh the page/i.test(html)) {
    fail('站点要求人机验证，请在浏览器完成后重新获取 Cookie');
  }
  if (looksLikeLoginPage(html)) fail('登录已失效，请在浏览器登录后重新获取 Cookie');
}

function alreadySigned(html) {
  return visibleText(html).includes('您的签到排名');
}

function extractSignHref(html) {
  const links = selectTags(markup(html), 'a');
  return (links.find(({ id }) => /^jd_sign$/i.test(id || '')) ||
    links.find(({ href }) => /k_misign/i.test(href || '')))?.href || '';
}

function extractReward(html) {
  const input = selectTags(markup(html), 'input').find(({ id }) => id === 'lxreward');
  return String(input?.value || '').trim();
}

function extractIdentity(html, secrets) {
  const page = markup(html);
  const userArea = page.match(/<div\b[^>]*\bid\s*=\s*["']um["'][^>]*>([\s\S]*?)<\/div>/i);
  const userAnchor = userArea?.[1].match(/<strong\b[^>]*>\s*<a\b([^>]*)>([\s\S]*?)<\/a>/i);
  const href = userAnchor ? attributes('<a ' + userAnchor[1] + '>').href : '';
  const space = /[?&]mod=space\b/i.test(href || '');
  const uid = space ? href.match(/[?&]uid=(\d+)(?=[&#]|$)/)?.[1] : '';
  const candidates = [
    space ? userAnchor[2] : '',
    page.match(/<strong\b[^>]*class=["'][^"']*\bvwmy\b[^"']*["'][^>]*>\s*<a\b[^>]*>([\s\S]*?)<\/a>/i)?.[1],
    page.match(/title=["']访问我的空间["'][^>]*>([\s\S]*?)<\/a>/i)?.[1],
    page.match(/欢迎您[，,:：\s]*<[^>]+>([^<]{1,40})</i)?.[1],
  ];
  const nickname = candidates.map((value) => redactBusinessText(visibleText(value || ''), secrets))
    .find((value) => value && value.length <= 100);
  return { nickname, uid: redactBusinessText(uid, secrets, true) };
}

function safeUrl(url, account, allowWrite) {
  if (url.origin !== account.base.origin || url.username || url.password || url.hash) {
    fail('拒绝非同源或含内嵌凭据的签到地址，未向该地址发送 Cookie');
  }
  if (isLoginLink(url.search)) fail('登录已失效，请重新获取 Cookie');
  if (url.pathname !== account.sign.pathname || url.searchParams.get('id') !== 'k_misign:sign') {
    fail('拒绝非 k_misign 签到端点');
  }
  const keys = [...url.searchParams.keys()].map((key) => key.toLowerCase());
  if (url.search.includes(';') || new Set(keys).size !== keys.length || keys.some((key) => !/^[a-z\d_]+$/.test(key))) {
    fail('拒绝含重复或无效参数的签到地址');
  }
  const operation = url.searchParams.get('operation');
  if (keys.includes('action') || (keys.includes('operation') && (!allowWrite || operation !== 'qiandao'))) {
    fail('拒绝非当前阶段允许的签到操作');
  }
  return url;
}

function resolveSignLink(href, account) {
  if (typeof href !== 'string' || !href.trim()) fail('签到链接为空');
  let url;
  try {
    url = new URL(href, account.sign);
    // 有些子目录安装的模板仍生成 /plugin.php，按旧入口规则在安装目录内解析。
    if (/^\/plugin\.php\?/i.test(href) && url.pathname !== account.sign.pathname) {
      url = new URL(href.slice(1), account.base);
    }
  } catch {
    fail('签到链接无效');
  }
  return safeUrl(url, account, true);
}

function findSignLink(html, account) {
  const links = selectTags(markup(html), 'a');
  const jd = links.find(({ id }) => /^jd_sign$/i.test(id || ''));
  if (jd) return resolveSignLink(jd.href, account);
  let legacyLink;
  for (const { href } of links) {
    if (!/k_misign/i.test(href || '')) continue;
    try {
      const url = resolveSignLink(href, account);
      if (url.searchParams.get('operation') === 'qiandao') return url;
      if (!account.incoming && !legacyLink) legacyLink = url;
    } catch (error) {
      if (!(error instanceof TaskError)) throw error;
    }
  }
  if (legacyLink) return legacyLink;
  fail('未找到有效签到按钮，请确认插件类型或页面是否改版');
}

function request(url, account, signal) {
  const client = url.protocol === 'https:' ? https : http;
  const headers = {
    'User-Agent': account.ua,
    Accept: account.incoming ? 'text/html' : 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    Cookie: account.cookie,
    Referer: account.incoming ? account.base.href : account.base.origin + '/',
  };
  if (!account.incoming) headers['Accept-Language'] = 'zh-CN,zh;q=0.9';
  return new Promise((resolve, reject) => {
    const req = client.get(url, { headers, signal, agent: false }, resolve);
    req.once('error', reject);
  });
}

const decompressors = {
  gzip: zlib.gunzip,
  deflate: zlib.inflate,
  br: zlib.brotliDecompress,
};

async function readPage(response, maxBytes) {
  const chunks = [];
  let size = 0;
  for await (const chunk of response) {
    size += chunk.length;
    if (size > maxBytes) fail('响应超过大小限制，未确认签到成功');
    chunks.push(chunk);
  }
  let data = Buffer.concat(chunks, size);
  const encoding = String(response.headers['content-encoding'] || '').trim().toLowerCase();
  if (encoding && encoding !== 'identity') {
    if (!Object.hasOwn(decompressors, encoding)) fail('响应压缩格式不受支持');
    data = await new Promise((resolve, reject) => {
      decompressors[encoding](data, { maxOutputLength: maxBytes }, (error, result) => {
        if (error) reject(new TaskError(error.code === 'ERR_BUFFER_TOO_LARGE'
          ? '响应超过大小限制，未确认签到成功'
          : '无法读取压缩响应，未确认签到成功'));
        else resolve(result);
      });
    });
  }
  const charsetPattern = /charset\s*=\s*["']?([\w-]+)/i;
  const meta = data.subarray(0, 4096).toString('ascii').match(/<meta\b[^>]*charset\s*=[^>]*>/i)?.[0];
  const charset = String(response.headers['content-type'] || '').match(charsetPattern)?.[1] ||
    meta?.match(charsetPattern)?.[1] || 'utf-8';
  try {
    return new TextDecoder(charset).decode(data);
  } catch {
    fail('响应字符编码不受支持');
  }
}

async function getPage(url, account, allowWrite, dryRun, secrets) {
  if (dryRun) fail('断网预演禁止发送请求');
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), account.timeout);
  try {
    let current = url;
    for (let redirect = 0; redirect <= account.profile.redirects; redirect++) {
      safeUrl(current, account, allowWrite);
      for (const [name, value] of current.searchParams) {
        if (/(?:hash|token|session|sig|auth|password|secret|device|key)/i.test(name)) {
          protectSecret(value, secrets);
        }
      }
      const response = await request(current, account, controller.signal);
      const status = response.statusCode;
      if (REDIRECTS.has(status)) {
        response.destroy();
        const location = response.headers.location;
        if (!location) fail('站点重定向缺少目标地址');
        if (redirect === account.profile.redirects) fail('重定向次数超过限制');
        let next;
        try {
          next = new URL(location, current);
        } catch {
          fail('重定向地址无效');
        }
        current = next;
        continue;
      }
      const html = await readPage(response, account.profile.bytes);
      if (controller.signal.aborted) fail('请求超时，结果未知，请稍后复核');
      ensureAccess(html);
      if (status === 401 || status === 403) fail(`站点拒绝访问（HTTP ${status}），请检查登录状态及人机验证`);
      if (status < 200 || status >= 300) fail(`HTTP ${status}，未确认签到成功`);
      if (!html.trim()) fail('站点返回空页面，未确认签到成功');
      return html;
    }
  } catch (error) {
    if (error instanceof TaskError) throw error;
    if (controller.signal.aborted) fail('请求超时，结果未知，请稍后复核');
    fail('网络请求或响应读取失败，未确认签到成功');
  } finally {
    clearTimeout(timer);
  }
}

async function runAccount(account, dryRun, secrets, settingsError) {
  const label = `账号 ${account.index}`;
  const started = Date.now();
  const stages = ['读取签到状态', '提交签到', '核验签到与奖励'];
  let stageNumber = 0;
  let previousIdentity = {};

  async function stage(name, action) {
    const number = ++stageNumber;
    const begin = Date.now();
    log(`${label} | 阶段 ${number}/3 ${name} 开始`);
    try {
      const result = await action();
      log(`${label} | 阶段 ${number}/3 ${name} 完成 | 耗时 ${Date.now() - begin}ms`);
      return result;
    } catch (error) {
      log(`${label} | 阶段 ${number}/3 ${name} 失败 | 耗时 ${Date.now() - begin}ms`);
      throw error;
    }
  }

  function skipStage(reason) {
    const name = stages[stageNumber++];
    log(`${label} | 阶段 ${stageNumber}/3 ${name} ⏭️ ${reason} | 耗时 0ms`);
  }

  function showIdentity(html) {
    const identity = extractIdentity(html, secrets);
    if (identity.nickname && identity.nickname !== previousIdentity.nickname) {
      log(`${label} | 官方身份：${identity.nickname}`);
    }
    if (identity.uid && identity.uid !== previousIdentity.uid) {
      log(`${label} | 公开 UID：${identity.uid}`);
    }
    previousIdentity = {
      nickname: identity.nickname || previousIdentity.nickname,
      uid: identity.uid || previousIdentity.uid,
    };
  }

  let state;
  let message;
  let reward;
  let configurationError = false;
  try {
    const page = await stage(dryRun ? '配置检查' : stages[0], async () => {
      if (settingsError || account.configurationError) {
        configurationError = true;
        fail(settingsError || account.configurationError);
      }
      safeUrl(account.sign, account, false);
      if (dryRun) return null;
      const html = await getPage(account.sign, account, false, dryRun, secrets);
      showIdentity(html);
      log(`${label} | ${alreadySigned(html) ? '检测到今日签到排名' : '尚未检测到今日签到排名'}`);
      return html;
    });
    if (dryRun) {
      skipStage('断网预演');
      skipStage('断网预演');
      state = 'skipped';
      message = 'DRY_RUN_OK：论坛地址与 Cookie 格式通过，未请求网络，未验证真实业务';
    } else if (alreadySigned(page)) {
      skipStage('今日已签到，无需重复');
      reward = await stage(stages[2], () => redactBusinessText(extractReward(page), secrets));
      state = 'already_complete';
      message = '今日已签到，无需重复';
    } else {
      await stage(stages[1], async () => {
        const link = findSignLink(page, account);
        await getPage(link, account, true, dryRun, secrets);
        log(`${label} | 签到请求已返回，等待核验`);
      });
      reward = await stage(stages[2], async () => {
        const html = await getPage(account.sign, account, false, dryRun, secrets);
        showIdentity(html);
        if (!alreadySigned(html)) fail('签到失败：确认页未显示您的签到排名');
        return redactBusinessText(extractReward(html), secrets);
      });
      state = 'success';
      message = '签到成功';
    }
  } catch (error) {
    while (stageNumber < stages.length) skipStage('前置阶段失败');
    state = 'failed';
    message = errorText(error);
  }

  log(`${label} | ${ICONS[state]} ${message}${reward ? ` · 奖励：${reward}` : ''}`);
  log(`${label} 统计：总任务 1 | 成功 ${+(state === 'success')} | 已完成 ${+(state === 'already_complete')} | 跳过 ${+(state === 'skipped')} | 失败 ${+(state === 'failed')} | 耗时 ${Date.now() - started}ms`);
  return { account, state, message, reward, configurationError };
}

function selectedSources() {
  const names = Object.keys(PROFILES);
  if (disabled(env.QINGLONG_NOTIFY)) return [];
  if (enabled(env.QINGLONG_NOTIFY)) return names;
  if (env.QINGLONG_NOTIFY_SCRIPTS === undefined) return ['MISIGN_ACCOUNT'];
  const selectors = env.QINGLONG_NOTIFY_SCRIPTS.split(/[,;\s]+/).filter(Boolean);
  const shared = ['misign.js', 'candidate.js', 'scripts/misign.js', path.basename(__filename)];
  const identities = {
    MISIGN_ACCOUNT: [CATALOG_ID, ...shared],
    MISIGN_ACCOUNTS: [
      INCOMING_ID, ...shared, 'src/sites/misign.js', 'scripts/guoxpeng_daily_checkin_panel_sites.js',
      'guoxpeng_daily_checkin_panel_sites.js', path.relative(process.cwd(), __filename).split(path.sep).join('/'),
    ],
  };
  return names.filter((source) => selectors.some((selector) => {
    const regex = new RegExp('^' + selector.replace(/[.+^${}()|[\]\\]/g, '\\$&')
      .replace(/\*/g, '.*').replace(/\?/g, '.') + '$', 'i');
    return identities[source].some((identity) => regex.test(identity));
  }));
}

async function sendNotify(body, dryRun) {
  if (dryRun) {
    log('通知预览（断网）\n' + body);
    return '通知预演已跳过真实投递（断网）';
  }

  const api = globalThis.QLAPI;
  if (typeof api?.systemNotify === 'function') {
    let timer;
    try {
      const result = await Promise.race([
        Promise.resolve().then(() => api.systemNotify({ title: TITLE, content: body })),
        new Promise((resolve) => { timer = setTimeout(() => resolve(false), 10000); }),
      ]);
      return result === false || result?.success === false || result?.ok === false
        ? '通知失败（保留业务退出码）' : '通知已发送';
    } finally {
      clearTimeout(timer);
    }
  }

  const dirs = [env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  const findHelper = (name) => dirs.map((dir) => path.resolve(dir, name)).find((file) => fs.existsSync(file));
  const jsFile = findHelper('sendNotify.js');
  const pyFile = jsFile ? null : findHelper('notify.py');
  if (!jsFile && !pyFile) return '通知不可用（未找到青龙通知模块）';
  const safeEnv = Object.fromEntries(Object.entries(env).filter(([key]) => !key.startsWith('MISIGN_')));
  const js = `
    Promise.resolve()
      .then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3]))
      .then(result => { if (result === false) process.exitCode = 1; })
      .catch(() => { process.exitCode = 1; });
  `;
  const python = `
import importlib.util, sys
spec = importlib.util.spec_from_file_location('ql_notify', sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
send = getattr(mod, 'send', None) or getattr(mod, 'notify', None)
if not callable(send) or send(sys.argv[2], sys.argv[3]) is False:
    sys.exit(1)
`;
  return new Promise((resolve) => {
    execFile(
      jsFile ? process.execPath : 'python3',
      [jsFile ? '-e' : '-c', jsFile ? js : python, jsFile || pyFile, TITLE, body],
      { env: safeEnv, timeout: 10000, killSignal: 'SIGKILL', maxBuffer: 65536 },
      (error) => resolve(error ? '通知失败（保留业务退出码）' : '通知已发送')
    );
  });
}

function taskCounts(results) {
  const counts = Object.fromEntries(COUNTS.map((key) => [key, 0]));
  for (const result of results) counts[result.state]++;
  return counts;
}

function formatCounts(counts) {
  return `成功 ${counts.success}，已完成 ${counts.already_complete}，跳过 ${counts.skipped}，失败 ${counts.failed}`;
}

function runStatus(results, counts, dryRun, configurationError) {
  if (configurationError || (results.length && results.every((result) => result.configurationError))) {
    return 'configuration-error';
  }
  if (counts.failed) return counts.failed === results.length ? 'failure' : 'partial-failure';
  return dryRun ? 'dry-run' : 'success';
}

function formatSummary(results, counts, status, dryRun, configurationError) {
  return [
    `账号总数 ${results.length}，${formatCounts(counts)}`,
    `${TASK_NAME}：${formatCounts(counts)}`,
    ...results.map(({ account, state, message, reward }) =>
      `账号 ${account.index} ${ICONS[state]} ${message}${reward ? ' · 奖励：' + reward : ''}`),
    ...(configurationError ? [configurationError] : []),
    `模式：${dryRun ? '断网预演' : '正式执行'} | 状态：${status}`,
  ].join('\n');
}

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

async function main() {
  const start = Date.now();
  const dryRun = enabled(env.MISIGN_DRY_RUN);
  const timeout = env.MISIGN_TIMEOUT_MS === undefined ? undefined : Number(env.MISIGN_TIMEOUT_MS);
  const settingsError = timeout !== undefined && (!Number.isInteger(timeout) || timeout < 1000 || timeout > 60000)
    ? 'MISIGN_TIMEOUT_MS 必须为 1000～60000 的整数'
    : '';
  const secrets = new Set();
  log(`========== ${TITLE} ==========`);
  log(`🕒 开始时间：${new Date(start).toISOString()} | 模式：${dryRun ? '断网预演' : '正式执行'}`);
  let accounts = [];
  const results = [];
  let configurationError = '';
  let executorFailed = false;
  try {
    accounts = configuredAccounts(timeout, secrets);
    log(`账号数：${accounts.length}`);
    if (!accounts.length) {
      configurationError = '未配置 MISIGN_ACCOUNT 或 MISIGN_ACCOUNTS 的非空账号行';
      log(`❌ 配置错误：${configurationError}`);
    }
    for (const account of accounts) {
      results.push(await runAccount(account, dryRun, secrets, settingsError));
    }
  } catch {
    executorFailed = true;
    for (const account of accounts.slice(results.length)) {
      results.push({ account, state: 'failed', message: '执行器异常，未确认签到成功' });
    }
    log('❌ 执行器异常，未确认签到成功');
  }

  const counts = taskCounts(results);
  const status = executorFailed ? 'failure' : runStatus(results, counts, dryRun, configurationError);
  const body = formatSummary(results, counts, status, dryRun, configurationError);
  const {text: footer} = await qinglongRandomText({dryRun: dryRun || Boolean(configurationError), timeoutMs: 3000});
  let notification = '已关闭';
  const notifyStarted = Date.now();
  log('汇总阶段：脱敏总结通知');
  try {
    const sources = new Set(selectedSources());
    const notifiedResults = results.filter(({ account }) => [...account.sources].some((source) => sources.has(source)));
    const missingConfigSource = env.MISIGN_ACCOUNT === undefined && env.MISIGN_ACCOUNTS !== undefined
      ? 'MISIGN_ACCOUNTS' : 'MISIGN_ACCOUNT';
    if (notifiedResults.length || (!results.length && sources.has(missingConfigSource))) {
      const notifiedCounts = taskCounts(notifiedResults);
      const notificationBody = notifiedResults.length === results.length ? body
        : formatSummary(notifiedResults, notifiedCounts,
          runStatus(notifiedResults, notifiedCounts, dryRun, ''), dryRun, '');
      notification = await sendNotify(notificationBody + '\n' + footer, dryRun);
    }
  } catch {
    notification = '通知失败（保留业务退出码）';
  }
  log(`汇总阶段完成：${notification} | 耗时 ${Date.now() - notifyStarted}ms`);
  const finishedAt = new Date().toISOString();
  const durationMs = Date.now() - start;
  log('----------------------------------------');
  for (const line of body.split('\n')) log(line);
  log(`子任务统计：总数 ${results.length} | ${formatCounts(counts)}`);
  log(`总耗时：${durationMs}ms | 完成时间：${finishedAt} | 通知状态：${notification} | 最终状态：${status}`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify({
    task: TITLE,
    catalogId: CATALOG_ID,
    mode: dryRun ? 'dry-run' : 'live',
    accounts: accounts.length,
    successfulAccounts: counts.success + counts.already_complete,
    failedAccounts: counts.failed,
    success: counts.success + counts.already_complete,
    failed: counts.failed,
    alreadyComplete: counts.already_complete,
    skipped: counts.skipped,
    tasks: {
      total: results.length, success: counts.success, alreadyComplete: counts.already_complete,
      skipped: counts.skipped, failure: counts.failed, failed: counts.failed,
    },
    task_details: { [TASK_NAME]: counts },
    results: results.map(({ account, state, message, reward }) => ({
      account: account.index,
      status: state === 'skipped' ? 'dry-run' : state === 'failed' ? 'failure' : 'success',
      outcome: state,
      message,
      ...(reward ? { reward } : {}),
    })),
    status,
    notification,
    durationMs,
    elapsedMs: durationMs,
    finishedAt,
  }));
  process.exitCode = /^(success|dry-run)$/.test(status) ? 0 : 1;
  qinglongReadableLog(footer);
}

if (require.main === module) main();

module.exports = { parseAccounts, cookieLooksValid, alreadySigned, extractSignHref, extractReward, looksLikeLoginPage, normBase };
