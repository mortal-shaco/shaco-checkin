// name: 爱企查每日任务
// cron: 9 0-23/8 * * *
// qinglong-notification-tasks: 会话核验,读取任务状态,每日签到,明确目标查询或浏览,按明确目标办理,官方任务回读,领取已核验奖励,爱豆积分
// SPDX-License-Identifier: MIT
'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
const https = require('node:https');
const { spawn } = require('node:child_process');
const { createHash } = require('node:crypto');
const fs = require('node:fs');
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

const TITLE = '爱企查每日任务';
const ORIGIN = 'https://aiqicha.baidu.com';
const CATALOG = '2f4c8afd9b69b090';
const AQC_ACCOUNT_KEYS = ['AQC_ACCOUNTS', 'AQC'];
const YES = new Set(['1', 'true', 'yes', 'on']);
const NO = new Set(['0', 'false', 'no', 'off']);
const HTTP_STOP = new Set([401, 403, 412, 418, 423, 429, 503]);
const BUILTIN_PATHS = new Set([
  '/m/getuserinfoAjax', '/usercenter/checkTaskStatusAjax', '/usercenter/userSignAjax',
  '/zxcenter/claimUserTaskAjax', '/usercenter/getvipinfoAjax',
  '/s/getHeadBrandAndPersonAjax', '/c/markproAjax', '/m/getYuqingDetailAjax',
  '/zxcenter/monitorDailyReportListAjax', '/zxcenter/monitorDailyReportDetailAjax',
  '/smart/questionDetailAjax', '/zxcenter/addMonitorAjax', '/my/addCollectAjax', '/smart/updownAjax',
]);
const TITLES = {
  CX10001: '每日登录', CX10002: '每日签到', CX11001: '企业查询', CX11002: '老板查询',
  CX11003: '失信查询', CX11004: '商标查询', CX11005: '地图查询', CX11006: '浏览新闻',
  CX11007: '浏览本人监控日报', CX11009: '关系查询', CX11010: '批量查询',
  CX12001: '添加监控', CX12002: '添加关注', CX12005: '获取分享链接', CX12006: '邀请',
  CX12007: '高级搜索', CX12008: '高级筛选', CX12009: '浏览互动', CX12011: '观点点赞',
};
const ACTIONS = new Set(['CX12001', 'CX12002', 'CX12011']);
const QUERIES = {
  CX11001: { route: '/s/getHeadBrandAndPersonAjax', params: q => ({ q }) },
  CX11004: { route: '/c/markproAjax', params: q => ({ q, p: 1, s: 10, f: '{}', o: '{}' }) },
  CX11006: { route: '/m/getYuqingDetailAjax', params: yuqingId => ({ yuqingId }) },
  CX11007: { route: '/zxcenter/monitorDailyReportDetailAjax', params: reportdate => ({ reportdate }) },
  CX12009: { route: '/smart/questionDetailAjax', params: nid => ({ nid }) },
};
const COUNTERS = ['total', 'success', 'alreadyComplete', 'skipped', 'failed'];
const ICONS = {success: '✅', alreadyComplete: '☑️', skipped: '⏭️', failed: '❌'};
const RESTRICTED = /(?:需要|要求|请先|完成|请进行|请)验证|验证(?:码|失败|后|未通过)|人机|重新登录|登录失效|未登录|风控|限流|(?:请求|访问|操作)(?:过于|太)?频繁|账号.{0,4}锁定|captcha|challenge|verification[ _-]+(?:required|needed)|too many requests|rate[ _-]?limit|session[ _-]+expired|login required|not logged in|access denied/i;
const RESTRICTION_FIELDS = ['needCaptcha', 'needVerify', 'needVerification', 'requiresVerification', 'captchaRequired', 'rateLimited'];
const COOKIE_FIELD = /^[A-Za-z0-9_!#$%&'*+.^`|~-]{1,100}$/;

class AqcError extends Error {}
class ServiceStop extends AqcError {}

function line(text) {
  console.log(`[${new Date().toLocaleTimeString('zh-CN', {hour12: false})}] ${text}`);
}

function toggle(env, name) {
  const raw = (env[name] || '').trim().toLowerCase();
  if (!raw || NO.has(raw)) return false;
  if (YES.has(raw)) return true;
  throw new AqcError(`${name} 需要布尔值`);
}

function boundedId(value) {
  return typeof value === 'string' && /^\d{1,32}$/.test(value);
}

function targetList(raw, label) {
  const items = [...new Set((raw || '').split(',').map(value => value.trim()).filter(Boolean))];
  if (!items.length || items.some(value => !boundedId(value))) {
    throw new AqcError(`${label} 只接受本人明确选择的数字编号`);
  }
  return items;
}

function realDate(value) {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const point = new Date(value + 'T00:00:00Z');
  return !Number.isNaN(point.valueOf()) && point.toISOString().slice(0, 10) === value;
}

function configure(env) {
  const chosen = [...new Set((env.AQC_TASKS || 'CX10001,CX10002').split(',').map(value => value.trim()).filter(Boolean))];
  if (!chosen.length || chosen.some(code => !Object.hasOwn(TITLES, code))) {
    throw new AqcError('AQC_TASKS 需要已有爱企查任务编号');
  }
  let input = {};
  if (env.AQC_QUERY_TARGETS) {
    try { input = JSON.parse(env.AQC_QUERY_TARGETS); }
    catch { throw new AqcError('AQC_QUERY_TARGETS 需要任务编号和本人查询目标组成的 JSON 对象'); }
    if (!input || typeof input !== 'object' || Array.isArray(input)) {
      throw new AqcError('AQC_QUERY_TARGETS 需要 JSON 对象');
    }
    for (const [code, value] of Object.entries(input)) {
      if (!Object.hasOwn(QUERIES, code) || typeof value !== 'string' || !value.trim() ||
          value.length > 80 || /[\x00-\x1f\x7f]/.test(value)) {
        throw new AqcError('查询目标格式无效，无法校验的业务请在官方页面完成');
      }
      const trimmed = value.trim();
      if (code === 'CX11007' ? !realDate(trimmed) :
          ['CX11006', 'CX12009'].includes(code) && !/^[0-9A-Za-z_-]{1,64}$/.test(trimmed)) {
        throw new AqcError('官方浏览目标需要有效的页面编号或本人监控日报日期');
      }
      input[code] = trimmed;
    }
  }
  const writes = {};
  if (chosen.includes('CX12001')) writes.CX12001 = targetList(env.AQC_MONITOR_IDS, 'AQC_MONITOR_IDS');
  if (chosen.includes('CX12002')) writes.CX12002 = targetList(env.AQC_FOLLOW_IDS, 'AQC_FOLLOW_IDS');
  if (chosen.includes('CX12011')) {
    const pair = (env.AQC_LIKE_TARGET || '').split(',').map(x => x.trim());
    if (pair.length !== 2 || pair.some(value => !boundedId(value))) {
      throw new AqcError('AQC_LIKE_TARGET 需要一个互动编号及对应的观点编号');
    }
    writes.CX12011 = [pair];
  }
  return { chosen, queries: input, writes };
}

function cookieRows(env) {
  const rows = AQC_ACCOUNT_KEYS.flatMap(key => (env[key] || '').split(/\r?\n/))
    .map(row => row.trim()).filter(row => row && !row.startsWith('#'));
  if (!rows.length) throw new AqcError('请填写 AQC_ACCOUNTS 或旧 AQC，每行一份本人 Cookie');
  return rows;
}

function readAccount(row) {
  const cut = row.indexOf('|');
  const cookie = (cut < 0 ? row : row.slice(0, cut)).trim();
  if (!cookie || cookie.length > 32768 || /[^\x20-\x7e]/.test(cookie)) {
    throw new AqcError('Cookie 字符或长度格式无效');
  }
  const fields = [];
  for (const fragment of cookie.replace(/;\s*$/, '').split(';')) {
    const sep = fragment.indexOf('=');
    if (sep < 1) throw new AqcError('Cookie 需要分号分隔的完整字段');
    const key = fragment.slice(0, sep).trim();
    const value = fragment.slice(sep + 1).trim();
    if (!COOKIE_FIELD.test(key)) {
      throw new AqcError('Cookie 字段名称格式无效');
    }
    fields.push([key, value]);
  }
  const values = fields.map(([, value]) => value);
  if (!values.some(Boolean)) throw new AqcError('Cookie 所有字段为空');
  const sorted = [...fields].sort(([a], [b]) => a.localeCompare(b));
  const fingerprint = createHash('sha256').update(JSON.stringify(sorted)).digest('hex');
  return {cookie: fields.map(([key, value]) => key + '=' + value).join('; '), fingerprint, values};
}

function request(cookie, pathname, { params, form } = {}) {
  if (!BUILTIN_PATHS.has(pathname)) throw new AqcError('拒绝非爱企查已核验接口');
  const url = new URL(ORIGIN + pathname);
  for (const [key, value] of Object.entries(params || {})) url.searchParams.set(key, value);
  const body = form ? new URLSearchParams(form).toString() : '';
  const headers = { Cookie: cookie, Accept: 'application/json', 'X-Requested-With': 'XMLHttpRequest',
    'User-Agent': 'Mozilla/5.0 (Qinglong; Aiqicha task)', Referer: ORIGIN + '/' };
  if (form) {
    headers['Content-Type'] = 'application/x-www-form-urlencoded';
    headers['Content-Length'] = Buffer.byteLength(body);
  }
  return new Promise((resolve, reject) => {
    let timer;
    let settled = false;
    function end(error, result) {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (error) reject(error);
      else resolve(result);
    }
    const client = https.request(url, {method: form ? 'POST' : 'GET', headers}, reply => {
      const status = reply.statusCode;
      if (HTTP_STOP.has(status) || status >= 300 && status < 400) {
        end(new ServiceStop(`爱企查返回 HTTP ${status}，请在官网核对登录、验证或访问限制`));
        reply.destroy();
        return;
      }
      const blocks = [];
      let total = 0;
      reply.on('data', piece => {
        total += piece.length;
        if (total > 1_048_576) {
          end(new AqcError('爱企查响应过大'));
          reply.destroy();
        } else blocks.push(piece);
      });
      reply.on('aborted', () => end(new AqcError('爱企查响应中断')));
      reply.on('error', () => end(new AqcError('爱企查响应读取失败')));
      reply.on('end', () => {
        try {
          const raw = Buffer.concat(blocks).toString('utf8').trimStart();
          if (raw.startsWith('<') || !raw.startsWith('{') && RESTRICTED.test(raw.slice(0, 1024))) {
            throw new ServiceStop('爱企查要求通过官方页面登录或验证');
          }
          if (status !== 200) throw new AqcError(`爱企查返回 HTTP ${status}，结果未获确认`);
          let result;
          try { result = JSON.parse(raw); }
          catch { throw new AqcError('爱企查回执不是有效 JSON'); }
          const candidates = [result, result?.data];
          for (const part of candidates) {
            if (!part || typeof part !== 'object') continue;
            if (HTTP_STOP.has(Number(part.status)) || HTTP_STOP.has(Number(part.code)) ||
              RESTRICTION_FIELDS.some(key => [true, 1, '1', 'true'].includes(part[key])) ||
              ['message', 'msg', 'error', 'errmsg'].some(key => typeof part[key] === 'string' &&
                RESTRICTED.test(part[key].slice(0, 512)))) {
              throw new ServiceStop('爱企查业务服务要求验证或已限制访问，请在官网处理');
            }
          }
          if (!result || ![0, '0'].includes(result.status)) throw new AqcError('爱企查没有确认业务操作成功');
          end(null, result.data);
        } catch (error) { end(error); }
      });
    });
    timer = setTimeout(() => {
      end(new AqcError('爱企查请求超时，已停止当前动作'));
      client.destroy();
    }, 15000);
    client.on('error', () => end(new AqcError('爱企查网络请求失败')));
    client.end(body || undefined);
  });
}

function counter(value) {
  if (typeof value === 'string' && /^\d{1,14}$/.test(value)) value = Number(value);
  return Number.isSafeInteger(value) && value >= 0 ? value : null;
}

function decodeTasks(data) {
  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    throw new AqcError('爱企查任务列表结构异常');
  }
  const tasks = new Map();
  for (const [code, value] of Object.entries(data)) {
    if (!Object.hasOwn(TITLES, code)) continue;
    const count = counter(value?.count), total = counter(value?.totalcount), canClaim = counter(value?.canClaim);
    if (count !== null && total !== null && total > 0) {
      tasks.set(code, {count, total, canClaim, complete: count >= total});
    }
  }
  if (!tasks.size) throw new AqcError('爱企查未返回可核验的已知任务');
  return tasks;
}

