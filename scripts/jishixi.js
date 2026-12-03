// name: 技实习自动签到
// cron: 42 8 * * *
/**
 * 广州市工贸技师学院 · 技实习自动签到打卡 · 青龙独立维护版
 *
 * 上游：1665169869/jishixi_auto_checkin · index.js
 * 仓库：https://github.com/1665169869/jishixi_auto_checkin
 * 分支：master
 * 提交：5a25a2e3c203d22ce16d451cf8a8e2081d4aacce
 * 授权：MIT
 * 原作者：白羽 <1665169869@qq.com>
 *
 * 功能盘点（主来源）：
 * - 学号+密码登录 https://gzgm.cydgsx.com（/logina → /mobileModelAdd → /m/home/appLogin → /m/s/Home/Index）
 * - 从 /m/s/Log/wLog 获取加密 Cookie 键值，TripleDES-ECB 加密后提交 /m/s/Log/SaveWriteLog 实习日志打卡
 * - 打卡载荷含实习状态、日志正文、经纬度与地址
 * - 上游硬编码 USERS、固定坐标与固定日志正文已移除；改为环境变量，坐标必须由用户配置
 *
 * JISHIXI_ACCOUNTS（必填）：每个非空行一个账号。
 *   - JSON：{"user_account":"学号","psw":"密码","posLong":经度,"posLati":纬度,"posAddress":"地址","interContent":"可选日志"}
 *   - 或：学号|密码（仅在首个竖线处拆分，后续全文视为密码；位置取共享环境变量）
 * 不使用 &、@ 分隔账号。学号、密码、Cookie、加密键永不打印；登录后若返回 loginUserName 则直接显示。
 * JISHIXI_POS_LONG / JISHIXI_POS_LATI / JISHIXI_POS_ADDRESS：共享默认坐标与地址；账号 JSON 内字段优先。
 * JISHIXI_INTER_CONTENT：共享默认实习日志正文；账号 JSON 的 interContent 优先。
 * JISHIXI_BASE_URL：接口根地址，默认 https://gzgm.cydgsx.com（其他学校需自行改成对应域名）。
 * JISHIXI_DRY_RUN=1：完全断网预演，只校验参数并模拟流程与通知摘要（不投递、不发业务请求）。
 * JISHIXI_TIMEOUT_MS：单次 HTTP 超时毫秒，默认 20000（1000–120000）。
 * QINGLONG_NOTIFY / QINGLONG_NOTIFY_SCRIPTS / QINGLONG_NOTIFY_DIR：青龙通知策略。
 *
 * SPDX-License-Identifier: MIT
 *
 * MIT License
 * Copyright (c) 2024 白羽
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the Software), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in all
 * copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED AS IS, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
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
  const title = "技实习自动签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["JISHIXI_DRY_RUN"] || ''));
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

const crypto = require('node:crypto');
const https = require('node:https');
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const { URL } = require('node:url');
const { execFile } = require('node:child_process');

const TITLE = '技实习自动签到';
const CATALOG_ID = '9ae0664c90671962';
const CREDENTIAL_ENV = 'JISHIXI_ACCOUNTS';
const DRY_RUN_ENV = 'JISHIXI_DRY_RUN';
const DEFAULT_BASE_URL = 'https://gzgm.cydgsx.com';
const DEFAULT_TIMEOUT_MS = 20000;
const MAX_RESPONSE_BYTES = 1024 * 1024;
const ACCOUNT_GAP_MS = 2000;
const DEFAULT_INTER_CONTENT = '今日实习正常，按计划完成工作。';
const DEFAULT_UA =
  'Mozilla/5.0 (Linux; Android 9; 23127PN0CC Build/PQ3A.190705.08211539; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/91.0.4472.114 Safari/537.36';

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
  if (typeof value === 'string' && value) secrets.add(value);
}

function redact(value) {
  let text = String(value == null ? '' : value).replace(
    /[\r\n\u0000-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/g,
    ' '
  );
  for (const secret of [...secrets].sort((a, b) => b.length - a.length)) {
    if (secret) text = text.split(secret).join('[已隐藏]');
  }
  text = text.replace(/Bearer\s+[A-Za-z0-9._+/=-]+/gi, 'Bearer [已隐藏]');
  text = text.replace(/\b[a-fA-F0-9]{32,}\b/g, '[已隐藏]');
  return text;
}

function timeoutMs() {
  const value = Number.parseInt(process.env.JISHIXI_TIMEOUT_MS || '', 10);
  return Number.isFinite(value) && value >= 1000 && value <= 120000
    ? value
    : DEFAULT_TIMEOUT_MS;
}

function baseUrl() {
  const raw = String(process.env.JISHIXI_BASE_URL || DEFAULT_BASE_URL).trim();
  return raw.replace(/\/$/, '') || DEFAULT_BASE_URL;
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
    'scripts/jishixi_checkin.js',
    'jishixi_checkin.js',
    'index.js',
    'jishixi',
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

function readCredentialRaw() {
  const primary = process.env[CREDENTIAL_ENV];
  if (primary != null && String(primary).trim() !== '') return String(primary);
  return '';
}

function parseCoord(value) {
  if (value === undefined || value === null || value === '') return '';
  const num = Number(value);
  if (!Number.isFinite(num)) return '';
  return String(value).trim();
}

function parseAccountLine(line, index) {
  remember(line);
  const trimmed = String(line || '').trim();
  if (!trimmed) return { index, valid: false, reason: 'empty-line' };

  let raw = {};
  if (trimmed.startsWith('{')) {
    try {
      raw = JSON.parse(trimmed);
    } catch {
      return { index, valid: false, reason: 'invalid-json' };
    }
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) {
      return { index, valid: false, reason: 'invalid-json' };
    }
  } else {
    const pipe = trimmed.indexOf('|');
    if (pipe <= 0) return { index, valid: false, reason: 'invalid-format' };
    const userAccount = trimmed.slice(0, pipe).trim();
    const rest = trimmed.slice(pipe + 1);
    remember(userAccount);
    remember(rest);
    raw = { user_account: userAccount, psw: rest };
  }

  const userAccount = String(raw.user_account || raw.account || raw.username || '').trim();
  const password = String(raw.psw || raw.password || raw.passwd || '').trim();
  remember(userAccount);
  remember(password);

  const posLong = parseCoord(
    raw.posLong != null ? raw.posLong : raw.longitude != null ? raw.longitude : process.env.JISHIXI_POS_LONG
  );
  const posLati = parseCoord(
    raw.posLati != null ? raw.posLati : raw.latitude != null ? raw.latitude : process.env.JISHIXI_POS_LATI
  );
  const posAddress = String(
    raw.posAddress != null
      ? raw.posAddress
      : raw.address != null
        ? raw.address
        : process.env.JISHIXI_POS_ADDRESS || ''
  ).trim();
  const interContent = String(
    raw.interContent != null
      ? raw.interContent
      : process.env.JISHIXI_INTER_CONTENT || DEFAULT_INTER_CONTENT
  ).trim();

  if (!userAccount || !password) {
    return { index, valid: false, reason: 'missing-credentials' };
  }
  if (!posLong || !posLati || !posAddress) {
    return { index, valid: false, reason: 'missing-location' };
  }
  const longNum = Number(posLong);
  const latiNum = Number(posLati);
  if (!Number.isFinite(longNum) || longNum < -180 || longNum > 180) {
    return { index, valid: false, reason: 'invalid-longitude' };
  }
  if (!Number.isFinite(latiNum) || latiNum < -90 || latiNum > 90) {
    return { index, valid: false, reason: 'invalid-latitude' };
  }

  return {
    index,
    valid: true,
    userAccount,
    password,
    posLong: longNum,
    posLati: latiNum,
    posAddress,
    interContent: interContent || DEFAULT_INTER_CONTENT,
  };
}

function parseAccounts(raw) {
  const lines = String(raw || '')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
  return lines.map((line, index) => parseAccountLine(line, index + 1));
}

function encodeForm(data) {
  const parts = [];
  for (const [key, value] of Object.entries(data)) {
    if (value === undefined) continue;
    const text = value === null ? '' : String(value);
    parts.push(`${encodeURIComponent(key)}=${encodeURIComponent(text)}`);
  }
  return parts.join('&');
}

function cookieHeader(cookieMap) {
  return Object.entries(cookieMap)
    .map(([key, value]) => `${key}=${value}`)
    .join('; ');
}

function parseSetCookiePair(setCookie) {
  const first = String(setCookie || '').split(';')[0];
  const index = first.indexOf('=');
  if (index <= 0) return null;
  const name = first.slice(0, index).trim();
  const value = first.slice(index + 1);
  if (!name) return null;
  remember(value);
  return { name, value };
}

function mergeSetCookies(cookieMap, setCookieHeader) {
  const list = Array.isArray(setCookieHeader)
    ? setCookieHeader
    : setCookieHeader
      ? [setCookieHeader]
      : [];
  for (const item of list) {
    const pair = parseSetCookiePair(item);
    if (pair) cookieMap[pair.name] = pair.value;
  }
  return cookieMap;
}

function encryptByDES(message, keyValue) {
  let key = Buffer.from(String(keyValue), 'utf8');
  if (key.length < 24) key = Buffer.concat([key, Buffer.alloc(24 - key.length)]);
  else if (key.length > 24) key = key.subarray(0, 24);
  const cipher = crypto.createCipheriv('des-ede3-ecb', key, null);
  cipher.setAutoPadding(true);
  return Buffer.concat([cipher.update(String(message), 'utf8'), cipher.final()]).toString('base64');
}

function httpRequest(urlString, { method = 'GET', headers = {}, body = null } = {}) {
  return new Promise((resolve, reject) => {
    let settled = false;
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
    if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') return fail('invalid-url');
    const lib = parsed.protocol === 'https:' ? https : http;
    const payload = body == null ? null : Buffer.from(String(body), 'utf8');
    const reqHeaders = { ...headers };
    if (payload) {
      reqHeaders['Content-Length'] = String(payload.length);
      if (!reqHeaders['Content-Type'] && !reqHeaders['content-type']) {
        reqHeaders['Content-Type'] = 'application/x-www-form-urlencoded; charset=UTF-8';
      }
    }
    const req = lib.request(
      {
        protocol: parsed.protocol,
        hostname: parsed.hostname,
        port: parsed.port || (parsed.protocol === 'https:' ? 443 : 80),
        path: parsed.pathname + parsed.search,
        method,
        headers: reqHeaders,
        timeout: timeoutMs(),
      },
      (res) => {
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
      }
    );
    req.on('timeout', () => {
      fail('timeout');
      req.destroy();
    });
    req.on('error', () => fail('network-error'));
    if (payload) req.write(payload);
    req.end();
  });
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function apiUrl(pathname) {
  const root = baseUrl();
  const pathPart = String(pathname || '').startsWith('/')
    ? String(pathname)
    : `/${String(pathname || '')}`;
  return root + pathPart;
}

function parseJsonSafe(text) {
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

function pickIdentity(cookieMap, loginBody) {
  if (cookieMap && cookieMap.loginUserName) {
    return String(cookieMap.loginUserName);
  }
  const result = loginBody && loginBody.result;
  if (result && typeof result === 'object') {
    for (const key of ['user_name', 'userName', 'nickname', 'nickName', 'realName', 'name']) {
      if (result[key] != null && String(result[key]).trim()) return String(result[key]).trim();
    }
    if (result.user_id != null && String(result.user_id).trim()) {
      return `uid:${result.user_id}`;
    }
  }
  return '';
}

async function loginAccount(account) {
  const cookieMap = {};
  const commonHeaders = {
    'User-Agent': DEFAULT_UA,
    Accept: 'application/json, text/plain, */*',
  };

  const loginBody = encodeForm({
    params: JSON.stringify({
      psw: account.password,
      user_account: account.userAccount,
    }),
  });
  const loginaResponse = await httpRequest(apiUrl('/logina'), {
    method: 'POST',
    headers: {
      ...commonHeaders,
      'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
    },
    body: loginBody,
  });
  log(`登录响应状态码：${loginaResponse.statusCode}；长度：${loginaResponse.text.length} 字节`);
  mergeSetCookies(cookieMap, loginaResponse.headers['set-cookie']);
  const loginJson = parseJsonSafe(loginaResponse.text);
  if (loginaResponse.statusCode !== 200 || !loginJson || loginJson.state !== 1) {
    throw new Error('login-failed');
  }
  const userId = loginJson.result && loginJson.result.user_id;
  if (userId == null || String(userId).trim() === '') {
    throw new Error('login-missing-userid');
  }
  remember(String(userId));

  const deviceBody = encodeForm({
    params: JSON.stringify({
      appType: 'android',
      appVersion: '5.0',
      brand: 'ipad',
      manufacturer: 'ipad',
      model: '23127PN0CC',
      release: '9',
      user_id: userId,
    }),
  });
  const deviceResponse = await httpRequest(apiUrl('/mobileModelAdd'), {
    method: 'POST',
    headers: {
      ...commonHeaders,
      'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
      Cookie: cookieHeader(cookieMap),
    },
    body: deviceBody,
  });
  log(`设备登记响应状态码：${deviceResponse.statusCode}；长度：${deviceResponse.text.length} 字节`);
  mergeSetCookies(cookieMap, deviceResponse.headers['set-cookie']);

  const appLoginUrl = new URL(apiUrl('/m/home/appLogin'));
  appLoginUrl.searchParams.set('jxnApp', '0');
  appLoginUrl.searchParams.set('user_id', String(userId));
  appLoginUrl.searchParams.set('type', '1');
  const appLoginResponse = await httpRequest(appLoginUrl.toString(), {
    method: 'GET',
    headers: {
      ...commonHeaders,
      Cookie: cookieHeader(cookieMap),
    },
  });
  log(`会话跳转响应状态码：${appLoginResponse.statusCode}`);
  if (appLoginResponse.statusCode !== 302) {
    throw new Error('app-login-failed');
  }
  mergeSetCookies(cookieMap, appLoginResponse.headers['set-cookie']);

  const homeResponse = await httpRequest(apiUrl('/m/s/Home/Index'), {
    method: 'GET',
    headers: {
      ...commonHeaders,
      Cookie: cookieHeader(cookieMap),
    },
  });
  log(`首页响应状态码：${homeResponse.statusCode}；长度：${homeResponse.text.length} 字节`);
  mergeSetCookies(cookieMap, homeResponse.headers['set-cookie']);

  const identity = pickIdentity(cookieMap, loginJson);
  return { cookieMap, identity, loginJson };
}

