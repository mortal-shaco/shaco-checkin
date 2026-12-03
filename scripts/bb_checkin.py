#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: BreezeBlue 每日积分签到
# cron: 2 11 * * *
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 MeowAndy
# qinglong-notification-tasks: 配置检查,配置概况,身份及登录态验证,每日积分领取,积分余额查询
"""BreezeBlue 每日积分签到（青龙独立维护版，MIT）。
来源：MeowAndy/auto-breezeblue，bb_checkin.py、bb_web.py。

BB_ACCOUNTS：每个非空行一个账号；支持原始 Cookie、Cookie: 请求头、
单行 Copy as cURL、邮箱|密码（仅按第一个 | 分割），或单行 JSON 对象：
cookie、email、password、enabled、reward_tier。JSON 可同时提供 Cookie
和邮箱密码，用于会话过期后仅重登一次；密码只在内存使用。
获取 Cookie：浏览器登录 https://breezeblue.ai → 开发者工具 Network →
刷新 → 本站 /api/me 请求 → Request Headers → 复制 Cookie。
邮箱密码使用已注册的邮箱账号；Google 注册账号请用 Cookie。
遇到人机验证请在浏览器完成后改用 Cookie，不注册账号、不伪造验证码。
可显式设置 BB_CONFIG 读取旧版 config.json（只读、不迁移、不回写）；
BB_ACCOUNTS 存在时优先，格式错误不会回退。run 默认签到；test 只查
登录态和余额；list/status 只显示脱敏配置。BB_ACTION 与命令行同名。
保留已发布任务的北京时间 cron 2 11 * * *；UTC 面板对应 2 3 * * *。
服务端每日在 UTC 00:00（北京时间 08:00）重置领取状态。
不安装系统任务、不启动后台进程、不存储凭据；由青龙负责调度。
BB_DRY_RUN=1 完全断网演练；通知仅预览，不调用可能联网的通知模块。
"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
import fnmatch
import http.cookiejar
import inspect
import json
import math
import os
from pathlib import Path
import re
import signal
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

TITLE = 'BreezeBlue 每日积分签到'
BASE = 'https://breezeblue.ai'
USER_AGENT = (
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
    '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
)
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
AUTH_CODES = {'AUTH_REQUIRED', 'UNAUTHORIZED'}
CONFIG_CHECK = '配置检查'
CONFIG_VIEW = '配置概况'
SESSION_CHECK = '身份及登录态验证'
DAILY_CLAIM = '每日积分领取'
BALANCE_CHECK = '积分余额查询'
TASKS = (CONFIG_CHECK, CONFIG_VIEW, SESSION_CHECK, DAILY_CLAIM, BALANCE_CHECK)
OUTCOMES = ('success', 'already_complete', 'skipped', 'failed')
ICONS = dict(zip(OUTCOMES, ('✅', '☑️', '⏭️', '❌')))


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


def log(message):
    print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


def cookie_value(value):
    if not isinstance(value, str) or not value.strip():
        raise TaskError('Cookie 不能为空')
    value = value.strip()
    m = re.search(r'(?:-b|--cookie)\s+[\'\"]([^\'\"]+)[\'\"]', value)
    if not m:
        m = re.search(r'[\'\"]?cookie[\'\"]?\s*:\s*[\'\"]?([^\r\n\'\"]+)', value, re.I)
    if m:
        value = m.group(1).strip()
    if any(c in value for c in '\r\n\x00') or '=' not in value:
        raise TaskError('Cookie 格式错误，请复制请求头的完整值')
    return value


def normalize(account):
    if not isinstance(account, dict):
        raise TaskError('账号必须是对象')
    a = {}
    for k in ('email', 'password', 'cookie', 'reward_tier'):
        v = account.get(k, '')
        if not isinstance(v, str):
            raise TaskError('账号凭据字段必须是文本')
        a[k] = v
    a['email'] = a['email'].strip()
    if not isinstance(account.get('enabled', True), bool):
        raise TaskError('enabled 必须为布尔值')
    a['enabled'] = account.get('enabled', True)
    if a['cookie']:
        a['cookie'] = cookie_value(a['cookie'])
    if bool(a['email']) != bool(a['password']):
        raise TaskError('邮箱与密码必须成对提供')
    if not a['cookie'] and not a['email']:
        raise TaskError('缺少 Cookie 或邮箱密码')
    if a['reward_tier'] not in ('', 'standard', 'discord'):
        raise TaskError('reward_tier 仅支持 standard 或 discord')
    return a


def load_accounts():
    if 'BB_ACCOUNTS' in os.environ:
        rows = [s.rstrip('\r') for s in os.environ['BB_ACCOUNTS'].split('\n') if s.strip()]

        def parse(row):
            if row.lstrip().startswith('{'):
                return json.loads(row)
            email, separator, password = row.partition('|')
            if separator and '@' in email and '=' not in email:
                return {'email': email, 'password': password}
            return {'cookie': row}
    elif os.environ.get('BB_CONFIG'):
        try:
            cfg = json.loads(Path(os.environ['BB_CONFIG']).read_text(encoding='utf-8'))
            if not isinstance(cfg, dict):
                raise ValueError
            rows = cfg.get('accounts', [cfg])
            if not isinstance(rows, list):
                raise ValueError
        except (OSError, ValueError, RecursionError):
            raise TaskError('BB_CONFIG 无法读取或配置格式错误') from None
        parse = lambda row: row
    else:
        raise TaskError('请设置 BB_ACCOUNTS，每个非空行一个账号')
    if not rows:
        raise TaskError('未配置账号')
    accounts = []
    for row in rows:
        try:
            accounts.append(normalize(parse(row)))
        except (TaskError, ValueError, TypeError, RecursionError):
            accounts.append({'invalid': True})
    return accounts


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # 防止凭据随重定向发送到其它地址


class Client:
    def __init__(self, account, dry):
        self.account = account
        self.dry = dry
        self.cookie = account['cookie']
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPCookieProcessor(self.jar))
        self.relogged = False

    def request(self, method, path, payload=None):
        if self.dry:
            raise TaskError('断网预演禁止 HTTP 请求')
        headers = {'Accept': 'application/json', 'User-Agent': USER_AGENT,
                   'Accept-Language': 'en-US,en;q=0.9',
                   'Origin': BASE, 'Referer': BASE + '/app/home',
                   'x-breeze-client-request-id': 'cfr_' + uuid.uuid4().hex}
        if self.cookie:
            headers['Cookie'] = self.cookie
        data = None
        if payload is not None:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(BASE + '/api' + path, data=data, headers=headers, method=method)
        try:
            try:
                response = self.opener.open(req, timeout=25)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                status = response.code
                if status == 401:
                    return status, {}
                raw = response.read(262145)
        except (OSError, urllib.error.URLError, TimeoutError):
            raise TaskError('网络请求失败或超时，未输出响应内容') from None
        if len(raw) > 262144:
            raise TaskError('响应超过大小限制')
        try:
            body = json.loads(raw)
        except (ValueError, UnicodeError):
            raise TaskError(f'HTTP {status}，响应不是有效 JSON') from None
        if not isinstance(body, dict):
            raise TaskError(f'HTTP {status}，响应结构不符')
        return status, body

    def login(self):
        a = self.account
        if not a['email'] or not a['password']:
            raise TaskError('登录态失效，请重新获取 Cookie')
        self.cookie = ''
        self.jar.clear()
        status, body = self.request('POST', '/auth/email/continue', {
            'email': a['email'], 'password': a['password'], 'locale': 'zh', 'next_path': '/app/home'})
        code = business_code(body)
        if code == 'AUTH_SIGNUP_VERIFICATION_REQUIRED':
            raise TaskError('登录需要人机验证，请在浏览器完成验证并重新获取 Cookie')
        if code == 'VALIDATION_ERROR':
            raise TaskError('登录参数未通过校验，请核对已注册邮箱账号与密码，或改用 Cookie')
        if (status != 200 or code in AUTH_CODES or body.get('ok') is False
                or body.get('success') is False or not any(self.jar)):
            raise TaskError(f'登录未通过（HTTP {status}），请在浏览器确认账号及人机验证')
        log('登录接口成功，临时会话仅保留在内存')

    def authenticated(self, method, path, payload=None):
        if not self.cookie and not any(self.jar):
            if self.relogged:
                raise TaskError('本次运行已尝试登录，请在浏览器确认会话')
            self.relogged = True
            self.login()
        status, body = self.request(method, path, payload)
        if status == 401 or business_code(body) in AUTH_CODES:
            if self.relogged or not self.account['email']:
                raise TaskError('登录态失效，请重新获取 Cookie')
            self.relogged = True
            log('会话失效，使用已配置的邮箱密码重登一次')
            self.login()
            status, body = self.request(method, path, payload)
            if status == 401 or business_code(body) in AUTH_CODES:
                raise TaskError('重登后登录态仍无效，请重新获取 Cookie')
        if body.get('ok') is False or body.get('success') is False:
            raise TaskError(f'接口明确报告失败（HTTP {status}）')
        return status, body


def business_code(body):
    code = body.get('code')
    return code.upper() if isinstance(code, str) else ''


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def identity(body, client):
    # 只展示官方明确的非凭据身份；不使用邮箱、手机号或原始响应兜底。
    account = client.account
    credentials = [account['email'], account['password'], account['cookie']]
    credentials.extend(part.partition('=')[2].strip() for part in account['cookie'].split(';'))
    credentials.extend(cookie.value for cookie in client.jar)
    for key in ('display_name', 'nickname', 'username', 'public_uid'):
        v = body.get(key)
        if isinstance(v, (str, int)) and not isinstance(v, bool) and str(v):
            name = str(v)
            if (all(c.isprintable() or c in '\u200c\u200d\u00a0' for c in name)
                    and not re.search(r'[^\s@]+@[^\s@]+\.[^\s@]+|(?<!\d)1[3-9]\d{9}(?!\d)', name)
                    and not any(secret and (secret == name or (len(secret) >= 8 and secret in name))
                                for secret in credentials)):
                return name
    return None


def reset_message(body):
    reset = body.get('daily_claim_next_reset_at')
    if isinstance(reset, str):
        try:
            return '；下次重置 ' + datetime.fromisoformat(reset.replace('Z', '+00:00')).isoformat()
        except ValueError:
            pass
    return ''


def run_account(account, index, action, dry):
    started = time.monotonic()
    steps = {}
    client = None

    def stage(title, operation):
        t = time.monotonic()
        prefix = f'账号 {index} 阶段 {len(steps) + 1}：{title}'
        log(prefix)
        try:
            outcome, message = operation()
        except TaskError as error:
            outcome, message = 'failed', str(error)
        except Exception:
            outcome, message = 'failed', '执行异常，已隐藏异常详情'
        steps[title] = {'outcome': outcome, 'message': message}
        log(f'{prefix} {ICONS[outcome]} {message}；耗时 {time.monotonic() - t:.2f} 秒')
        return outcome

    def check_config():
        if account.get('invalid'):
            raise TaskError('账号格式错误，请检查本账号配置')
        if not account['enabled']:
            return 'skipped', '账号已停用'
        if dry:
            return 'skipped', 'DRY_RUN_OK：配置有效，未发送请求、未修改状态'
        return 'success', '配置有效'

    def config_overview():
        return ('success', f'Cookie：{"已配置" if account["cookie"] else "未配置"}'
                           f'；邮箱密码：{"已配置" if account["email"] else "未配置"}')

    def me():
        nonlocal client
        client = Client(account, dry)
        status, body = client.authenticated('GET', '/me')
        if status != 200 or not any(body.get(k) for k in (
                'id', 'uid', 'email', 'display_name', 'username', 'nickname', 'public_uid')):
            raise TaskError(f'登录态验证未通过（HTTP {status}）')
        who = identity(body, client)
        if who:
            log(f'账号 {index} 官方身份：{who}')
        return 'success', '登录态有效'

    def claim():
        tier = account['reward_tier']
        status, body = client.authenticated('POST', '/credits/daily-claim', {'reward_tier': tier} if tier else None)
        if status in (200, 409) and (body.get('already_claimed') is True or body.get('claimed_today') is True):
            outcome, message = 'already_complete', '今天已签到，无需重复'
        elif status == 200 and body.get('claimed') is True:
            outcome, message = 'success', '签到成功'
        else:
            raise TaskError(f'未得到明确领取成功或已签到凭据（HTTP {status}），不自动重试')
        for key, label in (('credits_issued', '领取积分'), ('balance', '余额')):
            if number(body.get(key)):
                message += f'；{label} {body[key]:g}'
        return outcome, message + reset_message(body)

    def balance():
        status, body = client.authenticated('GET', '/credits/summary')
        if status != 200 or not number(body.get('balance')):
            raise TaskError(f'积分余额查询未通过（HTTP {status}）')
        message = f'余额 {body["balance"]:g}'
        flag = body.get('daily_claim_claimed_today')
        if isinstance(flag, bool):
            message += f'；今日已签：{"是" if flag else "否"}'
        tier = body.get('daily_claim_reward_tier')
        if tier in ('standard', 'discord'):
            message += f'；档位 {tier}'
        return 'success', message + reset_message(body)

    if action in ('list', 'status'):
        operations = [(CONFIG_VIEW, config_overview)]
    else:
        operations = [(SESSION_CHECK, me)]
        if action == 'run':
            operations.append((DAILY_CLAIM, claim))
        operations.append((BALANCE_CHECK, balance))

    configuration = stage(CONFIG_CHECK, check_config)
    for title, operation in operations:
        if configuration != 'success':
            reason = steps[CONFIG_CHECK]['message'] if configuration == 'skipped' else '账号配置错误'
            stage(title, lambda: ('skipped', reason))
        elif title != SESSION_CHECK and SESSION_CHECK in steps and steps[SESSION_CHECK]['outcome'] == 'failed':
            stage(title, lambda: ('skipped', '登录态未验证'))
        else:
            stage(title, operation)

    counts = dict(total=len(steps), success=0, alreadyComplete=0, skipped=0, failure=0)
    legacy_keys = {'already_complete': 'alreadyComplete', 'failed': 'failure'}
    for step in steps.values():
        outcome = step['outcome']
        counts[legacy_keys.get(outcome, outcome)] += 1
    counts['seconds'] = round(time.monotonic() - started, 3)
    log(f'账号 {index} 统计：总任务 {counts["total"]}，成功 {counts["success"]}，'
        f'已完成 {counts["alreadyComplete"]}，跳过 {counts["skipped"]}，失败 {counts["failure"]}，'
        f'耗时 {counts["seconds"]} 秒')
    return {'account': index, 'ok': counts['failure'] == 0,
            'kind': 'error' if counts['failure'] else ('dry-run' if dry else 'completed'),
            'statistics': counts, 'tasks': steps}


def notification_selected():
    switch = os.environ.get('QINGLONG_NOTIFY', 'auto').strip().lower()
    if switch in FALSE:
        return False
    if switch in TRUE:
        return True
    if 'QINGLONG_NOTIFY_SCRIPTS' not in os.environ:
        return False  # listed-only，本脚本没有默认入选名单
    selectors = re.split(r'[,;\s]+', os.environ['QINGLONG_NOTIFY_SCRIPTS'].strip())
    filename = Path(__file__).name
    paths = ('42f0a79c5da31311', 'fcdf36a7475913e5', 'scripts/bb_checkin.py', 'bb_checkin.py',
             filename, 'scripts/' + filename, 'checkin/' + filename)
    return any(fnmatch.fnmatch(p, s) for p in paths for s in selectors if s)


async def await_notice(notice):
    return await asyncio.wait_for(notice, timeout=25)


def send_panel_notice(send, body):
    def timeout(*_):
        raise TimeoutError

    previous_handler = None
    if (hasattr(signal, 'setitimer') and threading.current_thread() is threading.main_thread()
            and not any(signal.getitimer(signal.ITIMER_REAL))):
        previous_handler = signal.signal(signal.SIGALRM, timeout)
        signal.setitimer(signal.ITIMER_REAL, 30)
    try:
        with open(os.devnull, 'w') as sink, redirect_stdout(sink), redirect_stderr(sink):
            result = send(TITLE, body)
            return asyncio.run(await_notice(result)) if inspect.isawaitable(result) else result
    finally:
        if previous_handler is not None:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous_handler)


def notify(body, dry):
    if dry:
        log('通知预览（断网预演不调用通知模块）：' + body)
        return 'dry-run-preview'
    if not notification_selected():
        log('通知：未入选或全局开关关闭')
        return 'disabled'
    # 支持面板注入的 QLAPI.systemNotify，其余发现工作在限时子进程完成。
    helper = """
