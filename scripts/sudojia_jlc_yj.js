// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// name: 嘉立创硬件开源平台
// cron: 31 0 * * *
// SPDX-License-Identifier: MIT
// 依据公开接口事实独立实现。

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

const {randomInt} = require('node:crypto');
const OSHW_BASE = 'https://oshwhub.com';
const MAPP_BASE = 'https://m.jlc.com';
const MAPP_STATE = '/api/activity/sign/getCurrentUserSignInConfig';
const MAPP_SIGN = '/api/activity/sign/signIn?source=4';
const MAPP_REWARD = '/api/activity/sign/receiveVoucher';

function jlcLines(name) {
  return (process.env[name] || '').split(/\r?\n/).map(line => line.trim()).filter(Boolean);
}

function dryFlag() {
  const states = ['JLC_YJ_DRY_RUN', 'JLC_DRY_RUN', 'OSHW_DRY_RUN'].map(name => (process.env[name] || '').trim().toLowerCase());
  return states.find(state => !TRUE_VALUES.has(state) && !FALSE_VALUES.has(state)) || (states.some(state => TRUE_VALUES.has(state)) ? '1' : '0');
}

function ticketSettings() {
  const claim = process.env.JLC_CLAIM_REWARD || '0';
  const choice = process.env.JLC_TASKS || 'oshwhub';
  const delay = (process.env.RANDOM_SIGNIN || 'false').toLowerCase();
  const maxDelay = process.env.MAX_RANDOM_DELAY || '1800';
  const modes = choice === 'all' ? ['oshwhub', 'mapp'] : [choice];
  return {claim, delay, maxDelay, modes};
}

function jlcInput() {
  const {modes, claim, delay, maxDelay} = ticketSettings();
  if (modes.some(mode => mode !== 'oshwhub' && mode !== 'mapp')) return {entries: [], blockingError: 'JLC_TASKS 须为 oshwhub、mapp 或 all'};
  if (!['0', '1'].includes(claim)) return {entries: [], blockingError: 'JLC_CLAIM_REWARD 须填写 0 或 1'};
  if (modes.includes('oshwhub') && (!['false', 'true'].includes(delay) || delay === 'true' && (!/^\d+$/.test(maxDelay) || Number(maxDelay) > 1800))) {
    return {entries: [], blockingError: 'RANDOM_SIGNIN 须填 true 或 false，MAX_RANDOM_DELAY 须为 0 至 1800 整数秒'};
  }
  const entries = [];
  const warnings = [];
  for (const mode of modes) {
    const values = mode === 'mapp' ? jlcLines('JLC_TOKEN') : [...jlcLines('JLC_COOKIE'), ...jlcLines('OSHW_COOKIE')].filter(row => !row.startsWith('#'));
    if (!values.length) warnings.push(`缺少 ${mode === 'mapp' ? 'JLC_TOKEN' : 'JLC_COOKIE'}，该模式未运行`);
    entries.push(...values.map(credential => JSON.stringify({mode, credential})));
  }
  return {entries, warnings};
}

function parseSecretPair(value) {
  const delimiter = value.indexOf('#');
  return delimiter >= 0 ? [value.slice(0, delimiter), value.slice(delimiter + 1)] : ['', ''];
}

function authorizedBody(reply) {
  if (reply.success !== true) throw new CheckinError('平台未确认业务成功，请检查正常登录状态');
  return reply;
}

