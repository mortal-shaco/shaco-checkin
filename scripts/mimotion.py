#!/usr/bin/env python3
# name: 小米运动账号验证与步数上传
# cron: 46 0 * * *
# 上游：Sitoi/dailycheckin dailycheckin/mimotion/main.py，MIT。
# 上游未声明 cron；此处建议每天 20:00，默认只验证登录。
# MIT License
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""独立维护版本；无需 dailycheckin 或 config.json。
MIMOTION_ACCOUNTS：每个非空行一个 手机号或邮箱|密码，仅在第一个 | 分割。
也可每行使用 JSON 对象，保留 phone/password/min_step/max_step 字段。
手机号或邮箱及密码在 Zepp Life 中注册、绑定或设置；不是小米账号密码。
MIMOTION_ACTION=login（默认）只验证登录；upload 显式允许修改当天步数。
上传账号必须使用 JSON 行并包含 data_json（本人的当天运动数据数组或其
JSON 字符串）、last_deviceid（本人的设备标识）。从本人 Zepp Life 同步请求的
表单中取得这些字段，URL 编码的 data_json 须先解码；不要分享抓包或凭据。
不提供、不合成固定心率/睡眠/设备数据；保留本人提供的其它字段。
min_step/max_step 默认 10000/19999，均可逐账号覆盖；必须保证其为本人
授权的数据修改范围。只有 summary.stp.ttl 被替换，不伪称真实运动结果。
MIMOTION_DRY_RUN=1 全程断网；QINGLONG_NOTIFY=0 关闭通知。
兼容 MIMOTION 环境变量的原始账号对象数组，不读取私有配置文件。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import contextlib
import datetime
from fnmatch import fnmatchcase
import importlib.util
import io
import json
import os
from pathlib import Path
import random
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

TITLE = '小米运动账号验证与步数上传'
FALSE_VALUES = {'0', 'false', 'no', 'off'}
HEADERS = {'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
           'User-Agent': 'MiFit/6.12.0 (MCE16; Android 16; Density/1.5)',
           'app_name': 'com.xiaomi.hm.health'}
TIMEOUT = 15
MAX_BYTES = 1048576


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


def log(message):
    print(f'[{time.strftime("%H:%M:%S")}] {message}', flush=True)


def stamp():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def enabled(name, default='0'):
    return os.environ.get(name, default).strip().lower() not in FALSE_VALUES | {''}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 不把凭据转发给重定向目标。
        return None


def request_json(url, fields=None, headers=None, *, auth_callback=False):
    if enabled('MIMOTION_DRY_RUN'):
        raise TaskError('预演禁止网络请求')
    data = None if fields is None else urllib.parse.urlencode(fields).encode('utf-8')
    request = urllib.request.Request(url, data=data, headers=headers or HEADERS)
    opener = urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            if response.status != 200:
                raise TaskError('HTTP 状态异常')
            raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise TaskError('接口响应过大')
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise TaskError('接口响应结构异常')
        return result
    except urllib.error.HTTPError as exc:
        if auth_callback and exc.code in (301, 302, 303, 307, 308):
            destination = exc.headers.get('Location', '')
            exc.close()
            parsed = urllib.parse.urlsplit(destination)
            if (parsed.scheme == 'https' and parsed.netloc == 's3-us-west-2.amazonaws.com'
                    and parsed.path == '/hm-registration/successsignin.html'):
                arguments = urllib.parse.parse_qs(parsed.query)
                arguments.update(urllib.parse.parse_qs(parsed.fragment))
                if access := arguments.get('access', [''])[0]:
                    return {'access': access}
            raise TaskError('旧登录回执缺少可信的访问凭据') from None
        exc.close()
        if exc.code == 429:
            raise TaskError('请求限流，请稍后重试') from None
        raise TaskError(f'HTTP 请求失败（状态 {exc.code}）') from None
    except (urllib.error.URLError, OSError, ValueError):
        raise TaskError('网络、超时或响应解析失败') from None


def ensure_no_error(result):
    for key in ('code', 'error_code', 'result'):
        if key in result and result[key] not in (0, '0', 'ok', 'success'):
            raise TaskError('接口返回业务失败')
    if result.get('error'):
        raise TaskError('接口返回业务错误')


