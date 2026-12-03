// name: V2EX每日签到
// cron: 57 9 * * *
// SPDX-License-Identifier: MIT
'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
const https = require('node:https');
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {spawnSync} = require('node:child_process');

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

const origin = 'https://www.v2ex.com';
const task = {title: 'V2EX每日签到', accountEnv: 'V2EX_COOKIE',
  selectors: ['705cf315f5da6907', 'V2EX每日签到', 'sudojia_v2ex.js', 'scripts/sudojia_v2ex.js',
    '356ce64d45cd5e6e', 'polymerization.js', 'scripts/polymerization.js']};
const enabled = new Set(['1', 'true', 'yes', 'on']);
const icons = {success: '✅ 成功', alreadyComplete: '☑️ 已完成', skipped: '⏭️ 跳过', failed: '❌ 失败'};
const wait = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds));
const day = () => new Date().toISOString().slice(0, 10);

function log(message) {
  console.log(`[${new Date().toTimeString().slice(0, 8)}] ${message}`);
}

function booleanFlag(env, key, fallback) {
  const value = env[key] ?? fallback;
  if (value !== '0' && value !== '1') throw new Error(`${key} 只接受 0 或 1`);
  return value === '1';
}

function maxSetting(env, key, fallback) {
  const value = env[key] ?? String(fallback);
  if (!/^[0-9]+$/.test(value) || Number(value) < 1 || Number(value) > 80) throw new Error(`${key} 须为 1 至 80 的整数`);
  return Number(value);
}

function legacyRows(env) {
  return (env.DAILY_ACCOUNTS || '').split(/\r?\n/).filter(line => /^\s*V2EX\s*\|/i.test(line))
    .map(line => line.slice(line.indexOf('|') + 1));
}

function parseAccount(line, proxyDefault, legacy, oldProxy) {
  const value = line.trim();
  let entry;
  try { entry = value.startsWith('{') ? JSON.parse(value) : {cookie: value}; }
  catch { throw new Error('Cookie JSON 解析失败'); }
  if (!entry || typeof entry.cookie !== 'string' || !entry.cookie.includes('=') || /[\x00-\x1f\x7f]/.test(entry.cookie)) {
    throw new Error('Cookie 未按站点请求头格式填写');
  }
  if (legacy && (entry.proxy || oldProxy)) throw new Error('旧聚合任务的代理应迁移到 V2EX_COOKIE 或 V2EX_PROXY');
  const proxy = entry.proxy === undefined ? proxyDefault : entry.proxy;
  if (typeof proxy !== 'string') throw new Error('代理地址格式无效');
  if (proxy) {
    try {
      const addr = new URL(proxy);
      if (!['https:', 'http:'].includes(addr.protocol) || !addr.hostname || addr.hash) throw new Error();
    } catch { throw new Error('代理仅支持 HTTP 或 HTTPS 地址'); }
  }
  const normalizedFields = entry.cookie.split(';').map(part => part.trim()).filter(Boolean).sort();
  const key = createHash('sha256').update(normalizedFields.join(';')).digest('hex');
  return {cookie: entry.cookie, proxy, key, legacy, secrets: normalizedFields.map(part => part.replace(/^[^=]*=/, ''))};
}

function loadAccounts(env, oldRows) {
  let proxyInOldOptions = '';
  if (oldRows.length) {
    let options;
    try { options = JSON.parse(env.DAILY_OPTIONS || '{}'); } catch { throw new Error('旧任务选项 JSON 格式无效'); }
    const section = options?.V2EX || {};
    if (typeof section !== 'object' || Array.isArray(section) || Object.keys(section).some(key => /cookie|token|password|phone|url/i.test(key))) {
      throw new Error('旧 V2EX 选项须为不含凭据的对象');
    }
    proxyInOldOptions = section.proxy;
  }
  const raw = (env.V2EX_COOKIE || '').split(/\r?\n/).filter(value => value.trim()).map(value => [value, false]);
  raw.push(...oldRows.map(value => [value, true]));
  const seen = new Map();
  for (const [line, legacy] of raw) {
    try {
      const account = parseAccount(line, env.V2EX_PROXY || '', legacy, proxyInOldOptions);
      if (!seen.has(account.key)) seen.set(account.key, {account});
    } catch (error) {
      seen.set(Symbol(), {problem: error.message});
    }
  }
  return [...seen.values()];
}

