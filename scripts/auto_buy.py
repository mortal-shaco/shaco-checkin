#!/usr/bin/env python3
# name: 上海杨浦积分与商城兑换
# cron: 0 0 10 * * *
"""上海杨浦 App 积分和商城定时兑换。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import fnmatch
import json
import math
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta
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

TITLE = '上海杨浦'
MALL = 'https://mall-api.shmedia.tech/'
POINTS_BASES = {
    'device': 'https://app.ypmedia.cn/media-basic-port/api/app/',
    'legacy': 'https://app.ypmedia.cn/media-basic-port/api/app/',
    'media': 'https://ypapi.shmedia.tech/media-basic-port/api/app/',
}
TASKS = {
    'sign': ('001', '签到', (0, 0)),
    'read': ('002', '阅读', (2, 4)),
    'video': ('003', '视频', (10, 15)),
    'favor': ('005', '收藏', (15, 20)),
    'comment': ('006', '评论', (30, 35)),
    'share': ('007', '分享', (5, 10)),
}
DEVICE_CHANNEL = 'a978f44b3e284e5e86777f9d4e3be7bb'
VIDEO_CHANNEL = 'd7036c2839e047b48fe64bc36987650c'
MEDIA_CHANNELS = (DEVICE_CHANNEL, '01ff4b46f6bf4e19af6fe88e6320a6c1',
                  'ba1f152e715f4ee99e6e13a02f6a218e', '0375dc90023f43ffafaf9bc161c30348',
                  '0ea24f917ab54157bcd2cecffbf9bfa2')
CATALOGS = (
    ('限时商品', {'seller_id': '31011001', 'page_no': 1, 'page_size': 10,
                  'shop_cat_id': '1544652237932859394', 'sort': 'create_desc'}),
    ('虚拟商品', {'seller_id': '31011001', 'page_no': 1, 'page_size': 20,
                  'shop_cat_id': '1431136756879056898', 'sort': 'create_desc', 'keyword': ''}),
)
MALL_AGENT = ('Mozilla/5.0 (Linux; Android 10; MI 8 SE Build/QKQ1.190828.002; wv) '
              'AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/87.0.4280.101 '
              'Mobile Safari/537.36Rmt/YangPu; Version/3.0.2')
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
LIMIT = 1024 * 1024


class TaskError(Exception):
    """A static explanation suitable for logs."""


class StopRun(TaskError):
    """A request requires verification or its outcome is unknown."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def log(message):
    print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


def stage(name, callback):
    start = time.monotonic()
    log(f'▶️ 阶段 {name}开始')
    try:
        result = callback()
    except TaskError as error:
        log(f'❌ 阶段 {name}失败，{error}，耗时 {time.monotonic() - start:.3f} 秒')
        raise
    log(f'✅ 阶段 {name}完成，耗时 {time.monotonic() - start:.3f} 秒')
    return result


def setting(name, default, *aliases):
    return next((os.environ[key] for key in (name, *aliases) if key in os.environ), default)


def flag(name, default='0', *aliases):
    value = setting(name, default, *aliases).strip().lower()
    if value not in TRUE | FALSE:
        raise TaskError(f'{name} 必须设为开启或关闭')
    return value in TRUE


def dry_mode():
    names = ('SHYP_DRY_RUN', 'SHYP_POINTS_DRY_RUN', 'SHYP_BUY_DRY_RUN')
    return any([flag(name) for name in names])


def number(name, default, low, high, *, integer=False):
    try:
        value = float(os.environ.get(name, default))
    except ValueError:
        raise TaskError(f'{name} 须填写有效数字') from None
    if not math.isfinite(value) or not low <= value <= high or (integer and not value.is_integer()):
        raise TaskError(f'{name} 超出允许范围')
    return int(value) if integer else value


def lines(name):
    return [line.strip() for line in os.environ.get(name, '').splitlines() if line.strip()]


def valid_header(value):
    return isinstance(value, str) and bool(value.strip()) and all(32 <= ord(c) <= 255 for c in value)


