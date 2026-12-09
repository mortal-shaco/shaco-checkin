#!/usr/bin/env python3
# name: AgentRouter签到
# cron: 17 1 * * *
# SPDX-License-Identifier: MIT
# 上游作者：88lin
# 上游仓库：https://github.com/88lin/agentrouter-auto-signin
# 钱包查询参考：https://github.com/jiang7f/checkin-agentrouter
# qinglong-notification-tasks: 检查账号配置,读取站点公开配置,读取现有额度及身份,正常登录并核对签到,回读验收和余额变化,站点诊断,查询站点余额

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import argparse
import asyncio
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from dataclasses import dataclass, field
from datetime import datetime
import fnmatch
import hashlib
import hmac
from html.parser import HTMLParser
from importlib import import_module, util
from inspect import isawaitable
from io import StringIO
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import parse_qs, urljoin, urlsplit


def stamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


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


TITLE='AgentRouter签到'
ID='81684dd327c48211'
DEFAULT='https://ps.air-outer.com'
OFFICIAL_HOSTS={'agentrouter.org','ps.air-outer.com'}
AUTHORIZE='https://github.com/login/oauth/authorize'
DEFAULT_APP='Ov23lidtiR4LeVZvVRNL'
RISK=re.compile(r'captcha|turnstile|too many requests|banned|suspended|验证码|风控|访问受限|封禁|请求频繁|人工验证',re.I)
ENABLED = {'1', 'true', 'yes', 'on'}
DISABLED = {'', '0', 'false', 'no', 'off'}
PROXY_ENV = ('HTTPS_PROXY', 'https_proxy', 'HTTP_PROXY', 'http_proxy', 'ALL_PROXY', 'all_proxy')
TASKS = ('检查账号配置', '读取站点公开配置', '读取现有额度及身份',
         '正常登录并核对签到', '回读验收和余额变化', '站点诊断', '查询站点余额')
CONFIG, OPTIONS, BEFORE, SIGNIN, BALANCE, DIAGNOSE, WALLET = TASKS
ICONS = {'success': '✅', 'alreadyComplete': '☑️', 'skipped': '⏭️', 'failed': '❌'}
PHONE = re.compile(r'(?<!\d)(?:\+?86[ -]?)?1[3-9]\d[ -]?\d{4}[ -]?\d{4}(?!\d)|'
                   r'^\s*\+?[\d() .-]{7,}\s*$')


class TaskError(Exception):
    def __init__(self,description,result='INVALID_RESPONSE',http_status=None):
        super().__init__(description)
        self.result=result
        self.http_status=http_status


class RiskStop(TaskError):
    pass


class SafeParser(argparse.ArgumentParser):
    def error(self,message):
        raise TaskError('命令行选项无效','CONFIG_ERROR')


@dataclass
class Account:
    base: str
    method: str
    label: str=''
    login: str=field(default='',repr=False)
    secret: str=field(default='',repr=False)
    github: str=field(default='',repr=False)
    extra: dict=field(default_factory=dict,repr=False)
    uid: str=''
    proxy: str=field(default='',repr=False)
    ca: str=''
    timeout: int=25
    deadline: float=0

    def key(self):
        if self.method == 'session':
            credential = (self.uid, self.extra['session'])
        elif self.method == 'password':
            credential = (self.login, self.secret)
        else:
            credential = (self.github,)
        digest = hashlib.sha256(json.dumps(credential).encode()).digest()
        return self.base, self.method, digest


def base_url(value, *, proxy=False):
    if not isinstance(value,str) or not value.isascii() or re.search(r'[\s\x00-\x1f\x7f]',value):
        raise TaskError('站点或代理地址格式无效','CONFIG_ERROR')
    try:
        address=urlsplit(value)
        _=address.port
    except ValueError:
        raise TaskError('站点或代理地址格式无效','CONFIG_ERROR') from None
    schemes={'https','http'} if proxy else {'https'}
    if address.scheme not in schemes or not address.hostname or (not proxy and (
            address.username or address.password or address.path not in ('','/') or address.query or address.fragment)):
        raise TaskError('站点须为 HTTPS 根地址，代理须为 HTTP 或 HTTPS','CONFIG_ERROR')
    return value.rstrip('/') if proxy else f'https://{address.netloc.lower()}'


def valid_text(item, limit=4096):
    return isinstance(item,str) and 0<len(item)<=limit and not re.search(r'[\x00-\x1f\x7f]',item)


def public_uid(value):
    if type(value) in (str,int) and re.fullmatch(r'[A-Za-z0-9_-]{1,64}',str(value)) and str(value) != '0':
        return str(value)
    return ''


def cookie_fields(value):
    if isinstance(value,str):
        parts=[part.strip().partition('=') for part in value.split(';') if part.strip()]
        if any(not sep or not key.strip() for key,sep,_ in parts):
            raise TaskError('站点 Cookie 格式错误','CONFIG_ERROR')
        value={key.strip():token.strip() for key,_,token in parts}
    if not isinstance(value,dict) or any(not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,160}',key) or
           not isinstance(item,str) or re.search(r'[;\x00-\x1f\x7f]',item) for key,item in value.items()):
        raise TaskError('站点 Cookie 格式错误','CONFIG_ERROR')
    return value


