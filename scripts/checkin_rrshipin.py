#!/usr/bin/env python3
# name: 人人视频日常
# cron: 14 10 * * *
# SPDX-License-Identifier: MIT
"""独立维护的人人视频签到及积分查询。接口事实及来源详见脚本文档。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

from datetime import datetime
import fnmatch
from importlib.util import find_spec
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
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

TITLE = '人人视频日常'
ORIGIN = 'https://api.qwdjapp.com'
SESSION_FIELDS = {'clientVersion', 'clientType', 'token', 'aliId', 'st'}
TRUE, FALSE = {'1', 'true', 'yes', 'on'}, {'0', 'false', 'no', 'off'}
COUNTS = ('total', 'success', 'already', 'skipped', 'failed')


class TaskError(Exception):
    pass


class SessionStop(TaskError):
    pass


class BlockRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise SessionStop('人人视频要求跳转，请在官方 App 检查登录')


def log(message):
    print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


def timestamp():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def load_config():
    flag = os.getenv('RRSHIPIN_DRY_RUN', '0').strip().lower()
    if flag not in TRUE | FALSE:
        raise TaskError('RRSHIPIN_DRY_RUN 开关值无效')
    raw_ids = os.getenv('RRSHIPIN_TASK_IDS', '').strip()
    task_ids = list(dict.fromkeys(part.strip() for part in raw_ids.split(','))) if raw_ids else []
    if any(not re.fullmatch(r'[0-9]{1,24}', ident) for ident in task_ids):
        raise TaskError('RRSHIPIN_TASK_IDS 需要以逗号分隔的数字任务编号')
    rows = [row.strip() for row in os.getenv('COOKIE_RRShiPin', '').splitlines() if row.strip()]
    if not rows:
        raise TaskError('请配置本人人人视频的 COOKIE_RRShiPin')
    accounts, seen_tokens = [], set()
    for row in rows:
        parsed = {}
        for item in row.strip(';').split(';'):
            name, sep, value = item.strip().partition('=')
            name, value = name.strip(), value.strip()
            if not sep or name not in SESSION_FIELDS or name in parsed or not re.fullmatch(r'[ -~]+', value):
                parsed.clear()
                break
            parsed[name] = value
        if parsed.keys() != SESSION_FIELDS:
            accounts.append(None)
        elif parsed['token'] not in seen_tokens:
            seen_tokens.add(parsed['token'])
            accounts.append(parsed)
    return accounts, task_ids


def guard(code, message=''):
    if str(code) in {'401', '403', '429'} or re.search(
        r'验证码|安全验证|验证后|验证失败|(?:请求|访问|操作)(?:过于)?频繁|风控|限流|未登录|登录过期|captcha|challenge|rate[ _-]?limit|too many requests',
        message,
        re.I,
    ):
        raise SessionStop('服务要求重新登录、验证或暂缓访问，请到人人视频 App 检查')


class Activity:
    def __init__(self, credentials):
        self.credentials = credentials
        self.connection = build_opener(BlockRedirect())

    def request(self, path, fields=None, query=None):
        address = ORIGIN + path
        if query:
            address += '?' + urlencode(query)
        headers = {'Accept': 'application/json', **self.credentials}
        body = None
        if fields:
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
            body = urlencode(fields).encode('ascii')
        request = Request(address, headers=headers, data=body)
        try:
            with self.connection.open(request, timeout=20) as response:
                guard(response.status)
                if response.status != 200:
                    raise TaskError(f'请求 HTTP {response.status}')
                raw = response.read(1_048_577)
        except HTTPError as error:
            guard(error.code)
            raise TaskError(f'请求 HTTP {error.code}，未获得业务回执') from None
        except (URLError, OSError):
            raise TaskError('连接失败或超时，未获得业务回执') from None
        if len(raw) > 1_048_576:
            raise TaskError('接口响应超过安全上限')
        if raw.lstrip().startswith(b'<'):
            raise SessionStop('接口返回网页，请在人人视频 App 检查登录或验证')
        try:
            response = json.loads(raw)
        except (ValueError, UnicodeDecodeError, RecursionError):
            raise TaskError('未收到可解析的业务回执') from None
        if not isinstance(response, dict):
            raise TaskError('接口业务回执结构无效')
        guard(response.get('code'), str(response.get('message') or response.get('msg') or ''))
        if response.get('code') != '0000':
            raise TaskError('未收到明确成功回执，请在人人视频 App 查询')
        return response

    def account(self):
        response = self.request('/user/personal/information', query={'token':self.credentials['token']})
        data = response.get('data')
        person = data.get('user') if isinstance(data, dict) else None
        name = person.get('nickName') if isinstance(person, dict) else None
        if not isinstance(name, str) or not name.strip():
            raise SessionStop('未确认当前会话所属账号，请在人人视频 App 登录')
        if any(value in name for value in self.credentials.values()) or not re.match(r'[\w\u3400-\u9fff]', name):
            return '已核对本人会话'
        return f'已核对本人会话 {name[0]}***'

    def balance(self):
        response = self.request('/activity/index/integral')
        data = response.get('data')
        return f'积分 {numeric(data, "integral")}'

    def sign(self):
        response = self.request('/activity/sign', {'sectionId':'0'})
        if 'data' in response and response['data'] is None:
            return 'already', '今日签到已完成'
        return 'success', f'签到奖励 {numeric(response.get("data"), "value")}'

    def list_tasks(self):
        response = self.request('/activity/index/list')
        data = response.get('data')
        listing = data.get('dailyTaskDto') if isinstance(data, dict) else None
        if not isinstance(listing, list):
            raise TaskError('当前回应缺少官方任务列表')
        ids = []
        for record in listing:
            ident = record.get('id') if isinstance(record, dict) else None
            if not re.fullmatch(r'[0-9]{1,24}', str(ident)):
                raise TaskError('任务列表包含无法确认的编号')
            ids.append(str(ident))
        if len(set(ids)) != len(ids):
            raise TaskError('任务列表包含重复编号')
        return set(ids)


def numeric(data, key):
    value = data.get(key) if isinstance(data, dict) else None
    if type(value) is int and 0 <= value < 10 ** 30:
        return value
    if type(value) is float and math.isfinite(value) and value >= 0:
        return value
    if isinstance(value, str) and re.fullmatch(r'[0-9]{1,30}(?:\.[0-9]{1,9})?', value):
        return value
    raise TaskError('积分或奖励回执缺少有效数字')


def run_account(index, credentials, requested, dry):
    account_started = time.monotonic()
    counts = dict.fromkeys(COUNTS, 0)
    log(f'👤 账号 {index} 开始')
    stopped = False
    configured = credentials is not None
    client = Activity(credentials) if configured and not dry else None
    listing, activated = set(), set()

    def check_config():
        if not configured:
            raise TaskError('本账号需填写五个完整且不同名的会话请求头')
        return '会话请求头格式有效'

    def check_tasks():
        nonlocal listing
        listing = client.list_tasks()
        return '任务编号 ' + ('、'.join(sorted(listing, key=int)) if listing else '今日无任务')

    def activate(ident):
        if ident not in listing:
            raise TaskError('所选任务缺少当前官方任务列表的确认')
        client.request('/activity/task/status/receive', {'taskId':ident})
        activated.add(ident)
        return '已确认任务激活'

    def collect(ident):
        if ident not in activated:
            return 'skipped', '尚未确认任务激活'
        client.request('/activity/task/status/complete', {'taskId':ident})
        return '奖励领取已确认'

    stages = [
        ('配置', check_config),
        ('验证本人会话', lambda: client.account()),
        ('签到前积分', lambda: client.balance()),
        ('每日签到', lambda: client.sign()),
        ('查询官方任务', check_tasks),
    ]
    for ident in requested:
        stages += [
            (f'激活任务 {ident}', lambda ident=ident: activate(ident)),
            (f'领取任务 {ident} 奖励', lambda ident=ident: collect(ident)),
        ]
    stages.append(('运行后积分', lambda: client.balance()))
    counts['total'] = len(stages)
    for number, (name, act) in enumerate(stages, 1):
        started = time.monotonic()
        label = f'账号 {index} · 阶段 {number}/{len(stages)} {name}'
        log(f'🔹 {label} 开始')
        try:
            if stopped:
                state, detail = 'skipped', '会话验证或限流后停止'
            elif number > 1 and (dry or not configured):
                state, detail = 'skipped', '断网预演' if dry else '账号配置无效'
            else:
                result = act()
                state, detail = result if isinstance(result, tuple) else ('success', result)
        except SessionStop as error:
            state, detail, stopped = 'failed', str(error), True
        except TaskError as error:
            state, detail = 'failed', str(error)
            if number == 2:
                configured = False
        counts[state] += 1
        icon = {'success':'✅','already':'☑️','skipped':'⏭️','failed':'❌'}[state]
        log(f'{icon} {label} {detail}，耗时 {time.monotonic() - started:.2f} 秒')
    log(f'账号 {index} 统计：总任务 {counts["total"]}，成功 {counts["success"]}，已完成 {counts["already"]}，'
        f'跳过 {counts["skipped"]}，失败 {counts["failed"]}，耗时 {time.monotonic() - account_started:.2f} 秒')
    return counts, stopped


def notification(body, dry):
    switch = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    names = ('64eaa3a0cf186a0f','scripts/checkin_rrshipin.py','checkin_rrshipin.py',
             'checkin/checkIn_RRShiPin.py','checkIn_RRShiPin.py','candidate.py',Path(__file__).name)
    patterns = re.split(r'[;,\s]+', os.getenv('QINGLONG_NOTIFY_SCRIPTS', '').strip())
    chosen = switch in TRUE or (switch == 'auto' and any(
        fnmatch.fnmatchcase(name, pattern) for pattern in patterns for name in names
    ))
    if not chosen or dry:
        return '断网预演' if chosen else '未选择或已关闭'
    dirs = [Path(value) for value in (os.getenv('QINGLONG_NOTIFY_DIR'), '/ql/data/scripts', '/ql/scripts') if value]
    py = [folder/'notify.py' for folder in dirs]
    spec = find_spec('notify')
    if spec and spec.origin and Path(spec.origin).is_file():
        py.insert(0, Path(spec.origin))
    script = next((path for path in py if path.is_file()), None)
    if script:
        code = ('from pathlib import Path; import runpy, sys; '
                'p=Path(sys.argv[1]); sys.path.insert(0, str(p.parent)); '
                'runpy.run_path(str(p))["send"](sys.argv[2], sys.argv[3])')
        command = [sys.executable, '-c', code, str(script.resolve()), TITLE, body]
    else:
        script = next((folder/'sendNotify.js' for folder in dirs if (folder/'sendNotify.js').is_file()), None)
        if not script:
            return '通知模块不可用'
        code = ('Promise.resolve().then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3]))'
                '.catch(() => {process.exitCode=1})')
        command = ['node', '-e', code, str(script.resolve()), TITLE, body]
    try:
        result = subprocess.run(command, timeout=45, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return '发送失败'
    return '已发送' if result.returncode == 0 else '发送失败'


def main():
    started_at = timestamp()
    started = time.monotonic()
    dry = os.getenv('RRSHIPIN_DRY_RUN', '0').strip().lower() in TRUE
    log(f'🎬 {TITLE} 开始时间 {started_at}，运行模式 {"断网预演" if dry else "正常执行"}')
    error, accounts, requested = None, [], []
    try:
        accounts, requested = load_config()
    except TaskError as caught:
        error = str(caught)
        log(f'❌ 配置错误：{error}')
    results, stopped, stopped_accounts = [], False, 0
    for index, account in enumerate(accounts, 1):
        if stopped:
            stopped_accounts += 1
            log(f'⏭️ 账号 {index} 因服务要求验证或限流停止')
            continue
        counts, stopped = run_account(index, account, requested, dry)
        results.append(counts)
    totals = {key:sum(item[key] for item in results) for key in COUNTS}
    failed = sum(bool(item['failed']) for item in results)
    completed = len(results) - failed
    status = ('configuration-error' if error else 'partial-failure' if failed and completed else
              'failure' if failed else 'dry-run' if dry else 'success')
    exit_code = int(bool(error or failed))
    account_text = (f'账号总数 {len(accounts)}，成功 {0 if dry else completed}，失败 {failed}，'
                    f'预演 {completed if dry else 0}，跳过 {stopped_accounts}')
    task_text = (f'任务总数 {totals["total"]}，成功 {totals["success"]}，已完成 {totals["already"]}，'
                 f'跳过 {totals["skipped"]}，失败 {totals["failed"]}')
    footer, _ = random_text(dry_run=dry or stopped)
    body = f'状态 {status}\n{account_text}\n{task_text}'
    try:
        delivery = notification(f'{body}\n{footer}', dry)
    except (OSError, ValueError, RuntimeError):
        delivery = '发送失败'
    finished = timestamp()
    elapsed = round(time.monotonic() - started, 3)
    for line in body.splitlines():
        log(line)
    log(f'⏱️ 完成时间 {finished}，总耗时 {elapsed:.2f} 秒，通知 {delivery}')
    summary = dict(task=TITLE, status=status, dryRun=dry, accounts=len(accounts),
        success=0 if dry else completed, failed=failed, configurationError=bool(error), steps=totals,
        dryRunPassed=completed if dry else 0, skippedAccounts=stopped_accounts,
        startedAt=started_at, finishedAt=finished, elapsedSeconds=elapsed, notification=delivery, exitCode=exit_code)
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
