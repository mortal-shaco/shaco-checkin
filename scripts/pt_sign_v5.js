// name: PT 多站签到
// cron: 46 2 * * *
// 保留青龙上架时间每日 02:46。
// 来源：Flyingpen/PT-sign，PT-sign-V5.js，提交 5c6cf9d38020c327f9a30c3977eb7765e4d2c5c2。
// 许可：MIT。上游原说明保留于下方；维护版参数与安全行为以契约为准。
/*
MIT License
Copyright: 原作者 Flyingpen/PT-sign 及其贡献者（保留原作者归属）
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:
The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.
THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
/**
 * 面向蝴蝶、CARPT 和 AFUN 的每日签到，按站配置本人在网站正常登录后的 Cookie。
 * PT_SITES、PT_SITE_<SITE>_CK、PT_SITE_<SITE>_URL 保留原配置和账号换行语义。
 * PT_PROXY 可选本人网络代理，PT_EXTRA_HEADERS 可配常规兼容头；PT_DRY_RUN 完全断网。
 * PT_TIMEOUT 设置请求超时，PT_RETRY 仅用于首次查询阶段的暂时失败。签到提交至多一次。
 * PT_SAFELINE 为旧兼容变量。遇验证、风控或限流时结束该账号，按网站要求处理后再运行。
 * PT_WEBHOOK_URL / PT_WEBHOOK_TYPE 可选，和青龙通知均服从原通知开关。
 */

