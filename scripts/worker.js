#!/usr/bin/env node
// name: 科研通 AbleSci 每日签到
// cron: 9 8 * * *
// qinglong-notification-tasks: 邮箱登录, 签到前查询, 每日签到, 签到后查询
/**
 * 科研通 AbleSci 每日签到 · 青龙独立维护版
 *
 * 上游：youkq95/ablesci · worker.js
 * 仓库：https://github.com/youkq95/ablesci
 * 分支：main · 提交：c580f5092b31b97093d6fe70f40de4f5588068be
 * 授权：MIT（Copyright (c) 2023 Kaiqiang）
 *
 * 合并来源：daitcl/ablesciSign · ablesci.py · 36e886cea27015819bea32f9a1faef8d90eb751b
 * 作者：daitcl（原脚本创建于 2025 年 8 月 8 日） · 授权：MIT
 * 登录页优先读取 csrf-token 元素，兼容 _csrf 表单字段。
 * 邮箱密码账号沿用 07:40 和 21:40 时，可将本任务命令加 --cookie-only，
 * 再为同一脚本添加 40 7,21 * * * 的定时任务，命令加 --password-only。
 * 未传参数时，两类配置在同一次运行中依次处理。
 *
 * ABLESCI_COOKIE（必填）：每行一个账号的完整 Cookie 字符串。不用 & 或 @ 分隔账号。
 * 获取：浏览器登录 https://www.ablesci.com → F12 网络面板 → 复制本站请求头 Cookie
 * （通常含 _identity-frontend 等会话字段；填写完整 Cookie，勿只截取部分）。
 * COOKIE（可选兼容）：上游 Cloudflare Worker 变量名；当 ABLESCI_COOKIE 为空时作为兼容输入。
 * ABLESCI_ACCOUNTS（可选替代）：使用本人科研通邮箱和密码，每行一组，
 * 以第一个冒号或竖线分隔；其后的密码原样保留。可以同时配置两类账号。
 * ABLESCI_LOAD_DOTENV=1：在未设置 ABLESCI_ACCOUNTS 时读取脚本目录下的 .env 账号配置。
 * ABLESCI_USER_AGENT（可选）：全局 UA；留空用默认浏览器 UA。
 * ABLESCI_DRY_RUN=1：完全断网预演，只校验参数并模拟流程与通知摘要（不投递）。
 * ABLESCI_TIMEOUT_MS：请求超时毫秒，默认 15000（1000–60000）。
 * QINGLONG_NOTIFY / QINGLONG_NOTIFY_SCRIPTS / QINGLONG_NOTIFY_DIR：青龙通知策略。
 *
 * MIT License
 * Copyright (c) 2023 Kaiqiang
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
const https = require('node:https');
const fs = require('node:fs');
const path = require('node:path');
const { URL } = require('node:url');
const { execFile } = require('node:child_process');

const TITLE = '科研通 AbleSci 每日签到';
const CATALOG_ID = 'ac5bf2222e757d4e';
const CREDENTIAL_ENV = 'ABLESCI_COOKIE';
const LEGACY_CREDENTIAL_ENV = 'COOKIE';
const PASSWORD_ENV = 'ABLESCI_ACCOUNTS';
const DRY_RUN_ENV = 'ABLESCI_DRY_RUN';
const SIGN_URL = 'https://www.ablesci.com/user/sign';
const REFERER = 'https://www.ablesci.com/';
const LOGIN_URL = new URL('/site/login', REFERER).href;
const ORIGIN = new URL(REFERER).origin;
const DEFAULT_UA =
  'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.0.0 Safari/537.36';
const DEFAULT_TIMEOUT_MS = 15000;
const MAX_RESPONSE_BYTES = 256 * 1024;
const TASKS = ['邮箱登录', '签到前查询', '每日签到', '签到后查询'];
const [LOGIN, BEFORE_SIGN, SIGN, AFTER_SIGN] = TASKS;
const ICONS = { success: '✅', already_complete: '☑️', skipped: '⏭️', failed: '❌' };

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
  if (typeof value === 'string' && value) secrets.add(value);
}

function redact(value, hidePhone = true) {
  let text = String(value == null ? '' : value).replace(
    /[\r\n\u0000-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/g,
    ' '
  );
  for (const secret of [...secrets].sort((a, b) => b.length - a.length)) {
    if (text === secret || (secret.length >= 4 && text.includes(secret))) {
      text = text.split(secret).join('[已隐藏]');
    }
  }
  text = text.replace(/(Cookie|Authorization)=([^;\s]+)/gi, '$1=[已隐藏]');
  text = text.replace(/\bBearer\s+[A-Za-z0-9._~+/=-]+/gi, 'Bearer [已隐藏]');
  text = text.replace(/_identity-frontend=[^;\s]*/gi, '_identity-frontend=[已隐藏]');
  if (hidePhone) text = text.replace(/\+?\d[\d ()-]{8,}\d/g, '[号码已隐藏]');
  return text;
}

