#!/usr/bin/env python3
# name: 超级爱实习签到状态查询
# cron: 2,47 8 * * *
# SPDX-License-Identifier: MIT
# 上游：katriyda/chaoji-aishixi，cx/clockin.py、cx/bjtime.py、cx/config.py
# 上游版本：757831380ac0a074c0cbcbdf94d9a25b0ce5ac56
# qinglong-notification-tasks: 签到状态查询
#
# MIT License
#
# Copyright (c) 2026 超级爱实习 contributors
#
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

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import asyncio
from collections import Counter
from contextlib import closing, redirect_stderr, redirect_stdout
from datetime import date, datetime, timedelta, timezone
import http.client
import importlib
import importlib.util
import inspect
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import urlencode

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


TITLE = '超级爱实习签到状态查询'
TASK = '签到状态查询'
HOST = 'sx.chaoxing.com'
BASE_PATH = '/internship/clockin-user'
BEIJING = timezone(timedelta(hours=8))
RESPONSE_LIMIT = 256 * 1024
ENABLED = {'1', 'true', 'yes', 'on'}
DISABLED = {'0', 'false', 'no', 'off'}
LABELS = {
    'success': '✅ 成功',
    'already_complete': '☑️ 已完成',
    'skipped': '⏭️ 跳过',
    'failed': '❌ 失败',
}


class QueryError(Exception):
    """可直接展示的固定错误信息。"""


def parse_accounts(raw):
    accounts = []
    seen = set()
    for line in raw.split('\n'):
        line = line.strip(' \t\r')
        if not line:
            continue
        plan, delimiter, cookie = line.partition('|')
        plan, cookie = plan.strip(' \t'), cookie.strip(' \t')
        if not delimiter or not re.fullmatch(r'[1-9][0-9]{0,19}', plan):
            accounts.append(('', '', '计划编号格式无效'))
            continue
        pairs = [part.strip(' ') for part in cookie.split(';') if part.strip(' ')]
        if not pairs or any(not re.fullmatch(r"[!#$%&'*+\-.^_`|~0-9A-Za-z]+=[ -~]*", part) for part in pairs):
            accounts.append(('', '', 'Cookie 格式无效'))
            continue
        key = (plan, tuple(pairs))
        if key not in seen:
            seen.add(key)
            accounts.append((plan, cookie, ''))
    return accounts


def query_date(value):
    if not value:
        return datetime.now(BEIJING).date().isoformat()
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return value
    except ValueError:
        pass
    raise QueryError('CX_DATE 必须是有效的 YYYY-MM-DD 日期')


def account_identity(data, secrets):
    for field in ('nickname', 'nickName', 'username', 'userName', 'displayName', 'publicUid', 'publicUID'):
        value = data.get(field)
        if type(value) is int and field in ('publicUid', 'publicUID'):
            value = str(value)
        if not isinstance(value, str) or not 1 <= len(value) <= 120 or not value.isprintable():
            continue
        if not value.strip() or re.search(r'(?<!\d)(?:\+?86[ -]?)?1[3-9]\d[ -]?\d{4}[ -]?\d{4}(?!\d)', value):
            continue
        if re.search(r'(?:cookie|token|password|authorization|session|deviceid)\s*[:=]', value, re.I):
            continue
        if any(secret in value for secret in secrets):
            continue
        return value
    return ''


def read_result(raw, day, secrets):
    try:
        payload = json.loads(raw.decode('utf-8'))
    except (ValueError, RecursionError):
        raise QueryError('状态接口未返回有效 JSON') from None
    if not isinstance(payload, dict) or payload.get('success') is False:
        raise QueryError('状态接口返回业务失败')
    data = payload.get('data')
    status = data.get('sclockinStatus') if isinstance(data, dict) else None
    if type(status) is not int or not 0 <= status <= 2_147_483_647:
        raise QueryError('状态接口缺少有效的签到状态')

    result = f'{day} 签到状态码 {status}'
    outcome = 'success'
    if status == 1:
        outcome = 'already_complete'
        result = f'{day} 已签到'
        value = data.get('sclockinTime')
        if isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:?\d{2})?', value):
            try:
                clock_time = datetime.fromisoformat(value.replace('Z', '+00:00'))
                if clock_time.tzinfo:
                    clock_time = clock_time.astimezone(BEIJING)
                result += f'，北京时间 {clock_time:%Y-%m-%d %H:%M:%S}'
            except (ValueError, OverflowError):
                pass
    return outcome, result, account_identity(data, secrets)


