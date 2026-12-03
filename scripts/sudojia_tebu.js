// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// name: 特步会员中心
// cron: 37 1 * * *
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

const TEBU_SHOP = '100656040';
const TEBU_APP = 'wx12e1cb3b09a0e6f0';
const amount = value => typeof value === 'number' && Number.isFinite(value) || typeof value === 'string' && /^-?\d+(?:\.\d+)?$/.test(value);

function shanghaiDate(date = new Date()) {
  const parts = new Intl.DateTimeFormat('en-US', {timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit'}).formatToParts(date);
  const result = Object.fromEntries(parts.map(part => [part.type, part.value]));
  return `${result.year}-${result.month}-${result.day}`;
}

const TASK = Object.freeze({
  title: '特步会员中心', catalogId: 'a2b79c7df4dc31e7', credential: 'TEBU_TOKEN', dryName: 'TEBU_DRY_RUN',
  valid: value => /^[\x21-\x7e]+$/.test(value) && !/[&@]/.test(value),
  steps(token, actor, request, secrets) {
    let activity;
    const call = async (path, body) => {
      const headers = {token, appid: TEBU_APP, ts: String(Date.now()), 'User-Agent': 'Mozilla/5.0',
        'Content-Type': 'application/json;charset=UTF-8', 'Accept-Language': 'zh-CN,zh;q=0.9',
        Referer: `https://servicewechat.com/${TEBU_APP}/132/page-frame.html`};
      const reply = await request(`https://mall-mobile-v6.vecrp.com${path}`, {method: body ? 'POST' : 'GET', headers, body});
      if (reply.success !== true) throw new CheckinError('服务未确认请求成功');
      return reply.result;
    };
    return [
      {name: '查询账号身份', async run() {
        const profile = (await call(`/mobile/customer/initMy?shopId=${TEBU_SHOP}`))?.customer;
        if (!profile || typeof profile !== 'object' || Array.isArray(profile)) throw new CheckinError('账号资料字段无效');
        actor.authenticated = true;
        actor.identity = tag(profile, secrets) || publicIdentity(profile.customerName, secrets) || actor.identity;
        return {detail: '账号身份已核对'};
      }},
      {name: '发现本账号签到活动', needsAuthentication: true, async run() {
        const list = (await call(`/mobile/customer/queryMobilePersonCenterTemplateByShopId?shopId=${TEBU_SHOP}`))?.views;
        const banners = Array.isArray(list) ? list.find(item => item?.componentId === 'WHXG8614883')?.defaultConfig?.img : undefined;
        const id = Array.isArray(banners) ? banners.find(image => image?.link?.path === '/pages/ehd/activities/signIn/index')?.link?.id : undefined;
        if (!(typeof id === 'string' && id.trim()) && !(typeof id === 'number' && Number.isFinite(id) && id > 0)) {
          throw new CheckinError('未找到当前账号可用的签到活动');
        }
        activity = id;
        return {detail: '签到活动已确认'};
      }},
      {name: '每日签到', needsAuthentication: true, async run() {
        if (activity === undefined) return {status: 'skipped', detail: '未核对到签到活动，停止提交'};
        const result = await call('/mobile/activity/sign/sign', {shopId: TEBU_SHOP, activityId: activity, signDate: shanghaiDate()});
        if (!amount(result?.integral)) throw new CheckinError('签到回应缺少有效积分');
        return {detail: `签到成功，积分+${result.integral}`};
      }},
      {name: '查询当前积分', needsAuthentication: true, async run() {
        const points = await call(`/mobile/customer/getMyAllPoint?shopId=${TEBU_SHOP}`);
        if (!Array.isArray(points) || !amount(points[0]?.score)) throw new CheckinError('当前积分字段无效');
        return {detail: `当前积分 ${points[0].score}`};
      }},
    ];
  },
  summary(data) {
    data.accountCount = data.accounts;
    data.accounts = data.results;
    data.configError = data.configurationError;
    if (data.mode === 'dry-run') data.success = 0;
  },
});

const EZR_FIELDS = new Set(['ezr-cop-id', 'ezr-vuid', 'ezr-userid', 'ezr-sv', 'ezr-st', 'ezr-ss']);

function ezrAccount(value) {
  let config;
  try { config = JSON.parse(value); } catch { return null; }
  if (!config || typeof config !== 'object' || Array.isArray(config)) return null;
  const headers = {};
  for (const [name, input] of Object.entries(config)) {
    const header = name.toLowerCase();
    if (!EZR_FIELDS.has(header)) continue;
    if (headers[header] !== undefined || typeof input !== 'string' || !/^[\x21-\x7e]{1,4096}$/.test(input)) return null;
    headers[header] = input;
  }
  return Object.keys(headers).length === EZR_FIELDS.size ? headers : null;
}

const AUTH_CHECK = Object.freeze({
  title: '特步会员中心 · 旧会员只读检查', catalogId: TASK.catalogId, credential: 'TEBU_JSON', dryName: TASK.dryName,
  key(value) {
    const headers = ezrAccount(value);
    return headers ? JSON.stringify([headers['ezr-cop-id'], headers['ezr-vuid']]) : value;
  },
  valid: value => ezrAccount(value) !== null,
  secrets: value => [value, ...Object.values(ezrAccount(value) || {})],
  steps(value, _actor, request) {
    return [{name: '核验本人旧会员卡', async run() {
      const headers = {...ezrAccount(value), 'ezr-source': 'weapp', Accept: 'application/json',
        Referer: `https://servicewechat.com/${TEBU_APP}/121/page-frame.html`};
      const reply = await request('https://wxa-tp.ezrpro.com/myvip/FamilyCard/GetVipCardInfoByVipId', {headers});
      if ([403, 412, 429].includes(Number(reply.Status))) throw new CheckinError('服务要求验证或限制操作，已停止', true);
      const profile = reply.Result?.VipInfo;
      if (Number(reply.Status) !== 200 || reply.Success === false || !profile || typeof profile !== 'object' ||
          Array.isArray(profile) || Object.keys(profile).length === 0) {
        throw new CheckinError('旧会员接口未确认本人会话');
      }
      return {detail: '特步旧会员会话已确认'};
    }}];
  },
});

module.exports = {TASK, AUTH_CHECK, runCheckin, requestJson, CheckinError};

if (require.main === module) {
  const task = process.argv.includes('--auth-check') || process.argv.includes('--legacy-auth-check') ? AUTH_CHECK : TASK;
  runCheckin(task).then(exitCode => { process.exitCode = exitCode; }).catch(() => {
    console.error('任务内部错误，详细信息已隐藏');
    process.exitCode = 1;
  });
}
