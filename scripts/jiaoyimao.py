#!/usr/bin/env python3
# name: 交易猫签到
# cron: 35 6 * * *
# SPDX-License-Identifier: MIT
# 独立维护，交易猫积分接口来源事实见说明。
"""通过本人的交易猫积分中心会话运行每日签到及积分查询。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

from datetime import datetime
import fnmatch
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request

_QL_RANDOM_TEXT_URL = "https://v1.hitokoto.cn/?encode=json"
_QL_RANDOM_TEXT_FALLBACKS = (
    "保持热爱，奔赴山海。",
    "一路向前，沿途都是风景。",
    "今天也是元气满满的一天。",
    "心中有方向，脚下有力量。",
    "享受旅程，也享受抵达。",
)


def _ql_text_one_line(value):
    if not isinstance(value, str):
        return ""
    return _ql_text_re.sub(r"[\s\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]+", " ", value).strip()


def fetch_random_text(timeout=8.0, max_length=280):
    """Read a public sentence without sending account headers or parameters."""
    req = _ql_text_request.Request(
        _QL_RANDOM_TEXT_URL,
        method="GET",
        headers={"Accept": "application/json", "User-Agent": "qinglong-random-text/1.0"},
    )
    try:
        with _ql_text_request.urlopen(req, timeout=timeout) as response:
            raw = response.read(16_385)
            if len(raw) > 16_384:
                return None, "文案接口响应超过 16 KiB"
            charset = response.headers.get_content_charset() or "utf-8"
            payload = _ql_text_json.loads(raw.decode(charset))
    except _ql_text_error.HTTPError as error:
        code = error.code
        if error.fp is not None:
            error.close()
        return None, f"HTTP {code}"
    except TimeoutError:
        return None, "文案请求超时"
    except OSError:
        return None, "文案网络请求失败"
    except (ValueError, LookupError, RecursionError):
        return None, "文案接口未返回有效 JSON"

    if not isinstance(payload, dict):
        return None, "文案响应格式无效"
    text = _ql_text_one_line(payload.get("hitokoto"))
    if not text or text.startswith("TASK_SUMMARY="):
        return None, "接口未返回有效文案"
    source = _ql_text_one_line(payload.get("from"))
    author = _ql_text_one_line(payload.get("from_who"))
    if source and author:
        text = f"{text} —— {author}《{source}》"
    elif source:
        text = f"{text} ——《{source}》"
    elif author:
        text = f"{text} —— {author}"
    if len(text) > max_length:
        return None, f"接口文案超过 {max_length} 字"
    return text, None


def random_text(fallbacks=(), *, dry_run=False, timeout=8.0, max_length=280):
    """Return one line and an optional reason for using a local fallback."""
    if dry_run:
        error = "断网预演"
    else:
        text, error = fetch_random_text(timeout=timeout, max_length=max_length)
        if text:
            return text, None
    options = [_ql_text_one_line(value) for value in fallbacks]
    local = [value for value in options if value and len(value) <= max_length and not value.startswith("TASK_SUMMARY=")]
    if not local:
        local = [value[:max_length] for value in _QL_RANDOM_TEXT_FALLBACKS]
    return _ql_text_random.choice(local), error
# qinglong-random-text: end

TITLE = '交易猫签到'
BASE = 'https://m.jiaoyimao.com/api2/account/integration/'
INTEGRATION = 'https://m.jiaoyimao.com/account/integration/center'
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
STEPS = ('total', 'success', 'alreadyComplete', 'skipped', 'failed')


class TaskError(Exception):
    pass


class ServiceStop(TaskError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ServiceStop('积分接口要求跳转，请回交易猫检查会话')


def log(message):
    print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


def read_accounts():
    inputs = []
    for line in os.getenv('JIAOYIMAO_ACCOUNTS', '').splitlines():
        if not line.strip():
            continue
        token, separator, cookie = line.partition('\t')
        if not separator:
            raise TaskError('JIAOYIMAO_ACCOUNTS 每行需要用制表符分开 CSRF 和 Cookie')
        inputs.append((token.strip(), cookie.strip()))
    legacy = (os.getenv('JIAOYIMAO_CSRF_TOKEN', '').strip(), os.getenv('JIAOYIMAO_COOKIE', '').strip())
    if any(legacy):
        inputs.append(legacy)
    if not inputs:
        raise TaskError('请配置本人积分中心的会话 Cookie 和 CSRF')
    accounts = []
    seen = set()
    for csrf, cookie in inputs:
        if not csrf or not cookie or re.search(r'[\x00-\x1f\x7f]', csrf + cookie):
            raise TaskError('同一会话的 CSRF 和 Cookie 均须填写有效值')
        pairs = [item.strip().partition('=') for item in cookie.split(';') if item.strip()]
        if not pairs or any(not name or not separator or not value for name, separator, value in pairs):
            raise TaskError('Cookie 必须是本人会话的请求头原值')
        key = tuple(sorted(pairs))
        if key in seen:
            continue
        seen.add(key)
        accounts.append((csrf, cookie))
    return accounts


def check_service(code, message=''):
    if str(code) in {'401', '403', '429'} or re.search(
        r'验证码|安全验证|验证后|验证失败|访问频繁|风控|频率限制|限流|未登录|登录过期|captcha|challenge|rate limit',
        message, re.I,
    ):
        raise ServiceStop('服务要求重新登录、验证或暂缓访问，请在交易猫积分中心确认')


def get(action, account):
    csrf, cookie = account
    request = Request(BASE + action, headers={
        'Accept': 'application/json',
        'Referer': INTEGRATION,
        'X-CSRF-Token': csrf,
        'Cookie': cookie,
    })
    try:
        with build_opener(NoRedirect()).open(request, timeout=15) as response:
            check_service(response.status)
            if response.status != 200:
                raise TaskError(f'接口 HTTP {response.status}')
            raw = response.read(262_145)
    except HTTPError as exc:
        check_service(exc.code)
        raise TaskError(f'接口 HTTP {exc.code}，未确认业务成功') from None
    except (URLError, TimeoutError, OSError):
        raise TaskError('积分中心连接失败或超时，未确认业务成功') from None
    if len(raw) > 262_144:
        raise TaskError('积分响应超过安全上限')
    if raw.lstrip().startswith(b'<'):
        raise ServiceStop('积分接口返回网页，请在交易猫确认登录及验证状态')
    try:
        payload = json.loads(raw)
    except (UnicodeDecodeError, ValueError):
        raise TaskError('积分接口未返回有效 JSON') from None
    if not isinstance(payload, dict):
        raise TaskError('积分接口响应结构异常')
    check_service(payload.get('stateCode', payload.get('code')),
                  str(payload.get('message') or payload.get('msg') or payload.get('toastMsg') or ''))
    return payload


def read_balance(payload):
    data = payload.get('data')
    amount = data.get('amountLeft') if isinstance(data, dict) else None
    valid = (type(amount) is int and 0 <= amount < 10**40
             or type(amount) is float and math.isfinite(amount) and amount >= 0
             or isinstance(amount, str) and re.fullmatch(r'[0-9]{1,30}(?:\.[0-9]{1,9})?', amount))
    if payload.get('stateCode') != 200 or not valid:
        raise TaskError('积分查询未返回确认结果或有效余额')
    return f'当前剩余积分 {amount}'


def run_account(index, account, dry):
    counts = dict.fromkeys(STEPS, 0)
    stages = (('signin', '每日签到'), ('getMyIntegration', '查询剩余积分'))
    counts['total'] = len(stages)
    started = time.monotonic()
    stopped = False
    log(f'👤 账号 {index} 开始')
    for number, (action, label) in enumerate(stages, 1):
        begin = time.monotonic()
        prefix = f'账号 {index} · 阶段 {number}/{len(stages)} {label}'
        log(f'🔹 {prefix} 开始')
        try:
            if dry or stopped:
                result = 'skipped'
                message = '断网预演' if dry else '当前账号已停止'
            else:
                payload = get(action, account)
                if action == 'signin':
                    if payload.get('success') is not True:
                        raise TaskError('未收到明确签到回执，请在交易猫积分中心核对')
                    message = '签到成功'
                else:
                    message = read_balance(payload)
                result = 'success'
        except TaskError as error:
            result, message = 'failed', str(error)
            stopped = isinstance(error, ServiceStop)
        counts[result] += 1
        icon = {'success': '✅', 'skipped': '⏭️', 'failed': '❌'}[result]
        log(f'{icon} {prefix} {message}，耗时 {time.monotonic() - begin:.2f} 秒')
    log(f'账号 {index} 统计：总任务 {counts["total"]}，成功 {counts["success"]}，'
        f'已完成 {counts["alreadyComplete"]}，跳过 {counts["skipped"]}，失败 {counts["failed"]}，'
        f'耗时 {time.monotonic() - started:.2f} 秒')
    return counts


def notify_selected():
    value = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    if value in TRUE or value in FALSE:
        return value in TRUE
    if value != 'auto':
        raise TaskError('QINGLONG_NOTIFY 需要填写 auto 或有效开关值')
    identities = ('53f140ed0f9a4d21', 'scripts/jiaoyimao.py', 'jiaoyimao.py', Path(__file__).name)
    selectors = re.split(r'[;,\s]+', os.getenv('QINGLONG_NOTIFY_SCRIPTS', '').strip())
    return any(fnmatch.fnmatchcase(name, pattern) for pattern in selectors for name in identities)


def notify(body, enabled, dry):
    if not enabled or dry:
        return 'disabled' if not enabled else 'dry-run'
    folders = (os.getenv('QINGLONG_NOTIFY_DIR'), '/ql/data/scripts', '/ql/scripts')
    for folder in filter(None, folders):
        entry = Path(folder) / 'notify.py'
        if not entry.is_file():
            continue
        code = ('import runpy, sys; '
                'mod = runpy.run_path(sys.argv[1]); '
                'mod["send"](sys.argv[2], sys.argv[3])')
        try:
            result = subprocess.run([sys.executable, '-c', code, str(entry), TITLE, body],
                                    timeout=15, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired):
            return 'failed'
        return 'sent' if result.returncode == 0 else 'failed'
    return 'notifier-unavailable'


def main():
    started_at = datetime.now().astimezone().isoformat(timespec='seconds')
    started = time.monotonic()
    flag = os.getenv('JIAOYIMAO_DRY_RUN', '0').strip().lower()
    dry = flag in TRUE
    mode = 'dry-run' if dry else 'live'
    log(f'🐱 {TITLE} 开始时间 {started_at} | 运行模式 {mode}')
    accounts, enabled, configuration_error = [], False, False
    try:
        enabled = notify_selected()
        if flag not in TRUE | FALSE:
            raise TaskError('JIAOYIMAO_DRY_RUN 开关值无效')
        accounts = read_accounts()
    except TaskError as error:
        log(f'❌ 配置错误：{error}')
        configuration_error = True
    results = [run_account(index, account, dry) for index, account in enumerate(accounts, 1)]
    totals = {key: sum(item[key] for item in results) for key in STEPS}
    failed = sum(bool(item['failed']) for item in results)
    completed = len(results) - failed
    if configuration_error:
        status = 'configuration-error'
    elif failed:
        status = 'partial-failure' if completed else 'failure'
    else:
        status = 'dry-run' if dry else 'success'
    exit_code = int(configuration_error or bool(failed))
    summary = dict(task=TITLE, status=status, mode=mode, dryRun=dry, accounts=len(accounts),
                   success=0 if dry else completed, failed=failed, dryRunPassed=completed if dry else 0,
                   steps=totals, exitCode=exit_code, startedAt=started_at)
    body = (f'账号 {len(accounts)}，成功 {summary["success"]}，失败 {failed}，预演 {summary["dryRunPassed"]}。\n'
            f'任务 {totals["total"]}，成功 {totals["success"]}，已完成 {totals["alreadyComplete"]}，'
            f'跳过 {totals["skipped"]}，失败 {totals["failed"]}。状态 {status}。')
    footer, _ = random_text(dry_run=dry)
    summary['notification'] = notify(f'{body}\n{footer}', enabled, dry)
    summary['finishedAt'] = datetime.now().astimezone().isoformat(timespec='seconds')
    summary['elapsedSeconds'] = round(time.monotonic() - started, 3)
    log(body.replace('\n', ' '))
    log(f'⏱️ 完成时间 {summary["finishedAt"]}，总耗时 {summary["elapsedSeconds"]:.2f} 秒，通知 {summary["notification"]}')
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
