#!/usr/bin/env python3
# name: 吾爱破解每日签到
# cron: 25 6 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 核验账号配置,申请每日任务,领取签到奖励

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import datetime
from fnmatch import fnmatchcase
import html.parser
from http.cookiejar import Cookie, CookieJar
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import parse_qs, unquote, urlsplit
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, ProxyHandler, Request, build_opener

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

TITLE = '吾爱破解每日签到'
BASE = 'https://www.52pojie.cn/'
TASKS = BASE + 'home.php?mod=task'
URLS = (
    BASE + 'home.php?mod=task&do=apply&id=2&referer=%2F',
    BASE + 'home.php?mod=task&do=draw&id=2',
)
LEGACY_APPLY = BASE + 'home.php?mod=task&do=apply&id=2'
SESSION_NAMES = ('POJIE_COOKIE', 'PJ52_COOKIE', 'CookieWA')
ENABLED = {'1', 'on', 'true', 'yes'}
DISABLED = {'0', 'off', 'false', 'no'}
STATES = {'success': '✅ 成功', 'alreadyComplete': '☑️ 已完成', 'skipped': '⏭️ 跳过', 'failed': '❌ 失败'}
VERIFY = re.compile(r'安全验证|安全校验|人机验证|验证码|(?:请求|访问|操作)(?:过于)?频繁|限流|风控|'
                    r'captcha|verify you are human|checking your browser|just a moment|access denied|too many requests', re.I)
SELECTORS = ('11b4c2ed42746ce1', '0ee602c1c54b9470', TITLE, '52pojie', '52pojie.py', '52pojie.js',
             'scripts/52pojie.py', 'scripts/52pojie.js')


class TaskError(Exception):
    """A fixed error suitable for a public task log."""


class ServiceStop(TaskError):
    """Stop remaining forum actions after a service restriction."""


class Page(html.parser.HTMLParser):
    """Extract only the forum's message box and official signed-in user link."""

    VOID_TAGS = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'wbr'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.elements = []
        self.message_parts = []
        self.name_parts = []
        self.login_form = False
        self.owner = None
        self.title_parts = []

    def handle_starttag(self, tag, attributes):
        details = dict(attributes)
        if tag == 'input' and (details.get('type') == 'password' or details.get('name') == 'password'):
            self.login_form = True
        if tag in self.VOID_TAGS:
            return
        message = details.get('id') == 'messagetext'
        logged_in_name = False
        if tag == 'a' and any(account_area for _, _, account_area, _ in self.elements):
            href = urlsplit(details.get('href') or '')
            params = parse_qs(href.query)
            uid = params.get('uid', [''])[0]
            logged_in_name = (href.netloc.lower() in ('', 'www.52pojie.cn') and
                              params.get('mod') == ['space'] and re.fullmatch(r'[0-9]+', uid) is not None)
            if logged_in_name:
                self.owner = uid
        self.elements.append((tag, message, 'vwmy' in (details.get('class') or '').split(), logged_in_name))

    def handle_endtag(self, tag):
        for index in range(len(self.elements) - 1, -1, -1):
            if self.elements[index][0] == tag:
                del self.elements[index:]
                return

    def handle_data(self, text):
        if any(tag == 'title' for tag, *_ in self.elements):
            self.title_parts.append(text)
        if any(message for _, message, _, _ in self.elements):
            self.message_parts.append(text)
        if any(name for _, _, _, name in self.elements):
            self.name_parts.append(text)

    @property
    def message(self):
        return ' '.join(''.join(self.message_parts).split())


class SameSiteRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        if target.scheme != 'https' or target.netloc.lower() != 'www.52pojie.cn' or target.path not in {
            '/', '/home.php', '/member.php', '/forum.php', '/index.php',
        }:
            raise ServiceStop('论坛请求跳转到未确认的页面，请在本人浏览器核对')
        if req.full_url != TASKS:
            raise ServiceStop('论坛签到请求要求跳转，请在本人浏览器核对')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self, fields):
        self.secrets = set(fields.values())
        self.jar = CookieJar()
        for name, value in fields.items():
            self.jar.set_cookie(Cookie(version=0, name=name, value=value, port=None, port_specified=False,
                                       domain='www.52pojie.cn', domain_specified=False, domain_initial_dot=False,
                                       path='/', path_specified=True, secure=True, expires=None, discard=True,
                                       comment=None, comment_url=None, rest={}))
        self.opener = build_opener(ProxyHandler({}), SameSiteRedirect(), HTTPCookieProcessor(self.jar))

    def get(self, url, method='GET'):
        req = Request(url, method=method, headers={
            'User-Agent': 'QinglongForumCheckin/1.0', 'Accept': 'text/html', 'Accept-Encoding': 'identity', 'Referer': BASE,
        })
        try:
            with self.opener.open(req, timeout=20) as response:
                data = response.read(2_097_153)
                if response.status != 200 or len(data) > 2_097_152:
                    raise TaskError('论坛响应状态或大小异常')
                self.secrets.update(cookie.value for cookie in self.jar)
                detected = re.search(br'charset\s*=\s*["\x27]?([\w-]+)', data[:4096], re.I)
                encoding = response.headers.get_content_charset()
                if not encoding and detected:
                    encoding = detected[1].decode('ascii')
                page = Page()
                contents = data.decode(encoding or 'gb18030')
                page.feed(contents)
                page.close()
                if not page.owner and not page.message and re.search(
                    r'enable javascript|captcha|checking your browser|安全验证|人机验证', contents, re.I,
                ):
                    raise ServiceStop('论坛返回浏览器验证页，请在本人浏览器处理')
                return page
        except HTTPError as error:
            code = error.code
            error.close()
            if code in (401, 403, 429, 503):
                raise ServiceStop('论坛要求重新登录、验证或暂停访问，请在本人浏览器完成') from None
            raise TaskError(f'论坛 HTTP {code}，未确认签到业务') from None
        except TaskError:
            raise
        except (OSError, ValueError, LookupError):
            raise TaskError('论坛 HTTP、超时或回执格式异常') from None


def log(line):
    print(f'[{datetime.datetime.now():%H:%M:%S}] {line}', flush=True)


def parse_account(text):
    if '=' not in text:
        text = unquote(text)
    if any(not 32 <= ord(char) < 127 for char in text):
        raise TaskError('Cookie 包含非 HTTP 字符')
    fields = {}
    for piece in text.split(';'):
        if not piece.strip():
            continue
        name, equal, credential = piece.strip().partition('=')
        if not equal or not re.fullmatch(r"[0-9A-Za-z!#$%&'*+.^_`|~-]+", name):
            raise TaskError('Cookie 字段应为名称=值')
        if name in fields and fields[name] != credential:
            raise TaskError('同一 Cookie 中的同名字段值冲突')
        fields[name] = credential
    auth = [(name, value) for name, value in fields.items() if name.endswith('_auth') and value]
    if len(auth) != 1:
        raise TaskError('每行填写一个含非空 _auth 字段的账号 Cookie')
    full = auth[0][0] == 'htVC_2132_auth' and bool(fields.get('htVC_2132_saltkey'))
    return auth[0], (fields, full, '')


def load_accounts(env):
    accounts = {}
    duplicates = 0
    for name in SESSION_NAMES:
        for raw in env.get(name, '').splitlines():
            line = raw.strip()
            if not line:
                continue
            try:
                identity, account = parse_account(line)
            except TaskError as error:
                accounts[object()] = (None, False, str(error))
                continue
            existing = accounts.get(identity)
            if existing is not None:
                duplicates += 1
                if existing[1] or not account[1]:
                    continue
            accounts[identity] = account
    return list(accounts.values()), duplicates


def check_page(page):
    message = page.message
    if VERIFY.search(message + ' ' + ' '.join(page.title_parts)):
        raise ServiceStop('论坛要求验证或限制访问，请在本人浏览器确认')
    if page.login_form and not page.owner or any(text in message for text in ('请先登录', '需要先登录', '尚未登录', '登录后才能')):
        raise TaskError('官方提示需要重新登录')


def result_status(page, final, legacy):
    check_page(page)
    message = page.message
    if any(text in message for text in ('失败', '异常', '错误', '未完成', '未能', '无法', '不能', '尚未')):
        raise TaskError('论坛回执未确认签到完成')
    already = ('您已完成', '本期您已完成', '今日已签到', '今天已经签到', '已经领取过', '已领取奖励')
    if legacy:
        already += ('下期再来', '您已经完成', '您已经领取', '您已经签到', '您已经做过')
    if any(text in message for text in already):
        return 'alreadyComplete', '官方已确认今日签到'
    if not final:
        if any(text in message for text in ('申请成功', '申请任务成功', '成功申请', '已申请', '已经申请', '正在进行')):
            return 'success', '论坛已确认申请，继续核验奖励回执'
        raise TaskError('申请回执不明确，请在本人论坛页面核对')
    done = ('任务已成功完成', '任务完成，您将', '签到成功', '成功领取')
    if any(text in message for text in done) or (legacy and '恭喜您' in message and '已完成' in message):
        return 'success', '官方确认签到成功'
    raise TaskError('未收到明确完成回执，请核对论坛签到页面')


