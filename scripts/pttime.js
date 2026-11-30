// name: PTTime 每日签到
// cron: 27 9 * * *
/**
 * name: PTTime 每日签到
 * cron: 27 9 * * *
 * qinglong-notification-tasks: 每日签到
 * SPDX-License-Identifier: MIT
 * 改编自 nashaofu/qinglong 的 src/pttime.ts（4f65180970baad2667aaab6f809cb4300ac12d68）。
 */
'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
const https = require('node:https');
const path = require('node:path');
const fs = require('node:fs');

const TITLE = 'PTTime 每日签到';
const TASK = '每日签到';
const CATALOG_ID = 'df72de6eea6dab90';
const ATTENDANCE_URL = 'https://www.pttime.org/attendance.php';
const LOGIN_EXPIRED = '登录已过期，请更新 PTTIME_COOKIE';
const ENABLED = new Set(['1', 'true', 'yes', 'on']);
const ICON = { success: '✅', already_complete: '☑️', skipped: '⏭️', failed: '❌' };
const RESULT_EXCLUDED = new Set(['script', 'style', 'template', 'noscript', 'aside', 'nav', 'header', 'footer', 'blockquote', 'dialog']);
const VOID_HTML = new Set(['area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr']);

function log(message) {
  console.log(`[${new Date().toTimeString().slice(0, 8)}] ${message}`);
}

function isSiteLoginPath(value) {
  if (!value) return false;
  try {
    const url = new URL(value, ATTENDANCE_URL);
    return url.origin === new URL(ATTENDANCE_URL).origin && !url.username && !url.password &&
      /^\/(?:login|takelogin)\.php$/i.test(url.pathname);
  } catch {
    return false;
  }
}

function readPage(cookie) {
  return new Promise((resolve) => {
    const finish = (result) => {
      clearTimeout(deadline);
      resolve(result);
    };
    // 使用完整请求时限，避免连接或慢速响应一直占用任务。
    const deadline = setTimeout(() => {
      finish({ error: '请求超时' });
      request.destroy();
    }, 15000);
    let request;
    try {
      request = https.get(ATTENDANCE_URL, {
        headers: { Cookie: cookie, Accept: 'text/html', 'Accept-Encoding': 'identity' },
      }, (response) => {
        response.on('error', () => finish({ error: '响应读取失败' }));
        response.on('aborted', () => finish({ error: '响应中断' }));
        // 不跟随跳转，也不重试可能已生效的签到请求。
        if (response.statusCode !== 200) {
          const login = response.statusCode >= 300 && response.statusCode < 400 &&
            isSiteLoginPath(response.headers?.location);
          finish({ error: login ? LOGIN_EXPIRED : `站点返回 HTTP ${response.statusCode}` });
          response.destroy();
          return;
        }
        const chunks = [];
        let size = 0;
        response.on('data', (chunk) => {
          size += chunk.length;
          if (size > 1024 * 1024) {
            finish({ error: '站点响应过大' });
            response.destroy();
            return;
          }
          chunks.push(chunk);
        });
        response.on('end', () => finish({ html: Buffer.concat(chunks).toString('utf8') }));
      });
      request.on('error', () => finish({ error: '无法完成站点请求' }));
    } catch {
      finish({ error: '无法建立站点请求' });
    }
  });
}

function decodeHtml(text) {
  const named = new Map([['amp', '&'], ['lt', '<'], ['gt', '>'], ['quot', '"'], ['apos', "'"], ['nbsp', ' ']]);
  return text.replace(/&(#x[0-9a-f]+|#\d+|amp|lt|gt|quot|apos|nbsp);/gi, (entity, value) => {
    const key = value.toLowerCase();
    if (key[0] !== '#') return named.get(key);
    const code = key[1] === 'x' ? Number.parseInt(key.slice(2), 16) : Number(key.slice(1));
    return code <= 0x10ffff ? String.fromCodePoint(code) : entity;
  });
}

function textOf(html) {
  return decodeHtml(html.replace(/<[^>]*>/g, '')).replace(/\s+/g, ' ').trim();
}

