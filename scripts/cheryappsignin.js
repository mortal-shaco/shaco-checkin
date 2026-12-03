// name: 奇瑞汽车App签到
// cron: 38 9 * * *
// qinglong-notification-tasks: 每日签到
// SPDX-License-Identifier: GPL-3.0-only
/**
 * @author fmz200
 * @function 奇瑞汽车App签到
 * @date 2025-06-04 10:00:00
 * 来源：fmz200/wool_scripts，Scripts/chery/cheryAppSignin.js
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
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


const https = require('node:https');
const { execFile } = require('node:child_process');
const { existsSync } = require('node:fs');
const { resolve } = require('node:path');
const { performance } = require('node:perf_hooks');
const { TextDecoder } = require('node:util');

const TITLE = '奇瑞汽车App签到';
const TASK = '每日签到';
const ENDPOINT = 'https://mobile-consumer-sapp.chery.cn/web/event/trigger';
const ORIGIN = 'https://hybrid-sapp.chery.cn';
const BODY = JSON.stringify({ eventCode: 'SJ10002' });
const REQUEST_TIMEOUT_MS = 15000;
const MAX_RESPONSE_BYTES = 65536;
const NOTIFY_TIMEOUT_MS = 15000;
const ICONS = { success: '✅', already_complete: '☑️', skipped: '⏭️', failed: '❌' };
const FINAL_STATUS = {
  success: '签到成功',
  'dry-run': '断网预演通过',
  'partial-failure': '部分账号签到失败',
  failure: '任务失败',
  'configuration-error': '配置错误',
};
const NOTIFICATION_STATUS = {
  'dry-run': '预演期间关闭',
  disabled: '关闭',
  submitted: '已提交',
  unavailable: '通知接口不可用',
  failed: '提交失败',
};

function log(message) {
  console.log(`[${new Date().toTimeString().slice(0, 8)}] ${message}`);
}

function readAccounts(raw) {
  const value = raw?.trim();
  if (!value) return { entries: [], error: '请在青龙环境变量中填写 fmz200_chery_account' };

  if (value.startsWith('[') || value.startsWith('{')) {
    try {
      const entries = JSON.parse(value);
      if (Array.isArray(entries) && entries.length) {
        return { entries: entries.map(entry => entry?.access_token) };
      }
    } catch {
      // 配置错误只显示固定提示。
    }
    return { entries: [], error: '账号 JSON 需为非空数组，每项包含 access_token' };
  }

  return { entries: value.split(/\r?\n/).map(line => line.trim()).filter(Boolean) };
}

function outcome(status, detail) {
  return { status, detail };
}

function checkResponse(httpStatus, chunks) {
  if (!Number.isInteger(httpStatus) || httpStatus < 100 || httpStatus > 599) {
    return outcome('failed', '平台返回无效的 HTTP 状态');
  }
  if (httpStatus === 401 || httpStatus === 403) {
    return outcome('failed', `平台拒绝授权（HTTP ${httpStatus}）`);
  }
  if (httpStatus < 200 || httpStatus >= 300) {
    return outcome('failed', `签到请求失败（HTTP ${httpStatus}）`);
  }

  let data;
  try {
    const body = new TextDecoder('utf-8', { fatal: true }).decode(Buffer.concat(chunks));
    data = JSON.parse(body);
  } catch {
    return outcome('failed', '平台返回无效的 JSON');
  }

  if (!data || Array.isArray(data) || typeof data !== 'object' || !Number.isSafeInteger(data.status)) {
    return outcome('failed', '平台响应缺少有效的数值业务状态');
  }
  if (data.status === 200) return outcome('success', '平台确认签到成功');
  if (data.status === 401 || data.status === 403) return outcome('failed', '平台拒绝授权');
  return outcome('failed', '平台未确认签到成功');
}

function signIn(token) {
  const url = new URL(ENDPOINT);
  url.searchParams.set('access_token', token);

  return new Promise(resolveResult => {
    // 单次 POST，使用独立连接和总时限。重定向按非 2xx 处理。
    const request = https.request(url, {
      method: 'POST',
      agent: false,
      headers: {
        Authorization: `Bearer ${token}`,
        Origin: ORIGIN,
        Referer: `${ORIGIN}/`,
        'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 ios/1.0.0',
        'Sec-Fetch-Dest': 'empty',
        'Sec-Fetch-Site': 'same-site',
        'Sec-Fetch-Mode': 'cors',
        'Content-Type': 'application/json',
        'Content-Length': Buffer.byteLength(BODY),
        'Accept-Language': 'zh-CN,zh',
        'Accept-Encoding': 'identity',
        Accept: '*/*',
      },
    }, response => {
      const { statusCode } = response;
      response.once('aborted', networkFailure);
      response.once('error', networkFailure);
      if (!Number.isInteger(statusCode) || statusCode < 200 || statusCode >= 300) {
        finish(checkResponse(statusCode, []));
        response.destroy();
        return;
      }

      const chunks = [];
      let bytes = 0;
      response.on('data', chunk => {
        bytes += chunk.length;
        if (bytes > MAX_RESPONSE_BYTES) {
          finish(outcome('failed', '平台响应超出大小限制'));
          response.destroy();
          return;
        }
        chunks.push(chunk);
      });
      response.once('end', () => finish(checkResponse(statusCode, chunks)));
    });

    const timer = setTimeout(() => {
      finish(outcome('failed', '签到请求超时，结果未确认'));
      request.destroy();
    }, REQUEST_TIMEOUT_MS);
    function finish(result) {
      clearTimeout(timer);
      resolveResult(result);
    }
    function networkFailure() {
      finish(outcome('failed', '网络请求中断，结果未确认'));
    }
    request.once('error', networkFailure);
    request.end(BODY);
  });
}

