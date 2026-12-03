#!/usr/bin/env python3
# name: 劲友家日常任务
# cron: 12 2 * * *
# SPDX-License-Identifier: MIT
"""通过本人劲友家小程序会话读取积分、种植状态和活动次数。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

from datetime import datetime
import fnmatch
from importlib.util import find_spec
import json
import math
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

TITLE = '劲友家日常任务'
BASE = 'https://jjw.jingjiu.com/app-jingyoujia/'
APP_ID = 'wx10bc773e0851aedd'
TASKS = {
    'info':'身份和积分','garden':'种植状态','photo-query':'活动照片次数','sign':'每日签到',
    'daily-water':'每日水滴','beat':'拍一拍','turntable':'转盘','like':'点赞','subscribe':'订阅',
    'survey':'问卷','share':'分享','run':'运动奖励','photo':'照片打卡','health-draw':'健康活动抽奖',
    'red-rain':'活动红包','herb-game':'药材游戏',
}
READ_ONLY = {'info','garden','photo-query'}
TRUE, FALSE = {'1','true','yes','on'}, {'0','false','no','off'}
COUNTS = ('total','success','alreadyComplete','skipped','failed')


class TaskError(Exception):
    pass


class ServiceStop(TaskError):
    pass


class BlockRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ServiceStop('劲友家要求跳转，请在官方小程序确认登录')


def log(message):
    print(f'[{datetime.now():%H:%M:%S}] {message}',flush=True)


def stamp():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def enabled(name):
    value=os.getenv(name, '0').strip().lower()
    if value not in TRUE | FALSE:
        raise TaskError(f'{name} 开关值无效')
    return value in TRUE


def load_config():
    rows=[row.strip() for row in os.getenv('jyjck','').splitlines() if row.strip()]
    if not rows:
        raise TaskError('请配置本人的 jyjck 会话')
    actions=['info'] + os.getenv('JYJ_TASKS','sign,daily-water').split(',')
    actions=list(dict.fromkeys(action.strip() for action in actions if action.strip()))
    if enabled('jyjRun') and 'run' not in actions:
        actions.append('run')
    if any(action not in TASKS for action in actions):
        raise TaskError('JYJ_TASKS 包含未知活动')
    agent=os.getenv('JYJ_USER_AGENT','qinglong-jyj/1.0').strip()
    if not re.fullmatch(r'[ -~]+',agent):
        raise TaskError('JYJ_USER_AGENT 请求头格式无效')
    accounts, seen = [],set()
    for row in rows:
        token, sep, uid = row.partition('#')
        if not sep or not re.fullmatch(r'[ -~]+',token.strip()) or not uid.strip() or re.search(r'[\x00-\x1f\x7f]',uid):
            accounts.append(None)
            continue
        principal=uid.strip()
        if principal in seen:
            continue
        seen.add(principal)
        accounts.append(token.strip())
    return accounts,actions,agent


def guard(code, message=''):
    if str(code) in {'401','403','429'} or re.search(
        r'验证码|安全验证|人机验证|验证失败|(?:请求|访问|操作)(?:过于)?频繁|风控|限流|未登录|请(?:先)?登录|登录失效|登录过期|captcha|challenge|rate[ _-]?limit|too many requests',
        message,
        re.I,
    ):
        raise ServiceStop('服务要求重新登录、验证或暂缓访问，请在劲友家官方小程序确认')


class Reader:
    def __init__(self, token, agent):
        self.token=token
        self.agent=agent
        self.open=build_opener(BlockRedirect())

    def get(self, path):
        request=Request(BASE+path,headers={'Accept':'application/json','Authorization':self.token,
            'AppId':APP_ID,'User-Agent':self.agent,'Referer':f'https://servicewechat.com/{APP_ID}/544/page-frame.html'})
        try:
            with self.open.open(request,timeout=15) as response:
                guard(response.status)
                if response.status!=200:
                    raise TaskError(f'接口 HTTP {response.status}')
                raw=response.read(1_048_577)
        except HTTPError as error:
            guard(error.code)
            raise TaskError(f'接口 HTTP {error.code}，未确认查询结果') from None
        except (URLError,OSError):
            raise TaskError('连接失败或超时，未确认查询结果') from None
        if len(raw)>1_048_576:
            raise TaskError('接口响应超过安全上限')
        if raw.lstrip().startswith(b'<'):
            raise ServiceStop('接口返回网页，请回到官方小程序检查登录')
        try:
            result=json.loads(raw)
        except (ValueError,UnicodeError,RecursionError):
            guard(None,raw[:160].decode(errors='replace'))
            raise TaskError('接口未返回有效回执') from None
        if not isinstance(result,dict):
            raise TaskError('查询响应结构无效')
        for section in (result,result.get('data')):
            if isinstance(section,dict):
                guard(section.get('code'),str(section.get('msg') or section.get('message') or ''))
                if section.get('requires_verification') is True:
                    raise ServiceStop('服务要求验证，请在劲友家官方小程序确认')
        if type(result.get('code')) is not int or result['code']!=200 or 'data' not in result:
            raise TaskError('服务没有明确确认查询成功')
        return result['data']

    def identity(self):
        profile=self.get('app/jingyoujia/customer/detail')
        if not isinstance(profile,dict) or not profile:
            raise TaskError('未确认本人会员详情')
        name=profile.get('nickName')
        masked='官方会话已核验'
        if isinstance(name,str) and (text:=name.strip()) and text[0].isalpha() and self.token not in text:
            masked=text[0]+'***'
        data=self.get('app/jingyoujia/customer/queryIntegralLog')
        fields=(('totalIntegral','可用积分'),('totalDelIntegral','已使用积分'),('totalIncIntegral','累计积分'))
        if not isinstance(data,dict) or not all(number(data.get(key)) for key,_ in fields):
            raise TaskError('积分回执缺少可核验数值')
        return masked+'，'+'，'.join(f'{label} {data[key]}' for key,label in fields)

    def garden(self):
        result=self.get('app/jingyoujia/game/currentGrowMedicine')
        if result is None:
            return '当前暂无种植记录；请在小程序管理药材'
        if not isinstance(result,dict):
            raise TaskError('种植状态响应结构未确认')
        amount=result.get('surplusWaterNum')
        return f'种植状态已查询，下一阶段还需 {amount} 克水滴' if number(amount) else '种植状态已查询，请在小程序查看详情'

    def photos(self):
        remaining=self.get('business/jingfan/queryFinishPhotoTimes')
        if type(remaining) is int and 0<=remaining<10**9:
            return f'服务返回照片打卡次数 {remaining}'
        if isinstance(remaining,dict):
            times=remaining.get('finishPhotoTimes')
            if type(times) is int and 0<=times<10**9:
                return f'服务返回照片打卡次数 {times}'
        return '已读取活动照片状态，次数请以小程序页面为准'


def number(value):
    return type(value) in (int,float) and 0<=value<10**28 and math.isfinite(value)


def run_account(index, token, actions, agent, dry):
    began=time.monotonic()
    stats=dict.fromkeys(COUNTS,0)
    stats['total']=len(actions)
    stopped=rejected=False
    client=Reader(token,agent) if token and not dry else None
    manual=0
    log(f'👤 账号 {index} 开始')
    for ordinal,action in enumerate(actions,1):
        start=time.monotonic()
        label=f'账号 {index} · 阶段 {ordinal}/{len(actions)} {TASKS[action]}'
        log(f'🔹 {label} 开始')
        try:
            if stopped or rejected:
                state,message='skipped','当前账号已停止'
            elif not token:
                raise TaskError('需填写本人 authorization#userid，会话字段不能含控制字符')
            elif dry:
                state,message='skipped','断网预演'
            elif action not in READ_ONLY:
                manual+=1
                state,message='skipped','正常写入授权待确认，请在劲友家官方小程序办理'
            elif action=='info':
                state,message='success',client.identity()
            elif action=='garden':
                state,message='success',client.garden()
            else:
                state,message='success',client.photos()
        except ServiceStop as error:
            stopped=True
            state,message='failed',str(error)
        except TaskError as error:
            rejected=action=='info' or not token
            state,message='failed',str(error)
        stats[state]+=1
        icon={'success':'✅','failed':'❌','skipped':'⏭️'}[state]
        log(f'{icon} {label} {message}，耗时 {time.monotonic()-start:.2f} 秒')
    log(f'账号 {index} 统计：总任务 {stats["total"]}，成功 {stats["success"]}，已完成 0，'
        f'跳过 {stats["skipped"]}，失败 {stats["failed"]}，耗时 {time.monotonic()-began:.2f} 秒')
    return stats,stopped,manual


def send_notice(body, dry):
    switch=os.getenv('QINGLONG_NOTIFY','').strip().lower()
    configured=os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    names=('d484be6cd2a617db','jyj.py','scripts/jyj.py','candidate.py',Path(__file__).name)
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
    began=time.monotonic()
    started=stamp()
    dry=os.getenv('JYJ_DRY_RUN','0').strip().lower() in TRUE
    log(f'🌿 {TITLE} 开始时间 {started}，运行模式 {"断网预演" if dry else "正式执行"}')
    accounts, results=[], []
    stopped=config_error=False
    skipped_accounts=manual_count=manual_accounts=0
    try:
        dry=enabled('JYJ_DRY_RUN')
        accounts,actions,user_agent=load_config()
    except TaskError as error:
        config_error=True
        log(f'❌ 配置错误：{error}')
    else:
        for index,account in enumerate(accounts,1):
            if stopped:
                skipped_accounts+=1
                log(f'⏭️ 账号 {index} 服务要求验证或限流，不再启动')
                continue
            counts,stopped,manual=run_account(index,account,actions,user_agent,dry)
            results.append(counts)
            manual_count+=manual
            manual_accounts+=bool(manual and not counts['failed'])
    tasks={key:sum(row[key] for row in results) for key in COUNTS}
    failed=sum(bool(row['failed']) for row in results)
    valid=len(results)-failed
    success=0 if dry else valid-manual_accounts
    status=('configuration-error' if config_error else 'partial-failure' if failed and success else
            'failure' if failed else 'dry-run' if dry else 'manual-action-required' if manual_count else 'success')
    code=2 if config_error else int(bool(failed or manual_count))
    body=(f'状态 {status}\n账号 {len(accounts)}，成功 {success}，失败 {failed}，预演 {valid if dry else 0}，跳过 {skipped_accounts}，待小程序办理 {manual_accounts}\n'
          f'任务 {tasks["total"]}，成功 {tasks["success"]}，已完成 {tasks["alreadyComplete"]}，跳过 {tasks["skipped"]}，失败 {tasks["failed"]}，人工待办 {manual_count}')
    footer,_=random_text(dry_run=dry or stopped)
    try:
        delivery=send_notice(f'{body}\n{footer}',dry)
    except (OSError,ValueError,RuntimeError):
        delivery='通知发送失败'
    finished=stamp()
    elapsed=round(time.monotonic()-began,3)
    for line in body.splitlines():
        log(line)
    log(f'⏱️ 完成时间 {finished}，总耗时 {elapsed:.2f} 秒，最终状态：{status}，通知 {delivery}')
    summary=dict(mode='dry-run' if dry else 'live',accounts=len(accounts),success=success,failed=failed,status=status,
                 tasks=tasks,notification=delivery,startedAt=started,finishedAt=finished,elapsedSeconds=elapsed,
                 manualActions=manual_count,manualAccounts=manual_accounts,skippedAccounts=skipped_accounts,
                 dryRunPassed=valid if dry else 0,exitCode=code)
    print('TASK_SUMMARY='+json.dumps(summary,ensure_ascii=False,separators=(',',':')))
    print(footer)
    return code


if __name__=='__main__':
    sys.exit(main())
