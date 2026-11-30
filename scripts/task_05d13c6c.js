#!/usr/bin/env node
// name: 掘金每日签到
// cron: 25 11 * * *
// qinglong-notification-tasks: 检查参数,签到,查询免费抽奖次数,免费抽奖,沾喜气,收集 Bug,查询矿石余额,查询幸运值
// SPDX-License-Identifier: MIT
// 上游：qq284590533/jujin_auto_sign，app.js（84f5c920e6d595451a19ae6cce510ab797898f95）
// 合并来源：Lxuo/juejin-auto，scripts/juejin-console-script.js（4be184fa038dee9953fa6b33262e7f1814e43b6e）
// 合并来源：daysdays/juejin_auto_sign，app.js（3b2e0164271093d70c566e556c5a1b476b18fb6b）
// 接口参考：任务目录 428b6cfe6c4ed62e 的 MIT 许可 app.js。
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
const BIG_HISTORY = '/growth_api/v1/lottery_history/global_big';
const SMALL_HISTORY = '/growth_api/v1/lottery_history/global_small';
const USER_AGENT = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.131 Safari/537.36 Edg/92.0.902.67';
const REQUEST_TIMEOUT_MS = 12000;
const NOTIFY_TIMEOUT_MS = 10000;
const MAX_RESPONSE_BYTES = 256 * 1024;
const TRUE_VALUES = new Set(['1', 'true', 'yes', 'on']);
const FALSE_VALUES = new Set(['0', 'false', 'no', 'off']);
const STATUS_ICON = { success: '✅', alreadyComplete: '☑️', skipped: '⏭️', failure: '❌' };
const TASK_NAMES = ['检查参数', '签到', '查询免费抽奖次数', '免费抽奖', '沾喜气', '收集 Bug', '查询矿石余额', '查询幸运值'];
const TASK_STATUS_KEY = { success: 'success', alreadyComplete: 'already_complete', skipped: 'skipped', failure: 'failed' };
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

function drawLimit() {
  const value = (process.env.JUEJIN_FREE_DRAW_LIMIT || '').trim();
  if (!value) return 1;
  if (!/^(?:[1-9]|10)$/.test(value)) throw new TaskError('JUEJIN_FREE_DRAW_LIMIT 必须是 1 至 10 的整数');
  return Number(value);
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
      const { statusCode } = response;
      if (!Number.isInteger(statusCode) || statusCode < 200 || statusCode >= 300) {
        fail(Number.isInteger(statusCode) ? `HTTP 状态 ${statusCode}` : '响应缺少 HTTP 状态');
        return;
      }
      const chunks = [];
      let received = 0;
      response.on('data', (chunk) => {
        received += chunk.length;
        if (received > MAX_RESPONSE_BYTES) fail('响应超出长度限制');
        else chunks.push(chunk);
      });
      response.on('aborted', () => fail('响应传输中断'));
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
  const verified = code === 0 || code === '0';
  if (endpoint === '/user_api/v1/bugfix/collect') {
    // 上游用领取接口的 success 消息确认单次领取结果。
    if (response?.err_msg === 'success' && (code === undefined || verified)) {
      account.reportIdentity(response);
      return response.data;
    }
    if (verified) throw new TaskError('领取接口未确认成功');
  }
  if (verified) {
    if (endpoint !== BIG_HISTORY && endpoint !== SMALL_HISTORY) account.reportIdentity(response);
    return response.data;
  }
  if ((typeof code === 'number' || typeof code === 'string') && /^-?[1-9][0-9]{0,8}$/.test(String(code))) {
    throw new TaskError(`接口返回业务错误码 ${code}`);
  }
  throw new TaskError('接口响应缺少可验证的成功状态');
}

function safeResponseText(value, account) {
  if (typeof value !== 'string' || !value.trim()) return false;
  if (/[\p{Cc}\p{Bidi_Control}\p{Zl}\p{Zp}]/u.test(value) || /(?:^|\D)(?:\+?86[ -]?)?1[3-9]\d{9}(?!\d)/.test(value)) return false;
  const cookieValues = account.cookie.split(';').map((field) => field.slice(field.indexOf('=') + 1).trim());
  const secrets = [account.uuid, account.signature, account.cookie, ...cookieValues].filter(Boolean);
  return !secrets.some((secret) => value === secret || (secret.length >= 8 && value.includes(secret)));
}

