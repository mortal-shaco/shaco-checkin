#!/usr/bin/env node
// name: 心喜签到
// cron: 20 1 * * *
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// SPDX-License-Identifier: MIT

// qinglong-node-checkin: begin
const {execFile} = require('node:child_process');
const {existsSync} = require('node:fs');
const https = require('node:https');
const path = require('node:path');

const TRUE_VALUES = new Set(['1', 'true', 'yes', 'on']);
const FALSE_VALUES = new Set(['', '0', 'false', 'no', 'off']);
const ICON = {success: '✅', alreadyComplete: '☑️', skipped: '⏭️', failed: '❌'};
const LABEL = {success: '成功', alreadyComplete: '已完成', skipped: '跳过', failed: '失败'};
const RUN_LABEL = {success: '成功', failure: '失败', 'partial-failure': '部分失败',
  'configuration-error': '配置错误', 'dry-run': '断网预演'};
const NOTICE_LABEL = {sent: '已发送', disabled: '已关闭', unavailable: '不可用', failed: '发送失败', 'dry-run': '断网预演'};
const SERVICE_LIMIT = /验证码|人机验证|安全验证|风控|请求频繁|操作频繁|稍后再试|captcha|too many requests/i;

class CheckinError extends Error {
  constructor(message, stop = false) {
    super(message);
    this.stop = stop;
  }
}

function publicIdentity(value, secrets) {
  if (typeof value !== 'string' && typeof value !== 'number') return '';
  const text = String(value);
  if (secrets.some(secret => text.includes(secret))) return '';
  return text.replace(/1[3-9]\d{9}|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}/g, '[联系方式已隐藏]')
    .replace(/(?:password|session|cookie|token|access-token)\s*[:=]\s*\S+/gi, '[凭据已隐藏]')
    .replace(/[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]/g, ' ').trim().slice(0, 100);
}

function numeric(value) {
  return typeof value === 'number' ? Number.isFinite(value) && value >= 0
    : typeof value === 'string' && /^\d+(?:\.\d+)?$/.test(value);
}

async function sendCheckinSummary(title, summary, dryRun, credentialName) {
  if (dryRun) return 'dry-run';
  if (!TRUE_VALUES.has((process.env.QINGLONG_NOTIFY || '').toLowerCase().trim())) return 'disabled';
  const dirs = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  const file = dirs.map(dir => path.resolve(dir, 'sendNotify.js')).find(existsSync);
  if (!file) return 'unavailable';
  const sender = 'const [file, title, body] = process.argv.slice(1); Promise.resolve().then(() => require(file).sendNotify(title, body)).then(result => { if (result === false) process.exitCode = 1; }).catch(() => { process.exitCode = 1; });';
  const env = {...process.env};
  for (const key of [credentialName].flat().filter(Boolean)) delete env[key];
  return new Promise(resolve => {
    execFile(process.execPath, ['-e', sender, file, title, summary], {timeout: 20_000, killSignal: 'SIGKILL', env},
      error => resolve(error ? 'failed' : 'sent'));
  });
}

function counters() {
  return {total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0};
}

function countBy(rows, statusOf) {
  const counts = counters();
  for (const row of rows) {
    counts[statusOf(row)]++;
    counts.total++;
  }
  return counts;
}

function describe(counts) {
  return Object.keys(LABEL).map(key => `${ICON[key]} ${LABEL[key]}：${counts[key]}`).join('\n');
}

function log(message) {
  const time = new Date().toTimeString().slice(0, 8);
  for (const line of message.split('\n')) console.log(`[${time}] ${line}`);
}

function localDateTime(value) {
  const time = new Date(value);
  const pad = number => String(number).padStart(2, '0');
  return `${time.getFullYear()}-${pad(time.getMonth() + 1)}-${pad(time.getDate())} ${time.toTimeString().slice(0, 8)}`;
}

function secretValues(cookie) {
  return [cookie, ...cookie.split(';').map(field => field.trim()).filter(field => field.includes('='))
    .map(field => field.slice(field.indexOf('=') + 1).trim())].filter(Boolean);
}

function checkServiceMessage(message) {
  if (SERVICE_LIMIT.test(String(message || ''))) throw new CheckinError('服务要求人工验证或限制操作，已停止', true);
}

