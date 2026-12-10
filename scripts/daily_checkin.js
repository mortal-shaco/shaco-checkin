// name: 每日积分签到
// cron: 30 11 * * *
// SPDX-License-Identifier: MIT
// 上游：Wang-JQ77/daily-auto-checkin 的 daily-checkin.js
// 青龙每次调度执行一轮。账号格式及凭据获取方式见导入契约。
// qinglong-notification-tasks: 签到
'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { validateHeaderValue } = require('node:http');
const { randomUUID } = require('node:crypto');
const { execFile } = require('node:child_process');
const { promisify } = require('node:util');
const { setTimeout: sleep } = require('node:timers/promises');

const TITLE = '每日积分签到';
const CATALOG_ID = '6668281a78cdb694';
const RELEASE_PATH = 'scripts/daily_checkin.js';
const TASK_NAME = '签到';
const DUMATE = 'dumate';
const ACCOUNT_ENV = 'DAILY_CHECKIN_ACCOUNTS';
const ENABLED = ['1', 'true', 'yes', 'on'];
const DISABLED = ['0', 'false', 'no', 'off'];
const ARGS = process.argv.slice(2);
const DRY_RUN = ARGS.includes('--dry-run')
  || ENABLED.includes((process.env.DAILY_CHECKIN_DRY_RUN || '').trim().toLowerCase());
const ICONS = { success: '✅', alreadyComplete: '☑️', skipped: '⏭️', failed: '❌' };
const RETRY_DELAYS = [15, 60, 180];

class TaskError extends Error {
  constructor(message, kind = 'business') {
    super(message);
    this.kind = kind;
  }
}

function stamp(date = new Date()) {
  const pad = (n) => String(n).padStart(2, '0');
  return [
    [date.getFullYear(), pad(date.getMonth() + 1), pad(date.getDate())].join('-'),
    [pad(date.getHours()), pad(date.getMinutes()), pad(date.getSeconds())].join(':'),
  ].join(' ');
}

function log(message) {
  console.log(`[${stamp().slice(11)}] ${message}`);
}

function elapsedSeconds(milliseconds) {
  return `${(milliseconds / 1000).toFixed(3)} 秒`;
}

function safeError(error) {
  return error instanceof TaskError ? error.message : '内部执行异常';
}

function object(value) {
  return value && typeof value === 'object' && !Array.isArray(value) ? value : null;
}

async function request(base, route, method, headers) {
  if (DRY_RUN) throw new TaskError('预演禁止发起网络请求');
  const signal = AbortSignal.timeout(30000);
  try {
    const response = await fetch(base + route, {
      method, headers, redirect: 'manual', signal,
      body: method === 'POST' ? '{}' : undefined,
    });
    if (response.status !== 200) {
      await response.body?.cancel();
      return { status: response.status, data: null };
    }
    const chunks = [];
    let size = 0;
    if (response.body) {
      for await (const chunk of response.body) {
        size += chunk.byteLength;
        if (size > 262144) throw new TaskError('接口响应超过大小限制', 'uncertain');
        chunks.push(chunk);
      }
    }
    try {
      const data = object(JSON.parse(Buffer.concat(chunks).toString('utf8')));
      if (data) return { status: response.status, data };
    } catch {
      // 响应原文仅用于解析。
    }
    throw new TaskError('接口响应格式异常', 'uncertain');
  } catch (error) {
    if (error instanceof TaskError) throw error;
    if (signal.aborted) throw new TaskError('请求超时（30 秒）', 'transport');
    throw new TaskError('网络请求失败', 'transport');
  }
}

function verifyHttp(response, authCode, phase) {
  const { status, data } = response;
  if ([302, 401, 403].includes(status) || data?.code === authCode) {
    throw new TaskError('登录凭据失效或被拒绝，请更新本人凭据');
  }
  if (status === 429) throw new TaskError('服务暂时限流，请在后续调度中重试');
  if (status !== 200) {
    throw new TaskError(`${phase}请求失败（HTTP ${status}）`, status >= 500 ? 'transport' : 'business');
  }
}

