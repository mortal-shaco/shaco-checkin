// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// name: 所有女生会员签到
// cron: 16,33 2,8,12 * * *
// SPDX-License-Identifier: MIT
// 依据公开接口事实独立实现。
// qinglong-notification-tasks: 小程序登录核验,会员签到,查询积分,积分版签到及积分,旧活动迁移提示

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
const {closeSync, existsSync, fsyncSync, mkdirSync, openSync, readFileSync, writeFileSync} = require('node:fs');
const {createHash} = require('node:crypto');
const {homedir} = require('node:os');
const https = require('node:https');
const path = require('node:path');

const TRUE_VALUES = new Set(['1', 'true', 'yes', 'on']);
const FALSE_VALUES = new Set(['', '0', 'false', 'no', 'off']);
const ICON = {success: '✅', alreadyComplete: '☑️', skipped: '⏭️', failed: '❌'};
const LABEL = {success: '成功', alreadyComplete: '已完成', skipped: '跳过', failed: '失败'};
const RUN_LABEL = {success: '成功', failure: '失败', 'partial-failure': '部分失败',
  'configuration-error': '配置错误', 'dry-run': '断网预演'};
const NOTICE_LABEL = {sent: '已发送', disabled: '已关闭', unavailable: '不可用', failed: '发送失败', 'dry-run': '断网预演'};
const SERVICE_LIMIT = /验证码|人机验证|安全验证|请.{0,4}验证|风控|限流|(?:请求|操作|访问)(?:过于|太)?频繁|稍后再试|请重新登录|登录失效|未登录|captcha|challenge|too many requests|rate[ _-]?limit|verification[ _-]+required|session[ _-]+expired|login required/i;
const SERVICE_CODES = new Set([401, 403, 412, 418, 423, 429, 503]);
const CREDENTIAL_KEYS = ['ALL_GIRLS_TOKEN', 'synshd'];
const CATALOG_ID = 'e8776198aafad33e';
const BASE = 'https://7.wawo.cc';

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
      if (SERVICE_CODES.has(response.statusCode) || response.statusCode >= 300 && response.statusCode < 400) {
        reject(new CheckinError(`服务要求本人登录、验证或限制操作（HTTP ${response.statusCode}）`, true));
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
          if (raw.trimStart().startsWith('<')) throw new CheckinError('请在官方小程序处理登录或访问验证', true);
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
  const accounts = inputs.entries;
  const inputError = inputs.blockingError || (dryRun && !TRUE_VALUES.has(dryFlag) ? `${config.dryName} 须填写 1 或 0`
    : !accounts.length && !config.scheduleSkipReason ? `缺少 ${config.credential}，每行填写一个账号` : '');
  const errors = [inputError, ...(inputs.warnings || [])].filter(Boolean);
  const secrets = config.cookie ? accounts.flatMap(secretValues) : config.secrets ? accounts.flatMap(config.secrets) : accounts;
  const stopped = new Set();
  const attemptedCredentials = new Set();
  const verifiedIdentities = new Set();
  const results = [];
  const mode = config.scheduleSkipReason ? 'schedule-skip' : dryRun ? 'dry-run' : 'live';
  log(`==== ${config.title} 开始 ====`);
  log(`🕐 开始时间：${localDateTime(startTime)}`);
  log(`🎯 运行模式：${config.scheduleSkipReason ? '调度跳过' : dryRun ? '断网预演' : '正式执行'}`);
  log(`📝 账号数量：${accounts.length}`);
  if (config.scheduleSkipReason) log(`⏭️ ${config.scheduleSkipReason}`);
  for (const error of errors) log(`❌ ${error}`);
  for (const [index, value] of (inputError ? [] : accounts).entries()) {
    const accountNumber = index + 1;
    const began = Date.now();
    const workflow = config.workflow ? config.workflow(value) : '';
    log(`==== 账号 ${accountNumber}/${accounts.length} 开始${workflow ? ` · ${workflow}` : ''} ====`);
    const key = config.cookie ? cookieKey(value) : config.key ? config.key(value) : value;
    const actor = {identity: `账号${accountNumber}`, authenticated: false, duplicate: attemptedCredentials.has(key),
      deduplicate(identity) {
        if (!identity) return false;
        const repeated = verifiedIdentities.has(identity);
        verifiedIdentities.add(identity);
        this.duplicate = repeated;
        return repeated;
      }};
    attemptedCredentials.add(key);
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
        } else if (actor.duplicate) {
          status = 'skipped';
          detail = '重复会员会话，已保留首次配置';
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
    const status = totals.failed ? 'failed' : actor.duplicate || totals.skipped === totals.total ? 'skipped' : dryRun ? 'dryRun'
      : totals.alreadyComplete ? 'alreadyComplete' : 'success';
    const elapsedMs = Date.now() - began;
    results.push({account: accountNumber, ...(workflow ? {workflow} : {}), identity: actor.identity, status, ok: !totals.failed,
      elapsedMs, ...totals, subtasks: history});
    log(`📊 === 账号 ${accountNumber}/${accounts.length} 任务统计 ===`);
    log(`📋 总数：${totals.total}`);
    log(describe(totals));
    log(`${ICON[status] || '🧪'} ${actor.identity} · ${LABEL[status] || '预演通过'} · 耗时 ${(elapsedMs / 1000).toFixed(3)} 秒`);
    log(`==== 账号 ${accountNumber}/${accounts.length} 完成 ====`);
    log(`📊 账号进度：${results.length}/${accounts.length} (${(100 * results.length / accounts.length).toFixed(1)}%)`);
  }
  const tasks = countBy(results.flatMap(row => row.subtasks), entry => entry.status);
  const accountStatistics = {...countBy(results.filter(row => row.status !== 'dryRun'), row => row.status),
    dryRun: results.filter(row => row.status === 'dryRun').length, total: results.length};
  const failed = accountStatistics.failed;
  const success = accountStatistics.success + accountStatistics.alreadyComplete;
  const status = errors.length ? 'configuration-error' : failed ? success ? 'partial-failure' : 'failure'
    : config.scheduleSkipReason ? 'schedule-skip' : dryRun ? 'dry-run' : 'success';
  const exitCode = errors.length || failed ? 1 : 0;
  const details = results.map(row => `${ICON[row.status] || '🧪'} ${row.identity} ${LABEL[row.status] || '预演通过'}\n${row.subtasks.map(
    item => `  ${ICON[item.status]} ${item.task} ${item.detail}`).join('\n')}`).join('\n');
  const totals = `📋 任务统计 · 总数：${tasks.total}\n${describe(tasks)}\n👥 账号统计 · 总数：${accountStatistics.total}\n${describe(accountStatistics)}\n🧪 预演通过：${accountStatistics.dryRun}`;
  const {text: footer} = await footerSource({dryRun: dryRun || Boolean(inputError) || Boolean(config.scheduleSkipReason) || stopped.size > 0, timeoutMs: 3000});
  let notification = 'failed';
  try {
    notification = config.scheduleSkipReason ? 'schedule-skip' : await sendNotice(config.title,
      [totals, ...errors, details, footer].filter(Boolean).join('\n'), dryRun, CREDENTIAL_KEYS);
  }
  catch { log('⚠️ 通知模块运行失败'); }
  const finishedAt = new Date().toISOString();
  const elapsedMs = Date.now() - started;
  const finalStatus = `最终状态：${RUN_LABEL[status] ?? '调度跳过'}`;
  if (!exitCode && !dryRun && config.successMarker && config.successMarker !== finalStatus) log(config.successMarker);
  log('='.repeat(60));
  log('📊 === 汇总统计 ===');
  log(totals);
  log(`📢 通知状态：${notification === 'schedule-skip' ? '调度跳过' : NOTICE_LABEL[notification] ?? notification}`);
  log(`⏱️ 总耗时：${(elapsedMs / 1000).toFixed(3)} 秒`);
  log(`🕐 完成时间：${localDateTime(finishedAt)}`);
  log(`==== ${config.title} 完成 · ${finalStatus} ====`);
  const data = {task: config.title, catalogId: config.catalogId, mode, status,
    accounts: accounts.length, accountStatistics, success, failed, skippedAccounts: accountStatistics.skipped,
    dryRunAccounts: accountStatistics.dryRun, configurationError: errors.length > 0, tasks, results,
    notification, startTime, finishedAt, elapsedMs, durationMs: elapsedMs, exitCode};
  config.summary?.(data);
  console.log(`TASK_SUMMARY=${JSON.stringify(data)}`);
  console.log(footer);
  return exitCode;
}
// qinglong-node-checkin: end