function requestJson(url, {method = 'GET', headers = {}, body} = {}) {
  const payload = typeof body === 'string' ? body : body === undefined ? undefined : JSON.stringify(body);
  return new Promise((resolve, reject) => {
    const request = https.request(url, {method, headers: payload === undefined ? headers
      : {...headers, 'Content-Length': Buffer.byteLength(payload)}}, response => {
      if ([403, 429, 503].includes(response.statusCode)) {
        reject(new CheckinError(`服务限制操作（HTTP ${response.statusCode}）`, true));
        response.resume();
        return;
      }
      if (response.statusCode < 200 || response.statusCode >= 300) {
        reject(new CheckinError(`接口未确认请求（HTTP ${response.statusCode}）`));
        response.resume();
        return;
      }
      const parts = [];
      let bytes = 0;
      response.on('data', chunk => {
        bytes += chunk.length;
        if (bytes > 1_048_576) {
          reject(new CheckinError('响应超过读取上限'));
          request.destroy();
        } else {
          parts.push(chunk);
        }
      });
      response.on('error', () => reject(new CheckinError('响应读取失败')));
      response.on('end', () => {
        const raw = Buffer.concat(parts).toString('utf8');
        try {
          const reply = JSON.parse(raw);
          if (!reply || typeof reply !== 'object' || Array.isArray(reply)) throw new CheckinError('响应结构无效');
          checkServiceMessage(reply.message ?? reply.msg ?? reply.respMsg);
          resolve(reply);
        } catch (error) {
          if (error instanceof CheckinError) {
            reject(error);
          } else {
            try { checkServiceMessage(raw); } catch (message) { reject(message); return; }
            reject(new CheckinError('接口未返回符合约定的 JSON 响应'));
          }
        }
      });
    });
    request.setTimeout(15_000, () => request.destroy());
    request.on('error', () => reject(new CheckinError('网络异常或超时')));
    request.on('close', () => reject(new CheckinError('连接已关闭')));
    request.end(payload);
  });
}

function cookieKey(value) {
  const parts = value.split(';').map(field => field.trim()).filter(Boolean);
  const names = parts.map(field => field.split('=', 1)[0].trim());
  if (new Set(names).size !== names.length || parts.some(field => !field.includes('='))) return value;
  return parts.map((field, i) => `${names[i]}=${field.slice(field.indexOf('=') + 1).trim()}`).sort().join(';');
}

function tag(value, secrets) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return '';
  return ['nickname', 'Nickname', 'NickName', 'nickName', 'username', 'UserName', 'userName', 'displayName', 'DisplayName', 'publicUid', 'uid']
    .map(name => publicIdentity(value[name], secrets)).find(Boolean) || '';
}