function verifyIdentity(data, secrets) {
  if (!data || ![1, '1'].includes(data.isLogin)) {
    throw new ServiceStop('爱企查未确认本人会话，请在官网重新登录');
  }
  const uid = data.uid ?? data.userId;
  const identity = (typeof uid === 'number' && Number.isSafeInteger(uid) && uid > 0) ||
                   (typeof uid === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(uid)) ?
                   createHash('sha256').update(String(uid)).digest('hex') : '';
  const name = ['userName', 'nickname', 'displayName'].map(key => data[key]).find(value =>
    typeof value === 'string' && value && value.length <= 48 && !/[\x00-\x1f\x7f@]|\d{7,}|cookie|token|https?:/i.test(value)
    && !secrets.some(secret => secret && value.includes(secret)));
  return { identity, label: name ? [...name][0] + '***' : '' };
}

function makeRecord(index) {
  return {account: index, status: '', restricted: false,
    tasks: Object.fromEntries(COUNTERS.map(field => [field, 0])), steps: [], began: Date.now()};
}

function recordStep(record, title, status, message, since) {
  const elapsedMs = Date.now() - since;
  record.tasks.total++;
  record.tasks[status]++;
  record.steps.push({stage: title, status, message, elapsedMs});
  line(`${ICONS[status]} 账号 ${record.account} · 阶段 ${record.tasks.total} ${title} · ${message} · 耗时 ${elapsedMs}ms`);
}

