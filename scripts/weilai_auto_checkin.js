// name: 蔚来APP每日签到
// cron: 8 9 * * *
// publish-path: scripts/weilai_auto_checkin.js
// SPDX-License-Identifier: MIT
/**
 * 蔚来 APP 每日签到 · 青龙独立维护版
 *
 * 上游：zzhCloud/weilai-auto-checkin · weilai-auto-checkin.js（融合版）
 * 仓库：https://github.com/zzhCloud/weilai-auto-checkin
 * 分支：main
 * 提交：1c836570c573f19cc595ace7f4f2fbbfa7aeef37
 * 授权：MIT
 *
 * 同产品参考：weilai-auto-checkin.js（融合版）、weilai-checkin.js、weilai-token-capture.js。
 * 上述 Surge 脚本原署名：GitHub Community，版本分别为 v2.0.2、v1.2.0、v1.0.0。
 * 来源仓库原注记：https://github.com/yourusername/weilai-auto-checkin
 * 合并来源：daeryou1/nio-checkin-generic · checkin.py（MIT）
 * https://github.com/daeryou1/nio-checkin-generic
 * 提交：47df8bbe21c608170af21fef82b14f155673ca6d
 *
 * 账号配置：本人在蔚来 APP 或官方网页登录后，复制发向官方签到网关的
 * Authorization 请求头。WEILAI_TOKEN 与 NIO_AUTH 各按每个非空行一个账号填写，
 * 可填完整 Bearer 请求头或裸令牌。WEILAI_TOKEN 还支持备注|凭据，只按首个竖线拆分。
 * 青龙每天只保留本文件的 8 9 * * * 调度；迁移时停用旧 Python 任务，保留其 NIO 参数。
 * 详细参数见交付契约。使用 --help 查看命令；WEILAI_DRY_RUN=1 或 NIO_DRY_RUN=1 离线预演。
 * 本地状态保存当天的官方回执或未确认请求。已发布来源没有只读的官方状态接口。
 *
 * MIT License
 *
 * Copyright (c) 2024 蔚来自动签到脚本
 * Copyright (c) 2026 nio-checkin contributors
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
 */
'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-notification-tasks: 每日签到,状态查询,解析自检

// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "蔚来APP每日签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["WEILAI_DRY_RUN"] || ''));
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

const assert = require('node:assert/strict');
const { createHash, randomUUID } = require('node:crypto');
const { execFile } = require('node:child_process');
const fs = require('node:fs');
const https = require('node:https');
const path = require('node:path');
const { parseArgs } = require('node:util');
const zlib = require('node:zlib');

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

