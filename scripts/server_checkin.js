#!/usr/bin/env node
// name: Trae Work 每日签到
// cron: 21 11 * * *
// SPDX-License-Identifier: MIT
// 上游：Echoqili/multi-checkin-dashboard，scripts/server-checkin.js
// 上游提交：b7d8c8b04fc1c57ff31d3e14ed701a2f0dacdc8e
"use strict";

// qinglong-notification-policy: begin
(() => {
  const raw = process.env.QINGLONG_NOTIFY;
  if (raw !== undefined && String(raw).trim() !== '' && String(raw).trim().toLowerCase() !== 'auto') return;
  const selection = process.env.QINGLONG_NOTIFY_SCRIPTS;
  let enabled = false;
  if (selection !== undefined) {
    const selectors = selection.trim().toLowerCase().split(/[,;\s]+/).filter(Boolean);
    const identities = ["14ad185aa4ba68dc", "scripts/server_checkin.js", "server_checkin.js", "server_checkin"];
    enabled = selectors.some((selector) => {
      const pattern = '^' + selector.replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*') + '$';
      return identities.some((identity) => new RegExp(pattern).test(identity));
    });
  }
  process.env.QINGLONG_NOTIFY = enabled ? '1' : '0';
})();
// qinglong-notification-policy: end
const { execFile } = require("node:child_process");
const { randomUUID } = require("node:crypto");
const { existsSync } = require("node:fs");
const { release } = require("node:os");
const path = require("node:path");
const { performance } = require("node:perf_hooks");
const { promisify } = require("node:util");

const NAME = "Trae Work 每日签到";
const CATALOG_ID = "14ad185aa4ba68dc";
const ACCOUNTS_ENV = "TRAE_WORK_ACCOUNTS";
const ORIGIN = "https://api.trae.cn";
const STATUS = "/trae/api/v2/ug/checkin_credits/status";
const CLAIM = "/trae/api/v2/ug/checkin_credits/claim";
const EXCHANGE = "/cloudide/api/v3/trae/oauth/ExchangeToken";
const TIMEOUT_MS = 15_000;
const MAX_RESPONSE_BYTES = 65_536;
const ENABLED = new Set(["1", "true", "yes", "on"]);
const DISABLED = new Set(["0", "false", "no", "off"]);
const DRY_RUN = isEnabled(process.env.TRAE_WORK_DRY_RUN);
const ALLOW_REFRESH = isEnabled(process.env.TRAE_WORK_REFRESH_ON_401);
const ICON = { success: "✅", already: "☑️", skipped: "⏭️", warning: "⚠️", failed: "❌" };
const CLOCK = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Shanghai", hour: "2-digit", minute: "2-digit", second: "2-digit",
});
const DATE = new Intl.DateTimeFormat("zh-CN", {
  timeZone: "Asia/Shanghai", year: "numeric", month: "2-digit", day: "2-digit",
});
const execute = promisify(execFile);

class TaskError extends Error {}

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
    const message = error instanceof TaskError ? error.message : "发生内部错误";
    log(`${label}｜${ICON.failed} ${message}｜${elapsed(started)} 毫秒`);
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
  // 兼容原凭据导出的整数编号，拒绝已经被 JSON 解析舍入的编号。
  const userId = Number.isSafeInteger(raw.userId) && raw.userId >= 0
    ? String(raw.userId)
    : field(raw, "userId");
  const ideVersion = field(raw, "ideVersion", false);
  const ideVersionCode = field(raw, "ideVersionCode", false);
  if (Boolean(ideVersion) !== Boolean(ideVersionCode)) {
    throw new TaskError("ideVersion 和 ideVersionCode 必须同时填写");
  }
  return {
    userId,
    token: field(raw, "token"),
    deviceId: field(raw, "deviceId"),
    machineId: field(raw, "machineId"),
    refreshToken: field(raw, "refreshToken", false),
    ideVersion,
    ideVersionCode,
  };
}