function flag(value) {
  if (value === true || value === 1) return true;
  if (value === false || value === 0) return false;
  return undefined;
}

function requireFlag(value) {
  const parsed = flag(value);
  if (parsed === undefined) throw new TaskError('签到状态缺少明确标记，已停止领取');
  return parsed;
}

function metric(value, label, suffix = '') {
  if (typeof value === 'string' && /^\d{1,9}$/.test(value)) value = Number(value);
  return Number.isSafeInteger(value) && value >= 0 && value < 1e9 ? `${label}${value}${suffix}` : '';
}

function extra(...values) {
  const details = values.filter(Boolean).join(' / ');
  return details ? `（${details}）` : '';
}

function knownState(checked, response, details = '') {
  return { checked, response, details };
}

function cookieEntries(header) {
  return Array.from(header.matchAll(/(?:^|;)\s*([^\s;=]+)=(?:"([^"]*)"|'([^']*)'|([^;]*))/g),
    ([, name, doubleQuoted, singleQuoted, bare]) => [name, doubleQuoted ?? singleQuoted ?? bare.trim()]);
}

const PRODUCTS = {
  workbuddy: {
    name: 'WorkBuddy',
    base: 'https://copilot.tencent.com',
    statusRoute: '/v2/billing/meter/checkin-activity-status',
    statusMethod: 'POST',
    claimRoute: '/v2/billing/meter/daily-checkin',
    authCode: 401,
    headers(account) {
      return {
        Accept: 'application/json',
        'Content-Type': 'application/json',
        Authorization: `Bearer ${credential(account.token, 'token', true)}`,
        'X-User-Id': credential(account.uid, 'uid', true),
        'User-Agent': 'WorkBuddy/5.12.3',
      };
    },
    status(data) {
      if (data.code !== 0) throw new TaskError('查询签到状态失败');
      const status = object(data.data) || {};
      const flags = [flag(status.today_checked_in), flag(status.checked_in)];
      const details = extra(metric(status.streak_days, '连续 ', ' 天'), metric(status.total_credits, '累计积分 '));
      if (flags.includes(true)) return knownState(true, status, details);
      if (flag(status.active) === false) return { inactive: true, response: status };
      if (flag(status.active) !== true) throw new TaskError('活动状态缺少明确标记，已停止领取');
      return knownState(requireFlag(flags.find((value) => value !== undefined)), status, details);
    },
    claim(data, prior) {
      if (data.code === 0) {
        const result = data.data || {};
        if ([data.today_checked_in, data.checked_in, result.today_checked_in, result.checked_in]
          .some((value) => flag(value) === false)) {
          throw new TaskError('领取响应与签到标记不一致', 'uncertain');
        }
        return {
          status: 'success',
          details: extra(metric(result.today_credit ?? result.daily_credit ?? prior.daily_credit, '积分 +')),
        };
      }
      if (data.code === 10001) {
        return {
          status: 'alreadyComplete',
          details: extra(metric(prior.streak_days, '连续 ', ' 天'), metric(prior.total_credits, '累计积分 ')),
        };
      }
      if (data.code === undefined || [data.msg, data.message].some((value) =>
        typeof value === 'string' && value.includes('已签到'))) {
        throw new TaskError('领取响应未能明确确认本次签到', 'uncertain');
      }
      throw new TaskError('签到业务未成功');
    },
  },
  trae: {
    name: 'Trae Work CN',
    base: 'https://api.trae.cn',
    statusRoute: '/trae/api/v2/ug/checkin_credits/status',
    statusMethod: 'POST',
    claimRoute: '/trae/api/v2/ug/checkin_credits/claim',
    authCode: 1001,
    headers(account) {
      const deviceId = credential(account.deviceId, 'deviceId', true);
      if (!/^\d+$/.test(deviceId)) throw new TaskError('deviceId 须使用客户端已注册的数字设备标识');
      return {
        'Content-Type': 'application/json',
        Authorization: `Cloud-IDE-JWT ${credential(account.token, 'token', true)}`,
        'x-device-id': deviceId,
        'x-device-type': 'Windows',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
      };
    },
    status(data) {
      checkTraeCode(data, '查询签到状态');
      const status = object(data.data) || data;
      if (flag(status.enable) === false) return { inactive: true, response: status };
      return knownState(requireFlag(status.checked_in), status, extra(
        metric(status.credits ?? status.points, '积分 '),
        metric(status.continuous_days ?? status.continuousDays ?? status.streak, '连签 ', ' 天'),
      ));
    },
    claim(data, prior) {
      checkTraeCode(data, '签到', 'uncertain');
      if ([data.checked_in, data.data?.checked_in].some((value) => flag(value) === false)) {
        throw new TaskError('领取响应与签到标记不一致', 'uncertain');
      }
      return {
        status: 'success',
        details: extra(metric((object(data.data) || data).credits ?? prior.credits, '积分 +')),
      };
    },
  },
};