function safeIdentity(value, kind) {
  const redacted = redact(value, kind !== 'uid');
  if (!value || /[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069]/.test(value) ||
      redacted !== value || /\S+@\S+\.\S+/.test(value) ||
      /\b(?:cookie|token|session|device[_ -]?id|authorization|_csrf)\s*[:=]/i.test(value)) {
    return '';
  }
  return value;
}

function sanitizeDisplayText(value, fallback = '') {
  const text = String(value == null ? '' : value)
    .replace(/\s+/g, ' ')
    .trim();
  if (!text) return fallback;
  return text.length > 160 ? `${text.slice(0, 157)}...` : text;
}

function timeoutMs() {
  const value = Number.parseInt(process.env.ABLESCI_TIMEOUT_MS || '', 10);
  return Number.isFinite(value) && value >= 1000 && value <= 60000 ? value : DEFAULT_TIMEOUT_MS;
}

function userAgent() {
  const raw = String(process.env.ABLESCI_USER_AGENT || '').trim();
  return raw || DEFAULT_UA;
}

function notificationSelected() {
  if (disabled(process.env.QINGLONG_NOTIFY)) return false;
  if (enabled(process.env.QINGLONG_NOTIFY)) return true;
  if (process.env.QINGLONG_NOTIFY_SCRIPTS === undefined) return true;
  const raw = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (String(raw).trim() === '') return false;
  const selectors = String(raw).split(/[,;\s]+/).filter(Boolean);
  if (selectors.includes('*')) return true;
  const filename = path.basename(process.argv[1] || 'candidate.js');
  const names = [
    CATALOG_ID,
    'scripts/worker.js',
    'worker.js',
    'scripts/ablesci_checkin.js',
    'ablesci_checkin.js',
    'ablesci',
    filename,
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

function cookieLooksValid(cookie) {
  if (!cookie || /[\x00-\x1f\x7f]/.test(cookie)) return false;
  if (cookie.length < 8 || cookie.length > 16384) return false;
  return /(?:^|;\s*)[^=;\s]+=\S/.test(cookie);
}

function credentialRaw() {
  const primary = String(process.env[CREDENTIAL_ENV] || '');
  if (primary.trim()) return primary;
  return String(process.env[LEGACY_CREDENTIAL_ENV] || '');
}

function parseAccounts(raw) {
  const lines = String(raw || '')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
  return lines.map((line, index) => {
    const valid = cookieLooksValid(line);
    rememberCookie(line);
    return {
      index: index + 1,
      cookie: line,
      valid,
    };
  });
}

function rememberCookie(header) {
  remember(header);
  for (const field of header.split(';')) {
    const equals = field.indexOf('=');
    if (equals >= 0) remember(field.slice(equals + 1).trim());
  }
}

function passwordAccounts(raw) {
  return String(raw).split(/\r?\n/).flatMap((line) => {
    if (!line.trim() || line.trimStart().startsWith('#')) return [];
    const split = line.search(/[:|]/);
    const email = split < 0 ? '' : line.slice(0, split).trim();
    const password = split < 0 ? '' : line.slice(split + 1);
    remember(email);
    remember(password);
    const valid = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/.test(email) &&
      Boolean(password.trim()) && !/[\x00-\x1f\x7f]/.test(password);
    return [{ email, password, valid }];
  });
}

function passwordRaw() {
  if (process.env[PASSWORD_ENV] !== undefined) return process.env[PASSWORD_ENV];
  if (!enabled(process.env.ABLESCI_LOAD_DOTENV)) return '';
  const file = path.join(__dirname, '.env');
  if (!fs.existsSync(file)) return '';
  const keyed = [];
  const bare = [];
  for (const line of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    if (!line.trim() || line.trimStart().startsWith('#')) continue;
    const setting = /^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$/.exec(line);
    if (setting) {
      if (setting[1] === PASSWORD_ENV) keyed.push(setting[2]);
    } else if (/^\s*[^\s:|]+@[^\s:|]+[:|]/.test(line)) {
      bare.push(line);
    }
  }
  return (keyed.length ? keyed : bare).join('\n');
}

function httpRequest(urlString, {
  method = 'GET', headers = {}, body, maxBytes = MAX_RESPONSE_BYTES,
} = {}) {
  return new Promise((resolve, reject) => {
    const url = new URL(urlString);
    if (url.origin !== ORIGIN || url.username || url.password) {
      reject(new Error('invalid-url'));
      return;
    }
    const fail = (code) => {
      clearTimeout(timer);
      reject(new Error(code));
    };
    const req = https.request(url, { method, headers }, (res) => {
      const parts = [];
      let size = 0;
      res.on('data', (chunk) => {
        size += chunk.length;
        if (size > maxBytes) {
          fail('response-too-large');
          req.destroy();
          return;
        }
        parts.push(chunk);
      });
      res.on('error', () => fail('response-error'));
      res.on('aborted', () => fail('response-aborted'));
      res.on('end', () => {
        clearTimeout(timer);
        resolve({
          statusCode: res.statusCode || 0,
          headers: res.headers,
          text: Buffer.concat(parts).toString('utf8'),
        });
      });
    });
    const timer = setTimeout(() => {
      fail('timeout');
      req.destroy();
    }, timeoutMs());
    req.on('error', () => fail('network-error'));
    req.end(body);
  });
}

function looksLikeLoginHtml(text) {
  const sample = String(text || '').slice(0, 4000).toLowerCase();
  if (!sample) return false;
  if (!sample.includes('<html') && !sample.includes('<!doctype') && !sample.includes('<form')) {
    return false;
  }
  return (
    sample.includes('/site/login') ||
    sample.includes('name="password"') ||
    sample.includes("name='password'") ||
    (sample.includes('登录') &&
      (sample.includes('password') || sample.includes('passwd') || sample.includes('用户名')))
  );
}

function isLoginMessage(text) {
  const msg = String(text || '');
  return (
    /请先登录|需要登录|未登录|登录已失效|登录失效|登录超时|请重新登录|未登录或登录已过期/.test(
      msg
    ) || /not\s*logged\s*in|please\s*login|login\s*required|unauthorized/i.test(msg)
  );
}

function isAlreadyCheckedMessage(text) {
  const msg = String(text || '');
  if (!msg) return false;
  if (/您今天已于.+签到/.test(msg)) return true;
  if (/今日已签到|今天已签到|已经签到|已签到过|重复签到|already\s*checked|already\s*signed/i.test(msg)) {
    return true;
  }
  return false;
}

function optionalMetric(data, key) {
  if (!data || typeof data !== 'object' || Array.isArray(data)) return null;
  if (!Object.prototype.hasOwnProperty.call(data, key)) return null;
  const value = data[key];
  if (value == null || value === '') return null;
  if (typeof value === 'number' && Number.isFinite(value)) return String(value);
  if (typeof value === 'string') {
    const text = value.trim();
    return /^-?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?$/.test(text) ? text : null;
  }
  return null;
}

function pickIdentity(payload) {
  const bags = [];
  if (payload && typeof payload === 'object') {
    bags.push(payload);
    if (payload.data && typeof payload.data === 'object') bags.push(payload.data);
    if (payload.user && typeof payload.user === 'object') bags.push(payload.user);
    if (payload.data?.user && typeof payload.data.user === 'object') bags.push(payload.data.user);
  }
  for (const bag of bags) {
    for (const key of ['nickname', 'username', 'name', 'displayName', 'display_name', 'uid', 'public_uid', 'publicUid']) {
      if (typeof bag[key] === 'string' || Number.isFinite(bag[key])) {
        const identity = String(bag[key]);
        const identityKind = /uid$/i.test(key) ? 'uid' : 'name';
        if (identity.trim() && safeIdentity(identity, identityKind)) return { identity, identityKind };
      }
    }
  }
  return {};
}

function signMetrics(payload) {
  const parts = [];
  const data = payload && payload.data;
  const signpoint = optionalMetric(data, 'signpoint');
  const points = optionalMetric(data, 'points');
  const signcount = optionalMetric(data, 'signcount');
  const signDays = signcount != null ? signcount : optionalMetric(data, 'sign_days');
  if (signpoint != null) parts.push(`本次积分+${signpoint}`);
  if (points != null) parts.push(`当前积分${points}`);
  if (signDays != null) parts.push(`连续${signDays}天`);
  return parts;
}

function classifySignResponse(response) {
  const status = Number(response && response.statusCode);
  const rawText = String((response && response.text) || '');

  if (status === 401 || status === 403) {
    return {
      ok: false,
      state: 'failure',
      message: `登录状态已失效（HTTP ${status}），请重新获取 Cookie`,
    };
  }
  if (!Number.isFinite(status) || status <= 0) {
    return { ok: false, state: 'failure', message: '请求失败（无有效 HTTP 状态）' };
  }
  if (status === 429) {
    return { ok: false, state: 'failure', message: '请求过于频繁（HTTP 429）' };
  }
  if (status >= 500) {
    return { ok: false, state: 'failure', message: `科研通服务暂时异常（HTTP ${status}）` };
  }
  if (status >= 400 && status < 500) {
    return { ok: false, state: 'failure', message: `请求被拒绝（HTTP ${status}）` };
  }
  if (status < 200 || status >= 300) {
    return { ok: false, state: 'failure', message: `请求失败（HTTP ${status}）` };
  }

  if (looksLikeLoginHtml(rawText) || isLoginMessage(rawText)) {
    return {
      ok: false,
      state: 'failure',
      message: '登录状态已失效，请重新获取 Cookie',
    };
  }

  let payload = null;
  try {
    payload = JSON.parse(rawText);
  } catch {
    payload = null;
  }
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
    return {
      ok: false,
      state: 'failure',
      message: '签到接口返回了无法识别的非 JSON 响应',
    };
  }

  const msg = sanitizeDisplayText(payload.msg || payload.message || '');
  const identity = pickIdentity(payload);

  if (isLoginMessage(msg)) {
    return {
      ok: false,
      state: 'failure',
      message: '登录状态已失效，请重新获取 Cookie',
      ...identity,
    };
  }
  if (isAlreadyCheckedMessage(msg)) {
    const time = /您今天已于\s*((?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?)\s*签到/.exec(msg)?.[1];
    return {
      ok: true,
      state: 'alreadyComplete',
      message: [time ? '今日已于 ' + time + ' 签到' : '今日已签到', ...signMetrics(payload)].join('；'),
      ...identity,
    };
  }
  if (payload.code === 0 || payload.code === '0') {
    return {
      ok: true,
      state: 'success',
      message: ['签到成功', ...signMetrics(payload)].join('；'),
      ...identity,
    };
  }
  return {
    ok: false,
    state: 'failure',
    message: msg ? '科研通拒绝了签到请求' : '签到接口返回了无法识别的业务响应',
    ...identity,
  };
}

function requestHeaders(referer) {
  return {
    Accept: 'application/json, text/javascript, */*; q=0.01',
    'Accept-Language': 'zh-CN,zh;q=0.9',
    DNT: '1',
    Referer: referer,
    'User-Agent': userAgent(),
    'X-Requested-With': 'XMLHttpRequest',
  };
}

async function signAccount(account, session) {
  const headers = requestHeaders(REFERER);
  const response = session
    ? await session(SIGN_URL, { headers })
    : await httpRequest(SIGN_URL, { headers: { ...headers, Cookie: account.cookie } });
  return classifySignResponse(response);
}

function makeSession() {
  const cookies = new Map();
  return async (url, options = {}) => {
    const pathname = new URL(url).pathname;
    const headers = { ...options.headers };
    const fields = [...cookies.values()]
      .filter(({ scope, expires }) => expires > Date.now() &&
        (pathname === scope || pathname.startsWith(scope.endsWith('/') ? scope : scope + '/')))
      .sort((a, b) => b.scope.length - a.scope.length)
      .map(({ field }) => field);
    if (fields.length) headers.Cookie = fields.join('; ');
    const response = await httpRequest(url, { ...options, headers });
    for (const raw of response.headers['set-cookie'] || []) {
      const [field, ...attributes] = raw.split(';');
      const name = /^([^=\s]+)=/.exec(field)?.[1];
      if (!name || /[\x00-\x1f\x7f]/.test(field)) continue;
      const flags = Object.fromEntries(attributes.map((attribute) => {
        const [key, ...value] = attribute.trim().split('=');
        return [key.toLowerCase(), value.join('=')];
      }));
      const rawDomain = flags.domain?.replace(/^\./, '').toLowerCase();
      const hostname = new URL(url).hostname;
      if (rawDomain && hostname !== rawDomain && !hostname.endsWith('.' + rawDomain)) continue;
      const scope = flags.path?.startsWith('/') ? flags.path :
        pathname.slice(0, pathname.lastIndexOf('/')) || '/';
      const deadline = /^-?\d+$/.test(flags['max-age'] || '')
        ? Date.now() + Number(flags['max-age']) * 1000 : Date.parse(flags.expires);
      const expires = Number.isNaN(deadline) ? Infinity : deadline;
      const key = name + ' ' + scope;
      rememberCookie(field);
      if (expires <= Date.now()) cookies.delete(key);
      else cookies.set(key, { field, scope, expires });
    }
    return response;
  };
}

function decodeHtml(text) {
  const named = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: '\u00a0' };
  return text.replace(/&(#x[\da-f]+|#\d+|[a-z]+);/gi, (entity, name) => {
    if (Object.prototype.hasOwnProperty.call(named, name)) return named[name];
    if (!name.startsWith('#')) return entity;
    const hex = name[1].toLowerCase() === 'x';
    const code = Number.parseInt(name.slice(hex ? 2 : 1), hex ? 16 : 10);
    return code > 0 && code <= 0x10ffff && !(code >= 0xd800 && code <= 0xdfff)
      ? String.fromCodePoint(code) : '\ufffd';
  });
}

function attributes(raw) {
  const result = Object.create(null);
  for (const match of raw.matchAll(/([^\s"'=<>/]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/g)) {
    result[match[1].toLowerCase()] = decodeHtml(match[2] ?? match[3] ?? match[4] ?? '');
  }
  return result;
}

function htmlMarkup(html) {
  return html.replace(/<!--[\s\S]*?-->|<(script|style)\b[^>]*>[\s\S]*?<\/\1\s*>/gi, '');
}

function csrfToken(html) {
  let fallback = '';
  const markup = htmlMarkup(html);
  for (const [, tag, raw] of markup.matchAll(/<(meta|input)\b((?:"[^"]*"|'[^']*'|[^'">])*)>/gi)) {
    const attrs = attributes(raw);
    if (tag.toLowerCase() === 'meta' && attrs.name === 'csrf-token' && attrs.content?.trim()) {
      return attrs.content.trim();
    }
    if (tag.toLowerCase() === 'input' && attrs.name === '_csrf' && attrs.value) fallback ||= attrs.value;
  }
  return fallback;
}

function profileFields(html) {
  const markup = htmlMarkup(html);
  const fields = {};
  const profileTags = /<([a-z][a-z\d-]*)\b((?:"[^"]*"|'[^']*'|[^'">])*)>/gi;
  for (const match of markup.matchAll(profileTags)) {
    const [, tag, raw] = match;
    if (!/\b(?:id|class)\s*=/i.test(raw)) continue;
    const attrs = attributes(raw);
    const classes = attrs.class?.split(/\s+/) || [];
    let key;
    if (attrs.id === 'user-point-now') key = 'points';
    else if (attrs.id === 'sign-count') key = 'sign_days';
    else if (classes.includes('mobile-hide') && classes.includes('able-head-user-vip-username')) key = 'identity';
    if (!key || fields[key]) continue;
    const endTag = new RegExp('</' + tag + '\\s*>', 'gi');
    endTag.lastIndex = match.index + match[0].length;
    const end = endTag.exec(markup);
    if (end) {
      const inner = markup.slice(match.index + match[0].length, end.index);
      fields[key] = decodeHtml(inner.replace(/<[^>]*>/g, '')).trim();
    }
  }
  return fields;
}