const TITLE = '蔚来APP每日签到';
const CATALOG_ID = '276c7c90b90de432';
const INCOMING_ID = '2a402fcef3686062';
const CREDENTIAL_ENV = 'WEILAI_TOKEN';
const CREDENTIAL_ALIASES = ['WEILAI_AUTHORIZATION', 'weilai'];
const ENDPOINT = 'https://gateway-front-external.nio.com/moat/10086/c/award_cn/checkin';
const UA_PREFIX = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 ';
const UA_SUFFIX = '; OS:iOS) webview/lg _dsbridge';
const WEILAI_UA = UA_PREFIX + 'NIOAppCN/5.48.5 (com.do1.WeiLaiApp; build:2549' + UA_SUFFIX;
const NIO_UA = UA_PREFIX + 'NIOAppCN/6.10.0 (com.do1.WeiLaiApp; build:2682' + UA_SUFFIX;
const ALREADY_CODES = ['credit_limit_reached', 'already_checked_in', 'repeat_checkin'];
const AUTH_CODES = ['unauthorized', 'token_expired', 'invalid_token', 'not_login', 'auth_failed'];
const DONE = new Set(['success', 'already']);
const TASKS = ['每日签到', '状态查询', '解析自检'];
const OUTCOMES = {
  success: '✅ 成功',
  already_complete: '☑️ 已完成',
  skipped: '⏭️ 跳过',
  failed: '❌ 失败',
};
const EMPTY_COUNTS = { success: 0, already_complete: 0, skipped: 0, failed: 0 };
const SHANGHAI = 'Asia/Shanghai';
const DATE = new Intl.DateTimeFormat('sv-SE', { timeZone: SHANGHAI, dateStyle: 'short' });
const CLOCK = new Intl.DateTimeFormat('sv-SE', { timeZone: SHANGHAI, timeStyle: 'medium' });
const stamp = (date = new Date()) => `${DATE.format(date)} ${CLOCK.format(date)}`;
const isoCN = (date = new Date()) => stamp(date).replace(' ', 'T') + '+08:00';
const dayCN = (date = new Date()) => DATE.format(date);
const log = (message) => qinglongReadableLog(`[${CLOCK.format(new Date())}] ${message}`);
const enabled = (value) => /^(1|true|yes|on)$/i.test(String(value ?? '').trim());
const disabled = (value) => /^(0|false|no|off)$/i.test(String(value ?? '').trim());
const digest = (value) => createHash('sha256').update(value).digest('hex');
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const isObject = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const secrets = new Set();
const CONTROL = /[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/u;
const SENSITIVE_TEXT = /\bbearer\s+\S+|(?:\b(?:authorization|cookie|(?:access_?|refresh_?)?token|session(?:_?id)?|device_?id|signature)\b|手机号|令牌|签名)["']?\s*[:=：]|\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_.-]+|https?:\/\//i;
const PHONE = /(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)/;

function remember(value) {
  if (typeof value === 'string' && value) secrets.add(value);
}

function publicText(value, { uid = false, limit = 160 } = {}) {
  if (Number.isSafeInteger(value) && value >= 0) value = String(value);
  if (typeof value !== 'string' || !value.trim() || value.length > limit) return '';
  if (CONTROL.test(value) || SENSITIVE_TEXT.test(value) || (!uid && PHONE.test(value))) return '';
  for (const secret of secrets) {
    if (value.includes(secret)) return '';
  }
  return value;
}

function numberSetting(value, fallback, min, max, clamp = false) {
  if (!/^[+-]?\d+$/.test(String(value ?? '').trim())) return fallback;
  const n = Number(value);
  if (!Number.isSafeInteger(n)) return fallback;
  if (clamp) return Math.max(min, Math.min(max, n));
  return n >= min && n <= max ? n : fallback;
}

function readCredentialRaw() {
  for (const name of [CREDENTIAL_ENV, ...CREDENTIAL_ALIASES]) {
    if (process.env[name]?.trim()) return process.env[name];
  }
  return '';
}

function normalizeAuthorization(raw) {
  const token = typeof raw === 'string' ? raw.trim() : '';
  if (!token || /^Bearer$/i.test(token)) return '';
  return 'Bearer ' + token.replace(/^Bearer\s+/i, '');
}

function credential(raw, canonical) {
  const authorization = normalizeAuthorization(raw);
  const token = authorization.slice(7);
  remember(authorization);
  remember(token);
  const valid = /^[!-~]+$/.test(token) &&
    (!canonical || (token.length >= 8 && !/请替换|your[_-]?token|changeme/i.test(token)));
  return { authorization, valid };
}

function parseAccounts(raw) {
  return String(raw ?? '').split(/\r?\n/).map((line) => line.trim()).filter(Boolean).map((line, index) => {
    const pipe = line.indexOf('|');
    const label = pipe > 0 ? line.slice(0, pipe).trim() : '';
    return {
      ...credential(pipe > 0 ? line.slice(pipe + 1) : line, true),
      index: index + 1,
      label,
    };
  });
}

function readOptional(file) {
  try {
    return fs.readFileSync(file, 'utf8');
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
    return null;
  }
}

function loadNioSettings(directory) {
  const settings = Object.create(null);
  for (const line of (readOptional(path.join(directory, '.env')) || '').split(/\r?\n/)) {
    const divider = line.indexOf('=');
    if (divider < 0) continue;
    const name = line.slice(0, divider).trim();
    if (/^NIO_[A-Z_]+$/.test(name)) {
      settings[name] = line.slice(divider + 1).trim().replace(/^(['"])(.*)\1$/, '$2');
    }
  }
  for (const [name, value] of Object.entries(process.env)) {
    if (name.startsWith('NIO_')) settings[name] = value;
  }
  return settings;
}

function readObject(file) {
  const raw = readOptional(file);
  if (raw === null) return {};
  const value = JSON.parse(raw);
  if (!isObject(value)) throw new Error('invalid-config');
  return value;
}

function readAccountItems(directory) {
  const raw = readOptional(path.join(directory, 'accounts.json'));
  if (raw === null) return [];
  const value = JSON.parse(raw);
  const items = Array.isArray(value) ? value : value?.accounts;
  if (!Array.isArray(items)) throw new Error('invalid-accounts');
  return items;
}

function stateDirectory(directory, settings) {
  const configured = settings.NIO_DATA_DIR?.trim();
  if (configured) return configured;
  const config = readObject(path.join(directory, 'config.json'));
  if (config.data_dir !== undefined && typeof config.data_dir !== 'string') throw new Error('invalid-data-dir');
  return config.data_dir?.trim() || path.join(directory, 'data');
}

function loadNioAccounts(directory, settings, dataDir) {
  let items = [];
  let fileError = false;
  try {
    items = readAccountItems(directory);
  } catch {
    fileError = true;
  }
  for (const [index, token] of (settings.NIO_AUTH || '').split(/\r?\n/).entries()) {
    if (token.trim()) items.push({ auth: token, alias: settings.NIO_ALIAS?.trim() || `NIO${index + 1}` });
  }
  if (!items.length) return { accounts: [], error: fileError };
  const accounts = items.map((entry) => {
    const item = isObject(entry) ? entry : {};
    const alias = item.alias || item.name || 'NIO';
    const auth = credential(item.auth, false);
    const ua = item.ua || settings.NIO_UA || NIO_UA;
    const label = typeof alias === 'string' ? alias : 'NIO';
    return {
      authorization: auth.authorization,
      labels: [label],
      dataDir,
      valid: auth.valid && typeof ua === 'string' && /^[ -~]+$/.test(ua) && Boolean(ua.trim()),
      nio: { label, ua, notifyDaily: enabled(settings.NIO_NOTIFY_DAILY) },
    };
  });
  return { accounts, error: fileError };
}

function mergeAccounts(canonical, incoming) {
  const merged = [];
  const byAuth = new Map();
  for (const account of [...canonical, ...incoming]) {
    const existing = account.valid && byAuth.get(account.authorization);
    if (existing) {
      existing.labels.push(...account.labels);
      if (!existing.nio && account.nio) existing.nio = account.nio;
      continue;
    }
    merged.push(account);
    if (account.valid) byAuth.set(account.authorization, account);
  }
  return merged;
}

function safeStat(value) {
  if (typeof value === 'string' && /^\d{1,16}$/.test(value)) value = Number(value);
  return Number.isSafeInteger(value) && value >= 0 ? value : undefined;
}

function firstStat(sources, keys) {
  for (const source of sources) {
    for (const key of keys) {
      const count = safeStat(source?.[key]);
      if (count !== undefined) return count;
    }
  }
  return undefined;
}

function extractCheckinStats(result) {
  const data = result?.data;
  const sources = [data?.stats, data, data?.award_info, result];
  return {
    continuousDays: firstStat(sources, ['continuous_checkin_days', 'continuousDays', 'consecutive_days', 'continuous_days', 'consecutive']),
    accumulateDays: firstStat(sources, ['accumulate_days', 'accumulateDays', 'total_days', 'total']),
    checkinTime: data?.stats?.checkin_time || data?.checkin_time || '',
    tip: typeof data?.tip === 'string' ? data.tip : '',
  };
}

function formatCheckinTime(timestamp) {
  if (typeof timestamp !== 'number' && !(typeof timestamp === 'string' && /^\d+$/.test(timestamp))) return '';
  const value = Number(timestamp);
  const millis = value >= 1e12 ? value : value * 1000;
  return value > 0 && Number.isFinite(new Date(millis).getTime()) ? stamp(new Date(millis)) : '';
}

function publicIdentity(result) {
  const data = result.data;
  const fields = [
    'nickname', 'nick_name', 'nickName', 'username', 'user_name', 'userName', 'display_name',
    'displayName', 'name', 'public_uid', 'publicUid', 'uid',
  ];
  for (const source of [data?.user, data?.account, data?.profile, data, result.user, result.account, result.profile, result]) {
    if (!isObject(source)) continue;
    for (const field of fields) {
      const value = publicText(source[field], { uid: ['public_uid', 'publicUid', 'uid'].includes(field) });
      if (value) return value;
    }
  }
  return '';
}

function interpretCheckin(response) {
  const status = response.statusCode;
  if (status === 401 || status === 403) throw new Error('auth');
  if (status === 429) throw new Error('rate-limit');
  if (status !== 200) throw new Error(`http-${status}`);
  let result;
  try {
    result = JSON.parse(response.text);
  } catch {
    throw new Error('non-json');
  }
  if (!isObject(result)) throw new Error('invalid-body');
  const code = result.result_code;
  const checked = result.data?.checked_in === true;
  if (AUTH_CODES.includes(code)) {
    const error = new Error('auth');
    error.identity = publicIdentity(result);
    throw error;
  }
  const already = ALREADY_CODES.includes(code);
  const success = code === 'success';
  const checkedField = result.data?.checked_in;
  const responseState = typeof result.status === 'string' ? result.status.trim().toLowerCase() : '';
  const contradictory = result.success === false || Boolean(result.error) ||
    ['failed', 'failure', 'error', 'unauthorized', 'denied', 'forbidden'].includes(responseState) ||
    (checkedField !== undefined && typeof checkedField !== 'boolean') ||
    ((already || success) && checkedField === false);
  const state = contradictory ? null :
    already ? 'alreadyComplete' : success ? 'success' :
      code === undefined && checked ? 'alreadyComplete' : null;
  if (!state) {
    const error = new Error('business');
    error.detail = publicText(result.message || result.error || code);
    error.identity = publicIdentity(result);
    throw error;
  }
  const stats = extractCheckinStats(result);
  return {
    state,
    result,
    identity: publicIdentity(result),
    streak: stats.continuousDays,
    total: stats.accumulateDays,
    time: formatCheckinTime(stats.checkinTime),
    tip: publicText(stats.tip),
  };
}

function request(url, { method = 'GET', headers = {}, body, timeout, limit }) {
  return new Promise((resolve, reject) => {
    const req = https.request(url, { method, headers, agent: false, rejectUnauthorized: true }, (res) => {
      let size = 0;
      const chunks = [];
      res.on('data', (chunk) => {
        size += chunk.length;
        if (size > limit) {
          finish(new Error('response-too-large'));
          req.destroy();
          return;
        }
        chunks.push(chunk);
      });
      res.on('aborted', () => finish(new Error('network-error')));
      res.on('error', () => finish(new Error('network-error')));
      res.on('end', () => {
        const decoders = { gzip: zlib.gunzipSync, deflate: zlib.inflateSync, br: zlib.brotliDecompressSync };
        const encoding = (res.headers['content-encoding'] || 'identity').toLowerCase();
        let data = Buffer.concat(chunks);
        if (encoding !== 'identity') {
          try {
            data = decoders[encoding](data, { maxOutputLength: limit });
          } catch {
            finish(new Error('response-encoding'));
            return;
          }
        }
        finish(null, { statusCode: res.statusCode, headers: res.headers, text: data.toString('utf8') });
      });
    });
    const timer = setTimeout(() => {
      finish(new Error('timeout'));
      req.destroy();
    }, timeout);
    function finish(error, response) {
      clearTimeout(timer);
      if (error) reject(error);
      else resolve(response);
    }
    req.on('error', (error) => finish(
      ['timeout', 'response-too-large'].includes(error.message) ? error : new Error('network-error')
    ));
    req.end(body);
  });
}

function checkinRequest(account, clock = Date.now()) {
  const nio = account.canonical ? null : account.nio;
  const url = new URL(ENDPOINT);
  const body = 'event=checkin';
  url.searchParams.set('app_id', '10086');
  url.searchParams.set('timestamp', String(nio ? Math.floor(clock / 1000) : clock));
  const headers = {
    authorization: account.authorization,
    'content-type': 'application/x-www-form-urlencoded',
    'content-length': String(Buffer.byteLength(body)),
    accept: 'application/json',
    'user-agent': nio?.ua || WEILAI_UA,
  };
  if (!nio) Object.assign(headers, {
    authority: url.hostname,
    accept: 'application/json, text/plain, */*',
    'sec-fetch-site': 'cross-site',
    priority: 'u=3, i',
    'accept-language': 'zh-CN,zh-Hans;q=0.9',
    'accept-encoding': 'gzip, deflate, br',
    'sec-fetch-mode': 'cors',
    origin: 'null',
    'sec-fetch-dest': 'empty',
  });
  return {
    url, method: 'POST', body, headers,
    timeout: nio ? 8000 : numberSetting(process.env.WEILAI_TIMEOUT_MS, 15000, 1000, 60000),
    limit: nio ? 65536 : 1024 * 1024,
  };
}

function errorDetail(error) {
  const reasons = {
    auth: '认证失败，请重新登录蔚来并获取凭据',
    'rate-limit': '服务端仍在限流',
    timeout: '请求超时',
    'network-error': '网络或响应读取失败',
    'response-too-large': '响应超出大小限制',
    'response-encoding': '无法解码响应',
    'non-json': '签到接口返回非 JSON',
    'invalid-body': '签到响应结构无效',
    business: '接口未确认签到',
  };
  if (error.message === 'business' && error.detail) return `${reasons.business}（${error.detail}）`;
  if (/^http-[1-5]\d\d$/.test(error.message)) return `签到接口返回 HTTP ${error.message.slice(5)}`;
  return reasons[error.message] || '请求异常';
}

async function performCheckin(account) {
  const retries = account.canonical ? numberSetting(process.env.WEILAI_MAX_RETRIES, 3, 0, 5) : 2;
  for (let attempt = 0; attempt <= retries; attempt++) {
    const start = Date.now();
    let response;
    try {
      const options = checkinRequest(account);
      response = await request(options.url, options);
      const { result: _raw, ...result } = interpretCheckin(response);
      log(`  请求 ${attempt + 1}/${retries + 1} · HTTP ${response.statusCode} · 接口已确认 · 耗时 ${Date.now() - start}ms`);
      return { ...result, outcome: result.state === 'success' ? 'success' : 'already_complete', detail: result.state === 'success' ? '签到已确认' : '今日已签到' };
    } catch (error) {
      const detail = errorDetail(error);
      log(`  ⚠️ 请求 ${attempt + 1}/${retries + 1} · ${detail} · 耗时 ${Date.now() - start}ms`);
      if (error.message !== 'rate-limit' || attempt >= retries) {
        return {
          outcome: 'failed', detail, identity: error.identity,
          authFailed: error.message === 'auth', limited: error.message === 'rate-limit',
        };
      }
      const retryAfter = response?.headers['retry-after'];
      const wait = numberSetting(retryAfter, 60, 1, 120, true) * 1000;
      log(`  ⏳ 官方明确限流，${wait / 1000} 秒后重试`);
      await sleep(wait);
    }
  }
}

function statePath(account) {
  return path.join(account.dataDir, `state-${digest(account.authorization)}.json`);
}

function readState(file) {
  let fd;
  try {
    fd = fs.openSync(file, fs.constants.O_RDONLY | fs.constants.O_NOFOLLOW | fs.constants.O_NONBLOCK);
  } catch (error) {
    if (error.code === 'ENOENT') return {};
    throw error;
  }
  try {
    const stat = fs.fstatSync(fd);
    if (!stat.isFile() || (stat.mode & 0o077) || (process.getuid && stat.uid !== process.getuid()) || stat.size > 65536) {
      throw new Error('unsafe-state-file');
    }
    const state = JSON.parse(fs.readFileSync(fd, 'utf8'));
    if (!isObject(state)) throw new Error('invalid-state');
    return state;
  } finally {
    fs.closeSync(fd);
  }
}

function writeJson(file, content) {
  const directory = path.dirname(file);
  const temporary = path.join(directory, `.nio-${randomUUID()}.tmp`);
  try {
    const fd = fs.openSync(temporary, 'wx', 0o600);
    try {
      fs.writeFileSync(fd, JSON.stringify(content, null, 2) + '\n');
      fs.fsyncSync(fd);
    } finally {
      fs.closeSync(fd);
    }
    fs.renameSync(temporary, file);
  } finally {
    fs.rmSync(temporary, { force: true });
  }
}

function writeHeartbeat(accounts) {
  const groups = new Map();
  for (const account of accounts) {
    if (!account.valid || !account.nio) continue;
    const directory = account.dataDir;
    if (!groups.has(directory)) groups.set(directory, []);
    let state = {};
    try {
      state = readState(statePath(account));
    } catch {
      log('  ⚠️ 心跳中省略无法读取的账号状态');
    }
    groups.get(directory).push({
      alias: publicText(account.nio.label) || `账号 ${account.index}`,
      day: /^\d{4}-\d{2}-\d{2}$/.test(state.day) ? state.day : null,
      status: ['success', 'already', 'fail', 'auth_fail', 'rate_limited', 'no_token', 'unconfirmed'].includes(state.status) ? state.status : null,
      streak: safeStat(state.streak) ?? null,
      total: safeStat(state.total) ?? null,
      last_run: /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00$/.test(state.last_run) ? state.last_run : null,
      fail_streak: safeStat(state.fail_streak) ?? 0,
    });
  }
  for (const [directory, rows] of groups) {
    try {
      fs.mkdirSync(directory, { mode: 0o700, recursive: true });
      writeJson(path.join(directory, 'heartbeat.json'), { updated: isoCN(), accounts: rows });
    } catch {
      log('  ⚠️ 无法保存本地心跳');
    }
  }
}

async function runCheckin(account, { dryRun, force }) {
  if (!account.valid) return { outcome: 'failed', detail: '凭据为空或请求头格式无效' };
  if (dryRun) {
    const policy = force ? '显式忽略当天已确认记录' : '使用当天本地回执去重';
    return { outcome: 'skipped', detail: `DRY_RUN_OK · 凭据格式通过 · ${policy} · 未请求签到接口` };
  }

  const file = statePath(account);
  const day = dayCN();
  const lock = `${file}.${day}.ql-lock`;
  try {
    fs.mkdirSync(account.dataDir, { mode: 0o700, recursive: true });
    fs.mkdirSync(lock, { mode: 0o700 });
  } catch (error) {
    const detail = error.code === 'EEXIST' ? '账号已有签到锁，已避免并发提交' : '无法建立账号签到锁';
    return { outcome: 'failed', detail };
  }
  try {
    const state = readState(file);
    const sameDay = state.day === day;
    const confirmed = sameDay && DONE.has(state.status);
    if (confirmed && !force) {
      return { outcome: 'already_complete', detail: '当天已有本地确认记录',
        streak: safeStat(state.streak), total: safeStat(state.total) };
    }
    const justBeforeMidnight = state.request_state === 'pending' &&
      Date.now() - Date.parse(state.last_run) < 10 * 60_000;
    if (justBeforeMidnight || (sameDay && ['pending', 'unconfirmed', 'auth_failed', 'rate_limited'].includes(state.request_state))) {
      return { outcome: 'failed', detail: '本账号当天已有待确认或受阻请求，请先在蔚来 App 查看状态' };
    }
    const attempts = (sameDay ? safeStat(state.attempts) || 0 : 0) + 1;
    const intent = {
      day, attempts, last_run: isoCN(),
      status: confirmed ? state.status : 'unconfirmed',
      request_state: 'pending',
      fail_streak: safeStat(state.fail_streak) || 0,
      streak: confirmed ? safeStat(state.streak) : undefined,
      total: confirmed ? safeStat(state.total) : undefined,
    };
    // Record one authorized submission before sending it. An interrupted run stays unresolved.
    writeJson(file, intent);
    const result = await performCheckin(account);
    const failed = result.outcome === 'failed';
    const requestState = failed ? result.authFailed ? 'auth_failed' : result.limited ? 'rate_limited' : 'unconfirmed' : 'confirmed';
    try {
      writeJson(file, {
        ...intent, request_state: requestState, last_run: isoCN(),
        status: failed ? confirmed ? state.status : result.authFailed ? 'auth_fail' : result.limited ? 'rate_limited' : 'unconfirmed' :
          result.outcome === 'success' ? 'success' : 'already',
        fail_streak: failed ? intent.fail_streak + 1 : 0,
        streak: result.streak ?? intent.streak,
        total: result.total ?? intent.total,
      });
    } catch {
      log('  ⚠️ 未能落盘最终回执，保留提交意图保护后续运行');
    }
    result.failStreak = failed ? intent.fail_streak + 1 : 0;
    if (failed && !result.authFailed && !result.limited) result.detail += '；请在蔚来 App 核对当日状态';
    return result;
  } catch {
    return { outcome: 'failed', detail: '无法读取状态或保存提交意图，未确认签到结果' };
  } finally {
    try {
      fs.rmdirSync(lock);
    } catch {
      log('  ⚠️ 无法释放本地签到锁');
    }
  }
}

function resultText(result) {
  const parts = [result.detail];
  if (result.time) parts.push(`签到时间 ${result.time}`);
  if (result.streak !== undefined) parts.push(`连续签到 ${result.streak} 天`);
  if (result.total !== undefined) parts.push(`累计签到 ${result.total} 天`);
  if (result.tip) parts.push(result.tip);
  return parts.join(' · ');
}

const RELEASE_NAMES = [CATALOG_ID, 'scripts/weilai_auto_checkin.js', 'weilai_auto_checkin.js', 'weilai_auto_checkin'];
const NIO_NAMES = [INCOMING_ID, 'scripts/task_2a402fce.py', 'task_2a402fce.py', 'task_2a402fce'];
const LEGACY_NAMES = ['scripts/weilai_checkin.js', 'weilai_checkin.js', 'weilai-auto-checkin.js', 'weilai'];

function notificationSelected(nioOnly = false) {
  if (disabled(process.env.QINGLONG_NOTIFY)) return false;
  if (enabled(process.env.QINGLONG_NOTIFY)) return true;
  const selectors = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (selectors === undefined) return false;
  const names = nioOnly ? [...NIO_NAMES, ...RELEASE_NAMES] :
    [...RELEASE_NAMES, ...NIO_NAMES, ...LEGACY_NAMES, path.basename(process.argv[1] || 'candidate.js'), 'candidate.js'];
  return selectors.split(/[,;\s]+/).filter(Boolean).some((selector) => {
    const pattern = selector.split(/([*?])/).map((part) => {
      if (part === '*') return '.*';
      if (part === '?') return '.';
      return part.replace(/[.\\+^$${}()|[\]]/g, '\\$&');
    }).join('');
    return names.some((name) => new RegExp(`^${pattern}$`, 'i').test(name));
  });
}

function execNotifier(executable, args, title, body) {
  const env = { ...process.env };
  for (const name of Object.keys(env)) {
    if (name.startsWith('NIO_') || [CREDENTIAL_ENV, ...CREDENTIAL_ALIASES].includes(name)) delete env[name];
  }
  return new Promise((resolve) => {
    const child = execFile(executable, args, { env, timeout: 10000, maxBuffer: 65536 },
      (error) => resolve(error?.code === 2 || error?.code === 'ENOENT' ? 'unavailable' : error ? 'failed' : 'sent'));
    child.stdin.on('error', () => {});
    child.stdin.end(JSON.stringify([title, body]));
  });
}

async function notifyPanel(body, title = TITLE) {
  const api = globalThis.QLAPI;
  if (typeof api?.systemNotify === 'function') {
    let timer;
    try {
      const result = await Promise.race([
        Promise.resolve().then(() => api.systemNotify({ title, content: body })),
        new Promise((_, reject) => { timer = setTimeout(reject, 10000); }),
      ]);
      return result === false || (typeof result?.code === 'number' && ![0, 200].includes(result.code)) ? '通知失败' : '通知已发送';
    } catch {
      return '通知失败';
    } finally {
      clearTimeout(timer);
    }
  }

  const directories = [...new Set([process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean))];
  const js = `
const fs = require('node:fs');
let api;
try { api = require(process.argv[1]); } catch { process.exit(2); }
if (typeof api.sendNotify !== 'function') process.exit(2);
const [title, body] = JSON.parse(fs.readFileSync(0, 'utf8'));
Promise.resolve().then(() => api.sendNotify(title, body)).then(
  (result) => { if (result === false) process.exitCode = 1; },
  () => { process.exitCode = 1; }
);`;
  const python = `
import importlib.util, json, sys
try:
    spec = importlib.util.spec_from_file_location('notify', sys.argv[1])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    send = getattr(module, 'send', None) or getattr(module, 'notify', None)
    if not callable(send):
        sys.exit(2)
except Exception:
    sys.exit(2)
try:
    if send(*json.load(sys.stdin)) is False:
        sys.exit(1)
except Exception:
    sys.exit(1)
`;
  for (const [file, executable, flag, code] of [
    ['sendNotify.js', process.execPath, '-e', js], ['notify.py', 'python3', '-c', python],
  ]) {
    for (const directory of directories) {
      const notifier = path.resolve(directory, file);
      if (!fs.existsSync(notifier)) continue;
      const result = await execNotifier(executable, [flag, code, notifier], title, body);
      if (result !== 'unavailable') return result === 'sent' ? '通知已发送' : '通知失败';
    }
  }
  return '通知组件不可用';
}

async function sendNioReminders(results, footer = '') {
  if (!notificationSelected(true)) return null;
  const reminders = [];
  for (const { account, result } of results) {
    if (!account?.nio) continue;
    let detail;
    if (result.authFailed) detail = '认证失败，请在蔚来 App 更新本人凭据';
    else if ((result.failStreak || 0) >= 3) detail = '已连续三次或以上未确认签到，请在蔚来 App 核对';
    else if (account.nio.notifyDaily && result.outcome === 'success') detail = '今日签到已确认';
    if (detail) reminders.push(`账号 ${account.index} · ${detail}`);
  }
  return reminders.length ? notifyPanel([...reminders, footer].filter(Boolean).join('\n'), '蔚来签到提醒') : null;
}

const CLI_OPTIONS = {
  once: { type: 'boolean' },
  force: { type: 'boolean' },
  account: { type: 'string' },
  list: { type: 'boolean' },
  'self-test': { type: 'boolean' },
  help: { type: 'boolean', short: 'h' },
};

function readCommand(args) {
  const { values } = parseArgs({ args, options: CLI_OPTIONS });
  const modes = ['list', 'self-test', 'help'].filter((key) => values[key] !== undefined);
  const mode = modes[0] || 'once';
  if (modes.length > 1 || (values.account !== undefined && !values.account.trim())) {
    throw new Error('invalid-command');
  }
  return { mode, alias: values.account, force: values.force === true };
}

function printHelp() {
  qinglongReadableLog([
    '用法：node 脚本文件 [--once | --list | --self-test] [--account 别名] [--force]',
    '默认单次签到。--account 可匹配 NIO 别名或 WEILAI 备注。',
    '--force 可跳过当天已确认的本地记录。当天未确认或认证受阻的请求继续保护。',
    '--list 查看本地回执；--self-test 离线自检。',
    'WEILAI_DRY_RUN=1 或 NIO_DRY_RUN=1 对整个任务禁用网络与写入。',
  ].join('\n'));
}

function listAccount(account) {
  if (!account.valid) return { outcome: 'failed', detail: '凭据为空或请求头格式无效' };
  const state = readState(statePath(account));
  const statuses = {
    success: '签到已确认', already: '接口已确认当日已签', fail: '签到未确认',
    auth_fail: '认证失败', rate_limited: '服务端限流', no_token: '缺少凭据', unconfirmed: '提交未确认',
  };
  const status = Object.hasOwn(statuses, state.status) ? statuses[state.status] : '暂无签到记录';
  const day = /^\d{4}-\d{2}-\d{2}$/.test(state.day) ? `（${state.day}）` : '';
  return { outcome: 'success', detail: status + day, streak: safeStat(state.streak), total: safeStat(state.total) };
}

function selfTest() {
  const cases = [
    [200, { result_code: 'success', data: { checked_in: true, stats: { continuous_checkin_days: 12, accumulate_days: 0 } } }, 'success'],
    [200, { result_code: 'credit_limit_reached' }, 'alreadyComplete'],
    [200, { result_code: 'already_checked_in' }, 'alreadyComplete'],
    [200, { result_code: 'repeat_checkin' }, 'alreadyComplete'],
    [200, { data: { checked_in: true } }, 'alreadyComplete'],
  ];
  for (const [statusCode, body, state] of cases) {
    assert.equal(interpretCheckin({ statusCode, text: JSON.stringify(body) }).state, state);
  }
  const errors = [
    [200, '{"data":{"checked_in":1}}', /business/],
    [200, '{"result_code":"token_expired","data":{"checked_in":true}}', /auth/],
    [401, '{}', /auth/],
    [429, '{}', /rate-limit/],
    [302, '{"result_code":"success"}', /http-302/],
    [500, '{"result_code":"already_checked_in"}', /http-500/],
    [200, 'invalid', /non-json/],
  ];
  for (const [statusCode, text, reason] of errors) {
    assert.throws(() => interpretCheckin({ statusCode, text }), reason);
  }
  const confirmed = interpretCheckin({ statusCode: 200, text: JSON.stringify(cases[0][1]) });
  assert.equal(confirmed.streak, 12);
  assert.equal(confirmed.total, 0);
  assert.equal(publicIdentity({ data: { user: { publicUid: '123456789012' } } }), '123456789012');
  const requestAccount = { canonical: true, authorization: 'Bearer offline-example' };
  const liveClock = 1700000000000;
  assert.equal(checkinRequest(requestAccount, liveClock).url.searchParams.get('timestamp'), '1700000000000');
  const nioRequest = checkinRequest({ ...requestAccount, canonical: false, nio: { ua: NIO_UA } }, liveClock);
  assert.equal(nioRequest.url.searchParams.get('timestamp'), '1700000000');
  assert.equal(nioRequest.url.hostname, 'gateway-front-external.nio.com');
  return { outcome: 'success', detail: '自检全部通过（未发送任何网络请求）' };
}

async function executeStage(account, task, work) {
  const start = Date.now();
  const alias = account?.labels.map((value) => publicText(value)).find(Boolean);
  const who = account ? `账号 ${account.index}${alias ? `（${alias}）` : ''}` : '本地操作';
  log(`  阶段 2.${account?.index || 1} · ${who} · ${task}`);
  let result;
  try {
    result = await work();
  } catch {
    result = { outcome: 'failed', detail: '本地状态或配置操作失败' };
  }
  if (result.identity && account) log(`  账号 ${account.index} 官方身份 · ${result.identity}`);
  const counts = { ...EMPTY_COUNTS, [result.outcome]: 1 };
  log(`  ${OUTCOMES[result.outcome]} · ${resultText(result)} · 耗时 ${Date.now() - start}ms`);
  log(`  ${who} 小计 · 总任务 1 | ${countsText(counts)} | 耗时 ${Date.now() - start}ms`);
  return result;
}

function countsText(counts) {
  return `成功 ${counts.success} | 已完成 ${counts.already_complete} | 跳过 ${counts.skipped} | 失败 ${counts.failed}`;
}

async function main() {
  const started = Date.now();
  const directory = __dirname;
  let command = { mode: 'once' };
  let dryRun = enabled(process.env.WEILAI_DRY_RUN) || enabled(process.env.NIO_DRY_RUN);
  let accounts = [];
  const results = [];
  const configErrors = [];
  let stage = Date.now();
  try {
    command = readCommand(process.argv.slice(2));
  } catch {
    configErrors.push('命令参数无效，请运行 --help 查看用法');
  }

  const standalone = ['help', 'self-test'].includes(command.mode);
  if (!standalone) {
    let settings;
    try {
      settings = loadNioSettings(directory);
      dryRun ||= enabled(settings.NIO_DRY_RUN);
    } catch {
      configErrors.push('无法读取 NIO 本地环境配置');
    }
    if (!standalone && settings) {
      let dataDir;
      try {
        dataDir = stateDirectory(directory, settings);
      } catch {
        configErrors.push('无法读取 NIO 状态目录配置');
      }
      if (dataDir) {
        const canonical = parseAccounts(readCredentialRaw()).map(({ label, ...account }) => ({
          ...account, labels: [label], canonical: true, dataDir,
        }));
        const incoming = loadNioAccounts(directory, settings, dataDir);
        if (incoming.error) configErrors.push('NIO 账号文件或配置无效');
        accounts = mergeAccounts(canonical, incoming.accounts);
      }
      if (command.alias !== undefined) accounts = accounts.filter((account) => account.labels.includes(command.alias));
      accounts.forEach((account, index) => { account.index = index + 1; });
      if (!accounts.length) configErrors.push('未找到账号，请检查凭据、账号文件或指定别名');
    }
  }

  const mode = standalone || command.mode === 'list' ? command.mode : dryRun ? 'dry-run' : 'live';
  const scheduled = command.mode === 'once';
  const task = { list: TASKS[1], 'self-test': TASKS[2] }[command.mode] || TASKS[0];
  qinglongReadableLog(`========================================\n【${TITLE}】\n🚀 开始时间：${stamp(new Date(started))}\n运行模式：${dryRun ? 'DRY_RUN（完全断网） · ' : ''}${mode}\n账号数量：${accounts.length}\n========================================`);
  log('阶段 1/3 · 配置检查');
  for (const problem of configErrors) log(`  ❌ ${problem}`);
  log(`阶段 1 完成 · ${configErrors.length ? '配置有误' : '配置已读取'} · 耗时 ${Date.now() - stage}ms`);

  stage = Date.now();
  log(`阶段 2/3 · ${task}`);
  const processAccount = (account, work) => executeStage(account, task, work || (() =>
    command.mode === 'list' ? listAccount(account) : runCheckin(account, { dryRun, force: command.force })
  ));
  try {
    if (command.mode === 'help') printHelp();
    else if (command.mode === 'self-test') {
      results.push({ result: await executeStage(null, task, selfTest) });
    } else {
      const runnable = !configErrors.some((value) => value.startsWith('命令参数') || value.startsWith('无法读取 NIO'));
      let stopping = false;
      const stop = () => { stopping = true; };
      process.on('SIGINT', stop);
      process.on('SIGTERM', stop);
      try {
        for (const [index, account] of accounts.entries()) {
          const result = await processAccount(account, !runnable || stopping ? () => ({
            outcome: 'failed',
            detail: stopping ? '收到停止信号，未处理此账号' : '配置有误，未处理此账号',
          }) : undefined);
          results.push({ account, result });
          if (scheduled && runnable && !dryRun && !stopping && account.valid && index < accounts.length - 1) await sleep(2000);
        }
      } finally {
        process.removeListener('SIGINT', stop);
        process.removeListener('SIGTERM', stop);
      }
      if (scheduled && runnable && !dryRun) writeHeartbeat(accounts);
    }
  } catch {
    configErrors.push('账号处理提前结束，部分结果未确认');
    const done = new Set(results.map((entry) => entry.account));
    for (const account of accounts) {
      if (!done.has(account)) results.push({ account, result: { outcome: 'failed', detail: '账号处理提前结束' } });
    }
  }
  log(`阶段 2 完成 · 耗时 ${Date.now() - stage}ms`);

  const taskDetails = Object.fromEntries(TASKS.map((name) => [name, { ...EMPTY_COUNTS }]));
  const accountCounts = { ...EMPTY_COUNTS };
  for (const { account, result } of results) {
    taskDetails[task][result.outcome]++;
    if (account) accountCounts[result.outcome]++;
  }
  const counts = taskDetails[task];
  const verified = accountCounts.success + accountCounts.already_complete;
  let status = 'success';
  if (configErrors.length) status = 'configuration-error';
  else if (counts.failed) status = verified ? 'partial-failure' : 'failure';
  else if (dryRun && scheduled) status = 'dry-run';
  else if (scheduled && !verified) status = 'failure';

  const body = [
    `账号总数 ${accounts.length} | ${countsText(accountCounts)}`,
    ...TASKS.map((name) => `${name} · ${countsText(taskDetails[name])}`),
    ...configErrors,
    ...results.map(({ account, result }) => `${account ? `账号 ${account.index}` : '本地操作'} · ${resultText(result)}`),
  ].join('\n');
  stage = Date.now();
  log('阶段 3/3 · 脱敏总结通知');
  const {text: footer} = await qinglongRandomText({dryRun: dryRun || !scheduled || Boolean(configErrors.length), timeoutMs: 3000});
  let notification = dryRun ? '通知预演已跳过真实投递（断网）' : '已关闭';
  if (!dryRun && scheduled) {
    try {
      if (notificationSelected()) {
        const safeBody = [body.split('\n')[0], ...TASKS.map((name) => `${name} · ${countsText(taskDetails[name])}`),
          ...results.map(({ account, result }) => `账号 ${account.index} · ${resultText({
            detail: result.authFailed ? '认证失败，请在蔚来 App 更新凭据' : OUTCOMES[result.outcome],
            streak: result.streak, total: result.total,
          })}`)].join('\n');
        notification = await notifyPanel(safeBody + '\n' + footer);
      }
      const reminder = await sendNioReminders(results, footer);
      if (reminder) log(`  独立提醒 · ${reminder}`);
    } catch {
      notification = '通知失败';
    }
  }
  log(`阶段 3 完成 · ${notification} · 耗时 ${Date.now() - stage}ms`);

  const finished = new Date();
  const durationMs = finished.getTime() - started;
  qinglongReadableLog('----------------------------------------');
  for (const line of body.split('\n')) log(line);
  log(`总耗时：${durationMs}ms | 完成时间：${stamp(finished)} | 通知状态：${notification}`);
  log(`最终状态：${status}`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify({
    task: TITLE, catalogId: CATALOG_ID, mode, status,
    accounts: accounts.length, totalAccounts: accounts.length,
    successfulAccounts: verified, successAccounts: verified, failedAccounts: accountCounts.failed,
    skippedAccounts: accountCounts.skipped,
    tasks: {
      total: results.length, success: counts.success, alreadyComplete: counts.already_complete,
      already: counts.already_complete, skipped: counts.skipped, failure: counts.failed, fail: counts.failed,
    },
    task_details: taskDetails,
    durationMs, elapsedSeconds: Math.round(durationMs / 10) / 100, finishedAt: isoCN(finished), notification,
  }));
  qinglongReadableLog(footer);
  process.exitCode = ['success', 'dry-run'].includes(status) ? 0 : 1;
}

if (require.main === module) {
  main().catch(async () => {
    console.error('任务执行异常（已脱敏）');
    const taskDetails = Object.fromEntries(TASKS.map((name) => [name, { ...EMPTY_COUNTS }]));
    qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify({
      task: TITLE, catalogId: CATALOG_ID, status: 'failure',
      task_details: taskDetails, notification: '任务异常，未确认投递',
    }));
    const {text: footer} = await qinglongRandomText({dryRun: true});
    qinglongReadableLog(footer);
    process.exitCode = 1;
  });
}

module.exports = { parseAccounts, normalizeAuthorization, extractCheckinStats, interpretCheckin, readCredentialRaw,
  checkinRequest, mergeAccounts, runCheckin, readState, statePath, notificationSelected, sendNioReminders };