def identity(result, secrets):
    # 仅展示明确的官方非敏感身份字段，不打印整个响应。
    for obj in (result, result.get('user_info'), result.get('token_info')):
        if not isinstance(obj, dict):
            continue
        for key in ('nickname', 'username', 'display_name', 'user_id'):
            value = obj.get(key)
            if isinstance(value, (str, int)) and str(value):
                text = str(value)
                if any(secret and secret in text for secret in secrets):
                    continue
                if re.search(r'(?:\+?86)?1\d{10}', text):
                    continue
                log(f'官方账号身份 {key}: {json.dumps(text, ensure_ascii=False)}')


def login(account):
    phone = account['phone']
    mobile = phone.removeprefix('+86')
    is_mobile = re.fullmatch(r'1\d{10}', mobile) is not None
    user = '+86' + mobile if is_mobile else phone
    third = 'huami_phone' if is_mobile else 'huami'
    first = request_json('https://api-user.zepp.com/registrations/' +
                         urllib.parse.quote(user, safe='') + '/tokens', {
        'client_id': 'HuaMi', 'country_code': 'CN', 'json_response': 'true',
        'name': user, 'password': account['password'],
        'redirect_uri': 'https://s3-us-west-2.amazonaws.com/hm-registration/successsignin.html',
        'state': 'REDIRECTION', 'token': 'access'})
    ensure_no_error(first)
    access = first.get('access')
    if not isinstance(access, str) or not access:
        raise TaskError('登录未返回有效授权凭据')
    second = request_json('https://account.zepp.com/v2/client/login', {
        'app_name': 'com.xiaomi.hm.health', 'country_code': 'CN', 'code': access,
        'device_id': str(uuid.uuid4()), 'device_model': 'android_phone',
        'app_version': '6.12.0', 'grant_type': 'access_token',
        'allow_registration': 'false',
        'dn': 'account.zepp.com,api-user.zepp.com,api-mifit.zepp.com,api-watch.zepp.com,app-analytics.zepp.com,api-analytics.huami.com,auth.zepp.com',
        'source': 'com.xiaomi.hm.health', 'third_name': third})
    ensure_no_error(second)
    token = second.get('token_info')
    if not isinstance(token, dict) or any(not token.get(k) for k in
                                          ('login_token', 'user_id', 'app_token')):
        raise TaskError('登录未返回完整账号凭据')
    if not isinstance(token['app_token'], str):
        raise TaskError('登录凭据类型异常')
    identity(second, [phone, account['password'], access,
                      str(token['login_token']), token['app_token']])
    return token


def login_huami(account):
    """Translate a legacy HuaMi mobile login into the maintained session shape."""
    mobile = account['phone'].removeprefix('+86')
    agent = {'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
             'User-Agent': 'MiFit/4.6.0 (iPhone; iOS 14.0.1; Scale/2.00)'}
    callback = 'https://s3-us-west-2.amazonaws.com/hm-registration/successsignin.html'
    result = request_json(f'https://api-user.huami.com/registrations/+86{mobile}/tokens',
                          {'client_id': 'HuaMi', 'password': account['password'], 'redirect_uri': callback, 'token': 'access'},
                          headers=agent, auth_callback=True)
    ensure_no_error(result)
    access = result.get('access')
    if not isinstance(access, str) or not access:
        raise TaskError('旧登录回执缺少访问凭据')
    device = account.get('device_id') or str(uuid.uuid4()).upper()
    package = 'com.xiaomi.hm.health'
    session = request_json('https://account.huami.com/v2/client/login', {
        'app_name': package, 'app_version': '5.0.2', 'code': access, 'country_code': 'CN', 'device_id': device,
        'device_model': 'phone', 'grant_type': 'access_token', 'third_name': 'huami_phone',
    }, headers=agent)
    ensure_no_error(session)
    token_info = session.get('token_info')
    if not isinstance(token_info, dict) or not token_info.get('user_id') or not isinstance(token_info.get('login_token'), str) or not token_info['login_token']:
        raise TaskError('旧登录未获有效用户编号和登录令牌')
    login_token = token_info['login_token']
    target = 'https://account-cn.huami.com/v1/client/app_tokens?' + urllib.parse.urlencode({
        'app_name': package, 'dn': 'api-user.huami.com,api-mifit.huami.com,app-analytics.huami.com', 'login_token': login_token,
    })
    response = request_json(target, headers={'User-Agent': 'Dalvik/2.1.0 (Linux; U; Android 9; MI 6 MIUI/20.6.18)'})
    ensure_no_error(response)
    app = response.get('token_info')
    if not isinstance(app, dict) or not isinstance(app.get('app_token'), str) or not app['app_token']:
        raise TaskError('旧登录未获有效应用令牌')
    identity(session, [mobile, account['password'], access, login_token, app['app_token']])
    return {'user_id': token_info['user_id'], 'app_token': app['app_token'], 'provider': 'huami'}