def public_display(value, secrets):
    if type(value) not in (str, int):
        return None
    text = ' '.join(str(value).split())
    if (not text or len(text) > 100 or any(secret and secret in text for secret in secrets)
            or re.search(r'(?<!\d)1[3-9]\d{9}(?!\d)', text)):
        return None
    return text


def json_request(url, headers, *, payload=None, timeout=15):
    body = None if payload is None else b'' if payload == b'' else json.dumps(payload).encode()
    method = 'GET' if body is None else 'POST'
    try:
        request = Request(url, data=body, headers=headers, method=method)
        with build_opener(NoRedirect()).open(request, timeout=timeout) as reply:
            if reply.status != 200:
                raise StopRun('HTTP 状态异常，停止后续请求')
            raw = reply.read(LIMIT + 1)
        if not raw or len(raw) > LIMIT:
            raise StopRun('响应空白或超大，业务结果未知')
        document = json.loads(raw)
    except HTTPError as error:
        if error.code in {401, 403, 412, 418, 429}:
            raise StopRun('服务拒绝、要求验证或限流，请在客户端核对后再运行') from None
        raise StopRun('HTTP 请求失败，业务结果未知') from None
    except (URLError, OSError, ValueError):
        raise StopRun('网络或响应解析失败，业务结果未知') from None
    if not isinstance(document, dict):
        raise StopRun('业务响应结构未知')
    signals = (document.get('code'), document.get('status'))
    messages = ' '.join(str(document.get(key) or '')[:200] for key in ('msg', 'message'))
    if (any(str(code) in {'401', '403', '412', '418', '429'} for code in signals)
            or re.search(r'captcha|verify|risk|rate.limit|too many|验证|风控|限流|频繁|登录', messages, re.I)):
        raise StopRun('服务要求登录、验证或已有风险和限流提示')
    return document


def parse_points(line, profile):
    if profile == 'media' and not line.startswith('{'):
        data = {'token': line}
    else:
        try:
            data = json.loads(line)
        except ValueError:
            raise TaskError('积分账号行须填写有效 JSON') from None
    required = ('token',) if profile == 'media' else ('token', 'device_id')
    if not isinstance(data, dict) or any(not valid_header(data.get(key)) for key in required):
        raise TaskError('缺少积分 token 或当前模式所需的配套设备信息')
    account = {key: data[key].strip() for key in required}
    if profile != 'media':
        for key, default in [('site_id', '310110'), ('user_agent', 'okhttp/4.10.0')]:
            value = data.get(key, default)
            if not valid_header(value):
                raise TaskError('积分请求头格式无效')
            account[key] = value.strip()
    return account


def parse_buy(line):
    token, _, cookie = line.partition('|')
    token, cookie = token.strip(), cookie.strip()
    if not valid_header(token) or cookie and not valid_header(cookie):
        raise TaskError('商城 Authorization 或 Cookie 格式无效')
    return {'token': token, 'cookie': cookie}


def points_account_lines(profile):
    scoped = []
    for line in lines('SHYP_POINTS_ACCOUNTS'):
        if not line.startswith('{'):
            if profile == 'media':
                scoped.append(line)
            continue
        try:
            row = json.loads(line)
        except ValueError:
            raise TaskError('规范积分账号包含错误的 JSON 行') from None
        scope = row.get('profile', 'device') if isinstance(row, dict) else None
        if not isinstance(scope, str) or scope not in POINTS_BASES:
            raise TaskError('规范积分账号的 profile 须为 device、legacy 或 media')
        if scope == profile:
            scoped.append(line)
    alias = {'legacy': 'SHYP_ACCOUNTS', 'media': 'SHYP_TOKEN'}.get(profile)
    if alias:
        scoped.extend(lines(alias))
    return scoped


