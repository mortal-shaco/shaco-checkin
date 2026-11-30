#!/usr/bin/env node
// name: Trae Work 每日签到
// cron: 21 11 * * *
// SPDX-License-Identifier: GPL-3.0-only
// 本合并版采用 GPL-3.0，许可证正文见 https://www.gnu.org/licenses/gpl-3.0.html
// 原有桌面签到代码及以下合并参考采用 MIT。
// 上游：Echoqili/multi-checkin-dashboard，scripts/server-checkin.js
// 上游提交：b7d8c8b04fc1c57ff31d3e14ed701a2f0dacdc8e
// 合并参考（MIT）：edrin/checkin，trae/checkin_trae.py，60109aa312dcf1a3688591e6e1452554dec13410
// 响应格式参考（MIT）：应用签到引擎、milphia/trae-auto-checkin、Trae AutoCheckin 两版
// 网页会话及积分复核参考（GPL-3.0）：YYY2579/TraeTools，checkin.py
// 网页上游提交：4e3b1b9b966f2b7ef9b470a06f35c98d7016100e
// 设备状态保护及领取复查参考（MIT）：ponm3ay/traework-auto-checkin，scripts/checkin.js
// 上游提交：14cd7d8ef096c3c93dbea81f1b2833f9af5a3773
// 到期前续期、服务结果和 Bark 参考（MIT）：powerwowowowo/Trae-Cloud-Checkin，checkin.py
// 上游提交：6b546261b5e06a55928e927e5095ef089c215e95
// 领取鉴权失败后的续期参考（MIT）：powerwowowowo/Trae-Cloud-Checkin，checkin.py，8937ebf58d417673705aaee2b899f80199c1a10b
// Trae CN 鉴权错误参考（MIT）：wb-trae-checkin v1.3.1，checkin.js
// 同设备延迟复查参考（MIT）：3338320742zh-collab/wb-trae-checkin，checkin.js
// 上游提交：2fab732e309ac14bf2f6ac40894adbd324c0fa89
// 业务码 9074 的设备号提示参考（MIT）：容器签到主程序，目录编号 bb0fc03747fd5c8d
// 续期时机与奖励解析参考（MIT）：容器签到主程序、Trae 多账号签到引擎。
// 每日签到额度与鉴权业务码参考（MIT）：furrynaling-alt/trae-lobster-checkin，trae_checkin.py
// 上游提交：8169f3029085201383028fe00dff6ff94154089d
// 网页积分明细、资料、会话到期和钉钉参考（MIT）：xiaoxiao188/trae-auto-check-in，src/index.js
// 上游提交：3e08ae1db3c8620417d1ccb60d8fe26552e4a80b
// 网页会话首号兼容和资料查询备用鉴权参考（GPL-3.0）：a1092569461-eng/checkin-assistant，engines/trae/checkin.py
// 上游提交：91557dde9cc5a2fe5b9bf2882ba03528742b8ad2；该引擎移植自 star620/TRAE-Automatic-sign-in 的 checkin.py。
// qinglong-notification-tasks: 账号授权,签到状态查询,签到积分领取,积分余额查询
/*
 * MIT License
 *
 * Copyright (c) 2026 powerwowowowo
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
"use strict";

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
const { execFile } = require("node:child_process");
const { createHmac, randomInt, randomUUID } = require("node:crypto");
const { existsSync } = require("node:fs");
const { release } = require("node:os");
const path = require("node:path");
const { performance } = require("node:perf_hooks");
const { promisify } = require("node:util");
const { setTimeout: delay } = require("node:timers/promises");

const NAME = "Trae Work 每日签到";
const CATALOG_ID = "14ad185aa4ba68dc";
const TASK_NAMES = { auth: "账号授权", status: "签到状态查询", claim: "签到积分领取", balance: "积分余额查询" };
const ACCOUNTS_ENV = "TRAE_WORK_ACCOUNTS";
const ORIGIN = "https://api.trae.cn";
const STATUS = "/trae/api/v2/ug/checkin_credits/status";
const CLAIM = "/trae/api/v2/ug/checkin_credits/claim";
const EXCHANGE = "/cloudide/api/v3/trae/oauth/ExchangeToken";
const WEB_TOKEN = "/cloudide/api/v3/common/GetUserToken";
const WEB_PROFILE = "/cloudide/api/v3/trae/GetUserInfo";
const WEB_USAGE = "/trae/api/v2/pay/web_user_ent_usage";
const USAGE = "/trae/api/v2/pay/ide_user_ent_usage";
const ENTITLEMENT = "/trae/api/v2/pay/user_current_entitlement_list";
const CHECKIN_BODY = { req_source: 1 };
const CREDIT_RETRY_SECONDS = [5, 10, 20, 30];
const CLAIM_STATUS_RETRY_SECONDS = [2, 2];
const REFRESH_LEAD_SECONDS = 24 * 60 * 60;
const DAY_MS = 24 * 60 * 60 * 1000;
const SESSION_TTL_DAYS = 13;
const TIMEOUT_MS = 15_000;
const MAX_RESPONSE_BYTES = 65_536;
const ENABLED = new Set(["1", "true", "yes", "on"]);
const DISABLED = new Set(["0", "false", "no", "off"]);
const DRY_RUN = isEnabled(process.env.TRAE_WORK_DRY_RUN) || process.argv.includes("--dry-run");
const STATUS_ONLY = isEnabled(process.env.TRAE_WORK_STATUS_ONLY) || process.argv.includes("--status-only");
const SHOW_BALANCE = isEnabled(process.env.TRAE_WORK_BALANCE);
const SHOW_WEB_PROFILE = isEnabled(process.env.TRAE_WORK_WEB_PROFILE);
const ALLOW_SPARSE_LEGACY = isEnabled(process.env.TRAE_WORK_LEGACY_SPARSE);
const ALLOW_REFRESH = isEnabled(process.env.TRAE_WORK_REFRESH_ON_401);
const REFRESH_ON_AUTH_CODE = isEnabled(process.env.TRAE_WORK_REFRESH_ON_AUTH_CODE);
const REFRESH_ON_CLAIM_AUTH = isEnabled(process.env.TRAE_WORK_REFRESH_ON_CLAIM_AUTH);
const REFRESH_BEFORE_EXPIRY = isEnabled(process.env.TRAE_WORK_REFRESH_BEFORE_EXPIRY);
const RETRY_CLAIM_STATUS = isEnabled(process.env.TRAE_WORK_RETRY_CLAIM_STATUS);
const ICON = { success: "✅", already: "☑️", skipped: "⏭️", warning: "⚠️", failed: "❌" };
const CLOCK = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Shanghai", hour: "2-digit", minute: "2-digit", second: "2-digit",
});
const DATE = new Intl.DateTimeFormat("zh-CN", {
  timeZone: "Asia/Shanghai", year: "numeric", month: "2-digit", day: "2-digit",
});
const execute = promisify(execFile);

class TaskError extends Error {}

function safeError(error) {
  return error instanceof TaskError ? error.message : "发生内部错误";
}

function isEnabled(value) {
  return ENABLED.has((value || "").trim().toLowerCase());
}

function object(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function now() {
  const date = new Date();
  return `${DATE.format(date)} ${CLOCK.format(date)}（北京时间）`;
}

function beijingDay() {
  return new Date(Date.now() + 8 * 60 * 60 * 1000).toISOString().slice(0, 10);
}

function sessionDateResult(sessionDate) {
  const dated = typeof sessionDate === "string" && /^\d{4}-\d{2}-\d{2}$/.test(sessionDate);
  const date = new Date(dated ? `${sessionDate}T00:00:00Z` : NaN);
  const today = beijingDay();
  if (!Number.isFinite(date.getTime()) || date.toISOString().slice(0, 10) !== sessionDate || sessionDate > today) {
    return { kind: "warning", message: "网页会话日期无效，已忽略有效期估算" };
  }
  const days = SESSION_TTL_DAYS - (Date.parse(today) - date.getTime()) / DAY_MS;
  if (days <= 0) return { kind: "warning", message: "网页会话可能已到期，请准备更新会话" };
  return {
    kind: days <= 3 ? "warning" : "success",
    message: `网页会话估计剩余 ${days} 天${days <= 3 ? "，请准备更新会话" : ""}`,
  };
}

function log(message) {
  console.log(`[${CLOCK.format(new Date())}] ${message}`);
}

function elapsed(start) {
  return Math.round(performance.now() - start);
}

async function stage(account, number, name, action) {
  const label = `${account} · 阶段 ${number} · ${name}`;
  const started = performance.now();
  log(`${label}｜开始`);
  try {
    const result = await action();
    log(`${label}｜${ICON[result.kind]} ${result.message}｜${elapsed(started)} 毫秒`);
    return result.value;
  } catch (error) {
    log(`${label}｜${ICON.failed} ${safeError(error)}｜${elapsed(started)} 毫秒`);
    throw error;
  }
}

function field(account, name, required = true) {
  const value = account[name];
  if (!required && value === undefined) return undefined;
  if (!credential(value)) {
    throw new TaskError(`字段 ${name} 缺失或格式无效`);
  }
  return value;
}

function parseAccount(line) {
  let raw;
  try {
    raw = JSON.parse(line);
  } catch {
    throw new TaskError("账号行必须是有效的单行 JSON");
  }
  if (!object(raw)) throw new TaskError("账号行必须是 JSON 对象");
  // 两种凭据对应不同请求头，禁止把不同来源的凭据拼成一次请求。
  if (Object.hasOwn(raw, "session")) {
    if (["token", "accessToken", "userId", "machineId", "refreshToken", "ideVersion", "ideVersionCode"]
      .some(name => Object.hasOwn(raw, name))) {
      throw new TaskError("同一行只能填写一种授权方式");
    }
    const session = field(raw, "session");
    if (!/^[\x21\x23-\x2B\x2D-\x3A\x3C-\x5B\x5D-\x7E]+$/.test(session)) {
      throw new TaskError("session 必须只填写 X-Cloudide-Session 的值");
    }
    const deviceId = field(raw, "deviceId");
    if (!/^\d{16}$/.test(deviceId)) {
      throw new TaskError("网页账号的 deviceId 必须是本人真实的 16 位设备号");
    }
    return { session, deviceId, sessionDate: raw.sessionDate };
  }
  // 兼容原凭据导出的整数编号，拒绝已经被 JSON 解析舍入的编号。
  const userId = Number.isSafeInteger(raw.userId) && raw.userId >= 0
    ? String(raw.userId)
    : field(raw, "userId");
  const ideVersion = field(raw, "ideVersion", false);
  const ideVersionCode = field(raw, "ideVersionCode", false);
  if (Boolean(ideVersion) !== Boolean(ideVersionCode)) {
    throw new TaskError("ideVersion 和 ideVersionCode 必须同时填写");
  }
  const tokenField = raw.token === undefined && Object.hasOwn(raw, "accessToken") ? "accessToken" : "token";
  return {
    userId,
    token: field(raw, tokenField),
    deviceId: field(raw, "deviceId"),
    machineId: field(raw, "machineId"),
    refreshToken: field(raw, "refreshToken", false),
    ideVersion,
    ideVersionCode,
  };
}

function configuredAccounts() {
  const lines = (process.env[ACCOUNTS_ENV] || "").split(/\r?\n/).filter(line => line.trim());
  if (lines.length) return lines;
  const firstSession = process.env.TRAE_SESSION?.trim();
  const numberedSession = process.env.TRAE_SESSION_1?.trim();
  if (firstSession) {
    lines.push(JSON.stringify({
      session: firstSession,
      deviceId: process.env.TRAE_DEVICE_ID?.trim(),
      sessionDate: process.env.TRAE_SESSION_DATE?.trim() || undefined,
    }));
  } else if (numberedSession) {
    lines.push(JSON.stringify({
      session: numberedSession,
      deviceId: process.env.TRAE_DEVICE_ID_1?.trim(),
      sessionDate: process.env.TRAE_SESSION_DATE_1?.trim() || undefined,
    }));
  }
  for (const suffix of legacyAccountSuffixes()) {
    const session = process.env[`TRAE_SESSION${suffix}`]?.trim();
    if (session) {
      lines.push(JSON.stringify({
        session,
        deviceId: process.env[`TRAE_DEVICE_ID${suffix}`]?.trim(),
        sessionDate: process.env[`TRAE_SESSION_DATE${suffix}`]?.trim() || undefined,
      }));
    }
  }
  return lines;
}

function* legacyAccountSuffixes() {
  if (ALLOW_SPARSE_LEGACY) {
    const numbered = Object.keys(process.env)
      .map(name => Number(name.match(/^TRAE_SESSION_([1-9]\d*)$/)?.[1]))
      .filter(index => Number.isSafeInteger(index) && index >= 2)
      .sort((a, b) => a - b);
    for (const index of numbered) yield `_${index}`;
    return;
  }
  for (let index = 2; process.env[`TRAE_SESSION_${index}`]?.trim(); index += 1) {
    yield `_${index}`;
  }
}

function headers(account) {
  if (account.session) {
    return {
      Authorization: `Cloud-IDE-JWT ${account.token}`,
      "x-device-id": account.deviceId,
      "User-Agent": "TraeCheckin/1.0",
      "Content-Type": "application/json",
    };
  }
  const result = {
    Authorization: `Cloud-IDE-JWT ${account.token}`,
    "X-Cloudide-Token": account.token,
    "x-uid": account.userId,
    "x-app-id": "6eefa01c-1036-4c7e-9ca5-d891f63bfcd8",
    "x-device-id": account.deviceId,
    "x-machine-id": account.machineId,
    "x-request-id": randomUUID(),
    "x-device-type": process.platform === "win32" ? "windows" : process.platform,
    "x-os-version": release(),
    "Content-Type": "application/json",
    Accept: "application/json",
  };
  if (account.ideVersion) {
    result["x-ide-version"] = account.ideVersion;
    result["x-ide-version-code"] = account.ideVersionCode;
  }
  return result;
}

async function requestJson(url, body, requestHeaders, method = "POST") {
  if (DRY_RUN) throw new TaskError("断网预演禁止请求");
  const signal = AbortSignal.timeout(TIMEOUT_MS);
  try {
    const response = await fetch(url, {
      method,
      headers: requestHeaders,
      body,
      redirect: "manual",
      signal,
    });
    if (!response.ok) {
      if (response.body) await response.body.cancel();
      return { status: response.status };
    }
    const chunks = [];
    let size = 0;
    if (!response.body) throw new TaskError("服务未返回响应体");
    for await (const chunk of response.body) {
      size += chunk.byteLength;
      if (size > MAX_RESPONSE_BYTES) throw new TaskError("响应超出大小限制");
      chunks.push(chunk);
    }
    let data;
    try {
      data = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    } catch {
      throw new TaskError("服务响应不是有效 JSON");
    }
    if (!object(data)) throw new TaskError("服务响应格式无效");
    return { status: response.status, data };
  } catch (error) {
    if (error instanceof TaskError) throw error;
    throw new TaskError(signal.aborted ? "请求超时" : "请求未完成");
  }
}

async function post(endpoint, body, account) {
  const requestHeaders = headers(account);
  if (endpoint !== EXCHANGE) requestHeaders["X-User-Region"] = "cn";
  const response = await requestJson(ORIGIN + endpoint, JSON.stringify(body), requestHeaders);
  if (account.session && (endpoint === STATUS || endpoint === CLAIM) && response.status !== 200) {
    return { status: response.status };
  }
  return response;
}

async function exchangeWebSession(account) {
  const response = await requestJson(ORIGIN + WEB_TOKEN, "", {
    Cookie: `X-Cloudide-Session=${account.session}`,
    Referer: "https://www.trae.cn/",
    Origin: "https://www.trae.cn",
    "User-Agent": "TraeCheckin/1.0",
    Accept: "application/json, text/plain, */*",
  });
  if (response.status === 401) {
    throw new TaskError("网页会话已失效（HTTP 401），请重新登录 Trae 并更新会话配置");
  }
  if (response.status !== 200) throw new TaskError(`网页会话换取令牌失败（HTTP ${response.status}）`);
  const data = response.data;
  const token = data.Result?.Token;
  if ((data.code !== undefined && !codeIs(data, 0)) || data.ResponseMetadata?.Error || !credential(token)) {
    throw new TaskError("服务未确认网页会话换取令牌");
  }
  return { account: { ...account, token }, data };
}

