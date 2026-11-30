#!/usr/bin/env node
// name: 掘金每日签到
// cron: 25 11 * * *
// SPDX-License-Identifier: MIT
// 上游：qq284590533/jujin_auto_sign，app.js（84f5c920e6d595451a19ae6cce510ab797898f95）
'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
const { spawnSync } = require('node:child_process');
const { existsSync } = require('node:fs');
const { validateHeaderValue } = require('node:http');
const https = require('node:https');
const path = require('node:path');

const TASK_NAME = '掘金每日签到';
const CATALOG_ID = '05d13c6c34361c4d';
const API = 'https://api.juejin.cn';
const USER_AGENT = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.131 Safari/537.36 Edg/92.0.902.67';
const REQUEST_TIMEOUT_MS = 12000;
const NOTIFY_TIMEOUT_MS = 10000;
const MAX_RESPONSE_BYTES = 256 * 1024;
const TRUE_VALUES = new Set(['1', 'true', 'yes', 'on']);
const FALSE_VALUES = new Set(['0', 'false', 'no', 'off']);
const STATUS_ICON = { success: '✅', alreadyComplete: '☑️', skipped: '⏭️', failure: '❌' };
const FINAL_STATUS = {
  success: '成功',
  'dry-run': '预演通过',
  'partial-failure': '部分失败',
  failure: '失败',
  'configuration-error': '配置错误',
};

class TaskError extends Error {}

function log(message) {
  console.log(`[${new Date().toTimeString().slice(0, 8)}] ${message}`);
}

function toggle(name) {
  const value = (process.env[name] || '').trim().toLowerCase();
  if (TRUE_VALUES.has(value)) return true;
  if (!value || FALSE_VALUES.has(value)) return false;
  throw new TaskError(`${name} 必须设置为 1 或 0`);
}

function readAccount(line) {
  const delimiter = line.indexOf('|');
  if (delimiter < 1) throw new TaskError('账号应包含请求查询参数和 Cookie，并用竖线连接');
  const query = new URLSearchParams(line.slice(0, delimiter).trim());
  const cookie = line.slice(delimiter + 1);
  const values = ['aid', 'uuid', '_signature'].map((name) => {
    const matches = query.getAll(name);
    if (matches.length !== 1 || !matches[0] || /[\s\u0000-\u001f\u007f\ufffd]/u.test(matches[0])) {
      throw new TaskError(`查询参数 ${name} 必须提供一个有效值`);
    }
    return matches[0];
  });
  const [aid, uuid, signature] = values;
  if (!/^[0-9]+$/.test(aid)) throw new TaskError('查询参数 aid 必须为数字');
  if (!cookie.split(';').some((field) => /^\s*[^\s=]+=[^\r\n]+$/.test(field))) {
    throw new TaskError('Cookie 应使用浏览器请求头的键值格式');
  }
  try {
    validateHeaderValue('Cookie', cookie);
  } catch {
    throw new TaskError('Cookie 包含请求头不允许的字符');
  }
  return { aid, uuid, signature, cookie };
}

function requestJson(account, method, endpoint, { signed = false, body } = {}) {
  const url = new URL(endpoint, API);
  url.searchParams.set('aid', account.aid);
  url.searchParams.set('uuid', account.uuid);
  if (signed) url.searchParams.set('_signature', account.signature);
  const headers = { Cookie: account.cookie, 'User-Agent': USER_AGENT, Accept: 'application/json' };
  const payload = body === undefined ? undefined : JSON.stringify(body);
  if (payload !== undefined) {
    headers['Content-Type'] = 'application/json';
    headers['Content-Length'] = Buffer.byteLength(payload);
  }

  return new Promise((resolve, reject) => {
    const request = https.request(url, { method, headers }, (response) => {
      if (response.statusCode < 200 || response.statusCode >= 300) {
        fail(`HTTP 状态 ${response.statusCode}`);
        return;
      }
      const chunks = [];
      let received = 0;
      response.on('data', (chunk) => {
        received += chunk.length;
        if (received > MAX_RESPONSE_BYTES) fail('响应超出长度限制');
        else chunks.push(chunk);
      });
      response.on('error', () => fail('响应传输失败'));
      response.on('end', () => {
        clearTimeout(timer);
        try {
          resolve(JSON.parse(Buffer.concat(chunks).toString('utf8')));
        } catch {
          reject(new TaskError('响应无法解析为 JSON'));
        }
      });
    });
    const timer = setTimeout(() => fail('请求超时'), REQUEST_TIMEOUT_MS);
    function fail(message) {
      clearTimeout(timer);
      reject(new TaskError(message));
      request.destroy();
    }
    request.on('error', () => fail('网络请求失败'));
    request.end(payload);
  });
}

