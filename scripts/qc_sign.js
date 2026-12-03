// name: 青瓷签到与会话保活
// cron: 53 * * * *
/*
 * name: 青瓷签到与会话保活
 * cron: 25 * * * *
 * 来源: justin0406/qc-checkin / scripts/qc_sign.js
 * 原始版本: 3ebc1cc03e91f21fcf526f31e43bd587b8dcdb67，许可证 MIT。
 * 本次核对: 4285a04741052bba65405fc4e6111dda92a130c0 的 scripts/qc_sign.js 与 tests/harness.js。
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
 *
 * Node.js >=18，无第三方业务依赖。每小时运行，超过约两小时未保活可能需要重抓。
 * 在微信打开已绑定角色的官方活动页面，抓取 api.qingcigame.com 请求 Cookie
 * （必须含 PHPSESSID）及 URL 的 app_id、page_id；通行证账号密码不能替代微信会话。
 * QC_ACCOUNTS: 每个非空行一个账号，可直接填完整 Cookie；或 app_id,page_id|完整Cookie。
 * 只拆分第一个 |，Cookie 内的 =、&、@、| 均原样保留，不用这些符号分隔账号。
 * 未指定游戏时 QC_APP_ID=39、QC_PAGE_ID=1；旧 qc_ck、qc_app=app_id|page_id 可兼容。
 * QC_ARGUMENT=app_id=58&page_id=8 覆盖游戏（对应上游 argument）；按账号前缀次优先。
 * 常见 app_id: 39 最强蜗牛、33 提灯与地下城、35 时光旅行社、58/69 仙剑、74 魔卡少女樱。
 * QC_ALLOW_BIND=1 才允许按官方 /game/my 中已有角色资料绑定；默认不修改绑定。
 * QC_DRY_RUN=1: 完全离线，不读写会话缓存、不加载通知模块，展示通知预览。
 * 缓存为本文件同目录 .qc-session-state.json（0600），可用 QC_STATE_FILE 设置绝对路径。
 * 缓存关联原始凭据摘要，更新环境 Cookie 后旧缓存自动失效；请保护缓存，勿上传仓库。
 * 每次从服务端验证签到状态；不以本地完成标记冒充成功。
 * QINGLONG_NOTIFY=auto|1|0；auto 默认选中本任务；QINGLONG_NOTIFY_SCRIPTS 可替换选择清单。
 * 通知优先使用 QLAPI.systemNotify，其不可用时查找 sendNotify.js / notify.py。
 * 每轮仅汇总一次，通知失败不影响业务退出码。
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "青瓷签到与会话保活";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["QC_ACCOUNTS"] || '') && /^(?:1|true|yes|on)$/i.test(process.env["QC_DRY_RUN"] || ''));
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
const { spawn } = require('child_process');
const E = process.env;
const DRY = E.QC_DRY_RUN === '1';
const TITLE = '青瓷签到与会话保活';
const BASE = 'https://api.qingcigame.com';
const UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.49(0x18003128) NetType/WIFI Language/zh_CN';
const stateFile = E.QC_STATE_FILE || path.join(__dirname, '.qc-session-state.json');
const started = Date.now();
// qinglong-notification-tasks: 会话保活,签到查询,签到提交,角色绑定,签到复查
const TASKS = ['会话保活', '签到查询', '签到提交', '角色绑定', '签到复查'];
const newCounts = () => ({ total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 });
const summary = {
  task: TITLE, mode: DRY ? 'dry-run' : 'live', accounts: 0,
  success: 0, failed: 0, alreadyComplete: 0, tasks: newCounts(), results: [], dryRunAccounts: 0,
  task_details: Object.fromEntries(TASKS.map(name => [name, { success: 0, already_complete: 0, skipped: 0, failed: 0 }])),
};
let state = {};
const stamp = () => new Date().toTimeString().slice(0, 8);
const log = s => qinglongReadableLog(`[${stamp()}] ${s}`);
class TaskError extends Error {
  constructor(message, retryable = false) {
    super(message);
    this.retryable = retryable;
  }
}
function fail(message, retryable) { throw new TaskError(message, retryable); }
const safeError = err => err instanceof TaskError ? err.message : '账号执行失败（详细异常已隐藏）';
function cookieMap(cookie) {
  const map = new Map();
  for (const part of cookie.split(';')) {
    const i = part.indexOf('=');
    if (i > 0) map.set(part.slice(0, i).trim(), part.slice(i + 1).trim());
  }
  return map;
}
function refreshCookie(cookie, headers) {
  const values = headers['set-cookie'];
  if (!values) return cookie;
  const map = cookieMap(cookie);
  let changed = false;
  for (const item of (Array.isArray(values) ? values : [values])) {
    // 把合并响应头拆成 Cookie，保留 Expires 日期中的逗号。
    for (const seg of String(item).split(/,\s*(?=[A-Za-z0-9_.%-]+\s*=)/)) {
      const match = /^\s*([A-Za-z0-9_.%-]+)\s*=\s*([^;]*)/.exec(seg);
      if (!match) continue;
      const [, name, value] = match;
      const next = value.trim();
      if ((name === 'PHPSESSID' && !next) || map.get(name) === next) continue;
      map.set(name, next);
      changed = true;
    }
  }
  return changed ? [...map].map(([k, v]) => `${k}=${v}`).join('; ') : cookie;
}
function loadState() {
  if (!path.isAbsolute(stateFile)) fail('会话缓存路径必须为绝对路径');
  if (DRY) return;
  let file;
  try {
    file = fs.openSync(stateFile, fs.constants.O_RDONLY | fs.constants.O_NOFOLLOW | fs.constants.O_NONBLOCK);
    const st = fs.fstatSync(file);
    if (!st.isFile() || (st.mode & 0o077) || (typeof process.getuid === 'function' && st.uid !== process.getuid())) {
      fail('会话缓存必须为仅本人可读写的普通文件');
    }
    const parsed = JSON.parse(fs.readFileSync(file, 'utf8'));
    if (!parsed || Array.isArray(parsed) || typeof parsed !== 'object') fail('缓存格式错误');
    state = parsed;
  } catch (err) {
    if (err.code !== 'ENOENT') fail('会话缓存读取失败，请检查权限或移除旧缓存后重新抓取');
  } finally {
    if (file !== undefined) fs.closeSync(file);
  }
}
function saveCookie(account) {
  state[account.key] = { cookie: account.cookie };
  const tmp = `${stateFile}.${process.pid}.${crypto.randomBytes(6).toString('hex')}.tmp`;
  try {
    fs.writeFileSync(tmp, JSON.stringify(state), { mode: 0o600, flag: 'wx' });
    fs.renameSync(tmp, stateFile);
  } catch (_) {
    try { fs.unlinkSync(tmp); } catch (_) {}
    fail('续期会话保存失败，请检查缓存目录权限');
  }
}
function parseAccount(line) {
  let app = E.QC_APP_ID || '39', page = E.QC_PAGE_ID || '1';
  if (E.qc_app) [app, page] = E.qc_app.split('|');
  let cookie = line;
  const i = line.indexOf('|');
  if (i >= 0 && /^\d+,\d+$/.test(line.slice(0, i))) {
    [app, page] = line.slice(0, i).split(','); cookie = line.slice(i + 1).trim();
  }
  const args = new URLSearchParams(E.QC_ARGUMENT || '');
  app = args.get('app_id') || app; page = args.get('page_id') || page;
  if (!/^\d+$/.test(app) || !/^\d+$/.test(page)) fail('游戏参数必须是数字');
  if (/[\r\n\x00-\x1f\x7f]/.test(cookie) || !cookieMap(cookie).get('PHPSESSID')) fail('Cookie 格式错误或缺少 PHPSESSID，请重新从微信活动页获取');
  const key = crypto.createHash('sha256').update(`${app}\n${page}\n${cookie}`).digest('hex');
  const secrets = new Set(cookieMap(cookie).values());
  const saved = state[key];
  if (!DRY && saved && typeof saved.cookie === 'string' && !/[\r\n\x00-\x1f\x7f]/.test(saved.cookie) && cookieMap(saved.cookie).get('PHPSESSID')) cookie = saved.cookie;
  for (const value of cookieMap(cookie).values()) secrets.add(value);
  return { app, page, cookie, key, secrets };
}
function request(account, method, endpoint, body) {
  if (DRY) return Promise.reject(new TaskError('离线模式禁止请求'));
  return new Promise((resolve, reject) => {
    let finished = false;
    const done = (err, data) => { if (finished) return; finished = true; clearTimeout(timer); err ? reject(err) : resolve(data); };
    const payload = body ? JSON.stringify(body) : null;
    const headers = {
      'User-Agent': UA, Accept: 'application/json, text/javascript, */*; q=0.01',
      'X-Requested-With': 'XMLHttpRequest', Origin: 'https://h5.qingcigame.com',
      Referer: `https://h5.qingcigame.com/package/template/enter1h15sds6myo?app_id=${account.app}`,
      Cookie: account.cookie,
    };
    if (payload) { headers['Content-Type'] = 'application/json'; headers['Content-Length'] = Buffer.byteLength(payload); }
    const timer = setTimeout(() => { done(new TaskError('请求超时', true)); req?.destroy(); }, 15000);
    let req;
    try {
      req = https.request(BASE + endpoint, { method, headers }, res => {
        if (res.statusCode !== 200) {
          const err = isAuthCode(res.statusCode) ? sessionExpired() : new TaskError(
            `HTTP ${res.statusCode} 请求失败`, res.statusCode >= 500 || res.statusCode === 429 || res.statusCode === 408,
          );
          done(err);
          res.destroy();
          return;
        }
        let size = 0; const chunks = [];
        res.on('data', chunk => {
          size += chunk.length;
          if (size > 1048576) { done(new TaskError('响应过大')); res.destroy(); } else chunks.push(chunk);
        });
        res.on('error', () => done(new TaskError('响应读取失败', true)));
        res.on('end', () => {
          if (finished) return;
          let json;
          try { json = JSON.parse(Buffer.concat(chunks).toString('utf8')); } catch (_) { return done(new TaskError('响应不是有效 JSON', true)); }
          if (!json || typeof json !== 'object' || Array.isArray(json)) return done(new TaskError('响应结构异常', true));
          try {
            if (!isAuthFailure(json) && (json.code === 200 || !endpoint.startsWith('/game/my?'))) {
              const updated = refreshCookie(account.cookie, res.headers);
              if (updated !== account.cookie) {
                account.cookie = updated;
                for (const value of cookieMap(updated).values()) account.secrets.add(value);
                saveCookie(account);
              }
            }
          } catch (_) { return done(new TaskError('续期会话保存失败，请检查缓存目录权限')); }
          done(null, json);
        });
      });
      req.on('error', () => done(new TaskError('网络连接失败', true)));
      if (payload) req.write(payload);
      req.end();
    } catch (_) { done(new TaskError('请求配置无效')); }
  });
}
const isAuthCode = code => [401, 403, '401', '403'].includes(code);
function isAuthFailure(json) {
  return json.code !== 200 && (isAuthCode(json.code) ||
    (typeof json.message === 'string' && /(?:未登录|(?:先|重新)登录|登录(?:失效|超时|过期)|会话(?:失效|超时|过期)|鉴权失败|授权失败|unauthenticated|unauthorized)/i.test(json.message)));
}
function needsRoleBinding(json) {
  if (json.code === 200 || isAuthFailure(json) || typeof json.message !== 'string') return false;
  const message = json.message.trim();
  if (/(?:无需|不需要|不必)绑定角色/.test(message)) return false;
  return message === '绑定角色' || /(?:请(?:先)?|需要|需先|必须|尚未|还未|未完成|未|没有)绑定角色|绑定角色(?:之后|后|才能)/.test(message);
}
const sessionExpired = () => new TaskError('会话已失效，请在微信打开官方活动页并重新获取 Cookie');
function business(json, label) {
  if (isAuthFailure(json)) throw sessionExpired();
  if (json.code !== 200) fail(`${label}业务未成功，请检查游戏参数或稍后重试`,
    json.code === 429 || (Number.isInteger(json.code) && json.code >= 500 && json.code < 600));
  return json.data;
}
function getStatus(account, user) {
  const query = new URLSearchParams({ game_id: String(user.game_id || account.app), role_id: String(user.role_id || ''), app_id: account.app });
  return request(account, 'GET', '/game/sign/list?' + query).then(j => {
    const data = business(j, '签到查询');
    return { signed: signedValue(data?.is_get), sign_total: data?.sign_total };
  });
}
function signedValue(value) {
  const normalized = typeof value === 'string' ? value.toLowerCase() : value;
  if ([true, 1, '1', 'true'].includes(normalized)) return true;
  if ([false, 0, '0', 'false'].includes(normalized)) return false;
  fail('签到状态字段异常，无法确认结果', true);
}
function signTotal(data) {
  const value = data.sign_total;
  if ((typeof value === 'number' || typeof value === 'string') && /^\d{1,9}$/.test(String(value))) return Number(value);
  return null;
}
const daysText = days => days === null ? '' : `，累计签到 ${days} 天`;
// 按原样显示安全的官方身份字段；包含敏感内容时尝试下一个身份字段。
function identity(user, account) {
  const secrets = [...account.secrets, user.token, user.access_token, user.session, user.session_id, user.sessionId,
    user.phone, user.phone_number, user.mobile, user.mobile_phone, user.device_id, user.deviceId];
  for (const value of [user.nickname, user.username, user.display_name, user.role_name, user.public_uid, user.uid, user.user_id]) {
    if (typeof value !== 'string' && typeof value !== 'number') continue;
    const text = String(value);
    if (!text.trim() || /[\x00-\x1f\x7f-\x9f\u2028\u2029]|(?:^|\D)1[3-9]\d{9}(?!\d)|(?:Cookie|Token|PHPSESSID|设备标识)\s*[:=]/i.test(text)) continue;
    if (secrets.some(secret => (typeof secret === 'string' || typeof secret === 'number') && String(secret) &&
      (text === String(secret) || (String(secret).length >= 8 && text.includes(String(secret)))))) continue;
    return text;
  }
  return '';
}
async function runAccount(line, index, configError) {
  const start = Date.now();
  const counts = newCounts();
  const outcomes = {};
  let stageNumber = 0;
  const count = (name, outcome) => {
    counts.total++;
    counts[outcome === 'already_complete' ? 'alreadyComplete' : outcome]++;
    if (Object.hasOwn(summary.task_details, name)) outcomes[name] = outcome;
  };
  async function stage(name, action) {
    const t = Date.now();
    const n = ++stageNumber;
    log(`账号 ${index} · 阶段 ${n} ${name} 开始`);
    try {
      const result = await action();
      count(name, 'success');
      log(`✅ 账号 ${index} · 阶段 ${n} ${name} 完成，耗时 ${Date.now() - t}ms`);
      return result;
    } catch (err) {
      count(name, 'failed');
      log(`❌ 账号 ${index} · 阶段 ${n} ${name} 失败，耗时 ${Date.now() - t}ms。${safeError(err)}`);
      throw err;
    }
  }
  function omitted(name, outcome, detail) {
    count(name, outcome);
    const icon = outcome === 'already_complete' ? '☑️' : '⏭️';
    log(`${icon} 账号 ${index} · 阶段 ${++stageNumber} ${name}，${detail}，耗时 0ms`);
  }
  let signState = '';
  let signDays = null;
  let reason = '';
  let status = 'failure';
  try {
    const account = await stage('校验账号配置', () => {
      if (configError) throw configError;
      return parseAccount(line);
    });
    if (DRY) {
      await stage('离线预演', () => { log(`⏭️ 游戏 ${account.app}，页面 ${account.page}；计划保活、查询、按需签到及复查；绑定${E.QC_ALLOW_BIND === '1' ? '已启用' : '已禁用'}；未联网、未写缓存`); });
      status = 'dry-run';
      summary.dryRunAccounts++;
    } else {
      const user = await stage('会话保活', async () => {
        const data = business(await request(account, 'GET', `/game/my?game_id=${account.app}&page_id=${account.page}`), '会话刷新');
        if (!data?.user_info?.user_id) fail('缺少活动用户身份，请重新在微信打开官方活动页');
        const display = identity(data.user_info, account);
        if (display) log(`账号 ${index} 官方身份：${display}`);
        return data.user_info;
      });
      const before = await stage('签到查询', () => getStatus(account, user));
      signDays = signTotal(before);
      if (before.signed) {
        status = 'already-complete';
        signState = '今日已签到';
        omitted('签到提交', 'already_complete', signState + daysText(signDays));
        summary.alreadyComplete++;
      } else {
        signState = '提交前未签到';
        log(`账号 ${index} ${signState}${daysText(signDays)}`);
        const payload = { app_id: account.app, page_id: account.page, game_id: user.game_id || account.app };
        await stage('签到提交', async () => {
          let response = await request(account, 'POST', '/game/sign/record', payload);
          if (needsRoleBinding(response)) {
            if (E.QC_ALLOW_BIND !== '1') fail('需要绑定角色：默认禁止自动修改，请在官方页面绑定后重试，或显式启用 QC_ALLOW_BIND');
            await stage('角色绑定', async () => {
              if (!user.account || !user.role_id || !user.server_id || !user.role_name) fail('角色资料不完整，禁止绑定');
              business(await request(account, 'POST', '/game/binds', {
                account: user.account, page_id: account.page, game_id: payload.game_id, role_id: user.role_id,
                role_name: user.role_name, server_id: user.server_id, server_name: user.server_name,
                type: 'android', platform: user.platform || 'android', extra: user.extra || '{}',
              }), '角色绑定');
            });
            log(`账号 ${index} 已按显式开关完成角色绑定，正在重新提交签到`);
            response = await request(account, 'POST', '/game/sign/record', payload);
          }
          business(response, '签到提交');
        });
        if (!outcomes['角色绑定']) omitted('角色绑定', 'skipped', '无需绑定');
        signState = '签到已提交，等待官方确认';
        await stage('签到复查', async () => {
          for (let i = 0; i < 2; i++) {
            if (i) await new Promise(resolve => setTimeout(resolve, 1200));
            let after;
            try {
              after = await getStatus(account, user);
            } catch (err) {
              if (i || !(err instanceof TaskError && err.retryable)) throw err;
              log(`⚠️ 账号 ${index} 首次复查失败，稍后再查询一次。${safeError(err)}`);
              continue;
            }
            signDays = signTotal(after);
            if (after.signed) {
              signState = '签到成功，已由官方状态确认';
              log(`✅ 账号 ${index} ${signState}${daysText(signDays)}`);
              return;
            }
            signState = '复查显示尚未签到';
            log(`⚠️ 账号 ${index} 第 ${i + 1} 次${signState}${daysText(signDays)}`);
          }
          fail('签到未生效，不能确认成功');
        });
        status = 'success';
      }
      summary.success++;
    }
  } catch (err) {
    reason = safeError(err);
    summary.failed++;
  }
  for (const name of TASKS) {
    if (!outcomes[name]) {
      const detail = status === 'dry-run' ? '离线预演' : status === 'already-complete' ? '今日已签到' : '前置步骤未完成';
      omitted(name, 'skipped', detail);
    }
    summary.task_details[name][outcomes[name]]++;
  }
  for (const k of Object.keys(counts)) summary.tasks[k] += counts[k];
  summary.results.push({ account: index, status, ...counts, ...(signState && { signState, signDays }), ...(reason && { reason }), durationMs: Date.now() - start });
  log(`账号 ${index} 统计：总任务 ${counts.total}，成功 ${counts.success}，已完成 ${counts.alreadyComplete}，跳过 ${counts.skipped}，失败 ${counts.failed}，耗时 ${Date.now() - start}ms`);
}
function notifySelected() {
  const sw = (E.QINGLONG_NOTIFY || 'auto').toLowerCase();
  if (['0', 'false', 'no', 'off'].includes(sw)) return false;
  if (['1', 'true', 'yes', 'on'].includes(sw)) return true;
  if (E.QINGLONG_NOTIFY_SCRIPTS === undefined) return true;
  const names = ['17218a3f4a2a30a6', 'qc_sign.js', 'candidate.js', 'scripts/qc_sign.js', path.basename(__filename)];
  return E.QINGLONG_NOTIFY_SCRIPTS.split(/[,;\s]+/).filter(Boolean).some(pattern => {
    const regex = new RegExp('^' + pattern.split('*').map(p => p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*') + '$');
    return names.some(n => regex.test(n));
  });
}
function taskLine(name) {
  const data = summary.task_details[name];
  return `${name}：成功 ${data.success}，已完成 ${data.already_complete}，跳过 ${data.skipped}，失败 ${data.failed}`;
}
function notificationBody(configError) {
  const lines = [
    `账号总数 ${summary.accounts}，成功 ${summary.success}，其中已签到 ${summary.alreadyComplete}，失败 ${summary.failed}，离线预演 ${summary.dryRunAccounts}。状态 ${summary.status}`,
    ...TASKS.map(taskLine),
  ];
  if (configError && !summary.accounts) lines.push(safeError(configError));
  for (const result of summary.results) {
    const details = [result.signState && result.signState + daysText(result.signDays), result.reason].filter(Boolean);
    if (details.length) lines.push(`账号 ${result.account}：${details.join('。')}`);
  }
  return lines.join('\n');
}
function childNotify(command, args, body) {
  return new Promise(resolve => {
    let child;
    let done = false;
    const finish = status => { if (!done) { done = true; clearTimeout(timer); resolve(status); } };
    const timer = setTimeout(() => { child?.kill('SIGKILL'); finish('failed'); }, 20000);
    try {
      const env = Object.fromEntries(Object.entries(E).filter(([key]) => !/^qc_/i.test(key)));
      child = spawn(command, args, { stdio: ['pipe', 'ignore', 'ignore'], env });
      child.on('error', () => finish('unavailable'));
      child.on('exit', code => finish(code === 0 ? 'sent' : code === 2 ? 'unavailable' : 'failed'));
      child.stdin.on('error', () => {});
      child.stdin.end(JSON.stringify({ title: TITLE, body }));
    } catch (_) { finish('unavailable'); }
  });
}
async function notify(body) {
  if (!notifySelected()) return 'disabled';
  if (DRY) {
    log(`通知预览：${TITLE}（离线免发送）`);
    for (const line of body.split('\n')) log(line);
    return 'dry-run-preview';
  }
  if (typeof globalThis.QLAPI?.systemNotify === 'function') {
    let timer;
    try {
      return await Promise.race([
        Promise.resolve().then(() => globalThis.QLAPI.systemNotify({ title: TITLE, content: body })).then(value => value === false ? 'failed' : 'sent'),
        new Promise(resolve => { timer = setTimeout(() => resolve('failed'), 20000); }),
      ]);
    } finally { clearTimeout(timer); }
  }

  // 模块无法加载时继续查找。已经调用发送接口后不重复发送。
  const dirs = new Set([E.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean).map(dir => path.resolve(dir)));
  const js = `
    let notifier;
    try { notifier = require(process.argv[1]); } catch (_) { process.exit(2); }
    if (typeof notifier?.sendNotify !== 'function') process.exit(2);
    const { title, body } = JSON.parse(require('fs').readFileSync(0, 'utf8'));
    Promise.resolve().then(() => notifier.sendNotify(title, body)).then(value => {
      process.exitCode = value === false ? 1 : 0;
    }).catch(() => { process.exitCode = 1; });`;
  for (const dir of dirs) {
    const file = path.join(dir, 'sendNotify.js');
    if (!fs.existsSync(file)) continue;
    const result = await childNotify(process.execPath, ['-e', js, file], body);
    if (result !== 'unavailable') return result;
  }
  const py = `import sys, json, importlib.util
try:
    file = sys.argv[1]
    if file:
        spec = importlib.util.spec_from_file_location('notify', file)
        notifier = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(notifier)
    else:
        import notify as notifier
    send = notifier.send
    if not callable(send):
        sys.exit(2)
except Exception:
    sys.exit(2)
message = json.load(sys.stdin)
if send(message['title'], message['body']) is False:
    sys.exit(1)`;
  for (const file of ['', ...[...dirs].map(dir => path.join(dir, 'notify.py')).filter(file => fs.existsSync(file))]) {
    const result = await childNotify('python3', ['-c', py, file], body);
    if (result !== 'unavailable') return result;
  }
  return 'unavailable-or-failed';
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

(async function main() {
  qinglongReadableLog(`========== ${TITLE} ==========`);
  log(`开始时间：${new Date(started).toISOString()}；模式：${summary.mode}`);
  const lines = (E.QC_ACCOUNTS?.trim() || E.qc_ck || '').split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  summary.accounts = lines.length;
  log(`账号数量：${lines.length}`);
  let configError;
  try {
    if (!lines.length) fail('缺少 QC_ACCOUNTS，请从微信活动页获取会话');
    loadState();
  } catch (err) {
    configError = err;
    log(`❌ 运行配置错误。${safeError(err)}`);
  }
  for (let i = 0; i < lines.length; i++) await runAccount(lines[i], i + 1, configError);
  if (configError) summary.status = 'configuration-error';
  else if (summary.failed) summary.status = summary.success || summary.dryRunAccounts ? 'partial-failure' : 'failure';
  else summary.status = DRY ? 'dry-run' : 'success';
  process.exitCode = summary.failed || configError ? 1 : 0;

  const {text: footer} = await qinglongRandomText({dryRun: DRY || Boolean(configError), timeoutMs: 3000});
  const body = notificationBody(configError) + '\n' + footer;
  try { summary.notification = await notify(body); } catch (_) { summary.notification = 'failed'; }
  if (['failed', 'unavailable-or-failed'].includes(summary.notification)) log('⚠️ 青龙通知不可用或发送失败，保留业务退出码');
  summary.durationMs = Date.now() - started; summary.finishedAt = new Date().toISOString();
  qinglongReadableLog('----------------------------------------');
  log(`任务统计：账号 ${summary.accounts}，成功 ${summary.success}，已签到 ${summary.alreadyComplete}，失败 ${summary.failed}；子任务 ${JSON.stringify(summary.tasks)}`);
  for (const name of TASKS) log(taskLine(name));
  log(`总耗时 ${summary.durationMs}ms；完成时间 ${summary.finishedAt}；通知 ${summary.notification}；最终状态 ${summary.status}`);
  qinglongReadableLog('TASK_SUMMARY=' + JSON.stringify(summary));
  qinglongReadableLog(footer);
})();
