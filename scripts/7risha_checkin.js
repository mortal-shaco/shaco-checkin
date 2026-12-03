// name: 七日杀中文网每日签到
// cron: * * * * *
// qinglong-notification-tasks: 每日签到
// 来源 Crack22/loon-plugins，loon-7risha/7risha_checkin.js、7risha_cookie.js
// 上游许可 MIT。保留原始署名，原始文件未附其他版权声明。
/*
MIT License
Copyright (c) Crack22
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
// RISHA_COOKIE 每个非空行填写一个完整 Cookie，兼容 risha_cookie。
// 浏览器登录 https://www.7risha.com 后打开 /sign，在开发者工具的网络面板
// 找到该站请求，复制请求头 Cookie（包含 wordpress_logged_in_ 登录字段）。
// RISHA_NAME 可填写本地账号备注，兼容 risha_name。按非空 Cookie 行的账号顺序填写，允许留空行。
// 默认每天本地时间 08:30 起一小时内执行，成功后当天不重复执行。
// RISHA_TIME_ENABLED=true，RISHA_TIME_MODE=fixed/random，搭配 RISHA_TIME=09:30
// 或 RISHA_TIME_RANGE=08:00-10:00。兼容同名小写 risha_time_* 变量。
// RISHA_MANUAL_RUN=true 忽略时间窗口和当日完成记录，仍由服务端判断已签到。
// RISHA_DRY_RUN=1 完全断网且不写状态，通知摘要仅本地展示。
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
const { validateHeaderValue } = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { spawn } = require('node:child_process');
const TITLE = '七日杀中文网每日签到';
const TASK = '每日签到';
const SIGN_URL = 'https://www.7risha.com/wp-content/themes/LightSNS/module/action/sign.php';
const SIGN_BODY = 'sign=1';
const NOTIFY_STATES = new Set(['success', 'partial-failure', 'failure', 'configuration-error']);
const OUTCOME_LABEL = { success: '成功', already_complete: '已完成', skipped: '跳过', failed: '失败' };
const OUTCOME_ICON = { success: '✅', already_complete: '☑️', skipped: '⏭️', failed: '❌' };
class TaskError extends Error {}
const env = process.env;
const enabled = value => /^(1|true|yes|on)$/i.test(value || '');
const setting = (name, fallback = '') => env[name] ?? env[name.toLowerCase()] ?? fallback;
const dryRun = enabled(env.RISHA_DRY_RUN);
const start = Date.now();
const mode = dryRun ? 'dry-run' : 'live';
const timestamp = () => new Date().toLocaleTimeString('zh-CN', { hourCycle: 'h23' });
const log = message => console.log(`[${timestamp()}] ${message}`);
const elapsed = since => `${((Date.now() - since) / 1000).toFixed(2)}秒`;
function localDay() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
}
function parseTime(value) {
  const match = /^(\d{1,2}):(\d{1,2})$/.exec(value.trim());
  if (!match || +match[1] > 23 || +match[2] > 59) return null;
  return +match[1] * 60 + +match[2];
}
function targetMinute(day) {
  if (!enabled(setting('RISHA_TIME_ENABLED'))) return 510;
  const mode = setting('RISHA_TIME_MODE').trim();
  if (mode === 'fixed') return parseTime(setting('RISHA_TIME')) ?? 510;
  if (mode === 'random') {
    const range = setting('RISHA_TIME_RANGE').trim();
    const parts = range.split('-');
    if (parts.length === 2) {
      const first = parseTime(parts[0]);
      const last = parseTime(parts[1]);
      if (first !== null && last !== null && last > first) {
        // 当日稳定的伪随机时间，所有账号共用同一时间，重启不会重新选时。
        const hash = crypto.createHash('sha256').update(`${day}|${range}|7risha`).digest();
        return first + hash.readUInt32BE(0) % (last - first + 1);
      }
    }
  }
  log('时间配置无效，使用默认 08:30');
  return 510;
}
function signOptions(cookie) {
  try { validateHeaderValue('Cookie', cookie); }
  catch { throw new TaskError('Cookie 格式无效，请复制完整请求头字段值'); }
  if (/[\x00-\x1f\x7f]/.test(cookie) || !/(?:^|;\s*)wordpress_logged_in_[^=;\s]+=[^;\s]+/.test(cookie)) {
    throw new TaskError('Cookie 格式无效，缺少非空的 WordPress 登录字段');
  }
  return {
    method: 'POST',
    headers: {
      Cookie: cookie,
      'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
      Referer: 'https://www.7risha.com/sign',
      'X-Requested-With': 'XMLHttpRequest',
      'Content-Type': 'application/x-www-form-urlencoded',
      'Content-Length': Buffer.byteLength(SIGN_BODY)
    }
  };
}
function requestSign(options) {
  return new Promise((resolve, reject) => {
    const request = https.request(SIGN_URL, options, response => {
      let size = 0;
      const chunks = [];
      response.on('data', chunk => {
        size += chunk.length;
        if (size > 65536) {
          reject(new TaskError('响应超过大小限制'));
          request.destroy();
        } else {
          chunks.push(chunk);
        }
      });
      response.on('aborted', () => reject(new TaskError('响应传输失败')));
      response.on('error', () => reject(new TaskError('响应传输失败')));
      response.on('end', () => {
        if (response.statusCode !== 200) return reject(new TaskError('HTTP 状态异常，请检查登录态或稍后重试'));
        try { resolve(JSON.parse(Buffer.concat(chunks).toString('utf8'))); }
        catch { reject(new TaskError('响应格式异常，请检查登录态')); }
      });
    });
    const timer = setTimeout(() => {
      reject(new TaskError('签到请求超时，请稍后重试'));
      request.destroy();
    }, 15000);
    request.on('close', () => clearTimeout(timer));
    request.on('error', () => reject(new TaskError('网络请求失败，请稍后重试')));
    request.end(SIGN_BODY);
  });
}
function credentialValues(cookies) {
  const values = new Set();
  for (const cookie of cookies) {
    for (const field of cookie.split(';')) {
      const delimiter = field.indexOf('=');
      const value = field.slice(delimiter + 1).trim();
      if (!value) continue;
      values.add(value);
      let decoded = value;
      try { decoded = decodeURIComponent(value); } catch {}
      values.add(decoded);
      if (field.trimStart().startsWith('wordpress_logged_in_')) {
        const segments = decoded.split('|');
        // WordPress 的首段是用户名。其余字段可用于阻止日志泄露会话片段。
        const protectedParts = segments.length > 1 ? segments.slice(1) : decoded.split(/[&=@]/);
        for (const secret of protectedParts) {
          if (secret) values.add(secret);
        }
      }
    }
  }
  return [...values];
}
function safeIdentity(value, secrets) {
  if (typeof value !== 'string' && typeof value !== 'number') return '';
  const label = String(value);
  if (!label.trim() || label.length > 200 || /[\x00-\x1f\x7f-\x9f\u200e\u200f\u2028-\u202e\u2066-\u2069]|wordpress_logged_in_|\b(?:cookie|token|session|signature|device[_-]?id)\s*[:=]|[^\s@]+@[^\s@]+\.[^\s@]+/i.test(label)) return '';
  const compact = label.replace(/[\s().-]+/g, '');
  if (/(?:^|\D)(?:\+?86)?1[3-9]\d{9}(?!\d)|\+\d{8,15}(?!\d)/.test(compact)) return '';
  if (secrets.some(secret => label === secret || (secret.length >= 6 && label.includes(secret)))) return '';
  return label;
}
function identity(result, secrets) {
  for (const field of ['nickname', 'username', 'display_name', 'public_uid', 'uid']) {
    const label = safeIdentity(result[field] ?? result.data?.[field], secrets);
    if (label) return label;
  }
  return '';
}
function notificationSelected() {
  const setting = (env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase();
  if (/^(0|false|no|off)$/.test(setting)) return false;
  if (env.QINGLONG_NOTIFY_SCRIPTS === undefined) return enabled(setting);
  const names = ['33127dbe2f8bdda2', 'candidate.js', '7risha_checkin.js', 'checkin/7risha_checkin.js', 'scripts/7risha_checkin.js'];
  return env.QINGLONG_NOTIFY_SCRIPTS.split(/[,;\s]+/).filter(Boolean).some(selector => {
    const pattern = selector.split('*').map(part => part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*');
    return names.some(name => new RegExp(`^${pattern}$`).test(name));
  });
}
async function notify(status, body) {
  if (dryRun) return 'dry-run';
  if (!NOTIFY_STATES.has(status) || !notificationSelected()) return 'disabled';
  if (typeof QLAPI !== 'undefined' && typeof QLAPI?.systemNotify === 'function') {
    let timer;
    try {
      const timeout = new Promise((_, reject) => { timer = setTimeout(reject, 15000); });
      const result = await Promise.race([QLAPI.systemNotify(TITLE, body), timeout]);
      const code = result?.code;
      const rejected = result === false || result?.success === false || (typeof code === 'number' && code !== 0 && (code < 200 || code >= 300));
      return rejected ? 'failed' : 'sent';
    } catch {
      return 'failed';
    } finally {
      clearTimeout(timer);
    }
  }
  const directories = [env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  const modulePath = directories.map(dir => path.resolve(dir, 'sendNotify.js')).find(file => fs.existsSync(file));
  if (!modulePath) return 'unavailable';
  const notificationEnv = { ...env };
  for (const name of ['RISHA_COOKIE', 'risha_cookie', 'RISHA_NAME', 'risha_name']) delete notificationEnv[name];
  return new Promise(resolve => {
    // 通过参数传递摘要，不输出通知模块日志或异常，限制通知耗时。
    const child = spawn(process.execPath, [
      '-e', 'Promise.resolve().then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3])).then(value => { if (value === false) process.exitCode = 1; }).catch(() => process.exitCode = 1)',
      modulePath, TITLE, body
    ], { stdio: 'ignore', env: notificationEnv });
    const timer = setTimeout(() => child.kill('SIGKILL'), 15000);
    child.on('error', () => { clearTimeout(timer); resolve('failed'); });
    child.on('close', code => { clearTimeout(timer); resolve(code === 0 ? 'sent' : 'failed'); });
  });
}
function signResult(result) {
  if (!result || typeof result !== 'object' || Array.isArray(result)) throw new TaskError('签到响应无效');
  if (result.code === 8) throw new TaskError('需先在官网绑定手机号');
  if (result.code === 9) throw new TaskError('需先在官网绑定邮箱');
  if (result.code !== 1 && result.code !== 2) throw new TaskError('签到业务失败，请检查登录态并重新获取 Cookie');
  const count = result.sign_c;
  const days = typeof count === 'number' || (typeof count === 'string' && /^\d+$/.test(count.trim())) ? Number(count) : NaN;
  const total = Number.isSafeInteger(days) && days >= 0 ? `，累计签到 ${days} 天` : '';
  return result.code === 1
    ? { outcome: 'success', marker: 'SIGN_SUCCESS', detail: `签到成功${total}` }
    : { outcome: 'already_complete', marker: 'ALREADY_COMPLETE', detail: `今日已签到${total}` };
}
function saveState(state, key, day, stateFile, lockPath) {
  const temporary = path.join(lockPath, 'state.json');
  try {
    fs.writeFileSync(temporary, JSON.stringify({ ...state, [key]: day }), { flag: 'wx', mode: 0o600 });
    fs.renameSync(temporary, stateFile);
    state[key] = day;
    return true;
  } catch {
    return false;
  } finally {
    try { fs.unlinkSync(temporary); } catch {}
  }
}
async function main() {
  console.log(`========== ${TITLE} ==========`);
  log(`开始时间 ${new Date(start).toLocaleString('zh-CN')} | 模式 ${mode}`);
  const cookies = (env.RISHA_COOKIE?.trim() || env.risha_cookie || '').split(/\r?\n/).map(line => line.trim()).filter(Boolean);
  const aliases = setting('RISHA_NAME').split(/\r?\n/);
  const secrets = credentialValues(cookies);
  const results = [];
  log(`账号数量 ${cookies.length}`);
  let lockPath;
  let locked = false;
  let configurationError;
  const configurationStart = Date.now();
  log('阶段 1 参数与调度检查开始');
  try {
    if (!cookies.length) throw new TaskError('配置错误，请设置 RISHA_COOKIE，每个非空行一个账号');
    const stateFile = env.RISHA_STATE_FILE || path.join(__dirname, '.7risha-state.json');
    const state = Object.create(null);
    if (!dryRun) {
      lockPath = `${stateFile}.lock`;
      try { fs.mkdirSync(lockPath, { mode: 0o700 }); locked = true; }
      catch { throw new TaskError('无法获取状态锁，请检查并发任务或异常退出遗留锁'); }
      try {
        const stored = JSON.parse(fs.readFileSync(stateFile, 'utf8'));
        if (!stored || typeof stored !== 'object' || Array.isArray(stored)) throw new Error();
        Object.assign(state, stored);
      } catch (error) {
        if (error.code !== 'ENOENT') throw new TaskError('无法读取签到状态，请检查状态文件');
      }
    }
    const day = localDay();
    const target = targetMinute(day);
    const now = new Date();
    const minute = now.getHours() * 60 + now.getMinutes();
    const manual = enabled(setting('RISHA_MANUAL_RUN')) || enabled(env.manualRun);
    log(`调度目标 ${String(Math.floor(target / 60)).padStart(2, '0')}:${String(target % 60).padStart(2, '0')}，窗口60分钟，手动模式${manual ? '开启' : '关闭'}`);
    log(`阶段 1 参数与调度检查完成，耗时${elapsed(configurationStart)}`);
    const inWindow = minute >= target && minute < target + 60;
    for (const [index, cookie] of cookies.entries()) {
      const accountStart = Date.now();
      const key = crypto.createHash('sha256').update(cookie).digest('hex');
      const account = `账号 ${index + 1}`;
      const alias = safeIdentity(aliases[index]?.trim(), secrets);
      const stage = `阶段 2.${index + 1} ${account} ${TASK}`;
      let result;
      log(`${stage}开始${alias ? `（备注 ${alias}）` : ''}`);
      try {
        const options = signOptions(cookie);
        if (dryRun) {
          result = { outcome: 'success', marker: 'DRY_RUN_OK', detail: '签到请求参数预检通过，未发起请求或读写状态' };
        } else if (!manual && (state[key] === day || !inWindow)) {
          result = { outcome: 'skipped', detail: state[key] === day ? '本地已记录今日完成' : '当前处于签到时间窗口外' };
        } else {
          log(`${account} 提交签到请求`);
          const response = await requestSign(options);
          if (response && typeof response === 'object') {
            const label = identity(response, secrets);
            if (label) log(`${account} 官方账号身份 ${label}`);
          }
          result = signResult(response);
          if (!saveState(state, key, day, stateFile, lockPath)) {
            result = { outcome: 'failed', detail: `${result.detail}，本地完成状态保存失败` };
          }
        }
      } catch (error) {
        result = { outcome: 'failed', detail: error instanceof TaskError ? error.message : '账号执行失败，请检查配置或稍后重试' };
      }
      results.push(result);
      const { outcome, marker, detail } = result;
      log(`${account} ${OUTCOME_ICON[outcome]} ${marker ? `${marker} ` : ''}${detail}`);
      const counts = Object.entries(OUTCOME_LABEL).map(([status, label]) => `${label}${Number(outcome === status)}`).join(' ');
      log(`${stage}结束 | 总任务1 ${counts} | 耗时 ${elapsed(accountStart)}`);
    }
  } catch (error) {
    configurationError = error instanceof TaskError ? error.message : '任务配置或本地状态异常';
    log(`❌ 阶段 1 参数与调度检查异常，耗时${elapsed(configurationStart)} | ${configurationError}`);
  } finally {
    if (locked) { try { fs.rmdirSync(lockPath); } catch { log('⚠️ 状态锁清理失败'); } }
  }
  return { accounts: cookies.length, results, configurationError };
}
async function finish(accounts, results, configurationError) {
  const daily = { success: 0, already_complete: 0, skipped: 0, failed: 0 };
  for (const result of results) daily[result.outcome]++;
  const stats = {
    accounts, success: daily.success + daily.already_complete, failed: daily.failed, skipped: daily.skipped,
    tasks: { total: results.length, success: daily.success, alreadyComplete: daily.already_complete, skipped: daily.skipped, failed: daily.failed },
    mode,
    task_details: { [TASK]: daily }
  };
  if (configurationError) stats.configurationError = true;
  const failed = daily.failed > 0 || Boolean(configurationError);
  stats.status = configurationError ? 'configuration-error' : failed ? (stats.success ? 'partial-failure' : 'failure') : dryRun ? 'dry-run' : stats.skipped === accounts ? 'skipped' : 'success';
  const unprocessed = accounts - results.length;
  const lines = [
    `账号总数${accounts}，成功${stats.success}，失败${stats.failed}，跳过${stats.skipped}${unprocessed ? `，未执行${unprocessed}` : ''}`,
    `子任务统计 ${TASK} 总数${results.length} 成功${daily.success} 已完成${daily.already_complete} 跳过${daily.skipped} 失败${daily.failed}`
  ];
  if (configurationError) lines.push(`配置失败：${configurationError}`);
  results.forEach(({ outcome, detail }, index) => lines.push(`账号 ${index + 1} ${OUTCOME_LABEL[outcome]}：${detail}`));
  process.exitCode = failed ? 1 : 0;
  const notificationStart = Date.now();
  log('阶段 3 汇总与通知开始');
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dryRun, timeoutMs: 3000});
  try { stats.notification = await notify(stats.status, (lines.join('\n') + '\n' + _qlRunFooter)); }
  catch { stats.notification = 'failed'; }
  if (stats.notification === 'failed') log('⚠️ 通知发送失败，保留业务退出码');
  if (stats.notification === 'unavailable') log('⚠️ 未发现青龙通知接口或模块，保留业务退出码');
  log(`阶段 3 汇总与通知完成，耗时${elapsed(notificationStart)}`);
  console.log('----------------------------------------');
  for (const line of lines) log(line);
  log(`完成时间 ${new Date().toLocaleString('zh-CN')} | 总耗时 ${elapsed(start)} | 通知 ${stats.notification} | 最终状态 ${stats.status}`);
  console.log(`TASK_SUMMARY=${JSON.stringify(stats)}`);
  console.log(_qlRunFooter);
}
main().then(
  ({ accounts, results, configurationError }) => finish(accounts, results, configurationError),
  () => finish(0, [], '未预期的运行错误')
);
