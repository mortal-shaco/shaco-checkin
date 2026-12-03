// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// name: 霸王茶姬每日签到与积分提醒
// cron: 53 0 * * *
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

const {createHash} = require('node:crypto');
const TEA_APP = 'wxafec6f8422cb357b';
const MODERN = 'https://webapi2.qmai.cn';
const LEGACY = 'https://webapi.qmai.cn';
const SIGN_STATUS = '/web/cmk-center/sign/userSignStatistics';
const SIGN_ACTION = '/web/cmk-center/sign/takePartInSign';
const POINTS = '/web/catering/crm/points-info';
const EXPIRY_ACTIVITY = '1080523113114726401';

function teaRows(name) {
  return (process.env[name] || '').split(/\r?\n/).map(row => row.trim()).filter(Boolean);
}

function teaSettings(modeOverride) {
  const mode = modeOverride || (process.env.BWCJ_MODE || 'expiry').trim();
  const actions = (process.env.BWCJ_TASKS || 'new').split(',').map(name => name.trim());
  const activity = (process.env.BWCJ_ACTIVITY_ID || '947079313798000641').trim();
  const store = (process.env.BWCJ_STORE_ID || '49006').trim();
  return {mode, newSign: actions.includes('new'), oldSign: actions.includes('old'), actions, activity, store};
}

