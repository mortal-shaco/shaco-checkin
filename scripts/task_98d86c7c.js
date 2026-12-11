// name: 百度贴吧每日签到
// cron: 48 10 * * *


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
// qinglong-notification-tasks: 凭据检查,获取登录校验值,关注指定贴吧,读取关注贴吧,逐吧签到,成长每日签到,读取成长状态,断网演练
// SPDX-License-Identifier: GPL-3.0-only
// 指定关注及成长每日签到接口参考 BANKA2017/tbsign_go（GPL-3.0），
// https://github.com/BANKA2017/tbsign_go/tree/b0f28e21dceff814f2b181af4ee4eee3839010fd
// plugins/s_forum_like.go、plugins/s_user_growth_tasks.go、functions/fetch.go、functions/globals.go。
// 保留 BANKA2017/tbsign_go contributors 的归属。
// 合并来源：Jmjbi/tieba-sign main.py（GPL-3.0），提交 92868a0a47ec7c0a27c9c636be91c91305a0130e。
// 将上游的指定清单、排除清单、移动接口优先与 PC 回退签到解析合入现有签到流程。
// Jmjbi/tieba-sign 288e84994b49a0c37d8992be11fc298f56d47f43：参考桌面关注列表的分页及等级资料。
// 来源 https://github.com/xdmjun/tbautosign ，原文件 index.js
// 上游提交 fec5a92235b2e12799ea539808851c83cfce634f ，有效许可证 MIT。
/*
MIT License
Upstream attribution: xdmjun/tbautosign contributors.
Upstream attribution: bison2018/tiebaqiandao contributors.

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
// 合并来源：wangyw15/tieba-signin index.py (MIT)，提交 fb036f4caf6385dece9b2b315911231a580d79f0。
// 保留原来源归属：wangyw15/tieba-signin contributors。
// 原功能：config.json 的 accounts(enable/name/bduss/stoken/push)、push 分组，
// 关注吧签到、已签跳过、排名/累计天数、Server酱及PushDeer；原入口无内置计划。
// TIEBA_CONFIG 可直接填写原 config.json 的 JSON 内容，避免依赖配置文件或仓库。
// 优先使用 BDUSS；TIEBA_CONFIG 账号仅作旧配置迁移，显式 enable=false 的账号不运行。
// 原账号 name 仅作本地配置标记，不打印；官方公开身份可用 TIEBA_LOG_NAMES 关闭。
// TIEBA_SERVERCHAN_KEY/TIEBA_PUSHDEER_KEY 为独立可选全局通知密钥。
// 合并来源 https://github.com/hackbayonet/Tieba ，原文件 test.py。
// Created by bayonet on 2016/5/27 9:51.
// 关联参考 chavyleung/scripts 的 tieba/tieba.js，保留“百度签到脚本”归属。
// 四份关联 function/tieba/tieba.js 内容相同，参考 user_level/user_exp 和网页签到限流码 1102。
// 合并后的有效许可证 GPL-3.0，以上原有 MIT 许可与归属继续保留。
// This program is free software: you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published by
// the Free Software Foundation, version 3 of the License.
// This program is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
// GNU General Public License for more details: https://www.gnu.org/licenses/gpl-3.0.html
// 上游功能清单：用户名密码登录、读取关注吧、逐吧签到、输出等级与经验，无内置定时。
// 维护版沿用 BDUSS 登录、每日10:48、全部通知渠道、客户端模式及网页兜底。
// 等级与经验展示使用官方关注列表快照，不额外请求、不改变签到成功判定。
// 原用户名密码无环境变量接口，维护版使用已登录 Cookie 中的 BDUSS。
// 不依赖旧准备路径或私有仓库；业务 HTTP 由本文件标准库实现。
'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// Node.js >= 18。BDUSS 每个非空行一个账号，填写 Cookie 中 BDUSS 字段的值。
// 获取方式：在浏览器登录 tieba.baidu.com，通过开发者工具的 Cookie 存储查看。
// 请仅在青龙环境变量中保存，勿粘贴到日志。旧版 && 多账号分隔已改为换行。
// TIEBA_DRY_RUN=1 完全断网，仅演练解析、阶段、统计及通知摘要。
// 沿用维护版发布计划：每天 10:48。
// 合并来源：asc00001/TiebaSignIn-Auto run.py (MIT)，关联 run.py (MIT)，
// 关联 scripts/forum/tieba_checkin.py (MIT)。保留上述 MIT 许可及原维护版归属。
// 功能清单：原入口登录/关注吧/五轮重试/STOKEN网页兜底/PushPlus；
// 关联客户端签名、完整分页、排名；关联循环启动器无新增业务，不合并常驻循环。
// 保留维护版默认网页签到、默认五秒间隔、验证码停止、通知选择器及逐账号统计。
// BDUSS 每行 BDUSS原值 或 BDUSS原值|STOKEN原值；仅在第一个 | 处分割。
// STOKEN 是同账号 Cookie 的 STOKEN 字段；兼容单账号 STOKEN 与 --bduss/--stoken。
// 凭据从登录后的贴吧 Cookie 存储获取，不应通过日志或公开文件传递。
// TIEBA_SIGN_MODE=client 显式启用关联源码支持的签名客户端接口，默认 web。
// TIEBA_SIGN_SCOPE 默认 all；list 读取 TIEBA_TARGET_FORUMS，blocklist 读取 TIEBA_EXCLUDED_FORUMS。
// 清单均为每行一个完整吧名，填写官方列表中的名称，末尾不另加“吧”。
// TIEBA_MAX_ROUNDS=1..5，默认1保持原维护行为；5启用原入口多轮能力。
// 重试前刷新TBS并休息60..90秒，仅重试网络错误和无明确业务码的响应。
// SCKEY / PUSHPLUS_TOKEN：可选 PushPlus 控制台令牌，通知受全局开关约束。
// 兼容 TIEBA_COOKIE/TIE_BA_COOKIE 每行填写完整 Cookie 或 BDUSS 原值，TIEBA_BDUSS 为 BDUSS 别名。
// 旧 Cookie 和现有账号可同时迁移；按完整 BDUSS 去重，只用 Cookie 补同账号缺失字段。
// 仅在 TIEBA_FOLLOW_HOT=1 且填写 TIEBA_FOLLOW_FORUMS 时关注指定吧，缺少吧名时继续签到。
// TIEBA_GROWTH_TASKS=1 且配置同账号 CUID 仅提交成长每日签到。
// 迁移参考：gitlab.com/hui-shao/tieba_sign 的 tieba_sign.py（MIT），
// 提交 e6e60215085d070deef975b2e05f6698db793557，保留 hui-shao/tieba_sign 贡献者归属。
// 旧 .用户名 缓存里的 Cookie JSON 可压成单行填入 TIEBA_COOKIE。
// 凭据失效时在百度贴吧官方浏览器登录页重新扫码，再从 Cookie 存储更新对应账号。
// 客户端平铺列表参考 src/tasks/tieba_checkin.py（MIT，目录编号 1d5800bbe2020e36）。
// 屏蔽业务码参考 scripts/forum/tieba_checkin.py（MIT，目录编号 d81e8c484e9d6115）。
// TIEBA_WEB_FORUM_LIST=desktop 使用同账号网页会话补全分页关注列表，仅适用于网页模式。
// TIEBA_WEB_SIGN_API=mobile 时网页模式先走移动签到接口，失败再回退网页接口；默认 pc 保持维护版行为。

const https = require('node:https');
const path = require('node:path');
const fs = require('node:fs');
const { createHash } = require('node:crypto');
const { spawn } = require('node:child_process');

const TITLE = '百度贴吧每日签到';
const CATALOG_ID = '98d86c7c8da22e52';
const RELEASE_FILENAME = 'task_98d86c7c.js';
const NOTIFICATION_ALIASES = ['e608052390d250da', 'scripts/tieba_checkin.py', 'tieba_checkin.py', 'tieba_checkin'];
const TASKS = ['凭据检查', '获取登录校验值', '关注指定贴吧', '读取关注贴吧',
  '逐吧签到', '成长每日签到', '读取成长状态', '断网演练'];
const TIEBA_HOSTS = new Set(['tieba.baidu.com', 'c.tieba.baidu.com', 'tiebac.baidu.com']);
const WEB_HOST = 'tieba.baidu.com';
const WEB_SESSION_PATH = '/mo/q/newmoindex';
const WEB_SIGN_PATH = '/sign/add';
const WEB_FOLLOW_PAGE = '/f/like/mylike?pn=';
const WEB_USER_AGENT = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124.0 Safari/537.36';
const COOKIE_FIELDS = new Set(['BDUSS', 'STOKEN', 'CUID']);
const GROWTH_CLIENT_VERSION = '22.4.1.0';
const TIEBA_REFERER = 'https://tieba.baidu.com/';
const OUTCOMES = { success: 'success', alreadyComplete: 'already_complete', skipped: 'skipped', failed: 'failed' };
const OUTCOME_ICONS = { success: '✅', alreadyComplete: '📅', skipped: '🚫', failed: '❌' };
const STATUS_LABELS = { success: '成功', failure: '失败', 'partial-failure': '部分失败',
  'dry-run': '断网预演', skipped: '跳过', 'configuration-error': '配置错误' };
const LOG_SEPARATOR = '='.repeat(60);
const enabled = value => /^(1|true|yes|on)$/i.test(value || '');
const dryRun = enabled(process.env.TIEBA_DRY_RUN);
const verbose = enabled(process.env.TIEBA_VERBOSE);
const logNames = enabled(process.env.TIEBA_LOG_NAMES ?? '1');
const followRequested = enabled(process.env.TIEBA_FOLLOW_HOT);
const growthEnabled = enabled(process.env.TIEBA_GROWTH_TASKS);
const started = Date.now();
const secrets = [];
const displayedIdentities = new Set();
let signMode = 'web';
let signScope = 'all';
let webForumList = 'json';
let targetForums = [];
let excludedForums = [];
let followForums = [];
let maxRounds = 1;
let timing;
let legacyConfig = { accounts: [], push: [] };
let accountConfigs = [];
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const randomWait = (min, max) => sleep((min + Math.random() * (max - min)) * 1000);

function clean(value, publicUid = false) {
  let text = String(value).replace(/[\x00-\x1f\x7f]/g, ' ');
  for (const secret of secrets) {
    if (secret) text = text.split(secret).join('[已隐藏]');
  }
  return publicUid ? text : text.replace(/(?<!\d)1[3-9]\d{9}(?!\d)/g, '[手机号已隐藏]');
}

function log(message, publicUid = false) {
  console.log(`[${new Date().toTimeString().slice(0, 8)}] ${clean(message, publicUid)}`);
}

function localDateTime(timestamp) {
  const date = new Date(timestamp);
  const day = [date.getFullYear(), date.getMonth() + 1, date.getDate()]
    .map(value => String(value).padStart(2, '0')).join('-');
  return `${day} ${date.toTimeString().slice(0, 8)}`;
}

function seconds(milliseconds) {
  return `${(milliseconds / 1000).toFixed(2)} 秒`;
}

function outcomeLines(counts) {
  return [
    `✅ 成功：${counts.success}`,
    `☑️ 已完成：${counts.alreadyComplete ?? counts.already_complete}`,
    `⏭️ 跳过：${counts.skipped}`,
    `❌ 失败：${counts.failed}`,
  ];
}

function logStatistics(title, lines) {
  log(LOG_SEPARATOR);
  log(`📊 === ${title} ===`);
  for (const line of lines) log(line);
  log(LOG_SEPARATOR);
}

function failure(message) {
  const error = new Error(message);
  error.safeMessage = message;
  return error;
}

function riskFailure(noun) {
  const error = failure(`接口提示验证码、限流或风控，停止当前账号后续${noun}`);
  error.risk = true;
  return error;
}

function stopAccount(message) {
  const error = failure(message);
  error.risk = true;
  return error;
}

function hasRisk(data) {
  const codes = [data.error_code, data.error_no, data.no];
  const texts = [data.error, data.error_msg, data.error?.error_msg, data._info, data.msg, data.message];
  return codes.some(code => ['2150040', '1990029', '3250001', '340011', '1102', '429'].includes(String(code))) ||
    texts.some(value => typeof value === 'string' && /验证码|captcha|\bneed\s+vcode\b|限流|频繁|稍后再试|操作过快|签得太快|太快/i.test(value));
}

const SIGNED_MSG_RE = /已经签过|已签到|签过了|今日已签|already signed/i;

function safeError(error) {
  return error?.safeMessage || '操作异常，已隐藏底层错误信息';
}

function stats() {
  return { total: 0, success: 0, alreadyComplete: 0, skipped: 0, failed: 0 };
}

function taskDetails() {
  return Object.fromEntries(TASKS.map(name => [name, { success: 0, already_complete: 0, skipped: 0, failed: 0 }]));
}

function record(account, task, outcome, count = 1) {
  account.tasks.total += count;
  account.tasks[outcome] += count;
  account.task_details[task][OUTCOMES[outcome]] += count;
}

async function stage(account, task, operation, { name = task, item } = {}) {
  const start = Date.now();
  const label = item ? item.label : `阶段 ${++account.stageNumber} · ${name}`;
  const details = item ? ` · ${item.details}` : '';
  if (!item) log(`▶ ${label}`);
  try {
    const result = await operation();
    const outcome = result.outcome || 'success';
    record(account, task, outcome);
    log(`${OUTCOME_ICONS[outcome]} ${label}：${result.message}${details} · 耗时 ${seconds(Date.now() - start)}`);
    return result;
  } catch (error) {
    record(account, task, 'failed');
    account.failed = true;
    const reason = clean(safeError(error));
    if (!account.failureReasons.includes(reason)) account.failureReasons.push(reason);
    log(`❌ ${label}：${reason}${details} · 耗时 ${seconds(Date.now() - start)}`);
    throw error;
  }
}

// 每次独立构造请求头，禁止跟随重定向，凭据仅发送到固定贴吧 HTTPS 主机。
function requestResponse(route, bduss, form, options = {}) {
  if (dryRun) throw failure('断网演练禁止 HTTP 请求');
  const hostname = options.hostname || WEB_HOST;
  if ((bduss || options.stoken || options.cuid) && !TIEBA_HOSTS.has(hostname)) {
    throw failure('禁止将账号凭据发送至非贴吧主机');
  }
  const desktopList = hostname === WEB_HOST && route.startsWith(WEB_FOLLOW_PAGE) && /^\d+$/.test(route.slice(WEB_FOLLOW_PAGE.length));
  if (options.webCookie && (hostname !== WEB_HOST || (!desktopList && ![WEB_SESSION_PATH, WEB_SIGN_PATH].includes(route)))) {
    throw failure('完整网页 Cookie 仅用于贴吧网页签到');
  }
  return new Promise((resolve, reject) => {
    const body = form ? (options.json ? JSON.stringify(form) : new URLSearchParams(form).toString()) : null;
    const headers = {
      'User-Agent': options.userAgent ||
        'Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/39.0.2171.71 Safari/537.36',
      Accept: desktopList ? 'text/html' : options.webCookie ? 'application/json, text/plain, */*' : 'application/json',
    };
    if (options.webCookie) {
      headers.Cookie = options.webCookie;
    } else if (bduss) {
      headers.Cookie = [`BDUSS=${bduss}`, options.stoken && `STOKEN=${options.stoken}`,
        options.cuid && `CUID=${options.cuid}`].filter(Boolean).join('; ');
    }
    if (options.referer) headers.Referer = options.referer;
    if (options.webCookie && route === WEB_SIGN_PATH) headers['X-Requested-With'] = 'XMLHttpRequest';
    if (body) {
      headers['Content-Type'] = options.json ? 'application/json' : 'application/x-www-form-urlencoded; charset=UTF-8';
      headers['Content-Length'] = Buffer.byteLength(body);
    }
    let settled = false;
    let timer;
    const finish = (error, value) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (error) reject(error);
      else resolve(value);
    };
    const req = https.request({
      hostname, path: route, method: body ? 'POST' : 'GET', headers,
    }, response => {
      if (response.statusCode !== 200) {
        const code = response.statusCode;
        let error = failure(`HTTP 状态异常（${code}）`);
        if (TIEBA_HOSTS.has(hostname)) {
          if (code === 429) error = riskFailure('操作');
          if (code === 401 || code === 403) error = stopAccount('贴吧会话失效或访问被拒绝，停止当前账号后续操作');
          if (code >= 300 && code < 400) error = stopAccount('贴吧登录或接口发生重定向，停止当前账号后续操作');
          if (code === 403 || code === 429) error.stopSite = true;
        }
        finish(error);
        response.destroy();
        return;
      }
      const chunks = [];
      let bytes = 0;
      response.on('data', chunk => {
        bytes += chunk.length;
        if (bytes > 2 * 1024 * 1024) {
          finish(failure('接口响应超过大小限制'));
          response.destroy();
          return;
        }
        chunks.push(chunk);
      });
      response.on('error', () => finish(failure('读取接口响应失败')));
      response.on('aborted', () => finish(failure('接口响应中断')));
      response.on('end', () => {
        const payload = Buffer.concat(chunks);
        if (desktopList) {
          try {
            const contentType = response.headers['content-type'] || '';
            if (!/^text\/html(?:\s*;|$)/i.test(contentType)) throw new Error();
            const charset = /\bcharset\s*=\s*["']?([\w.-]+)/i.exec(contentType)?.[1] ||
              /<meta\b[^>]*\bcharset\s*=\s*["']?([\w.-]+)/i.exec(payload.subarray(0, 4096).toString('latin1'))?.[1] ||
              'utf-8';
            finish(null, new TextDecoder(charset, { fatal: true }).decode(payload));
          } catch {
            finish(failure('桌面关注列表返回的网页类型或编码无效'));
          }
          return;
        }
        try {
          const data = JSON.parse(payload.toString('utf8'));
          if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error();
          if (TIEBA_HOSTS.has(hostname) && [data.no, data.error_code, data.error_no]
            .some(code => [401, 403, '401', '403'].includes(code))) {
            finish(stopAccount('贴吧会话失效或访问被拒绝，停止当前账号后续操作'));
            return;
          }
          finish(null, data);
        } catch {
          finish(failure('接口返回无效 JSON 对象'));
        }
      });
    });
    timer = setTimeout(() => {
      finish(failure('接口请求超时（15 秒）'));
      req.destroy();
    }, 15000);
    req.on('error', () => finish(failure('网络请求失败')));
    req.end(body);
  });
}