function decodeReply(reply, allowAlready = false) {
  if (!reply || typeof reply !== 'object' || Array.isArray(reply)) throw new CheckinError('缺少官方业务回执');
  const messages = [reply.message, reply.msg, reply.respMsg, reply.data?.message, reply.data?.msg];
  for (const message of messages) checkServiceMessage(message);
  if ([reply.code, reply.status, reply.data?.code, reply.data?.status].some(code => SERVICE_CODES.has(Number(code))) ||
      [reply, reply.data].some(value => ['needCaptcha', 'needVerify', 'captchaRequired', 'needLogin', 'loginRequired', 'rateLimited']
        .some(key => [true, 1, '1', 'true'].includes(value?.[key])))) {
    throw new CheckinError('服务要求本人验证或限制访问，需在官方小程序处理', true);
  }
  if (allowAlready && messages.some(message => typeof message === 'string' &&
      /^(?:您)?(?:今天|今日)?已签到(?:[，, ]*请勿重复签到)?[。！! ]*$/.test(message.trim()))) {
    return {alreadyComplete: true};
  }
  if (reply.code !== '000') throw new CheckinError('业务回复未证实成功，请在官方小程序核对');
  return {data: reply.data};
}

const TASK = Object.freeze({
  title: '所有女生会员签到', catalogId: CATALOG_ID, credential: 'ALL_GIRLS_TOKEN', dryName: 'ALL_GIRLS_DRY_RUN',
  valid: token => /^[\x21-\x7e]+$/.test(token),
  steps(token, actor, request, secrets, pause = ms => new Promise(resolve => setTimeout(resolve, ms))) {
    const headers = {AccessToken: token, 'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0',
      Referer: 'https://servicewechat.com/wx7d1403fe84339669/1076/page-frame.html'};
    const call = async (endpoint, method = 'GET', body) => {
      const reply = await request(BASE + endpoint, {method, headers, body});
      return decodeReply(reply).data;
    };
    const interval = 900;
    const wait = () => pause(interval);
    let membership, state, finished;
    const checkSign = () => call('/api/activity/wx/task/sign/signMsg', 'POST', {cardNo: membership});
    return [
      {name: '参数检查', offlineSafe: true, run: () => ({detail: '账号配置有效'})},
      {name: '获取会员身份', delayAfter: interval, async run() {
        const member = await call('/api/account/wx/member/base');
        if (!['string', 'number'].includes(typeof member?.cardNo) || !String(member.cardNo).trim()) {
          throw new CheckinError('会员卡字段无效');
        }
        membership = member.cardNo;
        if (actor.deduplicate?.(String(membership))) return {status: 'skipped', detail: '同一官方会员，跳过重复会话'};
        actor.authenticated = true;
        const identity = tag(member, [...secrets, String(membership)]);
        if (identity) actor.identity = Array.from(identity)[0] + '***';
        return {detail: '会员身份已确认'};
      }},
      {name: '查询签到状态', needsAuthentication: true, delayAfter: interval, async run() {
        const reply = await checkSign();
        if (![0, 1].includes(reply?.signed)) throw new CheckinError('签到状态字段无法确认');
        state = reply.signed;
        return {detail: state === 1 ? '已确认今日已签到' : '已确认今日未签到'};
      }},
      {name: '签到并确认结果', needsAuthentication: true, delayAfter: interval, async run() {
        if (state === undefined) return {status: 'skipped', detail: '签到状态无法确认，已跳过写入'};
        if (state === 1) {
          finished = true;
          await wait();
          return {status: 'alreadyComplete', detail: '今日已签到'};
        }
        await call('/api/activity/wx/task/sign/signIn', 'POST');
        await wait();
        if ((await checkSign())?.signed !== 1) throw new CheckinError('签到后状态未确认');
        finished = true;
        return {detail: '签到成功，状态已复查'};
      }},
      {name: '查询积分', needsAuthentication: true, async run() {
        if (!finished) return {status: 'skipped', detail: '签到状态未确认，已跳过积分查询'};
        const points = await call('/api/score/wx/score/queryAmount');
        if (!numeric(points)) throw new CheckinError('积分响应格式无效');
        return {detail: `当前积分 ${points}`};
      }},
    ];
  },
  summary(data) {
    data.totals = data.tasks;
    data.configurationErrors = Number(data.configurationError);
  },
});

