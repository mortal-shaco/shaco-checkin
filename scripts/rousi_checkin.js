#!/usr/bin/env node
// name: Rousi 签到
// cron: 42 0 * * *
'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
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

const ORIGIN = 'https://rousi.pro';
const TITLE = 'Rousi 签到';
const catalogs = ['3c5c6df4d8a81a7f','89e5ca300227d2e7','scripts/rousi_checkin.js','rousi_checkin.js','rousi_checkin'];
const typeNames = ['token','cookie'];
const credentialNames = typeNames.flatMap(type => ['',...Array.from({length:20},(_,i)=>`_${i+1}`)]
  .flatMap(suffix => [`ROUSI_${type.toUpperCase()}${suffix}`,`rousi_${type}${suffix}`]));
const noticeSecrets = [...credentialNames,'PUSHPLUS_TOKEN','pushplus_token'];

function rousiInputs() {
  const entries = [];
  for (const name of credentialNames) {
    const type = name.toLowerCase().startsWith('rousi_token') ? 'token' : 'cookie';
    for (const line of (process.env[name] || '').split(/\r?\n/)) {
      let value = line.trim();
      if (type === 'token') value = value.replace(/^Bearer\s+/i,'').trim();
      if (value) entries.push(JSON.stringify({type,value}));
    }
  }
  return {entries};
}

function credentialKey(entry) {
  const {type,value} = JSON.parse(entry);
  return `${type}:${type === 'cookie' ? cookieKey(value) : value}`;
}

function valid(entry) {
  const {type,value} = JSON.parse(entry);
  return !/[\x00-\x1f\x7f]/.test(value) && (type !== 'token' || /^[^&\s]+$/.test(value));
}

function secrets(entry) {
  const {type,value} = JSON.parse(entry);
  return type === 'cookie' ? secretValues(value) : [value];
}

function metric(value) {
  if (!numeric(value)) return null;
  const amount = Number(value);
  return Number.isFinite(amount) ? amount : null;
}

function quantity(value) {
  return value === null ? '未提供' : String(value);
}

function bytesText(raw) {
  const value = metric(raw);
  if (value === null) return '未提供';
  const index = value === 0 ? 0 : Math.min(4,Math.max(0,Math.floor(Math.log2(value)/10)));
  return `${(value/(1024**index)).toFixed(index ? 2 : 0)} ${['B','KiB','MiB','GiB','TiB'][index]}`;
}

function rousiHeaders({type,value}) {
  return {'User-Agent':'Mozilla/5.0','Accept-Language':'zh-CN,zh;q=0.9,en;q=0.8',
    Origin:ORIGIN, Referer:`${ORIGIN}/`,
    ...(type === 'token' ? {Authorization:`Bearer ${value}`} : {Cookie:value})};
}

function business(reply) {
  checkServiceMessage(reply.message ?? reply.msg ?? reply.error);
  if ([403,412,418,429].includes(Number(reply.code))) throw new CheckinError('服务要求验证或限流',true);
  if (Number(reply.code) === 401) throw new CheckinError('会话已失效，请正常登录后刷新凭据');
  if (reply.code !== 0 || !reply.data || typeof reply.data !== 'object' || Array.isArray(reply.data)) {
    throw new CheckinError('服务未明确确认业务成功');
  }
  return reply.data;
}

function accountKey(data) {
  for (const record of [data.user,data.account,data]) {
    if (!record || typeof record !== 'object') continue;
    const value = record.publicUid ?? record.uid ?? record.id;
    if (['number','string'].includes(typeof value) && /^[A-Za-z0-9_-]{1,128}$/.test(String(value))) {
      return String(value);
    }
  }
  return '';
}