'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// 每个站点的 Cookie 改为一行一个账号，不按 &、@ 等符号切分。
// PT_SITES 默认 hdkyl,carpt,afun；只运行部分站点时显式设置此变量。
// PT_DRY_RUN=1 时完全断网，通知仅模拟；PT_DEBUG 不再输出 HTML 或凭据。
// Webhook 现在可选；所有实际运行均尝试青龙通知。代理和额外头不写入日志。
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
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
const started = Date.now();
const DRY = /^(1|true|yes|on)$/i.test(process.env.PT_DRY_RUN || '');
const DEBUG = /^(1|true|yes|on)$/i.test(process.env.PT_DEBUG || '');
const DEFAULT_USER_AGENT = 'Qinglong-PT-Attendance/1.0';
const sites = {
  hdkyl: { url: 'https://www.hdkyl.in/attendance.php', cookie: process.env.PT_SITE_HDKYL_CK, override: process.env.PT_SITE_HDKYL_URL, currency: '魔力值' },
  carpt: { url: 'https://carpt.net/attendance.php', cookie: process.env.PT_SITE_CARPT_CK, override: process.env.PT_SITE_CARPT_URL, currency: '魔力值' },
  afun: { url: 'https://www.ptlover.cc/attendance.php', cookie: process.env.PT_SITE_AFUN_CK, override: process.env.PT_SITE_AFUN_URL, currency: '喵饼' }
};
const secretValues = [];
for (const site of Object.values(sites)) {
  for (const line of (site.cookie || '').split(/\r?\n/)) {
    if (line.trim()) secretValues.push(line.trim());
    for (const pair of line.split(';')) {
      const i = pair.indexOf('=');
      if (i >= 0 && pair.slice(i + 1).trim()) secretValues.push(pair.slice(i + 1).trim());
    }
  }
}
for (const name of ['PT_WEBHOOK_URL', 'PT_PROXY', 'PT_EXTRA_HEADERS']) {
  if (process.env[name]) secretValues.push(process.env[name]);
}
function clean(value) {
  let text = String(value).replace(/[\r\n\x00-\x1f\x7f]/g, ' ');
  for (const secret of secretValues.sort((a,b) => b.length-a.length)) text = text.split(secret).join('[已脱敏]');
  return text.replace(/\b1[3-9]\d{9}\b/g, '[手机号已隐藏]');
}
function clock() { return new Date().toLocaleTimeString('zh-CN', { hour12: false }); }
function log(message) { console.log(`[${clock()}] ${clean(message)}`); }
function debug(message) { if (DEBUG) log(`调试：${message}`); }
function fail(message, noRetry = false) { const e = new Error(message); e.safe = true; e.noRetry = noRetry; throw e; }
function reason(e) { return e.safe ? e.message : '请求或依赖异常（详细内容已隐藏），请检查网络、依赖和配置'; }
function number(name, fallback, min, max) {
  const value = process.env[name];
  if (value === undefined || value === '') return fallback;
  if (!/^\d+$/.test(value) || Number(value) < min || Number(value) > max) fail(`${name} 配置不合法`, true);
  return Number(value);
}
function secureUrl(value, label) {
  let u; try { u = new URL(value); } catch { fail(`${label} 地址格式不合法`, true); }
  if (u.protocol !== 'https:' || u.username || u.password) fail(`${label} 必须是无内嵌凭据的 HTTPS 地址`, true);
  return u.href;
}
function getExtraHeaders() {
  const headers = {};
  for (const pair of (process.env.PT_EXTRA_HEADERS || '').split('|').filter(Boolean)) {
    const idx = pair.indexOf(':');
    if (idx <= 0) fail('PT_EXTRA_HEADERS 格式不合法', true);
    const name = pair.slice(0, idx).trim().toLowerCase();
    const value = pair.slice(idx + 1).trim();
    if (!/^[a-z0-9-]+$/.test(name) || /[\r\n]/.test(value)) fail('额外请求头格式不合法', true);
    if (/^(cookie|authorization|proxy-authorization|host|content-length|origin|referer|content-type|x-forwarded-for|x-real-ip)$/.test(name)) fail('额外请求头包含受保护字段', true);
    headers[name] = value;
  }
  return headers;
}
function navHeaders(referer) {
  const headers = {
    'user-agent': DEFAULT_USER_AGENT, accept: 'text/html, application/xhtml+xml',
    'accept-language': 'zh-CN,zh;q=0.9,en;q=0.8', ...getExtraHeaders()
  };
  if (referer) headers.referer = referer;
  return headers;
}
let http, Jar, TIMEOUT, RETRY;
function initializeHttp() {
  const axios = require('axios');
  Jar = require('tough-cookie').CookieJar;
  const config = { timeout: TIMEOUT, maxRedirects: 0, validateStatus: () => true,
    maxContentLength: 2 * 1024 * 1024, maxBodyLength: 2 * 1024 * 1024,
    responseType: 'text', proxy: false };
  if (process.env.PT_PROXY) {
    const proxy = new URL(process.env.PT_PROXY);
    if (!['http:', 'https:'].includes(proxy.protocol)) fail('PT_PROXY 仅支持 HTTP 或 HTTPS 代理', true);
    const { HttpsProxyAgent } = require('https-proxy-agent');
    config.httpsAgent = new HttpsProxyAgent(proxy);
  }
  http = axios.create(config);
}
class CookieJar {
  constructor(url, cookie) {
    this.url = url; this.jar = new Jar();
    for (const pair of cookie.split(';')) {
      const i = pair.indexOf('=');
      if (i > 0) this.jar.setCookieSync(`${pair.trim()}; Path=/; Secure`, url);
    }
  }
  absorb(resp, url) {
    for (const value of resp.headers['set-cookie'] || []) {
      try { this.jar.setCookieSync(value, url); } catch { debug('忽略不合法的服务器 Cookie'); }
    }
  }
  header(url) { return this.jar.getCookieStringSync(url); }
}
const redirects = [301, 302, 303, 307, 308];
function redirectTarget(resp, url, jar) {
  const loc = resp.headers.location;
  if (!loc) fail('重定向缺少目标地址');
  const next = secureUrl(new URL(loc, url).href, '重定向');
  if (/\/(login|takelogin|takeconfirm)\.php/i.test(new URL(next).pathname)) fail('Cookie 失效：重定向至登录页', true);
  if (/\/(?:challenge|captcha|verify)(?:[./]|$)/i.test(new URL(next).pathname)) fail('站点转到验证页面，请在浏览器正常处理', true);
  if (new URL(next).origin !== new URL(jar.url).origin) fail('拒绝跨域重定向以保护凭据', true);
  return next;
}
async function siteRequest(url, jar, method = 'GET', body, depth = 0) {
  if (depth > 5) fail('重定向次数过多');
  if (new URL(url).origin !== new URL(jar.url).origin) fail('拒绝向其他站点发送凭据', true);
  const headers = { ...navHeaders(jar.url), cookie: jar.header(url) };
  if (method === 'POST') Object.assign(headers, { 'content-type': 'application/x-www-form-urlencoded', origin: new URL(url).origin });
  let resp;
  try { resp = await http.request({ url, method, headers, data: body }); }
  catch { fail(method === 'POST' ? '签到提交未收到有效响应，状态未知；请下次运行先查询签到状态' : '获取页面失败或超时', method === 'POST'); }
  enforceRestriction(resp);
  jar.absorb(resp, url);
  debug(`${method} HTTP ${resp.status}，响应长度 ${String(resp.data).length}`);
  if (redirects.includes(resp.status)) {
    const next = redirectTarget(resp, url, jar);
    // 307/308 必须保留方法，不能擅自转成 GET 或重复签到。
    if (method === 'POST' && [307, 308].includes(resp.status)) fail('签到提交要求重放 POST，已停止以避免重复副作用', true);
    return siteRequest(next, jar, 'GET', undefined, depth + 1);
  }
  return resp;
}
function safeJson(s) { try { return typeof s === 'string' ? JSON.parse(s) : s; } catch { return null; } }
function restriction(resp) {
  const status = resp.status;
  if (status===429) return '站点限流（HTTP 429），请在后续原调度前检查站点状态';
  if ([401,403,412,418,423,468].includes(status)) return `站点拒绝或要求验证（HTTP ${status}），请在浏览器正常登录并处理站点提示`;
  const body = typeof resp.data==='string' ? resp.data : '';
  if (/SafeLineChallenge\s*\(|id=["']sl-box["']|\/\.safeline\/challenge|<title>\s*(?:Just a moment|Security check)|请完成(?:安全|人机)?验证|访问频繁[，, ]*请稍后/i.test(body)) {
    return '站点需要人工验证，请在浏览器正常处理后再运行';
  }
  return '';
}
function enforceRestriction(resp) {
  const why=restriction(resp);
  if (why) fail(why,true);
}

function parseAttendanceDetails(html, currencyName = '魔力值') {
  debug('==================== 开始解析签到详情 ====================');
  let continuousDays = null;
  let reward = null;
  let todayReward = null;

  const navMatch = html.match(/\[签到已得(\d+(?:\.\d+)?)[,，]\s*补签卡[：:]\s*(\d+)\]/i);
  if (navMatch) {
    reward = `累计${navMatch[1]}${currencyName}`;
    debug(`✅ 从导航栏匹配到签到信息: 累计${navMatch[1]}${currencyName} (补签卡: ${navMatch[2]})`);
  }

  const patterns = {
    continuous: [
      /连续签到[：:\s]*(\d+)\s*天/i,
      /已连续签到[：:\s]*(\d+)\s*天/i,
      /连续\s*(\d+)\s*天签到/i,
      /(\d+)\s*天连续签到/i,
      /continuous[:\s]*(\d+)\s*day/i,
      /<td[^>]*>连续签到天数<\/td>\s*<td[^>]*>(\d+)/i,
      /<td[^>]*>连续[：:]*<\/td>\s*<td[^>]*>(\d+)/i,
      /连续签到.*?(\d+).*?天/is,
    ],
    todayReward: [
      /今[日天].*?获得[：:\s]*(\d+\.?\d*)\s*(魔力值|积分|喵饼|GB|MB)/i,
      /本次签到.*?[：:\s]*(\d+\.?\d*)\s*(魔力值|积分|喵饼|GB|MB)/i,
      /签到成功.*?[+]\s*(\d+\.?\d*)\s*(魔力值|积分|喵饼)/i,
      /<td[^>]*>今日[签奖].*?<\/td>\s*<td[^>]*>(\d+\.?\d*)\s*(魔力值|积分|喵饼)/i,
    ]
  };

  for (const pattern of patterns.continuous) {
    const match = html.match(pattern);
    if (match && match[1] && parseInt(match[1]) > 0) {
      continuousDays = match[1];
      debug(`✅ 匹配到连续签到天数: ${continuousDays}天`);
      break;
    }
  }

  for (const pattern of patterns.todayReward) {
    const match = html.match(pattern);
    if (match && match[1]) {
      todayReward = `${match[1]}${match[2] || currencyName}`;
      debug(`✅ 匹配到今日奖励: ${todayReward}`);
      break;
    }
  }

  if (!continuousDays) {
    const tableRows = html.match(/<tr[^>]*>[\s\S]*?<\/tr>/gi) || [];
    for (const row of tableRows) {
      const text = row.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
      if (/连续/i.test(text)) {
        const numMatch = text.match(/(\d+)/);
        if (numMatch && parseInt(numMatch[1]) > 0 && parseInt(numMatch[1]) < 10000) {
          continuousDays = numMatch[1];
          debug(`✅ 从表格行提取到连续天数: ${continuousDays}天`);
          break;
        }
      }
    }
  }

  if (!continuousDays) debug('⚠️ 未匹配到连续签到天数');
  if (!todayReward && !reward) debug('⚠️ 未匹配到奖励信息');

  debug('==================== 签到详情解析结束 ====================');
  return { continuousDays, reward: todayReward || reward };
}


function checkedHtml(resp) {
  enforceRestriction(resp);
  if (resp.status < 200 || resp.status >= 300) fail(`站点 HTTP ${resp.status}`);
  if (typeof resp.data !== 'string') fail('站点响应不是有效页面');
  if (/name=["']loginform["']|请先登录|您尚未登录/i.test(resp.data) && !/formhash/i.test(resp.data)) fail('Cookie 失效：页面显示未登录', true);
  return resp.data;
}
function already(html) { return /今日已签到|您今天已经签到|今天已经签到|already signed(?: in)?/i.test(html); }
function signed(html) { return /签到成功|打卡成功|att成功|attendance (?:successful|success)/i.test(html); }
function rejected(html) { return /非法提交|formhash.{0,20}错误|签到失败|密码错误|不要重复提交/i.test(html); }
function identity(html) {
  const m = html.match(/<a\b[^>]*href=["'][^"']*userdetails\.php\?id=(\d+)[^"']*["'][^>]*>([\s\S]*?)<\/a>/i);
  if (!m) return '';
  const text = m[2].replace(/<[^>]+>/g, '').replace(/&#(\d+);/g, (_,n) => { const c = Number(n); return c <= 0x10ffff ? String.fromCodePoint(c) : ''; }).replace(/&amp;/g, '&').replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&nbsp;/g, ' ').trim();
  return text ? `用户名：${clean(text)}，公开 UID：${m[1]}` : `公开 UID：${m[1]}`;
}
async function stage(stats, n, title, action) {
  const began = Date.now(); log(`阶段 ${n}：${title}`);
  try {
    const result = await action(); stats.success++;
    log(`✅ 阶段 ${n} 完成，耗时 ${Date.now()-began} 毫秒`); return result;
  } catch (e) {
    stats.failed++; log(`❌ 阶段 ${n}：${reason(e)}，耗时 ${Date.now()-began} 毫秒`); throw e;
  }
}
async function sign(account, acted, claimed) {
  const begin = Date.now(), stats = { success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };
  log(`--- 账号 ${account.index}（${account.site}）开始 ---`);
  let result, submitted = false;
  try {
    const url = await stage(stats, 1, '检查账号和参数', async () => {
      if (!account.cookie || !account.cookie.split(';').some(p => /^[^=;\s]+\s*=.+$/.test(p.trim()))) fail('未配置有效的站点 Cookie', true);
      if (/[\r\n\x00-\x1f\x7f]/.test(account.cookie)) fail('Cookie 含非法控制字符', true);
      return secureUrl(sites[account.site].override || sites[account.site].url, '签到页');
    });
    if (DRY) {
      await stage(stats, 2, '断网预演请求、停止条件及奖励解析', async () => {
        const fixture = '<input name="formhash" value="fixture123">签到成功 连续签到：3天 今日获得：10魔力值';
        if (!signed(fixture) || parseAttendanceDetails(fixture).continuousDays !== '3' || already('[签到已得10, 补签卡:0]') || signed('generic success')) fail('本地业务判定自检失败');
        if (!restriction({status:429}) || !restriction({status:200,data:'请完成人机验证'})) fail('服务限制检查自检失败', true);
        log('DRY_RUN_OK：不请求站点、不提交签到、不调用推送或通知网络');
      });
      for (const [n,title] of [[3,'登录和站点状态核验'],[4,'签到提交'],[5,'奖励网络查询']]) log(`⏭️ 阶段 ${n}：${title}，断网预演跳过，耗时 0 毫秒`);
      stats.skipped += 3; result = { ok: true, reason: '断网预演通过', dryRun: true };
    } else {
      for (let attempt = 1; attempt <= RETRY; attempt++) {
        try {
          const jar = new CookieJar(url, account.cookie);
          const resp = await stage(stats, 2, `获取签到页（第 ${attempt} 次）`, () => siteRequest(url, jar));
          let html = await stage(stats, 3, '核验登录和站点状态', async () => checkedHtml(resp));
          const who = identity(html); if (who) log(who);
          const uid = html.match(/<a\b[^>]*href=["'][^"']*userdetails\.php\?id=(\d+)/i)?.[1];
          const keys = [`cookie:${url}:${account.fingerprint}`];
          if (uid) keys.push(`account:${new URL(url).origin}:${uid}`);
          if (keys.some(key=>claimed.has(key))) {
            stats.alreadyComplete++; stats.skipped++;
            log('☑️ 阶段 4：同一站点账号已确认完成，跳过重复提交');
            result = {ok:true, reason:'同一站点账号已确认签到', ...parseAttendanceDetails(html, sites[account.site].currency)};
            break;
          }
          if (keys.some(key=>acted.has(key))) fail('同一站点账号本轮已提交，请先在站点核对结果',true);
          if (already(html)) {
            for (const key of keys) claimed.add(key);
            stats.alreadyComplete++; stats.skipped++; log('☑️ 阶段 4：今日已签到，跳过提交');
            result = { ok: true, reason: '今日已签到', ...parseAttendanceDetails(html, sites[account.site].currency) }; break;
          }
          html = await stage(stats, 4, '提交签到并核实业务状态', async () => {
            const m = html.match(/name=["']formhash["'][^>]*value=["']([a-zA-Z0-9]{6,32})["']/i)
              || html.match(/value=["']([a-zA-Z0-9]{6,32})["'][^>]*name=["']formhash["']/i)
              || html.match(/formhash=([a-zA-Z0-9]{6,32})/i);
            if (!m) fail('页面未找到 formhash，需检查页面结构');
            for (const key of keys) acted.add(key);
            submitted = true;
            const post = checkedHtml(await siteRequest(url, jar, 'POST', new URLSearchParams({ action: 'attendance', formhash: m[1] }).toString()));
            if (rejected(post)) fail('签到接口明确拒绝提交', true);
            if (signed(post) || already(post)) return post;
            const refresh = checkedHtml(await siteRequest(url, jar));
            if (rejected(refresh) || !already(refresh)) fail('未得到明确签到成功证据，已停止重复提交', true);
            return refresh;
          });
          for (const key of keys) claimed.add(key);
          let detail = parseAttendanceDetails(html, sites[account.site].currency);
          if (!detail.continuousDays && !detail.reward) {
            try {
              detail = await stage(stats, 5, '查询连续签到和奖励', async () => parseAttendanceDetails(checkedHtml(await siteRequest(url, jar)), sites[account.site].currency));
            } catch { log('⚠️ 奖励详情获取失败；已确认的签到结果保留'); }
          } else { stats.skipped++; log('⏭️ 阶段 5：签到响应已包含奖励信息'); }
          result = { ok: true, reason: '签到成功', ...detail }; break;
        } catch (e) {
          log(`⚠️ 第 ${attempt} 次尝试：${reason(e)}`);
          if (submitted || e.noRetry || attempt === RETRY) throw e;
          await new Promise(r => setTimeout(r, 3000));
        }
      }
    }
  } catch (e) { result = { ok: false, reason: reason(e) }; }
  result = { site: account.site, account: account.index, ...result, statistics: { total: stats.success+stats.alreadyComplete+stats.skipped+stats.failed, ...stats, durationMs: Date.now()-begin } };
  log(`${result.ok ? '✅' : '❌'} 账号 ${account.index}：${result.reason}；连续 ${result.continuousDays || '未获取'} 天；奖励 ${result.reward || '未获取'}`);
  log(`账号统计：总任务 ${result.statistics.total}，成功 ${stats.success}，已完成 ${stats.alreadyComplete}，跳过 ${stats.skipped}，失败 ${stats.failed}，耗时 ${result.statistics.durationMs} 毫秒`);
  return result;
}
async function webhook(title, body) {
  if (!process.env.PT_WEBHOOK_URL) return '未配置';
  const url = secureUrl(process.env.PT_WEBHOOK_URL, 'Webhook');
  const type = (process.env.PT_WEBHOOK_TYPE || 'custom').toLowerCase();
  let payload;
  switch (type) {
    case 'feishu': payload = { msg_type: 'text', content: { text: `${title}\n${body}` } }; break;
    case 'bark': payload = { title, body }; break;
    case 'sct': payload = { title, desp: body }; break;
    case 'ding': case 'wx': payload = { msgtype: 'text', text: { content: `${title}\n${body}` } }; break;
    case 'custom': payload = { title, content: body }; break;
    default: fail('PT_WEBHOOK_TYPE 不支持', true);
  }
  const resp = await http.post(url, payload, { timeout: 8000, headers: { 'content-type': 'application/json' } });
  if (resp.status < 200 || resp.status >= 300) fail('Webhook HTTP 失败', true);
  const data = safeJson(resp.data);
  if (data && ((data.code != null && ![0,200].includes(data.code)) || (data.errcode != null && data.errcode !== 0))) fail('Webhook 返回业务失败', true);
  return '已发送';
}
async function notification(title, body) {
  if (/^(0|false|no|off)$/i.test(process.env.QINGLONG_NOTIFY || '1')) return '已关闭';
  if (DRY) return '断网预演，仅模拟通知';
  const paths = [process.env.QINGLONG_NOTIFY_DIR && path.join(process.env.QINGLONG_NOTIFY_DIR, 'sendNotify.js'), '/ql/data/scripts/sendNotify.js', '/ql/scripts/sendNotify.js', path.join(__dirname, 'sendNotify.js')].filter(Boolean);
  for (const file of [...new Set(paths)]) {
    if (!fs.existsSync(file)) continue;
    try {
      // 通知器第三方输出也不得泄漏响应或配置，隔离子进程并限制耗时。
      const { spawn } = require('node:child_process');
      return await new Promise(resolve => {
        const child = spawn(process.execPath, ['-e', 'const m=require(process.argv[1]); Promise.resolve(m.sendNotify(process.argv[2],process.argv[3])).then(()=>process.exit(0)).catch(()=>process.exit(1));', file, title, body], { stdio:'ignore', env:Object.fromEntries(Object.entries(process.env).filter(([key])=>!key.startsWith('PT_'))) });
        const timer = setTimeout(() => { child.kill('SIGKILL'); resolve('失败或超时'); }, 15000);
        child.once('error', () => { clearTimeout(timer); resolve('失败'); });
        child.once('close', code => { clearTimeout(timer); resolve(code === 0 ? '已发送' : '失败'); });
      });
    } catch { return '失败'; }
  }
  return '未发现青龙 sendNotify.js';
}
async function main() {
  log('========== 🐉 PT 多站签到 ==========');
  log(`开始时间：${new Date(started).toISOString()}；运行模式：${DRY ? '断网预演' : '实际签到'}`);
  const accounts = [], results = [];
  let configError = '', duplicateAccounts = 0;
  const seenCookies = new Set(), acted = new Set(), claimed = new Set();
  try {
    RETRY = number('PT_RETRY', 3, 1, 10); TIMEOUT = number('PT_TIMEOUT', 20000, 1000, 120000);
    getExtraHeaders();
    const selected = [...new Set((process.env.PT_SITES || 'hdkyl,carpt,afun').split(',').map(s => s.trim().toLowerCase()))];
    if (!selected.length || selected.some(s => !Object.hasOwn(sites,s))) fail('PT_SITES 只能选择 hdkyl、carpt、afun', true);
    for (const key of selected) {
      const lines = (sites[key].cookie || '').split(/\r?\n/).map(x => x.trim()).filter(Boolean);
      if (!lines.length) {
        configError += `${configError ? '；' : ''}请配置 PT_SITE_${key.toUpperCase()}_CK；不运行该站请调整 PT_SITES`;
        continue;
      }
      for (const cookie of lines) {
        const fingerprint=crypto.createHash('sha256').update(cookie.split(';').map(value=>value.trim()).sort().join(';')).digest('hex');
        const identity=`${key}:${fingerprint}`;
        if (seenCookies.has(identity)) {duplicateAccounts++; log(`⏭️ 跳过 ${key} 重复配置的站点会话`); continue;}
        seenCookies.add(identity);
        accounts.push({site:key,cookie,fingerprint,index:accounts.length+1});
      }
    }
    log(`账号总数：${accounts.length}；代理：${process.env.PT_PROXY ? '已配置' : '未配置'}；站点验证：暂停该账号并由本人处理`);
    if (configError) log(`❌ 站点配置错误：${configError}；其余已配置账号继续执行`);
    if (!DRY && accounts.length) initializeHttp();
    for (const account of accounts) results.push(await sign(account, acted, claimed));
  } catch (e) { configError = reason(e); log(`❌ 配置或运行初始化错误：${configError}`); }
  const success = results.filter(r => r.ok).length;
  const failed = accounts.length-success;
  const status = configError ? 'configuration-error' : failed ? success ? 'partial-failure' : 'failure' : DRY ? 'dry-run' : 'success';
  const exitCode = configError || failed ? 1 : 0;
  const details = clean(`账号总数：${accounts.length+duplicateAccounts}，成功：${success}，失败：${failed}，重复跳过：${duplicateAccounts}；状态：${status}\n${configError}\n` + results.map(r => `${r.site} 账号${r.account}：${r.reason}${r.continuousDays ? `，连续${r.continuousDays}天` : ''}${r.reward ? `，奖励${r.reward}` : ''}`).join('\n'));
  const {text:footer} = await qinglongRandomText({dryRun:DRY || Boolean(configError), timeoutMs:3000});
  const body = details + '\n' + footer;
  let hook = DRY ? '断网预演，仅模拟推送' : '未配置';
  if (/^(0|false|no|off)$/i.test(process.env.QINGLONG_NOTIFY || '1')) hook = '已关闭';
  else if (!DRY && http) { try { hook = await webhook('PT 多站签到', body); } catch { hook = '失败（不影响业务退出码）'; } }
  const notify = await notification('PT 多站签到', body);
  const totals = results.reduce((a,r) => { for (const k of ['total','success','alreadyComplete','skipped','failed']) a[k] += r.statistics[k]; return a; }, { total:0,success:0,alreadyComplete:0,skipped:0,failed:0 });
  log('----------------------------------------');
  log(`账号统计：总数 ${accounts.length+duplicateAccounts}，成功 ${success}，失败 ${failed}，重复跳过 ${duplicateAccounts}；子任务统计：${JSON.stringify(totals)}`);
  log(`Webhook：${hook}；青龙通知：${notify}`);
  log(`完成时间：${new Date().toISOString()}；总耗时 ${Date.now()-started} 毫秒；最终状态：${status}`);
  console.log('TASK_SUMMARY=' + JSON.stringify({ task:'PT 多站签到', status, mode:DRY ? 'dry-run':'live', accounts:accounts.length+duplicateAccounts, success, failed, skipped:duplicateAccounts, configurationError:!!configError, statistics:totals, results, notification:notify, webhook:hook, durationMs:Date.now()-started, exitCode }));
  console.log(footer);
  process.exitCode = exitCode;
}
main().catch(async () => {
  log('❌ 任务发生内部错误，详细信息已脱敏');
  const {text} = await qinglongRandomText({dryRun:true});
  console.log('TASK_SUMMARY='+JSON.stringify({task:'PT 多站签到',status:'failure',exitCode:1}));
  console.log(text);
  process.exitCode = 1;
});