def get_time():
    try:
        value = request_json('https://acs.m.taobao.com/gw/mtop.common.getTimestamp/')['data']['t']
        if not str(value).isdigit():
            raise ValueError()
        log('时间服务获取成功')
        return str(value)
    except (TaskError, KeyError, TypeError, ValueError):
        log('⚠️ 时间服务不可用，使用本地毫秒时间')
        return str(int(time.time() * 1000))


def parse_account(raw):
    if isinstance(raw, dict):
        account = dict(raw)
    elif isinstance(raw, str) and raw.lstrip().startswith('{'):
        try:
            account = json.loads(raw)
        except ValueError:
            raise TaskError('账号 JSON 格式错误') from None
    elif isinstance(raw, str) and '|' in raw:
        phone, password = raw.split('|', 1)
        account = {'phone': phone.strip(), 'password': password}
    else:
        raise TaskError('账号应为手机号或邮箱|密码，或单行 JSON 对象')
    if not isinstance(account, dict) or any(not isinstance(account.get(k), str)
                                          or not account[k].strip()
                                          for k in ('phone', 'password')):
        raise TaskError('缺少有效 phone/password 凭据')
    provider = account.get('provider') or os.getenv('MIMOTION_PROVIDER') or ('huami' if 'band_data' in account else 'zepp')
    if provider not in ('zepp', 'huami'):
        raise TaskError('provider 或 MIMOTION_PROVIDER 只能设置 zepp 或 huami')
    if provider == 'huami' and not re.fullmatch(r'(?:\+86)?1\d{10}', account['phone']):
        raise TaskError('旧 Huami 入口使用中国大陆手机号，请核对账号格式')
    if account.get('device_id') is not None and not isinstance(account['device_id'], str):
        raise TaskError('device_id 须为字符串')
    account['provider'] = provider
    return account


def prepare_upload(account):
    try:
        low = int(account.get('min_step', os.environ.get('MIMOTION_MIN_STEP', '10000')))
        high = int(account.get('max_step', os.environ.get('MIMOTION_MAX_STEP', '19999')))
        if not 0 <= low <= high <= 100000:
            raise ValueError()
    except (ValueError, TypeError, OverflowError):
        raise TaskError('步数范围无效，应满足 0≤最小值≤最大值≤100000') from None
    device = account.get('last_deviceid')
    legacy = account['provider'] == 'huami'
    payload = account.get('data_json') if account.get('data_json') is not None else account.get('band_data')
    if not isinstance(device, str) or not device.strip():
        raise TaskError('上传须提供本人 last_deviceid，禁止使用上游固定设备标识')
    try:
        if isinstance(payload, str):
            payload = json.loads(payload)
        # 复制输入；仅允许一个当天记录，防止把其它日期一并上传。
        payload = json.loads(json.dumps(payload))
        if not isinstance(payload, list) or len(payload) != 1:
            raise ValueError()
        record = payload[0]
        if record['date'] != time.strftime('%Y-%m-%d'):
            raise ValueError()
        if not legacy and (not isinstance(record.get('data'), list) or not record['data']):
            raise ValueError()
        summary = record['summary']
        was_string = isinstance(summary, str)
        if was_string:
            summary = json.loads(summary)
        if type(summary['stp']['ttl']) not in ((int, float) if legacy else (int,)):
            raise ValueError()
        step = random.randint(low, high)
        summary['stp']['ttl'] = step
        record['summary'] = json.dumps(summary, separators=(',', ':')) if was_string else summary
        encoded = json.dumps(payload, separators=(',', ':'))
        if len(encoded.encode('utf-8')) > MAX_BYTES:
            raise ValueError()
    except (ValueError, KeyError, TypeError):
        raise TaskError('data_json 须为本人当天的一条完整运动记录，含 data 和 summary.stp.ttl') from None
    sync_time = account.get('last_sync_data_time', '0') if legacy else '1628256960'
    if type(sync_time) not in (str, int) or not re.fullmatch(r'[0-9]{1,20}', str(sync_time)):
        raise TaskError('last_sync_data_time 须为非负整数')
    return encoded, device, step, sync_time