function officialIdentity(data, account) {
  for (const user of [data, data?.user_info, data?.user]) {
    for (const key of ['nickname', 'nick_name', 'nickName', 'user_name', 'username', 'userName', 'display_name', 'displayName', 'public_uid', 'publicUid', 'user_id']) {
      const value = user?.[key];
      const identity = Number.isSafeInteger(value) ? String(value) : value;
      if (safeResponseText(identity, account)) return identity;
    }
  }
  return '';
}

function countValue(value) {
  if (typeof value === 'string' && /^[0-9]+$/.test(value)) value = Number(value);
  return Number.isSafeInteger(value) && value >= 0 ? value : null;
}

async function checkIn(account) {
  const data = await growthRequest(account, 'POST', '/growth_api/v1/check_in', { signed: true });
  const earned = countValue(data?.incr_point);
  const balance = countValue(data?.sum_point);
  const details = [earned === null ? '' : `获得矿石 ${earned}`, balance === null ? '' : `矿石余额 ${balance}`];
  return { status: 'success', detail: ['签到成功', ...details.filter(Boolean)].join('，') };
}

async function freeCount(account) {
  const data = await growthRequest(account, 'GET', '/growth_api/v1/lottery_config/get');
  const count = countValue(data?.free_count);
  if (count === null) throw new TaskError('接口未提供可验证的免费次数');
  return count;
}

async function freeDraw(account, label, limit) {
  const initialCount = await freeCount(account);
  log(`${label}｜已查询免费抽奖次数 ${initialCount}`);
  if (initialCount === 0) return { status: 'skipped', detail: '免费次数为零' };

  const draws = [];
  const maxDraws = Math.min(initialCount, limit);
  let lastVerifiedCount = initialCount;
  let exhausted = false;
  try {
    for (let index = 0; index < maxDraws; index += 1) {
      if (index > 0) {
        const remaining = await freeCount(account);
        log(`${label}｜第 ${index + 1} 次抽奖前确认免费次数 ${remaining}`);
        if (remaining === 0) {
          exhausted = true;
          break;
        }
        if (remaining >= lastVerifiedCount) throw new TaskError('未确认免费次数减少，已停止追加抽奖');
        lastVerifiedCount = remaining;
      }
      const data = await growthRequest(account, 'POST', '/growth_api/v1/lottery/draw', { signed: true });
      const prize = data?.lottery_name;
      const lucky = countValue(data?.draw_lucky_value);
      const reward = [];
      if (typeof prize === 'string' && prize.length <= 100 && safeResponseText(prize, account)) reward.push(`奖品 ${prize}`);
      if (lucky !== null) reward.push(`增加幸运值 ${lucky}`);
      const detail = [`第 ${index + 1} 抽`, ...reward].join(' ');
      draws.push(detail);
      log(`${label}｜${detail}，接口已确认`);
    }
  } catch (error) {
    if (draws.length === 0) throw error;
    const reason = error instanceof TaskError ? error.message : '处理未完成';
    throw new TaskError(`${reason}，已确认 ${draws.length} 抽（${draws.join('；')}）`);
  }

  const countDetail = draws.length === 1 ? '已抽奖一次' : `已抽奖 ${draws.length} 次`;
  const remainingDetail = exhausted ? '免费次数已用完' : '';
  return { status: 'success', detail: [countDetail, `起始免费次数 ${initialCount}`, remainingDetail, ...draws].filter(Boolean).join('，') };
}

function validHistoryId(value) {
  return typeof value === 'string' && /^[1-9][0-9]{0,23}$/.test(value);
}

async function publicHistoryId(account, label, endpoint, options) {
  const data = await growthRequest(account, 'POST', endpoint, options);
  if (!Array.isArray(data?.lotteries)) throw new TaskError('中奖记录列表格式无效');
  const source = endpoint === SMALL_HISTORY ? '备用公开中奖记录' : '公开中奖记录';
  log(`${label}｜已查询${source} ${data.lotteries.length} 项`);
  if (data.lotteries.length === 0) return '';
  for (const entry of data.lotteries) {
    const id = entry?.history_id;
    const value = Number.isSafeInteger(id) ? String(id) : id;
    if (validHistoryId(value)) return value;
  }
  throw new TaskError('中奖记录缺少有效的活动记录编号');
}

async function selectHistoryId(account, label, smallFallback) {
  const historyId = await publicHistoryId(account, label, BIG_HISTORY, {
    body: { page_no: 1, page_size: 5 },
  });
  if (historyId || !smallFallback) return historyId;
  return publicHistoryId(account, label, SMALL_HISTORY);
}

