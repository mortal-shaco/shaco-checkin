// name: 机场自动登录签到
// cron: 1 8 * * *
/**
 * name: 机场自动登录签到
 * cron: 0 8 * * *
 * 上游：lliei0x/aitport-auto-checkin，checkin.ts
 * 版本：793f17fd25e6257f990abcdcd55f0a64f8d4abd8
 * 许可：GPL-3.0，维护版本沿用上游许可与署名。
 * 上游原始说明：优雅的自动登录+签到脚本 (TypeScript 版)；运行方式: bun checkin.ts
 * 本文件运行方式：Node.js >= 18，node candidate.js；无需第三方依赖。
 *
 * 功能盘点：邮箱密码登录、签到、今日已签识别、奖励 MB / 累计流量 GB、PushPlus HTML 卡片。
 * 上游无 cron，本版本建议每日 08:00；无同产品维护脚本或相关来源需要合并。
 * 唯一业务写操作为签到（可能获得流量）；不修改密码、订阅或账户资料。
 *
 * AITPORT_ACCOUNTS：每行 邮箱|密码；只在第一个 | 分割，密码中的后续 | 和空格原样保留。
 * 从 https://flzt.top 的个人注册/登录信息获取，勿复制他人的凭据。
 * 单账号兼容 USER_EMAIL、USER_PASSWORD；设置 AITPORT_ACCOUNTS 时优先使用该变量。
 * AITPORT_DRY_RUN=1：验证配置并模拟步骤，禁止业务及通知网络，也不加载通知模块。
 * PUSHPLUS_TOKEN：可选，从 PushPlus 官网个人中心获取，保留上游 HTML 通知。
 * QINGLONG_NOTIFY=auto（默认）/1/0：自动按名单、强制启用、全部关闭。
 * QINGLONG_NOTIFY_SCRIPTS：自动模式白名单，支持目录相对路径、文件名、通配符及
 * be4fa480e7c5151e；以逗号、分号或空白分隔，* 为全部，空字符串关闭全部。
 * 默认 listed-only 无内置名单；auto 未配置名单时不发送青龙通知。
 * QINGLONG_NOTIFY_DIR：可选，青龙 sendNotify.js 或 notify.py 所在目录。
 * 通知只含账号序号及脱敏统计，失败不改变业务退出码；全局关闭同时关闭 PushPlus。
 */
'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "机场自动登录签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["AITPORT_DRY_RUN"] || ''));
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

const https = require('node:https');
const path = require('node:path');
const fs = require('node:fs');
const { spawn } = require('node:child_process');

const TITLE = '机场自动登录签到';
const CATALOG = 'be4fa480e7c5151e';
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

const BASE = 'https://flzt.top';
const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36';
const started = Date.now();
const dry = process.env.AITPORT_DRY_RUN === '1';
const secrets = new Set();
const accounts = [];
const results = [];
const summary = { task: TITLE, mode: dry ? 'dry-run' : 'live', accounts: 0,
  success: 0, failed: 0, skipped: 0, tasks: { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 },
  status: 'failure', notification: 'pending' };

function remember(value) { if (typeof value === 'string' && value) secrets.add(value); }
function redact(value, maskPhone = true) {
  let text = String(value).replace(/[\r\n\u0000-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/g, ' ');
  for (const secret of [...secrets].sort((a, b) => b.length - a.length)) text = text.split(secret).join('[已隐藏]');
  text = text.replace(/[\w.+%-]+@[\w.-]+\.[A-Za-z]{2,}/g, '[邮箱已隐藏]');
  return maskPhone ? text.replace(/\+?\d[\d ()-]{8,}\d/g, '[号码已隐藏]') : text;
}
function time() { return new Date().toLocaleTimeString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false }); }
function stamp() { return new Date().toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false }); }
function log(message) { qinglongReadableLog(`[${time()}] ${message}`); }
function fail(message) { return new Error(message); }
function truth(value) { return ['1', 'true', 'yes', 'on'].includes(String(value).toLowerCase()); }
function off(value) { return ['0', 'false', 'no', 'off'].includes(String(value).toLowerCase()); }