function checkTraeCode(data, phase, missingKind = 'business') {
  if (data.code === 9074 || [data.msg, data.message].some((message) =>
    typeof message === 'string' && message.includes('频繁'))) {
    throw new TaskError('服务拒绝本次操作，请在官方客户端核对登录和设备状态');
  }
  if (data.code !== 0) {
    throw new TaskError(`${phase}未通过业务校验`, data.code === undefined ? missingKind : 'business');
  }
}

function credential(value, field, noSpaces = false) {
  if (typeof value !== 'string' || !value || value !== value.trim()
    || (noSpaces && /\s/.test(value))) throw new TaskError(`${field} 缺失或格式错误`);
  try {
    validateHeaderValue(field, value);
  } catch {
    throw new TaskError(`${field} 含有无效的请求头字符`);
  }
  return value;
}

function parseAccounts() {
  const lines = (process.env[ACCOUNT_ENV] || '').split(/\r?\n/).filter((line) => line.trim());
  const accounts = lines.map((line, i) => {
    const split = line.indexOf('|');
    const product = split < 0 ? '' : line.slice(0, split).trim().toLowerCase();
    return { number: i + 1, product, payload: split < 0 ? '' : line.slice(split + 1) };
  });
  const onlyIndex = ARGS.indexOf('--only');
  const onlyArg = ARGS.find((arg) => arg.startsWith('--only='));
  const selection = onlyArg === undefined
    ? (onlyIndex < 0 ? (process.env.DAILY_CHECKIN_PRODUCT || '') : ARGS[onlyIndex + 1])
    : onlyArg.slice('--only='.length);
  const product = (selection || '').trim().toLowerCase();
  const knownProduct = (name) => name === DUMATE || Object.hasOwn(PRODUCTS, name);
  if ((onlyIndex >= 0 || onlyArg !== undefined || product) && !knownProduct(product)) {
    return { accounts, error: '产品选择无效，请使用 workbuddy 或 trae，DuMate 已迁移' };
  }
  const selected = product
    ? accounts.filter((account) => !knownProduct(account.product) || account.product === product)
    : accounts;
  if (!selected.length) return { accounts: selected, error: `请在 ${ACCOUNT_ENV} 填写选定产品的账号` };
  if (new Set(selected.filter((account) => knownProduct(account.product))
    .map((account) => account.product)).size > 1) {
    return { accounts: selected, error: '每轮只执行一个产品，请通过 DAILY_CHECKIN_PRODUCT 或 --only 选择' };
  }
  return { accounts: selected };
}

function parseCredentials(account, product) {
  if (!product) throw new TaskError('账号行应以受支持的产品标识和竖线开头');
  let fields;
  try {
    fields = object(JSON.parse(account.payload));
  } catch {
    throw new TaskError('竖线后的凭据应使用单行 JSON 对象');
  }
  if (!fields) throw new TaskError('竖线后的凭据应使用单行 JSON 对象');
  return { fields, headers: product.headers(fields) };
}