function oshwhubSteps(cookie, actor, request, secrets, pause) {
  const headers = {Cookie: cookie, Accept: 'application/json', 'User-Agent': 'Qinglong-OSHWHub/1.0',
    Referer: `${OSHW_BASE}/sign_in`, 'Accept-Language': 'zh-CN,zh;q=0.9'};
  const api = async (endpoint, method = 'GET', body) => authorizedBody(await request(`${OSHW_BASE}${endpoint}`, {
    method, headers: body ? {...headers, 'Content-Type': 'application/json'} : headers, body,
  }));
  async function read(endpoint) {
    const retryable = new Set(['网络异常或超时', '响应读取失败', '连接已关闭']);
    for (let attempt = 1; attempt <= 3; attempt++) {
      try {
        return await api(endpoint);
      } catch (error) {
        if (attempt === 3 || error.stop || !retryable.has(error.message)) throw error;
        log(`⏳ 只读查询第 ${attempt}/3 次出现连接错误，将重试`);
      }
    }
  }
  const state = async () => {
    const profile = (await read(`/api/users/getSignInProfile?_t=${Date.now()}`))?.result;
    if (typeof profile?.isTodaySignIn !== 'boolean' || profile.total_point !== undefined && !numeric(profile.total_point)) {
      throw new CheckinError('开源平台签到或积分状态字段无法核验');
    }
    return profile;
  };
  function signDetails(prior, current) {
    const parts = [];
    if (numeric(current.total_point)) parts.push(`当前总积分 ${current.total_point}`);
    if (numeric(prior.total_point) && numeric(current.total_point)) parts.push(`积分变化 ${Number(current.total_point) - Number(prior.total_point)}`);
    if (numeric(current.week_signIn_days)) parts.push(`本周签到 ${current.week_signIn_days} 天`);
    if (numeric(current.month_signIn_days)) parts.push(`本月累计签到 ${current.month_signIn_days} 天`);
    return parts.length ? `，${parts.join('，')}` : '';
  }
  return [
    {name: '硬件开源平台账号信息', async run() {
      const result = (await read('/api/users'))?.result;
      if (typeof result?.nickname !== 'string' || !result.nickname.trim()) throw new CheckinError('账号身份无法确认');
      actor.authenticated = true;
      actor.identity = tag(result, secrets) || actor.identity;
      return {detail: '开源平台账号身份已核对'};
    }},
    {name: '硬件开源平台每日签到', needsAuthentication: true, async run() {
      const initial = await state();
      if (initial.isTodaySignIn) return {status: 'alreadyComplete', detail: `今日已签到${signDetails(initial, initial)}`};
      const settings = ticketSettings();
      if (settings.delay === 'true') {
        const duration = randomInt(Number(settings.maxDelay) + 1);
        log(`⏳ 签到按原错峰配置等待 ${duration} 秒`);
        if (duration) await pause(duration * 1000);
        const afterWait = await state();
        if (afterWait.isTodaySignIn) return {status: 'alreadyComplete', detail: `等待后确认今日已签到${signDetails(initial, afterWait)}`};
      }
      await api('/api/users/signIn', 'POST', {_t: Date.now()});
      const after = await state();
      if (!after.isTodaySignIn) throw new CheckinError('签到后未获今日状态确认');
      return {detail: `签到成功，已复查今日状态${signDetails(initial, after)}`};
    }},
    {name: '硬件开源平台积分查询', needsAuthentication: true, async run() {
      const points = (await read('/api/users'))?.result?.points;
      if (!numeric(points)) throw new CheckinError('开源平台当前积分字段无法核验');
      return {detail: `当前积分 ${points}`};
    }},
  ];
}

