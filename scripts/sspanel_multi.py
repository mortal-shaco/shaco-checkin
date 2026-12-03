#!/usr/bin/env python3
# name: SSPanel 多站点签到
# cron: 41 10 * * *
# SPDX-License-Identifier: GPL-3.0
# Based on ElainaMoe/SSPanel-Multi-Checkin, checkin.py
# Upstream: https://github.com/ElainaMoe/SSPanel-Multi-Checkin
# Commit: 1816b58a81202e1305d084f5d50df0e93bfded44
# Distributed under GNU GPL version 3: https://www.gnu.org/licenses/gpl-3.0.html
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU General Public License version 3.
# This program is distributed WITHOUT ANY WARRANTY; without even the implied
# warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
# 沿用现维护发布计划：每日 10:41；上游源码未声明计划。
"""独立 SSPanel 登录签到。SSPANEL_ACCOUNTS 每行：HTTPS站点|邮箱|密码。
只按前两个 | 分隔，密码中的后续 | 保留；账号之间只用换行。
兼容 websites/user_list/pwd_list 三组等长配置，以及当前目录 site/users/pwd。
新变量优先，其次完整本地配置文件，最后旧环境变量。不读取工作流私有路径。
原 SITE_ACCOUNTS 使用 `--site-accounts`，支持 HTTPS站点,邮箱:密码；兼容
SSPANEL_SITE_OPTIONS 的同站备用地址、手工确认的公告和自定义路径。
SSPANEL_DRY_RUN=1 完全断网预演；实际运行使用标准库和系统信任证书。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
# 合并 jing5460/SSr-Sign 的账户查询、可选通知与云函数入口；整体 GPL-3.0。
"""独立 SSPanel 签到；原作者 Icrons，2021/3/21，来源 jing5460/SSr-Sign/main.py。
上游许可 MIT，保留原始署名：@Time ： 2021/3/21 12:01；@Auth ： Icrons；@IDE ：PyCharm。

MIT License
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

