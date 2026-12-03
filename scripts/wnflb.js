#!/usr/bin/env node
// name: 万能福利吧每日签到
// cron: 0 45 11 * * *
// SPDX-License-Identifier: MIT
// 上游来源：ql_sign_script : https://github.com/unitaryhighs/ql_sign_script
// 原脚本名称：万能福利吧（sign/wnflb.js）

'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "万能福利吧每日签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["WNFLB_DRY_RUN"] || ''));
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

const fs = require('fs');
const path = require('path');
const https = require('https');

const TASK_NAME = '万能福利吧签到';
const CATALOG_ID = '0958709b5f55078a';
const COOKIE_ENV = 'WNFLB_COOKIE_LIST';
const DRY_RUN_ENV = 'WNFLB_DRY_RUN';
const LIST_URL = 'https://www.wnflb2023.com/plugin.php?id=fx_checkin:list';
const CHECKIN_URL = 'https://www.wnflb2023.com/plugin.php?id=fx_checkin%3Acheckin&infloat=yes&handlekey=fx_checkin&inajax=1&ajaxtarget=fwin_content_fx_checkin';
const ALLOWED_HOST = 'www.wnflb2023.com';
const REQUEST_TIMEOUT_MS = 12_000;
const NOTIFY_TIMEOUT_MS = 15_000;
const MAX_RESPONSE_BYTES = 1024 * 1024;
const TRUE_VALUES = new Set(['1', 'true', 'yes', 'on']);
const FALSE_VALUES = new Set(['0', 'false', 'no', 'off']);
const SCRIPT_SELECTORS = [CATALOG_ID, 'wnflb.js', 'candidate.js', 'output/candidate.js'];

function nowText() {
  return new Date().toLocaleString('zh-CN', { hour12: false, timeZone: 'Asia/Shanghai' });
}

function timeText() {
  return new Date().toLocaleTimeString('zh-CN', { hour12: false, timeZone: 'Asia/Shanghai' });
}

function log(message) {
  qinglongReadableLog(`[${timeText()}] ${message}`);
}

function elapsed(startedAt) {
  return `${((Date.now() - startedAt) / 1000).toFixed(2)} 秒`;
}

function isEnabled(value) {
  return TRUE_VALUES.has(String(value || '').trim().toLowerCase());
}

function parseAccounts(raw) {
  return String(raw || '')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
}

function validateCookie(cookie) {
  if (!cookie || !cookie.includes('=')) {
    throw new Error(`配置项 ${COOKIE_ENV} 中有账号不是有效的 Cookie 格式`);
  }
  if (/\r|\n/.test(cookie)) {
    throw new Error('单个账号 Cookie 不能包含换行符');
  }
}

