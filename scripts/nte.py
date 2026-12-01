#!/usr/bin/env python3
# name: 塔吉多（异环）自动签到
# cron: 0 1 * * *
# 来源: Candy-QAQ/NTE-Auto-Sign, nte.py 与 qinglong.py
# 上游提交: 38d77e1f7dc784f2baeb49c41cd4352deadf2b24
# 本次上游核对: 2790ba4b5d90c7ddbf84dd0a626caef19797e054
# qinglong-notification-tasks: 账号配置,断网预演,刷新用户中心令牌,社区签到,发现游戏角色,游戏角色签到及奖励查询,云异环时长查询
# SPDX-License-Identifier: MIT
# 上游提供的文件未含额外版权声明；保留原作者归属。

# MIT License
# Attribution: Candy-QAQ/NTE-Auto-Sign (upstream repository)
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

"""每日社区/游戏签到及可选云异环时长查询。
NTE_TOKEN 每个非空行一个账号，兼容 TOKEN。可使用纯 refreshToken，
或 JSON 对象组合 refreshToken、uid、deviceId、gameId、roleIds、
cloudToken、cloudUserId、cloudDeviceId。可选字段的 null 表示未填写。
请在本人官方客户端登录，获取用户中心 refreshToken 响应；云端使用
云异环登录响应 token/userId。不要将这些响应或设备标识公开。
NTE_TOKEN_CACHE 可填写私有缓存文件路径，正式执行时保存轮换后的凭据。
NTE_DRY_RUN=1 只验证配置，不请求接口或通知服务。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import hashlib
import json
import logging
import os
import re
import secrets
import stat
import string
import subprocess
import sys
import tempfile
import time
import uuid
from collections import namedtuple
from contextlib import ExitStack, contextmanager
from datetime import datetime
from fnmatch import fnmatchcase
from pathlib import Path
from urllib import parse, request, error

game_id_env = os.environ.get('TGD_GAME_ID')
sign_game_ids_env = os.environ.get('TGD_SIGN_GAME_IDS')
role_ids_env = os.environ.get('TGD_ROLE_IDS')
ENABLED = {'1', 'true', 'yes', 'on'}
DISABLED = {'0', 'false', 'no', 'off'}
DRY = os.environ.get('NTE_DRY_RUN', '0').strip().lower() in ENABLED
SECRETS = set()

TITLE = '塔吉多（异环）自动签到'
CONFIG, PREVIEW, REFRESH, COMMUNITY, DISCOVERY, GAME, CLOUD = TASKS = (
    '账号配置', '断网预演', '刷新用户中心令牌', '社区签到', '发现游戏角色',
    '游戏角色签到及奖励查询', '云异环时长查询',
)
ICONS = dict(success='✅', already_complete='☑️', skipped='⏭️', failed='❌')
Outcome = namedtuple('Outcome', 'status message')

DEFAULT_GAME_ID = '1289'
COMMUNITY_ID = '1'
USER_CENTER_APPVERSION = '1.2.5'
USER_CENTER_DS_SECRET = 'pUds3dfMkl'
OKHTTP_UA = 'okhttp/4.12.0'
CLOUD_APP_ID = '10597'
CLOUD_SECRET = 'f1b7f11fc3774f898e387368cce4da04'
CLOUD_DEVICE_TYPE = 'TB321FU'
CLOUD_DEVICE_NAME = 'TB321FU'
CLOUD_DEVICE_SYS = '15'
CLOUD_DEVICE_MODEL = 'TB321FU'
CLOUD_APP_VERSION = '1.1.0'
CLOUD_GAME_SDK_VERSION = '1.34.0'
CLOUD_BID = 'com.pwrd.cloud.yh.laohu'
CLOUD_CHANNEL_ID = '1'
CLOUD_NETWORK = 'wifi'
CLOUD_PROVIDER = '0'
CLOUD_GAME_UA = 'okhttp/${project.version}'
REQUEST_HEADERS_BASE = {'platform': 'android', 'Content-Type': 'application/x-www-form-urlencoded'}
CLOUD_GAME_HEADERS = {'Content-Type': 'application/x-www-form-urlencoded', 'User-Agent': CLOUD_GAME_UA}
REFRESH_TOKEN_URL = 'https://bbs-api.tajiduo.com/usercenter/api/refreshToken'
GET_GAME_ROLES_URL = 'https://bbs-api.tajiduo.com/usercenter/api/v2/getGameRoles'
APP_SIGNIN_URL = 'https://bbs-api.tajiduo.com/apihub/api/signin'
GAME_SIGNIN_URL = 'https://bbs-api.tajiduo.com/apihub/awapi/sign'
GAME_SIGNIN_STATE_URL = 'https://bbs-api.tajiduo.com/apihub/awapi/signin/state'
GAME_SIGN_REWARDS_URL = 'https://bbs-api.tajiduo.com/apihub/awapi/sign/rewards'
CLOUD_USER_INFO_URL = 'https://user.laohu.com/cloud/game/getUserInfo'
CLOUD_UNTREATED_COUNT_URL = 'https://user.laohu.com/cloud/game/query/duration/give/untreatedCount'

def _dedup_list(items):
    result = []
    for item in items:
        if item and item not in result:
            result.append(item)
    return result

def generate_signature_with_secret(params, secret):
    sorted_keys = sorted(params.keys())
    values = ''.join((str(params[key]) for key in sorted_keys))
    return hashlib.md5((values + secret).encode('utf-8')).hexdigest()

def _user_center_ds():
    timestamp = str(int(time.time()))
    alphabet = string.ascii_letters + string.digits
    nonce = ''.join((secrets.choice(alphabet) for _ in range(8)))
    digest = hashlib.md5(f'{timestamp}{nonce}{USER_CENTER_APPVERSION}{USER_CENTER_DS_SECRET}'.encode('utf-8')).hexdigest()
    return f'{timestamp},{nonce},{digest}'

def _cloud_generate_signature(params):
    return generate_signature_with_secret(params, CLOUD_SECRET)

def _random_device_id():
    return uuid.uuid4().hex

def _default_game_id():
    v = (game_id_env or DEFAULT_GAME_ID).strip()
    return v if v else DEFAULT_GAME_ID

def _candidate_sign_game_ids(primary_game_id):
    candidates = []
    env_candidates = _parse_role_ids(sign_game_ids_env)
    if env_candidates:
        candidates.extend(env_candidates)
    candidates.extend([str(primary_game_id or '').strip(), _default_game_id(), '1289', '1257'])
    return _dedup_list(candidates)

def _parse_role_ids(role_text):
    if not role_text:
        return []
    if isinstance(role_text, list):
        return _dedup_list([str(i).strip() for i in role_text if i is not None])
    text = str(role_text).replace('\n', ',')
    return _dedup_list([i.strip() for i in text.split(',') if i.strip()])

def _request_form(url, data, headers):
    return HTTP.post(url, data=parse.urlencode(data), headers=headers)

def parse_account_line(line):
    try:
        raw = json.loads(line)
    except json.JSONDecodeError:
        if line.startswith(('{', '[')):
            raise ValueError('账号 JSON 格式无效') from None
        raw = {'refreshToken': line}
    if not isinstance(raw, dict):
        raise ValueError('账号内容必须是 JSON 对象')
    remember(raw)
    cloud_raw = raw.get('cloud')
    if not isinstance(cloud_raw, dict):
        cloud_raw = {}
    for data, keys in (
        (raw, ('refreshToken', 'token', 'uid', 'deviceId', 'deviceid', 'gameId', 'game_id',
               'cloudToken', 'cloud_token', 'cloudUserId', 'cloud_user_id', 'cloudUid',
               'cloudDeviceId', 'cloud_device_id')),
        (cloud_raw, ('token', 'userId', 'uid', 'deviceId')),
    ):
        if any(data.get(key) is not None and type(data[key]) not in (str, int) for key in keys):
            raise ValueError('凭据和标识字段应为字符串、整数或 null')

    refresh_token = str(raw.get('refreshToken') or raw.get('token') or '').strip()
    cloud_token = str(raw.get('cloudToken') or raw.get('cloud_token') or cloud_raw.get('token') or '').strip()
    cloud_user_id = str(raw.get('cloudUserId') or raw.get('cloud_user_id') or raw.get('cloudUid') or cloud_raw.get('userId') or cloud_raw.get('uid') or '').strip()
    if bool(cloud_token) != bool(cloud_user_id):
        raise ValueError('云端凭据必须成对提供')
    if not (refresh_token or cloud_token):
        raise ValueError('账号缺少 refreshToken 或 cloudToken/cloudUserId')
    uid = str(raw.get('uid') or '').strip()
    device_id = str(raw.get('deviceId') or raw.get('deviceid') or '').strip() or _random_device_id()
    cloud_device_id = str(raw.get('cloudDeviceId') or raw.get('cloud_device_id') or cloud_raw.get('deviceId') or '').strip()
    game_id = str(raw.get('gameId') or raw.get('game_id') or _default_game_id()).strip() or _default_game_id()
    role_ids = _parse_role_ids(raw.get('roleIds') or raw.get('role_ids') or raw.get('roleId'))
    account = {'refreshToken': refresh_token, 'uid': uid, 'deviceId': device_id, 'gameId': game_id, 'roleIds': role_ids}
    if cloud_token:
        account.update(cloudToken=cloud_token, cloudUserId=cloud_user_id, cloudDeviceId=cloud_device_id)
    remember(account)
    return account


def _source_key(row):
    # 保持与上游 v1 相同的账号键，JSON 键顺序和空白不影响匹配。
    try:
        source = json.dumps(json.loads(row), sort_keys=True, ensure_ascii=False)
    except (json.JSONDecodeError, RecursionError):
        source = row
    return hashlib.sha256(source.encode('utf-8', errors='surrogatepass')).hexdigest()


class TokenCache:
    fields = ('refreshToken', 'deviceId', 'uid')

    def __init__(self, path):
        self.path = Path(path).expanduser().absolute()
        self.data = {'version': 1, 'accounts': {}}

    @contextmanager
    def open(self):
        # 锁文件独立于原子替换的目标文件，直到本次处理结束才释放。
        import fcntl
        flags = getattr(os, 'O_NOFOLLOW', 0) | os.O_NONBLOCK
        lock_path = self.path.with_name(self.path.name + '.lock')
        with os.fdopen(os.open(lock_path, os.O_CREAT | os.O_RDWR | flags, 0o600), 'rb') as lock:
            if not stat.S_ISREG(os.fstat(lock.fileno()).st_mode):
                raise ValueError('缓存锁必须是普通文件')
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                fd = os.open(self.path, os.O_RDONLY | flags)
            except FileNotFoundError:
                pass
            else:
                with os.fdopen(fd, encoding='utf-8') as src:
                    if not stat.S_ISREG(os.fstat(src.fileno()).st_mode):
                        raise ValueError('缓存必须是普通文件')
                    self.data = json.load(src)
                if (not isinstance(self.data, dict) or type(self.data.get('version')) is not int
                        or self.data['version'] != 1 or not isinstance(self.data.get('accounts'), dict)):
                    raise ValueError('缓存版本或结构无效')
            # 先验证原子写入可用，再调用可能使旧令牌失效的刷新接口。
            self._write()
            yield self

    def _write(self):
        fd, tmp = tempfile.mkstemp(prefix='.nte-cache-', suffix='.tmp', dir=self.path.parent)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as dst:
                json.dump(self.data, dst, ensure_ascii=True)
                dst.flush()
                os.fsync(dst.fileno())
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def restore(self, key, account):
        entry = self.data['accounts'].get(key, {})
        if not isinstance(entry, dict):
            raise ValueError('缓存账号记录无效')
        for field in self.fields:
            value = entry.get(field)
            if value is not None and type(value) not in (str, int):
                raise ValueError('缓存凭据字段无效')
            if value is not None and str(value).strip():
                account[field] = str(value).strip()
        remember(account)

    def persist(self, key, account):
        entries = self.data['accounts']
        previous = entries.get(key)
        entries[key] = {**(previous or {}), **{field: account[field] for field in self.fields}}
        try:
            self._write()
        except (OSError, ValueError):
            if previous is None:
                del entries[key]
            else:
                entries[key] = previous
            raise


def _is_already_signed(message):
    for key in ['已签到', '签到过', '重复签到']:
        if key in message:
            return True
    return False

def refresh_access_token(account):
    headers = {**REQUEST_HEADERS_BASE, 'Accept': 'application/json, text/plain, */*', 'deviceId': account['deviceId'], 'Authorization': account['refreshToken'], 'appVersion': USER_CENTER_APPVERSION, 'uid': str(account.get('uid') or '0'), 'debug-uid': '3', 'ds': _user_center_ds(), 'User-Agent': OKHTTP_UA}
    response = HTTP.post(REFRESH_TOKEN_URL, headers=headers)
    if response.status_code == 402:
        raise RuntimeError('refreshToken 已失效，请重新登录')
    resp = _safe_json(response, '刷新token')
    if not _is_ok(resp):
        raise RuntimeError(f"刷新token失败：{resp.get('message') or resp.get('msg') or '业务请求失败'}")
    data = resp.get('data') or {}
    if not isinstance(data, dict):
        raise RuntimeError('刷新令牌返回的凭据字段结构异常')
    access_token = data.get('accessToken')
    refresh_token = data.get('refreshToken')
    if any(not isinstance(value, str) or not value.strip() for value in (access_token, refresh_token)):
        raise RuntimeError('刷新令牌返回缺少有效的 accessToken/refreshToken')
    account['refreshToken'] = refresh_token
    if type(data.get('uid')) in (str, int) and data['uid']:
        account['uid'] = str(data['uid'])
    return access_token

def get_game_role_ids(access_token, uid, device_id, game_id):
    headers = {'Accept': 'application/json', 'platform': 'android', 'authorization': access_token, 'uid': uid, 'deviceid': device_id, 'appversion': USER_CENTER_APPVERSION, 'ds': _user_center_ds(), 'User-Agent': OKHTTP_UA}
    response = HTTP.get(GET_GAME_ROLES_URL, headers=headers, params={'gameId': game_id})
    resp = _safe_json(response, '获取角色列表')
    if not _is_ok(resp):
        raise RuntimeError(f"获取角色列表失败：{resp.get('msg') or '业务请求失败'}")
    data = resp.get('data') or {}
    roles = data.get('roles', []) if isinstance(data, dict) else []
    role_ids = []
    for role in roles:
        role_id = str(role.get('roleId', '')).strip()
        if role_id:
            role_ids.append(role_id)
    return _dedup_list(role_ids)

def app_signin(access_token, uid, device_id):
    headers = {**REQUEST_HEADERS_BASE, 'Accept': 'application/json', 'authorization': access_token, 'uid': uid, 'deviceid': device_id, 'appversion': USER_CENTER_APPVERSION, 'ds': _user_center_ds(), 'User-Agent': OKHTTP_UA}
    response = _request_form(APP_SIGNIN_URL, {'communityId': COMMUNITY_ID}, headers)
    resp = _safe_json(response, '社区签到')
    if _is_ok(resp):
        data = resp.get('data') or {}
        if not isinstance(data, dict):
            raise RuntimeError('社区签到奖励字段结构异常')
        exp = data.get('exp', 0)
        coin = data.get('goldCoin', 0)
        return Outcome('success', f'社区签到成功，获得{_reward_amount(exp)}经验，{_reward_amount(coin)}金币')
    msg = str(resp.get('msg') or resp.get('message') or '业务请求失败')
    if _is_already_signed(msg):
        # 上游没有社区签到状态查询，重复签到文案不能单独核验成功。
        return Outcome('failed', '社区返回重复签到，但缺少可核验状态')
    return Outcome('failed', msg)

def get_game_sign_state(access_token, game_id):
    response = HTTP.get(GAME_SIGNIN_STATE_URL, headers={'Authorization': access_token}, params={'gameId': game_id})
    resp = _safe_json(response, f'查询游戏签到状态(gameId={game_id})')
    if not _is_ok(resp):
        raise RuntimeError(f"查询游戏签到状态失败(gameId={game_id})：{resp.get('msg') or '业务请求失败'}")
    data = resp.get('data') or {}
    if not isinstance(data, dict):
        raise RuntimeError(f"查询游戏签到状态返回结构异常(gameId={game_id})：{'响应字段异常'}")
    return data

def get_game_sign_rewards(access_token, role_id, game_id):
    params = {'gameId': game_id}
    if role_id:
        params['roleId'] = role_id
    response = HTTP.get(GAME_SIGN_REWARDS_URL, headers={'Authorization': access_token}, params=params)
    resp = _safe_json(response, f'查询游戏签到奖励(gameId={game_id})')
    if not _is_ok(resp):
        raise RuntimeError(f"查询游戏签到奖励失败(gameId={game_id})：{resp.get('msg') or '业务请求失败'}")
    data = resp.get('data')
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ['items', 'rewards', 'list']:
            items = data.get(key)
            if isinstance(items, list):
                return items
    raise RuntimeError(f"查询游戏签到奖励返回结构异常(gameId={game_id})：{'响应字段异常'}")

def _reward_amount(value):
    if type(value) in (int, float) or isinstance(value, str) and value.strip():
        return str(value)
    return '未返回'


def _format_reward_item_text(item):
    if not isinstance(item, dict):
        return ''
    name = item.get('name') or item.get('itemName') or item.get('title')
    if not isinstance(name, str) or not name.strip():
        return ''
    num = item.get('num')
    if num is None:
        num = item.get('count')
    if num is None:
        num = item.get('quantity')
    quantity = _reward_amount(num)
    return name.strip() if quantity == '未返回' else f'{name.strip()}x{quantity}'

def _sign_details(access_token, role_id, game_id, state_data=None):
    state = state_data if isinstance(state_data, dict) else get_game_sign_state(access_token, game_id)
    try:
        days = int(state.get('days') or 0)
    except (TypeError, ValueError):
        return ''
    if days <= 0:
        return ''
    duration = f'，累计签到{days}天'
    try:
        rewards = get_game_sign_rewards(access_token, role_id, game_id)
    except RuntimeError as ex:
        logging.warning(f'⚠️ 读取游戏签到道具失败：{ex}')
        return duration
    if len(rewards) < days:
        return duration
    reward = _format_reward_item_text(rewards[days - 1])
    return f'{duration}，今日道具：{reward}' if reward else duration

def game_signin(access_token, role_id, game_id):

    def _state_of(gid):
        try:
            return get_game_sign_state(access_token, gid)
        except Exception:
            logging.warning('⚠️ 查询游戏签到状态失败')
            return None

    def _reward_suffix(gid, state_data=None):
        try:
            return _sign_details(access_token, role_id, gid, state_data=state_data)
        except Exception:
            logging.warning('⚠️ 查询游戏签到奖励详情失败')
            return ''
    headers = {**REQUEST_HEADERS_BASE, 'authorization': access_token, 'appversion': USER_CENTER_APPVERSION, 'User-Agent': OKHTTP_UA}
    errors = []
    for sign_game_id in _candidate_sign_game_ids(game_id):
        response = _request_form(GAME_SIGNIN_URL, {'roleId': role_id, 'gameId': sign_game_id}, headers)
        resp = _safe_json(response, f'游戏签到(gameId={sign_game_id})')
        if _is_ok(resp):
            return Outcome('success', f'签到成功（gameId={sign_game_id}）{_reward_suffix(sign_game_id)}')
        msg = str(resp.get('msg') or resp.get('message') or '业务请求失败')
        if _is_already_signed(msg):
            state_data = _state_of(sign_game_id)
            if state_data and (state_data.get('todaySign') is True or type(state_data.get('todaySign')) is int and state_data['todaySign'] == 1):
                return Outcome('already_complete', f'今日已签到（gameId={sign_game_id}）{_reward_suffix(sign_game_id, state_data=state_data)}')
            errors.append(f'gameId={sign_game_id} 返回“{msg}”但状态未签到')
            continue
        errors.append(f'gameId={sign_game_id}: {msg}')
    return Outcome('failed', '；'.join(errors) if errors else '游戏签到失败')

def _cloud_game_params(account):
    cloud_token = str(account.get('cloudToken') or '').strip()
    cloud_user_id = str(account.get('cloudUserId') or '').strip()
    if not cloud_token or not cloud_user_id:
        raise RuntimeError('云异环账号缺少 cloudToken/cloudUserId')
    device_id = str(account.get('cloudDeviceId') or account.get('deviceId') or _random_device_id()).strip()
    if not device_id:
        device_id = _random_device_id()
    account['cloudDeviceId'] = device_id
    data = {'userId': cloud_user_id, 'token': cloud_token, 't': str(int(time.time())), 'appId': CLOUD_APP_ID, 'deviceId': device_id, 'deviceType': CLOUD_DEVICE_TYPE, 'deviceName': CLOUD_DEVICE_NAME, 'channelId': CLOUD_CHANNEL_ID, 'deviceModel': CLOUD_DEVICE_MODEL, 'deviceSys': CLOUD_DEVICE_SYS, 'version': CLOUD_APP_VERSION, 'sdkVersion': CLOUD_GAME_SDK_VERSION, 'network': CLOUD_NETWORK, 'bid': CLOUD_BID, 'provider': CLOUD_PROVIDER, 'idfa': ''}
    data['sign'] = _cloud_generate_signature(data)
    return data

def cloud_get_user_info(account):
    resp = _safe_json(_request_form(CLOUD_USER_INFO_URL, _cloud_game_params(account), CLOUD_GAME_HEADERS), '云异环查询时长')
    if not _is_ok(resp):
        raise RuntimeError(f"云异环查询时长失败：{resp.get('message') or resp.get('msg') or '业务请求失败'}")
    result = resp.get('result') or {}
    if not isinstance(result, dict):
        raise RuntimeError(f"云异环查询时长返回结构异常：{'响应字段异常'}")
    return result

def cloud_untreated_count(account):
    response = HTTP.get(CLOUD_UNTREATED_COUNT_URL, headers=CLOUD_GAME_HEADERS, params=_cloud_game_params(account))
    resp = _safe_json(response, '云异环查询待领取时长')
    if not _is_ok(resp):
        raise RuntimeError(f"云异环查询待领取时长失败：{resp.get('message') or resp.get('msg') or '业务请求失败'}")
    result = resp.get('result') or {}
    if not isinstance(result, dict) or 'count' not in result:
        raise RuntimeError('云端待领取数量字段缺失')
    try:
        count = int(result['count'])
    except (TypeError, ValueError):
        raise RuntimeError('云端待领取数量字段类型异常') from None
    if count < 0:
        raise RuntimeError('云端待领取数量非法')
    return count


def redact(value):
    text = str(value).replace('\r', ' ').replace('\n', ' ')
    for secret in sorted(SECRETS, key=len, reverse=True):
        if secret:
            text = text.replace(secret, '[已脱敏]')
    text = re.sub(r'(?<!\d)1[3-9]\d{9}(?!\d)', '[手机号已脱敏]', text)
    return ''.join(c for c in text if c.isprintable())


def log(text):
    print(f'[{datetime.now():%H:%M:%S}] {redact(text)}', flush=True)


class SafeLog(logging.Handler):
    def emit(self, record):
        log(record.getMessage())


class Response:
    def __init__(self, status, raw):
        self.status_code = status
        self.raw = raw

    def json(self):
        return json.loads(self.raw)


class NoRedirect(request.HTTPRedirectHandler):
    # 凭据请求不自动跟随跳转，防止把鉴权转发到其他主机。
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HTTP:
    @staticmethod
    def call(method, url, headers=None, params=None, data=None):
        if DRY:
            raise RuntimeError('预演禁止网络请求')
        if parse.urlsplit(url).scheme != 'https':
            raise RuntimeError('只允许 HTTPS')
        if params:
            url += '?' + parse.urlencode(params)
        payload = data.encode('utf-8') if isinstance(data, str) else data
        req = request.Request(url, data=payload, headers=headers or {}, method=method)
        try:
            with request.build_opener(NoRedirect()).open(req, timeout=20) as res:
                raw = res.read(1048577)
                if len(raw) > 1048576:
                    raise RuntimeError('响应超过大小限制')
                log(f'接口 {method} {parse.urlsplit(url).path}：HTTP {res.status}')
                return Response(res.status, raw)
        except error.HTTPError as ex:
            status = ex.code
            ex.close()
            log(f'接口 {method} {parse.urlsplit(url).path}：HTTP {status}')
            return Response(status, b'')
        except (error.URLError, TimeoutError, OSError):
            raise RuntimeError('网络请求失败或超时（详情已脱敏）') from None

    @staticmethod
    def get(url, headers=None, params=None):
        return HTTP.call('GET', url, headers, params)

    @staticmethod
    def post(url, headers=None, data=None):
        return HTTP.call('POST', url, headers, data=data)


def _is_ok(resp):
    return isinstance(resp, dict) and type(resp.get('code')) is int and resp['code'] == 0


def remember(value, key=''):
    if isinstance(value, dict):
        for k, v in value.items():
            remember(v, str(k).lower())
    elif isinstance(value, list):
        for item in value:
            remember(item, key)
    elif value is not None and (
        key in {'sign', 'signature', 'ds', 'authorization'}
        or any(x in key for x in ('token', 'password', 'device', 'phone', 'captcha', 'session', 'cookie'))
    ):
        SECRETS.add(str(value))


def _safe_json(response, endpoint):
    if not 200 <= response.status_code < 300:
        raise RuntimeError(f'{endpoint}：HTTP {response.status_code}')
    try:
        resp = response.json()
    except (ValueError, UnicodeError):
        raise RuntimeError(f'{endpoint}：响应不是有效 JSON') from None
    if not isinstance(resp, dict) or type(resp.get('code')) is not int:
        raise RuntimeError(f'{endpoint}：缺少有效业务状态码')
    remember(resp)
    # 原始业务消息只用于识别已签到，日志不回显服务端自由文本。
    already = any(_is_already_signed(str(resp.get(k) or '')) for k in ('msg','message'))
    for key in ('msg', 'message'):
        if key in resp:
            resp[key] = '已签到' if already else f'业务状态码 {resp["code"]}'
    if _is_ok(resp):
        for section in ('data', 'result'):
            data = resp.get(section)
            if isinstance(data, dict):
                for key in ('nickname', 'nickName', 'username', 'userName', 'displayName', 'uid', 'userId'):
                    if type(data.get(key)) in (str, int) and data[key] != '':
                        log(f'官方账号身份 {key}：{data[key]}')
                roles = data.get('roles')
                if isinstance(roles, list):
                    for role in roles:
                        if isinstance(role, dict) and isinstance(role.get('roleName'), str) and role['roleName']:
                            log(f'官方角色名称：{role["roleName"]}')
    return resp


# 未找到可验证的“领取”接口；保留 getUserInfo 与 untreatedCount 查询能力。
def cloud_query(account):
    info = cloud_get_user_info(account)
    if not any(k in info for k in ('remainedDuration', 'remainedFreeDuration', 'remainedRechargeDuration')):
        raise RuntimeError('云端缺少时长字段')
    def number(key):
        value = info.get(key)
        if value is None:
            return '未返回'
        try:
            result = int(value)
        except (TypeError, ValueError):
            raise RuntimeError('云端时长字段类型异常') from None
        return str(result)
    parts = ['云异环剩余' + number('remainedDuration') + '分钟，免费' + number('remainedFreeDuration') + '分钟，充值' + number('remainedRechargeDuration') + '分钟']
    for key, title in (('perDayFirstLoginGiveDuration', '每日首登分钟数'), ('firstGameGiveDuration', '首次游戏赠送分钟数'), ('remainedVipDuration', 'VIP剩余天数')):
        if key in info:
            parts.append(f'{title}：{number(key)}')
    try:
        count = cloud_untreated_count(account)
    except RuntimeError as ex:
        return Outcome('failed', '，'.join(parts + [str(ex)]))
    parts.append(f'待领取消息：{count}个')
    return Outcome('success', '，'.join(parts))


def notification_enabled():
    switch = os.environ.get('QINGLONG_NOTIFY', 'auto').strip().lower()
    if switch in DISABLED:
        return False
    if switch in ENABLED:
        return True
    selection = os.environ.get('QINGLONG_NOTIFY_SCRIPTS')
    if selection is None:
        return True
    selectors = re.split(r'[,;\s]+', selection.strip().lower())
    identities = ('6919295133257387', 'scripts/nte.py', 'nte.py', 'nte')
    return any(fnmatchcase(identity, selector) for selector in selectors for identity in identities)


def notify_summary(body):
    if not notification_enabled():
        return '已关闭或未选中本脚本'
    if DRY:
        return '预演已生成（断网不投递）'
    # 隔离通知组件的标准输出和异常，避免回显配置并限制投递耗时。
    helper = r"""
