// name: 青瓷签到与会话保活
// cron: 53 * * * *
/*
 * name: 青瓷签到与会话保活
 * cron: 25 * * * *
 * 来源: justin0406/qc-checkin / scripts/qc_sign.js
 * 原始版本: 3ebc1cc03e91f21fcf526f31e43bd587b8dcdb67，许可证 MIT。
 * 本次核对: 4285a04741052bba65405fc4e6111dda92a130c0 的 scripts/qc_sign.js 与 tests/harness.js。
 * MIT License
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 * The above copyright notice and this permission notice shall be included in all
 * copies or substantial portions of the Software.
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
 * SOFTWARE.
 *
 * Node.js >=18，无第三方业务依赖。每小时运行，超过约两小时未保活可能需要重抓。
 * 在微信打开已绑定角色的官方活动页面，抓取 api.qingcigame.com 请求 Cookie
 * （必须含 PHPSESSID）及 URL 的 app_id、page_id；通行证账号密码不能替代微信会话。
 * QC_ACCOUNTS: 每个非空行一个账号，可直接填完整 Cookie；或 app_id,page_id|完整Cookie。
 * 只拆分第一个 |，Cookie 内的 =、&、@、| 均原样保留，不用这些符号分隔账号。
 * 未指定游戏时 QC_APP_ID=39、QC_PAGE_ID=1；旧 qc_ck、qc_app=app_id|page_id 可兼容。
 * QC_ARGUMENT=app_id=58&page_id=8 覆盖游戏（对应上游 argument）；按账号前缀次优先。
 * 常见 app_id: 39 最强蜗牛、33 提灯与地下城、35 时光旅行社、58/69 仙剑、74 魔卡少女樱。
 * QC_ALLOW_BIND=1 才允许按官方 /game/my 中已有角色资料绑定；默认不修改绑定。
 * QC_DRY_RUN=1: 完全离线，不读写会话缓存、不加载通知模块，展示通知预览。
 * 缓存为本文件同目录 .qc-session-state.json（0600），可用 QC_STATE_FILE 设置绝对路径。
 * 缓存关联原始凭据摘要，更新环境 Cookie 后旧缓存自动失效；请保护缓存，勿上传仓库。
 * 每次从服务端验证签到状态；不以本地完成标记冒充成功。
 * QINGLONG_NOTIFY=auto|1|0；auto 默认选中本任务；QINGLONG_NOTIFY_SCRIPTS 可替换选择清单。
 * 通知优先使用 QLAPI.systemNotify，其不可用时查找 sendNotify.js / notify.py。
 * 每轮仅汇总一次，通知失败不影响业务退出码。
 */
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
const https = require('https');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { spawn } = require('child_process');
const E = process.env;
const DRY = E.QC_DRY_RUN === '1';
const TITLE = '青瓷签到与会话保活';
const BASE = 'https://api.qingcigame.com';
const UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.49(0x18003128) NetType/WIFI Language/zh_CN';
const stateFile = E.QC_STATE_FILE || path.join(__dirname, '.qc-session-state.json');
const started = Date.now();
// qinglong-notification-tasks: 会话保活,签到查询,签到提交,角色绑定,签到复查
const TASKS = ['会话保活', '签到查询', '签到提交', '角色绑定', '签到复查'];
const newCounts = () => ({ total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 });
const summary = {
  task: TITLE, mode: DRY ? 'dry-run' : 'live', accounts: 0,
  success: 0, failed: 0, alreadyComplete: 0, tasks: newCounts(), results: [], dryRunAccounts: 0,
  task_details: Object.fromEntries(TASKS.map(name => [name, { success: 0, already_complete: 0, skipped: 0, failed: 0 }])),
};
let state = {};
const stamp = () => new Date().toTimeString().slice(0, 8);
const log = s => console.log(`[${stamp()}] ${s}`);
class TaskError extends Error {
  constructor(message, retryable = false) {
    super(message);
    this.retryable = retryable;
  }
}
function fail(message, retryable) { throw new TaskError(message, retryable); }
const safeError = err => err instanceof TaskError ? err.message : '账号执行失败（详细异常已隐藏）';
function cookieMap(cookie) {
  const map = new Map();
  for (const part of cookie.split(';')) {
    const i = part.indexOf('=');
    if (i > 0) map.set(part.slice(0, i).trim(), part.slice(i + 1).trim());
  }
  return map;
}
function refreshCookie(cookie, headers) {
  const values = headers['set-cookie'];
  if (!values) return cookie;
  const map = cookieMap(cookie);
  let changed = false;
  for (const item of (Array.isArray(values) ? values : [values])) {
    // 把合并响应头拆成 Cookie，保留 Expires 日期中的逗号。
    for (const seg of String(item).split(/,\s*(?=[A-Za-z0-9_.%-]+\s*=)/)) {
      const match = /^\s*([A-Za-z0-9_.%-]+)\s*=\s*([^;]*)/.exec(seg);
      if (!match) continue;
      const [, name, value] = match;
      const next = value.trim();
      if ((name === 'PHPSESSID' && !next) || map.get(name) === next) continue;
      map.set(name, next);
      changed = true;
    }
  }
  return changed ? [...map].map(([k, v]) => `${k}=${v}`).join('; ') : cookie;
}
function loadState() {
  if (!path.isAbsolute(stateFile)) fail('会话缓存路径必须为绝对路径');
  if (DRY) return;
  let file;
  try {
    file = fs.openSync(stateFile, fs.constants.O_RDONLY | fs.constants.O_NOFOLLOW | fs.constants.O_NONBLOCK);
    const st = fs.fstatSync(file);
    if (!st.isFile() || (st.mode & 0o077) || (typeof process.getuid === 'function' && st.uid !== process.getuid())) {
      fail('会话缓存必须为仅本人可读写的普通文件');
    }
    const parsed = JSON.parse(fs.readFileSync(file, 'utf8'));
    if (!parsed || Array.isArray(parsed) || typeof parsed !== 'object') fail('缓存格式错误');
    state = parsed;
  } catch (err) {
    if (err.code !== 'ENOENT') fail('会话缓存读取失败，请检查权限或移除旧缓存后重新抓取');
  } finally {
    if (file !== undefined) fs.closeSync(file);
  }
}
function saveCookie(account) {
  state[account.key] = { cookie: account.cookie };
  const tmp = `${stateFile}.${process.pid}.${crypto.randomBytes(6).toString('hex')}.tmp`;
  try {
    fs.writeFileSync(tmp, JSON.stringify(state), { mode: 0o600, flag: 'wx' });
    fs.renameSync(tmp, stateFile);
  } catch (_) {
    try { fs.unlinkSync(tmp); } catch (_) {}
    fail('续期会话保存失败，请检查缓存目录权限');
  }
}
function parseAccount(line) {
  let app = E.QC_APP_ID || '39', page = E.QC_PAGE_ID || '1';
  if (E.qc_app) [app, page] = E.qc_app.split('|');
  let cookie = line;
  const i = line.indexOf('|');
  if (i >= 0 && /^\d+,\d+$/.test(line.slice(0, i))) {
    [app, page] = line.slice(0, i).split(','); cookie = line.slice(i + 1).trim();
  }
  const args = new URLSearchParams(E.QC_ARGUMENT || '');
  app = args.get('app_id') || app; page = args.get('page_id') || page;
  if (!/^\d+$/.test(app) || !/^\d+$/.test(page)) fail('游戏参数必须是数字');
  if (/[\r\n\x00-\x1f\x7f]/.test(cookie) || !cookieMap(cookie).get('PHPSESSID')) fail('Cookie 格式错误或缺少 PHPSESSID，请重新从微信活动页获取');
  const key = crypto.createHash('sha256').update(`${app}\n${page}\n${cookie}`).digest('hex');
  const secrets = new Set(cookieMap(cookie).values());
  const saved = state[key];
  if (!DRY && saved && typeof saved.cookie === 'string' && !/[\r\n\x00-\x1f\x7f]/.test(saved.cookie) && cookieMap(saved.cookie).get('PHPSESSID')) cookie = saved.cookie;
  for (const value of cookieMap(cookie).values()) secrets.add(value);
  return { app, page, cookie, key, secrets };
}
function request(account, method, endpoint, body) {
  if (DRY) return Promise.reject(new TaskError('离线模式禁止请求'));
  return new Promise((resolve, reject) => {
    let finished = false;
    const done = (err, data) => { if (finished) return; finished = true; clearTimeout(timer); err ? reject(err) : resolve(data); };
    const payload = body ? JSON.stringify(body) : null;
    const headers = {
      'User-Agent': UA, Accept: 'application/json, text/javascript, */*; q=0.01',
      'X-Requested-With': 'XMLHttpRequest', Origin: 'https://h5.qingcigame.com',
      Referer: `https://h5.qingcigame.com/package/template/enter1h15sds6myo?app_id=${account.app}`,
      Cookie: account.cookie,
    };
    if (payload) { headers['Content-Type'] = 'application/json'; headers['Content-Length'] = Buffer.byteLength(payload); }
    const timer = setTimeout(() => { done(new TaskError('请求超时', true)); req?.destroy(); }, 15000);
    let req;
    try {
      req = https.request(BASE + endpoint, { method, headers }, res => {
        if (res.statusCode !== 200) {
          const err = isAuthCode(res.statusCode) ? sessionExpired() : new TaskError(
            `HTTP ${res.statusCode} 请求失败`, res.statusCode >= 500 || res.statusCode === 429 || res.statusCode === 408,
          );
          done(err);
          res.destroy();
          return;
        }
        let size = 0; const chunks = [];
        res.on('data', chunk => {
          size += chunk.length;
          if (size > 1048576) { done(new TaskError('响应过大')); res.destroy(); } else chunks.push(chunk);
        });
        res.on('error', () => done(new TaskError('响应读取失败', true)));
        res.on('end', () => {
          if (finished) return;
          let json;
          try { json = JSON.parse(Buffer.concat(chunks).toString('utf8')); } catch (_) { return done(new TaskError('响应不是有效 JSON', true)); }
          if (!json || typeof json !== 'object' || Array.isArray(json)) return done(new TaskError('响应结构异常', true));
          try {
            if (!isAuthFailure(json) && (json.code === 200 || !endpoint.startsWith('/game/my?'))) {
              const updated = refreshCookie(account.cookie, res.headers);
              if (updated !== account.cookie) {
                account.cookie = updated;
                for (const value of cookieMap(updated).values()) account.secrets.add(value);
                saveCookie(account);
              }
            }
          } catch (_) { return done(new TaskError('续期会话保存失败，请检查缓存目录权限')); }
          done(null, json);
        });
      });
      req.on('error', () => done(new TaskError('网络连接失败', true)));
      if (payload) req.write(payload);
      req.end();
    } catch (_) { done(new TaskError('请求配置无效')); }
  });
}
const isAuthCode = code => [401, 403, '401', '403'].includes(code);
function isAuthFailure(json) {
  return json.code !== 200 && (isAuthCode(json.code) ||
    (typeof json.message === 'string' && /(?:未登录|(?:先|重新)登录|登录(?:失效|超时|过期)|会话(?:失效|超时|过期)|鉴权失败|授权失败|unauthenticated|unauthorized)/i.test(json.message)));
}
function needsRoleBinding(json) {
  if (json.code === 200 || isAuthFailure(json) || typeof json.message !== 'string') return false;
  const message = json.message.trim();
  if (/(?:无需|不需要|不必)绑定角色/.test(message)) return false;
  return message === '绑定角色' || /(?:请(?:先)?|需要|需先|必须|尚未|还未|未完成|未|没有)绑定角色|绑定角色(?:之后|后|才能)/.test(message);
}
const sessionExpired = () => new TaskError('会话已失效，请在微信打开官方活动页并重新获取 Cookie');
function business(json, label) {
  if (isAuthFailure(json)) throw sessionExpired();
  if (json.code !== 200) fail(`${label}业务未成功，请检查游戏参数或稍后重试`,
    json.code === 429 || (Number.isInteger(json.code) && json.code >= 500 && json.code < 600));
  return json.data;
}
function getStatus(account, user) {
  const query = new URLSearchParams({ game_id: String(user.game_id || account.app), role_id: String(user.role_id || ''), app_id: account.app });
  return request(account, 'GET', '/game/sign/list?' + query).then(j => {
    const data = business(j, '签到查询');
    return { signed: signedValue(data?.is_get), sign_total: data?.sign_total };
  });
}
function signedValue(value) {
  const normalized = typeof value === 'string' ? value.toLowerCase() : value;
  if ([true, 1, '1', 'true'].includes(normalized)) return true;
  if ([false, 0, '0', 'false'].includes(normalized)) return false;
  fail('签到状态字段异常，无法确认结果', true);
}
function signTotal(data) {
  const value = data.sign_total;
  if ((typeof value === 'number' || typeof value === 'string') && /^\d{1,9}$/.test(String(value))) return Number(value);
  return null;
}
const daysText = days => days === null ? '' : `，累计签到 ${days} 天`;
// 按原样显示安全的官方身份字段；包含敏感内容时尝试下一个身份字段。
function identity(user, account) {
  const secrets = [...account.secrets, user.token, user.access_token, user.session, user.session_id, user.sessionId,
    user.phone, user.phone_number, user.mobile, user.mobile_phone, user.device_id, user.deviceId];
  for (const value of [user.nickname, user.username, user.display_name, user.role_name, user.public_uid, user.uid, user.user_id]) {
    if (typeof value !== 'string' && typeof value !== 'number') continue;
    const text = String(value);
    if (!text.trim() || /[\x00-\x1f\x7f-\x9f\u2028\u2029]|(?:^|\D)1[3-9]\d{9}(?!\d)|(?:Cookie|Token|PHPSESSID|设备标识)\s*[:=]/i.test(text)) continue;
    if (secrets.some(secret => (typeof secret === 'string' || typeof secret === 'number') && String(secret) &&
      (text === String(secret) || (String(secret).length >= 8 && text.includes(String(secret)))))) continue;
    return text;
  }
  return '';
}
async function runAccount(line, index, configError) {
  const start = Date.now();
  const counts = newCounts();
  const outcomes = {};
  let stageNumber = 0;
  const count = (name, outcome) => {
    counts.total++;
    counts[outcome === 'already_complete' ? 'alreadyComplete' : outcome]++;
    if (Object.hasOwn(summary.task_details, name)) outcomes[name] = outcome;
  };
  async function stage(name, action) {
    const t = Date.now();
    const n = ++stageNumber;
    log(`账号 ${index} · 阶段 ${n} ${name} 开始`);
    try {
      const result = await action();
      count(name, 'success');
      log(`✅ 账号 ${index} · 阶段 ${n} ${name} 完成，耗时 ${Date.now() - t}ms`);
      return result;
    } catch (err) {
      count(name, 'failed');
      log(`❌ 账号 ${index} · 阶段 ${n} ${name} 失败，耗时 ${Date.now() - t}ms。${safeError(err)}`);
      throw err;
    }
  }
  function omitted(name, outcome, detail) {
    count(name, outcome);
    const icon = outcome === 'already_complete' ? '☑️' : '⏭️';
    log(`${icon} 账号 ${index} · 阶段 ${++stageNumber} ${name}，${detail}，耗时 0ms`);
  }
  let signState = '';
  let signDays = null;
  let reason = '';
  let status = 'failure';
  try {
    const account = await stage('校验账号配置', () => {
      if (configError) throw configError;
      return parseAccount(line);
    });
    if (DRY) {
      await stage('离线预演', () => { log(`⏭️ 游戏 ${account.app}，页面 ${account.page}；计划保活、查询、按需签到及复查；绑定${E.QC_ALLOW_BIND === '1' ? '已启用' : '已禁用'}；未联网、未写缓存`); });
      status = 'dry-run';
      summary.dryRunAccounts++;
    } else {
      const user = await stage('会话保活', async () => {
        const data = business(await request(account, 'GET', `/game/my?game_id=${account.app}&page_id=${account.page}`), '会话刷新');
        if (!data?.user_info?.user_id) fail('缺少活动用户身份，请重新在微信打开官方活动页');
        const display = identity(data.user_info, account);
        if (display) log(`账号 ${index} 官方身份：${display}`);
        return data.user_info;
      });
      const before = await stage('签到查询', () => getStatus(account, user));
      signDays = signTotal(before);
      if (before.signed) {
        status = 'already-complete';
        signState = '今日已签到';
        omitted('签到提交', 'already_complete', signState + daysText(signDays));
        summary.alreadyComplete++;
      } else {
        signState = '提交前未签到';
        log(`账号 ${index} ${signState}${daysText(signDays)}`);
        const payload = { app_id: account.app, page_id: account.page, game_id: user.game_id || account.app };
        await stage('签到提交', async () => {
          let response = await request(account, 'POST', '/game/sign/record', payload);
          if (needsRoleBinding(response)) {
            if (E.QC_ALLOW_BIND !== '1') fail('需要绑定角色：默认禁止自动修改，请在官方页面绑定后重试，或显式启用 QC_ALLOW_BIND');
            await stage('角色绑定', async () => {
              if (!user.account || !user.role_id || !user.server_id || !user.role_name) fail('角色资料不完整，禁止绑定');
              business(await request(account, 'POST', '/game/binds', {
                account: user.account, page_id: account.page, game_id: payload.game_id, role_id: user.role_id,
                role_name: user.role_name, server_id: user.server_id, server_name: user.server_name,
                type: 'android', platform: user.platform || 'android', extra: user.extra || '{}',
              }), '角色绑定');
            });
            log(`账号 ${index} 已按显式开关完成角色绑定，正在重新提交签到`);
            response = await request(account, 'POST', '/game/sign/record', payload);
          }
          business(response, '签到提交');
        });
        if (!outcomes['角色绑定']) omitted('角色绑定', 'skipped', '无需绑定');
        signState = '签到已提交，等待官方确认';
        await stage('签到复查', async () => {
          for (let i = 0; i < 2; i++) {
            if (i) await new Promise(resolve => setTimeout(resolve, 1200));
            let after;
            try {
              after = await getStatus(account, user);
            } catch (err) {
              if (i || !(err instanceof TaskError && err.retryable)) throw err;
              log(`⚠️ 账号 ${index} 首次复查失败，稍后再查询一次。${safeError(err)}`);
              continue;
            }
            signDays = signTotal(after);
            if (after.signed) {
              signState = '签到成功，已由官方状态确认';
              log(`✅ 账号 ${index} ${signState}${daysText(signDays)}`);
              return;
            }
            signState = '复查显示尚未签到';
            log(`⚠️ 账号 ${index} 第 ${i + 1} 次${signState}${daysText(signDays)}`);
          }
          fail('签到未生效，不能确认成功');
        });
        status = 'success';
      }
      summary.success++;
    }
  } catch (err) {
    reason = safeError(err);
    summary.failed++;
  }
  for (const name of TASKS) {
    if (!outcomes[name]) {
      const detail = status === 'dry-run' ? '离线预演' : status === 'already-complete' ? '今日已签到' : '前置步骤未完成';
      omitted(name, 'skipped', detail);
    }
    summary.task_details[name][outcomes[name]]++;
  }
  for (const k of Object.keys(counts)) summary.tasks[k] += counts[k];
  summary.results.push({ account: index, status, ...counts, ...(signState && { signState, signDays }), ...(reason && { reason }), durationMs: Date.now() - start });
  log(`账号 ${index} 统计：总任务 ${counts.total}，成功 ${counts.success}，已完成 ${counts.alreadyComplete}，跳过 ${counts.skipped}，失败 ${counts.failed}，耗时 ${Date.now() - start}ms`);
}
function notifySelected() {
  const sw = (E.QINGLONG_NOTIFY || 'auto').toLowerCase();
  if (['0', 'false', 'no', 'off'].includes(sw)) return false;
  if (['1', 'true', 'yes', 'on'].includes(sw)) return true;
  if (E.QINGLONG_NOTIFY_SCRIPTS === undefined) return true;
  const names = ['17218a3f4a2a30a6', 'qc_sign.js', 'candidate.js', 'scripts/qc_sign.js', path.basename(__filename)];
  return E.QINGLONG_NOTIFY_SCRIPTS.split(/[,;\s]+/).filter(Boolean).some(pattern => {
    const regex = new RegExp('^' + pattern.split('*').map(p => p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*') + '$');
    return names.some(n => regex.test(n));
  });
}
function taskLine(name) {
  const data = summary.task_details[name];
  return `${name}：成功 ${data.success}，已完成 ${data.already_complete}，跳过 ${data.skipped}，失败 ${data.failed}`;
}
function notificationBody(configError) {
  const lines = [
    `账号总数 ${summary.accounts}，成功 ${summary.success}，其中已签到 ${summary.alreadyComplete}，失败 ${summary.failed}，离线预演 ${summary.dryRunAccounts}。状态 ${summary.status}`,
    ...TASKS.map(taskLine),
  ];
  if (configError && !summary.accounts) lines.push(safeError(configError));
  for (const result of summary.results) {
    const details = [result.signState && result.signState + daysText(result.signDays), result.reason].filter(Boolean);
    if (details.length) lines.push(`账号 ${result.account}：${details.join('。')}`);
  }
  return lines.join('\n');
}
function childNotify(command, args, body) {
  return new Promise(resolve => {
    let child;
    let done = false;
    const finish = status => { if (!done) { done = true; clearTimeout(timer); resolve(status); } };
    const timer = setTimeout(() => { child?.kill('SIGKILL'); finish('failed'); }, 20000);
    try {
      const env = Object.fromEntries(Object.entries(E).filter(([key]) => !/^qc_/i.test(key)));
      child = spawn(command, args, { stdio: ['pipe', 'ignore', 'ignore'], env });
      child.on('error', () => finish('unavailable'));
      child.on('exit', code => finish(code === 0 ? 'sent' : code === 2 ? 'unavailable' : 'failed'));
      child.stdin.on('error', () => {});
      child.stdin.end(JSON.stringify({ title: TITLE, body }));
    } catch (_) { finish('unavailable'); }
  });
}
async function notify(body) {
  if (!notifySelected()) return 'disabled';
  if (DRY) {
    log(`通知预览：${TITLE}（离线免发送）`);
    for (const line of body.split('\n')) log(line);
    return 'dry-run-preview';
  }
  if (typeof globalThis.QLAPI?.systemNotify === 'function') {
    let timer;
    try {
      return await Promise.race([
        Promise.resolve().then(() => globalThis.QLAPI.systemNotify({ title: TITLE, content: body })).then(value => value === false ? 'failed' : 'sent'),
        new Promise(resolve => { timer = setTimeout(() => resolve('failed'), 20000); }),
      ]);
    } finally { clearTimeout(timer); }
  }

  // 模块无法加载时继续查找。已经调用发送接口后不重复发送。
  const dirs = new Set([E.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean).map(dir => path.resolve(dir)));
  const js = `
    let notifier;
    try { notifier = require(process.argv[1]); } catch (_) { process.exit(2); }
    if (typeof notifier?.sendNotify !== 'function') process.exit(2);
    const { title, body } = JSON.parse(require('fs').readFileSync(0, 'utf8'));
    Promise.resolve().then(() => notifier.sendNotify(title, body)).then(value => {
      process.exitCode = value === false ? 1 : 0;
    }).catch(() => { process.exitCode = 1; });`;
  for (const dir of dirs) {
    const file = path.join(dir, 'sendNotify.js');
    if (!fs.existsSync(file)) continue;
    const result = await childNotify(process.execPath, ['-e', js, file], body);
    if (result !== 'unavailable') return result;
  }
  const py = `import sys, json, importlib.util
try:
    file = sys.argv[1]
    if file:
        spec = importlib.util.spec_from_file_location('notify', file)
        notifier = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(notifier)
    else:
        import notify as notifier
    send = notifier.send
    if not callable(send):
        sys.exit(2)
except Exception:
    sys.exit(2)
message = json.load(sys.stdin)
if send(message['title'], message['body']) is False:
    sys.exit(1)`;
  for (const file of ['', ...[...dirs].map(dir => path.join(dir, 'notify.py')).filter(file => fs.existsSync(file))]) {
    const result = await childNotify('python3', ['-c', py, file], body);
    if (result !== 'unavailable') return result;
  }
  return 'unavailable-or-failed';
}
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

(async function main() {
  console.log(`========== ${TITLE} ==========`);
  log(`开始时间：${new Date(started).toISOString()}；模式：${summary.mode}`);
  const lines = (E.QC_ACCOUNTS?.trim() || E.qc_ck || '').split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  summary.accounts = lines.length;
  log(`账号数量：${lines.length}`);
  let configError;
  try {
    if (!lines.length) fail('缺少 QC_ACCOUNTS，请从微信活动页获取会话');
    loadState();
  } catch (err) {
    configError = err;
    log(`❌ 运行配置错误。${safeError(err)}`);
  }
  for (let i = 0; i < lines.length; i++) await runAccount(lines[i], i + 1, configError);
  if (configError) summary.status = 'configuration-error';
  else if (summary.failed) summary.status = summary.success || summary.dryRunAccounts ? 'partial-failure' : 'failure';
  else summary.status = DRY ? 'dry-run' : 'success';
  process.exitCode = summary.failed || configError ? 1 : 0;

  const {text: footer} = await qinglongRandomText({dryRun: DRY || Boolean(configError), timeoutMs: 3000});
  const body = notificationBody(configError) + '\n' + footer;
  try { summary.notification = await notify(body); } catch (_) { summary.notification = 'failed'; }
  if (['failed', 'unavailable-or-failed'].includes(summary.notification)) log('⚠️ 青龙通知不可用或发送失败，保留业务退出码');
  summary.durationMs = Date.now() - started; summary.finishedAt = new Date().toISOString();
  console.log('----------------------------------------');
  log(`任务统计：账号 ${summary.accounts}，成功 ${summary.success}，已签到 ${summary.alreadyComplete}，失败 ${summary.failed}；子任务 ${JSON.stringify(summary.tasks)}`);
  for (const name of TASKS) log(taskLine(name));
  log(`总耗时 ${summary.durationMs}ms；完成时间 ${summary.finishedAt}；通知 ${summary.notification}；最终状态 ${summary.status}`);
  console.log('TASK_SUMMARY=' + JSON.stringify(summary));
  console.log(footer);
})();
