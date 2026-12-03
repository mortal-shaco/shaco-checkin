#!/usr/bin/env python3
# name: 网易云全能打卡
# cron: 53 1 * * *
# SPDX-License-Identifier: MIT
"""网易云音乐个人账号签到与可领取的任务奖励。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import base64
import datetime
from contextlib import redirect_stderr, redirect_stdout
import fnmatch
import hashlib
from http.cookiejar import CookieJar
import importlib.util
import io
import json
import os
from pathlib import Path
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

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

TITLE = '网易云全能打卡'
DISABLED = {'0', 'false', 'no', 'off'}
SECRETS = []


def safe_log_text(text):
    text = str(text)
    for secret in sorted(set(SECRETS), key=len, reverse=True):
        if len(secret) >= 4:
            text = text.replace(secret, '[凭据已隐藏]')
    text = re.sub(r'(?<![0-9])1[0-9]{10}(?![0-9])', '[手机号已隐藏]', text)
    return ''.join(char if char >= ' ' else ' ' for char in text)


def log(text):
    print(f'[{time.strftime("%H:%M:%S")}] {safe_log_text(text)}', flush=True)


class RequestFailure(Exception):
    """A fixed error that may be written to logs."""


class StopAccount(Exception):
    """A service access or verification error requiring a stop for this account."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, status, message, headers, newurl):
        return None


def nested(value, *paths, default=None):
    for path in paths:
        item = value
        for field in path:
            item = item.get(field) if isinstance(item, dict) else None
        if item is not None:
            return item
    return default


def number(value):
    try:
        return int(value)
    except (ValueError, OverflowError, TypeError):
        return 0


def code(response):
    return nested(response, ('code',), ('data', 'code'))


def response_messages(response):
    return [str(message) for record in (response, response.get('data')) if isinstance(record, dict)
            for field in ('msg', 'message', 'error') if (message := record.get(field))]


def good(response):
    negative = r'暂不支持|不支持|未登录|请登录|失效|失败|异常|错误|unsupported|not supported|unauthorized|not logged|invalid|failed|error'
    return code(response) in (0, 200) and not any(re.search(negative, message, re.I) for message in response_messages(response))


def secure_url(value):
    parsed = urllib.parse.urlsplit(value)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or
            parsed.query or parsed.fragment):
        raise ValueError('服务地址必须使用 HTTPS，且不能含凭据、查询或片段')
    return value.rstrip('/')


def http_json(url, fields, timeout=15, as_json=False, headers=None, opener=None):
    if os.getenv('NETEASE_DRY_RUN') == '1':
        raise RequestFailure('断网预演不执行请求')
    if as_json:
        data = json.dumps(fields, ensure_ascii=False).encode('utf-8')
        content_type = 'application/json; charset=utf-8'
    else:
        data = urllib.parse.urlencode(fields).encode('ascii')
        content_type = 'application/x-www-form-urlencoded'
    request = urllib.request.Request(url, data=data, headers={'Content-Type': content_type,
                                     'User-Agent': 'Qinglong-Netease-Maintained/1.0', **(headers or {})}, method='POST')
    connection = opener if opener is not None else urllib.request.build_opener(NoRedirect())
    try:
        with connection.open(request, timeout=timeout) as response:
            payload = response.read(2_097_153)
    except urllib.error.HTTPError as failure:
        with failure:
            status = failure.code
            if status in (401, 403, 412, 429):
                raise StopAccount(f'服务拒绝请求或限流（HTTP {status}）') from None
            raise RequestFailure(f'服务返回 HTTP {status}') from None
    except (OSError, ValueError):
        raise RequestFailure('请求未能完成，请检查网络和站点状态') from None
    if len(payload) > 2_097_152:
        raise RequestFailure('响应超过 2 MiB')
    try:
        document = json.loads(payload)
    except (ValueError, RecursionError):
        raise RequestFailure('响应无法解析为 JSON') from None
    if not isinstance(document, dict):
        raise RequestFailure('响应应为 JSON 对象')
    challenge = r'验证码|人机验证|风控|操作过于频繁|rate limit|captcha'
    if code(document) in (301, 401, 403, 407, 412, 429) or any(
            re.search(challenge, message, re.I) for message in response_messages(document)):
        raise StopAccount('服务要求验证、拒绝访问或限制频率，请在官方客户端确认')
    return document