function printIdentity(label, response, fields) {
  if (!response) return false;
  const identityKeys = ['nickname', 'nickName', 'displayName', 'display_name', 'username', 'userName',
    'user_name', 'publicUid', 'publicUID', 'public_uid'];
  const secrets = Object.entries(fields).filter(([, value]) => typeof value === 'string' && value);
  if (typeof fields.cookie === 'string') {
    for (const [, value] of cookieEntries(fields.cookie)) {
      if (value) secrets.push(['cookie', value]);
    }
  }
  const values = [object(response.user), object(response.account), response];
  for (const entry of values.filter(Boolean)) {
    for (const key of identityKeys) {
      let value = Object.hasOwn(entry, key) ? entry[key] : undefined;
      const publicUid = key.startsWith('public');
      if (publicUid && Number.isSafeInteger(value)) value = String(value);
      if (typeof value === 'string' && value.trim() && value.length <= 120
        && !/[\p{Cc}\p{Cf}\u2028\u2029]/u.test(value)
        && !/(?:\+?86[- ]?)?1[3-9]\d{9}|\+\d{7,15}/.test(value)
        && !/(?:Bearer |Cloud-IDE-JWT |(?:Cookie|Token|Session)\s*[:=])/i.test(value)
        && !secrets.some(([field, secret]) => {
          if (publicUid && field === 'uid' && value === secret) return false;
          return value === secret || (secret.length >= 5 && value.includes(secret));
        })) {
        log(`${label} 官方账号：${value}`);
        return true;
      }
    }
  }
  return false;
}

async function queryStatus(product, headers, label) {
  for (let attempt = 0; ; attempt++) {
    try {
      const response = await request(product.base, product.statusRoute, product.statusMethod, headers);
      verifyHttp(response, product.authCode, '查询状态');
      return { ...product.status(response.data), envelope: response.data };
    } catch (error) {
      if (error.kind !== 'transport' || attempt === RETRY_DELAYS.length) throw error;
      const wait = RETRY_DELAYS[attempt];
      log(`${label} ⚠️ ${safeError(error)}，${wait} 秒后重试状态查询`);
      await sleep(wait * 1000);
    }
  }
}

async function checkin(product, auth, label, stage) {
  let identified = false;
  function identify(...responses) {
    if (!identified) identified = responses.some((response) => printIdentity(label, response, auth.fields));
  }
  const state = await stage('查询签到状态', async (prefix) => {
    const result = await queryStatus(product, auth.headers, prefix);
    identify(result.response, result.envelope);
    return result;
  }, (value) => {
    if (value.inactive) return '⏭️ 签到活动未开放';
    if (value.checked) return '☑️ 今日已签到' + value.details;
    return '✅ 今日尚未签到' + value.details;
  });

  try {
    return await stage('领取签到积分', async (prefix) => {
      if (state.inactive) return { status: 'skipped', message: '签到活动未开放，未领取' };
      if (state.checked) return { status: 'alreadyComplete', message: '今日已签到' + state.details };
      try {
        const response = await request(product.base, product.claimRoute, 'POST', auth.headers);
        verifyHttp(response, product.authCode, '签到');
        const result = product.claim(response.data, state.response);
        identify(object(response.data.data), object(response.data.result), response.data);
        return {
          status: result.status,
          message: (result.status === 'success' ? '签到成功' : '今日已签到') + result.details,
        };
      } catch (error) {
        if (!['transport', 'uncertain'].includes(error.kind)) throw error;
        log(`${prefix} · ⚠️ ${safeError(error)}，复查签到状态`);
        const current = await queryStatus(product, auth.headers, prefix);
        identify(current.response, current.envelope);
        if (!current.checked) throw new TaskError('领取结果未获确认，已停止本轮领取');
        return { status: 'alreadyComplete', message: '复查确认今日已签到' + current.details };
      }
    }, (result) => `${ICONS[result.status]} ${result.message}`);
  } catch (error) {
    return { status: 'failed', message: `${safeError(error)}（领取前查询显示今日尚未签到）${state.details}` };
  }
}