function successful(response) {
  if (response.status === 429 || codeIs(response.data, 9074)) {
    const code = response.status === 429 ? "HTTP 429" : "9074";
    const hint = code === "9074" ? "，请核对该账号实际授权的设备号" : "";
    throw new TaskError(`服务限制本次请求（${code}），本轮停止该账号请求${hint}`);
  }
  if (!response.data) throw new TaskError(`请求失败（HTTP ${response.status}）`);
  const authCode = expiredAccessCode(response.data);
  if (authCode !== undefined) throw new TaskError(`访问令牌鉴权失败（业务码 ${authCode}）`);
  if (!codeIs(response.data, 0)) throw new TaskError("服务未确认业务成功");
  return response.data;
}

function codeIs(data, code) {
  return data?.code === code || data?.code === String(code);
}

function expiredAccessCode(data) {
  return [1001, 1002].find(code => codeIs(data, code));
}

function statusRefreshReason(response) {
  if (ALLOW_REFRESH && response.status === 401) return "HTTP 401";
  if (!REFRESH_ON_AUTH_CODE || response.status !== 200) return "";
  const code = expiredAccessCode(response.data);
  return code === undefined ? "" : `业务码 ${code}`;
}

function claimRefreshReason(response) {
  if (response.status === 401) return "HTTP 401";
  if (response.status !== 200) return "";
  const code = expiredAccessCode(response.data);
  return code === undefined ? "" : `业务码 ${code}`;
}