def point_configuration(profile):
    raw = points_account_lines(profile)
    if profile == 'media':
        requested = ['sign', 'read', 'video']
        for action in ('favor', 'comment', 'share'):
            name = f'SHYP_ENABLE_{action.upper()}'
            enabled = os.environ.get(name, '0')
            if enabled not in {'0', '1'}:
                raise TaskError(f'{name} 须填写 0 或 1')
            if enabled == '1':
                requested.append(action)
        unfavor = False
        explicit = setting('SHYP_POINTS_LOCAL_TEXT', '', 'SHYP_COMMENT_TEXT')
        timeout = number('SHYP_POINTS_TIMEOUT', '15', 1, 60)
    else:
        default = 'read,video' if profile == 'legacy' else 'read,video,favor,comment,share'
        legacy_actions = ['SHYP_TASKS'] if profile == 'legacy' else []
        configured = setting('SHYP_POINTS_ACTIONS', default, *legacy_actions)
        requested = list(dict.fromkeys(value.strip() for value in configured.split(',') if value.strip()))
        if requested == ['query'] and profile == 'legacy':
            requested.clear()
        elif not requested or not set(requested) <= (TASKS.keys() - {'sign'}):
            raise TaskError('积分动作配置无效')
        if profile == 'device' and os.environ.get('SHYP_POINTS_ENABLE', '0') != '1':
            requested.clear()
        legacy_text = ['SHYP_LOCAL_TEXT'] if profile == 'legacy' else []
        if profile == 'legacy' and 'SHYP_POINTS_UNFAVOR' not in os.environ:
            unfavor = flag('SHYP_UNFAVOR')
        else:
            unfavor = os.environ.get('SHYP_POINTS_UNFAVOR', '0') == '1'
        explicit = setting('SHYP_POINTS_LOCAL_TEXT', '', *legacy_text)
        timeout = number('SHYP_POINTS_TIMEOUT', '30', 1, 60)
    if len(explicit) > 280 or any(ord(ch) < 32 and ch not in '\r\n\t' for ch in explicit):
        raise TaskError('自填评论最长 280 字，不得包含控制字符')
    if not raw:
        raise TaskError('必须配置规范积分账号变量或当前模式的旧别名')
    return raw, requested, unfavor, explicit, timeout


def buy_configuration(dry):
    raw = lines('SHYP_BUY_ACCOUNTS')
    if not raw:
        raise TaskError('必须配置 SHYP_BUY_ACCOUNTS')
    if not dry and os.environ.get('SHYP_BUY_ENABLE', '0') != '1':
        raise TaskError('商城兑换需要显式开启 SHYP_BUY_ENABLE')
    sku, aid = (os.environ.get(name, '') for name in ('SHYP_BUY_SKU_ID', 'SHYP_BUY_ACTIVITY_ID'))
    promotion = os.environ.get('SHYP_BUY_PROMOTION_TYPE', 'EXCHANGE')
    if not re.fullmatch(r'[0-9]+', sku) or not re.fullmatch(r'[0-9]+', aid):
        raise TaskError('商城商品和活动编号须填写数字')
    if not re.fullmatch(r'[A-Z_]{1,40}', promotion):
        raise TaskError('商城活动类型格式无效')
    quantity = number('SHYP_BUY_NUM', '1', 1, 100, integer=True)
    timeout = number('SHYP_BUY_TIMEOUT', '10', 1, 60)
    raw_target = os.environ.get('SHYP_BUY_TARGET_TIME', '10:00:00')
    now = datetime.now()
    try:
        if raw_target == 'immediate':
            target = now
        elif ' ' in raw_target:
            target = datetime.strptime(raw_target, '%Y-%m-%d %H:%M:%S')
            if target < now:
                raise TaskError('商城兑换完整执行日期已过期')
        else:
            target = datetime.combine(now.date(), datetime.strptime(raw_target, '%H:%M:%S').time())
            if target < now:
                target += timedelta(days=1)
    except ValueError:
        raise TaskError('商城兑换目标时间格式无效') from None
    return raw, {'sku_id': sku, 'activity_id': aid, 'num': quantity, 'promotion_type': promotion}, timeout, target


def wait_for(target):
    log(f'🕙 目标时间 {target:%Y-%m-%d %H:%M:%S}')
    while (remaining := (target - datetime.now()).total_seconds()) > 0:
        time.sleep(min(30, remaining))


