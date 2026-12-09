// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// name: 天津大学算力平台签到
// cron: 32 8 * * *
'use strict'

/**
 * name: 天津大学算力平台签到
 * cron: 30 8 * * *
 * qinglong-notification-tasks: 账号登录,状态查询,每日签到,额度自动消耗
 * SPDX-License-Identifier: MIT
 * 基于 sincos45/dsh-tjusai 的 TJUSAI companion plugin
 * 上游：sincos45/dsh-tjusai，4510c4bec28e2951b48366372d90acfd25e6886b，index.js
 */

const fs = require('node:fs')
const path = require('node:path')

const TITLE = '天津大学算力平台签到'
const CATALOG_ID = 'd5dc11e0a825327f'
const ORIGIN = 'https://tjusai.xzinfra.com'
const TIMEZONE_QUERY = '?timezone=Asia%2FShanghai'
const TASKS = ['账号登录', '状态查询', '每日签到', '额度自动消耗']
const ICONS = {success: '✅', already_complete: '☑️', skipped: '⏭️', failed: '❌'}
const STATUS = {success: '成功', already_complete: '已完成', skipped: '跳过', failed: '失败'}
const ENABLED = ['1', 'true', 'yes', 'on']
const DISABLED = ['0', 'false', 'no', 'off']
const ZERO_COUNTS = {success: 0, already_complete: 0, skipped: 0, failed: 0}

class TaskError extends Error {}

function flag(name, defaultValue) {
  const value = (process.env[name] ?? '').trim().toLowerCase()
  if (!value) return defaultValue
  if (ENABLED.includes(value)) return true
  if (DISABLED.includes(value)) return false
  throw new TaskError(`${name} 请填写 1（开启）或 0（关闭）`)
}

function readAccounts() {
  const accounts = []
  const seen = new Set()
  function add(email, password, source) {
    const normalized = email.trim()
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalized) || !password) {
      accounts.push({error: `${source} 缺少有效邮箱或密码`})
      return
    }
    const key = JSON.stringify([normalized, password])
    if (seen.has(key)) return
    seen.add(key)
    accounts.push({email: normalized, password})
  }

  const lines = name => (process.env[name] ?? '').split(/\r?\n/)
  for (const line of lines('TJUSAI_ACCOUNTS')) {
    if (!line.trim()) continue
    const delimiter = line.indexOf('|')
    if (delimiter < 0) {
      accounts.push({error: 'TJUSAI_ACCOUNTS 请按邮箱|密码填写'})
      continue
    }
    add(line.slice(0, delimiter), line.slice(delimiter + 1), 'TJUSAI_ACCOUNTS')
  }

  const emails = lines('TJUSAI_EMAIL')
  const passwords = lines('TJUSAI_PASSWORD')
  for (let i = 0; i < Math.max(emails.length, passwords.length); i++) {
    const email = emails[i] ?? ''
    const password = passwords[i] ?? ''
    if (email.trim() || password) add(email, password, 'TJUSAI_EMAIL 与 TJUSAI_PASSWORD')
  }
  return accounts
}

function record(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

async function readJson(response) {
  if (!response.body) throw new TaskError('平台响应缺少正文')
  const reader = response.body.getReader()
  const chunks = []
  let size = 0
  try {
    for (;;) {
      const {done, value} = await reader.read()
      if (done) break
      size += value.byteLength
      if (size > 512 * 1024) throw new TaskError('平台响应超过大小限制')
      chunks.push(value)
    }
    return JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(Buffer.concat(chunks)))
  } catch (error) {
    void reader.cancel().catch(() => {})
    if (error instanceof TaskError) throw error
    throw new TaskError('平台响应中断或格式无效')
  } finally {
    reader.releaseLock()
  }
}

async function requestJson(route, {method = 'GET', body, token, timeout = 25000} = {}) {
  const headers = {accept: 'application/json', 'content-type': 'application/json'}
  if (token) headers.authorization = `Bearer ${token}`
  let response
  try {
    response = await fetch(ORIGIN + route, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(timeout),
      redirect: 'error',
    })
  } catch {
    throw new TaskError('平台请求失败或超时')
  }
  // Writes can acknowledge without a body. Their callers still verify the resulting state.
  if (response.status === 204 && (method === 'POST' || method === 'PUT')) {
    return {data: null, code: null}
  }
  const payload = await readJson(response).catch(error => {
    if (response.ok) throw error
    return null
  })
  if (!response.ok || (record(payload) && Object.hasOwn(payload, 'code') && payload.code !== 0)) {
    const error = new TaskError(response.ok ? '平台业务请求失败' : `平台请求失败（HTTP ${response.status}）`)
    error.httpStatus = response.status
    error.already = payload?.reason === 'CHECKIN_ALREADY_TODAY'
    throw error
  }
  if (!record(payload) && !Array.isArray(payload)) throw new TaskError('平台响应缺少业务数据')
  return {
    data: record(payload) && Object.hasOwn(payload, 'data') ? payload.data : payload,
    code: payload.code,
  }
}