async function dipLucky(account, historyId, label, smallFallback) {
  historyId ||= await selectHistoryId(account, label, smallFallback);
  if (!historyId) return { status: 'skipped', detail: '没有可用的公开中奖记录' };
  const data = await growthRequest(account, 'POST', '/growth_api/v1/lottery_lucky/dip_lucky', {
    body: { lottery_history_id: historyId },
  });
  if ([true, 1, '1'].includes(data?.has_dip)) return { status: 'alreadyComplete', detail: '今天已沾过喜气' };
  const lucky = countValue(data?.dip_value);
  return { status: 'success', detail: lucky === null ? '沾喜气成功' : `沾喜气成功，增加幸运值 ${lucky}` };
}

async function queryBalance(account) {
  const data = await growthRequest(account, 'GET', '/growth_api/v1/get_cur_point');
  const balance = countValue(data) ?? countValue(data?.sum_point);
  if (balance === null) throw new TaskError('接口未提供可验证的矿石余额');
  return { status: 'success', detail: `矿石余额 ${balance}` };
}

async function queryLucky(account) {
  const data = await growthRequest(account, 'POST', '/growth_api/v1/lottery_lucky/my_lucky');
  const lucky = countValue(data?.total_value);
  if (lucky === null) throw new TaskError('接口未提供可验证的累计幸运值');
  return { status: 'success', detail: `当前幸运值 ${lucky}` };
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
  const outcomes = [];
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
    outcomes.push({ name, ...result });
    log(`${stageLabel}｜${STATUS_ICON[result.status]} ${result.detail}｜耗时 ${Date.now() - stageStarted} 毫秒`);
    return result.status === 'success';
  }

  const valid = await stage('检查参数', () => {
    if (configurationError) throw configurationError;
    account = readAccount(line);
    const identities = new Set();
    account.reportIdentity = (response) => {
      const identity = officialIdentity(response?.data, account) || officialIdentity(response, account);
      if (identity && !identities.has(identity)) {
        identities.add(identity);
        log(`${label}｜官方账号 ${identity}`);
      }
    };
    return { status: 'success', detail: '账号字段格式有效' };
  });
  const skip = (detail) => ({ status: 'skipped', detail });
  const signed = await stage('签到', () => {
    if (!valid) return skip('账号配置无效');
    if (settings.dryRun) return skip('预演中不请求签到接口');
    return checkIn(account);
  });
  async function optionalStage(name, enabled, action, { requiresSignIn = true, plan = '已启用' } = {}) {
    await stage(name, (stageLabel) => {
      if (!valid) return skip('账号配置无效');
      if (!enabled) return skip('未启用');
      if (settings.dryRun) return skip(`${plan}，预演中不发请求`);
      if (requiresSignIn && !signed) return skip('签到尚未确认');
      return action(stageLabel);
    });
  }
  await optionalStage('查询免费抽奖次数', settings.queryFreeCount, async () => {
    if (settings.freeDraw) return skip('由免费抽奖阶段核验次数');
    const count = await freeCount(account);
    return { status: 'success', detail: `免费抽奖次数 ${count}` };
  }, { requiresSignIn: false, plan: settings.freeDraw ? '由免费抽奖阶段核验次数' : '已启用只读查询' });
  await optionalStage('免费抽奖', settings.freeDraw, (stageLabel) => freeDraw(account, stageLabel, settings.drawLimit), {
    plan: `已启用，免费抽奖上限 ${settings.drawLimit} 次`,
  });
  let luckyPlan = settings.historyId ? '已启用指定活动记录' : '已启用自动查询公开中奖记录';
  if (settings.luckySmallFallback) luckyPlan += '，主列表为空时查询备用记录';
  await optionalStage('沾喜气', Boolean(settings.historyId || settings.luckyAuto),
    (stageLabel) => dipLucky(account, settings.historyId, stageLabel, settings.luckySmallFallback), {
      plan: luckyPlan,
    });
  await optionalStage('收集 Bug', settings.bugfix, (stageLabel) => collectBugs(account, stageLabel));
  await optionalStage('查询矿石余额', settings.queryStats, () => queryBalance(account), { requiresSignIn: false });
  await optionalStage('查询幸运值', settings.queryStats, () => queryLucky(account), { requiresSignIn: false });

  for (const key of Object.keys(steps)) taskSteps[key] += steps[key];
  const ok = steps.failure === 0;
  const status = ok ? (settings.dryRun ? '预演通过' : '成功') : '失败';
  log(`${label} 结果｜${status}｜${stepCounts(steps)}｜耗时 ${Date.now() - started} 毫秒`);
  return { ok, valid, outcomes };
}