function credential(value) {
  return typeof value === "string" && /^[\x21-\x7E]{1,8192}$/.test(value);
}

function accessTokenIsExpiring(token) {
  const parts = token.split(".");
  if (parts.length !== 3 || !parts.every(part => /^[\w-]+$/.test(part))) return false;
  try {
    // exp 仅用于决定何时请求续期，签到状态与鉴权仍由官方响应确认。
    const payload = JSON.parse(Buffer.from(parts[1], "base64url").toString("utf8"));
    return object(payload) && Number.isSafeInteger(payload.exp) && payload.exp > 0
      && payload.exp <= Date.now() / 1000 + REFRESH_LEAD_SECONDS;
  } catch {
    return false;
  }
}

async function refresh(account) {
  const response = await post(EXCHANGE, {
    grant_type: "refresh_token", refresh_token: account.refreshToken,
  }, account);
  if (response.status !== 200) throw new TaskError(`令牌续期失败（HTTP ${response.status}）`);
  const data = response.data;
  if ((data.code !== undefined && !codeIs(data, 0)) || data.ResponseMetadata?.Error) {
    throw new TaskError("服务未确认令牌续期");
  }
  const token = [data.token, data.accessToken, data.data?.token, data.data?.accessToken, data.Result?.Token]
    .find(credential);
  if (!credential(token)) throw new TaskError("续期响应缺少有效令牌");
  const refreshToken = [data.refreshToken, data.data?.refreshToken, data.Result?.RefreshToken].find(credential);
  return { ...account, token, refreshToken: refreshToken ?? account.refreshToken };
}