def submit_order(account, query, timeout):
    headers = {'User-Agent': MALL_AGENT, 'Authorization': account['token'],
               'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
               'Origin': 'https://mall-mobile.shmedia.tech',
               'X-Requested-With': 'com.wdit.shrmtyp',
               'Referer': ('https://mall-mobile.shmedia.tech/real.html?shop_id=31011001&site_id=310110'
                           '&target=media&access_id=182&version=2025091601')}
    if account['cookie']:
        headers['Cookie'] = account['cookie']
    result = json_request(MALL + 'trade-service/trade/carts/buy?' + urlencode(query), headers,
                          payload=b'', timeout=timeout)
    if (result.get('success') is True and not result.get('error') and not result.get('errors')
            and ('code' not in result or str(result['code']) in {'0', '200'})):
        data = result.get('data')
        if isinstance(data, dict):
            show_identity(data, tuple(account.values()))
        log('✅ 商城接口明确确认兑换成功')
        return
    if result.get('success') is False:
        raise StopRun('商城拒绝请求，现有回执不足以确认可重试，请检查订单')
    raise StopRun('商城未明确确认订单结果，请在商城核对订单')


class PointsClient:
    def __init__(self, profile, account, timeout):
        self.profile = profile
        self.timeout = timeout
        self.site = account.get('site_id', '310110')
        self.token = account['token']
        self.secrets = (self.token, account.get('device_id'))
        self.headers = {'User-Agent': account.get('user_agent', 'okhttp/4.10.0'),
                        'Content-Type': 'application/json; charset=UTF-8',
                        'token': self.token, 'siteid': self.site}
        if profile != 'media':
            self.headers['deviceid'] = account['device_id']
            self.headers['log-header'] = 'I am the log request header.'

    def common(self, request_type='1', **fields):
        return {'orderBy': 'release_desc', 'requestType': request_type, 'siteId': self.site, **fields}

    def call(self, path, payload):
        started = time.monotonic()
        result = json_request(POINTS_BASES[self.profile] + path, self.headers,
                              payload=payload, timeout=self.timeout)
        if (type(result.get('code')) is not int or result['code'] != 0
                or result.get('success') is False or result.get('error') or result.get('errors')):
            raise StopRun('服务未明确确认动作或读取成功')
        log(f'✅ {path} 接口确认，耗时 {time.monotonic() - started:.3f} 秒')
        return result.get('data')

    def score(self):
        data = self.call('personal/score/info', self.common('2'))
        if not isinstance(data, dict) or not isinstance(data.get('jobs'), list):
            raise StopRun('积分任务列表结构无效')
        jobs = {}
        for job in data['jobs']:
            if not isinstance(job, dict) or type(job.get('id')) not in (str, int):
                raise StopRun('积分任务缺少有效的唯一编号')
            task_id = str(job['id'])
            if task_id in jobs:
                raise StopRun('积分任务编号重复')
            jobs[task_id] = job
        return data, jobs

    def articles(self, channel, page, size):
        data = self.call('news/content/list',
                         self.common(channel={'id': channel}, pageNo=page, pageSize=size))
        if not isinstance(data, dict) or not isinstance(data.get('records'), list):
            raise StopRun('内容列表结构异常')
        records = data['records']
        if any(not isinstance(item, dict) or type(item.get('id')) not in (str, int) or not item['id']
               for item in records):
            raise StopRun('内容列表含未知格式')
        return [row['id'] for row in records]

    def catalog(self, params):
        url = MALL + 'goods-service/goods/search?' + urlencode(params)
        result = json_request(url, self.headers, timeout=self.timeout)
        if ('code' in result and result['code'] != 0) or not isinstance(result.get('data'), list):
            raise TaskError('商城目录结构或回执无效')
        return result['data']


def progress(job, limit=1000):
    values = []
    for key in ('progress', 'totalProgress'):
        raw = job.get(key)
        if type(raw) not in (int, str) or not re.fullmatch(r'[0-9]{1,4}', str(raw)):
            raise StopRun('任务进度格式无效')
        values.append(int(raw))
    done, total = values
    if done > total or total > limit:
        raise StopRun('任务进度超出有效范围')
    return done, total


def show_identity(data, secrets):
    for key in ('nickname', 'nickName', 'username', 'displayName', 'publicUid'):
        label = public_display(data.get(key), secrets)
        if label is not None:
            log(f'👤 官方公开身份 {label}')
            return
    log('👤 接口未返回可展示的公开身份')


