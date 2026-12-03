// name: 开天工作室
// cron: 35 0 * * *
// SPDX-License-Identifier: MIT
'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
async function studioRequest(account, route, method, send) {
  const receipt = await send({route, method, headers: {
    Authorization: account.header, 'Client-Name': 'default', 'Client-Type': 'wechat--miniapp-windows',
    'Content-Type': 'application/json', 'Accept-Encoding': 'identity',
    Referer: 'https://servicewechat.com/wxa1ff7cf5ddff1da2/9/page-frame.html',
  }});
  if (receipt.code !== 0 || !receipt.data || typeof receipt.data !== 'object') throw new Error('工作室未确认业务成功');
  return receipt.data;
}

function points(value) {
  return (typeof value === 'number' && Number.isFinite(value) && value >= 0) ||
    (typeof value === 'string' && /^\d+(\.\d+)?$/.test(value));
}

const task = {
  origin: 'https://api.box.vipinfinity.com', title: '开天工作室', accountEnv: 'KTGZS_TOKEN', dryEnv: 'KTGZS_DRY_RUN',
  acceptAny2xx: true, continueAfterFailure: true,
  selectors: ['开天工作室', '3c1b078ac7332577', 'scripts/sudojia_ktgzs.js', 'sudojia_ktgzs.js'],
  steps: [
    ['验证登录并查询账号', async (account, context, send) => {
      const result = await studioRequest(account, '/user', 'GET', send);
      if (typeof result.user?.name !== 'string' || !result.user.name.trim()) throw new Error('账号身份回执缺失');
      const name = publicIdentity(result.user.name, account);
      context.authenticated = true;
      return ['success', `官方账号 ${name || '登录已确认'}`];
    }],
    ['提交每日签到', async (account, _context, send) => {
      const result = await studioRequest(account, '/sign-in', 'POST', send);
      if (!points(result.continuous_days) || !points(result.award_score)) throw new Error('签到回执缺少奖励或连续天数');
      return ['success', `新增 ${result.award_score} 分 · 连续签到 ${result.continuous_days} 天`];
    }],
    ['查询当前积分', async (account, _context, send) => {
      const result = await studioRequest(account, '/asset-records/score?page=1&per_page=20', 'GET', send);
      if (!Array.isArray(result.list) || !points(result.list[0]?.after)) throw new Error('积分记录未提供当前积分');
      return ['success', `当前积分 ${result.list[0].after}`];
    }],
  ],
};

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
const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');

const icons = {success: '✅ 成功', alreadyComplete: '☑️ 已完成', skipped: '⏭️ 跳过', failed: '❌ 失败'};
const enabled = new Set(['1', 'true', 'yes', 'on']);
const disabled = new Set(['0', 'false', 'no', 'off']);

function log(message) {
  console.log(`[${new Date().toTimeString().slice(0, 8)}] ${message}`);
}

function splitAccount(raw) {
  if (!task.separator) {
    if (!raw.trim() || /[\x00-\x1f\x7f]/.test(raw)) throw new Error('授权字段格式不正确');
    const header = raw.trim();
    return {header, secrets: [header, header.replace(/^Bearer\s+/i, '')]};
  }
  const first = raw.indexOf(task.separator);
  if (first < 1 || /[\x00-\x1f\x7f]/.test(raw)) throw new Error('账号格式不正确');
  const header = raw.slice(0, first).trim();
  const credential = task.preserveWhitespace ? raw.slice(first + 1) : raw.slice(first + 1).trim();
  if (!header || !credential || task.validate && !task.validate(header, credential)) throw new Error('账号缺少有效的必要字段');
  const secrets = [raw, header, credential, ...header.split(';').map(value => value.trim().split('=').slice(1).join('='))];
  return {header, credential, secrets: secrets.filter(Boolean)};
}

function publicIdentity(value, account) {
  if (typeof value !== 'string') return '';
  let cleaned = value.replace(/[\x00-\x1f\x7f]/g, ' ');
  for (const secret of account.secrets) cleaned = cleaned.split(secret).join('[已隐藏]');
  return cleaned.replace(/(?<!\d)1[3-9]\d{9}(?!\d)/g, '[已隐藏]').trim().slice(0, 120);
}

function serviceStopped(message) {
  return Object.assign(new Error(message), {stop: true});
}

