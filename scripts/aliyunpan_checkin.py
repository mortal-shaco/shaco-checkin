#!/usr/bin/env python3
# name: 阿里云盘签到
# cron: 47 1 * * *
# SPDX-License-Identifier: MIT
"""本人阿里云盘的签到、奖励和容量查询。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
import fnmatch
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import random
import re
import sys
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener
import uuid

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

TITLE = '阿里云盘签到'
BASE = 'https://member.aliyundrive.com'
TOKEN = 'https://auth.aliyundrive.com/v2/account/token'
PROFILE = 'https://user.aliyundrive.com/v2/user/get'
CAPACITY = 'https://api.aliyundrive.com/v2/user/get'
SIGN = BASE + '/v1/activity/sign_in_list'
AWARD = BASE + '/v1/activity/sign_in_reward'
TASKS = BASE + '/v2/activity/sign_in_list?_rx-s=mobile'
TASK_AWARD = BASE + '/v2/activity/sign_in_task_reward?_rx-s=mobile'
DEVICE_SESSION = 'https://api.aliyundrive.com/users/v1/users/device/create_session'
PUSHPLUS_URL = 'https://www.pushplus.plus/send'
TRUE = {'1', 'true', 'yes', 'on'}
FALSE = {'0', 'false', 'no', 'off'}
ALIASES = ('ALIYUN_REFRESH_TOKEN', 'refreshToken', 'ALI_REFRESH_TOKEN')
DRY_FLAGS = ('ALIYUN_DRIVE_DRY_RUN', 'ALIYUN_DRY_RUN', 'ALIYUNDRIVE_DRY_RUN')
STEPS = ('更新访问会话', '读取账号身份', '查询存储容量', '提交每日签到', '读取签到日历', '领取签到奖励', '领取每日任务奖励')
ICONS = {'success': '✅ 成功', 'already': '☑️ 已完成', 'skipped': '⏭️ 跳过', 'failed': '❌ 失败'}


class TaskFailure(Exception):
    """A fixed reason safe for logs and notification."""


class StopAccount(TaskFailure):
    """The service stopped this account."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, status, message, headers, newurl):
        return None


def log(message):
    print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


