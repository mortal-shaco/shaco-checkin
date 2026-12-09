// name: 什么值得买签到
// cron: 15 1 * * *
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-notification-tasks: 参数校验,规范会话核对,获取 Robot Token,签到卡片,客户端每日签到,普通签到奖励,连续签到状态,额外签到奖励,会员详情,账号概览,本月经验,网页账号与签到状态,网页每日签到,网页签到后状态核验,会员转盘一查询,会员转盘一抽奖,会员转盘二查询,会员转盘二抽奖,生活频道转盘查询,生活频道转盘抽奖,固定活动抽奖,显式活动抽奖,互动前资产与身份,互动前总经验,好价点值列表,好价点值,好文点赞列表,好文点赞,互动后资产与消息,互动后总经验与近期记录,发现频道评论列表,公开评论,执行异常
// SPDX-License-Identifier: GPL-3.0-only
// GPL source: chavyleung/scripts, smzdm/quanx/smzdm.js (bfab3c906f3d5d126e9094f15730e025f7f32128).
// Signed client basis: ump45nose/smzdm-checkin-ql, checkin.js (6b9eaced964c348efb46d2c13a45ab5c66caaea8).
// Related MIT references verified at publication: lizhixu/ql-script-hub (SMZDM_checkin.py),
// unitaryhighs/ql_sign_script (sign/smzdm.js), xuess/smzdm-sign (smzdm.js).
// Combined under GNU GPL v3. MIT source notices follow.
// Copyright (c) 2023 Hex
// Copyright (c) 2024 imoki (https://github.com/imoki/sign_script)
// Copyright (c) 2026 unitaryhighs (https://github.com/unitaryhighs/ql_sign_script)
// Copyright (c) 2026 Jackie Boer
// Copyright (c) 2024 午休随笔
// Copyright (c) xuess <wuniu2010@126.com>
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
// The above copyright notice and this permission notice shall be included in
// all copies or substantial portions of the Software.
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
// IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
// FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
// AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
// LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
// OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
// THE SOFTWARE.

// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "什么值得买签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["SMZDM_DRY_RUN"] || ''));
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

const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

const NAME = '什么值得买签到';
const API = 'https://user-api.smzdm.com';
const APP_VERSION = '11.1.90';
const APP_REV = '1190';
const SIGN_KEY = 'apr1$AwP!wRRT$gJ/q.X24poeBInlUJC';
const TIMEOUT_MS = 15000;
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
const LOCAL_COMMENT_FALLBACK = '感谢分享这则值得买的内容。';
const APP_TASKS = ['客户端每日签到', '普通签到奖励', '连续签到状态', '额外签到奖励', '会员详情', '账号概览', '本月经验'];
const WEB_TASKS = ['网页账号与签到状态', '网页每日签到', '网页签到后状态核验'];
const LOTTERY_NAMES = ['会员转盘一', '会员转盘二', '生活频道转盘'];
const INTERACTION_TASKS = ['互动前资产与身份', '互动前总经验', '好价点值列表', '好价点值',
  '好文点赞列表', '好文点赞', '互动后资产与消息', '互动后总经验与近期记录'];
const COMMENT_TASKS = ['发现频道评论列表', '公开评论'];
const TASK_NAMES = ['参数校验', '规范会话核对', '获取 Robot Token', '签到卡片', ...APP_TASKS, ...WEB_TASKS,
  ...LOTTERY_NAMES.flatMap((name) => [`${name}查询`, `${name}抽奖`]), '固定活动抽奖', '显式活动抽奖',
  ...INTERACTION_TASKS, ...COMMENT_TASKS, '执行异常'];
const ignore = () => {};

const truthy = (v) => /^(1|true|yes|on)$/i.test(String(v || '').trim());
const now = () => new Date().toLocaleString('zh-CN', {hour12: false}).replaceAll('/', '-');
// 时间轴展示等价于 strftime 的 %H:%M:%S 格式。
const clock = () => new Date().toLocaleTimeString('zh-CN', {hour12: false});
const log = (message, branch = '◆') => qinglongReadableLog(`${clock()}  ${branch} ${message}`);

function cookieValue(cookie, name) {
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  return cookie.match(new RegExp(`(?:^|;\\s*)${escaped}=([^;]+)`))?.[1] || '';
}

function accountLines(value) {
  return String(value || '').split(/\r?\n/).map((v) => v.trim()).filter(Boolean);
}

function randomDelayPlan(env = process.env, dryRun = false) {
  const enabled = truthy(env.RANDOM_SIGNIN);
  if (!enabled) return {enabled: false, maximum: 0, seconds: 0};
  const raw = String(env.MAX_RANDOM_DELAY ?? '3600').trim();
  if (!/^\d+$/.test(raw)) throw new Error('MAX_RANDOM_DELAY 必须为 0 到 86400 的整数秒数');
  const maximum = Number(raw);
  if (!Number.isSafeInteger(maximum) || maximum < 0 || maximum > 86400) {
    throw new Error('MAX_RANDOM_DELAY 必须为 0 到 86400 的整数秒数');
  }
  return {enabled: true, maximum, seconds: dryRun || maximum === 0 ? 0 : crypto.randomInt(maximum + 1)};
}

function tokenMode(env = process.env) {
  const mode = String(env.SMZDM_TOKEN_MODE || 'sess').trim().toLowerCase();
  if (!['sess', 'robot', 'web', 'dual'].includes(mode)) throw new Error('SMZDM_TOKEN_MODE 必须为 sess、robot、web 或 dual');
  return mode;
}

function commentEnabled(env = process.env) {
  return truthy(env.SMZDM_COMMENT);
}

function commentCount(env = process.env) {
  const raw = String(env.SMZDM_COMMENT_COUNT ?? '3').trim();
  if (!/^\d+$/.test(raw)) throw new Error('SMZDM_COMMENT_COUNT 必须为 1 到 10 的整数');
  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value < 1 || value > 10) {
    throw new Error('SMZDM_COMMENT_COUNT 必须为 1 到 10 的整数');
  }
  return value;
}

function isDry(env) {
  return truthy(env.SMZDM_DRY_RUN) || (taskAction(env) === 'legacy-combo' && truthy(env.DAILY_DRY_RUN));
}