function challengeRequired(html) {
  return /<iframe\b[^>]*(?:captcha|验证码)[^>]*>/i.test(htmlMarkup(html));
}

async function loginAccount(account, session) {
  const headers = requestHeaders(LOGIN_URL);
  const page = await session(LOGIN_URL, { headers });
  if (page.statusCode !== 200) throw new Error('login-page');
  if (challengeRequired(page.text)) throw new Error('manual-verification');
  const token = csrfToken(page.text);
  if (!token) throw new Error('missing-csrf');
  remember(token);
  const body = new URLSearchParams({
    _csrf: token, email: account.email, password: account.password, remember: 'off',
  }).toString();
  let response = await session(LOGIN_URL, {
    method: 'POST',
    headers: { ...headers,
      'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
      'Content-Length': Buffer.byteLength(body),
    },
    body,
  });
  if ([301, 302, 303].includes(response.statusCode) && response.headers.location) {
    const destination = new URL(response.headers.location, LOGIN_URL);
    if (destination.pathname === '/site/confirm-login') throw new Error('manual-verification');
    if (destination.origin !== ORIGIN || destination.pathname !== '/') throw new Error('login-rejected');
    response = await session(destination.href, { headers });
  }
  if (response.statusCode !== 200) throw new Error('login-rejected');
  if (challengeRequired(response.text)) throw new Error('manual-verification');
  let result;
  try {
    result = JSON.parse(response.text);
  } catch {
    if (/(?:href|action)\s*=\s*["'](?:https:\/\/www\.ablesci\.com)?\/site\/logout\b/i.test(htmlMarkup(response.text))) {
      return { message: '已确认邮箱登录' };
    }
    throw new Error('login-rejected');
  }
  if (/验证码|二次确认|确认登录/.test(String(result?.msg || result?.message || ''))) {
    throw new Error('manual-verification');
  }
  if (result?.code !== 0 && result?.code !== '0') throw new Error('login-rejected');
  return { message: '已确认邮箱登录' };
}

async function queryProfile(session) {
  const response = await session(REFERER, { headers: requestHeaders(REFERER), maxBytes: 2 * 1024 * 1024 });
  if (response.statusCode !== 200) throw new Error('profile-http');
  const fields = profileFields(response.text);
  const points = optionalMetric(fields, 'points');
  const signDays = optionalMetric(fields, 'sign_days');
  const identity = safeIdentity(fields.identity);
  if (points == null && signDays == null && !identity) throw new Error('profile-missing');
  const results = [];
  if (points != null) results.push('当前积分 ' + points);
  if (signDays != null) results.push('连续签到 ' + signDays + ' 天');
  return { identity, message: results.join('，') || '已查询用户信息' };
}

async function sendNotify(body, dryRun) {
  if (!notificationSelected()) return '已关闭';
  if (dryRun) return '通知预演已跳过真实投递（断网）';

  const api = typeof QLAPI !== 'undefined' ? QLAPI : globalThis.QLAPI;
  if (typeof api?.systemNotify === 'function') {
    let timer;
    try {
      const outcome = await Promise.race([
        api.systemNotify({ title: TITLE, content: body }),
        new Promise((_, reject) => { timer = setTimeout(reject, 10000); }),
      ]);
      return outcome === false ? '通知失败（保留业务退出码）' : '通知已发送';
    } catch {
      return '通知失败（保留业务退出码）';
    } finally {
      clearTimeout(timer);
    }
  }

  const jsCandidates = [
    process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'),
    '/ql/data/scripts/sendNotify.js',
    '/ql/scripts/sendNotify.js',
  ].filter(Boolean);
  const jsFile = jsCandidates.find((file) => fs.existsSync(file));
  if (jsFile) {
    const code = `
      Promise.resolve()
        .then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3]))
        .catch(() => { process.exitCode = 1; });
    `;
    const env = { ...process.env };
    delete env[CREDENTIAL_ENV];
    delete env[LEGACY_CREDENTIAL_ENV];
    delete env[PASSWORD_ENV];
    return new Promise((resolve) => {
      execFile(
        process.execPath,
        ['-e', code, jsFile, TITLE, body],
        { env, timeout: 10000, maxBuffer: 65536 },
        (err) => resolve(err ? '通知失败（保留业务退出码）' : '通知已发送')
      );
    });
  }

  const pyCandidates = [
    process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR, 'notify.py'),
    '/ql/data/scripts/notify.py',
    '/ql/scripts/notify.py',
  ].filter(Boolean);
  const pyFile = pyCandidates.find((file) => fs.existsSync(file));
  if (pyFile) {
    const env = { ...process.env };
    delete env[CREDENTIAL_ENV];
    delete env[LEGACY_CREDENTIAL_ENV];
    delete env[PASSWORD_ENV];
    const script = `
import importlib.util, sys
spec = importlib.util.spec_from_file_location('ql_notify', sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
send = getattr(mod, 'send', None) or getattr(mod, 'notify', None)
if callable(send):
    send(sys.argv[2], sys.argv[3])
else:
    sys.exit(1)
`;
    return new Promise((resolve) => {
      execFile(
        'python3',
        ['-c', script, pyFile, TITLE, body],
        { env, timeout: 10000, maxBuffer: 65536 },
        (err) => resolve(err ? '通知失败（保留业务退出码）' : '通知已发送')
      );
    });
  }
  return '通知不可用（未找到青龙 notify）';
}