function publicIdentity(response) {
  if (!logNames) return;
  const data = response.data || {};
  const user = data.user_info || data.user || response.user_info || response.user || {};
  const name = user.user_name || user.username || user.name || user.nickname || user.display_name ||
    data.display_name || data.nickname || data.username || data.user_name ||
    response.nickname || response.username || response.display_name || response.user_name;
  const uid = user.user_id ?? user.uid ?? data.user_id ?? data.uid ?? response.user_id ?? response.uid;
  const phone = user.phone ?? user.mobile ?? user.phone_number ?? data.phone ?? response.phone;
  if (typeof name === 'string' && name.trim()) logIdentity(`👤 官方账号身份 ${name}`);
  if ((typeof uid === 'number' || typeof uid === 'string') && String(uid) !== String(phone)) {
    logIdentity(`👤 官方公开 UID ${uid}`, /^\d+$/.test(String(uid)));
  }
}

function logIdentity(message, publicUid = false) {
  const value = clean(message, publicUid);
  if (displayedIdentities.has(value)) return;
  displayedIdentities.add(value);
  log(message, publicUid);
}

function signed(data) {
  const text = Object.keys(data).sort().map(key => `${key}=${data[key]}`).join('');
  return { ...data, sign: createHash('md5').update(text + 'tiebaclient!!!').digest('hex').toUpperCase() };
}

async function getTbs(credential) {
  const data = await requestResponse('/dc/common/tbs', credential);
  if (typeof data.tbs === 'string') secrets.push(data.tbs);
  if (hasRisk(data)) throw riskFailure('操作');
  if (String(data.is_login) !== '1' || typeof data.tbs !== 'string' || !data.tbs.trim()) {
    const error = failure('登录校验失败，请在百度贴吧官方页面重新登录并更新对应账号的凭据');
    error.retryable = false;
    throw error;
  }
  publicIdentity(data);
  return data.tbs;
}