function mappSteps(value, actor, request, secrets, authOnly = false) {
  const [token, key] = authOnly && !value.includes('#') ? [value, ''] : parseSecretPair(value);
  const headers = {'x-jlc-accesstoken': token, ...(key ? {secretkey: key} : {}), 'x-jlc-clienttype': 'WEB',
    'User-Agent': 'Mozilla/5.0 Qinglong-JLC/1.0', Accept: 'application/json, text/plain, */*',
    Referer: `${MAPP_BASE}/mapp/pages/my/index`};
  const ask = async endpoint => {
    const reply = await request(`${MAPP_BASE}${endpoint}`, {headers});
    return (authOnly && reply.code === 200 ? reply : authorizedBody(reply)).data;
  };
  const signed = async () => {
    const status = (await ask(MAPP_STATE))?.haveSignIn;
    if (typeof status !== 'boolean') throw new CheckinError('下单助手签到状态无法核验');
    return status;
  };
  function reward(data) {
    if (!data || typeof data !== 'object' || Array.isArray(data)) throw new CheckinError('下单助手签到结果无法核验');
    const beans = data.gainNum;
    if (beans === undefined || beans === null || beans === 0 || beans === '0') return null;
    if (!numeric(beans)) throw new CheckinError('获得金豆奖励字段无效');
    return beans;
  }
  let already;
  let pendingReward = false;
  return [
    {name: '下单助手账号信息', async run() {
      const account = await ask('/api/appPlatform/center/setting/selectPersonalInfo');
      const identity = publicIdentity(account?.customerCode, secrets);
      const accountCode = account?.customerCode;
      const verifiedCode = ['string', 'number'].includes(typeof accountCode) && String(accountCode).trim();
      const verifiedContact = authOnly && /^\d{6,16}$/.test(String(account?.customerLinkPhone ?? ''));
      if (!verifiedCode && !verifiedContact) {
        throw new CheckinError('下单助手账号标识无法核验');
      }
      actor.authenticated = true;
      actor.identity = identity || actor.identity;
      return {detail: '下单助手账号身份已核对'};
    }},
    {name: '下单助手签到状态', needsAuthentication: true, async run() {
      already = await signed();
      return {status: already ? 'alreadyComplete' : 'success', detail: already ? '确认今日已签到' : '确认今日未签到'};
    }},
    {name: '下单助手每日签到', needsAuthentication: true, async run() {
      if (already === undefined) return {status: 'skipped', detail: '状态无法核验，未执行签到'};
      if (already) return {status: 'alreadyComplete', detail: '今日已签到'};
      const beans = reward(await ask(MAPP_SIGN));
      pendingReward = beans === null;
      return {detail: pendingReward ? '签到请求已确认，存在待选奖励' : `签到请求已确认，金豆+${beans}`};
    }},
    {name: '下单助手待选奖励', needsAuthentication: true, async run() {
      if (!pendingReward) return {status: 'skipped', detail: '没有待选奖励'};
      if (ticketSettings().claim !== '1') throw new CheckinError('待选奖励未领取，需显式设置 JLC_CLAIM_REWARD=1');
      await ask(MAPP_REWARD);
      const beans = reward(await ask(MAPP_SIGN));
      if (beans === null) throw new CheckinError('一次补签后仍有待选奖励，停止重试');
      return {detail: `领取奖励及补签完成，金豆+${beans}`};
    }},
    {name: '下单助手签到复查', needsAuthentication: true, async run() {
      if (!await signed()) throw new CheckinError('下单助手未复查到今日签到完成');
      return {detail: '已复查今日签到状态'};
    }},
    {name: '下单助手金豆查询', needsAuthentication: true, async run() {
      const data = await ask('/api/activity/front/getCustomerIntegral');
      if (!numeric(data?.integralVoucher)) throw new CheckinError('金豆余额字段无法核验');
      return {detail: `当前金豆 ${data.integralVoucher}`};
    }},
  ];
}

const TASK = Object.freeze({
  title: '嘉立创硬件开源平台', catalogId: '38602005c4e13646', credential: 'JLC_COOKIE 或 JLC_TOKEN', dryName: 'JLC_YJ_DRY_RUN',
  notificationCredentials: ['JLC_COOKIE', 'OSHW_COOKIE', 'JLC_TOKEN'], readInputs: jlcInput, readDryFlag: dryFlag,
  workflow: input => JSON.parse(input).mode,
  valid(input) {
    const {mode, credential} = JSON.parse(input);
    if (mode === 'oshwhub') return /^[\x20-\x7e\x80-\xff]+$/.test(credential) && credential.includes('=');
    return parseSecretPair(credential).every(part => /^[\x21-\x7e]+$/.test(part));
  },
  key(input) {
    const {mode, credential} = JSON.parse(input);
    return `${mode}:${mode === 'oshwhub' ? cookieKey(credential) : credential}`;
  },
  secrets(input) {
    const {mode, credential} = JSON.parse(input);
    return mode === 'oshwhub' ? secretValues(credential) : [credential, ...parseSecretPair(credential)].filter(Boolean);
  },
  steps(input, actor, request, secrets, pause) {
    const {mode, credential} = JSON.parse(input);
    return mode === 'oshwhub' ? oshwhubSteps(credential, actor, request, secrets, pause) : mappSteps(credential, actor, request, secrets);
  },
});

function authCheckConfig() {
  return {...TASK, title: '嘉立创下单助手登录检查', credential: 'JLC_TOKEN',
    readInputs: () => ({entries: jlcLines('JLC_TOKEN').map(credential => JSON.stringify({mode: 'mapp', credential}))}),
    valid(input) {
      const {credential} = JSON.parse(input);
      return (credential.includes('#') ? parseSecretPair(credential) : [credential]).every(part => /^[\x21-\x7e]+$/.test(part));
    },
    secrets(input) { return JSON.parse(input).credential.split('#'); },
    steps: (input, actor, request, secrets) => mappSteps(JSON.parse(input).credential, actor, request, secrets, true).slice(0, 1)};
}

module.exports = {TASK, runCheckin, requestJson, authCheckConfig};

if (require.main === module) {
  runCheckin(process.argv.includes('--auth-check') ? authCheckConfig() : TASK).then(exitCode => { process.exitCode = exitCode; }).catch(() => {
    console.error('任务内部错误，详细信息已隐藏');
    process.exitCode = 1;
  });
}