function identity(data, account, secrets, webProfile = false) {
  for (const source of [data, data.data, data.user, data.data?.user, data.profile, data.data?.profile,
    data.Result, data.Result?.user, data.Result?.profile]) {
    if (!object(source)) continue;
    const keys = ["nickname", "nick_name", "nickName", "username", "user_name",
      "userName", "display_name", "displayName", "public_uid", "publicUid", "ScreenName"];
    if (webProfile && source === data.Result) keys.push("UserID");
    for (const key of keys) {
      const raw = source[key];
      const publicUid = key === "public_uid" || key === "publicUid" || key === "UserID";
      const value = publicUid && Number.isSafeInteger(raw) ? String(raw) : raw;
      if (typeof value !== "string" || !value.trim() || value.length > 256) continue;
      if (secrets.some(secret => secret && value.includes(secret))) continue;
      if (!publicUid && value === account.userId) continue;
      if (/[\p{Cc}\p{Cf}\u2028\u2029]/u.test(value)) continue;
      if (/\+\d[\d ()-]{6,}\d|(?:^|\D)1[3-9]\d{9}(?:\D|$)/.test(value)) continue;
      if (/^\d[\d ()-]{7,}\d$/.test(value) && !publicUid) continue;
      if (/\b(?:bearer|cloud-ide-jwt|cookie|token|session)\b\s+[A-Za-z0-9._=-]{8,}|[\w-]{10,}\.[\w-]{10,}\.[\w-]{10,}/i.test(value)) continue;
      return `，账号身份=${value}`;
    }
  }
  return "";
}

async function readWebProfile(account, secrets) {
  const commonHeaders = {
    Referer: "https://www.trae.cn/",
    "Content-Type": "application/json",
    "User-Agent": "TraeCheckin/1.0",
  };
  const variants = [
    {
      body: "",
      headers: {
        Authorization: `Cloud-IDE-JWT ${account.token}`,
        Cookie: `X-Cloudide-Session=${account.session}`,
        Origin: "https://www.trae.cn",
      },
    },
    {
      body: "{}",
      headers: {
        "X-Cloudide-Token": account.token,
        "X-User-Region": "cn",
      },
    },
  ];
  for (const { body, headers } of variants) {
    let response;
    try {
      response = await requestJson(ORIGIN + WEB_PROFILE, body, { ...commonHeaders, ...headers });
    } catch {
      return { kind: "warning", message: "未能核验网页账号资料" };
    }
    if (response.status === 429 || codeIs(response.data, 9074)) {
      throw new TaskError("服务限制网页账号资料查询，本轮停止该账号请求");
    }
    if (response.status === 401) continue;
    if (response.status !== 200) break;
    const data = response.data;
    const accountIdentity = object(data?.Result) && (data.code === undefined || codeIs(data, 0))
      && !data.ResponseMetadata?.Error && identity(data, account, secrets, true);
    if (accountIdentity) return { kind: "success", message: `已核验网页账号资料${accountIdentity}` };
    break;
  }
  return { kind: "warning", message: "网页资料未返回可安全展示的身份" };
}

function checkinFlag(...values) {
  const value = values.find(flag => [true, false, 0, 1].includes(flag));
  return value === undefined ? undefined : Boolean(value);
}

function checkinStatus(response, account, secrets) {
  const data = successful(response);
  const checked = checkinFlag(data.checked_in, data.data?.checked_in,
    data.today_checked_in, data.data?.today_checked_in, data.is_checked_in,
    data.data?.is_checked_in, data.checkedIn, data.data?.checkedIn);
  if (checked === undefined) {
    throw new TaskError("状态响应缺少可识别的今日签到标记");
  }
  const enabled = checkinFlag(data.enable, data.data?.enable);
  const deviceFlags = [data.did_checked_in, data.data?.did_checked_in];
  const deviceChecked = deviceFlags.some(flag => flag === true || flag === 1) || checkinFlag(...deviceFlags);
  const credits = creditAmount(data.credits) ?? creditAmount(data.data?.credits);
  const extra = creditAmount(data.extra_credits) ?? creditAmount(data.data?.extra_credits);
  const dailyTotal = credits === undefined || extra === undefined
    ? undefined : Number((credits + extra).toFixed(6));
  const message = [
    checked ? "今日已签到" : "今日尚未签到",
    enabled === false ? "活动未开放" : "",
    deviceChecked === undefined ? "" : `当前设备${deviceChecked ? "已签到" : "尚未签到"}`,
    credits === undefined ? "" : `签到积分=${credits}`,
    extra === undefined ? "" : `额外签到积分=${extra}`,
    dailyTotal === undefined ? "" : `签到基础与额外积分合计=${dailyTotal}`,
  ].filter(Boolean).join("，");
  return {
    kind: checked ? "already" : "success",
    message: message + identity(data, account, secrets),
    value: { checked, enabled, deviceChecked, detail: message },
  };
}

async function readClaimStatus(read, retrySeconds, onPending) {
  let observed = await read();
  for (const seconds of retrySeconds) {
    if (observed.result.value.checked || observed.result.value.enabled === false) break;
    await onPending(observed.result.message, seconds);
    observed = await read();
  }
  return observed;
}

function creditAmount(value) {
  if (typeof value === "string" && /^\d{1,9}(?:\.\d{1,6})?$/.test(value)) return Number(value);
  if (Number.isFinite(value) && value >= 0 && value < 1e9) return value;
  return undefined;
}

function reward(data) {
  const keys = ["gained_credits", "credits_gained", "reward", "extra_credits",
    "points", "reward_credits", "claim_credits", "checkin_credits"];
  let zero;
  for (const source of [data, data.data]) {
    for (const key of keys) {
      const value = source?.[key];
      const amount = creditAmount(value);
      if (amount > 0) return value;
      if (amount === 0 && zero === undefined) zero = value;
    }
  }
  return zero;
}

function confirmedWebReward(data) {
  const credits = creditAmount(data.credits ?? data.data?.credits ?? 0);
  const extra = creditAmount(data.extra_credits ?? data.data?.extra_credits ?? 0);
  if (credits === undefined || extra === undefined || credits + extra <= 0) {
    throw new TaskError("签到状态未确认本次获得正数积分");
  }
  return credits + extra;
}

function parseBalance(data) {
  if ((data.code !== undefined && !codeIs(data, 0)) || data.ResponseMetadata?.Error) return undefined;
  for (const scope of [data, data.data]) {
    const summary = scope?.usage_summary;
    const total = creditAmount(summary?.total_amount);
    const used = creditAmount(summary?.consumed_amount);
    if (total !== undefined && used !== undefined) return { total, used, left: Math.max(total - used, 0) };
    const packs = scope?.user_entitlement_pack_list;
    if (!Array.isArray(packs) || !packs.length) continue;
    const amounts = packs.map(pack => ({
      total: creditAmount(pack?.entitlement_base_info?.quota?.credits_limit),
      used: creditAmount(pack?.usage?.credits_amount),
    }));
    if (amounts.some(pack => pack.total === undefined || pack.used === undefined)) continue;
    return amounts.reduce((balance, pack) => ({
      total: balance.total + pack.total,
      used: balance.used + pack.used,
      left: balance.left + Math.max(pack.total - pack.used, 0),
    }), { total: 0, used: 0, left: 0 });
  }
  return undefined;
}

