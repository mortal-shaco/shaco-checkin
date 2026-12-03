#!/usr/bin/env node
// name: 腾讯 ima 签到
// cron: 31 10 * * *
/**
 * aidaka · 腾讯 ima 每日签到 · 青龙独立维护版
 *
 * 上游：a1007479270/aidaka · wps-airscript/checkin.js
 * 仓库：https://github.com/a1007479270/aidaka.git
 * 分支：main
 * 提交：7bf15f9330e7ce7114aa519880b4bc71b11c4275
 * 授权：MIT
 *
 * 功能盘点（主来源 checkin.js；相关 build.py 仅为 deploy.html 生成器，不作为账号任务）：
 * - ima（腾讯 AI 工作台）：refresh_token 换 access_token → 查活动 → 今日签到 → 满签奖励
 * - WorkBuddy 已进入 `python3 scripts/workbuddy_daily.py --aidaka-workbuddy`。
 * - Qoder 已进入 scripts/qoder_airscript.js。原 31 10 * * * 调度及账号行用 QODER_MODE=aidaka 迁移。
 * - TraeWork 已进入 `python3 scripts/trae_checkin.py --aidaka-trae`。
 * - 上游依赖金山文档表格读写、AirScript HTTP、Server酱/PushPlus/企微 Webhook
 *   → 维护版改为环境变量多账号、Node 标准库 HTTPS、青龙 notify；可选保留账号 JSON 内推送字段
 *
 * AIDAKA_ACCOUNTS（必填）：每个非空行一个账号。推荐整行 JSON，须含 platform。
 * 也支持「platform|{json}」，只在首个 | 处拆分，后续 JSON 原文保留。
 * platform 取值：ima / workbuddy / qoder / traework（大小写不敏感）。
 * 账号 JSON 字段与上游一致：
 *   ima: ima_uid, uid_type, ima_guid, refresh_token, name
 *   workbuddy: 旧行在本入口显示迁移命令。
 *   qoder: 旧行在本入口显示迁移命令，凭据由 Qoder 规范入口继续兼容。
 *   traework: 旧行在本入口显示迁移命令。
 * 可选推送字段（兼容原 D/E/F 列）：serverchan / pushplus / qywx
 * 兼容别名：WPS_AIRSCRIPT_ACCOUNTS、AIDAKA_CHECKIN_ACCOUNTS（仅规范变量为空时读取）
 * AIDAKA_ACCOUNTS_FILE：可选私有 JSONL 文件路径；优先于环境变量；Qoder 规范入口需要读取同一文件时，须为当前用户所属的 0600 文件。
 * AIDAKA_DRY_RUN=1：完全断网预演，只校验参数并模拟阶段与通知摘要
 * AIDAKA_TIMEOUT_MS：单次 HTTP 超时毫秒，默认 30000（1000–120000）
 * AIDAKA_ACCOUNT_GAP_MS：账号间隔毫秒，默认 1500
 * QINGLONG_NOTIFY / QINGLONG_NOTIFY_SCRIPTS / QINGLONG_NOTIFY_DIR：青龙通知策略
 *
 * MIT License
 *
 * Copyright (c) a1007479270 / aidaka contributors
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
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "腾讯 ima 签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["AIDAKA_DRY_RUN"] || ''));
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


// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end

const https = require('node:https');
const fs = require('node:fs');
const path = require('node:path');
const { URL } = require('node:url');
const { execFile } = require('node:child_process');

const TITLE = '腾讯 ima 签到';
const CATALOG_ID = 'ea3ec6764f1fef21';
const CREDENTIAL_ENV = 'AIDAKA_ACCOUNTS';
const CREDENTIAL_ALIASES = ['WPS_AIRSCRIPT_ACCOUNTS', 'AIDAKA_CHECKIN_ACCOUNTS'];
const ACCOUNTS_FILE_ENV = 'AIDAKA_ACCOUNTS_FILE';
const DRY_RUN_ENV = 'AIDAKA_DRY_RUN';
const DEFAULT_TIMEOUT_MS = 30000;
const MAX_RESPONSE_BYTES = 512 * 1024;
const DEFAULT_ACCOUNT_GAP_MS = 1500;
const IMA_STAGES = ['刷新本人登录会话', '查询签到活动', '每日签到', '满签奖励'];
const MIGRATIONS = {
  workbuddy: 'python3 scripts/workbuddy_daily.py --aidaka-workbuddy',
  qoder: 'QODER_MODE=aidaka node scripts/qoder_airscript.js',
  traework: 'python3 scripts/trae_checkin.py --aidaka-trae',
};
const PLATFORMS = new Set(['ima', ...Object.keys(MIGRATIONS)]);

const secrets = new Set();
const stamp = () =>
  new Date().toLocaleTimeString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false });
const nowText = () =>
  new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  })
    .format(new Date())
    .replace(/\//g, '-');
const log = (text) => qinglongReadableLog(`[${stamp()}] ${text}`);
const enabled = (value) => /^(1|true|yes|on)$/i.test(String(value || '').trim());
const disabled = (value) => /^(0|false|no|off)$/i.test(String(value || '').trim());

function remember(value) {
  if (typeof value === 'string' && value.trim()) secrets.add(value.trim());
}

function rememberDeep(obj) {
  if (!obj || typeof obj !== 'object') return;
  const keys = [
    'token',
    'accessToken',
    'access_token',
    'refreshToken',
    'refresh_token',
    'machineToken',
    'machineId',
    'machineCode',
    'ima_guid',
    'device_id',
    'serverchan',
    'pushplus',
    'qywx',
    'sct',
    'pp',
    'wx',
  ];
  for (const key of keys) {
    if (typeof obj[key] === 'string') remember(obj[key]);
  }
  if (obj.device && typeof obj.device === 'object') rememberDeep(obj.device);
}

function redact(value) {
  let text = String(value == null ? '' : value).replace(
    /[\r\n\u0000-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/g,
    ' '
  );
  for (const secret of [...secrets].sort((a, b) => b.length - a.length)) {
    if (secret && secret.length >= 6) text = text.split(secret).join('[已隐藏]');
  }
  text = text.replace(/Bearer\s+[A-Za-z0-9._~+/=-]+/gi, 'Bearer [已隐藏]');
  text = text.replace(/Cloud-IDE-JWT\s+[A-Za-z0-9._~+/=-]+/gi, 'Cloud-IDE-JWT [已隐藏]');
  text = text.replace(/\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9._~+/=-]+/g, '[已隐藏]');
  text = text.replace(/IMA-TOKEN=[^;\s]+/gi, 'IMA-TOKEN=[已隐藏]');
  text = text.replace(/IMA-REFRESH-TOKEN=[^;\s]+/gi, 'IMA-REFRESH-TOKEN=[已隐藏]');
  return text;
}

function sanitizeDisplayText(value, fallback = '') {
  const text = String(value == null ? '' : value)
    .replace(/\s+/g, ' ')
    .trim();
  if (!text) return fallback;
  return text.length > 160 ? `${text.slice(0, 157)}...` : text;
}

function timeoutMs() {
  const value = Number.parseInt(process.env.AIDAKA_TIMEOUT_MS || '', 10);
  return Number.isFinite(value) && value >= 1000 && value <= 120000
    ? value
    : DEFAULT_TIMEOUT_MS;
}

function accountGapMs() {
  const value = Number.parseInt(process.env.AIDAKA_ACCOUNT_GAP_MS || '', 10);
  return Number.isFinite(value) && value >= 0 && value <= 60000
    ? value
    : DEFAULT_ACCOUNT_GAP_MS;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function notificationSelected() {
  if (disabled(process.env.QINGLONG_NOTIFY)) return false;
  if (enabled(process.env.QINGLONG_NOTIFY)) return true;
  if (process.env.QINGLONG_NOTIFY_SCRIPTS === undefined) return true;
  const raw = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (String(raw).trim() === '') return false;
  const selectors = String(raw).split(/[,;\s]+/).filter(Boolean);
  if (selectors.includes('*')) return true;
  const filename = path.basename(process.argv[1] || 'candidate.js');
  const names = [
    CATALOG_ID,
    'scripts/aidaka_checkin.js',
    'aidaka_checkin.js',
    'aidaka',
    filename,
    'candidate.js',
  ];
  return selectors.some((selector) => {
    const pattern =
      '^' +
      selector
        .split('*')
        .map((part) =>
          part
            .split('?')
            .map((token) => token.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
            .join('.')
        )
        .join('.*') +
      '$';
    return names.some((name) => new RegExp(pattern, 'i').test(name));
  });
}

function httpRequest(urlString, { method = 'GET', headers = {}, body = null } = {}) {
  return new Promise((resolve, reject) => {
    let settled = false;
    const deadline = Date.now() + timeoutMs();
    const fail = (code) => {
      if (settled) return;
      settled = true;
      reject(new Error(code));
    };
    let parsed;
    try {
      parsed = new URL(urlString);
    } catch {
      return fail('invalid-url');
    }
    if (parsed.protocol !== 'https:' || parsed.username || parsed.password) return fail('invalid-url');
    const remaining = deadline - Date.now();
    if (remaining <= 0) return fail('timeout');
    const payload = body == null ? null : Buffer.from(String(body), 'utf8');
    const reqHeaders = { ...headers };
    if (payload) {
      reqHeaders['Content-Length'] = String(payload.length);
      if (!reqHeaders['Content-Type'] && !reqHeaders['content-type']) {
        reqHeaders['Content-Type'] = 'application/json';
      }
    }
    const options = {
      protocol: parsed.protocol,
      hostname: parsed.hostname,
      port: parsed.port || 443,
      path: parsed.pathname + parsed.search,
      method,
      headers: reqHeaders,
      timeout: remaining,
    };
    const req = https.request(options, (res) => {
      const parts = [];
      let size = 0;
      res.on('data', (chunk) => {
        size += chunk.length;
        if (size > MAX_RESPONSE_BYTES) {
          fail('response-too-large');
          res.destroy();
          req.destroy();
          return;
        }
        parts.push(chunk);
      });
      res.on('error', () => fail('response-error'));
      res.on('aborted', () => fail('response-aborted'));
      res.on('end', () => {
        if (settled) return;
        settled = true;
        resolve({
          statusCode: res.statusCode || 0,
          headers: res.headers || {},
          text: Buffer.concat(parts).toString('utf8'),
        });
      });
    });
    req.on('timeout', () => {
      fail('timeout');
      req.destroy();
    });
    req.on('error', () => fail('network-error'));
    if (payload) req.write(payload);
    req.end();
  });
}

function parseJsonSafe(text) {
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

function toInt32(v) {
  v = v & 0xffffffff;
  return v >= 0x80000000 ? v - 0x100000000 : v;
}

function bkn(token) {
  let result = 5381;
  for (let i = 0; i < token.length; i++) {
    result = toInt32(result + toInt32(toInt32(result) << 5) + token.charCodeAt(i));
  }
  return toInt32(result) & 0x7fffffff;
}

function readCredentialRaw() {
  const filePath = String(process.env[ACCOUNTS_FILE_ENV] || '').trim();
  if (filePath) {
    try {
      const text = fs.readFileSync(filePath, 'utf8');
      if (String(text).trim()) return { raw: String(text), source: 'file', filePath };
    } catch {
      return { raw: '', source: 'file-missing', filePath };
    }
  }
  const primary = process.env[CREDENTIAL_ENV];
  if (primary != null && String(primary).trim() !== '') {
    return { raw: String(primary), source: 'env', filePath: '' };
  }
  for (const alias of CREDENTIAL_ALIASES) {
    const value = process.env[alias];
    if (value != null && String(value).trim() !== '') {
      return { raw: String(value), source: 'alias:' + alias, filePath: '' };
    }
  }
  return { raw: '', source: 'missing', filePath: '' };
}

function parseAccountLine(line, index) {
  remember(line);
  let platform = '';
  let jsonText = line;
  const pipe = line.indexOf('|');
  if (pipe > 0) {
    const left = line.slice(0, pipe).trim().toLowerCase();
    if (PLATFORMS.has(left)) {
      platform = left;
      jsonText = line.slice(pipe + 1).trim();
    }
  }
  let acc;
  try {
    acc = JSON.parse(jsonText);
  } catch {
    return {
      index,
      platform: platform || '',
      acc: null,
      valid: false,
      error: 'json-parse',
      rawLine: line,
    };
  }
  if (!acc || typeof acc !== 'object' || Array.isArray(acc)) {
    return {
      index,
      platform: platform || '',
      acc: null,
      valid: false,
      error: 'json-object',
      rawLine: line,
    };
  }
  if (!platform) {
    platform = String(acc.platform || acc.app || '').trim().toLowerCase();
  }
  rememberDeep(acc);
  const validation = validateAccount(platform, acc);
  return {
    index,
    platform,
    acc,
    valid: validation.ok,
    error: validation.error,
    identityHint: platform === 'ima' ? sanitizeDisplayText(acc.name || acc.remark || '') : '',
    serverchan: String(acc.serverchan || acc.sct || '').trim(),
    pushplus: String(acc.pushplus || acc.pp || '').trim(),
    qywx: String(acc.qywx || acc.wx || '').trim(),
  };
}

function validateAccount(platform, acc) {
  if (!PLATFORMS.has(platform)) {
    return { ok: false, error: 'unknown-platform' };
  }
  if (platform === 'ima') {
    if (!cookiePart(acc.refresh_token)) return { ok: false, error: 'ima-missing-refresh' };
    if (!cookiePart(acc.ima_uid)) return { ok: false, error: 'ima-missing-uid' };
    if (!cookiePart(acc.ima_guid) || acc.uid_type && !cookiePart(acc.uid_type)) return { ok: false, error: 'ima-missing-guid' };
    return { ok: true, error: '' };
  }
  if (Object.hasOwn(MIGRATIONS,platform)) return { ok: true, error: '' };
  return { ok: false, error: 'unknown-platform' };
}

function parseAccounts(raw) {
  const lines = String(raw || '')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line && !line.startsWith('#'));
  return lines.map((line, index) => parseAccountLine(line, index + 1));
}

function configErrorText(code) {
  const map = {
    'json-parse': '账号 JSON 解析失败',
    'json-object': '账号须为 JSON 对象',
    'unknown-platform': '未知平台，须为 ima / workbuddy / qoder / traework',
    'ima-missing-refresh': 'ima 缺少 refresh_token',
    'ima-missing-uid': 'ima 缺少 ima_uid',
    'ima-missing-guid': 'ima 缺少 ima_guid',
    'file-missing': 'AIDAKA_ACCOUNTS_FILE 指定的文件不存在或不可读',
  };
  return map[code] || redact(code || '配置错误');
}

function reasonText(code) {
  const map = {
    'ima-service-stop': '服务要求验证或已限流，请在腾讯 ima 客户端处理，本轮停止',
    'ima-response': '官方请求失败或响应格式异常',
    'ima-session': '官方未确认登录刷新，请重新从本人客户端获取凭据',
    'ima-status': '签到状态未确认或活动暂未开放',
    'ima-sign': '官方未确认每日签到成功',
    'ima-reward': '官方未确认满签奖励领取成功',
    timeout: '请求超时',
    'response-too-large': '响应过大',
    'network-error': '网络请求失败',
    'response-error': '响应读取失败',
    'response-aborted': '响应中断',
    'invalid-url': '地址无效',
  };
  if (map[code]) return map[code];
  return redact(code || '请求失败');
}

function cookiePart(value) {
  return (typeof value==='string' || typeof value==='number') && /^[\x21-\x2b\x2d-\x3a\x3c-\x7e]{1,4096}$/.test(String(value));
}

async function imaRequest(path, headers, body) {
  const response = await httpRequest('https://ima.qq.com' + path, {
    method: 'POST', headers, body: JSON.stringify(body),
  });
  const data = parseJsonSafe(response.text);
  const verification = /验证码|验证身份|需要验证|操作频繁|风控|captcha|required verification|too many requests/i;
  if ([403,412,418,423,429].includes(response.statusCode) ||
      verification.test(typeof data?.message === 'string' ? data.message : data?.msg || '') ||
      !data && verification.test(response.text)) {
    throw new Error('ima-service-stop');
  }
  if (response.statusCode !== 200 || !data || typeof data !== 'object' || Array.isArray(data)) {
    throw new Error('ima-response');
  }
  return data;
}

async function processAccount(account) {
  const acc = account.acc;
  const stages = {total:0, success:0, alreadyComplete:0, skipped:0, failure:0};
  const safeName = sanitizeDisplayText(acc.name || '');
  log(`账号 ${account.index}：ima${safeName ? ' · '+safeName : ''}`);
  const stage = async (name, operation) => {
    const started = Date.now();
    stages.total += 1;
    log(`账号 ${account.index} 阶段 ${stages.total}/4：${name} 开始`);
    try {
      const result = await operation();
      stages[result.state] += 1;
      const icon = {success:'✅', alreadyComplete:'☑️', skipped:'⏭️'}[result.state];
      log(`${icon} ${result.message || name + '完成'} | 耗时 ${Date.now() - started}ms`);
      return result.value;
    } catch (error) {
      stages.failure += 1;
      log(`❌ ${name}：${reasonText(error.message)} | 耗时 ${Date.now() - started}ms`);
      throw error;
    }
  };
  const baseHeaders = {'Content-Type':'application/json', from_browser_ima:'1', extension_version:'5.17.2'};
  let signed, points;
  try {
    const token = await stage('刷新本人登录会话', async () => {
      const data = await imaRequest('/cgi-bin/auth_login/refresh', {
        ...baseHeaders, 'x-ima-cookie': `IMA-GUID=${acc.ima_guid}; PLATFORM=H5`,
      }, {userId:acc.ima_uid, refreshToken:acc.refresh_token, tokenType:-1});
      if (data.code!==0 || !cookiePart(data.token)) throw new Error('ima-session');
      remember(data.token);
      return {state:'success', value:data.token};
    });
    const headers = {
      ...baseHeaders,
      'x-ima-cookie': `IMA-UID=${acc.ima_uid}; IMA-TOKEN=${token}; IMA-REFRESH-TOKEN=${acc.refresh_token}; UID-TYPE=${acc.uid_type || '1'}; IMA-GUID=${acc.ima_guid}; PLATFORM=H5`,
      'x-ima-bkn': String(bkn(token)),
    };
    const {today, bonus} = await stage('查询签到活动', async () => {
      const data = await imaRequest('/cgi-bin/daily_login_activity/get_activity_info', headers, {});
      const today = Array.isArray(data.infos) && data.infos.find(item=>item?.top==='今日');
      const bonus = Array.isArray(data.infos) && data.infos.find(item=>item?.top==='满签奖励');
      if (data.code!==0 || !today || ![2,3].includes(today.status)) throw new Error('ima-status');
      return {state:'success', value:{today,bonus}};
    });
    signed = await stage('每日签到', async () => {
      if (today.status===2) return {state:'alreadyComplete', value:'already', message:'今日已签到'};
      const data = await imaRequest('/cgi-bin/daily_login_activity/check_in', headers, {type:1});
      if (data.code===0) {
        const value = data.rewardReceived ?? today.reward;
        if (typeof value === 'number' && Number.isFinite(value) && value >= 0) points = value;
        return {state:'success', value:'signed', message:`签到已确认${points === undefined ? '' : `，奖励 ${points}`}`};
      }
      if (/^(?:您)?(?:今日|今天)?已(?:经)?签到(?:[，, ]请明天再来)?[。！! ]*$/.test(data.message || data.msg || '')) {
        return {state:'alreadyComplete', value:'already', message:'官方已确认今日签到'};
      }
      throw new Error('ima-sign');
    });
    const fullReward = await stage('满签奖励', async () => {
      if (bonus?.status===2) return {state:'alreadyComplete', value:false, message:'满签奖励已领取'};
      if (bonus?.status!==3) return {state:'skipped', value:false, message:'未下发可领取的满签奖励'};
      const data = await imaRequest('/cgi-bin/daily_login_activity/check_in', headers, {type:2});
      if (data.code!==0) throw new Error('ima-reward');
      return {state:'success', value:true, message:'满签奖励已领取'};
    });
    const already = signed==='already' && !fullReward;
    const message = fullReward ? '满签奖励已领取' : already ? '今日已签到' : '签到已确认';
    return {ok:true, alreadyComplete:already, stages, res:{action:already?'already-signed':'success',
      msg:message + (points === undefined ? '' : `，当日奖励 ${points}`)}};
  } catch (error) {
    return {ok:false, stages, res:{action:'failure', msg:(signed ? '今日签到已确认；' : '')+reasonText(error.message)}};
  }
}

async function sendLegacyChannelNotify(account, title, text, dryRun) {
  if (dryRun) return [];
  const sent = [];
  const sct = /^[A-Za-z0-9_-]{1,128}$/.test(account.serverchan || '') ? account.serverchan : '';
  const pp = /^[A-Za-z0-9_-]{1,128}$/.test(account.pushplus || '') ? account.pushplus : '';
  const wx = account.qywx;
  if (sct) {
    remember(sct);
    try {
      const r = await httpRequest('https://sctapi.ftqq.com/' + sct + '.send', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: 'title=' + encodeURIComponent(title) + '&desp=' + encodeURIComponent(text),
      });
      sent.push('Server酱:' + r.statusCode);
    } catch (e) {
      sent.push('Server酱失败');
    }
  }
  if (pp) {
    remember(pp);
    try {
      const r2 = await httpRequest('https://www.pushplus.plus/send', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token: pp, title, content: text }),
      });
      sent.push('PushPlus:' + r2.statusCode);
    } catch (e) {
      sent.push('PushPlus失败');
    }
  }
  if (wx) {
    remember(wx);
    try {
      const webhook = new URL(wx);
      const key = webhook.searchParams.get('key');
      if (webhook.origin !== 'https://qyapi.weixin.qq.com' || webhook.pathname !== '/cgi-bin/webhook/send' || webhook.hash ||
          webhook.username || webhook.password || webhook.searchParams.size !== 1 || !/^[A-Za-z0-9_-]{1,128}$/.test(key || '')) {
        throw new Error('invalid-url');
      }
      const r3 = await httpRequest(webhook.toString(), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ msgtype: 'text', text: { content: title + '\n' + text } }),
      });
      sent.push('企业微信:' + r3.statusCode);
    } catch (e) {
      sent.push('企业微信失败');
    }
  }
  return sent;
}

async function sendNotify(body, dryRun) {
  if (!notificationSelected()) return '已关闭';
  if (dryRun) return '通知预演已跳过真实投递（断网）';

  const jsCandidates = [
    process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'),
    '/ql/data/scripts/sendNotify.js',
    '/ql/scripts/sendNotify.js',
  ].filter(Boolean);
  const jsFile = jsCandidates.find((file) => fs.existsSync(file));
  if (jsFile) {
    const code = `
      Promise.resolve()
        .then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3]))
        .catch(() => { process.exitCode = 1; });
    `;
    const env = { ...process.env };
    delete env[CREDENTIAL_ENV];
    for (const alias of CREDENTIAL_ALIASES) delete env[alias];
    delete env[ACCOUNTS_FILE_ENV];
    return new Promise((resolve) => {
      execFile(
        process.execPath,
        ['-e', code, jsFile, TITLE, body],
        { env, timeout: 10000, maxBuffer: 65536 },
        (err) => resolve(err ? '通知失败（保留业务退出码）' : '通知已发送')
      );
    });
  }

  const pyCandidates = [
    process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR, 'notify.py'),
    '/ql/data/scripts/notify.py',
    '/ql/scripts/notify.py',
  ].filter(Boolean);
  const pyFile = pyCandidates.find((file) => fs.existsSync(file));
  if (pyFile) {
    const env = { ...process.env };
    delete env[CREDENTIAL_ENV];
    for (const alias of CREDENTIAL_ALIASES) delete env[alias];
    delete env[ACCOUNTS_FILE_ENV];
    const script = `
import importlib.util, sys
spec = importlib.util.spec_from_file_location('ql_notify', sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
send = getattr(mod, 'send', None) or getattr(mod, 'notify', None)
if callable(send):
    send(sys.argv[2], sys.argv[3])
else:
    sys.exit(1)
`;
    return new Promise((resolve) => {
      execFile(
        'python3',
        ['-c', script, pyFile, TITLE, body],
        { env, timeout: 10000, maxBuffer: 65536 },
        (err) => resolve(err ? '通知失败（保留业务退出码）' : '通知已发送')
      );
    });
  }
  return '通知不可用（未找到青龙 notify）';
}

async function main() {
  const started = Date.now();
  const dryRun = enabled(process.env[DRY_RUN_ENV]);
  const loaded = readCredentialRaw();
  const accounts = parseAccounts(loaded.raw);
  const summary = {
    task: TITLE,
    catalogId: CATALOG_ID,
    mode: dryRun ? 'dry-run' : 'live',
    accounts: accounts.length,
    successfulAccounts: 0,
    failedAccounts: 0,
    skippedAccounts: 0,
    tasks: { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failure: 0 },
    status: '',
    notification: '',
  };

  qinglongReadableLog('========================================');
  qinglongReadableLog(`🐉 【${TITLE}】`);
  qinglongReadableLog(`开始时间：${nowText()}`);
  qinglongReadableLog(`运行模式：${dryRun ? 'DRY_RUN（完全断网）' : 'LIVE'}`);
  qinglongReadableLog(`账号数量：${accounts.length}`);
  qinglongReadableLog('========================================');

  log('阶段 1/3：配置检查');
  const configStarted = Date.now();
  let configurationError = false;

  if (loaded.source === 'file-missing') {
    configurationError = true;
    log(`❌ 配置错误：${configErrorText('file-missing')}`);
  } else if (!accounts.length) {
    configurationError = true;
    log(
      `❌ 配置错误：缺少 ${CREDENTIAL_ENV}（或兼容别名 ${CREDENTIAL_ALIASES.join(
        ' / '
      )} / ${ACCOUNTS_FILE_ENV}）的非空账号行`
    );
  } else {
    for (const account of accounts) {
      if (!account.valid) {
        configurationError = true;
        log(
          `❌ 配置错误：账号 ${account.index} ${configErrorText(account.error)}（平台 ${
            account.platform || '未指定'
          }）`
        );
      } else {
        log(
          `✅ 账号 ${account.index} 参数格式通过（平台 ${account.platform}${
            account.identityHint ? '；' + account.identityHint : ''
          }）`
        );
      }
    }
  }
  log(
    `阶段 1 完成：${configurationError ? '❌ 配置未通过' : '✅ 账号行已读取'} | 耗时 ${
      Date.now() - configStarted
    }ms`
  );

  const legacyLines = [];
  const seenIma = new Set();
  const accountsStarted = Date.now();

  if (!configurationError) {
    log('阶段 2/3：账号签到');
    for (let i = 0; i < accounts.length; i++) {
      const account = accounts[i];
      const began = Date.now();
      log(`-------- 账号 ${account.index}/${accounts.length} --------`);
      try {
        if (Object.hasOwn(MIGRATIONS,account.platform)) {
          summary.tasks.total += 1;
          summary.tasks.skipped += 1;
          summary.skippedAccounts += 1;
          log(`⏭️ 账号 ${account.index} ${account.platform} 已迁移，请运行 ${MIGRATIONS[account.platform]} | 耗时 ${Date.now() - began}ms`);
          log(`账号 ${account.index} 统计：总任务 1 | 成功 0 | 已完成 0 | 跳过 1 | 失败 0 | 耗时 ${Date.now() - began}ms`);
        } else if ([String(account.acc.ima_uid), account.acc.refresh_token].some((value,index)=>seenIma.has(index + ':' + value))) {
          summary.tasks.total += 1;
          summary.tasks.skipped += 1;
          summary.skippedAccounts += 1;
          log(`⏭️ 账号 ${account.index} 与同一份账号名单中的 ima 凭据重复 | 耗时 ${Date.now() - began}ms`);
          log(`账号 ${account.index} 统计：总任务 1 | 成功 0 | 已完成 0 | 跳过 1 | 失败 0 | 耗时 ${Date.now() - began}ms`);
        } else if (dryRun) {
          [String(account.acc.ima_uid), account.acc.refresh_token].forEach((value,index)=>seenIma.add(index + ':' + value));
          summary.tasks.total += IMA_STAGES.length;
          summary.tasks.skipped += IMA_STAGES.length;
          summary.successfulAccounts += 1;
          log(
            `⏭️ DRY_RUN_OK：平台 ${account.platform} 参数校验通过；未请求网络，未验证真实业务`
          );
          IMA_STAGES.forEach((name,index)=>log(`⏭️ 账号 ${account.index} 阶段 ${index+1}/${IMA_STAGES.length}：${name}，预演未执行 | 耗时 0ms`));
          log(`账号 ${account.index} 统计：总任务 ${IMA_STAGES.length} | 成功 0 | 已完成 0 | 跳过 ${IMA_STAGES.length} | 失败 0 | 耗时 ${Date.now() - began}ms`);
          legacyLines.push({
            account,
            line: `[${account.platform}] ${account.identityHint || '#' + account.index} → dry-run`,
          });
        } else {
          [String(account.acc.ima_uid), account.acc.refresh_token].forEach((value,index)=>seenIma.add(index + ':' + value));
          const result = await processAccount(account);
          summary.tasks.total += result.stages.total;
          summary.tasks.success += result.stages.success;
          summary.tasks.alreadyComplete += result.stages.alreadyComplete;
          summary.tasks.skipped += result.stages.skipped;
          summary.tasks.failure += result.stages.failure;
          if (result.ok) summary.successfulAccounts += 1;
          else summary.failedAccounts += 1;
          log(
            `账号 ${account.index} 统计：总任务 ${result.stages.total} | 成功 ${result.stages.success} | 已完成 ${result.stages.alreadyComplete} | 跳过 ${result.stages.skipped} | 失败 ${result.stages.failure} | 耗时 ${Date.now() - began}ms`
          );
          legacyLines.push({
            account,
            line: `[${account.platform}] ${
              result.identity || account.identityHint || '#' + account.index
            } → ${(result.res && result.res.action) || ''}：${redact(
              (result.res && result.res.msg) || result.reason || ''
            )}`,
          });
        }
      } catch (err) {
        summary.failedAccounts += 1;
        summary.tasks.total += 1;
        summary.tasks.failure += 1;
        const code = err && err.message ? String(err.message) : 'unknown';
        log(`❌ ${reasonText(code)}；未确认签到成功`);
        log(
          `账号 ${account.index} 统计：总任务 1 | 成功 0 | 已完成 0 | 跳过 0 | 失败 1 | 耗时 ${
            Date.now() - began
          }ms`
        );
        legacyLines.push({
          account,
          line: `[${account.platform}] ${account.identityHint || '#' + account.index} → 异常`,
        });
      }
      if (!dryRun && i < accounts.length - 1) await sleep(accountGapMs());
    }
    log(`阶段 2 完成：成功账号 ${summary.successfulAccounts}，失败 ${summary.failedAccounts}，跳过 ${summary.skippedAccounts} | 耗时 ${Date.now() - accountsStarted}ms`);
  }

  const exitCode = configurationError || summary.failedAccounts ? 1 : 0;
  summary.status = configurationError
    ? 'configuration-error'
    : summary.failedAccounts
      ? summary.successfulAccounts
        ? 'partial-failure'
        : 'failure'
      : summary.skippedAccounts === summary.accounts
        ? 'migrated'
        : dryRun
          ? 'dry-run'
          : 'success';

  const body =
    `状态：${summary.status}；账号总数：${summary.accounts}；成功数：${summary.successfulAccounts}；` +
    `失败数：${summary.failedAccounts}；跳过账号 ${summary.skippedAccounts}；子任务成功：${summary.tasks.success}；已完成：${summary.tasks.alreadyComplete}；` +
    `预演跳过：${summary.tasks.skipped}`;

  log('阶段 3/3：脱敏总结通知');
  const notifyStarted = Date.now();
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dryRun || configurationError || summary.status === 'migrated', timeoutMs: 3000});
  summary.notification = summary.status === 'migrated' ? '旧账号已迁移' : await sendNotify(body + '\n' + _qlRunFooter, dryRun);

  if (!configurationError && !dryRun && notificationSelected()) {
    const channels = Object.create(null);
    for (const item of legacyLines) {
      const row = item.account;
      if (!row.serverchan && !row.pushplus && !row.qywx) continue;
      const key = row.serverchan + '|' + row.pushplus + '|' + row.qywx;
      if (!channels[key]) {
        channels[key] = {
          sct: row.serverchan,
          pp: row.pushplus,
          wx: row.qywx,
          lines: [],
        };
      }
      channels[key].lines.push(item.line);
    }
    const title = 'ai自动签到 ' + nowText().slice(0, 10);
    for (const key of Object.keys(channels)) {
      const ch = channels[key];
      const fakeAccount = { serverchan: ch.sct, pushplus: ch.pp, qywx: ch.wx };
      const sent = await sendLegacyChannelNotify(fakeAccount, title, [...ch.lines, _qlRunFooter].join('\n'), dryRun);
      if (sent.length) log(`兼容推送：${sent.join(' ')}`);
    }
  }

  log(`阶段 3 完成：${summary.notification} | 耗时 ${Date.now() - notifyStarted}ms`);

  summary.durationMs = Date.now() - started;
  summary.finishedAt = nowText();
  qinglongReadableLog('----------------------------------------');
  log(body);
  log(
    `子任务统计：总数 ${summary.tasks.total} | 成功 ${summary.tasks.success} | 已完成 ${summary.tasks.alreadyComplete} | 跳过 ${summary.tasks.skipped} | 失败 ${summary.tasks.failure}`
  );
  log(
    `总耗时：${summary.durationMs}ms | 完成时间：${summary.finishedAt} | 通知状态：${summary.notification} | 最终状态：${summary.status}`
  );
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify(summary));
  process.exitCode = exitCode;
  qinglongReadableLog(_qlRunFooter);
}

if (require.main === module) {
  main().catch(async () => {
    process.exitCode = 1;
    log('❌ 任务执行异常（已脱敏）');
    const {text} = await qinglongRandomText({dryRun:true});
    qinglongReadableLog('TASK_SUMMARY='+JSON.stringify({task:TITLE,catalogId:CATALOG_ID,status:'failure',exitCode:1}));
    qinglongReadableLog(text);
  });
}

module.exports = {
  parseAccounts,
  validateAccount,
  CREDENTIAL_ENV,
  DRY_RUN_ENV,
};