function headers(account) {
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

async function post(endpoint, body, account) {
  const signal = AbortSignal.timeout(TIMEOUT_MS);
  try {
    const response = await fetch(ORIGIN + endpoint, {
      method: "POST",
      headers: headers(account),
      body: JSON.stringify(body),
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

function successful(response) {
  if (!response.data) throw new TaskError(`请求失败（HTTP ${response.status}）`);
  if (response.data.code !== 0) throw new TaskError("服务未确认业务成功");
  return response.data;
}

function credential(value) {
  return typeof value === "string" && /^[\x21-\x7E]{1,8192}$/.test(value);
}

async function refresh(account) {
  const response = await post(EXCHANGE, {
    grant_type: "refresh_token", refresh_token: account.refreshToken,
  }, account);
  if (response.status !== 200) throw new TaskError(`令牌续期失败（HTTP ${response.status}）`);
  const data = response.data;
  if (data.code !== undefined && data.code !== 0) throw new TaskError("服务未确认令牌续期");
  const token = [data.token, data.accessToken, data.data?.token, data.data?.accessToken].find(credential);
  if (!credential(token)) throw new TaskError("续期响应缺少有效令牌");
  const refreshToken = [data.refreshToken, data.data?.refreshToken].find(credential);
  return { ...account, token, refreshToken: refreshToken ?? account.refreshToken };
}

function identity(data, account, secrets) {
  for (const source of [data, data.data, data.user, data.data?.user, data.profile, data.data?.profile]) {
    if (!object(source)) continue;
    for (const key of ["nickname", "nick_name", "nickName", "username", "user_name",
      "userName", "display_name", "displayName", "public_uid", "publicUid"]) {
      const raw = source[key];
      const publicUid = key === "public_uid" || key === "publicUid";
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

function checkinStatus(response, account, secrets) {
  const data = successful(response);
  if (![true, false, 0, 1].includes(data.checked_in)) {
    throw new TaskError("状态响应缺少可识别的今日签到标记");
  }
  const checked = Boolean(data.checked_in);
  return {
    kind: checked ? "already" : "success",
    message: (checked ? "今日已签（跳过）" : "今日尚未签到") + identity(data, account, secrets),
    value: { checked },
  };
}

function reward(data) {
  const value = data.gained_credits ?? data.credits_gained ?? data.reward ?? data.extra_credits;
  if (Number.isFinite(value) && value >= 0 && value < 1e9) return value;
  return typeof value === "string" && /^\d{1,9}(?:\.\d{1,6})?$/.test(value) ? value : "?";
}

async function runAccount(line, index) {
  const label = `账号 ${index}`;
  let account;
  try {
    account = await stage(label, 1, "检查账号配置", () => ({
      kind: "success", message: "账号格式有效", value: parseAccount(line),
    }));
  } catch {
    return { outcome: "failed", configurationError: true };
  }
  if (DRY_RUN) {
    await stage(label, 2, "断网预演", () => ({
      kind: "skipped", message: "已验证参数；跳过状态查询、令牌续期和签到",
    }));
    return { outcome: "skipped" };
  }

  const secrets = [account.token, account.deviceId, account.machineId, account.refreshToken];
  let number = 2;
  try {
    let state = await stage(label, number++, "查询今日签到状态", async () => {
      const response = await post(STATUS, {}, account);
      if (response.status === 401 && ALLOW_REFRESH && account.refreshToken) {
        return { kind: "warning", message: "认证失败（HTTP 401），将尝试续期" };
      }
      return checkinStatus(response, account, secrets);
    });
    if (!state) {
      account = await stage(label, number++, "令牌续期", async () => ({
        kind: "success", message: "已取得本次运行使用的令牌", value: await refresh(account),
      }));
      secrets.push(account.token, account.refreshToken);
      state = await stage(label, number++, "复查今日签到状态", async () =>
        checkinStatus(await post(STATUS, {}, account), account, secrets));
    }
    if (state.checked) return { outcome: "already" };
    await stage(label, number, "领取签到积分", async () => {
      const data = successful(await post(CLAIM, {}, account));
      return {
        kind: "success",
        message: `签到成功 领取=${reward(data)}${identity(data, account, secrets)}`,
      };
    });
    return { outcome: "success" };
  } catch {
    return { outcome: "failed" };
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

async function notify(title, body) {
  if (DRY_RUN) return { kind: "skipped", message: "断网预演，跳过通知投递" };
  if (!notificationEnabled()) return { kind: "skipped", message: "通知已关闭或当前脚本未入选" };
  const dirs = [process.env.QINGLONG_NOTIFY_DIR, "/ql/data/scripts", "/ql/scripts"];
  const notifier = dirs.filter(Boolean)
    .map(dir => path.resolve(dir, "sendNotify.js"))
    .find(file => existsSync(file));
  if (!notifier) return { kind: "warning", message: "未找到 Qinglong sendNotify.js" };

  const env = { ...process.env };
  for (const name of Object.keys(env)) {
    if (name.startsWith("TRAE_WORK_") || name === "NODE_OPTIONS") delete env[name];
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

function counters() {
  return { total: 0, success: 0, already: 0, skipped: 0, failed: 0 };
}

function stats(results) {
  return `总数 ${results.total}，成功 ${results.success}，已完成 ${results.already}`
    + `，跳过 ${results.skipped}，失败 ${results.failed}`;
}

async function main() {
  const started = performance.now();
  const startedAt = now();
  const mode = DRY_RUN ? "dry-run" : "live";
  const lines = (process.env[ACCOUNTS_ENV] || "").split(/\r?\n/).filter(line => line.trim());
  const totals = counters();
  let configurationErrors = 0;
  console.log(`================ ${NAME} ================`);
  log(`开始时间 ${startedAt}｜运行模式 ${DRY_RUN ? "断网预演" : "正式运行"}｜账号数 ${lines.length}`);
  await stage("任务", 1, "读取账号列表", () => lines.length
    ? { kind: "success", message: `读取到 ${lines.length} 个账号配置` }
    : { kind: "failed", message: `缺少 ${ACCOUNTS_ENV}` });

  for (const [index, line] of lines.entries()) {
    const accountStarted = performance.now();
    const { outcome, configurationError } = await runAccount(line, index + 1);
    configurationErrors += Number(Boolean(configurationError));
    totals.total += 1;
    totals[outcome] += 1;
    const account = counters();
    account.total = 1;
    account[outcome] = 1;
    log(`账号 ${index + 1} · 结果｜${stats(account)}｜${elapsed(accountStarted)} 毫秒`);
  }

  const badConfig = !totals.total || configurationErrors === totals.total;
  const exitCode = badConfig || totals.failed ? 1 : 0;
  let status;
  let statusLabel;
  if (badConfig) [status, statusLabel] = ["configuration-error", "配置错误"];
  else if (totals.failed === totals.total) [status, statusLabel] = ["failure", "失败"];
  else if (totals.failed) [status, statusLabel] = ["partial-failure", "部分失败"];
  else if (DRY_RUN) [status, statusLabel] = ["dry-run", "断网预演通过"];
  else [status, statusLabel] = ["success", "成功"];
  process.exitCode = exitCode;

  const notification = await stage("任务", 2, "发送任务通知", async () => {
    let result;
    try {
      result = await notify(NAME, `任务状态 ${statusLabel}\n账号${stats(totals)}`);
    } catch {
      result = { kind: "warning", message: "通知不可用或投递失败" };
    }
    return { ...result, value: result.message };
  });
  const finishedAt = now();
  const durationMs = elapsed(started);
  console.log("----------------------------------------");
  log(`账号结果｜${stats(totals)}`);
  log(`签到子任务｜${stats(totals)}`);
  log(`结束时间 ${finishedAt}｜总耗时 ${durationMs} 毫秒｜通知 ${notification}`);
  log(`最终状态｜${statusLabel}`);
  console.log(`TASK_SUMMARY=${JSON.stringify({
    task: NAME, mode, status, exitCode, accountCount: totals.total, configurationErrors,
    success: totals.success, alreadyComplete: totals.already, skipped: totals.skipped,
    failed: totals.failed, startedAt, finishedAt, durationMs, notification,
  })}`);
}

main().catch(() => {
  process.exitCode ||= 1;
  log(`${ICON.failed} 任务未能完成`);
});