async function withProductLock(product, action) {
  const owner = typeof process.getuid === 'function' ? process.getuid() : 'local';
  const lock = path.join(os.tmpdir(), `qinglong-${CATALOG_ID}-${owner}-${product}.lock`);
  try {
    fs.mkdirSync(lock, { mode: 0o700 });
  } catch (error) {
    throw new TaskError(error.code === 'EEXIST' ? '同产品签到锁已被占用' : '无法建立签到互斥锁');
  }
  try {
    return await action();
  } finally {
    try {
      fs.rmdirSync(lock);
    } catch {
      log('⚠️ 无法清理本次签到互斥锁');
    }
  }
}

async function runAccount(account) {
  if (account.product === DUMATE) {
    const message = 'DuMate 已迁移，请将该任务改为 python3 scripts/dumate_daily.py --include-daily-checkin';
    return { number: account.number, name: '杜搭子（DuMate）', status: 'skipped', message };
  }
  const product = Object.hasOwn(PRODUCTS, account.product) ? PRODUCTS[account.product] : null;
  const name = product?.name || '产品未识别';
  const label = `账号 ${account.number} · ${name}`;
  let stageNumber = 0;
  async function stage(title, action, describe) {
    const began = Date.now();
    const prefix = `${label} | 阶段 ${++stageNumber} ${title}`;
    log(`${prefix} · 开始`);
    try {
      const result = await action(prefix);
      log(`${prefix} · ${describe(result)} · ${elapsedSeconds(Date.now() - began)}`);
      return result;
    } catch (error) {
      log(`${prefix} · ❌ ${safeError(error)} · ${elapsedSeconds(Date.now() - began)}`);
      throw error;
    }
  }

  let result;
  let configurationError = false;
  try {
    configurationError = true;
    const auth = await stage('校验账号参数', () => parseCredentials(account, product), () => '✅ 参数格式通过');
    configurationError = false;
    if (DRY_RUN) {
      await stage('查询签到状态', () => null, () => '⏭️ 预演跳过网络请求');
      result = await stage('领取签到积分', () => ({
        status: 'skipped', message: '预演完成，已校验参数格式',
      }), (outcome) => `⏭️ ${outcome.message}`);
    } else {
      result = await withProductLock(account.product, () => checkin(product, auth, label, stage));
    }
  } catch (error) {
    result = { status: 'failed', message: safeError(error) };
  }
  return { number: account.number, name, ...result, configurationError };
}

function count(results) {
  const counts = { total: results.length, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };
  for (const result of results) counts[result.status]++;
  return counts;
}

function statistics({ total, success, alreadyComplete, skipped, failed }) {
  return `共 ${total} 项，成功 ${success}，已完成 ${alreadyComplete}，跳过 ${skipped}，失败 ${failed}`;
}

function printStatistics(name, totals, total = totals.total) {
  console.log(`${name} · 总数：${total}`);
  console.log(`✅ 成功：${totals.success}`);
  console.log(`☑️ 已完成：${totals.alreadyComplete}`);
  console.log(`⏭️ 跳过：${totals.skipped}`);
  console.log(`❌ 失败：${totals.failed}`);
  if (total > totals.total) console.log(`未处理：${total - totals.total}`);
}

function printProgress(processed, total) {
  const percent = total === 0 ? 0 : Math.floor(processed * 100 / total);
  log(`账号进度：${processed}/${total}（${percent}%）`);
}

