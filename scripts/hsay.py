#!/usr/bin/env python3
# name: 沪上阿姨签到
# cron: 21 9,18 * * *
# SPDX-License-Identifier: MIT
"""通过本人沪上阿姨小程序会话查询资料、积分流水数量和连续签到天数。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

from datetime import datetime
import fnmatch
from importlib.util import find_spec
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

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

TITLE='沪上阿姨签到状态'
ORIGIN='https://webapi.qmai.cn/web/'
APP='wxd92a2d29f8022f40'
ACTIVITY='1004435002421583872'
TRUE,FALSE={'1','true','yes','on'},{'0','false','no','off'}
COUNTS=('total','success','alreadyComplete','skipped','failure')


class Failure(Exception):
    pass


class ServiceStop(Failure):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ServiceStop('接口要求跳转，请从沪上阿姨官方小程序确认登录')


def log(message):
    print(f'[{datetime.now():%H:%M:%S}] {message}',flush=True)


def stamp():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def check_service(code,message=''):
    if str(code) in {'401','403','429'} or re.search(
        r'验证码|安全验证|验证失败|(?:请求|访问|操作)(?:过于)?频繁|风控|限流|未登录|请(?:先)?登录|登录过期|(?:签名|验签).{0,8}(?:失败|无效|必填|错误|不能为空)|captcha|challenge|rate[ _-]?limit|too many requests',
        message,re.I,
    ):
        raise ServiceStop('服务要求重新登录、验证或暂停访问，请从本人沪上阿姨小程序操作')


class Member:
    def __init__(self,token):
        self.token=token
        self.opener=build_opener(NoRedirect())

    def query(self,path,params,*,plain=False):
        headers={'Accept':'application/json','Qm-From':'wechat','Qm-From-Type':'catering',
                 'Qm-User-Token':self.token,'Referer':f'https://servicewechat.com/{APP}/186/page-frame.html'}
        values=dict(params,appid=APP)
        if plain:
            req=Request(ORIGIN+path+'?'+urlencode(values),headers=headers)
        else:
            headers['Content-Type']='application/json'
            req=Request(ORIGIN+path,headers=headers,data=json.dumps(values,separators=(',',':')).encode())
        try:
            with self.opener.open(req,timeout=15) as reply:
                check_service(reply.status)
                if reply.status!=200:
                    raise Failure(f'服务 HTTP {reply.status}')
                raw=reply.read(1_048_577)
        except HTTPError as error:
            check_service(error.code)
            if error.code==400 and error.fp is not None:
                try:
                    payload=json.loads(error.read(4_097))
                except (ValueError,OSError,RecursionError):
                    payload={}
                if isinstance(payload,dict):
                    check_service(payload.get('code'),str(payload.get('msg') or payload.get('message') or ''))
            raise Failure(f'服务 HTTP {error.code}，未获得查询回执') from None
        except (URLError,OSError):
            raise Failure('连接失败或超时，未获得查询回执') from None
        if len(raw)>1_048_576:
            raise Failure('响应超过安全上限')
        if raw.lstrip().startswith(b'<'):
            raise ServiceStop('服务返回网页，请从沪上阿姨小程序检查会话')
        try:
            result=json.loads(raw)
        except (ValueError,UnicodeError,RecursionError):
            check_service(None,raw[:160].decode(errors='replace'))
            raise Failure('未获得有效 JSON 查询回执') from None
        if not isinstance(result,dict):
            raise Failure('查询回执结构无效')
        for current in (result,result.get('data')):
            if isinstance(current,dict):
                check_service(current.get('code'),str(current.get('message') or current.get('msg') or ''))
                if current.get('requires_verification') is True:
                    raise ServiceStop('服务要求验证，请从沪上阿姨官方小程序确认')
        if result.get('status') is not True or not isinstance(result.get('data'),dict):
            raise Failure('未获得官方业务成功回执')
        return result['data']

    def profile(self):
        data=self.query('catering2-apiserver/crm/personal-info',{},plain=True)
        name=data.get('name')
        if not isinstance(name,str) or not name.strip():
            raise Failure('本人会员资料缺少身份字段')
        text=name.strip()
        return text[0]+'***' if text[0].isalpha() and self.token not in text else '已核对本人会话'

    def points(self):
        data=self.query('mall-apiserver/integral/user/page/customer-points-flow',{'pageNo':1,'pageSize':15})
        rows=data.get('data')
        if not isinstance(rows,list) or any(not isinstance(row,dict) for row in rows):
            raise Failure('积分流水结构无效')
        return f'读取本人积分流水 {len(rows)} 条'

    def days(self):
        data=self.query('cmk-center/sign/userSignStatistics',{'activityId':ACTIVITY})
        value=data.get('signDays')
        if type(value) is not int or not 0<=value<10**12:
            raise Failure('签到详情缺少官方连续签到天数')
        return f'官方连续签到 {value} 天，请在小程序核对今日签到'


def account_rows():
    tokens=[]
    for name in ('hsayCookie','HSAYCookie'):
        tokens.extend(line.strip() for line in os.getenv(name,'').splitlines() if line.strip())
    return list(dict.fromkeys(tokens))


def run_account(index, token, dry):
    started=time.monotonic()
    stats=dict.fromkeys(COUNTS,0)
    stats['total']=4
    valid=re.fullmatch(r'[!-~]+',token) is not None and not any(char in token for char in '@&')
    user=Member(token) if valid and not dry else None
    verified=stopped=False
    manual=0
    steps=[
        ('本人会员会话',lambda: user.profile()),
        ('本人积分流水',lambda: user.points()),
        ('读取签到统计',lambda: user.days()),
        ('官方签到提醒',lambda: '请本人通过沪上阿姨官方小程序完成；自动提交的授权待核实'),
    ]
    log(f'👤 账号 {index} 开始')
    for number,(label,call) in enumerate(steps,1):
        before=time.monotonic()
        prefix=f'账号 {index} · 阶段 {number}/{len(steps)} {label}'
        log(f'🔹 {prefix} 开始')
        try:
            if number==1 and not valid:
                raise Failure('请使用每行一个完整的本人 qm-user-token')
            if dry or stopped or (number>1 and not verified):
                state,message='skipped','断网预演' if dry else '校验未通过或服务要求停止'
            elif number==4:
                manual=1
                state,message='skipped',call()
            else:
                state,message='success',call()
                if number==1:
                    verified=True
        except ServiceStop as error:
            stopped=True
            state,message='failure',str(error)
        except Failure as error:
            state,message='failure',str(error)
        stats[state]+=1
        icon={'success':'✅','failure':'❌','skipped':'⏭️'}[state]
        log(f'{icon} {prefix} {message}，耗时 {time.monotonic()-before:.2f} 秒')
    log(f'账号 {index} 统计：总任务 {stats["total"]}，成功 {stats["success"]}，已完成 0，'
        f'跳过 {stats["skipped"]}，失败 {stats["failure"]}，耗时 {time.monotonic()-started:.2f} 秒')
    return stats,stopped,manual


def send_notice(body, dry):
    switch=os.getenv('QINGLONG_NOTIFY','').strip().lower()
    configured=os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    names=('1a646b7bbddbaa7d','hsay.py','scripts/hsay.py','candidate.py',Path(__file__).name)
    selected=any(fnmatch.fnmatchcase(name,pattern) for name in names for pattern in re.split(r'[;,\s]+',configured or ''))
    if switch in FALSE or switch in ('','auto') and configured is not None and not selected:
        return '未选择通知'
    if dry:
        return '预演已模拟通知'
    paths=[Path(p) for p in (os.getenv('QINGLONG_NOTIFY_DIR'),'/ql/data/scripts','/ql/scripts') if p]
    py=[folder/'notify.py' for folder in paths]
    spec=find_spec('notify')
    if spec and spec.origin and Path(spec.origin).is_file():
        py.insert(0,Path(spec.origin))
    script=next((path for path in py if path.is_file()),None)
    if script:
        code=('from pathlib import Path; import runpy, sys; p=Path(sys.argv[1]); '
              'sys.path.insert(0, str(p.parent)); runpy.run_path(str(p))["send"](sys.argv[2], sys.argv[3])')
        command=[sys.executable,'-c',code,str(script.resolve()),TITLE,body]
    else:
        script=next((folder/'sendNotify.js' for folder in paths if (folder/'sendNotify.js').is_file()),None)
        if not script:
            return '通知模块不可用'
        code=('Promise.resolve().then(() => require(process.argv[1]).sendNotify(process.argv[2], process.argv[3]))'
              '.catch(() => {process.exitCode=1})')
        command=['node','-e',code,str(script.resolve()),TITLE,body]
    try:
        result=subprocess.run(command,timeout=20,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except (OSError,subprocess.TimeoutExpired):
        return '通知发送失败'
    return '已发送' if result.returncode==0 else '通知发送失败'


def main():
    started_at=stamp()
    begin=time.monotonic()
    value=os.getenv('HSAY_DRY_RUN','0').strip().lower()
    dry=value in TRUE
    tokens=account_rows()
    error=not tokens or value not in TRUE | FALSE
    log(f'🧋 {TITLE} 开始时间 {started_at}，运行模式 {"断网预演" if dry else "只读查询"}')
    if error:
        log('❌ 请确认 hsayCookie 与 HSAY_DRY_RUN 配置')
    rows=[]
    stopped=False
    unrun=manual=0
    if not error:
        for index,token in enumerate(tokens,1):
            if stopped:
                unrun+=1
                log(f'⏭️ 账号 {index} 验证或限流后停止后续请求')
                continue
            result,stopped,current=run_account(index,token,dry)
            rows.append(result)
            manual+=current
    tasks={key:sum(item[key] for item in rows) for key in COUNTS}
    failed=sum(bool(row['failure']) for row in rows)
    read=max(0,len(rows)-failed)
    status=('configuration-error' if error else 'partial-failure' if failed and read else
            'failure' if failed else 'dry-run' if dry else 'manual-action-required')
    exit_code=2 if error else int(status!='dry-run')
    footer,_=random_text(dry_run=dry or stopped)
    body=(f'状态 {status}\n账号 {len(tokens)}，完成签到 0，只读确认 {0 if dry else read}，失败 {failed}，预演 {read if dry else 0}，跳过 {unrun}\n'
          f'任务 {tasks["total"]}，成功 {tasks["success"]}，已完成 0，跳过 {tasks["skipped"]}，失败 {tasks["failure"]}，待本人签到 {manual}')
    try:
        notification=send_notice(f'{body}\n{footer}',dry)
    except (OSError,ValueError,RuntimeError):
        notification='通知发送失败'
    elapsed=round(time.monotonic()-begin,3)
    finished=stamp()
    for line in body.splitlines():
        log(line)
    log(f'⏱️ 完成时间 {finished}，总耗时 {elapsed:.2f} 秒，最终状态 {status}，通知 {notification}')
    summary=dict(task=TITLE,status=status,mode='dry-run' if dry else 'live',accounts=len(tokens),success=0,
                 readAccounts=0 if dry else read,failure=failed,skippedAccounts=unrun,manualActions=manual,
                 taskStats=tasks,startTime=started_at,finishTime=finished,elapsedSeconds=elapsed,
                 notification=notification,exitCode=exit_code)
    print('TASK_SUMMARY='+json.dumps(summary,ensure_ascii=False,separators=(',',':')))
    print(footer)
    return exit_code


if __name__=='__main__':
    sys.exit(main())