def show_score(data, jobs, client):
    for key, label in [('totalScore', '总积分'), ('todayPoint', '今日积分'),
                       ('todayIncreasePoint', '今日新增积分')]:
        if type(data.get(key)) in (int, float) and math.isfinite(data[key]):
            log(f'📊 {label} {data[key]}')
    signs = data.get('signs')
    if isinstance(signs, list):
        count = sum(isinstance(row, dict) and row.get('status') == 'signed' for row in signs)
        log(f'📅 签到记录已签 {count} 项')
    title = public_display(data.get('signTitle'), client.secrets)
    if title:
        log(f'📅 签到状态 {title}')
    for task_id, label, _ in TASKS.values():
        if task_id in jobs:
            done, total = progress(jobs[task_id], 100 if client.profile == 'legacy' else 1000)
            log(f'📊 {label}进度 {done}/{total}')


def comment_text(explicit):
    if explicit and explicit.strip():
        return explicit
    return random_text(['感谢分享，学习了。'], timeout=3.0)[0]


def write_device(client, action, job, unfavor, explicit):
    _, label, delay = TASKS[action]
    done, total = progress(job, 100 if client.profile == 'legacy' else 1000)
    remaining = total - done
    if not remaining:
        raise TaskError('任务未完成但进度已满，停止本阶段')
    channel = VIDEO_CHANNEL if action == 'video' else DEVICE_CHANNEL
    records = client.articles(channel, 1, 10 if action == 'comment' else remaining)
    if action == 'comment':
        time.sleep(random.uniform(1, 2))
        records += client.articles(channel, 2, 10)
        random.shuffle(records)
    unique = list(dict.fromkeys(str(row) for row in records))
    if len(unique) < remaining:
        raise TaskError('不同内容数量不足，未提交本动作')
    for index, content_id in enumerate(unique[:remaining], 1):
        started = time.monotonic()
        if action in {'read', 'share'}:
            client.call('common/count/usage/inc', client.common(countType='contentRead', id=content_id))
            client.call(f'points/{action}/add', client.common())
        elif action == 'video':
            client.call('multimedia/drama/get', client.common(id=content_id))
            client.call('points/video/add', client.common())
        elif action == 'favor':
            client.call('news/content/favor', {'id': content_id})
            if unfavor:
                time.sleep(random.uniform(1, 2))
                client.call('news/content/disfavor', {'id': content_id})
        elif action == 'comment':
            client.call('common/comment/add', {'displayResources': [], 'content': comment_text(explicit),
                                               'targetType': 'content', 'targetId': content_id})
        log(f'✅ {label}写入 {index}/{remaining} 接口确认，耗时 {time.monotonic() - started:.3f} 秒')
        if index < remaining:
            time.sleep(random.uniform(*delay))


def write_media(client, action, job, explicit):
    task_id, label, _ = TASKS[action]
    done, total = progress(job)
    if total - done > 30:
        raise TaskError('所需次数超出单任务 30 次上限')
    used_articles = set()
    while done < total:
        if action == 'sign':
            client.call('personal/score/sign', client.common('2'))
        elif action in {'read', 'video', 'share'}:
            client.call(f'points/{action}/add', client.common())
        else:
            rows = client.articles(random.choice(MEDIA_CHANNELS), 1, 30)
            choices = [row for row in rows if str(row) not in used_articles]
            if not choices:
                raise TaskError('缺少可处理的未重复文章')
            article = random.choice(choices)
            used_articles.add(str(article))
            if action == 'favor':
                client.call('news/content/favor', client.common('2', id=article))
            else:
                client.call('common/comment/add', client.common(
                    orderBy='create_desc', content=comment_text(explicit), displayResources=[],
                    targetType='content', targetId=article, pageNo=0, pageSize=10))
        time.sleep(15 if action == 'comment' else 5)
        _, updated = client.score()
        if task_id not in updated:
            raise StopRun('服务端未返回执行后的目标任务')
        current, goal = progress(updated[task_id])
        if current <= done or goal != total:
            raise StopRun('动作回执未能通过目标进度核验')
        done = current
        log(f'📊 {label}已核验进度 {done}/{total}')
        time.sleep(1.5)