def configured_account(raw, line_format='', site_default=DEFAULT, *, wallet=False):
    if isinstance(raw,str):
        if line_format == 'pipe':
            label, delimiter, rest = raw.partition('|')
            username, password_delimiter, password = rest.partition('|')
            if not delimiter or not password_delimiter:
                raise TaskError('旧密码行须为 标签|账号|密码','CONFIG_ERROR')
            raw = {'account_name': label, 'username': username, 'password': password}
        elif line_format == 'colon':
            username, delimiter, password = raw.partition(':')
            if not delimiter:
                raise TaskError('旧密码行须为 用户名:密码','CONFIG_ERROR')
            raw = {'username': username, 'password': password}
        elif raw.lstrip().startswith('{'):
            try:
                raw=json.loads(raw)
            except (ValueError,RecursionError):
                raise TaskError('每个非空账号行须为登录态值或 JSON 对象','CONFIG_ERROR') from None
        elif raw.lstrip().startswith('['):
            raise TaskError('旧浏览器账号名单只含名称，请逐行配置本人凭据','CONFIG_ERROR')
        else:
            raw={'github_session':raw.strip()}
    if not isinstance(raw,dict):
        raise TaskError('账号输入须为对象或现有 GitHub 登录态','CONFIG_ERROR')
    method=raw.get('auth_method') or ('github' if raw.get('github_session') else 'password')
    site=base_url(raw.get('base_url') or site_default)
    proxy=raw.get('proxy') or os.getenv('AGENTROUTER_PROXY','')
    if proxy:
        proxy=base_url(proxy,proxy=True)
    ca=raw.get('verify',True)
    if ca is False or (ca is not True and not isinstance(ca,str)):
        raise TaskError('请保留 TLS 证书验证','CONFIG_ERROR')
    trust=ca if isinstance(ca,str) else os.getenv('AGENTROUTER_CA_BUNDLE','')
    if trust and not Path(trust).is_file():
        raise TaskError('可信 CA 配置未指向本地文件','CONFIG_ERROR')
    uid=public_uid(raw.get('user_id'))
    if raw.get('user_id') and not uid:
        raise TaskError('user_id 须为站点公开账号编号','CONFIG_ERROR')
    extra=cookie_fields(raw.get('cookies',{}))
    label=raw.get('account_name') if isinstance(raw.get('account_name'),str) else ''
    if wallet:
        if method not in ('session', 'github', 'password') or not uid or not extra.get('session'):
            raise TaskError('余额查询需要同一站点账号的 cookies（含 session）和公开 user_id','CONFIG_ERROR')
        return Account(site, 'session', label, extra=extra, uid=uid, proxy=proxy, ca=trust)
    if method=='github':
        session=raw.get('github_session')
        if not valid_text(session) or re.search(r'[\s;]',session):
            raise TaskError('请填写本人 GitHub user_session 单独值','CONFIG_ERROR')
        return Account(site,method,label,github=session,extra=extra,uid=uid,proxy=proxy,ca=trust)
    if method=='password':
        login,secret=raw.get('username') or raw.get('email'),raw.get('password')
        if not valid_text(login,512) or not valid_text(secret) or not login.strip():
            raise TaskError('普通登录需要本人账号与密码','CONFIG_ERROR')
        return Account(site,method,label,login=login.strip(),secret=secret,extra=extra,uid=uid,proxy=proxy,ca=trust)
    raise TaskError('签到的 auth_method 须为 github 或 password，session 仅用于余额查询','CONFIG_ERROR')


def legacy_json(value):
    try:
        accounts = json.loads(value)
    except (ValueError, RecursionError):
        raise TaskError('AGENTROUTER_ACCOUNTS_JSON 须为账号对象数组','CONFIG_ERROR') from None
    if not isinstance(accounts, list):
        raise TaskError('AGENTROUTER_ACCOUNTS_JSON 须为账号对象数组','CONFIG_ERROR')
    return [(item, '') for item in accounts]


def read_config(path):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError, RecursionError):
        raise TaskError('无法读取指定的 JSON 账号配置文件','CONFIG_ERROR') from None
    if not isinstance(data, dict):
        raise TaskError('JSON 配置须为对象','CONFIG_ERROR')
    return data


def account_sources(args):
    line_format = 'pipe' if args.password_lines else 'colon' if args.colon_lines else ''
    lines = os.getenv('AGENTROUTER_ACCOUNTS', '').splitlines()
    accounts = [(line, line_format) for line in lines
                if line.strip() and not (args.colon_lines and line.lstrip().startswith('#'))]
    legacy = os.getenv('AGENTROUTER_ACCOUNTS_JSON', '')
    if legacy.strip():
        accounts.extend(legacy_json(legacy))
    if accounts:
        return accounts, {}
    if args.config:
        data = read_config(args.config)
        section = data.get('agentrouter', data)
        if not isinstance(section, dict) or not isinstance(section.get('accounts'), list):
            raise TaskError('JSON 文件须包含 agentrouter.accounts 或 accounts 数组','CONFIG_ERROR')
        return [(value, '') for value in section['accounts']], data if section is data else {}
    user,password=os.getenv('AGENTROUTER_USERNAME',''),os.getenv('AGENTROUTER_PASSWORD','')
    if user or password:
        return [({'username':user,'password':password},'')], {}
    return [], {}


def integer_setting(raw, env_name, field_name, minimum, maximum, default):
    value = os.getenv(env_name, '').strip() or raw.get(field_name)
    if value is None or value == '':
        return default
    try:
        if type(value) not in (int, str):
            raise ValueError
        return max(minimum, min(maximum, int(value)))
    except ValueError:
        raise TaskError(f'{env_name} 须为整数','CONFIG_ERROR') from None


def remaining(deadline):
    seconds = deadline - time.monotonic() if deadline else math.inf
    if seconds <= 0:
        raise TaskError('已达运行时间预算','TIMEOUT')
    return seconds


class ConsentForm(HTMLParser):
    def __init__(self,html):
        super().__init__(convert_charrefs=True)
        self.forms=[]
        self.current=None
        self.feed(html)

    def handle_starttag(self,tag,attrs):
        data=dict(attrs)
        if tag=='form':
            self.current=(data,{})
            self.forms.append(self.current)
        elif tag=='input' and self.current is not None and data.get('name') and data.get('type')=='hidden':
            self.current[1][data['name']]=data.get('value') or ''

    def handle_endtag(self,tag):
        if tag=='form':
            self.current=None


