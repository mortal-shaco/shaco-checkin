#!/usr/bin/env python3
# name: 全民K歌签到与奖励
# cron: 13 2 * * *
# SPDX-License-Identifier: MIT
# 来源：Sitoi/dailycheckin dailycheckin/kgqq/main.py
# 上游提交：135cc236e59ac4f14bcddc44acb3cbb3ed6010b5
# Copyright (c) Sitoi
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
"""独立全民K歌账号任务，配置说明见同目录 contract.json。
KGQQ_COOKIE 每行完整 Cookie，须含 uid；Cookie 内分号及等号原样保留。
抽奖、音乐奖励需显式开启，音乐奖励须提供同账号实际 g_tk_openkey，禁止枚举。
开启音乐奖励时每行使用 Cookie|g_tk_openkey，只在第一个 | 处分割。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import datetime
import fnmatch
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request

URLS = {'proto_profile_url': 'https://node.kg.qq.com/webapp/proxy?ns=proto_profile&cmd=profile.getProfile&mapExt=JTdCJTIyZmlsZSUyMiUzQSUyMnByb2ZpbGVfd2ViYXBwSmNlJTIyJTJDJTIyY21kTmFtZSUyMiUzQSUyMlByb2ZpbGVHZXQlMjIlMkMlMjJhcHBpZCUyMiUzQTEwMDA2MjYlMkMlMjJkY2FwaSUyMiUzQSU3QiUyMmludGVyZmFjZUlkJTIyJTNBMjA1MzU5NTk3JTdEJTJDJTIybDVhcGklMjIlM0ElN0IlMjJtb2RpZCUyMiUzQTI5NDAxNyUyQyUyMmNtZCUyMiUzQTI2MjE0NCU3RCUyQyUyMmlwJTIyJTNBJTIyMTAwLjExMy4xNjIuMTc4JTIyJTJDJTIycG9ydCUyMiUzQSUyMjEyNDA2JTIyJTdE&t_uUid=__UID__', 'url_list': ['https://node.kg.qq.com/webapp/proxy?ns=KG_TASK&cmd=task.getLottery&ns_inbuf=&mapExt=JTdCJTIyZmlsZSUyMiUzQSUyMnRhc2tKY2UlMjIlMkMlMjJjbWROYW1lJTIyJTNBJTIyTG90dGVyeVJlcSUyMiUyQyUyMnduc0NvbmZpZyUyMiUzQSU3QiUyMmFwcGlkJTIyJTNBMTAwMDU1NyU3RCUyQyUyMmw1YXBpJTIyJTNBJTdCJTIybW9kaWQlMjIlM0E1MDM5MzclMkMlMjJjbWQlMjIlM0E1ODk4MjQlN0QlN0Q%3D&t_uid=__UID__&t_iShowEntry=1&t_type=1', 'https://node.kg.qq.com/webapp/proxy?ns=KG_TASK&cmd=task.getLottery&ns_inbuf=&mapExt=JTdCJTIyZmlsZSUyMiUzQSUyMnRhc2tKY2UlMjIlMkMlMjJjbWROYW1lJTIyJTNBJTIyTG90dGVyeVJlcSUyMiUyQyUyMnduc0NvbmZpZyUyMiUzQSU3QiUyMmFwcGlkJTIyJTNBMTAwMDU1NyU3RCUyQyUyMmw1YXBpJTIyJTNBJTdCJTIybW9kaWQlMjIlM0E1MDM5MzclMkMlMjJjbWQlMjIlM0E1ODk4MjQlN0QlN0Q%3D&t_uid=__UID__&t_iShowEntry=1&t_type=2', 'https://node.kg.qq.com/webapp/proxy?ns=KG_TASK&cmd=task.signinGetAward&mapExt=JTdCJTIyZmlsZSUyMiUzQSUyMnRhc2tKY2UlMjIlMkMlMjJjbWROYW1lJTIyJTNBJTIyR2V0U2lnbkluQXdhcmRSZXElMjIlMkMlMjJ3bnNDb25maWclMjIlM0ElN0IlMjJhcHBpZCUyMiUzQTEwMDA2MjYlN0QlMkMlMjJsNWFwaSUyMiUzQSU3QiUyMm1vZGlkJTIyJTNBNTAzOTM3JTJDJTIyY21kJTIyJTNBNTg5ODI0JTdEJTdE&t_uid=__UID__&t_iShowEntry=1', 'https://node.kg.qq.com/webapp/proxy?ns=KG_TASK&cmd=task.signinGetAward&mapExt=JTdCJTIyZmlsZSUyMiUzQSUyMnRhc2tKY2UlMjIlMkMlMjJjbWROYW1lJTIyJTNBJTIyR2V0U2lnbkluQXdhcmRSZXElMjIlMkMlMjJ3bnNDb25maWclMjIlM0ElN0IlMjJhcHBpZCUyMiUzQTEwMDA2MjYlN0QlMkMlMjJsNWFwaSUyMiUzQSU3QiUyMm1vZGlkJTIyJTNBNTAzOTM3JTJDJTIyY21kJTIyJTNBNTg5ODI0JTdEJTdE&t_uid=__UID__&t_iShowEntry=2', 'https://node.kg.qq.com/webapp/proxy?ns=KG_TASK&cmd=task.signinGetAward&mapExt=JTdCJTIyZmlsZSUyMiUzQSUyMnRhc2tKY2UlMjIlMkMlMjJjbWROYW1lJTIyJTNBJTIyR2V0U2lnbkluQXdhcmRSZXElMjIlMkMlMjJ3bnNDb25maWclMjIlM0ElN0IlMjJhcHBpZCUyMiUzQTEwMDA2MjYlN0QlMkMlMjJsNWFwaSUyMiUzQSU3QiUyMm1vZGlkJTIyJTNBNTAzOTM3JTJDJTIyY21kJTIyJTNBNTg5ODI0JTdEJTdE&t_uid=__UID__&t_iShowEntry=4', 'https://node.kg.qq.com/webapp/proxy?ns=KG_TASK&cmd=task.signinGetAward&mapExt=JTdCJTIyZmlsZSUyMiUzQSUyMnRhc2tKY2UlMjIlMkMlMjJjbWROYW1lJTIyJTNBJTIyR2V0U2lnbkluQXdhcmRSZXElMjIlMkMlMjJ3bnNDb25maWclMjIlM0ElN0IlMjJhcHBpZCUyMiUzQTEwMDA2MjYlN0QlMkMlMjJsNWFwaSUyMiUzQSU3QiUyMm1vZGlkJTIyJTNBNTAzOTM3JTJDJTIyY21kJTIyJTNBNTg5ODI0JTdEJTdE&t_uid=__UID__&t_iShowEntry=16', 'https://node.kg.qq.com/webapp/proxy?ns=KG_TASK&cmd=task.signinGetAward&mapExt=JTdCJTIyZmlsZSUyMiUzQSUyMnRhc2tKY2UlMjIlMkMlMjJjbWROYW1lJTIyJTNBJTIyR2V0U2lnbkluQXdhcmRSZXElMjIlMkMlMjJ3bnNDb25maWclMjIlM0ElN0IlMjJhcHBpZCUyMiUzQTEwMDA2MjYlN0QlMkMlMjJsNWFwaSUyMiUzQSU3QiUyMm1vZGlkJTIyJTNBNTAzOTM3JTJDJTIyY21kJTIyJTNBNTg5ODI0JTdEJTdE&t_uid=__UID__&t_iShowEntry=128', 'https://node.kg.qq.com/webapp/proxy?ns=KG_TASK&cmd=task.signinGetAward&mapExt=JTdCJTIyZmlsZSUyMiUzQSUyMnRhc2tKY2UlMjIlMkMlMjJjbWROYW1lJTIyJTNBJTIyR2V0U2lnbkluQXdhcmRSZXElMjIlMkMlMjJ3bnNDb25maWclMjIlM0ElN0IlMjJhcHBpZCUyMiUzQTEwMDA2MjYlN0QlMkMlMjJsNWFwaSUyMiUzQSU3QiUyMm1vZGlkJTIyJTNBNTAzOTM3JTJDJTIyY21kJTIyJTNBNTg5ODI0JTdEJTdE&t_uid=__UID__&t_iShowEntry=512', 'https://node.kg.qq.com/webapp/proxy?ns=KG_TASK&cmd=task.getLottery&mapExt=JTdCJTIyZmlsZSUyMiUzQSUyMnRhc2tKY2UlMjIlMkMlMjJjbWROYW1lJTIyJTNBJTIyTG90dGVyeVJlcSUyMiUyQyUyMnduc0NvbmZpZyUyMiUzQSU3QiUyMmFwcGlkJTIyJTNBMTAwMDU1NyU3RCUyQyUyMmw1YXBpJTIyJTNBJTdCJTIybW9kaWQlMjIlM0E1MDM5MzclMkMlMjJjbWQlMjIlM0E1ODk4MjQlN0QlN0Q&t_uid=__UID__&t_iShowEntry=4&t_type=104', 'https://node.kg.qq.com/webapp/proxy?ns=KG_TASK&cmd=task.getLottery&mapExt=JTdCJTIyZmlsZSUyMiUzQSUyMnRhc2tKY2UlMjIlMkMlMjJjbWROYW1lJTIyJTNBJTIyTG90dGVyeVJlcSUyMiUyQyUyMmw1YXBpJTIyJTNBJTdCJTIybW9kaWQlMjIlM0E1MDM5MzclMkMlMjJjbWQlMjIlM0E1ODk4MjQlN0QlMkMlMjJsNWFwaV9leHAxJTIyJTNBJTdCJTIybW9kaWQlMjIlM0E4MTcwODklMkMlMjJjbWQlMjIlM0EzODAxMDg4JTdEJTdE&t_uid=__UID__&t_type=103'], 'proto_music_station_url': 'https://node.kg.qq.com/webapp/proxy?ns=proto_music_station&cmd=message.batch_get_music_cards&mapExt=JTdCJTIyY21kTmFtZSUyMiUzQSUyMkdldEJhdGNoTXVzaWNDYXJkc1JlcSUyMiUyQyUyMmZpbGUlMjIlM0ElMjJwcm90b19tdXNpY19zdGF0aW9uSmNlJTIyJTJDJTIyd25zRGlzcGF0Y2hlciUyMiUzQXRydWUlN0Q&t_uUid=__UID__&g_tk_openkey=', 'url_10': 'https://node.kg.qq.com/webapp/proxy?t_stReward%3Aobject=%7B%22uInteractiveType%22%3A1%2C%22uRewardType%22%3A0%2C%22uFlowerNum%22%3A15%7D&ns=proto_music_station&cmd=message.get_reward&mapExt=JTdCJTIyY21kTmFtZSUyMiUzQSUyMkdldFJld2FyZFJlcSUyMiUyQyUyMmZpbGUlMjIlM0ElMjJwcm90b19tdXNpY19zdGF0aW9uSmNlJTIyJTJDJTIyd25zRGlzcGF0Y2hlciUyMiUzQXRydWUlN0Q&t_uUid=__UID__&t_strUgcId=', 'url_15': 'https://node.kg.qq.com/webapp/proxy?t_stReward%3Aobject=%7B%22uInteractiveType%22%3A0%2C%22uRewardType%22%3A0%2C%22uFlowerNum%22%3A10%7D&ns=proto_music_station&cmd=message.get_reward&mapExt=JTdCJTIyY21kTmFtZSUyMiUzQSUyMkdldFJld2FyZFJlcSUyMiUyQyUyMmZpbGUlMjIlM0ElMjJwcm90b19tdXNpY19zdGF0aW9uSmNlJTIyJTJDJTIyd25zRGlzcGF0Y2hlciUyMiUzQXRydWUlN0Q&t_uUid=__UID__&t_strUgcId=', 'getinfourl': 'https://node.kg.qq.com/webapp/proxy?ns=proto_vip_webapp&cmd=vip.get_vip_info&t_uUid=__UID__&t_uWebReq=1&t_uGetDataFromC4B=1', 'vipurl': 'https://node.kg.qq.com/webapp/proxy?t_uUid=__UID__&ns=proto_vip_webapp&cmd=vip.get_vip_day_reward&ns_inbuf=&nocache=1613719349184&mapExt=JTdCJTIyY21kTmFtZSUyMiUzQSUyMkdldFZpcERheVJld2FyZCUyMiU3RA%3D%3D&g_tk_openkey=642424811'}
TITLE = '全民K歌签到与奖励'
FALSE_VALUES = {'0', 'false', 'no', 'off'}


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


class StopAccount(TaskError):
    pass


class AlreadyComplete(TaskError):
    pass


def enabled(name, default='0'):
    value = os.getenv(name, default).strip().lower()
    if value not in FALSE_VALUES | {'1', 'true', 'yes', 'on'}:
        raise TaskError('开关配置无效：' + name)
    return value not in FALSE_VALUES


def log(message):
    print(f'[{datetime.datetime.now():%H:%M:%S}] {message}', flush=True)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise TaskError('接口重定向被拒绝')


def request(url, cookie, command):
    # 每个请求独立；不持久化 Cookie，不向其他主机转发凭据。
    address = urllib.parse.urlsplit(url)
    if address.scheme != 'https' or address.netloc != 'node.kg.qq.com':
        raise TaskError('接口主机不匹配')
    req = urllib.request.Request(url, headers={'Cookie': cookie, 'User-Agent': 'Mozilla/5.0'})
    try:
        opener = urllib.request.build_opener(NoRedirect())
        with opener.open(req, timeout=request_timeout()) as response:
            raw = response.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise TaskError('接口响应过大')
        data = json.loads(raw)
    except urllib.error.HTTPError as error:
        with error:
            if error.code in (401, 403, 412, 429):
                raise StopAccount(f'服务限制请求（HTTP {error.code}），本账号停止') from None
            raise TaskError(f'服务返回 HTTP {error.code}') from None
    except TaskError:
        raise
    except Exception:
        raise TaskError('请求失败或响应不是有效 JSON') from None
    if not isinstance(data, dict):
        raise TaskError('接口响应不是对象')
    code = data.get('code')
    message = data.get('msg') or data.get('message') or ''
    if code in (401, 403, 412, 429) or (isinstance(message, str) and re.search(r'验证码|风控|操作过于频繁|登录失效', message)):
        raise StopAccount('服务要求登录或验证，当前账号停止')
    if command == 'message.batch_get_music_cards' and code == 1000:
        raise AlreadyComplete('音乐卡片已处理完')
    if type(code) is not int or code != 0:
        raise TaskError('接口未明确返回成功业务码')
    payload = data.get('data')
    if not isinstance(payload, dict) or not isinstance(payload.get(command), dict):
        raise TaskError('接口业务字段缺失')
    payload = payload[command]
    details = payload.get('strTips') or payload.get('msg') or ''
    if isinstance(details, str) and re.search(r'验证码|风控|操作过于频繁|登录失效', details):
        raise StopAccount('服务要求登录或验证，当前账号停止')
    if command == 'task.signinGetAward' and isinstance(details, str) and re.search(r'今日已签到|已领取|已经签到', details):
        raise AlreadyComplete('该入口奖励已领取')
    for key in ('code', 'ret', 'iRet', 'iResult', 'result'):
        if key in payload and (type(payload[key]) is not int or payload[key] != 0):
            raise TaskError('子业务未明确返回成功')
    return payload


def parse_account(line, music):
    cookie, delimiter, token = line.partition('|')
    cookie = cookie.strip()
    if not cookie or any(ord(c) < 32 for c in cookie):
        raise TaskError('Cookie 为空或含控制字符')
    fields = {}
    for field in cookie.split(';'):
        key, sep, value = field.strip().partition('=')
        if sep:
            fields[key] = value
    uid = fields.get('uid', '')
    if not re.fullmatch(r'[0-9]{1,20}', uid) or not int(uid):
        raise TaskError('Cookie 须包含数字 uid 字段')
    token = token.strip()
    if music and (not delimiter or not re.fullmatch(r'[0-9]+', token)):
        raise TaskError('音乐奖励需同账号真实 g_tk_openkey，使用 Cookie|g_tk_openkey')
    return cookie, str(int(uid)), token


def url_for(name, uid):
    return URLS[name].replace('__UID__', urllib.parse.quote(uid, safe=''))


def profile(cookie, uid):
    data = request(url_for('proto_profile_url', uid), cookie, 'profile.getProfile')
    number = data.get('uFlowerNum')
    person = data.get('stPersonInfo')
    if type(number) is not int or number < 0 or not isinstance(person, dict):
        raise TaskError('账号资料字段无效')
    nickname = person.get('sKgNick')
    if not isinstance(nickname, str) or not nickname.strip() or any(ord(c) < 32 for c in nickname):
        raise TaskError('账号昵称字段无效')
    return number, nickname


ICONS = {'success': '✅ 成功', 'alreadyComplete': '☑️ 已完成', 'skipped': '⏭️ 跳过', 'failed': '❌ 失败'}


def request_timeout():
    try:
        value = float(os.getenv('KGQQ_TIMEOUT', '15'))
    except ValueError as error:
        raise TaskError('KGQQ_TIMEOUT 应为 1 至 120 秒') from error
    if not 1 <= value <= 120:
        raise TaskError('KGQQ_TIMEOUT 应为 1 至 120 秒')
    return value


def legacy_options():
    try:
        options = json.loads(os.getenv('DAILY_OPTIONS', '{}'))
        kgqq = options.get('KGQQ', {})
        if isinstance(kgqq, dict):
            return {key: kgqq[key] for key in ('extended', 'music_rounds') if key in kgqq}
    except (ValueError, AttributeError):
        pass
    return {}


def configured_accounts():
    for key in ('KGQQ_COOKIE', 'KGQQ_COOKIES', 'KGQQ'):
        yield from ((row.strip(), None) for row in os.getenv(key, '').splitlines() if row.strip())
    for row in os.getenv('DAILY_ACCOUNTS', '').splitlines():
        task, delimiter, raw = row.partition('|')
        if not delimiter or task.strip().upper() != 'KGQQ':
            continue
        try:
            old_account = json.loads(raw) if raw.lstrip().startswith('{') else {'cookie': raw.strip()}
            if not isinstance(old_account, dict) or not isinstance(old_account.get('cookie'), str) or old_account.get('proxy'):
                raise ValueError('invalid')
            options = {**legacy_options(), **old_account}
            line = old_account['cookie']
            if 'g_tk_openkey' in old_account and '|' not in line:
                line += '|' + str(old_account['g_tk_openkey'])
            yield line, options
        except ValueError:
            yield '', {}


def account_secrets(accounts):
    values = set()
    for line, _ in accounts:
        cookie, _, token = line.partition('|')
        values.update(part.strip().partition('=')[2] for part in cookie.split(';'))
        values.add(token)
    return {value for value in values if len(value) >= 3}


def display_name(value, secrets):
    safe = re.sub(r'[^\w· .-]', '', value.strip())[:40]
    if any(secret in value for secret in secrets):
        return '昵称已隐藏'
    return re.sub(r'(?<![0-9])1[0-9]{10}(?![0-9])', '[手机号已隐藏]', safe) or '昵称已隐藏'


def take_music_card(cookie, uid, token, seen_cards):
    result = request(url_for('proto_music_station_url', uid) + token, cookie, 'message.batch_get_music_cards')
    cards = result.get('vctMusicCards')
    if not isinstance(cards, list):
        raise TaskError('音乐卡片响应缺少列表')
    if not cards:
        raise AlreadyComplete('当前没有待领音乐卡片')
    usable = []
    for card in cards:
        if not isinstance(card, dict) or not isinstance(card.get('stReward'), dict):
            continue
        ugc, key = card.get('strUgcId'), card.get('strKey')
        amount = card['stReward'].get('uFlowerNum')
        if isinstance(ugc, str) and ugc and isinstance(key, str) and key and type(amount) is int and amount > 1:
            if (ugc, key) not in seen_cards:
                usable.append((amount, ugc, key))
    if not usable:
        if seen_cards:
            raise AlreadyComplete('站点未返回新的可领取音乐卡片')
        raise TaskError('音乐卡片缺少可核验的奖励字段')
    amount, ugc, key = max(usable)
    seen_cards.add((ugc, key))
    route = url_for('url_10' if amount > 10 else 'url_15', uid) + urllib.parse.quote(ugc, safe='')
    route += '&t_strKey=' + urllib.parse.quote(key, safe='')
    request(route, cookie, 'message.get_reward')
    return '领取回执已确认'


def run_account(index, total, line, legacy, global_dry, lottery, music, seen, secrets):
    started = time.monotonic()
    stages = []
    stopped = False
    account_status = 'failed'
    preview = global_dry or (legacy is not None and 'KGQQ_DRY_RUN' not in os.environ and os.getenv('DAILY_DRY_RUN') == '1')
    log(f'════ 账号 {index}/{total} 开始 · {"断网预演" if preview else "正式执行"} · 凭据已隐藏 ════')

    def stage(label, action=None, reason='未启用'):
        nonlocal stopped
        began = time.monotonic()
        log(f'🔄 阶段 {len(stages) + 1} · {label}')
        value = None
        state, message = 'skipped', reason
        if stopped:
            message = '服务保护已触发'
        elif action is not None:
            try:
                value = action()
                state, message = 'success', value if isinstance(value, str) else '已确认'
            except AlreadyComplete as error:
                state, message = 'alreadyComplete', str(error)
            except TaskError as error:
                state, message = 'failed', str(error)
                stopped = isinstance(error, StopAccount)
        elapsed = round(time.monotonic() - began, 3)
        stages.append(dict(name=label, status=state, message=message, elapsedSeconds=elapsed))
        log(f'{ICONS[state]} · {label} · {message} · 耗时 {elapsed:.3f} 秒')
        return value

    extended = (legacy or {}).get('extended') in (True, 1, '1', 'true', '是')
    try:
        rounds = min(16, max(0, int((legacy or {}).get('music_rounds', 4)))) if extended else 1
    except (TypeError, ValueError, OverflowError):
        rounds = 4
    config = stage('核验账号配置', lambda: parse_account(line, False))
    remaining = ('读取签到前资料与鲜花', *(f'签到入口 {part}' for part in (1, 2, 4, 16, 128, 512)),
                 '抽奖入口 1/1', '抽奖入口 1/2', '抽奖入口 4/104', '抽奖类型 103', '音乐卡片奖励',
                 '查询 VIP 状态', 'VIP 每日福利', '读取签到后资料与鲜花')
    if config is None or config[1] in seen or preview:
        reason = '账号配置无效'
        if config is not None:
            reason = '同一账号已列出' if config[1] in seen else '断网预演未请求'
            account_status = 'skipped'
            seen.add(config[1])
        for label in remaining:
            stage(label, reason=reason)
    else:
        cookie, uid, token = config
        seen.add(uid)
        before = stage(remaining[0], lambda: profile(cookie, uid))
        if before is not None:
            log(f'👤 官方昵称 {display_name(before[1], secrets)} · 签到前鲜花 {before[0]}')
        for label, url in zip(remaining[1:7], URLS['url_list'][2:8]):
            if before is None:
                stage(label, reason='账号登录态未确认')
            else:
                stage(label, lambda template=url: request(template.replace('__UID__', uid), cookie, 'task.signinGetAward'))
        for label, url in zip(remaining[7:11], URLS['url_list'][:2] + URLS['url_list'][8:]):
            if before is not None and (lottery or extended):
                stage(label, lambda template=url: request(template.replace('__UID__', uid), cookie, 'task.getLottery'))
            else:
                stage(label, reason='未启用抽奖' if before is not None else '账号登录态未确认')
        if before is not None and (music or extended) and rounds:
            if re.fullmatch(r'[0-9]{1,20}', token):
                seen_cards = set()
                for turn in range(rounds):
                    stage(f'音乐卡片奖励 {turn + 1}/{rounds}', lambda: take_music_card(cookie, uid, token, seen_cards))
                    if stages[-1]['status'] in {'alreadyComplete', 'failed'} or stopped:
                        break
            elif music:
                def require_card_token():
                    raise TaskError('缺少同账号真实 g_tk_openkey')
                stage('音乐卡片奖励', require_card_token)
            else:
                stage('音乐卡片奖励', reason='缺少同账号真实 g_tk_openkey')
        else:
            stage('音乐卡片奖励', reason='未启用音乐卡片奖励' if before is not None else '账号登录态未确认')

        def vip_status():
            info = request(url_for('getinfourl', uid), cookie, 'vip.get_vip_info')
            core = info.get('stVipCoreInfo')
            if not isinstance(core, dict) or type(core.get('uStatus')) is not int:
                raise TaskError('VIP 状态字段缺失')
            return core['uStatus'] == 1

        def vip_claim():
            result = request(url_for('vipurl', uid), cookie, 'vip.get_vip_day_reward')
            amount = result.get('uCurRewardNum')
            if type(amount) is not int or amount < 0:
                raise TaskError('VIP 奖励回执缺失数量')
            return f'福利道具 {amount} 个'

        vip = stage('查询 VIP 状态', vip_status if before is not None else None, reason='账号登录态未确认')
        stage('VIP 每日福利', vip_claim if vip else None, reason='该账号无已确认的 VIP 资格')
        after = stage(remaining[-1], (lambda: profile(cookie, uid)) if before is not None else None, reason='账号登录态未确认')
        if after is not None:
            log(f'🌸 当前鲜花 {after[0]} · 本次变化 {after[0] - before[0]:+d}')
            stages[-1]['message'] = f'当前鲜花 {after[0]}，本次变化 {after[0] - before[0]:+d}'
        outcomes = {step['status'] for step in stages if step['name'].startswith('签到入口')}
        account_status = ('failed' if any(step['status'] == 'failed' for step in stages) else
                          'alreadyComplete' if outcomes == {'alreadyComplete'} else 'success')
    stats = {kind: sum(step['status'] == kind for step in stages) for kind in ICONS}
    elapsed = round(time.monotonic() - started, 3)
    for line in counters(stats):
        log(line)
    log(f'════ 账号 {index} 结束 · {ICONS[account_status]} · 耗时 {elapsed:.3f} 秒 ════')
    log(f'📊 账号进度 {index}/{total} ({100 * index / total:.1f}%)')
    return dict(total=len(stages), status=account_status, dryRun=preview, elapsedSeconds=elapsed, stages=stages, **stats)


def notify(body, dry):
    if os.getenv('QINGLONG_NOTIFY', '1').strip().lower() in FALSE_VALUES:
        return '已关闭'
    selectors = os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    aliases = ('d49d052949d2bef1', 'kgqq.py', 'scripts/kgqq.py', 'e11f1f2a1bfb0af5', 'ck_kgqq.py',
               'scripts/ck_kgqq.py', '356ce64d45cd5e6e', 'polymerization.js', 'scripts/polymerization.js')
    if selectors is not None and not any(fnmatch.fnmatchcase(name, pattern) for name in aliases
                                         for pattern in re.split(r'[,;\s]+', selectors) if pattern):
        return '未选中'
    if dry:
        log('通知预演：已生成脱敏汇总')
        return '断网预演未发送'
    # 通知在独立进程中执行，清除业务凭据，设置最长执行时间。
    script = '''import importlib.util, pathlib, sys
path = sys.argv[1]
if path:
    sys.path.insert(0, str(pathlib.Path(path).parent))
    spec = importlib.util.spec_from_file_location("notify", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
else:
    import notify as module
module.send(sys.argv[2], sys.argv[3])
'''
    clean_env = {k: v for k, v in os.environ.items() if k not in {'KGQQ_COOKIE', 'KGQQ_COOKIES', 'KGQQ', 'DAILY_ACCOUNTS', 'DAILY_OPTIONS'}}
    folder = os.getenv('QINGLONG_NOTIFY_DIR', '')
    roots = ([pathlib.Path(folder)] if folder else []) + [pathlib.Path('/ql/data/scripts'), pathlib.Path('/ql/scripts')]
    candidates = [('python', '')]
    candidates += [('python', str(p / 'notify.py')) for p in roots if (p / 'notify.py').is_file()]
    candidates += [('javascript', str(p / 'sendNotify.js')) for p in roots if (p / 'sendNotify.js').is_file()]
    for runtime, path in candidates:
        if runtime == 'python':
            command = [sys.executable, '-c', script, path, TITLE, body]
        else:
            command = ['node', '-e', 'Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2], process.argv[3])).catch(()=>process.exit(1))', path, TITLE, body]
        try:
            result = subprocess.run(command, env=clean_env, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=30, check=False)
            if result.returncode == 0:
                return '已发送'
        except Exception:
            pass
    log('⚠️ 通知模块不可用或发送失败，保留业务退出码')
    return '发送失败'


def counters(stats):
    return [f'📋 总数 {sum(stats[key] for key in ICONS)}', *(f'{label} {stats[key]}' for key, label in ICONS.items())]


def main():
    start = time.monotonic()
    started_at = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    accounts = list(configured_accounts())
    results = []
    configuration_error = False
    preview = False
    log(f'🎤 {TITLE} · 开始时间 {started_at} · 计划账号 {len(accounts)}')
    try:
        dry = enabled('KGQQ_DRY_RUN')
        lottery = enabled('KGQQ_LOTTERY')
        music = enabled('KGQQ_MUSIC_REWARDS')
        request_timeout()
        if not accounts:
            raise TaskError('缺少 KGQQ_COOKIE，每行一个完整 Cookie')
        migrated_dry = 'KGQQ_DRY_RUN' not in os.environ and os.getenv('DAILY_DRY_RUN') == '1'
        preview = dry or (migrated_dry and all(legacy is not None for _, legacy in accounts))
        mode = '断网预演' if preview else '混合（按账号）' if migrated_dry and any(legacy is not None for _, legacy in accounts) else '正式执行'
        log(f'运行模式 {mode}')
        seen = set()
        secrets = account_secrets(accounts)
        for index, (line, legacy) in enumerate(accounts, 1):
            results.append(run_account(index, len(accounts), line, legacy, dry, lottery, music, seen, secrets))
    except TaskError as error:
        configuration_error = True
        log(f'❌ 配置错误 · {error}')
    account_totals = {key: sum(row['status'] == key for row in results) for key in ICONS}
    failed, succeeded = account_totals['failed'], account_totals['success'] + account_totals['alreadyComplete']
    exit_code = int(configuration_error or failed > 0)
    status = ('configuration-error' if configuration_error else 'partial-failure' if failed and succeeded else
              'failure' if failed else 'dry-run' if preview else 'success')
    if preview and not exit_code:
        print('DRY_RUN_OK: validated account configuration, no network or writes')
    task_totals = {key: sum(result[key] for result in results) for key in ICONS}
    lines = ['📊 账号统计', *counters(account_totals), '📊 任务统计', *counters(task_totals)]
    for index, row in enumerate(results, 1):
        lines.append(f'账号 {index} · {ICONS[row["status"]]} · 耗时 {row["elapsedSeconds"]:.3f} 秒')
        lines.extend(f'  {ICONS[step["status"]]} · {step["name"]} · {step["message"]}' for step in row['stages'])
    footer, _ = random_text(dry_run=preview or configuration_error, timeout=3)
    delivery = notify('\n'.join([*lines, footer]), preview or configuration_error)
    finished = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    elapsed = round(time.monotonic() - start, 3)
    for line in lines:
        log(line)
    log(f'🏁 完成时间 {finished} · 耗时 {elapsed:.3f} 秒 · {status} · 通知 {delivery}')
    totals = dict(total=sum(task_totals.values()), **task_totals)
    passed = sum(row['dryRun'] and row['status'] != 'failed' for row in results)
    summary = dict(status=status, dryRun=preview, accounts=len(accounts), accountCount=len(accounts),
                   success=succeeded, failed=failed, dryRunPassed=passed, tasks=totals,
                   configurationError=configuration_error, accountResults=results, accountStatistics=account_totals,
                   taskStatistics=task_totals,
                   startTime=started_at, finishTime=finished, elapsedSeconds=elapsed, notification=delivery, exitCode=exit_code)
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