async function fetchBalance(account, secrets) {
  for (const endpoint of [USAGE, ENTITLEMENT]) {
    const body = endpoint === USAGE ? { require_usage: true, ...CHECKIN_BODY } : { require_usage: true };
    const response = await post(endpoint, body, account);
    if ([401, 403, 429].includes(response.status) || codeIs(response.data, 9074)) {
      throw new TaskError("积分查询受鉴权或限流限制");
    }
    const value = response.data && parseBalance(response.data);
    if (value) return { value, identity: identity(response.data, account, secrets) };
  }
  throw new TaskError("官方接口未返回可核验的积分余额");
}

function balanceMessage(value) {
  return `剩余 ${value.left.toFixed(2)}，总额 ${value.total.toFixed(2)}，已用 ${value.used.toFixed(2)}`;
}

function webBalanceDetails(data, day) {
  if (!data || (data.code !== undefined && !codeIs(data, 0)) || data.ResponseMetadata?.Error) return "";
  const packs = data.user_entitlement_pack_list ?? data.data?.user_entitlement_pack_list;
  if (!Array.isArray(packs)) return "";
  const dailyPrefix = `checkin_${day.replaceAll("-", "")}_`;
  let total = 0;
  let general = 0;
  let work = 0;
  let today = 0;
  let found = false;
  for (const pack of packs) {
    const info = pack?.entitlement_base_info;
    const limit = creditAmount(info?.quota?.credits_limit)
      ?? creditAmount(info?.product_extra?.package_extra?.quota?.credits_limit)
      ?? creditAmount(info?.product_extra?.subscription_extra?.quota?.credits_limit);
    if (limit === undefined) continue;
    const used = creditAmount(pack.usage?.credits_amount);
    if (used === undefined) return "";
    found = true;
    const remaining = Math.max(limit - used, 0);
    total += remaining;
    if (info.available_endpoint === 0) {
      general += remaining;
      if (typeof info.entitlement_id === "string" && info.entitlement_id.startsWith(dailyPrefix)) {
        today += limit;
      }
    }
    if (info.available_endpoint === 1) work += remaining;
  }
  if (!found) return "";
  const allocation = today > 0 ? `，今日签到积分包入账 ${today.toFixed(2)}` : "";
  return `积分包剩余：通用 ${general.toFixed(2)}，Work 专属 ${work.toFixed(2)}，合计 ${total.toFixed(2)}${allocation}`;
}

async function readWebBalanceDetails(account, secrets) {
  try {
    const response = await post(WEB_USAGE, {}, account);
    if (response.status !== 200) return {};
    const detail = webBalanceDetails(response.data, beijingDay());
    return detail ? { detail, identity: identity(response.data, account, secrets) } : {};
  } catch {
    return {};
  }
}

async function recordBalance(label, number, account, secrets, before, awarded) {
  return stage(label, number, before ? "核对签到后余额" : "查询当前积分余额", async () => {
    let balance = await fetchBalance(account, secrets);
    const expected = before && Number(awarded) > 0 ? before.left + Number(awarded) - 0.005 : undefined;
    for (const seconds of CREDIT_RETRY_SECONDS) {
      if (expected === undefined || balance.value.left >= expected) break;
      log(`${label} · 阶段 ${number}｜余额尚未反映奖励，${seconds} 秒后复查`);
      await delay(seconds * 1000);
      const observed = await fetchBalance(account, secrets);
      if (observed.value.left > balance.value.left) balance = observed;
    }
    const pending = expected !== undefined && balance.value.left < expected;
    const change = before ? `，较签到前变化 ${(balance.value.left - before.left).toFixed(2)}` : "";
    let detail = balanceMessage(balance.value) + change + (pending ? "，余额尚未反映完整签到奖励" : "");
    let detailIdentity = "";
    if (account.session) {
      const breakdown = await readWebBalanceDetails(account, secrets);
      detail += breakdown.detail ? `；${breakdown.detail}` : "；网页积分包明细未能核验";
      detailIdentity = breakdown.identity || "";
    }
    return {
      kind: pending ? "warning" : "success",
      message: detail + (balance.identity || detailIdentity),
      value: detail,
    };
  });
}

let startedWebAccount = false;

