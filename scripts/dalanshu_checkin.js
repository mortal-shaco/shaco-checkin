// name: 大蓝树每日签到
// cron: 24 9 * * *
// qinglong-notification-tasks: 每日签到
// SPDX-License-Identifier: GPL-3.0-only
/**
 * @author fmz200
 * @function 大蓝树每日签到
 * @since 2026-08-03 22:30:00
 * 来源：fmz200/wool_scripts，Scripts/dalanshu/dalanshu_checkin.js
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


const fs = require('node:fs');
const { validateHeaderValue } = require('node:http');
const https = require('node:https');
const path = require('node:path');

const NAME = '大蓝树每日签到';
const TASK = '每日签到';
const CATALOG_ID = '8ddb25965a21948f';
const AUTH_ENV = 'fmz200_dalanshu_authorization';
const CHECKIN_URL = 'https://dalanshu.top/api/v1/me/checkin';
const REQUEST_TIMEOUT_MS = 15_000;
const MAX_RESPONSE_BYTES = 64 * 1024;
const ENABLED = new Set(['1', 'true', 'yes', 'on']);
const SCRIPT_DIRS = ['/ql/data/scripts', '/ql/scripts'];
const OUTCOMES = {
  success: ['✅', '成功'],
  already_complete: ['☑️', '已完成'],
  skipped: ['⏭️', '跳过'],
  failed: ['❌', '失败'],
};

const DRY_RESPONSES = new Map([
  ['success', [200, '{"code":0,"data":{"awarded_xp":5,"total_xp":120,"level":3,"nickname":"模拟昵称"}}']],
  ['already', [400, '{"code":400,"msg":"今日已签到"}']],
  ['already-ok', [200, '{"code":0,"already":true}']],
  ['invalid-response', [200, '<html>invalid response</html>']],
  ['missing-reward', [200, '{"code":0,"data":{}}']],
  ['expired', [401, '{"code":401}']],
  ['business-failure', [200, '{"code":403,"msg":"无法确认是否已签到","token":"仅供离线测试的脱敏标记"}']],
]);

function postCheckin(authorization) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  return new Promise((resolve, reject) => {
    const request = https.request(CHECKIN_URL, {
      method: 'POST',
      signal: controller.signal,
      headers: {
        'content-type': 'application/json',
        'content-length': 2,
        'accept-language': 'zh-CN,zh-Hans;q=0.9',
        'user-agent': 'app/4 CFNetwork/3892.100.1 Darwin/27.0.0',
        accept: '*/*',
        authorization,
      },
    }, (response) => {
      const chunks = [];
      let bytes = 0;
      response.on('data', (chunk) => {
        bytes += chunk.length;
        if (bytes > MAX_RESPONSE_BYTES) {
          reject(new Error('response-too-large'));
          response.destroy();
          return;
        }
        chunks.push(chunk);
      });
      response.on('end', () => resolve([response.statusCode, Buffer.concat(chunks).toString('utf8')]));
      response.on('error', reject);
    });
    request.on('error', reject);
    request.end('{}');
  }).catch((error) => {
    if (controller.signal.aborted) return failed('签到请求超时');
    if (error.message === 'response-too-large') return failed('响应异常，响应超出大小限制');
    return failed('签到请求失败，连接未正常完成');
  }).finally(() => clearTimeout(timer));
}

function failed(detail) {
  return { outcome: 'failed', detail };
}

function experience(value) {
  const number = typeof value === 'string' && /^\d+$/.test(value) ? Number(value) : value;
  return Number.isSafeInteger(number) && number >= 0 ? number : undefined;
}