def catalog_report(client, params, balance):
    count = 0
    for row in client.catalog(params):
        if not isinstance(row, dict) or not isinstance(row.get('promotion'), list):
            raise TaskError('商品活动格式无效')
        for promotion in row['promotion']:
            if not isinstance(promotion, dict):
                raise TaskError('商品活动格式无效')
            option = promotion.get('exchange')
            if option is None:
                continue
            if not isinstance(option, dict):
                raise TaskError('兑换条目格式无效')
            cost = score_value(option.get('exchange_point'))
            if cost <= balance:
                name = public_display(option.get('goods_name'), client.secrets) or '商品'
                log(f'🛍️ 可兑换 {name}，所需积分 {cost:g}')
                count += 1
    if not count:
        log('🛍️ 当前积分暂无可兑换商品')


def score_value(raw):
    try:
        if type(raw) not in (str, float, int):
            raise ValueError()
        value = float(raw)
        if not math.isfinite(value) or value < 0:
            raise ValueError()
    except ValueError:
        raise TaskError('积分字段格式无效') from None
    return value


def points_account(profile, account, requested, unfavor, explicit, timeout, stats):
    client = PointsClient(profile, account, timeout)
    if profile == 'media':
        identity = stage('账号资料', lambda: client.call('personal/get', {}))
        if not isinstance(identity, dict):
            raise StopRun('账号资料格式异常')
        show_identity(identity, client.secrets)
        stats['success'] += 1

    before, jobs = stage('查询积分与任务', client.score)
    if profile != 'media':
        show_identity(before, client.secrets)
    show_score(before, jobs, client)
    stats['success'] += 1
    pending = {}
    order = list(dict.fromkeys([*requested, *TASKS])) if profile == 'device' else list(TASKS)
    for action in order:
        task_id, label, _ = TASKS[action]
        if action == 'sign' and profile != 'media':
            continue
        job = jobs.get(task_id)
        if action not in requested:
            log(f'⏭️ {label}未启用，耗时 0 秒')
            stats['skipped'] += 1
            continue
        if job is None:
            log(f'❌ 服务未返回{label}任务，耗时 0 秒')
            stats['failed'] += 1
            continue
        done, total = progress(job, 100 if profile == 'legacy' else 1000)
        complete = done >= total if profile == 'media' else str(job.get('status')) == '1'
        if complete:
            log(f'☑️ {label}已完成，耗时 0 秒')
            stats['alreadyComplete'] += 1
            continue
        try:
            if profile == 'media':
                stage(label, lambda: write_media(client, action, job, explicit))
                stats['success'] += 1
            else:
                stage(label, lambda: write_device(client, action, job, unfavor, explicit))
                pending[task_id] = label
        except StopRun:
            raise
        except TaskError:
            stats['failed'] += 1
        if profile != 'media':
            time.sleep(random.uniform(5, 10))

    if profile == 'media':
        if '004' in jobs:
            log('⏭️ 跳过任务 004，耗时 0 秒')
            stats['skipped'] += 1
        known = {definition[0] for definition in TASKS.values()} | {'004'}
        unknown = len(jobs.keys() - known)
        if unknown:
            log(f'❌ 发现 {unknown} 个未知积分任务，耗时 0 秒')
            stats['failed'] += unknown
    if profile == 'media' or requested:
        after, updated = stage('刷新积分并核验进度', client.score)
        show_score(after, updated, client)
        stats['success'] += 1
        for task_id, label in pending.items():
            complete = task_id in updated and str(updated[task_id].get('status')) == '1'
            stats['success' if complete else 'failed'] += 1
            result = '✅ 最终业务确认完成' if complete else '❌ 未核验任务完成'
            log(f'{result}，{label}')
    if profile == 'media':
        balance = score_value(after.get('totalScore'))
        for label, params in CATALOGS:
            try:
                stage(label, lambda: catalog_report(client, params, balance))
                stats['success'] += 1
            except StopRun:
                raise
            except TaskError:
                stats['failed'] += 1