function createSession(account, secrets) {
  let token
  let expiresAt = 0
  async function login() {
    const {code, data} = await requestJson('/api/v1/auth/login', {
      method: 'POST',
      body: {email: account.email, password: account.password},
      timeout: 20000,
    })
    if (code !== 0 || !record(data)) throw new TaskError('平台未确认登录成功')
    if (data.temp_token) throw new TaskError('账号需要二次验证，请在平台官网处理')
    if (typeof data.access_token !== 'string' || !data.access_token.trim()) {
      throw new TaskError('登录响应缺少会话凭据')
    }
    token = data.access_token
    secrets.add(token)
    expiresAt = Date.now() + 20 * 60 * 1000
  }

  async function api(route, options) {
    if (Date.now() >= expiresAt) await login()
    try {
      return (await requestJson(route, {...options, token})).data
    } catch (error) {
      if (error.httpStatus !== 401) throw error
      await login()
      return (await requestJson(route, {...options, token})).data
    }
  }

  return {login, api}
}

async function readQuota(api) {
  const quota = await api('/api/v1/quota-refresh' + TIMEZONE_QUERY)
  if (!record(quota) || !record(quota.checkin) || typeof quota.checkin.checked_in_today !== 'boolean') {
    throw new TaskError('平台额度响应缺少有效的今日签到状态')
  }
  return quota
}

const number = value => Number.isFinite(value) ? value : null
const boolean = value => typeof value === 'boolean' ? value : null

function safeLabel(value, secrets, publicUid = false) {
  if (publicUid && Number.isSafeInteger(value) && value >= 0) value = String(value)
  if (typeof value !== 'string' || !value.trim() || value.length > 160) return null
  if (/[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069@]|https?:|bearer\s|cookie\s*[:=]|token\s*[:=]|\+\d[\d ()-]{6,}/i.test(value)) return null
  if (!publicUid && /(?:^|\D)1[3-9]\d{9}(?:\D|$)/.test(value)) return null
  for (const secret of secrets) {
    if (value === secret || (secret.length >= 8 && value.includes(secret))) return null
  }
  return value
}

async function readSubscription(api, secrets) {
  try {
    const entries = await api('/api/v1/subscriptions/active' + TIMEZONE_QUERY)
    if (!Array.isArray(entries)) throw new TaskError('订阅响应格式无效')
    if (entries.length === 0) return {state: '无有效订阅'}
    const current = entries[0]
    if (!record(current)) throw new TaskError('订阅响应格式无效')
    const group = record(current.group) ? current.group : {}
    const expiration = Date.parse(current.expires_at)
    return {
      state: '有有效订阅',
      plan: safeLabel(group.name, secrets),
      platform: safeLabel(group.platform, secrets),
      rate: number(group.rate_multiplier),
      expiration: Number.isFinite(expiration) ? new Date(expiration).toISOString() : null,
      daysLeft: Number.isFinite(expiration) ? Math.max(0, Math.ceil((expiration - Date.now()) / 86400000)) : null,
      monthlyLimit: number(group.monthly_limit_usd),
      monthlyUsage: number(current.monthly_usage_usd),
      dailyLimit: number(group.daily_limit_usd),
      dailyUsage: number(current.daily_usage_usd),
      rpm: number(group.rpm_limit),
    }
  } catch {
    return {state: '订阅查询不可用'}
  }
}

function quotaResult(quota) {
  return {
    checkedIn: quota.checkin.checked_in_today,
    rewarded: boolean(quota.checkin.rewarded_today),
    streak: number(quota.checkin.streak_days),
    available: number(quota.available),
    pending: number(quota.pending),
    maxAvailable: number(quota.checkin.max_available),
    autoConsume: boolean(quota.auto_consume),
    blocked: Boolean(quota.block_reason),
  }
}

