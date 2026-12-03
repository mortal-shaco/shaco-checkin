// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// name: 小牛电动社区任务（安全维护版）
// cron: 40 1 * * *
// SPDX-License-Identifier: MIT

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
const SERVICE_LIMIT = /验证码|人机验证|安全验证|风控|限流|访问频繁|请求频繁|操作频繁|稍后再试|captcha|too many requests/i;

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
      if ([403, 412, 418, 423, 429, 451, 503].includes(response.statusCode)) {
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
  const data = {status, task: config.title, catalogId: config.catalogId, mode: dryRun ? 'dry-run' : 'live',
    accounts: accounts.length, accountStatistics, success, failed, configurationError: errors.length > 0, tasks, results,
    notification, startTime, finishedAt, elapsedMs, durationMs: elapsedMs, exitCode};
  config.summary?.(data);
  console.log(`TASK_SUMMARY=${JSON.stringify(data)}`);
  console.log(footer);
  return exitCode;
}
// qinglong-node-checkin: end

const TITLE = '小牛电动';
const CATALOG = '9ba3d61418ae2582';
const HOST = 'https://app-api.niu.com';
const AUTH_FIELDS = ['is_self', 'isSelf', 'is_current_user'];


function userId(value) {
  return (typeof value === 'string' || Number.isSafeInteger(value)) && /^\d{1,20}$/.test(String(value))
    ? String(value) : '';
}

function parseOwner(row) {
  const index = row.indexOf('#');
  const token = row.slice(0, index).trim();
  const owner = userId(row.slice(index + 1).trim());
  return index > 0 && /^[!-~]{1,8192}$/.test(token) && owner ? {token, owner} : null;
}

function enabled(name) {
  return TRUE_VALUES.has((process.env[name] || '').trim().toLowerCase());
}

function safeCount(value) {
  return numeric(value) && Number.isFinite(Number(value)) && Number(value) <= 1e12;
}

async function niu(service, owner, route, {body, query} = {}) {
  const url = new URL(HOST + route);
  if (query) url.search = new URLSearchParams(query);
  const headers = {token: owner.token, Accept: 'application/json', 'Content-Type': 'application/json'};
  const agent = (process.env.XNIU_USER_AGENT || '').trim();
  if (agent) {
    if (!/^[ -~]{1,320}$/.test(agent)) throw new CheckinError('本人 App User-Agent 格式错误');
    headers['User-Agent'] = agent;
  }
  const payload = await service(url.toString(), {headers, method: body === undefined ? 'GET' : 'POST', body});
  checkServiceMessage(payload.msg ?? payload.message ?? payload.error);
  if ([403, 412, 429, 503].includes(Number(payload.status))) {
    throw new CheckinError('小牛电动要求验证或限制访问，已停止后续请求', true);
  }
  if (payload.status !== 0) throw new CheckinError('小牛社区没有明确确认操作结果');
  return payload.data;
}

function ownerIsConfirmed(payload, owner) {
  return userId(payload?.userId ?? payload?.user_id ?? payload?.uid) === owner
    || AUTH_FIELDS.some(key => payload?.[key] === true);
}

function currentFollow(profile) {
  const basic = [profile?.is_follow, profile?.isFollow, profile?.follow_status, profile?.followed,
    profile?.user?.is_follow, profile?.user?.isFollow]
    .filter(value => value !== undefined);
  const relations = [profile?.follow_type, profile?.followType, profile?.user?.followType]
    .filter(value => value !== undefined);
  const decoded = basic.map(value => {
    if ([true, 1, '1', 'true'].includes(value)) return true;
    if ([false, 0, '0', 'false'].includes(value)) return false;
    return null;
  });
  for (const type of relations) {
    decoded.push([2, '2'].includes(type) ? true : [0, 1, '0', '1'].includes(type) ? false : null);
  }
  return decoded.length && decoded.every(value => value === decoded[0]) ? decoded[0] : null;
}

function selectedComment() {
  const value = process.env.XNIU_COMMENT_TEXT;
  if (value === undefined || value === '') return null;
  if (!value.trim() || Array.from(value).length > 280 || /[\x00-\x08\x0b-\x1f\x7f]/.test(value)) {
    throw new CheckinError('本人评价正文须填写 1 至 280 字的正常文本');
  }
  return value;
}