class Client:
    def __init__(self,account,stack):
        import requests
        self.network=requests
        self.account=account
        self.site=stack.enter_context(requests.Session())
        self.github=stack.enter_context(requests.Session()) if account.method=='github' else None
        for session in [self.site,self.github]:
            if session is None:
                continue
            session.verify=account.ca or True
            session.headers.update({'User-Agent':'Mozilla/5.0 AgentRouter-checkin','Accept':'application/json, text/html'})
        if account.method != 'session':
            self.use_configured_session()
        if self.github:
            for name,value in [('user_session',account.github),('__Host-user_session_same_site',account.github),('logged_in','yes')]:
                self.github.cookies.set(name,value,domain='github.com',path='/',secure=True)
        self.unit=500000
        self.session_received=False
        self.login_status=None

    def use_configured_session(self):
        host = urlsplit(self.account.base).hostname
        for key, value in self.account.extra.items():
            self.site.cookies.set(key, value, domain=host, path='/', secure=True)
        if self.account.uid:
            self.site.headers['new-api-user'] = self.account.uid

    def proxies(self, url):
        if self.account.proxy:
            return dict.fromkeys(('https', 'http'), self.account.proxy)
        if any(os.getenv(name) for name in PROXY_ENV):
            no_proxy = os.getenv('no_proxy') or os.getenv('NO_PROXY')
            return self.network.utils.get_environ_proxies(url, no_proxy=no_proxy)
        return {}

    def request(self,session,url,method='GET',*,git_page=False,attempts=1,**options):
        expected='github.com' if git_page else urlsplit(self.account.base).netloc
        address=urlsplit(url)
        if address.scheme!='https' or address.netloc!=expected or address.username or address.password:
            raise TaskError('请求目标超出当前账号的授权域','AUTH_REJECTED')
        options['proxies'] = self.proxies(url)
        for index in range(attempts):
            timeout = min(self.account.timeout, remaining(self.account.deadline))
            try:
                reply=session.request(method,url,timeout=timeout,verify=self.account.ca or True,
                                      allow_redirects=False,**options)
            except self.network.exceptions.RequestException:
                if index+1<attempts:
                    time.sleep(min(1, remaining(self.account.deadline)))
                    continue
                raise TaskError('网络请求失败或超时','NETWORK_ERROR') from None
            status=reply.status_code
            if status in (403,412,429) or (status==503 and RISK.search(reply.text[:4000])):
                reply.close()
                raise RiskStop(f'官方要求人工验证或降低频率（HTTP {status}）','RATE_LIMITED' if status==429 else 'BLOCKED',status)
            if status==401:
                reply.close()
                raise TaskError('站点要求正常登录更新会话','AUTH_REJECTED',status)
            if status not in (200,301,302,303,307,308):
                reply.close()
                if status in (500,502,503,504) and index+1<attempts:
                    time.sleep(min(1, remaining(self.account.deadline)))
                    continue
                raise TaskError(f'官方接口 HTTP {status}','HTTP_ERROR',status)
            return reply
        raise TaskError('未取得官方响应','NETWORK_ERROR')

    def api(self,route,method='GET',*,retry=False,**params):
        reply=self.request(self.site,self.account.base+route,method,attempts=3 if retry else 1,**params)
        status=reply.status_code
        try:
            if status!=200:
                raise TaskError('站点接口要求正常登录或验证','AUTH_REJECTED',status)
            if len(reply.content)>1_048_576:
                raise TaskError('官方回执超过 1 MiB','INVALID_RESPONSE',status)
            try:
                result=reply.json()
            except (ValueError, RecursionError):
                if RISK.search(reply.text[:4000]) or re.search(r'<!doctype|<html',reply.text[:500],re.I):
                    raise RiskStop('官方要求在浏览器登录或验证','BLOCKED',status) from None
                raise TaskError('站点未返回有效 JSON','INVALID_JSON',status) from None
        finally:
            reply.close()
        if not isinstance(result,dict):
            raise TaskError('业务回执字段缺失','INVALID_RESPONSE',status)
        if any(isinstance(result.get(k),str) and RISK.search(result[k]) for k in ('message','msg','detail','error')):
            raise RiskStop('官方要求在浏览器登录或验证','BLOCKED',status)
        if result.get('success') is not True:
            raise TaskError('站点没有确认业务成功','BUSINESS_ERROR',status)
        if route in ('/api/user/login','/api/oauth/github'):
            self.login_status=status
            self.session_received=any(cookie.name=='session' for cookie in self.site.cookies)
        return result.get('data')

    def site_status(self):
        options = self.api('/api/status', retry=True)
        if not isinstance(options, dict):
            raise TaskError('站点未返回有效公开配置','INVALID_RESPONSE')
        return options

    def configure(self):
        client = ''
        try:
            options = self.site_status()
        except RiskStop:
            raise
        except TaskError as error:
            if error.result == 'TIMEOUT':
                raise
            options = {}
        if isinstance(options,dict):
            value=options.get('github_client_id')
            if isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9_-]{8,128}',value):
                client=value
            candidate=quota_unit(options.get('quota_per_unit'))
            if candidate and candidate>0:
                self.unit=candidate
        if not client and urlsplit(self.account.base).hostname in OFFICIAL_HOSTS:
            client=DEFAULT_APP
        return client

    def callback(self,reply,state):
        if reply.status_code not in (301,302,303):
            return ''
        target=urlsplit(urljoin(AUTHORIZE,reply.headers.get('Location','')))
        allowed={urlsplit(self.account.base).hostname}
        if allowed & OFFICIAL_HOSTS:
            allowed|=OFFICIAL_HOSTS
        if target.scheme!='https' or target.username or target.password or target.hostname not in allowed or target.path not in (
                '/oauth/github','/api/oauth/github'):
            raise TaskError('GitHub 回调域或路径与官方授权配置不符','AUTH_REJECTED')
        query=parse_qs(target.query)
        code=query.get('code',[])
        received=query.get('state',[])
        if len(code)!=1 or not valid_text(code[0],1024) or len(received)!=1 or not hmac.compare_digest(received[0],state):
            raise TaskError('GitHub 回调没有匹配本次授权请求','AUTH_REJECTED')
        return code[0]

    def login(self,client):
        self.site.cookies.clear()
        if self.account.method=='password':
            return self.api('/api/user/login','POST',params={'turnstile':''},
                            json={'username':self.account.login,'password':self.account.secret})
        if not client:
            raise TaskError('站点未公开有效 GitHub 应用编号，请在浏览器正常登录','AUTH_REJECTED')
        state=self.api('/api/oauth/state')
        if not valid_text(state,1024) or not state.isascii():
            raise TaskError('站点未返回有效 OAuth state','AUTH_REJECTED')
        received=self.request(self.github,AUTHORIZE,git_page=True,params={'client_id':client,'state':state,'scope':'user:email'})
        try:
            code=self.callback(received,state)
            if not code:
                text=received.text
                challenge=(re.search(r'<title[^>]*>[^<]*(?:verify|验证|captcha)',text[:8000],re.I) or
                           re.search(r'<input[^>]*\bname=[\x22\x27](?:captcha|turnstile|webauthn)',text,re.I))
                if challenge:
                    raise RiskStop('请在 GitHub 浏览器中完成人工验证','BLOCKED')
                if not auth_enabled():
                    raise TaskError('请先在 GitHub 浏览器中完成应用授权','AUTH_REJECTED')
                if len(text)>1_048_576:
                    raise TaskError('GitHub 授权响应超过大小限制','AUTH_REJECTED')
                forms=[fields for attrs,fields in ConsentForm(text).forms if (attrs.get('method') or '').lower()=='post' and
                       urljoin(AUTHORIZE,attrs.get('action',''))==AUTHORIZE and fields.get('authenticity_token') and
                       fields.get('client_id')==client and fields.get('state')==state]
                if len(forms)!=1:
                    raise TaskError('GitHub 未呈现本次应用的明确授权表单，请在浏览器处理','AUTH_REJECTED')
                with self.request(self.github,AUTHORIZE,'POST',git_page=True,data={**forms[0],'authorize':'1'},
                                  headers={'Referer':AUTHORIZE}) as approved:
                    code=self.callback(approved,state)
            if not code:
                raise TaskError('GitHub 未确认授权，请在浏览器处理','AUTH_REJECTED')
        finally:
            received.close()
        return self.api('/api/oauth/github',params={'code':code,'state':state,'mode':'login'})


