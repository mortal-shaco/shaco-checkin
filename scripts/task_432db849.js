// name: 赛博鸡蛋中转站签到
// cron: 20 11 * * *
// SPDX-License-Identifier: MIT
// 签到接口源自 WOchovy233/dsh-cyber-egg 的 index.js（a375896f1a11f4d15583eaf963cf845afb776d22）。

'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
const { spawn } = require('node:child_process');
const { existsSync } = require('node:fs');
const path = require('node:path');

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

const TITLE = '赛博鸡蛋中转站签到';
const CATALOG_ID = '432db84938ad0b58';
const ACCOUNTS_ENV = 'CYBER_EGG_CHECKIN_ACCOUNTS';
const TRUE_VALUES = new Set(['1', 'true', 'yes', 'on']);
const FALSE_VALUES = new Set(['0', 'false', 'no', 'off']);
const METHODS = new Set(['GET', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS']);
const RESERVED_HEADERS = new Set([
  'authorization', 'new-api-user', 'host', 'connection', 'content-length',
  'transfer-encoding', 'proxy-authorization', 'upgrade',
]);
const DONE_MESSAGE = /^(?:您|你)?(?:今天|今日)?(?:已签到|已经签到|重复签到|已完成签到|已经完成签到)(?:过)?[。！!！.]?$/u;
const ICON = { success: '✅', alreadyComplete: '☑️', skipped: '⏭️', failure: '❌' };
const STATUS_LABELS = {
  success: '成功', 'dry-run': '断网预演通过', failure: '失败',
  'partial-failure': '部分失败', 'configuration-error': '配置错误',
};

class ConfigurationError extends Error {}

function log(message) {
  console.log(`[${new Date().toTimeString().slice(0, 8)}] ${message}`);
}

function invalid(message) {
  throw new ConfigurationError(message);
}

function parseCustomHeaders(raw) {
  if (typeof raw === 'string') {
    const source = raw.trim();
    if (!source) return [];
    if (source.startsWith('{')) return parseCustomHeaders(JSON.parse(source));
    return source.split(/\r?\n/).map(line => {
      const colon = line.indexOf(':');
      if (colon <= 0) invalid('自定义请求头格式错误');
      return [line.slice(0, colon).trim(), line.slice(colon + 1).trim()];
    });
  }
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) invalid('自定义请求头格式错误');
  return Object.entries(raw);
}

function parseAccount(line) {
  const separator = line.indexOf('|');
  if (separator < 1) invalid('应填写站点地址和账号配置，并用竖线分隔');
  let base;
  let config;
  try {
    base = new URL(line.slice(0, separator).trim());
    config = JSON.parse(line.slice(separator + 1));
  } catch {
    invalid('站点地址或账号配置格式错误');
  }
  if (base.protocol !== 'https:' || base.username || base.password || base.search || base.hash) {
    invalid('站点地址必须使用 HTTPS，且只填写站点根地址或部署路径');
  }
  if (!config || typeof config !== 'object' || Array.isArray(config)) invalid('账号配置应为 JSON 对象');
  if (config.enabled !== undefined && typeof config.enabled !== 'boolean') invalid('账号启用状态应为布尔值');
  if (config.enabled === false) return { enabled: false };

  const token = typeof config.token === 'string' ? config.token.trim().replace(/^Bearer\s+/i, '') : '';
  if (!token || !/^[\x21-\x7e]+$/.test(token)) invalid('缺少口令，或口令格式错误');
  const userId = config.userId;
  if (userId !== undefined &&
      !((typeof userId === 'string' && /^[\x21-\x7e]+$/.test(userId)) ||
        (Number.isSafeInteger(userId) && userId >= 0))) {
    invalid('用户编号格式错误');
  }
  const auth = new Headers({ accept: 'application/json', authorization: `Bearer ${token}` });
  if (userId !== undefined) auth.set('new-api-user', String(userId));

  const protocol = config.protocol ?? 'newapi';
  if (protocol !== 'newapi' && protocol !== 'custom') invalid('签到协议应为 newapi 或 custom');
  const custom = protocol === 'custom';
  const method = custom ? String(config.method ?? 'POST').toUpperCase() : 'POST';
  if (!METHODS.has(method)) invalid('自定义签到请求方法不受支持');
  const requestPath = custom ? config.requestPath : '/api/user/checkin';
  if (typeof requestPath !== 'string' || !requestPath.trim()) invalid('自定义签到需要明确指定请求路径');

  const root = base.href.replace(/\/+$/, '');
  let url;
  try {
    const requested = requestPath.trim();
    url = new URL(/^https?:\/\//i.test(requested) ? requested : `${root}/${requested.replace(/^\/+/, '')}`);
  } catch {
    invalid('签到路径格式错误');
  }
  if (url.origin !== base.origin || url.username || url.password || url.hash) {
    invalid('签到地址必须与配置的站点同源，且不得包含账号口令或片段');
  }

  const headers = new Headers(auth);
  const sensitive = [token];
  if (custom && config.headers !== undefined) {
    try {
      for (const [key, value] of parseCustomHeaders(config.headers)) {
        if (RESERVED_HEADERS.has(key.toLowerCase().trim()) || typeof value !== 'string') {
          invalid('不支持的自定义请求头');
        }
        headers.set(key, value);
        if (/cookie|auth|key|token|session|sign|phone|device/i.test(key) && value.trim()) {
          sensitive.push(value.trim());
          for (const part of value.split(/;\s*/)) {
            const equals = part.indexOf('=');
            if (equals >= 0 && part.slice(equals + 1).trim()) sensitive.push(part.slice(equals + 1).trim());
          }
        }
      }
    } catch {
      invalid('自定义请求头格式错误，或尝试覆盖保留请求头');
    }
  } else if (!custom) {
    headers.set('content-type', 'application/json');
  }

  const successKeyword = custom ? config.successKeyword ?? '' : '';
  if (typeof successKeyword !== 'string') invalid('成功关键词应为文本');
  const body = custom ? config.body : '{}';
  if (body !== undefined && typeof body !== 'string') invalid('自定义请求体应为文本');
  return {
    enabled: true,
    protocol,
    self: { url: new URL(`${root}/api/user/self`), method: 'GET', headers: auth },
    claim: { url, method, headers, body: method === 'GET' || method === 'HEAD' ? undefined : body },
    successKeyword: successKeyword.trim(),
    sensitive,
  };
}

async function request({ url, method, headers, body }, timeoutMs) {
  const signal = AbortSignal.timeout(timeoutMs);
  try {
    const response = await fetch(url, { method, headers, body, signal, redirect: 'manual' });
    if (!response.ok) {
      await response.body?.cancel();
      return { error: `站点返回 HTTP ${response.status}` };
    }
    const chunks = [];
    let size = 0;
    for await (const chunk of response.body ?? []) {
      size += chunk.byteLength;
      if (size > 65536) return { error: '响应体超过 64 千字节' };
      chunks.push(chunk);
    }
    const text = Buffer.concat(chunks).toString('utf8');
    let payload;
    try {
      payload = JSON.parse(text);
    } catch {
      // 自定义签到可使用用户明确配置的文本成功关键词。
    }
    return { text, payload };
  } catch {
    return { error: signal.aborted ? '请求超时' : '网络请求失败' };
  }
}

function identityOf(payload, sensitive) {
  const data = payload?.data;
  for (const object of [data, payload]) {
    for (const key of ['nickname', 'username', 'display_name', 'displayName', 'public_uid', 'publicUid']) {
      const value = object?.[key];
      const text = typeof value === 'string' ? value : Number.isSafeInteger(value) ? String(value) : '';
      if (!text.trim() || /[\p{Cc}\p{Cf}]/u.test(text) || text.length > 160) continue;
      if (/^\s*(?:\+?\d[ .()-]*){7,15}\s*$/.test(text) && !/^public/i.test(key)) continue;
      if (sensitive.some(secret => text.includes(secret))) continue;
      return text;
    }
  }
  return '';
}

function detailOf(payload, sensitive) {
  const data = payload?.data ?? payload;
  const rawQuota = data?.quota ?? data?.balance ?? data?.remain_quota;
  const quota = typeof rawQuota === 'number' ||
    (typeof rawQuota === 'string' && /^-?\d+(?:\.\d+)?$/.test(rawQuota)) ? Number(rawQuota) : NaN;
  const identity = identityOf(payload, sensitive);
  const account = identity ? `，站点账号 ${identity}` : '';
  const quotaDetail = Number.isFinite(quota) && !sensitive.some(secret => String(quota).includes(secret))
    ? `，可用额度 ${quota}` : '';
  return { text: account + quotaDetail, identity };
}

async function verifyAccount(account, sensitive) {
  const { error, payload } = await request(account.self, 15000);
  if (error) return { kind: 'failure', message: error };
  if (payload?.success !== true) return { kind: 'failure', message: '站点未明确确认账号验证成功' };
  const detail = detailOf(payload, sensitive);
  return { kind: 'success', message: `账号验证成功${detail.text}` };
}

async function checkIn(account, sensitive) {
  const { error, text, payload } = await request(account.claim, 20000);
  if (error) return { kind: 'failure', message: error };
  const businessMessage = payload?.message ?? payload?.msg ?? payload?.data?.message;
  const detail = detailOf(payload, sensitive);
  if (typeof businessMessage === 'string' && DONE_MESSAGE.test(businessMessage.trim())) {
    return { kind: 'alreadyComplete', message: `今日已签到${detail.text}`, identity: detail.identity };
  }
  if (payload?.success === false) return { kind: 'failure', message: '站点拒绝签到' };
  const verified = account.successKeyword ? text.includes(account.successKeyword) : payload?.success === true;
  if (!verified) return { kind: 'failure', message: '响应缺少明确的签到成功标志' };
  return { kind: 'success', message: `签到成功${detail.text}`, identity: detail.identity };
}

function counts() {
  return { success: 0, alreadyComplete: 0, skipped: 0, failure: 0 };
}

function totals(stats) {
  const total = stats.success + stats.alreadyComplete + stats.skipped + stats.failure;
  return `共 ${total} 项，成功 ${stats.success}，已完成 ${stats.alreadyComplete}，跳过 ${stats.skipped}，失败 ${stats.failure}`;
}

async function runAccount(entry, dryRun, mode, sensitive) {
  const started = Date.now();
  const stats = counts();
  let number = 0;
  const stage = async (name, action) => {
    number += 1;
    const stageStart = Date.now();
    log(`账号 ${entry.number} · 阶段 ${number} ${name}`);
    let result;
    try {
      result = await action();
    } catch {
      result = { kind: 'failure', message: '该阶段发生异常' };
    }
    stats[result.kind] += 1;
    log(`${result.warning ? '⚠️' : ICON[result.kind]} ${result.message}（${Date.now() - stageStart} 毫秒）`);
    return result;
  };

  const setup = await stage('检查配置', () => {
    if (entry.error) return { kind: 'failure', message: entry.error };
    if (!entry.account.enabled) return { kind: 'skipped', message: '该账号已暂停' };
    return { kind: 'success', message: '账号配置有效' };
  });
  let result = setup.kind;
  if (result === 'success') {
    const name = mode === 'verify' ? '验证账号' : '提交签到';
    if (dryRun) {
      await stage(name, () => ({ kind: 'skipped', message: '断网预演，未发送请求' }));
    } else if (mode === 'verify') {
      result = (await stage(name, () => verifyAccount(entry.account, sensitive))).kind;
    } else {
      const claim = await stage(name, () => checkIn(entry.account, sensitive));
      result = claim.kind;
      if (claim.kind !== 'failure' && !claim.identity && entry.account.protocol === 'newapi') {
        const lookupResult = await stage('核对账号身份', async () => {
          const lookup = await verifyAccount(entry.account, sensitive);
          if (lookup.kind === 'success') return lookup;
          return { kind: 'skipped', warning: true, message: `未能读取账号身份（${lookup.message}）` };
        });
        if (lookupResult.kind === 'failure') result = 'failure';
      }
    }
  }
  log(`账号 ${entry.number} 统计 · ${totals(stats)}，耗时 ${Date.now() - started} 毫秒`);
  return { result, stats };
}

function selectedForNotification() {
  const setting = (process.env.QINGLONG_NOTIFY ?? 'auto').trim().toLowerCase();
  if (TRUE_VALUES.has(setting)) return true;
  if (FALSE_VALUES.has(setting)) return false;

  const filename = path.basename(__filename);
  const relative = __filename.replace(/^\/ql\/(?:data\/)?scripts\//, '');
  const selectors = (process.env.QINGLONG_NOTIFY_SCRIPTS ?? '').split(/[,;\s]+/).filter(Boolean);
  return selectors.some(selector => {
    if ([CATALOG_ID, filename, relative].includes(selector)) return true;
    const glob = selector.replace(/[|\\{}()[\]^$+.]/g, '\\$&').replace(/\*/g, '.*').replace(/\?/g, '.');
    return new RegExp(`^${glob}$`).test(filename);
  });
}

async function notify(summary, dryRun, footer) {
  try {
    if (!selectedForNotification()) return '已关闭或未列入通知名单';
    if (dryRun) return '断网预演，跳过外部通知';
    const notifyPath = [
      process.env.QINGLONG_NOTIFY_DIR && path.join(path.resolve(process.env.QINGLONG_NOTIFY_DIR), 'sendNotify.js'),
      '/ql/data/scripts/sendNotify.js',
      '/ql/scripts/sendNotify.js',
    ].find(file => file && existsSync(file));
    if (!notifyPath) return '未找到青龙通知模块';
    const env = { ...process.env };
    delete env[ACCOUNTS_ENV];
    const body = `任务${STATUS_LABELS[summary.status]}。账号总数 ${summary.accounts}，成功 ${summary.succeeded}，失败 ${summary.failed}，跳过 ${summary.skipped}。\n${footer}`;
    const code = `
      const [file, title, body] = process.argv.slice(1);
      Promise.resolve().then(async () => {
        const { sendNotify } = require(file);
        if (typeof sendNotify !== 'function') throw new Error();
        await sendNotify(title, body);
      }).catch(() => { process.exitCode = 1; });
    `;
    return await new Promise(resolve => {
      const child = spawn(process.execPath, ['-e', code, notifyPath, TITLE, body], {
        env, stdio: 'ignore', timeout: 10000, killSignal: 'SIGKILL',
      });
      child.once('error', () => resolve('通知发送失败'));
      child.once('close', exitCode => resolve(exitCode === 0 ? '通知模块已处理' : '通知发送失败或超时'));
    });
  } catch {
    return '通知发送失败';
  }
}

async function main() {
  const started = Date.now();
  const dryRun = TRUE_VALUES.has((process.env.CYBER_EGG_CHECKIN_DRY_RUN ?? '').trim().toLowerCase());
  const mode = process.env.CYBER_EGG_CHECKIN_MODE?.trim() || 'claim';
  const selection = process.env.CYBER_EGG_CHECKIN_ACCOUNT?.trim();
  const lines = (process.env[ACCOUNTS_ENV] ?? '').split(/\r?\n/).filter(line => line.trim());
  const steps = counts();
  const summary = { mode: dryRun ? 'dry-run' : mode === 'verify' ? 'verify' : 'claim', accounts: 0,
    succeeded: 0, failed: 0, skipped: 0, steps, status: 'configuration-error' };

  log(`========== ${TITLE} ==========`);
  log(`🕒 开始时间 ${new Date(started).toISOString()}`);
  log(`运行模式 ${dryRun ? '断网预演 · ' : ''}${mode === 'verify' ? '账号验证' : '每日签到'}`);

  const entries = lines.map((line, index) => ({ number: index + 1, line }))
    .filter(entry => !selection || String(entry.number) === selection);
  summary.accounts = entries.length;
  log(`账号数量 ${summary.accounts}`);

  if (!['claim', 'verify'].includes(mode)) {
    log('❌ 运行方式配置错误');
  } else if (!lines.length) {
    log(`❌ 未配置 ${ACCOUNTS_ENV}`);
  } else if (!entries.length) {
    log('❌ 所选账号序号不存在');
  } else {
    for (const entry of entries) {
      try {
        entry.account = parseAccount(entry.line);
      } catch (error) {
        entry.error = error instanceof ConfigurationError ? error.message : '账号配置无法读取';
      }
    }
    const sensitive = entries.flatMap(entry => entry.account?.sensitive ?? []);
    for (const entry of entries) {
      const { result, stats } = await runAccount(entry, dryRun, mode, sensitive);
      for (const kind of Object.keys(steps)) steps[kind] += stats[kind];
      if (result === 'failure') summary.failed += 1;
      else if (result === 'skipped') summary.skipped += 1;
      else summary.succeeded += 1;
    }
    if (summary.failed) {
      summary.status = summary.succeeded ? 'partial-failure'
        : entries.every(entry => entry.error || !entry.account?.enabled) ? 'configuration-error' : 'failure';
    } else if (summary.succeeded) {
      summary.status = dryRun ? 'dry-run' : 'success';
    } else {
      log('❌ 所有选定账号均已暂停');
    }
  }

  const success = summary.status === 'success' || summary.status === 'dry-run';
  process.exitCode = success ? 0 : 1;
  const {text: footer} = await qinglongRandomText({dryRun: dryRun || summary.status === 'configuration-error', timeoutMs: 3000});
  summary.notification = await notify(summary, dryRun, footer);
  summary.durationMs = Date.now() - started;
  summary.finishedAt = new Date().toISOString();
  log('----------------------------------------');
  log(`任务统计 · 共 ${summary.accounts} 个账号，成功 ${summary.succeeded}，失败 ${summary.failed}，跳过 ${summary.skipped}`);
  log(`子任务统计 · ${totals(steps)}`);
  log(`通知状态 ${summary.notification}`);
  log(`完成时间 ${summary.finishedAt}，总耗时 ${summary.durationMs} 毫秒`);
  log(`最终状态 ${STATUS_LABELS[summary.status]}`);
  console.log(`TASK_SUMMARY=${JSON.stringify(summary)}`);
  console.log(footer);
}

void main();
