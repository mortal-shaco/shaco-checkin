// name: Qoder 每日积分签到
// cron: 28 1 * * *
// qinglong-notification-tasks: 换取短期令牌,查询签到活动,领取每日积分
// SPDX-License-Identifier: MIT
// 改编自 AIcivilization/dsh-model 的 checkin/qoder.ts、checkin/accounts.ts 与 checkin/index.ts（MIT）。
// 协议照 G57651/dsh-dual-checkin 的 qoder 适配器（MIT），与 Qoder 桌面端「用量面板」的领取链路一致。
// 青龙时区设为 Asia/Shanghai。QODER_ACCOUNTS 每行填写 区域|个人访问令牌，区域为 cn 或 intl。
// QODER_DRY_RUN=1 仅校验配置。凭据和短期令牌仅在内存中使用。

'use strict';

// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
const NAME = 'Qoder 每日积分签到';
const CATALOG_ID = 'a8ea8e2e1bae9397';
const REGIONS = new Map([
    ['cn', { label: '国内版', url: 'https://openapi.qoder.com.cn' }],
    ['intl', { label: '国际版', url: 'https://openapi.qoder.sh' }],
]);
const TASKS = ['换取短期令牌', '查询签到活动', '领取每日积分'];
const OUTCOMES = {
    success: '✅ 成功', already_complete: '☑️ 已完成', skipped: '⏭️ 跳过', failed: '❌ 失败',
};
const ENABLED = /^(1|true|yes|on)$/i;
const CLOCK = new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
});
const elapsed = (start) => `${((performance.now() - start) / 1000).toFixed(2)} 秒`;
const log = (message) => console.log(`[${CLOCK.format(new Date())}] ${message}`);
const counts = () => ({ success: 0, already_complete: 0, skipped: 0, failed: 0 });
const stats = (result) => `成功 ${result.success}，已完成 ${result.already_complete}，跳过 ${result.skipped}，失败 ${result.failed}`;
const isObject = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);

class TaskError extends Error {}

function parseAccount(line) {
    const separator = line.indexOf('|');
    const region = separator < 0 ? undefined : REGIONS.get(line.slice(0, separator).trim());
    const pat = separator < 0 ? '' : line.slice(separator + 1).trim();
    if (!region || !pat || /[\s\x00-\x1f\x7f]/u.test(pat)) {
        return { error: '配置无效，请按 区域|个人访问令牌 填写，区域为 cn 或 intl' };
    }
    return { region, pat };
}

async function request(url, init) {
    const signal = AbortSignal.timeout(20_000);
    try {
        const response = await fetch(url, { ...init, signal, redirect: 'error' });
        if (!response.ok) {
            if (response.body) await response.body.cancel();
            if (response.status === 401 || response.status === 403) {
                throw new TaskError(`Qoder 鉴权失败，请检查令牌及区域（HTTP ${response.status}）`);
            }
            throw new TaskError(`Qoder 接口返回 HTTP ${response.status}`);
        }

        const parts = [];
        let bytes = 0;
        if (response.body) {
            for await (const part of response.body) {
                bytes += part.byteLength;
                if (bytes > 1024 * 1024) throw new TaskError('Qoder 响应超过大小限制');
                parts.push(part);
            }
        }
        let body;
        try {
            body = JSON.parse(Buffer.concat(parts, bytes).toString('utf8'));
        } catch {
            throw new TaskError('Qoder 接口返回无效 JSON');
        }
        if (!isObject(body)) throw new TaskError('Qoder 接口返回格式异常');
        return body;
    } catch (error) {
        if (error instanceof TaskError) throw error;
        throw new TaskError(signal.aborted ? 'Qoder 请求超时' : 'Qoder 网络请求失败');
    }
}

async function exchangePat({ region, pat }) {
    const body = await request(`${region.url}/api/v1/jobToken/exchange`, {
        method: 'POST',
        headers: {
            accept: 'application/json', 'content-type': 'application/json',
            'cosy-clienttype': '5', 'cosy-version': '1.0.1', 'user-agent': 'Qoder',
        },
        body: JSON.stringify({ personal_token: pat }),
    });
    if (typeof body.token !== 'string' || !/^[\x21-\x7e]+$/.test(body.token) || body.success === false) {
        throw new TaskError('未取得短期令牌，请检查个人访问令牌及区域');
    }
    return body.token;
}

function epoch(value) {
    if (value == null || value === '') return undefined;
    if (typeof value === 'number' && Number.isFinite(value) && value > 0) {
        return value >= 1e12 ? value : value * 1000;
    }
    return typeof value === 'string' ? Date.parse(value) : NaN;
}