function tagAttributes(tag) {
  const attrs = new Map();
  for (const field of tag.matchAll(/([^\s=<>/]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g)) {
    attrs.set(field[1].toLowerCase(), decodeHtml(field[2] ?? field[3] ?? field[4] ?? ''));
  }
  return attrs;
}

function visibleResultMarkup(html) {
  const output = [];
  const excluded = [];
  let offset = 0;
  const tokens = /<!--[\s\S]*?(?:-->|$)|<(\/?)([a-z][a-z0-9:-]*)\b((?:[^'"<>]|"[^"]*"|'[^']*')*)>/gi;
  for (const token of html.matchAll(tokens)) {
    if (!excluded.length) output.push(html.slice(offset, token.index));
    offset = token.index + token[0].length;
    if (!token[2]) continue;
    const tag = token[2].toLowerCase();
    if (token[1]) {
      if (!excluded.length) output.push(token[0]);
      else {
        const index = excluded.lastIndexOf(tag);
        if (index !== -1) excluded.length = index;
      }
      continue;
    }
    const attrs = tagAttributes(token[3]);
    const hidden = RESULT_EXCLUDED.has(tag) || attrs.has('hidden') ||
      (tag === 'details' && !attrs.has('open')) ||
      attrs.get('aria-hidden')?.trim().toLowerCase() === 'true' ||
      /\b(?:display\s*:\s*none|visibility\s*:\s*(?:hidden|collapse))\b/i.test(attrs.get('style') ?? '') ||
      /(?:^|\s)(?:hidden|invisible|d-none|sr-only)(?:\s|$)/i.test(attrs.get('class') ?? '');
    if (!excluded.length && !hidden) output.push(token[0]);
    // 在 HTML 中，尾随斜线不关闭 div 等非空元素。
    if ((hidden || excluded.length) && !VOID_HTML.has(tag)) excluded.push(tag);
  }
  if (!excluded.length) output.push(html.slice(offset));
  return output.join('');
}

function hasLoginForm(page) {
  const forms = page.matchAll(/<form\b([^>]*)>([\s\S]*?)<\/form\s*>/gi);
  for (const [, form, body] of forms) {
    if (!isSiteLoginPath(tagAttributes(form).get('action'))) continue;
    if ([...body.matchAll(/<input\b([^>]*)>/gi)].some(([, input]) =>
      tagAttributes(input).get('type')?.toLowerCase() === 'password')) return true;
  }
  return false;
}

function attendanceResult(page) {
  // NexusPHP 的结果消息位于结果标题紧接的表格文本单元格中。不要使用导航、公告或孤立标题。
  const results = [];
  for (const heading of page.matchAll(/<h2\b[^>]*>([\s\S]*?)<\/h2\s*>/gi)) {
    const label = textOf(heading[1]);
    if (label !== '签到成功' && label !== '抱歉') continue;
    const next = page.slice(heading.index + heading[0].length);
    const table = next.match(/^\s*<table\b[^>]*>([\s\S]*?)<\/table\s*>/i)?.[1];
    if (table === undefined) return null;
    const cells = [...table.matchAll(/<td\b([^>]*)>([\s\S]*?)<\/td\s*>/gi)]
      .filter(([, attrs]) => tagAttributes(attrs).get('class')?.split(/\s+/).includes('text'));
    if (cells.length !== 1) return null;
    const details = textOf(cells[0][2]);
    if (label === '签到成功') {
      const amount = details.match(/^(?:这是您的第\s*\d{1,9}\s*次签到[，,。 ]+)?(?:已连续签到\s*\d{1,9}\s*天[，,。 ]+)?本次签到获得\s*(\d{1,9}(?:\.\d{1,4})?)\s*(?:个|点)?\s*魔力值[。！!]?$/);
      if (amount) results.push({ status: 'success', message: `签到成功，获得 ${amount[1]} 魔力值` });
      else return null;
    } else if (/^您今天已经签到过了(?:[，,]\s*请勿重复刷新)?[。！!]?$/u.test(details)) {
      results.push({ status: 'already_complete', message: '站点确认今日已签到' });
    } else return null;
  }
  return results.length === 1 ? results[0] : null;
}

function accountName(html) {
  // 只读取登录信息栏中明确指向当前账号的个人资料链接。
  const info = html.match(/<(td|div)\b[^>]*\bid\s*=\s*(?:"info_block"|'info_block')[^>]*>([\s\S]*?)<\/\1\s*>/i);
  if (!info) return undefined;
  const profiles = [...info[2].matchAll(/<a\b[^>]*\bhref\s*=\s*(["'])(?:\/|https:\/\/www\.pttime\.org\/)?userdetails\.php\?id=\d+\1[^>]*>([\s\S]*?)<\/a\s*>/gi)];
  if (profiles.length !== 1) return undefined;
  const name = decodeHtml(profiles[0][2].replace(/<[^>]*>/g, '')).trim();
  if (!name || /[\x00-\x1f\x7f\u2028\u2029]|(?:^|\D)1[3-9]\d{9}(?:\D|$)/u.test(name)) return undefined;
  return name;
}

function checkPage(html) {
  const visible = visibleResultMarkup(html);
  const head = visible.match(/<head\b[^>]*>([\s\S]*?)<\/head\s*>/i);
  const title = textOf(head?.[1].match(/<title\s*>([^<]*)<\/title\s*>/i)?.[1] ?? '');
  const page = head ? visible.slice(head.index + head[0].length) : visible;
  if (html.trim() === 'err cookie' || /^PTT\s*::\s*(?:登录|登入)(?:\s*[-–—]\s*.*)?$/u.test(title) || hasLoginForm(page)) {
    return { status: 'failed', message: LOGIN_EXPIRED };
  }
  if (!/^PTT\s*::\s*签到(?:\s*[-–—]\s*.*)?$/u.test(title)) {
    return { status: 'failed', message: '站点返回了无法识别的签到页面' };
  }

  const identity = accountName(page);
  const errorHeading = [...page.matchAll(/<h[1-6]\b[^>]*>([\s\S]*?)<\/h[1-6]\s*>/gi)]
    .some(([, heading]) => /^(?:签到失败|请先登录|请登录后签到|服务(?:暂时?)?不可用|访问受限|403\b|404\b|5\d\d\b)/u.test(textOf(heading)));
  if (errorHeading) return { status: 'failed', message: '站点返回登录或服务错误', identity };
  const result = attendanceResult(page);
  return result ? { ...result, identity } : { status: 'failed', message: '签到结果未获明确确认', identity };
}

async function attend(cookie, dryRun) {
  if (!/^[!#$%&'*+\-.^_`|~\w]+=/u.test(cookie) || /[^\x20-\x7e\x80-\xff]/u.test(cookie)) {
    return { status: 'failed', message: 'Cookie 格式错误，请粘贴请求的 Cookie 值' };
  }
  if (dryRun) return { status: 'skipped', message: '离线预演已验证 Cookie 格式，跳过站点签到' };
  const page = await readPage(cookie);
  if (page.error) return { status: 'failed', message: page.error };
  return checkPage(page.html);
}

function notificationEnabled() {
  const gate = (process.env.QINGLONG_NOTIFY ?? 'auto').trim().toLowerCase();
  if (gate !== 'auto' && !ENABLED.has(gate)) return false;

  const rawSelection = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (rawSelection === undefined) return ENABLED.has(gate);
  const filename = path.basename(__filename);
  const marker = `${path.sep}scripts${path.sep}`;
  const scriptsIndex = __filename.lastIndexOf(marker);
  const relative = scriptsIndex < 0 ? filename : __filename.slice(scriptsIndex + marker.length);
  return rawSelection.split(/[,;\s]+/).some((selector) => {
    if (['*', CATALOG_ID, filename, relative].includes(selector)) return true;
    if (!selector) return false;
    if (typeof path.matchesGlob === 'function') return path.matchesGlob(filename, selector);
    if (!/[*?]/.test(selector)) return false;
    const pattern = selector.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*+/g, '.*').replace(/\?/g, '.');
    return new RegExp(`^${pattern}$`, 'u').test(filename);
  });
}

async function notify(body, dryRun) {
  if (dryRun) return '离线预演，未发送';
  let deadline;
  try {
    if (!notificationEnabled()) return '未启用';
    let send;
    if (typeof globalThis.QLAPI?.systemNotify === 'function') {
      send = () => globalThis.QLAPI.systemNotify({ title: TITLE, content: body });
    } else {
      const dirs = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'];
      for (const directory of dirs.filter(Boolean)) {
        const file = path.resolve(directory, 'sendNotify.js');
        if (!fs.existsSync(file)) continue;
        const notifier = require(file);
        const sendNotify = typeof notifier === 'function' ? notifier : notifier?.sendNotify;
        if (typeof sendNotify !== 'function') continue;
        send = () => sendNotify(TITLE, body);
        break;
      }
    }
    if (!send) return '通知接口不可用';
    const timeout = new Promise((_, reject) => {
      deadline = setTimeout(reject, 8000);
    });
    const delivery = await Promise.race([send(), timeout]);
    if (delivery === false || (delivery?.code !== undefined && Number(delivery.code) !== 200)) {
      return '发送失败';
    }
    return '已发送';
  } catch {
    return '发送失败';
  } finally {
    clearTimeout(deadline);
  }
}

function statistics(counts) {
  return `成功 ${counts.success}，已完成 ${counts.already_complete}，跳过 ${counts.skipped}，失败 ${counts.failed}`;
}

async function main() {
  const started = new Date();
  const dryRun = ENABLED.has((process.env.PTTIME_DRY_RUN ?? '').trim().toLowerCase());
  const cookies = (process.env.PTTIME_COOKIE ?? '').split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  const counts = { success: 0, already_complete: 0, skipped: 0, failed: 0 };
  const results = [];

  console.log(`========== ${TITLE} ==========`);
  log(`开始时间 ${started.toLocaleString('zh-CN', { hour12: false })}｜模式 ${dryRun ? '离线预演' : '正式运行'}`);
  log(`阶段 1/3 检查配置｜账号 ${cookies.length} 个`);
  const configError = cookies.length === 0;
  if (configError) log('❌ 缺少 PTTIME_COOKIE，请每行填写一个账号的 Cookie');
  log('阶段 2/3 逐账号执行');
  for (const [index, cookie] of cookies.entries()) {
    const account = index + 1;
    const accountStarted = Date.now();
    log(`账号 ${account}/${cookies.length}｜步骤 1/1 ${TASK}`);
    const { status, message, identity } = await attend(cookie, dryRun);
    counts[status]++;
    results.push({ account, status, message });
    log(`${ICON[status]} 账号 ${account}${identity ? `（${identity}）` : ''}｜${TASK}｜${message}｜${Date.now() - accountStarted} 毫秒`);
    const accountCounts = { success: 0, already_complete: 0, skipped: 0, failed: 0, [status]: 1 };
    log(`账号 ${account} 统计｜总任务 1，${statistics(accountCounts)}｜耗时 ${Date.now() - accountStarted} 毫秒`);
  }

  const accounts = { total: cookies.length, success: counts.success + counts.already_complete, skipped: counts.skipped, failed: counts.failed };
  const accountLine = `账号共 ${accounts.total} 个，成功 ${accounts.success}，跳过 ${accounts.skipped}，失败 ${accounts.failed}`;
  const taskLine = `${TASK}｜${statistics(counts)}`;
  const lines = [accountLine, taskLine, ...results.map(({ account, message }) => `账号 ${account}｜${message}`)];
  if (configError) lines.push('配置错误，请设置 PTTIME_COOKIE');

  log('阶段 3/3 汇总结果');
  const failed = configError || counts.failed > 0;
  const notification = await notify(lines.join('\n'), dryRun);
  process.exitCode = failed ? 1 : 0;
  const finished = new Date();
  const status = configError ? 'configuration-error' : failed ? (accounts.success ? 'partial-failure' : 'failure') : dryRun ? 'dry-run' : 'success';
  console.log('----------------------------------------');
  log(accountLine);
  log(taskLine);
  log(`结束时间 ${finished.toLocaleString('zh-CN', { hour12: false })}｜总耗时 ${finished - started} 毫秒｜通知 ${notification}`);
  log(`最终状态 ${failed ? '失败' : dryRun ? '离线预演完成' : '成功'}`);
  console.log(`TASK_SUMMARY=${JSON.stringify({ status, mode: dryRun ? 'dry-run' : 'live', accounts, task_details: { [TASK]: counts }, results, notification })}`);
}

main();
