#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: OfficeAce 果办每日奖励
# cron: 57 0 * * *
# License: MIT
# 原始来源: L0NE-6/OfficeAce-Daily, officeace_daily.py
# 参考: officeace_get_token.py（仅采纳凭据获取说明，不读取桌面配置）
# 参考: tests/test_officeace_readback.py（独立回读的结果判定）
# qinglong-notification-tasks: 参数检查,只读查询积分,每日签到和新人礼领取
"""OfficeAce（华为云果办 / OfficeClaw）每日签到维护版。

每日领取当天奖励和一次性新人礼；--query 只查询，--only N 选择账号。
OFFICEACE_TOKENS 每个非空行一个账号：AK|SK|security_token|project_id|base_url，
兼容 备注|AK|SK|security_token|project_id|base_url。不支持 & 分隔账号。
也接受单账号 OFFICEACE_AK/SK/STS/PROJECT_ID/BASE_URL。
在已登录的果办客户端或控制台中，从同一账号获授权的临时凭据签发结果
取得 AK、SK 和 security_token，核对控制面请求的 X-Project-ID 和 HTTPS 网关地址。
临时凭据上游说明约两小时有效，请运行前刷新。
桌面 models.json 中的 Basic 网关 key/secret 仅用于转发，不能用于签到。
默认领取奖励；不发帖、不消费积分、不更改账号配置。
OFFICEACE_DRY_RUN=1 完全离线，只验证配置、签名和任务计划。
OFFICEACE_RETRIES 默认 2（首次之外的重试次数，最大 5）。
QINGLONG_NOTIFY 默认 auto，仅在自动模式读取 QINGLONG_NOTIFY_SCRIPTS。
NO_NOTIFY=1 或 QINGLONG_NOTIFY=0 优先关闭通知。
支持 QYWX_TOKEN/WECHAT_WEBHOOK、PLUSPLUS_TOKEN 的可选兼容推送。
Python 3.8+，业务 HTTP 与签名仅用标准库，通知组件可选。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import argparse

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
import asyncio
import builtins
from contextlib import redirect_stderr, redirect_stdout
from fnmatch import fnmatchcase
import hashlib
import hmac as _hmaclib
import importlib
import importlib.util
import inspect
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

TIMEOUT = 20
MAX_RESPONSE = 1048576
TITLE = 'OfficeAce 果办每日奖励'
SCRIPT_SELECTORS = ('61204ec3f68839fd', 'scripts/officeace_daily.py', 'officeace_daily.py', 'officeace_daily')
CONFIG, QUERY, AWARD = TASKS = ('参数检查', '只读查询积分', '每日签到和新人礼领取')
STATUS_ICONS = {'success': '✅', 'already_complete': '☑️', 'skipped': '⏭️', 'failed': '❌'}
ON_VALUES = ('1', 'true', 'yes', 'on')
OFF_VALUES = ('0', 'false', 'no', 'off')


def log(message):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), message)
    try:
        print(line, flush=True)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding or 'utf-8'
        print(line.encode(encoding, 'backslashreplace').decode(encoding), flush=True)


class TaskError(Exception):
    pass


class ServiceStop(TaskError):
    pass


class SafeArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse 的默认错误包含原始输入，未知参数可能误带凭据。
        raise TaskError('命令行参数错误；支持 --query 与 --only 正整数')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ServiceStop("拒绝重定向，停止当前账号")


def enabled(name):
    return os.getenv(name, '').strip().lower() in ON_VALUES


SDK_ALGORITHM = "SDK-HMAC-SHA256"
V11_ALGORITHM = "V11-HMAC-SHA256"
SCOPE_SERVICE = "apic"
EMPTY_BODY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
DEFAULT_REGION = "cn-southwest-2"

_UNRESERVED = set(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.~")


def _encode_component(data):
    out = []
    for b in data:
        if b in _UNRESERVED:
            out.append(chr(b))
        else:
            out.append("%%%02X" % b)
    return "".join(out)


def _unhex(a, b):
    digits = "0123456789abcdef"
    la = digits.find(chr(a).lower())
    lb = digits.find(chr(b).lower())
    if la < 0 or lb < 0:
        return None
    return (la << 4) | lb


def _decode_component(text):
    raw = text.encode("utf-8")
    out = bytearray()
    i = 0
    n = len(raw)
    while i < n:
        if raw[i] == 0x25 and i + 2 < n:
            hi = _unhex(raw[i + 1], raw[i + 2])
            if hi is not None:
                out.append(hi)
                i += 3
                continue
        out.append(raw[i])
        i += 1
    return bytes(out)


def _decode_form(text):
    return _decode_component(text.replace("+", " ")).decode("utf-8", "replace")


def _canonical_uri(path):
    path = path or "/"
    escaped = "/".join(_encode_component(_decode_component(seg)) for seg in path.split("/"))
    return escaped if escaped.endswith("/") else escaped + "/"


def _canonical_query(raw_query):
    if not raw_query:
        return ""
    pairs = []
    for part in raw_query.split("&"):
        if not part:
            continue
        if "=" in part:
            key, value = part.split("=", 1)
        else:
            key, value = part, ""
        pairs.append((_decode_form(key), _decode_form(value)))
    pairs.sort(key=lambda kv: (kv[0], kv[1]))
    return "&".join("%s=%s" % (_encode_component(k.encode()), _encode_component(v.encode()))
                    for k, v in pairs)


def _split_path_query(url):
    if "://" not in url:
        raise ValueError("地址缺少协议")
    rest = url.split("://", 1)[1]
    rest = rest.split("#", 1)[0]
    path_query = rest[rest.index("/"):] if "/" in rest else "/"
    if "?" in path_query:
        path, query = path_query.split("?", 1)
    else:
        path, query = path_query, ""
    return path, query


def _authority_of(url):
    rest = url.split("://", 1)[1]
    cut = len(rest)
    for ch in ("/", "?", "#"):
        idx = rest.find(ch)
        if idx >= 0:
            cut = min(cut, idx)
    return rest[:cut].rsplit("@", 1)[-1]


def _sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def _hmac_raw(key, message):
    return _hmaclib.new(key, message.encode("utf-8"), hashlib.sha256).digest()


def _hmac_hex(key, message):
    return _hmaclib.new(key, message.encode("utf-8"), hashlib.sha256).hexdigest()


class Credential:
    def __init__(self, access_key_id, secret_access_key, security_token="", project_id=""):
        self.access_key_id = access_key_id
        self.secret_access_key = secret_access_key
        self.security_token = security_token
        self.project_id = project_id


def sign(credential, method, url, headers=None, body=b"", algorithm=V11_ALGORITHM,
         region=DEFAULT_REGION, date_override=None):
    if not credential.access_key_id or not credential.secret_access_key:
        raise ValueError("凭据不完整：access key 与 secret key 都得有")
    path, raw_query = _split_path_query(url)

    items = []

    def set_header(name, value):
        low = name.lower()
        for idx, (existing, _) in enumerate(items):
            if existing.lower() == low:
                items[idx] = (name, value)
                return
        items.append((name, value))

    def has_header(name):
        return any(existing.lower() == name.lower() for existing, _ in items)

    for name, value in (headers or {}).items():
        set_header(name, value)
    if credential.security_token:
        set_header("X-Security-Token", credential.security_token)
    if credential.project_id:
        set_header("X-Project-ID", credential.project_id)
    if date_override:
        set_header("X-Sdk-Date", date_override)
    elif not has_header("X-Sdk-Date"):
        import time
        set_header("X-Sdk-Date", time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()))
    if not has_header("Host"):
        set_header("Host", _authority_of(url))

    date = ""
    for name, value in items:
        if name.lower() == "x-sdk-date":
            date = value
            break

    canonical = sorted((name.lower(), " ".join(value.split())) for name, value in items)
    canonical_headers = "".join("%s:%s\n" % (name, value) for name, value in canonical)
    signed_headers = ";".join(name for name, _ in canonical)

    payload_hash = EMPTY_BODY_SHA256 if not body else _sha256_hex(body)
    canonical_request = "\n".join([method.upper(), _canonical_uri(path), _canonical_query(raw_query),
                                   canonical_headers, signed_headers, payload_hash])

    if algorithm == SDK_ALGORITHM:
        string_to_sign = "\n".join([SDK_ALGORITHM, date, _sha256_hex(canonical_request.encode())])
        signature = _hmac_hex(credential.secret_access_key.encode(), string_to_sign)
        authorization = ("%s Access=%s, SignedHeaders=%s, Signature=%s"
                         % (SDK_ALGORITHM, credential.access_key_id, signed_headers, signature))
    else:
        scope = "%s/%s/%s" % (date[:8], region, SCOPE_SERVICE)
        string_to_sign = "\n".join([V11_ALGORITHM, date, scope, _sha256_hex(canonical_request.encode())])
        step1 = _hmac_raw(credential.access_key_id.encode(), credential.secret_access_key)
        seed = scope.encode() + b"\x01"
        derived = _hmac_raw(step1, seed.decode("latin-1"))[:32]
        signing_key_hex = "".join("%02x" % b for b in derived)
        signature = _hmac_hex(signing_key_hex.encode(), string_to_sign)
        authorization = ("%s Credential=%s/%s, SignedHeaders=%s, Signature=%s"
                         % (V11_ALGORITHM, credential.access_key_id, scope, signed_headers, signature))

    set_header("Authorization", authorization)
    return dict(items), {"canonical_request": canonical_request, "string_to_sign": string_to_sign,
                         "signed_headers": signed_headers, "signature": signature}

def gateway_base(value):
    if any(c.isspace() or not c.isprintable() or c in '\\|?#' for c in value):
        raise TaskError('网关地址含非法字符')
    try:
        parsed = urllib.parse.urlsplit(value)
    except ValueError:
        raise TaskError('网关地址格式错误') from None
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None or
            parsed.password is not None or
            parsed.path.rstrip('/') not in ('', '/v2')):
        raise TaskError('网关地址必须为无认证信息的 HTTPS 根地址或 /v2 地址')
    try:
        parsed.port
    except ValueError:
        raise TaskError('网关端口格式错误')
    return 'https://' + parsed.netloc


def parse_line(line):
    if line.count('|') == 5:
        _, line = line.split('|', 1)  # 可选备注，仅移除首字段
    parts = line.split('|', 4)
    if len(parts) != 5 or not all(p.strip() for p in parts):
        raise TaskError('账号格式错误：需要 AK|SK|STS|项目 ID|网关地址 五个非空字段')
    ak, sk, sts, project, base = (p.strip() for p in parts)
    if any(not p.isprintable() for p in (ak, sk, sts, project)):
        raise TaskError('凭据字段含非法控制字符')
    return Credential(ak, sk, sts, project), gateway_base(base)


def account_lines():
    raw = os.getenv('OFFICEACE_TOKENS', '').strip()
    if raw:
        return [s.strip() for s in raw.splitlines() if s.strip() and not s.strip().startswith('#')]
    keys = ['OFFICEACE_AK', 'OFFICEACE_SK', 'OFFICEACE_STS', 'OFFICEACE_PROJECT_ID', 'OFFICEACE_BASE_URL']
    fields = [os.getenv(k, '').strip() for k in keys]
    return ['|'.join(fields)] if any(fields) else []


def request_json(url, method='GET', body=None, headers=None):
    if enabled('OFFICEACE_DRY_RUN'):
        raise TaskError('预演禁止网络调用')
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=TIMEOUT) as response:
            if response.status != 200:
                raise TaskError('HTTP 状态异常')
            raw = response.read(MAX_RESPONSE + 1)
    except urllib.error.HTTPError as exc:
        if exc.code in (301,302,303,307,308,401,403,412,429):
            raise ServiceStop(f'官方要求重新登录、核验或降低频率（HTTP {exc.code}）') from None
        raise TaskError('HTTP 请求失败，状态 %d' % exc.code) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise TaskError('网络连接失败或超时') from None
    if len(raw) > MAX_RESPONSE:
        raise TaskError('响应超过大小限制')
    try:
        return json.loads(raw)
    except (ValueError, UnicodeError):
        raise TaskError('响应不是有效 JSON') from None


def validate_subscription(data):
    if not isinstance(data, dict):
        raise TaskError('订阅响应格式不匹配')
    if any(str(data.get(field)) in ('401','403','412','429') for field in ('code','status_code','error_code')) or any(
            isinstance(data.get(field),str) and re.search(r'验证码|风控|安全验证|操作频繁|captcha', data[field], re.I)
            for field in ('message','msg','error')):
        raise ServiceStop('官方要求重新登录、核验或降低频率')
    # 只接受已知成功码；HTTP 200 不能替代业务成功检查。
    for key in ('code', 'status_code'):
        if key in data and (isinstance(data[key], bool) or str(data[key]) not in ('0', '200')):
            raise TaskError('接口返回业务失败或未知业务码')
    if ('success' in data and data['success'] is not True) or data.get('error') or data.get('error_code'):
        raise TaskError('接口返回业务失败')
    items = data.get('bonus_skus')
    if not isinstance(items, list):
        raise TaskError('响应缺少奖励列表，不能确认成功')
    for item in items:
        if not isinstance(item, dict) or not any(isinstance(item.get(k), str) and item[k].strip()
                for k in ('activity_id', 'cbc_resource_id', 'activity_name')):
            raise TaskError('奖励条目缺少标识')
        for key in ('points', 'current_value'):
            value = item.get(key)
            try:
                valid = not isinstance(value, bool) and math.isfinite(float(value)) and float(value) >= 0
            except (TypeError, ValueError, OverflowError):
                valid = False
            if not valid:
                raise TaskError('奖励条目积分字段无效')
    return data


def control_request(credential, base, claim=False):
    path = '/v1/subscription/bonus/claim' if claim else '/v1/subscription'
    method = 'POST' if claim else 'GET'
    payload = b'{}' if claim else b''
    headers = {'x-subscription-type': 'v2'}
    if claim:
        headers['Content-Type'] = 'application/json'
    url = base + path
    headers, _ = sign(credential, method, url, headers, payload)
    return url, method, payload if claim else None, headers


def control(credential, base, claim=False):
    return validate_subscription(request_json(*control_request(credential, base, claim)))


def total(data, field):
    return math.fsum(float(x[field]) for x in data['bonus_skus'])


def activity_balances(data):
    balances = {}
    for item in data['bonus_skus']:
        key = next(item[k].strip() for k in ('activity_id', 'cbc_resource_id', 'activity_name')
                   if isinstance(item.get(k), str) and item[k].strip())
        balances.setdefault(key, []).append(float(item['current_value']))
    return {key: math.fsum(values) for key, values in balances.items()}


def claimed_delta(previous, current):
    gained = math.fsum(max(0, value - previous.get(key, 0)) for key, value in current.items())
    decreased = any(current.get(key, 0) < value for key, value in previous.items())
    return gained, decreased


def show_identity(data, credential, base):
    # 仅显示官方非敏感身份字段；不显示备注、手机号、设备和原始响应。
    sensitive = (credential.access_key_id, credential.secret_access_key,
                 credential.security_token, credential.project_id, base)
    for key in ('nickname', 'username', 'display_name', 'public_uid', 'displayName', 'publicUid'):
        value = data.get(key)
        if isinstance(value, (str, int)) and not isinstance(value, bool):
            text = str(value)
            if not text.strip() or any(secret in text for secret in sensitive):
                continue
            if re.search(r'(?<!\d)1[3-9]\d{9}(?!\d)', text):
                continue
            log('官方账号身份：' + (text if text.isprintable() else json.dumps(text, ensure_ascii=True)))


def notification_enabled():
    mode = os.getenv('QINGLONG_NOTIFY', 'auto').strip().lower()
    if enabled('NO_NOTIFY') or mode in OFF_VALUES:
        return False
    if mode in ON_VALUES:
        return True
    if mode not in ('', 'auto'):
        return False
    selection = os.getenv('QINGLONG_NOTIFY_SCRIPTS')
    if selection is None:
        return True  # 发布脚本沿用打包时的默认范围
    selectors = re.split(r'[,;\s]+', selection.strip().lower())
    return any(fnmatchcase(identity, selector)
               for selector in selectors for identity in SCRIPT_SELECTORS)


def notification_sender():
    api = globals().get('QLAPI', getattr(builtins, 'QLAPI', None))
    if api is None:
        try:
            api = importlib.import_module('QLAPI')
        except (Exception, SystemExit):
            api = None
    sender = api.get('systemNotify') if isinstance(api, dict) else getattr(api, 'systemNotify', None)
    if callable(sender):
        return sender

    try:
        sender = getattr(importlib.import_module('notify'), 'send', None)
        if callable(sender):
            return sender
    except (Exception, SystemExit):
        pass
    roots = [os.getenv('QINGLONG_NOTIFY_DIR', ''), '/ql/data/scripts', '/ql/scripts']
    for root in filter(None, roots):
        path = Path(root) / 'notify.py'
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location('qinglong_notify', str(path))
            notify = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(notify)
            sender = getattr(notify, 'send', None)
            if callable(sender):
                return sender
        except (Exception, SystemExit):
            continue
    return None


async def wait_for_notification(result):
    return await asyncio.wait_for(result, timeout=TIMEOUT)


def counts_text(counts):
    return '成功 {success}，已完成 {already_complete}，跳过 {skipped}，失败 {failed}'.format(**counts)


def notification_body(summary):
    lines = ['账号总数 %d，成功 %d，跳过 %d，失败 %d，状态 %s' % (
        summary['accounts'], summary['success'], summary['skippedAccounts'],
        summary['failed'], summary['status'])]
    for task, counts in summary['task_details'].items():
        lines.append('%s：%s' % (task, counts_text(counts)))
    if 'configurationError' in summary:
        lines.append('配置错误：' + summary['configurationError'])
    for account in summary['account_details']:
        details = [outcome['detail'] for outcome in account['tasks'].values()
                   if outcome['state'] != 'skipped']
        lines.append('账号 %d：%s' % (account['index'], '；'.join(details)))
    return '\n'.join(lines)


def notify_summary(summary, dry, footer):
    details = notification_body(summary)
    body = details + '\n' + footer
    if dry:
        log('通知预演：脱敏总结已生成，预演不调用通知组件')
        return '离线预演'
    if summary['status'] == 'help' or not notification_enabled():
        return '已关闭'

    delivered = False
    try:
        # 面板组件的输出可能包含原始响应，统一由本脚本记录脱敏投递结果。
        with open(os.devnull, 'w') as sink, redirect_stdout(sink), redirect_stderr(sink):
            sender = notification_sender()
            if sender is not None:
                result = sender(TITLE, body)
                if inspect.isawaitable(result):
                    result = asyncio.run(wait_for_notification(result))
                delivered = result is not False
        if sender is not None and not delivered:
            log('⚠️ 青龙通知失败，保留业务退出码')
    except (Exception, SystemExit):
        log('⚠️ 青龙通知失败，保留业务退出码')

    wechat_key = os.getenv('QYWX_TOKEN', '').strip() or os.getenv('WECHAT_WEBHOOK', '').strip()
    pushplus_token = os.getenv('PLUSPLUS_TOKEN', '').strip()
    for channel, key in (('企业微信', wechat_key), ('PushPlus', pushplus_token)):
        if not key:
            continue
        try:
            if channel == '企业微信':
                key = key.split('key=', 1)[-1]
                url = 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=' + urllib.parse.quote(key, safe='')
                raw = body.encode('utf-8')
                if len(raw) <= 1800:
                    text = body
                else:
                    notice = '\n其余明细见日志\n' + footer
                    remaining = 1800 - len(notice.encode('utf-8'))
                    text = details.encode('utf-8')[:remaining].decode('utf-8','ignore') + notice
                payload = {'msgtype': 'text', 'text': {'content': TITLE + '\n' + text}}
                response_code, success_code = 'errcode', '0'
            else:
                url = 'https://www.pushplus.plus/send'
                payload = {'token': key, 'title': TITLE, 'content': body, 'template': 'txt'}
                response_code, success_code = 'code', '200'
            response = request_json(url, 'POST', json.dumps(payload).encode(), {'Content-Type': 'application/json'})
            if not isinstance(response, dict) or str(response.get(response_code)) != success_code:
                raise TaskError('推送业务失败')
            delivered = True
        except Exception:
            log('⚠️ %s 兼容推送失败，保留业务退出码' % channel)
    if not delivered:
        log('⚠️ 通知组件不可用或投递失败，保留业务退出码')
    return '已调用' if delivered else '不可用或失败'


def task_outcome(state, detail, **results):
    return {'state': state, 'detail': detail, **results}


def error_text(error):
    return str(error) if isinstance(error, TaskError) else '执行异常（已隐藏详细信息）'


def claim_with_retries(credential, base, retries):
    for attempt in range(retries + 1):
        try:
            return control(credential, base, claim=True)
        except ServiceStop:
            raise
        except TaskError:
            if attempt == retries:
                raise
            log('⚠️ 幂等奖励请求未确认，重试 %d/%d' % (attempt + 1, retries))
            time.sleep(1)


def run_account(index, line, query, dry, retries):
    started = time.monotonic()
    outcomes = {task: task_outcome('skipped', '本次未执行') for task in TASKS}
    active_task = CONFIG

    def stage(number, name, action):
        stage_start = time.monotonic()
        log('账号 %d · 阶段 %d：%s' % (index, number, name))
        try:
            result = action()
        except Exception as error:
            log('❌ 账号 %d · 阶段 %d：%s，耗时 %.2f 秒' % (
                index, number, error_text(error), time.monotonic() - stage_start))
            raise
        log('✅ 账号 %d · 阶段 %d 完成，耗时 %.2f 秒' % (
            index, number, time.monotonic() - stage_start))
        return result

    try:
        credential, base = stage(1, '核验配套凭据和 HTTPS 地址', lambda: parse_line(line))
        outcomes[CONFIG] = task_outcome('success', '配套凭据和 HTTPS 地址格式通过')
        active_task = QUERY if query else AWARD

        def read_subscription():
            data = control(credential, base)
            show_identity(data, credential, base)
            return data

        if dry:
            def check_signing_plan():
                control_request(credential, base)
                if not query:
                    control_request(credential, base, claim=True)

            stage(2, '离线验证 V11 签名与任务计划', check_signing_plan)
            message = '只读查询' if query else '每日签到和新人礼领取'
            log('DRY_RUN_OK 账号 %d：%s，未发出请求' % (index, message))
            outcomes[active_task] = task_outcome('skipped', '预演已验证配置和签名，业务请求未执行')
        elif query:
            data = stage(2, QUERY, read_subscription)
            quota = total(data, 'points')
            message = '当前奖励额度合计 %g 积分' % quota
            log('✅ 账号 %d：%s' % (index, message))
            outcomes[QUERY] = task_outcome('success', message, quota=quota)
        else:
            # 先确认基线能够比较，避免在无有效账面读数时发起领取。
            previous = stage(2, '读取领取前积分', lambda: activity_balances(read_subscription()))

            receipt = None
            request_error = None
            try:
                receipt = stage(3, '提交每日奖励和新人礼领取请求',
                                lambda: claim_with_retries(credential, base, retries))
                show_identity(receipt, credential, base)
            except ServiceStop:
                raise
            except Exception as error:
                request_error = error_text(error)

            try:
                after = stage(4, '独立查询领取后积分', read_subscription)
                gained, decreased = claimed_delta(previous, activity_balances(after))
                quota = total(after, 'points')
            except Exception as error:
                raise TaskError('领取结果未确认，领取后回读无法核对：' + error_text(error)) from None

            if request_error:
                outcome = task_outcome('failed', '领取响应未通过校验：%s，账面新增 %g 积分，奖励额度合计 %g' %
                                       (request_error, gained, quota), gained=gained, quota=quota)
            elif gained > 0:
                outcome = task_outcome('success', '领取成功：+%g 积分（奖励额度合计 %g）' %
                                       (gained, quota), gained=gained, quota=quota)
            elif decreased or receipt['bonus_skus']:
                message = '账面额度下降，未确认新增积分' if decreased else '领取回执含奖励条目，账面未确认新增积分'
                outcome = task_outcome('failed', message + '（奖励额度合计 %g）' % quota,
                                       gained=gained, quota=quota)
            else:
                outcome = task_outcome('already_complete', '已领取或今日无可领奖励（奖励额度合计 %g）' %
                                       quota, gained=gained, quota=quota)
            outcomes[AWARD] = outcome
            log('%s 账号 %d：%s' % (STATUS_ICONS[outcome['state']], index, outcome['detail']))
    except Exception as error:
        message = error_text(error)
        outcomes[active_task] = task_outcome('failed', message)
        log('❌ 账号 %d：%s' % (index, message))

    counts = {state: sum(outcome['state'] == state for outcome in outcomes.values()) for state in STATUS_ICONS}
    log('账号 %d 统计：总任务 %d，%s，耗时 %.2f 秒' % (
        index, len(TASKS), counts_text(counts), time.monotonic() - started))
    return {'index': index, 'tasks': outcomes}


def main():
    started = time.monotonic()
    dry = enabled('OFFICEACE_DRY_RUN')
    log('🍎 ════════ ' + TITLE + ' ════════')
    log('开始时间：' + time.strftime('%Y-%m-%d %H:%M:%S'))
    log('运行模式：' + ('离线预演' if dry else '实时执行'))

    account_details = []
    config_error = None
    help_only = False
    try:
        parser = SafeArgumentParser(description='果办每日奖励领取；--query 仅查询')
        parser.add_argument('--query', action='store_true')
        parser.add_argument('--only', type=int)
        args = parser.parse_args()
        try:
            retries = int(os.getenv('OFFICEACE_RETRIES', '2'))
        except ValueError:
            raise TaskError('OFFICEACE_RETRIES 必须为 0 到 5 的整数') from None
        if not 0 <= retries <= 5:
            raise TaskError('OFFICEACE_RETRIES 必须为 0 到 5 的整数')

        lines = account_lines()
        if not lines:
            raise TaskError('未配置 OFFICEACE_TOKENS 或兼容单账号凭据')
        if args.only is not None and not 1 <= args.only <= len(lines):
            raise TaskError('--only 账号序号超出范围')
        selected = [(i, line) for i, line in enumerate(lines, 1) if args.only is None or args.only == i]
        log('账号数：%d' % len(selected))
        for numbered, (index, line) in enumerate(selected, 1):
            log('════ 账号 %d/%d 开始 · 凭据已隐藏 ════' % (numbered,len(selected)))
            account_details.append(run_account(index, line, args.query, dry, retries))
            log('📊 账号进度 %d/%d (%.1f%%)' % (numbered,len(selected),100*numbered/len(selected)))
    except TaskError as error:
        config_error = str(error)
        log('账号数：0')
        log('❌ 配置错误：' + config_error)
    except SystemExit as error:
        help_only = error.code == 0
        log('账号数：0')
        if not help_only:
            config_error = '命令行参数错误'
            log('❌ 配置错误：' + config_error)

    task_details = {
        task: {state: sum(account['tasks'][task]['state'] == state for account in account_details)
               for state in STATUS_ICONS}
        for task in TASKS
    }
    if config_error:
        task_details[CONFIG]['failed'] += 1
    counts = {state: sum(task[state] for task in task_details.values()) for state in STATUS_ICONS}
    failed = sum(any(task['state'] == 'failed' for task in account['tasks'].values())
                 for account in account_details)
    passed = len(account_details) - failed
    if config_error:
        status = 'configuration-error'
    elif help_only:
        status = 'help'
    elif failed:
        status = 'partial-failure' if passed else 'failure'
    else:
        status = 'dry-run' if dry else 'success'

    already = sum(any(task['state']=='already_complete' for task in row['tasks'].values()) for row in account_details)
    summary = {
        'accounts': len(account_details), 'success': 0 if dry else passed - already, 'alreadyAccounts': already,
        'skippedAccounts': passed if dry else 0, 'failed': failed,
        'tasks': {'total': sum(counts.values()), 'success': counts['success'], 'alreadyComplete': counts['already_complete'],
                  'skipped': counts['skipped'], 'failed': counts['failed']},
        'task_details': task_details, 'account_details': account_details,
        'dryRun': dry, 'status': status,
    }
    if config_error:
        summary['configurationError'] = config_error
    footer, _ = random_text(dry_run=dry or bool(config_error) or help_only, timeout=3)
    summary['notification'] = notify_summary(summary, dry or bool(config_error), footer)
    summary['elapsedSeconds'] = round(time.monotonic() - started, 2)
    summary['finishTime'] = time.strftime('%Y-%m-%d %H:%M:%S')
    log('----------------------------------------')
    log('任务统计：账号 %d，成功 %d，跳过 %d，失败 %d，耗时 %.2f 秒' % (
        summary['accounts'], summary['success'], summary['skippedAccounts'],
        summary['failed'], summary['elapsedSeconds']))
    for task, task_counts in task_details.items():
        log('%s：%s' % (task, counts_text(task_counts)))
    log('完成时间：%s；通知状态：%s；最终状态：%s' % (
        summary['finishTime'], summary['notification'], status))
    try:
        print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')), flush=True)
    except UnicodeEncodeError:
        print('TASK_SUMMARY=' + json.dumps(summary, separators=(',', ':')), flush=True)
    print(footer, flush=True)
    return 1 if config_error or failed else 0


if __name__ == '__main__':
    sys.exit(main())