def notify(profile, body, dry):
    default = 'auto' if profile == 'legacy' else '1'
    if 'QINGLONG_NOTIFY' not in os.environ and 'QINGLONG_NOTIFY_SCRIPTS' in os.environ:
        default = 'auto'
    value = os.environ.get('QINGLONG_NOTIFY', default).strip().lower()
    if value in FALSE:
        return 'disabled'
    if value in {'auto', ''}:
        selection = os.environ.get('QINGLONG_NOTIFY_SCRIPTS')
        if selection is not None or profile == 'legacy':
            aliases = ('0196c3c6c89dc959', 'scripts/auto_buy.py', 'auto_buy.py',
                       'c8112572b797324b', 'scripts/shyp.py', 'shyp.py',
                       'b9c2b0f38de689f1', 'scripts/sudojia_shmedia.js', 'sudojia_shmedia.js')
            patterns = re.split(r'[,;\s]+', selection or '')
            if not any(fnmatch.fnmatchcase(alias, pattern) for pattern in patterns if pattern for alias in aliases):
                return 'not-selected'
    elif value not in TRUE:
        return 'disabled'
    if dry:
        return 'dry-run'
    env = {key: value for key, value in os.environ.items() if not key.startswith('SHYP_')}
    dirs = [Path('/ql/data/scripts'), Path('/ql/scripts')]
    if os.environ.get('QINGLONG_NOTIFY_DIR'):
        dirs.insert(0, Path(os.environ['QINGLONG_NOTIFY_DIR']))
    notifier = next((directory / name for directory in dirs for name in ('notify.py', 'sendNotify.js')
                     if (directory / name).is_file()), None)
    if notifier is not None and notifier.suffix == '.js':
        script = 'Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>process.exit(1))'
        cmd = ['node', '-e', script, str(notifier), TITLE, body]
    else:
        script = 'import sys; sys.path.insert(0,sys.argv[1]); import notify; notify.send(sys.argv[2],sys.argv[3])'
        location = str(notifier.parent) if notifier is not None else str(Path(__file__).parent)
        cmd = [sys.executable, '-c', script, location, TITLE, body]
    try:
        exit_code = subprocess.run(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   timeout=25, check=False).returncode
    except (OSError, subprocess.TimeoutExpired):
        return 'unavailable'
    return 'sent' if exit_code == 0 else 'unavailable'


def account_result(index):
    return {'account': index, 'success': 0, 'alreadyComplete': 0, 'skipped': 0, 'failed': 0}


def format_stats(stats):
    return (f'总任务 {stats["total"]}，成功 {stats["success"]}，已完成 {stats["alreadyComplete"]}，'
            f'跳过 {stats["skipped"]}，失败 {stats["failed"]}')


def planned_count(profile, selected):
    if profile == 'buy':
        return 1
    tasks = 6 if profile == 'media' else 5
    queries = 5 if profile == 'media' else 2 if selected else 1
    return tasks + queries