async function step(record, title, work) {
  const since = Date.now();
  line(`⏳ 账号 ${record.account} · 阶段 ${record.tasks.total + 1} ${title} 开始`);
  if (record.restricted) {
    recordStep(record, title, 'skipped', '已按服务验证或访问限制停止', since);
    return {status: 'skipped'};
  }
  try {
    const result = await work();
    recordStep(record, title, result.status, result.message, since);
    return result;
  } catch (error) {
    if (error instanceof ServiceStop) record.restricted = true;
    const message = error instanceof AqcError ? error.message : '请求或回执处理异常，详情已脱敏';
    recordStep(record, title, 'failed', message, since);
    return {status: 'failed'};
  }
}

async function explicitRead(call, code, target) {
  if (code === 'CX11007') {
    const reports = await call('/zxcenter/monitorDailyReportListAjax', {params: {page: 1, size: 10}});
    if (!Array.isArray(reports?.list) || !reports.list.some(record => record?.reportDate === target)) {
      return {status: 'skipped', message: '官方本人日报列表没有该日期，请在官网核对'};
    }
  }
  const {route, params} = QUERIES[code];
  const result = await call(route, {params: params(target)});
  if (result == null) throw new AqcError('爱企查未返回该明确目标的查询资料');
  return {status: 'success', message: '已读取本人指定目标的官方回执'};
}

