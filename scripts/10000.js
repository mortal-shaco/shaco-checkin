// name: 中国电信签到与金币查询
// cron: 10 10 * * *
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "中国电信签到与金币查询";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["TELECOM_DRY_RUN"] || ''));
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
// SPDX-License-Identifier: GPL-3.0-only
// 来源：chavyleung/scripts，10000/10000.js、10000/10000.cookie.js。
// 上游未提供定时表达式；此处建议每天 08:00 执行。
/*
 * 功能清点：主脚本逐手机号签到、识别已签到、可选查询金币及首页提示；
 * 关联脚本仅捕获请求头/请求体，不是独立定时业务。无已维护功能覆盖。
 * 保留 POST 地址、AES-128-ECB/PKCS7、data.code 与 resoultCode 判定。
 * TELECOM_ACCOUNTS：每个非空行 手机号 或 手机号|首页请求体JSON；只切第一个 |。
 * 手机号取自本人中国电信账号。可选请求体从本人授权调试工具捕获
 * https://wapside.189.cn:9001/api/home/homeInfo 的完整 JSON body，原样保存，
 * 绑定同一手机号。无需 Cookie/header；上游仅发送 JSON Content-Type。
 * 兼容环境变量 chavy_mobile_10000（改为每行一个号码）、chavy_signbody_10000
 * （仅绑定旧变量的首个账号）。不读取 BoxJs 私有文件；请手动迁移环境变量。
 * 不支持逗号、&、@ 分隔账号。TELECOM_DRY_RUN=1 完全离线（通知也仅预览）。
 * 真实运行会签到；可选首页查询不修改账户。不会发帖、评论、分享或花费金币。
 * QINGLONG_NOTIFY=1 启用，0 禁用，auto 仅通知选中脚本；选择列表可用逗号、
 * 分号或空白列出 catalog-id、脚本路径、文件名或文件名 glob，空值禁用所有。
 * 通知失败不改变业务退出码。无通知组件时脚本仍可独立执行。
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
const https = require('https');
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { fork } = require('child_process');
const TITLE = '中国电信签到与金币查询';
const DRY = process.env.TELECOM_DRY_RUN === '1';
const started = Date.now();
const stamp = () => new Date().toLocaleTimeString('zh-CN', { hour12: false });
const log = text => qinglongReadableLog(`[${stamp()}] ${text}`);
const has = key => Object.prototype.hasOwnProperty.call(process.env, key);
const canonical = has('TELECOM_ACCOUNTS');
const lines = (canonical ? process.env.TELECOM_ACCOUNTS : process.env.chavy_mobile_10000 || '')
  .split(/\r?\n/).map(x => x.trim()).filter(Boolean);
const secrets = [];
const accounts = lines.map((line, i) => {
  const at = line.indexOf('|');
  const phone = (at < 0 ? line : line.slice(0, at)).trim();
  const body = at < 0 ? (!canonical && i === 0 ? process.env.chavy_signbody_10000 || '' : '') : line.slice(at + 1).trim();
  secrets.push(phone, body);
  return { phone, body };
});
function safe(value) {
  let text = String(value ?? '');
  for (const secret of secrets.filter(Boolean).sort((a, b) => b.length - a.length)) text = text.split(secret).join('[已隐藏]');
  return text.replace(/(?:\+?86[- ]?)?1\d{10}/g, '[手机号已隐藏]')
    .replace(/(?:cookie|token|session|sign|deviceId|imei|imsi)\s*[=:：]\s*[^\s，；]+/gi, '[敏感字段已隐藏]')
    .replace(/[\r\n\x00-\x1f\x7f]/g, ' ');
}
function encrypt(phone) {
  const cipher = crypto.createCipheriv('aes-128-ecb', Buffer.from('34d7cb0bcdf07523'), null);
  return Buffer.concat([cipher.update(JSON.stringify({ phone, date: Date.now(), signSource: 'smlprgrm' }), 'utf8'), cipher.final()]).toString('hex');
}
function post(endpoint, body) {
  if (DRY) throw new Error('预演禁止网络请求');
  return new Promise((resolve, reject) => {
    let finished = false;
    const req = https.request({ hostname: 'wapside.189.cn', port: 9001, path: `/api/home/${endpoint}`,
      method: 'POST', headers: { 'Content-Type': 'application/json;charset=UTF-8', 'Content-Length': Buffer.byteLength(body) } }, res => {
      let size = 0;
      const chunks = [];
      res.on('data', chunk => {
        size += chunk.length;
        if (size > 1024 * 1024) { fail('响应超过大小限制'); res.destroy(); }
        else chunks.push(chunk);
      });
      res.on('error', () => fail('响应读取失败'));
      res.on('aborted', () => fail('响应被中断'));
      res.on('end', () => {
        if (finished) return;
        if (res.statusCode < 200 || res.statusCode >= 300) return fail(`HTTP 状态异常 ${res.statusCode}`);
        try {
          const value = JSON.parse(Buffer.concat(chunks).toString('utf8'));
          if (!value || typeof value !== 'object' || Array.isArray(value)) return fail('响应格式错误');
          finished = true; clearTimeout(timer); resolve(value);
        } catch { fail('响应不是有效 JSON'); }
      });
    });
    const timer = setTimeout(() => fail('请求超时（15秒）'), 15000);
    function fail(message) {
      if (finished) return;
      finished = true; clearTimeout(timer); req.destroy(); reject(new Error(message));
    }
    req.on('error', () => fail('网络或 TLS 请求失败'));
    req.end(body);
  });
}
function validate(account) {
  if (!/^1\d{10}$/.test(account.phone)) throw new Error('手机号格式错误；每行一个账号，禁止逗号等账号分隔符');
  if (account.body) {
    let body;
    try { body = JSON.parse(account.body); } catch { throw new Error('首页请求体必须是完整 JSON 对象'); }
    if (!body || typeof body !== 'object' || Array.isArray(body) || Object.keys(body).length === 0) throw new Error('首页请求体必须是非空 JSON 对象');
    if (body.phone !== undefined && String(body.phone) !== account.phone) throw new Error('首页请求体与本行账号不匹配');
    if (body.encode !== undefined && typeof body.encode !== 'string') throw new Error('首页请求体 encode 格式错误');
  }
}
function glob(pattern, value) {
  const regex = pattern.split('*').map(x => x.split('?').map(y => y.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.')).join('.*');
  return new RegExp(`^${regex}$`).test(value);
}
function notificationSelected() {
  const mode = (process.env.QINGLONG_NOTIFY || 'auto').toLowerCase();
  if (['0', 'false', 'no', 'off'].includes(mode)) return false;
  if (!['auto', '1', 'true', 'yes', 'on'].includes(mode)) return false;
  // listed-only：未提供选择列表时，auto 不扩大通知范围；显式启用可发送。
  if (!has('QINGLONG_NOTIFY_SCRIPTS')) return mode !== 'auto';
  const names = ['82197f801fb35ac3', '10000/10000.js', '10000.js', path.basename(__filename), __filename];
  return process.env.QINGLONG_NOTIFY_SCRIPTS.split(/[,;\s]+/).filter(Boolean).some(p => names.some(n => glob(p, n)));
}
async function notify(body) {
  if (!notificationSelected()) return '已禁用或未选中';
  if (DRY) { log(`通知离线预览：${body}`); return '离线预览'; }
  const paths = [process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'),
    '/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js'].filter(Boolean);
  const file = paths.find(p => fs.existsSync(p));
  if (!file) { log('⚠️ 通知组件不可用，保留业务退出码'); return '组件不可用'; }
  // 隔离通知组件的日志、异常与退出行为，不将账号环境变量传入通知子进程。
  const env = { ...process.env };
  for (const key of ['TELECOM_ACCOUNTS', 'chavy_mobile_10000', 'chavy_signbody_10000']) delete env[key];
  return new Promise(resolve => {
    let child;
    let done = false;
    const finish = state => { if (done) return; done = true; clearTimeout(timer); if (child) child.kill(); resolve(state); };
    const timer = setTimeout(() => finish('通知超时'), 15000);
    try {
      child = fork(__filename, [], { env: { ...env, TELECOM_NOTIFY_CHILD: '1' }, stdio: ['ignore', 'ignore', 'ignore', 'ipc'] });
      child.on('message', result => finish(result === 'ok' ? '已发送' : '通知失败'));
      child.on('error', () => finish('通知启动失败'));
      child.on('exit', () => finish('通知组件退出'));
      child.send({ file, title: TITLE, body });
    } catch { finish('通知启动失败'); }
  });
}
function showIdentity(data, index) {
  const objects = [data, data.data, data.data?.userInfo];
  const seen = new Set();
  for (const obj of objects) {
    if (!obj || typeof obj !== 'object') continue;
    for (const key of ['nickname', 'nickName', 'username', 'displayName', 'uid']) {
      if (typeof obj[key] !== 'string' && typeof obj[key] !== 'number') continue;
      const text = safe(obj[key]);
      if (seen.has(text)) continue;
      seen.add(text); log(`账号 ${index} ${key}：${text}`);
    }
  }
}
async function main() {
  log(`========== ${TITLE} ==========`);
  log(`开始时间：${new Date(started).toISOString()}；模式：${DRY ? '离线预演' : '真实执行'}；账号数：${accounts.length}`);
  const results = [];
  let configError = accounts.length === 0;
  if (configError) log('❌ 配置错误：请设置 TELECOM_ACCOUNTS，每行一个本人账号');
  for (const [i, account] of accounts.entries()) {
    const begin = Date.now();
    const stats = { account: i + 1, total: 3, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };
    log(`账号 ${i + 1} 开始`);
    async function stage(number, name, action) {
      const time = Date.now();
      log(`账号 ${i + 1} [${number}/3] ${name}`);
      try {
        const result = await action();
        stats[result.status]++;
        log(`账号 ${i + 1} [${number}/3] ${result.status === 'skipped' ? '⏭️' : result.status === 'alreadyComplete' ? '☑️' : '✅'} ${safe(result.message)}；耗时 ${Date.now() - time}ms`);
        return true;
      } catch (e) {
        stats.failed++;
        log(`账号 ${i + 1} [${number}/3] ❌ ${safe(e.message)}；耗时 ${Date.now() - time}ms`);
        return false;
      }
    }
    const valid = await stage(1, '检查账号参数', async () => {
      try { validate(account); } catch (e) { configError = true; throw e; }
      return { status: 'success', message: '参数格式通过（不代表凭据有效）' };
    });
    await stage(2, '签到', async () => {
      if (!valid) return { status: 'skipped', message: '参数无效，跳过签到' };
      const body = JSON.stringify({ encode: encrypt(account.phone) });
      if (DRY) return { status: 'skipped', message: '离线检查加密请求构造通过，不发送请求' };
      const data = await post('sign', body);
      showIdentity(data, i + 1);
      if (data.data?.code === 1) return { status: 'success', message: '签到成功（data.code=1）' };
      if (data.data?.code === 0 && typeof data.data.msg === 'string' && /已签到/.test(data.data.msg)) return { status: 'alreadyComplete', message: '今日已签到' };
      throw new Error('签到业务未确认成功，请核对参数或接口状态');
    });
    await stage(3, '查询金币与首页提示', async () => {
      if (!valid || !account.body || DRY) return { status: 'skipped', message: !valid ? '参数无效' : DRY ? '离线预演，不查询首页' : '未配置本账号首页请求体' };
      const data = await post('homeInfo', account.body);
      const user = data.data?.userInfo;
      if (![0, '0'].includes(data.resoultCode) || !user || !/^[0-9]+(?:\.[0-9]+)?$/.test(String(user.totalCoin))) throw new Error('金币查询未确认成功或响应字段缺失');
      showIdentity(data, i + 1);
      return { status: 'success', message: `金币总数：${user.totalCoin}；首页提示：${safe(data.data?.tipInfo?.tipInfoLeft || '未返回')}` };
    });
    log(`📊 账号批次进度 ${i + 1}/${accounts.length} (${(100 * (i + 1) / accounts.length).toFixed(1)}%)`);
    stats.durationMs = Date.now() - begin;
    stats.status = stats.failed ? 'failure' : DRY ? 'dry-run' : 'success';
    results.push(stats);
    log(`账号 ${i + 1} 统计：总任务 ${stats.total}，成功 ${stats.success}，已完成 ${stats.alreadyComplete}，跳过 ${stats.skipped}，失败 ${stats.failed}；耗时 ${stats.durationMs}ms`);
  }
  const failed = results.filter(r => r.failed).length;
  const succeeded = results.length - failed;
  const status = configError ? 'configuration-error' : failed ? (succeeded ? 'partial-failure' : 'failure') : DRY ? 'dry-run' : 'success';
  const summary = { task: TITLE, mode: DRY ? 'dry-run' : 'live', status, accounts: accounts.length, succeeded, failed, results };
  process.exitCode = configError || failed ? 1 : 0;
  log('----------------------------------------');
  const body = `状态：${status}；账号总数 ${accounts.length}，成功 ${succeeded}，失败 ${failed}${DRY ? '（仅格式预演，未验证业务）' : ''}`;
  log(body);
  const totals = results.reduce((a, r) => { for (const k of Object.keys(a)) a[k] += r[k]; return a; }, { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 });
  summary.taskStatistics = totals;
  log(`子任务统计：总数 ${totals.total}，成功 ${totals.success}，已完成 ${totals.alreadyComplete}，跳过 ${totals.skipped}，失败 ${totals.failed}`);
  const {text: footer} = await qinglongRandomText({dryRun: DRY || configError, timeoutMs: 3000});
  summary.notification = await notify(body + '\n' + footer);
  summary.durationMs = Date.now() - started;
  log(`完成时间：${new Date().toISOString()}；总耗时 ${summary.durationMs}ms；通知：${summary.notification}；最终状态：${status}`);
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify(summary)}`);
  qinglongReadableLog(footer);
}
if (process.env.TELECOM_NOTIFY_CHILD === '1' && process.send) {
  process.once('message', async ({ file, title, body }) => {
    try { const module = require(file); await module.sendNotify(title, body); process.send('ok'); }
    catch { process.send('failed'); }
  });
} else {
  main().catch(async () => {
    process.exitCode = 1;
    log('❌ 执行异常（详情已脱敏）');
    const {text: footer} = await qinglongRandomText({dryRun: true});
    const notification = await notify(`状态：failure；账号总数 ${accounts.length}，成功 0，失败 ${accounts.length}\n${footer}`);
    log(`完成时间：${new Date().toISOString()}；最终状态：failure；通知：${notification}`);
    qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify({ task: TITLE, status: 'failure', accounts: accounts.length, succeeded: 0, failed: accounts.length, notification })}`);
    qinglongReadableLog(footer);
  });
}
