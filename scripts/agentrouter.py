#!/usr/bin/env python3
# name: AgentRouter签到
# cron: 17 1 * * *
# SPDX-License-Identifier: MIT

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
from importlib import import_module, util
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from datetime import datetime
import fnmatch
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

class CheckinError(Exception):
    """A fixed diagnostic that is safe to show in logs."""


ENABLED = {"1", "true", "on", "yes"}
DISABLED = {"", "0", "false", "off", "no"}
def notify_checkin(title, body, dry_run):
    if dry_run:
        return "dry-run"
    if os.getenv("QINGLONG_NOTIFY", "0").strip().lower() not in ENABLED:
        return "disabled"
    roots = []
    if directory := os.getenv("QINGLONG_NOTIFY_DIR"):
        roots.append(Path(directory))
    roots.extend(Path(path) for path in ("/ql/data/scripts", "/ql/scripts", "/ql/data/config"))
    installed = False
    for root in roots:
        path = root / "notify.py"
        if not path.is_file():
            continue
        installed = True
        try:
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                spec = util.spec_from_file_location("_checkin_local_notify", path)
                notifier = util.module_from_spec(spec)
                spec.loader.exec_module(notifier)
                if notifier.send(title, body) is not False:
                    return "sent"
        except Exception:
            continue
    try:
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            notifier = import_module("notify")
            installed = True
            if notifier.send(title, body) is not False:
                return "sent"
    except ModuleNotFoundError:
        pass
    except Exception:
        installed = True
    for root in roots:
        path = root / "sendNotify.js"
        if not path.is_file():
            continue
        installed = True
        code = "async function send() { const [module, title, body] = process.argv.slice(1); return await require(module).sendNotify(title, body); } send().then(x => { if (x === false) process.exitCode = 1; }).catch(() => { process.exitCode = 1; });"
        try:
            result = subprocess.run(["node", "-e", code, str(path.resolve()), title, body], timeout=30,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            if result.returncode == 0:
                return "sent"
        except (OSError, subprocess.TimeoutExpired):
            continue
    return "failed" if installed else "unavailable"


def stamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def log(message):
    print(f"[{stamp()}] {message}", flush=True)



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


import argparse
from contextlib import ExitStack
from dataclasses import dataclass,field
from html.parser import HTMLParser
import hashlib
import hmac
import math
from urllib.parse import parse_qs,urljoin,urlsplit

TITLE='AgentRouter签到'
ID='81684dd327c48211'
DEFAULT='https://ps.air-outer.com'
OFFICIAL_HOSTS={'agentrouter.org','ps.air-outer.com'}
AUTHORIZE='https://github.com/login/oauth/authorize'
DEFAULT_APP='Ov23lidtiR4LeVZvVRNL'
RISK=re.compile(r'captcha|turnstile|too many requests|banned|suspended|验证码|风控|访问受限|封禁|请求频繁|人工验证',re.I)


class TaskError(CheckinError):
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

    def key(self):
        identity=self.login.casefold() if self.method=='password' else self.github
        return self.base,self.method,hashlib.sha256(identity.encode()).hexdigest()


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


def configured_account(raw,pwd_lines=False):
    if isinstance(raw,str):
        raw=raw.strip()
        if pwd_lines:
            chunks=raw.split('|',2)
            if len(chunks)!=3:
                raise TaskError('旧密码行须为 标签|账号|密码','CONFIG_ERROR')
            raw=dict(zip(('account_name','username','password'),chunks))
        elif raw.startswith('{'):
            try:
                raw=json.loads(raw)
            except (ValueError,RecursionError):
                raise TaskError('每个非空账号行须为登录态值或 JSON 对象','CONFIG_ERROR') from None
        else:
            raw={'github_session':raw}
    if not isinstance(raw,dict):
        raise TaskError('账号输入须为对象或现有 GitHub 登录态','CONFIG_ERROR')
    method=raw.get('auth_method') or ('github' if raw.get('github_session') else 'password')
    site=base_url(raw.get('base_url') or os.getenv('AGENTROUTER_BASE_URL') or DEFAULT)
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
    raise TaskError('auth_method 须为 github 或 password','CONFIG_ERROR')


def account_sources(args):
    lines=os.getenv('AGENTROUTER_ACCOUNTS','').splitlines()
    accounts=[(value,args.password_lines) for value in lines if value.strip()]
    if accounts:
        return accounts
    if args.config:
        try:
            data=json.loads(Path(args.config).read_text(encoding='utf-8'))['agentrouter']['accounts']
        except (OSError,ValueError,KeyError,TypeError):
            raise TaskError('原 JSON 文件缺少 agentrouter.accounts 数组','CONFIG_ERROR') from None
        if not isinstance(data,list):
            raise TaskError('原 JSON 文件缺少 agentrouter.accounts 数组','CONFIG_ERROR')
        return [(value,False) for value in data]
    user,password=os.getenv('AGENTROUTER_USERNAME',''),os.getenv('AGENTROUTER_PASSWORD','')
    if user or password:
        return [({'username':user,'password':password},False)]
    return []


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
        host=urlsplit(account.base).hostname
        for key,value in account.extra.items():
            self.site.cookies.set(key,value,domain=host,path='/',secure=True)
        if account.uid:
            self.site.headers['new-api-user']=account.uid
        if self.github:
            for name,value in [('user_session',account.github),('__Host-user_session_same_site',account.github),('logged_in','yes')]:
                self.github.cookies.set(name,value,domain='github.com',path='/',secure=True)
        self.unit=500000
        self.session_received=False
        self.login_status=None

    def request(self,session,url,method='GET',*,git_page=False,attempts=1,**options):
        expected='github.com' if git_page else urlsplit(self.account.base).netloc
        address=urlsplit(url)
        if address.scheme!='https' or address.netloc!=expected or address.username or address.password:
            raise TaskError('请求目标超出当前账号的授权域','AUTH_REJECTED')
        if self.account.proxy:
            options['proxies']={'https':self.account.proxy,'http':self.account.proxy}
        for index in range(attempts):
            try:
                reply=session.request(method,url,timeout=25,verify=self.account.ca or True,
                                      allow_redirects=False,**options)
            except self.network.exceptions.RequestException:
                if index+1<attempts:
                    time.sleep(1)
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
                    time.sleep(1)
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
            except ValueError:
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

    def configure(self):
        client=''
        try:
            options=self.api('/api/status',retry=True)
        except RiskStop:
            raise
        except TaskError:
            options={}
        if isinstance(options,dict):
            value=options.get('github_client_id')
            if isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9_-]{8,128}',value):
                client=value
            candidate=quota(options.get('quota_per_unit'))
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
                if challenge or not auth_enabled():
                    raise RiskStop('请先在 GitHub 浏览器中完成应用授权或人工验证','AUTH_REJECTED')
                if len(text)>1_048_576:
                    raise TaskError('GitHub 授权响应超过大小限制','AUTH_REJECTED')
                forms=[fields for attrs,fields in ConsentForm(text).forms if attrs.get('method','').lower()=='post' and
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
    if type(value) in (int,float) and math.isfinite(value) and value>=0:
        return value
    return None


def owner(profile):
    return next((public_uid(profile.get(name)) for name in ('id','user_id','uid') if public_uid(profile.get(name))), '') if isinstance(profile,dict) else ''


def read_quota(profile):
    if not isinstance(profile,dict):
        return None,None
    return quota(profile.get('quota')),quota(profile.get('used_quota'))


def checkin(account,number,total,client_factory,options,first_known):
    begin=time.monotonic()
    stages=[]
    diagnostic={'account':f'account_{number}','provider':'agentrouter','result':'INVALID_RESPONSE','ok':False,
                'http_status':None,'login_accepted':False,'session_received':False,'claimed':False,'checked_in':None,
                'before_state':{},'after_state':{}}
    balance=reward=None
    blocked=False
    icons={'success':'✅','alreadyComplete':'☑️','skipped':'⏭️','failed':'❌'}

    def stage(name,work=None,why='前置阶段未完成',*,local=False):
        nonlocal blocked
        started=time.monotonic()
        log(f'🔄 账号 {number} · 阶段 {len(stages)+1} · {name}')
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
        log(f'{icons[outcome]} {name} · {detail} · 耗时 {seconds:.3f} 秒')
        return data

    def completed(outcome,detail,value=None):
        return outcome,detail,value

    def exposed(profile):
        amount,used=read_quota(profile)
        flag=profile.get('checked_in') if isinstance(profile,dict) else None
        return {'checked_in':flag if type(flag) is bool else None,'quota':amount,'used_quota':used}

    def fallback_claim(client,app):
        result=client.login(app)
        identity=owner(result)
        diagnostic.update(login_accepted=isinstance(result,dict),http_status=client.login_status,session_received=client.session_received)
        if not identity:
            raise TaskError('授权回执未确认官方账号','INVALID_RESPONSE')
        if account.uid and identity!=account.uid:
            raise TaskError('官方账号与配置的用户编号不同','STATE_CONFLICT')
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

    log(f'════ 账号 {number}/{total} · {"GitHub OAuth" if account.method=="github" else "用户名密码"} · 凭据已隐藏 ════')
    stage('检查账号配置',lambda:completed('success','本地凭据格式通过'),local=True)
    if options.dry:
        stage('读取站点公开配置和现有额度',lambda: None)
        stage('正常登录并核对签到',lambda: None)
        stage('回读验收和余额变化',lambda: None)
        diagnostic.update(result='DRY_RUN',ok=True,message='断网预演通过')
    else:
        try:
            with ExitStack() as stack:
                client=client_factory(account,stack)
                app=stage('读取站点公开配置',lambda:completed('success','公开配置或同站兼容设置已就绪',client.configure()))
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
                        diagnostic['before_state']=exposed(person)
                        return completed('success','官方账号尾号 '+account.uid[-4:],person)
                    before=stage('读取现有额度及身份',prior)
                else:
                    stage('读取现有额度及身份',why='未配置同账号的旧站点会话')
                already=bool(before and before.get('checked_in') is True)
                if already:
                    first_known.add((account.base,account.uid))
                known=bool(account.uid and (account.base,account.uid) in first_known)
                def action():
                    if already or known:
                        return completed('alreadyComplete','服务已确认同账号今日签到，或本轮已处理',account.uid)
                    return fallback_claim(client,app)
                confirmed=stage('正常登录并核对签到',action if not blocked else None)

                def after():
                    nonlocal balance,reward
                    if known and not already:
                        return completed('skipped','避免重复登录，沿用本轮已确认的账号')
                    person=before if already else client.api('/api/user/self',retry=True)
                    if owner(person)!=confirmed:
                        raise TaskError('登录与额度查询返回的账户不同','STATE_CONFLICT')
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
                    if before and amount is not None and used is not None and previous_charge is not None and previous_used is not None:
                        reward=round(max(0,amount+used-previous_charge-previous_used)/client.unit,2)
                    description=f'账号尾号 {confirmed[-4:]} · 余额 ${balance:.2f}'
                    if used is not None:
                        description+=f' · 已使用额度 {used:g}'
                    if reward is not None:
                        description+=f' · 签到额度增量 ${reward:.2f}'
                    return completed('success',description)
                stage('回读验收和余额变化',after if not blocked and confirmed else None)
                if not blocked:
                    diagnostic.update(result='ALREADY' if already or known else 'CLAIMED',ok=True,
                                      message='当日签到与可用额度已核对')
        except (ImportError,OSError,ValueError):
            diagnostic.update(result='UNEXPECTED_ERROR',message='运行依赖、代理或受信任 CA 配置不可用')
            stages.append({'name':'建立官方会话','outcome':'failed','detail':diagnostic['message'],'elapsedSeconds':0})
            log('❌ '+diagnostic['message'])
    counts={state:sum(item['outcome']==state for item in stages) for state in icons}
    outcome='failed' if counts['failed'] else 'skipped' if options.dry else 'alreadyComplete' if counts['alreadyComplete'] else 'success'
    seconds=round(time.monotonic()-begin,3)
    log(f"{icons[outcome]} 账号 {number} · 总任务 {len(stages)} · 成功 {counts['success']} · 已完成 {counts['alreadyComplete']} · 跳过 {counts['skipped']} · 失败 {counts['failed']} · 耗时 {seconds:.3f} 秒")
    return {'account':number,'outcome':outcome,'success':outcome!='failed','tasks':counts,'stages':stages,
            'elapsedSeconds':seconds,'balanceUsd':balance,'rewardUsd':reward},diagnostic


def notification(body,dry):
    switch=os.getenv('QINGLONG_NOTIFY','auto').lower().strip()
    if switch in {'0','false','no','off'}:
        return '已关闭'
    if dry:
        return '离线预演'
    selected=os.getenv('QINGLONG_NOTIFY_SCRIPTS','')
    values={ID,'scripts/agentrouter.py','agentrouter.py',Path(__file__).name}
    if switch not in ENABLED and not any(fnmatch.fnmatchcase(value,pattern) for pattern in re.split(r'[,;\s]+',selected)
                                         if pattern for value in values):
        return '未选中'
    original=os.environ.get('QINGLONG_NOTIFY')
    try:
        os.environ['QINGLONG_NOTIFY']='1'
        return notify_checkin(TITLE,body,False)
    finally:
        if original is None:
            os.environ.pop('QINGLONG_NOTIFY',None)
        else:
            os.environ['QINGLONG_NOTIFY']=original


def main(argv=None):
    begin=time.monotonic()
    start=stamp()
    descriptors=[]
    rows=[]
    problem=None
    accounts=[]
    opts=SafeParser(description=TITLE)
    opts.add_argument('--dry-run',action='store_true')
    opts.add_argument('--config',default=os.getenv('AGENTROUTER_CONFIG',''))
    opts.add_argument('--password-lines',action='store_true')
    opts.add_argument('--only',type=int,default=0)
    opts.add_argument('--strict-readback',action='store_true')
    dry=os.getenv('AGENTROUTER_DRY_RUN','').lower().strip() in ENABLED or '--dry-run' in (sys.argv[1:] if argv is None else argv)
    log(f'🔑 {TITLE} · 开始时间 {start} · 运行模式 {"断网预演" if dry else "正式执行"}')
    try:
        args=opts.parse_args(argv)
        args.dry=dry
        for name in ('AGENTROUTER_DRY_RUN','AGENTROUTER_ALLOW_AUTHORIZE'):
            if os.getenv(name,'').lower().strip() not in ENABLED|DISABLED:
                raise TaskError(f'{name} 须填写 1 或 0','CONFIG_ERROR')
        pending=list(enumerate(account_sources(args),1))
        if not pending or not 0<=args.only<=len(pending):
            raise TaskError('需要配置本人账号，并选择范围内的账号序号','CONFIG_ERROR')
        accounts=pending if args.only==0 else [pending[args.only-1]]
    except TaskError as error:
        problem=str(error)
        log('❌ '+problem)
    log(f'📋 账号数量 {len(accounts)}')
    credentials=set()
    first_known=set()
    for position,(number,(raw,legacy)) in enumerate(accounts,1):
        before=time.monotonic()
        try:
            account=configured_account(raw,legacy)
            if account.key() in credentials:
                row={'account':number,'outcome':'skipped','success':True,'tasks':{'skipped':1},'elapsedSeconds':0,
                     'balanceUsd':None,'rewardUsd':None,'stages':[{'name':'核验账号配置','outcome':'skipped',
                         'detail':'同一站点和凭据已处理','elapsedSeconds':0}]}
                diag={'account':f'account_{number}','provider':'agentrouter','result':'DUPLICATE','ok':True,'claimed':False}
                log(f'⏭️ 账号 {number} · 重复凭据已跳过')
            else:
                credentials.add(account.key())
                row,diag=checkin(account,number,len(accounts),Client,args,first_known)
        except TaskError as error:
            row={'account':number,'outcome':'failed','success':False,'tasks':{'failed':1},'elapsedSeconds':round(time.monotonic()-before,3),
                 'balanceUsd':None,'rewardUsd':None,'stages':[{'name':'核验账号配置','outcome':'failed','detail':str(error),'elapsedSeconds':0}]}
            diag={'account':f'account_{number}','provider':'agentrouter','result':error.result,'ok':False,'message':str(error),'claimed':False}
            log(f'❌ 账号 {number} · {error}')
        rows.append(row)
        descriptors.append(diag)
        print(json.dumps(diag,ensure_ascii=False,separators=(',',':')),flush=True)
        log(f'📊 账号进度 {position}/{len(accounts)} ({position/len(accounts):.1%})')
        if not dry and position<len(accounts) and diag.get('result') not in {'RATE_LIMITED','BLOCKED'}:
            time.sleep(5)
    states=('success','alreadyComplete','skipped','failed')
    account_stats={key:sum(row['outcome']==key for row in rows) for key in states}
    tasks={key:sum(row['tasks'].get(key,0) for row in rows) for key in states}
    fail=account_stats['failed']
    status=('configuration-error' if problem else 'partial-failure' if fail and fail<len(rows) else 'failure' if fail else 'dry-run' if dry else 'success')
    finish=stamp()
    lines=[f'📊 账号统计 · 总数 {len(rows)} · 成功 {account_stats["success"]} · 已完成 {account_stats["alreadyComplete"]} · 跳过 {account_stats["skipped"]} · 失败 {fail}',
           f'📊 任务统计 · 总数 {sum(tasks.values())} · 成功 {tasks["success"]} · 已完成 {tasks["alreadyComplete"]} · 跳过 {tasks["skipped"]} · 失败 {tasks["failed"]}']
    for row in rows:
        lines.extend(f'账号 {row["account"]} · {stage["name"]} · {stage["detail"]} · 耗时 {stage["elapsedSeconds"]:.3f} 秒' for stage in row['stages'])
    footer,_=random_text(dry_run=dry or bool(problem),timeout=3)
    notified=notification('\n'.join([*lines,footer]),dry or bool(problem))
    for line in lines[:2]:
        log(line)
    elapsed=round(time.monotonic()-begin,3)
    log(f'🏁 完成时间 {finish} · 最终状态 {status} · 耗时 {elapsed:.3f} 秒 · 通知 {notified}')
    print(json.dumps({'provider':'agentrouter','accounts':len(rows),'success':len(rows)-fail,'failed':fail,
             'claimed_now':sum(row.get('claimed',False) for row in descriptors),
             'no_new_grant':sum(row.get('result')=='NO_NEW_GRANT' for row in descriptors),
             'unconfirmed':sum(row.get('result')=='CHECKIN_UNCONFIRMED' for row in descriptors),'results':descriptors},ensure_ascii=False),flush=True)
    if dry and not (problem or fail):
        print('DRY_RUN_OK: no network requests or file writes')
    print('TASK_SUMMARY='+json.dumps({'status':status,'dryRun':dry,'total':len(rows),'success':len(rows)-fail,'failed':fail,
        'configurationError':bool(problem),'tasks':dict(total=sum(tasks.values()),**tasks),'accountStatistics':account_stats,
        'accounts':rows,'notification':notified,'startTime':start,'finishTime':finish,'elapsedSeconds':elapsed},ensure_ascii=False,separators=(',',':')),flush=True)
    print(footer,flush=True)
    return int(bool(problem or fail))


if __name__=='__main__':
    raise SystemExit(main())