function request({route, headers, payload, method = payload === undefined ? 'GET' : 'POST'}) {
  const url = new URL(route, task.origin);
  if (url.origin !== task.origin || url.username || url.password) return Promise.reject(new Error('请求地址与站点不符'));
  const outgoing = {'User-Agent': 'Mozilla/5.0', Accept: 'application/json', ...headers};
  if (payload !== undefined) outgoing['Content-Length'] = Buffer.byteLength(payload);
  return new Promise((resolve, reject) => {
    const send = https.request(url, {method, headers: outgoing}, response => {
      const successful = task.acceptAny2xx ? response.statusCode >= 200 && response.statusCode < 300 : response.statusCode === 200;
      if (!successful) {
        response.resume();
        reject([403, 412, 418, 429, 503].includes(response.statusCode)
          ? serviceStopped('服务要求验证或暂缓请求，请在官网核对') : new Error(`HTTP 状态 ${response.statusCode}，未确认业务完成`));
        return;
      }
      let size = 0;
      const chunks = [];
      response.on('error', () => reject(new Error('读取回执失败')));
      response.on('data', chunk => {
        size += chunk.length;
        if (size > 1_048_576) {
          response.destroy();
          reject(new Error('回执超过大小限制'));
        } else {
          chunks.push(chunk);
        }
      });
      response.on('end', () => {
        try {
          const value = JSON.parse(Buffer.concat(chunks).toString('utf8'));
          if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error();
          if (/验证码|人机验证|安全验证|风控|限流|请求频繁|too many requests|captcha/i.test(String(value.message || value.msg || ''))) {
            throw serviceStopped('服务要求验证或暂缓请求，请在官网核对');
          }
          resolve(value);
        } catch (error) {
          reject(error.stop ? error : new Error('回执格式不正确'));
        }
      });
    });
    const deadline = setTimeout(() => send.destroy(), 15000);
    send.on('close', () => clearTimeout(deadline));
    send.on('error', () => reject(new Error('HTTPS 请求失败或超时')));
    send.end(payload);
  });
}

async function runAccount(raw, index, size, dry, transport, authOnly, blocked) {
  const start = Date.now();
  const counts = {success: 0, alreadyComplete: 0, skipped: 0, failed: 0};
  log(`👤 账号 ${index}/${size}`);
  let account;
  try {
    account = splitAccount(raw);
  } catch (error) {
    counts.failed = 1;
    log('❌ 账号字段 · ' + error.message);
  }
  const context = {};
  const details = [];
  const steps = authOnly ? task.steps.slice(0, 1) : task.steps;
  for (const [index, [label, action]] of steps.entries()) {
    const time = Date.now();
    let outcome, message;
    const stop = counts.failed && (!task.continueAfterFailure || !context.authenticated);
    if (blocked || context.stop || stop || dry) {
      outcome = 'skipped';
      message = blocked || context.stop ? '服务已停止后续请求' : stop ? '前置步骤未通过' : '断网预演，未请求业务接口';
    } else {
      try {
        if (index && task.delayMs) await new Promise(resolve => setTimeout(resolve, task.delayMs));
        [outcome, message] = await action(account, context, transport);
      } catch (error) {
        outcome = 'failed';
        context.stop = Boolean(error.stop);
        message = error.message;
      }
    }
    counts[outcome]++;
    if (outcome === 'success' || outcome === 'alreadyComplete') details.push(message);
    log(`${icons[outcome]} · 阶段 ${index + 1}/${steps.length} ${label} · ${message} · 耗时 ${Date.now() - time}ms`);
  }
  log(`📊 账号 ${index} 汇总 · 耗时 ${Date.now() - start}ms`);
  log(Object.entries(counts).map(([state, value]) => `${icons[state]} ${value}`).join(' · '));
  return {account: index, details, ...counts, stopped: Boolean(context.stop), blocked,
    ok: Boolean(counts.success && !counts.failed), status: counts.failed ? 'failed' : counts.success ? 'success' : 'skipped'};
}