async function findCampaign(base, headers) {
    const body = await request(`${base}/sash/api/v1/me/campaigns`, { method: 'GET', headers });
    const campaigns = body.campaigns ?? body.data?.campaigns;
    if (!Array.isArray(campaigns) || body.success === false) throw new TaskError('Qoder 活动列表格式异常');
    const now = Date.now();
    let invalidTime = false;
    for (const campaign of campaigns) {
        if (campaign?.actionType !== 'CLAIM_BENEFIT') continue;
        const start = epoch(campaign.startAt ?? campaign.beginAt);
        const end = epoch(campaign.endAt);
        if (Number.isNaN(start) || Number.isNaN(end) || start > end) {
            invalidTime = true;
            continue;
        }
        if ((start !== undefined && now < start) || (end !== undefined && now > end)) continue;
        return campaign;
    }
    throw new TaskError(invalidTime ? 'Qoder 活动时间格式异常' : '当前没有可领取的每日签到活动');
}

function positiveAmount(value) {
    if (typeof value !== 'number' && typeof value !== 'string') return undefined;
    const amount = Number(value);
    return Number.isFinite(amount) && amount > 0 ? amount : undefined;
}

async function claimCampaign(base, headers, campaign) {
    if (campaign.claimStatus === 'CLAIMED') return ['already_complete', '活动状态显示今天已领取'];
    const id = campaign.campaignId ?? campaign.id;
    const validNumber = Number.isSafeInteger(id) && id > 0;
    const validString = typeof id === 'string' && id.trim() && !/[\x00-\x1f\x7f]/u.test(id) && id !== '.' && id !== '..';
    if (!validNumber && !validString) throw new TaskError('Qoder 活动缺少有效编号');

    const claim = await request(`${base}/sash/api/v1/me/campaigns/${encodeURIComponent(id)}/claim`, {
        method: 'POST', headers: { ...headers, 'content-type': 'application/json' }, body: '{}',
    });
    const body = isObject(claim.data) ? claim.data : claim;
    if (body.replayed === true) return ['already_complete', '服务端确认今天已领取'];
    if (body.status !== 'CLAIMED' && body.success !== true) throw new TaskError('Qoder 未确认领取成功');

    const reward = positiveAmount(claim.data?.benefit?.amount ?? claim.benefit?.amount);
    if (reward !== undefined) return ['success', `确认领取 ${reward} 积分`];
    const advertised = positiveAmount(campaign.benefit?.amount);
    return ['success', advertised === undefined ? '确认领取每日积分' : `确认领取，活动标注 ${advertised} 积分`];
}

async function runAccount(account, number, dryRun) {
    const start = performance.now();
    const results = [];
    const total = counts();
    let headers;
    let campaign;
    const actions = [
        async () => {
            const token = await exchangePat(account);
            headers = { accept: 'application/json', authorization: `Bearer ${token}`, 'cosy-clienttype': '10', 'user-agent': 'Qoder' };
            return ['success', '已取得短期令牌'];
        },
        async () => {
            campaign = await findCampaign(account.region.url, headers);
            return ['success', campaign.claimStatus === 'CLAIMED' ? '查到今日活动，状态为已领取' : '查到当前可领取活动'];
        },
        () => claimCampaign(account.region.url, headers, campaign),
    ];

    log(`账号 ${number}${account.region ? ` · ${account.region.label}` : ''}`);
    for (const [index, name] of TASKS.entries()) {
        const stage = performance.now();
        log(`  阶段 ${index + 1}/${TASKS.length} ${name}`);
        let result;
        if (index === 0 && account.error) result = ['failed', account.error];
        else if (total.failed) result = ['skipped', '前置阶段失败'];
        else if (dryRun) result = ['skipped', '断网预演'];
        else {
            try {
                result = await actions[index]();
            } catch (error) {
                result = ['failed', error instanceof TaskError ? error.message : 'Qoder 任务执行异常'];
            }
        }
        const [status, detail] = result;
        total[status] += 1;
        results.push({ status, detail });
        log(`  ${OUTCOMES[status]} · ${detail} · ${elapsed(stage)}`);
    }
    const status = total.failed ? 'failed' : results.at(-1).status;
    log(`账号 ${number} · ${OUTCOMES[status]} · 总任务 ${TASKS.length}，${stats(total)} · ${elapsed(start)}`);
    return { number, status, results };
}

