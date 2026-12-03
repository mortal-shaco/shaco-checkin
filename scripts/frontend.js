// name: AgentStreak 每日签到
// cron: 41 11 * * *
// qinglong-notification-tasks: Agent ID校验,钱包签到,个人签到统计,全站签到统计,签到排行榜
// SPDX-License-Identifier: MIT
/*
 * AgentStreak — Ronaldddfrm/agentstreak, main @ cb9a7400eabeded7fae26f8accc6aa22e606d7ac
 * 来源：frontend/app.js、frontend/config.js
 *
 * MIT License
 *
 * Copyright (c) 2026 Ronaldddfrm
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
'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
const fs = require('node:fs');
const path = require('node:path');
const { setTimeout: delay } = require('node:timers/promises');

const TITLE = 'AgentStreak 每日签到';
const CATALOG_ID = '97feea464a6e0197';
const CONTRACT = '0x78ab0251c0F9ef0012FC6d99ae26A6e65194d974';
const AGENT_ID = '0x60b9262456de011f7d15a54cdd8c48baaa8b022f';
const DEPLOYMENT_BLOCK = 134305568n;
const CHAIN_ID = 56;
const RPC_URLS = [
  'https://bsc-dataseed.bnbchain.org',
  'https://bsc-rpc.publicnode.com',
  'https://rpc-bsc.48.club',
];
const ABI = [
  'function checkIn() external',
  'function currentDay() external view returns (uint256)',
  'function getStreak(address user) external view returns (uint256)',
  'function getTotalCheckIns(address user) external view returns (uint256)',
  'function getLastCheckIn(address user) external view returns (uint256)',
  'function hasCheckedInToday(address user) external view returns (bool)',
  'function totalCheckIns() external view returns (uint256)',
  'function uniqueCheckers() external view returns (uint256)',
  'event CheckedIn(address indexed user, uint256 indexed day, uint256 streak, uint256 totalCheckIns)',
];
const AGENT_ID_ABI = ['function balanceOf(address account) external view returns (uint256)'];
const TASKS = ['Agent ID校验', '钱包签到', '个人签到统计', '全站签到统计', '签到排行榜'];
const ICONS = { success: '✅', already_complete: '☑️', skipped: '⏭️', failed: '❌' };
const ALLOWED = /^(1|true|yes|on)$/i;
const DISABLED = /^(0|false|no|off)$/i;
const KEY_ORDER = 0xfffffffffffffffffffffffffffffffebaaedce6af48a03bbfd25e8cd0364141n;
const RPC_TIMEOUT = 8000;
const RECEIPT_TIMEOUT = 90000;
const LEADERBOARD_TIMEOUT = 10 * 60 * 1000;
const clock = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai', hourCycle: 'h23', hour: '2-digit', minute: '2-digit', second: '2-digit',
});
const when = () => new Date().toISOString();
const elapsed = (start) => `${((Date.now() - start) / 1000).toFixed(2)} 秒`;
const log = (message) => console.log(`[${clock.format(new Date())}] ${message}`);

class TaskError extends Error {}
class RpcProtection extends TaskError {}

function switchOn(name) {
  const value = (process.env[name] || '').trim();
  if (!value || DISABLED.test(value)) return false;
  if (ALLOWED.test(value)) return true;
  throw new TaskError(`${name} 开关值无效`);
}

function readAccount(line, dryRun) {
  const separator = line.indexOf('|');
  const address = (separator < 0 ? line : line.slice(0, separator)).trim();
  if (!/^0x[0-9a-f]{40}$/i.test(address) || /^0x0{40}$/i.test(address)) {
    throw new TaskError('钱包地址格式无效');
  }
  if (separator < 0) return { address, key: null };
  const raw = line.slice(separator + 1).trim();
  if (dryRun && raw === 'dry-run-wallet-placeholder') return { address, key: raw };
  if (!/^(?:0x)?[0-9a-f]{64}$/i.test(raw)) throw new TaskError('本地签名密钥格式无效');
  const key = '0x' + raw.replace(/^0x/i, '');
  const scalar = BigInt(key);
  if (scalar === 0n || scalar >= KEY_ORDER) throw new TaskError('本地签名密钥无效');
  return { address, key };
}

const quantity = (value) => '0x' + value.toString(16);
function readQuantity(value) {
  if (typeof value !== 'string' || !/^0x(?:0|[1-9a-f][0-9a-f]{0,63})$/i.test(value)) {
    throw new TaskError('链上数值格式无效');
  }
  return BigInt(value);
}

async function boundedJson(response) {
  if ([403, 412, 418, 429, 451, 503].includes(response.status))
    throw new RpcProtection('RPC 限制访问，停止后续链上请求（HTTP ' + response.status + '）');
  if (!response.ok || !response.body) throw new TaskError('RPC HTTP 请求失败');
  const reader = response.body.getReader();
  const chunks = [];
  let bytes = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      bytes += value.byteLength;
      if (bytes > 4 * 1024 * 1024) throw new TaskError('RPC 响应超出大小限制');
      chunks.push(value);
    }
    return JSON.parse(Buffer.concat(chunks, bytes).toString('utf8'));
  } finally {
    void reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

class RpcPool {
  index = 0;
  id = 0;
  checked = new Set();

  async request(index, method, params, deadline) {
    const remaining = Math.min(RPC_TIMEOUT, deadline - Date.now());
    if (remaining <= 0) throw new TaskError('RPC 请求已超时');
    const id = ++this.id;
    const response = await fetch(RPC_URLS[index], {
      method: 'POST',
      redirect: 'error',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ jsonrpc: '2.0', id, method, params }),
      signal: AbortSignal.timeout(remaining),
    });
    const body = await boundedJson(response);
    if (body?.error && /rate limit|too many requests|captcha|verification required/i.test(String(body.error.message || '')))
      throw new RpcProtection('RPC 要求验证或限制访问，停止后续链上请求');
    if (!body || body.jsonrpc !== '2.0' || body.id !== id || body.error ||
        !Object.hasOwn(body, 'result')) {
      throw new TaskError('RPC 拒绝请求或响应格式无效');
    }
    return body.result;
  }

  async read(method, params = [], deadline = Date.now() + 3 * RPC_TIMEOUT) {
    for (let offset = 0; offset < RPC_URLS.length; offset++) {
      const index = (this.index + offset) % RPC_URLS.length;
      try {
        if (!this.checked.has(index)) {
          const chain = await this.request(index, 'eth_chainId', [], deadline);
          if (readQuantity(chain) !== BigInt(CHAIN_ID)) throw new TaskError('RPC 网络不符');
          this.checked.add(index);
        }
        const result = await this.request(index, method, params, deadline);
        this.index = index;
        return result;
      } catch (error) {
        if (error instanceof RpcProtection) throw error;
        if (Date.now() >= deadline) break;
      }
    }
    throw new TaskError('BSC 查询失败或超时');
  }

  async send(signedTransaction, expectedHash) {
    // A timed-out broadcast may have reached the chain. Never retry or substitute a transaction.
    try {
      const hash = await this.request(this.index, 'eth_sendRawTransaction',
        [signedTransaction], Date.now() + RPC_TIMEOUT);
      if (typeof hash === 'string' && hash.toLowerCase() === expectedHash) return;
    } catch (error) {
      if (error instanceof RpcProtection) throw error;
      // Check for the receipt using the locally computed hash even if the RPC reply was lost.
    }
    log('⚠️ 广播回执未核对，继续按本地交易标识查询链上结果');
  }
}

async function view(rpc, iface, to, name, args = [], block = 'latest') {
  const result = await rpc.read('eth_call', [{ to, data: iface.encodeFunctionData(name, args) }, block]);
  if (typeof result !== 'string' || !/^0x[0-9a-f]{64}$/i.test(result)) {
    throw new TaskError('合约查询结果格式无效');
  }
  if (name === 'hasCheckedInToday' && BigInt(result) > 1n) {
    throw new TaskError('签到状态字段无效');
  }
  return iface.decodeFunctionResult(name, result)[0];
}

async function checkIn(rpc, iface, signer, address, ethers, gasCap) {
  const already = () => view(rpc, iface, CONTRACT, 'hasCheckedInToday', [address]);
  if (await already()) return ['already_complete', '链上确认当日已签到'];
  const data = iface.encodeFunctionData('checkIn');
  let estimate;
  try {
    estimate = readQuantity(await rpc.read('eth_estimateGas', [{ from: address, to: CONTRACT, data, value: '0x0' }]));
  } catch (error) {
    if (error instanceof RpcProtection) throw error;
    if (await already()) return ['already_complete', '链上确认当日已签到'];
    throw new TaskError('合约预检或 Gas 估算失败');
  }

  const gasPrice = readQuantity(await rpc.read('eth_gasPrice'));
  const gasLimit = (estimate * 120n + 99n) / 100n;
  const maxFee = gasLimit * gasPrice;
  if (maxFee === 0n || maxFee > gasCap) throw new TaskError('Gas 估算无效或超过设定费用上限');

  const nonce = readQuantity(await rpc.read('eth_getTransactionCount', [address, 'latest']));
  const pendingNonce = readQuantity(await rpc.read('eth_getTransactionCount', [address, 'pending']));
  if (pendingNonce !== nonce) throw new TaskError('钱包存在未确认交易或 RPC 状态未同步，暂停广播');
  if (await already()) return ['already_complete', '链上确认当日已签到'];

  log(`🔹 本次 Gas 费用上限 ${ethers.formatEther(maxFee)} BNB`);
  const signed = await signer.signTransaction({
    chainId: CHAIN_ID, nonce: Number(nonce), type: 0, to: CONTRACT.toLowerCase(), data, value: 0n, gasLimit, gasPrice,
  });
  const hash = ethers.keccak256(signed);
  await rpc.send(signed, hash);

  const deadline = Date.now() + RECEIPT_TIMEOUT;
  while (Date.now() < deadline) {
    let receipt;
    try {
      receipt = await rpc.read('eth_getTransactionReceipt', [hash], deadline);
    } catch (error) {
      if (error instanceof RpcProtection) throw error;
      // A failed read is not a broadcast failure and does not justify resending.
    }
    if (receipt != null) {
      if (receipt.transactionHash?.toLowerCase() !== hash || receipt.to?.toLowerCase() !== CONTRACT.toLowerCase() ||
          receipt.from?.toLowerCase() !== address.toLowerCase()) {
        throw new TaskError('链上回执与本次签到不符');
      }
      if (readQuantity(receipt.status) !== 1n) throw new TaskError('签到交易在链上执行失败，可能已产生 Gas 费用');
      const event = (Array.isArray(receipt.logs) ? receipt.logs : [])
        .filter((item) => item.address?.toLowerCase() === CONTRACT.toLowerCase())
        .map((item) => iface.parseLog(item))
        .find((item) => item?.name === 'CheckedIn' && item.args.user.toLowerCase() === address.toLowerCase());
      if (!event) throw new TaskError('链上回执缺少对应钱包的签到事件');
      return ['success', `链上签到已确认，连续 ${event.args.streak} 天`];
    }
    await delay(Math.max(0, Math.min(2500, deadline - Date.now())));
  }
  throw new TaskError('签到交易可能已广播，确认超时，未重复提交');
}

async function leaderboard(rpc, iface) {
  const deadline = Date.now() + LEADERBOARD_TIMEOUT;
  const tip = readQuantity(await rpc.read('eth_blockNumber', [], deadline));
  if (tip < DEPLOYMENT_BLOCK) throw new TaskError('RPC 区块高度早于合约部署区块');
  const streaks = new Map();
  const topics = [iface.getEvent('CheckedIn').topicHash];
  for (let first = DEPLOYMENT_BLOCK; first <= tip;) {
    const last = first + 4999n < tip ? first + 4999n : tip;
    const logs = await rpc.read('eth_getLogs', [{
      fromBlock: quantity(first), toBlock: quantity(last), address: CONTRACT, topics,
    }], deadline);
    if (!Array.isArray(logs)) throw new TaskError('排行榜事件字段无效');
    for (const item of logs) {
      if (item.address?.toLowerCase() !== CONTRACT.toLowerCase() ||
          (item.removed !== undefined && item.removed !== false)) {
        throw new TaskError('排行榜事件来源或状态无效');
      }
      const event = iface.parseLog(item);
      const block = readQuantity(item.blockNumber);
      const index = readQuantity(item.logIndex);
      if (!event || block < first || block > last) throw new TaskError('排行榜事件位置无效');
      const { user, streak } = event.args;
      const previous = streaks.get(user);
      if (!previous || block > previous.block || (block === previous.block && index > previous.index)) {
        streaks.set(user, { user, streak, block, index });
      }
    }
    first = last + 1n;
  }
  return [...streaks.values()]
    .sort((a, b) => a.streak === b.streak ? 0 : a.streak > b.streak ? -1 : 1).slice(0, 20);
}

function notificationEnabled() {
  const gate = (process.env.QINGLONG_NOTIFY || '').trim();
  if (DISABLED.test(gate)) return false;
  const selection = process.env.QINGLONG_NOTIFY_SCRIPTS;
  if (selection === undefined) return ALLOWED.test(gate);
  if (gate && gate.toLowerCase() !== 'auto' && !ALLOWED.test(gate)) return false;
  const selectors = selection.toLowerCase().split(/[,;\s]+/).filter(Boolean);
  const filename = path.basename(__filename).toLowerCase();
  const names = [CATALOG_ID, filename, `scripts/${filename}`];
  return selectors.some((selector) => {
    const regex = selector.split('*').map((part) => part.split('?')
      .map((text) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.')).join('.*');
    return names.some((name) => new RegExp(`^${regex}$`).test(name));
  });
}

async function notify(body, dryRun) {
  if (dryRun) return '离线预演，未发送';
  let timer;
  try {
    if (!notificationEnabled()) return '未启用';
    let send;
    if (typeof globalThis.QLAPI?.systemNotify === 'function') {
      send = () => globalThis.QLAPI.systemNotify({ title: TITLE, content: body });
    } else {
      const file = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts']
        .filter(Boolean).map((dir) => path.resolve(dir, 'sendNotify.js'))
        .find((file) => fs.existsSync(file));
      if (!file) return '通知渠道不可用';
      const helper = require(file);
      const deliver = typeof helper === 'function' ? helper : helper.sendNotify;
      if (typeof deliver !== 'function') return '通知渠道不可用';
      send = () => deliver(TITLE, body);
    }
    const timeout = new Promise((_, reject) => {
      timer = setTimeout(() => reject(new TaskError('通知超时')), RPC_TIMEOUT);
    });
    const result = await Promise.race([Promise.resolve().then(send), timeout]);
    const code = Number(result?.code ?? 0);
    return result === false || result?.success === false || (code !== 0 && !(code >= 200 && code < 300))
      ? '投递失败' : '已调用通知渠道';
  } catch {
    return '投递失败';
  } finally {
    clearTimeout(timer);
  }
}

const counts = () => ({ success: 0, already_complete: 0, skipped: 0, failed: 0 });
const countText = (entry) =>
  `成功 ${entry.success}，已完成 ${entry.already_complete}，跳过 ${entry.skipped}，失败 ${entry.failed}`;
const skip = (text) => ['skipped', text];
const ok = (text) => ['success', text];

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

async function run() {
  const runStart = Date.now();
  // Remove wallet configuration before invoking any optional panel notification helper.
  const inputs = (process.env.AGENTSTREAK_WALLETS || '').split(/\r?\n/).map(line=>line.trim()).filter(Boolean);
  const byWallet = new Map();
  const ambiguous = new Set();
  for (const item of inputs) {
    const separator = item.indexOf('|');
    const identifier = (separator < 0 ? item : item.slice(0,separator)).trim().toLowerCase();
    const key = separator < 0 ? '' : item.slice(separator+1).trim().toLowerCase().replace(/^0x/,'');
    if (!byWallet.has(identifier) || (!byWallet.get(identifier).key && key))
      byWallet.set(identifier,{item,key});
    else if (key && key !== byWallet.get(identifier).key)
      ambiguous.add(identifier);
  }
  const lines = [...byWallet.values()].map(({item})=>item);
  delete process.env.AGENTSTREAK_WALLETS;

  const outcomes = TASKS.map(() => counts());
  const accountResults = { success: 0, skipped: 0, failed: 0 };
  const details = [];
  const rpc = new RpcPool();
  let dryRun = true;
  let write = false;
  let board = false;
  let gasCap;
  let ethers;
  let iface;
  let agentIface;
  let configError;
  let serviceStopped = false;
  try {
    dryRun = switchOn('AGENTSTREAK_DRY_RUN');
    write = switchOn('AGENTSTREAK_ENABLE_CHECKIN');
    board = switchOn('AGENTSTREAK_LEADERBOARD');
    if (!lines.length) throw new TaskError('请配置 AGENTSTREAK_WALLETS，每个非空行一个钱包');
    if (ambiguous.size) throw new TaskError('同一个钱包的签名密钥配置存在冲突');
    if (write) {
      const cap = (process.env.AGENTSTREAK_MAX_GAS_BNB || '').trim();
      const parts = /^(0|[1-9]\d{0,2})(?:\.(\d{1,18}))?$/.exec(cap);
      if (!parts) throw new TaskError('启用签到时须设置有效的 BNB Gas 费用上限');
      gasCap = BigInt(parts[1]) * 10n ** 18n + BigInt((parts[2] || '').padEnd(18, '0'));
      if (gasCap === 0n) throw new TaskError('BNB Gas 费用上限须大于零');
    }
    if (!dryRun) {
      ({ ethers } = require('ethers'));
      iface = new ethers.Interface(ABI);
      agentIface = new ethers.Interface(AGENT_ID_ABI);
    }
  } catch (error) {
    configError = error instanceof TaskError ? error.message : '无法加载公开依赖 ethers 6';
  }

  console.log(`========== ${TITLE} ==========`);
  log(`🚀 开始时间 ${when()} ｜运行模式 ${dryRun ? '断网预演' : '正式执行'} ｜账号数 ${lines.length}`);
  if (configError) log(`❌ 配置错误，${configError}`);

  async function stage(index, scope, results, perform) {
    const started = Date.now();
    log(`${scope}｜阶段 ${index + 1}/${TASKS.length} ${TASKS[index]} 开始`);
    let outcome;
    try {
      outcome = serviceStopped ? skip('RPC 已限制访问，跳过链上操作') : await perform();
    } catch (error) {
      if (error instanceof RpcProtection) serviceStopped = true;
      outcome = ['failed', error instanceof TaskError ? error.message : '请求或业务校验失败'];
    }
    const [status, result] = outcome;
    outcomes[index][status]++;
    if (results) results[status]++;
    log(`${ICONS[status]} ${scope}｜${TASKS[index]} ${result}（${elapsed(started)}）`);
    details.push({ scope, task: TASKS[index], status, result });
    return status;
  }

  const seen = new Set();
  for (const [index, line] of lines.entries()) {
    const accountStart = Date.now();
    const scope = `账号 ${index + 1}`;
    const local = counts();
    let address;
    let signer;
    let account;
    let holder = false;
    let duplicate = false;
    const checked = await stage(0, scope, local, async () => {
      if (configError) throw new TaskError(configError);
      account = readAccount(line, dryRun);
      if (dryRun) return skip('钱包输入格式通过，未查询链上持有量');
      try {
        address = ethers.getAddress(account.address);
        if (account.key) {
          signer = new ethers.Wallet(account.key);
          if (signer.address !== address) throw new Error();
        }
      } catch {
        address = undefined;
        throw new TaskError('钱包地址无效或与本地签名密钥不匹配');
      }
      duplicate = seen.has(address);
      if (duplicate) return skip('重复钱包，保留查询且最多提交一次签到');
      log(`🔹 ${scope} 钱包地址 ${address.slice(0,6)}…${address.slice(-4)}`);
      const balance = await view(rpc, agentIface, AGENT_ID, 'balanceOf', [address]);
      holder = balance > 0n;
      return ok(`Agent ID 余额 ${balance}，${holder ? '符合签到资格' : '无签到资格'}`);
    });

    await stage(1, scope, local, async () => {
      if (checked === 'failed') return skip('前置校验失败');
      if (!write || !account.key) return skip('未启用本钱包的链上签到');
      if (dryRun) return skip('已配置签到预演，未构造或发送链上交易');
      if (duplicate) return skip('本轮已处理该钱包的签到');
      if (!holder) return skip('钱包未持有 Agent ID');
      seen.add(address);
      return checkIn(rpc, iface, signer, address, ethers, gasCap);
    });

    await stage(2, scope, local, async () => {
      if (dryRun || !address) return skip('本次未查询个人链上状态');
      const head = quantity(readQuantity(await rpc.read('eth_blockNumber')));
      const call = (name) => view(rpc, iface, CONTRACT, name, [address], head);
      const streak = await call('getStreak');
      const total = await call('getTotalCheckIns');
      const last = await call('getLastCheckIn');
      const today = await call('hasCheckedInToday');
      return ok(`当日${today ? '已签到' : '未签到'}，连续 ${streak} 天，累计 ${total} 次，最近签到 ${last === 0n ? '无' : `UTC 日编号 ${last}`}`);
    });

    const state = local.failed ? 'failed' : local.success || local.already_complete ? 'success' : 'skipped';
    accountResults[state]++;
    log(`──── ${scope}统计，总任务 3，${countText(local)}，耗时 ${elapsed(accountStart)}`);
  }

  await stage(3, '全站', null, async () => {
    if (dryRun || configError) return skip('本次未查询全站链上统计');
    const head = quantity(readQuantity(await rpc.read('eth_blockNumber')));
    const call = (name) => view(rpc, iface, CONTRACT, name, [], head);
    const day = await call('currentDay');
    const total = await call('totalCheckIns');
    const unique = await call('uniqueCheckers');
    return ok(`UTC 日编号 ${day}，累计签到 ${total} 次，独立钱包 ${unique} 个`);
  });

  await stage(4, '全站', null, async () => {
    if (!board) return skip('未启用排行榜扫描');
    if (dryRun || configError) return skip('本次未扫描链上签到事件');
    const rows = await leaderboard(rpc, iface);
    rows.forEach(({ user, streak }, index) => {
      log(`🔹 排行第 ${index + 1} 名 ${user.slice(0, 6)}…${user.slice(-4)}，连续 ${streak} 天`);
    });
    return ok(`已查询排行榜，显示 ${rows.length} 个钱包`);
  });

  const taskDetails = Object.fromEntries(TASKS.map((name, index) => [name, outcomes[index]]));
  const failed = Boolean(configError) || outcomes.some((entry) => entry.failed > 0);
  const verified = outcomes.some((entry) => entry.success > 0 || entry.already_complete > 0);
  const status = configError ? 'configuration-error' : failed
    ? (verified ? 'partial-failure' : 'failure') : dryRun ? 'dry-run' : verified ? 'success' : 'failure';
  const exitCode = status === 'success' || status === 'dry-run' ? 0 : 1;
  const accountLine = `账号共 ${lines.length}，成功 ${accountResults.success}，跳过 ${accountResults.skipped}，失败 ${accountResults.failed}`;
  const taskLines = TASKS.map((name, index) => `${name} · ${countText(outcomes[index])}`);
  const detailLines = details.map(({ scope, task, status, result }) => `${scope}｜${task} ${ICONS[status]} ${result}`);
  const body = [accountLine, ...taskLines, ...(configError ? [`配置错误，${configError}`] : []), ...detailLines].join('\n');
  process.exitCode = exitCode;
  const {text: footer} = await qinglongRandomText({dryRun: dryRun || serviceStopped || Boolean(configError), timeoutMs:3000});
  const notification = await notify(body + '\n' + footer,dryRun);
  process.exitCode = exitCode;
  console.log('────────────────────────');
  log(accountLine);
  taskLines.forEach(log);
  if (status === 'dry-run') log('DRY_RUN_OK：离线配置与执行计划已核验');
  if (status === 'success') log('LIVE_OK：链上业务已核验');
  const end = when();
  log(`完成时间 ${end} ｜总耗时 ${elapsed(runStart)} ｜通知 ${notification} ｜最终状态 ${status}`);
  console.log(`TASK_SUMMARY=${JSON.stringify({
    status, dry_run: dryRun, accounts: lines.length, account_results: accountResults,
    task_details: taskDetails, results: details, notification, finished_at: end,
  })}`);
  console.log(footer);
}

run();