const FAILURE_TEXT = {
  timeout: '请求超时',
  'response-too-large': '响应过大',
  'network-error': '网络请求失败',
  'response-error': '响应读取失败',
  'response-aborted': '响应中断',
  'invalid-url': '地址无效',
  'login-page': '无法读取登录页',
  'missing-csrf': '登录页未返回所需令牌',
  'login-rejected': '科研通未确认登录，请检查邮箱和密码',
  'manual-verification': '科研通要求手动验证，请在浏览器完成验证后使用 Cookie',
  'profile-http': '无法读取科研通首页',
  'profile-missing': '首页未返回可验证的用户信息',
};

function emptyCounts() {
  return { success: 0, already_complete: 0, skipped: 0, failed: 0 };
}

function statistics(counts) {
  return `成功 ${counts.success} | 已完成 ${counts.already_complete} | 跳过 ${counts.skipped} | 失败 ${counts.failed}`;
}

async function runStage(index, task, action) {
  const began = Date.now();
  log(`账号 ${index} | 阶段 ${TASKS.indexOf(task) + 2}/6：${task}`);
  let result;
  try {
    result = { state: 'success', ...await action() };
  } catch (error) {
    const code = error?.message;
    result = {
      state: 'failed',
      message: Object.prototype.hasOwnProperty.call(FAILURE_TEXT, code) ? FAILURE_TEXT[code] : '操作未确认完成',
    };
  }
  const identity = safeIdentity(result.identity, result.identityKind);
  if (identity) log(`账号 ${index} | 官方身份：${identity}`);
  log(`账号 ${index} | ${ICONS[result.state]} ${result.message} | 耗时 ${Date.now() - began}ms`);
  return { task, state: result.state, message: result.message };
}