def main():
    start = time.monotonic()
    log(f'🚀 {TITLE}开始时间 {datetime.now():%Y-%m-%d %H:%M:%S}')
    task = os.environ.get('SHYP_TASK', 'buy').strip()
    profile = 'buy' if task == 'buy' else os.environ.get('SHYP_POINTS_MODE', 'device').strip()
    results, seen = [], set()
    raw = []
    dry, halted, config_error = False, False, False
    try:
        dry = stage('断网开关校验', dry_mode)
        if task not in {'buy', 'points'} or task == 'points' and profile not in POINTS_BASES:
            raise TaskError('SHYP_TASK 或 SHYP_POINTS_MODE 无效')
        log(f'🔧 运行模式 {profile}，' + ('断网预演' if dry else '真实运行'))
        if profile == 'buy':
            raw, query, timeout, target = stage('商城配置校验', lambda: buy_configuration(dry))
            requested = set()
            if dry:
                log('⏭️ 断网预演跳过目标时刻等待，耗时 0 秒')
            else:
                stage('等待商城目标时刻', lambda: wait_for(target))
        else:
            raw, requested, unfavor, explicit, timeout = stage(
                '积分配置校验', lambda: point_configuration(profile))
        for index, line in enumerate(raw, 1):
            account_start = time.monotonic()
            stats = account_result(index)
            log(f'👤 账号 {index}/{len(raw)}')
            try:
                if halted:
                    stats['skipped'] = planned_count(profile, requested)
                    log('⏭️ 前一账号遇到验证、限流或不明确的业务回执，停止后续请求，耗时 0 秒')
                else:
                    account = stage('账号凭据校验', lambda: (
                        parse_buy(line) if profile == 'buy' else parse_points(line, profile)))
                    identity = re.sub(r'^Bearer\s+', '', account['token'], flags=re.I) if profile == 'buy' else account['token']
                    key = (account.get('site_id'), identity)
                    if key in seen:
                        stats['skipped'] = planned_count(profile, requested)
                        log('⏭️ 规范变量与旧配置包含重复账号，耗时 0 秒')
                    else:
                        seen.add(key)
                        if dry:
                            stats['skipped'] = planned_count(profile, requested)
                            log('⏭️ DRY_RUN_OK 已核对执行计划，跳过全部业务操作，耗时 0 秒')
                        elif profile == 'buy':
                            stage('提交商城兑换', lambda: submit_order(account, query, timeout))
                            stats['success'] += 1
                        else:
                            points_account(profile, account, requested, unfavor, explicit, timeout, stats)
            except StopRun as error:
                halted = True
                stats['failed'] += 1
                log(f'🛑 账号 {index} 停止，{error}')
            except TaskError as error:
                stats['failed'] += 1
                log(f'❌ 账号 {index} 失败，{error}')
            finally:
                stats['total'] = sum(stats[key] for key in ('success', 'alreadyComplete', 'skipped', 'failed'))
                if stats['failed'] and stats['total'] < planned_count(profile, requested):
                    stats['skipped'] += planned_count(profile, requested) - stats['total']
                    stats['total'] = planned_count(profile, requested)
                stats['seconds'] = round(time.monotonic() - account_start, 3)
                results.append(stats)
                log(f'📊 账号 {index}，{format_stats(stats)}，耗时 {stats["seconds"]:.3f} 秒')
            if profile != 'buy' and not dry and not halted and index < len(raw):
                time.sleep(random.uniform(5, 10))
    except TaskError as error:
        config_error = True
        log(f'❌ 配置错误，{error}')
    except KeyboardInterrupt:
        halted = True
        log('🛑 运行中断，请核对已提交请求的真实结果')
    counts = {key: sum(row[key] for row in results)
              for key in ('total', 'success', 'alreadyComplete', 'skipped', 'failed')}
    failures = sum(row['failed'] > 0 for row in results)
    completed = sum(not row['failed'] and bool(row['success'] or row['alreadyComplete']) for row in results)
    skipped = len(results) - completed - failures
    if config_error:
        status = 'configuration-error'
    elif halted or failures:
        status = 'partial-failure' if completed else 'failure'
    else:
        status = 'dry-run' if dry else 'success'
    exit_code = int(config_error or halted or failures > 0)
    duration = round(time.monotonic() - start, 3)
    user_summary = (f'状态 {status}，账号 {len(raw)}，成功 {completed}，跳过 {skipped}，'
                    f'失败 {failures}，耗时 {duration:.3f} 秒')
    task_summary = format_stats(counts)
    log('🏁 ' + user_summary)
    log('📊 ' + task_summary)
    footer, _ = random_text(dry_run=dry or config_error or halted, timeout=3.0)
    breakdown = [f'账号 {row["account"]}，{format_stats(row)}，耗时 {row["seconds"]:.3f} 秒' for row in results]
    notification = notify(profile, '\n'.join([user_summary, task_summary, *breakdown, footer]), dry or config_error)
    finish = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    log(f'🔔 通知 {notification}，完成时间 {finish}')
    summary = {'task': task, 'profile': profile, 'mode': 'dry-run' if dry else 'live',
               'status': status, 'accounts': len(raw), 'success': completed, 'skipped': skipped,
               'failed': failures, 'tasks': counts, 'results': results, 'duration': duration,
               'notification': notification, 'finishTime': finish, 'exitCode': exit_code}
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer, flush=True)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