async function runAccount(line, index) {
  const label = `账号 ${index}`;
  const tasks = blankTasks();
  let account;
  try {
    account = await stage(label, 1, "检查账号配置", () => ({
      kind: "success", message: "账号格式有效", value: parseAccount(line),
    }));
  } catch (error) {
    return { outcome: "failed", configurationError: true, tasks, reason: safeError(error) };
  }
  if (DRY_RUN) {
    await stage(label, 2, "断网预演", () => ({
      kind: "skipped",
      message: "已验证参数；跳过状态查询、令牌续期和签到"
        + (account.session ? "；已验证网页会话和设备格式，跳过令牌换取" : "")
        + (account.session && SHOW_WEB_PROFILE ? "；已验证网页资料选项，跳过资料查询" : "")
        + (account.sessionDate === undefined ? "" : `；${sessionDateResult(account.sessionDate).message}`)
        + (REFRESH_BEFORE_EXPIRY && !STATUS_ONLY && account.refreshToken ? "；已跳过到期前续期" : "")
        + (REFRESH_ON_AUTH_CODE && !STATUS_ONLY && account.refreshToken ? "；已跳过鉴权业务码触发的续期" : "")
        + (REFRESH_ON_CLAIM_AUTH && !STATUS_ONLY && account.refreshToken ? "；已跳过领取鉴权失败后的续期" : "")
        + (RETRY_CLAIM_STATUS && !STATUS_ONLY && !account.session ? "；已验证签到延迟复查选项，跳过复查" : "")
        + (SHOW_BALANCE ? "；已验证余额核对选项，跳过积分查询" : ""),
    }));
    return { outcome: "skipped", tasks };
  }

  const web = Boolean(account.session);
  const body = web ? {} : CHECKIN_BODY;
  const secrets = [account.token, account.deviceId, account.machineId, account.refreshToken, account.session];
  let number = 2;
  let active = "auth";
  async function renew(name, detail) {
    account = await stage(label, number++, name, async () => ({
      kind: "success", message: detail, value: await refresh(account),
    }));
    tasks.auth = { kind: "success", detail };
    secrets.push(account.token, account.refreshToken);
  }
  async function finishWithoutClaim(outcome) {
    if (SHOW_BALANCE) {
      active = "balance";
      tasks.balance = { kind: "success", detail: await recordBalance(label, number, account, secrets) };
    }
    return { outcome, tasks };
  }
  async function canClaim(state) {
    if (state.enabled === false) {
      await stage(label, number, "检查领取条件", () => {
        throw new TaskError("签到活动未开放，未提交领取");
      });
    }
    if (state.deviceChecked !== true) return true;
    const reason = "服务确认设备今日已操作，账号仍未签到，已跳过领取";
    await stage(label, number++, "检查领取条件", () => ({ kind: "skipped", message: reason }));
    tasks.claim = { kind: "skipped", detail: reason };
    return false;
  }
  async function submitClaim(name, allowRefresh = false) {
    return stage(label, number++, name, async () => {
      const response = await post(CLAIM, body, account);
      const refreshReason = allowRefresh ? claimRefreshReason(response) : "";
      if (refreshReason) {
        return {
          kind: "warning", message: `领取鉴权失败（${refreshReason}），将尝试续期并复查状态`,
          value: { refreshReason },
        };
      }
      if (codeIs(response.data, 9095)) {
        return { kind: "warning", message: "服务返回设备已签到（9095），将复查账号状态" };
      }
      if (codeIs(response.data, 9004)) {
        return { kind: "warning", message: "服务返回可能与参数有关的业务码（9004），将复查账号状态" };
      }
      const data = successful(response);
      return {
        kind: "success", message: "领取请求已受理，等待签到复核" + identity(data, account, secrets),
        value: { awarded: web ? undefined : reward(data) },
      };
    });
  }
  try {
    if (web) {
      if (startedWebAccount) {
        await stage(label, number++, "网页账号错峰", async () => {
          await delay(randomInt(3000, 6001));
          return { kind: "success", message: "错峰等待完成" };
        });
      }
      startedWebAccount = true;
      if (account.sessionDate !== undefined) {
        const validity = sessionDateResult(account.sessionDate);
        await stage(label, number++, "估算网页会话有效期", () => validity);
        tasks.auth = { kind: "skipped", detail: validity.message };
      }
      account = await stage(label, number++, "网页会话换取令牌", async () => {
        const exchange = await exchangeWebSession(account);
        secrets.push(exchange.account.token);
        return {
          kind: "success", message: "已换取令牌" + identity(exchange.data, exchange.account, secrets),
          value: exchange.account,
        };
      });
      const validity = tasks.auth.detail ? `；${tasks.auth.detail}` : "";
      tasks.auth = { kind: "success", detail: `已换取本次运行的网页访问令牌${validity}` };
      if (SHOW_WEB_PROFILE) {
        await stage(label, number++, "查询网页账号资料", () => readWebProfile(account, secrets));
      }
    } else if (!STATUS_ONLY && REFRESH_BEFORE_EXPIRY && account.refreshToken
      && accessTokenIsExpiring(account.token)) {
      await renew("到期前令牌续期", "已按到期时间续期本次运行的访问令牌");
    }
    active = "status";
    let state = await stage(label, number++, "查询今日签到状态", async () => {
      const response = await post(STATUS, body, account);
      const reason = statusRefreshReason(response);
      if (reason && !STATUS_ONLY && account.refreshToken && tasks.auth.kind === "skipped") {
        return { kind: "warning", message: `认证失败（${reason}），将尝试续期` };
      }
      return checkinStatus(response, account, secrets);
    });
    if (!state) {
      active = "auth";
      await renew("令牌续期", "已续期本次运行的访问令牌");
      active = "status";
      state = await stage(label, number++, "复查今日签到状态", async () =>
        checkinStatus(await post(STATUS, CHECKIN_BODY, account), account, secrets));
    }
    tasks.status = { kind: "success", detail: state.detail };
    if (STATUS_ONLY || state.checked) {
      if (!STATUS_ONLY) tasks.claim = { kind: "already", detail: "账号今日已完成签到" };
      return await finishWithoutClaim(STATUS_ONLY ? "success" : "already");
    }
    active = "claim";
    if (!await canClaim(state)) return await finishWithoutClaim("failed");
    let before;
    if (SHOW_BALANCE) {
      active = "balance";
      before = await stage(label, number++, "查询签到前余额", async () => {
        const balance = await fetchBalance(account, secrets);
        const detail = balanceMessage(balance.value);
        tasks.balance = { kind: "success", detail: `签到前${detail}` };
        return { kind: "success", message: detail + balance.identity, value: balance.value };
      });
    }
    active = "claim";
    const mayRefreshClaim = REFRESH_ON_CLAIM_AUTH && !web && account.refreshToken !== undefined
      && tasks.auth.kind === "skipped";
    let claim = await submitClaim("提交签到领取", mayRefreshClaim);
    if (claim?.refreshReason) {
      tasks.claim = { kind: "failed", detail: `领取鉴权失败（${claim.refreshReason}）` };
      active = "auth";
      await renew("领取鉴权失败后续期", "已续期本次运行的访问令牌");
      active = "status";
      state = await stage(label, number++, "续期后复查签到状态", async () =>
        checkinStatus(await post(STATUS, body, account), account, secrets));
      tasks.status = { kind: "success", detail: state.detail };
      active = "claim";
      if (state.checked) {
        tasks.claim = { kind: "already", detail: "续期后复查确认账号今日已签到" };
        return await finishWithoutClaim("already");
      }
      if (!await canClaim(state)) return await finishWithoutClaim("failed");
      claim = await submitClaim("再次提交签到领取");
    }
    const verificationStage = number++;
    const awarded = await stage(label, verificationStage, "确认账号已签到", async () => {
      const retrySeconds = RETRY_CLAIM_STATUS && claim && !web ? CLAIM_STATUS_RETRY_SECONDS : [];
      const { response, result } = await readClaimStatus(async () => {
        const status = await post(STATUS, body, account);
        return { response: status, result: checkinStatus(status, account, secrets) };
      }, retrySeconds, async (detail, seconds) => {
        log(`${label} · 阶段 ${verificationStage}｜${detail}，${seconds} 秒后复查`);
        await delay(seconds * 1000);
      });
      tasks.status = { kind: "success", detail: result.value.detail };
      if (!result.value.checked) throw new TaskError("复查未确认账号已签到");
      if (!claim) {
        tasks.claim = { kind: "already", detail: "复查确认账号今日已签到" };
        return { ...result, value: undefined };
      }
      const points = web ? confirmedWebReward(response.data) : claim.awarded;
      const detail = points === undefined ? "复查确认签到，服务未提供可核验奖励" : `签到成功 领取=${points}`;
      tasks.claim = { kind: "success", detail };
      return {
        kind: "success", message: `签到成功 领取=${points ?? "?"}；${result.message}`,
        value: points,
      };
    });
    if (SHOW_BALANCE) {
      active = "balance";
      tasks.balance = { kind: "success", detail: await recordBalance(label, number, account, secrets, before, awarded) };
    }
    return { outcome: claim ? "success" : "already", tasks };
  } catch (error) {
    const reason = safeError(error);
    const previous = tasks[active].detail;
    tasks[active] = { kind: "failed", detail: previous ? `${previous}；${reason}` : reason };
    return { outcome: "failed", tasks };
  }
}

