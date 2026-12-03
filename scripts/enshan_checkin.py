#!/usr/bin/env python3
# name: 恩山论坛签到
# cron: 59 1 * * *
# SPDX-License-Identifier: MIT
"""使用正常登录后的恩山论坛 Cookie 签到并读取积分。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import fnmatch
import html
import importlib.util
import io
import json
import os
import random
import re
import sys
import time
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from html.parser import HTMLParser
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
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

ORIGIN = 'https://www.right.com.cn'
FORUM = '/forum/'
SIGN_PAGE = FORUM + 'erling_qd-sign_in.html'
SIGN = FORUM + 'plugin.php?id=erling_qd:action&action=sign'
CREDIT_PAGES = tuple(folder + 'home.php?mod=spacecp&ac=credit' + query
                     for folder in (FORUM, '/FORUM/') for query in ('', '&showcredit=1'))
COOKIE_NAMES = ('ENSHAN_COOKIE', 'enshan_cookie', 'EST_cookie')
STEPS = ('验证登录', '查询签到前积分', '提交每日签到', '读取签到统计', '查询签到后积分')
STATUSES = {'success': '✅ 成功', 'alreadyComplete': '☑️ 已完成', 'skipped': '⏭️ 跳过', 'failed': '❌ 失败'}
TRUE = {'1', 'true', 'yes', 'on'}
TITLE = '恩山论坛每日签到'


class TaskFailure(Exception):
    """A fixed, public error message."""


class StopAccount(TaskFailure):
    """A server response that requires stopping this account."""


class SameOriginReads(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        if target.scheme != 'https' or target.netloc != 'www.right.com.cn' or req.get_method() != 'GET':
            raise StopAccount('站点返回非预期跳转，请检查浏览器登录状态')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class ForumPage(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.formhash = ''
        self.uid = ''
        self.logged_in = False
        self.feed(source)
        if not self.formhash:
            token = re.search(r'\bformhash\s*[:=]\s*[\'\"]([\w-]+)[\'\"]', source, flags=re.I)
            self.formhash = token[1] if token else ''
        uid = re.search(r'\bdiscuz_uid\s*=\s*[\'\"]?([1-9]\d*)\b', source)
        if uid:
            self.uid = uid[1]
            self.logged_in = True

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == 'input' and attrs.get('name') == 'formhash':
            self.formhash = attrs.get('value') or ''
        if tag == 'a':
            href = attrs.get('href') or ''
            logout = re.search(r'[?&]action=logout(?:&|$)', href)
            if logout:
                self.logged_in = True
                token = re.search(r'[?&]formhash=([\w-]+)', href)
                if token and not self.formhash:
                    self.formhash = token[1]
            if 'vwmy' in (attrs.get('class') or '').split():
                uid = re.search(r'(?:[?&]uid=|space-uid-)([1-9]\d*)', href)
                if uid:
                    self.uid = uid[1]


def log(message):
    print(f'[{datetime.now():%H:%M:%S}] {message}')


def flag(name, default=False):
    return os.environ[name].strip().lower() in TRUE if name in os.environ else default


def number_setting(name, default, low, high):
    value = int(os.getenv(name, str(default)))
    if not low <= value <= high:
        raise ValueError(name)
    return value


def credentials():
    seen = set()
    raw_accounts = [(row, flag('ENSHAN_DRY_RUN')) for name in COOKIE_NAMES
                    for row in os.getenv(name, '').splitlines() if row.strip()]
    for row in os.getenv('DAILY_ACCOUNTS', '').splitlines():
        task, separator, raw = row.partition('|')
        if not separator or task.strip().upper() != 'ENSHAN':
            continue
        raw = raw.strip()
        if raw.startswith('{'):
            try:
                parsed = json.loads(raw)
                raw = parsed.get('cookie', '') if isinstance(parsed, dict) else ''
            except ValueError:
                raw = ''
        raw_accounts.append((raw, flag('ENSHAN_DRY_RUN', os.getenv('DAILY_DRY_RUN') == '1')))
    for raw, dry in raw_accounts:
        cookie = raw.strip() if isinstance(raw, str) else ''
        try:
            pairs = cookie_fields(cookie)
            auth = tuple(sorted((key, value) for key, value in pairs.items() if key.endswith('_auth')))
            signature = auth or tuple(sorted(pairs.items()))
        except (TaskFailure, UnicodeError):
            yield cookie, dry, False
            continue
        duplicate = signature in seen
        seen.add(signature)
        yield cookie, dry, duplicate


def cookie_fields(raw):
    if not raw or any(ord(char) < 32 or ord(char) == 127 for char in raw) or '&&' in raw:
        raise TaskFailure('Cookie 格式无效')
    raw.encode('latin-1')
    pairs = {}
    for part in raw.split(';'):
        if not part.strip():
            continue
        name, separator, value = part.strip().partition('=')
        if not separator or not re.fullmatch(r'[A-Za-z0-9_!#$%&\'*+.^`|~-]+', name):
            raise TaskFailure('Cookie 格式无效')
        pairs[name] = value
    if not pairs:
        raise TaskFailure('Cookie 格式无效')
    return pairs


def metric(source, label):
    found = re.search(label + r'[\s:：]*(?:</?[^>]+>\s*)*([+-]?\d[\d,]{0,12})(?![\d,])', source)
    return int(found[1].replace(',', '')) if found else None


class ForumSession:
    def __init__(self, cookie, timeout):
        self.cookies = cookie_fields(cookie)
        self.timeout = timeout
        self.opener = build_opener(SameOriginReads())

    def read(self, route, form=None):
        headers = {'Cookie': '; '.join(f'{name}={value}' for name, value in self.cookies.items()),
                   'Accept': 'text/html,application/json;q=0.9', 'Referer': ORIGIN + SIGN_PAGE}
        data = None
        if form is not None:
            headers.update({'X-Requested-With': 'XMLHttpRequest', 'Origin': ORIGIN,
                            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'})
            data = urlencode(form).encode('utf-8')
        request = Request(ORIGIN + route, data=data, headers=headers)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                raw = response.read(2_097_153)
                if len(raw) > 2_097_152:
                    raise TaskFailure('响应超过大小限制')
                source = raw.decode(response.headers.get_content_charset() or 'utf-8', errors='replace')
                if re.search(r'\boo\s*=\s*\[|人机验证|访问频率过高|安全验证|cf-chl-', source, re.I):
                    raise StopAccount('服务要求验证或触发限流，请在浏览器确认后重试')
                for header in response.headers.get_all('Set-Cookie', []):
                    values = SimpleCookie()
                    try:
                        values.load(header)
                    except CookieError:
                        continue
                    for key, morsel in values.items():
                        self.cookies[key] = morsel.value
                return source
        except HTTPError as error:
            with error:
                if error.code == 429:
                    raise StopAccount('服务限制访问频率（HTTP 429）') from None
                if error.code in (401, 403):
                    raise StopAccount(f'服务拒绝访问（HTTP {error.code}），请检查浏览器登录状态') from None
                raise TaskFailure(f'站点返回 HTTP {error.code}') from None
        except (OSError, LookupError):
            raise TaskFailure('请求失败，请检查网络与站点可用性') from None

    def login(self):
        for route in (SIGN_PAGE, FORUM + 'forum.php'):
            try:
                page = ForumPage(self.read(route))
            except StopAccount:
                raise
            except TaskFailure:
                continue
            if re.fullmatch(r'[\w-]{1,64}', page.formhash) and page.logged_in:
                return page
        raise StopAccount('登录状态未验证，请重新登录并更新 Cookie')

    def credits(self):
        for route in CREDIT_PAGES:
            try:
                page = self.read(route)
            except StopAccount:
                raise
            except TaskFailure:
                continue
            coin, points = metric(page, '恩山币'), metric(page, '积分')
            if coin is not None or points is not None:
                group = re.search(r'用户组\s*[:：]\s*([^<\r\n]{1,40})', page)
                user = re.search(r'<a\b[^>]*(?:访问我的空间|[\'\"]vwmy[\'\"])[^>]*>([^<]{1,60})', page, re.I)
                return {'coin': coin, 'points': points, 'contribution': metric(page, '贡献'),
                        'user': self.public_label(user), 'group': self.public_label(group)}
        raise TaskFailure('论坛积分页未返回可核验的余额')

    def public_label(self, match):
        value = re.sub(r'[^\w .·-]', '', html.unescape(match[1])).strip() if match else ''
        if any(secret and secret in value for secret in self.cookies.values()):
            return ''
        return re.sub(r'(?<!\d)1[3-9]\d{9}(?!\d)', '[手机号已隐藏]', value)

    def sign(self, formhash):
        text = self.read(SIGN, {'formhash': formhash})
        try:
            response = json.loads(text)
        except (ValueError, RecursionError):
            response = {'message': text}
        if not isinstance(response, dict):
            raise TaskFailure('签到回执格式无法识别')
        message = response.get('message') or response.get('msg') or ''
        status = response.get('status')
        if not isinstance(message, str) or any(term in message for term in ('未签到', '错误', '无效', '失败', '不能')):
            raise TaskFailure('签到回执显示失败，请检查登录状态')
        if any(term in message for term in ('已签到', '已经签到', '今日已签')):
            state = 'alreadyComplete'
        elif response.get('success') is not False and status in (None, 1, '1', 'success', 'ok') and (
                response.get('success') is True or status is not None or '签到成功' in message or '打卡成功' in message):
            state = 'success'
        else:
            raise TaskFailure('站点未明确确认今日签到结果')
        streak = str(response.get('continuous_days', ''))
        return state, int(streak) if re.fullmatch(r'[0-9]{1,9}', streak) else None

    def statistics(self, formhash, streak):
        values = {'today_points': None, 'continuous_days': streak, 'total_days': None}
        for route in (FORUM + 'erling_qd-sign_in_m.html', SIGN_PAGE):
            try:
                page = self.read(route)
            except StopAccount:
                raise
            except TaskFailure:
                continue
            auth = ForumPage(page)
            if not auth.logged_in and auth.formhash != formhash:
                continue
            for key, label, css in (('today_points', '今日积分', 'erqd-current-point'),
                                    ('continuous_days', '连续签到', 'erqd-continuous-days'),
                                    ('total_days', '总签到天数', 'erqd-total-days')):
                if values[key] is not None:
                    continue
                match = re.search(css + r'[^>]*>\s*(\d{1,9})(?!\d)', page)
                number = int(match[1]) if match else metric(page, label)
                if number is not None and number >= 0:
                    values[key] = number
            if None not in values.values():
                break
        return values


def execute_account(index, total, cookie, dry, duplicate, seen_uids, timeout):
    start = time.monotonic()
    result = {'account': index, 'success': False, 'status': 'failed', 'message': '', 'user': '',
              'group': '', 'contribution': None, 'today_points': None, 'total_days': None, 'continuous_days': None,
              'sign_statistics_status': '未读取', 'stages': []}
    for span in ('before', 'after'):
        result[f'coin_{span}'] = result[f'point_{span}'] = None
    log(f'════ 账号 {index}/{total} 开始 · {"断网预演" if dry else "正式执行"} · Cookie 已隐藏 ════')

    def stage(name, action=None, reason='前置阶段未完成', failure_is_fatal=False):
        began = time.monotonic()
        state, detail, value, stop = 'skipped', reason, None, False
        if action is not None:
            log(f'🔄 {name} · 开始')
            try:
                state, detail, value = action()
            except (TaskFailure, UnicodeError) as error:
                stop = isinstance(error, StopAccount) or failure_is_fatal
                state = 'failed'
                detail = str(error) if isinstance(error, TaskFailure) else 'Cookie 格式无效'
        elapsed = round(time.monotonic() - began, 3)
        result['stages'].append(dict(name=name, status=state, message=detail, elapsedSeconds=elapsed))
        log(f'{STATUSES[state]} · {name} · {detail} · 耗时 {elapsed:.3f} 秒')
        return value, stop

    def login():
        session = ForumSession(cookie, timeout)
        if dry or duplicate:
            return 'skipped', '断网预演，Cookie 格式通过' if dry and not duplicate else '同一账号凭据已列出', None
        page = session.login()
        if page.uid in seen_uids:
            return 'skipped', '同一论坛账号已处理', None
        if page.uid:
            seen_uids.add(page.uid)
        return 'success', '登录通过', (session, page)

    def credits(session, span):
        row = session.credits()
        result[f'coin_{span}'], result[f'point_{span}'] = row['coin'], row['points']
        for key in ('user', 'group', 'contribution'):
            if row[key] is not None and row[key] != '':
                result[key] = row[key]
        return 'success', f'恩山币 {shown(row["coin"])}，积分 {shown(row["points"])}', None

    def checkin(session, page):
        state, streak = session.sign(page.formhash)
        result['continuous_days'] = streak
        result['success'] = True
        result['status'], result['message'] = (('already_checked_in', '今日已签到') if state == 'alreadyComplete'
                                               else ('checked_in', '签到成功'))
        return state, result['message'], True

    def read_statistics(session, page):
        values = session.statistics(page.formhash, result['continuous_days'])
        result.update(values)
        read = any(value is not None for value in values.values())
        result['sign_statistics_status'] = '已读取站点提供的统计' if read else '站点未提供可核验的签到统计'
        return ('success' if read else 'skipped'), result['sign_statistics_status'], None

    account, stopped = stage(STEPS[0], login, failure_is_fatal=True)
    if account:
        session, page = account
        _, stopped = stage(STEPS[1], lambda: credits(session, 'before'))
        checked, rejected = stage(STEPS[2], None if stopped else lambda: checkin(session, page))
        _, blocked = stage(STEPS[3], (lambda: read_statistics(session, page)) if checked and not rejected else None)
        stage(STEPS[4], None if stopped or rejected or blocked else lambda: credits(session, 'after'))
    else:
        status = result['stages'][0]['status']
        for name in STEPS[1:]:
            stage(name, reason='服务未访问' if status == 'skipped' else '登录或配置校验未通过')
        if status == 'skipped':
            result['status'] = 'dry_run' if dry and not duplicate else 'skipped'
            result['success'] = result['status'] == 'dry_run'
    if not result['message']:
        result['message'] = next((step['message'] for step in result['stages'] if step['status'] == 'failed'),
                                 result['stages'][0]['message'])
    result['statistics'] = {key: sum(step['status'] == key for step in result['stages']) for key in STATUSES}
    result['statistics'].update(total=len(STEPS), elapsedSeconds=round(time.monotonic() - start, 3))
    for line in counters(result['statistics']):
        log(line)
    log(f'════ 账号 {index} 结束 · {result["message"]} · 耗时 {result["statistics"]["elapsedSeconds"]:.3f} 秒 ════')
    log(f'📊 账号进度 {index}/{total} ({100 * index / total:.1f}%)')
    return result


def shown(value):
    return '未知' if value is None or value == '' else value


def counters(values):
    return [f'📋 总数 {values["total"]}', *(f'{label} {values[key]}' for key, label in STATUSES.items())]


def send_summary(body, dry):
    mode = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    if mode in {'0', 'false', 'no', 'off'}:
        return '通知关闭'
    selection = os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    selectors = ('bec8a601d5a51b0a', 'enshan_checkin.py', 'scripts/enshan_checkin.py',
                 '356ce64d45cd5e6e', 'polymerization.js', 'scripts/polymerization.js')
    if selection is not None and mode not in TRUE and not any(
            fnmatch.fnmatchcase(value, pattern) for pattern in re.split(r'[,;\s]+', selection) if pattern
            for value in selectors):
        return '未选中通知'
    if dry:
        return '断网预演已生成通知，未发送'
    custom = os.getenv('QINGLONG_NOTIFY_DIR')
    paths = [Path(custom) / 'notify.py'] if custom else []
    paths.extend((Path('/ql/data/scripts/notify.py'), Path('/ql/scripts/notify.py')))
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        try:
            from notify import send
        except Exception:
            send = None
        if not callable(send):
            for path in paths:
                if path.is_file():
                    try:
                        spec = importlib.util.spec_from_file_location('qinglong_notify', path)
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        send = getattr(module, 'send', None)
                    except Exception:
                        continue
                    if callable(send):
                        break
        if not callable(send):
            return '通知模块不可用'
        try:
            send(TITLE, body)
            return '通知已发送'
        except Exception:
            return '通知发送失败'


def main():
    began = time.monotonic()
    started_at = datetime.now().astimezone().isoformat(timespec='seconds')
    accounts = list(credentials())
    dry = all(row[1] for row in accounts) if accounts else flag('ENSHAN_DRY_RUN')
    mode = '断网预演' if dry else '混合（按账号）' if any(row[1] for row in accounts) else '正式执行'
    log(f'🌐 {TITLE} · 开始时间 {started_at} · 运行模式 {mode} · 计划账号 {len(accounts)}')
    problem, results = '', []
    try:
        timeout = number_setting('ENSHAN_HTTP_TIMEOUT', 20, 5, 120)
        legacy_delay = 900 if flag('EST_ENABLE_RANDOM_WAIT') else 0
        delay_name = 'ENSHAN_MAX_RANDOM_DELAY' if 'ENSHAN_MAX_RANDOM_DELAY' in os.environ else 'MAX_RANDOM_DELAY'
        max_delay = number_setting(delay_name, legacy_delay, 0, 3600)
        if not accounts:
            problem = 'ENSHAN_COOKIE 未配置，请每行填写一个账号的完整 Cookie'
    except ValueError:
        problem = '超时或随机延迟配置无效，请检查说明中的范围'
    if not problem:
        if max_delay and not dry and flag('RANDOM_SIGNIN', True):
            wait = random.randint(0, max_delay)
            log(f'⏳ 随机启动延迟 {wait} 秒')
            time.sleep(wait)
        seen_uids = set()
        results = [execute_account(i, len(accounts), cookie, preview, dup, seen_uids, timeout)
                   for i, (cookie, preview, dup) in enumerate(accounts, 1)]
    if dry and results and all(row['status'] in {'dry_run', 'skipped'} for row in results):
        print(f'DRY_RUN_OK: validated {len(accounts)} account(s); no network requests or state changes were made')
    account_counts = {key: 0 for key in STATUSES}
    for row in results:
        key = {'checked_in': 'success', 'already_checked_in': 'alreadyComplete',
               'skipped': 'skipped', 'dry_run': 'skipped'}.get(row['status'], 'failed')
        account_counts[key] += 1
    account_counts['total'] = len(results)
    exit_code = 2 if problem or (dry and account_counts['failed']) else int(account_counts['failed'] > 0)
    status = ('configuration_error' if exit_code == 2 else
              ('partial_failure' if any(row['success'] for row in results) else 'failure') if exit_code else
              'dry_run' if dry else 'success' if any(row['success'] for row in results) else 'skipped')
    totals = {key: sum(row['statistics'][key] for row in results) for key in ('total', *STATUSES)}
    lines = ['📊 账号统计', *counters(account_counts), '📊 任务统计', *counters(totals)]
    for row in results:
        lines.append(f'账号 {row["account"]} · {row["message"]}')
        if row['status'] in {'checked_in', 'already_checked_in'}:
            lines.append(f'  {row["user"] or ""} 恩山币 {shown(row["coin_before"])} → {shown(row["coin_after"])}，'
                         f'积分 {shown(row["point_before"])} → {shown(row["point_after"])}，'
                         f'用户组 {shown(row["group"])}，贡献 {shown(row["contribution"])}，'
                         f'今日签到积分 {shown(row["today_points"])}，连续签到 {shown(row["continuous_days"])} 天，'
                         f'总签到 {shown(row["total_days"])} 天')
    if problem:
        lines.append('❌ ' + problem)
    footer, _ = random_text(dry_run=dry or bool(problem), timeout=3)
    notification = send_summary('\n'.join([*lines, footer]), dry)
    finished = datetime.now().astimezone().isoformat(timespec='seconds')
    elapsed = round(time.monotonic() - began, 3)
    for line in lines:
        log(line)
    log(f'🏁 完成时间 {finished} · 总耗时 {elapsed:.3f} 秒 · {status} · {notification}')
    summary = {'application': 'enshan', 'dryRun': dry, 'total': len(results), 'accountStatistics': account_counts,
               'succeeded': sum(row['success'] for row in results), 'failed': account_counts['failed'],
               'accounts': results, 'startTime': started_at, 'finishedAt': finished, 'status': status,
               'exitCode': exit_code, 'elapsedSeconds': elapsed, 'notification': notification,
               'taskStatistics': totals}
    encoded = json.dumps(summary, ensure_ascii=False, separators=(',', ':'))
    print('SUMMARY_JSON=' + encoded)
    print('TASK_SUMMARY=' + encoded)
    print(footer)
    return exit_code


def handler(event, context):
    return main()


if __name__ == '__main__':
    sys.exit(main())