function V2exServiceStop() {
  return Object.assign(new Error('论坛要求验证或暂停请求，请在官网核对'), {stop: true});
}

function createTransport(account) {
  let agent;
  if (account.proxy) {
    try { agent = new (require('https-proxy-agent').HttpsProxyAgent)(account.proxy); }
    catch { throw new Error('代理启用时需要可用的 https-proxy-agent 7.x'); }
  }
  function get(route, depth = 0) {
    const url = new URL(route, origin);
    if (url.origin !== origin || url.username || url.password || depth > 3) return Promise.reject(new Error('站点跳转无效'));
    return new Promise((resolve, reject) => {
      const send = https.request(url, {method: 'GET', agent, headers: {Cookie: account.cookie,
        'User-Agent': 'Mozilla/5.0 V2EXDaily/1.0', Accept: 'text/html', 'Accept-Encoding': 'identity',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8', Referer: origin + '/mission/daily'}}, response => {
        if ([403, 412, 418, 429, 503].includes(response.statusCode) || response.headers['cf-mitigated'] === 'challenge') {
          response.resume();
          reject(V2exServiceStop());
          return;
        }
        if ([301, 302, 303, 307, 308].includes(response.statusCode) && response.headers.location) {
          response.resume();
          try { resolve(get(new URL(response.headers.location, url), depth + 1)); }
          catch { reject(new Error('跳转回执无效')); }
          return;
        }
        if (response.statusCode !== 200) {
          response.resume(); reject(new Error(`HTTP ${response.statusCode}，无法验证任务状态`)); return;
        }
        response.on('error', () => reject(new Error('读取回执失败')));
        const chunks = [];
        let total = 0;
        response.on('data', chunk => {
          total += chunk.length;
          if (total > 2_097_152) { response.destroy(); reject(new Error('回执超过大小限制')); }
          else chunks.push(chunk);
        });
        response.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')));
      });
      const timeout = setTimeout(() => send.destroy(), 15000);
      send.on('close', () => clearTimeout(timeout));
      send.on('error', () => reject(new Error('站点请求失败或超时')));
      send.end();
    });
  }
  return get;
}

function plain(html) {
  const dict = {amp: '&', lt: '<', gt: '>', nbsp: ' ', quot: '"', apos: "'"};
  return html.replace(/<[^>]*>/g, '').replace(/&(amp|lt|gt|nbsp|quot|apos|#(?:x[0-9a-f]+|[0-9]+));/gi, (_text, entity) => {
    if (entity[0] !== '#') return dict[entity.toLowerCase()];
    const numeric = entity.slice(1);
    const number = /^x/i.test(numeric) ? Number.parseInt(numeric.slice(1), 16) : Number(numeric);
    return number > 31 && number <= 0x10ffff ? String.fromCodePoint(number) : '';
  }).replace(/[\x00-\x1f\x7f]/g, ' ').trim();
}

function safe(text, account) {
  let value = plain(text);
  for (const secret of account.secrets) if (secret) value = value.split(secret).join('[已隐藏]');
  return value.replace(/(?<!\d)1[3-9]\d{9}(?!\d)/g, '[已隐藏]').slice(0, 120);
}

function requireLogin(html) {
  if (/\/cdn-cgi\/challenge-platform\/|<title>Just a moment/i.test(html)) throw V2exServiceStop();
  if (!html.includes('登出')) throw new Error('论坛未确认 Cookie 登录状态');
  return html;
}

function username(html) {
  for (const item of html.matchAll(/<a\b([^>]+)>([\s\S]*?)<\/a>/gi)) {
    if (/class=["'][^"']*\btop\b/.test(item[1]) && /href=["']\/member\//.test(item[1])) return plain(item[2]);
  }
  return '';
}

function streak(html) {
  return plain(html).match(/已连续登录\s*(\d+)\s*天/)?.[1] || '';
}

function didClaim(html) {
  return /每日登录奖励已领取|已成功领取每日登录奖励\s*\d+\s*铜币/.test(plain(html));
}

async function claim(page, get, delay) {
  if (didClaim(page)) return ['alreadyComplete', '今日已领取' + (streak(page) ? ` · 连续 ${streak(page)} 天` : '')];
  const number = page.match(/\/mission\/daily\/redeem\?once=(\d+)/)?.[1];
  if (!number) throw new Error('未发现官方签到入口');
  await delay(2000);
  const receipt = requireLogin(await get(`/mission/daily/redeem?once=${number}`));
  const confirmation = didClaim(receipt) ? receipt : requireLogin(await get('/mission/daily'));
  if (!didClaim(confirmation)) throw new Error('领取未获官方回执');
  return ['success', `已领取每日奖励 · 连续 ${streak(confirmation) || '未知'} 天`];
}

function balance(html, legacy) {
  const found = html.match(/<(?:a|div|span)\b[^>]*class=["'][^"']*\bbalance_area\b[^"']*["'][^>]*>([\s\S]*?)<\/(?:a|div|span)>/i);
  if (!found) {
    const amount = legacy ? html.match(/text-align:\s*right;["']>([\d.]+)<\/td>/i)?.[1] : undefined;
    if (amount) return amount;
    throw new Error('余额区域未找到');
  }
  const numbers = plain(found[1]).match(/\d+/g);
  if (!numbers?.length || numbers.length > 3) throw new Error('余额字段无效');
  const ordered = [0, 0, 0, ...numbers].slice(-3);
  return `${ordered[0]} 金币 ${ordered[1]} 银币 ${ordered[2]} 铜币`;
}

function rewardLine(html, account) {
  for (const row of html.matchAll(/<tr\b[^>]*>([\s\S]*?)<\/tr>/gi)) {
    const values = [...row[1].matchAll(/<td\b[^>]*>([\s\S]*?)<\/td>/gi)].map(cell => plain(cell[1]));
    const description = values.find(label => /每日登录奖励|每日签到|登录奖励/.test(label));
    if (description) {
      const amount = values.find(label => /^[+−-]?\d+(\.\d+)?$/.test(label));
      return `最近签到账目 ${safe(description, account)}` + (amount ? ` · 金额 ${amount}` : '');
    }
  }
  return '页面未提供可识别的签到账目';
}

function activityStopped(html) {
  const bar = html.match(/class=["'][^"']*\bmember-activity-bar\b[^"']*["'][^>]*>\s*<div\b([^>]*)>/i);
  const status = bar?.[1].match(/class=["'][^"']*\bmember-activity-([a-z-]+)\b/i)?.[1];
  if (!status) throw new Error('官方活跃度字段缺失，已停止浏览');
  return ['half', 'almost', 'done'].includes(status);
}

async function browse(name, settings, get, delay) {
  if (!name) throw new Error('缺少官方用户名，无法安全维护浏览计数');
  const key = createHash('sha256').update(name).digest('hex');
  const directory = settings.directory;
  const stateFile = path.join(directory, `${key}.json`);
  const lock = path.join(directory, `${key}.lock`);
  try { fs.mkdirSync(directory, {recursive: true, mode: 0o700}); fs.mkdirSync(lock, {mode: 0o700}); }
  catch { throw new Error('同账号已有浏览任务或计数目录不可写'); }
  try {
    const today = day();
    let state = {date: today, visits: 0, stopped: false};
    if (fs.existsSync(stateFile)) {
      const previous = JSON.parse(fs.readFileSync(stateFile, 'utf8'));
      if (!previous || !Number.isSafeInteger(previous.visits) || previous.visits < 0 ||
          typeof previous.stopped !== 'boolean' || typeof previous.date !== 'string') throw new Error('浏览计数文件不合法');
      if (previous.date === today) state = previous;
    }
    function save() {
      const temporary = `${stateFile}.tmp`;
      try {
        fs.writeFileSync(temporary, JSON.stringify(state), {mode: 0o600});
        fs.renameSync(temporary, stateFile);
      } catch { throw new Error('无法持久化浏览计数，已停止'); }
    }
    if (state.stopped || state.visits >= settings.limit) return ['alreadyComplete', '当日浏览已经达到停止条件'];
    const recent = requireLogin(await get('/recent'));
    state.stopped = activityStopped(recent);
    save();
    if (state.stopped) return ['alreadyComplete', '官方活跃度达到停止条件'];
    const ids = [...new Set([...recent.matchAll(/href=["']\/t\/([0-9]+)(?:#[^"']*)?["']/g)].map(item => item[1]))];
    if (!ids.length) throw new Error('题目列表未返回有效主题');
    let visited = 0;
    for (const id of ids.slice(0, settings.topics)) {
      if (state.stopped || state.visits >= settings.limit) break;
      if (day() !== today) throw new Error('UTC 日期已切换，请在下一轮执行');
      state.visits++;
      save();
      const topic = requireLogin(await get(`/t/${id}`));
      state.stopped = activityStopped(topic);
      save();
      await delay(5000 + Math.random() * 5000);
      visited++;
      log(`📊 题目 ${id} · 本轮 ${visited} · 当日访问 ${state.visits}/${settings.limit}`);
    }
    return ['success', `本轮验证 ${visited} 篇主题 · 当日记录 ${state.visits}`];
  } catch (error) {
    if (error instanceof SyntaxError || error.code) throw new Error('浏览记录或回执无法读取');
    throw error;
  } finally {
    try { fs.rmdirSync(lock); } catch { log('⚠️ 浏览锁未自动清理'); }
  }
}

async function accountRun(index, row, size, settings, seen, dry, transport, delay, blocked) {
  const at = Date.now();
  const counts = {success: 0, alreadyComplete: 0, skipped: 0, failed: 0};
  const details = [];
  let get, page, name = '';
  const account = row.account;
  let authenticated = false;
  let duplicate = false;
  let stopped = false;
  log(`👤 账号 ${index}/${size}`);
  const stages = [
    ['验证论坛登录', async () => {
      if (row.problem) throw new Error(row.problem);
      if (dry) return ['skipped', '账号格式有效 · 未访问论坛'];
      get = transport(account);
      page = requireLogin(await get(settings.authOnly ? '/' : '/mission/daily'));
      name = username(page);
      if (name && seen.has(name)) {
        duplicate = true;
        return ['skipped', '同一论坛用户本轮已处理'];
      }
      if (name) seen.add(name);
      authenticated = true;
      return ['success', `官方账号 ${safe(name, account) || '已确认登录'}`];
    }],
    ['领取每日奖励', async () => {
      if (!account.legacy && !settings.checkin) return ['skipped', '未启用签到'];
      return claim(page, get, delay);
    }],
    ['核对余额与签到记录', async () => {
      const html = requireLogin(await get('/balance'));
      return ['success', `${balance(html, account.legacy)} · ${rewardLine(html, account)}`];
    }],
    ['浏览最新主题', async () => {
      if (!settings.browse || account.legacy) return ['skipped', '该账号没有开启主题浏览'];
      return browse(name, settings, get, delay);
    }],
  ];
  const steps = settings.authOnly ? stages.slice(0, 1) : stages;
  for (const [position, [label, action]] of steps.entries()) {
    const started = Date.now();
    let state, detail;
    if (blocked || stopped || position && (dry || !authenticated)) {
      state = 'skipped';
      detail = blocked || stopped ? '服务已停止后续请求' : dry ? '断网预演，未运行站点任务' : duplicate ? '同一用户已去重' : '前置登录未验证通过';
    } else {
      try { [state, detail] = await action(); }
      catch (error) { state = 'failed'; stopped = Boolean(error.stop); detail = error.code ? '处理失败（详情已隐藏）' : error.message; }
    }
    counts[state]++;
    if (state === 'success' || state === 'alreadyComplete') details.push(detail);
    log(`${icons[state]} · 阶段 ${position + 1}/${steps.length} ${label} · ${detail} · 耗时 ${Date.now() - started}ms`);
  }
  const countsText = Object.entries(counts).map(([state,count]) => `${icons[state]} ${count}`).join(' · ');
  log(`📊 账号 ${index} 汇总 · ${countsText} · 耗时 ${Date.now() - at}ms`);
  return {account: index, details, duplicate, ...counts, stopped, blocked,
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
  const childEnv = Object.fromEntries(Object.entries(env).filter(([key]) => ![task.accountEnv, 'DAILY_ACCOUNTS', 'DAILY_OPTIONS', 'V2EX_PROXY'].includes(key)));
  for (const file of new Set(candidates)) {
    if (!fs.existsSync(file)) continue;
    const result = spawnSync(process.execPath, ['-e', code, file, task.title], {
      input: body, stdio: ['pipe', 'ignore', 'ignore'], timeout: 20000, env: childEnv,
    });
    return result.status === 0 ? '已发送' : '通知发送失败';
  }
  return '通知模块不可用';
}

async function main(env = process.env, transport = createTransport, delay = wait, notify = panelNotify,
                    random = qinglongRandomText, authOnly = process.argv.includes('--auth-check')) {
  const started = Date.now();
  const oldRows = legacyRows(env);
  let dry = env.V2EX_DRY_RUN !== undefined ? env.V2EX_DRY_RUN !== '0' : Boolean(oldRows.length && env.DAILY_DRY_RUN === '1');
  let settings, accounts = [], problem = '';
  try {
    if (env.V2EX_DRY_RUN !== undefined) dry = booleanFlag(env, 'V2EX_DRY_RUN', '0');
    settings = authOnly ? {authOnly: true} : {checkin: booleanFlag(env, 'V2EX_CHECKIN', '1'), browse: booleanFlag(env, 'V2EX_BROWSE', '0'),
      topics: maxSetting(env, 'V2EX_TOPIC_COUNT', 8), limit: maxSetting(env, 'V2EX_MAX_VISIT_COUNT', 80),
      directory: path.resolve(env.V2EX_STATE_DIR || path.join(__dirname, '.v2ex-state'))};
    if (!authOnly && !settings.checkin && !settings.browse) throw new Error('签到和浏览不能同时关闭');
    accounts = loadAccounts(env, oldRows);
    if (!accounts.length) throw new Error('请配置 V2EX_COOKIE 或旧聚合中的 V2EX 行');
  } catch (error) { problem = error.message; }
  log(`📋 ${task.title} · 开始时间 ${new Date(started).toISOString()} · ${dry ? '断网预演' : authOnly ? '只读账号检查' : '正式执行'} · 账号数 ${accounts.length}`);
  const results = [];
  if (problem) log('❌ 配置 · ' + problem);
  else {
    const seen = new Set();
    let stopped = false;
    for (const [index, row] of accounts.entries()) {
      const result = await accountRun(index + 1, row, accounts.length, settings, seen, dry, transport, delay, stopped);
      stopped ||= result.stopped;
      results.push(result);
      log(`📊 账号进度 ${index + 1}/${accounts.length} (${(100 * (index + 1) / accounts.length).toFixed(1)}%)`);
    }
  }
  const failed = results.filter(row => row.failed > 0 || row.blocked).length;
  const dupes = results.filter(row => row.duplicate).length;
  const passed = results.length - failed - dupes;
  const success = dry ? 0 : passed;
  const status = problem ? 'configuration-error' : failed ? passed ? 'partial-failure' : 'failure' : dry ? 'dry-run' : 'success';
  const totals = Object.fromEntries(Object.keys(icons).map(key => [key, results.reduce((sum, row) => sum + row[key], 0)]));
  const lines = [`📊 ${task.title} · ${status} · 账号 ${accounts.length} · 成功 ${success} · 失败 ${failed} · 重复跳过 ${dupes} · 预演 ${dry ? passed : 0}`,
    Object.entries(totals).map(([state, count]) => `${icons[state]} ${count}`).join(' · '),
    ...results.filter(row => row.details.length).map(row => `账号 ${row.account} · ${row.details.join(' · ')}`)];
  const {text: footer} = await random({dryRun: dry || Boolean(problem), timeoutMs: 3000});
  const notification = await notify(env, [...lines, footer].join('\n'), dry);
  for (const line of lines) log(line);
  const elapsedMs = Date.now() - started;
  log(`🏁 完成 · 耗时 ${elapsedMs}ms · 通知 ${notification}`);
  const exitCode = problem || failed ? 1 : 0;
  console.log('TASK_SUMMARY=' + JSON.stringify({status, catalogId: '705cf315f5da6907', mode: dry ? 'dry-run' : 'live', accounts: accounts.length,
    success, failed, duplicatesSkipped: dupes, dryRun: dry, tasks: totals, results, notification, exitCode, elapsedMs}));
  console.log(footer);
  return exitCode;
}

if (require.main === module) {
  main().then(code => { process.exitCode = code; }).catch(() => { process.exitCode = 1; });
}
module.exports = {main};