async function runCheckin(config, dependencies = {}) {
  const sendNotice = dependencies.notice || config.notify || sendCheckinSummary;
  const footerSource = dependencies.footer || qinglongRandomText;
  const service = dependencies.request || requestJson;
  const pause = dependencies.pause || (milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds)));
  const started = Date.now();
  const startTime = new Date(started).toISOString();
  const dryFlag = config.readDryFlag ? config.readDryFlag() : (process.env[config.dryName] || '').trim().toLowerCase();
  const dryRun = !FALSE_VALUES.has(dryFlag);
  const inputs = config.readInputs ? config.readInputs()
    : {entries: (process.env[config.credential] || '').split(/\r?\n/).map(line => line.trim()).filter(Boolean)};
  const entries = inputs.entries;
  const unique = new Map();
  for (const entry of entries) {
    const key = config.cookie ? cookieKey(entry) : config.key ? config.key(entry) : entry;
    if (!unique.has(key)) unique.set(key, entry);
  }
  const accounts = [...unique.values()];
  const inputError = inputs.blockingError || (dryRun && !TRUE_VALUES.has(dryFlag) ? `${config.dryName} 须填写 1 或 0`
    : !accounts.length ? `缺少 ${config.credential}，每行填写一个账号` : '');
  const errors = [inputError, ...(inputs.warnings || [])].filter(Boolean);
  const secrets = config.cookie ? accounts.flatMap(secretValues) : config.secrets ? accounts.flatMap(config.secrets) : accounts;
  const stopped = new Set();
  const results = [];
  log(`==== ${config.title} 开始 ====`);
  log(`🕐 开始时间：${localDateTime(startTime)}`);
  log(`🎯 运行模式：${dryRun ? '断网预演' : '正式执行'}`);
  log(`📝 账号数量：${accounts.length}`);
  for (const error of errors) log(`❌ ${error}`);
  for (const [index, value] of (inputError ? [] : accounts).entries()) {
    const accountNumber = index + 1;
    const began = Date.now();
    const workflow = config.workflow ? config.workflow(value) : '';
    log(`==== 账号 ${accountNumber}/${accounts.length} 开始${workflow ? ` · ${workflow}` : ''} ====`);
    const actor = {identity: `账号${accountNumber}`, authenticated: false};
    const valid = config.valid(value);
    const steps = config.steps(value, actor, service, secrets, pause);
    const history = [];
    for (const [index, {name, run, needsAuthentication, offlineSafe, delayAfter}] of steps.entries()) {
      const begin = Date.now();
      let status = 'success';
      let detail;
      let values;
      try {
        if (stopped.has(workflow)) {
          status = 'skipped';
          detail = '服务已停止后续请求';
        } else if (!valid) {
          status = index ? 'skipped' : 'failed';
          detail = `${config.credential} 账号行格式错误`;
        } else if (dryRun && !offlineSafe) {
          status = 'skipped';
          detail = 'DRY_RUN_OK 断网预演，未发出请求';
        } else if (needsAuthentication && !actor.authenticated) {
          status = 'skipped';
          detail = '账号认证失败，跳过后续操作';
        } else {
          const result = await run();
          status = result.status || 'success';
          detail = result.detail;
          values = result.values;
        }
      } catch (error) {
        status = 'failed';
        detail = error instanceof CheckinError ? error.message : '接口处理未完成，详情已隐藏';
        if (error instanceof CheckinError && error.stop) stopped.add(workflow);
      }
      const elapsedMs = Date.now() - begin;
      history.push({task: name, status, detail, elapsedMs, values});
      log(`${ICON[status]} [${index + 1}/${steps.length}] ${name} · ${detail} · ${(elapsedMs / 1000).toFixed(3)} 秒`);
      if (!dryRun && status === 'success' && index < steps.length - 1 && delayAfter) await pause(delayAfter);
    }
    const totals = countBy(history, entry => entry.status);
    const status = totals.failed ? 'failed' : dryRun || totals.skipped === totals.total ? 'skipped'
      : totals.alreadyComplete ? 'alreadyComplete' : 'success';
    const elapsedMs = Date.now() - began;
    results.push({account: accountNumber, ...(workflow ? {workflow} : {}), identity: actor.identity, status, ok: !totals.failed,
      elapsedMs, ...totals, subtasks: history});
    log(`📊 === 账号 ${accountNumber}/${accounts.length} 任务统计 ===`);
    log(`📋 总数：${totals.total}`);
    log(describe(totals));
    log(`${ICON[status]} ${actor.identity} · ${LABEL[status]} · 耗时 ${(elapsedMs / 1000).toFixed(3)} 秒`);
    log(`==== 账号 ${accountNumber}/${accounts.length} 完成 ====`);
    log(`📊 账号进度：${results.length}/${accounts.length} (${(100 * results.length / accounts.length).toFixed(1)}%)`);
  }
  const tasks = countBy(results.flatMap(row => row.subtasks), entry => entry.status);
  const accountStatistics = countBy(results, row => row.status);
  const failed = accountStatistics.failed;
  const success = accountStatistics.success + accountStatistics.alreadyComplete + (dryRun ? accountStatistics.skipped : 0);
  const status = errors.length ? 'configuration-error' : failed ? success ? 'partial-failure' : 'failure'
    : dryRun ? 'dry-run' : 'success';
  const exitCode = errors.length || failed ? 1 : 0;
  const details = results.map(row => `${ICON[row.status]} ${row.identity} ${LABEL[row.status]}\n${row.subtasks.map(
    item => `  ${ICON[item.status]} ${item.task} ${item.detail}`).join('\n')}`).join('\n');
  const totals = `📋 任务统计 · 总数：${tasks.total}\n${describe(tasks)}\n👥 账号统计 · 总数：${accountStatistics.total}\n${describe(accountStatistics)}`;
  const {text: footer} = await footerSource({dryRun: dryRun || Boolean(inputError) || stopped.size > 0, timeoutMs: 3000});
  let notification = 'failed';
  try { notification = await sendNotice(config.title, [...errors, details, totals, footer].filter(Boolean).join('\n'),
    dryRun, config.notificationCredentials || config.credential); }
  catch { log('⚠️ 通知模块运行失败'); }
  const finishedAt = new Date().toISOString();
  const elapsedMs = Date.now() - started;
  const finalStatus = `最终状态：${RUN_LABEL[status]}`;
  if (!exitCode && !dryRun && config.successMarker && config.successMarker !== finalStatus) log(config.successMarker);
  log('='.repeat(60));
  log('📊 === 汇总统计 ===');
  log(totals);
  log(`📢 通知状态：${NOTICE_LABEL[notification] ?? notification}`);
  log(`⏱️ 总耗时：${(elapsedMs / 1000).toFixed(3)} 秒`);
  log(`🕐 完成时间：${localDateTime(finishedAt)}`);
  log(`==== ${config.title} 完成 · ${finalStatus} ====`);
  const data = {task: config.title, catalogId: config.catalogId, mode: dryRun ? 'dry-run' : 'live', status,
    accounts: accounts.length, accountStatistics, success, failed, configurationError: errors.length > 0, tasks, results,
    notification, startTime, finishedAt, elapsedMs, durationMs: elapsedMs, exitCode};
  config.summary?.(data);
  console.log(`TASK_SUMMARY=${JSON.stringify(data)}`);
  console.log(footer);
  return exitCode;
}
// qinglong-node-checkin: end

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