function webCode(data) {
  const values = [data.no, data.error_code].filter(value => value != null && value !== '');
  let message;
  if (values.some(value => !['string', 'number'].includes(typeof value))) {
    message = '网页接口业务状态码格式无效';
  } else if (values.length === 2 && String(values[0]) !== String(values[1])) {
    message = '网页接口返回相互冲突的业务状态码';
  }
  if (message) {
    const error = failure(message);
    error.retryable = false;
    throw error;
  }
  return values.length ? String(values[0]) : undefined;
}

async function getWebSession(credentials) {
  const data = await requestResponse(WEB_SESSION_PATH, credentials.credential, null, {
    webCookie: webCookieHeader(credentials), referer: TIEBA_REFERER, userAgent: WEB_USER_AGENT,
  });
  if (hasRisk(data)) throw riskFailure('操作');
  const code = webCode(data);
  const session = data.data;
  if ((code !== undefined && code !== '0') || !session || typeof session !== 'object' || Array.isArray(session)) {
    throw failure('贴吧网页登录或关注列表未通过核验');
  }
  const tbsValues = [session.tbs, session.itb_tbs];
  for (const value of tbsValues) if (typeof value === 'string' && value) secrets.push(value);
  const tbs = tbsValues.find(value => typeof value === 'string' && /^[^\x00-\x20\x7f]{1,512}$/.test(value));
  if (!tbs || [false, 0, '0'].includes(session.is_login ?? data.is_login)) {
    throw stopAccount('贴吧网页会话未通过核验，请在官方页面登录并更新当前账号凭据');
  }
  if (!Array.isArray(session.like_forum)) {
    if (signScope === 'list' && code === '0') return { tbs, forums: [] };
    throw failure('贴吧网页响应缺少关注列表');
  }
  const forums = [];
  const names = new Set();
  for (const forum of session.like_forum) {
    const name = typeof forum?.forum_name === 'string' ? forum.forum_name.trim() : '';
    if (!name || /[\x00-\x1f\x7f]/.test(name) || names.has(name)) continue;
    names.add(name);
    forums.push({ ...forum, forum_name: name });
  }
  if (session.like_forum.length && !forums.length) throw failure('贴吧网页关注列表没有可核验的吧名');
  publicIdentity(data);
  return { tbs, forums };
}

function desktopHtmlText(value) {
  const entities = new Map([['amp', '&'], ['apos', "'"], ['gt', '>'], ['lt', '<'], ['nbsp', ' '], ['quot', '"']]);
  return value.replace(/&(#x[\da-f]+|#\d+|[a-z]+);/gi, (entity, key) => {
    if (!key.startsWith('#')) return entities.get(key.toLowerCase()) ?? entity;
    const code = /^#x/i.test(key) ? Number.parseInt(key.slice(2), 16) : Number(key.slice(1));
    return code > 0 && code <= 0x10ffff && !(code >= 0xd800 && code <= 0xdfff) ? String.fromCodePoint(code) : '\ufffd';
  }).trim();
}