function credentialsAndSteps(row, actor, service) {
  const owner = parseOwner(row);
  let proved = false;
  return [
    {name: '读取本人积分', run: async () => {
      const points = await niu(service, owner, '/v5/points/index');
      if (!safeCount(points?.userPoints)) throw new CheckinError('官方未返回明确积分余额');
      const returned = userId(points?.userId ?? points?.user_id ?? points?.uid);
      if (returned && returned !== owner.owner) throw new CheckinError('本人会话与所填用户 ID 不匹配');
      proved = ownerIsConfirmed(points, owner.owner);
      actor.authenticated = true;
      return {detail: '本人积分余额 ' + Number(points.userPoints), values: {points: Number(points.userPoints)}};
    }},
    {name: '核对社区身份', needsAuthentication: true, run: async () => {
      const profile = await niu(service, owner, '/community/api/user/profile', {query: {user_id: owner.owner}});
      if (!profile || ![profile.user_nick_name, profile.nick_name, profile.user_name].some(Boolean)) {
        throw new CheckinError('社区资料未给出可核对字段');
      }
      const returned = userId(profile.user_id ?? profile.userId ?? profile.uid);
      if (returned && returned !== owner.owner) throw new CheckinError('社区资料与所填用户 ID 不一致');
      if (!proved && profile?.is_self === true && (!returned || returned === owner.owner)) proved = true;
      if (!proved) return {status: 'skipped', detail: '社区公开身份可查；官方未确认该 ID 属于本人会话'};
      const id = owner.owner;
      actor.identity = id.length >= 6 ? id.slice(0, 2) + '***' + id.slice(-2) : '官方本人账号';
      return {detail: '已核对本人脱敏身份'};
    }},
    {name: '读社区使用指引', needsAuthentication: true, run: async () => {
      const guide = await niu(service, owner, '/community/api/posts/detail', {query: {id: '1940', version: '2'}});
      if (!guide || typeof guide !== 'object') throw new CheckinError('社区指引未返回有效内容');
      return {detail: '已读取官方社区指引'};
    }},
    {name: '发布本人选择的回答', needsAuthentication: true, run: async () => {
      if (!enabled('XNIU_ENABLE_COMMENT')) return {status: 'skipped', detail: '未开启回答'};
      if (!proved) return {status: 'skipped', detail: '官方未确认本人身份，已暂停发布'};
      const target = userId(process.env.XNIU_QUESTION_ID || '');
      if (!target) return {status: 'skipped', detail: '需要本人选择真实问题，见 XNIU_QUESTION_ID'};
      const list = await niu(service, owner, '/community/api/qa/list',
        {query: {type: '2', category_id: '', page: '1', page_size: '30'}});
      const question=Array.isArray(list?.items) ? list.items.find(item => userId(item?.id) === target) : null;
      if (!question) {
        throw new CheckinError('没有在当前问题列表中核实本人选定的问题');
      }
      const explicit = selectedComment();
      const fallback = (process.env.XNIU_FALLBACK_TEXT || '').trim();
      const {text} = explicit === null ? await qinglongRandomText({fallbacks: [fallback], maxLength: 280})
        : {text: explicit};
      const posted = await niu(service, owner, '/community/api/posts/comments',
        {body: {content: text, object: 2, parent_id: question.id}});
      if (!userId(posted?.comment_id ?? posted?.id)) throw new CheckinError('回答未获得可核实的发布编号，请在官方 App 核对');
      return {detail: '已发布本人选定问题的回答'};
    }},
    {name: '查阅分享任务', needsAuthentication: true, run: async () => ({status: 'skipped',
      detail: enabled('XNIU_ENABLE_SHARE') ? '请从本人 App 向实际对象分享' : '未开启分享'})},
    {name: '变更本人指定的关注', needsAuthentication: true, run: async () => {
      const action = (process.env.XNIU_FOLLOW_ACTION || '').trim();
      const target = userId(process.env.XNIU_FOLLOW_TARGET || '');
      const flag = action === 'follow' ? 'XNIU_ENABLE_FOLLOW' : 'XNIU_ENABLE_UNFOLLOW';
      if (!['follow', 'unfollow'].includes(action) || !enabled(flag) || !target || target === owner.owner) {
        return {status: 'skipped', detail: '关注或取关需指定对象、方向及对应开关'};
      }
      if (!proved) return {status: 'skipped', detail: '官方未确认本人身份，已暂停关系变更'};
      const query = {user_id: target};
      const get = async () => currentFollow(await niu(service, owner, '/community/api/user/profile', {query}));
      const initial = await get();
      const intended = action === 'follow';
      if (initial === null) throw new CheckinError('未能核实该对象的当前关注状态');
      if (initial === intended) return {status: 'alreadyComplete', detail: '官方现有关注关系符合本人配置'};
      await niu(service, owner, '/community/api/user/follow/create', {body: {follow_user_id: target}});
      if (await get() !== intended) throw new CheckinError('关注关系变更结果未知，请在 App 核对');
      return {detail: intended ? '已关注本人指定对象' : '已取消对本人指定对象的关注'};
    }},
  ];
}