async function readStatus(api, secrets, verifiedQuota) {
  const quota = verifiedQuota ?? await readQuota(api)
  const me = await api('/api/v1/auth/me' + TIMEZONE_QUERY)
  const identityFields = ['nickname', 'username', 'display_name', 'displayName', 'public_uid', 'publicUid']
  if (!record(me)) throw new TaskError('平台账号响应缺少有效信息')
  const identity = identityFields.map(key => safeLabel(me[key], secrets, key.startsWith('public'))).find(Boolean)
  if (!identity && !(typeof me.email === 'string' && me.email) && number(me.balance) === null) {
    throw new TaskError('平台账号响应缺少有效信息')
  }
  const subscription = await readSubscription(api, secrets)
  return {identity, live: {...quotaResult(quota), balance: number(me.balance), subscription}}
}

function valuesText(data, labels) {
  return Object.entries(labels)
    .filter(([key]) => data[key] !== null && data[key] !== undefined)
    .map(([key, label]) => `${label}${data[key]}`)
}

function describeLive(live) {
  const details = [live.checkedIn ? '今日已签到' : '今日未签到']
  if (live.rewarded !== null) details.push(live.rewarded ? '今日奖励已发放' : '今日奖励未发放')
  details.push(...valuesText(live, {
    balance: '余额 ', streak: '连续签到天数 ', available: '可用额度 ', pending: '待用额度 ', maxAvailable: '额度上限 ',
  }))
  if (live.autoConsume !== null) details.push(live.autoConsume ? '自动消耗开启' : '自动消耗关闭')
  if (live.blocked) details.push('平台标记额度刷新受阻')
  if (live.subscription) {
    details.push(live.subscription.state, ...valuesText(live.subscription, {
      plan: '套餐 ', platform: '平台 ', rate: '倍率 ', expiration: '到期时间 ', daysLeft: '剩余天数 ',
      monthlyLimit: '月限额（美元） ', monthlyUsage: '月用量（美元） ',
      dailyLimit: '日限额（美元） ', dailyUsage: '日用量（美元） ', rpm: '每分钟请求上限 ',
    }))
  }
  return details.join('，')
}

const outcome = (status, detail) => ({status, detail})
const success = detail => outcome('success', detail)
const already = detail => outcome('already_complete', detail)
const skipped = detail => outcome('skipped', detail)
const failed = detail => outcome('failed', detail)
const errorMessage = error => error instanceof TaskError ? error.message : '程序处理失败'
const elapsed = started => ((performance.now() - started) / 1000).toFixed(2)

function localTime(date = new Date()) {
  const pad = n => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}

function logStage(index, result, started, identity) {
  const time = localTime().slice(11)
  const label = identity ? `（平台账号 ${identity}）` : ''
  console.log(`[${time}] [${index + 1}/${TASKS.length}] ${ICONS[result.status]} ${TASKS[index]} · ${result.detail}${label} · ${elapsed(started)} 秒`)
}