def auth_enabled():
    return os.getenv('AGENTROUTER_ALLOW_AUTHORIZE','0').strip().lower() in ENABLED


def quota(value):
    try:
        if type(value) in (int,float) and math.isfinite(value) and value>=0:
            return value
    except OverflowError:
        pass
    return None


def quota_unit(value):
    if isinstance(value, str) and re.fullmatch(r'[0-9]{1,20}', value):
        value = int(value)
    unit = quota(value)
    return unit if unit is not None and unit >= 1 else None


def owner(profile):
    return next((public_uid(profile.get(name)) for name in ('id','user_id','uid') if public_uid(profile.get(name))), '') if isinstance(profile,dict) else ''


def read_quota(profile):
    if not isinstance(profile,dict):
        return None,None
    return quota(profile.get('quota')),quota(profile.get('used_quota'))


def public_identity(profile, account):
    if not isinstance(profile, dict):
        return ''
    sensitive_fields = ('password', 'access_token', 'token', 'session', 'cookie',
                        'phone', 'phone_number', 'mobile', 'device_id')
    secrets = [account.secret, account.github, *account.extra.values(),
               *(profile.get(key) for key in sensitive_fields)]
    for key in ('nickname', 'display_name', 'displayName', 'username', 'id', 'uid', 'user_id'):
        value = profile.get(key)
        if key in ('id', 'uid', 'user_id'):
            value = public_uid(value)
        if not isinstance(value, str) or not value.strip() or len(value) > 256 or not value.isprintable():
            continue
        if PHONE.search(value) and (key not in ('id', 'uid', 'user_id') or len(value) >= 11):
            continue
        if any(isinstance(secret, str) and secret and
               (secret == value or len(secret) >= 4 and secret in value) for secret in secrets):
            continue
        return value
    return ''