async function growthRequest(account, method, endpoint, options) {
  const response = await requestJson(account, method, endpoint, options);
  const code = response?.err_no;
  if (endpoint === '/user_api/v1/bugfix/collect') {
    // 上游用领取接口的 success 消息确认单次领取结果。
    if (response?.err_msg === 'success' && (code === undefined || code === 0 || code === '0')) return response.data;
    if (code === 0 || code === '0') throw new TaskError('领取接口未确认成功');
  }
  if (code === 0 || code === '0') return response.data;
  if ((typeof code === 'number' || typeof code === 'string') && /^-?[1-9][0-9]{0,8}$/.test(String(code))) {
    throw new TaskError(`接口返回业务错误码 ${code}`);
  }
  throw new TaskError('接口响应缺少可验证的成功状态');
}

function officialIdentity(data, account) {
  const cookieValues = account.cookie.split(';').map((field) => field.slice(field.indexOf('=') + 1).trim());
  const secrets = [account.uuid, account.signature, account.cookie, ...cookieValues].filter(Boolean);
  for (const user of [data, data?.user_info, data?.user]) {
    for (const key of ['nickname', 'nick_name', 'nickName', 'user_name', 'username', 'userName', 'display_name', 'displayName', 'public_uid', 'publicUid', 'user_id']) {
      const value = user?.[key];
      const identity = Number.isSafeInteger(value) ? String(value) : value;
      if (typeof identity !== 'string' || !identity.trim()) continue;
      if (/[\p{Cc}\p{Bidi_Control}\p{Zl}\p{Zp}]/u.test(identity) || /(?:^|\D)(?:\+?86[ -]?)?1[3-9]\d{9}(?!\d)/.test(identity)) continue;
      if (secrets.some((secret) => identity === secret || (secret.length >= 8 && identity.includes(secret)))) continue;
      return identity;
    }
  }
  return '';
}

function countValue(value) {
  if (typeof value === 'string' && /^[0-9]+$/.test(value)) value = Number(value);
  return Number.isSafeInteger(value) && value >= 0 ? value : null;
}

async function checkIn(account, label) {
  const data = await growthRequest(account, 'POST', '/growth_api/v1/check_in', { signed: true });
  const identity = officialIdentity(data, account);
  if (identity) log(`${label}｜官方账号 ${identity}`);
  const earned = countValue(data?.incr_point);
  const balance = countValue(data?.sum_point);
  const details = [earned === null ? '' : `获得矿石 ${earned}`, balance === null ? '' : `矿石余额 ${balance}`];
  return { status: 'success', detail: ['签到成功', ...details.filter(Boolean)].join('，') };
}

async function freeDraw(account, label) {
  const data = await growthRequest(account, 'GET', '/growth_api/v1/lottery_config/get');
  const freeCount = countValue(data?.free_count);
  if (freeCount === null) throw new TaskError('接口未提供可验证的免费次数');
  log(`${label}｜已查询免费抽奖次数 ${freeCount}`);
  if (freeCount === 0) return { status: 'skipped', detail: '免费次数为零' };
  await growthRequest(account, 'POST', '/growth_api/v1/lottery/draw', { signed: true });
  return { status: 'success', detail: '已抽奖一次' };
}