function checkResponse(status, body) {
  if (status === 401 || status === 403) {
    return failed(`认证失败或无访问权限（HTTP ${status}）`);
  }
  let payload;
  try {
    payload = JSON.parse(body);
  } catch {
    return failed(`响应异常，${body.trim() ? '无法解析 JSON' : '响应为空'}（HTTP ${status}）`);
  }
  if (!Number.isSafeInteger(payload?.code)) {
    return failed(`响应异常，缺少有效业务码（HTTP ${status}）`);
  }

  const ok = status >= 200 && status < 300;
  const message = payload.msg || payload.message;
  const already = typeof message === 'string' && /^(?:今日|今天)?已签到[。！!]?$/u.test(message.trim());
  if ((status === 400 && payload.code === 400 && already) ||
      (ok && payload.code === 0 && (payload.already === true || already))) {
    return { outcome: 'already_complete', detail: '今日已签到' };
  }
  if (!ok || payload.code !== 0) {
    const code = Math.abs(payload.code) <= 9999 ? `，业务码 ${payload.code}` : '';
    return failed(`签到业务失败（HTTP ${status}${code}）`);
  }

  const awarded = experience(payload.data?.awarded_xp);
  const total = experience(payload.data?.total_xp);
  const level = experience(payload.data?.level);
  if (awarded === undefined || total === undefined || level === undefined) {
    return failed('响应异常，经验奖励、总经验或等级缺失或格式无效');
  }
  return {
    outcome: 'success',
    detail: `签到成功，本次获得 ${awarded} 经验，总经验 ${total}，当前等级 ${level}`,
    rewards: { awarded_xp: awarded, total_xp: total, level },
  };
}

async function checkIn(authorization, dryResponse) {
  try {
    validateHeaderValue('authorization', authorization);
  } catch {
    return failed('Authorization 值含无效字符');
  }
  const response = dryResponse || await postCheckin(authorization);
  return Array.isArray(response) ? checkResponse(...response) : response;
}

