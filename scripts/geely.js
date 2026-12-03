// name: 吉利汽车签到
// cron: 37 0 * * *
// qinglong-notification-tasks: 每日签到,累计签到查询,能量体查询
/**
 * 吉利汽车 APP 每日签到 · 青龙独立维护版
 *
 * 上游：xqy0213/script · geely.js
 * 仓库：https://github.com/xqy0213/script
 * 分支：master
 * 提交：64301325a938956d92d40ea631f4439956d159ca
 * 授权：MIT
 * 合并来源：https://github.com/xuyan0213/script · geely.js，master，提交同上。
 * 原始说明引用 https://raw.githubusercontent.com/wf021325/qx/master/task/geely.js
 * （Quantumult X 抓包和定时模板）。
 * 上游记录于 2024-06-22、2024-08-28，原定时为 1 0 * * *。
 * Node.js 18 或以上版本独立运行，无第三方业务依赖。
 *
 * 功能盘点（主来源）：
 * - POST /api/v1/userSign/sign/risk 完成风控签到（MD5 X-Data-Sign）
 * - POST /api/v1/userSign/getSignMsg 查询当月累计/连续签到天数
 * - GET  /api/v1/growthSystem/energyBody/summary 查询能量体总量
 * - 可选从 iTunes lookup 读取最新 App 版本号（失败回退本地默认）
 * - 上游 QX/Surge Cookie 重写抓取改为青龙环境变量配置
 * - 移除上游从外网下载 CryptoJS、调试打印原始请求/响应、以及 Node 固定 exit(1) 等不安全行为
 * - 无发帖/评论/分享等公开内容副作用
 *
 * GEELY_ACCOUNTS（必填）：每个非空行一个账号。
 * 推荐格式：token|devicesn（仅在首个 | 处拆分，后续凭据原文保留）
 * 亦支持单行 JSON：{"token":"...","devicesn":"..."}
 * 从本人已登录的吉利汽车 App 打开个人中心，在授权设备上查看
 * app.geely.com 的 /my/getMyCenterCounts 请求头。将同一次登录取得的 token
 * 和 devicesn 保存到同一行，凭据失效时一起更新。用完关闭抓包，请勿分享凭据。
 * 兼容别名：GEELY_ACCOUNTS 为空时依次读取 geely_val、GEELY_VAL（格式相同）。
 * GEELY_APP_VERSION：可选 App 版本号覆盖；未设置时 live 尝试 iTunes 查询，失败使用 3.25.0。
 * GEELY_DRY_RUN=1：断网校验参数及三个请求的构造，跳过业务和通知投递。
 * GEELY_TIMEOUT_MS：请求超时毫秒，默认 15000（1000–60000）。
 * QINGLONG_NOTIFY / QINGLONG_NOTIFY_SCRIPTS / QINGLONG_NOTIFY_DIR：青龙通知策略。
 *
 * MIT License
 *
 * Copyright (c) xqy0213/script contributors
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in all
 * copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
 * SOFTWARE.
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

const crypto = require('node:crypto');
const https = require('node:https');
const fs = require('node:fs');
const path = require('node:path');
const { validateHeaderValue } = require('node:http');
const { execFile } = require('node:child_process');

const TITLE = '吉利汽车签到';
const CATALOG_ID = '02e05daa6ec7b4fc';
const CREDENTIAL_ENV = 'GEELY_ACCOUNTS';
const CREDENTIAL_ALIASES = ['geely_val', 'GEELY_VAL'];
const DRY_RUN_ENV = 'GEELY_DRY_RUN';
const DEFAULT_APP_VERSION = '3.25.0';
const APP_STORE_LOOKUP = 'https://itunes.apple.com/cn/lookup?id=1518762715';
const SIGN_CID = 'BLqo2nmmoPgGuJtFDWlUjRI2b1b';
const SIGN_SALT = "0]3K@'9MK+6Jf";
const DEFAULT_TIMEOUT_MS = 15000;
const MAX_RESPONSE_BYTES = 1024 * 1024;
const ACCOUNT_GAP_MS = 1500;
const TASKS = ['每日签到', '累计签到查询', '能量体查询'];
const OUTCOMES = {
  success: ['✅', '成功'],
  already_complete: ['☑️', '已完成'],
  skipped: ['⏭️', '跳过'],
  failed: ['❌', '失败'],
};
const freshCounts = () => ({ success: 0, already_complete: 0, skipped: 0, failed: 0 });

const secrets = new Set();

const stamp = () =>
  new Date().toLocaleTimeString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false });
const nowText = () =>
  new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  })
    .format(new Date())
    .replace(/\//g, '-');
const log = (text) => console.log(`[${stamp()}] ${text}`);
const enabled = (value) => /^(1|true|yes|on)$/i.test(String(value || '').trim());
const disabled = (value) => /^(0|false|no|off)$/i.test(String(value || '').trim());

function remember(value) {
  if (typeof value === 'string' && value.trim()) {
    secrets.add(value);
    secrets.add(value.trim());
  }
}

function safeDisplay(value, isPublicUid = false) {
  if (typeof value !== 'string' && typeof value !== 'number') return '';
  if (typeof value === 'number' && !Number.isFinite(value)) return '';
  const text = String(value);
  if (!text.trim() || text.includes('TASK_SUMMARY=') ||
      /[\u0000-\u001f\u007f-\u009f\u2028-\u202e\u2066-\u2069]/.test(text)) return '';
  if ([...secrets].some((secret) => text.includes(secret))) return '';
  if (/(?:^|\D)(?:\+?86[- ]?)?1[3-9]\d{9}(?:$|\D)/.test(text)) return '';
  if (!isPublicUid && /\+?\d[\d ()-]{8,}\d|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}/i.test(text)) return '';
  return text;
}

function timeoutMs() {
  const value = Number.parseInt(process.env.GEELY_TIMEOUT_MS || '', 10);
  return Number.isFinite(value) && value >= 1000 && value <= 60000 ? value : DEFAULT_TIMEOUT_MS;
}

function notificationSelected() {
  const mode = (process.env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase();
  if (disabled(mode) || (mode !== 'auto' && !enabled(mode))) return false;
  const raw = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (raw === undefined) return enabled(mode);
  const selectors = raw.split(/[,;\s]+/).filter(Boolean);
  if (selectors.includes('*')) return true;
  const names = [
    CATALOG_ID,
    '0909dbea8968ed50',
    'scripts/geely.js',
    'scripts/xuyan0213_script_geely.js',
    'xuyan0213_script_geely.js',
    'geely.js',
    'geely',
    path.basename(__filename),
    path.relative(process.cwd(), __filename).split(path.sep).join('/'),
    'candidate.js',
  ];
  return selectors.some((selector) => {
    const pattern =
      '^' +
      selector
        .split('*')
        .map((part) =>
          part
            .split('?')
            .map((token) => token.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
            .join('.')
        )
        .join('.*') +
      '$';
    return names.some((name) => new RegExp(pattern, 'i').test(name));
  });
}

function readCredentialRaw() {
  const primary = process.env[CREDENTIAL_ENV];
  if (primary != null && String(primary).trim() !== '') return String(primary);
  for (const alias of CREDENTIAL_ALIASES) {
    const value = process.env[alias];
    if (value != null && String(value).trim() !== '') return String(value);
  }
  return '';
}

function credentialText(value) {
  return typeof value === 'string' || typeof value === 'number' ? String(value) : '';
}

function parseAccountLine(line, index, dryRun) {
  let label = '';
  let token = '';
  let devicesn = '';

  const trimmed = String(line || '').trim();
  if (!trimmed) {
    return { index, label, token, devicesn, valid: false, reason: '空行' };
  }

  if (trimmed.startsWith('{')) {
    try {
      const obj = JSON.parse(trimmed);
      token = credentialText(obj.token || obj.Token);
      devicesn = credentialText(obj.devicesn || obj.deviceSN || obj.deviceSn || obj.device_sn);
      if (typeof obj.label === 'string') label = obj.label.trim();
    } catch {
      return { index, label, token, devicesn, valid: false, reason: 'JSON 解析失败' };
    }
  } else {
    const pipe = trimmed.indexOf('|');
    if (pipe <= 0) {
      return {
        index,
        label,
        token,
        devicesn,
        valid: false,
        reason: '缺少 token|devicesn 或 JSON 凭据',
      };
    }
    // 仅在首个 | 处拆分；devicesn 侧后续分隔符原样保留
    token = trimmed.slice(0, pipe).trim();
    devicesn = trimmed.slice(pipe + 1).trim();
  }

  remember(token);
  remember(devicesn);

  let reason = '';
  const placeholder = /请替换|your[_-]?token|changeme|xxxxxxxx/i;
  if (!token.trim() || !devicesn.trim()) {
    reason = '须提供同一账号的 token 和 devicesn';
  } else if (!dryRun && (placeholder.test(token) || placeholder.test(devicesn))) {
    reason = '正式运行须使用真实凭据';
  } else if ([token, devicesn].some((value) => value.length > 4096 || /[^\x20-\x7e]/.test(value))) {
    reason = '凭据不是有效的请求头字符串';
  }

  return {
    index,
    label,
    token,
    devicesn,
    valid: !reason,
    reason,
  };
}

function parseAccounts(raw, dryRun = false) {
  return String(raw || '')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line, i) => parseAccountLine(line, i + 1, dryRun));
}

function formatSignDate(tsSec) {
  const d = new Date(tsSec * 1000);
  const pad = (n) => String(n).padStart(2, '0');
  return (
    `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ` +
    `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
  );
}

function buildSignHeaders(account, appVersion, body) {
  const ts = Math.floor(Date.now() / 1000);
  const signDate = formatSignDate(ts);
  const payload =
    body != null
      ? body
      : JSON.stringify({
          signDate,
          ts: String(ts),
          cId: SIGN_CID,
        });
  const signRaw = `cId=${SIGN_CID}&signDate=${ts * 1000}&ts=${ts}${SIGN_SALT}`;
  const sign = crypto.createHash('md5').update(signRaw, 'utf8').digest('hex');
  const sweet = {
    appVersion,
    deviceUUID: account.devicesn,
    geelyDeviceId: account.devicesn,
  };
  return {
    headers: {
      'X-Data-Sign': sign,
      appVersion,
      deviceSN: account.devicesn,
      sweet_security_info: JSON.stringify(sweet),
      token: account.token,
      platform: 'iOS',
      'User-Agent': `GLMainProject/${appVersion} (iPhone; iOS 17.6.1; Scale/2.00)`,
      'Content-Type': 'application/json',
      Accept: 'application/json, text/plain, */*',
    },
    body: payload,
    ts,
    signDate,
  };
}