function listedForNotification() {
  const mode = (process.env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase();
  if (DISABLED.includes(mode) || (!ENABLED.includes(mode) && mode !== 'auto')) return false;
  const list = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (list === undefined) return true;
  const absolutePath = __filename.split(path.sep).join('/');
  const firstScripts = absolutePath.indexOf('/scripts/');
  const relativePath = firstScripts < 0 ? path.basename(__filename) : absolutePath.slice(firstScripts + 9);
  const filename = path.basename(__filename);
  const releaseFilename = path.basename(RELEASE_PATH);
  return list.split(/[,;\s]+/).filter(Boolean).some((selector) => {
    if ([CATALOG_ID, relativePath, filename, RELEASE_PATH, releaseFilename].includes(selector)) return true;
    if (!/[*?]/.test(selector) || selector.includes('/')) return false;
    const pattern = new RegExp('^' + selector.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*')
      .replace(/\?/g, '.') + '$');
    return pattern.test(filename) || pattern.test(releaseFilename);
  });
}

function notificationText(configurationError, accountCount, totals, taskDetails, results, elapsed, footer) {
  const lines = [
    `账号共 ${accountCount} 个，成功 ${totals.success}，已完成 ${totals.alreadyComplete}，跳过 ${totals.skipped}，失败 ${totals.failed}`,
  ];
  if (accountCount > totals.total) lines[0] += `，未处理 ${accountCount - totals.total}`;
  for (const [name, detail] of Object.entries(taskDetails)) {
    const total = detail.success + detail.already_complete + detail.skipped + detail.failed;
    const counts = { total, ...detail, alreadyComplete: detail.already_complete };
    lines.push(`${name}统计 · ${statistics(counts)}，业务用时 ${elapsedSeconds(elapsed)}`);
  }
  if (configurationError) lines.push(configurationError);
  for (const result of results) {
    const outcome = { success: '成功', alreadyComplete: '已完成', skipped: '跳过', failed: '失败' }[result.status];
    lines.push(`账号 ${result.number} ${result.name} · 签到 ${outcome} · ${result.message}`);
  }
  lines.push(footer);
  return lines.join('\n');
}

async function notify(body) {
  let timer;
  try {
    if (DRY_RUN) return '已跳过（断网预演）';
    if (!listedForNotification()) return '已关闭或不在通知名单';
    const api = typeof QLAPI === 'undefined' ? globalThis.QLAPI : QLAPI;
    if (typeof api?.systemNotify === 'function') {
      const timeout = new Promise((_, reject) => {
        timer = setTimeout(() => reject(new Error()), 15000);
      });
      const response = await Promise.race([api.systemNotify({ title: TITLE, content: body }), timeout]);
      if (response === false || (response?.code != null && ![0, 200].includes(response.code))) return '发送失败';
      return '已发送';
    }
    const directories = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
    const helper = directories.map((dir) => path.resolve(dir, 'sendNotify.js')).find((file) => fs.existsSync(file));
    if (!helper) return '青龙通知组件不可用';
    const env = { ...process.env };
    delete env[ACCOUNT_ENV];
    const runner = `
      const [file, title, body] = process.argv.slice(1);
      Promise.resolve().then(() => require(file).sendNotify(title, body)).then(
        (value) => { if (value === false) process.exitCode = 1; },
        () => { process.exitCode = 1; }
      );
    `;
    await promisify(execFile)(process.execPath, ['-e', runner, helper, TITLE, body], {
      env, timeout: 15000, killSignal: 'SIGKILL',
    });
    return '已发送';
  } catch {
    return '发送失败';
  } finally {
    clearTimeout(timer);
  }
}

function writeLegacyState(results, finishedAt) {
  const directory = process.env.CHECKIN_BASE_DIR;
  if (DRY_RUN || !directory || !results.length) return;
  const state = path.resolve(directory, 'state.json');
  const temporary = path.join(path.dirname(state), `.daily-checkin-${randomUUID()}.tmp`);
  const detail = results.map((result) => ({
    name: result.name,
    ok: ['success', 'alreadyComplete'].includes(result.status),
    msg: result.message,
  }));
  const lastRun = {
    when: finishedAt,
    date: finishedAt.slice(0, 10),
    mode: 'real',
    success: detail.filter((result) => result.ok).length,
    total: detail.length,
    detail,
  };
  try {
    fs.mkdirSync(path.dirname(state), { recursive: true, mode: 0o700 });
    const existing = fs.lstatSync(state, { throwIfNoEntry: false });
    let prior = {};
    if (existing) {
      if (!existing.isFile() || existing.size > 262144) throw new Error();
      prior = object(JSON.parse(fs.readFileSync(state, 'utf8')));
      if (!prior) throw new Error();
    }
    fs.writeFileSync(temporary, JSON.stringify({ ...prior, lastRun }, null, 2) + '\n', { flag: 'wx', mode: 0o600 });
    fs.renameSync(temporary, state);
  } catch {
    log('⚠️ 无法写入脱敏的本轮状态文件');
  } finally {
    try {
      fs.rmSync(temporary, { force: true });
    } catch {
      // 状态文件写入不改变业务退出码。
    }
  }
}

async function main() {
  const started = new Date();
  const mode = DRY_RUN ? 'dry-run' : 'real';
  const results = [];
  console.log(`==== ${TITLE} 开始 ====`);
  console.log(`开始时间：${stamp(started)}`);
  console.log(`运行模式：${DRY_RUN ? '断网预演' : '正式运行'}`);
  const configStarted = Date.now();
  const config = parseAccounts();
  const accountCount = config.accounts.length;
  console.log(`账号数量：${accountCount}`);
  log(`计划处理账号 ${accountCount} 个`);
  if (config.error) {
    log(`阶段 1 校验任务配置 · ❌ ${config.error} · ${elapsedSeconds(Date.now() - configStarted)}`);
    printProgress(0, accountCount);
  }
  if (!config.error) {
    for (const account of config.accounts) {
      const index = results.length + 1;
      console.log(`==== 账号 ${index}/${accountCount} 开始 ====`);
      const accountStarted = Date.now();
      const result = await runAccount(account);
      results.push(result);
      log(`账号 ${result.number} · ${result.name} · ${ICONS[result.status]} ${result.message}`
        + ` · ${statistics(count([result]))} · ${elapsedSeconds(Date.now() - accountStarted)}`);
      console.log(`==== 账号 ${index}/${accountCount} 完成 ====`);
      if (results.length % 10 === 0 || results.length === accountCount) {
        printProgress(results.length, accountCount);
      }
    }
  }

  const totals = count(results);
  const taskDetails = { [TASK_NAME]: {
    success: totals.success, already_complete: totals.alreadyComplete, skipped: totals.skipped, failed: totals.failed,
  } };
  const verified = totals.success + totals.alreadyComplete;
  const migrated = !config.error && config.accounts.every((account) => account.product === DUMATE);
  const exitCode = !config.error && (migrated || (DRY_RUN ? totals.failed === 0 : verified === accountCount)) ? 0 : 1;
  const status = migrated ? 'migrated'
    : config.error || (results.length && results.every((result) => result.configurationError))
    ? 'configuration-error'
    : exitCode === 0 ? (DRY_RUN ? 'dry-run' : 'success')
      : (verified || (DRY_RUN && totals.skipped)) ? 'partial-failure' : 'failure';
  if (!migrated) writeLegacyState(results, stamp());
  const { text: footer } = await qinglongRandomText({ dryRun: DRY_RUN });
  const body = notificationText(config.error, accountCount, totals, taskDetails, results, Date.now() - started, footer);
  const notification = migrated ? '已跳过（任务已迁移）'
    : await notify(body);
  const finished = new Date();
  const statusText = {
    success: '业务已核验', 'dry-run': '断网预演', 'partial-failure': '部分账号未完成',
    failure: '业务未完成', 'configuration-error': '配置错误', migrated: '已迁移',
  }[status];
  console.log('📊 === 汇总统计 ===');
  printStatistics('任务统计', totals);
  printStatistics('账号统计', totals, accountCount);
  console.log(`总耗时：${elapsedSeconds(finished - started)}`);
  console.log(`通知状态：${notification}`);
  console.log(`完成时间：${stamp(finished)}`);
  console.log(`最终状态：${DRY_RUN && exitCode === 0 ? '断网预演' : statusText}`);
  console.log('TASK_SUMMARY=' + JSON.stringify({
    status, mode, accountCount, accounts: totals, tasks: totals,
    results: results.map(({ configurationError, ...result }) => result),
    startTime: started.toISOString(), finishTime: finished.toISOString(),
    durationMs: finished - started, notification, exitCode, task_details: taskDetails,
  }));
  console.log(footer);
  process.exitCode = exitCode;
}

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

main();