function selectedForNotification() {
  const filter = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (filter === undefined) return true;
  const filename = path.basename(__filename);
  const selectors = new Set([CATALOG_ID, filename, 'task_05d13c6c.js', 'scripts/task_05d13c6c.js']);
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

async function notify(summary, body) {
  const mode = (process.env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase() || 'auto';
  if (FALSE_VALUES.has(mode)) return '已关闭';
  if (mode !== 'auto' && !TRUE_VALUES.has(mode)) return '⚠️ 全局通知开关无效';
  if (!selectedForNotification()) return '未列入通知范围';
  if (summary.mode === 'dry-run') return '已生成预演摘要，未外发';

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

function formatTaskCounts(counts) {
  return `成功 ${counts.success}｜已完成 ${counts.already_complete}｜跳过 ${counts.skipped}｜失败 ${counts.failed}`;
}

function notificationBody(summary, configurationError) {
  const lines = [
    `${FINAL_STATUS[summary.status]}｜账号总数 ${summary.accountTotal}｜成功 ${summary.accountSuccess}｜失败 ${summary.accountFailed}`,
  ];
  for (const [name, counts] of Object.entries(summary.task_details)) lines.push(`${name}｜${formatTaskCounts(counts)}`);
  if (configurationError) lines.push(`全局配置｜${configurationError.message}`);
  for (const { index, tasks } of summary.account_results) {
    for (const { name, status, detail } of tasks) {
      if (name === '检查参数' && status === 'success') continue;
      if (detail === '未启用' || detail === '账号配置无效') continue;
      lines.push(`账号 ${index}｜${name}｜${detail}`);
    }
  }
  return lines.join('\n');
}

async function main() {
  const started = new Date();
  const lines = (process.env.JUEJIN_ACCOUNTS || '').split(/\r?\n/).filter((line) => line.trim());
  const settings = {
    dryRun: false, freeDraw: false, drawLimit: 1, queryFreeCount: false,
    historyId: '', luckyAuto: false, luckySmallFallback: false, bugfix: false, queryStats: false,
  };
  let configurationError;
  try {
    // 无效的预演开关也按无网络模式结束，避免配置笔误触发正式请求。
    const dryMode = (process.env.JUEJIN_DRY_RUN || '').trim().toLowerCase();
    settings.dryRun = Boolean(dryMode && !FALSE_VALUES.has(dryMode));
    toggle('JUEJIN_DRY_RUN');
    settings.freeDraw = toggle('JUEJIN_FREE_DRAW');
    settings.bugfix = toggle('JUEJIN_BUGFIX');
    settings.historyId = (process.env.JUEJIN_LUCKY_HISTORY_ID || '').trim();
    if (settings.historyId && !validHistoryId(settings.historyId)) {
      throw new TaskError('JUEJIN_LUCKY_HISTORY_ID 必须是正整数形式的活动记录编号');
    }
    settings.drawLimit = settings.freeDraw ? drawLimit() : 1;
    settings.queryFreeCount = toggle('JUEJIN_QUERY_FREE_COUNT');
    settings.luckyAuto = !settings.historyId && toggle('JUEJIN_LUCKY_AUTO');
    settings.luckySmallFallback = settings.luckyAuto && toggle('JUEJIN_LUCKY_SMALL_FALLBACK');
    settings.queryStats = toggle('JUEJIN_QUERY_STATS');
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
  const taskDetails = Object.fromEntries(TASK_NAMES.map((name) => [name, {
    success: 0, already_complete: 0, skipped: 0, failed: 0,
  }]));
  for (const [index, line] of lines.entries()) {
    const result = await runAccount(line, index, settings, steps, configurationError);
    results.push(result);
    for (const { name, status } of result.outcomes) taskDetails[name][TASK_STATUS_KEY[status]] += 1;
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
    task_details: taskDetails,
    account_results: results.map(({ outcomes }, index) => ({
      index: index + 1,
      tasks: outcomes.map(({ name, status, detail }) => ({ name, status: TASK_STATUS_KEY[status], detail })),
    })),
  };
  try {
    const body = notificationBody(summary, configurationError);
    if (settings.dryRun) log(`通知预演\n${body}`);
    summary.notification = await notify(summary, body);
  } catch {
    summary.notification = '⚠️ 青龙通知失败';
  }
  const finished = new Date();
  summary.finishTime = finished.toISOString();
  summary.durationMs = finished - started;

  console.log('----------------------------------------');
  log(`账号统计｜总计 ${lines.length}｜成功 ${accountSuccess}｜失败 ${accountFailed}`);
  log(`子任务统计｜${stepCounts(steps)}`);
  for (const [name, counts] of Object.entries(taskDetails)) log(`${name}｜${formatTaskCounts(counts)}`);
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