function httpRequest(urlString, { method = 'GET', headers = {}, body = null } = {}) {
  if (enabled(process.env[DRY_RUN_ENV])) return Promise.reject(new Error('dry-run'));
  return new Promise((resolve, reject) => {
    const payload = body == null ? null : Buffer.from(String(body), 'utf8');
    const reqHeaders = { ...headers };
    if (payload) reqHeaders['Content-Length'] = String(payload.length);
    let req;
    let settled = false;
    const deadline = setTimeout(() => {
      fail('timeout');
      req?.destroy();
    }, timeoutMs());
    function finish(error, result) {
      if (settled) return;
      settled = true;
      clearTimeout(deadline);
      if (error) reject(error);
      else resolve(result);
    }
    function fail(code) {
      finish(new Error(code));
    }
    try {
      req = https.request(urlString, { method, headers: reqHeaders }, (res) => {
        const statusCode = res.statusCode || 0;
        if (statusCode < 200 || statusCode >= 300) {
          fail(statusCode === 401 || statusCode === 403 ? 'credential-invalid' : 'http-error');
          res.destroy();
          return;
        }
        const parts = [];
        let size = 0;
        res.on('data', (chunk) => {
          if (settled) return;
          size += chunk.length;
          if (size > MAX_RESPONSE_BYTES) {
            fail('response-too-large');
            res.destroy();
            req.destroy();
            return;
          }
          parts.push(chunk);
        });
        res.on('error', () => fail('response-error'));
        res.on('aborted', () => fail('response-aborted'));
        res.on('end', () => finish(null, {
          statusCode,
          text: Buffer.concat(parts).toString('utf8'),
        }));
      });
      req.on('error', () => fail('network-error'));
      req.end(payload);
    } catch {
      fail('request-invalid');
      req?.destroy();
    }
  });
}

