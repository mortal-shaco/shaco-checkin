#!/usr/bin/env python3
# name: 申工社每日任务
# cron: 43 0 * * *
# SPDX-License-Identifier: MIT
"""使用本人申工社会话查询积分、签到，并查看官方目录。"""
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

TITLE = '申工社每日任务'
ORIGIN = 'https://fwdt.shengongshe.org'
LABELS = {'info':'账号积分','sign':'每日签到','read':'申工社文章','service':'可用工社服务','activity':'可用工社活动'}
TRUE, FALSE = {'1','true','yes','on'}, {'0','false','no','off'}
COUNTS = ('total','success','already','skipped','failed')
UI_TITLE = {'read':'请在申工社公众号阅读本人选择的文章',
            'service':'请在申工社公众号打开本人所需服务',
            'activity':'请在申工社公众号浏览本人选择的活动'}


class TaskError(Exception):
    pass


class ServiceStop(TaskError):
    pass


class BlockRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ServiceStop('接口要求跳转，请在申工社官方入口核对登录')


def log(message):
    print(f'[{datetime.now():%H:%M:%S}] {message}',flush=True)


def timestamp():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def read_config():
    items = [item.strip() for item in re.split(r'\r?\n|#',os.getenv('sgs','')) if item.strip()]
    tokens = list(dict.fromkeys(items))
    if not tokens:
        raise TaskError('请配置本人申工社的 sgs Token')
    actions = [action.strip() for action in os.getenv('SGS_TASKS','info,sign').split(',') if action.strip()]
    if not actions or len(set(actions)) != len(actions) or any(action not in LABELS for action in actions):
        raise TaskError('SGS_TASKS 需要可识别且不同的任务名')
    user_agent = os.getenv('SGS_USER_AGENT','qinglong-sgs/1.0').strip()
    if not re.fullmatch(r'[ -~]+',user_agent):
        raise TaskError('SGS_USER_AGENT 需要本人官方会话的有效请求头')
    return tokens, actions, user_agent


def guard(code, message=''):
    if str(code) in {'401','403','429'} or re.search(
        r'验证码|安全验证|人机验证|验证失败|(?:请求|访问|操作)(?:过于)?频繁|风控|限流|未登录|请(?:先)?登录|登录失效|登录过期|captcha|challenge|rate[ _-]?limit|too many requests',
        message,
        re.I,
    ):
        raise ServiceStop('服务要求重新登录、验证或暂缓请求，请在本人申工社公众号确认')


def today_checked(payload):
    message = payload.get('message') or payload.get('msg')
    return isinstance(message,str) and re.fullmatch(r'(?:今日|今天)?(?:已经|已)签到(?:过)?[。！!]*',message.strip()) is not None