function skip(message) {
  return { state: 'skipped', message };
}

async function runAccount(account, index, dryRun) {
  const started = Date.now();
  const tasks = account.kind === 'password' ? TASKS : [SIGN];
  const results = [];
  const session = !dryRun && account.valid && account.kind === 'password' ? makeSession() : undefined;
  const counts = emptyCounts();
  if (dryRun && account.valid) {
    log(`⏭️ DRY_RUN_OK：账号 ${index} ${account.kind === 'password' ? '邮箱密码' : 'Cookie'} 格式通过，未请求网络，未验证真实业务`);
  }
  for (const task of tasks) {
    const result = await runStage(index, task, async () => {
      if (!account.valid) {
        if (results.length) return skip('凭据格式未通过，跳过后续步骤');
        return {
          state: 'failed',
          message: account.kind === 'password' ? '需要每行一组邮箱与密码' : '需要完整 Cookie 请求头',
        };
      }
      if (dryRun) return skip('断网预演，跳过实际操作');
      if (task === LOGIN) return loginAccount(account, session);
      if (session && results[0]?.state === 'failed') {
        return skip('邮箱登录未获确认');
      }
      if (task === BEFORE_SIGN) return queryProfile(session);
      if (task === AFTER_SIGN) {
        if (results[results.length - 1].state === 'failed') return skip('签到未获确认');
        await new Promise((resolve) => setTimeout(resolve, 2000));
        return queryProfile(session);
      }
      const sign = await signAccount(account, session);
      return { ...sign, state: { success: 'success', alreadyComplete: 'already_complete', failure: 'failed' }[sign.state] };
    });
    results.push(result);
    counts[result.state]++;
  }
  log(`账号 ${index} 统计：总任务 ${results.length} | ${statistics(counts)} | 耗时 ${Date.now() - started}ms`);
  return { index, invalid: !account.valid, results, counts };
}

