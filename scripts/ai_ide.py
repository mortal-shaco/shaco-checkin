#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: AI IDE 每日签到
# cron: 0 11 * * *
# publish-path: scripts/ai_ide.py
# SPDX-License-Identifier: MIT
# Upstream: LiSeafood/ai-ide-checkin (MIT)
# Copyright (c) 2026 LiSeafood
# 来源 LiSeafood/AiCheckin/checkin.py，MIT。Trae 设备算法参考 trae-mate，
# Qoder 活动过滤参考 sun-olympic/qoder-checkin。保留上游协议归属。
# qinglong-notification-tasks: 账号参数校验,令牌续期,WorkBuddy 签到,Trae CN 签到,Trae CN 积分查询,Qoder 积分领取
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies
# of the Software, and to permit persons to whom the Software is furnished to do
# so, subject to the following conditions:
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""AI IDE 每日签到。Python 3.10+，使用标准库。

每天 11:00 执行。在青龙将旧 AI 签到任务（发布计划为 10:54）迁移到本任务，
保留原账号变量及停领设置，关闭旧任务以免重复执行。
AI_IDE_ACCOUNTS 和 AI_CHECKIN_ACCOUNTS 都按非空行填写 JSON，两组可以同时配置。
已确认同账号的任一配置明确停领时，两组都停领。未停领且多组可用时优先规范来源。
service 为 workbuddy、trae 或 qoder。登录本人客户端，在网络面板复制对应请求的
Authorization 中 Bearer 或 Cloud-IDE-JWT 后的 token。Trae 另填 uid 或 user_id，
region 默认 CN。Qoder 的 machine_id 和 device 内的 machineToken、machineCode、
machineType 取自同一账号的 campaigns 请求的 Cosy-* 头。
excluded=true 停领，channel 为本地渠道标签。--services=workbuddy,trae,qoder、
--no-trae、--no-qoder 是全局筛选；AI_IDE_SERVICES 和 AI_CHECKIN_SERVICES 可分别
保留两组原来的产品筛选。两组均未填时兼容逐行的 WORKBUDDY_ACCESS_TOKEN、
WORKBUDDY_UID、TRAE_TOKEN、TRAE_USER_ID 和 TRAE_REGION。

AI_IDE_ACCOUNTS 的续期须显式设置 CHECKIN_REFRESH=1 和 CHECKIN_STATE_FILE；
AI_CHECKIN_ACCOUNTS 沿用 CHECKIN_REFRESH_STATE。两组均须为要续期的账号提供
refresh_token；expires_at 可选。缓存为脚本专用文件，需存放在私有目录。
CHECKIN_DRY_RUN=1 或 AI_CHECKIN_DRY_RUN=1 使整次执行断网且不读写缓存。
"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import base64
import contextlib
from datetime import datetime
import fnmatch
import hashlib
import inspect
import json
import math
import os
from pathlib import Path
import random
import re
import stat
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

TITLE = 'AI IDE 每日签到'
CATALOG = '81e41cede93b9ced'
INCOMING_CATALOG = '89bf4d992b4beaa3'
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
CANONICAL = 'AI_IDE_ACCOUNTS'
INCOMING = 'AI_CHECKIN_ACCOUNTS'
SERVICES = {'workbuddy', 'trae', 'qoder'}
TRAE_BASE = 'https://api.trae.cn'
TRAE_EXCHANGE_URL = 'https://api.trae.com.cn/cloudide/api/v3/trae/oauth/ExchangeToken'
TRAE_CLIENT_ID = 'en1oxy7wnw8j9n'
QODER_BASE = 'https://openapi.qoder.com.cn'
WB_DOMAINS = {'www.codebuddy.cn', 'www.codebuddy.com'}
TASKS = ('账号参数校验', '令牌续期', 'WorkBuddy 签到', 'Trae CN 签到', 'Trae CN 积分查询', 'Qoder 积分领取')
PARAMETERS, REFRESH, WORKBUDDY, TRAE, CREDITS, QODER = TASKS
BUSINESS_TASKS = {'workbuddy': WORKBUDDY, 'trae': TRAE, 'qoder': QODER}
COUNTS = {'success': '成功', 'already_complete': '已完成', 'skipped': '跳过', 'failed': '失败'}
ICONS = {'success': '✅', 'already_complete': '☑️', 'skipped': '⏭️', 'failed': '❌'}


class Failure(Exception):
    pass


class HttpFailure(Failure):
    def __init__(self, status):
        super().__init__(f'HTTP {status}，请检查凭据及接口权限')
        self.status = status


def log(text):
    print(f'[{time.strftime("%H:%M:%S")}] {text}', flush=True)


def enabled(name):
    return os.environ.get(name, '').strip().lower() in TRUE


def number(name, default, low, high):
    try:
        value = int(os.environ.get(name, default))
        if low <= value <= high:
            return value
    except ValueError:
        pass
    raise Failure(f'{name} 必须为 {low} 至 {high} 的整数')


def jwt(token):
    try:
        part = token.split('.')[1]
        data = json.loads(base64.urlsafe_b64decode(part + '=' * (-len(part) % 4)))
        return data if isinstance(data, dict) else {}
    except (ValueError, IndexError, UnicodeError):
        return {}


def obj(value):
    return value if isinstance(value, dict) else {}


def jwt_uid(token):
    value = obj(jwt(token).get('data')).get('id')
    return str(value) if type(value) in (str, int) and value else ''


def numeric(value):
    return value if type(value) in (int, float) and abs(value) <= 10**15 else None