function countResults(results) {
  const counts = { success: 0, already_complete: 0, skipped: 0, failed: 0 };
  for (const result of results) counts[result.status] += 1;
  return counts;
}

function formatCounts(counts) {
  return `成功 ${counts.success}，已完成 ${counts.already_complete}，跳过 ${counts.skipped}，失败 ${counts.failed}`;
}

function elapsed(started) {
  return Math.round(performance.now() - started);
}

async function runAccount(token, dryRun, seen) {
  if (typeof token !== 'string' || !/^[\x21-\x7e]+$/.test(token)) {
    return outcome('failed', '缺少有效授权值，需填写不含空白的可见 ASCII 字符');
  }
  if (seen.has(token)) return outcome('skipped', '重复的授权值，本次跳过');
  seen.add(token);
  if (dryRun) return outcome('skipped', '配置格式通过，预演跳过签到请求');
  try {
    return await signIn(token);
  } catch {
    return outcome('failed', '签到请求无法完成，结果未确认');
  }
}

function submitFallback(file, body) {
  const notifyEnv = { ...process.env };
  delete notifyEnv.fmz200_chery_account;
  const invoke = `
    Promise.resolve().then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3]))
      .then(result => { if (result === false) process.exitCode = 1; })
      .catch(() => { process.exitCode = 1; });
  `;
  return new Promise(done => {
    execFile(process.execPath, ['-e', invoke, file, TITLE, body], {
      env: notifyEnv,
      timeout: NOTIFY_TIMEOUT_MS,
      killSignal: 'SIGKILL',
    }, error => done(error ? 'failed' : 'submitted'));
  });
}