function accountConfiguration(args) {
  if (args.length > 1 || (args.length && !['--cookie-only', '--password-only'].includes(args[0]))) {
    return { accounts: [], errors: ['任务参数无效，支持 --cookie-only 或 --password-only'] };
  }
  const accounts = [];
  const errors = [];
  if (args[0] !== '--password-only') {
    accounts.push(...parseAccounts(credentialRaw()).map((account) => ({ ...account, kind: 'cookie' })));
  }
  if (args[0] !== '--cookie-only') {
    try {
      accounts.push(...passwordAccounts(passwordRaw()).map((account) => ({ ...account, kind: 'password' })));
    } catch {
      errors.push('无法读取脚本目录的账号配置文件');
    }
  }
  if (!accounts.length && !errors.length) {
    errors.push(`缺少账号，请按任务类型设置 ${CREDENTIAL_ENV}（或 ${LEGACY_CREDENTIAL_ENV}）或 ${PASSWORD_ENV}`);
  }
  return { accounts, errors };
}

async function main() {
  const started = Date.now();
  const dryRun = enabled(process.env[DRY_RUN_ENV]);
  const configStarted = Date.now();
  const { accounts, errors } = accountConfiguration(process.argv.slice(2));

  console.log('========================================');
  console.log(`【${TITLE}】`);
  console.log(`开始时间：${nowText()}`);
  console.log(`运行模式：${dryRun ? 'DRY_RUN（完全断网）' : 'LIVE'}`);
  console.log(`账号数量：${accounts.length}`);
  console.log('========================================');
  log('阶段 1/6：配置检查');
  for (const error of errors) log('❌ 配置错误：' + error);
  log(`阶段 1 完成：${accounts.filter((account) => account.valid).length} 个账号凭据格式通过 | 耗时 ${Date.now() - configStarted}ms`);

  const taskDetails = Object.fromEntries(TASKS.map((task) => [task, emptyCounts()]));
  const outcomes = [];
  for (const account of accounts) {
    const outcome = await runAccount(account, outcomes.length + 1, dryRun);
    outcomes.push(outcome);
    for (const { task, state } of outcome.results) taskDetails[task][state]++;
  }
  const totals = emptyCounts();
  for (const counts of Object.values(taskDetails)) {
    for (const state of Object.keys(totals)) totals[state] += counts[state];
  }
  const failedAccounts = outcomes.filter((outcome) => outcome.counts.failed > 0).length;
  const skippedAccounts = outcomes.filter((outcome) => outcome.counts.skipped === outcome.results.length).length;
  const successfulAccounts = accounts.length - failedAccounts - skippedAccounts;
  const configurationError = errors.length > 0 || (accounts.length > 0 && outcomes.every((outcome) => outcome.invalid));
  const status = configurationError ? 'configuration-error' :
    failedAccounts ? (failedAccounts < accounts.length ? 'partial-failure' : 'failure') :
      dryRun ? 'dry-run' : 'success';

  const body = [
    `账号总数：${accounts.length} | 成功 ${successfulAccounts} | 跳过 ${skippedAccounts} | 失败 ${failedAccounts}`,
    `状态：${status}`,
    ...TASKS.map((task) => `${task}：${statistics(taskDetails[task])}`),
    ...errors,
    ...outcomes.map(({ index, results }) => `账号 ${index}：${results
      .map(({ task, state, message }) => `${task} ${ICONS[state]} ${message}`).join('，')}`),
  ].join('\n');

  log('阶段 6/6：脱敏总结通知');
  const notifyStarted = Date.now();
  let notification;
  try {
    notification = await sendNotify(body, dryRun);
  } catch {
    notification = '通知失败（保留业务退出码）';
  }
  log(`阶段 6 完成：${notification} | 耗时 ${Date.now() - notifyStarted}ms`);

  const tasks = {
    total: Object.values(totals).reduce((total, count) => total + count, 0),
    success: totals.success, alreadyComplete: totals.already_complete,
    skipped: totals.skipped, failure: totals.failed,
  };
  const durationMs = Date.now() - started;
  const finishedAt = nowText();
  console.log('----------------------------------------');
  for (const line of body.split('\n')) log(line);
  log(`子任务统计：总数 ${tasks.total} | ${statistics(totals)}`);
  log(`总耗时：${durationMs}ms | 完成时间：${finishedAt} | 通知状态：${notification} | 最终状态：${status}`);
  const summary = {
    task: TITLE, catalogId: CATALOG_ID, mode: dryRun ? 'dry-run' : 'live', accounts: accounts.length,
    successfulAccounts, failedAccounts, skippedAccounts, tasks, task_details: taskDetails, status,
    notification, durationMs, finishedAt,
  };
  console.log('TASK_SUMMARY=' + JSON.stringify(summary));
  process.exitCode = configurationError || failedAccounts ? 1 : 0;
}

if (require.main === module) {
  main().catch(() => {
    process.exitCode = 1;
    console.error('任务执行异常（已脱敏）');
  });
}

module.exports = {
  parseAccounts,
  cookieLooksValid,
  classifySignResponse,
  redact,
};
