// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// name: 安慕希每日签到
// cron: 25 0 * * *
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

// qinglong-yili-member: begin
const {execFile} = require('node:child_process');
const {existsSync} = require('node:fs');
const https = require('node:https');
const path = require('node:path');

const GATEWAY = 'https://msmarket.msx.digitalyili.com/gateway/api';
const TRUE_VALUES = new Set(['1', 'true', 'yes', 'on']);
const FALSE_VALUES = new Set(['', '0', 'false', 'no', 'off']);
const ICON = {success: '✅', alreadyComplete: '☑️', skipped: '⏭️', failed: '❌'};
const LABEL = {success: '成功', alreadyComplete: '已完成', skipped: '跳过', failed: '失败'};
const RUN_LABEL = {success: '成功', failure: '失败', 'partial-failure': '部分失败',
  'configuration-error': '配置错误', 'dry-run': '断网预演'};
const NOTICE_LABEL = {sent: '已发送', disabled: '已关闭', unavailable: '不可用', failed: '发送失败', 'dry-run': '断网预演'};
const SERVICE_LIMIT = /验证码|人机验证|安全验证|风控|请求频繁|操作频繁|稍后再试|captcha|too many requests/i;

class MemberError extends Error {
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

function validateResponse(raw, httpStatus, confirm = reply => reply?.status === true) {
  if ([403, 429, 503].includes(httpStatus)) throw new MemberError(`服务限制操作（HTTP ${httpStatus}）`, true);
  if (httpStatus !== 200) throw new MemberError(`服务未确认请求（HTTP ${httpStatus}）`);
  let reply;
  try {
    reply = JSON.parse(raw);
  } catch {
    if (SERVICE_LIMIT.test(raw)) throw new MemberError('服务要求人工验证或调整请求频率', true);
    throw new MemberError('服务回应的格式无法核验');
  }
  if (reply && SERVICE_LIMIT.test(`${reply.message || ''} ${reply.msg || ''}`)) {
    throw new MemberError('服务要求人工验证或调整请求频率', true);
  }
  if (!reply || !confirm(reply)) throw new MemberError('服务未明确确认业务成功，请检查账号登录状态');
  return reply.data;
}

function requestMember(config, accessToken, endpoint, method = 'GET') {
  const body = method === 'POST' ? '{}' : '';
  const headers = {
    [config.tokenHeader || 'Access-Token']: accessToken,
    Accept: 'application/json',
    Referer: `https://servicewechat.com/${config.wechatApp}/${config.frame}/page-frame.html`,
    'User-Agent': 'Mozilla/5.0',
    ...config.headers,
  };
  if (body) Object.assign(headers, {'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(body)});
  return new Promise((resolve, reject) => {
    const request = https.request(`${config.gateway || GATEWAY}${endpoint}`, {method, headers}, response => {
      const chunks = [];
      let count = 0;
      response.on('data', chunk => {
        count += chunk.length;
        if (count > config.maxBytes) {
          reject(new MemberError('服务回应超过读取上限'));
          request.destroy();
        } else {
          chunks.push(chunk);
        }
      });
      response.on('error', () => reject(new MemberError('回应读取失败')));
      response.on('end', () => {
        try {
          resolve(validateResponse(Buffer.concat(chunks).toString('utf8'), response.statusCode, config.confirm));
        } catch (error) {
          reject(error);
        }
      });
    });
    request.setTimeout(15_000, () => request.destroy());
    request.on('error', () => reject(new MemberError('网络错误或超时')));
    request.on('close', () => reject(new MemberError('连接已关闭')));
    request.end(body || undefined);
  });
}

async function sendMemberSummary(title, summary, dryRun, credentialNames = []) {
  if (dryRun) return 'dry-run';
  if (!TRUE_VALUES.has((process.env.QINGLONG_NOTIFY || '').toLowerCase().trim())) return 'disabled';
  const dirs = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  const file = dirs.map(dir => path.resolve(dir, 'sendNotify.js')).find(existsSync);
  if (!file) return 'unavailable';
  const sender = 'const [file, title, body] = process.argv.slice(1); Promise.resolve().then(() => require(file).sendNotify(title, body)).then(result => { if (result === false) process.exitCode = 1; }).catch(() => { process.exitCode = 1; });';
  const env = {...process.env};
  for (const name of credentialNames.filter(Boolean)) delete env[name];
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

async function runMember(config, dependencies = {}) {
  const request = dependencies.request || requestMember;
  const notice = dependencies.notice || sendMemberSummary;
  const pause = dependencies.pause || (ms => new Promise(resolve => setTimeout(resolve, ms)));
  const footerSource = dependencies.footer || qinglongRandomText;
  const started = Date.now();
  const startTime = new Date(started).toISOString();
  const flag = (process.env[config.dryName] || '').trim().toLowerCase();
  const dryRun = !FALSE_VALUES.has(flag);
  const mode = dryRun ? 'dry-run' : 'live';
  const input = (process.env[config.credential] ?? process.env[config.credentialAlias] ?? '')
    .split(/\r?\n/).map(line => line.trim()).filter(Boolean);
  const accounts = [...new Set(input)];
  const inputError = dryRun && !TRUE_VALUES.has(flag) ? `${config.dryName} 须填写 1 或 0`
    : !accounts.length ? `缺少 ${config.credential}，每行填写一个账号 Token` : '';
  const history = [];
  let stopped = false;
  log(`==== ${config.title} 开始 ====`);
  log(`🕐 开始时间：${localDateTime(startTime)}`);
  log(`🎯 运行模式：${dryRun ? '断网预演' : '正式执行'}`);
  log(`📝 账号数量：${accounts.length}`);
  if (inputError) log(`❌ ${inputError}`);

  for (const [index, token] of (inputError ? [] : accounts).entries()) {
    const account = index + 1;
    const began = Date.now();
    const actions = [];
    let identity = `账号${account}`;
    let skipRemaining = stopped ? '服务已停止后续请求' : '';
    const invalidToken = /[^\x21-\x7e]/.test(token);
    let alreadySigned;
    log(`==== 账号 ${account}/${accounts.length} 开始 ====`);
    const call = (endpoint, method) => request(config, token, endpoint, method);
    const wait = async () => { if (config.intervalMs) await pause(config.intervalMs); };
    async function inspectState() {
      const state = await call('/member/sign/status');
      if (!state || typeof state.signed !== 'boolean') throw new MemberError('签到状态无法确认');
      return state.signed;
    }
    async function readStatus() {
      alreadySigned = await inspectState();
      return {detail: alreadySigned ? '确认今日已签到' : '确认今日未签到'};
    }
    const profile = ['读取账号身份', async () => {
      const data = await call(config.identityEndpoint || '/auth/account/user/info');
      if (!data || typeof data !== 'object' || Array.isArray(data)) throw new MemberError('账号资料字段无效');
      const name = [data.nickName, data.username, data.displayName, data.uid]
        .map(value => publicIdentity(value, accounts)).find(Boolean);
      if (config.authOnly && ![data.userId, data.uid, data.id, data.nickName, data.nickname, data.username, data.displayName]
        .some(value => (typeof value === 'string' && value.trim()) || (Number.isSafeInteger(value) && value > 0))) {
        throw new MemberError('账号资料未给出已确认的本人标识');
      }
      if (name) identity = name;
      return {detail: `账号身份已核对${name ? `，${name}` : ''}`};
    }];
    const sign = ['每日签到', async () => {
      if (alreadySigned === undefined) {
        alreadySigned = await inspectState();
        await wait();
      }
      if (alreadySigned) return {status: 'alreadyComplete', detail: '今日已签到'};
      const response = await call('/member/daily/sign', 'POST');
      const reward = response?.dailySign?.bonusPoint;
      if (config.rewardRequired && !numeric(reward)) throw new MemberError('签到奖励字段无效，未确认签到成功');
      if (config.recheck) {
        await wait();
        if (!await inspectState()) throw new MemberError('提交后未确认已签到，已停止重复写入');
      }
      return {detail: `签到成功${numeric(reward) ? `，${config.unit}+${reward}` : '，签到状态已复查'}`};
    }];
    const points = [`${config.unit}查询`, async () => {
      const value = await call('/member/point');
      if (!numeric(value)) throw new MemberError(`${config.unit}返回值无效`);
      return {detail: `当前${config.unit} ${value}`};
    }];
    const stages = config.authOnly ? [profile]
      : config.combinedSign ? [profile, sign, points] : [profile, ['读取签到状态', readStatus], sign, points];
    for (const [number, [task, action]] of stages.entries()) {
      const stageStarted = Date.now();
      let status = 'success';
      let detail;
      try {
        const safePointQuery = config.allowPointCheckOnFailure && task === points[0] && !stopped && !invalidToken;
        if (skipRemaining && !safePointQuery) {
          status = 'skipped';
          detail = skipRemaining;
        } else if (invalidToken) {
          throw new MemberError('Token 含空白或不支持的请求头字符');
        } else if (dryRun) {
          status = 'skipped';
          detail = 'DRY_RUN_OK 断网预演，未发出请求';
        } else {
          const result = await action();
          status = result.status || 'success';
          detail = result.detail;
        }
      } catch (error) {
        status = 'failed';
        detail = error instanceof MemberError ? error.message : '执行异常，详情已隐藏';
        if (error instanceof MemberError && error.stop) stopped = true;
        skipRemaining = stopped ? '服务已停止后续请求' : '前置阶段未完成';
      }
      const elapsedMs = Date.now() - stageStarted;
      actions.push({task, status, detail, elapsedMs});
      log(`${ICON[status]} [${number + 1}/${stages.length}] ${task} · ${detail} · ${(elapsedMs / 1000).toFixed(3)} 秒`);
      if (!dryRun && !skipRemaining && number < stages.length - 1) await wait();
    }
    const tally = countBy(actions, entry => entry.status);
    const signOutcome = actions.find(action => action.task === sign[0])?.status;
    const status = tally.failed ? 'failed' : tally.total === tally.skipped ? 'skipped'
      : signOutcome === 'alreadyComplete' ? 'alreadyComplete' : 'success';
    const elapsedMs = Date.now() - began;
    history.push({account, index: account, identity, ok: !tally.failed, status, durationMs: elapsedMs,
      elapsedMs, ...tally, subtasks: actions});
    log(`📊 === 账号 ${account}/${accounts.length} 任务统计 ===`);
    log(`📋 总数：${tally.total}`);
    log(describe(tally));
    log(`${ICON[status]} ${identity} · ${LABEL[status]} · 耗时 ${(elapsedMs / 1000).toFixed(3)} 秒`);
    log(`==== 账号 ${account}/${accounts.length} 完成 ====`);
    log(`📊 账号进度：${history.length}/${accounts.length} (${(100 * history.length / accounts.length).toFixed(1)}%)`);
  }

  const tasks = countBy(history.flatMap(account => account.subtasks), entry => entry.status);
  const accountStatistics = countBy(history, entry => entry.status);
  const failed = accountStatistics.failed;
  const succeeded = accountStatistics.success + accountStatistics.alreadyComplete;
  const status = inputError ? 'configuration-error' : failed ? (succeeded || (dryRun && accountStatistics.skipped) ? 'partial-failure' : 'failure')
    : dryRun ? 'dry-run' : 'success';
  const exitCode = inputError || failed ? 1 : 0;
  const details = history.map(account => `${ICON[account.status]} ${account.identity} ${LABEL[account.status]}\n${account.subtasks.map(
    item => `  ${ICON[item.status]} ${item.task} ${item.detail}`).join('\n')}`).join('\n');
  const totals = `📋 任务统计 · 总数：${tasks.total}\n${describe(tasks)}\n👥 账号统计 · 总数：${accountStatistics.total}\n${describe(accountStatistics)}`;
  const {text: footer} = await footerSource({dryRun: dryRun || Boolean(inputError) || stopped, timeoutMs: 3000});
  let notification = 'failed';
  try {
    notification = await notice(config.title, [inputError, details, totals, footer].filter(Boolean).join('\n'), dryRun,
      [config.credential, config.credentialAlias]);
  } catch {
    log('⚠️ 通知模块运行失败');
  }
  const finishTime = new Date().toISOString();
  const durationMs = Date.now() - started;
  log('='.repeat(60));
  log('📊 === 汇总统计 ===');
  log(totals);
  log(`📢 通知状态：${NOTICE_LABEL[notification] ?? notification}`);
  log(`⏱️ 总耗时：${(durationMs / 1000).toFixed(3)} 秒`);
  log(`🕐 完成时间：${localDateTime(finishTime)}`);
  log(`==== ${config.title} 完成 · 最终状态：${RUN_LABEL[status]} ====`);
  const report = {task: config.summaryName || config.title, catalogId: config.catalogId, mode, status,
    accounts: accounts.length, success: config.countDryRun && dryRun ? accountStatistics.skipped : succeeded,
    succeeded, failed, configurationError: Boolean(inputError), tasks, totals: tasks, accountStatistics,
    results: history, notification, startTime, finishTime, durationMs, exitCode};
  console.log(`TASK_SUMMARY=${JSON.stringify(report)}`);
  console.log(footer);
  return exitCode;
}
// qinglong-yili-member: end

const TASK = Object.freeze({
  "title": "安慕希每日签到",
  "wechatApp": "wxf2a6206f7e2fd712",
  "frame": 780,
  "credential": "AMX_TOKEN",
  "dryName": "AMX_DRY_RUN",
  "unit": "积分",
  "recheck": true,
  "rewardRequired": false,
  "combinedSign": true,
  "intervalMs": 1500,
  "allowPointCheckOnFailure": true,
  "maxBytes": 262144,
  "headers": {
    "xweb_xhr": "1",
    "scene": "1145",
    "oms": "old"
  },
  "catalogId": "2afe8ef7e443b92b"
});

function authCheckConfig() {
  return {...TASK, title: '安慕希登录检查', summaryName: undefined, authOnly: true};
}

function legacyAuthCheckConfig() {
  return {...TASK, title: '安慕希旧会员登录检查', summaryName: undefined, authOnly: true, frame: 666,
    credential: 'AMX_LEGACY_TOKEN', credentialAlias: 'AMX_TOKEN', gateway: 'https://amxshop.yili.com',
    tokenHeader: 'accesstoken', identityEndpoint: '/api/user/getUser',
    headers: {'Content-Type': 'application/x-www-form-urlencoded'},
    confirm: reply => reply.status !== false && reply.success !== false && !/未登[录陆]|登[录陆]超时/.test(String(reply.msg || ''))
      && reply.data && typeof reply.data === 'object' && !Array.isArray(reply.data)};
}

module.exports = {TASK, runMember, requestMember, authCheckConfig, legacyAuthCheckConfig};

if (require.main === module) {
  const config = process.argv.includes('--legacy-auth-check') ? legacyAuthCheckConfig()
    : process.argv.includes('--auth-check') ? authCheckConfig() : TASK;
  runMember(config).then(exitCode => { process.exitCode = exitCode; }).catch(() => {
    console.error('任务内部错误，详细信息已隐藏');
    process.exitCode = 1;
  });
}