def upload(token, prepared):
    payload, device, step, sync_time = prepared
    legacy = token.get('provider') == 'huami'
    timestamp = str(time.time_ns() // 1_000_000) if legacy else get_time()
    result = request_json('https://api-mifit-cn.huami.com/v1/data/band_data.json?&t=' + timestamp, {
        'userid': token['user_id'], 'last_sync_data_time': sync_time,
        'device_type': '0', 'last_deviceid': device, 'data_json': payload},
        {'apptoken': token['app_token'], 'Content-Type': 'application/x-www-form-urlencoded'})
    # HTTP 成功不代表业务成功；绝不直接打印接口 message。
    actual = result.get('code')
    if legacy:
        confirmed = result.get('message') == 'ok' and ('code' not in result or type(actual) in (int, str) and str(actual) == '0')
    else:
        confirmed = result.get('message') == 'success' and type(actual) in (int, str) and str(actual) == '0'
    if not confirmed:
        raise TaskError('运动上传未获该登录入口的明确业务回执，请到应用内核对')
    log(f'✅ 服务端确认上传成功，提交步数 {step}（不代表真实运动核验）')


def notify_worker(dry):
    if dry:
        def deny(*args, **kwargs):
            raise OSError('dry-run network disabled')
        socket.socket = deny
        socket.create_connection = deny
        socket.getaddrinfo = deny
    # 通知库输出完全捕获，防止推送配置或请求响应泄漏。
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        try:
            try:
                import notify
            except ImportError:
                paths = []
                if os.environ.get('QINGLONG_NOTIFY_DIR'):
                    paths.append(Path(os.environ['QINGLONG_NOTIFY_DIR']) / 'notify.py')
                paths += [Path('/ql/data/scripts/notify.py'), Path('/ql/scripts/notify.py')]
                path = next((p for p in paths if p.is_file()), None)
                if path is None:
                    return 3
                spec = importlib.util.spec_from_file_location('notify', path)
                notify = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(notify)
            notify.send(TITLE, sys.stdin.read())
            return 0
        except Exception:
            return 4


def send_notification(body, dry):
    if not enabled('QINGLONG_NOTIFY', '1'):
        return '已关闭'
    if os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower() in ('auto', '') and 'QINGLONG_NOTIFY_SCRIPTS' in os.environ:
        selectors = re.split(r'[,;\s]+', os.environ['QINGLONG_NOTIFY_SCRIPTS'])
        names = ('4b7d4969e07369fa', '04e92730d2cbeb73', TITLE, 'mimotion.py', 'ck_mimotion.py',
                 'scripts/mimotion.py', 'scripts/ck_mimotion.py')
        if not any(fnmatchcase(name, item) for name in names for item in selectors if item):
            return '未选中'
    if dry:
        return '断网预演'
    child_env = {k: v for k, v in os.environ.items() if k != 'MIMOTION' and not k.startswith('MIMOTION_')}
    try:
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()),
                                 '--notify-worker', 'live'],
                                input=body, text=True, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=20, env=child_env)
        if result.returncode == 0:
            return '已调用通知模块'
        if result.returncode == 3:
            return '通知模块不可用，已保留业务退出码'
        return '通知发送失败，已保留业务退出码'
    except (OSError, subprocess.TimeoutExpired):
        return '通知不可用或超时，已保留业务退出码'