function decodeEntities(text) {
  return String(text || '')
    .replace(/&nbsp;/gi, ' ')
    .replace(/&amp;/gi, '&')
    .replace(/&lt;/gi, '<')
    .replace(/&gt;/gi, '>')
    .replace(/&quot;/gi, '"')
    .replace(/&#39;|&apos;/gi, "'")
    .replace(/&#(\d+);/g, (_, code) => String.fromCodePoint(Number(code)));
}

function cleanText(text, maxLength = 120) {
  return decodeEntities(text).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim().slice(0, maxLength);
}

function visibleIdentity(identity) {
  const cleaned = cleanText(identity, 80);
  if (!cleaned) return '';
  if (/^(?:\+?86[- ]?)?1\d{10}$/.test(cleaned.replace(/[- ]/g, ''))) {
    return '已获取（疑似手机号，按安全规则隐藏）';
  }
  return cleaned;
}

function matchFirst(html, patterns) {
  for (const pattern of patterns) {
    const matched = pattern.exec(html);
    if (matched && matched[1]) return cleanText(matched[1]);
  }
  return '';
}

function parsePage(html) {
  const formhash = matchFirst(html, [
    /(?:[?&]|\b)formhash=["']?([a-f0-9]{8})(?:[&"'\s<]|$)/i,
    /name=["']formhash["'][^>]*value=["']([a-f0-9]{8})["']/i,
  ]);
  const points = matchFirst(html, [
    /showmenu["'][^>]*>\s*积分\s*[:：]\s*([^<]+)<\/a>/i,
    /积分\s*[:：]\s*<[^>]*>\s*([^<]+)</i,
  ]);
  const totalDays = matchFirst(html, [/累计签到\s*[:：]\s*<i[^>]*>\s*([^<]+)<\/i>\s*天/i]);
  const continuousDays = matchFirst(html, [/已连续签到\s*[:：]\s*<i[^>]*>\s*([^<]+)<\/i>\s*天/i]);
  const identity = matchFirst(html, [
    /class=["'][^"']*vwmy[^"']*["'][^>]*>\s*<a[^>]*>([^<]+)<\/a>/i,
    /title=["']访问我的空间["'][^>]*>([^<]+)<\/a>/i,
  ]);
  return { formhash, points, totalDays, continuousDays, identity: visibleIdentity(identity) };
}

function decodeBody(buffer, contentType) {
  const charsetMatch = /charset\s*=\s*([\w-]+)/i.exec(contentType || '');
  const requested = charsetMatch ? charsetMatch[1].toLowerCase() : 'utf-8';
  const charset = requested === 'gb2312' ? 'gb18030' : requested;
  try {
    return new TextDecoder(charset).decode(buffer);
  } catch {
    return buffer.toString('utf8');
  }
}

function safeNetworkError(error) {
  const message = error && typeof error.message === 'string' ? error.message : '';
  const safeMessages = [
    '响应内容超过安全上限',
    '请求超时',
    '请求地址无效',
    '已阻止向非预期站点发送账号凭据',
    '重定向次数过多',
    '未取得 formhash，Cookie 可能已失效',
    '签到接口明确拒绝请求',
    '签到接口未返回可确认的成功状态',
    '签到页未返回累计或连续签到天数，无法验证结果',
    '签到页未返回当前积分，无法验证结果',
    '单个账号 Cookie 不能包含换行符',
  ];
  if (safeMessages.includes(message) || message.startsWith(`配置项 ${COOKIE_ENV} `)) return message;
  if (/^请求返回 HTTP \d{3}$/.test(message)) return message;
  const code = error && typeof error.code === 'string' ? error.code : 'NETWORK_ERROR';
  return `网络请求失败（${code}）`;
}

function requestGet(url, cookie, redirects = 0) {
  return new Promise((resolve, reject) => {
    let target;
    try {
      target = new URL(url);
    } catch {
      reject(new Error('请求地址无效'));
      return;
    }
    if (target.protocol !== 'https:' || target.hostname !== ALLOWED_HOST) {
      reject(new Error('已阻止向非预期站点发送账号凭据'));
      return;
    }

    const request = https.request(target, {
      method: 'GET',
      headers: {
        Accept: 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Encoding': 'identity',
        'Accept-Language': 'zh-CN,zh;q=0.9',
        Cookie: cookie,
        Referer: 'https://www.wnflb2023.com/',
        'User-Agent': 'Mozilla/5.0 (Qinglong; WNFLB maintained script)',
        'X-Requested-With': 'XMLHttpRequest',
      },
    }, (response) => {
      const statusCode = response.statusCode || 0;
      if ([301, 302, 303, 307, 308].includes(statusCode) && response.headers.location) {
        response.resume();
        if (redirects >= 3) {
          reject(new Error('重定向次数过多'));
          return;
        }
        const redirected = new URL(response.headers.location, target);
        if (redirected.protocol !== 'https:' || redirected.hostname !== ALLOWED_HOST) {
          reject(new Error('已阻止向非预期站点发送账号凭据'));
          return;
        }
        requestGet(redirected.toString(), cookie, redirects + 1).then(resolve, reject);
        return;
      }
      if (statusCode < 200 || statusCode >= 300) {
        response.resume();
        reject(new Error(`请求返回 HTTP ${statusCode}`));
        return;
      }

      const chunks = [];
      let size = 0;
      response.on('data', (chunk) => {
        size += chunk.length;
        if (size > MAX_RESPONSE_BYTES) {
          response.destroy(new Error('响应内容超过安全上限'));
          return;
        }
        chunks.push(chunk);
      });
      response.on('end', () => {
        const body = Buffer.concat(chunks);
        resolve({ body: decodeBody(body, response.headers['content-type']), statusCode });
      });
      response.on('error', reject);
    });

    request.setTimeout(REQUEST_TIMEOUT_MS, () => request.destroy(new Error('请求超时')));
    request.on('error', reject);
    request.end();
  });
}

function classifyCheckin(body) {
  const message = cleanText(body, 500);
  if (/已经?签到|已签到|签到过|无需重复|重复签到|今日已(?:经)?签到/.test(message)) {
    return { ok: true, alreadyComplete: true, detail: '今日已签到' };
  }
  if (/签到成功|恭喜.{0,30}签到|成功.{0,20}(积分|金币)|获得.{0,20}(积分|金币)/.test(message)) {
    return { ok: true, alreadyComplete: false, detail: '签到接口确认成功' };
  }
  if (/请先登录|需要登录|登录后|无权|非法|过期|签到失败|操作失败|错误/.test(message)) {
    return { ok: false, alreadyComplete: false, detail: '签到接口明确拒绝请求' };
  }
  return { ok: false, alreadyComplete: false, detail: '签到接口未返回可确认的成功状态' };
}

async function runStage(accountLabel, number, name, action) {
  const startedAt = Date.now();
  log(`${accountLabel}｜阶段 ${number}：${name}`);
  try {
    const value = await action();
    log(`${accountLabel}｜✅ 阶段 ${number} 完成，耗时 ${elapsed(startedAt)}`);
    return value;
  } catch (error) {
    log(`${accountLabel}｜❌ 阶段 ${number} 失败：${safeNetworkError(error)}，耗时 ${elapsed(startedAt)}`);
    throw error;
  }
}

async function runDryAccount(index, cookie) {
  const label = `账号 ${index + 1}`;
  const startedAt = Date.now();
  const result = { total: 2, success: 0, already: 0, skipped: 0, failed: 0 };
  try {
    await runStage(label, 1, '校验账号配置', async () => {
      validateCookie(cookie);
      result.success += 1;
    });
    await runStage(label, 2, '检查离线执行计划', async () => {
      log(`${label}｜⏭️ dry-run 已验证三步签到流程，不发起网络请求，也不调用通知模块`);
      result.success += 1;
    });
    log(`${label}｜结果：✅ 预演通过`);
    return { ok: true, result, durationMs: Date.now() - startedAt };
  } catch {
    result.failed += 1;
    result.skipped = Math.max(0, result.total - result.success - result.already - result.failed);
    log(`${label}｜结果：❌ 预演失败`);
    return { ok: false, result, durationMs: Date.now() - startedAt };
  }
}

async function runLiveAccount(index, cookie) {
  const label = `账号 ${index + 1}`;
  const startedAt = Date.now();
  const result = { total: 3, success: 0, already: 0, skipped: 0, failed: 0 };
  try {
    validateCookie(cookie);
    const before = await runStage(label, 1, '读取 formhash 与签到前积分', async () => {
      const response = await requestGet(LIST_URL, cookie);
      const parsed = parsePage(response.body);
      if (!parsed.formhash) throw new Error('未取得 formhash，Cookie 可能已失效');
      if (parsed.identity) log(`${label}｜账号身份：${parsed.identity}`);
      log(`${label}｜签到前积分：${parsed.points || '页面未提供'}`);
      result.success += 1;
      return parsed;
    });

    const checkin = await runStage(label, 2, '提交每日签到', async () => {
      const url = `${CHECKIN_URL}&formhash=${encodeURIComponent(before.formhash)}&${encodeURIComponent(before.formhash)}`;
      const response = await requestGet(url, cookie);
      const checked = classifyCheckin(response.body);
      if (!checked.ok) throw new Error(checked.detail);
      if (checked.alreadyComplete) {
        result.already += 1;
        log(`${label}｜☑️ ${checked.detail}`);
      } else {
        result.success += 1;
        log(`${label}｜✅ ${checked.detail}`);
      }
      return checked;
    });

    const after = await runStage(label, 3, '回查签到结果', async () => {
      const response = await requestGet(LIST_URL, cookie);
      const parsed = parsePage(response.body);
      if (!parsed.totalDays && !parsed.continuousDays) {
        throw new Error('签到页未返回累计或连续签到天数，无法验证结果');
      }
      if (!parsed.points) throw new Error('签到页未返回当前积分，无法验证结果');
      log(`${label}｜累计签到：${parsed.totalDays || '页面未提供'} 天`);
      log(`${label}｜连续签到：${parsed.continuousDays || '页面未提供'} 天`);
      log(`${label}｜当前积分：${parsed.points}`);
      result.success += 1;
      return parsed;
    });

    const state = checkin.alreadyComplete ? '☑️ 今日已完成' : '✅ 签到成功';
    log(`${label}｜结果：${state}；积分 ${before.points || '未知'} → ${after.points}`);
    return { ok: true, result, durationMs: Date.now() - startedAt };
  } catch (error) {
    result.failed += 1;
    result.skipped = Math.max(0, result.total - result.success - result.already - result.failed);
    log(`${label}｜结果：❌ ${safeNetworkError(error)}`);
    return { ok: false, result, durationMs: Date.now() - startedAt };
  }
}

function wildcardMatches(pattern, value) {
  const escaped = pattern.replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*');
  return new RegExp(`^${escaped}$`, 'i').test(value);
}

function notificationRequested() {
  const globalValue = String(process.env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase();
  if (FALSE_VALUES.has(globalValue)) return false;
  const hasSelection = Object.prototype.hasOwnProperty.call(process.env, 'QINGLONG_NOTIFY_SCRIPTS');
  if (hasSelection) {
    const raw = String(process.env.QINGLONG_NOTIFY_SCRIPTS || '');
    if (!raw.trim()) return false;
    const selectors = raw.split(/[,;\s]+/).filter(Boolean);
    return selectors.some((selector) => selector === '*' || SCRIPT_SELECTORS.some((item) => wildcardMatches(selector, item)));
  }
  return TRUE_VALUES.has(globalValue);
}

function notifierCandidates() {
  const candidates = [];
  if (process.env.QINGLONG_NOTIFY_DIR) {
    candidates.push(path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'));
  }
  candidates.push('/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js');
  return [...new Set(candidates)];
}

async function sendNotification(body, dryRun) {
  if (dryRun) return 'skipped-dry-run-offline';
  if (!notificationRequested()) return 'disabled';
  for (const candidate of notifierCandidates()) {
    if (!fs.existsSync(candidate)) continue;
    try {
      const loaded = require(candidate);
      const sender = typeof loaded === 'function'
        ? loaded
        : loaded.sendNotify || loaded.default?.sendNotify || loaded.default;
      if (typeof sender !== 'function') continue;
      let timer;
      try {
        await Promise.race([
          Promise.resolve().then(() => sender(TASK_NAME, body)),
          new Promise((_, reject) => {
            timer = setTimeout(() => reject(new Error('通知超时')), NOTIFY_TIMEOUT_MS);
          }),
        ]);
      } finally {
        clearTimeout(timer);
      }
      return 'sent';
    } catch (error) {
      log(`⚠️ 通知发送失败（${path.basename(candidate)}），不改变业务退出码`);
      return 'failed';
    }
  }
  log('⚠️ 未找到可用的 sendNotify.js，不改变业务退出码');
  return 'unavailable';
}

function aggregate(results) {
  return results.reduce((all, item) => {
    all.totalTasks += item.result.total;
    all.succeededTasks += item.result.success;
    all.alreadyCompletedTasks += item.result.already;
    all.skippedTasks += item.result.skipped;
    all.failedTasks += item.result.failed;
    return all;
  }, { totalTasks: 0, succeededTasks: 0, alreadyCompletedTasks: 0, skippedTasks: 0, failedTasks: 0 });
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
  const taskStartedAt = Date.now();
  const dryRun = isEnabled(process.env[DRY_RUN_ENV]);
  const accounts = parseAccounts(process.env[COOKIE_ENV]);
  qinglongReadableLog('='.repeat(64));
  qinglongReadableLog(`【${TASK_NAME}】`);
  qinglongReadableLog(`开始时间：${nowText()}`);
  qinglongReadableLog(`运行模式：${dryRun ? 'dry-run（完全断网）' : 'live'}`);
  qinglongReadableLog(`账号数量：${accounts.length}`);
  qinglongReadableLog('='.repeat(64));

  const results = [];
  let configurationError = false;
  if (accounts.length === 0) {
    configurationError = true;
    log(`❌ 配置错误：缺少必填环境变量 ${COOKIE_ENV}；请按每行一个账号填写 Cookie`);
  } else {
    for (let index = 0; index < accounts.length; index += 1) {
      qinglongReadableLog('-'.repeat(64));
      results.push(dryRun
        ? await runDryAccount(index, accounts[index])
        : await runLiveAccount(index, accounts[index]));
      const account = results[results.length - 1];
      log(`账号 ${index + 1}｜统计：总任务 ${account.result.total}，成功 ${account.result.success}，已完成 ${account.result.already}，跳过 ${account.result.skipped}，失败 ${account.result.failed}，耗时 ${(account.durationMs / 1000).toFixed(2)} 秒`);
    }
  }

  const taskStats = aggregate(results);
  if (configurationError) {
    taskStats.totalTasks = 1;
    taskStats.failedTasks = 1;
  }
  const successAccounts = results.filter((item) => item.ok).length;
  const failedAccounts = configurationError ? 0 : results.length - successAccounts;
  let status;
  if (configurationError) status = 'configuration-error';
  else if (failedAccounts > 0 && successAccounts > 0) status = 'partial-failure';
  else if (failedAccounts > 0) status = 'failure';
  else status = dryRun ? 'dry-run-success' : 'success';

  const notificationBody = [
    `模式：${dryRun ? 'dry-run' : 'live'}`,
    `账号总数：${accounts.length}`,
    `成功账号：${successAccounts}`,
    `失败账号：${failedAccounts}`,
    `最终状态：${status}`,
  ].join('\n');
  const {text: footer} = await qinglongRandomText({dryRun: dryRun || configurationError, timeoutMs: 3000});
  const notification = await sendNotification(notificationBody + '\n' + footer, dryRun);
  const finishTime = nowText();
  const durationMs = Date.now() - taskStartedAt;
  const statusLabel = {
    success: '成功',
    'dry-run-success': '预演成功',
    'partial-failure': '部分失败',
    failure: '失败',
    'configuration-error': '配置错误',
  }[status];

  qinglongReadableLog('='.repeat(64));
  qinglongReadableLog('任务统计');
  qinglongReadableLog(`账号结果：总数 ${accounts.length}，${dryRun ? '预演通过' : '成功'} ${successAccounts}，失败 ${failedAccounts}`);
  qinglongReadableLog(`子任务结果：总数 ${taskStats.totalTasks}，${dryRun ? '预演校验' : '成功'} ${taskStats.succeededTasks}，已完成 ${taskStats.alreadyCompletedTasks}，跳过 ${taskStats.skippedTasks}，失败 ${taskStats.failedTasks}`);
  qinglongReadableLog(`总耗时：${(durationMs / 1000).toFixed(2)} 秒`);
  qinglongReadableLog(`完成时间：${finishTime}`);
  qinglongReadableLog(`通知状态：${notification}`);
  qinglongReadableLog(`最终状态：${statusLabel}`);
  qinglongReadableLog('='.repeat(64));

  const summary = {
    status,
    mode: dryRun ? 'dry-run' : 'live',
    accountCount: accounts.length,
    successAccounts,
    failedAccounts,
    ...taskStats,
    accountStatistics: {total: accounts.length, success: dryRun ? 0 : successAccounts,
      dryRunPassed: dryRun ? successAccounts : 0, failed: failedAccounts},
    taskStatistics: {total: taskStats.totalTasks, success: dryRun ? 0 : taskStats.succeededTasks,
      dryRunChecks: dryRun ? taskStats.succeededTasks : 0, alreadyComplete: taskStats.alreadyCompletedTasks,
      skipped: taskStats.skippedTasks, failed: taskStats.failedTasks},
    durationMs,
    notification,
    finishedAt: finishTime,
  };
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify(summary)}`);
  process.exitCode = status === 'success' || status === 'dry-run-success' ? 0 : 1;
  qinglongReadableLog(footer);
}

main().catch(async () => {
  const finishTime = nowText();
  console.error(`[${timeText()}] ❌ 未预期的内部错误，凭据与原始响应已隐藏`);
  qinglongReadableLog(`完成时间：${finishTime}`);
  qinglongReadableLog('最终状态：失败');
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify({
    status: 'failure',
    mode: isEnabled(process.env[DRY_RUN_ENV]) ? 'dry-run' : 'live',
    accountCount: 0,
    successAccounts: 0,
    failedAccounts: 0,
    totalTasks: 1,
    succeededTasks: 0,
    alreadyCompletedTasks: 0,
    skippedTasks: 0,
    failedTasks: 1,
    accountStatistics: {total: 0, success: 0, dryRunPassed: 0, failed: 0},
    taskStatistics: {total: 1, success: 0, dryRunChecks: 0, alreadyComplete: 0, skipped: 0, failed: 1},
    notification: 'not-attempted',
    finishedAt: finishTime,
  })}`);
  process.exitCode = 1;
  qinglongReadableLog((await qinglongRandomText({dryRun: true})).text);
});