function selectsThisScript(selector) {
  if (selector === "*" || selector === CATALOG_ID) return true;
  const filename = path.basename(__filename);
  if (selector.includes("/")) {
    const relative = selector.replace(/^\.\//, "").replace(/^scripts\//, "");
    return __filename.split(path.sep).join("/").endsWith(`/${relative}`);
  }
  const pattern = selector.split(/([*?])/).map(part => {
    if (part === "*") return ".*";
    if (part === "?") return ".";
    return part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }).join("");
  return new RegExp(`^${pattern}$`).test(filename);
}

function notificationEnabled() {
  const setting = (process.env.QINGLONG_NOTIFY || "auto").trim().toLowerCase();
  if (DISABLED.has(setting)) return false;
  const scripts = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (scripts === undefined) return ENABLED.has(setting);
  return scripts.split(/[,;\s]+/).filter(Boolean).some(selectsThisScript);
}

async function notifyQinglong(title, body) {
  const api = typeof QLAPI === "undefined" ? globalThis.QLAPI : QLAPI;
  if (typeof api?.systemNotify === "function") {
    const timer = new AbortController();
    try {
      const accepted = await Promise.race([
        api.systemNotify({ title, content: body }),
        delay(TIMEOUT_MS, false, { signal: timer.signal }),
      ]);
      if (accepted !== false) return { kind: "success", message: "青龙面板通知调用完成" };
    } catch {
      // 面板接口存在时只尝试一次，避免重复投递。
    } finally {
      timer.abort();
    }
    return { kind: "warning", message: "青龙面板通知不可用或投递失败" };
  }

  const dirs = [process.env.QINGLONG_NOTIFY_DIR, "/ql/data/scripts", "/ql/scripts"];
  const notifier = dirs.filter(Boolean)
    .map(dir => path.resolve(dir, "sendNotify.js"))
    .find(file => existsSync(file));
  if (!notifier) return { kind: "warning", message: "未找到 Qinglong sendNotify.js" };

  const env = { ...process.env };
  for (const name of Object.keys(env)) {
    if (/^TRAE_(?:WORK_|SESSION(?:_|$)|DEVICE_ID(?:_|$))/.test(name)
        || ["FEISHU_WEBHOOK", "BARK_URL", "DINGTALK_WEBHOOK", "DINGTALK_SECRET", "NODE_OPTIONS"].includes(name)) {
      delete env[name];
    }
  }
  const call = `
    const [file, title, body] = process.argv.slice(1);
    (async () => {
      const module = require(file);
      const send = typeof module === "function" ? module : module.sendNotify;
      if (typeof send !== "function") process.exitCode = 1;
      else if (await send(title, body) === false) process.exitCode = 1;
    })().catch(() => { process.exitCode = 1; });
  `;
  try {
    await execute(process.execPath, ["-e", call, notifier, title, body], {
      env, timeout: TIMEOUT_MS, maxBuffer: MAX_RESPONSE_BYTES, killSignal: "SIGKILL",
    });
    return { kind: "success", message: "通知调用完成" };
  } catch {
    return { kind: "warning", message: "通知不可用或投递失败" };
  }
}

async function notifyFeishu(webhook, text) {
  try {
    const url = new URL(webhook);
    if (url.protocol !== "https:" || url.username || url.password || url.port || url.search || url.hash
        || !["open.feishu.cn", "open.larksuite.com"].includes(url.hostname)
        || !/^\/open-apis\/bot\/(?:v2\/)?hook\/[\w-]+$/.test(url.pathname)) {
      return { kind: "warning", message: "飞书机器人地址格式无效" };
    }
    const body = JSON.stringify({ msg_type: "text", content: { text } });
    const response = await requestJson(url, body, { "Content-Type": "application/json" });
    const data = response.data;
    const codes = [data?.code, data?.StatusCode].filter(code => code !== undefined);
    if (codes.length && codes.every(code => code === 0 || code === "0")) {
      return { kind: "success", message: "飞书通知投递成功" };
    }
  } catch {
    // 投递失败只影响通知状态。异常可能包含机器人地址，不写入日志。
  }
  return { kind: "warning", message: "飞书通知不可用或投递失败" };
}

async function notifyBark(address, title, body) {
  try {
    const url = new URL(address);
    const base = url.pathname.replace(/\/+$/, "");
    if (url.protocol !== "https:" || url.username || url.password || url.search || url.hash || !base) {
      return { kind: "warning", message: "Bark 推送地址格式无效" };
    }
    url.pathname = `${base}/${encodeURIComponent(title)}/${encodeURIComponent(body)}`;
    const response = await requestJson(url, undefined, { Accept: "application/json" }, "GET");
    if (codeIs(response.data, 200)) return { kind: "success", message: "Bark 通知投递成功" };
  } catch {
    // 地址路径包含接收密钥，异常和响应均不输出。
  }
  return { kind: "warning", message: "Bark 通知不可用或投递失败" };
}

async function notifyDingTalk(webhook, secret, title, text) {
  try {
    const url = new URL(webhook);
    const token = url.searchParams.getAll("access_token");
    if (url.protocol !== "https:" || url.hostname !== "oapi.dingtalk.com" || url.pathname !== "/robot/send"
      || url.username || url.password || url.port || url.hash || token.length !== 1
      || !token[0] || [...url.searchParams.keys()].some(key => key !== "access_token")) {
      return { kind: "warning", message: "钉钉机器人地址格式无效" };
    }
    if (secret) {
      const timestamp = String(Date.now());
      const signature = createHmac("sha256", secret).update(`${timestamp}\n${secret}`).digest("base64");
      url.searchParams.set("timestamp", timestamp);
      url.searchParams.set("sign", signature);
    }
    const markdown = { title, text: `#### **${title}**\n\n---\n\n${text.split("\n").join("\n\n")}` };
    const body = JSON.stringify({ msgtype: "markdown", markdown });
    const response = await requestJson(url, body, { "Content-Type": "application/json" });
    if (response.data?.errcode === 0 || response.data?.errcode === "0") {
      return { kind: "success", message: "钉钉通知投递成功" };
    }
  } catch {
    // 机器人地址和签名仅用于请求，出错时只输出固定文案。
  }
  return { kind: "warning", message: "钉钉通知不可用或投递失败" };
}

async function notify(title, body) {
  if (!notificationEnabled()) return { kind: "skipped", message: "通知已关闭或当前脚本未入选" };
  if (DRY_RUN) return { kind: "skipped", message: "断网预演，已生成脱敏通知摘要，跳过通知投递" };
  const deliveries = [await notifyQinglong(title, body)];
  const webhook = process.env.FEISHU_WEBHOOK?.trim();
  if (webhook) deliveries.push(await notifyFeishu(webhook, `${title}\n${body}`));
  const bark = process.env.BARK_URL?.trim();
  if (bark) deliveries.push(await notifyBark(bark, title, body));
  const dingtalk = process.env.DINGTALK_WEBHOOK?.trim();
  if (dingtalk) deliveries.push(await notifyDingTalk(dingtalk, process.env.DINGTALK_SECRET?.trim(), title, body));
  return {
    kind: deliveries.find(result => result.kind !== "success")?.kind ?? "success",
    message: deliveries.map(result => result.message).join("；"),
  };
}

function blankTasks() {
  return Object.fromEntries(Object.keys(TASK_NAMES).map(key => [key, { kind: "skipped" }]));
}

function counters() {
  return { total: 0, success: 0, already: 0, skipped: 0, failed: 0 };
}

function stats(results) {
  return `总数 ${results.total}，成功 ${results.success}，已完成 ${results.already}`
    + `，跳过 ${results.skipped}，失败 ${results.failed}`;
}

function countTasks(results) {
  const counts = counters();
  for (const result of results) {
    counts.total += 1;
    counts[result.kind] += 1;
  }
  return counts;
}

async function main() {
  const started = performance.now();
  const startedAt = now();
  const accounts = [];
  let lines = [];
  let fatalReason = "";
  console.log(`================ ${NAME} ================`);
  try {
    lines = configuredAccounts();
    log(`开始时间 ${startedAt}｜运行模式 ${DRY_RUN ? "断网预演" : "正式运行"}`
      + `｜任务动作 ${STATUS_ONLY ? "只读状态查询" : "每日签到"}｜账号数 ${lines.length}`);
    await stage("任务", 1, "读取账号列表", () => lines.length
      ? { kind: "success", message: `读取到 ${lines.length} 个账号配置` }
      : { kind: "failed", message: `缺少 ${ACCOUNTS_ENV}` });

    for (const [index, line] of lines.entries()) {
      const accountStarted = performance.now();
      const result = await runAccount(line, index + 1).catch(error => ({
        outcome: "failed", tasks: blankTasks(), reason: safeError(error),
      }));
      accounts.push(result);
      const counts = countTasks(Object.values(result.tasks));
      const reason = result.reason ? `｜${result.reason}` : "";
      log(`账号 ${index + 1} · 结果｜${ICON[result.outcome]} 子任务${stats(counts)}`
        + `｜${elapsed(accountStarted)} 毫秒${reason}`);
    }
  } catch (error) {
    fatalReason = safeError(error);
    log(`${ICON.failed} 任务未能完成｜${fatalReason}`);
  }

  const totals = countTasks(accounts.map(account => ({ kind: account.outcome })));
  const configurationErrors = accounts.filter(account => account.configurationError).length;
  const badConfig = !lines.length || configurationErrors === lines.length;
  const exitCode = fatalReason || badConfig || totals.failed ? 1 : 0;
  let status;
  let statusLabel;
  if (fatalReason) [status, statusLabel] = ["failure", "失败"];
  else if (badConfig) [status, statusLabel] = ["configuration-error", "配置错误"];
  else if (totals.failed === totals.total) [status, statusLabel] = ["failure", "失败"];
  else if (totals.failed) [status, statusLabel] = ["partial-failure", "部分失败"];
  else if (DRY_RUN) [status, statusLabel] = ["dry-run", "断网预演通过"];
  else [status, statusLabel] = ["success", "成功"];
  process.exitCode = exitCode;

  const taskDetails = {};
  const taskLines = [];
  for (const [key, title] of Object.entries(TASK_NAMES)) {
    const counts = countTasks(accounts.map(account => account.tasks[key]));
    taskDetails[title] = {
      success: counts.success, already_complete: counts.already, skipped: counts.skipped, failed: counts.failed,
    };
    taskLines.push(`${title}｜${stats(counts)}`);
  }
  const notificationLines = [`账号${stats(totals)}`, ...taskLines, `任务状态 ${statusLabel}`];
  if (fatalReason) notificationLines.push(fatalReason);
  else if (!lines.length) notificationLines.push(`缺少 ${ACCOUNTS_ENV}`);
  for (const [index, account] of accounts.entries()) {
    const details = Object.entries(account.tasks).flatMap(([key, result]) =>
      result.detail ? [`${TASK_NAMES[key]} ${result.detail}`] : []);
    if (account.reason) details.push(account.reason);
    if (details.length) notificationLines.push(`账号 ${index + 1}｜${details.join("；")}`);
  }
  const notification = await stage("任务", 2, "发送任务通知", async () => {
    let result;
    try {
      result = await notify(NAME, notificationLines.join("\n"));
    } catch {
      result = { kind: "warning", message: "通知不可用或投递失败" };
    }
    return { ...result, value: result.message };
  });
  const finishedAt = now();
  const durationMs = elapsed(started);
  console.log("----------------------------------------");
  log(`账号结果｜${stats(totals)}`);
  for (const line of taskLines) log(line);
  log(`结束时间 ${finishedAt}｜总耗时 ${durationMs} 毫秒｜通知 ${notification}`);
  log(`最终状态｜${statusLabel}`);
  if (exitCode === 0) console.log(DRY_RUN ? "TRAE_WORK_DRY_RUN_OK" : "TRAE_WORK_TASK_OK");
  console.log(`TASK_SUMMARY=${JSON.stringify({
    task: NAME, mode: DRY_RUN ? "dry-run" : "live", action: STATUS_ONLY ? "status" : "checkin",
    status, exitCode, accountCount: totals.total, configurationErrors,
    success: totals.success, alreadyComplete: totals.already, skipped: totals.skipped,
    failed: totals.failed, startedAt, finishedAt, durationMs, notification, task_details: taskDetails,
  })}`);
}

main().catch(() => {
  process.exitCode ||= 1;
  log(`${ICON.failed} 任务未能完成`);
});