async function runAccount(account, options, secrets) {
  const session = createSession(account, secrets)
  const results = []
  let identity
  let live

  async function stage(action) {
    const started = performance.now()
    const previousIdentity = identity
    let result
    try {
      result = await action()
    } catch (error) {
      result = failed(errorMessage(error))
    }
    logStage(results.length, result, started, identity !== previousIdentity ? identity : null)
    results.push(result)
  }

  await stage(async () => {
    if (account.error) return failed(account.error)
    if (options.error) return failed(options.error)
    if (options.dryRun) return skipped('断网预演，账号格式核验通过')
    await session.login()
    return success('平台已确认登录')
  })

  await stage(async () => {
    if (results[0].status === 'failed') return skipped('登录未通过')
    if (options.dryRun) return skipped('断网预演，计划查询账号及额度状态')
    const status = await readStatus(session.api, secrets)
    identity = status.identity
    live = status.live
    return success(describeLive(live))
  })

  await stage(async () => {
    if (!options.checkin) return skipped('每日签到开关已关闭')
    if (options.dryRun && results[0].status !== 'failed') return skipped('断网预演，计划在今日未签到时提交')
    if (!live) return skipped('未核实今日签到状态')
    if (live.checkedIn) return already('官方额度接口确认今日已签到')
    let conflict = false
    try {
      await session.api('/api/v1/checkin', {method: 'POST', body: {}})
    } catch (error) {
      if (!error.already && error.httpStatus !== 409) throw error
      conflict = true
    }
    const verifiedQuota = await readQuota(session.api)
    live = {...live, ...quotaResult(verifiedQuota)}
    if (!live.checkedIn) return failed('平台未确认今日已签到')
    const current = await readStatus(session.api, secrets, verifiedQuota).catch(() => null)
    if (current) {
      identity = current.identity || identity
      live = current.live
    }
    const detail = describeLive(live)
    return conflict ? already(detail) : success(detail)
  })

  await stage(async () => {
    if (!options.autoConsume) return skipped('自动消耗开关未开启')
    if (!options.checkin) return skipped('只查询模式')
    if (options.dryRun && results[0].status !== 'failed') return skipped('断网预演，计划在确认今日已签到后开启')
    if (!live?.checkedIn || results[2].status === 'failed') return skipped('未核实今日已签到')
    if (live.autoConsume === true) return already('平台已开启额度自动消耗')
    if (live.autoConsume !== false) return failed('平台未返回有效的自动消耗状态')
    await session.api('/api/v1/quota-refresh/auto-consume', {method: 'PUT', body: {enabled: true}})
    live = {...live, ...quotaResult(await readQuota(session.api))}
    return live.autoConsume === true ? success('平台已确认开启额度自动消耗') : failed('平台未确认自动消耗已开启')
  })
  return results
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

function countStatuses(statuses) {
  const counts = {...ZERO_COUNTS}
  for (const status of statuses) counts[status]++
  return {total: statuses.length, ...counts}
}

function accountStatus(results) {
  const statuses = results.map(result => result.status)
  if (statuses.includes('failed')) return 'failed'
  if (statuses.every(status => status === 'skipped')) return 'skipped'
  if (statuses[2] === 'already_complete' && statuses[3] !== 'success') return 'already_complete'
  return 'success'
}

function describeCounts(counts) {
  return Object.keys(ZERO_COUNTS).map(key => `${ICONS[key]} ${STATUS[key]}：${counts[key]}`).join(' · ')
}

function selectedForNotification() {
  const gate = (process.env.QINGLONG_NOTIFY ?? 'auto').trim().toLowerCase()
  const forcedOn = ENABLED.includes(gate)
  if (!forcedOn && gate !== 'auto') return false
  const listing = process.env.QINGLONG_NOTIFY_SCRIPTS
  if (listing === undefined) return forcedOn

  const filename = path.basename(__filename)
  const scriptPath = __filename.split('/scripts/').pop()
  const relative = path.relative(process.cwd(), __filename).split(path.sep).join('/')
  return listing.split(/[,;\s]+/).filter(Boolean).some(selector => {
    const value = selector.replace(/^\.\//, '')
    if ([CATALOG_ID, filename, scriptPath, relative].includes(value)) return true
    if (value.includes('/') || !/[*?]/.test(value)) return false
    const pattern = value.split(/([*?])/).map(part => {
      if (part === '*') return '.*'
      if (part === '?') return '.'
      return part.replace(/[|\\{}()[\]^$+?.]/g, '\\$&')
    }).join('')
    return new RegExp(`^${pattern}$`).test(filename)
  })
}

function findNotifier() {
  const panel = globalThis.QLAPI
  if (typeof panel?.systemNotify === 'function') {
    return (title, content) => panel.systemNotify({title, content})
  }

  const dirs = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts']
  for (const dir of dirs.filter(Boolean)) {
    const file = path.resolve(dir, 'sendNotify.js')
    if (!fs.existsSync(file)) continue
    try {
      const module = require(file)
      if (typeof module === 'function') return module
      if (typeof module.sendNotify === 'function') return module.sendNotify.bind(module)
    } catch {}
  }
  return null
}

async function notify(body, dryRun) {
  if (dryRun) return '断网预演，未发送'
  let timer
  try {
    if (!selectedForNotification()) return '未启用'
    const send = findNotifier()
    if (!send) return '渠道不可用'
    const timeout = new Promise((_, reject) => {
      timer = setTimeout(() => reject(new TaskError('通知超时')), 15000)
    })
    const value = await Promise.race([send(TITLE, body), timeout])
    return value === false || value?.success === false || value?.ok === false ? '发送失败' : '已发送'
  } catch {
    return '发送失败'
  } finally {
    clearTimeout(timer)
  }
}

function notificationBody(summary, footer) {
  const lines = [`账号统计 · 总数：${summary.accounts.total}`, describeCounts(summary.accounts)]
  for (let stage = 0; stage < TASKS.length; stage++) {
    const name = TASKS[stage]
    lines.push(`${name} · ${describeCounts(summary.task_details[name])}`)
    for (const account of summary.account_details) {
      const result = account.results[stage]
      lines.push(`账号 ${account.index} · ${STATUS[result.status]} · ${result.detail}`)
    }
  }
  if (summary.configuration_error) lines.push(summary.configuration_error)
  return [...lines, footer].join('\n')
}

async function main() {
  const started = performance.now()
  const startedAt = localTime()
  const options = {dryRun: true, checkin: true, autoConsume: false}
  try {
    options.dryRun = flag('TJUSAI_DRY_RUN', false)
    options.checkin = flag('TJUSAI_CHECKIN', true)
    options.autoConsume = flag('TJUSAI_AUTO_CONSUME', false)
  } catch (error) {
    options.error = errorMessage(error)
  }
  const accounts = readAccounts()
  const secrets = new Set(accounts.filter(account => !account.error).flatMap(({email, password}) => [email, password]))
  const configurationError = options.error || (accounts.length === 0
    ? '未配置账号，请设置 TJUSAI_ACCOUNTS 或配套填写旧变量 TJUSAI_EMAIL 与 TJUSAI_PASSWORD'
    : null)

  console.log(`==== ${TITLE} 开始 ====`)
  console.log(`开始时间：${startedAt}`)
  console.log(`运行模式：${options.dryRun ? '断网预演' : options.checkin ? '正式运行' : '只查询'}`)
  console.log(`账号数量：${accounts.length}`)
  if (configurationError) console.log(`[${localTime().slice(11)}] ❌ ${configurationError}`)

  const accountDetails = []
  for (const [index, account] of accounts.entries()) {
    const accountStarted = performance.now()
    const label = `${index + 1}/${accounts.length}`
    console.log(`==== 账号 ${label} 开始 ====`)
    const results = await runAccount(account, options, secrets)
    const status = accountStatus(results)
    accountDetails.push({index: index + 1, status, results})
    const counts = countStatuses(results.map(result => result.status))
    console.log(`[${localTime().slice(11)}] ${ICONS[status]} 账号结果：${STATUS[status]} · 任务数：${counts.total} · ${describeCounts(counts)} · ${elapsed(accountStarted)} 秒`)
    console.log(`==== 账号 ${label} 完成 ====`)
    const processed = index + 1
    if (processed % 10 === 0 || processed === accounts.length) {
      console.log(`[${localTime().slice(11)}] 📈 账号进度：${processed}/${accounts.length}（${Math.round(processed / accounts.length * 100)}%）`)
    }
  }

  const accountCounts = countStatuses(accountDetails.map(account => account.status))
  const summary = {
    status: configurationError ? 'configuration-error'
      : accountCounts.failed ? (accountCounts.failed === accounts.length ? 'failure' : 'partial-failure')
        : options.dryRun ? 'dry-run' : 'success',
    dry_run: options.dryRun,
    accounts: accountCounts,
    tasks: countStatuses(accountDetails.flatMap(account => account.results.map(result => result.status))),
    task_details: Object.fromEntries(TASKS.map((name, stage) => {
      const {total, ...counts} = countStatuses(accountDetails.map(account => account.results[stage].status))
      return [name, counts]
    })),
    account_details: accountDetails,
  }
  if (configurationError) summary.configuration_error = configurationError
  process.exitCode = configurationError || accountCounts.failed ? 1 : 0

  const {text: footer} = await qinglongRandomText({dryRun: options.dryRun})
  summary.notification = await notify(notificationBody(summary, footer), options.dryRun)
  const finalStates = {
    'configuration-error': '配置错误', failure: '失败', 'partial-failure': '部分失败', 'dry-run': '断网预演', success: '成功',
  }
  console.log('📊 === 汇总统计 ===')
  console.log(`任务统计 · 总数：${summary.tasks.total}`)
  console.log(describeCounts(summary.tasks))
  console.log(`账号统计 · 总数：${summary.accounts.total}`)
  console.log(describeCounts(summary.accounts))
  console.log(`总耗时：${elapsed(started)} 秒`)
  console.log(`完成时间：${localTime()}`)
  console.log(`最终状态：${finalStates[summary.status]}`)
  console.log(`通知状态：${summary.notification}`)
  console.log(`TASK_SUMMARY=${JSON.stringify(summary)}`)
  console.log(footer)
}

void main()