def checkin(account,number,client_factory,options,first_known):
    begin=time.monotonic()
    stages=[]
    diagnostic={'account':f'account_{number}','provider':'agentrouter','result':'INVALID_RESPONSE','ok':False,
                'http_status':None,'login_accepted':False,'session_received':False,'claimed':False,'checked_in':None,
                'before_state':{},'after_state':{}}
    balance=reward=None
    blocked=False
    shown_identities = set()

    def stage(name,work=None,why='前置阶段未完成',*,local=False):
        nonlocal blocked
        started=time.monotonic()
        outcome,detail,data='skipped',why,None
        if work is not None:
            if options.dry and not local:
                detail='断网预演，未发出请求'
            else:
                try:
                    outcome,detail,data=work()
                except (TaskError,OSError,ValueError) as error:
                    outcome='failed'
                    blocked=True
                    detail=str(error) if isinstance(error,TaskError) else '请求或本地配置异常'
                    diagnostic.update(result=error.result if isinstance(error,TaskError) else 'UNEXPECTED_ERROR', message=detail,
                                      http_status=error.http_status if isinstance(error,TaskError) else None)
        seconds=round(time.monotonic()-started,3)
        stages.append({'name':name,'outcome':outcome,'detail':detail,'elapsedSeconds':seconds})
        log(f'{ICONS[outcome]} [{len(stages)}] {name} · {detail} · 耗时 {seconds:.3f} 秒')
        return data

    def completed(outcome,detail,value=None):
        return outcome,detail,value

    def exposed(profile):
        amount,used=read_quota(profile)
        flag=profile.get('checked_in') if isinstance(profile,dict) else None
        return {'checked_in':flag if type(flag) is bool else None,'quota':amount,'used_quota':used}

    def show_identity(profile):
        value = public_identity(profile, account)
        if value and value not in shown_identities:
            shown_identities.add(value)
            log(f'👤 官方账号 · {value}')

    def fallback_claim(client,app):
        result=client.login(app)
        identity=owner(result)
        diagnostic.update(login_accepted=isinstance(result,dict),http_status=client.login_status,session_received=client.session_received)
        if not identity:
            raise TaskError('授权回执未确认官方账号','INVALID_RESPONSE')
        if account.uid and identity!=account.uid:
            raise TaskError('官方账号与配置的用户编号不同','STATE_CONFLICT')
        show_identity(result)
        diagnostic['after_state']=exposed(result)
        client.site.headers['new-api-user']=identity
        flag=result.get('checked_in')
        diagnostic.update(checked_in=flag if type(flag) is bool else None,claimed=flag is True)
        if flag is False:
            raise TaskError('登录成功，官方明确未发放本次签到额度','NO_NEW_GRANT')
        if flag is not True:
            raise TaskError('登录成功但官方未明确确认签到','CHECKIN_UNCONFIRMED')
        first_known.add((account.base,identity))
        return completed('success','官方确认签到已发放',identity)

    log(f'🔑 {"GitHub OAuth" if account.method=="github" else "用户名密码"}')
    stage(CONFIG,lambda:completed('success','本地凭据格式通过'),local=True)
    if options.dry:
        for name in (OPTIONS, BEFORE, SIGNIN, BALANCE):
            stage(name,lambda: None)
        diagnostic.update(result='DRY_RUN',ok=True,message='断网预演通过')
    else:
        try:
            with ExitStack() as stack:
                client=client_factory(account,stack)
                app=stage(OPTIONS,lambda:completed('success','公开配置或同站兼容设置已就绪',client.configure()))
                before=None
                if not blocked and account.extra and account.uid:
                    def prior():
                        try:
                            person=client.api('/api/user/self',retry=True)
                        except RiskStop:
                            raise
                        except TaskError:
                            return completed('skipped','旧会话余额不可用，按普通登录执行')
                        if owner(person)!=account.uid:
                            raise TaskError('旧会话与配置账号身份不一致','STATE_CONFLICT')
                        show_identity(person)
                        diagnostic['before_state']=exposed(person)
                        return completed('success','已核对旧会话账号身份和额度',person)
                    before=stage(BEFORE,prior)
                else:
                    stage(BEFORE,why='前置阶段未完成' if blocked else '未配置同账号的旧站点会话')
                already=bool(before and before.get('checked_in') is True)
                if already:
                    first_known.add((account.base,account.uid))
                known=bool(account.uid and (account.base,account.uid) in first_known)
                def action():
                    if already or known:
                        return completed('alreadyComplete','服务已确认同账号今日签到，或本轮已处理',account.uid)
                    return fallback_claim(client,app)
                confirmed=stage(SIGNIN,action if not blocked else None)

                def after():
                    nonlocal balance,reward
                    if known and not already:
                        return completed('skipped','避免重复登录，沿用本轮已确认的账号')
                    person=before if already else client.api('/api/user/self',retry=True)
                    if owner(person)!=confirmed:
                        raise TaskError('登录与额度查询返回的账户不同','STATE_CONFLICT')
                    show_identity(person)
                    diagnostic['after_state']=exposed(person)
                    if not already and account.method=='password' and person.get('checked_in') is False:
                        warning='登录回执与用户侧状态冲突，已保留核验结果'
                        diagnostic['readback_warning']=warning
                        if options.strict_readback:
                            raise TaskError(warning,'STATE_CONFLICT')
                        log('⚠️ '+warning)
                    amount,used=read_quota(person)
                    if amount is None:
                        raise TaskError('官方余额字段无法核对','INVALID_RESPONSE')
                    balance=round(amount/client.unit,2)
                    previous_charge,previous_used=read_quota(before)
                    if before and used is not None and previous_charge is not None and previous_used is not None:
                        delta = (amount - previous_charge) + (used - previous_used)
                        if math.isfinite(delta):
                            reward=round(max(0,delta)/client.unit,2)
                    description=f'余额 ${balance:.2f}'
                    if used is not None:
                        description+=f' · 已使用额度 {used:g}'
                    if reward is not None:
                        description+=f' · 签到额度增量 ${reward:.2f}'
                    return completed('success',description)
                stage(BALANCE,after if not blocked and confirmed else None)
                if not blocked:
                    diagnostic.update(result='ALREADY' if already or known else 'CLAIMED',ok=True,
                                      message='当日签到与可用额度已核对')
        except (ImportError,OSError,ValueError):
            diagnostic.update(result='UNEXPECTED_ERROR',message='运行依赖、代理或受信任 CA 配置不可用')
            stage(OPTIONS, lambda: ('failed', diagnostic['message'], None))
    return account_result(number, stages, begin, options.dry, balance, reward), diagnostic


def account_result(number, stages, begin, dry, balance=None, reward=None):
    counts={state:sum(item['outcome']==state for item in stages) for state in ICONS}
    outcome='failed' if counts['failed'] else 'skipped' if dry else 'alreadyComplete' if counts['alreadyComplete'] else 'success'
    seconds=round(time.monotonic()-begin,3)
    return {'account':number,'outcome':outcome,'success':outcome in ('success','alreadyComplete'),'tasks':counts,'stages':stages,
            'elapsedSeconds':seconds,'balanceUsd':balance,'rewardUsd':reward}


def wallet_quota(value):
    if isinstance(value, str):
        try:
            value = float(value)
        except ValueError:
            return None
    return quota(value)