const ORIGIN = 'https://api.xinc818.com';
const MINI_PROGRAM_ENTRY = 'https://servicewechat.com/wx673f827a4c2c94fa/276/page-frame.html';
const CREDENTIAL = 'XINXI_TOKEN';
const DRY_RUN = 'XINXI_DRY_RUN';
const LEGACY_CREDENTIAL = 'xx_sso';
const CONFIG_FLAGS = [DRY_RUN, 'XINXI_DAILY_TASKS', 'XINXI_MEMBER_BENEFITS', 'XINXI_FREE_DRAW', 'XINXI_REWARD_TASKS'];

function accountInputs(env) {
  const invalid = CONFIG_FLAGS.find(key => env[key] !== undefined && !['0', '1'].includes(env[key]));
  const primary = (env[CREDENTIAL] || '').split(/[\r\n&]+/);
  const previous = (env[LEGACY_CREDENTIAL] || '').split(/[\r\n#]+/);
  const entries = [...primary, ...previous].map(value => value.trim()).filter(Boolean);
  const blockingError = invalid ? `${invalid} 仅支持 0 或 1`
    : env.xx_del_topic === '1' ? '旧批量删帖设置须移除，请在官网管理本人内容' : '';
  return {entries, blockingError};
}

function authenticatedApi(token, request) {
  const headers = {sso: token, Accept: 'application/json', Referer: MINI_PROGRAM_ENTRY, 'User-Agent': 'Mozilla/5.0'};
  return async (route, body) => {
    const reply = await request(ORIGIN + route, body === undefined ? {headers}
      : {method: 'POST', headers: {...headers, 'Content-Type': 'application/json'}, body});
    checkServiceMessage(reply.msg ?? reply.message);
    if ([403, 412, 418, 429].includes(Number(reply.code))) throw new CheckinError('服务要求验证或限制操作，已停止', true);
    if (reply.code === 40001) throw new CheckinError('会话已失效，请在心喜小程序登录后更新本人 sso');
    if (reply.code !== 0) throw new CheckinError('心喜接口未返回已确认的业务回执');
    return reply.data;
  };
}

function amount(value) {
  if (typeof value !== 'number' || !numeric(value)) throw new CheckinError('回执缺少有效的数量或积分');
  return value;
}

function memberSteps(token, actor, request, secrets, pause, options) {
  const get = authenticatedApi(token, request);
  let memberId;
  const readMember = async () => {
    const info = await get('/mini/user');
    const id = String(info?.id ?? '');
    if (!/^[1-9]\d*$/.test(id)) throw new CheckinError('心喜接口未确认本人会员身份');
    actor.identity = tag(info, secrets) || actor.identity;
    return {id, points: amount(info.integral), history: typeof info.historyIntegral === 'number' && numeric(info.historyIntegral)
      ? info.historyIntegral : undefined};
  };
  const identity = {name: '校验本人心喜会话', delayAfter: 1500, async run() {
    const member = await readMember();
    if (options.seenMembers.has(member.id)) return {status: 'skipped', detail: '本人会员账号重复，跳过后续操作'};
    options.seenMembers.add(member.id);
    memberId = member.id;
    actor.authenticated = true;
    return {detail: `会话已核对，当前喜点 ${member.points}${member.history === undefined ? '' : `，历史喜点 ${member.history}`}`,
      values: {points: member.points, history: member.history}};
  }};
  if (options.checkOnly) return [identity];
  return [identity,
    {name: '查询每日任务', needsAuthentication: true, delayAfter: 1500, async run() {
      if (!options.dailyTasks) return {status: 'skipped', detail: '按配置跳过每日任务查询'};
      const tasks = await get('/mini/dailyTask/daily');
      if (!tasks || typeof tasks !== 'object') throw new CheckinError('每日任务列表缺失');
      return {detail: Array.isArray(tasks) ? `查询到 ${tasks.length} 项每日任务` : '每日任务列表已读回',
        values: Array.isArray(tasks) ? {count: tasks.length} : undefined};
    }},
    {name: '查看会员权益奖励', needsAuthentication: true, delayAfter: 1500, async run() {
      if (!options.memberBenefits) return {status: 'skipped', detail: '按配置跳过会员权益奖励'};
      const benefit = await get('/mini/dailyTask/benefits/2');
      if (benefit === null || benefit === false) return {status: 'alreadyComplete', detail: '会员权益奖励已查看'};
      const points = amount(benefit?.singleReward);
      return {detail: `会员权益已查看，奖励 ${points} 喜点`, values: {points}};
    }},
    {name: '每日签到', needsAuthentication: true, delayAfter: 1500, async run() {
      const signed = await get('/mini/sign/in?dailyTaskId=');
      const points = amount(signed?.integral);
      if (points === 0) return {status: 'alreadyComplete', detail: '服务确认今日已签到'};
      const days = amount(signed.continuousDay);
      return {detail: `签到成功，奖励 ${points} 喜点，连续 ${days} 天`, values: {points, days}};
    }},
    {name: '免费抽奖', needsAuthentication: true, delayAfter: 1500, async run() {
      if (!options.freeDraw) return {status: 'skipped', detail: '按配置跳过免费抽奖'};
      const available = amount(await get('/mini/lottery/71/freeNum'));
      if (!Number.isSafeInteger(available)) throw new CheckinError('免费抽奖次数无效');
      if (available === 0) return {status: 'alreadyComplete', detail: '免费抽奖次数已用完'};
      const id = Number(memberId);
      if (!Number.isSafeInteger(id)) throw new CheckinError('会员编号无法用于免费抽奖');
      await pause(1500);
      const draw = await get('/mini/lottery/draw', {activityId: 71, batch: false, isIntegral: false, userId: id, dailyTaskId: 9});
      const points = amount(draw?.taskResult?.singleReward);
      if (!Array.isArray(draw.lotteryResult) || draw.lotteryResult.length < 1) throw new CheckinError('未确认免费抽奖结果');
      const prize = publicIdentity(draw.lotteryResult[0]?.prizeName, secrets);
      return {detail: `免费抽奖成功，奖励 ${points} 喜点${prize ? `，奖品 ${prize}` : ''}`, values: {points, prize}};
    }},
    {name: '分享及商城浏览任务', offlineSafe: true, async run() {
      return {status: 'skipped', detail: options.rewardTasks
        ? '分享和浏览需在小程序实际完成，自动回执待核验' : '按配置跳过分享及商城浏览任务'};
    }},
    {name: '读取最终喜点', needsAuthentication: true, async run() {
      const member = await readMember();
      if (member.id !== memberId) throw new CheckinError('账号身份未保持一致，停止业务操作', true);
      return {detail: `当前累计 ${member.points} 喜点`, values: {points: member.points}};
    }},
  ];
}

function configFor(env, args) {
  const options = {checkOnly: args.includes('--auth-check'), dailyTasks: env.XINXI_DAILY_TASKS === '1',
    memberBenefits: env.XINXI_MEMBER_BENEFITS === '1', freeDraw: env.XINXI_FREE_DRAW === '1',
    rewardTasks: env.XINXI_REWARD_TASKS === '1', seenMembers: new Set()};
  return {title: options.checkOnly ? '心喜登录检查' : '心喜签到', catalogId: '83f21cfa63eab18f', credential: CREDENTIAL,
    dryName: DRY_RUN, readDryFlag: () => env[DRY_RUN] || '', readInputs: () => accountInputs(env),
    valid: value => /^[\x21-\x7e]+$/.test(value) && !/[#&@]/.test(value),
    notificationCredentials: [CREDENTIAL, LEGACY_CREDENTIAL],
    steps: (token, actor, request, secrets, pause) => memberSteps(token, actor, request, secrets, pause, options)};
}

if (require.main === module) {
  runCheckin(configFor(process.env, process.argv.slice(2))).then(code => { process.exitCode = code; });
}

module.exports = {configFor, runCheckin};