def query_status(plan, cookie, day, secrets):
    target = f'{BASE_PATH}/get/stu/{plan}/date?{urlencode({"date": day})}'
    try:
        with closing(http.client.HTTPSConnection(HOST, timeout=12)) as connection:
            connection.request('GET', target, headers={
                'Accept': 'application/json',
                'Cookie': cookie,
                'Referer': f'https://{HOST}{BASE_PATH}/app/stu-clockin/{plan}',
            })
            with connection.getresponse() as response:
                if 300 <= response.status < 400 or response.status in (401, 403):
                    raise QueryError(f'会话无效、计划无权访问或请求被重定向（HTTP {response.status}）')
                if response.status != 200:
                    raise QueryError(f'状态请求失败（HTTP {response.status}）')
                raw = response.read(RESPONSE_LIMIT + 1)
    except TimeoutError:
        raise QueryError('状态请求超时') from None
    except (OSError, http.client.HTTPException):
        raise QueryError('状态请求连接失败或响应不完整') from None
    if len(raw) > RESPONSE_LIMIT:
        raise QueryError('状态接口响应过大')
    return read_result(raw, day, secrets)


def panel_sender():
    api = globals().get('QLAPI')
    sender = getattr(api, 'systemNotify', None)
    if callable(sender):
        return sender
    for module_name in ('QLAPI', 'qinglong'):
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as error:
            if error.name != module_name:
                raise
            continue
        api = getattr(module, 'QLAPI', module)
        sender = getattr(api, 'systemNotify', None)
        if callable(sender):
            return sender
    return None


def fallback_sender():
    try:
        module = importlib.import_module('notify')
    except ModuleNotFoundError as error:
        if error.name != 'notify':
            raise
    else:
        sender = getattr(module, 'send', None)
        if callable(sender):
            return sender

    directories = [os.getenv('QINGLONG_NOTIFY_DIR'), '/ql/data/scripts', '/ql/scripts']
    for directory in filter(None, directories):
        path = Path(directory) / 'notify.py'
        if path.is_file():
            spec = importlib.util.spec_from_file_location('_qinglong_account_notify', path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, 'send', None)
            if callable(sender):
                return sender
    return None


def send_summary(body, dry_run):
    if dry_run:
        return '⏭️ 断网预演未发送'
    # 上架打包会按脚本选择列表为每个脚本解析 auto，并禁止未上架脚本推送。
    if os.getenv('QINGLONG_NOTIFY', '0').strip().lower() not in ENABLED:
        return '⏭️ 当前脚本未启用通知'
    try:
        with open(os.devnull, 'w') as sink, redirect_stdout(sink), redirect_stderr(sink):
            sender = panel_sender() or fallback_sender()
            if sender is None:
                return '⚠️ 通知渠道不可用'
            result = sender(TITLE, body)
            if inspect.iscoroutine(result):
                result = asyncio.run(asyncio.wait_for(result, timeout=15))
            if result is False:
                return '⚠️ 通知发送失败'
    except (Exception, SystemExit):
        return '⚠️ 通知发送失败'
    return '✅ 已提交通知'


def counts_text(counts):
    return '，'.join(f'{label} {counts[key]}' for key, label in LABELS.items())