SSPANEL_ACCOUNTS：每个非空行 HTTPS站点|邮箱|密码，仅分割前两个 |。
站点和账号从所使用的 SSPanel 站点注册/登录页获取，密码从密码管理器获取。
无源码内置凭据，无自动购买、转账、发帖操作。只支持原来的密码登录接口，
不绕过验证码或双因素认证。SSPANEL_DRY_RUN=1 完全断网，通知适配器仅在隔离断网环境中尝试执行。
原脚本未提供 cron；沿用维护版发布计划每日 10:41。兼容云函数 main_handler(event, context)。
"""

import base64
import contextlib
from dataclasses import dataclass
import fnmatch
import http.cookiejar
import importlib
import importlib.util
import io
import json
import os
from pathlib import Path
from html import unescape
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

TITLE = 'SSPanel 多站点签到'
CATALOG_ID = 'b0a70bb3b0d001db'
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
MAX_BYTES = 1048576
TIMEOUT = 15
LIMIT = 1024 * 1024
APPLICATION_KEY = 'jing5460/ssr-sign::main'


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
    """只携带可公开的固定错误描述。"""


class StopSite(TaskError):
    """站点要求手工验证或暂缓运行。"""


class UnavailableSite(TaskError):
    def __init__(self, message, page=''):
        super().__init__(message)
        self.page = page


class RefusedFormat(TaskError):
    """服务明确拒绝签到请求格式，尚未产生写入。"""


@dataclass(frozen=True)
class SiteOptions:
    backups: tuple = ()
    notices: tuple = ()
    login: str = '/auth/login'
    checkin: str = '/user/checkin'
    user: str = '/user'
    page_traffic: bool = False


DEFAULT_SITE = SiteOptions()
VERIFY = re.compile(r'验证码|人机验证|安全验证|二次验证|双因素|风控|尝试次数过多|请求频繁|操作频繁|限流'
                    r'|captcha|turnstile|verify you are human|verification required|rate limit|too many requests|multi.factor|two.factor', re.I)


def log(text):
    print(f'[{time.strftime("%H:%M:%S")}] {text}', flush=True)


def block_network():
    def denied(*args, **kwargs):
        raise OSError('dry-run 禁止网络')
    socket.socket = denied
    socket.create_connection = denied
    socket.getaddrinfo = denied


def lines(value):
    return [line for line in value.splitlines() if line.strip()]


def site_url(url):
    try:
        parts = urllib.parse.urlsplit(url)
        port = parts.port
    except ValueError:
        raise TaskError('站点地址格式错误') from None
    if (parts.scheme != 'https' or not parts.hostname or parts.username
            or parts.password or parts.query or parts.fragment
            or any(c.isspace() for c in url)):
        raise TaskError('站点必须是无凭据、查询参数及片段的 HTTPS 地址')
    host = parts.hostname
    netloc = f'[{host}]' if ':' in host else host
    if port and port != 443:
        netloc += f':{port}'
    return urllib.parse.urlunsplit(('https', netloc, parts.path.rstrip('/'), '', ''))


def validate_account(url, email, password):
    email = email.strip()
    if not email or '@' not in email or not password or any(ord(char) < 32 for char in email):
        raise TaskError('邮箱或密码缺失，或邮箱格式错误')
    return site_url(url.strip()), email, password


def load_accounts(allow_empty=False):
    if 'SSPANEL_ACCOUNTS' in os.environ:
        records = lines(os.environ['SSPANEL_ACCOUNTS'])
        accounts = []
        for record in records:
            fields = record.split('|', 2)
            accounts.append(tuple(fields) if len(fields) == 3 else None)
        return accounts
    files = [Path(name) for name in ('site', 'users', 'pwd')]
    present = [p.is_file() for p in files]
    if any(present):
        if not all(present):
            raise TaskError('兼容配置文件不完整，需要 site、users、pwd 三个文件')
        try:
            values = [p.read_text(encoding='utf-8') for p in files]
        except (OSError, UnicodeError):
            raise TaskError('无法读取兼容配置文件') from None
    else:
        values = [os.environ.get(name, '') for name in ('websites', 'user_list', 'pwd_list')]
    if allow_empty and not any(values):
        return []
    # 旧配置不静默压缩中间空行，以免把其他账号的密码配给错误邮箱。
    groups = [v.splitlines() for v in values]
    if not all(groups) or len({len(g) for g in groups}) != 1:
        raise TaskError('请配置 SSPANEL_ACCOUNTS，或提供行数一致的旧站点、邮箱、密码配置')
    return list(zip(*groups))


def linked_accounts():
    records = []
    for line in lines(os.environ.get('SITE_ACCOUNTS', '')):
        site, comma, credential = line.partition(',')
        email, colon, password = credential.partition(':')
        records.append((site, email, password) if comma and colon else None)
    return records



def jcqd_sites():
    values = list(dict.fromkeys(item.strip() for item in os.getenv("JCQD_TASKS", "ikuuu").split(",")))
    if not set(values) <= {"ikuuu", "v2free", "gw"}:
        raise TaskError("JCQD_TASKS 仅支持 ikuuu、v2free、gw")
    return values


def jcqd_credentials():
    if "JCQD_ACCOUNTS" in os.environ:
        return [raw for raw in os.environ["JCQD_ACCOUNTS"].splitlines() if raw.strip()]
    name, password = os.getenv("jcuname", ""), os.getenv("jcpasswd", "")
    return [f"{name}|{password}"] if name.strip() and password else []


def jcqd_accounts():
    sites = {"v2free": "https://w1.v2free.top", "gw": "https://m.mmomm.io"}
    selected = [sites[name] for name in jcqd_sites() if name in sites]
    records = []
    credentials = jcqd_credentials()
    if selected and not credentials:
        raise TaskError("请配置 JCQD_ACCOUNTS 或旧 jcuname、jcpasswd")
    for origin in selected:
        for raw in credentials:
            name, separator, password = raw.partition("|")
            records.append((origin, name, password) if separator and name.strip() and password else None)
    return records


def path_option(value):
    if (not isinstance(value, str) or not re.fullmatch(r'/(?!/)[a-zA-Z\d/_.~%-]+', value)
            or re.search(r'%(?![0-9a-f]{2})|%(?:00|2e|2f|5c)', value, re.I)
            or any(part in ('.', '..') for part in value.split('/'))):
        raise TaskError('SSPANEL_SITE_OPTIONS 的自定义接口须为同站相对路径')
    return value


def site_list(value, limit, notices=False):
    if not isinstance(value, list) or len(value) > limit or any(not isinstance(item, str) for item in value):
        raise TaskError('SSPANEL_SITE_OPTIONS 的备用站或公告页格式错误')
    if not notices:
        return tuple(dict.fromkeys(site_url(item) for item in value))
    checked = []
    for item in value:
        url = urllib.parse.urlsplit(item)
        site_url(urllib.parse.urlunsplit(url._replace(query='', fragment='')))
        if url.fragment:
            raise TaskError('SSPANEL_SITE_OPTIONS 公告页不能有片段')
        checked.append(item)
    return tuple(dict.fromkeys(checked))


def load_site_options():
    source = os.environ.get('SSPANEL_SITE_OPTIONS')
    options, owners = {}, {}
    if not source:
        return options, owners
    try:
        settings = json.loads(source)
    except ValueError:
        raise TaskError('SSPANEL_SITE_OPTIONS 须为 JSON 对象') from None
    if not isinstance(settings, dict):
        raise TaskError('SSPANEL_SITE_OPTIONS 须为 JSON 对象')
    valid = {'backupSites', 'noticePages', 'loginPath', 'checkinPath', 'userPath', 'pageTraffic'}
    for url, fields in settings.items():
        if not isinstance(fields, dict) or set(fields) - valid or not isinstance(fields.get('pageTraffic', False), bool):
            raise TaskError('SSPANEL_SITE_OPTIONS 含无效的配置项')
        primary = site_url(url)
        backups = tuple(item for item in site_list(fields.get('backupSites', []), 5) if item != primary)
        if primary in options or any(owners.get(item, primary) != primary for item in (primary, *backups)):
            raise TaskError('同一个站点或备用站须属于同一 SSPanel 配置')
        options[primary] = SiteOptions(backups, site_list(fields.get('noticePages', []), 3, notices=True),
                                       path_option(fields.get('loginPath', DEFAULT_SITE.login)),
                                       path_option(fields.get('checkinPath', DEFAULT_SITE.checkin)),
                                       path_option(fields.get('userPath', DEFAULT_SITE.user)), fields.get('pageTraffic', False))
        owners.update(dict.fromkeys((primary, *backups), primary))
    return options, owners


def unique_accounts(records, owners, exclude=()):
    def key(record):
        try:
            base, email, _ = validate_account(*record)
        except (TaskError, TypeError):
            return None
        return owners.get(base, base), email.casefold()

    seen = {key(record) for record in exclude}
    for record in records:
        account = key(record)
        if account is None or account not in seen:
            yield record
            seen.add(account)


def numeric_setting(name, default, low, high):
    try:
        value = float(os.environ.get(name, str(default)))
        if not low <= value <= high:
            raise ValueError
        return value
    except ValueError:
        raise TaskError(f'{name} 必须在 {low} 至 {high} 之间') from None


def origin(url):
    p = urllib.parse.urlsplit(url)
    return p.scheme, p.hostname, p.port or 443


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if origin(req.full_url) != origin(newurl):
            raise TaskError('拒绝跨站或降级重定向')
        if req.get_method() != 'GET':
            raise TaskError('提交意外返回重定向，须在官网确认处理状态')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Client:
    def __init__(self, base, timeout):
        self.base, self.timeout = base, timeout
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookies), SafeRedirect())

    def request(self, path='', data=None, expect_json=False, as_text=False, *, phase='read', referer='/user', empty=False):
        if os.environ.get('SSPANEL_DRY_RUN', '').lower() in TRUE:
            raise TaskError('断网预演禁止请求')
        headers = {'User-Agent': 'Mozilla/5.0 SSPanel-Multi-Checkin/1.0',
                   'Referer': self.base + referer}
        if data is not None:
            headers['Content-Type'] = 'application/x-www-form-urlencoded; charset=UTF-8'
            data = urllib.parse.urlencode(data).encode('utf-8')
        if empty:
            headers['X-Requested-With'] = 'XMLHttpRequest'
            headers['Accept'] = 'application/json, text/javascript, */*; q=0.01'
            headers['Content-Length'] = '0'
            config = urllib.parse.urlsplit(self.base)
            headers['Origin'] = urllib.parse.urlunsplit((config.scheme, config.netloc, '', '', ''))
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method='POST' if empty else None)
        try:
            try:
                response = self.opener.open(req, timeout=self.timeout)
            except urllib.error.HTTPError as exc:
                response = exc
            with response:
                status = response.code
                if status in (403, 412, 418, 429) or str(response.headers.get('cf-mitigated', '')).lower() == 'challenge':
                    raise StopSite(f'服务要求人工验证或限制访问（HTTP {status}）')
                if status == 503 and response.headers.get('Retry-After'):
                    raise StopSite('服务要求暂缓请求（HTTP 503）')
                raw = response.read(MAX_BYTES + 1)
                if len(raw) > MAX_BYTES:
                    raise TaskError('接口响应超过大小上限')
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            reason = getattr(exc, 'reason', exc)
            if phase in ('preflight', 'login') and isinstance(reason, (TimeoutError, ConnectionError, socket.gaierror)):
                raise UnavailableSite('站点连接不可用或超时') from None
            raise TaskError('网络、证书或超时错误') from None
        text = raw.decode('utf-8', errors='replace')
        if re.search(r'/cdn-cgi/challenge-platform/|<title>Just a moment|<title>[^<]*(?:安全验证|人机验证)', text, re.I):
            raise StopSite('网站出现验证页面，请在官网完成')
        if status != 200:
            hint = re.sub(r'<[^>]*>', ' ', text).strip() if len(text) < 1000 else ''
            if VERIFY.search(hint):
                raise StopSite('服务提示验证或限流，请在官网核对')
            if phase in ('preflight', 'login') and status in (404, 405, 502, 503, 504):
                raise UnavailableSite(f'站点登录暂不可用（HTTP {status}）', text)
            if phase == 'checkin' and status in (405, 415):
                raise RefusedFormat(f'站点拒绝该签到请求格式（HTTP {status}）')
            raise TaskError(f'接口 HTTP 状态异常：{status}')
        if not expect_json:
            return text if as_text else None
        try:
            payload = json.loads(raw)
        except (ValueError, UnicodeError):
            if phase == 'login' and notice_origins(text):
                raise UnavailableSite('登录端点返回域名公告页', text) from None
            raise StopSite('登录或签到未返回有效 JSON，请使用官网核对是否有人工验证') from None
        if not isinstance(payload, dict):
            raise TaskError('接口 JSON 结构不符合 SSPanel 契约')
        if str(payload.get('code')) in ('403', '429') or any(
            VERIFY.search(str(payload.get(key) or '')) for key in ('msg', 'message', 'error')
        ):
            raise StopSite('服务提示验证码、限流或风控，请使用官网处理')
        return payload


def notice_origins(page):
    match = re.search(r'\bconst\s+DOMAINS\s*=\s*\[([\s\S]*?)\]', page)
    if not match or not re.search(r'最新域名|UPDATE_DATE', page):
        return set()
    listing = re.sub(r'/\*[\s\S]*?\*/|(?m:^\s*//[^\n]*)', '', match[1])
    urls = re.findall(r'\burl\s*:\s*[\'\"](https://[^\'\"\s]+)[\'\"]', listing, re.I)
    origins = set()
    for url in urls:
        try:
            origins.add(origin(site_url(url)))
        except TaskError:
            continue
    return origins


def ordered_backups(base, timeout, options, page):
    backups = [candidate for candidate in options.backups if candidate != base]
    if not backups:
        return []
    announced = notice_origins(page)
    for page_url in options.notices:
        url = urllib.parse.urlsplit(page_url)
        public_base = urllib.parse.urlunsplit((url.scheme, url.netloc, '', '', ''))
        route = urllib.parse.urlunsplit(('', '', url.path, url.query, ''))
        try:
            announced.update(notice_origins(Client(public_base, timeout).request(route, as_text=True)))
        except StopSite:
            raise
        except TaskError:
            log('⚠️ 备用域公告暂不可读，沿用本人填写的顺序')
    return sorted(backups, key=lambda candidate: origin(candidate) not in announced)


def establish_session(base, email, password, client, options, warmup, delay, initial_problem=None):
    sites = [base] if initial_problem is None else ordered_backups(base, client.timeout, options, initial_problem.page)
    if not sites:
        raise initial_problem
    for index, address in enumerate(sites):
        if address != base:
            client = Client(address, client.timeout)
        try:
            if warmup and address != base:
                client.request(phase='preflight')
                time.sleep(delay)
                client.request(phase='preflight')
            payload = client.request(options.login, {'email': email, 'passwd': password, 'code': ''}, True,
                                     phase='login', referer=options.user)
        except UnavailableSite as exc:
            if address == base:
                sites.extend(ordered_backups(base, client.timeout, options, exc.page))
            if index + 1 == len(sites):
                raise
            log('⚠️ 登录端点不可用，尝试本人事先确认的同站备用地址')
            continue
        if not succeeded(payload) or not list(client.cookies):
            raise TaskError('登录业务结果或会话未确认，不执行签到')
        return client, payload


def succeeded(payload):
    # SSPanel 原接口的业务字段为 ret；HTTP 200 本身不算签到成功。
    value = payload.get('ret')
    return type(value) in (bool, int, str) and value in (True, 1, '1')


def already_done(payload):
    value = payload.get('ret')
    message = payload.get('msg')
    return (value in (0, '0') and isinstance(message, str)
            and bool(re.search(r'今日(?:已经?|已)签到|今天(?:已经?|已)签到|您似乎已经签到|already\s+(?:checked\s*in|signed\s*in)', message, re.I)))


def identity(payload, credentials):
    containers = [payload]
    for key in ('data', 'user'):
        if isinstance(payload.get(key), dict):
            containers.append(payload[key])
    for container in containers:
        for key in ('nickname', 'username', 'display_name', 'displayName', 'public_uid', 'uid'):
            value = container.get(key)
            if not isinstance(value, (str, int)) or isinstance(value, bool):
                continue
            text = str(value)
            # 保留官方公开身份；明确凭据值、邮箱、手机号及控制字符不得进入日志。
            if (not text or any(secret and secret in text for secret in credentials)
                    or '@' in text or re.search(r'(?<!\d)1[3-9]\d{9}(?!\d)', text)
                    or any(ord(c) < 32 or ord(c) == 127 for c in text)):
                continue
            log('官方账号身份：' + text)
            return


def account_info(page, credentials):
    """只读取 editXY 展示字段；查询不可用不推翻已经验证的签到。"""
    found = 0
    for key, title in (('Class', '用户等级'), ('Class_Expire', '到期时间'),
                       ('Unused_Traffic', '剩余流量')):
        match = re.search(r'\[\s*"' + key + r'"\s*,\s*"([^"\r\n]*)"\s*\]', page)
        if not match:
            continue
        value = unescape(re.sub(r'<[^>]*>', '', match.group(1))).strip()
        # 不输出原始页面、任意消息、标记属性、邮箱、手机号或疑似密钥。
        patterns = {'Class': r'[\dA-Za-z\u4e00-\u9fff ._-]{1,24}',
                    'Class_Expire': r'[\d\s:/+.TZ-]{1,40}|永久|永不过期',
                    'Unused_Traffic': r'[\d\s.,+-]+(?:[KMGTPEkmgtpe]?[Bb](?:[Ii][Bb])?|字节)?'}
        if (not re.fullmatch(patterns[key], value)
                or any(secret and secret in value for secret in credentials)
                or re.search(r'(?<!\d)1[3-9]\d{9}(?!\d)', value)):
            log(f'⏭️ {title}：字段无法安全展示')
            continue
        log(f'{title}：{value}')
        found += 1
    return found


def safe_amount(value):
    if isinstance(value, (str, int, float)) and re.fullmatch(r'\d+(?:\.\d+)?\s*(?:[KMGTPE]?i?B|bytes?|字节|兆|吉)?', str(value).strip(), re.I):
        return str(value).strip()
    return None


def show_traffic(payload):
    traffic = payload.get('trafficInfo')
    traffic = traffic if isinstance(traffic, dict) else {}
    for name, value in (('总套餐', payload.get('traffic')), ('已使用', traffic.get('lastUsedTraffic')), ('剩余流量', traffic.get('unUsedTraffic'))):
        if amount := safe_amount(value):
            log(f'{name}：{amount}')
    message = payload.get('msg')
    if isinstance(message, str):
        reward = re.search(r'(?:获得了?|拿到了?)\s*(\d+(?:\.\d+)?\s*[KMGTPE]?i?B)\s*流量', message, re.I)
        if reward:
            log('签到奖励：' + reward[1])


def show_page_traffic(page):
    wrapper = re.search(r'\boriginBody\s*=\s*[\'\"]([A-Za-z0-9+/=\s]+)[\'\"]', page)
    if wrapper:
        try:
            page = base64.b64decode(wrapper[1]).decode('utf-8', errors='replace')
        except ValueError:
            return 0
    chart = re.search(r'\btrafficDountChat\s*\(\s*[\'\"][^\'\"]+[\'\"]\s*,\s*[\'\"]([^\'\"]+)[\'\"]'
                      r'\s*,\s*[\'\"]([^\'\"]+)[\'\"]', page)
    if chart:
        found = 0
        for title, item in zip(('今日已用', '剩余流量'), chart.groups()):
            if amount := safe_amount(item):
                log(f'{title}：{amount}')
                found += 1
        return found
    text = re.sub(r'<[^>]*>', ' ', page)
    amount = r'(\d+(?:\.\d+)?\s*[KMGTPE]?i?B)\b'
    today = re.search(r'(?:今日已用|Today\s*Used)\s*[:：]?\s*' + amount, text, re.I)
    remaining = re.search(r'(?:剩余流量|可用流量|Remaining\s*Traffic|Available\s*Traffic)\s*[:：]?\s*' + amount, text, re.I)
    for title, match in (('今日已用', today), ('剩余流量', remaining)):
        if match:
            log(f'{title}：{match[1]}')
    return int(bool(today)) + int(bool(remaining))


def run_account(index, record, dry, timeout, delay, options, owners, stopped, legacy=False, check_only=False):
    started = time.monotonic()
    stats = {'total': 4, 'success': 0, 'alreadyComplete': 0, 'skipped': 0, 'failure': 0}
    stage = 0
    tick = started
    family = None
    try:
        if record is None:
            raise TaskError('账号行必须包含站点、邮箱和密码三个字段')
        base, email, password = validate_account(*record)
        family = owners.get(base, base)
        site = options.get(family, DEFAULT_SITE)
        if family in stopped:
            log(f'⏭️ 账号 {index} 所用站点已停止自动请求')
            stats['skipped'] = stats['total']
            log(f'账号 {index} 统计：总任务 {stats["total"]}，全部跳过，耗时 {time.monotonic()-started:.2f} 秒')
            return False, stats
        client = None if dry else Client(base, timeout)
        initial_problem = None
        for stage, title in enumerate(('站点预热与连接验证', '账号登录', '每日签到', '查询账号与流量'), 1):
            tick = time.monotonic()
            log(f'账号 {index} 阶段 {stage}/4：{title}')
            if dry:
                log(f'⏭️ 账号 {index} 阶段 {stage} 配置有效；断网预演，不发送请求（耗时 {time.monotonic()-tick:.2f} 秒）')
                stats['skipped'] += 1
                continue
            if stage == 1:
                if legacy:
                    stats['skipped'] += 1
                    log(f'⏭️ 账号 {index} 沿用旧入口的直接登录流程（耗时 {time.monotonic()-tick:.2f} 秒）')
                    continue
                try:
                    client.request(phase='preflight')
                    time.sleep(delay)
                    client.request(phase='preflight')
                except UnavailableSite as exc:
                    if not site.backups:
                        raise
                    initial_problem = exc
                    stats['skipped'] += 1
                    log(f'⚠️ 账号 {index} 主站预热不可用，后续检查已核实备用站（耗时 {time.monotonic()-tick:.2f} 秒）')
                    continue
            elif stage == 2:
                client, payload = establish_session(base, email, password, client, site, not legacy, delay, initial_problem)
                identity(payload, (email, password))
            elif stage == 3:
                if check_only:
                    stats['skipped'] += 1
                    log(f'⏭️ 账号 {index} 只读模式跳过签到（耗时 {time.monotonic()-tick:.2f} 秒）')
                    continue
                try:
                    payload = client.request(site.checkin, {}, True, phase='checkin', referer=site.user)
                except RefusedFormat as exc:
                    log(f'⚠️ {exc}；使用空请求体尝试一次')
                    payload = client.request(site.checkin, expect_json=True, empty=True, phase='checkin', referer=site.user)
                identity(payload, (email, password))
                if already_done(payload):
                    stats['alreadyComplete'] += 1
                    log(f'☑️ 账号 {index} 今日已签到（耗时 {time.monotonic()-tick:.2f} 秒）')
                    continue
                if not succeeded(payload):
                    raise TaskError('签到业务结果失败或无法确认')
                show_traffic(payload)
            else:
                if legacy and not site.page_traffic and not check_only:
                    stats['skipped'] += 1
                    log(f'⏭️ 账号 {index} 未启用用户中心查询（耗时 {time.monotonic()-tick:.2f} 秒）')
                    continue
                try:
                    page = client.request(site.user, as_text=True)
                    found = account_info(page, (email, password)) + (show_page_traffic(page) if site.page_traffic else 0)
                    if not found:
                        stats['skipped'] += 1
                        log(f'⏭️ 账号 {index} 未提供可展示的 editXY 字段（耗时 {time.monotonic()-tick:.2f} 秒）')
                        continue
                    log(f'账号 {index} 已读取 {found} 项账户信息')
                except StopSite:
                    raise
                except Exception:
                    stats['skipped'] += 1
                    log(f'⚠️ 账号 {index} 信息查询不可用，保留已验证签到结果（耗时 {time.monotonic()-tick:.2f} 秒）')
                    continue
            stats['success'] += 1
            log(f'✅ 账号 {index} 阶段 {stage} 已验证成功（耗时 {time.monotonic()-tick:.2f} 秒）')
        ok = True
    except Exception as exc:
        ok = False
        if family is not None and isinstance(exc, StopSite):
            stopped.add(family)
        stats['failure'] += 1
        stats['skipped'] = stats['total'] - stats['success'] - stats['alreadyComplete'] - stats['failure']
        reason = str(exc) if isinstance(exc, TaskError) else '执行异常，已隐藏详情'
        log(f'❌ 账号 {index} 阶段 {stage}/4：{reason}；后续阶段跳过（耗时 {time.monotonic()-tick:.2f} 秒）')
    log(f'账号 {index} 统计：总任务 {stats["total"]}，成功 {stats["success"]}，已完成 {stats["alreadyComplete"]}，跳过 {stats["skipped"]}，失败 {stats["failure"]}，耗时 {time.monotonic()-started:.2f} 秒')
    return ok, stats


class NoRedirect(urllib.request.HTTPRedirectHandler):
    # 不向重定向目标转发账号、密码或通知密钥。
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def notification_client():
    return urllib.request.build_opener(
        NoRedirect(), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def notification_request(opener, url, data=None, headers=None, as_json=True, raw=False):
    if os.environ.get("SSPANEL_DRY_RUN", "").lower() in TRUE:
        raise TaskError("断网预演禁止请求")
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise TaskError("请求地址必须为无内嵌凭据的 HTTPS 地址")
    body = data if raw else (urllib.parse.urlencode(data).encode() if data is not None else None)
    request_headers = {"User-Agent": "SSPanel-Qinglong/1.0"}
    request_headers.update(headers or {})
    req = urllib.request.Request(url, data=body, headers=request_headers)
    try:
        with opener.open(req, timeout=TIMEOUT) as response:
            content = response.read(LIMIT + 1)
        if len(content) > LIMIT:
            raise TaskError("响应超过大小限制")
        text = content.decode("utf-8")
        return json.loads(text) if as_json else text
    except TaskError:
        raise
    except urllib.error.HTTPError as exc:
        raise TaskError(f"HTTP 请求失败（状态码 {exc.code}，不自动重试）") from None
    except Exception:
        raise TaskError("请求失败：网络、超时或响应格式异常") from None


def legacy_notify(body):
    """保留原五个可选渠道；独立密钥仍为可选配置。"""
    jobs = []
    env = os.environ
    if env.get("SendKey"):
        jobs.append(("Server酱", "https://sctapi.ftqq.com/" + urllib.parse.quote(env["SendKey"], safe="") + ".send",
                     {"text": TITLE, "desp": body}, lambda p: p.get("code") == 0))
    if env.get("ktkey"):
        jobs.append(("酷推", "https://push.xuthus.cc/send/" + urllib.parse.quote(env["ktkey"], safe=""),
                     body.encode(), lambda p: p.get("code") == 200))
    if env.get("QmsgKey"):
        jobs.append(("Qmsg", "https://qmsg.zendee.cn/send/" + urllib.parse.quote(env["QmsgKey"], safe=""),
                     {"msg": body}, lambda p: p.get("success") is True))
    if env.get("tele_bot_token"):
        jobs.append(("Telegram", env.get("tele_api_url", "https://api.telegram.org").rstrip("/") +
                     "/bot" + urllib.parse.quote(env["tele_bot_token"], safe=":") + "/sendMessage",
                     {"chat_id": env.get("tele_user_id", ""), "text": body}, lambda p: p.get("ok") is True))
    if env.get("push_token"):
        jobs.append(("Pushplus", "https://www.pushplus.plus/send",
                     {"token": env["push_token"], "title": TITLE, "content": body}, lambda p: p.get("code") == 200))
    statuses = []
    for name, url, data, check in jobs:
        try:
            headers = None
            if name == "Pushplus":
                data = json.dumps(data).encode("utf-8")
                headers = {"Content-Type": "application/json"}
            payload = notification_request(notification_client(), url, data, headers=headers, raw=isinstance(data, bytes))
            state = "已发送" if isinstance(payload, dict) and check(payload) else "未获成功确认"
            statuses.append(name + "：" + state)
            log(f"{name} 通知：" + state)
        except Exception:
            statuses.append(name + "：失败")
            log(f"{name} 通知失败（详情已隐藏，不改变业务退出码）")
    return "；".join(statuses)


def notification_worker():
    # 独立进程限制通知插件耗时、隔离其输出；断网预演同时禁止插件启动外部进程。
    body = sys.stdin.read()
    dry = os.environ.get('SSPANEL_DRY_RUN', '').lower() in TRUE
    if dry:
        block_network()
        def denied(*args, **kwargs):
            raise OSError('dry-run 禁止子进程')
        subprocess.Popen = denied
        os.system = denied
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        try:
            module = importlib.import_module('notify')
        except ImportError:
            module = None
        paths = []
        if os.environ.get('QINGLONG_NOTIFY_DIR'):
            paths.append(Path(os.environ['QINGLONG_NOTIFY_DIR']) / 'notify.py')
        paths.extend([Path('/ql/data/scripts/notify.py'), Path('/ql/scripts/notify.py')])
        if module is None:
            for path in paths:
                if path.is_file():
                    spec = importlib.util.spec_from_file_location('ql_notify', path)
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    break
        if module is not None and callable(getattr(module, 'send', None)):
            module.send(TITLE, body)
            return 0
        if not dry:
            js_paths = [p.with_name('sendNotify.js') for p in paths]
            for path in js_paths:
                if path.is_file():
                    code = 'const fs=require("fs");const n=require(process.argv[1]);Promise.resolve(n.sendNotify(process.argv[2],fs.readFileSync(0,"utf8"))).catch(()=>process.exit(1));'
                    return subprocess.run(['node', '-e', code, str(path), TITLE], input=body,
                                          text=True, stdout=subprocess.DEVNULL,
                                          stderr=subprocess.DEVNULL, timeout=15).returncode
    return 3


def notify(body, dry):
    switch = os.environ.get('QINGLONG_NOTIFY', 'auto').lower()
    if switch in FALSE:
        return '已关闭'
    if switch not in TRUE | {'auto'}:
        return '通知开关无效，未发送'
    if switch == 'auto' and 'QINGLONG_NOTIFY_SCRIPTS' in os.environ:
        selectors = re.split(r'[,;\s]+', os.environ['QINGLONG_NOTIFY_SCRIPTS'].strip())
        names = [CATALOG_ID, 'a5843af909a36789', 'checkin.py', 'sspanel_multi.py',
                 'scripts/sspanel_multi.py', 'task_a5843af9.py', 'scripts/task_a5843af9.py',
                 '757bc6292780fb17', 'jcqd.py', 'scripts/jcqd.py', Path(__file__).name, Path(__file__).as_posix()]
        for root in ('/ql/data/scripts', '/ql/scripts'):
            try:
                names.append(Path(__file__).resolve().relative_to(root).as_posix())
            except ValueError:
                pass
        if not any(fnmatch.fnmatch(name, pattern) for pattern in selectors if pattern for name in names):
            return '未在通知选择列表中'
    # 本候选属于默认列出的定时账号任务；显式选择列表替换该默认。
    optional = legacy_notify(body) if not dry else ""
    suffix = ("；" + optional) if optional else ""
    try:
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--notify-worker'],
                                input=body, text=True, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=20)
        if result.returncode == 0:
            return '断网通知适配器已执行' if dry else '青龙已发送' + suffix
        return '断网预演未投递（通知不可用或网络被禁止）' if dry else '青龙通知不可用或发送失败' + suffix
    except (OSError, subprocess.TimeoutExpired):
        return '通知不可用或超时' + suffix


def main(args=()):
    started = time.monotonic()
    jcqd = '--jcqd' in args
    legacy = '--site-accounts' in args
    check_only = '--auth-check' in args
    dry = (os.environ.get('SSPANEL_DRY_RUN', '').lower() in TRUE
           or jcqd and os.environ.get('JCQD_DRY_RUN', '').lower() in TRUE)
    log('🚀 ========== ' + TITLE + ' ==========')
    log('🕒 开始时间：' + time.strftime('%Y-%m-%d %H:%M:%S'))
    log('运行模式：' + ('断网预演' if dry else '只读账号检查' if check_only else '实际签到')
        + ('；原 jcqd 调度' if jcqd else '；原 SITE_ACCOUNTS 调度' if legacy else '；默认调度'))
    accounts, results = [], []
    config_error = False
    duplicates = 0
    stopped = set()
    try:
        if set(args) - {'--site-accounts', '--auth-check', '--jcqd'} or legacy and jcqd:
            raise TaskError('命令只支持 --site-accounts、--auth-check、--jcqd；两种旧调度不可同时使用')
        options, owners = load_site_options()
        regular = load_accounts(allow_empty=legacy or jcqd)
        if jcqd:
            raw, excluded = jcqd_accounts(), [*regular, *linked_accounts()]
        elif legacy:
            raw, excluded = linked_accounts(), regular
        else:
            raw, excluded = regular, ()
        if not raw and not jcqd:
            raise TaskError('账号列表为空')
        accounts = list(unique_accounts(raw, owners, excluded))
        duplicates = len(raw) - len(accounts)
        timeout = numeric_setting('SSPANEL_TIMEOUT', 20, 1, 120)
        delay = numeric_setting('SSPANEL_WARMUP_SECONDS', 10, 0, 60)
        log(f'账号数量：{len(accounts)}')
        for index, record in enumerate(accounts, 1):
            results.append(run_account(index, record, dry, timeout, delay, options, owners, stopped, legacy or jcqd, check_only))
    except TaskError as exc:
        config_error = True
        log(f'账号数量：{len(accounts)}')
        log('❌ 配置错误：' + str(exc))
    except Exception:
        config_error = True
        log(f'账号数量：{len(accounts)}；❌ 配置读取失败，已隐藏详情')
    successful = sum(ok for ok, stats in results)
    failed = len(accounts) - successful
    exit_code = 1 if config_error or failed else 0
    status = ('configuration-error' if config_error else
              'partial-failure' if failed and successful else
              'failure' if failed else 'dry-run' if dry else 'skipped' if not accounts else 'success')
    totals = {key: sum(stats[key] for ok, stats in results)
              for key in ('total', 'success', 'alreadyComplete', 'skipped', 'failure')}
    body = (f'状态：{status}；账号总数 {len(accounts)}，成功 {successful}，失败 {failed}，'
            f'重复跳过 {duplicates}；配置错误 {int(config_error)}。')
    if dry:
        body += ' 断网预演，成功数仅表示参数检查通过，未实际签到。'
    idle = jcqd and not raw if not config_error else False
    _ql_run_footer, _ = random_text(dry_run=dry or bool(stopped) or idle, timeout=3.0)
    account_lines = [f'账号 {index}：成功 {stats["success"]}，已完成 {stats["alreadyComplete"]}，'
                     f'跳过 {stats["skipped"]}，失败 {stats["failure"]}'
                     for index, (_, stats) in enumerate(results, 1)]
    notification = '未选中站点' if idle else notify('\n'.join([body, *account_lines, _ql_run_footer]), dry)
    log('----------------------------------------')
    log(body)
    log('子任务统计：' + json.dumps(totals, ensure_ascii=False))
    log(f'通知状态：{notification}；总耗时 {time.monotonic()-started:.2f} 秒')
    log('完成时间：' + time.strftime('%Y-%m-%d %H:%M:%S') + '；最终状态：' + status)
    print('TASK_SUMMARY=' + json.dumps({'applicationKey': APPLICATION_KEY, 'status': status,
          'dryRun': dry, 'accounts': len(accounts), 'success': successful, 'failure': failed,
          'duplicates': duplicates, 'configurationError': config_error, 'tasks': totals, 'notification': notification,
          'accountResults': [{'account': index, 'ok': ok, 'tasks': stats} for index, (ok, stats) in enumerate(results, 1)],
          'exitCode': exit_code}, ensure_ascii=False, separators=(',', ':')), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


def main_handler(event, context):
    return {'exitCode': main()}


if __name__ == '__main__':
    if sys.argv[1:] == ['--notify-worker']:
        try:
            sys.exit(notification_worker())
        except Exception:
            sys.exit(1)
    sys.exit(main(sys.argv[1:]))