function authCheckConfig() {
  const checks = new Set(['参数检查', '获取会员身份']);
  return {...TASK, title: '所有女生会员登录检查', successMarker: undefined,
    steps: (...args) => TASK.steps(...args).filter(step => checks.has(step.name))};
}

function rows(raw, legacy) {
  const split = legacy ? /[\r\n#]+/ : /\r?\n/;
  return (raw || '').split(split).map(row => row.trim()).filter(Boolean);
}

function receiptDirectory(env) {
  if (env.SYNSPOINT_STATE_DIR?.trim()) return path.resolve(env.SYNSPOINT_STATE_DIR.trim());
  const roots = [env.QL_DIR, '/ql'].filter(Boolean).map(dir => path.join(dir, 'data', 'config'));
  const available = roots.find(existsSync);
  return available ? path.join(available, '.allgirls-receipts') : path.join(homedir(), '.cache', 'qinglong', 'allgirls-receipts');
}

function serviceDay(now) {
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en', {
    timeZone: 'Asia/Shanghai', year: 'numeric', day: '2-digit', month: '2-digit',
  }).formatToParts(now).map(({type, value}) => [type, value]));
  return `${parts.year}-${parts.month}-${parts.day}`;
}

function protectDailyWrite(env, now, identity) {
  const dirname = receiptDirectory(env);
  const digest = createHash('sha256').update(`points\x00${identity}`).digest('hex');
  const entry = path.join(dirname, `${serviceDay(now)}-${digest}.state`);
  const invalidState = () => new CheckinError('无法建立当天签到安全回执，已跳过提交，请检查青龙状态目录或用官方小程序');
  try { mkdirSync(dirname, {recursive: true, mode: 0o700}); }
  catch { throw invalidState(); }
  let fd;
  try { fd = openSync(entry, 'wx', 0o600); }
  catch (error) {
    if (error.code !== 'EEXIST') throw invalidState();
    let content = '';
    try { content = readFileSync(entry, 'utf8'); } catch {}
    return {state: content === 'pending\nconfirmed\n' ? 'confirmed' : 'pending'};
  }
  try {
    try {
      writeFileSync(fd, 'pending\n');
      fsyncSync(fd);
    } finally { closeSync(fd); }
  } catch { throw invalidState(); }
  return {confirm() {
    const receipt = openSync(entry, 'a');
    try {
      writeFileSync(receipt, 'confirmed\n');
      fsyncSync(receipt);
    } finally { closeSync(receipt); }
  }};
}

