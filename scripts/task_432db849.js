// name: 赛博鸡蛋中转站签到
// cron: 20 11 * * *
// SPDX-License-Identifier: MIT
// 签到接口源自 WOchovy233/dsh-cyber-egg 的 index.js（a375896f1a11f4d15583eaf963cf845afb776d22）。
// 已按上游 f9385d14b351befa3956217121c7fb73de6c7cd4 核对签到和账号查询接口。

'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// qinglong-notification-tasks: 检查配置,提交签到,验证账号,核对账号身份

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
const RELEASE_PATH = 'scripts/task_432db849.js';
const ACCOUNTS_ENV = 'CYBER_EGG_CHECKIN_ACCOUNTS';
const TRUE_VALUES = new Set(['1', 'true', 'yes', 'on']);
const FALSE_VALUES = new Set(['0', 'false', 'no', 'off']);
const METHODS = new Set(['GET', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS']);
const RESERVED_HEADERS = new Set([
  'authorization', 'new-api-user', 'host', 'connection', 'content-length',
  'transfer-encoding', 'proxy-authorization', 'upgrade',
]);
const DONE_MESSAGE = /^(?:您|你)?(?:今天|今日)?(?:已签到|已经签到|重复签到|已完成签到|已经完成签到)(?:过)?[。！!！.]?$/u;
const TASKS = ['检查配置', '提交签到', '验证账号', '核对账号身份'];
const ICON = { success: '✅', already_complete: '☑️', skipped: '⏭️', failed: '❌' };
const STATUS_LABELS = {
  success: '成功', 'dry-run': '断网预演', failure: '失败',
  'partial-failure': '部分失败', 'configuration-error': '配置错误',
};

class ConfigurationError extends Error {}

function timeOf(date, full = false) {
  const pad = value => String(value).padStart(2, '0');
  const time = [date.getHours(), date.getMinutes(), date.getSeconds()].map(pad).join(':');
  return full ? `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${time}` : time;
}

function log(message) {
  console.log(`[${timeOf(new Date())}] ${message}`);
}

const seconds = elapsed => (elapsed / 1000).toFixed(3);

function invalid(message) {
  throw new ConfigurationError(message);
}

function parseCustomHeaders(raw) {
  if (typeof raw === 'string') {
    const source = raw.trim();
    if (!source) return [];
    if (source.startsWith('{')) return parseCustomHeaders(JSON.parse(source));
    return source.split(/\r?\n/).filter(line => line.trim()).map(line => {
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
  const userId = config.userId === '' ? undefined : config.userId;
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
  const quotaDetail = Number.isFinite(quota) && !sensitive.some(secret => String(quota).includes(secret))
    ? `，可用额度 ${quota}` : '';
  return { quotaDetail, identity };
}

async function verifyAccount(account, sensitive) {
  const { error, payload } = await request(account.self, 15000);
  if (error) return { kind: 'failed', message: error };
  if (payload?.success !== true) return { kind: 'failed', message: '站点未明确确认账号验证成功' };
  const { quotaDetail, identity } = detailOf(payload, sensitive);
  return { kind: 'success', message: `账号验证成功${quotaDetail}`, identity };
}

async function checkIn(account, sensitive) {
  const { error, text, payload } = await request(account.claim, 20000);
  if (error) return { kind: 'failed', message: error };
  const businessMessage = payload?.message ?? payload?.msg ?? payload?.data?.message;
  const { quotaDetail, identity } = detailOf(payload, sensitive);
  if (typeof businessMessage === 'string' && DONE_MESSAGE.test(businessMessage.trim())) {
    return { kind: 'already_complete', message: `今日已签到${quotaDetail}`, identity };
  }
  if (payload?.success === false) return { kind: 'failed', message: '站点拒绝签到' };
  const verified = account.successKeyword ? text.includes(account.successKeyword) : payload?.success === true;
  if (!verified) return { kind: 'failed', message: '响应缺少明确的签到成功标志' };
  return { kind: 'success', message: `签到成功${quotaDetail}`, identity };
}


function counts() {
  return { success: 0, already_complete: 0, skipped: 0, failed: 0 };
}

function totalOf(stats) {
  return Object.values(stats).reduce((total, count) => total + count, 0);
}

function countLine(stats) {
  return `成功 ${stats.success}，已完成 ${stats.already_complete}，跳过 ${stats.skipped}，失败 ${stats.failed}`;
}

function printCounts(stats) {
  console.log(`✅ 成功：${stats.success}`);
  console.log(`☑️ 已完成：${stats.already_complete}`);
  console.log(`⏭️ 跳过：${stats.skipped}`);
  console.log(`❌ 失败：${stats.failed}`);
}

async function runAccount(entry, index, total, dryRun, mode, sensitive) {
  const started = performance.now();
  const results = [];
  const stats = counts();
  console.log(`==== 账号 ${index}/${total} 开始 ====`);

  const stage = async (name, action) => {
    const stageStart = performance.now();
    let result;
    try {
      result = await action();
    } catch {
      result = { kind: 'failed', message: '该阶段发生异常' };
    }
    stats[result.kind] += 1;
    results.push({ name, kind: result.kind, message: result.message });
    const identity = result.identity ? `，站点账号 ${result.identity}` : '';
    const icon = result.warning ? '⚠️' : ICON[result.kind];
    log(`${icon} 阶段 ${results.length} ${name} · ${result.message}${identity}（${seconds(performance.now() - stageStart)} 秒）`);
    return result;
  };

  const setup = await stage(TASKS[0], () => {
    if (entry.error) return { kind: 'failed', message: entry.error };
    if (!entry.account.enabled) return { kind: 'skipped', message: '该账号已暂停' };
    return { kind: 'success', message: '账号配置有效' };
  });

  let outcome = setup.kind;
  if (outcome === 'success') {
    const name = mode === 'verify' ? TASKS[2] : TASKS[1];
    if (dryRun) {
      await stage(name, () => ({ kind: 'skipped', message: '断网预演，未发送请求' }));
      outcome = 'preview';
    } else if (mode === 'verify') {
      outcome = (await stage(name, () => verifyAccount(entry.account, sensitive))).kind;
    } else {
      const claim = await stage(name, () => checkIn(entry.account, sensitive));
      outcome = claim.kind;
      if (outcome !== 'failed' && !claim.identity && entry.account.protocol === 'newapi') {
        const lookup = await stage(TASKS[3], async () => {
          const lookup = await verifyAccount(entry.account, sensitive);
          return lookup.kind === 'success' ? lookup
            : { kind: 'skipped', warning: true, message: `未能读取账号身份（${lookup.message}）` };
        });
        if (lookup.kind === 'failed') outcome = 'failed';
      }
    }
  }

  log(`📊 账号任务统计：总数 ${totalOf(stats)}，${countLine(stats)}，耗时 ${seconds(performance.now() - started)} 秒`);
  console.log(`==== 账号 ${index}/${total} 完成 ====`);
  return { outcome, results };
}

function selectedForNotification() {
  const setting = (process.env.QINGLONG_NOTIFY ?? 'auto').trim().toLowerCase();
  if (FALSE_VALUES.has(setting)) return false;
  const configured = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (configured === undefined) return TRUE_VALUES.has(setting);

  const filename = path.basename(__filename);
  const relative = __filename.replace(/^\/ql\/(?:data\/)?scripts\//, '');
  const names = [filename, path.basename(RELEASE_PATH)];
  const paths = [CATALOG_ID, relative, RELEASE_PATH, ...names];
  const selectors = configured.split(/[,;\s]+/).filter(Boolean);
  return selectors.some(selector => {
    if (paths.includes(selector)) return true;
    const glob = selector.replace(/[|\\{}()[\]^$+.]/g, '\\$&').replace(/\*/g, '.*').replace(/\?/g, '.');
    const pattern = new RegExp(`^${glob}$`);
    return names.some(name => pattern.test(name));
  });
}

function notificationBody(summary, accountStats, reports, configurationIssue, footer) {
  const lines = [
    `任务${STATUS_LABELS[summary.status]}`,
    `账号总数 ${summary.accounts}，${countLine(accountStats)}`,
    ...TASKS.map(name => `${name} · ${countLine(summary.task_details[name])}`),
  ];
  if (configurationIssue) lines.push(configurationIssue);
  for (const [offset, report] of reports.entries()) {
    const results = report.results
      .filter(result => result.name !== TASKS[0] || result.kind !== 'success')
      .map(result => `${result.name} ${result.message}`);
    if (results.length) lines.push(`账号 ${offset + 1} · ${results.join(' · ')}`);
  }
  lines.push(footer);
  return lines.join('\n');
}

async function notify(body, dryRun) {
  if (dryRun) return '断网预演，跳过外部通知';
  try {
    if (!selectedForNotification()) return '已关闭或未列入通知名单';
    const api = globalThis.QLAPI;
    if (typeof api?.systemNotify === 'function') {
      let timer;
      try {
        const result = await Promise.race([
          Promise.resolve().then(() => api.systemNotify(TITLE, body)),
          new Promise((_, reject) => {
            timer = setTimeout(() => reject(new Error('通知超时')), 10000);
          }),
        ]);
        if (result === false || result?.success === false ||
            (typeof result?.code === 'number' && result.code !== 0 && result.code !== 200)) {
          return '通知发送失败';
        }
        return '通知接口已处理';
      } finally {
        clearTimeout(timer);
      }
    }

    const notifyPath = [
      process.env.QINGLONG_NOTIFY_DIR && path.join(path.resolve(process.env.QINGLONG_NOTIFY_DIR), 'sendNotify.js'),
      '/ql/data/scripts/sendNotify.js',
      '/ql/scripts/sendNotify.js',
    ].find(file => file && existsSync(file));
    if (!notifyPath) return '未找到青龙通知模块';
    const env = { ...process.env };
    delete env[ACCOUNTS_ENV];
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
  const started = new Date();
  const startedAt = performance.now();
  const dryRun = TRUE_VALUES.has((process.env.CYBER_EGG_CHECKIN_DRY_RUN ?? '').trim().toLowerCase());
  const mode = process.env.CYBER_EGG_CHECKIN_MODE?.trim() || 'claim';
  const selection = process.env.CYBER_EGG_CHECKIN_ACCOUNT?.trim();
  const lines = (process.env[ACCOUNTS_ENV] ?? '').split(/\r?\n/).filter(line => line.trim());
  const entries = lines.map((line, index) => ({ number: index + 1, line }))
    .filter(entry => !selection || String(entry.number) === selection);

  console.log(`==== ${TITLE} 开始 ====`);
  console.log(`🕐 开始时间：${timeOf(started, true)}`);
  console.log(`运行模式：${dryRun ? '断网预演' : mode === 'verify' ? '账号验证' : '每日签到'}`);
  console.log(`账号数量：${entries.length}`);

  let configurationIssue = '';
  if (!['claim', 'verify'].includes(mode)) configurationIssue = '运行方式配置错误';
  else if (!lines.length) configurationIssue = `未配置 ${ACCOUNTS_ENV}`;
  else if (!entries.length) configurationIssue = '所选账号序号不存在';

  const reports = [];
  if (!configurationIssue) {
    for (const entry of entries) {
      try {
        entry.account = parseAccount(entry.line);
      } catch (error) {
        entry.error = error instanceof ConfigurationError ? error.message : '账号配置无法读取';
      }
    }
    const sensitive = entries.flatMap(entry => entry.account?.sensitive ?? []);
    for (const [offset, entry] of entries.entries()) {
      const processed = offset + 1;
      reports.push(await runAccount(entry, processed, entries.length, dryRun, mode, sensitive));
      if (processed % 10 === 0 || processed === entries.length) {
        log(`📊 账号进度：${processed}/${entries.length}（${(processed / entries.length * 100).toFixed(1)}%）`);
      }
    }
  } else if (entries.length) {
    log(`📊 账号进度：0/${entries.length}（0.0%）`);
  }

  const taskDetails = Object.fromEntries(TASKS.map(name => [name, counts()]));
  const taskStats = counts();
  const accountStats = { ...counts(), preview: 0 };
  for (const report of reports) {
    accountStats[report.outcome] += 1;
    for (const result of report.results) {
      taskDetails[result.name][result.kind] += 1;
      taskStats[result.kind] += 1;
    }
  }

  // 保留旧版机器摘要的既有计数与字段。
  const succeeded = accountStats.success + accountStats.already_complete + accountStats.preview;
  const { failed, skipped } = accountStats;
  let status = 'configuration-error';
  if (failed) {
    if (succeeded) status = 'partial-failure';
    else if (entries.some(entry => entry.account?.enabled)) status = 'failure';
  } else if (succeeded) {
    status = dryRun ? 'dry-run' : 'success';
  } else if (!configurationIssue) {
    configurationIssue = '所有选定账号均已暂停';
  }
  if (configurationIssue) log(`❌ ${configurationIssue}`);

  process.exitCode = status === 'success' || status === 'dry-run' ? 0 : 1;
  const summary = {
    mode: dryRun ? 'dry-run' : mode === 'verify' ? 'verify' : 'claim',
    accounts: entries.length,
    succeeded,
    failed,
    skipped,
    steps: {
      success: taskStats.success, alreadyComplete: taskStats.already_complete,
      skipped: taskStats.skipped, failure: taskStats.failed,
    },
    status,
    task_details: taskDetails,
  };

  const { text: footer } = await qinglongRandomText({ dryRun: dryRun || status === 'configuration-error' });
  const body = notificationBody(summary, accountStats, reports, configurationIssue, footer);
  summary.notification = await notify(body, dryRun);
  const finished = new Date();
  summary.durationMs = Math.round(performance.now() - startedAt);
  summary.finishedAt = finished.toISOString();

  console.log('📊 === 汇总统计 ===');
  console.log(`📋 任务统计 · 总数：${totalOf(taskStats)}`);
  printCounts(taskStats);
  console.log(`👥 账号统计 · 总数：${summary.accounts}`);
  printCounts(accountStats);
  if (dryRun) console.log(`🧪 预演通过：${accountStats.preview}`);
  console.log(`📢 通知状态：${summary.notification}`);
  console.log(`⏱️ 总耗时：${seconds(summary.durationMs)} 秒`);
  console.log(`🕐 完成时间：${timeOf(finished, true)}`);
  console.log(`最终状态：${STATUS_LABELS[status]}`);
  console.log(`==== ${TITLE} 完成 ====`);
  console.log(`TASK_SUMMARY=${JSON.stringify(summary)}`);
  console.log(footer);
}

void main();