async function getEncryptKey(cookieMap) {
  const response = await httpRequest(apiUrl('/m/s/Log/wLog?articleId=0'), {
    method: 'GET',
    headers: {
      'User-Agent': DEFAULT_UA,
      Cookie: cookieHeader(cookieMap),
      Accept: 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    },
  });
  log(`加密页响应状态码：${response.statusCode}`);
  const setCookie = response.headers['set-cookie'];
  const list = Array.isArray(setCookie) ? setCookie : setCookie ? [setCookie] : [];
  if (!list.length) throw new Error('encrypt-key-missing');
  const pair = parseSetCookiePair(list[0]);
  if (!pair) throw new Error('encrypt-key-invalid');
  mergeSetCookies(cookieMap, setCookie);
  return pair;
}

function interpretSaveResult(response) {
  const contentType = String(
    (response.headers && (response.headers['content-type'] || response.headers['Content-Type'])) || ''
  );
  if (response.statusCode !== 200) {
    throw new Error('checkin-http-failed');
  }
  if (!contentType.includes('application/json')) {
    throw new Error('checkin-non-json');
  }
  const body = parseJsonSafe(response.text);
  if (!body || typeof body !== 'object') {
    throw new Error('checkin-non-json');
  }
  const state = body.state;
  const message = String(body.msg || body.message || body.info || '');
  if (/已打卡|已签到|重复|已经提交|勿重复/.test(message)) {
    return { state: 'alreadyComplete', message: message || '今日已打卡' };
  }
  if (state === 1 || state === '1' || body.success === true || body.code === 0 || body.code === 200) {
    return { state: 'success', message: message || '打卡成功' };
  }
  if (state === undefined && body.success === undefined && body.code === undefined) {
    // 上游仅核验 HTTP 200 + JSON；无业务码时按成功闭合
    return { state: 'success', message: message || '打卡成功（接口返回 JSON）' };
  }
  throw new Error(`checkin-business:${message || state || '打卡失败'}`);
}