def check_balance(account, number, client_factory, dry):
    begin = time.monotonic()
    stages = [task_result(CONFIG, 'success', '本地站点会话与公开编号格式通过', begin)]
    diagnostic = {'account': f'account_{number}', 'provider': 'agentrouter', 'claimed': False}
    balance = None
    identity = ''
    started = time.monotonic()
    if dry:
        stages.append(task_result(OPTIONS, 'skipped', '断网预演，未发出请求', started))
        stages.append(task_result(WALLET, 'skipped', '断网预演，未查询余额', time.monotonic()))
        diagnostic.update(result='DRY_RUN', ok=True, message='断网预演通过')
    else:
        stage = OPTIONS
        try:
            with ExitStack() as stack:
                client = client_factory(account, stack)
                client.configure()
                stages.append(task_result(stage, 'success', '已取得站点配置或使用兼容额度单位', started))
                stage, started = WALLET, time.monotonic()
                client.use_configured_session()
                # The site may grant check-in credit on this GET, so do not retry it.
                profile = client.api('/api/user/self', headers={'Origin': account.base, 'Referer': account.base + '/'})
                if owner(profile) != account.uid:
                    raise TaskError('余额接口返回的账号与配置不一致', 'STATE_CONFLICT')
                identity = public_identity(profile, account)
                amount = wallet_quota(profile.get('quota'))
                used = wallet_quota(profile.get('used_quota'))
                if amount is None or used is None:
                    raise TaskError('官方余额或已用额度字段无效', 'INVALID_RESPONSE')
                balance = round(amount / client.unit, 2)
                used_usd = round(used / client.unit, 2)
                flag = profile.get('checked_in')
                detail = f'余额 ${balance:.2f} · 已用 ${used_usd:.2f}'
                if type(flag) is bool:
                    detail += f' · 站点状态：{"已签到" if flag else "未签到"}'
                stages.append(task_result(stage, 'success', detail, started))
                diagnostic.update(result='BALANCE_VERIFIED', ok=True, message=detail,
                                  checked_in=flag if type(flag) is bool else None, balance_usd=balance,
                                  used_usd=used_usd)
        except (TaskError, ImportError, OSError, ValueError) as error:
            detail = str(error) if isinstance(error, TaskError) else '运行依赖、请求或本地配置异常'
            stages.append(task_result(stage, 'failed', detail, started))
            if stage == OPTIONS:
                stages.append(task_result(WALLET, 'skipped', '前置阶段未完成', time.monotonic()))
            diagnostic.update(result=error.result if isinstance(error, TaskError) else 'UNEXPECTED_ERROR',
                              ok=False, message=detail,
                              http_status=error.http_status if isinstance(error, TaskError) else None)
    for index, item in enumerate(stages, 1):
        log(f'{ICONS[item["outcome"]]} [{index}] {item["name"]} · {item["detail"]} · 耗时 {item["elapsedSeconds"]:.3f} 秒')
    if identity:
        log(f'👤 官方账号 · {identity}')
    return account_result(number, stages, begin, dry, balance), diagnostic


def send_notification(body, dry_run):
    if dry_run:
        return 'dry-run'
    switch = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    selected = os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    if switch in DISABLED - {''}:
        return 'disabled'
    if selected is None:
        enabled = switch in ENABLED
    else:
        names = {ID, 'scripts/agentrouter.py', 'agentrouter.py', Path(__file__).name}
        enabled = any(fnmatch.fnmatchcase(name, pattern)
                      for pattern in re.split(r'[,;\s]+', selected) if pattern for name in names)
    if not enabled:
        return 'skipped'
    try:
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            sender = notification_sender()
            if sender is None:
                return 'unavailable'
            result = sender(TITLE, body)
            if isawaitable(result):
                result = asyncio.run(result)
        if result is False or isinstance(result, dict) and (
                result.get('success') is False or result.get('code') not in (None, 0, 200, '0', '200')):
            return 'failed'
        return 'sent'
    except Exception:
        return 'failed'


def notification_sender():
    panel = globals().get('QLAPI')
    if panel is None:
        try:
            panel = import_module('QLAPI')
        except ImportError:
            pass
    for api in (panel, getattr(panel, 'QLAPI', None)):
        sender = getattr(api, 'systemNotify', None)
        if callable(sender):
            return sender
    try:
        sender = getattr(import_module('notify'), 'send', None)
        if callable(sender):
            return sender
    except ImportError:
        pass
    directory = os.getenv('QINGLONG_NOTIFY_DIR')
    roots = ([Path(directory)] if directory else []) + list(
        map(Path, ('/ql/data/scripts', '/ql/scripts', '/ql/data/config')))
    for root in roots:
        module = root / 'notify.py'
        if module.is_file():
            spec = util.spec_from_file_location('_agentrouter_notify', module)
            notifier = util.module_from_spec(spec)
            spec.loader.exec_module(notifier)
            sender = getattr(notifier, 'send', None)
            if callable(sender):
                return sender
    for root in roots:
        module = root / 'sendNotify.js'
        if module.is_file():
            return lambda title, body: send_node_notification(module, title, body)
    return None


def send_node_notification(module, title, body):
    code = (
        'const [module, title, body] = process.argv.slice(1); '
        'Promise.resolve(require(module).sendNotify(title, body))'
        '.then(value => { if (value === false) process.exitCode = 1; })'
        '.catch(() => { process.exitCode = 1; });'
    )
    return subprocess.run(
        ['node', '-e', code, str(module.resolve()), title, body], timeout=30,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    ).returncode == 0


def task_result(name, outcome, detail, start):
    elapsed = round(time.monotonic() - start, 3)
    return {'name': name, 'outcome': outcome, 'detail': detail, 'elapsedSeconds': elapsed}


def single_account_result(number, outcome, result, detail, start, *, name=CONFIG):
    item = task_result(name, outcome, detail, start)
    row = {'account': number, 'outcome': outcome, 'success': False,
           'tasks': {outcome: 1}, 'elapsedSeconds': item['elapsedSeconds'],
           'balanceUsd': None, 'rewardUsd': None, 'stages': [item]}
    diagnostic = {'account': f'account_{number}', 'provider': 'agentrouter', 'result': result,
                  'ok': outcome == 'skipped', 'claimed': False, 'message': detail}
    return row, diagnostic


def counts_text(counts):
    return (f'总数：{sum(counts.values())} · ✅ 成功：{counts["success"]}'
            f' · ☑️ 已完成：{counts["alreadyComplete"]} · ⏭️ 跳过：{counts["skipped"]}'
            f' · ❌ 失败：{counts["failed"]}')