function parseDesktopForums(html) {
  if (!/<html(?:\s|>)/i.test(html) || !/<\/html\s*>/i.test(html)) {
    throw failure('桌面关注列表返回不完整的网页');
  }
  if (/<form\b[^>]*\baction\s*=\s*["'](?:https?:)?\/\/(?:passport|wappass)\.baidu\.com\b/i.test(html)) {
    throw stopAccount('桌面关注列表要求重新登录，停止当前账号后续操作');
  }
  const title = /<title\b[^>]*>([^<]*)<\/title\s*>/i.exec(html)?.[1];
  if (title && hasRisk({ message: desktopHtmlText(title) })) throw riskFailure('操作');
  const forums = [];
  for (const [, row] of html.matchAll(/<tr\b[^>]*>([\s\S]*?)<\/tr\s*>/gi)) {
    const href = /<a\b[^>]*\shref\s*=\s*(?:"(\/f\?kw=[^"]*)"|'(\/f\?kw=[^']*)')/i.exec(row);
    if (!href) {
      if (/\bclass=["'](?:cur_exp|like_badge_lv|like_badge_title)["']/i.test(row)) {
        throw failure('桌面关注列表结构变化，无法核验关注条目');
      }
      continue;
    }
    const name = new URL(desktopHtmlText(href[1] ?? href[2]), TIEBA_REFERER).searchParams.get('kw')?.trim();
    if (!name || /[\x00-\x1f\x7f\ufffd]/.test(name)) throw failure('桌面关注列表返回不可识别的吧名');
    const metric = pattern => desktopHtmlText(pattern.exec(row)?.[1] || '');
    forums.push({
      forum_name: name,
      user_exp: metric(/\bclass=["']cur_exp["'][^>]*>([^<]*)/i),
      user_level: metric(/\bclass=["']like_badge_lv["'][^>]*>([^<]*)/i),
      desktopLevelTitle: metric(/\bclass=["']like_badge_title["'][^>]*>([^<]*)/i),
    });
  }
  if (!forums.length && /\/f\?kw=/i.test(html) && /\blike_badge_(?:lv|title)\b/i.test(html)) {
    throw failure('桌面关注列表结构变化，无法核验关注条目');
  }
  return forums;
}

async function readDesktopForums(credentials, webForums) {
  const byName = new Map(webForums.map(forum => [forum.forum_name, forum]));
  const seen = new Set();
  for (let page = 1; page <= 50; page++) {
    const html = await requestResponse(WEB_FOLLOW_PAGE + page, credentials.credential, null, {
      webCookie: webCookieHeader(credentials), referer: TIEBA_REFERER, userAgent: WEB_USER_AGENT,
    });
    const pageForums = parseDesktopForums(html);
    let added = 0;
    for (const forum of pageForums) {
      const name = forum.forum_name;
      if (seen.has(name)) continue;
      seen.add(name);
      added++;
      const existing = byName.get(name);
      if (existing) {
        byName.set(name, {
          ...existing,
          user_level: existing.user_level ?? forum.user_level,
          user_exp: existing.user_exp ?? forum.user_exp,
          desktopLevelTitle: forum.desktopLevelTitle,
        });
      } else {
        byName.set(name, forum);
      }
    }
    log('桌面关注列表第 ' + page + ' 页，读取 ' + added + ' 个此前未出现的贴吧');
    if (!added) {
      if (page === 1 && webForums.length) throw failure('桌面关注列表首页缺少可核验的关注条目');
      return [...byName.values()];
    }
    if (page < 50) await randomWait(1, 2);
  }
  throw failure('桌面关注列表超过 50 页安全上限，未执行逐吧签到');
}

async function clientForums(credential, migration) {
  const forums = [], seen = new Set();
  const pageLimit = migration?.maxPages ?? 1000;
  for (let page = 1; page <= pageLimit; page++) {
    const data = await requestResponse('/c/f/forum/like', credential, signed({
      BDUSS: credential, _client_type: '2', _client_id: 'wappc_1534235498291_488',
      _client_version: '9.7.8.0', _phone_imei: '000000000000000', from: '1008621y',
      page_no: String(page), page_size: '200', model: 'MI+5', net_type: '1',
      timestamp: String(Math.floor(Date.now() / 1000)), vcode_tag: '11',
    }), { hostname: 'c.tieba.baidu.com' });
    if (hasRisk(data)) throw riskFailure('操作');
    // 两种回包均要求分页状态明确，避免将不完整列表当作全部关注。
    if ((data.error_code !== undefined && String(data.error_code) !== '0') ||
        !data.forum_list || typeof data.forum_list !== 'object' ||
        !['0', '1'].includes(String(data.has_more))) throw failure('客户端关注列表业务失败或响应结构变化');
    const groups = Array.isArray(data.forum_list)
      ? [data.forum_list]
      : [data.forum_list['non-gconforum'], data.forum_list.gconforum];
    let added = 0;
    for (const group of groups) {
      if (group === undefined) continue;
      const items = Array.isArray(group) ? group : [group];
      for (const item of items) {
        if (!item || typeof item.name !== 'string' || !item.name.trim() || !item.id) throw failure('客户端关注条目不完整');
        const key = String(item.id);
        if (!seen.has(key)) {
          seen.add(key);
          forums.push({ forum_name: item.name, id: key, user_level: item.user_level, user_exp: item.user_exp, is_sign: item.is_sign });
          added++;
        }
      }
    }
    publicIdentity(data);
    log(`客户端关注列表第 ${page} 页验证通过，新增 ${added} 个`);
    if (String(data.has_more) === '0') return forums;
    if (!added) throw failure('客户端分页没有进展，停止以避免遗漏或循环');
    if (migration && page === pageLimit) return forums;
    await randomWait(1, 2);
  }
  throw failure('客户端关注列表超过分页安全上限，未执行签到');
}

function signResult(data, client) {
  if (hasRisk(data)) throw riskFailure('签到及附加任务');
  const nested = typeof data.error === 'object' && data.error && !Array.isArray(data.error) ? data.error : {};
  if (!client && [data.no, data.error_code, nested.error_code].some(code => code === 1102 || code === '1102')) {
    throw riskFailure('签到及附加任务');
  }
  if (client && String(data.error_code) === '340011') throw riskFailure('签到及附加任务');
  const errorMsg = String(data.error_msg ?? (typeof data.error === 'string' ? data.error : nested.error_msg) ?? '');
  const inner = typeof data.data === 'object' && data.data && !Array.isArray(data.data) ? data.data : {};
  const code = client ? String(data.error_code ?? '') : webCode(data);
  const signedByMsg = SIGNED_MSG_RE.test(errorMsg);
  const hasUserInfo = data.user_info || inner.user_info || data.data?.uinfo;
  if (hasUserInfo || code === '0' || String(data.no) === '0') {
    const info = data.data?.uinfo || data.user_info || inner.user_info || {};
    const rank = info.user_sign_rank;
    const days = info.total_sign_num;
    const streak = info.cont_sign_num;
    const bonus = info.sign_bonus_point;
    const numeric = value => ['number', 'string'].includes(typeof value) && /^\d{1,10}$/.test(String(value));
    publicIdentity(data);
    return {
      message: '签到成功' + (/^\d+$/.test(String(rank)) ? `，第 ${rank} 个签到` : '') +
        (/^\d+$/.test(String(days)) ? `，共签到 ${days} 天` : '') +
        (numeric(streak) ? `，连续签到 ${streak} 天` : '') +
        (numeric(bonus) ? `，获得 ${bonus} 经验值` : ''),
      bonusPoints: numeric(bonus) ? Number(bonus) : undefined,
    };
  }
  if (code === (client ? '160002' : '1101') || signedByMsg) {
    publicIdentity(data);
    return { outcome: 'alreadyComplete', message: '已经签到过了' };
  }
  if (client && code === '340006') {
    const error = failure('客户端报告贴吧已被屏蔽（状态码 340006）');
    error.retryable = false;
    throw error;
  }
  const error = failure(`签到业务失败（状态码 ${/^\d{1,10}$/.test(code) ? code : '缺失或无效'}）`);
  error.retryable = !/^\d{1,10}$/.test(code);
  throw error;
}

async function signMobileWeb(kw, tbs, credential) {
  const sign = createHash('md5').update(`kw=${kw}tbs=${tbs}tiebaclient!!!`).digest('hex');
  return requestResponse('/c/c/forum/sign', credential, { kw, tbs, sign }, { hostname: 'c.tieba.baidu.com' });
}

async function submitSign(forum, credentials, tbs) {
  const { credential, stoken } = credentials;
  const referer = `${TIEBA_REFERER}f?kw=${encodeURIComponent(forum.forum_name)}&fr=home`;
  const web = () => requestResponse(WEB_SIGN_PATH, credential, { ie: 'utf-8', kw: forum.forum_name, tbs }, {
    webCookie: webCookieHeader(credentials), referer, userAgent: WEB_USER_AGENT,
  });
  if (signMode === 'web' && !credentials.migration) {
    const webApi = (process.env.TIEBA_WEB_SIGN_API || 'pc').trim().toLowerCase();
    if (webApi === 'mobile') {
      try {
        return signResult(await signMobileWeb(forum.forum_name, tbs, credential), true);
      } catch (error) {
        if (error.risk || error.retryable === false) throw error;
        log(`【${forum.forum_name}】吧 · 移动签到接口未确认成功，回退网页接口`);
        await sleep(timing.webDelayMs);
      }
    }
    return signResult(await web(), false);
  }
  try {
    return signResult(await requestResponse('/c/c/forum/sign', credential, signed({
      BDUSS: credential, _client_type: '2', _client_version: '9.7.8.0',
      _phone_imei: '000000000000000', model: 'MI+5', net_type: '1',
      fid: forum.id, kw: forum.forum_name, tbs, timestamp: String(Math.floor(Date.now() / 1000)),
    }), { hostname: 'c.tieba.baidu.com' }), true);
  } catch (error) {
    if (credentials.migration || error.risk || error.retryable === false || !stoken) throw error;
    log('客户端未确认成功，使用同账号 STOKEN 尝试网页兜底');
    await sleep(timing.webDelayMs);
    return signResult(await web(), false);
  }
}

async function signWithRetries(account, forum, credentials, initialTbs) {
  if (credentials.migration) {
    await randomWait(timing.minDelay, timing.maxDelay);
    return submitSign(forum, credentials, initialTbs);
  }
  let tbs = initialTbs;
  for (let round = 1; round <= maxRounds; round++) {
    try {
      if (round > 1) {
        log(`签到重试 ${round}/${maxRounds}，刷新校验值并进行轮间节流`);
        if (signMode === 'web') {
          const session = await getWebSession(credentials);
          if (session.forums.some(item => item.forum_name === forum.forum_name && String(item.is_sign) === '1')) {
            return { outcome: 'alreadyComplete', message: '关注列表回读确认今日已签到' };
          }
          tbs = session.tbs;
        } else {
          tbs = await getTbs(credentials.credential);
        }
        await randomWait(60, 90);
      }
      if (signMode === 'client') {
        if (timing.restEvery && account.clientAttempts && account.clientAttempts % timing.restEvery === 0) {
          if (verbose) log(`账号 ${account.index} · 客户端签到批次休息`);
          await randomWait(timing.restMin, timing.restMax);
        }
        await randomWait(timing.minDelay, timing.maxDelay);
        account.clientAttempts++;
      } else {
        await sleep(timing.webDelayMs);
      }
      return await submitSign(forum, credentials, tbs);
    } catch (error) {
      if (error.risk || error.retryable === false || round === maxRounds) throw error;
      log(`第 ${round} 次未确认成功，安排安全重试；凭据和原始响应已隐藏`);
    }
  }
}

// 关联源码明确使用这两个官方字段。缺失或异常时仅标记未返回。
function forumProgress(forum) {
  const numeric = value => (typeof value === 'number' || typeof value === 'string') &&
    /^\d+$/.test(String(value)) ? String(value) : '未返回';
  const title = webForumList === 'desktop' && forum.desktopLevelTitle;
  const safeTitle = logNames && typeof title === 'string' && /^[\p{L}\p{N}·（）() -]{1,40}$/u.test(title);
  return `关注列表快照，等级 ${numeric(forum.user_level)}，经验值 ${numeric(forum.user_exp)}` +
    (safeTitle ? `，等级称号 ${title}` : '');
}

function planForums(forums) {
  if (signScope === 'list') {
    const byName = new Map(forums.map(forum => [forum.forum_name, forum]));
    return targetForums.map(name => byName.get(name) || { forum_name: name });
  }
  if (signScope === 'blocklist') {
    const excluded = new Set(excludedForums);
    return forums.filter(forum => !excluded.has(forum.forum_name));
  }
  return forums;
}

function readForumList(value, separator = /\r?\n/) {
  const names = (value || '').split(separator).map(name => name.trim()).filter(Boolean);
  if (names.some(name => /[\x00-\x1f\x7f]/.test(name))) throw failure('贴吧清单含无效控制字符');
  return [...new Set(names)];
}

function accountCredentials(accountLine) {
  const split = accountLine.indexOf('|');
  const credential = split < 0 ? accountLine : accountLine.slice(0, split).trim();
  const stoken = split < 0 ? undefined : accountLine.slice(split + 1).trim();
  return { credential, stoken };
}

function unquoteCookieValue(value) {
  return value.length >= 2 && ['"', "'"].includes(value[0]) && value.at(-1) === value[0]
    ? value.slice(1, -1) : value;
}

function cookieCredentials(accountLine) {
  const input = unquoteCookieValue(accountLine.replace(/^Cookie[ \t]*:[ \t]*/i, '').trim());
  const isCache = input.startsWith('{');
  let entries;
  if (isCache) {
    try {
      entries = Object.entries(JSON.parse(input));
    } catch {
      throw failure('旧 Cookie 缓存必须是单行 JSON 对象');
    }
  } else {
    entries = input.split(';').filter(segment => segment.trim()).map(segment => {
      const equals = segment.indexOf('=');
      if (equals < 0) throw failure('完整 Cookie 项必须是名称和值');
      return [segment.slice(0, equals), segment.slice(equals + 1)];
    });
  }
  const fields = new Map();
  const extraCookies = [];
  for (const [name, value] of entries) {
    const label = name.trim();
    const key = label.toUpperCase();
    if (!COOKIE_FIELDS.has(key)) {
      if (isCache || typeof value !== 'string' || !/^[!#$%&'*+.^_\x60|~0-9A-Za-z-]+$/.test(label) ||
          /[^\x20-\x7e]/.test(value.trim())) continue;
      extraCookies.push(`${label}=${value.trim()}`);
      secrets.push(`${label}=${value.trim()}`);
      if (value.trim().length >= 8) secrets.push(value.trim());
      continue;
    }
    if (typeof value !== 'string' || /[\x00-\x1f\x7f]/.test(value.trim())) {
      throw failure('Cookie 凭据必须是同一行内的文本值');
    }
    const normalized = isCache ? value.trim() : unquoteCookieValue(value.trim());
    if (fields.has(key) && fields.get(key) !== normalized) throw failure('同一行 Cookie 中的账号凭据值冲突');
    fields.set(key, normalized);
  }
  return {
    credential: fields.get('BDUSS') || '',
    stoken: fields.get('STOKEN'),
    cuid: fields.get('CUID'),
    extraCookies,
  };
}

function webCookieHeader({ credential, stoken, cuid, extraCookies = [] }) {
  return [`BDUSS=${credential}`, stoken && `STOKEN=${stoken}`, cuid && `CUID=${cuid}`, ...extraCookies]
    .filter(Boolean).join('; ');
}

function readAccountLines(value) {
  return (value || '').split(/\r?\n/).map(line => line.trim()).filter(line => line && !/^Cookie\s*:\s*$/i.test(line));
}

function parseAccountLine(line) {
  try {
    if (/^BDUSS\s*=/i.test(line) && !line.includes(';') && line.includes('|')) {
      return accountCredentials(line.replace(/^BDUSS\s*=\s*/i, ''));
    }
    if (line.includes(';') || /^(?:\{|Cookie\s*:|["']?(?:BDUSS|STOKEN|CUID)\s*=)/i.test(line)) {
      return cookieCredentials(line);
    }
    return accountCredentials(line);
  } catch (error) {
    return { credential: '', parseError: safeError(error) };
  }
}

function mergeCredentials(accounts) {
  const merged = [];
  const known = new Map();
  for (const account of accounts) {
    secrets.push(account.credential, account.stoken, account.cuid);
    // 空凭据需要在各自的账号阶段报告错误。
    const previous = account.credential && known.get(account.credential);
    if (previous) {
      if (account.migration || previous.migration) continue;
      const compatible = !(previous.stoken && account.stoken && previous.stoken !== account.stoken) &&
        !(previous.cuid && account.cuid && previous.cuid !== account.cuid);
      if (compatible && !previous.extraCookies?.length && account.extraCookies?.length) {
        previous.extraCookies = account.extraCookies;
      }
      if (!previous.stoken && account.stoken) previous.stoken = account.stoken;
      if (!previous.cuid && account.cuid) previous.cuid = account.cuid;
      if (account.push) previous.push = [...new Set([...(previous.push || []), ...account.push])];
    } else {
      merged.push(account);
      if (account.credential) known.set(account.credential, account);
    }
  }
  return merged;
}

function readMigrationAccounts() {
  const result = [];
  const limit = (value, fallback, maximum) => {
    const parsed = Number(value);
    return value === undefined || !Number.isFinite(parsed) ? fallback : Math.max(1, Math.min(Math.floor(parsed), maximum));
  };
  for (const line of (process.env.DAILY_ACCOUNTS || '').split(/\r?\n/)) {
    const divider = line.indexOf('|');
    if (divider < 1 || line.slice(0, divider).trim().toUpperCase() !== 'TIEBA') continue;
    const raw = line.slice(divider + 1).trim();
    secrets.push(raw);
    const migration = { dry: process.env.DAILY_DRY_RUN === '1' };
    try {
      const options = JSON.parse(process.env.DAILY_OPTIONS || '{}');
      if (!options || typeof options !== 'object' || Array.isArray(options)) throw failure('聚合选项必须为对象');
      const settings = options.TIEBA || {};
      if (typeof settings !== 'object' || Array.isArray(settings) || Object.keys(settings).some(key => /cookie|token|password|phone|url/i.test(key))) {
        throw failure('贴吧聚合选项不得含账号凭据');
      }
      const original = raw.startsWith('{') ? JSON.parse(raw) : { cookie: raw };
      if (!original || typeof original !== 'object' || Array.isArray(original)) throw failure('贴吧聚合账号必须是对象或 Cookie');
      const config = { ...settings, ...original };
      if (typeof config.cookie !== 'string' || !config.cookie.trim() || config.proxy) throw failure('旧贴吧账号需要有效 Cookie 并且使用官方域');
      migration.maxPages = limit(config.max_pages, 3, 5);
      migration.maxForums = limit(config.max_forums, 20, 50);
      const account = cookieCredentials(config.cookie);
      if (!account.credential) throw failure('旧贴吧账号 Cookie 缺少 BDUSS');
      result.push({ credential: account.credential, migration });
    } catch {
      result.push({ credential: '', parseError: '旧聚合贴吧行的 Cookie 或选项配置有误', migration });
    }
  }
  return result;
}

function environmentInteger(name, fallback, min, max) {
  const value = process.env[name];
  if (value === undefined || value === '') return fallback;
  if (!/^\d+$/.test(value) || Number(value) < min || Number(value) > max) {
    throw failure(`${name} 必须是 ${min} 到 ${max} 的整数`);
  }
  return Number(value);
}

function readTiming() {
  const webDelayMs = environmentInteger('TIEBA_DELAY_MS', 5000, 0, 600000);
  const minDelay = environmentInteger('TIEBA_MIN_DELAY', 5, 0, 600);
  const maxDelay = environmentInteger('TIEBA_MAX_DELAY', minDelay, 0, 600);
  const restEvery = environmentInteger('TIEBA_REST_EVERY', 0, 0, 10000);
  const restMin = environmentInteger('TIEBA_REST_MIN', 60, 0, 3600);
  const restMax = environmentInteger('TIEBA_REST_MAX', Math.max(restMin, 90), 0, 3600);
  if (minDelay > maxDelay || restMin > restMax) throw failure('客户端最小等待或休息时长不能超过对应最大值');
  return { webDelayMs, minDelay, maxDelay, restEvery, restMin, restMax };
}

function forumLabel(name, index) {
  return logNames ? `${name}吧` : `第 ${index + 1} 个贴吧`;
}

async function getShortTbs({ credential, stoken, cuid }) {
  const data = await requestResponse('/mo/q/newmoindex?need_user=1', credential, null,
    { stoken, cuid, referer: TIEBA_REFERER });
  if (typeof data.data?.tbs === 'string') secrets.push(data.data.tbs);
  if (typeof data.data?.itb_tbs === 'string') secrets.push(data.data.itb_tbs);
  if (hasRisk(data)) throw riskFailure('操作');
  if (webCode(data) !== '0' || ![true, 1, '1'].includes(data.data?.is_login) ||
      typeof data.data.tbs !== 'string' || !data.data.tbs.trim()) {
    throw failure('关注校验值未确认，请检查账号登录状态');
  }
  publicIdentity(data);
  return data.data.tbs;
}

async function followNamedForums(account, credentials) {
  let shortTbs;
  for (const [index, name] of followForums.entries()) {
    try {
      await stage(account, '关注指定贴吧', async () => {
        shortTbs = shortTbs || await getShortTbs(credentials);
        await sleep(timing.webDelayMs);
        const { credential, stoken, cuid } = credentials;
        const data = await requestResponse(`/i/submit/add_user_favoforum?_t=${Date.now()}`, credential,
          { tbs: shortTbs, kw: name, ie: 'utf-8' }, { stoken, cuid, referer: TIEBA_REFERER });
        if (hasRisk(data)) throw riskFailure('操作');
        if (String(data.error_no) === '36') return { outcome: 'alreadyComplete', message: '已关注' };
        if (data.is_done === true) return { message: '关注成功' };
        if (String(data.error_no) === '29') throw failure('官方接口返回贴吧不存在');
        throw failure('贴吧关注未获业务确认');
      }, { name: `关注 ${forumLabel(name, index)}` });
    } catch (error) {
      if (!shortTbs || error.risk) {
        record(account, '关注指定贴吧', 'skipped', followForums.length - index - 1);
        if (error.risk) throw error;
        break;
      }
    }
  }
}

async function runConfiguredFollow(account, credentials) {
  if (followRequested && followForums.length) {
    await followNamedForums(account, credentials);
  } else {
    record(account, '关注指定贴吧', 'skipped');
    if (followRequested) log('未填写 TIEBA_FOLLOW_FORUMS，已跳过关注，继续签到');
  }
}

function numericMetric(value) {
  if (!['number', 'string'].includes(typeof value) || !/^\d{1,12}$/.test(String(value))) return null;
  return Number(value);
}

async function getGrowthDetails({ credential, cuid }) {
  const data = await requestResponse(`/mo/q/usergrowth/showUserGrowth?client_type=2&client_version=${GROWTH_CLIENT_VERSION}`,
    credential, null, { cuid });
  if (typeof data.data?.tbs === 'string') secrets.push(data.data.tbs);
  if (hasRisk(data)) throw riskFailure('操作');
  if (String(data.no) !== '0' || !data.data || typeof data.data !== 'object' || Array.isArray(data.data)) {
    throw failure('成长列表业务失败或响应结构变化');
  }
  publicIdentity(data);
  return data.data;
}

function completedGrowthSign(details) {
  const tabs = Array.isArray(details.tab_list) ? details.tab_list : [];
  return tabs.some(tab => Array.isArray(tab?.task_type_list) && tab.task_type_list.some(group =>
    Array.isArray(group?.task_list) && group.task_list.some(task =>
      task?.act_type === 'page_sign' && String(task.sort_status) === '-1')));
}

async function growthStatus({ credential, cuid }, details) {
  const widget = await requestResponse('/c/f/widget/getUserTaskInfo', credential, {
    BDUSS: credential, cuid, push_switch: '1', _client_version: GROWTH_CLIENT_VERSION, _client_type: '2',
  }, { hostname: 'tiebac.baidu.com', cuid, userAgent: `TiebaWidgets/${GROWTH_CLIENT_VERSION}` });
  if (hasRisk(widget)) throw riskFailure('操作');
  if (String(widget.error_code) !== '0' || ![true, 1, '1'].includes(widget.data?.is_login) || !widget.data.user_info) {
    throw failure('成长状态业务失败或响应结构变化');
  }
  publicIdentity(widget);
  const current = Array.isArray(details.level_info) && details.level_info.find(level => String(level?.is_current) === '1');
  return {
    growthValue: numericMetric(widget.data.user_info.growth_value),
    tiebaCurrency: numericMetric(widget.data.user_info.tmoney_value) ?? numericMetric(details.tmoney?.current),
    level: numericMetric(current?.level),
    nextLevelThreshold: numericMetric(current?.next_level_value),
  };
}

function describeGrowth(growth) {
  return `成长值 ${growth.growthValue ?? '未返回'}，贴吧币 ${growth.tiebaCurrency ?? '未返回'}，当前等级 ${growth.level ?? '未返回'}，下一级门槛 ${growth.nextLevelThreshold ?? '未返回'}`;
}

async function runGrowth(account, credentials, tbs) {
  if (!growthEnabled) return;
  const { credential, cuid } = credentials;
  let details;
  try {
    await stage(account, '成长每日签到', async () => {
      await sleep(timing.webDelayMs);
      const data = await requestResponse('/mo/q/usergrowth/commitUGTaskInfo', credential,
        { tbs, act_type: 'page_sign', cuid, scene_name: 'taskCenter' },
        { cuid, userAgent: `tieba/${GROWTH_CLIENT_VERSION}` });
      if (hasRisk(data)) throw riskFailure('操作');
      const ids = data.data?.success_task_ids;
      const toast = data.data?.toast;
      const confirmed = Array.isArray(ids) && ids.some(id => String(id) === '20');
      const notified = toast && typeof toast === 'object' && !Array.isArray(toast) && Object.keys(toast).length > 0;
      if (String(data.no) === '0' && (confirmed || notified)) return { message: '成长每日签到成功' };
      details = await getGrowthDetails(credentials);
      if (completedGrowthSign(details)) return { outcome: 'alreadyComplete', message: '成长列表确认每日签到已完成' };
      throw failure('成长每日签到未获业务确认');
    });
  } catch (error) {
    if (error.risk) {
      record(account, '读取成长状态', 'skipped');
      return;
    }
  }
  try {
    await stage(account, '读取成长状态', async () => {
      details = details || await getGrowthDetails(credentials);
      account.growth = await growthStatus(credentials, details);
      if (Object.values(account.growth).every(value => value === null)) {
        throw failure('成长状态没有返回可核验的数据');
      }
      return { message: describeGrowth(account.growth) };
    });
  } catch {
    // 阶段记录失败与业务退出码。
  }
}

async function runAccount(account, credentials, totalAccounts, authOnly = false, blocked = false) {
  const { credential, stoken, cuid, migration } = credentials;
  const mode = migration ? 'client' : signMode;
  const dry = dryRun || migration?.dry;
  const accountStarted = Date.now();
  const accountLabel = `账号 ${account.index}/${totalAccounts}`;
  account.clientAttempts = 0;
  account.stageNumber = 0;
  displayedIdentities.clear();
  log(`==== ${accountLabel} 开始 ====`);
  log(`🕐 开始时间：${localDateTime(accountStarted)}`);
  try {
    if (blocked) {
      account.failed = true;
      account.status = 'skipped';
      account.authChecks = {login: 'skipped', growth: 'skipped'};
      for (const task of TASKS) record(account, task, 'skipped');
      log(`⏭️ 账号 ${account.index} · 贴吧验证或限流已停止本站后续请求`);
      return;
    }
    await stage(account, '凭据检查', async () => {
      if (credentials.parseError) throw failure(credentials.parseError);
      if (!/^[A-Za-z0-9._~+/=-]+$/.test(credential) || (stoken && !/^[A-Za-z0-9._~+/=|%-]+$/.test(stoken)) ||
          (cuid && !/^[A-Za-z0-9._~+/=|%-]+$/.test(cuid))) {
        throw failure('账号凭据缺失或格式错误，请检查 BDUSS、STOKEN、CUID 并用换行分隔账号');
      }
      return { message: authOnly ? '本人凭据格式有效，仅核对登录与成长账号状态' : migration ? `凭据格式通过，客户端最多读取 ${migration.maxPages} 页、签到 ${migration.maxForums} 个吧` :
        `凭据格式通过，签到模式 ${mode}，范围 ${signScope}，最多 ${maxRounds} 轮，网页兜底 ${stoken ? '已配置' : '未配置'}` };
    });
    if (dry) {
      const planned = planForums([]).length;
      const selection = signScope === 'list' ? `指定 ${planned} 个去重吧名` : `排除清单 ${excludedForums.length} 项`;
      for (const task of TASKS.slice(1, -1)) record(account, task, 'skipped');
      await stage(account, '断网演练', async () => {
        if (authOnly) return { message: 'DRY_RUN_OK 只读登录流程，实际请求 0 次' };
        if (migration) return { message: `DRY_RUN_OK 原聚合最多 ${migration.maxPages} 页、${migration.maxForums} 个吧，实际请求 0 次` };
        if (growthEnabled && !cuid) throw failure('启用成长任务需要同账号 CUID');
        const desktop = mode === 'web' && webForumList === 'desktop' ? '，桌面网页关注分页已启用' : '';
        return { message: `DRY_RUN_OK 签到范围 ${signScope}，${selection}，指定关注 ${followRequested ? followForums.length : 0} 项，成长任务 ${growthEnabled ? '已启用' : '未启用'}，实际请求 0 次${desktop}` };
      });
      account.status = 'dry-run';
      return;
    }
    record(account, '断网演练', 'skipped');
    if (authOnly) {
      account.authChecks = {login: 'failed', growth: 'skipped'};
      await stage(account, '获取登录校验值', async () => {
        await getTbs(credential);
        account.authChecks.login = 'success';
        return {message: '已核验官方网页登录会话'};
      });
      if (cuid) {
        account.authChecks.growth = 'failed';
        await stage(account, '读取成长状态', async () => {
          const state = await getGrowthDetails(credentials);
          if (typeof state.tbs !== 'string' || !state.tbs.trim() || !state.user || typeof state.user !== 'object' || Array.isArray(state.user)) {
            throw failure('官方成长接口未确认本人登录');
          }
          account.authChecks.growth = 'success';
          return {message: '已核验本人客户端成长账号状态'};
        });
      } else {
        record(account, '读取成长状态', 'skipped');
        log(`⏭️ 账号 ${account.index} · 已核对登录状态，成长账号检查需要本人 CUID`);
      }
      for (const task of ['关注指定贴吧', '读取关注贴吧', '逐吧签到', '成长每日签到']) record(account, task, 'skipped');
      account.status = 'success';
      return;
    }
    if (migration) record(account, '关注指定贴吧', 'skipped');
    // 网页签到从同一个响应读取校验值和关注列表。显式关注自己先验证会话，再由这次快照确认新关注。
    if (mode === 'web') await runConfiguredFollow(account, credentials);
    const { tbs, forums: webForums } = await stage(account, '获取登录校验值', async () => {
      if (mode === 'web') return { ...(await getWebSession(credentials)), message: '已验证网页登录状态并获取校验值' };
      return { tbs: await getTbs(credential), message: '已验证客户端登录状态并获取校验值' };
    });
    if (mode === 'client' && !migration) await runConfiguredFollow(account, credentials);
    const { forums } = await stage(account, '读取关注贴吧', async () => {
      if (mode === 'client') { const forums = await clientForums(credential, migration); return { forums, message: `已读取 ${forums.length} 个关注贴吧` }; }
      if (webForumList === 'desktop') {
        const forums = await readDesktopForums(credentials, webForums);
        return { forums, message: `合并已验证的网页登录状态与桌面关注列表，共 ${forums.length} 个吧` };
      }
      return { forums: webForums, message: `复用网页登录响应的关注状态，共 ${webForums.length} 个吧` };
    });
    const targets = migration ? forums.slice(0, migration.maxForums) : planForums(forums);
    account.business.selectedForums = targets.length;
    const scope = migration ? '原聚合分页范围' : signScope;
    if (targets.length) {
      log(`▶ 阶段 ${++account.stageNumber} · 逐吧签到`);
      log(`🎯 开始签到 ${targets.length} 个贴吧 · 范围：${scope}`);
    } else {
      await stage(account, '逐吧签到', async () => ({ outcome: 'skipped', message: '本账号没有符合范围的贴吧' }));
    }
    let stopped = false;
    let processed = 0;
    for (let index = 0; index < targets.length; index++) {
      const forum = targets[index];
      const forumName = logNames ? `【${forum.forum_name}】吧` : '贴吧';
      const item = { label: `📋 ${forumName}(${index + 1}/${targets.length})`, details: forumProgress(forum) };
      try {
        const result = await stage(account, '逐吧签到', async () => {
          if (mode === 'client' && !forum.id) throw failure('指定贴吧未在客户端关注列表中找到，缺少签到所需的贴吧编号');
          if (String(forum.is_sign) === '1') return { outcome: 'alreadyComplete', message: '关注列表确认今日已签到' };
          return await signWithRetries(account, forum, credentials, tbs);
        }, { item });
        if (result.bonusPoints !== undefined) {
          account.business.rewardReports++;
          account.business.bonusPoints += result.bonusPoints;
        }
      } catch (error) {
        if (error.risk) {
          stopped = true;
          const remaining = targets.length - index - 1;
          record(account, '逐吧签到', 'skipped', remaining);
          log(`⏭️ 账号 ${account.index} · 风控停止，剩余 ${remaining} 个贴吧已跳过`);
          break;
        }
      } finally {
        processed++;
        if (processed % 10 === 0 || processed === targets.length || stopped) {
          log(`📊 签到进度：${processed}/${targets.length} (${(100 * processed / targets.length).toFixed(1)}%)`);
        }
      }
    }
    if (!migration && growthEnabled && !stopped && cuid) {
      await runGrowth(account, credentials, tbs);
    } else {
      if (!migration && growthEnabled && !stopped) {
        try {
          await stage(account, '成长每日签到', async () => { throw failure('启用成长任务需要同账号 CUID'); });
        } catch { /* 保留已完成的普通签到。 */ }
      } else {
        record(account, '成长每日签到', 'skipped');
      }
      record(account, '读取成长状态', 'skipped');
    }
    account.status = account.failed ? 'failure' : 'success';
  } catch (error) {
    if (authOnly && (error.risk || error.stopSite)) account.authVerificationStopped = true;
    account.failed = true;
    account.status = 'failure';
    for (const task of TASKS) {
      if (Object.values(account.task_details[task]).every(count => count === 0)) record(account, task, 'skipped');
    }
  } finally {
    delete account.clientAttempts;
    delete account.stageNumber;
    const accountFinished = Date.now();
    account.elapsedMs = accountFinished - accountStarted;
    const tasks = account.tasks;
    const forumTotals = account.business.selectedForums
      ? [`🎯 签到贴吧 · 总数：${account.business.selectedForums}`, ...outcomeLines(account.task_details['逐吧签到'])] : [];
    logStatistics(`${accountLabel} 任务统计`, [
      `最终状态：${STATUS_LABELS[account.status]}`,
      ...forumTotals,
      `📋 任务统计 · 总数：${tasks.total}`,
      ...outcomeLines(tasks),
      `⏱️ 用时：${seconds(account.elapsedMs)}`,
      `🕐 完成时间：${localDateTime(accountFinished)}`,
    ]);
    log(`==== ${accountLabel} 完成 ====`);
  }
}

function notificationEnabled() {
  const value = (process.env.QINGLONG_NOTIFY ?? '').trim().toLowerCase();
  if (value && value !== 'auto') return enabled(value);
  if (process.env.QINGLONG_NOTIFY_SCRIPTS === undefined) return true;
  const selectors = process.env.QINGLONG_NOTIFY_SCRIPTS.split(/[,;\s]+/).filter(Boolean);
  const scriptPath = __filename.replace(/\\/g, '/').split('/scripts/').pop();
  const names = [CATALOG_ID, TITLE, '百度贴吧关注吧签到', path.basename(__filename), scriptPath, RELEASE_FILENAME, `scripts/${RELEASE_FILENAME}`, ...NOTIFICATION_ALIASES];
  return selectors.some(selector => {
    const pattern = selector.split('*').map(part => part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*');
    return names.some(name => new RegExp(`^${pattern}$`).test(name));
  });
}

// 通知在有超时的子进程中执行，屏蔽通知器输出，保持业务退出码。
function runNotifier(command, args, payload) {
  return new Promise(resolve => {
    let child;
    try {
      const env = { ...process.env };
      for (const name of ['BDUSS', 'STOKEN', 'TIEBA_BDUSS', 'TIEBA_COOKIE', 'TIE_BA_COOKIE',
        'TIEBA_CONFIG', 'TIEBA_CUID', 'DAILY_ACCOUNTS', 'DAILY_OPTIONS']) delete env[name];
      child = spawn(command, args, { env, stdio: ['pipe', 'ignore', 'ignore'] });
    } catch {
      resolve('unavailable');
      return;
    }
    const timer = setTimeout(() => { child.kill('SIGKILL'); resolve('failed'); }, 15000);
    child.on('error', () => { clearTimeout(timer); resolve('unavailable'); });
    child.on('close', code => {
      clearTimeout(timer);
      resolve(code === 0 ? 'sent' : code === 2 ? 'unavailable' : 'failed');
    });
    child.stdin.on('error', () => {});
    child.stdin.end(JSON.stringify(payload));
  });
}

async function sendPushplus(body) {
  const token = process.env.PUSHPLUS_TOKEN || process.env.SCKEY;
  if (!token) return '未配置 PushPlus';
  secrets.push(token);
  try {
    const data = await requestResponse('/send', null, { token, title: TITLE, content: body, template: 'txt', channel: 'wechat' },
      { hostname: 'www.pushplus.plus', json: true });
    if (data.code !== 200) throw failure('PushPlus 未明确受理');
    return 'PushPlus 请求已受理';
  } catch { return 'PushPlus 发送失败，保留业务退出码'; }
}

function combineResults(accounts) {
  const tasks = stats();
  const details = taskDetails();
  const business = { selectedForums: 0, rewardReports: 0, bonusPoints: 0 };
  for (const account of accounts) {
    for (const key of Object.keys(tasks)) tasks[key] += account.tasks[key];
    for (const key of Object.keys(business)) business[key] += account.business[key];
    for (const name of TASKS) {
      for (const outcome of Object.values(OUTCOMES)) details[name][outcome] += account.task_details[name][outcome];
    }
  }
  return { tasks, task_details: details, business };
}

function describeTasks(details) {
  return TASKS.map(name => {
    const counts = details[name];
    return `${name}：成功 ${counts.success}，已完成 ${counts.already_complete}，跳过 ${counts.skipped}，失败 ${counts.failed}`;
  });
}

function describeBusiness(business) {
  const line = `本次贴吧目标 ${business.selectedForums} 个`;
  if (!business.rewardReports) return line;
  return `${line}，${business.rewardReports} 个签到结果返回奖励，合计 ${business.bonusPoints} 经验值`;
}

function describeAccounts(summary) {
  return `账号总数 ${summary.accounts}，成功 ${summary.success}，演练 ${summary.dryRunAccounts}，失败 ${summary.failed}，未执行 ${summary.unprocessedAccounts}`;
}

function notificationBody(summary, footer) {
  const totals = summary.tasks;
  const lines = [describeAccounts(summary), `模式 ${summary.mode}，状态 ${summary.status}`,
    `任务总计 ${totals.total} 项，成功 ${totals.success}，已完成 ${totals.alreadyComplete}，跳过 ${totals.skipped}，失败 ${totals.failed}，业务耗时 ${Date.now() - started}ms`,
    ...describeTasks(summary.task_details)];
  if (summary.mode === 'live' && !summary.configError) lines.push(describeBusiness(summary.business));
  if (summary.configError) lines.push(`配置错误：${summary.configError}`);
  for (const account of summary.accountResults) {
    const sign = account.task_details['逐吧签到'];
    lines.push(`账号 ${account.index}：${account.status}，耗时 ${account.elapsedMs}ms，签到成功 ${sign.success}，已完成 ${sign.already_complete}，跳过 ${sign.skipped}，失败 ${sign.failed}${account.failureReasons.length ? '，' + account.failureReasons.join('；') : ''}`);
    if (account.growth) lines.push(`账号 ${account.index} · ${describeGrowth(account.growth)}`);
  }
  return [...lines.map(line => clean(line)), footer].join('\n');
}

function groupNotificationText(body, limit) {
  const bytes = Buffer.from(`${TITLE}\n${body}`);
  if (bytes.length <= limit) return bytes.toString();
  const suffix = '\n完整汇总见任务日志\n' + body.slice(body.lastIndexOf('\n') + 1);
  return bytes.subarray(0, limit - Buffer.byteLength(suffix)).toString().replace(/\uFFFD$/, '') + suffix;
}

async function sendAdditionalNotifications(summary, fullBody, footer) {
  const routes = [];
  if (process.env.TIEBA_SERVERCHAN_KEY) routes.push({ type: 'serverchan', key: process.env.TIEBA_SERVERCHAN_KEY });
  if (process.env.TIEBA_PUSHDEER_KEY) routes.push({ type: 'pushdeer', key: process.env.TIEBA_PUSHDEER_KEY });
  if (process.env.TIEBA_LARK_WEBHOOK) routes.push({ type: 'lark', key: process.env.TIEBA_LARK_WEBHOOK });
  if (process.env.TIEBA_WECHAT_KEY) routes.push({ type: 'wechat', key: process.env.TIEBA_WECHAT_KEY });
  for (const route of legacyConfig.push) {
    const indices = accountConfigs.flatMap((account, index) =>
      Array.isArray(account.push) && account.push.includes(route.name) ? [index + 1] : []);
    if (indices.length) routes.push({ ...route, indices });
  }
  const destinations = new Map();
  for (const route of routes) {
    const key = `${route.type}:${route.key}`;
    const previous = destinations.get(key);
    if (!previous) destinations.set(key, route);
    else if (!route.indices || (previous.indices && route.indices)) {
      destinations.set(key, { ...route, indices: route.indices ? [...new Set([...previous.indices, ...route.indices])] : undefined });
    }
  }
  const results = [];
  for (const route of destinations.values()) {
    const accounts = route.indices ? summary.accountResults.filter(a => route.indices.includes(a.index)) : summary.accountResults;
    const failed = accounts.filter(a => a.failed).length;
    const body = route.indices ? notificationBody({
      ...summary, ...combineResults(accounts), accountResults: accounts, accounts: route.indices.length,
      status: summary.configError ? summary.status : failed ? (failed === accounts.length ? 'failure' : 'partial-failure') : 'success',
      success: accounts.filter(a => a.status === 'success').length, dryRunAccounts: 0,
      failed, unprocessedAccounts: route.indices.length - accounts.length,
    }, footer) : fullBody;
    try {
      if (route.type === 'serverchan') {
        if (!/^[A-Za-z0-9_-]+$/.test(route.key)) throw failure('通知密钥格式无效');
        const data = await requestResponse('/' + encodeURIComponent(route.key) + '.send', null,
          { title: TITLE, desp: body }, { hostname: 'sctapi.ftqq.com' });
        if (String(data.data?.errno) !== '0') throw failure('Server酱未明确受理');
        results.push('Server酱请求已受理');
      } else if (route.type === 'pushdeer') {
        const data = await requestResponse('/message/push', null,
          { pushkey: route.key, text: TITLE, desp: body, type: 'markdown' }, { hostname: 'api2.pushdeer.com' });
        if (String(data.code) !== '0') throw failure('PushDeer未明确受理');
        results.push('PushDeer请求已受理');
      } else if (route.type === 'lark') {
        const url = new URL(route.key);
        if (url.protocol !== 'https:' || !['open.feishu.cn', 'open.larksuite.com'].includes(url.host) ||
            url.username || url.password || url.hash || url.search ||
            !/^\/open-apis\/bot\/v2\/hook\/[A-Za-z0-9_-]+$/.test(url.pathname)) {
          throw failure('飞书或 Lark Webhook 格式无效');
        }
        const data = await requestResponse(url.pathname, null,
          { msg_type: 'text', content: { text: groupNotificationText(body, 9500) } },
          { hostname: url.hostname, json: true });
        if (data.code !== 0) throw failure('飞书或 Lark 未明确受理');
        results.push('飞书或 Lark 请求已受理');
      } else if (route.type === 'wechat') {
        if (!/^[A-Za-z0-9_-]+$/.test(route.key)) throw failure('企业微信群机器人密钥格式无效');
        const data = await requestResponse('/cgi-bin/webhook/send?key=' + encodeURIComponent(route.key), null,
          { msgtype: 'text', text: { content: groupNotificationText(body, 2048) } },
          { hostname: 'qyapi.weixin.qq.com', json: true });
        if (data.errcode !== 0) throw failure('企业微信未明确受理');
        results.push('企业微信请求已受理');
      }
    } catch { results.push('附加通知发送失败，保留业务退出码'); }
  }
  return results.length ? results.join('；') : '未配置附加通知';
}

async function notifyPanel(body) {
  const api = typeof QLAPI === 'undefined' ? null : QLAPI;
  if (typeof api?.systemNotify === 'function') {
    let timer;
    try {
      const timeout = new Promise((_, reject) => {
        timer = setTimeout(() => reject(failure('青龙通知超时')), 15000);
      });
      const result = await Promise.race([api.systemNotify({ title: TITLE, content: body }), timeout]);
      if (result === false || (result?.code != null && !['0', '200'].includes(String(result.code)))) throw failure('青龙通知未受理');
      return '青龙通知已发送';
    } catch {
      return '青龙通知发送失败，保留业务退出码';
    } finally {
      clearTimeout(timer);
    }
  }
  const directories = [process.env.QINGLONG_NOTIFY_DIR, __dirname, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  const payload = { title: TITLE, body };
  const sent = '青龙通知已发送';
  const failed = '青龙通知发送失败，保留业务退出码';
  const jsCode = `let input='';
    process.stdin.on('data', chunk => input += chunk);
    process.stdin.on('end', async () => {
      let notifier;
      try { notifier = require(process.argv[1]); }
      catch { process.exitCode = 2; return; }
      if (typeof notifier.sendNotify !== 'function') { process.exitCode = 2; return; }
      try {
        const payload = JSON.parse(input);
        if (await notifier.sendNotify(payload.title, payload.body) === false) process.exitCode = 1;
      } catch { process.exitCode = 1; }
    });`;
  for (const directory of [...new Set(directories)]) {
    const filename = path.resolve(directory, 'sendNotify.js');
    if (!fs.existsSync(filename)) continue;
    const outcome = await runNotifier(process.execPath, ['-e', jsCode, filename], payload);
    if (outcome !== 'unavailable') return outcome === 'sent' ? sent : failed;
  }
  const pythonCode = `import sys, json
sys.path[:0] = sys.argv[1:]
try:
    from notify import send
except ImportError:
    sys.exit(2)
if not callable(send):
    sys.exit(2)
payload = json.load(sys.stdin)
if send(payload['title'], payload['body']) is False:
    sys.exit(1)`;
  const outcome = await runNotifier('python3', ['-c', pythonCode, ...directories], payload);
  if (outcome !== 'unavailable') return outcome === 'sent' ? sent : failed;
  return '青龙通知不可用，保留业务退出码';
}

async function notify(summary, body, footer) {
  if (dryRun || summary.mode === 'dry-run') return '断网演练已输出通知摘要';
  if (!notificationEnabled()) return '已通过通知开关关闭，已输出通知摘要';
  const panelStatus = await notifyPanel(body);
  const pushStatus = await sendPushplus(body);
  const additionalStatus = await sendAdditionalNotifications(summary, body, footer);
  return [panelStatus, pushStatus, additionalStatus].join('；');
}

async function main() {
  let configError = '';
  let cliBduss;
  let standaloneStoken = (process.env.STOKEN || '').trim();
  const standaloneCuid = (process.env.TIEBA_CUID || '').trim();
  const args = process.argv.slice(2);
  const authOnly = args.includes('--auth-check');
  for (let i = 0; i < args.length; i++) {
    const key = args[i];
    if (key === '--auth-check') continue;
    if (!['--bduss', '--stoken'].includes(key) || i + 1 >= args.length) { configError = '命令行支持 --auth-check、--bduss 和 --stoken，凭据选项必须提供值'; break; }
    const value = args[++i];
    secrets.push(value);
    if (key === '--bduss') cliBduss = value;
    else standaloneStoken = value.trim();
  }
  signMode = (process.env.TIEBA_SIGN_MODE || 'web').trim().toLowerCase();
  const rounds = process.env.TIEBA_MAX_ROUNDS || '1';
  const webSignApi = (process.env.TIEBA_WEB_SIGN_API || 'pc').trim().toLowerCase();
  if (!authOnly && (!['web', 'client'].includes(signMode) || !/^[1-5]$/.test(rounds) ||
      !['pc', 'mobile'].includes(webSignApi))) configError = '签到模式必须为 web/client，重试轮数必须为1至5，网页签到接口必须为 pc 或 mobile';
  maxRounds = Number(rounds);
  signScope = process.env.TIEBA_SIGN_SCOPE || 'all';
  if (!authOnly) try {
    webForumList = (process.env.TIEBA_WEB_FORUM_LIST || 'json').trim().toLowerCase();
    if (!['json', 'desktop'].includes(webForumList)) throw failure('网页关注列表来源必须为 json 或 desktop');
    if (webForumList === 'desktop' && signMode !== 'web') throw failure('桌面关注分页仅支持网页签到模式');
    targetForums = readForumList(process.env.TIEBA_TARGET_FORUMS);
    excludedForums = readForumList(process.env.TIEBA_EXCLUDED_FORUMS);
    if (!['all', 'list', 'blocklist'].includes(signScope)) throw failure('签到范围必须为 all、list 或 blocklist');
    if ((signScope === 'list') !== Boolean(targetForums.length) ||
        (signScope === 'blocklist') !== Boolean(excludedForums.length)) {
      throw failure('list 必须填写指定清单，blocklist 必须填写排除清单，all 必须将两份清单留空');
    }
    followForums = readForumList(process.env.TIEBA_FOLLOW_FORUMS, /[,，\r\n]+/);
    timing = readTiming();
  } catch (error) { configError = safeError(error); }
  const rawLines = cliBduss === undefined
    ? [process.env.BDUSS, process.env.TIEBA_BDUSS].flatMap(readAccountLines)
    : readAccountLines(cliBduss);
  const cookieLines = cliBduss === undefined
    ? [process.env.TIEBA_COOKIE, process.env.TIE_BA_COOKIE].flatMap(readAccountLines)
    : [];
  let configured = rawLines.map(parseAccountLine);
  const disabled = new Set();
  // 原文件配置通过环境 JSON 迁移；不读取旧绝对路径、工作流模块或 config.json。
  if (process.env.TIEBA_CONFIG) {
    secrets.push(process.env.TIEBA_CONFIG);
    try {
      const config = JSON.parse(process.env.TIEBA_CONFIG);
      if (!config || !Array.isArray(config.accounts) || !Array.isArray(config.push)) throw new Error();
      for (const a of config.accounts) {
        if (!a || typeof a.bduss !== 'string' || (a.stoken !== undefined && typeof a.stoken !== 'string') ||
            (a.cuid !== undefined && typeof a.cuid !== 'string') ||
            [a.bduss, a.stoken, a.cuid].some(value => /[\r\n]/.test(value ?? '')) ||
            (a.push !== undefined && !Array.isArray(a.push)) || typeof a.enable !== 'boolean') throw new Error();
        secrets.push(a.bduss, a.stoken, a.cuid);
      }
      for (const route of config.push) {
        if (!route || !['serverchan', 'pushdeer'].includes(route.type) || typeof route.name !== 'string' ||
            typeof route.key !== 'string' || !route.key.trim()) throw new Error();
        secrets.push(route.key);
      }
      if (new Set(config.push.map(r => r.name)).size !== config.push.length ||
          config.accounts.some(a => a.push?.some(name => !config.push.some(r => r.name === name)))) throw new Error();
      legacyConfig = config;
      if (rawLines.length) {
        // 同时给出两套账号容易将通知发给错误分组，显式拒绝歧义。
        configError = '检测到 BDUSS 账号行与旧 JSON 同时配置，请保留一种账号来源';
      } else {
        configured = config.accounts.filter(a => a.enable).map(a => ({
          credential: a.bduss.trim(), stoken: a.stoken?.trim() || undefined, cuid: a.cuid?.trim() || undefined, push: a.push,
        }));
        for (const account of config.accounts) {
          if (!account.enable) disabled.add(account.bduss.trim());
        }
        for (const account of configured) disabled.delete(account.credential);
      }
    } catch { configError = 'TIEBA_CONFIG 格式错误，请使用原 accounts/push 结构和有效通知分组'; }
  }
  secrets.push(...rawLines, ...cookieLines, standaloneStoken, standaloneCuid, process.env.SCKEY, process.env.PUSHPLUS_TOKEN,
    process.env.TIEBA_SERVERCHAN_KEY, process.env.TIEBA_PUSHDEER_KEY, process.env.TIEBA_LARK_WEBHOOK, process.env.TIEBA_WECHAT_KEY);
  for (const line of cookieLines) {
    const account = parseAccountLine(line);
    secrets.push(account.credential, account.stoken, account.cuid);
    if (!disabled.has(account.credential)) configured.push(account);
  }
  if (cliBduss === undefined) configured.push(...readMigrationAccounts().filter(account => !disabled.has(account.credential)));
  const parsedCredentials = mergeCredentials(configured);
  accountConfigs = parsedCredentials;
  const configuredAccounts = parsedCredentials.length;
  const dedicatedAccounts = parsedCredentials.filter(account => !account.migration);
  const allDry = dryRun || (configuredAccounts > 0 && parsedCredentials.every(account => account.migration?.dry));
  if (dedicatedAccounts.length > 1 && (standaloneStoken || standaloneCuid)) {
    configError = '多账号必须在各账号凭据中填写对应的 STOKEN 或 CUID，不能共享单账号设置';
  } else if (dedicatedAccounts.length === 1) {
    const account = dedicatedAccounts[0];
    account.stoken ??= standaloneStoken;
    account.cuid ??= standaloneCuid;
  }
  if (!configuredAccounts && !configError) configError = '请填写 BDUSS，每个非空行一个账号';
  log(`==== ${TITLE} 开始 ====`);
  log(`🕐 开始时间：${localDateTime(started)}`);
  log(`🎯 运行模式：${allDry ? '断网预演' : authOnly ? '只读登录检查' : '正式执行'}`);
  log(`👥 账号数量：${configuredAccounts}`);
  if (verbose && !configError && !authOnly) {
    log(`详细日志已启用，网页签到间隔 ${timing.webDelayMs}ms，客户端间隔 ${timing.minDelay} 至 ${timing.maxDelay} 秒，客户端批次间隔 ${timing.restEvery} 次`);
  }
  const accounts = [];
  let authVerificationStopped = false;
  if (configError) log(`❌ 配置错误：${configError}`);
  for (let index = 0; !configError && index < parsedCredentials.length; index++) {
    const account = { index: index + 1, ...combineResults([]), failed: false, status: 'failure', failureReasons: [] };
    accounts.push(account);
    await runAccount(account, parsedCredentials[index], configuredAccounts, authOnly, authVerificationStopped);
    authVerificationStopped ||= Boolean(account.authVerificationStopped);
    log(`📊 账号进度：${accounts.length}/${configuredAccounts} (${(100 * accounts.length / configuredAccounts).toFixed(1)}%)`);
  }
  const failed = accounts.filter(account => account.failed).length;
  const status = configError ? 'configuration-error' : failed ? (failed === accounts.length ? 'failure' : 'partial-failure') : allDry ? 'dry-run' : 'success';
  const summary = {
    catalogId: CATALOG_ID,
    mode: allDry ? 'dry-run' : 'live', status, accounts: configuredAccounts,
    success: accounts.filter(account => account.status === 'success').length,
    dryRunAccounts: accounts.filter(account => account.status === 'dry-run').length,
    failed, ...combineResults(accounts), accountResults: accounts,
    unprocessedAccounts: configuredAccounts - accounts.length,
    configError: configError ? clean(configError) : undefined,
  };
  if (authOnly) summary.results = accounts.map(account => ({account: account.index, ok: !account.failed,
    status: account.status === 'failure' ? 'failed' : account.status, checks: account.authChecks}));
  const {text: footer} = await qinglongRandomText({dryRun: allDry || !!configError || authVerificationStopped, timeoutMs: 3000, maxLength: 160});
  const body = notificationBody(summary, footer);
  try {
    summary.notification = await notify(summary, body, footer);
  } catch {
    log('⚠️ 通知模块异常，保留业务退出码');
    summary.notification = '通知模块异常';
  }
  summary.elapsedMs = Date.now() - started;
  summary.finishedAt = new Date().toISOString();
  summary.exitCode = configError || failed ? 1 : 0;
  const skippedAccounts = accounts.filter(account => account.status === 'skipped').length;
  logStatistics('汇总统计', [
    `最终状态：${STATUS_LABELS[status]}`,
    `📋 任务统计 · 总数：${summary.tasks.total}`,
    ...outcomeLines(summary.tasks),
    `👥 账号统计 · 总数：${summary.accounts}`,
    `✅ 成功：${summary.success}`,
    `🧪 预演：${summary.dryRunAccounts}`,
    `⏭️ 跳过：${skippedAccounts}`,
    `❌ 失败：${summary.failed - skippedAccounts}`,
    `未执行：${summary.unprocessedAccounts}`,
    ...describeTasks(summary.task_details),
    ...(summary.mode === 'live' && !configError ? [describeBusiness(summary.business)] : []),
    `📢 通知状态：${summary.notification}`,
    `⏱️ 总耗时：${seconds(summary.elapsedMs)}`,
    `🕐 完成时间：${localDateTime(Date.parse(summary.finishedAt))}`,
  ]);
  log(`==== ${TITLE} 完成 ====`);
  console.log(`TASK_SUMMARY=${JSON.stringify(summary)}`);
  console.log(footer);
  process.exitCode = summary.exitCode;
}

main();