async function saveWriteLog(account, cookieMap, encryptPair) {
  const data = {
    InternStateId: 1,
    interContent: account.interContent,
    logImg: '',
    posAddress: account.posAddress,
    posLong: account.posLong,
    posLati: account.posLati,
    locationType: 2,
    ArticleId: 0,
  };
  data[encryptPair.name] = encryptByDES(encryptPair.name, encryptPair.value);
  const response = await httpRequest(apiUrl('/m/s/Log/SaveWriteLog'), {
    method: 'POST',
    headers: {
      'User-Agent': DEFAULT_UA,
      Cookie: cookieHeader(cookieMap),
      'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
      Accept: 'application/json, text/plain, */*',
    },
    body: encodeForm(data),
  });
  log(`打卡响应状态码：${response.statusCode}；长度：${response.text.length} 字节`);
  return interpretSaveResult(response);
}

async function processAccount(account) {
  const stages = { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failure: 0 };
  const mark = (key) => {
    stages.total += 1;
    stages[key] += 1;
  };

  log(`账号 ${account.index} | 子阶段 1/3：登录`);
  const stage1 = Date.now();
  const session = await loginAccount(account);
  if (session.identity) log(`账号 ${account.index} 官方身份：${session.identity}`);
  else log(`账号 ${account.index} 登录成功（未返回公开昵称，使用序号）`);
  log(`✅ 登录完成 | 耗时 ${Date.now() - stage1}ms`);
  mark('success');

  log(`账号 ${account.index} | 子阶段 2/3：获取打卡加密参数`);
  const stage2 = Date.now();
  const encryptPair = await getEncryptKey(session.cookieMap);
  log(`✅ 加密参数已获取 | 耗时 ${Date.now() - stage2}ms`);
  mark('success');

  log(`账号 ${account.index} | 子阶段 3/3：提交实习日志打卡`);
  const stage3 = Date.now();
  const saved = await saveWriteLog(account, session.cookieMap, encryptPair);
  if (saved.state === 'alreadyComplete') {
    log(`☑️ ${redact(saved.message)} | 耗时 ${Date.now() - stage3}ms`);
    mark('alreadyComplete');
  } else {
    log(`✅ ${redact(saved.message)} | 耗时 ${Date.now() - stage3}ms`);
    mark('success');
  }
  return { ok: true, stages, identity: session.identity, checkinState: saved.state };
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
    delete env.JISHIXI_ACCOUNTS;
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
    delete env.JISHIXI_ACCOUNTS;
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

function reasonText(code) {
  const map = {
    timeout: '请求超时',
    'response-too-large': '响应过大',
    'network-error': '网络请求失败',
    'response-error': '响应读取失败',
    'response-aborted': '响应中断',
    'invalid-url': '地址无效',
    'login-failed': '登录业务失败，请核对学号与密码',
    'login-missing-userid': '登录未返回 user_id',
    'app-login-failed': '获取应用会话失败（未收到预期跳转）',
    'encrypt-key-missing': '未获取到打卡加密 Cookie',
    'encrypt-key-invalid': '打卡加密 Cookie 无效',
    'checkin-http-failed': '打卡接口 HTTP 状态异常',
    'checkin-non-json': '打卡接口未返回 JSON',
    'invalid-json': '账号 JSON 格式错误',
    'invalid-format': '账号行格式错误，需为 JSON 或 学号|密码',
    'missing-credentials': '缺少学号或密码',
    'missing-location': '缺少经度、纬度或地址（账号 JSON 或 JISHIXI_POS_*）',
    'invalid-longitude': '经度无效',
    'invalid-latitude': '纬度无效',
    'empty-line': '空账号行',
  };
  if (map[code]) return map[code];
  if (String(code).startsWith('checkin-business:')) {
    return `打卡失败：${redact(String(code).slice('checkin-business:'.length))}`;
  }
  return redact(code || '请求失败');
}

async function main() {
  const started = Date.now();
  const dryRun = enabled(process.env[DRY_RUN_ENV]);
  const accounts = parseAccounts(readCredentialRaw());
  const summary = {
    task: TITLE,
    catalogId: CATALOG_ID,
    mode: dryRun ? 'dry-run' : 'live',
    accounts: accounts.length,
    successfulAccounts: 0,
    failedAccounts: 0,
    tasks: { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failure: 0 },
    status: '',
    notification: '',
  };

  qinglongReadableLog('========================================');
  qinglongReadableLog(`【${TITLE}】`);
  qinglongReadableLog(`开始时间：${nowText()}`);
  qinglongReadableLog(`运行模式：${dryRun ? 'DRY_RUN（完全断网）' : 'LIVE'}`);
  qinglongReadableLog(`账号数量：${accounts.length}`);
  qinglongReadableLog(`接口根地址：${baseUrl()}`);
  qinglongReadableLog('========================================');

  log('阶段 1/3：配置检查');
  const configStarted = Date.now();
  let configurationError = false;
  if (!accounts.length) {
    configurationError = true;
    log(`❌ 配置错误：缺少 ${CREDENTIAL_ENV} 的非空账号行`);
  } else {
    for (const account of accounts) {
      if (!account.valid) {
        configurationError = true;
        log(`❌ 配置错误：账号 ${account.index} ${reasonText(account.reason)}`);
      } else {
        log(`账号 ${account.index} 配置可读：地址长度=${account.posAddress.length}；日志长度=${account.interContent.length}`);
      }
    }
  }
  log(
    `阶段 1 完成：${configurationError ? '❌ 配置未通过' : '✅ 账号行已读取'} | 耗时 ${
      Date.now() - configStarted
    }ms`
  );

  if (!configurationError) {
    log('阶段 2/3：账号打卡');
    for (let i = 0; i < accounts.length; i++) {
      const account = accounts[i];
      const began = Date.now();
      log(`-------- 账号 ${account.index}/${accounts.length} --------`);
      try {
        if (dryRun) {
          summary.tasks.total += 1;
          summary.tasks.skipped += 1;
          summary.successfulAccounts += 1;
          log(
            '⏭️ DRY_RUN_OK：学号/密码/坐标字段校验通过；未请求技实习 API，未验证真实业务'
          );
          log(
            `账号 ${account.index} 统计：总任务 1 | 成功 0 | 已完成 0 | 跳过 1 | 失败 0 | 耗时 ${
              Date.now() - began
            }ms`
          );
        } else {
          const result = await processAccount(account);
          summary.tasks.total += result.stages.total;
          summary.tasks.success += result.stages.success;
          summary.tasks.alreadyComplete += result.stages.alreadyComplete;
          summary.tasks.skipped += result.stages.skipped;
          summary.tasks.failure += result.stages.failure;
          if (result.ok) summary.successfulAccounts += 1;
          else summary.failedAccounts += 1;
          if (result.identity) log(`账号 ${account.index} 核对身份：${result.identity}`);
          log(
            `账号 ${account.index} 统计：总任务 ${result.stages.total} | 成功 ${result.stages.success} | 已完成 ${result.stages.alreadyComplete} | 跳过 ${result.stages.skipped} | 失败 ${result.stages.failure} | 耗时 ${Date.now() - began}ms`
          );
        }
      } catch (err) {
        summary.failedAccounts += 1;
        summary.tasks.total += 1;
        summary.tasks.failure += 1;
        const code = err && err.message ? String(err.message) : 'unknown';
        log(`❌ ${reasonText(code)}；未确认打卡成功`);
        log(
          `账号 ${account.index} 统计：总任务 1 | 成功 0 | 已完成 0 | 跳过 0 | 失败 1 | 耗时 ${
            Date.now() - began
          }ms`
        );
      }
      if (!dryRun && i < accounts.length - 1) await sleep(ACCOUNT_GAP_MS);
    }
  }

  const exitCode = configurationError || summary.failedAccounts ? 1 : 0;
  summary.status = configurationError
    ? 'configuration-error'
    : summary.failedAccounts
      ? summary.successfulAccounts
        ? 'partial-failure'
        : 'failure'
      : dryRun
        ? 'dry-run'
        : 'success';

  const body =
    `状态：${summary.status}；账号总数：${summary.accounts}；成功数：${summary.successfulAccounts}；` +
    `失败数：${summary.failedAccounts}；子任务成功：${summary.tasks.success}；已完成：${summary.tasks.alreadyComplete}；` +
    `预演跳过：${summary.tasks.skipped}`;

  log('阶段 3/3：脱敏总结通知');
  const notifyStarted = Date.now();
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dryRun, timeoutMs: 3000});
  summary.notification = await sendNotify((body + '\n' + _qlRunFooter), dryRun);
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
  main().catch(() => {
    process.exitCode = 1;
    console.error('任务执行异常（已脱敏）');
  });
}

module.exports = {
  parseAccounts,
  encryptByDES,
  interpretSaveResult,
  TITLE,
  CATALOG_ID,
};