function parseAccounts(env = process.env) {
  const action = taskAction(env);
  const mode = tokenMode(env);
  const needsSk = ['checkin','all'].includes(action) && mode !== 'web';
  interactionMode(env);
  if (commentEnabled(env)) commentCount(env);
  const result = [];
  const fixtures = new Map();
  function put(row, location) {
    const sk = typeof row.sk === 'string' ? row.sk.trim() : '';
    const cookie = typeof row.cookie === 'string' ? row.cookie.trim().replace(/^(['"])([\s\S]*)\1$/, '$2') : '';
    const sess = cookieValue(cookie,'sess');
    const activityId = typeof row.activityId === 'string' ? row.activityId.trim() : '';
    if (!sess || /[\x00-\x1f\x7f]/.test(cookie) || /\s/.test(sk) || (activityId && !/^[\w-]{1,128}$/.test(activityId))) {
      result.push({configurationError:`${location} Cookie、sk 或活动编号无效`});
      return;
    }
    const old = fixtures.get(sess);
    if (old) {
      if (sk && !old.sk) old.sk = sk;
      if (activityId) old.activities.add(activityId);
      return;
    }
    const configured = {cookie,sk:sk || cookieValue(cookie,'sk'),activities:new Set(activityId ? [activityId] : [])};
    fixtures.set(sess,configured);
    result.push(configured);
  }
  for (const [index,line] of accountLines(env.SMZDM_ACCOUNT).entries()) {
    const divider = line.indexOf('|');
    if (divider === -1 || divider === line.length-1) {
      result.push({configurationError:`invalid_SMZDM_ACCOUNT_format_at_line_${index+1}：第 ${index+1} 行应为 sk|Cookie`});
      continue;
    }
    put({sk:line.slice(0,divider),cookie:line.slice(divider+1)},`第 ${index+1} 行`);
  }
  const keys = action === 'upstream-lottery' ? ['SMZDM_COOKIE_LIST','SMZDM_COOKIE','SMZDM_COOKIES'] :
    action === 'lottery' ? ['SMZDM_COOKIE','SMZDM_COOKIES','SMZDM_COOKIE_LIST'] : ['SMZDM_COOKIES','SMZDM_COOKIE','SMZDM_COOKIE_LIST'];
  const keysByOrder = accountLines(env.SMZDM_SK);
  const preferredLegacy = keys.find(name => accountLines(env[name]).some(line => !line.startsWith('#')));
  for (const name of keys) {
    const lines = accountLines(env[name]).filter(line => !line.startsWith('#'));
    for (const [index,cookie] of lines.entries()) {
      const sk = (name === preferredLegacy && keysByOrder.length === lines.length) ? keysByOrder[index] : '';
      put({cookie,sk},`${name} 第 ${index+1} 行`);
    }
  }
  if (action === 'legacy-combo') {
    let options;
    try {
      const settings = JSON.parse(env.DAILY_OPTIONS || '{}');
      if (!settings || typeof settings !== 'object' || Array.isArray(settings)) throw new Error('invalid options');
      options = settings.SMZDM || {};
      if (typeof options !== 'object' || Array.isArray(options) || Object.keys(options).some(name=>/cookie|token|password|phone|url/i.test(name))) {
        throw new Error('invalid account scope');
      }
    } catch {
      throw new Error('DAILY_OPTIONS 的 SMZDM 必须为不含凭据的 JSON 对象');
    }
    for (const [index,line] of accountLines(env.DAILY_ACCOUNTS).entries()) {
      const matched = /^SMZDM\s*\|\s*(.+)$/i.exec(line);
      if (!matched) continue;
      const raw = matched[1];
      const location = `DAILY_ACCOUNTS 第 ${index+1} 行`;
      try {
        const data = raw.startsWith('{') ? JSON.parse(raw) : {cookie:raw};
        if (!data || Array.isArray(data) || typeof data !== 'object') throw new Error('无效对象');
        const config = {...options,...data};
        if (config.proxy) throw new Error('invalid proxy option');
        const activityId = ['string','number'].includes(typeof config.activity_id) ? String(config.activity_id) : '';
        put({cookie:config.cookie,sk:data.sk,activityId},location);
      } catch {
        result.push({configurationError:`${location} 无效的什么值得买账号格式`});
      }
    }
  }
  if (!result.length) throw new Error('未配置 SMZDM_ACCOUNT 或兼容账号');
  if (needsSk) for (const row of result) {
    if (!row.configurationError && !row.sk) row.configurationError = '缺少本人 sk；请在 SMZDM_ACCOUNT 或配套 SMZDM_SK 中配置';
  }
  return result;
}

async function runLegacy(account, env, report, record) {
  const live = account.sk ? await runLive(account,env.SMZDM_USER_AGENT_APP,report,{...env,SMZDM_TOKEN_MODE:'robot'},record) :
    await runWeb(account,report,record);
  if (!account.sk) report('兼容旧 Cookie，已选择官方网页签到；配套本人 sk 可启用客户端普通及连续奖励','ℹ️');
  const {counts,stage} = stageRecorder(account,report,record);
  for (const id of account.activities) await stage('显式活动抽奖',() => submitDraw(account,id,'POST','','legacy'));
  const ok = live.ok && counts.failed === 0 && !account.blocked;
  return {...live,ok,state:ok ? '旧组合签到及所选活动已核对' : account.blocked || '旧组合任务未全部确认'};
}

function stateDirectory(env) {
  const base = env.SMZDM_STATE_DIR || path.join(env.QL_DIR || '/ql/data','config','smzdm-state');
  if (!path.isAbsolute(base)) throw new Error('SMZDM_STATE_DIR 须为绝对路径');
  return base;
}

async function actionOnce(account, name, operate) {
  if (!account.stateDirectory) return operate();
  const fs = require('node:fs/promises');
  const date = new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
  const actor = account.remoteUid ? `uid:${account.remoteUid}` : `session:${cookieValue(account.cookie,'sess')}`;
  const identity = crypto.createHash('sha256').update(JSON.stringify([actor,name])).digest('hex');
  const directory = path.join(account.stateDirectory,date);
  const file = path.join(directory,identity);
  let handle;
  try {
    await fs.mkdir(directory,{recursive:true,mode:0o700});
    handle = await fs.open(file,'wx',0o600);
  } catch (error) {
    if (error?.code !== 'EEXIST') throw new Error('私有状态无法打开，未提交任务');
    const current = await fs.readFile(file,'utf8').catch(()=> 'pending');
    if (current === 'done\n') return {outcome:'already',detail:'当天已由其他入口确认执行'};
    return {outcome:'skipped',detail:'同一账号已有待核验操作，避免重复写入'};
  }
  try {
    await handle.writeFile('pending\n');
    await handle.sync();
    const value = await operate();
    if (value?.outcome !== 'skipped') {
      await handle.write('done\n',0,'utf8');
      await handle.truncate(5);
      await handle.sync();
    }
    return value;
  } finally {
    await handle.close();
  }
}

async function signIdentity(account) {
  try {
    const row = await webCurrent(account);
    return {data:row,detail:row.uid ? `官方账号尾号 ${row.uid.slice(-4)}` : '已登录网页会话，账号标识未公开'};
  } catch (error) {
    if (error instanceof OfficialStop) throw error;
    return {outcome:'skipped',detail:'网页未返回可核对的账号信息，按原会话凭据去重'};
  }
}


function requestProfile(cookie, override = '') {
  const overrideText = String(override).trim();
  const platform = cookieValue(cookie, 'device_smzdm').toLowerCase();
  const androidCookie = !['iphone', 'ios'].includes(platform);
  const version = (androidCookie && (cookieValue(cookie, 'device_smzdm_version') || cookieValue(cookie, 'v')))
    || overrideText.match(/smzdm_android_V([\d.]+)/i)?.[1]
    || APP_VERSION;
  const revision = (androidCookie && cookieValue(cookie, 'device_smzdm_version_code'))
    || overrideText.match(/\brv:([\d.]+)/i)?.[1]
    || APP_REV;
  return {
    revision,
    version,
    userAgent: overrideText || `smzdm_android_V${version} rv:${revision} (Android10.0;zh)smzdmapp`,
  };
}

const profile = requestProfile;

function signedForm(data, version) {
  const body = {weixin: 1, basic_v: 0, f: 'android', v: version, time: `${Math.round(Date.now() / 1000)}000`, ...data};
  const raw = Object.keys(body).filter((k) => body[k] !== '').sort()
    .map((k) => `${k}=${String(body[k]).replace(/\s+/g, '')}`).join('&');
  body.sign = crypto.createHash('md5').update(`${raw}&key=${SIGN_KEY}`).digest('hex').toUpperCase();
  return new URLSearchParams(body).toString();
}

function requestKey() {
  return Array.from(crypto.randomBytes(18), (b) => String(b % 10)).join('');
}

async function fetchLimited(url, options = {}, maxBytes = 1024 * 1024, timeoutMs = TIMEOUT_MS) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(url, {redirect:'manual', ...options, signal:controller.signal});
    const size = Number(response.headers?.get?.('content-length') || 0);
    if (size > maxBytes) throw new Error('response_too_large');
    if (!response.body && typeof response.text === 'function') {
      const text = await response.text();
      if (Buffer.byteLength(text) > maxBytes) throw new Error('response_too_large');
      return {status: response.status, text};
    }
    const chunks = [];
    let bytes = 0;
    for await (const chunk of response.body) {
      bytes += chunk.byteLength;
      if (bytes > maxBytes) { controller.abort(); throw new Error('response_too_large'); }
      chunks.push(Buffer.from(chunk));
    }
    const text = Buffer.concat(chunks).toString('utf8');
    return {status: response.status, text};
  } finally { clearTimeout(timer); }
}

class OfficialStop extends Error {}

async function official(account, url, options = {}) {
  if (account.blocked) throw new OfficialStop(account.blocked);
  const response = await fetchLimited(url, options);
  const risk = [301, 302, 303, 307, 308, 401, 403, 412, 429].includes(response.status);
  if (risk) {
    account.blocked = `官方要求重新登录、验证或降低频率（HTTP ${response.status}）`;
    throw new OfficialStop(account.blocked);
  }
  if (response.status !== 200) throw new Error('官方服务没有返回有效 HTTP 状态');
  if (/^\s*(?:<!DOCTYPE|<html)/i.test(response.text) &&
      /<title[^>]*>[^<]*(?:安全验证|身份验证|访问受限|登录|账号验证)/i.test(response.text)) {
    account.blocked = '官方要求登录或人工验证';
    throw new OfficialStop(account.blocked);
  }
  return response;
}

function responseData(account, response, callback = '') {
  const raw = response.text.trim();
  const value = raw.startsWith('{') ? JSON.parse(raw) : lotteryPayload(raw, callback);
  if (!value || Array.isArray(value) || typeof value !== 'object') throw new Error('官方回执结构无效');
  const description = [value.error_msg, value.error_message, value.message, value.msg].filter(v => typeof v === 'string').join(' ');
  if ([401, 403, 412, 429].includes(Number(value.error_code)) ||
      /验证码|验证身份|登录失效|请登录|重新登录|账号验证|操作频繁|访问受限|风控|异常活动|captcha|restricted|rate limit/i.test(description)) {
    account.blocked = '官方要求重新登录、验证或降低频率';
    throw new OfficialStop(account.blocked);
  }
  return value;
}

function accepted(payload, description, exceptions = []) {
  const code = String(payload.error_code);
  if (code !== '0' && !exceptions.includes(code)) throw new Error(`${description}业务回执未确认（${safeCode(code)}）`);
  return payload;
}

function officialHeaders(account, referer = 'https://zhiyou.smzdm.com/user/') {
  return {Cookie: account.cookie, 'User-Agent': profile(account.cookie, account.userAgentOverride).userAgent,
    Referer: referer, Accept:'application/json, text/html, */*'};
}

async function officialData(account, url, options = {}, callback = '') {
  return responseData(account, await official(account, url, {headers:officialHeaders(account), ...options}), callback);
}

function stageRecorder(account, report, record) {
  const counts = {total:0, success:0, already:0, skipped:0, failed:0};
  async function stage(name, action, task = name) {
    const start = Date.now();
    const duration = () => ((Date.now() - start) / 1000).toFixed(3) + ' 秒';
    const states = {success:['✅','成功'],already:['☑️','已完成'],skipped:['⏭️','跳过'],failed:['❌','失败']};
    counts.total++;
    account.stageOrdinal = (account.stageOrdinal || 0) + 1;
    report(`🔄 第 ${account.stageOrdinal} 阶段 · ${name}`);
    let outcome = 'skipped', detail = account.blocked ? '账号验证或限流后停止' : '前置条件未满足', result;
    if (action && !account.blocked) {
      try {
        result = await action();
        ({outcome = 'success', detail = '官方回执确认'} = result || {});
      } catch (error) {
        if (error instanceof OfficialStop) account.blocked ||= error.message;
        outcome = 'failed';
        detail = error instanceof OfficialStop ? error.message : error?.name === 'AbortError' ? '官方请求超时' :
          error?.name === 'SyntaxError' ? '官方响应格式无效' : '请求或业务回执未通过核验';
      }
    }
    counts[outcome]++;
    const safe = display(detail, account).slice(0, 180);
    record(task, outcome === 'already' ? 'already_complete' : outcome, safe);
    report(`${name} · ${states[outcome][1]} · ${safe} · 耗时 ${duration()}`, states[outcome][0]);
    return result;
  }
  return {counts, stage};
}

async function appPayload(account, route, fields, useRobot, override) {
  if (useRobot) {
    const form = {f:'android', weixin:'1', v:'10.4.1', time:String(Date.now()), ...fields};
    const values = new URLSearchParams(form);
    values.sort();
    const material = [...values].map(([name,value]) => `${name}=${value}`).join('&');
    values.set('sign',crypto.createHash('md5').update(`${material}&key=${SIGN_KEY}`).digest('hex').toUpperCase());
    return officialData(account, `${API}${route}`, {method:'POST', body:values.toString(), headers:{
      ...officialHeaders(account), 'Content-Type':'application/x-www-form-urlencoded',
      'User-Agent':'smzdm_android_V10.4.1 rv:841 (Android12;zh)smzdmapp',
    }});
  }
  const app = requestProfile(account.cookie, override);
  return officialData(account, `${API}${route}`, {method:'POST', body:signedForm(fields,app.version), headers:{
    ...officialHeaders(account), 'Content-Type':'application/x-www-form-urlencoded',
    'User-Agent':app.userAgent, request_key:requestKey(),
  }});
}

async function robotRequest(endpoint, account, fields = {}) {
  const payload = await appPayload(account, endpoint, fields, true);
  return {status:200,httpStatus:200,payload};
}


function safeCode(value) { return /^-?\d{1,10}$/.test(String(value)) ? String(value) : '缺失或未知'; }

function queryFailure(response) {
  if (!apiFailure(response)) return null;
  const status = response.httpStatus ?? response.status ?? null;
  const errorClass = [401, 403].includes(status) ? 'authentication_invalid'
    : status === 429 ? 'rate_limited'
      : (!status || status >= 500) ? 'network_error' : 'business_failure';
  return {
    class: errorClass,
    http_status: status,
    error_code: safeCode(response.payload?.error_code),
  };
}

function apiFailure(response) {
  if (response.status !== 200) return `HTTP_${response.status}`;
  if (!response.payload || typeof response.payload !== 'object') return '响应不是有效 JSON';
  if (String(response.payload.error_code) !== '0') {
    return `业务码_${safeCode(response.payload.error_code)}`;
  }
  return null;
}

function signResult(response) {
  if (!apiFailure(response)) return {ok: true, state: '签到成功'};
  const message = String(response.payload?.error_msg || response.payload?.error_message || '');
  if (response.status === 200 && /^(?:今日|今天)?(?:已签到|已经签到|重复签到)(?:[！!。\s]|$)|^already checked in[.!\s]*$/i.test(message)) return {ok: true, state: '今日已签到'};
  if (/验证码|验证|captcha/i.test(message)) return {ok: false, state: '需要人工验证'};
  if (/限制|风控|异常活动|restricted/i.test(message)) return {ok: false, state: '账号受限'};
  return {ok: false, state: apiFailure(response)};
}

async function accountOverview(account) {
  const response = await official(account,'https://zhiyou.smzdm.com/user/', {
    headers: {Cookie: account.cookie, 'User-Agent': profile(account.cookie).userAgent, Accept: 'text/html'},
  });
  if (response.status !== 200) throw new Error(`HTTP_${response.status}`);
  const identityMatch = response.text.match(/(?:user-name|nickname|user_name)[^>]*>\s*([^<]{1,80})</i)
    || response.text.match(/<a href="https:\/\/zhiyou\.smzdm\.com\/user">\s*([^<]+)\s*<\/a>/i)
    || response.text.match(/<title>\s*([^<]{1,80}?)(?:的个人主页|个人主页|_什么值得买)/i);
  const identity = identityMatch?.[1]?.replace(/&(?:nbsp|#160);/gi, ' ').replace(/&amp;/gi, '&').trim() || null;
  return {
    identity,
    level: response.text.match(/\/level\/(\d+)\.png/i)?.[1] || null,
    gold: response.text.match(/assets-gold[\s\S]*?assets-num[^>]*>([^<]+)/i)?.[1]?.trim() || null,
    silver: response.text.match(/assets-prestige[\s\S]*?assets-num[^>]*>([^<]+)/i)?.[1]?.trim() || null,
  };
}

async function monthlyExperience(account) {
  const month = `${new Date().getFullYear()}-${String(new Date().getMonth() + 1).padStart(2, '0')}`;
  let total = 0;
  for (let page = 1; page <= 3; page += 1) {
    const response = await official(account,`https://zhiyou.m.smzdm.com/user/exp/ajax_log?page=${page}`, {
      headers: {Cookie: account.cookie, 'User-Agent': profile(account.cookie).userAgent, Accept: 'application/json'},
    });
    if (response.status !== 200) throw new Error(`HTTP_${response.status}`);
    const payload = responseData(account,response);
    if (payload?.error_code !== undefined && String(payload.error_code) !== '0') throw new Error('经验业务失败');
    const rows = payload?.data?.rows;
    if (!Array.isArray(rows)) throw new Error('经验响应字段缺失');
    if (!rows.length) break;
    for (const row of rows) {
      const rowMonth = String(row?.creation_date || '').slice(0, 7);
      if (rowMonth === month) {
        const value = Number(row?.add_exp);
        if (row?.add_exp === undefined || !Number.isFinite(value)) throw new Error('经验数值无效');
        total += value;
      }
      else if (rowMonth && rowMonth < month) return total;
    }
  }
  return total;
}

// 只输出明确的业务展示字段；屏蔽凭据和手机号，保留普通公开身份。
function display(value, account, identity = false) {
  let text = String(value ?? '未取得').replace(/[\r\n\x00-\x1f\x7f-\x9f]/g, ' ');
  if (!identity) text = text.replace(/<[^>]*>/g, '');
  const values = account.cookie.split(';').map((part) => {
    const split = part.indexOf('=');
    const key = part.slice(0, split).trim();
    return split >= 0 && !['smzdm_id', 'device_smzdm', 'device_smzdm_version', 'device_smzdm_version_code', 'v'].includes(key)
      ? part.slice(split + 1).trim() : '';
  });
  for (const secret of [account.sk, account.cookie, account.userAgentOverride, process.env.SMZDM_USER_AGENT_APP?.trim(),
    ...values, ...(account.runtimeSecrets || [])]) {
    if (secret) text = text.split(secret).join('[凭据已隐藏]');
  }
  text = text.replace(/\b(?:authorization|proxy-authorization)\b["']?\s*[:=]\s*["']?(?:bearer|basic)\s+[^\s;,"']+/gi, '[凭据已隐藏]');
  text = text.replace(/\b(?:set[-_]cookie|cookie|authorization|(?:access[-_]|refresh[-_])?token|sess|session(?:_id)?|sk|device[-_]?(?:id|rid|s)|imei|android_id|oaid|idfa|request_key|sign|sendkey)\b["']?\s*[:=]\s*["']?[^\s;,"']+/gi, '[凭据已隐藏]');
  return text.replace(/(?:\+?86[- ]?)?1[3-9]\d{9}/g, '[手机号已隐藏]');
}

function publicIdentity(data, fallback) {
  return [data?.nickname, fallback?.nickname, data?.username, fallback?.username,
    data?.display_name, fallback?.display_name, data?.smzdm_id, fallback?.smzdm_id,
    data?.public_uid, fallback?.public_uid]
    .find((value) => (typeof value === 'string' && value.trim() && value !== '0')
      || (typeof value === 'number' && Number.isSafeInteger(value) && value > 0)) ?? null;
}

function businessNumbers(data, fields, account) {
  return Object.entries(fields).flatMap(([key, label]) => {
    const value = data?.[key];
    if (!['number', 'string'].includes(typeof value) || !/^[+-]?\d{1,10}(?:\.\d{1,3})?$/.test(String(value))) return [];
    return [`${label} ${display(value, account)}`];
  }).join('，');
}

function businessText(value, account, identity) {
  const text = display(value, account);
  const name = identity === null ? '' : display(identity, account, true);
  return name ? text.split(name).join('[账号身份已隐藏]') : text;
}

function checkinDays(value, minimum) {
  const days = typeof value === 'string' && /^\d+$/.test(value.trim()) ? Number(value) : value;
  if (!Number.isSafeInteger(days) || days < minimum) throw new Error('签到天数字段无效');
  return days;
}

const WEB_ASSETS = {point: '积分', exp: '经验', gold: '金币', silver: '碎银', prestige: '威望'};

async function webCurrent(account) {
  const data = await officialData(account,'https://zhiyou.smzdm.com/user/info/jsonp_get_current');
  if (data.error_code !== undefined) accepted(data,'网页资料');
  const uid = /^[1-9]\d{1,24}$/.test(String(data.smzdm_id ?? '')) ? String(data.smzdm_id) : '';
  const name = typeof data.nickname === 'string' ? data.nickname.trim() : '';
  const identity = uid || name;
  if (!identity || ![true,false,1,0,'1','0'].includes(data.checkin?.has_checkin)) throw new Error('网页身份或状态缺失');
  if (uid && account.remoteUid && uid !== account.remoteUid) throw new OfficialStop('官方网页与客户端账号不同，停止写入');
  if (uid) account.remoteUid = uid;
  return {identity,uid,signed:[true,1,'1'].includes(data.checkin.has_checkin),
    days:checkinDays(data.checkin.daily_checkin_num,0),point:data.point,exp:data.exp,gold:data.gold,
    silver:data.silver,prestige:data.prestige,level:data.rank ?? data.level};
}

async function runWeb(account, report = ignore, record = ignore, options = {}) {
  const {stage,counts} = stageRecorder(account,report,record);
  const before = await stage('网页账号与签到状态',async () => {
    const data = await webCurrent(account);
    return {data,detail:[data.signed?'今日已签到':'今日尚未签到',businessNumbers(data,{days:'签到天数',...WEB_ASSETS},account)].filter(Boolean).join(' · ')};
  });
  const existing = before?.data.signed || options.write === false;
  const receipt = await stage('网页每日签到',!before ? null : existing ? () => ({outcome:before.data.signed?'already':'skipped',
    detail:before.data.signed?'同一账号今日签到已完成':'双通道只核对客户端签到，不再重复写入'}) : () => actionOnce(account,'signin',async () => {
      const data = accepted(await officialData(account,'https://zhiyou.smzdm.com/user/checkin/jsonp_checkin'),'网页签到').data;
      return {days:checkinDays(data?.checkin_num,1),data,detail:'已回执，等待网页读取核对'};
  }));
  if (existing && before?.data.signed) {
    await stage('网页签到后状态核验',() => ({outcome:'skipped',detail:'已核对今日签到状态'}));
  } else {
    await stage('网页签到后状态核验',before && (receipt || options.write === false) ? async () => {
      const after = await webCurrent(account);
      if (after.identity !== before.data.identity || !after.signed || after.days < before.data.days || (receipt?.days && after.days !== receipt.days)) {
        throw new Error('官方网页回读未确认');
      }
      const assets = businessNumbers(after,{days:'签到天数',...WEB_ASSETS},account);
      const points = businessNumbers(receipt?.data,{add_point:'签到新增积分'},account);
      return {detail:[assets,points].filter(Boolean).join(' · ') || '已回读确认'};
    } : null);
  }
  return {ok:counts.failed === 0 && !!before,state:counts.failed ? account.blocked || '网页签到未确认' : '网页签到状态已核对',counts};
}

function activityId(text, life = false) {
  const markup = String(text).replaceAll('&quot;', '"').replaceAll('\\"','"');
  if (!life) {
    const id = /"hashId"\s*:\s*"([\w-]{1,128})"/.exec(markup)?.[1];
    if (id) return id;
  } else {
    for (const input of markup.matchAll(/<input\b[^>]*>/gi)) {
      if (!/\bname\s*=\s*(['"])lottery_activity_id\1/i.test(input[0])) continue;
      const id = /\bvalue\s*=\s*(['"])([\w-]{1,128})\1/i.exec(input[0])?.[2];
      if (id) return id;
    }
  }
  throw new Error('活动页面未提供可核验的活动编号');
}

const lotteryOrigin = 'https://m.smzdm.com/';
const sleep = ms => new Promise(resolve => setTimeout(resolve,ms));

async function submitDraw(account, id, method, body, mode = 'modern') {
  const url = new URL('https://zhiyou.smzdm.com/user/lottery/jsonp_draw');
  const callback = method === 'GET' ? `smzdmDraw_${Date.now()}_${crypto.randomInt(1_000_000)}` : '';
  url.searchParams.set('active_id',id);
  if (callback) url.searchParams.set('callback',callback);
  const headers = officialHeaders(account,lotteryOrigin);
  if (mode === 'fixed') headers['Content-Type'] = 'application/json';
  if (mode === 'modern') headers['X-Requested-With'] = 'com.smzdm.client.android';
  return actionOnce(account,`draw:${id}`,async () => {
    const data = accepted(await officialData(account,url,{method,headers,...(body === undefined ? {} : {body})},callback),'活动抽奖');
    if (typeof data.error_msg !== 'string' || !data.error_msg.trim()) throw new Error('奖品回执缺失');
    return {detail:businessText(data.error_msg,account,publicIdentity(data.data,data))};
  });
}

async function runLottery(account, env, report = ignore, record = ignore) {
  const {counts,stage} = stageRecorder(account,report,record);
  const journeys = [
    [LOTTERY_NAMES[0],'/topic/bwrzf5/516lft'],
    [LOTTERY_NAMES[1],'/topic/zhyzhuanpan/cjzp/'],
  ];
  if (truthy(env.SMZDM_LOTTERY_LIFE)) journeys.push([LOTTERY_NAMES[2],'/zhuanti/life/choujiang/']);
  const attempted = new Set();
  for (const [index,[title,path]] of journeys.entries()) {
    const found = await stage(`${title}查询`,async () => {
      const view = await official(account,new URL(path,lotteryOrigin),{headers:{...officialHeaders(account,lotteryOrigin),
        'X-Requested-With':'com.smzdm.client.android'}});
      return {id:activityId(view.text,index === 2),detail:'官方活动页面已确认'};
    });
    await stage(`${title}抽奖`,found ? async () => {
      if (attempted.has(found.id)) return {outcome:'skipped',detail:'同一活动已处理'};
      attempted.add(found.id);
      await sleep(3000 + crypto.randomInt(7001));
      return submitDraw(account,found.id,'GET');
    } : null);
    if (!account.blocked && index + 1 < journeys.length) await sleep(5000 + crypto.randomInt(10001));
  }
  return {ok:counts.failed === 0,state:counts.failed ? account.blocked || '抽奖存在未确认回执' : '所选抽奖已核对',counts};
}

async function runUpstreamLottery(account, env, report = ignore, record = ignore) {
  const {counts,stage} = stageRecorder(account,report,record);
  await stage('固定活动抽奖', () => submitDraw(account,'ljX8qVlEA7','POST','{}','fixed'));
  return {ok:counts.failed === 0,state:counts.failed ? account.blocked || '固定活动抽奖未确认' : '固定活动抽奖已核验',counts};
}

async function runLive(account, userAgentOverride = '', report = ignore, env = process.env, record = ignore) {
  const {stage,counts} = stageRecorder(account,report,record);
  const useRobot = tokenMode(env) === 'robot';
  const sess = cookieValue(account.cookie,'sess');
  const call = (endpoint, fields = {}, robot = false) => appPayload(account, endpoint, fields, robot, userAgentOverride);
  const getPayload = async (endpoint, fields = {}) => accepted(await call(endpoint,fields), '客户端任务').data;
  let token = sess;
  const steps = {};
  if (useRobot) {
    const robot = await stage('获取 Robot Token', async () => {
      const value = accepted(await call('/robot/token',{},true), '旧客户端登录').data?.token;
      if (typeof value !== 'string' || !value.trim()) throw new Error('Robot Token 缺失');
      return {value, detail:'官方签发的临时会话已就绪'};
    });
    token = robot?.value || '';
    if (token) account.runtimeSecrets = [token];
  }
  const params = {token,sk:account.sk};
  await stage('签到卡片', async () => {
    try {
      const data = await getPayload('/checkin/show_view_v2');
      if (!Array.isArray(data?.rows)) return {outcome:'skipped',detail:'卡片数据未确认'};
      return {detail:`取得 ${data.rows.length} 张卡片`};
    } catch (error) {
      if (error instanceof OfficialStop) throw error;
      return {outcome:'skipped',detail:'签到卡片暂时不可用'};
    }
  });
  const checked = await stage('客户端每日签到', token ? () => actionOnce(account,'signin',async () => {
    const payload = await call('/checkin',useRobot ? params : {...params,touchstone_event:'',captcha:''},useRobot);
    const outcome = signResult({status:200,payload});
    if (!outcome.ok) throw new Error('签到未确认');
    const data = payload.data;
    if (typeof data === 'object' && data) account.remoteUid = String(data.smzdm_id || data.public_uid || account.remoteUid || '');
    return {outcome:outcome.state === '今日已签到' ? 'already' : 'success', state:outcome.state, data,
      detail:[outcome.state,businessNumbers(data,{daily_num:'签到天数',cgold:'金币',pre_re_silver:'碎银',cards:'补签卡'},account)].filter(Boolean).join(' · ')};
  }) : null);
  const confirmed = checked && checked.outcome !== 'skipped';
  steps['每日签到'] = confirmed ? 'ok' : 'failed';
  const reward = await stage('普通签到奖励', confirmed ? () => actionOnce(account,'sign-reward',async () => {
    const payload = accepted(await call('/checkin/all_reward',params,useRobot), '普通奖励',['4']);
    if (String(payload.error_code) === '4') return {outcome:'already',detail:'今日无新增奖励'};
    const result = payload.data?.normal_reward;
    if (!result || typeof result !== 'object') throw new Error('普通奖励回执缺失');
    const award = result.reward_add?.title ? result.reward_add.content :
      result.gift?.content ?? result.gift?.content_str ?? result.gift?.sub_content;
    return {detail:[award,result.sub_title].filter(value => typeof value === 'string' && value.trim()).join(' · ') || '官方已确认普通奖励状态'};
  }) : null);
  const chain = await stage('连续签到状态', confirmed ? async () => {
    const info = await getPayload('/checkin/show_view_v2',{token:sess,sk:account.sk});
    if (!Array.isArray(info?.rows)) throw new Error('缺少签到卡片');
    const flags = info.rows.map(row => row?.cell_data?.checkin_continue?.continue_checkin_reward_show);
    return {available:flags.some(value => [true,1,'1'].includes(value)),detail:`取得 ${info.rows.length} 张签到卡片`};
  } : null);
  const extra = await stage('额外签到奖励', chain?.available ? () => actionOnce(account,'sign-extra',async () => {
    const value = await getPayload('/checkin/extra_reward',{token:sess,sk:account.sk});
    if (!value || typeof value !== 'object') throw new Error('额外奖励回执缺失');
    return {detail:value.gift?.content ?? value.title ?? '官方确认额外奖励已领取'};
  }) : () => ({outcome:'skipped',detail:chain ? '当前无可领取额外奖励' : '签到回执未确认'}));
  const vip = await stage('会员详情', async () => {
    const view = (await getPayload('/vip',{token:sess}))?.vip;
    if (!view || typeof view !== 'object') throw new Error('会员字段缺失');
    return {data:view, detail:businessNumbers(view, {exp_current:'总经验',exp_level:'值会员等级',exp_current_level:'等级经验'},account) || '会员资料已确认'};
  });
  const overview = await stage('账号概览', async () => {
    const value = await accountOverview(account);
    if (!value.identity && !value.level && !value.gold && !value.silver) throw new Error('账号概览字段缺失');
    return {data:value,detail:businessNumbers(value,{level:'等级',gold:'金币',silver:'碎银'},account) || '已验证个人页面'};
  });
  const month = await stage('本月经验', async () => {
    const value = await monthlyExperience(account);
    return {data:value,detail:`最近三页当月经验 ${value}`};
  });
  const ok = !!confirmed && counts.failed === 0 && !account.blocked;
  return {ok,state:ok ? checked.state || '今日已签到' : account.blocked || '客户端任务未全部确认',counts,steps,
    overview:overview?.data, experience:month?.data, vip:vip?.data, sign_status:checked?.state ?? (confirmed ? '今日已签到' : '签到失败'),
    sign_days:checked?.data?.daily_num ?? null, reward_status:reward && reward.outcome !== 'skipped' ? 'confirmed' : 'pending_confirmation',
    extra_reward_status:extra?.outcome === 'skipped' && chain ? 'not_available' : extra ? 'confirmed' : 'pending_confirmation'};
}


// 保留维护目标的公开接口与结果字段，失败闭合。
async function runAccount(account, userAgentOverride = '') {
  const result = await runLive(account, userAgentOverride);
  return {execution: result.ok ? 'ok' : 'failed', sign_status: result.sign_status, sign_days: result.sign_days,
    reward_status: result.reward_status, extra_reward_status: result.extra_reward_status,
    ...(result.ok ? {} : {error_class: 'business_failure'})};
}


function taskAction(env = process.env) {
  const action = String(env.SMZDM_ACTION || 'checkin').trim().toLowerCase();
  if (!['checkin', 'lottery', 'all', 'upstream-lottery', 'legacy-combo'].includes(action)) throw new Error('SMZDM_ACTION 必须为 checkin、lottery、all、upstream-lottery 或 legacy-combo');
  return action;
}

// JSONP 不使用 eval。未知业务码、缺失活动和失效页面均失败闭合。
function lotteryPayload(text, callback) {
  const escaped = callback.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const match = String(text).trim().match(new RegExp(`^${escaped}\\s*\\(([\\s\\S]*)\\)\\s*;?$`));
  if (!match) throw new Error('抽奖 JSONP 无效');
  const data = JSON.parse(match[1]);
  if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('抽奖响应无效');
  return data;
}

function interactionMode(env = process.env) {
  const mode = String(env.SMZDM_INTERACTION || 'none').trim().toLowerCase();
  if (!['none', 'value', 'article', 'both'].includes(mode)) throw new Error('SMZDM_INTERACTION 必须为 none、value、article 或 both');
  return mode;
}

async function webAssets(account) {
  const url = new URL('/user/info/jsonp_get_current','https://zhiyou.smzdm.com');
  const callback = `smzdmInfo_${Date.now()}_${crypto.randomInt(1_000_000)}`;
  url.searchParams.set('with_avatar_ornament','1');
  url.searchParams.set('callback',callback);
  const data = await officialData(account,url,{},callback);
  if (data.error_code !== undefined) accepted(data,'互动账号');
  const uid = String(data.smzdm_id ?? '');
  const name = typeof data.nickname === 'string' ? data.nickname.trim() : '';
  if (!/^[1-9]\d{1,24}$/.test(uid) || !name) throw new Error('账号状态无法核对');
  if (account.remoteUid && account.remoteUid !== uid) throw new OfficialStop('账号身份变化，已停止互动');
  account.remoteUid = uid;
  const output = {identity:name, uid, level:data.vip_level, checkin:data.checkin?.has_checkin};
  for (const [key, value] of Object.entries({point:data.point,exp:data.exp,gold:data.gold,silver:data.silver,unread:data.unread?.notice?.num})) {
    if (!/^[+-]?\d+(?:\.\d+)?$/.test(String(value))) throw new Error('资产或消息计数无效');
    output[key] = Number(value);
  }
  return output;
}

async function recentExperience(account) {
  const {text} = await official(account,'https://zhiyou.smzdm.com/user/exp/',{headers:officialHeaders(account)});
  const amount = [...text.matchAll(/class=["'][^"']*\bassets-num\b[^"']*["'][^>]*>\s*([\d,]+)\s*</gi)][1]?.[1];
  if (!text.includes('info-stuff-nickname') || !amount) throw new Error('经验页面未验证');
  const rows = [];
  const pattern = /\bclass=["'][^"']*\bscoreLeft\b[^"']*["'][^>]*>([\s\S]*?)<\/div>[\s\S]*?\bclass=["'][^"']*\bscoreRight\b[^"']*["'][^>]*>([\s\S]*?)<\/div>/gi;
  for (const match of text.matchAll(pattern)) {
    rows.push({time:match[1].trim(),detail:match[2].trim()});
    if (rows.length === 20) break;
  }
  return {total:Number(amount.replaceAll(',','')),rows};
}

const interactionProfiles = {
  value:{title:'好价点值',url:'https://faxian.smzdm.com/',id:/https?:\/\/www\.smzdm\.com\/p\/(\d+)/g,
    channel:'3',type:'值',place:'16',category:'2',articleType:'3'},
  article:{title:'好文点赞',url:'https://post.smzdm.com/',id:/data-article=["'](\d+)["']\s+data-type=["']zan["']/g,
    channel:'11',type:'点赞',place:'2',category:'11',articleType:'76'},
};

async function runInteraction(account, env, report = ignore, record = ignore) {
  const {stage,counts} = stageRecorder(account,report,record);
  const mode = interactionMode(env);
  const modes = mode === 'both' ? ['value','article'] : [mode];
  if (mode === 'none') return {ok:true,state:'未开启互动',counts};
  const view = async () => {
    const data = await webAssets(account);
    return {data,detail:businessNumbers(data,{...WEB_ASSETS,unread:'未读消息'},account)};
  };
  const before = await stage('互动前资产与身份',view);
  const baseline = await stage('互动前总经验',before ? async () => {
    const data = await recentExperience(account);
    return {data,detail:`总经验 ${data.total}`};
  } : null);
  for (const key of modes) {
    const item = interactionProfiles[key];
    const found = await stage(`${item.title}列表`,before ? async () => {
      const listing = await official(account,item.url,{headers:{'User-Agent':'Mozilla/5.0'}});
      const ids = Array.from(new Set(Array.from(listing.text.matchAll(item.id), m => m[1]))).slice(0,7);
      if (!ids.length) throw new Error('列表无活动内容');
      return {ids,detail:`取得 ${ids.length} 条内容`};
    } : null);
    if (!found) await stage(item.title);
    for (const [index,id] of (found?.ids || []).entries()) {
      await stage(`${item.title} ${index+1}/${found.ids.length}`,() => actionOnce(account,`${key}:${id}`,async () => {
        const form = {article_id:id, aid:id, channel_id:item.channel, rating:'1',client_type:'PC',event_key:'点值',
          otype:item.type,p:item.place,cid:item.category,source:'无',atp:item.articleType,tagID:'无',sourcePage:item.url,sourceMode:'无'};
        const response = await officialData(account,'https://zhiyou.smzdm.com/user/rating/ajax_add',{method:'POST',
          body:new URLSearchParams(form).toString(),headers:{...officialHeaders(account,item.url),Origin:new URL(item.url).origin,
            'Content-Type':'application/x-www-form-urlencoded; charset=UTF-8'}});
        if (String(response.error_code) === '1' && /^(?:已喜欢|已点值|已点赞|已经点值|重复点值)[！!。\s]*$/.test(String(response.error_msg))) {
          return {outcome:'already',detail:'官网确认此前已完成'};
        }
        accepted(response,'互动操作');
        return {detail:'官方确认互动操作'};
      }),item.title);
      if (!account.blocked && index+1 < found.ids.length) await sleep(3100);
    }
  }
  const after = await stage('互动后资产与消息',before ? async () => {
    const found = await view();
    const changes = Object.fromEntries(['point','gold','silver'].map(key => [key,found.data[key] - before.data[key]]));
    return {detail:[found.detail,businessNumbers(changes,{point:'积分变化',gold:'金币变化',silver:'碎银变化'},account)].filter(Boolean).join(' · ')};
  } : null);
  await stage('互动后总经验与近期记录',after ? async () => {
    const data = await recentExperience(account);
    const change = baseline ? ` · 变化 ${data.total - baseline.data.total}` : '';
    for (const row of data.rows) report(display(`${row.time} ${row.detail}`,account),'└─');
    return {detail:`总经验 ${data.total}${change} · 获得 ${data.rows.length} 条记录`};
  } : null);
  return {ok:counts.failed === 0 && !!before,state:counts.failed ? account.blocked || '互动结果未全部确认' : '互动回执已核对',counts};
}

async function fetchCommentText(env = process.env, report = ignore) {
  const explicit = env.SMZDM_COMMENT_TEXT;
  if (explicit !== undefined && explicit.trim()) {
    if ([...explicit].length > 280 || /[\0\u202a-\u202e\u2066-\u2069]/i.test(explicit)) throw new Error('显式评论文案超长或含控制字符');
    return explicit;
  }
  const {text,error} = await qinglongRandomText({fallbacks:[LOCAL_COMMENT_FALLBACK],dryRun:isDry(env)});
  if (!isDry(env)) report(error ? '共享文案暂不可用，已使用本地备用文案' : '已取得共享文案', error ? '⚠️' : '└─');
  return text;
}


async function discoverCommentArticles(account,count) {
  const page = 30 + crypto.randomInt(71);
  const url = `https://faxian.smzdm.com/h1s0t0f37c0p${page}/`;
  const list = await official(account,url,{headers:{Accept:'text/html',Referer:'https://www.smzdm.com/jingxuan/','User-Agent':'Mozilla/5.0'}});
  const ids = [...new Set(Array.from(list.text.matchAll(/\/p\/(\d{5,24})\b/g), match => match[1]))];
  if (!ids.length) throw new Error('发现频道未返回文章');
  return ids.slice(0,count);
}

async function postComment(account,article,content) {
  const url = new URL('/user/comment/ajax_set_comment','https://zhiyou.smzdm.com');
  const callback = `smzdmComment_${Date.now()}_${crypto.randomInt(1_000_000)}`;
  url.search = new URLSearchParams({callback,type:'3',pid:article,parentid:'0',vote_id:'0',vote_type:'',vote_group:'',content,_:String(Date.now())});
  const headers = officialHeaders(account,'https://zhiyou.smzdm.com/user/submit/');
  accepted(await officialData(account,url,{method:'GET',headers},callback),'公开评论');
  return {detail:'官方确认评论，文案未写入日志'};
}

async function runComments(account, env, report = ignore, record = ignore) {
  const {stage,counts} = stageRecorder(account,report,record);
  const requested = commentCount(env);
  const entries = await stage('发现频道评论列表',async () => {
    const ids = await discoverCommentArticles(account,requested);
    return {ids,detail:`找到 ${ids.length} 条有效文章`};
  });
  if (!entries) await stage('公开评论');
  for (const [index,id] of (entries?.ids || []).entries()) {
    await stage(`公开评论 ${index+1}/${entries.ids.length}`,() => actionOnce(account,`comment:${id}`,async () => {
      const text = await fetchCommentText(env,report);
      return postComment(account,id,text);
    }),'公开评论');
    if (!account.blocked && index+1 < entries.ids.length) await sleep(4000 + crypto.randomInt(6001));
  }
  return {ok:counts.failed === 0,state:counts.failed ? account.blocked || '部分评论未确认' : '公开评论回执已核对',counts};
}


function notifier(env = process.env) {
  const roots = [env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  for (const root of roots) {
    const file = path.join(root, 'sendNotify.js');
    if (!fs.existsSync(file)) continue;
    try {
      const loaded = require(file);
      const send = loaded.sendNotify || loaded;
      if (typeof send === 'function') return send;
    } catch { /* notification cannot alter the business result */ }
  }
  return null;
}

function globMatch(value, pattern) {
  const escaped = String(pattern).replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*').replace(/\?/g, '.');
  return new RegExp(`^${escaped}$`, 'i').test(value);
}

function notificationSelected(env = process.env) {
  if (env.QINGLONG_NOTIFY_SCRIPTS === undefined) return true;
  const selectors = String(env.QINGLONG_NOTIFY_SCRIPTS).split(/[,;\s]+/).map((value) => value.trim()).filter(Boolean);
  if (!selectors.length) return false;
  const invoked = path.resolve(process.argv[1] || 'candidate.js');
  const basename = path.basename(invoked);
  const normalized = invoked.replaceAll('\\', '/');
  const identities = ['ac10a6e47692bf1f', '621df252c315f2d1', '4f26bcb78ce19f2c', '7777d05e3180a3fc', '356ce64d45cd5e6e', 'scripts/polymerization.js', 'polymerization.js', 'daily.js', 'polymerization/daily.js', 'checkin/daily.js', 'scripts/smzdm_checkin.js', 'smzdm_checkin.js', basename, normalized];
  return selectors.some((selector) => selector === '*' || identities.some((identity) => globMatch(identity, selector)));
}

function taskCounts() {
  return {success: 0, already_complete: 0, skipped: 0, failed: 0};
}

function createTaskSummary() {
  const task_details = Object.fromEntries(TASK_NAMES.map((name) => [name, taskCounts()]));
  const task_results = [];
  return {task_details, task_results};
}

function accountRecorder(summary, account) {
  const counts = taskCounts();
  function record(name, outcome, detail) {
    if (outcome) {
      counts[outcome]++;
      summary.task_details[name][outcome]++;
    }
    if (detail) summary.task_results.push({account, task: name, detail: [...detail].slice(0, 180).join('')});
  }
  return {record, counts};
}

function totalFields({success, already_complete, skipped, failed}) {
  return {tasks_total: success + already_complete + skipped + failed, tasks_success: success,
    tasks_already: already_complete, tasks_skipped: skipped, tasks_failed: failed};
}

function notificationBody(summary) {
  const lines = [`账号总数 ${summary.accounts_total}，成功 ${summary.accounts_success}，失败 ${summary.accounts_failed}。`,
    `已完成 ${summary.accounts_already || 0}，跳过 ${summary.accounts_skipped || 0}。`];
  const resultsByTask = new Map();
  for (const entry of summary.task_results || []) {
    const entries = resultsByTask.get(entry.task) || [];
    entries.push(`${entry.account === null ? '配置' : `账号 ${entry.account}`}：${entry.detail}`);
    resultsByTask.set(entry.task, entries);
  }
  for (const [name, counts] of Object.entries(summary.task_details || {})) {
    if (!Object.values(counts).some(Boolean)) continue;
    lines.push(`${name}  成功 ${counts.success}，已完成 ${counts.already_complete}，跳过 ${counts.skipped}，失败 ${counts.failed}`);
    lines.push(...(resultsByTask.get(name) || []));
  }
  return lines.join('\n');
}

async function sendNotification(summary, env = process.env, content = notificationBody(summary)) {
  if (env.QINGLONG_NOTIFY !== undefined && /^(0|false|no|off)$/i.test(env.QINGLONG_NOTIFY.trim())) return '已关闭';
  if (isDry(env)) return '离线预演：已生成脱敏通知，未调用联网组件';
  if (!notificationSelected(env)) return '已按脚本列表关闭';
  const outcomes = [];
  const api = typeof QLAPI !== 'undefined' ? QLAPI : globalThis.QLAPI;
  const systemNotify = typeof api?.systemNotify === 'function' ? api.systemNotify.bind(api) : null;
  const send = systemNotify || notifier(env);
  if (send) {
    try {
      let timer;
      try {
        const delivered = await Promise.race([Promise.resolve().then(() => send(NAME, content)),
          new Promise((_, reject) => { timer = setTimeout(() => reject(new Error('通知超时')), TIMEOUT_MS); })]);
        if (delivered === false) throw new Error('通知失败');
      } finally { clearTimeout(timer); }
      return systemNotify ? '发送成功（QLAPI.systemNotify）' : '发送成功（青龙）';
    } catch { outcomes.push('青龙发送失败'); }
  } else outcomes.push('通知组件不可用');
  if (String(env.PUSHPLUS_TOKEN || '').trim()) {
    try {
      const response = await fetchLimited('https://www.pushplus.plus/send', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({token: env.PUSHPLUS_TOKEN.trim(), title: NAME, content}),
      });
      if (response.status !== 200 || Number(JSON.parse(response.text)?.code) !== 200) throw new Error('推送未确认');
      return '发送成功（PushPlus）';
    } catch { outcomes.push('PushPlus 发送失败'); }
  }
  if (String(env.SENDKEY || '').trim()) {
    try {
      const response = await fetchLimited(`https://sctapi.ftqq.com/${encodeURIComponent(env.SENDKEY.trim())}.send`, {
        method: 'POST', headers: {'Content-Type': 'application/x-www-form-urlencoded'},
        body: new URLSearchParams({title: NAME, desp: content}).toString(),
      });
      if (response.status !== 200 || String(JSON.parse(response.text)?.code) !== '0') throw new Error('推送未确认');
      return '发送成功（Server酱）';
    } catch { outcomes.push('Server酱发送失败'); }
  }
  return outcomes.join('；');
}

function emitResult(result) { qinglongReadableLog(`BENEFIT_RESULT=${JSON.stringify(result)}`); }

async function finish(summary, code, started, env) {
  const legacy = {...summary};
  delete legacy.task_details;
  delete legacy.task_results;
  qinglongReadableLog(`BENEFIT_SUMMARY=${JSON.stringify(legacy)}`);
  const {text: footer} = await qinglongRandomText({dryRun: summary.mode === 'dry-run' || code === 2, timeoutMs: 3000});
  let notification;
  try { notification = await sendNotification(summary, env, notificationBody(summary) + '\n' + footer); }
  catch { notification = '通知组件不可用'; }
  const elapsed = Number(((Date.now() - started) / 1000).toFixed(1));
  const complete = {...summary, elapsed_seconds: elapsed, notification};
  log('生成任务总结');
  qinglongReadableLog(`\n${'═'.repeat(24)} 任务统计 ${'═'.repeat(24)}`);
  qinglongReadableLog(`账号统计  总数 ${summary.accounts_total} │ 成功 ${summary.accounts_success} │ 已完成 ${summary.accounts_already || 0} │ 跳过 ${summary.accounts_skipped || 0} │ 失败 ${summary.accounts_failed}`);
  qinglongReadableLog(`子任务统计  总数 ${summary.tasks_total} │ 成功 ${summary.tasks_success} │ 已完成 ${summary.tasks_already} │ 跳过 ${summary.tasks_skipped} │ 失败 ${summary.tasks_failed}`);
  qinglongReadableLog(`通知状态  ${notification}`);
  qinglongReadableLog(`总耗时    ${elapsed.toFixed(1)} 秒`);
  qinglongReadableLog(`完成时间  ${now()}`);
  qinglongReadableLog(`最终状态  ${code === 0 ? (summary.mode === 'dry-run' ? '预演通过' : '全部成功') : '失败'}`);
  qinglongReadableLog('═'.repeat(62));
  if (summary.mode === 'dry-run' && code === 0) qinglongReadableLog('DRY_RUN_OK: no business or notification requests');
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify(complete)}`);
  qinglongReadableLog(footer);
  process.exitCode = code;
}

function plannedInteraction(mode) {
  if (mode === 'none') return [];
  const [, , valueList, value, articleList, article] = INTERACTION_TASKS;
  const kinds = [];
  if (mode === 'value' || mode === 'both') kinds.push(valueList, ...Array(7).fill(value));
  if (mode === 'article' || mode === 'both') kinds.push(articleList, ...Array(7).fill(article));
  return [...INTERACTION_TASKS.slice(0, 2), ...kinds, ...INTERACTION_TASKS.slice(-2)];
}

function plannedTasks(env, action) {
  const names = ['规范会话核对'];
  if (action === 'checkin' || action === 'all') {
    const mode = tokenMode(env);
    if (mode === 'robot') names.push('获取 Robot Token');
    if (mode !== 'web') names.push('签到卡片', ...APP_TASKS);
    if (mode === 'web' || mode === 'dual') names.push(...WEB_TASKS);
  }
  if (action === 'lottery' || action === 'all') {
    const campaigns = truthy(env.SMZDM_LOTTERY_LIFE) ? LOTTERY_NAMES : LOTTERY_NAMES.slice(0, 2);
    for (const name of campaigns) names.push(`${name}查询`, `${name}抽奖`);
  }
  if (action === 'upstream-lottery') names.push('固定活动抽奖');
  if (action === 'legacy-combo') names.push('获取 Robot Token', '签到卡片', ...APP_TASKS, ...WEB_TASKS, '显式活动抽奖');
  names.push(...plannedInteraction(interactionMode(env)));
  if (commentEnabled(env)) names.push(COMMENT_TASKS[0], ...Array(commentCount(env)).fill(COMMENT_TASKS[1]));
  return names;
}

async function run(env = process.env) {
  const started = Date.now();
  const dryRun = truthy(env.SMZDM_DRY_RUN) || (String(env.SMZDM_ACTION).trim().toLowerCase() === 'legacy-combo' && truthy(env.DAILY_DRY_RUN));
  const taskSummary = createTaskSummary();
  let accounts, action, delayPlan, plan, outputState;
  try {
    action = taskAction(env);
    accounts = parseAccounts(env);
    delayPlan = randomDelayPlan(env, dryRun);
    plan = plannedTasks(env, action);
    outputState = stateDirectory(env);
  } catch (error) {
    const {record, counts} = accountRecorder(taskSummary, null);
    record('参数校验', 'failed', error.message);
    qinglongReadableLog('🛍️ ' + NAME); qinglongReadableLog('═'.repeat(62));
    qinglongReadableLog(`开始时间  ${now()}\n运行模式  配置检查\n账号数量  0`);
    log(`[1/1] 参数校验失败：${error.message}`, '❌');
    return finish({execution: 'failed', mode: 'configuration', accounts_total: 0, accounts_success: 0, accounts_failed: 0,
      accounts_pending_confirmation: 0, ...totalFields(counts), ...taskSummary}, 2, started, env);
  }
  qinglongReadableLog('🛍️ ' + NAME); qinglongReadableLog('═'.repeat(62));
  qinglongReadableLog(`开始时间  ${now()}\n运行模式  ${dryRun ? '离线预演' : '正式执行'}\n账号数量  ${accounts.length}`);
  qinglongReadableLog('═'.repeat(62));
  if (delayPlan.enabled) {
    if (dryRun) log(`随机启动延迟已启用，正式运行最多等待 ${delayPlan.maximum} 秒；离线预演不等待`, '⏭️');
    else if (delayPlan.seconds > 0) {
      log(`随机启动延迟已启用，本次等待 ${delayPlan.seconds} 秒（上限 ${delayPlan.maximum} 秒）`, '⏱️');
      await new Promise((resolve) => setTimeout(resolve, delayPlan.seconds * 1000));
    } else log('随机启动延迟已启用，本次无需等待', '⏭️');
  }
  const results = [];
  for (let i = 0; i < accounts.length; i += 1) {
    const {record, counts} = accountRecorder(taskSummary, i + 1);
    const label = `账号 ${String(i + 1).padStart(2, '0')}`;
    const accountStarted = Date.now();
    qinglongReadableLog('');
    log(`${label}：[1/4] 校验账号参数`); log(`${label}：参数检查完成（内容已隐藏），用时 0.0 秒`, '└─');
    let result;
    if (accounts[i].configurationError) {
      result = {ok: false, configurationError: true, state: accounts[i].configurationError};
      record('参数校验', 'failed', result.state);
      for (const name of new Set(plan)) record(name, 'skipped');
      log(`${label}：${result.state}`, '❌');
    } else if (dryRun) {
      log(`${label}：[2/4] 规划签到请求`); log(`${label}：离线预演，未发出网络请求，用时 0.0 秒`, '⏭️');
      log(`${label}：[3/4] 规划奖励、概览与经验查询`); log(`${label}：离线预演，未发出网络请求，用时 0.0 秒`, '⏭️');
      log(`${label}：互动开关 ${interactionMode(env)}（离线预演不查询列表、不提交互动）`, '└─');
      log(`${label}：评论开关 ${commentEnabled(env) ? `开启，计划 ${commentCount(env)} 条（离线预演不访问一言或评论接口）` : '关闭（默认）'}`, '└─');
      if (action === 'upstream-lottery') log(`${label}：固定活动仅规划一次 POST，不访问网络、不执行签到或会员转盘`, '⏭️');
      log(`${label}：任务开关 ${action}，计划 ${plan.length} 个步骤上限（互动按实际列表长度执行）；抽奖与评论仅在显式选择后执行`, '└─');
      record('参数校验', 'success');
      for (const name of plan) record(name, 'skipped');
      result = {ok: true, state: '预演通过'};
    } else {
      record('参数校验', 'success');
      accounts[i].userAgentOverride = env.SMZDM_USER_AGENT_APP?.trim();
      accounts[i].stateDirectory = outputState;
      log(`${label}：[2/4] 执行所选业务任务`);
      try {
        const report = (message, icon) => log(`${label}：${message}`, icon);
        const stage = stageRecorder(accounts[i],report,record).stage;
        await stage('规范会话核对',() => signIdentity(accounts[i]));
        if (action === 'legacy-combo') result = await runLegacy(accounts[i], env, report, record);
        else if (action === 'upstream-lottery') result = await runUpstreamLottery(accounts[i], env, report, record);
        else if (action === 'lottery') result = await runLottery(accounts[i], env, report, record);
        else {
          const mode = tokenMode(env);
          if (mode === 'web') result = await runWeb(accounts[i], report, record);
          else {
            result = await runLive(accounts[i], env.SMZDM_USER_AGENT_APP, report, env, record);
            if (mode === 'dual') {
              const web = await runWeb(accounts[i], report, record, {write:false});
              result.ok = result.ok && web.ok;
              result.state = result.ok ? 'App 签到与网页状态均已验证' : '部分签到通道失败';
            }
          }
          if (action === 'all') {
            const lottery = await runLottery(accounts[i], env, report, record);
            result.ok = result.ok && lottery.ok;
            result.state = result.ok ? '签到与抽奖均已验证' : '部分任务失败';
          }
        }
        if (interactionMode(env) !== 'none') {
          const interaction = await runInteraction(accounts[i], env, report, record);
          result.ok = result.ok && interaction.ok;
          if (!result.ok) result.state = '部分任务失败';
        }
        if (commentEnabled(env)) {
          const comments = await runComments(accounts[i], env, report, record);
          result.ok = result.ok && comments.ok;
          if (!result.ok) result.state = '部分任务失败';
        }
      } catch (error) {
        result = {ok: false, state: error?.name === 'AbortError' ? '请求超时' : '网络或处理异常'};
        record('执行异常', 'failed', result.state);
      }
      if (accounts[i].blocked) result = {...result,ok:false,state:accounts[i].blocked};
      log(`${label}：${result.state}`, result.ok ? '✅' : '❌');
      log(`${label}：[3/4] 核对业务结果`);
      for (const warning of result.warnings || []) log(`${label}：${warning}`, '⚠️');
    }
    log(`${label}：[4/4] 生成账号结果`);
    const totals = totalFields(counts);
    emitResult({account: i + 1, execution: result.ok ? 'ok' : 'failed', status: result.state});
    log(`${label}：总任务 ${totals.tasks_total} │ 成功 ${counts.success} │ 已完成 ${counts.already_complete} │ 跳过 ${counts.skipped} │ 失败 ${counts.failed} │ 用时 ${((Date.now() - accountStarted) / 1000).toFixed(1)} 秒`, '└─');
    results.push({ok: result.ok, configurationError: result.configurationError,
      already: result.sign_status === '今日已签到', skipped: dryRun,
      reward_status: result.reward_status, extra_reward_status: result.extra_reward_status});
  }
  const failures = results.filter((r) => !r.ok).length;
  const counts = taskCounts();
  for (const details of Object.values(taskSummary.task_details)) {
    for (const outcome of Object.keys(counts)) counts[outcome] += details[outcome];
  }
  return finish({
    execution: failures ? 'failed' : 'ok', mode: dryRun ? 'dry-run' : 'live',
    accounts_total: accounts.length, accounts_success: results.filter(r => r.ok && !r.skipped && !r.already).length,
    accounts_failed: failures, accounts_skipped: results.filter(r => r.skipped).length, accounts_already: results.filter(r => r.ok && r.already).length,
    accounts_pending_confirmation: results.filter((r) => r.reward_status === 'pending_confirmation' || r.extra_reward_status === 'pending_confirmation').length,
    ...totalFields(counts), ...taskSummary,
  }, failures ? (results.some((r) => r.configurationError) ? 2 : 1) : 0, started, env);
}

if (require.main === module) run().catch(async () => {
  const started = Date.now();
  const summary = createTaskSummary();
  const {record, counts} = accountRecorder(summary, null);
  record('执行异常', 'failed', '任务异常终止');
  await finish({execution: 'failed', mode: truthy(process.env.SMZDM_DRY_RUN) ? 'dry-run' : 'live',
    accounts_total: 0, accounts_success: 0, accounts_failed: 0, accounts_pending_confirmation: 0,
    ...totalFields(counts), ...summary}, 1, started, process.env);
});

module.exports = {runUpstreamLottery, webCurrent, runWeb, interactionMode, webAssets, recentExperience, runInteraction, commentEnabled, commentCount, fetchCommentText, runComments, tokenMode, robotRequest, fetchLimited, runLive, display, activityId, lotteryPayload, taskAction, runLottery, accountLines, randomDelayPlan, apiFailure, cookieValue, parseAccounts, profile, queryFailure, requestProfile, run, runAccount, signedForm, signResult, notificationSelected, sendNotification};

