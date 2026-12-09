#!/usr/bin/env python3
# name: 网易大神阴阳师福利
# cron: 23 9 * * *
# SPDX-License-Identifier: MIT
# 上游：Asora1/YYS-Dashen-daily（yys_daily.py）
# https://github.com/Asora1/YYS-Dashen-daily
# 上游版本：81f5382ae770511885502b58f8737404e73e4da2
# qinglong-notification-tasks: 主签到,日加赠,周礼包,月礼包
"""网易大神阴阳师会员日礼包。Python 3.10+，仅使用标准库。"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import asyncio
import builtins
from contextlib import AbstractContextManager, nullcontext, redirect_stderr, redirect_stdout
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
from importlib import import_module, util
import inspect
from io import StringIO
from http.client import HTTPException
from http.cookiejar import Cookie, DefaultCookiePolicy, MozillaCookieJar
from http.cookies import SimpleCookie, CookieError
import json
import os
from pathlib import Path
import re
import socket
import ssl
import sys
import time
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import unquote
from urllib.request import HTTPRedirectHandler, HTTPCookieProcessor, Request, build_opener, HTTPSHandler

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

BASE = 'https://inf-act.ds.163.com'
ACT_INFO = '/v1/act-web/module/common/actInfo'
TASK_INFO = '/v1/act-web/module/task/taskInfo'
DO_TASK = '/v1/act-web/module/task/doActTask'
APPLY_PRIZE = '/v1/act-web/module/task/applyTaskPrize'
PAGE_CONFIG = '/v1/act-web/pageConf/commonAppConfig'
SIGN_INFO = '/v1/web/welfare/reward-bag/xy/get-rewardBag-infos-by-id'
SIGN_APPLY = '/v1/web/welfare/reward/applyReward'
SIGN_PATHS = {SIGN_INFO, SIGN_APPLY}
USER_INFO = '/v1/web/base/mine/userInfo'
SESSION_LOGIN = '/v1/web/base/login'
ACCOUNT_PATHS = {USER_INFO, SESSION_LOGIN}
ALLOWED_PATHS = {ACT_INFO, TASK_INFO, DO_TASK, APPLY_PRIZE, PAGE_CONFIG, *SIGN_PATHS, *ACCOUNT_PATHS}
YYS_PAGE_ID = '6764ebaa0ed0a42837b521b2'
DEFAULT_ACT = '676a5323bd3f414f63550abd'
GIFT_PERIODS = {'daily': ('日礼包', 2), 'weekly': ('周礼包', 3), 'monthly': ('月礼包', 7)}
SCRIPT_DIR = Path(__file__).resolve().parent
BEIJING = timezone(timedelta(hours=8))


class GiftError(Exception):
    exit_code = 5


class ConfigError(GiftError):
    exit_code = 2


class AuthError(GiftError):
    exit_code = 3

    def __init__(self, message: str, business_code=None):
        super().__init__(message)
        self.business_code = business_code


class NetworkError(GiftError):
    exit_code = 4


class BusinessError(GiftError):
    exit_code = 5


class UncertainError(GiftError):
    exit_code = 6


class LockError(GiftError):
    exit_code = 7


def now() -> str:
    return datetime.now(BEIJING).isoformat(timespec='seconds')


def read_cookie(text: str) -> dict[str, str]:
    if not isinstance(text, str) or not text.strip() or '\r' in text or '\n' in text:
        raise ConfigError('cookie 不能为空，也不能包含换行；只粘贴 Cookie 请求头的值。')
    try:
        cookies = SimpleCookie()
        cookies.load(text)
    except CookieError:
        raise ConfigError('Cookie 格式无法识别。') from None
    if not cookies:
        raise ConfigError('Cookie 格式无法识别。')
    return {key: unquote(value.value) for key, value in cookies.items()}


@dataclass(repr=False)
class Config:
    cookie: str = field(repr=False)
    xsrf_token: str = field(repr=False)
    uid: str = field(repr=False)
    device_id: str = field(repr=False)
    activity_id: str = DEFAULT_ACT
    member_level: str = 'V4'
    role_id: str = ''
    server: str = ''
    timeout: float = 20

    @classmethod
    def load(cls, path: Path) -> Config:
        try:
            data = json.loads(path.read_text(encoding='utf-8-sig'))
        except FileNotFoundError:
            raise ConfigError('找不到配置文件；先运行 --init，再填写本机凭证。') from None
        except (OSError, UnicodeError, ValueError, RecursionError):
            raise ConfigError('配置文件无法读取或不是有效 JSON，请检查引号和逗号。') from None
        return cls.from_data(data)

    @classmethod
    def from_data(cls, data: dict) -> Config:
        if not isinstance(data, dict):
            raise ConfigError('账号配置必须是 JSON 对象。')
        for key in ['cookie', 'xsrf_token', 'uid', 'device_id', 'activity_id',
                    'member_level', 'role_id', 'server']:
            if key in data and not isinstance(data[key], str):
                raise ConfigError('配置字段 ' + key + ' 必须是字符串。')
        cookie = data.get('cookie', '').strip()
        values = read_cookie(cookie)
        try:
            cfg = cls(cookie=cookie,
                      xsrf_token=data.get('xsrf_token', '').strip() or values.get('GL-XSRF-TOKEN', ''),
                      uid=data.get('uid', '').strip() or values.get('GOD_UUID', ''),
                      device_id=data.get('device_id', '').strip(),
                      activity_id=data.get('activity_id', DEFAULT_ACT).strip(),
                      member_level=data.get('member_level', 'V4').strip().upper(),
                      role_id=data.get('role_id', '').strip(), server=data.get('server', '').strip(),
                      timeout=float(data.get('timeout', 20)))
        except (ValueError, TypeError):
            raise ConfigError('timeout 必须是 1 至 120 秒的数字。') from None
        for field_name, cookie_name in [('uid', 'GOD_UUID'), ('xsrf_token', 'GL-XSRF-TOKEN')]:
            if cookie_name in values and getattr(cfg, field_name) != values[cookie_name]:
                raise ConfigError(field_name + ' 与 Cookie 不一致；同步更新或留空从 Cookie 读取。')
        for key in ['cookie', 'xsrf_token', 'uid', 'device_id']:
            value = getattr(cfg, key)
            if not value or any(ord(c) < 32 or ord(c) > 126 for c in value):
                raise ConfigError(key + ' 缺失或包含无效字符；请从已登录请求中重新复制。')
        if not re.fullmatch(r'[0-9a-f]{24}', cfg.activity_id):
            raise ConfigError('activity_id 必须是 24 位活动 ID。')
        if not re.fullmatch(r'V[1-7]', cfg.member_level):
            raise ConfigError('member_level 必须为 V1 至 V7。')
        if bool(cfg.role_id) != bool(cfg.server):
            raise ConfigError('role_id 和 server 必须同时填写，或同时留空。')
        if not 1 <= cfg.timeout <= 120:
            raise ConfigError('timeout 必须是 1 至 120 秒。')
        return cfg


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Cookie 只发给固定 API 主机，不允许转发到重定向目标。
        return None


class Client:
    def __init__(self, config: Config, send=None, session_path: Path | None = None):
        self.config = config
        self.session_path = session_path
        self.session_verified = False
        self.cookie_domains = {'.ds.163.com', 'ds.163.com', 'inf.ds.163.com', 'inf-act.ds.163.com'}
        self.cookies = MozillaCookieJar(policy=DefaultCookiePolicy(allowed_domains=list(self.cookie_domains)))
        self.fingerprint = hashlib.sha256(json.dumps(
            [config.cookie, config.uid, config.xsrf_token, config.device_id],
            separators=(',', ':')).encode()).hexdigest()
        seed = SimpleCookie()
        seed.load(config.cookie)
        for name, value in seed.items():
            self.cookies.set_cookie(Cookie(0, name, value.coded_value, None, False,
                                           '.ds.163.com', True, True, '/', True, True,
                                           None, True, None, None, {}))
        self._load_session()
        self.opener = build_opener(NoRedirect(), HTTPCookieProcessor(self.cookies),
                                   HTTPSHandler(context=ssl.create_default_context()))
        self.send = send or self._send

    def _load_session(self):
        if self.session_path is None or not self.session_path.exists():
            return
        try:
            lines = self.session_path.read_text(encoding='utf-8').splitlines()
            if '# yys-config-fingerprint: ' + self.fingerprint not in lines[:3]:
                return  # 手工更新凭证后，不允许旧缓存覆盖新配置。
            self.cookies.clear()
            self.cookies.load(self.session_path, ignore_discard=True, ignore_expires=False)
            if any(c.domain not in self.cookie_domains for c in self.cookies):
                raise ValueError('invalid cookie domain')
        except (OSError, UnicodeError, ValueError):
            raise ConfigError('会话缓存无法读取；移除对应 .session.cookies 文件后重试。') from None

    def _save_session(self):
        if self.session_path is None or not self.session_verified:
            return
        temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.session_path.parent, prefix='.yys-session-',
                                             delete=False) as f:
                temp = Path(f.name)
            self.cookies.save(temp, ignore_discard=True, ignore_expires=False)
            text = temp.read_text(encoding='utf-8')
            first, rest = text.split('\n', 1)
            temp.write_text(first + '\n# yys-config-fingerprint: ' + self.fingerprint + '\n' + rest,
                            encoding='utf-8')
            os.chmod(temp, 0o600)
            os.replace(temp, self.session_path)
        except (OSError, UnicodeError, ValueError):
            raise ConfigError('无法保存会话缓存，请检查配置目录权限。') from None
        finally:
            if temp is not None and temp.exists():
                temp.unlink()

    def _verify_identity(self, result: dict):
        user = result.get('user')
        if not isinstance(user, dict) or str(user.get('uid', '')) != self.config.uid:
            raise AuthError('恢复的登录身份与配置不一致，停止操作。')

    def ensure_session(self, allow_recovery=True) -> dict:
        try:
            result = self.post(USER_INFO, {})
        except AuthError as error:
            if not allow_recovery or error.business_code != 873:
                raise
            # 按官方页面流程恢复一次会话；这不是签到/领奖请求重试。
            self._verify_identity(self.post(SESSION_LOGIN, {}))
            result = self.post(USER_INFO, {})
        self._verify_identity(result)
        self.session_verified = True
        self._save_session()
        return result['user']

    def _send(self, request: Request, timeout: float) -> bytes:
        with self.opener.open(request, timeout=timeout) as response:
            if response.status != 200:
                raise NetworkError('HTTP 状态异常，未自动重试。')
            raw = response.read(2_097_153)
            if len(raw) > 2_097_152:
                raise NetworkError('接口响应超过 2 MiB，无法确认结果。')
            return raw

    def post(self, path: str, payload: dict) -> dict:
        if path not in ALLOWED_PATHS:
            raise ConfigError('请求不在允许的大神接口列表中。')
        text = json.dumps(payload, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
        cfg = self.config
        base = 'https://inf.ds.163.com' if path in SIGN_PATHS | ACCOUNT_PATHS else BASE
        request = Request(base + path, data=text.encode('utf-8'), method='POST')
        self.cookies.add_cookie_header(request)
        values = read_cookie(request.get_header('Cookie', ''))
        token = values.get('GL-XSRF-TOKEN', cfg.xsrf_token)
        uid = values.get('GOD_UUID', cfg.uid)
        if uid != cfg.uid:
            raise AuthError('会话 Cookie 的身份与配置不一致，停止操作。')
        headers = {
            'Content-Type': 'application/json;charset=UTF-8',
            'Accept': 'application/json',
            'User-Agent': 'Mozilla/5.0',
            'Origin': 'https://vip.ds.163.com',
            'Referer': 'https://vip.ds.163.com/',
            'GL-ClientType': '60',
            'GL-DeviceId': cfg.device_id,
            'GL-Uid': uid,
            'GL-X-XSRF-TOKEN': token,
            'GL-CheckSum': hashlib.sha1((text + token).encode('utf-8')).hexdigest(),
        }
        for name, value in headers.items():
            request.add_header(name, value)
        try:
            raw = self.send(request, cfg.timeout)
        except HTTPError as error:
            if error.code in (401, 403):
                raise AuthError('请求被拒绝（HTTP 401/403）；检查登录凭证，也可能是访问限制。') from None
            raise NetworkError('HTTP 请求失败（状态码 ' + str(error.code) + '），未自动重试。') from None
        except (URLError, TimeoutError, socket.timeout, OSError, HTTPException):
            raise NetworkError('网络请求失败或超时，结果可能不明；未自动重试，请下次先查询任务状态。') from None
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeError, RecursionError):
            raise BusinessError('接口返回非 JSON 数据，无法确认结果。') from None
        if not isinstance(data, dict):
            raise BusinessError('接口响应结构异常。')
        code = data.get('code')
        if code in (873, 802, 805):
            raise AuthError('登录或会话校验未通过；若会话恢复仍失败，请重新登录并更新凭证。', code)
        if type(code) is not int or code != 200:
            safe_code = str(code) if type(code) is int else '未知'
            # 不将远端原始 errmsg、响应体或请求凭证写入日志。
            raise BusinessError('接口业务失败，业务码 ' + safe_code + '；没有重复提交。')
        result = data.get('result')
        if not isinstance(result, dict):
            raise BusinessError('接口缺少有效 result，无法确认结果。')
        self._save_session()
        return result


def check_grant(result: dict) -> None:
    grants = result.get('grantPrizeResultList', [])
    if not isinstance(grants, list):
        raise UncertainError('发奖响应结构异常，请先在网页核对结果。')
    if any(not isinstance(g, dict) or g.get('grantStatus') != 200 for g in grants):
        raise BusinessError('服务端返回发奖失败；请在网页检查奖励，不会重复提交。')


def read_tasks(client, payload: dict) -> list[dict]:
    result = client.post(TASK_INFO, payload)
    tasks = result.get('taskList')
    if not isinstance(tasks, list) or any(not isinstance(t, dict) for t in tasks):
        raise BusinessError('任务列表格式异常，停止领取。')
    return tasks


def validate_activity(act: dict, config: Config) -> dict:
    if str(act.get('uid', '')) != config.uid:
        raise AuthError('活动身份未返回或与配置不一致，请检查登录凭证。')
    if (act.get('actEnded') is not False or act.get('appKey') != 'g37'
            or act.get('actId', config.activity_id) != config.activity_id):
        raise BusinessError('活动已结束或不是阴阳师活动，停止领取。')
    role = act.get('actRoleInfo')
    if (not isinstance(role, dict) or not role.get('roleId') or not role.get('server')
            or role.get('appKey', 'g37') != 'g37'):
        raise BusinessError('未找到当前活动绑定角色，请先在福利网页选择角色。')
    if config.role_id and (str(role['roleId']) != config.role_id or str(role['server']) != config.server):
        raise BusinessError('配置角色与活动当前绑定角色不一致；脚本不会自动切换角色。')
    return role


def run_daily(client, config: Config, claim: bool = False) -> dict:
    """会员等级加赠礼包；与主签到分别处理。"""
    return run_member_gift(client, config, 'daily', claim)


def run_member_gift(client, config: Config, period: str, claim: bool = False) -> dict:
    if period not in GIFT_PERIODS:
        raise ConfigError('不支持的会员礼包周期。')
    title, cycle = GIFT_PERIODS[period]
    report = {'time': now(), 'mode': 'claim' if claim else 'check',
              'member_level': config.member_level, 'period': period, 'status': 'not_eligible'}
    act = client.post(ACT_INFO, {'actId': config.activity_id})
    role = validate_activity(act, config)
    modules = act.get('moduleList')
    if not isinstance(modules, list):
        raise BusinessError('活动模块列表异常。')
    ids = list(dict.fromkeys(m['asId'] for m in modules if isinstance(m, dict)
                            and m.get('asType') == 4 and m.get('title') == title
                            and m.get('appKey') == 'g37' and isinstance(m.get('asId'), str)))
    if not ids:
        return report
    payload = {'actId': config.activity_id, 'asIdList': ids, 'asType': 4,
               'appKey': 'g37', 'roleId': str(role['roleId']), 'server': str(role['server'])}
    tasks = read_tasks(client, payload)
    candidates = [t for t in tasks if t.get('asId') in ids and t.get('asType') == 4
                  and t.get('taskCycle') == cycle and t.get('appKey') == 'g37'
                  and t.get('title') == title
                  and isinstance(t.get('bdUserLevels'), list)
                  and config.member_level in t['bdUserLevels']]
    if not candidates:
        return report
    if len(candidates) != 1:
        raise BusinessError('该等级对应多个' + title + '，无法唯一选择，停止领取。')
    task = candidates[0]
    report['task_id'] = task['asId']
    qualified = task.get('hasQualification')
    if type(qualified) is not bool:
        raise UncertainError('任务资格状态缺失，停止操作。')
    if not qualified:
        return report
    if task.get('alreadyGot') is True:
        report['status'] = 'already_claimed'
        return report
    if type(task.get('alreadyGot')) is not bool or type(task.get('completed')) is not bool:
        raise UncertainError('任务完成或领取状态缺失，停止操作。')
    if not claim:
        report['status'] = 'ready'
        return report
    body = {'actId': config.activity_id, 'asId': task['asId'], 'asType': 4,
            'appKey': 'g37', 'roleId': str(role['roleId']), 'server': str(role['server'])}
    completed, got = task['completed'], task['alreadyGot']
    direct_grant = False
    if not completed:
        result = client.post(DO_TASK, body)
        check_grant(result)
        completed, got = result.get('completed'), result.get('alreadyGot')
        # 发奖证据优先于可能滞后的状态字段；只进行只读核验，禁止二次提交。
        direct_grant = bool(result.get('grantPrizeResultList')) or bool(result.get('winPrizeList'))
        if not direct_grant and (completed is not True or type(got) is not bool):
            raise UncertainError('提交后任务状态不明确；停止操作，请先在网页查询。')
    if not direct_grant and completed and got is False:
        result = client.post(APPLY_PRIZE, body)
        check_grant(result)
    # 自动发奖时不再调用 applyTaskPrize。无论哪条分支，都独立核验任务。
    verify_payload = dict(payload, asIdList=[task['asId']])
    verified = [t for t in read_tasks(client, verify_payload) if t.get('asId') == task['asId']]
    if len(verified) != 1 or verified[0].get('completed') is not True or verified[0].get('alreadyGot') is not True:
        raise UncertainError('已提交，但再次查询尚未确认已领取；不重复提交，请在网页核对。')
    report['status'] = 'claimed'
    return report


def discover_sign_bag(client, config: Config) -> str:
    page = client.post(PAGE_CONFIG, {'id': YYS_PAGE_ID})
    items = page.get('itemList')
    if not isinstance(items, list) or any(not isinstance(i, dict) for i in items):
        raise BusinessError('主签到页面配置结构异常。')

    def one(values, name):
        matches = [i for i in values if isinstance(i, dict) and i.get('name') == name
                   and i.get('hidden') is not True]
        if len(matches) != 1:
            raise BusinessError('无法唯一识别主签到页面配置：' + name)
        return matches[0]

    if (one(items, '活动ID').get('content') != config.activity_id
            or one(items, '游戏代号').get('content') != 'g37'):
        raise BusinessError('主签到页面与当前活动或游戏不匹配，停止操作。')
    modules = one(items, '活动模块').get('itemList')
    if not isinstance(modules, list):
        raise BusinessError('主签到模块配置异常。')
    module = one(modules, '福利中心签到礼包模块')
    try:
        ext = json.loads(module.get('ext', ''))
    except (ValueError, TypeError):
        raise BusinessError('主签到配置不是有效 JSON。') from None
    if not isinstance(ext, dict) or ext.get('show') is not True or ext.get('type') != 'DAILY':
        raise BusinessError('当前页面没有启用每日主签到，停止操作。')
    bag_id = ext.get('rewardBagId')
    if not isinstance(bag_id, str) or not re.fullmatch(r'[0-9a-f]{24}', bag_id):
        raise BusinessError('主签到礼包标识无效。')
    return bag_id


def read_sign_state(client, payload: dict) -> bool:
    info = client.post(SIGN_INFO, payload)
    if info.get('id') != payload['rewardBagId'] or info.get('type') != 3:
        raise BusinessError('主签到响应的礼包或周期不匹配。')
    if info.get('maintenance') is True:
        raise BusinessError('主签到系统维护中，未提交领取。')
    if type(info.get('hasApply')) is not bool:
        raise UncertainError('主签到领取状态不明确，停止操作。')
    return info['hasApply']


def run_sign_in(client, config: Config, claim: bool = False) -> dict:
    act = client.post(ACT_INFO, {'actId': config.activity_id})
    role = validate_activity(act, config)
    bag_id = discover_sign_bag(client, config)
    payload = {'rewardBagId': bag_id, 'roleId': str(role['roleId']), 'server': str(role['server'])}
    if read_sign_state(client, payload):
        return {'status': 'already_claimed'}
    if not claim:
        return {'status': 'ready'}
    client.post(SIGN_APPLY, dict(payload, appKey='g37', source='hy_lby'))
    if not read_sign_state(client, payload):
        raise UncertainError('主签到已提交，但再次查询尚未确认完成；不重复提交，请在网页核对。')
    return {'status': 'claimed'}


def run_daily_workflow(client, config: Config, claim: bool = False) -> dict:
    report = {'time': now(), 'mode': 'claim' if claim else 'check',
              'member_level': config.member_level}
    report['sign_in'] = run_sign_in(client, config, claim)
    report['bonus'] = run_daily(client, config, claim)
    report['weekly'] = run_member_gift(client, config, 'weekly', claim)
    report['monthly'] = run_member_gift(client, config, 'monthly', claim)
    report['status'] = workflow_status(report)
    return report


class RunLock(AbstractContextManager):
    def __init__(self, path: Path):
        self.path = path
        self.file = None

    def __enter__(self):
        self.file = self.path.open('a+b')
        self.file.seek(0, 2)
        if self.file.tell() == 0:
            self.file.write(b'0')
            self.file.flush()
        self.file.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.file.close()
            self.file = None
            raise LockError('已有实例使用此配置运行，本次跳过。') from None
        return self

    def __exit__(self, *exc):
        if self.file is not None:
            try:
                self.file.seek(0)
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(self.file.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.file.fileno(), fcntl.LOCK_UN)
            finally:
                self.file.close()
        return False


TEMPLATE = {
    'cookie': '', 'device_id': '', 'uid': '', 'xsrf_token': '',
    'activity_id': DEFAULT_ACT, 'member_level': 'V4',
    'role_id': '', 'server': '', 'timeout': 20,
}


TITLE = '网易大神阴阳师福利'
ACCOUNT_ENV = 'YYS_DASHEN_ACCOUNTS'
DRY_RUN_ENV = 'YYS_DASHEN_DRY_RUN'
TASK_ENV = 'YYS_DASHEN_TASKS'
CLAIM_ENV = 'YYS_DASHEN_CLAIM'
RECOVER_ENV = 'YYS_DASHEN_RECOVER_SESSION'
TASKS = {
    'sign_in': ('主签到', run_sign_in),
    'bonus': ('日加赠', run_daily),
    'weekly': ('周礼包', lambda client, config, claim: run_member_gift(client, config, 'weekly', claim)),
    'monthly': ('月礼包', lambda client, config, claim: run_member_gift(client, config, 'monthly', claim)),
}
RESULTS = {
    'claimed': ('success', '本次领取并核验成功'),
    'already_claimed': ('already_complete', '本周期已领取'),
    'ready': ('success', '待领取（仅查询）'),
    'not_eligible': ('skipped', '无符合配置等级及资格的礼包'),
}
ICONS = {'success': '✅', 'already_complete': '☑️', 'skipped': '⏭️', 'failed': '❌'}
LABELS = {'success': '成功', 'already_complete': '已完成', 'skipped': '跳过', 'failed': '失败'}
TRUE_VALUES = {'1', 'true', 'yes', 'on'}
FALSE_VALUES = {'', '0', 'false', 'no', 'off'}


@dataclass(frozen=True)
class Outcome:
    status: str
    detail: str


@dataclass
class AccountResult:
    outcomes: dict[str, Outcome] = field(default_factory=dict)
    report: dict = field(default_factory=dict)
    status: str = 'failed'
    exit_code: int = 0
    message: str = ''


def workflow_status(report: dict) -> str:
    for status in ('ready', 'claimed', 'already_claimed', 'not_eligible'):
        if any(report.get(key, {}).get('status') == status for key in TASKS):
            return status
    return 'not_eligible'


def local_time() -> str:
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def stage(number: int, icon: str, label: str, detail: str, started: float) -> None:
    elapsed = time.monotonic() - started
    print(f'[{datetime.now():%H:%M:%S}] {number:02d} {icon} {label}：{detail}（{elapsed:.2f} 秒）')


def tally(statuses) -> dict[str, int]:
    counts = dict.fromkeys(ICONS, 0)
    for status in statuses:
        counts[status] += 1
    return counts


def count_lines(counts: dict[str, int], separator: str = '\n') -> str:
    return separator.join(f'{ICONS[key]} {LABELS[key]}：{counts[key]}' for key in ICONS)


def read_switch(name: str) -> bool:
    value = os.getenv(name, '').strip().lower()
    if value not in TRUE_VALUES | FALSE_VALUES:
        raise ConfigError(name + ' 必须设置为 1 或 0。')
    return value in TRUE_VALUES


def parse_task_selection(raw: str | None) -> set[str]:
    if raw is None:
        return set(TASKS)
    selected = {value.strip() for value in raw.split(',')}
    if not selected or not selected <= TASKS.keys():
        raise ConfigError('任务只支持 sign_in、bonus、weekly、monthly，以逗号分隔。')
    return selected


def parse_account_line(line: str) -> Config:
    if line.startswith('{'):
        try:
            data = json.loads(line)
        except (ValueError, RecursionError):
            raise ConfigError('账号行中的 JSON 对象无效。') from None
        return Config.from_data(data)
    device_id, delimiter, cookie = line.partition('|')
    if not delimiter:
        raise ConfigError('账号行格式为设备标识|Cookie，或单行 JSON 对象。')
    return Config.from_data({'device_id': device_id, 'cookie': cookie})


def load_accounts(config_path: Path | None) -> list[Config | ConfigError]:
    if config_path is not None:
        try:
            return [Config.load(config_path)]
        except ConfigError as error:
            return [error]

    accounts = {}
    invalid = []
    # 保留首次出现的位置，格式错误的账号也有独立的执行结果。
    for index, line in enumerate(os.getenv(ACCOUNT_ENV, '').split('\n')):
        line = line.removesuffix('\r').strip(' \t')
        if not line:
            continue
        try:
            config = parse_account_line(line)
        except ConfigError as error:
            invalid.append((index, error))
            continue
        entry = accounts.get(config.uid)
        if entry is None:
            accounts[config.uid] = (index, config)
        elif entry[1] != config:
            accounts[config.uid] = (
                entry[0], ConfigError('同一账号出现不同的凭据或设置，请只保留一份。')
            )
    return [entry for _, entry in sorted([*accounts.values(), *invalid])]


def safe_identity(user: dict, config: Config, session_cookies) -> str:
    secrets = {
        config.cookie, config.uid, config.xsrf_token, config.device_id,
        config.role_id, config.server, *read_cookie(config.cookie).values(),
        *(cookie.value for cookie in session_cookies),
    }
    secrets.update(unquote(secret) for secret in tuple(secrets) if secret)
    for field_name in ('nickname', 'nickName', 'username', 'userName', 'displayName', 'publicUid'):
        value = user.get(field_name)
        if type(value) is int and field_name == 'publicUid':
            value = str(value)
        if not isinstance(value, str) or not value.strip() or not value.isprintable():
            continue
        if len(value) > 280 or any(secret and (value == secret or len(secret) >= 4 and secret in value)
                                   for secret in secrets):
            continue
        if re.search(r'(?<!\d)1[3-9]\d{9}(?!\d)|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}', value):
            continue
        if field_name != 'publicUid' and re.fullmatch(r'\+?[\d() .-]+', value):
            if 7 <= sum(char.isdecimal() for char in value) <= 15:
                continue
        if re.search(r'(?:cookie|token|authorization|session|device.?id)\s*[:=]', value, re.I):
            continue
        return value
    return ''


def account_lock(config: Config) -> RunLock:
    owner = str(os.getuid()) if hasattr(os, 'getuid') else 'user'
    directory = Path(tempfile.gettempdir()) / ('qinglong-yys-dashen-' + owner)
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink() or (
        hasattr(os, 'getuid')
        and (directory.stat().st_uid != os.getuid() or directory.stat().st_mode & 0o077)
    ):
        raise LockError('账号锁目录权限不安全。')
    account_id = hashlib.sha256(config.uid.encode('ascii')).hexdigest()
    return RunLock(directory / (account_id + '.lock'))


def execute_tasks(client: Client, config: Config, selected: set[str], claim: bool,
                  result: AccountResult) -> None:
    for number, (key, (label, run_task)) in enumerate(TASKS.items(), 2):
        started = time.monotonic()
        if key not in selected:
            outcome = Outcome('skipped', '未选中该任务')
        elif result.exit_code:
            outcome = Outcome('skipped', '同一账号的前序任务失败')
        else:
            try:
                report = run_task(client, config, claim)
                result.report[key] = report
                status, detail = RESULTS[report['status']]
                outcome = Outcome(status, detail)
            except GiftError as error:
                result.exit_code = error.exit_code
                result.report['error_type'] = type(error).__name__
                result.message = str(error)
                outcome = Outcome('failed', result.message)
            except Exception:
                result.exit_code = BusinessError.exit_code
                result.report['error_type'] = 'BusinessError'
                result.message = '任务遇到未预期的错误，未确认结果。'
                outcome = Outcome('failed', result.message)
        result.outcomes[key] = outcome
        stage(number, ICONS[outcome.status], label, outcome.detail, started)


def record_unrun(result: AccountResult, selected: set[str], reason: str) -> None:
    for number, (key, (label, _)) in enumerate(TASKS.items(), 2):
        detail = reason if key in selected else '未选中该任务'
        result.outcomes[key] = Outcome('skipped', detail)
        stage(number, ICONS['skipped'], label, detail, time.monotonic())


def run_account(config: Config | ConfigError, selected: set[str], claim: bool, recover: bool,
                dry_run: bool, session_path: Path | None) -> AccountResult:
    result = AccountResult(report={'time': now(), 'mode': 'claim' if claim else 'check'})
    started = time.monotonic()
    if isinstance(config, ConfigError):
        result.exit_code = config.exit_code
        result.message = str(config)
        result.report['error_type'] = type(config).__name__
        stage(1, ICONS['failed'], '账号配置', result.message, started)
        record_unrun(result, selected, '账号配置无效')
    elif dry_run:
        result.status = 'skipped'
        stage(1, ICONS['skipped'], '账号配置', '配置检查通过，未连接服务', started)
        record_unrun(result, selected, '断网预演，未执行' + ('领取' if claim else '查询'))
    else:
        result.report['member_level'] = config.member_level
        try:
            lock = account_lock(config) if claim or recover else nullcontext()
            with lock:
                client = Client(config, session_path=session_path)
                user = client.ensure_session(allow_recovery=recover)
                stage(1, ICONS['success'], '会话核对', '登录身份一致', started)
                if identity := safe_identity(user, config, client.cookies):
                    print(f'[{datetime.now():%H:%M:%S}] 账号身份：{identity}')
                execute_tasks(client, config, selected, claim, result)
        except (GiftError, OSError) as error:
            if not isinstance(error, GiftError):
                error = ConfigError('无法访问账号锁或会话缓存。')
            result.exit_code = error.exit_code
            result.message = str(error)
            result.report['error_type'] = type(error).__name__
        except Exception:
            result.exit_code = BusinessError.exit_code
            result.message = '会话校验遇到未预期的错误。'
            result.report['error_type'] = 'BusinessError'
        if not result.outcomes:
            stage(1, ICONS['failed'], '会话核对', result.message, started)
            record_unrun(result, selected, '会话未核验')
        elif not result.exit_code:
            statuses = {outcome.status for outcome in result.outcomes.values()}
            if 'success' in statuses:
                result.status = 'success'
            elif 'already_complete' in statuses:
                result.status = 'already_complete'
            else:
                result.status = 'skipped'
                result.exit_code = BusinessError.exit_code
                result.message = '选中的任务均无可领取结果。'
    result.report['status'] = (
        'dry_run' if dry_run and not result.exit_code else
        'error' if result.status == 'failed' else workflow_status(result.report)
    )
    result.report['exit_code'] = result.exit_code
    if result.message:
        result.report['message'] = result.message
    return result


def save_report(path: Path, report: dict) -> None:
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix='.yys-report-', delete=False) as stream:
            temp = Path(stream.name)
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def init_config(path: Path) -> None:
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(TEMPLATE, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
    except FileExistsError:
        raise ConfigError('配置文件已存在，没有覆盖。') from None
    except OSError:
        raise ConfigError('无法创建配置，请确认父目录存在且可写。') from None


def panel_notifier():
    api = globals().get('QLAPI') or getattr(builtins, 'QLAPI', None)
    if api is None:
        try:
            api = import_module('QLAPI')
        except ImportError:
            return None
    method = getattr(api, 'systemNotify', None)
    return method if callable(method) else None


def file_notifier():
    try:
        method = getattr(import_module('notify'), 'send', None)
    except ModuleNotFoundError as error:
        if error.name != 'notify':
            raise
    else:
        if callable(method):
            return method

    roots = [Path('/ql/data/scripts'), Path('/ql/scripts')]
    if directory := os.getenv('QINGLONG_NOTIFY_DIR'):
        roots.insert(0, Path(directory))
    for root in roots:
        path = root / 'notify.py'
        if path.is_file():
            spec = util.spec_from_file_location('_yys_dashen_ql_notify', path)
            if spec is None or spec.loader is None:
                continue
            module = util.module_from_spec(spec)
            spec.loader.exec_module(module)
            method = getattr(module, 'send', None)
            if callable(method):
                return method
    return None


async def await_notification(result):
    return await asyncio.wait_for(result, timeout=30)


def notify_once(body: str, *, dry_run: bool, account_run: bool) -> str:
    if dry_run:
        return '断网预演未发送'
    # 发布打包先处理列出状态和 QINGLONG_NOTIFY_SCRIPTS，再设置总开关。
    if not account_run or os.getenv('QINGLONG_NOTIFY', '0').strip().lower() not in TRUE_VALUES:
        return '未启用'
    try:
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            send = panel_notifier() or file_notifier()
            if send is None:
                return '通知接口不可用'
            result = send(TITLE, body)
            if inspect.isawaitable(result):
                result = asyncio.run(await_notification(result))
            if result is False:
                return '发送失败'
    except (Exception, SystemExit):
        return '发送失败'
    return '已发送'


def finish_run(started: float, accounts: list[AccountResult], error: GiftError | None,
               dry_run: bool, account_run: bool, local_action: str = '') -> int:
    task_details = {
        label: tally(account.outcomes[key].status for account in accounts)
        for key, (label, _) in TASKS.items()
    }
    task_counts = {key: sum(counts[key] for counts in task_details.values()) for key in ICONS}
    account_counts = tally(account.status for account in accounts)
    exit_code = error.exit_code if error else next((a.exit_code for a in accounts if a.exit_code), 0)
    if dry_run:
        status = '断网预演' if not exit_code else '断网预演失败'
    elif exit_code:
        has_verified = account_counts['success'] or account_counts['already_complete']
        status = '部分失败' if has_verified else '失败'
    elif local_action:
        status = local_action
    else:
        status = '成功' if account_counts['success'] else '已完成'

    account_total = f'👥 账号统计 · 总数：{len(accounts)}'
    message = [
        account_total,
        count_lines(account_counts, '，'),
        f'最终状态：{status}',
    ]
    if error:
        message.append(str(error))
    for key, (label, _) in TASKS.items():
        message.append(f'{label}：' + count_lines(task_details[label], '，'))
        message.extend(
            f'账号 {index}：{account.outcomes[key].detail}'
            for index, account in enumerate(accounts, 1)
        )
    message.extend(
        f'账号 {index}：{account.message}'
        for index, account in enumerate(accounts, 1)
        if account.message and not any(outcome.status == 'failed' for outcome in account.outcomes.values())
    )
    try:
        footer, _ = random_text(dry_run=dry_run or not account_run)
    except (HTTPException, ValueError, OSError):
        footer, _ = random_text(dry_run=True)
    message.append(footer)
    notification = notify_once('\n'.join(message), dry_run=dry_run, account_run=account_run)

    print('📊 === 汇总统计 ===')
    print(f'📋 任务统计 · 总数：{sum(task_counts.values())}')
    print(count_lines(task_counts))
    print(account_total)
    print(count_lines(account_counts))
    print(f'总耗时：{time.monotonic() - started:.2f} 秒')
    print(f'完成时间：{local_time()}')
    print(f'最终状态：{status}')
    print(f'通知状态：{notification}')
    summary = {
        'mode': 'dry-run' if dry_run else ('live' if account_run else 'local'),
        'status': 'failed' if exit_code else ('dry-run' if dry_run else 'completed'),
        'exit_code': exit_code,
        'tasks': dict(task_counts, total=sum(task_counts.values())),
        'accounts': dict(account_counts, total=len(accounts)),
        'task_details': task_details,
        'notification': notification,
    }
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer, flush=True)
    return exit_code


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigError('命令行参数无效，请用 --help 查看可用选项。')


def parse_arguments():
    parser = ArgumentParser(description='阴阳师主签到及会员礼包，默认查询状态。', add_help=False)
    parser.add_argument('-h', '--help', action='store_true', help='查看可用选项')
    parser.add_argument('--config', type=Path, help='旧版单账号 JSON 配置路径')
    parser.add_argument('--tasks', help='按逗号选择 sign_in、bonus、weekly、monthly')
    parser.add_argument('--recover-session', action='store_true', help='在业务码 873 时尝试恢复会话一次')
    parser.add_argument('--persist-session', action='store_true', help='为旧版 JSON 配置启用本地会话缓存')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--claim', action='store_true', help='领取选中的任务并核验')
    mode.add_argument('--check', action='store_true', help='仅查询选中的任务')
    mode.add_argument('--init', action='store_true', help='创建空白旧版配置，不覆盖已有文件')
    return parser


def execute_accounts(entries, selected, claim, recover, dry_run, session_path):
    results = []
    for index, config in enumerate(entries, 1):
        started = time.monotonic()
        print(f'==== 账号 {index}/{len(entries)} 开始 ====')
        result = run_account(config, selected, claim, recover, dry_run, session_path)
        counts = tally(outcome.status for outcome in result.outcomes.values())
        if result.message and result.status == 'skipped':
            print(f'⚠️ {result.message}')
        print(f'账号 {index} · 任务总数：{sum(counts.values())} · '
              + count_lines(counts, ' · ') + f' · 耗时：{time.monotonic() - started:.2f} 秒')
        print(f'==== 账号 {index}/{len(entries)} 完成 ====')
        results.append(result)
    return results


def main(argv=None) -> int:
    started = time.monotonic()
    print(f'==== {TITLE} 开始 ====')
    print(f'开始时间：{local_time()}')
    # 配置了错误的预演值时，也保持断网并报告配置错误。
    dry_run = os.getenv(DRY_RUN_ENV, '').strip().lower() not in FALSE_VALUES
    parser = parse_arguments()
    account_run = True
    local_action = ''
    error = None
    entries = []
    results = []
    config_path = None
    try:
        args = parser.parse_args(argv)
        account_run = not (args.help or args.init)
        if args.config or args.init or ((args.check or args.claim) and not os.getenv(ACCOUNT_ENV, '').strip()):
            config_path = args.config or SCRIPT_DIR / 'config.json'
        read_switch(DRY_RUN_ENV)
        if account_run:
            claim = args.claim or (not args.check and read_switch(CLAIM_ENV))
            recover = args.recover_session or read_switch(RECOVER_ENV)
            selected = parse_task_selection(args.tasks if args.tasks is not None else os.getenv(TASK_ENV))
            if args.persist_session and config_path is None:
                raise ConfigError('保存会话缓存时必须同时使用 --config。')
            entries = load_accounts(config_path)
            if not entries:
                raise ConfigError('请设置 ' + ACCOUNT_ENV + '，每个账号占一行。')
    except GiftError as failure:
        error = failure

    mode = '断网预演' if dry_run else ('真实运行' if account_run else '本地操作')
    print(f'运行模式：{mode}')
    print(f'账号数量：{len(entries)}')
    if error is None:
        if args.init:
            try:
                if not dry_run:
                    init_config(config_path)
                    local_action = '已创建空白配置'
                    print('已创建空白配置，请填写凭证后使用 --check。')
            except GiftError as failure:
                error = failure
        elif args.help:
            parser.print_help()
            local_action = '已显示帮助'
        else:
            session_path = (
                config_path.with_name(config_path.stem + '.session.cookies')
                if config_path is not None and args.persist_session else None
            )
            if config_path is not None and not dry_run:
                try:
                    with RunLock(config_path.with_name(config_path.name + '.lock')):
                        results = execute_accounts(entries, selected, claim, recover, False, session_path)
                        save_report(config_path.with_name(config_path.stem + '.last-run.json'), results[0].report)
                except GiftError as failure:
                    error = failure
                except OSError:
                    error = ConfigError('无法获取配置文件运行锁或保存脱敏报告。')
            else:
                results = execute_accounts(entries, selected, claim, recover, dry_run, session_path)
    if error:
        stage(1, ICONS['failed'], '执行检查', str(error), started)
    return finish_run(started, results, error, dry_run, account_run, local_action)


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')
    raise SystemExit(main())