def main():
    started = time.monotonic()
    print(f'==== {TITLE} 开始 ====')
    print(f'开始时间：{datetime.now():%Y-%m-%d %H:%M:%S}')
    dry_setting = os.getenv('CX_DRY_RUN', '0').strip().lower()
    dry_run = dry_setting in ENABLED
    print(f'运行模式：{"断网预演" if dry_run else "正式查询"}')

    raw_accounts = os.getenv('CX_ACCOUNTS', '')
    accounts = parse_accounts(raw_accounts)
    total = len(accounts)
    print(f'账号数量：{total}')
    if total:
        print(f'[{datetime.now():%H:%M:%S}] [阶段 1] 查询计划共 {total} 项')
    config_error = ''
    day = ''
    try:
        if not accounts:
            raise QueryError('缺少 CX_ACCOUNTS，每行填写计划编号|Cookie')
        if dry_setting not in ENABLED | DISABLED:
            raise QueryError('CX_DRY_RUN 必须填写有效的开关值')
        day = query_date(os.getenv('CX_DATE', '').strip())
    except QueryError as error:
        config_error = str(error)
        print(f'[{datetime.now():%H:%M:%S}] [阶段 1] ❌ {config_error}（{time.monotonic() - started:.2f} 秒）')

    secrets = {cookie for _, cookie, error in accounts if not error}
    for line in raw_accounts.split('\n'):
        _, _, cookie = line.partition('|')
        for pair in cookie.split(';'):
            _, _, value = pair.partition('=')
            value = value.strip(' \r\t"')
            if value:
                secrets.add(value)

    results = []
    for index, (plan, cookie, error) in enumerate(accounts, 1):
        account_started = time.monotonic()
        print(f'==== 账号 {index}/{total} 开始 ====')
        identity = ''
        try:
            if config_error or error:
                raise QueryError(config_error or error)
            if dry_run:
                outcome, result = 'skipped', f'断网预演通过，{day} 查询已跳过'
            else:
                outcome, result, identity = query_status(plan, cookie, day, secrets)
        except QueryError as failure:
            outcome, result = 'failed', str(failure)
        results.append((outcome, result))
        elapsed = time.monotonic() - account_started
        identity_label = f'，账号身份 {identity}' if identity else ''
        print(f'[{datetime.now():%H:%M:%S}] [阶段 1] {LABELS[outcome]} {TASK}，{result}{identity_label}（{elapsed:.2f} 秒）')
        account_counts = Counter([outcome])
        print(f'账号统计 · 总数：1，{counts_text(account_counts)}，耗时 {elapsed:.2f} 秒')
        print(f'==== 账号 {index}/{total} 完成 ====')
        if index % 10 == 0 or index == total:
            print(f'[{datetime.now():%H:%M:%S}] [阶段 1] 进度 {index}/{total}（{index / total:.0%}）')

    outcomes = Counter(outcome for outcome, _ in results)
    counts = {key: outcomes[key] for key in LABELS}
    exit_code = int(bool(config_error or counts['failed']))
    if config_error or (results and all(error for _, _, error in accounts)):
        status, final = 'configuration-error', '配置错误 ❌'
    elif counts['failed']:
        partial = counts['success'] + counts['already_complete'] > 0
        status = 'partial-failure' if partial else 'failure'
        final = '部分账号失败 ❌' if partial else '查询失败 ❌'
    elif dry_run:
        status, final = 'dry-run', '断网预演完成 ⏭️'
    else:
        status, final = 'success', '签到状态查询完成 ✅'

    footer, _ = random_text(dry_run=dry_run)
    account_summary = f'账号统计 · 总数：{total}，{counts_text(counts)}'
    task_summary = f'任务统计 · 总数：{len(results)}，{TASK}，{counts_text(counts)}'
    notification_lines = [account_summary, task_summary]
    if config_error and not results:
        notification_lines.append(config_error)
    for index, (outcome, result) in enumerate(results, 1):
        notification_lines.append(f'账号 {index} {LABELS[outcome]}，{result}')
    notification_lines.append(footer)
    notification = send_summary('\n'.join(notification_lines), dry_run)

    print('📊 === 汇总统计 ===')
    print(account_summary)
    print(task_summary)
    print(f'总耗时：{time.monotonic() - started:.2f} 秒')
    print(f'完成时间：{datetime.now():%Y-%m-%d %H:%M:%S}')
    print(f'最终状态：{final}')
    print(f'通知状态：{notification}')
    summary = {
        'status': status,
        'dry_run': dry_run,
        'accounts': total,
        **counts,
        'task_details': {TASK: counts},
    }
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer)
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())
