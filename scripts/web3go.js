#!/usr/bin/env node
// name: Web3Go每日签到
// cron: 48 8 * * *
/**
 * Web3Go / Reiki 每日签到 · 青龙独立维护版
 *
 * 上游：shuail0/web3go-chekin · src/web3go/web3go.js（类库）+ src/index.js（批量入口）
 * 仓库：https://github.com/shuail0/web3go-chekin
 * 分支：main
 * 提交：01afe7cb7a8d9718d6bd2cffa4ca6f79c73014f6
 * 授权：MIT（Copyright (c) 2024 shuail0）
 *
 * 功能盘点（主来源 web3go.js + 入口 index.js）：
 * - 使用钱包私钥本地 SIWE 签名，调用 reiki.web3go.xyz：
 *   POST /api/account/web3/web3_nonce → POST /api/account/web3/web3_challenge 登录
 * - PUT /api/checkin?day=YYYY-MM-DD 每日签到
 * - GET /api/profile 查询资料（金叶子等非敏感字段，用于核对身份）
 * - 类库另含 mintPass（BSC 合约 safeMint，消耗 Gas）；入口未调用，维护版默认关闭且不自动铸造
 * - 上游硬编码本机 CSV 私钥路径、本机代理、Ankr RPC、成功/失败 CSV 追加写入 → 全部移除
 * - 上游依赖 axios / random-useragent / https-proxy-agent / papaparse / 本地 ABI 文件
 *   → 维护版自实现 HTTPS，签名依赖可公开安装的 ethers；代理可选
 * - maintainedFeatureCoverage 为空，无已发布同产品重复覆盖
 *
 * WEB3GO_PRIVATE_KEY（必填）：每行一个钱包私钥。可选「地址|私钥」，只在首个 | 处拆分，
 * 若提供地址将与私钥推导地址核对。私钥可带或不带 0x。不使用 & 或 @ 分隔账号。
 * 获取方式：在 https://reiki.web3go.xyz 使用的以太坊钱包私钥（本人保管）。
 * 勿将私钥写入公开仓库或日志。
 * 兼容别名：WEB3GO_PRIVATE_KEYS、WEB3GO_WALLETS（仅当规范变量为空时读取）。
 * WEB3GO_PROXY：可选 HTTP(S) 代理 URL；设置时需已安装 https-proxy-agent。
 * WEB3GO_DRY_RUN=1：完全断网预演，只校验私钥格式并模拟流程与通知摘要（不投递）。
 * WEB3GO_TIMEOUT_MS：单次 HTTP 超时毫秒，默认 15000（1000–120000）。
 * WEB3GO_ENABLE_MINT：默认关闭。设为 1 时才允许铸造 Pass（高副作用、耗 Gas），本维护版仍拒绝执行铸造，
 *   避免默认可变链上状态；日常签到不需要铸造。
 * QINGLONG_NOTIFY / QINGLONG_NOTIFY_SCRIPTS / QINGLONG_NOTIFY_DIR：青龙通知策略。
 *
 * MIT License
 *
 * Copyright (c) 2024 shuail0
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
  const title = "Web3Go每日签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["WEB3GO_DRY_RUN"] || ''));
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
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const { URL } = require('node:url');
const { execFile } = require('node:child_process');

const TITLE = 'Web3Go每日签到';
const CATALOG_ID = 'be421593e7049fc0';
const CREDENTIAL_ENV = 'WEB3GO_PRIVATE_KEY';
const CREDENTIAL_ALIASES = ['WEB3GO_PRIVATE_KEYS', 'WEB3GO_WALLETS'];
const DRY_RUN_ENV = 'WEB3GO_DRY_RUN';
const BASE_URL = 'https://reiki.web3go.xyz';
const DEFAULT_TIMEOUT_MS = 15000;
const MAX_RESPONSE_BYTES = 512 * 1024;
const ACCOUNT_GAP_MS = 1500;
const USER_AGENT =
  'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Qinglong-Web3Go-CheckIn/1.0';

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
    if (secret && secret.length >= 6) text = text.split(secret).join('[已隐藏]');
  }
  text = text.replace(/\b0x[a-fA-F0-9]{64}\b/g, '0x[已隐藏]');
  text = text.replace(/\b[a-fA-F0-9]{64}\b/g, '[已隐藏]');
  text = text.replace(/Bearer\s+[A-Za-z0-9._~+/=-]+/gi, 'Bearer [已隐藏]');
  text = text.replace(/\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9._~+/=-]+/g, '[已隐藏]');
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
  const value = Number.parseInt(process.env.WEB3GO_TIMEOUT_MS || '', 10);
  return Number.isFinite(value) && value >= 1000 && value <= 120000
    ? value
    : DEFAULT_TIMEOUT_MS;
}

function proxyUrl() {
  return String(process.env.WEB3GO_PROXY || '').trim();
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
    'scripts/web3go_checkin.js',
    'web3go_checkin.js',
    'web3go.js',
    'web3go',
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

function loadEthers() {
  try {
    return require('ethers');
  } catch {
    throw new Error('ethers-missing');
  }
}

function normalizePrivateKey(raw) {
  let key = String(raw || '').trim();
  if (!key) return '';
  if (!key.startsWith('0x') && !key.startsWith('0X')) key = '0x' + key;
  return key;
}

function isValidPrivateKeyFormat(key) {
  return /^0x[a-fA-F0-9]{64}$/.test(key);
}

function shortAddress(address) {
  const value = String(address || '');
  if (!/^0x[a-fA-F0-9]{40}$/i.test(value)) return value;
  return `${value.slice(0, 6)}…${value.slice(-4)}`;
}

function readCredentialRaw() {
  const primary = process.env[CREDENTIAL_ENV];
  if (primary != null && String(primary).trim() !== '') return String(primary);
  for (const alias of CREDENTIAL_ALIASES) {
    const value = process.env[alias];
    if (value != null && String(value).trim() !== '') return String(value);
  }
  return '';
}

function parseAccounts(raw) {
  const lines = String(raw || '')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line && !line.startsWith('#'));
  return lines.map((line, index) => {
    remember(line);
    let expectedAddress = '';
    let credential = line;
    const pipe = line.indexOf('|');
    if (pipe > 0) {
      const left = line.slice(0, pipe).trim();
      const right = line.slice(pipe + 1).trim();
      if (/^0x[a-fA-F0-9]{40}$/i.test(left)) {
        expectedAddress = left;
        credential = right;
      }
    }
    const privateKey = normalizePrivateKey(credential);
    remember(privateKey);
    remember(privateKey.replace(/^0x/i, ''));
    const formatOk = isValidPrivateKeyFormat(privateKey);
    let address = '';
    let addressMismatch = false;
    let deriveError = '';
    if (formatOk) {
      try {
        const { Wallet } = loadEthers();
        address = new Wallet(privateKey).address;
        if (expectedAddress && expectedAddress.toLowerCase() !== address.toLowerCase()) {
          addressMismatch = true;
        }
      } catch (err) {
        if (err && err.message === 'ethers-missing') {
          address = expectedAddress || '';
        } else {
          deriveError = 'invalid-private-key';
        }
      }
    }
    return {
      index: index + 1,
      privateKey,
      address,
      expectedAddress,
      addressMismatch,
      deriveError,
      formatOk,
      valid: formatOk && !addressMismatch && !deriveError,
    };
  });
}

function createProxyAgent(targetUrl) {
  const proxy = proxyUrl();
  if (!proxy) return null;
  let ProxyAgent;
  try {
    ({ HttpsProxyAgent: ProxyAgent } = require('https-proxy-agent'));
  } catch {
    throw new Error('proxy-agent-missing');
  }
  return new ProxyAgent(proxy);
}

function baseHeaders() {
  return {
    Accept: 'application/json, text/plain, */*',
    'Accept-Language': 'en-US,en;q=0.9',
    Origin: BASE_URL,
    Referer: `${BASE_URL}/taskboard`,
    'User-Agent': USER_AGENT,
  };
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
    if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') return fail('invalid-url');
    const remaining = deadline - Date.now();
    if (remaining <= 0) return fail('timeout');
    const lib = parsed.protocol === 'https:' ? https : http;
    const payload = body == null ? null : Buffer.from(String(body), 'utf8');
    const reqHeaders = { ...headers };
    if (payload) {
      reqHeaders['Content-Length'] = String(payload.length);
      if (!reqHeaders['Content-Type'] && !reqHeaders['content-type']) {
        reqHeaders['Content-Type'] = 'application/json';
      }
    }
    let agent = null;
    try {
      agent = createProxyAgent(urlString);
    } catch (err) {
      return fail(err && err.message ? String(err.message) : 'proxy-agent-missing');
    }
    const options = {
      protocol: parsed.protocol,
      hostname: parsed.hostname,
      port: parsed.port || (parsed.protocol === 'https:' ? 443 : 80),
      path: parsed.pathname + parsed.search,
      method,
      headers: reqHeaders,
      timeout: remaining,
    };
    if (agent) options.agent = agent;
    const req = lib.request(options, (res) => {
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

function parseJsonBody(text, label) {
  try {
    return JSON.parse(text);
  } catch {
    throw new Error(`${label}-non-json`);
  }
}

function randomSignNonce(length = 17) {
  const alphabet = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz';
  let out = '';
  for (let i = 0; i < length; i++) {
    out += alphabet.charAt(Math.floor(Math.random() * alphabet.length));
  }
  return out;
}

function buildSiweMessage(address, serverNonce, signNonce, issuedAt) {
  return (
    `reiki.web3go.xyz wants you to sign in with your Ethereum account:\n` +
    `${address}\n\n` +
    `Welcome to Web3Go! Click to sign in and accept the Web3Go Terms of Service. ` +
    `This request will not trigger any blockchain transaction or cost any gas fees. ` +
    `Your authentication status will reset after 7 days. Wallet address: ${address} Nonce: ${serverNonce}\n\n` +
    `URI: https://reiki.web3go.xyz\n` +
    `Version: 1\n` +
    `Chain ID: 56\n` +
    `Nonce: ${signNonce}\n` +
    `Issued At: ${issuedAt}`
  );
}

function pickIdentity(profile) {
  if (!profile || typeof profile !== 'object') return '';
  const candidates = [profile];
  if (profile.data && typeof profile.data === 'object') candidates.push(profile.data);
  if (profile.user && typeof profile.user === 'object') candidates.push(profile.user);
  if (profile.account && typeof profile.account === 'object') candidates.push(profile.account);
  for (const obj of candidates) {
    for (const key of [
      'nickname',
      'nickName',
      'username',
      'userName',
      'displayName',
      'name',
      'uid',
      'userId',
      'id',
    ]) {
      if (obj[key] !== undefined && obj[key] !== null && String(obj[key]).trim()) {
        const value = String(obj[key]).trim();
        if (value.length > 64) continue;
        if (/^[A-Za-z0-9._~+/=-]{40,}$/.test(value) && !/^\d+$/.test(value)) continue;
        if (/^0x[a-fA-F0-9]{40}$/.test(value)) continue;
        return value;
      }
    }
  }
  return '';
}

function summarizeProfile(profile) {
  if (!profile || typeof profile !== 'object') return '';
  const data =
    profile.data && typeof profile.data === 'object' && !Array.isArray(profile.data)
      ? profile.data
      : profile;
  const parts = [];
  for (const [label, key] of [
    ['金叶子', 'goldenLeaf'],
    ['金叶子', 'goldLeaf'],
    ['金叶子', 'leaf'],
    ['积分', 'point'],
    ['积分', 'points'],
    ['积分', 'score'],
    ['等级', 'level'],
  ]) {
    if (data[key] !== undefined && data[key] !== null && String(data[key]).trim() !== '') {
      const text = sanitizeDisplayText(data[key]);
      if (text && !parts.some((p) => p.includes(text))) parts.push(`${label} ${text}`);
    }
  }
  return parts.join('；');
}

function isAlreadyCheckedMessage(text) {
  const msg = String(text || '');
  if (!msg) return false;
  return /already\s*checked|already\s*check[\s-]*in|already\s*signed|今日已签|已经签到|已签到|重复签到/i.test(
    msg
  );
}

function isSuccessMessage(text) {
  const msg = String(text || '');
  if (!msg) return false;
  if (isAlreadyCheckedMessage(msg)) return false;
  if (/fail|error|invalid|denied|拒绝|失败|错误/i.test(msg)) return false;
  return /success|successful|check[\s-]*in|congrats|签到成功|打卡成功|成功/i.test(msg);
}

function classifyCheckIn(statusCode, payload, rawText) {
  if (statusCode === 401 || statusCode === 403) {
    return { ok: false, state: 'failure', message: `登录态失效（HTTP ${statusCode}）` };
  }
  if (!(statusCode >= 200 && statusCode < 300)) {
    return { ok: false, state: 'failure', message: `签到请求失败（HTTP ${statusCode}）` };
  }
  const msg = sanitizeDisplayText(
    (payload && (payload.msg || payload.message || payload.error || payload.detail)) || rawText || ''
  );
  if (isAlreadyCheckedMessage(msg)) {
    return { ok: true, state: 'alreadyComplete', message: msg || '今日已签到' };
  }
  if (payload === true || payload === 'ok' || payload === 'OK') {
    return { ok: true, state: 'success', message: '签到成功' };
  }
  if (payload && typeof payload === 'object') {
    const code = payload.code ?? payload.status ?? payload.statusCode;
    if (
      code === 0 ||
      code === '0' ||
      code === 200 ||
      code === '200' ||
      code === 'ok' ||
      code === 'OK' ||
      code === true
    ) {
      return { ok: true, state: 'success', message: msg || '签到成功' };
    }
    const flag = payload.success ?? payload.ok ?? payload.result;
    if (flag === false || flag === 'false' || flag === 0) {
      return { ok: false, state: 'failure', message: msg || '签到失败' };
    }
    if (flag === true || flag === 'true' || flag === 1 || flag === '1') {
      return { ok: true, state: 'success', message: msg || '签到成功' };
    }
    if (msg && /fail|error|invalid|denied|拒绝|失败|错误/i.test(msg)) {
      return { ok: false, state: 'failure', message: msg };
    }
    if (isSuccessMessage(msg)) {
      return { ok: true, state: 'success', message: msg };
    }
    // 上游仅打印响应；HTTP 2xx 且无明确失败字段时视为签到已接受
    return { ok: true, state: 'success', message: msg || '签到请求已接受' };
  }
  if (!String(rawText || '').trim()) {
    return { ok: true, state: 'success', message: '签到请求已接受（空响应）' };
  }
  if (isAlreadyCheckedMessage(rawText)) {
    return { ok: true, state: 'alreadyComplete', message: sanitizeDisplayText(rawText) };
  }
  if (isSuccessMessage(rawText)) {
    return { ok: true, state: 'success', message: sanitizeDisplayText(rawText) || '签到成功' };
  }
  return { ok: false, state: 'failure', message: '签到接口返回了无法识别的业务响应' };
}

async function loginWithWallet(privateKey, address) {
  const nonceUrl = `${BASE_URL}/api/account/web3/web3_nonce`;
  const nonceRes = await httpRequest(nonceUrl, {
    method: 'POST',
    headers: { ...baseHeaders(), 'Content-Type': 'application/json' },
    body: JSON.stringify({ address }),
  });
  log(`nonce 响应状态码：${nonceRes.statusCode}；长度：${nonceRes.text.length} 字节`);
  if (!(nonceRes.statusCode >= 200 && nonceRes.statusCode < 300)) {
    throw new Error('nonce-http');
  }
  const nonceBody = parseJsonBody(nonceRes.text, 'nonce');
  const serverNonce = nonceBody && nonceBody.nonce;
  if (!serverNonce) throw new Error('nonce-missing');

  const signNonce = randomSignNonce(17);
  const issuedAt = new Date().toISOString();
  const msg = buildSiweMessage(address, serverNonce, signNonce, issuedAt);
  const { Wallet } = loadEthers();
  const wallet = new Wallet(privateKey);
  const signature = await wallet.signMessage(msg);
  remember(signature);

  const challengeUrl = `${BASE_URL}/api/account/web3/web3_challenge`;
  const challengePayload = {
    address,
    nonce: serverNonce,
    challenge: JSON.stringify({ msg }),
    signature,
  };
  const challengeRes = await httpRequest(challengeUrl, {
    method: 'POST',
    headers: { ...baseHeaders(), 'Content-Type': 'application/json' },
    body: JSON.stringify(challengePayload),
  });
  log(`challenge 响应状态码：${challengeRes.statusCode}；长度：${challengeRes.text.length} 字节`);
  if (!(challengeRes.statusCode >= 200 && challengeRes.statusCode < 300)) {
    throw new Error('challenge-http');
  }
  const challengeBody = parseJsonBody(challengeRes.text, 'challenge');
  const token =
    (challengeBody &&
      challengeBody.extra &&
      (challengeBody.extra.token || challengeBody.extra.accessToken)) ||
    (challengeBody && challengeBody.token) ||
    (challengeBody && challengeBody.data && challengeBody.data.token);
  if (!token) throw new Error('token-missing');
  remember(String(token));
  return String(token);
}

async function fetchProfile(token) {
  const response = await httpRequest(`${BASE_URL}/api/profile`, {
    method: 'GET',
    headers: {
      ...baseHeaders(),
      Authorization: `Bearer ${token}`,
    },
  });
  log(`profile 响应状态码：${response.statusCode}；长度：${response.text.length} 字节`);
  if (!(response.statusCode >= 200 && response.statusCode < 300)) {
    return null;
  }
  try {
    return parseJsonBody(response.text, 'profile');
  } catch {
    return null;
  }
}

async function claimCheckIn(token) {
  const day = new Date().toISOString().split('T')[0];
  const url = `${BASE_URL}/api/checkin?day=${encodeURIComponent(day)}`;
  const response = await httpRequest(url, {
    method: 'PUT',
    headers: {
      ...baseHeaders(),
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: '{}',
  });
  log(`checkin 响应状态码：${response.statusCode}；长度：${response.text.length} 字节`);
  let payload = null;
  try {
    payload = parseJsonBody(response.text, 'checkin');
  } catch {
    payload = null;
  }
  return classifyCheckIn(response.statusCode, payload, response.text);
}

async function processAccount(account) {
  const stages = {
    total: 0,
    success: 0,
    alreadyComplete: 0,
    skipped: 0,
    failure: 0,
  };
  const mark = (key) => {
    stages.total += 1;
    stages[key] += 1;
  };

  if (!account.address) {
    const { Wallet } = loadEthers();
    account.address = new Wallet(account.privateKey).address;
  }

  log(`账号 ${account.index} | 子阶段 1/3：钱包登录`);
  const stage1 = Date.now();
  log(`账号 ${account.index} 钱包地址：${account.address}`);
  const token = await loginWithWallet(account.privateKey, account.address);
  log(`✅ 登录成功 | 耗时 ${Date.now() - stage1}ms`);
  mark('success');

  log(`账号 ${account.index} | 子阶段 2/3：资料查询`);
  const stage2 = Date.now();
  let identity = '';
  try {
    const profile = await fetchProfile(token);
    identity = pickIdentity(profile);
    const summary = summarizeProfile(profile);
    if (identity) log(`账号 ${account.index} 官方身份：${sanitizeDisplayText(identity)}`);
    if (summary) log(`账号 ${account.index} 资料摘要：${redact(summary)}`);
    log(`✅ 资料查询完成 | 耗时 ${Date.now() - stage2}ms`);
    mark('success');
  } catch {
    log(`⚠️ 资料查询失败（不阻断签到） | 耗时 ${Date.now() - stage2}ms`);
    mark('skipped');
  }

  log(`账号 ${account.index} | 子阶段 3/3：每日签到`);
  const stage3 = Date.now();
  const result = await claimCheckIn(token);
  if (result.ok && result.state === 'success') {
    log(`✅ ${redact(result.message)} | 耗时 ${Date.now() - stage3}ms`);
    mark('success');
    return { ok: true, alreadyComplete: false, stages, identity };
  }
  if (result.ok && result.state === 'alreadyComplete') {
    log(`☑️ ${redact(result.message)} | 耗时 ${Date.now() - stage3}ms`);
    mark('alreadyComplete');
    return { ok: true, alreadyComplete: true, stages, identity };
  }
  log(`❌ ${redact(result.message)} | 耗时 ${Date.now() - stage3}ms`);
  mark('failure');
  return { ok: false, stages, identity, reason: result.message };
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
    delete env.WEB3GO_PROXY;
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
    delete env.WEB3GO_PROXY;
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
    'ethers-missing': '缺少依赖 ethers（请 npm 安装 ethers@6）',
    'proxy-agent-missing': '已设置 WEB3GO_PROXY 但缺少 https-proxy-agent',
    'nonce-non-json': 'nonce 接口返回非 JSON',
    'challenge-non-json': 'challenge 接口返回非 JSON',
    'checkin-non-json': '签到接口返回非 JSON',
    'nonce-http': '获取 nonce 失败',
    'nonce-missing': 'nonce 缺失',
    'challenge-http': '钱包登录 challenge 失败',
    'token-missing': '登录未返回 token',
    'invalid-private-key': '私钥无效',
  };
  if (map[code]) return map[code];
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
  qinglongReadableLog('========================================');

  log('阶段 1/3：配置检查');
  const configStarted = Date.now();
  let configurationError = false;

  if (enabled(process.env.WEB3GO_ENABLE_MINT)) {
    log('⚠️ WEB3GO_ENABLE_MINT 已设置，但维护版拒绝自动铸造 Pass（耗 Gas）；仅执行每日签到');
  }

  if (!accounts.length) {
    configurationError = true;
    log(
      `❌ 配置错误：缺少 ${CREDENTIAL_ENV}（或兼容别名 ${CREDENTIAL_ALIASES.join(' / ')}）的非空账号行`
    );
  } else {
    for (const account of accounts) {
      if (!account.formatOk) {
        configurationError = true;
        log(
          `❌ 配置错误：账号 ${account.index} 私钥格式无效；需 64 位十六进制（可选 0x），勿使用示例占位`
        );
      } else if (account.addressMismatch) {
        configurationError = true;
        log(
          `❌ 配置错误：账号 ${account.index} 行内地址与私钥推导地址不一致（${shortAddress(
            account.expectedAddress
          )}）`
        );
      } else if (account.deriveError) {
        configurationError = true;
        log(`❌ 配置错误：账号 ${account.index} ${reasonText(account.deriveError)}`);
      } else if (!dryRun) {
        try {
          loadEthers();
        } catch {
          configurationError = true;
          log(`❌ 配置错误：${reasonText('ethers-missing')}`);
          break;
        }
        if (proxyUrl()) {
          try {
            createProxyAgent(BASE_URL);
          } catch (err) {
            configurationError = true;
            log(`❌ 配置错误：${reasonText(err && err.message)}`);
            break;
          }
        }
      }
    }
  }
  log(
    `阶段 1 完成：${configurationError ? '❌ 配置未通过' : '✅ 账号行已读取'} | 耗时 ${
      Date.now() - configStarted
    }ms`
  );

  if (!configurationError) {
    log('阶段 2/3：账号签到');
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
            `⏭️ DRY_RUN_OK：私钥格式通过${
              account.address ? `；推导地址 ${account.address}` : ''
            }；未请求网络，未验证真实业务`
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
          log(
            `账号 ${account.index} 统计：总任务 ${result.stages.total} | 成功 ${result.stages.success} | 已完成 ${result.stages.alreadyComplete} | 跳过 ${result.stages.skipped} | 失败 ${result.stages.failure} | 耗时 ${Date.now() - began}ms`
          );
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
  normalizePrivateKey,
  isValidPrivateKeyFormat,
  classifyCheckIn,
  buildSiweMessage,
  CREDENTIAL_ENV,
  DRY_RUN_ENV,
};