class Member:
    def __init__(self, token, user_agent):
        self.token = token
        self.user_agent = user_agent
        self.connection = build_opener(BlockRedirect())
        self.home = None

    def get(self, path, form=None, *, rest=False):
        headers = {'Accept':'application/json','Token':self.token,'User-Agent':self.user_agent}
        if rest:
            headers['Token-Source'] = 'SGS_TOKEN_REQUEST'
        body = None
        if form is not None:
            headers.update(Origin=ORIGIN)
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
            body = urlencode(form).encode()
        request = Request(ORIGIN + path, data=body, headers=headers)
        try:
            with self.connection.open(request,timeout=15) as response:
                guard(response.status)
                if response.status != 200:
                    raise TaskError(f'接口 HTTP {response.status}')
                raw = response.read(1_048_577)
        except HTTPError as error:
            guard(error.code)
            raise TaskError(f'接口 HTTP {error.code}，未确认业务结果') from None
        except (URLError,OSError):
            raise TaskError('连接失败或超时，未确认业务结果') from None
        if len(raw) > 1_048_576:
            raise TaskError('接口响应超过安全上限')
        if raw.lstrip().startswith(b'<'):
            raise ServiceStop('接口返回网页，请在申工社官方入口检查登录和验证')
        try:
            payload = json.loads(raw)
        except (ValueError,UnicodeError,RecursionError):
            guard(None,raw[:160].decode(errors='replace'))
            raise TaskError('未收到可解析的业务回执') from None
        if not isinstance(payload,dict):
            raise TaskError('接口业务回执结构无效')
        for section in (payload,payload.get('data')):
            if isinstance(section,dict):
                guard(section.get('code'),str(section.get('message') or section.get('msg') or ''))
                if section.get('requires_verification') is True:
                    raise ServiceStop('服务要求验证，请在申工社官方入口确认')
        expected = 0 if rest else 200
        if path.endswith('/My/sign') and today_checked(payload):
            return True, payload.get('data')
        if type(payload.get('code')) is not int or payload['code'] != expected:
            raise TaskError('服务未返回明确成功回执，请在申工社核对')
        return False, payload.get('data')

    def info(self):
        _, data = self.get('/sgsWchartApi/api/My/initPage')
        if not isinstance(data,dict) or not isinstance(data.get('name'),str):
            raise TaskError('账号信息缺少可核对的身份')
        points = data.get('integral')
        if type(points) not in (int,float) or not 0 <= points < 10**25 or not math.isfinite(points):
            raise TaskError('账号信息缺少有效积分')
        name = data['name'].strip()
        masked = name[0]+'***' if name and name[0].isalpha() and self.token not in name else '已核对本人会话'
        return 'success',f'{masked}，积分 {points}'

    def sign(self):
        already,_ = self.get('/sgsWchartApi/api/My/sign')
        return ('already','今日已签到') if already else ('success','签到成功')

    def directory(self, action):
        if action == 'read':
            _, data = self.get('/sgsWchartApi/api/ImageText/list',{'page':'1'})
            entries = data.get('news') if isinstance(data,dict) else None
        else:
            if self.home is None:
                _, self.home = self.get('/fwdt-rest/gateway/mobile-center/api/home/management/show',rest=True)
            if not isinstance(self.home,dict):
                raise TaskError('申工社主页目录结构无效')
            if action == 'service':
                entries = self.home.get('navigationList')
            else:
                modules = self.home.get('modularList')
                if not isinstance(modules,list):
                    raise TaskError('申工社活动目录缺少模块')
                lists = [module.get('dataList') for module in modules[1:] if isinstance(module,dict)]
                if not all(isinstance(items,list) for items in lists):
                    raise TaskError('申工社活动目录结构无效')
                entries = [item for group in lists for item in group]
        if not isinstance(entries,list) or any(not isinstance(entry,dict) for entry in entries):
            raise TaskError('未收到可核对的官方目录')
        return 'success',f'读取 {len(entries)} 个官方条目。{UI_TITLE[action]}'


def run_account(index, token, actions, dry, ua):
    began = time.monotonic()
    log(f'👤 账号 {index} 开始')
    stats = dict.fromkeys(COUNTS,0)
    stats['total'] = len(actions)
    valid = re.fullmatch(r'[!-~]+',token) is not None
    client = Member(token,ua) if valid and not dry else None
    stopped = rejected = False
    for number, action in enumerate(actions,1):
        start = time.monotonic()
        prefix = f'账号 {index} · 阶段 {number}/{len(actions)} {LABELS[action]}'
        log(f'🔹 {prefix} 开始')
        try:
            if stopped or rejected or dry and valid:
                state,detail = 'skipped','当前账号已停止' if stopped or rejected else '断网预演，已检查配置'
            elif not valid:
                raise TaskError('Token 格式无效')
            elif action == 'info':
                state,detail = client.info()
            elif action == 'sign':
                state,detail = client.sign()
            else:
                state,detail = client.directory(action)
        except ServiceStop as error:
            stopped = True
            state,detail = 'failed',str(error)
        except TaskError as error:
            rejected = action == 'info' or not valid
            state,detail = 'failed',str(error)
        stats[state] += 1
        icon = {'success':'✅','already':'☑️','failed':'❌','skipped':'⏭️'}[state]
        log(f'{icon} {prefix} {detail}，耗时 {time.monotonic()-start:.2f} 秒')
    log(f'账号 {index} 统计：总任务 {stats["total"]}，成功 {stats["success"]}，已完成 {stats["already"]}，'
        f'跳过 {stats["skipped"]}，失败 {stats["failed"]}，耗时 {time.monotonic()-began:.2f} 秒')
    return stats,stopped


