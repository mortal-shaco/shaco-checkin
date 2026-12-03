#!/usr/bin/env python3
# name: 佛山职院企微学工签到
# cron: */5 7-22 * * *
# SPDX-License-Identifier: GPL-3.0-only
"""查询本人校方签到状态，实际签到由官方入口完成。"""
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


def read_json(request,timeout):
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
    if not isinstance(payload,dict):
        raise Failure('校方接口返回数据结构无效')
    for part in (payload,payload.get('data')):
        if not isinstance(part,dict):
            continue
        guard(part.get('code'))
        guard(part.get('errcode'), str(part.get('message') or part.get('msg') or part.get('errmsg') or ''))
        if part.get('requires_verification') is True:
            raise ServiceStop('校方要求验证，请回官方入口')
    return payload


TITLE = '佛山职院企微学工签到查询'
CATALOG = '1a77e89326b6c406'
OLD_FILENAME = 'fvti_wecom_checkin.py'
CRON_QUERY = 'FVTI_DRY_RUN'


def config():
    roster = []
    for name in ('FVTI_ACCOUNTS','FVTI_TOKEN'):
        for row in os.getenv(name,'').splitlines():
            value=row.strip()
            if not value or value.startswith('#'):
                continue
            token=value.split('|',1)[0] if '|' in value else value.split(',',1)[0]
            if token.strip().lower().startswith('bearer '):
                token=token.strip()[7:]
            roster.append(token.strip())
    if not roster:
        raise Failure('请配置本人企微学工 FVTI_ACCOUNTS 或 FVTI_TOKEN')
    return list(dict.fromkeys(roster)),timeout_config('FVTI_TIMEOUT',5),flag('FVTI_FORCE_SIGN')


def within(value):
    if not isinstance(value,str):
        return False
    try:
        lower, upper=(datetime.strptime(item.strip(),'%H:%M').time() for item in value.split(' 至 '))
    except ValueError:
        return False
    current=datetime.now(BEIJING).time()
    return lower<=current<=upper if lower<=upper else current>=lower or current<=upper


def entries(token,timeout,force):
    endpoint='https://zhxg.fvti.edu.cn/PhoneApi/api/SignIn/GetStuSignInList'
    req=Request(endpoint,headers={'Authorization':'Bearer '+token,'Accept':'application/json'})
    raw=read_json(req,timeout)
    if raw.get('errcode') not in (None,0,'0') or isinstance(raw.get('errcode'),bool):
        raise Failure('校方未确认企微学工会话')
    listing=raw.get('List')
    tasks=listing.get('Items') if isinstance(listing,dict) else None
    if not isinstance(tasks,list):
        raise Failure('未领取到可核对的企微学工任务列表')
    statuses=[('企微任务读取','success',f'校方返回 {len(tasks)} 项活动')]
    if force:
        statuses.append(('旧强制选项','skipped','该选项仅查询提醒，实际签到请本人使用企微'))
    for index, task in enumerate(tasks,1):
        label=f'任务 {index}'
        if not isinstance(task,dict):
            statuses.append((label,'failed','活动字段无法核对'))
            continue
        state=task.get('QD')
        if state in ('是','已签到','已签'):
            statuses.append((label,'alreadyComplete','校方显示本人已签到'))
        elif state=='否' and within(task.get('QDTimeText')):
            statuses.append((label,'manual','活动在签到窗口，须本人在官方企微确认实际位置及完成签到'))
        elif state=='否':
            statuses.append((label,'skipped','校方未显示活动在当前签到窗口'))
        else:
            statuses.append((label,'failed','未收到校方可识别的签到状态'))
    return statuses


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
        if not re.fullmatch(r'[!-~]+',token):
            raise Failure('本人会话 Token 格式无效')
        if dry:
            stages=[('校方会话与计划','skipped','断网预演，已检查本人会话配置')]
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
    config_error=stopped=False
    accounts,results=[],[]
    manual_count=unrun=manual_accounts=0
    log(f'🎓 {TITLE} 开始时间 {started}，运行模式 {"断网预演" if dry else "只读查询"}')
    try:
        dry=flag(CRON_QUERY)
        accounts,timeout,mode=config()
    except Failure as error:
        config_error=True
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
    summary.update(catalogId='1a77e89326b6c406',task='佛山职院企微学工签到',dryRun=dry,notify=notice,elapsedSec=elapsed,
                   alreadyComplete=stats['alreadyComplete'],skipped=stats['skipped'])
    print('TASK_SUMMARY='+json.dumps(summary,ensure_ascii=False,separators=(',',':')))
    print(footer)
    return code


if __name__=='__main__':
    sys.exit(main())