import asyncio, builtins, importlib, importlib.util, inspect, sys, os
from pathlib import Path

def find_sender():
    qlapi = getattr(builtins, 'QLAPI', None)
    if qlapi is None:
        try:
            qlapi = importlib.import_module('QLAPI')
        except ModuleNotFoundError as ex:
            if ex.name != 'QLAPI':
                raise
    sender = getattr(qlapi, 'systemNotify', None)
    if callable(sender):
        return sender
    try:
        sender = getattr(importlib.import_module('notify'), 'send', None)
    except ModuleNotFoundError as ex:
        if ex.name != 'notify':
            raise
    if callable(sender):
        return sender
    paths = []
    if os.environ.get('QINGLONG_NOTIFY_DIR'):
        paths.append(Path(os.environ['QINGLONG_NOTIFY_DIR']) / 'notify.py')
    paths.extend([Path('/ql/data/scripts/notify.py'), Path('/ql/scripts/notify.py')])
    for path in paths:
        if path.is_file():
            spec = importlib.util.spec_from_file_location('ql_notification', str(path))
            module = importlib.util.module_from_spec(spec)
            sys.path.insert(0, str(path.parent))
            spec.loader.exec_module(module)
            sender = getattr(module, 'send', None)
            if callable(sender):
                return sender
    return None