function notificationEnabled() {
  const mode = (process.env.QINGLONG_NOTIFY ?? 'auto').trim().toLowerCase();
  if (mode !== 'auto' && !ENABLED.has(mode)) return false;
  const selection = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (selection === undefined) return true;

  const filename = path.basename(__filename);
  const relativePaths = [...SCRIPT_DIRS, process.cwd()]
    .map((root) => path.relative(root, __filename).split(path.sep).join('/'))
    .filter((relative) => !relative.startsWith('../') && !path.isAbsolute(relative));
  return selection.split(/[,;\s]+/u).filter(Boolean).some((selector) => {
    if (selector === '*' || selector === CATALOG_ID || selector === filename) return true;
    if (relativePaths.includes(selector.replace(/^\.\//, '').replace(/^scripts\//, ''))) return true;
    if (selector.includes('/')) return false;
    if (typeof path.matchesGlob === 'function') return path.matchesGlob(filename, selector);
    const pattern = selector.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*').replace(/\?/g, '.');
    return new RegExp(`^${pattern}$`, 'u').test(filename);
  });
}

async function notifyOnce(summary, dryRun) {
  if (dryRun) return '离线演练，未发送';
  try {
    if (!notificationEnabled()) return '未启用';
    let send;
    let loadFailed = false;
    if (typeof QLAPI !== 'undefined' && typeof QLAPI?.systemNotify === 'function') {
      send = () => QLAPI.systemNotify({ title: NAME, content: summary });
    } else {
      const roots = [process.env.QINGLONG_NOTIFY_DIR, ...SCRIPT_DIRS].filter(Boolean);
      for (const root of roots) {
        const file = path.resolve(root, 'sendNotify.js');
        if (!fs.existsSync(file)) continue;
        try {
          const notifier = require(file);
          if (typeof notifier?.sendNotify !== 'function') continue;
          send = () => notifier.sendNotify(NAME, summary);
          break;
        } catch {
          loadFailed = true;
        }
      }
    }
    if (!send) return loadFailed ? '通知脚本加载失败' : '无可用通知接口';
    const result = await send();
    if (result === false || (typeof result?.code === 'number' && ![0, 200].includes(result.code))) {
      return '发送失败';
    }
    return '已发送';
  } catch {
    return '发送失败';
  }
}

const clock = new Intl.DateTimeFormat('zh-CN', { timeStyle: 'medium', hourCycle: 'h23' });
const dateTime = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'short', timeStyle: 'medium', hourCycle: 'h23' });
const elapsed = (start) => `${(Date.now() - start) / 1000} 秒`;
const timeline = (message) => console.log(`[${clock.format(new Date())}] ${message}`);

function taskCounts(records) {
  const counts = { success: 0, already_complete: 0, skipped: 0, failed: 0 };
  for (const { outcome } of records) counts[outcome] += 1;
  return counts;
}

function describeCounts(counts) {
  return Object.entries(OUTCOMES).map(([outcome, [, label]]) => `${label} ${counts[outcome]}`).join('，');
}

async function main() {
  const started = Date.now();
  const dryRun = ENABLED.has((process.env.DALANSHU_DRY_RUN ?? '').trim().toLowerCase());
  const mode = dryRun ? '离线演练' : '正式执行';
  const accounts = (process.env[AUTH_ENV] ?? '').split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  const dryResponse = dryRun ? DRY_RESPONSES.get(process.env.DALANSHU_DRY_RUN_CASE ?? 'success') : undefined;
  const configurationError = !accounts.length ? `缺少环境变量 ${AUTH_ENV} 中的有效输入行`
    : dryRun && !dryResponse ? '离线演练场景无效' : '';

  console.log(`========== ${NAME} ==========`);
  console.log(`开始时间：${dateTime.format(started)} | 模式：${mode} | 账号数量：${accounts.length}`);
  if (configurationError) timeline(`阶段 1/1 ${TASK} · ❌ 配置错误，${configurationError}`);

  const records = [];
  for (const [index, authorization] of accounts.entries()) {
    const account = index + 1;
    const accountStarted = Date.now();
    timeline(`账号 ${account}/${accounts.length} · 阶段 1/1 ${TASK}开始`);
    let result;
    try {
      result = configurationError ? { outcome: 'skipped', detail: configurationError }
        : await checkIn(authorization, dryResponse);
    } catch {
      result = failed('签到处理异常');
    }
    const record = result;
    records.push({ account, ...record });
    timeline(`账号 ${account} · 阶段 1/1 ${OUTCOMES[record.outcome][0]} ${record.detail} · 耗时 ${elapsed(accountStarted)}`);
    timeline(`账号 ${account} 统计 · 子任务 1，${describeCounts(taskCounts([record]))} · 耗时 ${elapsed(accountStarted)}`);
  }

  const counts = taskCounts(records);
  const completed = counts.success + counts.already_complete;
  const accountCounts = { total: accounts.length, success: completed, failed: counts.failed, skipped: counts.skipped };
  const status = configurationError ? 'configuration-error'
    : counts.failed ? (completed ? 'partial-failure' : 'failure') : 'success';
  const statusLabel = { success: '成功', 'partial-failure': '部分失败', failure: '失败', 'configuration-error': '配置错误' }[status];
  const exitCode = status === 'success' ? 0 : 1;

  const accountLine = `账号总数 ${accountCounts.total}，完成 ${completed}，失败 ${counts.failed}，跳过 ${counts.skipped}`;
  const taskLine = `${TASK} · 子任务 ${records.length}，${describeCounts(counts)}`;
  const details = records.map(({ account, detail }) => `账号 ${account} · ${detail}`);
  const summary = [accountLine, taskLine, ...details, ...(configurationError ? [configurationError] : [])].join('\n');
  const {text: _qlRunFooter} = await qinglongRandomText({dryRun: dryRun, timeoutMs: 3000});
  const notification = await notifyOnce((summary + '\n' + _qlRunFooter), dryRun);
  process.exitCode = exitCode;

  console.log('----------------------------------------');
  console.log(accountLine);
  console.log(taskLine);
  console.log(`完成时间：${dateTime.format(new Date())} | 总耗时：${elapsed(started)} | 通知：${notification}`);
  console.log(`最终状态：${statusLabel}（${mode}）`);
  console.log(`TASK_SUMMARY=${JSON.stringify({
    status,
    mode: dryRun ? 'dry-run' : 'live',
    exit_code: exitCode,
    accounts: accountCounts,
    task_details: { [TASK]: counts },
    results: records,
    ...(configurationError ? { configuration_error: configurationError } : {}),
  })}`);
  console.log(_qlRunFooter);
}

main();