async function explicitWrite(call, code, targets, remaining) {
  const approved = targets.slice(0, remaining);
  for (const target of approved) {
    if (code === 'CX12001') {
      await call('/zxcenter/addMonitorAjax', {params: {pid: target}});
    } else if (code === 'CX12002') {
      await call('/my/addCollectAjax', {form: {pid: target}});
    } else {
      await call('/smart/updownAjax', {params: {undoType: 0, clientType: 'app', nid: target[0], parentId: target[1]}});
    }
  }
  return {status: 'success', message: `已提交 ${approved.length} 个明确目标，等待官方状态回读`, count: approved.length};
}

async function execute(account, index, config, dry, scan, requestFn) {
  const record = makeRecord(index);
  line(`👤 账号 ${index} · 本人爱企查 Cookie 会话`);
  const call = (route, options) => requestFn(account.cookie, route, options);
  const statusStages = ['会话核验', '读取任务状态', ...config.chosen.filter(k => k !== 'CX10001').map(k => TITLES[k]),
    '官方任务回读', '领取已核验奖励', '爱豆积分'];
  if (dry) {
    for (const title of statusStages) {
      await step(record, title, async() => ({status: 'skipped', message: '断网预演，未发送请求或改变状态'}));
    }
    record.status = 'dry-run';
    return record;
  }

  const login = await step(record, '会话核验', async() => {
    const result = verifyIdentity(await call('/m/getuserinfoAjax'), account.values);
    if (result.identity && scan.has(result.identity)) {
      return {status: 'skipped', message: '已核验到同一爱企查账号，跳过后续操作'};
    }
    if (result.identity) scan.add(result.identity);
    if (result.label) line('👤 已校验的官方身份 ' + result.label);
    return {status: 'success', message: '服务端确认本人已登录'};
  });
  if (login.status !== 'success') {
    for (const title of statusStages.slice(1)) {
      await step(record, title, async() => ({status: 'skipped', message: '本人会话未重复处理'}));
    }
    record.status = login.status === 'skipped' ? 'skipped' : 'failed';
    return record;
  }

  let tasks;
  await step(record, '读取任务状态', async() => {
    tasks = decodeTasks(await call('/usercenter/checkTaskStatusAjax'));
    return {status: 'success', message: `已核验 ${tasks.size} 个服务任务`};
  });

  let changed = false;
  let signSent = false;
  let questionableWrite = false;
  const submitted = new Map();
  for (const key of config.chosen) {
    if (key === 'CX10001') continue;
    const entry = tasks?.get(key);
    const activeWrite = key === 'CX10002' || ACTIONS.has(key);
    const action = await step(record, TITLES[key], async() => {
      if (!activeWrite && !Object.hasOwn(QUERIES, key)) {
        return {status: 'skipped', message: '请在爱企查官方页面按真实需要完成此活动'};
      }
      if (Object.hasOwn(QUERIES, key) && !Object.hasOwn(config.queries, key)) {
        return {status: 'skipped', message: '未设置本人明确查询目标，请在官网使用相应功能'};
      }
      if (!tasks || !entry) return {status: 'skipped', message: '官方没有返回此任务的当前办理状态'};
      if (entry.complete) return {status: 'alreadyComplete', message: '官方任务状态已完成'};
      if (activeWrite && questionableWrite) {
        return {status: 'skipped', message: '前一写入结果未确认，后续写入已暂停'};
      }
      changed = true;
      if (key === 'CX10002') {
        signSent = true;
        await call('/usercenter/userSignAjax');
        return {status: 'success', message: '已提交一次签到，等待官方状态回读'};
      }
      if (ACTIONS.has(key)) return explicitWrite(call, key, config.writes[key], entry.total - entry.count);
      return explicitRead(call, key, config.queries[key]);
    });
    if (activeWrite && action.status === 'failed') questionableWrite = true;
    if (ACTIONS.has(key) && action.count) submitted.set(key, entry.count + action.count);
  }

  await step(record, '官方任务回读', async() => {
    if (!tasks) return {status: 'skipped', message: '没有已经核对的任务状态'};
    if (!changed) return {status: 'skipped', message: '本轮未发送改变任务状态的动作'};
    // Drop the original snapshot before requesting an authoritative post-action read.
    tasks = undefined;
    tasks = decodeTasks(await call('/usercenter/checkTaskStatusAjax'));
    if (signSent && !tasks.get('CX10002')?.complete) {
      throw new AqcError('官方未回读确认今日签到，结果请在爱企查核查');
    }
    const unconfirmed = [...submitted].filter(([key, expected]) => !tasks.has(key) || tasks.get(key).count < expected);
    if (unconfirmed.length) {
      throw new AqcError('官方任务状态未确认 ' + unconfirmed.map(([key]) => TITLES[key]).join('、') + ' 的完整结果，请在官方页面核查');
    }
    const confirmed = [...submitted.keys()].map(key => TITLES[key]);
    if (signSent) confirmed.unshift('今日签到');
    return {status: 'success', message: confirmed.length ? '官方任务状态已确认 ' + confirmed.join('、') : '官方任务状态回读通过'};
  });

  const eligible = [...(tasks || [])].filter(([, value]) => value.complete && value.canClaim === 1);
  if (!eligible.length) {
    await step(record, '领取已核验奖励', async() =>
      ({status: 'skipped', message: '未发现已完成且明确可领取的官方奖励'}));
  }
  for (const [code] of eligible) {
    const outcome = await step(record, '领取已核验奖励 · ' + TITLES[code], async() => {
      const reward = await call('/zxcenter/claimUserTaskAjax', {params: {taskCode: code}});
      const score = counter(reward?.totalScore);
      if (score === null) throw new AqcError('奖励没有明确爱豆回执，请在官方页面核查');
      return {status: 'success', message: `官方奖励回执爱豆 ${score}`};
    });
    if (outcome.status === 'failed') break;
  }

  await step(record, '爱豆积分', async() => {
    const balance = counter((await call('/usercenter/getvipinfoAjax'))?.consume);
    if (balance === null) throw new AqcError('爱企查未返回可核验的爱豆余额');
    return {status: 'success', message: `本人爱豆余额 ${balance}`};
  });

  record.status = record.tasks.failed ? 'failed' : 'success';
  return record;
}