function pointsTask(env, now) {
  return {
    ...TASK,
    title: '所有女生会员服务中心积分版',
    credential: 'synshd',
    dryName: 'SYNSPOINT_DRY_RUN',
    readDryFlag: () => (env.SYNSPOINT_DRY_RUN || '').trim().toLowerCase(),
    readInputs: () => ({entries: rows(env.synshd, true).map(row => row.replace(/^bearer(?:[ \t]+|$)/i, ''))}),
    valid: token => /^[\x21-\x7e]{1,8192}$/.test(token),
    summary(data) {
      TASK.summary(data);
      data.steps = data.tasks;
      data.accountResults = data.results.map(item =>
        ({account: item.account, status: item.status === 'dryRun' ? 'dry-run' : item.status,
          steps: Object.fromEntries(Object.keys(counters()).map(key => [key, item[key]]))}));
    },
    steps(token, actor, request, secrets) {
      const headers = {Authorization: 'bearer ' + token, 'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0',
        Referer: 'https://servicewechat.com/wx7d1403fe84339669/744/page-frame.html'};
      const call = async (endpoint, method = 'GET', body, allowAlready = false) =>
        decodeReply(await request(BASE + endpoint, {method, headers, body}), allowAlready);
      let identity;
      const assets = async () => {
        const {data} = await call('/api/account/wx/member/assets');
        if (!numeric(data?.score)) throw new CheckinError('官方积分余额字段缺失或格式异常');
        return {detail: `官方会员积分 ${data.score}`};
      };
      const appointmentFlag = (env.SYNSPOINT_APPOINTMENT || '').trim().toLowerCase();
      const appointmentInput = !FALSE_VALUES.has(appointmentFlag) || Boolean(env.SYNSPOINT_ACTIVITY_ID?.trim() || env.SYNSPOINT_GOODS_ID?.trim());
      return [
        {name: '参数检查', offlineSafe: true, run: () => ({detail: '积分版账号配置有效'})},
        {name: '核验积分版本人会话', delayAfter: 900, async run() {
          const {data} = await call('/api/account/wx/member/info/own');
          if (!data || typeof data !== 'object' || Array.isArray(data)) throw new CheckinError('官方本人资料缺失，停止业务请求');
          const member = data.cardNo ?? data.memberId ?? data.uid;
          const memberKey = (typeof member === 'number' && Number.isSafeInteger(member) && member > 0) ||
              (typeof member === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(member)) ? String(member) : '';
          if (!memberKey && (typeof data.nickName !== 'string' || !data.nickName.trim())) {
            throw new CheckinError('官方回执不能确认本人会员会话');
          }
          if (actor.deduplicate(memberKey)) return {status: 'skipped', detail: '同一官方会员，跳过重复会话'};
          actor.authenticated = true;
          identity = memberKey ? `member:${memberKey}` : `session:${token}`;
          const name = publicIdentity(data.nickName, [...secrets, memberKey].filter(Boolean));
          if (name) actor.identity = Array.from(name)[0] + '***';
          return {detail: '服务确认了积分版本人会员会话'};
        }},
        {name: '初始积分查询', needsAuthentication: true, delayAfter: 900, run: assets},
        {name: '积分版签到', needsAuthentication: true, delayAfter: 900, async run() {
          const permit = protectDailyWrite(env, now, identity);
          if (permit.state === 'confirmed') return {status: 'alreadyComplete', detail: '已有今天本人官方签到回执'};
          if (permit.state === 'pending') return {status: 'skipped', detail: '今天已尝试提交且回执不明，请在官方小程序查看'};
          const outcome = await call('/api/operate/wx/record/signIn', 'POST', '', true);
          try { permit.confirm(); }
          catch { throw new CheckinError('官方已确认提交，本地回执未能完成，今天请在官方小程序核对'); }
          if (outcome.alreadyComplete) return {status: 'alreadyComplete', detail: '官方确认今日已签到'};
          return {detail: '官方签到接口返回明确成功码 000'};
        }},
        {name: '预约及取消入口', needsAuthentication: true, run: () => ({
          status: 'skipped', detail: appointmentInput ?
            '收到旧预约选项，活动预约和取消均须在官方小程序分别确认办理' :
            '需预约或取消时，请在官方小程序查看本人预约状态并办理',
        })},
        {name: '会员商城', needsAuthentication: true,
          run: () => ({status: 'skipped', detail: '请在官方小程序按实际需要浏览会员商城'})},
        {name: '最终积分查询', needsAuthentication: true, run: assets},
      ];
    },
  };
}