def expiry(acc, profile):
    jwt_exp = numeric(jwt(acc['token']).get('exp'))
    if profile == CANONICAL and jwt_exp is not None:
        return jwt_exp
    value = acc.get('expires_at')
    if value:
        try:
            parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
            if profile == INCOMING and parsed.tzinfo is None:
                raise ValueError
            return parsed.timestamp()
        except (ValueError, TypeError, OverflowError, OSError):
            if profile == INCOMING:
                raise Failure('expires_at 必须为带时区的 ISO 时间') from None
    return jwt_exp


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self, dry):
        self.dry = dry
        self.timeout = number('CHECKIN_HTTP_TIMEOUT', 30, 1, 120)
        self.workbuddy_attempts = number('CHECKIN_MAX_RETRY', 14, 1, 20)
        self.trae_attempts = number('CHECKIN_TRAE_MAX_RETRY', 4, 1, 20)
        self.minimum = number('CHECKIN_RETRY_WAIT_MIN', 15, 0, 300)
        self.maximum = number('CHECKIN_RETRY_WAIT_MAX', 30, self.minimum, 300)
        self.opener = None if dry else urllib.request.build_opener(NoRedirect())

    def request(self, acc, profile, url, headers, payload=None, attempts=1, *, identity=True):
        if self.dry:
            raise Failure('预演禁止网络调用')
        allowed = {'workbuddy': {acc.get('domain')},
                   'trae': {'api.trae.cn', 'api.trae.com.cn'},
                   'qoder': {'openapi.qoder.com.cn'}}[acc['service']]
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme != 'https' or parsed.netloc not in allowed:
            raise Failure('拒绝向非对应的官方 HTTPS 接口发送凭据')
        h = dict(headers, **{'Accept-Encoding': 'identity'})
        data = None
        if payload is not None:
            h['Content-Type'] = 'application/json'
            data = json.dumps(payload).encode()
        req = urllib.request.Request(url, data=data, headers=h, method='POST' if data is not None else 'GET')

        for attempt in range(1, attempts + 1):
            rate_limited = False
            try:
                with self.opener.open(req, timeout=self.timeout) as response:
                    status = response.status
                    raw = response.read(1048577)
                if status != 200:
                    raise HttpFailure(status)
                if len(raw) > 1048576:
                    raise Failure('接口响应超过大小限制')
                body = json.loads(raw)
                if not isinstance(body, dict):
                    raise Failure('接口响应结构异常')
                rate_limited = str(body.get('code')) in ('9074', '9004')
                if not rate_limited:
                    if identity:
                        show_identity(body, acc, h)
                    return body
            except urllib.error.HTTPError as exc:
                status = exc.code
                exc.close()
                if status not in (429, 500, 502, 503, 504):
                    raise HttpFailure(status) from None
            except (OSError, ValueError):
                pass
            if attempt < attempts:
                wait = (self.minimum, self.maximum)
                if profile == INCOMING and rate_limited:
                    wait = (60, 90) if attempt > 4 else (25, 45)
                seconds = random.randint(*wait)
                log(f'⚠️ 请求暂未成功，第 {attempt}/{attempts} 次，等待 {seconds} 秒')
                time.sleep(seconds)
        raise Failure('网络、响应解析或服务限流失败，重试已耗尽')


def show_identity(body, acc, headers):
    # 仅展示官方已命名的身份字段；明确的凭据、手机号和设备值始终排除。
    nodes = [(body, False)]
    for key in ('data', 'user', 'user_info', 'Result', 'account'):
        if isinstance(body.get(key), dict):
            nodes.append((body[key], key in ('user', 'user_info', 'account')))
    for node, _ in list(nodes):
        for key in ('user', 'user_info', 'account'):
            child = node.get(key)
            if isinstance(child, dict) and not any(child is item for item, _ in nodes):
                nodes.append((child, True))
    secrets = {str(acc.get(key) or '') for key in ('token', 'refresh_token', 'machine_id')}
    secrets.update(obj(acc.get('device')).get(key, '') for key in ('machineToken', 'machineCode', 'machineType'))
    secrets.update(value for key, value in headers.items()
                   if any(part in key.lower() for part in ('device-id', 'sessionid', 'market-user-id')))
    private_fields = {'phone', 'phone_number', 'phonenumber', 'mobile', 'mobile_number', 'mobilenumber',
                      'cookie', 'token', 'access_token', 'accesstoken', 'refresh_token', 'refreshtoken',
                      'session', 'sessionid', 'session_id', 'machineid', 'machine_id', 'deviceid', 'device_id'}
    secrets.update(str(value) for node, _ in nodes for key, value in node.items()
                   if key.lower() in private_fields and type(value) in (str, int))
    for node, is_user in nodes:
        fields = ('nickname', 'username', 'display_name', 'displayName', 'public_uid', 'uid')
        if is_user:
            fields += ('name', 'id')
        for key in fields:
            value = node.get(key)
            if type(value) not in (str, int) or not str(value):
                continue
            text = str(value)
            if any(secret and (text == secret or len(secret) >= 8 and secret in text) for secret in secrets):
                continue
            if key not in ('uid', 'id', 'public_uid') and re.search(
                    r'(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)|\+[\d -]{10,20}', text):
                continue
            if re.search(r'(?i)(?:bearer|cloud-ide-jwt)\s+|eyJ[\w-]+\.[\w-]+\.[\w-]+', text):
                continue
            log(f'官方账号身份 {key}: {json.dumps(value, ensure_ascii=False)}')
            return


def valid_code(value, allowed):
    return type(value) in (int, str) and value in allowed


def state_envelope_ok(body, allowed=(0, 200, '0', '200')):
    """Permit bare state objects. Explicit errors cannot be overridden."""
    status = str(body.get('status', '')).strip().lower()
    return (
        ('code' not in body or valid_code(body['code'], allowed))
        and ('success' not in body or body['success'] is True)
        and status not in {'error', 'failed', 'failure', 'denied', 'unauthorized', 'forbidden'}
        and not re.fullmatch(r'[45][0-9]{2}', status)
        and not body.get('error')
    )


def business_ok(body):
    return state_envelope_ok(body) and (
        'code' in body or body.get('success') is True or body.get('status') == 'success'
    )


def already(body):
    message = body.get('message') or body.get('msg') or ''
    return isinstance(message, str) and re.fullmatch(
        r'(?:您)?(?:今日|今天)?已(?:经)?签到(?:[，, ]请勿重复签到)?[。！! ]*',
        message.strip(),
    ) is not None


def _seeded_stream(seed: str, salt: str, nbytes: int) -> bytes:
    """确定性字节流: SHA256(f"{salt}:{seed}" || counter_be32) 连续拼接。"""
    data = f"{salt}:{seed}".encode("utf-8")
    out = b""
    i = 0
    while len(out) < nbytes:
        out += hashlib.sha256(data + struct.pack(">I", i)).digest()
        i += 1
    return out[:nbytes]


def _trae_device_digits(n: int, seed: str) -> str:
    return "".join(str(b % 10) for b in _seeded_stream(seed, "devid", n + 1)[:n])


