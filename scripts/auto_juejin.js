#!/usr/bin/env node
// name: 掘金每日签到
// cron: 36 10 * * *
// publish-path: scripts/auto_juejin.js
// qinglong-notification-tasks: 凭据格式检查,每日签到,沾喜气,查询免费抽奖次数,免费抽奖,收集 Bug,签到天数,当前矿石,幸运值
// SPDX-License-Identifier: MIT
/**
 * 来源 suojian0313/juejin_helper，auto_juejin.js
 * 上游提交 790a83033e4979e0a66399678be46337f09e218b，维护许可 MIT。
 *
 * JUEJIN_COOKIE 是维护版账号变量，每个非空行填写一份完整 Cookie。
 * 获取方式：登录掘金网页版，在浏览器开发者工具 Network 中找到本人
 * api.juejin.cn 的已登录请求，复制请求头 Cookie。勿复制请求或响应到日志。
 * JUEJIN_DRY_RUN=1 完全断网预演。维护版默认签到和只读统计，旧签名账号默认仅签到。
 * JUEJIN_DIP_LUCKY=1 开启沾喜气，另需 JUEJIN_LOTTERY_HISTORY_ID
 * （本人在掘金沾喜气请求中取得的有效 lottery_history_id）。移除上游固定 ID。
 * JUEJIN_FREE_LOTTERY=1 开启抽奖，仅 free_count 为正时提交，默认一次。
 * 抽奖接口未提供强制免费参数，并发运行可能消耗矿石，请勿并发执行。
 * 可选写入默认关闭，只对配置了对应模式的账号生效。
 * QINGLONG_NOTIFY=auto|1|0 控制通知。auto 仅匹配 QINGLONG_NOTIFY_SCRIPTS
 * 中的目录标识、脚本相对路径、文件名或通配符时通知；发布订阅的上架规则优先。
 * QINGLONG_NOTIFY_DIR 可指向青龙 sendNotify.js 所在目录。
 * 预演仅记录通知摘要和投递计划，避免通知组件联网。
 * 保留已发布维护任务的每日 10:36 计划；来源云函数未声明 cron。
 * 合并来源：CocoSilent/auto-sign，cloudfunctions/juejin/index.js 与 utils.js (MIT)。
 * 兼容 JUEJIN_ACCOUNTS：每个非空行 aid|sessionid，仅按第一个 | 拆分。
 * 从本人 api.juejin.cn 请求查询参数取得 aid，从 Cookie 取得 sessionid 的值。
 * 兼容 juejin_aid + juejin_sessionid 单账号变量。
 * JUEJIN_COOKIE 和 JUEJIN_ACCOUNTS 可以同时使用。仅在两者均未设置时读取旧变量对。
 * 默认查询免费抽奖次数；仍仅显式开启 JUEJIN_FREE_LOTTERY 后抽奖。
 * 云函数兼容入口 exports.main 返回 {result,msg}；导入不会自动执行。
 * Node.js >=18；仅使用标准库，无业务外部依赖。
 *
 * 合并来源：ynzy/juejin_auto_game，app.js (MIT)，提交 f42080a828232628098fccdfe82c00954fd74908。
 * JUEJIN_ACCOUNTS 另支持每行 JSON：cookie、aid、uuid、signature（兼容 _signature）。
 * 从本人已登录 api.juejin.cn 请求取得 Cookie 和对应查询参数，不分享凭据。
 * JUEJIN_TASKS 可显式追加 signin,lucky,draw，不取消维护版默认签到和统计。
 * lucky、draw 分别开启沾喜气、免费抽奖，未设置时保留原开关。
 * JUEJIN_LUCKY_SOURCE=configured 默认使用手动历史 ID；global 使用官方中奖记录。
 * 显式 JUEJIN_TASKS=lucky 且未配置来源或历史 ID 时使用 global。
 * JSON 模式签到及抽奖需 signature；原 Cookie 和旧参数接口保持兼容。
 *
 * 合并来源：qq284590533/jujin_auto_sign，app.js（84f5c920e6d595451a19ae6cce510ab797898f95）。
 * 合并来源：Lxuo/juejin-auto，scripts/juejin-console-script.js（4be184fa038dee9953fa6b33262e7f1814e43b6e）。
 * 合并来源：daysdays/juejin_auto_sign，app.js（3b2e0164271093d70c566e556c5a1b476b18fb6b）。
 * 接口参考：任务目录 428b6cfe6c4ed62e 的 MIT 许可 app.js。
 * JUEJIN_ACCOUNTS 还支持同一签到请求的原始查询串|完整 Cookie，只按首个 | 分隔。
 * 查询串账号沿用旧 signIn 的专用设置；其他账号沿用维护版设置。相同会话只执行一轮。
 * JUEJIN_FREE_DRAW 兼容开启抽奖；JUEJIN_FREE_DRAW_LIMIT 可选 1 至 10。
 * 追加抽奖前须确认免费次数较上次下降且仍为正。领取 Bug 需 JUEJIN_BUGFIX=1。
 * JUEJIN_LUCKY_HISTORY_ID 兼容手动 JSON 请求体；JUEJIN_LUCKY_AUTO=1 自动选取。
 * JUEJIN_LUCKY_SMALL_FALLBACK=1 时，仅在主中奖列表确认空白后查询备用列表。
 * 原 scripts/task_05d13c6c.js 的 11:25 定时迁到 scripts/auto_juejin.js 的 10:36，请移除旧定时以免重复执行。
 * 维护版默认读取免费次数、签到天数、余额和幸运值。查询串账号按 JUEJIN_QUERY_FREE_COUNT 和 JUEJIN_QUERY_STATS 启用只读统计。
 * autoGame 依赖独立模块，本次来源未提供其实现。
 * 独立兼容旧 10:40 的 JJ_COOKIE、JJ_DRY_RUN、JJ_LOTTERY 和 SERVER_KEY。
 * 迁移可继续用同一组变量并改用本入口。同账号只保留一个定时。
 * 兼容抽奖仍显式开启，只在本轮新签到成功且经核验有免费次数时最多抽一次。
 * 两个预演开关任一开启时全局断网。
 *
 * MIT License
 * Original source attribution: suojian0313/juejin_helper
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
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-readable-log: begin
const qinglongReadableLog = (() => {
  const title = "掘金每日签到";
  const launched = new Date();
  const section = '='.repeat(60);
  const defaultDry = () => (/^(?:1|true|yes|on)$/i.test(process.env["JUEJIN_DRY_RUN"] || ''));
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
const { validateHeaderValue } = require('node:http');
const path = require('path');
const fs = require('fs');
const { spawn } = require('child_process');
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

const TITLE = '掘金每日签到';
const CATALOG = '9e33a705da89cfd6';
const LEGACY_USER_AGENT = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.131 Safari/537.36 Edg/92.0.902.67';
const enabledValues = ['1', 'true', 'yes', 'on'];
const disabledValues = ['0', 'false', 'no', 'off'];
const taskNames = ['凭据格式检查', '账号身份', '每日签到', '沾喜气', '查询免费抽奖次数', '免费抽奖', '收集 Bug', '签到天数', '当前矿石', '幸运值'];
const taskStatus = { success: 'success', alreadyComplete: 'already_complete', skipped: 'skipped', failed: 'failed' };
const credentialKeys = ['JUEJIN_COOKIE', 'JUEJIN_ACCOUNTS', 'juejin_sessionid', 'JUEJIN_LOTTERY_HISTORY_ID', 'JUEJIN_LUCKY_HISTORY_ID', 'JJ_COOKIE', 'SERVER_KEY'];
const isEnabled = value => enabledValues.includes((value || '').trim().toLowerCase());
const isDryRun = value => Boolean(value && !disabledValues.includes(value));
const validIncomingHistory = value => typeof value === 'string' && /^[1-9][0-9]{0,23}$/.test(value);
class TaskError extends Error {}
class AccessRestricted extends TaskError {}
const RESTRICTED_MESSAGE = /验证码|人机验证|安全验证|访问受限|频率限制|请求过于频繁|请(?:先|重新)登录|未登录|captcha|risk.control|too many requests|unauthori[sz]ed|access.denied|login required/i;

function validCookieHeader(cookie) {
  if (typeof cookie !== 'string' || !cookie.includes('=') || /[\x00-\x1f\x7f]/.test(cookie)) return false;
  try { validateHeaderValue('Cookie', cookie); }
  catch { return false; }
  return true;
}

function signedAccount(queryText, cookie) {
  const query = new URLSearchParams(queryText);
  const fields = ['aid', 'uuid', '_signature'].map(name => {
    const values = query.getAll(name);
    return values.length === 1 && !/[\s\x00-\x1f\x7f\ufffd]/u.test(values[0]) ? values[0] : '';
  });
  const [aid, uuid, signature] = fields;
  const valid = /^\d+$/.test(aid) && !!uuid && !!signature && validCookieHeader(cookie) &&
    cookie.split(';').some(field => /^\s*[^\s=]+=[^\r\n]+$/.test(field));
  return { cookie, aid, uuid, signature, valid, signedQuery: true };
}

function parseAccount(rawLine, legacyOnly) {
  const line = rawLine.trim();
  const at = rawLine.indexOf('|');
  const left = at < 0 ? '' : rawLine.slice(0, at).trim();
  if (legacyOnly || (!line.startsWith('{') && left.includes('='))) {
    return signedAccount(left, at < 0 ? '' : rawLine.slice(at + 1));
  }
  if (line.startsWith('{')) {
    try {
      const value = JSON.parse(line);
      const signature = value.signature === undefined ? value._signature : value.signature;
      const field = text => typeof text === 'string' && !!text.trim() && !/[\x00-\x1f\x7f]/.test(text);
      return { cookie: value.cookie, aid: value.aid, uuid: value.uuid, signature,
        valid: field(value.cookie) && validCookieHeader(value.cookie) && field(value.aid) && /^\d+$/.test(value.aid)
          && field(value.uuid) && field(signature) };
    } catch { return { valid: false }; }
  }
  const session = at < 0 ? '' : rawLine.slice(at + 1).trim();
  const cookie = `sessionid=${session}`;
  return { cookie, aid: left,
    valid: /^\d+$/.test(left) && !!session && !/[;\s\x00-\x1f\x7f]/.test(session) && validCookieHeader(cookie) };
}

function browserAccount(line, suffix, env) {
  const split = line.indexOf('#');
  const inline = split > 0 && /(?:^|&)(?:uuid|msToken|a_bogus)=/.test(line.slice(split + 1));
  const tokenFields = { uuid: 'JUEJIN_UUID', msToken: 'JUEJIN_MSTOKEN', a_bogus: 'JUEJIN_A_BOGUS' };
  const hasBrowserFields = Object.values(tokenFields).some(name => env[name + suffix]);
  if (!inline && !hasBrowserFields && !suffix) return null;
  const credential = inline ? line.slice(0, split).trim() : line.trim();
  const input = inline ? new URLSearchParams(line.slice(split + 1)) : new URLSearchParams();
  if (!inline) {
    input.set('aid', env['JUEJIN_AID' + suffix] || env.JUEJIN_AID || '2608');
    input.set('spider', '0');
    for (const [key, name] of Object.entries(tokenFields)) input.set(key, env[name + suffix] || '');
  }
  const fields = Object.fromEntries(['aid', 'spider', ...Object.keys(tokenFields)].map(key => {
    const values = input.getAll(key);
    return [key, values.length === 1 && /^[^\s\p{Cc}\ufffd]{1,2048}$/u.test(values[0]) ? values[0] : ''];
  }));
  if (!input.has('aid')) fields.aid = '2608';
  let cookie = credential;
  if (!credential.includes('=') && /^[^;\s\p{Cc}]+$/u.test(credential)) {
    cookie = `sessionid=${credential}; sessionid_ss=${credential}; sid_tt=${credential}`;
  }
  const valid = fields.aid === '2608' && Boolean(fields.spider && fields.uuid && fields.msToken && fields.a_bogus)
    && validCookieHeader(cookie) && /(?:^|;\s*)(?:sessionid|sessionid_ss|sid_tt)=[^;]+/.test(cookie);
  return { cookie, valid, browserQuery: fields };
}

function accountsFrom(env, legacyOnly) {
  const rows = [];
  const readRows = value => (value || '').split(/\r?\n/).filter(line => line.trim());
  if (!legacyOnly && env.JUEJIN_COOKIE !== undefined) {
    const cookies = readRows(env.JUEJIN_COOKIE);
    for (const line of cookies) {
      const cookie = line.trim();
      rows.push(browserAccount(cookie, '', env) || { cookie, valid: validCookieHeader(cookie) });
    }
    // 不用其他维护版变量静默填补显式留空的规范变量。
    if (!cookies.length) rows.push({ valid: false });
  }
  if (!legacyOnly) {
    for (let index = 2; index <= 5; index++) {
      const suffix = `_${index}`;
      for (const row of readRows(env[`JUEJIN_COOKIE${suffix}`])) rows.push(browserAccount(row, suffix, env));
    }
    for (const line of readRows(env.JJ_COOKIE)) {
      const cookie = line.trim();
      rows.push({ cookie, valid: validCookieHeader(cookie), fromJj: true });
    }
  }
  const explicitEmptyCookie = !legacyOnly && env.JUEJIN_COOKIE !== undefined && !env.JUEJIN_COOKIE.trim();
  for (const line of readRows(env.JUEJIN_ACCOUNTS)) {
    const account = parseAccount(line, legacyOnly);
    if (!explicitEmptyCookie || account.signedQuery) rows.push(account);
  }
  if (!legacyOnly && env.JUEJIN_COOKIE === undefined && env.JUEJIN_ACCOUNTS === undefined &&
      (env.juejin_aid || env.juejin_sessionid)) {
    rows.push(parseAccount(`${env.juejin_aid || ''}|${env.juejin_sessionid || ''}`, false));
  }
  const bySession = new Map();
  const groups = [];
  for (const account of rows) {
    const mode = account.fromJj ? 'jj' : account.signedQuery ? 'legacy' : account.browserQuery ? 'browser' : 'canonical';
    let key;
    if (account.valid) {
      const sessionIds = new Set(account.cookie.split(';').map(field => field.trim())
        .filter(field => field.startsWith('sessionid=')).map(field => field.slice('sessionid='.length)));
      if (sessionIds.size > 1) account.valid = false;
      if (account.valid && sessionIds.size === 1 && !sessionIds.has('')) {
        key = `session:${sessionIds.values().next().value}`;
      } else if (account.valid) {
        const alias = account.cookie.split(';').map(field => field.trim()).find(field => /^(?:sessionid_ss|sid_tt)=.+$/.test(field));
        key = alias ? `session:${alias.slice(alias.indexOf('=') + 1)}` : `cookie:${account.cookie}`;
      }
    }
    const prior = key && bySession.get(key);
    if (prior) {
      prior[mode] ??= account;
    } else {
      const group = { [mode]: account };
      groups.push(group);
      if (key) bySession.set(key, group);
    }
  }
  return { groups, rows };
}
const endpoint = {
  identity: ['POST', 'get_info_pack', 'user_api/v1/user'],
  status: ['GET', 'get_today_status'],
  checkIn: ['POST', 'check_in'],
  counts: ['GET', 'get_counts'],
  points: ['GET', 'get_cur_point'],
  lucky: ['POST', 'lottery_lucky/my_lucky'],
  free: ['GET', 'lottery_config/get'],
  dip: ['POST', 'lottery_lucky/dip_lucky'],
  lottery: ['POST', 'lottery/draw'],
  history: ['POST', 'lottery_history/global_big'],
  smallHistory: ['POST', 'lottery_history/global_small'],
  pendingBugs: ['POST', 'not_collect', 'user_api/v1/bugfix'],
  collectBug: ['POST', 'collect', 'user_api/v1/bugfix']
};
function log(text) {
  qinglongReadableLog(`[${new Date().toTimeString().slice(0, 8)}] ${text}`);
}
function safeResponseText(value, secrets) {
  if (typeof value !== 'string' || !value.trim() || /[\p{Cc}\p{Bidi_Control}\p{Zl}\p{Zp}]/u.test(value)) return '';
  if (/(?:cookie|token|session(?:id)?|authorization|_?signature|uuid|device[_ -]?id)\s*[:=]/i.test(value)
    || /(?:^|\D)(?:\+?86[ -]?)?1[3-9]\d{9}(?!\d)/.test(value)) return '';
  if (secrets.some(secret => value.trim() === secret || (secret.length >= 4 && value.includes(secret)))) return '';
  return value;
}
function request(account, key, config, body) {
  const { cookie, aid, uuid, signature, signedQuery } = account;
  const { dryRun, historyId, luckySource } = config;
  if (dryRun) throw new TaskError('预演模式禁止网络请求');
  const captured = account.browserQuery;
  const browserRoutes = { pendingBugs: ['GET', 'bugfix/not_collect'], collectBug: ['POST', 'bugfix/collect'] };
  const [method, route, prefix = 'growth_api/v1'] = (captured && browserRoutes[key]) || endpoint[key];
  const url = new URL(`https://api.juejin.cn/${prefix}/${route}`);
  if (aid) url.searchParams.set('aid', aid);
  if (uuid) url.searchParams.set('uuid', uuid);
  if (captured) {
    const fields = ['status', 'counts', 'identity'].includes(key) ? ['aid'] : Object.keys(captured);
    for (const name of fields) url.searchParams.set(name, captured[name]);
    if (key === 'identity') body = { pack_req: { user: true, user_counter: true, user_growth_info: true } };
  }
  if (signature && ['checkIn', 'lottery'].includes(key)) url.searchParams.set('_signature', signature);
  // 维护版指定编号模式通过查询串传参，公开记录及新兼容模式使用 JSON。
  if (key === 'dip') {
    if (luckySource === 'configured') url.searchParams.set('lottery_history_id', historyId);
    else body = { lottery_history_id: historyId };
  }
  const payload = method === 'GET' || body === undefined ? undefined : JSON.stringify(body);
  const timeout = signedQuery ? 12000 : 15000;
  const headers = { Accept: 'application/json', Cookie: cookie,
    'User-Agent': signedQuery ? LEGACY_USER_AGENT : 'Mozilla/5.0' };
  if (!signedQuery || payload !== undefined) headers['Content-Type'] = 'application/json';
  if (payload !== undefined) headers['Content-Length'] = Buffer.byteLength(payload);
  return new Promise((resolve, reject) => {
    let settled = false;
    let timer;
    const finish = (error, value) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (error) reject(error);
      else resolve(value);
    };
    const req = https.request(url, { method, headers, timeout }, res => {
      const { statusCode } = res;
      if (Number.isInteger(statusCode) && ((statusCode >= 300 && statusCode < 400) || [401, 403, 418, 429, 451].includes(statusCode))) {
        finish(new AccessRestricted('官方登录、验证或访问受限，请在掘金官方页面处理'));
        res.destroy();
        return;
      }
      if (signedQuery ? !Number.isInteger(statusCode) || statusCode < 200 || statusCode >= 300 : statusCode !== 200) {
        finish(new TaskError(`HTTP 状态异常 ${res.statusCode}`));
        res.destroy();
        return;
      }
      let size = 0;
      const chunks = [];
      res.on('data', chunk => {
        size += chunk.length;
        if (size > 262144) {
          finish(new TaskError('响应超过大小限制'));
          res.destroy();
          return;
        }
        chunks.push(chunk);
      });
      res.on('error', () => finish(new TaskError('响应读取失败')));
      res.on('aborted', () => finish(new TaskError('响应提前中断')));
      res.on('end', () => {
        if (settled) return;
        let response;
        const text = Buffer.concat(chunks).toString('utf8');
        try { response = JSON.parse(text); }
        catch {
          finish(RESTRICTED_MESSAGE.test(text)
            ? new AccessRestricted('官方要求登录、验证或限制请求，请在掘金官网处理')
            : new TaskError('响应不是有效 JSON'));
          return;
        }
        if (['err_msg', 'message', 'error'].some(field => typeof response?.[field] === 'string' && RESTRICTED_MESSAGE.test(response[field]))) {
          finish(new AccessRestricted('官方要求登录、验证或限制请求，请在掘金官网处理'));
          return;
        }
        const code = response?.err_no;
        if ([401, 403, 412, 429].includes(Number(code))) {
          finish(new AccessRestricted('服务要求验证、重新登录或降低请求频率'));
          return;
        }
        const verified = key === 'collectBug' && !captured
          ? response?.err_msg === 'success' && (code === undefined || code === 0 || code === '0')
          : code === 0 || (signedQuery && code === '0');
        if (!verified) {
          finish(new TaskError('业务未成功，请检查凭据有效性和接口状态'));
          return;
        }
        finish(null, response);
      });
    });
    timer = setTimeout(() => {
      finish(new TaskError(`请求超过 ${timeout / 1000} 秒总时限`));
      req.destroy();
    }, timeout);
    req.on('timeout', () => {
      finish(new TaskError('请求超时'));
      req.destroy();
    });
    req.on('error', () => finish(new TaskError('网络请求失败')));
    req.end(payload);
  });
}
function number(value) { return typeof value === 'number' && Number.isFinite(value) && value >= 0; }
function integerCount(value) {
  if (typeof value === 'string' && /^\d+$/.test(value)) value = Number(value);
  return Number.isSafeInteger(value) && value >= 0 ? value : null;
}
function identify(response, index, reported, secrets) {
  const names = ['nickname', 'nick_name', 'nickName', 'user_name', 'username', 'userName', 'display_name',
    'displayName', 'user_id', 'uid', 'public_uid', 'publicUid'];
  const users = [response, response?.data];
  while (users.length) {
    const identity = users.pop();
    if (!identity || typeof identity !== 'object') continue;
    for (const name of names) {
      const value = identity[name];
      const display = safeResponseText(Number.isSafeInteger(value) ? String(value) : value, secrets);
      if (!display) continue;
      const field = `${name}=${display}`;
      if (reported.has(field)) continue;
      reported.add(field);
      log(`账号 ${index} 账号身份 ${field}`);
    }
    users.push(identity.user, identity.user_info);
  }
}

function verifiedHistory(history, enhanced) {
  const entries = history?.lotteries;
  if (!Array.isArray(entries)) throw new TaskError('中奖记录列表格式异常');
  if (enhanced) {
    if (!entries.length) return '';
    for (const entry of entries) {
      const id = entry?.history_id;
      const value = Number.isSafeInteger(id) ? String(id) : id;
      if (validIncomingHistory(value)) return value;
    }
  } else {
    const id = entries[0]?.history_id;
    if ((typeof id === 'string' && /^\d+$/.test(id) && /[1-9]/.test(id)) || (Number.isSafeInteger(id) && id > 0)) return id;
  }
  throw new TaskError('中奖记录为空或编号无效，未执行沾喜气');
}

function bugField(value) {
  return Number.isSafeInteger(value) || (typeof value === 'string' && !!value.trim() && value.length <= 128);
}

async function collectBugs(read, stageLog) {
  const seen = new Set();
  let collected = 0;
  try {
    for (let round = 1; round <= 10; round++) {
      const entries = await read('pendingBugs', {});
      if (!Array.isArray(entries)) throw new TaskError('未领取列表格式异常');
      stageLog(`第 ${round} 次查询返回 ${entries.length} 项`);
      if (!entries.length) {
        return collected
          ? { message: `✅ 已领取 ${collected} 项 Bug` }
          : { kind: 'alreadyComplete', message: '☑️ 没有待领取的 Bug' };
      }
      if (collected + entries.length > 50 || round === 10) throw new TaskError('达到本轮领取或查询上限');
      const pending = entries.map(entry => {
        const { bug_time, bug_type } = entry || {};
        if (!bugField(bug_time) || !bugField(bug_type)) throw new TaskError('未领取列表缺少有效的 Bug 字段');
        const key = JSON.stringify([String(bug_time), String(bug_type)]);
        if (seen.has(key)) throw new TaskError('未领取列表包含重复项，已停止领取');
        seen.add(key);
        return { bug_time, bug_type };
      });
      for (const body of pending) {
        await read('collectBug', body);
        collected++;
        stageLog(`第 ${collected} 项 Bug 领取成功`);
      }
    }
  } catch (error) {
    if (error instanceof AccessRestricted) throw error;
    const reason = error instanceof TaskError ? error.message : '领取未完成';
    throw new TaskError(`${reason}，已确认领取 ${collected} 项`);
  }
}
async function runAccount(group, index, settings, dryRun, secrets, verifiedUids) {
  let freeCount = null;
  let signConfirmed = false;
  let newlySigned = false;
  let accessStopped = false;
  let duplicate = false;
  const ready = {};
  const errors = [];
  for (const [mode, account] of Object.entries(group)) {
    if (!account.valid) errors.push('凭据格式异常，请检查账号变量的填写格式');
    else if (settings[mode].error) errors.push(settings[mode].error);
    else ready[mode] = { account, ...settings[mode] };
  }
  const { canonical: normal, browser, legacy, jj } = ready;
  const maintained = browser || normal;
  const canonical = maintained || jj;
  const standaloneJj = Boolean(jj && !maintained && !legacy);
  const valid = Boolean(canonical || legacy);
  const begin = Date.now();
  const stats = { account: index, total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0, tasks: [] };
  const reported = new Set();
  async function stage(name, action) {
    const stepStart = Date.now();
    stats.total++;
    const stageLog = message => log(`账号 ${index} 阶段 ${stats.total} ${name} ${message}`);
    stageLog('开始');
    try {
      const outcome = accessStopped || duplicate
        ? { kind: 'skipped', message: duplicate ? '⏭️ 同一官方账号已执行' : '⏭️ 官方访问受限，本账号后续请求已停止' }
        : await action(stageLog);
      const kind = outcome.kind || 'success';
      stats[kind]++;
      stats.tasks.push({ name, status: taskStatus[kind], detail: outcome.message, elapsedMs: Date.now() - stepStart });
      stageLog(`${outcome.message}，耗时 ${Date.now() - stepStart} 毫秒`);
      // 兼容旧阶段输出。统计从独立的阶段状态读取。
      qinglongReadableLog(JSON.stringify({ result: true, msg: outcome.message }));
    } catch (error) {
      if (error instanceof AccessRestricted) accessStopped = true;
      stats.failed++;
      const message = error instanceof TaskError ? error.message : '处理未完成';
      stats.tasks.push({ name, status: 'failed', detail: message, elapsedMs: Date.now() - stepStart });
      stageLog(`❌ ${message}，耗时 ${Date.now() - stepStart} 毫秒`);
      qinglongReadableLog(JSON.stringify({ result: false, msg: message }));
    }
  }
  async function read(profile, key, body, requestSettings = profile) {
    const response = await request(profile.account, key, { ...requestSettings, dryRun }, body);
    if (key !== 'history' && key !== 'smallHistory') identify(response, index, reported, secrets);
    return response.data;
  }
  function verifiedFreeCount(data, profile) {
    if (profile === legacy) return integerCount(data?.free_count);
    return Number.isSafeInteger(data?.free_count) && data.free_count >= 0 ? data.free_count : null;
  }
  log(`—— 账号 ${index} ——`);
  await stage('凭据格式检查', async () => {
    if (errors.length) throw new TaskError(errors.join('，'));
    return { message: '✅ 账号字段格式有效' };
  });
  if (!valid) {
    stats.durationMs = Date.now() - begin;
    stats.status = 'failure';
    log(`账号 ${index} 统计 总任务 1，成功 0，已完成 0，跳过 0，失败 1，耗时 ${stats.durationMs}ms`);
    return { stats, valid };
  }
  await stage('账号身份', async () => {
    if (dryRun) return { kind: 'skipped', message: '⏭️ 预演不读取官方身份' };
    let info;
    try {
      info = await read(browser || legacy || maintained || jj, 'identity', {
        pack_req: { user: true, user_counter: true, user_growth_info: true },
      });
    } catch (error) {
      if (error instanceof AccessRestricted) throw error;
      return { kind: 'skipped', message: '⏭️ 站点未返回账号 UID，保留按会话去重' };
    }
    const value = info?.user_basic?.user_id ?? info?.user?.user_id ?? info?.user_id;
    const uid = typeof value === 'string' && /^\d{1,24}$/.test(value) ? value
      : Number.isSafeInteger(value) && value > 0 ? String(value) : '';
    if (!uid) return { kind: 'skipped', message: '⏭️ 站点未返回可核验 UID，保留按会话去重' };
    duplicate = verifiedUids.has(uid);
    verifiedUids.add(uid);
    if (duplicate) return { kind: 'skipped', message: '⏭️ 与已处理账号重复' };
    const safeName = safeResponseText(info?.user_basic?.user_name, secrets);
    return { message: `✅ 官方账号已确认${safeName ? ` · ${safeName.slice(0, 60)}` : ` · UID 尾号 ${uid.slice(-4)}`}` };
  });
  await stage('每日签到', async () => {
    if (dryRun) return { kind: 'skipped', message: '⏭️ 预演，计划确认今日状态并仅在未签到时签到' };
    // A denied request never switches to another configured authorization route.
    const profile = browser || legacy || maintained || jj;
    const status = await read(profile, 'status');
    if (typeof status !== 'boolean') throw new TaskError('签到状态字段异常，未提交签到');
    if (status) {
      signConfirmed = true;
      return { kind: 'alreadyComplete', message: '☑️ 今日已签到' };
    }
    let signed;
    try {
      signed = await read(profile, 'checkIn');
    } catch (error) {
      if (error instanceof AccessRestricted) throw error;
      if (await read(profile, 'status') === true) {
        signConfirmed = true;
        return { kind: 'alreadyComplete', message: '☑️ 提交回执不明，回读确认今日已签到' };
      }
      throw new TaskError('签到结果未确认，本轮没有重复提交');
    }
    const rewards = [];
    const earned = integerCount(signed?.incr_point);
    const balance = integerCount(signed?.sum_point);
    if (earned !== null) rewards.push(`获得矿石 ${earned}`);
    if (balance !== null) rewards.push(`矿石总数 ${balance}`);
    if (await read(profile, 'status') !== true) throw new TaskError('签到后状态未确认，本轮没有重复提交');
    signConfirmed = true;
    newlySigned = true;
    return { message: ['✅ 今日签到成功，已核验状态', ...rewards].join('，') };
  });
  const legacyLucky = legacy?.dip && (dryRun || signConfirmed) ? legacy : undefined;
  const canonicalLucky = canonical?.dip ? canonical : undefined;
  let dipProfile = canonicalLucky || legacyLucky;
  if (legacyLucky?.luckySource === 'manual-json' && canonicalLucky?.luckySource !== 'configured') {
    dipProfile = legacyLucky;
  }
  async function dipStage() {
    await stage('沾喜气', async stageLog => {
      if (!dryRun && !signConfirmed) return { kind: 'skipped', message: '⏭️ 签到未确认，未提交可选操作' };
      const profile = dipProfile;
      if (!profile) return { kind: 'skipped', message: legacy?.dip ? '⏭️ 签到尚未确认' : '⏭️ 开关未开启' };
      const fromLegacy = profile === legacy;
      const { luckySource, smallFallback } = profile;
      const plan = luckySource === 'global'
        ? (smallFallback ? '获取中奖记录并在主列表为空时查备用记录后' : '获取中奖记录后')
        : '使用配置的历史记录';
      if (dryRun) return { kind: 'skipped', message: `⏭️ 预演，计划${plan}沾喜气` };
      let { historyId } = profile;
      if (luckySource === 'global') {
        const history = await read(profile, 'history', fromLegacy || profile === browser ? { page_no: 1, page_size: 5 } : undefined);
        historyId = verifiedHistory(history, fromLegacy);
        if (!historyId && smallFallback) {
          stageLog('主中奖列表为空，查询备用中奖记录');
          historyId = verifiedHistory(await read(profile, 'smallHistory'), true);
        }
        if (!historyId) return { kind: 'skipped', message: '⏭️ 没有可用的公开中奖记录' };
        stageLog('已确认有效中奖记录');
      }
      const data = await read(profile, 'dip', undefined, { ...profile, historyId });
      const gain = fromLegacy ? integerCount(data?.dip_value) : (number(data?.dip_value) ? data.dip_value : null);
      if (fromLegacy && [true, 1, '1'].includes(data?.has_dip)) {
        return { kind: 'alreadyComplete', message: '☑️ 今日已沾过喜气' };
      }
      if (!fromLegacy && luckySource === 'global' && gain === null) throw new TaskError('沾喜气幸运值字段异常');
      return { message: `✅ 沾喜气业务成功${gain === null ? '' : `，本次幸运值 ${gain}`}` };
    });
  }
  const dipBeforeDraw = Boolean(canonical && (!dipProfile || dipProfile !== legacy));
  if (dipBeforeDraw) await dipStage();
  await stage('查询免费抽奖次数', async () => {
    if (standaloneJj) return { kind: 'skipped', message: '⏭️ 旧 JJ 账号只在抽奖前确认免费次数' };
    if (!canonical && !legacy.queryFreeCount) return { kind: 'skipped', message: '⏭️ 开关未开启' };
    if (!canonical && legacy.lottery) return { kind: 'skipped', message: '⏭️ 由免费抽奖阶段核验次数' };
    if (dryRun) return { kind: 'skipped', message: '⏭️ 预演，计划查询免费抽奖次数，不模拟业务成功' };
    const profile = canonical || legacy;
    freeCount = verifiedFreeCount(await read(profile, 'free'), profile);
    if (freeCount === null) throw new TaskError('免费次数字段异常');
    return { message: `✅ 免费抽奖次数 ${freeCount}` };
  });
  await stage('免费抽奖', async stageLog => {
    const jjEligible = jj?.lottery && (dryRun || newlySigned);
    const profile = (legacy?.lottery && (dryRun || signConfirmed) ? legacy : undefined) ||
      (maintained?.lottery ? maintained : (jjEligible ? jj : undefined));
    if (!dryRun && !signConfirmed) return { kind: 'skipped', message: '⏭️ 签到尚未确认' };
    if (!profile) return { kind: 'skipped', message: legacy?.lottery ? '⏭️ 签到尚未确认' : '⏭️ 开关未开启' };
    const { drawLimit } = profile;
    if (dryRun) return { kind: 'skipped', message: `⏭️ 预演，计划核验免费次数，最多抽奖 ${drawLimit} 次` };
    if (profile === jj || (freeCount === null && profile === legacy)) {
      freeCount = verifiedFreeCount(await read(profile, 'free'), profile);
      if (freeCount === null) throw new TaskError('免费次数字段异常，未提交抽奖');
    }
    if (freeCount === null) return { kind: 'skipped', message: '⏭️ 免费次数查询失败，禁止抽奖' };
    if (freeCount === 0) return { kind: 'skipped', message: '⏭️ 无免费次数，未提交抽奖' };
    const rewards = [];
    let previousCount = freeCount;
    const limit = Math.min(freeCount, drawLimit);
    try {
      for (let drawIndex = 1; drawIndex <= limit; drawIndex++) {
        if (drawIndex > 1) {
          const remaining = verifiedFreeCount(await read(profile, 'free'), profile);
          if (remaining === null) throw new TaskError('免费次数字段异常，停止追加抽奖');
          stageLog(`第 ${drawIndex} 次抽奖前确认免费次数 ${remaining}`);
          if (remaining === 0) break;
          if (remaining >= previousCount) throw new TaskError('免费次数未减少，停止追加抽奖');
          previousCount = remaining;
        }
        const data = await read(profile, 'lottery');
        if ((profile === canonical || profile === jj) && (typeof data?.lottery_name !== 'string' || !data.lottery_name.trim())) {
          throw new TaskError('抽奖结果字段异常');
        }
        const prize = typeof data?.lottery_name === 'string' && data.lottery_name.length <= 100
          ? safeResponseText(data.lottery_name, secrets) : '';
        const gain = integerCount(data?.draw_lucky_value);
        const detail = `第 ${drawIndex} 抽${prize ? `，奖品 ${prize}` : ''}${gain === null ? '' : `，增加幸运值 ${gain}`}`;
        rewards.push(detail);
        stageLog(detail);
      }
    } catch (error) {
      if (!rewards.length || error instanceof AccessRestricted) throw error;
      const reason = error instanceof TaskError ? error.message : '抽奖未完成';
      throw new TaskError(`${reason}，已核验 ${rewards.length} 抽，${rewards.join('；')}`);
    }
    return { message: `✅ 免费次数核验通过，抽奖成功 ${rewards.length} 次，${rewards.join('；')}` };
  });
  if (!dipBeforeDraw) await dipStage();
  await stage('收集 Bug', async stageLog => {
    if (!legacy?.bugfix && !browser?.bugfix) return { kind: 'skipped', message: '⏭️ 开关未开启' };
    if (dryRun) return { kind: 'skipped', message: '⏭️ 预演，计划查询待领取 Bug 并在次数限制内领取' };
    if (!signConfirmed) return { kind: 'skipped', message: '⏭️ 签到尚未确认' };
    if (browser?.bugfix) {
      const entries = await read(browser, 'pendingBugs');
      if (!Array.isArray(entries)) throw new TaskError('未收集 Bug 列表格式异常');
      if (!entries.length) return { kind: 'alreadyComplete', message: '☑️ 没有待领取的 Bug' };
      const type = entries[0]?.bug_type;
      if (!bugField(type)) throw new TaskError('Bug 类型字段异常');
      await read(browser, 'collectBug', { bug_type: type });
      const after = await read(browser, 'pendingBugs');
      if (!Array.isArray(after) || after.some(item => item?.bug_type === type)) throw new TaskError('Bug 回读未确认');
      return { message: '✅ 已领取一项 Bug 并回读确认' };
    }
    return collectBugs((key, body) => read(legacy, key, body), stageLog);
  });
  await stage('签到天数', async () => {
    if (!maintained) return { kind: 'skipped', message: '⏭️ 旧版未启用签到天数查询' };
    if (dryRun) return { kind: 'skipped', message: '⏭️ 预演，计划读取连续和累计签到天数' };
    const counts = await read(canonical, 'counts');
    if (!counts || !number(counts.cont_count) || !number(counts.sum_count)) throw new TaskError('签到天数字段异常');
    return { message: `✅ 连续 ${counts.cont_count} 天，累计 ${counts.sum_count} 天` };
  });
  await stage('当前矿石', async () => {
    if (!maintained && !legacy?.queryStats) return { kind: 'skipped', message: '⏭️ 开关未开启' };
    if (dryRun) return { kind: 'skipped', message: '⏭️ 预演，计划读取矿石余额' };
    const data = await read(canonical || legacy, 'points');
    const points = canonical ? (number(data) ? data : null) : (integerCount(data) ?? integerCount(data?.sum_point));
    if (points === null) throw new TaskError('矿石余额字段异常');
    return { message: `✅ 当前矿石 ${points}` };
  });
  await stage('幸运值', async () => {
    if (browser && !browser.luckyQuery) return { kind: 'skipped', message: '⏭️ 旧幸运值查询已关闭' };
    if (!maintained && !legacy?.queryStats) return { kind: 'skipped', message: '⏭️ 开关未开启' };
    if (dryRun) return { kind: 'skipped', message: '⏭️ 预演，计划读取幸运值' };
    const lucky = await read(canonical || legacy, 'lucky');
    const value = canonical ? (number(lucky?.total_value) ? lucky.total_value : null) : integerCount(lucky?.total_value);
    if (value === null) throw new TaskError('幸运值字段异常');
    return { message: `✅ 累计幸运值 ${value}/6000` };
  });
  stats.durationMs = Date.now() - begin;
  stats.status = stats.failed ? 'failure' : dryRun ? 'dry-run' : duplicate ? 'skipped' : 'success';
  log(`账号 ${index} 统计 总任务 ${stats.total}，成功 ${stats.success}，已完成 ${stats.alreadyComplete}，跳过 ${stats.skipped}，失败 ${stats.failed}，耗时 ${stats.durationMs}ms`);
  return { stats, valid };
}
function notifySelected() {
  const mode = (process.env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase() || 'auto';
  if (disabledValues.includes(mode)) return false;
  if (enabledValues.includes(mode)) return true;
  if (mode !== 'auto') return false;
  if (process.env.QINGLONG_NOTIFY_SCRIPTS === undefined) return true;
  const selectors = (process.env.QINGLONG_NOTIFY_SCRIPTS || '').split(/[,;\s]+/).filter(Boolean);
  const current = __filename.replace(/\\/g, '/');
  const names = [CATALOG, '0e52328dae82c7d9', 'task_0e52328d.py', 'scripts/task_0e52328d.py', 'f86741e6210934e9', 'sudojia_juejin.js', 'scripts/sudojia_juejin.js', 'c2801fee6b1b75bf', 'task_c2801fee.py', 'scripts/task_c2801fee.py', '012f027cd2f3c11b', '428b6cfe6c4ed62e', '05d13c6c34361c4d',
    'task_428b6cfe.js', 'scripts/task_428b6cfe.js', 'task_05d13c6c', 'task_05d13c6c.js', 'scripts/task_05d13c6c.js',
    'juejin.js', 'scripts/juejin.js', path.basename(__filename), 'auto_juejin.js', 'scripts/auto_juejin.js', current];
  return selectors.some(selector => {
    const escaped = selector.split(/([*?])/).map(part => {
      if (part === '*') return '.*';
      if (part === '?') return '.';
      return part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    }).join('');
    const pattern = new RegExp(`^${escaped}$`);
    return names.some(name => pattern.test(name) || (selector.includes('/') && current.endsWith(`/${selector}`)));
  });
}
function formatTaskCounts(counts) {
  return `成功 ${counts.success}｜已完成 ${counts.already_complete}｜跳过 ${counts.skipped}｜失败 ${counts.failed}`;
}
function notificationBody(summary, configurationError) {
  const statusLabel = {
    success: '成功', 'dry-run': '预演通过', 'partial-failure': '部分失败', failure: '失败', 'configuration-error': '配置错误'
  };
  const lines = [
    `账号总数 ${summary.accounts}｜成功 ${summary.success}｜失败 ${summary.failed}｜预演 ${summary.dryRunAccounts}｜${statusLabel[summary.status]}`
  ];
  for (const [name, counts] of Object.entries(summary.task_details)) lines.push(`${name}｜${formatTaskCounts(counts)}`);
  if (configurationError) lines.push(`全局配置｜${configurationError}`);
  for (const { account, tasks } of summary.results) {
    for (const { name, status, detail } of tasks) {
      if ((status === 'skipped' && detail === '⏭️ 开关未开启') || (status === 'success' && name === '凭据格式检查')) continue;
      lines.push(`账号 ${account}｜${name}｜${detail}`);
    }
  }
  return lines.join('\n');
}
async function notify(body, dryRun) {
  if (dryRun) return 'dry-run-suppressed';
  if (!notifySelected()) return 'disabled';
  const qlApi = globalThis.QLAPI;
  if (typeof qlApi?.systemNotify === 'function') {
    let timer;
    try {
      const timeout = new Promise((_, reject) => {
        timer = setTimeout(() => reject(new TaskError('青龙通知超时')), 10000);
      });
      const result = await Promise.race([qlApi.systemNotify({ title: TITLE, content: body }), timeout]);
      return result === false || (Number.isInteger(result?.code) && ![0, 200].includes(result.code)) ? 'failed' : 'sent';
    } catch {
      return 'failed';
    } finally {
      clearTimeout(timer);
    }
  }
  const candidates = [
    process.env.QINGLONG_NOTIFY_DIR && path.resolve(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'),
    '/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js'
  ].filter(Boolean);
  for (const file of new Set(candidates)) {
    if (!fs.existsSync(file)) continue;
    const result = await sendNotificationFile(file, body);
    if (result !== 'unavailable') return result;
  }
  log('⚠️ 通知组件不可用，保留业务退出码');
  return 'unavailable';
}

function notifyServerChan(key, summary, footer) {
  if (!/^[A-Za-z0-9_-]{1,150}$/.test(key)) return Promise.resolve('configuration-error');
  // Server酱 Turbo public SendKey API accepts form fields title and desp.
  const form = new URLSearchParams({
    title: TITLE,
    desp: `状态 ${summary.status}；账号 ${summary.accounts}；完成 ${summary.success}；失败 ${summary.failed}\n${footer}`,
  }).toString();
  return new Promise(resolve => {
    let request;
    const timer = setTimeout(() => { request?.destroy(); resolve('failed'); }, 8000);
    const finish = result => { clearTimeout(timer); resolve(result); };
    try {
      request = https.request(new URL(`https://sctapi.ftqq.com/${key}.send`), {
        method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded', 'Content-Length': Buffer.byteLength(form) },
      }, response => {
        if (response.statusCode !== 200) { response.destroy(); finish('failed'); return; }
        let received = '';
        response.setEncoding('utf8');
        response.on('data', chunk => {
          received += chunk;
          if (received.length > 16384) { response.destroy(); finish('failed'); }
        });
        response.on('error', () => finish('failed'));
        response.on('aborted', () => finish('failed'));
        response.on('end', () => {
          try { finish(JSON.parse(received)?.code === 0 ? 'sent' : 'failed'); }
          catch { finish('failed'); }
        });
      });
      request.on('error', () => finish('failed'));
      request.end(form);
    } catch {
      finish('failed');
    }
  });
}

function sendNotificationFile(file, body) {
  // 隔离组件异常和挂起，子进程输出不进入日志，摘要通过标准输入传入。
  const env = { ...process.env };
  for (const key of credentialKeys) delete env[key];
  return new Promise(resolve => {
    const child = spawn(process.execPath, ['-e', `
      const { pathToFileURL } = require('node:url');
      let input = '';
      process.stdin.on('data', chunk => input += chunk);
      process.stdin.on('end', async () => {
        try {
          const [file, title, body] = JSON.parse(input);
          let notifier;
          try { notifier = require(file); }
          catch (error) {
            if (error.code !== 'ERR_REQUIRE_ESM') throw error;
            notifier = await import(pathToFileURL(file).href);
          }
          const send = notifier.sendNotify ?? notifier.default?.sendNotify ?? notifier.default ?? notifier;
          if (typeof send !== 'function') process.exit(3);
          process.exit(await send(title, body) === false ? 1 : 0);
        } catch { process.exit(1); }
      });
    `], { env, stdio: ['pipe', 'ignore', 'ignore'] });
    const timer = setTimeout(() => child.kill('SIGKILL'), 20000);
    let settled = false;
    function finish(status) {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve(status);
    }
    child.on('error', () => finish('failed'));
    child.on('close', code => finish(code === 0 ? 'sent' : code === 3 ? 'unavailable' : 'failed'));
    child.stdin.on('error', () => {});
    child.stdin.end(JSON.stringify([file, TITLE, body]));
  });
}

function optionalSwitch(env, name) {
  const value = (env[name] || '').trim().toLowerCase();
  if (!value || disabledValues.includes(value)) return false;
  if (enabledValues.includes(value)) return true;
  throw new TaskError(`${name} 必须设置为有效布尔值`);
}

function canonicalSettings(env) {
  const tasks = env.JUEJIN_TASKS === undefined ? [] : env.JUEJIN_TASKS.split(',').map(value => value.trim());
  if (tasks.some(value => !['signin', 'lucky', 'draw'].includes(value))) throw new TaskError('JUEJIN_TASKS 包含未知任务');
  for (const name of ['JUEJIN_DIP_LUCKY', 'JUEJIN_FREE_LOTTERY']) {
    if (env[name] === undefined) continue;
    const value = env[name].toLowerCase();
    if (![...enabledValues, ...disabledValues].includes(value)) throw new TaskError(`${name} 的开关值无效`);
  }
  const dip = isEnabled(env.JUEJIN_DIP_LUCKY) || tasks.includes('lucky');
  const lottery = isEnabled(env.JUEJIN_FREE_LOTTERY) || tasks.includes('draw');
  const historyId = (env.JUEJIN_LOTTERY_HISTORY_ID || '').trim();
  const luckySource = env.JUEJIN_LUCKY_SOURCE ?? (tasks.includes('lucky') && !historyId ? 'global' : 'configured');
  if (!['configured', 'global'].includes(luckySource)) throw new TaskError('JUEJIN_LUCKY_SOURCE 的来源值无效');
  if (dip && luckySource === 'configured' && !/^\d+$/.test(historyId)) {
    throw new TaskError('请提供数字形式的 JUEJIN_LOTTERY_HISTORY_ID');
  }
  return { dip, lottery, historyId, luckySource, drawLimit: 1 };
}

function legacySettings(env) {
  const lottery = optionalSwitch(env, 'JUEJIN_FREE_DRAW');
  const requestedLimit = (env.JUEJIN_FREE_DRAW_LIMIT || '').trim() || '1';
  if (lottery && !/^(?:[1-9]|10)$/.test(requestedLimit)) throw new TaskError('JUEJIN_FREE_DRAW_LIMIT 必须是 1 至 10 的整数');
  const historyId = (env.JUEJIN_LUCKY_HISTORY_ID || '').trim();
  if (historyId && !validIncomingHistory(historyId)) {
    throw new TaskError('JUEJIN_LUCKY_HISTORY_ID 必须是最多 24 位的十进制正整数');
  }
  const luckyAuto = !historyId && optionalSwitch(env, 'JUEJIN_LUCKY_AUTO');
  const smallFallback = luckyAuto && optionalSwitch(env, 'JUEJIN_LUCKY_SMALL_FALLBACK');
  return { lottery, drawLimit: lottery ? Number(requestedLimit) : 1,
    dip: Boolean(historyId || luckyAuto), historyId, luckySource: historyId ? 'manual-json' : 'global', smallFallback,
    bugfix: optionalSwitch(env, 'JUEJIN_BUGFIX'), queryFreeCount: optionalSwitch(env, 'JUEJIN_QUERY_FREE_COUNT'),
    queryStats: optionalSwitch(env, 'JUEJIN_QUERY_STATS') };
}

function loadSettings(loader, env) {
  try { return loader(env); }
  catch (error) { return { error: error instanceof TaskError ? error.message : '读取配置失败' }; }
}

function legacySummary(summary) {
  const names = [
    ['凭据格式检查', '检查参数'], ['每日签到', '签到'], ['查询免费抽奖次数', '查询免费抽奖次数'],
    ['免费抽奖', '免费抽奖'], ['沾喜气', '沾喜气'], ['收集 Bug', '收集 Bug'],
    ['当前矿石', '查询矿石余额'], ['幸运值', '查询幸运值']
  ];
  const steps = { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failure: 0 };
  const stepKeys = { success: 'success', already_complete: 'alreadyComplete', skipped: 'skipped', failed: 'failure' };
  const taskDetails = Object.fromEntries(names.map(([, name]) => [name, { success: 0, already_complete: 0, skipped: 0, failed: 0 }]));
  const accountResults = summary.results.map(({ account, tasks }) => {
    const byName = Object.fromEntries(tasks.map(task => [task.name, task]));
    return { index: account, tasks: names.map(([currentName, name]) => {
      const { status, detail } = byName[currentName] || { status: 'skipped', detail: '账号配置无效' };
      steps.total++;
      steps[stepKeys[status]]++;
      taskDetails[name][status]++;
      return { name, status, detail };
    }) };
  });
  const notifications = { disabled: '已关闭', 'dry-run-suppressed': '已生成预演摘要，未外发',
    sent: '已交由青龙通知', failed: '⚠️ 青龙通知失败', unavailable: '⚠️ 青龙通知入口不可用' };
  return { task: TITLE, status: summary.status, mode: summary.mode, accountTotal: summary.accounts,
    accountSuccess: summary.accounts - summary.failed, accountFailed: summary.failed,
    steps, startTime: summary.startTime, task_details: taskDetails, account_results: accountResults,
    notification: notifications[summary.notification], finishTime: summary.finishedAt, durationMs: summary.durationMs };
}

async function run(legacyOnly = false) {
  const started = Date.now();
  const drySwitch = (process.env.JUEJIN_DRY_RUN || '').trim().toLowerCase();
  const jjDrySwitch = (process.env.JJ_DRY_RUN || '').trim().toLowerCase();
  const dryRun = isDryRun(drySwitch) || isDryRun(jjDrySwitch);
  const { groups, rows } = accountsFrom(process.env, legacyOnly);
  const hasCanonical = groups.some(group => group.canonical || group.browser || group.jj);
  const hasJj = groups.some(group => group.jj?.valid);
  const settings = { canonical: loadSettings(canonicalSettings, process.env), legacy: loadSettings(legacySettings, process.env),
    browser: loadSettings(env => ({ ...canonicalSettings({ ...env,
      JUEJIN_LUCKY_SOURCE: env.JUEJIN_LUCKY_SOURCE ?? (env.JUEJIN_LOTTERY_HISTORY_ID ? 'configured' : 'global'),
    }), bugfix: optionalSwitch(env, 'JUEJIN_BUGFIX') || optionalSwitch(env, 'JUEJIN_BUG_FIX'),
      luckyQuery: env.JUEJIN_LUCKY_QUERY === undefined || optionalSwitch(env, 'JUEJIN_LUCKY_QUERY'),
    }), process.env),
    jj: loadSettings(env => ({ lottery: optionalSwitch(env, 'JJ_LOTTERY'), drawLimit: 1 }), process.env) };
  qinglongReadableLog(`========== ${TITLE} ==========`);
  log(`开始时间｜${new Date(started).toISOString()}`);
  log(`运行模式｜${dryRun ? '断网预演' : '正式执行'}`);
  log(`账号数量｜${groups.length}`);
  log('阶段 0 参数检查');
  let configurationError = '';
  if (!groups.length) configurationError = '账号变量缺失或为空，请检查 JUEJIN_COOKIE、JJ_COOKIE 或兼容输入';
  if ((drySwitch || (hasCanonical && process.env.JUEJIN_DRY_RUN !== undefined)) &&
      ![...enabledValues, ...disabledValues].includes(drySwitch)) {
    configurationError = 'JUEJIN_DRY_RUN 的开关值无效';
  }
  if (jjDrySwitch && ![...enabledValues, ...disabledValues].includes(jjDrySwitch)) {
    configurationError = 'JJ_DRY_RUN 的开关值无效';
  }
  const notifySwitch = (process.env.QINGLONG_NOTIFY || '').trim().toLowerCase();
  if (hasCanonical && notifySwitch && !['auto', ...enabledValues, ...disabledValues].includes(notifySwitch)) {
    configurationError = 'QINGLONG_NOTIFY 的开关值无效';
  }
  const secrets = rows.flatMap(({ cookie, uuid, signature, browserQuery }) => [uuid, signature,
    ...(browserQuery ? [browserQuery.uuid, browserQuery.msToken, browserQuery.a_bogus] : []),
    ...(typeof cookie === 'string' ? [cookie.trim(), ...cookie.split(';').map(part => part.slice(part.indexOf('=') + 1).trim())] : [])
  ]).concat(settings.canonical.historyId, settings.legacy.historyId).filter(value => typeof value === 'string' && value);
  const results = [];
  let validAccounts = 0;
  if (configurationError) {
    log(`阶段 0 参数检查｜❌ ${configurationError}`);
  }
  const activeSettings = configurationError
    ? { canonical: { error: configurationError }, browser: { error: configurationError }, legacy: { error: configurationError }, jj: { error: configurationError } } : settings;
  const verifiedUids = new Set();
  for (const [index, group] of groups.entries()) {
    const { stats, valid } = await runAccount(group, index + 1, activeSettings, dryRun, secrets, verifiedUids);
    results.push(stats);
    log(`📊 账号进度 ${index + 1}/${groups.length} (${(100 * (index + 1) / groups.length).toFixed(1)}%)`);
    validAccounts += Number(valid);
  }
  const failed = results.filter(item => item.failed > 0).length;
  const success = results.filter(item => item.status === 'success').length;
  const status = configurationError || (legacyOnly && !validAccounts) ? 'configuration-error'
    : failed ? (results.some(item => !item.failed) ? 'partial-failure' : 'failure')
      : dryRun ? 'dry-run' : 'success';
  const taskDetails = Object.fromEntries(taskNames.map(name => [name, { success: 0, already_complete: 0, skipped: 0, failed: 0 }]));
  for (const { tasks } of results) {
    for (const { name, status: outcome } of tasks) taskDetails[name][outcome]++;
  }
  const summary = {
    name: TITLE, status, mode: dryRun ? 'dry-run' : 'live', accounts: groups.length,
    success, failed, skippedAccounts: results.filter(item => item.status === 'skipped').length, dryRunAccounts: results.filter(item => item.status === 'dry-run').length,
    configurationError: Boolean(configurationError), results, task_details: taskDetails,
    startTime: new Date(started).toISOString()
  };
  const { text: footer } = await qinglongRandomText({ dryRun: dryRun || Boolean(configurationError), timeoutMs: 3000 });
  try {
    const body = notificationBody(summary, configurationError) + '\n' + footer;
    if (dryRun) log(`通知预演\n${body}`);
    else log(`通知摘要 ${body.split('\n', 1)[0]}`);
    const browserOnly = groups.length > 0 && groups.every(group => group.browser && !group.canonical && !group.legacy && !group.jj);
    summary.notification = browserOnly && process.env.JUEJIN_NOTIFY === 'false' ? 'disabled' : await notify(body, dryRun);
    const serverKey = (process.env.SERVER_KEY || '').trim();
    if (!dryRun && hasJj && !settings.jj.error && serverKey && notifySelected()) {
      summary.serverChan = await notifyServerChan(serverKey, summary, footer);
    }
  } catch { summary.notification = 'failed'; }
  summary.durationMs = Date.now() - started;
  summary.finishedAt = new Date().toISOString();
  qinglongReadableLog('----------------------------------------');
  log(`任务统计 账号 ${summary.accounts}，成功 ${success}，失败 ${failed}，预演 ${summary.dryRunAccounts}`);
  const counts = Object.fromEntries(Object.values(taskStatus).map(key => [key, 0]));
  for (const stageCounts of Object.values(taskDetails)) {
    for (const key of Object.keys(counts)) counts[key] += stageCounts[key];
  }
  log(`子任务统计 总任务 ${Object.values(counts).reduce((sum, count) => sum + count, 0)}｜${formatTaskCounts(counts)}`);
  for (const [name, stageCounts] of Object.entries(taskDetails)) log(`${name}｜${formatTaskCounts(stageCounts)}`);
  if (summary.notification === 'failed') log('⚠️ 青龙通知发送失败，保留业务退出码');
  log(`通知状态 ${summary.notification}，总耗时 ${summary.durationMs}ms，完成时间 ${summary.finishedAt}`);
  log(`最终状态 ${status}${status === 'success' ? ' 掘金任务全部完成' : status === 'dry-run' ? ' DRY_RUN_OK' : ''}`);
  const result = legacyOnly ? legacySummary(summary) : summary;
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify(result)}`);
  qinglongReadableLog(footer);
  return result;
}

const FRIENDS_MAIN = 'https://api.juejin.cn';
const IMAGEX = 'https://imagex.bytedanceapi.com/';
const FRIENDS_LIMIT = 5_000_000;
const FRIENDS_TITLE = '掘金好好生活计划打卡';
const FRIENDS_STAGES = ['校验本人 Cookie', '核验登录身份', '检查今日发布记录', '生成公开文案', '准备配图', '发布活动沸点'];

function friendsRequest(url, method, { headers = {}, body, limit = 2_000_000, empty = false } = {}) {
  const target = new URL(url);
  if (target.protocol !== 'https:' || target.username || target.password || target.port ||
      !/(^|\.)(?:juejin\.cn|bytedanceapi\.com|byteimg\.com|volces\.com|bytecdn\.cn)$/.test(target.hostname)) {
    throw new TaskError('请求目标不是已知的掘金或 ImageX 服务');
  }
  return new Promise((resolve, reject) => {
    let timer;
    const failure = error => { clearTimeout(timer); reject(error); };
    const req = https.request(target, { method, headers: { Accept:'application/json', ...headers,
      ...(body === undefined ? {} : { 'Content-Length': Buffer.byteLength(body) }) } }, response => {
      const status = response.statusCode;
      if ([401, 403, 412, 418, 429, 451].includes(status) || (status >= 300 && status < 400)) {
        failure(new AccessRestricted(`服务要求登录、验证或降低频率（HTTP ${status}）`));
        response.destroy();
        return;
      }
      if (status !== 200) {
        failure(new TaskError(`站点返回 HTTP ${status}`));
        response.destroy();
        return;
      }
      const chunks = [];
      let size = 0;
      response.on('data', chunk => {
        size += chunk.length;
        if (size <= limit) chunks.push(chunk);
        else { failure(new TaskError('响应超过大小限制')); response.destroy(); }
      });
      response.on('error', () => failure(new TaskError('响应读取失败')));
      response.on('aborted', () => failure(new TaskError('响应提前结束')));
      response.on('end', () => {
        clearTimeout(timer);
        const text = Buffer.concat(chunks).toString('utf8');
        if (!text.trim() && empty) { resolve({}); return; }
        let result;
        try { result = JSON.parse(text); }
        catch {
          reject(RESTRICTED_MESSAGE.test(text) ? new AccessRestricted('服务要求在官网完成验证')
            : new TaskError('响应格式异常'));
          return;
        }
        if (!result || typeof result !== 'object' || Array.isArray(result)) {
          reject(new TaskError('站点未返回对象回执'));
          return;
        }
        const code = result.err_no ?? result.code;
        const explicit = [401, 403, 412, 418, 429, 451].includes(Number(code));
        if (explicit || [result.err_msg, result.message, result.error?.message].some(
          message => typeof message === 'string' && RESTRICTED_MESSAGE.test(message))) {
          reject(new AccessRestricted('服务要求在官网登录或验证，当前账号停止'));
          return;
        }
        resolve(result);
      });
    });
    req.on('error', () => failure(new TaskError('请求未能确认，请检查网络和服务状态')));
    timer = setTimeout(() => { failure(new TaskError('请求超时')); req.destroy(); }, 15000);
    req.end(body);
  });
}

function friendsAccepted(payload) {
  if (payload.err_no !== 0) throw new TaskError('站点未明确确认业务成功');
  return payload.data;
}

function imagexHeaders(query, token) {
  const crypto = require('node:crypto');
  const date = new Date().toISOString().replace(/[:-]|\.\d{3}/g, '');
  const descriptors = ['cn-north-1', 'imagex', 'aws4_request'];
  const day = date.slice(0, 8);
  const scope = [day, ...descriptors].join('/');
  const signed = 'x-amz-date;x-amz-security-token';
  const hash = value => crypto.createHash('sha256').update(value).digest('hex');
  const hmac = (key, value) => crypto.createHmac('sha256', key).update(value).digest();
  const signedHeaders = `x-amz-date:${date}\nx-amz-security-token:${token.SessionToken}\n`;
  const request = ['GET', '/', query, signedHeaders, signed, hash('')].join('\n');
  const signingKey = [day, ...descriptors].reduce(hmac, `AWS4${token.SecretAccessKey}`);
  const signature = hmac(signingKey, ['AWS4-HMAC-SHA256', date, scope, hash(request)].join('\n')).toString('hex');
  return { 'x-amz-date': date, 'x-amz-security-token': token.SessionToken,
    Authorization: `AWS4-HMAC-SHA256 Credential=${token.AccessKeyId}/${scope}, SignedHeaders=${signed}, Signature=${signature}` };
}

function imageChecksum(buffer) {
  let crc = -1;
  for (const octet of buffer) {
    crc ^= octet;
    for (let bit = 0; bit < 8; bit++) crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0);
  }
  return ((crc ^ -1) >>> 0).toString(16).padStart(8, '0');
}

async function friendsImage(cookie, filename) {
  if (!path.isAbsolute(filename)) throw new TaskError('配图须使用本人有权发布的绝对文件路径');
  const handle = await fs.promises.open(filename, 'r');
  let image;
  try {
    const stats = await handle.stat();
    if (!stats.isFile() || stats.size < 12 || stats.size > FRIENDS_LIMIT) throw new TaskError('图片文件大小须在 5 MB 以内');
    const data = Buffer.alloc(FRIENDS_LIMIT + 1);
    const { bytesRead } = await handle.read(data, 0, data.length, 0);
    image = data.subarray(0, bytesRead);
    if (bytesRead !== stats.size || (!image.subarray(0, 3).equals(Buffer.from([255, 216, 255])) &&
        !image.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10])) &&
        !(image.toString('ascii', 0, 4) === 'RIFF' && image.toString('ascii', 8, 12) === 'WEBP'))) {
      throw new TaskError('只接受读取完整的 JPEG、PNG 或 WebP 图片');
    }
  } finally { await handle.close(); }
  const access = friendsAccepted(await friendsRequest(`${FRIENDS_MAIN}/imagex/gen_token?client=web`, 'GET', { headers:{Cookie:cookie} }));
  const token = access?.token;
  if (!['AccessKeyId', 'SecretAccessKey', 'SessionToken'].every(field => typeof token?.[field] === 'string' &&
     /^[^\s\p{Cc}]{1,4096}$/u.test(token[field]))) throw new TaskError('站点未返回有效的本人临时上传授权');
  const query = new URLSearchParams({ Action:'ApplyImageUpload', ServiceId:'k3u1fbpfcp', Version:'2018-08-01',
    s:require('node:crypto').randomBytes(6).toString('hex') });
  query.sort();
  const serialized = query.toString();
  const session = await friendsRequest(`${IMAGEX}?${serialized}`, 'GET', { headers:imagexHeaders(serialized, token) });
  const address = session?.Result?.UploadAddress;
  const store = address?.StoreInfos?.[0];
  const host = address?.UploadHosts?.[0];
  if (typeof host !== 'string' || !/^[\w.-]+$/.test(host) || typeof store?.StoreUri !== 'string' ||
      !/^[-.\w/]{1,400}$/.test(store.StoreUri) || store.StoreUri.split('/').some(part => part === '.' || part === '..') || typeof store.Auth !== 'string' || !store.Auth) {
    throw new TaskError('站点未返回可核验的签名上传地址');
  }
  const upload = `https://${host}/${store.StoreUri}`;
  await friendsRequest(`${upload}?uploads`, 'POST', { empty:true, headers:{ Authorization:store.Auth } });
  await friendsRequest(upload, 'PUT', { body:image, empty:true, headers:{ Authorization:store.Auth,
    'Content-Type':'application/octet-stream', 'Content-Crc32':imageChecksum(image) } });
  const imageUrl = new URL('/imagex/get_img_url', FRIENDS_MAIN);
  imageUrl.searchParams.set('uri', store.StoreUri);
  const listed = friendsAccepted(await friendsRequest(imageUrl, 'GET'));
  const addressUrl = new URL(listed?.main_url);
  if (addressUrl.protocol !== 'https:' || addressUrl.username || addressUrl.password) {
    throw new TaskError('站点未返回有效图片地址');
  }
  return [addressUrl.href];
}

function friendsConfig(env) {
  const dry = ['JUEJIN_DRY_RUN', 'JUEJIN_FRIENDS_DRY_RUN'].map(name => optionalSwitch(env, name)).some(Boolean);
  const rows = (env.JUEJIN_FRIENDS_COOKIE || env.JUEJIN_COOKIE || '').split(/\r?\n/).map(item => item.trim()).filter(Boolean);
  if (!rows.length) throw new TaskError('好好生活模式需要配置本人掘金 Cookie');
  const theme = env.JUEJIN_FRIENDS_THEME_ID?.trim() || '7163537723910225960';
  const tag = env.JUEJIN_FRIENDS_THEME_TAG || 'JUEJIN FRIENDS 好好生活计划';
  const date = Object.fromEntries(new Intl.DateTimeFormat('en', { timeZone:'Asia/Shanghai', year:'numeric', month:'2-digit', day:'2-digit' })
    .formatToParts().map(({type, value}) => [type, value]));
  const today = `${date.year}${date.month}${date.day}`;
  const day = env.JUEJIN_FRIENDS_DAY || today;
  const text = env.JUEJIN_FRIENDS_TEXT || env.JUEJIN_FRIENDS_LOCAL_TEXT || '';
  if (!/^\d{4,24}$/.test(theme) || /[#\]\p{Cc}]/u.test(tag) || !tag.trim() || Array.from(tag).length > 75 ||
      /[\p{Cc}]/u.test(day) || !day.trim() || Array.from(day).length > 30 || Array.from(text).length > 200) {
    throw new TaskError('主题编号、标签、日期或指定文案格式有误');
  }
  const imageFile = env.JUEJIN_FRIENDS_IMAGE_FILE || '';
  const attach = env.JUEJIN_FRIENDS_UPLOAD_IMAGE === undefined ? Boolean(imageFile) : optionalSwitch(env, 'JUEJIN_FRIENDS_UPLOAD_IMAGE');
  const folder = env.JUEJIN_FRIENDS_STATE_DIR || path.join(env.QL_DIR || '/ql/data', 'config', 'juejin-friends');
  if (!path.isAbsolute(folder)) throw new TaskError('好好生活记录目录必须使用绝对路径');
  return { dry, rows, theme, tag, day, today, text, imageFile, attach, folder };
}

async function friendsState(settings, uid) {
  const file = require('node:crypto').createHash('sha256').update(`${uid}|${settings.theme}|${settings.today}`).digest('hex');
  await fs.promises.mkdir(settings.folder, { recursive:true, mode:0o700 });
  return path.join(settings.folder, file + '.json');
}

function postState(location) {
  try {
    const previous = JSON.parse(fs.readFileSync(location, 'utf8'));
    if (previous?.published === true) return '✅ 今日主题沸点已经发布';
    return '⏭️ 今日已有未确认的发布请求，未重复提交';
  } catch (error) {
    if (error?.code === 'ENOENT') return '';
    return '⏭️ 今日发布状态无法核对，未重复提交';
  }
}

async function reserveFriendsPost(location) {
  try {
    await fs.promises.writeFile(location, '{"published":false}\n', { flag:'wx', mode:0o600 });
    return true;
  } catch (error) {
    if (error.code === 'EEXIST') return false;
    throw new TaskError('未能保存私人去重记录，未提交发布');
  }
}

async function friendsAccount(index, row, settings, used, secrets) {
  const started = Date.now();
  const tasks = [];
  let next = 0;
  let hold = '';
  let cookie = row.replace(/#(?=[^#]*(?:msToken|a_bogus|uuid)=).*$/, '');
  const stage = async action => {
    const title = FRIENDS_STAGES[next++];
    const tick = Date.now();
    log(`🔄 账号 ${index} 阶段 ${next}/${FRIENDS_STAGES.length} · ${title}`);
    let status = 'skipped';
    let detail = hold || '断网预演未执行';
    let result;
    if (!hold && action) {
      try {
        const outcome = await action();
        status = outcome.status || 'success';
        detail = outcome.detail;
        result = outcome.value;
      } catch (error) {
        status = 'failed';
        detail = error instanceof TaskError ? error.message : '配置、文件或网络结果未确认';
        hold = detail;
      }
    }
    const icons = { success:'✅', already_complete:'☑️', skipped:'⏭️', failed:'❌' };
    const elapsedMs = Date.now() - tick;
    tasks.push({ name:title, status, detail, elapsedMs });
    log(`${icons[status]} ${title} · ${detail} · 耗时 ${elapsedMs} 毫秒`);
    return result;
  };
  log(`════ 账号 ${index}/${settings.rows.length} 开始 · 凭据已隐藏 ════`);
  await stage(() => {
    const session = cookie.split(';').map(part => part.trim()).find(part => /^(sessionid|sessionid_ss|sid_tt)=.+$/.test(part));
    if (!session || !validCookieHeader(cookie)) throw new TaskError('Cookie 未包含合法的本人登录会话');
    const key = session.slice(session.indexOf('=') + 1);
    if (used.has(key)) { hold = '同一账号会话已列出'; return { status:'skipped', detail:hold }; }
    used.add(key);
    return { detail:'已校验本人会话格式' };
  });
  const uid = await stage(settings.dry ? null : async () => {
    const info = friendsAccepted(await friendsRequest(`${FRIENDS_MAIN}/user_api/v1/user/get`, 'GET', { headers:{Cookie:cookie} }));
    const user = info?.user_id_str || info?.user_id;
    if (!(/^\d{1,24}$/.test(String(user)) && (typeof user === 'string' || Number.isSafeInteger(user)))) {
      throw new TaskError('站点未返回可核验的账号身份，略过公开发布');
    }
    const key = 'uid:' + user;
    if (used.has(key)) { hold = '同一官方账号已执行'; return { status:'skipped', detail:hold }; }
    used.add(key);
    const name = safeResponseText(info?.user_name, secrets).slice(0, 60);
    return { value:String(user), detail:`官方账号 ${name || `UID 尾号 ${String(user).slice(-4)}`}` };
  });
  const location = await stage(settings.dry ? null : async () => {
    const file = await friendsState(settings, uid);
    const state = postState(file);
    if (state) {
      hold = state;
      return { status:state.startsWith('✅') ? 'already_complete':'skipped', detail:state };
    }
    return { value:file, detail:'本日主题尚无本地发布记录' };
  });
  const publicText = await stage(async () => {
    if (settings.text) {
      if (secrets.some(value => value.length >= 4 && settings.text.includes(value))) throw new TaskError('正文含账号凭据');
      return { value:settings.text, detail:'保留显式配置的正文' };
    }
    const { text, error } = await qinglongRandomText({ dryRun:settings.dry, timeoutMs:3000,
      fallbacks:['每日打卡，好好生活。'], maxLength:200 });
    return { value:text, detail:error ? '使用共享本地文案' : '已取得共享随机文案' };
  });
  const pics = await stage(settings.dry ? null : async () => {
    if (!settings.attach || !settings.imageFile) return { status:'skipped', value:[], detail:'未指定本人有权发布的图片' };
    try {
      return { value:await friendsImage(cookie, settings.imageFile), detail:'配图上传回执已确认' };
    } catch (error) {
      if (error instanceof AccessRestricted) throw error;
      return { status:'skipped', value:[], detail:'配图未获确认，按原规则只发布文字' };
    }
  });
  await stage(settings.dry ? null : async () => {
    if (!await reserveFriendsPost(location)) return { status:'skipped', detail:'已有并发发布或历史记录' };
    const content = `[${settings.theme}#${settings.tag}#] ${publicText} day${settings.day}`;
    const response = await friendsRequest(`${FRIENDS_MAIN}/content_api/v1/short_msg/publish`, 'POST', {
      headers:{Cookie:cookie, 'Content-Type':'application/json'},
      body:JSON.stringify({ content, pic_list:pics || [], theme_id:settings.theme, sync_to_org:false }),
    });
    friendsAccepted(response);
    try { await fs.promises.writeFile(location, '{"published":true}\n', { mode:0o600 }); }
    catch { return { detail:'站点已确认发布，私人去重记录待核验' }; }
    return { detail:'公开活动沸点已获明确成功回执' };
  });
  const counts = Object.fromEntries(Object.values(taskStatus).map(state => [state, tasks.filter(item => item.status === state).length]));
  const elapsedMs = Date.now() - started;
  log(`📋 账号 ${index} 任务总数 ${tasks.length} · ${formatTaskCounts(counts)} · 耗时 ${elapsedMs} 毫秒`);
  log(`════ 账号 ${index} 结束 ════`);
  log(`📊 账号进度 ${index}/${settings.rows.length} (${(100 * index / settings.rows.length).toFixed(1)}%)`);
  return { account:index, tasks, counts, elapsedMs };
}

async function runFriends() {
  const startTime = new Date().toISOString();
  const started = Date.now();
  let settings;
  let configuration = '';
  try { settings = friendsConfig(process.env); }
  catch (error) { configuration = error instanceof TaskError ? error.message : '配置校验异常'; }
  const dry = !settings || settings.dry;
  log(`🕐 ${FRIENDS_TITLE} · 开始时间 ${startTime} · 运行模式 ${dry ? '断网预演':'正式执行'} · 计划账号 ${settings?.rows.length || 0}`);
  const used = new Set();
  const results = [];
  const secrets = (settings?.rows || []).flatMap(row => [row, ...row.split(';').map(part => part.trim().split('=').slice(1).join('='))]).filter(Boolean);
  for (const [index, row] of (settings?.rows || []).entries()) results.push(await friendsAccount(index + 1, row, settings, used, secrets));
  const failures = results.filter(row => row.counts.failed > 0).length;
  const completed = results.filter(row => row.tasks.at(-1)?.status === 'success').length;
  const already = results.filter(row => row.counts.already_complete > 0).length;
  const skipped = results.length - failures - completed - already;
  const taskStats = Object.fromEntries(Object.values(taskStatus).map(state => [state,
    results.reduce((total, row) => total + row.counts[state], 0)]));
  const status = configuration ? 'configuration-error' : failures ? completed ? 'partial-failure' : 'failure' :
    dry ? 'dry-run' : completed || already ? 'success' : 'skipped';
  const content = [`📊 账号总数 ${results.length} · 成功 ${completed} · 已完成 ${already} · 跳过 ${skipped} · 失败 ${failures}`,
    `📊 子任务总数 ${Object.values(taskStats).reduce((a,b)=>a+b,0)} · ${formatTaskCounts(taskStats)}`];
  if (configuration) content.push('❌ ' + configuration);
  for (const row of results) content.push(...row.tasks.map(item => `账号 ${row.account} · ${item.name} · ${item.detail} · ${item.elapsedMs} 毫秒`));
  const { text:footer } = await qinglongRandomText({dryRun:dry, timeoutMs:3000});
  const notification = await notify(content.join('\n') + '\n' + footer, dry);
  const finishedAt = new Date().toISOString();
  for (const line of content) log(line);
  log(`🏁 完成时间 ${finishedAt} · 耗时 ${Date.now() - started} 毫秒 · ${status} · ${notification}`);
  const exitCode = Number(Boolean(failures || configuration));
  const summary = { name:FRIENDS_TITLE, status, mode:dry ? 'dry-run':'live', accounts:results.length,
    success:completed, failed:failures, accountStatistics:{success:completed, already_complete:already, skipped, failed:failures},
    taskStatistics:taskStats, results, notification, startTime, finishedAt, durationMs:Date.now()-started, exitCode };
  qinglongReadableLog(`TASK_SUMMARY=${JSON.stringify(summary)}`);
  qinglongReadableLog(footer);
  return summary;
}

async function main() {
  const { status } = await run();
  const result = status === 'success' || status === 'dry-run';
  process.exitCode = result ? 0 : 1;
  return { result, msg: result ? (status === 'dry-run' ? '断网演练成功' : '任务成功') : '任务存在失败或配置错误' };
}
exports.main = main;
exports.signIn = async () => run(true);
exports.friends = runFriends;
if (require.main === module) {
  if (process.argv.includes('--friends')) runFriends().then(({exitCode}) => { process.exitCode = exitCode; });
  else main();
}