function noticeSelected(env) {
  const sw = (env.QINGLONG_NOTIFY || 'auto').trim().toLowerCase();
  if (NO.has(sw)) return false;
  if (YES.has(sw)) return true;
  if (sw !== 'auto') return false;
  const names = [CATALOG, TITLE, 'ck_aqc', 'ck_aqc.js', 'scripts/ck_aqc.js', path.basename(__filename)];
  return (env.QINGLONG_NOTIFY_SCRIPTS || '').split(/[,;\s]+/).filter(Boolean).some(rule => {
    const pattern = new RegExp('^' + rule.split('*').map(piece => piece.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*') + '$', 'i');
    return names.some(name => pattern.test(name));
  });
}

async function sendNotice(env, body, offline) {
  if (!noticeSelected(env)) return '未选中或已关闭';
  if (offline) return '断网预演，未投递';
  const directories = [env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  const file = directories.map(dir => path.resolve(dir, 'sendNotify.js')).find(item => fs.existsSync(item));
  if (!file) return '青龙通知模块不可用';
  const code = "const p=JSON.parse(require('fs').readFileSync(0,'utf8'));Promise.resolve(require(process.argv[1]).sendNotify(p.title,p.body)).then(x=>{if(x===false)process.exitCode=1}).catch(()=>process.exitCode=1);";
  const childEnv = Object.fromEntries(Object.entries(env).filter(([name]) => !AQC_ACCOUNT_KEYS.includes(name)));
  return new Promise(resolve => {
    const child = spawn(process.execPath, ['-e', code, file], {env: childEnv, stdio: ['pipe', 'ignore', 'ignore']});
    let settled = false;
    function done(result) {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve(result);
    }
    const timer = setTimeout(() => {
      done('通知超时');
      child.kill('SIGKILL');
    }, 15000);
    child.on('error', () => done('通知失败'));
    child.on('exit', code => done(code === 0 ? '已发送' : '通知失败'));
    child.stdin.on('error', () => done('通知失败'));
    child.stdin.end(JSON.stringify({title: TITLE, body}));
  });
}

async function main(env = process.env, requestFn = request, footerFn = qinglongRandomText, notifyFn = sendNotice) {
  const started = Date.now();
  let dry = YES.has((env.AQC_DRY_RUN || '').trim().toLowerCase());
  let rows = [], stopped = false, configError = '';
  const results = [], cookies = new Set(), verified = new Set();
  line(`🚀 ${TITLE} · 开始时间 ${new Date(started).toISOString()}`);
  line(`🧭 运行模式 ${dry ? '断网预演' : '实跑'}`);
  try {
    dry = toggle(env, 'AQC_DRY_RUN');
    const configuration = configure(env);
    rows = cookieRows(env);
    line(`✅ 配置检查 · ${rows.length} 行账号`);
    for (const [offset, row] of rows.entries()) {
      let result;
      try {
        if (stopped) {
          result = makeRecord(offset + 1);
          result.status = 'skipped';
          await step(result, '本轮服务状态', async() => ({status: 'skipped', message: '前序账号触发验证或限流'}));
        } else {
          const account = readAccount(row);
          if (cookies.has(account.fingerprint)) {
            result = makeRecord(offset + 1);
            result.status = 'skipped';
            await step(result, '账号检查', async() => ({status: 'skipped', message: '同一本人 Cookie 会话已配置'}));
          } else {
            cookies.add(account.fingerprint);
            result = await execute(account, offset + 1, configuration, dry, verified, requestFn);
            stopped = stopped || result.restricted;
          }
        }
      } catch (error) {
        result = makeRecord(offset + 1);
        result.status = 'failed';
        await step(result, '账号检查', async() => { throw error; });
      }
      result.elapsedMs = Date.now() - result.began;
      delete result.began;
      results.push(result);
      line(`📊 账号 ${offset + 1} · 任务 ${result.tasks.total} | 成功 ${result.tasks.success} | 已完成 ${result.tasks.alreadyComplete} | 跳过 ${result.tasks.skipped} | 失败 ${result.tasks.failed} · ${result.elapsedMs}ms`);
    }
  } catch (error) {
    configError = error instanceof AqcError ? error.message : '爱企查配置解析异常';
    line('❌ 配置失败 ' + configError);
  }

  const steps = Object.fromEntries(COUNTERS.map(key => [key, results.reduce((sum, result) => sum + result.tasks[key], 0)]));
  const accounts = Object.fromEntries(['success', 'failed', 'skipped', 'dry-run'].map(state =>
    [state, results.filter(result => result.status === state).length]));
  const status = configError ? 'configuration-error' : accounts.failed ?
    accounts.success ? 'partial-failure' : 'failure' : dry ? 'dry-run' : 'success';
  const exitCode = configError || accounts.failed ? 1 : 0;
  const summary = {status, mode: dry ? 'dry-run' : 'live', accounts: rows.length,
    succeeded: accounts.success, failed: accounts.failed, skippedAccounts: accounts.skipped, dryRunAccounts: accounts['dry-run'],
    steps, results, startedAt: new Date(started).toISOString(), exitCode};
  const lines = [
    `状态 ${status}`,
    `账号 ${rows.length} | 成功 ${accounts.success} | 失败 ${accounts.failed} | 跳过 ${accounts.skipped} | 预演 ${accounts['dry-run']}`,
    `任务 ${steps.total} | 成功 ${steps.success} | 已完成 ${steps.alreadyComplete} | 跳过 ${steps.skipped} | 失败 ${steps.failed}`,
  ];
  if (configError) lines.push(configError);
  for (const item of results) {
    for (const itemStep of item.steps) {
      lines.push(`${ICONS[itemStep.status]} 账号 ${item.account} · ${itemStep.stage} · ${itemStep.message} · ${itemStep.elapsedMs}ms`);
    }
  }
  const {text: footer} = await footerFn({dryRun: dry || stopped || Boolean(configError)});
  const noticeStart = Date.now();
  line('⏳ 通知汇总开始');
  try { summary.notification = await notifyFn(env, [...lines, footer].join('\n'), dry || Boolean(configError)); }
  catch { summary.notification = '通知失败'; }
  line(`📨 通知 ${summary.notification} · ${Date.now() - noticeStart}ms`);
  summary.finishedAt = new Date().toISOString();
  summary.elapsedMs = Date.now() - started;
  line('📊 ' + lines[1]);
  line('📊 ' + lines[2]);
  line(`🏁 完成时间 ${summary.finishedAt} · 耗时 ${summary.elapsedMs}ms · 最终状态 ${status}`);
  console.log('TASK_SUMMARY=' + JSON.stringify(summary));
  console.log(footer);
  return exitCode;
}


// Direct invocation uses only the configured official session and notification policy.
if (require.main === module) {
  main().then(code => { process.exitCode = code; }).catch(() => {
    process.exitCode = 1;
    console.error('爱企查任务异常，详情已脱敏');
  });
}
module.exports = { main, request };
