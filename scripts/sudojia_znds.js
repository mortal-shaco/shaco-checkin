#!/usr/bin/env node
// name: 智能电视签到
// cron: 31 2 * * *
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

const ORIGIN = 'https://www.znds.com';
const SIGN_PAGE = '/plugin.php?id=muanyun_053&mobile=yes';
const STATS = ['积分', '威望', '金币', 'Z币'];

function signPageUrl(url, includeAction) {
  const keys = [...url.searchParams.keys()];
  return url.origin === ORIGIN && url.pathname === '/plugin.php' && !url.username && !url.password && !url.hash
    && new Set(keys).size === keys.length && keys.every(key => ['id', 'mobile', 'op', 'formhash'].includes(key))
    && (!url.searchParams.has('formhash') || /^[a-zA-Z0-9]+$/.test(url.searchParams.get('formhash')))
    && url.searchParams.get('id') === 'muanyun_053' && url.searchParams.get('mobile') === 'yes'
    && url.searchParams.get('op') === (includeAction ? 'checkin' : null);
}

function requestForum(url, {cookie, signAction = false} = {}) {
  const target = new URL(url, ORIGIN);
  if (target.origin !== ORIGIN || target.username || target.password) throw new CheckinError('拒绝非官网请求');
  return new Promise((resolve, reject) => {
    const req = https.request(target, {headers: {Cookie: cookie, 'User-Agent': 'Mozilla/5.0', Accept: 'text/html,application/xml',
      'Accept-Encoding': 'identity', ...(signAction ? {Referer: ORIGIN + SIGN_PAGE} : {})}}, response => {
      const status = response.statusCode;
      if ([403, 412, 418, 429, 503].includes(status) || response.headers['cf-mitigated'] === 'challenge') {
        response.resume();
        reject(new CheckinError(`服务要求验证或限制访问（HTTP ${status}），请在官网核对`, true));
        return;
      }
      if (signAction && [302, 303].includes(status) && response.headers.location) {
        response.resume();
        let location;
        try { location = new URL(response.headers.location, target); }
        catch { reject(new CheckinError('官网签到回执中的跳转无效')); return; }
        if (location.origin === ORIGIN && (location.pathname === '/qiandao.html' || signPageUrl(location, false))) {
          resolve('');
          return;
        }
        reject(new CheckinError('官网跳转到其他流程，请先确认登录及人工验证', true));
        return;
      }
      if (status !== 200) {
        response.resume();
        reject(new CheckinError(`官网请求未获确认（HTTP ${status}）`));
        return;
      }
      const chunks = [];
      let size = 0;
      response.on('data', part => {
        size += part.length;
        if (size > 2_097_152) {
          reject(new CheckinError('官网响应超出读取上限'));
          req.destroy();
          return;
        }
        chunks.push(part);
      });
      response.on('error', () => reject(new CheckinError('官网响应读取失败')));
      response.on('aborted', () => reject(new CheckinError('官网响应中断')));
      response.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')));
    });
    req.setTimeout(15_000, () => req.destroy());
    req.on('error', () => reject(new CheckinError('官网网络请求失败或超时')));
    req.on('close', () => reject(new CheckinError('官网连接中断')));
    req.end();
  });
}

function pageData(html, parse) {
  if (/\/cdn-cgi\/challenge-platform\/|<title>Just a moment/i.test(html)) {
    throw new CheckinError('网站要求人工验证，请在官网继续', true);
  }
  const document = parse(html);
  checkServiceMessage(document('#messagetext, .alert_error, .alert_info').first().text());
  return document;
}

function currentSignState(document) {
  const state = document('.mobile-checkin-title').first().text().trim().replace(/[！!。]+$/, '');
  if (/^(今日已签到|今天已签到|今日已完成签到|已签到|已完成签到|已经签到)$/.test(state)) return true;
  if (/^(今日未签到|尚未签到|还未签到|未签到)$/.test(state)) return false;
  throw new CheckinError('无法核对今日签到状态');
}