def _trae_device_hex(n: int, seed: str) -> str:
    return _seeded_stream(seed, "sess", (n + 1) // 2).hex()[:n]


def _trae_market_uuid(seed: str) -> str:
    bs = bytearray(_seeded_stream(seed, "market", 16))
    bs[6] = (bs[6] & 0x0F) | 0x40   # UUID v4 版本位
    bs[8] = (bs[8] & 0x3F) | 0x80   # RFC 4122 variant 位
    h = bs.hex()
    return f"{h[0:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"


def trae_device_identity(user_id: str) -> dict:
    """按 user_id 确定性派生一套稳定的伪设备身份(trae-mate gen 2 算法)。

    同一 user_id 永远得到同一套标识,服务端按设备维度记账也保持稳定。
    测试向量(user_id="1234567890123456"): device_id=413174708280782,
    session_id=fbabf7aa1e173b90385c623e1ec49157860cc07a4b01f53f7ca141b17d876eae,
    market_user_id=746608f9-7f37-4960-b4c7-8553cec6d366。
    """
    return {
        "device_id": _trae_device_digits(15, user_id),
        "market_user_id": _trae_market_uuid(user_id),
        "session_id": _trae_device_hex(64, user_id),
    }


def build_trae_headers(token: str, user_id: str) -> dict:
    """Trae 签到接口的完整请求头(逆向自 trae-mate checkin.rs)。

    旧版只带 x-device-id 等零星头,领取接口常返回 9074 限流;
    完整的客户端伪装头 + 稳定伪设备身份是稳定领取的关键。
    x-request-id / x-tt-trace-id 每次请求刷新。
    """
    dev = trae_device_identity(user_id or "")
    return {
        "authorization": f"Cloud-IDE-JWT {token}",
        "accept": "*/*",
        "accept-encoding": "gzip, deflate",
        "accept-language": "zh-CN",
        "content-type": "application/json",
        "user-agent": "VSCode 1.107.1 (TRAE SOLO CN)",
        "x-market-client-id": "VSCode 1.107.1",
        "x-market-user-id": dev["market_user_id"],
        "x-user-region": "CN",
        "x-device-id": dev["device_id"],
        "x-lgw-req-sdk-type": "3",
        "package-type": "stable_cn",
        "x-lscbd-aid": "787976",
        "x-lscbd-platform": "windows",
        "app-version": "0.1.45",
        "x-tt-trace-id": "00-" + uuid.uuid4().hex[:16] + "-01",
        "vscode-sessionid": dev["session_id"],
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "no-cors",
        "sec-fetch-site": "none",
        "x-request-id": str(uuid.uuid4()),
    }



def headers(acc):
    if acc['service'] == 'trae':
        h = build_trae_headers(acc['token'], acc['uid'])
        h['x-user-region'] = acc.get('region', 'CN')
        return h
    h = {'Authorization': 'Bearer ' + acc['token'], 'Accept': 'application/json'}
    if acc['service'] == 'qoder':
        h.update({'User-Agent': 'Qoder/claim', 'Cosy-ClientType': '10',
                  'Cosy-MachineOS': 'x86_64_windows', 'Cosy-MachineHostname': 'pc',
                  'Cosy-MachineId': acc['machine_id']})
        for key in ('machineToken', 'machineCode', 'machineType'):
            h['Cosy-' + key[0].upper() + key[1:]] = acc['device'][key]
    return h


def env_lines(name):
    return [line.strip() for line in os.environ.get(name, '').splitlines() if line.strip()]


def service_set(value):
    services = {part.strip() for part in value.split(',')}
    if not services <= SERVICES:
        raise Failure('产品筛选须为 workbuddy、trae、qoder 的逗号分隔列表')
    return services


def inputs():
    args = sys.argv[1:]
    help_requested = any(arg in ('--help', '-h') for arg in args)
    services = SERVICES.copy()
    for arg in args:
        if arg.startswith('--services='):
            services = service_set(arg.split('=', 1)[1])
        elif arg not in ('--no-trae', '--no-qoder', '--help', '-h'):
            raise Failure('不支持该参数；停领及渠道用账号 JSON 设置，凭据导出已禁用')
    for service in ('trae', 'qoder'):
        if f'--no-{service}' in args:
            services.discard(service)
    return services, help_requested


def configured_accounts():
    groups = {profile: env_lines(profile) for profile in (CANONICAL, INCOMING)}
    rows = [(profile, line, None) for profile, lines in groups.items() for line in lines]
    legacy = os.environ.get('AI_IDE_LEGACY_PROFILE', '').strip()
    if legacy and legacy not in ('ai-ide', 'ai-checkin'):
        raise Failure('AI_IDE_LEGACY_PROFILE 只能为 ai-ide 或 ai-checkin')
    if not legacy:
        if rows:
            return rows
        old_state = os.environ.get('CHECKIN_REFRESH_STATE', '').strip()
        use_incoming = (old_state or enabled('AI_CHECKIN_DRY_RUN')
                        or os.environ.get('WORKBUDDY_DOMAIN') == 'www.codebuddy.com')
        canonical_state = enabled('CHECKIN_REFRESH') or os.environ.get('CHECKIN_STATE_FILE')
        legacy = 'ai-checkin' if use_incoming and not canonical_state else 'ai-ide'
    profile = INCOMING if legacy == 'ai-checkin' else CANONICAL
    if groups[profile]:
        return rows
    for service, token_env, uid_env in (
            ('workbuddy', 'WORKBUDDY_ACCESS_TOKEN', 'WORKBUDDY_UID'),
            ('trae', 'TRAE_TOKEN', 'TRAE_USER_ID')):
        tokens = env_lines(token_env)
        raw_uids = os.environ.get(uid_env, '').splitlines()
        if profile == CANONICAL and raw_uids and len(raw_uids) != len(tokens):
            rows.append((profile, None, f'{uid_env} 行数须与令牌一致'))
            continue
        uids = env_lines(uid_env) if profile == INCOMING else raw_uids
        for index, token in enumerate(tokens):
            account = {'service': service, 'token': token}
            if index < len(uids) and uids[index].strip():
                account['uid'] = uids[index].strip()
            if service == 'trae':
                account['region'] = os.environ.get('TRAE_REGION', 'CN')
            rows.append((profile, json.dumps(account), None))
    return rows


def valid_string(value):
    return (isinstance(value, str) and bool(value.strip())
            and not re.search(r'[\x00\r\n\ud800-\udfff]', value))


def parse_account(line, profile, domain, use_both_profiles):
    try:
        acc = json.loads(line)
    except (ValueError, TypeError, RecursionError):
        raise Failure('账号必须为单行 JSON 对象') from None
    if not isinstance(acc, dict):
        raise Failure('账号必须为单行 JSON 对象')
    service = acc.get('service')
    if not isinstance(service, str) or service not in SERVICES:
        raise Failure('账号 service 无效')
    if not valid_string(acc.get('token')):
        raise Failure('账号 token 缺失或字符无效')
    if 'excluded' in acc and not isinstance(acc['excluded'], bool):
        raise Failure('excluded 必须为布尔值')
    stopped = acc.get('excluded') is True
    for key in ('uid', 'user_id', 'region', 'machine_id', 'refresh_token'):
        if key in acc and (not isinstance(acc[key], str) or any(c in acc[key] for c in '\r\n\x00')):
            if not stopped or key == 'region':
                raise Failure('账号字段类型或字符无效')
            del acc[key]
    if service == 'workbuddy':
        if domain not in WB_DOMAINS:
            raise Failure('WORKBUDDY_DOMAIN 仅允许官方 CodeBuddy 域名')
        if profile == CANONICAL and domain != 'www.codebuddy.cn' and not use_both_profiles:
            raise Failure('AI_IDE_ACCOUNTS 的 WorkBuddy 仅支持官方 www.codebuddy.cn')
        acc['domain'] = 'www.codebuddy.cn' if profile == CANONICAL else domain
    elif service == 'trae':
        if acc.get('uid') and acc.get('user_id') and acc['uid'] != acc['user_id']:
            if not stopped:
                raise Failure('Trae 同一行的 uid 与 user_id 不一致')
            acc['uid'] = ''  # 停领仍可靠匹配同范围内完全相同的令牌。
        else:
            acc['uid'] = acc.get('uid') or acc.get('user_id') or jwt_uid(acc['token'])
        if not stopped and not valid_string(acc['uid']):
            raise Failure('Trae 需要同账号 uid 或 user_id')
        acc.setdefault('region', 'CN')
        if profile == INCOMING and acc['region'] != 'CN':
            raise Failure('AI_CHECKIN_ACCOUNTS 的 Trae 接口仅支持 CN')
    elif not stopped and (not valid_string(acc.get('machine_id')) or
                          not all(valid_string(obj(acc.get('device')).get(key)) for key in
                                  ('machineToken', 'machineCode', 'machineType'))):
        raise Failure('Qoder 缺少同账号的完整 Cosy 设备请求头字段')
    if not stopped:
        expiry(acc, profile)
    return acc


def account_keys(acc):
    service = acc['service']
    scope = (service, acc.get('domain', ''), acc.get('region', '') if service == 'trae' else '')
    keys = {(*scope, 'token', acc['token'])}
    if service != 'workbuddy' and acc.get('refresh_token'):
        keys.add((*scope, 'refresh', acc['refresh_token']))
    # 同时用本人配置的 UID 和令牌中的账号字段交叉确认 Trae 账号。
    if service == 'trae' and acc['uid'] and acc['uid'] == jwt_uid(acc['token']):
        keys.add((*scope, 'uid', acc['uid']))
    return keys


def state_config(profile):
    if profile == INCOMING:
        value = os.environ.get('CHECKIN_REFRESH_STATE', '').strip()
        return value, bool(value)
    return os.environ.get('CHECKIN_STATE_FILE', ''), enabled('CHECKIN_REFRESH')


def cache_key(acc, profile):
    if profile == CANONICAL:
        material = acc['service'] + '\0' + acc['token']
    else:
        material = acc['service'] + ':' + (acc.get('refresh_token') or acc['token'])
    return hashlib.sha256(material.encode()).hexdigest()


class CredentialState:
    def __init__(self, value):
        self.path = Path(value).expanduser() if value else None

    def load(self):
        if self.path is None:
            return {}
        try:
            fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            raise Failure('无法安全读取私有凭据缓存') from None
        with os.fdopen(fd, encoding='utf-8') as handle:
            info = os.fstat(handle.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.getuid():
                raise Failure('凭据缓存须为当前用户拥有的普通私有文件，权限应为 0600')
            try:
                cache = json.load(handle)
            except (ValueError, OSError, RecursionError):
                raise Failure('凭据缓存格式无效') from None
        if not isinstance(cache, dict):
            raise Failure('凭据缓存格式无效')
        return cache

    @contextlib.contextmanager
    def transaction(self):
        if self.path is None:
            raise Failure('续期必须指定 CHECKIN_STATE_FILE 保存轮换凭据')
        lock = Path(str(self.path) + '.lock')
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except OSError:
            raise Failure('续期缓存锁不可用，请检查路径或其他运行实例') from None
        temporary = None
        try:
            os.close(fd)
            cache = self.load()
            # 续期前确认目录允许创建私有文件，降低轮换后无法保存的风险。
            fd, temporary = tempfile.mkstemp(prefix='.checkin-', dir=self.path.parent)
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                yield cache
                json.dump(cache, handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        except OSError:
            raise Failure('无法保存私有凭据缓存') from None
        finally:
            if temporary is not None:
                Path(temporary).unlink(missing_ok=True)
            lock.unlink(missing_ok=True)


def apply_cache(acc, cache, key, profile):
    if key not in cache:
        return
    data = cache[key]
    if not isinstance(data, dict) or not valid_string(data.get('token')):
        raise Failure('账号凭据缓存格式无效')
    if 'refresh_token' in data and not valid_string(data['refresh_token']):
        raise Failure('账号缓存中的刷新凭据无效')
    if acc['service'] == 'trae':
        cached_uid = jwt_uid(data['token'])
        if cached_uid and cached_uid != acc['uid']:
            raise Failure('缓存的 Trae 账号不一致')
    acc.update({name: data[name] for name in ('token', 'refresh_token', 'expires_at') if name in data})
    if 'expires_at' not in data and profile == INCOMING:
        acc.pop('expires_at', None)
    expiry(acc, profile)


def refresh_reason(acc, profile, allow, force):
    if acc['service'] == 'workbuddy':
        return 'WorkBuddy 使用本人客户端更新令牌'
    if not acc.get('refresh_token'):
        return '未提供刷新凭据'
    exp = expiry(acc, profile)
    threshold = 86400 if acc['service'] == 'trae' else 3 * 86400
    if not force and exp is not None and exp - time.time() > threshold:
        return '有效期未达到续期阈值'
    return '' if allow else '本账号来源未启用续期'


def refresh(client, acc, profile, store, key, allow, force=False):
    reason = refresh_reason(acc, profile, allow, force)
    if reason:
        return 'skipped', reason
    before = (acc['token'], acc['refresh_token'])
    with store.transaction() as cache:
        apply_cache(acc, cache, key, profile)
        if (acc['token'], acc['refresh_token']) != before:
            return 'already_complete', '已加载其他运行实例保存的续期凭据'
        if acc['service'] == 'trae':
            body = client.request(acc, profile, TRAE_EXCHANGE_URL, {'Accept': 'application/json'}, {
                'ClientID': TRAE_CLIENT_ID, 'RefreshToken': acc['refresh_token'],
                'ClientSecret': '-', 'UserID': ''}, identity=False)
            data, result = obj(body.get('data')), obj(body.get('Result'))
            token = result.get('Token') or data.get('access_token') or data.get('token')
            rt = result.get('RefreshToken') or data.get('refresh_token')
            new_uid = jwt_uid(token) if valid_string(token) else ''
            if new_uid and new_uid != acc['uid']:
                raise Failure('续期账号不一致')
        else:
            h = headers(acc)
            h.pop('Authorization', None)
            body = client.request(acc, profile, QODER_BASE + '/api/v1/deviceToken/refresh', h,
                                  {'refresh_token': acc['refresh_token']}, identity=False)
            data = body.get('data') if isinstance(body.get('data'), dict) else body
            token = data.get('device_token') or data.get('token') or data.get('accessToken') or data.get('access_token')
            rt = data.get('refresh_token') or data.get('refreshToken')
        if (not state_envelope_ok(body) or obj(body.get('ResponseMetadata')).get('Error')
                or not valid_string(token) or rt and not valid_string(rt)):
            raise Failure('续期响应未确认有效令牌')
        acc.update(token=token, refresh_token=rt or acc['refresh_token'])
        if acc['service'] == 'qoder' or profile == INCOMING:
            acc['expires_at'] = data.get('expires_at') or data.get('expiresAt') or ''
        cache[key] = {name: acc[name] for name in ('token', 'refresh_token', 'expires_at') if name in acc}
    return 'success', '已安全保存轮换凭据'


def reward_fields(data, fields):
    return '，'.join(f'{label} {value:g}' for key, label in fields
                    if (value := numeric(data.get(key))) is not None)


def confirm_claim(write, interpret, read_back):
    try:
        response = write()
    except HttpFailure as exc:
        if exc.status not in (408, 429, 500, 502, 503, 504):
            raise
    except Failure:
        pass
    else:
        result = interpret(response)
        if result is not None:
            return result
    result = read_back()
    if result is None:
        raise Failure('提交结果未确认，已停止重复领取')
    return result


def workbuddy(client, acc, profile):
    base = f'https://{acc["domain"]}/v2/billing/meter/'
    fields = (('credit', '积分'), ('streak_days', '连续天数'))
    allowed = (0, '0')

    def read_status(attempts):
        body = client.request(acc, profile, base + 'checkin-status', headers(acc), {}, attempts)
        data = obj(body.get('data'))
        if (
            not state_envelope_ok(body, allowed) or type(data.get('today_checked_in')) is not bool
            or profile == INCOMING and not valid_code(body.get('code'), allowed)
        ):
            raise Failure('WorkBuddy 签到状态未确认')
        return data

    def interpret(body):
        code = body.get('code')
        if valid_code(code, (10001, '10001')) or already(body):
            # A business error alone does not establish that today's check-in exists.
            return None
        eligible_codes = allowed if profile == INCOMING else (0,)
        if state_envelope_ok(body, eligible_codes) and valid_code(code, eligible_codes):
            return 'success', 'WorkBuddy 签到领取成功', reward_fields(obj(body.get('data')), fields)
        return None

    def read_back():
        data = read_status(1)
        if data['today_checked_in']:
            return 'already_complete', '回读确认今日已签到', reward_fields(data, fields)
        return None

    data = read_status(client.workbuddy_attempts)
    if data['today_checked_in']:
        return 'already_complete', '今日已签到', reward_fields(data, fields)
    log('WorkBuddy 状态确认今日待签到')
    return confirm_claim(
        lambda: client.request(acc, profile, base + 'daily-checkin', headers(acc), {}),
        interpret, read_back,
    )


def trae(client, acc, profile):
    base = TRAE_BASE + '/trae/api/v2/ug/checkin_credits/'
    fields = (('credits', '积分'), ('extra_credits', '额外积分'))

    def read_status(attempts):
        body = client.request(acc, profile, base + 'status', headers(acc), {}, attempts)
        if not state_envelope_ok(body):
            raise Failure('Trae 状态接口返回业务错误')
        return body

    def interpret(body):
        if not already(body) and business_ok(body):
            return 'success', 'Trae 签到领取成功', reward_fields(body, fields)
        return None

    def read_back():
        body = read_status(1)
        if body.get('checked_in') is True:
            return 'already_complete', '回读确认今日已签到', reward_fields(body, fields)
        return None

    body = read_status(client.trae_attempts)
    if body.get('checked_in') is True:
        return 'already_complete', '今日已签到', reward_fields(body, fields)
    if body.get('enable') is False:
        return 'skipped', '官方确认签到活动未开启'
    if body.get('checked_in') is not False:
        raise Failure('Trae 签到状态无法确认')
    log('Trae 状态确认待领取签到积分')
    return confirm_claim(
        lambda: client.request(acc, profile, base + 'claim', headers(acc), {}),
        interpret, read_back,
    )


def credits(client, acc, profile):
    h = headers(acc) if profile == CANONICAL else {'authorization': 'Cloud-IDE-JWT ' + acc['token']}
    body = client.request(acc, profile, TRAE_BASE + '/trae/api/v2/pay/ide_user_ent_usage', h,
                          {'require_usage': True, 'req_source': 2})
    packs = body.get('user_entitlement_pack_list')
    if not state_envelope_ok(body) or not isinstance(packs, list):
        raise Failure('Trae 可选积分查询未完成')
    total, expires = 0.0, []
    for pack in packs:
        if not isinstance(pack, dict):
            raise Failure('Trae 积分列表格式无效')
        limit = obj(obj(pack.get('entitlement_base_info')).get('quota')).get('credits_limit')
        if limit is not None:
            amount = float(limit) - float(obj(pack.get('usage')).get('credits_amount') or 0)
            if not math.isfinite(amount):
                raise Failure('Trae 积分数值无效')
            total += max(0, amount)
        exp = numeric(pack.get('expire_time'))
        if exp is not None and exp > time.time() and (limit is not None or profile == INCOMING):
            expires.append(exp)
    if not math.isfinite(total):
        raise Failure('Trae 积分总额无效')
    suffix = '，最早到期 ' + time.strftime('%Y-%m-%d', time.localtime(min(expires))) if expires else ''
    return 'success', f'剩余积分 {total:g}{suffix}'


def qoder_campaigns(response):
    campaigns = response.get('campaigns')
    if not state_envelope_ok(response) or not isinstance(campaigns, list):
        raise Failure('Qoder 积分活动列表未通过业务校验')
    return [item for item in campaigns if isinstance(item, dict)
            and item.get('actionType') == 'CLAIM_BENEFIT'
            and obj(item.get('benefit')).get('kind') == 'CREDITS']


def qoder(client, acc, profile, on_unauthorized):
    url = QODER_BASE + '/sash/api/v1/me/campaigns'
    try:
        body = client.request(acc, profile, url, headers(acc), attempts=3)
    except HttpFailure as exc:
        if exc.status != 401 or not on_unauthorized():
            raise
        body = client.request(acc, profile, url, headers(acc))
    benefits = qoder_campaigns(body)
    claimed_ids = {str(item.get('campaignId')) for item in benefits if item.get('claimStatus') == 'CLAIMED'}
    claimable = [item for item in benefits if item.get('claimStatus') == 'CLAIMABLE'
                 and str(item.get('campaignId')) not in claimed_ids]
    log(f'Qoder 积分活动状态：可领取 {len(claimable)} 项，已领取 {len(claimed_ids)} 项')
    if not claimable:
        if claimed_ids:
            return 'already_complete', f'已有 {len(claimed_ids)} 项积分活动领取'
        raise Failure('官方未下发可领取或已领取的积分签到活动')

    confirmed, replayed, failures, rewards = 0, 0, 0, []
    attempted = set()
    for index, item in enumerate(claimable, 1):
        try:
            cid = item.get('campaignId')
            if type(cid) not in (str, int) or not str(cid) or str(cid) in ('.', '..'):
                raise Failure('活动编号无效')
            cid = str(cid)
            if cid in attempted:
                continue
            attempted.add(cid)
            path = url + '/' + urllib.parse.quote(cid, safe='') + '/claim'

            def interpret(body):
                data = obj(body.get('data')) if 'data' in body else body
                if not state_envelope_ok(body):
                    return None
                if data.get('replayed') is True:
                    return 'already_complete', data
                if data.get('status') == 'CLAIMED':
                    return 'success', data
                return None

            def read_back():
                status = client.request(acc, profile, url, headers(acc))
                if any(str(row.get('campaignId')) == cid and row.get('claimStatus') == 'CLAIMED'
                       for row in qoder_campaigns(status)):
                    return 'already_complete', {}
                return None

            outcome, data = confirm_claim(
                lambda: client.request(acc, profile, path, headers(acc), {}), interpret, read_back,
            )
            if outcome == 'already_complete':
                replayed += 1
                log(f'☑️ 积分活动 {index}/{len(claimable)} 已确认领取')
                continue
            confirmed += 1
            amount = numeric(obj(data.get('benefit')).get('amount'))
            if amount is None:
                amount = numeric(obj(item.get('benefit')).get('amount'))
            if amount is not None:
                rewards.append(amount)
            log(f'✅ 积分活动 {index}/{len(claimable)} 领取成功')
        except Failure as exc:
            failures += 1
            log(f'❌ 积分活动 {index}/{len(claimable)} 领取失败：{exc}')
    progress = f'新领取 {confirmed} 项，已确认领取 {replayed} 项，失败 {failures} 项'
    if rewards:
        progress += f'，已知新领积分 {sum(rewards):g}'
    result = 'failed' if failures else 'success' if confirmed else 'already_complete'
    return result, progress


class AccountRun:
    def __init__(self, index, profile):
        self.index = index
        self.profile = profile
        self.started = time.monotonic()
        self.service = '未知'
        self.account = None
        self.parameter_failed = False
        self.skip_reason = ''
        self.results = {}
        self.stage_number = 0

    def stage(self, task, operation):
        self.stage_number += 1
        number = self.stage_number
        began = time.monotonic()
        log(f'账号 {self.index} | 阶段 {number} {task} 开始')
        try:
            outcome, *parts = operation()
            detail = '，'.join(part for part in parts if part)
        except Failure as exc:
            outcome, detail = 'failed', str(exc)
        except Exception:
            outcome, detail = 'failed', '执行异常，敏感详情已隐藏'
        # Qoder 遇到会话失效时可在查询阶段内执行一次受本组策略控制的续期。
        self.results.setdefault(task, []).append((outcome, detail))
        log(f'{ICONS[outcome]} 账号 {self.index} | 阶段 {number} {task}，{detail}，耗时 {time.monotonic()-began:.2f} 秒')
        return outcome

    def record(self, result):
        stats = {key: sum(outcome == key for values in self.results.values() for outcome, _ in values)
                 for key in COUNTS}
        total = sum(stats.values())
        elapsed = round(time.monotonic() - self.started, 2)
        log(f'账号 {self.index} 统计：任务 {total}，成功 {stats["success"]}，已完成 {stats["already_complete"]}，'
            f'跳过 {stats["skipped"]}，失败 {stats["failed"]}，耗时 {elapsed:.2f} 秒，结果 {result}')
        return {'account': self.index, 'service': self.service, 'source': self.profile, 'status': result,
                'steps': {'total': total, 'success': stats['success'], 'alreadyComplete': stats['already_complete'],
                          'skipped': stats['skipped'], 'failure': stats['failed']},
                'elapsedSeconds': elapsed}


def configure_run(run, line, error, selection_error, domain, both):
    def check_parameters():
        if error:
            raise Failure(error)
        run.account = parse_account(line, run.profile, domain, both)
        run.service = run.account['service']
        if selection_error:
            raise Failure(selection_error)
        return 'success', f'{run.service} 参数检查通过'

    run.parameter_failed = run.stage(PARAMETERS, check_parameters) == 'failed'


def grouped_runs(runs):
    groups, by_identity = {}, {}
    for run in runs:
        if run.account is None:
            continue
        keys = account_keys(run.account)
        matches = {by_identity[key] for key in keys if key in by_identity}
        group_id = min(matches, default=run.index)
        members = [run]
        for match in sorted(matches):
            group_keys, group_members = groups.pop(match)
            keys.update(group_keys)
            members.extend(group_members)
        groups[group_id] = keys, members
        by_identity.update(dict.fromkeys(keys, group_id))
    return [sorted(groups[group_id][1], key=lambda run: run.index) for group_id in sorted(groups)]


def pick_credentials(runs, dry):
    recoverable = None
    first_error = None
    for run in runs:
        acc = dict(run.account)
        value, allow = state_config(run.profile)
        store = CredentialState(value)
        key = cache_key(acc, run.profile)
        try:
            if not dry:
                apply_cache(acc, store.load(), key, run.profile)
            reason = refresh_reason(acc, run.profile, allow, False)
            if not reason and store.path is None:
                raise Failure('续期必须指定 CHECKIN_STATE_FILE 保存轮换凭据')
            exp = expiry(acc, run.profile)
            if exp is None or exp > time.time() or dry:
                return run, (acc, store, key, allow, '')
            if recoverable is None and not reason:
                recoverable = run, (acc, store, key, allow, '')
            if first_error is None:
                first_error = run, (acc, store, key, allow, '令牌已过期，请重新获取本人客户端凭据或启用安全续期')
        except Failure as exc:
            if first_error is None:
                first_error = run, (acc, store, key, allow, str(exc))
    return recoverable or first_error


def plan_runs(runs, selected, dry):
    plans = {}
    for group in grouped_runs(runs):
        if any(run.account.get('excluded') is True for run in group):
            for run in group:
                run.skip_reason = '同一服务账号已明确停领'
            continue
        eligible = []
        for run in group:
            if run.parameter_failed:
                continue
            if run.service not in selected.get(run.profile, set()):
                run.skip_reason = '产品未选择'
            else:
                eligible.append(run)
        if not eligible:
            continue
        chosen, plan = pick_credentials(eligible, dry)
        plans[chosen.index] = plan
        for run in eligible:
            if run is not chosen:
                run.skip_reason = f'与账号 {chosen.index} 为同一服务账号，由可用配置执行'
    return plans


def run_account(run, plan, client):
    if run.parameter_failed:
        return 'failed'
    task = BUSINESS_TASKS[run.service]
    if run.skip_reason:
        run.stage(task, lambda: ('skipped', run.skip_reason))
        return 'skipped'
    profile = run.profile
    acc, store, key, allow, preparation_error = plan

    def prepare():
        if preparation_error:
            raise Failure(preparation_error)
        if client.dry:
            reason = refresh_reason(acc, profile, allow, False)
            return 'skipped', reason or '本账号来源已启用续期（预演不读写）'
        outcome = refresh(client, acc, profile, store, key, allow)
        exp = expiry(acc, profile)
        if exp is not None:
            days = (exp - time.time()) / 86400
            log(f'账号 {run.index} 令牌剩余 {days:.1f} 天')
            if days <= 0:
                raise Failure('令牌已过期，请重新获取本人客户端凭据或启用安全续期')
            if run.service == 'workbuddy' and days < 7:
                log(f'⚠️ 账号 {run.index} WorkBuddy 令牌不足七天，请及时更新')
        return outcome

    if run.stage(REFRESH, prepare) == 'failed':
        run.stage(task, lambda: ('skipped', '凭据准备失败'))
        return 'failed'

    if client.dry:
        def plan():
            # 验证 urllib 可编码待发送的请求头，离线不执行请求。
            for value in headers(acc).values():
                try:
                    value.encode('latin-1')
                except UnicodeError:
                    raise Failure('请求头凭据含有无法编码的字符') from None
            return 'skipped', '状态预检和领取仅检查计划，离线不发请求'

        if run.stage(task, plan) == 'failed':
            return 'failed'
        if run.service == 'trae':
            run.stage(CREDITS, lambda: ('skipped', '积分查询仅检查计划，离线不发请求'))
        log('DRY_RUN_OK：仅参数与执行计划通过，不代表真实业务成功')
        return 'success'

    if run.service == 'workbuddy':
        outcome = run.stage(task, lambda: workbuddy(client, acc, profile))
    elif run.service == 'trae':
        outcome = run.stage(task, lambda: trae(client, acc, profile))
        if outcome in ('success', 'already_complete'):
            run.stage(CREDITS, lambda: credits(client, acc, profile))
        else:
            run.stage(CREDITS, lambda: ('skipped', '签到未确认完成，跳过可选积分查询'))
    else:
        def recover():
            if profile != INCOMING or refresh_reason(acc, profile, allow, True):
                return False
            log('Qoder 活动查询认证失效，按本账号来源的设置尝试续期')
            return run.stage(REFRESH, lambda: refresh(client, acc, profile, store, key, allow, True)) in (
                'success', 'already_complete')

        outcome = run.stage(task, lambda: qoder(client, acc, profile, recover))
    return 'already' if outcome == 'already_complete' else outcome


def call_panel(api, title, content):
    notify = api.systemNotify
    payload = {'title': title, 'content': content}
    args = (payload,)
    try:
        signature = inspect.signature(notify)
    except (TypeError, ValueError):
        pass
    else:
        try:
            signature.bind(*args)
        except TypeError:
            args = (title, content)
    result = notify(*args)
    if inspect.isawaitable(result):
        async def wait():
            return await result
        result = asyncio.run(wait())
    return result is not False


# 青龙的可选通知组件在独立进程中运行，限制耗时并隔离输出。
NOTIFY_WORKER = r"""
import asyncio
import importlib
import importlib.util
import inspect
import json
import os
from pathlib import Path
import sys
title, content = json.load(sys.stdin)

def finish(result):
    if inspect.isawaitable(result):
        async def wait():
            return await result
        result = asyncio.run(wait())
    sys.exit(1 if result is False else 0)

for name in ('QLAPI', 'ql'):
    try:
        module = importlib.import_module(name)
    except ImportError:
        continue
    api = getattr(module, 'QLAPI', module)
    notify = getattr(api, 'systemNotify', None)
    if callable(notify):
        args = ({'title': title, 'content': content},)
        try:
            signature = inspect.signature(notify)
        except (TypeError, ValueError):
            pass
        else:
            try:
                signature.bind(*args)
            except TypeError:
                args = (title, content)
        finish(notify(*args))

try:
    from notify import send
except ImportError:
    pass
else:
    if callable(send):
        finish(send(title, content))
for directory in filter(None, [os.environ.get('QINGLONG_NOTIFY_DIR', ''), '/ql/data/scripts', '/ql/scripts']):
    path = Path(directory) / 'notify.py'
    if path.is_file():
        sys.path.insert(0, str(path.parent))
        spec = importlib.util.spec_from_file_location('_qinglong_notify', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if callable(getattr(module, 'send', None)):
            finish(module.send(title, content))
sys.exit(3)
"""


def notify_summary(content, dry, help_requested):
    if dry or help_requested:
        return '已生成摘要，未投递'
    switch = os.environ.get('QINGLONG_NOTIFY', 'auto').strip().lower()
    selectors = os.environ.get('QINGLONG_NOTIFY_SCRIPTS')
    names = {CATALOG, INCOMING_CATALOG, 'ai_ide.py', 'ai.py', 'checkin.py', Path(__file__).name}
    names.update('scripts/' + name for name in list(names) if name.endswith('.py'))
    names.update(Path(name).stem for name in list(names) if name.endswith('.py'))
    for root in (Path('/ql/data/scripts'), Path('/ql/scripts')):
        try:
            names.add(Path(__file__).absolute().relative_to(root).as_posix())
        except ValueError:
            pass
    listed = selectors is not None and any(
        fnmatch.fnmatch(name.lower(), pattern.lower())
        for pattern in re.split(r'[,;\s]+', selectors) if pattern for name in names)
    if switch in FALSE or (selectors is not None and not listed) or not (switch in TRUE or switch == 'auto' and listed):
        return '已按全局开关或脚本选择策略关闭'

    def worker(command, data=None):
        return subprocess.run(command, input=data, text=True, env=notify_env, cwd=script_directory,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30).returncode

    private_names = {CANONICAL, INCOMING, 'WORKBUDDY_ACCESS_TOKEN', 'WORKBUDDY_UID', 'TRAE_TOKEN',
                     'TRAE_USER_ID', 'CHECKIN_REFRESH_STATE', 'CHECKIN_STATE_FILE'}
    notify_env = {key: value for key, value in os.environ.items() if key not in private_names}
    script_directory = str(Path(__file__).absolute().parent)
    try:
        api = globals().get('QLAPI')
        if callable(getattr(api, 'systemNotify', None)):
            with open(os.devnull, 'w') as quiet, contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
                sent = call_panel(api, TITLE, content)
            return '已调用 QLAPI.systemNotify' if sent else '通知失败，保留业务退出码'
        data = json.dumps([TITLE, content], ensure_ascii=True)
        result = worker([sys.executable, '-c', NOTIFY_WORKER], data)
        if result == 0:
            return '已调用青龙通知'
        if result != 3:
            return '通知失败，保留业务退出码'
        for directory in filter(None, (os.environ.get('QINGLONG_NOTIFY_DIR'),
                                       '/ql/data/scripts', '/ql/scripts')):
            path = Path(directory) / 'sendNotify.js'
            if path.is_file():
                script = ("const [title, content] = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                          "Promise.resolve(require(process.argv[1]).sendNotify(title, content))"
                          ".then(v => { if (v === false) process.exitCode = 1; }, () => { process.exitCode = 1; });")
                result = worker(['node', '-e', script, str(path.absolute())], data)
                return '已调用 sendNotify.js' if result == 0 else '通知失败，保留业务退出码'
    except (Exception, SystemExit):
        return '通知失败，保留业务退出码'
    return '通知组件不可用，保留业务退出码'


def summarize(runs, summary):
    details = {}
    first = (f'账号总数 {summary["accounts"]}，新完成 {summary["success"] - summary["already"]}，'
             f'已完成 {summary["already"]}，跳过 {summary["skipped"]}，失败 {summary["failed"]}')
    if summary['mode'] == 'dry-run':
        first = (f'账号总数 {summary["accounts"]}，预演通过 {summary["success"]}，'
                 f'跳过 {summary["skipped"]}，失败 {summary["failed"]}')
    lines = [first]
    for task in TASKS:
        entries = [(run.index, outcome, message) for run in runs for outcome, message in run.results.get(task, ())]
        counts = {key: sum(outcome == key for _, outcome, _ in entries) for key in COUNTS}
        details[task] = counts
        stats = '，'.join(f'{label} {counts[key]}' for key, label in COUNTS.items())
        lines.append(f'{task}：{stats}')
        if task != PARAMETERS or counts['failed']:
            lines.extend(f'账号 {index} {ICONS[outcome]} {message}' for index, outcome, message in entries
                         if task != PARAMETERS or outcome == 'failed')
    return details, lines


def main():
    began = time.monotonic()
    started = time.strftime('%Y-%m-%d %H:%M:%S')
    dry = enabled('CHECKIN_DRY_RUN') or enabled('AI_CHECKIN_DRY_RUN')
    log('=' * 56)
    log(f'{TITLE} | 开始时间 {started}，运行模式 {"断网预演" if dry else "正式执行"}')
    runs, records = [], []
    rows = []
    printed_count = False
    configuration_error = ''
    help_requested = False
    try:
        services, help_requested = inputs()
        if help_requested:
            print(__doc__)
        else:
            rows = configured_accounts()
        log(f'账号数量：{len(rows)}')
        printed_count = True
        if not help_requested:
            if not rows:
                raise Failure('未配置 AI_IDE_ACCOUNTS、AI_CHECKIN_ACCOUNTS 或兼容令牌变量')
            profiles = {profile for profile, _, _ in rows}
            selected, selection_errors = {}, {}
            for profile in profiles:
                name = 'AI_IDE_SERVICES' if profile == CANONICAL else 'AI_CHECKIN_SERVICES'
                value = os.environ.get(name, '').strip()
                try:
                    selected[profile] = services & service_set(value) if value else services
                except Failure:
                    selection_errors[profile] = f'{name} 产品筛选无效'
            client = Client(dry)
            domain = os.environ.get('WORKBUDDY_DOMAIN', 'www.codebuddy.cn')
            for index, (profile, line, input_error) in enumerate(rows, 1):
                log(f'账号 {index}/{len(rows)} | 配置来源 {profile}')
                run = AccountRun(index, profile)
                runs.append(run)
                configure_run(run, line, input_error, selection_errors.get(profile), domain, len(profiles) > 1)
            plans = plan_runs(runs, selected, dry)
            for run in runs:
                try:
                    outcome = run_account(run, plans.get(run.index), client)
                except Exception:
                    task = BUSINESS_TASKS.get(run.service, PARAMETERS)
                    outcome = run.stage(task, lambda: ('failed', '账号执行异常，敏感详情已隐藏'))
                records.append(run.record(outcome))
    except Failure as exc:
        configuration_error = str(exc)
    except Exception:
        configuration_error = '配置或执行初始化失败，敏感详情已隐藏'
    if not printed_count:
        log(f'账号数量：{len(rows)}')
    if configuration_error:
        log(f'❌ 配置错误：{configuration_error}')

    already_count = sum(item['status'] == 'already' for item in records)
    success = already_count + sum(item['status'] == 'success' for item in records)
    failed = sum(item['status'] == 'failed' for item in records)
    skipped = sum(item['status'] == 'skipped' for item in records)
    failed += max(0, len(rows) - len(records)) if configuration_error else 0
    if help_requested and not configuration_error:
        status = 'help'
    elif configuration_error:
        status = 'configuration-error'
    elif failed:
        status = 'partial-failure' if success else 'failure'
    elif not success:
        status = 'skipped'
    else:
        status = 'dry-run' if dry else 'success'
    code = int(status not in ('help', 'dry-run', 'success', 'skipped'))
    summary = {'applicationKey': 'ai-ide', 'mode': 'dry-run' if dry else 'live', 'accounts': len(rows),
               'success': success, 'already': already_count, 'failed': failed, 'failure': failed,
               'skipped': skipped, 'results': records, 'configurationError': bool(configuration_error),
               'status': status, 'startTime': started, 'exitCode': code}
    details, lines = summarize(runs, summary)
    summary['task_details'] = details
    summary['steps'] = {key: sum(item['steps'][key] for item in records)
                        for key in ('total', 'success', 'alreadyComplete', 'skipped', 'failure')}
    status_text = {'help': '帮助', 'configuration-error': '配置错误', 'partial-failure': '部分失败',
                   'failure': '失败', 'skipped': '全部跳过', 'dry-run': '预演通过', 'success': '业务已确认'}[status]
    lines.append(f'最终状态 {status_text}，退出码 {code}')
    if configuration_error:
        lines.append(configuration_error)
    log('-' * 56)
    for line in lines:
        log(line)
    summary['notification'] = notify_summary('\n'.join(lines), dry, help_requested)
    summary['finishTime'] = time.strftime('%Y-%m-%d %H:%M:%S')
    summary['elapsedSeconds'] = round(time.monotonic() - began, 3)
    log(f'结束时间 {summary["finishTime"]}，总耗时 {summary["elapsedSeconds"]:.3f} 秒，通知状态 {summary["notification"]}')
    log(f'最终状态 {status_text}')
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    return code


if __name__ == '__main__':
    sys.exit(main())