// 固定 HTTPS 目标，不跟随重定向；完整请求期限、响应体上限均独立于服务端行为。
function request(url, method = 'GET', body, headers = {}) {
  if (dry) return Promise.reject(fail('断网预演禁止 HTTP 请求'));
  return new Promise((resolve, reject) => {
    const bytes = body === undefined ? null : Buffer.from(JSON.stringify(body));
    let settled = false;
    let timer;
    const finish = (err, value) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (err) reject(err); else resolve(value);
    };
    const req = https.request(url, { method, headers: { ...headers,
      ...(bytes ? { 'Content-Type': 'application/json', 'Content-Length': bytes.length } : {}) } }, res => {
      const parts = [];
      let size = 0;
      res.on('data', part => {
        size += part.length;
        if (size > 1024 * 1024) {
          finish(fail('响应超过安全大小限制'));
          res.destroy(); req.destroy();
        } else parts.push(part);
      });
      res.on('error', () => finish(fail('响应读取失败')));
      res.on('aborted', () => finish(fail('响应被中断')));
      res.on('end', () => {
        if (settled) return;
        if (res.statusCode < 200 || res.statusCode >= 300) {
          finish(fail(`HTTP 状态异常（${res.statusCode}）`)); return;
        }
        try {
          const json = JSON.parse(Buffer.concat(parts).toString('utf8'));
          if (!json || typeof json !== 'object' || Array.isArray(json)) throw fail('结构异常');
          finish(null, json);
        } catch { finish(fail('接口未返回有效 JSON 对象')); }
      });
    });
    timer = setTimeout(() => { finish(fail('请求超时（15 秒）')); req.destroy(); }, 15000);
    req.on('error', () => finish(fail('网络请求失败，请检查连通性或证书')));
    if (bytes) req.write(bytes);
    req.end();
  });
}

function parseAccounts() {
  remember(process.env.PUSHPLUS_TOKEN);
  remember(process.env.USER_EMAIL);
  remember(process.env.USER_PASSWORD);
  const combined = process.env.AITPORT_ACCOUNTS;
  if (combined !== undefined) {
    for (const raw of combined.split(/\r?\n/).filter(line => line.trim())) {
      remember(raw);
      const split = raw.indexOf('|');
      const email = split < 0 ? '' : raw.slice(0, split).trim();
      const password = split < 0 ? '' : raw.slice(split + 1);
      remember(email); remember(password);
      accounts.push({ email, password, valid: /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) && password.length > 0 });
    }
  } else if (process.env.USER_EMAIL !== undefined || process.env.USER_PASSWORD !== undefined) {
    const email = (process.env.USER_EMAIL || '').trim();
    const password = process.env.USER_PASSWORD || '';
    accounts.push({ email, password, valid: /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) && password.length > 0 && !/[\r\n]/.test(password) });
  }
  summary.accounts = accounts.length;
}

function showIdentity(json, index) {
  const values = [json.data?.user, json.data, json.user, json].filter(v => v && typeof v === 'object');
  for (const obj of values) {
    for (const field of ['nickname', 'username', 'display_name', 'displayName', 'public_uid', 'uid']) {
      if ((typeof obj[field] === 'string' && obj[field]) || typeof obj[field] === 'number') {
        // 明确标注为公开 UID 的数字不是手机号，保留原值供用户核对。
        log(`账号 ${index} 官方身份（${field}）：${redact(obj[field], !['public_uid', 'uid'].includes(field))}`);
      }
    }
  }
}