function parseJson(text) {
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

function showIdentity(obj, accountIndex) {
  if (!obj || typeof obj !== 'object') return;
  const bags = [obj.data?.userInfo, obj.data, obj.user, obj.profile, obj].filter(
    (v) => v && typeof v === 'object' && !Array.isArray(v)
  );
  const fields = [
    'nickname',
    'nickName',
    'nick_name',
    'username',
    'userName',
    'user_name',
    'displayName',
    'display_name',
    'name',
    'publicUid',
    'public_uid',
    'uid',
  ];
  const privateValues = bags.flatMap((bag) => Object.entries(bag)
    .filter(([key]) => /^(?:phone(?:number)?|mobile(?:number)?|tel|token|cookie|(?:session|device|geelydevice)(?:id|sn|uuid)?)$/i.test(key.replace(/_/g, '')))
    .map(([, value]) => typeof value === 'string' || typeof value === 'number' ? String(value) : '')
    .filter(Boolean));
  for (const bag of bags) {
    for (const field of fields) {
      const publicUid = ['publicUid', 'public_uid', 'uid'].includes(field);
      const identity = safeDisplay(bag[field], publicUid);
      if (identity && !privateValues.some((value) => identity.includes(value))) {
        log(`账号 ${accountIndex} 官方身份（${field}）：${identity}`);
        return;
      }
    }
  }
}

async function resolveAppVersion(dryRun) {
  const override = String(process.env.GEELY_APP_VERSION || '').trim();
  if (override) return { version: override, source: 'override' };
  if (dryRun) return { version: DEFAULT_APP_VERSION, source: 'dry-run' };
  try {
    const response = await httpRequest(APP_STORE_LOOKUP, {
      method: 'GET',
      headers: {
        Accept: 'application/json',
        'User-Agent': 'Mozilla/5.0 (compatible; QinglongGeelyCheckin/1.0)',
      },
    });
    const data = parseJson(response.text);
    const version = data && data.results && data.results[0] && data.results[0].version;
    if (typeof version === 'string' && /^\d+(?:\.\d+){1,3}$/.test(version.trim())) {
      return { version: version.trim(), source: 'lookup' };
    }
  } catch {
    // fall through
  }
  return { version: DEFAULT_APP_VERSION, source: 'fallback' };
}

function interpretSignIn(response, result = requireObject(response)) {
  const code = String(result.code == null ? '' : result.code);
  const message = typeof result.message === 'string' ? result.message : '';
  checkCredentials(result);
  if (response.statusCode === 200 && code === 'success') {
    return { state: 'success', message: message || '签到成功', result };
  }
  const confirmsDuplicate = /^(?:(?:您|用户|该账号)?(?:今天|今日|当日)?已签到(?:[,，。!！ ]+请勿重复(?:操作|签到)?)?|重复签到|请勿重复签到)[。.!！]*$/;
  if (response.statusCode === 200 && (code === 'already' || (code === 'fail' && confirmsDuplicate.test(message.trim())))) {
    return { state: 'alreadyComplete', message: message || '今日已签到', result };
  }
  throw new Error('sign-business');
}

function requireObject(response) {
  const result = parseJson(response.text);
  if (!result || typeof result !== 'object' || Array.isArray(result)) throw new Error('non-json');
  return result;
}

function checkCredentials(result) {
  if (/token/i.test(String(result.code ?? '')) ||
      /登录.*(?:失效|过期)|未登录|token/i.test(String(result.message ?? ''))) {
    throw new Error('credential-invalid');
  }
}

function buildSignMsg(account) {
  const now = new Date();
  return {
    url: 'https://app.geely.com/api/v1/userSign/getSignMsg',
    method: 'POST',
    headers: {
      token: account.token,
      'Content-Type': 'application/json',
      'User-Agent':
        'Mozilla/5.0 (iPhone; CPU iPhone OS 17_6_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148/ios/geelyApp',
      Accept: 'application/json, text/plain, */*',
    },
    body: JSON.stringify({
      year: String(now.getFullYear()),
      month: String(now.getMonth() + 1),
    }),
  };
}

function buildEnergySummary(account, appVersion) {
  return {
    url: 'https://app.geely.com/api/v1/growthSystem/energyBody/summary',
    method: 'GET',
    headers: {
      appVersion,
      deviceSN: account.devicesn,
      token: account.token,
      platform: 'iOS',
      'User-Agent': `GLMainProject/${appVersion} (iPhone; iOS 17.6.1; Scale/2.00)`,
      Accept: 'application/json, text/plain, */*',
    },
  };
}

const REQUEST_BUILDERS = [
  (account, appVersion) => ({
    url: 'https://app.geely.com/api/v1/userSign/sign/risk',
    method: 'POST',
    ...buildSignHeaders(account, appVersion),
  }),
  buildSignMsg,
  buildEnergySummary,
];

function numberValue(value) {
  if (typeof value === 'string' && !/^\d+(?:\.\d+)?$/.test(value.trim())) return NaN;
  return typeof value === 'string' || typeof value === 'number' ? Number(value) : NaN;
}

function readTaskResult(stage, response, accountIndex) {
  const result = requireObject(response);
  showIdentity(result, accountIndex);
  if (stage === 0) {
    const { state } = interpretSignIn(response, result);
    return state === 'success'
      ? { state, detail: '今日签到已确认' }
      : { state: 'already_complete', detail: '今日已签到' };
  }
  checkCredentials(result);
  if (result.code !== 'success') throw new Error('query-business');
  if (stage === 1) {
    const days = numberValue(result.data?.continuousSignDay);
    if (!Number.isInteger(days) || days < 0) throw new Error('invalid-days');
    return { state: 'success', detail: `累计签到：${days} 天` };
  }
  const total = numberValue(result.data?.total);
  if (!Number.isFinite(total) || total < 0) throw new Error('invalid-energy');
  return { state: 'success', detail: `能量体：${total}` };
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function sendNotify(body, dryRun) {
  if (!notificationSelected()) return '已关闭';
  if (dryRun) return '通知预演已跳过真实投递（断网）';
  const failure = '通知失败（保留业务退出码）';
  const api = globalThis.QLAPI;
  if (typeof api?.systemNotify === 'function') {
    let timer;
    try {
      const response = await Promise.race([
        api.systemNotify({ title: TITLE, content: body }),
        new Promise((_, reject) => { timer = setTimeout(reject, 10000); }),
      ]);
      if (response === false || response?.success === false ||
          (response?.code != null && ![0, 200].includes(Number(response.code)))) return failure;
      return '通知已发送';
    } catch {
      return failure;
    } finally {
      clearTimeout(timer);
    }
  }

  const configuredDir = process.env.QINGLONG_NOTIFY_DIR;
  const dirs = [configuredDir, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  const findFile = (name, directories) => directories.map((dir) => path.resolve(dir, name))
    .find((file) => {
      try { return fs.statSync(file).isFile(); } catch { return false; }
    });
  const jsFile = findFile('sendNotify.js', [...dirs, __dirname, path.join(__dirname, 'utils')]);
  const pyFile = jsFile ? null : findFile('notify.py', dirs);
  if (!jsFile && !pyFile) return '通知不可用（未找到青龙通知模块）';

  const js = "Promise.resolve().then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3])).catch(() => { process.exitCode = 1; });";
  const py = [
    'import importlib.util, sys',
    "spec = importlib.util.spec_from_file_location('ql_notify', sys.argv[1])",
    'mod = importlib.util.module_from_spec(spec)',
    'spec.loader.exec_module(mod)',
    "send = getattr(mod, 'send', None) or getattr(mod, 'notify', None)",
    'send(sys.argv[2], sys.argv[3])',
  ].join('\n');
  const env = { ...process.env };
  for (const name of [CREDENTIAL_ENV, ...CREDENTIAL_ALIASES]) delete env[name];
  return new Promise((resolve) => {
    execFile(
      jsFile ? process.execPath : 'python3',
      jsFile ? ['-e', js, jsFile, TITLE, body] : ['-c', py, pyFile, TITLE, body],
      { env, timeout: 10000, maxBuffer: 65536 },
      (err) => resolve(err ? failure : '通知已发送')
    );
  });
}

function reasonText(code) {
  const messages = {
    timeout: '请求超时',
    'response-too-large': '响应过大',
    'network-error': '网络请求失败',
    'http-error': '接口返回非成功 HTTP 状态',
    'response-error': '响应读取失败',
    'response-aborted': '响应中断',
    'request-invalid': '请求参数或请求头无效',
    'non-json': '返回内容缺少有效的 JSON 对象',
    'credential-invalid': '凭据失效，请重新获取同一账号的 token 和 devicesn',
    'sign-business': '接口未确认签到状态',
    'query-business': '接口未确认查询成功',
    'invalid-days': '连续签到天数字段缺失或无效',
    'invalid-energy': '能量体总量字段缺失或无效',
  };
  return Object.hasOwn(messages, code) ? messages[code] : '处理失败（详情已隐藏）';
}

async function runAccount(account, appVersion, dryRun) {
  const began = Date.now();
  const results = [];
  const label = safeDisplay(account.label);
  log(`账号 ${account.index} ────────────────${label ? `（${label}）` : ''}`);
  if (!account.valid) log(`❌ 配置错误：账号 ${account.index} ${account.reason}`);
  for (const [stage, task] of TASKS.entries()) {
    const stepStarted = Date.now();
    const heading = `账号 ${account.index} | 子阶段 ${stage + 1}/${TASKS.length}：${task}`;
    log(heading);
    let result;
    if (!account.valid) {
      result = { state: 'skipped', detail: account.reason };
    } else if (!dryRun && stage > 0 && results[0].state === 'failed') {
      result = { state: 'skipped', detail: '签到状态未核验' };
    } else {
      try {
        const request = REQUEST_BUILDERS[stage](account, appVersion);
        for (const [name, value] of Object.entries(request.headers)) validateHeaderValue(name, value);
        if (dryRun) {
          result = { state: 'skipped', detail: '请求构造通过，断网预演未执行请求' };
        } else {
          const response = await httpRequest(request.url, request);
          result = readTaskResult(stage, response, account.index);
        }
      } catch (error) {
        result = { state: 'failed', detail: reasonText(error?.message) };
      }
    }
    results.push(result);
    log(`${heading} | ${OUTCOMES[result.state][0]} ${result.detail} | 耗时 ${Date.now() - stepStarted}ms`);
  }

  const counts = freshCounts();
  for (const { state } of results) counts[state]++;
  log(`账号 ${account.index} 统计：总任务 ${TASKS.length} | ${describeCounts(counts)} | 耗时 ${Date.now() - began}ms`);
  return {
    index: account.index,
    configurationError: !account.valid,
    status: !account.valid || counts.failed ? 'failure' : dryRun ? 'dry-run' : 'success',
    results,
  };
}

function describeCounts(counts) {
  return `成功 ${counts.success} | 已完成 ${counts.already_complete} | 跳过 ${counts.skipped} | 失败 ${counts.failed}`;
}

function summarize(accounts, results, dryRun, fatal) {
  const completed = results.filter((account) => account.status === 'success').length;
  const previews = results.filter((account) => account.status === 'dry-run').length;
  const failed = accounts.length - completed - previews;
  const configErrors = results.filter((account) => account.configurationError).length + (accounts.length ? 0 : 1);
  const exitCode = failed || configErrors || fatal ? 1 : 0;
  const status = configErrors ? 'configuration-error'
    : exitCode ? (completed ? 'partial-failure' : 'failure')
      : (dryRun ? 'dry-run' : 'success');
  const taskDetails = Object.fromEntries(TASKS.map((task, stage) => {
    const counts = freshCounts();
    for (const account of results) counts[account.results[stage].state]++;
    return [task, counts];
  }));
  const sign = taskDetails[TASKS[0]];
  const summary = {
    task: TITLE,
    catalogId: CATALOG_ID,
    mode: dryRun ? 'dry-run' : 'live',
    accounts: accounts.length,
    successfulAccounts: completed,
    failedAccounts: failed,
    dryRunAccounts: previews,
    configurationErrors: configErrors,
    tasks: {
      total: sign.success + sign.already_complete + sign.skipped + sign.failed,
      success: sign.success,
      alreadyComplete: sign.already_complete,
      skipped: sign.skipped,
      failure: sign.failed,
    },
    task_details: taskDetails,
    status,
    exitCode,
  };
  const accountLine = `账号统计：总数 ${summary.accounts} | 成功 ${completed} | 失败 ${failed} | 预演 ${previews} | 配置错误 ${configErrors}`;
  const taskLines = TASKS.map((task, stage) => {
    const details = results.map(({ index, results: steps }) => {
      const { state, detail } = steps[stage];
      return `账号 ${index} ${OUTCOMES[state][1]}：${detail}`;
    });
    return [`${task} | ${describeCounts(taskDetails[task])}`, ...details].join('\n');
  });
  return {
    summary,
    accountLine,
    taskLines,
    body: [accountLine, `状态：${status}`, ...taskLines].join('\n'),
  };
}

async function main() {
  const started = Date.now();
  const dryRun = enabled(process.env[DRY_RUN_ENV]);
  secrets.clear();
  const accounts = parseAccounts(readCredentialRaw(), dryRun);
  const results = [];
  console.log('========================================');
  log(`【${TITLE}】`);
  log(`🚀 开始时间：${nowText()}`);
  log(`运行模式：${dryRun ? 'DRY_RUN（完全断网）' : 'LIVE'}`);
  log(`账号数量：${accounts.length}`);
  console.log('========================================');

  let fatal = false;
  try {
    const configStarted = Date.now();
    log('阶段 1/3：配置和版本检查');
    const validAccounts = accounts.filter((account) => account.valid).length;
    if (!accounts.length) {
      log(`❌ 缺少 ${CREDENTIAL_ENV}（兼容 ${CREDENTIAL_ALIASES.join(' / ')}）的非空账号行`);
    }
    const { version, source } = validAccounts
      ? await resolveAppVersion(dryRun)
      : { version: DEFAULT_APP_VERSION, source: 'no-account' };
    const versionLabel = /^\d+(?:\.\d+){1,3}$/.test(version) && safeDisplay(version, true) ? version : '自定义';
    const versionNotes = {
      override: '使用手动设置',
      'dry-run': '预演未联网查询',
      lookup: '已查询 App Store',
      fallback: '⚠️ 查询失败，使用兼容版本',
      'no-account': '没有有效账号，跳过查询',
    };
    log(`App 版本：${versionLabel}（${versionNotes[source]}）`);
    log(`阶段 1 完成：有效账号 ${validAccounts}/${accounts.length} | 耗时 ${Date.now() - configStarted}ms`);

    const accountsStarted = Date.now();
    log('阶段 2/3：账号签到与查询');
    for (const [i, account] of accounts.entries()) {
      results.push(await runAccount(account, version, dryRun));
      if (!dryRun && account.valid && i < accounts.length - 1) await sleep(ACCOUNT_GAP_MS);
    }
    log(`阶段 2 完成 | 耗时 ${Date.now() - accountsStarted}ms`);
  } catch {
    fatal = true;
    log('❌ 任务执行异常（详情已隐藏）');
    for (const account of accounts.slice(results.length)) {
      results.push({
        index: account.index,
        configurationError: !account.valid,
        status: 'failure',
        results: TASKS.map(() => ({ state: 'skipped', detail: '前置流程异常' })),
      });
    }
  }

  const { summary, accountLine, taskLines, body } = summarize(accounts, results, dryRun, fatal);
  log('阶段 3/3：脱敏总结通知');
  const notifyStarted = Date.now();
  const {text: footer} = await qinglongRandomText({dryRun, timeoutMs: 3000});
  try {
    summary.notification = await sendNotify(body + '\n' + footer, dryRun);
  } catch {
    summary.notification = '通知失败（保留业务退出码）';
  }
  log(`阶段 3 完成：${summary.notification} | 耗时 ${Date.now() - notifyStarted}ms`);

  summary.durationMs = Date.now() - started;
  summary.finishedAt = nowText();
  console.log('----------------------------------------');
  log(accountLine);
  log('子任务统计：');
  for (const line of taskLines) log(line.split('\n')[0]);
  log(`总耗时：${summary.durationMs}ms | 完成时间：${summary.finishedAt} | 通知状态：${summary.notification} | 最终状态：${summary.status} | 退出码：${summary.exitCode}`);
  if (summary.exitCode === 0) {
    log(dryRun
      ? 'GEELY_DRY_RUN_OK：配置及请求构造通过，未验证真实业务'
      : 'GEELY_SUCCESS：所有账号的签到状态和两项查询均已核验');
  }
  console.log('TASK_SUMMARY=' + JSON.stringify(summary));
  console.log(footer);
  process.exitCode = summary.exitCode;
}

if (require.main === module) void main();

module.exports = {
  parseAccounts,
  buildSignHeaders,
  interpretSignIn,
  TITLE,
  CATALOG_ID,
};