async function notificationsEnabled() {
    const mode = (process.env.QINGLONG_NOTIFY ?? 'auto').trim().toLowerCase();
    if (mode !== 'auto' && !ENABLED.test(mode)) return false;
    const selection = process.env.QINGLONG_NOTIFY_SCRIPTS;
    if (selection === undefined) return ENABLED.test(mode);

    const path = await import('node:path');
    const filename = path.resolve(process.argv[1]);
    const basename = path.basename(filename);
    const targets = new Set([CATALOG_ID, basename]);
    for (const root of ['/ql/data/scripts', '/ql/scripts', process.cwd()]) {
        const relative = path.relative(root, filename);
        if (relative && !relative.startsWith(`..${path.sep}`) && relative !== '..') {
            targets.add(relative.split(path.sep).join('/'));
        }
    }
    return selection.split(/[,;\s]+/).some((item) => {
        if (targets.has(item) || item === '*') return true;
        if (!/[*?]/.test(item) || item.includes('/')) return false;
        const pattern = item.split(/([*?])/).map((part) => {
            if (part === '*') return '.*';
            if (part === '?') return '.';
            return part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        }).join('');
        return new RegExp(`^${pattern}$`, 'u').test(basename);
    });
}

async function sendNotification(dryRun, body) {
    if (dryRun) return '预演跳过';
    try {
        if (!(await notificationsEnabled())) return '未启用';

        let send;
        const api = globalThis.QLAPI;
        if (typeof api?.systemNotify === 'function') {
            send = api.systemNotify.bind(api);
        } else {
            const { resolve } = await import('node:path');
            const { pathToFileURL } = await import('node:url');
            const { access } = await import('node:fs/promises');
            const dirs = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
            for (const dir of new Set(dirs)) {
                const file = resolve(dir, 'sendNotify.js');
                try {
                    await access(file);
                    const helper = await import(pathToFileURL(file).href);
                    send = helper.sendNotify ?? helper.default?.sendNotify ?? helper.default;
                    if (typeof send === 'function') break;
                } catch {
                    // 找不到可用的通知模块时继续检查其他面板通知目录。
                }
            }
        }
        if (typeof send !== 'function') return '⚠️ 通知渠道不可用';

        let timer;
        try {
            const timeout = new Promise((_, reject) => {
                timer = setTimeout(() => reject(new Error()), 15_000);
            });
            const sent = await Promise.race([send(NAME, body), timeout]);
            return sent === false ? '⚠️ 发送失败' : '已提交';
        } finally {
            clearTimeout(timer);
        }
    } catch {
        return '⚠️ 发送失败';
    }
}

async function main() {
    const start = performance.now();
    const dryRun = ENABLED.test((process.env.QODER_DRY_RUN ?? '').trim());
    const accounts = (process.env.QODER_ACCOUNTS ?? '').split(/\r?\n/u).map((line) => line.trim()).filter(Boolean).map(parseAccount);
    console.log(`========== ${NAME} ==========`);
    log('开始（北京时间）');
    log(`运行模式 ${dryRun ? '断网预演' : '正式运行'} · 账号数 ${accounts.length}`);

    const accountResults = [];
    const totals = counts();
    const taskDetails = Object.fromEntries(TASKS.map((task) => [task, counts()]));
    for (const [index, account] of accounts.entries()) {
        const result = await runAccount(account, index + 1, dryRun);
        totals[result.status] += 1;
        result.results.forEach(({ status }, taskIndex) => { taskDetails[TASKS[taskIndex]][status] += 1; });
        accountResults.push(result);
    }

    const configError = accounts.length === 0 ? '缺少 QODER_ACCOUNTS，请配置至少一个账号' :
        accounts.every((account) => account.error) ? '所有账号的配置都无效' : '';
    let status = 'success';
    let finalLabel = '签到已核验完成';
    if (configError) [status, finalLabel] = ['configuration-error', '配置错误'];
    else if (totals.failed) {
        [status, finalLabel] = totals.failed === accounts.length ? ['failure', '签到失败'] : ['partial-failure', '部分账号失败'];
    } else if (dryRun) [status, finalLabel] = ['dry-run', '预演配置校验通过'];
    const exitCode = configError || totals.failed ? 1 : 0;

    const lines = [
        `账号共 ${accounts.length} 个，${stats(totals)}`,
        ...TASKS.map((task, index) => {
            const detail = accountResults.map(({ number, results }) => `账号 ${number} ${results[index].detail}`).join('；');
            return `${task} · ${stats(taskDetails[task])}${detail ? ` · ${detail}` : ''}`;
        }),
        ...(configError ? [configError] : []),
        `结果 ${finalLabel}`,
    ];
    const notification = await sendNotification(dryRun, lines.join('\n'));
    process.exitCode = exitCode;
    console.log('----------------------------------------');
    for (const line of lines) log(line);
    log(`结束（北京时间） · 总耗时 ${elapsed(start)} · 通知 ${notification}`);
    console.log(`TASK_SUMMARY=${JSON.stringify({
        status, mode: dryRun ? 'dry-run' : 'live', accounts: accounts.length, ...totals,
        task_details: taskDetails, account_results: accountResults, notification,
        ...(configError ? { reason: configError } : {}),
    })}`);
}

main();