MODULUS = (
    "00e0b509f6259df8642dbc35662901477df22677ec152b5ff68ace615bb7"
    "b725152b3ab17a876aea8a5aa76d2e417629ec4ee341f56135fccf695280"
    "104e0312ecbda92557c93870114af6c9d05c4f7f0c3685b7a46bee255932"
    "575cce10b424d813cfe4875d3e82047b97ddef52741d546b8e289dc6935b"
    "3ece0462db0a22b8e7"
)


def weapi_encrypt(fields):
    try:
        from Crypto.Cipher import AES
        from Crypto.Util.Padding import pad
    except ImportError:
        raise RequestFailure('官方接口需要在青龙依赖管理安装 pycryptodome') from None
    nonce = b'0CoJUm6Qyw8W8jud'
    iv = b'0102030405060708'
    session_key = base64.b64encode(os.urandom(12))
    payload = json.dumps(fields, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    for key in (nonce, session_key):
        payload = base64.b64encode(AES.new(key, AES.MODE_CBC, iv).encrypt(pad(payload, AES.block_size)))
    reverse_key = int.from_bytes(session_key, 'little')
    rsa_number = pow(reverse_key, 65537, int(MODULUS, 16))
    return {'params': payload.decode('ascii'), 'encSecKey': f'{rsa_number:0256x}'}


def parse_accounts():
    for name in ('NETEASE_COOKIE', 'NETEASE_COOKIES', 'NETEASE_MUSIC_U', 'NETEASE_PHONE_ACCOUNTS', 'WYY_ACCOUNTS'):
        for line in os.getenv(name, '').splitlines():
            line = line.strip()
            if len(line) >= 2 and line[0] == line[-1] and line[0] in ('"', "'"):
                line = line[1:-1].strip()
            if not line or line.startswith('#'):
                continue
            if name in ('NETEASE_PHONE_ACCOUNTS', 'WYY_ACCOUNTS'):
                legacy_dry = os.getenv('WYY_DRY_RUN', '').strip().lower() in {'1', 'true', 'yes', 'on'}
                dry = os.getenv('NETEASE_DRY_RUN', '').strip() == '1' or legacy_dry
                yield 'phone', line, dry, False
            else:
                legacy = name == 'NETEASE_MUSIC_U'
                cookie = 'MUSIC_U=' + line + '; os=pc; appver=2.10.6;' if legacy else line
                yield 'cookie', cookie, os.getenv('NETEASE_DRY_RUN', '0') == '1', legacy


def cookie_fields(cookie):
    return dict((k.strip(), v.strip()) for part in cookie.split(';') if '=' in part
                for k, v in [part.split('=', 1)])


MUSIC_WEB = 'https://music.163.com'
MUSIC_MOBILE = 'https://interface3.music.163.com'
PLAYLISTS = (3778678, 3779629, 19723756, 2884035)
VIP_REQUIRED = '普通账号没有该 VIP 功能'


def dictionary_rows(document):
    pending = [document]
    while pending:
        branch = pending.pop()
        if isinstance(branch, dict):
            yield branch
            pending.extend(reversed(tuple(branch.values())))
        elif isinstance(branch, list):
            pending.extend(reversed(branch))


def verified_list(value, name):
    if not isinstance(value, list):
        raise RequestFailure(f'{name}未返回可核验的列表')
    return [item for item in value if isinstance(item, dict)]


def confirmed_number(result, fields, label):
    value = nested(result, *fields)
    if type(value) is int:
        return value
    if isinstance(value, str) and re.fullmatch(r'-?\d{1,16}', value):
        return int(value)
    raise RequestFailure(label + '未返回有效数值')


def run_claims(label, available, claim):
    if not available:
        return 'alreadyComplete', f'当前无可领取{label}'
    approved = 0
    for index, item in enumerate(available, 1):
        started = time.monotonic()
        try:
            claim(item)
        except RequestFailure as failure:
            log(f'❌ {label} {index}/{len(available)} · {failure} · {time.monotonic() - started:.2f} 秒')
        else:
            approved += 1
            log(f'✅ {label} {index}/{len(available)} · 领取已确认 · {time.monotonic() - started:.2f} 秒')
    message = f'{label}可领取 {len(available)} 项，已确认 {approved} 项'
    return ('success' if approved == len(available) else 'failure'), message


class Account:
    def __init__(self, index, cookie, base):
        self.index, self.cookie, self.base = index, cookie, base
        self.stats = dict(success=0, alreadyComplete=0, skipped=0, failure=0)
        self.stages = []
        self.stop = False
        self.uid = None
        self.vip = False

    def gateway(self, route, **fields):
        return http_json(self.base + route, {'cookie': self.cookie, **fields})

    def official_route(self, route, fields=None, *, mobile=False):
        values = dict(fields or {})
        if route.startswith('/weapi/'):
            values['csrf_token'] = cookie_fields(self.cookie).get('__csrf', '')
            values = weapi_encrypt(values)
        return http_json((MUSIC_MOBILE if mobile else MUSIC_WEB) + route, values, headers={
            'Cookie': self.cookie, 'Referer': MUSIC_WEB + '/', 'Origin': MUSIC_WEB,
            'Accept': 'application/json',
        })

    @staticmethod
    def require(response):
        if not good(response):
            raise RequestFailure('站点未确认业务成功')
        return response

    def step(self, title, action=None, reason='前置验证未通过'):
        index = len(self.stages) + 1
        start = time.monotonic()
        log(f'🔄 账号 {self.index} · 阶段 {index} · {title}')
        if action is not None:
            try:
                status, detail = action()
            except (RequestFailure, StopAccount) as exc:
                self.stop = isinstance(exc, StopAccount)
                status, detail = 'failure', str(exc)
            except Exception as exc:
                status, detail = 'failure', f'处理异常（{type(exc).__name__}）'
        else:
            status, detail = 'skipped', reason
        self.stats[status] += 1
        icon = {'success': '✅', 'alreadyComplete': '☑️', 'skipped': '⏭️', 'failure': '❌'}[status]
        elapsed = round(time.monotonic() - start, 3)
        self.stages.append(dict(name=title, status=status, message=safe_log_text(detail), elapsedSeconds=elapsed))
        log(f'{icon} {title}：{detail} · 耗时 {elapsed:.3f} 秒')
        return status

    def login(self):
        response = self.require(self.gateway('/login/status'))
        data = response.get('data')
        profile = (data.get('profile') if isinstance(data, dict) else None) or response.get('profile')
        if not isinstance(profile, dict) or not profile:
            raise StopAccount('会话失效，请从已登录的官方页面更新 Cookie')
        uid = str(profile.get('userId', ''))
        self.uid = uid if re.fullmatch(r'[1-9]\d{0,19}', uid) else None
        self.vip = number(profile.get('vipType')) > 0
        public_name = next((profile[key][:50] for key in ('nickname', 'username', 'displayName')
                            if isinstance(profile.get(key), str) and profile[key]), '')
        identity = public_name or (f'UID 尾号 {self.uid[-4:]}' if self.uid else '站点未返回身份字段')
        log(f'账号 {self.index} · 官方身份 {identity} · {"VIP 会员" if self.vip else "普通账号"}')
        return 'success', '站点登录状态已确认'

    def sign(self, kind):
        response = (self.official_route('/weapi/point/dailyTask', {'type': kind})
                    if kind == 1 and os.getenv('NETEASE_WEB_SIGN_WEAPI') == '1'
                    else self.gateway('/daily_signin', type=kind))
        if code(response) == -2:
            return 'alreadyComplete', '今日已签到'
        self.require(response)
        points = nested(response, ('point',), ('data', 'point'))
        shown = f' · 本次积分 {points}' if type(points) is int and points >= 0 else ''
        return 'success', '签到完成' + shown

    def yunbei_sign(self):
        result = self.require(self.gateway('/yunbei/sign'))
        points = nested(result, ('point',), ('data', 'point'))
        return 'success', f'云贝签到完成 · 新增 {points}' if type(points) is int and points >= 0 else '云贝签到完成'

    def yunbei_progress(self):
        result = self.require(self.official_route('/weapi/pointmall/user/sign/progress'))
        records = verified_list(nested(result, ('data', 'lotteryConfig')), '云贝连续签到')
        ids = list(dict.fromkeys(str(record['baseLotteryId']) for record in records
                                 if number(record.get('baseLotteryStatus')) == 1 and number(record.get('baseLotteryId')) > 0))

        def receive(lottery_id):
            result = self.require(self.official_route('/weapi/pointmall/user/lottery/get', {'userLotteryId': lottery_id}))
            if result.get('data') is None:
                raise RequestFailure('服务未返回领取详情')

        return run_claims('云贝连签奖励', ids, receive)

    def yunbei_balance(self):
        result = self.require(self.official_route('/weapi/v1/user/info'))
        value = confirmed_number(result, [('userPoint', 'balance'), ('data', 'userPoint', 'balance')], '云贝余额')
        return 'success', f'当前云贝余额 {value}'

    def yunbei_tasks(self):
        result = self.require(self.gateway('/yunbei/tasks/todo'))
        items = {}
        for record in dictionary_rows(result):
            identity = record.get('userTaskId')
            state = next((record[key] for key in ('taskStatus', 'status', 'taskStatusCode') if key in record), None)
            if identity is None or (record.get('needReceive') is not True and str(state).casefold() not in {
                    '1', '2', '20', 'completed', 'done', 'finished'}):
                continue
            args = {'userTaskId': str(identity)}
            if record.get('depositCode') is not None:
                args['depositCode'] = str(record['depositCode'])
            items[str(identity)] = args
        return run_claims('云贝任务奖励', list(items.values()),
                          lambda args: self.require(self.gateway('/yunbei/task/finish', **args)))

    def vip_growth(self):
        if not self.vip:
            return 'skipped', VIP_REQUIRED
        task_state = None
        try:
            task_state = self.require(self.gateway('/vip/tasks'))
        except RequestFailure:
            log('⚠️ VIP 任务查询未确认')
        try:
            result = self.require(self.gateway('/vip/growthpoint/getall'))
        except RequestFailure:
            if task_state is None:
                raise RequestFailure('VIP 任务清单及批量领取均未确认') from None
            ids = {}
            for item in dictionary_rows(task_state):
                values = item.get('unGetIds')
                if isinstance(values, str):
                    values = values.split(',')
                if isinstance(values, list):
                    for key in values:
                        if isinstance(key, (str, int)) and str(key).strip():
                            ids[str(key).strip()] = None
            if not ids:
                return 'alreadyComplete', '站点任务清单无待领取成长值'
            log('⚠️ 批量领取未确认，按明确的待领取任务 ID 调用原备用接口')
            result = self.require(self.gateway('/vip/growthpoint/get', ids=','.join(ids)))
        keys = ('growthPoint', 'score', 'point')
        points = nested(result, *((key,) for key in keys), *(('data', key) for key in keys))
        return 'success', f'成长值领取已确认 · 新增 {points}' if type(points) is int else '成长值领取已确认'

    def vip_sign(self):
        if not self.vip:
            return 'skipped', VIP_REQUIRED
        result = self.require(self.official_route('/weapi/vip-center-bff/task/sign', mobile=True))
        sign = result.get('data')
        if type(sign) is not bool:
            raise RequestFailure('黑胶乐签未返回布尔签到状态')
        verify = self.require(self.official_route('/api/vipnewcenter/app/level/user/checkin/history/detail',
                                                  {'signDayTime': time.time_ns() // 1_000_000, 'type': 1}))
        if code(verify) != 200 or not verify.get('data'):
            raise RequestFailure('站点未能验证今天的黑胶乐签记录')
        return ('success', '黑胶乐签与当日记录已确认') if sign else ('alreadyComplete', '黑胶乐签今日已完成')

    def vip_official_rewards(self):
        if not self.vip:
            return 'skipped', VIP_REQUIRED
        response = self.require(self.official_route('/api/vipnewcenter/app/level/task/reward/getall'))
        if code(response) != 200 or nested(response, ('data', 'result')) is not True:
            raise RequestFailure('官方成长值批量领取缺少明确确认')
        return 'success', '官方批量领取已确认'

    def vip_missions(self):
        if not self.vip:
            return 'skipped', VIP_REQUIRED
        result = self.require(self.official_route('/weapi/middle/vip/mission/user/progress/list', mobile=True))
        missions = verified_list(result.get('data'), 'VIP 成长任务')
        rewards = {}
        for mission in missions:
            progress = mission.get('stageProgressDTOS')
            if not isinstance(progress, list):
                continue
            for row in progress:
                if not isinstance(row, dict) or number(row.get('stageStatus')) != 100:
                    continue
                reward, progress_id = row.get('userRewardId'), row.get('userProgressId')
                if reward and progress_id:
                    rewards[str(reward), str(progress_id)] = {'userRewardId': str(reward), 'userProgressId': str(progress_id)}
        return run_claims('VIP 每日奖励', list(rewards.values()), lambda fields: self.require(self.official_route(
            '/weapi/middle/vip/mission/user/reward/receive', fields, mobile=True)))

    def vip_info(self):
        if not self.vip:
            return 'skipped', VIP_REQUIRED
        result = self.require(self.official_route('/weapi/vipnewcenter/app/level/growhpoint/basic'))
        profile = nested(result, ('data', 'userLevel'), ('data',))
        value = confirmed_number(profile, [('growthPoint',)], 'VIP 成长值')
        level = profile.get('levelName') or profile.get('level') or '未知'
        previous = profile.get('yesterdayPoint')
        return 'success', f'VIP 等级 {level} · 成长值 {value} · 昨日新增 {previous if type(previous) is int else "未知"}'

    def scrobble(self):
        if os.getenv('NETEASE_SCROBBLE') != '1':
            return 'skipped', '未开启模拟播放'
        tracks = {}
        for playlist in PLAYLISTS:
            try:
                result = self.require(self.gateway('/playlist/track/all', id=playlist))
                songs = verified_list(nested(result, ('songs',), ('data', 'songs')), '榜单歌曲')
            except RequestFailure as failure:
                log(f'⚠️ 榜单读取未确认 · {failure}')
                continue
            for track in songs:
                if track.get('id') is not None:
                    tracks[str(track['id'])] = None
            if len(tracks) >= 300:
                break
        if not tracks:
            raise RequestFailure('站点未返回可提交的歌曲')
        selected = random.sample(list(tracks), min(300, len(tracks)))
        sent = 0
        for index, track in enumerate(selected, 1):
            begin = time.monotonic()
            try:
                self.require(self.gateway('/scrobble', id=track, sourceid='al', time=random.randint(60, 250)))
            except RequestFailure:
                status = '❌ 未确认'
            else:
                sent += 1
                status = '✅ 记录已接受'
            log(f'播放记录 {index}/{len(selected)} · {status} · {time.monotonic() - begin:.2f} 秒')
            time.sleep(0.15)
        return ('success' if sent == 300 else 'failure'), f'站点接受 {sent}/300 条记录'

    def level(self):
        result = self.require(self.gateway('/user/level'))
        level = confirmed_number(result, [('data', 'level')], '账号等级')
        plays = nested(result, ('data', 'nowPlayCount'), ('data', 'playCount'))
        return 'success', f'账号等级 Lv.{level} · 站点累计播放 {number(plays) if plays is not None else "未知"} 首'


class PhoneAccount(Account):
    """The former WYY task used the official account login and mobile sign-in only."""

    def __init__(self, index, credentials):
        super().__init__(index, '', '')
        self.phone, _, self.password = credentials.partition('|')
        self.phone = self.phone.strip()
        self.jar = CookieJar()
        self.opener = None

    def configured(self):
        return re.fullmatch(r'1[0-9]{10}', self.phone) and bool(self.password.strip())

    def official(self, route, fields):
        origin = 'https://music.163.com'
        try:
            data = weapi_encrypt(fields)
        except ImportError:
            raise RequestFailure('官方登录模式缺少依赖 pycryptodome') from None
        return http_json(origin + route, data, timeout=10, opener=self.opener, headers={
            'Origin': origin, 'Referer': origin + '/', 'User-Agent': 'Mozilla/5.0',
        })

    def login(self):
        self.opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPCookieProcessor(self.jar))
        result = self.require(self.official('/weapi/login/cellphone', {
            'phone': self.phone, 'countrycode': '86',
            'password': hashlib.md5(self.password.encode('utf-8')).hexdigest(), 'rememberLogin': 'true',
        }))
        uid = number(nested(result, ('profile', 'userId'), ('account', 'id')))
        if uid <= 0:
            raise RequestFailure('登录后未获得可核验的账号身份')
        if not any(cookie.name == 'MUSIC_U' and cookie.value for cookie in self.jar):
            raise RequestFailure('登录回执未建立有效会话')
        self.uid = str(uid)
        log(f'账号 {self.index} 官方身份：UID 尾号 {self.uid[-4:]}')
        return 'success', '登录状态已确认'

    def mobile_sign(self):
        csrf = next((cookie.value for cookie in self.jar if cookie.name == '__csrf'), '')
        result = self.official('/weapi/point/dailyTask', {'type': 0, 'csrf_token': csrf})
        if code(result) == -2:
            return 'alreadyComplete', '今日已签到'
        self.require(result)
        points = result.get('point')
        if type(points) is not int or not 0 <= points <= 100_000:
            raise RequestFailure('签到回执未提供有效经验值')
        return 'success', f'签到成功，经验 +{points}'


def qinglong_sender():
    try:
        from notify import send
    except Exception:
        pass
    else:
        if callable(send):
            yield send
    custom = os.getenv('QINGLONG_NOTIFY_DIR')
    paths = [Path(custom)] if custom else []
    paths.extend([Path('/ql/data/scripts'), Path('/ql/scripts')])
    for directory in paths:
        path = directory / 'notify.py'
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location('qinglong_notify', path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            if callable(getattr(module, 'send', None)):
                yield module.send
        except Exception:
            continue


def send_channel(name, callback):
    try:
        if callback():
            log(f'✅ {name} 已确认送达')
            return True
    except Exception:
        pass
    log(f'⚠️ {name} 未确认送达')
    return False


def notify(summary, dry, footer):
    if os.getenv('QINGLONG_NOTIFY', 'auto').strip().casefold() in DISABLED:
        return '已关闭'
    selection = os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    names = {'6509b5485be83574', 'ac91e814235a5576', 'a8a311f3f5aaa2e6', 'candidate.py',
             'netease_task.py', 'scripts/netease_task.py', '2066e906a13b0cdc', 'task_2066e906.py', 'scripts/task_2066e906.py'}
    if selection is not None and not any(fnmatch.fnmatchcase(name, pattern) for name in names
                                         for pattern in re.split(r'[,;\s]+', selection) if pattern):
        return '未列入通知名单'
    if dry:
        log('⏭️ 通知预演已生成，未发送')
        return '断网预演'
    body = '\n'.join([*summary_lines(summary), footer])
    delivered = False
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        for send in qinglong_sender():
            try:
                send(TITLE, body)
            except Exception:
                continue
            delivered = True
            break
    pushplus, sendkey, bark = (os.getenv(var, '').strip() for var in ('PUSHPLUS_TOKEN', 'SENDKEY', 'BARK_URL'))
    if not delivered and pushplus:
        delivered = send_channel('PushPlus', lambda: http_json('https://www.pushplus.plus/send',
                                 {'token': pushplus, 'title': TITLE, 'content': body}, as_json=True).get('code') == 200)
    if not delivered and sendkey:
        address = 'https://sctapi.ftqq.com/' + urllib.parse.quote(sendkey, safe='') + '.send'
        delivered = send_channel('Server酱', lambda: http_json(address, {'title': TITLE, 'desp': body}).get('code') == 0)
    if bark:
        send_channel('Bark', lambda: http_json(secure_url(bark), {'title': TITLE, 'body': body,
                     'group': '网易云打卡'}, as_json=True).get('code') in (0, 200))
    return '已发送' if delivered else '不可用或失败'


STATUS_LABELS = {'success': '✅ 成功', 'alreadyComplete': '☑️ 已完成',
                 'skipped': '⏭️ 跳过', 'failure': '❌ 失败'}


def count_lines(values):
    return [f'📋 总数 {sum(values.values())}', *(f'{text} {values[key]}' for key, text in STATUS_LABELS.items())]


def summary_lines(summary):
    rows = summary['accountResults']
    lines = ['📊 账号统计', *count_lines(summary['accountStatistics']),
             '📊 任务统计', *count_lines(summary['taskStatistics'])]
    for row in rows:
        lines.append(f'账号 {row["index"]} · {row["mode"]} · {row["elapsedSeconds"]:.3f} 秒')
        lines.extend(f'  {STATUS_LABELS[stage["status"]]} {stage["name"]} · {stage["message"]}' for stage in row['stages'])
    return lines


def main():
    started = time.monotonic()
    started_at = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    accounts = list(parse_accounts())
    if accounts:
        dry = all(row[2] for row in accounts)
    else:
        dry = os.getenv('NETEASE_DRY_RUN', '0') == '1'
    mode = 'dry-run' if dry else 'mixed' if any(row[2] for row in accounts) else 'live'
    labels = {'dry-run': '断网预演', 'mixed': '混合执行（按账号）', 'live': '正式执行'}
    log(f'🎵 {TITLE} · 开始时间 {started_at} · 运行模式 {labels[mode]} · 计划账号 {len(accounts)}')
    SECRETS[:] = [os.getenv(key, '').strip() for key in ('PUSHPLUS_TOKEN', 'SENDKEY', 'BARK_URL')]
    for kind, credential, _, _ in accounts:
        SECRETS.append(credential)
        if kind == 'cookie':
            SECRETS.extend(cookie_fields(credential).values())
        else:
            SECRETS.extend(credential.split('|', 1))
    results, seen_uids, seen_credentials = [], set(), set()
    base = ''
    configuration_error = not accounts
    if not accounts:
        log('❌ 请设置 NETEASE_COOKIE 或 NETEASE_PHONE_ACCOUNTS；兼容旧配置')
    if any(kind == 'cookie' and not preview for kind, _, preview, _ in accounts):
        try:
            base = secure_url(os.getenv('NETEASE_API_BASE', '').strip())
        except ValueError:
            configuration_error = True
            log('❌ Cookie 模式须设置可信的 NETEASE_API_BASE HTTPS 地址')
    account_totals = dict.fromkeys(STATUS_LABELS, 0)
    for index, (kind, credential, preview, legacy) in enumerate(accounts, 1):
        before = time.monotonic()
        profile_label = '手机号签到' if kind == 'phone' else 'Cookie 全能任务'
        log(f'════ 账号 {index}/{len(accounts)} 开始 · {profile_label} · {"断网预演" if preview else "正式"} ════')
        if kind == 'phone':
            account = PhoneAccount(index, credential)
            configured = account.configured()
            signature = (kind, account.phone)
            tasks = [('手机签到', account.mobile_sign)]
        else:
            account = Account(index, credential, base)
            fields = cookie_fields(credential)
            configured = fields.get('MUSIC_U') and (legacy or fields.get('__csrf')) and (preview or base)
            signature = (kind, fields.get('MUSIC_U'))
            tasks = [('手机签到', lambda: account.sign(0)), ('网页签到', lambda: account.sign(1)),
                     ('云贝签到', account.yunbei_sign), ('云贝连签奖励', account.yunbei_progress),
                     ('云贝奖励领取', account.yunbei_tasks), ('云贝余额', account.yunbei_balance),
                     ('黑胶乐签', account.vip_sign), ('VIP 每日奖励', account.vip_missions),
                     ('VIP 成长值', account.vip_growth), ('官方批量领取 VIP 成长值', account.vip_official_rewards),
                     ('VIP 成长值详情', account.vip_info),
                     ('模拟听歌', account.scrobble), ('等级查询', account.level)]
        ready = False
        reason = '前置验证未通过'
        if not configured:
            account.step('凭据检查', lambda: ('failure', '凭据格式或 API 配置不符合要求'))
            account.step('登录状态')
        elif signature in seen_credentials:
            reason = '同一凭据已列出'
            account.step('登录状态', reason=reason)
        elif preview:
            seen_credentials.add(signature)
            reason = 'DRY_RUN_OK：凭据格式通过，未发出网络请求'
            account.step('登录状态', reason=reason)
        else:
            seen_credentials.add(signature)
            def login():
                status, detail = account.login()
                if account.uid and account.uid in seen_uids:
                    return 'skipped', '同一网易云音乐账号已执行'
                if account.uid:
                    seen_uids.add(account.uid)
                return status, detail
            login_state = account.step('登录状态', login)
            ready = login_state == 'success'
            if login_state == 'skipped':
                reason = '同一网易云音乐账号已执行'
        for title, action in tasks:
            account.step(title, action if ready and not account.stop else None,
                         '服务保护已触发' if account.stop else reason)
        outcome = ('failure' if account.stats['failure'] else 'skipped' if not ready else
                   'alreadyComplete' if kind == 'phone' and account.stats['alreadyComplete'] else 'success')
        account_totals[outcome] += 1
        elapsed = round(time.monotonic() - before, 3)
        for line in count_lines(account.stats):
            log(line)
        log(f'════ 账号 {index} 结束 · {STATUS_LABELS[outcome]} · 耗时 {elapsed:.3f} 秒 ════')
        log(f'📊 账号进度 {index}/{len(accounts)} ({100 * index / len(accounts):.1f}%)')
        results.append({'index': index, **account.stats, 'elapsedSeconds': elapsed,
                        'mode': profile_label, 'status': outcome, 'stages': account.stages})
    failed = account_totals['failure']
    exit_code = int(configuration_error or failed > 0)
    status = ('configuration-error' if configuration_error else
              ('partial-failure' if failed < len(accounts) else 'failure') if failed else
              'dry-run' if dry else 'success')
    summary = {'task': TITLE, 'mode': mode, 'status': status, 'startTime': started_at,
               'accounts': len(accounts), 'succeeded': account_totals['success'] + account_totals['alreadyComplete'],
               'failed': failed, 'accountResults': results, 'accountStatistics': account_totals,
               'taskStatistics': {key: sum(row[key] for row in results) for key in STATUS_LABELS},
               'exitCode': exit_code}
    footer, _ = random_text(dry_run=dry or not accounts, timeout=3)
    summary['notification'] = notify(summary, dry, footer)
    summary['elapsedSeconds'] = round(time.monotonic() - started, 3)
    summary['finishTime'] = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    for line in summary_lines(summary):
        log(line)
    log(f'🏁 完成时间 {summary["finishTime"]} · 总耗时 {summary["elapsedSeconds"]:.3f} 秒 · {status} · 通知 {summary["notification"]}')
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