def enabled(name, default=False):
    raw = os.getenv(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value not in TRUE | FALSE:
        raise TaskFailure(f'{name} 应设为 1 或 0')
    return value in TRUE


def configuration():
    dry_flags = [enabled(name) for name in DRY_FLAGS]
    delay_env = 'ALIYUN_MAX_DELAY_SECONDS' if 'ALIYUN_MAX_DELAY_SECONDS' in os.environ else 'MAX_RANDOM_DELAY'
    try:
        delay = int(os.getenv(delay_env, '0'))
    except ValueError:
        raise TaskFailure(f'{delay_env} 应是非负整数秒') from None
    if delay < 0:
        raise TaskFailure(f'{delay_env} 应是非负整数秒')
    target = None
    if enabled('ALIYUN_PERSIST_ROTATED_TOKENS'):
        target = Path(os.getenv('ALIYUN_TOKEN_OUTPUT_FILE', '')).expanduser()
        if not target.is_absolute() or not target.parent.is_dir() or target.is_dir():
            raise TaskFailure('令牌输出文件须是父目录已存在的绝对路径')
    return {'dry': any(dry_flags), 'drySpecified': any(name in os.environ for name in DRY_FLAGS),
            'delay': delay if enabled('RANDOM_SIGNIN', True) else 0, 'file': target,
            'device': enabled('ENABLE_DEVICE_SESSION'), 'claim': enabled('ALIYUN_CLAIM_REWARD', True),
            'all': enabled('ALIYUN_CLAIM_ALL_REWARDS'), 'task': enabled('ALIYUN_CLAIM_TASK_REWARD', True),
            'taskSpecified': 'ALIYUN_CLAIM_TASK_REWARD' in os.environ}


def accounts():
    for name in ALIASES:
        for line in os.getenv(name, '').splitlines():
            if line.strip():
                yield line.strip(), False
    for row in os.getenv('DAILY_ACCOUNTS', '').splitlines():
        task, separator, raw = row.partition('|')
        if not separator or task.strip().upper() != 'ALIYUN':
            continue
        token = raw.strip()
        if token.startswith('{'):
            try:
                value = json.loads(token)
                token = value.get('refresh_token') if isinstance(value, dict) else None
            except ValueError:
                token = None
        yield token if isinstance(token, str) else '', True


def valid_token(value):
    return isinstance(value, str) and bool(re.fullmatch(r'[^\s\x00-\x1f\x7f|&@]{1,2048}', value))


def post(url, fields, access='', headers=None):
    request_headers = {'Content-Type': 'application/json', 'Accept': 'application/json', 'User-Agent': 'Qinglong-AliyunDrive/1.0'}
    if access:
        request_headers['Authorization'] = 'Bearer ' + access
    request_headers.update(headers or {})
    query = Request(url, data=json.dumps(fields, separators=(',', ':')).encode('utf-8'), headers=request_headers, method='POST')
    try:
        with build_opener(NoRedirect()).open(query, timeout=15) as response:
            raw = response.read(2_097_153)
    except HTTPError as error:
        with error:
            if error.code in (401, 403, 412, 429):
                raise StopAccount(f'服务要求登录或限制请求（HTTP {error.code}）') from None
            raise TaskFailure(f'服务返回 HTTP {error.code}') from None
    except OSError:
        raise TaskFailure('网络请求失败或超时') from None
    if len(raw) > 2_097_152:
        raise TaskFailure('响应超过 2 MiB')
    try:
        result = json.loads(raw)
    except (ValueError, RecursionError):
        raise TaskFailure('响应无法解析为 JSON') from None
    if not isinstance(result, dict):
        raise TaskFailure('响应不是 JSON 对象')
    code = str(result.get('code', '')).strip()
    if code in {'401', '403', '412', '429', 'InvalidAccessToken', 'AccessTokenExpired', 'TooManyRequests'}:
        raise StopAccount('服务要求验证当前账号或降低频率')
    if any(isinstance(value, str) and re.search(r'人机验证|安全验证|访问过于频繁|验证码|captcha', value, re.I)
           for value in (result.get('message'), result.get('msg'))):
        raise StopAccount('请在官方客户端恢复正常登录后重试')
    return result


def require_success(row):
    if row.get('success') is not True:
        raise TaskFailure('站点未明确确认操作成功')
    return row.get('result')


def synced_tokens(path, tokens):
    descriptor, filename = tempfile.mkstemp(prefix='.' + path.name + '.', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
            os.fchmod(handle.fileno(), 0o600)
            handle.write('\n'.join(tokens) + '\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(filename, path)
    finally:
        try:
            os.unlink(filename)
        except FileNotFoundError:
            pass


def display(value, secrets, default='未提供'):
    if not isinstance(value, str) or any(secret and secret in value for secret in secrets):
        return default
    safe = re.sub(r'[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]+', ' ', value).strip()
    safe = re.sub(r'(?<![0-9])(?:\+?86[- ]?)?1[0-9]{10}(?![0-9])', '[手机号已隐藏]', safe)
    return safe[:90] or default


class Drive:
    def __init__(self, token, secrets):
        self.input = self.rotated = token
        self.secrets = secrets
        self.access = ''
        self.uid = ''
        self.sign = {}
        self.device = {}

    def authorise(self):
        reply = post(TOKEN, {'grant_type': 'refresh_token', 'refresh_token': self.input})
        if reply.get('code') or reply.get('success') is False or not valid_token(reply.get('access_token')):
            raise StopAccount('刷新会话未确认，请更新本人 refresh_token')
        self.access = reply['access_token']
        rotated = reply.get('refresh_token', self.input)
        if not valid_token(rotated):
            raise StopAccount('服务没有返回有效续期凭据')
        self.rotated = rotated
        self.secrets.update((self.access, rotated))
        uid = reply.get('user_id')
        if isinstance(uid, str) and uid:
            self.uid = uid
        name = next((display(reply.get(key), self.secrets) for key in ('nick_name', 'user_name', 'display_name')
                     if isinstance(reply.get(key), str)), '未提供')
        return 'success', f'访问会话已更新 · 账号 {name}'

    def identity(self):
        result = post(PROFILE, {}, self.access)
        if result.get('code') or result.get('success') is False:
            raise TaskFailure('用户接口没有确认身份')
        if not self.uid and isinstance(result.get('user_id'), str):
            self.uid = result['user_id']
        for name in ('nick_name', 'display_name', 'user_name'):
            value = display(result.get(name), self.secrets, '')
            if value:
                return 'success', f'官方账号 {value}'
        if self.uid:
            return 'success', '官方用户编号尾号 ' + self.uid[-4:]
        raise TaskFailure('服务未返回可核验的官方身份')

    def capacity(self):
        response = post(CAPACITY, {}, self.access)
        info = response.get('personal_space_info')
        if response.get('code') or response.get('success') is False or not isinstance(info, dict):
            raise TaskFailure('服务未返回存储容量字段')
        used, total = info.get('used_size'), info.get('total_size')
        if any(type(value) not in (int, float) or not 0 <= value < 2**63 or not math.isfinite(value) for value in (used, total)) or total == 0:
            raise TaskFailure('存储容量数值无效')
        return 'success', f'已用 {used / 1024**3:.2f} GB / {total / 1024**3:.2f} GB（{used / total:.1%}）'

    def checkin(self):
        self.sign = require_success(post(SIGN, {}, self.access))
        if not isinstance(self.sign, dict) or type(self.sign.get('signInCount')) is not int or not 0 <= self.sign['signInCount'] <= 31:
            raise TaskFailure('签到回执未返回有效的累计天数')
        status = 'already' if self.sign.get('alreadySigned') is True else 'success'
        return status, f'站点确认本月累计签到 {self.sign["signInCount"]} 天'

    def calendar_rows(self):
        values = self.sign.get('signInLogs')
        if not isinstance(values, list):
            raise TaskFailure('站点未返回签到日历')
        rows = {}
        for entry in values:
            if not isinstance(entry, dict) or type(entry.get('day')) not in (str, int):
                raise TaskFailure('签到日期格式无效')
            raw_day = str(entry['day'])
            if not re.fullmatch(r'\d{1,2}', raw_day) or not 1 <= int(raw_day) <= 31 or int(raw_day) in rows:
                raise TaskFailure('签到日期无效或重复')
            if entry.get('status') == 'normal' and type(entry.get('isReward')) is not bool:
                raise TaskFailure('已签到日期缺少明确的领奖状态')
            rows[int(raw_day)] = entry
        return rows

    def reward_name(self, data):
        if not isinstance(data, dict):
            return ''
        for field in ('name', 'description', 'notice'):
            text = display(data.get(field), self.secrets, '')
            if text:
                return text
        kind, amount = data.get('type'), data.get('rewardAmount')
        if kind in ('postpone', 'backupSpaceMb') and type(amount) is int and amount > 0:
            return f'延期卡 {amount} 张' if kind == 'postpone' else f'备份空间 {amount} MB'
        return ''

    def calendar(self):
        rows = self.calendar_rows()
        for day, record in sorted(rows.items()):
            status = '未签到或未开放' if record.get('status') != 'normal' else '已领' if record['isReward'] else '待领'
            detail = self.reward_name(record.get('reward')) or self.reward_name(record)
            log(f'📅 第 {day} 天 · {status}' + (f' · {detail}' if detail else ''))
        return 'success', f'已读取 {len(rows)} 天的签到明细'

    def prepare_device(self):
        if not self.uid:
            raise TaskFailure('启用设备会话需要站点确认的用户编号')
        try:
            from ecdsa import SigningKey, SECP256k1
        except ImportError:
            raise TaskFailure('设备会话需要依赖 ecdsa') from None
        device_id = uuid.uuid4().hex + uuid.uuid4().hex
        key = SigningKey.generate(curve=SECP256k1)
        message = ':'.join(('25dzX3vbYqktVxyX', device_id, self.uid, '0')).encode('utf-8')
        headers = {'x-device-id': device_id, 'x-signature': key.sign(message, hashfunc=hashlib.sha256).hex() + '01',
                   'x-signature-v2': hashlib.sha1(message).hexdigest(), 'x-canary': 'client=windows,app=adrive,version=v7.1.2'}
        require_success(post(DEVICE_SESSION, {'deviceName': 'Qinglong', 'modelName': 'Qinglong scheduler',
                        'pubKey': key.get_verifying_key().to_string('uncompressed').hex()}, self.access, headers))
        self.device = headers

    def rewards(self, complete_month, device):
        days = self.sign['signInCount']
        rows = self.calendar_rows()
        if days == 0:
            return 'skipped', '当前没有完成签到的日期'
        signed = {day: row for day, row in rows.items() if row.get('status') == 'normal'}
        if complete_month:
            pending = [day for day, row in sorted(signed.items()) if row['isReward'] is False]
        elif days not in signed:
            raise TaskFailure('日历未确认当日签到，略过领奖请求')
        else:
            pending = [] if signed[days]['isReward'] else [days]
        if not pending:
            return 'already', '当前无待领签到奖励'
        if device:
            self.prepare_device()
        succeeded = 0
        for index, day in enumerate(pending, 1):
            begin = time.monotonic()
            try:
                value = require_success(post(AWARD, {'signInDay': day}, self.access, self.device))
            except StopAccount:
                raise
            except TaskFailure as failure:
                log(f'❌ 签到奖励 {index}/{len(pending)} · 第 {day} 天 · {failure} · 耗时 {time.monotonic() - begin:.2f} 秒')
            else:
                succeeded += 1
                name = self.reward_name(value) or self.reward_name(signed[day].get('reward'))
                log(f'✅ 签到奖励 {index}/{len(pending)} · 第 {day} 天 · {name or "已确认"} · 耗时 {time.monotonic() - begin:.2f} 秒')
        return ('success' if succeeded == len(pending) else 'failed'), f'签到奖励 {succeeded}/{len(pending)} 已确认'

    def task_rewards(self):
        day = self.sign['signInCount']
        if not day:
            return 'skipped', '当前未达到当日任务领奖条件'
        details = require_success(post(TASKS, {'isReward': False}, self.access, self.device))
        rows = details.get('signInInfos') if isinstance(details, dict) else None
        if not isinstance(rows, list):
            raise TaskFailure('服务未返回任务奖励日历')
        current = next((row for row in rows if isinstance(row, dict) and str(row.get('day')) == str(day)), None)
        if current is None:
            return 'skipped', '当日没有任务奖励记录'
        rewards = current.get('rewards')
        if not isinstance(rewards, list):
            raise TaskFailure('服务未返回当日任务奖励列表')
        eligible = False
        for item in rewards:
            if not isinstance(item, dict) or item.get('type') not in {'dailyTask', 'dailySignIn'}:
                raise TaskFailure('服务返回无法核验的奖励类型')
            if item['type'] == 'dailyTask':
                if item.get('status') not in {'finished', 'unfinished', 'end'}:
                    raise TaskFailure('服务返回无法核验的任务状态')
                eligible |= item['status'] == 'finished'
        if not eligible:
            return 'skipped', '没有已完成且可领的每日任务奖励'
        result = require_success(post(TASK_AWARD, {'signInDay': day}, self.access, self.device))
        return 'success', '当日任务奖励已确认 · ' + (self.reward_name(result) or '名称未提供')


def execute_account(index, total, token, legacy, options, live_uids, seen_tokens, secrets):
    begin = time.monotonic()
    preview = options['dry'] or (legacy and not options['drySpecified'] and os.getenv('DAILY_DRY_RUN') == '1')
    log(f'════ 账号 {index}/{total} 开始 · {"断网预演" if preview else "正式执行"} · 凭据已隐藏 ════')
    stages = []
    stopped = False
    client = Drive(token, secrets)
    summary = {'index': index, 'status': 'failed', 'preview': preview, 'stages': stages}

    def stage(title, action=None, reason='前置阶段未通过'):
        nonlocal stopped
        started = time.monotonic()
        log(f'🔄 阶段 {len(stages) + 1} · {title}')
        if stopped:
            action = None
            reason = '服务保护已触发'
        state, detail = 'skipped', reason
        if action is not None:
            try:
                state, detail = action()
            except TaskFailure as failure:
                stopped = isinstance(failure, StopAccount)
                state, detail = 'failed', str(failure)
        elapsed = round(time.monotonic() - started, 3)
        stages.append(dict(name=title, status=state, message=detail, elapsedSeconds=elapsed))
        log(f'{ICONS[state]} · {title} · {detail} · 耗时 {elapsed:.3f} 秒')
        return state

    if not valid_token(token):
        def invalid():
            raise TaskFailure('refresh_token 格式无效')
        stage('核验账号参数', invalid)
        reason = '账号参数无效'
    elif token in seen_tokens:
        stage('核验账号参数', reason='相同凭据已列出')
        summary['status'] = 'skipped'
        reason = '相同凭据已列出'
    else:
        seen_tokens.add(token)
        stage('核验账号参数', lambda: ('success', '凭据格式通过'))
        reason = '断网预演未发送请求' if preview else ''
        if preview:
            summary['status'] = 'dry_run'
    if reason:
        for label in STEPS:
            stage(label, reason=reason)
    else:
        authorise = stage(STEPS[0], client.authorise) == 'success'
        stage(STEPS[1], client.identity if authorise and (not legacy or not client.uid) else None,
              '旧组合账号已由官方令牌确认身份' if authorise and legacy else '会话未确认')
        duplicate = bool(client.uid and client.uid in live_uids)
        if duplicate:
            for label in STEPS[2:]:
                stage(label, reason='同一官方账号已处理')
            summary['status'] = 'skipped'
        else:
            if client.uid:
                live_uids.add(client.uid)
            stage(STEPS[2], client.capacity if authorise and not legacy else None,
                  '旧组合计划无需查询容量' if legacy else '会话未确认')
            signed = stage(STEPS[3], client.checkin if authorise else None, '会话未确认') in {'success', 'already'}
            calendar = stage(STEPS[4], client.calendar if signed else None) == 'success'
            stage(STEPS[5], (lambda: client.rewards(options['all'], options['device'])) if calendar and options['claim'] else None,
                  '未启用签到领奖' if not options['claim'] else '签到日历未确认')
            claim_tasks = options['task'] and (not legacy or options['taskSpecified'])
            stage(STEPS[6], client.task_rewards if signed and claim_tasks else None,
                  '未启用每日任务领奖' if not claim_tasks else '签到未确认')
            if signed and not any(row['status'] == 'failed' for row in stages):
                summary['status'] = 'already' if stages[4]['status'] == 'already' else 'success'
    summary['elapsedSeconds'] = round(time.monotonic() - begin, 3)
    totals = {key: sum(step['status'] == key for step in stages) for key in ICONS}
    summary['taskStatistics'] = totals
    for line in counters(totals):
        log(line)
    result_text = '预演通过' if summary['status'] == 'dry_run' else ICONS[summary['status']]
    log(f'════ 账号 {index} 结束 · {result_text} · 耗时 {summary["elapsedSeconds"]:.3f} 秒 ════')
    log(f'📊 账号进度 {index}/{total} ({100 * index / total:.1f}%)')
    return summary, client.rotated


def counters(stats):
    return [f'📋 总数 {sum(stats.values())}', *(f'{tag} {stats[key]}' for key, tag in ICONS.items())]


def load_notify_sender():
    try:
        from notify import send
    except Exception:
        pass
    else:
        if callable(send):
            return send
    custom = os.getenv('QINGLONG_NOTIFY_DIR')
    paths = [Path(custom)/'notify.py'] if custom else []
    paths.extend([Path('/ql/data/scripts/notify.py'), Path('/ql/scripts/notify.py')])
    for path in paths:
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location('qinglong_notify', path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, 'send', None)
        except Exception:
            continue
        if callable(sender):
            return sender


def post_json(url, payload, operation):
    return 200, post(url, payload)


def notify_summary(body, dry_run):
    mode = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    if mode not in TRUE | {'auto', ''}:
        return '通知关闭'
    aliases = ('9c6fa7a75879fa8b', 'aliyunpan_checkin.py', 'scripts/aliyunpan_checkin.py',
               '356ce64d45cd5e6e', 'polymerization.js', 'scripts/polymerization.js')
    selectors = os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    if selectors is not None and not any(fnmatch.fnmatchcase(name, glob) for name in aliases
                                         for glob in re.split(r'[,;\s]+', selectors) if glob):
        return '未选中通知'
    if dry_run:
        return '断网预演未发送'
    choices = []
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        send = load_notify_sender()
        if send is not None:
            try:
                send(TITLE, body)
            except Exception:
                choices.append('青龙通知发送失败')
            else:
                choices.append('青龙通知已发送')
    push_token = os.getenv('ALIYUN_PUSH_PLUS', '').strip()
    if push_token:
        try:
            status, reply = post_json(PUSHPLUS_URL, {'token': push_token, 'title': TITLE, 'content': body, 'template': 'txt'},
                                      'PushPlus notification')
            choices.append('PushPlus 已推送' if status == 200 and reply.get('code') == 200 else 'PushPlus 未确认')
        except TaskFailure:
            choices.append('PushPlus 发送失败')
    return ' · '.join(choices) if choices else '通知模块不可用或发送失败'


def main():
    begin = time.monotonic()
    started = datetime.now().astimezone().isoformat(timespec='seconds')
    configured = list(accounts())
    result_rows = []
    next_tokens = []
    error = ''
    preview = False
    persist_failed = False
    try:
        options = configuration()
        if not configured:
            raise TaskFailure('请配置本人 ALIYUN_REFRESH_TOKEN，每行一个账号')
    except TaskFailure as failure:
        error = str(failure)
    if not error:
        legacy_dry = not options['drySpecified'] and os.getenv('DAILY_DRY_RUN') == '1'
        preview = options['dry'] or (legacy_dry and all(legacy for _, legacy in configured))
        mode = '断网预演' if preview else '混合（按账号）' if legacy_dry and any(legacy for _, legacy in configured) else '正式执行'
        log(f'☁️ {TITLE} · 开始时间 {started} · 运行模式 {mode} · 账号数量 {len(configured)}')
        if options['delay'] and not preview:
            seconds = random.SystemRandom().randint(0, options['delay'])
            log(f'⏳ 启动延迟 {seconds} 秒')
            time.sleep(seconds)
        seen_uids, seen_tokens = set(), set()
        secrets = {token for token, _ in configured if token}
        for index, (token, legacy) in enumerate(configured, 1):
            row, rotated = execute_account(index, len(configured), token, legacy, options, seen_uids, seen_tokens, secrets)
            result_rows.append(row)
            next_tokens.append(rotated)
        changes = sum(before != after for (before, _), after in zip(configured, next_tokens))
        if changes and options['file'] and not preview:
            collected = {}
            for (original, _), token in zip(configured, next_tokens):
                if valid_token(original):
                    collected.setdefault(original, token)
            try:
                synced_tokens(options['file'], list(collected.values()))
            except OSError:
                persist_failed = True
                log('❌ 私有凭据文件未能写入')
            else:
                log('✅ 已轮换的令牌写入私有凭据文件')
        elif changes:
            log('ℹ️ 令牌已轮换，需要时通过正常登录更新配置')
    else:
        log(f'☁️ {TITLE} · 开始时间 {started} · 运行模式 配置核验 · 账号数量 {len(configured)}')
        log(f'❌ 配置错误 · {error}')
        changes = 0
    by_account = {key: sum((row['status'] == key) or (key == 'skipped' and row['status'] == 'dry_run')
                           for row in result_rows) for key in ICONS}
    success = by_account['success'] + by_account['already']
    fail = by_account['failed']
    exit_code = 2 if error else int(fail > 0 or persist_failed)
    status = ('configuration_error' if error else ('partial_failure' if success else 'failure') if exit_code else
              'dry_run' if preview else 'success')
    if preview and not exit_code:
        print(f'DRY-RUN SUCCESS: all {len(result_rows)} account(s) simulated')
    totals = {key: sum(row['taskStatistics'][key] for row in result_rows) for key in ICONS}
    lines = ['📊 账号统计', *counters(by_account), '📊 任务统计', *counters(totals)]
    if error:
        lines.append('❌ ' + error)
    for row in result_rows:
        lines.append(f'账号 {row["index"]} · 耗时 {row["elapsedSeconds"]:.3f} 秒')
        lines.extend(f'  {ICONS[step["status"]]} · {step["name"]} · {step["message"]}' for step in row['stages'])
    if persist_failed:
        lines.append('❌ 私有凭据文件未能写入')
    footer, _ = random_text(dry_run=bool(error or preview), timeout=3)
    delivery = notify_summary('\n'.join([*lines, footer]), dry_run=bool(error or preview))
    finished = datetime.now().astimezone().isoformat(timespec='seconds')
    elapsed = round(time.monotonic() - begin, 3)
    for line in lines:
        log(line)
    log(f'🏁 完成时间 {finished} · 总耗时 {elapsed:.3f} 秒 · 最终状态 {status} · {delivery}')
    output = {'status': status, 'status_label': '配置失败' if error else '失败' if exit_code else '预演通过' if preview else '全部成功',
              'accounts_total': len(configured), 'accounts_success': success, 'accounts_failed': fail,
              'task_stats': totals, 'tokens_rotated': changes, 'persistence_failed': persist_failed, 'notification': delivery,
              'startTime': started, 'finishedAt': finished, 'elapsed_seconds': elapsed, 'elapsedSeconds': elapsed, 'exitCode': exit_code,
              'accountStatistics': by_account, 'accountResults': result_rows, 'dryRun': preview}
    output['tasks'] = {'total': sum(totals.values()), 'success': totals['success'], 'alreadyComplete': totals['already'],
                       'skipped': totals['skipped'], 'failed': totals['failed']}
    legacy_summary = {'event': status.replace('_', '-'), 'total': len(configured),
                      'succeeded': sum(row['status'] == 'dry_run' for row in result_rows) if preview else success,
                      'failed': fail, 'rotated': changes}
    print('ALIYUN_DRIVE_SUMMARY=' + json.dumps(legacy_summary, ensure_ascii=False, separators=(',', ':')))
    print('TASK_SUMMARY=' + json.dumps(output, ensure_ascii=False, separators=(',', ':')))
    print(footer)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