async function dipLucky(account, historyId) {
  await growthRequest(account, 'POST', '/growth_api/v1/lottery_lucky/dip_lucky', {
    body: { lottery_history_id: historyId },
  });
  return { status: 'success', detail: '沾喜气成功' };
}

function bugField(value) {
  return (typeof value === 'string' && value.trim() && value.length <= 128) || Number.isSafeInteger(value);
}

async function collectBugs(account, label) {
  const seen = new Set();
  let collected = 0;
  for (let round = 1; round <= 10; round += 1) {
    try {
      const data = await growthRequest(account, 'POST', '/user_api/v1/bugfix/not_collect', { body: {} });
      if (!Array.isArray(data)) throw new TaskError('未领取列表格式无效');
      log(`${label}｜第 ${round} 次查询返回 ${data.length} 项`);
      if (data.length === 0) {
        return collected === 0
          ? { status: 'alreadyComplete', detail: '没有待领取的 Bug' }
          : { status: 'success', detail: `已领取 ${collected} 项 Bug` };
      }
      if (collected + data.length > 50 || round === 10) throw new TaskError('达到本轮领取或查询上限');
      const pending = data.map((entry) => {
        const { bug_time, bug_type } = entry || {};
        if (!bugField(bug_time) || !bugField(bug_type)) throw new TaskError('未领取列表缺少有效的 Bug 字段');
        const key = JSON.stringify([String(bug_time), String(bug_type)]);
        if (seen.has(key)) throw new TaskError('未领取列表包含重复项，已停止领取');
        seen.add(key);
        return { bug_time, bug_type };
      });
      for (const body of pending) {
        await growthRequest(account, 'POST', '/user_api/v1/bugfix/collect', { body });
        collected += 1;
        log(`${label}｜第 ${collected} 项 Bug 领取成功`);
      }
    } catch (error) {
      const reason = error instanceof TaskError ? error.message : '处理未完成';
      throw new TaskError(`${reason}，已确认领取 ${collected} 项`);
    }
  }
}

function emptySteps() {
  return { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failure: 0 };
}

function stepCounts(steps) {
  return `总计 ${steps.total}｜成功 ${steps.success}｜已完成 ${steps.alreadyComplete}｜跳过 ${steps.skipped}｜失败 ${steps.failure}`;
}

async function runAccount(line, index, settings, taskSteps, configurationError) {
  const label = `账号 ${index + 1}`;
  const started = Date.now();
  const steps = emptySteps();
  let account;
  log(`—— ${label} ——`);
  async function stage(name, action) {
    const stageStarted = Date.now();
    const stageLabel = `${label}｜阶段 ${steps.total + 1} ${name}`;
    log(`${stageLabel}｜开始`);
    let result;
    try {
      result = await action(stageLabel);
    } catch (error) {
      result = { status: 'failure', detail: error instanceof TaskError ? error.message : '处理未完成' };
    }
    steps.total += 1;
    steps[result.status] += 1;
    log(`${stageLabel}｜${STATUS_ICON[result.status]} ${result.detail}｜耗时 ${Date.now() - stageStarted} 毫秒`);
    return result.status === 'success';
  }

  const valid = await stage('检查参数', () => {
    if (configurationError) throw configurationError;
    account = readAccount(line);
    return { status: 'success', detail: '账号字段格式有效' };
  });
  const skip = (detail) => ({ status: 'skipped', detail });
  const signed = await stage('签到', () => {
    if (!valid) return skip('账号配置无效');
    if (settings.dryRun) return skip('预演中不请求签到接口');
    return checkIn(account, label);
  });
  async function optionalStage(name, enabled, action) {
    await stage(name, (stageLabel) => {
      if (!valid) return skip('账号配置无效');
      if (!enabled) return skip('未启用');
      if (settings.dryRun) return skip('已启用，预演中不发请求');
      if (!signed) return skip('签到尚未确认');
      return action(stageLabel);
    });
  }
  await optionalStage('免费抽奖', settings.freeDraw, (stageLabel) => freeDraw(account, stageLabel));
  await optionalStage('沾喜气', Boolean(settings.historyId), () => dipLucky(account, settings.historyId));
  await optionalStage('收集 Bug', settings.bugfix, (stageLabel) => collectBugs(account, stageLabel));

  for (const key of Object.keys(steps)) taskSteps[key] += steps[key];
  const ok = steps.failure === 0;
  const status = ok ? (settings.dryRun ? '预演通过' : '成功') : '失败';
  log(`${label} 结果｜${status}｜${stepCounts(steps)}｜耗时 ${Date.now() - started} 毫秒`);
  return { ok, valid };
}