def main():
    started, start_text = time.monotonic(), stamp()
    dry = enabled('MIMOTION_DRY_RUN')
    action = os.environ.get('MIMOTION_ACTION', 'login').strip().lower()
    log(f'========== {TITLE} ==========')
    log(f'开始时间：{start_text}；模式：{"断网预演" if dry else "正式"}；动作：{action if action in ("login", "upload") else "无效"}')
    results, errors, rows = [], [], []
    raw = os.environ.get('MIMOTION_ACCOUNTS', '')
    if raw.strip():
        rows = [line for line in raw.splitlines() if line.strip()]
    elif os.environ.get('MIMOTION', '').strip():
        try:
            rows = json.loads(os.environ['MIMOTION'])
            if not isinstance(rows, list):
                raise ValueError()
        except ValueError:
            rows = []
            errors.append('兼容 MIMOTION 必须为账号对象数组')
    if not rows:
        errors.append('未配置账号：请设置 MIMOTION_ACCOUNTS')
    if action not in ('login', 'upload'):
        errors.append('MIMOTION_ACTION 仅支持 login 或 upload')
    log(f'账号总数：{len(rows)}')
    for error in errors:
        log(f'❌ 配置错误：{error}')
    seen = set()
    for index, row in enumerate(rows, 1):
        begin = time.monotonic()
        stages = []
        names = ['参数检查', '登录验证'] + (['运动上传'] if action == 'upload' else [])
        log(f'----- 账号 {index} -----')
        account, token, prepared = None, None, None
        failed = False
        duplicate = False
        for number, name in enumerate(names, 1):
            stage_start = time.monotonic()
            status = 'skipped'
            if failed or errors or duplicate:
                reason = '该账号已配置' if duplicate else '前置条件失败'
                log(f'阶段 {number}/{len(names)} {name}：⏭️ {reason}，跳过；耗时 0.00秒')
            else:
                log(f'阶段 {number}/{len(names)} {name}：开始')
                try:
                    if number == 1:
                        account = parse_account(row)
                        login_key = account['phone'].strip().casefold().removeprefix('+86')
                        if login_key in seen:
                            duplicate = True
                            log('⏭️ 同一个账号本轮只处理一次')
                            stages.append('skipped')
                            continue
                        if action == 'upload':
                            prepared = prepare_upload(account)
                        seen.add(login_key)
                    elif dry:
                        log('断网预演：仅验证执行计划，不调用业务接口')
                    elif name == '登录验证':
                        token = login_huami(account) if account['provider'] == 'huami' else login(account)
                    else:
                        upload(token, prepared)
                    status = 'success'
                    log(f'阶段 {number} {name}：✅ {"预演检查通过" if dry else "成功"}；耗时 {time.monotonic()-stage_start:.2f}秒')
                except TaskError as exc:
                    failed, status = True, 'failure'
                    log(f'阶段 {number} {name}：❌ {exc}；耗时 {time.monotonic()-stage_start:.2f}秒')
                except Exception:
                    failed, status = True, 'failure'
                    log(f'阶段 {number} {name}：❌ 未预期的处理错误（详情已脱敏）；耗时 {time.monotonic()-stage_start:.2f}秒')
            stages.append(status)
        counts = {key: stages.count(key) for key in ('success', 'failure', 'skipped')}
        result = {'account': index, 'status': 'failure' if failed or errors else 'skipped' if duplicate else 'success',
                  'tasks': len(stages), **counts, 'alreadyComplete': 0,
                  'durationSeconds': round(time.monotonic()-begin, 3)}
        results.append(result)
        log(f'账号 {index} 统计：总任务 {len(stages)}，成功 {counts["success"]}，已完成 0，跳过 {counts["skipped"]}，失败 {counts["failure"]}，耗时 {result["durationSeconds"]}秒')
        log(f'📊 账号进度 {index}/{len(rows)} ({index / len(rows):.1%})')
    success = sum(item['status'] == 'success' for item in results)
    failure = sum(item['status'] == 'failure' for item in results)
    skipped = len(results) - success - failure
    code = 1 if errors or failure else 0
    status = 'configuration-error' if errors else ('partial-failure' if failure and success else 'failure' if failure else 'dry-run' if dry else 'success')
    body = f'状态：{status}；账号总数 {len(rows)}；成功 {success}；失败 {failure}；重复跳过 {skipped}；配置错误 {len(errors)}。'
    if dry:
        body += '断网预演通过不代表业务成功。'
    _ql_run_footer, _ = random_text(dry_run=dry or bool(errors), timeout=3.0)
    notification = send_notification((body + "\n" + _ql_run_footer), dry)
    finish = stamp()
    log('----------------------------------------')
    log(body)
    totals = {key: sum(item[key] for item in results) for key in ('tasks', 'success', 'failure', 'skipped', 'alreadyComplete')}
    log(f'子任务统计：总数 {totals["tasks"]}，成功 {totals["success"]}，已完成 0，跳过 {totals["skipped"]}，失败 {totals["failure"]}')
    log(f'通知状态：{notification}')
    log(f'完成时间：{finish}；总耗时 {time.monotonic()-started:.2f}秒；最终状态：{status}')
    summary = {'task': TITLE, 'mode': 'dry-run' if dry else 'live', 'status': status,
               'accounts': len(rows), 'success': success, 'failure': failure, 'duplicatesSkipped': skipped,
               'configurationErrors': len(errors), 'accountResults': results,
               'taskStatistics': totals, 'startTime': start_text, 'finishTime': finish,
               'notification': notification, 'exitCode': code}
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return code


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--notify-worker':
        sys.exit(notify_worker(sys.argv[2] == 'dry'))
    sys.exit(main())