def show_identity(page, secrets):
    name = ' '.join(''.join(page.name_parts).split())
    if not name or len(name) > 80 or re.search(r'\b1[3-9]\d{9}\b|(?:_auth|token|saltkey)\s*=', name, re.I):
        return
    if any(value and (value in name or unquote(value) in name) for value in secrets):
        return
    if name[0].isalpha():
        log('👤 官方账号 · ' + name[0] + '***')


def run_account(index, total_accounts, account, dry, owners):
    fields, full, problem = account
    steps = [('核验账号配置', None, ''), ('本人论坛会话', TASKS, 'GET')]
    if full:
        steps.extend(zip(('申请每日任务', '领取签到奖励'), URLS, ('GET',) * 2))
    else:
        steps.append(('提交论坛签到', LEGACY_APPLY, 'PUT'))
    started = time.monotonic()
    log(f'👤 账号 {index}/{total_accounts} · {"申请并领取" if full else "兼容签到"}')
    counts = dict.fromkeys(STATES, 0)
    final_status = 'skipped' if dry else 'success'
    stopped = False
    client = None
    for number, (label, endpoint, method) in enumerate(steps, 1):
        at = time.monotonic()
        try:
            if not endpoint:
                if problem:
                    raise TaskError(problem)
                if not dry:
                    client = Client(fields)
                state, detail = 'success', 'Cookie 格式有效'
            elif counts['failed'] or final_status in ('alreadyComplete', 'skipped') and not dry:
                state, detail = 'skipped', '已完成或前置步骤未放行'
            elif dry:
                state, detail = 'skipped', '断网预演，未执行请求'
            else:
                page = client.get(endpoint, method)
                show_identity(page, client.secrets)
                if endpoint == TASKS:
                    check_page(page)
                    if not page.owner:
                        raise TaskError('未核验到本人论坛会话，请在浏览器重新登录')
                    if page.owner in owners:
                        final_status = state = 'skipped'
                        detail = '同一论坛账号已经处理'
                    else:
                        owners.add(page.owner)
                        state, detail = 'success', '本人会话已确认'
                else:
                    state, detail = result_status(page, number == len(steps), not full)
                    if number == len(steps) or state == 'alreadyComplete':
                        final_status = state
        except ServiceStop as error:
            state, detail = 'failed', str(error)
            final_status = state
            stopped = True
        except TaskError as error:
            state, detail = 'failed', str(error)
            final_status = state
        counts[state] += 1
        log(f'阶段 {number}/{len(steps)} · {label} · {STATES[state]} · {detail} · 耗时 {time.monotonic() - at:.2f} 秒')
    log(f'📊 账号 {index} · 进度 {len(steps)}/{len(steps)} · 耗时 {time.monotonic() - started:.2f} 秒')
    log(' · '.join(f'{STATES[key]} {value}' for key, value in counts.items()))
    return final_status, dict(account=index,total=len(steps),**counts,elapsedMs=round((time.monotonic()-started)*1000)), stopped


PYTHON_NOTIFICATION = '''import importlib.util
from pathlib import Path
import sys
file, title = sys.argv[1:]
if file:
    sys.path.insert(0, str(Path(file).parent))
    spec = importlib.util.spec_from_file_location("ql_forum_notify", file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    send = module.send
else:
    try:
        from notify import send
    except ImportError:
        raise SystemExit(3)
raise SystemExit(1 if send(title, sys.stdin.read()) is False else 0)
'''
JS_NOTIFICATION = '''
const {sendNotify} = require(process.argv[1]);
const body = require('node:fs').readFileSync(0, 'utf8');
Promise.resolve().then(() => sendNotify(process.argv[2], body))
  .then(result => { if (result === false) process.exitCode = 1; })
  .catch(() => { process.exitCode = 1; });
'''


def qinglong_push(body):
    directories = [Path('/ql/data/scripts'), Path('/ql/scripts'), Path(__file__).resolve().parent]
    if custom := os.getenv('QINGLONG_NOTIFY_DIR'):
        directories.insert(0, Path(custom))
    py_files = [str(folder / 'notify.py') for folder in directories if (folder / 'notify.py').is_file()] + ['']
    js_files = [str(folder / 'sendNotify.js') for folder in directories if (folder / 'sendNotify.js').is_file()]
    env = {key: value for key, value in os.environ.items() if key not in (*SESSION_NAMES, 'BARK_KEY', 'barkKey')}
    jobs = [(sys.executable, PYTHON_NOTIFICATION, path) for path in py_files]
    jobs += [('node', JS_NOTIFICATION, path) for path in js_files]
    for executable, source, path in jobs:
        try:
            proc = subprocess.run([executable, '-c' if executable == sys.executable else '-e', source, path, TITLE],
                                  env=env, input=body, text=True, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, timeout=20, check=False)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if proc.returncode == 0:
            return '已发送'
    return '不可用或失败'