def run_accounts(pending, args, site, timeout, deadline):
    credentials, first_known = set(), set()
    rows, diagnostics = [], []
    total = len(pending)
    wallet = args.command == 'balance'
    halted = False
    for position, (number, (raw, line_format)) in enumerate(pending, 1):
        started = time.monotonic()
        log(f'==== 账号 {position}/{total} 开始 ====')
        if number != position:
            log(f'📌 配置序号 {number}')
        single_stage = True
        try:
            account = configured_account(raw, line_format, site, wallet=wallet)
            account.timeout, account.deadline = timeout, deadline
            if account.key() in credentials:
                row, diagnostic = single_account_result(
                    number, 'skipped', 'DUPLICATE', '同一站点和凭据已处理', started)
            else:
                credentials.add(account.key())
                if wallet:
                    row, diagnostic = check_balance(account, number, Client, args.dry)
                else:
                    row, diagnostic = checkin(account, number, Client, args, first_known)
                single_stage = False
        except (TaskError, ValueError, OSError) as error:
            result = error.result if isinstance(error, TaskError) else 'CONFIG_ERROR'
            detail = str(error) if isinstance(error, TaskError) else '本地账号配置无效'
            row, diagnostic = single_account_result(number, 'failed', result, detail, started)
        rows.append(row)
        diagnostics.append(diagnostic)
        if single_stage:
            log(f'{ICONS[row["outcome"]]} [1] {row["stages"][0]["detail"]} · 耗时 {row["elapsedSeconds"]:.3f} 秒')
        stats = {state: row['tasks'].get(state, 0) for state in ICONS}
        log(f'{ICONS[row["outcome"]]} 账号结果 · {counts_text(stats)} · 耗时 {row["elapsedSeconds"]:.3f} 秒')
        log(f'==== 账号 {position}/{total} 完成 ====')
        print(json.dumps(diagnostic, ensure_ascii=False, separators=(',', ':')), flush=True)
        halted = diagnostic['result'] in {'RATE_LIMITED', 'BLOCKED', 'TIMEOUT'}
        if not halted and not args.dry and deadline and position < total:
            halted = time.monotonic() >= deadline
        if position % 10 == 0 or position == total or halted:
            log(f'📊 账号进度 {position}/{total} ({position/total:.1%})')
        if halted:
            break
        if not args.dry and position < total:
            time.sleep(min(5, max(0, deadline - time.monotonic())) if deadline else 5)
    if halted:
        for number, _ in pending[len(rows):]:
            row, diagnostic = single_account_result(
                number, 'skipped', 'NOT_RUN', '达到运行时间预算或站点要求停止，未发出请求',
                time.monotonic(), name=WALLET if wallet else SIGNIN)
            rows.append(row)
            diagnostics.append(diagnostic)
    return rows, diagnostics, halted


def diagnose(site, timeout, deadline, dry_run):
    start = time.monotonic()
    try:
        proxy = os.getenv('AGENTROUTER_PROXY', '')
        ca = os.getenv('AGENTROUTER_CA_BUNDLE', '')
        if ca and not Path(ca).is_file():
            raise TaskError('可信 CA 配置未指向本地文件','CONFIG_ERROR')
        account = Account(base_url(site), 'password', proxy=base_url(proxy, proxy=True) if proxy else '',
                          ca=ca, timeout=timeout, deadline=deadline)
        if dry_run:
            return task_result(DIAGNOSE, 'skipped', '断网预演，未探测站点', start)
        with ExitStack() as stack:
            options = Client(account, stack).site_status()
        unit = quota_unit(options.get('quota_per_unit'))
        detail = f'站点可达 · 每美元 {unit:g} 额度' if unit else '站点可达 · 未公布有效额度换算单位'
        return task_result(DIAGNOSE, 'success', detail, start)
    except (TaskError, OSError, ValueError, ImportError) as error:
        detail = str(error) if isinstance(error, TaskError) else '请求或本地配置异常'
        return task_result(DIAGNOSE, 'failed', detail, start)


def summarize(rows, extras, diagnostics, status, dry, start, begin, *, help_requested=False, no_notify=False):
    account_stats = {state: sum(row['outcome'] == state for row in rows) for state in ICONS}
    detail_keys = ('success', 'already_complete', 'skipped', 'failed')
    machines = dict(zip(ICONS, detail_keys))
    task_details = {name: dict.fromkeys(detail_keys, 0) for name in TASKS}
    tasks = dict.fromkeys(ICONS, 0)
    account_results = []
    for label, stages in [(f'账号 {row["account"]}', row['stages']) for row in rows] + [('运行', extras)]:
        for item in stages:
            name, outcome = item['name'], item['outcome']
            tasks[outcome] += 1
            task_details[name][machines[outcome]] += 1
            account_results.append(f'{label} · {ICONS[outcome]} {name} · {item["detail"]}')
    lines = [f'账号统计 · {counts_text(account_stats)}']
    lines.extend(f'{name} · {counts_text({outcome: counts[key] for outcome, key in machines.items()})}'
                 for name, counts in task_details.items() if any(counts.values()))
    footer, _ = random_text(dry_run=dry or help_requested, timeout=3)
    body = '\n'.join([*lines, *account_results, footer])
    if help_requested:
        notified = 'skipped'
    elif no_notify and not dry:
        notified = 'disabled'
    else:
        notified = send_notification(body, dry)
    total, failed = len(rows), account_stats['failed']
    successful = account_stats['success'] + account_stats['alreadyComplete']
    finish = stamp()
    elapsed = round(time.monotonic() - begin, 3)
    notify_labels = {'sent': '已发送', 'dry-run': '断网预演', 'disabled': '已关闭',
                     'skipped': '未选中', 'unavailable': '不可用', 'failed': '发送失败'}
    status_labels = {'configuration-error': '配置错误', 'partial-failure': '部分失败',
                     'failure': '失败', 'dry-run': '断网预演', 'success': '成功', 'skipped': '跳过'}
    log('📊 === 汇总统计 ===')
    log(f'📋 任务统计 · {counts_text(tasks)}')
    log(f'👥 账号统计 · {counts_text(account_stats)}')
    log(f'⏱️ 总耗时：{elapsed:.3f} 秒')
    log(f'🕐 完成时间：{datetime.now():%Y-%m-%d %H:%M:%S}')
    log(f'🎉 最终状态：{status_labels[status]}')
    log(f'📢 通知状态：{notify_labels[notified]}')
    print(json.dumps({'provider': 'agentrouter', 'accounts': total, 'success': successful, 'failed': failed,
                      'claimed_now': sum(row.get('claimed', False) for row in diagnostics),
                      'no_new_grant': sum(row.get('result') == 'NO_NEW_GRANT' for row in diagnostics),
                      'unconfirmed': sum(row.get('result') == 'CHECKIN_UNCONFIRMED' for row in diagnostics),
                      'results': diagnostics}, ensure_ascii=False), flush=True)
    if status == 'dry-run':
        print('DRY_RUN_OK: no network requests or file writes', flush=True)
    summary = {'status': status, 'dryRun': dry, 'total': total, 'success': successful, 'failed': failed,
               'configurationError': status == 'configuration-error', 'tasks': dict(total=sum(tasks.values()), **tasks),
               'task_details': task_details, 'accountStatistics': account_stats, 'accounts': rows,
               'notification': notified, 'startTime': start, 'finishTime': finish, 'elapsedSeconds': elapsed}
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')), flush=True)
    print(footer, flush=True)