import asyncio, importlib, importlib.util, inspect, json, os, sys
from pathlib import Path
title, body = json.load(sys.stdin)
try:
    api = importlib.import_module('QLAPI')
except ImportError:
    api = None
send = getattr(api, 'systemNotify', None)
if not callable(send):
    try:
        module = importlib.import_module('notify')
    except ImportError:
        module = None
    send = getattr(module, 'send', None)
    if not callable(send):
        for root in (os.environ.get('QINGLONG_NOTIFY_DIR', ''), '/ql/data/scripts', '/ql/scripts'):
            path = Path(root) / 'notify.py'
            if root and path.is_file():
                spec = importlib.util.spec_from_file_location('ql_notify', path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                send = getattr(module, 'send', None)
                if callable(send):
                    break
if not callable(send):
    sys.exit(1)
result = send(title, body)
if inspect.isawaitable(result):
    result = asyncio.run(asyncio.wait_for(result, timeout=25))
if result is False:
    sys.exit(1)
"""
    try:
        api = globals().get('QLAPI', getattr(builtins, 'QLAPI', None))
        send = getattr(api, 'systemNotify', None)
        if callable(send):
            if send_panel_notice(send, body) is False:
                raise TaskError('通知器报告失败')
        else:
            import subprocess
            env = {key: value for key, value in os.environ.items() if key not in ('BB_ACCOUNTS', 'BB_CONFIG')}
            subprocess.run([sys.executable, '-c', helper], env=env, input=json.dumps([TITLE, body]),
                           text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=30, check=True)
        log('通知：已调用青龙通知器')
        return 'sent'
    except (Exception, SystemExit):
        log('通知：不可用或发送失败，保留业务退出码')
        return 'unavailable-or-failed'


def summarize_tasks(results, config_error):
    details = {title: dict.fromkeys(OUTCOMES, 0) for title in TASKS}
    lines = {title: [] for title in TASKS}
    if config_error:
        details[CONFIG_CHECK]['failed'] += 1
        lines[CONFIG_CHECK].append('❌ ' + config_error)
    for result in results:
        for title, step in result['tasks'].items():
            outcome = step['outcome']
            details[title][outcome] += 1
            lines[title].append(f'账号 {result["account"]} {ICONS[outcome]} {step["message"]}')
    report = []
    for title, counts in details.items():
        report.append(f'{title}：成功 {counts["success"]}，已完成 {counts["already_complete"]}，'
                      f'跳过 {counts["skipped"]}，失败 {counts["failed"]}')
        report.extend(lines[title])
    return details, report


def main():
    start = time.monotonic()
    dry = os.environ.get('BB_DRY_RUN', '').lower() in TRUE
    action = sys.argv[1] if len(sys.argv) == 2 else os.environ.get('BB_ACTION', 'run')
    log('=' * 48)
    log(TITLE + f'；🚀 开始时间 {datetime.now().isoformat(timespec="seconds")}')
    log(f'运行模式：{"断网预演" if dry else "正式"}；动作：' + (action if action in ('run', 'test', 'list', 'status') else '无效'))
    results, accounts, config_error = [], [], ''
    try:
        if len(sys.argv) > 2 or action not in ('run', 'test', 'list', 'status'):
            raise TaskError('动作仅支持 run/test/list/status；计划任务请在青龙管理')
        accounts = load_accounts()
        log(f'账号数量：{len(accounts)}')
        for i, a in enumerate(accounts, 1):
            results.append(run_account(a, i, action, dry))
    except TaskError as error:
        config_error = str(error)
        log(f'账号数量：{len(accounts)}；❌ 配置错误：{error}')
    if accounts and not any(a.get('enabled', True) for a in accounts):
        config_error = '没有启用的账号，无法确认业务成功'
        log('❌ ' + config_error)
    failed = sum(not r['ok'] for r in results)
    success = sum(r['ok'] and r['statistics']['success'] + r['statistics']['alreadyComplete'] > 0 for r in results)
    skipped = len(results) - failed - success
    code = 1 if config_error or failed else 0
    status = 'configuration-error' if config_error else ('partial-failure' if failed and success else 'failure') if failed else 'dry-run' if dry else 'success'
    details, report = summarize_tasks(results, config_error)
    summary = {'ok': code == 0, 'kind': 'summary', 'status': status, 'dryRun': dry, 'accounts': len(accounts),
               'success': success, 'failure': failed, 'skipped': skipped, 'results': results,
               'task_details': details}
    log('-' * 48)
    overview = (f'账号总数 {len(accounts)}，成功 {success}，失败 {failed}，跳过/预演 {skipped}'
                f'；配置错误 {int(bool(config_error))}；状态 {status}')
    log(overview)
    log('子任务统计')
    for line in report:
        log(line)
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    summary['notification'] = notify(('\n'.join([overview, *report]) + "\n" + _ql_run_footer), dry)
    summary['seconds'] = round(time.monotonic() - start, 3)
    summary['finishedAt'] = datetime.now().isoformat(timespec='seconds')
    log(f'完成时间 {summary["finishedAt"]}；总耗时 {summary["seconds"]} 秒；最终状态 {status}；退出码 {code}')
    log('-' * 48)
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(_ql_run_footer, flush=True)
    return code


if __name__ == '__main__':
    sys.exit(main())