function selectedForNotification() {
  const filter = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (filter === undefined) return true;
  const filename = path.basename(__filename);
  const selectors = new Set([CATALOG_ID, filename]);
  for (const root of [process.cwd(), '/ql/data/scripts', '/ql/scripts']) {
    const relative = path.relative(root, __filename).split(path.sep).join('/');
    if (relative && relative !== '..' && !relative.startsWith('../') && !path.isAbsolute(relative)) {
      selectors.add(relative);
      selectors.add(`scripts/${relative}`);
    }
  }
  return filter.split(/[,;\s]+/).filter(Boolean).some((pattern) => {
    if (selectors.has(pattern) || pattern === '*') return true;
    if (pattern.includes('/')) return false;
    if (typeof path.matchesGlob === 'function') return path.matchesGlob(filename, pattern);
    const regex = pattern.replace(/[|\\{}()[\]^$+\.]/g, '\\$&').replace(/\*/g, '.*').replace(/\?/g, '.');
    return new RegExp(`^${regex}$`).test(filename);
  });
}

const NOTIFY_RUNNER = `
  const { pathToFileURL } = require('node:url');
  const [filename, title, body] = process.argv.slice(1);
  (async () => {
    let module;
    try { module = require(filename); }
    catch (error) {
      if (error.code !== 'ERR_REQUIRE_ESM') throw error;
      module = await import(pathToFileURL(filename).href);
    }
    const send = module.sendNotify ?? module.default?.sendNotify ?? module.default ?? module;
    if (typeof send !== 'function') { process.exitCode = 3; return; }
    if (await send(title, body) === false) process.exitCode = 1;
  })().catch(() => { process.exitCode = 1; });
`;