function forumSteps(cookie, actor, request, secrets, parse, options) {
  let uid;
  const load = async (route, signAction = false) => pageData(await request(route, {cookie, signAction}), parse);
  const identity = {name: '验证官网登录身份', async run() {
    const page = await load('/');
    const profile = new URL(page('a.avts').first().attr('href') || '/', ORIGIN);
    const profileUid = profile.searchParams.get('uid');
    const logout = page('a[href*="mod=logging"][href*="action=logout"]').length;
    if (profile.origin !== ORIGIN || !logout || !/^\d+$/.test(profileUid || '')) {
      throw new CheckinError('论坛未确认本人登录会话，请在官网更新 Cookie');
    }
    actor.identity = `公开 UID ${publicIdentity(profileUid, secrets)}`.trim();
    if (options.seenUids.has(profileUid)) return {status: 'skipped', detail: '本人论坛账号重复，跳过后续操作'};
    options.seenUids.add(profileUid);
    uid = profileUid;
    actor.authenticated = true;
    return {detail: '本人论坛会话已核验'};
  }};
  if (options.checkOnly) return [identity];
  return [identity,
    {name: '每日签到和状态复查', needsAuthentication: true, async run() {
      const before = await load(SIGN_PAGE);
      if (currentSignState(before)) return {status: 'alreadyComplete', detail: '官网确认今日已签到'};
      const href = before('a.mobile-action-btn[href*="op=checkin"]').first().attr('href');
      const target = new URL(href || '/', ORIGIN);
      if (!signPageUrl(target, true)) throw new CheckinError('官网页面未提供可核对的当日签到入口');
      await load(target.pathname + target.search, true);
      if (!currentSignState(await load(SIGN_PAGE))) throw new CheckinError('官网没有确认今日签到结果，请在官网核对');
      return {detail: '签到成功，已读回官网当日状态'};
    }},
    {name: '可选访问指定用户空间', needsAuthentication: true, async run() {
      if (!options.visitUid) return {status: 'skipped', detail: '未设置 ZNDS_VISIT_UID'};
      if (options.visitUid === uid) throw new CheckinError('指定访问 UID 与本人 UID 相同');
      const page = await load(`/home.php?mod=space&uid=${options.visitUid}`);
      if (!page('#uhd').length || !page('#statistic_content').length) throw new CheckinError('未确认目标空间页面');
      return {detail: '已访问指定用户空间，页面回执已核验'};
    }},
    {name: '查询积分、威望、金币和Z币', needsAuthentication: true, async run() {
      const page = await load(`/home.php?mod=space&uid=${uid}`);
      const values = {};
      page('#statistic_content .xl li').each((_, element) => {
        const row = page(element);
        const label = STATS.find(item => row.text().includes(item));
        const value = row.find('a').first().text().trim();
        if (label && /^-?\d+(?:\.\d+)?$/.test(value)) values[label] = value;
      });
      if (STATS.some(label => values[label] === undefined)) throw new CheckinError('官网积分统计不完整');
      return {detail: STATS.map(label => `${label} ${values[label]}`).join('，'), values};
    }},
  ];
}

async function sendForumSummary(title, body, dryRun, credentialName) {
  const sent = await sendCheckinSummary(title, body, dryRun, credentialName);
  if (sent !== 'unavailable') return sent;
  const dirs = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  const directory = dirs.map(value => path.resolve(value)).find(value => existsSync(path.join(value, 'notify.py'))) || '';
  const env = {...process.env};
  delete env[credentialName];
  const script = 'import sys\nif sys.argv[1]: sys.path.insert(0, sys.argv[1])\nimport notify\nnotify.send(sys.argv[2], sys.argv[3])';
  return new Promise(resolve => execFile('python3', ['-c', script, directory, title, body], {timeout: 20_000, env},
    error => resolve(error ? 'unavailable' : 'sent')));
}

function configFor(env, args, parse) {
  const options = {checkOnly: args.includes('--auth-check'), visitUid: (env.ZNDS_VISIT_UID || '').trim(), seenUids: new Set()};
  const dry = (env.ZNDS_DRY_RUN || '').trim().toLowerCase();
  return {title: options.checkOnly ? '智能电视登录检查' : '智能电视签到', catalogId: 'e69a67d8a3d7b7a9',
    credential: 'ZNDS_COOKIE', cookie: true, dryName: 'ZNDS_DRY_RUN', readDryFlag: () => dry,
    readInputs() {
      const entries = (env.ZNDS_COOKIE || '').split(/\r?\n/).map(value => value.trim()).filter(Boolean);
      const blockingError = !options.checkOnly && options.visitUid && !/^\d+$/.test(options.visitUid) ? 'ZNDS_VISIT_UID 必须为数字'
        : !parse && !TRUE_VALUES.has(dry) ? '缺少已声明的公开依赖 cheerio@1.0.0' : '';
      return {entries, blockingError};
    },
    valid: cookie => /(?:^|;\s*)[^;=]*auth=[^;\s]+/.test(cookie) && /(?:^|;\s*)[^;=]*saltkey=[^;\s]+/.test(cookie)
      && !/[\r\n\x00-\x1f\x7f]/.test(cookie),
    steps: (cookie, actor, request, secrets) => forumSteps(cookie, actor, request, secrets, parse, options), notify: sendForumSummary,
    summary: data => { data.steps = data.tasks; },
  };
}

if (require.main === module) {
  let parse;
  if (FALSE_VALUES.has((process.env.ZNDS_DRY_RUN || '').trim().toLowerCase())) {
    try { parse = require('cheerio').load; } catch { /* The configuration stage reports a missing dependency. */ }
  }
  runCheckin(configFor(process.env, process.argv.slice(2), parse), {request: requestForum})
    .then(code => { process.exitCode = code; });
}

module.exports = {configFor, runCheckin, requestForum};
