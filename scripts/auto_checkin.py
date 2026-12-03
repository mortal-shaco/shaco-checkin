#!/usr/bin/env python3
# name: 厦门大学畅课自动签到
# cron: */2 8-18 * * 1-5
# SPDX-License-Identifier: MIT
"""厦门大学畅课本人点名状态查询。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

from datetime import datetime, time as daytime, timedelta, timezone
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

TRUE, FALSE = {'1','true','yes','on'}, {'0','false','no','off'}
BEIJING = timezone(timedelta(hours=8), 'Asia/Shanghai')
COUNTS = ('total','success','alreadyComplete','skipped','failed')


class Failure(Exception):
    pass


class ServiceStop(Failure):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ServiceStop('学校要求跳转，请在官方入口检查本人登录')


def log(message):
    print(f'[{datetime.now(BEIJING):%H:%M:%S}] {message}', flush=True)


def flag(name, default=False):
    value=os.getenv(name,'').strip().lower()
    if not value:
        return default
    if value not in TRUE | FALSE:
        raise Failure(f'{name} 开关值无效')
    return value in TRUE


def timeout_config(name, bottom):
    try:
        value=float(os.getenv(name,'15'))
    except ValueError:
        raise Failure(f'{name} 需要秒数') from None
    if not bottom<=value<=120:
        raise Failure(f'{name} 超出允许范围')
    return value


def read_json(request,timeout,*,allow_rows=False):
    def guard(code,message=''):
        if str(code) in {'401','403','429'} or re.search(
            r'验证码|安全验证|人机验证|验证失败|(?:操作|请求|访问)(?:过于)?频繁|风控|限流|未登录|请(?:先)?登录|登录过期|captcha|challenge|rate[ _-]?limit|too many requests',
            message,re.I,
        ):
            raise ServiceStop('校方要求重新登录、验证或暂停请求，请回官方入口')
    try:
        with build_opener(NoRedirect()).open(request,timeout=timeout) as response:
            guard(response.status)
            if response.status!=200:
                raise Failure(f'校方接口 HTTP {response.status}')
            raw=response.read(1_048_577)
    except HTTPError as error:
        guard(error.code)
        raise Failure(f'校方接口 HTTP {error.code}，未确认查询结果') from None
    except (URLError,OSError):
        raise Failure('校方 HTTPS 连接失败或超时，请在官方入口核对') from None
    if len(raw)>1_048_576:
        raise Failure('校方响应超出安全读取上限')
    if raw.lstrip().startswith(b'<'):
        raise ServiceStop('校方返回网页，请在官方入口检查身份或验证')
    try:
        payload=json.loads(raw)
    except (ValueError,UnicodeError,RecursionError):
        guard(None,raw[:180].decode(errors='replace'))
        raise Failure('校方接口未返回有效查询回执') from None
    if allow_rows and isinstance(payload,list):
        sections=payload
    elif isinstance(payload,dict):
        sections=(payload,payload.get('data'))
    else:
        raise Failure('校方接口返回数据结构无效')
    for part in sections:
        if not isinstance(part,dict):
            continue
        guard(part.get('code'))
        guard(part.get('errcode'), str(part.get('message') or part.get('msg') or part.get('errmsg') or ''))
        if part.get('requires_verification') is True:
            raise ServiceStop('校方要求验证，请回官方入口')
    return payload


from uuid import NAMESPACE_URL, uuid5

TITLE = '厦门大学畅课点名查询'
CATALOG = 'f0ed23d57cf865a3'
OLD_FILENAME = 'auto_checkin.py'
CRON_QUERY = 'XMU_AC_DRY_RUN'
ORIGIN = 'https://lnt.xmu.edu.cn'
ACTIVE = {'active','on_going','on_coming','started','in_progress','waiting','pending','not_started','absent'}
ENDED = {'finished','expired','closed','on_personal_leave'}


def count_config(name,default,low,high):
    try:
        value=int(os.getenv(name,str(default)))
    except ValueError:
        raise Failure(f'{name} 需要整数秒') from None
    if not low<=value<=high:
        raise Failure(f'{name} 超出允许范围')
    return value


def lines(name):
    return [row.strip() for row in os.getenv(name,'').splitlines() if row.strip() and not row.lstrip().startswith('#')]


def cached_cookie(student):
    directory=Path(os.getenv('XMU_AC_SESSION_DIR') or Path(__file__).resolve().parent/'.xmu_ac_sessions')
    digest=uuid5(NAMESPACE_URL,'xmu-ac:'+student).hex[:16]
    cache=directory/f'session_{digest}.json'
    try:
        if cache.is_symlink() or not cache.is_file() or cache.stat().st_mode & 0o077:
            return ''
        if cache.stat().st_size>65_536:
            return ''
        with cache.open(encoding='utf-8') as stream:
            rows=json.load(stream)
    except (OSError,ValueError,RecursionError):
        return ''
    if not isinstance(rows,list):
        return ''
    pairs=[]
    for row in rows:
        if not isinstance(row,dict) or not isinstance(row.get('domain'),str):
            continue
        domain=row['domain'].lstrip('.').lower()
        if domain not in ('lnt.xmu.edu.cn','xmu.edu.cn') or row.get('path') not in (None,'/','/api','/api/'):
            continue
        expires=row.get('expires')
        if expires is not None and (type(expires) not in (int,float) or expires<=time.time()):
            continue
        name,value=row.get('name'),row.get('value')
        if isinstance(name,str) and isinstance(value,str) and cookie_header(f'{name}={value}'):
            pairs.append(f'{name}={value}')
    return '; '.join(pairs)


def cookie_header(header):
    if not re.fullmatch(r'[ -~]+',header):
        return False
    fields = [pair.strip() for pair in header.strip(';').split(';') if pair.strip()]
    return bool(fields) and all(re.fullmatch(r'[^=;\s]+=[^;\r\n]+',field) for field in fields)


def config():
    rosters=[]
    by_student=set()
    cookies=set()
    for row in lines('XMU_AC_SESSION_COOKIES'):
        label, marker, value = row.partition('|')
        if marker and '=' not in label:
            sid=label.strip()
            value=value.strip()
        else:
            sid=''
            value=row
        if not cookie_header(value):
            raise Failure('XMU_AC_SESSION_COOKIES 需要本人完整 Cookie')
        key=tuple(sorted(pair.strip() for pair in value.split(';') if pair.strip()))
        if key in cookies or (sid and sid in by_student):
            continue
        cookies.add(key)
        if sid:
            by_student.add(sid)
        rosters.append(value)
    known_ids=[]
    for row in lines('XMU_AC_ACCOUNTS'):
        user,marker,password=row.partition('|')
        if not marker or not user.strip() or not password.strip():
            raise Failure('旧名册需每行填写 学号|密码')
        known_ids.append(user.strip())
    legacy_ids, legacy_passwords = lines('STUDENT_ID'), lines('PASSWORD')
    if len(legacy_ids)!=len(legacy_passwords):
        raise Failure('旧 STUDENT_ID 与 PASSWORD 必须逐行对应')
    known_ids.extend(legacy_ids)
    read_cache=flag('XMU_AC_PERSIST_COOKIE',True)
    for sid in dict.fromkeys(known_ids):
        if sid in by_student:
            continue
        supplied=cached_cookie(sid) if read_cache else ''
        if supplied:
            cookie_key=tuple(sorted(piece.strip() for piece in supplied.split(';') if piece.strip()))
            if cookie_key in cookies:
                continue
            cookies.add(cookie_key)
        rosters.append(supplied)
    if not rosters:
        raise Failure('请提供本人畅课会话 XMU_AC_SESSION_COOKIES 或旧名册对应的已登录会话')
    poll=count_config('XMU_AC_POLL_SECONDS',0,0,86400)
    interval=count_config('XMU_AC_INTERVAL',15,1,600)
    return rosters,timeout_config('XMU_AC_TIMEOUT',3),(poll,interval)


class Portal:
    def __init__(self,cookie,timeout):
        self.cookie=cookie
        self.timeout=timeout

    def read(self,path,body=None):
        headers={'Cookie':self.cookie,'Accept':'application/json'}
        data=None
        if body is not None:
            headers['Content-Type']='application/json'
            data=json.dumps(body,separators=(',',':')).encode()
        return read_json(Request(ORIGIN+path,headers=headers,data=data),self.timeout,allow_rows=True)

    def profile(self):
        value=self.read('/api/profile')
        if not isinstance(value,dict):
            raise Failure('平台未返回本人身份信息')
        ident=str(value.get('id') or '')
        if not re.fullmatch(r'[0-9]{1,21}',ident):
            raise Failure('本人会话未返回可确认的校内身份编号')
        raw=value.get('name') or value.get('user_name') or value.get('nickname')
        masked=raw.strip()[0]+'***' if isinstance(raw,str) and raw.strip() and raw.strip()[0].isalpha() else '校方会话已确认'
        return ident,masked

    def courses(self):
        semester=self.read('/api/current-semester-info')
        if not isinstance(semester,dict):
            raise Failure('未收到实际学期回执')
        term,year=semester.get('semester'),semester.get('academic_year')
        term=term.get('id') if isinstance(term,dict) else None
        year=year.get('id') if isinstance(year,dict) else None
        if not all(re.fullmatch(r'[0-9]{1,21}',str(item)) for item in (term,year)):
            raise Failure('当前学期字段不足，无法核对本人课程')
        payload={'conditions':{'semester_id':[str(term)],'academic_year_id':[str(year)],
                 'keyword':'','classify_type':'recently_started','display_studio_list':False},
                 'fields':'id,name,display_name','page':1,'page_size':30,'showScorePassedStatus':False}
        result=self.read('/api/my-courses',payload)
        courses=pick_rows(result,'courses')
        ids=[]
        for item in courses:
            ident=str(item.get('id') or '')
            if not re.fullmatch(r'[0-9]{1,21}',ident):
                raise Failure('课程列表含未确认的课程编号')
            ids.append(ident)
        return list(dict.fromkeys(ids))

    def rollcalls(self,course,student):
        return pick_rows(self.read(f'/api/course/{course}/student/{student}/rollcalls?page=1&page_size=20'),'rollcalls')


def pick_rows(response,key):
    rows=response.get(key,response.get('data')) if isinstance(response,dict) else response
    if not isinstance(rows,list) or any(not isinstance(item,dict) for item in rows):
        raise Failure('校方列表缺少可核对的记录')
    return rows


def closed_at(raw):
    if not isinstance(raw,str):
        return False
    try:
        finished=datetime.fromisoformat(raw.replace('Z','+00:00'))
    except ValueError:
        return False
    if finished.tzinfo is None:
        finished=finished.replace(tzinfo=timezone.utc)
    return finished<=datetime.now(timezone.utc)


def entries(cookie,timeout,mode):
    portal=Portal(cookie,timeout)
    student,identity=portal.profile()
    log(f'✅ 本人会话已确认，身份 {identity}')
    courses=portal.courses()
    log(f'✅ 当前学期确认 {len(courses)} 门本人课程')
    poll,interval=mode
    deadline=time.monotonic()+poll
    seen={}
    while True:
        for number,course in enumerate(courses,1):
            for rollcall in portal.rollcalls(course,student):
                ident=str(rollcall.get('id') or rollcall.get('rollcall_id') or '')
                if not re.fullmatch(r'[0-9]{1,21}',ident):
                    continue
                key=(number,ident)
                state=rollcall.get('rollcall_status') or rollcall.get('status')
                label=f'课程 {number} 点名'
                if state=='on_call_fine':
                    seen[key]=(label,'alreadyComplete','校方已确认本人签到')
                elif state in ENDED or closed_at(rollcall.get('end_time')):
                    seen[key]=(label,'skipped','校方点名已结束或已有请假记录')
                elif state in ACTIVE:
                    seen[key]=(label,'manual','请本人在厦门大学企业微信的数字化教学平台按课堂指示完成')
        remaining=deadline-time.monotonic()
        if remaining<=0 or not courses:
            break
        log(f'⏳ 一轮本人点名查询完成，已取得 {len(seen)} 条状态')
        time.sleep(min(interval,remaining))
    return [('学期及课程','success',f'读取 {len(courses)} 门本人课程'),
            *(seen.values() or [('点名查询','skipped','当前未读到本人可操作点名')])]


def send_notice(body, dry):
    switch=os.getenv('QINGLONG_NOTIFY','').strip().lower()
    configured=os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    names=(CATALOG,OLD_FILENAME,Path(__file__).name,'scripts/'+Path(__file__).name,'candidate.py')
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




def run_account(index,token,timeout,mode,dry):
    started=time.monotonic()
    results=dict.fromkeys(COUNTS,0)
    stopped=False
    began=time.monotonic()
    log(f'👤 账号 {index} 开始')
    log(f'🔹 账号 {index} · 阶段 1 校方会话与计划 开始')
    try:
        if dry:
            stages=[('校方会话与计划','skipped','断网预演，已检查本人会话配置')]
        elif not token:
            stages=[('校方会话与计划','manual','请在官方平台正常登录，提供本人畅课会话 Cookie')]
        else:
            stages=entries(token,timeout,mode)
    except ServiceStop as error:
        stopped=True
        stages=[('校方会话与计划','failed',str(error))]
    except Failure as error:
        stages=[('校方会话与计划','failed',str(error))]
    manual=0
    for position,(label,kind,message) in enumerate(stages,1):
        if position>1:
            began=time.monotonic()
            log(f'🔹 账号 {index} · 阶段 {position} {label} 开始')
        if kind=='manual':
            manual+=1
            kind='skipped'
        results['total']+=1
        results[kind]+=1
        icon={'success':'✅','alreadyComplete':'☑️','skipped':'⏭️','failed':'❌'}[kind]
        log(f'{icon} 账号 {index} · 阶段 {position} {label} {message}，耗时 {time.monotonic()-began:.2f} 秒')
    log(f'账号 {index} 统计：总任务 {results["total"]}，成功 {results["success"]}，已完成 {results["alreadyComplete"]}，'
        f'跳过 {results["skipped"]}，失败 {results["failed"]}，需本人操作 {manual}，耗时 {time.monotonic()-started:.2f} 秒')
    return results,stopped,manual


def main():
    begun=time.monotonic()
    started=datetime.now(BEIJING).isoformat(timespec='seconds')
    dry=os.getenv(CRON_QUERY,'0').strip().lower() in TRUE
    config_error=None
    stopped=False
    accounts,results=[],[]
    manual_count=unrun=manual_accounts=0
    log(f'🎓 {TITLE} 开始时间 {started}，运行模式 {"断网预演" if dry else "只读查询"}')
    try:
        dry=flag(CRON_QUERY)
        accounts,timeout,mode=config()
    except Failure as error:
        config_error=str(error)
        log(f'❌ 配置错误：{error}')
    else:
        for index,token in enumerate(accounts,1):
            if stopped:
                unrun+=1
                log(f'⏭️ 账号 {index} 校方要求验证或限流，停止后续请求')
                continue
            stats,stopped,manual=run_account(index,token,timeout,mode,dry)
            results.append(stats)
            manual_count+=manual
            manual_accounts+=bool(manual and not stats['failed'])
    failed=sum(bool(item['failed']) for item in results)
    good=len(results)-failed
    success=0 if dry else good-manual_accounts
    stats={key:sum(result[key] for result in results) for key in COUNTS}
    status=('configuration-error' if config_error else 'partial-failure' if failed and success else
            'failure' if failed else 'dry-run' if dry else 'manual-action-required' if manual_count else 'success')
    code=2 if config_error else int(bool(failed or manual_count))
    footer,_=random_text(dry_run=dry or stopped)
    body=(f'状态 {status}\n账号 {len(accounts)}，成功 {success}，失败 {failed}，预演 {good if dry else 0}，跳过 {unrun}，待本人操作 {manual_accounts}\n'
          f'任务 {stats["total"]}，成功 {stats["success"]}，已完成 {stats["alreadyComplete"]}，跳过 {stats["skipped"]}，失败 {stats["failed"]}，人工待办 {manual_count}')
    try:
        notice='通知已关闭' if '--no-notify' in sys.argv[1:] else send_notice(f'{body}\n{footer}',dry)
    except (OSError,ValueError,RuntimeError):
        notice='通知发送失败'
    finished=datetime.now(BEIJING).isoformat(timespec='seconds')
    elapsed=round(time.monotonic()-begun,3)
    for line in body.splitlines():
        log(line)
    log(f'⏱️ 完成时间 {finished}，总耗时 {elapsed:.2f} 秒，最终状态：{status}，通知 {notice}')
    summary=dict(status=status,mode='dry-run' if dry else 'live',accounts=len(accounts),success=success,failed=failed,
                 skippedAccounts=unrun,manualActions=manual_count,manualAccounts=manual_accounts,dryRunPassed=good if dry else 0,
                 tasks=stats,startedAt=started,finishedAt=finished,notification=notice,elapsedSeconds=elapsed,exitCode=code)
    legacy_status={'configuration-error':'CONFIG_ERROR','dry-run':'DRY_RUN_SUCCESS'}
    summary.update(catalogId='f0ed23d57cf865a3',task='厦门大学畅课自动签到',accountTotal=len(accounts),
                   accountSuccess=success,accountFailed=failed,taskSuccess=stats['success'],
                   taskAlreadyComplete=stats['alreadyComplete'],taskSkipped=stats['skipped'],taskFailed=stats['failed'],
                   dryRun=dry,finalStatus=legacy_status.get(status,status.replace('-','_').upper()),notifyStatus=notice)
    if config_error:
        summary['configError']=config_error
    print('TASK_SUMMARY='+json.dumps(summary,ensure_ascii=False,separators=(',',':')))
    print(footer)
    return code


if __name__=='__main__':
    sys.exit(main())