function panelNotify(env, body, dry) {
  const mode = (env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase();
  if (!enabled.has(mode) && mode !== 'auto') return '已关闭';
  if (mode === 'auto' && 'QINGLONG_NOTIFY_SCRIPTS' in env) {
    const selectors = env.QINGLONG_NOTIFY_SCRIPTS.split(/[,;\s]+/).filter(Boolean);
    const selected = selectors.some(selector => {
      const expression = selector.split('*').map(part => part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*');
      return task.selectors.some(name => new RegExp(`^${expression}$`).test(name));
    });
    if (!selected) return '未选中';
  }
  if (dry) return '断网预演';
  const paths = [env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts', __dirname].filter(Boolean);
  const candidates = paths.map(directory => path.resolve(directory, 'sendNotify.js'));
  const code = `
    const body = require('node:fs').readFileSync(0, 'utf8');
    Promise.resolve().then(() => require(process.argv[1]).sendNotify(process.argv[2], body))
      .then(value => { if (value === false) process.exitCode = 1; })
      .catch(() => { process.exitCode = 1; });`;
  const childEnv = Object.fromEntries(Object.entries(env).filter(([key]) => key !== task.accountEnv));
  for (const file of new Set(candidates)) {
    if (!fs.existsSync(file)) continue;
    const result = spawnSync(process.execPath, ['-e', code, file, task.title], {
      input: body, stdio: ['pipe', 'ignore', 'ignore'], timeout: 20000, env: childEnv,
    });
    return result.status === 0 ? '已发送' : '通知发送失败';
  }
  return '通知模块不可用';
}

async function main(env = process.env, transport = request, notify = panelNotify, random = qinglongRandomText,
                    authOnly = process.argv.includes('--auth-check')) {
  const at = Date.now();
  const flag = (env[task.dryEnv] || '0').trim().toLowerCase();
  const dry = enabled.has(flag);
  const rows = (env[task.accountEnv] || '').split(/\r?\n/).filter(row => row.trim());
  const configurationError = !rows.length || !dry && !disabled.has(flag);
  const results = [];
  log(`📋 ${task.title} · 开始时间 ${new Date(at).toISOString()} · ${dry ? '断网预演' : authOnly ? '只读账号检查' : '正式执行'} · 账号数 ${rows.length}`);
  if (configurationError) {
    log(`❌ 配置 · 请检查 ${task.accountEnv} 和 ${task.dryEnv}`);
  } else {
    let stopped = false;
    for (const [index, row] of rows.entries()) {
      const result = await runAccount(row, index + 1, rows.length, dry, transport, authOnly, stopped);
      stopped ||= result.stopped;
      results.push(result);
      log(`📊 账号进度 ${index + 1}/${rows.length} (${(100 * (index + 1) / rows.length).toFixed(1)}%)`);
    }
  }
  const failed = results.filter(row => row.failed > 0 || row.blocked).length;
  const passed = results.length - failed;
  const totals = Object.fromEntries(Object.keys(icons).map(key => [key, results.reduce((sum, row) => sum + row[key], 0)]));
  const status = configurationError ? 'configuration-error' : failed ? (passed ? 'partial-failure' : 'failure') : dry ? 'dry-run' : 'success';
  const success = dry ? 0 : passed;
  const rehearsed = dry ? passed : 0;
  const exitCode = configurationError || failed ? 1 : 0;
  const content = [`📊 ${task.title} · ${status} · 账号 ${rows.length} · 成功 ${success} · 失败 ${failed} · 预演 ${rehearsed}`,
    `阶段总数 ${Object.values(totals).reduce((sum, value) => sum + value, 0)} · ` +
    Object.entries(totals).map(([key, value]) => `${icons[key]} ${value}`).join(' · '),
    ...results.filter(row => row.details.length).map(row => `账号 ${row.account} · ${row.details.join(' · ')}`)];
  const {text: footer} = await random({dryRun: dry || configurationError, timeoutMs: 3000});
  const notification = await notify(env, [...content, footer].join('\n'), dry || !disabled.has(flag) && !enabled.has(flag));
  for (const line of content) log(line);
  const elapsedMs = Date.now() - at;
  log(`🏁 完成 · 耗时 ${elapsedMs}ms · 通知 ${notification}`);
  console.log('TASK_SUMMARY=' + JSON.stringify({status, catalogId: '3c1b078ac7332577', mode: dry ? 'dry-run' : 'live', accounts: rows.length,
    success, failed, rehearsed, configurationError, tasks: totals, results, notification, exitCode, elapsedMs}));
  console.log(footer);
  return exitCode;
}

if (require.main === module) {
  main().then(code => { process.exitCode = code; }).catch(() => { process.exitCode = 1; });
}
module.exports = {main};