def send_notice(body, dry):
    switch=os.getenv('QINGLONG_NOTIFY','').strip().lower()
    configured=os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    names=('45e40e4a3ee37968','sgs.py','scripts/sgs.py','candidate.py',Path(__file__).name)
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
    begin = time.monotonic()
    started = timestamp()
    flag = os.getenv('SGS_DRY_RUN','0').strip().lower()
    dry = flag in TRUE
    accounts = []
    results = []
    skipped_accounts = 0
    config_error = stopped = False
    log(f'🏢 {TITLE} 开始时间 {started}，运行模式 {"断网预演" if dry else "正式执行"}')
    try:
        if flag not in TRUE | FALSE:
            raise TaskError('SGS_DRY_RUN 开关值无效')
        accounts, actions, user_agent = read_config()
    except TaskError as error:
        config_error = True
        log(f'❌ 配置错误：{error}')
    else:
        for index, account in enumerate(accounts,1):
            if stopped:
                skipped_accounts += 1
                log(f'⏭️ 账号 {index} 服务要求验证或限流，停止后续请求')
                continue
            result,stopped = run_account(index,account,actions,dry,user_agent)
            results.append(result)
    stats = {key:sum(item[key] for item in results) for key in COUNTS}
    failed = sum(bool(item['failed']) for item in results)
    done = len(results)-failed
    status = ('configuration-error' if config_error else 'partial-failure' if failed and done else
              'failure' if failed else 'dry-run' if dry else 'success')
    exit_code = 2 if config_error else int(bool(failed))
    body = (f'状态 {status}\n账号 {len(accounts)}，成功 {0 if dry else done}，失败 {failed}，预演 {done if dry else 0}，跳过 {skipped_accounts}\n'
            f'任务 {stats["total"]}，成功 {stats["success"]}，已完成 {stats["already"]}，跳过 {stats["skipped"]}，失败 {stats["failed"]}')
    footer,_ = random_text(dry_run=dry or stopped)
    try:
        notice = send_notice(f'{body}\n{footer}',dry)
    except (OSError, ValueError, RuntimeError):
        notice = '通知发送失败'
    finished = timestamp()
    elapsed = round(time.monotonic()-begin,3)
    for line in body.splitlines():
        log(line)
    log(f'⏱️ 完成时间 {finished}，总耗时 {elapsed:.2f} 秒，最终状态：{status}，通知 {notice}')
    summary = dict(accounts=len(accounts),success=0 if dry else done,failed=failed,status=status,
                   mode='dry-run' if dry else 'live',taskSuccess=stats['success'],taskFailed=stats['failed'],
                   taskSkipped=stats['skipped'],alreadyComplete=stats['already'],dryRunPassed=done if dry else 0,
                   skippedAccounts=skipped_accounts,startedAt=started,finishTime=finished,elapsedSeconds=elapsed,
                   notification=notice,exitCode=exit_code)
    summary['tasks'] = dict(total=stats['total'],success=summary['taskSuccess'],alreadyComplete=summary['alreadyComplete'],
                            skipped=summary['taskSkipped'],failed=summary['taskFailed'])
    print('TASK_SUMMARY=' + json.dumps(summary,ensure_ascii=False,separators=(',',':')))
    print(footer)
    return exit_code


if __name__=='__main__':
    sys.exit(main())