def bark_push(body, key):
    request = Request('https://api.day.app/push', method='POST', headers={'Content-Type': 'application/json'},
                      data=json.dumps({'title': TITLE, 'body': body, 'device_key': key,
                                       'ext_params': {'group': TITLE}}, ensure_ascii=False).encode())
    opener = build_opener(ProxyHandler({}), NoRedirect())
    for attempt in range(1, 4):
        try:
            with opener.open(request, timeout=10) as response:
                raw = response.read(16_385)
                if response.status == 200 and len(raw) <= 16_384:
                    receipt = json.loads(raw)
                    if isinstance(receipt, dict) and receipt.get('code') == 200:
                        return '已发送'
        except (OSError, ValueError):
            pass
        log(f'⚠️ Bark 第 {attempt}/3 次未确认送达')
    return '发送失败'


def notification(body, dry):
    mode = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower() or 'auto'
    if mode in DISABLED:
        return '已关闭'
    if mode not in ENABLED | {'auto'}:
        return '通知开关无效'
    if mode == 'auto' and 'QINGLONG_NOTIFY_SCRIPTS' in os.environ:
        patterns = re.split(r'[,;\s]+', os.environ['QINGLONG_NOTIFY_SCRIPTS'])
        if not any(fnmatchcase(name, pattern) for name in SELECTORS for pattern in patterns if pattern):
            return '未被选择'
    if dry:
        return '断网预演'
    qinglong = qinglong_push(body)
    key = os.getenv('BARK_KEY') or os.getenv('barkKey')
    return f'青龙：{qinglong}，Bark：{bark_push(body, key)}' if key else f'青龙：{qinglong}'


def main():
    started = time.monotonic()
    started_at = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    mode = (os.getenv('POJIE_DRY_RUN') or os.getenv('PJ52_DRY_RUN', '0')).strip().lower()
    dry = mode in ENABLED
    valid_mode = dry or mode in DISABLED
    accounts, duplicates = load_accounts(os.environ)
    log(f'📋 {TITLE} · 开始时间 {started_at} · {"断网预演" if dry else "正式执行"} · 账号数 {len(accounts)} · 去重 {duplicates} 条')
    config_error = not accounts or not valid_mode
    results = dict.fromkeys(STATES, 0)
    stages = dict.fromkeys(STATES, 0)
    rows = []
    owners = set()
    stopped = False
    if config_error:
        log('❌ 请填写 POJIE_COOKIE，并将 POJIE_DRY_RUN 设为 0 或 1')
        status = 'configuration-error'
    else:
        for index, account in enumerate(accounts, 1):
            if stopped:
                log(f'⏭️ 账号 {index}/{len(accounts)} · 服务已触发验证或限制，停止后续请求')
                results['skipped'] += 1
                continue
            state, counts, stopped = run_account(index, len(accounts), account, dry, owners)
            results[state] += 1
            rows.append(counts)
            for key in stages:
                stages[key] += counts[key]
        if results['failed']:
            status = 'partial-failure' if results['success'] or results['alreadyComplete'] else 'failure'
        else:
            status = 'dry-run' if dry else 'success'
    footer, _ = random_text(dry_run=dry or config_error or stopped)
    lines = [f'📊 {TITLE} · {status} · 账号统计 共 {len(accounts)}',
             ' · '.join(f'{STATES[key]} {value}' for key, value in results.items()),
             f'子任务统计 总数 {sum(stages.values())} · ' + ' · '.join(f'{STATES[key]} {value}' for key, value in stages.items())]
    sent = notification('\n'.join([*lines, footer]), dry or not valid_mode)
    for line in lines:
        log(line)
    duration = round(time.monotonic() - started, 3)
    finished_at = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    log(f'🏁 完成时间 {finished_at} · 耗时 {duration:.2f} 秒 · 状态 {status} · 通知 {sent}')
    code = int(config_error or bool(results['failed']))
    tasks = {'total': sum(stages.values()), **stages}
    result = dict(task=TITLE, status=status, mode='dry-run' if dry else 'live', accounts=len(accounts), **results,
                  stages=tasks, tasks=tasks, results=rows, configurationErrors=int(config_error),
                  dryRunPassed=results['skipped'] if dry else 0, notification=sent,
                  startedAt=started_at, finishedAt=finished_at, durationSeconds=duration, elapsedMs=round(duration*1000), exitCode=code)
    print('TASK_SUMMARY=' + json.dumps(result, ensure_ascii=False, separators=(',', ':')), flush=True)
    print(footer, flush=True)
    return code


if __name__ == '__main__':
    sys.exit(main())