async function stage(record, number, name, action) {
  const start = Date.now();
  log(`账号 ${record.account} · 阶段 ${number}/2 ${name} 开始`);
  try {
    const state = await action();
    record[state] += 1;
    log(`账号 ${record.account} · 阶段 ${number}/2 ${name} ${state === 'alreadyComplete' ? '☑️ 今日已完成' : state === 'skipped' ? '⏭️ 预演跳过请求' : '✅ 成功'}，耗时 ${Date.now() - start} 毫秒`);
    return state;
  } catch (error) {
    record.failed += 1;
    log(`账号 ${record.account} · 阶段 ${number}/2 ${name} ❌ ${redact(error.message)}，耗时 ${Date.now() - start} 毫秒`);
    throw error;
  }
}

async function runAccount(account, index) {
  const start = Date.now();
  const record = { account: index, total: 2, success: 0, alreadyComplete: 0, skipped: 0, failed: 0, status: 'failure' };
  let token;
  try {
    await stage(record, 1, '配置与登录', async () => {
      if (!account.valid) throw fail('账号配置错误：每行应为邮箱|密码；也可使用单账号兼容变量');
      if (dry) return 'skipped';
      const json = await request(`${BASE}/api/v1/passport/auth/login`, 'POST',
        { email: account.email, password: account.password }, { 'User-Agent': UA });
      token = json.data?.auth_data || json.data?.token;
      if (typeof token !== 'string' || !token.trim() || /[\r\n]/.test(token)) throw fail('登录业务失败：未获得有效授权');
      remember(token);
      showIdentity(json, index);
      return 'success';
    });
    await stage(record, 2, '每日签到', async () => {
      if (dry) return 'skipped';
      const json = await request(`${BASE}/api/v1/user/checkIn`, 'GET', undefined,
        { authorization: token, 'User-Agent': UA });
      showIdentity(json, index);
      if (json.status === 'success') {
        const reward = json.data?.reward_mb;
        const total = json.data?.total_checkin_traffic;
        const validNumber = v => typeof v === 'number' && Number.isFinite(v) && v >= 0;
        const rewardText = validNumber(reward) ? `${reward} MB` : '接口未提供';
        const totalText = validNumber(total) ? `${(total / 1024 ** 3).toFixed(2)} GB` : '接口未提供';
        record.reward = rewardText; record.traffic = totalText;
        log(`账号 ${index} 签到成功：获得流量 ${rewardText}；累计签到流量 ${totalText}`);
        return 'success';
      }
      if (typeof json.message === 'string' && json.message.toLowerCase().includes('already checked in')) return 'alreadyComplete';
      throw fail('签到业务失败：未收到成功或今日已签确认');
    });
    record.status = dry ? 'dry-run' : 'success';
  } catch {
    record.skipped = record.total - record.success - record.alreadyComplete - record.failed;
    record.status = account.valid ? 'failure' : 'configuration-error';
  } finally {
    record.durationMs = Date.now() - start;
    results.push(record);
    log(`账号 ${index} 统计：总任务 ${record.total}，成功 ${record.success}，已完成 ${record.alreadyComplete}，跳过 ${record.skipped}，失败 ${record.failed}，耗时 ${record.durationMs} 毫秒；状态 ${record.status}`);
  }
}