async function notify(dryRun, body) {
  if (dryRun) return 'dry-run';
  // 打包后的通知门控根据上架状态和脚本选择列表设置总开关。
  if (!/^(1|true|yes|on)$/i.test(process.env.QINGLONG_NOTIFY?.trim() ?? '')) return 'disabled';

  let timer;
  try {
    if (typeof QLAPI !== 'undefined' && typeof QLAPI?.systemNotify === 'function') {
      const timeout = new Promise((_, reject) => { timer = setTimeout(reject, NOTIFY_TIMEOUT_MS); });
      const result = await Promise.race([QLAPI.systemNotify({ title: TITLE, content: body }), timeout]);
      const code = result?.code;
      if (result === false || result?.success === false || (typeof code === 'number' && code !== 0 && (code < 200 || code >= 300))) {
        return 'failed';
      }
      return 'submitted';
    }

    const directories = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
    const file = directories.map(dir => resolve(dir, 'sendNotify.js')).find(existsSync);
    return file ? await submitFallback(file, body) : 'unavailable';
  } catch {
    return 'failed';
  } finally {
    clearTimeout(timer);
  }
}

async function main() {
  const started = performance.now();
  const startTime = new Date().toISOString();
  const dryRun = process.env.CHERY_DRY_RUN === '1';
  const { entries, error: configurationError } = readAccounts(process.env.fmz200_chery_account);
  log(`========== ${TITLE} ==========`);
  log(`🚀 开始时间 ${startTime} · 模式 ${dryRun ? '断网预演' : '正式运行'} · 账号总数 ${entries.length}`);
  if (configurationError) log(`❌ 配置错误 · ${configurationError}`);

  const accounts = [];
  const seen = new Set();
  for (const [index, token] of entries.entries()) {
    const account = index + 1;
    const accountStart = performance.now();
    log(`账号 ${account} · 1/1 ${TASK} · 开始`);
    const result = await runAccount(token, dryRun, seen);
    accounts.push({ account, ...result });
    const duration = elapsed(accountStart);
    log(`${ICONS[result.status]} 账号 ${account} · 1/1 ${TASK} · ${result.detail} · 阶段耗时 ${duration} 毫秒`);
    log(`账号 ${account} 完成 · 共 1 项任务 · ${formatCounts(countResults([result]))} · 账号耗时 ${duration} 毫秒`);
  }

  const counts = countResults(accounts);
  let status = dryRun ? 'dry-run' : 'success';
  if (configurationError) status = 'configuration-error';
  else if (counts.failed) status = counts.success ? 'partial-failure' : 'failure';
  const exitCode = configurationError || counts.failed ? 1 : 0;
  process.exitCode = exitCode;

  const accountStats = `账号统计 · 共 ${entries.length} 个 · ${formatCounts(counts)}`;
  const taskStats = `任务统计 · ${TASK} · 共 ${accounts.length} 次 · ${formatCounts(counts)}`;
  const lines = [accountStats, taskStats];
  if (configurationError) lines.push(`配置错误 · ${configurationError}`);
  for (const result of accounts) lines.push(`账号 ${result.account} · ${ICONS[result.status]} ${result.detail}`);
  lines.push(`最终状态 ${FINAL_STATUS[status]}`);

  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dryRun, timeoutMs: 3000});
  const notification = await notify(dryRun, (lines.join('\n') + '\n' + _qlRunFooter));
  const finishTime = new Date().toISOString();
  const duration = elapsed(started);
  log('----------------------------------------');
  console.log(`执行账号数量：${entries.length}`);
  log(accountStats);
  log(taskStats);
  log(`通知状态 ${NOTIFICATION_STATUS[notification]} · 总耗时 ${duration} 毫秒`);
  log(`完成时间 ${finishTime} · 最终状态 ${FINAL_STATUS[status]}`);
  console.log(`TASK_SUMMARY=${JSON.stringify({
    status,
    mode: dryRun ? 'dry-run' : 'live',
    exit_code: exitCode,
    account_total: entries.length,
    account_counts: counts,
    task_details: { [TASK]: counts },
    accounts,
    ...(configurationError ? { configuration_error: configurationError } : {}),
    notification,
    started_at: startTime,
    finished_at: finishTime,
    duration_ms: duration,
  })}`);
  console.log(_qlRunFooter);
}

main();