function scheduledMode(now) {
  const hours = now.getHours(), minutes = now.getMinutes();
  if (hours === 2 && minutes === 33) return 'member';
  if ((hours === 8 || hours === 12) && minutes === 16) return 'points';
  return '';
}

function withMemberEnv(config, env) {
  return {...config, readInputs: () => ({entries: rows(env.ALL_GIRLS_TOKEN, false)}),
    readDryFlag: () => (env.ALL_GIRLS_DRY_RUN || '').trim().toLowerCase()};
}

function main(args = process.argv.slice(2), dependencies = {}) {
  const env = dependencies.env || process.env;
  const now = dependencies.now || new Date();
  if (args.length === 1 && args[0] === '--auth-check') return runCheckin(withMemberEnv(authCheckConfig(), env), dependencies);
  const member = withMemberEnv(TASK, env);
  const points = pointsTask(env, now);
  if (args.length === 1 && args[0] === '--member') return runCheckin(member, dependencies);
  if (args.length === 1 && args[0] === '--points') return runCheckin(points, dependencies);
  if (args.length) {
    return runCheckin({...member, readInputs: () => ({entries: [], blockingError: '请选择 --member、--points 或 --auth-check'})}, dependencies);
  }
  const mode = scheduledMode(now);
  const memberConfigured = rows(env.ALL_GIRLS_TOKEN, false).length > 0;
  const pointsConfigured = rows(env.synshd, true).length > 0;
  if (mode === 'member' && memberConfigured) return runCheckin(member, dependencies);
  if (mode === 'points' && pointsConfigured) return runCheckin(points, dependencies);
  if (!mode) {
    const pointsDry = !FALSE_VALUES.has(points.readDryFlag());
    const memberDry = !FALSE_VALUES.has(member.readDryFlag());
    if (pointsDry && (pointsConfigured || !memberDry)) return runCheckin(points, dependencies);
    if (memberDry) return runCheckin(member, dependencies);
  }
  const scheduleSkipReason = mode === 'member' ? '本时段使用 ALL_GIRLS_TOKEN，未配置该凭据' :
    mode === 'points' ? '本时段使用 synshd，未配置该凭据' : '当前时段未匹配旧任务 02:33、08:16、12:16';
  return runCheckin({...member, scheduleSkipReason, readInputs: () => ({entries: []})}, dependencies);
}

module.exports = {authCheckConfig, TASK, runCheckin, requestJson, main, scheduledMode};

if (require.main === module) {
  main().then(exitCode => { process.exitCode = exitCode; }).catch(() => {
    console.error('任务内部错误，详细信息已隐藏');
    process.exitCode = 1;
  });
}