try:
    sender = find_sender()
    if sender is None:
        sys.exit(2)
    result = sender(sys.argv[1], sys.stdin.read())
    if inspect.isawaitable(result):
        result = asyncio.run(result)
    sys.exit(2 if result is False else 0)
except Exception:
    sys.exit(2)
"""
    env = os.environ.copy()
    for key in ('NTE_TOKEN', 'TOKEN', 'NTE_TOKEN_CACHE'):
        env.pop(key, None)
    try:
        result = subprocess.run([sys.executable, '-c', helper, TITLE], input=body, text=True,
                                env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        return '已调用通知模块' if result.returncode == 0 else '通知不可用或投递失败'
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return '通知不可用或投递超时'


def run_account(index, row, refresh, task_details, notes):
    started = time.monotonic()
    stats = dict(total=0, success=0, alreadyComplete=0, skipped=0, failure=0)

    def stage(title, action=None, skip=''):
        begin = time.monotonic()
        stats['total'] += 1
        sequence = stats['total']
        log(f'账号 {index} / 阶段 {sequence}：{title}')
        value = None
        if action is None:
            outcome = Outcome('skipped', skip)
        else:
            try:
                value = action()
                outcome = value if isinstance(value, Outcome) else Outcome('success', f'{title}完成')
            except Exception as ex:
                if isinstance(ex, RuntimeError) or title == CONFIG and isinstance(ex, ValueError):
                    detail = str(ex)
                else:
                    detail = '请求或响应处理异常'
                outcome = Outcome('failed', detail)
        status, message = outcome
        log(f'{ICONS[status]} {message}')
        task_details[title][status] += 1
        counter = {'already_complete': 'alreadyComplete', 'failed': 'failure'}.get(status, status)
        stats[counter] += 1
        if status == 'failed' or (isinstance(value, Outcome) and title != PREVIEW):
            notes[title].append(f'账号 {index}：{redact(message)}')
        log(f'账号 {index} / 阶段 {sequence} 耗时 {time.monotonic()-begin:.2f} 秒')
        return value if status in {'success', 'already_complete'} else None

    account = stage(CONFIG, lambda: parse_account_line(row))
    if account is not None:
        if DRY:
            stage(PREVIEW, lambda: Outcome('success', 'DRY_RUN_OK：凭据格式通过；不登录、不签到、不查询、不保存凭据'))
            log(f'计划：社区/游戏签到={bool(account["refreshToken"])}，云时长查询={bool(account.get("cloudToken"))}；gameId={account["gameId"]}；显式角色数={len(account["roleIds"])}')
            for task in (REFRESH, COMMUNITY, DISCOVERY, GAME, CLOUD):
                stage(task, skip='断网预演')
        else:
            if account['refreshToken']:
                access = stage(REFRESH, lambda: refresh(row, account))
                if access:
                    uid = account['uid']
                    if uid:
                        stage(COMMUNITY, lambda: app_signin(access, uid, account['deviceId']))
                    else:
                        stage(COMMUNITY, lambda: Outcome('failed', '缺少 uid，请在账号对象中补充'))
                    roles = _dedup_list(account['roleIds'] + _parse_role_ids(role_ids_env))
                    if roles:
                        stage(DISCOVERY, skip='已配置角色')
                    elif uid:
                        roles = stage(DISCOVERY, lambda: get_game_role_ids(access, uid, account['deviceId'], account['gameId'])) or []
                    else:
                        stage(DISCOVERY, skip='缺少 uid')
                    if not roles:
                        stage(GAME, lambda: Outcome('failed', '未找到角色，请核对账号角色配置'))
                    for role in roles:
                        stage(GAME, lambda: game_signin(access, role, account['gameId']))
                else:
                    for task in (COMMUNITY, DISCOVERY, GAME):
                        stage(task, skip='用户中心令牌未能刷新')
            else:
                for task in (REFRESH, COMMUNITY, DISCOVERY, GAME):
                    stage(task, skip='未配置塔吉多凭据')
            if account.get('cloudToken'):
                stage(CLOUD, lambda: cloud_query(account))
            else:
                stage(CLOUD, skip='未配置云异环凭据')

    elapsed = round(time.monotonic()-started, 2)
    log(f'账号 {index} 统计：总任务 {stats["total"]}，成功 {stats["success"]}，已完成 {stats["alreadyComplete"]}，跳过 {stats["skipped"]}，失败 {stats["failure"]}，耗时 {elapsed} 秒')
    return dict(account=index, ok=stats['failure'] == 0, statistics=stats, durationSeconds=elapsed), account is None


def main():
    started = time.monotonic()
    log(f'========== {TITLE} ==========')
    log(f'开始时间：{datetime.now():%Y-%m-%d %H:%M:%S}；模式：{"断网预演" if DRY else "正式执行"}')
    root = logging.getLogger()
    root.handlers = [SafeLog()]
    root.setLevel(logging.INFO)
    env = os.environ.get('NTE_TOKEN') or os.environ.get('TOKEN') or ''
    rows = [line.strip() for line in env.splitlines() if line.strip()]
    cache_path = os.environ.get('NTE_TOKEN_CACHE', '').strip()
    cache_enabled = not DRY and bool(cache_path) and cache_path.lower() not in DISABLED
    if cache_enabled:
        unique_rows = {_source_key(row): row for row in rows}
        if len(unique_rows) < len(rows):
            log(f'已合并 {len(rows) - len(unique_rows)} 条完全相同的账号配置')
        rows = list(unique_rows.values())
    log(f'账号总数：{len(rows)}')
    task_details = {task: dict.fromkeys(ICONS, 0) for task in TASKS}
    notes = {task: [] for task in TASKS}
    results = []
    config_error = not rows
    if config_error:
        message = '请添加 NTE_TOKEN，每个非空行一个账号'
        notes[CONFIG].append(message)
        log('❌ 配置错误：' + message)

    with ExitStack() as stack:
        cache = None
        cache_unavailable = False

        def refresh(row, account):
            nonlocal cache, cache_unavailable
            if not cache_enabled:
                return refresh_access_token(account)
            if cache_unavailable:
                raise RuntimeError('令牌缓存不可用，请检查文件、权限或并发任务')
            try:
                if cache is None:
                    cache = stack.enter_context(TokenCache(cache_path).open())
            except (OSError, ValueError, RuntimeError, ImportError):
                cache_unavailable = True
                raise RuntimeError('令牌缓存不可用，请检查文件、权限或并发任务') from None
            key = _source_key(row)
            try:
                cache.restore(key, account)
            except ValueError:
                raise RuntimeError('账号令牌缓存记录无效') from None
            access = refresh_access_token(account)
            try:
                cache.persist(key, account)
            except (OSError, ValueError):
                raise RuntimeError('轮换后的令牌未能写入缓存，请重新登录并核对缓存权限') from None
            return access

        for index, row in enumerate(rows, 1):
            result, invalid = run_account(index, row, refresh, task_details, notes)
            results.append(result)
            config_error |= invalid

    success = sum(result['ok'] for result in results)
    failed = len(results) - success
    exit_code = int(config_error or failed > 0)
    if config_error:
        status = 'configuration-error'
    elif failed:
        status = 'partial-failure' if success else 'failure'
    else:
        status = 'dry-run' if DRY else 'success'
    totals = {key: sum(result['statistics'][key] for result in results)
              for key in ('total', 'success', 'alreadyComplete', 'skipped', 'failure')}

    body = [f'账号总数 {len(rows)}，成功 {success}，失败 {failed}。状态：{status}']
    for task, counts in task_details.items():
        body.append(f'{task}：成功 {counts["success"]}，已完成 {counts["already_complete"]}，跳过 {counts["skipped"]}，失败 {counts["failed"]}')
        body.extend(notes[task])
    notification = notify_summary('\n'.join(body))
    log('----------------------------------------')
    log('最终任务统计')
    for line in body:
        log(line)
    log(f'子任务总数 {totals["total"]}，跳过 {totals["skipped"]}；通知状态：{notification}')
    finished = datetime.now().isoformat(timespec='seconds')
    duration = round(time.monotonic()-started, 2)
    log(f'完成时间：{finished}；总耗时 {duration} 秒；最终状态：{status}；退出码：{exit_code}')
    summary = dict(applicationKey='nte', mode='dry-run' if DRY else 'live', status=status,
                   accountCount=len(rows), successCount=success, failureCount=failed,
                   statistics=totals, accounts=results, task_details=task_details,
                   notification=notification, durationSeconds=duration, finishTime=finished,
                   exitCode=exit_code)
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