function selectedForQinglong() {
  const flag = process.env.QINGLONG_NOTIFY || 'auto';
  if (off(flag)) return false;
  const selection = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (selection !== undefined && !selection.trim()) return false;
  if (truth(flag)) return true;
  if (selection === undefined) return false;
  const filename = path.basename(__filename);
  const normalized = __filename.replace(/\\/g, '/');
  const scriptsAt = normalized.lastIndexOf('/scripts/');
  const relative = scriptsAt < 0 ? filename : normalized.slice(scriptsAt + 9);
  const names = [CATALOG, filename, relative];
  return selection.split(/[,;\s]+/).filter(Boolean).some(selector => {
    const regex = new RegExp('^' + selector.split('*').map(part => part.split('?')
      .map(s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.')).join('.*') + '$');
    return names.some(name => regex.test(name));
  });
}

// 在独立子进程运行青龙通知工具；限制执行时间、不回显插件输出、不通过命令行传递内容。
function notifyChild(command, args, payload) {
  return new Promise(resolve => {
    let done = false;
    let timer;
    const finish = ok => { if (!done) { done = true; clearTimeout(timer); resolve(ok); } };
    const child = spawn(command, args, { stdio: ['pipe', 'ignore', 'ignore'] });
    timer = setTimeout(() => { child.kill('SIGKILL'); finish(false); }, 15000);
    child.on('error', () => finish(false));
    child.on('close', code => finish(code === 0));
    child.stdin.on('error', () => {});
    child.stdin.end(JSON.stringify(payload));
  });
}

async function qinglongNotify(payload) {
  const directories = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  const jsDriver = `const fs=require('node:fs'); const p=JSON.parse(fs.readFileSync(0,'utf8')); Promise.resolve().then(()=>require(process.argv[1]).sendNotify(p.title,p.body)).then(r=>process.exit(r===false?1:0),()=>process.exit(1));`;
  for (const directory of [...new Set(directories)]) {
    const file = path.resolve(directory, 'sendNotify.js');
    if (fs.existsSync(file) && await notifyChild(process.execPath, ['-e', jsDriver, file], payload)) return true;
  }
  const pythonDriver = 'import sys,json,importlib.util\np=json.load(sys.stdin)\nif len(sys.argv)>1:\n s=importlib.util.spec_from_file_location("qinglong_notification",sys.argv[1]); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)\nelse:\n import notify as m\nr=m.send(p["title"],p["body"])\nif r is False: sys.exit(1)\n';
  for (const directory of [...new Set(directories)]) {
    const file = path.resolve(directory, 'notify.py');
    if (fs.existsSync(file) && await notifyChild('python3', ['-c', pythonDriver, file], payload)) return true;
  }
  return notifyChild('python3', ['-c', pythonDriver], payload);
}

function escapeHtml(value) { return String(value).replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]); }
function renderCard(body) {
  const color = summary.failed ? '#f5222d' : '#52c41a';
  return `<div style="max-width:400px;margin:auto;font-family:sans-serif"><div style="background:${color};color:white;padding:15px;border-radius:12px 12px 0 0;font-weight:bold">${escapeHtml(TITLE)}</div><div style="padding:20px;border:1px solid #eee;white-space:pre-wrap">${escapeHtml(body)}</div></div>`;
}

async function sendNotifications(footer) {
  const body = [`${TITLE}：${summary.status}`, `账号总数 ${summary.accounts}，成功 ${summary.success}，失败 ${summary.failed}，预演 ${summary.skipped}`,
    ...results.map(r => `账号 ${r.account}：${r.status}；任务成功 ${r.success}，已完成 ${r.alreadyComplete}，跳过 ${r.skipped}，失败 ${r.failed}${r.reward ? `；获得 ${r.reward}，累计 ${r.traffic}` : ''}`), footer].join('\n');
  if (dry) { log('通知：断网预演，已生成脱敏摘要，跳过所有通知投递'); return 'dry-run'; }
  if (off(process.env.QINGLONG_NOTIFY)) { log('通知：全局开关已关闭'); return 'disabled'; }
  const outcomes = [];
  if (selectedForQinglong()) {
    let ok = false;
    try { ok = await qinglongNotify({ title: TITLE, body }); } catch { /* 保持业务结果 */ }
    outcomes.push(ok ? 'qinglong-sent' : 'qinglong-unavailable-or-failed');
    log(`青龙通知：${ok ? '✅ 已交付通知模块' : '⚠️ 通知工具不可用或投递失败，保留业务退出码'}`);
  } else log('青龙通知：未列入自动通知名单');
  if (process.env.PUSHPLUS_TOKEN) {
    try {
      const response = await request('https://www.pushplus.plus/send', 'POST', {
        token: process.env.PUSHPLUS_TOKEN, title: TITLE, content: renderCard(body), template: 'html'
      });
      if (response.code !== 200) throw fail('通知业务未确认');
      outcomes.push('pushplus-sent'); log('PushPlus 通知：✅ 已确认发送');
    } catch { outcomes.push('pushplus-failed'); log('PushPlus 通知：⚠️ 投递失败，保留业务退出码'); }
  }
  return outcomes.join(',') || 'not-selected';
}

let footer;

async function main() {
  const configStart = Date.now();
  parseAccounts();
  log(`========== ${TITLE} ==========`);
  log(`🚀 开始时间：${stamp()}；模式：${dry ? '断网预演' : '正式执行'}；账号数：${accounts.length}`);
  log(`阶段 1/3 配置检查完成，耗时 ${Date.now() - configStart} 毫秒：账号逐行独立处理，不输出邮箱、密码或接口原文`);
  if (!accounts.length) log('❌ 配置错误：请填写 AITPORT_ACCOUNTS，或单账号 USER_EMAIL 与 USER_PASSWORD');
  const accountsStart = Date.now();
  log('阶段 2/3 账号任务开始');
  for (let i = 0; i < accounts.length; i++) await runAccount(accounts[i], i + 1);
  log(`阶段 2/3 账号任务结束，耗时 ${Date.now() - accountsStart} 毫秒`);
  summary.success = results.filter(r => r.status === 'success').length;
  summary.failed = results.filter(r => r.failed > 0).length;
  summary.skipped = results.filter(r => r.status === 'dry-run').length;
  for (const r of results) for (const key of Object.keys(summary.tasks)) summary.tasks[key] += r[key];
  const bad = !accounts.length || summary.failed > 0;
  summary.status = !accounts.length || results.some(r => r.status === 'configuration-error') ? 'configuration-error' :
    summary.failed ? (summary.success ? 'partial-failure' : 'failure') : dry ? 'dry-run' : 'success';
  process.exitCode = bad ? 1 : 0;
  const notificationStart = Date.now();
  log('阶段 3/3 脱敏汇总与通知开始');
  ({text: footer} = await qinglongRandomText({dryRun: dry || !accounts.length, timeoutMs: 3000}));
  try { summary.notification = await sendNotifications(footer); }
  catch { summary.notification = 'failed'; log('⚠️ 通知异常，保留业务退出码'); }
  log(`阶段 3/3 脱敏汇总与通知结束，耗时 ${Date.now() - notificationStart} 毫秒`);
  summary.durationMs = Date.now() - started;
  summary.finishedAt = new Date().toISOString();
  log('----------------------------------------');
  log(`账号统计：总数 ${summary.accounts}，成功 ${summary.success}，失败 ${summary.failed}，预演 ${summary.skipped}`);
  log(`子任务统计：总数 ${summary.tasks.total}，成功 ${summary.tasks.success}，已完成 ${summary.tasks.alreadyComplete}，跳过 ${summary.tasks.skipped}，失败 ${summary.tasks.failed}`);
  log(`总耗时：${summary.durationMs} 毫秒；完成时间：${stamp()}；通知状态：${summary.notification}`);
  log(`最终状态：${summary.status}；退出码：${process.exitCode}`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify(summary));
  qinglongReadableLog(footer);
}

main().catch(async () => {
  process.exitCode = 1;
  summary.status = 'failure';
  log('❌ 任务运行异常，异常细节已隐藏');
  footer ??= (await qinglongRandomText({dryRun: true})).text;
  try { summary.notification = await sendNotifications(footer); } catch { summary.notification = 'failed'; }
  summary.durationMs = Date.now() - started;
  summary.finishedAt = new Date().toISOString();
  log(`完成时间：${stamp()}；最终状态：failure；退出码：1`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify(summary));
  qinglongReadableLog(footer);
});