def main(argv=None):
    begin, start = time.monotonic(), stamp()
    parser = SafeParser(description=TITLE, add_help=False)
    parser.add_argument('-h', '--help', action='store_true', help='显示使用说明')
    parser.add_argument('command', nargs='?', default='auto', choices=('auto', 'balance', 'diagnose'),
                        help='默认签到；balance 使用已有站点会话查询余额；diagnose 读取公开状态')
    parser.add_argument('--dry-run', action='store_true', help='完全断网预演')
    parser.add_argument('--no-notify', action='store_true', help='关闭本次青龙通知')
    parser.add_argument('--config', default=os.getenv('AGENTROUTER_CONFIG', ''), help='显式指定 JSON 配置文件')
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument('--password-lines', action='store_true', help='每行填写 标签|用户名|密码')
    formats.add_argument('--colon-lines', action='store_true', help='每行填写 用户名:密码')
    parser.add_argument('--only', type=int, default=0, help='仅处理指定的配置序号')
    parser.add_argument('--strict-readback', action='store_true', help='密码登录后状态冲突时判为失败')
    arguments = sys.argv[1:] if argv is None else argv
    dry = os.getenv('AGENTROUTER_DRY_RUN', '').strip().lower() in ENABLED or '--dry-run' in arguments
    log(f'==== {TITLE} 开始 ====')
    log(f'🕐 开始时间：{datetime.now():%Y-%m-%d %H:%M:%S}')
    log(f'🎯 运行模式：{"断网预演" if dry else "正式执行"}')
    rows, diagnostics, extras = [], [], []
    help_requested = False
    pending = []
    try:
        args = parser.parse_args(arguments)
        args.dry = dry
        help_requested = args.help
        if not help_requested:
            for name in ('AGENTROUTER_DRY_RUN', 'AGENTROUTER_ALLOW_AUTHORIZE'):
                if os.getenv(name, '').strip().lower() not in ENABLED | DISABLED:
                    raise TaskError(f'{name} 须填写 1 或 0', 'CONFIG_ERROR')
            if args.command == 'diagnose':
                if args.only:
                    raise TaskError('站点诊断不按账号序号执行', 'CONFIG_ERROR')
                config = read_config(args.config) if args.config else {}
            else:
                sources, config = account_sources(args)
                if not sources or not 0 <= args.only <= len(sources):
                    raise TaskError('需要配置本人账号，并选择范围内的账号序号', 'CONFIG_ERROR')
                pending = list(enumerate(sources, 1))
                if args.only:
                    pending = [pending[args.only - 1]]
            site = os.getenv('AGENTROUTER_BASE_URL') or config.get('base_url') or DEFAULT
            timeout = integer_setting(config, 'AGENTROUTER_REQUEST_TIMEOUT', 'request_timeout', 5, 120, 25)
            budget = integer_setting(config, 'AGENTROUTER_BUDGET_SECONDS', 'budget_seconds', 30, 540, 0)
            deadline = time.monotonic() + budget if budget else 0
    except TaskError as error:
        pending = []
        extras.append(task_result(CONFIG, 'failed', str(error), begin))

    log(f'📝 账号数量：{len(pending)}')
    if extras:
        log(f'❌ [1] {extras[0]["detail"]} · 耗时 {extras[0]["elapsedSeconds"]:.3f} 秒')
        status = 'configuration-error'
    elif help_requested:
        parser.print_help()
        status = 'skipped'
    elif args.command == 'diagnose':
        item = diagnose(site, timeout, deadline, dry)
        extras.append(item)
        log(f'{ICONS[item["outcome"]]} [1] {DIAGNOSE} · {item["detail"]} · 耗时 {item["elapsedSeconds"]:.3f} 秒')
        status = 'failure' if item['outcome'] == 'failed' else 'dry-run' if dry else 'success'
    else:
        rows, diagnostics, halted = run_accounts(pending, args, site, timeout, deadline)
        failed = any(row['outcome'] == 'failed' for row in rows)
        confirmed = any(row['outcome'] in {'success', 'alreadyComplete'} for row in rows)
        if failed or halted:
            status = 'partial-failure' if confirmed else 'failure'
        else:
            status = 'dry-run' if dry else 'success'
    summarize(rows, extras, diagnostics, status, dry, start, begin, help_requested=help_requested,
              no_notify='--no-notify' in arguments)
    return int(status in {'configuration-error', 'partial-failure', 'failure'})


if __name__ == '__main__':
    raise SystemExit(main())