async function notify(summary) {
  const mode = (process.env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase() || 'auto';
  if (FALSE_VALUES.has(mode)) return '已关闭';
  if (mode !== 'auto' && !TRUE_VALUES.has(mode)) return '⚠️ 全局通知开关无效';
  if (!selectedForNotification()) return '未列入通知范围';
  const body = `${FINAL_STATUS[summary.status]}｜账号总数 ${summary.accountTotal}｜成功 ${summary.accountSuccess}｜失败 ${summary.accountFailed}`;
  if (summary.mode === 'dry-run') {
    log(`通知预演｜${body}`);
    return '已生成预演摘要，未外发';
  }

  const qlApi = globalThis.QLAPI;
  if (typeof qlApi?.systemNotify === 'function') {
    let timer;
    try {
      const timeout = new Promise((_, reject) => {
        timer = setTimeout(() => reject(new Error()), NOTIFY_TIMEOUT_MS);
      });
      const result = await Promise.race([qlApi.systemNotify({ title: TASK_NAME, content: body }), timeout]);
      return result === false || (Number.isInteger(result?.code) && result.code !== 200 && result.code !== 0)
        ? '⚠️ 青龙通知失败' : '已交由青龙通知';
    } catch {
      return '⚠️ 青龙通知失败';
    } finally {
      clearTimeout(timer);
    }
  }

  const directories = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  const env = { ...process.env };
  delete env.JUEJIN_ACCOUNTS;
  for (const directory of new Set(directories.map((item) => path.resolve(item)))) {
    const filename = path.join(directory, 'sendNotify.js');
    if (!existsSync(filename)) continue;
    const result = spawnSync(process.execPath, ['-e', NOTIFY_RUNNER, filename, TASK_NAME, body], {
      env, stdio: 'ignore', timeout: NOTIFY_TIMEOUT_MS, killSignal: 'SIGKILL',
    });
    if (result.status === 0) return '已交由青龙通知';
    if (result.status !== 3) return '⚠️ 青龙通知失败';
  }
  return '⚠️ 青龙通知入口不可用';
}

async function main() {
  const started = new Date();
  const lines = (process.env.JUEJIN_ACCOUNTS || '').split(/\r?\n/).filter((line) => line.trim());
  const settings = { dryRun: false, freeDraw: false, historyId: '', bugfix: false };
  let configurationError;
  try {
    // 无效的预演开关也按无网络模式结束，避免配置笔误触发正式请求。
    const dryMode = (process.env.JUEJIN_DRY_RUN || '').trim().toLowerCase();
    settings.dryRun = Boolean(dryMode && !FALSE_VALUES.has(dryMode));
    toggle('JUEJIN_DRY_RUN');
    settings.freeDraw = toggle('JUEJIN_FREE_DRAW');
    settings.bugfix = toggle('JUEJIN_BUGFIX');
    settings.historyId = (process.env.JUEJIN_LUCKY_HISTORY_ID || '').trim();
    if (settings.historyId && !/^[1-9][0-9]{0,23}$/.test(settings.historyId)) {
      throw new TaskError('JUEJIN_LUCKY_HISTORY_ID 必须是正整数形式的活动记录编号');
    }
    if (lines.length === 0) throw new TaskError('缺少 JUEJIN_ACCOUNTS');
  } catch (error) {
    configurationError = error instanceof TaskError ? error : new TaskError('读取配置失败');
  }

  console.log(`========== ${TASK_NAME} ==========`);
  log(`开始时间｜${started.toISOString()}`);
  log(`运行模式｜${settings.dryRun ? '断网预演' : '正式执行'}`);
  log(`账号数量｜${lines.length}`);
  if (configurationError) log(`阶段 0 全局配置｜❌ ${configurationError.message}`);

  const steps = emptySteps();
  const results = [];
  for (const [index, line] of lines.entries()) {
    results.push(await runAccount(line, index, settings, steps, configurationError));
  }
  const accountSuccess = results.filter(({ ok }) => ok).length;
  const accountFailed = results.length - accountSuccess;
  let status;
  if (configurationError || results.every(({ valid }) => !valid)) status = 'configuration-error';
  else if (accountFailed) status = accountSuccess ? 'partial-failure' : 'failure';
  else status = settings.dryRun ? 'dry-run' : 'success';
  const summary = {
    task: TASK_NAME, status, mode: settings.dryRun ? 'dry-run' : 'live',
    accountTotal: lines.length, accountSuccess, accountFailed, steps, startTime: started.toISOString(),
  };
  try {
    summary.notification = await notify(summary);
  } catch {
    summary.notification = '⚠️ 青龙通知失败';
  }
  const finished = new Date();
  summary.finishTime = finished.toISOString();
  summary.durationMs = finished - started;

  console.log('----------------------------------------');
  log(`账号统计｜总计 ${lines.length}｜成功 ${accountSuccess}｜失败 ${accountFailed}`);
  log(`子任务统计｜${stepCounts(steps)}`);
  log(`通知状态｜${summary.notification}`);
  log(`完成时间｜${summary.finishTime}｜总耗时 ${summary.durationMs} 毫秒`);
  log(`最终状态｜${FINAL_STATUS[status]}`);
  console.log(`TASK_SUMMARY=${JSON.stringify(summary)}`);
  return summary;
}

module.exports = { signIn: main };
if (require.main === module) {
  main().then(({ status }) => {
    process.exitCode = status === 'success' || status === 'dry-run' ? 0 : 1;
  });
}