function teaCredentials(row) {
  const separator = row.search(/[|#]/);
  if (separator === -1) return {token: row, uid: ''};
  return {token: row.slice(0, separator).trim(), uid: row.slice(separator + 1).trim()};
}

function validTeaCredentials(token, uid, modeOverride) {
  const idFormat = teaSettings(modeOverride).mode === 'sign' ? /^\d+$/ : /^[\x20-\x7e]+$/;
  return /^[\x21-\x7e]+$/.test(token) && !/[&@|#]/.test(token) && (uid === '' || idFormat.test(uid));
}

function teaFlag() {
  const values = ['BWCJ_DRY_RUN', 'BW_TEA_DRY_RUN'].map(name => (process.env[name] || '').trim().toLowerCase());
  return values.find(value => !TRUE_VALUES.has(value) && !FALSE_VALUES.has(value)) || (values.some(value => TRUE_VALUES.has(value)) ? '1' : '0');
}

function teaInputs(modeOverride) {
  const settings = teaSettings(modeOverride);
  if (settings.mode !== 'sign' && settings.mode !== 'expiry') return {entries: [], blockingError: 'BWCJ_MODE 须填 sign 或 expiry'};
  if (settings.mode === 'sign' && (settings.actions.some(name => !['new', 'old'].includes(name)) ||
      !/^\d+$/.test(settings.activity) || !/^\d+$/.test(settings.store) || !Number.isSafeInteger(Number(settings.store)) || Number(settings.store) < 1)) {
    return {entries: [], blockingError: 'BWCJ_TASKS、BWCJ_ACTIVITY_ID 或 BWCJ_STORE_ID 格式无效'};
  }
  const rows = [...teaRows('BWCJ_TOKEN'), ...teaRows(settings.mode === 'sign' ? 'bwcjCookie' : 'BW_TEA_TOKEN')];
  const selected = new Map();
  for (const row of rows) {
    const entry = teaCredentials(row);
    const valid = validTeaCredentials(entry.token, entry.uid, modeOverride);
    const key = valid ? entry.token : `invalid ${row}`;
    const earlier = selected.get(key);
    if (!earlier || !earlier.uid && entry.uid) selected.set(key, entry);
  }
  return {entries: [...selected.values()].map(value => JSON.stringify(value))};
}

function teaObject(data, clue) {
  if (!data || typeof data !== 'object' || Array.isArray(data)) throw new CheckinError(clue);
  return data;
}

function teaSignature(activity, timestamp, StoreId, uid, upper) {
  const phrase = `activityId=${activity}&sellerId=${StoreId}&timestamp=${timestamp}&userId=${uid}&key=${[...activity].reverse().join('')}`;
  const digest = createHash('md5').update(phrase).digest('hex');
  return upper ? digest.toUpperCase() : digest;
}

const TASK = Object.freeze({
  title: '霸王茶姬每日签到与积分提醒', catalogId: '5d764238c373f4ce', credential: 'BWCJ_TOKEN', dryName: 'BWCJ_DRY_RUN',
  readInputs: teaInputs, readDryFlag: teaFlag, notificationCredentials: ['BWCJ_TOKEN', 'bwcjCookie', 'BW_TEA_TOKEN'],
  workflow: () => teaSettings().mode,
  valid(input) { const {token, uid} = JSON.parse(input); return validTeaCredentials(token, uid); },
  secrets(input) { const {token, uid} = JSON.parse(input); return [token, uid].filter(Boolean); },
  steps(input, actor, request, secrets, _pause, modeOverride) {
    const {token, uid} = JSON.parse(input);
    const settings = teaSettings(modeOverride);
    const expiry = settings.mode === 'expiry';
    const activityId = expiry ? EXPIRY_ACTIVITY : settings.activity;
    const storeId = expiry ? 49006 : Number(settings.store);
    const payload = {activityId, appid: TEA_APP};
    const headers = {'Qm-User-Token': token, 'Qm-From': 'wechat', 'User-Agent': 'Mozilla/5.0',
      'Content-Type': 'application/json', Referer: `https://servicewechat.com/${TEA_APP}/186/page-frame.html`};
    if (!expiry) headers['Qm-From-Type'] = 'catering';
    const send = async (host, route, body) => {
      const target = body === undefined ? `${host}${route}?${new URLSearchParams({appid: TEA_APP})}` : `${host}${route}`;
      const reply = await request(target, {method: body === undefined ? 'GET' : 'POST', headers, body});
      checkServiceMessage(reply.data?.message ?? reply.data?.msg);
      if (reply.status !== true) throw new CheckinError('服务未明确确认请求成功，请核对账号状态');
      return reply.data;
    };
    const normal = (route, body) => send(MODERN, route, body);
    let profile, customer = uid, newStatus, oldStatus;
    let loginConfirmed = !expiry;
    const readUid = async () => {
      const data = await normal('/web/mall-apiserver/integral/user/page/customer-points-flow', {pageNo: 1, pageSize: 15, appid: TEA_APP});
      if (!Array.isArray(data?.data)) throw new CheckinError('积分流水没有可核对的账号字段');
      const ids = new Set();
      for (const row of data.data) {
        const id = row?.customerId;
        if (['string','number'].includes(typeof id) && /^[1-9]\d*$/.test(String(id))) ids.add(String(id));
      }
      if (ids.size > 1) throw new CheckinError('积分流水包含互相冲突的客户编号');
      const verified = [...ids][0];
      if (verified && customer && customer !== verified) throw new CheckinError('配置客户编号与当前登录账号不一致');
      customer = verified || customer;
      if (!customer) throw new CheckinError('缺少已核对的客户编号，可在本账号 Token 后补充 |customerId');
    };
    const readStatus = async () => {
      const status = await normal(SIGN_STATUS, payload);
      if (!numeric(status?.signDays) || ![0, 1].includes(status?.signStatus)) throw new CheckinError('新版签到状态未明确确认');
      return status;
    };
    const authenticate = expiry ? [{name: '登录校验', async run() {
      const account = await normal('/web/catering2-apiserver/crm/customer-center');
      if (modeOverride && !Object.keys(teaObject(account, '本人会员信息不可核对')).length) {
        throw new CheckinError('本人会员信息不可核对');
      }
      loginConfirmed = true;
      return {detail: '登录有效性已核验'};
    }}] : [];
    const modern = !expiry && !settings.newSign ? [] : [
      {name: '读取新版签到状态', needsAuthentication: true, async run() {
        newStatus = await readStatus();
        return {detail: `当前连续签到 ${newStatus.signDays} 天，今日${newStatus.signStatus ? '已签到' : '未签到'}`};
      }},
      {name: '新版每日签到', needsAuthentication: true, async run() {
        if (!newStatus) return {status: 'skipped', detail: '未获得准确的签到状态，停止提交'};
        if (newStatus.signStatus === 1) return {status: 'alreadyComplete', detail: '今日已签到'};
        if (!expiry || !customer) await readUid();
        const time = expiry ? Date.now() : String(Date.now());
        const result = await normal(SIGN_ACTION, {...payload, storeId, store_id: storeId, timestamp: time,
          signature: teaSignature(activityId, time, storeId, customer, !expiry)});
        const verified = await readStatus();
        if (verified.signStatus !== 1) throw new CheckinError('提交后签到状态未确认，停止重复写入');
        let detail = `签到成功，当前连续签到 ${verified.signDays} 天`;
        if (!expiry) {
          const rewards = result?.rewardDetailList;
          if (!Array.isArray(rewards) || !rewards.length || rewards.some(row => typeof row?.rewardName !== 'string' || !numeric(row.sendNum))) {
            throw new CheckinError('今日签到状态已更新，奖励明细未获核验');
          }
          detail += `，奖励 ${rewards.map(row => `${publicIdentity(row.rewardName, secrets) || '已核对'} ${row.sendNum}`).join('、')}`;
        }
        return {detail};
      }},
    ];
    const old = expiry || !settings.oldSign ? [] : [
      {name: '读取旧版签到详情', needsAuthentication: true, async run() {
        const info = await send(LEGACY, '/web/catering/integral/sign/detail', {appid: TEA_APP});
        if (!['string','number'].includes(typeof info?.activityId) || !String(info.activityId).trim() || !numeric(info.continuityTotal)) {
          throw new CheckinError('旧版活动编号或连续签到字段未获核验');
        }
        oldStatus = info;
        return {detail: `旧版连续签到 ${info.continuityTotal} 天`};
      }},
      {name: '旧版签到', needsAuthentication: true, async run() {
        if (!oldStatus) return {status: 'skipped', detail: '旧版活动详情未核验，停止提交'};
        if (oldStatus.isTodaySignIn === true || oldStatus.signStatus === 1) return {status: 'alreadyComplete', detail: '旧版活动今日已签到'};
        const {name, mobilePhone: mobile} = profile;
        if (!/^1[3-9]\d{9}$/.test(mobile) || typeof name !== 'string' || !name.trim()) {
          throw new CheckinError('本人账号的绑定资料缺失，旧版签到停止');
        }
        await send(LEGACY, '/web/catering/integral/sign/signIn', {activityId: oldStatus.activityId, mobilePhone: mobile, userName: name, appid: TEA_APP});
        return {detail: '旧版签到成功'};
      }},
    ];
    const notices = !expiry ? [] : [{name: '积分及到期提醒', needsAuthentication: true, async run() {
      const points = await normal(POINTS);
      if (!numeric(points?.totalPoints) || !numeric(points?.soonExpiredPoints)) throw new CheckinError('当前积分或待到期积分字段无效');
      const base = `当前积分 ${points.totalPoints}`;
      if (!Number(points.soonExpiredPoints)) return {detail: `${base}，暂无即将到期积分`};
      const date = publicIdentity(points.expiredTime, secrets);
      if (!date || !/^\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}:\d{2})?$/.test(date)) throw new CheckinError('积分到期时间无法核对');
      return {detail: `${base}，${points.soonExpiredPoints} 积分将在 ${date} 到期`};
    }}];
    return [...authenticate,
      {name: '读取账号资料', async run() {
        if (!loginConfirmed) return {status: 'skipped', detail: '登录未获确认，跳过后续步骤'};
        profile = teaObject(await normal(expiry ? '/web/catering/crm/personal-info' : '/web/catering2-apiserver/crm/personal-info'), '账号资料格式无效');
        if (expiry && typeof profile.name !== 'string') throw new CheckinError('未通过积分提醒模式的身份核验');
        actor.authenticated = true;
        actor.identity = tag(profile, secrets) || publicIdentity(profile.name, secrets) || actor.identity;
        return {detail: '官方账号身份已核对'};
      }}, ...modern, ...old, ...notices];
  },
  summary(data) {
    data.succeeded = data.success;
    data.modeSchedule = teaSettings().mode;
  },
});

function authCheckConfig() {
  return {...TASK, title: '霸王茶姬登录检查', workflow: () => 'auth-check', readInputs: () => teaInputs('expiry'),
    valid(input) { const {token, uid} = JSON.parse(input); return validTeaCredentials(token, uid, 'expiry'); },
    steps: (...args) => TASK.steps(...args, 'expiry').filter(step => step.name === '登录校验'),
    summary(data) { data.succeeded = data.success; data.modeSchedule = 'auth-check'; }};
}

module.exports = {TASK, runCheckin, requestJson, authCheckConfig};

if (require.main === module) {
  runCheckin(process.argv.includes('--auth-check') ? authCheckConfig() : TASK).then(exitCode => { process.exitCode = exitCode; }).catch(() => {
    console.error('任务内部错误，详细信息已隐藏');
    process.exitCode = 1;
  });
}