function buildRousi() {
  const attended = new Set();
  function steps(entry, actor, http, mask) {
    const credentials = JSON.parse(entry);
    const request = (path, method='GET', body) => http(ORIGIN+path,{method,body,
      headers:{...rousiHeaders(credentials),...(body ? {'Content-Type':'application/json'} : {})}});
    let account;
    let accountDay;
    let claims;
    return [
      {name:'读取积分与签到状态',async run() {
        account = business(await request('/api/points/init'));
        const balance = account.balance;
        if (!balance || typeof balance !== 'object' || [balance.karma,balance.credits].every(value=>metric(value)===null)) {
          throw new CheckinError('积分数据缺少可验证的积分字段');
        }
        actor.identity = tag(account.user,mask) || tag(account.account,mask) || tag(account,mask) || actor.identity;
        actor.authenticated = true;
        const attendance = account.attendance ?? {};
        const today = attendance.server_today;
        accountDay = typeof today === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(today) ? today : '';
        const dates = Array.isArray(attendance.attended_dates) ? attendance.attended_dates : [];
        const identifier = accountKey(account);
        if (identifier && accountDay) claims = `${identifier}:${accountDay}`;
        if (claims && dates.includes(accountDay)) attended.add(claims);
        const label = (value,fallback) => publicIdentity(value,mask) || fallback;
        const values = {karma:metric(balance.karma),credits:metric(balance.credits),
          consecutiveDays:metric(attendance.current_streak),totalDays:Array.isArray(attendance.attended_dates) ? dates.length : null};
        return {detail:`${label(account.config?.karma_name,'魔力值')} ${quantity(values.karma)}，`+
          `${label(account.config?.credits_name,'PT 币')} ${quantity(values.credits)}，连续 ${quantity(values.consecutiveDays)} 天，累计 ${quantity(values.totalDays)} 天`,values};
      }},
      {name:'账户分享率和流量',needsAuthentication:true,async run() {
        const reply = await request('/api/account/stats');
        checkServiceMessage(reply.message ?? reply.msg ?? reply.error);
        const stats = reply.code === undefined ? reply : business(reply);
        const known = ['ratio','bonus','uploaded','downloaded','upload','download','seeding','leeching','invites'];
        if (known.every(field => metric(stats[field])===null)) throw new CheckinError('无法核验账户统计字段');
        const values = {ratio:metric(stats.ratio),bonus:metric(stats.bonus ?? account.balance.karma),
          uploaded:metric(stats.uploaded ?? stats.upload),downloaded:metric(stats.downloaded ?? stats.download)};
        return {detail:`分享率 ${quantity(values.ratio)}，魔力值 ${quantity(values.bonus)}，上传 ${bytesText(values.uploaded)}，下载 ${bytesText(values.downloaded)}`,values};
      }},
      {name:'普通签到',needsAuthentication:true,async run() {
        const dates = account.attendance?.attended_dates;
        if (claims && attended.has(claims) || accountDay && Array.isArray(dates) && dates.includes(accountDay)) {
          return {status:'alreadyComplete',detail:'今日已签到或同账号已经在本轮完成'};
        }
        const reply = await request('/api/points/attendance','POST',{mode:'normal'});
        checkServiceMessage(reply.message ?? reply.msg ?? reply.error);
        if ([403,412,418,429].includes(Number(reply.code))) throw new CheckinError('服务要求验证或限流',true);
        if (reply.code !== 0) throw new CheckinError('服务未明确确认签到成功');
        if (claims) attended.add(claims);
        const data = reply.data ?? {};
        const values = {bonus:metric(data.bonus),streakBonus:metric(data.streak_bonus),consecutiveDays:metric(data.current_streak)};
        return {detail:`签到成功，奖励 ${quantity(values.bonus)}，连续奖励 ${quantity(values.streakBonus)}，连续 ${quantity(values.consecutiveDays)} 天`,values};
      }},
    ];
  }

  return {
    title:TITLE,catalogId:'3c5c6df4d8a81a7f',credential:'ROUSI_TOKEN',dryName:'ROUSI_DRY_RUN',
    readInputs:rousiInputs,key:credentialKey,valid,secrets,steps,
    notificationCredentials:noticeSecrets,notify:rousiNotice,
    summary:data=>{data.succeeded=data.success;data.startedAt=data.startTime;},
  };
}

function enabledNotice() {
  const value = (process.env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase();
  if (TRUE_VALUES.has(value)) return true;
  if (value !== 'auto') return false;
  const selection = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (selection === undefined) return true;
  return selection.toLowerCase().split(/[,;\s]+/).filter(Boolean).some(pattern => {
    const expression = pattern.split('*').map(value => value.replace(/[.+?^${}()|[\]\\]/g,'\\$&')).join('.*');
    return catalogs.some(alias => new RegExp(`^${expression}$`).test(alias));
  });
}

async function rousiNotice(title, body, dryRun) {
  if (!enabledNotice()) return 'disabled';
  if (dryRun) return 'dry-run';
  const dirs = [process.env.QINGLONG_NOTIFY_DIR,'/ql/data/scripts','/ql/scripts'].filter(Boolean);
  const target = dirs.flatMap(dir=>['sendNotify.js','notify.py'].map(name=>path.resolve(dir,name))).find(existsSync);
  const env = {...process.env};
  for (const key of noticeSecrets) delete env[key];
  let state = 'unavailable';
  if (target) {
    const js = target.endsWith('.js');
    const args = js ? ['-e','Promise.resolve().then(()=>require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>process.exit(1))',target,title,body]
      : ['-c','import sys;sys.path.insert(0,sys.argv[1]);import notify;notify.send(sys.argv[2],sys.argv[3])',path.dirname(target),title,body];
    state = await new Promise(resolve=>execFile(js ? process.execPath : 'python3',args,{env,timeout:20_000},error=>resolve(error ? 'failed' : 'sent')));
  }
  const token = process.env.PUSHPLUS_TOKEN || process.env.pushplus_token;
  if (token) {
    const oldType = process.env.PUSHPLUS_TYPE || '';
    const type = ['pushplusvip','wxgo','qywxgo','email','feishu','dingtalk','bark'].includes(oldType) ? oldType : 'send';
    try {
      const reply = await requestJson('https://www.pushplus.plus/send',{method:'POST',
        headers:{'Content-Type':'application/json'},body:{token,title,content:body,timestamp:Date.now(),type}});
      log(reply.code===0 || reply.code===200 ? '✅ PushPlus 通知发送成功' : '⚠️ PushPlus 未确认通知发送');
    } catch {
      log('⚠️ PushPlus 通知发送失败');
    }
  }
  return state;
}

if (require.main === module) {
  runCheckin(buildRousi()).then(code=>{process.exitCode=code;});
}

module.exports = {buildRousi,runCheckin};
