#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: ArityFlow 独立子站签到
# cron: 9 10 * * *
"""ArityFlow 独立子站签到；Python 3.9+。

来源: yan470777-commits/checkin / arityflow_checkin.py，MIT。
原脚本无版权声明，保留来源署名；本维护版本适用 MIT：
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

AF_ACCOUNTS 每行：HTTPS 子站地址|JSON 对象。用正常登录的 token 或用户名与密码，
并按官方活动说明选填 code。子站开启人机验证、图形验证码或限流时，在该站官网完成；
旧配置中的 cf_token 不读取也不传输。只按首个 | 分隔，账号之间用换行。

兼容原命令行：python candidate.py <子站地址> <用户名> <密码> [签到码]
优先使用环境变量，避免进程参数暴露密码。AF_PROXY 可指定本人可信的 HTTPS
API 转发根地址（将接收凭据）；严格验证 TLS，不再跳过证书校验。
AF_REMOTE 已禁用，避免把整个任务与凭据委托给外部执行器。
依赖 requests。遇图形验证码、安全验证或限流时，请在对应子站官网完成。
原脚本未声明 cron，本版默认每天 09:00，可在青龙调整。
AF_DRY_RUN=1 完全断网，QINGLONG_NOTIFY=0 可关闭通知。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import datetime as dt
import fnmatch
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

TITLE = 'ArityFlow 独立子站签到'
CATALOG = '5acc9f86bbf1003a'
UA = 'ArityFlowCheckin/1.0'
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
TIMEOUT = (10, 30)
MAX_BYTES = 4 * 1024 * 1024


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


class TaskError(Exception):
    pass


class VerificationStop(TaskError):
    pass


def log(message):
    print(f'[{dt.datetime.now():%H:%M:%S}] {message}', flush=True)


def https_url(value):
    try:
        p = urlsplit(value)
        if (p.scheme != 'https' or not p.hostname or p.username or p.password
                or p.query or p.fragment or p.port == 0):
            raise ValueError
    except (ValueError, TypeError):
        raise TaskError('地址必须为不含凭据、查询参数或片段的 HTTPS 地址') from None
    return value.rstrip('/')


def read_accounts():
    raw = os.getenv('AF_ACCOUNTS', '')
    if raw.strip():
        entries = [line.strip() for line in raw.splitlines() if line.strip()]
    elif len(sys.argv) in (4, 5):
        entries = [sys.argv[1] + '|' + json.dumps(dict(
            username=sys.argv[2], password=sys.argv[3],
            code=sys.argv[4] if len(sys.argv) == 5 else ''))]
    else:
        raise TaskError('请配置 AF_ACCOUNTS，每行一个子站地址与账号对象')
    accounts = []
    for line in entries:
        try:
            base, data = line.split('|', 1)
            a = json.loads(data)
            if not isinstance(a, dict):
                raise ValueError
            for field in ('username','password','token'):
                if not isinstance(a.get(field,''),str):
                    raise ValueError
            token = re.sub(r'^Bearer\s+','',a.get('token','').strip(),flags=re.I)
            if token and (not token.isascii() or any(not 33<=ord(char)<=126 for char in token)):
                raise ValueError
            if not token and (not a.get('username','').strip() or not a.get('password','').strip()):
                raise ValueError
            a['token'] = token
            if not isinstance(a.get('code', ''), str):
                raise ValueError
            a.pop('cf_token', None)
            a['base'] = https_url(base.strip())
            accounts.append((a, None))
        except (ValueError, TypeError, TaskError):
            accounts.append((None, '账号配置无效，请检查 HTTPS 地址和账号 JSON 字段'))
    unique = {}
    for index,(account,error) in enumerate(accounts):
        key = (account['base'],account.get('token') or account.get('username')) if account else ('invalid',index)
        unique.setdefault(key,(account,error))
    return list(unique.values())


def request_bytes(method, url, *, token=None, payload=None, proxy=False):
    import requests
    headers = {'User-Agent': UA, 'Accept': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if proxy:
        headers['X-Af-Proxy'] = '1'
    try:
        with requests.request(method, url, headers=headers, json=payload,
                              timeout=TIMEOUT, verify=True, allow_redirects=False,
                              stream=True) as response:
            if response.status_code in {403,412,418,429,503}:
                raise VerificationStop('子站要求验证或限制请求，请在对应官网核对账号')
            chunks = bytearray()
            for chunk in response.iter_content(65536):
                chunks.extend(chunk)
                if len(chunks) > MAX_BYTES:
                    raise TaskError('接口响应超出安全大小限制')
            return response.status_code, bytes(chunks)
    except requests.RequestException:
        raise TaskError('网络请求失败或超时（连接详情已隐藏）') from None


def api(base, path, token=None, payload=None, proxy=False):
    status, raw = request_bytes('POST' if payload is not None else 'GET',
                                base + path, token=token, payload=payload, proxy=proxy)
    try:
        body = json.loads(raw)
    except (ValueError, UnicodeError):
        raise TaskError(f'接口返回非 JSON 数据（HTTP {status}）') from None
    if not isinstance(body, dict):
        raise TaskError('接口数据结构异常')
    message = str(body.get('message') or body.get('detail') or '')
    if re.search(r'captcha|turnstile|验证码|人机验证|风控|请求频繁|限流',message,re.I):
        raise VerificationStop('子站要求验证或限制请求，请在对应官网核对账号')
    return status, body


def status_of(base, token, proxy):
    http, body = api(base, '/api/checkin/status', token, proxy=proxy)
    if http != 200 or body.get('success') is False or type(body.get('checked_today')) is not bool:
        raise TaskError('状态查询失败或缺少明确的 checked_today 状态')
    return body


def identity(user, account):
    if not isinstance(user, dict):
        return
    for key in ('nickname', 'username', 'display_name', 'public_uid', 'uid'):
        value = user.get(key)
        if isinstance(value, (str, int)) and not isinstance(value, bool):
            value = str(value)
            # 只展示官方身份字段；若混入凭据或手机号则抑制。
            secrets = [account.get(k, '') for k in ('password', 'code', 'token')]
            if any(s and s in value for s in secrets) or re.search(r'(?<!\d)1[3-9]\d{9}(?!\d)', value):
                continue
            log('官方账号身份：' + json.dumps(value, ensure_ascii=False))
            return


def check_captcha_policy(base, token, proxy):
    status, raw = request_bytes('GET', base + '/api/captcha', token=token, proxy=proxy)
    if status in (404,410):
        return
    if status == 200:
        try:
            settings = json.loads(raw)
        except (ValueError,UnicodeError):
            settings = None
        if isinstance(settings,dict) and settings.get('enabled') is False:
            return
    raise VerificationStop('子站开启图形验证码或无法确认验证状态，请在对应官网完成签到')


def run_account(a, proxy):
    base = proxy or a['base']
    started = time.monotonic()
    log('阶段 1/3：核对官网会话')
    token = a.get('token')
    if not token:
        http, body = api(base, '/api/auth/login', payload={
            'username': a['username'], 'password': a['password']}, proxy=bool(proxy))
        data = body.get('data') if isinstance(body.get('data'),dict) else {}
        token = body.get('token') or data.get('token')
        if http != 200 or body.get('success') is False or not isinstance(token,str) or not token:
            raise TaskError('登录失败，请在对应官网核对账号')
        identity(body.get('user') or data.get('user'),a)
    log(f'✅ 正常会话准备完成，耗时 {time.monotonic()-started:.2f} 秒')
    started = time.monotonic()
    log('阶段 2/3：查询今日签到状态')
    state = status_of(base, token, bool(proxy))
    log(f'✅ 状态查询完成，耗时 {time.monotonic() - started:.2f} 秒')
    if state['checked_today']:
        log('阶段 3/3：☑️ 今日已签到，跳过提交，耗时 0.00 秒')
        return {'success': True, 'already': True, 'message': '今日已签到',
                'checkin_date': None, 'quota_awarded': None}
    verify = state.get('verify') if isinstance(state.get('verify'), dict) else {}
    if verify.get('enabled'):
        raise VerificationStop('子站要求人机验证，请在对应官网完成签到')
    if state.get('code_enabled') and not a.get('code'):
        raise TaskError('子站要求签到码，请从官方活动说明获取 code')
    started = time.monotonic()
    log('阶段 3/3：核对签到条件并提交一次')
    check_captcha_policy(base,token,bool(proxy))
    try:
        http, result = api(base,'/api/checkin',token,payload={
            'code':a.get('code',''), 'captcha_id':'', 'captcha_answer':'', 'cf_token':''},
            proxy=bool(proxy))
        if http in {401,422}:
            raise VerificationStop('子站要求重新核对登录或验证状态，请在官网查找签到结果')
    except VerificationStop:
        raise
    except TaskError:
        result = {}
    try:
        confirmed = status_of(base,token,bool(proxy))['checked_today']
    except VerificationStop:
        raise
    except TaskError:
        raise TaskError('提交后无法核实结果，请在官网核对签到') from None
    if not confirmed:
        raise TaskError('提交后未核验到今日签到状态，请在官网核对')
    data = result.get('data') if isinstance(result.get('data'),dict) else result
    reward = next((data[k] for k in ('reward','quota_awarded','amount','silver','credits')
                   if data.get(k) is not None),None)
    try:
        reward = int(float(reward)) if reward is not None else None
    except (ValueError,TypeError,OverflowError):
        reward = None
    date = data.get('date') or data.get('checkin_date')
    if not isinstance(date,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',date):
        date = None
    if reward is not None:
        log(f'签到奖励：{reward}')
    if date:
        log(f'签到日期：{date}')
    log(f'✅ 复查确认今日已签到，耗时 {time.monotonic()-started:.2f} 秒')
    return {'success':True,'already':False,'message':'复查确认签到成功',
            'checkin_date':date,'quota_awarded':reward}


def notify(summary, dry, *, _ql_footer=""):
    switch = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    if switch in FALSE:
        return '已关闭'
    if switch not in TRUE and switch != 'auto':
        return '通知开关无效，未发送'
    if switch == 'auto':
        selectors = re.split(r'[,;\s]+', os.getenv('QINGLONG_NOTIFY_SCRIPTS', '').strip())
        names = [CATALOG, 'arityflow_checkin.py', 'candidate.py', Path(__file__).name]
        path = Path(__file__).as_posix()
        if '/scripts/' in path:
            names.append(path.split('/scripts/', 1)[1])
        if not any(s and any(fnmatch.fnmatchcase(n, s) for n in names) for s in selectors):
            return '未在通知名单中'
    body = ((f"模式：{'断网预演' if dry else '正式'}；状态：{summary['status']}；"
            f"账号总数：{summary['accounts']}；成功：{summary['success']}；"
            f"失败：{summary['failure']}；跳过：{summary['skipped']}" + ("\n" + _ql_footer if _ql_footer else "")))
    # 青龙通知为可选集成，不承担业务 HTTP；子进程限时且不输出通知库原始日志。
    worker = r'''
import importlib.util, os, socket, sys
if sys.argv[1] == '1':
    def denied(*a, **kw):
        raise OSError('dry-run: network disabled')
    socket.socket = denied
    socket.create_connection = denied
    socket.getaddrinfo = denied
paths = []
if os.getenv('QINGLONG_NOTIFY_DIR'):
    paths.append(os.path.join(os.environ['QINGLONG_NOTIFY_DIR'], 'notify.py'))
paths += ['/ql/data/scripts/notify.py', '/ql/scripts/notify.py']
try:
    import notify
except ImportError:
    notify = None
    for path in paths:
        if os.path.isfile(path):
            sys.path.insert(0, os.path.dirname(path))
            spec = importlib.util.spec_from_file_location('notify', path)
            notify = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(notify)
            break
if notify is None or not callable(getattr(notify, 'send', None)):
    sys.exit(3)
notify.send(sys.argv[2], sys.argv[3])
'''
    try:
        result = subprocess.run([sys.executable, '-c', worker, '1' if dry else '0', TITLE, body],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                timeout=20, check=False)
        if dry:
            return '已执行断网通知尝试，未发送网络请求'
        return '通知调用完成' if result.returncode == 0 else '通知不可用或调用失败'
    except Exception:
        return '通知不可用或超时'


def main():
    started = time.monotonic()
    dry = os.getenv('AF_DRY_RUN', '').strip().lower() in TRUE
    log(f'========== {TITLE} ==========')
    log(f'🕒 开始时间：{dt.datetime.now():%Y-%m-%d %H:%M:%S}；模式：' + ('断网预演' if dry else '正式'))
    stats = dict(accounts=0, success=0, failure=0, already=0, skipped=0)
    config_error = False
    stopped_sites = set()
    task_count = 0
    try:
        accounts = read_accounts()
        stats['accounts'] = len(accounts)
        log(f'账号数：{len(accounts)}')
        if os.getenv('AF_REMOTE', '').strip():
            raise TaskError('AF_REMOTE 不受支持，请清除此变量并使用直接 HTTP 签到')
        proxy = https_url(os.environ['AF_PROXY'].strip()) if os.getenv('AF_PROXY', '').strip() else ''
        for index, (a, error) in enumerate(accounts, 1):
            task_count += 1
            before = time.monotonic()
            log(f'账号 {index}/{len(accounts)} 开始')
            result = 'failure'
            already = False
            try:
                if error:
                    config_error = True
                    raise TaskError(error)
                if dry:
                    log('阶段 1/3：✅ 参数检查通过，耗时 0.00 秒')
                    log('阶段 2/3：⏭️ 跳过登录与状态查询，耗时 0.00 秒')
                    log('阶段 3/3：⏭️ 断网跳过条件查询及签到，耗时 0.00 秒')
                    result = 'skipped'
                elif (proxy or a['base']) in stopped_sites:
                    result = 'skipped'
                    log('⏭️ 子站要求验证或限制请求，跳过该站后续账号，耗时 0.00 秒')
                else:
                    account_result = run_account(a, proxy)
                    already = account_result['already']
                    print(account_result)
                    result = 'success'
            except VerificationStop as exc:
                stopped_sites.add(proxy or a['base'])
                log(f'🛑 {exc}')
            except TaskError as exc:
                log(f'❌ {exc}')
            except Exception:
                log('❌ 运行失败，请检查依赖或接口兼容性（异常详情已隐藏）')
            stats[result] += 1
            stats['already'] += int(already)
            log(f'账号 {index} 统计：总任务 1；成功 {int(result == "success" and not already)}；'
                f'已完成 {int(already)}；跳过 {int(result == "skipped")}；'
                f'失败 {int(result == "failure")}；耗时 {time.monotonic() - before:.2f} 秒')
    except TaskError as exc:
        config_error = True
        stats['failure'] = max(stats['failure'], stats['accounts'], 1)
        log(f'❌ 配置错误：{exc}')
    status = ('configuration-error' if config_error else
              'partial-failure' if stats['failure'] and stats['success'] else
              'failure' if stats['failure'] else 'dry-run' if dry else 'success')
    new_success = stats['success'] - stats['already']
    account_stats = dict(total=stats['accounts'], success=new_success, alreadyComplete=stats['already'],
                         skipped=0 if dry else stats['skipped'], dryRunPassed=stats['skipped'] if dry else 0,
                         failed=min(stats['accounts'], stats['failure']))
    task_stats = dict(total=task_count, success=new_success, alreadyComplete=stats['already'],
                      skipped=stats['skipped'], failed=task_count - stats['success'] - stats['skipped'])
    summary = dict(stats, status=status, dryRun=dry, mode='dry-run' if dry else 'live',
                   accountStatistics=account_stats, taskStatistics=task_stats)
    _ql_run_footer, _ = random_text(dry_run=dry or bool(stopped_sites) or config_error, timeout=3.0)
    notification = notify(summary, dry, _ql_footer=_ql_run_footer)
    log('----------------------------------------')
    log(f'账号统计：总数 {account_stats["total"]}；成功 {account_stats["success"]}；'
        f'已完成 {account_stats["alreadyComplete"]}；跳过 {account_stats["skipped"]}；'
        f'预演通过 {account_stats["dryRunPassed"]}；失败 {account_stats["failed"]}')
    log(f'任务统计：总数 {task_stats["total"]}；成功 {task_stats["success"]}；'
        f'已完成 {task_stats["alreadyComplete"]}；跳过 {task_stats["skipped"]}；失败 {task_stats["failed"]}')
    log(f'通知状态：{notification}')
    log(f'完成时间：{dt.datetime.now():%Y-%m-%d %H:%M:%S}；总耗时 {time.monotonic() - started:.2f} 秒；最终状态：{status}')
    # 保留上游命令行结果字典字段，另附唯一的结构化汇总。
    print(dict(success=not stats['failure'] and not dry, message='断网预演完成' if dry else status,
               checkin_date=None, quota_awarded=None))
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return 2 if config_error else 1 if stats['failure'] else 0


if __name__ == '__main__':
    sys.exit(main())