async function notifyMember(title, message, dry) {
  if (dry) return 'dry-run';
  const prior = process.env.QINGLONG_NOTIFY;
  const value = (prior || 'auto').trim().toLowerCase();
  if (FALSE_VALUES.has(value)) return 'disabled';
  if (!TRUE_VALUES.has(value)) {
    const selectors=process.env.QINGLONG_NOTIFY_SCRIPTS;
    if (selectors !== undefined) {
      const identities=[CATALOG,'candidate.js','output/candidate.js','scripts/sudojia_xniu.js'];
      const aliases=selectors.split(/[,;\s]+/).filter(Boolean);
      if (!aliases.some(pattern => identities.some(name => {
        const escaped=pattern.replace(/[.+?^$(){}|[\]\\]/g,'\\$&').replace(/\*/g,'.*');
        return new RegExp('^'+escaped+'$').test(name);
      }))) return 'disabled';
    }
  }
  process.env.QINGLONG_NOTIFY = '1';
  try {
    const nodeState = await sendCheckinSummary(title, message, false, 'XNIU_TOKEN');
    if (nodeState === 'sent') return nodeState;
    const directories = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
    const modulePath = directories.map(dir => path.resolve(dir,'notify.py')).find(existsSync);
    const source = 'import importlib.util,sys\np,t,b=sys.argv[1:]\n' +
      'if p:\n s=importlib.util.spec_from_file_location("ql_notify",p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)\nelse:\n import notify as m\n' +
      'raise SystemExit(1 if m.send(t,b) is False else 0)';
    const env = {...process.env}; delete env.XNIU_TOKEN;
    return await new Promise(resolve => {
      execFile('python3',['-c',source,modulePath || '',title,message],
        {timeout:20_000,killSignal:'SIGKILL',env},error => resolve(error ? nodeState : 'sent'));
    });
  } finally {
    if (prior === undefined) delete process.env.QINGLONG_NOTIFY;
    else process.env.QINGLONG_NOTIFY = prior;
  }
}


function config() {
  return {title: TITLE, catalogId: CATALOG, credential: 'XNIU_TOKEN', dryName: 'XNIU_DRY_RUN',
    key: row => parseOwner(row)?.owner || row, valid: row => Boolean(parseOwner(row)), successMarker: '最终状态：成功',
    steps: credentialsAndSteps, notify: notifyMember, secrets: row => [row, parseOwner(row)?.token].filter(Boolean),
    summary: data => {
      const statuses = {success: '成功', 'dry-run': '预演成功', 'partial-failure': '部分失败', failure: '失败',
        'configuration-error': data.mode === 'dry-run' ? '预演失败' : '失败'};
      data.normalizedStatus = data.status;
      data.status = statuses[data.status] || '失败';
      data.ok = data.exitCode === 0;
      data.succeeded = data.success;
      data.successfulAccounts = data.accountStatistics.success + data.accountStatistics.alreadyComplete;
      data.failedAccounts = data.accountStatistics.failed;
    },
  };
}

if (require.main === module) {
  runCheckin(config()).then(code => { process.exitCode = code; });
}
module.exports = {config, runCheckin, CheckinError};
